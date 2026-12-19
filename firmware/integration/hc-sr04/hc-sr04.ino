// 🎯 목적: HC-SR04 초음파 시험 — 에어샤워실 빈 상태 거리 · 사람 모형 감지 거리 · 흔들림 기록
// 📍 핀: D34 TRIG · D35 ECHO (hardware/pinmap.md) · VCC 5V 센서 레일 · GND 공통
// 👤 담당: integration · 박지원
// 📅 2026-12-17
//
// 시리얼 모니터 115200 · 줄 끝 "Newline"
//   r 10    측정 횟수 1~15Hz (기본 10 · 핑 사이 60ms 이상 권장)
//   p       멈춤 · 계속
//   ?       도움말
// 출력: CSV time_ms,echo_us,dist_cm,median5_cm,ok (# 줄은 설명 · 에코 없음 · 2cm 미만 · 100cm 초과 → ok 0 · 거리 칸 빔 · echo_us는 그대로)
//   median5_cm = 최근 5번 중 유효 3개 이상일 때 중앙값 (본 코드 sh의 dist_cm과 같은 방법)
//   pulseIn 시간 제한 10ms (≈171cm) → 센서가 빠져도 loop가 10ms 넘게 멈추지 않음
//
// 기록할 것 → data/integration/YYYYMMDD_hc-sr04_<조건>.csv · 결과는 parts/integration/LOG.md
//   1) 빈 상태 기준: 두 문 닫고 1분 → dist_cm 평균 · 표준편차 · ok=0 비율 (본 코드 기준 거리 · US_STABLE_CM)
//   2) 사람 모형: 가운데 · 벽 쪽 · 각 문 쪽에 30초씩 → 빈 상태와의 차이(cm) → sh.occ_cm (기본 5 가정)
//   3) 흔들림: 분사 팬을 켠 채 1분 · 문을 연 채 1분 (바람 · 열린 문이 값을 흔드는지)
//   4) 격자 바닥: ok=0이 많으면 반사가 약한 것 (확인 필요) → 바닥에 판 · 센서 각도

static const uint8_t PIN_TRIG = 34;
static const uint8_t PIN_ECHO = 35;
static const unsigned long TIMEOUT_US = 10000UL;  // ≤ 10ms
static const float CM_PER_US = 0.01715f;          // 343m/s ÷ 2 (20°C)
static const float MIN_CM = 2.0f;                 // 이보다 가까우면 무효 (본 코드 config.h US_MIN_CM과 같게)
static const float MAX_CM = 100.0f;               // (가정) 이보다 멀면 무효 (본 코드 config.h US_MAX_CM과 같게 · 에어샤워실 높이 30cm)

static uint16_t period_ms = 100;  // 10Hz
static bool paused = false;
static uint32_t last_ms = 0;

static float ring[5];
static uint8_t ring_pos = 0;
static uint8_t ring_count = 0;

static char line[16];
static uint8_t line_len = 0;

static void help() {
  Serial.println(F("# hc-sr04 시험 · r <1~15Hz> · p 멈춤/계속 · ? 도움말 · TRIG D34 · ECHO D35"));
  Serial.print(F("# 지금 "));
  Serial.print(1000 / period_ms);
  Serial.println(F(" Hz"));
}

static float median5() {
  float v[5];
  uint8_t n = 0;
  for (uint8_t i = 0; i < ring_count; i++) {
    if (!isnan(ring[i])) v[n++] = ring[i];
  }
  if (n < 3) return NAN;
  for (uint8_t i = 1; i < n; i++) {
    const float x = v[i];
    uint8_t j = i;
    while (j > 0 && v[j - 1] > x) {
      v[j] = v[j - 1];
      j--;
    }
    v[j] = x;
  }
  return (n & 1) ? v[n / 2] : (v[n / 2 - 1] + v[n / 2]) * 0.5f;
}

static void measure() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  const unsigned long echo_us = pulseIn(PIN_ECHO, HIGH, TIMEOUT_US);
  const float cm = echo_us ? echo_us * CM_PER_US : NAN;
  const bool ok = !isnan(cm) && cm >= MIN_CM && cm <= MAX_CM;  // 본 코드 sh와 같은 범위 → median5_cm도 같은 값
  ring[ring_pos] = ok ? cm : NAN;
  ring_pos = (uint8_t)((ring_pos + 1) % 5);
  if (ring_count < 5) ring_count++;
  const float med = median5();

  Serial.print(millis());
  Serial.print(',');
  Serial.print(echo_us);
  Serial.print(',');
  if (ok) Serial.print(cm, 2);
  Serial.print(',');
  if (!isnan(med)) Serial.print(med, 2);
  Serial.print(',');
  Serial.println(ok ? 1 : 0);
}

static void run(const char* s) {
  switch (s[0]) {
    case 'r': {
      const long hz = strtol(s + 1, nullptr, 10);
      if (hz >= 1 && hz <= 15) {
        period_ms = (uint16_t)(1000 / hz);
        help();
      } else {
        Serial.println(F("# r 1~15"));
      }
      break;
    }
    case 'p':
      paused = !paused;
      Serial.println(paused ? F("# 멈춤") : F("# 계속"));
      break;
    case '?': help(); break;
    default: Serial.println(F("# 모르는 명령 · ?")); break;
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_TRIG, OUTPUT);
  digitalWrite(PIN_TRIG, LOW);
  pinMode(PIN_ECHO, INPUT);
  help();
  Serial.println(F("time_ms,echo_us,dist_cm,median5_cm,ok"));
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
  if (!paused && now - last_ms >= period_ms) {
    last_ms = now;
    measure();
  }
}
