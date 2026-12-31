#!/usr/bin/env python3
"""보드 핀맵 2장 → 도면_생성코드/svg/메가쉴드_핀맵.svg (Arduino Mega 2560 + Mega Sensor Shield V2.0), 라즈베리파이_핀맵.svg (Raspberry Pi 4)

메가는 선을 꽂는 쉴드를 위에서 본 모습으로 그려요 (묶음은 번호 순서). 파이는 공식 핀 그림의 자리를 따랐어요.
핀 번호의 기준은 전기/전체_핀맵.md예요. 거기가 바뀌면 gen_wiring.py와 이 파일을 함께 고쳐요.
실행하면 여기 적은 핀을 전체_핀맵.md, 어댑터 도면 ①~⑥과 하나씩 견줘요.
실행: python3 도면_생성코드/gen_pinmap.py [그림을 둘 폴더]   (PNG와 PDF는 make_all.py가 만들어요)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))

import draw as d  # noqa: E402
import gen_wiring as g  # noqa: E402
import model as m  # noqa: E402

NUM = " ①②③④⑤⑥"
COL = {1: "#1e5bb8", 2: "#b33a2e", 3: "#a0660a", 4: "#2f7a23", 5: "#0b7285", 6: "#6741d9"}      # 어댑터 도면 번호 색
WHAT = {1: "제습 키트", 2: "재가열 키트", 3: "팬 보드", 4: "서보 보드", 5: "센서 레일", 6: "파이와 메가"}
V5, V3, GND, FREE = "#d02b2b", "#d98200", "#1a1a1a", "#ffffff"

# 핀: (그림에 쓰는 짧은 이름, 부품, 부품 쪽 핀이나 선 색, 어댑터 도면, 비고)
Pin = tuple[str, str, str, int, str]
MEGA: dict[str, Pin] = {
    "D2": ("에어샤워 P12 Pro #3 TACH", "에어샤워 P12 Pro #3 (F3)", "3번 TACH", 3, "직렬 10kΩ을 지남"),
    "D3": ("AOD4184 #1 PWM (제습)", "AOD4184 #1, 제습 TEC1-12706", "초록 단자 PWM", 1, "약 490Hz"),
    "D4": ("황색등 2 S (오른쪽)", "황색등 2, YFROBOT RGBLED Module", "S", 6, "데이터 선 한 가닥 (확인 필요)"),
    "D5": ("AOD4184 #2 PWM (재가열)", "AOD4184 #2, 재가열 TEC1-12706", "초록 단자 PWM", 2, "약 490Hz, 최대 30%"),
    "D6": ("AOD4184 #3 PWM (가습실 팬)", "AOD4184 #3, 가습실 팬 12V", "초록 단자 PWM", 3, ""),
    "D7": ("AOD4184 #4 PWM (제습 작은 팬)", "AOD4184 #4, 제습 키트 작은 팬", "초록 단자 PWM", 1, "켜고 끄기만"),
    "D11": ("챔버 P12 Pro #1, #2 PWM", "챔버 P12 Pro #1, #2 (F1, F2)", "4번 PWM", 3, "25kHz, 두 팬이 같은 핀"),
    "D12": ("에어샤워 P12 Pro #3 PWM", "에어샤워 P12 Pro #3 (F3)", "4번 PWM", 3, "25kHz"),
    "D17": ("S7 PM-G7 TX (먼지)", "S7 먼지-청정, PM-G7", "TX", 5, "RX2, 3.3V 신호"),
    "D18": ("챔버 P12 Pro #1 TACH", "챔버 P12 Pro #1 (F1)", "3번 TACH", 3, "직렬 10kΩ을 지남"),
    "D19": ("챔버 P12 Pro #2 TACH", "챔버 P12 Pro #2 (F2)", "3번 TACH", 3, "직렬 10kΩ을 지남"),
    "D20": ("S9 SDP810 SDA (차압)", "S9 차압, SDP810", "SDA (4번)", 5, "I2C"),
    "D21": ("S9 SDP810 SCL (차압)", "S9 차압, SDP810", "SCL (1번)", 5, "I2C"),
    "D22": ("S14 바깥문, KY-021 S", "S14 문 닫힘-바깥문, KY-021", "S", 5, "LOW = 닫힘 (확인 필요)"),
    "D24": ("S15 안쪽 문, KY-021 S", "S15 문 닫힘-안쪽 문, KY-021", "S", 5, "LOW = 닫힘 (확인 필요)"),
    "D25": ("S8 PPD42NS P1 (먼지-외기)", "S8 먼지-외기, PPD42NS", "P1 (4번)", 5, ""),
    "D26": ("SG90 H1 외기 문", "SG90 H1 외기 문", "주황 선", 4, ""),
    "D27": ("SG90 H2 리턴 플랩 1 (앞 왼쪽)", "SG90 H2 리턴 플랩 1 (앞 왼쪽)", "주황 선", 4, ""),
    "D28": ("SF006C H5 안쪽 문", "SF006C H5 안쪽 문", "주황 선", 4, ""),
    "D29": ("SF006C H6 바깥문", "SF006C H6 바깥문", "주황 선", 4, ""),
    "D30": ("SG90 H7 가습실 문", "SG90 H7 가습실 문", "주황 선", 4, ""),
    "D31": ("LCD1602 #3 들어가기, SDA", "LCD1602 #3, 바깥문 옆 바깥면", "SDA", 5, "소프트웨어 I2C"),
    "D32": ("LCD1602 #3 들어가기, SCL", "LCD1602 #3, 바깥문 옆 바깥면", "SCL", 5, "소프트웨어 I2C"),
    "D33": ("비상 정지 시연 버튼", "비상 정지 시연 버튼, Sensor Module A2", "S", 6, "LOW = 누름"),
    "D34": ("S10 HC-SR04 TRIG", "S10 사람-에어샤워실, HC-SR04", "TRIG", 5, ""),
    "D35": ("S10 HC-SR04 ECHO", "S10 사람-에어샤워실, HC-SR04", "ECHO", 5, ""),
    "D37": ("황색등 터치 센서 S", "터치 센서, SMARTKIT", "S", 6, "황색등을 켜고 끔"),
    "D38": ("SG90 H3 리턴 플랩 2 (앞 오른쪽)", "SG90 H3 리턴 플랩 2 (앞 오른쪽)", "주황 선", 4, ""),
    "D39": ("SG90 H4 리턴 플랩 3 (뒤)", "SG90 H4 리턴 플랩 3 (뒤)", "주황 선", 4, ""),
    "D41": ("RGB LED #1 상태 표시, R", "RGB LED #1 상태 표시", "R", 6, "330Ω을 지남"),
    "D42": ("RGB LED #1 상태 표시, G", "RGB LED #1 상태 표시", "G", 6, "330Ω을 지남"),
    "D43": ("RGB LED #1 상태 표시, B", "RGB LED #1 상태 표시", "B", 6, "330Ω을 지남"),
    "D47": ("LCD1602 #2 나가기, SDA", "LCD1602 #2, 안쪽 모형 RC522 위", "SDA", 5, "소프트웨어 I2C"),
    "D48": ("LCD1602 #2 나가기, SCL", "LCD1602 #2, 안쪽 모형 RC522 위", "SCL", 5, "소프트웨어 I2C"),
    "D49": ("황색등 1 S (왼쪽)", "황색등 1, YFROBOT RGBLED Module", "S", 6, "데이터 선 한 가닥 (확인 필요)"),
    "A0": ("S11 NTC (제습 방열판)", "S11 NTC MF5A-3 10K, 제습 작은 방열판", "미니 브레드보드 5행", 1, ""),
    "A1": ("S12 NTC (재가열 방열판)", "S12 NTC MF5A-3 10K, 재가열 큰 방열판", "미니 브레드보드 14행", 2, ""),
    "A2": ("S5 MQ-135 AO (외기)", "S5 가스-외기, MQ-135", "AO (아날로그)", 5, ""),
    "A3": ("S13 누수 Water Sensor S", "S13 누수-가습실, Water Sensor", "S", 5, "젖을 때의 값은 재서 정함"),
    "A4": ("S6 MQ-135 AO (청정)", "S6 가스-청정, MQ-135", "AO (아날로그)", 5, ""),
}
# 쉴드에서 S 말고 V(5V)와 G(GND)도 쓰는 핀: (이어지는 부품, 부품 쪽, 비고, 어댑터 도면)
Leg = tuple[str, str, str, int]
VOLT: dict[str, Leg] = {
    "A0": ("S11 NTC의 10kΩ 저항", "미니 브레드보드 1행", "", 1),
    "A1": ("S12 NTC의 10kΩ 저항", "미니 브레드보드 10행", "", 2),
    "D18": ("TACH 풀업 10kΩ 저항 3개", "끝을 이은 줄", "+12V에 잇지 않음", 3),
    "D17": ("S7 먼지-청정, PM-G7", "VCC", "", 5),
    "D33": ("비상 정지 시연 버튼", "V", "", 6),
    "D22": ("S14 문 닫힘-바깥문, KY-021", "가운데 핀", "", 5),
    "D24": ("S15 문 닫힘-안쪽 문, KY-021", "가운데 핀", "", 5),
    "A3": ("S13 누수-가습실, Water Sensor", "+", "", 5),
    "D49": ("황색등 1, YFROBOT RGBLED Module", "V", "", 6),
    "D4": ("황색등 2, YFROBOT RGBLED Module", "V", "", 6),
    "D37": ("터치 센서, SMARTKIT", "V", "", 6),
}
GROUND: dict[str, Leg] = {
    "D3": ("AOD4184 #1", "초록 단자 GND", "", 1),
    "D5": ("AOD4184 #2", "초록 단자 GND", "", 2),
    "D6": ("AOD4184 #3", "초록 단자 GND", "", 3),
    "D7": ("AOD4184 #4", "초록 단자 GND", "", 1),
    "D13": ("공통 GND 핀 (팬 보드)", "1번 핀", "S와 V는 비움", 6),
    "D22": ("S14 문 닫힘-바깥문, KY-021", "−", "", 5),
    "D24": ("S15 문 닫힘-안쪽 문, KY-021", "−", "", 5),
    "D17": ("S7 먼지-청정, PM-G7", "GND", "", 5),
    "D33": ("비상 정지 시연 버튼", "G", "", 6),
    "D41": ("RGB LED #1", "공통 핀", "공통 음극일 때", 6),
    "A0": ("S11 NTC MF5A-3 10K", "미니 브레드보드 8행", "", 1),
    "A1": ("S12 NTC MF5A-3 10K", "미니 브레드보드 17행", "", 2),
    "A3": ("S13 누수-가습실, Water Sensor", "−", "", 5),
    "D49": ("황색등 1, YFROBOT RGBLED Module", "G", "", 6),
    "D4": ("황색등 2, YFROBOT RGBLED Module", "G", "", 6),
    "D37": ("터치 센서, SMARTKIT", "G", "", 6),
}
# 쉴드 그림: 4핀 묶음 18개를 3줄로. 제품 사진에서 A 묶음은 아날로그 쪽 줄에 있어요. 나머지는 번호 순서로 놓았어요
ALL = [f"D{i}" for i in range(54)] + [f"A{i}" for i in range(16)]
LINES = [[*ALL[48:54], "", "", *ALL[54:70]], ALL[24:48], ALL[0:24]]
NOTE = {"D0": "비움 (USB 통신이 씀)", "D1": "비움 (USB 통신이 씀)", "D13": "G만: 공통 GND 핀 1번"}

# 물리 핀: (이름, 그림에 쓰는 짧은 이름, 부품, 부품 쪽 핀, 비고)
RC = "RC522 #1과 #2"
PI: dict[int, tuple[str, str, str, str, str]] = {
    1: ("3.3V", "S1 VIN", "S1 AHT20+BMP280", "VIN", "90cm"),
    3: ("GPIO2 (SDA)", "S1 SDA", "S1 AHT20+BMP280", "SDA", "90cm"),
    5: ("GPIO3 (SCL)", "S1 SCL", "S1 AHT20+BMP280", "SCL", "90cm"),
    9: ("GND", "S1 GND", "S1 AHT20+BMP280", "GND", "90cm"),
    11: ("GPIO17", "부저 KY-012 S", "부저 KY-012", "S", "80cm"),
    14: ("GND", "부저 KY-012 −", "부저 KY-012", "−", "80cm, 가운데 핀은 비움"),
    17: ("3.3V", f"{RC} 3.3V", RC, "3.3V", "함께 씀"),
    19: ("GPIO10 (MOSI)", f"{RC} MOSI", RC, "MOSI", "함께 씀"),
    20: ("GND", f"{RC} GND", RC, "GND", "함께 씀"),
    21: ("GPIO9 (MISO)", f"{RC} MISO", RC, "MISO", "함께 씀"),
    22: ("GPIO25", f"{RC} RST", RC, "RST", "함께 씀"),
    23: ("GPIO11 (SCLK)", f"{RC} SCK", RC, "SCK", "함께 씀"),
    24: ("GPIO8 (CE0)", "RC522 #1 SDA (CS)", "RC522 #1, 들어가기 (조작부 오른쪽)", "SDA (CS)", "#1만, 60cm"),
    26: ("GPIO7 (CE1)", "RC522 #2 SDA (CS)", "RC522 #2, 나가기 (조작부 왼쪽)", "SDA (CS)", "#2만, 70cm"),
}
BCM = {1: "3.3V", 2: "5V", 3: "GPIO2 (SDA)", 4: "5V", 5: "GPIO3 (SCL)", 6: "GND", 7: "GPIO4", 8: "GPIO14 (TXD)", 9: "GND", 10: "GPIO15 (RXD)",
       11: "GPIO17", 12: "GPIO18", 13: "GPIO27", 14: "GND", 15: "GPIO22", 16: "GPIO23", 17: "3.3V", 18: "GPIO24", 19: "GPIO10 (MOSI)", 20: "GND",
       21: "GPIO9 (MISO)", 22: "GPIO25", 23: "GPIO11 (SCLK)", 24: "GPIO8 (CE0)", 25: "GND", 26: "GPIO7 (CE1)", 27: "GPIO0 (ID_SD)", 28: "GPIO1 (ID_SC)", 29: "GPIO5", 30: "GND",
       31: "GPIO6", 32: "GPIO12", 33: "GPIO13", 34: "GND", 35: "GPIO19", 36: "GPIO16", 37: "GPIO26", 38: "GPIO20", 39: "GND", 40: "GPIO21"}


# 핀이 하는 일 → 그 일을 하는 핀. 개수는 여기서 세요
PWM_ALL = [f"D{i}" for i in (*range(2, 14), 44, 45, 46)]
KIND: dict[str, list[str]] = {
    "PWM 출력": ["D3", "D5", "D6", "D11", "D12"],
    "외부 인터럽트": ["D2", "D18", "D19"],
    "I2C": ["D20", "D21"],
    "시리얼 받기": ["D17"],
    "아날로그 입력": [f"A{i}" for i in range(5)],
    "일반 디지털": [f"D{i}" for i in (4, 7, 22, *range(24, 36), *range(37, 40), 41, 42, 43, 47, 48, 49)],
}
Count = tuple[str, str, str, str, str]      # 무엇, 필요, 보드에 있는 것, 남는 것, 비고


def free_pins() -> list[str]:
    return [f"D{i}" for i in range(2, 54) if f"D{i}" not in MEGA] + [f"A{i}" for i in range(16) if f"A{i}" not in MEGA]


def count_mega() -> list[Count]:
    n = {k: str(len(v)) for k, v in KIND.items()}
    free = free_pins()
    pwm = [p for p in free if p in PWM_ALL[:12]]
    ana = [p for p in free if p[0] == "A"]
    etc = [p for p in free if p not in pwm and p not in ana]
    return [
        ("신호 핀 모두", str(len(MEGA)), "70", str(len(free)), "D0, D1은 USB 통신이 써서 뺌"),
        ("PWM 출력", n["PWM 출력"], str(len(PWM_ALL)), str(len(pwm)), f"남는 것 {runs(pwm)}. D44~D46은 서보 때문에 PWM으로 못 씀"),
        ("외부 인터럽트", n["외부 인터럽트"], "6", "0", "팬 회전수 3개. 나머지 3개는 D3 PWM과 D20, D21 I2C가 씀"),
        ("I2C", n["I2C"], "2", "0", "SDP810 혼자 씀"),
        ("시리얼 받기", n["시리얼 받기"], "4", "1", "PM-G7. 남는 것 Serial3 (D14, D15)"),
        ("아날로그 입력", n["아날로그 입력"], "16", str(len(ana)), f"남는 것 {runs(ana)}"),
        ("일반 디지털", n["일반 디지털"], "—", str(len(etc)), "SG90 5, SF006C 2, LCD 4, RGB LED 3, 황색등 2, HC-SR04 2, KY-021 2, 나머지 4"),
        ("쉴드 V (5V)", str(len(VOLT)), "핀마다 1", "넉넉함", "NTC 2, TACH 풀업 1, PM-G7, KY-021 2, 누수, 황색등 2, 버튼, 터치"),
        ("쉴드 G (GND)", str(len(GROUND)), "핀마다 1", "넉넉함", "V와 같은 부품 10, AOD4184 4, RGB LED 1, 공통 GND 1"),
    ]


def count_pi() -> list[Count]:
    gpio = [n for n, b in BCM.items() if b.startswith("GPIO") and "ID_" not in b]
    used = [n for n in PI if n in gpio]

    def of(name: str) -> tuple[str, str, str]:
        al = [n for n, b in BCM.items() if b == name]
        u = [n for n in al if n in PI]
        return str(len(u)), str(len(al)), str(len(al) - len(u))
    return [
        ("GPIO", str(len(used)), str(len(gpio)), str(len(gpio) - len(used)), "S1 2개, RC522 6개, 부저 1개. 27번과 28번은 뺌"),
        ("3.3V 핀", *of("3.3V"), "RC522 #2는 #1에서 이어서 2개로 됨"),
        ("5V 핀", *of("5V"), "꽂지 않음"),
        ("GND 핀", *of("GND"), "S1, RC522, 부저"),
        ("SPI 선택 (CE)", "2", "2", "0", "RC522 #1과 #2가 하나씩"),
        ("USB-A 단자", "1", "4", "3", "Mega 2560"),
        ("카메라 단자 (CSI)", "0", "1", "1", "안쪽 카메라 OV5647은 모형이라 비움"),
    ]


BOARDS = [      # 어디에, 몇 대, 하는 일, 헤더 핀, 전원
    ("제어부", "1대", "관제 화면, 기록, 경보, 카드 읽기, S1, 부저, 메가 연결", str(len(PI)), "W&T 5V 3A (멀티탭 6번)"),
    ("비전 (전시할 때)", "1대", "외부 HQ 카메라 IMX477. 제어부와는 와이파이", "0", "5V 3A 1개 더, 자리 미정"),
    ("안쪽 카메라용", "0대", "OV5647은 지금은 모형. 켤 때 1대 더", "0", "켤 때 5V 3A 1개 더"),
]


class Board(g.Wires):
    def rows(self, y: float, title: str, col: str, heads: g.Row, xs: tuple[float, ...], rows: list[g.Row], cols: list[str] | None = None) -> float:
        """핀 표 · 첫 칸이 핀 이름이에요 (굵게). 끝난 y를 돌려줘요."""
        self.rect(30, y, 940, 30, col, "none", rx=4)
        self.text(42, y + 15, title, 16, "#fff", "start", 700)
        y += 44
        for x, t in zip(xs, heads):
            self.text(x, y, t, 13, d.GRAY, "start", 700)
        y += 14
        for i, r in enumerate(rows):
            if i % 2 == 0:
                self.rect(30, y, 940, 26, "#f6f7f8", "none")
            for j, (x, t) in enumerate(zip(xs, r)):
                self.text(x, y + 13, t, 13.5, cols[i] if cols and j == 0 else d.INK, "start", 700 if j == 0 else 400)
                if x + d.tw(t, 13.5) > (xs[j + 1] - 4 if j + 1 < len(xs) else 968):
                    self.small.append("칸보다 긴 글: " + t)
            y += 26
        return y + 20


def key(p: str) -> tuple[int, int]:
    return (p[0] == "A", int(p[1:]))


def runs(pins: list[str]) -> str:
    """D7, D8, D9 → D7~D9."""
    out: list[list[str]] = []
    for p in sorted(pins, key=key):
        if out and out[-1][-1][0] == p[0] and int(out[-1][-1][1:]) + 1 == int(p[1:]):
            out[-1].append(p)
        else:
            out.append([p])
    return ", ".join(r[0] if len(r) == 1 else f"{r[0]}, {r[1]}" if len(r) == 2 else f"{r[0]}~{r[-1]}" for r in out)


def label(p: str, room: float, size: float) -> str:
    """쉴드 그림의 부품 이름. 자리가 모자라면 괄호와 쉼표 뒤를 빼요 (표에 모두 있어요)."""
    t = MEGA[p][0]
    for cut in (t, re.sub(r" \([^)]*\)$", "", t), t.split(", KY")[0], t.replace("RGB ", "")):
        if d.tw(cut, size) * 1.04 <= room:
            return cut
    return t


def mega(rev: dict) -> tuple[Board, float]:
    s = Board("메가쉴드_핀맵", 1000, "Mega Sensor Shield V2.0 핀맵 (Arduino Mega 2560 위)", d.caption(rev, "USB 단자를 위로 두고 쉴드를 위에서 본 모습"))
    x = 30.0
    for n in range(1, 7):       # 색 = 어댑터 도면 번호
        s.circle(x + 10, 104, 9.5, COL[n])
        s.text(x + 10, 104, str(n), 13, "#fff", "middle", 700)
        s.text(x + 25, 104, WHAT[n], 13.5)
        x += 44 + d.tw(WHAT[n], 13.5)
    s.text(x, 104, "번호와 색 = 어댑터 도면", 13, d.GRAY)
    x = 30.0
    for c, t, w in ((GND, "G", "G = GND (−)"), (V5, "V", "V = Mega의 5V (+)"), (COL[5], "5", "S = 신호, 안의 숫자는 도면 번호"), (FREE, "", "흰 칸 = 비움")):
        s.rect(x, 126, 20, 20, c, "#adb5bd", 1.2, 2)
        if t:
            s.text(x + 10, 136, t, 13, "#fff", "middle", 700)
        s.text(x + 27, 136, w, 13.5)
        x += 52 + d.tw(w, 13.5)

    # 쉴드 위쪽: 단자
    top = 200.0
    s.rect(20, top, 960, 834, "#e3f1f2", "#0b7285", 1.6, 8)
    s.rect(96, top - 28, 110, 58, "#343a40", "none", rx=3)
    s.text(151, top - 8, "DC 잭", 13, "#fff", "middle", 700)
    s.text(151, top + 11, "비움", 13, "#fff", "middle")
    s.rect(760, top - 38, 140, 68, "#dee2e6", "#495057", 1.3, 3)
    s.text(830, top - 22, "Mega USB-B", 13.5, d.INK, "middle", 700)
    s.text(830, top - 4, "파이 USB-A에서", 13, d.INK, "middle")
    s.text(830, top + 14, "전원, 통신", 13, d.INK, "middle")
    s.part(300, top + 12, 190, 42, g.BLUE, ("*파란 2구 단자: 비움",), 13.5)
    s.part(510, top + 12, 190, 42, g.AMBER, ("*점퍼: 꽂힌 채로 둠",), 13.5)
    s.text(500, top + 74, "Bluetooth, LCD, SD, COM, IIC 자리는 모두 비워요. 단자 자리는 제품 사진 기준이에요.", 13.5, d.INK, "middle")

    # 핀 묶음: 한 줄 = 핀 하나 (번호, G, V, S)
    y0, st, gap, cw = top + 118, 24.0, 20.0, 312.0
    for ci, line in enumerate(LINES):
        x0 = 32 + ci * cw
        for bi in range(6):
            pins = [p for p in line[bi * 4:bi * 4 + 4] if p]
            yb = y0 + bi * (4 * st + gap + 6)
            s.rect(x0 + 34, yb - 12, 72, len(pins) * st + 2, "#212529", "none", rx=3)
            for j, t in enumerate("GVS"):
                s.text(x0 + 47 + j * 23, yb - 20, t, 12.5, d.GRAY, "middle", 700)
            for i, p in enumerate(pins):
                Y = yb + i * st
                used = p in MEGA or p in GROUND
                for j, on in enumerate((p in GROUND, p in VOLT, p in MEGA)):
                    X = x0 + 47 + j * 23
                    s.rect(X - 9.5, Y - 9.5, 19, 19, (GND, V5, COL[MEGA[p][3]] if p in MEGA else FREE)[j] if on else FREE, "#adb5bd", 1.2, 2)
                    if on:
                        s.text(X, Y, ("G", "V", str(MEGA[p][3]) if p in MEGA else "")[j], 13, "#fff", "middle", 700)
                s.text(x0 + 29, Y, p, 13.5, d.INK if used else "#868e96", "end", 700 if used else 400)
                if p in MEGA:
                    s.text(x0 + 112, Y, label(p, cw - 116, 13), 13, d.INK, "start", 600)
                else:
                    s.text(x0 + 112, Y, NOTE.get(p, "비움"), 13 if p in GROUND else 12.5, d.INK if p in GROUND else "#868e96", "start", 600 if p in GROUND else 400)
    y = top + 834 + 26
    s.text(30, y, "묶음은 번호 순서로 그렸어요. 실제 자리와 G, V, S 줄의 순서는 쉴드에 적힌 글자로 찾아요 (확인 필요).", 14.5, d.RED, "start", 700)
    y += 24

    # 표
    y = s.rows(y, f"핀이 몇 개 필요한가: {len(MEGA)}개, 메가 1대로 충분", "#0b7285", ("무엇", "필요", "보드에", "남음", "비고"), (42, 190, 260, 335, 410), count_mega())
    head, xs = ("핀", "부품", "부품 쪽 핀, 선 색", "비고", "도면"), (42, 112, 420, 600, 800)

    def legs(y: float, title: str, col: str, leg: str, src: dict) -> float:
        pins = sorted(src, key=key)
        return s.rows(y, title, col, head, xs, [(f"{p} {leg}", src[p][0], src[p][1], src[p][2], f"{NUM[src[p][3]]} {WHAT[src[p][3]]}") for p in pins], [COL[src[p][3]] for p in pins])
    y = legs(y, f"+ 배선: 쉴드 V(5V)에서 나가는 선 {len(VOLT)}개", "#c0392b", "V", VOLT)
    y = legs(y, f"− 배선: 쉴드 G(GND)로 들어오는 선 {len(GROUND)}개", "#343a40", "G", GROUND)
    y = legs(y, f"신호 배선: 쉴드 S에 꽂는 선 {len(MEGA)}개", "#6741d9", "S", {p: v[1:3] + (v[4], v[3]) for p, v in MEGA.items()})
    s.head(30, y + 12, "알아 둘 것", 18)
    y = s.dots(34, y + 42, (
        "쉴드 핀은 튀어나온 핀이에요. 쉴드에 꽂는 선 끝은 모두 암 커넥터예요.",
        "G, V, S 글자는 켜기 전에 도통으로 봐요. V는 Mega의 5V 핀, G는 Mega의 GND 핀과 소리가 나야 해요.",
        "서보와 팬, 센서 레일에 꽂은 부품은 + 와 − 를 쉴드에서 뽑지 않아요. + 와 − 는 서보 보드, 팬 보드, 센서 레일로 가고 S만 꽂아요.",
        "서보나 센서의 3핀 플러그를 쉴드에 통째로 꽂으면 전원 두 개가 부딪쳐요. 신호 선만 뽑아 꽂아요.",
        "V, G, S를 다 꽂는 자리: D17 PM-G7, D22와 D24 KY-021, A3 Water Sensor, D49와 D4 황색등, D33 버튼, D37 터치 센서.",
        "V에 이은 10kΩ 저항은 모두 합쳐 약 2.5mA예요 (계산). 쉴드 V에 꽂은 부품을 다 더하면 약 0.25A예요 (추정). Mega의 5V는 약 0.4A까지예요.",
        "쉴드를 메가에 끼울 때는 핀을 모두 맞춘 다음 끝까지 눌러요. 끼운 뒤 쉴드 V와 G 사이가 약 5V인지 재요 (12월 24일 4.95V).",
        "쉴드 밑면의 단자 납땜이 메가의 USB 쇠껍데기에 닿지 않게 그 사이에 절연 테이프를 붙여요.",
        "D20, D21 묶음이 없으면 IIC 자리의 SDA(D20), SCL(D21)에 꽂아요. 글자를 보고 한 가닥씩 꽂아요.",
        "빈 핀: " + runs([p for p in free_pins() if p != "D13"]) + ". D13은 G만 써요.",
        "D0과 D1은 USB 통신이 써서 비워 둬요. D16은 PM-G7에 명령을 보낼 때 쓰려고 남겨 둬요.",
        "RGB LED가 공통 양극이면 공통 핀을 G 대신 같은 핀의 V에 이어요.",
        "팬을 하나 더 달면 회전수를 읽을 외부 인터럽트 핀이 없어요. 팬 PWM은 D11, D12를 나눠 쓰면 돼요."), 14.5)
    s.small += check_mega() + check_count(count_mega())
    kinds = [p for v in KIND.values() for p in v]
    if sorted(kinds) != sorted(MEGA):
        s.small.append("KIND에 빠지거나 겹친 핀이 있음")
    return s, y + 8


def pi(rev: dict) -> tuple[Board, float]:
    s = Board("라즈베리파이_핀맵", 1000, "Raspberry Pi 4 핀맵", d.caption(rev, "USB-A 단자를 아래로 두고 부품 면에서 본 자리"))
    T, P, Q = "#0b7285", "#6741d9", "#c2255c"

    def color(n: int) -> str:
        return T if PI[n][2].startswith("S1") else "#e67700" if PI[n][2].startswith("부저") else P if PI[n][2] == RC else Q if "#2" in PI[n][2] else "#1e5bb8"
    x = 30.0
    for c, t in ((T, "S1 AHT20+BMP280"), (P, "RC522 #1과 #2가 함께 쓰는 핀"), ("#1e5bb8", "RC522 #1만"), (Q, "RC522 #2만"), ("#e67700", "부저")):
        s.rect(x, 97, 14, 14, c, "none", rx=2)
        s.text(x + 20, 104, t, 13.5)
        x += 44 + d.tw(t, 13.5)

    # 보드 전체 (공식 그림의 자리)
    k = 1.12

    def px(v: float) -> float:
        return 52 + (v - 66) * k

    def py(v: float) -> float:
        return 176 + (v - 85) * k
    s.head(30, 146, "보드에서 헤더 자리", 16)
    s.rect(px(66), py(85), 215 * k, 323 * k, "#e9f6e5", "#2f7a23", 1.6, 9)
    for hx, hy in ((79, 98), (267, 98), (79, 318), (267, 318)):
        s.circle(px(hx), py(hy), 6, "#fff", "#2f7a23", 2)
    for a, b, w, h, f in ((59, 115, 35, 35, "#d02b2b"), (57, 169, 36, 22, "#dee2e6"), (57, 213, 36, 22, "#dee2e6"), (53, 275, 60, 27, "#adb5bd"), (158, 160, 56, 55, "#ced4da"), (128, 91, 90, 10, "#adb5bd"), (65, 250, 90, 10, "#adb5bd"),
                          (78, 356, 51, 68, "#1a1a1a"), (143, 356, 52, 68, "#1a1a1a"), (204, 340, 64, 84, "#dee2e6"), (230, 314, 22, 22, "#868e96")):
        s.rect(px(a), py(b), w * k, h * k, f, "#495057", 1, 2)
    s.text(px(98), py(132), "USB-C 전원", 13, V5, "start", 700)
    s.text(px(97), py(180), "HDMI", 12.5, d.GRAY)
    s.text(px(97), py(224), "HDMI", 12.5, d.GRAY)
    s.text(px(186), py(187), "BCM2711", 12, d.INK, "middle")
    s.text(px(117), py(289), "소리", 12.5, d.GRAY)
    s.text(px(225), py(325), "PoE", 12, d.GRAY, "end")
    for a in (103.5, 169):
        s.text(px(a), py(384), "USB-A", 13, "#fff", "middle", 700)
    s.text(px(236), py(384), "랜", 13, d.INK, "middle")
    s.rect(px(254), py(109), 24 * k, 196 * k, "#212529", "none", rx=2)
    for i in range(40):
        n = i + 1
        X, Y = px(261 if n % 2 else 271), py(115 + (i // 2) * 9.7)
        s.rect(X - 4, Y - 4, 8, 8, color(n) if n in PI else FREE, "none", rx=1)
    s.path([(px(261), py(109)), (px(261), py(74)), (px(240), py(74))], V3, 2)
    s.text(px(236), py(74), "1번 핀", 14, V3, "end", 700)
    yy = py(424) + 18
    s.para(40, yy + 4, ("위쪽 끝이 1번이에요. USB-A의 반대쪽,", "SD 카드가 들어가는 쪽 끝이에요.", "안쪽 줄이 홀수, 가장자리 줄이 짝수예요."), 14, d.INK, "start", 600)
    s.part(30, yy + 74, 262, 56, g.TEAL, ("*USB-C ← W&T 5V 3A 충전기", "파이와 메가의 전원"), 14)
    s.part(30, yy + 142, 262, 56, g.PURPLE, ("*USB-A → Mega 2560 USB-B", "메가 전원과 통신, 어느 구멍이든 됨"), 14)

    # 40핀 헤더 크게
    s.head(330, 146, "40핀 헤더", 16)
    s.text(414, 147, "원 안 = 물리 핀 번호, 옆 = BCM 이름", 13, d.GRAY)
    cx, y0, st = 648.0, 196.0, 34.0
    s.rect(cx - 38, y0 - 21, 76, 19 * st + 42, "#212529", "none", rx=6)
    s.rect(cx - 35, y0 - 18, 34, 36, "none", V3, 2.4)
    for n in range(1, 41):
        left = n % 2 == 1
        side = -1 if left else 1
        X, Y = cx + side * 18, y0 + (n - 1) // 2 * st
        used, name = n in PI, BCM[n]
        c = color(n) if used else FREE
        s.circle(X, Y, 13.5, c, "#ced4da", 1.4)
        s.text(X, Y, str(n), 13, "#fff" if used else "#495057", "middle", 700)
        a = "end" if left else "start"
        nc = V5 if name == "5V" else V3 if name == "3.3V" else d.INK if used else "#868e96"
        s.text(cx + side * 46, Y, name, 13, nc, a, 700 if used or name in ("5V", "3.3V") else 400)
        if used:
            w = d.tw(PI[n][1], 13) * 1.04 + 12
            x0 = cx + side * (46 + 100)
            s.rect(x0 if side > 0 else x0 - w, Y - 12, w, 24, "#fff", c, 1.5, 5)
            s.text(x0 + side * w / 2, Y, PI[n][1], 13, d.INK, "middle", 700)
        elif name == "5V":
            s.text(cx + side * 76, Y, "꽂지 않음", 13, V5, a, 600)
    y = max(y0 + 19 * st + 50, yy + 226)
    s.text(cx, y - 14, "나머지 핀은 비워 둬요.", 13, d.GRAY, "middle")

    xs = (42.0, 120.0, 270.0, 560.0, 690.0, 850.0)
    y = s.rows(y + 8, "파이가 몇 대 필요한가: 모형만 1대, 전시할 때 2대", "#2f7a23", ("어디에", "대수", "하는 일", "헤더 핀", "전원"), (42, 190, 250, 650, 720), BOARDS)
    y = s.rows(y, f"제어부 파이의 핀: 40핀 가운데 {len(PI)}개", "#0b7285", ("무엇", "필요", "보드에", "남음", "비고"), (42, 220, 300, 380, 460), count_pi())
    y = s.rows(y, "핀 표 (물리 핀 순서)", "#6741d9", ("물리 핀", "BCM 이름", "부품", "부품 쪽 핀", "비고", "도면"), xs,
               [(f"{n}번", BCM[n], PI[n][2], PI[n][3], PI[n][4], "⑥") for n in PI], [color(n) for n in PI])
    y = s.rows(y, "USB 단자", "#0f6e56", ("단자", "", "부품", "부품 쪽 단자", "비고", "도면"), xs, [
        ("USB-C", "", "W&T 5V 3A 충전기", "USB-C 플러그", "+와 −가 한 줄", "⑥"),
        ("USB-A", "", "Arduino Mega 2560", "USB-B", "전원과 통신", "⑥")])
    s.head(30, y + 12, "알아 둘 것", 18)
    y = s.dots(34, y + 42, (
        "2번과 4번은 5V예요. 1번 바로 옆이라 한 줄 밀려 꽂으면 S1에 5V가 들어가요. 켜기 전에 1번 자리를 다시 봐요.",
        "S1과 RC522에는 3.3V만 넣어요. 5V를 넣으면 파이 핀이 망가져요.",
        "RC522 #2의 3.3V, GND, SCK, MOSI, MISO, RST는 RC522 #1의 같은 핀에서 이어요 (30cm). 파이까지 따로 오는 선은 SDA 하나예요.",
        "RC522의 SDA는 I2C가 아니라 카드 리더를 고르는 선(CS)이에요. #1은 24번, #2는 26번이에요.",
        "RC522의 IRQ는 비워 둬요. 안쪽 문 옆의 RC522와 안쪽 카메라 OV5647은 모형이라 잇지 않아요.",
        "부저 KY-012는 S와 −만 꽂아요. 켜면 스스로 소리를 내는 액티브 부저예요. 3.3V라 소리가 작을 수 있어요 (확인 필요)."), 14.5)
    s.small += check_pi() + check_count(count_pi()) + check_count([(*b[:2], b[3], "", "") for b in BOARDS], 2)
    return s, y + 8


# ── 견주기 ──
def adapter_rows() -> dict[int, list[g.Row]]:
    """어댑터 도면 번호 → 그 도면의 표 줄."""
    return {i: s.allrows for i, (s, _) in enumerate(g.sheets(m.load_doc())[1:], 1)}


def words(t: str) -> set[str]:
    """부품을 가리는 말: S7, #2, H3, 부품 이름."""
    return set(re.findall(r"S\d+|#\d|H\d|AOD4184|P12 Pro|KY-012|KY-021|Water Sensor|RGBLED|SMARTKIT|MQ-135|SDP810|PM-G7|PPD42NS|HC-SR04|SG90|SF006C|LCD1602|RGB LED|NTC|TRIG|ECHO|TACH|PWM|SDA|SCL|SCK|MOSI|MISO|RST|VIN", t))


def check_count(rows: list[Count], n: int = 4) -> list[str]:
    """전체_핀맵.md의 개수 표와 같은가 (이름, 필요, 보드에, 남음)."""
    have = [[c.strip(" *") for c in ln.strip().strip("|").split("|")] for ln in g.PINMAP.read_text("utf-8").splitlines() if ln.startswith("|")]
    return [f"전체_핀맵.md의 개수가 다름: {' | '.join(r[:n])}" for r in rows if not any(h[:n] == list(r[:n]) for h in have)]


def check_mega() -> list[str]:
    text = g.PINMAP.read_text("utf-8").split("## 🖥")[0]
    want: dict[str, str] = {}
    for ln in text.splitlines():
        c = ln.split("|")
        if len(c) > 3 and re.match(r"\s*[DA]\d", c[1]) and "비움" not in c[2]:
            want.update({p: c[2] for p in re.findall(r"[DA]\d+", c[1])})
    out = [f"전체_핀맵.md의 {p}이 메가 핀맵에 없음" for p in want if p not in MEGA] + [f"{p}은 전체_핀맵.md에 없음" for p in MEGA if p not in want]
    if sorted((p for ln in LINES for p in ln if p), key=key) != sorted(ALL, key=key):
        out.append("쉴드 그림의 핀이 빠지거나 겹쳤음")
    pages = adapter_rows()
    for p, (short, part, side, n, _) in MEGA.items():
        hit = [r for r in pages[n] if any(p in g.shield(c) for c in r[:3])]
        if not hit:
            out.append(f"{p}이 도면 {NUM[n]}에 없음")
            continue
        for w in words(part) - {"NTC"}:
            if not any(w in " ".join(r) for r in hit):
                out.append(f"{p}: 도면 {NUM[n]}에는 {w}가 아님")
            if w[0] != "H" and p in want and w not in want[p] and w in ("AOD4184", "P12 Pro", "RGB LED", "SF006C", "LCD1602") + tuple(f"S{i}" for i in range(1, 16)):
                out.append(f"{p}: 전체_핀맵.md에는 {w}가 아님")
        for r in hit:       # 부품 쪽 핀, LED는 색 순서
            pins = g.shield(r[2])
            end = r[1].split(" (")[0].split(", ")[pins.index(p)] if len(pins) > 1 else r[1]
            if side not in (end, "초록 단자 " + end) and side not in end:
                out.append(f"{p}: 도면 {NUM[n]}에는 부품 쪽이 {end}")
        if not words(short) <= words(part + " " + side) or (part.startswith("RGB") and short[-1] != side):
            out.append(f"{p}: 그림과 표의 부품이 다름")
    for leg, src in (("V", VOLT), ("G", GROUND)):       # V와 G도 어댑터 도면과 견줌
        have = {(p, n) for n, rows in pages.items() for r in rows for c in r[:3] for p in g.shield(c, leg)}
        need = {(p, v[3]) for p, v in src.items()}
        out += [f"{p} {leg}: 핀맵과 도면 {NUM[n]}이 다름" for p, n in sorted(have ^ need)]
    return out


def check_pi() -> list[str]:
    text = g.PINMAP.read_text("utf-8").split("## 🖥")[1]
    out, seen = [], set()
    for ln in text.splitlines():
        c = [t.strip() for t in ln.split("|")]
        if len(c) > 5 and re.match(r"\d+", c[3]):
            n = int(re.match(r"\d+", c[3])[0])
            seen.add(n)
            dev, sig, bcm = re.match(r"S1|RC522 #\d|부저 KY-012", c[1])[0], c[2], re.match(r"GPIO\d+|—", c[4])[0]
            if n not in PI:
                out.append(f"전체_핀맵.md의 파이 {n}번이 핀맵에 없음")
            elif dev.split(" #")[0] not in PI[n][2] or (" #" in dev and "#" + dev[-1] not in PI[n][2]) or sig != PI[n][3] or (bcm != "—" and BCM[n].split()[0] != bcm):
                out.append(f"파이 {n}번이 전체_핀맵.md와 다름: {c[1]} {sig} {bcm}")
    out += [f"파이 {n}번은 전체_핀맵.md에 없음" for n in PI if n not in seen]
    out += [f"파이 {n}번의 이름이 둘로 다름" for n in PI if PI[n][0] != BCM[n]]
    rows = adapter_rows()[6]
    for n in PI:
        hit = [r for r in rows if any(re.search(rf"파이 {n}번", c) for c in r)]
        if not hit or not any(PI[n][3].split()[0] in " ".join(r) for r in hit):
            out.append(f"파이 {n}번이 도면 ⑥과 다름")
    return out


def sheets(doc: dict) -> list[tuple[Board, float]]:
    rev = {**doc["rev"], "date": g.DATE}
    return [mega(rev), pi(rev)]


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else d.OUT
    for sh, h in sheets(m.load_doc()):
        print(sh.save(h, out))


if __name__ == "__main__":
    main()
