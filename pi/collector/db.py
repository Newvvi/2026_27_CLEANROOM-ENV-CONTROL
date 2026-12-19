"""기록 DB (SQLite) — 표 모양 · 읽기 질의 (dashboard도 이 모듈로 읽어요 · 쓰기는 collector 하나).

`q` (시각 품질): 1 시각 맞음 · 0 시각 미동기(이번 부팅 · 고칠 수 있음) · 2 시각 맞춘 뒤 고침 · 3 지난 부팅의 미동기
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = 1
Q_OK, Q_UNSYNCED, Q_CORRECTED, Q_STALE_BOOT = 1, 0, 2, 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS tags(id INTEGER PRIMARY KEY, tag TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS samples(ts REAL NOT NULL, tag_id INTEGER NOT NULL, v REAL, s TEXT, q INTEGER NOT NULL DEFAULT 1);
CREATE INDEX IF NOT EXISTS samples_tag_ts ON samples(tag_id, ts);
CREATE INDEX IF NOT EXISTS samples_unsynced ON samples(q) WHERE q = 0;
CREATE TABLE IF NOT EXISTS agg_1m(tag_id INTEGER NOT NULL, ts REAL NOT NULL, n INTEGER NOT NULL, vmin REAL, vmax REAL,
  vavg REAL, vlast REAL, q INTEGER NOT NULL DEFAULT 1, PRIMARY KEY(tag_id, ts)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS agg_1m_ts ON agg_1m(ts);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL NOT NULL, ms INTEGER, src TEXT, name TEXT, why TEXT,
  data TEXT, q INTEGER NOT NULL DEFAULT 1);
CREATE INDEX IF NOT EXISTS events_ts ON events(ts);
CREATE TABLE IF NOT EXISTS commands(id INTEGER PRIMARY KEY, ts REAL NOT NULL, ts_done REAL, rid TEXT, mega_id INTEGER,
  op TEXT, k TEXT, v TEXT, who TEXT, src TEXT, reason TEXT, state TEXT, ok INTEGER, why TEXT, dup INTEGER,
  tries INTEGER, latency_ms INTEGER, q INTEGER NOT NULL DEFAULT 1);
CREATE INDEX IF NOT EXISTS commands_ts ON commands(ts);
CREATE INDEX IF NOT EXISTS commands_rid ON commands(rid);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts REAL NOT NULL, who TEXT, action TEXT, target TEXT,
  reason TEXT, result TEXT, data TEXT, q INTEGER NOT NULL DEFAULT 1);
CREATE INDEX IF NOT EXISTS audit_ts ON audit(ts);
CREATE TABLE IF NOT EXISTS alarm_history(id INTEGER PRIMARY KEY, ts REAL NOT NULL, alarm TEXT, action TEXT, state TEXT,
  prev TEXT, active INTEGER, priority INTEGER, value TEXT, lim TEXT, msg TEXT, first_out INTEGER, who TEXT,
  note TEXT, q INTEGER NOT NULL DEFAULT 1);
CREATE INDEX IF NOT EXISTS alarm_history_ts ON alarm_history(ts);
CREATE TABLE IF NOT EXISTS access_log(id INTEGER PRIMARY KEY, ts REAL NOT NULL, card TEXT, action TEXT, result TEXT,
  reason TEXT, source TEXT, seq TEXT, q INTEGER NOT NULL DEFAULT 1);
CREATE INDEX IF NOT EXISTS access_log_ts ON access_log(ts);
CREATE TABLE IF NOT EXISTS clock_events(id INTEGER PRIMARY KEY, ts REAL NOT NULL, delta_s REAL, browser_offset_s REAL,
  source TEXT, who TEXT, boot_id TEXT, corrected_rows INTEGER);
"""

LOG_TABLES = ("events", "commands", "audit", "alarm_history", "access_log")


def connect(path: Path, *, readonly: bool = False) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    if readonly:
        conn.execute("PRAGMA query_only=ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(SCHEMA)
    conn.execute("INSERT OR IGNORE INTO meta(key, value) VALUES('schema', ?)", (str(SCHEMA_VERSION),))
    conn.commit()


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return None if row is None else str(row[0])


def tag_id(conn: sqlite3.Connection, tag: str) -> int | None:
    row = conn.execute("SELECT id FROM tags WHERE tag=?", (tag,)).fetchone()
    return None if row is None else int(row[0])


def _f(x: Any) -> float | None:
    return None if x is None else float(x)


def trend(conn: sqlite3.Connection, tags: Iterable[str], t0: float, t1: float, points: int = 600) -> dict[str, Any]:
    """기간 [t0, t1) · 칸 `points`개로 줄여요 — 칸마다 평균 · 최소 · 최대 (튀는 값이 사라지지 않게).

    칸이 60초보다 넓으면 1분 집계(agg_1m), 아니면 원본(samples). 글자 값(문 상태 등)은 바뀐 순간 목록.
    """
    points = max(10, min(int(points), 5000))
    span = max(1.0, t1 - t0)
    bucket = max(1.0, span / points)
    use_agg = bucket >= 60
    if use_agg:
        bucket = 60.0 * max(1, round(bucket / 60))
    out: dict[str, Any] = {"from": t0, "to": t1, "bucket_s": bucket, "source": "1m" if use_agg else "raw", "series": {}}
    for tag in tags:
        tid = tag_id(conn, tag)
        if tid is None:
            out["series"][tag] = {"t": [], "avg": [], "min": [], "max": [], "n": [], "q": []}
            continue
        rows: list[sqlite3.Row] = []
        if use_agg:
            rows = conn.execute(
                "SELECT CAST((ts-?)/? AS INTEGER) b, MIN(vmin), MAX(vmax), SUM(vavg*n)/SUM(n), SUM(n), MIN(q) "
                "FROM agg_1m WHERE tag_id=? AND ts>=? AND ts<? GROUP BY b ORDER BY b",
                (t0, bucket, tid, t0, t1),
            ).fetchall()
        if not rows:
            rows = conn.execute(
                "SELECT CAST((ts-?)/? AS INTEGER) b, MIN(v), MAX(v), AVG(v), COUNT(v), MIN(q) "
                "FROM samples WHERE tag_id=? AND ts>=? AND ts<? AND v IS NOT NULL GROUP BY b ORDER BY b",
                (t0, bucket, tid, t0, t1),
            ).fetchall()
        series: dict[str, Any] = {
            "t": [round(t0 + r[0] * bucket, 3) for r in rows],
            "min": [_f(r[1]) for r in rows],
            "max": [_f(r[2]) for r in rows],
            "avg": [None if r[3] is None else round(float(r[3]), 4) for r in rows],
            "n": [int(r[4] or 0) for r in rows],
            "q": [int(r[5]) for r in rows],
        }
        if not rows:
            changes: list[list[Any]] = []
            last: Any = object()
            for ts, s in conn.execute(
                "SELECT ts, s FROM samples WHERE tag_id=? AND ts>=? AND ts<? AND s IS NOT NULL ORDER BY ts LIMIT 20000",
                (tid, t0, t1),
            ):
                if s != last:
                    changes.append([ts, s])
                    last = s
            if changes:
                series = {"changes": changes}
        out["series"][tag] = series
    return out


def _json(text: Any) -> Any:
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return text


def _rows(conn: sqlite3.Connection, sql: str, args: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def list_table(
    conn: sqlite3.Connection, table: str, *, t0: float | None = None, t1: float | None = None, limit: int = 200,
) -> list[dict[str, Any]]:
    if table not in LOG_TABLES:
        raise ValueError(table)
    lo = -math.inf if t0 is None else t0
    hi = math.inf if t1 is None else t1
    rows = _rows(conn, f"SELECT * FROM {table} WHERE ts>=? AND ts<? ORDER BY ts DESC LIMIT ?", (lo, hi, int(limit)))
    for r in rows:
        if "data" in r:
            r["data"] = _json(r["data"])
        if table == "commands" and r.get("v") is not None:
            r["v"] = _json(r["v"])
    return rows


def timeline(
    conn: sqlite3.Connection, *, t0: float | None = None, t1: float | None = None,
    kinds: Iterable[str] = ("evt", "cmd", "alarm", "access", "audit"), limit: int = 200,
) -> list[dict[str, Any]]:
    """경보 · 명령 · 출입 · 이벤트를 한 시간선에 (control-system.md 7장 🔔) — 최신이 앞."""
    table_of = {"evt": "events", "cmd": "commands", "alarm": "alarm_history", "access": "access_log", "audit": "audit"}
    items: list[dict[str, Any]] = []
    for kind in kinds:
        table = table_of.get(kind)
        if table is None:
            continue
        for r in list_table(conn, table, t0=t0, t1=t1, limit=limit):
            items.append(_normalize(kind, r))
    items.sort(key=lambda x: x["ts"], reverse=True)
    return items[:limit]


def _normalize(kind: str, r: dict[str, Any]) -> dict[str, Any]:
    if kind == "evt":
        src, name, text = r.get("src"), r.get("name"), r.get("why") or ""
    elif kind == "cmd":
        src, name = r.get("src"), r.get("op")
        text = f"{r.get('k') or ''} {'' if r.get('v') is None else r.get('v')} → {r.get('state')} {r.get('why') or ''}".strip()
    elif kind == "alarm":
        src, name, text = "alarm", r.get("alarm"), f"{r.get('action')} → {r.get('state')} {r.get('msg') or ''}".strip()
    elif kind == "access":
        src, name, text = "access", r.get("action"), f"{r.get('card') or ''} {r.get('result') or ''} {r.get('reason') or ''}".strip()
    else:
        src, name, text = "audit", r.get("action"), f"{r.get('target') or ''} {r.get('result') or ''}".strip()
    return {"ts": r["ts"], "kind": kind, "src": src, "name": name, "text": text, "q": r.get("q", 1), "row": r}


def db_info(conn: sqlite3.Connection, path: Path) -> dict[str, Any]:
    size = sum(p.stat().st_size for p in (path, Path(f"{path}-wal"), Path(f"{path}-shm")) if p.exists())
    first = conn.execute("SELECT ts FROM samples ORDER BY rowid LIMIT 1").fetchone()
    last = conn.execute("SELECT ts FROM samples ORDER BY rowid DESC LIMIT 1").fetchone()
    approx = conn.execute("SELECT MAX(rowid) FROM samples").fetchone()
    unsynced = conn.execute("SELECT COUNT(*) FROM samples WHERE q=0").fetchone()
    return {
        "path": path.name,
        "bytes": size,
        "samples_approx": int(approx[0] or 0),
        "first_ts": None if first is None else first[0],
        "last_ts": None if last is None else last[0],
        "unsynced_rows": int(unsynced[0] or 0),
        "tags": int(conn.execute("SELECT COUNT(*) FROM tags").fetchone()[0]),
    }
