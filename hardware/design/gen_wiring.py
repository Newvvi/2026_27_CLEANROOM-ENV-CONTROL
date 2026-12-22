#!/usr/bin/env python3
"""전기 도면 5장 → docs/images/wiring_0_overview … wiring_4_signals_pi.svg

배선 내용은 hardware/power.md와 hardware/pinmap.md가 기준이에요. 거기가 바뀌면 이 파일을 고쳐요.
모든 부품을 + 쪽과 − 쪽으로 나눠 그려요. 선 색은 실제 선 색이에요.
실행: python3 hardware/design/gen_wiring.py [docs/images]   (PNG와 PDF는 make_all.py가 만들어요)
"""
from __future__ import annotations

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

    def cap(self, x: float, y0: float, y1: float, t: tuple[str, str]) -> None:
        """전해 콘덴서 (위 +, 아래 − 띠)."""
        c = (y0 + y1) / 2 - 14
        self.wire([(x, y0), (x, c - 5)], "p")
        self.wire([(x, c + 5), (x, y1)], "n")
        self.path([(x - 15, c - 5), (x + 15, c - 5)], d.INK, 3)
        self.path([(x - 15, c + 5), (x + 15, c + 5)], "#8d949b", 5)
        self.dot(x, y0, "p")
        self.dot(x, y1, "n")
        w = max(d.tw(s, 13) for s in t) + 6
        self.rect(x - w / 2, c + 16, w, 17 * len(t) + 3, "#fff", "none")
        for i, s in enumerate(t):
            self.text(x, c + 26 + i * 17, s, 13, d.INK, "middle", 600 if i == 0 else 400)


def overview(rev: dict) -> tuple[Wires, float]:
    s = Wires("wiring_0_overview", 1000, "⓪ 전기 전체: 멀티탭에서 부하까지", d.caption(rev, "어댑터마다 + 쪽과 − 쪽"))
    gx = 900
    for x, w, t in ((30, 80, "멀티탭"), (140, 160, "어댑터"), (345, 90, "퓨즈"), (470, 130, "나누는 곳"), (690, 170, "부하"), (gx, 80, "공통 GND")):
        s.text(x + w / 2, 122, t, 15, d.GRAY, "middle", 700)
    s.part(30, 145, 80, 392, GRAY, ("*멀티탭 A", "12V만", "", "A1", "A2", "A3", "", "접지형", "(확인", "필요)"))
    s.part(30, 555, 80, 330, GRAY, ("*멀티탭 B", "5V, 파이", "", "B1", "B2", "B3"))
    s.part(gx, 400, 80, 485, GREEN, ("*PCT-214", "4구", "", "팬 보드 −", "서보 보드 −", "센서 레일 −", "Mega GND"), 13)
    y = 145.0
    # 쿨링 키트 2벌
    for i, (n, what, pin) in enumerate((("1", "제습 쿨링 키트", "D3"), ("2", "재가열 쿨링 키트", "D5"))):
        yp, yn = y + 24, y + 86
        s.wire([(110, y + 55), (140, y + 55)], "a")
        s.part(140, y, 160, 110, BLUE, (f"*A{n}: 12V 10A #{n}", "DC선을 잘라 씀"))
        s.sign(312, yp - 14, "P", yn - 14, "N")
        s.wire([(300, yp), (690, yp)], "P")
        s.wire([(300, yn), (690, yn)], "N")
        s.part(345, yp - 17, 90, 34, AMBER, ("*7.5A",))
        s.part(470, y, 90, 110, WHITE, ("*레버", "커넥터", "PCT-", "212~214"), 13)
        s.part(585, yn - 21, 80, 42, PURPLE, (f"*AOD4184", f"#{n} ({pin})"), 13)
        s.part(690, y, 170, 110, RED, (f"*{what}", "TEC1-12706", "+ 팬 2개 (늘 켬)"))
        s.text(gx + 40, y + 45, "공통 GND에", 13, d.RED, "middle", 700)
        s.text(gx + 40, y + 63, "안 묶음", 13, d.RED, "middle", 700)
        y += 128
    # 팬 보드
    yp, yn = y + 24, y + 96
    s.wire([(110, y + 60), (140, y + 60)], "a")
    s.part(140, y, 160, 120, RED, ("*A3: 12V 5A", "DC 암-탈피선"))
    s.sign(312, yp - 14, "p", yn - 14)
    s.wire([(300, yp), (690, yp)], "p")
    s.part(345, yp - 17, 90, 34, AMBER, ("*2A",))
    s.wire([(300, yn), (gx, yn)], "n")
    s.part(470, y, 90, 120, WHITE, ("*팬 보드", "만능기판", "470µF"), 13)
    s.wire([(560, y + 74), (690, y + 74)], "n")
    s.part(690, y, 170, 50, RED, ("*P12 Pro ×3",))
    s.part(690, y + 58, 170, 32, RED, ("*가습실 팬 12V",))
    s.part(585, y + 55, 80, 36, PURPLE, ("*AOD4184", "#3 (D6)"), 12.5)
    s.dot(gx, yn, "n")
    y += 154
    # 5V
    for n, ad, bd, ld in (("B1", ("SRM05020 #1", "5V 2A"), ("*서보 보드", "만능기판", "2,060µF"), ("*서보 SG90 ×7", "한 번에 1개만 움직임")),
                          ("B2", ("SRM05020 #2", "5V 2A"), ("*센서 레일", "MB-102", "100µF"), ("*5V 센서 9개", "S2 ~ S10")),
                          ("B3", ("W&T 5V 3A", "USB-C"), ("*Raspberry", "*Pi 4"), ("*Arduino Mega 2560", "파이 USB로 전원과 통신"))):
        yp, yn = y + 24, y + 66
        s.wire([(110, y + 45), (140, y + 45)], "a")
        s.part(140, y, 160, 90, TEAL, (f"*{n}: {ad[0]}", ad[1]))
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
                            "Mega 핀에는 5V까지만, 파이 핀에는 3.3V까지만 넣어요. 12V가 닿으면 망가져요.",
                            "켤 때는 파이, 5V, 12V 5A, 12V 10A 순서예요. TEC1-12706은 마지막에 Mega가 켜요."), 15.5)
    s.legend(y + 16, "aPNpn")
    return s, y + 44


def peltier(rev: dict) -> tuple[Wires, float]:
    s = Wires("wiring_1_peltier", 1000, "① 쿨링 키트 배선: JK-A-CH1과 TEC1-12706 한 벌", d.caption(rev, "제습과 재가열 두 벌이 같아요"))
    s.rect(168, 104, 570, 486, "none", "#b8b6ae", 1.3, 10, "8 5")
    s.text(182, 120, "제어부 안", 14, d.GRAY, "start", 700)
    s.rect(750, 104, 240, 574, "none", "#b8b6ae", 1.3, 10, "8 5")
    s.text(762, 120, "키트 쪽 (오른쪽 벽 밖)", 14, d.GRAY, "start", 700)
    s.part(30, 150, 120, 380, BLUE, ("*12V 10A", "*어댑터", "", "제습은 #1", "재가열은 #2"))
    yp, yn = 200.0, 465.0
    s.sign(158, yp - 14, "P", yn - 14, "N")
    # + 쪽
    s.wire([(150, yp), (430, yp)], "P")
    s.rect(182, yp - 16, 62, 32, "#f4f3ee", "#55544f", 1.3, 5)
    for x in (198, 228):
        s.circle(x, yp, 5, "#fff", "#55544f")
    s.text(213, yp - 30, "PCT-212", 13.5, d.INK, "middle", 700)
    s.part(272, yp - 23, 118, 46, AMBER, ("*7.5A 퓨즈", "ATO, 방수 홀더"), 13)
    s.text(331, yp + 38, "+ 선에만 달아요", 13, AMBER[1], "middle")
    hp = s.lever(430, yp, 4, "PCT-214 (+)")
    s.wire([(488, hp[1]), (724, hp[1]), (724, 170), (780, 170)], "P")
    s.wire([(488, hp[2]), (704, hp[2]), (704, 334), (800, 334)], "P")
    s.wire([(488, hp[3]), (684, hp[3]), (684, 350), (668, 350)], "P")
    # − 쪽
    s.wire([(150, yn), (430, yn)], "N")
    s.text(290, yn - 14, "퓨즈 없음", 13, d.GRAY, "middle")
    hn = s.lever(430, yn, 3, "PCT-213 (−)")
    s.wire([(488, hn[1]), (700, hn[1]), (700, 450), (668, 450)], "N")
    s.wire([(488, hn[2]), (780, hn[2])], "N")
    # AOD4184
    s.rect(520, 336, 148, 136, PURPLE[0], PURPLE[1], 1.3, 6)
    s.text(530, 356, "AOD4184", 14, d.INK, "start", 700)
    s.text(530, 378, "− 쪽만", 13, PURPLE[1])
    s.text(530, 396, "켜고 끔", 13, PURPLE[1])
    for y, t in ((350, "① 전원 +"), (404, "② 부하 −"), (450, "③ 전원 −")):
        s.text(662, y, t, 13, PURPLE[1], "end", 700)
    s.wire([(668, 404), (800, 404)], "N")
    # Mega 신호
    for x, t in ((548, "PWM"), (612, "GND")):
        s.wire([(x, 472), (x, 612)], "s" if t == "PWM" else "n")
        s.text(x + 6, 486, t, 13, PURPLE[1], "start", 700, halo=True)
    s.part(500, 612, 176, 50, PURPLE, ("*Arduino Mega 2560", "제습 D3, 재가열 D5"), 13.5)
    # 키트 쪽
    kp = s.lever(780, 170, 3, "", False)
    s.text(790, 288, "PCT-213 (팬 +)", 13.5, d.INK, "start", 700)
    kn = s.lever(780, hn[2], 3, "PCT-213 (팬 −)", True)
    s.part(868, 142, 80, 50, RED, ("*큰 팬", "0.2A"), 13.5)
    s.part(868, 212, 80, 50, RED, ("*작은 팬", "약 0.1A"), 13.5)
    s.wire([(838, kp[1]), (852, kp[1]), (852, 167), (868, 167)], "p")
    s.wire([(838, kp[2]), (852, kp[2]), (852, 237), (868, 237)], "p")
    s.wire([(948, 167), (978, 167), (978, kn[2]), (838, kn[2])], "n")
    s.wire([(948, 237), (964, 237), (964, kn[1]), (838, kn[1])], "n")
    s.part(800, 306, 148, 126, BLUE, ("*TEC1-12706", "최대 약 6A"))
    s.text(794, 322, "빨간 선", 13, STY["P"][0], "end", 600, halo=True)
    s.text(794, 392, "검은 선", 13, STY["N"][0], "end", 600, halo=True)
    s.head(30, 716, "알아 둘 것", 18)
    y = s.dots(34, 748, ("어댑터를 켜면 두 팬은 바로 돌아요. 팬은 AOD4184를 거치지 않아요.",
                         "TEC1-12706의 빨간 선에는 꺼져 있을 때도 12V가 있어요. 켠 채 만지지 않아요.",
                         "끌 때는 TEC1-12706을 먼저 끄고, 팬을 30초 넘게 더 돌린 뒤 어댑터를 꺼요.",
                         "너무 뜨겁거나 얼면 Mega가 TEC1-12706을 꺼요. 방열판의 온도 센서 S11, S12를 봐요.",
                         "재가열은 최대 30%로만 켜요. 더 세면 벽 밖 방열판에 물이 맺혀요 (계산).",
                         "TEC1-12706과 두 팬을 합쳐 약 6.3A라 7.5A 퓨즈 안이에요 (계산)."), 15.5)
    s.legend(y + 16, "PNpns")
    return s, y + 44


def fanboard(rev: dict) -> tuple[Wires, float]:
    s = Wires("wiring_2_fanboard", 1000, "② 팬 보드: P12 Pro 3개와 가습실 팬", d.caption(rev, "12V 5A 어댑터는 멀티탭 A3에"))
    s.head(30, 122, "전원")
    yp, yn = 175.0, 355.0
    s.part(30, 150, 110, 230, RED, ("*12V 5A", "DC 암-탈피선", "", "+ − 는", "멀티미터로", "확인"), 13.5)
    s.sign(152, yp - 14, "p", yn - 14)
    s.wire([(140, yp), (960, yp)], "p")
    s.wire([(140, yn), (960, yn)], "n")
    s.part(170, yp - 20, 90, 40, AMBER, ("*2A 퓨즈",))
    s.text(300, yp - 15, "+12V 줄", 14, STY["p"][0], "start", 700)
    s.text(300, yn + 17, "− 줄", 14, STY["n"][0], "start", 700)
    s.cap(320, yp, yn, ("470µF 35V", "띠는 − 줄로"))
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
    s.part(870, 400, 110, 44, GREEN, ("*공통 GND", "PCT-214"), 13.5)
    # 회전수 회로
    y0 = 470.0
    s.rule(y0 - 14)
    s.head(30, y0 + 14, "회전수(TACH) 회로 (헤더 3개가 모두 같아요)")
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
    s.text(208, py[3] - 12, "4 속도(PWM)", 13.5, STY["s"][0], "middle", 700)
    s.part(800, y0 + 44, 170, 220, PURPLE, ())
    for y, t in ((py[0] + 12, "5V 핀"), (py[2], "D18, D19, D2"), (py[3], "D11, D12")):
        s.text(812, y, t, 14, d.INK, "start", 700)
    s.text(812, y0 + 124, "Arduino Mega 2560", 14, PURPLE[1], "start", 700)
    s.para(30, y0 + 290, ("풀업 10kΩ이 있어야 회전수 신호가 0V와 5V 사이를 오가요. +12V에 이으면 Mega 핀이 망가져요.",
                          "직렬 10kΩ은 12V가 잘못 닿아도 Mega 핀에 약 0.65mA만 흐르게 막아요 (계산)."), 15)
    # 가습실 팬
    y0 = 830.0
    s.rule(y0 - 14)
    s.head(30, y0 + 14, "가습실 팬 (12V 80×80×20, 0.2A)")
    a = y0 + 108
    s.wire([(110, a - 40), (190, a - 40)], "p")
    s.text(102, a - 40, "+12V 줄", 14, STY["p"][0], "end", 700)
    h = s.lever(190, a - 40, 3, "", False)
    s.text(256, a - 58, "PCT-213", 13.5, d.INK, "start", 700)
    s.wire([(248, h[1]), (770, h[1])], "p")
    s.wire([(248, h[2]), (290, h[2]), (290, a + 88), (340, a + 88)], "p")
    b = a + 118
    s.rect(340, a + 60, 190, 150, PURPLE[0], PURPLE[1], 1.3, 6)
    s.text(435, a + 156, "AOD4184 #3", 14, d.INK, "middle", 700)
    s.text(350, a + 88, "① 전원 +", 13, PURPLE[1], "start", 700)
    s.text(520, b, "② 부하 −", 13, PURPLE[1], "end", 700)
    s.text(350, a + 188, "③ 전원 −", 13, PURPLE[1], "start", 700)
    s.text(520, a + 188, "PWM, GND", 13, PURPLE[1], "end", 700)
    s.wire([(530, b), (770, b)], "n")
    s.wire([(340, a + 188), (110, a + 188)], "n")
    s.text(102, a + 188, "− 줄", 14, STY["n"][0], "end", 700)
    s.wire([(530, a + 188), (770, a + 188)], "s")
    s.part(770, a - 24, 200, 166, RED, ("*가습실 팬",))
    s.text(780, a, "빨간 선 (+)", 13.5, STY["p"][0], "start", 700)
    s.text(780, b, "검은 선 (−)", 13.5, STY["n"][0], "start", 700)
    s.part(770, a + 164, 200, 48, PURPLE, ("*Mega D6, Mega GND",))
    s.wire([(640, a), (640, a + 36)], "p")
    s.wire([(640, a + 82), (640, b)], "n")
    s.dot(640, a, "p")
    s.dot(640, b, "n")
    s.rect(630, a + 36, 20, 46, "#343a40", "none")
    s.rect(630, a + 41, 20, 7, "#dee2e6", "none")
    s.text(620, a + 44, "은색 띠", 13, d.INK, "end")
    s.text(660, a + 60, "1N4007", 14, d.INK, "start", 700)
    y = a + 246
    y = s.dots(34, y, ("1N4007의 은색 띠는 팬의 빨간 선(+) 쪽이에요. 반대로 달면 합선돼요.",
                       "팬 4개를 합쳐 약 1.4A예요 (계산). 처음 돌 때 2A 퓨즈가 끊기면 3A까지만 써요."), 15)
    s.legend(y + 14, "pns")
    return s, y + 42


def five(rev: dict, sensors: dict[str, dict]) -> tuple[Wires, float]:
    s = Wires("wiring_3_5v", 1000, "③ 5V: 서보 보드, 센서 레일, Mega에 바로 잇는 센서", d.caption(rev, "센서 자리는 센서 그림에 있어요"))
    s.head(30, 122, "서보 보드 (SG90 ×7)")
    yp, yn = 170.0, 330.0
    s.part(30, 146, 108, 208, TEAL, ("*SRM05020 #1", "멀티탭 B1", "", "USB-A", "탈피 케이블"), 13.5)
    s.sign(150, yp - 14, "p", yn - 14)
    s.wire([(138, yp), (975, yp)], "p")
    s.wire([(138, yn), (975, yn)], "n")
    for i, t in enumerate((("560µF", "16V"), ("560µF", "16V"), ("470µF", "25V"), ("470µF", "25V"))):
        s.cap(188 + i * 58, yp, yn, t)
    for i, (h, pin, lab) in enumerate((("H1", "D26", ("외기 문",)), ("H2", "D27", ("리턴", "플랩 1")), ("H3", "D38", ("리턴", "플랩 2")), ("H4", "D39", ("리턴", "플랩 3")), ("H5", "D28", ("안쪽 문",)),
                                       ("H6", "D29", ("바깥문",)), ("H7", "D30", ("가습실", "문")))):
        x = 412 + i * 82
        s.wire([(x + 36, yp), (x + 36, 198)], "p")
        s.wire([(x + 36, 302), (x + 36, yn)], "n")
        s.dot(x + 36, yp, "p")
        s.dot(x + 36, yn, "n")
        s.part(x, 198, 73, 104, GRAY, (f"*{h}", *lab, f"*{pin}"), 13.5)
    s.para(30, 384, ("콘덴서 4개는 케이블이 들어오는 자리에 나란히 달아요 (합 2,060µF). 회색 − 띠는 모두 − 줄 쪽이에요.",
                     "서보 선: 갈색 − 줄, 빨강 +5V 줄, 주황 신호 (Mega D번호). 서보는 한 번에 1개만 움직여요."), 14.5)
    # 센서 레일
    y0 = 446.0
    s.rule(y0 - 12)
    s.head(30, y0 + 16, "센서 레일 (5V 센서 9개)")
    yp, yn = y0 + 64, y0 + 214
    s.part(30, yp - 24, 108, 198, TEAL, ("*SRM05020 #2", "멀티탭 B2", "", "USB-A", "탈피 케이블"), 13.5)
    s.sign(150, yp - 14, "p", yn - 14)
    s.wire([(138, yp), (985, yp)], "p")
    s.wire([(138, yn), (985, yn)], "n")
    s.cap(184, yp, yn, ("100µF", "50V"))
    s.cap(238, yp, yn, ("0.1µF", "(104)"))
    parts = {"S2": ("DHT11", "D23"), "S3": ("DHT11", "D36"), "S4": ("DHT11", "D40"), "S5": ("MQ-135", "A2"), "S6": ("MQ-135", "A4"), "S7": ("PM-G7", "D17"), "S8": ("PPD42NS", "D25"), "S9": ("SDP810", "D20, D21"), "S10": ("HC-SR04", "D34, D35")}
    for i, (sid, (part, pin)) in enumerate(parts.items()):
        x = 272 + i * 79
        s.wire([(x + 36, yp), (x + 36, yp + 26)], "p")
        s.wire([(x + 36, yn - 26), (x + 36, yn)], "n")
        s.dot(x + 36, yp, "p")
        s.dot(x + 36, yn, "n")
        s.part(x, yp + 26, 73, 98, WHITE, (f"*{sid}", part, f"*{pin}"), 13.5)
        s.rect(x, yp + 26, 73, 7, sensors[sid]["color"], "none")
    s.para(30, yn + 44, ("서보 보드 − 줄과 센서 레일 − 줄은 공통 GND(PCT-214)에 이어요. S7은 TX 선만 이어요 (RX에 5V를 넣지 않아요).",
                         "S1(AHT20+BMP280)은 3.3V 센서라 여기에 꽂지 않아요. 라즈베리파이 4에 이어요 (그림 ④)."), 14.5)
    # Mega에 바로 잇는 것
    y0 = yn + 100
    s.rule(y0 - 12)
    s.head(30, y0 + 16, "Mega에 바로 잇는 센서")
    s.text(30, y0 + 48, "온도 센서 NTC MF5A-3 10K (S11, S12)", 15.5, d.INK, "start", 700)
    y = y0 + 104
    s.part(30, y - 20, 90, 40, PURPLE, ("*Mega 5V",))
    s.wire([(120, y), (160, y)], "p")
    s.part(160, y - 18, 80, 36, AMBER, ("*10kΩ",))
    s.wire([(240, y), (340, y)], "s")
    s.circle(290, y, 5, STY["s"][0])
    s.part(340, y - 18, 80, 36, BLUE, ("*NTC",))
    s.wire([(420, y), (460, y)], "n")
    s.text(466, y, "Mega GND", 14, STY["n"][0], "start", 700)
    s.wire([(290, y), (290, y + 40)], "s")
    s.text(290, y + 54, "S11은 A0, S12는 A1", 14, STY["s"][0], "middle", 700)
    s.text(570, y0 + 48, "문 접점과 누수 감지선 (S13 ~ S15)", 15.5, d.INK, "start", 700)
    s.part(570, y - 34, 104, 68, PURPLE, ("*S13은 A3", "*S14는 D22", "*S15는 D24"), 13.5)
    s.wire([(674, y), (724, y)], "s")
    s.rect(724, y - 13, 44, 26, "#ced4da", "#6b6a65")
    s.rect(782, y - 13, 44, 26, "#ced4da", "#6b6a65")
    s.wire([(826, y), (866, y)], "n")
    s.text(872, y - 9, "센서 레일", 14, STY["n"][0], "start", 700)
    s.text(872, y + 9, "− 줄", 14, STY["n"][0], "start", 700)
    s.text(775, y + 28, "떨어진 두 조각", 13.5, d.GRAY, "middle")
    s.para(570, y + 54, ("문: 문틀의 은박지 두 조각. 문이 닫히면 이어져요.", "누수: 물받이 바닥의 구리선 2가닥. 물이 닿으면", "이어져요. 저항은 달지 않아요 (Mega 안쪽 풀업)."), 14)
    s.text(30, y + 88, "Mega 5V 핀은 NTC와 회전수 풀업에만 써요.", 14.5)
    end = y + 124
    s.legend(end, "pns")
    return s, end + 28


def signals(rev: dict) -> tuple[Wires, float]:
    s = Wires("wiring_4_signals_pi", 1000, "④ 신호: Mega 2560의 모든 핀과 Raspberry Pi 4", d.caption(rev, "핀 번호의 기준은 pinmap.md"))
    left = (("S2 온습도-청정 (DHT11)", "D23"), ("S3 온습도-HEPA 앞 (DHT11)", "D36"), ("S4 온습도-외기 (DHT11)", "D40"), ("S5 가스-외기 (MQ-135)", "A2"), ("S6 가스-청정 (MQ-135)", "A4"),
            ("S7 먼지-청정 (PM-G7)", "D17"), ("S8 먼지-외기 (PPD42NS)", "D25"), ("S9 차압 (SDP810) SDA, SCL", "D20, D21"), ("S10 사람 (HC-SR04) TRIG, ECHO", "D34, D35"), ("S11 방열판-제습 (NTC)", "A0"),
            ("S12 방열판-재가열 (NTC)", "A1"), ("S13 누수-가습실 (구리선)", "A3"), ("S14 문 닫힘-바깥문 (은박지)", "D22"), ("S15 문 닫힘-안쪽 문 (은박지)", "D24"), ("P12 Pro 회전수 F1, F2, F3", "D18, D19, D2"))
    right = (("D3", "AOD4184 #1: 제습 TEC1-12706"), ("D5", "AOD4184 #2: 재가열 TEC1-12706 (최대 30%)"), ("D6", "AOD4184 #3: 가습실 팬"), ("D11", "챔버 P12 Pro ×2 속도"), ("D12", "에어샤워 P12 Pro 속도"),
             ("D26", "서보: 외기 문"), ("D27", "서보: 리턴 플랩 1"), ("D38", "서보: 리턴 플랩 2"), ("D39", "서보: 리턴 플랩 3"), ("D28", "서보: 안쪽 문"), ("D29", "서보: 바깥문"), ("D30", "서보: 가습실 문"),
             ("D41, 42, 43", "RGB LED #1: 상태"), ("D47, 48, 49", "RGB LED #2: 안쪽 문 안내"), ("D31, 32, 33", "RGB LED #3: 바깥문 안내"))
    top, step = 138.0, 29.0
    s.text(30, top - 20, "들어오는 신호", 16, d.TEAL, "start", 700)
    s.text(970, top - 20, "나가는 신호", 16, d.ORANGE, "end", 700)
    h = 15 * step + 10
    s.rect(392, top - 6, 216, h, PURPLE[0], PURPLE[1], 1.5, 8)
    for i, ((a, p), (q, b)) in enumerate(zip(left, right)):
        y = top + 14 + i * step
        s.text(30, y, a, 14.5)
        s.arrow([(290, y), (388, y)], STY["s"][0], 1.6)
        s.text(400, y, p, 13.5, d.TEAL, "start", 700)
        s.arrow([(612, y), (642, y)], STY["s"][0], 1.6)
        s.text(600, y, q, 13.5, d.ORANGE, "end", 700)
        s.text(650, y, b, 14.5)
    end = top + h
    s.text(500, end + 14, "Arduino Mega 2560 (빈 핀은 D37)", 15, PURPLE[1], "middle", 700)
    s.arrow([(500, end + 30), (500, end + 78)], d.INK, 3, both=True)
    s.text(514, end + 54, "USB 한 줄: 전원과 시리얼 통신", 14.5, d.INK, "start", 700)
    # 파이
    y0 = end + 84
    s.rect(330, y0, 340, 250, "#fff4e6", "#c25e00", 1.5, 8)
    s.text(500, y0 + 22, "Raspberry Pi 4 (물리 핀 번호)", 15, "#c25e00", "middle", 700)
    s.part(30, y0 + 40, 190, 138, ("#e3f4f7", d.TEAL), ("*S1 메인 센서", "AHT20+BMP280", "온도, 습도, 기압", "5V 금지"))
    for i, (t, p, k) in enumerate((("VIN", "1 (3.3V)", "v"), ("GND", "9", "n"), ("SDA", "3 (GPIO2)", "s"), ("SCL", "5 (GPIO3)", "s"))):
        y = y0 + 58 + i * 34
        s.wire([(220, y), (330, y)], k)
        s.text(275, y - 11, t, 13, STY[k][0], "middle", 700)
        s.text(340, y, p, 13.5)
    s.part(790, y0 + 40, 180, 200, ("#f0ecfd", PURPLE[1]), ("*RFID RC522 #1", "들어가기 (바깥문 옆)", "", "5V 금지", "IRQ는 안 이음"), 13.5)
    for i, (t, p, k) in enumerate((("3.3V", "17", "v"), ("GND", "20", "n"), ("SDA (CS)", "24 (GPIO8)", "s"), ("SCK", "23 (GPIO11)", "s"), ("MOSI", "19 (GPIO10)", "s"), ("MISO", "21 (GPIO9)", "s"), ("RST", "22 (GPIO25)", "s"))):
        y = y0 + 54 + i * 28
        s.wire([(670, y), (790, y)], k)
        s.text(730, y - 10, t, 13, STY[k][0], "middle", 700)
        s.text(660, y, p, 13.5, d.INK, "end")
    s.para(30, y0 + 200, ("카메라 OV5647은 CSI 단자에", "리본으로 꽂아요."), 14)
    s.para(30, y0 + 278, ("RC522 #2 (나가기, 정면 안쪽 문 옆): SDA만 26번(GPIO7)에, 나머지 6선은 #1에서 이어 와요. 없으면 #1 하나로 안과 밖을 기억해요.",), 14.5)
    # RGB LED
    y1 = y0 + 306
    s.rule(y1)
    s.head(30, y1 + 26, "RGB LED 한 개 (3개가 모두 같아요)", 17)
    y = y1 + 96
    s.part(30, y - 46, 120, 92, PURPLE, ("*Mega 핀 3개", "R, G, B"))
    for i, c in enumerate(("#d02b2b", "#2b8a3e", "#1864ab")):
        yy = y - 30 + i * 30
        s.path([(150, yy), (400, yy)], c, 2)
        s.rect(220, yy - 11, 90, 22, AMBER[0], AMBER[1], 1.2, 4)
        s.text(265, yy, "330Ω", 13.5, d.INK, "middle", 700)
    s.circle(440, y, 40, "#fff", d.INK, 2)
    s.text(440, y, "LED", 14.5, d.INK, "middle", 700)
    s.wire([(480, y), (560, y)], "n")
    s.para(568, y - 12, ("공통 핀: 공통 음극이면 Mega GND,", "공통 양극이면 Mega 5V"), 14.5)
    end = y + 74
    s.text(30, end, "문 안내 LED #2, #3: 흰색 카드를 대세요 · 초록 들어가세요 · 빨강 기다리세요 · 빨강 깜빡임 사람이 확인", 14.5)
    s.legend(end + 32, "snv")
    return s, end + 58


def sheets(doc: dict) -> list[tuple[Wires, float]]:
    rev = doc["rev"]
    sensors = {m.part_id(o): o for o in doc["objects"] if o.get("badge") and m.part_id(o).startswith("S")}
    return [overview(rev), peltier(rev), fanboard(rev), five(rev, sensors), signals(rev)]


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else d.OUT
    for sh, h in sheets(m.load_doc()):
        print(sh.save(h, out))


if __name__ == "__main__":
    main()
