// 🎯 목적: 가습실 물받이 누수 감지 — 맨 구리선 2가닥이 물에 닿으면 leak
// 📍 핀: 쉴드 A3의 S (한 가닥) · 다른 가닥은 A3의 G (hardware/pinmap.md)
// 👤 담당: integration · 박지원
// 📅 2026-12-23
#pragma once
#include "framework.h"

void leak_begin();
void leak_update(uint32_t now);
bool leak_wet();  // th 모듈이 읽어서 가습실 팬을 끄고 가습실 문을 닫아요 (P12 Pro는 계속 돎)
