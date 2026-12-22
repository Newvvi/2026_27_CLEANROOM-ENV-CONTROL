# -*- coding: utf-8 -*-
"""전기 전체 도면 v4.1 (12/22 · 설계 v4.1에 맞춤)

v4에서 바뀐 것: 멀티탭 8구 1개 → 6구 2개 (⓪) · 공통 GND PCT-214 · 센서 레일 13곳 → 9곳 (DHT11 3 · MQ-135 2 · BH1750 뺌) (③)
  · 메인 센서 AHT20+BMP280을 정한 부품으로 (⓪ · ③ · ④) · 센서 이름을 3D · 정면도와 같게 "종류-자리(역할)"

v3.8에서 바뀐 것: 그림 ④의 RFID RC522 #2 (나가기 · CE1) · RGB LED #2 · #3 = 문 안내등 (결정 46 💡)
그림 ⓪ ~ ③의 배선과 핀은 v3.8과 같음 (⓪ 금지 5번 글에 RC522 ×2만 적음)

모든 부품을 + 쪽과 − 쪽으로 나눠 그린 배선 도면 5장.
  0 전체 · 1 펠티어 키트 · 2 팬 보드 · 가습실 팬 · 3 5V 보드 · 센서 · 4 Mega 신호 · 파이

사용: python3 hardware/design/gen_wiring_full_v4.1.py docs/images
      → wiring_v4.1_full_0 ~ 4 .svg (+ cairosvg가 있으면 .png · 전체를 한 PDF로)
글꼴: Noto Sans CJK KR · 없으면 WenQuanYi Zen Hei (클라우드에서 만든 PNG)
"""
import sys, os, json

OUT = sys.argv[1] if len(sys.argv) > 1 else '.'
W = 1440
FONT = "font-family=\"'Noto Sans CJK KR','Noto Sans KR','Apple SD Gothic Neo','Malgun Gothic','WenQuanYi Zen Hei',sans-serif\""

# 선 종류: 실제 선 색을 따름
STY = {
    'p16': ('#1E5BB8', 3.2, None),   # + · 16AWG 실리콘 파랑
    'n16': ('#1A1A1A', 3.2, None),   # − · 16AWG 실리콘 검정
    'p':   ('#D02B2B', 2.0, None),   # + · 그 밖의 선 (USB 탈피선 빨강 · 점퍼선 · 장치 선)
    'n':   ('#4A4A4A', 2.0, None),   # − · 그 밖의 선
    'sig': ('#7A4FD1', 1.6, '6 4'),  # 신호
    'v33': ('#E08A00', 2.0, None),   # 3.3V
    'opt': ('#9A9A9A', 1.6, '3 4'),  # 미정 · 선택
}
FILL = {
    'red': ('#FDECEA', '#B33A2E'), 'blue': ('#E6EFFB', '#1E5BB8'), 'gray': ('#F2F1EC', '#6B6A65'),
    'purple': ('#F0ECFD', '#5B47B8'), 'amber': ('#FCF1DC', '#A0660A'), 'teal': ('#E3F4EF', '#0F6E56'),
    'green': ('#E9F6E5', '#2F7A23'), 'white': ('#FFFFFF', '#6B6A65'), 'opt': ('#F7F7F7', '#9A9A9A'),
    'main': ('#0B5563', '#FFFFFF'),   # 메인 센서 (3D와 같은 색)
}


def esc(t):
    return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


class Sheet:
    def __init__(self, name, h, title, sub=''):
        self.name, self.h, self.title, self.sub, self.o = name, h, title, sub, []

    def t(self, x, y, s, size=13, anchor='start', fill='#2C2C2A', weight=400):
        self.o.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" dy=".35em" font-size="{size}" '
                      f'font-weight="{weight}" fill="{fill}">{esc(s)}</text>')

    def box(self, x, y, w, h, col, lines, align='middle', rx=6, dash=None, size=13):
        f, s = FILL[col]
        da = f' stroke-dasharray="{dash}"' if dash else ''
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{f}" stroke="{s}" stroke-width="1"{da}/>')
        n = len(lines); lh = size + 5
        y0 = y + h / 2 - (n - 1) * lh / 2
        for i, ln in enumerate(lines):
            bold = ln.startswith('*')
            ln = ln.lstrip('*')
            tx = x + w / 2 if align == 'middle' else x + 8
            self.o.append(f'<text x="{tx}" y="{y0 + i * lh}" text-anchor="{"middle" if align == "middle" else "start"}" dy=".35em" '
                          f'font-size="{size + (1 if bold else 0)}" font-weight="{600 if bold else 400}" fill="{s if not bold or col == "main" else "#1F1F1D"}">{esc(ln)}</text>')

    def frame(self, x, y, w, h, label, lx=12):
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="none" stroke="#B8B6AE" stroke-width="1.2" stroke-dasharray="8 5"/>')
        self.t(x + lx, y + 14, label, 12, 'start', '#6B6A65', 600)

    def w(self, pts, kind):
        c, sw, da = STY[kind]
        d = 'M' + ' L'.join(f'{x} {y}' for x, y in pts)
        das = f' stroke-dasharray="{da}"' if da else ''
        self.o.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{sw}" stroke-linejoin="round"{das}/>')

    def dot(self, x, y, kind='n'):
        self.o.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{STY[kind][0]}"/>')

    def lever(self, x, y, n, name, gap=40, w=58, below=False):
        """일체형 레버 커넥터 · 구멍 n개 (세로) · 구멍 y 좌표 목록을 돌려줌"""
        h = gap * n + 10
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="#F4F3EE" stroke="#55544F" stroke-width="1.2"/>')
        ys = []
        for i in range(n):
            cy = y + 25 + i * gap
            ys.append(cy)
            self.o.append(f'<circle cx="{x + 12}" cy="{cy}" r="5" fill="#FFFFFF" stroke="#55544F"/>')
            self.o.append(f'<rect x="{x + 24}" y="{cy - 7}" width="{w - 30}" height="14" rx="3" fill="#F28C28" stroke="#A0560A" stroke-width=".8"/>')
        self.t(x + w / 2, (y + h + 14) if below else (y - 10), name, 12, 'middle', '#1F1F1D', 600)
        return ys

    def fuse(self, x, y, label, w=118, sub='방수 홀더 · 16AWG'):
        self.box(x, y - 22, w, 44, 'amber', ['*' + label, sub], size=11)

    def nojoin(self, x, y, s):
        self.o.append(f'<circle cx="{x}" cy="{y}" r="11" fill="#FFFFFF" stroke="#C62828" stroke-width="2"/>')
        self.o.append(f'<path d="M{x - 6} {y - 6} L{x + 6} {y + 6} M{x + 6} {y - 6} L{x - 6} {y + 6}" stroke="#C62828" stroke-width="2"/>')
        self.t(x + 16, y, s, 12, 'start', '#C62828', 600)

    def legend(self, x, y, kinds):
        names = {'p16': '+ · 16AWG 실리콘 파랑', 'n16': '− · 16AWG 실리콘 검정', 'p': '+ · 그 밖의 선 (빨강)',
                 'n': '− · 그 밖의 선 (검정 · 갈색)', 'sig': '신호 · 점퍼선', 'v33': '3.3V (파이)', 'opt': '미정 · 선택'}
        for i, k in enumerate(kinds):
            xx = x + i * 205
            self.w([(xx, y), (xx + 34, y)], k)
            self.t(xx + 42, y, names[k], 12)

    def save(self):
        H = self.h
        s = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {FONT}>\n'
             f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>\n')
        s += f'<text x="30" y="34" font-size="22" font-weight="700" fill="#1F1F1D">{esc(self.title)}</text>\n'
        if self.sub:
            s += f'<text x="30" y="60" font-size="13" fill="#5F5E5A">{esc(self.sub)}</text>\n'
        s += '\n'.join(self.o) + '\n</svg>\n'
        p = os.path.join(OUT, self.name + '.svg')
        open(p, 'w', encoding='utf-8').write(s)
        return p


REV = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'design_v4.1.json'), encoding='utf-8'))['rev']
SUB = f"{REV['ver']} · {REV['date']} 고침 · " + '쿨링 키트 JK-A-CH1 ×2 + 펠티어 소자 TEC1-12706 ×2 · 숫자 중 (추정) · 💡는 아직 팀이 정하지 않은 것'
sheets = []

# ───────────────────────── 0 전체 ─────────────────────────
s = Sheet('wiring_v4.1_full_0_overview', 1130, '⓪ 전기 전체 v4.1 · 멀티탭 → 어댑터 → 퓨즈 → 보드 → 부하 (+ 쪽 · − 쪽)', SUB)
s.box(30, 90, 110, 355, 'gray', ['*멀티탭 A', '6구 · 12V만', '', 'A1 · A2 · A3', 'A4 ~ A6 비움', '', '접지 단자가', '있어야 함', '(확인 필요)'])
s.box(30, 455, 110, 485, 'gray', ['*멀티탭 B', '6구 · 5V · 파이', '', 'B1 · B2 · B3', 'B4 ~ B6 비움', '', '멀티탭은 각각', '벽 콘센트에', '(서로 잇지 않음)', '', '220V는', '완제품 어댑터', '플러그만 꽂음'])
GX = 1300  # 공통 GND 줄
s.box(GX - 10, 90, 120, 700, 'green', ['*공통 GND', 'PCT-214 (4구)', '구멍 4개 모두 씀', '', 'Mega GND', '팬 보드 −', '서보 보드 −', '센서 레일 −'])
rows = [
    # (y, 어댑터, 선, 퓨즈, 보드, 부하, kind+, kind-, gnd)
    (100, ['*구 A1 · 12V 10A #1', '3구 접지형 · DC선 자름'], ['16AWG 파랑 · 검정'], 'ATO 7.5A', ['*레버 (제어부)', '+ 쪽 PCT-212 → 214 · − 쪽 213', '키트 쪽 213 ×2 (팬 + · −)'],
     ['*제습 펠티어 쿨링 키트', 'AOD4184 모듈 #1 (D3)', 'TEC1-12706 · 팬 2개'], 'p16', 'n16', False),
    (220, ['*구 A2 · 12V 10A #2', '3구 접지형 · DC선 자름'], ['16AWG 파랑 · 검정'], 'ATO 7.5A', ['*레버 (제어부)', '+ 쪽 PCT-212 → 214 · − 쪽 213', '키트 쪽 213 ×2 (팬 + · −)'],
     ['*재가열 펠티어 쿨링 키트', 'AOD4184 모듈 #2 (D5)', 'TEC1-12706 · 팬 2개'], 'p16', 'n16', False),
    (340, ['*구 A3 · 12V 5A', '전원선 일체형'], ['DC 암-탈피선'], 'ATO 2A', ['*팬 보드', '만능기판 #2 · 470µF 35V'],
     ['*P12 Pro ×3 (챔버 2 · 에어샤워 1)', '가습실 팬 12V 80×80×20', '(AOD4184 모듈 #3 · D6)'], 'p', 'n', True),
    (460, ['*구 B1 · SRM05020 #1', '5V 2A · 포트 1개만'], ['USB-A 탈피 (2A 이상)'], None, ['*서보 보드', '만능기판 #1 · 2,060µF'],
     ['*SG90 ×7', 'D26 · D27 · D38 · D39', 'D28 · D29 · D30'], 'p', 'n', True),
    (580, ['*구 B2 · SRM05020 #2', '5V 2A · 포트 1개만'], ['USB-A 탈피 (2A 이상)'], None, ['*센서 레일', 'MB-102 · 100µF + 104'],
     ['*센서 9곳', '온습도 DHT11 ×3 · 가스 MQ-135 ×2 · 먼지 PM-G7', 'PPD42NS · 차압 SDP810 · 사람 HC-SR04'], 'p', 'n', True),
    (700, ['*구 B3 · W&T 5V 3A', 'USB-C'], ['어댑터 선 그대로'], None, ['*라즈베리파이 4', 'USB A → B'],
     ['*Arduino Mega 2560', '5V · 시리얼을 파이 USB로', 'Mega GND → 공통 GND'], 'p', 'n', True),
]
for (y, ad, ln, fu, bd, ld, kp, kn, gnd) in rows:
    yp, yn = y + 28, y + 72
    s.w([(140, yp), (170, yp)], kp); s.w([(140, yn), (170, yn)], kn)
    s.box(170, y + 6, 190, 88, 'blue' if kp == 'p16' else ('red' if 'V 5A' in ad[0] else 'teal' if '5V' in ad[0] else 'gray'), ad)
    s.t(480, yn + 14, ln[0], 11, 'middle', '#5F5E5A')
    s.t(373, yp - 9, '+', 13, 'start', STY[kp][0], 700); s.t(373, yn - 9, '−', 13, 'start', STY[kn][0], 700)
    if fu:
        s.w([(360, yp), (420, yp)], kp); s.fuse(420, yp, fu, 110, '방수 홀더'); s.w([(530, yp), (600, yp)], kp)
    else:
        s.w([(360, yp), (600, yp)], kp); s.t(475, yp - 12, '퓨즈 없음' + (' (충전기 2A 제한)' if 'SRM' in ad[0] else ''), 11, 'middle', '#5F5E5A')
    s.w([(360, yn), (600, yn)], kn)
    s.box(600, y + 6, 250, 88, 'white', bd)
    s.w([(850, yp), (900, yp)], kp); s.w([(850, yn), (900, yn)], kn)
    s.box(900, y + 6, 300, 88, 'white', ld)
    if gnd:
        s.w([(1200, yn), (GX - 10, yn)], 'n'); s.dot(GX - 10, yn)
    else:
        s.nojoin(1225, yn, '안 묶음')
s.box(170, 820, 190, 50, 'gray', ['*A4 ~ A6 · B4 ~ B6', '예비 (비워 둠)'])
s.w([(660, 794), (660, 812)], 'v33'); s.w([(700, 794), (700, 812)], 'n'); s.w([(740, 794), (740, 812)], 'sig'); s.w([(780, 794), (780, 812)], 'sig')
s.box(600, 812, 600, 56, 'main', ['*★ 메인 센서 · 온습도·기압-청정 (메인) AHT20+BMP280', '온도 · 습도 · 기압 · 라즈베리파이 4의 3.3V · GND · SDA · SCL (그림 ④)'], size=12)
s.box(600, 884, 600, 44, 'opt', ['💡 5V 3A 어댑터 (팀에 3개 · DC 단자) → 구 B1 서보 보드에 SRM05020 #1 대신 쓰는 안 · 회의에서 정함'], dash='4 4', size=12)
# 묶지 말 것
s.box(30, 960, 1380, 120, 'red', [
    '*묶지 말 것 · 넣지 말 것',
    '① 서로 다른 어댑터의 + 끼리 절대 잇지 않음   ② 12V 10A #1 · #2의 −는 공통 GND에도, 서로에도 묶지 않음   ③ 12V 10A 구간에 점퍼선 · 브레드보드 금지',
    '④ Mega 5V 핀에서 서보 · 팬 · 센서 전원을 빼지 않음 (NTC 분압 · TACH 풀업만 예외)   ⑤ 파이 GPIO에 5V를 넣지 않음 (RC522 ×2 · AHT20+BMP280은 3.3V)',
    '⑥ PM-G7 RX에 5V를 넣지 않음 (연결 안 함)   ⑦ TACH 풀업을 +12V에 걸지 않음   ⑧ 퓨즈 값 바꾸지 않음 (7.5A · 7.5A · 2A, 팬 기동 때 끊기면 3A만)'], align='start', size=12)
s.legend(40, 1100, ['p16', 'n16', 'p', 'n', 'sig', 'v33'])
sheets.append(s)

# ───────────────────────── 1 펠티어 키트 ─────────────────────────
s = Sheet('wiring_v4.1_full_1_peltier', 980, '① v4.1 펠티어 쿨링 키트 1벌 · JK-A-CH1 + TEC1-12706 (키트 2벌 같은 배선)', SUB)
s.frame(196, 84, 640, 600, '제어부 (3D 23) 안')
s.frame(872, 84, 540, 600, '키트 쪽 레버 · A 오른벽 밖 (벽 안쪽 팬: #1 작은 팬 · #2 큰 팬)', lx=130)
s.box(30, 130, 130, 480, 'blue', ['*12V 10A', '#1 = 구 A1', '#2 = 구 A2', '', '3구 접지형', '', 'DC선을 몸체 쪽', '20cm 남기고 자름', '', '자르기 전', '플러그 극성 측정', '(가운데 +)'])
YP = 175; YN = 545
s.t(166, YP - 12, '+', 15, 'start', STY['p16'][0], 700); s.t(166, YN - 12, '−', 15, 'start', STY['n16'][0], 700)
# + 쪽
s.w([(160, YP), (232, YP)], 'p16')
# PCT-212 (2구) · 어댑터 + ↔ 퓨즈 홀더 선을 잇는 자리 (가로로 그림)
s.o.append(f'<rect x="232" y="{YP - 16}" width="62" height="32" rx="5" fill="#F4F3EE" stroke="#55544F" stroke-width="1.2"/>')
for cx in (248, 278):
    s.o.append(f'<circle cx="{cx}" cy="{YP}" r="5" fill="#FFFFFF" stroke="#55544F"/>')
s.t(263, YP - 30, 'PCT-212 (2구)', 12, 'middle', '#1F1F1D', 600)
s.w([(294, YP), (318, YP)], 'p16')
s.fuse(318, YP, 'ATO 7.5A 퓨즈', 120)
s.t(378, YP + 36, '어댑터 쪽 30cm 안 · + 선에만', 11, 'middle', '#A0660A')
s.w([(438, YP), (480, YP)], 'p16')
hp = s.lever(480, YP - 25, 4, 'PCT-214 (4구) +')  # y = 175, 215, 255, 295
# hole2 → 키트 쪽 팬 + 레버
s.w([(538, hp[1]), (900, hp[1]), (900, 125), (930, 125)], 'p16')
# hole3 → 소자 본체 + (빨강)
s.w([(538, hp[2]), (1140, hp[2]), (1140, 345), (1170, 345)], 'p16')
# hole4 → AOD4184 ① 전원 +
s.w([(538, hp[3]), (790, hp[3]), (790, 380), (770, 380)], 'p16')
# − 쪽
s.w([(160, YN), (480, YN)], 'n16')
s.t(320, YN - 14, '퓨즈 없음 · 16AWG 검정', 11, 'middle', '#5F5E5A')
hn = s.lever(480, YN - 25, 3, 'PCT-213 (3구) −')  # 545, 585, 625
s.w([(538, hn[1]), (800, hn[1]), (800, 500), (770, 500)], 'n16')
s.w([(538, hn[2]), (930, hn[2])], 'n16')
# AOD4184
s.box(600, 340, 170, 200, 'purple', [])
for yy, tx, bb in ((392, 'AOD4184 모듈', 1), (410, '#1 제습 · #2 재가열', 0), (466, 'PC817 광절연', 0), (484, '− 쪽만 켜고 끊음', 0), (520, '보드 글자 HW-532', 0)):
    s.t(608, yy, tx, 13 if bb else 11, 'start', '#1F1F1D' if bb else '#5B47B8', 600 if bb else 400)
s.t(764, 380, '① 전원 +', 12, 'end', '#5B47B8', 600); s.t(764, 440, '② 부하 −', 12, 'end', '#5B47B8', 600); s.t(764, 500, '③ 전원 −', 12, 'end', '#5B47B8', 600)
s.t(610, 326, '파란 단자 (오른쪽)', 11, 'start', '#5B47B8')
s.w([(770, 440), (1170, 440)], 'n16')
s.t(980, 428, '② 부하 − → 소자 본체 − (검정)만', 11, 'middle', '#1A1A1A', 600)
# 초록 단자 → Mega
s.t(640, 552, 'PWM', 11, 'middle', '#5B47B8'); s.t(730, 552, 'GND', 11, 'middle', '#5B47B8')
s.w([(640, 540), (640, 720)], 'sig'); s.w([(730, 540), (730, 720)], 'sig')
s.t(612, 600, '초록 단자', 11, 'end', '#5B47B8')
s.box(560, 720, 240, 56, 'purple', ['*Arduino Mega 2560', '#1 D3 · #2 D5 → PWM · GND → GND'], size=12)
# 키트 쪽 + 레버
kp = s.lever(930, 100, 3, 'PCT-213 (3구) 팬 +', below=True)  # 125, 165, 205
kn = s.lever(930, 520, 3, 'PCT-213 (3구) 팬 −')  # 545, 585, 625
# 팬
s.box(1170, 141, 190, 48, 'red', ['*큰 팬 90×90×25', '12V · 0.20A (사진 · 라벨 확인)'], size=11)
s.box(1170, 197, 190, 48, 'red', ['*작은 팬 40×40×10', '12V · 약 0.1A (추정)'], size=11)
s.w([(988, kp[1]), (1170, kp[1])], 'p')
s.w([(988, kp[2]), (1170, kp[2])], 'p')
s.t(1080, 152, '팬 빨간 선 2가닥', 11, 'middle', '#D02B2B')
s.w([(1360, 165), (1385, 165), (1385, kn[0]), (988, kn[0])], 'n')
s.w([(1360, 221), (1400, 221), (1400, kn[1]), (988, kn[1])], 'n')
s.t(1200, kn[0] - 12, '큰 팬 검은 선', 11, 'middle', '#4A4A4A'); s.t(1200, kn[1] - 12, '작은 팬 검은 선', 11, 'middle', '#4A4A4A')
# TEC
s.box(1170, 320, 190, 140, 'blue', ['*펠티어 소자 본체', 'TEC1-12706', '최대 약 6A', '', '큰 방열판 100×95×25', '작은 방열판 45×65×30'], size=11)
s.t(1134, 320, '소자 + (빨강)', 11, 'end', '#1E5BB8', 600)
s.t(1166, 455, '소자 − (검정)', 11, 'end', '#1A1A1A', 600)
# 긴 선 길이
s.box(872, 700, 540, 76, 'gray', ['*제어부 ↔ 키트 (harness 표 3 · 계산값)', '#1 제습: 소자 본체 선 95 · 팬 한 쌍 85 · 안쪽 작은 팬 자체 선 40cm', '#2 재가열: 소자 본체 선 75 · 팬 한 쌍 75 · 안쪽 큰 팬 자체 선 30cm'], size=12)
s.box(30, 800, 1380, 120, 'white', [
    '*읽는 법 · 안전',
    '• AOD4184 모듈은 − 쪽만 끊어요. 구 A1 · A2를 켜면 소자 본체 + 선과 두 팬에는 늘 12V가 있어요 → 켠 채로 소자 본체 선을 만지지 않아요.',
    '• 두 팬은 AOD4184 모듈을 거치지 않아 어댑터를 켜면 늘 돌아요 → 팬 없이 소자 본체만 켜지는 일이 없어요. 끌 때는 소자 본체를 먼저 끄고 팬을 30초 이상 더 돌려요.',
    '• 전류: 소자 본체 최대 약 6A + 두 팬 약 0.3A = 약 6.3A (계산값) → 7.5A 퓨즈 안. 레버는 모두 일체형 (구멍 전부가 안에서 이어짐) · 빈 구멍은 비워 둬도 돼요.',
    '• 과열 · 결빙: NTC MF5A-3 10K를 방열판에 붙여 A0 · A1로 읽어요 (그림 ③ · ④) · 💡 바이메탈 KSD301 추가는 미정 → 시험 전엔 사람이 옆에 있을 때만 켜요.'], align='start', size=12)
s.legend(40, 945, ['p16', 'n16', 'p', 'n', 'sig'])
sheets.append(s)

# ───────────────────────── 2 팬 보드 · 가습실 팬 ─────────────────────────
s = Sheet('wiring_v4.1_full_2_fanboard', 990, '② v4.1 팬 보드 (12V 5A) · P12 Pro ×3 · 가습실 팬 12V (AOD4184 모듈 #3)', SUB)
s.box(30, 120, 140, 300, 'red', ['*12V 5A', '구 A3', '전원선 일체형', '', 'DC 암-탈피선', '(선 색은', '멀티미터로 확인)'])
YP, YN = 170, 380
s.t(176, YP - 12, '+', 15, 'start', '#D02B2B', 700); s.t(176, YN - 12, '−', 15, 'start', '#4A4A4A', 700)
s.w([(170, YP), (210, YP)], 'p'); s.fuse(210, YP, 'ATO 2A 퓨즈', 120); s.w([(330, YP), (380, YP)], 'p')
s.t(270, YP + 36, '기동 때 끊기면 3A', 11, 'middle', '#A0660A')
s.w([(170, YN), (380, YN)], 'n')
s.frame(370, 84, 690, 420, '팬 보드 · 만능기판 #2')
# 줄
s.w([(380, YP), (1040, YP)], 'p'); s.t(395, YP - 14, '+12V 줄', 12, 'start', '#D02B2B', 600)
s.w([(380, YN), (1040, YN)], 'n'); s.t(395, YN + 16, '− 줄 (GND)', 12, 'start', '#4A4A4A', 600)
# C470
s.w([(440, YP), (440, 245)], 'p'); s.box(415, 245, 70, 60, 'teal', ['*470µF', '35V', '띠 → −'], size=11); s.w([(440, 305), (440, YN)], 'n')
# 헤더 F1~F3
fans = [('F1', 560, '챔버 팬 1', 'D11', 'D18'), ('F2', 720, '챔버 팬 2', 'D11', 'D19'), ('F3', 880, '에어샤워 팬', 'D12', 'D2')]
for (nm, x, lab, pwm, tach) in fans:
    s.box(x, 220, 120, 110, 'gray', ['*' + nm + ' 4핀 헤더', '1 GND', '2 +12V', '3 TACH', '4 PWM'], size=11)
    s.w([(x + 20, YP), (x + 20, 220)], 'p'); s.dot(x + 20, YP, 'p')
    s.w([(x + 10, 330), (x + 10, YN)], 'n'); s.dot(x + 10, YN, 'n')
    s.o.append(f'<path d="M{x + 40} 330 L{x + 40} 520" stroke="#8C8A84" stroke-width="6" fill="none"/>')
    s.t(x + 34, 440, '4핀 케이블', 10, 'end', '#5F5E5A')
    s.box(x, 520, 80, 52, 'red', ['*P12 Pro', lab], size=10)
    s.w([(x + 92, 330), (x + 92, 455)], 'sig'); s.box(x + 76, 455, 32, 22, 'amber', ['10k'], size=10, rx=3)
    s.w([(x + 92, 477), (x + 92, 610)], 'sig')
    s.w([(x + 114, 330), (x + 114, 610)], 'sig')
    s.t(x + 92, 342, '3', 10, 'middle', '#5B47B8', 600); s.t(x + 114, 342, '4', 10, 'middle', '#5B47B8', 600)
s.box(370, 610, 690, 150, 'purple', [
    '*Arduino Mega 2560 쪽',
    'TACH: 3번 핀 → 직렬 10kΩ → F1 D18 · F2 D19 · F3 D2 (10kΩ은 메가 핀 쪽 끝 가까이)',
    'TACH 풀업: Mega 5V → 10kΩ → 3번 핀 (3개 · 합 약 1.5mA)',
    'PWM: 4번 핀 ← F1 · F2 D11 (Timer1 25kHz) · F3 D12',
    '+12V에 TACH 풀업을 걸지 않음 (메가 핀 손상)'], align='start', size=12)
# − 줄 → 공통 GND
s.w([(1040, YN), (1120, YN), (1120, 520)], 'n'); s.dot(1120, YN, 'n')
s.box(1070, 520, 100, 46, 'green', ['*공통 GND', 'PCT-214'], size=11)
# 가습실 팬 쪽
s.w([(1040, YP), (1090, YP)], 'p')
hh = s.lever(1090, YP - 25, 3, 'PCT-213 (3구) +')  # 170, 210, 250
s.t(1119, 290, '레버까지 18AWG', 10, 'middle', '#5F5E5A')
s.box(1210, 140, 150, 50, 'red', ['*가습실 팬 12V', '80×80×20 · 0.2A · 2선'], size=10)
s.t(1210, 122, '팬 선 연장 약 135cm (관통 P-A)', 10, 'start', '#5F5E5A')
s.w([(1148, hh[1]), (1180, hh[1]), (1180, 165), (1210, 165)], 'p'); s.t(1196, 155, '빨강', 10, 'middle', '#D02B2B')
s.w([(1180, hh[1]), (1180, 220), (1210, 220)], 'p'); s.dot(1180, hh[1], 'p')
s.box(1210, 204, 150, 32, 'amber', ['*1N4007 · 띠 = 팬 + 쪽'], size=10)
s.w([(1360, 165), (1395, 165), (1395, 410), (1350, 410)], 'n'); s.t(1400, 300, '검정', 10, 'start', '#4A4A4A')
s.w([(1360, 220), (1395, 220)], 'n'); s.dot(1395, 220, 'n')
s.w([(1148, hh[2]), (1370, hh[2]), (1370, 350), (1350, 350)], 'p')
s.box(1190, 320, 160, 180, 'purple', [])
for yy, tx, bb in ((376, 'AOD4184 모듈 #3', 1), (392, '가습실 팬', 0), (432, 'PC817 광절연', 0), (448, '− 쪽만 켜고 끊음', 0)):
    s.t(1198, yy, tx, 12 if bb else 10, 'start', '#1F1F1D' if bb else '#5B47B8', 600 if bb else 400)
for yy, tx in ((350, '① 전원 +'), (410, '② 부하 −'), (470, '③ 전원 −')):
    s.t(1344, yy, tx, 11, 'end', '#5B47B8', 600)
s.w([(1350, 470), (1366, 470)], 'n'); s.t(1369, 462, '→ 팬 보드', 10, 'start', '#4A4A4A', 600); s.t(1369, 478, '− 줄', 10, 'start', '#4A4A4A', 600)
s.box(1190, 600, 240, 60, 'purple', ['*Mega 2560', 'D6 → #3 초록 PWM · GND → 초록 GND'], size=10)
s.w([(1230, 500), (1230, 600)], 'sig'); s.w([(1310, 500), (1310, 600)], 'sig')
s.t(1236, 520, 'PWM', 10, 'start', '#5B47B8'); s.t(1316, 520, 'GND', 10, 'start', '#5B47B8')
s.box(30, 790, 1380, 120, 'white', [
    '*읽는 법 · 안전',
    '• 팬 보드 합계: P12 Pro 3개 약 1.2A + 가습실 팬 0.2A = 약 1.4A (계산값) → 2A 퓨즈 안. 팬 4개가 함께 돌기 시작할 때 2A가 끊기면 3A로만 바꿔요.',
    '• 헤더는 1번(GND) 옆 기판과 팬 플러그 GND 쪽에 검정 점을 찍어 거꾸로 꽂히지 않게 해요. 470µF 35V의 − 띠는 − 줄로.',
    '• AOD4184 모듈 #3 ③ 전원 −는 팬 보드 − 줄 (= 공통 GND)에 물려요. 물리기 전에 초록 GND ↔ ③ 전원 − 사이가 도통 소리 없음인지 먼저 재요 (검수 10).',
    '• 예전 5V 가습실 팬 (CNT-OFM100)은 이 자리에 물리지 않아요 (12V가 들어가요).'], align='start', size=12)
s.legend(40, 950, ['p', 'n', 'sig'])
sheets.append(s)

# ───────────────────────── 3 5V 보드 · 센서 ─────────────────────────
s = Sheet('wiring_v4.1_full_3_5v', 1310, '③ v4.1 5V · 서보 보드 (SG90 ×7) · 센서 레일 (센서 9곳) · Mega 5V 예외', SUB)
# 서보 보드
s.box(30, 110, 150, 110, 'teal', ['*SRM05020 #1', '구 B1 · 5V 2A', 'USB-A 탈피 케이블', '(2A 이상)'], size=12)
s.frame(200, 84, 560, 780, '서보 보드 · 만능기판 #1')
SXP, SXN = 260, 300  # 세로 줄
s.w([(180, 140), (SXP, 140)], 'p'); s.w([(180, 190), (SXN, 190)], 'n')
s.t(186, 128, '+ 빨강', 11, 'start', '#D02B2B'); s.t(186, 202, '− 검정', 11, 'start', '#4A4A4A')
s.w([(SXP, 125), (SXP, 760)], 'p'); s.w([(SXN, 180), (SXN, 780)], 'n')
s.t(SXP - 6, 770, '+5V 줄', 11, 'end', '#D02B2B', 600); s.t(SXN + 6, 790, '− 줄', 11, 'start', '#4A4A4A', 600)
caps = [('560µF', '16V'), ('560µF', '16V'), ('470µF', '25V'), ('470µF', '25V')]
for i, (c, v) in enumerate(caps):
    x = 340 + i * 100
    s.w([(SXP, 120 + 0), (SXP, 120)], 'p')
    s.box(x, 112, 80, 46, 'teal', ['*' + c, v + ' · 띠 → −'], size=10)
    s.w([(x, 125), (SXP, 125)], 'p') if i == 0 else s.w([(x, 125), (x - 20, 125)], 'p')
    s.w([(x + 40, 158), (x + 40, 180), (SXN, 180)], 'n') if i == 0 else s.w([(x + 40, 158), (x + 40, 180), (x - 60, 180)], 'n')
s.dot(SXP, 125, 'p'); s.dot(SXN, 180, 'n')
s.t(340, 205, '콘덴서 4개 병렬 = 2,060µF (USB-A 탈피 케이블 들어오는 자리에 모음)', 11, 'start', '#0F6E56')
servos = [('H1', 'D26', '외기 문'), ('H2', 'D27', '리턴 플랩 1'), ('H3', 'D38', '리턴 플랩 2'), ('H4', 'D39', '리턴 플랩 3'),
          ('H5', 'D28', '안쪽 자동문'), ('H6', 'D29', '바깥문'), ('H7', 'D30', '가습실 문')]
for i, (h, pin, lab) in enumerate(servos):
    y = 240 + i * 78
    s.box(340, y, 150, 56, 'gray', ['*' + h + ' 3핀 헤더', '갈 GND · 빨 5V · 주황 신호'], size=10)
    s.w([(SXP, y + 16), (340, y + 16)], 'p'); s.dot(SXP, y + 16, 'p')
    s.w([(SXN, y + 40), (340, y + 40)], 'n'); s.dot(SXN, y + 40, 'n')
    s.o.append(f'<path d="M490 {y + 28} L560 {y + 28}" stroke="#8C8A84" stroke-width="6" fill="none"/>')
    s.box(560, y + 6, 180, 44, 'teal', ['*SG90 · ' + lab, '신호 ← Mega ' + pin], size=11)
s.t(330, 800, '서보 3선 케이블 (회색 굵은 선) · 한 번에 1개만 움직이는 코드 (결정 38)', 11, 'start', '#5F5E5A')
s.t(330, 818, 'SG90 1개 약 0.2A, 걸리면 약 0.65A (일반값) · 주황 신호선 7가닥 → Mega 핀', 11, 'start', '#5F5E5A')
s.w([(SXN, 780), (SXN, 913), (600, 913)], 'n')
s.box(600, 890, 120, 46, 'green', ['*공통 GND', 'PCT-214'], size=11)
# 센서 레일
s.box(800, 110, 150, 110, 'teal', ['*SRM05020 #2', '구 B2 · 5V 2A', 'USB-A 탈피 케이블', '(2A 이상)'], size=12)
s.frame(790, 236, 630, 830, '센서 레일 · MB-102 한쪽 레일', lx=330)
RP, RN = 830, 860
s.w([(875, 220), (875, 250), (RP, 250)], 'p'); s.w([(915, 220), (915, 262), (RN, 262)], 'n')
s.w([(RP, 250), (RP, 960)], 'p'); s.w([(RN, 262), (RN, 1050)], 'n')
s.box(900, 270, 190, 40, 'teal', ['*100µF 50V + 104 세라믹 (병렬)', '100µF 띠 → −'], size=10)
s.w([(RP, 280), (900, 280)], 'p'); s.dot(RP, 280, 'p'); s.w([(995, 310), (995, 318), (RN, 318)], 'n'); s.dot(RN, 318, 'n')
s.t(1100, 290, '레일 입력 옆에 함께', 11, 'start', '#0F6E56')
s.box(900, 334, 505, 58, 'main', ['*★ 온습도·기압-청정 (메인) AHT20+BMP280은 이 레일에 안 꽂음', '파이 3.3V · I2C에 직접 연결 → 그림 ④'], size=12)
# (묶음, 묶음 색, [(이름, 부품, 신호)]) · 같은 묶음 = 같은 종류 = 서로 비교 · 함께 보정 (parts/integration/sensors.md)
groups = [
    ('온습도', '#3BC9DB', [('온습도-청정 (예비)', 'DHT11', 'DATA → D23'), ('온습도-HEPA 앞 (감시)', 'DHT11', 'DATA → D36'), ('온습도-외기 (비교)', 'DHT11', 'DATA → D40')]),
    ('가스', '#E67700', [('가스-외기 (기준)', 'MQ-135', 'AO → A2 (DO 안 씀)'), ('가스-청정 (비교)', 'MQ-135', 'AO → A4 · 히터 개당 약 150mA')]),
    ('먼지', '#7A4FC4', [('먼지-청정 (메인)', 'PM-G7', 'TX → D17 (RX2) · RX는 비움'), ('먼지-외기 (비교)', 'PPD42NS', '4번 P1 → D25 (1 GND · 3 5V)')]),
    ('차압', '#D6336C', [('차압-청정↔외기', 'SDP810', 'SDA → D20 · SCL → D21 (1m 안)')]),
    ('사람', '#364FC7', [('사람-에어샤워실', 'HC-SR04', 'TRIG → D34 · ECHO → D35')]),
]
y = 406
for g, col, items in groups:
    y0 = y
    for nm, part, sig in items:
        s.w([(RP, y + 14), (934, y + 14)], 'p'); s.dot(RP, y + 14, 'p')
        s.w([(RN, y + 36), (934, y + 36)], 'n'); s.dot(RN, y + 36, 'n')
        s.box(934, y, 206, 50, 'white', ['*' + nm, part + ' · VCC ↑ · GND ↓'], align='start', size=11)
        s.o.append(f'<rect x="934" y="{y}" width="6" height="50" rx="2" fill="{col}"/>')
        s.w([(1140, y + 25), (1160, y + 25)], 'sig')
        s.t(1166, y + 25, sig, 11, 'start', '#5B47B8')
        y += 60
    y += 10
s.t(934, y + 8, '왼쪽 띠 색이 같은 센서 = 같은 종류 · 서로 비교하고 함께 보정 (3D와 같은 색)', 11, 'start', '#5F5E5A')
s.w([(RN, 1050), (RN, 1080), (780, 1080), (780, 913), (720, 913)], 'n')
# Mega 5V 예외 · NTC 써미스터 MF5A-3 10K ×2 (구매)
s.frame(30, 960, 730, 300, 'Mega 5V 핀에서 쓰는 것 (예외 · 아주 작은 전류)')
s.box(60, 1000, 150, 44, 'purple', ['*Mega 5V 핀', '0.4A까지'], size=11)
s.w([(210, 1022), (290, 1022)], 'p')
s.box(290, 1000, 90, 44, 'amber', ['*10kΩ ×2', 'NTC 분압'], size=10)
s.w([(380, 1022), (430, 1022)], 'sig')
s.box(430, 990, 320, 76, 'blue', ['*NTC 써미스터 MF5A-3 10K ×2 (극성 없음)', '+ 쪽: 10kΩ 끝 → NTC 한 다리 · 만나는 곳 → A0 · A1', '− 쪽: NTC 다른 다리 → Mega GND', 'A0 제습 작은 방열판 · A1 재가열 큰 방열판'], align='start', size=10)
s.w([(250, 1022), (250, 1100), (290, 1100)], 'p')
s.box(290, 1078, 440, 44, 'amber', ['*TACH 풀업 10kΩ ×3 → 팬 보드 F1 · F2 · F3 3번 핀', '(그림 ② · 합 약 1.5mA)'], size=10)
s.t(60, 1150, '그 밖의 전원 (서보 · 팬 · 센서)은 Mega 5V에서 빼지 않아요. Mega 자체 전원은 파이 USB.', 12)
s.t(60, 1175, '센서 신호선은 점퍼선 · DHT11은 3핀 모듈 (풀업 내장) · PM-G7 신호는 3.3V라 센서 RX에 5V 금지.', 12)
s.legend(40, 1285, ['p', 'n', 'sig', 'opt'])
sheets.append(s)

# ───────────────────────── 4 Mega 신호 · 파이 ─────────────────────────
s = Sheet('wiring_v4.1_full_4_signals_pi', 1230, '④ v4.1 Arduino Mega 2560 신호 전체 · 라즈베리파이 4 (+ 쪽 · − 쪽 · 핀 번호)', SUB)
s.box(30, 100, 220, 700, 'purple', ['*Arduino Mega 2560', '', '전원 · 시리얼', '= 파이 USB (B 단자)', '', 'GND → 공통 GND', '(PCT-214)', '', '모든 신호 GND는', '이 메가 GND와 같음'])
sig = [
    ('D3', 'AOD4184 모듈 #1 초록 PWM → 제습 소자 본체 (①)'), ('D5', 'AOD4184 모듈 #2 초록 PWM → 재가열 소자 본체 (①)'),
    ('D6', 'AOD4184 모듈 #3 초록 PWM → 가습실 팬 12V (②)'), ('GND', 'AOD4184 모듈 #1 · #2 · #3 초록 GND (3가닥)'),
    ('D11', '팬 보드 F1 · F2 4번 PWM (챔버 팬)'), ('D12', '팬 보드 F3 4번 PWM (에어샤워 팬)'),
    ('D18 · D19 · D2', '직렬 10kΩ → F1 · F2 · F3 3번 TACH'), ('5V', 'TACH 풀업 10kΩ ×3 · NTC 분압 10kΩ ×2'),
    ('D26 D27 D38 D39', '서보 보드 H1 ~ H4 주황 (외기 문 · 리턴 플랩 1~3)'), ('D28 D29 D30', '서보 보드 H5 ~ H7 주황 (안쪽 자동문 · 바깥문 · 가습실 문)'),
    ('D23', '온습도-청정 (예비) · DHT11 DATA'), ('D36', '온습도-HEPA 앞 (감시) · DHT11 DATA'), ('D40', '온습도-외기 (비교) · DHT11 DATA'),
    ('A2', '가스-외기 (기준) · MQ-135 AO'), ('A4', '가스-청정 (비교) · MQ-135 AO'),
    ('D17 (RX2)', '먼지-청정 (메인) · PM-G7 TX'), ('D25', '먼지-외기 (비교) · PPD42NS 4번 P1'), ('D20 D21', '차압-청정↔외기 · SDP810 SDA · SCL'),
    ('D34 D35', '사람-에어샤워실 · HC-SR04 TRIG · ECHO'), ('A0 A1', '방열판-제습 · 방열판-재가열 · NTC MF5A-3 분압점'),
]
for i, (p, d) in enumerate(sig):
    y = 106 + i * 35
    opt = '💡' in d
    s.w([(250, y + 14), (300, y + 14)], 'opt' if opt else ('n' if p == 'GND' else ('p' if p == '5V' else 'sig')))
    s.box(300, y, 150, 28, 'opt' if opt else 'gray', ['*' + p], size=11, rx=4)
    s.w([(450, y + 14), (480, y + 14)], 'opt' if opt else ('n' if p == 'GND' else ('p' if p == '5V' else 'sig')))
    s.box(480, y, 420, 28, 'opt' if opt else 'white', [d], align='start', size=11, rx=4)
# RGB LED
s.frame(30, 820, 870, 380, 'RGB LED ×3 · 💡 결정 39 · 46 (공통 음극 / 양극 · 저항 값은 시험 스케치에서)')
leds = [('#1 상태 표시', 'D41 · D42 · D43'), ('#2 안쪽 문 위 (B 쪽)', 'D47 · D48 · D49'), ('#3 바깥문 위 (바깥)', 'D31 · D32 · D33')]
for i, (n, p) in enumerate(leds):
    x = 60 + i * 280
    s.box(x, 860, 240, 44, 'gray', ['*RGB LED ' + n, 'R · G · B ← ' + p], size=11)
    s.box(x + 30, 930, 180, 30, 'amber', ['저항 3개 (R · G · B마다 1개)'], size=10, dash='4 4')
    s.w([(x + 120, 904), (x + 120, 930)], 'sig'); s.w([(x + 120, 960), (x + 120, 990)], 'opt')
    s.box(x, 990, 240, 50, 'opt', ['공통 음극이면 공통 핀 → Mega GND', '공통 양극이면 공통 핀 → Mega 5V'], size=10, dash='4 4')
s.t(60, 1072, '#2 · #3 = 문 안내등: 흰색 대기 · 초록 들어가도 됨 · 빨강 기다림 · 빨강 깜빡임 사람이 확인', 12, 'start', '#1F1F1D', 600)
s.t(60, 1096, '#2 문이 안쪽에서 보이게 B 쪽 · 필요 선 105cm · 4가닥 · 관통부 24', 11, 'start', '#5F5E5A')
s.t(60, 1116, '#3 상자 밖 오른벽 · 필요 선 60cm · 4가닥', 11, 'start', '#5F5E5A')
s.t(60, 1136, '#1 상태 표시는 제어부 안 · 판단은 모두 Mega (메가가 두 문을 한쪽만 엶)', 11, 'start', '#5F5E5A')
s.t(60, 1156, '비운 핀: D22 · D24 · D37 (뺀 DHT11 3개) · A3 (뺀 MQ-135 바깥문) · 미니어처 조명도 뺌', 11, 'start', '#5F5E5A')
# 파이
s.frame(930, 90, 490, 1110, '라즈베리파이 4 (관제 Pi)')
s.box(960, 120, 200, 56, 'gray', ['*W&T 5V 3A USB-C', '구 B3 → 파이 USB-C'], size=11)
s.w([(1060, 176), (1060, 210)], 'p')
s.box(960, 210, 430, 70, 'gray', ['*라즈베리파이 4', 'USB-A → Mega USB-B (Mega 5V 전원 + 시리얼)', 'CSI → OV5647 카메라 #1 (리본 길이는 결정 34)'], size=11)
s.t(960, 304, 'GPIO 40핀 (물리 핀 번호 · BCM 이름)', 12, 'start', '#1F1F1D', 600)
rc = [('3.3V', '17번 핀', 'v33'), ('GND', '20번 핀', 'n'), ('SDA (CS)', '24번 · GPIO8 (CE0)', 'sig'), ('SCK', '23번 · GPIO11', 'sig'),
      ('MOSI', '19번 · GPIO10', 'sig'), ('MISO', '21번 · GPIO9', 'sig'), ('RST', '22번 · GPIO25', 'sig'), ('IRQ', '연결 안 함', 'opt')]
s.box(1250, 520, 150, 330, 'gray', ['*RFID RC522 #1', '들어가기 · 바깥문 옆', '', 'SPI · 3.3V만', '', '5V 금지', '', 'SPI 선 약 60cm', '→ 속도 낮춰 시험'], size=11)
for i, (a, b2, k) in enumerate(rc):
    y = 530 + i * 40
    s.box(960, y, 170, 28, 'white', [b2], align='start', size=11, rx=4)
    s.w([(1130, y + 14), (1250, y + 14)], k)
    s.t(1190, y + 4, a, 10, 'middle', STY[k][0], 600)
s.t(960, 860, 'CS = config SPI 0 · 0 (CE0) · RST = mfrc522 기본 (💡)', 10, 'start', '#5F5E5A')
ah = [('3.3V', '1번 핀', 'v33'), ('GND', '9번 핀', 'n'), ('SDA', '3번 · GPIO2', 'sig'), ('SCL', '5번 · GPIO3', 'sig')]
s.box(1220, 330, 190, 170, 'main', ['*★ 메인 센서', '*온습도·기압-청정 (메인)', 'AHT20+BMP280 1개', '온도 · 습도 · 기압', '작업 높이 한가운데', '선 약 135cm · 관통부 24', '5V 금지'], size=12)
for i, (a, b2, k) in enumerate(ah):
    y = 340 + i * 40
    s.box(960, y, 170, 28, 'white', [b2], align='start', size=11, rx=4)
    s.w([(1130, y + 14), (1220, y + 14)], k)
    s.t(1175, y + 4, a, 10, 'middle', STY[k][0], 600)
s.box(1250, 890, 150, 130, 'opt', ['*💡 RFID RC522 #2', '나가기 · 정면 바깥', '안쪽 문 옆', '', '1개 더 사야 함'], size=11, dash='4 4')
s.box(960, 900, 170, 28, 'white', ['26번 · GPIO7 (CE1)'], align='start', size=11, rx=4)
s.w([(1130, 914), (1250, 914)], 'sig'); s.t(1190, 904, 'SDA (CS)', 10, 'middle', STY['sig'][0], 600)
for y, k, a, b2 in ((940, 'v33', '3.3V', '#1의 3.3V에서 이어서'), (966, 'n', 'GND', '#1의 GND에서 이어서'),
                    (992, 'sig', '4가닥', '#1 SCK·MOSI·MISO·RST')):
    s.box(960, y, 170, 22, 'white', [b2], align='start', size=10, rx=4)
    s.w([(1130, y + 11), (1250, y + 11)], k); s.t(1190, y + 1, a, 10, 'middle', STY[k][0], 600)
s.t(960, 1040, '#1에서 40cm 이어 씀 · CS 1가닥만 따로 75cm · SPI 0 · 1 · IRQ 안 씀', 10, 'start', '#5F5E5A')
s.t(960, 1066, '파이 3.3V 핀에는 RC522 ×2 · AHT20+BMP280만 (모두 3.3V 장치)', 11, 'start', '#1F1F1D')
s.t(960, 1088, '파이 GND는 USB로 메가 GND와 이어짐 → 따로 공통 GND에 안 물려도 됨', 11, 'start', '#1F1F1D')
s.t(960, 1110, '#2를 사기 전에는 #1 하나로 카드마다 안 · 밖을 기억해서 씀 (결정 36)', 11, 'start', '#5F5E5A')
s.t(960, 1132, 'HQ 카메라는 비전 Pi (별도 · 전시장 스탠드) → vision.md', 11, 'start', '#5F5E5A')
s.t(960, 1154, 'DHT22는 보류 (지금 그림에 없음)', 11, 'start', '#5F5E5A')
s.legend(40, 1210, ['p', 'n', 'sig', 'v33', 'opt'])
sheets.append(s)

paths = [sh.save() for sh in sheets]
try:
    import cairosvg
    pngs = []
    for p in paths:
        q = p[:-4] + '.png'
        src = open(p, encoding='utf-8').read().replace(FONT, 'font-family="WenQuanYi Zen Hei"')
        for a, b in (('−', '-'), ('•', '·'), ('💡', '※'), ('⛔ ', ''), ('⛔', '')):  # 이 글꼴에 없는 글자
            src = src.replace(a, b)
        cairosvg.svg2png(bytestring=src.encode('utf-8'), write_to=q, scale=1.5)
        pngs.append(q)
    from PIL import Image
    ims = [Image.open(q).convert('RGB') for q in pngs]
    ims[0].save(os.path.join(OUT, 'wiring_v4.1_full.pdf'), save_all=True, append_images=ims[1:], resolution=150)
    print('png + pdf', len(pngs))
except Exception as e:  # cairosvg · PIL 없으면 SVG만
    print('svg only:', e)
print('\n'.join(paths))
