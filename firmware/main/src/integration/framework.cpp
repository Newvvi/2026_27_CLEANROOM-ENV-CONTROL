// 🎯 목적: 틀 공통 — 모듈 표 · 모듈 차례 호출 · 이유 문자열 · 작은 도우미 · 워치독 리셋 뒤 처리
// 📍 핀: 없음
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#include "framework.h"
#include "safety.h"

const char WHY_BAD_MODE[] = "bad_mode";
const char WHY_ESTOP[] = "estop";
const char WHY_BUSY[] = "busy";
const char WHY_INTERLOCK[] = "interlock";
const char WHY_RANGE[] = "range";
const char WHY_UNKNOWN_K[] = "unknown_k";
const char WHY_UNKNOWN_OP[] = "unknown_op";
const char WHY_NOT_READY[] = "not_ready";

const char WHY_CMD[] = "cmd";
const char WHY_TIMEOUT[] = "timeout";
const char WHY_LINK[] = "link";
const char WHY_TRIP[] = "trip";
const char WHY_RESET[] = "reset";

static const Module* g_mods = nullptr;
static uint8_t g_count = 0;

void fw_begin(const Module* mods, uint8_t count) {
  g_mods = mods;
  g_count = count;
  for (uint8_t i = 0; i < g_count; i++) {
    if (g_mods[i].begin) g_mods[i].begin();
  }
}

uint8_t fw_module_count() { return g_count; }
const Module& fw_module(uint8_t i) { return g_mods[i]; }

void fw_update_all(uint32_t now) {
  for (uint8_t i = 0; i < g_count; i++) {
    if (g_mods[i].update) g_mods[i].update(now);
    safety_service();  // 모듈이 safety_trip을 불렀으면 모듈 밖에서 바로 비상 정지
  }
}

bool fw_apply(const Cmd& c, Reply& r) {
  for (uint8_t i = 0; i < g_count; i++) {
    if (g_mods[i].apply && g_mods[i].apply(c, r)) {
      safety_service();
      return true;
    }
  }
  return false;
}

void fw_safe_all() {
  for (uint8_t i = 0; i < g_count; i++) {
    if (g_mods[i].safe) g_mods[i].safe();
  }
}

bool fw_can_reset_all() {
  for (uint8_t i = 0; i < g_count; i++) {
    if (g_mods[i].can_reset && !g_mods[i].can_reset()) return false;
  }
  return true;
}

float round2(float x) {
  if (isnan(x) || isinf(x) || x > 1.0e6f || x < -1.0e6f) return x;
  const long c = (long)(x * 100.0f + (x < 0.0f ? -0.5f : 0.5f));
  return (float)c / 100.0f;
}

bool key_is(const Cmd& c, const char* key) { return strcmp(c.k, key) == 0; }

// ── 워치독 리셋 뒤 처리 (avr-libc 권장) ─────────────────────────
// 워치독 리셋 뒤에는 워치독이 가장 짧은 시간(15ms)으로 켜진 채 남아요 → 스케치가 시작하자마자 끔.
// 옛 stk500v2 부트로더는 이 상태에서 부트로더 안에서 다시 리셋돼 스케치까지 오지 못해요 (확인 필요 · README 시험).
#if USE_WATCHDOG && defined(__AVR__)
#include <avr/wdt.h>
uint8_t g_mcusr_saved __attribute__((section(".noinit")));
extern "C" void fw_wdt_early_off(void) __attribute__((naked, used, section(".init3")));
extern "C" void fw_wdt_early_off(void) {
  g_mcusr_saved = MCUSR;
  MCUSR = 0;
  wdt_disable();
}
uint8_t fw_reset_flags() { return g_mcusr_saved; }
#else
uint8_t fw_reset_flags() { return 0; }
#endif
