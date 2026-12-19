"""`python -m dashboard.dev` (pi/ 에서) — collector + 관제 서버를 **한 프로세스**에서 (MQTT 없이 · 개발용).

mosquitto가 없는 노트북(윈도우)에서 화면을 만들 때 써요. 버스는 이 프로세스 안 LocalBus 하나를 같이 써요.
파이에서는 쓰지 않아요 — 서비스는 systemd로 따로 (pi/deploy/README.md).

    python -m sim                                             # 창 1 · 가짜 메가
    python -m dashboard.dev --set collector.port=socket://127.0.0.1:7000   # 창 2 → http://127.0.0.1:8080
"""

from __future__ import annotations

import logging
import threading

from common.bus import Bus
from common.config import Config
from common.service import service_main

from . import run as run_dashboard

log = logging.getLogger("dashboard.dev")


def run_both(bus: Bus, cfg: Config, stop_event: threading.Event) -> None:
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
    return service_main("dashboard.dev", run_both, "collector + 관제 서버 한 프로세스 (개발용 · MQTT 없이)", args)


if __name__ == "__main__":
    raise SystemExit(main())
