// 🎯 목적: RGB #1 상태 표시 — 보라 켜지는 중 · 초록 자동 대기 · 파랑 출입 순서 · 노랑 수동 · 빨강 깜빡 비상 정지 · 흰색 교대 연결 끊김
// 📍 핀: D41 R · D42 G · D43 B (제안 · firmware/main/README.md 10장) · 디지털 7색 · 핀 하나 20mA 이하 (저항 확인 필요)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#include "status_led.h"
#include "comm.h"
#include "sh.h"

enum : uint8_t { C_OFF = 0, C_R = 1, C_G = 2, C_B = 4 };

static uint8_t shown = 0xFF;

static void show(uint8_t c) {
  if (c == shown) return;
  shown = c;
  const uint8_t on = RGB_COMMON_ANODE ? LOW : HIGH;
  const uint8_t off = RGB_COMMON_ANODE ? HIGH : LOW;
  digitalWrite(PIN_LED_R, (c & C_R) ? on : off);
  digitalWrite(PIN_LED_G, (c & C_G) ? on : off);
  digitalWrite(PIN_LED_B, (c & C_B) ? on : off);
}

void status_led_begin() {
  pinMode(PIN_LED_R, OUTPUT);
  pinMode(PIN_LED_G, OUTPUT);
  pinMode(PIN_LED_B, OUTPUT);
  show(C_R | C_B);  // 보라 = 켜지는 중
}

void status_led_update(uint32_t now) {
  uint8_t c;
  const Mode m = mode_get();
  if (m == MODE_ESTOP) c = (now % 500) < 250 ? C_R : C_OFF;  // 빨강 1초에 2번
  else if (m == MODE_MANUAL) c = C_R | C_G;                  // 노랑
  else if (sh_busy()) c = C_B;                               // 파랑
  else c = C_G;                                              // 초록
  if (!comm_link_up() && (now % 1000) >= 500) c = C_R | C_G | C_B;  // 지금 색 ↔ 흰색 1초에 1번
  show(c);
}
