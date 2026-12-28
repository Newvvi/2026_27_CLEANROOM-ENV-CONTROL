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

WOOD, STRIP, FAN, FILT = "#e9c46a", "#f4e3b5", "#74c0fc", "#ced4da"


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
    zs = of(objs, "20", "필터 주름")
    sh.path([(X(b["x"]), Z(b["z"] + (b["sz"] / 2 if i % 2 else -b["sz"] / 2))) for i, b in enumerate(zs)], "#868e96", 2.5)
    for x in sorted({b["x"] for b in of(objs, "20", "노즐 구멍")}):
        sh.path([(X(x - 0.5), Z(-10)), (X(x + 0.5), Z(-10))], "#fff", 5)
        sh.arrow([(X(x), Z(-9.7)), (X(x), Z(-7))], d.BLUE, 2.2)
    fan, fil = m.one(objs, "20", "P12 Pro"), zs[0]
    for t, z in (("P12 Pro (바깥 공기를 밀어 넣음)", fan["z"]), ("필터 (갈아 끼움)", fil["z"]), ("구멍 25개", -11.3)):
        sh.text(X(23.9), Z(z), t, 14, d.INK, "end", 600)
    # 배기 그릴
    for b in of(objs, "19", "배기 그릴"):
        sh.path([(X(38), Z(b["z"] - b["sz"] / 2)), (X(38), Z(b["z"] + b["sz"] / 2))], d.ORANGE, 8)
        if b["z"] < 0:
            sh.text(X(38) + 16, Z(b["z"] + 2.3), "배기 그릴 ×2", 14, d.ORANGE, weight=600)
    # 문 · 도는 자리 (경첩은 뒤쪽)
    r = 10 * s
    for x in (24, 38):
        sh.raw(f'<path d="M{X(x):.1f} {Z(5.5):.1f}A{r:.1f} {r:.1f} 0 0 1 {X(x) - r * (0.7 if x == 24 else 1):.1f} {Z(-4.5) + r * (0.714 if x == 24 else 0):.1f}" fill="none" stroke="{d.RED}" stroke-width="1.5" stroke-dasharray="6 5"/>')
        sh.path([(X(x), Z(-4.5)), (X(x), Z(5.5))], d.RED, 7)
    sh.text(X(23.5), Z(-5.6), "안쪽 문", 16, d.RED, "end", 700)
    sh.text(X(38) + 16, Z(-3.4), "바깥문", 16, d.RED, weight=700)
    sh.text(X(20.4), Z(-8.6), "B 청정 구역", 15, d.BLUE, "middle", 700)
    # 서는 자리 · 센서 · RFID · LED
    st = m.one(objs, "19", "서는 자리")
    rect(st, "#ffd43b")
    sh.para(X(st["x"]), Z(st["z"]) - 10, ("서는", "자리"), 15, d.INK, "middle", 700)
    us = m.one(objs, "S10")
    rect(us, "#364fc7")
    sh.text(X(us["x"] + us["sx"] / 2) + 8, Z(us["z"]) - 2, "S10 초음파", 14, "#364fc7", weight=600)
    mock, r2, arm, l2 = m.one(objs, "18-3"), m.one(objs, "18-2"), m.one(objs, "26", "LCD1602 #2 받침 팔"), m.one(objs, "26", "LCD1602 #2 (나가기")
    rect(arm, STRIP)
    cs = m.corners(l2)
    sh.poly([(X(cs[k][0]), Z(cs[k][2])) for k in (0, 1, 5, 4)], "#1c7ed6")
    rect(mock, "#fff", d.PURPLE)
    rect(r2, d.PURPLE, "none")
    sh.text(X(15), Z(8.8), "LCD #2 (안쪽): WAIT", 14, d.RED, "end", 700)
    sh.path([(X(15.2), Z(8.6)), (X(16.2), Z(8.6))], d.RED, 1.2)
    sh.text(X(15), Z(6.4), "RC522 모형 (LCD 아래)", 14, d.PURPLE, "end", 600)
    sh.path([(X(15.2), Z(6.2)), (X(23.4), Z(6.2))], d.PURPLE, 1.2)
    sh.text(X(17.2), Z(10.5), "RC522 #2 (정면 바깥면, 나가기)", 14, d.PURPLE, "end", 600)
    # 바깥문 쪽은 LCD가 RFID 바로 위라 겹쳐 보여요 (RFID를 LCD 위에 덧그림)
    for nm, pid, side_, an, c, word, who in (("LCD1602 #3", "18", 1, "start", d.GREEN, "LCD #3: ENTER", "RC522 #1 (들어가기)"),):
        b, r2 = m.one(objs, "26", nm), m.one(objs, pid)
        rect(b, "#1c7ed6")
        rect(r2, d.PURPLE, "none")
        x, y = X(b["x"] + side_ * b["sx"] / 2) + side_ * 8, Z(max(b["z"], 8.0 if side_ > 0 else 0)) - 6
        sh.text(x, y, word, 14, c, an, 700)
        sh.text(x, y + 19, who, 14, d.PURPLE, an, 600)
    # 비상 정지 버튼 3개 (누를 수 있는 것은 바깥 1개)
    b1, b2, b3 = m.one(objs, "31", "YFROBOT"), m.one(objs, "31-2", "YFROBOT"), m.one(objs, "31-3", "노란")
    for b, cap in ((b1, m.one(objs, "31", "단추")), (b2, m.one(objs, "31-2", "단추")), (b3, m.one(objs, "31-3", "동그라미"))):
        rect(b, "#ffd43b" if b is b3 else "#1864ab")
        sh.rect(X(cap["x"]) - cap["sy"] / 2 * s, Z(cap["z"]) - cap["sz"] / 2 * s, cap["sy"] * s, cap["sz"] * s, d.RED, d.INK, 1)
    sh.path([(X(39.7), Z(b1["z"])), (X(40.6), Z(b1["z"] - 1.6)), (X(41.2), Z(b1["z"] - 1.6))], d.RED, 1.2)
    sh.text(X(41.4), Z(b1["z"] - 1.6), "비상 정지 시연 버튼 (메가 D33)", 14, d.RED, weight=700)
    sh.text(X(b2["x"] + 1.6), Z(b2["z"]) - 3, "버튼 모형 (선 없음)", 14, d.RED, weight=600)
    sh.text(X(15), Z(4.6), "직접 만든 버튼 모형", 14, d.RED, "end", 600)
    sh.path([(X(15.2), Z(4.4)), (X(22.6), Z(b3["z"] - 0.4))], d.RED, 1.2)
    # 계단 (위에서 본 모습 · 앞 세 단)
    for i in range(3):
        sh.rect(X(38) + 128 + i * 2 * s, Z(-5), 2 * s, 10 * s, "#f1e3bd", "#a08040")
    sh.text(X(38) + 128 + 3 * s, Z(-5.8), "바깥 계단", 14, "#8a6d1f", "middle", 600)
    sh.text(X(38) + 128 + 3 * s, Z(6), "(10단 중 3단만)", 13, d.GRAY, "middle")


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
    rect(m.one(objs, "20", "필터 주름 1"), FILT)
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
    sh.rect(Z(st["z"] - 1.6), Y(20), 3.2 * s, 12 * s, "#ffd43b", "#f08c00", 1.5, 14, "6 5", 0.6)
    sh.text(Z(st["z"]), Y(14), "사람", 15, d.INK, "middle", 700)
    g1, g2 = of(objs, "19", "배기 그릴")[:2]
    fr = max((g1, g2), key=lambda b: b["z"])
    sh.arrow([(Z(3.2), Y(18)), (Z(fr["z"]), Y(18)), (Z(fr["z"]), Y(fr["y"] + fr["sy"] / 2) - 3)], d.ORANGE, 2.6, round_=20)
    sh.num(Z(fr["z"]), Y(fr["y"]), "4", 12)
    sh.text(Z(0), Y(23.2), "D 에어샤워실", 15, d.BLUE, "middle", 700)
    # 순서 번호
    f, p = m.one(objs, "20", "필터 주름 1"), m.one(objs, "20", "P12 Pro")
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
    sh.head(30, y + 32, "바람이 지나가는 길 (옆에서 자른 모습)")
    end = side(sh, objs, 100, y + 96, 13.5)
    x, yy = 580.0, y + 84
    for n, t, lines in (("1", "P12 Pro (메가 D12)", ("뒷벽 밖에서 바깥 공기를 밀어 넣어요.",)),
                        ("2", "필터", ("바깥 먼지를 걸러요. 남는 HEPA나 마스크", "필터를 써요. 틀 둘레는 글루건으로 막아요.")),
                        ("3", "구멍 25개 (Ø1)", ("바람이 고르게 나와 사람에게 닿아요.",)),
                        ("4", "배기 그릴 2개", ("바깥문 양옆 벽 아래에서 밖으로 나가요.",))):
        sh.num(x, yy, n, 12)
        sh.text(x + 24, yy, t, 16, weight=700)
        yy = sh.para(x + 24, yy + 24, lines, 14.5, d.GRAY) + 14
    sh.para(x - 10, yy + 6, ("P12 Pro와 필터 사이, 필터와 구멍 벽 사이는", "2cm씩 비워요. 상자 깊이는 9.5cm예요."), 14.5)
    # 높이표
    y = end + 40
    sh.rule(y)
    sh.head(30, y + 32, "붙이는 높이 (cm, 에어샤워실 바닥에서 부품 아래쪽까지)")
    fl = 8.0
    low = lambda o: m.f1(o["y"] - o["sy"] / 2 - fl)     # noqa: E731
    r1, mk, r2 = (m.one(objs, k) for k in ("18", "18-3", "18-2"))
    l2, l3 = m.one(objs, "26", "LCD1602 #2 (나가기"), m.one(objs, "26", "LCD1602 #3")
    rows = ((f"RC522 #1: {low(r1)}", "바깥문 옆 바깥면"), (f"LCD1602 #3: {low(l3)}", "RC522 #1 바로 위"), (f"RC522 모형: {low(mk)}", "안쪽 문 옆 안쪽 면"),
            (f"LCD1602 #2: {low(l2)}", "모형 바로 위"), (f"RC522 #2: 책상에서 {m.f1(r2['y'] - r2['sy'] / 2 + 2)}", "정면 바깥면 아래쪽"), (f"SF006C 2개: {low(m.one(objs, '15', '서보'))}", "두 문 위, 경첩 쪽"),
            (f"비상 정지 시연 버튼: {low(m.one(objs, '31', 'YFROBOT'))}", "바깥문 옆 바깥면, 경첩 쪽"), (f"버튼 모형 (에어샤워실): {low(m.one(objs, '31-2', 'YFROBOT'))}", "안쪽 문 옆, S10 초음파 위"),
            (f"버튼 모형 (청정 구역): {low(m.one(objs, '31-3', '노란'))}", "안쪽 문 옆, 모형 RC522 위"))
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
