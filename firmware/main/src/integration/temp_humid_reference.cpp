// 🎯 목적: 온습도 기준값 고르기 — 메인(10초 안) → S2 + 배운 차이 → 없음
// 📍 핀: 없음
// 👤 담당: integration · 박지원
// 📅 2026-12-23
//
// 메인 값이 오는 동안 "메인 − S2" 차이를 천천히 배워 둬요 → 파이가 멈춰도 S2 값이 갑자기 튀지 않게.
#include "temp_humid_reference.h"

struct Pair {
  float t;
  float h;
  uint32_t at;
  bool has;
};
static Pair main_v = {NAN, NAN, 0, false};
static Pair back_v = {NAN, NAN, 0, false};
static float off_temp = 0.0f;
static float off_hum = 0.0f;
static bool learned = false;
static uint8_t told = 0xFF;

static bool sane(float t, float h) { return t > -40.0f && t < 85.0f && h >= 0.0f && h <= 100.0f; }  // NAN이면 false
static bool fresh(const Pair& p, uint32_t now) { return p.has && !ms_passed(now, p.at, ENV_STALE_MS); }

bool env_from_pi(uint32_t now, float t_c, float rh) {
  if (!sane(t_c, rh)) return false;
  main_v.t = t_c;
  main_v.h = rh;
  main_v.at = now;
  main_v.has = true;
  if (fresh(back_v, now)) {
    const float dt = t_c - back_v.t;
    const float dh = rh - back_v.h;
    if (!learned) {
      off_temp = dt;
      off_hum = dh;
      learned = true;
    } else {
      off_temp += (dt - off_temp) * ENV_LEARN_ALPHA;
      off_hum += (dh - off_hum) * ENV_LEARN_ALPHA;
    }
  }
  return true;
}

void env_set_backup(uint32_t now, float t_c, float rh) {
  if (!sane(t_c, rh)) return;  // DHT11을 못 읽은 때 → 앞의 값이 10초 뒤 낡음
  back_v.t = t_c;
  back_v.h = rh;
  back_v.at = now;
  back_v.has = true;
}

EnvSrc env_get(uint32_t now, float* t_c, float* rh) {
  if (fresh(main_v, now)) {
    *t_c = main_v.t;
    *rh = main_v.h;
    return ENV_MAIN;
  }
  if (fresh(back_v, now)) {
    *t_c = back_v.t + off_temp;
    float h = back_v.h + off_hum;
    *rh = h < 0.0f ? 0.0f : (h > 100.0f ? 100.0f : h);
    return ENV_BACKUP;
  }
  *t_c = NAN;
  *rh = NAN;
  return ENV_NONE;
}

void env_tick(uint32_t now) {
  static const char* const NAME[] = {"none", "main", "backup"};
  float t;
  float h;
  const EnvSrc s = env_get(now, &t, &h);
  if (told == 0xFF) {  // 켜진 뒤 처음: 값이 오면 그때 알림
    if (s == ENV_NONE) return;
  } else if (told == (uint8_t)s) {
    return;
  }
  told = (uint8_t)s;
  evt_send("th", "env_src", NAME[s]);
}
