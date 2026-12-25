// 🎯 목적: RGB #1 상태 표시 (firmware/main/README.md 10장). 문 위 안내는 door_lcd
//   #1: 보라 켜지는 중 · 초록 1초에 1번 깜빡 준비 중 · 초록 준비됨 · 파랑 출입 순서 · 노랑 수동 · 빨강 깜빡 비상 정지 · 빨강 켜짐 출입 이상(fault) · 흰색 교대 연결 끊김
// 📍 핀: #1 D41 R · D42 G · D43 B · 디지털 7색 · 핀 하나 20mA 이하 (저항 확인 필요)
// 👤 담당: integration · 박지원
// 📅 2026-12-24
#include "status_led.h"
#include "communication.h"
#include "ready.h"
#include "air_shower.h"

enum : uint8_t { C_OFF = 0, C_R = 1, C_G = 2, C_B = 4 };

struct Led {
  uint8_t r;
  uint8_t g;
  uint8_t b;
  uint8_t shown;
};
static Led led1 = {PIN_LED_R, PIN_LED_G, PIN_LED_B, 0xFF};

static void show(Led& l, uint8_t c) {
  if (c == l.shown) return;
  l.shown = c;
  const uint8_t on = RGB_COMMON_ANODE ? LOW : HIGH;
  const uint8_t off = RGB_COMMON_ANODE ? HIGH : LOW;
  digitalWrite(l.r, (c & C_R) ? on : off);
  digitalWrite(l.g, (c & C_G) ? on : off);
  digitalWrite(l.b, (c & C_B) ? on : off);
}

static void led_begin(Led& l) {
  pinMode(l.r, OUTPUT);
  pinMode(l.g, OUTPUT);
  pinMode(l.b, OUTPUT);
}

void status_led_begin() {
  led_begin(led1);
  show(led1, C_R | C_B);  // 보라 = 켜지는 중
}

void status_led_update(uint32_t now) {
  uint8_t c;
  const Mode m = mode_get();
  if (m == MODE_ESTOP) c = (now % 500) < 250 ? C_R : C_OFF;            // 빨강 1초에 2번
  else if (m == MODE_MANUAL) c = C_R | C_G;                            // 노랑
  else if (sh_fault()) c = C_R;                                        // 빨강 (계속)
  else if (sh_busy() || sh_drain()) c = C_B;                           // 파랑
  else if (!ready_ok()) c = (now % 1000) < 500 ? C_G : C_OFF;          // 초록 1초에 1번 = 준비 중
  else c = C_G;                                                        // 초록 = 준비됨
  if (!comm_link_up() && (now % 1000) >= 500) c = C_R | C_G | C_B;     // 지금 색 ↔ 흰색 1초에 1번
  show(led1, c);
}
