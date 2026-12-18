"""CSV 내보내기 — 하루치 원본(좁은 표) · 1분 평균(넓은 표 · 열 이름에 단위).

파일: `YYYYMMDD_historian_raw.csv` · `YYYYMMDD_historian_1m.csv` (AGENTS.md 5장 이름 규칙).
"""

from __future__ import annotations

import csv
import datetime as dt
import sqlite3
from pathlib import Path
from typing import IO, Iterable

from common import timeutil
from common.channels import ChannelRegistry


def write_raw(conn: sqlite3.Connection, t0: float, t1: float, fh: IO[str], tags: Iterable[str] | None = None) -> int:
    w = csv.writer(fh)
    w.writerow(["time_local", "ts_s", "tag", "value", "text", "clock_q"])
    tag_list = list(tags or [])
    sql = ("SELECT s.ts, t.tag, s.v, s.s, s.q FROM samples s JOIN tags t ON t.id = s.tag_id "
           "WHERE s.ts>=? AND s.ts<?")
    args: list[object] = [t0, t1]
    if tag_list:
        sql += f" AND t.tag IN ({','.join('?' * len(tag_list))})"
        args += tag_list
    n = 0
    for ts, tag, v, s, q in conn.execute(sql + " ORDER BY s.ts", args):
        w.writerow([timeutil.iso(ts), f"{ts:.3f}", tag, "" if v is None else v, s or "", q])
        n += 1
    return n


def write_wide_1m(conn: sqlite3.Connection, t0: float, t1: float, fh: IO[str], channels: ChannelRegistry,
                  tags: Iterable[str] | None = None) -> int:
    tag_list = list(tags or [])
    rows = conn.execute(
        "SELECT a.ts, t.tag, a.vavg, a.q FROM agg_1m a JOIN tags t ON t.id = a.tag_id WHERE a.ts>=? AND a.ts<? ORDER BY a.ts",
        (t0, t1),
    ).fetchall()
    present = sorted({r[1] for r in rows if not tag_list or r[1] in tag_list})
    cols = []
    for tag in present:
        ch = channels.get(tag)
        cols.append(ch.csv_column() if ch else tag.replace(".", "_"))
    w = csv.writer(fh)
    w.writerow(["time_local", "ts_s", "clock_q", *cols])
    by_ts: dict[float, dict[str, float]] = {}
    q_of: dict[float, int] = {}
    for ts, tag, vavg, q in rows:
        if tag in present:
            by_ts.setdefault(ts, {})[tag] = vavg
            q_of[ts] = min(q_of.get(ts, q), q)
    for ts in sorted(by_ts):
        vals = by_ts[ts]
        w.writerow([timeutil.iso(ts), f"{ts:.0f}", q_of[ts],
                    *["" if vals.get(t) is None else round(vals[t], 3) for t in present]])
    return len(by_ts)


def export_day(conn: sqlite3.Connection, day: dt.date, out_dir: Path, channels: ChannelRegistry) -> list[Path]:
    """하루치 두 파일 (이미 있거나 그날 기록이 없으면 건너뜀)."""
    t0, t1 = timeutil.local_day_bounds(day)
    if conn.execute("SELECT 1 FROM agg_1m WHERE ts>=? AND ts<? LIMIT 1", (t0, t1)).fetchone() is None:
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = day.strftime("%Y%m%d")
    made: list[Path] = []
    raw_path = out_dir / f"{stamp}_historian_raw.csv"
    if not raw_path.exists():
        with raw_path.open("w", newline="", encoding="utf-8") as fh:
            write_raw(conn, t0, t1, fh)
        made.append(raw_path)
    wide_path = out_dir / f"{stamp}_historian_1m.csv"
    if not wide_path.exists():
        with wide_path.open("w", newline="", encoding="utf-8") as fh:
            write_wide_1m(conn, t0, t1, fh, channels)
        made.append(wide_path)
    return made
