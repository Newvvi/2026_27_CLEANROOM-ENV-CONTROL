// 🎯 목적: 켜는 순서 — P12 Pro ×2(HEPA 팬) 먼저 30초 → 나머지 시작 → "준비됨"이면 들어가기(enter)를 받음 (나가기는 늘 됨)
// 📍 핀: 없음 (값은 air 모듈이 넘겨 줌)
// 👤 담당: integration · 박지원
// 📅 2026-12-23
#pragma once
#include "framework.h"

void ready_restart(uint32_t now);  // 켜진 뒤 · reset 뒤 → 팬 먼저부터 다시
void ready_tick(uint32_t now);     // 0.1초마다 (모듈 update 다음)

// air 모듈이 넘겨 주는 값 (0.1~1초마다 · 못 읽었으면 NAN)
void ready_feed(uint32_t now, float dp_pa, float dust_n05);  // SDP810 차압(Pa) · PM-G7 0.5um 이상 먼지(개/0.1L)
void ready_fans(uint32_t now, float rpm1, float rpm2);       // P12 Pro ×2 회전수

// 읽는 값
bool ready_start_ok();  // 팬 먼저가 끝남 → 리턴 플랩 · TEC1-12706 ×2 · 가습실 12V 팬을 움직여도 됨 (air · th 모듈도 이걸 봐요)
bool ready_ok();        // 준비됨 = 차압과 먼지가 기준 안에서 이어짐
