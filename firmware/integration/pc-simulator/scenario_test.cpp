// 🎯 목적: 상황 시험 — firmware/main을 가상 시간으로 돌려 출입 · 정지 · 준비됨 · 온습도 값 · TEC1-12706 보호 · 누수를 빠르게 확인
// 📍 핀: 없음 (문 · 접점 · 초음파 · NTC · 누수선은 아래 모형)
// 👤 담당: integration · 박지원
// 📅 2026-12-23
//
//   python run_scenarios.py          → 빌드하고 전부 실행 (상황 하나 = 프로세스 하나 = 보드 한 번 켜짐)
//   scenario-test --list             → 이름
//   scenario-test <이름> [-v]        → 하나만 · -v: 오간 줄을 다 보임
//   scenario-test random --seed 7   → 명령과 고장을 아무렇게나 섞음 (씨앗을 바꾸면 다른 순서)
//   scenario-test <이름> --rh 0.6 --rc 1.3 --rdead 3   → 방열판 열저항을 바꿔 봄 (K/W · 큰 쪽 · 작은 쪽 · 큰 팬이 멈춘 큰 쪽)
// 가짜 모듈 없이 빌드해요 (USE_MOCK_AIR 0 · USE_MOCK_TH 0) → air · th 모듈이 할 일(차압 · 먼지 · 회전수 · S2 · 목표 출력)은 여기서 넣어요.
// 방열판 모형은 데이터시트 값과 가정한 열저항으로 만든 계산이라 온도 숫자는 실측 전 추정이에요.
#include <Arduino.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "../../main/src/integration/config.h"
#include "../../main/src/integration/door_lcd.h"
#include "../../main/src/integration/temp_humid_reference.h"
#include "../../main/src/integration/cooling_kit_protection.h"
#include "../../main/src/integration/leak.h"
#include "../../main/src/integration/ready.h"
#include "../../main/src/integration/air_shower.h"
#include "sim.h"
#include "sim_lcd.h"

void setup();  // firmware/main/main.ino
void loop();

// ── 가상 운영체제 (sim_os.cpp 대신) ───────────────────────────
static uint64_t vt_us = 0;
static std::string rx;
static std::string tx_part;
struct Line {
  uint32_t t;
  std::string s;
};
static std::vector<Line> out;
static bool verbose = false;

uint64_t sim_now_us() { return vt_us; }
void sim_sleep_ms(int ms) { vt_us += (uint64_t)ms * 1000ULL; }
int sim_recv(sim_sock s, uint8_t* buf, int cap) {
  (void)s;
  const int n = (int)rx.size() < cap ? (int)rx.size() : cap;
  memcpy(buf, rx.data(), (size_t)n);
  rx.erase(0, (size_t)n);
  return n;
}
bool sim_send_all(sim_sock s, const uint8_t* buf, size_t n) {
  (void)s;
  for (size_t i = 0; i < n; i++) {
    if (buf[i] != '\n') {
      tx_part += (char)buf[i];
      continue;
    }
    if (verbose && tx_part.find("\"t\":\"hb\"") == std::string::npos) printf("  %8.1f < %s\n", millis() / 1000.0, tx_part.c_str());
    out.push_back({millis(), tx_part});
    tx_part.clear();
  }
  return true;
}

// ── 세상 모형 ────────────────────────────────────────────────
static double empty_cm = 18.4;     // 빈 에어샤워실 (계산)
static double person_cm = 12.0;    // 사람 모형까지
static bool person = false;        // 에어샤워실 안에 있음
static bool us_ok = true;
static bool jam_out = false;       // 바깥문이 덜 닫힘
static bool jam_in = false;
static bool stuck_out = false;     // 바깥문이 안 열림 (접점이 계속 붙음)
static bool wet = false;
static float dp = 12.0f;           // SDP810
static float dust = 10.0f;         // PM-G7 0.5um
static float rpm = 1150.0f;        // P12 Pro ×2
static bool air_on = true;         // air 모듈이 값을 넘기는지
static bool pi_ping = true;
static bool pi_env = true;         // 파이가 env 줄을 보내는지
static double room = 22.0;         // 청정 구역 온도
static double room_h = 45.0;
static double s2_off = 1.5;        // S2 DHT11이 S1보다 높게 읽음
static bool s2_on = true;
static float want_dehum = 0.0f;    // th 모듈이 원하는 출력
static float want_reheat = 0.0f;

static uint32_t rng = 0x1234567u;
static double noise() {
  rng ^= rng << 13;
  rng ^= rng >> 17;
  rng ^= rng << 5;
  return (double)(rng & 0xFFFFu) / 32767.5 - 1.0;
}

static bool phys_shut(uint8_t pin, int closed_deg, uint32_t now) {
  return sim_servo_angle(pin) == closed_deg && now - sim_servo_since(pin) >= 500;
}
unsigned long sim_echo_us(uint8_t pin, uint32_t now) {
  if (pin != PIN_US_ECHO || !us_ok) return 0;
  double cm = person ? person_cm : empty_cm;
  const uint32_t el = now - sim_servo_since(PIN_DOOR_OUT);
  if (el > 250 && el < 700 && cm > 9.5) cm = 9.5;  // 바깥문이 65~75도를 지날 때 문이 잡힘 (3D 계산값)
  return (unsigned long)((cm + 0.2 * noise()) / US_CM_PER_US);
}
int sim_digital_in(uint8_t pin, uint32_t now) {
  if (pin == PIN_DC_OUT) return (stuck_out || (phys_shut(PIN_DOOR_OUT, DOOR_OUT_CLOSED_DEG, now) && !jam_out)) ? LOW : HIGH;
  if (pin == PIN_DC_IN) return (phys_shut(PIN_DOOR_IN, DOOR_IN_CLOSED_DEG, now) && !jam_in) ? LOW : HIGH;
  return -1;
}

// TEC1-12706 + 방열판 2개 (데이터시트 Vm 16.4V · Im 6.4A · dTm 75K · Th 50C)
struct KitSim {
  uint8_t pin;
  double hot;          // 큰 방열판
  double cold;         // 작은 방열판
  double r_hot = 0.45; // K/W · 큰 팬이 돌 때 (가정)
  double r_cold = 1.0;
  double hot_air_off = 0;
  bool tec_ok = true;  // 선이 이어짐
  bool fet_short = false;
  double max_hot = -99;
};
static double r_dead = 2.5;  // 큰 팬이 멈췄을 때 (가정)
static KitSim dehum = {PIN_KIT_DEHUM, 22, 22};
static KitSim reheat = {PIN_KIT_REHEAT, 22, 22};
static int ntc_force[2] = {-1, -1};  // 0~1023이면 그 값으로 (끊김 1023 · 붙음 0)

static void kit_phys(KitSim& k, double hot_air, double cold_air, double dt) {
  const double Vm = 16.4, Im = 6.4, dTm = 75, Th0 = 323;
  const double al = Vm / Th0, R0 = (Th0 - dTm) * Vm / (Th0 * Im), K = (Th0 - dTm) * Vm * Im / (2 * Th0 * dTm);
  double duty = k.fet_short ? 1.0 : sim_pwm(k.pin) / 255.0;
  if (!k.tec_ok) duty = 0;
  const double Tm = (k.hot + k.cold) / 2 + 273.15;
  const double r = R0 * (1 + 0.005 * (Tm - Th0));
  double I = (12 - al * (k.hot - k.cold)) / r;
  if (I < 0) I = 0;
  const double Qc = duty * (al * (k.cold + 273.15) * I - 0.5 * I * I * r) - K * (k.hot - k.cold);
  const double P = duty * 12 * I;
  k.hot += ((Qc + P) - (k.hot - hot_air) / k.r_hot) / 270.0 * dt;
  k.cold += (-Qc + (cold_air - k.cold) / k.r_cold) / 72.0 * dt;
  if (k.hot > k.max_hot) k.max_hot = k.hot;
}
static int ntc_adc(double c) {
  const double r = 10000.0 * exp(3950.0 * (1.0 / (c + 273.15) - 1.0 / 298.15));
  return (int)(1023.0 * r / (r + 10000.0) + 1.0 * noise() + 0.5);
}
int sim_analog_in(uint8_t pin, uint32_t now) {
  (void)now;
  if (pin == PIN_LEAK) return wet ? 350 : 1023;
  if (pin == PIN_NTC_COLD) return ntc_force[0] >= 0 ? ntc_force[0] : ntc_adc(dehum.cold);
  if (pin == PIN_NTC_HOT) return ntc_force[1] >= 0 ? ntc_force[1] : ntc_adc(reheat.hot);
  return 512;
}

// ── 시험 도구 ────────────────────────────────────────────────
static int fails = 0;
static int checks = 0;
static uint32_t t_ping = 0, t_env = 0, t_mod = 0, t_phys = 0;
static uint16_t next_id = 1;
static size_t mark_i = 0;

static void check(bool ok, const char* what) {
  checks++;
  if (ok) return;
  fails++;
  printf("  FAIL %.1fs: %s\n", millis() / 1000.0, what);
}

static void rules() {  // 늘 지켜야 하는 것 (한 박자마다)
  static bool told[4];
  const uint32_t now = millis();
  const bool out_shut = phys_shut(PIN_DOOR_OUT, DOOR_OUT_CLOSED_DEG, now);
  const bool in_shut = phys_shut(PIN_DOOR_IN, DOOR_IN_CLOSED_DEG, now);
  const bool both_moved = sim_servo_angle(PIN_DOOR_OUT) >= 0 && sim_servo_angle(PIN_DOOR_IN) >= 0;  // 켠 뒤 아직 안 움직인 문은 자리를 모름
  if (both_moved && now > 3000 && !out_shut && !in_shut && !told[0]) {
    told[0] = true;
    check(false, "two doors open at once");
  }
  if (sim_servo_violations() && !told[1]) {
    told[1] = true;
    check(false, "two servos powered at once");
  }
  if ((sim_pwm(PIN_KIT_DEHUM) > 204 || sim_pwm(PIN_KIT_REHEAT) > 77) && !told[2]) {
    told[2] = true;
    check(false, "TEC1-12706 output over its cap (80% / 30%)");
  }
  if (mode_get() == MODE_ESTOP && (sim_pwm(PIN_KIT_DEHUM) || sim_pwm(PIN_KIT_REHEAT) || sh_blow()) && !told[3]) {
    told[3] = true;
    check(false, "output on during estop");
  }
}

static void run(double s) {
  const uint64_t end = vt_us + (uint64_t)(s * 1e6);
  while (vt_us < end) {
    vt_us += 5000;
    const uint32_t now = millis();
    if (pi_ping && now - t_ping >= 1000) {
      t_ping = now;
      rx += "{\"op\":\"ping\"}\n";
    }
    if (pi_env && now - t_env >= 2000) {
      t_env = now;
      char b[64];
      snprintf(b, sizeof(b), "{\"op\":\"env\",\"t\":%.1f,\"h\":%.1f}\n", room, room_h);
      rx += b;
    }
    if (now - t_mod >= 100) {  // air · th 모듈이 할 일
      t_mod = now;
      if (air_on) {
        ready_feed(now, dp, dust);
        ready_fans(now, rpm, rpm);
      }
      if (s2_on) env_set_backup(now, (float)(room + s2_off), (float)(room_h + 4));
      kit_request(KIT_DEHUM, want_dehum);
      kit_request(KIT_REHEAT, want_reheat);
    }
    const double dt = (now - t_phys) / 1000.0;
    if (dt >= 0.05) {
      t_phys = now;
      kit_phys(dehum, room + dehum.hot_air_off, room, dt);
      kit_phys(reheat, room, room, dt);
    }
    loop();
    rules();
  }
}

static void mark() { mark_i = out.size(); }
static bool saw(const char* part) {
  for (size_t i = mark_i; i < out.size(); i++) {
    if (out[i].s.find(part) != std::string::npos) return true;
  }
  return false;
}
static int count(const char* part) {
  int n = 0;
  for (size_t i = mark_i; i < out.size(); i++) n += out[i].s.find(part) != std::string::npos;
  return n;
}
static bool wait_for(const char* part, double max_s) {  // mark() 뒤로 그 글이 올 때까지
  const uint32_t t0 = millis();
  while (!saw(part)) {
    if (millis() - t0 > max_s * 1000) return false;
    run(0.05);
  }
  return true;
}
static std::string cmd(const char* body) {  // {"id":n,<body>} → ack 줄
  char b[96];
  const unsigned id = next_id++;
  snprintf(b, sizeof(b), "{\"id\":%u,%s}\n", id, body);
  if (verbose) printf("  %8.1f > %s", millis() / 1000.0, b);
  if (strlen(b) > COMM_RX_MAX + 1) check(false, "command line too long");
  rx += b;
  const size_t from = out.size();
  char key[40];
  snprintf(key, sizeof(key), "\"t\":\"ack\",\"id\":%u,", id);
  for (int i = 0; i < 100; i++) {
    run(0.005);
    for (size_t k = from; k < out.size(); k++) {
      if (out[k].s.find(key) != std::string::npos) return out[k].s;
    }
  }
  return "(no ack)";
}
static bool has(const std::string& s, const char* part) { return s.find(part) != std::string::npos; }
static bool accepted(const std::string& s) { return has(s, "\"ok\":true"); }
static std::string tel(const char* key) {  // 마지막 sh tel의 값
  const std::string k = std::string("\"") + key + "\":";
  for (size_t i = out.size(); i-- > 0;) {
    if (out[i].s.find("\"src\":\"sh\"") == std::string::npos && out[i].s.find("\"g\":\"sh\"") == std::string::npos) continue;
    const size_t p = out[i].s.find(k);
    if (p == std::string::npos) continue;
    const size_t a = p + k.size();
    size_t b = out[i].s.find_first_of(",}", a);
    return out[i].s.substr(a, b - a);
  }
  return "";
}
static bool phase_is(const char* p) { return tel("phase") == std::string("\"") + p + "\""; }
static bool wait_phase(const char* p, double max_s) {
  const uint32_t t0 = millis();
  while (!phase_is(p)) {
    if (millis() - t0 > max_s * 1000) return false;
    run(0.1);
  }
  return true;
}
static bool out_open() { return sim_servo_angle(PIN_DOOR_OUT) == DOOR_OUT_OPEN_DEG; }
static bool in_open() { return sim_servo_angle(PIN_DOOR_IN) == DOOR_IN_OPEN_DEG; }
static bool wait_door(uint8_t pin, int deg, double max_s) {
  const uint32_t t0 = millis();
  while (sim_servo_angle(pin) != deg || millis() - sim_servo_since(pin) < 800) {
    if (millis() - t0 > max_s * 1000) return false;
    run(0.05);
  }
  return true;
}

static void boot() {
  sim_board_reset_clock();
  sim_serial_attach(1);
  setup();
}
static void boot_ready() {  // 켜고 준비됨까지
  boot();
  mark();
  check(wait_for("\"ready\",\"name\":\"ready\"", 70) || ready_ok(), "ready within 70 s of power on");
  run(1.2);
  mark();
}

// ── 상황 · 켜기 ───────────────────────────────────────────────
static void s_boot() {
  want_dehum = 60;
  want_reheat = 20;
  boot();
  run(5);
  check(saw("\"t\":\"hello\""), "hello");
  check(phase_is("idle"), "idle after both doors close");
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"not_ready\""), "enter refused while getting ready");
  check(tel("ready") == "false", "tel ready false");
  run(20);
  check(sim_pwm(PIN_KIT_DEHUM) == 0 && sim_pwm(PIN_KIT_REHEAT) == 0, "TEC1-12706 off during fan-first");
  run(8);
  check(ready_start_ok(), "start_ok after 30 s");
  run(1);
  check(sim_pwm(PIN_KIT_DEHUM) == 153 && sim_pwm(PIN_KIT_REHEAT) == 51, "TEC1-12706 on after fan-first");
  run(30);
  check(tel("ready") == "true", "ready after 10+ Pa held 30 s");
  check(accepted(cmd("\"op\":\"enter\"")), "enter accepted when ready");
}
static void s_boot_exit() {  // 준비 중에도 나가기는 됨
  boot();
  run(5);
  check(accepted(cmd("\"op\":\"exit\"")), "exit accepted before ready");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner door opens for exit");
}
static void s_fan_bad() {
  rpm = 0;
  want_dehum = 60;
  boot();
  run(60);
  check(count("fan_bad") == 1, "fan_bad told once");
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "nothing starts without the HEPA fans");
  rpm = 1150;
  run(3);
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "starts once the fans turn");
}
static void s_boot_person() {  // 켤 때 안에 사람이 있음 · 빈 방 거리를 재 두지 않음 → 나간 뒤 기준이 올라가 다음부터 맞음
  person = true;
  boot();
  run(10);
  person = false;
  run(10);
  person = true;
  run(6);
  check(tel("occ") == "true", "person seen after the base distance corrected itself");
  check(phase_is("drain") || phase_is("drain_close"), "drain opens the outer door for the person");
}

// ── 준비됨 ───────────────────────────────────────────────────
static void s_ready_lost() {
  boot_ready();
  dp = 6;
  run(8);
  check(ready_ok(), "a 8 s dip does not drop ready");
  dp = 12;
  run(1);
  dp = 6;
  run(12);
  check(!ready_ok(), "10 s below 10 Pa drops ready");
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"not_ready\""), "enter refused");
  check(sh_light_out() == LT_RED && sh_light_in() == LT_WHITE, "outer light red, inner white");
  dp = 12;
  run(25);
  check(!ready_ok(), "not ready again before 30 s");
  run(7);
  check(ready_ok(), "ready again after 30 s");
  dust = 40;
  run(12);
  check(!ready_ok(), "dust over 35 drops ready");
  dust = 5;
  run(35);
  check(ready_ok(), "ready again");
  air_on = false;
  run(6);
  check(!ready_ok(), "no values means not ready");
}
static void s_ready_door() {  // 문이 열려 차압이 0이 되어도 순서는 끊기지 않고 준비됨도 유지
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  run(2);
  person = true;
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 30), "inner opens");
  dp = 0;
  run(3);
  person = false;
  check(wait_for("seq_done", 10), "done");
  run(8);
  dp = 12;
  run(10);
  check(ready_ok(), "door openings do not drop ready");
}

// ── 들어가기 · 나가기 ────────────────────────────────────────
static void s_enter() {
  boot_ready();
  check(sh_light_out() == LT_WHITE && sh_light_in() == LT_WHITE, "both lights white when idle and ready");
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(sh_light_out() == LT_GREEN && sh_light_in() == LT_RED, "outer green, inner red");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  run(3);
  check(!saw("detected"), "the moving door is not taken for a person");
  person = true;
  check(wait_for("detected", 3), "person detected");
  check(wait_for("door_out_closed", 5), "outer door closes");
  check(!saw("blow_start"), "no blow before the interlock pause");
  check(wait_for("blow_start", 4), "blow starts");
  check(!out_open() && !in_open(), "both doors closed while blowing");
  check(!accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual refused during a sequence");
  check(wait_for("blow_end", 12), "blow ends");
  mark();
  run(2.5);
  check(!in_open(), "purge before the inner door opens");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner door opens");
  check(sh_in_open(), "flap hold signal while the inner door is open");
  run(2);
  person = false;
  check(wait_for("seq_done", 8), "seq_done");
  run(1.5);
  check(phase_is("idle") && !sh_in_open(), "idle at the end");
}
static bool lcd_says(int i, const char* up, const char* down) {
  return sim_lcd_text(i, 0) == up && sim_lcd_text(i, 1) == down;
}
static const char LCD_READY[] = "     READY      ", LCD_TAP[] = "    TAP CARD    ", LCD_ENTER[] = "     ENTER      ",
                  LCD_WAIT[] = "      WAIT      ", LCD_NONE[] = "                ";
static void s_lcd() {  // 문 위 단어 · 주소 2종 · 뽑혀도 문 순서는 그대로
  sim_lcd_plug(0, true, 0x27);
  sim_lcd_plug(1, true, 0x3F);
  boot();
  run(5);
  check(door_lcd_ok(0) && door_lcd_ok(1), "both LCDs found (0x27 and 0x3F)");
  check(lcd_says(0, LCD_WAIT, LCD_NONE) || lcd_says(0, LCD_READY, LCD_TAP), "inner LCD shows a word while starting");
  mark();
  check(wait_for("\"ready\",\"name\":\"ready\"", 70) || ready_ok(), "ready");
  run(1.2);
  check(lcd_says(0, LCD_READY, LCD_TAP) && lcd_says(1, LCD_READY, LCD_TAP), "READY / TAP CARD on both");
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  run(0.5);
  check(lcd_says(1, LCD_ENTER, LCD_NONE) && lcd_says(0, LCD_WAIT, LCD_NONE), "outer ENTER, inner WAIT");
  sim_lcd_plug(1, false);
  run(2);
  check(!door_lcd_ok(1) && door_lcd_ok(0), "unplugged LCD noticed");
  person = true;
  mark();
  check(wait_for("blow_end", 25), "sequence goes on without the outer LCD");
  person = false;
  check(wait_for("seq_done", 40), "seq_done");
  sim_lcd_plug(1, true, 0x3F);
  run(6);
  check(lcd_says(1, sh_light_out() == LT_WHITE ? LCD_READY : LCD_WAIT, sh_light_out() == LT_WHITE ? LCD_TAP : LCD_NONE), "word comes back after plugging in");
}
static void s_exit() {
  boot_ready();
  check(accepted(cmd("\"op\":\"exit\"")), "exit");
  check(sh_light_in() == LT_GREEN && sh_light_out() == LT_RED, "inner green, outer red");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner opens");
  run(1);
  person = true;
  check(wait_for("door_in_closed", 8), "inner closes");
  run(1.3);
  check(!out_open(), "sh.ilk_s pause before the outer door opens");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  check(!saw("blow_start"), "no blow on the way out");
  run(2);
  person = false;
  check(wait_for("seq_done", 8), "seq_done");
}
static void s_enter_timeout() {
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_for("seq_timeout", 30), "timeout when nobody comes");
  check(!saw("blow_start") && !saw("seq_done"), "no blow, no done");
  run(1.5);
  check(phase_is("idle"), "idle");
}
static void s_enter_back() {  // 들어왔다가 도로 나감
  boot_ready();
  cmd("\"op\":\"enter\"");
  wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5);
  run(1);
  person = true;
  check(wait_for("detected", 3), "detected");
  person = false;
  run(5);
  check(!saw("blow_start"), "no blow for an empty room");
  check(out_open(), "outer door opens again");
  check(wait_for("seq_timeout", 40), "ends by timeout");
}
static void s_enter_stays() {  // 분사 뒤 안 나감
  boot_ready();
  cmd("\"op\":\"enter\"");
  wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5);
  person = true;
  check(wait_for("seq_abort", 70), "gives up when the person stays");
  check(!saw("seq_done"), "card is not marked inside");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 6), "outer door opens to let the person out");
  run(60);
  check(out_open(), "outer door waits for the person");
  person = false;
  check(wait_phase("idle", 10), "idle after the person leaves");
}
static void s_exit_stays() {  // 나가다 멈춤 → 바깥문을 닫지 않음
  boot_ready();
  cmd("\"op\":\"exit\"");
  wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5);
  person = true;
  check(wait_for("seq_timeout", 60), "told once when leaving takes long");
  run(60);
  check(count("seq_timeout") == 1, "told only once");
  check(out_open(), "outer door stays open");
  check(sh_light_out() == LT_RED_BLINK, "light asks for help");
  person = false;
  check(wait_for("seq_done", 8), "done after the person leaves");
}
static void s_exit_queue() {
  boot_ready();
  cmd("\"op\":\"enter\"");
  wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5);
  person = true;
  run(2);
  const std::string a = cmd("\"op\":\"exit\"");
  check(accepted(a) && has(a, "\"q\":true"), "exit remembered during a sequence");
  check(has(cmd("\"op\":\"exit\""), "\"why\":\"busy\""), "second exit busy");
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"busy\""), "new enter busy");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 30), "inner opens");
  run(1);
  person = false;
  check(wait_for("seq_done", 8), "enter done");
  check(wait_for("exit_start", 3), "remembered exit starts by itself");
}

// ── 이상 ─────────────────────────────────────────────────────
static void s_jam_out() {  // 바깥문이 덜 닫힘
  boot_ready();
  cmd("\"op\":\"enter\"");
  wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5);
  jam_out = true;
  person = true;
  check(wait_for("door_jam", 12), "door_jam after two more pushes");
  check(saw("\"why\":\"out\""), "names the outer door");
  run(3);
  check(!in_open() && !saw("blow_start"), "inner stays closed, no blow");
  check(phase_is("fault") && out_open(), "fault with the outer door open (not trapped)");
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"door\""), "enter refused with door");
  person = false;
  check(accepted(cmd("\"op\":\"clear\"")), "clear accepted");
  run(10);
  check(phase_is("fault"), "comes back to fault while still jammed");
  jam_out = false;
  check(accepted(cmd("\"op\":\"clear\"")), "clear again");
  check(wait_phase("idle", 8), "idle once the door closes");
}
static void s_jam_in() {
  boot_ready();
  cmd("\"op\":\"exit\"");
  wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5);
  jam_in = true;
  person = true;
  check(wait_for("door_jam", 12), "door_jam");
  run(3);
  check(phase_is("fault") && !out_open(), "outer stays closed while the inner door is ajar (pressure)");
  jam_in = false;  // 사람이 손으로 밀어 닫음
  run(3);
  check(out_open(), "outer opens once the inner door is shut by hand");
  person = false;
  run(1);
  check(accepted(cmd("\"op\":\"clear\"")), "clear");
  check(wait_phase("idle", 8), "idle");
}
static void s_jam_boot() {  // 켤 때 안쪽 문이 덜 닫혀 있음
  jam_in = true;
  boot();
  mark();
  check(wait_for("door_jam", 12), "door_jam at power on");
  run(1);
  check(phase_is("fault"), "fault");
  cmd("\"op\":\"sp\",\"k\":\"sh.dc\",\"v\":0");
  cmd("\"op\":\"clear\"");
  check(wait_phase("idle", 8), "works with the contact switched off (sh.dc 0)");
}
static void s_stuck_out() {  // 열라고 했는데 안 열림
  boot_ready();
  cmd("\"op\":\"enter\"");
  stuck_out = true;
  check(wait_for("out_shut", 8), "told that the door did not open");
  check(wait_for("seq_timeout", 30), "ends by timeout");
}
static void s_us_dead() {
  boot_ready();
  cmd("\"op\":\"enter\"");
  wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5);
  person = true;
  wait_for("blow_start", 8);
  us_ok = false;
  check(wait_for("sensor_fault", 6), "sensor_fault");
  check(wait_for("blow_end", 1), "blow stops");
  run(3);
  check(phase_is("fault") && out_open() && !in_open(), "outer open, inner closed");
  check(has(cmd("\"op\":\"clear\""), "\"why\":\"sensor\""), "clear refused without distance");
  us_ok = true;
  person = false;
  check(wait_for("sensor_ok", 5), "sensor_ok");
  check(phase_is("fault"), "still waits for a person to clear");
  check(accepted(cmd("\"op\":\"clear\"")), "clear");
  check(wait_phase("idle", 8), "idle");
}
static void s_us_dead_boot() {  // 초음파 선이 빠진 채 켬
  us_ok = false;
  boot();
  run(8);
  check(phase_is("fault"), "fault at power on");
  check(!in_open(), "inner closed");
}
static void s_drain_idle() {  // 순서 밖에서 안에 사람이 보임
  boot_ready();
  person = true;
  check(wait_for("drain_start", 5), "drain starts");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  check(sh_light_out() == LT_RED_BLINK && sh_light_in() == LT_RED, "outer light blinks for the person inside");
  person = false;
  check(wait_phase("idle", 8), "idle");
}
static void s_drain_clear() {  // 빈 방인데 사람으로 보임 (물건이 놓임 · 센서가 틀어짐)
  boot_ready();
  empty_cm = 12;
  check(wait_for("drain_start", 5), "drain");
  run(30);
  check(out_open(), "waits");
  check(accepted(cmd("\"op\":\"clear\"")), "clear measures the empty room again");
  check(wait_phase("idle", 8), "idle");
  run(5);
  check(phase_is("idle"), "stays idle");
}
static void s_estop() {
  want_dehum = 60;
  boot_ready();
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "dehum on");
  cmd("\"op\":\"enter\"");
  wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5);
  person = true;
  wait_for("blow_start", 8);
  run(1);
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  check(!sh_blow() && sim_pwm(PIN_KIT_DEHUM) == 0, "blow and TEC1-12706 off at once");
  check(saw("seq_abort"), "seq_abort");
  check(sh_light_out() == LT_RED_BLINK && sh_light_in() == LT_RED_BLINK, "lights blink");
  run(5);
  check(!accepted(cmd("\"op\":\"exit\"")), "exit refused during estop");
  mark();
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  check(saw("to_auto"), "back to auto");
  run(5);
  check(phase_is("drain") || out_open(), "person inside is let out after reset");
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "TEC1-12706 waits for fan-first after reset");
  person = false;
  run(28);
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "starts after 30 s");
}
static void s_estop_moving() {  // 문이 움직이는 중에 정지 요청
  boot_ready();
  cmd("\"op\":\"enter\"");
  run(0.4);
  cmd("\"op\":\"estop\"");
  run(2);
  check(tel("door_out") == "\"moving\"", "position unknown after a cut move");
  cmd("\"op\":\"reset\"");
  check(wait_phase("idle", 10), "doors close and idle after reset");
}
static void s_manual() {
  boot_ready();
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1")), "open outer by hand");
  check(has(cmd("\"op\":\"set\",\"k\":\"sh.door_in\",\"v\":1"), "\"why\":\"interlock\""), "inner refused while outer open");
  run(3);
  check(has(cmd("\"op\":\"clear\""), "\"why\":\"bad_mode\""), "clear only in auto");
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"auto\"")), "auto");
  check(wait_phase("idle", 10), "doors close first, then idle");
  cmd("\"op\":\"mode\",\"v\":\"manual\"");
  cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1");
  mark();
  pi_ping = false;
  pi_env = false;
  run(5);
  check(saw("link_lost") && mode_get() == MODE_AUTO, "manual ends when the Pi is gone");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_CLOSED_DEG, 6), "door closes by itself");
}
static void s_sp() {
  boot_ready();
  check(accepted(cmd("\"op\":\"sp\",\"k\":\"sh.ilk_s\",\"v\":2")), "sh.ilk_s");
  check(accepted(cmd("\"op\":\"sp\",\"k\":\"sh.purge_s\",\"v\":0")), "sh.purge_s");
  check(has(cmd("\"op\":\"sp\",\"k\":\"sh.ilk_s\",\"v\":0.2"), "\"why\":\"range\""), "sh.ilk_s range");
  check(has(cmd("\"op\":\"sp\",\"k\":\"sh.dc\",\"v\":0.5"), "\"why\":\"range\""), "sh.dc 0 or 1");
  check(has(cmd("\"op\":\"clear\""), "\"why\":\"bad_mode\""), "clear in idle refused");
}

// ── 온습도 값 ────────────────────────────────────────────────
static void s_env() {
  boot();
  run(20);
  float t, h;
  check(env_get(millis(), &t, &h) == ENV_MAIN && fabsf(t - 22.0f) < 0.1f, "main value from the Pi");
  pi_env = false;
  run(9);
  check(env_get(millis(), &t, &h) == ENV_MAIN, "main kept for 10 s");
  run(4);
  check(env_get(millis(), &t, &h) == ENV_BACKUP, "S2 after 10 s");
  check(saw("\"why\":\"backup\""), "told");
  check(fabsf(t - 22.0f) < 0.2f && fabsf(h - 45.0f) < 0.5f, "no jump: learned difference applied");
  s2_on = false;
  run(12);
  check(env_get(millis(), &t, &h) == ENV_NONE && isnan(t), "none when both are gone");
  want_dehum = 60;
  run(30);
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "TEC1-12706 rests without a room value");
  pi_env = true;
  run(3);
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "back with the value");
  mark();
  rx += "{\"op\":\"env\",\"t\":21.5}\n";
  run(0.2);
  check(saw("bad_line"), "env without h is a bad line");
  mark();
  rx += "{\"op\":\"env\",\"t\":300,\"h\":45}\n";
  run(0.2);
  check(saw("bad_line"), "impossible value refused");
}

// ── TEC1-12706 보호 ──────────────────────────────────────────
static void report_kit(const char* what) {
  printf("  %s: hot max %.0fC · S11 %.1fC · S12 %.1fC\n", what, dehum.max_hot, dehum.cold, reheat.hot);
}
static void kits_on(float d, float r, double s) {
  boot();
  run(31);
  want_dehum = d;
  want_reheat = r;
  mark();
  run(s);
}
static void s_kit_normal() {
  kits_on(100, 100, 1800);
  check(sim_pwm(PIN_KIT_DEHUM) == 204, "100 asked, 80 given");
  check(sim_pwm(PIN_KIT_REHEAT) == 77, "100 asked, 30 given");
  check(!saw("kit_dehum_off") && !saw("kit_reheat_off"), "no false stop in 30 minutes");
  report_kit("normal 30 min");
  check(dehum.max_hot < 60, "hot side under 60C");
}
static void s_kit_fan_run() {  // 돌다가 큰 팬이 멈춤
  for (int i = 0; i < 1; i++) kits_on(80, 0, 600);
  const uint32_t t0 = millis();
  dehum.r_hot = r_dead;
  check(wait_for("kit_fan_off", 240), "stops after the big fan dies");
  printf("  stopped after %.0f s\n", (millis() - t0) / 1000.0);
  run(300);
  report_kit("fan dies at 80%");
  check(dehum.max_hot < 75, "hot side stays under 75C");
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "stays off");
}
static void s_kit_fan_run_low() {  // 40%에서
  kits_on(40, 0, 600);
  dehum.r_hot = r_dead;
  const bool stopped = wait_for("kit_fan_off", 900);
  run(300);
  report_kit(stopped ? "fan dies at 40%, stopped" : "fan dies at 40%, kept on");
  check(dehum.max_hot < 75, "hot side stays under 75C");
}
static void s_kit_fan_run_mid() {  // 60%에서
  kits_on(60, 0, 600);
  dehum.r_hot = r_dead;
  check(wait_for("kit_fan_off", 900), "stops");
  run(300);
  report_kit("fan dies at 60%");
  check(dehum.max_hot < 75, "hot side stays under 75C");
}
static void s_kit_fan_cycle() {  // 큰 팬이 멈춘 채 켜고 끄기를 되풀이
  dehum.r_hot = r_dead;
  kits_on(0, 0, 10);
  for (int i = 0; i < 40; i++) {
    want_dehum = i % 2 ? 0.0f : 80.0f;
    run(60);
  }
  check(saw("kit_dehum_off"), "stops in the end");
  report_kit("fan dead, 60 s on / 60 s off");
  check(dehum.max_hot < 75, "hot side stays under 75C");
}
static void s_kit_fan_step() {  // 큰 팬이 멈춘 뒤 출력이 오르내림
  kits_on(60, 0, 600);
  dehum.r_hot = r_dead;
  for (int i = 0; i < 30; i++) {
    want_dehum = i % 2 ? 35.0f : 75.0f;
    run(30);
  }
  check(saw("kit_dehum_off"), "stops in the end");
  report_kit("fan dies while the output moves");
  check(dehum.max_hot < 75, "hot side stays under 75C");
}
static void s_kit_fan_start() {  // 처음부터 큰 팬이 안 돎
  dehum.r_hot = r_dead;
  kits_on(80, 0, 600);
  check(saw("kit_fan_off") || saw("kit_no_cool"), "stops when the fan never turned");
  report_kit("fan never turned");
  check(dehum.max_hot < 75, "hot side stays under 75C");
}
static void s_kit_no_tec() {  // 선이 빠짐
  dehum.tec_ok = false;
  kits_on(60, 0, 170);
  check(!saw("kit_no_cool"), "waits 3 minutes");
  run(20);
  check(saw("kit_no_cool"), "says it does not cool");
}
static void s_kit_steps() {  // 온습도 모듈이 출력을 오르내림
  kits_on(80, 0, 300);
  static const float P[] = {30, 60, 20, 80, 0, 50, 10, 80, 40, 0, 80, 25, 70};
  for (float p : P) {
    want_dehum = p;
    run(120);
  }
  for (int i = 0; i < 40; i++) {
    want_dehum = i % 2 ? 0.0f : 80.0f;
    run(45);
  }
  check(!saw("kit_dehum_off"), "no false stop while the output moves");
  report_kit("output moving");
}
static void s_kit_room() {  // 방이 더워짐 (문을 열어 둠 · 사람)
  kits_on(60, 20, 300);
  for (int i = 0; i < 60; i++) {
    room += 0.12;
    run(10);
  }
  check(!saw("kit_dehum_off"), "no false stop while the room warms by 7K in 10 minutes");
  pi_env = false;
  run(300);
  check(!saw("kit_dehum_off"), "no false stop when the main sensor goes away");
  pi_env = true;
  run(60);
  check(!saw("kit_dehum_off"), "no false stop when it returns");
}
static void s_kit_ntc() {
  kits_on(60, 20, 120);
  ntc_force[0] = 1023;  // 끊김
  run(2);
  check(saw("ntc_bad") && sim_pwm(PIN_KIT_DEHUM) == 0, "S11 cut: dehum off");
  check(sim_pwm(PIN_KIT_REHEAT) == 51, "reheat goes on");
  ntc_force[1] = 0;  // 붙음
  run(2);
  check(sim_pwm(PIN_KIT_REHEAT) == 0, "S12 shorted: reheat off");
  check(has(cmd("\"op\":\"sp\",\"k\":\"th.kit_ok\",\"v\":1"), "\"why\":\"not_ready\""), "not unlocked while broken");
  ntc_force[0] = ntc_force[1] = -1;
  run(5);
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "stays off until a person says ok");
  check(accepted(cmd("\"op\":\"sp\",\"k\":\"th.kit_ok\",\"v\":1")), "unlock");
  run(1);
  check(sim_pwm(PIN_KIT_DEHUM) == 153 && sim_pwm(PIN_KIT_REHEAT) == 51, "both on again");
}
static void s_kit_reheat_hot() {  // 재가열 큰 팬이 멈춤
  kits_on(0, 30, 300);
  reheat.r_hot = 3.5;
  const bool off = wait_for("too_hot", 1200);
  printf("  S12 now %.0fC, max %.0fC, %s\n", reheat.hot, reheat.max_hot, off ? "stopped at 50C" : "never reached 50C at 30%");
  check(reheat.max_hot < 55, "reheat sink stays under 55C");
}
static void s_kit_frost() {
  room = 9;
  dehum.cold = dehum.hot = 9;
  dehum.r_cold = 1.6;  // 바람이 약함
  kits_on(80, 0, 900);
  check(saw("\"frost\""), "rests when S11 stays under 0C");
  check(saw("frost_end"), "starts again over 3C");
  check(!saw("kit_dehum_off"), "frost is not a lock");
  report_kit("cold room");
}
static void s_kit_stuck() {  // AOD4184가 붙어 버림
  kits_on(60, 0, 300);
  dehum.fet_short = true;
  want_dehum = 0;
  run(420);
  check(saw("kit_stuck"), "says the output will not turn off");
}
static void s_kit_unlock_hot() {
  const double r_run = dehum.r_hot;
  kits_on(80, 0, 600);
  dehum.r_hot = r_dead;
  wait_for("kit_fan_off", 240);
  dehum.r_hot = r_run;
  run(300);
  check(accepted(cmd("\"op\":\"sp\",\"k\":\"th.kit_ok\",\"v\":1")), "unlock after it cooled");
  mark();
  run(900);
  check(!saw("kit_dehum_off") && sim_pwm(PIN_KIT_DEHUM) == 204, "runs normally after unlock");
}

// ── 누수 ─────────────────────────────────────────────────────
static void s_leak() {
  boot();
  run(10);
  check(!leak_wet() && !saw("\"leak\""), "dry");
  wet = true;
  run(4);
  check(leak_wet() && count("\"name\":\"leak\"") == 1, "leak told once");
  wet = false;
  run(5);
  check(leak_wet(), "stays wet until 10 s dry");
  run(8);
  check(!leak_wet() && saw("leak_ok"), "leak_ok");
}
static void s_long() {  // 50일 (millis 넘침 없이도 하루 남짓은 봄): 가만히 6시간
  want_dehum = 50;
  want_reheat = 20;
  boot_ready();
  run(6 * 3600);
  check(!saw("drain_start") && !saw("not_ready") && !saw("kit_dehum_off") && !saw("kit_reheat_off"), "6 quiet hours without a false alarm");
  check(accepted(cmd("\"op\":\"enter\"")), "still accepts enter");
}

static uint32_t seed = 1;
static uint32_t rnd(uint32_t n) {  // 0 ~ n-1
  seed = seed * 1103515245u + 12345u;
  return (seed >> 16) % n;
}
static void s_random() {  // 아무 순서로 명령 · 고장을 섞음 → 늘 지킬 것(rules)과, 다 고친 뒤 대기로 돌아오는지
  static const char* const C[] = {
    "\"op\":\"enter\"", "\"op\":\"enter\"", "\"op\":\"exit\"", "\"op\":\"exit\"", "\"op\":\"clear\"", "\"op\":\"estop\"", "\"op\":\"reset\"", "\"op\":\"reset\"",
    "\"op\":\"mode\",\"v\":\"manual\"", "\"op\":\"mode\",\"v\":\"auto\"", "\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1", "\"op\":\"set\",\"k\":\"sh.door_in\",\"v\":1",
    "\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":0", "\"op\":\"set\",\"k\":\"sh.door_in\",\"v\":0", "\"op\":\"set\",\"k\":\"sh.blow\",\"v\":1"};
  boot();
  want_dehum = 60;
  want_reheat = 20;
  for (int round = 0; round < 12; round++) {
    for (int i = 0; i < 60; i++) {
      const uint32_t k = rnd(24);
      if (k < 15) cmd(C[k]);
      else if (k < 18) person = !person;
      else if (k == 18) jam_out = !jam_out;
      else if (k == 19) jam_in = !jam_in;
      else if (k == 20) us_ok = !us_ok;
      else if (k == 21) dp = dp > 10 ? 3.0f : 12.0f;
      else if (k == 22) pi_ping = pi_env = !pi_ping;
      else rpm = rpm > 0 ? 0.0f : 1150.0f;
      run(0.1 * (double)(1 + rnd(60)));
    }
    person = jam_out = jam_in = false;  // 다 고침
    us_ok = pi_ping = pi_env = true;
    dp = 12;
    rpm = 1150;
    run(3);
    if (mode_get() == MODE_ESTOP) check(accepted(cmd("\"op\":\"reset\"")), "reset");
    if (mode_get() == MODE_MANUAL) {
      cmd("\"op\":\"set\",\"k\":\"sh.blow\",\"v\":0");
      run(1);
      cmd("\"op\":\"mode\",\"v\":\"auto\"");
    }
    run(75);
    if (phase_is("fault") || phase_is("drain")) check(accepted(cmd("\"op\":\"clear\"")), "clear after everything is fixed");
    run(75);
    if (phase_is("drain")) check(accepted(cmd("\"op\":\"clear\"")), "clear again (empty room measured with someone in it)");
    run(60);
    check(phase_is("idle"), "back to idle");
    check(sim_pwm(PIN_KIT_DEHUM) > 0 || kit_lock_why(KIT_DEHUM), "TEC1-12706 works again");
    check(accepted(cmd("\"op\":\"enter\"")), "enter works again");
    run(40);
  }
}

struct Scenario {
  const char* name;
  void (*fn)();
};
static const Scenario ALL[] = {
  {"boot", s_boot}, {"boot_exit", s_boot_exit}, {"boot_person", s_boot_person}, {"fan_bad", s_fan_bad},
  {"ready_lost", s_ready_lost}, {"ready_door", s_ready_door},
  {"enter", s_enter}, {"lcd", s_lcd}, {"exit", s_exit}, {"enter_timeout", s_enter_timeout}, {"enter_back", s_enter_back},
  {"enter_stays", s_enter_stays}, {"exit_stays", s_exit_stays}, {"exit_queue", s_exit_queue},
  {"jam_out", s_jam_out}, {"jam_in", s_jam_in}, {"jam_boot", s_jam_boot}, {"stuck_out", s_stuck_out},
  {"us_dead", s_us_dead}, {"us_dead_boot", s_us_dead_boot}, {"drain_idle", s_drain_idle}, {"drain_clear", s_drain_clear},
  {"estop", s_estop}, {"estop_moving", s_estop_moving}, {"manual", s_manual}, {"sp", s_sp},
  {"env", s_env},
  {"kit_normal", s_kit_normal}, {"kit_fan_run", s_kit_fan_run}, {"kit_fan_run_mid", s_kit_fan_run_mid},
  {"kit_fan_run_low", s_kit_fan_run_low},
  {"kit_fan_start", s_kit_fan_start}, {"kit_fan_cycle", s_kit_fan_cycle}, {"kit_fan_step", s_kit_fan_step}, {"kit_no_tec", s_kit_no_tec}, {"kit_steps", s_kit_steps}, {"kit_room", s_kit_room},
  {"kit_ntc", s_kit_ntc}, {"kit_reheat_hot", s_kit_reheat_hot}, {"kit_frost", s_kit_frost}, {"kit_stuck", s_kit_stuck},
  {"kit_unlock_hot", s_kit_unlock_hot},
  {"leak", s_leak}, {"long", s_long}, {"random", s_random},
};

int main(int argc, char** argv) {
  const char* name = nullptr;
  for (int i = 1; i < argc; i++) {
    if (!strcmp(argv[i], "-v")) verbose = true;
    else if (!strcmp(argv[i], "--rh") && i + 1 < argc) dehum.r_hot = reheat.r_hot = atof(argv[++i]);
    else if (!strcmp(argv[i], "--seed") && i + 1 < argc) seed = (uint32_t)atoi(argv[++i]);
    else if (!strcmp(argv[i], "--rdead") && i + 1 < argc) r_dead = atof(argv[++i]);
    else if (!strcmp(argv[i], "--rc") && i + 1 < argc) dehum.r_cold = reheat.r_cold = atof(argv[++i]);
    else if (!strcmp(argv[i], "--list")) {
      for (const Scenario& s : ALL) printf("%s\n", s.name);
      return 0;
    } else name = argv[i];
  }
  for (const Scenario& s : ALL) {
    if (!name || strcmp(name, s.name)) continue;
    s.fn();
    printf("%s %s (%d/%d · %.0f s)\n", fails ? "FAIL" : "ok  ", s.name, checks - fails, checks, millis() / 1000.0);
    return fails ? 1 : 0;
  }
  fprintf(stderr, "scenario-test --list | <name> [-v]\n");
  return 2;
}
