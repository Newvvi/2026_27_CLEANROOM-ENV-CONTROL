"""RC522 카드 읽기 시험 — 카드를 대면 읽었다고 출력해요. 파이에서 돌려요.

    python -m access.card_test                # pi/ 에서 · Ctrl+C로 끝
    python -m access.card_test --seconds 30   # 30초 뒤 끝
    python -m access.card_test --version-only # 연결만 확인

카드 번호는 메모리에만 두고 화면에는 뒤 4자리만 보여요. 파일에는 아무것도 쓰지 않아요.
끝 코드: 0 정상, 2 배선 문제.
"""

from __future__ import annotations

import argparse
import time

from access.rc522 import RC522, CardError
from common.config import load_config

POLL_S = 0.1


def tail(uid: bytes) -> str:
    """화면에 보일 뒤 4자리 (16진수)."""
    return uid.hex().upper()[-4:]


class Debounce:
    """같은 카드는 마지막으로 보인 뒤 hold_s가 지나야 다시 세요. 계속 대고 있으면 한 번이에요."""

    def __init__(self, hold_s: float) -> None:
        self.hold_s = hold_s
        self._seen: dict[bytes, float] = {}

    def is_new(self, uid: bytes, now: float) -> bool:
        self._seen = {u: t for u, t in self._seen.items() if now - t < self.hold_s}
        new = uid not in self._seen
        self._seen[uid] = now
        return new


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RC522 카드 읽기 시험")
    ap.add_argument("--seconds", type=float, help="이 시간 뒤 끝냄 (없으면 Ctrl+C까지)")
    ap.add_argument("--version-only", action="store_true", help="버전 값만 읽고 끝냄")
    args = ap.parse_args(argv)

    cfg = load_config().section("access")
    reader = RC522(cfg["spi_bus"], cfg["spi_device"])
    count = errors = 0
    try:
        version = reader.version()
        print(f"RC522 버전 레지스터(0x37): 0x{version:02X}", flush=True)
        if version in (0x00, 0xFF):
            print("배선 문제예요. 전원을 끄고 hardware/pinmap.md의 RC522 #1 핀을 확인하세요.")
            return 2
        if args.version_only:
            return 0

        reader.start()
        debounce = Debounce(cfg["debounce_s"])
        end = None if args.seconds is None else time.monotonic() + args.seconds
        print("카드를 대세요.", flush=True)
        while end is None or time.monotonic() < end:
            try:
                uid = reader.read_uid()
            except CardError:
                errors += 1  # 카드를 대거나 뗄 때 생길 수 있어서 다음에 다시 읽음
                uid = None
            if uid is not None and debounce.is_new(uid, time.monotonic()):
                count += 1
                print(f"{time.strftime('%H:%M:%S')} 카드 읽음 #{count} (뒤 4자리 {tail(uid)})", flush=True)
            time.sleep(POLL_S)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            reader.stop()
        finally:
            reader.close()
    print(f"끝: 읽은 횟수 {count}, 깨진 답 {errors}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
