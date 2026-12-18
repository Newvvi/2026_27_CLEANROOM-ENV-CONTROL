"""dashboard 서비스 — 관제 서버 (REST + WebSocket · 화면 파일은 static/)."""

from __future__ import annotations

import threading

from common.bus import Bus
from common.config import Config


def run(bus: Bus, cfg: Config, stop_event: threading.Event) -> None:
    from .service import run as _run  # uvicorn · fastapi는 쓸 때만 불러요

    _run(bus, cfg, stop_event)


__all__ = ["run"]
