// 🎯 목적: RGB #1 상태 표시 — 모드 · 출입 순서 · 파이 연결 (firmware/main/README.md 10장)
// 📍 핀: D41 R · D42 G · D43 B (제안 · config.h)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include "framework.h"

void status_led_begin();            // 보라 = 켜지는 중 (hello 전)
void status_led_update(uint32_t now);
