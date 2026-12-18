"""시리얼 연결 — 포트 열기(by-id 찾기) · 줄 나누기 · 쓰기 간격 0.1초 · 오류면 닫고 알림.

포트를 열면 메가가 리셋돼요 (아두이노 자동 리셋) → collector는 hello를 기다린 뒤 명령을 보내요.
"""

from __future__ import annotations

import glob
import logging
import os
import time
from typing import Any, Callable

from common.protocol import MAX_MEGA_LINE

log = logging.getLogger(__name__)

_URL_SCHEMES = ("socket://", "rfc2217://", "loop://", "spy://", "alt://", "hwgrep://")
MAX_BUFFER = 1024


def resolve_port(port: str, fallback_glob: str | None = None) -> str:
    """설정한 포트가 없으면 `/dev/serial/by-id/*`에서 아두이노를 찾아요 (확인 필요: 복제 보드 이름)."""
    if port.startswith(_URL_SCHEMES) or os.name == "nt" or os.path.exists(port):
        return port
    if fallback_glob:
        found = sorted(glob.glob(fallback_glob))
        preferred = [p for p in found if "arduino" in p.lower() or "2341" in p] or found
        if preferred:
            log.info("포트 %s 없음 → %s", port, preferred[0])
            return preferred[0]
    return port


class SerialLink:
    def __init__(
        self,
        url: str,
        baud: int = 115200,
        *,
        min_gap_s: float = 0.1,
        read_timeout_s: float = 0.05,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        self.url = url
        self.baud = baud
        self.min_gap_s = min_gap_s
        self.read_timeout_s = read_timeout_s
        self._opener = opener
        self._ser: Any = None
        self._buf = bytearray()
        self._last_write = 0.0
        self.stats = {"opens": 0, "rx_lines": 0, "rx_bytes": 0, "tx_lines": 0, "too_long": 0, "dropped_bytes": 0, "errors": 0}
        self.last_error = ""

    @property
    def is_open(self) -> bool:
        return self._ser is not None

    def open(self) -> None:
        opener = self._opener
        if opener is None:
            import serial  # pyserial

            opener = serial.serial_for_url
        self._ser = opener(self.url, baudrate=self.baud, timeout=self.read_timeout_s, write_timeout=1.0)
        self._buf.clear()
        self.stats["opens"] += 1

    def close(self) -> None:
        ser, self._ser = self._ser, None
        if ser is not None:
            try:
                ser.close()
            except Exception:  # noqa: BLE001
                pass

    def _fail(self, exc: Exception) -> None:
        self.stats["errors"] += 1
        self.last_error = str(exc)
        log.warning("시리얼 오류 (%s): %s", self.url, exc)
        self.close()

    def read_lines(self) -> list[bytes]:
        """받은 줄들 (\\r 뺌 · 200바이트 넘는 줄은 버림). 오류면 포트를 닫고 빈 목록."""
        if self._ser is None:
            return []
        try:
            data = self._ser.read(self._ser.in_waiting or 1)
        except Exception as exc:  # noqa: BLE001 — SerialException · OSError
            self._fail(exc)
            return []
        if not data:
            return []
        self.stats["rx_bytes"] += len(data)
        self._buf.extend(data)
        lines: list[bytes] = []
        while True:
            pos = self._buf.find(b"\n")
            if pos < 0:
                break
            line = bytes(self._buf[:pos]).replace(b"\r", b"")
            del self._buf[: pos + 1]
            if len(line) + 1 > MAX_MEGA_LINE:
                self.stats["too_long"] += 1
                continue
            self.stats["rx_lines"] += 1
            lines.append(line)
        if len(self._buf) > MAX_BUFFER:
            self.stats["dropped_bytes"] += len(self._buf)
            self._buf.clear()
        return lines

    def write_line(self, line: bytes) -> bool:
        if self._ser is None:
            return False
        gap = self._last_write + self.min_gap_s - time.monotonic()
        if gap > 0:
            time.sleep(gap)
        try:
            self._ser.write(line)
            self._ser.flush()
        except Exception as exc:  # noqa: BLE001
            self._fail(exc)
            return False
        self._last_write = time.monotonic()
        self.stats["tx_lines"] += 1
        return True
