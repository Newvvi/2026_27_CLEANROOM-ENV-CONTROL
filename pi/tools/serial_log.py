"""시험 스케치의 CSV 줄을 파일로 — `YYYYMMDD_<부품>_<조건>.csv` (AGENTS.md 6장) + PC 시각 열.

    python -m tools.serial_log --port COM5 --part sdp810 --cond door-closed
    python -m tools.serial_log --port /dev/ttyACM0 --part dht11 --cond room --duration 600 --out ../data/temp-humid

- 스케치가 처음에 보내는 머리줄(예: `time_s,dp_pa`)을 열 이름으로 쓰고 앞에 `pc_time_iso,pc_epoch_s`를 붙여요.
- 머리줄이 없으면 `raw` 열 하나로 · `#`으로 시작하는 줄은 주석(따로 .log 파일) · 빈 줄 무시.
- 같은 이름의 파일이 있으면 `_2`, `_3` …을 붙여요 (덮어쓰지 않음). Ctrl+C 또는 --duration으로 끝.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
import time
from pathlib import Path
from typing import Any, TextIO

_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def output_path(out_dir: Path, part: str, cond: str, day: dt.date | None = None) -> Path:
    stamp = (day or dt.date.today()).strftime("%Y%m%d")
    path = out_dir / f"{stamp}_{part}_{cond}.csv"
    n = 2
    while path.exists():
        path = out_dir / f"{stamp}_{part}_{cond}_{n}.csv"
        n += 1
    return path


def looks_like_header(line: str) -> bool:
    """숫자가 아닌 칸만 있으면 머리줄로 봐요."""
    cells = [c.strip() for c in line.split(",")]
    if not cells or not all(cells):
        return False
    for cell in cells:
        try:
            float(cell)
            return False
        except ValueError:
            continue
    return True


class CsvLogger:
    def __init__(self, csv_fh: TextIO, log_fh: TextIO | None = None) -> None:
        self.csv = csv_fh
        self.log = log_fh
        self.header_written = False
        self.raw_mode = False  # 머리줄이 없으면 줄 전체를 `raw` 열 하나에
        self._raw_writer = csv.writer(csv_fh, lineterminator="\n")
        self.rows = 0

    def feed(self, line: str, now: float) -> None:
        line = line.strip()
        if not line:
            return
        if line.startswith("#"):
            if self.log:
                self.log.write(f"{dt.datetime.fromtimestamp(now).isoformat(timespec='milliseconds')} {line}\n")
            return
        if not self.header_written:
            if looks_like_header(line):
                self.csv.write(f"pc_time_iso,pc_epoch_s,{line}\n")
                self.header_written = True
                return
            self.csv.write("pc_time_iso,pc_epoch_s,raw\n")
            self.header_written = True
            self.raw_mode = True
        stamp = dt.datetime.fromtimestamp(now).astimezone().isoformat(timespec="milliseconds")
        if self.raw_mode:
            # 줄 전체가 한 칸 — 쉼표 · 따옴표가 있어도 열이 밀리지 않게 CSV 규칙으로 감싸요
            self._raw_writer.writerow([stamp, f"{now:.3f}", line])
        else:
            self.csv.write(f"{stamp},{now:.3f},{line}\n")
        self.rows += 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m tools.serial_log", description="시리얼 CSV 줄 → 데이터 파일")
    p.add_argument("--port", required=True, help="COM5 · /dev/ttyACM0 · socket://…")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--part", required=True, help="부품 이름 (영어 소문자 · 하이픈: sdp810)")
    p.add_argument("--cond", required=True, help="조건 (door-closed · room-23c …)")
    p.add_argument("--out", type=Path, default=Path("local") / "data", help="저장 폴더 (예: ../data/air-clean)")
    p.add_argument("--duration", type=float, default=None, help="초 (기본: Ctrl+C까지)")
    p.add_argument("--quiet", action="store_true", help="화면에 줄을 보이지 않음")
    a = p.parse_args(argv)
    for name, value in (("--part", a.part), ("--cond", a.cond)):
        if not _NAME_RE.match(value):
            p.error(f"{name}는 영어 소문자 · 숫자 · 하이픈만: {value!r}")

    import serial  # pyserial

    a.out.mkdir(parents=True, exist_ok=True)
    path = output_path(a.out, a.part, a.cond)
    try:
        ser: Any = serial.serial_for_url(a.port, baudrate=a.baud, timeout=0.2)
    except (serial.SerialException, ValueError) as exc:
        print(f"포트를 열 수 없음: {exc}", file=sys.stderr)
        return 2
    print(f"기록: {path}  (Ctrl+C로 끝)", flush=True)
    t_end = time.monotonic() + a.duration if a.duration else None
    buf = bytearray()
    with path.open("w", encoding="utf-8", newline="") as csv_fh, path.with_suffix(".log").open("a", encoding="utf-8") as log_fh:
        logger = CsvLogger(csv_fh, log_fh)
        try:
            while t_end is None or time.monotonic() < t_end:
                data = ser.read(ser.in_waiting or 1)
                if not data:
                    continue
                buf.extend(data)
                while b"\n" in buf:
                    raw, _, rest = bytes(buf).partition(b"\n")
                    buf = bytearray(rest)
                    text = raw.decode("utf-8", "replace").replace("\r", "")
                    logger.feed(text, time.time())
                    if not a.quiet and text.strip():
                        print(text, flush=True)
                csv_fh.flush()
        except KeyboardInterrupt:
            pass
        finally:
            ser.close()
    if path.with_suffix(".log").stat().st_size == 0:
        path.with_suffix(".log").unlink()
    print(f"끝: {logger.rows}줄 → {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
