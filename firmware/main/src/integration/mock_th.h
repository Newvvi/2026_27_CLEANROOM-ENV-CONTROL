// 🎯 목적: 가짜 th 모듈 (G2 전 임시) — th 묶음을 가짜 값으로 · 진짜 모듈이 오면 USE_MOCK_TH 0
// 📍 핀: 없음 (진짜 핀은 hardware/pinmap.md · temp-humid)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include "framework.h"

void mock_th_begin();
void mock_th_update(uint32_t now);
void mock_th_tel(JsonObject v);
bool mock_th_apply(const Cmd& c, Reply& r);
void mock_th_safe();
bool mock_th_can_reset();
