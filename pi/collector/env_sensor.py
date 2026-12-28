"""메인 센서 S1 — AHT20+BMP280 보드의 AHT20(온도 · 습도)과 BMP280(절대기압)을 파이 I2C로 읽어요.

- 배선: + 쪽 = 파이 3.3V(1번 핀) → 보드 VDD · − 쪽 = 파이 GND → 보드 GND · SDA = GPIO2(3번 핀) · SCL = GPIO3(5번 핀)
- 파이에서 I2C를 켜야 해요: `sudo raspi-config nonint do_i2c 0` → `/dev/i2c-1` (../deploy/README.md)
- 읽기는 따로 도는 작은 스레드가 해요 (한 번에 0.1초쯤 걸려 collector 루프를 막지 않게).
- 값이 `stale_s`보다 오래되면 `latest()`는 None → 메가로 보내지 않고 화면에는 빈 값 (메가는 예비 S2로 넘어가요).
- 표준 라이브러리만 써요 (`fcntl` · 리눅스). 장치 파일이 없으면 꺼진 채로 있어요.

AHT20 읽는 법 (데이터시트): 켜고 40ms → 상태 확인(0x18 비트) → 측정 AC 33 00 → 80ms → 7바이트
(상태 1 · 습도 20비트 + 온도 20비트 · CRC8).

BMP280 읽는 법 (데이터시트): 칩 번호 0xD0 = 0x58 확인 → 보정값 24바이트(0x88~) → 한 번 재기(0xF4) → 20ms → 6바이트(0xF7~).
- BMP280 값은 **절대기압(hPa)** 이에요. 청정 구역과 바깥의 차이인 차압(Pa)은 S9 SDP810이 재요.
- 기록하고 보여 주기만 해요. 메가로 보내지 않고 제어와 경보에 쓰지 않아요.
- AHT20을 먼저 읽고, BMP280이 고장 나도 온습도 값은 그대로 나가요.
"""

from __future__ import annotations

import logging
import os
import struct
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

BMP280_ADDRS = (0x77, 0x76)  # 보드마다 달라요 (SDO 핀). 우리 보드는 0x77
BMP280_ID = 0x58
REG_ID, REG_CALIB, REG_CTRL, REG_DATA = 0xD0, 0x88, 0xF4, 0xF7
CTRL_ONCE = 0x2D  # 온도 1번 · 기압 4번 평균 · 한 번 재고 쉼 (forced)
MEASURE_S = 0.02  # 위 설정의 최대 13.3ms보다 길게
RAW_EMPTY = 0x80000  # 아직 잰 값이 없을 때 (리셋 값)
P_MIN, P_MAX = 300.0, 1100.0  # hPa · 센서가 잴 수 있는 범위
BMP280_RETRY_S = 30.0  # 못 찾으면 이만큼 쉬었다 다시 (온습도 읽기를 늦추지 않게)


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


def bmp280_compensate(calib: tuple[int, ...], adc_t: int, adc_p: int) -> tuple[float, float]:
    """데이터시트의 보정식(실수 계산) → (온도 °C, 기압 Pa). `calib`는 dig_T1~T3, dig_P1~P9."""
    t1, t2, t3, p1, p2, p3, p4, p5, p6, p7, p8, p9 = calib
    a = (adc_t / 16384.0 - t1 / 1024.0) * t2
    b = (adc_t / 131072.0 - t1 / 8192.0) ** 2 * t3
    fine = a + b
    v1 = fine / 2.0 - 64000.0
    v2 = v1 * v1 * p6 / 32768.0
    v2 += v1 * p5 * 2.0
    v2 = v2 / 4.0 + p4 * 65536.0
    v1 = (p3 * v1 * v1 / 524288.0 + p2 * v1) / 524288.0
    v1 = (1.0 + v1 / 32768.0) * p1
    if v1 == 0:
        raise EnvError("BMP280 보정값이 0")
    p = (1048576.0 - adc_p - v2 / 4096.0) * 6250.0 / v1
    v1 = p9 * p * p / 2147483648.0
    v2 = p * p8 / 32768.0
    return fine / 5120.0, p + (v1 + v2 + p7) / 16.0


def _read_reg(dev: Any, reg: int, n: int) -> bytes:
    dev.write(bytes([reg]))
    raw = dev.read(n)
    if len(raw) != n:
        raise EnvError(f"BMP280 길이 {len(raw)}")
    return raw


def init_bmp280(dev: Any) -> tuple[int, ...]:
    """칩 번호를 확인하고 보정값을 읽어요."""
    chip = _read_reg(dev, REG_ID, 1)[0]
    if chip != BMP280_ID:
        raise EnvError(f"BMP280이 아님 (칩 번호 0x{chip:02X})")
    calib = struct.unpack("<HhhHhhhhhhhh", _read_reg(dev, REG_CALIB, 24))
    if calib[0] in (0, 0xFFFF) or calib[3] in (0, 0xFFFF):
        raise EnvError("BMP280 보정값이 비어 있음")
    return calib


def read_bmp280(dev: Any, calib: tuple[int, ...], sleep: Callable[[float], None] = time.sleep) -> float:
    """한 번 재서 절대기압(hPa)을 줘요."""
    dev.write(bytes([REG_CTRL, CTRL_ONCE]))
    sleep(MEASURE_S)
    raw = _read_reg(dev, REG_DATA, 6)
    adc_p = (raw[0] << 12) | (raw[1] << 4) | (raw[2] >> 4)
    adc_t = (raw[3] << 12) | (raw[4] << 4) | (raw[5] >> 4)
    if RAW_EMPTY in (adc_p, adc_t):
        raise EnvError("BMP280 잰 값 없음")
    p = bmp280_compensate(calib, adc_t, adc_p)[1] / 100.0
    if not P_MIN <= p <= P_MAX:
        raise EnvError(f"BMP280 범위 밖 {p:.1f}")
    return p


def open_bmp280(path: str, opener: Callable[[str, int], Any] = I2CDevice) -> tuple[Any, tuple[int, ...]]:
    """0x77, 0x76 차례로 찾아 (장치, 보정값)을 줘요. 없으면 마지막 오류."""
    error: Exception = EnvError("BMP280 없음")
    for addr in BMP280_ADDRS:
        dev = None
        try:
            dev = opener(path, addr)
            return dev, init_bmp280(dev)
        except (OSError, EnvError) as exc:
            error = exc
            if dev is not None:
                _close(dev)
    raise error


def _close(dev: Any) -> None:
    try:
        dev.close()
    except OSError:
        pass


class EnvSensor:
    """AHT20과 BMP280을 주기마다 읽어 마지막 값을 들고 있어요. `latest…()`는 어느 스레드에서 불러도 돼요."""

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
        self.stats = {"reads": 0, "errors": 0, "p_reads": 0, "p_errors": 0}
        self.last_error = ""
        self.last_p_error = ""
        self._lock = threading.Lock()
        self._value: tuple[float, float] | None = None
        self._at = 0.0
        self._pressure: float | None = None
        self._p_at = 0.0
        self._bmp: tuple[Any, tuple[int, ...]] | None = None
        self._bmp_next = 0.0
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

    def latest_pressure(self) -> float | None:
        """마지막 절대기압(hPa). 없거나 오래되면 None. 온습도와 따로 판단해요."""
        with self._lock:
            if self._pressure is None or self._mono() - self._p_at > self.stale_s:
                return None
            return self._pressure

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

    def poll_pressure(self, sleep: Callable[[float], None] = time.sleep) -> bool:
        """BMP280 한 번. 어떤 오류도 밖으로 내보내지 않아요 (온습도 스레드가 멈추지 않게)."""
        if self._bmp is None and self._mono() < self._bmp_next:
            return False
        opening = self._bmp is None
        try:
            if self._bmp is None:
                self._bmp = open_bmp280(self.path, self._opener)
            value = read_bmp280(*self._bmp, sleep)
        except Exception as exc:  # noqa: BLE001 — 기압은 보여 주기만 하는 값이라 온습도를 막으면 안 돼요
            if self._bmp is not None:
                _close(self._bmp[0])
                self._bmp = None
            if opening:
                self._bmp_next = self._mono() + BMP280_RETRY_S
            self.stats["p_errors"] += 1
            text = f"{type(exc).__name__}: {exc}"
            if text != self.last_p_error:
                log.warning("BMP280 절대기압 읽기 실패 (%s): %s · 온습도는 그대로", self.path, text)
                self.last_p_error = text
            return False
        with self._lock:
            self._pressure, self._p_at = value, self._mono()
        self.stats["p_reads"] += 1
        if self.last_p_error:
            log.info("BMP280 절대기압 다시 읽힘")
            self.last_p_error = ""
        return True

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
                _close(dev)  # 다음 번에 다시 열기 (선이 잠깐 빠졌다 돌아온 경우)
                dev = None
            self.poll_pressure()  # 온습도를 읽은 뒤에
            self._stop.wait(self.period_s)
        if dev is not None:
            _close(dev)
        if self._bmp is not None:
            _close(self._bmp[0])
