#!/usr/bin/env python3
"""전시 배치 그림: 외부 사람 감지 카메라(HQ IMX477 + 6mm 렌즈)를 옆과 위에서 본 모습 → 도면_생성코드/svg/전시카메라_배치도.svg

자리는 3D 설계의 30번 부품(처음에는 숨김)에서 읽고, 거리와 각도가 pi/vision/rig-plan.py의 계산과 같은지 확인해요 (다르면 멈춤).
실행: python3 도면_생성코드/tools/exhibition.py [--out 그림을 둘 폴더]
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path

import draw as d
import model as m

S = 1.88                                # 1cm = 1.88px
HFOV, VFOV, TILT = 55.3, 42.9, 21.8     # 화각 (가로, 세로)과 아래로 기울인 각도 (계산)
YELLOW, WOOD = "#ffe066", "#a08040"


def check_rig(mat: dict, height: float, dist: float, tilt: float) -> None:
    """설계의 카메라 거리와 각도를 rig-plan.py로 다시 계산해 견줌."""
    path = Path(__file__).resolve().parents[2] / "pi" / "vision" / "rig-plan.py"
    spec = importlib.util.spec_from_file_location("rig_plan", path)
    rig = importlib.util.module_from_spec(spec)
    sys.modules["rig_plan"] = rig                      # dataclass가 자기 모듈을 찾음
    spec.loader.exec_module(rig)
    want = rig.plan(6, mat["sx"] / 100, mat["sz"] / 100, cam_h=height / 100)
    if abs(want.stand_back_m * 100 - dist) > 0.5 or abs(want.tilt_deg - tilt) > 0.1 or abs(TILT - tilt) > 0.05:
        sys.exit(f"카메라 자리가 rig-plan.py와 달라요: 설계 {dist:.0f}cm, {tilt:.1f}° / 계산 {want.stand_back_m * 100:.0f}cm, {want.tilt_deg:.1f}° "
                 f"→ gen_design.js의 dist, tilt와 이 파일의 TILT를 고쳐요")


def dim(sh: d.Sheet, p: tuple[float, float], q: tuple[float, float], t: str) -> None:
    v = abs(p[0] - q[0]) < 1
    sh.path([p, q], d.PINK, 1.8)
    for x, y in (p, q):
        sh.path([(x - 6, y), (x + 6, y)] if v else [(x, y - 6), (x, y + 6)], d.PINK, 1.8)
    x, y = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    sh.text(x + (10 if v else 0), y + (0 if v else 17), t, 15, d.PINK, "start" if v else "middle", 700)


def draw(doc: dict) -> tuple[d.Sheet, float]:
    objs = doc["objects"]
    g = lambda n: m.one(objs, "30", n)   # noqa: E731
    mat, cam, desk, pc, pole, man = g("바닥 매트"), g("HQ 카메라"), g("책상"), g("라즈베리파이 5"), g("스탠드 기둥"), g("사람 (")
    room, tape, door = g("사람 감지 공간"), g("바닥 표시 카메라 자리"), g("안쪽 문")
    lo, hi = (lambda o, a: o[a] - o["s" + a] / 2), (lambda o, a: o[a] + o["s" + a] / 2)
    floor, z0, z1, x0, x1, zc = lo(room, "y"), lo(room, "z"), hi(room, "z"), lo(room, "x"), hi(room, "x"), tape["z"]
    H = g("카메라 높이")["sy"]
    check_rig(mat, H, g("매트 앞 끝 ~ 카메라 거리")["sz"], -cam["rx"])
    leg = pole["shape"]["s"][0] / 2                    # 스탠드 다리가 벌어진 반지름
    zmin, zmax = z0 - 4, pole["z"] + leg
    sh = d.Sheet("전시카메라_배치도", 1000, "전시할 때 쓰는 카메라 배치", d.caption(doc["rev"], "청정 구역의 10배 공간에 선 사람을 보는 카메라", "거리는 계산값"))
    X = lambda z: 50 + (z - zmin) * S   # noqa: E731
    sh.head(30, 124, "옆에서 본 모습")
    yf = 190 + H * S
    Y = lambda y: yf - y * S             # 바닥에서 잰 높이 cm  # noqa: E731
    cx, cy = X(zc), Y(H)
    # 카메라가 보는 범위 (세로 화각 · 뒷벽에서 멈춤)
    near = zc - H / math.tan(math.radians(TILT + VFOV / 2))
    sh.poly([(cx, cy), (X(near), yf), (X(z0), yf), (X(z0), Y(H - (zc - z0) * math.tan(math.radians(TILT - VFOV / 2))))], YELLOW, "#f0b400", 1.4, 0.3, "7 6")
    sh.rect(X(z0), Y(H), (z1 - z0) * S, H * S, "none", d.BLUE, 1.6, dash="8 6")
    sh.path([(X(z0) - 3, Y(H)), (X(z0) - 3, yf)], d.INK, 6)
    sh.rect(X(lo(door, "z")), Y(190), door["sz"] * S, 190 * S, d.ORANGE, d.ORANGE, 1.6, dash="5 5", op=0.08)
    sh.text(X(door["z"]) + 44, Y(178), "에어샤워실 쪽 문", 14, d.ORANGE)
    sh.text(X(z0) + 12, Y(H) - 14, "사람 감지 공간 (앞쪽과 천장은 열림)", 15, d.BLUE, "start", 700)
    sh.path([(30, yf), (970, yf)], d.INK, 3)
    sh.rect(X(z0), yf - 6, (z1 - z0) * S, 6, "#339af0", "none")
    px, ph = X(man["z"]), man["sy"] * S
    sh.circle(px, yf - ph + 12 * S, 11 * S, "#868e96")
    sh.rect(px - 10 * S, yf - ph + 26 * S, 20 * S, ph - 26 * S - 6, "#868e96", "none", rx=14)
    sh.text(px - 46, yf - ph * 0.45, f"키 {man['sy'] / 100:g}m", 15, d.GRAY, "end")
    zs = X(pole["z"])
    sh.path([(zs, cy + 8), (zs, yf - 52)], d.INK, 5)
    for k in (-1, 1):
        sh.path([(zs, yf - 105), (zs + k * leg * S, yf - 3)], d.INK, 4)
    sh.raw(f'<g transform="translate({cx:.1f} {cy:.1f}) rotate({-TILT})">')
    sh.rect(-4, -11, 20, 22, "#c92a2a", "none")
    sh.rect(-15, -7, 11, 14, d.INK, "none")
    sh.raw("</g>")
    sh.text(cx - 26, cy - 22, "HQ 카메라 IMX477 + 6mm 렌즈, 아래로 22°", 15, "#c92a2a", "end", 700)
    sh.rect(X(pc["z"]) - 4, Y(pc["y"] - floor) - 13, 12, 26, "#2f9e44", "none")
    sh.text(zs - 12, Y(pc["y"] - floor) + 30, "비전용 라즈베리파이", 15, d.GREEN, "end", 700)
    dim(sh, (zs + 40, cy), (zs + 40, yf - 8), "2.0m")
    dim(sh, (X(z0), yf + 26), (X(z1), yf + 26), f"매트 {(z1 - z0) / 100:.1f}m")
    dim(sh, (X(z1), yf + 26), (cx, yf + 26), f"매트 끝에서 {(zc - z1) / 100:.2f}m")
    # 위에서 본 모습 (왼쪽이 매트 뒤 · 위쪽이 모형 왼쪽)
    y2 = yf + 96
    sh.head(30, y2, "위에서 본 모습")
    top, mid = lo(desk, "x") - 4, (x0 + x1) / 2
    P = lambda x: y2 + 30 + (x - top) * S   # noqa: E731
    half = math.tan(math.radians(HFOV / 2))
    t = math.radians(TILT)                                 # 바닥에서 보이는 폭은 렌즈 축을 따라간 거리로 잼
    at = lambda z: ((zc - z) * math.cos(t) + H * math.sin(t)) * half    # noqa: E731
    sh.poly([(cx, P(mid)), (X(z1), P(mid - at(z1))), (X(z1), P(x0)), (X(z0), P(x0)), (X(z0), P(x1)), (X(z1), P(x1)), (X(z1), P(mid + at(z1)))], YELLOW, "#f0b400", 1.4, 0.25, "7 6")
    sh.rect(X(lo(desk, "z")), P(lo(desk, "x")), desk["sz"] * S, desk["sx"] * S, "#f1e3bd", WOOD, 1.8)
    sh.rect(X(-10), P(0), 20 * S, 38 * S, "#d0ebff", d.INK, 1.8)
    sh.text(X(0), P(19), "모형", 14, d.INK, "middle", 700)
    sh.text(X(hi(desk, "z")) + 12, P(19), "책상 위의 모형", 15, d.GRAY)
    sh.rect(X(z0), P(x0), (z1 - z0) * S, (x1 - x0) * S, "#a5d8ff", "none", op=0.75)
    sh.text(X((z0 + z1) / 2), P(x0) + 34, "B 청정 구역의 10배", 18, d.INK, "middle", 700)
    sh.circle(X(man["z"]), P(mid), 22 * S, "#868e96")
    sh.text(X(man["z"]), P(mid), "사람", 15, "#fff", "middle", 700)
    sh.path([(X(z1), P(x0) - 3), (X(z0) - 3, P(x0) - 3), (X(z0) - 3, P(x1) + 3), (X(lo(door, "z")), P(x1) + 3)], d.INK, 6)
    sh.path([(X(hi(door, "z")), P(x1) + 3), (X(z1), P(x1) + 3)], d.INK, 6)
    sh.path([(X(lo(door, "z")), P(x1) + 3), (X(hi(door, "z")), P(x1) + 3)], d.ORANGE, 8)
    sh.text(X(door["z"]), P(x1) + 24, "에어샤워실 쪽 벽과 문", 15, d.ORANGE, "middle", 700)
    for k in m.by_part(objs, "30"):
        if k["name"].startswith("ArUco"):
            sh.rect(X(k["z"]) - 7.5 * S, P(k["x"]) - 7.5 * S, 15 * S, 15 * S, d.INK, "none")
    sh.circle(zs, P(mid), leg * S, "none", d.GRAY, 1.6)
    sh.rect(cx - 12, P(mid) - 10, 24, 20, "#c92a2a", "none")
    sh.text(zs, P(mid) + 30, "카메라 스탠드", 15, "#c92a2a", "middle", 700)
    dim(sh, (X(z1) + 22, P(x0)), (X(z1) + 22, P(x1)), f"{(x1 - x0) / 100:.1f}m")
    end = P(x1) + 52
    sh.rule(end)
    need = math.ceil((zmax - zmin) / 10 - 1e-9) / 10
    yy = sh.dots(30, end + 28, ("매트는 모형의 청정 구역 바닥(24 × 20cm)을 10배로 키운 것이에요. 검은 네모는 자리를 맞추는 ArUco 마커예요.",
                                "카메라는 청정 구역에 사람이 있는지만 알려요. 에어샤워실은 벽에 가려 안 보여요. 문은 Mega 2560이 여닫아요.",
                                f"뒷벽부터 스탠드 다리 끝까지 {need:.1f}m가 필요해요. 스탠드, 벽, 문, 책상의 크기는 추정이에요."), 15)
    return sh, yy + 10


def main() -> None:
    ap = argparse.ArgumentParser(description="전시 배치 그림")
    ap.add_argument("--out", type=Path, default=d.OUT)
    a = ap.parse_args()
    sh, h = draw(m.load_doc())
    print(sh.save(h, a.out))


if __name__ == "__main__":
    main()
