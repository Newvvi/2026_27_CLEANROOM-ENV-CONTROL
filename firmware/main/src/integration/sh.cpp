// 🎯 목적: 💨 에어샤워 모듈 — 들어갈 때 · 나갈 때 순서(phase) · 두 문 인터록 · HC-SR04 감지(빈 상태 기준 거리) · 분사 요청
// 📍 핀: D29 바깥문 서보 · D28 안쪽 문 서보 · D34 TRIG · D35 ECHO (hardware/pinmap.md)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
//
// 순서 (interface.md 6장 · 12/16: 두 문 모두 서보가 직접 여닫음 · 나가기는 파이가 exit를 보냄)
//   enter: idle → in_open1(바깥문 열고 wait_s 동안 감지 기다림) → in_close1 → in_blow(blow_s)
//          → in_open2(안쪽 문 열고 occ 아님 1초 · leave_s) → in_close2 → idle (seq_done)
//   exit : idle → out_open2(안쪽 문 · wait_s) → out_close2 → out_open1(바깥문 · leave_s) → out_close1 → idle
//   wait_s 초과 → 문 닫고 seq_timeout → idle · leave_s 초과 → seq_timeout → 문 닫힘 → idle (seq_done 없음)
//   문 열기 준비가 SH_PREP_MS 초과 → seq_timeout (why door) · 들어갈 때 기다림이면 idle · 나갈 때 기다림이면 다음 닫힘 단계
// 문 상태는 각도 명령 + 움직임 시간 (결정 26) · 문을 열기 전에는 늘 다른 문이 "닫힘 + 멈춤"이어야 해요.
// 시간 비교는 ms_passed (부호 있음) — 순서 시작(sh_apply)의 millis()가 update의 now보다 조금 뒤일 수 있어서요.
#include "sh.h"

static const char SRC[] = "sh";
static const char WHY_DOOR[] = "door";  // seq_timeout why: 문 열기 준비 시간 초과

enum Phase : uint8_t {
  PH_IDLE, PH_IN_OPEN1, PH_IN_CLOSE1, PH_IN_BLOW, PH_IN_OPEN2, PH_IN_CLOSE2,
  PH_OUT_OPEN2, PH_OUT_CLOSE2, PH_OUT_OPEN1, PH_OUT_CLOSE1
};
static const char* const PHASE_NAME[] = {
  "idle", "in_open1", "in_close1", "in_blow", "in_open2", "in_close2",
  "out_open2", "out_close2", "out_open1", "out_close1"
};

// ── 문 ──────────────────────────────────────────────────────
struct Door {
  uint8_t sid;         // 서보 id
  uint8_t open_deg;
  uint8_t closed_deg;
  int8_t tgt;          // 1 열림 · 0 닫힘 · -1 모름 (비상 정지로 움직임이 끊김 → reset 뒤 닫힘)
  int8_t told;         // 마지막으로 evt를 보낸 상태 (-1 아직)
  const char* evt_open;
  const char* evt_closed;
};
static Door d_out = {SERVO_NONE, DOOR_OUT_OPEN_DEG, DOOR_OUT_CLOSED_DEG, 0, -1, "door_out_open", "door_out_closed"};
static Door d_in = {SERVO_NONE, DOOR_IN_OPEN_DEG, DOOR_IN_CLOSED_DEG, 0, -1, "door_in_open", "door_in_closed"};

static bool door_rest(const Door& d) { return !servo_moving(d.sid); }
static bool door_closed(const Door& d) { return d.tgt == 0 && door_rest(d); }
static bool door_open(const Door& d) { return d.tgt == 1 && door_rest(d); }
static const char* door_state(const Door& d) {
  if (d.tgt < 0 || !door_rest(d)) return "moving";
  return d.tgt ? "open" : "closed";
}
static bool door_cmd(Door& d, bool open) {  // 이미 그쪽이면 아무것도 안 함 (멈춘 문을 다시 움직이지 않게)
  const int8_t want = open ? 1 : 0;
  if (d.tgt == want) return true;
  if (!servo_request(d.sid, open ? d.open_deg : d.closed_deg)) return false;
  d.tgt = want;
  return true;
}
static void door_report(Door& d) {  // 움직임이 끝난 뒤 상태가 바뀌었으면 evt
  if (d.tgt < 0 || !door_rest(d) || d.told == d.tgt) return;
  d.told = d.tgt;
  evt_send(SRC, d.tgt ? d.evt_open : d.evt_closed);
}

// ── 목표값 (sp) ──────────────────────────────────────────────
static float sp_blow_s = SH_BLOW_S_DEF;
static float sp_wait_s = SH_WAIT_S_DEF;
static float sp_leave_s = SH_LEAVE_S_DEF;
static float sp_occ_cm = SH_OCC_CM_DEF;

struct SpDef {
  const char* key;
  float* value;
  float lo;
  float hi;
};
static const SpDef SPS[] = {
  {"sh.blow_s", &sp_blow_s, 3.0f, 60.0f},
  {"sh.wait_s", &sp_wait_s, 5.0f, 120.0f},
  {"sh.leave_s", &sp_leave_s, 5.0f, 120.0f},
  {"sh.occ_cm", &sp_occ_cm, 2.0f, 20.0f},
};

static uint32_t ms_of(float s) { return (uint32_t)(s * 1000.0f); }

// ── 초음파 · 감지 ───────────────────────────────────────────
static float us_ring[5];
static uint8_t us_pos = 0;
static uint8_t us_count = 0;
static float dist_med = NAN;  // 최근 5개 중앙값 (유효 3개 미만이면 NAN → tel null)
static bool us_stable = false;
static float base_cm = NAN;   // 빈 상태 거리 (idle · 두 문 닫힘 · 안정일 때만 갱신)
static bool occ = false;
static bool rebase_on = false;  // idle · 두 문 닫힘에서 occ가 계속되는 중 (기준 거리 다시 잡기 · SH_REBASE_MS)
static uint32_t rebase_t = 0;

static float us_read_cm() {
  digitalWrite(PIN_US_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_US_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_US_TRIG, LOW);
  const unsigned long us = pulseIn(PIN_US_ECHO, HIGH, US_TIMEOUT_US);  // 최대 10ms
  if (us == 0) return NAN;
  const float cm = (float)us * US_CM_PER_US;
  if (cm < US_MIN_CM || cm > US_MAX_CM) return NAN;
  return cm;
}

static void us_update() {
  us_ring[us_pos] = us_read_cm();
  us_pos = (uint8_t)((us_pos + 1) % 5);
  if (us_count < 5) us_count++;
  float v[5];
  uint8_t n = 0;
  for (uint8_t i = 0; i < us_count; i++) {
    if (!isnan(us_ring[i])) v[n++] = us_ring[i];
  }
  for (uint8_t i = 1; i < n; i++) {  // 삽입 정렬 (5개)
    const float x = v[i];
    uint8_t j = i;
    while (j > 0 && v[j - 1] > x) {
      v[j] = v[j - 1];
      j--;
    }
    v[j] = x;
  }
  if (n >= 3) dist_med = (n & 1) ? v[n / 2] : (v[n / 2 - 1] + v[n / 2]) * 0.5f;
  else dist_med = NAN;
  us_stable = (n == 5) && (v[4] - v[0] <= US_STABLE_CM);
}

// ── 순서 ────────────────────────────────────────────────────
static Phase ph = PH_IDLE;
static uint8_t step = 0;         // 여는 단계: 0 다른 문 닫힘 기다림 · 1 열리는 중 · 2 시간 재는 중
static uint32_t t0 = 0;          // 지금 기다림의 시작
static uint32_t clear_t = 0;     // occ가 마지막으로 true였던 때 (나감 판단)
static bool timed_out = false;   // leave_s 초과로 닫는 중 → seq_done 대신 seq_timeout만
static bool blow = false;
static bool need_resync = false; // 비상 정지 뒤 reset → 문 목표를 닫힘으로
static uint32_t last_now = 0;

static void blow_set(bool on) {
  if (blow == on) return;
  blow = on;
  evt_send(SRC, on ? "blow_start" : "blow_end");
}

static void goto_phase(Phase p, uint32_t now) {
  ph = p;
  step = 0;
  t0 = now;
}

// 문을 열고 사람이 들어오기를 기다림 (wait_s) — in_open1 · out_open2
static void open_wait_enter(Door& d, Door& other, uint32_t now, Phase next) {
  if (step < 2 && ms_passed(now, t0, SH_PREP_MS)) {  // 문을 열지 못함 (다른 문 · 서보 줄) → 닫고 idle
    door_cmd(d, false);
    evt_send(SRC, "seq_timeout", WHY_DOOR);
    goto_phase(PH_IDLE, now);
    return;
  }
  if (step == 0) {
    door_cmd(other, false);  // 수동에서 열어 둔 문이 남아 있을 수 있어요 (자동 대기의 닫기가 돌기 전에 enter · exit가 옴)
    if (door_closed(other) && door_cmd(d, true)) step = 1;  // 다른 문이 닫히고 멈춘 뒤에만 연다
    return;
  }
  if (step == 1) {
    if (door_open(d)) {
      step = 2;
      t0 = now;  // wait_s는 문이 열린 뒤부터
    }
    return;
  }
  if (occ) {
    evt_send(SRC, "detected");
    door_cmd(d, false);
    goto_phase(next, now);
  } else if (ms_passed(now, t0, ms_of(sp_wait_s))) {
    door_cmd(d, false);
    evt_send(SRC, "seq_timeout");
    goto_phase(PH_IDLE, now);  // 문은 닫히는 중 · 다음 순서는 문이 닫힌 뒤에만 다른 문을 열어요
  }
}

// 문을 열고 사람이 나가기를 기다림 (occ 아님 1초 · leave_s) — in_open2 · out_open1
static void open_wait_leave(Door& d, Door& other, uint32_t now, Phase next) {
  if (step < 2 && ms_passed(now, t0, SH_PREP_MS)) {  // 문을 열지 못함 → leave_s 초과와 같게 (안에 사람이 있을 수 있음)
    evt_send(SRC, "seq_timeout", WHY_DOOR);
    timed_out = true;
    door_cmd(d, false);
    goto_phase(next, now);
    return;
  }
  if (step == 0) {
    door_cmd(other, false);
    if (door_closed(other) && door_cmd(d, true)) step = 1;
    return;
  }
  if (step == 1) {
    if (door_open(d)) {
      step = 2;
      t0 = now;
      clear_t = now;
    }
    return;
  }
  if (occ || isnan(dist_med) || isnan(base_cm)) clear_t = now;  // 거리를 모르면(null) 나감으로 치지 않음 → 사람 위로 문이 닫히지 않게
  if (ms_passed(now, clear_t, SH_LEFT_MS)) {
    evt_send(SRC, "left");
    door_cmd(d, false);
    goto_phase(next, now);
  } else if (ms_passed(now, t0, ms_of(sp_leave_s))) {
    evt_send(SRC, "seq_timeout");
    timed_out = true;
    door_cmd(d, false);
    goto_phase(next, now);
  }
}

static void finish(uint32_t now) {
  if (!timed_out) evt_send(SRC, "seq_done");  // 파이 access는 seq_done을 받아야 카드 안/밖을 바꿔요
  timed_out = false;
  goto_phase(PH_IDLE, now);
}

static void fsm(uint32_t now) {
  switch (ph) {
    case PH_IDLE:
      if (mode_get() == MODE_AUTO) {  // 자동 대기 = 두 문 닫힘 · 분사 끔 (수동에서 돌아왔을 때 포함)
        door_cmd(d_out, false);
        door_cmd(d_in, false);
        blow_set(false);
      }
      break;
    case PH_IN_OPEN1:
      open_wait_enter(d_out, d_in, now, PH_IN_CLOSE1);
      break;
    case PH_IN_CLOSE1:
      if (door_closed(d_out)) {
        blow_set(true);
        goto_phase(PH_IN_BLOW, now);
      }
      break;
    case PH_IN_BLOW:
      if (ms_passed(now, t0, ms_of(sp_blow_s))) {
        blow_set(false);
        goto_phase(PH_IN_OPEN2, now);
      }
      break;
    case PH_IN_OPEN2:
      open_wait_leave(d_in, d_out, now, PH_IN_CLOSE2);
      break;
    case PH_IN_CLOSE2:
      if (door_closed(d_in)) finish(now);
      break;
    case PH_OUT_OPEN2:
      open_wait_enter(d_in, d_out, now, PH_OUT_CLOSE2);
      break;
    case PH_OUT_CLOSE2:
      if (door_closed(d_in)) goto_phase(PH_OUT_OPEN1, now);
      break;
    case PH_OUT_OPEN1:
      open_wait_leave(d_out, d_in, now, PH_OUT_CLOSE1);
      break;
    case PH_OUT_CLOSE1:
      if (door_closed(d_out)) finish(now);
      break;
  }
}

static void sync_after_reset() {
  if (!need_resync || mode_get() == MODE_ESTOP) return;
  need_resync = false;  // reset이 모든 서보를 안전 각도(닫힘)로 보냈어요
  d_out.tgt = 0;
  d_in.tgt = 0;
  d_out.told = -1;  // 닫힘 evt를 다시 보냄
  d_in.told = -1;
}

static uint16_t left_s(uint32_t now) {
  uint32_t total;
  switch (ph) {
    case PH_IN_OPEN1:
    case PH_OUT_OPEN2:
      total = ms_of(sp_wait_s);
      break;
    case PH_IN_OPEN2:
    case PH_OUT_OPEN1:
      total = ms_of(sp_leave_s);
      break;
    case PH_IN_BLOW:
      total = ms_of(sp_blow_s);
      break;
    default:
      return 0;
  }
  const bool running = (ph == PH_IN_BLOW) || step == 2;
  const int32_t el_s = running ? (int32_t)(now - t0) : 0;
  const uint32_t el = el_s > 0 ? (uint32_t)el_s : 0;  // t0가 now보다 뒤면 0
  if (el >= total) return 0;
  return (uint16_t)((total - el + 999) / 1000);  // 올림 (초)
}

static bool is01(float v) { return v == 0.0f || v == 1.0f; }

static bool set_door(Door& d, const Door& other, const Cmd& c, Reply& r) {
  if (!is01(c.v)) return reply_no(r, WHY_RANGE);
  const bool open = c.v == 1.0f;
  if (open && !door_closed(other)) return reply_no(r, WHY_INTERLOCK);  // 두 문 동시 열림 금지
  if (!door_cmd(d, open)) return reply_no(r, WHY_BUSY);
  return reply_ok(r);
}

// ── 모듈 약속 ───────────────────────────────────────────────
void sh_begin() {
  pinMode(PIN_US_TRIG, OUTPUT);
  digitalWrite(PIN_US_TRIG, LOW);
  pinMode(PIN_US_ECHO, INPUT);
  d_out.sid = servo_add(PIN_DOOR_OUT, DOOR_OUT_CLOSED_DEG, DOOR_SETTLE_MS);  // 켜질 때 닫힘으로 (하나씩)
  d_in.sid = servo_add(PIN_DOOR_IN, DOOR_IN_CLOSED_DEG, DOOR_SETTLE_MS);
  d_out.tgt = 0;
  d_in.tgt = 0;
}

void sh_update(uint32_t now) {
  last_now = now;
  sync_after_reset();
  us_update();
  const bool quiet = ph == PH_IDLE && door_closed(d_out) && door_closed(d_in);
  if (us_stable && quiet) {  // 빈 상태 기준 거리
    if (isnan(base_cm) || dist_med > base_cm) {
      base_cm = dist_med;  // 사람은 거리를 줄이기만 해요 → 더 먼 안정값이 빈 상태
    } else if (base_cm - dist_med < sp_occ_cm) {
      base_cm += (dist_med - base_cm) * US_BASE_ALPHA;  // 온도 등으로 천천히 바뀌는 것만 따라감
    }
  }
  occ = !isnan(dist_med) && !isnan(base_cm) && (base_cm - dist_med) >= sp_occ_cm;
  // 기준 거리가 한 번 튄 먼 값(반사 등)에 걸리면 occ가 계속 true → idle · 두 문 닫힘에서 SH_REBASE_MS 넘게 occ면 다시 잡음
  // (사람이 남아 있었다면 나갈 때 거리가 늘어 위의 규칙으로 바로 돌아와요)
  if (occ && quiet) {
    if (!rebase_on) {
      rebase_on = true;
      rebase_t = now;
    } else if (us_stable && ms_passed(now, rebase_t, SH_REBASE_MS)) {
      base_cm = dist_med;
      occ = false;
      rebase_on = false;
    }
  } else {
    rebase_on = false;
  }
  door_report(d_out);  // 끝난 문 움직임을 먼저 알리고 (door_out_closed → blow_start 순서)
  door_report(d_in);
  if (mode_get() != MODE_ESTOP) fsm(now);
}

void sh_tel(JsonObject v) {
  v["door_out"] = door_state(d_out);
  v["door_in"] = door_state(d_in);
  v["dist_cm"] = round2(dist_med);  // NAN → null
  v["occ"] = occ;
  v["blow"] = blow;
  v["phase"] = PHASE_NAME[ph];
  v["left_s"] = left_s(last_now);
}

bool sh_apply(const Cmd& c, Reply& r) {
  sync_after_reset();
  switch (c.op) {
    case OP_ENTER:  // 틀이 "자동만"을 먼저 확인
    case OP_EXIT:
      if (ph != PH_IDLE) return reply_no(r, WHY_BUSY);
      timed_out = false;
      blow_set(false);  // 수동에서 켜 둔 분사가 남아 있을 수 있어요
      evt_send(SRC, c.op == OP_ENTER ? "enter_start" : "exit_start");
      goto_phase(c.op == OP_ENTER ? PH_IN_OPEN1 : PH_OUT_OPEN2, millis());
      fsm(millis());  // 첫 문 요청을 바로
      return reply_ok(r);
    case OP_SP:
      for (uint8_t i = 0; i < sizeof(SPS) / sizeof(SPS[0]); i++) {
        if (key_is(c, SPS[i].key)) {
          if (isnan(c.v) || c.v < SPS[i].lo || c.v > SPS[i].hi) return reply_no(r, WHY_RANGE);
          *SPS[i].value = c.v;
          return reply_ok(r);
        }
      }
      return false;
    case OP_SET:  // 틀이 "수동만"을 먼저 확인
      if (key_is(c, "sh.door_out")) return set_door(d_out, d_in, c, r);
      if (key_is(c, "sh.door_in")) return set_door(d_in, d_out, c, r);
      if (key_is(c, "sh.blow")) {
        if (!is01(c.v)) return reply_no(r, WHY_RANGE);
        blow_set(c.v == 1.0f);
        return reply_ok(r);
      }
      return false;
    default:
      return false;
  }
}

void sh_safe() {  // 비상 정지: 분사 끔 · 순서 중단 · (틀이 서보 힘을 풀어요)
  blow_set(false);
  if (ph != PH_IDLE) {
    evt_send(SRC, "seq_abort");
    goto_phase(PH_IDLE, last_now);
  }
  timed_out = false;
  if (!door_rest(d_out)) d_out.tgt = -1;  // 움직이던 문은 위치를 몰라요 → tel "moving"
  if (!door_rest(d_in)) d_in.tgt = -1;
  need_resync = true;
}

bool sh_can_reset() { return true; }

bool sh_busy() { return ph != PH_IDLE; }
bool sh_blow() { return blow; }
