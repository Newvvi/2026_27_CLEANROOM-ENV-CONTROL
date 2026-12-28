"""`python -m dashboard.dev` (pi/ 에서) — collector + 관제 서버를 **한 프로세스**에서 (MQTT 없이 · 개발용).

mosquitto가 없는 노트북(윈도우)에서 화면을 만들 때 써요. 버스는 이 프로세스 안 LocalBus 하나를 같이 써요.
파이에서는 쓰지 않아요 — 서비스는 systemd로 따로 (pi/deploy/README.md).

    python -m sim                                             # 창 1 · 가짜 메가
    python -m dashboard.dev --set collector.port=socket://127.0.0.1:7000   # 창 2 → http://127.0.0.1:8080
    …  --demo-vision   # 가짜 사람 3명과 가짜 영상까지 (비전 파이 없이 · 그림은 Pillow가 있을 때)
"""

from __future__ import annotations

import functools
import json
import logging
import threading
from collections.abc import Callable

from common.bus import Bus
from common.config import Config
from common.service import service_main

from . import run as run_dashboard

log = logging.getLogger("dashboard.dev")


class BusSink:
    """비전 메시지를 이 프로세스 안 버스로 (vision.publish의 보내는 곳 모양)."""

    def __init__(self, bus: Bus) -> None:
        self.bus = bus

    def send(self, topic: str, payload: str, qos: int = 0) -> None:
        self.bus.publish(topic, json.loads(payload))

    def send_latest(self, topic: str, payload: str) -> bool:
        self.send(topic, payload)
        return True

    def subscribe(self, topic: str, fn: Callable[[], None]) -> None:
        self.bus.subscribe(topic, lambda _topic, _p: fn())

    def close(self) -> None:
        pass


def start_demo_vision(bus: Bus, stop_event: threading.Event) -> threading.Thread:
    from vision import demo
    from vision.config import default_config
    from vision.publish import Publisher
    from vision.stream import FrameStream

    cfg, sink = default_config(), BusSink(bus)
    stream = FrameStream(cfg.stream, cfg.mqtt.topics, sink, encode=demo.encode, log=log.warning)
    t = threading.Thread(target=demo.run, args=(Publisher(sink, cfg.mqtt), stream, cfg, stop_event),
                         name="demo-vision", daemon=True)
    t.start()
    return t


def run_both(bus: Bus, cfg: Config, stop_event: threading.Event, demo_vision: bool = False) -> None:
    from collector import run as run_collector

    failed: list[BaseException] = []

    def collector() -> None:
        try:
            run_collector(bus, cfg, stop_event)
        except BaseException as exc:  # noqa: BLE001 — 같이 멈추게
            log.exception("collector 멈춤")
            failed.append(exc)
            stop_event.set()

    t = threading.Thread(target=collector, name="collector", daemon=True)
    t.start()
    if demo_vision:
        log.info("가짜 비전 켜짐 (사람 위치와 영상이 모두 가짜)")
        start_demo_vision(bus, stop_event)
    try:
        run_dashboard(bus, cfg, stop_event)
    finally:
        stop_event.set()
        t.join(timeout=10)
    if failed:
        raise RuntimeError("collector 멈춤") from failed[0]


def main(argv: list[str] | None = None) -> int:
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    if "--local-bus" not in args:  # 한 프로세스라 늘 LocalBus
        args.append("--local-bus")
    demo = "--demo-vision" in args
    args = [a for a in args if a != "--demo-vision"]
    return service_main("dashboard.dev", functools.partial(run_both, demo_vision=demo), "collector + 관제 서버 한 프로세스 (개발용 · MQTT 없이)", args)


if __name__ == "__main__":
    raise SystemExit(main())
