"""명령 줄 — 한 번에 하나 · 1초 안에 ack가 없으면 같은 id로 다시(최대 2번) · id는 무작위 시작 · 9999 다음 1.

모든 요청은 결과를 하나 받아요 (`state`):
`done`(ack ok · `queued`면 지금은 기억만 해 둔 것 — 출입 중에 온 exit) · `rejected`(ack ok:false · `why`) · `no_response` · `offline` · `invalid` · `queue_full` · `aborted`.
"""

from __future__ import annotations

import random
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable

from common.protocol import CMD_OPS, ID_MAX, ID_MIN, ProtocolError, encode_cmd


@dataclass
class CommandRequest:
    op: str
    k: str | None = None
    v: Any = None
    rid: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    who: str = "unknown"
    src: str = "unknown"
    reason: str = ""
    ts: float = field(default_factory=time.time)

    @classmethod
    def from_payload(cls, p: dict[str, Any]) -> "CommandRequest":
        return cls(
            op=str(p.get("op", "")),
            k=p.get("k"),
            v=p.get("v"),
            rid=str(p.get("rid") or uuid.uuid4().hex[:12]),
            who=str(p.get("who", "unknown"))[:40],
            src=str(p.get("src", "unknown"))[:20],
            reason=str(p.get("reason", ""))[:200],
            ts=float(p.get("ts") or time.time()),
        )


class IdAllocator:
    """collector를 다시 시작해도 같은 id를 피하도록 무작위로 시작해요 (메가_라즈베리파이_메시지_형식.md 3장)."""

    def __init__(self, rng: random.Random | None = None, start: int | None = None) -> None:
        self._next = start if start is not None else (rng or random.Random()).randint(ID_MIN, ID_MAX)

    def take(self) -> int:
        value = self._next
        self._next = ID_MIN if value >= ID_MAX else value + 1
        return value


@dataclass
class _InFlight:
    req: CommandRequest
    mega_id: int
    line: bytes
    tries: int
    first_sent: float
    last_sent: float


class CommandQueue:
    """줄 세우기 · 보내기 · 다시 보내기 · 결과 (스레드 하나에서만 써요 — collector 루프)."""

    def __init__(
        self,
        send: Callable[[bytes], bool],
        on_result: Callable[[dict[str, Any]], None],
        *,
        ack_timeout_s: float = 1.0,
        max_retries: int = 2,
        queue_max: int = 32,
        ids: IdAllocator | None = None,
        mono: Callable[[], float] = time.monotonic,
    ) -> None:
        self._send = send
        self._on_result = on_result
        self.ack_timeout_s = ack_timeout_s
        self.max_retries = max_retries
        self.queue_max = queue_max
        self.ids = ids or IdAllocator()
        self._mono = mono
        self.queue: deque[CommandRequest] = deque()
        self.inflight: _InFlight | None = None
        self.stats = {"sent": 0, "retries": 0, "done": 0, "rejected": 0, "no_response": 0, "stray_acks": 0, "dup_acks": 0}

    @property
    def depth(self) -> int:
        return len(self.queue) + (1 if self.inflight else 0)

    def submit(self, req: CommandRequest, *, blocked: str | None = None) -> None:
        """`blocked`가 있으면(예: offline) 바로 그 결과."""
        if req.op not in CMD_OPS:
            self._result(req, "invalid", why="unknown_op")
            return
        try:
            encode_cmd(req.op, ID_MAX, req.k, req.v)  # 가장 긴 id로 미리 검사
        except ProtocolError as exc:
            self._result(req, "invalid", why=exc.why, detail=exc.detail)
            return
        if blocked:
            self._result(req, blocked, why=blocked)
            return
        if len(self.queue) >= self.queue_max:
            self._result(req, "queue_full", why="queue_full")
            return
        if req.op == "estop":
            self.queue.appendleft(req)  # 비상 정지는 줄 맨 앞 (보내는 중인 명령은 끝까지 기다림)
        else:
            self.queue.append(req)

    def tick(self) -> None:
        now = self._mono()
        f = self.inflight
        if f is not None and now - f.last_sent >= self.ack_timeout_s:
            if f.tries <= self.max_retries:
                if self._send(f.line):
                    f.tries += 1
                    f.last_sent = now
                    self.stats["retries"] += 1
                else:
                    self.inflight = None
                    self._result(f.req, "offline", mega_id=f.mega_id, why="offline", tries=f.tries)
            else:
                self.inflight = None
                self.stats["no_response"] += 1
                self._result(f.req, "no_response", mega_id=f.mega_id, why="no_response", tries=f.tries)
        if self.inflight is None and self.queue:
            req = self.queue.popleft()
            mega_id = self.ids.take()
            line = encode_cmd(req.op, mega_id, req.k, req.v)
            if self._send(line):
                self.stats["sent"] += 1
                self.inflight = _InFlight(req, mega_id, line, 1, now, now)
            else:
                self._result(req, "offline", mega_id=mega_id, why="offline")

    def on_ack(self, ack: dict[str, Any]) -> bool:
        f = self.inflight
        if f is None or ack.get("id") != f.mega_id:
            self.stats["stray_acks"] += 1
            return False
        self.inflight = None
        ok = bool(ack.get("ok"))
        dup = bool(ack.get("dup", False))
        if dup:
            self.stats["dup_acks"] += 1
        self.stats["done" if ok else "rejected"] += 1
        latency = int((self._mono() - f.first_sent) * 1000)
        self._result(f.req, "done" if ok else "rejected", mega_id=f.mega_id, ok=ok, why=ack.get("why"), dup=dup,
                     queued=bool(ack.get("q", False)),
                     tries=f.tries, latency_ms=latency)
        return True

    def abort_all(self, why: str, *, include_queued: bool = True) -> None:
        f, self.inflight = self.inflight, None
        if f is not None:
            self._result(f.req, "aborted", mega_id=f.mega_id, why=why, tries=f.tries)
        while include_queued and self.queue:
            self._result(self.queue.popleft(), "aborted", why=why)

    def _result(
        self,
        req: CommandRequest,
        state: str,
        *,
        mega_id: int | None = None,
        ok: bool = False,
        why: str | None = None,
        dup: bool = False,
        queued: bool = False,
        tries: int = 0,
        latency_ms: int | None = None,
        detail: str = "",
    ) -> None:
        res: dict[str, Any] = {
            "rid": req.rid, "id": mega_id, "op": req.op, "k": req.k, "v": req.v,
            "who": req.who, "src": req.src, "reason": req.reason, "ts_req": req.ts,
            "state": state, "ok": ok, "why": why, "dup": dup, "tries": tries, "latency_ms": latency_ms,
        }
        if queued:
            res["queued"] = True
        if detail:
            res["detail"] = detail
        self._on_result(res)
