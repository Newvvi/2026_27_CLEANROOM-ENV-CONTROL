#!/usr/bin/env python3
"""전시 배치 그림 — 외부 사람 감지 카메라(HQ IMX477 + 6mm 렌즈)를 옆과 위에서 본 모습 → docs/images/exhibition_camera.svg

자리는 3D 설계의 30번 부품(처음에는 숨김)에서 읽어요. 그 값은 pi/vision/rig-plan.py가 계산해요.
실행: python3 hardware/design/tools/exhibition.py [--out docs/images]
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import draw as d
import model as m

S = 2.0                                 # 1cm = 2px
HFOV, VFOV, TILT = 55.3, 42.9, 27.9     # 화각 (가로, 세로)과 아래로 기울인 각도 (계산)
YELLOW, WOOD = "#ffe066", "#a08040"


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
    mb, md, cam, desk, vpi, base = g("매트 B"), g("매트 D"), g("HQ 카메라"), g("책상"), g("비전 Pi"), g("스탠드 받침")
    floor = mb["y"] - mb["sy"] / 2
    z0, z1 = mb["z"] - mb["sz"] / 2, mb["z"] + mb["sz"] / 2
    x0, x1 = mb["x"] - mb["sx"] / 2, md["x"] + md["sx"] / 2
    zmin, H1 = desk["z"] - desk["sz"] / 2, cam["y"] - floor
    sh = d.Sheet("exhibition_camera", 1000, "전시할 때 쓰는 카메라 배치", d.caption(doc["rev"], "바깥 매트에 선 사람을 보는 카메라", "거리는 계산값"))
    X = lambda z: 60 + (z - zmin) * S   # noqa: E731
    sh.head(30, 124, "옆에서 본 모습")
    yf = 168 + H1 * S
    Y = lambda y: yf - (y - floor) * S   # noqa: E731
    cx, cy = X(cam["z"]), Y(cam["y"])
    # 카메라가 보는 범위 (세로 화각)
    pts = [(cx, cy)]
    for a in (TILT + VFOV / 2, TILT - VFOV / 2):
        k = math.tan(math.radians(a))
        zf = cam["z"] - H1 / k
        pts += [(X(zf), yf)] if zf >= zmin - 8 else [(X(zmin - 8), yf), (X(zmin - 8), Y(cam["y"] - (cam["z"] - zmin + 8) * k))]
    sh.poly(pts, YELLOW, "#f0b400", 1.4, 0.3, "7 6")
    dy = Y(desk["y"] + desk["sy"] / 2)
    e0, e1 = X(zmin), X(desk["z"] + desk["sz"] / 2)
    sh.path([(e0, dy), (e1, dy)], WOOD, 6)
    for x in (e0 + 10, e1 - 10):
        sh.path([(x, dy), (x, yf)], WOOD, 6)
    sh.rect(X(-10), dy - 74 * S, 20 * S, 74 * S, "#d0ebff", d.INK, 1.8)
    sh.text(X(0), dy - 74 * S - 16, "모형", 16, d.INK, "middle", 700)
    sh.path([(30, yf), (970, yf)], d.INK, 3)
    sh.rect(X(z0), yf - 6, (z1 - z0) * S, 6, "#339af0", "none")
    px, ph = X(z0 + 55), 170 * S
    sh.circle(px, yf - ph + 12 * S, 11 * S, "#868e96")
    sh.rect(px - 10 * S, yf - ph + 26 * S, 20 * S, ph - 26 * S - 6, "#868e96", "none", rx=14)
    sh.text(px + 28, yf - ph * 0.6, "키 1.7m", 15, d.GRAY)
    zs = X(base["z"])
    sh.path([(zs, cy), (zs, yf)], d.INK, 5)
    sh.path([(zs - 40, yf - 3), (zs + 40, yf - 3)], d.INK, 5)
    sh.raw(f'<g transform="translate({cx:.1f} {cy:.1f}) rotate({-TILT})">')
    sh.rect(-20, -11, 27, 22, "#c92a2a", "none")
    sh.rect(-31, -7, 11, 14, d.INK, "none")
    sh.raw("</g>")
    sh.text(cx - 40, cy - 20, "HQ 카메라 IMX477 + 6mm 렌즈, 아래로 28°", 15, "#c92a2a", "end", 700)
    sh.rect(X(vpi["z"]) - 4, Y(vpi["y"]) - 12, 13, 26, "#2f9e44", "none")
    sh.text(X(vpi["z"]) - 12, Y(vpi["y"]) + 26, "비전용 라즈베리파이 4", 15, d.GREEN, "end", 700)
    dim(sh, (zs + 24, cy), (zs + 24, yf), "2.3m")
    dim(sh, (X(z0), yf + 26), (X(z1), yf + 26), "매트 1.0m")
    dim(sh, (X(z1), yf + 26), (cx, yf + 26), "매트 끝에서 2.1m")
    # 위에서 본 모습
    y2 = yf + 100
    sh.head(30, y2, "위에서 본 모습")
    ty, mid = y2 + 120, (x0 + x1) / 2
    P = lambda x: ty + (x - x0) * S   # noqa: E731
    half = math.tan(math.radians(HFOV / 2))
    ln = (cam["z"] - z0) * half         # 매트 뒤 끝에서 보이는 폭의 반
    sh.poly([(cx, P(mid)), (X(z0), P(mid - ln)), (X(z0), P(mid + ln))], YELLOW, "#f0b400", 1.4, 0.25, "7 6")
    sh.rect(e0, P(mid - 60), desk["sz"] * S, 120 * S, "#f1e3bd", WOOD, 1.8)
    sh.rect(X(-10), P(mid - 19), 20 * S, 38 * S, "#d0ebff", d.INK, 1.8)
    sh.text(X(0), P(mid), "모형", 14, d.INK, "middle", 700)
    for b, c, t in ((mb, "#a5d8ff", "B 칸"), (md, "#ffd8a8", "D 칸")):
        sh.rect(X(z0), P(b["x"] - b["sx"] / 2), (z1 - z0) * S, b["sx"] * S, c, d.INK, 1.8)
        sh.text(X((z0 + z1) / 2), P(b["x"]), t, 18, d.INK, "middle", 700)
    for k in m.by_part(objs, "30"):
        if k["name"].startswith("ArUco"):
            sh.rect(X(k["z"]) - 7.5 * S, P(k["x"]) - 7.5 * S, 15 * S, 15 * S, d.INK, "none")
    sh.circle(zs, P(mid), 30, "none", d.INK, 2.6)
    sh.rect(cx - 12, P(mid) - 10, 24, 20, "#c92a2a", "none")
    sh.text(cx - 6, P(mid) - 48, "카메라 스탠드", 15, "#c92a2a", "middle", 700)
    dim(sh, (X(z1) + 22, P(x0)), (X(z1) + 22, P(x1)), "1.9m")
    end = max(P(x1), P(mid + ln)) + 30
    sh.rule(end)
    need = (base["z"] + base["sz"] / 2 - zmin) / 100
    yy = sh.dots(30, end + 28, ("매트는 모형 바닥(38 × 20cm)을 5배로 키운 것이에요. 검은 네모는 자리를 맞추는 ArUco 마커예요.",
                                "카메라는 매트에 사람이 있는지만 알려요. 문은 Mega 2560이 여닫아요.",
                                f"매트 뒤 30cm부터 카메라까지 3.4m, 책상과 스탠드 받침까지 넣으면 {need:.1f}m가 필요해요. 책상 높이 72cm는 가정이에요."), 15)
    return sh, yy + 10


def main() -> None:
    ap = argparse.ArgumentParser(description="전시 배치 그림")
    ap.add_argument("--out", type=Path, default=d.OUT)
    a = ap.parse_args()
    sh, h = draw(m.load_doc())
    print(sh.save(h, a.out))


if __name__ == "__main__":
    main()
