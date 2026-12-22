import sys, os
OUT = sys.argv[1]
C = {
 'coral':('#FAECE7','#993C1D','#712B13','#993C1D'),
 'teal':('#E1F5EE','#0F6E56','#085041','#0F6E56'),
 'gray':('#F1EFE8','#5F5E5A','#2C2C2A','#5F5E5A'),
 'purple':('#EEEDFE','#534AB7','#3C3489','#534AB7'),
 'amber':('#FAEEDA','#854F0B','#633806','#854F0B'),
}
FONT = "font-family=\"'Noto Sans CJK KR','Noto Sans KR','Apple SD Gothic Neo','Malgun Gothic',sans-serif\""
def esc(t): return t.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
def box(x,y,w,h,col,lines,rx=8,align='middle',pad=12):
    f,s,t1,t2 = C[col]
    o=[f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{f}" stroke="{s}" stroke-width="0.8"/>']
    n=len(lines); lh=18
    y0 = y + h/2 - (n-1)*lh/2
    for i,(txt,bold) in enumerate(lines):
        tx = x+w/2 if align=='middle' else x+pad
        o.append(f'<text x="{tx}" y="{y0+i*lh}" text-anchor="{ "middle" if align=="middle" else "start"}" dy=".35em" font-size="{14 if bold else 12}" font-weight="{500 if bold else 400}" fill="{t1 if bold else t2}">{esc(txt)}</text>')
    return '\n'.join(o)
def text(x,y,t,size=12,anchor='start',fill='#444441',weight=400):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" dy=".35em" font-size="{size}" font-weight="{weight}" fill="{fill}">{esc(t)}</text>'
def arr(x1,y1,x2,y2,col='#5F5E5A'):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="1.5" marker-end="url(#a)"/>'
def path(d,col,w=2,dash=None):
    da=f' stroke-dasharray="{dash}"' if dash else ''
    return f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}"{da}/>'
def svg(name,h,title,body):
    H=h+12
    s=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1360" height="{H*2}" viewBox="0 0 680 {H}" {FONT}>
<defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="#5F5E5A" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>
<rect width="680" height="{H}" fill="#FFFFFF"/>
{text(40,22,title,14,'start','#2C2C2A',500)}
<g>
{body}
</g>
</svg>'''
    open(os.path.join(OUT,name+'.svg'),'w',encoding='utf-8').write(s)

# 배선도 v3.7 (2026-12-22) · v3.6에서 바뀐 곳: 가습실 팬 5V(SRM05020 #3) → 12V 80×80×20 0.2A 2선, 팬 보드(12V 5A · ATO 2A)에서 전원
#   · AOD4184 #3 전원 −가 팬 보드 −(공통 GND)로 · 멀티탭 6구 예비 · 핀 번호는 그대로 (결정 42 제안)
# 사용: python3 hardware/design/gen_wiring_v3.7.py docs/images → rsvg-convert로 PNG
R='#E24B4A'; G='#888780'; P='#7F77DD'; B='#185FA5'
def note(x,y,t): return text(x,y,t,11,'start','#185FA5',500)

# 1 power
b=[]
b.append(box(40,40,110,398,'gray',[('8구 멀티탭',1),('개별 스위치',0),('접지 · 학교',0),('',0),('1~5 · 7구 사용',0),('6 · 8구 예비 ★',0)]))
rows=[
 ('coral','1 · 12V 10A #1','DC선 절단 · 16AWG','amber','퓨즈 7.5A','coral','제습 키트','AOD4184 모듈 #1 · D3'),
 ('coral','2 · 12V 10A #2','DC선 절단 · 16AWG','amber','퓨즈 7.5A','coral','재가열 키트','AOD4184 모듈 #2 · D5'),
 ('coral','3 · 12V 5A','DC 암-탈피선','amber','퓨즈 2A','coral','팬 보드 ★','P12 Pro ×3 + 가습실 팬 12V'),
 ('teal','4 · SRM05020 #1','USB-A 탈피 2A↑','gray','퓨즈 없음','teal','서보 보드','SG90 ×7'),
 ('teal','5 · SRM05020 #2','USB-A 탈피 2A↑','gray','퓨즈 없음','teal','센서 레일 MB-102','센서 VCC 13곳'),
 ('gray','6 · 예비 ★','SRM05020 #3 빠짐','gray','·','gray','(없음)','가습실 팬은 3구 팬 보드로'),
 ('gray','7 · W&T 5V 3A','USB-C','gray','퓨즈 없음','gray','라즈베리파이 4','USB → Mega'),
]
for i,(c1,a1,a2,cf,f,c2,d1,d2) in enumerate(rows):
    y=40+i*58; cy=y+25
    b.append(arr(150,cy,166,cy)); b.append(box(168,y,170,50,c1,[(a1,1),(a2,0)]))
    b.append(arr(338,cy,354,cy)); b.append(box(356,y,92,50,cf,[(f,1 if '★' in f or '7.5' in f else 0)]))
    b.append(arr(448,cy,464,cy)); b.append(box(466,y,174,50,c2,[(d1,1),(d2,0)]))
b.append(text(40,458,'12V 줄(1 · 2 · 3구)에만 퓨즈 · 5V 충전기는 2A에서 스스로 막음 (첫 전원 때 확인)',12))
b.append(text(40,478,'★ v3.7에서 바뀜 · 팬 4개를 함께 켤 때 2A 퓨즈가 끊기면 3A로 · 주황 = 12V · 청록 = 5V · 회색 = 파이 · 예비',12))
svg('wiring_v3.7_1_power',488,'① 전원 계통 v3.7 · 멀티탭 → 어댑터 → 퓨즈 → 부하','\n'.join(b))

# 2 peltier (12/21: 판매자 배선도 반영 · 모듈은 부하 −만 끊음 · 일체형 레버)
b=[]
b.append(text(40,62,'3핀 코드 → 멀티탭 1 · 2구',12))
b.append(box(40,80,80,240,'coral',[('12V 10A',1),('DC선',0),('20cm 남김',0)]))
b.append(text(110,100,'+',14,'end','#712B13',500)); b.append(text(110,300,'−',14,'end','#712B13',500))
b.append(path('M120 100 L135 100',R)); b.append(box(135,85,40,30,'gray',[('2구',0)],rx=4))
b.append(path('M175 100 L190 100',R)); b.append(box(190,85,80,30,'amber',[('퓨즈 7.5A',0)],rx=4))
b.append(path('M270 100 L285 100',R)); b.append(box(285,85,40,30,'gray',[('4구',0)],rx=4))
b.append(path('M325 100 L600 100 L600 150',R)); b.append(path('M455 100 L455 140',R)); b.append(path('M380 100 L380 160',R))
b.append(path('M120 300 L285 300',G)); b.append(box(285,285,40,30,'gray',[('3구',0)],rx=4))
b.append(path('M325 300 L455 300 L455 260',G)); b.append(path('M380 300 L380 240',G))
b.append(box(333,160,92,80,'coral',[('쿨링 키트 팬',1),('92mm 12V',0),('상시 회전',0)],rx=6))
b.append(box(435,140,95,120,'coral',[('AOD4184',1),('모듈 #1 / #2',0)],rx=6))
b.append(text(440,156,'① 전원 +',12,'start','#993C1D')); b.append(text(440,246,'③ 전원 −',12,'start','#993C1D'))
b.append(text(525,226,'② 부하 −',12,'end','#993C1D'))
b.append(path('M530 226 L560 226',G))
b.append(box(560,150,80,100,'coral',[('펠티어 소자',1),('본체',1),('TEC1-12706',0)],rx=6))
b.append(text(596,124,'소자 + (빨강)',11,'end','#993C1D')); b.append(text(600,262,'소자 − (검정)',11,'middle','#993C1D'))
b.append(path('M480 260 L480 350',P,1.5,'5 4')); b.append(path('M515 260 L515 350',P,1.5,'5 4'))
b.append(box(440,350,200,50,'purple',[('Mega 2560',1),('D3·D5 → 초록 PWM · GND → GND',0)]))
b.append(note(250,62,'레버는 모두 일체형 (2구 PCT-212 · 4구 PCT-214 · 3구 PCT-213)')); b.append(note(190,130,'퓨즈 홀더는 어댑터 쪽 30cm 안'))
b.append(note(130,330,'모듈은 − 쪽만 끊음 · 소자 본체 +는 늘 12V · PC817 광절연'))
b.append(path('M40 362 L70 362',R)); b.append(text(78,362,'+12V · 16AWG 실리콘 적',12))
b.append(path('M40 384 L70 384',G)); b.append(text(78,384,'−(0V) · 16AWG 실리콘 흑',12))
b.append(path('M40 406 L70 406',P,1.5,'5 4')); b.append(text(78,406,'제어 신호 · 점퍼선',12))
b.append(text(40,432,'키트 2개 같은 배선 · #1 제습 = D3 · #2 재가열 = D5 · 이 어댑터의 −는 공통 GND에 묶지 않음',12))
b.append(text(40,452,'제안: 과열 차단 바이메탈(KSD301 등)을 + 줄에 직렬로 넣을지는 온습도 팀과 · NTC 전까지는 사람이 있을 때만',12))
svg('wiring_v3.7_2_peltier',462,'② 펠티어 키트 배선 v3.7 (v3.6과 같음 · 키트 1세트 · 12/21 모듈 배선도 반영)','\n'.join(b))

# 3 boards
b=[]
def row(y,c,a,board):
    return [box(40,y,110,96,c,a), arr(150,y+48,158,y+48), box(160,y,360,96,c,board)]
b+=row(40,'coral',[('12V 5A',1),('암-탈피선',0),('→ 퓨즈 2A',0)],[('팬 보드 (만능기판 #2)',1),('470µF 35V · 4핀 헤더 ×3',0),('TACH: Mega 5V-10k 풀업 + 10k 직렬',0),('1 GND · 2 +12V · 3 TACH · 4 PWM',0)])
b+=row(152,'teal',[('5V 2A',1),('SRM05020 #1',0),('USB-A 탈피',0)],[('서보 보드 (만능기판 #1)',1),('560µF 16V ×2 + 470µF 25V ×2',0),('= 2,060µF · 갈 GND · 빨 5V · 주황 신호',0),('SG90 ×7 · Mega 5V 사용 안 함',0)])
b+=row(264,'teal',[('5V 2A',1),('SRM05020 #2',0),('USB-A 탈피',0)],[('센서 레일 (MB-102 한쪽)',1),('100µF 50V + 104 세라믹 · VCC 13곳',0),('DHT11 ×6 · PM-G7 · PPD42NS · SDP810',0),('MQ-135 ×3 · HC-SR04 (NTC는 Mega 5V)',0)])
b+=row(376,'coral',[('팬 보드에서',1),('+12V (퓨즈 2A 뒤)',0),('− (팬 보드 −)',0)],[('가습실 팬 12V 80×80×20 · 0.2A · 2선 ★',1),('+12V → 3구 레버 → AOD4184 모듈 #3 ① 전원 + · 팬 +',0),('팬 − → AOD4184 모듈 #3 ② 부하 − · 1N4007 (띠 → 팬 +)',0),('AOD4184 모듈 #3 ③ 전원 − → 팬 보드 − (공통 GND에 묶임)',0)])
b.append(box(40,488,110,44,'gray',[('Pi USB',1)])); b.append(arr(150,510,158,510))
b.append(box(160,488,360,44,'purple',[('Mega 2560 GND 핀',1)]))
b.append(box(560,40,80,492,'gray',[('공통 GND',1),('PCT-1-5',0),('4선 사용',0)]))
for y in (88,200,312,510): b.append(path(f'M520 {y} L558 {y}',G))
b.append(text(40,552,'★ v3.7에서 바뀜 · 헤더마다 1번(GND) 옆 기판과 플러그 GND 쪽에 검정 점 (거꾸로 꽂기 방지)',12))
svg('wiring_v3.7_3_boards',562,'③ 보드별 전원 · 공통 GND v3.7','\n'.join(b))

# 4 signals
rows=[('purple','D3','AOD4184 모듈 #1 PWM → 제습 펠티어'),('purple','D5','AOD4184 모듈 #2 PWM → 재가열 펠티어'),('purple','D6','AOD4184 모듈 #3 PWM → 가습실 팬 12V ★'),
('purple','D11','팬 보드 4번 핀 · P12 Pro 챔버 1·2 (Timer1 25kHz)'),('purple','D12','팬 보드 4번 핀 · P12 Pro 에어샤워 (Timer1)'),
('purple','D18 · D19 · D2','TACH · 직렬 10kΩ → 팬 3번 핀 (Mega 5V 풀업)'),('purple','D26','서보 · 외기 문'),
('purple','D27 · D38 · D39','서보 · 리턴 플랩 1 · 2 · 3'),('purple','D28 · D29 · D30','서보 · 안쪽 자동문 · 바깥문 · 가습실 문'),
('purple','D22 · D23 · D24','DHT11 · 청정 위 · 작업 높이 · 아래'),('purple','D36 · D37 · D40','DHT11 · 공기 정화부 · 에어샤워실 · 외부'),
('purple','D17 (RX2)','PM-G7 TX (센서 RX에는 연결 안 함)'),('purple','D25','PPD42NS · 바깥 벽'),('purple','D20 · D21','SDP810 SDA · SCL (선 1m 이내)'),
('purple','D34 · D35','HC-SR04 TRIG · ECHO (에어샤워)'),('purple','RGB LED 9핀','#1 D41~43 · #2 D47~49 · #3 D31~33 (결정 39 제안)'),
('purple','A0 · A1','NTC (보류) · Mega 5V · 10kΩ 분압'),
('purple','A2 · A3 · A4','MQ-135 · 외기 흡입구 · 바깥문 · 실내'),('purple','Mega USB','라즈베리파이 4 USB (Mega 전원 + 시리얼)'),
('teal','Pi SPI · 3.3V','RC522 RFID · 바깥문 옆'),('teal','Pi CSI','OV5647 카메라 (리본 길이 결정 34)')]
b=[]
for i,(c,l,r) in enumerate(rows):
    y=40+i*36
    b.append(box(40,y,170,28,c,[(l,1)],rx=4)); b.append(arr(210,y+14,238,y+14)); b.append(box(240,y,400,28,'gray',[(r,0)],rx=4,align='start'))
b.append(text(40,40+len(rows)*36+8,'★ v3.7 · 핀 번호는 v3.6과 같음 (pinmap.md) · 가습실 팬만 5V → 12V',12))
svg('wiring_v3.7_4_signals',40+len(rows)*36+18,'④ Mega · Pi 신호 배선 v3.7','\n'.join(b))

# 5 detail: 팬 TACH 보호 · 서보 콘덴서
b=[]
b.append(text(40,48,'팬 1개 (F1 · F2 · F3 모두 같음)',13,'start','#2C2C2A',500))
b.append(box(40,64,110,150,'coral',[('P12 Pro',1),('4핀',0),('1 GND',0),('2 +12V',0),('3 TACH',0),('4 PWM',0)],rx=6))
b.append(path('M150 104 L190 104',G)); b.append(text(196,104,'GND → 공통 GND',12))
b.append(path('M150 126 L190 126',R)); b.append(text(196,126,'+12V (퓨즈 2A 뒤 · 470µF 35V)',12))
b.append(path('M150 170 L300 170',B)); b.append(path('M150 192 L190 192',P,1.5,'5 4')); b.append(text(196,192,'PWM D11·D12',12))
b.append(box(300,154,70,32,'amber',[('10kΩ 직렬',0)],rx=4)); b.append(path('M370 170 L430 170',B)); b.append(box(430,154,110,32,'purple',[('D18 · D19 · D2',1)],rx=4))
b.append(path('M285 170 L285 236',B)); b.append(box(250,236,70,32,'amber',[('10kΩ 풀업',0)],rx=4)); b.append(path('M285 268 L285 290',B))
b.append(box(215,290,140,32,'purple',[('Mega 5V 핀',1)],rx=4))
b.append(note(370,226,'+12V가 TACH에 잘못 닿아도'))
b.append(note(370,244,'직렬 10k가 메가 핀 전류를 약 0.65mA로 막음'))
b.append(note(370,262,'풀업 3개 합 약 1.5mA → Mega 5V 예외 (안건 10)'))
b.append(text(40,350,'서보 보드 입력 (콘덴서 4개는 USB-A 탈피 케이블이 들어오는 자리에 모음)',13,'start','#2C2C2A',500))
b.append(path('M40 380 L620 380',R)); b.append(text(40,370,'+5V (빨)',12))
b.append(path('M40 470 L620 470',G)); b.append(text(40,484,'GND (검) → PCT-1-5',12))
for i,(cap,v) in enumerate([('560µF','16V'),('560µF','16V'),('470µF','25V'),('470µF','25V')]):
    x=90+i*80
    b.append(path(f'M{x+30} 380 L{x+30} 404',R)); b.append(box(x,404,60,44,'teal',[(cap,1),(v,0)],rx=4)); b.append(path(f'M{x+30} 448 L{x+30} 470',G))
b.append(box(430,404,190,44,'gray',[('H1 ~ H7 → SG90 ×7',1),('갈 GND · 빨 5V · 주황 신호',0)],rx=4))
b.append(text(40,506,'− 띠는 모두 GND 줄 · 합 2,060µF (v3.5 설계 2,000µF 이상) · 16V짜리는 5V 줄에만',12))
svg('wiring_v3.7_5_detail',516,'⑤ 팬 TACH 보호 · 서보 콘덴서 v3.7 (v3.6과 같음)','\n'.join(b))
