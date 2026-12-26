// 🎯 목적: LCD1602 #2 #3 — RC522 바로 위에 출입 안내 단어 (파트/통합관제/에어샤워실.md 3장)
//   흰색 READY / TAP CARD · 초록 ENTER · 빨강 WAIT · 빨강 깜빡 ERROR / CALL STAFF (sh의 Light 값 그대로)
//   화면은 바뀔 때만, loop 한 번에 글자 1개씩 써요. LCD가 없거나 선이 빠져도 기다리지 않아서 문 순서는 그대로 가요.
// 📍 핀: #2 D47 SDA · D48 SCL · #3 D31 SDA · D32 SCL · I2C 백팩(PCF8574) 주소는 0x27과 0x3F를 찾아봄
//   LCD마다 핀이 따로라 주소가 같아도 돼요. SDP810의 I2C(D20 · D21)와도 따로예요.
// 👤 담당: integration · 박지원
// 📅 2026-12-26
#include "door_lcd.h"
#include "air_shower.h"

// 백팩의 PCF8574 → LCD1602 연결 (흔한 배치 · 실물 확인 필요)
enum : uint8_t { P_RS = 0x01, P_E = 0x04, P_BL = 0x08 };  // P1 = RW (늘 0) · P4~P7 = D4~D7
static const uint8_t LCD_COLS = 16;
static const uint8_t LCD_CELLS = 2 * (LCD_COLS + 1);  // 줄마다 자리 명령 1개 + 글자 16개
static const uint8_t ST_FIND = 0;                     // LCD 찾기
static const uint8_t ST_RUN = 100;                    // 준비 끝. 그 사이 값은 준비 순서

struct Step {
  uint8_t value;
  bool nibble;  // true = 4비트만 (8비트로 시작하는 LCD를 4비트로 바꾸는 순서)
  uint8_t wait_ms;
};
static const Step INIT[] = {
  {0x30, true, 5}, {0x30, true, 1}, {0x30, true, 1}, {0x20, true, 1},
  {0x28, false, 1}, {0x08, false, 1}, {0x01, false, 3}, {0x06, false, 1}, {0x0C, false, 1},
};
static const uint8_t N_INIT = sizeof(INIT) / sizeof(INIT[0]);

struct Lcd {
  uint8_t sda;
  uint8_t scl;
  uint8_t addr;
  uint8_t state;
  uint8_t cell;  // 다음에 쓸 칸 (LCD_CELLS = 다 씀)
  Light shown;
  uint32_t t0;
  uint16_t wait_ms;
};
static Lcd lcd[2] = {
  {PIN_LCD_IN_SDA, PIN_LCD_IN_SCL, LCD_ADDR_A, ST_FIND, 0, LT_RED, 0, LCD_BOOT_MS},
  {PIN_LCD_OUT_SDA, PIN_LCD_OUT_SCL, LCD_ADDR_A, ST_FIND, 0, LT_RED, 0, LCD_BOOT_MS},
};
static uint8_t turn = 0;

// ---- I2C 보내기 (HIGH는 핀을 놓아서 풀업이 올림 · LOW만 직접 당김) ----
static void pin_low(uint8_t pin) {
  digitalWrite(pin, LOW);  // 먼저 LOW → 출력으로 바꿀 때 HIGH가 나가지 않게
  pinMode(pin, OUTPUT);
}
static void pin_free(uint8_t pin) { pinMode(pin, INPUT_PULLUP); }
static void bit_wait() { delayMicroseconds(4); }

static bool bus_idle(const Lcd& d) { return digitalRead(d.sda) == HIGH && digitalRead(d.scl) == HIGH; }

static bool put_byte(const Lcd& d, uint8_t v) {  // 돌려줌: LCD가 받았는지 (ACK)
  for (uint8_t i = 0; i < 8; i++, v <<= 1) {
    if (v & 0x80) pin_free(d.sda);
    else pin_low(d.sda);
    bit_wait();
    pin_free(d.scl);
    bit_wait();
    pin_low(d.scl);
  }
  pin_free(d.sda);
  bit_wait();
  pin_free(d.scl);
  bit_wait();
  const bool ack = digitalRead(d.sda) == LOW;
  pin_low(d.scl);
  return ack;
}

static bool send(const Lcd& d, const uint8_t* data, uint8_t n) {
  if (!bus_idle(d)) return false;  // 전원이 없거나 선이 GND에 닿음
  pin_low(d.sda);                  // 시작
  bit_wait();
  pin_low(d.scl);
  bool ok = put_byte(d, (uint8_t)(d.addr << 1));
  for (uint8_t i = 0; ok && i < n; i++) ok = put_byte(d, data[i]);
  pin_low(d.sda);  // 끝
  bit_wait();
  pin_free(d.scl);
  bit_wait();
  pin_free(d.sda);
  bit_wait();
  return ok;
}

// ---- LCD1602 ----
static bool lcd_put(const Lcd& d, uint8_t v, uint8_t rs, bool nibble_only) {
  const uint8_t hi = (uint8_t)((v & 0xF0) | P_BL | rs);
  const uint8_t lo = (uint8_t)((v << 4) | P_BL | rs);
  const uint8_t b[4] = {(uint8_t)(hi | P_E), hi, (uint8_t)(lo | P_E), lo};
  return send(d, b, nibble_only ? 2 : 4);
}

static const char* word_of(Light x, uint8_t row) {
  if (x == LT_WHITE) return row ? "TAP CARD" : "READY";
  if (x == LT_RED_BLINK) return row ? "CALL STAFF" : "ERROR";
  if (row) return "";
  return x == LT_GREEN ? "ENTER" : "WAIT";
}

static char cell_char(Light x, uint8_t row, uint8_t col) {  // 가운데 맞춤
  const char* w = word_of(x, row);
  const uint8_t n = (uint8_t)strlen(w);
  const uint8_t left = (uint8_t)((LCD_COLS - n) / 2);
  return (col >= left && col < left + n) ? w[col - left] : ' ';
}

static void rest(Lcd& d, uint32_t now, uint16_t ms) {
  d.t0 = now;
  d.wait_ms = ms;
}

static void lost(Lcd& d, uint32_t now) {  // 대답이 없음 → 다른 주소로, 잠시 뒤 처음부터
  d.addr = d.addr == LCD_ADDR_A ? LCD_ADDR_B : LCD_ADDR_A;
  d.state = ST_FIND;
  rest(d, now, LCD_RETRY_MS);
}

static void step(Lcd& d, Light want, uint32_t now) {
  if (d.state == ST_RUN && want != d.shown) {  // 단어가 바뀜 → 첫 칸부터 다시
    d.shown = want;
    d.cell = 0;
  } else if (!ms_passed(now, d.t0, d.wait_ms)) {
    return;
  }
  if (d.state == ST_FIND) {
    if (!send(d, nullptr, 0)) return lost(d, now);
    d.state = 1;
    return rest(d, now, 1);
  }
  if (d.state != ST_RUN) {
    const Step& s = INIT[d.state - 1];
    if (!lcd_put(d, s.value, 0, s.nibble)) return lost(d, now);
    rest(d, now, (uint16_t)(s.wait_ms + 1));
    if (++d.state > N_INIT) {
      d.state = ST_RUN;
      d.shown = want;
      d.cell = 0;
    }
    return;
  }
  if (d.cell >= LCD_CELLS) {  // 다 썼으면 가끔 살아 있는지만 확인
    if (!send(d, nullptr, 0)) return lost(d, now);
    return rest(d, now, LCD_RETRY_MS);
  }
  const uint8_t row = d.cell / (LCD_COLS + 1);
  const uint8_t k = d.cell % (LCD_COLS + 1);
  const bool ok = k == 0 ? lcd_put(d, row ? 0xC0 : 0x80, 0, false)
                         : lcd_put(d, (uint8_t)cell_char(d.shown, row, (uint8_t)(k - 1)), P_RS, false);
  if (!ok) return lost(d, now);
  d.cell++;
  rest(d, now, 0);
}

void door_lcd_begin() {
  const uint32_t now = millis();
  for (Lcd& d : lcd) {
    pin_free(d.sda);
    pin_free(d.scl);
    rest(d, now, LCD_BOOT_MS);
  }
}

void door_lcd_update(uint32_t now) {
  turn ^= 1;
  step(lcd[turn], turn == 0 ? sh_light_in() : sh_light_out(), now);
}

bool door_lcd_ok(uint8_t i) { return i < 2 && lcd[i].state == ST_RUN; }
