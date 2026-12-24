// 🎯 목적: LCD1602 #2 #3 — 문 위에 출입 안내 단어 (parts/integration/air-shower.md 3장)
// 📍 핀: #2 안쪽 문 위 D47 SDA · D48 SCL · #3 바깥문 위 D31 SDA · D32 SCL (제안 · config.h)
// 👤 담당: integration · 박지원
// 📅 2026-12-24
#pragma once
#include "framework.h"

void door_lcd_begin();               // 핀만 놓아 둠 (LCD 찾기와 준비는 update가 조금씩)
void door_lcd_update(uint32_t now);  // loop마다. 한 번에 LCD 1개에 글자 1개까지 (약 2ms · 계산)
bool door_lcd_ok(uint8_t i);         // i = 0 안쪽 문 · 1 바깥문. 대답하고 준비가 끝났으면 true
