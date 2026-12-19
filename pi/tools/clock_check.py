"""시각 고침 회귀 시험 — 미동기 상태에서 파이 시각이 점프한 뒤 확인이 와도 줄이 미래로 가지 않는지 (가짜 시계 · 임시 DB).

    python -m tools.clock_check            # pi/ 에서 · 몇 초 · 끝 코드 0이면 통과

시나리오: 시각 미동기로 60초 기록 → 벽시계 +86400초 점프 → 1초 뒤 브라우저 시각 맞춤(clock_ok) → 60초 더 기록.
확인: ① 미래 줄 없음 ② 점프 전 줄은 점프만큼 옮겨짐 ③ q=0 남지 않음 ④ 1분 집계 n = 원본 개수 (분마다).
"""

from __future__ import annotations

import sqlite3
import tempfile
import time
from pathlib import Path

from common import timeutil, topics
from common.bus import LocalBus
from common.config import load_config

JUMP_S = 86400.0


class FakeClock:
    def __init__(self, wall0: float) -> None:
        self.mono_t = 1000.0
        self.offset = wall0 - self.mono_t

    def mono(self) -> float:
        return self.mono_t

    def wall(self) -> float:
        return self.mono_t + self.offset


def _no_port(*_a: object, **_k: object) -> object:
    raise OSError("시험: 포트 없음")


def run_scenario(db: Path, *, sync_gap_s: float = 1.0) -> list[str]:
    from collector.service import Collector

    clock = FakeClock(time.time() - (120.0 + sync_gap_s + JUMP_S))  # 맞춘 뒤 시각 ≈ 지금
    time.time = clock.wall  # 버스 메시지 ts(StatusPublisher 등)도 같은 가짜 벽시계로 — 한 파이 안의 서비스처럼
    bid = timeutil.boot_id()
    status = timeutil.ClockStatus(False, "unsynced", None, bid)
    cfg = load_config(read_local=False, environ={}).with_overrides({
        "paths.db": str(db), "paths.export_dir": str(db.parent / "export"),
        "historian.export_daily": False, "collector.port": "socket://127.0.0.1:9",
    })
    bus = LocalBus("clock_check", sync=True)
    col = Collector(bus, cfg, wall=clock.wall, mono=clock.mono, opener=_no_port, clock_status_fn=lambda: status)
    col.start()
    ms = 0

    def second() -> None:
        nonlocal ms
        clock.mono_t += 1.0
        ms += 1000
        col._handle_line(f'{{"t":"hb","ms":{ms},"mode":"auto","loop":2,"lmax":20,"ram":2200}}'.encode())
        col._handle_line(f'{{"t":"tel","ms":{ms + 100},"src":"air","v":{{"dp_pa":{10 + ms % 7000 / 1000}}}}}'.encode())
        col.step()

    for _ in range(60):
        second()
    jump_wall = clock.wall()
    clock.offset += JUMP_S  # 누군가 시각을 맞춤 (cr-settime)
    t_sync = 0.0
    while t_sync < sync_gap_s:
        second()
        t_sync += 1.0
    bus.publish(topics.SYS_CLOCK, {"clock_ok": True, "source": "browser", "applied": True, "offset_s": JUMP_S,
                                   "boot_id": bid, "by": "clock_check", "ts": clock.wall()})
    for _ in range(60):
        second()
    end_wall = clock.wall()
    col.close()
    bus.close()

    problems: list[str] = []
    conn = sqlite3.connect(str(db))
    for table in ("samples", "events", "agg_1m"):
        hi = conn.execute(f"SELECT MAX(ts) FROM {table}").fetchone()[0]
        if hi is not None and hi > end_wall + 1.0:
            problems.append(f"{table}: 미래 줄 (max ts가 끝 시각보다 {hi - end_wall:+.0f}초)")
        q0 = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE q=0").fetchone()[0]
        if q0:
            problems.append(f"{table}: q=0 {q0}줄 남음")
    old = conn.execute("SELECT COUNT(*) FROM samples WHERE ts < ?", (jump_wall + 1.0,)).fetchone()[0]
    if old:
        problems.append(f"samples: 점프 전 시각 그대로인 줄 {old}개 (옮겨지지 않음)")
    lo = conn.execute("SELECT MIN(ts) FROM samples").fetchone()[0]
    if lo is None or abs(lo - (jump_wall - 60 + JUMP_S)) > 3.0:
        problems.append(f"samples: 첫 줄 시각이 예상과 다름 ({lo})")
    bad = conn.execute(
        "SELECT a.tag_id, a.ts, a.n, COUNT(s.v) FROM agg_1m a LEFT JOIN samples s ON s.tag_id = a.tag_id "
        "AND s.ts >= a.ts AND s.ts < a.ts + 60 AND s.v IS NOT NULL GROUP BY a.tag_id, a.ts HAVING a.n != COUNT(s.v)"
    ).fetchall()
    if bad:
        problems.append(f"agg_1m: n이 원본 개수와 다른 분 {len(bad)}개 (예: {bad[0]})")
    conn.close()
    return problems


def main() -> int:
    real_time = time.time
    with tempfile.TemporaryDirectory(prefix="cr-clock-") as tmp:
        try:
            problems = run_scenario(Path(tmp) / "clock.db")
        finally:
            time.time = real_time
    for p in problems:
        print("FAIL", p)
    print("통과" if not problems else f"실패 {len(problems)}")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
