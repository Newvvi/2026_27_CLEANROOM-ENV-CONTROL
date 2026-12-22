// 🎯 목적: 누수 감지 — 1초에 한 번, 1ms만 풀업을 켜고 읽음 (늘 켜 두면 구리선이 전기로 빨리 삭아요)
// 📍 핀: A3 · 마르면 1023 근처 · 물이 두 선을 이으면 내려감
// 👤 담당: integration · 박지원
// 📅 2026-12-23
#include "leak.h"

static bool wet = false;
static uint8_t n_wet = 0;
static uint8_t n_dry = 0;
static uint32_t next_t = 0;

void leak_begin() { pinMode(PIN_LEAK, INPUT); }

void leak_update(uint32_t now) {
  if ((int32_t)(now - next_t) < 0) return;
  next_t = now + 1000UL;
  pinMode(PIN_LEAK, INPUT_PULLUP);
  delayMicroseconds(1000);  // 선 1.3m가 차는 데 0.1ms도 안 걸려요
  (void)analogRead(PIN_LEAK);  // 앞 채널의 값이 남아 있을 수 있어서 첫 값은 버림
  const int adc = analogRead(PIN_LEAK);
  pinMode(PIN_LEAK, INPUT);
  n_wet = adc < LEAK_WET_ADC ? (uint8_t)(n_wet < 255 ? n_wet + 1 : 255) : 0;
  n_dry = adc > LEAK_DRY_ADC ? (uint8_t)(n_dry < 255 ? n_dry + 1 : 255) : 0;
  if (!wet && n_wet >= 2) {
    wet = true;
    evt_send_v("th", "leak", nullptr, (float)adc);
  } else if (wet && n_dry >= 10) {
    wet = false;
    evt_send("th", "leak_ok");
  }
}

bool leak_wet() { return wet; }
