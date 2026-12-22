#!/usr/bin/env python3
"""배선 길이 표 — pinmap.md · power.md의 연결마다 3D 위치를 찾아 선 길이를 계산해요.

목적: 전기 부품이 오기 전에 선 길이 · 연장 · 관통부를 미리 알기 → parts/integration/harness.md
기준 (설계 v4 · 3D 좌표 계산값 · 모두 가정이며 우드락 실측 뒤 다시 계산)
  · v3.6 (12/21): 상자 치수 · 관통부 높이 · 키트 높이를 설계 JSON의 구역 · 부품에서 읽음 (v3.5 때는 숫자로 적혀 있었음)
  · v3.7 (12/22): 하부 리턴 높이 8 → 위쪽 길이 +2 · 가습실 팬 12V (팬 보드에서 전원)
  · v4 (12/22): 퇴실 RC522 #2 · 문 안내 RGB LED #2 · #3 추가 · SDP810 선은 에어샤워 흡입구 Ø11을 피해 위로 · 3D에는 선을 안 그림
  · v4.1 (12/22 저녁): 메인 센서 AHT20+BMP280(파이 I2C) 추가 · 에어샤워 팬은 뒷벽 밖 상자 · DHT11 6 → 3 · MQ-135 3 → 2 (가스-청정은 청정 구역 바닥) · BH1750 뺌
    · PPD42NS 왼벽 → 윗면 · 센서 번호를 목적 순서로 다시 매김 (parts/integration/sensors.md) — v4까지의 설계 파일은 옛 번호로 그대로 계산
  · v3.8 (12/22): 펠티어 키트 JK-A-CH1 → 키트마다 팬 2개 (큰 팬 · 작은 팬) · 팬은 16AWG 한 쌍 → 키트 쪽 3구 레버 2개에서 모음 (전기 전체 도면 ①)
  R1 메가 · 파이 · 보드는 모두 제어부(23) 안 · 선은 제어부 윗면 T0 = (오른벽 + 7, 6, 뒷벽 − 1.2)에서 나감
     (카메라 리본 경로의 끝점과 같은 자리 · v4부터 제어부는 높이 11 · 2층이고 T0는 왼쪽 옆면의 선 구멍) · 책상 위 장치만 제어부 옆면 아래 (오른벽 + 6, -1, 뒷벽 − 1.2)
  R2 상자 밖은 벽에서 1.2cm 떨어져 벽을 따라 감 (뒷벽 · 오른벽 · 왼벽 · 윗면에서 1.2cm)
  R3 구역 안에는 관통부로만 들어감 · 정해진 관통부는 24 (B 뒷벽) 하나 → 다른 구역은 💡 관통부를 가정
  R4 안에서는 벽 · 바닥 · 받침대를 따라 가고, 문 열림구 · 문이 도는 자리는 위나 아래로 돌아감
  R5 길이 = 축 방향 직선 구간의 합 (맨해튼) · 필요 = (길이 + 제어부 안 10cm) × 1.2 → 5cm 단위 올림
  R6 연장 = 필요 − 장치 선 (추정) · 점퍼선 1개 = 20cm (추정 · 키트 점퍼선)
실행: python3 hardware/design/tools/harness.py [--design 파일]
담당: 박지원 (integration) · 2026-12-16 · 표준 라이브러리만
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, field
from pathlib import Path

import model as m
from model import Vec

# ---------- 기준값 (가정 · 실측 뒤 고침) ----------
# 상자 치수는 setup()이 설계 JSON에서 읽어 채움 (아래 값은 v4 기본값 · v3.7과 같음)
T0: Vec = (45.0, 6.0, -11.2)       # 제어부 윗면 출구 (오른벽 + 7 · 6 · 뒷벽 − 1.2)
E_TABLE: Vec = (44.0, -1.0, -11.2)  # 책상 위 장치용 출구
ZB, XR, XL, YTOP = -11.2, 39.2, -1.2, 73.7   # 상자 밖 선 자리
ZIN = -9.7         # 뒷벽 안쪽 선 자리 (25번 경로와 같음)
XRI = 37.3         # D 오른벽 안쪽
XPI = 23.3         # B 안 칸막이 쪽
G: dict[str, float] = {}   # 구역 경계 · 관통부 높이 · 키트 높이 (setup)
IN_ZONE_CM = 10.0  # 제어부 안 여유 (보드 ~ T0)
SLACK = 0.20       # 여유 20%
STEP_CM = 5.0      # 올림 단위
JUMPER_CM = 20.0   # 키트 점퍼선 1개 (추정)
LONG_CM = 100.0    # '긴 선' 기준
SPI_LONG_CM = 50.0  # RFID SPI 주의 기준 (추정)
I2C_MAX_CM = 100.0  # pinmap.md: SDP810 선 1m 이내
PF_PER_M = 100.0            # 점퍼선 · 리본 1m의 정전용량 (추정 · 보통 50 ~ 100pF/m)
PI_PULLUP_K = 1.8           # 파이 4 GPIO2 · 3에 붙어 있는 풀업 (kΩ)
ADAPTER_TO_LEVER_CM = 30.0  # 어댑터 DC선 절단 끝 ~ 레버 커넥터 (가정)
LEVER_LINKS_CM = 20.0       # 2구 레버 ~ 퓨즈 ~ 4구 레버 ~ AOD4184 모듈 전원 + 짧은 선 합 (가정)

# 관통부 (뒷벽): 24는 3D 모델 값 · 나머지는 💡 가정 (모델에 없음) · 좌표는 setup()이 채움
PASS: dict[str, tuple[str, float, float, bool]] = {}


def setup(objs: list[dict]) -> None:
    """설계 JSON에서 상자 치수 · 관통부 · 키트 높이를 읽어 기준값을 채움 (v3.5 숫자 = 같은 규칙으로 계산한 값)."""
    global T0, E_TABLE, ZB, XR, YTOP, ZIN, XRI, XPI
    (bx0, by0, bz0), (bx1, by1, _) = m.aabb(m.zone(objs, "B 청정 구역"))
    (_, _, _), (wt, _, _) = m.aabb(m.zone(objs, "D 에어샤워실"))
    (_, yd0, _), (_, yd1, _) = m.aabb(m.zone(objs, "분배 공간"))
    (_, ya0, _), (_, ya1, _) = m.aabb(m.zone(objs, "A 상류 챔버"))
    (_, yc0, _), (_, yc1, _) = m.aabb(m.zone(objs, "C 하부 리턴"))
    gp = m.center(m.one(objs, "24"))
    k4, k7 = m.center(m.one(objs, "4", "펠티어")), m.center(m.one(objs, "7", "펠티어"))
    zb = bz0
    T0, E_TABLE = (wt + 7.0, 6.0, zb - 1.2), (wt + 6.0, -1.0, zb - 1.2)
    ZB, XR, YTOP = zb - 1.2, wt + 1.2, ya1 + 1.2
    ZIN, XRI, XPI = zb + 0.3, wt - 0.7, bx1 - 0.7
    G.update(wb=bx1, wt=wt, yb0=by0, yb1=by1, yd1=yd1, ya0=ya0, yc=(yc0 + yc1) / 2, yp=gp[1], zb=zb,
             yk4=k4[1], yk7=k7[1], ypa=ya0 + 14.5, ypm=yd1 + 1.3)
    side4, side7 = ("큰 방열판 옆", "큰 방열판 옆") if m.has(objs, "4", "큰 팬") else ("제습 덧판 옆", "재가열 덧판 옆")
    PASS.clear()
    PASS.update({
        # id: (설명, x, y, 모델에 있음?)
        "24": ("B 뒷벽 · 3D 24번 (8×3cm)", gp[0], gp[1], True),
        "P-D": ("D 뒷벽 · 💡 가정", wt - 3.0, gp[1], False),
        "P-A": ("A 뒷벽 · 가습실 뒤 · 💡 가정", 8.0, G["ypa"], False),
        "P-M": ("중단 뒷벽 · 팬 판 위 · 💡 가정", bx1 / 2, G["ypm"], False),
        "P-C": ("C 뒷벽 · 💡 가정", bx1 / 2, G["yc"], False),
        "P-K4": (f"A 오른벽 · {side4} (z -7 · y {m.f1(k4[1])}) · 💡 가정", float("nan"), k4[1], False),
        "P-K7": (f"A 오른벽 · {side7} (z -6 · y {m.f1(k7[1])}) · 💡 가정", float("nan"), k7[1], False),
    })


def via_back(pid: str) -> list[Vec]:
    """T0 → 뒷벽 밖 (관통부 높이) → 관통부 → 안쪽."""
    _, x, y, _ = PASS[pid]
    return [T0, (T0[0], y, ZB), (x, y, ZB), (x, y, ZIN)]


@dataclass
class Run:
    key: str            # 핀 · 신호
    conn: str           # 연결 이름
    group: str          # 서보 · 팬 · 센서 · 구동 · 파이
    part: str           # 3D 부품 번호
    zone: str           # 장치가 있는 곳
    via: str            # 관통부 id · '밖'
    pts: list[Vec]
    wires: int          # 가닥 수
    lead_cm: float | None  # 장치 자체 선 (None = 확인 필요)
    lead_note: str
    kind: str           # servo · fan · i2c · spi · analog · digital · uart · p12 · p5
    assumed: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def path(self) -> float:
        return m.manhattan(self.pts)

    @property
    def need(self) -> float:
        return m.ceil_to((self.path + IN_ZONE_CM) * (1 + SLACK), STEP_CM)

    @property
    def ext(self) -> float | None:
        return None if self.lead_cm is None else max(0.0, self.need - self.lead_cm)

    @property
    def jumpers(self) -> int | None:
        e = self.ext
        return None if e is None else math.ceil(e / JUMPER_CM - 1e-9)


def build_runs(objs: list[dict]) -> list[Run]:
    c = lambda pid, name=None: m.center(m.one(objs, pid, name))  # noqa: E731
    runs: list[Run] = []
    yp, yc, ypa, ypm, yk4, yk7 = G["yp"], G["yc"], G["ypa"], G["ypm"], G["yk4"], G["yk7"]
    xw = G["wt"] - 0.6   # A 오른벽 안쪽 (v3.5 39.4)

    # ---------- ⚙️ 서보 (서보 보드 3핀: 갈 GND · 빨 5V · 주황 신호) ----------
    s = c("1", "서보")
    runs.append(Run("D26", "서보 · 외기 문", "서보", "1", "A 윗면 (밖)", "밖",
                    [T0, (T0[0], YTOP, ZB), (s[0], YTOP, ZB), s], 3, 25.0, "약 25 (추정)", "servo"))
    flaps = sorted((o for o in m.by_part(objs, "16") if o["name"].startswith("플랩")), key=lambda o: o["x"])
    svs = [o for o in m.by_part(objs, "16") if o["name"].startswith("서보") and "SG90" in o["name"]]   # v4부터 모델에 있음 (번호 순 = D27 · D38 · D39)
    for i, (key, o) in enumerate(zip(("D27", "D38", "D39"), svs)):
        sv: Vec = (o["x"], o["y"], round(o["z"] - o["sz"] / 2, 2))
        runs.append(Run(key, f"서보 · 리턴 플랩 {i + 1}", "서보", "16", "C (바닥 밑)", "P-C",
                        via_back("P-C") + [(sv[0], yc, ZIN), (sv[0], yc, sv[2]), sv], 3, 25.0, "약 25 (추정)", "servo",
                        notes=["SG90은 B 바닥 밑면 · 선은 C 안에서 뒷벽으로"]))
    for i, (key, f) in enumerate(zip(("D27", "D38", "D39"), [] if svs else flaps)):
        hinge_x = f["x"] - (f["sx"] / 2) * math.cos(math.radians(f["rz"]))
        sv = (round(hinge_x, 1), yc, f["z"] - f["sz"] / 2 - 1.0)  # 경첩 축 뒤쪽 끝 · C 안 (가정)
        runs.append(Run(key, f"서보 · 리턴 플랩 {i + 1}", "서보", "16", "C (가정)", "P-C",
                        via_back("P-C") + [(sv[0], yc, ZIN), sv], 3, 25.0, "약 25 (추정)", "servo",
                        assumed=True, notes=["모델에 서보 없음 · 플랩 경첩 뒤 C 안으로 가정"]))
    s = c("15", "서보")
    runs.append(Run("D28", "서보 · 안쪽 자동문", "서보", "15", "B", "24",
                    via_back("24") + [(XPI, yp, ZIN), (XPI, yp, s[2]), s], 3, 25.0, "약 25 (추정)", "servo"))
    s = c("17", "서보")
    runs.append(Run("D29", "서보 · 바깥문 (직접 여닫음)", "서보", "17", "D", "P-D",
                    via_back("P-D") + [(XRI, yp, ZIN), (XRI, yp, s[2]), s], 3, 25.0, "약 25 (추정)", "servo"))
    s = c("8", "서보")
    runs.append(Run("D30", "서보 · 가습실 문", "서보", "8", "A", "P-A",
                    via_back("P-A") + [(8.0, s[1], ZIN), (s[0], s[1], ZIN), s], 3, 25.0, "약 25 (추정)", "servo"))

    # ---------- 🌀 팬 (팬 보드 4핀: 1 GND · 2 +12V · 3 TACH · 4 PWM) ----------
    for i, (key, name) in enumerate((("D11 · D18", "P12 Pro 1"), ("D11 · D19", "P12 Pro 2"))):
        f = m.one(objs, "12", name)
        corner: Vec = (f["x"] + (5.5 if i == 0 else -5.5), ypm, -5.5)  # 뒤쪽 모서리에서 선이 나옴 (추정)
        runs.append(Run(key, f"팬 · 챔버 {i + 1} (PWM · 회전수)", "팬", "12", "중단 (팬 판 위)", "P-M",
                        via_back("P-M") + [(corner[0], ypm, ZIN), corner], 4, 40.0,
                        "40 (제조사 표기 · 확인 필요)", "fan"))
    f = m.one(objs, "20", "P12 Pro")
    corner = (f["x"] + 5.5, f["y"] + 5.5, f["z"])  # 오른쪽 위 모서리 (추정)
    if m.has(objs, "20", "상자 오른판"):   # v4.1부터: 팬이 뒷벽 밖 상자에 있어 관통부를 안 지남
        side = m.one(objs, "20", "상자 오른판")
        xo, fzc = round(side["x"] + side["sx"] / 2, 2), f["z"]
        runs.append(Run("D12 · D2", "팬 · 에어샤워 (PWM · 회전수)", "팬", "20", "D 뒷벽 밖 (팬 상자)", "밖",
                        [T0, (T0[0], T0[1], fzc), (T0[0], f["y"], fzc), (xo, f["y"], fzc), (corner[0], f["y"], fzc)], 4, 40.0,
                        "40 (제조사 표기 · 확인 필요)", "fan", notes=["팬 상자 오른판 구멍으로 바로 나옴"]))
    else:
        runs.append(Run("D12 · D2", "팬 · 에어샤워 (PWM · 회전수)", "팬", "20", "D (뒷벽)", "P-D",
                        via_back("P-D") + [(corner[0], yp, ZIN), (corner[0], corner[1], ZIN), corner], 4, 40.0,
                        "40 (제조사 표기 · 확인 필요)", "fan"))

    # ---------- 📡 센서 (VCC · GND는 센서 레일 · 신호는 Mega) ----------
    pm = c("S7", "PM-G7")
    stand_x = pm[0] + 0.25
    floor_y = G["yb0"] + 0.2
    xs = pm[0] + 4.5   # 장비 사이 바닥 (v3.5 17.5) · v4는 장비가 없고 리턴 플랩 3(x 7 ~ 14) 오른쪽
    to_stand = via_back("24") + [(xs, yp, ZIN), (xs, floor_y, ZIN), (xs, floor_y, pm[2]),
                                 (stand_x, floor_y, pm[2])]
    runs.append(Run("D17", "PM-G7 (TX → RX2)", "센서", "S7", "B (받침대)", "24",
                    to_stand + [(stand_x, pm[1] - 0.6, pm[2])], 3, None, "확인 필요 (8핀 케이블)", "uart",
                    notes=["M2 · M3 장비 사이 바닥으로 → 받침대" if m.has(objs, "M2", "식각기") else f"리턴 플랩 3 오른쪽 바닥(x {m.f1(xs)})으로 → 받침대"]))
    v41 = m.has(objs, "S1", "AHT20")   # v4.1부터: 이름 = 종류-자리(역할) · 번호 S1 ~ S12
    if v41:
        main_s, s2, s3, s4 = c("S1", "AHT20"), c("S2"), c("S3"), c("S4")
        post = to_stand[:3] + [(xs, floor_y, 3.1), (main_s[0], floor_y, 3.1), (main_s[0], main_s[1], 3.1)]   # 센서 기둥을 타고 올라감
        runs.append(Run("파이 GPIO2 · 3", "★ 온습도·기압-청정 (메인) AHT20+BMP280 — 3.3V · GND · SDA · SCL", "센서", "S1", "B (센서 기둥)", "24",
                        post + [main_s], 4, 0.0, "핀 (점퍼선)", "i2c",
                        notes=["파이 40핀 1 · 3 · 5 · 9 · 길이는 표 5 아래 설명 확인"]))
        runs.append(Run("D23", "온습도-청정 (예비) DHT11", "센서", "S2", "B (센서 기둥)", "24",
                        post + [(s2[0], s2[1], 3.1), s2], 3, 0.0, "핀 (점퍼선)", "digital", notes=["메인 센서 바로 옆"]))
        runs.append(Run("D36", "온습도-HEPA 앞 (감시) DHT11", "센서", "S3", "A", "P-A",
                        via_back("P-A") + [(8.0, s3[1], ZIN), (G["wb"] - 0.2, s3[1], ZIN), (G["wb"] - 0.2, s3[1], s3[2]),
                                           (s3[0] + 0.8, s3[1], s3[2])], 3, 0.0, "핀 (점퍼선)", "digital",
                        notes=["팬 흡입구 위를 피해 뒷벽 → 오른쪽 → 앞"]))
        runs.append(Run("D40", "온습도-외기 (비교) DHT11", "센서", "S4", "A 윗면 (밖)", "밖",
                        [T0, (T0[0], YTOP, ZB), (s4[0], YTOP, ZB), (s4[0], YTOP, s4[2])], 3, 0.0, "핀 (점퍼선)", "digital",
                        notes=["뒷벽 → 윗면 · 외기 문이 도는 자리 왼쪽"]))
    else:
        s2 = c("S2")
        runs.append(Run("D23", "DHT11 · 청정 작업 높이 (S2)", "센서", "S2", "B (받침대)", "24",
                        to_stand + [(stand_x, pm[1] - 0.8, pm[2]), (stand_x, pm[1] - 0.8, 3.1),
                                    (stand_x, s2[1], 3.1), (s2[0], s2[1], s2[2] + 0.3)], 3, 0.0, "핀 (점퍼선)", "digital",
                        notes=["받침대를 PM-G7 위로 연장한다고 가정"]))
        s1 = c("S1")
        runs.append(Run("D22", "DHT11 · 청정 위 (S1)", "센서", "S1", "B", "24",
                        via_back("24") + [(0.7, yp, ZIN), (0.7, yp, s1[2]), (0.7, s1[1], s1[2])], 3, 0.0,
                        "핀 (점퍼선)", "digital"))
        s3 = c("S3")
        runs.append(Run("D24", "DHT11 · 청정 아래 (S3)", "센서", "S3", "B", "24",
                        via_back("24") + [(XPI, yp, ZIN), (XPI, yp, s3[2]), (XPI, s3[1], s3[2])], 3, 0.0,
                        "핀 (점퍼선)", "digital", notes=[f"안쪽 문 위(y {m.f1(yp)})로 돌아감"]))
        s6 = c("S6")
        runs.append(Run("D36", "DHT11 · 공기 정화부 (S6)", "센서", "S6", "A", "P-A",
                        via_back("P-A") + [(8.0, s6[1], ZIN), (G["wb"] - 0.2, s6[1], ZIN), (G["wb"] - 0.2, s6[1], s6[2]),
                                           (s6[0] + 0.8, s6[1], s6[2])], 3, 0.0, "핀 (점퍼선)", "digital",
                        notes=["팬 흡입구 위를 피해 뒷벽 → 오른쪽 → 앞"]))
        s4 = c("S4")
        runs.append(Run("D37", "DHT11 · 에어샤워실 (S4)", "센서", "S4", "D", "P-D",
                        via_back("P-D") + [(XRI, yp, ZIN), (XRI, yp, s4[2]), (XRI, s4[1], s4[2])], 3, 0.0,
                        "핀 (점퍼선)", "digital"))
        s5 = c("S5")
        runs.append(Run("D40", "DHT11 · 외부 (S5)", "센서", "S5", "D 오른벽 밖", "밖",
                        [T0, (XR, T0[1], ZB), (XR, s5[1], ZB), (XR, s5[1], s5[2]), s5], 3, 0.0, "핀 (점퍼선)", "digital"))
    us = c("S10")
    runs.append(Run("D34 · D35", "HC-SR04 (TRIG · ECHO)", "센서", "S10", "D (정면 쪽)", "P-D",
                    via_back("P-D") + [(XRI, yp - 1, ZIN), (XRI, yp - 1, us[2] + 0.1), (us[0], yp - 1, us[2] + 0.1),
                                       (us[0], us[1] + 1.0, us[2] + 0.1)], 4, 0.0, "핀 (점퍼선)", "digital",
                    notes=[f"바깥문 · D29 서보 위(y {m.f1(yp - 1)})로 돌아감"]))
    sdp = c("S9", "SDP810")
    box41 = m.has(objs, "20", "상자 위판")   # v4.1부터 팬 상자(윗면 y 21.1) 위로 지나감
    over = "에어샤워 팬 상자 위" if box41 else "에어샤워 흡입구 Ø11 위"
    hole = box41 or m.has(objs, "20", "흡입구")   # v4부터 D 뒤판에 흡입구 Ø11 → 그 위(관통부 24 높이)로 돌아감
    runs.append(Run("D20 · D21", "SDP810 (I2C SDA · SCL)", "센서", "S9", "B 뒷벽 밖", "밖",
                    [T0, (T0[0], yp, ZB), (sdp[0], yp, ZB), sdp] if hole else [T0, (T0[0], sdp[1], ZB), (sdp[0], sdp[1], ZB), sdp],
                    4, None, "확인 필요 (커넥터)", "i2c", notes=[f"{over}(y {m.f1(yp)})로 돌아감"] if hole else []))
    if not v41:
        bh = c("S16")
        runs.append(Run("I2C (선택)", "BH1750 (SDP810과 같은 버스)", "센서", "S16", "D 천장", "P-D",
                        via_back("P-D") + [(G["wt"] - 3, G["yb1"] - 0.6, ZIN), (G["wt"] - 3, G["yb1"] - 0.6, bh[2]), (bh[0], G["yb1"] - 0.4, bh[2])], 4, 0.0,
                        "핀 (점퍼선)", "i2c"))
    ppd = c("S8")
    if v41:
        runs.append(Run("D25", "먼지-외기 (비교) PPD42NS (펄스)", "센서", "S8", "A 윗면 (밖)", "밖",
                        [T0, (T0[0], YTOP, ZB), (ppd[0], YTOP, ZB), (ppd[0], YTOP, ppd[2])], 3, None,
                        "확인 필요 (5핀 케이블)", "digital", notes=["뒷벽 → 윗면 · 5핀 케이블을 연장"]))
    elif ppd[2] < G["zb"]:   # v4: 급수병 기둥에 자리를 내주고 B 뒷벽 밖으로 → SDP810처럼 에어샤워 흡입구 위로 돌아감
        runs.append(Run("D25", "PPD42NS (펄스)", "센서", "S8", "B 뒷벽 밖 (왼쪽)", "밖",
                        [T0, (T0[0], yp, ZB), (ppd[0], yp, ZB), (ppd[0], ppd[1], ZB)], 3, None,
                        "확인 필요 (5핀 케이블)", "digital", notes=[f"에어샤워 흡입구 Ø11 위(y {m.f1(yp)})로 돌아감"]))
    else:
        runs.append(Run("D25", "PPD42NS (펄스)", "센서", "S8", "B 왼벽 밖", "밖",
                    [T0, (T0[0], ppd[1], ZB), (XL, ppd[1], ZB), (XL, ppd[1], ppd[2])], 3, None,
                    "확인 필요 (5핀 케이블)", "digital",
                    notes=["재순환 주름관과 왼벽 사이 2cm 틈으로 지나감" if m.has(objs, "2", "벽 구멍 Ø7")
                           else "재순환 주름관(보류)이 생기면 바깥으로 돌아 약 +11cm"]))
    kit2 = m.has(objs, "4", "큰 팬")   # v3.8: 키트 JK-A-CH1 (키트마다 팬 2개)
    n1 = c("S11")
    runs.append(Run("A0", "NTC · 제습 작은 방열판 (S11)" if kit2 else "NTC · 제습 냉각판 (S11)", "센서", "S11", "A (제습 통로 안)", "P-K4",
                    [T0, (XR, T0[1], ZB), (XR, yk4, ZB), (XR, yk4, -7.0), (xw, yk4, -7.0), (xw, yk4 - 2.5, -7.0),
                     (xw, yk4 - 2.5, n1[2]), n1], 2, None, "확인 필요 (NTC MF5A-3 도착 전)", "analog",
                    notes=["제습 통로 벽(아크릴 2T) 통과" if kit2 else "제습 통로 벽(아크릴 2T) 통과 또는 덧판 구멍으로", "10kΩ 분압은 제어부 (Mega 5V)"]))
    n2 = c("S12")
    runs.append(Run("A1", "NTC · 재가열 큰 방열판 (S12)" if kit2 else "NTC · 재가열 방열판 (S12)", "센서", "S12", "A", "P-K7",
                    [T0, (XR, T0[1], ZB), (XR, yk7, ZB), (XR, yk7, -6.0), (xw, yk7, -6.0), (xw, yk7 - 5.0, -6.0),
                     (xw, yk7 - 5.0, n2[2]), n2], 2, None, "확인 필요 (NTC MF5A-3 도착 전)", "analog",
                    notes=["10kΩ 분압은 제어부 (Mega 5V)"]))
    if v41:
        q1, q2 = c("S5"), c("S6")
        runs.append(Run("A2", "가스-외기 (기준) MQ-135", "센서", "S5", "A 윗면 (밖)", "밖",
                        [T0, (T0[0], YTOP, ZB), (q1[0], YTOP, ZB), (q1[0], YTOP, q1[2])], 3, 0.0, "핀 (점퍼선)", "analog"))
        runs.append(Run("A4", "가스-청정 (비교) MQ-135", "센서", "S6", "B (바닥)", "24",
                        via_back("24") + [(q2[0], yp, ZIN), (q2[0], floor_y, ZIN), (q2[0], floor_y, round(q2[2] - 1.0, 2))], 3, 0.0,
                        "핀 (점퍼선)", "analog", notes=["뒷벽을 타고 바닥까지 내려와 플랩 3 왼쪽으로"]))
    else:
        q1 = c("S13")
        runs.append(Run("A2", "MQ-135 ① 외기 흡입구 옆", "센서", "S13", "A 윗면 (밖)", "밖",
                        [T0, (T0[0], YTOP, ZB), (q1[0], YTOP, ZB), (q1[0], YTOP, q1[2])], 3, 0.0, "핀 (점퍼선)", "analog"))
        q2 = c("S14")
        runs.append(Run("A3", "MQ-135 ② 바깥문 옆", "센서", "S14", "D 오른벽 밖", "밖",
                        [T0, (XR, T0[1], ZB), (XR, q2[1], ZB), (XR, q2[1], q2[2]), q2], 3, 0.0, "핀 (점퍼선)", "analog",
                        notes=["바깥문 위로 지나감"]))
        q3 = c("S15")
        if q3[1] > G["yb0"]:   # v4: 청정 구역 바닥 (리턴 플랩 3 옆)
            runs.append(Run("A4", "MQ-135 ③ 청정 구역 (리턴 플랩 옆)", "센서", "S15", "B (바닥)", "24",
                            via_back("24") + [(q3[0], yp, ZIN), (q3[0], floor_y, ZIN), (q3[0], floor_y, round(q3[2] - 1.0, 2))], 3, 0.0,
                            "핀 (점퍼선)", "analog", notes=["뒷벽을 타고 바닥까지 내려와 플랩 3 왼쪽으로"]))
        else:
            runs.append(Run("A4", "MQ-135 ③ 실내 기준", "센서", "S15", "책상 위 (상자 왼쪽 앞)", "밖",
                        [E_TABLE, (q3[0], E_TABLE[1], ZB), (q3[0], E_TABLE[1], q3[2]), q3], 3, 0.0, "핀 (점퍼선)",
                        "analog", notes=["책상 위로 상자 뒤 → 왼쪽 → 앞"]))

    if m.has(objs, "26", ""):   # v4: 문 안내 LED (공통 음극 · 색마다 220 ~ 330Ω은 제어부 쪽)
        l2, l3 = m.center(m.one(objs, "26", "RGB LED #2")), m.center(m.one(objs, "26", "RGB LED #3"))
        runs.append(Run("D47 · D48 · D49", "RGB LED #2 (안쪽 문 위 · B 쪽)", "센서", "26", "B", "24",
                        via_back("24") + [(XPI, yp, ZIN), (XPI, yp, l2[2]), l2], 4, 0.0, "핀 (점퍼선)", "digital",
                        notes=["R · G · B · GND 4가닥 · 저항은 제어부 쪽"]))
        runs.append(Run("D31 · D32 · D33", "RGB LED #3 (바깥문 위 · 바깥)", "센서", "26", "D 오른벽 밖", "밖",
                        [T0, (XR, T0[1], ZB), (XR, l3[1], ZB), (XR, l3[1], l3[2]), l3], 4, 0.0, "핀 (점퍼선)", "digital",
                        notes=["R · G · B · GND 4가닥 · 저항은 제어부 쪽"]))

    # ---------- ❄️🔥🌫 구동 (전원선) ----------
    runs.append(Run("D3 → AOD4184 모듈 #1", "제습 펠티어 (모듈 부하 − · 4구 레버 + → 펠티어 소자 본체)", "구동", "4", "A 오른벽 (벽 안 TEC)", "밖",
                    [T0, (XR, T0[1], ZB), (XR, yk4, ZB), (XR, yk4, -5.2)], 2, None, "확인 필요 (TEC 리드)", "p12",
                    notes=["16AWG 실리콘 2심 · 4.5~6.2A", "TEC 선은 바깥 방열판 뒤쪽 끝에서 나온다고 가정"]))
    runs.append(Run("D5 → AOD4184 모듈 #2", "재가열 펠티어 (모듈 부하 − · 4구 레버 + → 펠티어 소자 본체)", "구동", "7", "A 오른벽 (벽 안 TEC)", "밖",
                    [T0, (XR, T0[1], ZB), (XR, yk7, ZB), (XR, yk7, -5.2)], 2, None, "확인 필요 (TEC 리드)", "p12",
                    notes=["16AWG 실리콘 2심 · 4.5~6.2A"]))
    if kit2:
        # v3.8 · 12/22 전기 도면: 제어부 4구 레버(+) · 3구 레버(−)에서 16AWG 파랑 · 검정 한 쌍만 키트로 →
        # 키트 쪽(A 오른벽 밖) 3구 레버 2개(팬 + · 팬 −)에서 큰 팬 · 작은 팬 선을 모음 → 벽 안쪽 팬은 자기 선이 벽을 지나 레버까지
        bf = m.one(objs, "4", "큰 팬")
        o1 = (bf["x"], bf["y"] - bf["sy"] / 2 + 0.2, bf["z"] - bf["sz"] / 2 + 0.2)
        runs.append(Run("12V 10A #1", "제습 키트 팬 한 쌍 (4구 레버 + · 3구 레버 − → 키트 쪽 3구 레버 2개 · 큰 팬 옆)", "구동", "4", "A 오른벽 밖", "밖",
                        [T0, (o1[0], T0[1], ZB), (o1[0], o1[1], ZB), o1], 2, None,
                        "확인 필요 (쿨링 키트 팬 선)", "p12", notes=["16AWG 파랑 + · 검정 − 한 쌍", "12V 10A 구간 → 점퍼선 금지 (power.md)"]))
        sf = m.one(objs, "4", "작은 팬")
        s1 = (sf["x"], sf["y"] - sf["sy"] / 2 + 0.2, sf["z"] - sf["sz"] / 2)
        runs.append(Run("키트 #1 작은 팬 선", "제습 키트 작은 팬 (안쪽) → 키트 쪽 3구 레버 (팬 자체 선)", "구동", "4", "A (제습 통로 안)", "P-K4",
                        [o1, (o1[0], o1[1], -7.0), (XR, o1[1], -7.0), (XR, yk4, -7.0), (xw, yk4, -7.0), (xw, s1[1], -7.0), (s1[0], s1[1], -7.0), s1],
                        2, None, "확인 필요 (작은 팬 선)", "fanlead",
                        notes=["벽과 제습 통로 벽을 지남 · 모자라면 키트 쪽 레버까지만 연장", "팬 0.1A (추정)"]))
        sf = m.one(objs, "7", "작은 팬")
        o2 = (sf["x"], sf["y"] - sf["sy"] / 2 + 0.2, sf["z"] - sf["sz"] / 2)
        runs.append(Run("12V 10A #2", "재가열 키트 팬 한 쌍 (4구 레버 + · 3구 레버 − → 키트 쪽 3구 레버 2개 · 작은 팬 옆)", "구동", "7", "A 오른벽 밖", "밖",
                        [T0, (o2[0], T0[1], ZB), (o2[0], o2[1], ZB), o2], 2, None,
                        "확인 필요 (쿨링 키트 팬 선)", "p12", notes=["16AWG 파랑 + · 검정 − 한 쌍", "12V 10A 구간 → 점퍼선 금지"]))
        bf = m.one(objs, "7", "큰 팬")
        b2 = (bf["x"] + bf["sx"] / 2, bf["y"], bf["z"] - bf["sz"] / 2)
        runs.append(Run("키트 #2 큰 팬 선", "재가열 키트 큰 팬 (안쪽) → 키트 쪽 3구 레버 (팬 자체 선)", "구동", "7", "A (벽 안쪽)", "P-K7",
                        [o2, (o2[0], o2[1], -6.0), (XR, o2[1], -6.0), (XR, yk7, -6.0), (xw, yk7, -6.0), (b2[0], yk7, -6.0), b2],
                        2, None, "확인 필요 (큰 팬 선)", "fanlead",
                        notes=["키트를 뒤집어 달아 큰 팬이 A 안쪽 → 선이 벽을 지남", "팬 0.20A (사진 · 라벨 확인)"]))
    else:
        kf = m.one(objs, "4", "방열팬")
        corner = (kf["x"], kf["y"] - kf["sy"] / 2 + 0.2, kf["z"] - kf["sz"] / 2 + 0.2)
        runs.append(Run("12V 10A #1", "제습 쿨링 키트 팬 (4구 레버 + · 3구 레버 − → 팬)", "구동", "4", "A 오른벽 밖", "밖",
                        [T0, (corner[0], T0[1], ZB), (corner[0], corner[1], ZB), corner], 2, None,
                        "확인 필요 (쿨링 키트 팬 선)", "p12", notes=["12V 10A 구간 → 점퍼선 금지 (power.md)"]))
    if not kit2:
        kf = m.one(objs, "7", "방열팬")
        corner = (kf["x"] + kf["sx"] / 2, kf["y"], kf["z"] - kf["sz"] / 2)
        runs.append(Run("12V 10A #2", "재가열 쿨링 키트 팬 (안쪽 · 4구 레버 + · 3구 레버 − → 팬)", "구동", "7", "A (벽 안쪽)", "P-K7",
                        [T0, (XR, T0[1], ZB), (XR, yk7, ZB), (XR, yk7, -6.0), (xw, yk7, -6.0),
                         (corner[0], yk7, -6.0), corner], 2, None, "확인 필요 (쿨링 키트 팬 선)", "p12",
                        notes=["키트를 뒤집어 달아 팬이 A 안쪽 → 선이 벽을 지나야 함", "12V 10A 구간 → 점퍼선 금지"]))
    hf = m.one(objs, "10", "V 팬")
    v12 = m.has(objs, "10", "12V 팬")   # v3.7: 12V 0.2A · 전원은 팬 보드 (v3.6까지 5V 0.35A · SRM05020 #3)
    corner = (hf["x"] + hf["sx"] / 2, hf["y"] + hf["sy"] / 2, hf["z"] - hf["sz"] / 2)
    runs.append(Run("D6 → AOD4184 모듈 #3", f"가습실 {'12V' if v12 else '5V'} 팬 (모듈 부하 − · 3구 레버 + → 팬)", "구동", "10", "A (가습실 안)", "P-A",
                    via_back("P-A") + [(8.0, ypa + 4.5, ZIN), (8.0, ypa + 4.5, G["zb"] + 2.2), (2.6, ypa + 4.5, G["zb"] + 2.2), (2.6, ypa + 4.5, corner[2]),
                                       corner], 2, None, "확인 필요 (2핀 팬 선)", "p12fan" if v12 else "p5",
                    notes=["가습실 벽(아크릴 2T) 통과 · 물 트레이보다 위로", ("0.2A" if v12 else "0.35A") + " · 1N4007 팬 양 끝"]))

    # ---------- 🖥 파이 ----------
    rf = m.center(m.one([o for o in objs if m.part_id(o) == "18"], "18"))
    runs.append(Run("Pi SPI", "RFID RC522 (SPI · 3.3V)", "파이", "18", "D 오른벽 밖 (바깥문 옆)", "밖",
                    [T0, (XR, T0[1], ZB), (XR, yc, ZB), (XR, yc, rf[2]), (XR, rf[1], rf[2]), (rf[0] + 0.2, rf[1], rf[2])],
                    7, 0.0, "핀 (점퍼선)", "spi", notes=[f"바깥문 아래(y {m.f1(yc)})로 돌아감"]))
    if m.has(objs, "18-2", ""):   # v4 💡: 퇴실용 #2는 #1 선에서 6가닥을 이어 받고 CS(CE1)만 파이에서 따로
        r2, zf = m.center(m.one(objs, "18-2")), -ZB
        runs.append(Run("Pi SPI (#1에서 이어서)", "RFID RC522 #2 퇴실용 (SCK · MOSI · MISO · RST · 3.3V · GND)", "파이", "18-2", "정면 바깥 (안쪽 문 옆)", "밖",
                        [(XR, yc, rf[2]), (XR, yc, zf), (r2[0], yc, zf), (r2[0], r2[1], zf)], 6, 0.0, "핀 (점퍼선)", "spi",
                        notes=["RC522 #1로 가는 선의 모서리에서 갈라짐"]))
        runs.append(Run("Pi GPIO7 (CE1)", "RFID RC522 #2 퇴실용 (SDA = CS만)", "파이", "18-2", "정면 바깥 (안쪽 문 옆)", "밖",
                        [T0, (XR, T0[1], ZB), (XR, yc, ZB), (XR, yc, zf), (r2[0], yc, zf), (r2[0], r2[1], zf)], 1, 0.0, "핀 (점퍼선)", "spi",
                        notes=["RC522 #1 선과 한 묶음"]))
    if v41:   # 센서 이름을 도면과 같게 (종류-자리(역할))
        name = {"D17": "먼지-청정 (메인) PM-G7 (TX → RX2)", "D34 · D35": "사람-에어샤워실 HC-SR04 (TRIG · ECHO)",
                "D20 · D21": "차압-청정↔외기 SDP810 (I2C SDA · SCL)", "A0": "방열판-제습 NTC (작은 방열판)", "A1": "방열판-재가열 NTC (큰 방열판)"}
        for r in runs:
            r.conn = name.get(r.key, r.conn)
    return runs


def flags(r: Run) -> list[str]:
    out: list[str] = []
    if r.kind == "servo" and (r.ext or 0) > 0:
        out.append("서보 연장")
    if r.need >= LONG_CM:
        out.append("긴 선")
    if r.kind == "spi" and r.need >= SPI_LONG_CM:
        out.append("SPI 긴 선")
    if r.kind == "i2c":
        out.append("I2C")
    if r.via != "밖":
        out.append(f"관통 {r.via}" + ("" if PASS[r.via][3] else " 💡"))
    if r.assumed:
        out.append("위치 가정")
    if r.kind in ("p12", "fanlead"):
        out.append("12V 10A 구간")
    if r.lead_cm is None:
        out.append("장치 선 확인")
    return out


def lead_ext(r: Run) -> tuple[str, str]:
    if r.lead_cm is None:
        return r.lead_note, "필요 − 실물 선"
    e = r.ext or 0.0
    j = r.jumpers or 0
    if e <= 0:
        return r.lead_note, "없음"
    return r.lead_note, f"{m.f1(e)} (점퍼 {j}개)"


def table(runs: list[Run], groups: tuple[str, ...]) -> str:
    rows = []
    for r in runs:
        if r.group not in groups:
            continue
        lead, ext = lead_ext(r)
        rows.append([f"`{r.key}`", r.conn, f"{r.part} · {m.fv(r.pts[-1])}", f"{r.zone} · {r.via}",
                     m.f1(r.path), f"**{m.f1(r.need)}**", lead, ext, r.wires, " · ".join(flags(r))])
    return m.md_table(["핀 · 신호", "연결", "3D 번호 · 끝점", "구역 · 관통", "경로", "필요", "장치 선", "연장",
                       "가닥", "표시"], rows)


def i2c_report(runs: list[Run]) -> str:
    sdp = next(r for r in runs if r.key == "D20 · D21")
    bh = next((r for r in runs if r.key == "I2C (선택)"), None)
    if bh is None:   # v4.1: 메가 버스에는 SDP810만 · 메인 센서는 파이의 다른 버스
        pi = next(r for r in runs if r.key == "파이 GPIO2 · 3")
        cap = PF_PER_M * pi.need / 100 + 30                      # 선 + 핀 · 기판 (추정)
        rise = 0.8473 * PI_PULLUP_K * cap                        # ns (kΩ × pF) · I2C 규격 tr = 0.8473 RC
        return m.md_table(["I2C 버스", "장치", "버스 전체 (cm)", "판단"], [
            ["메가 D20 · D21 (5V 쪽)", "SDP810 1개", m.f1(sdp.need), "✅ 1m 이내" if sdp.need <= I2C_MAX_CM else "⚠️ 1m 넘음"],
            ["파이 GPIO2 · 3 (3.3V)", "AHT20+BMP280 1개", m.f1(pi.need),
             f"계산으로는 됨 — 선 {m.f1(PF_PER_M)}pF/m (추정) → 약 {cap:.0f}pF · 파이 풀업 1.8kΩ → 신호가 올라가는 시간 약 {rise:.0f}ns (100kHz 한계 1000ns) · 실물에서 확인"],
        ])
    # 데이지 체인: SDP810 → BH1750 (SDP810 자리에서 P-D로)
    s = sdp.pts[-1]
    _, px, py, _ = PASS["P-D"]
    chain_pts = [s, (s[0], s[1], ZB), (px, s[1], ZB), (px, py, ZB), (px, py, ZIN)] + bh.pts[4:]
    chain_need = m.ceil_to(m.manhattan(chain_pts) * (1 + SLACK), STEP_CM)
    rows = [
        ["SDP810만", m.f1(sdp.need), "—", m.f1(sdp.need), "✅ 1m 이내" if sdp.need <= I2C_MAX_CM else "⚠️ 1m 넘음"],
        ["+ BH1750 따로 (별 모양)", m.f1(sdp.need), m.f1(bh.need), m.f1(sdp.need + bh.need),
         "⚠️ 1m 넘음" if sdp.need + bh.need > I2C_MAX_CM else "✅"],
        ["+ BH1750 이어서 (SDP810 → BH1750)", m.f1(sdp.need), m.f1(chain_need), m.f1(sdp.need + chain_need),
         "⚠️ 1m 넘음" if sdp.need + chain_need > I2C_MAX_CM else "✅"],
    ]
    return m.md_table(["I2C 버스 구성", "SDP810 쪽 (cm)", "BH1750 쪽 (cm)", "버스 전체 (cm)", "pinmap 1m"], rows)


def pass_report(runs: list[Run]) -> str:
    rows = []
    for pid, (desc, _x, _y, in_model) in PASS.items():
        rs = [r for r in runs if r.via == pid]
        if not rs:
            continue
        extra = " + 카메라 리본 1장" if pid == "24" else ""
        rows.append([f"`{pid}`", desc, "✅" if in_model else "💡 없음", len(rs),
                     f"{sum(r.wires for r in rs)}{extra}", ", ".join(r.key for r in rs)])
    return m.md_table(["관통부", "자리", "3D 모델", "선 묶음", "가닥", "지나가는 연결"], rows)


def summary(runs: list[Run]) -> str:
    servo = [r for r in runs if r.kind == "servo"]
    longest = sorted(runs, key=lambda r: r.need, reverse=True)[:6]
    p12 = [r for r in runs if r.kind == "p12"]
    fixed = 2 * (ADAPTER_TO_LEVER_CM + LEVER_LINKS_CM)
    leads = [r for r in runs if r.kind == "fanlead"]   # v3.8: 벽 안쪽 팬 자체 선 (키트 쪽 레버까지)
    lines = [
        f"- 연결 {len(runs)}개 · 긴 선(필요 {m.f1(LONG_CM)}cm 이상) {sum(1 for r in runs if r.need >= LONG_CM)}개",
        "- 가장 긴 선: " + " · ".join(f"{r.conn} {m.f1(r.need)}cm" for r in longest),
        f"- 서보 {len(servo)}개 모두 연장 필요 · 연장 합 {m.f1(sum(r.ext or 0 for r in servo))}cm "
        f"(서보 선 약 25cm (추정) 제외) · 점퍼 이음 합 {sum(r.jumpers or 0 for r in servo)}개 (한 가닥 기준)",
        f"- 점퍼선 개수 (가닥마다 {m.f1(JUMPER_CM)}cm 점퍼를 이을 때 · 가닥 수를 곱함): 서보 "
        f"{sum((r.jumpers or 0) * r.wires for r in servo)}개 · 전체 {sum((r.jumpers or 0) * r.wires for r in runs)}개 "
        "(연장 길이를 아는 연결만 · '장치 선 확인' 연결은 뺌)",
        f"- 12V 10A 구간(펠티어 · 쿨링 키트 팬) 필요 합 {m.f1(sum(r.need for r in p12))}cm (2심) + 어댑터 ~ 레버 "
        f"2 × {m.f1(ADAPTER_TO_LEVER_CM)} + 레버 ~ 퓨즈 ~ AOD4184 모듈 2 × {m.f1(LEVER_LINKS_CM)} (가정) = "
        f"약 {m.f1(sum(r.need for r in p12) + fixed)}cm "
        + ("(한 색 기준 · 팬은 키트마다 16AWG 한 쌍 → 키트 쪽 3구 레버 2개에서 큰 팬 · 작은 팬을 모음)" if leads
           else "(쿨링 키트 팬 연장도 16AWG로 할 때 · BOM 실리콘 2심 10m와 비교)"),
        *([f"- 벽 안쪽 팬 자체 선 → 키트 쪽 레버: " + " · ".join(f"{r.key} 필요 {m.f1(r.need)}cm" for r in leads)
           + " (팬 선 길이 확인 필요 · 모자라면 그 팬 선만 연장)"] if leads else []),
        f"- 관통부: 24 하나만 모델에 있음 · 💡 가정 {sum(1 for v in PASS.values() if not v[3])}곳",
    ]
    return "\n".join(lines)


def power_table(runs: list[Run], strip: bool = False) -> str:
    near = "제어부 뒤 (3D 27)" if strip else "제어부 옆 (가정)"   # v4부터 6구 멀티탭 2개 · 어댑터 자리가 3D에 있음
    tec = {r.key: r for r in runs if r.kind == "p12"}
    v12 = any(r.kind == "p12fan" for r in runs)
    lead = {r.key: r for r in runs if r.kind == "fanlead"}
    kit2 = bool(lead)   # v3.8: 키트마다 팬 2개 → 키트 쪽 3구 레버 2개에서 모음 (제어부 − 쪽은 3구 그대로)
    neg = "3구 레버(−)"
    fan1 = ([["1", "제어부 4구 레버(+) · 3구 레버(−) → 키트 쪽 3구 레버 2개 (팬 + · 팬 −)", "16AWG 파랑 · 검정 한 쌍", "A 오른벽 밖 (큰 팬 옆)", m.f1(tec["12V 10A #1"].need), "표 3"],
             ["1", "키트 쪽 레버 ← 제습 키트 큰 팬 · 작은 팬 (안쪽)", "팬 자체 선 · 작은 팬은 벽 통과", "A 오른벽 · A 안", f"작은 팬 {m.f1(lead['키트 #1 작은 팬 선'].need)}", "표 3 · P-K4 💡"]]
            if kit2 else
            [["1", "4구 · 3구 레버 → 제습 쿨링 키트 팬", "점퍼선 금지 구간", "A 오른벽 밖", m.f1(tec["12V 10A #1"].need), "표 3"]])
    fan2 = ([["2", "제어부 4구 레버(+) · 3구 레버(−) → 키트 쪽 3구 레버 2개 (팬 + · 팬 −)", "16AWG 파랑 · 검정 한 쌍", "A 오른벽 밖 (작은 팬 옆)", m.f1(tec["12V 10A #2"].need), "표 3"],
             ["2", "키트 쪽 레버 ← 재가열 키트 작은 팬 · 큰 팬 (안쪽)", "팬 자체 선 · 큰 팬은 벽 통과", "A 오른벽 · A 안", f"큰 팬 {m.f1(lead['키트 #2 큰 팬 선'].need)}", "표 3 · P-K7 💡"]]
            if kit2 else
            [["2", "4구 · 3구 레버 → 재가열 쿨링 키트 팬 (안쪽)", "점퍼선 금지 구간 · 벽 통과", "A 안", m.f1(tec["12V 10A #2"].need), "표 3 · P-K7 💡"]])
    hum_row = (["3", "팬 보드 12V + (ATO 2A 뒤) → 3구 레버 · 팬 보드 − → AOD4184 모듈 #3 전원 −", "점퍼선 또는 18AWG 2가닥", "제어부 안",
                "약 10~20 (가정)", "가습실 팬 12V 0.2A는 표 3" + ("" if strip else " · 구 6 비움")] if v12 else
               ["6", "SRM05020 #3 → 3구 레버 · AOD4184 모듈 #3 전원", "USB-A 탈피 케이블", "제어부 안", "30 또는 50 (BOM)",
                "가습실 팬은 표 3"])
    rows = [
        ["1", "12V 10A #1", f"DC선 절단 (몸체 쪽 20cm) → 16AWG {'파랑 · 검정' if kit2 else '2심'} → 2구 레버 · {neg}", near,
         "약 30 (가정)", "멀티탭 · 어댑터 자리는 3D 27번" if strip else "멀티탭 · 어댑터 자리 정한 뒤"],
        ["1", "2구 레버 → 퓨즈 7.5A → 4구 레버(+)", "퓨즈 홀더 선 (16AWG) · 4구 레버 → AOD4184 모듈 #1 전원 +", "제어부 안",
         "약 10~20 (가정)", "퓨즈 홀더 선 길이 확인"],
        ["1", "AOD4184 모듈 #1 부하 − · 4구 레버 + → 제습 펠티어 소자 본체", "16AWG 실리콘 2가닥", "A 오른벽", m.f1(tec["D3 → AOD4184 모듈 #1"].need),
         "표 3 · 키트 TEC 리드와 잇는 자리 정하기"],
        *fan1,
        ["2", "12V 10A #2 (같은 구성)", "〃", near, "약 30 (가정)", ""],
        ["2", "AOD4184 모듈 #2 부하 − · 4구 레버 + → 재가열 펠티어 소자 본체", "16AWG 실리콘 2가닥", "A 오른벽", m.f1(tec["D5 → AOD4184 모듈 #2"].need), "표 3"],
        *fan2,
        ["3", "12V 5A → 팬 보드", "전원선 일체형 + DC 암-탈피선", "제어부 안", "확인 필요 (선 길이)", "팬 3개는 표 3"],
        ["4", "SRM05020 #1 → 서보 보드", "USB-A 탈피 케이블 (30 · 50cm 중)", "제어부 안", "30 또는 50 (BOM)",
         "멀티탭 자리에서 닿는지"],
        ["5", "SRM05020 #2 → 센서 레일 (MB-102)", "USB-A 탈피 케이블", "제어부 안", "30 또는 50 (BOM)", ""],
        hum_row,
        ["7", "W&T 5V 3A → 파이 4", "USB-C (어댑터 선)", "제어부 안", "어댑터 선 그대로", ""],
        ["—", "파이 USB → 메가 USB", "USB A-B (BOM 6개 · 길이 확인 필요)", "제어부 안", "짧을수록 좋음", ""],
        ["—", "공통 GND (PCT-214)" if strip else "공통 GND (PCT-1-5)", "Mega GND · 팬 보드 − · 서보 보드 − · 센서 레일 −", "제어부 안", "각 10~15 (가정)",
         "⛔ 12V 10A #1 · #2 − 는 묶지 않음" if v12 else "⛔ 12V 10A #1 · #2 − · 가습실 팬 충전기 − 는 묶지 않음"],
    ]
    if strip:   # v4: 6구 멀티탭 2개 (A = 12V · B = 5V · 파이) → 예전 구 번호를 새 번호로 바꿈
        new = {"1": "A1", "2": "A2", "3": "A3", "4": "B1", "5": "B2", "7": "B3"}
        rows = [[new.get(r[0], r[0]), *r[1:]] for r in rows]
    return m.md_table(["멀티탭 구", "구간", "선", "자리", "길이 (cm)", "메모"], rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--design", type=Path, default=m.DESIGN_LATEST)
    a = ap.parse_args()
    objs = m.load(a.design)
    setup(objs)
    runs = build_runs(objs)
    z23 = m.one(objs, "23")
    lo, hi = m.aabb(z23)
    print(f"<!-- harness.py · {a.design.name} · 제어부(23) x {m.f1(lo[0])}~{m.f1(hi[0])} · "
          f"y {m.f1(lo[1])}~{m.f1(hi[1])} · z {m.f1(lo[2])}~{m.f1(hi[2])} -->\n")
    print("### 요약\n")
    print(summary(runs) + "\n")
    print("### 표 1 · ⚙️ 서보 · 🌀 팬\n")
    print(table(runs, ("서보", "팬")) + "\n")
    print("### 표 2 · 📡 센서 · 🖥 파이\n")
    print(table(runs, ("센서", "파이")) + "\n")
    print("### 표 3 · ❄️🔥🌫 구동 (보드 → 부하)\n")
    print(table(runs, ("구동",)) + "\n")
    print("### 표 4 · 🔌 어댑터 → 보드\n")
    print(power_table(runs, m.has(objs, "27", "")) + "\n")
    print("### 표 5 · I2C 버스\n")
    print(i2c_report(runs) + "\n")
    print("### 표 6 · 관통부별 가닥 수\n")
    print(pass_report(runs) + "\n")
    print("### 경로 꺾은점 (검산용)\n")
    for r in runs:
        print(f"- `{r.key}` {r.conn}: " + " → ".join(m.fv(p) for p in r.pts))


if __name__ == "__main__":
    main()
