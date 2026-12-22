#!/usr/bin/env python3
"""전시 배치 그림 — 외부 사람 감지 카메라(HQ IMX477 + 6mm)를 옆 · 위에서 본 모습 (vision.md 5장).

자리 · 거리는 설계 JSON의 30번 부품(처음에는 숨김)에서 읽어요 · 그 값은 pi/vision/rig-plan.py 계산값 (6mm · 5배 매트)
실행: python3 hardware/design/tools/exhibition.py [--design 파일] [--out docs/images]  → exhibition_camera_<버전>.svg
담당: 박지원 (integration) · 2026-12-22 · 표준 라이브러리만
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import model as m
from overview import FONT, esc, text

W, S = 1080, 2.2
INK, GRAY, PINK, BLUE = "#212529", "#495057", "#d6336c", "#1864ab"
HFOV, VFOV, TILT = 55.3, 42.9, 27.9


def dim(x0: float, y0: float, x1: float, y1: float, t: str, dx: float = 0, dy: float = 0, anchor: str = "middle") -> str:
    v = abs(x1 - x0) < 1
    k = (lambda x, y: f"M{x - 7:.1f} {y:.1f}h14") if v else (lambda x, y: f"M{x:.1f} {y - 7:.1f}v14")   # noqa: E731
    return (f'<path d="M{x0:.1f} {y0:.1f}L{x1:.1f} {y1:.1f}{k(x0, y0)}{k(x1, y1)}" stroke="{PINK}" stroke-width="2" fill="none"/>'
            + text((x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy, t, 21, PINK, anchor, 700))


def svg(objs: list[dict], ver: str) -> str:
    g = lambda n: m.one(objs, "30", n)   # noqa: E731
    mb, md, cam, desk, vpi, base = g("매트 B"), g("매트 D"), g("HQ 카메라"), g("책상"), g("비전 Pi"), g("스탠드 받침")
    floor = mb["y"] - mb["sy"] / 2
    z0, z1 = mb["z"] - mb["sz"] / 2, mb["z"] + mb["sz"] / 2
    x0, x1 = mb["x"] - mb["sx"] / 2, md["x"] + md["sx"] / 2
    zmin = desk["z"] - desk["sz"] / 2
    H1 = cam["y"] - floor
    sx = lambda z: 60 + (z - zmin) * S   # noqa: E731
    o = [text(40, 48, "외부 사람 감지 카메라 · 전시 배치", 34, INK, "start", 700),
         text(40, 90, "상자 안 카메라(OV5647)와 다른 카메라 · 실제 크기 · 계산값", 21, GRAY),
         text(40, 140, "① 옆에서 본 모습", 28, INK, "start", 700)]
    yf = 180 + H1 * S + 20
    sy = lambda y: yf - (y - floor) * S   # noqa: E731
    cx, cy = sx(cam["z"]), sy(cam["y"])
    # 촬영 범위 (세로 화각)
    pts = [f"{cx:.1f},{cy:.1f}"]
    for a in (TILT + VFOV / 2, TILT - VFOV / 2):
        r = math.radians(a)
        zf = cam["z"] - H1 / math.tan(r)
        if zf >= zmin - 5:
            pts.append(f"{sx(zf):.1f},{yf:.1f}")
        else:
            zz = zmin - 5
            pts += [f"{sx(zz):.1f},{yf:.1f}", f"{sx(zz):.1f},{sy(cam['y'] - (cam['z'] - zz) * math.tan(r)):.1f}"]
    o.append(f'<polygon points="{" ".join(pts)}" fill="#ffe066" fill-opacity="0.35" stroke="#f0b400" stroke-dasharray="7 6"/>')
    o.append(f'<path d="M40 {yf}H{W - 40}" stroke="{INK}" stroke-width="3"/>')
    dy = sy(desk["y"] + desk["sy"] / 2)
    o.append(f'<path d="M{sx(zmin):.1f} {dy:.1f}H{sx(desk["z"] + desk["sz"] / 2):.1f}M{sx(zmin) + 12:.1f} {dy:.1f}V{yf}M{sx(desk["z"] + desk["sz"] / 2) - 12:.1f} {dy:.1f}V{yf}" stroke="#a08040" stroke-width="7" fill="none"/>')
    o.append(f'<rect x="{sx(-10):.1f}" y="{dy - 74 * S:.1f}" width="{20 * S:.1f}" height="{74 * S:.1f}" fill="#d0ebff" stroke="{INK}" stroke-width="2"/>')
    o.append(text(sx(0), dy - 74 * S - 18, "모형", 22, INK, "middle", 700))
    o.append(f'<rect x="{sx(z0):.1f}" y="{yf - 7}" width="{(z1 - z0) * S:.1f}" height="7" fill="#339af0"/>')
    # 사람 (단순 표시)
    px, ph = sx(z0 + 55), 170 * S
    o.append(f'<circle cx="{px:.1f}" cy="{yf - ph + 12 * S:.1f}" r="{11 * S:.1f}" fill="#868e96"/><rect x="{px - 20 * S / 2:.1f}" y="{yf - ph + 26 * S:.1f}" width="{20 * S:.1f}" height="{ph - 26 * S - 7:.1f}" rx="16" fill="#868e96"/>')
    o.append(text(px + 34, yf - ph * 0.62, "키 1.7m", 19, GRAY))
    zs = base["z"]
    o.append(f'<path d="M{sx(zs):.1f} {cy:.1f}V{yf}M{sx(zs) - 45:.1f} {yf - 3}h90" stroke="{INK}" stroke-width="6"/>')
    o.append(f'<g transform="translate({cx:.1f} {cy:.1f}) rotate({-TILT})"><rect x="-22" y="-12" width="30" height="24" fill="#c92a2a"/><rect x="-34" y="-8" width="12" height="16" fill="{INK}"/></g>')
    o.append(text(cx - 44, cy - 24, "HQ 카메라 IMX477 + 6mm 렌즈", 21, "#c92a2a", "end", 700))
    o.append(f'<rect x="{sx(vpi["z"]) - 4:.1f}" y="{sy(vpi["y"]) - 13:.1f}" width="14" height="28" fill="#2f9e44"/>')
    o.append(text(sx(vpi["z"]) - 26, sy(vpi["y"]) + 22, "비전 Pi 4", 21, "#2f9e44", "end", 700))
    o.append(text(cx - 105, cy + 22, "아래로 27.9°", 19, "#a06a00", "end", 600))
    o.append(dim(sx(zs) + 26, cy, sx(zs) + 26, yf, "2.3m", 12, 0, "start"))
    o.append(dim(sx(z0), yf + 30, sx(z1), yf + 30, "매트 1.0m", 0, 24))
    o.append(dim(sx(z1), yf + 30, cx, yf + 30, "매트 앞 끝에서 2.10m", 0, 24))
    # 위에서 본 모습
    y2 = yf + 120
    o.append(text(40, y2, "② 위에서 본 모습", 28, INK, "start", 700))
    ty = y2 + 60
    mid = mb["x"] - mb["sx"] / 2 + (x1 - x0) / 2
    py = lambda x: ty + (x - x0) * S   # noqa: E731
    o.append(f'<rect x="{sx(zmin):.1f}" y="{py(mid - 60):.1f}" width="{desk["sz"] * S:.1f}" height="{120 * S:.1f}" fill="#f1e3bd" stroke="#a08040" stroke-width="2"/>')
    o.append(f'<rect x="{sx(-10):.1f}" y="{py(mid - 19):.1f}" width="{20 * S:.1f}" height="{38 * S:.1f}" fill="#d0ebff" stroke="{INK}" stroke-width="2"/>')
    o.append(text(sx(0), py(mid), "모형", 20, INK, "middle", 700))
    for b, c, t in ((mb, "#a5d8ff", "B 칸"), (md, "#ffd8a8", "D 칸")):
        o.append(f'<rect x="{sx(z0):.1f}" y="{py(b["x"] - b["sx"] / 2):.1f}" width="{(z1 - z0) * S:.1f}" height="{b["sx"] * S:.1f}" fill="{c}" stroke="{INK}" stroke-width="2"/>')
        o.append(text(sx((z0 + z1) / 2), py(b["x"]), t, 26, INK, "middle", 700))
    for k in m.by_part(objs, "30"):
        if k["name"].startswith("ArUco"):
            o.append(f'<rect x="{sx(k["z"]) - 7.5 * S:.1f}" y="{py(k["x"]) - 7.5 * S:.1f}" width="{15 * S:.1f}" height="{15 * S:.1f}" fill="{INK}"/>')
    o.append(f'<path d="M{sx(z1):.1f} {py(x0):.1f}L{cx:.1f} {py(mid):.1f}L{sx(z1):.1f} {py(x1):.1f}" fill="#ffe066" fill-opacity="0.35" stroke="#f0b400" stroke-width="2" stroke-dasharray="7 6"/>')
    o.append(f'<circle cx="{sx(zs):.1f}" cy="{py(mid):.1f}" r="{25 * S * 0.6:.1f}" fill="none" stroke="{INK}" stroke-width="3"/><rect x="{cx - 14:.1f}" y="{py(mid) - 11:.1f}" width="26" height="22" fill="#c92a2a"/>')
    o.append(text(cx - 24, py(mid) - 62, "카메라 스탠드", 21, "#c92a2a", "middle", 700))
    o.append(dim(sx(z1) + 26, py(x0), sx(z1) + 26, py(x1), "1.9m", 12, -60, "start"))
    yb = py(x1) + 36
    o.append(dim(sx(z0), yb, sx(z0 + 340), yb, "필요한 바닥 3.4m × 1.9m", 0, 26))
    y3 = yb + 90
    o.append(f'<path d="M40 {y3 - 30}H{W - 40}" stroke="#ced4da" stroke-width="2"/>')
    for i, t in enumerate(("바닥 매트는 모형 평면(38 × 20cm)을 5배로 키운 것. 검은 네모는 자리 맞춤용 ArUco 마커.",
                           "사람이 D 칸에 있는 동안은 '안에 있음'을 계속 보냄. 카메라가 끊기면 '있음'으로 봄.",
                           "문을 여닫는 판단은 아두이노 메가가 함. 카메라는 팬과 기압을 건드리지 않음.",
                           "아직 모르는 것: 전시장 바닥 크기, 스탠드, 매트. 책상 높이 72cm와 매트까지 30cm는 가정.")):
        o.append(f'<circle cx="52" cy="{y3 + 6 + i * 38}" r="5" fill="{INK}"/>' + text(70, y3 + 6 + i * 38, t, 21, INK))
    h = y3 + 6 + 4 * 38 + 6
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h:.0f}" viewBox="0 0 {W} {h:.0f}" font-family="{esc(FONT)}">'
            f'<title>외부 사람 감지 카메라 전시 배치 (설계 {ver})</title><rect width="{W}" height="{h:.0f}" fill="#fff"/>' + "\n".join(o) + "</svg>\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--design", type=Path, default=m.DESIGN_LATEST)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[3] / "docs" / "images")
    a = ap.parse_args()
    ver = m.version(json.loads(a.design.read_text(encoding="utf-8")))
    p = a.out / f"exhibition_camera_{ver}.svg"
    p.write_text(svg(m.load(a.design), ver), encoding="utf-8")
    print(p)


if __name__ == "__main__":
    main()
