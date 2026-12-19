"""기록기 — SQLite(WAL)에 묶어서 쓰기 (스레드 하나) · 1분 집계 · 보관 기간 · 시각 고침.

쓰기 함수는 줄에 넣기만 하고 바로 돌아와요 (collector 루프를 막지 않음). 쓰기는 이 스레드 하나뿐이에요.
"""

from __future__ import annotations

import json
import logging
import math
import queue
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Callable, TypeVar

from common import timeutil

from .db import LOG_TABLES, Q_CORRECTED, Q_STALE_BOOT, Q_UNSYNCED, connect, get_meta, init_schema

log = logging.getLogger(__name__)
T = TypeVar("T")


class _Future:
    def __init__(self) -> None:
        self._ev = threading.Event()
        self._value: Any = None
        self._error: BaseException | None = None

    def set(self, value: Any = None, error: BaseException | None = None) -> None:
        self._value, self._error = value, error
        self._ev.set()

    def result(self, timeout: float) -> Any:
        if not self._ev.wait(timeout):
            raise TimeoutError("기록기 응답 없음")
        if self._error is not None:
            raise self._error
        return self._value


def _dumps(data: Any) -> str | None:
    if data is None:
        return None
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str)


class Historian:
    def __init__(
        self,
        path: Path,
        *,
        commit_interval_s: float = 2.0,
        commit_max_rows: int = 500,
        boot_id: str | None = None,
        queue_max: int = 200_000,
    ) -> None:
        self.path = Path(path)
        self.commit_interval_s = commit_interval_s
        self.commit_max_rows = commit_max_rows
        self.boot_id = boot_id or timeutil.boot_id()
        self._q: queue.Queue[Any] = queue.Queue(maxsize=queue_max)
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._start_error: BaseException | None = None
        self.stats = {"rows": 0, "commits": 0, "dropped": 0, "errors": 0, "corrected_rows": 0}
        self._tags: dict[str, int] = {}
        self._pending: dict[str, list[tuple[Any, ...]]] = {}
        self._agg: dict[int, list[Any]] = {}
        self._latest_ts = 0.0
        self._start_rowid: dict[str, int] = {}  # 이번 실행 전에 쓴 줄의 마지막 rowid (표마다)

    # ── 시작 · 정지 ──
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="historian", daemon=True)
        self._thread.start()
        self._ready.wait(10.0)
        if self._start_error is not None:
            raise self._start_error

    def stop(self, timeout: float = 10.0) -> None:
        if self._thread is None:
            return
        self._q.put(None)
        self._thread.join(timeout)
        self._thread = None

    # ── 쓰기 (어느 스레드에서나) ──
    def _put(self, item: Any) -> None:
        try:
            self._q.put_nowait(item)
        except queue.Full:
            self.stats["dropped"] += 1

    def sample(self, ts: float, tag: str, value: Any, q: int) -> None:
        self._put(("sample", ts, tag, value, q))

    def event(self, ts: float, ms: int | None, src: str, name: str, why: str | None = None, data: Any = None, q: int = 1) -> None:
        self._put(("row", "events", (ts, ms, src, name, why, _dumps(data), q)))

    def command(self, res: dict[str, Any], ts_done: float, q: int) -> None:
        self._put(("row", "commands", (
            res.get("ts_req") or ts_done, ts_done, res.get("rid"), res.get("id"), res.get("op"), res.get("k"),
            _dumps(res.get("v")), res.get("who"), res.get("src"), res.get("reason"), res.get("state"),
            1 if res.get("ok") else 0, res.get("why"), 1 if res.get("dup") else 0, res.get("tries"),
            res.get("latency_ms"), q,
        )))

    def audit(self, ts: float, who: str, action: str, target: str | None = None, reason: str | None = None,
              result: str | None = None, data: Any = None, q: int = 1) -> None:
        self._put(("row", "audit", (ts, who, action, target, reason, result, _dumps(data), q)))

    def alarm(self, tr: dict[str, Any], q: int) -> None:
        self._put(("row", "alarm_history", (
            tr["ts"], tr["alarm"], tr.get("action"), tr.get("state"), tr.get("prev"), 1 if tr.get("active") else 0,
            tr.get("priority"), _dumps(tr.get("value")), _dumps(tr.get("limit")), tr.get("msg"),
            1 if tr.get("first_out") else 0, tr.get("who"), tr.get("reason"), q,
        )))

    def access(self, ts: float, card: str | None, action: str, result: str | None, reason: str | None,
               source: str | None, seq: str | None, q: int) -> None:
        self._put(("row", "access_log", (ts, card, action, result, reason, source, seq, q)))

    def shift_unsynced(self, delta_s: float, *, ts: float | None = None) -> None:
        """시각 점프 순간 — 지금까지 쓴 미동기(q=0) 줄을 delta만큼 옮김 (q는 0 그대로).

        줄(queue) 순서대로 처리하므로 이 호출 전에 넣은 줄(옛 시각)만 옮기고, 뒤에 넣은 줄(새 시각)은 건드리지 않아요.
        """
        self._put(("clock", delta_s, "jump", None, None, ts or time.time(), False, False))

    def correct_clock(self, delta_s: float = 0.0, *, source: str, who: str | None = None,
                      browser_offset_s: float | None = None, ts: float | None = None,
                      before_start_only: bool = False) -> None:
        """시각이 맞았음 — 미동기(q=0) 줄을 q=2로 · clock_events에 기록 (줄 순서대로 처리).

        점프는 `shift_unsynced`가 이미 옮겼으므로 보통 delta는 0이에요. `before_start_only`면 이번 실행 전에 쓴 줄만
        delta만큼 옮겨요 (collector가 켜지기 전에 시각을 맞춘 경우 · 이번 부팅에 점프를 이미 옮겼으면 옮기지 않음).
        """
        self._put(("clock", delta_s, source, who, browser_offset_s, ts or time.time(), True, before_start_only))

    def retention(self, now: float, raw_days: float, agg_days: float, log_days: float) -> None:
        self._put(("retention", now, raw_days, agg_days, log_days))

    def call(self, fn: Callable[[sqlite3.Connection], T], timeout: float = 60.0) -> T:
        """기록기 스레드에서 fn(conn) 실행 (쌓인 줄을 먼저 씀) — 내보내기 · 시험용."""
        fut = _Future()
        self._put(("call", fn, fut))
        return fut.result(timeout)  # type: ignore[no-any-return]

    def flush(self, timeout: float = 10.0) -> bool:
        try:
            return bool(self.call(lambda _conn: True, timeout))
        except TimeoutError:
            return False

    # ── 기록기 스레드 ──
    def _run(self) -> None:
        try:
            conn = connect(self.path)
            init_schema(conn)
            self._prepare(conn)
        except BaseException as exc:  # noqa: BLE001
            self._start_error = exc
            self._ready.set()
            return
        self._ready.set()
        last_commit = time.monotonic()
        while True:
            try:
                item = self._q.get(timeout=0.2)
            except queue.Empty:
                item = "tick"
            if item is None:
                self._commit(conn, force_agg=True)
                conn.close()
                return
            try:
                if item != "tick":
                    self._handle(conn, item)
            except Exception:  # noqa: BLE001
                self.stats["errors"] += 1
                log.exception("기록 오류")
            count = sum(len(v) for v in self._pending.values())
            if count >= self.commit_max_rows or (count and time.monotonic() - last_commit >= self.commit_interval_s):
                self._commit(conn)
                last_commit = time.monotonic()

    def _prepare(self, conn: sqlite3.Connection) -> None:
        stored = get_meta(conn, "q0_boot_id")
        if stored and stored != self.boot_id:  # 지난 부팅의 미동기 줄은 자동으로 고칠 수 없음
            with conn:
                for table in ("samples", "agg_1m", *LOG_TABLES):
                    conn.execute(f"UPDATE {table} SET q=? WHERE q=?", (Q_STALE_BOOT, Q_UNSYNCED))
        with conn:
            conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('q0_boot_id', ?)", (self.boot_id,))
        self._tags = {str(r[1]): int(r[0]) for r in conn.execute("SELECT id, tag FROM tags")}
        for table in ("samples", *LOG_TABLES):
            self._start_rowid[table] = int(conn.execute(f"SELECT COALESCE(MAX(rowid), 0) FROM {table}").fetchone()[0])

    def _tid(self, conn: sqlite3.Connection, tag: str) -> int:
        tid = self._tags.get(tag)
        if tid is None:
            conn.execute("INSERT OR IGNORE INTO tags(tag) VALUES(?)", (tag,))
            tid = int(conn.execute("SELECT id FROM tags WHERE tag=?", (tag,)).fetchone()[0])
            self._tags[tag] = tid
        return tid

    def _handle(self, conn: sqlite3.Connection, item: tuple[Any, ...]) -> None:
        kind = item[0]
        if kind == "sample":
            _k, ts, tag, value, q = item
            self._add_sample(conn, ts, tag, value, q)
        elif kind == "row":
            self._pending.setdefault(item[1], []).append(item[2])
        elif kind == "call":
            _k, fn, fut = item
            self._commit(conn)
            try:
                fut.set(fn(conn))
            except BaseException as exc:  # noqa: BLE001
                fut.set(error=exc)
        elif kind == "clock":
            self._do_clock(conn, *item[1:])
        elif kind == "retention":
            self._commit(conn)
            self._do_retention(conn, *item[1:])

    def _add_sample(self, conn: sqlite3.Connection, ts: float, tag: str, value: Any, q: int) -> None:
        tid = self._tid(conn, tag)
        v: float | None = None
        s: str | None = None
        if isinstance(value, bool):
            v = 1.0 if value else 0.0
        elif isinstance(value, (int, float)):
            v = float(value) if math.isfinite(value) else None
        elif isinstance(value, str):
            s = value[:64]
        self._pending.setdefault("samples", []).append((ts, tid, v, s, q))
        self._latest_ts = max(self._latest_ts, ts)
        if v is None:
            return
        minute = math.floor(ts / 60.0) * 60.0
        a = self._agg.get(tid)
        if a is not None and a[0] != minute:
            self._pending.setdefault("agg_1m", []).append(self._agg_row(tid, a))
            a = None
        if a is None:
            self._agg[tid] = [minute, 1, v, v, v, v, q]
        else:
            a[1] += 1
            a[2] = min(a[2], v)
            a[3] = max(a[3], v)
            a[4] += v
            a[5] = v
            a[6] = min(a[6], q)

    @staticmethod
    def _agg_row(tid: int, a: list[Any]) -> tuple[Any, ...]:
        return (tid, a[0], a[1], a[2], a[3], a[4] / a[1], a[5], a[6])

    def _agg_sweep(self, force: bool = False) -> None:
        """끝난 분을 agg_1m 줄로 (force면 덜 찬 분도 · 같은 분이 다시 오면 _SQL의 upsert가 합쳐요)."""
        for tid, a in list(self._agg.items()):
            if force or a[0] + 60.0 <= self._latest_ts - 5.0:
                self._pending.setdefault("agg_1m", []).append(self._agg_row(tid, a))
                del self._agg[tid]

    _SQL = {
        "samples": "INSERT INTO samples(ts, tag_id, v, s, q) VALUES(?,?,?,?,?)",
        # 같은 분이 이미 있으면(시각 고침 · 멈출 때 덜 찬 분을 먼저 씀) 덮지 않고 합쳐요 (n 더하기 · 가중 평균)
        "agg_1m": "INSERT INTO agg_1m(tag_id, ts, n, vmin, vmax, vavg, vlast, q) VALUES(?,?,?,?,?,?,?,?) "
                  "ON CONFLICT(tag_id, ts) DO UPDATE SET n=n+excluded.n, vmin=min(vmin, excluded.vmin), "
                  "vmax=max(vmax, excluded.vmax), vavg=(vavg*n+excluded.vavg*excluded.n)/(n+excluded.n), "
                  "vlast=COALESCE(excluded.vlast, vlast), q=min(q, excluded.q)",
        "events": "INSERT INTO events(ts, ms, src, name, why, data, q) VALUES(?,?,?,?,?,?,?)",
        "commands": "INSERT INTO commands(ts, ts_done, rid, mega_id, op, k, v, who, src, reason, state, ok, why, dup, "
                    "tries, latency_ms, q) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        "audit": "INSERT INTO audit(ts, who, action, target, reason, result, data, q) VALUES(?,?,?,?,?,?,?,?)",
        "alarm_history": "INSERT INTO alarm_history(ts, alarm, action, state, prev, active, priority, value, lim, msg, "
                         "first_out, who, note, q) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        "access_log": "INSERT INTO access_log(ts, card, action, result, reason, source, seq, q) VALUES(?,?,?,?,?,?,?,?)",
    }

    def _commit(self, conn: sqlite3.Connection, force_agg: bool = False) -> None:
        self._agg_sweep(force_agg)
        pending, self._pending = self._pending, {}
        rows = sum(len(v) for v in pending.values())
        if not rows:
            return
        try:
            with conn:
                for table, items in pending.items():
                    conn.executemany(self._SQL[table], items)
            self.stats["rows"] += rows
            self.stats["commits"] += 1
        except sqlite3.Error:
            self.stats["errors"] += 1
            log.exception("커밋 실패 (%s줄 버림)", rows)

    def _do_clock(self, conn: sqlite3.Connection, delta: float, source: str, who: str | None,
                  browser_offset: float | None, ts: float, confirm: bool, before_start_only: bool) -> None:
        """미동기(q=0) 줄 옮기기 (`delta`) · 확인(`confirm` → q=2).

        - 점프 (`confirm=False`): q=0 줄 전부를 옮기고 q=0 그대로 · 이번 부팅에 옮겼다고 meta에 적음
        - 확인 (`confirm=True`): (before_start_only면 이번 실행 전 줄만 옮긴 뒤) q=0 → 2
        """
        self._agg_sweep(force=True)
        self._commit(conn)
        self._latest_ts = 0.0  # 집계를 끝낼 기준 시각도 새 시각부터 다시 (뒤로 점프하면 옛 값이 너무 큼)
        if before_start_only and get_meta(conn, "q0_shifted_boot") == self.boot_id:
            delta = 0.0  # 이번 부팅의 점프는 그 순간 이미 옮겼어요 (두 번 옮기지 않음)
        moved = 0
        with conn:
            if delta:
                ranges: list[tuple[float, float]] = []
                for table in ("samples", *LOG_TABLES):
                    w: str = "q=?"
                    a: tuple[Any, ...] = (Q_UNSYNCED,)
                    if before_start_only:
                        w, a = "q=? AND rowid<=?", (Q_UNSYNCED, self._start_rowid.get(table, 0))
                    if table == "samples":
                        lo, hi = conn.execute(f"SELECT MIN(ts), MAX(ts) FROM samples WHERE {w}", a).fetchone()
                        if lo is not None:
                            ranges.append((lo, hi))  # 옮기기 전 범위 → 그 분들의 집계도 다시
                    cur = conn.execute(f"UPDATE {table} SET ts=ts+? WHERE {w}", (delta, *a))
                    moved += max(0, cur.rowcount)
                if ranges:
                    lo, hi = ranges[0]
                    self._reaggregate(conn, (lo, hi + 60.0), (lo + delta, hi + delta + 60.0))
                if not confirm:
                    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('q0_shifted_boot', ?)", (self.boot_id,))
            flipped = 0
            if confirm:
                for table in ("samples", "agg_1m", *LOG_TABLES):
                    cur = conn.execute(f"UPDATE {table} SET q=? WHERE q=?", (Q_CORRECTED, Q_UNSYNCED))
                    if table != "agg_1m":
                        flipped += max(0, cur.rowcount)
            conn.execute(
                "INSERT INTO clock_events(ts, delta_s, browser_offset_s, source, who, boot_id, corrected_rows) "
                "VALUES(?,?,?,?,?,?,?)",
                (ts, delta, browser_offset, source, who, self.boot_id, flipped if confirm else moved),
            )
        self.stats["corrected_rows"] += flipped
        log.info("시각 %s: %+.3f초 · 옮김 %s줄 · q=2 %s줄 (%s)", "고침" if confirm else "점프 옮김", delta, moved, flipped,
                 source)

    @staticmethod
    def _reaggregate(conn: sqlite3.Connection, old: tuple[float, float], new: tuple[float, float]) -> None:
        """옮긴 줄의 1분 집계 — 옛 범위의 미동기 집계는 지우고, 두 범위를 samples 원본으로 다시 계산."""
        conn.execute("DELETE FROM agg_1m WHERE q=? AND ts>=? AND ts<?",
                     (Q_UNSYNCED, math.floor(old[0] / 60.0) * 60.0, old[1]))
        for lo, hi in (old, new):
            conn.execute(
                "INSERT OR REPLACE INTO agg_1m(tag_id, ts, n, vmin, vmax, vavg, vlast, q) "
                "SELECT tag_id, CAST(ts/60 AS INTEGER)*60.0, COUNT(v), MIN(v), MAX(v), AVG(v), NULL, MIN(q) "
                "FROM samples WHERE ts>=? AND ts<? AND v IS NOT NULL GROUP BY tag_id, CAST(ts/60 AS INTEGER)",
                (math.floor(lo / 60.0) * 60.0, hi),
            )

    def _do_retention(self, conn: sqlite3.Connection, now: float, raw_days: float, agg_days: float, log_days: float) -> None:
        raw_cut, agg_cut, log_cut = now - raw_days * 86400, now - agg_days * 86400, now - log_days * 86400
        deleted = 0
        with conn:
            for tid in self._tags.values():  # (tag_id, ts) 색인을 쓰도록 태그마다
                deleted += conn.execute("DELETE FROM samples WHERE tag_id=? AND ts<?", (tid, raw_cut)).rowcount
                deleted += conn.execute("DELETE FROM agg_1m WHERE tag_id=? AND ts<?", (tid, agg_cut)).rowcount
            for table in LOG_TABLES:
                deleted += conn.execute(f"DELETE FROM {table} WHERE ts<?", (log_cut,)).rowcount
        conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
        if deleted:
            log.info("보관 기간 정리: %s줄", deleted)
