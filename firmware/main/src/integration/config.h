// 🎯 목적: 메가 본 코드 설정 한 곳 — 기능 스위치 · 핀 · 문 각도 · 시간 · 에어샤워 기본값 · 키트 보호 기준
// 📍 핀: 전기/전체_핀맵.md · RGB #1은 firmware/main/README.md 10장
// 👤 담당: integration · 박지원
// 📅 2026-12-23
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
#ifndef USE_KIT_GUARD
#define USE_KIT_GUARD (!USE_MOCK_TH)  // 1: D3 · D5(TEC1-12706)를 kit_guard가 맡음 · 진짜 th 모듈이 오면 저절로 1
#endif
#ifndef USE_LEAK
#define USE_LEAK 1       // 1: A3 누수 감지선을 봄 (선이 없으면 늘 "마름")
#endif
#ifndef USE_WATCHDOG
#define USE_WATCHDOG 0   // 0: 끔 (기본) · 일부 메가(옛 부트로더 · 호환 보드)는 워치독 리셋 뒤 무한 재시작 (확인 필요)
#endif                   //    → 켜기 전에 firmware/main/README.md "워치독 시험" · USE_KIT_GUARD 1이면 꼭 1이어야 해요 (아래 #error)
#ifndef WDT_SELFTEST
#define WDT_SELFTEST 0   // 1: (USE_WATCHDOG 1일 때만) 켜진 뒤 10초에 일부러 멈춤 → 2초 뒤 hello가 다시 오면 통과
#endif

// ── 버전 ────────────────────────────────────────────────────
#define FW_VERSION "0.3.5"
#define PROTO_VERSION 2    // 메가_라즈베리파이_메시지_형식.md v0.3 (줄 모양은 v0.2와 같아서 2 그대로)

// ── 통신 (메가_라즈베리파이_메시지_형식.md 1 · 4 · 10장) ─────────────────────────
#define COMM_BAUD 115200
#define COMM_RX_MAX 55             // 파이 → 메가 한 줄 글자 수 (줄 끝 제외) · 56바이트 = 55 + '\n'
#define COMM_TX_MAX 200            // 메가 → 파이 한 줄 최대 (줄 끝 제외) · 넘는 tel은 여러 줄로 나눠요
#define COMM_TX_QUEUE 512          // 내보내기 전에 쌓아 두는 바이트 (2의 거듭제곱) · 꽉 차면 버리지 않고 기다림
#define LINK_TIMEOUT_MS 3000UL     // 파이 줄이 이만큼 없으면 link_lost
#define MANUAL_TIMEOUT_MS 600000UL // 마지막 수동 명령 뒤 10분 → 자동
#define DEDUPE_SIZE 8              // 기억하는 최근 id 수
#define TEL_MAX_FIELDS 24          // tel 묶음 하나의 값 개수 최대 (JSON 문서 크기)

// ── 박자 ────────────────────────────────────────────────────
#define TICK_MS 100UL              // 모듈 update · mode · safety · 보내기 박자

// ── 서보 줄 (firmware/main/README.md 8장) ──────────────────────────
#define SERVO_MAX 8                // 등록할 수 있는 서보 수 (12개 이하 → 모두 Timer5)
#define SERVO_QUEUE 8              // 줄 칸 수

// ── 핀 (전기/전체_핀맵.md) ──────────────────────────────────
#define PIN_DOOR_OUT 29            // 서보 SF006C · 바깥문 (서보가 문을 직접 여닫음 · 12/16 확인)
#define PIN_DOOR_IN 28             // 서보 SF006C · 안쪽 자동문
#define PIN_DC_OUT 22              // 문 닫힘 접점 · 바깥문 (은박지 2조각 · INPUT_PULLUP · LOW = 닫힘)
#define PIN_DC_IN 24               // 문 닫힘 접점 · 안쪽 문
#define PIN_US_TRIG 34             // HC-SR04 TRIG
#define PIN_US_ECHO 35             // HC-SR04 ECHO
#define PIN_KIT_DEHUM 3            // 제습 TEC1-12706 → AOD4184 모듈 PWM (Timer3 · 490Hz)
#define PIN_KIT_REHEAT 5           // 재가열 TEC1-12706 → AOD4184 모듈 PWM (Timer3 · 490Hz)
#define PIN_NTC_COLD A0            // S11 · 제습 키트 작은 방열판 (차가운 쪽)
#define PIN_NTC_HOT A1             // S12 · 재가열 키트 큰 방열판 (뜨거운 쪽)
#define PIN_LEAK A3                // 누수 감지선 (맨 구리선 2가닥)
#define PIN_STOP_BTN 33            // 비상 정지 시연 버튼 (YFROBOT 빨간 버튼 · 쉴드 D33의 G V S · 누르면 LOW)
#define PIN_LED_R 41               // RGB #1 상태 표시 (제안 · firmware/main/README.md 10장)
#define PIN_LED_G 42
#define PIN_LED_B 43
#define PIN_LCD_IN_SDA 47          // LCD1602 #2 나가기 (안쪽 문 옆 모형 RC522 바로 위 · 파트/통합관제/에어샤워실.md 3장)
#define PIN_LCD_IN_SCL 48
#define PIN_LCD_OUT_SDA 31         // LCD1602 #3 들어가기 (RC522 #1 바로 위)
#define PIN_LCD_OUT_SCL 32
#define LCD_ADDR_A 0x27            // I2C 백팩 주소: PCF8574T는 보통 0x27 · PCF8574AT는 0x3F → 둘 다 찾아봄
#define LCD_ADDR_B 0x3F
#define LCD_BOOT_MS 100            // 전원이 들어온 뒤 LCD를 처음 부르기까지
#define LCD_RETRY_MS 1000          // 대답이 없을 때 다시 부르는 간격 · 다 쓴 뒤 살아 있는지 보는 간격
#define RGB_COMMON_ANODE 0         // (가정) 0: 공통 음극 (HIGH = 켜짐) · 1: 공통 양극 — rgb-led 시험으로 확인

// ── 비상 정지 시연 버튼 (stop_button) ─────────────────────────
#define STOP_BTN_MS 30UL           // LOW가 이만큼 이어지면 눌림 · HIGH가 이만큼 이어지면 뗌 (접점이 튀는 것과 잡음을 거름)

// ── 문 서보 (가정 · servo 시험 뒤 고침) ───────────────────────
#define DOOR_OUT_CLOSED_DEG 0      // (가정) 바깥문 닫힘 각도
#define DOOR_OUT_OPEN_DEG 90       // (가정) 바깥문 열림 각도
#define DOOR_IN_CLOSED_DEG 0       // (가정) 안쪽 문 닫힘 각도
#define DOOR_IN_OPEN_DEG 90        // (가정) 안쪽 문 열림 각도
#define DOOR_SETTLE_MS 800         // (가정) 움직임 시간 · firmware/main/README.md 8장 기본

// ── 문 닫힘 접점 (가정) ───────────────────────────────────────
#define DOOR_CONTACT_DEF 1         // sh.dc 기본: 1 접점을 봄 · 0 안 봄 (접점을 아직 안 달았거나 고장 났을 때)
#define DOOR_AJAR_MS 1000UL        // 닫으라고 했는데 접점이 이만큼 안 이어지면 다시 밀어 봄
#define DOOR_PUSH_MAX 2            // 다시 밀어 보는 횟수 → 그래도 안 되면 door_jam

// ── 초음파 · 감지 (가정 · hc-sr04 시험 뒤 고침) ────────────────
#define US_TIMEOUT_US 10000UL      // pulseIn 시간 제한 (10ms ≈ 거리 171cm · 소리는 343m/s로 왕복 343cm)
#define US_CM_PER_US 0.01715f      // 음속 343m/s ÷ 2 (20°C)
#define US_MIN_CM 2.0f             // 이보다 가까우면 무효 (HC-SR04 최소 거리)
#define US_MAX_CM 100.0f           // (가정) 이보다 멀면 무효 (빈 에어샤워실은 약 18cm · 계산)
#define US_STABLE_CM 1.0f          // (가정) 최근 5개 값의 폭이 이 안이면 "안정" → 빈 상태 기준 거리 갱신
#define US_BASE_ALPHA 0.02f        // (가정) 기준 거리가 천천히 따라가는 비율 (0.1초마다)
#define SH_LEFT_MS 1000UL          // 나감 = occ 아님이 1초 계속 (메가_라즈베리파이_메시지_형식.md 6장) · 거리 null(NAN)이면 나감으로 치지 않음
#ifndef US_EMPTY_CM
#define US_EMPTY_CM 0.0f           // 빈 방 거리를 재 두면 그 값 (cm) · 0이면 켜진 뒤 처음 안정된 값을 빈 방으로 봄
#endif                             //    0일 때는 켜기 전에 에어샤워실이 비었는지 눈으로 봐요
#define US_DEAD_MS 3000UL          // 거리 값이 이만큼 없으면 sensor_fault
#define US_OK_MS 1000UL            // 거리 값이 이만큼 이어지면 sensor_ok
#define US_SETTLE_MS 500UL         // 문이 멈춘 뒤 이만큼은 감지를 바꾸지 않음 (움직이는 문이 거리 값을 흔듦 · 값 5개)
#define US_RISE_MS 2000UL          // 더 먼 값이 이만큼 안정돼야 빈 방 거리를 올림 (튄 값 하나로 안 올림)
#define SH_OCC_IDLE_MS 2000UL      // 대기 중 감지가 이만큼 이어지면 drain (바깥문을 열어 내보냄)

// ── 에어샤워 목표값 기본 (메가_라즈베리파이_메시지_형식.md 5장 · 가정) ─────────────
#define SH_BLOW_S_DEF 10.0f        // 3~60
#define SH_WAIT_S_DEF 20.0f        // 5~120
#define SH_LEAVE_S_DEF 30.0f       // 5~120
#define SH_OCC_CM_DEF 5.0f         // 2~20
#define SH_ILK_S_DEF 1.5f          // 0.5~10 · 문이 닫힌 뒤 다른 문을 열기까지
#define SH_PURGE_S_DEF 3.0f        // 0~30 · 분사가 끝난 뒤 먼지가 빠지는 시간

// ── 켜는 순서 · 준비됨 (docs/관제와_제어_설계.md 4 · 5장 · 시작 값) ──────
#ifndef READY_FAST
#define READY_FAST USE_MOCK_AIR    // 1: 기다리지 않고 바로 (가짜 air일 때 · 시험 벡터) · 0: 아래 시간대로
#endif
#define FAN_FIRST_MS (READY_FAST ? 0UL : 30000UL)     // P12 Pro ×2만 먼저 도는 시간
#define FAN_RPM_MIN 300.0f         // (가정) 두 팬이 이 이상이어야 나머지를 시작 (pi/collector/alarms.json fan_ch_stall과 같음)
#define READY_DP_PA 10.0f          // 차압이 이 이상
#define READY_DUST_N 35.0f         // 0.5um 이상 먼지가 0.1L에 이 아래 (주의 기준)
#define READY_HOLD_MS (READY_FAST ? 0UL : 30000UL)    // 이만큼 이어져야 준비됨
#define READY_LOST_MS (READY_FAST ? 0UL : 10000UL)    // 이만큼 이어서 깨지면 준비 중
#define READY_DOOR_MS (READY_FAST ? 0UL : 15000UL)    // 문이 닫힌 뒤 이만큼은 세지 않음
#define READY_STALE_MS 5000UL      // 값이 이만큼 안 오면 준비 중

// ── 온습도 값 (파이가 env 줄로 2초마다) ─────────────────────────
#define ENV_STALE_MS 10000UL       // 이만큼 안 오면 S2 DHT11 값 + 배운 차이로
#define ENV_LEARN_ALPHA 0.02f      // (가정) S2와의 차이를 배우는 비율 (env 한 줄마다)

// ── 키트 보호 (cooling_kit_protection · 계산 · 시험 뒤 고침) ──────────────────
#define KIT_DEHUM_MAX_PCT 80.0f    // 제습 TEC1-12706 최대 출력
#define KIT_REHEAT_MAX_PCT 30.0f   // 재가열 TEC1-12706 최대 출력 (바깥 작은 방열판에 이슬이 안 맺히게)
#define KIT_RISE_K 8.0f            // S11이 가장 차가웠던 값보다 이만큼 오르면 (10초) 큰 팬이 멈춘 것으로 봄 (켠 뒤 큰 방열판이 데워지며 오르는 폭은 계산으로 4~7K)
#define KIT_RISE_PER_PCT 0.2f      // 출력을 낮추면 S11도 올라요 → 낮춘 1%마다 이만큼 더 봐줌
#define KIT_RISE_MS 10000UL
#define KIT_FOLLOW_PCT_S 0.5f      // 출력이 바뀐 뒤 S11이 따라오는 데 1~2분 → 봐주는 폭도 1초에 이만큼(%)씩 바꿈
#define KIT_BACK_K 6.0f            // S11이 방 온도보다 이만큼 뜨거운 채
#define KIT_BACK_MS 20000UL        // 이만큼 지나면 이것도 큰 팬이 멈춘 것으로 봄
#define KIT_NOCOOL_PCT 30.0f       // 이 출력 이상으로
#define KIT_NOCOOL_MS 180000UL     // 이만큼 켰는데
#define KIT_NOCOOL_K 4.0f          // 이만큼도 안 차가워지면 kit_no_cool
#define KIT_COLD_HOT_C 40.0f       // S11 too_hot
#define KIT_HOT_HOT_C 50.0f        // S12 too_hot
#define KIT_HOT_MS 2000UL
#define KIT_FROST_C 0.0f           // S11이 이 아래로 30초 → 쉬었다가
#define KIT_FROST_MS 30000UL
#define KIT_THAW_C 3.0f            // 이 위에서 다시
#define KIT_NTC_LO 10              // ADC가 이 이하 = 붙음
#define KIT_NTC_HI 1013            // 이 이상 = 끊김
#define KIT_NTC_MS 1000UL
#define KIT_STUCK_MS 300000UL      // 끈 지 5분인데도
#define KIT_STUCK_HOT_C 40.0f      // S12가 이 위거나
#define KIT_STUCK_COLD_K 8.0f      // S11이 방보다 이만큼 아래 → kit_stuck
#define NTC_B 3950.0f              // (가정) MF5A-3 10K의 B 값

// ── 누수 감지선 (가정) ────────────────────────────────────────
#define LEAK_WET_ADC 900           // 이 아래 = 물
#define LEAK_DRY_ADC 980           // 이 위로 10번 이어지면 = 마름

#if DOOR_OUT_OPEN_DEG == DOOR_OUT_CLOSED_DEG || DOOR_IN_OPEN_DEG == DOOR_IN_CLOSED_DEG
#error "문 열림 · 닫힘 각도가 같아요 (config.h)"
#endif
#if USE_KIT_GUARD && !USE_WATCHDOG && defined(__AVR__)
#error "TEC1-12706을 켜려면 워치독이 있어야 해요 (코드가 멈추면 계속 켜져 있어요) — USE_WATCHDOG 1 · README 워치독 시험 먼저"
#endif
