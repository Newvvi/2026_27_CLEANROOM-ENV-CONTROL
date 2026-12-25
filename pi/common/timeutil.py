"""시각 도구 — 벽시계(ts) · 단조 시계 · 파이 시각 동기 상태 · 시각 점프 감지.

파이 4에는 RTC가 없고 전시장에는 인터넷이 없어요. 모든 메시지의 `ts`는 파이 벽시계(epoch 초)이고,
그 시각을 믿을 수 있는지는 `clock_status()`로 따로 알려요 (메가_라즈베리파이_메시지_형식.md 9장 · 관제와_제어_설계.md).
"""

from __future__ import annotations

import datetime as dt
import logging
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger(__name__)

MIN_VALID_EPOCH = 1767225600.0  # 2026-01-01T00:00:00Z
MAX_VALID_EPOCH = 4102444800.0  # 2100-01-01T00:00:00Z
SYNC_MARKER = Path("/run/cleanroom/clock_synced")  # cr-settime이 만듦 · /run은 재부팅하면 비워짐
IS_LINUX = sys.platform.startswith("linux")

Runner = Callable[..., Any]


def now() -> float:
    """파이 벽시계 (epoch 초)."""
    return time.time()


def mono() -> float:
    """단조 시계 (초) — 시간 제한 · 주기 계산용 (시각이 바뀌어도 그대로)."""
    return time.monotonic()


def iso(ts: float) -> str:
    """지역 시각 ISO 8601 (밀리초)."""
    return dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="milliseconds")


def day_stamp(ts: float) -> str:
    """`YYYYMMDD` (지역 시각) — 데이터 파일 이름용 (AGENTS.md 6장)."""
    return dt.datetime.fromtimestamp(ts).strftime("%Y%m%d")


def local_day_bounds(day: dt.date) -> tuple[float, float]:
    """지역 날짜 하루의 [시작, 끝) epoch 초."""
    start = dt.datetime.combine(day, dt.time.min).astimezone()
    end = dt.datetime.combine(day + dt.timedelta(days=1), dt.time.min).astimezone()
    return start.timestamp(), end.timestamp()


def valid_epoch(value: float) -> bool:
    return MIN_VALID_EPOCH <= value <= MAX_VALID_EPOCH


def boot_id() -> str:
    """이번 부팅의 id — 리눅스는 커널 boot_id · 개발 PC는 부팅 시각(10초 단위)으로 대신해요."""
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    except OSError:
        return f"dev-{round((time.time() - time.monotonic()) / 10)}"


def ntp_synchronized(runner: Runner = subprocess.run) -> bool | None:
    """systemd-timesyncd가 NTP로 맞췄는지 — 알 수 없으면 None."""
    if not IS_LINUX:
        return None
    try:
        out = runner(
            ["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
            capture_output=True, text=True, timeout=3, check=False,
        )
        value = str(out.stdout).strip().lower()
        if value in ("yes", "no"):
            return value == "yes"
    except (OSError, subprocess.SubprocessError) as exc:
        log.debug("timedatectl 실패: %s", exc)
    if Path("/run/systemd/timesync/synchronized").exists():
        return True
    return None


@dataclass(frozen=True)
class ClockStatus:
    ok: bool
    source: str  # ntp · browser · assumed · unsynced
    ntp_synced: bool | None
    boot_id: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def clock_status(
    *,
    assume_ok_non_linux: bool = True,
    marker: Path = SYNC_MARKER,
    runner: Runner = subprocess.run,
    is_linux: bool = IS_LINUX,
) -> ClockStatus:
    """지금 파이 시각을 믿을 수 있는지.

    - NTP로 맞춤 → ok (`ntp`)
    - 이번 부팅에 브라우저 시각으로 맞춤 (`/run/cleanroom/clock_synced`) → ok (`browser`)
    - 개발 PC (리눅스가 아님) → 설정에 따라 ok (`assumed`)
    """
    bid = boot_id()
    if not is_linux:
        return ClockStatus(assume_ok_non_linux, "assumed" if assume_ok_non_linux else "unsynced", None, bid)
    ntp = ntp_synchronized(runner)
    if ntp:
        return ClockStatus(True, "ntp", True, bid)
    if marker.exists():
        return ClockStatus(True, "browser", ntp, bid)
    return ClockStatus(False, "unsynced", ntp, bid)


class EpochTracker:
    """벽시계 점프 감지 — `wall - mono`가 갑자기 바뀌면 누군가 시각을 바꾼 거예요.

    `stamp()`는 마지막 `check()` 때의 차이로 ts를 만들어요. 같은 스레드에서 `check()` → `stamp()` 순서로
    쓰면 점프 전에 받은 줄은 모두 옛 시각, 뒤에 받은 줄은 모두 새 시각이 돼요 (경쟁 없음).
    """

    def __init__(
        self,
        wall: Callable[[], float] = time.time,
        mono_fn: Callable[[], float] = time.monotonic,
        threshold_s: float = 1.0,
    ) -> None:
        self._wall = wall
        self._mono = mono_fn
        self.threshold_s = threshold_s
        self.offset = wall() - mono_fn()

    def check(self) -> float | None:
        """점프가 있었으면 그 크기(초), 없으면 None. 작은 흐름(NTP 미세 조정)은 따라가요."""
        new = self._wall() - self._mono()
        delta = new - self.offset
        self.offset = new
        if abs(delta) >= self.threshold_s:
            return delta
        return None

    def stamp(self) -> float:
        return self._mono() + self.offset
