// 🎯 목적: 켜는 순서와 "준비됨" 판단 — 조건은 docs/관제와_제어_설계.md 4 · 5장 · 숫자는 config.h
// 📍 핀: 없음
// 👤 담당: integration · 박지원
// 📅 2026-12-23
//
// 팬 먼저: 켜진 뒤 · reset 뒤 30초 + P12 Pro ×2 회전수가 정상 → start_ok (회전수가 안 나오면 기다리고 fan_bad만 알림)
// 준비됨: 차압 10Pa 이상 + 0.5um 먼지 35개/0.1L 아래가 30초 이어짐 · 10초 이어서 깨지면 풀림
//         문이 열린 동안과 닫힌 뒤 15초는 세지 않아요 (문을 열면 차압이 잠깐 떨어지는 것이 당연해서)
#include "ready.h"
#include "air_shower.h"

static const char SRC[] = "ready";

static uint32_t t_restart = 0;
static bool started = false;
static bool fan_told = false;
static float rpm_low = NAN;     // 두 팬 가운데 낮은 회전수
static uint32_t rpm_t = 0;

static bool fed = false;
static bool good = false;       // 마지막으로 받은 값이 기준 안
static uint32_t fed_t = 0;
static bool ok = false;         // 준비됨
static uint32_t acc_ms = 0;     // 지금 판단과 다른 값이 이어진 시간
static uint32_t last_t = 0;
static uint32_t open_t = 0;     // 문이 닫혀 있지 않던 마지막 때

void ready_restart(uint32_t now) {
  t_restart = now;
  started = false;
  fan_told = false;
  ok = false;
  acc_ms = 0;
  last_t = now;
  open_t = now;
}

void ready_feed(uint32_t now, float dp_pa, float dust_n05) {
  good = !isnan(dp_pa) && !isnan(dust_n05) && dp_pa >= READY_DP_PA && dust_n05 < READY_DUST_N;
  fed = true;
  fed_t = now;
}

void ready_fans(uint32_t now, float rpm1, float rpm2) {
  rpm_low = (isnan(rpm1) || isnan(rpm2)) ? NAN : (rpm1 < rpm2 ? rpm1 : rpm2);
  rpm_t = now;
}

static void set_ok(bool v) {
  acc_ms = 0;
  if (ok == v) return;
  ok = v;
  evt_send(SRC, v ? "ready" : "not_ready");
}

void ready_tick(uint32_t now) {
  const uint32_t dt = now - last_t;
  last_t = now;

  if (!started && ms_passed(now, t_restart, FAN_FIRST_MS)) {
    if (!isnan(rpm_low) && rpm_low >= FAN_RPM_MIN && !ms_passed(now, rpm_t, READY_STALE_MS)) {
      started = true;
      evt_send(SRC, "start_ok");
    } else if (!fan_told) {
      fan_told = true;
      evt_send_v(SRC, "fan_bad", nullptr, rpm_low);  // P12 Pro ×2 가운데 하나가 안 돎 → 나머지를 시작하지 않음
    }
  }

  if (!fed || ms_passed(now, fed_t, READY_STALE_MS)) {  // 값이 안 옴 → 바로 준비 중
    set_ok(false);
    return;
  }
  if (!sh_doors_shut()) open_t = now;
  if (!ms_passed(now, open_t, READY_DOOR_MS)) return;  // 세지 않음 (멈춤)
  if (good == ok) {
    acc_ms = 0;
    return;
  }
  acc_ms += dt;
  if (acc_ms >= (good ? READY_HOLD_MS : READY_LOST_MS)) set_ok(good);
}

bool ready_start_ok() { return started; }
bool ready_ok() { return ok; }
