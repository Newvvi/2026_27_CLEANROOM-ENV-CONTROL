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
#include "../../main/src/integration/servos.h"
#include "sim.h"
#include "sim_lcd.h"
#include <Servo.h>
#include <cmath>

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
static std::vector<uint64_t> lcd_starts;  // SCL은 보내기를 시작할 때만 읽음

uint64_t sim_now_us() { return vt_us; }
void sim_sleep_ms(int ms) { vt_us += (uint64_t)ms * 1000ULL; }
static uint32_t rx_cost_us = 0;  // 줄을 받아 읽는 데 걸리는 시간 (0 = 시간이 안 감)
int sim_recv(sim_sock s, uint8_t* buf, int cap) {
  (void)s;
  const int n = (int)rx.size() < cap ? (int)rx.size() : cap;
  memcpy(buf, rx.data(), (size_t)n);
  rx.erase(0, (size_t)n);
  if (n > 0) vt_us += rx_cost_us;  // 실제 보드처럼 loop 도중에도 millis()가 감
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
static bool stop_btn = false;      // 비상 정지 시연 버튼을 누름
static bool lcd_sda_gnd = false;   // 바깥문 LCD의 SDA 선이 GND에 닿음
static int leak_adc = -1;          // 0~1023이면 A3를 그 값으로 (덜 마른 물받이)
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
  if (pin == PIN_LCD_IN_SCL) lcd_starts.push_back(vt_us);  // 안쪽 LCD에 보내기 시작한 때
  if (pin == PIN_LCD_OUT_SDA && lcd_sda_gnd) return LOW;
  if (pin == PIN_STOP_BTN) return stop_btn ? LOW : HIGH;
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
  if (pin == PIN_LEAK) return leak_adc >= 0 ? leak_adc : (wet ? 350 : 1023);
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
                  LCD_WAIT[] = "      WAIT      ", LCD_NONE[] = "                ",
                  LCD_ERROR[] = "     ERROR      ", LCD_CALL[] = "   CALL STAFF   ";
static void s_lcd() {  // 문 안내 단어 · 주소 2종 · 뽑혀도 문 순서는 그대로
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
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  run(1);
  check(lcd_says(0, LCD_ERROR, LCD_CALL) && lcd_says(1, LCD_ERROR, LCD_CALL), "ERROR / CALL STAFF on both");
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

static void s_estop_exit_q() {  // 나가기를 예약한 뒤 정지 요청 → 다시 켜도 예약이 살아나면 안 됨
  boot_ready();
  cmd("\"op\":\"enter\"");
  wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5);
  person = true;
  check(wait_for("blow_start", 8), "blow starts");
  check(has(cmd("\"op\":\"exit\""), "\"q\":true"), "exit remembered");
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  person = false;
  run(3);
  mark();
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  run(10);
  check(!saw("exit_start"), "old exit request does not start after reset");
  check(!in_open() && phase_is("idle"), "inner door stays closed");
}

static void s_reset_manual() {  // 안쪽 문이 열린 채 정지 → reset 바로 뒤 수동
  boot_ready();
  cmd("\"op\":\"exit\"");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner opens");
  run(0.5);
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  run(1);
  mark();
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual right after reset");
  run(4);
  check(!in_open(), "inner door really closed");
  check(tel("door_in") == "\"closed\"", "inner door reported closed");
  check(!saw("door_jam"), "no false door_jam");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1")), "outer door may open");
}

static void s_us_flicker() {  // 거리 값이 0.5초만 돌아왔다가 다시 끊김
  boot_ready();
  person = true;
  us_ok = false;
  check(wait_for("sensor_fault", 6), "sensor_fault");
  run(4);
  check(out_open(), "outer open for the person");
  mark();
  us_ok = true;
  run(0.5);
  us_ok = false;
  const std::string a = cmd("\"op\":\"clear\"");
  run(1.5);
  check(!saw("sensor_ok"), "half a second of values is not a recovery");
  check(has(a, "\"why\":\"sensor\""), "clear refused");
  check(out_open(), "outer door does not close on the person");
}

static void s_exit_late_back() {  // 늦게 나간 뒤 바깥문이 닫히는 사이 도로 들어옴 → 완료로 치지 않고 바깥문을 다시 엶
  boot_ready();
  check(accepted(cmd("\"op\":\"exit\"")), "exit");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner opens");
  person = true;
  check(wait_for("seq_timeout", 60), "leaving takes long");
  check(out_open(), "outer door still open after the timeout");
  person = false;
  check(wait_for("\"left\"", 5), "person leaves");
  person = true;  // 문이 닫히는 사이 되돌아옴
  mark();
  check(wait_for("door_out_closed", 5), "outer door closes");
  mark();
  check(wait_for("door_out_open", 4), "outer door opens again for the person inside");
  check(!saw("seq_done"), "exit is not done while the person is inside");
  check(!in_open(), "inner door stays closed");
  person = false;
  check(wait_for("seq_done", 8), "done after the person really leaves");
}

static void s_enter_return() {  // 안쪽 문이 닫히는 사이 도로 들어옴 → 완료로 치지 않고 안쪽 문을 다시 엶
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  person = true;
  check(wait_for("blow_end", 25), "blow ends");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 8), "inner door opens");
  run(1);
  mark();
  person = false;
  check(wait_for("\"name\":\"left\"", 5), "left");
  run(0.2);
  person = true;  // 문이 움직이는 동안 되돌아옴
  check(wait_for("door_in_closed", 5), "inner door closes");
  mark();
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner door opens again for the person who came back");
  check(!saw("seq_done"), "not done while a person is inside");
  check(!out_open(), "outer door stays closed");
  run(1);
  person = false;
  check(wait_for("seq_done", 8), "seq_done after the person really leaves");
  check(count("seq_done") == 1, "done only once");
  run(1.5);
  check(phase_is("idle"), "idle at the end");
}

static void s_fault_in_ajar() {  // 초음파 고장으로 바깥문이 열려 있는데 안쪽 문이 살짝 밀려 열림 (에어샤워실.md 3장: 안쪽 문이 덜 닫혔으면 바깥문 닫힘)
  boot_ready();
  us_ok = false;
  check(wait_for("sensor_fault", 6), "sensor_fault");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens in fault while the inner door is closed");
  run(1);
  check(phase_is("fault") && out_open(), "fault with the outer door open");
  jam_in = true;
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_CLOSED_DEG, 5), "outer closes when the inner door comes ajar during fault");
  check(wait_for("door_jam", 12), "door_jam after two more pushes");
  run(1.2);
  check(phase_is("fault") && tel("door_in") == "\"ajar\"" && tel("door_out") == "\"closed\"", "inner ajar, outer closed");
  jam_in = false;  // 사람이 손으로 밀어 닫음
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens again once the inner door is shut");
}

static void s_ajar_other_open() {  // 바깥문이 열려 있는 동안 닫혀 있던 안쪽 문이 벌어짐 → 정지가 아니라 door_jam · 바깥문을 닫음
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  run(1);
  mark();
  jam_in = true;
  run(6);
  check(!saw("\"trip\"") && mode_get() == MODE_AUTO, "an ajar door does not end in an emergency stop");
  check(saw("door_jam") && saw("\"why\":\"in\""), "door_jam names the inner door");
  check(phase_is("fault"), "fault");
  check(sim_servo_angle(PIN_DOOR_OUT) == DOOR_OUT_CLOSED_DEG && !in_open(), "outer closes while the inner door is ajar");
  jam_in = false;
  run(3);
  check(out_open(), "outer opens once the inner door is shut by hand");
  check(accepted(cmd("\"op\":\"clear\"")), "clear");
  check(wait_phase("idle", 8), "idle");
}

static void s_manual_auto_exit() {  // 수동으로 연 바깥문이 닫히는 사이 사람이 들어오고, 안에서 나가기를 누름
  boot_ready();
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1")), "open outer by hand");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer open");
  run(2);
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"auto\"")), "auto");
  run(0.1);
  person = true;  // 닫히는 문으로 들어옴
  mark();
  cmd("\"op\":\"exit\"");  // 바로 시작하든 기다리게 하든 상관없음
  bool inner_opened = false;
  for (int i = 0; i < 200; i++) {
    run(0.05);
    if (sim_servo_angle(PIN_DOOR_IN) != DOOR_IN_CLOSED_DEG) inner_opened = true;
  }
  check(!inner_opened, "inner door stays shut for a person who came in from outside");
  check(saw("drain_start") && out_open(), "outer door opens again to let the person out");
}

static void s_enter_us_gap() {  // 들어온 뒤 문이 닫힌 사이 거리 값이 3초보다 짧게 끊김 → 모르면 "사람 있음"으로 보고 순서를 이어 감
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  run(1);
  person = true;
  check(wait_for("detected", 3), "person detected");
  check(wait_for("door_out_closed", 5), "outer door closes");
  mark();
  run(0.8);
  us_ok = false;
  run(1.6);
  check(tel("dist_cm") == "null" && tel("occ") == "true", "unknown distance counts as someone inside");
  us_ok = true;
  run(1);
  check(!saw("sensor_fault"), "a short gap is not a sensor fault");
  check(saw("blow_start"), "blow starts for the person inside");
  check(!out_open() && !saw("door_out_open"), "outer door does not open again with the person inside");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 25), "inner door opens after the blow");
  run(1);
  person = false;
  check(wait_for("seq_done", 8), "seq_done");
}

static void s_fault_drops_exit() {  // 기억해 둔 나가기는 이상이 나면 버림 → 고친 뒤 안쪽 문이 저절로 열리지 않음
  boot_ready();
  cmd("\"op\":\"enter\"");
  wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5);
  person = true;
  check(wait_for("blow_start", 8), "blow starts");
  check(has(cmd("\"op\":\"exit\""), "\"q\":true"), "exit remembered during the sequence");
  us_ok = false;
  check(wait_for("sensor_fault", 6), "sensor_fault");
  check(wait_for("seq_abort", 1), "sequence aborted");
  run(3);
  us_ok = true;
  person = false;
  check(wait_for("sensor_ok", 5), "sensor_ok");
  mark();
  check(accepted(cmd("\"op\":\"clear\"")), "clear");
  check(wait_phase("idle", 8), "idle after clear");
  bool opened = false;
  for (int i = 0; i < 100; i++) {
    run(0.1);
    if (in_open()) opened = true;
  }
  check(!opened, "inner door does not open by itself after clear");
  check(!saw("exit_start"), "old exit does not start after clear");
  check(accepted(cmd("\"op\":\"enter\"")), "new enter accepted after clear");
}

static void s_long_wait() {  // 65초가 넘는 기다림 설정 (범위 5~120초)도 그 시간만큼 문을 열어 둠
  boot_ready();
  check(accepted(cmd("\"op\":\"sp\",\"k\":\"sh.wait_s\",\"v\":70")), "sh.wait_s 70 accepted");
  check(accepted(cmd("\"op\":\"sp\",\"k\":\"sh.leave_s\",\"v\":70")), "sh.leave_s 70 accepted");
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  run(60);
  check(out_open() && !saw("seq_timeout"), "outer door still waits after 60 s of 70 s");
  person = true;
  check(wait_for("blow_start", 10), "late person still gets the blow");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 25), "inner door opens");
  run(60);
  check(in_open() && !saw("seq_abort"), "inner door still waits after 60 s of 70 s");
  person = false;
  check(wait_for("seq_done", 8), "seq_done");
}

static void s_flap_hold_closing() {  // 안쪽 문이 닫히는 중에도 플랩을 멈추는 신호가 이어짐 (firmware/main/README.md sh_in_open)
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  person = true;
  check(wait_for("blow_end", 25), "blow ends");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 10), "inner door opens");
  run(2);
  person = false;
  mark();
  const uint32_t t0 = millis();
  while (sim_servo_angle(PIN_DOOR_IN) != DOOR_IN_CLOSED_DEG && millis() - t0 < 10000) run(0.02);
  check(sim_servo_angle(PIN_DOOR_IN) == DOOR_IN_CLOSED_DEG, "inner door starts closing");
  run(0.3);
  check(sim_digital_in(PIN_DC_IN, millis()) == HIGH && !saw("door_in_closed"), "inner door is still on its way");
  check(sh_in_open(), "flap hold signal while the inner door is closing");
  check(wait_for("door_in_closed", 3), "inner door closed");
  run(0.2);
  check(!sh_in_open(), "flap hold signal ends once the inner door is closed");
}

static void s_purge_left() {  // 화면의 남은 시간(left_s) = 분사 + 쉬기 (메시지 형식 5 · 6장)
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  person = true;
  check(wait_for("blow_start", 12), "blow starts");
  run(1.1);  // tel은 1초마다
  const int at_blow = atoi(tel("left_s").c_str());
  check(phase_is("in_blow") && at_blow >= 11 && at_blow <= 13, "left_s counts blow 10 s + purge 3 s");
  check(wait_for("blow_end", 12), "blow ends");
  run(1.1);
  const int at_purge = atoi(tel("left_s").c_str());
  check(phase_is("in_blow") && tel("blow") == "false" && !in_open(), "purging with the inner door closed");
  check(at_purge >= 1 && at_purge <= 3, "left_s still counts down during the purge");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner door opens after the purge");
}

static void s_manual_drops_exit() {  // 기억해 둔 나가기는 수동으로 바꾸면 버려짐 → 자동으로 돌아와도 문이 저절로 열리지 않음
  boot_ready();
  person = true;
  check(wait_for("drain_start", 5), "drain starts");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  const std::string a = cmd("\"op\":\"exit\"");
  check(accepted(a) && has(a, "\"q\":true"), "exit remembered during drain");
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  person = false;
  run(3);
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":0")), "close outer by hand");
  run(3);
  mark();
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"auto\"")), "auto");
  bool opened = false;
  for (int i = 0; i < 100; i++) {
    run(0.1);
    if (in_open()) opened = true;
  }
  check(!saw("exit_start"), "old exit does not start after manual");
  check(!opened, "inner door stays closed after manual");
  check(phase_is("idle"), "idle after manual");
  check(accepted(cmd("\"op\":\"enter\"")), "enter accepted after manual");
}

static void s_jam_in_clear_push() {  // 걸린 물건을 치웠지만 안쪽 문은 덜 닫힌 채 → clear 뒤 서보가 다시 밀어야 닫힘
  boot_ready();
  cmd("\"op\":\"exit\"");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner opens");
  jam_in = true;
  person = true;
  check(wait_for("door_jam", 12), "door_jam");
  run(2);
  check(phase_is("fault"), "fault");
  person = false;  // 청정 구역으로 돌아감 · 물건은 치웠지만 문은 저절로 닫히지 않음
  run(2);
  mark();
  check(accepted(cmd("\"op\":\"clear\"")), "clear");
  double pushed = 0;  // 안쪽 문 서보가 움직인 시간
  for (int i = 0; i < 160 && jam_in; i++) {
    run(0.05);
    pushed = sh_in_open() ? pushed + 0.05 : 0;
    if (pushed >= 0.5) jam_in = false;  // 서보가 밀어서 닫힘
  }
  check(!jam_in, "inner door is pushed again after clear");
  check(wait_phase("idle", 8), "idle after the push shuts the inner door");
  check(!saw("door_jam"), "no new door_jam");
  check(accepted(cmd("\"op\":\"exit\"")), "exit works again");
}

static void s_us_short_far() {  // 빈 방보다 먼 값이 1초만 나오면 빈 방 거리로 배우지 않음 → 기준(5cm)보다 덜 가까워진 것은 사람이 아님
  boot_ready();
  for (int i = 0; i < 6; i++) {
    empty_cm = 18.4;
    run(10);
    check(phase_is("idle"), "idle with the empty room");
    mark();
    empty_cm = 18.1;  // 빈 방 거리가 조금 줄어듦
    run(4);
    empty_cm = 18.75;  // 1초만 멀게 (US_RISE_MS 2초보다 짧게)
    run(1);
    empty_cm = 13.4;  // 빈 방 18.1cm보다 4.7cm 가까움 (sh.occ_cm 5cm보다 작음)
    run(4);
    check(!saw("drain_start") && !out_open(), "outer door stays closed for a change under sh.occ_cm");
  }
  check(accepted(cmd("\"op\":\"enter\"")), "enter accepted with nobody inside");
}

static bool sh_occupied_tel() {  // 지금의 occ (화면에 나가는 값 그대로)
  StaticJsonDocument<512> d;
  sh_tel(d.to<JsonObject>());
  return d["occ"].as<bool>();
}
static void s_exit_occupied_idle() {  // 대기 중 안에 사람이 막 보인 때 나가기 → 먼저 바깥으로 내보낸 뒤 나가는 순서
  boot_ready();
  person = true;
  for (int i = 0; i < 60 && !sh_occupied_tel(); i++) run(0.05);
  check(sh_occupied_tel() && !saw("drain_start"), "person seen, drain not started yet");
  const std::string a = cmd("\"op\":\"exit\"");
  check(accepted(a) && has(a, "\"q\":true"), "exit remembered while someone is inside");
  bool inner_moved = false;
  for (int i = 0; i < 160; i++) {
    run(0.05);
    if (sim_servo_angle(PIN_DOOR_IN) != DOOR_IN_CLOSED_DEG) inner_moved = true;
  }
  check(!inner_moved, "inner door stays closed while the person is inside");
  check(saw("drain_start") && out_open(), "outer door opens to let the person out");
  check(!saw("exit_start"), "exit waits until the room is empty");
  person = false;
  check(wait_for("exit_start", 10), "remembered exit starts once the room is empty");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner opens for the exit");
}

static void s_long_line() {  // 너무 긴 줄 하나는 그 줄만 버림 → 다음 명령과 비상 정지는 그대로 됨
  want_dehum = 60;
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  person = true;
  check(wait_for("blow_start", 8), "blow starts");
  run(1);
  mark();
  rx += "{\"id\":900,\"op\":\"enter\",\"k\":\"" + std::string(80, 'x') + "\"}\n";
  run(0.2);
  check(count("\"why\":\"too_long\"") == 1, "long line told once");
  check(sh_blow() && sim_pwm(PIN_KIT_DEHUM) > 0, "long line changes nothing");
  check(accepted(cmd("\"op\":\"estop\"")), "estop accepted after a long line");
  check(mode_get() == MODE_ESTOP && !sh_blow() && sim_pwm(PIN_KIT_DEHUM) == 0, "blow and TEC1-12706 off at once");
  run(3);
  check(count("\"why\":\"too_long\"") == 1, "later lines are not called too long");
}

// 깨진 줄 하나는 그 줄만 버림 → 다음 줄부터 연결 · 명령 · 비상 정지가 그대로 됨 (메시지 형식 문서: 깨진 줄은 실행하지 않음)
static void s_noise_line() {
  boot_ready();
  mark();
  rx += "{\"op\":\"pi\xC3\xA9ng\"}\n";  // 잡음으로 ASCII가 아닌 글자가 섞임
  run(0.2);
  check(count("\"name\":\"bad_line\"") == 1, "noisy line reported once");
  mark();
  run(5);
  check(!saw("bad_line"), "good lines after a noisy line are fine");
  check(!saw("link_lost"), "link stays up after a noisy line");
  check(accepted(cmd("\"op\":\"enter\"")), "enter works after a noisy line");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 20), "outer door opens after a noisy line");
  mark();
  check(accepted(cmd("\"op\":\"estop\"")), "estop works after a noisy line");
  check(saw("to_estop"), "estop mode told");
}

static void s_line_limit() {  // 한 줄은 줄 끝까지 56바이트 이하 (메시지 형식 4장) · 57바이트는 실행하지 않고 too_long
  boot_ready();
  std::string line = "{\"id\":9001,\"op\":\"enter\"";
  line += std::string(56 - line.size() - 1, ' ') + "}";  // 56글자 + 줄 끝 = 57바이트
  check(line.size() == 56, "test line is 56 characters");
  rx += line + "\n";
  run(6);
  check(count("\"why\":\"too_long\"") == 1, "57-byte line reported as too_long");
  check(!saw("\"t\":\"ack\",\"id\":9001"), "57-byte line is not acknowledged");
  mark();
  line = "{\"id\":9002,\"op\":\"enter\"";
  line += std::string(55 - line.size() - 1, ' ') + "}";  // 55글자 + 줄 끝 = 56바이트
  rx += line + "\n";
  run(0.5);
  check(saw("\"t\":\"ack\",\"id\":9002,\"ok\":true"), "56-byte line is accepted");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "56-byte enter opens the outer door");
}

static void s_estop_same_id() {  // 방금 쓴 id로 정지 요청이 와도 멈춤 (메시지 형식 문서: estop만 다시 실행)
  want_dehum = 60;
  boot_ready();
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "dehum on");
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  person = true;
  check(wait_for("blow_start", 8), "blow starts");
  run(1);
  check(sh_blow(), "blowing before estop");
  mark();
  next_id--;  // enter와 같은 id
  const std::string a = cmd("\"op\":\"estop\"");
  check(accepted(a) && has(a, "\"dup\":true"), "estop with a used id gets ok + dup");
  check(saw("to_estop"), "estop with a used id still stops");
  check(!sh_blow() && sim_pwm(PIN_KIT_DEHUM) == 0, "blow and TEC1-12706 off");
  run(20);
  check(!in_open(), "inner door stays shut after estop");
  check(saw("\"mode\":\"estop\""), "hb says estop");
}

static void s_manual_no_seq() {  // 수동에서는 카드 · 버튼(enter · exit)으로 문이 열리지 않음 (메시지 형식 문서의 "되는 모드")
  boot_ready();
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  mark();
  check(has(cmd("\"op\":\"exit\""), "\"why\":\"bad_mode\""), "exit refused in manual");
  run(15);
  check(sim_servo_angle(PIN_DOOR_IN) == DOOR_IN_CLOSED_DEG, "inner door stays closed after a refused exit");
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"bad_mode\""), "enter refused in manual");
  run(3);
  check(sim_servo_angle(PIN_DOOR_OUT) == DOOR_OUT_CLOSED_DEG, "outer door stays closed after a refused enter");
  check(!saw("exit_start") && !saw("enter_start"), "no sequence starts in manual");
}

static void s_manual_refused_timeout() {  // 거절된 명령은 수동 10분을 늘리지 않음 (메시지 형식 "수동 시간 제한")
  boot_ready();
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1")), "open outer by hand");
  mark();
  run(540);
  check(out_open() && !saw("to_auto"), "still manual with the outer door open after 9 min");
  check(has(cmd("\"op\":\"set\",\"k\":\"sh.door_in\",\"v\":1"), "\"why\":\"interlock\""), "inner refused while outer open");
  run(50);
  check(!saw("to_auto"), "not before 10 min");
  run(15);
  check(saw("\"name\":\"to_auto\",\"why\":\"timeout\""), "auto 10 min after the last accepted manual command");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_CLOSED_DEG, 10), "outer door closes by itself after the timeout");
}

static void s_dup_refused() {  // 거절 ack가 파이에 안 닿아 같은 id로 다시 보냄 → 여전히 거절 + dup (메시지 형식 "같은 id")
  boot();
  run(5);
  const unsigned id = next_id;
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"not_ready\""), "enter refused while getting ready");
  char line[48], no[96], yes[64];
  snprintf(line, sizeof(line), "{\"id\":%u,\"op\":\"enter\"}\n", id);
  snprintf(no, sizeof(no), "\"t\":\"ack\",\"id\":%u,\"ok\":false,\"why\":\"not_ready\",\"dup\":true", id);
  snprintf(yes, sizeof(yes), "\"t\":\"ack\",\"id\":%u,\"ok\":true", id);
  mark();
  rx += line;
  run(1);
  check(saw(no), "resent refused enter gets the same refusal with dup");
  check(!saw(yes), "a refused enter is never reported as accepted");
  check(!out_open(), "outer door stays closed");
}

static void s_estop_last_id() {  // 가장 큰 id(9999)로 온 비상 정지도 듣는다 (메시지 형식 3장: id는 1~9999)
  want_dehum = 60;
  boot_ready();
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "dehum on");
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  person = true;
  check(wait_for("blow_start", 8), "blow starts");
  run(1);
  mark();
  next_id = 9999;
  check(accepted(cmd("\"op\":\"estop\"")), "estop with id 9999 is acked ok");
  next_id = 100;  // 9999 다음은 작은 수로 돌아감 (최근 8개와 겹치지 않는 수)
  check(!saw("bad_line"), "id 9999 is not a bad line");
  check(!sh_blow() && sim_pwm(PIN_KIT_DEHUM) == 0, "blow and TEC1-12706 off at once");
  check(sh_light_out() == LT_RED_BLINK && sh_light_in() == LT_RED_BLINK, "lights blink");
}

// hb의 lmax는 "지난 1초"의 최대 루프 시간 (메시지 형식 2장) → 한 번 느렸던 것이 다음 hb들에 남으면 안 됨 (파이 경보 mega_loop_slow 50ms)
static double hb_lmax(size_t i) {  // hb 줄이 아니면 -1
  const std::string key = "\"lmax\":";
  if (out[i].s.find("\"t\":\"hb\"") == std::string::npos) return -1;
  const size_t p = out[i].s.find(key);
  return p == std::string::npos ? -1 : atof(out[i].s.c_str() + p + key.size());
}
static void s_hb_lmax_window() {
  boot_ready();
  run(3);
  mark();
  vt_us += 120000;  // loop 한 번이 120ms 걸림
  run(1.5);
  int slow = 0;
  for (size_t i = mark_i; i < out.size(); i++) slow += hb_lmax(i) >= 100;
  check(slow == 1, "one slow loop is reported in exactly one hb");
  mark();
  run(6);
  int n = 0, high = 0;
  for (size_t i = mark_i; i < out.size(); i++) {
    const double v = hb_lmax(i);
    if (v < 0) continue;
    n++;
    high += v > 50;
  }
  check(n >= 5, "hb keeps coming every second");
  check(high == 0, "lmax is back to normal in later hb lines");
}

static void s_value_missing() {  // v가 없거나 글자인 명령은 range로 거절 · 문 접점 보기가 꺼지거나 문이 움직이면 안 됨
  boot_ready();
  check(has(cmd("\"op\":\"sp\",\"k\":\"sh.dc\""), "\"why\":\"range\""), "sh.dc without a value refused");
  check(has(cmd("\"op\":\"sp\",\"k\":\"sh.dc\",\"v\":\"abc\""), "\"why\":\"range\""), "sh.dc with text refused");
  cmd("\"op\":\"enter\"");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  jam_out = true;  // 바깥문이 덜 닫힘
  person = true;
  bool inner = false;
  for (int i = 0; i < 600; i++) {
    run(0.1);
    inner = inner || in_open();
  }
  check(!inner, "inner stays closed while the outer door is ajar");
  check(!saw("blow_start"), "no blow while the outer door is ajar");
  check(saw("door_jam"), "door_jam told");
  jam_out = person = false;
  check(accepted(cmd("\"op\":\"clear\"")), "clear");
  check(wait_phase("idle", 20), "idle once the door closes");
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1")), "open outer by hand");
  run(3);
  check(has(cmd("\"op\":\"set\",\"k\":\"sh.door_out\""), "\"why\":\"range\""), "door command without a value refused");
  run(3);
  check(out_open(), "outer door did not move");
}

// 기억해 둔 exit의 ack를 파이가 못 받아 같은 id로 다시 보냄 → 같은 ack("q":true) + dup (메시지 형식: 같은 id · 출입 순서 중)
static void s_exit_queue_dup() {
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  run(1);
  const std::string a = cmd("\"op\":\"exit\"");
  check(accepted(a) && has(a, "\"q\":true"), "exit remembered during a sequence");
  next_id--;  // 같은 id로 다시
  const std::string b = cmd("\"op\":\"exit\"");
  check(accepted(b) && has(b, "\"dup\":true"), "resent exit answered as dup");
  check(has(b, "\"q\":true"), "resent exit still says it is only remembered");
}

static void s_kit_unlock_margin() {  // 과열로 잠긴 재가열: 기준(50C) 바로 아래는 아직 뜨거움 → 5C 넘게 식어야 풀림
  static const char OK[] = "\"op\":\"sp\",\"k\":\"th.kit_ok\",\"v\":1";
  kits_on(0, 20, 60);
  check(sim_pwm(PIN_KIT_REHEAT) == 51, "reheat on");
  ntc_force[1] = ntc_adc(54);
  check(wait_for("too_hot", 20) && sim_pwm(PIN_KIT_REHEAT) == 0, "S12 over 50C: reheat off");
  ntc_force[1] = ntc_adc(48);
  run(20);
  check(has(cmd(OK), "\"why\":\"not_ready\""), "S12 48C: still hot, not unlocked");
  run(2);
  check(sim_pwm(PIN_KIT_REHEAT) == 0, "S12 48C: reheat stays off");
  ntc_force[1] = ntc_adc(42);
  run(20);
  check(accepted(cmd(OK)), "S12 42C: unlocked");
  run(1);
  check(sim_pwm(PIN_KIT_REHEAT) == 51, "S12 42C: reheat on again");
}

static void s_kit_frost_thaw() {  // 얼음 쉼: 0도를 조금 넘어도 계속 쉬고, 3도를 넘어야 다시 켬
  kits_on(60, 0, 120);
  mark();
  ntc_force[0] = ntc_adc(-2.0);
  run(40);
  check(saw("\"frost\""), "rests when S11 stays under 0C");
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "dehumidifier output off while frosted");
  ntc_force[0] = ntc_adc(1.5);
  run(60);
  check(!saw("frost_end"), "still frosted at 1.5C");
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "output stays off at 1.5C (restarts only over 3C)");
  ntc_force[0] = ntc_adc(5.0);
  run(20);
  check(saw("frost_end"), "frost ends over 3C");
  check(sim_pwm(PIN_KIT_DEHUM) > 0, "output back on over 3C");
}

static void s_kit_nan_request() {  // 온습도 모듈이 출력을 못 정해 NAN을 넘김 → 쉬었다가 값이 돌아오면 사람 손 없이 다시 켬
  kits_on(60, 20, 300);
  check(sim_pwm(PIN_KIT_DEHUM) == 153 && sim_pwm(PIN_KIT_REHEAT) == 51, "both on before NAN");
  mark();
  want_dehum = want_reheat = NAN;
  run(300);
  check(sim_pwm(PIN_KIT_DEHUM) == 0 && sim_pwm(PIN_KIT_REHEAT) == 0, "NAN request: both off");
  check(!saw("kit_dehum_off") && !saw("kit_reheat_off"), "NAN request is a rest, not a broken kit");
  want_dehum = 60;
  want_reheat = 20;
  run(5);
  check(sim_pwm(PIN_KIT_DEHUM) == 153 && sim_pwm(PIN_KIT_REHEAT) == 51, "both on again when the request returns");
  run(300);
  check(!saw("kit_dehum_off") && !saw("kit_reheat_off"), "no false stop after the request returns");
}

static void s_kit_off_normal() {  // 오래 돌다가 정상으로 끔 → 식거나 데워질 5분을 기다리고, 헛경보를 내지 않음
  kits_on(80, 0, 600);
  check(dehum.cold < room - 10, "S11 is far under the room while cooling");
  mark();
  want_dehum = 0;
  run(2);
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "dehum off when asked");
  check(!saw("kit_stuck"), "no stuck alarm right after a normal stop");
  run(420);
  check(!saw("kit_stuck"), "no stuck alarm when S11 comes back to the room");
}

static void s_kit_restart_cold() {  // 차가워진 뒤 잠깐 껐다 다시 켬 → 이미 차가우니 kit_no_cool이 아님
  kits_on(80, 0, 600);
  want_dehum = 0;
  run(5);
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "off for 5 s");
  check(dehum.cold < room - 6, "S11 side is still well below the room");
  want_dehum = 80;
  run(400);
  report_kit("restarted while cold");
  check(dehum.cold < room - 6, "still cooling after the restart");
  check(!saw("kit_no_cool"), "no false kit_no_cool after a short rest");
  check(!saw("kit_dehum_off") && sim_pwm(PIN_KIT_DEHUM) == 204, "keeps dehumidifying at 80%");
}

// ── 상황 · 문 안내 LCD의 화면 켜기 ──────────────────────────────
// sim_lcd는 글자 칸만 보고 화면이 켜졌는지는 안 봐요. 그래서 같은 door_lcd.cpp를 한 벌 더 두고,
// 화면 켜기 · 끄기 명령(HD44780 0x08~0x0F의 D 비트)까지 따르는 LCD를 그 핀에 붙여 눈에 보이는 글자를 확인해요.
namespace glass {
struct Panel {  // PCF8574 백팩(0x27) + HD44780. 전원을 켠 직후 화면은 꺼져 있음
  uint8_t sda, scl;
  bool sda_low, scl_low, ack, active;
  int bits, bytes;
  uint8_t shift, port, high;
  bool four, half, display_on;
  uint8_t cursor;
  char cells[0x80];
};
static Panel panel[2];
static bool out_mode[70], level[70];

static void power_on(int i, uint8_t sda, uint8_t scl) {
  panel[i] = Panel();
  panel[i].sda = sda;
  panel[i].scl = scl;
  for (char& c : panel[i].cells) c = ' ';
}
static void command(Panel& p, uint8_t b) {
  if (b & 0x80) p.cursor = b & 0x7F;
  else if (b >= 0x08 && b <= 0x0F) p.display_on = b & 0x04;
  else if (b == 0x01) {
    for (char& c : p.cells) c = ' ';
    p.cursor = 0;
  }
}
static void nibble(Panel& p, uint8_t v, bool rs) {
  if (!p.four) {
    p.four = !rs && v == 0x2;
    return;
  }
  p.half = !p.half;
  if (p.half) {
    p.high = v;
    return;
  }
  const uint8_t b = (uint8_t)(p.high << 4 | v);
  if (rs) p.cells[p.cursor++ & 0x7F] = (char)b;
  else command(p, b);
}
static void wire(Panel& p, bool sda_low, bool scl_low) {
  const bool sda_was = p.sda_low, scl_was = p.scl_low;
  p.sda_low = sda_low;
  p.scl_low = scl_low;
  if (!scl_low && !scl_was && sda_low != sda_was) {  // 시작 · 끝
    p.active = sda_low;
    p.bits = p.bytes = 0;
    p.ack = false;
  } else if (p.active && scl_was && !scl_low) {
    if (p.bits < 8) p.shift = (uint8_t)(p.shift << 1 | (sda_low ? 0 : 1));
    p.bits++;
  } else if (p.active && !scl_was && scl_low && p.bits == 8) {
    if (p.bytes++ == 0) {
      p.active = p.shift == (uint8_t)(0x27 << 1);
    } else {
      if ((p.port & 0x04) && !(p.shift & 0x04)) nibble(p, p.port >> 4, p.port & 0x01);
      p.port = p.shift;
    }
    p.ack = p.active;
  } else if (p.active && !scl_was && scl_low && p.bits == 9) {
    p.bits = 0;
    p.ack = false;
  }
}
static void drive(uint8_t pin) {
  const bool low = out_mode[pin] && !level[pin];
  for (Panel& p : panel) {
    if (pin == p.sda) wire(p, low, p.scl_low);
    if (pin == p.scl) wire(p, p.sda_low, low);
  }
}
static void pinMode(uint8_t pin, uint8_t mode) {
  out_mode[pin] = mode == OUTPUT;
  drive(pin);
}
static void digitalWrite(uint8_t pin, uint8_t v) {
  level[pin] = v != LOW;
  drive(pin);
}
static int digitalRead(uint8_t pin) {
  for (const Panel& p : panel) {
    if (pin == p.sda) return (p.sda_low || p.ack) ? LOW : HIGH;
    if (pin == p.scl) return p.scl_low ? LOW : HIGH;
  }
  return HIGH;
}
static std::string seen(int i, int row) {  // 사람 눈에 보이는 한 줄 · 화면이 꺼져 있으면 빈칸
  return panel[i].display_on ? std::string(panel[i].cells + (row ? 0x40 : 0), 16) : std::string(16, ' ');
}
#include "../../main/src/integration/door_lcd.cpp"
}  // namespace glass

static void glass_run(double s) {
  for (int i = 0; i < (int)(s * 200); i++) {
    run(0.005);
    glass::door_lcd_update(millis());
  }
}
static void s_lcd_visible() {  // 켠 뒤 문 안내 단어가 실제로 보임 (에어샤워실.md 3장 · 시험_방법.md T10)
  glass::power_on(0, PIN_LCD_IN_SDA, PIN_LCD_IN_SCL);
  glass::power_on(1, PIN_LCD_OUT_SDA, PIN_LCD_OUT_SCL);
  boot_ready();
  glass::door_lcd_begin();
  glass_run(3);
  check(sh_light_in() == LT_WHITE && sh_light_out() == LT_WHITE, "both doors waiting for a card");
  for (int i = 0; i < 2; i++) {
    check(glass::seen(i, 0) == LCD_READY && glass::seen(i, 1) == LCD_TAP, i ? "outer LCD visibly shows READY / TAP CARD" : "inner LCD visibly shows READY / TAP CARD");
  }
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  glass_run(0.5);
  check(glass::seen(1, 0) == LCD_ENTER, "outer LCD visibly shows ENTER");
  check(glass::seen(0, 0) == LCD_WAIT, "inner LCD visibly shows WAIT");
}

static void s_unknown_key() {  // 메시지 형식 4장 · 8장: 모르는 키는 실행하지 않고 ok:false · unknown_k
  boot_ready();
  std::string a = cmd("\"op\":\"sp\",\"k\":\"sh.nope\",\"v\":1");
  check(has(a, "\"ok\":false") && has(a, "\"why\":\"unknown_k\""), "sp with an unknown key is refused");
  check(accepted(cmd("\"op\":\"sp\",\"k\":\"sh.ilk_s\",\"v\":2")), "known key still accepted");
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  a = cmd("\"op\":\"set\",\"k\":\"sh.door_mid\",\"v\":0");
  check(has(a, "\"ok\":false") && has(a, "\"why\":\"unknown_k\""), "set with an unknown key is refused");
}

static void s_key_exact() {  // 아는 키 뒤에 글자가 더 붙은 키는 모르는 키 (메시지 형식 8장 unknown_k) → 문 · 분사가 그대로
  boot_ready();
  check(has(cmd("\"op\":\"sp\",\"k\":\"sh.dc2\",\"v\":1"), "\"why\":\"unknown_k\""), "sh.dc2 is an unknown key");
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  check(has(cmd("\"op\":\"set\",\"k\":\"sh.door_in2\",\"v\":1"), "\"why\":\"unknown_k\""), "sh.door_in2 is an unknown key");
  run(3);
  check(!in_open() && !saw("door_in_open"), "inner door stays closed on an unknown key");
  check(has(cmd("\"op\":\"set\",\"k\":\"sh.blow_s\",\"v\":1"), "\"why\":\"unknown_k\""), "sh.blow_s is not a set key");
  run(1);
  check(!sh_blow(), "blow stays off on an unknown key");
}

static void s_leak_blip() {  // 한 번만 튄 값은 누수가 아님 (1초에 한 번 읽고 두 번 이어져야 누수) · 진짜 누수는 바로 알림
  boot();
  run(10);
  mark();
  for (int i = 0; i < 5; i++) {
    wet = true;
    run(1.0);  // 읽는 간격(1초)만큼 → 많아야 한 번 읽힘
    wet = false;
    run(3.3);
    check(!leak_wet(), "one stray reading is not a leak");
  }
  check(!saw("\"name\":\"leak\""), "no leak alarm from single stray readings");
  wet = true;
  run(4);
  check(leak_wet() && count("\"name\":\"leak\"") == 1, "real leak still told once");
}

static void s_leak_tray_damp() {  // 물은 빠졌지만 물받이가 아직 축축함 (젖음 900과 마름 980 사이) → 다 마를 때까지 누수를 풀지 않음
  boot();
  run(10);
  wet = true;
  run(4);
  check(count("\"name\":\"leak\"") == 1, "leak told");
  mark();
  leak_adc = 940;
  run(60);
  check(!saw("leak_ok"), "no leak_ok while the tray is still damp");
  wet = false;
  leak_adc = -1;
  run(13);
  check(count("leak_ok") == 1, "leak_ok after it is really dry");
}

static void s_manual_rx_time() {  // 명령을 읽는 동안 1 ms가 지나도 수동은 마지막 명령 뒤 10분 동안 유지
  boot_ready();
  rx_cost_us = 1000;
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1")), "open outer by hand");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  int refused = 0;
  for (int i = 0; i < 60; i++) {  // 0.1초 박자와 겹치는 때가 나오게 간격을 조금씩 바꿈
    if (!accepted(cmd("\"op\":\"set\",\"k\":\"sh.blow\",\"v\":0"))) refused++;
    run(0.005 * (i % 20));
  }
  check(refused == 0, "manual commands keep being accepted");
  check(!saw("\"why\":\"timeout\""), "no manual timeout right after a command");
  run(2);
  check(out_open(), "the door opened by hand stays open");
  run(590);
  check(!saw("to_auto") && out_open(), "still manual before 10 min");
  run(15);
  check(saw("to_auto") && saw("\"why\":\"timeout\""), "auto after 10 min without a command");
}

static void s_estop_link_lost() {  // 비상 정지 중에 파이 연결이 끊김 → reset 전에는 정지가 풀리지 않음
  want_dehum = 60;
  boot_ready();
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "dehum on");
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "TEC1-12706 off");
  mark();
  pi_ping = false;
  pi_env = false;
  run(40);
  check(saw("link_lost"), "link lost");
  check(!saw("to_auto"), "estop is not released by a lost link");
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "TEC1-12706 stays off until reset");
  check(sh_light_out() == LT_RED_BLINK && sh_light_in() == LT_RED_BLINK, "lights still show estop");
  pi_ping = true;
  pi_env = true;
  run(3);
  check(!accepted(cmd("\"op\":\"exit\"")), "exit still refused after the link is back");
  check(accepted(cmd("\"op\":\"reset\"")), "reset by a person");
  check(saw("to_auto"), "auto only after reset");
}

static void s_estop_holds() {  // 비상 정지는 오래 두어도 reset 전에는 저절로 풀리지 않음 (관제와_제어_설계.md 4장)
  want_dehum = 60;
  boot_ready();
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "dehum on");
  cmd("\"op\":\"enter\"");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door open");
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  mark();
  run(660);  // 수동 시간 제한 10분보다 길게
  check(!saw("to_auto"), "estop does not end by itself");
  check(sim_pwm(PIN_KIT_DEHUM) == 0, "TEC1-12706 stays off until reset");
  check(sim_servo_angle(PIN_DOOR_OUT) != DOOR_OUT_CLOSED_DEG, "outer door is not driven shut until reset");
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"estop\""), "enter refused during estop");
  mark();
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  check(saw("to_auto"), "back to auto only by reset");
}

static void s_fan_stale() {  // 회전수가 정상으로 오다가 20초에 값이 끊김 → 옛 값으로 시작하지 않음
  want_dehum = 60;
  want_reheat = 20;
  boot();
  run(20);
  air_on = false;
  run(40);
  check(!saw("start_ok"), "no start_ok on an old fan speed");
  check(count("fan_bad") == 1, "fan_bad told once when the fan speed stopped coming");
  check(sim_pwm(PIN_KIT_DEHUM) == 0 && sim_pwm(PIN_KIT_REHEAT) == 0, "TEC1-12706 stays off without a fresh fan speed");
  air_on = true;
  run(2);
  check(saw("start_ok"), "start_ok when the fan speed returns");
  check(sim_pwm(PIN_KIT_DEHUM) == 153 && sim_pwm(PIN_KIT_REHEAT) == 51, "TEC1-12706 on after the fan speed returns");
}

static void s_reset_not_ready() {  // 정지를 풀면 켤 때처럼 준비 중부터 (docs/관제와_제어_설계.md 4 · 5장)
  boot_ready();
  check(accepted(cmd("\"op\":\"estop\"")), "estop while idle and ready");
  run(3);
  dp = 0.0f;  // 정지한 동안 차압이 빠짐
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  run(8);  // 두 문이 닫힘 자리로 돌아옴
  check(phase_is("idle"), "idle after reset");
  check(tel("ready") == "false", "getting ready again after reset");
  check(sh_light_out() != LT_WHITE, "outer light does not invite people in after reset");
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"not_ready\""), "enter refused right after reset");
  run(2);
  check(!out_open(), "outer door stays shut after reset");
  dp = 12.0f;
  run(60);
  check(tel("ready") == "true", "ready again once pressure held 30 s");
  check(accepted(cmd("\"op\":\"enter\"")), "enter accepted again");
}

static void s_guard_in_moving() {  // 순서 코드가 잘못됐다고 치고 문 요청을 직접 넣음 → 안전 감시가 따로 막는지 (관제와_제어_설계.md: 순서 코드와 안전 감시가 따로 확인)
  boot_ready();
  check(accepted(cmd("\"op\":\"exit\"")), "exit");
  run(0.3);
  check(in_open() && !saw("door_in_open"), "inner door is still on its way open");
  mark();
  check(servo_request(servo_find(PIN_DOOR_OUT), DOOR_OUT_OPEN_DEG), "wrong request: outer door open");
  check(servo_request(servo_find(PIN_DOOR_IN), DOOR_IN_CLOSED_DEG), "inner door close waits behind it");
  run(0.3);
  check(saw("\"name\":\"trip\",\"why\":\"interlock\""), "safety trips with interlock while the inner door is not shut yet");
  check(mode_get() == MODE_ESTOP, "emergency stop");
  run(3);
  check(!out_open(), "outer door never opens while the inner door is open");
}

static void s_trip_reset() {  // 모듈이 위험을 알려(safety_trip) 정지 → 원인이 사라지고 reset하면 다시 멈추지 않고 사람을 내보냄
  boot_ready();
  cmd("\"op\":\"enter\"");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  person = true;
  check(wait_for("blow_start", 8), "blow starts");
  run(1);
  mark();
  safety_trip("test");  // air · th 모듈이 할 일 (framework.h의 모듈용 함수)
  run(0.3);
  check(count("\"name\":\"trip\"") == 1 && saw("to_estop") && !sh_blow(), "trip stops the blow, told once");
  run(5);
  mark();
  check(accepted(cmd("\"op\":\"reset\"")), "reset after trip");
  check(saw("to_auto"), "back to auto after trip");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 15), "person inside is let out after a trip and reset");
  check(!saw("\"name\":\"trip\"") && !saw("to_estop"), "no new trip after reset");
  person = false;
  check(wait_phase("idle", 20), "idle after the person left");
}

static void s_door_last_cmd() {  // 수동에서 문이 움직이는 동안 닫기 → 열기 → 닫기: 마지막 명령(닫기)대로 끝나야 함 · 접점을 안 볼 때(sh.dc 0)도 두 문이 함께 열리면 안 됨
  boot_ready();
  check(accepted(cmd("\"op\":\"sp\",\"k\":\"sh.dc\",\"v\":0")), "contact switched off");
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1")), "open outer");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  run(1);
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":0")), "close outer");
  run(0.1);
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1")), "open outer again while it moves");
  run(0.1);
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":0")), "changed to close while it moves");
  run(3);
  check(tel("door_out") == "\"closed\"", "tel says closed");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_in\",\"v\":1")), "inner accepted after the outer closed");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner opens");
  check(sim_servo_angle(PIN_DOOR_OUT) == DOOR_OUT_CLOSED_DEG, "outer door really ends closed, as last asked");
}

// 서보 신호선은 20ms마다 0.5~2.4ms 동안 HIGH. 이 시뮬레이터의 Servo 대역은 신호선 전압을 만들지 않아서 여기서 HIGH를 넣어요.
// 진짜 Servo 라이브러리는 펄스 중간에 detach하면 LOW로 내리지 않음 → 힘을 푼 서보의 신호선은 LOW여야 함 (펄스 없음 = 힘 풀림)
static void s_servo_pulse_cut() {
  boot_ready();
  check(digitalRead(PIN_DOOR_OUT) == LOW && digitalRead(PIN_DOOR_IN) == LOW, "door signals low at rest");
  // 1) 문이 움직이는 중, 펄스가 HIGH인 순간에 정지 요청
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  run(0.3);
  check(out_open(), "outer door is on its way");
  digitalWrite(PIN_DOOR_OUT, HIGH);
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  run(1);
  check(digitalRead(PIN_DOOR_OUT) == LOW, "outer door signal low after estop cuts a pulse");
  // 2) reset 뒤 두 문이 차례로 닫힘 · 다 움직여 힘을 푸는 순간에도 펄스가 HIGH
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  const uint8_t pins[] = {PIN_DOOR_OUT, PIN_DOOR_IN};
  for (int i = 0; i < 2000; i++) {
    bool any = false;
    for (uint8_t p : pins) {
      if (!servo_moving(servo_find(p))) continue;
      digitalWrite(p, HIGH);
      any = true;
    }
    if (!any) break;
    run(0.005);
  }
  run(1);
  check(digitalRead(PIN_DOOR_OUT) == LOW, "outer door signal low after the move ends");
  check(digitalRead(PIN_DOOR_IN) == LOW, "inner door signal low after the move ends");
}

static void s_reset_inner_open() {  // 접점 없이 운전(sh.dc 0) · 안쪽 문이 열린 채 정지 → reset 뒤 차례를 기다리는 문을 "닫힘"으로 알리지 않음
  boot_ready();
  check(accepted(cmd("\"op\":\"sp\",\"k\":\"sh.dc\",\"v\":0")), "run without door contacts");
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_in\",\"v\":1")), "open inner by hand");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner door opens");
  run(1);
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  run(1);
  check(in_open(), "inner door stays open during estop");
  mark();
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  check(wait_for("door_in_closed", 8), "inner door reported closed after reset");
  check(phys_shut(PIN_DOOR_IN, DOOR_IN_CLOSED_DEG, millis()), "inner door is really closed when it is reported closed");
  check(wait_phase("idle", 10), "idle after reset");
}

static bool led_is(bool r, bool g, bool b) {  // RGB LED #1의 실제 핀 출력
  const int on = RGB_COMMON_ANODE ? LOW : HIGH;
  return (digitalRead(PIN_LED_R) == on) == r && (digitalRead(PIN_LED_G) == on) == g && (digitalRead(PIN_LED_B) == on) == b;
}
static void s_led_blue() {  // 상태 LED: 출입 순서 중 · 안의 사람을 내보내는 중은 파랑 (firmware/main/README.md 10장)
  boot_ready();
  check(led_is(false, true, false), "status LED green when ready");
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens");
  check(led_is(false, false, true), "status LED blue while the outer door is open for entry");
  person = true;
  check(wait_for("blow_start", 12), "blow starts");
  run(0.2);
  check(led_is(false, false, true), "status LED blue while blowing");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 25), "inner door opens");
  person = false;
  check(wait_for("seq_done", 10), "seq_done");
  run(1.5);
  check(led_is(false, true, false), "status LED green again after the sequence");
  mark();
  person = true;
  check(wait_for("drain_start", 5), "drain starts");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer door opens for the person inside");
  check(led_is(false, false, true), "status LED blue while letting the person out");
}

// ── 상황 · 상태 LED ──────────────────────────────────────────
static void s_boot_led() {  // firmware/main/README.md 10장: 켜지는 중 = 보라 (R+B) 켜짐
  boot();  // setup()까지 · loop는 아직
  check(led_is(true, false, true), "status LED purple while starting up");
}

static void s_estop_led() {  // 비상 정지 = 빨강이 1초에 2번 깜빡 (firmware/main/README.md 10장) · 계속 켜진 빨강은 출입 이상
  boot_ready();
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  run(1);
  int rises = 0;
  bool other = false;
  bool was = digitalRead(PIN_LED_R) == (RGB_COMMON_ANODE ? LOW : HIGH);
  for (int i = 0; i < 800; i++) {  // 4초
    run(0.005);
    const int on = RGB_COMMON_ANODE ? LOW : HIGH;
    const bool red = digitalRead(PIN_LED_R) == on;
    if (digitalRead(PIN_LED_G) == on || digitalRead(PIN_LED_B) == on) other = true;
    if (red && !was) rises++;
    was = red;
  }
  check(rises >= 7 && rises <= 9, "status LED blinks red twice a second during estop");
  check(!other, "status LED shows only red during estop");
}

static void s_env_last_spike() {  // S1이 끊기기 직전 한 줄만 튐 → 그동안 배운 차이를 써야 함 (관제와_제어_설계.md 3장)
  boot();
  run(120);  // 제습은 끈 채 S1과 S2의 차이를 배움
  pi_env = false;
  mark();
  rx += "{\"op\":\"env\",\"t\":12.0,\"h\":45.0}\n";  // 실제 방은 22C
  run(12);
  float t, h;
  check(saw("\"why\":\"backup\""), "S2 after 10 s");
  check(env_get(millis(), &t, &h) == ENV_BACKUP && fabsf(t - 22.0f) < 1.0f, "one odd last line does not move the S2 value by 1C");
  run(60);
  check(!saw("kit_dehum_off"), "no false fan stop from the S2 value");
  want_dehum = 60;
  run(5);
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "dehum still turns on when asked");
}

static void s_env_s2_nan() {  // 파이가 끊긴 뒤 S2 DHT11도 못 읽음 (th 모듈은 계속 부르지만 값이 NAN)
  boot();
  run(31);
  want_dehum = 60;
  want_reheat = 20;
  pi_env = false;
  run(13);
  check(saw("\"why\":\"backup\""), "S2 after the Pi value stops");
  check(sim_pwm(PIN_KIT_DEHUM) > 0 && sim_pwm(PIN_KIT_REHEAT) > 0, "both kits run on S2");
  mark();
  s2_on = false;
  for (int i = 0; i < 150; i++) {  // 15초 동안 읽기 실패
    env_set_backup(millis(), NAN, NAN);
    run(0.1);
  }
  check(saw("\"why\":\"none\""), "env_src none when S2 cannot be read for 10 s");
  check(sim_pwm(PIN_KIT_DEHUM) == 0 && sim_pwm(PIN_KIT_REHEAT) == 0, "TEC1-12706 off when S1 and S2 are both gone");
}

static void s_env_s2_gap() {  // S2가 오래 끊긴 사이 방이 식음 → S2가 돌아온 직후 파이가 멈춤 (관제와_제어_설계.md: S2 + 그동안 배운 차이)
  room = 29;
  room_h = 60;
  kits_on(60, 20, 300);
  s2_on = false;
  for (int i = 0; i < 120; i++) {  // 20분 동안 29 → 19도, 60 → 45%
    room -= 10.0 / 120;
    room_h -= 15.0 / 120;
    run(10);
  }
  run(300);
  check(!saw("kit_dehum_off") && sim_pwm(PIN_KIT_DEHUM) == 153, "dehum runs while S1 is alive");
  mark();
  pi_env = false;
  s2_on = true;
  check(wait_for("\"why\":\"backup\"", 15), "switches to S2");
  float t, h;
  check(env_get(millis(), &t, &h) == ENV_BACKUP, "S2 in use");
  check(fabsf(t - (float)room) < 1.0f, "S2 temperature close to the real room");
  check(fabsf(h - (float)room_h) < 3.0f, "S2 humidity close to the real room");
  run(120);
  check(!saw("kit_dehum_off"), "no false big-fan alarm");
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "dehum keeps running on S2");
}

static void s_exit_us_gap() {  // 나가기를 기다리는 중 거리 값이 잠깐(3초 미만) 끊김 · 아무도 안 들어옴 → 들어온 것으로 치지 않음
  boot_ready();
  check(accepted(cmd("\"op\":\"exit\"")), "exit");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner opens");
  run(2);
  us_ok = false;
  run(2.8);
  us_ok = true;
  check(in_open(), "inner door stays open through a short distance dropout");
  run(6);
  check(!saw("sensor_fault"), "the dropout is shorter than a sensor fault");
  check(!saw("detected"), "a missing distance is not a person coming in");
  check(in_open() && !out_open(), "still waiting with only the inner door open");
  check(!saw("seq_done"), "exit is not recorded as done when nobody left");
  person = true;
  check(wait_for("detected", 3), "the real person is detected");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 8), "outer opens for the person");
  person = false;
  check(wait_for("seq_done", 8), "done after the person leaves");
}

static void s_enter_shift() {  // 분사 중 사람이 센서에서 조금 떨어져 섰다가 돌아옴 → 빈 방 거리를 사람 자리로 배우면 안 됨 (메시지 형식 문서: idle에서만 고침)
  boot_ready();
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  person = true;
  check(wait_for("blow_start", 10), "blow starts");
  person_cm = 14.5;  // 빈 거리보다 3.9cm 가까움 (sh.occ_cm 5보다 작음)
  check(wait_for("blow_end", 12), "blow ends");
  person_cm = 12.0;  // 안쪽 문이 열리기 전에 제자리로
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 8), "inner opens");
  run(5);
  check(in_open(), "inner door stays open while the person is still inside");
  check(!saw("\"left\"") && !saw("seq_done"), "person inside is not reported as gone");
  person = false;
  check(wait_for("seq_done", 8), "seq_done after the person really leaves");
}

static void s_lcd_sda_short() {  // 바깥문 LCD 커넥터가 빠지며 SDA가 GND에 닿음 → 다시 꽂으면 단어가 돌아와야 함 (시험_방법 T10)
  sim_lcd_plug(0, true, 0x27);
  sim_lcd_plug(1, true, 0x27);
  boot_ready();
  run(6);
  check(lcd_says(1, LCD_READY, LCD_TAP), "outer READY / TAP CARD before the fault");
  sim_lcd_plug(1, false);
  lcd_sda_gnd = true;
  run(5);
  check(lcd_says(0, LCD_READY, LCD_TAP), "inner LCD keeps its word");
  lcd_sda_gnd = false;
  sim_lcd_plug(1, true, 0x27);
  run(6);
  check(phase_is("idle") && sh_light_out() == LT_WHITE, "still idle, card can be tapped");
  check(lcd_says(1, LCD_READY, LCD_TAP), "outer word comes back after the wire is fixed");
}

static void s_lcd_replug() {  // 주소 0x27 LCD를 뺐다가 다시 꽂으면 5초 안에 단어가 돌아옴 (docs/시험_방법.md T10)
  sim_lcd_plug(0, true, 0x27);
  sim_lcd_plug(1, true, 0x27);
  boot_ready();
  run(1.2);
  check(lcd_says(0, LCD_READY, LCD_TAP) && lcd_says(1, LCD_READY, LCD_TAP), "READY / TAP CARD on both before unplugging");
  for (int i = 0; i < 2; i++) {
    sim_lcd_plug(i, false);
    run(3);
    sim_lcd_plug(i, true, 0x27);
    run(5);
    check(lcd_says(i, LCD_READY, LCD_TAP), i ? "outer word back within 5 s" : "inner word back within 5 s");
  }
  check(accepted(cmd("\"op\":\"enter\"")), "enter");
  run(0.5);
  check(lcd_says(1, LCD_ENTER, LCD_NONE) && lcd_says(0, LCD_WAIT, LCD_NONE), "outer ENTER, inner WAIT after replugging");
}

// LCD1602(HD44780) 데이터시트: 켜진 뒤 첫 0x30 다음에는 4.1ms 넘게 기다려야 함 (코드의 준비 표는 5ms)
// loop 한 번이 2.03ms일 때 꽂는 때를 조금씩 바꿔 가며 60번 다시 꽂아 실제 간격을 잼
static void s_lcd_init_wait() {
  boot();
  uint64_t least = UINT64_MAX;
  int seen = 0;
  const auto go = [](double s) {
    const uint64_t end = vt_us + (uint64_t)(s * 1e6);
    while (vt_us < end) {
      vt_us += 2030;
      loop();
      rules();
    }
  };
  for (int i = 0; i < 60; i++) {
    sim_lcd_plug(0, false);
    go(1.5);
    check(!door_lcd_ok(0), "unplugged LCD noticed");
    vt_us += 37;  // 꽂는 때를 조금씩 옮김
    lcd_starts.clear();
    sim_lcd_plug(0, true, 0x27);
    go(2.5);
    check(door_lcd_ok(0) && (lcd_says(0, LCD_WAIT, LCD_NONE) || lcd_says(0, LCD_READY, LCD_TAP)), "word shown after plugging in");
    for (size_t k = 0; k + 2 < lcd_starts.size(); k++) {
      if (lcd_starts[k + 1] - lcd_starts[k] > 100000) continue;  // 아직 못 찾아 1초 쉬는 중
      const uint64_t gap = lcd_starts[k + 2] - lcd_starts[k + 1];  // 찾음 → 첫 0x30 → 둘째 0x30
      if (gap < least) least = gap;
      seen++;
      break;
    }
  }
  printf("  least gap after first 0x30: %.2f ms (%d)\n", least / 1000.0, seen);
  check(seen == 60, "all LCD starts measured");
  check(least > 4100, "LCD gets more than 4.1 ms after the first 0x30");
}

// 핀 대역은 풀업을 켰는지 흉내 내지 않아서, 같은 leak.cpp를 풀업을 보는 핀 모형에 한 번 더 이어요.
// 가정(실측 아님): 풀업 35k, 선과 핀의 용량 90pF, 풀업을 끄고 ADC가 값을 잡기까지 20us
static double leak_ohm = 100e6;  // 두 구리선 사이 저항
static bool leak_pull = false;
static void leak_pin_mode(uint8_t pin, uint8_t mode) {
  if (pin == PIN_LEAK) leak_pull = mode == INPUT_PULLUP;
}
static int leak_pin_adc(uint8_t pin) {
  if (pin != PIN_LEAK) return analogRead(pin);
  double v = 1023.0 * leak_ohm / (leak_ohm + 35e3);
  if (!leak_pull) v *= exp(-20e-6 / (leak_ohm * 90e-12));  // 당겨 주는 것이 없어 물기로 빠짐
  return (int)v;
}
namespace leak_on_pin {
#define pinMode leak_pin_mode
#define analogRead leak_pin_adc
#include "../../main/src/integration/leak.cpp"
#undef pinMode
#undef analogRead
}
static void run_leak_pin(double s) {
  for (int i = 0; i < (int)(s * 10 + 0.5); i++) {
    run(0.1);
    leak_on_pin::leak_update(millis());
  }
}
static void s_leak_damp() {  // 물받이에 습기만 참 (1M옴) → 경보 없음 · 진짜 물 → 경보 · 물을 닦으면 풀림
  boot();
  leak_on_pin::leak_begin();
  leak_ohm = 1e6;
  run_leak_pin(15);
  check(!saw("\"name\":\"leak\""), "no leak alarm from damp air only");
  mark();
  leak_ohm = 10e3;
  run_leak_pin(4);
  check(count("\"name\":\"leak\"") == 1, "real water told once");
  mark();
  leak_ohm = 1e6;
  run_leak_pin(13);
  check(saw("leak_ok"), "leak_ok after the water is wiped");
}

static void run_fans(double s, float rpm1, float rpm2) {  // P12 Pro 두 대의 회전수를 따로 넣음 (air 모듈 대신)
  air_on = false;
  for (int i = 0; i < (int)(s * 10 + 0.5); i++) {
    ready_feed(millis(), dp, dust);
    ready_fans(millis(), rpm1, rpm2);
    run(0.1);
  }
}
static void s_fan_one_unread() {  // 한 대의 회전수를 못 읽음(NAN) · 다른 한 대는 정상 → 나머지를 시작하지 않음
  want_dehum = 60;
  want_reheat = 20;
  boot();
  run_fans(40, NAN, 1150);
  check(count("fan_bad") == 1, "fan_bad told when fan 1 rpm is unreadable");
  check(!saw("start_ok"), "no start_ok while fan 1 rpm is unreadable");
  check(sim_pwm(PIN_KIT_DEHUM) == 0 && sim_pwm(PIN_KIT_REHEAT) == 0, "TEC1-12706 stays off while fan 1 rpm is unreadable");
  run_fans(10, 1150, NAN);
  check(!saw("start_ok"), "no start_ok while fan 2 rpm is unreadable");
  check(sim_pwm(PIN_KIT_DEHUM) == 0 && sim_pwm(PIN_KIT_REHEAT) == 0, "TEC1-12706 stays off while fan 2 rpm is unreadable");
  run_fans(3, 1150, 1150);
  check(saw("start_ok"), "start_ok once both fans read normal");
  check(sim_pwm(PIN_KIT_DEHUM) == 153 && sim_pwm(PIN_KIT_REHEAT) == 51, "TEC1-12706 on once both fans read normal");
}

static void s_ready_flicker() {  // 30초 · 10초는 "이어진" 시간 — 끊긴 시간을 더하지 않음 (docs/관제와_제어_설계.md 5장)
  boot_ready();
  dp = 6;
  run(12);
  check(tel("ready") == "false", "not ready after 12 s of low pressure");
  dp = 12;
  run(20);
  dp = 6;
  run(3);
  dp = 12;
  run(15);
  check(tel("ready") == "false", "20 s + 15 s good with a dip between is not 30 s in a row");
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"not_ready\""), "enter refused until 30 s in a row");
  check(!out_open(), "outer door stays shut");
  run(20);
  check(tel("ready") == "true", "ready after 30 s in a row");
  mark();
  for (int i = 0; i < 3; i++) {
    dp = 6;
    run(6);
    dp = 12;
    run(5);
  }
  check(!saw("not_ready"), "short dips apart from each other do not drop ready");
  check(accepted(cmd("\"op\":\"enter\"")), "enter accepted after short dips");
}

static void s_ready_stale_door() {  // 나가는 동안 차압 · 먼지 값이 끊김 → 문이 막 닫혔어도 준비 중 · 들어가기 거절
  boot_ready();
  check(accepted(cmd("\"op\":\"exit\"")), "exit");
  check(wait_door(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, 5), "inner opens");
  air_on = false;  // 값이 더는 안 옴
  run(1);
  person = true;
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 15), "outer opens");
  run(2);
  person = false;
  check(wait_for("seq_done", 10), "the running sequence is not cut");
  check(wait_phase("idle", 5), "idle");
  run(1.2);
  check(saw("\"not_ready\""), "not_ready told when values stop, even around door openings");
  check(tel("ready") == "false", "tel ready false without values");
  check(has(cmd("\"op\":\"enter\""), "\"why\":\"not_ready\""), "enter refused without values right after the doors close");
  check(!wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 3), "outer door stays shut without values");
}

static void s_estop_queued() {  // 문이 열리는 중에 닫기를 이어서 누르고 정지 요청 → 기다리던 닫기도 버림 (힘이 풀린 문이 혼자 움직이지 않음)
  boot_ready();
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":1")), "open outer by hand");
  run(0.1);
  check(out_open(), "outer door is on its way open");
  check(accepted(cmd("\"op\":\"set\",\"k\":\"sh.door_out\",\"v\":0")), "close asked while it still opens");
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  run(5);
  check(mode_get() == MODE_ESTOP, "still stopped");
  check(out_open(), "outer door does not move by itself during estop");
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_CLOSED_DEG, 6), "outer door closes only after reset");
}

static void s_estop_limp() {  // 안쪽 문이 움직이는 중에 정지 요청 → 서보 힘이 풀려 손으로 밀 수 있음 · reset 뒤에도 한 번에 1개만
  boot_ready();
  check(accepted(cmd("\"op\":\"exit\"")), "exit starts");
  run(0.3);
  check(in_open() && millis() - sim_servo_since(PIN_DOOR_IN) < 800, "inner door is moving");
  check(accepted(cmd("\"op\":\"estop\"")), "estop");
  run(1);
  const uint32_t before = sim_servo_violations();
  static Servo probe;  // 빈 핀의 서보를 잠깐 켜 봄: 힘이 남은 문 서보가 있으면 "동시에 2개"로 세어짐
  probe.write(0);
  probe.attach(60);
  probe.detach();
  check(sim_servo_violations() == before, "door servo has no power during estop (door can be pushed by hand)");
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  check(wait_phase("idle", 10), "both doors close one by one after reset");
}

// 상태 LED #1 (firmware/main/README.md 10장): 초록 깜빡 = 준비 중 · 초록 켜짐 = 준비됨
static void led_watch(int& green, int& dark, int& other) {  // 2초 동안 핀을 봄
  const int on = RGB_COMMON_ANODE ? LOW : HIGH;
  green = dark = other = 0;
  for (int i = 0; i < 40; i++) {
    run(0.05);
    const bool r = digitalRead(PIN_LED_R) == on, g = digitalRead(PIN_LED_G) == on, b = digitalRead(PIN_LED_B) == on;
    if (g && !r && !b) green++;
    else if (!g && !r && !b) dark++;
    else other++;
  }
}
static void s_led_ready() {
  int green, dark, other;
  boot();
  run(5);
  check(tel("ready") == "false", "tel ready false while getting ready");
  led_watch(green, dark, other);
  check(green >= 10 && dark >= 10 && other == 0, "status LED blinks green while getting ready");
  check(wait_for("\"ready\",\"name\":\"ready\"", 70), "ready");
  run(1.2);
  check(tel("ready") == "true", "tel ready true");
  led_watch(green, dark, other);
  check(green == 40, "status LED stays green when ready");
  dp = 6;  // 차압이 떨어져 준비됨이 풀림
  run(12);
  check(tel("ready") == "false", "tel ready false after low pressure");
  led_watch(green, dark, other);
  check(green >= 10 && dark >= 10 && other == 0, "status LED blinks green again after pressure is lost");
}

static void led_watch_link(double sec, int* white, int* green) {  // RGB #1 핀을 50 ms마다 봄
  *white = *green = 0;
  for (int i = 0; i < (int)(sec * 20 + 0.5); i++) {
    run(0.05);
    const int on = RGB_COMMON_ANODE ? LOW : HIGH;
    const bool r = digitalRead(PIN_LED_R) == on, g = digitalRead(PIN_LED_G) == on, b = digitalRead(PIN_LED_B) == on;
    *white += r && g && b;
    *green += !r && g && !b;
  }
}
static void s_led_link() {  // 파이 연결 끊김 = 지금 색과 흰색 번갈아 (firmware/main/README.md 10장)
  int white, green;
  boot_ready();
  led_watch_link(4, &white, &green);
  check(white == 0 && green == 80, "steady green while ready and the Pi is connected");
  mark();
  pi_ping = pi_env = false;
  run(5);
  check(saw("link_lost"), "link_lost told");
  led_watch_link(4, &white, &green);
  check(white >= 30 && green >= 30, "green and white alternate while the Pi is gone");
  pi_ping = pi_env = true;
  run(3);
  led_watch_link(4, &white, &green);
  check(white == 0 && green == 80, "steady green again after the Pi is back");
}

static void s_stop_btn() {  // 비상 정지 시연 버튼 → 까닭 "button"으로 정지 · 떼어도 유지 · 누른 채로는 reset 거절
  want_dehum = 60;
  boot_ready();
  check(sim_pwm(PIN_KIT_DEHUM) == 153, "dehum on");
  cmd("\"op\":\"enter\"");
  check(wait_door(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, 5), "outer opens");
  person = true;
  check(wait_for("blow_start", 8), "blow starts");
  run(1);
  mark();
  stop_btn = true;
  run(0.2);  // 30ms 확인 + 다음 0.1초 박자
  check(saw("\"name\":\"trip\",\"why\":\"button\"") && saw("to_estop"), "button press stops within 0.2 s, reason button");
  check(mode_get() == MODE_ESTOP && !sh_blow() && sim_pwm(PIN_KIT_DEHUM) == 0, "blow and TEC1-12706 off");
  run(5);
  check(count("\"name\":\"trip\"") == 1, "a long press is told once");
  check(has(cmd("\"op\":\"reset\""), "\"why\":\"not_ready\""), "reset refused while the button is held");
  stop_btn = false;
  run(20);
  check(mode_get() == MODE_ESTOP && !saw("to_auto"), "letting go does not end the stop");
  mark();
  check(accepted(cmd("\"op\":\"reset\"")), "reset after letting go");
  person = false;
  run(10);
  check(saw("to_auto") && !saw("\"name\":\"trip\""), "auto again, no new trip");
  mark();
  stop_btn = true;
  run(0.2);
  check(count("\"why\":\"button\"") == 1 && mode_get() == MODE_ESTOP, "a second press stops again");
}

static void s_stop_btn_blip() {  // 30ms보다 짧은 잡음에는 멈추지 않고, 짧게 톡 눌러도(60ms) 멈춤
  boot_ready();
  for (int i = 0; i < 20; i++) {
    stop_btn = true;
    run(0.02);
    stop_btn = false;
    run(0.05);
  }
  check(!saw("\"name\":\"trip\"") && mode_get() == MODE_AUTO, "20 ms blips are ignored");
  stop_btn = true;
  run(0.06);
  stop_btn = false;
  run(0.3);
  check(saw("\"why\":\"button\"") && mode_get() == MODE_ESTOP, "a 60 ms tap still stops");
}

static void s_stop_btn_boot() {  // 누른 채로 켜지면 바로 정지 · 수동 모드에서도 정지
  stop_btn = true;
  boot();
  run(1);
  check(saw("\"why\":\"button\"") && mode_get() == MODE_ESTOP, "held at power on stops at once");
  stop_btn = false;
  run(1);
  check(accepted(cmd("\"op\":\"reset\"")), "reset");
  run(5);
  check(accepted(cmd("\"op\":\"mode\",\"v\":\"manual\"")), "manual");
  mark();
  stop_btn = true;
  run(0.2);
  check(saw("\"why\":\"button\"") && mode_get() == MODE_ESTOP, "stops from manual too");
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
  {"estop_exit_q", s_estop_exit_q},
  {"reset_manual", s_reset_manual},
  {"us_flicker", s_us_flicker},
  {"exit_late_back", s_exit_late_back},
  {"enter_return", s_enter_return},
  {"fault_in_ajar", s_fault_in_ajar},
  {"ajar_other_open", s_ajar_other_open},
  {"manual_auto_exit", s_manual_auto_exit},
  {"enter_us_gap", s_enter_us_gap},
  {"fault_drops_exit", s_fault_drops_exit},
  {"long_wait", s_long_wait},
  {"flap_hold_closing", s_flap_hold_closing},
  {"purge_left", s_purge_left},
  {"manual_drops_exit", s_manual_drops_exit},
  {"jam_in_clear_push", s_jam_in_clear_push},
  {"us_short_far", s_us_short_far},
  {"exit_occupied_idle", s_exit_occupied_idle},
  {"long_line", s_long_line},
  {"noise_line", s_noise_line},
  {"line_limit", s_line_limit},
  {"estop_same_id", s_estop_same_id},
  {"manual_no_seq", s_manual_no_seq},
  {"manual_refused_timeout", s_manual_refused_timeout},
  {"dup_refused", s_dup_refused},
  {"estop_last_id", s_estop_last_id},
  {"hb_lmax_window", s_hb_lmax_window},
  {"value_missing", s_value_missing},
  {"exit_queue_dup", s_exit_queue_dup},
  {"kit_unlock_margin", s_kit_unlock_margin},
  {"kit_frost_thaw", s_kit_frost_thaw},
  {"kit_nan_request", s_kit_nan_request},
  {"kit_off_normal", s_kit_off_normal},
  {"kit_restart_cold", s_kit_restart_cold},
  {"lcd_visible", s_lcd_visible},
  {"unknown_key", s_unknown_key},
  {"key_exact", s_key_exact},
  {"leak_blip", s_leak_blip},
  {"leak_tray_damp", s_leak_tray_damp},
  {"manual_rx_time", s_manual_rx_time},
  {"estop_link_lost", s_estop_link_lost},
  {"estop_holds", s_estop_holds},
  {"fan_stale", s_fan_stale},
  {"reset_not_ready", s_reset_not_ready},
  {"guard_in_moving", s_guard_in_moving},
  {"trip_reset", s_trip_reset},
  {"door_last_cmd", s_door_last_cmd},
  {"servo_pulse_cut", s_servo_pulse_cut},
  {"reset_inner_open", s_reset_inner_open},
  {"led_blue", s_led_blue},
  {"boot_led", s_boot_led},
  {"estop_led", s_estop_led},
  {"env_last_spike", s_env_last_spike},
  {"env_s2_nan", s_env_s2_nan},
  {"env_s2_gap", s_env_s2_gap},
  {"exit_us_gap", s_exit_us_gap},
  {"enter_shift", s_enter_shift},
  {"lcd_sda_short", s_lcd_sda_short},
  {"lcd_replug", s_lcd_replug},
  {"lcd_init_wait", s_lcd_init_wait},
  {"leak_damp", s_leak_damp},
  {"fan_one_unread", s_fan_one_unread},
  {"ready_flicker", s_ready_flicker},
  {"ready_stale_door", s_ready_stale_door},
  {"estop_queued", s_estop_queued},
  {"estop_limp", s_estop_limp},
  {"led_ready", s_led_ready},
  {"led_link", s_led_link},
  {"stop_btn", s_stop_btn}, {"stop_btn_blip", s_stop_btn_blip}, {"stop_btn_boot", s_stop_btn_boot},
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
