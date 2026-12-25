// 🎯 목적: 메가 본 코드 틀 — 모듈 약속(6개 함수)과 틀이 주는 형 · 함수 (firmware/main/README.md 4장)
// 📍 핀: 없음 (핀은 config.h)
// 👤 담당: integration · 박지원 (모듈 내용은 각 파트)
// 📅 2026-12-23
//
// 파트 모듈은 이 파일 하나만 include 해요:   #include "../integration/framework.h"
//
// 모듈 규칙 (firmware/main/README.md 5장)
//  - delay() 금지 · update 한 번 5ms 목표 · 30ms 이하 · pulseIn 시간 제한 10ms 이하
//  - Serial 직접 쓰지 않기 → evt_send · String · new · malloc 금지 (고정 크기 버퍼)
//  - 서보는 servo_request로만 (Servo.write 직접 금지) · 위험한 명령은 apply에서 거절 · 진행 중 위험은 safety_trip
//  - tel의 값 이름(key)은 문자열 상수로 ("dp_pa") · 영어 소문자 · 숫자 · '_'만 · 숫자는 round2()로 소수 2자리
#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>
#include <math.h>
#include <string.h>
#include "config.h"

#if !defined(ARDUINOJSON_VERSION_MAJOR) || ARDUINOJSON_VERSION_MAJOR != 6
#error "ArduinoJson 6.21.x가 필요해요 (7은 힙을 써요) — firmware/main/README.md"
#endif

// ── 받은 명령 ───────────────────────────────────────────────
enum Op : uint8_t { OP_PING, OP_MODE, OP_SP, OP_SET, OP_ESTOP, OP_RESET, OP_ENTER, OP_EXIT, OP_CLEAR, OP_ENV, OP_UNKNOWN };

struct Cmd {
  uint16_t id;   // 1~9999
  Op op;
  char k[13];    // "<묶음>.<이름>" · 없거나 12자를 넘으면 ""
  float v;       // 숫자 값 · 없거나 숫자가 아니면 NAN
  char vs[8];    // 글자 값 (mode에만) · 없거나 7자를 넘으면 ""
};

// 결과 · 거절이면 why (12자 이하 상수 문자열 — 포인터를 그대로 기억해요)
struct Reply {
  bool ok;
  const char* why;
  bool queued;  // ok인데 지금은 못 하고 기억해 둠 → ack에 "q":true (exit만)
};

enum Mode : uint8_t { MODE_AUTO, MODE_MANUAL, MODE_ESTOP };

// main.ino 모듈 표 한 줄
struct Module {
  const char* src;                          // 묶음 이름 ("air" · "th" · "sh")
  void (*begin)();                          // 핀 설정 · 안전 상태 · 서보 등록
  void (*update)(uint32_t now);             // 0.1초마다 · 막지 않기
  void (*tel)(JsonObject v);                // 1초마다 · 내 묶음 값 채우기
  bool (*apply)(const Cmd& c, Reply& r);    // 내 키면 처리하고 true · 아니면 false
  void (*safe)();                           // 정지 요청 → 내 구동부 안전 상태 (air: P12 Pro ×2는 정한 출력으로 계속 돌려요 · 멈추면 양압이 사라짐)
  bool (*can_reset)();                      // 위험 원인이 사라졌는지 (reset 허락)
};

// ── 거절 이유 (메가_라즈베리파이_메시지_형식.md 8장) · evt why ─────────────────────
extern const char WHY_BAD_MODE[];   // "bad_mode"
extern const char WHY_ESTOP[];      // "estop"
extern const char WHY_BUSY[];       // "busy"
extern const char WHY_INTERLOCK[];  // "interlock"
extern const char WHY_RANGE[];      // "range"
extern const char WHY_UNKNOWN_K[];  // "unknown_k"
extern const char WHY_UNKNOWN_OP[]; // "unknown_op"
extern const char WHY_NOT_READY[];  // "not_ready" (reset: 위험 원인이 남음 · enter: 준비됨이 아님)
extern const char WHY_SENSOR[];     // "sensor" (초음파 값이 없음)
extern const char WHY_DOOR[];       // "door" (문이 안 닫힘)

inline bool reply_ok(Reply& r) { r.ok = true; r.why = nullptr; r.queued = false; return true; }
inline bool reply_queued(Reply& r) { r.ok = true; r.why = nullptr; r.queued = true; return true; }
inline bool reply_no(Reply& r, const char* why) { r.ok = false; r.why = why; r.queued = false; return true; }

// ── 틀이 주는 함수 ─────────────────────────────────────────
void evt_send(const char* src, const char* name, const char* why = nullptr);   // {"t":"evt",...}
void evt_send_v(const char* src, const char* name, const char* why, float v);  // + "v":값
void safety_trip(const char* why);                                             // 위험 → 비상 정지 요청

const uint8_t SERVO_NONE = 0xFF;
uint8_t servo_add(uint8_t pin, uint8_t safe_deg, uint16_t settle_ms);  // 등록 · 켜질 때 안전 각도로 → id
bool servo_request(uint8_t id, uint8_t deg);                           // 움직임 요청 (줄에 넣음)
bool servo_moving(uint8_t id);                                         // 줄에 있거나 움직이는 중

Mode mode_get();

float round2(float x);                          // 소수 2자리로 반올림 (NAN은 그대로 → JSON null)

// now가 since에서 dur ms 이상 지났는지 — 부호 있는 비교라서 since가 now보다 조금 뒤여도(같은 loop 안에서 millis()로 찍은 값) "아직"
//   (uint32_t)(now - since)로 비교하면 since > now일 때 약 4.29e9가 되어 바로 "지남"이 돼요 · dur은 24일 이하
inline bool ms_passed(uint32_t now, uint32_t since, uint32_t dur) { return (int32_t)(now - since) >= (int32_t)dur; }
bool key_is(const Cmd& c, const char* key);     // c.k == key

// ── 틀 안쪽 (main.ino · communication · safety가 씀 · 모듈은 쓰지 않아요) ──
extern const char WHY_CMD[];      // evt why: "cmd" · "timeout" · "link" · "trip" · "reset"
extern const char WHY_TIMEOUT[];
extern const char WHY_LINK[];
extern const char WHY_TRIP[];
extern const char WHY_RESET[];

void fw_begin(const Module* mods, uint8_t count);  // 모듈 표 등록 + 각 모듈 begin
uint8_t fw_module_count();
const Module& fw_module(uint8_t i);
void fw_update_all(uint32_t now);                  // ② 각 모듈 update
bool fw_apply(const Cmd& c, Reply& r);             // 모듈에 차례로 · 처음 true가 처리
void fw_safe_all();
bool fw_can_reset_all();
uint8_t fw_reset_flags();                          // 켜질 때 MCUSR (USE_WATCHDOG 1 · AVR만 · 아니면 0 · 부트로더가 지웠을 수 있음)
void fw_wdt_test_arm();                            // 워치독 시험: 일부러 멈추기 직전에 표시 (.noinit · 리셋 뒤에도 남음)
bool fw_wdt_test_returned();                       // 워치독 시험: 지난 리셋이 그 멈춤 때문이었는지 · 확인하면 표시를 지움
