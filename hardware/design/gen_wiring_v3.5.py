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

# 1 power
b=[]
b.append(box(40,40,140,398,'gray',[('8구 멀티탭',1),('개별 스위치 · 접지',0),('학교 요청',0),('',0),('7구 사용 · 1구 예비',0)]))
rows=[
 ('coral','12V 10A #1','3핀 코드 · DC선 절단','coral','제습 키트','HW-532 #1 · D3'),
 ('coral','12V 10A #2','3핀 코드 · DC선 절단','coral','재가열 키트','HW-532 #2 · D5'),
 ('coral','12V 5A','전원선 일체형 · 암-탈피선','coral','팬 보드','P12 Pro ×3'),
 ('teal','5V 2A SRM05020 #1','USB-A 탈피 케이블','teal','서보 보드','서보 ×7'),
 ('teal','5V 2A SRM05020 #2','USB-A 탈피 케이블','teal','센서 레일 MB-102','센서 VCC 13곳'),
 ('teal','5V 2A SRM05020 #3','USB-A 탈피 케이블','teal','가습실 팬 80mm','HW-532 #3 · D6'),
 ('gray','W&T 5V 3A','USB-C','gray','라즈베리파이 4','USB로 Mega 전원·통신'),
]
for i,(c1,a1,a2,c2,d1,d2) in enumerate(rows):
    y=40+i*58; cy=y+25
    b.append(arr(180,cy,218,cy)); b.append(box(220,y,190,50,c1,[(a1,1),(a2,0)]))
    b.append(arr(410,cy,448,cy)); b.append(box(450,y,190,50,c2,[(d1,1),(d2,0)]))
b.append(text(40,462,'주황 = 12V · 청록 = 5V · 회색 = 라즈베리파이 · 배선도 v3.5 (2026-12-03)',12))
svg('wiring_v3.5_1_power',472,'① 전원 계통 v3.5 · 멀티탭 → 어댑터 7개','\n'.join(b))

# 2 peltier
R='#E24B4A'; G='#888780'; P='#7F77DD'
b=[]
b.append(text(40,62,'3핀 코드 → 멀티탭',12))
b.append(box(40,80,80,240,'coral',[('12V 10A',1),('DC선',0),('20cm 남김',0)]))
b.append(text(110,100,'+',14,'end','#712B13',500)); b.append(text(110,300,'−',14,'end','#712B13',500))
b.append(path('M120 100 L135 100',R)); b.append(box(135,85,40,30,'gray',[('2구',0)],rx=4))
b.append(path('M175 100 L190 100',R)); b.append(box(190,85,80,30,'amber',[('퓨즈 7.5A',0)],rx=4))
b.append(path('M270 100 L285 100',R)); b.append(box(285,85,40,30,'gray',[('3구',0)],rx=4))
b.append(path('M325 100 L455 100 L455 140',R)); b.append(path('M380 100 L380 160',R))
b.append(path('M120 300 L285 300',G)); b.append(box(285,285,40,30,'gray',[('3구',0)],rx=4))
b.append(path('M325 300 L455 300 L455 260',G)); b.append(path('M380 300 L380 240',G))
b.append(box(345,160,70,80,'coral',[('키트 팬',1),('12V 0.2A',0),('상시 회전',0)],rx=6))
b.append(box(435,140,95,120,'coral',[('HW-532',1),('#1 / #2',0)],rx=6))
b.append(text(440,156,'VIN+',12,'start','#993C1D')); b.append(text(440,246,'VIN−',12,'start','#993C1D'))
b.append(text(525,176,'OUT+',12,'end','#993C1D')); b.append(text(525,226,'OUT−',12,'end','#993C1D'))
b.append(path('M530 176 L560 176',R)); b.append(path('M530 226 L560 226',G))
b.append(box(560,150,80,100,'coral',[('펠티어',1),('TEC1-12706',0)],rx=6))
b.append(path('M480 260 L480 350',P,1.5,'5 4')); b.append(path('M515 260 L515 350',P,1.5,'5 4'))
b.append(box(440,350,200,50,'purple',[('Mega 2560',1),('D3·D5 → PWM · GND → GND',0)]))
b.append(path('M40 362 L70 362',R)); b.append(text(78,362,'+12V · 16AWG 실리콘 적',12))
b.append(path('M40 384 L70 384',G)); b.append(text(78,384,'−(0V) · 16AWG 실리콘 흑',12))
b.append(path('M40 406 L70 406',P,1.5,'5 4')); b.append(text(78,406,'제어 신호 · 점퍼선',12))
b.append(text(40,432,'키트 2개 같은 배선 · #1 제습 = D3 · #2 재가열 = D5 · 이 어댑터의 −는 공통 GND에 묶지 않음',12))
svg('wiring_v3.5_2_peltier',442,'② 펠티어 키트 배선 v3.5 (키트 1세트)','\n'.join(b))

# 3 boards
b=[]
def row(y,c,a,board):
    out=[box(40,y,110,96,c,a), arr(150,y+48,158,y+48), box(160,y,360,96,c,board,align='middle')]
    return out
b+=row(40,'coral',[('12V 5A',1),('암-탈피선',0)],[('팬 보드 (만능기판)',1),('470µF 25V · 4핀 헤더 ×3 (1×40 절단)',0),('P12 Pro 챔버 1 · 챔버 2 · 에어샤워',0),('1 GND · 2 +12V · 3 TACH · 4 PWM',0)])
b+=row(152,'teal',[('5V 2A',1),('SRM05020 #1',0),('USB-A 탈피',0)],[('서보 보드 (만능기판)',1),('1000µF 16V ×2 · 3핀 헤더 ×7',0),('갈색 GND · 빨강 5V · 주황 신호',0),('서보 ×7 · Mega 5V 사용 안 함',0)])
b+=row(264,'teal',[('5V 2A',1),('SRM05020 #2',0),('USB-A 탈피',0)],[('센서 레일 (MB-102 한쪽)',1),('100µF + 0.1µF · VCC 13곳',0),('DHT11 ×6 · PM-G7 · PPD42NS · SDP810',0),('MQ-135 ×3 · HC-SR04 (NTC는 Mega 5V)',0)])
b+=row(376,'teal',[('5V 2A',1),('SRM05020 #3',0),('USB-A 탈피',0)],[('가습실 팬 80mm 5V 0.35A',1),('충전기 → HW-532 #3 VIN · OUT → 팬',0),('1N4007 팬 양 끝 (띠 → +)',0),('이 −는 공통 GND에 묶지 않음',0)])
b.append(box(40,488,110,44,'gray',[('Pi USB',1)])); b.append(arr(150,510,158,510))
b.append(box(160,488,360,44,'purple',[('Mega 2560 GND 핀',1)]))
b.append(box(560,40,80,492,'gray',[('공통 GND',1),('PCT-1-5',0),('4선 사용',0)]))
for y in (88,200,312,510): b.append(path(f'M520 {y} L558 {y}',G))
svg('wiring_v3.5_3_boards',540,'③ 보드별 전원 · 공통 GND v3.5','\n'.join(b))

# 4 signals
rows=[('purple','D3','HW-532 #1 PWM → 제습 펠티어'),('purple','D5','HW-532 #2 PWM → 재가열 펠티어'),('purple','D6','HW-532 #3 PWM → 가습실 팬'),
('purple','D11','팬 보드 4번 핀 · P12 Pro 챔버 1·2 (25kHz)'),('purple','D12','팬 보드 4번 핀 · P12 Pro 에어샤워'),
('purple','D18 · D19 · D2','팬 3번 핀 TACH · 챔버 1·2 · 에어샤워 · 10kΩ 풀업'),('purple','D26','서보 · 외기 문'),
('purple','D27 · D38 · D39','서보 · 리턴 플랩 1 · 2 · 3'),('purple','D28 · D29 · D30','서보 · 안쪽 자동문 · 바깥문 잠금 · 가습실 문'),
('purple','D22 · D23 · D24','DHT11 · 청정 위 · 작업 높이 · 아래'),('purple','D36 · D37 · D40','DHT11 · 공기 정화부 · 에어샤워실 · 외부'),
('purple','D17 (RX2)','PM-G7 TX (센서 RX에는 연결 안 함)'),('purple','D25','PPD42NS · 바깥 벽'),('purple','D20 · D21','SDP810 SDA · SCL (선 1m 이내)'),
('purple','D34 · D35','HC-SR04 TRIG · ECHO (에어샤워)'),('purple','A0 · A1','NTC · 제습 냉각판 · 재가열 방열판 (Mega 5V · 10kΩ 분압)'),
('purple','A2 · A3 · A4','MQ-135 · 외기 흡입구 · 바깥문 · 실내'),('purple','Mega USB','라즈베리파이 4 USB (Mega 전원 + 시리얼)'),
('teal','Pi SPI · 3.3V','RC522 RFID · 바깥문 옆'),('teal','Pi CSI','OV5647 카메라 · 30cm 케이블')]
b=[]
for i,(c,l,r) in enumerate(rows):
    y=40+i*36
    b.append(box(40,y,160,28,c,[(l,1)],rx=4)); b.append(arr(200,y+14,238,y+14)); b.append(box(240,y,400,28,'gray',[(r,0)],rx=4,align='start'))
svg('wiring_v3.5_4_signals',752,'④ Mega · Pi 신호 배선 v3.5 (핀은 pinmap.md)','\n'.join(b))
