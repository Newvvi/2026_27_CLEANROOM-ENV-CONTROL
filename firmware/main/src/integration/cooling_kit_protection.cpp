// 🎯 목적: TEC1-12706 보호 — 기준은 config.h KIT_* (계산 값 · 시험 뒤 고침)
// 📍 핀: D3 · D5 · A0 · A1
// 👤 담당: integration · 박지원
// 📅 2026-12-23
//
// 제습 키트의 뜨거운 쪽(큰 방열판)에는 센서가 없어요 → 차가운 쪽 S11로 봐요.
//   큰 팬이 멈추면 뜨거운 쪽 열이 TEC1-12706을 지나 넘어와서 S11이 1분쯤 뒤 따라 올라가요 (계산) → kit_fan_off
//   켜고 끄기를 되풀이하면 꺼진 사이에 S11이 방보다 많이 뜨거워져요 → 이것도 kit_fan_off
//   TEC1-12706이 안 돌면(선 빠짐 · 퓨즈) S11이 안 내려가요 → kit_no_cool
// S11은 방 온도를 따라 움직여요 → 메인 센서 값이 있으면 그 차이로 봐서, 문이 열려 방이 더워진 것과 헷갈리지 않게 해요.
#include "cooling_kit_protection.h"
#include "temp_humid_reference.h"
#include "ready.h"

static const char SRC[] = "th";
static const char* const KIT_EVT[KIT_N] = {"kit_dehum_off", "kit_reheat_off"};
static const char LK_FAN[] = "kit_fan_off";
static const char LK_NOCOOL[] = "kit_no_cool";
static const char LK_HOT[] = "too_hot";
static const char LK_NTC[] = "ntc_bad";

struct KitState {
  uint8_t pwm_pin;
  uint8_t ntc_pin;
  float max_pct;
  float hot_c;
  float want;         // 모듈이 원하는 출력
  float out;          // 지금 출력
  float temp;         // 걸러 낸 온도 · 고장이면 NAN
  const char* lock;   // 잠긴 이유
  bool ntc_bad;       // 지금 값이 끊김 · 붙음
  uint32_t ntc_t;     // 마지막으로 멀쩡했던 때
  uint32_t hot_t;     // 마지막으로 too_hot 아래였던 때
  uint32_t off_t;     // 꺼진 때
  bool stuck_told;
};
static KitState ks[KIT_N] = {
  {PIN_KIT_DEHUM, PIN_NTC_COLD, KIT_DEHUM_MAX_PCT, KIT_COLD_HOT_C, 0, 0, NAN, nullptr, false, 0, 0, 0, false},
  {PIN_KIT_REHEAT, PIN_NTC_HOT, KIT_REHEAT_MAX_PCT, KIT_HOT_HOT_C, 0, 0, NAN, nullptr, false, 0, 0, 0, false},
};

// 제습 쪽만 쓰는 값
static float start_c = NAN;    // 켤 때의 S11
static float low_rel = NAN;    // 켠 뒤 가장 차가웠던 값 (방 온도와의 차이)
static float low_pct = 0;      // 그때의 출력
static bool low_abs = false;   // 방 온도를 몰라서 온도 그대로 잰 값인지
static float slow_pct = 0;     // 출력을 천천히 따라 올라감 (내려갈 때는 바로) → 올린 뒤 차가워질 시간을 줌
static float hold_pct = 0;     // 출력을 천천히 따라 내려감 (올라갈 때는 바로) → 지금 차가움을 만든 출력
static uint32_t watch_t = 0;
static uint32_t back_t = 0;    // 마지막으로 S11이 방보다 많이 뜨겁지 않았던 때
static uint32_t rise_t = 0;    // 마지막으로 "안 올랐던" 때
static uint32_t cool_t = 0;    // 30% 이상으로 켜기 시작한 때 · 충분히 차가웠던 마지막 때
static bool frost = false;
static uint32_t frost_t = 0;

static void put_pct(KitState& k, float pct) {
  if (pct == k.out) return;
  k.out = pct;
  analogWrite(k.pwm_pin, (int)(pct * 2.55f + 0.5f));
}

static float adc_to_c(int adc) {  // Mega 5V → 10kΩ → 핀 → NTC → GND
  const float r = 10000.0f * (float)adc / (1023.0f - (float)adc);
  return 1.0f / (1.0f / 298.15f + log(r / 10000.0f) / NTC_B) - 273.15f;
}

static void read_ntc(KitState& k, uint32_t now) {
  (void)analogRead(k.ntc_pin);  // 채널을 바꾼 첫 값은 버림
  int sum = 0;
  for (uint8_t i = 0; i < 4; i++) sum += analogRead(k.ntc_pin);
  const int adc = sum / 4;
  if (adc <= KIT_NTC_LO || adc >= KIT_NTC_HI) {
    if (ms_passed(now, k.ntc_t, KIT_NTC_MS)) {
      k.ntc_bad = true;
      k.temp = NAN;
    }
    return;
  }
  k.ntc_t = now;
  k.ntc_bad = false;
  const float c = adc_to_c(adc);
  k.temp = isnan(k.temp) ? c : k.temp + (c - k.temp) * 0.2f;  // 0.5초쯤 거름 (PWM 잡음)
}

static void lock_kit(Kit id, const char* why) {
  if (ks[id].lock) return;
  ks[id].lock = why;
  evt_send_v(SRC, KIT_EVT[id], why, ks[id].temp);
}

// 제습: 큰 팬 멈춤 · 안 차가워짐 · 얼음 — 켜져 있는 동안만
static void watch_dehum(uint32_t now, float room, float next_pct) {
  KitState& k = ks[KIT_DEHUM];
  if (isnan(k.temp)) return;
  const bool abs_now = isnan(room);
  const float rel = abs_now ? k.temp : k.temp - room;
  if (abs_now || rel <= KIT_BACK_K) back_t = now;  // 꺼져 있어도 봄: 뜨거운 쪽 열이 넘어와 S11이 방보다 많이 뜨거움
  else if (ms_passed(now, back_t, KIT_BACK_MS)) lock_kit(KIT_DEHUM, LK_FAN);
  if (k.out <= 0.0f && next_pct > 0.0f) {  // 켜는 순간
    start_c = k.temp;
    low_rel = rel;
    low_pct = next_pct;
    low_abs = abs_now;
    slow_pct = hold_pct = next_pct;
    watch_t = now;
    rise_t = now;
    cool_t = now;
    return;
  }
  if (next_pct <= 0.0f) return;
  const float step = (float)(now - watch_t) * 0.001f * KIT_FOLLOW_PCT_S;
  slow_pct = fmin(next_pct, slow_pct + step);
  hold_pct = fmax(next_pct, hold_pct - step);
  watch_t = now;

  if (abs_now != low_abs) {  // 메인 센서가 끊기거나 돌아옴 → 기준을 새로 잡음
    low_abs = abs_now;
    low_rel = rel;
    low_pct = hold_pct;
  }
  if (rel < low_rel) {
    low_rel = rel;
    low_pct = hold_pct;
  } else if (slow_pct > low_pct) {
    low_pct = slow_pct;  // 출력을 올렸으면 더 차가워져야 함 → 봐주는 폭을 없앰
  }
  const float allow = KIT_RISE_K + (low_pct - slow_pct) * KIT_RISE_PER_PCT;
  if (rel <= low_rel + allow) rise_t = now;
  else if (ms_passed(now, rise_t, KIT_RISE_MS)) lock_kit(KIT_DEHUM, LK_FAN);

  float ref = start_c;  // 처음부터 차가웠으면(방금 껐다 켬) 방 온도와 견줌
  if (!isnan(room) && room > ref) ref = room;
  if (next_pct < KIT_NOCOOL_PCT || k.temp <= ref - KIT_NOCOOL_K) cool_t = now;
  else if (ms_passed(now, cool_t, KIT_NOCOOL_MS)) lock_kit(KIT_DEHUM, LK_NOCOOL);
}

static void watch_frost(uint32_t now) {
  const float t = ks[KIT_DEHUM].temp;
  if (isnan(t)) return;
  if (frost) {
    if (t > KIT_THAW_C) {
      frost = false;
      frost_t = now;
      evt_send(SRC, "frost_end");
    }
    return;
  }
  if (t >= KIT_FROST_C) frost_t = now;
  else if (ms_passed(now, frost_t, KIT_FROST_MS)) {
    frost = true;
    evt_send_v(SRC, "frost", nullptr, t);
  }
}

static void watch_stuck(KitState& k, Kit id, uint32_t now, float room) {
  if (k.out > 0.0f || isnan(k.temp)) {
    k.off_t = now;
    k.stuck_told = false;
    return;
  }
  const bool odd = id == KIT_REHEAT ? k.temp > KIT_STUCK_HOT_C : (!isnan(room) && k.temp < room - KIT_STUCK_COLD_K);
  if (!odd) {
    k.stuck_told = false;
  } else if (!k.stuck_told && ms_passed(now, k.off_t, KIT_STUCK_MS)) {  // 껐는데 계속 돎 (AOD4184 모듈이 붙었을 수 있음)
    k.stuck_told = true;
    evt_send_v(SRC, "kit_stuck", id == KIT_REHEAT ? "reheat" : "dehum", k.temp);  // 멀티탭 1번 · 2번 구의 플러그를 뽑아야 해요
  }
}

void kit_begin() {
  for (uint8_t i = 0; i < KIT_N; i++) {
    digitalWrite(ks[i].pwm_pin, LOW);
    pinMode(ks[i].pwm_pin, OUTPUT);
    ks[i].ntc_t = ks[i].hot_t = ks[i].off_t = millis();
  }
  frost_t = back_t = millis();
}

void kit_request(Kit k, float pct) {
  if (k >= KIT_N) return;
  if (isnan(pct) || pct < 0.0f) pct = 0.0f;
  ks[k].want = pct > ks[k].max_pct ? ks[k].max_pct : pct;
}

void kit_tick(uint32_t now) {
  float room;
  float rh;
  const EnvSrc src = env_get(now, &room, &rh);
  const bool allowed = mode_get() != MODE_ESTOP && ready_start_ok() && src != ENV_NONE;  // 팬 먼저 30초 · 온습도 값이 없으면 둘 다 쉼
  for (uint8_t i = 0; i < KIT_N; i++) {
    KitState& k = ks[i];
    read_ntc(k, now);
    if (k.ntc_bad && k.want > 0.0f) lock_kit((Kit)i, LK_NTC);
    if (isnan(k.temp) || k.temp <= k.hot_c) k.hot_t = now;
    else if (ms_passed(now, k.hot_t, KIT_HOT_MS)) lock_kit((Kit)i, LK_HOT);
  }
  watch_frost(now);
  for (uint8_t i = 0; i < KIT_N; i++) {
    KitState& k = ks[i];
    float pct = (allowed && !k.lock && !k.ntc_bad && !isnan(k.temp)) ? k.want : 0.0f;
    if (i == KIT_DEHUM) {
      if (frost) pct = 0.0f;
      watch_dehum(now, room, pct);
      if (k.lock) pct = 0.0f;
    }
    put_pct(k, pct);
    watch_stuck(k, (Kit)i, now, room);
  }
}

bool kit_apply(const Cmd& c, Reply& r) {
  if (c.op != OP_SP || !key_is(c, "th.kit_ok")) return false;
  if (c.v != 1.0f) return reply_no(r, WHY_RANGE);
  for (uint8_t i = 0; i < KIT_N; i++) {  // 아직 뜨겁거나 선이 끊겨 있으면 안 풀어요
    if (ks[i].lock && (ks[i].ntc_bad || isnan(ks[i].temp) || ks[i].temp > ks[i].hot_c - 5.0f)) return reply_no(r, WHY_NOT_READY);
  }
  for (uint8_t i = 0; i < KIT_N; i++) {
    if (!ks[i].lock) continue;
    ks[i].lock = nullptr;
    evt_send(SRC, i == KIT_DEHUM ? "kit_dehum_ok" : "kit_reheat_ok");
  }
  return reply_ok(r);
}

void kit_safe() {
  for (uint8_t i = 0; i < KIT_N; i++) {
    ks[i].want = 0.0f;
    put_pct(ks[i], 0.0f);
  }
}

float kit_out_pct(Kit k) { return k < KIT_N ? ks[k].out : 0.0f; }
float kit_ntc_c(Kit k) { return k < KIT_N ? ks[k].temp : NAN; }
const char* kit_lock_why(Kit k) { return k < KIT_N ? ks[k].lock : nullptr; }
