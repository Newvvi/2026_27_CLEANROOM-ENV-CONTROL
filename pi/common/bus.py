"""서비스 사이 버스 — `LocalBus`(한 프로세스 · 개발) · `MqttBus`(mosquitto · 파이).

두 버스는 의미가 같아요: MQTT 와일드카드(`+` 한 단계 · `#` 나머지 전부), retained 메시지,
페이로드는 JSON 객체만 (`ts`가 없으면 보낼 때 파이 벽시계로 붙임). 핸들러는 다른 스레드에서 불려요.
"""

from __future__ import annotations

import itertools
import json
import logging
import math
import os
import queue
import threading
import time
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Callable

from . import topics

if TYPE_CHECKING:  # pragma: no cover
    from .config import Config

log = logging.getLogger(__name__)

Handler = Callable[[str, dict[str, Any]], None]


def topic_matches(pattern: str, topic: str) -> bool:
    """MQTT 토픽 필터 일치 (`a/#`는 `a`도 포함 · `$`로 시작하는 토픽은 첫 단계 와일드카드에 안 걸림)."""
    p = pattern.split("/")
    t = topic.split("/")
    if t[0].startswith("$") and p[0] in ("+", "#"):
        return False
    for i, part in enumerate(p):
        if part == "#":
            return True
        if i >= len(t):
            return False
        if part != "+" and part != t[i]:
            return False
    return len(p) == len(t)


def validate_pattern(pattern: str) -> None:
    if not pattern:
        raise ValueError("빈 토픽 필터")
    parts = pattern.split("/")
    for i, part in enumerate(parts):
        if "#" in part and (part != "#" or i != len(parts) - 1):
            raise ValueError(f"'#'는 마지막 단계에 혼자: {pattern!r}")
        if "+" in part and part != "+":
            raise ValueError(f"'+'는 한 단계에 혼자: {pattern!r}")


def validate_topic(topic: str) -> None:
    if not topic or "+" in topic or "#" in topic:
        raise ValueError(f"보내는 토픽에는 와일드카드를 못 써요: {topic!r}")


def _clean(value: Any) -> Any:
    """NaN · inf → None (JSON에는 NaN이 없음 · 메가_라즈베리파이_메시지_형식.md 4장)."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    return value


def encode_payload(payload: dict[str, Any]) -> str:
    body = dict(payload)
    body.setdefault("ts", time.time())
    try:
        return json.dumps(body, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except ValueError:
        return json.dumps(_clean(body), ensure_ascii=False, separators=(",", ":"), allow_nan=False)


class Bus(ABC):
    """버스 공통 — publish · subscribe · unsubscribe · close."""

    def __init__(self, service: str = "dev") -> None:
        self.service = service
        self._subs: dict[int, tuple[str, Handler]] = {}
        self._ids = itertools.count(1)
        self._lock = threading.RLock()
        self.stats = {"published": 0, "delivered": 0, "handler_errors": 0}

    def publish(self, topic: str, payload: dict[str, Any] | None, retain: bool | None = None) -> None:
        """`payload=None` + retain → retained 지우기."""
        validate_topic(topic)
        if retain is None:
            retain = topics.is_retained(topic)
        data = None if payload is None else encode_payload(payload)
        self.stats["published"] += 1
        self._publish_raw(topic, data, retain)

    def subscribe(self, pattern: str, handler: Handler) -> int:
        validate_pattern(pattern)
        with self._lock:
            token = next(self._ids)
            self._subs[token] = (pattern, handler)
        self._on_subscribe(token, pattern, handler)
        return token

    def unsubscribe(self, token: int) -> None:
        with self._lock:
            entry = self._subs.pop(token, None)
        if entry is not None:
            self._on_unsubscribe(entry[0])

    def flush(self, timeout: float = 2.0) -> bool:
        """지금까지 보낸 메시지가 모두 전달될 때까지 (시험용)."""
        return True

    def close(self) -> None:
        with self._lock:
            self._subs.clear()

    # ── 내부 ──
    def _handlers_for(self, topic: str) -> list[Handler]:
        with self._lock:
            return [h for p, h in self._subs.values() if topic_matches(p, topic)]

    def _deliver(self, topic: str, data: str, handlers: list[Handler]) -> None:
        for handler in handlers:
            try:
                handler(topic, json.loads(data))
                self.stats["delivered"] += 1
            except Exception:  # noqa: BLE001 — 한 핸들러의 오류가 버스를 멈추지 않게
                self.stats["handler_errors"] += 1
                log.exception("버스 핸들러 오류 (topic=%s)", topic)

    @abstractmethod
    def _publish_raw(self, topic: str, data: str | None, retain: bool) -> None: ...

    def _on_subscribe(self, token: int, pattern: str, handler: Handler) -> None:
        return None

    def _on_unsubscribe(self, pattern: str) -> None:
        return None


class LocalBus(Bus):
    """한 프로세스 버스 — 전달 스레드 하나(순서 보장) · `sync=True`면 보낸 스레드에서 바로 전달."""

    def __init__(self, service: str = "local", *, sync: bool = False) -> None:
        super().__init__(service)
        self._retained: dict[str, str] = {}
        self._sync = sync
        self._q: queue.Queue[Any] = queue.Queue()
        self._thread: threading.Thread | None = None
        if not sync:
            self._thread = threading.Thread(target=self._run, name="localbus", daemon=True)
            self._thread.start()

    def _publish_raw(self, topic: str, data: str | None, retain: bool) -> None:
        if retain:
            with self._lock:
                if data is None:
                    self._retained.pop(topic, None)
                else:
                    self._retained[topic] = data
        if data is not None:
            self._dispatch(topic, data, None)

    def _on_subscribe(self, token: int, pattern: str, handler: Handler) -> None:
        with self._lock:
            matches = [(t, d) for t, d in self._retained.items() if topic_matches(pattern, t)]
        for t, d in matches:
            self._dispatch(t, d, handler)

    def _dispatch(self, topic: str, data: str, only: Handler | None) -> None:
        if self._sync:
            self._deliver(topic, data, [only] if only else self._handlers_for(topic))
        else:
            self._q.put((topic, data, only))

    def _run(self) -> None:
        while True:
            item = self._q.get()
            if item is None:
                return
            if isinstance(item, threading.Event):
                item.set()
                continue
            topic, data, only = item
            self._deliver(topic, data, [only] if only else self._handlers_for(topic))

    def retained(self, topic: str) -> dict[str, Any] | None:
        with self._lock:
            data = self._retained.get(topic)
        return None if data is None else json.loads(data)

    def flush(self, timeout: float = 2.0) -> bool:
        if self._sync or self._thread is None:
            return True
        ev = threading.Event()
        self._q.put(ev)
        return ev.wait(timeout)

    def close(self) -> None:
        super().close()
        if self._thread is not None:
            self._q.put(None)
            self._thread.join(timeout=2.0)
            self._thread = None


class MqttBus(Bus):
    """mosquitto 버스 (paho-mqtt 2.x) — 연결이 끊기면 다시 연결 · last will로 서비스 offline 알림."""

    def __init__(
        self,
        service: str,
        *,
        host: str = "127.0.0.1",
        port: int = 1883,
        username: str | None = None,
        password: str | None = None,
        keepalive: int = 30,
    ) -> None:
        import paho.mqtt.client as mqtt  # 파이 · 개발 모두 requirements.txt

        super().__init__(service)
        self._mqtt = mqtt
        self._retained: dict[str, str] = {}
        self._patterns: dict[str, int] = {}
        self.connected = threading.Event()
        client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"cr-{service}-{os.getpid()}",
            protocol=mqtt.MQTTv311,
            clean_session=True,
        )
        if username:
            client.username_pw_set(username, password)
        will = encode_payload({"service": service, "state": "offline", "lwt": True})
        client.will_set(topics.sys_status(service), will, qos=1, retain=True)
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        self._client = client
        client.connect_async(host, port, keepalive)
        client.loop_start()

    @classmethod
    def from_config(cls, cfg: "Config", service: str) -> "MqttBus":
        return cls(
            service,
            host=str(cfg.get("bus.host", "127.0.0.1")),
            port=int(cfg.get("bus.port", 1883)),
            username=cfg.secret("CR_MQTT_USER"),
            password=cfg.secret("CR_MQTT_PASSWORD"),
            keepalive=int(cfg.get("bus.keepalive", 30)),
        )

    def wait_connected(self, timeout: float) -> bool:
        return self.connected.wait(timeout)

    def _on_connect(self, client: Any, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        if getattr(reason_code, "is_failure", False):
            log.error("MQTT 연결 거절: %s", reason_code)
            return
        self.connected.set()
        with self._lock:
            patterns = list(self._patterns)
        for pattern in patterns:
            client.subscribe(pattern, qos=1)
        log.info("MQTT 연결됨 (%s)", self.service)

    def _on_disconnect(self, client: Any, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        self.connected.clear()
        log.warning("MQTT 연결 끊김 (%s): %s", self.service, reason_code)

    def _on_message(self, client: Any, userdata: Any, msg: Any) -> None:
        if not msg.payload:
            with self._lock:
                self._retained.pop(msg.topic, None)
            return
        try:
            data = msg.payload.decode("utf-8")
            if not isinstance(json.loads(data), dict):
                raise ValueError("객체가 아님")
        except (UnicodeDecodeError, ValueError) as exc:
            log.warning("JSON이 아닌 MQTT 메시지 무시 (%s): %s", msg.topic, exc)
            return
        if msg.retain or topics.is_retained(msg.topic):
            with self._lock:
                self._retained[msg.topic] = data
        self._deliver(msg.topic, data, self._handlers_for(msg.topic))

    def _publish_raw(self, topic: str, data: str | None, retain: bool) -> None:
        payload = b"" if data is None else data.encode("utf-8")
        info = self._client.publish(topic, payload, qos=1, retain=retain)
        if info.rc != self._mqtt.MQTT_ERR_SUCCESS:
            log.debug("MQTT publish 대기 (rc=%s · %s)", info.rc, topic)

    def _on_subscribe(self, token: int, pattern: str, handler: Handler) -> None:
        with self._lock:
            count = self._patterns.get(pattern, 0)
            self._patterns[pattern] = count + 1
            cached = [(t, d) for t, d in self._retained.items() if topic_matches(pattern, t)]
        if count == 0:
            self._client.subscribe(pattern, qos=1)  # 브로커가 retained를 다시 보내 줌
        else:
            for t, d in cached:
                self._deliver(t, d, [handler])

    def _on_unsubscribe(self, pattern: str) -> None:
        with self._lock:
            count = self._patterns.get(pattern, 0) - 1
            if count > 0:
                self._patterns[pattern] = count
                return
            self._patterns.pop(pattern, None)
        self._client.unsubscribe(pattern)

    def close(self) -> None:
        try:
            info = self._client.publish(
                topics.sys_status(self.service),
                encode_payload({"service": self.service, "state": "offline", "reason": "stop"}),
                qos=1,
                retain=True,
            )
            info.wait_for_publish(timeout=1.0)
        except (RuntimeError, ValueError) as exc:
            log.debug("offline 알림 실패: %s", exc)
        self._client.disconnect()
        self._client.loop_stop()
        super().close()


def make_bus(cfg: "Config", service: str) -> Bus:
    kind = str(cfg.get("bus.kind", "mqtt"))
    if kind == "local":
        return LocalBus(service)
    return MqttBus.from_config(cfg, service)
