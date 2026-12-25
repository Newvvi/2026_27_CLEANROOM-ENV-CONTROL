// 🎯 목적: pc-simulator Arduino 대역 — millis · micros · 핀 · pulseIn · Serial(TCP) · Servo (한 번에 1개 검사)
// 📍 핀: 없음 (가짜 · 메가 핀 번호 0~69만 기록)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#include <Arduino.h>
#include <Servo.h>

#include <cstdio>

#include "sim.h"
#include "sim_lcd.h"

bool g_sim_verbose = false;

// ── 시간 ────────────────────────────────────────────────────
static uint64_t t0_us = 0;
void sim_board_reset_clock() { t0_us = sim_now_us(); }
uint32_t millis() { return (uint32_t)((sim_now_us() - t0_us) / 1000ULL); }
uint32_t micros() { return (uint32_t)(sim_now_us() - t0_us); }
void delay(uint32_t ms) { sim_sleep_ms((int)ms); }
void delayMicroseconds(unsigned int us) { (void)us; }

// ── 핀 ──────────────────────────────────────────────────────
static const int N_PINS = 70;
static uint8_t pin_level[N_PINS];
static int pwm[N_PINS];
static uint8_t pin_mode[N_PINS];
static void drive(uint8_t pin) { sim_lcd_drive(pin, pin_mode[pin] == OUTPUT && !pin_level[pin]); }
void pinMode(uint8_t pin, uint8_t mode) {
  if (pin >= N_PINS) return;
  pin_mode[pin] = mode;
  drive(pin);
}
void digitalWrite(uint8_t pin, uint8_t val) {
  if (pin >= N_PINS) return;
  pin_level[pin] = val ? 1 : 0;
  drive(pin);
}
int digitalRead(uint8_t pin) {
  const int in = sim_digital_in(pin, millis());
  if (in >= 0) return in;
  const int lcd = sim_lcd_read(pin);
  if (lcd >= 0) return lcd;
  return pin < N_PINS ? pin_level[pin] : 0;
}
int analogRead(uint8_t pin) { return sim_analog_in(pin, millis()); }
void analogWrite(uint8_t pin, int val) {
  if (pin < N_PINS) pwm[pin] = val < 0 ? 0 : (val > 255 ? 255 : val);
}
int sim_pwm(uint8_t pin) { return pin < N_PINS ? pwm[pin] : 0; }
unsigned long pulseIn(uint8_t pin, uint8_t state, unsigned long timeout_us) {
  (void)state;
  const unsigned long us = sim_echo_us(pin, millis());
  return us > timeout_us ? 0 : us;
}

// ── Serial = TCP ────────────────────────────────────────────
HostSerial Serial;
static sim_sock g_sock = SIM_BAD_SOCK;
static bool g_connected = false;
static uint8_t rxq[4096];
static size_t rx_head = 0, rx_tail = 0;  // [tail, head)
static uint8_t txq[1024];
static size_t tx_len = 0;

void sim_serial_attach(sim_sock s) {
  g_sock = s;
  g_connected = true;
}
bool sim_serial_connected() { return g_connected; }

static void disconnect() {
  if (!g_connected) return;
  g_connected = false;
  fprintf(stderr, "[sim] client disconnected\n");
}

static void pump() {
  if (!g_connected || rx_head != rx_tail) return;
  uint8_t buf[512];
  const int n = sim_recv(g_sock, buf, sizeof(buf));
  if (n < 0) {
    disconnect();
    return;
  }
  if (n == 0) return;
  rx_head = rx_tail = 0;
  memcpy(rxq, buf, (size_t)n);
  rx_head = (size_t)n;
  if (g_sim_verbose) fprintf(stderr, "[rx] %.*s", n, reinterpret_cast<const char*>(buf));
}

void sim_serial_flush() {
  if (!tx_len) return;
  if (g_connected && !sim_send_all(g_sock, txq, tx_len)) disconnect();
  if (g_sim_verbose) fprintf(stderr, "[tx] %.*s", (int)tx_len, reinterpret_cast<const char*>(txq));
  tx_len = 0;
}

int HostSerial::available() {
  pump();
  return (int)(rx_head - rx_tail);
}

int HostSerial::read() {
  pump();
  if (rx_head == rx_tail) return -1;
  return rxq[rx_tail++];
}

size_t HostSerial::write(uint8_t c) {
  if (tx_len >= sizeof(txq)) sim_serial_flush();
  txq[tx_len++] = c;
  if (c == '\n') sim_serial_flush();  // 한 줄씩 보냄
  return 1;
}

size_t HostSerial::write(const uint8_t* buf, size_t n) {
  for (size_t i = 0; i < n; i++) write(buf[i]);
  return n;
}

size_t HostSerial::print(const char* s) { return write(reinterpret_cast<const uint8_t*>(s), strlen(s)); }

size_t HostSerial::print(long v) {
  char b[24];
  snprintf(b, sizeof(b), "%ld", v);
  return print(b);
}

size_t HostSerial::print(unsigned long v) {
  char b[24];
  snprintf(b, sizeof(b), "%lu", v);
  return print(b);
}

size_t HostSerial::print(double v, int digits) {
  char b[40];
  snprintf(b, sizeof(b), "%.*f", digits, v);
  return print(b);
}

// ── Servo ───────────────────────────────────────────────────
static int servo_angle[N_PINS];
static uint32_t servo_since[N_PINS];
static int attached_count = 0;
static uint32_t violations = 0;
static bool servo_init = false;

static void servo_table_init() {
  if (servo_init) return;
  for (int i = 0; i < N_PINS; i++) servo_angle[i] = -1;
  servo_init = true;
}

static void servo_move(int pin, int deg) {  // attach된 서보만 실제로 움직임
  servo_table_init();
  if (pin < 0 || pin >= N_PINS || servo_angle[pin] == deg) return;
  servo_angle[pin] = deg;
  servo_since[pin] = millis();
  if (g_sim_verbose) fprintf(stderr, "[servo] t=%u D%d -> %d deg\n", (unsigned)millis(), pin, deg);
}

int sim_servo_angle(uint8_t pin) {
  servo_table_init();
  return pin < N_PINS ? servo_angle[pin] : -1;
}
uint32_t sim_servo_since(uint8_t pin) { return pin < N_PINS ? servo_since[pin] : 0; }
uint32_t sim_servo_violations() { return violations; }

uint8_t Servo::attach(int pin) { return attach(pin, 544, 2400); }

uint8_t Servo::attach(int pin, int min_us, int max_us) {
  (void)min_us;
  (void)max_us;
  if (!attached_) {
    attached_count++;
    if (attached_count > 1) {
      violations++;
      fprintf(stderr, "[sim] !!! %d servos attached at once (D%d) — power rule broken\n", attached_count, pin);
    }
  }
  pin_ = pin;
  attached_ = true;
  servo_move(pin_, angle_);
  return 0;
}

void Servo::detach() {
  if (!attached_) return;
  attached_ = false;
  attached_count--;
}

void Servo::write(int value) {
  if (value < 0) value = 0;
  if (value > 180) value = 180;
  angle_ = value;
  if (attached_) servo_move(pin_, angle_);
}
