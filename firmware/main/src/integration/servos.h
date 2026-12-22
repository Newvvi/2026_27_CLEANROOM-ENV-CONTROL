// 🎯 목적: 서보 줄 세우기 — 한 번에 1개 · attach → 각도 → settle_ms → detach (firmware/main/README.md 8장)
// 📍 핀: 등록한 서보 핀 (문 D29 · D28 · 다른 파트 서보는 각 모듈이 servo_add)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include "framework.h"

void servo_step(uint32_t now);           // ④ loop마다 · 줄 한 단계
void servo_stop_all();                   // 비상 정지 · 줄 비우기 · 모두 detach
void servo_home_all();                   // reset 뒤 · 등록한 서보를 하나씩 안전 각도로
uint8_t servo_find(uint8_t pin);         // 핀 → id (없으면 SERVO_NONE)
uint8_t servo_cmd_deg(uint8_t id);       // 마지막으로 요청한 각도 (줄에 있는 것 포함)
