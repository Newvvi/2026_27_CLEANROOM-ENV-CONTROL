// 목적: 챔버 ARCTIC P12 Pro #1·#2 25kHz PWM 속도 제어 및 TACH 회전수 측정 시험
// 핀: D11 PWM (Timer1 OC1A) · D18 TACH #1 · D19 TACH #2 (전기/전체_핀맵.md)
// 담당: air-clean 임건우
// 날짜: 2026-12-29
//
// 보드: Arduino Mega 2560 + Mega Sensor Shield V2.0 (12V 5A 팬 보드 경유, 공통 GND 필수)
//   - D11 S -> 직렬 330Ω -> 챔버 P12 Pro #1·#2의 4번 PWM (12V 팬 보드)
//   - D18 S <- 직렬 10kΩ <- 챔버 P12 Pro #1의 3번 TACH (풀업 10kΩ은 D18 V)
//   - D19 S <- 직렬 10kΩ <- 챔버 P12 Pro #2의 3번 TACH (풀업 10kΩ은 D18 V)
//
// 시리얼 모니터: 115200 · 줄 끝 "Newline"
//   OFF / STOP / S / 0   정지 (0%)
//   LOW / L              하   (30%)
//   MID / M              중   (65%)
//   HIGH / H             강   (100%)
//   DUTY:<0..100>        듀티(%) 직접 설정 (또는 숫자 1~100)
//   p                    CSV 출력 멈춤 · 계속
//   ? / STATUS           도움말 · 현재 상태 (# 줄)
//
// 출력: CSV (# 줄은 설명 · serial_log.py와 호환)
//   time_ms,duty_pct,rpm1,pulses1,rpm2,pulses2
// 기록 예: python -m tools.serial_log --port COM5 --part fan-pwm --cond step --out ../data/air-clean
// 안전 기본값: 전원을 켜면 명령을 보내기 전까지 정지(0%) 상태를 유지해요.

#include <ctype.h>
#include <stdlib.h>
#include <string.h>

static const uint8_t PIN_FAN_PWM   = 11;  // Timer1 OC1A (25kHz PWM)
static const uint8_t PIN_FAN_TACH1 = 18;  // INT5 (ARCTIC P12 Pro #1, 2펄스/회전)
static const uint8_t PIN_FAN_TACH2 = 19;  // INT4 (ARCTIC P12 Pro #2, 2펄스/회전)

static const uint8_t DUTY_OFF  = 0;
static const uint8_t DUTY_LOW  = 30;
static const uint8_t DUTY_MID  = 65;
static const uint8_t DUTY_HIGH = 100;

static volatile unsigned long tach1_pulses = 0;
static volatile unsigned long tach2_pulses = 0;

static unsigned long last_stat_ms = 0;
static uint8_t duty_pct = DUTY_OFF;
static char current_mode[8] = "OFF";
static bool paused = false;

static char cmd_buf[24];
static uint8_t cmd_len = 0;

static void isr_tach1() {
  tach1_pulses++;
}

static void isr_tach2() {
  tach2_pulses++;
}

static unsigned long calc_rpm(unsigned long pulses, unsigned long elapsed_ms) {
  if (elapsed_ms == 0) elapsed_ms = 1;
  // ARCTIC P12 Pro: 1회전당 2펄스
  const float rpm = (pulses / 2.0f) * (60000.0f / (float)elapsed_ms);
  return (unsigned long)(rpm + 0.5f);
}

static void set_fan_state(const char *mode, uint8_t pct) {
  if (pct > 100) pct = 100;
  duty_pct = pct;
  strncpy(current_mode, mode, sizeof(current_mode) - 1);
  current_mode[sizeof(current_mode) - 1] = '\0';

  // ICR1 = 320 기준: 0% -> 0, 100% -> 320 (25,000 Hz)
  OCR1A = (uint16_t)((320UL * pct) / 100UL);
  digitalWrite(LED_BUILTIN, pct > 0 ? HIGH : LOW);
}

static void setup_timer1_25khz() {
  pinMode(PIN_FAN_PWM, OUTPUT);
  // Timer1 Phase-Correct PWM Mode 10 (TOP = ICR1), 분주비 1
  // 주파수 = 16,000,000 / (2 * 1 * 320) = 25,000 Hz
  TCCR1A = _BV(COM1A1) | _BV(WGM11);
  TCCR1B = _BV(WGM13)  | _BV(CS10);
  ICR1   = 320;
  set_fan_state("OFF", DUTY_OFF);
}

static void help() {
  Serial.println(F("# fan-pwm 시험 · PWM=D11 (25kHz) · TACH1=D18 · TACH2=D19"));
  Serial.println(F("# 명령: OFF/STOP/S/0 | LOW/L(30%) | MID/M(65%) | HIGH/H(100%) | DUTY:<0..100> | p | ?/STATUS"));
}

static void print_ack() {
  Serial.print(F("# ACK,MODE="));
  Serial.print(current_mode);
  Serial.print(F(",DUTY="));
  Serial.println(duty_pct);
}

static void print_status_comment(unsigned long p1, unsigned long p2, unsigned long elapsed_ms) {
  Serial.print(F("# STATUS,MODE="));
  Serial.print(current_mode);
  Serial.print(F(",DUTY="));
  Serial.print(duty_pct);
  Serial.print(F(",RPM1="));
  Serial.print(calc_rpm(p1, elapsed_ms));
  Serial.print(F(",PULSES1="));
  Serial.print(p1);
  Serial.print(F(",RPM2="));
  Serial.print(calc_rpm(p2, elapsed_ms));
  Serial.print(F(",PULSES2="));
  Serial.println(p2);
}

static void print_csv_row(unsigned long now_ms, unsigned long p1, unsigned long p2, unsigned long elapsed_ms) {
  Serial.print(now_ms);
  Serial.print(',');
  Serial.print(duty_pct);
  Serial.print(',');
  Serial.print(calc_rpm(p1, elapsed_ms));
  Serial.print(',');
  Serial.print(p1);
  Serial.print(',');
  Serial.print(calc_rpm(p2, elapsed_ms));
  Serial.print(',');
  Serial.println(p2);
}

static bool parse_uint(const char *s, int *out_val) {
  if (!s || !*s) return false;
  for (const char *p = s; *p; p++) {
    if (!isdigit((unsigned char)*p)) return false;
  }
  const long v = atol(s);
  if (v < 0 || v > 100) return false;
  *out_val = (int)v;
  return true;
}

static void apply_duty_auto_mode(int pct) {
  if (pct <= 0) {
    set_fan_state("OFF", DUTY_OFF);
  } else if (pct == DUTY_LOW) {
    set_fan_state("LOW", DUTY_LOW);
  } else if (pct == DUTY_MID) {
    set_fan_state("MID", DUTY_MID);
  } else if (pct == DUTY_HIGH) {
    set_fan_state("HIGH", DUTY_HIGH);
  } else if (pct < 45) {
    set_fan_state("LOW", (uint8_t)pct);
  } else if (pct < 80) {
    set_fan_state("MID", (uint8_t)pct);
  } else {
    set_fan_state("HIGH", (uint8_t)pct);
  }
}

static void handle_command(char *line) {
  while (*line == ' ' || *line == '\t') line++;
  int len = (int)strlen(line);
  while (len > 0 && (line[len - 1] == ' ' || line[len - 1] == '\t')) {
    line[--len] = '\0';
  }
  if (len == 0) return;

  for (int i = 0; i < len; i++) {
    line[i] = (char)toupper((unsigned char)line[i]);
  }

  int val = 0;
  if (strcmp(line, "OFF") == 0 || strcmp(line, "STOP") == 0 || strcmp(line, "S") == 0 || strcmp(line, "0") == 0) {
    set_fan_state("OFF", DUTY_OFF);
    print_ack();
  } else if (strcmp(line, "LOW") == 0 || strcmp(line, "L") == 0) {
    set_fan_state("LOW", DUTY_LOW);
    print_ack();
  } else if (strcmp(line, "MID") == 0 || strcmp(line, "M") == 0) {
    set_fan_state("MID", DUTY_MID);
    print_ack();
  } else if (strcmp(line, "HIGH") == 0 || strcmp(line, "H") == 0) {
    set_fan_state("HIGH", DUTY_HIGH);
    print_ack();
  } else if (strcmp(line, "P") == 0) {
    paused = !paused;
    Serial.println(paused ? F("# 멈춤") : F("# 계속"));
  } else if (strncmp(line, "DUTY:", 5) == 0 && parse_uint(line + 5, &val)) {
    apply_duty_auto_mode(val);
    print_ack();
  } else if (parse_uint(line, &val)) {
    apply_duty_auto_mode(val);
    print_ack();
  } else if (strcmp(line, "?") == 0) {
    help();
  } else if (strcmp(line, "STATUS") == 0) {
    noInterrupts();
    const unsigned long p1 = tach1_pulses;
    const unsigned long p2 = tach2_pulses;
    interrupts();
    print_status_comment(p1, p2, millis() - last_stat_ms);
  } else {
    Serial.print(F("# ERR,UNKNOWN="));
    Serial.println(line);
  }
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, LOW);

  Serial.begin(115200);
  pinMode(PIN_FAN_TACH1, INPUT_PULLUP);
  pinMode(PIN_FAN_TACH2, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_FAN_TACH1), isr_tach1, FALLING);
  attachInterrupt(digitalPinToInterrupt(PIN_FAN_TACH2), isr_tach2, FALLING);

  setup_timer1_25khz();
  last_stat_ms = millis();

  help();
  Serial.println(F("# READY,ARCTIC_P12_PRO_25KHZ,MODE=OFF,DUTY=0"));
  Serial.println(F("time_ms,duty_pct,rpm1,pulses1,rpm2,pulses2"));
}

void loop() {
  while (Serial.available() > 0) {
    const char c = (char)Serial.read();
    if (c == '\r' || c == '\n') {
      cmd_buf[cmd_len] = '\0';
      handle_command(cmd_buf);
      cmd_len = 0;
    } else if (cmd_len < sizeof(cmd_buf) - 1) {
      cmd_buf[cmd_len++] = c;
    }
  }

  const unsigned long now = millis();
  if (now - last_stat_ms >= 500UL) {
    noInterrupts();
    const unsigned long p1 = tach1_pulses;
    const unsigned long p2 = tach2_pulses;
    tach1_pulses = 0;
    tach2_pulses = 0;
    interrupts();

    const unsigned long elapsed = now - last_stat_ms;
    last_stat_ms = now;
    if (!paused) {
      print_csv_row(now, p1, p2, elapsed);
    }
  }
}
