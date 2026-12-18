// 🎯 목적: 💨 에어샤워 모듈 (sh) — 출입 순서 · 문 두 개 · 초음파 감지 · 분사 요청 (interface.md 5 · 6장)
// 📍 핀: D29 바깥문 서보 · D28 안쪽 문 서보 · D34 TRIG · D35 ECHO (hardware/pinmap.md)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include "framework.h"

// 모듈 약속 6개
void sh_begin();
void sh_update(uint32_t now);
void sh_tel(JsonObject v);
bool sh_apply(const Cmd& c, Reply& r);
void sh_safe();
bool sh_can_reset();

// 다른 곳에서 읽는 값
bool sh_busy();   // 출입 순서가 도는 중 (phase != idle)
bool sh_blow();   // 분사 요청 중 — 팬을 돌리는 모듈(결정 13 · 26)이 읽어서 D12 팬을 돌려요
