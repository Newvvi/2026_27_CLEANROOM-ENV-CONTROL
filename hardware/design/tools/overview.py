#!/usr/bin/env python3
"""정면도 · 측면도 그림 — 설계 JSON(3D 도구와 같은 데이터)을 위 · 옆에서 평행 투영해 SVG로 그려요.

목적: README · 3D 안내에 붙는 미리보기 그림(docs/images/overview_v*.svg · png)을 손으로 그리지 않고 설계에서 바로 뽑기
기준
  - 3D 도구와 같은 좌표 (단위 cm · x 왼→오른 · y 아래→위 · z 뒤→앞) · 벽 두께 0
  - 회전은 three.js Euler 'XYZ' (도) 그대로 · 원통 · 원뿔 · 구는 둘러싼 상자 모양으로 그림 (미리보기용)
  - 정면도 = 앞(+z)에서 본 모습 · 측면도 = 옆에서 본 모습 (가로축 z · 왼쪽이 뒤 · 오른쪽이 정면)
  - 숨김(hidden) 부품 · 공기 흐름 화살표(8-1)는 그리지 않음
실행: python3 hardware/design/tools/overview.py [--design 파일] [--out docs/images]
      → overview_v<버전>.svg · PNG는 브라우저로 열어 저장하거나 `rsvg-convert -z 1 overview_v3.8.svg -o overview_v3.8.png`
담당: 박지원 (integration) · 2026-12-21 · 표준 라이브러리만
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import model as m

S = 8.0                     # 1cm = 8px
FONT = "'Noto Sans CJK KR','Noto Sans KR','Apple SD Gothic Neo','Malgun Gothic',sans-serif"
SKIP_PARTS = ("8-1",)       # 참고용 화살표


def esc(t: str) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rot(rx: float, ry: float, rz: float):
    a, b, c = (math.radians(v) for v in (rx, ry, rz))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    # three.js Euler 'XYZ' → R = Rx · Ry · Rz
    return [
        [cb * cc, -cb * sc, sb],
        [ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb],
        [sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb],
    ]


def corners(o: dict) -> list[tuple[float, float, float]]:
    R = rot(o.get("rx", 0), o.get("ry", 0), o.get("rz", 0))
    hx, hy, hz = o["sx"] / 2, o["sy"] / 2, o["sz"] / 2
    out = []
    for dx in (-hx, hx):
        for dy in (-hy, hy):
            for dz in (-hz, hz):
                v = (dx, dy, dz)
                out.append(tuple(o[k] + sum(R[i][j] * v[j] for j in range(3)) for i, k in enumerate("xyz")))
    return out


def hull(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    pts = sorted(set((round(x, 3), round(y, 3)) for x, y in pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


class View:
    """평행 투영 한 장 · h = 가로 좌표축 ('x' 또는 'z') · depth = 그리는 순서 (작은 것부터)."""

    def __init__(self, h: str, depth: str, ox: float, oy: float, umin: float, ymax: float):
        self.h, self.depth, self.ox, self.oy, self.umin, self.ymax = h, depth, ox, oy, umin, ymax

    def p(self, u: float, y: float) -> tuple[float, float]:
        return self.ox + (u - self.umin) * S, self.oy + (self.ymax - y) * S

    def draw(self, objs: list[dict]) -> list[str]:
        ix = "xyz".index(self.h)
        idp = "xyz".index(self.depth)
        items = []
        for o in objs:
            cs = corners(o)
            poly = hull([(c[ix], c[1]) for c in cs])
            items.append((0 if o["type"] == "zone" else 1, sum(c[idp] for c in cs) / 8, o, poly))
        items.sort(key=lambda t: (t[0], t[1]))
        out = []
        for _, _, o, poly in items:
            pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (self.p(u, v) for u, v in poly))
            op = float(o.get("op", 1))
            if o["type"] == "zone":
                out.append(f'<polygon points="{pts}" fill="{o["color"]}" fill-opacity="{min(op * 1.6, 0.5):.2f}" stroke="#495057" stroke-width="1.2"/>')
            elif o["type"] == "cone" and op < 0.3:
                out.append(f'<polygon points="{pts}" fill="#fff3bf" fill-opacity="0.25" stroke="#f0b400" stroke-width="1" stroke-dasharray="4 3"/>')
            else:
                out.append(f'<polygon points="{pts}" fill="{o["color"]}" fill-opacity="{max(op, 0.35) * 0.9:.2f}" stroke="#343a40" stroke-width="0.5" stroke-opacity="0.6"/>')
        return out


def circle(x: float, y: float, t: str) -> str:
    r = 9 if len(t) <= 2 else 11
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#fff" stroke="#212529" stroke-width="1.2"/>'
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" dy=".35em" font-size="{10 if len(t) <= 2 else 8.5}" font-weight="600" fill="#212529">{esc(t)}</text>')


def text(x: float, y: float, t: str, size: float = 12, fill: str = "#212529", anchor: str = "start", weight: int = 400) -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" dy=".35em" font-size="{size}" font-weight="{weight}" fill="{fill}">{esc(t)}</text>'


def dim_h(v: View, u0: float, u1: float, y: float, off: float, t: str) -> list[str]:
    (x0, yy), (x1, _) = v.p(u0, y), v.p(u1, y)
    yy += off
    c = "#d6336c"
    return [f'<line x1="{x0:.1f}" y1="{yy:.1f}" x2="{x1:.1f}" y2="{yy:.1f}" stroke="{c}" stroke-width="1"/>',
            f'<line x1="{x0:.1f}" y1="{yy - 5:.1f}" x2="{x0:.1f}" y2="{yy + 5:.1f}" stroke="{c}"/>',
            f'<line x1="{x1:.1f}" y1="{yy - 5:.1f}" x2="{x1:.1f}" y2="{yy + 5:.1f}" stroke="{c}"/>',
            text((x0 + x1) / 2, yy + 11, t, 11, c, "middle")]


def dim_v(v: View, u: float, y0: float, y1: float, off: float, t: str) -> list[str]:
    (xx, ya), (_, yb) = v.p(u, y0), v.p(u, y1)
    xx += off
    c = "#d6336c"
    return [f'<line x1="{xx:.1f}" y1="{ya:.1f}" x2="{xx:.1f}" y2="{yb:.1f}" stroke="{c}" stroke-width="1"/>',
            f'<line x1="{xx - 5:.1f}" y1="{ya:.1f}" x2="{xx + 5:.1f}" y2="{ya:.1f}" stroke="{c}"/>',
            f'<line x1="{xx - 5:.1f}" y1="{yb:.1f}" x2="{xx + 5:.1f}" y2="{yb:.1f}" stroke="{c}"/>',
            text(xx - 6, (ya + yb) / 2, t, 11, c, "end")]


def bounds(objs: list[dict], ix: int) -> tuple[float, float]:
    vals = [c[ix] for o in objs for c in corners(o) if o["type"] != "cone"]
    return min(vals), max(vals)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--design", type=Path, default=m.DESIGN_LATEST)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[3] / "docs" / "images")
    ap.add_argument("--date", default="")
    a = ap.parse_args()
    doc = json.loads(a.design.read_text(encoding="utf-8"))
    ver = m.version(doc)
    hidden = set(doc.get("hidden", []))
    # 편집기의 hidden은 부품 이름(part) 목록 · 예전 파일을 위해 id도 받음 (v4의 30 전시 배치는 실제 크기라 여기서 빠짐)
    objs = [o for o in doc["objects"] if o["id"] not in hidden and o["part"] not in hidden and m.part_id(o) not in SKIP_PARTS]

    decor = " · M은 미니어처 장식" if m.has(objs, "M1", "노광기") else ""   # v4부터 장식 없음
    zb, zd, za = m.zone(objs, "B 청정 구역"), m.zone(objs, "D 에어샤워실"), m.zone(objs, "A 상류 챔버")
    zc, zdist = m.zone(objs, "C 하부 리턴"), m.zone(objs, "분배 공간")
    (bx0, by0, bz0), (bx1, by1, bz1) = m.aabb(zb)
    (_, _, _), (dx1, _, _) = m.aabb(zd)
    (_, ay0, _), (_, ay1, _) = m.aabb(za)
    (_, dy0, _), (_, dy1, _) = m.aabb(zdist)
    xmin, xmax = bounds(objs, 0)
    ymin, ymax = bounds(objs, 1)
    zmin, zmax = bounds(objs, 2)

    top = 110
    front = View("x", "z", 130, top, xmin, ymax)
    fw = (xmax - xmin) * S
    side = View("z", "x", 130 + fw + 150, top, zmin, ymax)
    sw = (zmax - zmin) * S
    legend_x = side.ox + sw + 60
    H_draw = (ymax - ymin) * S
    W = legend_x + 420
    H = max(top + H_draw + 90, 980)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}" font-family="{FONT}">',
           f'<rect width="{W:.0f}" height="{H:.0f}" fill="#ffffff"/>',
           text(30, 34, f"클린룸 설계 {ver} · 정면도 / 측면도", 24, weight=700),
           text(30, 62, f"{a.date + ' · ' if a.date else ''}3D 설계 도구 {ver} 처음 배치 기준 · overview.py로 생성{decor} · 단위 cm · 안쪽 치수 (벽 두께 0)", 13, "#495057"),
           text(front.ox + fw / 2, top - 22, "정면도 (앞에서 본 모습)", 16, anchor="middle", weight=600),
           text(side.ox + sw / 2, top - 22, "측면도 (옆에서 본 모습 · 왼쪽이 뒤 · 오른쪽이 정면)", 16, anchor="middle", weight=600)]
    out += front.draw(objs)
    out += side.draw(objs)

    # 부품 번호 (가장 큰 조각 가운데) · 센서 이름표
    groups: dict[str, list[dict]] = {}
    for o in objs:
        pid = m.part_id(o)
        if pid in ("구역",) or pid.startswith("S") or pid.startswith("M"):
            continue
        groups.setdefault(pid, []).append(o)
    for v in (front, side):
        ix = "xyz".index(v.h)
        for pid, g in groups.items():
            main_o = max(g, key=lambda o: o["sx"] * o["sy"] * o["sz"] if o["type"] != "cone" else 0)
            x, y = v.p((main_o["x"], main_o["y"], main_o["z"])[ix], main_o["y"])
            out.append(circle(x, y, pid))
        for o in objs:
            if o.get("badge") and m.part_id(o).startswith("S"):
                x, y = v.p((o["x"], o["y"], o["z"])[ix], o["y"])
                out.append(text(x + 4, y - 9, o["badge"], 9.5, "#0b7285", weight=600))

    # 치수
    out += dim_h(front, bx0, bx1, ymin, 26, f"B {m.f1(bx1 - bx0)}")
    out += dim_h(front, bx1, dx1, ymin, 26, f"D {m.f1(dx1 - bx1)}")
    out += dim_h(front, bx0, dx1, ymin, 52, f"전체 {m.f1(dx1 - bx0)} (방열판 · 바깥 부품 제외)")
    yc0 = m.aabb(zc)[0][1]
    for y0, y1, t in ((ay0, ay1, f"A {m.f1(ay1 - ay0)}"), (dy1, ay0, f"팬 {m.f1(ay0 - dy1)}"), (dy0, dy1, f"분배 {m.f1(dy1 - dy0)}"),
                      (by1, dy0, f"HEPA {m.f1(dy0 - by1)}"), (by0, by1, f"B {m.f1(by1 - by0)}"), (yc0, by0, f"C {m.f1(by0 - yc0)}")):
        out += dim_v(front, xmin, y0, y1, -20, t)
    out += dim_v(front, xmin, yc0, ay1, -70, f"전체 {m.f1(ay1 - yc0)}")
    out += dim_h(side, bz0, bz1, ymin, 26, f"전체 깊이 {m.f1(bz1 - bz0)} (A · B · D 같음)")

    # 범례
    ly = top
    out.append(text(legend_x, ly, "번호", 15, weight=700))
    ly += 24
    seen = []
    for o in objs:
        pid = m.part_id(o)
        if pid in groups and pid not in seen:
            seen.append(pid)
    for pid in seen:
        label = m.part_label(objs, pid)[len(pid):].strip()
        if len(label) > 30:
            label = label[:29] + "…"
        out.append(circle(legend_x + 10, ly, pid))
        out.append(text(legend_x + 26, ly, label, 11.5))
        ly += 21.5
    ly += 14
    out.append(text(legend_x, ly, "센서 (이름표)", 15, weight=700))
    ly += 22
    for o in objs:
        if o.get("badge") and m.part_id(o).startswith("S"):
            label = m.part_label(objs, m.part_id(o))
            out.append(text(legend_x, ly, f"{o['badge']} · {label}"[:44], 10.5, "#495057"))
            ly += 16.5
    out.append("</svg>")
    if ly + 20 > H:
        out[0] = out[0].replace(f'height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}"', f'height="{ly + 30:.0f}" viewBox="0 0 {W:.0f} {ly + 30:.0f}"')
        out[1] = out[1].replace(f'height="{H:.0f}"', f'height="{ly + 30:.0f}"')
    a.out.mkdir(parents=True, exist_ok=True)
    p = a.out / f"overview_{ver}.svg"
    p.write_text("\n".join(out), encoding="utf-8")
    print(p)


if __name__ == "__main__":
    main()
