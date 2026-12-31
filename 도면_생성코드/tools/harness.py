#!/usr/bin/env python3
"""선 길이 표 — 핀맵의 연결마다 제어부에서 부품까지 몇 cm가 필요한지 3D 좌표로 계산해요.

계산 규칙 (직접 재지 않은 값이라 실물을 재면 다시 뽑아요)
  1 메가 · 파이 · 기판은 모두 제어부(23) 안 → 선은 제어부 왼쪽 옆면의 선 구멍 T0에서 나감
  2 상자 밖에서는 벽에서 1.2cm 떨어져 벽을 따라 감
  3 안으로는 관통부(벽에 뚫은 선 구멍)로만 들어감 · 24번, 24-2번, 24-3번 말고는 자리를 가정
  4 문이 도는 자리와 문 구멍은 위나 아래로 돌아감
  5 경로 = 가로 · 세로 · 앞뒤 구간의 합 · 필요 = (경로 + 제어부 안 10cm) × 1.2를 5cm 단위로 올림
실행: python3 도면_생성코드/tools/harness.py   → 전기/선_길이.md의 자동 표 (make_all.py가 끼워 넣어요)
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, field
from pathlib import Path

import model as m
from model import Vec

IN_BOX = 10.0       # 제어부 안 여유
SLACK = 0.20        # 꺾임 · 정리 여유
STEP = 5.0          # 올림 단위
LONG = 100.0        # '1m 넘음' 기준
SPI_LONG = 50.0     # RC522 선이 길다고 보는 기준 (추정)
PF_PER_M = 100.0    # 선 1m의 정전용량 (추정 · 보통 50 ~ 100pF)
PI_PULLUP_K = 1.8   # 파이 4 GPIO2 · 3 풀업 (kΩ)
ADAPTER_CM = 45.0   # 12V 10A 어댑터 DC선 → 제어부 PCT-212 (가정)
LINKS_CM = 20.0     # 제어부 안 PCT-212 → 퓨즈 → PCT-214 → AOD4184 (가정)
LEAD = {"servo": (25.0, "약 25 (추정)"), "fan": (40.0, "40 (제조사 표기)"), "pin": (0.0, "없음 (핀)")}


@dataclass
class Run:
    key: str               # 핀 · 신호
    conn: str              # 연결
    group: str             # 표
    part: str              # 3D 부품 번호
    zone: str              # 부품이 있는 곳
    via: str               # 관통부 id · 밖
    pts: list[Vec]
    wires: int
    kind: str              # servo · fan · pin(핀에 바로 꽂음) · own(부품 선 길이 모름)
    tags: list[str] = field(default_factory=list)

    @property
    def path(self) -> float:
        return m.manhattan(self.pts)

    @property
    def need(self) -> float:
        return m.ceil_to((self.path + IN_BOX) * (1 + SLACK), STEP)

    @property
    def ext(self) -> float | None:
        return max(0.0, self.need - LEAD[self.kind][0]) if self.kind in LEAD else None


class Box:
    """설계에서 읽은 상자 치수와 선이 지나는 자리."""

    def __init__(self, objs: list[dict]) -> None:
        (_, self.yb0, zb), (self.wb, _, _) = m.aabb(m.zone(objs, "B 청정 구역"))
        self.wt = m.aabb(m.zone(objs, "D 에어샤워실"))[1][0]
        ya0, ya1 = (p[1] for p in m.aabb(m.zone(objs, "A 상류 챔버")))
        yd1 = m.aabb(m.zone(objs, "분배 공간"))[1][1]
        self.yc = m.center(m.zone(objs, "C 하부 리턴"))[1]
        gate, pit, link = (m.center(m.one(objs, k)) for k in ("24", "24-2", "24-3"))
        self.yp, self.ytop = gate[1], ya1 + 1.2
        self.zb, self.zin, self.xr = zb - 1.2, zb + 0.3, self.wt + 1.2       # 뒷벽 밖 · 뒷벽 안 · 오른벽 밖
        self.xri, self.xpi = self.wt - 0.7, self.wb - 0.7                    # D 오른벽 안 · B 칸막이 쪽
        self.t0: Vec = (self.wt + 7.0, 6.0, self.zb)
        self.yk4, self.yk7 = (m.center(m.one(objs, k, "펠티어"))[1] for k in ("4", "7"))
        self.ypa, self.ypm = ya0 + 14.5, yd1 + 1.3
        self.gates: dict[str, tuple[str, float, float]] = {
            "24": ("B 뒷벽 8 × 3 (3D 24번)", gate[0], gate[1]),
            "24-2": ("D 바닥 아래 뒷벽 3 × 2 (3D 24-2번)", pit[0], pit[1]),
            "24-3": ("D 바닥 아래 오른벽 2 × 1 (3D 24-3번)", link[2], link[1]),      # 오른벽이라 z · y
            "P-D": ("D 뒷벽 (가정)", self.wt - 3.0, gate[1]),
            "P-A": ("A 뒷벽, 가습실 뒤 (가정)", 8.0, self.ypa),
            "P-M": ("중단 뒷벽, 팬 판 위 (가정)", self.wb / 2, self.ypm),
            "P-C": ("C 뒷벽 (가정)", self.wb / 2, self.yc),
            "P-K4": (f"A 오른벽, 제습 키트 옆 z −7 · y {m.f1(self.yk4)} (가정)", self.wt, self.yk4),
            "P-K7": (f"A 오른벽, 재가열 키트 옆 z −6 · y {m.f1(self.yk7)} (가정)", self.wt, self.yk7),
        }

    def through(self, gate: str) -> list[Vec]:
        """제어부 → 뒷벽 밖 → 관통부 → 안쪽."""
        _, x, y = self.gates[gate]
        return [self.t0, (self.t0[0], y, self.zb), (x, y, self.zb), (x, y, self.zin)]

    def top(self, x: float, z: float) -> list[Vec]:
        """제어부 → 뒷벽 밖 → 윗면."""
        return [self.t0, (self.t0[0], self.ytop, self.zb), (x, self.ytop, self.zb), (x, self.ytop, z)]

    def right(self, y: float, z: float, x: float | None = None) -> list[Vec]:
        """제어부 → 오른벽 밖 → (y, z)."""
        x = self.xr if x is None else x
        return [self.t0, (x, self.t0[1], self.zb), (x, y, self.zb), (x, y, z)]


def build_runs(objs: list[dict]) -> list[Run]:
    b = Box(objs)
    c = lambda pid, name=None: m.center(m.one(objs, pid, name))  # noqa: E731
    out: list[Run] = []

    def add(*args: object, **kw: object) -> None:
        out.append(Run(*args, **kw))  # type: ignore[arg-type]

    # 서보: 3가닥 (갈색 GND · 빨강 5V · 주황 신호)
    s = c("1", "서보")
    add("D26", "서보 · 외기 문", "서보 · 팬", "1", "A 윗면", "밖", b.top(s[0], b.zb) + [s], 3, "servo")
    for i, pin in enumerate(("D27", "D38", "D39"), 1):
        o = m.one(objs, "16", f"서보 {i} SG90")
        e: Vec = (o["x"], o["y"], round(o["z"] - o["sz"] / 2, 2))
        add(pin, f"서보 · 리턴 플랩 {i}", "서보 · 팬", "16", "B 바닥 밑", "P-C",
            b.through("P-C") + [(e[0], b.yc, b.zin), (e[0], b.yc, e[2]), e], 3, "servo")
    s = c("15", "서보")
    add("D28", "서보 SF006C · 안쪽 문", "서보 · 팬", "15", "B", "24", b.through("24") + [(b.xpi, b.yp, b.zin), (b.xpi, b.yp, s[2]), s], 3, "servo")
    s = c("17", "서보")
    add("D29", "서보 SF006C · 바깥문", "서보 · 팬", "17", "D", "P-D", b.through("P-D") + [(b.xri, b.yp, b.zin), (b.xri, b.yp, s[2]), s], 3, "servo")
    s = c("8", "서보")
    add("D30", "서보 · 가습실 문", "서보 · 팬", "8", "A", "P-A", b.through("P-A") + [(8.0, s[1], b.zin), (s[0], s[1], b.zin), s], 3, "servo")

    # 4선 팬: 1 GND · 2 +12V · 3 회전수 · 4 PWM (선은 모서리에서 나온다고 봄)
    for i, pin in enumerate(("D11 · D18", "D11 · D19"), 1):
        f = m.one(objs, "12", f"P12 Pro {i}")
        x = f["x"] + (5.5 if i == 1 else -5.5)
        add(pin, f"챔버 P12 Pro #{i}", "서보 · 팬", "12", "중단, 팬 판 위", "P-M", b.through("P-M") + [(x, b.ypm, b.zin), (x, b.ypm, -5.5)], 4, "fan")
    f, side = m.one(objs, "20", "P12 Pro"), m.one(objs, "20", "바깥 통 오른쪽")
    xo, fz = round(side["x"] + side["sx"] / 2, 2), f["z"]
    add("D12 · D2", "에어샤워 P12 Pro #3", "서보 · 팬", "20", "D 뒷벽 밖 팬 상자", "밖",
        [b.t0, (b.t0[0], b.t0[1], fz), (b.t0[0], f["y"], fz), (xo, f["y"], fz), (f["x"] + 5.5, f["y"], fz)], 4, "fan")

    # 센서
    sens = "센서 · 표시 · 파이"
    a = c("S1", "AHT20")
    arm = b.through("24") + [(a[0], b.yp, b.zin), (a[0], a[1], b.zin)]
    add("파이 GPIO2 · 3", "S1 온습도·기압-청정 (메인), AHT20+BMP280 (3.3V · GND · SDA · SCL)", sens, "S1", "B 뒷벽 팔", "24", arm + [a], 4, "pin", tags=["I2C"])
    a = c("S5")
    add("A2", "S5 가스-외기, MQ-135", sens, "S5", "A 윗면", "밖", b.top(a[0], a[2]), 3, "pin")
    a, fl = c("S6"), b.yb0 + 0.2
    add("A4", "S6 가스-청정, MQ-135", sens, "S6", "B 바닥", "24",
        b.through("24") + [(a[0], b.yp, b.zin), (a[0], fl, b.zin), (a[0], fl, round(a[2] - 1.0, 2))], 3, "pin")
    a = c("S7", "PM-G7")
    x = a[0] + 4.5                                  # 리턴 플랩 3 오른쪽 바닥으로 → 받침대
    add("D17", "S7 먼지-청정, PM-G7 (5V · GND · TX → RX2)", sens, "S7", "B 받침대", "24",
        b.through("24") + [(x, b.yp, b.zin), (x, fl, b.zin), (x, fl, a[2]), (a[0] + 0.25, fl, a[2]), (a[0] + 0.25, a[1] - 0.6, a[2])], 3, "own")
    a = c("S8")
    add("D25", "S8 먼지-외기, PPD42NS", sens, "S8", "A 윗면", "밖", b.top(a[0], a[2]), 3, "own")
    a = c("S9", "SDP810")                            # 에어샤워 팬 상자 위로 돌아감
    add("D20 · D21", "S9 차압-청정↔외기, SDP810 (5V · GND · SDA · SCL)", sens, "S9", "B 뒷벽 밖", "밖",
        [b.t0, (b.t0[0], b.yp, b.zb), (a[0], b.yp, b.zb), a], 4, "own", tags=["I2C"])
    a, y = c("S10", "HC-SR04"), b.yp - 1                        # 바깥문 서보 위로
    add("D34 · D35", "S10 사람-에어샤워실, HC-SR04", sens, "S10", "D 정면 쪽", "P-D",
        b.through("P-D") + [(b.xri, y, b.zin), (b.xri, y, a[2] + 0.1), (a[0], y, a[2] + 0.1), (a[0], a[1] + 1.0, a[2] + 0.1)], 4, "pin")
    for pin, sid, label, yk, z in (("A0", "S11", "S11 방열판-제습, NTC (작은 방열판)", b.yk4, -7.0), ("A1", "S12", "S12 방열판-재가열, NTC (큰 방열판)", b.yk7, -6.0)):
        a, xi, drop = c(sid), b.wt - 0.6, 2.5 if sid == "S11" else 5.0
        gate = "P-K4" if sid == "S11" else "P-K7"
        add(pin, label, sens, sid, "A 오른벽 안", gate, b.right(yk, z) + [(xi, yk, z), (xi, yk - drop, z), (xi, yk - drop, a[2]), a], 2, "own")
    a = c("S13")                                    # 가습실과 뒷벽 사이로 내려가 기판 위쪽 핀까지
    pin13 = (a[0], a[1] + m.one(objs, "S13")["sy"] / 2, a[2])
    add("A3", "S13 누수-가습실, Water Sensor 기판 (V · G · S)", sens, "S13", "가습실 바깥 물받이", "P-A",
        b.through("P-A") + [(a[0], b.ypa, b.zin), (a[0], pin13[1], b.zin), pin13], 3, "pin")
    top = m.aabb(m.one(objs, "17", "문"))[1][1] + 2.5                   # 문 구멍 위로 돌아감
    a = c("S14", "리드 스위치")
    add("D22", "S14 문 닫힘-바깥문, KY-021 (V · G · S)", sens, "S14", "D 오른벽 밖, 문 구멍 옆", "밖",
        b.right(top, a[2]) + [(b.xr, a[1], a[2]), a], 3, "pin")
    a = c("S15", "리드 스위치")
    add("D24", "S15 문 닫힘-안쪽 문, KY-021 (V · G · S)", sens, "S15", "D 칸막이 쪽, 문 구멍 옆", "P-D",
        b.through("P-D") + [(b.wt - 3.0, top, b.zin), (a[0], top, b.zin), (a[0], top, a[2]), a], 3, "pin")
    # 표시등 · 파이
    a = c("26", "LCD1602 #2 (나가기")                 # B 안쪽 칸막이 위로
    add("D47 · D48", "LCD1602 #2, 나가기 안내, 모형 RC522 위 (5V · GND · SDA · SCL)", sens, "26", "B 안쪽, 안쪽 문 옆", "24",
        b.through("24") + [(b.xpi, b.yp, b.zin), (b.xpi, b.yp, a[2]), (b.xpi, a[1], a[2]), a], 4, "pin")
    a = c("26", "LCD1602 #3")
    add("D31 · D32", "LCD1602 #3, 들어가기 안내, 바깥문 옆 (5V · GND · SDA · SCL)", sens, "26", "D 오른벽 밖", "밖", b.right(a[1], a[2]) + [a], 4, "pin")
    for i, pin in ((1, "D49"), (2, "D4")):          # 관통부에서 뒷벽을 따라 올라가 옆으로
        a = c("32", f"황색등 {i}")
        add(pin, f"황색등 {i}, YFROBOT RGBLED Module (V · G · S)", sens, "32", "B 뒷벽 위쪽", "24",
            b.through("24") + [(b.gates["24"][1], a[1], b.zin), (a[0], a[1], b.zin), a], 3, "pin")
    a = c("34", "액티브 부저")
    add("파이 GPIO17", "부저 KY-012 (S · −, 가운데 핀은 안 씀)", sens, "34", "B 뒷벽 위쪽", "24", b.through("24") + [(b.gates["24"][1], a[1], b.zin), (a[0], a[1], b.zin), a], 2, "pin")
    # 조작부: 뒷벽 구멍으로 들어가 에어샤워실 바닥 아래를 지나 정면 우드락 뒤까지
    zp = -b.zin                                     # 정면 우드락 안쪽
    gx, gy = b.gates["24-2"][1:]
    lz, ly = b.gates["24-3"][1:]
    front = lambda e: b.through("24-2") + [(gx, gy, zp), (e[0], gy, zp), (e[0], e[1], zp)]  # noqa: E731
    panel, r1, r2 = "조작부 (정면 아래 오른쪽)", c("18"), c("18-2")
    add("D33", "비상 정지 시연 버튼, YFROBOT Sensor Module A2 (V · G · S)", sens, "31", panel, "24-2", front(c("31", "YFROBOT")), 3, "own")
    add("D37", "황색등을 켜고 끄는 SMARTKIT 터치 센서 (V · G · S)", sens, "33", panel, "24-2", front(c("33")), 3, "pin")
    add("파이 SPI (CE0)", "RC522 #1, 들어가기, LCD1602 #3 아래 (7가닥)", sens, "18", "D 오른벽 밖", "밖", b.right(r1[1], r1[2]) + [r1], 7, "pin", tags=["SPI"])
    add("RC522 #1에서 이음", "RC522 #2, 나가기 (SCK · MOSI · MISO · RST · 3.3V · GND)", sens, "18-2", panel, "24-3",      # 오른벽 밖으로 내려와 바닥 아래로
        [r1, (b.xr, r1[1], lz), (b.xr, ly, lz), (b.xri, ly, lz), (b.xri, ly, zp), (r2[0], ly, zp), (r2[0], r2[1], zp)], 6, "pin", tags=["SPI"])
    add("파이 GPIO7 (CE1)", "RC522 #2의 SDA (CS)", sens, "18-2", panel, "24-2", front(r2), 1, "pin", tags=["SPI"])

    # 12V 부하
    load = "12V 부하"
    for n, pid, name, yk, big in ((1, "4", "제습", b.yk4, True), (2, "7", "재가열", b.yk7, False)):
        add(f"AOD4184 #{n} (D{3 if n == 1 else 5})", f"{name} 키트 TEC1-12706: + 빨강 ← PCT-214(+) · − 검정 → AOD4184 ② 부하 −", load, pid, "A 오른벽", "밖",
            b.right(yk, -5.2), 2, "own", tags=["16AWG"])
        o = m.one(objs, pid, "큰 팬" if big else "작은 팬")
        e = (o["x"], o["y"] - o["sy"] / 2 + 0.2, o["z"] - o["sz"] / 2 + (0.2 if big else 0))
        run = [b.t0, (e[0], b.t0[1], b.zb), (e[0], e[1], b.zb), e]
        text = ("제습 키트 큰 팬 (늘 켬): + ← 팬 2A 퓨즈 뒤 PCT-212 (작은 팬 +도 함께) · − → PCT-214(−) · 끝에 키트 쪽 PCT-213(팬 +), PCT-212(큰 팬 −)" if big else
                "재가열 키트 팬 (늘 켬): + ← 팬 2A 퓨즈 뒤 PCT-212 · − → PCT-213(−) · 끝에 키트 쪽 PCT-213 2개")
        add(f"12V 10A #{n}", text, load, pid, "A 오른벽 밖", "밖", run, 2, "own", tags=["16AWG"])
        if big:
            add("AOD4184 #4 (D7)", "제습 키트 작은 팬 −: 키트 쪽 PCT-212(작은 팬 −) → AOD4184 ② 부하 − (학교 얇은 선 1가닥)", load, pid, "A 오른벽 밖", "밖", run, 1, "own")
        inner = m.one(objs, pid, "작은 팬" if big else "큰 팬")
        z, xi = (-7.0, b.wt - 0.6) if big else (-6.0, b.wt - 0.6)
        i_end = (inner["x"], inner["y"] - inner["sy"] / 2 + 0.2, inner["z"] - inner["sz"] / 2) if big else (inner["x"] + inner["sx"] / 2, inner["y"], inner["z"] - inner["sz"] / 2)
        add(f"{name} 키트 {'작은' if big else '큰'} 팬", f"벽 안쪽 {'작은' if big else '큰'} 팬의 선 → 벽을 지나 키트 쪽 {'PCT-213(팬 +)과 PCT-212(작은 팬 −)' if big else 'PCT-213'}", load, pid, "A 안", "P-K4" if big else "P-K7",
            [e, (e[0], e[1], z), (b.xr, e[1], z), (b.xr, yk, z), (xi, yk, z), (xi, i_end[1], z), (i_end[0], i_end[1], z), i_end], 2, "own", tags=["팬 선"])
    f, y = m.one(objs, "10", "12V 팬"), b.ypa + 4.5
    e = (f["x"] + f["sx"] / 2, f["y"] + f["sy"] / 2, f["z"] - f["sz"] / 2)
    add("AOD4184 #3 (D6)", "가습실 12V 팬: + 빨강 ← PCT-213(+) · − 검정 → AOD4184 ② 부하 −", load, "10", "가습실 안", "P-A",
        b.through("P-A") + [(8.0, y, b.zin), (8.0, y, b.zb + 3.4), (2.6, y, b.zb + 3.4), (2.6, y, e[2]), e], 2, "own")
    return out


def marks(r: Run) -> str:
    t = [x for x in r.tags if x in ("16AWG", "I2C")]
    if r.need >= LONG:
        t.append("1m 이상")
    if "SPI" in r.tags and r.need >= SPI_LONG:
        t.append("SPI 긴 선")
    if r.kind == "own":
        t.append("부품 선 재기")
    return " · ".join(t)


def table(runs: list[Run], group: str) -> str:
    rows = [[f"`{r.key}`", r.conn, f"{r.part} · {m.fv(r.pts[-1])}", f"{r.zone} · {r.via}", m.f1(r.path), f"**{m.f1(r.need)}**",
             LEAD[r.kind][1] if r.kind in LEAD else "재기", "필요 − 부품 선" if r.ext is None else m.f1(r.ext) if r.ext else "없음", r.wires, marks(r)]
            for r in runs if r.group == group]
    return m.md_table(["핀 · 신호", "연결", "3D 번호 · 끝점", "자리 · 관통부", "경로", "필요", "부품 선", "연장", "가닥", "표시"], rows)


def summary(runs: list[Run]) -> str:
    servo = [r for r in runs if r.kind == "servo"]
    awg = [r for r in runs if "16AWG" in r.tags]
    sig = math.fsum((r.ext or 0) * r.wires for r in runs if r.kind != "own")
    fixed = 2 * (ADAPTER_CM + LINKS_CM) + 10      # 10 = AOD4184 #4로 가는 짧은 선
    longest = sorted(runs, key=lambda r: -r.need)[:4]
    return "\n".join([
        f"- 연결 {len(runs)}개, 그 가운데 1m 이상 {sum(r.need >= LONG for r in runs)}개.",
        "- 가장 긴 선: " + ", ".join(f"{r.conn.split(',')[0].split(':')[0]} {m.f1(r.need)}cm" for r in longest) + ".",
        f"- 서보 {len(servo)}개 모두 연장, 합 {m.f1(math.fsum(r.ext or 0 for r in servo))}cm (3가닥 한 줄 기준).",
        f"- 16AWG: 표의 합 {m.f1(math.fsum(r.need for r in awg))}cm + 어댑터와 제어부 안 약 {m.f1(fixed)}cm (가정) = 한 색에 약 {(math.fsum(r.need for r in awg) + fixed) / 100:.1f}m.",
        f"- 얇은 신호선: 약 {sig / 100:.0f}m (연장 × 가닥 수, 부품 선을 재야 하는 연결은 뺌).",
        "- 관통부 9곳 가운데 24번, 24-2번, 24-3번만 3D에 있고, 나머지 6곳은 자리를 가정했어요.",
    ])


def power_table(runs: list[Run]) -> str:
    need = {r.key: m.f1(r.need) for r in runs}
    rows = [
        ["1번", "12V 10A 어댑터 #1", "+ 파랑 → PCT-212, − 검정 → PCT-214", "16AWG", "45 이상"],
        ["1번", "PCT-212 → ATO 7.5A 퓨즈 → PCT-214", "+ 쪽에만", "퓨즈 홀더 선 16AWG", "약 10~20 (가정)"],
        ["1번", "PCT-214 → 팬 2A 퓨즈 (홀더 없이) → PCT-212", "+ 쪽에만", "16AWG 파랑", "10 + 10"],
        ["1번", "제습 키트", "TEC1-12706 한 쌍 · 키트 팬 한 쌍", "16AWG", f"{need['AOD4184 #1 (D3)']} · {need['12V 10A #1']}"],
        ["1번", "PCT-214(+), PCT-214(−) → AOD4184 #4", "+ ①, − ③", "16AWG", "약 10 (가정)"],
        ["1번", "제습 키트 작은 팬 − → AOD4184 #4 ②", "− 쪽에만", "학교 얇은 선 검정", need["AOD4184 #4 (D7)"]],
        ["2번", "12V 10A 어댑터 #2", "+ 파랑 → PCT-212, − 검정 → PCT-213. 그 뒤는 #1과 같고 AOD4184 #4가 없음", "16AWG", "30 이상"],
        ["2번", "재가열 키트", "TEC1-12706 한 쌍 · 키트 팬 한 쌍", "16AWG", f"{need['AOD4184 #2 (D5)']} · {need['12V 10A #2']}"],
        ["3번", "12V 5A 어댑터 → 만능기판 #2 팬 보드", "+ 는 PCT-212 → ATO 2A 퓨즈, − 는 PCT-212를 지남", "DC 암-탈피선 22AWG", "제어부 안, 재기"],
        ["3번", "팬 보드 → PCT-213(+) → 팬 쪽 PCT-212 ×2 → 가습실 12V 팬", "− 는 AOD4184 #3을 지나 팬 보드 −로", "16AWG (+ 파랑, − 검정)", f"제어부 안 약 10~20 + {need['AOD4184 #3 (D6)']}"],
        ["4번", "서보용 5V 3A 어댑터(COK-2310) → 만능기판 #1 서보 보드", "+ 빨강, − 검정", "USB-A 탈피 케이블", "50 이상"],
        ["5번", "SRM05020 (5V 2A) → MB-102 센서 레일", "+ 빨강, − 검정", "USB-A 탈피 케이블", "50 이상"],
        ["6번", "W&T 5V 3A → 라즈베리파이 4", "USB-C", "어댑터 선", "그대로"],
        ["—", "라즈베리파이 4 USB-A → 메가 USB-B", "메가와 쉴드 전원 + 시리얼 통신", "USB A-B", "제어부 안"],
        ["—", "공통 GND 핀 4개 (팬 보드 44행)", "1번 쉴드 D13의 G · 2번 서보 보드 57행 GND 핀 · 3번 센서 레일 − · 4번 비움 (12V 10A 두 개의 − 는 묶지 않음)", "암-암 점퍼선 2개, 센서 레일만 암-수", "각 10~15 (가정)"],
    ]
    return m.md_table(["멀티탭 구", "구간", "+ 쪽 · − 쪽", "선", "길이 (cm)"], rows)


def i2c_table(runs: list[Run]) -> str:
    sdp, pi = (next(r for r in runs if r.key == k) for k in ("D20 · D21", "파이 GPIO2 · 3"))
    cap = PF_PER_M * pi.need / 100 + 30                  # 선 + 핀 · 기판 (추정)
    rise = 0.8473 * PI_PULLUP_K * cap                    # I2C 규격: 올라가는 시간 = 0.8473 × R × C
    return m.md_table(["버스", "부품", "길이 (cm)", "판단"], [
        ["메가 D20 · D21 (5V)", "SDP810 하나", m.f1(sdp.need), "1m 안이라 괜찮음" if sdp.need <= 100 else "1m 넘음, 풀업 추가 확인"],
        ["파이 GPIO2 · 3 (3.3V)", "AHT20+BMP280 하나", m.f1(pi.need), f"신호가 올라가는 시간 약 {rise:.0f}ns (계산, 선 1m에 100pF로 추정) · 100kHz 한계 1000ns 안"],
    ])


def gate_table(runs: list[Run], b: Box) -> str:
    rows = []
    for gid, (where, _, _) in b.gates.items():
        rs = [r for r in runs if r.via == gid]
        rows.append([f"`{gid}`", where, len(rs), f"{sum(r.wires for r in rs)}", ", ".join(r.key for r in rs)])
    return m.md_table(["관통부", "자리", "묶음", "가닥", "지나가는 선"], rows)


def report(objs: list[dict]) -> str:
    runs = build_runs(objs)
    return "\n\n".join([
        "### 요약", summary(runs),
        "### 표 1 · 서보와 팬", table(runs, "서보 · 팬"),
        "### 표 2 · 센서, 표시등, RC522", table(runs, "센서 · 표시 · 파이"),
        "### 표 3 · 12V 부하", table(runs, "12V 부하"),
        "### 표 4 · 어댑터에서 기판까지", power_table(runs),
        "### 표 5 · I2C 버스", i2c_table(runs),
        "### 표 6 · 관통부마다 지나가는 선", gate_table(runs, Box(objs)),
    ])


def main() -> None:
    ap = argparse.ArgumentParser(description="선 길이 표")
    ap.add_argument("--design", type=Path, default=m.DESIGN)
    ap.add_argument("--points", action="store_true", help="꺾은점까지 찍기 (검산용)")
    a = ap.parse_args()
    objs = m.load(a.design)
    print(report(objs))
    if a.points:
        for r in build_runs(objs):
            print(f"- {r.key}: " + " → ".join(m.fv(p) for p in r.pts))


if __name__ == "__main__":
    main()
