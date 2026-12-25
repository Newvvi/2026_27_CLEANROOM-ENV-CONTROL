"""메가 형식 시험 — 시험 벡터(`common/protocol_vectors.json`)를 pyserial 포트 하나에 실행해요.

    python -m tools.protocol_check --port socket://127.0.0.1:7000          # 가짜 메가
    python -m tools.protocol_check --port socket://127.0.0.1:7001          # 펌웨어 호스트 빌드
    python -m tools.protocol_check --port COM5                             # 윈도우 · 실제 메가
    python -m tools.protocol_check --port /dev/ttyACM0 --slow              # 수동 10분 시험까지
    python -m tools.protocol_check --list
    python -m tools.protocol_check --port ... --only "sp_*,mode_manual"

종료 코드: 0 모두 통과 · 1 실패 있음 · 2 포트를 열 수 없음 / 인자 오류.
(이 CLI의 인자 · 종료 코드 · CSV 열은 다른 작업이 쓰니 바꾸지 않아요.)
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

PI_DIR = Path(__file__).resolve().parent.parent
if str(PI_DIR) not in sys.path:  # `python pi/tools/protocol_check.py`로 실행해도 되게
    sys.path.insert(0, str(PI_DIR))

from common.vectors import (  # noqa: E402
    VECTORS_FILE,
    CaseResult,
    SerialTransport,
    VectorRunner,
    load_vectors,
    summarize,
)

CSV_COLUMNS = ("name", "kind", "status", "elapsed_ms", "bench", "detail", "missing", "forbidden", "port", "id_base", "run_at")


def _label(port: str) -> str:
    text = re.sub(r"^socket://", "sock-", port)
    text = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return text or "port"


def default_csv(port: str) -> Path:
    stamp = dt.datetime.now().strftime("%Y%m%d")
    out = PI_DIR / "local" / "reports" / f"{stamp}_proto-check_{_label(port)}.csv"
    n = 2
    while out.exists():
        out = out.with_name(f"{stamp}_proto-check_{_label(port)}_{n}.csv")
        n += 1
    return out


def list_cases(vectors: dict) -> None:
    print(f"proto {vectors.get('proto')} · {vectors.get('doc')}")
    print(f"{'kind':8} {'name':28} 조건")
    print(f"{'boot':8} {vectors['boot']['name']:28} {vectors['boot'].get('what', '')}")
    for ob in vectors.get("observe", []):
        print(f"{'observe':8} {ob['name']:28} {ob.get('what', '')}")
    for c in vectors.get("cases", []):
        flags = []
        if c.get("slow"):
            flags.append("slow")
        if c.get("bench"):
            flags.append(f"bench: {c['bench']}")
        if c.get("what"):
            flags.append(c["what"])
        print(f"{'case':8} {c['name']:28} {' · '.join(flags)}")
    print(f"\n케이스 {len(vectors.get('cases', []))}개 + boot + observe {len(vectors.get('observe', []))}개")


def _print_row(r: CaseResult) -> None:
    mark = {"pass": "PASS", "fail": "FAIL", "skip": "skip"}[r.status]
    detail = r.detail
    if r.missing:
        detail += f" · 기다린 것: {json.dumps(r.missing, ensure_ascii=False)}"
    if r.forbidden:
        detail += f" · 금지된 줄: {r.forbidden[0]}"
    print(f"{mark:4} {r.kind:7} {r.name:28} {r.elapsed_ms:7d} ms  {detail}", flush=True)


def write_csv(path: Path, results: list[CaseResult], port: str, base: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    run_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(CSV_COLUMNS)
        for r in results:
            w.writerow([
                r.name, r.kind, r.status, r.elapsed_ms, r.bench, r.detail,
                json.dumps(r.missing, ensure_ascii=False) if r.missing else "",
                " | ".join(r.forbidden), port, base, run_at,
            ])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m tools.protocol_check", description="메가 ↔ 파이 형식 시험 벡터 실행")
    p.add_argument("--port", help="pyserial URL: COM5 · /dev/ttyACM0 · /dev/mega · socket://127.0.0.1:7000")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--vectors", type=Path, default=VECTORS_FILE, help="벡터 파일 (기본 common/protocol_vectors.json)")
    p.add_argument("--slow", action="store_true", help="slow 케이스도 실행 (manual_timeout · 약 10분)")
    p.add_argument("--only", help="이 케이스만 (쉼표 · * 패턴) — 앞 케이스가 만든 상태가 필요할 수 있어요")
    p.add_argument("--list", action="store_true", help="케이스 목록만 보기")
    p.add_argument("--base", type=int, default=None, help="id에 더할 값 (기본 무작위 100~9000)")
    p.add_argument("--csv", type=Path, default=None, help="보고서 CSV (기본 pi/local/reports/YYYYMMDD_proto-check_<포트>.csv)")
    p.add_argument("--no-csv", action="store_true")
    a = p.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    try:
        vectors = load_vectors(a.vectors)
    except (OSError, ValueError) as exc:
        print(f"벡터 파일을 읽을 수 없음: {exc}", file=sys.stderr)
        return 2
    if a.list:
        list_cases(vectors)
        return 0
    if not a.port:
        p.error("--port가 필요해요 (또는 --list)")
    if a.base is not None and not 100 <= a.base <= 9000:
        p.error("--base는 100~9000")

    only = [s.strip() for s in a.only.split(",") if s.strip()] if a.only else None
    tp = SerialTransport(a.port, a.baud)
    runner = VectorRunner(tp, vectors, base=a.base, include_slow=a.slow, only=only, on_result=_print_row)
    print(f"포트 {a.port} · {a.baud}bps · id base {runner.base} · {time.strftime('%H:%M:%S')}")
    print(f"{'결과':4} {'kind':7} {'name':28} {'시간':>10}  내용")
    t0 = time.monotonic()
    try:
        results = runner.run()
    except Exception as exc:  # noqa: BLE001 — 포트 오류 등
        print(f"실행 실패: {exc}", file=sys.stderr)
        return 2
    finally:
        tp.close()
    total = summarize(results)
    print(f"\n통과 {total['pass']} · 실패 {total['fail']} · 건너뜀 {total['skip']} · {time.monotonic() - t0:.1f}초")
    if not a.no_csv:
        out = a.csv or default_csv(a.port)
        write_csv(out, results, a.port, runner.base)
        print(f"보고서: {out}")
    return 0 if total["fail"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
