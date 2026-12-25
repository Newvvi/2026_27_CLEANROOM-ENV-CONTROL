// 🎯 목적: 온습도 기준값 — 파이가 env 줄로 보낸 메인 센서(S1 AHT20+BMP280) 값 · 끊기면 S2 DHT11 + 배운 차이
// 📍 핀: 없음 (S1은 파이 I2C · S2 값은 th 모듈이 넘겨 줌)
// 👤 담당: integration · 박지원
// 📅 2026-12-23
#pragma once
#include "framework.h"

enum EnvSrc : uint8_t { ENV_NONE, ENV_MAIN, ENV_BACKUP };

bool env_from_pi(uint32_t now, float t_c, float rh);        // communication이 부름 · 말이 안 되는 값이면 false
void env_set_backup(uint32_t now, float t_c, float rh);     // th 모듈이 S2 DHT11을 읽을 때마다 부름
EnvSrc env_get(uint32_t now, float* t_c, float* rh);        // 제어에 쓸 값 · ENV_NONE이면 NAN → 가습 · 제습 · 재가열을 꺼요
void env_tick(uint32_t now);                                // main.ino가 0.1초마다 · 값의 출처가 바뀌면 evt env_src
