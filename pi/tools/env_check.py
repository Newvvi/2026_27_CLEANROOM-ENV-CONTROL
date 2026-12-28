"""메인 센서 S1 (AHT20+BMP280) 읽기 시험 — 가짜 I2C로 하드웨어 없이 봐요 (표준 라이브러리만).

    python -m tools.env_check            # pi/ 에서 · 몇 초 · 끝 코드 0이면 통과

확인: ① BMP280 보정 계산 = 데이터시트 계산 예 (25.08°C · 100653.27Pa) ② 주소 0x77과 0x76, 다른 칩은 거름
③ BMP280이 없거나 고장 나도 온습도 값과 메가로 가는 env 줄이 그대로 ④ 오래된 값은 비움
⑤ 메가가 보내는 시험용 기압이 S1 값을 덮거나 기록에 남지 않음 ⑥ DB에 S1 값이 남음
"""

from __future__ import annotations

import logging
import sqlite3
import struct
import tempfile
from pathlib import Path
from typing import Any

from collector.env_sensor import (AHT20_ADDR, BMP280_RETRY_S, EnvError, EnvSensor, bmp280_compensate, crc8,
                                  open_bmp280)
from common import topics
from common.bus import LocalBus
from common.config import load_config
from common.protocol import encode_env

# Bosch BMP280 데이터시트의 계산 예
CALIB = (27504, 26435, -1000, 36477, -10685, 3024, 2855, 140, -7, 15500, -14600, 6000)
ADC_T, ADC_P = 519888, 415148
WANT_T, WANT_PA = 25.08, 100653.27


class FakeBus:
    """주소마다 답하는 가짜 I2C. `bmp`는 "ok" · "none"(답 없음) · "bug"(뜻밖의 오류)."""

    def __init__(self, bmp_addr: int = 0x77, chip: int = 0x58) -> None:
        self.bmp_addr, self.chip = bmp_addr, chip
        self.bmp, self.aht_ok = "ok", True
        self.empty = False
        self.opened = 0

    def open(self, _path: str, addr: int) -> "FakeDev":
        self.opened += addr != AHT20_ADDR
        return FakeDev(self, addr)


class FakeDev:
    def __init__(self, bus: FakeBus, addr: int) -> None:
        self.bus, self.addr, self.reg = bus, addr, 0
        self.measured = False

    def _check(self) -> None:
        if self.addr == AHT20_ADDR:
            if not self.bus.aht_ok:
                raise OSError(121, "Remote I/O error")
        elif self.addr != self.bus.bmp_addr or self.bus.bmp == "none":
            raise OSError(121, "Remote I/O error")
        elif self.bus.bmp == "bug":
            raise ValueError("시험: 뜻밖의 오류")

    def write(self, data: bytes) -> None:
        self._check()
        self.reg = data[0]
        self.measured |= self.reg == 0xF4

    def read(self, n: int) -> bytes:
        self._check()
        if self.addr == AHT20_ADDR:
            if n == 1:
                return b"\x18"
            hum, tmp = round(0.45 * 2**20), round((21.5 + 50) / 200 * 2**20)
            body = bytes([0x18, hum >> 12, hum >> 4 & 0xFF, (hum & 0xF) << 4 | tmp >> 16, tmp >> 8 & 0xFF, tmp & 0xFF])
            return body + bytes([crc8(body)])
        if self.reg == 0xD0:
            return bytes([self.bus.chip])
        if self.reg == 0x88:
            return struct.pack("<HhhHhhhhhhhh", *CALIB)
        p, t = (0x80000, 0x80000) if self.bus.empty or not self.measured else (ADC_P, ADC_T)
        return bytes([p >> 12, p >> 4 & 0xFF, (p & 0xF) << 4, t >> 12, t >> 4 & 0xFF, (t & 0xF) << 4])

    def close(self) -> None:
        pass


class FakeLink:
    is_open = True

    def __init__(self) -> None:
        self.lines: list[bytes] = []
        self.stats: dict[str, int] = {}

    def write_line(self, line: bytes) -> bool:
        self.lines.append(line)
        return True

    def close(self) -> None:
        self.is_open = False


def _nap(_s: float) -> None:
    pass


def check_sensor(bad: list[str]) -> None:
    def want(ok: bool, text: str) -> None:
        if not ok:
            bad.append(text)

    t, pa = bmp280_compensate(CALIB, ADC_T, ADC_P)
    want(round(t, 2) == WANT_T and abs(pa - WANT_PA) < 0.05, f"① 데이터시트 계산 예: {t:.2f}C · {pa:.2f}Pa")

    for addr in (0x77, 0x76):
        bus = FakeBus(addr)
        want(open_bmp280("시험", bus.open)[0].addr == addr, f"② 주소 0x{addr:02X}")
    try:
        open_bmp280("시험", FakeBus(0x76, chip=0x60).open)
        bad.append("② 다른 칩(0x60)을 BMP280으로 읽음")
    except EnvError:
        pass

    now = [100.0]
    bus = FakeBus()
    s = EnvSensor("시험", mono=lambda: now[0], opener=bus.open, exists=lambda _p: True)
    aht = bus.open("시험", AHT20_ADDR)

    def cycle() -> None:
        s.poll_once(aht, _nap)
        s.poll_pressure(_nap)

    cycle()
    want(abs((s.latest_pressure() or 0) - WANT_PA / 100) < 0.01 and s.latest() is not None, "② 정상 읽기")
    for state in ("none", "bug"):
        bus.bmp = state
        for _ in range(4):
            now[0] += 2
            cycle()
        want(s.latest() is not None and s.latest_pressure() is None, f"③ BMP280 고장({state}): 온습도는 있고 기압은 비어야 함")
        n = bus.opened
        cycle()
        want(bus.opened == n, f"③ BMP280 고장({state}): 쉬지 않고 다시 찾음")
        bus.bmp = "ok"
        now[0] += BMP280_RETRY_S
        cycle()
        want(s.latest_pressure() is not None, f"③ BMP280이 돌아온 뒤({state}) 다시 읽히지 않음")
    bus.empty = True
    want(not s.poll_pressure(_nap), "③ 잰 값 없음(0x80000)을 값으로 읽음")
    bus.empty, bus.aht_ok = False, False
    for _ in range(4):
        now[0] += 2
        cycle()
    want(s.latest() is None and s.latest_pressure() is not None, "④ AHT20만 고장: 온습도만 비어야 함")
    now[0] += 7
    want(s.latest_pressure() is None, "④ 오래된 기압이 남아 있음")


def check_collector(bad: list[str], db: Path) -> None:
    from collector.service import Collector

    now = [100.0]
    ibus = FakeBus()
    env = EnvSensor("시험", mono=lambda: now[0], opener=ibus.open, exists=lambda _p: True)
    env.start = lambda: None  # type: ignore[method-assign]  # 스레드 대신 아래에서 직접 읽기
    cfg = load_config(read_local=False, environ={}).with_overrides({
        "paths.db": str(db), "paths.export_dir": str(db.parent / "export"), "historian.export_daily": False,
    })
    bus = LocalBus("env_check", sync=True)
    seen: list[dict[str, Any]] = []
    bus.subscribe(topics.mega_tel("th"), lambda *a: seen.append(a[-1]))
    col = Collector(bus, cfg, mono=lambda: now[0], env=env)
    link = FakeLink()
    aht = ibus.open("시험", AHT20_ADDR)
    try:
        col.start()
        col.link, col.link_state = link, "online"  # type: ignore[assignment]

        def turn() -> dict[str, Any]:
            now[0] += 2
            env.poll_once(aht, _nap)
            env.poll_pressure(_nap)
            col._env(now[0])
            col._handle_line(b'{"t":"tel","ms":1,"src":"th","v":{"t_main":1.0,"rh_main":2.0,"p_main":1013.0,"t_work":21.0}}')
            return seen[-1]["v"]

        v = turn()
        if (v["t_main"], v["rh_main"], v["p_main"], v["t_work"]) != (21.5, 45.0, 1006.53, 21.0):
            bad.append(f"⑤ 화면으로 가는 값: {v}")
        ibus.bmp = "none"
        for _ in range(4):
            v = turn()
        if v["p_main"] is not None or v["t_main"] != 21.5:
            bad.append(f"⑤ BMP280 고장일 때 화면으로 가는 값: {v}")
        if link.lines != [encode_env(21.5, 45.0)] * 5:
            bad.append(f"③ 메가로 간 줄: {link.lines}")
    finally:
        col.close()
        bus.close()
    con = sqlite3.connect(db)
    try:
        rows = [r[0] for r in con.execute(
            "SELECT s.v FROM samples s JOIN tags t ON t.id = s.tag_id WHERE t.tag = 'th.p_main'")]
    finally:
        con.close()
    real = {r for r in rows if r is not None}
    if real != {1006.53} or None not in rows:
        bad.append(f"⑥ 기록된 기압: {rows}")


def main() -> int:
    logging.disable(logging.WARNING)  # 일부러 낸 고장의 경고
    bad: list[str] = []
    check_sensor(bad)
    with tempfile.TemporaryDirectory(prefix="env_check_", ignore_cleanup_errors=True) as d:
        check_collector(bad, Path(d) / "t.db")
    for b in bad:
        print("❌", b)
    print("실패" if bad else "✅ 통과 — S1 읽기 · 보정 계산 · 고장 처리 · 기록")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
