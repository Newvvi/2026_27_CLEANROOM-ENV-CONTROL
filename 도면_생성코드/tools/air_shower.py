#!/usr/bin/env python3
"""에어샤워 그림 — 위에서 본 자리 + 바람 길 (옆에서 자른 모습) → 도면_생성코드/svg/에어샤워실_도면.svg

자리는 3D 설계(design.json)에서 읽어요. 문을 여닫는 순서는 파트/통합관제/에어샤워실.md와 에어샤워실_출입순서.svg에 있어요.
실행: python3 도면_생성코드/tools/air_shower.py [--out 그림을 둘 폴더]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import draw as d
import model as m

WOOD, STRIP, FAN, FILT, PANEL = "#e9c46a", "#f4e3b5", "#74c0fc", "#ced4da", "#f1e9d6"


def of(objs: list[dict], pid: str, *starts: str) -> list[dict]:
    return [b for b in m.by_part(objs, pid) if b["name"].startswith(starts)]


def plan(sh: d.Sheet, objs: list[dict], ox: float, oy: float, s: float) -> None:
    """위에서 본 모습 · 가로 x, 세로 z (아래가 정면)."""
    X = lambda x: ox + (x - 17) * s        # noqa: E731
    Z = lambda z: oy + (z + 20) * s        # noqa: E731

    def rect(b: dict, fill: str, stroke: str = d.INK) -> None:
        sh.rect(X(b["x"] - b["sx"] / 2), Z(b["z"] - b["sz"] / 2), b["sx"] * s, b["sz"] * s, fill, stroke)
    sh.rect(X(17), Z(-10), 7 * s, 20 * s, "#e7f5ff", "none")
    sh.rect(X(24), Z(-10), 14 * s, 20 * s, "#fff4e6", "none")
    sh.path([(X(17), Z(-10)), (X(38), Z(-10)), (X(38), Z(10)), (X(17), Z(10))], d.INK, 4)
    sh.path([(X(24), Z(-10)), (X(24), Z(10))], d.INK, 4)
    # 팬 상자 (뒷벽 밖)
    for b in of(objs, "20", "안쪽 통 왼쪽", "안쪽 통 오른쪽", "필터 틀 왼쪽", "필터 틀 오른쪽", "바깥 통 왼쪽", "바깥 통 오른쪽"):
        rect(b, WOOD)
    for b in of(objs, "20", "받침 띠 왼쪽", "받침 띠 오른쪽"):
        rect(b, STRIP)
    rect(m.one(objs, "20", "P12 Pro"), FAN)
    fil = m.one(objs, "20", "마스크 필터")
    sh.path([(X(fil["x"] - fil["sx"] / 2), Z(fil["z"])), (X(fil["x"] + fil["sx"] / 2), Z(fil["z"]))], "#868e96", 3)
    for x in sorted({b["x"] for b in of(objs, "20", "노즐 구멍")}):
        sh.path([(X(x - 0.5), Z(-10)), (X(x + 0.5), Z(-10))], "#fff", 5)
        sh.arrow([(X(x), Z(-9.7)), (X(x), Z(-7))], d.BLUE, 2.2)
    fan = m.one(objs, "20", "P12 Pro")
    for t, z in (("P12 Pro (바깥 공기를 밀어 넣음)", fan["z"]), ("마스크 필터 한 장", fil["z"] - 0.5), ("구멍 25개", -10.9)):
        sh.text(X(23.9), Z(z), t, 14, d.INK, "end", 600)
    # 배기 그릴
    for b in of(objs, "19", "배기 그릴"):
        sh.path([(X(38), Z(b["z"] - b["sz"] / 2)), (X(38), Z(b["z"] + b["sz"] / 2))], d.ORANGE, 8)
        if b["z"] < 0:
            sh.text(X(38) + 16, Z(b["z"] + 2.3), "배기 그릴 ×2", 14, d.ORANGE, weight=600)
    # 문 · 도는 자리 (경첩은 뒤쪽)
    hz, he, _, _ = m.door_hole(objs, "15")
    r = (he - hz) * s
    for x in (24, 38):
        sh.raw(f'<path d="M{X(x):.1f} {Z(he):.1f}A{r:.1f} {r:.1f} 0 0 1 {X(x) - r * (0.7 if x == 24 else 1):.1f} {Z(hz) + r * (0.714 if x == 24 else 0):.1f}" fill="none" stroke="{d.RED}" stroke-width="1.5" stroke-dasharray="6 5"/>')
        sh.path([(X(x), Z(hz)), (X(x), Z(he))], d.RED, 7)
    sh.text(X(23.5), Z(hz - 1.1), "안쪽 문", 16, d.RED, "end", 700)
    sh.text(X(38) + 16, Z(0.5), "바깥문", 16, d.RED, weight=700)
    sh.text(X(20.4), Z(-8.6), "B 청정 구역", 15, d.BLUE, "middle", 700)
    # 서는 자리 · 센서 · RFID · LED
    st = m.one(objs, "19", "서는 자리")
    rect(st, "#ffd43b")
    sh.para(X(st["x"]), Z(st["z"]) - 10, ("서는", "자리"), 15, d.INK, "middle", 700)
    us = m.one(objs, "S10")
    rect(us, "#364fc7")
    sh.text(X(us["x"] + us["sx"] / 2) + 8, Z(us["z"]) - 2, "S10 초음파", 14, "#364fc7", weight=600)
    mock, l2 = m.one(objs, "18-3"), m.one(objs, "26", "LCD1602 #2 (나가기")
    rect(l2, "#1c7ed6")
    rect(mock, "#fff", d.PURPLE)
    sh.text(X(15), Z(8.8), "LCD #2 (안쪽): WAIT", 14, d.RED, "end", 700)
    sh.path([(X(15.2), Z(8.6)), (X(21.6), Z(8.6))], d.RED, 1.2)
    sh.text(X(15), Z(6.4), "RC522 모형 (LCD 바로 아래)", 14, d.PURPLE, "end", 600)
    sh.path([(X(15.2), Z(6.2)), (X(23.4), Z(6.2))], d.PURPLE, 1.2)
    l3 = m.one(objs, "26", "LCD1602 #3")
    rect(l3, "#1c7ed6")
    sh.text(X(l3["x"] + l3["sx"] / 2) + 8, Z(9.4), "LCD #3 (바깥): ENTER", 14, d.GREEN, "start", 700)
    sh.text(X(l3["x"] + l3["sx"] / 2) + 8, Z(7.4), "RC522 #1 (LCD 바로 아래)", 14, d.PURPLE, "start", 600)
    # 조작부 (정면 바깥면, 바닥 아래)
    f = m.one(objs, "29", "조작부 우드락")
    rect(f, PANEL)
    for pid, nm, c in (("18-2", "RC522 #2", d.PURPLE), ("31", "YFROBOT", "#1864ab"), ("33", "SMARTKIT", "#1864ab")):
        rect(m.one(objs, pid, nm), c, "none")
    sh.text(X(31), Z(11.2) + 16, "조작부: 바닥 아래 정면 (아래 그림)", 14, d.INK, "middle", 700)
    # 비상 정지 버튼 모형 2개 (누를 수 있는 것은 조작부의 1개)
    b2, b3 = m.one(objs, "31-2", "YFROBOT"), m.one(objs, "31-3", "노란")
    for b, cap in ((b2, m.one(objs, "31-2", "단추")), (b3, m.one(objs, "31-3", "동그라미"))):
        rect(b, "#ffd43b" if b is b3 else "#1864ab")
        sh.rect(X(cap["x"]) - cap["sy"] / 2 * s, Z(cap["z"]) - cap["sz"] / 2 * s, cap["sy"] * s, cap["sz"] * s, d.RED, d.INK, 1)
    sh.text(X(b2["x"] + 2.2), Z(b2["z"]) - 9, "버튼 모형 (선 없음)", 14, d.RED, weight=600)
    sh.text(X(15), Z(4.6), "직접 만든 버튼 모형", 14, d.RED, "end", 600)
    sh.path([(X(15.2), Z(4.4)), (X(22.6), Z(b3["z"] - 0.4))], d.RED, 1.2)
    # 계단 (위에서 본 모습 · 앞 세 단)
    sw = m.one(objs, "28", "1단")["sz"]
    for i in range(3):
        sh.rect(X(38) + 128 + i * 2 * s, Z(-sw / 2), 2 * s, sw * s, "#f1e3bd", "#a08040")
    sh.text(X(38) + 128 + 3 * s, Z(-sw / 2 - 0.8), "바깥 계단", 14, "#8a6d1f", "middle", 600)
    sh.text(X(38) + 128 + 3 * s, Z(sw / 2 + 1), "(10단 중 3단만)", 13, d.GRAY, "middle")


def panel(sh: d.Sheet, objs: list[dict], ox: float, oy: float, s: float) -> float:
    """조작부를 정면에서 본 모습 · 손대는 것 3개를 한 줄로."""
    f = m.one(objs, "29", "조작부 우드락")
    x0, y1 = f["x"] - f["sx"] / 2, f["y"] + f["sy"] / 2
    X = lambda x: ox + (x - x0) * s     # noqa: E731
    Y = lambda y: oy + (y1 - y) * s     # noqa: E731
    sh.rect(X(x0), Y(y1), f["sx"] * s, f["sy"] * s, PANEL, d.INK, 1.5)
    rows = (("18-2", "RC522 #2", ("RC522 #2", "나가기"), "#5f3dc4", "카드를 대면 나가는 순서가 시작돼요."),
            ("31", "YFROBOT", ("빨간", "버튼"), "#1864ab", "누르면 비상 정지예요. 관제 화면에서 풀어요."),
            ("33", "SMARTKIT", ("터치",), "#1c7ed6", "손대면 황색등을 켜고 꺼요."))
    base = Y(y1 - f["sy"])
    for pid, nm, t, c, _ in rows:
        b = m.one(objs, pid, nm)
        l, w, h = X(b["x"] - b["sx"] / 2), b["sx"] * s, b["sy"] * s
        sh.rect(l, Y(b["y"] + b["sy"] / 2), w, h, c, d.INK, 1, 4)
        if pid == "31":
            sh.circle(X(b["x"]), Y(b["y"]), 0.65 * s, d.RED, "#fff", 1.5)
        else:
            for i, u in enumerate(t):
                sh.text(X(b["x"]), Y(b["y"]) + (i - (len(t) - 1) / 2) * 21, u, 14, "#fff", "middle", 700)
        sh.path([(l, base), (l, base + 10)], d.PINK, 1.2)
        sh.text(l, base + 22, m.f1(b["x"] - b["sx"] / 2 - x0), 13, d.PINK, "middle")
    sh.text(X(x0), base + 44, "분홍 숫자 = 우드락 왼쪽 끝에서 부품 왼쪽까지 (cm)", 13, d.PINK)
    x = X(x0 + f["sx"]) + 34
    y = oy + 14
    names = ("RC522 #2 나가기 (파이)", "빨간 버튼 (메가 D33)", "SMARTKIT 터치 센서 (메가 D37)")
    for n, (_, _, _, _, u) in zip(names, rows):
        sh.text(x, y, n, 15.5, weight=700)
        sh.text(x, y + 22, u, 14, d.GRAY)
        y += 58
    sh.text(x, y, f"우드락 {m.f1(f['sx'])} × {m.f1(f['sy'])}cm. 선은 뒤쪽으로 빼요.", 14)
    return base + 58


def outer(sh: d.Sheet, objs: list[dict], ox: float, oy: float, s: float) -> float:
    """바깥문이 있는 오른벽을 밖에서 본 모습 · 왼쪽이 정면."""
    Z = lambda z: ox + (10 - z) * s     # noqa: E731
    Y = lambda y: oy + (28 - y) * s     # noqa: E731

    def rect(b: dict, fill: str, stroke: str = d.INK, rx: float = 0) -> None:
        sh.rect(Z(b["z"] + b["sz"] / 2), Y(b["y"] + b["sy"] / 2), b["sz"] * s, b["sy"] * s, fill, stroke, 1.2, rx)
    sh.rect(Z(10), Y(28), 20 * s, 28 * s, PANEL, d.INK, 1.5)
    sh.path([(Z(10), Y(8)), (Z(-10), Y(8))], d.GRAY, 1.2)
    za, zb, ya, yb = m.door_hole(objs, "17")
    sh.rect(Z(zb), Y(yb), (zb - za) * s, (yb - ya) * s, "#fff", d.RED, 2)
    sh.text(Z((za + zb) / 2), Y((ya + yb) / 2), "바깥문", 15, d.RED, "middle", 700)
    for b in of(objs, "19", "배기 그릴"):
        rect(b, "#ffd8a8", d.ORANGE)
        sh.text(Z(b["z"]), Y(b["y"]), "그릴", 13, d.INK, "middle")
    lcd, rf, sw, hole = m.one(objs, "26", "LCD1602 #3"), m.one(objs, "18"), m.one(objs, "S14", "리드 스위치"), m.one(objs, "24-3")
    rect(lcd, "#1c7ed6", rx=4)
    sh.text(Z(lcd["z"]), Y(lcd["y"]), "LCD1602 #3", 14, "#fff", "middle", 700)
    rect(rf, "#5f3dc4", rx=4)
    for i, u in enumerate(("RC522", "#1", "들어가기")):
        sh.text(Z(rf["z"]), Y(rf["y"]) + (i - 1) * 19, u, 14, "#fff", "middle", 700)
    rect(sw, "#1864ab")
    rect(hole, "#343a40")
    x = Z(-10) + 34
    low = lambda b: m.f1(b["y"] - b["sy"] / 2 - 8)     # noqa: E731
    rows = (("LCD1602 #3 (메가 D31, D32)", f"아래쪽이 에어샤워실 바닥에서 {low(lcd)}cm예요."),
            ("RC522 #1 들어가기 (파이)", f"LCD 바로 아래 {m.f1(lcd['y'] - lcd['sy'] / 2 - rf['y'] - rf['sy'] / 2)}cm. 카드를 대면 들어가는 순서가 시작돼요."),
            ("KY-021 (메가 D22)", "문이 닫혔는지 확인해요. 그림의 파란 네모예요."),
            (f"선 구멍 {m.f1(hole['sz'])} × {m.f1(hole['sy'])}cm", "RC522 #1에서 조작부의 #2로 가는 6가닥이 지나요."))
    y = Y(27)
    for t, u in rows:
        sh.text(x, y, t, 15.5, weight=700)
        sh.text(x, y + 22, u, 14, d.GRAY)
        y += 58
    sh.text(x, y, "바깥 계단은 그리지 않았어요. 왼쪽이 정면이에요.", 14)
    return Y(0) + 30


def side(sh: d.Sheet, objs: list[dict], ox: float, oy: float, s: float) -> float:
    """옆에서 자른 모습 · 왼쪽이 뒤 · 팬 상자의 순서를 보여 줌."""
    Z = lambda z: ox + (z + 20) * s     # noqa: E731
    Y = lambda y: oy + (24.6 - y) * s   # noqa: E731

    def rect(b: dict, fill: str, stroke: str = d.INK) -> None:
        sh.rect(Z(b["z"] - b["sz"] / 2), Y(b["y"] + b["sy"] / 2), b["sz"] * s, b["sy"] * s, fill, stroke)
    sh.rect(Z(-10), Y(24.6), 20 * s, 16.6 * s, "#fff4e6", "none")
    for b in of(objs, "20", "팬 상자 다리판 왼쪽"):
        rect(b, STRIP)
    for b in of(objs, "20", "안쪽 통 위", "안쪽 통 아래", "필터 틀 위", "필터 틀 아래", "바깥 통 위", "바깥 통 아래"):
        rect(b, WOOD)
    for b in of(objs, "20", "받침 띠 위", "받침 띠 아래"):
        rect(b, STRIP)
    rect(m.one(objs, "20", "P12 Pro"), FAN)
    rect(m.one(objs, "20", "마스크 필터"), FILT)
    for b in of(objs, "19", "바닥판", "바닥 받침 왼쪽"):
        rect(b, "#d9b98a")
    for b in of(objs, "19", "배기 그릴"):
        rect(b, "#ffd8a8" if b["z"] > 0 else "none", d.ORANGE)
    for z in (-10, 10):
        sh.path([(Z(z), Y(24.6)), (Z(z), Y(0))], d.INK, 5)
    sh.path([(Z(-20) - 40, Y(-2)), (Z(11), Y(-2))], d.GRAY, 3)
    sh.text(Z(11) + 8, Y(-2), "책상", 14, d.GRAY)
    ys = sorted({b["y"] for b in of(objs, "20", "노즐 구멍")})
    for y in ys:
        sh.path([(Z(-10), Y(y + 0.5)), (Z(-10), Y(y - 0.5))], "#fff", 7)
        sh.arrow([(Z(-9.6), Y(y)), (Z(-3), Y(y))], d.BLUE, 2.2)
    mid = Y(ys[len(ys) // 2])
    sh.arrow([(Z(-20) - 46, mid), (Z(-20) - 2, mid)], d.BLUE, 4)
    st = m.one(objs, "19", "서는 자리")
    sh.rect(Z(st["z"] - 1.6), Y(15), 3.2 * s, 7 * s, "#ffd43b", "#f08c00", 1.5, 14, "6 5", 0.6)
    sh.text(Z(st["z"]), Y(11.5), "사람", 15, d.INK, "middle", 700)
    g1, g2 = of(objs, "19", "배기 그릴")[:2]
    fr = max((g1, g2), key=lambda b: b["z"])
    sh.arrow([(Z(3.2), Y(18)), (Z(fr["z"]), Y(18)), (Z(fr["z"]), Y(fr["y"] + fr["sy"] / 2) - 3)], d.ORANGE, 2.6, round_=20)
    sh.num(Z(fr["z"]), Y(fr["y"]), "4", 12)
    sh.text(Z(0), Y(23.2), "D 에어샤워실", 15, d.BLUE, "middle", 700)
    # 순서 번호
    f, p = m.one(objs, "20", "마스크 필터"), m.one(objs, "20", "P12 Pro")
    for i, z in enumerate((p["z"], f["z"], -10), 1):
        sh.path([(Z(z), Y(24.6) - 6), (Z(z), Y(23.4))], d.INK, 1.2)
        sh.num(Z(z), Y(24.6) - 18, str(i), 12)
    return Y(-2)


def draw(doc: dict) -> tuple[d.Sheet, float]:
    objs = m.visible(doc)
    sh = d.Sheet("에어샤워실_도면", 1000, "에어샤워: 들어가는 사람의 먼지를 바람으로 떼는 방", d.caption(doc["rev"], "단위 cm"))
    sh.head(30, 124, "위에서 본 모습 (들어가는 중: 바깥 LCD만 ENTER)")
    plan(sh, objs, 250, 150, 21)
    y = 150 + 32.6 * 21 + 12
    sh.rule(y)
    sh.head(30, y + 32, "조작부: 손대는 것 3개를 한 줄로 (정면에서 본 모습)")
    y = panel(sh, objs, 40, y + 66, 34)
    sh.rule(y)
    sh.head(30, y + 32, "바깥문 옆: 들어가기 카드와 안내 LCD (오른쪽에서 본 모습)")
    y = outer(sh, objs, 60, y + 62, 17)
    sh.rule(y)
    sh.head(30, y + 32, "바람이 지나가는 길 (옆에서 자른 모습)")
    end = side(sh, objs, 100, y + 96, 13.5)
    x, yy = 580.0, y + 84
    for n, t, lines in (("1", "P12 Pro (메가 D12)", ("뒷벽 밖에서 바깥 공기를 밀어 넣어요.",)),
                        ("2", "마스크 필터", ("바깥 먼지를 걸러요. 덴탈 마스크를 펼친", "한 장이에요. 틀 둘레는 글루건으로 막아요.")),
                        ("3", "구멍 25개 (Ø1)", ("바람이 고르게 나와 사람에게 닿아요.",)),
                        ("4", "배기 그릴 2개", ("바깥문 양옆 벽 아래에서 밖으로 나가요.", "덴탈 마스크의 겉감 한 겹만 붙여요."))):
        sh.num(x, yy, n, 12)
        sh.text(x + 24, yy, t, 16, weight=700)
        yy = sh.para(x + 24, yy + 24, lines, 14.5, d.GRAY) + 14
    sh.para(x - 10, yy + 6, ("P12 Pro와 필터 사이, 필터와 구멍 벽 사이는", "2cm씩 비워요. 상자 깊이는 7cm예요."), 14.5)
    # 높이표
    y = end + 40
    sh.rule(y)
    sh.head(30, y + 32, "붙이는 높이 (cm, 에어샤워실 바닥에서 부품 아래쪽까지)")
    fl = 8.0
    low = lambda o: m.f1(o["y"] - o["sy"] / 2 - fl)     # noqa: E731
    mk = m.one(objs, "18-3")
    l2, l3 = m.one(objs, "26", "LCD1602 #2 (나가기"), m.one(objs, "26", "LCD1602 #3")
    rows = ((f"LCD1602 #3: {low(l3)}", "바깥문 옆 바깥면"), (f"RC522 #1: {low(m.one(objs, '18'))}", "LCD1602 #3 바로 아래"), (f"RC522 모형: {low(mk)}", "안쪽 문 옆 안쪽 면"),
            (f"LCD1602 #2: {low(l2)}", "모형 바로 위"), (f"SF006C 2개: {low(m.one(objs, '15', '서보'))}", "두 문 위, 경첩 쪽"),
            (f"버튼 모형 (에어샤워실): {low(m.one(objs, '31-2', 'YFROBOT'))}", "안쪽 문 옆, S10 초음파 위"),
            (f"버튼 모형 (청정 구역): {low(m.one(objs, '31-3', '노란'))}", "안쪽 문 옆, 모형 RC522 아래"))
    for i, (t, sub) in enumerate(rows):
        x, yy = 30 + (i % 3) * 320, y + 72 + (i // 3) * 56
        sh.text(x, yy, t, 16, weight=700)
        sh.text(x, yy + 23, sub, 14, d.GRAY)
    return sh, y + 236


def main() -> None:
    ap = argparse.ArgumentParser(description="에어샤워 그림")
    ap.add_argument("--out", type=Path, default=d.OUT)
    a = ap.parse_args()
    sh, h = draw(m.load_doc())
    print(sh.save(h, a.out))


if __name__ == "__main__":
    main()
