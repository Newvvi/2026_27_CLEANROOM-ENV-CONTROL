"""비전 V0 자체 시험 — 카메라 · 모델 · 사람 없이 합성 영상으로 끝까지 (보정 → 바닥 → 감지 → 추적 → 평가).

🎯 목적: 코드를 고친 뒤 비전 파이프라인이 그대로 동작하는지 한 번에 확인 · 👤 integration · 박지원 · 📅 2026-12-19
실제 카메라 · 렌즈 · 사람 · 파이 성능은 확인하지 않아요 (합성 장면 + 가짜 감지기 · 숫자는 "코드가 맞는지"만 보여 줌).

    cd pi
    python -m vision.selftest                       # 임시 폴더에 만들고 평가 → 끝 코드 0 = V0 기준 통과
    python -m vision.selftest --out local/selftest  # 결과 남기기 (local/은 저장소에 안 올라가요)
    python -m vision.selftest --fixed               # 마커를 지운 장면 (고정 스탠드 · 저장한 바닥 보정)

만드는 것: ChArUco 보정 사진 28장(참 렌즈 = IMX477 + 6mm · 가정 왜곡) → calibrate → k=3 매트 위에서 사람 한 명이
P01~P12에 차례로 3초씩 서는 10 fps 장면 + 가짜 감지 상자(2% 놓침 · 엉뚱한 상자 섞음) → pipeline(--dry-run) → evaluate.
필요: opencv-python-headless 4.8 이상 · numpy · Pillow (requirements-vision.txt) · 메모리 약 1 GB · 이 PC에서 약 35초.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import io
import json
import math
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

from . import aruco, markers
from .config import default_config
from .floor import corner_layout, zones_from_config
from .sheet import find_fonts, render_page

W, H = 2028, 1520
F = 6.0 / (6.287 / W)  # 6mm 렌즈 · IMX477 2028 폭 → 약 1935 px
K = np.array([[F, 0, W / 2 + 3.0], [0, F, H / 2 - 4.0], [0, 0, 1]], np.float64)
DIST = np.array([-0.11, 0.08, 0.0004, -0.0003, -0.03])  # 가정 값 (실제 렌즈는 V0에서 잼)


def pixel_rays() -> np.ndarray:
    """화소마다 카메라 좌표 광선 [H, W, 3] (왜곡 포함)."""
    u, v = np.meshgrid(np.arange(W, dtype=np.float64), np.arange(H, dtype=np.float64))
    pts = np.stack([u.ravel(), v.ravel()], 1).reshape(-1, 1, 2)
    n = cv2.undistortPoints(pts, K, DIST, R=None, P=None,
                            criteria=(cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 40, 1e-10)).reshape(H, W, 2)
    return np.dstack([n, np.ones((H, W))]).astype(np.float64)


def make_calib_shots(out: Path, rays: np.ndarray, n: int = 28, seed: int = 1) -> None:
    out.mkdir(parents=True, exist_ok=True)
    spec = aruco.BOARD_PRESETS["a3"]
    ppm = 6.0
    tex = aruco.board_image(spec, ppm)
    margin = int(15 * ppm)
    tex = cv2.copyMakeBorder(tex, margin, margin, margin, margin, cv2.BORDER_CONSTANT, value=255)
    tex = cv2.GaussianBlur(tex, (0, 0), 1.2)
    bw, bh = spec.board_mm[0] / 1000, spec.board_mm[1] / 1000
    rng = np.random.default_rng(seed)
    for i in range(n):
        gx, gy = i % 4, (i // 4) % 3  # 화면을 칸으로 돌며 가장자리까지 덮기
        tu = (0.12 + 0.76 * (gx + rng.uniform(0.1, 0.9)) / 4) * W
        tv = (0.12 + 0.76 * (gy + rng.uniform(0.1, 0.9)) / 3) * H
        z = rng.uniform(0.75, 1.4)
        ray = np.linalg.solve(K, [tu, tv, 1.0])
        ray = ray / ray[2]
        rot, _ = cv2.Rodrigues(np.array([rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(-0.4, 0.4)]))
        t = z * ray - rot @ np.array([bw / 2, bh / 2, 0.0])
        nrm = rot[:, 2]
        s = (nrm @ t) / (rays @ nrm)
        xb = (rays * s[..., None] - t) @ rot
        mx = (xb[..., 0] * 1000 * ppm + margin).astype(np.float32)
        my = (xb[..., 1] * 1000 * ppm + margin).astype(np.float32)
        mx[s <= 0] = -1
        my[s <= 0] = -1
        img = cv2.remap(tex, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=110)
        img = cv2.GaussianBlur(img, (0, 0), 0.7)
        img = np.clip(img.astype(np.float32) * rng.uniform(0.7, 1.0) + rng.normal(0, 3, img.shape), 0, 255)
        cv2.imwrite(str(out / f"shot_{i:02d}.jpg"), cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_GRAY2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 92])


def make_scene(out: Path, rays: np.ndarray, gt_csv: Path, *, hide_markers: bool, seed: int = 7,
               height: float = 2.3, stand: float = 2.0, tilt_deg: float = 29.1, fps: float = 10.0,
               dwell: float = 3.0, walk: float = 1.0, noise_px: float = 2.0) -> None:
    """k=3 매트 + 사람 한 명 → frames/ · boxes.json(가짜 감지) · segments.csv."""
    rng = np.random.default_rng(seed)
    (out / "frames").mkdir(parents=True, exist_ok=True)
    cfg = default_config()
    cfg.mat.k = 3.0
    lay = corner_layout(3.0, cfg.mat.plan_cm, cfg.mat.marker_ids, cfg.mat.marker_size_m, cfg.mat.marker_inset_m)
    mw, md = lay.size_m
    ppm = 2.0
    fonts = find_fonts()
    tex = cv2.cvtColor(render_page(markers.mat_full_page(lay, zones_from_config(cfg.zones), cfg.doors_cm, fonts),
                                   ppm, fonts), cv2.COLOR_RGB2BGR)
    if hide_markers:
        for m in lay.markers:
            c = np.array(m.center_m) * 1000 * ppm
            h = (m.size_m / 2 + 0.03) * 1000 * ppm
            cv2.rectangle(tex, tuple(int(v) for v in c - h), tuple(int(v) for v in c + h), (255, 255, 255), -1)
    tex = cv2.GaussianBlur(tex, (0, 0), 0.8)

    # 카메라 자세 (매트 좌표: x 오른쪽 · y 앞(카메라 쪽) · z 아래) · rig-plan 6mm k3 h2.3 → 2.0 m · 29.1°
    tilt = math.radians(tilt_deg)
    fwd = np.array([0.0, -math.cos(tilt), math.sin(tilt)])
    xax = np.array([1.0, 0.0, 0.0])
    rot = np.stack([xax, np.cross(fwd, xax), fwd])
    cam = np.array([mw / 2, md + stand, -height])
    tvec = -rot @ cam
    rvec, _ = cv2.Rodrigues(rot)

    d = rays @ rot
    with np.errstate(divide="ignore", invalid="ignore"):
        s = -cam[2] / d[..., 2]
    ground = d[..., 2] > 1e-6
    p = cam[None, None, :2] + s[..., None] * d[..., :2]
    mx = (p[..., 0] * 1000 * ppm).astype(np.float32)
    my = (p[..., 1] * 1000 * ppm).astype(np.float32)
    mx[~ground] = -1e6
    my[~ground] = -1e6
    mat_img = cv2.remap(tex, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    inside = ground & (p[..., 0] >= 0) & (p[..., 0] <= mw) & (p[..., 1] >= 0) & (p[..., 1] <= md)
    tile = (np.floor(p[..., 0] / 0.3) + np.floor(p[..., 1] / 0.3)) % 2
    floor_col = np.where(tile[..., None] > 0, np.array([120, 135, 150]), np.array([110, 125, 140])).astype(np.float32)
    bg = np.where(ground[..., None], floor_col, np.array([200, 205, 210], np.float32))
    bg = np.where(inside[..., None], mat_img.astype(np.float32), bg)
    bg = np.clip(bg + rng.normal(0, 2.5, bg.shape), 0, 255).astype(np.uint8)
    del d, s, p, mx, my, mat_img, inside, tile, floor_col

    def proj(pts):
        q, _ = cv2.projectPoints(np.asarray(pts, np.float64).reshape(-1, 1, 3), rvec, tvec, K, DIST)
        return q.reshape(-1, 2)

    with open(gt_csv, newline="", encoding="utf-8") as f:
        pts = [(g["point_id"], float(g["gt_x_m"]), float(g["gt_y_m"])) for g in csv.DictReader(f)]
    timeline: list = []
    segs = []
    clock = [0.0]

    def add(dur, fn):
        n = int(round(dur * fps))
        timeline.extend(fn(i / n) for i in range(n))
        clock[0] += n / fps

    start = (mw / 2, md + 0.8)
    add(2.0, lambda u: None)
    segs.append(("empty", 0.0, clock[0]))
    prev = start
    for pid, x, y in pts:
        p0 = prev
        add(walk, lambda u, p0=p0, x=x, y=y: (p0[0] + (x - p0[0]) * u, p0[1] + (y - p0[1]) * u))
        t0 = clock[0]
        add(dwell, lambda u, x=x, y=y: (x + rng.normal(0, 0.01), y + rng.normal(0, 0.01)))  # 몸 흔들림 1 cm
        segs.append((pid, t0, clock[0]))
        prev = (x, y)
    p0 = prev
    add(walk, lambda u: (p0[0] + (start[0] - p0[0]) * u, p0[1] + (start[1] - p0[1]) * u))
    t0 = clock[0]
    add(2.0, lambda u: None)
    segs.append(("empty", t0, clock[0]))

    boxes = {}
    for i, pos in enumerate(timeline):
        img = bg.copy()
        bl = []
        if pos is not None:
            x, y = pos
            ring = [(x + 0.22 * math.cos(q), y + 0.12 * math.sin(q), -z)
                    for q in np.linspace(0, 2 * math.pi, 16) for z in (0.0, 0.9, 1.45)]
            head = [(x + 0.1 * math.cos(q), y + 0.1 * math.sin(q), -1.7) for q in np.linspace(0, 2 * math.pi, 8)]
            pr = proj(ring + head)
            cv2.fillConvexPoly(img, cv2.convexHull(pr.astype(np.float32)).astype(np.int32), (60, 50, 45))
            foot = proj([(x, y, 0.0)])[0]
            x1, y1, x2 = pr[:, 0].min(), pr[:, 1].min(), pr[:, 0].max()
            cx = (x1 + x2) / 2 + rng.normal(0, noise_px)
            hw = (x2 - x1) / 2
            if rng.random() > 0.02:  # 2% 놓침
                bl.append([cx - hw, y1, cx + hw, foot[1] + rng.normal(0, noise_px), 0.8])
        if rng.random() < 0.01:  # 1% 엉뚱한 상자 (벽 위쪽)
            bl.append([100.0, 50.0, 200.0, 300.0, 0.4])
        if rng.random() < 0.005:  # 0.5% 매트 위 잘못 감지
            q = proj([(rng.uniform(0.1, mw - 0.1), rng.uniform(0.1, md - 0.1), 0.0)])[0]
            bl.append([q[0] - 60, q[1] - 300, q[0] + 60, q[1], 0.3])
        boxes[str(i)] = bl
        cv2.imwrite(str(out / "frames" / f"frame_{i:05d}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    (out / "boxes.json").write_text(json.dumps(boxes), encoding="utf-8")
    with open(out / "segments.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["point_id", "t_start_s", "t_end_s"])
        for pid, a, b in segs:
            w.writerow([pid, f"{a:.2f}", f"{b:.2f}"])


def run_pipeline(args: list[str], boxes: dict) -> int:
    """pipeline.main을 가짜 감지기로 (모델 파일 없이)."""
    from . import pipeline
    from .detector import Detection

    class FakeDetector:
        def __init__(self):
            self.i = 0

        def detect(self, img):
            out = [Detection(*b) for b in boxes.get(str(self.i), [])]
            self.i += 1
            return out

    orig = pipeline.load_detector
    pipeline.load_detector = lambda *a, **k: FakeDetector()
    try:
        return int(pipeline.main(args) or 0)
    finally:
        pipeline.load_detector = orig


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vision.selftest", description=__doc__.split("\n")[0])
    ap.add_argument("--out", help="결과 폴더 (기본: 임시 폴더 · 끝나면 지움)")
    ap.add_argument("--fixed", action="store_true", help="마커 없는 장면 · 마커 장면에서 저장한 바닥 보정을 씀")
    ap.add_argument("--keep", action="store_true", help="임시 폴더를 지우지 않기")
    a = ap.parse_args(argv)

    from . import calibrate, evaluate

    tmp = None
    if a.out:
        root = Path(a.out).resolve()
        root.mkdir(parents=True, exist_ok=True)
    else:
        tmp = tempfile.TemporaryDirectory(prefix="vision-selftest-")
        root = Path(tmp.name)
    try:
        print(f"[selftest] 폴더 {root}")
        quiet = io.StringIO()
        with contextlib.redirect_stdout(quiet):
            markers.main(["--out", str(root / "print"), "--k", "3", "--what", "mat"])
        gt = root / "print" / "gt_points_k3.csv"
        print("[selftest] 1/5 광선 계산 · 보정 사진 28장")
        rays = pixel_rays()
        make_calib_shots(root / "calib", rays)
        print("[selftest] 2/5 렌즈 보정 (calibrate)")
        intr = root / "intrinsics.json"
        rc = calibrate.main(["--images", str(root / "calib"), "--out", str(intr)])
        if rc:
            print("[selftest] ❌ 보정 실패")
            return 1

        cfg = json.loads((Path(__file__).parent / "config.example.json").read_text(encoding="utf-8"))
        cfg["camera"].update({"size": [W, H], "sensor_size": [W, H], "fps": 10.0, "intrinsics": str(intr)})
        cfg["mat"].update({"k": 3.0, "floor_mode": "auto", "floor_file": str(root / "floor.json")})
        cfg["detector"].update({"model": "selftest-fake.onnx", "sha256": ""})
        cfg_path = root / "config.json"
        cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")

        scenes = [("markers", False)] + ([("fixed", True)] if a.fixed else [])
        rc_all = 0
        for name, hide in scenes:
            sd = root / name
            print(f"[selftest] 3/5 장면 만들기 ({name})")
            make_scene(sd, rays, gt, hide_markers=hide)
            print(f"[selftest] 4/5 pipeline ({name} · 가짜 감지기 · --dry-run)")
            boxes = json.loads((sd / "boxes.json").read_text(encoding="utf-8"))
            pargs = ["--config", str(cfg_path), "--source", str(sd / "frames"), "--fps", "10", "--dry-run", "--quiet",
                     "--log-csv", str(sd / "track.csv"), "--stats-out", str(sd / "stats.json")]
            if hide:
                pargs += ["--floor", "fixed"]
            else:
                pargs += ["--save-floor", str(root / "floor.json")]
            with contextlib.redirect_stdout(io.StringIO()):  # --dry-run 줄은 숨김
                rc = run_pipeline(pargs, boxes)
            if rc:
                print(f"[selftest] ❌ pipeline 끝 코드 {rc}")
                return 1
            print(f"[selftest] 5/5 평가 ({name})")
            rc = evaluate.main(["--log", str(sd / "track.csv"), "--gt", str(gt), "--segments", str(sd / "segments.csv"),
                                "--stats", str(sd / "stats.json"), "--json-out", str(sd / "eval.json")])
            rc_all = rc_all or rc
        print("[selftest] " + ("✅ V0 기준 통과 (합성 · 설치 시간 제외)" if rc_all == 0 else "❌ 기준 미달 · 위 표를 보세요"))
        return rc_all
    finally:
        if tmp is not None:
            if a.keep:
                print(f"[selftest] 남겨 둠: {root}")
                tmp._finalizer.detach()  # noqa: SLF001
            else:
                tmp.cleanup()


if __name__ == "__main__":
    sys.exit(main())
