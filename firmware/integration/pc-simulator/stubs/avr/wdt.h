// 🎯 목적: pc-simulator용 avr/wdt.h 대역 — USE_WATCHDOG 1로 빌드해도 컴파일되게 (아무것도 안 함)
// 📍 핀: 없음
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#define WDTO_2S 7
#define WDRF 3
#define wdt_enable(x) ((void)(x))
#define wdt_reset() ((void)0)
#define wdt_disable() ((void)0)
