"""렌즈 보정 (내부 값) — ChArUco 보정판 사진 · 영상 → camera_matrix · dist_coeffs JSON (parts/integration/vision.md 3장).

보정판은 markers.py가 인쇄 파일로 만든 것과 같은 규격 (aruco.BOARD_PRESETS: a4 5×7 · a3 7×9 · DICT_4X4_50).
결과 JSON은 floor.py `Intrinsics.load`가 읽어요: camera_matrix [3×3] · dist_coeffs [k1 k2 p1 p2 k3] · image_size [w, h]
· rms_px · lens_note (+ 확인용 정보). config.json의 camera.intrinsics에 이 파일 경로를 적어요.

찍는 법 (집에서 한 번 · 초점 · 조리개 링을 고정한 뒤)
- 처리 프레임과 **같은 센서 모드 · 화각**으로 (2028×1520 전체 화각 · 크기만 다르면 floor.py가 비율로 맞춰요)
- 20~30장 · 화면 네 귀퉁이 · 가장자리까지 골고루 · 판을 여러 방향으로 기울여서 (정면만 찍으면 초점 거리가 흔들려요)
- 판은 평평하게 (우드락) · 반사 · 흔들림 없이

실행 예 (pi/ 폴더에서)
  python -m vision.calibrate --images calib/shots --board a3 --square-mm 37.8 --out calib/intrinsics.json \\
      --lens-note "HQ 6mm f/4 · 초점 2.5 m 고정"
  python -m vision.calibrate --video calib/board.mp4 --every 0.5 --board a3 --square-mm 37.8 --out calib/intrinsics.json
  python -m vision.calibrate ... --preview out/undistort.jpg    # 왜곡을 편 그림으로 눈으로 확인

통과 눈높이 (확인 필요): 재투영 RMS ≲ 0.5 px (같은 판 · 좋은 사진이면 보통 0.2~0.5 px · 일반적인 경험값)
담당: 박지원 (integration) · 2026-12-19 · 실제 HQ 카메라로는 확인 전 (합성 그림으로만 시험)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Sequence

import cv2
import numpy as np

from . import aruco
from .source import IMAGE_EXT

# IMX477 유효 영역 가로 (mm) = 4056 px × 1.55 µm · rig-plan.py와 같은 값 (전체 화각 모드일 때만 초점 거리 환산에 씀)
SENSOR_W_MM: float = 6.287


@dataclass
class View:
    name: str
    obj: np.ndarray      # [N, 1, 3] float32 보정판 좌표 (m)
    img: np.ndarray      # [N, 1, 2] float32 px
    err_px: float = 0.0  # 이 장의 재투영 RMS (보정 뒤)


# ---------------------------------------------------------------- 입력
def iter_images(paths: Sequence[str]) -> Iterator[tuple[str, np.ndarray]]:
    """폴더(이름순) · 파일 → (이름, BGR)."""
    files: list[Path] = []
    for s in paths:
        p = Path(s)
        if p.is_dir():
            files += sorted(q for q in p.iterdir() if q.suffix.lower() in IMAGE_EXT)
        elif p.is_file():
            files.append(p)
        else:
            print(f"⚠ 없음: {s}", file=sys.stderr)
    for f in files:
        img = cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR)  # 윈도우 한글 경로 대비
        if img is None:
            print(f"⚠ 그림을 읽을 수 없어요: {f}", file=sys.stderr)
            continue
        yield f.name, img


def iter_video(path: str, every_s: float) -> Iterator[tuple[str, np.ndarray]]:
    """영상 → every_s초마다 한 장 (비슷한 장면이 너무 많으면 특정 자세로 치우쳐요)."""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"영상을 열 수 없어요: {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0) or 30.0
    step = max(1, int(round(every_s * fps)))
    i = 0
    try:
        while True:
            ok, img = cap.read()
            if not ok or img is None:
                break
            if i % step == 0:
                yield f"{Path(path).stem}@{i / fps:.2f}s", img
            i += 1
    finally:
        cap.release()


def detect_view(name: str, image: np.ndarray, board: cv2.aruco.CharucoBoard,
                det: cv2.aruco.CharucoDetector, min_corners: int) -> tuple[View | None, str]:
    """한 장 → View (꼭짓점이 모자라면 None과 이유)."""
    corners, ids = aruco.detect_charuco(image, det)          # [N, 2] · [N]
    if len(ids) < min_corners:
        return None, f"꼭짓점 {len(ids)}개 (필요 {min_corners}개)"
    obj, img = board.matchImagePoints(corners.reshape(-1, 1, 2), ids.reshape(-1, 1))
    if obj is None or img is None or len(obj) < min_corners:
        return None, "보정판 좌표와 짝짓기 실패"
    obj = np.asarray(obj, np.float32).reshape(-1, 1, 3)
    img = np.asarray(img, np.float32).reshape(-1, 1, 2)
    # 꼭짓점이 한 줄에 몰리면 (판이 거의 다 가려짐) 자세가 안 풀려요
    span = img.reshape(-1, 2).max(0) - img.reshape(-1, 2).min(0)
    if min(span) < 20:
        return None, "꼭짓점이 한 줄에 몰림"
    return View(name, obj, img), ""


# ---------------------------------------------------------------- 보정
def calib_flags(fix_k3: bool, rational: bool) -> int:
    f = 0
    if fix_k3 and not rational:
        f |= cv2.CALIB_FIX_K3
    if rational:
        f |= cv2.CALIB_RATIONAL_MODEL
    return f


def calibrate(views: list[View], size: tuple[int, int], flags: int
              ) -> tuple[float, np.ndarray, np.ndarray, np.ndarray]:
    """→ (RMS px, K [3, 3], dist [M], 표준편차 [fx fy cx cy k1 …])."""
    crit = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 100, 1e-9)
    rms, K, dist, rvecs, tvecs, std_in, _std_ex, per_view = cv2.calibrateCameraExtended(
        [v.obj for v in views], [v.img for v in views], size, None, None, flags=flags, criteria=crit)
    for v, e in zip(views, np.asarray(per_view).ravel()):
        v.err_px = float(e)
    return float(rms), K, np.asarray(dist, np.float64).ravel(), np.asarray(std_in, np.float64).ravel()


def coverage(views: Sequence[View], size: tuple[int, int], grid: tuple[int, int] = (4, 3)) -> tuple[float, np.ndarray]:
    """화면을 grid 칸으로 나눠 꼭짓점이 한 번이라도 들어간 칸 비율 · 칸별 개수 [rows, cols]."""
    gx, gy = grid
    cnt = np.zeros((gy, gx), np.int64)
    for v in views:
        p = v.img.reshape(-1, 2)
        cx = np.clip((p[:, 0] / size[0] * gx).astype(int), 0, gx - 1)
        cy = np.clip((p[:, 1] / size[1] * gy).astype(int), 0, gy - 1)
        np.add.at(cnt, (cy, cx), 1)
    return float((cnt > 0).mean()), cnt


def fov_deg(K: np.ndarray, size: tuple[int, int]) -> tuple[float, float]:
    """가로 · 세로 화각 (핀홀 · 왜곡 무시 · rig-plan.py와 비교용)."""
    w, h = size
    return (float(np.degrees(2 * np.arctan(w / 2 / K[0, 0]))), float(np.degrees(2 * np.arctan(h / 2 / K[1, 1]))))


def write_result(path: str | Path, K: np.ndarray, dist: np.ndarray, size: tuple[int, int], rms: float,
                 lens_note: str, extra: dict) -> Path:
    d = {"camera_matrix": [[float(v) for v in row] for row in K], "dist_coeffs": [float(v) for v in dist],
         "image_size": [int(size[0]), int(size[1])], "rms_px": round(rms, 4), "lens_note": lens_note}
    d.update(extra)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return p


def preview(image: np.ndarray, K: np.ndarray, dist: np.ndarray, path: str) -> None:
    """왼쪽 원본 · 오른쪽 왜곡을 편 그림 (곧은 선이 곧게 보이면 OK)."""
    h, w = image.shape[:2]
    newK, _roi = cv2.getOptimalNewCameraMatrix(K, dist, (w, h), 0.0)
    und = cv2.undistort(image, K, dist, None, newK)
    both = np.concatenate([image, und], axis=1)
    s = min(1.0, 2400.0 / both.shape[1])
    if s < 1.0:
        both = cv2.resize(both, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(Path(path).suffix or ".jpg", both)
    if ok:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        buf.tofile(path)


# ---------------------------------------------------------------- CLI
def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vision.calibrate",
                                 description="렌즈 보정 (ChArUco 보정판 → camera_matrix · dist_coeffs JSON)")
    ap.add_argument("--images", nargs="+", default=[], help="사진 폴더 또는 파일 (여러 개 가능)")
    ap.add_argument("--video", help="보정판을 천천히 움직이며 찍은 영상")
    ap.add_argument("--every", type=float, default=0.5, help="영상에서 몇 초마다 한 장 (기본 0.5)")
    ap.add_argument("--board", choices=sorted(aruco.BOARD_PRESETS), default="a3", help="인쇄한 보정판 (기본 a3)")
    ap.add_argument("--square-mm", type=float, help="칸 한 변 실측 mm (없으면 인쇄 규격값)")
    ap.add_argument("--marker-mm", type=float, help="마커 한 변 실측 mm (없으면 칸과 같은 비율)")
    ap.add_argument("--out", required=True, help="결과 JSON (예: calib/intrinsics.json)")
    ap.add_argument("--lens-note", default="", help="렌즈 · 조리개 · 초점 메모 (바닥 보정 파일에도 따라감)")
    ap.add_argument("--min-corners", type=int, default=10, help="한 장에 필요한 최소 꼭짓점 수 (기본 10)")
    ap.add_argument("--min-views", type=int, default=8, help="보정에 필요한 최소 장 수 (기본 8 · 권장 20~30)")
    ap.add_argument("--reject-px", type=float, default=0.0,
                    help="이 값보다 재투영 오차가 큰 장을 빼고 다시 (0 = 자동: 중앙값 × 3, 최소 1 px)")
    ap.add_argument("--fix-k3", action="store_true", help="k3를 0으로 고정 (사진이 적을 때 · 기본은 k1 k2 p1 p2 k3)")
    ap.add_argument("--rational", action="store_true", help="8계수 모델 (광각 · 보통은 필요 없음)")
    ap.add_argument("--preview", help="원본 | 왜곡을 편 그림 저장 (확인용)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if not a.images and not a.video:
        ap.error("--images 또는 --video가 필요해요")

    spec = aruco.BOARD_PRESETS[a.board].scaled(a.square_mm, a.marker_mm)
    board = aruco.make_board(spec)
    det = aruco.make_charuco_detector(spec)
    print(f"보정판 {spec.name} · {spec.squares[0]}×{spec.squares[1]}칸 · 칸 {spec.square_mm:g} mm · 마커 "
          f"{spec.marker_mm:g} mm · {spec.dictionary}" + ("" if a.square_mm else " (⚠ 인쇄 규격값 · 실측값 권장)"))

    sources: list[Iterator[tuple[str, np.ndarray]]] = []
    if a.images:
        sources.append(iter_images(a.images))
    if a.video:
        sources.append(iter_video(a.video, a.every))
    views: list[View] = []
    sizes: Counter[tuple[int, int]] = Counter()
    view_size: dict[str, tuple[int, int]] = {}
    first_img: dict[str, np.ndarray] = {}
    skipped: list[str] = []
    for it in sources:
        for name, img in it:
            size = (img.shape[1], img.shape[0])
            v, why = detect_view(name, img, board, det, a.min_corners)
            if v is None:
                skipped.append(f"{name}: {why}")
                continue
            views.append(v)
            sizes[size] += 1
            view_size[name] = size
            if a.preview and size not in first_img:
                first_img[size] = img
    if not sizes:
        print(f"✗ 보정판을 찾은 장이 없어요 (건너뜀 {len(skipped)}장) · --board · 인쇄 크기 · 초점 · 밝기를 확인하세요")
        for s in skipped[:10]:
            print(f"  {s}")
        return 2
    size, _n = sizes.most_common(1)[0]
    if len(sizes) > 1:
        other = [v.name for v in views if view_size[v.name] != size]
        print(f"⚠ 크기가 다른 장 {len(other)}개는 뺐어요 (기준 {size[0]}×{size[1]}) · 한 센서 모드로만 찍으세요")
        views = [v for v in views if view_size[v.name] == size]
    if len(views) < a.min_views:
        print(f"✗ 쓸 수 있는 장이 {len(views)}개뿐이에요 (필요 {a.min_views}개 · 권장 20~30)")
        return 2

    flags = calib_flags(a.fix_k3, a.rational)
    t0 = time.perf_counter()
    rms, K, dist, std = calibrate(views, size, flags)
    errs = np.array([v.err_px for v in views])
    thr = a.reject_px if a.reject_px > 0 else max(1.0, 3.0 * float(np.median(errs)))
    bad = [v for v in views if v.err_px > thr]
    if bad and len(views) - len(bad) >= a.min_views:
        print(f"오차가 큰 장 {len(bad)}개 빼고 다시 (기준 {thr:.2f} px): " + ", ".join(v.name for v in bad[:8])
              + (" …" if len(bad) > 8 else ""))
        views = [v for v in views if v.err_px <= thr]
        rms, K, dist, std = calibrate(views, size, flags)
    dt = time.perf_counter() - t0
    cov, cnt = coverage(views, size)
    hfov, vfov = fov_deg(K, size)
    focal_mm = float(K[0, 0]) * SENSOR_W_MM / size[0]
    n_pts = int(sum(len(v.obj) for v in views))

    print(f"사용 {len(views)}장 (건너뜀 {len(skipped)}장) · 꼭짓점 {n_pts}개 · 크기 {size[0]}×{size[1]} · {dt:.1f} s")
    print(f"재투영 RMS {rms:.3f} px · 장별 최대 {max(v.err_px for v in views):.3f} px")
    print(f"fx {K[0, 0]:.1f} ± {std[0]:.1f} · fy {K[1, 1]:.1f} ± {std[1]:.1f} · cx {K[0, 2]:.1f} ± {std[2]:.1f} · "
          f"cy {K[1, 2]:.1f} ± {std[3]:.1f} px")
    print("왜곡 " + " ".join(f"{n} {v:+.4f}" for n, v in zip(("k1", "k2", "p1", "p2", "k3", "k4", "k5", "k6"), dist)))
    print(f"화각 {hfov:.1f}° × {vfov:.1f}° · 초점 거리 환산 {focal_mm:.2f} mm (IMX477 전체 화각 모드일 때만 · "
          f"6 mm 렌즈 계산값 55.3° × 42.9° · rig-plan.py)")
    print(f"화면 덮은 비율 {cov * 100:.0f}% (4×3칸) · 칸별 꼭짓점 수:")
    for row in cnt:
        print("  " + " ".join(f"{int(c):5d}" for c in row))
    warn: list[str] = []
    if cov < 1.0:
        warn.append("꼭짓점이 없는 화면 칸이 있어요 → 그 귀퉁이 · 가장자리에 판을 두고 더 찍기 (왜곡은 가장자리에서 커요)")
    if rms > 0.5:
        warn.append(f"RMS {rms:.2f} px가 커요 (확인 필요 · 눈높이 0.5 px) → 흔들림 · 초점 · 판이 휘었는지 확인")
    if std[0] > 0.01 * K[0, 0]:
        warn.append("fx 불확실성이 1% 넘어요 → 판을 더 기울여서 (30~45°) 찍기")
    for w in warn:
        print(f"⚠ {w}")

    extra = {
        "note": "pi/vision/calibrate.py 렌즈 보정 (parts/integration/vision.md 3장) · 링이 움직이면 다시",
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "opencv": cv2.__version__,
        "board": spec.to_dict(), "views": len(views), "points": n_pts,
        "per_view_rms_px": {v.name: round(v.err_px, 4) for v in views},
        "std_fx_fy_cx_cy": [round(float(v), 3) for v in std[:4]],
        "fov_deg": [round(hfov, 2), round(vfov, 2)], "focal_mm_est": round(focal_mm, 3),
        "coverage": round(cov, 3), "flags": {"fix_k3": bool(a.fix_k3), "rational": bool(a.rational)},
        "warnings": warn,
    }
    out = write_result(a.out, K, dist, size, rms, a.lens_note, extra)
    print(f"저장: {out} → config.json camera.intrinsics")
    if a.preview and size in first_img:
        preview(first_img[size], K, dist, a.preview)
        print(f"확인 그림: {a.preview}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
