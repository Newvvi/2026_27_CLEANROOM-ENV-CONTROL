// 🎯 목적: 가짜 air 모듈 (G2 전 임시) — 값 이름 · 기준값 · 흔들림은 pi/common/channels_placeholder.json과 같음 (가정 · cnt03 · cnt05는 안 보냄)
// 📍 핀: 없음 (구동부를 건드리지 않아요 · 서보 D26 · D27 · D38 · D39도 등록하지 않음 → 각도는 air-clean이 정함)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
//
// 에어샤워 팬 값(fan_sh_pct · rpm_sh)은 sh_blow()를 따라가요 → 분사 신호 연결을 화면에서 볼 수 있게 (가정).
// air.* 명령(sp · set)은 받지 않아요 → unknown_k (키는 air-clean이 정함).
#include "config.h"
#if USE_MOCK_AIR
#include "mock_air_clean.h"
#include "ready.h"
#include "air_shower.h"

static uint32_t rng = 0x2545F491UL;

static float noise(float amp) {  // -amp ~ +amp (xorshift32 · 힙 없음)
  rng ^= rng << 13;
  rng ^= rng >> 17;
  rng ^= rng << 5;
  const float u = (float)(rng & 0xFFFFU) / 65535.0f;  // 0~1
  return amp * (2.0f * u - 1.0f);
}

void mock_air_begin() {}
void mock_air_update(uint32_t now) {  // 진짜 air 모듈도 이렇게 넘겨요
  ready_feed(now, 12.0f, 10.0f);
  ready_fans(now, 1150.0f, 1140.0f);
}

void mock_air_tel(JsonObject v) {
  const bool blow = sh_blow();
  v["dp_pa"] = round2(12.0f + noise(0.6f));
  v["fan_ch_pct"] = 55;
  v["fan_sh_pct"] = blow ? 100 : 0;
  v["rpm_ch1"] = (long)(1150.0f + noise(15.0f));
  v["rpm_ch2"] = (long)(1140.0f + noise(15.0f));
  v["rpm_sh"] = blow ? (long)(1150.0f + noise(15.0f)) : 0L;
  v["cnt03"] = (long)(40.0f + noise(5.0f));  // 개/0.1L · 0.3um 이상 (가정)
  v["cnt05"] = (long)(10.0f + noise(2.0f));  // 개/0.1L · 0.5um 이상 → 먼지 경보 기준 (35 · 352)
  v["pm25"] = round2(3.0f + noise(1.0f));
  v["ppd_pct"] = round2(2.5f + noise(0.4f));
  v["gas_in"] = (long)(210.0f + noise(5.0f));
  v["gas_room"] = (long)(170.0f + noise(5.0f));
}

bool mock_air_apply(const Cmd& c, Reply& r) {
  (void)c;
  (void)r;
  return false;
}

void mock_air_safe() {}  // 진짜 air_safe(): P12 Pro ×2(D11)는 정한 출력 그대로. 에어샤워 팬(D12)은 sh_safe()가 끔
bool mock_air_can_reset() { return true; }
#endif
