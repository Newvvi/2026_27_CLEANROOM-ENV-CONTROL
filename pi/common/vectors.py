"""시험 벡터 실행기 — `protocol_vectors.json`의 `rules`를 모두 코드로 (가짜 메가 · 실제 메가 공통).

규칙 (rules 순서대로):
1. cases는 위에서 아래로 · 앞 케이스의 상태를 이어 씀
2. send의 id(1~99) + 실행마다 같은 무작위 값(100~9000) · 중복 케이스도 같은 값
3. send 끝에 eol(기본 \\n) · 빈 send는 줄 끝만
4. expect는 wait_ms(기본 700) 안에 순서 상관없이 · 부분 일치 · "*"는 키만 있으면 · 중첩 v도 부분 일치
5. forbid와 부분 일치하는 줄이 오면 실패
6. hb · tel은 expect · forbid에 없으면 무시 (부분 일치라 저절로)
7. quiet_ms: send 없이 그 시간 동안 아무것도 보내지 않음 (ping도 멈춤)
8. bench: 실제 메가 조건 (표시만)
9. slow: 기본으로 건너뜀
10. raw_id: id에 무작위 값을 더하지 않음
11. forbid가 없으면 expect가 모두 오는 순간 끝 · 있으면 wait_ms를 다 기다림
12. quiet_ms 동안 온 줄도 expect에 포함 (전체 창 = quiet_ms + wait_ms)

규칙에 적혀 있지 않아 이 실행기가 정한 것 (README · 보고서에 적음):
- quiet 케이스 뒤에는 다음 케이스의 send가 나갈 때까지 ping을 계속 멈춰요 (안 그러면 link_ok가
  link_lost 케이스 창에서 와 버려 다음 케이스가 볼 수 없음).
- 포트를 연 뒤 hello가 올 때까지(또는 boot 시간 초과까지) 아무것도 보내지 않아요 (메가 부트로더 보호).
- boot는 "hello 다음 hb" 순서를 확인해요. hb_period는 `ms` 값의 차이로 재요 (5줄 → 간격 4개).
"""

from __future__ import annotations

import fnmatch
import json
import random
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

VECTORS_FILE = Path(__file__).resolve().parent / "protocol_vectors.json"
DEFAULT_WAIT_MS = 700
PING_LINE = b'{"op":"ping"}\n'
_ID_RE = re.compile(r'("id"\s*:\s*)(\d+)')


@dataclass
class CaseResult:
    name: str
    kind: str  # boot · observe · case
    status: str  # pass · fail · skip
    elapsed_ms: int = 0
    detail: str = ""
    bench: str = ""
    missing: list[dict[str, Any]] = field(default_factory=list)
    forbidden: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.status == "pass"


def load_vectors(path: Path | None = None) -> dict[str, Any]:
    return json.loads((path or VECTORS_FILE).read_text(encoding="utf-8"))


def _equal(want: Any, got: Any) -> bool:
    # JSON true와 1은 달라요 (파이썬에서는 True == 1)
    if isinstance(want, bool) or isinstance(got, bool):
        return isinstance(want, bool) and isinstance(got, bool) and want == got
    return bool(want == got)


def match(expect: dict[str, Any], msg: Any) -> bool:
    """부분 일치 — 적힌 키만 같으면 됨 · "*"는 키만 있으면 · 중첩 객체도 부분 일치."""
    if not isinstance(msg, dict):
        return False
    for key, want in expect.items():
        if key not in msg:
            return False
        if want == "*":
            continue
        got = msg[key]
        if isinstance(want, dict):
            if not match(want, got):
                return False
        elif not _equal(want, got):
            return False
    return True


def apply_id_base(send: str, base: int) -> str:
    """send 글자 안의 `"id":n` (1~99)에 base를 더해요 (깨진 JSON에도 쓰도록 글자 치환)."""

    def repl(m: re.Match[str]) -> str:
        n = int(m.group(2))
        return m.group(1) + str(n + base if 1 <= n <= 99 else n)

    return _ID_RE.sub(repl, send)


def shift_item(item: dict[str, Any], base: int) -> dict[str, Any]:
    out = dict(item)
    value = out.get("id")
    if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 99:
        out["id"] = value + base
    return out


def select(names: list[str] | None, name: str) -> bool:
    if not names:
        return True
    return any(fnmatch.fnmatchcase(name, pat) for pat in names)


class Transport(Protocol):
    def open(self) -> float: ...

    def write_line(self, data: bytes) -> None: ...

    def mark(self) -> int: ...

    def lines_since(self, idx: int) -> list[tuple[float, bytes]]: ...

    def wait(self, idx: int, timeout: float) -> None: ...

    def close(self) -> None: ...


class SerialTransport:
    """pyserial URL 하나 (COM5 · /dev/ttyACM0 · socket://127.0.0.1:7000) — 받은 줄을 시각과 함께 쌓아요."""

    def __init__(self, url: str, baud: int = 115200, *, min_gap_s: float = 0.1) -> None:
        self.url = url
        self.baud = baud
        self.min_gap_s = min_gap_s
        self._ser: Any = None
        self._lines: list[tuple[float, bytes]] = []
        self._cond = threading.Condition()
        self._wlock = threading.Lock()
        self._last_write = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.sent: list[tuple[float, bytes]] = []
        self.error: str | None = None

    def open(self) -> float:
        import serial  # pyserial

        self._ser = serial.serial_for_url(self.url, baudrate=self.baud, timeout=0.05, write_timeout=2.0)
        t0 = time.monotonic()
        self._thread = threading.Thread(target=self._read_loop, name="vectors-rx", daemon=True)
        self._thread.start()
        return t0

    def _read_loop(self) -> None:
        buf = bytearray()
        while not self._stop.is_set():
            try:
                data = self._ser.read(self._ser.in_waiting or 1)
            except Exception as exc:  # noqa: BLE001 — 포트가 닫히면 끝
                self.error = str(exc)
                return
            if not data:
                continue
            buf.extend(data)
            while b"\n" in buf:
                line, _, rest = bytes(buf).partition(b"\n")
                buf = bytearray(rest)
                line = line.replace(b"\r", b"")
                with self._cond:
                    self._lines.append((time.monotonic(), line))
                    self._cond.notify_all()
            if len(buf) > 4096:
                buf.clear()

    def write_line(self, data: bytes) -> None:
        with self._wlock:
            gap = self._last_write + self.min_gap_s - time.monotonic()
            if gap > 0:
                time.sleep(gap)
            self._ser.write(data)
            self._ser.flush()
            self._last_write = time.monotonic()
            self.sent.append((self._last_write, data))

    def mark(self) -> int:
        with self._cond:
            return len(self._lines)

    def lines_since(self, idx: int) -> list[tuple[float, bytes]]:
        with self._cond:
            return self._lines[idx:]

    def wait(self, idx: int, timeout: float) -> None:
        with self._cond:
            if len(self._lines) <= idx:
                self._cond.wait(timeout)

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:  # noqa: BLE001
                pass


class _Pinger:
    """1초마다 ping — hello 뒤에 켜고, quiet 케이스 동안 멈춰요."""

    def __init__(self, transport: Transport, period_s: float) -> None:
        self.tp = transport
        self.period_s = period_s
        self.enabled = False
        self.paused = False
        self._stop = threading.Event()
        self._next = 0.0
        self._thread = threading.Thread(target=self._run, name="vectors-ping", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def enable(self) -> None:
        self._next = time.monotonic()
        self.enabled = True

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        if self.paused:
            self._next = time.monotonic() + self.period_s
        self.paused = False

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=1.0)

    def _run(self) -> None:
        while not self._stop.wait(0.02):
            if not self.enabled or self.paused:
                continue
            now = time.monotonic()
            if now >= self._next:
                try:
                    self.tp.write_line(PING_LINE)
                except Exception:  # noqa: BLE001
                    return
                self._next = max(self._next + self.period_s, now + self.period_s * 0.5)


def _decode(line: bytes) -> Any:
    try:
        return json.loads(line.decode("utf-8", "replace"))
    except ValueError:
        return None


class VectorRunner:
    """벡터 파일 하나를 한 포트에 순서대로 실행해요."""

    def __init__(
        self,
        transport: Transport,
        vectors: dict[str, Any] | None = None,
        *,
        base: int | None = None,
        include_slow: bool = False,
        only: list[str] | None = None,
        rng: random.Random | None = None,
        ping_period_s: float = 1.0,
        log: Callable[[str], None] | None = None,
        on_result: Callable[[CaseResult], None] | None = None,
    ) -> None:
        self.tp = transport
        self.vectors = vectors or load_vectors()
        self.base = base if base is not None else (rng or random.Random()).randint(100, 9000)
        self.include_slow = include_slow
        self.only = only
        self.log = log or (lambda _msg: None)
        self.on_result = on_result
        self._pinger = _Pinger(transport, ping_period_s)
        self._hold_pings_until_send = False

    # ── 실행 ──
    def run(self) -> list[CaseResult]:
        results: list[CaseResult] = []

        def add(res: CaseResult) -> None:
            results.append(res)
            if self.on_result:
                self.on_result(res)

        self._pinger.start()
        try:
            add(self._boot(self.vectors["boot"]))
            self._pinger.enable()
            for ob in self.vectors.get("observe", []):
                if self.only and not select(self.only, ob["name"]):
                    add(CaseResult(ob["name"], "observe", "skip", detail="--only"))
                    continue
                add(self._observe(ob))
            for case in self.vectors.get("cases", []):
                add(self._case(case))
        finally:
            self._pinger.stop()
        return results

    def _scan(self, idx: int) -> tuple[int, list[tuple[float, bytes, Any]]]:
        lines = self.tp.lines_since(idx)
        return idx + len(lines), [(t, raw, _decode(raw)) for t, raw in lines]

    def _boot(self, boot: dict[str, Any]) -> CaseResult:
        idx = self.tp.mark()
        t0 = self.tp.open()
        deadline = t0 + boot.get("wait_ms", 5000) / 1000.0
        hello_item, *rest = boot["expect"]
        hb_item = rest[0] if rest else None
        got_hello = got_hb = False
        hello_line = ""
        while time.monotonic() < deadline:
            idx, new = self._scan(idx)
            for _t, raw, msg in new:
                if not got_hello and match(hello_item, msg):
                    got_hello = True
                    hello_line = raw.decode("ascii", "replace")
                elif got_hello and hb_item is not None and match(hb_item, msg):
                    got_hb = True
            if got_hello and (got_hb or hb_item is None):
                break
            self.tp.wait(idx, 0.05)
        elapsed = int((time.monotonic() - t0) * 1000)
        if got_hello and (got_hb or hb_item is None):
            return CaseResult(boot["name"], "boot", "pass", elapsed, detail=hello_line)
        missing = [] if got_hello else [hello_item]
        if hb_item is not None and not got_hb:
            missing.append(hb_item)
        return CaseResult(boot["name"], "boot", "fail", elapsed, detail="hello 다음 hb가 오지 않음", missing=missing)

    def _observe(self, ob: dict[str, Any]) -> CaseResult:
        if "count" in ob:
            return self._observe_period(ob)
        idx = self.tp.mark()
        t0 = time.monotonic()
        deadline = t0 + ob.get("wait_ms", DEFAULT_WAIT_MS) / 1000.0
        seen = 0
        while time.monotonic() < deadline:
            idx, new = self._scan(idx)
            for _t, _raw, msg in new:
                if match(ob["match"], msg):
                    seen += 1
                    if all(match(e, msg) for e in ob.get("expect", [])):
                        return CaseResult(ob["name"], "observe", "pass", int((time.monotonic() - t0) * 1000))
            self.tp.wait(idx, 0.05)
        detail = f"맞는 줄 {seen}개 · 모양이 다름" if seen else "맞는 줄 없음"
        return CaseResult(ob["name"], "observe", "fail", int((time.monotonic() - t0) * 1000), detail=detail,
                          missing=list(ob.get("expect", [])))

    def _observe_period(self, ob: dict[str, Any]) -> CaseResult:
        count = int(ob["count"])
        lo, hi = ob.get("period_ms", [800, 1200])
        idx = self.tp.mark()
        t0 = time.monotonic()
        deadline = t0 + (count * hi + 1500) / 1000.0
        hits: list[tuple[float, Any]] = []
        while time.monotonic() < deadline and len(hits) < count:
            idx, new = self._scan(idx)
            hits += [(t, msg) for t, _raw, msg in new if match(ob["match"], msg)]
            self.tp.wait(idx, 0.05)
        elapsed = int((time.monotonic() - t0) * 1000)
        hits = hits[:count]
        if len(hits) < count:
            return CaseResult(ob["name"], "observe", "fail", elapsed, detail=f"{len(hits)}/{count}줄만 옴")
        if all(isinstance(m.get("ms"), int) for _t, m in hits):
            gaps = [hits[i + 1][1]["ms"] - hits[i][1]["ms"] for i in range(count - 1)]
            src = "ms"
        else:
            gaps = [int((hits[i + 1][0] - hits[i][0]) * 1000) for i in range(count - 1)]
            src = "arrival"
        ok = all(lo <= g <= hi for g in gaps)
        return CaseResult(ob["name"], "observe", "pass" if ok else "fail", elapsed, detail=f"간격({src}) {gaps}")

    def _case(self, case: dict[str, Any]) -> CaseResult:
        name = case["name"]
        bench = case.get("bench", "")
        if case.get("slow") and not self.include_slow:
            return CaseResult(name, "case", "skip", detail="slow (--slow로 실행)", bench=bench)
        if not select(self.only, name):
            return CaseResult(name, "case", "skip", detail="--only", bench=bench)
        raw_id = bool(case.get("raw_id"))
        base = 0 if raw_id else self.base
        expect = [shift_item(e, base) for e in case.get("expect", [])]
        forbid = [shift_item(f, base) for f in case.get("forbid", [])]
        quiet_s = case.get("quiet_ms", 0) / 1000.0
        wait_s = case.get("wait_ms", DEFAULT_WAIT_MS) / 1000.0

        idx = self.tp.mark()
        t0 = time.monotonic()
        if quiet_s > 0:
            self._pinger.pause()
            self._hold_pings_until_send = True
        elif "send" in case:
            text = apply_id_base(case["send"], base) + case.get("eol", "\n")
            self.tp.write_line(text.encode("ascii"))
            if self._hold_pings_until_send:
                self._hold_pings_until_send = False
                self._pinger.resume()
        elif self._hold_pings_until_send:
            self._hold_pings_until_send = False
            self._pinger.resume()

        quiet_end = t0 + quiet_s
        deadline = quiet_end + wait_s
        matched = [False] * len(expect)
        hit_lines: list[str] = []
        while True:
            idx, new = self._scan(idx)
            for _t, raw, msg in new:
                for i, item in enumerate(expect):
                    if not matched[i] and match(item, msg):
                        matched[i] = True
                if any(match(f, msg) for f in forbid):
                    hit_lines.append(raw.decode("ascii", "replace"))
            now = time.monotonic()
            if hit_lines:
                break
            if not forbid and all(matched) and now >= quiet_end:
                break
            if now >= deadline:
                break
            self.tp.wait(idx, min(0.05, max(0.0, deadline - now)))
        elapsed = int((time.monotonic() - t0) * 1000)
        missing = [e for e, ok in zip(expect, matched) if not ok]
        if hit_lines:
            return CaseResult(name, "case", "fail", elapsed, detail="금지된 줄이 옴", bench=bench,
                              missing=missing, forbidden=hit_lines)
        if missing:
            return CaseResult(name, "case", "fail", elapsed, detail="기다린 줄이 오지 않음", bench=bench, missing=missing)
        return CaseResult(name, "case", "pass", elapsed, bench=bench)


def summarize(results: list[CaseResult]) -> dict[str, int]:
    out = {"pass": 0, "fail": 0, "skip": 0}
    for r in results:
        out[r.status] = out.get(r.status, 0) + 1
    return out


def run_vectors(
    url: str,
    *,
    baud: int = 115200,
    include_slow: bool = False,
    only: list[str] | None = None,
    base: int | None = None,
    vectors_path: Path | None = None,
    on_result: Callable[[CaseResult], None] | None = None,
) -> tuple[list[CaseResult], int]:
    """포트를 열고 벡터를 모두 실행 → (결과, 쓴 id base)."""
    tp = SerialTransport(url, baud)
    runner = VectorRunner(tp, load_vectors(vectors_path), base=base, include_slow=include_slow, only=only,
                          on_result=on_result)
    try:
        return runner.run(), runner.base
    finally:
        tp.close()
