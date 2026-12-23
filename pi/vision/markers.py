"""인쇄 파일 만들기 — ChArUco 보정판 (A4 · A3) · 바닥 마커 (A4 한 장에 하나) · 바닥 매트 (실제 크기 + A3 도면).

결과는 --out 폴더에 (PDF · 미리 보기 PNG · 위치 오차 시험용 기준점 CSV · 인쇄 안내) → 구글 드라이브에 올려요.
저장소에는 PDF · PNG를 올리지 않아요 (AGENTS.md 7장).

실행 예 (pi/ 폴더에서)
  python -m vision.markers --out ../../vision-print                 # 전부 (k = 3 · 5 · 8)
  python -m vision.markers --out out --what boards                  # 보정판만
  python -m vision.markers --out out --what mat --k 5 --config vision/config.json

인쇄 규칙: 100% (실제 크기 · "페이지에 맞춤" 끄기) → 10 cm 막대를 자로 재서 확인.
담당: 박지원 (integration) · 2026-12-16 · 하드웨어 없이 작성 (인쇄 · 실측은 토요일 이후)
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import math
import sys
import time
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

from . import aruco
from .config import VisionConfig, load_config
from .floor import CORNER_NAMES, CORNER_NAMES_EN, MatLayout, Zone, classify, corner_layout, mat_to_plan, zones_from_config
from .sheet import BLACK, GRAY, WHITE, Color, Fonts, Page, find_fonts, hex_color, save_png, write_pdf

ZONE_FILL: dict[str, Color] = {"B": hex_color("#dcebf7"), "D": hex_color("#f3e8d6")}
ZONE_LINE: dict[str, Color] = {"B": hex_color("#185FA5"), "D": hex_color("#534AB7")}
ZONE_TITLE: dict[str, tuple[str, str]] = {"B": ("B 청정 구역", "B clean zone"), "D": ("D 에어샤워실", "D air shower")}
DOOR: Color = hex_color("#e8891c")
WALL: Color = hex_color("#333333")
GRID: Color = hex_color("#d9d9d9")
QUIET_MM = 25.0  # 마커 둘레 흰 여백 (매트 도면)


class Txt:
    """한글 글꼴이 없으면 영어 문구로."""

    def __init__(self, fonts: Fonts) -> None:
        self.ko = fonts.korean

    def __call__(self, ko: str, en: str) -> str:
        return ko if self.ko else en


def _scale_bar(p: Page, x: float, y: float, length: float, T: Txt, vertical: bool = False, label: bool = True) -> None:
    """length mm 막대 · 1 cm마다 눈금 (인쇄 배율 확인)."""
    n = int(round(length / 10))
    if vertical:
        p.rect(x, y, 2.0, length, fill=None, stroke=BLACK, width=0.25)
        for i in range(n):
            if i % 2 == 0:
                p.rect(x, y + i * 10, 2.0, 10, fill=BLACK)
        for i in range(n + 1):
            p.line(x + 2.0, y + i * 10, x + 4.0, y + i * 10, BLACK, 0.25)
        if label:
            p.text(x - 1, y + length + 2, T(f"{length / 10:g} cm", f"{length / 10:g} cm"), 2.5, anchor="la")
        return
    p.rect(x, y, length, 2.0, fill=None, stroke=BLACK, width=0.25)
    for i in range(n):
        if i % 2 == 0:
            p.rect(x + i * 10, y, 10, 2.0, fill=BLACK)
    for i in range(n + 1):
        p.line(x + i * 10, y + 2.0, x + i * 10, y + 4.0, BLACK, 0.25)
    if label:
        p.text(x + length + 3, y + 2.0, T(f"{length / 10:g} cm — 자로 재서 확인 (100% 인쇄)",
                                          f"{length / 10:g} cm — check with a ruler (print at 100%)"), 3.0, anchor="lm")


# ---------------------------------------------------------------- ChArUco 보정판
def charuco_page(spec: aruco.BoardSpec, fonts: Fonts, px_per_mm: float = 12.0) -> Page:
    T = Txt(fonts)
    pw, ph = spec.page_mm
    p = Page(pw, ph)
    bw, bh = spec.board_mm
    top = 26.0
    x0 = (pw - bw) / 2
    p.text(pw / 2, 8, T(f"ChArUco 보정판 {spec.name.upper()} · {spec.squares[0]}×{spec.squares[1]}칸 · "
                        f"칸 {spec.square_mm:g} mm",
                        f"ChArUco board {spec.name.upper()} · {spec.squares[0]}x{spec.squares[1]} · "
                        f"square {spec.square_mm:g} mm"), 5.5, anchor="mt", bold=True)
    p.text(pw / 2, 17, f"{spec.dictionary} · marker {spec.marker_mm:g} mm · IDs 0–{spec.n_markers - 1} · "
                       f"{spec.n_corners} corners · OpenCV ≥ 4.8 (= legacy)", 3.0, anchor="mt")
    img = aruco.board_image(spec, px_per_mm)
    p.image(x0, top, bw, bh, img)
    y = top + bh + 5
    _scale_bar(p, x0, y, 100.0, T)
    _scale_bar(p, max(4.0, x0 - 11.0), top, 100.0, T, vertical=True)
    lines = [
        T("① 100%(실제 크기)로 인쇄 → 가로 · 세로 10 cm 막대가 둘 다 10 cm인지 확인 (비율이 같으면 렌즈 값에는 영향 없음)",
          "1) Print at 100% → both 10 cm bars must measure 10 cm (uniform scale does not affect intrinsics)"),
        T("② 우드락 같은 단단한 판에 울지 않게 붙이기 · 반사 없는 곳에서 20~30장 (가장자리 · 기울기 다양하게)",
          "2) Glue flat on a rigid board · take 20-30 photos (corners of the frame, various tilts)"),
        T(f"③ 칸 한 변을 자로 재서 → python -m vision.calibrate --board {spec.name} --square-mm (실측값)",
          f"3) Measure one square → python -m vision.calibrate --board {spec.name} --square-mm <measured>"),
    ]
    for i, s in enumerate(lines):
        p.text(x0, y + 9 + i * 4.8, s, 2.6)
    return p


# ---------------------------------------------------------------- 바닥 마커 (A4)
def floor_marker_page(layout: MatLayout, index: int, fonts: Fonts) -> Page:
    """네 귀퉁이 마커 중 index번째 (0 뒤-왼 · 1 뒤-오 · 2 앞-오 · 3 앞-왼) A4 한 장."""
    T = Txt(fonts)
    m = layout.markers[index]
    size = m.size_m * 1000.0
    inset = min(m.center_m[0], m.center_m[1]) * 1000.0 - size / 2  # 귀퉁이 마커는 x · y 여백이 같음
    p = Page(210.0, 297.0)
    mx, my = 105.0 - size / 2, 70.0
    name = CORNER_NAMES[index] if fonts.korean else CORNER_NAMES_EN[index]
    side = "B" if index in (0, 3) else "D"
    p.text(105, 10, T(f"바닥 마커 ID {m.id} · {name} ({side} 쪽)", f"Floor marker ID {m.id} · {name} ({side} side)"),
           7.0, anchor="mt", bold=True)
    p.text(105, 21, f"{layout.dictionary} · {size:g} mm · vision V0 mat corner", 3.4, anchor="mt")
    # 매트 뒤쪽 화살표 (마커 위쪽 = 매트 뒤 = 카메라 반대쪽)
    p.arrow(105, 47, 105, 31, BLACK, 0.8, 4.0)
    p.text(110, 39, T("매트 뒤쪽 (카메라 반대쪽)", "mat back (away from camera)"), 3.4, anchor="lm")
    p.cells(mx, my, size, aruco.marker_cells(layout.dictionary, m.id))
    # 귀퉁이 맞춤 점선 (마커 바깥 변에서 inset mm 바깥 = 매트 귀퉁이 선)
    left = index in (0, 3)
    back = index in (0, 1)
    gx = mx - inset if left else mx + size + inset
    gy = my - inset if back else my + size + inset
    x_far = mx + size + 8 if left else mx - 8
    y_far = my + size + 8 if back else my - 8
    p.line(gx, gy, x_far, gy, GRAY, 0.5, dash=(3, 2))
    p.line(gx, gy, gx, y_far, GRAY, 0.5, dash=(3, 2))
    p.text(gx + (2 if left else -2), gy + (2 if back else -2),
           T(f"매트 귀퉁이 ({inset:g} mm 바깥)", f"mat corner ({inset:g} mm out)"), 2.6,
           anchor=("l" if left else "r") + ("a" if back else "d"), color=GRAY)
    y = 252.0
    cx, cy = m.center_m
    p.text(20, y, T(f"놓는 법: 점선을 매트(또는 바닥에 표시한 사각형)의 {name} 귀퉁이 선에 맞춤 → 마커 바깥 변이 {inset:g} mm 안쪽",
                    f"Placement: align the dashed lines with the mat's {name} corner → marker edges {inset:g} mm inside"),
           2.8)
    p.text(20, y + 5.5, T(f"마커 중심 = 귀퉁이에서 ({inset + size / 2:g} mm, {inset + size / 2:g} mm) · "
                          f"k = {layout.k:g} 매트에서는 ({cx:.3f}, {cy:.3f}) m",
                          f"marker centre = ({inset + size / 2:g}, {inset + size / 2:g}) mm from the corner · "
                          f"({cx:.3f}, {cy:.3f}) m on the k = {layout.k:g} mat"), 2.8)
    p.text(20, y + 11, T(f"인쇄 뒤 마커 한 변을 실측 → config.json mat.marker_size_m (예: {size / 1000:.3f})",
                         f"Measure the printed side → config.json mat.marker_size_m (e.g. {size / 1000:.3f})"), 2.8)
    _scale_bar(p, 20, y + 18, 100.0, T)
    return p


# ---------------------------------------------------------------- 매트
def _q05(v: float) -> float:
    """0.05 m 단위 반올림 (0.5는 올림)."""
    return math.floor(v / 0.05 + 0.5) * 0.05


def gt_points(layout: MatLayout, zones: Sequence[Zone]) -> list[tuple[str, float, float, str]]:
    """위치 오차 시험용 기준점 4 × 3 (매트 m · 0.05 m 단위 · 마커 여백과 겹치지 않게) → [(ID, x, y, 구역)]."""
    W, D = layout.size_m
    xs = [_q05(W * f) for f in (0.2, 0.4, 0.6, 0.8)]
    ys = [_q05(D * f) for f in (0.25, 0.5, 0.75)]
    clear = 0.01 * layout.k + 0.01  # 십자 팔 + 1 cm

    def free(x: float, y: float) -> bool:
        for m in layout.markers:
            half = m.size_m / 2 + QUIET_MM / 1000.0
            if max(abs(x - m.center_m[0]) - half, abs(y - m.center_m[1]) - half) < clear:
                return False
        return True

    out: list[tuple[str, float, float, str]] = []
    n = 1
    for y in ys:
        for x in xs:
            for _ in range(40):
                if free(x, y):
                    break
                x = _q05(x + (0.05 if x < W / 2 else -0.05))
            pc = mat_to_plan(np.array([[x, y]]), layout.k)[0]
            out.append((f"P{n:02d}", round(x, 3), round(y, 3), classify(pc[0], pc[1], zones)))
            n += 1
    return out


def draw_mat(p: Page, layout: MatLayout, zones: Sequence[Zone], doors_cm: dict[str, list[tuple[float, float]]],
             ox: float, oy: float, s: float, T: Txt, detail: bool = True) -> None:
    """매트 그리기 · 종이 위 (ox, oy)에서 시작 · s = 종이 mm / 매트 mm (실제 크기면 1).

    글자 · 선 크기는 k에 비례 (매트 mm = 값 × k) → 어떤 k에서도 배치가 같아요.
    """
    k = layout.k
    W, D = layout.size_m[0] * 1000, layout.size_m[1] * 1000   # 매트 mm

    def X(x_mm: float) -> float:
        return ox + x_mm * s

    def Y(y_mm: float) -> float:
        return oy + y_mm * s

    def cm(v: float) -> float:  # 모형 cm → 매트 mm
        return v * k * 10.0

    def sz(v: float, lo: float) -> float:  # k=1 기준 크기(mm) → 종이 mm
        return max(lo, v * k * s)

    p.rect(X(0), Y(0), W * s, D * s, fill=WHITE)
    for z in zones:
        pts = [(X(cm(x)), Y(cm(y))) for x, y in z.polygon_cm]
        p.poly(pts, closed=True, fill=ZONE_FILL.get(z.name, (0.95, 0.95, 0.95)), stroke=None)
    step = 100.0 if detail else 500.0
    for gx in np.arange(step, W - 1e-6, step):
        major = abs(gx / 500.0 - round(gx / 500.0)) < 1e-9
        p.line(X(gx), Y(0), X(gx), Y(D), GRAY if major else GRID, sz(0.24 if major else 0.12, 0.15))
    for gy in np.arange(step, D - 1e-6, step):
        major = abs(gy / 500.0 - round(gy / 500.0)) < 1e-9
        p.line(X(0), Y(gy), X(W), Y(gy), GRAY if major else GRID, sz(0.24 if major else 0.12, 0.15))
    for z in zones:
        pts = [(X(cm(x)), Y(cm(y))) for x, y in z.polygon_cm]
        p.poly(pts, closed=True, fill=None, stroke=ZONE_LINE.get(z.name, BLACK), width=sz(1.2, 0.3))
    wall = sz(4.0, 0.4)
    p.rect(X(0), Y(0), W * s, D * s, fill=None, stroke=WALL, width=wall)
    for name, seg in doors_cm.items():
        if len(seg) < 2:
            continue
        (x1, y1), (x2, y2) = seg[0], seg[1]
        p.line(X(cm(x1)), Y(cm(y1)), X(cm(x2)), Y(cm(y2)), DOOR, wall * 1.8)
        label = T("바깥문 (D29)", "outer door") if name == "outer" else T("안쪽 문 (D28)", "inner door") \
            if name == "inner" else name
        on_right = x1 >= layout.plan_cm[0] - 1e-6
        gap = sz(4.0, 1.2)
        p.text(X(cm(x1)) + (-gap if on_right else gap), Y(cm(max(y1, y2))) + gap, label, sz(5.0, 2.2), DOOR,
               "ra" if on_right else "la", bold=True)
    gts = gt_points(layout, zones)
    rows = sorted({g[2] for g in gts})
    title_y = (rows[0] + rows[1]) / 2 * 1000 if len(rows) >= 2 else D / 3
    for z in zones:
        cx = float(np.mean([q[0] for q in z.polygon_cm]))
        title = ZONE_TITLE.get(z.name, (z.name, z.name))
        p.text(X(cm(cx)), Y(title_y), T(*title), sz(14.0, 3.0), ZONE_LINE.get(z.name, BLACK), "mm", bold=True)
    def quiet(x_mm: float, y_mm: float, margin: float) -> bool:  # 마커 흰 여백 근처인지
        for mk in layout.markers:
            half = mk.size_m * 500 + QUIET_MM + margin
            if abs(x_mm - mk.center_m[0] * 1000) < half and abs(y_mm - mk.center_m[1] * 1000) < half:
                return True
        return False

    if detail:
        for gx in np.arange(500.0, W - 1e-6, 500.0):
            if not quiet(gx, D - 10.0 * k, 12.0 * k):
                p.text(X(gx), Y(D) - sz(5.0, 1.5), f"x {gx / 1000:g} m", sz(5.0, 2.0), GRAY, "md")
        for gy in np.arange(500.0, D - 1e-6, 500.0):
            if not quiet(10.0 * k, gy, 12.0 * k):
                p.text(X(0) + sz(6.0, 1.0), Y(gy) - sz(1.6, 0.8), f"y {gy / 1000:g} m", sz(5.0, 2.0), GRAY, "ld")
        for pid, x, y, _zone in gts:
            r = 10.0 * k * s
            px, py = X(x * 1000), Y(y * 1000)
            p.line(px - r, py, px + r, py, BLACK, sz(0.5, 0.25))
            p.line(px, py - r, px, py + r, BLACK, sz(0.5, 0.25))
            p.circle(px, py, 2.4 * k * s, fill=None, stroke=BLACK, width=sz(0.4, 0.2))
            p.text(px + 2.8 * k * s, py + 2.8 * k * s, pid, sz(5.6, 2.0), BLACK, "la")
    for i, m in enumerate(layout.markers):
        size = m.size_m * 1000
        cx, cy = m.center_m[0] * 1000, m.center_m[1] * 1000
        q0x, q0y = max(0.0, cx - size / 2 - QUIET_MM), max(0.0, cy - size / 2 - QUIET_MM)
        q1x, q1y = min(W, cx + size / 2 + QUIET_MM), min(D, cy + size / 2 + QUIET_MM)
        p.rect(X(q0x), Y(q0y), (q1x - q0x) * s, (q1y - q0y) * s, fill=WHITE)
        p.cells(X(cx - size / 2), Y(cy - size / 2), size * s, aruco.marker_cells(layout.dictionary, m.id))
        left = cx < W / 2  # 이름은 마커 옆 (매트 가운데 쪽)
        tx = cx + size / 2 + QUIET_MM + 8 if left else cx - size / 2 - QUIET_MM - 8
        name = m.corner if T.ko else (CORNER_NAMES_EN[i] if i < 4 else m.corner)
        p.text(X(tx), Y(cy), f"ID {m.id} · {name}", sz(4.4, 2.0), GRAY, "lm" if left else "rm")


def mat_full_page(layout: MatLayout, zones: Sequence[Zone], doors_cm: dict[str, list[tuple[float, float]]],
                  fonts: Fonts) -> Page:
    """실제 크기 매트 1쪽 (대형 출력 · 현수막)."""
    W, D = layout.size_m[0] * 1000, layout.size_m[1] * 1000
    p = Page(W, D)
    draw_mat(p, layout, zones, doors_cm, 0.0, 0.0, 1.0, Txt(fonts), detail=True)
    return p


def _nice_scale(raw: float) -> float:
    for v in (2, 2.5, 4, 5, 8, 10, 12.5, 15, 16, 20, 25, 30, 40, 50):
        if v >= raw - 1e-9:
            return float(v)
    return float(math.ceil(raw))


def _rig_rows(layout: MatLayout) -> list[str]:
    """rig-plan.py(같은 폴더)로 스탠드 거리 · 기울기 계산값."""
    path = Path(__file__).with_name("rig-plan.py")
    if not path.is_file():
        return []
    spec = importlib.util.spec_from_file_location("vision_rig_plan", path)
    if spec is None or spec.loader is None:
        return []
    mod = sys.modules.get(spec.name)
    if mod is None:
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod  # dataclass가 모듈을 찾을 수 있게
        spec.loader.exec_module(mod)
    W, D = layout.size_m
    rows = []
    for h in (2.3, 2.0):
        r = mod.plan(6.0, W, D, cam_h=h)
        if r is not None:
            rows.append(f"6 mm · {h:g} m → {r.stand_back_m:.2f} m · {r.tilt_deg:.1f}° · {W:.1f} × {r.floor_d_m:.1f} m")
    return rows


def mat_overview_page(layout: MatLayout, zones: Sequence[Zone], doors_cm: dict[str, list[tuple[float, float]]],
                      fonts: Fonts) -> Page:
    """A3 가로 도면 · 치수 · 마커 · 기준점 표."""
    T = Txt(fonts)
    p = Page(420.0, 297.0)
    k = layout.k
    W, D = layout.size_m[0] * 1000, layout.size_m[1] * 1000
    scale = _nice_scale(max(W / 245.0, D / 175.0))
    s = 1.0 / scale
    ox, oy = 25.0, 52.0
    p.text(14, 12, T(f"비전 V0 바닥 매트 · k = {k:g} · {W / 1000:.2f} × {D / 1000:.2f} m",
                     f"Vision V0 floor mat · k = {k:g} · {W / 1000:.2f} x {D / 1000:.2f} m"), 7.0, bold=True)
    p.text(14, 23, T(f"모형 평면 {layout.plan_cm[0]:g} × {layout.plan_cm[1]:g} cm × {k:g} · 축척 1 : {scale:g} · "
                     f"계산값 (실측 확인 필요) · {time.strftime('%Y-%m-%d')}",
                     f"model plan {layout.plan_cm[0]:g} x {layout.plan_cm[1]:g} cm x {k:g} · scale 1:{scale:g} · "
                     f"computed values · {time.strftime('%Y-%m-%d')}"), 3.4)
    p.text(14, 30, T("카메라는 매트 앞쪽(아래)에 · 화면 왼쪽 B · 오른쪽 D · 마커 위쪽은 매트 뒤(위)를 향함",
                     "camera stands at the front (bottom) · B left · D right · marker tops face the back (top)"), 3.0)
    draw_mat(p, layout, zones, doors_cm, ox, oy, s, T, detail=True)
    # 치수선
    def dim_h(x1: float, x2: float, y: float, label: str) -> None:
        p.line(x1, y, x2, y, BLACK, 0.25)
        p.line(x1, y - 2, x1, y + 2, BLACK, 0.25)
        p.line(x2, y - 2, x2, y + 2, BLACK, 0.25)
        p.text((x1 + x2) / 2, y - 1.2, label, 2.8, anchor="md")

    def dim_v(x: float, y1: float, y2: float, label: str, left: bool = True) -> None:
        p.line(x, y1, x, y2, BLACK, 0.25)
        p.line(x - 2, y1, x + 2, y1, BLACK, 0.25)
        p.line(x - 2, y2, x + 2, y2, BLACK, 0.25)
        p.text(x - 1.5 if left else x + 1.5, (y1 + y2) / 2, label, 2.8, anchor="rm" if left else "lm")

    dim_h(ox, ox + W * s, oy - 8, f"{W / 1000:.2f} m  ({layout.plan_cm[0]:g} cm × {k:g})")
    zx = sorted({x for z in zones for x, _ in z.polygon_cm})
    for a, b in zip(zx[:-1], zx[1:]):
        dim_h(ox + a * k * 10 * s, ox + b * k * 10 * s, oy + D * s + 9,
              f"{(b - a) * k / 100:.2f} m ({b - a:g} cm × {k:g})")
    dim_v(ox - 6, oy, oy + D * s, f"{D / 1000:.2f} m")
    door = doors_cm.get("outer")
    if door and len(door) >= 2:
        y1, y2 = door[0][1] * k * 10, door[1][1] * k * 10
        dim_v(ox + W * s + 8, oy + y1 * s, oy + y2 * s,
              T(f"문 y {y1 / 1000:.2f}~{y2 / 1000:.2f} m", f"door y {y1 / 1000:.2f}-{y2 / 1000:.2f} m"), left=False)
    p.text(ox, oy + D * s + 18, T("원점 (0, 0) = 뒤-왼쪽 귀퉁이 (ID 40 쪽) · x → D 쪽 · y → 앞(카메라 쪽)",
                                  "origin (0, 0) = back-left corner (ID 40) · x → D · y → front (camera)"), 3.0)
    # 오른쪽 표
    tx = 300.0
    ty = 44.0
    p.text(tx, ty, T("마커 (중심 · 매트 m)", "markers (centre, mat m)"), 3.6, bold=True)
    ty += 6
    for i, m in enumerate(layout.markers):
        name = m.corner if T.ko else (CORNER_NAMES_EN[i] if i < 4 else m.corner)
        p.text(tx, ty, f"ID {m.id}  {name}  ({m.center_m[0]:.3f}, {m.center_m[1]:.3f})  {m.size_m * 1000:g} mm", 2.9)
        ty += 4.6
    ty += 4
    p.text(tx, ty, T("위치 오차 기준점 (매트 m)", "ground-truth points (mat m)"), 3.6, bold=True)
    ty += 6
    for pid, x, y, zone in gt_points(layout, zones):
        p.text(tx, ty, f"{pid}  ({x:.2f}, {y:.2f})  {zone}", 2.9)
        ty += 4.3
    ty += 4
    rows = _rig_rows(layout)
    if rows:
        p.text(tx, ty, T("스탠드 (rig-plan.py 계산값)", "stand (rig-plan.py, computed)"), 3.6, bold=True)
        ty += 6
        p.text(tx, ty, T("렌즈 · 높이 → 매트 앞 끝까지 · 기울기 · 바닥", "lens · height → distance · tilt · floor"),
               2.6, GRAY)
        ty += 4.6
        for r in rows:
            p.text(tx, ty, r, 2.9)
            ty += 4.6
    ty += 4
    notes = [
        T(f"실제 크기 파일: mat_k{k:g}_full.pdf (100% · 대형 출력)", f"full-size file: mat_k{k:g}_full.pdf (100%)"),
        T("매트를 못 깔면: A4 마커 4장을 점선에 맞춰 바닥에", "no mat: tape the four A4 markers at the corners"),
        T(f"기준점 CSV: gt_points_k{k:g}.csv → evaluate.py", f"GT CSV: gt_points_k{k:g}.csv → evaluate.py"),
        T("10 cm 격자 · 0.5 m 진한 선", "10 cm grid · 0.5 m bold lines"),
    ]
    for n in notes:
        p.text(tx, ty, n, 2.7)
        ty += 4.4
    _scale_bar(p, 25, 282, 100.0, T, label=False)
    p.text(130, 284, T(f"← 이 막대 = 종이 위 10 cm (도면은 1 : {scale:g} → 매트 {scale * 0.1:g} m)",
                       f"← 10 cm on paper (drawing 1:{scale:g} → {scale * 0.1:g} m on the mat)"), 2.8, anchor="lm")
    return p


# ---------------------------------------------------------------- 파일 쓰기
def write_gt_csv(layout: MatLayout, zones: Sequence[Zone], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["point_id", "gt_x_m", "gt_y_m", "zone"])
        for row in gt_points(layout, zones):
            w.writerow([row[0], f"{row[1]:.3f}", f"{row[2]:.3f}", row[3]])
    return path


def _emit(pages: list[Page], stem: str, out: Path, fonts: Fonts, title: str, png_ppm: float | None,
          made: list[Path]) -> None:
    made.append(write_pdf(pages, out / f"{stem}.pdf", fonts, title))
    if png_ppm:
        for i, pg in enumerate(pages, start=1):
            suffix = f"_p{i}" if len(pages) > 1 else ""
            ppm = png_ppm if pg.width_mm <= 450 else min(png_ppm, 2400.0 / pg.width_mm)
            made.append(save_png(pg, out / f"{stem}{suffix}.png", ppm, fonts))


def generate(out: Path, cfg: VisionConfig, ks: Sequence[float], what: str, fonts: Fonts,
             png_ppm: float | None = 4.0, log: Callable[[str], Any] = print) -> list[Path]:
    """인쇄 파일 전부 만들기 → 만든 파일 목록."""
    out.mkdir(parents=True, exist_ok=True)
    zones = zones_from_config(cfg.zones)
    made: list[Path] = []
    m = cfg.mat
    if what in ("all", "boards"):
        for spec in aruco.BOARD_PRESETS.values():
            stem = _board_stem(spec)
            _emit([charuco_page(spec, fonts)], stem, out, fonts, f"ChArUco {spec.name}", png_ppm, made)
            log(f"보정판 {spec.name}: {stem}.pdf")
    if what in ("all", "floor"):
        lay = corner_layout(ks[0], m.plan_cm, m.marker_ids, m.marker_size_m, m.marker_inset_m, m.dictionary)
        stem = f"floor_markers_a4_{m.marker_size_m * 1000:g}mm_id{m.marker_ids[0]}-{m.marker_ids[-1]}"
        _emit([floor_marker_page(lay, i, fonts) for i in range(4)], stem, out, fonts, "floor markers", png_ppm, made)
        log(f"바닥 마커 A4 4장: {stem}.pdf")
    if what in ("all", "mat"):
        for k in ks:
            lay = corner_layout(k, m.plan_cm, m.marker_ids, m.marker_size_m, m.marker_inset_m, m.dictionary,
                                m.extra_markers)
            tag = f"k{k:g}"
            _emit([mat_full_page(lay, zones, cfg.doors_cm, fonts)], f"mat_{tag}_full", out, fonts,
                  f"vision mat {tag} 1:1", png_ppm, made)
            _emit([mat_overview_page(lay, zones, cfg.doors_cm, fonts)], f"mat_{tag}_overview_a3", out, fonts,
                  f"vision mat {tag} overview", png_ppm, made)
            made.append(write_gt_csv(lay, zones, out / f"gt_points_{tag}.csv"))
            log(f"매트 {tag}: {lay.size_m[0]:.2f} × {lay.size_m[1]:.2f} m · 실제 크기 + A3 도면 + 기준점 CSV")
    if what == "all":
        made.append(write_guide(out, cfg, ks))
    return made


def _board_stem(spec: aruco.BoardSpec) -> str:
    return f"charuco_{spec.name}_{spec.squares[0]}x{spec.squares[1]}_{spec.square_mm:g}mm"


def write_guide(out: Path, cfg: VisionConfig, ks: Sequence[float]) -> Path:
    m = cfg.mat
    a3, a4 = _board_stem(aruco.BOARD_PRESETS["a3"]), _board_stem(aruco.BOARD_PRESETS["a4"])
    txt = f"""비전 V0 인쇄 안내 (pi/vision/markers.py · {time.strftime('%Y-%m-%d')})

공통: 100% 실제 크기로 인쇄 ("페이지에 맞춤" · "축소" 끄기) → 종이의 10 cm 막대를 자로 재서 확인.

1. 보정판 (렌즈 보정 · 집에서 한 번)
   - {a3}.pdf (A3 권장) 또는 {a4}.pdf
   - 우드락 같은 단단한 판에 평평하게 붙이기 → 칸 한 변 실측
   - python -m vision.calibrate --images <사진 폴더> --board a3 --square-mm <실측> --out vision/local/intrinsics.json
   - 칸 크기가 조금 달라도 렌즈 값(K · 왜곡)에는 영향 없음 (가로 · 세로 비율만 같으면)

2. 바닥 마커 (A4 4장 · 예비 · 매트를 못 깔 때)
   - floor_markers_a4_{m.marker_size_m * 1000:g}mm_id{m.marker_ids[0]}-{m.marker_ids[-1]}.pdf : ID {', '.join(str(i) for i in m.marker_ids)} = 뒤-왼 · 뒤-오 · 앞-오 · 앞-왼
   - 점선을 매트(또는 테이프로 표시한 사각형) 귀퉁이에 맞춤 · 화살표는 매트 뒤쪽(카메라 반대쪽)
   - 마커 한 변을 실측 → config.json mat.marker_size_m (호모그래피는 이 크기를 믿어요)

3. 바닥 매트 (k = {', '.join(f'{k:g}' for k in ks)})
   - mat_k*_full.pdf : 실제 크기 (대형 출력 · 현수막) · mat_k*_overview_a3.pdf : 치수 도면
   - gt_points_k*.csv : 위치 오차 시험 기준점 (P01~P12 십자 표시) → python -m vision.evaluate
   - 집 시험(작은 매트)은 k = 3 (1.14 × 0.60 m) 도면대로 바닥에 테이프 + A4 마커 4장

좌표: 원점 = 매트 뒤-왼쪽 귀퉁이 (B 쪽) · x → D 쪽 · y → 앞(카메라 쪽) · 모형 cm = 매트 m × 100 ÷ k
모두 계산값이에요 · 인쇄 · 설치 뒤 실측으로 확인 (parts/integration/vision.md 6장 V0)
"""
    p = out / "PRINT_GUIDE.txt"
    p.write_text(txt, encoding="utf-8")
    return p


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vision.markers",
                                 description="인쇄 파일 만들기: ChArUco 보정판 · 바닥 마커 · 바닥 매트 (100% 인쇄)")
    ap.add_argument("--out", required=True, help="결과 폴더 (저장소 밖 · 드라이브에 올릴 곳)")
    ap.add_argument("--config", help="config.json (마커 ID · 크기 · 구역 · 문) · 없으면 기본값")
    ap.add_argument("--k", type=float, nargs="+", default=[3.0, 5.0, 8.0], help="매트 배율 (기본 3 집 · 5 · 8)")
    ap.add_argument("--what", choices=("all", "boards", "floor", "mat"), default="all")
    ap.add_argument("--marker-mm", type=float, help="바닥 마커 한 변 mm (config보다 우선 · 기본 150)")
    ap.add_argument("--font", help="한글 글꼴 파일 (없으면 시스템에서 찾고, 그래도 없으면 영어 문구)")
    ap.add_argument("--png-ppm", type=float, default=4.0, help="미리 보기 PNG 해상도 px/mm (0 = 만들지 않음)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    cfg = load_config(a.config)
    if a.marker_mm:
        cfg.mat.marker_size_m = a.marker_mm / 1000.0
    fonts = find_fonts(a.font)
    if not fonts.korean:
        print("한글 글꼴을 찾지 못해 영어 문구로 만들어요 (--font로 지정 가능)", file=sys.stderr)
    made = generate(Path(a.out), cfg, a.k, a.what, fonts, a.png_ppm or None)
    print(f"완료: {len(made)}개 파일 → {Path(a.out).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
