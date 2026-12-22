// 🎯 목적: 가짜 th 모듈 (G2 전 임시) — 값 이름 · 기준값 · 흔들림은 pi/common/channels_placeholder.json과 같음 (가정)
// 📍 핀: 없음 (구동부를 건드리지 않아요 · 서보 D30도 등록하지 않음 → 각도는 temp-humid가 정함)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
//
// th.*_main(AHT20+BMP280)은 실제로는 파이가 읽는 값이에요. 화면을 미리 보려고 여기서 같이 보내요 (설계 v4.1).
// 값 14개 → 한 줄이 200바이트를 넘어서 틀이 tel을 두 줄로 나눠 보내요 (같은 ms · src · 파이는 값 이름별로 합침).
// th.* 명령(sp · set)은 받지 않아요 → unknown_k (키는 temp-humid가 정함).
#include "config.h"
#if USE_MOCK_TH
#include "mock_th.h"

static uint32_t rng = 0x9E3779B9UL;

static float noise(float amp) {  // -amp ~ +amp (xorshift32 · 힙 없음)
  rng ^= rng << 13;
  rng ^= rng >> 17;
  rng ^= rng << 5;
  const float u = (float)(rng & 0xFFFFU) / 65535.0f;
  return amp * (2.0f * u - 1.0f);
}

void mock_th_begin() {}
void mock_th_update(uint32_t now) { (void)now; }

void mock_th_tel(JsonObject v) {
  v["t_main"] = round2(23.0f + noise(0.1f));
  v["rh_main"] = round2(45.0f + noise(0.5f));
  v["p_main"] = round2(1013.0f + noise(0.1f));
  v["t_work"] = round2(23.2f + noise(0.2f));
  v["rh_work"] = round2(46.0f + noise(1.0f));
  v["t_sup"] = round2(23.4f + noise(0.2f));
  v["rh_sup"] = round2(46.0f + noise(1.0f));
  v["t_out"] = round2(24.0f + noise(0.3f));
  v["rh_out"] = round2(40.0f + noise(1.5f));
  v["pel_dehum_pct"] = 0;
  v["pel_reheat_pct"] = 0;
  v["hum_fan"] = false;
  v["ntc_cold_c"] = round2(15.0f + noise(0.2f));
  v["ntc_hot_c"] = round2(30.0f + noise(0.2f));
}

bool mock_th_apply(const Cmd& c, Reply& r) {
  (void)c;
  (void)r;
  return false;
}

void mock_th_safe() {}
bool mock_th_can_reset() { return true; }
#endif
