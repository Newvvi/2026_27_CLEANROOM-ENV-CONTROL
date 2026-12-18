"""collector 서비스 — 메가 USB 시리얼 ↔ 버스 · 기록(SQLite) · 경보 · 명령 전달.

`collector.db` · `collector.export`는 dashboard도 읽기용으로 써요 (시리얼 모듈을 불러오지 않게 run은 늦게 불러요).
"""

from __future__ import annotations

import threading

from common.bus import Bus
from common.config import Config


def run(bus: Bus, cfg: Config, stop_event: threading.Event) -> None:
    from .service import run as _run

    _run(bus, cfg, stop_event)


__all__ = ["run"]
