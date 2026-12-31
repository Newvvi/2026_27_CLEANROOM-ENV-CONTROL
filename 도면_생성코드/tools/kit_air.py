#!/usr/bin/env python3
"""쿨링 키트(4 · 7)에서 공기가 지나는 길: 오른쪽 벽을 앞에서 자른 모습 → 도면_생성코드/svg/쿨링키트_바람_도면.svg

모양과 자리는 design.json에서 읽고, 화살표만 여기서 그려요. 화살표는 핀 방향으로 정한 것이고 바람을 재지는 않았어요.
실행: python3 도면_생성코드/tools/kit_air.py
"""
from __future__ import annotations

import draw as d
import model as m

COLD, WARM, HOT, WATER, AIR = "#1971c2", "#e8590c", "#c92a2a", "#1a9e6e", "#868e96"
PARTS = ("3", "4", "4-1", "4-2", "4-3", "5", "7")
WT = 38.0


class Cut:
    """한 장의 자른 그림 · top=False: 앞에서 (가로 x, 세로 y, z = at에서 자름) · top=True: 위에서 (가로 x, 세로 z, y = at에서 자름)."""

    def __init__(self, sh: d.Sheet, ox: float, oy: float, u: tuple[float, float], v: tuple[float, float], s: float, at: float = 0, top: bool = False) -> None:
        self.sh, self.ox, self.oy, self.u, self.v, self.s, self.at, self.top = sh, ox, oy, u, v, s, at, top
        self.w, self.h = (u[1] - u[0]) * s, (v[1] - v[0]) * s

    def p(self, a: float, b: float) -> tuple[float, float]:
        return self.ox + (a - self.u[0]) * self.s, self.oy + ((b - self.v[0]) if self.top else (self.v[1] - b)) * self.s

    def draw(self, objs: list[dict]) -> None:
        sh = self.sh
        sh.rect(self.ox, self.oy, self.w, self.h, "#fff", d.LINE, 1.2)
        a, b = self.p(WT, self.v[0]), self.p(WT + 1, self.v[1])
        sh.rect(a[0], self.oy, b[0] - a[0], self.h, "#f1e3c4", "#adb5bd", 1)
        cut, across = (1, 2) if self.top else (2, 1)
        items = [o for o in objs if m.part_id(o) in PARTS and o["type"] in ("box", "zone") and m.aabb(o)[0][cut] <= self.at <= m.aabb(o)[1][cut]]
        for o in sorted(items, key=lambda o: -o["sx"] * o["sy"] * o["sz"]):
            if o["type"] == "zone":
                continue
            c = o["color"]
            if "벽 구멍" in o["name"]:
                c = "#fff"
            if self.top and ("큰 방열판 핀" in o["name"]):
                c = "#f3a6a6"
            cs = m.corners(o)
            lo, hi = self.u, self.v
            pts = [(q[0], q[across]) for q in cs]
            if min(q[1] for q in pts) >= hi[1] or max(q[1] for q in pts) <= hi[0]:
                continue
            hull = _hull([self.p(min(max(x, lo[0]), lo[1]), min(max(y, hi[0]), hi[1])) for x, y in pts])
            sh.poly(hull, c, "#495057", 0.8, 0.9)

    def arrow(self, pts: list[tuple[float, float]], c: str, sw: float = 3, dash: str = "") -> None:
        self.sh.arrow([self.p(*q) for q in pts], c, sw, dash, round_=8)

    def text(self, a: float, b: float, t: str, c: str = d.INK, anchor: str = "middle", w: int = 700) -> None:
        self.sh.text(*self.p(a, b), t, 13, c, anchor, w, halo=True)


def _hull(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    from overview import hull
    return hull(pts)


def dehum(sh: d.Sheet, objs: list[dict], ox: float, oy: float, s: float, mode: str) -> Cut:
    """제습 키트 · mode: off(작은 팬 끔) · on(작은 팬 켬) · old(v6.1)."""
    c = Cut(sh, ox, oy, (29.5, 46.5), (52.5, 71.5), s)
    c.draw(objs)
    k = m.one(objs, "4", "작은 팬")["y"]
    if mode == "off":
        c.arrow([(32.0, 66.5), (36.9, 66.5), (36.9, k + 2.6)], AIR, 3)
        for x in (36.4, 37.4):
            c.arrow([(x, k + 1.6), (x, k - 1.9)], COLD, 2.6)
        c.arrow([(36.3, k - 2.6), (36.0, k - 3.8), (31.2, k - 4.4)], COLD, 2.6)
        c.arrow([(37.6, k - 3.3), (36.5, k - 5.2)], WATER, 2.6)
        c.text(32.1, k, "작은 팬 멈춤", AIR)
        c.text(32.6, k - 3.4, "찬 공기", COLD)
        c.text(33.2, 55.6, "물방울", WATER)
    else:
        c.arrow([(30.2, k), (34.4, k)], AIR, 4)
        c.arrow([(35.9, k + 0.4), (36.9, k + 0.8), (36.9, 66.7), (31.5, 66.7)], COLD, 3)
        c.arrow([(35.9, k - 0.4), (36.9, k - 0.8), (36.5, k - 3.6), (31.2, k - 4.4)], COLD, 3)
        c.text(32.2, k + 1.0, "작은 팬 바람", AIR)
    if mode == "old":
        c.arrow([(33.4, 69.6), (33.4, 65.9)], AIR, 3)
    if mode == "old":
        c.arrow([(46.2, k), (44.4, k)], AIR, 3)
        c.arrow([(41.3, k + 1), (41.3, k + 6.6)], HOT, 1.8)
        c.arrow([(41.3, k - 1), (41.3, k - 6.6)], HOT, 1.8)
    else:
        c.arrow([(46.2, k), (44.4, k)], AIR, 3)
        c.arrow([(40.6, k + 1), (40.6, k + 6.2), (45.9, k + 7.4)], HOT, 3.4)
        c.arrow([(40.6, k - 1), (40.6, k - 7.6)], HOT, 3.4)
    return c


def reheat_front(sh: d.Sheet, objs: list[dict], ox: float, oy: float, s: float, old: bool = False) -> Cut:
    c = Cut(sh, ox, oy, (29.5, 46.5), (37.5, 56.5), s)
    c.draw(objs)
    c.arrow([(30.0, 45), (32.7, 45)], AIR, 3)
    if old:
        c.arrow([(35.6, 46), (35.6, 53.6)], WARM, 3.4)
        c.arrow([(35.6, 44), (35.6, 38.3)], WARM, 3.4)
    return c


def reheat_top(sh: d.Sheet, objs: list[dict], ox: float, oy: float, s: float) -> Cut:
    c = Cut(sh, ox, oy, (29.5, 46.5), (-10, 10), s, 45, top=True)
    c.draw(objs)
    c.arrow([(30.0, 0), (32.7, 0)], AIR, 3)
    for k in (1, -1):
        c.arrow([(36.4, k * 1.5), (36.4, k * 8.8)], WARM, 3.4)
    c.text(33.0, 8.6, "앞쪽으로", WARM)
    c.text(33.0, -8.6, "뒤쪽으로", WARM)
    return c


def draw(doc: dict) -> tuple[d.Sheet, float]:
    objs = m.visible(doc)
    sh = d.Sheet("쿨링키트_바람_도면", 1000, "쿨링 키트에서 공기가 지나는 길", d.caption(doc["rev"], "오른쪽 벽을 자른 모습", "왼쪽이 상자 안, 오른쪽이 밖", "화살표는 핀 방향으로 정함, 재지 않음"))
    s, xs, y0 = 18.0, (30, 347, 664), 128
    for x, t in zip(xs, ("제습 · 작은 팬 끔 (응결)", "제습 · 작은 팬 켬 (냉각)", "재가열 · 위에서 본 모습")):
        sh.text(x, y0 - 16, t, 17, weight=700)
    dehum(sh, objs, xs[0], y0, s, "off")
    dehum(sh, objs, xs[1], y0, s, "on")
    reheat_top(sh, objs, xs[2], y0, s)
    y = y0 + 19 * s + 24
    sh.para(xs[0], y, ("내려가는 바람과 무거워진 찬 공기가", "핀 사이를 천천히 지나요.", "물방울은 물받이로 떨어져요."), 14)
    sh.para(xs[1], y, ("왼쪽에서 빨아 핀을 지나", "위아래로 내보내요.", "온도만 내리고 이슬은 거의 없어요."), 14)
    sh.para(xs[2], y + 18, ("키트를 90° 돌려 더운 바람이 앞뒤로", "나가요. 위의 물받이를 데우지 않아요."), 14)
    y += 76
    for i, (c, t) in enumerate(((AIR, "들어가는 공기"), (COLD, "차가워진 공기"), (WARM, "재가열한 공기"), (HOT, "밖으로 버리는 열"), (WATER, "물"))):
        x = 34 + i * 180
        sh.arrow([(x, y), (x + 34, y)], c, 3)
        sh.text(x + 44, y, t, 14)
    return sh, y + 26


if __name__ == "__main__":
    sheet, h = draw(m.load_doc())
    print(sheet.save(h))
