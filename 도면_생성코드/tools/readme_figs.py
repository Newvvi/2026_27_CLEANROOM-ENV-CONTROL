#!/usr/bin/env python3
"""저장소 첫 화면, 파트 페이지, AI 모델 개발의 그림 7장 → 도면_생성코드/svg/

  README.md              공기가_도는_길.svg (공기가 도는 길 · 누가 어디를 맡나) · 온도_습도_기압_제어.svg (온도 · 습도 · 기압 지키기)
  파트/공기청정        공기청정_동작.svg
  파트/온습도       온습도_동작.svg
  파트/통합관제      센서에서_화면까지.svg · 에어샤워실_출입순서.svg
  ai-model/README.md     사람감지_발전과정.svg (RC카의 사람 찾기가 노광 구역의 사람 감지가 되기까지)

첫 화면의 두 장에는 부품 이름, 개수, 목표 숫자처럼 바뀔 수 있는 것을 넣지 않아요 (AGENTS.md 7장).
구역 크기는 3D 설계에서 읽고, 안의 부품은 자리만 맞춘 약도예요.
실행: python3 도면_생성코드/tools/readme_figs.py [--out 그림을 둘 폴더]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import draw as d
import model as m

W = 1200
AIR = "#1c6fb8"
CLEAN, UP, LOW, SHOWER, PANEL = "#e3f2fd", "#eef3f8", "#dfe8f1", "#fff1dc", "#f1e9d6"
# 파트 색 (진한 색, 옅은 색): 공기·청정 · 온습도 · 통합·관제
P_AIR, P_TH, P_INT = (AIR, "#d0e6fa"), ("#2b8a3e", "#d3f0d9"), ("#c25e00", "#ffe3c2")


def section(doc: dict) -> tuple[d.Sheet, float]:
    """옆에서 자른 단면 + 공기가 도는 길 + 누가 어디를 맡나."""
    objs = m.visible(doc)
    z = {n: m.aabb(m.zone(objs, n)) for n in ("A 상류 챔버", "분배 공간", "B 청정 구역", "C 하부 리턴", "D 에어샤워실")}
    st = [m.aabb(o) for o in m.by_part(objs, "28")]
    sh = d.Sheet("공기가_도는_길", W, "클린룸 모형: 공기가 도는 길", "", 30)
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
    # 재순환 관 (우드락 납작 상자)
    c = "#9db4c8"
    sh.rect(X(-5.3), Y(72.5), 5.3 * s, 72.5 * s, c, d.INK, 3)
    for lo, hi in ((0.7, 4.7), (69.6, 72.4)):
        sh.path([(X(0), Y(lo)), (X(0), Y(hi))], c, 5)
    # 막힌 벽을 가르는 층 (P12 Pro · HEPA)
    sh.rect(X(0), Y(37.5), 24 * s, 2.5 * s, "#cfd8e3", d.INK, 1.5)
    for x in (6, 18):
        sh.rect(X(x - 5.4), Y(37.5) + 2, 10.8 * s, 2.5 * s - 4, P_AIR[1], d.INK, 1.2, 4)
    for x in (6, 16.8):
        sh.text(X(x), Y(36.25), "팬", 15, d.INK, "middle", 700)
    sh.rect(X(0), Y(30), 24 * s, 2 * s, P_AIR[0], d.INK, 1.5)
    sh.text(X(11), Y(29), "촘촘한 필터 (HEPA)", 15, "#fff", "middle", 700)
    # 상류 챔버 안
    sh.rect(X(0.6), Y(69.3), 36.8 * s, 1.7 * s, "#fff", d.INK, 1.2, 2)
    sh.text(X(13), Y(68.45), "첫 번째 필터", 14.5, d.INK, "middle", 600)
    for y, t in ((60, ("습기", "빼기")), (45, ("다시", "데우기"))):
        sh.box(X(29), Y(y + 4.2), 9 * s, 8.4 * s, t, P_TH[1], P_TH[0], 16)
    sh.box(X(1), Y(57), 13.5 * s, 9.5 * s, ("습기 더하기", "(젖은 천)"), P_TH[1], P_TH[0], 16)
    # 외기 구멍
    sh.path([(X(27), Y(72.5)), (X(35), Y(72.5))], "#fff", 5)
    # 리턴 플랩
    for x in (4.5, 10.5, 16):
        sh.path([(X(x - 2.6), Y(8)), (X(x + 2.6), Y(8))], LOW, 5)
        sh.path([(X(x) - 9, Y(8) + 16), (X(x) + 9, Y(8) - 16)], P_AIR[0], 5)
    # 문과 계단
    for x in (24, 38):
        sh.path([(X(x), Y(22)), (X(x), Y(8))], P_INT[0], 8)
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
    sh.arrow([(X(20.6), Y(4.2)), (X(-1.6), Y(4.2))], AIR, aw)
    sh.arrow([(X(-2.65), Y(9)), (X(-2.65), Y(30))], "#fff", aw)
    sh.arrow([(X(-2.65), Y(46)), (X(-2.65), Y(66))], "#fff", aw)
    # 번호
    for t, x, y in (("1", 33.6, 74.6), ("2", 23.8, 57), ("3", 21.8, 36.25), ("4", 21.8, 29), ("5", 18, 23.6), ("6", 20.2, 8), ("7", 22.2, 4.2), ("8", -2.65, 39)):
        sh.num(X(x), Y(y), t, 14, AIR, "#fff", "#fff", 16)
    # 구역 이름
    for t, sub, x, y, an in (("A 상류 챔버", "공기를 준비하는 곳", 1.2, 64.4, "start"), ("B 청정 구역", "깨끗하게 지킬 곳", 12, 20.6, "middle"), ("D 에어샤워실", "먼지를 터는 곳", 31, 26.2, "middle")):
        sh.text(X(x), Y(y), t, 19 if t[0] == "B" else 17, d.INK, an, 700, halo=True)
        sh.text(X(x), Y(y) + 23, sub, 15, d.INK, an, halo=True)
    sh.text(X(0.8), Y(1.7), "C 하부 리턴 (공기 모으기)", 14.5, d.INK, "start", 600)
    sh.text(X(31), Y(5), "빈 공간", 14.5, d.GRAY, "middle")
    sh.text(X(38) + 14, Y(17), "바깥문", 15, P_INT[0], "start", 700)
    sh.text(X(54), Y(6.2), "바깥 계단", 15, "#7a5f17", "middle", 700)
    sh.text(X(31) - 24, Y(72.5) - 28, "바깥 공기", 16, AIR, "end", 700)
    # 오른쪽 글
    x, y = 660.0, 108.0
    sh.head(x, y, "공기가 도는 순서")
    y += 38
    steps = (("1", "바깥 공기가 위에서 들어와요"), ("2", "먼지를 한 번 거르고 온도와 습도를 맞춰요"), ("3", "팬이 아래로 밀어요"), ("4", "촘촘한 필터가 아주 작은 먼지까지 걸러요"),
             ("5", "청정 구역을 위에서 아래로 지나요"), ("6", "바닥의 작은 문으로 빠져나가요"), ("7", "바닥 아래에 모여요"), ("8", "왼쪽 납작한 관을 타고 올라가 다시 돌아요"))
    for t, line in steps:
        sh.num(x + 14, y, t, 14, AIR, "#fff", "#fff", 16)
        sh.text(x + 40, y, line, 19)
        y += 36
    y += 26
    sh.head(x, y, "누가 어디를 맡나")
    y += 26
    for (line, fill), name, what in ((P_AIR, "공기·청정", "팬, 필터, 공기가 도는 길"), (P_TH, "온습도", "습기 빼기, 데우기, 습기 더하기"), (P_INT, "통합·관제", "에어샤워실, 지켜보는 화면, 전기와 상자")):
        sh.rect(x, y, 508, 56, fill, line, 1.5, 10)
        sh.text(x + 20, y + 28, name, 19, line, "start", 700)
        sh.text(x + 132, y + 28, what, 18)
        y += 65
    base = Y(-2)
    sh.text(X(-12), base + 26, "앞에서 잘라 본 약도예요. 청정 구역은 어른 손 한 뼘쯤 되는 상자예요.", 15, d.GRAY)
    return sh, base + 52


def control(doc: dict) -> tuple[d.Sheet, float]:
    """온도, 습도, 기압을 지키는 방법: 재고, 비교하고, 벗어난 만큼 움직이기."""
    sh = d.Sheet("온도_습도_기압_제어", W, "벗어난 값을 목표로 되돌리기", "", 30)
    # 되풀이하는 네 걸음
    y, w, gap = 86.0, 255.0, 40.0
    for i, (t, sub) in enumerate((("재요", "센서가 쉬지 않고"), ("비교해요", "목표와 얼마나 다른지"), ("움직여요", "벗어난 만큼만"), ("다시 재요", "맞을 때까지 되풀이"))):
        x = 30 + i * (w + gap)
        sh.rect(x, y, w, 76, "#f1f3f5", d.LINE, 1.5, 10)
        sh.num(x + 32, y + 38, str(i + 1), 15, d.INK, "#fff", d.INK, 17)
        sh.text(x + 60, y + 26, t, 20, d.INK, "start", 700)
        sh.text(x + 60, y + 52, sub, 16, d.GRAY)
        if i < 3:
            sh.arrow([(x + w + 5, y + 38), (x + w + gap - 5, y + 38)], d.INK, 4)
    # 값마다: 낮으면 · 알맞으면 · 높으면
    y += 116
    lx, mx, hx, ww = 160.0, 566.0, 764.0, 406.0
    for cx, t in ((lx + ww / 2, "낮으면"), ((mx + hx) / 2, "알맞으면"), (hx + ww / 2, "높으면")):
        sh.text(cx, y, t, 18, d.GRAY, "middle", 700)
    y += 22
    rows = (("온도", P_TH, ("따뜻한 판으로", "공기를 데워요"), ("데우는 세기를", "줄여요")),
            ("습도", P_TH, ("문을 열어 젖은 천을 지난", "촉촉한 공기를 섞어요"), ("공기를 차갑게 식혀", "물방울로 빼내요")),
            ("기압", P_AIR, ("바닥의 작은 문을 닫아", "공기를 가둬요"), ("바닥의 작은 문을 열어", "공기를 내보내요")))
    for name, (line, fill), low, high in rows:
        sh.text(30, y + 44, name, 26, line, "start", 700)
        sh.rect(lx, y, hx + ww - lx, 88, "#fff", line, 1.8, 12)
        sh.rect(mx, y + 1, hx - mx, 86, fill, "none")
        sh.para(lx + ww / 2, y + 31, low, 19, anchor="middle", gap=1.45)
        sh.para(hx + ww / 2, y + 31, high, 19, anchor="middle", gap=1.45)
        sh.text((mx + hx) / 2, y + 44, "그대로 둬요", 19, line, "middle", 700)
        y += 104
    return sh, y + 14


def part_air_clean(doc: dict) -> tuple[d.Sheet, float]:
    """공기·청정 파트: 거르기와 기압 높이기."""
    sh = d.Sheet("공기청정_동작", W, "공기를 거르고, 기압을 높게 두기", "", 30)
    top, h = 150.0, 190.0
    line, fill = P_AIR
    # 상자 네 칸
    cells = ((60, 210, "팬", ("공기를 필터로", "밀어 넣어요"), UP), (310, 210, "HEPA 필터", ("아주 작은 먼지까지", "걸러요"), fill), (560, 330, "청정 구역", ("바깥보다 기압이 높아서", "틈으로 공기가 나가기만 해요"), CLEAN), (930, 210, "리턴 플랩", ("바닥의 작은 문.", "열고 닫아 기압을 맞춰요"), UP))
    for x, w, t, sub, f in cells:
        sh.rect(x, top, w, h, f, d.INK, 2.5, 6)
        sh.text(x + w / 2, top + 68, t, 22, d.INK, "middle", 700)
        sh.para(x + w / 2, top + 108, sub, 16.5, anchor="middle", gap=1.5)
    for a, b in ((272, 306), (522, 556), (892, 926)):
        sh.arrow([(a, top + h / 2), (b, top + h / 2)], AIR, 6)
    # 틈으로 나가는 공기, 못 들어오는 먼지
    for x in (640, 810):
        sh.arrow([(x, top - 4), (x, top - 42)], AIR, 4)
    sh.text(725, top - 60, "깨끗한 공기는 새어 나가고, 먼지는 못 들어와요", 16.5, AIR, "middle", 700)
    # 다시 도는 길
    y = top + h + 60
    sh.arrow([(1035, top + h + 4), (1035, y), (165, y), (165, top + h + 6)], AIR, 5, round_=22)
    sh.rect(410, y - 18, 380, 36, "#fff", "none")
    sh.text(600, y, "쓴 공기는 관을 타고 올라가 다시 걸러요", 17.5, AIR, "middle", 700)
    return sh, y + 44


def part_temp_humid(doc: dict) -> tuple[d.Sheet, float]:
    """온습도 파트: 습기 빼기, 다시 데우기, 습기 더하기."""
    sh = d.Sheet("온습도_동작", W, "온도와 습도를 맞추는 세 가지", "", 30)
    line, fill = P_TH
    top, w, h, gap = 84.0, 366.0, 318.0, 21.0
    cold, hot, wet = "#1c6fb8", "#d9480f", "#2b8a3e"
    cards = (("습기 빼기", "제습 · 너무 습할 때", ("찬 컵에 물방울이 맺히듯, 차가운 판에", "공기를 스치게 해서 물을 빼요"), cold),
             ("다시 데우기", "재가열 · 식은 공기를 되돌릴 때", ("물을 빼느라 차가워진 공기를", "따뜻한 판으로 데워요"), hot),
             ("습기 더하기", "가습 · 너무 건조할 때", ("젖은 천에 바람을 보내 촉촉하게 만들고,", "필요할 때만 문을 열어 내보내요"), wet))
    for i, (t, sub, body, c) in enumerate(cards):
        x = 30 + i * (w + gap)
        sh.rect(x, top, w, h, "#fff", d.LINE, 1.5, 10)
        sh.text(x + 22, top + 32, t, 22, c, "start", 700)
        sh.text(x + 22, top + 62, sub, 16, d.GRAY)
        sh.para(x + 22, top + 258, body, 17, gap=1.6)
        cx, cy = x + w / 2, top + 160
        sh.arrow([(x + 30, cy - 34), (x + w - 30, cy - 34)], AIR, 5)          # 지나가는 공기
        if i < 2:
            for k in range(7):                                                  # 방열판
                sh.rect(cx - 78 + k * 25, cy - 16, 7, 46, "#ced4da", "#868e96", 1)
            sh.rect(cx - 86, cy + 30, 172, 12, c, "none", rx=2)
        if i == 0:
            for k in range(6):                                                  # 물방울
                u, v = cx - 62 + k * 25, cy + 2 + (k % 3) * 9
                sh.raw(f'<path d="M{d.n1(u)} {d.n1(v - 8)}C{d.n1(u + 7)} {d.n1(v)} {d.n1(u + 6)} {d.n1(v + 7)} {d.n1(u)} {d.n1(v + 7)}C{d.n1(u - 6)} {d.n1(v + 7)} {d.n1(u - 7)} {d.n1(v)} {d.n1(u)} {d.n1(v - 8)}Z" fill="#4dabf7"/>')
        elif i == 1:
            for k in range(3):                                                  # 올라오는 열
                u = cx - 50 + k * 50
                sh.raw(f'<path d="M{d.n1(u)} {d.n1(cy - 46)}q-8 -8 0 -16t0 -16" fill="none" stroke="{hot}" stroke-width="3" stroke-linecap="round"/>')
        else:
            for k in range(6):                                                  # 젖은 천
                sh.rect(cx - 70 + k * 27, cy - 16, 8, 50, "#96d6a4", wet, 1)
            sh.rect(cx - 86, cy + 24, 172, 20, "#a5d8ff", "#1c6fb8", 1, 3, op=0.75)
    y = top + h + 34
    sh.text(W / 2, y, "너무 뜨겁거나 얼면 제어 보드(아두이노 메가)가 스스로 꺼요.", 19, d.INK, "middle", 700)
    return sh, y + 32


def system(doc: dict) -> tuple[d.Sheet, float]:
    """센서 → 메가 → 파이 → 브라우저."""
    sh = d.Sheet("센서에서_화면까지", W, "센서에서 화면까지", "", 30)
    top, h = 96.0, 300.0

    def col(x: float, w: float, title: str, sub: str, lines: tuple[str, ...], fill: str, line: str) -> None:
        sh.rect(x, top, w, h, fill, line, 2, 12)
        sh.text(x + w / 2, top + 32, title, 20, d.INK, "middle", 700)
        sh.text(x + w / 2, top + 60, sub, 16, line, "middle", 700)
        sh.path([(x + 18, top + 82), (x + w - 18, top + 82)], line, 1)
        sh.para(x + 20, top + 110, lines, 17, d.INK, gap=1.75)
    col(30, 220, "센서 12개", "재기", ("온도, 습도, 기압", "차압", "먼지, 가스", "방열판 온도", "사람, 문 닫힘", "물 샘"), "#f1f8f4", "#2b8a3e")
    col(350, 250, "Arduino Mega 2560", "바로 제어", ("0.1초마다 판단", "출입문 2개, 공기 문 5개", "P12 Pro 팬 3개", "펠티어 소자 2개", "가습실 팬, 문 안내 화면 2개", "이상하면 스스로 끔"), "#f3f0ff", "#6741d9")
    col(700, 250, "Raspberry Pi 4", "모으고 보여 주기", ("1초마다 기록", "경보", "관제 화면", "RFID 카드", "S1 온습도·기압 읽기", "사람 위치 (외부 카메라)"), "#fff4e6", "#c25e00")
    col(1030, 140, "브라우저", "보기", ("노트북", "휴대폰"), "#e7f5ff", "#1864ab")
    mid = top + 190
    sh.arrow([(254, mid), (346, mid)], "#2b8a3e", 5)
    sh.text(300, mid - 22, "11개", 16, "#2b8a3e", "middle", 700)
    yb = top + h + 22
    sh.path([(140, top + h), (140, yb), (825, yb)], "#2b8a3e", 4)
    sh.arrow([(825, yb), (825, top + h + 3)], "#2b8a3e", 4)
    sh.text(480, yb + 18, "S1 (AHT20+BMP280)만 Raspberry Pi 4가 바로 읽어요", 15.5, "#2b8a3e", "middle", 700)
    sh.arrow([(604, mid - 34), (696, mid - 34)], "#6741d9", 5)
    sh.arrow([(696, mid + 34), (604, mid + 34)], "#c25e00", 5)
    sh.text(650, mid - 58, "상태", 16, "#6741d9", "middle", 700)
    sh.text(650, mid, "USB 시리얼", 15.5, d.INK, "middle", 700)
    sh.text(650, mid + 58, "요청", 16, "#c25e00", "middle", 700)
    sh.arrow([(954, mid), (1026, mid)], d.BLUE, 5, both=True)
    sh.text(990, mid - 24, "Wi-Fi", 16, d.BLUE, "middle", 700)
    y = top + h + 80
    sh.text(W / 2, y, "안전 판단은 Mega가 해요. Raspberry Pi 4가 멈춰도 자동 운전은 이어져요.", 20, d.INK, "middle", 700)
    sh.text(W / 2, y + 32, "S1 값은 Raspberry Pi 4가 Mega로 다시 보내요. 공기 문은 리턴 플랩 3개, 외기 문, 가습실 문이에요.", 16, d.GRAY, "middle")
    return sh, y + 62


def airlock(doc: dict) -> tuple[d.Sheet, float]:
    """들어가는 순서 6칸 + 나가는 순서 3칸 · 정면에서 본 모습이라 바깥문이 오른쪽."""
    sh = d.Sheet("에어샤워실_출입순서", W, "청정 구역에 들어가고 나가는 순서", "", 30)
    pw, ph, gx, gy, ox = 366.0, 250.0, 21.0, 22.0, 30.0
    enter = (("바깥 카드를 대요", "바깥문 옆 RC522 #1 (LCD 바로 아래)", 0, 0, 0, 0), ("바깥문이 열려요", "안쪽 문은 닫힌 채", 1, 0, 0, 0), ("들어가면 닫혀요", "초음파로 사람을 확인", 0, 0, 1, 0),
             ("바람을 쐬어요", "뒷벽 구멍에서 앞으로 10초, 쉬기 3초", 0, 0, 1, 1), ("안쪽 문이 열려요", "바깥문은 닫힌 채", 0, 1, 1, 0), ("청정 구역에 들어가요", "안쪽 문도 닫혀요", 0, 0, 2, 0))
    leave = (("나가기 카드를 대요", "바닥 아래 조작부 RC522 #2", 0, 0, 2, 0), ("안쪽 문이 열려요", "바깥문은 닫힌 채", 0, 1, 2, 0), ("바깥문이 열려요", "안쪽 문이 닫힌 뒤, 바람 없이", 1, 0, 1, 0))
    words = {"in": (("WAIT", "ENTER"), ("WAIT", "ENTER")) + (("WAIT", "WAIT"),) * 4, "out": (("ENTER", "WAIT"), ("ENTER", "WAIT"), ("WAIT", "WAIT"))}
    y0 = 84.0
    for kind, head, frames in (("in", "들어갈 때", enter), ("out", "나갈 때", leave)):
        sh.head(ox, y0 + 4, head)
        y0 += 26
        for i, (t, sub, out, inn, who, wind) in enumerate(frames):
            x, y = ox + (i % 3) * (pw + gx), y0 + (i // 3) * (ph + gy)
            sh.rect(x, y, pw, ph, "#fff", d.LINE, 1.5, 10)
            sh.num(x + 28, y + 28, str(i + 1), 15, d.INK, "#fff", d.INK, 17)
            sh.text(x + 54, y + 28, t, 20, d.INK, "start", 700)
            sh.text(x + 54, y + 56, sub, 16, d.GRAY)
            fx, fy, fh = x + 18, y + 80, 104.0
            wo, wd, wb = 92.0, 118.0, 120.0
            b, a = fx + wb, fx + wb + wd                             # 안쪽 문 벽 · 바깥문 벽
            sh.rect(b, fy, wd, fh, SHOWER, "none")
            sh.rect(fx, fy, wb, fh, CLEAN, "none")
            sh.path([(a, fy), (fx, fy), (fx, fy + fh), (a + wo, fy + fh)], d.INK, 3)
            for wx, open_ in ((a, out), (b, inn)):
                sh.path([(wx, fy), (wx, fy + 24)], d.INK, 5)
                if open_:
                    sh.path([(wx, fy + 26), (wx - 34, fy + 40), (wx - 34, fy + fh - 12), (wx, fy + fh - 2)], d.GREEN, 3.5, close=True)
                else:
                    sh.path([(wx, fy + 24), (wx, fy + fh)], d.RED, 8)
            for wx, word in ((b - 58, words[kind][i][0]), (a + 8, words[kind][i][1])):    # LCD #2 · #3
                sh.rect(wx, fy + 6, 50, 20, "#1c7ed6", d.INK, 1, 3)
                sh.text(wx + 25, fy + 16, word, 12.5, "#fff", "middle", 700)
            if wind:
                for k in range(3):
                    for q in range(3):
                        cx, cy = b + 22 + q * 37, fy + 40 + k * 22
                        sh.circle(cx, cy, 7, "#fff", AIR, 2)
                        sh.circle(cx, cy, 2.6, AIR)
            px = (a + wo / 2 + 6, b + wd / 2 + (12 if inn or out else 0), fx + wb / 2 - (16 if inn else 6))[who]
            sh.circle(px, fy + 44, 10, "#495057")
            sh.rect(px - 10, fy + 57, 20, fh - 59, "#495057", "none", rx=8)
            # 카드 자리: 실제는 바깥문 옆(#1)과 바닥 아래 조작부(#2)에 색을 채워서, 안쪽 모형은 테두리만
            sh.rect(b + 2, fy + fh + 2, wd - 4, 24, PANEL, d.INK, 1.2)
            (r1, q1), (r2, q2) = (a + 8, fy + 34), (b + 11, fy + fh + 5)                                  # RC522 #1 들어가기 · #2 나가기
            for rx, ry in ((r1, q1), (r2, q2)):
                sh.rect(rx, ry, 11, 18, d.PURPLE, "none", rx=2)
            sh.rect(b - 20, fy + 34, 11, 18, "#fff", d.PURPLE, 1.5, 2)
            if i == 0:
                sh.circle((r1 if kind == "in" else r2) + 5.5, (q1 if kind == "in" else q2) + 9, 15, "none", d.ORANGE, 3)
            for cx, name in ((a + wo / 2, "바깥"), (b + wd / 2, "에어샤워실"), (fx + wb / 2, "청정 구역")):
                sh.text(cx, fy + fh + 40, name, 15, d.GRAY, "middle")
        rows = (len(frames) + 2) // 3
        y0 += rows * ph + (rows - 1) * gy + 36
    y = y0
    sh.path([(ox + 8, y - 11), (ox + 8, y + 11)], d.RED, 8)
    sh.text(ox + 22, y, "닫힌 문", 16, d.RED, "start", 700)
    sh.path([(ox + 122, y - 11), (ox + 104, y - 5), (ox + 104, y + 9), (ox + 122, y + 11)], d.GREEN, 3, close=True)
    sh.text(ox + 132, y, "열린 문", 16, d.GREEN, "start", 700)
    sh.rect(ox + 214, y - 9, 11, 18, d.PURPLE, "none", rx=2)
    sh.text(ox + 234, y, "RC522 실제", 16, d.PURPLE, "start", 700)
    sh.rect(ox + 336, y - 9, 11, 18, "#fff", d.PURPLE, 1.5, 2)
    sh.text(ox + 356, y, "모형 (선 없음)", 16, d.PURPLE, "start", 700)
    sh.rect(ox + 482, y - 10, 50, 20, "#1c7ed6", d.INK, 1, 3)
    sh.text(ox + 540, y, "문 안내 LCD1602", 16, "#1864ab", "start", 700)
    y += 34
    sh.text(ox, y, "앞에서 본 모습이에요. 두 문은 절대 같이 열리지 않아요. 문이 닫힌 것은 리드 스위치(KY-021)로 확인해요.", 18, d.INK, "start", 700)
    return sh, y + 32


def detection(doc: dict) -> tuple[d.Sheet, float]:
    """RC카의 사람 찾기 → 클린룸 → 노광 구역: 모델은 그대로, 찾은 다음의 계산이 달라짐."""
    sh = d.Sheet("사람감지_발전과정", W, "RC카의 사람 찾기가 노광 구역의 사람 감지가 되기까지", "", 30)
    top, pw, ph, gap, art = 84.0, 356.0, 472.0, 36.0, 190.0
    floor = top + 92 + art

    def person(x: float, y: float, h: float, suit: bool = False) -> None:
        """발이 (x, y)에 있는 사람 · suit = 방진복."""
        c, line = ("#fff", d.INK) if suit else ("#868e96", "none")
        r = h * 0.11
        sh.rect(x - h * 0.13, y - h * 0.76, h * 0.26, h * 0.76, c, line, 1.5, h * 0.09)
        sh.circle(x, y - h + r, r * (1.2 if suit else 1), c, line, 1.5)
        if suit:
            sh.rect(x - r * 0.7, y - h + r * 0.55, r * 1.4, r * 0.5, "#f1c9a5", "none", rx=2)
            sh.rect(x - r * 0.75, y - h + r * 1.1, r * 1.5, r * 0.8, "#74c0fc", "none", rx=2)

    def found(x: float, y: float, h: float, color: str, dash: str = "") -> None:
        sh.rect(x - h * 0.2, y - h - 7, h * 0.4, h + 13, "none", color, 3, 3, dash)

    def stand(x: float) -> tuple[float, float]:
        sh.path([(x, floor), (x, floor - 166)], d.GRAY, 5)
        sh.path([(x - 17, floor + 1), (x, floor - 20), (x + 17, floor + 1)], d.GRAY, 4)
        sh.rect(x - 24, floor - 180, 36, 22, d.INK, "none", rx=4)
        return x - 24, floor - 168

    def view(x0: float, y0: float, xa: float, xb: float) -> None:
        sh.poly([(x0, y0), (xa, floor - 148), (xa, floor), (xb, floor)], "#ffe066", "none", op=0.35)

    cols = (("1", "RC카에서 시작", "2026년 7~12월 · 끝", "#1864ab", "#e7f5ff",
             ("차에 단 카메라, 낮은 자리", "사람", "사람까지의 거리", "차 화면의 상자와 거리")),
            ("2", "클린룸으로 옮김", "2026년 12월 · 합성 영상으로 확인", "#2b8a3e", "#ebfbee",
             ("높은 스탠드에 고정", "사람 (같은 모델)", "바닥 위 위치와 인원", "관제 화면의 점과 인원")),
            ("3", "노광 구역에 맞춤", "2027년 1월 · 지금, 공간은 계획", "#c25e00", "#fff4e6",
             ("높이 2.0m에서 내려다봄", "사람. 후드와 마스크는 계획", "위치와 인원. 행동은 계획", "관제 화면과 경보")))
    for i, (no, name, when, c, bg, rows) in enumerate(cols):
        x = 30 + i * (pw + gap)
        sh.rect(x, top, pw, ph, bg, c, 2, 12)
        sh.num(x + 32, top + 34, no, 16, c, "#fff", c, 18)
        sh.text(x + 60, top + 34, name, 22, d.INK, "start", 700)
        sh.text(x + 60, top + 64, when, 16, c, "start", 700)
        if i == 0:
            sh.poly([(x + 142, floor - 60), (x + 332, floor - 172), (x + 332, floor), (x + 168, floor)], "#ffe066", "none", op=0.35)
            sh.path([(x + 20, floor), (x + pw - 20, floor)], d.GRAY, 3)
            sh.rect(x + 36, floor - 46, 112, 30, c, d.INK, 1.5, 7)
            for wx in (62, 122):
                sh.circle(x + wx, floor - 14, 14, d.INK)
                sh.circle(x + wx, floor - 14, 5, "#fff")
            sh.rect(x + 122, floor - 70, 22, 18, d.INK, "none", rx=3)
            sh.path([(x + 130, floor - 52), (x + 130, floor - 46)], d.INK, 5)
            person(x + 280, floor, 140)
            found(x + 280, floor, 140, c)
            sh.arrow([(x + 154, floor + 18), (x + 276, floor + 18)], c, 2.5, both=True)
            sh.text(x + 215, floor + 36, "거리", 15, c, "middle", 700)
        else:
            sx, sy = stand(x + 318)
            view(sx, sy, x + 48, x + 270)
            sh.path([(x + 20, floor), (x + pw - 20, floor)], d.GRAY, 3)
            sh.rect(x + 40, floor, 214, 11, "#74c0fc", c, 1.5)
            if i == 2:
                sh.path([(x + 40, floor), (x + 40, floor - 172)], d.INK, 4)
                sh.rect(x + 62, floor - 176, 150, 9, "#ffd43b", "#e8a200", 1.5, 3)
            for px in ((92, 190) if i == 1 else (100, 198)):
                person(x + px, floor, 128, suit=i == 2)
                found(x + px, floor, 128, c)
                sh.circle(x + px, floor + 5.5, 6.5, d.RED, "#fff", 1.5)
            sh.text(x + 147, floor + 32, "매트 위 어디에 몇 명", 15, c, "middle", 700)
        y = floor + 66
        for label, value in zip(("카메라", "찾는 것", "계산", "결과"), rows):
            sh.text(x + 20, y, label, 16, c, "start", 700)
            sh.text(x + 92, y, value, 16.5, d.INK)
            y += 31
        if i:
            sh.arrow([(x - gap + 4, top + 46), (x - 4, top + 46)], d.INK, 4)
    y = top + ph + 32
    sh.text(W / 2, y, "사람을 찾는 모델은 RC카에서 만든 것 그대로예요. 달라진 것은 카메라 자리와 찾은 다음의 계산이에요.", 19, d.INK, "middle", 700)
    sh.text(W / 2, y + 32, "다음은 실제 카메라로 찍은 영상에서 얼마나 찾는지 채점하는 것이에요. 사람과 장비의 모습은 약도예요.", 16, d.GRAY, "middle")
    return sh, y + 60


FIGS = (section, control, part_air_clean, part_temp_humid, system, airlock, detection)


def main() -> None:
    ap = argparse.ArgumentParser(description="저장소 첫 화면과 파트 페이지의 그림")
    ap.add_argument("--out", type=Path, default=d.OUT)
    a = ap.parse_args()
    doc = m.load_doc()
    for f in FIGS:
        sh, h = f(doc)
        print(sh.save(h, a.out))


if __name__ == "__main__":
    main()
