// 🎯 목적: pc-simulator 실행부 — firmware/main 틀(setup · loop)을 노트북에서 돌리고 Serial을 TCP 127.0.0.1:7001로
// 📍 핀: 없음 (초음파 D35 대역 = 빈 에어샤워실 거리 · --person이면 사람 모형이 문을 따라 드나듦 · D22 · D24 접점은 서보를 따라감)
// 👤 담당: integration · 박지원
// 📅 2026-12-23
//
// 진짜 메가처럼 "포트를 열면 리셋": 연결 하나 = 보드 한 번 켜짐. 연결이 끊기면 새 프로세스로 다시 켜져서 기다려요.
//   pc-simulator [--port 7001] [--once] [--person] [--dist 18.4] [--noise 0.3] [--person-cm 12] [--boot-ms 800] [--verbose]
//            [--stay] 들어온 사람이 안 나감 · [--jam-out] [--jam-in] 문이 덜 닫힘 · [--us-dead] 초음파 값 없음 · [--wet] 누수
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <Arduino.h>

#include "../../main/src/integration/config.h"
#include "sim.h"

void setup();  // firmware/main/main.ino
void loop();

static uint16_t opt_port = 7001;
static bool opt_once = false;
static bool opt_person = false;
static double opt_empty_cm = 18.4;   // pi/common/channels_placeholder.json sh.dist_cm sim base
static double opt_noise_cm = 0.3;
static double opt_person_cm = 12.0;  // (가정) 사람 모형 머리까지 거리 · 빈 거리보다 5cm(sh.occ_cm) 넘게 짧아야 함
static bool opt_stay = false;
static bool opt_jam_out = false;
static bool opt_jam_in = false;
static bool opt_us_dead = false;
static bool opt_wet = false;
static int opt_boot_ms = 800;        // (가정) 부트로더 대기 · 실제 메가는 더 길 수 있음

// ── 초음파 대역 · 사람 모형 ───────────────────────────────────
// 바깥 → (바깥문이 1.5초 열려 있으면) 에어샤워실 → (안쪽 문 1.5초) 청정 구역 → (안쪽 문) 에어샤워실 → (바깥문) 바깥
enum Where { OUTSIDE, SHOWER_IN, CLEAN, SHOWER_OUT };
static Where where = OUTSIDE;
static uint32_t where_t = 0;
static uint32_t rng = 0x1234567u;

static double noise() {
  rng ^= rng << 13;
  rng ^= rng >> 17;
  rng ^= rng << 5;
  return opt_noise_cm * (2.0 * (double)(rng & 0xFFFF) / 65535.0 - 1.0);
}

static bool door_open_for(uint8_t pin, int open_deg, uint32_t now) {  // where_t 뒤에 열렸고 1.5초 지남
  const uint32_t since = sim_servo_since(pin);
  return sim_servo_angle(pin) == open_deg && since >= where_t && now - since >= 1500;
}

static void go(Where w, uint32_t now, const char* what) {
  where = w;
  where_t = now;
  fprintf(stderr, "[person] t=%u %s\n", (unsigned)now, what);
}

unsigned long sim_echo_us(uint8_t pin, uint32_t now) {
  if (pin != PIN_US_ECHO || opt_us_dead) return 0;
  if (opt_person) {
    switch (where) {
      case OUTSIDE:
        if (door_open_for(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, now)) go(SHOWER_IN, now, "enters the air shower");
        break;
      case SHOWER_IN:
        if (!opt_stay && door_open_for(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, now)) go(CLEAN, now, "walks into the clean room");
        break;
      case CLEAN:
        if (door_open_for(PIN_DOOR_IN, DOOR_IN_OPEN_DEG, now)) go(SHOWER_OUT, now, "comes back into the air shower");
        break;
      case SHOWER_OUT:
        if (!opt_stay && door_open_for(PIN_DOOR_OUT, DOOR_OUT_OPEN_DEG, now)) go(OUTSIDE, now, "leaves outside");
        break;
    }
  }
  const bool inside = where == SHOWER_IN || where == SHOWER_OUT;
  const double cm = (inside ? opt_person_cm : opt_empty_cm) + noise();
  return (unsigned long)(cm / US_CM_PER_US);
}

// ── 문 닫힘 접점 · 아날로그 대역 ─────────────────────────────
int sim_digital_in(uint8_t pin, uint32_t now) {
  if (pin == PIN_DC_OUT) {
    const bool shut = sim_servo_angle(PIN_DOOR_OUT) == DOOR_OUT_CLOSED_DEG && now - sim_servo_since(PIN_DOOR_OUT) >= 500;
    return shut && !opt_jam_out ? LOW : HIGH;
  }
  if (pin == PIN_DC_IN) {
    const bool shut = sim_servo_angle(PIN_DOOR_IN) == DOOR_IN_CLOSED_DEG && now - sim_servo_since(PIN_DOOR_IN) >= 500;
    return shut && !opt_jam_in ? LOW : HIGH;
  }
  if (pin == PIN_STOP_BTN) return HIGH;  // 비상 정지 시연 버튼 · 누르지 않음
  return -1;
}
int sim_analog_in(uint8_t pin, uint32_t now) {
  (void)now;
  if (pin == PIN_LEAK) return opt_wet ? 300 : 1023;
  return 545;  // NTC 약 22℃
}

// ── 보드 한 번 (연결 하나) ───────────────────────────────────
static int run_board() {
  if (!sim_net_init()) return 2;
  const sim_sock lis = sim_listen("127.0.0.1", opt_port);
  if (lis == SIM_BAD_SOCK) {
    fprintf(stderr, "[sim] cannot listen on 127.0.0.1:%u (port busy?)\n", opt_port);
    return 3;
  }
  fprintf(stderr, "[sim] listening on 127.0.0.1:%u (socket://127.0.0.1:%u)\n", opt_port, opt_port);
  const sim_sock cli = sim_accept(lis);
  sim_close(lis);  // 포트는 한 사용자만 (시리얼 포트처럼)
  if (cli == SIM_BAD_SOCK) return 2;
  fprintf(stderr, "[sim] client connected -> board reset (bootloader %d ms, then setup)\n", opt_boot_ms);
  // 진짜 메가: 포트를 열면 리셋 → 부트로더 대기(1초 이상 · 그동안 온 글자는 부트로더가 먹음) → setup → hello.
  // 바로 hello를 보내면 pyserial socket://이 열면서 받은 글자를 지워 버려요(reset_input_buffer).
  const uint64_t boot_until = sim_now_us() + (uint64_t)opt_boot_ms * 1000ULL;
  uint8_t junk[256];
  while (sim_now_us() < boot_until) {
    if (sim_recv(cli, junk, sizeof(junk)) < 0) {
      sim_close(cli);
      return 0;
    }
    sim_sleep_ms(5);
  }
  sim_serial_attach(cli);
  sim_board_reset_clock();
  setup();
  sim_serial_flush();
  while (sim_serial_connected()) {
    loop();
    sim_serial_flush();
    sim_wait_readable(cli, 1);  // CPU를 다 쓰지 않게 (받을 글자가 오면 바로 깸)
  }
  sim_close(cli);
  if (sim_servo_violations()) {
    fprintf(stderr, "[sim] servo rule violations: %u\n", (unsigned)sim_servo_violations());
    return 4;
  }
  return 0;
}

// ── 연결마다 새 프로세스 (= 리셋) ────────────────────────────
static int supervise(int argc, char** argv) {
  char exe[1024];
  if (!sim_self_exe(exe, sizeof(exe))) {
    fprintf(stderr, "[sim] cannot find own path · use --once\n");
    return 2;
  }
  char quoted[1030];
  snprintf(quoted, sizeof(quoted), strchr(exe, ' ') ? "\"%s\"" : "%s", exe);
  char once[] = "--once";
  char* args[64];
  int n = 0;
  args[n++] = quoted;
  args[n++] = once;
  for (int i = 1; i < argc && n < 63; i++) args[n++] = argv[i];
  args[n] = nullptr;
  for (;;) {
    const int rc = sim_spawn_wait(exe, args);
    if (rc == 3 || rc < 0) return rc < 0 ? 2 : rc;  // 포트를 못 열면 멈춤
    sim_sleep_ms(50);
  }
}

static void usage() {
  fprintf(stderr,
          "pc-simulator [--port 7001] [--once] [--person] [--dist 18.4] [--noise 0.3] [--person-cm 12] [--boot-ms 800] "
          "[--verbose] [--stay] [--jam-out] [--jam-in] [--us-dead] [--wet]\n");
}

int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    const char* a = argv[i];
    const bool more = i + 1 < argc;
    if (!strcmp(a, "--port") && more) opt_port = (uint16_t)atoi(argv[++i]);
    else if (!strcmp(a, "--once")) opt_once = true;
    else if (!strcmp(a, "--person")) opt_person = true;
    else if (!strcmp(a, "--dist") && more) opt_empty_cm = atof(argv[++i]);
    else if (!strcmp(a, "--noise") && more) opt_noise_cm = atof(argv[++i]);
    else if (!strcmp(a, "--person-cm") && more) opt_person_cm = atof(argv[++i]);
    else if (!strcmp(a, "--boot-ms") && more) opt_boot_ms = atoi(argv[++i]);
    else if (!strcmp(a, "--verbose")) g_sim_verbose = true;
    else if (!strcmp(a, "--stay")) opt_person = opt_stay = true;
    else if (!strcmp(a, "--jam-out")) opt_jam_out = true;
    else if (!strcmp(a, "--jam-in")) opt_jam_in = true;
    else if (!strcmp(a, "--us-dead")) opt_us_dead = true;
    else if (!strcmp(a, "--wet")) opt_wet = true;
    else {
      usage();
      return 2;
    }
  }
  setvbuf(stderr, nullptr, _IONBF, 0);
  return opt_once ? run_board() : supervise(argc, argv);
}
