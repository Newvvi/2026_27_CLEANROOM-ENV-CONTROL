#!/usr/bin/env python3
"""납땜 배치도 2장 → 도면_생성코드/svg/5V3A_서보보드_납땜배치도.svg, 12V5A_팬보드_납땜배치도.svg

만능기판(37열 × 58행, 구멍이 모두 떨어진 종류)의 어느 구멍에 무엇을 꽂고 뒷면에서 무엇을 잇는지 그려요.
회로의 기준은 전기/전원과_배선.md, 핀 번호는 gen_wiring.py의 표예요. 자리는 servo()와 fan()에서만 고쳐요.
구멍은 (열, 행)이에요. 부품 쪽에서 볼 때 왼쪽 위가 (1, 1)이고, 뒷면 그림은 좌우를 뒤집어 그려요.
실행하면 뒷면의 이음을 따라가 회로와 같은지, 떨어져야 할 줄이 붙지 않는지, 부품이 겹치지 않는지 봐요.
실행: python3 도면_생성코드/gen_solder.py [그림을 둘 폴더]   (PNG와 PDF는 make_all.py가 만들어요)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))

import draw as d  # noqa: E402
import gen_wiring as gw  # noqa: E402
import model as m  # noqa: E402

COLS, ROWS = 37, 58
CORNERS = {(1, 1), (COLS, 1), (1, ROWS), (COLS, ROWS)}      # 구멍 대신 고정 구멍이 있는 네 모서리
DATE = "2026-12-29"
R10K = ("#6b3f1d", "#111", "#e07a1f", "#c9a227")      # 저항 4줄 띠: 갈 검 주 금
R330 = ("#e07a1f", "#e07a1f", "#6b3f1d", "#c9a227")   # 주 주 갈 금
NEG, GND, POS, C8, C9, C10 = 5, 6, 7, 8, 9, 10       # 두 보드가 같이 쓰는 열
COL = {"P": "#d02b2b", "N": "#343a40", "S": "#6741d9", "T": "#0b7285", "V": "#d98200"}
CORE = "#e8a13a"       # 눕혀 붙이는 굵은 선의 심
Hole = tuple[int, int]


def line(*pts: Hole) -> list[Hole]:
    """꺾이는 구멍만 적으면 사이 구멍을 채워요."""
    out = [pts[0]]
    for x, y in pts[1:]:
        while out[-1] != (x, y):
            a, b = out[-1]
            assert a == x or b == y, f"비스듬한 줄 {pts}"
            out.append((a + (x > a) - (x < a), b + (y > b) - (y < b)))
    return out


class Board(gw.Wires):
    def setup(self, crop: int, pitch: float, top: float) -> None:
        self.crop, self.p, self.top = crop, pitch, top
        self.w1 = crop * pitch
        self.legs: dict[Hole, tuple[str, str]] = {}      # 구멍 → (부품 다리, 회로의 줄)
        self.runs: list[tuple[str, list[Hole]]] = []     # 뒷면에서 잇는 구멍들
        self.jump: list[tuple[str, Hole, Hole]] = []     # 앞면 점퍼선으로 잇는 이음
        self.bodies: list[tuple[str, float, float, float, float]] = []
        self.bad: list[str] = []
        self.laid: set[Hole] = set()                     # 뒷면에 눕혀 붙이는 굵은 선의 자리

    def at(self, c: float, r: float, back: bool = False) -> tuple[float, float]:
        x = (self.w - 62 - self.w1) + (self.crop - c + 0.5) * self.p if back else 62 + (c - 0.5) * self.p
        return x, self.top + (r - 0.5) * self.p

    def leg(self, h: Hole, name: str, net: str) -> None:
        if h in self.legs or h in CORNERS or not (1 <= h[0] <= COLS and 1 <= h[1] <= ROWS):
            self.bad.append(f"구멍 {h}에 {name}을 꽂을 수 없음")
        self.legs[h] = (name, net)

    def board(self, col_txt: tuple[str, str]) -> None:
        p = self.p
        for back in (False, True):
            x0 = self.at(self.crop if back else 1, 1, back)[0] - p / 2
            self.rect(x0, self.top, self.w1, ROWS * p, "#faf7ee", "none")
            xe = x0 + (0 if back else self.w1)
            xs = x0 + (self.w1 if back else 0)
            self.path([(xe, self.top), (xs, self.top), (xs, self.top + ROWS * p), (xe, self.top + ROWS * p)], d.INK, 2)
            self.path([(xe, self.top), (xe, self.top + ROWS * p)], d.GRAY, 1.2, "5 5")
            self.text(x0 + self.w1 / 2, self.top - 50, "뒷면: 납땜하는 쪽" if back else "앞면: 부품을 꽂는 쪽", 18, d.INK, "middle", 700)
            self.text(x0 + self.w1 / 2, self.top - 30, "책장 넘기듯 뒤집은 모습, 1열이 오른쪽" if back else "1열이 왼쪽", 13.5, d.GRAY, "middle")
            for c in range(1, self.crop + 1):
                for y in (self.top - 9, self.top + ROWS * p + 10):
                    self.text(self.at(c, 1, back)[0], y, str(c), 12, col_txt[0] if c in (NEG,) else COL["P"] if c == POS else d.GRAY, "middle", 700 if c in (NEG, POS) else 400)
            for r in range(1, ROWS + 1):
                self.text(xs + (22 if back else -22), self.at(1, r)[1], str(r), 12, d.INK if r % 5 == 0 else d.GRAY, "middle", 700 if r % 5 == 0 else 400)
                for c in range(1, self.crop + 1):
                    x, y = self.at(c, r, back)
                    if (c, r) in CORNERS:
                        self.circle(x, y, p * 0.42, "#fff", d.INK, 1.5)
                    else:
                        self.circle(x, y, p * 0.30, "#fff", "#b9b3a2", 1.6)

    # ── 부품 (앞면 그림과 다리) ──
    def capacitor(self, r: int, name: str, dia: float = 4) -> None:
        """전해 콘덴서 · 긴 다리 7열(+), 띠 쪽 다리 5열(−), 몸통은 6열 가운데."""
        self.leg((POS, r), f"{name} +", "P")
        self.leg((NEG, r), f"{name} −", "N")
        self.bodies.append((name, GND - dia / 2, r - dia / 2, GND + dia / 2, r + dia / 2))
        R = dia / 2 * self.p
        for back in (False, True):
            x, y = self.at(GND, r, back)
            if back:
                self.raw(f'<circle cx="{d.n1(x)}" cy="{d.n1(y)}" r="{d.n1(R)}" fill="none" stroke="#9aa0a6" stroke-width="1.3" stroke-dasharray="4 4"/>')
            else:
                self.circle(x, y, R, "#dfe7f2", "#33506f", 1.6)
                k = R * 0.62
                h = (R * R - k * k) ** 0.5
                self.raw(f'<path d="M{d.n1(x - k)} {d.n1(y - h)}A{d.n1(R)} {d.n1(R)} 0 0 0 {d.n1(x - k)} {d.n1(y + h)}Z" fill="#7d8790"/>')

    def header(self, r: int, name: str, nets: str, c0: int = GND) -> None:
        """핀 헤더. c0은 1번 핀의 열이고, 6열에서 시작하는 헤더만 1번 핀 옆에 검정 점을 찍어요."""
        n = len(nets)
        for i, k in enumerate(nets):
            self.leg((c0 + i, r), f"{name} {i + 1}번", k if k in "PN" else f"{k}:{name}")
        self.bodies.append((name, c0 - 0.5, r - 0.5, c0 + n - 0.5, r + 0.5))
        p = self.p
        x, y = self.at(c0, r)
        self.rect(x - p * 0.5, y - p * 0.5, n * p, p, "#2b2f33", "#000", 1, 2)
        if c0 == GND:
            self.circle(x - p * 0.68, y, p * 0.15, "#000")
        x, y = self.at(c0 + n - 1, r, True)
        self.rect(x - p * 0.5, y - p * 0.5, n * p, p, "none", "#9aa0a6", 1.3, 2, "4 4")

    def resistor(self, a: Hole, b: Hole, name: str, na: str, nb: str, bands: tuple[str, ...] = R10K) -> None:
        self.leg(a, f"{name} 왼쪽", na)
        self.leg(b, f"{name} 오른쪽", nb)
        self.bodies.append((name, a[0] + 0.7, a[1] - 0.45, b[0] - 0.7, a[1] + 0.45))
        p = self.p
        (x0, y), (x1, _) = self.at(*a), self.at(*b)
        self.path([(x0, y), (x1, y)], "#7a7f85", 2.4)
        self.rect(x0 + p * 0.75, y - p * 0.42, x1 - x0 - p * 1.5, p * 0.84, "#e8d3a6", "#8a6a2a", 1.3, 4)
        for i, c in enumerate(bands):
            self.rect(x0 + p * (1.05 + i * 0.48), y - p * 0.42, p * 0.2, p * 0.84, c, "none")
        (x0, y), (x1, _) = self.at(*a, True), self.at(*b, True)
        self.rect(min(x0, x1) + p * 0.75, y - p * 0.42, abs(x1 - x0) - p * 1.5, p * 0.84, "none", "#9aa0a6", 1.3, 4, "4 4")

    def pins(self) -> None:      # noqa: D102  (앞면 구멍에 보이는 다리)
        for (c, r), (name, net) in self.legs.items():
            if (c, r) in self.laid:         # 뒷면에 눕혀 붙이는 선은 앞면에 안 보여요
                continue
            x, y = self.at(c, r)
            self.circle(x, y, self.p * 0.24, COL[net[0]], "#fff", 1.4)

    # ── 뒷면 ──
    def run(self, kind: str, *pts: Hole, w: float = 6) -> None:
        hs = line(*pts)
        self.runs.append((kind, hs))
        self.path([self.at(*h, True) for h in pts], COL[kind], w)
        for h in hs:
            self.circle(*self.at(*h, True), self.p * 0.33, COL[kind])

    def feed(self, kind: str, c: int, r0: int, r1: int, edge: int, name: str, via: int = 0) -> None:
        """기판 위(edge −1)나 아래(1) 끝을 넘어와 뒷면 줄 위에 눕혀 붙이는 굵은 선. via는 피복이 비켜 지나가는 열."""
        h = (c, r0 if edge < 0 else r1)
        self.leg(h, name, kind)
        self.laid.add(h)
        x, a = self.at(c, r0, True)
        b = self.at(c, r1, True)[1]
        p = self.p
        e = self.top - 20 if edge < 0 else self.top + ROWS * p + 22
        near, far = (a, b) if edge < 0 else (b, a)
        xv = self.at(via, r0, True)[0] if via else x
        self.path([(xv, e), (xv, near + edge * p), (x, near)] if via else [(x, e), (x, near)],
                  COL[kind], p * 0.62)
        ny = self.top - 9 if edge < 0 else self.top + ROWS * p + 10          # 선에 가린 열 번호를 선 위에 다시 적어요
        self.raw(f'<text x="{d.n1(xv)}" y="{d.n1(ny + 4.3)}" text-anchor="middle" font-size="12" font-weight="700" fill="#fff">{via or c}</text>')
        self.path([(x, near + edge * p * 0.3), (x, far - edge * p * 0.3)], CORE, p * 0.36)

    def lead(self, kind: str, h: Hole, name: str, net: str) -> None:
        """앞면에서 꽂아 오른쪽으로 나가는 신호 선."""
        self.leg(h, name, net)
        x, y = self.at(*h)
        self.path([(x, y), (62 + self.w1 + 8, y)], COL[kind], 4)

    def jumper(self, kind: str, h: Hole) -> None:
        """헤더 핀에 위에서 끼워 오른쪽으로 나가는 암 점퍼선 (납땜하지 않아서 다리로 세지 않아요)."""
        x, y = self.at(*h)
        p = self.p
        self.path([(x, y), (62 + self.w1 + 8, y)], COL[kind], 4)
        self.rect(x - p * 0.42, y - p * 0.42, p * 0.84, p * 0.84, "#fff", COL[kind], 2.4, 2)

    def bridge(self, kind: str, a: Hole, b: Hole) -> None:
        """앞면의 두 수 핀을 암-암 점퍼선 1개로 잇는 이음 (납땜하지 않아서 빼면 갈라져요)."""
        self.jump.append((kind, a, b))
        ends, p = (self.at(*a), self.at(*b)), self.p
        self.path(ends, "#fff", 8)
        self.path(ends, COL[kind], 4)
        for x, y in ends:
            self.rect(x - p * 0.42, y - p * 0.42, p * 0.84, p * 0.84, "#fff", COL[kind], 2.4, 2)

    def pin(self, h: Hole, name: str, net: str) -> None:
        """앞면에 세우는 수 핀 1개."""
        self.leg(h, name, net)
        self.bodies.append((name, h[0] - 0.5, h[1] - 0.5, h[0] + 0.5, h[1] + 0.5))

    def tag(self, r: float, t: str, sub: str = "", col: str = d.INK, both: bool = True) -> None:
        x = self.w / 2
        y = self.at(1, r)[1]
        if sub:
            self.text(x, y - 8, t, 14, col, "middle", 700)
            self.text(x, y + 9, sub, 12.5, d.GRAY, "middle")
        else:
            self.text(x, y, t, 14, col, "middle", 700)

    # ── 확인 ──
    def verify(self, want: dict[str, set[str]]) -> list[str]:
        """뒷면 이음을 따라간 묶음이 회로(want: 줄 이름 → 다리 이름들)와 같은지."""
        up: dict[Hole, Hole] = {}

        def root(h: Hole) -> Hole:
            up.setdefault(h, h)
            while up[h] != h:
                h = up[h]
            return h
        owner: dict[Hole, str] = {}
        for h, (_, net) in self.legs.items():
            root(h)
            owner[h] = net
        for _, hs in self.runs:
            for a, b in zip(hs, hs[1:]):
                up[root(a)] = root(b)
        for _, a, b in self.jump:
            up[root(a)] = root(b)
        out = list(self.bad)
        out += [f"모서리 {h}에 줄이 지나감" for h in up if h in CORNERS]
        groups: dict[Hole, set[str]] = {}
        for h, (name, _) in self.legs.items():
            groups.setdefault(root(h), set()).add(name)
        got = {frozenset(g) for g in groups.values()}
        for net, names in want.items():
            if frozenset(names) not in got:
                near = max(got, key=lambda g: len(g & names))
                out.append(f"{net}: 회로와 다름. 빠짐 {sorted(names - near)}, 더 붙음 {sorted(near - names)}")
        out += [f"회로에 없는 묶음 {sorted(g)}" for g in got if g not in {frozenset(n) for n in want.values()}]
        for i, a in enumerate(self.bodies):
            for b in self.bodies[i + 1:]:
                if min(a[3], b[3]) - max(a[1], b[1]) > 0.01 and min(a[4], b[4]) - max(a[2], b[2]) > 0.01:
                    out.append(f"부품이 겹침: {a[0]}, {b[0]}")
        # 나란한 두 구멍이 서로 다른 줄인 곳 → 헤더 핀 사이와 7·8열만 있어야 해요
        self.tight = sorted({tuple(sorted((h, k))) for h in up for k in ((h[0] + 1, h[1]), (h[0], h[1] + 1)) if k in up and root(h) != root(k)})
        return out


LEGEND = "헤더 왼쪽 작은 검정 점 = 사인펜 표시 · 뒷면의 색 줄 = 납으로 잇는 자리 · 주황 = 눕혀 붙이는 선의 심 · 회색 점선 = 앞면 부품"


def servo(rev: dict) -> tuple[Board, float]:
    s = Board("5V3A_서보보드_납땜배치도", 1000, "서보 보드 납땜 배치도 (만능기판 #1)", d.caption(rev, "37열 × 58행, 멀티탭 4번 5V 3A 어댑터, SG90 5개, SF006C 2개"))
    s.setup(14, 22, 196)
    s.text(30, 100, "앞면 왼쪽 위가 1열 1행이에요. 15열부터 37열까지는 비어서 그리지 않았어요. 색 구멍만 써요.", 14.5)
    s.board((COL["N"], ""))
    caps = tuple((8 + 5 * i, f"470µF 25V {n}") for i, n in enumerate("①②③④"))
    heads = [(28 + 4 * i, *h) for i, h in enumerate(gw.SERVOS)]
    SHARE = 57                  # 다른 보드와 −를 나누는 5핀 헤더 (1~5열)
    # 뒷면
    s.run("N", (NEG, 2), (NEG, 57), w=9)
    s.run("P", (POS, 2), (POS, 52), w=9)
    s.run("N", (1, SHARE), (NEG, SHARE))
    for r, *_ in heads:
        s.run("N", (NEG, r), (GND, r))
        s.run("S", (C8, r), (C10, r))
    s.feed("P", POS, 2, 5, -1, "어댑터 +")
    s.feed("N", NEG, 2, 5, -1, "어댑터 −")
    for r, n in caps:
        s.capacitor(r, n)
        s.tag(r, n[:-2], "띠 5열, 긴 다리 7열")
    for r, h, pin, lab in heads:
        s.header(r, h, "NPSSS")
        s.tag(r, f"{h} {lab.replace('|', ' ')} → {pin}", "", COL["S"])
    s.header(SHARE, "공통 GND 핀", "NNNNN", 1)
    s.pins()
    for r, *_ in heads:
        s.jumper("S", (C9, r))
    s.tag(2.6, "어댑터 두 선", "뒷면 2~5행에 눕혀요")
    s.tag(56.6, "공통 GND 핀 5개", "57행 1~5열, 1개 → 팬 보드 핀 2")
    y = s.top + ROWS * s.p + 44
    s.text(500, y, LEGEND, 13.5, d.GRAY, "middle")
    want = {"5V 줄": {"어댑터 +"} | {f"{n} +" for _, n in caps} | {f"{h} 2번" for _, h, *_ in heads},
            "GND 줄": {"어댑터 −"} | {f"공통 GND 핀 {i}번" for i in range(1, 6)} | {f"{n} −" for _, n in caps} | {f"{h} 1번" for _, h, *_ in heads},
            **{f"{h} 신호": {f"{h} {n}번" for n in (3, 4, 5)} for _, h, *_ in heads}}
    s.small += s.verify(want)

    y += 30
    y = s.table(y, "+ 쪽: 5V 줄 = 7열 2~52행", COL["P"], ("무엇을", "어느 구멍", "어떻게"), (88, 400, 640), [
        ("COK-2310에 꽂는 USB-A 케이블의 빨강 선", "7열 2~5행 (뒷면)", "심을 1cm 벗겨 줄 위에 눕혀 납땜"),
        ("470µF 25V 콘덴서 4개의 긴 다리 (+)", "7열 8, 13, 18, 23행", "앞면에서 꽂음"),
        ("H1~H7 헤더의 2번 핀 (서보 빨강, 5V)", "7열 28, 32, 36, 40, 44, 48, 52행", "앞면에서 꽂음"),
        ("뒷면 이음", "7열 2행부터 52행까지", "얇은 선의 심 1가닥에 납을 덮음")], "+")
    y = s.table(y, "− 쪽: GND 줄 = 5열 2~57행", COL["N"], ("무엇을", "어느 구멍", "어떻게"), (88, 400, 640), [
        ("COK-2310에 꽂는 USB-A 케이블의 검정 선", "5열 2~5행 (뒷면)", "심을 1cm 벗겨 줄 위에 눕혀 납땜"),
        ("470µF 25V 콘덴서 4개의 회색 띠 쪽 다리 (−)", "5열 8, 13, 18, 23행", "앞면에서 꽂음"),
        ("H1~H7 헤더의 검정 점 핀 (서보 갈색, GND)", "6열 28, 32, 36, 40, 44, 48, 52행", "같은 행의 5열과 6열을 납으로 이음"),
        ("공통 GND 핀 (5핀 헤더)", "57행 1, 2, 3, 4, 5열", "앞면에서 꽂고 뒷면에서 5개를 이음"),
        ("팬 보드 공통 GND 핀 2로 가는 암-암 점퍼선", "57행 핀 5개 중 아무 1개", "앞면에서 끼움 (납땜 없음)"),
        ("뒷면 이음", "5열 2행부터 57행까지", "심 1가닥에 납을 덮음")], "−")
    y = s.table(y, "신호: 쉴드 S 핀 → 암-암 점퍼선 → 헤더 9열 핀 → 8열 핀 → 서보 주황", COL["S"], ("헤더", "서보 플러그 (앞면)", "점퍼선 (앞면)", "쉴드 핀", "뒷면"), (88, 300, 500, 660, 790), [
        (f"{h} {lab.replace('|', ' ')}", f"6, 7, 8열 {r}행", f"9열 {r}행", f"*{pin} S", "8, 9, 10열을 이음") for r, h, pin, lab in heads], "")
    y = steps(s, y, "납땜 순서", (
        "기판 앞면에 '앞', 뒷면에 '뒤'라고 적고, 앞면 왼쪽 위에 1열 1행을 표시해요.",
        "핀 헤더를 5핀씩 8개로 잘라요. 7개는 6~10열에 꽂아 납땜하고, 6열 핀 옆에 검정 점을 찍어요.",
        "남은 1개는 57행 1~5열에 꽂아 납땜해요. 앞면에 GND라고 적어요.",
        "콘덴서 4개를 꽂아요. 회색 띠가 모두 5열 쪽인지 보고 납땜한 뒤 다리를 잘라요.",
        "뒷면 5열을 2행부터 57행까지 심을 대고 납으로 이어요. 헤더마다 5열과 6열, 57행의 1~5열도 이어요.",
        "뒷면 7열을 2행부터 52행까지 같은 방법으로 이어요. 6열과 8열로 납이 넘어가지 않게 해요.",
        "헤더마다 8, 9, 10열을 납으로 이어요. 7열(5V)과 8열(신호) 사이에는 납이 없어야 해요.",
        "USB-A 케이블을 COK-2310에 꽂아 빨강이 +인지 재고, 뽑은 뒤 빨강을 7열, 검정을 5열의 2~5행에 붙여요.",
        "USB-A 케이블은 1열 1행 모서리 구멍에 케이블타이로 묶어 당겨도 빠지지 않게 해요."))
    y = steps(s, y, "전원 넣기 전에 멀티미터로 재기", (
        "삐 소리 모드: 5열과 7열 사이는 울리지 않아야 해요. 콘덴서 때문에 처음 잠깐 울리는 것은 괜찮아요.",
        "7열 2행에서 헤더 7개의 2번 핀, 5열 2행에서 헤더 7개의 검정 점 핀은 모두 울려야 해요.",
        "7열 2행과 7열 52행은 빨강 선을 살짝 흔드는 동안에도 계속 울려야 해요.",
        "57행 핀 5개는 H1의 검정 점 핀과 울리고, 7열과는 계속 울리지 않아야 해요.",
        "헤더 7개 모두 7열 핀과 8열 핀 사이가 울리지 않아야 해요. 붙어 있으면 5V가 메가 핀으로 들어가 고장 나요.",
        "헤더마다 8, 9, 10열 핀끼리는 울리고, 검정 점 핀과는 울리지 않아야 해요.",
        "서보와 점퍼선을 모두 뺀 채 켜고, 빨간 봉은 2번 핀(7열), 검은 봉은 검정 점 핀에 대요. 4.75~5.5V면 돼요.",
        "그대로 재면서 빨강 선을 살짝 흔들어요. 값이 뚝 떨어지면 끄고, 7열 2~5행 납땜을 다시 녹여요.",
        "숫자 앞에 −가 나오면 +와 −가 바뀐 것이니 바로 꺼요. 맞으면 끄고 서보를 1개씩 꽂아 가며 켜요."))
    s.head(30, y + 12, "알아 둘 것", 18)
    y = s.dots(34, y + 42, (
        "헤더 핀 5개는 왼쪽부터 GND, 5V, 신호, 신호, 신호예요. 서보 플러그가 왼쪽 3개, 점퍼선이 9열을 써요.",
        "9열에 점퍼선을 먼저 끼우면 서보 플러그가 한 칸 밀려 꽂히지 않아요. 10열 핀은 비워 둬요.",
        "57행 핀 1개는 팬 보드의 공통 GND 핀 2와 이어요. 나머지 4개는 보드를 더 쓸 때 G를 꽂는 자리예요.",
        "5열 54~56행에 붙인 얇은 검정 선은 이제 안 써요. 이미 붙였으면 끝을 절연 테이프로 감아 둬요.",
        "쉴드의 V끼리는 잇지 않아요. H1~H7의 신호선은 하나마다 한 보드에만 꽂아요.",
        "납땜 뒤 5열과 7열 사이가 0.4V로 나온 적이 있어요. + 쪽 납땜을 고친 뒤 정상이었어요 (12/24 실측).",
        "이 5V는 SG90과 SF006C에만 써요. 메가 쉴드의 V, 라즈베리파이, 센서에는 잇지 않아요.",
        "전류가 가장 많이 지나는 곳은 5열과 7열의 2~28행이에요 (최대 3A). 납을 빈틈없이 두껍게 덮어요.",
        "7열에는 굵은 16AWG 심을 대지 않아요. 헤더 핀 옆을 지날 때 6열이나 8열에 닿을 수 있어요.",
        "가정한 값: 구멍 간격 2.54mm, 콘덴서 지름 10mm, 다리 간격 5mm(2칸). 다리가 좁으면 벌려서 꽂아요.",
        "콘덴서는 5칸(12.7mm) 간격이라 지름 12mm까지 들어가요 (계산)."), 14.5)
    return s, y + 8


def fan_pins(rev: dict) -> dict[str, str]:
    """gen_wiring.py의 팬 보드 신호 표에서 "F1 PWM" → "D11"."""
    out = {}
    for r in gw.fanboard(rev)[0].allrows:
        f, k, pin = re.search(r"\((F\d)\)", r[0]), re.search(r"PWM|TACH", r[1]), gw.shield(r[2]) if len(r) > 3 else []
        if f and k and pin:
            out[f"{f[1]} {k[0]}"] = pin[0]
    return out


def fan(rev: dict) -> tuple[Board, float]:
    s = Board("12V5A_팬보드_납땜배치도", 1000, "팬 보드 납땜 배치도 (만능기판 #2)", d.caption(rev, "37열 × 58행, 멀티탭 3번 12V 5A 어댑터, P12 Pro 3개와 가습실 팬"))
    s.setup(18, 18.5, 196)
    s.text(30, 100, "앞면 왼쪽 위가 1열 1행이에요. 19열부터 37열까지는 비어서 그리지 않았어요. 색 구멍만 써요.", 14.5)
    s.board((COL["N"], ""))
    pin = fan_pins(rev)
    heads = ((14, "F1", "챔버 P12 Pro #1"), (24, "F2", "챔버 P12 Pro #2"), (34, "F3", "에어샤워 P12 Pro"))
    LINE = 17                   # 풀업 5V 줄
    SHARE = 44                  # 공통 GND 핀 4개 (1~4열)
    JOIN = 11                   # F1, F2의 속도 선을 앞면에서 잇는 수 핀의 열
    s.run("N", (NEG, 2), (NEG, 57), w=8)
    s.run("P", (POS, 2), (POS, 57), w=8)
    s.run("N", (1, SHARE), (NEG, SHARE), w=8)
    s.run("V", (LINE, 18), (LINE, 40), w=5)
    for r, f, _ in heads:
        s.run("N", (NEG, r), (GND, r))
        s.run("T", (C8, r), (C8, r + 2), (10, r + 2), (10, r + 4), w=5)
        s.run("T", (14, r + 2), (15, r + 2), w=5)
        s.run("V", (14, r + 4), (LINE, r + 4), w=5)
        s.run("S", (C9, r), (12 if f == "F1" else 11, r), w=5)
    s.feed("P", POS, 2, 5, -1, "퓨즈 홀더 선")
    s.feed("N", NEG, 2, 5, -1, "어댑터 −")
    s.feed("P", POS, 54, 57, 1, "가습실 팬 PCT-213 선")
    s.feed("N", NEG, 54, 57, 1, "AOD4184 #3 ③ 선")
    s.capacitor(9, "470µF 35V")
    for r, f, x in ((14, "F1", 12), (34, "F3", 11)):      # 속도 선 보호 330Ω
        s.resistor((x, r), (x + 4, r), f"{f} 보호 330Ω", f"S:{f}", f"S:{f} 쉴드", R330)
        s.run("S", (x + 4, r), (x + 4, r - 1), w=5)
        s.lead("S", (x + 4, r - 1), f"쉴드 {pin[f + ' PWM']} S", f"S:{f} 쉴드")
    s.lead("V", (LINE, 40), "쉴드 D18 V", "V")
    for r, f, who in heads:
        s.lead("T", (15, r + 2), f"쉴드 {pin[f + ' TACH']} S", f"T:{f} 쉴드")
        s.header(r, f, "NPTS")
        s.resistor((10, r + 2), (14, r + 2), f"{f} 직렬 10kΩ", f"T:{f}", f"T:{f} 쉴드")
        s.resistor((10, r + 4), (14, r + 4), f"{f} 풀업 10kΩ", f"T:{f}", "V")
        s.tag(r - 1.6, f"{f} {who}")
        s.tag(r, f"330Ω → {pin[f + ' PWM']} (속도)" if f != "F2" else "점퍼선으로 F1과 이음", "", COL["S"])
        s.tag(r + 2, f"직렬 10kΩ → {pin[f + ' TACH']}", "", COL["T"])
        s.tag(r + 4, "풀업 10kΩ → 17열 줄", "", COL["V"])
        if f != "F3":
            s.pin((JOIN, r), f"{f} 점퍼 핀", f"S:{f}")
    s.header(SHARE, "공통 GND 핀", "NNNN", 1)
    s.pins()
    s.bridge("S", (JOIN, 14), (JOIN, 24))
    s.tag(20.6, "F1↔F2 암-암 점퍼선", "앞면 11열 14행 ↔ 24행", COL["S"])
    s.tag(2.4, "퓨즈 홀더 선, 어댑터 −", "뒷면 2~5행에 눕혀요")
    s.tag(4, "7열 홀더 선(+), 5열 어댑터(−)")
    s.tag(9, "470µF 35V", "띠 5열, 긴 다리 7열")
    s.tag(40, "풀업 줄 → D18의 V (5V)", "", COL["V"])
    s.tag(43, "공통 GND 핀 4개", "44행 1~4열")
    for i, t in enumerate(("1 → 쉴드 D13의 G", "2 → 서보 보드 57행 핀", "3 → 센서 레일 −, 4 비움")):
        s.tag(44.4 + i, t)
    s.tag(48.2, "+12V 줄, − 줄은 57행까지", "F3(34행)에서 끊지 않아요")
    s.tag(54.2, "여기서 가습실 팬으로 갈라짐", "뒷면 54~57행, 16AWG 2개")
    s.tag(55.8, "7열 파랑 → PCT-213", "", COL["P"])
    s.tag(56.9, "5열 검정 → AOD4184 #3 ③")
    y = s.top + ROWS * s.p + 44
    s.text(500, y, LEGEND, 13, d.GRAY, "middle")
    fs = [f for _, f, _ in heads]
    want = {"+12V 줄": {"퓨즈 홀더 선", "470µF 35V +", "가습실 팬 PCT-213 선"} | {f"{f} 2번" for f in fs},
            "− 줄": {"어댑터 −", "470µF 35V −", "AOD4184 #3 ③ 선"} | {f"공통 GND 핀 {i}번" for i in range(1, 5)} | {f"{f} 1번" for f in fs},
            "풀업 5V 줄": {"쉴드 D18 V"} | {f"{f} 풀업 10kΩ 오른쪽" for f in fs},
            **{f"{f} 회전수": {f"{f} 3번", f"{f} 직렬 10kΩ 왼쪽", f"{f} 풀업 10kΩ 왼쪽"} for f in fs},
            **{f"{f} 회전수 출력": {f"{f} 직렬 10kΩ 오른쪽", f"쉴드 {pin[f + ' TACH']} S"} for f in fs}}
    for f in fs:
        want.setdefault(pin[f"{f} PWM"], {f"{'F1' if f == 'F2' else f} 보호 330Ω 왼쪽"}).add(f"{f} 4번")
    for f in ("F1", "F3"):
        want[f"{f} 속도 출력"] = {f"{f} 보호 330Ω 오른쪽", f"쉴드 {pin[f + ' PWM']} S"}
    want[pin["F1 PWM"]] |= {"F1 점퍼 핀", "F2 점퍼 핀"}
    s.small += s.verify(want)

    y += 30
    y = s.table(y, "+ 쪽: +12V 줄 = 7열 2~57행", COL["P"], ("무엇을", "어느 구멍", "어떻게"), (88, 400, 640), [
        ("DC 암-탈피선 + (점선 무늬) → 퓨즈 홀더 선 1", "PCT-212 (+) 구멍 1 → 구멍 2", "납땜 없이 1.2cm 벗겨 꽂음"),
        ("방수 퓨즈 홀더 선 2 (홀더에 달린 16AWG)", "7열 2~5행 (뒷면)", "심을 1cm 벗겨 줄 위에 눕혀 납땜"),
        ("470µF 35V 콘덴서의 긴 다리 (+)", "7열 9행", "앞면에서 꽂음"),
        ("F1, F2, F3 헤더의 2번 핀 (+12V)", "7열 14행, 24행, 34행", "앞면에서 꽂음"),
        ("뒷면 이음", "7열 2행부터 57행까지 한 줄", "심 1가닥에 납을 덮음, 중간에 끊지 않음"),
        ("가습실 팬 +: 16AWG 파랑 → PCT-213", "7열 줄의 아래 끝 54~57행 (뒷면)", "심을 1cm 벗겨 줄 위에 눕혀 납땜")], "+")
    y = s.table(y, "− 쪽: − 줄 = 5열 2~57행", COL["N"], ("무엇을", "어느 구멍", "어떻게"), (88, 400, 640), [
        ("DC 암-탈피선 − (글씨가 적힌 선) → 검정 선", "PCT-212 (−) 구멍 1 → 구멍 2", "납땜 없이 1.2cm 벗겨 꽂음"),
        ("PCT-212 (−) 구멍 2의 검정 선", "5열 2~5행 (뒷면)", "심을 1cm 벗겨 줄 위에 눕혀 납땜"),
        ("470µF 35V 콘덴서의 회색 띠 쪽 다리 (−)", "5열 9행", "앞면에서 꽂음"),
        ("F1, F2, F3 헤더의 1번 핀 (GND, 검정 점)", "6열 14행, 24행, 34행", "같은 행의 5열과 6열을 납으로 이음"),
        ("공통 GND 핀 (4핀 헤더)", "44행 1, 2, 3, 4열", "앞면에서 꽂고 뒷면에서 1~5열을 이음"),
        ("뒷면 이음", "5열 2행부터 57행까지 한 줄", "심 1가닥에 납을 덮음, 중간에 끊지 않음"),
        ("가습실 팬 −: 16AWG 검정 → AOD4184 #3 ③", "5열 줄의 아래 끝 54~57행 (뒷면)", "심을 1cm 벗겨 줄 위에 눕혀 납땜")], "−")
    y = fan_path(s, y)
    y = s.table(y, "가습실 팬: 선 2개는 함께 납땜하고, AOD4184 #3 도통 확인 뒤에 연결", COL["V"], ("무엇", "납땜하는 날", "AOD4184 #3 도통 확인 뒤"), (88, 330, 590), [
        ("+ 쪽: 16AWG 파랑의 다른 끝", "PCT-213 구멍 1에 꽂고 레버를 닫음", "그대로 둠"),
        ("+ 쪽: PCT-213 구멍 2, 3", "비워 두고 레버를 닫음", "2 = 팬 빨간 선, 3 = 파랑 16AWG → AOD4184 #3 ①"),
        ("− 쪽: 16AWG 검정의 다른 끝", "절연 테이프로 감아 둠", "AOD4184 #3 ③ (−)에 이 선만"),
        ("− 쪽: 팬 검은 선", "아직 잇지 않음", "AOD4184 #3 ② (LOAD)"),
        ("+ 쪽: 1N4007의 은색 띠 쪽 다리", "아직 달지 않음", "AOD4184 #3 ① (+), 파랑 16AWG와 함께"),
        ("− 쪽: 1N4007의 띠 없는 쪽 다리", "아직 달지 않음", "AOD4184 #3 ② (LOAD), 팬 검은 선과 함께")], "")
    y = s.table(y, "회전수(TACH)와 속도(PWM)", COL["S"], ("무엇을", "F1", "F2", "F3"), (88, 420, 610, 800), [
        ("헤더 3번 핀 (회전수)", *(f"8열 {r}행" for r, *_ in heads)),
        ("뒷면 이음: 3번 핀 → 두 저항의 왼쪽", *(f"8열 {r}~{r + 2}행,|8~10열 {r + 2}행,|10열 {r + 2}~{r + 4}행" for r, *_ in heads)),
        ("직렬 10kΩ의 두 다리", *(f"10열, 14열 {r + 2}행" for r, *_ in heads)),
        ("회전수 선이 나가는 구멍 → 쉴드", *(f"15열 {r + 2}행 → *{pin[f + ' TACH']} S".replace("*", "") for r, f, _ in heads)),
        ("풀업 10kΩ의 두 다리", *(f"10열, 14열 {r + 4}행" for r, *_ in heads)),
        ("풀업 오른쪽 → 풀업 줄 (17열 18~40행)", *(f"14~17열 {r + 4}행을 이음" for r, *_ in heads)),
        ("헤더 4번 핀 (속도)", *(f"9열 {r}행" for r, *_ in heads)),
        ("뒷면 이음: 4번 핀 → 330Ω의 왼쪽", "9~12열 14행", "9~11열 24행", "9~11열 34행"),
        ("앞면 이음: 수 핀 2개 + 암-암 점퍼선 1개", "11열 14행 핀", "11열 24행 핀", "없음"),
        ("330Ω의 두 다리", "12열, 16열 14행", "F1과 같은 저항", "11열, 15열 34행"),
        ("속도 선이 나가는 구멍 → 쉴드", f"16열 13행 → {pin['F1 PWM']} S", "F1과 같은 선", f"15열 33행 → {pin['F3 PWM']} S"),
        ("풀업 줄 → 쉴드 D18의 V (5V)", "17열 40행의 선 1개", "F1과 같은 선", "F1과 같은 선")], "")
    y = steps(s, y, "납땜 순서", (
        "기판 앞면에 '앞', 뒷면에 '뒤'라고 적고, 앞면 왼쪽 위에 1열 1행을 표시해요.",
        "10kΩ 6개를 꽂아 납땜해요. 헤더마다 위가 직렬(16, 26, 36행), 아래가 풀업(18, 28, 38행)이에요.",
        "330Ω 2개를 14행(12열, 16열)과 34행(11열, 15열)에 꽂아 납땜해요. 10kΩ과 바뀌지 않게 멀티미터로 재고 꽂아요.",
        "핀 헤더를 4핀씩 3개로 잘라 F1~F3 자리에 납땜해요. 6열 핀(1번) 옆에 검정 점을 찍어요.",
        "수 핀 1개짜리 2개를 11열 14행과 24행에, 4핀짜리 1개를 44행 1~4열에 꽂아 납땜해요. 44행 옆에 GND라고 적어요.",
        "콘덴서를 9행에 꽂아요. 회색 띠가 5열 쪽인지 보고 납땜해요.",
        "뒷면 5열을 2~57행까지 심을 대고 이어요. 헤더 행은 5열과 6열, 44행은 1~5열도 이어요.",
        "뒷면 7열을 2~57행까지 이어요. 옆의 8열은 회전수 자리라 납이 넘어가면 안 돼요.",
        "회전수, 풀업 줄, 속도 순서로 뒷면을 이어요. 속도는 14행 9~12열, 24행과 34행 9~11열이에요.",
        "얇은 신호선 6개를 앞면에서 꽂아 납땜해요 (D11, D12, D18, D19, D2의 S와 D18의 V).",
        "가습실 팬 선 2개를 54~57행에 붙여요 (7열 파랑, 5열 검정).",
        "파랑의 다른 끝은 PCT-213에 꽂고 레버를 닫아요. 검정의 다른 끝은 절연 테이프로 감아요.",
        "방수 퓨즈 홀더의 고리 선 가운데를 잘라요. 선 2를 7열 2~5행에, 검정 선을 5열 2~5행에 붙여요.",
        "PCT-212 1개로 점선 무늬 선(+)과 퓨즈 홀더 선 1을, 다른 1개로 글씨가 적힌 선(−)과 검정 선을 이어요.",
        "PCT-212에 꽂을 끝에 납이 묻었으면 잘라 내고 새로 벗겨요. 기판 쪽 입력 선 2개는 1열 1행 모서리 구멍에 케이블타이로 묶어요.",
        "암-암 점퍼선 1개로 11열 14행 핀과 24행 핀을 앞면에서 이어요."))
    y = steps(s, y, "전원 넣기 전에 멀티미터로 재기 (쉴드와 팬은 빼 둔 채)", (
        "삐 소리 모드: 5열과 7열 사이는 울리지 않아야 해요. 콘덴서 때문에 처음 잠깐 울리는 것은 괜찮아요.",
        "7열 2행은 헤더 2번 핀 3개와 7열 57행, 5열 2행은 헤더 1번 핀 3개와 5열 57행이 모두 울려야 해요.",
        "헤더마다 2번과 3번, 3번과 4번, 1번과 3번 핀 사이는 울리지 않아야 해요.",
        "저항 모드: 헤더 3번과 그 회전수 선 끝, 헤더 3번과 풀업 줄 선 끝이 각각 약 10kΩ이에요.",
        "공통 GND 핀 4개는 5열과 울리고, 7열과는 울리지 않아야 해요.",
        "저항 모드: F1과 F2의 4번과 D11 선 끝, F3의 4번과 D12 선 끝이 각각 약 330Ω이에요. 0에 가까우면 저항이 빠진 거예요.",
        "7열과 17열(풀업 줄) 사이는 울리지 않아야 해요. 붙으면 12V가 Mega로 가요.",
        "위가 모두 맞으면 회색 2A 퓨즈를 끼우고 켜요. 끊기면 합선부터 다시 재고, 합선이 없으면 3A로 바꿔요.",
        "빨간 봉은 헤더 2번, 검은 봉은 1번에 대요. +11.4~12.6V여야 해요. −가 나오면 바로 꺼요.",
        "헤더 3번, 4번과 신호선 끝에는 12V가 나오면 안 돼요. 맞으면 끄고 쉴드에 꽂은 뒤 팬을 1개씩 꽂아요."))
    s.head(30, y + 12, "알아 둘 것", 18)
    y = s.dots(34, y + 42, (
        "P12 Pro 플러그의 튀어나온 줄(가이드)은 1~3번 쪽이고 4번은 바깥이에요. 검정 점이 1번이에요.",
        "전류가 가장 많이 지나는 곳은 5열과 7열의 2~14행이에요 (약 1.4A, 계산). 납을 빈틈없이 덮어요.",
        "풀업 줄은 쉴드 D18의 V(5V)에만 꽂아요. +12V에 이으면 Mega 핀이 망가져요.",
        "PCT-213은 기판에 납땜하지 않아요. 제어부 바닥에 양면테이프로 붙이고, 들어가는 선을 옆에 케이블타이로 묶어요.",
        "PCT-212와 PCT-213에 꽂는 선은 1.2cm 벗겨 끝까지 넣어요. 맨 구리가 안 보이고, 당겨도 안 빠져야 해요.",
        "P12 Pro 3개는 가습실 팬 없이도 켤 수 있어요. 이때 검정 끝은 테이프로 감은 채, 파랑 끝은 PCT-213에 꽂은 채 둬요.",
        "얇은 선은 학교의 빨강, 검정, 흰색 3가닥 선이에요. 신호선과 뒷면 줄(5열, 7열)에 대는 심에 써요.",
        "F1과 F2를 따로 돌리려면 11열 점퍼선을 빼고, F2에 330Ω 1개와 신호선 1개를 더 달고 코드도 고쳐요.",
        "공통 GND 핀에는 12V 10A 어댑터 2개의 −를 잇지 않아요. 신호의 기준만 맞추는 자리예요.",
        "콘덴서는 꼭 35V짜리를 써요. 남은 560µF 16V 콘덴서는 여기에 쓰면 터질 수 있어요.",
        "가정한 값: 구멍 간격 2.54mm, 콘덴서 지름 10mm, 다리 간격 5mm(2칸), 10kΩ은 1/4W(몸통 6.3mm)."), 14.5)
    return s, y + 8


def fan_path(s: Board, y: float) -> float:
    """가습실 팬의 +와 −가 팬 보드의 어느 줄에서 갈라지는지 (화살표 = 전류 방향)."""
    s.head(30, y + 12, "가습실 팬의 +12V와 −가 오는 길 (화살표는 전류 방향)", 18)
    y += 32
    w, gap = 102, 17.5
    xs = [30 + i * (w + gap) for i in range(8)]
    s.rect(xs[2] - 8, y, 3 * w + 2 * gap + 16, 178, "#f6f3e8", "#8a8674", 1.2, 8)
    s.text(xs[3] + w / 2, y + 19, "팬 보드 뒷면", 14, d.INK, "middle", 700)
    plus = (("어댑터 +", "점선 무늬"), ("PCT-212 (+)", "2A 퓨즈 홀더"), ("7열 2~5행", "들어오는 곳"), ("7열 +12V 줄", "2~57행 한 줄"),
            ("7열 54~57행", "갈라지는 곳"), ("16AWG 파랑", "약 20cm"), ("PCT-213", "구멍 1 → 2"), ("팬 빨간 선", "가습실 팬"))
    minus = (("어댑터 −", "글씨 적힌 선"), ("PCT-212 (−)", "검정 선"), ("5열 2~5행", "나가는 곳"), ("5열 − 줄", "2~57행 한 줄"),
             ("5열 54~57행", "합쳐지는 곳"), ("16AWG 검정", "약 20cm"), ("AOD4184 #3", "② → ③"), ("팬 검은 선", "가습실 팬"))
    for row, top, k, fill in ((plus, y + 34, "P", "#fdecea"), (minus, y + 108, "N", "#eceef0")):
        prev = 0
        for i, b in enumerate(row):
            if b is None:
                continue
            if i:
                a, z = xs[prev] + w, xs[i]
                m = top + 28
                s.path([(a, m), (z, m)], COL[k], 2.6)
                tip, back = (z, z - 8) if k == "P" else (a, a + 8)
                s.path([(back, m - 5), (tip, m), (back, m + 5)], COL[k], 2.6)
            s.rect(xs[i], top, w, 56, fill if i != 4 else "#fcf1dc", COL[k], 2.4 if i == 4 else 1.3, 6)
            s.text(xs[i] + w / 2, top + 24, b[0], 14, d.INK, "middle", 700)
            s.text(xs[i] + w / 2, top + 44, b[1], 13, d.GRAY, "middle")
            prev = i
    return y + 206


def steps(s: Board, y: float, title: str, lines: tuple[str, ...]) -> float:
    s.head(30, y + 12, title, 18)
    y += 44
    for i, t in enumerate(lines, 1):
        s.num(42, y, str(i), 10)
        s.text(62, y, t, 14.5)
        if 62 + d.tw(t, 14.5) > 985:
            s.small.append("줄보다 긴 글: " + t)
        y += 27
    return y + 8


def sheets(doc: dict) -> list[tuple[Board, float]]:
    rev = {**doc["rev"], "date": DATE}
    return [servo(rev), fan(rev)]


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else d.OUT
    for sh, h in sheets(m.load_doc()):
        print(sh.save(h, out))
        print("  다른 줄이 나란한 구멍:", len(sh.tight), sh.tight)


if __name__ == "__main__":
    main()
