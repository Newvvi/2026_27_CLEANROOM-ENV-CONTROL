"""메인 온습도 센서 S1 — AHT20 (AHT20+BMP280 보드)을 파이 I2C로 읽어요.

- 배선: + 쪽 = 파이 3.3V(1번 핀) → 보드 VDD · − 쪽 = 파이 GND → 보드 GND · SDA = GPIO2(3번 핀) · SCL = GPIO3(5번 핀)
- 파이에서 I2C를 켜야 해요: `sudo raspi-config nonint do_i2c 0` → `/dev/i2c-1` (../deploy/README.md)
- 읽기는 따로 도는 작은 스레드가 해요 (한 번에 0.1초쯤 걸려 collector 루프를 막지 않게).
- 값이 `stale_s`보다 오래되면 `latest()`는 None → 메가로 보내지 않고 화면에는 빈 값 (메가는 예비 S2로 넘어가요).
- 표준 라이브러리만 써요 (`fcntl` · 리눅스). 장치 파일이 없으면 꺼진 채로 있어요.

AHT20 읽는 법 (데이터시트): 켜고 40ms → 상태 확인(0x18 비트) → 측정 AC 33 00 → 80ms → 7바이트
(상태 1 · 습도 20비트 + 온도 20비트 · CRC8).
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Callable

from common.protocol import env_ok

log = logging.getLogger(__name__)

I2C_SLAVE = 0x0703  # linux/i2c-dev.h
AHT20_ADDR = 0x38
CMD_INIT = b"\xbe\x08\x00"
CMD_MEASURE = b"\xac\x33\x00"
ST_BUSY = 0x80
ST_READY = 0x18  # 보정값을 불러온 상태


class EnvError(Exception):
    """센서 답이 이상함 (CRC · 아직 측정 중 · 범위 밖)."""


def crc8(data: bytes) -> int:
    """CRC-8 (다항식 0x31 · 시작 0xFF)."""
    crc = 0xFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def parse_aht20(raw: bytes) -> tuple[float, float]:
    """7바이트 → (온도 °C, 습도 %RH). 이상하면 EnvError."""
    if len(raw) != 7:
        raise EnvError(f"길이 {len(raw)}")
    if raw[0] & ST_BUSY:
        raise EnvError("측정 중")
    if crc8(raw[:6]) != raw[6]:
        raise EnvError("CRC")
    hum = (raw[1] << 12) | (raw[2] << 4) | (raw[3] >> 4)
    tmp = ((raw[3] & 0x0F) << 16) | (raw[4] << 8) | raw[5]
    h = hum / 2**20 * 100.0
    t = tmp / 2**20 * 200.0 - 50.0
    if not env_ok(t, h):
        raise EnvError(f"범위 밖 {t:.1f} · {h:.1f}")
    return t, h


class I2CDevice:
    """`/dev/i2c-N`에서 주소 하나 (읽기 · 쓰기만)."""

    def __init__(self, path: str, addr: int) -> None:
        import fcntl  # 리눅스에만 있음

        self._fd = os.open(path, os.O_RDWR)
        try:
            fcntl.ioctl(self._fd, I2C_SLAVE, addr)
        except OSError:
            os.close(self._fd)
            raise

    def write(self, data: bytes) -> None:
        os.write(self._fd, data)

    def read(self, n: int) -> bytes:
        return os.read(self._fd, n)

    def close(self) -> None:
        os.close(self._fd)


def read_aht20(dev: Any, sleep: Callable[[float], None] = time.sleep) -> tuple[float, float]:
    """한 번 측정. `dev`는 write(bytes) · read(n)이 있는 것."""
    if dev.read(1)[0] & ST_READY != ST_READY:
        dev.write(CMD_INIT)
        sleep(0.01)
    dev.write(CMD_MEASURE)
    sleep(0.08)
    raw = dev.read(7)
    if raw and raw[0] & ST_BUSY:  # 조금 늦는 보드 → 한 번만 더
        sleep(0.02)
        raw = dev.read(7)
    return parse_aht20(raw)


class EnvSensor:
    """AHT20을 주기마다 읽어 마지막 값을 들고 있어요. `latest()`는 어느 스레드에서 불러도 돼요."""

    def __init__(
        self,
        path: str = "/dev/i2c-1",
        *,
        period_s: float = 2.0,
        stale_s: float = 6.0,
        mono: Callable[[], float] = time.monotonic,
        opener: Callable[[str, int], Any] = I2CDevice,
        exists: Callable[[str], bool] = os.path.exists,
    ) -> None:
        self.path = path
        self.period_s = max(1.0, period_s)  # 자주 재면 센서가 스스로 데워져요
        self.stale_s = stale_s
        self._mono = mono
        self._opener = opener
        self.enabled = bool(path) and exists(path)
        self.stats = {"reads": 0, "errors": 0}
        self.last_error = ""
        self._lock = threading.Lock()
        self._value: tuple[float, float] | None = None
        self._at = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if not self.enabled:
            log.info("메인 온습도 센서 꺼짐 (%s 없음) → 메가는 예비 센서 S2로 제어", self.path or "설정")
            return
        self._thread = threading.Thread(target=self._run, name="env-sensor", daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def latest(self) -> tuple[float, float] | None:
        """마지막 (온도, 습도). 없거나 오래되면 None."""
        with self._lock:
            if self._value is None or self._mono() - self._at > self.stale_s:
                return None
            return self._value

    def poll_once(self, dev: Any, sleep: Callable[[float], None] = time.sleep) -> bool:
        try:
            value = read_aht20(dev, sleep)
        except (OSError, EnvError, IndexError) as exc:
            self._error(exc)
            return False
        with self._lock:
            self._value, self._at = value, self._mono()
        self.stats["reads"] += 1
        if self.last_error:
            log.info("메인 온습도 센서 다시 읽힘")
            self.last_error = ""
        return True

    def _error(self, exc: Exception) -> None:
        self.stats["errors"] += 1
        text = f"{type(exc).__name__}: {exc}"
        if text != self.last_error:  # 같은 오류는 한 번만 적어요
            log.warning("메인 온습도 센서 읽기 실패 (%s): %s", self.path, text)
            self.last_error = text

    def _run(self) -> None:
        dev: Any = None
        while not self._stop.is_set():
            if dev is None:
                try:
                    dev = self._opener(self.path, AHT20_ADDR)
                    self._stop.wait(0.04)  # 전원을 켠 뒤 준비 시간
                except OSError as exc:
                    self._error(exc)
            if dev is not None and not self.poll_once(dev):
                try:
                    dev.close()  # 다음 번에 다시 열기 (선이 잠깐 빠졌다 돌아온 경우)
                except OSError:
                    pass
                dev = None
            self._stop.wait(self.period_s)
        if dev is not None:
            dev.close()
