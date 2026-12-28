// 🎯 목적: 비상 정지 시연 버튼 — 30ms 이어진 값만 믿고, 누르면 비상 정지를 요청
// 📍 핀: D33 (INPUT_PULLUP) · 뗌 HIGH · 누름 LOW (2026-12-28 D36에서 잰 값)
// 👤 담당: integration · 박지원
// 📅 2026-12-28
//
// 정식 비상 정지 장치가 아니에요. 메가 전원과 이 코드가 살아 있어야 듣고, 선이 빠지면 "안 누름"으로 읽혀요.
// 진짜 전원 차단은 멀티탭 전체 스위치예요 (docs/관제와_제어_설계.md 4장).
#include "stop_button.h"

static const char WHY_BUTTON[] = "button";
static bool pressed = false;   // 30ms 이어진 값
static bool last_low = false;  // 방금 읽은 값
static uint32_t since = 0;     // last_low가 바뀐 때

void stop_button_begin() {
  pinMode(PIN_STOP_BTN, INPUT_PULLUP);  // S 선이 빠져도 값이 떠돌지 않게
  pressed = false;
  last_low = false;
  since = millis();
}

void stop_button_poll(uint32_t now) {
  const bool low = digitalRead(PIN_STOP_BTN) == LOW;
  if (low != last_low) {
    last_low = low;
    since = now;
  } else if (low != pressed && ms_passed(now, since, STOP_BTN_MS)) {
    pressed = low;
  }
  if (pressed && mode_get() != MODE_ESTOP) safety_trip(WHY_BUTTON);  // 켜질 때 눌려 있어도 멈춤
}

bool stop_button_can_reset() { return !pressed && !last_low; }
