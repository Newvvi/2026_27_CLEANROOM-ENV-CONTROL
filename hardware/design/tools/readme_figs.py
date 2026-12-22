#!/usr/bin/env python3
"""첫 화면(README.md)에 넣는 그림 3장 → docs/images/readme_section.svg · readme_system.svg · readme_airlock.svg

처음 보는 사람이 5초 안에 읽게 단순하게 그려요. 구역 크기는 3D 설계에서 읽고, 안의 부품은 자리만 맞춘 약도예요.
실행: python3 hardware/design/tools/readme_figs.py [--out docs/images]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import draw as d
import model as m

W = 1200
AIR = "#1c6fb8"
CLEAN, UP, LOW, SHOWER = "#e3f2fd", "#eef3f8", "#dfe8f1", "#fff1dc"


def section(doc: dict) -> tuple[d.Sheet, float]:
    """옆에서 자른 단면 + 공기가 도는 길 + 목표값."""
    objs = m.visible(doc)
    z = {n: m.aabb(m.zone(objs, n)) for n in ("A 상류 챔버", "분배 공간", "B 청정 구역", "C 하부 리턴", "D 에어샤워실")}
    st = [m.aabb(o) for o in m.by_part(objs, "28")]
    sh = d.Sheet("readme_section", W, "클린룸 모형: 공기가 도는 길", "", 30)
    s, ox, oy = 9.0, 150.0, 118.0
    X = lambda x: ox + x * s            # noqa: E731
    Y = lambda y: oy + (72.5 - y) * s   # noqa: E731

    def room(n: str, fill: str) -> None:
        (x0, y0, _), (x1, y1, _) = z[n]
        sh.rect(X(x0), Y(y1), (x1 - x0) * s, (y1 - y0) * s, fill, d.INK, 3)
    room("A 상류 챔버", UP)
    room("분배 공간", UP)
    room("C 하부 리턴", LOW)
    room("B 청정 구역", CLEAN)
    room("D 에어샤워실", SHOWER)
    # 재순환 주름관
    c = "#9db4c8"
    sh.path([(X(0), Y(4)), (X(-7), Y(4)), (X(-7), Y(71)), (X(0), Y(71))], d.INK, 34, round_=26)
    sh.path([(X(0) + 2, Y(4)), (X(-7), Y(4)), (X(-7), Y(71)), (X(0) + 2, Y(71))], c, 28, round_=26)
    # 막힌 벽을 가르는 층 (P12 Pro · HEPA)
    sh.rect(X(0), Y(37.5), 24 * s, 2.5 * s, "#cfd8e3", d.INK, 1.5)
    for x in (6, 18):
        sh.rect(X(x - 5.4), Y(37.5) + 2, 10.8 * s, 2.5 * s - 4, "#4dabf7", d.INK, 1.2, 4)
    for x in (6, 16.8):
        sh.text(X(x), Y(36.25), "P12 Pro", 15, d.INK, "middle", 700)
    sh.rect(X(0), Y(30), 24 * s, 2 * s, "#b197fc", d.INK, 1.5)
    sh.text(X(12), Y(29), "HEPA 필터", 15, "#fff", "middle", 700)
    # 상류 챔버 안
    sh.rect(X(0.6), Y(69.3), 36.8 * s, 1.7 * s, "#fff", d.INK, 1.2, 2)
    sh.text(X(13), Y(68.45), "프리필터", 14.5, d.INK, "middle", 600)
    for y, fill, t in ((60, "#a5d8ff", ("제습", "쿨링 키트")), (45, "#ffc9c9", ("재가열", "쿨링 키트"))):
        sh.box(X(29), Y(y + 4.2), 9 * s, 8.4 * s, t, fill, d.INK, 15)
    sh.box(X(1), Y(59), 13.5 * s, 9.5 * s, ("가습실", "(젖은 심지)"), "#b2f2bb", d.INK, 15)
    # 외기 구멍
    sh.path([(X(27), Y(72.5)), (X(35), Y(72.5))], "#fff", 5)
    # 리턴 플랩
    for x in (4.5, 10.5, 16):
        sh.path([(X(x - 2.6), Y(8)), (X(x + 2.6), Y(8))], LOW, 5)
        sh.path([(X(x) - 9, Y(8) + 16), (X(x) + 9, Y(8) - 16)], d.ORANGE, 5)
    # 문과 계단
    for x in (24, 38):
        sh.path([(X(x), Y(22)), (X(x), Y(8))], "#e8590c", 8)
    for (a0, b0, _), (a1, b1, _) in sorted(st, key=lambda q: q[0][1]):
        a0 = max(38.5, min(a0, 38.5) if a0 < 40.5 else a0)   # 카드 선이 지나는 홈은 그리지 않음
        sh.rect(X(a0), Y(b1), (a1 - a0) * s, (b1 - b0) * s, "#f1e3bd", "#8a6d1f", 1)
    sh.path([(X(-12), Y(-2)), (X(63), Y(-2))], d.GRAY, 3)
    # 사람 (에어샤워실)
    px = X(31)
    sh.circle(px, Y(17.4), 11, "#868e96")
    sh.rect(px - 11, Y(15.8), 22, 7.8 * s, "#868e96", "none", rx=9)
    # 바람
    aw = 5
    sh.arrow([(X(31), Y(72.5) - 38), (X(31), Y(70.2))], AIR, aw)
    sh.arrow([(X(20), Y(66.4)), (X(20), Y(39))], AIR, aw)
    sh.arrow([(X(27.6), Y(66.4)), (X(27.6), Y(48)), (X(22.4), Y(42))], AIR, 3.4, round_=18)
    for x in (4, 12, 20):
        sh.arrow([(X(x), Y(34.4)), (X(x), Y(30.4))], AIR, 3.4)
    for x in (3, 9, 15, 21):
        sh.arrow([(X(x), Y(27.2)), (X(x), Y(13.2 if x != 21 else 13.2))], AIR, 3.4)
    sh.arrow([(X(20.6), Y(4.2)), (X(1.5), Y(4.2))], AIR, aw)
    sh.arrow([(X(-7), Y(12)), (X(-7), Y(30))], "#fff", aw)
    sh.arrow([(X(-7), Y(48)), (X(-7), Y(62))], "#fff", aw)
    # 번호
    for t, x, y in (("1", 33.6, 74.6), ("2", 17, 63), ("3", 21.8, 36.25), ("4", 21.8, 29), ("5", 18, 23.6), ("6", 20.2, 8), ("7", 22.2, 4.2), ("8", -7, 39)):
        sh.num(X(x), Y(y), t, 14, AIR, "#fff", "#fff", 16)
    # 구역 이름
    for t, x, y, an in (("A 상류 챔버", 1.2, 64.4, "start"), ("B 청정 구역", 12, 19.8, "middle"), ("D 에어샤워실", 31, 24.6, "middle")):
        sh.text(X(x), Y(y), t, 19 if t[0] == "B" else 17, d.INK, an, 700, halo=True)
    sh.text(X(0.8), Y(1.7), "C 하부 리턴", 15, d.INK, "start", 700)
    sh.text(X(31), Y(5), "빈 공간", 14.5, d.GRAY, "middle")
    sh.text(X(38) + 14, Y(17), "바깥문", 15, d.ORANGE, "start", 700)
    sh.text(X(54), Y(6.2), "바깥 계단", 15, "#7a5f17", "middle", 700)
    sh.text(X(31) - 24, Y(72.5) - 28, "바깥 공기", 16, AIR, "end", 700)
    # 오른쪽 글
    x, y = 660.0, 128.0
    steps = (("1", "바깥 공기가 위에서 들어와요"), ("2", "먼지를 거르고 온도와 습도를 맞춰요"), ("3", "P12 Pro 팬 2개가 아래로 밀어요"), ("4", "HEPA 필터가 작은 먼지를 걸러요"),
             ("5", "청정 구역을 위에서 아래로 지나요"), ("6", "리턴 플랩 3개로 빠져나가요"), ("7", "하부 리턴에 모여요"), ("8", "주름관을 타고 올라가 다시 돌아요"))
    for t, line in steps:
        sh.num(x + 14, y, t, 14, AIR, "#fff", "#fff", 16)
        sh.text(x + 40, y, line, 19)
        y += 38
    y += 14
    sh.rect(x, y, 500, 168, "#e3f2fd", "#90b8dc", 1.5, 10)
    sh.text(x + 22, y + 28, "청정 구역 목표", 18, d.INK, "start", 700)
    for i, (k, v, why) in enumerate((("온도", "21 ± 1°C", ""), ("습도", "45 ± 5%", ""), ("차압", "+10 ~ 15Pa", "바깥보다 높게, 먼지가 못 들어옴"))):
        yy = y + 64 + i * 34
        sh.text(x + 22, yy, k, 18, d.GRAY)
        sh.text(x + 78, yy, v, 21, AIR, "start", 700)
        sh.text(x + 206, yy, why, 16, d.GRAY)
    base = Y(-2)
    sh.text(X(-12), base + 26, f"설계 {doc['rev']['ver']} · 청정 구역 안쪽 24 × 20 × 20cm · 전체 높이 74.5cm · 앞에서 잘라 본 약도", 15, d.GRAY)
    return sh, base + 52


def system(doc: dict) -> tuple[d.Sheet, float]:
    """센서 → 메가 → 파이 → 브라우저."""
    sh = d.Sheet("readme_system", W, "한눈에 보는 시스템", "", 30)
    top, h = 96.0, 300.0

    def col(x: float, w: float, title: str, sub: str, lines: tuple[str, ...], fill: str, line: str) -> None:
        sh.rect(x, top, w, h, fill, line, 2, 12)
        sh.text(x + w / 2, top + 32, title, 20, d.INK, "middle", 700)
        sh.text(x + w / 2, top + 60, sub, 16, line, "middle", 700)
        sh.path([(x + 18, top + 82), (x + w - 18, top + 82)], line, 1)
        sh.para(x + 20, top + 110, lines, 17, d.INK, gap=1.75)
    col(30, 220, "센서 15개", "재기", ("온도, 습도, 기압", "차압", "먼지, 가스", "방열판 온도", "사람, 문 닫힘", "물 샘"), "#f1f8f4", "#2b8a3e")
    col(350, 250, "Arduino Mega 2560", "바로 제어", ("0.1초마다 판단", "출입문 2개, 공기 문 5개", "P12 Pro 팬 3개", "펠티어 소자 2개", "가습실 팬", "이상하면 스스로 끔"), "#f3f0ff", "#6741d9")
    col(700, 250, "Raspberry Pi 4", "모으고 보여 주기", ("1초마다 기록", "경보", "관제 화면", "RFID 카드", "S1 온습도 센서 읽기", "사람 위치 (외부 카메라)"), "#fff4e6", "#c25e00")
    col(1030, 140, "브라우저", "보기", ("노트북", "휴대폰"), "#e7f5ff", "#1864ab")
    mid = top + 190
    sh.arrow([(254, mid), (346, mid)], "#2b8a3e", 5)
    sh.text(300, mid - 22, "측정값", 16, "#2b8a3e", "middle", 700)
    sh.arrow([(604, mid - 34), (696, mid - 34)], "#6741d9", 5)
    sh.arrow([(696, mid + 34), (604, mid + 34)], "#c25e00", 5)
    sh.text(650, mid - 58, "상태", 16, "#6741d9", "middle", 700)
    sh.text(650, mid, "USB 시리얼", 15.5, d.INK, "middle", 700)
    sh.text(650, mid + 58, "요청", 16, "#c25e00", "middle", 700)
    sh.arrow([(954, mid), (1026, mid)], d.BLUE, 5, both=True)
    sh.text(990, mid - 24, "Wi-Fi", 16, d.BLUE, "middle", 700)
    y = top + h + 40
    sh.text(W / 2, y, "안전 판단은 Mega가 해요. Raspberry Pi 4가 멈춰도 자동 운전은 이어져요.", 20, d.INK, "middle", 700)
    sh.text(W / 2, y + 32, "메인 온습도 센서 S1은 Raspberry Pi 4가 읽어 Mega로 보내요. 공기 문은 리턴 플랩 3개, 외기 문, 가습실 문이에요.", 16, d.GRAY, "middle")
    return sh, y + 62


def airlock(doc: dict) -> tuple[d.Sheet, float]:
    """들어가는 순서 6칸."""
    sh = d.Sheet("readme_airlock", W, "청정 구역에 들어가는 순서", "", 30)
    pw, ph, gx, gy, ox, oy = 366.0, 236.0, 21.0, 26.0, 30.0, 92.0
    # (제목, 설명, 바깥문 열림, 안쪽 문 열림, 사람 자리 0 밖 · 1 에어샤워 · 2 청정, 바람)
    frames = (("카드를 대요", "바깥문 옆 RFID", 0, 0, 0, 0), ("바깥문이 열려요", "안쪽 문은 닫힌 채", 1, 0, 0, 0), ("들어가면 닫혀요", "초음파로 사람을 확인", 0, 0, 1, 0),
              ("바람을 쐬어요", "뒷벽 구멍에서 10초, 그리고 3초 쉬기", 0, 0, 1, 1), ("안쪽 문이 열려요", "바깥문은 닫힌 채", 0, 1, 1, 0), ("청정 구역에 들어가요", "안쪽 문도 닫혀요", 0, 0, 2, 0))
    for i, (t, sub, out, inn, who, wind) in enumerate(frames):
        x, y = ox + (i % 3) * (pw + gx), oy + (i // 3) * (ph + gy)
        sh.rect(x, y, pw, ph, "#fff", d.LINE, 1.5, 10)
        sh.num(x + 28, y + 28, str(i + 1), 15, d.INK, "#fff", d.INK, 17)
        sh.text(x + 54, y + 28, t, 20, d.INK, "start", 700)
        sh.text(x + 54, y + 56, sub, 16, d.GRAY)
        fx, fy, fh = x + 18, y + 80, 104.0
        wo, wd, wb = 92.0, 118.0, 120.0
        a, b = fx + wo, fx + wo + wd
        sh.rect(a, fy, wd, fh, SHOWER, "none")
        sh.rect(b, fy, wb, fh, CLEAN, "none")
        sh.path([(a, fy), (b + wb, fy), (b + wb, fy + fh), (fx, fy + fh)], d.INK, 3)
        for wx, open_ in ((a, out), (b, inn)):
            sh.path([(wx, fy), (wx, fy + 24)], d.INK, 5)
            if open_:
                sh.path([(wx, fy + 26), (wx + 34, fy + 40), (wx + 34, fy + fh - 12), (wx, fy + fh - 2)], d.GREEN, 3.5, close=True)
            else:
                sh.path([(wx, fy + 24), (wx, fy + fh)], d.RED, 8)
        px = (fx + wo / 2 - 4, a + wd / 2 + (12 if inn or wind else 6), b + wb / 2 + 6)[who]
        sh.circle(px, fy + 44, 10, "#495057")
        sh.rect(px - 10, fy + 57, 20, fh - 59, "#495057", "none", rx=8)
        if i == 0:
            sh.rect(a - 20, fy + 56, 11, 18, d.PURPLE, "none", rx=2)
        if wind:
            for k in range(3):
                sh.circle(a + 16, fy + 46 + k * 19, 5, d.INK)
                sh.arrow([(a + 21, fy + 46 + k * 19), (a + 52, fy + 46 + k * 19)], AIR, 3)
        for cx, name in ((fx + wo / 2 - 4, "바깥"), (a + wd / 2, "에어샤워실"), (b + wb / 2, "청정 구역")):
            sh.text(cx, fy + fh + 20, name, 15, d.GRAY, "middle")
    y = oy + 2 * ph + gy + 40
    sh.path([(ox + 8, y - 11), (ox + 8, y + 11)], d.RED, 8)
    sh.text(ox + 22, y, "닫힌 문", 16, d.RED, "start", 700)
    sh.path([(ox + 104, y - 11), (ox + 122, y - 5), (ox + 122, y + 9), (ox + 104, y + 11)], d.GREEN, 3, close=True)
    sh.text(ox + 132, y, "열린 문", 16, d.GREEN, "start", 700)
    sh.text(W - 34, y, "두 문은 절대 같이 열리지 않아요. 문이 닫힌 것은 은박지 접점으로 확인해요.", 20, d.INK, "end", 700)
    return sh, y + 34


def main() -> None:
    ap = argparse.ArgumentParser(description="README 그림")
    ap.add_argument("--out", type=Path, default=d.OUT)
    a = ap.parse_args()
    doc = m.load_doc()
    for f in (section, system, airlock):
        sh, h = f(doc)
        print(sh.save(h, a.out))


if __name__ == "__main__":
    main()
