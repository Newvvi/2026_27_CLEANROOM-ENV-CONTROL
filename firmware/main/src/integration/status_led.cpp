// 🎯 목적: RGB #1 상태 표시 · #2 #3 문 위 안내등 (firmware/main/README.md 10장 · parts/integration/air-shower.md 3장)
//   #1: 보라 켜지는 중 · 초록 1초에 1번 깜빡 준비 중 · 초록 준비됨 · 파랑 출입 순서 · 노랑 수동 · 빨강 깜빡 비상 정지 · 빨강 켜짐 출입 이상(fault) · 흰색 교대 연결 끊김
//   #2 · #3: 흰색 카드를 대세요 · 초록 들어가세요 · 빨강 기다리세요 · 빨강 깜빡 사람이 확인
// 📍 핀: #1 D41 R · D42 G · D43 B · #2 D47 · D48 · D49 · #3 D31 · D32 · D33 · 디지털 7색 · 핀 하나 20mA 이하 (저항 확인 필요)
// 👤 담당: integration · 박지원
// 📅 2026-12-23
#include "status_led.h"
#include "comm.h"
#include "ready.h"
#include "sh.h"

enum : uint8_t { C_OFF = 0, C_R = 1, C_G = 2, C_B = 4 };

struct Led {
  uint8_t r;
  uint8_t g;
  uint8_t b;
  uint8_t shown;
};
static Led led1 = {PIN_LED_R, PIN_LED_G, PIN_LED_B, 0xFF};
static Led led2 = {PIN_LED2_R, PIN_LED2_G, PIN_LED2_B, 0xFF};
static Led led3 = {PIN_LED3_R, PIN_LED3_G, PIN_LED3_B, 0xFF};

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

static uint8_t light_color(Light x, uint32_t now) {
  if (x == LT_WHITE) return C_R | C_G | C_B;
  if (x == LT_GREEN) return C_G;
  if (x == LT_RED) return C_R;
  return (now % 500) < 250 ? C_R : C_OFF;  // 1초에 2번
}

void status_led_begin() {
  led_begin(led1);
  led_begin(led2);
  led_begin(led3);
  show(led1, C_R | C_B);  // 보라 = 켜지는 중
  show(led2, C_R);        // 켜지는 동안 기다리세요
  show(led3, C_R);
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
  show(led2, light_color(sh_light_in(), now));
  show(led3, light_color(sh_light_out(), now));
}
