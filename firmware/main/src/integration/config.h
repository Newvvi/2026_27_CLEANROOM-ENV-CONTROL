// 🎯 목적: 메가 본 코드 설정 한 곳 — 기능 스위치 · 핀 · 문 각도 · 시간 · 에어샤워 기본값
// 📍 핀: hardware/pinmap.md (설계 v3.6 · 핀은 v3.5와 같음) · RGB #1은 parts/integration/mega-framework.md 10장 (제안)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
//
// (가정) = 시험 전 값 · 서보 · 초음파 · RGB 시험 스케치(firmware/integration/) 결과로 고쳐요.
// 스위치는 컴파일할 때 -DUSE_WATCHDOG=1 처럼 바꿀 수도 있어요.
#pragma once

// ── 기능 스위치 ──────────────────────────────────────────────
#ifndef USE_MOCK_AIR
#define USE_MOCK_AIR 1   // 1: air 묶음을 가짜 값으로 (G2 전) · 진짜 모듈이 오면 0 + main.ino 모듈 표
#endif
#ifndef USE_MOCK_TH
#define USE_MOCK_TH 1    // 1: th 묶음을 가짜 값으로 (G2 전)
#endif
#ifndef USE_WATCHDOG
#define USE_WATCHDOG 0   // 0: 끔 (기본) · 일부 메가(옛 부트로더 · 호환 보드)는 워치독 리셋 뒤 무한 재시작 (확인 필요)
#endif                   //    → 켜기 전에 firmware/main/README.md "워치독 시험"
#ifndef WDT_SELFTEST
#define WDT_SELFTEST 0   // 1: (USE_WATCHDOG 1일 때만) 켜진 뒤 10초에 일부러 멈춤 → 2초 뒤 hello가 다시 오면 통과
#endif

// ── 버전 ────────────────────────────────────────────────────
#define FW_VERSION "0.1.0"
#define PROTO_VERSION 2    // interface.md v0.2

// ── 통신 (interface.md 1 · 4 · 10장) ─────────────────────────
#define COMM_BAUD 115200
#define COMM_RX_MAX 55             // 파이 → 메가 한 줄 글자 수 (줄 끝 제외) · 56바이트 = 55 + '\n'
#define COMM_TX_MAX 200            // 메가 → 파이 한 줄 최대 (줄 끝 제외) · 넘는 tel은 여러 줄로 나눠요
#define LINK_TIMEOUT_MS 3000UL     // 파이 줄이 이만큼 없으면 link_lost
#define MANUAL_TIMEOUT_MS 600000UL // 마지막 수동 명령 뒤 10분 → 자동
#define DEDUPE_SIZE 8              // 기억하는 최근 id 수
#define TEL_MAX_FIELDS 24          // tel 묶음 하나의 값 개수 최대 (JSON 문서 크기)

// ── 박자 ────────────────────────────────────────────────────
#define TICK_MS 100UL              // 모듈 update · mode · safety · 보내기 박자

// ── 서보 줄 (mega-framework.md 8장) ──────────────────────────
#define SERVO_MAX 8                // 등록할 수 있는 서보 수 (12개 이하 → 모두 Timer5)
#define SERVO_QUEUE 8              // 줄 칸 수

// ── 핀 (hardware/pinmap.md) ──────────────────────────────────
#define PIN_DOOR_OUT 29            // 서보 · 바깥문 (서보가 문을 직접 여닫음 · 12/16 확인)
#define PIN_DOOR_IN 28             // 서보 · 안쪽 자동문
#define PIN_US_TRIG 34             // HC-SR04 TRIG
#define PIN_US_ECHO 35             // HC-SR04 ECHO
#define PIN_LED_R 41               // RGB #1 상태 표시 (제안 · mega-framework.md 10장)
#define PIN_LED_G 42
#define PIN_LED_B 43
#define RGB_COMMON_ANODE 0         // (가정) 0: 공통 음극 (HIGH = 켜짐) · 1: 공통 양극 — rgb-led 시험으로 확인

// ── 문 서보 (가정 · servo 시험 뒤 고침) ───────────────────────
#define DOOR_OUT_CLOSED_DEG 0      // (가정) 바깥문 닫힘 각도
#define DOOR_OUT_OPEN_DEG 90       // (가정) 바깥문 열림 각도
#define DOOR_IN_CLOSED_DEG 0       // (가정) 안쪽 문 닫힘 각도
#define DOOR_IN_OPEN_DEG 90        // (가정) 안쪽 문 열림 각도
#define DOOR_SETTLE_MS 800         // (가정) 움직임 시간 · mega-framework.md 8장 기본

// ── 초음파 · 감지 (가정 · hc-sr04 시험 뒤 고침) ────────────────
#define US_TIMEOUT_US 10000UL      // pulseIn 시간 제한 (10ms ≈ 거리 171cm · 소리는 343m/s로 왕복 343cm)
#define US_CM_PER_US 0.01715f      // 음속 343m/s ÷ 2 (20°C)
#define US_MIN_CM 2.0f             // 이보다 가까우면 무효 (HC-SR04 최소 거리)
#define US_MAX_CM 100.0f           // (가정) 이보다 멀면 무효 (에어샤워실 높이 30cm)
#define US_STABLE_CM 1.0f          // (가정) 최근 5개 값의 폭이 이 안이면 "안정" → 빈 상태 기준 거리 갱신
#define US_BASE_ALPHA 0.02f        // (가정) 기준 거리가 천천히 따라가는 비율 (0.1초마다)
#define SH_LEFT_MS 1000UL          // 나감 = occ 아님이 1초 계속 (interface.md 6장) · 거리 null(NAN)이면 나감으로 치지 않음
#define SH_REBASE_MS 60000UL       // (가정) idle · 두 문 닫힘에서 occ가 이만큼 계속 + 안정 → 지금 거리를 빈 상태 기준으로 다시 잡음
#define SH_PREP_MS 10000UL         // (가정) 문 열기 준비(다른 문 닫힘 → 이 문 열림)의 최대 시간 · 서보 줄 8칸 × 0.8초 + 여유
                                   //    넘으면 seq_timeout (why door) · 수동에서 열어 둔 문 때문에 순서가 멈추지 않게

// ── 에어샤워 목표값 기본 (interface.md 5장 · 가정) ─────────────
#define SH_BLOW_S_DEF 10.0f        // 3~60
#define SH_WAIT_S_DEF 20.0f        // 5~120
#define SH_LEAVE_S_DEF 30.0f       // 5~120
#define SH_OCC_CM_DEF 5.0f         // 2~20

#if DOOR_OUT_OPEN_DEG == DOOR_OUT_CLOSED_DEG || DOOR_IN_OPEN_DEG == DOOR_IN_CLOSED_DEG
#error "문 열림 · 닫힘 각도가 같아요 (config.h)"
#endif
