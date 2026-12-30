// 목적: PPD42NS (S8 먼지-외기) 미세먼지 센서 단독 읽기 시험
// 핀: D25 (전기/전체_핀맵.md) · PPD42NS P1(4번) → D25 S · 전원은 5V 2A 센서 레일 또는 PM-G7과 분리된 5V, GND 공통
// 담당: air-clean 임건우
// 날짜: 2026-12-30
//
// 보드: Arduino Mega 2560 + Mega Sensor Shield V2.0
// 주의: 반드시 세워서 장착 (내부 히터 대류 방식). 켠 뒤 30초~2분 예열 필요.
//       D25(PA3)는 외부 인터럽트/PCINT가 없어 loop()에서 micros() 폴링으로 LOW 펄스 점유 시간을 잽니다.
// 시리얼 모니터: 115200 · 줄 끝 "Newline"
//   p   멈춤 · 계속
//   ?   도움말
//
// 출력: CSV (# 줄은 설명 · serial_log.py와 호환)
//   time_ms,lpo_ms,ratio_pct,conc_pcs_001cf,conc_pcs_m3,pin_state,ok
// 기록 예: python -m tools.serial_log --port COM5 --part ppd42ns --cond room --out ../data/air-clean

#include <math.h>

static const uint8_t PIN_PPD42 = 25;         // S8 먼지-외기, PPD42NS P1 (4번)
static const unsigned long WINDOW_MS = 30000UL;
static const double PCS_001CF_TO_M3 = 3531.4667;  // 1 m^3 = 35.314667 ft^3 -> 3531.4667 * (0.01 cf)

static bool paused = false;
static bool last_state = true;
static bool in_low = false;
static unsigned long window_start_ms = 0;
static unsigned long low_start_us = 0;
static unsigned long lpo_us = 0;

static void help() {
  Serial.println(F("# ppd42ns 시험 · p 멈춤/계속 · ? 도움말 · P1=D25 (30초 창 폴링)"));
  Serial.println(F("# 세워서 장착 · 예열 30초~2분 · PM-G7과 5V 전원 분리 권장 (GND 공통)"));
}

static void emit_window_csv(unsigned long elapsed_ms, unsigned long total_low_us, bool pin_state) {
  if (elapsed_ms == 0) return;

  const double ratio = (double)total_low_us / ((double)elapsed_ms * 10.0);
  double conc_001cf = 0.0;
  if (ratio > 0.0) {
    conc_001cf = 1.1 * pow(ratio, 3) - 3.8 * pow(ratio, 2) + 520.0 * ratio + 0.62;
    if (conc_001cf < 0.0) conc_001cf = 0.0;
  }
  const double conc_m3 = conc_001cf * PCS_001CF_TO_M3;

  Serial.print(millis());
  Serial.print(',');
  Serial.print((double)total_low_us / 1000.0, 1);
  Serial.print(',');
  Serial.print(ratio, 2);
  Serial.print(',');
  Serial.print(conc_001cf, 1);
  Serial.print(',');
  Serial.print(conc_m3, 0);
  Serial.print(',');
  Serial.print(pin_state ? 1 : 0);
  Serial.println(F(",1"));
}

static void handle_cmd(char ch) {
  switch (ch) {
    case 'p':
    case 'P':
      paused = !paused;
      Serial.println(paused ? F("# 멈춤") : F("# 계속"));
      break;
    case '?':
      help();
      break;
    default:
      Serial.println(F("# 모르는 명령 · ?"));
      break;
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_PPD42, INPUT);

  help();
  last_state = (digitalRead(PIN_PPD42) != LOW);
  in_low = !last_state;
  window_start_ms = millis();
  low_start_us = micros();

  Serial.print(F("# 시작 D25 레벨="));
  Serial.println(last_state ? 1 : 0);
  Serial.println(F("time_ms,lpo_ms,ratio_pct,conc_pcs_001cf,conc_pcs_m3,pin_state,ok"));
}

void loop() {
  while (Serial.available() > 0) {
    const char ch = (char)Serial.read();
    if (ch == '\r' || ch == '\n' || ch == ' ') continue;
    handle_cmd(ch);
  }

  const unsigned long now_us = micros();
  const bool cur_state = (digitalRead(PIN_PPD42) != LOW);

  if (cur_state != last_state) {
    if (!cur_state) {
      // HIGH -> LOW
      low_start_us = now_us;
      in_low = true;
    } else if (in_low) {
      // LOW -> HIGH
      lpo_us += (now_us - low_start_us);
      in_low = false;
    }
    last_state = cur_state;
  }

  const unsigned long now_ms = millis();
  const unsigned long elapsed_ms = now_ms - window_start_ms;
  if (elapsed_ms >= WINDOW_MS) {
    // 창 경계에서 LOW가 이어지고 있으면 현재까지 시간을 정산하고 다음 창에서 계속 잼
    if (in_low) {
      lpo_us += (now_us - low_start_us);
      low_start_us = now_us;
    }
    if (!paused) {
      emit_window_csv(elapsed_ms, lpo_us, cur_state);
    }
    lpo_us = 0;
    window_start_ms = now_ms;
  }
}
