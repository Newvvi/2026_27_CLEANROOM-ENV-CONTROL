// 🎯 목적: 안전 감시 — trip · 비상 정지(모든 모듈 safe · 서보 힘 풀기) · reset(can_reset 확인) · 두 문 감시
// 📍 핀: 없음 (문 서보 D29 · D28은 servos 줄의 명령 각도로만 봐요)
// 👤 담당: integration · 박지원
// 📅 2026-12-23
//
// 두 문 동시 열림은 두 번 확인해요 (메가_라즈베리파이_메시지_형식.md 6장):
//  1) sh 모듈 — 열기 전에 다른 문이 "닫힘 + 멈춤"인지 (순서 · 수동 set 모두)
//  2) 여기 — sh 변수와 따로, 서보 줄의 명령 각도로 0.1초마다 확인 → 어긋나면 trip "interlock"
#include "safety.h"
#include "mode.h"
#include "ready.h"
#include "servos.h"

static bool trip_pending = false;
static const char* trip_why = nullptr;

void safety_trip(const char* why) {
  if (mode_get() == MODE_ESTOP || trip_pending) return;
  trip_pending = true;  // 모듈 함수 안에서 모듈 상태를 바꾸지 않게, 그 함수가 끝난 뒤 실행
  trip_why = why ? why : WHY_TRIP;
}

void safety_service() {
  if (!trip_pending) return;
  trip_pending = false;
  if (mode_get() == MODE_ESTOP) return;
  evt_send("safety", "trip", trip_why);
  safety_estop(WHY_TRIP);
}

void safety_estop(const char* why) {
  if (mode_get() == MODE_ESTOP) return;
  mode_set(MODE_ESTOP, why);  // 먼저 모드 → 이 뒤의 servo_request는 거절돼요
  fw_safe_all();              // 각 모듈 구동부 안전 상태 (sh: 분사 끔 · 순서 중단 / kit: TEC1-12706 끔 / air: HEPA 팬은 계속)
  servo_stop_all();           // 줄 비우기 · 모두 detach (문을 손으로 움직일 수 있게)
}

void safety_reset(Reply& r) {
  if (mode_get() != MODE_ESTOP) {
    reply_no(r, WHY_BAD_MODE);
    return;
  }
  if (!fw_can_reset_all()) {
    reply_no(r, WHY_NOT_READY);
    return;
  }
  mode_set(MODE_AUTO, WHY_RESET);
  ready_restart(millis());  // 한꺼번에 켜지지 않게: P12 Pro ×2 먼저 → 30초 뒤 나머지 → 준비됨이면 들어가기
  servo_home_all();  // 등록한 서보를 하나씩 안전 각도로 (문은 닫힘)
  reply_ok(r);
}

// ── 두 문 감시 (서보 줄 기준) ─────────────────────────────────
static uint8_t sid_out = SERVO_NONE;
static uint8_t sid_in = SERVO_NONE;
static bool looked_up = false;

static bool doors_conflict() {
  if (!looked_up) {  // sh_begin이 등록한 뒤 한 번 찾음
    sid_out = servo_find(PIN_DOOR_OUT);
    sid_in = servo_find(PIN_DOOR_IN);
    looked_up = true;
  }
  if (sid_out == SERVO_NONE || sid_in == SERVO_NONE) return false;
  const uint8_t out_deg = servo_cmd_deg(sid_out);
  const uint8_t in_deg = servo_cmd_deg(sid_in);
  const bool out_open = out_deg == DOOR_OUT_OPEN_DEG;
  const bool in_open = in_deg == DOOR_IN_OPEN_DEG;
  const bool out_shut = out_deg == DOOR_OUT_CLOSED_DEG && !servo_moving(sid_out);
  const bool in_shut = in_deg == DOOR_IN_CLOSED_DEG && !servo_moving(sid_in);
  return (out_open && !in_shut) || (in_open && !out_shut);
}

void safety_tick(uint32_t now) {
  (void)now;
  if (mode_get() != MODE_ESTOP && doors_conflict()) safety_trip(WHY_INTERLOCK);
  safety_service();
}
