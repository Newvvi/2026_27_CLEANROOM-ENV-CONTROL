// 🎯 목적: 가짜 air 모듈 (G2 전 임시) — air 묶음을 가짜 값으로 · 진짜 모듈이 오면 USE_MOCK_AIR 0
// 📍 핀: 없음 (진짜 핀은 hardware/pinmap.md · air-clean)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include "framework.h"

void mock_air_begin();
void mock_air_update(uint32_t now);
void mock_air_tel(JsonObject v);
bool mock_air_apply(const Cmd& c, Reply& r);
void mock_air_safe();
bool mock_air_can_reset();
