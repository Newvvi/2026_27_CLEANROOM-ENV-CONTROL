// 🎯 목적: LCD1602 + I2C 백팩(PCF8574) 대역 (sim_lcd.h)
// 📍 핀: config.h의 LCD1602 핀 4개 (가짜)
// 👤 담당: integration · 박지원
// 📅 2026-12-24
#include "sim_lcd.h"

#include "../../main/src/integration/config.h"

struct SimLcd {
  uint8_t sda, scl;
  bool on = false;
  uint8_t addr = 0x27;
  bool m_sda_low = false, m_scl_low = false;  // 메가가 당기는지
  bool ack = false;                           // LCD가 SDA를 당기는지
  bool active = false;
  int bits = 0;
  int bytes = 0;
  uint8_t shift = 0, port = 0;
  bool four = false, half = false;
  uint8_t high = 0;
  int cursor = 0;
  char cells[0x80];

  SimLcd(uint8_t a, uint8_t b) : sda(a), scl(b) { power(); }
  void power() {
    ack = active = four = half = false;
    bits = bytes = 0;
    port = 0;
    for (char& c : cells) c = '#';  // 지우기 명령을 받아야 빈칸
  }
  void nibble(uint8_t v, bool rs) {
    if (!four) {
      if (!rs && v == 0x2) four = true;
      return;
    }
    if (!half) {
      high = v;
      half = true;
      return;
    }
    half = false;
    const uint8_t b = (uint8_t)(high << 4 | v);
    if (rs) cells[cursor++ & 0x7F] = (char)b;
    else if (b & 0x80) cursor = b & 0x7F;
    else if (b == 0x01) {
      for (char& c : cells) c = ' ';
      cursor = 0;
    }
  }
  void byte_in(uint8_t v) {  // 백팩 출력이 바뀜 · E가 내려갈 때 LCD가 4비트를 읽음
    if ((port & 0x04) && !(v & 0x04)) nibble(port >> 4, port & 0x01);
    port = v;
  }
  void change(bool sda_low, bool scl_low) {
    const bool sda_was = m_sda_low, scl_was = m_scl_low;
    m_sda_low = sda_low;
    m_scl_low = scl_low;
    if (!on) return;
    if (!scl_low && !scl_was && sda_low != sda_was) {  // SCL이 HIGH일 때 SDA가 움직임 = 시작 · 끝
      active = sda_low;
      bits = bytes = 0;
      ack = false;
    } else if (active && scl_was && !scl_low) {  // SCL 올라감
      if (bits < 8) shift = (uint8_t)(shift << 1 | (sda_low ? 0 : 1));
      bits++;
    } else if (active && !scl_was && scl_low) {  // SCL 내려감
      if (bits == 8) {
        if (bytes++ == 0) {
          if (shift != (uint8_t)(addr << 1)) active = false;
        } else {
          byte_in(shift);
        }
        ack = active;
      } else if (bits == 9) {
        bits = 0;
        ack = false;
      }
    }
  }
};
static SimLcd lcds[2] = {{PIN_LCD_IN_SDA, PIN_LCD_IN_SCL}, {PIN_LCD_OUT_SDA, PIN_LCD_OUT_SCL}};

void sim_lcd_plug(int i, bool on, uint8_t addr) {
  lcds[i].on = on;
  lcds[i].addr = addr;
  lcds[i].power();
}
std::string sim_lcd_text(int i, int row) { return std::string(lcds[i].cells + (row ? 0x40 : 0), 16); }
void sim_lcd_drive(uint8_t pin, bool low) {
  for (SimLcd& d : lcds) {
    if (pin == d.sda) d.change(low, d.m_scl_low);
    if (pin == d.scl) d.change(d.m_sda_low, low);
  }
}
int sim_lcd_read(uint8_t pin) {
  for (const SimLcd& d : lcds) {
    if (pin == d.sda) return !(d.m_sda_low || d.ack);
    if (pin == d.scl) return !d.m_scl_low;
  }
  return -1;
}
