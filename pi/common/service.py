"""서비스 공통 — `run(bus, cfg, stop_event)` 약속 · 상태 알림 · `python -m <서비스>` 진입점."""

from __future__ import annotations

import argparse
import logging
import os
import signal
import socket
import sys
import threading
import time
from typing import Any, Callable

from . import __version__, topics
from .bus import Bus, LocalBus, make_bus
from .config import Config, load_config, parse_set_args

RunFn = Callable[[Bus, Config, threading.Event], None]
log = logging.getLogger(__name__)


class StatusPublisher:
    """`cr/sys/status/<서비스>` (retained) — 상태가 바뀌거나 period마다."""

    def __init__(self, bus: Bus, service: str, period_s: float = 5.0) -> None:
        self.bus = bus
        self.service = service
        self.period_s = period_s
        self.state = "starting"
        self.detail: dict[str, Any] = {}
        self._started = time.monotonic()
        self._last = 0.0

    def set(self, state: str | None = None, **detail: Any) -> None:
        if state:
            self.state = state
        self.detail.update(detail)
        self.publish()

    def tick(self, **detail: Any) -> None:
        self.detail.update(detail)
        if time.monotonic() - self._last >= self.period_s:
            self.publish()

    def publish(self) -> None:
        self._last = time.monotonic()
        self.bus.publish(
            topics.sys_status(self.service),
            {
                "service": self.service,
                "state": self.state,
                "pid": os.getpid(),
                "host": socket.gethostname(),
                "version": __version__,
                "uptime_s": round(time.monotonic() - self._started, 1),
                **self.detail,
            },
            retain=True,
        )

    def offline(self, reason: str = "stop") -> None:
        self.state = "offline"
        self.detail["reason"] = reason
        self.publish()


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(errors="replace")
            except (OSError, ValueError):
                pass


def base_parser(name: str, description: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=f"python -m {name}", description=description)
    p.add_argument("--config", help="덮어쓸 설정 JSON 파일")
    p.add_argument("--env-file", help=".env 경로 (기본 pi/.env · CR_ENV_FILE)")
    p.add_argument("--set", action="append", metavar="KEY=VALUE", help="설정 하나 덮어쓰기 (예: collector.port=socket://127.0.0.1:7000)")
    p.add_argument("--local-bus", action="store_true", help="MQTT 대신 이 프로세스 안 버스 (혼자 시험할 때)")
    p.add_argument("--log-level", default="INFO")
    return p


def service_main(name: str, run: RunFn, description: str, argv: list[str] | None = None) -> int:
    """systemd · 터미널에서 서비스 하나 실행 — SIGTERM · Ctrl+C면 stop_event."""
    args = base_parser(name, description).parse_args(argv)
    setup_logging(args.log_level)
    cfg = load_config(args.config, env_file=args.env_file, overrides=parse_set_args(args.set))
    bus: Bus = LocalBus(name) if args.local_bus else make_bus(cfg, name)
    stop = threading.Event()

    def _stop(signum: int, _frame: Any) -> None:
        log.info("신호 %s → 정지", signum)
        stop.set()

    signal.signal(signal.SIGINT, _stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _stop)
    try:
        run(bus, cfg, stop)
        return 0
    except Exception:  # noqa: BLE001 — systemd가 다시 시작하도록 코드 1
        log.exception("%s 멈춤", name)
        return 1
    finally:
        bus.close()
