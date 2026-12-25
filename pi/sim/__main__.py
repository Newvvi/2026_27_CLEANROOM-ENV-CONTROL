"""`python -m sim` — 가짜 메가 혼자 실행 (pi/ 에서)."""

from __future__ import annotations

import argparse
import logging
import time

from common.service import setup_logging

from .fake_mega import Faults, FakeMegaServer, SimConfig

log = logging.getLogger("sim")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m sim", description="가짜 메가 (메가_라즈베리파이_메시지_형식.md v0.3) — TCP 서버")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=7000)
    p.add_argument("--demo", action="store_true", help="사람 모형 켜기 (문이 열리면 걸어서 지나감)")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--boot-ms", type=int, default=500, help="연결(리셋) 뒤 hello까지")
    p.add_argument("--servo-ms", type=int, default=800, help="서보 하나가 움직이는 시간 (가정)")
    p.add_argument("--manual-timeout-s", type=float, default=600, help="수동 시간 제한 (slow 벡터는 짧게)")
    p.add_argument("--link-timeout-s", type=float, default=3.0)
    p.add_argument("--real-times", action="store_true", help="켜는 순서 · 준비됨을 진짜 시간으로 (팬 먼저 30초 · 준비됨 30초)")
    p.add_argument("--no-reset-on-connect", action="store_true", help="연결해도 리셋하지 않음 (DTR 끔 흉내)")
    g = p.add_argument_group("고장 흉내")
    g.add_argument("--drop-ack", type=float, default=0, metavar="PCT", help="ack를 버림 (명령은 실행)")
    g.add_argument("--drop-cmd", type=float, default=0, metavar="PCT", help="받은 명령 줄을 버림 (실행 안 함)")
    g.add_argument("--garbage", type=float, default=0, metavar="PCT", help="깨진 줄을 섞음")
    g.add_argument("--slow-ack", type=int, default=0, metavar="MS", help="ack를 늦게 보냄")
    g.add_argument("--null-pct", type=float, default=0, metavar="PCT", help="숫자 값을 null로 (센서 오류)")
    g.add_argument("--reset-after", type=float, default=None, metavar="S", help="연결 N초 뒤 메가 재시작 (한 번)")
    g.add_argument("--silence-after", type=float, default=None, metavar="S", help="연결 N초 뒤 조용히")
    g.add_argument("--silence-for", type=float, default=5.0, metavar="S")
    g.add_argument("--dist-dead-after", type=float, default=None, metavar="S", help="켜진 뒤 N초부터 거리 센서 값 없음 (fault)")
    g.add_argument("--dist-dead-for", type=float, default=10.0, metavar="S")
    p.add_argument("--log-level", default="INFO")
    a = p.parse_args(argv)
    setup_logging(a.log_level)

    cfg = SimConfig(boot_ms=a.boot_ms, servo_ms=a.servo_ms, manual_timeout_s=a.manual_timeout_s,
                    link_timeout_s=a.link_timeout_s, person=a.demo, real_times=a.real_times)
    faults = Faults(drop_ack_pct=a.drop_ack, drop_cmd_pct=a.drop_cmd, garbage_pct=a.garbage, slow_ack_ms=a.slow_ack,
                    null_pct=a.null_pct, reset_after_s=a.reset_after, silence_after_s=a.silence_after,
                    silence_for_s=a.silence_for, dist_dead_after_s=a.dist_dead_after,
                    dist_dead_for_s=a.dist_dead_for)
    server = FakeMegaServer(a.host, a.port, cfg, faults, seed=a.seed, reset_on_connect=not a.no_reset_on_connect)
    server.start()
    print(f"가짜 메가: {server.url}  (Ctrl+C로 끝)", flush=True)
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
