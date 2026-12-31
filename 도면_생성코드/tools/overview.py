#!/usr/bin/env python3
"""구조 그림 — 3D 설계를 앞과 오른쪽에서 본 모습 + 부품 번호표 → 도면_생성코드/svg/상자_전체_도면.svg

3D와 같은 데이터(design.json)를 평행 투영해요. 센서 자리는 센서_자리_도면.svg에 따로 그려요.
실행: python3 도면_생성코드/tools/overview.py [--out 그림을 둘 폴더]
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import draw as d
import model as m

S = 8.7                                     # 1cm = 8.7px
SKIP = {"구역", "0", "5-1", "24", "24-2", "24-3"}     # 번호를 안 붙이는 것 (겉테 · 작은 조각)
SIDE_ONLY = ("17", "19", "20")
# 번호표 글 (짧게)
NAMES = {
    "1": "외기 흡입구 · 외기 문", "2": "재순환 관 (우드락 납작 상자)", "3": "프리필터 서랍", "4": "제습 쿨링 키트 JK-A-CH1", "4-1": "제습 통로", "4-2": "더운 바람 가림판",
    "5": "막이판 서랍 (응결수)", "6": "응결수 병", "7": "재가열 쿨링 키트 JK-A-CH1", "8": "가습실 문", "9": "가습실 · 두 겹 물받이", "10": "가습실 팬 12V",
    "11": "물 채우는 구멍 (정면 · 뚜껑)", "12": "P12 Pro ×2 · 팬 판", "14": "HEPA (주름형)", "15": "안쪽 자동문", "16": "리턴 플랩 ×3", "17": "바깥문",
    "18": "RFID RC522 #1 (들어가기)", "18-2": "RFID RC522 #2 (나가기)", "18-3": "RFID RC522 모형 (선 없음)", "19": "에어샤워실 바닥 · 배기 그릴", "20": "에어샤워 팬 상자",
    "21": "바닥판 · 받침 다리", "22": "안쪽 카메라 (모형)", "23": "제어부 (Mega · 파이 · 보드)", "26": "문 안내 LCD1602 ×2", "27": "멀티탭 1개 · 어댑터", "28": "바깥 계단 (떼는 방식)", "29": "정면 (투명 필름 · 조작부)",
    "31": "비상 정지 시연 버튼 (D33)", "31-2": "비상 정지 버튼 모형 (D 안)", "31-3": "비상 정지 버튼 모형 (B 안)", "32": "황색등 (YFROBOT RGBLED) ×2", "33": "황색등 터치 센서 (D37)", "34": "부저 KY-012 (안쪽 뒷벽)",
}


def hull(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    pts = sorted(set((round(x, 3), round(y, 3)) for x, y in pts))
    if len(pts) < 3:
        return pts

    def half(ps: list) -> list:
        h: list = []
        for p in ps:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return half(pts) + half(pts[::-1])


class View:
    """평행 투영 · front = 앞에서 (가로 x) · side = 오른쪽에서 (가로 −z, 왼쪽이 정면)."""

    def __init__(self, side: bool, ox: float, oy: float, u0: float, y1: float, s: float = S) -> None:
        self.side, self.ox, self.oy, self.u0, self.y1, self.s = side, ox, oy, u0, y1, s

    def u(self, p: m.Vec) -> float:
        return -p[2] if self.side else p[0]

    def at(self, p: m.Vec) -> tuple[float, float]:
        return self.ox + (self.u(p) - self.u0) * self.s, self.oy + (self.y1 - p[1]) * self.s

    def draw(self, sh: d.Sheet, objs: list[dict], fade: float = 1) -> None:
        items = []
        for o in objs:
            if o["type"] == "cone":
                continue
            cs = m.corners(o)
            depth = math.fsum(c[0] if self.side else c[2] for c in cs) / 8
            items.append((o["type"] != "zone", depth, o, hull([self.at(c) for c in cs])))
        items.sort(key=lambda t: (t[0], t[1]))
        for solid, _, o, poly in items:
            op = float(o.get("op", 1))
            if not solid:
                sh.poly(poly, o["color"], "#495057", 1.4, min(op * 1.6, 0.5))
            else:
                sh.poly(poly, o["color"], "#343a40", 0.5, (op if o["name"].startswith(("투명 필름", "L1 앞판", "M1 앞판", "T1 앞판")) else max(op, 0.35)) * 0.9 * fade, so=0.6)


def bounds(objs: list[dict], ax: int) -> tuple[float, float]:
    v = [c[ax] for o in objs if o["type"] != "cone" for c in m.corners(o)]
    return min(v), max(v)


def place(sh: d.Sheet, tags: list[tuple[str, float, float]], lim: tuple[float, float, float, float], r: float = 11) -> None:
    """번호를 서로 안 겹치는 가장 가까운 자리에 놓고, 옮긴 번호는 선으로 이음."""
    taken: list[tuple[float, float, float, float]] = []
    jobs = []
    for t, x, y in tags:
        w = max(2 * r, d.tw(t, 13) + 10) / 2 + 2
        cand = [(0.0, x, y)] + [(float(q), x + math.cos(k * math.pi / 12) * q, y + math.sin(k * math.pi / 12) * q) for q in range(8, 150, 6) for k in range(24)]
        for _, cx, cy in cand:
            b = (cx - w, cy - r - 2, cx + w, cy + r + 2)
            if b[0] >= lim[0] and b[2] <= lim[2] and b[1] >= lim[1] and b[3] <= lim[3] and all(b[2] < c[0] or b[0] > c[2] or b[3] < c[1] or b[1] > c[3] for c in taken):
                break
        taken.append(b)
        jobs.append((t, x, y, cx, cy))
    for t, x, y, cx, cy in jobs:
        if math.dist((x, y), (cx, cy)) > r + 2:
            sh.path([(x, y), (cx, cy)], d.INK, 1.3)
            sh.circle(x, y, 3, d.INK)
    for t, _, _, cx, cy in jobs:
        sh.num(cx, cy, t, r)


def dim_h(sh: d.Sheet, x0: float, x1: float, y: float, t: str) -> None:
    sh.path([(x0, y), (x1, y)], d.PINK, 1.3)
    for x in (x0, x1):
        sh.path([(x, y - 5), (x, y + 5)], d.PINK, 1.3)
    sh.text((x0 + x1) / 2, y + 13, t, 13, d.PINK, "middle")


def dim_v(sh: d.Sheet, x: float, y0: float, y1: float, t: str) -> None:
    sh.path([(x, y0), (x, y1)], d.PINK, 1.3)
    for y in (y0, y1):
        sh.path([(x - 5, y), (x + 5, y)], d.PINK, 1.3)
    sh.text(x - 8, (y0 + y1) / 2, t, 13, d.PINK, "end")


def biggest(objs: list[dict], pid: str) -> dict:
    """번호를 붙일 조각 (가장 큰 것 · 책상 위 쟁반과 병보다 상자 안쪽 조각을 먼저)."""
    pick = {"28": "3단", "26": "LCD1602 #2 (나가기", "1": "외기 필터", "19": "바닥판", "29": "조작부 우드락"}
    if pid == "9":
        return m.zone(objs, "가습실 벽")
    if pid == "4-1":
        return m.zone(objs, "제습 통로")
    if pid in pick:
        return m.one(objs, pid, pick[pid])
    return max((o for o in m.by_part(objs, pid) if o["type"] != "cone"), key=lambda o: o["sx"] * o["sy"] * o["sz"])


def draw(doc: dict) -> tuple[d.Sheet, float]:
    objs = m.visible(doc)
    show = [o for o in objs if not m.part_id(o).startswith("S")]
    sh = d.Sheet("상자_전체_도면", 1000, "클린룸 구조와 부품 번호", d.caption(doc["rev"], "단위 cm", "안쪽 치수 (판 두께는 안 그림)", "센서 자리는 센서 그림에 있어요"))
    (x0, x1), (y0, y1), (z0, z1) = (bounds(show, i) for i in range(3))
    top = 150.0
    f = View(False, 146, top, x0, y1)
    sh.head(30, top - 30, "앞에서 본 모습 (정면도)")
    f.draw(sh, show)
    pids = [p for p in NAMES if m.by_part(show, p)]
    miss = {m.part_id(o) for o in show} - set(NAMES) - SKIP
    if miss:
        raise SystemExit(f"번호표에 없는 부품: {sorted(miss)}")
    lim = (120.0, top - 6, 996.0, f.at((0, y0, 0))[1] + 8)
    place(sh, [(p, *f.at(m.center(biggest(show, p)))) for p in pids if p not in SIDE_ONLY] + [("26", *f.at(m.center(m.one(show, "26", "LCD1602 #3"))))], lim)
    base = f.at((0, y0, 0))[1]
    X = lambda x: f.at((x, 0, 0))[0]    # noqa: E731
    Y = lambda y: f.at((0, y, 0))[1]    # noqa: E731
    b, dz, a = m.zone(objs, "B 청정 구역"), m.zone(objs, "D 에어샤워실"), m.zone(objs, "A 상류 챔버")
    dim_h(sh, X(0), X(b["sx"]), base + 20, f"B 청정 구역 {m.f1(b['sx'])}")
    dim_h(sh, X(24), X(38), base + 20, f"D 에어샤워실 {m.f1(dz['sx'])}")
    st = [m.aabb(o) for o in m.by_part(objs, "28")]
    dim_h(sh, X(min(q[0][0] for q in st)), X(max(q[1][0] for q in st)), base + 20, "계단 22")
    xs = X(x0) - 8
    rows = [("A 상류 챔버", *(m.aabb(a)[i][1] for i in (0, 1))), ("P12 Pro 칸", 35, 37.5), ("분배 공간", 30, 35), ("HEPA", 28, 30), ("B 청정 구역", 8, 28), ("C 하부 리턴", 0, 8)]
    for t, lo, hi in rows:
        sh.path([(xs, Y(lo)), (xs, Y(hi))], d.PINK, 1.3)
        for v in (lo, hi):
            sh.path([(xs - 5, Y(v)), (xs + 5, Y(v))], d.PINK, 1.3)
        yy = (Y(lo) + Y(hi)) / 2 + (-6 if t == "P12 Pro 칸" else 6 if t == "HEPA" else 0)
        sh.text(xs - 9, yy, f"{t} {m.f1(hi - lo)}", 13, d.PINK, "end")
    # 오른쪽에서 본 모습
    top2 = base + 120
    s = View(True, 40, top2, -z1, y1)
    sh.head(30, top2 - 48, "오른쪽에서 본 모습 (우측면도 · 바깥문 쪽)")
    sh.text(s.at((0, 0, 10))[0], top2 - 18, "← 정면", 13, d.GRAY)
    sh.text(s.at((0, 0, -10))[0], top2 - 18, "뒤 →", 13, d.GRAY, "end")
    s.draw(sh, show)
    base2 = s.at((0, y0, 0))[1]
    lim2 = (12.0, top2 - 6, s.at((0, 0, z0))[0] + 24, base2 + 8)
    place(sh, [(p, *s.at(m.center(biggest(show, p)))) for p in ("17", "19", "20", "28", "23", "27", "2", "6", "4", "7", "3", "1", "14", "12", "5", "18")] + [("26", *s.at(m.center(m.one(show, "26", "LCD1602 #3"))))], lim2)
    dim_h(sh, s.at((0, 0, 10))[0], s.at((0, 0, -10))[0], base2 + 20, "깊이 20")
    # 번호표
    lx, ly = 590.0, top2 - 48
    sh.head(lx, ly, "번호")
    ly += 32
    for p in pids:
        sh.num(lx + 18, ly, p)
        sh.text(lx + 44, ly, NAMES[p], 15)
        ly += 25.5
    ly += 8
    ly = sh.para(lx, ly, ("24번과 24-2번 선 구멍은 뒷벽에 있어 여기서는 안 보여요.", "24-3번은 앞 배기 그릴 아래의 2 × 1cm 구멍이에요.", "13번과 25번은 비어 있는 번호예요."), 14, d.GRAY)
    return sh, max(base2 + 60, ly + 10)


def main() -> None:
    ap = argparse.ArgumentParser(description="구조 그림")
    ap.add_argument("--out", type=Path, default=d.OUT)
    a = ap.parse_args()
    sh, h = draw(m.load_doc())
    print(sh.save(h, a.out))


if __name__ == "__main__":
    main()
