// 🎯 목적: 안전 감시 — 비상 정지 들어가기 · reset · 두 문 동시 열림 두 번째 확인 (firmware/main/README.md 7장)
// 📍 핀: 없음 (문 서보 핀은 config.h)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include "framework.h"

void safety_estop(const char* why);   // 비상 정지 (why: cmd · trip) · 이미 비상 정지면 아무것도 안 함
void safety_reset(Reply& r);          // op reset · 모든 모듈 can_reset이면 자동으로 + 서보를 하나씩 안전 각도로
void safety_service();                // 미뤄 둔 safety_trip 실행 (모듈 함수가 끝난 뒤 틀이 부름)
void safety_tick(uint32_t now);       // ③ 두 문 감시 + safety_service
