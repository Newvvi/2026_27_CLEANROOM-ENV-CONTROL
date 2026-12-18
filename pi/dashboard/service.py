"""dashboard 서비스 실행 — uvicorn을 이 스레드에서 · stop_event가 오면 멈춤."""

from __future__ import annotations

import logging
import threading

import uvicorn

from common.bus import Bus
from common.config import Config
from common.service import StatusPublisher

from .app import create_app

log = logging.getLogger(__name__)


def run(bus: Bus, cfg: Config, stop_event: threading.Event) -> None:
    app = create_app(bus, cfg)
    ctx = app.state.ctx
    d = cfg.section("dashboard")
    host, port = str(d.get("host", "0.0.0.0")), int(d.get("port", 8080))
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning", access_log=False))
    status = StatusPublisher(bus, "dashboard")
    status.set("online", port=port, login_enabled=ctx.auth.enabled)
    recheck = float(cfg.get("clock.recheck_s", 30.0))

    def watch() -> None:
        waited = 0.0
        while not stop_event.wait(1.0):
            waited += 1.0
            if waited >= recheck:  # NTP가 붙는 경우 등
                waited = 0.0
                ctx.clock.publish_status()
            status.tick(ws_clients=len(ctx.hub.clients))
        server.should_exit = True

    threading.Thread(target=watch, name="dashboard-watch", daemon=True).start()
    log.info("관제 서버: http://%s:%s (API 문서 /api/docs)", host, port)
    try:
        server.run()
    except SystemExit as exc:  # uvicorn은 포트를 못 열면 sys.exit(1)
        raise RuntimeError(f"관제 서버를 열 수 없음 ({host}:{port})") from exc
    finally:
        ctx.live.stop()
        status.offline()
