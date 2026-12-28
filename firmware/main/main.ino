// 🎯 목적: 메가 통합 본 코드 💡 초안 — 모듈 표 · 0.1초 박자 (firmware/main/README.md · 메가_라즈베리파이_메시지_형식.md v0.3)
// 📍 핀: src/integration/config.h (원본은 전기/전체_핀맵.md)
// 👤 담당: integration · 박지원 (모듈은 각 파트 · src/<파트>/)
// 📅 2026-12-23
// 📦 라이브러리: ArduinoJson 6.21.6 · Servo 1.3.0 · 보드 Arduino Mega 2560 (firmware/main/README.md)
//
// 지금은 integration 모듈(sh 에어샤워 · 상태 LED · 통신 · 안전 감시 · 서보 줄 · 키트 보호 · 누수)과 가짜 모듈(air · th 자리)로만 틀을 검증해요.
// 켜지면 P12 Pro ×2(HEPA 팬)가 먼저 돌고 → 30초 뒤 나머지가 시작 → 차압과 먼지가 맞으면(준비됨) 들어가기를 받아요 (ready.cpp).

#include "src/integration/framework.h"
#include "src/integration/communication.h"
#include "src/integration/temp_humid_reference.h"
#include "src/integration/mode.h"
#include "src/integration/ready.h"
#include "src/integration/safety.h"
#include "src/integration/servos.h"
#include "src/integration/stop_button.h"
#include "src/integration/air_shower.h"
#include "src/integration/status_led.h"
#include "src/integration/door_lcd.h"
#if USE_MOCK_AIR
#include "src/integration/mock_air_clean.h"
#endif
#if USE_MOCK_TH
#include "src/integration/mock_temp_humid.h"
#endif
#if USE_KIT_GUARD
#include "src/integration/cooling_kit_protection.h"
#endif
#if USE_LEAK
#include "src/integration/leak.h"
#endif
#if USE_WATCHDOG
#include <avr/wdt.h>
#endif

// 모듈 표 — 진짜 모듈이 오면 config.h의 USE_MOCK_* 를 0으로 바꾸고 그 파트 줄을 넣어요
//   예) #include "src/air-clean/air.h"  →  { "air", air_begin, air_update, air_tel, air_apply, air_safe, air_can_reset },
static const Module MODULES[] = {
  // src   begin           update           tel           apply           safe           can_reset
#if USE_MOCK_AIR
  {"air", mock_air_begin, mock_air_update, mock_air_tel, mock_air_apply, mock_air_safe, mock_air_can_reset},
#endif
#if USE_MOCK_TH
  {"th", mock_th_begin, mock_th_update, mock_th_tel, mock_th_apply, mock_th_safe, mock_th_can_reset},
#endif
#if USE_KIT_GUARD
  {"kit", kit_begin, kit_tick, nullptr, kit_apply, kit_safe, nullptr},  // th 다음: 같은 박자의 kit_request를 바로 써요 · 값은 th tel로
#endif
#if USE_LEAK
  {"leak", leak_begin, leak_update, nullptr, nullptr, nullptr, nullptr},
#endif
  {"stop", stop_button_begin, nullptr, nullptr, nullptr, nullptr, stop_button_can_reset},  // 읽기는 loop마다 (stop_button_poll)
  {"sh", sh_begin, sh_update, sh_tel, sh_apply, sh_safe, sh_can_reset},
};

static uint32_t next_tick_ms = 0;
#if USE_WATCHDOG && WDT_SELFTEST
static bool wdt_test_done = false;  // 이번에 켜진 것이 시험 멈춤 뒤 → 통과 · 다시 멈추지 않음
#endif

void setup() {
  status_led_begin();  // 보라 = 켜지는 중
  door_lcd_begin();
  comm_begin();
  fw_begin(MODULES, sizeof(MODULES) / sizeof(MODULES[0]));  // 각 모듈 begin (안전 상태 · 서보 등록 → loop에서 하나씩 안전 각도로)
  comm_send_hello();  // {"t":"hello","fw":"0.3.5","proto":2}
#if USE_WATCHDOG && WDT_SELFTEST
  wdt_test_done = fw_wdt_test_returned();  // WDRF 대신 .noinit 표시 (부트로더가 MCUSR을 지울 수 있음)
  if (wdt_test_done) evt_send("wdt", "selftest_ok");
#endif
  ready_restart(millis());  // 팬 먼저
  next_tick_ms = millis() + TICK_MS;
#if USE_WATCHDOG
  wdt_enable(WDTO_2S);  // 2초 안에 loop가 못 돌면 재시작 → 안전 상태
#endif
}

void loop() {
  const uint32_t now = millis();
  comm_loop_mark();
  comm_poll();  // ① 받은 글자 → 줄 → 명령 (loop마다)
  stop_button_poll(now);  //    비상 정지 시연 버튼 (실행은 아래 safety_tick)

  const bool tick = (int32_t)(now - next_tick_ms) >= 0;  // 0.1초 박자
  if (tick) {
    next_tick_ms += TICK_MS;
    if ((int32_t)(now - next_tick_ms) >= 0) next_tick_ms = now + TICK_MS;  // 많이 늦었으면 몰아서 하지 않음
    env_tick(now);        // ② 온습도 값의 출처 (파이 · S2 · 없음)
    fw_update_all(now);   //    각 모듈 update
    ready_tick(now);      //    팬 먼저 · 준비됨
    mode_tick(now);       // ③ 수동 10분
    comm_link_tick(now);  //    파이 연결 3초
    safety_tick(now);     //    두 문 · trip
  }
  servo_step(now);  // ④ 서보 줄 한 단계 (loop마다)
  if (tick) comm_send_scheduled(now);  // ⑤ hb +0.0 · air +0.1 · th +0.3 · sh +0.5초 (evt · ack는 바로)
  status_led_update(now);
  door_lcd_update(now);  // 문 안내 LCD1602 2개 (글자 1개씩)

#if USE_WATCHDOG
  wdt_reset();  // ⑥
#if WDT_SELFTEST
  if (!wdt_test_done && now > 10000UL) {
    evt_send("wdt", "selftest_hang");
    comm_flush();       // 멈추기 전에 위 줄까지 내보냄
    fw_wdt_test_arm();  // 리셋 뒤 setup이 이 표시를 보면 통과
    while (true) {  // 일부러 멈춤 → 2초 뒤 워치독 리셋 → hello + evt wdt selftest_ok가 오면 통과 (README 워치독 시험)
    }
  }
#endif
#endif
}
