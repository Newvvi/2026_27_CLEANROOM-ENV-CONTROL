// 🎯 목적: 서보 줄 세우기 — 줄 8칸 · 같은 서보는 마지막 요청만 · 한 번에 1개 · 각도를 먼저 쓰고 attach
// 📍 핀: 등록한 서보 핀 (servo_add)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
//
// 서보 전원은 5V 3A (hardware/power.md 4번) · 이 줄은 한 번에 1개만 → 움직이는 서보는 늘 1개 이하.
// 위치를 읽을 수 없어서 "멈춤"은 각도 명령 + settle_ms 시간으로 판단해요 (결정 26).
// Servo 객체는 SERVO_MAX(≤12)개 → 모두 Timer5 (D44 · D45 · D46 analogWrite 못 씀 · firmware/main/README.md 9장)
#include "servos.h"
#include <Servo.h>

struct ServoInfo {
  uint8_t pin;
  uint8_t safe_deg;
  uint8_t cmd_deg;     // 마지막 요청 각도
  uint16_t settle_ms;  // 움직임 시간 (가정 · 서보 시험 뒤 고침)
};

static Servo sv[SERVO_MAX];  // 전역 (Servo는 write()를 attach() 전에 부를 수 있어야 해서 전역이어야 해요)
static ServoInfo info[SERVO_MAX];
static uint8_t n_servo = 0;

static uint8_t q_id[SERVO_QUEUE];
static uint8_t q_deg[SERVO_QUEUE];
static uint8_t q_len = 0;

static uint8_t active = SERVO_NONE;  // 지금 움직이는 서보
static uint32_t active_t0 = 0;

static bool push(uint8_t id, uint8_t deg) {
  for (uint8_t i = 0; i < q_len; i++) {
    if (q_id[i] == id) {  // 같은 서보 → 마지막 요청만 (줄 자리는 그대로)
      q_deg[i] = deg;
      return true;
    }
  }
  if (q_len >= SERVO_QUEUE) {
    evt_send("servo", "queue_full");
    return false;
  }
  q_id[q_len] = id;
  q_deg[q_len] = deg;
  q_len++;
  return true;
}

static void release_active() {
  sv[active].detach();
  digitalWrite(info[active].pin, LOW);  // 펄스 중간에 detach되면 핀이 HIGH로 남을 수 있어서 LOW로
  active = SERVO_NONE;
}

uint8_t servo_add(uint8_t pin, uint8_t safe_deg, uint16_t settle_ms) {
  if (n_servo >= SERVO_MAX) {
    evt_send("servo", "queue_full", "too_many");
    return SERVO_NONE;
  }
  if (safe_deg > 180) safe_deg = 180;
  const uint8_t id = n_servo++;
  info[id].pin = pin;
  info[id].safe_deg = safe_deg;
  info[id].cmd_deg = safe_deg;
  info[id].settle_ms = settle_ms;
  digitalWrite(pin, LOW);  // 펄스 없음 = 힘 풀림
  pinMode(pin, OUTPUT);
  push(id, safe_deg);      // 켜질 때 안전 각도로 (loop에서 하나씩)
  return id;
}

bool servo_request(uint8_t id, uint8_t deg) {
  if (id >= n_servo || mode_get() == MODE_ESTOP) return false;
  if (deg > 180) deg = 180;
  if (!push(id, deg)) return false;
  info[id].cmd_deg = deg;
  return true;
}

bool servo_moving(uint8_t id) {
  if (id >= n_servo) return false;  // SERVO_NONE 포함
  if (id == active) return true;
  for (uint8_t i = 0; i < q_len; i++) {
    if (q_id[i] == id) return true;
  }
  return false;
}

void servo_step(uint32_t now) {
  if (active != SERVO_NONE) {
    if (!ms_passed(now, active_t0, info[active].settle_ms)) return;  // 아직 움직이는 중
    release_active();
  }
  if (q_len == 0) return;
  const uint8_t id = q_id[0];
  const uint8_t deg = q_deg[0];
  for (uint8_t i = 1; i < q_len; i++) {
    q_id[i - 1] = q_id[i];
    q_deg[i - 1] = q_deg[i];
  }
  q_len--;
  sv[id].write(deg);            // 각도를 먼저 쓰고
  sv[id].attach(info[id].pin);  // attach → 처음 펄스부터 그 각도 (기본 90°로 튀지 않게)
  active = id;
  active_t0 = now;
}

void servo_stop_all() {
  q_len = 0;
  if (active != SERVO_NONE) release_active();
}

void servo_home_all() {
  for (uint8_t id = 0; id < n_servo; id++) servo_request(id, info[id].safe_deg);
}

uint8_t servo_find(uint8_t pin) {
  for (uint8_t id = 0; id < n_servo; id++) {
    if (info[id].pin == pin) return id;
  }
  return SERVO_NONE;
}

uint8_t servo_cmd_deg(uint8_t id) { return id < n_servo ? info[id].cmd_deg : 0; }
