"""`python -m collector` (pi/ 에서) — 예: `--set collector.port=socket://127.0.0.1:7000 --local-bus`."""

from common.service import service_main

from .service import run

if __name__ == "__main__":
    raise SystemExit(service_main("collector", run, "메가 ↔ 버스 다리 · 기록 · 경보 · 명령"))
