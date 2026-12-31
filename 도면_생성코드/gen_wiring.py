#!/usr/bin/env python3
"""전기 도면 7장 → 도면_생성코드/svg/전기_전체_배선도.svg (전체)와 어댑터마다 한 장 (예: 12V5A_팬보드_배선도.svg)

배선 내용은 전기/전원과_배선.md와 전기/전체_핀맵.md가 기준이에요. 거기가 바뀌면 이 파일을 고쳐요.
어댑터 한 장은 그림, + 배선 표, − 배선 표, 신호 핀맵 순서예요. 선 색은 실제 선 색이에요.
멀티탭 자리는 TAP 한 곳에서 고쳐요. 구 번호는 왼쪽부터 1~6번이에요.
메가로 가는 선은 모두 Mega Sensor Shield V2.0의 핀에 꽂아요. "쉴드 D3 S"는 3번 핀 묶음의 S예요 (G = GND, V = 5V, S = 신호).
"신호 핀맵" 표는 make_all.py가 전기/의 어댑터 문서에도 그대로 넣어요.
실행하면 전체_핀맵.md의 핀이 어댑터 그림 6장에 한 번씩 들어 있는지도 봐요.
실행: python3 도면_생성코드/gen_wiring.py [그림을 둘 폴더]   (PNG와 PDF는 make_all.py가 만들어요)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))

import draw as d  # noqa: E402
import model as m  # noqa: E402

STY = {     # 선 종류: 색, 굵기, 점선
    "P": ("#1e5bb8", 3.4, ""),          # + 16AWG 파랑
    "N": ("#1a1a1a", 3.4, ""),          # − 16AWG 검정
    "p": ("#d02b2b", 2.2, ""),          # + 그 밖
    "n": ("#4a4a4a", 2.2, ""),          # − 그 밖
    "s": ("#7a4fd1", 2.0, "7 4"),       # 신호
    "v": ("#d98200", 2.2, ""),          # 3.3V
    "a": ("#8d949b", 5.0, ""),          # 220V 플러그
}
NAMES = {"P": "+ 16AWG 파랑", "N": "− 16AWG 검정", "p": "+ 빨강", "n": "− 검정", "s": "신호", "v": "+3.3V", "a": "220V 플러그"}
RED, BLUE, GRAY, PURPLE, AMBER, TEAL, GREEN = ("#fdecea", "#b33a2e"), ("#e6effb", "#1e5bb8"), ("#f3f2ee", "#6b6a65"), ("#f0ecfd", "#5b47b8"), ("#fcf1dc", "#a0660a"), ("#e3f4ef", "#0f6e56"), ("#e9f6e5", "#2f7a23")
WHITE = ("#ffffff", "#6b6a65")
UNSURE = "#c2410c"      # 아직 안 잰 선 굵기
TAP = {     # 어댑터 → 멀티탭 자리 (구 번호는 위에서 볼 때 왼쪽부터) · 3D는 gen_design.js, 글은 전원과_배선.md
    "12V 10A #1": "1번", "12V 10A #2": "2번", "12V 5A": "3번",
    "서보용 5V 3A": "4번", "SRM05020": "5번", "W&T 5V 3A": "6번",
}
SHIELD = "쉴드 핀은 튀어나온 핀이라 선 끝은 암 커넥터예요. 보드에 적힌 번호와 G(GND), V(5V), S(신호)를 보고 꽂아요."
DATE = "2026-12-31"     # 전기 도면을 고친 날. 설계 버전은 design.json의 rev
PINMAP = Path(__file__).resolve().parents[1] / "전기" / "전체_핀맵.md"
Row = tuple[str, ...]


class Wires(d.Sheet):
    def wire(self, pts: list[tuple[float, float]], kind: str) -> None:
        c, w, dash = STY[kind]
        self.path(pts, c, w, dash)

    def dot(self, x: float, y: float, kind: str) -> None:
        self.circle(x, y, 4.2, STY[kind][0])

    def part(self, x: float, y: float, w: float, h: float, col: tuple[str, str], lines: tuple[str, ...], size: float = 14, anchor: str = "middle") -> None:
        self.box(x, y, w, h, lines, col[0], col[1], size, anchor)

    def lever(self, x: float, y: float, n: int, name: str, below: bool = False, gap: float = 40) -> list[float]:
        """일체형 레버 커넥터 · 구멍 y 좌표를 돌려줌 (첫 구멍 = y)."""
        h = gap * (n - 1) + 48
        self.rect(x, y - 24, 58, h, "#f4f3ee", "#55544f", 1.3, 5)
        ys = [y + i * gap for i in range(n)]
        for cy in ys:
            self.circle(x + 12, cy, 5, "#fff", "#55544f")
            self.rect(x + 24, cy - 7, 27, 14, "#f28c28", "#a0560a", 0.9, 3)
        for i, t in enumerate(name.split("|")):
            self.text(x + 29, (y - 24 + h + 14 + i * 18) if below else (y - 38 - 18 * (len(name.split("|")) - 1 - i)), t, 13.5, d.INK, "middle", 700 if i == 0 else 400)
        return ys

    def gauge(self, x: float, y: float, t: str, anchor: str = "middle", sure: bool = True) -> None:
        """선 굵기 · sure=False면 아직 안 잰 굵기라 주황 글씨예요."""
        self.text(x, y, t, 13, d.INK if sure else UNSURE, anchor, 600, halo=True)

    def unsure(self, y: float) -> None:
        self.text(30, y, "주황 글씨는 아직 안 잰 굵기예요. 숫자는 계산에 쓴 가정이니, 피복의 AWG 글씨나 스트리퍼 눈금으로 확인하고 고쳐 적어요.", 13.5, UNSURE, "start", 600)

    def sign(self, x: float, y: float, plus: str = "p", minus: float = 0, mk: str = "n") -> None:
        self.text(x, y, "+", 17, STY[plus][0], "middle", 700)
        if minus:
            self.text(x, minus, "−", 17, STY[mk][0], "middle", 700)

    def legend(self, y: float, kinds: str) -> None:
        x = 30.0
        for k in kinds:
            self.wire([(x, y), (x + 34, y)], k)
            self.text(x + 42, y, NAMES[k], 14)
            x += 62 + d.tw(NAMES[k], 14)

    def table(self, y: float, title: str, col: str, heads: Row, xs: tuple[float, ...], rows: list[Row], pre: str) -> float:
        """배선 표 · 한 줄 = 선 하나. 글이 길면 |로 줄을 나눠요. 끝난 y를 돌려줘요."""
        self.allrows = [*getattr(self, "allrows", []), *rows]
        self.rect(30, y, 940, 30, col, "none", rx=4)
        self.text(42, y + 15, title, 16, "#fff", "start", 700)
        y += 44
        for x, t in zip((42.0, *xs), ("", *heads)):
            if t:
                self.text(x, y, t, 13, d.GRAY, "start", 700)
        y += 14
        for i, r in enumerate(rows):
            n = max(len(c.split("|")) for c in r)
            h = 11 + 18 * n
            if i % 2 == 0:
                self.rect(30, y, 940, h, "#f6f7f8", "none")
            self.text(42, y + h / 2, f"{pre}{i + 1}", 13.5, col, "start", 700)
            for j, (x, c) in enumerate(zip(xs, r)):
                ls = c.split("|")
                for k, t in enumerate(ls):
                    self.text(x, y + h / 2 + (k - (len(ls) - 1) / 2) * 18, t.lstrip("*"), 13.5, d.INK, "start", 700 if t.startswith("*") else 400)
                    end = x + d.tw(t, 13.5)
                    if end > (xs[j + 1] - 6 if j + 1 < len(xs) else 968):
                        self.small.append("칸보다 긴 글: " + t)
            y += h
        return y + 20

    def plus(self, y: float, rows: list[Row]) -> float:
        return self.table(y, "+ 배선", "#c0392b", ("어디에서", "어디로", "선"), (88, 400, 740), rows, "+")

    def minus(self, y: float, rows: list[Row]) -> float:
        return self.table(y, "− 배선", "#343a40", ("어디에서", "어디로", "선"), (88, 400, 740), rows, "−")

    def pins(self, y: float, rows: list[Row]) -> float:
        """신호 핀맵 · (부품, 부품 쪽 핀이나 선 색, 보드 핀, 비고)"""
        self.pinrows = rows
        return self.table(y, "신호 핀맵", "#6741d9", ("부품", "부품 쪽 핀, 선 색", "보드 핀", "비고"), (88, 340, 566, 740), rows, "")

    def cap(self, x: float, y0: float, y1: float, t: tuple[str, str], polar: bool = True) -> None:
        """콘덴서 · 전해면 위가 +, 아래 회색 줄이 − 띠. polar=False면 앞뒤가 없는 104."""
        c = (y0 + y1) / 2 - 14
        self.wire([(x, y0), (x, c - 5)], "p")
        self.wire([(x, c + 5), (x, y1)], "n")
        self.path([(x - 15, c - 5), (x + 15, c - 5)], d.INK, 3)
        self.path([(x - 15, c + 5), (x + 15, c + 5)], "#8d949b" if polar else d.INK, 5 if polar else 3)
        self.dot(x, y0, "p")
        self.dot(x, y1, "n")
        w = max(d.tw(s, 13) for s in t) + 6
        self.rect(x - w / 2, c + 16, w, 17 * len(t) + 3, "#fff", "none")
        for i, s in enumerate(t):
            self.text(x, c + 26 + i * 17, s, 13, d.INK, "middle", 600 if i == 0 else 400)


def overview(rev: dict) -> tuple[Wires, float]:
    s = Wires("전기_전체_배선도", 1000, "⓪ 전기 전체: 멀티탭에서 부하까지", d.caption(rev, "어댑터마다 + 쪽과 − 쪽"))
    gx = 900
    for x, w, t in ((30, 80, "멀티탭"), (140, 160, "어댑터"), (345, 90, "퓨즈"), (470, 130, "나누는 곳"), (690, 170, "부하"), (gx, 80, "공통 GND")):
        s.text(x + w / 2, 122, t, 15, d.GRAY, "middle", 700)
    s.part(30, 145, 80, 740, GRAY, ())
    for ty, t, bold in ((166, "6구 1개", 700), (252, "접지형", 400), (270, "16A", 400), (288, "250V", 400)):
        s.text(60, ty, t, 13, d.INK, "middle", bold)
    for ty, t in zip((200, 328, 461, 600, 713, 826), TAP.values()):       # 어댑터 높이 = 구 번호 순서
        s.text(104, ty, t, 15, d.INK, "end", 700)
    s.part(gx, 400, 80, 485, GREEN, ("*수 핀", "*4개", "(팬 보드)", "", "팬 보드 −", "서보 보드 −", "센서 레일 −", "쉴드 G"), 13)
    y = 145.0
    # 쿨링 키트 2벌
    for i, (n, what, pin) in enumerate((("1", "제습 쿨링 키트", "D3"), ("2", "재가열 쿨링 키트", "D5"))):
        yp, yn = y + 24, y + 86
        s.wire([(110, y + 55), (140, y + 55)], "a")
        s.part(140, y, 160, 110, BLUE, (f"*{'①②'[i]} 12V 10A #{n}", f"멀티탭 {TAP[f'12V 10A #{n}']}", "DC선을 잘라 씀"))
        s.sign(312, yp - 14, "P", yn - 14, "N")
        s.wire([(300, yp), (690, yp)], "P")
        s.wire([(300, yn), (690, yn)], "N")
        s.part(345, yp - 21, 90, 42, AMBER, ("*7.5A", "팬에 2A 더"), 13)
        s.text(390, yp + 37, "16AWG", 13, d.INK, "middle", 600)
        s.text(625, yp - 12, "16AWG", 13, d.INK, "middle", 600)
        s.part(470, y, 90, 110, WHITE, ("*레버", "커넥터", "PCT-", "212~214"), 13)
        s.part(585, yn - 21, 80, 42, PURPLE, (f"*AOD4184", f"#{n} ({pin})"), 13)
        s.part(690, y, 170, 110, RED, (f"*{what}", "TEC1-12706", "+ 팬 2개 (늘 켬)" if n == "2" else "+ 큰 팬 (늘 켬), 작은 팬"))
        if n == "1":
            s.text(625, yn + 34, "작은 팬 −: #4 (D7)", 13, PURPLE[1], "middle", 600)
        s.text(gx + 40, y + 45, "공통 GND에", 13, d.RED, "middle", 700)
        s.text(gx + 40, y + 63, "안 묶음", 13, d.RED, "middle", 700)
        y += 128
    # 팬 보드
    yp, yn = y + 24, y + 96
    s.wire([(110, y + 60), (140, y + 60)], "a")
    s.part(140, y, 160, 120, RED, ("*③ 12V 5A", f"멀티탭 {TAP['12V 5A']}", "DC 암-탈피선"))
    s.sign(312, yp - 14, "p", yn - 14)
    s.wire([(300, yp), (690, yp)], "p")
    s.part(345, yp - 17, 90, 34, AMBER, ("*2A",))
    s.text(390, yp + 36, "22AWG", 13, d.INK, "middle", 600)
    s.wire([(300, yn), (gx, yn)], "n")
    s.part(470, y, 90, 120, WHITE, ("*팬 보드", "만능기판", "470µF"), 13)
    s.wire([(560, y + 74), (690, y + 74)], "n")
    s.part(690, y, 170, 50, RED, ("*P12 Pro ×3", "학교 얇은 선"), 13.5)
    s.part(690, y + 58, 170, 32, RED, ("*가습실 팬, 16AWG",))
    s.part(585, y + 55, 80, 36, PURPLE, ("*AOD4184", "#3 (D6)"), 12.5)
    s.dot(gx, yn, "n")
    y += 154
    # 5V
    for n, ad, bd, ld in (("④", ("서보용 5V 3A", "COK-2310"), ("*서보 보드", "만능기판", "1,880µF"), ("*서보 7개", "SG90 5 · SF006C 2")),
                          ("⑤", ("SRM05020", "5V 2A"), ("*센서 레일", "MB-102", "100µF"), ("*5V 센서 5개", "LCD1602 ×2")),
                          ("⑥", ("W&T 5V 3A", "USB-C"), ("*Raspberry", "*Pi 4"), ("*Mega 2560 +", "*Mega Sensor Shield", "파이 USB로 전원, 통신"))):
        yp, yn = y + 24, y + 66
        s.wire([(110, y + 45), (140, y + 45)], "a")
        s.part(140, y, 160, 90, TEAL, (f"*{n} {ad[0]}", f"멀티탭 {TAP[ad[0]]}", ad[1]))
        s.sign(312, yp - 12, "p", yn - 12)
        s.wire([(300, yp), (690, yp)], "p")
        s.wire([(300, yn), (gx, yn)], "n")
        s.dot(gx, yn, "n")
        s.text(390, yp - 13, "퓨즈 없음", 13, d.GRAY, "middle")
        s.part(470, y, 90, 90, WHITE, bd, 13)
        s.part(690, y, 170, 90, TEAL, ld, 13.5)
        y += 113
    s.head(30, y + 26, "꼭 지킬 것 3가지", 18)
    y = s.dots(34, y + 58, ("12V 10A #1과 #2의 −는 공통 GND에 묶지 않아요. 서로도 묶지 않아요.",
                            "쉴드 핀에는 5V까지만, 파이 핀에는 3.3V까지만 넣어요. 12V가 닿으면 망가져요.",
                            "켤 때는 파이, 5V, 12V 5A, 12V 10A 순서예요. TEC1-12706은 마지막에 Mega가 켜요."), 15.5)
    s.legend(y + 16, "aPNpn")
    return s, y + 44


class Page(Wires):
    """어댑터 한 장. dy만큼 아래로 밀어 그려요 (그림은 위쪽 요약 줄 밑에서 시작)."""
    dy = 0.0

    def text(self, x, y, *a, **k):  # type: ignore[no-untyped-def]
        super().text(x, y + self.dy, *a, **k)

    def rect(self, x, y, *a, **k):  # type: ignore[no-untyped-def]
        super().rect(x, y + self.dy, *a, **k)

    def circle(self, x, y, *a, **k):  # type: ignore[no-untyped-def]
        super().circle(x, y + self.dy, *a, **k)

    def path(self, pts, *a, **k):  # type: ignore[no-untyped-def]
        super().path([(x, y + self.dy) for x, y in pts], *a, **k)

    def arrow(self, pts, *a, **k):  # type: ignore[no-untyped-def]
        dy, self.dy = self.dy, 0.0
        super().arrow([(x, y + dy) for x, y in pts], *a, **k)
        self.dy = dy

    def facts(self, ad: str, fuse: str, amp: str, gnd: str, tied: bool) -> None:
        """위쪽 요약 줄: 멀티탭 자리, 퓨즈, 전류, 공통 GND."""
        x = 30.0
        for w, t, v, c in ((180, "멀티탭 자리", f"멀티탭 {TAP[ad]} 구", d.INK), (210, "퓨즈 (+ 선)", fuse, d.INK), (230, "전류", amp, d.INK), (320, "− 와 공통 GND", gnd, GREEN[1] if tied else d.RED)):
            self.rect(x, 92, w - 8, 50, "#f6f7f8", "none", rx=5)
            self.text(x + 10, 106, t, 12.5, d.GRAY)
            self.text(x + 10, 128, v, 14.5, c, "start", 700)
            x += w
        self.dy = 60.0


BREAD = {"S11": (1, 5, 8), "S12": (10, 14, 17)}     # 미니 브레드보드 행: V와 10kΩ, S와 10kΩ과 NTC, G와 NTC


def ntc(s: Page, y: float, sid: str, where: str, pin: str, cm: int) -> None:
    """쉴드 → 미니 브레드보드(10kΩ) → 긴 선 두 가닥 → NTC."""
    s.text(30, y, f"온도 센서 {sid}: NTC MF5A-3 10K ({where})", 15.5, d.INK, "start", 700)
    v, g, r = y + 42, y + 74, y + 106
    s.part(30, y + 22, 110, 104, PURPLE, ())
    s.part(250, y + 22, 240, 104, WHITE, ())
    s.text(482, v - 8, "미니 브레드보드", 13, d.GRAY, "end", 700)
    s.text(482, v + 8, "(제어부 안)", 13, d.GRAY, "end")
    for yy, t, row, k in ((v, "V", BREAD[sid][0], "p"), (g, "S", BREAD[sid][1], "s"), (r, "G", BREAD[sid][2], "n")):
        s.text(132, yy, f"*쉴드 {pin} {t}".lstrip("*"), 14, d.INK, "end", 700)
        s.wire([(140, yy), (278 if t == "V" else 680, yy)], k)
        s.dot(278, yy, k)
        s.text(286, yy - 11, f"{row}행", 13, d.INK, "start", 700, halo=True)
    s.wire([(278, v), (355, v), (355, g)], "p")
    s.dot(355, g, "s")
    s.part(325, v + 4, 60, 22, AMBER, ("*10kΩ",), 13)
    s.gauge(195, v - 13, "암-수 점퍼선")
    s.gauge(585, g - 13, f"학교 얇은 선, {cm}cm")
    s.gauge(585, r + 14, f"학교 얇은 선, {cm}cm")
    s.part(680, g - 14, 90, r - g + 28, BLUE, ("*NTC", sid), 13.5)
    s.para(790, g - 8, ("NTC 다리 두 개는", "납땜하고 따로", "수축 튜브로 감싸요."), 13.5)


def small_fan(s: Page, yp: float, yn: float) -> None:
    """제습 키트의 작은 팬: − 쪽을 AOD4184 #4로 켜고 끔. yp, yn = PCT-214 (+), (−)의 구멍 4."""
    s.wire([(488, yp), (506, yp), (506, 638), (358, 638)], "P")
    s.wire([(488, yn), (496, yn), (496, 714), (358, 714)], "N")
    s.wire([(358, 668), (780, 668)], "n")
    s.rect(210, 600, 148, 136, PURPLE[0], PURPLE[1], 1.3, 6)
    s.text(220, 620, "AOD4184 #4", 14, d.INK, "start", 700)
    s.text(220, 642, "작은 팬", 13, PURPLE[1])
    s.text(220, 660, "켜고 끔", 13, PURPLE[1])
    for y, t in ((638, "① 전원 +"), (668, "② 부하 −"), (714, "③ 전원 −")):
        s.text(352, y, t, 13, PURPLE[1], "end", 700)
    s.gauge(430, 624, "16AWG")
    s.gauge(430, 728, "16AWG")
    s.gauge(700, 654, "학교 얇은 선")
    for x, y, t in ((238, 798, "PWM"), (302, 816, "GND")):
        s.wire([(x, 736), (x, y), (500, y)], "s" if t == "PWM" else "n")
        s.text(x + 6, 750, t, 13, PURPLE[1], "start", 700, halo=True)


def kit(rev: dict, n: int) -> tuple[Page, float]:
    ad = f"12V 10A #{n}"
    name, pin = ("제습", "D3") if n == 1 else ("재가열", "D5")
    low = 170 if n == 1 else 0      # 제습은 작은 팬을 켜고 끄는 AOD4184 #4가 아래에 하나 더 (결정 136)
    s = Page(f"12V10A_{name}키트_배선도", 1000, f"{'①②'[n - 1]} {ad}: {name} 쿨링 키트", d.caption(rev, "JK-A-CH1 1벌과 TEC1-12706 1개"))
    s.facts(ad, "ATO 7.5A 1개, 팬 2A 1개", "4.5~6.2A", "안 이어요 (따로 둠)", False)
    s.rect(168, 104, 570, 486 + low, "none", "#b8b6ae", 1.3, 10, "8 5")
    s.text(182, 120, "제어부 안", 14, d.GRAY, "start", 700)
    s.rect(750, 104, 240, 574 + low, "none", "#b8b6ae", 1.3, 10, "8 5")
    s.text(762, 120, "키트 쪽 (오른쪽 벽 밖)", 14, d.GRAY, "start", 700)
    s.part(30, 150, 120, 380, BLUE, ("*12V 10A", f"*어댑터 #{n}", "", "플러그를 잘라", "선 두 가닥을", "바로 씀"))
    yp, yn = 200.0, 465.0
    s.sign(158, yp - 14, "P", yn - 14, "N")
    # + 쪽
    s.wire([(150, yp), (430, yp)], "P")
    s.rect(182, yp - 16, 62, 32, "#f4f3ee", "#55544f", 1.3, 5)
    for x in (198, 228):
        s.circle(x, yp, 5, "#fff", "#55544f")
    s.text(213, yp - 30, "PCT-212", 13.5, d.INK, "middle", 700)
    s.part(272, yp - 23, 118, 46, AMBER, ("*7.5A 퓨즈", "ATO, 방수 홀더"), 13)
    s.gauge(172, yp + 34, "어댑터 선 ?", "start", False)
    s.gauge(331, yp + 34, "홀더 선 16AWG")
    hp = s.lever(430, yp, 4, "PCT-214 (+)")
    s.wire([(488, hp[2]), (722, hp[2]), (722, 334), (800, 334)], "P")
    s.gauge(560, hp[2] + 14, "16AWG")
    if n == 2:
        s.text(500, hp[3], "비움", 13, d.GRAY, "start")
    # 팬 2A 퓨즈 (홀더 없이) → PCT-212 → 팬 + 와 AOD4184 ①
    s.wire([(488, hp[1]), (700, hp[1]), (700, 170), (780, 170)], "P")
    s.wire([(700, hp[1]), (700, 350), (668, 350)], "P")
    s.dot(700, hp[1], "P")
    s.part(514, hp[1] - 23, 92, 46, AMBER, ("*2A 퓨즈", "홀더 없이"), 13)
    s.gauge(560, hp[1] - 35, "16AWG")
    s.rect(626, hp[1] - 16, 54, 32, "#f4f3ee", "#55544f", 1.3, 5)
    for x in (640, 666):
        s.circle(x, hp[1], 5, "#fff", "#55544f")
    s.text(653, hp[1] - 30, "PCT-212", 13.5, d.INK, "middle", 700)
    s.text(692, 180, "납땜해 나눔", 13, d.GRAY, "end")
    s.path([(676, 190), (696, 234)], d.GRAY, 1.1)
    s.gauge(744, 157, "16AWG")
    s.gauge(692, 318, "16AWG", "end")
    # − 쪽
    s.wire([(150, yn), (430, yn)], "N")
    s.text(290, yn - 14, "퓨즈 없음", 13, d.GRAY, "middle")
    s.gauge(172, yn + 16, "어댑터 선 ?", "start", False)
    hn = s.lever(430, yn, 4 if n == 1 else 3, "PCT-214 (−)" if n == 1 else "PCT-213 (−)")
    s.wire([(488, hn[1]), (700, hn[1]), (700, 450), (668, 450)], "N")
    s.gauge(658, hn[1] + 14, "16AWG")
    s.wire([(488, hn[2]), (780, hn[2])], "N")
    s.gauge(700, hn[2] + 14, "16AWG")
    # AOD4184
    s.rect(520, 336, 148, 136, PURPLE[0], PURPLE[1], 1.3, 6)
    s.text(530, 356, f"AOD4184 #{n}", 14, d.INK, "start", 700)
    s.text(530, 378, "− 쪽만", 13, PURPLE[1])
    s.text(530, 396, "켜고 끔", 13, PURPLE[1])
    for y, t in ((374, "① 전원 +"), (404, "② 부하 −"), (450, "③ 전원 −")):
        s.text(662, y, t, 13, PURPLE[1], "end", 700)
    s.wire([(668, 404), (800, 404)], "N")
    s.gauge(704, 418, "16AWG")
    # Mega 신호
    for x, t in ((548, "PWM"), (612, "GND")):
        s.wire([(x, 472), (x, 612 + low)], "s" if t == "PWM" else "n")
        s.text(x + 6, 486, t, 13, PURPLE[1], "start", 700, halo=True)
    s.part(500, 612 + low, 176, 50, PURPLE, ("*Mega Sensor Shield", "D3과 D7의 S와 G" if n == 1 else f"{pin}의 S와 G"), 13.5)
    s.text(490, 637 + low + (38 if n == 1 else 0), "암 점퍼선 (전류가 작아 굵기는 상관없음)", 13, STY["s"][0], "end")
    if n == 1:
        small_fan(s, hp[3], hn[3])
    # 키트 쪽
    kp = s.lever(780, 170, 3, "", False)
    s.text(780, 288, "PCT-213 (팬 +)", 13.5, d.INK, "start", 700)
    kn = s.lever(780, hn[2], 2, "PCT-212 (큰 팬 −)", True) if n == 1 else s.lever(780, hn[2], 3, "PCT-213 (팬 −)", True)
    s.part(868, 142, 80, 50, RED, ("*큰 팬", "0.2A"), 13.5)
    s.part(868, 212, 80, 50, RED, ("*작은 팬", "약 0.1A"), 13.5)
    s.wire([(838, kp[1]), (852, kp[1]), (852, 167), (868, 167)], "p")
    s.wire([(838, kp[2]), (852, kp[2]), (852, 237), (868, 237)], "p")
    s.wire([(948, 167), (978, 167), (978, kn[-1]), (838, kn[-1])], "n")
    y4 = s.lever(780, 668, 2, "PCT-212 (작은 팬 −)", True)[1] if n == 1 else kn[1]
    s.wire([(948, 237), (964, 237), (964, y4), (838, y4)], "n")
    s.gauge(908, 202, "28AWG ?", "middle", False)
    s.gauge(958, 520, "28AWG ?", "end", False)
    s.part(800, 306, 148, 126, BLUE, ("*TEC1-12706", "최대 약 6A"))
    s.gauge(874, 415, "달린 선 굵기 ?", "middle", False)
    s.text(794, 322, "빨간 선", 13, STY["P"][0], "end", 600, halo=True)
    s.text(794, 392, "검은 선", 13, STY["N"][0], "end", 600, halo=True)
    ntc(s, 708 + low, *(("S11", "제습 작은 방열판", "A0", 110) if n == 1 else ("S12", "재가열 큰 방열판", "A1", 100)))
    s.legend(858 + low, "PNpns")
    s.unsure(884 + low)
    s.dy = 0
    r1, r2, r3 = BREAD["S11" if n == 1 else "S12"]
    tec, fan = ("95cm", "85cm") if n == 1 else ("75cm", "75cm")
    sid, sink, ap = ("S11", "제습 작은 방열판", "A0") if n == 1 else ("S12", "재가열 큰 방열판", "A1")
    ntc_cm = "학교 얇은 선, 110cm" if n == 1 else "학교 얇은 선, 100cm"
    lead = f"{45 if n == 1 else 30}cm 남김, 굵기 ? 실물 확인"
    y = s.plus(974 + low, [
        (f"12V 10A 어댑터 #{n}의 + 선", "PCT-212 구멍 1", lead),
        ("PCT-212 구멍 2", "7.5A 퓨즈 홀더 한쪽", "홀더 선 16AWG"),
        ("7.5A 퓨즈 홀더 다른 쪽", "PCT-214 (+) 구멍 1", "홀더 선 16AWG"),
        ("PCT-214 (+) 구멍 2", "팬 2A 퓨즈 한쪽 날", "16AWG 파랑, 10cm, 날에 납땜"),
        ("팬 2A 퓨즈 다른 쪽 날", "팬 PCT-212 구멍 1", "16AWG 파랑, 10cm, 날에 납땜"),
        ("팬 PCT-212 구멍 2", "키트 쪽 PCT-213 (팬 +) 구멍 1", f"16AWG 파랑, {fan}"),
        ("팬 PCT-212 구멍 2의 선 중간", f"AOD4184 #{n} 파란 단자 ① 전원 +", "16AWG 파랑, 중간에 납땜"),
        ("PCT-214 (+) 구멍 3", "TEC1-12706 빨간 선", f"16AWG 파랑, {tec}"),
        *([("PCT-214 (+) 구멍 4", "AOD4184 #4 파란 단자 ① 전원 +", "16AWG 파랑, 약 10cm")] if n == 1 else []),
        ("키트 쪽 PCT-213 (팬 +) 구멍 2", "큰 팬 빨간 선", "팬 선 28AWG ? 실물 확인"),
        ("키트 쪽 PCT-213 (팬 +) 구멍 3", "작은 팬 빨간 선", "팬 선 28AWG ? 실물 확인"),
        (f"쉴드 {ap} V (5V)", f"미니 브레드보드 {r1}행 = 10kΩ 한쪽 다리", "암-수 점퍼선"),
        (f"미니 브레드보드 {r2}행 = 10kΩ 다른 쪽 다리", f"{sid} NTC 한쪽 다리", ntc_cm)])
    neg, big = ("PCT-214 (−)", "키트 쪽 PCT-212 (큰 팬 −)") if n == 1 else ("PCT-213 (−)", "키트 쪽 PCT-213 (팬 −)")
    y = s.minus(y, [
        (f"12V 10A 어댑터 #{n}의 − 선", f"{neg} 구멍 1", lead),
        (f"{neg} 구멍 2", f"AOD4184 #{n} 파란 단자 ③ 전원 −", "16AWG 검정"),
        (f"{neg} 구멍 3", f"{big} 구멍 1", f"16AWG 검정, {fan}"),
        *([(f"{neg} 구멍 4", "AOD4184 #4 파란 단자 ③ 전원 −", "16AWG 검정, 약 10cm")] if n == 1 else []),
        ("TEC1-12706 검은 선", f"AOD4184 #{n} 파란 단자 ② 부하 −", f"16AWG 검정, {tec}"),
        *([("큰 팬 검은 선", "키트 쪽 PCT-212 (큰 팬 −) 구멍 2", "팬 선 28AWG ? 실물 확인"),
           ("작은 팬 검은 선", "키트 쪽 PCT-212 (작은 팬 −) 구멍 2", "팬 선 28AWG ? 실물 확인"),
           ("키트 쪽 PCT-212 (작은 팬 −) 구멍 1", "AOD4184 #4 파란 단자 ② 부하 −", "학교 얇은 선 검정, 85cm")] if n == 1 else
          [("작은 팬 검은 선", "키트 쪽 PCT-213 (팬 −) 구멍 2", "팬 선 28AWG ? 실물 확인"),
           ("큰 팬 검은 선", "키트 쪽 PCT-213 (팬 −) 구멍 3", "팬 선 28AWG ? 실물 확인")]),
        (f"AOD4184 #{n} 초록 단자 GND", f"쉴드 {pin} G", "암 점퍼선"),
        *([("AOD4184 #4 초록 단자 GND", "쉴드 D7 G", "암 점퍼선")] if n == 1 else []),
        (f"{sid} NTC 다른 쪽 다리", f"미니 브레드보드 {r3}행", ntc_cm),
        (f"미니 브레드보드 {r3}행", f"쉴드 {ap} G", "암-수 점퍼선")])
    y = s.pins(y, [
        (f"AOD4184 #{n} 초록 단자", "PWM", f"*쉴드 {pin} S", "약 490Hz" + (", 최대 30%" if n == 2 else "")),
        *([("AOD4184 #4 초록 단자", "PWM", "*쉴드 D7 S", "작은 팬 켜고 끄기만")] if n == 1 else []),
        (f"{sid} NTC ({sink})", f"미니 브레드보드 {r2}행", f"*쉴드 {ap} S", "암-수 점퍼선")])
    s.head(30, y + 12, "알아 둘 것", 18)
    other = 3 - n
    y = s.dots(34, y + 42, (
        f"이 어댑터의 −는 공통 GND에도, 12V 10A #{other}의 −에도 잇지 않아요. 쉴드 G는 AOD4184의 초록 단자에만 가요.",
        SHIELD,
        "플러그를 자르기 전에 가운데가 +인지 멀티미터로 재고, 자른 두 선에 +와 −를 표시해요.",
        "7.5A 퓨즈는 PCT-212 바로 뒤에 달아요. 레버 커넥터의 구멍은 안에서 모두 이어져 있어요.",
        "팬 2A 퓨즈는 얇은 팬 선을 지켜요. 끊기면 AOD4184 ①의 전기도 끊겨 TEC1-12706이 함께 꺼져요.",
        "팬 2A 퓨즈만 홀더 없이 만들어요. 만드는 법은 전원과_배선.md에 있어요. 7.5A 퓨즈는 꼭 홀더에 끼워요.",
        *(("큰 팬은 어댑터를 켜면 바로 돌아요. TEC1-12706(D3)과 작은 팬(D7)은 Mega가 켜고 꺼요.",
           "작은 팬을 끄면 이슬이 맺히고, 켜면 공기를 식혀요. 큰 팬은 끄지 않아요 (결정 136).",
           "AOD4184 #4 ①은 팬 2A 퓨즈 앞에서 받아요. 게이트를 켜는 작은 전류만 흘러요.",
           "작은 팬에는 1N4007을 달지 않아요. 약 0.1A라 AOD4184가 버틸 것으로 봐요 (추정).") if n == 1 else
          ("두 팬은 AOD4184를 거치지 않아 어댑터를 켜면 바로 돌아요. TEC1-12706만 Mega가 켜고 꺼요.",)),
        "TEC1-12706의 빨간 선에는 꺼져 있을 때도 12V가 있어요. 켠 채 만지지 않아요.",
        "끌 때는 TEC1-12706을 먼저 끄고, 큰 팬을 30초 넘게 더 돌린 뒤 어댑터를 꺼요.",
        *(("재가열은 최대 30%로만 켜요. 더 세면 벽 밖 방열판에 물이 맺혀요 (계산).",) if n == 2 else ())), 14.5)
    return s, y + 8


def fanboard(rev: dict) -> tuple[Page, float]:
    ad = "12V 5A"
    s = Page("12V5A_팬보드_배선도", 1000, "③ 12V 5A: 팬 보드", d.caption(rev, "P12 Pro 3개와 가습실 팬, 만능기판 #2"))
    s.facts(ad, "ATO 2A 1개", "약 1.4A (계산)", "− 줄을 핀 4개로 빼요 (44행)", True)
    s.head(30, 122, "전원과 P12 Pro")
    yp, yn = 175.0, 355.0
    s.part(30, 150, 110, 230, RED, ("*12V 5A", "*어댑터", "", "DC 암-탈피선", "의 두 선"), 13.5)
    s.sign(152, yp - 14, "p", yn - 14)
    s.wire([(140, yp), (960, yp)], "p")
    s.wire([(140, yn), (960, yn)], "n")
    for yy in (yp, yn):     # 어댑터 선을 잇는 PCT-212 (납땜과 수축 튜브 없음)
        s.rect(168, yy - 15, 50, 30, "#f4f3ee", "#55544f", 1.3, 5)
        for x in (180, 206):
            s.circle(x, yy, 5, "#fff", "#55544f")
    s.text(193, yp + 28, "PCT-212", 13, d.INK, "middle", 700)
    s.text(193, yn - 27, "PCT-212", 13, d.INK, "middle", 700)
    s.part(236, yp - 20, 72, 40, AMBER, ("*2A 퓨즈",), 13.5)
    s.text(322, yp - 15, "+12V 줄", 14, STY["p"][0], "start", 700)
    s.text(300, yn + 17, "− 줄", 14, STY["n"][0], "start", 700)
    s.gauge(146, yp + 48, "탈피선 22AWG", "start")
    s.gauge(146, yn + 36, "탈피선 22AWG", "start")
    s.gauge(262, yp - 33, "홀더 선 16AWG")
    s.cap(330, yp, yn, ("470µF 35V", "띠는 − 줄로"))
    for i, (f, who, tach, pwm) in enumerate((("F1", "챔버 P12 Pro #1", "D18", "D11"), ("F2", "챔버 P12 Pro #2", "D19", "D11"), ("F3", "에어샤워 P12 Pro", "D2", "D12"))):
        x = 400 + i * 160
        s.wire([(x + 72, yp), (x + 72, 205)], "p")
        s.wire([(x + 72, 325), (x + 72, yn)], "n")
        s.dot(x + 72, yp, "p")
        s.dot(x + 72, yn, "n")
        s.part(x, 205, 144, 120, GRAY, (f"*{f} 헤더", who, f"3 회전수 → {tach}", f"4 속도 ← {pwm}"), 14)
        s.text(x + 80, 197, "2번", 13, STY["p"][0], "start", 600)
        s.text(x + 80, 336, "1번", 13, STY["n"][0], "start", 600)
    s.wire([(925, yn), (925, 400)], "n")
    s.dot(925, yn, "n")
    s.gauge(916, 382, "기판 뒷면", "end")
    s.part(870, 400, 110, 44, GREEN, ("*공통 GND 핀", "4개, 44행"), 13.5)
    # 헤더 하나
    y0 = 470.0
    s.rule(y0 - 14)
    s.head(30, y0 + 14, "4핀 헤더와 회전수(TACH) 저항 (F1~F3이 같고, F2의 4번만 점퍼선으로 F1의 330Ω에)")
    s.part(30, y0 + 44, 110, 220, GRAY, ("*P12 Pro", "*4핀 플러그"))
    py = [y0 + 70 + i * 56 for i in range(4)]
    for y, t, k, to in ((py[0], "1 GND", "n", "− 줄"), (py[1], "2 +12V", "p", "+12V 줄")):
        s.wire([(140, y), (260, y)], k)
        s.text(200, y - 12, t, 13.5, STY[k][0], "middle", 700)
        s.text(268, y, to, 14, STY[k][0], "start", 700)
    s.wire([(140, py[2]), (800, py[2])], "s")
    s.text(212, py[2] - 12, "3 회전수", 13.5, STY["s"][0], "middle", 700)
    s.wire([(440, py[2]), (440, py[0] + 12), (800, py[0] + 12)], "p")
    s.circle(440, py[2], 5, STY["s"][0])
    s.part(540, py[2] - 20, 130, 40, AMBER, ("*직렬 10kΩ",))
    s.part(540, py[0] - 8, 130, 40, AMBER, ("*풀업 10kΩ",))
    s.wire([(140, py[3]), (800, py[3])], "s")
    s.part(540, py[3] - 20, 130, 40, AMBER, ("*직렬 330Ω",))
    s.text(208, py[3] - 12, "4 속도(PWM)", 13.5, STY["s"][0], "middle", 700)
    s.gauge(330, py[3] + 17, "P12 Pro 선 + 연장 학교 얇은 선")
    s.gauge(736, py[3] + 17, "학교 얇은 선")
    s.part(800, y0 + 44, 170, 220, PURPLE, ())
    for y, t in ((py[0] + 12, "D18의 V"), (py[2], "D18, D19, D2의 S"), (py[3], "D11, D12의 S")):
        s.text(812, y, t, 14, d.INK, "start", 700)
    s.text(812, y0 + 124, "Mega Sensor Shield", 14, PURPLE[1], "start", 700)
    # 가습실 팬
    y0 = 768.0
    s.rule(y0 - 14)
    s.head(30, y0 + 14, "가습실 팬 (12V 80×80×20mm, 0.2A)")
    a = y0 + 108
    s.wire([(110, a - 40), (190, a - 40)], "P")
    s.text(102, a - 40, "+12V 줄", 14, STY["p"][0], "end", 700)
    s.gauge(150, a - 26, "16AWG")
    s.gauge(470, a - 13, "16AWG, 140cm")
    s.gauge(400, a + 26, "16AWG")
    s.gauge(640, a + 146, "16AWG, 140cm")
    s.gauge(225, a + 175, "16AWG")
    s.gauge(650, a + 175, "암 점퍼선")
    h = s.lever(190, a - 40, 3, "", False)
    s.text(256, a - 58, "PCT-213", 13.5, d.INK, "start", 700)
    s.wire([(248, h[1]), (700, h[1])], "P")
    t1, b = a + 78, a + 130
    s.wire([(248, h[2]), (560, h[2]), (560, t1), (530, t1)], "P")
    s.rect(340, a + 60, 190, 150, PURPLE[0], PURPLE[1], 1.3, 6)
    s.text(350, a + 104, "AOD4184 #3", 14, d.INK, "start", 700)
    s.text(520, t1, "① 전원 +", 13, PURPLE[1], "end", 700)
    s.text(520, b, "② 부하 −", 13, PURPLE[1], "end", 700)
    s.text(350, a + 188, "③ 전원 −", 13, PURPLE[1], "start", 700)
    s.text(520, a + 188, "PWM, GND", 13, PURPLE[1], "end", 700)
    s.wire([(530, b), (700, b)], "N")
    s.wire([(340, a + 188), (110, a + 188)], "N")
    s.text(102, a + 188, "− 줄", 14, STY["n"][0], "end", 700)
    s.wire([(530, a + 188), (770, a + 188)], "s")
    for yy in (a, b):       # 팬 쪽 이음
        s.rect(700, yy - 15, 50, 30, "#f4f3ee", "#55544f", 1.3, 5)
        for x in (712, 738):
            s.circle(x, yy, 5, "#fff", "#55544f")
    s.text(725, a - 27, "PCT-212", 13.5, d.INK, "middle", 700)
    s.text(725, b - 27, "PCT-212", 13.5, d.INK, "middle", 700)
    s.part(790, a - 24, 180, 178, RED, ("*가습실 팬",))
    s.wire([(750, a), (790, a)], "p")
    s.wire([(750, b), (790, b)], "n")
    s.text(800, a, "빨간 선 (+)", 13.5, STY["p"][0], "start", 700)
    s.gauge(880, a + 90, "달린 선 굵기 ?", "middle", False)
    s.text(800, b, "검은 선 (−)", 13.5, STY["n"][0], "start", 700)
    s.part(770, a + 164, 200, 48, PURPLE, ("*쉴드 D6의 S와 G",))
    # 1N4007 · 두 다리를 ①과 ②에 바로
    s.wire([(560, t1), (596, t1), (596, a + 88)], "p")
    s.wire([(596, a + 120), (596, b)], "n")
    s.dot(560, t1, "P")
    s.dot(596, b, "N")
    s.rect(586, a + 86, 20, 36, "#343a40", "none")
    s.rect(586, a + 90, 20, 6, "#dee2e6", "none")
    s.text(614, a + 94, "은색 띠 = ①", 13, d.INK, "start")
    s.text(614, a + 111, "1N4007", 14, d.INK, "start", 700)
    s.legend(a + 240, "PNpns")
    s.unsure(a + 264)
    s.dy = 0
    y = s.plus(a + 354, [
        ("12V 5A 어댑터 플러그", "DC 암-탈피선의 구멍", "그대로 꽂음"),
        ("DC 암-탈피선 + 선 (점선 무늬)", "입력 PCT-212 (+) 구멍 1", "22AWG"),
        ("입력 PCT-212 (+) 구멍 2", "2A 퓨즈 홀더 한쪽", "홀더 선 16AWG"),
        ("2A 퓨즈 홀더 다른 쪽", "팬 보드 +12V 줄", "홀더 선 16AWG"),
        ("+12V 줄", "470µF 35V 콘덴서의 긴 다리 (+)", "기판 뒷면 납땜"),
        ("+12V 줄", "F1, F2, F3 헤더의 2번 핀", "기판 뒷면 납땜"),
        ("+12V 줄", "PCT-213 구멍 1", "16AWG 파랑, 약 20cm"),
        ("PCT-213 구멍 2", "팬 쪽 PCT-212 (+) 구멍 1", "16AWG 파랑, 140cm"),
        ("팬 쪽 PCT-212 (+) 구멍 2", "가습실 팬 빨간 선", "팬에 달린 선"),
        ("PCT-213 구멍 3", "AOD4184 #3 파란 단자 ① 전원 +", "16AWG 파랑"),
        ("1N4007 은색 띠 쪽 다리", "AOD4184 #3 파란 단자 ① 전원 +", "위의 16AWG와 한 구멍"),
        ("쉴드 D18 V (5V)", "풀업 10kΩ 3개의 끝을 이은 줄", "학교 얇은 선"),
        ("풀업 10kΩ 3개의 다른 끝", "F1, F2, F3 헤더의 3번 핀", "기판 뒷면 납땜")])
    y = s.minus(y, [
        ("DC 암-탈피선 − 선 (글씨가 적힌 쪽)", "입력 PCT-212 (−) 구멍 1", "22AWG"),
        ("입력 PCT-212 (−) 구멍 2", "팬 보드 − 줄 (5열)", "검정 선, 기판 쪽만 납땜"),
        ("470µF 35V 콘덴서의 − 띠 쪽 다리", "− 줄", "기판 뒷면 납땜"),
        ("F1, F2, F3 헤더의 1번 핀", "− 줄", "기판 뒷면 납땜"),
        ("1N4007 띠 없는 쪽 다리", "AOD4184 #3 파란 단자 ② 부하 −", "아래의 16AWG와 한 구멍"),
        ("팬 쪽 PCT-212 (−) 구멍 1", "AOD4184 #3 파란 단자 ② 부하 −", "16AWG 검정, 140cm"),
        ("가습실 팬 검은 선", "팬 쪽 PCT-212 (−) 구멍 2", "팬에 달린 선"),
        ("AOD4184 #3 파란 단자 ③ 전원 −", "− 줄", "16AWG 검정, 약 20cm"),
        ("팬 보드 − 줄 (5열)", "공통 GND 핀 4개 (1~4열 44행)", "기판 뒷면 납땜"),
        ("AOD4184 #3 초록 단자 GND", "쉴드 D6 G", "암 점퍼선")])
    y = s.pins(y, [
        ("챔버 P12 Pro #1 (F1)", "4번 PWM", "*쉴드 D11 S", "25kHz, 330Ω을 지남"),
        ("챔버 P12 Pro #2 (F2)", "4번 PWM", "*쉴드 D11 S", "F1과 F2의 수 핀을 점퍼선으로"),
        ("에어샤워 P12 Pro #3 (F3)", "4번 PWM", "*쉴드 D12 S", "25kHz, 330Ω을 지남"),
        ("챔버 P12 Pro #1 (F1)", "3번 TACH", "*쉴드 D18 S", "직렬 10kΩ을 지남"),
        ("챔버 P12 Pro #2 (F2)", "3번 TACH", "*쉴드 D19 S", "직렬 10kΩ을 지남"),
        ("에어샤워 P12 Pro #3 (F3)", "3번 TACH", "*쉴드 D2 S", "직렬 10kΩ을 지남"),
        ("AOD4184 #3 초록 단자", "PWM", "*쉴드 D6 S", "가습실 팬")])
    s.head(30, y + 12, "알아 둘 것", 18)
    y = s.dots(34, y + 42, (
        "DC 암-탈피선은 두 가닥이 모두 검정이에요. 점선 무늬가 +, 글씨가 −이고 12.15V였어요 (12/24 실측, 부하 없음).",
        "P12 Pro 플러그의 가이드(튀어나온 줄)는 1~3번 쪽이고, 4번(PWM)은 가이드 바깥이에요. 헤더 1번 옆에 검정 점을 찍어요.",
        "기판의 구멍은 서로 떨어져 있어서 +12V 줄과 − 줄은 뒷면에서 납으로 이어 만들어요.",
        SHIELD,
        "풀업 10kΩ은 직렬 10kΩ보다 팬 쪽(3번 핀)에 붙여요. +12V에 이으면 Mega 핀이 망가져요.",
        "직렬 10kΩ은 12V가 잘못 닿아도 Mega 핀에 약 0.65mA만 흐르게 막아요 (계산).",
        "330Ω은 D11에 1개, D12에 1개예요. 12V가 4번에 잘못 닿아도 Mega 핀 전류가 34mA를 넘지 않아요 (계산, 한계 40mA).",
        "F1과 F2의 속도 선은 수 핀 2개(앞면 11열 14행, 11열 24행)를 암-암 점퍼선 1개로 이어요. 따로 돌리려면 이 점퍼선을 빼요.",
        "공통 GND 핀은 1번 쉴드 D13의 G, 2번 서보 보드, 3번 센서 레일, 4번 비움이에요. 12V 10A 두 대의 −는 꽂지 않아요.",
        "1N4007은 납땜하지 않고 다리를 AOD4184 #3의 파란 단자 ①(은색 띠)과 ②에 선과 함께 물려요. 반대로 달면 합선돼요.",
        "140cm 선은 팬 자리가 정해진 뒤에 잘라요. 그 전에는 팬에 달린 선을 PCT-213 구멍 2(빨강)와 ②(검정)에 바로 이어요.",
        "퓨즈는 2A로 시작해요. 끊기면 합선부터 다시 재고, 합선이 없으면 3A로 바꿔요. 3A보다 크게는 쓰지 않아요.",
        "입력 PCT-212 2개에는 1.2cm 벗긴 선을 꽂아요. 납이 묻은 끝은 잘라 내요. +와 −에 하나씩 써요."), 14.5)
    return s, y + 8


def usb_rows(line: str, rail: str) -> tuple[Row, Row, Row]:
    return (("SRM05020의 USB-A 구멍", "USB-A 탈피 케이블 플러그", "그대로 꽂음"),
            ("USB-A 탈피 케이블 빨강", line, "케이블 선"), ("USB-A 탈피 케이블 검정", rail, "케이블 선"))


def servo(rev: dict) -> tuple[Page, float]:
    s = Page("5V3A_서보보드_배선도", 1000, "④ 서보용 5V 3A 어댑터(COK-2310): 서보 보드", d.caption(rev, "SG90 5개, SF006C 2개, 만능기판 #1"))
    s.facts("서보용 5V 3A", "없음 (어댑터가 막음)", "플랩 3개 0.6A, 걸리면 2.0A", "GND 핀 1개를 이어요", True)
    yp, yn = 150.0, 330.0
    s.part(30, 124, 108, 232, TEAL, ("*COK-2310", "5V 3.1A", "", "USB-A 구멍", "1개만 써요"), 13.5)
    s.sign(150, yp - 14, "p", yn - 14)
    s.wire([(138, yp), (975, yp)], "p")
    s.wire([(138, yn), (975, yn)], "n")
    s.text(700, yp - 15, "5V 줄", 14, STY["p"][0], "middle", 700)
    s.text(700, yn + 17, "GND 줄", 14, STY["n"][0], "middle", 700)
    for i, t in enumerate((("470µF", "25V"),) * 4):
        s.cap(188 + i * 58, yp, yn, t)
    for i, (h, pin, lab) in enumerate(SERVOS):
        x = 412 + i * 82
        s.wire([(x + 36, yp), (x + 36, 184)], "p")
        s.wire([(x + 36, 296), (x + 36, yn)], "n")
        s.dot(x + 36, yp, "p")
        s.dot(x + 36, yn, "n")
        s.part(x, 184, 73, 112, GRAY, (f"*{h}", *lab.split("|"), *(("SF006C",) if h in SF006C else ()), f"*{pin}"), 13.5)
    s.wire([(925, yn), (925, 366)], "n")
    s.dot(925, yn, "n")
    s.part(870, 366, 110, 44, GREEN, ("*공통 GND", "핀 2번"), 13.5)
    # 5핀 헤더 하나
    y0 = 436.0
    s.rule(y0 - 10)
    s.head(30, y0 + 16, "5핀 헤더 (H1~H7이 모두 같아요)")
    s.part(30, y0 + 42, 130, 136, GRAY, ("*SG90, SF006C", "*3핀 플러그"))
    for i, (t, k, to) in enumerate((("갈색", "n", "1번 = GND 줄 (검정 점을 찍는 쪽)"), ("빨강", "p", "2번 = 5V 줄"), ("주황", "s", "3번 = 4번 = 5번 → 4번에 암-암 점퍼선 → 쉴드의 S 핀 (D26 ~ D30, D38, D39)"))):
        y = y0 + 68 + i * 42
        s.wire([(160, y), (330, y)], k)
        s.text(245, y - 12, t, 13.5, STY[k][0], "middle", 700)
        s.text(340, y, to, 14, STY[k][0], "start", 700)
    s.legend(y0 + 204, "pns")
    s.dy = 0
    y = s.plus(y0 + 286, [
        ("COK-2310의 USB-A 구멍", "USB-A 탈피 케이블 플러그", "그대로 꽂음"),
        ("USB-A 탈피 케이블 빨강", "서보 보드 5V 줄", "기판 뒷면 납땜"),
        ("5V 줄", "470µF 25V 콘덴서 4개의 긴 다리 (+)", "기판 뒷면 납땜"),
        ("5V 줄", "H1~H7 헤더의 2번 핀", "기판 뒷면 납땜"),
        ("H1~H7 헤더의 2번 핀", "SG90, SF006C 빨간 선", "서보 플러그를 꽂음")])
    y = s.minus(y, [
        ("USB-A 탈피 케이블 검정", "서보 보드 GND 줄", "기판 뒷면 납땜"),
        ("470µF 25V 콘덴서 4개의 − 띠 쪽 다리", "GND 줄", "기판 뒷면 납땜"),
        ("H1~H7 헤더의 1번 핀", "GND 줄", "기판 뒷면 납땜"),
        ("SG90, SF006C 갈색 선", "H1~H7 헤더의 1번 핀", "서보 플러그를 꽂음"),
        ("서보 보드 GND 줄", "서보 보드 GND 핀 5개 (57행)", "기판 뒷면 납땜"),
        ("서보 보드 GND 핀 1개 (57행)", "팬 보드의 공통 GND 핀 2번", "암-암 점퍼선")])
    y = s.pins(y, [(f"{h} {lab.replace('|', ' ')} {servo_name(h)}", "주황 선 (헤더 3번 → 4번)", f"*쉴드 {pin} S", f"합쳐서 {cm}cm") for (h, pin, lab), cm in zip(SERVOS, (115, 80, 80, 60, 100, 60, 135))])
    s.head(30, y + 12, "알아 둘 것", 18)
    y = s.dots(34, y + 42, (
        "콘덴서 4개는 케이블이 들어오는 자리에 나란히 달아요 (합 1,880µF). 회색 − 띠는 모두 GND 줄 쪽이에요.",
        "콘덴서를 4개보다 늘리지 않아요. 켜는 순간 COK-2310에서 나오는 전류가 커져요.",
        "기판의 구멍은 서로 떨어져 있어서 5V 줄과 GND 줄은 뒷면에서 납으로 이어 만들어요.",
        "USB-A 탈피 케이블은 50cm 이상으로 써요. COK-2310의 남는 USB-A 구멍은 비워 둬요.",
        "3.1A가 USB-A 구멍 하나에서 다 나오는지는 라벨에 없어요. 플랩 3개가 움직일 때 4.5V 이상인지 재요 (확인 필요).",
        "잇기 전에 빨강이 +인지 재요. SG90 1개씩 움직일 때 5.20~5.44V였어요 (12/24 실측, H1~H7).",
        "57행의 GND 핀 5개 가운데 1개는 팬 보드의 공통 GND 핀으로 가고, 나머지는 아두이노를 더 쓸 때 G를 꽂는 자리예요.",
        "안쪽 문(H5)과 바깥문(H6)은 SF006C예요. 색과 꽂는 자리는 SG90과 같고, 4.8V부터 쓰는 서보라 4.8V 이상인지 재요.",
        "서보 플러그를 쉴드에 바로 꽂지 않아요. 헤더 4번 핀의 점퍼선만 쉴드 S로 가고, 그 핀의 V와 G는 비워 둬요.",
        "리턴 플랩 3개가 함께 움직여도 되는 전원이에요. 지금 코드는 한 번에 1개씩 움직여요.",
        "이 보드의 5V는 SRM05020이나 쉴드의 V와 잇지 않아요."), 14.5)
    return s, y + 8


SF006C = ("H5", "H6")     # 문 서보. 나머지는 SG90


def servo_name(h: str) -> str:
    return "SF006C" if h in SF006C else "SG90"


SERVOS = (("H1", "D26", "외기 문"), ("H2", "D27", "리턴|플랩 1"), ("H3", "D38", "리턴|플랩 2"), ("H4", "D39", "리턴|플랩 3"), ("H5", "D28", "안쪽 문"), ("H6", "D29", "바깥문"), ("H7", "D30", "가습실|문"))
RAIL = {"S5": ("MQ-135", "A2"), "S6": ("MQ-135", "A4"), "S8": ("PPD42NS", "D25"), "S9": ("SDP810", "D20, D21"), "S10": ("HC-SR04", "D34, D35"), "LCD #2": ("나가기", "D47, D48"), "LCD #3": ("들어가기", "D31, D32")}


def sensor_rail(rev: dict, sensors: dict[str, dict]) -> tuple[Page, float]:
    s = Page("5V2A_센서레일_배선도", 1000, "⑤ SRM05020: 센서 레일", d.caption(rev, "5V 센서 5개, LCD1602 2개, 쉴드에 꽂는 PM-G7, S13, S14, S15"))
    s.facts("SRM05020", "없음 (충전기가 막음)", "약 0.5A (계산)", "레일 −를 이어요", True)
    yp, yn = 150.0, 310.0
    s.part(30, 124, 108, 212, TEAL, ("*SRM05020", "5V 2A", "", "USB-A", "탈피 케이블", "빨강, 검정"), 13.5)
    s.sign(150, yp - 14, "p", yn - 14)
    s.wire([(138, yp), (985, yp)], "p")
    s.wire([(138, yn), (985, yn)], "n")
    s.text(560, yp - 15, "레일 +", 14, STY["p"][0], "middle", 700)
    s.text(560, yn + 17, "레일 −", 14, STY["n"][0], "middle", 700)
    s.cap(184, yp, yn, ("100µF", "50V"))
    s.cap(238, yp, yn, ("0.1µF", "(104)"), False)
    for i, (sid, (part, pin)) in enumerate(RAIL.items()):
        x = 272 + i * 88
        s.wire([(x + 37, yp), (x + 37, yp + 28)], "p")
        s.wire([(x + 37, yn - 28), (x + 37, yn)], "n")
        s.dot(x + 37, yp, "p")
        s.dot(x + 37, yn, "n")
        s.part(x, yp + 28, 74, 104, WHITE, (f"*{sid}", part, *(f"*{t}" for t in pin.split(", "))), 12.5)
        s.rect(x, yp + 28, 74, 7, sensors[sid]["color"] if sid in sensors else "#1c7ed6", "none")
    s.wire([(925, yn), (925, 346)], "n")
    s.dot(925, yn, "n")
    s.part(870, 346, 110, 44, GREEN, ("*공통 GND", "핀 3번"), 13.5)
    # 쉴드에 바로 꽂는 작은 기판
    y0 = 414.0
    s.rule(y0 - 10)
    s.head(30, y0 + 16, "문 닫힘 S14, S15와 누수 S13: 전원과 신호를 모두 쉴드에서")
    y = y0 + 84
    for x, pins, part, legs in ((30, ("*쉴드", "S14는 D22", "S15는 D24"), ("*S14, S15", "KY-021", "리드 스위치"), ("V → 가운데", "G → −", "S ← S")),
                                (520, ("*쉴드", "S13은 A3"), ("*S13", "Water Sensor", "빨간 기판"), ("V → +", "G → −", "S ← S"))):
        s.part(x, y - 46, 110, 92, PURPLE, pins, 13.5)
        s.part(x + 260, y - 46, 120, 92, WHITE, part, 13.5)
        for dy, k, t in zip((-30, 0, 30), "pns", legs):
            s.wire([(x + 110, y + dy), (x + 260, y + dy)], k)
            s.text(x + 185, y + dy - 10, t, 13, STY[k][0], "middle", 700)
    s.para(30, y + 72, ("문에 붙인 네오디뮴 자석이 가까워지면 KY-021 안의 두 쇠판이 붙어 LOW가 돼요 (확인 필요).", "S13은 바깥 물받이 바닥에서 줄무늬 쪽만 아래로 가게 놓아요."), 14)
    y += 60
    # PM-G7 전원 (레일이 아니라 쉴드)
    s.rule(y + 50)
    s.head(30, y + 76, "S7 PM-G7: 전원과 신호를 모두 쉴드 D17에서")
    y += 142
    s.part(30, y - 46, 130, 92, PURPLE, ("*Mega Sensor", "*Shield V2.0", "D17"), 13.5)
    s.part(330, y - 46, 130, 92, WHITE, ("*S7", "PM-G7", "RX는 비움"), 13.5)
    for dy, k, t in ((-30, "p", "V → VCC"), (0, "n", "G → GND"), (30, "s", "S ← TX")):
        s.wire([(160, y + dy), (330, y + dy)], k)
        s.text(245, y + dy - 10, t, 13, STY[k][0], "middle", 700)
    s.para(490, y - 24, ("PPD42NS와 5V를 나눠 써요. PPD42NS는 센서 레일,", "PM-G7은 쉴드의 5V예요. 레일의 −와 쉴드의 G는", "이어져 있고, 레일의 +와 쉴드의 V는 잇지 않아요."), 14)
    s.legend(y + 74, "pns")
    y += 12
    s.dy = 0
    a, b, c = usb_rows("센서 레일 +", "센서 레일 −")
    v = "점퍼선 빨강"
    y = s.plus(y + 144, [
        a, b,
        ("레일 + (케이블이 들어오는 자리)", "100µF 50V 콘덴서의 긴 다리 (+)", "콘덴서 다리"),
        ("레일 + (케이블이 들어오는 자리)", "0.1µF(104) 콘덴서 한쪽 다리", "앞뒤 구분 없음"),
        ("레일 +", "S5, S6 MQ-135의 VCC", v),
        ("레일 +", "S8 PPD42NS의 +5V (3번)", v),
        ("레일 +", "S9 SDP810의 VDD (2번)", v),
        ("레일 +", "S10 HC-SR04의 VCC", v),
        ("레일 +", "LCD1602 #2, #3 I2C 백팩의 VCC", v),
        ("쉴드 D17 V (5V)", "S7 PM-G7의 VCC", "선 125cm"),
        ("쉴드 A3 V (5V)", "S13 Water Sensor의 +", "선 130cm"),
        ("쉴드 D22 V (5V)", "S14 KY-021의 가운데 핀", "선 75cm"),
        ("쉴드 D24 V (5V)", "S15 KY-021의 가운데 핀", "선 95cm")])
    g = "점퍼선 검정"
    y = s.minus(y, [
        c,
        ("100µF 50V 콘덴서의 − 띠 쪽 다리", "레일 −", "콘덴서 다리"),
        ("0.1µF(104) 콘덴서 다른 쪽 다리", "레일 −", "앞뒤 구분 없음"),
        ("S5, S6 MQ-135의 GND", "레일 −", g),
        ("S8 PPD42NS의 GND (1번)", "레일 −", g),
        ("S9 SDP810의 GND (3번)", "레일 −", g),
        ("S10 HC-SR04의 GND", "레일 −", g),
        ("LCD1602 #2, #3 I2C 백팩의 GND", "레일 −", g),
        ("센서 레일 −", "팬 보드의 공통 GND 핀 3번", "암-수 점퍼선"),
        ("S7 PM-G7의 GND", "쉴드 D17 G", "선 125cm"),
        ("S13 Water Sensor의 −", "쉴드 A3 G", "선 130cm"),
        ("S14 KY-021의 −", "쉴드 D22 G", "선 75cm"),
        ("S15 KY-021의 −", "쉴드 D24 G", "선 95cm")])
    y = s.pins(y, [
        ("S5 가스-외기, MQ-135", "AO (아날로그)", "*쉴드 A2 S", "선 130cm"),
        ("S6 가스-청정, MQ-135", "AO (아날로그)", "*쉴드 A4 S", "선 105cm"),
        ("S7 먼지-청정, PM-G7", "TX", "*쉴드 D17 S (RX2)", "선 125cm, RX는 비움"),
        ("S8 먼지-외기, PPD42NS", "P1 (4번)", "*쉴드 D25 S", "선 145cm"),
        ("S9 차압, SDP810", "SDA (4번)", "*쉴드 D20 S", "선 75cm"),
        ("S9 차압, SDP810", "SCL (1번)", "*쉴드 D21 S", "선 75cm"),
        ("S10 사람-에어샤워실, HC-SR04", "TRIG", "*쉴드 D34 S", "선 95cm"),
        ("S10 사람-에어샤워실, HC-SR04", "ECHO", "*쉴드 D35 S", "선 95cm"),
        ("LCD1602 #2, 안쪽 모형 RC522 바로 위", "SDA", "*쉴드 D47 S", "선 110cm"),
        ("LCD1602 #2, 안쪽 모형 RC522 바로 위", "SCL", "*쉴드 D48 S", "선 110cm"),
        ("LCD1602 #3, 바깥문 옆 바깥면", "SDA", "*쉴드 D31 S", "선 65cm"),
        ("LCD1602 #3, 바깥문 옆 바깥면", "SCL", "*쉴드 D32 S", "선 65cm"),
        ("S13 누수-가습실, Water Sensor", "S", "*쉴드 A3 S", "선 130cm, 젖을 때 값은 재서 정함"),
        ("S14 문 닫힘-바깥문, KY-021", "S", "*쉴드 D22 S", "선 75cm, LOW = 닫힘"),
        ("S15 문 닫힘-안쪽 문, KY-021", "S", "*쉴드 D24 S", "선 95cm, LOW = 닫힘")])
    s.head(30, y + 12, "알아 둘 것", 18)
    y = s.dots(34, y + 42, (
        "레일에 꽂은 센서 5개와 LCD1602 2개는 신호 선만 쉴드 S로 가요. 쉴드의 V와 G에는 VCC와 GND를 꽂지 않아요.",
        "S7 PM-G7, S13, S14, S15는 전원도 쉴드에서 받아요. 메가 쉴드 자리로는 아직 재지 않았어요 (확인 필요).",
        "KY-021은 S, 가운데, − 순서예요. 자석이 오기 전에는 문 구멍 옆 벽의 은박지 두 조각을 S와 −에 이어 써요.",
        "Water Sensor는 물 높이를 재는 데 쓰지 않아요. 물에 닿았는지만 봐요. 부품이 있는 위쪽은 젖지 않게 해요.",
        SHIELD,
        "PM-G7은 신호가 3.3V예요. PM-G7의 RX에는 5V를 넣지 않아요.",
        "SDP810과 PPD42NS의 핀 번호는 제조사 문서의 번호예요. MQ-135, HC-SR04는 기판에 적힌 글자를 보고 꽂아요.",
        "SDP810 값이 끊기면 4.7kΩ이나 10kΩ을 쉴드 D20의 S와 V 사이, D21의 S와 V 사이에 하나씩 더 달아요.",
        "LCD1602 2개는 주소가 같아도 돼요. 핀을 따로 써서 서로 섞이지 않아요. SDP810의 D20, D21에는 잇지 않아요.",
        "LCD1602 I2C 백팩의 핀은 기판에 적힌 GND, VCC, SDA, SCL 글자를 보고 한 가닥씩 꽂아요.",
        "S1 AHT20+BMP280은 3.3V 센서라 이 레일에 꽂지 않아요. Raspberry Pi 4에 이어요 (그림 ⑥).",
        "MB-102의 레일이 가운데에서 끊겨 있으면 +끼리, −끼리 점퍼선으로 이어요."), 14.5)
    return s, y + 8


LEDS = (("RGB LED #1 상태 표시", "D41, D42, D43", ""),)


def pi_mega(rev: dict) -> tuple[Page, float]:
    s = Page("5V3A_라즈베리파이_메가_배선도", 1000, "⑥ W&T 5V 3A: Raspberry Pi 4와 Arduino Mega 2560", d.caption(rev, "S1, RC522 2개, 부저, 쉴드, RGB LED, 황색등 2개, 버튼, 터치 센서"))
    s.facts("W&T 5V 3A", "없음", "최대 3A", "쉴드 D13의 G를 이어요", True)
    y0 = 108.0
    s.part(30, y0 + 12, 150, 76, TEAL, ("*W&T 5V 3A", "USB-C 충전기"))
    s.arrow([(180, y0 + 50), (330, y0 + 50)], STY["p"][0], 4)
    s.text(252, y0 + 32, "USB-C", 14, d.INK, "middle", 700)
    s.text(252, y0 + 70, "+와 −가 한 줄", 13, d.GRAY, "middle")
    s.rect(330, y0, 340, 350, "#fff4e6", "#c25e00", 1.5, 8)
    s.text(500, y0 + 20, "Raspberry Pi 4 (물리 핀 번호)", 15, "#c25e00", "middle", 700)
    s.part(30, y0 + 130, 190, 138, ("#e3f4f7", d.TEAL), ("*S1 메인 센서", "AHT20+BMP280", "5V 금지"))
    for i, (t, p, k) in enumerate((("VIN", "1 (3.3V)", "v"), ("GND", "9", "n"), ("SDA", "3 (GPIO2)", "s"), ("SCL", "5 (GPIO3)", "s"))):
        y = y0 + 150 + i * 32
        s.wire([(220, y), (330, y)], k)
        s.text(275, y - 11, t, 13, STY[k][0], "middle", 700)
        s.text(340, y, p, 13.5)
    s.part(30, y0 + 284, 190, 58, WHITE, ("*부저 KY-012", "가운데 핀은 비움"), 13.5)
    for i, (t, p, k) in enumerate((("S", "11 (GPIO17)", "s"), ("−", "14", "n"))):
        y = y0 + 300 + i * 28
        s.wire([(220, y), (330, y)], k)
        s.text(275, y - 10, t, 13, STY[k][0], "middle", 700)
        s.text(340, y, p, 13.5)
    s.part(790, y0 + 30, 180, 200, ("#f0ecfd", PURPLE[1]), ("*RFID RC522 #1", "들어가기 (조작부 오른쪽)", "", "5V 금지"), 13.5)
    for i, (t, p, k) in enumerate((("3.3V", "17", "v"), ("GND", "20", "n"), ("SDA", "24 (GPIO8)", "s"), ("SCK", "23 (GPIO11)", "s"), ("MOSI", "19 (GPIO10)", "s"), ("MISO", "21 (GPIO9)", "s"), ("RST", "22 (GPIO25)", "s"))):
        y = y0 + 48 + i * 27
        s.wire([(670, y), (790, y)], k)
        s.text(730, y - 10, t, 13, STY[k][0], "middle", 700)
        s.text(660, y, p, 13.5, d.INK, "end")
    s.part(790, y0 + 268, 180, 62, ("#f0ecfd", PURPLE[1]), ("*RFID RC522 #2", "나가기 (조작부 왼쪽)"), 13.5)
    s.wire([(880, y0 + 230), (880, y0 + 268)], "s")
    s.text(872, y0 + 249, "SDA 뺀 6선", 13, d.INK, "end", 600)
    s.wire([(670, y0 + 284), (790, y0 + 284)], "s")
    s.text(730, y0 + 273, "SDA", 13, STY["s"][0], "middle", 700)
    s.text(660, y0 + 284, "26 (GPIO7)", 13.5, d.INK, "end")
    # Mega
    y1 = y0 + 410
    s.arrow([(500, y0 + 350), (500, y1)], d.INK, 4)
    s.text(514, y0 + 378, "USB A-B: 전원과 통신", 14, d.INK, "start", 700)
    s.part(330, y1, 340, 400, PURPLE, ())
    s.text(500, y1 + 20, "Mega 2560 + Mega Sensor Shield V2.0", 15, PURPLE[1], "middle", 700)
    for i, (n, pins, _) in enumerate(LEDS):
        y = y1 + 62 + i * 56
        for j, c in enumerate(("#d02b2b", "#2b8a3e", "#1864ab")):
            yy = y - 18 + j * 10
            s.path([(670, yy), (790, yy)], c, 2)
        s.wire([(670, y + 17), (790, y + 17)], "n")
        s.text(660, y - 9, f"{pins}의 S", 13.5, d.INK, "end", 700)
        s.text(660, y + 14, f"{pins.split(',')[0]}의 G", 13.5, d.INK, "end", 700)
        s.part(702, y - 25, 56, 35, AMBER, ("*330Ω", "×3"), 12.5)
        s.part(790, y - 22, 180, 44, WHITE, (f"*{n.split()[0]} {n.split()[1]} {n.split()[2]}", " ".join(n.split()[3:])), 13.5)
    for q, (pin, fill, lines) in enumerate((("D33", ("#ffe3e3", d.RED), ("*비상 정지 시연 버튼", "YFROBOT", "Sensor Module A2")),
                                            ("D37", WHITE, ("*터치 센서", "SMARTKIT", "황색등을 켜고 끔")),
                                            ("D49, D4", ("#fff3bf", "#e67700"), ("*황색등 1, 2", "YFROBOT", "RGBLED Module")))):
        for j, (t, k) in enumerate((("V", "p"), ("G", "n"), ("S", "s"))):
            yy = y1 + 138 + q * 92 + j * 27
            s.wire([(670, yy), (790, yy)], k)
            s.text(730, yy - 10, t, 13, STY[k][0], "middle", 700)
            s.text(660, yy, f"{pin}의 {t}", 13.5, d.INK, "end", 700)
        s.part(790, y1 + 124 + q * 92, 180, 82, fill, lines, 13.5)
    s.part(30, y1 + 40, 190, 52, GREEN, ("*팬 보드의", "*공통 GND 핀 1번"))
    s.wire([(220, y1 + 66), (330, y1 + 66)], "n")
    s.text(340, y1 + 66, "D13의 G", 13.5, d.INK, "start", 700)
    s.para(30, y1 + 118, ("핀 4개: 1번 쉴드 D13의 G,", "2번 서보 보드 GND,", "3번 센서 레일 −, 4번 비움"), 13.5)
    s.text(880, y1 + 104, "검은 선 = LED의 공통 핀 (−)", 13.5, STY["n"][0], "middle", 700)
    s.legend(y1 + 440, "pnsv")
    s.dy = 0
    y = s.plus(y1 + 522, [
        ("W&T 5V 3A의 USB-C 플러그", "Raspberry Pi 4의 USB-C 전원 단자", "+와 −가 한 줄"),
        ("Raspberry Pi 4의 USB-A 단자", "Mega 2560의 USB-B 단자", "USB A-B, 통신도 함께"),
        ("파이 1번 (3.3V)", "S1 AHT20+BMP280의 VIN", "3.3V, 90cm"),
        ("파이 17번 (3.3V)", "RC522 #1의 3.3V", "3.3V, 60cm"),
        ("RC522 #1의 3.3V", "RC522 #2의 3.3V", "3.3V, 30cm"),
        ("쉴드 D33 V (5V)", "비상 정지 시연 버튼의 V", "5V, 65cm"),
        ("쉴드 D37 V (5V)", "터치 센서 SMARTKIT의 V", "5V, 60cm"),
        ("쉴드 D49 V (5V)", "황색등 1의 V", "5V, 85cm"),
        ("쉴드 D4 V (5V)", "황색등 2의 V", "5V, 85cm")])
    y = s.minus(y, [
        ("S1 AHT20+BMP280의 GND", "파이 9번 (GND)", "90cm"),
        ("RC522 #1의 GND", "파이 20번 (GND)", "60cm"),
        ("RC522 #2의 GND", "RC522 #1의 GND", "30cm"),
        ("부저 KY-012의 −", "파이 14번 (GND)", "80cm"),
        *((f"{n[:10]}의 공통 핀 (공통 음극)", f"쉴드 {p.split(',')[0]} G", c or "신호선") for n, p, c in LEDS),
        ("비상 정지 시연 버튼의 G", "쉴드 D33 G", "65cm"),
        ("터치 센서 SMARTKIT의 G", "쉴드 D37 G", "60cm"),
        ("황색등 1의 G", "쉴드 D49 G", "85cm"),
        ("황색등 2의 G", "쉴드 D4 G", "85cm"),
        ("쉴드 D13 G", "팬 보드의 공통 GND 핀 1번", "암-암 점퍼선")])
    y = s.pins(y, [
        ("S1 AHT20+BMP280", "SDA", "*파이 3번 (GPIO2)", ""),
        ("S1 AHT20+BMP280", "SCL", "*파이 5번 (GPIO3)", ""),
        ("RC522 #1", "SDA (CS)", "*파이 24번 (GPIO8)", ""),
        ("RC522 #1", "SCK", "*파이 23번 (GPIO11)", ""),
        ("RC522 #1", "MOSI", "*파이 19번 (GPIO10)", ""),
        ("RC522 #1", "MISO", "*파이 21번 (GPIO9)", ""),
        ("RC522 #1", "RST", "*파이 22번 (GPIO25)", "IRQ는 비움"),
        ("RC522 #2", "SDA (CS)", "*파이 26번 (GPIO7)", "선 70cm"),
        ("RC522 #2", "SCK, MOSI, MISO, RST", "RC522 #1의 같은 핀", "선 30cm"),
        ("부저 KY-012", "S", "*파이 11번 (GPIO17)", "선 80cm, 가운데 핀은 비움"),
        *((n, "R, G, B (330Ω을 하나씩 지남)", f"*쉴드 {p} S", c) for n, p, c in LEDS),
        ("비상 정지 시연 버튼", "S", "*쉴드 D33 S", "LOW = 누름"),
        ("터치 센서, SMARTKIT", "S", "*쉴드 D37 S", "선 60cm"),
        ("황색등 1, YFROBOT RGBLED Module", "S", "*쉴드 D49 S", "선 85cm"),
        ("황색등 2, YFROBOT RGBLED Module", "S", "*쉴드 D4 S", "선 85cm")])
    s.head(30, y + 12, "알아 둘 것", 18)
    y = s.dots(34, y + 42, (
        "S1과 RC522에는 3.3V만 넣어요. 5V를 넣으면 파이 핀이 망가져요.",
        "안쪽 문 옆의 RC522 하나는 모형이라 선을 잇지 않아요.",
        "Mega는 파이의 USB로 켜져요. 파이 GND와 Mega GND는 이 USB로 이미 이어져 있어요.",
        "쉴드의 V는 Mega의 5V예요. NTC용 10kΩ 2개(①, ②), 회전수 풀업(③), PM-G7과 S13 ~ S15(⑤), 버튼, 터치 센서, 황색등에만 써요.",
        "비상 정지 시연 버튼은 쉴드 D33에서 V, G, S를 모두 받아요. 센서 레일에는 잇지 않아요. 안쪽 버튼 2개는 모형이라 선이 없어요.",
        "이 버튼은 메가 코드가 멈추는 시연용이에요. 전원을 끊을 때는 멀티탭 전체 스위치를 꺼요.",
        "황색등은 저항 없이 V, G, S를 바로 꽂아요. 신호 한 가닥으로 색을 받는 것으로 보여요 (확인 필요). 시작 색은 R 255, G 100, B 0이에요.",
        "부저는 조치 경보가 났을 때만 울려요. 파이 핀이 3.3V라 소리가 작으면 자리를 다시 봐요 (확인 필요).",
        SHIELD,
        "쉴드의 파란 2구 단자와 Bluetooth, LCD, SD 자리는 비워 두고, 단자 옆 점퍼는 꽂힌 채로 둬요 (확인 필요).",
        "공통 양극 RGB LED라면 공통 핀을 G 대신 같은 핀의 V에 이어요.",
        "안쪽 카메라 OV5647은 모형이라 잇지 않아요."), 14.5)
    return s, y + 8


def shield(cell: str, leg: str = "S") -> list[str]:
    """표 칸 "쉴드 D41, D42 S"에서 핀 번호. leg = G, V, S 가운데 하나."""
    hit = re.match(r"\*?쉴드 ([DA]\d+(?:, [DA]\d+)*) ([GVS])\b", cell)
    return hit[1].split(", ") if hit and hit[2] == leg else []


def check_pins(pages: list[Page]) -> list[str]:
    """전체_핀맵.md의 핀이 어댑터 그림 6장 가운데 딱 한 장에 있는지."""
    text = PINMAP.read_text("utf-8")
    mega, pi = text.split("## 🖥")
    want: dict[str, str] = {}
    for ln in mega.splitlines():
        c = ln.split("|")
        if len(c) > 3 and re.match(r"\s*[DA]\d", c[1]) and "비움" not in c[2]:
            want.update({f"Mega {p}": c[2] for p in re.findall(r"[DA]\d+", c[1])})
    for ln in pi.splitlines():
        c = ln.split("|")
        if len(c) > 5 and re.match(r"\s*\d+", c[3]):
            pin = int(re.match(r"\s*(\d+)", c[3])[1])
            want[f"파이 {pin}번"] = c[1]
    have: dict[str, set[str]] = {}
    for s in pages:
        for r in s.allrows:
            for cell in r[:3]:
                for p in shield(cell):
                    have.setdefault(f"Mega {p}", set()).add(s.name)
                for p in re.findall(r"파이 \d+번", cell):
                    have.setdefault(p, set()).add(s.name)
    out = [f"전체_핀맵.md의 {p}이 어댑터 그림에 없음" for p in want if p not in have]
    out += [f"{p}은 전체_핀맵.md에 없음 ({', '.join(have[p])})" for p in have if p not in want]
    return out + [f"{p}이 두 장에 있음: {', '.join(sorted(n))}" for p, n in have.items() if len(n) > 1]


def sheets(doc: dict) -> list[tuple[Wires, float]]:
    rev = {**doc["rev"], "date": DATE}
    sensors = {m.part_id(o): o for o in doc["objects"] if o.get("badge") and m.part_id(o).startswith("S")}
    pages = [kit(rev, 1), kit(rev, 2), fanboard(rev), servo(rev), sensor_rail(rev, sensors), pi_mega(rev)]
    pages[0][0].small += check_pins([p for p, _ in pages])
    return [overview(rev), *pages]


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else d.OUT
    for sh, h in sheets(m.load_doc()):
        print(sh.save(h, out))


if __name__ == "__main__":
    main()
