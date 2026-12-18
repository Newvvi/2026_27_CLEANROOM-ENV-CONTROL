"""가짜 메가 서비스 — `run(bus, cfg, stop_event)` (devrun · 파이에서 메가 없이 시험)."""

from __future__ import annotations

import threading

from common.bus import Bus
from common.config import Config
from common.service import StatusPublisher

from .fake_mega import Faults, FakeMegaServer, MegaModel, SimConfig

__all__ = ["Faults", "FakeMegaServer", "MegaModel", "SimConfig", "run", "server_from_config"]


def server_from_config(cfg: Config, faults: Faults | None = None) -> FakeMegaServer:
    s = cfg.section("sim")
    sim_cfg = SimConfig(
        boot_ms=int(s.get("boot_ms", 500)),
        servo_ms=int(s.get("servo_ms", 800)),
        manual_timeout_s=float(s.get("manual_timeout_s", 600)),
        link_timeout_s=float(s.get("link_timeout_s", 3.0)),
        person=bool(s.get("person", False)),
        walk_ms=int(s.get("walk_ms", 1500)),
    )
    return FakeMegaServer(
        str(s.get("host", "127.0.0.1")), int(s.get("port", 7000)), sim_cfg, faults,
        seed=s.get("seed"),
    )


def run(bus: Bus, cfg: Config, stop_event: threading.Event) -> None:
    server = server_from_config(cfg)
    server.start()
    status = StatusPublisher(bus, "sim")
    status.set("online", url=server.url, person=server.cfg.person)
    try:
        while not stop_event.wait(1.0):
            status.tick(connections=server.stats["connections"], mode=server.model.mode, phase=server.model.phase)
    finally:
        server.stop()
        status.offline()
