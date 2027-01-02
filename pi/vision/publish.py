"""MQTT 보내기 — README "메시지" 형식 그대로 (JSON 한 줄 · 빈칸 없음).

| 주제 | 언제 | 형식 |
|---|---|---|
| vision/persons | 약 5 Hz (사람이 없어도 빈 목록) | {"ts":…, "persons":[{"id":3,"x_m":1.12,"y_m":0.64,"zone":"B","conf":0.81}]} |
| vision/events  | 일이 생겼을 때 | {"ts":…, "name":"zone_enter", "id":3, "zone":"B"} |
| vision/status  | 1 Hz | {"ts":…, "fps":5.1, "markers":4, "ok":true, "k":3.0} |

그림(vision/frame)은 stream.py · k = 매트 배율 (관제 화면이 m를 모형 cm로 바꿀 때 씀)

README에 예시가 없는 이벤트의 항목 (제안):
  over_capacity {"ts","name","zone","count","max"} · count_mismatch {"ts","name","zone","rfid","camera"}
  vision_lost {"ts","name","reason"} — 브로커 LWT로 보낼 때는 끊긴 시각을 몰라서 "ts":null

ts = 유닉스 시각(초 · 비전 Pi 시계) · x_m / y_m = 매트 m (모형 cm = × 100 ÷ k) · 소수 자리: ts 3 · 좌표 · conf 2 · fps 1

실행 예 (pi/ 폴더에서) — 하드웨어 없이 관제 화면을 만들 때 쓰는 가짜 비전
  python -m vision.publish --demo --dry-run                     # 화면에 JSON 줄
  python -m vision.publish --demo --config vision/config.json   # 브로커로 (mqtt.host)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Iterable, Protocol, Sequence, TextIO

from .config import MqttConfig
from .demo import demo_measurements

if TYPE_CHECKING:  # track은 OpenCV가 필요해요 → 메시지만 쓸 때(관제 쪽 가짜 비전)는 안 불러옴
    from .track import PersonState, ZoneEvent

EVENT_NAMES: tuple[str, ...] = ("zone_enter", "zone_leave", "count_mismatch", "over_capacity", "vision_lost")


# ---------------------------------------------------------------- 메시지
def dumps(msg: dict[str, Any]) -> str:
    return json.dumps(msg, separators=(",", ":"), ensure_ascii=False)


def persons_message(ts: float, persons: Iterable[PersonState]) -> dict[str, Any]:
    return {"ts": round(ts, 3), "persons": [
        {"id": int(p.id), "x_m": round(p.x, 2), "y_m": round(p.y, 2), "zone": p.zone, "conf": round(p.conf, 2)}
        for p in persons]}


def event_message(ev: ZoneEvent) -> dict[str, Any]:
    if ev.name not in EVENT_NAMES:
        raise ValueError(f"README '메시지'에 없는 이벤트 이름: {ev.name}")
    msg: dict[str, Any] = {"ts": round(ev.ts, 3), "name": ev.name}
    if ev.id is not None:
        msg["id"] = int(ev.id)
    if ev.zone:
        msg["zone"] = ev.zone
    msg.update(ev.extra)
    return msg


def status_message(ts: float, fps: float, markers: int, ok: bool, k: float | None = None) -> dict[str, Any]:
    msg: dict[str, Any] = {"ts": round(ts, 3), "fps": round(fps, 1), "markers": int(markers), "ok": bool(ok)}
    if k is not None:
        msg["k"] = float(k)
    return msg


def lost_message(ts: float | None, reason: str) -> dict[str, Any]:
    return {"ts": None if ts is None else round(ts, 3), "name": "vision_lost", "reason": reason}


def count_mismatch_event(ts: float, zone: str, rfid: int, camera: int) -> ZoneEvent | None:
    """RFID 인원 ≠ 카메라 인원이면 이벤트 (V1 · RFID 인원을 어디서 받을지는 미정 → README)."""
    if rfid == camera:
        return None
    from .track import ZoneEvent

    return ZoneEvent("count_mismatch", None, zone, ts, {"rfid": int(rfid), "camera": int(camera)})


# ---------------------------------------------------------------- 보내는 곳
class Sink(Protocol):
    def send(self, topic: str, payload: str, qos: int) -> None: ...
    def close(self) -> None: ...


class PrintSink:
    """--dry-run: `주제 JSON` 한 줄씩 (mosquitto_sub -v 와 같은 모양)."""

    def __init__(self, out: TextIO | None = None) -> None:
        self.out = out or sys.stdout

    def send(self, topic: str, payload: str, qos: int) -> None:
        self.out.write(f"{topic} {payload}\n")
        self.out.flush()

    def close(self) -> None:
        pass


@dataclass
class MemorySink:
    """시험용: 보낸 것을 모아 둠."""
    sent: list[tuple[str, str, int]] = field(default_factory=list)

    def send(self, topic: str, payload: str, qos: int) -> None:
        self.sent.append((topic, payload, qos))

    def close(self) -> None:
        pass

    def payloads(self, topic: str) -> list[dict[str, Any]]:
        return [json.loads(p) for t, p, _ in self.sent if t == topic]


class MqttSink:
    """paho-mqtt ≥ 2 · 백그라운드 재연결 · LWT(끊기면 브로커가 vision_lost 이벤트를 대신 보냄)."""

    def __init__(self, cfg: MqttConfig, log: Any = print) -> None:
        import paho.mqtt.client as mqtt

        self.log = log
        self.connected = threading.Event()
        self.client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2, client_id=cfg.client_id)
        if cfg.username:
            self.client.username_pw_set(cfg.username, os.environ.get(cfg.password_env) or None)
        if cfg.lwt:
            self.client.will_set(cfg.topics.events, dumps(lost_message(None, "mqtt_disconnect")), qos=1)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self._subs: dict[str, Callable[[], None]] = {}
        self._frame: Any = None     # 아직 나가는 중인 그림
        self._frame_t = 0.0
        self.client.reconnect_delay_set(1, 10)
        self.client.connect_async(cfg.host, cfg.port, keepalive=cfg.keepalive_s)
        self.client.loop_start()
        self.host = f"{cfg.host}:{cfg.port}"

    def _on_connect(self, client: Any, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        if not getattr(reason_code, "is_failure", False):
            self.connected.set()
            for topic in list(self._subs):
                client.subscribe(topic, qos=0)
            self.log(f"[mqtt] 연결됨 {self.host}")
        else:
            self.log(f"[mqtt] 연결 거절 {self.host}: {reason_code}")

    def _on_disconnect(self, client: Any, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        self.connected.clear()
        self._frame = None
        self.log(f"[mqtt] 끊김 {self.host}: {reason_code} (다시 연결 시도)")

    def _on_message(self, client: Any, userdata: Any, msg: Any) -> None:
        fn = self._subs.get(msg.topic)
        if fn is not None:
            fn()

    def subscribe(self, topic: str, fn: Callable[[], None]) -> None:
        self._subs[topic] = fn
        if self.connected.is_set():
            self.client.subscribe(topic, qos=0)

    def send_latest(self, topic: str, payload: str) -> bool:
        """그림처럼 큰 것 · 앞의 것이 아직 나가는 중이면 이번 것은 버림 (느린 와이파이에서 줄이 쌓이지 않게)."""
        now = time.monotonic()
        if not self.connected.is_set():
            return False
        if self._frame is not None and now - self._frame_t < 5.0 and not self._frame.is_published():
            return False
        info = self.client.publish(topic, payload, qos=0)
        self._frame, self._frame_t = (info, now) if info.rc == 0 else (None, now)
        return info.rc == 0

    def wait(self, timeout: float) -> bool:
        return self.connected.wait(timeout)

    def send(self, topic: str, payload: str, qos: int) -> None:
        self.client.publish(topic, payload, qos=qos)  # 연결 전이면 paho가 대기열에 넣음 (qos 0은 버려질 수 있음)

    def close(self) -> None:
        try:
            self.client.disconnect()  # 정상 종료 → LWT 안 보냄
        finally:
            self.client.loop_stop()


# ---------------------------------------------------------------- 보내기 + 속도 조절
class Publisher:
    def __init__(self, sink: Sink, cfg: MqttConfig) -> None:
        self.sink = sink
        self.cfg = cfg
        self._last_persons = -1e18
        self._last_status = -1e18
        self.count = {"persons": 0, "events": 0, "status": 0}

    def _due(self, last: float, now: float, hz: float) -> bool:
        return now - last >= 0.8 / hz  # 프레임 간격이 조금 흔들려도 5 Hz가 2.5 Hz로 떨어지지 않게

    def persons(self, ts: float, persons: Sequence[PersonState], now: float, force: bool = False) -> bool:
        """now = time.monotonic() · persons_hz보다 자주 부르면 건너뜀 → 보냈으면 True."""
        if not force and not self._due(self._last_persons, now, self.cfg.persons_hz):
            return False
        self._last_persons = now
        self.sink.send(self.cfg.topics.persons, dumps(persons_message(ts, persons)), self.cfg.qos.persons)
        self.count["persons"] += 1
        return True

    def event(self, ev: ZoneEvent) -> None:
        self.sink.send(self.cfg.topics.events, dumps(event_message(ev)), self.cfg.qos.events)
        self.count["events"] += 1

    def lost(self, ts: float, reason: str) -> None:
        self.sink.send(self.cfg.topics.events, dumps(lost_message(ts, reason)), self.cfg.qos.events)
        self.count["events"] += 1

    def status(self, ts: float, fps: float, markers: int, ok: bool, now: float, force: bool = False,
               k: float | None = None) -> bool:
        if not force and not self._due(self._last_status, now, self.cfg.status_hz):
            return False
        self._last_status = now
        self.sink.send(self.cfg.topics.status, dumps(status_message(ts, fps, markers, ok, k)), self.cfg.qos.status)
        self.count["status"] += 1
        return True

    def close(self) -> None:
        self.sink.close()


def make_publisher(cfg: MqttConfig, dry_run: bool, log: Any = print) -> Publisher:
    return Publisher(PrintSink() if dry_run else MqttSink(cfg, log), cfg)


# ---------------------------------------------------------------- 가짜 비전 (관제 화면 개발용)
def run_demo(cfg_path: str | None, dry_run: bool, seconds: float, hz: float = 10.0) -> int:
    from .config import load_config
    from .floor import zones_from_config
    from .stream import FrameStream
    from .track import Measurement, Tracker

    from . import demo

    cfg = load_config(cfg_path)
    pub = make_publisher(cfg.mqtt, dry_run, log=lambda s: print(s, file=sys.stderr))
    stream = FrameStream(cfg.stream, cfg.mqtt.topics, pub.sink, encode=demo.encode)
    tracker = Tracker(cfg.tracker, zones_from_config(cfg.zones), cfg.mat.k)
    t0 = time.monotonic()
    i = 0
    try:
        while True:
            now = time.monotonic()
            t = now - t0
            if t > seconds:
                break
            meas = [Measurement(x, y, 0.8) for x, y in demo_measurements(t, cfg.mat.k)]
            ts = time.time()
            for ev in tracker.update(meas, t, ts):
                pub.event(ev)
            pub.persons(ts, tracker.persons(t), now)
            pub.status(ts, hz, 4, True, now, k=cfg.mat.k)
            if stream.due(now):
                img, boxes = demo.picture(t)
                stream.send(img, boxes, ts, now)
            i += 1
            time.sleep(max(0.0, t0 + i / hz - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        pub.close()
    print(f"보낸 메시지: {pub.count}", file=sys.stderr)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vision.publish",
                                 description="vision/* MQTT 메시지 · --demo = 하드웨어 없이 관제 화면 개발용 가짜 비전")
    ap.add_argument("--demo", action="store_true", help="시연 순서대로 움직이는 가짜 사람 3명")
    ap.add_argument("--config")
    ap.add_argument("--dry-run", action="store_true", help="브로커 대신 화면에 `주제 JSON` 줄")
    ap.add_argument("--seconds", type=float, default=60.0)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if not a.demo:
        ap.print_help()
        return 0
    return run_demo(a.config, a.dry_run, a.seconds)


if __name__ == "__main__":
    raise SystemExit(main())
