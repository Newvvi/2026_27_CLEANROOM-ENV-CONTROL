// 🎯 목적: 비상 정지 시연 버튼 — 누르면 safety_trip("button") · 누르고 있는 동안은 reset을 거절
// 📍 핀: 쉴드 D33의 G V S (전기/전체_핀맵.md) · 뗌 HIGH · 누름 LOW
// 👤 담당: integration · 박지원
// 📅 2026-12-28
#pragma once
#include "framework.h"

void stop_button_begin();
void stop_button_poll(uint32_t now);  // loop마다 · 핀을 한 번 읽기만 해서 기다리지 않아요
bool stop_button_can_reset();         // 버튼을 뗀 뒤에만 true
