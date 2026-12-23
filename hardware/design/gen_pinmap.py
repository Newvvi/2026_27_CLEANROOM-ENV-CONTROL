#!/usr/bin/env python3
"""보드 핀맵 2장 → docs/images/pinmap_mega.svg (Arduino Mega 2560), pinmap_pi.svg (Raspberry Pi 4)

핀은 보드에 있는 자리 그대로 그려요. 구멍 자리는 Arduino와 Raspberry Pi의 공식 핀 그림을 따랐어요.
핀 번호의 기준은 hardware/pinmap.md예요. 거기가 바뀌면 gen_wiring.py와 이 파일을 함께 고쳐요.
실행하면 여기 적은 핀을 pinmap.md, 어댑터 도면 ①~⑥과 하나씩 견줘요.
실행: python3 hardware/design/gen_pinmap.py [docs/images]   (PNG와 PDF는 make_all.py가 만들어요)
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
    "D5": ("AOD4184 #2 PWM (재가열)", "AOD4184 #2, 재가열 TEC1-12706", "초록 단자 PWM", 2, "약 490Hz, 최대 30%"),
    "D6": ("AOD4184 #3 PWM (가습실 팬)", "AOD4184 #3, 가습실 팬 12V", "초록 단자 PWM", 3, ""),
    "D11": ("챔버 P12 Pro #1, #2 PWM", "챔버 P12 Pro #1, #2 (F1, F2)", "4번 PWM", 3, "25kHz, 두 팬이 같은 핀"),
    "D12": ("에어샤워 P12 Pro #3 PWM", "에어샤워 P12 Pro #3 (F3)", "4번 PWM", 3, "25kHz"),
    "D17": ("S7 PM-G7 TX (먼지)", "S7 먼지-청정, PM-G7", "TX", 5, "RX2, 3.3V 신호"),
    "D18": ("챔버 P12 Pro #1 TACH", "챔버 P12 Pro #1 (F1)", "3번 TACH", 3, "직렬 10kΩ을 지남"),
    "D19": ("챔버 P12 Pro #2 TACH", "챔버 P12 Pro #2 (F2)", "3번 TACH", 3, "직렬 10kΩ을 지남"),
    "D20": ("S9 SDP810 SDA (차압)", "S9 차압, SDP810", "SDA (4번)", 5, "I2C"),
    "D21": ("S9 SDP810 SCL (차압)", "S9 차압, SDP810", "SCL (1번)", 5, "I2C"),
    "D22": ("S14 바깥문 접점, 은박지 조각 1", "S14 문 닫힘-바깥문", "문틀 은박지 조각 1", 5, "LOW = 닫힘"),
    "D23": ("S2 DHT11 신호 (청정 예비)", "S2 온습도-청정 예비, DHT11", "신호", 5, ""),
    "D24": ("S15 안쪽 문 접점, 은박지 조각 1", "S15 문 닫힘-안쪽 문", "문틀 은박지 조각 1", 5, "LOW = 닫힘"),
    "D25": ("S8 PPD42NS P1 (먼지-외기)", "S8 먼지-외기, PPD42NS", "P1 (4번)", 5, ""),
    "D26": ("SG90 H1 외기 문", "SG90 H1 외기 문", "주황 선", 4, ""),
    "D27": ("SG90 H2 리턴 플랩 1 (앞 왼쪽)", "SG90 H2 리턴 플랩 1 (앞 왼쪽)", "주황 선", 4, ""),
    "D28": ("SG90 H5 안쪽 문", "SG90 H5 안쪽 문", "주황 선", 4, ""),
    "D29": ("SG90 H6 바깥문", "SG90 H6 바깥문", "주황 선", 4, ""),
    "D30": ("SG90 H7 가습실 문", "SG90 H7 가습실 문", "주황 선", 4, ""),
    "D31": ("RGB LED #3 바깥문, R", "RGB LED #3 바깥문 안내등", "R", 6, "330Ω을 지남"),
    "D32": ("RGB LED #3 바깥문, G", "RGB LED #3 바깥문 안내등", "G", 6, "330Ω을 지남"),
    "D33": ("RGB LED #3 바깥문, B", "RGB LED #3 바깥문 안내등", "B", 6, "330Ω을 지남"),
    "D34": ("S10 HC-SR04 TRIG", "S10 사람-에어샤워실, HC-SR04", "TRIG", 5, ""),
    "D35": ("S10 HC-SR04 ECHO", "S10 사람-에어샤워실, HC-SR04", "ECHO", 5, ""),
    "D36": ("S3 DHT11 신호 (HEPA 앞)", "S3 온습도-HEPA 앞, DHT11", "신호", 5, ""),
    "D38": ("SG90 H3 리턴 플랩 2 (앞 오른쪽)", "SG90 H3 리턴 플랩 2 (앞 오른쪽)", "주황 선", 4, ""),
    "D39": ("SG90 H4 리턴 플랩 3 (뒤)", "SG90 H4 리턴 플랩 3 (뒤)", "주황 선", 4, ""),
    "D40": ("S4 DHT11 신호 (외기)", "S4 온습도-외기, DHT11", "신호", 5, ""),
    "D41": ("RGB LED #1 상태 표시, R", "RGB LED #1 상태 표시", "R", 6, "330Ω을 지남"),
    "D42": ("RGB LED #1 상태 표시, G", "RGB LED #1 상태 표시", "G", 6, "330Ω을 지남"),
    "D43": ("RGB LED #1 상태 표시, B", "RGB LED #1 상태 표시", "B", 6, "330Ω을 지남"),
    "D47": ("RGB LED #2 안쪽 문, R", "RGB LED #2 안쪽 문 안내등", "R", 6, "330Ω을 지남"),
    "D48": ("RGB LED #2 안쪽 문, G", "RGB LED #2 안쪽 문 안내등", "G", 6, "330Ω을 지남"),
    "D49": ("RGB LED #2 안쪽 문, B", "RGB LED #2 안쪽 문 안내등", "B", 6, "330Ω을 지남"),
    "A0": ("S11 NTC (제습 방열판)", "S11 NTC MF5A-3 10K, 제습 작은 방열판", "NTC와 10kΩ이 만나는 곳", 1, ""),
    "A1": ("S12 NTC (재가열 방열판)", "S12 NTC MF5A-3 10K, 재가열 큰 방열판", "NTC와 10kΩ이 만나는 곳", 2, ""),
    "A2": ("S5 MQ-135 AO (외기)", "S5 가스-외기, MQ-135", "AO (아날로그)", 5, ""),
    "A3": ("S13 누수, 구리선 1", "S13 누수-가습실", "구리선 1", 5, "젖으면 내려감"),
    "A4": ("S6 MQ-135 AO (청정)", "S6 가스-청정, MQ-135", "AO (아날로그)", 5, ""),
}
# 보드에서 위에서 아래로 (USB가 위). ""는 헤더 사이의 틈
LEFT = ["NC", "IOREF", "RESET", "3.3V", "5V", "GND", "GND", "VIN", "", *(f"A{i}" for i in range(8)), "", *(f"A{i}" for i in range(8, 16))]
RIGHT = ["SCL", "SDA", "AREF", "GND", *(f"D{i}" for i in range(13, 7, -1)), "", *(f"D{i}" for i in range(7, -1, -1)), "", *(f"D{i}" for i in range(14, 22))]
EVEN = ["5V", *(f"D{i}" for i in range(22, 53, 2)), "GND"]      # 보드 안쪽 줄, D21 쪽부터
ODD = ["5V", *(f"D{i}" for i in range(23, 54, 2)), "GND"]       # 보드 바깥쪽 줄
NOTE = {"SCL": "비움 (D21과 같은 핀)", "SDA": "비움 (D20과 같은 핀)", "D0": "비움 (USB 통신이 씀)", "D1": "비움 (USB 통신이 씀)"}

# 물리 핀: (이름, 그림에 쓰는 짧은 이름, 부품, 부품 쪽 핀, 비고)
RC = "RC522 #1과 #2"
PI: dict[int, tuple[str, str, str, str, str]] = {
    1: ("3.3V", "S1 VIN", "S1 AHT20+BMP280", "VIN", "85cm"),
    3: ("GPIO2 (SDA)", "S1 SDA", "S1 AHT20+BMP280", "SDA", "85cm"),
    5: ("GPIO3 (SCL)", "S1 SCL", "S1 AHT20+BMP280", "SCL", "85cm"),
    9: ("GND", "S1 GND", "S1 AHT20+BMP280", "GND", "85cm"),
    17: ("3.3V", f"{RC} 3.3V", RC, "3.3V", "함께 씀"),
    19: ("GPIO10 (MOSI)", f"{RC} MOSI", RC, "MOSI", "함께 씀"),
    20: ("GND", f"{RC} GND", RC, "GND", "함께 씀"),
    21: ("GPIO9 (MISO)", f"{RC} MISO", RC, "MISO", "함께 씀"),
    22: ("GPIO25", f"{RC} RST", RC, "RST", "함께 씀"),
    23: ("GPIO11 (SCLK)", f"{RC} SCK", RC, "SCK", "함께 씀"),
    24: ("GPIO8 (CE0)", "RC522 #1 SDA (CS)", "RC522 #1, 들어가기 (바깥문 옆)", "SDA (CS)", "#1만, 60cm"),
    26: ("GPIO7 (CE1)", "RC522 #2 SDA (CS)", "RC522 #2, 나가기 (안쪽 문 옆)", "SDA (CS)", "#2만, 75cm"),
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
    "일반 디지털": [f"D{i}" for i in (*range(22, 37), 38, 39, 40, 41, 42, 43, 47, 48, 49)],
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
        ("일반 디지털", n["일반 디지털"], "—", str(len(etc)), "SG90 7, LED 9, DHT11 3, HC-SR04 2, 문 접점 2, PPD42NS 1"),
        ("5V 구멍", "5곳", "3", "0", "TACH 풀업 3개는 팬 보드에서 한 줄로 묶어 3줄"),
        ("GND 구멍", "9곳", "5", "0", "AOD4184 3개와 LED 3개를 하나씩 묶어 5줄"),
    ]


def count_pi() -> list[Count]:
    gpio = [n for n, b in BCM.items() if b.startswith("GPIO") and "ID_" not in b]
    used = [n for n in PI if n in gpio]

    def of(name: str) -> tuple[str, str, str]:
        al = [n for n, b in BCM.items() if b == name]
        u = [n for n in al if n in PI]
        return str(len(u)), str(len(al)), str(len(al) - len(u))
    return [
        ("GPIO", str(len(used)), str(len(gpio)), str(len(gpio) - len(used)), "S1 2개, RC522 6개. 27번과 28번은 뺌"),
        ("3.3V 핀", *of("3.3V"), "RC522 #2는 #1에서 이어서 2개로 됨"),
        ("5V 핀", *of("5V"), "꽂지 않음"),
        ("GND 핀", *of("GND"), "S1과 RC522"),
        ("SPI 선택 (CE)", "2", "2", "0", "RC522 #1과 #2가 하나씩"),
        ("USB-A 단자", "1", "4", "3", "Mega 2560"),
        ("카메라 단자 (CSI)", "0", "1", "1", "안쪽 카메라 OV5647은 모형이라 비움"),
    ]


BOARDS = [      # 어디에, 몇 대, 하는 일, 헤더 핀, 전원
    ("제어부", "1대", "관제 화면, 기록, 경보, 카드 읽기, S1, 메가 연결", str(len(PI)), "W&T 5V 3A (멀티탭 B 6번)"),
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

    def tag(self, x: float, y: float, pin: str, side: int) -> None:
        """구멍 옆 이름표 · side 1 = 오른쪽으로, -1 = 왼쪽으로."""
        a = "start" if side > 0 else "end"
        if pin in MEGA:
            t, _, _, n, _ = MEGA[pin]
            self.path([(x, y), (x + side * 22, y)], COL[n], 2)
            self.circle(x + side * 32, y, 9.5, COL[n])
            self.text(x + side * 32, y, str(n), 13, "#fff", "middle", 700)
            self.text(x + side * 47, y, t, 13.5, d.INK, a, 600)
        elif pin in ("5V", "GND"):
            c = V5 if pin == "5V" else GND
            self.path([(x, y), (x + side * 22, y)], c, 2)
            self.text(x + side * 28, y, pin, 13.5, c, a, 700)
        else:
            self.text(x + side * 12, y, NOTE.get(pin, "비움"), 12.5, "#868e96", a)


def fill(pin: str) -> str:
    return COL[MEGA[pin][3]] if pin in MEGA else {"5V": V5, "GND": GND}.get(pin, FREE)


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


def mega(rev: dict) -> tuple[Board, float]:
    s = Board("pinmap_mega", 1000, "Arduino Mega 2560 핀맵", d.caption(rev, "USB 단자를 위로 두고 부품 면에서 본 자리"))
    x = 30.0
    for n in range(1, 7):       # 색 = 어댑터 도면 번호
        s.circle(x + 10, 104, 9.5, COL[n])
        s.text(x + 10, 104, str(n), 13, "#fff", "middle", 700)
        s.text(x + 25, 104, WHAT[n], 13.5)
        x += 44 + d.tw(WHAT[n], 13.5)
    s.text(x, 104, "번호와 색 = 어댑터 도면", 13, d.GRAY)

    # 보드: 공식 핀 그림의 자리에 배율만 곱함
    def px(v: float) -> float:
        return 296 + (v - 584) * 1.58

    def py(v: float) -> float:
        return 190 + (v - 148) * 1.803
    s.poly([(px(584), py(148)), (px(842), py(148)), (px(842), py(626)), (px(780), py(626)), (px(768), py(638)), (px(604), py(638)), (px(592), py(626)), (px(584), py(626))], "#e3f1f2", "#0b7285", 1.6)
    s.rect(px(595), py(128), px(648) - px(595), py(203) - py(128), "#343a40", "none", rx=3)
    s.text(px(621.5), py(158), "DC 잭", 13, "#fff", "middle", 700)
    s.text(px(621.5), py(168), "비움", 13, "#fff", "middle")
    s.rect(px(740), py(116), px(797) - px(740), py(193) - py(116), "#dee2e6", "#495057", 1.3, 3)
    s.text(px(768.5), py(150), "USB-B", 13.5, d.INK, "middle", 700)
    s.text(px(768.5), py(161), "파이 USB-A", 13, d.INK, "middle")
    s.text(px(768.5), py(171), "전원, 통신", 13, d.INK, "middle")
    s.circle(px(822), py(172), 13, "#fff", "#495057")
    s.text(px(822), py(187), "리셋", 12.5, d.GRAY, "middle")
    s.rect(px(687), py(356), px(757) - px(687), py(428) - py(356), "#343a40", "none", rx=3)
    s.text(px(722), py(388), "ATmega", 13.5, "#fff", "middle", 700)
    s.text(px(722), py(398), "2560", 13.5, "#fff", "middle", 700)
    s.text(px(713), py(315), "Arduino Mega 2560", 17, "#0b7285", "middle", 700)
    for hx, pins, y0, side in ((597, LEFT, 282.4, -1), (829.5, RIGHT, 238.4, 1)):
        n, ys = 0.0, []
        for p in pins:
            if p:
                ys.append((p, y0 + n * 12.27))
                n += 1
            else:
                n += 0.65 if side > 0 and len(ys) == 10 else 1.0       # D8과 D7 사이만 좁음
        group: list[tuple[str, float]] = []
        for i, (p, v) in enumerate(ys):     # 헤더 몸통
            group.append((p, v))
            if i + 1 == len(ys) or ys[i + 1][1] - v > 13:
                s.rect(px(hx) - 11, py(group[0][1]) - 11, 22, py(v) - py(group[0][1]) + 22, "#212529", "none", rx=2)
                group = []
        for p, v in ys:
            X, Y = px(hx), py(v)
            s.rect(X - 7, Y - 7, 14, 14, fill(p), "#adb5bd", 1.2, 2)
            s.text(X - side * 17, Y, p, 13, d.INK if p in MEGA or p in ("5V", "GND") else "#868e96", "end" if side > 0 else "start", 700 if p in MEGA or p in ("5V", "GND") else 400)
            s.tag(X + side * 11, Y, p, side)
    # 두 줄 헤더 (제자리)
    pit = 12.3 * 1.58
    x1 = px(829.5)
    s.rect(x1 - 17 * pit - 11, py(601.5) - 11, 17 * pit + 22, py(614) - py(601.5) + 22, "#212529", "none", rx=2)
    for r, (row, v) in enumerate(((EVEN, 601.5), (ODD, 614))):
        for i, p in enumerate(row):
            X, Y = x1 - i * pit, py(v)
            f = fill(p)
            s.rect(X - 9, Y - 9, 18, 18, f, "#adb5bd", 1, 2)
            if p[0] == "D":
                s.text(X, Y, p[1:], 12, "#fff" if p in MEGA else "#868e96", "middle", 700 if p in MEGA else 400)
    yb = py(607.7)
    s.path([(x1 + 11, yb), (x1 + 33, yb)], V5, 2)
    s.text(x1 + 39, yb, "5V 2개", 13.5, V5, "start", 700)
    s.path([(x1 - 17 * pit - 11, yb), (px(584) - 10, yb)], GND, 2)
    s.text(px(584) - 16, yb, "GND 2개", 13.5, GND, "end", 700)
    s.text(px(713), py(586), "22~53번 두 줄 (아래에 크게)", 13, d.GRAY, "middle")

    # 두 줄 헤더 크게
    y = py(638) + 34
    s.rule(y)
    s.head(30, y + 26, "22~53번 두 줄 헤더")
    s.text(30, y + 50, "보드를 돌려 USB를 왼쪽에 두고 본 모습이에요. 헤더는 오른쪽 끝에 있고, 맨 위가 5V예요.", 14, d.GRAY)
    tx, ty = 850.0, y + 8        # 작은 보드: 어느 헤더인지
    s.rect(tx, ty, 100, 50, "#e3f1f2", "#0b7285", 1.3, 3)
    s.rect(tx - 10, ty + 9, 24, 12, "#dee2e6", "#495057", 1)
    s.rect(tx - 6, ty + 36, 20, 10, "#343a40", "none")
    s.rect(tx + 86, ty + 4, 10, 40, COL[5], "none")
    s.text(tx - 14, ty + 15, "USB", 12, d.GRAY, "end")
    y += 86
    cx = 500.0
    s.rect(cx - 34, y - 15, 68, 17 * 26 + 30, "#212529", "none", rx=4)
    for i, (a, b) in enumerate(zip(EVEN, ODD)):
        Y = y + i * 26
        for p, X, side in ((a, cx - 16, -1), (b, cx + 16, 1)):
            s.rect(X - 14, Y - 11, 28, 22, fill(p), "#adb5bd", 1, 2)
            t = p[1:] if p[0] == "D" else p
            s.text(X, Y, t, 12 if p == "GND" else 13, "#868e96" if fill(p) == FREE else "#fff", "middle", 700)
            s.tag(cx + side * 34, Y, p, side)
    y += 17 * 26 + 44

    # 표
    y = s.rows(y, f"핀이 몇 개 필요한가: {len(MEGA)}개, 메가 1대로 충분", "#0b7285", ("무엇", "필요", "보드에", "남음", "비고"), (42, 190, 260, 335, 410), count_mega())
    pins = sorted(MEGA, key=key)
    y = s.rows(y, "핀 표 (번호 순서)", "#6741d9", ("핀", "부품", "부품 쪽 핀, 선 색", "비고", "도면"), (42, 100, 410, 590, 800),
               [(p, MEGA[p][1], MEGA[p][2], MEGA[p][4], f"{NUM[MEGA[p][3]]} {WHAT[MEGA[p][3]]}") for p in pins], [COL[MEGA[p][3]] for p in pins])
    y = s.rows(y, "+ 배선: Mega 5V에서 나가는 선", "#c0392b", ("핀", "부품", "부품 쪽 핀", "비고", "도면"), (42, 100, 410, 590, 800), [
        ("5V", "S11 NTC의 10kΩ 저항", "NTC에 안 닿은 쪽", "", "① 제습 키트"),
        ("5V", "S12 NTC의 10kΩ 저항", "NTC에 안 닿은 쪽", "", "② 재가열 키트"),
        ("5V", "TACH 풀업 10kΩ 저항 3개", "팬 3번 핀에 안 닿은 쪽", "+12V에 잇지 않음", "③ 팬 보드")])
    y = s.rows(y, "− 배선: Mega GND로 들어오는 선", "#343a40", ("핀", "부품", "부품 쪽 핀", "비고", "도면"), (42, 100, 410, 590, 800), [
        ("GND", "공통 GND PCT-214", "구멍 1개", "18AWG", "⑥ 파이와 메가"),
        ("GND", "AOD4184 #1", "초록 단자 GND", "", "① 제습 키트"),
        ("GND", "AOD4184 #2", "초록 단자 GND", "", "② 재가열 키트"),
        ("GND", "AOD4184 #3", "초록 단자 GND", "", "③ 팬 보드"),
        ("GND", "S11 NTC MF5A-3 10K", "10kΩ에 안 닿은 쪽", "", "① 제습 키트"),
        ("GND", "S12 NTC MF5A-3 10K", "10kΩ에 안 닿은 쪽", "", "② 재가열 키트"),
        ("GND", "RGB LED #1, #2, #3", "공통 핀", "공통 음극일 때", "⑥ 파이와 메가")])
    s.head(30, y + 12, "알아 둘 것", 18)
    y = s.dots(34, y + 42, (
        "빈 핀: " + runs(free_pins()) + ".",
        "D0과 D1은 USB 통신이 써서 비워 둬요. D16은 PM-G7에 명령을 보낼 때 쓰려고 남겨 둬요.",
        "5V 구멍 3개는 서로 이어져 있고, GND 구멍 5개도 서로 이어져 있어요. 어느 구멍에 꽂아도 같아요.",
        "GND 5줄: 공통 GND PCT-214, AOD4184 3개를 묶은 줄, S11 NTC, S12 NTC, RGB LED 3개를 묶은 줄.",
        "AOD4184 3개의 GND는 남는 PCT-214 1개로 묶으면 돼요.",
        "5V 3줄: S11의 10kΩ, S12의 10kΩ, 팬 보드의 TACH 풀업 줄.",
        "5V 핀은 약 0.4A까지예요. 저항 말고 센서, 서보, 팬의 전원은 여기서 뽑지 않아요.",
        "RGB LED가 공통 양극이면 공통 핀을 GND 대신 5V에 이어요. 그때는 5V가 4줄이라 S11과 S12의 10kΩ 끝을 한 줄로 묶어요.",
        "팬을 하나 더 달면 회전수를 읽을 외부 인터럽트 핀이 없어요. 팬 PWM은 D11, D12를 나눠 쓰면 돼요.",
        "전원은 파이의 USB로 들어와요. DC 잭, VIN, 3.3V, RESET, IOREF는 비워 둬요."), 14.5)
    s.small += check_mega() + check_count(count_mega())
    kinds = [p for v in KIND.values() for p in v]
    if sorted(kinds) != sorted(MEGA):
        s.small.append("KIND에 빠지거나 겹친 핀이 있음")
    return s, y + 8


def pi(rev: dict) -> tuple[Board, float]:
    s = Board("pinmap_pi", 1000, "Raspberry Pi 4 핀맵", d.caption(rev, "USB-A 단자를 아래로 두고 부품 면에서 본 자리"))
    T, P, Q = "#0b7285", "#6741d9", "#c2255c"

    def color(n: int) -> str:
        return T if PI[n][2].startswith("S1") else P if PI[n][2] == RC else Q if "#2" in PI[n][2] else "#1e5bb8"
    x = 30.0
    for c, t in ((T, "S1 AHT20+BMP280"), (P, "RC522 #1과 #2가 함께 쓰는 핀"), ("#1e5bb8", "RC522 #1만"), (Q, "RC522 #2만")):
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
        "RC522 #2의 3.3V, GND, SCK, MOSI, MISO, RST는 RC522 #1의 같은 핀에서 이어요 (40cm). 파이까지 따로 오는 선은 SDA 하나예요.",
        "RC522의 SDA는 I2C가 아니라 카드 리더를 고르는 선(CS)이에요. #1은 24번, #2는 26번이에요.",
        "RC522의 IRQ는 비워 둬요. 안쪽 카메라 OV5647은 모형이라 잇지 않아요."), 14.5)
    s.small += check_pi() + check_count(count_pi()) + check_count([(*b[:2], b[3], "", "") for b in BOARDS], 2)
    return s, y + 8


# ── 견주기 ──
def adapter_rows() -> dict[int, list[g.Row]]:
    """어댑터 도면 번호 → 그 도면의 표 줄."""
    return {i: s.allrows for i, (s, _) in enumerate(g.sheets(m.load_doc())[1:], 1)}


def words(t: str) -> set[str]:
    """부품을 가리는 말: S7, #2, H3, 부품 이름."""
    return set(re.findall(r"S\d+|#\d|H\d|AOD4184|P12 Pro|DHT11|MQ-135|SDP810|PM-G7|PPD42NS|HC-SR04|SG90|RGB LED|NTC|TRIG|ECHO|TACH|PWM|SDA|SCL|SCK|MOSI|MISO|RST|VIN", t))


def check_count(rows: list[Count], n: int = 4) -> list[str]:
    """pinmap.md의 개수 표와 같은가 (이름, 필요, 보드에, 남음)."""
    have = [[c.strip(" *") for c in ln.strip().strip("|").split("|")] for ln in g.PINMAP.read_text("utf-8").splitlines() if ln.startswith("|")]
    return [f"pinmap.md의 개수가 다름: {' | '.join(r[:n])}" for r in rows if not any(h[:n] == list(r[:n]) for h in have)]


def check_mega() -> list[str]:
    text = g.PINMAP.read_text("utf-8").split("## 🖥")[0]
    want: dict[str, str] = {}
    for ln in text.splitlines():
        c = ln.split("|")
        if len(c) > 3 and re.match(r"\s*[DA]\d", c[1]) and "비움" not in c[2]:
            want.update({p: c[2] for p in re.findall(r"[DA]\d+", c[1])})
    out = [f"pinmap.md의 {p}이 메가 핀맵에 없음" for p in want if p not in MEGA] + [f"{p}은 pinmap.md에 없음" for p in MEGA if p not in want]
    place = [p for p in (*LEFT, *RIGHT, *EVEN, *ODD) if re.fullmatch(r"[DA]\d+", p)]
    if sorted(place, key=key) != sorted([f"D{i}" for i in range(54)] + [f"A{i}" for i in range(16)], key=key):
        out.append("메가 헤더의 핀이 빠지거나 겹쳤음")
    pages = adapter_rows()
    for p, (short, part, side, n, _) in MEGA.items():
        hit = [r for r in pages[n] if any(c.lstrip("*").startswith("Mega ") and p in re.findall(r"\b[DA]\d+", c) for c in r[:3])]
        if not hit:
            out.append(f"{p}이 도면 {NUM[n]}에 없음")
            continue
        for w in words(part) - {"NTC"}:
            if not any(w in " ".join(r) for r in hit):
                out.append(f"{p}: 도면 {NUM[n]}에는 {w}가 아님")
            if w[0] != "H" and p in want and w not in want[p] and w in ("AOD4184", "P12 Pro", "RGB LED") + tuple(f"S{i}" for i in range(1, 16)):
                out.append(f"{p}: pinmap.md에는 {w}가 아님")
        for r in hit:       # 부품 쪽 핀, LED는 색 순서
            pins = re.findall(r"\b[DA]\d+", r[2])
            end = r[1].split(" (")[0].split(", ")[pins.index(p)] if len(pins) > 1 else r[1]
            if side not in (end, "초록 단자 " + end) and side not in end:
                out.append(f"{p}: 도면 {NUM[n]}에는 부품 쪽이 {end}")
        if not words(short) <= words(part + " " + side) or (part.startswith("RGB") and short[-1] != side):
            out.append(f"{p}: 그림과 표의 부품이 다름")
    return out


def check_pi() -> list[str]:
    text = g.PINMAP.read_text("utf-8").split("## 🖥")[1]
    out, seen = [], set()
    for ln in text.splitlines():
        c = [t.strip() for t in ln.split("|")]
        if len(c) > 5 and re.match(r"\d+", c[3]):
            n = int(re.match(r"\d+", c[3])[0])
            seen.add(n)
            dev, sig, bcm = re.match(r"S1|RC522 #\d", c[1])[0], c[2], re.match(r"GPIO\d+|—", c[4])[0]
            if n not in PI:
                out.append(f"pinmap.md의 파이 {n}번이 핀맵에 없음")
            elif dev.split(" #")[0] not in PI[n][2] or (" #" in dev and "#" + dev[-1] not in PI[n][2]) or sig != PI[n][3] or (bcm != "—" and BCM[n].split()[0] != bcm):
                out.append(f"파이 {n}번이 pinmap.md와 다름: {c[1]} {sig} {bcm}")
    out += [f"파이 {n}번은 pinmap.md에 없음" for n in PI if n not in seen]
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
