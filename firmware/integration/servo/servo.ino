// 🎯 목적: 서보 7개 시험대 — 각도 · 움직임 시간(settle) · 각도 한계 기록 (한 번에 1개만 움직임)
// 📍 핀: D26 외기 문 · D27 · D38 · D39 리턴 플랩 1~3 (🌬) · D28 안쪽 문 · D29 바깥문 (🧩 SF006C) · D30 가습실 문 (🌡) — hardware/pinmap.md
// 👤 담당: integration · 박지원 (각 서보의 각도는 그 파트가 정함 · 이 스케치는 도구)
// 📅 2026-12-17
//
// 시리얼 모니터 115200 · 줄 끝 "Newline"
//   p 28         핀 고르기 (움직이던 서보는 힘을 풀고 바꿈)
//   a 90         그 각도로 (각도를 먼저 쓰고 attach → 켤 때 기본 90°로 튀지 않음)
//   w 0 90 5     0° → 90°를 5°씩 (단계 사이 400ms · 끝에 ms를 붙이면 바꿈: w 0 90 5 250)
//   h 800        움직인 뒤 힘을 유지하는 시간 ms (기본 1000 · 0 = d까지) → 본 코드 settle_ms 후보
//   l 30 60      이 핀의 각도 한계 (기구 보호 · 기본 0 180)
//   m            표시 (서보가 멈춘 순간에 치면 움직임 시간 = mark − move)
//   d · x        힘 풀기 (detach) · 스윕 멈춤
//   ?            도움말
// 출력: CSV time_ms,pin,angle_deg,event (# 줄은 설명) → data/integration/YYYYMMDD_servo_<조건>.csv
// 기록할 것: 핀별 닫힘 · 열림 각도 · 걸림(소리 · 떨림) · 움직임 시간(ms) · 한계 각도 → 각 파트 LOG · config.h (가정 값 고치기)
// ⚠️ 서보 전원은 서보 보드 5V 3A (Mega 5V 핀 금지 · hardware/power.md) · GND 공통 · 서보 객체 1개라 동시에 2개가 움직일 수 없음

#include <Servo.h>

static const uint8_t PINS[] = {26, 27, 38, 39, 28, 29, 30};
static const uint8_t N_PINS = sizeof(PINS);
static const uint16_t PULSE_MIN_US = 544;   // Servo 라이브러리 기본 (서보에 따라 500~2500 · 확인 필요)
static const uint16_t PULSE_MAX_US = 2400;

static Servo sv;               // 하나만 → 한 번에 1개
static int8_t sel = -1;        // PINS 번호
static bool held = false;      // attach 상태
static int16_t angle = -1;     // 마지막으로 쓴 각도 (-1 모름)
static uint8_t lim_lo[N_PINS];
static uint8_t lim_hi[N_PINS];
static uint16_t hold_ms = 1000;
static uint32_t moved_ms = 0;

static bool sweeping = false;
static int16_t sw_to = 0;
static int16_t sw_step = 1;
static uint16_t sw_gap_ms = 400;
static uint32_t sw_last_ms = 0;

static char line[40];
static uint8_t line_len = 0;

static void row(const char* event) {
  Serial.print(millis());
  Serial.print(',');
  if (sel >= 0) Serial.print(PINS[sel]);
  Serial.print(',');
  if (angle >= 0) Serial.print(angle);
  Serial.print(',');
  Serial.println(event);
}

static void help() {
  Serial.println(F("# servo 시험 · p <핀> · a <각도> · w <시작> <끝> <간격> [ms] · h <ms> · l <최소> <최대> · m · d · ?"));
  Serial.println(F("# 핀: 26 외기 문 · 27 38 39 리턴 플랩 · 28 안쪽 문 · 29 바깥문 · 30 가습실 문 (pinmap.md)"));
  Serial.print(F("# 유지 시간 h = "));
  Serial.print(hold_ms);
  Serial.println(F(" ms · 각도 한계는 핀마다 l로 (기본 0 180)"));
}

static void release(const char* event) {
  sweeping = false;
  if (!held) return;
  sv.detach();
  digitalWrite(PINS[sel], LOW);  // 펄스 중간에 detach되면 HIGH로 남을 수 있어서
  held = false;
  row(event);
}

static void move_to(int16_t deg, const char* event) {
  if (sel < 0) {
    Serial.println(F("# 먼저 p <핀>"));
    return;
  }
  if (deg < lim_lo[sel] || deg > lim_hi[sel]) {
    deg = deg < lim_lo[sel] ? lim_lo[sel] : lim_hi[sel];
    angle = deg;
    row("limit");
  }
  angle = deg;
  sv.write(deg);  // 각도를 먼저 쓰고
  if (!held) {
    sv.attach(PINS[sel], PULSE_MIN_US, PULSE_MAX_US);  // 그다음 attach
    held = true;
  }
  moved_ms = millis();
  row(event);
}

static void select_pin(long pin) {
  for (uint8_t i = 0; i < N_PINS; i++) {
    if (PINS[i] == pin) {
      release("detach");
      sel = (int8_t)i;
      angle = -1;
      row("select");
      return;
    }
  }
  Serial.println(F("# 시험 핀이 아니에요 (26 27 38 39 28 29 30)"));
}

static void run(char* s) {
  char* p = s + 1;
  const long a = strtol(p, &p, 10);
  const long b = strtol(p, &p, 10);
  const long c = strtol(p, &p, 10);
  const long d = strtol(p, &p, 10);
  switch (s[0]) {
    case 'p': select_pin(a); break;
    case 'a': sweeping = false; move_to((int16_t)a, "move"); break;
    case 'w':
      if (sel < 0) {
        Serial.println(F("# 먼저 p <핀>"));
        break;
      }
      sw_to = (int16_t)constrain(b, lim_lo[sel], lim_hi[sel]);
      sw_step = (int16_t)(c < 1 ? 1 : c);
      sw_gap_ms = (uint16_t)(d > 0 ? d : 400);
      move_to((int16_t)a, "sweep");
      sweeping = angle != sw_to;
      sw_last_ms = millis();
      break;
    case 'h': hold_ms = (uint16_t)(a < 0 ? 0 : a); help(); break;
    case 'l':
      if (sel >= 0 && a >= 0 && b <= 180 && a < b) {
        lim_lo[sel] = (uint8_t)a;
        lim_hi[sel] = (uint8_t)b;
        row("limit_set");
      } else {
        Serial.println(F("# l <최소> <최대> (0~180 · 핀을 먼저 고르기)"));
      }
      break;
    case 'm': row("mark"); break;
    case 'd':
    case 'x': release("detach"); break;
    case '?': help(); break;
    default: Serial.println(F("# 모르는 명령 · ?")); break;
  }
}

void setup() {
  Serial.begin(115200);
  for (uint8_t i = 0; i < N_PINS; i++) {
    digitalWrite(PINS[i], LOW);  // 펄스 없음 → 켤 때 어떤 서보도 움직이지 않음
    pinMode(PINS[i], OUTPUT);
    lim_lo[i] = 0;
    lim_hi[i] = 180;
  }
  help();
  Serial.println(F("time_ms,pin,angle_deg,event"));
}

void loop() {
  while (Serial.available() > 0) {
    const char ch = (char)Serial.read();
    if (ch == '\r') continue;
    if (ch == '\n') {
      line[line_len] = '\0';
      if (line_len > 0) run(line);
      line_len = 0;
    } else if (line_len < sizeof(line) - 1) {
      line[line_len++] = ch;
    }
  }

  const uint32_t now = millis();
  if (sweeping && now - sw_last_ms >= sw_gap_ms) {
    sw_last_ms = now;
    int16_t next = angle < sw_to ? angle + sw_step : angle - sw_step;
    if ((angle < sw_to && next > sw_to) || (angle > sw_to && next < sw_to)) next = sw_to;
    move_to(next, "sweep");
    if (angle == sw_to) {
      sweeping = false;
      row("sweep_end");
    }
  }
  if (held && !sweeping && hold_ms > 0 && now - moved_ms >= hold_ms) release("hold_end");
}
