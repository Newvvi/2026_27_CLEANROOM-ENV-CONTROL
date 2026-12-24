// 🎯 목적: 💨 에어샤워 모듈 — 들어갈 때 · 나갈 때 순서(phase) · 비우기 · 이상 · 두 문 인터록 · HC-SR04 감지 · 분사 요청
// 📍 핀: D29 바깥문 서보 · D28 안쪽 문 서보 · D22 · D24 문 닫힘 접점 · D34 TRIG · D35 ECHO (hardware/pinmap.md)
// 👤 담당: integration · 박지원
// 📅 2026-12-23
//
// 순서 v0.3 (docs/interface.md 6장 · parts/integration/air-shower.md 3장 · 검사 pi/tools/airlock_check.py)
//   enter: idle → in_open1(바깥문 열고 감지 기다림 · wait_s) → in_close1 → in_blow(blow_s + purge_s)
//          → in_open2(안쪽 문 열고 1초 비면 · leave_s) → in_close2 → idle (seq_done)
//   exit : idle → out_open2(안쪽 문 · wait_s) → out_close2 → out_open1(바깥문 · 나갈 때까지) → out_close1 → idle (seq_done)
//   비우기: 순서 밖에서 사람이 보이면 drain(바깥문을 열고 나갈 때까지) → drain_close → idle · 켜진 뒤 · reset 뒤도 drain_close부터
//   이상  : 거리 값이 3초 없음(sensor) · 문이 안 닫힘(door) → fault(안쪽 문 닫고 바깥문 열어 둠) → 사람이 clear → fault_close
// 지키는 것
//   1) 문을 닫을 때마다: 닫힘(서보 0.8초 + 접점) → ilk_s 기다림 → 안을 다시 봄 → 남아 있으면 그 문을 다시 엶 (사람이 갇히지 않게)
//   2) 거리를 모르면 "사람 있음"으로 봄 · 문이 움직이는 동안에는 감지를 바꾸지 않음
//   3) 문을 열기 전에는 늘 다른 문이 닫힘이어야 함
// 시간 비교는 ms_passed (부호 있음) — sh_apply의 millis()가 update의 now보다 조금 뒤일 수 있어서요.
#include "sh.h"
#include "ready.h"

static const char SRC[] = "sh";

enum Phase : uint8_t {
  PH_IDLE, PH_IN_OPEN1, PH_IN_CLOSE1, PH_IN_BLOW, PH_IN_OPEN2, PH_IN_CLOSE2,
  PH_OUT_OPEN2, PH_OUT_CLOSE2, PH_OUT_OPEN1, PH_OUT_CLOSE1,
  PH_DRAIN, PH_DRAIN_CLOSE, PH_FAULT, PH_FAULT_CLOSE
};
static const char* const PHASE_NAME[] = {
  "idle", "in_open1", "in_close1", "in_blow", "in_open2", "in_close2",
  "out_open2", "out_close2", "out_open1", "out_close1",
  "drain", "drain_close", "fault", "fault_close"
};
static Phase ph = PH_DRAIN_CLOSE;  // 켜지면 두 문을 닫고 안을 본 뒤 idle
static bool in_seq(Phase p) { return p >= PH_IN_OPEN1 && p <= PH_OUT_CLOSE1; }

// ── 목표값 (sp) ──────────────────────────────────────────────
static float sp_blow_s = SH_BLOW_S_DEF;
static float sp_wait_s = SH_WAIT_S_DEF;
static float sp_leave_s = SH_LEAVE_S_DEF;
static float sp_occ_cm = SH_OCC_CM_DEF;
static float sp_ilk_s = SH_ILK_S_DEF;
static float sp_purge_s = SH_PURGE_S_DEF;
static float sp_dc = DOOR_CONTACT_DEF;  // 1 접점을 봄 · 0 안 봄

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
  {"sh.ilk_s", &sp_ilk_s, 0.5f, 10.0f},
  {"sh.purge_s", &sp_purge_s, 0.0f, 30.0f},
};

static uint32_t ms_of(float s) { return (uint32_t)(s * 1000.0f); }
static bool is01(float v) { return v == 0.0f || v == 1.0f; }

// ── 문 ──────────────────────────────────────────────────────
struct Door {
  uint8_t sid;         // 서보 id
  uint8_t dc_pin;      // 닫힘 접점 (LOW = 닫힘)
  uint8_t open_deg;
  uint8_t closed_deg;
  const char* evt_open;
  const char* evt_closed;
  const char* why_jam;   // 닫으라고 했는데 안 닫힘
  const char* why_shut;  // 열라고 했는데 접점이 그대로 (문이 안 떨어짐 · 접점이 붙음)
  int8_t tgt;          // 1 열림 · 0 닫힘 · -1 모름 (정지 요청으로 움직임이 끊김 → reset 뒤 닫힘)
  int8_t told;         // 마지막으로 evt를 보낸 상태 (-1 아직)
  bool dc_raw;         // 앞 박자에 읽은 접점
  bool dc;             // 두 번 같은 값이 나온 접점 (true = 이어짐)
  uint8_t pushes;      // 다시 밀어 본 횟수
  bool jam;            // 안 닫힘으로 판단 (접점이 이어지거나 여는 명령이 오면 풀림)
  bool shut_told;
  uint32_t odd_t;      // 명령과 접점이 맞았던 마지막 때
};
static Door d_out = {SERVO_NONE, PIN_DC_OUT, DOOR_OUT_OPEN_DEG, DOOR_OUT_CLOSED_DEG,
                     "door_out_open", "door_out_closed", "out", "out_shut", 0, -1, false, false, 0, false, false, 0};
static Door d_in = {SERVO_NONE, PIN_DC_IN, DOOR_IN_OPEN_DEG, DOOR_IN_CLOSED_DEG,
                    "door_in_open", "door_in_closed", "in", "in_shut", 0, -1, false, false, 0, false, false, 0};

static bool door_rest(const Door& d) { return !servo_moving(d.sid); }
static bool door_touch(const Door& d) { return sp_dc == 0.0f || d.dc; }  // 접점을 안 보면 늘 이어진 것으로
static bool door_closed(const Door& d) { return d.tgt == 0 && door_rest(d) && door_touch(d); }
static bool door_open(const Door& d) { return d.tgt == 1 && door_rest(d); }
static const char* door_state(const Door& d) {
  if (d.tgt < 0 || !door_rest(d)) return "moving";
  if (d.tgt) return "open";
  return door_touch(d) ? "closed" : "ajar";  // ajar: 닫으라고 했는데 덜 닫힘
}
static bool door_cmd(Door& d, bool open) {  // 이미 그쪽이면 아무것도 안 함 (멈춘 문을 다시 움직이지 않게)
  const int8_t want = open ? 1 : 0;
  if (d.tgt == want) return true;
  if (!servo_request(d.sid, open ? d.open_deg : d.closed_deg)) return false;
  d.tgt = want;
  d.pushes = 0;
  d.jam = false;
  d.shut_told = false;
  return true;
}
static void door_report(Door& d) {  // 움직임이 끝난 뒤 상태가 바뀌었으면 evt (닫힘은 접점까지 이어진 뒤)
  if (d.tgt < 0 || !door_rest(d) || d.told == d.tgt) return;
  if (d.tgt == 0 && !door_touch(d)) return;
  d.told = d.tgt;
  evt_send(SRC, d.tgt ? d.evt_open : d.evt_closed);
}
static void door_watch(Door& d, const Door& other, uint32_t now) {  // 접점 읽기 · 덜 닫힌 문 다시 밀기
  const bool raw = digitalRead(d.dc_pin) == LOW;
  if (raw == d.dc_raw) d.dc = raw;
  d.dc_raw = raw;
  const bool fits = d.tgt < 0 || !door_rest(d) || sp_dc == 0.0f || (d.tgt == 0) == d.dc;
  if (fits) {
    d.odd_t = now;
    if (d.tgt == 0 && door_rest(d)) {  // 잘 닫힘
      d.pushes = 0;
      d.jam = false;
    }
    return;
  }
  if (!ms_passed(now, d.odd_t, DOOR_AJAR_MS)) return;
  if (d.tgt == 1) {  // 여는 쪽: 알리기만 (순서는 그대로 · 사람이 못 지나가면 시간 초과로 끝남)
    if (!d.shut_told) evt_send(SRC, "door_jam", d.why_shut);
    d.shut_told = true;
    return;
  }
  if (d.jam) return;
  if (d.pushes < DOOR_PUSH_MAX && other.tgt == 0 && mode_get() != MODE_ESTOP) {  // 다른 문이 열려 있을 때는 움직이지 않음 (두 문 감시)
    if (servo_request(d.sid, d.closed_deg)) d.pushes++;
    d.odd_t = now;
    return;
  }
  d.jam = true;
  evt_send(SRC, "door_jam", d.why_jam);
}

// ── 초음파 · 감지 ───────────────────────────────────────────
static float us_ring[5];
static uint8_t us_pos = 0;
static uint8_t us_count = 0;
static float dist_med = NAN;  // 최근 5개 중앙값 (유효 3개 미만이면 NAN → tel null)
static bool us_stable = false;
static uint32_t us_val_t = 0;    // 거리 값이 있던 마지막 때
static uint32_t us_null_t = 0;   // 거리 값이 없던 마지막 때
static bool us_dead = false;
static float base_cm = US_EMPTY_CM > 0.0f ? US_EMPTY_CM : NAN;  // 빈 방 거리
static bool rising = false;
static uint32_t rise_t = 0;
static uint32_t still_t = 0;     // 문이 움직였던 마지막 때
static bool occ = true;          // 안에 사람 있음 (모르면 true)
static uint32_t empty_t = 0;     // occ였거나 문이 움직였던 마지막 때 → 1초 넘게 비면 "나감"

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

static bool known() { return !isnan(dist_med) && !isnan(base_cm); }
static bool seen() { return occ && known(); }  // 진짜로 보임 (모르는 것과 구별 · 들어옴 감지에만)
static bool emptied(uint32_t now) { return ms_passed(now, empty_t, SH_LEFT_MS); }

static void us_watch(uint32_t now) {  // 거리 값이 끊김 · 돌아옴
  if (isnan(dist_med)) us_null_t = now;
  else us_val_t = now;
  if (!us_dead && ms_passed(now, us_val_t, US_DEAD_MS)) {
    us_dead = true;
    evt_send(SRC, "sensor_fault");
  } else if (us_dead && ms_passed(now, us_null_t, US_OK_MS)) {
    us_dead = false;
    evt_send(SRC, "sensor_ok");
  }
}

static void occ_update(uint32_t now) {
  if (!door_rest(d_out) || !door_rest(d_in)) {  // 움직이는 문이 거리 값을 흔들어요 → 앞의 판단 그대로
    still_t = now;
    empty_t = now;
    rising = false;
    return;
  }
  if (!ms_passed(now, still_t, US_SETTLE_MS)) {
    empty_t = now;
    return;
  }
  const bool shut = door_closed(d_out) && door_closed(d_in);
  if (us_stable && shut) {  // 빈 방 거리 — 사람은 거리를 줄이기만 해요
    if (isnan(base_cm)) {
      if (ph == PH_IDLE || ph == PH_DRAIN_CLOSE || ph == PH_FAULT_CLOSE) base_cm = dist_med;  // 처음 한 번 (켤 때 비어 있어야 해요 · US_EMPTY_CM으로 막을 수 있음)
    } else if (dist_med > base_cm) {
      if (!rising) {
        rising = true;
        rise_t = now;
      } else if (ms_passed(now, rise_t, US_RISE_MS)) {
        base_cm = dist_med;
        rising = false;
      }
    } else {
      rising = false;
      if (ph == PH_IDLE && base_cm - dist_med < sp_occ_cm) base_cm += (dist_med - base_cm) * US_BASE_ALPHA;  // 온도 등으로 천천히 바뀌는 것만
    }
  } else {
    rising = false;
  }
  occ = !known() || (base_cm - dist_med) >= sp_occ_cm;
  if (occ) empty_t = now;
}

// ── 순서 ────────────────────────────────────────────────────
static uint8_t step = 0;         // 여는 단계: 0 다른 문 닫힘 기다림 · 1 열리는 중 · 2 열림 / in_blow: 0 분사 · 1 먼지 빠짐
static uint32_t t0 = 0;          // 지금 기다림의 시작
static uint32_t busy_t = 0;      // idle에서 비어 있던 마지막 때
static bool timed_out = false;   // 이번 여는 단계가 시간 초과로 끝남
static bool exit_q = false;      // 순서 중에 온 exit를 하나 기억 (끝나면 이어서)
static const char* fault_why = nullptr;
static bool blow = false;
static bool need_resync = false; // 정지 요청 뒤 reset → 문 목표를 닫힘으로
static bool was_manual = false;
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
  busy_t = now;
}

// 문을 연다 (다른 문이 닫힌 뒤에만) → 다 열렸으면 true · t0 = 열린 때
static bool open_step(Door& d, Door& other, uint32_t now) {
  if (step == 0) {
    door_cmd(other, false);
    if (door_closed(other) && door_cmd(d, true)) step = 1;
    return false;
  }
  if (step == 1) {
    if (!door_open(d)) return false;
    step = 2;
    t0 = now;
    return false;
  }
  return true;
}

// 문을 닫는다 → 닫히고 ilk_s가 지나면 true (그때 occ로 안을 다시 봄)
static bool close_step(Door& d, uint32_t now) {
  door_cmd(d, false);
  if (!door_closed(d)) {
    t0 = now;
    return false;
  }
  return ms_passed(now, t0, ms_of(sp_ilk_s));
}

static void start_seq(bool enter, uint32_t now) {
  timed_out = false;
  blow_set(false);
  evt_send(SRC, enter ? "enter_start" : "exit_start");
  goto_phase(enter ? PH_IN_OPEN1 : PH_OUT_OPEN2, now);
}

static void finish(const char* name, uint32_t now) {  // 파이 access는 seq_done을 받아야 카드 안/밖을 바꿔요
  evt_send(SRC, name);
  timed_out = false;
  goto_phase(PH_IDLE, now);
}

static void start_drain(uint32_t now) {
  evt_send(SRC, "drain_start");
  timed_out = false;
  goto_phase(PH_DRAIN, now);
}

static void start_fault(const char* why, uint32_t now) {
  blow_set(false);
  if (in_seq(ph)) evt_send(SRC, "seq_abort");
  exit_q = false;
  timed_out = false;
  fault_why = why;
  goto_phase(PH_FAULT, now);
}

static void fsm(uint32_t now) {
  if (ph != PH_FAULT) {
    if (us_dead) start_fault(WHY_SENSOR, now);
    else if (d_out.jam || d_in.jam) start_fault(WHY_DOOR, now);
  }
  switch (ph) {
    case PH_IDLE:
      door_cmd(d_out, false);
      door_cmd(d_in, false);
      blow_set(false);
      if (!occ) {
        busy_t = now;
        if (exit_q) {
          exit_q = false;
          start_seq(false, now);
        }
      } else if (ms_passed(now, busy_t, SH_OCC_IDLE_MS)) {
        start_drain(now);
      }
      break;

    case PH_IN_OPEN1:  // 들어오기를 기다림
      if (!open_step(d_out, d_in, now)) break;
      if (seen()) {
        evt_send(SRC, "detected");
        timed_out = false;
        goto_phase(PH_IN_CLOSE1, now);
      } else if (ms_passed(now, t0, ms_of(sp_wait_s))) {
        timed_out = true;
        goto_phase(PH_IN_CLOSE1, now);
      }
      break;
    case PH_IN_CLOSE1:
      if (!close_step(d_out, now)) break;
      if (occ) {
        timed_out = false;
        blow_set(true);
        goto_phase(PH_IN_BLOW, now);
      } else if (timed_out) {
        finish("seq_timeout", now);
      } else {
        goto_phase(PH_IN_OPEN1, now);  // 들어왔다가 도로 나감 → 다시 기다림
      }
      break;
    case PH_IN_BLOW:
      if (step == 0) {
        if (!ms_passed(now, t0, ms_of(sp_blow_s))) break;
        blow_set(false);
        step = 1;
      } else if (ms_passed(now, t0, ms_of(sp_blow_s) + ms_of(sp_purge_s))) {
        goto_phase(PH_IN_OPEN2, now);
      }
      break;
    case PH_IN_OPEN2:  // 청정 구역으로 나가기를 기다림
      if (!open_step(d_in, d_out, now)) break;
      if (emptied(now)) {
        evt_send(SRC, "left");
        goto_phase(PH_IN_CLOSE2, now);
      } else if (ms_passed(now, t0, ms_of(sp_leave_s))) {
        timed_out = true;
        goto_phase(PH_IN_CLOSE2, now);
      }
      break;
    case PH_IN_CLOSE2:
      if (!close_step(d_in, now)) break;
      if (!occ) {
        finish("seq_done", now);
      } else if (timed_out) {  // 안 나감 → 바깥으로 내보냄 (카드는 "밖" 그대로)
        evt_send(SRC, "seq_abort");
        start_drain(now);
      } else {
        goto_phase(PH_IN_OPEN2, now);  // 닫는 사이 도로 들어옴
      }
      break;

    case PH_OUT_OPEN2:  // 청정 구역에서 들어오기를 기다림
      if (!open_step(d_in, d_out, now)) break;
      if (seen()) {
        evt_send(SRC, "detected");
        timed_out = false;
        goto_phase(PH_OUT_CLOSE2, now);
      } else if (ms_passed(now, t0, ms_of(sp_wait_s))) {
        timed_out = true;
        goto_phase(PH_OUT_CLOSE2, now);
      }
      break;
    case PH_OUT_CLOSE2:
      if (!close_step(d_in, now)) break;
      if (occ) {
        timed_out = false;
        goto_phase(PH_OUT_OPEN1, now);
      } else if (timed_out) {
        finish("seq_timeout", now);
      } else {
        goto_phase(PH_OUT_OPEN2, now);
      }
      break;
    case PH_OUT_OPEN1:  // 밖으로 나갈 때까지 열어 둠 (시간이 넘으면 알리기만)
      if (!open_step(d_out, d_in, now)) break;
      if (emptied(now)) {
        evt_send(SRC, "left");
        goto_phase(PH_OUT_CLOSE1, now);
      } else if (!timed_out && ms_passed(now, t0, ms_of(sp_leave_s))) {
        timed_out = true;
        evt_send(SRC, "seq_timeout");
      }
      break;
    case PH_OUT_CLOSE1:
      if (!close_step(d_out, now)) break;
      if (occ) goto_phase(PH_OUT_OPEN1, now);
      else finish("seq_done", now);
      break;

    case PH_DRAIN:  // 순서 밖에서 안에 사람이 있음 → 바깥문을 열고 나갈 때까지
      blow_set(false);
      if (open_step(d_out, d_in, now) && emptied(now)) goto_phase(PH_DRAIN_CLOSE, now);
      break;
    case PH_DRAIN_CLOSE:
    case PH_FAULT_CLOSE: {
      blow_set(false);
      const bool a = close_step(d_out, now);
      const bool b = close_step(d_in, now);
      if (!a || !b) break;
      if (occ) start_drain(now);
      else goto_phase(PH_IDLE, now);
      break;
    }

    case PH_FAULT:  // 안쪽 문은 닫아 두고 바깥문은 열어 둠 (갇히지 않게) · clear까지 기다림
      door_cmd(d_in, false);
      if (door_closed(d_in)) door_cmd(d_out, true);
      else if (door_rest(d_in)) door_cmd(d_out, false);  // 안쪽 문이 덜 닫힘 → 바깥문까지 열지 않음 (양압 · 서보 힘이 풀려 손으로 밀 수 있음)
      break;
  }
}

static void sync_mode(uint32_t now) {
  const Mode m = mode_get();
  if (need_resync && m != MODE_ESTOP) {
    need_resync = false;  // reset이 모든 서보를 안전 각도(닫힘)로 보냈어요
    d_out.tgt = 0;
    d_in.tgt = 0;
    d_out.told = -1;  // 닫힘 evt를 다시 보냄
    d_in.told = -1;
    goto_phase(PH_DRAIN_CLOSE, now);
  }
  if (m == MODE_MANUAL) {
    if (!was_manual) goto_phase(PH_IDLE, now);  // fault에서 수동으로 온 때 포함
    exit_q = false;
    was_manual = true;
  } else if (was_manual) {  // 수동에서 돌아옴 → 두 문을 닫고 안을 본 뒤
    was_manual = false;
    if (m != MODE_ESTOP) goto_phase(door_closed(d_out) && door_closed(d_in) ? PH_IDLE : PH_DRAIN_CLOSE, now);
  }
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
      total = ms_of(sp_blow_s) + ms_of(sp_purge_s);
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

static bool set_door(Door& d, const Door& other, const Cmd& c, Reply& r) {
  if (!is01(c.v)) return reply_no(r, WHY_RANGE);
  const bool open = c.v == 1.0f;
  if (open && !door_closed(other)) return reply_no(r, WHY_INTERLOCK);  // 두 문 동시 열림 금지
  if (!door_cmd(d, open)) return reply_no(r, WHY_BUSY);
  return reply_ok(r);
}

static bool do_enter(Reply& r, uint32_t now) {
  if (ph == PH_FAULT || ph == PH_FAULT_CLOSE) return reply_no(r, fault_why ? fault_why : WHY_SENSOR);
  if (ph != PH_IDLE || occ || exit_q) return reply_no(r, WHY_BUSY);
  if (!ready_ok()) return reply_no(r, WHY_NOT_READY);  // 차압 · 먼지가 아직 (docs/control-system.md 5장)
  start_seq(true, now);
  fsm(now);  // 첫 문 요청을 바로
  return reply_ok(r);
}

static bool do_exit(Reply& r, uint32_t now) {  // 나가기는 준비 중에도 됨
  if (ph == PH_FAULT || ph == PH_FAULT_CLOSE) return reply_no(r, fault_why ? fault_why : WHY_SENSOR);
  if (exit_q) return reply_no(r, WHY_BUSY);
  if (ph != PH_IDLE || occ) {
    exit_q = true;  // 지금 순서가 끝나면 이어서
    return reply_queued(r);
  }
  start_seq(false, now);
  fsm(now);
  return reply_ok(r);
}

static bool do_clear(Reply& r, uint32_t now) {  // 사람이 안을 눈으로 보고 "비었음 · 고쳤음"을 알림
  if (ph == PH_FAULT) {
    if (us_dead) return reply_no(r, WHY_SENSOR);  // 거리 값이 아직 없음
    d_out.jam = d_in.jam = false;                 // 다시 닫아 보고 (밀어 보기 2번부터) · 또 안 닫히면 fault로 돌아와요
    d_out.pushes = d_in.pushes = 0;
    d_out.odd_t = d_in.odd_t = now;
    goto_phase(PH_FAULT_CLOSE, now);
    return reply_ok(r);
  }
  if (ph == PH_DRAIN) {  // 비었는데 계속 사람 있음으로 보임 → 빈 방 거리를 다시 잼
    base_cm = US_EMPTY_CM > 0.0f ? US_EMPTY_CM : NAN;
    goto_phase(PH_DRAIN_CLOSE, now);
    return reply_ok(r);
  }
  return reply_no(r, WHY_BAD_MODE);
}

// ── 모듈 약속 ───────────────────────────────────────────────
void sh_begin() {
  pinMode(PIN_US_TRIG, OUTPUT);
  digitalWrite(PIN_US_TRIG, LOW);
  pinMode(PIN_US_ECHO, INPUT);
  pinMode(PIN_DC_OUT, INPUT_PULLUP);
  pinMode(PIN_DC_IN, INPUT_PULLUP);
  d_out.sid = servo_add(PIN_DOOR_OUT, DOOR_OUT_CLOSED_DEG, DOOR_SETTLE_MS);  // 켜질 때 닫힘으로 (하나씩)
  d_in.sid = servo_add(PIN_DOOR_IN, DOOR_IN_CLOSED_DEG, DOOR_SETTLE_MS);
  const uint32_t now = millis();
  us_val_t = us_null_t = still_t = empty_t = now;
  goto_phase(PH_DRAIN_CLOSE, now);
}

void sh_update(uint32_t now) {
  last_now = now;
  sync_mode(now);
  us_update();
  us_watch(now);
  door_watch(d_out, d_in, now);
  door_watch(d_in, d_out, now);
  occ_update(now);
  door_report(d_out);  // 끝난 문 움직임을 먼저 알리고 (door_out_closed → blow_start 순서)
  door_report(d_in);
  if (mode_get() == MODE_AUTO) fsm(now);
}

void sh_tel(JsonObject v) {
  v["door_out"] = door_state(d_out);
  v["door_in"] = door_state(d_in);
  v["dist_cm"] = round2(dist_med);  // NAN → null
  v["occ"] = occ;
  v["blow"] = blow;
  v["phase"] = PHASE_NAME[ph];
  v["left_s"] = left_s(last_now);
  v["ready"] = ready_ok();
}

bool sh_apply(const Cmd& c, Reply& r) {
  const uint32_t now = millis();
  sync_mode(now);
  switch (c.op) {
    case OP_ENTER:  // 틀이 "자동만"을 먼저 확인
      return do_enter(r, now);
    case OP_EXIT:
      return do_exit(r, now);
    case OP_CLEAR:
      return do_clear(r, now);
    case OP_SP:
      if (key_is(c, "sh.dc")) {
        if (!is01(c.v)) return reply_no(r, WHY_RANGE);
        sp_dc = c.v;
        return reply_ok(r);
      }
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

void sh_safe() {  // 정지 요청: 분사 끔 · 순서 중단 · (틀이 서보 힘을 풀어요 → 문을 손으로 밀 수 있음)
  blow_set(false);
  if (in_seq(ph)) evt_send(SRC, "seq_abort");
  goto_phase(PH_IDLE, last_now);
  exit_q = false;
  timed_out = false;
  if (!door_rest(d_out)) d_out.tgt = -1;  // 움직이던 문은 위치를 몰라요 → tel "moving"
  if (!door_rest(d_in)) d_in.tgt = -1;
  need_resync = true;
}

bool sh_can_reset() { return true; }

bool sh_busy() { return in_seq(ph); }
bool sh_drain() { return mode_get() == MODE_AUTO && (ph == PH_DRAIN || ph == PH_DRAIN_CLOSE || ph == PH_FAULT_CLOSE); }
bool sh_fault() { return mode_get() == MODE_AUTO && ph == PH_FAULT; }
bool sh_doors_shut() { return door_closed(d_out) && door_closed(d_in); }
bool sh_in_open() { return d_in.tgt != 0 || !door_rest(d_in); }
bool sh_blow() { return blow; }

// 문 위 표시 (흰색 READY · 초록 ENTER · 빨강 WAIT · 빨강 깜빡임 CHECK DOOR — door_lcd.cpp · parts/integration/air-shower.md 3장 표) — 초록은 그 문으로 에어샤워실에 들어가는 사람에게만
static Light light(bool inner) {
  if (mode_get() == MODE_ESTOP || sh_fault()) return LT_RED_BLINK;
  if (mode_get() == MODE_MANUAL) return LT_RED;
  if (!inner && (ph == PH_DRAIN || (ph == PH_OUT_OPEN1 && timed_out))) return LT_RED_BLINK;  // 나갈 사람이 안에 남음
  if (ph == (inner ? PH_OUT_OPEN2 : PH_IN_OPEN1)) return LT_GREEN;
  if (ph == PH_IDLE && !occ && !exit_q && (inner || ready_ok())) return LT_WHITE;  // 바깥은 준비됨일 때만
  return LT_RED;
}
Light sh_light_in() { return light(true); }
Light sh_light_out() { return light(false); }
