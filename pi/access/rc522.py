"""RC522(MFRC522) 카드 번호 읽기 — SPI, 3.3V.

핀은 `hardware/pinmap.md`의 RC522 #1(SPI 0·0)과 #2(SPI 0·1). RST(GPIO25)는 둘이 함께 쓰고 IRQ는 연결 안 함.
RST를 내리면 둘 다 초기화돼서 `ResetLine`은 프로그램 하나에서 한 번만 열어요.
카드 번호는 돌려주기만 해요. 출력, 기록, 오류 문구에 넣지 않아요.
"""

from __future__ import annotations

import time

RST_GPIO = 25
SPI_HZ = 1_000_000  # 선이 길어서 1MHz로 시작 (pinmap.md)
READ_TRIES = 3

# 레지스터
COMMAND, COM_IRQ, ERROR, FIFO_DATA, FIFO_LEVEL = 0x01, 0x04, 0x06, 0x09, 0x0A
CONTROL, BIT_FRAMING, COLL, MODE = 0x0C, 0x0D, 0x0E, 0x11
TX_CONTROL, TX_ASK, T_MODE, T_PRESCALER = 0x14, 0x15, 0x2A, 0x2B
T_RELOAD_H, T_RELOAD_L, VERSION = 0x2C, 0x2D, 0x37

# RC522 명령
IDLE, TRANSCEIVE, SOFT_RESET = 0x00, 0x0C, 0x0F


class CardError(Exception):
    """카드가 답했지만 값이 깨짐 (카드 번호는 문구에 넣지 않음)."""


def crc_a(data: bytes) -> bytes:
    """ISO 14443-3 CRC_A (낮은 바이트 먼저)."""
    crc = 0x6363
    for b in data:
        b ^= crc & 0xFF
        b = (b ^ (b << 4)) & 0xFF
        crc = (crc >> 8) ^ (b << 8) ^ (b << 3) ^ (b >> 4)
    return bytes((crc & 0xFF, crc >> 8))


class ResetLine:
    """두 리더가 함께 쓰는 RST. 열 때 한 번 내렸다 올리고, 닫을 때까지 올려 둬요."""

    def __init__(self) -> None:
        import lgpio  # 파이에만 있어서 여기서 불러요

        self._lgpio = lgpio
        self._gpio = lgpio.gpiochip_open(0)
        try:
            lgpio.gpio_claim_output(self._gpio, RST_GPIO, 0)
            time.sleep(0.01)
            lgpio.gpio_write(self._gpio, RST_GPIO, 1)
            time.sleep(0.05)
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        self._lgpio.gpiochip_close(self._gpio)


class RC522:
    """리더 하나. `ResetLine`을 먼저 열어야 해요."""

    def __init__(self, bus: int, device: int) -> None:
        import spidev  # 파이에만 있어서 여기서 불러요

        self._spi = spidev.SpiDev()
        self._spi.open(bus, device)
        self._spi.max_speed_hz = SPI_HZ
        self._spi.mode = 0

    def close(self) -> None:
        self._spi.close()

    def _read(self, reg: int) -> int:
        return self._spi.xfer2([0x80 | (reg << 1), 0])[1]

    def _write(self, reg: int, value: int) -> None:
        self._spi.xfer2([reg << 1, value])

    def version(self) -> int:
        """0x91 = v1.0, 0x92 = v2.0. 0x00이나 0xFF면 배선 문제."""
        return self._read(VERSION)

    def start(self) -> None:
        """초기화해요. 안테나는 꺼 둬요."""
        self._write(COMMAND, SOFT_RESET)
        time.sleep(0.05)
        self._write(T_MODE, 0x80)  # 보낸 뒤 타이머 자동 시작
        self._write(T_PRESCALER, 0xA9)  # 25us 단위
        self._write(T_RELOAD_H, 0x03)
        self._write(T_RELOAD_L, 0xE8)  # 25ms 동안 답이 없으면 끝
        self._write(TX_ASK, 0x40)
        self._write(MODE, 0x3D)
        self.antenna(False)

    def antenna(self, on: bool) -> None:
        value = self._read(TX_CONTROL)
        self._write(TX_CONTROL, value | 0x03 if on else value & 0xFC)

    def poll(self) -> bytes | None:
        """안테나를 읽는 동안만 켜고 한 번 읽어요. 다른 리더와 전파가 겹치지 않게 해요."""
        self.antenna(True)
        try:
            time.sleep(0.005)  # 카드가 켜지는 시간
            for _ in range(READ_TRIES - 1):
                try:
                    return self.read_uid()
                except CardError:
                    pass  # 답이 깨지면 바로 다시 읽음
            return self.read_uid()
        finally:
            self.antenna(False)

    def _transceive(self, data: bytes, last_bits: int = 0) -> bytes | None:
        """카드로 보내고 답을 받아요. 답이 없으면 None."""
        self._write(COMMAND, IDLE)
        self._write(COM_IRQ, 0x7F)
        self._write(FIFO_LEVEL, 0x80)
        for b in data:
            self._write(FIFO_DATA, b)
        self._write(COMMAND, TRANSCEIVE)
        self._write(BIT_FRAMING, 0x80 | last_bits)
        deadline = time.monotonic() + 0.1
        while True:
            irq = self._read(COM_IRQ)
            if irq & 0x30:  # 받음
                break
            if irq & 0x01 or time.monotonic() > deadline:  # 답 없음
                self._write(BIT_FRAMING, 0)
                return None
        self._write(BIT_FRAMING, 0)
        if self._read(ERROR) & 0x1B:
            raise CardError("통신 오류 또는 카드 여러 장")
        return bytes(self._read(FIFO_DATA) for _ in range(self._read(FIFO_LEVEL)))

    def read_uid(self) -> bytes | None:
        """앞에 있는 카드의 번호(4, 7, 10바이트). 카드가 없으면 None, 답이 깨지면 CardError."""
        self._write(COLL, 0x00)  # 충돌 뒤에 받은 비트는 지움
        if self._transceive(b"\x52", last_bits=7) is None:  # WUPA: 쉬는 카드도 깨움
            return None
        uid = b""
        for sel in (0x93, 0x95, 0x97):
            part = self._transceive(bytes((sel, 0x20)))
            if part is None or len(part) != 5:
                raise CardError("번호 길이가 다름")
            if part[0] ^ part[1] ^ part[2] ^ part[3] != part[4]:
                raise CardError("번호 검사값이 다름")
            frame = bytes((sel, 0x70)) + part
            sak = self._transceive(frame + crc_a(frame))
            if sak is None or len(sak) != 3 or crc_a(sak[:1]) != sak[1:]:
                raise CardError("카드 선택 실패")
            if not sak[0] & 0x04:  # 번호가 여기서 끝남
                uid += part[:4]
                self._transceive(b"\x50\x00" + crc_a(b"\x50\x00"))  # HLTA: 다음 읽기를 위해 쉬게 함
                return uid
            uid += part[1:4]  # part[0]은 "더 있음" 표시(0x88)
        raise CardError("번호가 너무 김")
