// 🎯 목적: TEC1-12706 보호 — D3(제습) · D5(재가열)를 이 파일만 써요 · NTC S11 · S12로 과열 · 얼음 · 팬 멈춤을 보고 끔
// 📍 핀: D3 · D5 → AOD4184 모듈 PWM (TEC1-12706의 − 쪽만 끊음) · A0 S11 · A1 S12 (hardware/pinmap.md)
// 👤 담당: integration · 박지원 (목표 출력은 temp-humid가 kit_request로)
// 📅 2026-12-23
//
// JK-A-CH1 키트의 팬은 AOD4184 모듈을 지나지 않아서 늘 돌아요 → 여기서 끄는 것은 TEC1-12706뿐이에요.
// 한 키트가 꺼져도 다른 키트와 P12 Pro는 계속 돌아요 (비상 정지가 아님). 다시 켜기: sp th.kit_ok 1
#pragma once
#include "framework.h"

enum Kit : uint8_t { KIT_DEHUM, KIT_REHEAT, KIT_N };

void kit_begin();
void kit_tick(uint32_t now);                 // 0.1초마다 (모듈 표에서 th 다음 줄)
bool kit_apply(const Cmd& c, Reply& r);      // sp th.kit_ok 1 → 잠근 키트 풀기
void kit_safe();                             // 정지 요청 → 둘 다 바로 끔

// temp-humid 모듈이 쓰는 함수
void kit_request(Kit k, float pct);          // 원하는 출력 0~100 (제습 80 · 재가열 30에서 자름)
float kit_out_pct(Kit k);                    // 지금 나가는 출력 (tel pel_dehum_pct · pel_reheat_pct)
float kit_ntc_c(Kit k);                      // S11 · S12 온도 (tel ntc_cold_c · ntc_hot_c) · 고장이면 NAN
const char* kit_lock_why(Kit k);             // 잠긴 이유 · 안 잠겼으면 nullptr
