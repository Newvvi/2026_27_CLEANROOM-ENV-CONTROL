"""파이 시각 맞추기 — 운영 노트북 브라우저 시각으로 (12/16 결정 · 파이 4는 RTC 없음 · 전시장은 인터넷 없음).

- NTP로 이미 맞춰져 있으면 하지 않아요 (409).
- 파이(리눅스)에서는 좁게 허락한 도우미만 실행: `sudo -n /usr/local/sbin/cr-settime <epoch초.밀리초>`
  (`pi/deploy/cr-settime` · `pi/deploy/sudoers.d/cr-settime` · 설치는 pi/deploy/README.md). 도우미가 다시 검사하고 `/run/cleanroom/clock_synced`를 만들어요.
- 윈도우 등 리눅스가 아니면 실행하지 않고 "이렇게 실행했을 것"만 기록해요 (dry-run). 개발 흐름을 시험할 수 있게
  dry-run이 성공하면 이 실행 동안은 "맞춤"으로 봐요 (`source=browser_dry_run`).
"""

from __future__ import annotations

import dataclasses
import logging
import math
import subprocess
import threading
import time
from typing import Any, Callable

from common import timeutil, topics
from common.bus import Bus
from common.config import Config

log = logging.getLogger(__name__)
HELPER_REFUSED_NTP = 3  # cr-settime 종료 코드: NTP로 이미 맞춤
MIN_INTERVAL_S = 5.0


class ClockService:
    def __init__(
        self,
        bus: Bus,
        cfg: Config,
        *,
        runner: Callable[..., Any] = subprocess.run,
        status_fn: Callable[[], timeutil.ClockStatus] | None = None,
        is_linux: bool = timeutil.IS_LINUX,
        wall: Callable[[], float] = time.time,
    ) -> None:
        c = cfg.section("clock")
        self.bus = bus
        self.cmd = [str(x) for x in c.get("settime_cmd", ["sudo", "-n", "/usr/local/sbin/cr-settime"])]
        self.allow_apply = bool(c.get("allow_apply", True))
        self.min_offset_s = float(c.get("min_offset_s", 2.0))
        self.assume_ok = bool(c.get("assume_ok_non_linux", True))
        self._status_fn = status_fn or (lambda: timeutil.clock_status(assume_ok_non_linux=self.assume_ok))
        self._runner = runner
        self.is_linux = is_linux
        self._wall = wall
        self._lock = threading.Lock()
        self._last_sync = -math.inf
        self.last_sync: dict[str, Any] | None = None
        self._published: tuple[bool, str] | None = None
        self._simulated_ok = False

    def _status(self) -> timeutil.ClockStatus:
        st = self._status_fn()
        if self._simulated_ok and not st.ok:
            return dataclasses.replace(st, ok=True, source="browser_dry_run")
        return st

    def status(self) -> dict[str, Any]:
        st = self._status()
        now = self._wall()
        return {**st.to_dict(), "pi_time": now, "pi_time_iso": timeutil.iso(now), "last_sync": self.last_sync,
                "can_sync": not st.ntp_synced, "dry_run_only": not self.is_linux or not self.allow_apply}

    def publish_status(self, *, force: bool = False) -> None:
        st = self._status()
        key = (st.ok, st.source)
        if not force and key == self._published:
            return
        self._published = key
        self.bus.publish(topics.SYS_CLOCK, {
            "clock_ok": st.ok, "source": st.source, "ntp_synced": st.ntp_synced, "boot_id": st.boot_id,
        })

    def sync(self, browser_epoch_ms: int, who: str) -> tuple[int, dict[str, Any]]:
        """(HTTP 코드, 결과)."""
        if isinstance(browser_epoch_ms, bool) or not isinstance(browser_epoch_ms, int):
            return 400, {"reason": "bad_epoch"}
        browser_s = browser_epoch_ms / 1000.0
        if not timeutil.valid_epoch(browser_s):
            return 400, {"reason": "bad_epoch", "detail": "2026-01-01 ~ 2100-01-01 밖"}
        with self._lock:
            if time.monotonic() - self._last_sync < MIN_INTERVAL_S:
                return 429, {"reason": "too_soon"}
            self._last_sync = time.monotonic()
        st = self._status()
        if st.ntp_synced:
            return 409, {"reason": "ntp_synced", "applied": False}
        offset = browser_s - self._wall()
        if st.ok and abs(offset) < self.min_offset_s:  # 이미 맞음 → 시각을 건드리지 않음
            return 200, {"applied": False, "dry_run": False, "reason": "already_close", "offset_s": round(offset, 3)}
        cmd = [*self.cmd, f"{browser_s:.3f}"]
        applied = dry_run = False
        if not self.is_linux or not self.allow_apply:
            dry_run = True
            self._simulated_ok = not self.is_linux
            log.warning("시각 맞춤 dry-run (실행하지 않음): %s · 차이 %+.3f초", " ".join(cmd), offset)
        else:
            try:
                r = self._runner(cmd, capture_output=True, text=True, timeout=10, check=False)
            except (OSError, subprocess.SubprocessError) as exc:
                log.error("cr-settime 실행 실패: %s", exc)
                return 500, {"reason": "helper_failed", "detail": str(exc)[:200]}
            if r.returncode == HELPER_REFUSED_NTP:
                return 409, {"reason": "ntp_synced", "applied": False}
            if r.returncode != 0:
                detail = (getattr(r, "stderr", "") or "")[-200:]
                log.error("cr-settime 거절 (%s): %s", r.returncode, detail)
                return 500, {"reason": "helper_failed", "code": r.returncode, "detail": detail}
            applied = True
        result = {"applied": applied, "dry_run": dry_run, "offset_s": round(offset, 3),
                  "browser_epoch_ms": browser_epoch_ms, "command": " ".join(cmd), "by": who}
        self.last_sync = {"ts": self._wall(), **result}
        after = self._status()
        clock_ok = True if applied else after.ok
        source = "browser" if applied else after.source
        self.bus.publish(topics.SYS_CLOCK, {
            "clock_ok": clock_ok, "source": source, "ntp_synced": st.ntp_synced, "boot_id": st.boot_id,
            "offset_s": round(offset, 3), "applied": applied, "dry_run": dry_run, "by": who,
        })
        self._published = (clock_ok, source)
        self.bus.publish(topics.SYS_AUDIT, {
            "who": who, "action": "clock_sync", "target": "pi_clock",
            "result": "applied" if applied else "dry_run", "data": {"offset_s": round(offset, 3)},
        })
        return 200, result
