#!/usr/bin/env python3
"""센서 레일 브레드보드 핀맵 → 도면_생성코드/svg/5V2A_센서레일_브레드보드_핀맵.svg (MB-102의 전원 줄 25구멍)

구멍 자리는 여기 HOLES에서 정해요. 무엇을 잇는지의 기준은 gen_wiring.py의 센서 레일 도면이에요.
실행하면 레일에 꽂는 부품과 신호 핀을 센서 레일 도면, 전체_핀맵.md와 견줘요.
실행: python3 도면_생성코드/gen_breadboard.py [그림을 둘 폴더]   (PNG와 PDF는 make_all.py가 만들어요)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))

import draw as d  # noqa: E402
import gen_wiring as g  # noqa: E402
import model as m  # noqa: E402

NAME = "5V2A_센서레일_브레드보드_핀맵"
N = 25                                              # MB-102 전원 줄은 가운데에서 끊겨 있고, 위쪽 반이 25구멍
Hole = tuple[str, str, str, str]                    # RAIL의 이름, + 구멍, − 구멍, 신호
HOLES: dict[int, Hole] = {
    1: ("", "USB-A 케이블 빨강", "USB-A 케이블 검정", ""),
    2: ("", "100µF 50V 긴 다리", "100µF 50V 띠 쪽 다리", ""),
    3: ("", "0.1µF(104) 한쪽 다리", "0.1µF(104) 다른 다리", ""),
    4: ("", "", "팬 보드 공통 GND 핀 3번", ""),
    5: ("S8", "S8 PPD42NS +5V (3번)", "S8 PPD42NS GND (1번)", "P1 (4번) → D25"),
    6: ("S2", "S2 DHT11 VCC", "S2 DHT11 GND", "신호 → D23"),
    7: ("S3", "S3 DHT11 VCC", "S3 DHT11 GND", "신호 → D36"),
    8: ("S4", "S4 DHT11 VCC", "S4 DHT11 GND", "신호 → D40"),
    9: ("S5", "S5 MQ-135 VCC", "S5 MQ-135 GND", "AO → A2"),
    10: ("S6", "S6 MQ-135 VCC", "S6 MQ-135 GND", "AO → A4"),
    11: ("S9", "S9 SDP810 VDD (2번)", "S9 SDP810 GND (3번)", "SDA (4번) → D20, SCL (1번) → D21"),
    12: ("S10", "S10 HC-SR04 VCC", "S10 HC-SR04 GND", "TRIG → D34, ECHO → D35"),
    13: ("LCD #2", "LCD1602 #2 VCC", "LCD1602 #2 GND", "SDA → D47, SCL → D48"),
    14: ("LCD #3", "LCD1602 #3 VCC", "LCD1602 #3 GND", "SDA → D31, SCL → D32"),
    16: ("황색등", "황색등 1 V", "황색등 1 R", "없음 (B는 비움)"),
    17: ("황색등", "", "황색등 1 G", ""),
    18: ("황색등", "황색등 2 V", "황색등 2 R", "없음 (B는 비움)"),
    19: ("황색등", "", "황색등 2 G", "")}


def check(s: d.Sheet, rail: g.Page) -> None:
    """레일 부품이 모두 있고, 신호 핀이 센서 레일 도면과 전체_핀맵.md와 같은지."""
    if missing := sorted(set(g.RAIL) ^ {h[0] for h in HOLES.values() if h[0]}):
        s.small.append(f"레일 부품이 센서 레일 도면과 다름: {missing}")
    book = {p: ln.split("|")[2] for ln in g.PINMAP.read_text("utf-8").split("## 🖥")[0].splitlines()
            if re.match(r"\|[ *]*[DA]\d", ln) for p in re.findall(r"\b[DA]\d+\b", ln.split("|")[1])}
    for key in g.RAIL:
        mine = {p: end for h in HOLES.values() if h[0] == key for end, p in re.findall(r"(\S+)(?: \(\d번\))? → ([DA]\d+)", h[3])}
        rows = [r for r in rail.pinrows if r[0].startswith(key + " ") or (key.startswith("LCD") and "LCD1602 " + key[4:] in r[0])]
        want = {p for r in rows for p in g.shield(r[2])}
        if set(mine) != want:
            s.small.append(f"{key}: 신호 핀이 센서 레일 도면과 다름 {sorted(mine)} ↔ {sorted(want)}")
        for p, end in mine.items():
            if key not in book.get(p, "").replace("LCD1602 ", "LCD "):
                s.small.append(f"{p}: 전체_핀맵.md에는 {key}가 아님")
            row = next((r for r in rows if p in g.shield(r[2])), None)
            if row and end not in row[1]:
                s.small.append(f"{p}: 센서 레일 도면에는 부품 쪽이 {row[1]}")


def board(s: d.Sheet, x: float, y: float) -> None:
    """MB-102 전체에서 쓰는 자리 (오른쪽 전원 줄의 위쪽 반)."""
    s.rect(x, y, 128, 250, "#f8f9fa", "#868e96", 1.4, 5)
    for rx in (x + 8, x + 102):
        for ry in (y + 10, y + 132):
            s.path([(rx, ry), (rx, ry + 108)], d.RED, 2)
            s.path([(rx + 18, ry), (rx + 18, ry + 108)], d.BLUE, 2)
            for i in range(N):
                for dx in (6, 12):
                    s.rect(rx + dx - 1.2, ry + 2 + i * 3.7 + i // 5 * 3.6, 2.4, 2.4, "#495057", "none")
    for i in range(30):
        for c in range(10):
            s.rect(x + 37 + c * 5 + c // 5 * 8, y + 12 + i * 7.8, 2, 2, "#ced4da", "none")
    s.rect(x + 97, y + 5, 30, 117, "none", d.ORANGE, 3, 4)


def sheet(rev: dict, rail: g.Page) -> tuple[d.Sheet, float]:
    s = d.Sheet(NAME, 1000, "센서 레일 브레드보드 핀맵 (MB-102)", d.caption(rev, "SRM05020 5V 2A, 멀티탭 5번"))
    board(s, 40, 104)
    s.head(200, 118, "쓰는 자리: 오른쪽 전원 줄의 위쪽 반, 25구멍", 18)
    s.dots(204, 152, (
        "빨간 줄이 왼쪽, 파란 줄이 오른쪽에 오게 놓아요. 맨 위 구멍이 1번이에요.",
        "빨간 줄이 +, 파란 줄이 −예요. 같은 번호의 +와 −에는 같은 부품을 꽂아요.",
        "이 보드는 전원 줄이 가운데에서 끊겨 있어요. 아래쪽 반에는 5V가 안 가요.",
        "가운데 구멍과 나머지 전원 줄은 비워 둬요.",
        "신호 선은 브레드보드를 거치지 않고 메가 쉴드의 S에 바로 꽂아요.",
        "S7 PM-G7은 여기에 꽂지 않아요. VCC, GND, TX를 메가 쉴드 D17의 V, G, S에 꽂아요.",
        "구멍 번호는 꽂는 순서를 맞추려고 붙인 것이에요. 같은 줄 안에서는 옮겨도 회로가 같아요."), 14.5)
    y0, st, xp, xn = 440.0, 31.0, 352.0, 420.0
    s.head(30, y0 - 46, "+ 쪽", 17)
    s.text(xn + 64, y0 - 46, "− 쪽", 17, d.INK, "start", 700)
    s.text(720, y0 - 46, "신호 → 메가 쉴드 S", 17, d.PURPLE, "start", 700)
    s.rect(xp - 36, y0 - 28, xn - xp + 72, (N - 1) * st + 56, "#f1f3f5", "#868e96", 1.4, 6)
    s.path([(xp - 24, y0 - 18), (xp - 24, y0 + (N - 1) * st + 18)], d.RED, 3.5)
    s.path([(xn + 24, y0 - 18), (xn + 24, y0 + (N - 1) * st + 18)], d.BLUE, 3.5)
    for i in range(1, N + 1):
        y = y0 + (i - 1) * st
        _, p, n, sig = HOLES.get(i, ("", "", "", ""))
        s.text((xp + xn) / 2, y, str(i), 13.5, d.INK if p or n else d.GRAY, "middle", 700 if p or n else 400)
        for t, x, side, col in ((p, xp, -1, d.RED), (n, xn, 1, d.INK)):
            if t:
                w = d.tw(t, 14) * 1.04 + 16
                far = x + side * 62
                s.path([(x, y), (far, y)], col, 2.4)
                s.rect(far if side > 0 else far - w, y - 12.5, w, 25, "#fff", col, 1.4, 5)
                s.text(far + side * w / 2, y, t, 14, col, "middle", 600)
            s.rect(x - 7, y - 7, 14, 14, col if t else "#ced4da", "none", rx=2)
        if sig:
            s.text(720, y, sig, 14, d.PURPLE if "→" in sig else d.GRAY, "start", 600)
        if not p and not n:
            s.text(xn + 62, y, "비움", 13, d.GRAY)
    check(s, rail)
    return s, y0 + (N - 1) * st + 50


def sheets(doc: dict) -> list[tuple[d.Sheet, float]]:
    rail = next(p for p, _ in g.sheets(doc) if p.name.startswith("5V2A_센서레일"))
    return [sheet(doc["rev"], rail)]


if __name__ == "__main__":
    for sh, h in sheets(m.load_doc()):
        print(sh.save(h, Path(sys.argv[1]) if len(sys.argv) > 1 else d.OUT))
