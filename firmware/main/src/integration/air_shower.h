// 🎯 목적: 💨 에어샤워 모듈 (sh) — 출입 순서 · 문 두 개 · 초음파 감지 · 분사 요청 (메가_라즈베리파이_메시지_형식.md 5 · 6장)
// 📍 핀: D29 바깥문 서보 · D28 안쪽 문 서보 · D22 · D24 문 닫힘 접점 · D34 TRIG · D35 ECHO (전기/전체_핀맵.md)
// 👤 담당: integration · 박지원
// 📅 2026-12-23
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
bool sh_busy();   // 들어가기 · 나가기 순서가 도는 중 → 수동으로 못 감 (비우기 · 이상 때는 갈 수 있음 · 문을 손보려고)
bool sh_drain();  // 비우기 (drain · 두 문 닫고 확인)
bool sh_fault();  // 출입 이상 (fault) — clear를 기다림
bool sh_doors_shut(); // 두 문이 다 닫혀 멈춤 (접점까지)
bool sh_in_open(); // 안쪽 문이 열려 있거나 움직이는 중 — 플랩을 맡은 모듈이 읽어서 그동안 플랩을 멈춰요
enum Light : uint8_t { LT_WHITE, LT_GREEN, LT_RED, LT_RED_BLINK };  // 카드를 대세요 · 들어가세요 · 기다리세요 · 사람이 확인
Light sh_light_in();   // #2 나가기 (안쪽 문 옆 모형 RC522 바로 위)
Light sh_light_out();  // #3 들어가기 (RC522 #1 바로 위)
bool sh_blow();   // 분사 요청 중 — 팬을 돌리는 모듈(결정 13 · 26)이 읽어서 D12 팬을 돌려요
