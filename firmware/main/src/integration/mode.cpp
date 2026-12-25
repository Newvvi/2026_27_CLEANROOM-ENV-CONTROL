// 🎯 목적: 운전 모드 — 자동 · 수동 · 비상 정지 · 수동 10분 → 자동 · 파이 연결 3초 끊김 → 자동
// 📍 핀: 없음
// 👤 담당: integration · 박지원
// 📅 2026-12-17
//
// 비상 정지로 들어가고 나오는 일(모듈 safe · 서보 힘 풀기 · reset)은 safety.cpp가 해요.
#include "mode.h"
#include "air_shower.h"

static Mode cur = MODE_AUTO;  // 켜지면 자동 (안전 상태에서 · 팬 먼저는 ready.cpp)
static uint32_t manual_t0 = 0;

static const char* const MODE_NAME[] = {"auto", "manual", "estop"};
static const char* const MODE_EVT[] = {"to_auto", "to_manual", "to_estop"};

Mode mode_get() { return cur; }
const char* mode_name(Mode m) { return MODE_NAME[m]; }

void mode_set(Mode m, const char* why) {
  if (m == cur) return;
  cur = m;
  if (m == MODE_MANUAL) manual_t0 = millis();
  evt_send("mode", MODE_EVT[m], why);
}

void mode_cmd(const Cmd& c, Reply& r) {
  Mode want;
  if (strcmp(c.vs, "auto") == 0) {
    want = MODE_AUTO;
  } else if (strcmp(c.vs, "manual") == 0) {
    want = MODE_MANUAL;
  } else {
    reply_no(r, WHY_RANGE);
    return;
  }
  if (want == MODE_MANUAL && sh_busy()) {  // 출입 순서 중에는 수동으로 못 감
    reply_no(r, WHY_BUSY);
    return;
  }
  mode_set(want, WHY_CMD);  // 이미 그 모드면 evt 없이 ok
  reply_ok(r);
}

void mode_touch(uint32_t now) { manual_t0 = now; }

void mode_tick(uint32_t now) {
  // manual_t0는 명령을 받을 때의 millis()라서 loop 맨 앞의 now보다 조금 뒤일 수 있어요 → 부호 있는 비교 (ms_passed)
  if (cur == MODE_MANUAL && ms_passed(now, manual_t0, MANUAL_TIMEOUT_MS)) mode_set(MODE_AUTO, WHY_TIMEOUT);
}

void mode_link_lost() {
  if (cur == MODE_MANUAL) mode_set(MODE_AUTO, WHY_LINK);
}
