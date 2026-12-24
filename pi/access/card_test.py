"""RC522 두 개로 카드 읽기 시험 — 들어가기(#1)와 나가기(#2)를 번갈아 읽고 출력해요. 파이에서 돌려요.

    python -m access.card_test                # pi/ 에서 · Ctrl+C로 끝
    python -m access.card_test --seconds 30   # 30초 뒤 끝
    python -m access.card_test --version-only # 연결만 확인

한 바퀴에 둘 다 읽히면 나가기를 먼저 출력해요. 문은 움직이지 않아요.
카드 번호는 메모리에만 두고 화면에는 뒤 4자리만 보여요. 파일에는 아무것도 쓰지 않아요.
끝 코드: 0 정상, 2 배선 문제.
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass

from access.rc522 import RC522, CardError, ResetLine
from common.config import load_config

POLL_S = 0.05
TOUCH_GAP_S = 1.0
ENTRY, EXIT = "들어가기(#1)", "나가기(#2)"


def tail(uid: bytes) -> str:
    """화면에 보일 뒤 4자리 (16진수)."""
    return uid.hex().upper()[-4:]


class Debounce:
    """같은 카드는 센 때부터 hold_s 안에는 어느 리더에서도 다시 세지 않아요.

    한 리더에 계속 대고 있으면 한 번만 세요. TOUCH_GAP_S 넘게 안 보이면 뗀 것으로 봐요.
    """

    def __init__(self, hold_s: float) -> None:
        self.hold_s = hold_s
        self._counted: dict[bytes, float] = {}  # 카드 → 마지막으로 센 때
        self._touch: dict[tuple[str, bytes], float] = {}  # 세고 나서 아직 대고 있는 카드 → 마지막으로 보인 때

    def is_new(self, uid: bytes, where: str, now: float) -> bool:
        self._touch = {k: t for k, t in self._touch.items() if now - t < TOUCH_GAP_S}
        self._counted = {u: t for u, t in self._counted.items() if now - t < self.hold_s}
        key = (where, uid)
        if key in self._touch:
            self._touch[key] = now
            return False
        if uid in self._counted:
            return False
        self._counted[uid] = self._touch[key] = now
        return True


@dataclass
class Station:
    """리더 하나와 그 리더의 횟수."""

    name: str
    reader: RC522
    count: int = 0
    errors: int = 0


def read_round(stations: list[Station], debounce: Debounce) -> list[tuple[Station, bytes]]:
    """리더를 순서대로 한 번씩 읽고 새로 센 카드를 돌려줘요. 순서가 앞인 리더가 먼저예요."""
    found = []
    for st in stations:
        try:
            uid = st.reader.poll()
        except CardError:
            st.errors += 1  # 카드를 대거나 뗄 때 생길 수 있어서 다음 바퀴에 다시 읽음
            continue
        if uid is not None and debounce.is_new(uid, st.name, time.monotonic()):
            st.count += 1
            found.append((st, uid))
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RC522 두 개로 카드 읽기 시험")
    ap.add_argument("--seconds", type=float, help="이 시간 뒤 끝냄 (없으면 Ctrl+C까지)")
    ap.add_argument("--version-only", action="store_true", help="버전 값만 읽고 끝냄")
    args = ap.parse_args(argv)

    cfg = load_config().section("access")
    reset = ResetLine()
    stations: list[Station] = []
    try:
        # 나가기가 앞이라 한 바퀴에 둘 다 읽히면 나가기가 먼저 나와요
        for name, device in ((EXIT, cfg["spi_device_exit"]), (ENTRY, cfg["spi_device"])):
            stations.append(Station(name, RC522(cfg["spi_bus"], device)))
        in_order = stations[::-1]  # 화면에는 #1부터

        bad = False
        for st in in_order:
            version = st.reader.version()
            print(f"{st.name} 버전 레지스터(0x37): 0x{version:02X}", flush=True)
            bad = bad or version in (0x00, 0xFF)
        if bad:
            print("0x00이나 0xFF인 쪽은 배선 문제예요. 전원을 끄고 hardware/pinmap.md의 RC522 핀을 확인하세요.")
            return 2
        if args.version_only:
            return 0

        for st in stations:
            st.reader.start()
        debounce = Debounce(cfg["debounce_s"])
        started = time.monotonic()
        rounds = 0
        print("카드를 대세요.", flush=True)
        try:
            while args.seconds is None or time.monotonic() - started < args.seconds:
                for st, uid in read_round(stations, debounce):
                    print(f"{time.strftime('%H:%M:%S')} {st.name} 카드 읽음 (뒤 4자리 {tail(uid)})", flush=True)
                rounds += 1
                time.sleep(POLL_S)
        except KeyboardInterrupt:
            print()
        took = time.monotonic() - started
        for st in in_order:
            print(f"{st.name}: 읽은 횟수 {st.count}, 깨진 답 {st.errors}", flush=True)
        if rounds:
            print(f"한 바퀴 평균 {took / rounds * 1000:.0f}ms ({rounds}바퀴)", flush=True)
        return 0
    finally:
        for st in stations:
            st.reader.close()
        reset.close()  # RST가 풀려요. 안테나는 바퀴마다 이미 꺼져 있어요


if __name__ == "__main__":
    raise SystemExit(main())
