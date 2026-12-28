"""실시간 상태 — 버스(`cr/#` · `vision/#`)의 최신 값을 모아 두고 WebSocket으로 밀어줘요."""

from __future__ import annotations

import asyncio
import threading
import time
from collections import OrderedDict, deque
from typing import Any, Callable

from common import topics
from common.bus import Bus

_EVENT_KINDS = {"hello", "evt", "cmd_res", "alarm_event", "access_event", "audit", "vision_event"}


class LiveState:
    def __init__(self, bus: Bus, *, recent: int = 200, cmd_cache: int = 200) -> None:
        self.bus = bus
        self._lock = threading.Lock()
        self.hello: dict[str, Any] | None = None
        self.hb: dict[str, Any] | None = None
        self.link: dict[str, Any] | None = None
        self.alarms: dict[str, Any] | None = None
        self.access: dict[str, Any] | None = None
        self.clock: dict[str, Any] | None = None
        self.tel: dict[str, dict[str, Any]] = {}
        self.services: dict[str, dict[str, Any]] = {}
        self.vision: dict[str, Any] = {}
        self._vision_rx: dict[str, float] = {}  # 받은 시각 (비전 파이의 시계가 달라도 나이를 알 수 있게)
        self.events: deque[dict[str, Any]] = deque(maxlen=recent)
        self._cmd: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._cmd_cache = cmd_cache
        self._waiters: dict[str, threading.Event] = {}
        self._listeners: list[Callable[[dict[str, Any]], None]] = []
        self._tokens: list[int] = []

    def start(self) -> None:
        self._tokens = [self.bus.subscribe("cr/#", self._on), self.bus.subscribe(topics.VISION_ALL, self._on)]

    def stop(self) -> None:
        for token in self._tokens:
            self.bus.unsubscribe(token)
        self._tokens = []

    def add_listener(self, fn: Callable[[dict[str, Any]], None]) -> None:
        self._listeners.append(fn)

    def _on(self, topic: str, p: dict[str, Any]) -> None:
        kind = topics.ws_kind(topic)
        if kind is None:
            return
        with self._lock:
            if kind == "hello":
                self.hello = p
            elif kind == "hb":
                self.hb = p
            elif kind == "tel":
                self.tel[str(p.get("src") or topic.rsplit("/", 1)[-1])] = p
            elif kind == "link":
                self.link = p
            elif kind == "alarm_state":
                self.alarms = p
            elif kind == "access_state":
                self.access = p
            elif kind == "clock":
                self.clock = p
            elif kind == "status":
                self.services[str(p.get("service") or topic.rsplit("/", 1)[-1])] = p
            elif kind == "vision_persons":
                self.vision["persons"] = p
                self._vision_rx["persons"] = time.monotonic()
            elif kind == "vision_status":
                self.vision["status"] = p
                self.vision.pop("lost", None)
                self._vision_rx["status"] = time.monotonic()
            elif kind == "vision_event" and p.get("name") == "vision_lost" and p.get("reason") != "no_floor":
                self.vision["lost"] = p  # 카메라 · MQTT 끊김 (다음 status가 오면 풀림)
            if kind in ("cmd_res", "access_event") and p.get("rid"):
                key = f"{kind}:{p['rid']}"
                self._cmd[key] = p
                while len(self._cmd) > self._cmd_cache:
                    self._cmd.popitem(last=False)
                waiter = self._waiters.pop(key, None)
                if waiter is not None:
                    waiter.set()
            if kind in _EVENT_KINDS or (kind == "link" and p.get("event")):
                self.events.append({"kind": kind, "topic": topic, **p})
        msg = {"type": kind, "topic": topic, "data": p}
        for fn in list(self._listeners):
            fn(msg)

    # ── 요청 결과 기다리기 (보내기 전에 expect) · kind: cmd_res · access_event ──
    def expect(self, kind: str, rid: str) -> None:
        with self._lock:
            self._waiters[f"{kind}:{rid}"] = threading.Event()

    def wait(self, kind: str, rid: str, timeout: float) -> dict[str, Any] | None:
        key = f"{kind}:{rid}"
        with self._lock:
            done = self._cmd.get(key)
            waiter = self._waiters.get(key)
        if done is not None:
            return done
        if waiter is not None and waiter.wait(timeout):
            with self._lock:
                return self._cmd.get(key)
        with self._lock:
            self._waiters.pop(key, None)
        return None

    def result(self, kind: str, rid: str) -> dict[str, Any] | None:
        with self._lock:
            return self._cmd.get(f"{kind}:{rid}")

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "ts": time.time(),
                "mode": self.hb.get("mode") if self.hb else None,
                "link": self.link,
                "hello": self.hello,
                "hb": self.hb,
                "tel": dict(self.tel),
                "alarms": self.alarms,
                "access": self.access,
                "clock": self.clock,
                "services": dict(self.services),
                "vision": {**self.vision, "age": {k: round(time.monotonic() - t, 2) for k, t in self._vision_rx.items()}},
                "events": list(self.events)[-50:],
            }


class _Client:
    def __init__(self, kinds: set[str] | None, size: int) -> None:
        self.kinds = kinds
        self.queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=size)
        self.dropped = 0

    def offer(self, msg: dict[str, Any]) -> None:
        if self.kinds and msg["type"] not in self.kinds:
            return
        if self.queue.full():  # 느린 화면은 오래된 것부터 버림 (서버를 막지 않게)
            try:
                self.queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
            self.dropped += 1
        self.queue.put_nowait(msg)


class WsHub:
    """버스 스레드 → asyncio 루프 → 화면마다 줄 (가득 차면 오래된 것을 버림)."""

    def __init__(self, queue_size: int = 500) -> None:
        self.queue_size = queue_size
        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: set[_Client] = set()

    def attach(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def add(self, kinds: set[str] | None) -> _Client:
        client = _Client(kinds, self.queue_size)
        self.clients.add(client)
        return client

    def remove(self, client: _Client) -> None:
        self.clients.discard(client)

    def publish_threadsafe(self, msg: dict[str, Any]) -> None:
        loop = self.loop
        if loop is None or loop.is_closed():
            return
        try:
            loop.call_soon_threadsafe(self._fanout, msg)
        except RuntimeError:  # 루프가 닫히는 중
            pass

    def _fanout(self, msg: dict[str, Any]) -> None:
        for client in list(self.clients):
            client.offer(msg)

    @property
    def dropped(self) -> int:
        return sum(c.dropped for c in self.clients)
