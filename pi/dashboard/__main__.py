"""`python -m dashboard` (pi/ 에서)."""

from common.service import service_main

from . import run

if __name__ == "__main__":
    raise SystemExit(service_main("dashboard", run, "관제 서버 (REST + WebSocket)"))
