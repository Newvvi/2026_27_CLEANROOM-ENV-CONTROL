"""V0 평가 — pipeline 기록(CSV) + 매트 기준점(gt_points_k*.csv) → 위치 오차 · 재현율 · 정밀도 · FPS · 지연 (parts/integration/vision.md 6장).

준비 (pi/ 폴더에서)
  1. python -m vision.markers --out <인쇄 폴더>                    → gt_points_k3.csv (P01~P12 · 매트 m)
  2. 사람 한 명이 기준점 십자 위에 차례로 서서 (점마다 5초쯤) 녹화 또는 실시간 실행
     python -m vision.pipeline --config vision/config.json --source clip.mp4 --dry-run \\
         --log-csv out/track.csv --stats-out out/stats.json
  3. 언제 어느 점에 섰는지 → segments.csv (빈 틀: --template)
     python -m vision.evaluate --gt gt_points_k3.csv --template out/segments.csv
  4. python -m vision.evaluate --log out/track.csv --gt gt_points_k3.csv --segments out/segments.csv \\
         --stats out/stats.json --json-out out/eval.json

segments.csv — point_id,t_start_s,t_end_s[,persons]
  - point_id: 기준점 ID (P01 …) · 비우거나 "empty"면 아무도 없는 구간 (잘못 감지 · 정밀도 확인용)
  - 시각: pipeline 기록의 t_s (영상 속 초 · 실시간이면 시작 뒤 초) · 1e9보다 크면 유닉스 시각(ts)으로 봄
  - persons: 그 구간의 사람 수 (기본: point_id가 있으면 1 · 없으면 0)
  - 구간 앞뒤 --trim-s(기본 0.5 s)는 걸어 들어오는 중이라 빼요
--segments 대신 --auto: 한 자리에 2초 넘게 머문 곳을 찾아 가장 가까운 기준점에 짝지음 (빠른 확인용 ·
  가까운 점으로 짝지으니 오차가 실제보다 작게 나올 수 있어요 → 기준 판정에는 segments를 쓰세요)

계산
  - 프레임마다(기록의 kind=frame 줄) 그 구간 기준점에서 --gate-m(기본 0.5 m) 안의 가장 가까운 측정 = 맞음(TP)
  - 위치 오차 = 맞은 측정 ↔ 기준점 거리 · 재현율 = 맞은 프레임 ÷ 사람이 있던 프레임
  - 정밀도 = TP ÷ (TP + 남는 측정) · 남는 측정 = gate 밖 · 사람이 없던 구간의 모든 측정
  - 측정 = 걸러낸 뒤 · 추적 전(kind=meas · 기본) 또는 --kind track (추적 결과 · 번호 유지 확인)
  - 재현율 · 정밀도는 감지 + 걸러내기 + 바닥 보정을 모두 거친 값이에요 (감지기만의 값은 "감지기 상자 수"로 따로)
  - FPS · 지연은 --stats (pipeline --stats-out) · 파일 입력이면 지연 = 처리 시간만 (촬영 → 읽기 시간 없음)
기준 (parts/integration/vision.md 6장 V0 · 숫자는 V0 결과를 보고 다시 정해요)
  재현율 · 정밀도 ≥ 0.95 · 위치 오차 중앙값 ≤ 10 cm · p90 ≤ 20 cm (마커) / ≤ 20 · ≤ 35 cm (고정 스탠드 · 마커 없이)
  · 5 FPS · 지연 ≤ 1 s · 설치 ≤ 10분 (--setup-min · 사람이 잰 값)
"방을 옮겨도 같은지"는 방마다 따로 평가해서 두 결과를 비교해요 (--json-out 두 개).

끝 코드: 0 = 잰 기준 모두 통과 · 1 = 하나라도 못 미침 · 2 = 입력 오류
담당: 박지원 (integration) · 2026-12-19 · 실제 카메라 · 사람으로는 확인 전 (합성 데이터로만 시험)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np

# parts/integration/vision.md 6장 V0 기준 (m · FPS · ms · 분)
CRITERIA: dict[str, dict[str, float]] = {
    "markers": {"recall": 0.95, "precision": 0.95, "err_median_m": 0.10, "err_p90_m": 0.20},
    "fixed": {"recall": 0.95, "precision": 0.95, "err_median_m": 0.20, "err_p90_m": 0.35},
}
FPS_MIN = 5.0
LATENCY_MAX_MS = 1000.0
SETUP_MAX_MIN = 10.0
UNIX_TS = 1e9           # 이보다 큰 구간 시각은 유닉스 시각으로 봄
EMPTY_IDS = ("", "-", "empty", "none")


class EvalError(RuntimeError):
    """입력 파일 문제."""


# ---------------------------------------------------------------- 읽기
@dataclass(frozen=True)
class GtPoint:
    id: str
    x: float
    y: float
    zone: str


@dataclass
class Segment:
    point_id: str            # "" = 아무도 없음
    t0: float
    t1: float
    persons: int
    unix: bool = False       # True면 t0 · t1이 유닉스 시각
    auto: bool = False


@dataclass
class FrameRec:
    t: float
    ts: float
    index: int
    n_det: int | None = None
    n_used: int | None = None
    latency_ms: float | None = None
    floor_ok: bool | None = None
    meas: list[tuple[float, float, str, float]] = field(default_factory=list)   # (x, y, zone, conf)
    track: list[tuple[int, float, float, str, float]] = field(default_factory=list)


def _f(v: str) -> float | None:
    v = (v or "").strip()
    if v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def read_gt(path: str | Path) -> dict[str, GtPoint]:
    """markers.py write_gt_csv: point_id,gt_x_m,gt_y_m,zone."""
    out: dict[str, GtPoint] = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        need = {"point_id", "gt_x_m", "gt_y_m"}
        if not need <= set(r.fieldnames or []):
            raise EvalError(f"{path}: 열 {sorted(need)}이 필요해요 (markers.py의 gt_points_k*.csv)")
        for row in r:
            pid = row["point_id"].strip()
            x, y = _f(row["gt_x_m"]), _f(row["gt_y_m"])
            if not pid or x is None or y is None:
                continue
            out[pid] = GtPoint(pid, x, y, (row.get("zone") or "").strip())
    if not out:
        raise EvalError(f"{path}: 기준점이 없어요")
    return out


def read_log(path: str | Path) -> list[FrameRec]:
    """pipeline CsvLog → 프레임 목록 (frame 줄이 없는 옛 기록이면 meas · track 줄로 프레임을 만듦)."""
    frames: dict[int, FrameRec] = {}
    has_frame_rows = False
    with open(path, newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        need = {"t_s", "ts", "frame", "kind", "x_m", "y_m"}
        if not need <= set(r.fieldnames or []):
            raise EvalError(f"{path}: pipeline --log-csv 기록이 아니에요 (열 {sorted(need)} 필요)")
        for row in r:
            try:
                idx = int(row["frame"])
                t, ts = float(row["t_s"]), float(row["ts"])
            except (TypeError, ValueError):
                continue
            fr = frames.get(idx)
            if fr is None:
                fr = frames[idx] = FrameRec(t, ts, idx)
            kind = row["kind"].strip()
            if kind == "frame":
                has_frame_rows = True
                nd, nu, lat = _f(row.get("n_det", "")), _f(row.get("n_used", "")), _f(row.get("latency_ms", ""))
                fo = _f(row.get("floor_ok", ""))
                fr.n_det = None if nd is None else int(nd)
                fr.n_used = None if nu is None else int(nu)
                fr.latency_ms = lat
                fr.floor_ok = None if fo is None else bool(fo)
                continue
            x, y = _f(row["x_m"]), _f(row["y_m"])
            if x is None or y is None:
                continue
            conf = _f(row.get("conf", "")) or 0.0
            zone = (row.get("zone") or "").strip()
            if kind == "meas":
                fr.meas.append((x, y, zone, conf))
            elif kind == "track":
                tid = _f(row.get("id", ""))
                fr.track.append((-1 if tid is None else int(tid), x, y, zone, conf))
    out = sorted(frames.values(), key=lambda fr: fr.index)
    if not out:
        raise EvalError(f"{path}: 기록이 비어 있어요")
    if not has_frame_rows:
        print("⚠ frame 줄이 없는 기록이에요 (옛 pipeline) → 아무것도 못 찾은 프레임을 셀 수 없어 재현율이 높게 나와요",
              file=sys.stderr)
    return out


def read_segments(path: str | Path) -> list[Segment]:
    out: list[Segment] = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        need = {"point_id", "t_start_s", "t_end_s"}
        if not need <= set(r.fieldnames or []):
            raise EvalError(f"{path}: 열 {sorted(need)}이 필요해요 (--template으로 빈 틀)")
        for n, row in enumerate(r, start=2):
            t0, t1 = _f(row["t_start_s"]), _f(row["t_end_s"])
            if t0 is None or t1 is None:
                continue  # 빈 틀의 채우지 않은 줄
            if t1 <= t0:
                raise EvalError(f"{path} {n}번째 줄: t_end_s ≤ t_start_s")
            pid = (row["point_id"] or "").strip()
            if pid.lower() in EMPTY_IDS:
                pid = ""
            p = _f(row.get("persons", "") or "")
            out.append(Segment(pid, t0, t1, int(p) if p is not None else (1 if pid else 0),
                               unix=t0 > UNIX_TS))
    if not out:
        raise EvalError(f"{path}: 시각을 채운 구간이 없어요")
    return out


def read_stats(path: str | Path | None) -> dict[str, Any]:
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_template(gt: dict[str, GtPoint], path: str | Path, dwell_s: float = 5.0, gap_s: float = 3.0) -> Path:
    """기준점 순서대로 빈 구간 틀 (시각은 비워 둠 · 예시는 주석 열)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["point_id", "t_start_s", "t_end_s", "persons", "_example_start", "_example_end", "_zone"])
        w.writerow(["empty", "", "", "0", "0.0", f"{gap_s:.1f}", ""])
        t = gap_s
        for g in gt.values():
            w.writerow([g.id, "", "", "1", f"{t:.1f}", f"{t + dwell_s:.1f}", g.zone])
            t += dwell_s + gap_s
    return p


# ---------------------------------------------------------------- 자동 구간
def auto_segments(frames: Sequence[FrameRec], gt: dict[str, GtPoint], radius_m: float = 0.15,
                  min_dwell_s: float = 2.0, assign_m: float = 0.3) -> list[Segment]:
    """측정이 한 개인 프레임이 radius 안에 min_dwell 넘게 머문 곳 → 가장 가까운 기준점 (assign_m 안 · 겹치면 긴 쪽)."""
    runs: list[tuple[float, float, np.ndarray]] = []   # (t0, t1, 위치들 [N, 2])
    cur: list[tuple[float, float, float]] = []

    def close() -> None:
        if cur and cur[-1][0] - cur[0][0] >= min_dwell_s:
            runs.append((cur[0][0], cur[-1][0], np.array([(x, y) for _, x, y in cur])))

    for fr in frames:
        if len(fr.meas) != 1:
            continue
        x, y = fr.meas[0][0], fr.meas[0][1]
        if cur:
            med = np.median(np.array([(a, b) for _, a, b in cur[-15:]]), axis=0)
            if math.hypot(x - med[0], y - med[1]) > radius_m:
                close()
                cur = []
        cur.append((fr.t, x, y))
    close()
    best: dict[str, tuple[float, Segment]] = {}
    pts = list(gt.values())
    for t0, t1, xy in runs:
        c = np.median(xy, axis=0)
        d = [math.hypot(c[0] - g.x, c[1] - g.y) for g in pts]
        i = int(np.argmin(d))
        if d[i] > assign_m:
            continue
        seg = Segment(pts[i].id, t0, t1, 1, auto=True)
        if pts[i].id not in best or (t1 - t0) > best[pts[i].id][0]:
            best[pts[i].id] = (t1 - t0, seg)
    return sorted((s for _, s in best.values()), key=lambda s: s.t0)


# ---------------------------------------------------------------- 계산
def _pct(v: Sequence[float], q: float) -> float | None:
    return float(np.percentile(np.asarray(v, np.float64), q)) if len(v) else None


def _r(v: float | None, n: int = 4) -> float | None:
    return None if v is None else round(float(v), n)


def evaluate(frames: Sequence[FrameRec], gt: dict[str, GtPoint], segments: Sequence[Segment],
             kind: str = "meas", gate_m: float = 0.5, trim_s: float = 0.5) -> dict[str, Any]:
    tp = fn = fp = 0
    det_hit = det_frames = 0
    errs: list[float] = []
    zone_ok = zone_n = 0
    per_point: dict[str, dict[str, Any]] = {}
    unknown: set[str] = set()
    no_floor = 0
    used_frames = 0
    for seg in segments:
        g = gt.get(seg.point_id) if seg.point_id else None
        if seg.point_id and g is None:
            unknown.add(seg.point_id)
            continue
        a, b = seg.t0 + trim_s, seg.t1 - trim_s
        if b <= a:
            continue
        sel = [fr for fr in frames if a <= (fr.ts if seg.unix else fr.t) <= b]
        pe: list[float] = []
        ids: set[int] = set()
        s_tp = s_fn = s_fp = 0
        for fr in sel:
            used_frames += 1
            if fr.floor_ok is False:
                no_floor += 1
            pts = [(x, y, z) for x, y, z, _c in fr.meas] if kind == "meas" else \
                  [(x, y, z) for _i, x, y, z, _c in fr.track]
            if kind == "track":
                ids.update(i for i, *_ in fr.track)
            if fr.n_det is not None and seg.persons > 0:
                det_frames += 1
                det_hit += int(fr.n_det >= seg.persons)
            if g is None or seg.persons == 0:
                s_fp += len(pts)
                continue
            if pts:
                d = [math.hypot(x - g.x, y - g.y) for x, y, _z in pts]
                j = int(np.argmin(d))
                if d[j] <= gate_m:
                    s_tp += 1
                    s_fp += len(pts) - 1 if seg.persons == 1 else max(0, len(pts) - seg.persons)
                    pe.append(d[j])
                    if g.zone:
                        zone_n += 1
                        zone_ok += int(pts[j][2] == g.zone)
                    continue
            s_fn += 1
            s_fp += len(pts)
        tp, fn, fp = tp + s_tp, fn + s_fn, fp + s_fp
        errs += pe
        key = seg.point_id or "empty"
        pp = per_point.setdefault(key, {"frames": 0, "tp": 0, "fn": 0, "fp": 0, "err": []})
        pp["frames"] += len(sel)
        pp["tp"] += s_tp
        pp["fn"] += s_fn
        pp["fp"] += s_fp
        pp["err"] += pe
        if kind == "track":
            pp.setdefault("track_ids", set()).update(ids)
    points_out: dict[str, Any] = {}
    for k, pp in per_point.items():
        e = pp.pop("err")
        ids = pp.pop("track_ids", None)
        pp["err_median_m"] = _r(_pct(e, 50))
        pp["err_max_m"] = _r(max(e) if e else None)
        if k in gt:  # 점별 재현율
            pp["recall"] = _r(pp["tp"] / max(1, pp["tp"] + pp["fn"]), 3)
        if ids is not None:
            pp["track_ids"] = sorted(ids)
        points_out[k] = pp
    return {
        "kind": kind, "gate_m": gate_m, "trim_s": trim_s, "segments": len(segments), "frames": used_frames,
        "frames_no_floor": no_floor, "tp": tp, "fn": fn, "fp": fp,
        "recall": _r(tp / (tp + fn), 4) if tp + fn else None,
        "precision": _r(tp / (tp + fp), 4) if tp + fp else None,
        "detector_box_recall": _r(det_hit / det_frames, 4) if det_frames else None,
        "err_median_m": _r(_pct(errs, 50)), "err_p90_m": _r(_pct(errs, 90)),
        "err_max_m": _r(max(errs) if errs else None), "err_n": len(errs),
        "zone_accuracy": _r(zone_ok / zone_n, 4) if zone_n else None,
        "unknown_points": sorted(unknown), "points": points_out,
    }


def bias(frames: Sequence[FrameRec], gt: dict[str, GtPoint], segments: Sequence[Segment], gate_m: float,
         trim_s: float) -> tuple[float, float] | None:
    """맞은 측정의 평균 치우침 (dx, dy) m — y가 +면 카메라 쪽(앞)으로 밀림."""
    d: list[tuple[float, float]] = []
    for seg in segments:
        g = gt.get(seg.point_id) if seg.point_id else None
        if g is None or seg.persons != 1:
            continue
        for fr in frames:
            t = fr.ts if seg.unix else fr.t
            if not (seg.t0 + trim_s <= t <= seg.t1 - trim_s) or not fr.meas:
                continue
            dd = [(x - g.x, y - g.y) for x, y, _z, _c in fr.meas]
            j = int(np.argmin([math.hypot(*v) for v in dd]))
            if math.hypot(*dd[j]) <= gate_m:
                d.append(dd[j])
    if not d:
        return None
    m = np.mean(np.array(d), axis=0)
    return float(m[0]), float(m[1])


def judge(res: dict[str, Any], stats: dict[str, Any], mode: str, setup_min: float | None,
          frames: Sequence[FrameRec]) -> list[dict[str, Any]]:
    """V0 기준 표 → [{name, value, limit, ok(None = 안 잼)}]."""
    c = CRITERIA[mode]
    lat = (stats.get("latency_ms") or {}).get("p90")
    if lat is None:
        ls = [fr.latency_ms for fr in frames if fr.latency_ms is not None]
        lat = _pct(ls, 90)
    fps = stats.get("fps")
    rows = [
        ("재현율", res["recall"], f"≥ {c['recall']}", None if res["recall"] is None else res["recall"] >= c["recall"]),
        ("정밀도", res["precision"], f"≥ {c['precision']}",
         None if res["precision"] is None else res["precision"] >= c["precision"]),
        ("위치 오차 중앙값 (m)", res["err_median_m"], f"≤ {c['err_median_m']}",
         None if res["err_median_m"] is None else res["err_median_m"] <= c["err_median_m"]),
        ("위치 오차 p90 (m)", res["err_p90_m"], f"≤ {c['err_p90_m']}",
         None if res["err_p90_m"] is None else res["err_p90_m"] <= c["err_p90_m"]),
        ("FPS", fps, f"≥ {FPS_MIN:g}", None if fps is None else fps >= FPS_MIN),
        ("지연 p90 (ms)", None if lat is None else round(lat, 1), f"≤ {LATENCY_MAX_MS:g}",
         None if lat is None else lat <= LATENCY_MAX_MS),
        ("설치 (분)", setup_min, f"≤ {SETUP_MAX_MIN:g}", None if setup_min is None else setup_min <= SETUP_MAX_MIN),
    ]
    return [{"name": n, "value": v, "limit": lim, "ok": ok} for n, v, lim, ok in rows]


# ---------------------------------------------------------------- CLI
def _fmt(v: Any) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.3f}" if abs(v) < 10 else f"{v:.1f}"
    return str(v)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vision.evaluate",
                                 description="V0 평가: pipeline 기록 + 매트 기준점 → 위치 오차 · 재현율 · 정밀도 · FPS · 지연")
    ap.add_argument("--log", help="pipeline --log-csv 기록")
    ap.add_argument("--gt", required=True, help="markers.py의 gt_points_k*.csv")
    ap.add_argument("--segments", help="point_id,t_start_s,t_end_s[,persons] (언제 어느 점에 섰는지)")
    ap.add_argument("--auto", action="store_true", help="segments 없이 머문 자리를 찾아 짝짓기 (빠른 확인용 · 낙관적)")
    ap.add_argument("--stats", help="pipeline --stats-out JSON (FPS · 지연 · 바닥 보정)")
    ap.add_argument("--mode", choices=("markers", "fixed"),
                    help="기준 (기본: stats의 바닥 보정이 파일이면 fixed, 아니면 markers)")
    ap.add_argument("--kind", choices=("meas", "track"), default="meas", help="측정(추적 전 · 기본) 또는 추적 결과")
    ap.add_argument("--gate-m", type=float, default=0.5, help="기준점에서 이 안이면 맞은 감지 (기본 0.5 m)")
    ap.add_argument("--trim-s", type=float, default=0.5, help="구간 앞뒤에서 뺄 시간 (기본 0.5 s)")
    ap.add_argument("--setup-min", type=float, help="설치에 걸린 시간 (분 · 사람이 잰 값)")
    ap.add_argument("--json-out", help="결과 JSON")
    ap.add_argument("--template", help="segments.csv 빈 틀을 이 경로로 만들고 끝")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        gt = read_gt(a.gt)
        if a.template:
            print(f"빈 틀: {write_template(gt, a.template)} (t_start_s · t_end_s를 채우세요 · _example 열은 무시돼요)")
            return 0
        if not a.log:
            ap.error("--log가 필요해요")
        if not a.segments and not a.auto:
            ap.error("--segments 또는 --auto가 필요해요")
        frames = read_log(a.log)
        stats = read_stats(a.stats)
        segs = read_segments(a.segments) if a.segments else auto_segments(frames, gt)
    except (EvalError, OSError, json.JSONDecodeError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    if not segs:
        print("✗ 자동으로 찾은 구간이 없어요 (한 자리에 2초 넘게 선 사람이 없음) → --segments를 쓰세요", file=sys.stderr)
        return 2
    floor = stats.get("floor") or {}
    src = stats.get("floor_source") or floor.get("source")
    mode = a.mode or ("fixed" if src == "file" or stats.get("floor_mode") == "fixed" else "markers")
    res = evaluate(frames, gt, segs, a.kind, a.gate_m, a.trim_s)
    b = bias(frames, gt, segs, a.gate_m, a.trim_s)
    rows = judge(res, stats, mode, a.setup_min, frames)

    print(f"기록 {Path(a.log).name} · 프레임 {len(frames)}개 · 구간 {len(segs)}개"
          + (" (자동 짝짓기 · 낙관적)" if a.auto and not a.segments else "")
          + f" · 평가에 쓴 프레임 {res['frames']} (바닥 없음 {res['frames_no_floor']}) · 측정 {a.kind} · "
            f"기준 {'마커' if mode == 'markers' else '고정 스탠드 (마커 없이)'}")
    if res["unknown_points"]:
        print(f"⚠ 기준점 파일에 없는 ID: {', '.join(res['unknown_points'])} (빼고 계산)")
    if floor:
        kind = {"file": "저장 파일", "markers": "마커"}.get(src or "", "?")
        print(f"바닥 보정: {kind} · 마커 {floor.get('marker_ids')} · 맞춤 오차 "
              f"{_fmt(floor.get('rms_m'))} m · 하나 빼고 {_fmt(floor.get('loo_rms_m'))} m · 렌즈 보정 "
              f"{'O' if floor.get('undistorted') else 'X'}")
    print(f"TP {res['tp']} · FN {res['fn']} · FP {res['fp']} · 감지기 상자 수 기준 재현율 "
          f"{_fmt(res['detector_box_recall'])} · 구역 맞음 {_fmt(res['zone_accuracy'])} · 오차 표본 {res['err_n']}개"
          + (f" · 최대 {_fmt(res['err_max_m'])} m" if res["err_max_m"] is not None else ""))
    if b is not None:
        print(f"평균 치우침 dx {b[0] * 100:+.1f} cm · dy {b[1] * 100:+.1f} cm (dy + = 카메라 쪽 · 늘 한쪽이면 발 위치 · "
              "보정 문제)")
    print("\n| 점 | 프레임 | TP | FN | FP | 오차 중앙값 m | 최대 m |" + (" 추적 번호 |" if a.kind == "track" else ""))
    print("|---|---|---|---|---|---|---|" + ("---|" if a.kind == "track" else ""))
    for k, pp in res["points"].items():
        print(f"| {k} | {pp['frames']} | {pp['tp']} | {pp['fn']} | {pp['fp']} | {_fmt(pp['err_median_m'])} | "
              f"{_fmt(pp['err_max_m'])} |" + (f" {pp.get('track_ids', [])} |" if a.kind == "track" else ""))
    print("\n| V0 기준 | 값 | 기준 | 판정 |\n|---|---|---|---|")
    for r in rows:
        mark = "—" if r["ok"] is None else ("✅" if r["ok"] else "❌")
        print(f"| {r['name']} | {_fmt(r['value'])} | {r['limit']} | {mark} |")
    if stats and not stats.get("live", True):
        print("※ 파일 입력: 지연 = 처리 시간만 · FPS = 이 컴퓨터의 처리 속도 (파이 4 실측이 아님)")
    measured = [r for r in rows if r["ok"] is not None]
    passed = all(r["ok"] for r in measured)
    print(f"\n{'통과' if passed else '못 미침'} (잰 기준 {len(measured)}/{len(rows)}개 · 안 잰 것은 —)")
    if a.json_out:
        p = Path(a.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        out = {"log": str(a.log), "gt": str(a.gt), "mode": mode, "auto_segments": bool(a.auto and not a.segments),
               "result": res, "bias_m": None if b is None else [round(b[0], 4), round(b[1], 4)],
               "criteria": rows, "passed": passed, "stats": stats}
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"저장: {p}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
