// 🎯 목적: pc-simulator용 Arduino.h 대역 — firmware/main 틀이 쓰는 만큼만 (시간 · 핀 · pulseIn · Serial)
// 📍 핀: 없음 (가짜 · 노트북에서)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef uint8_t byte;
typedef bool boolean;

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define A0 54  // 메가 아날로그 핀 번호
#define A1 55
#define A2 56
#define A3 57
#define DEC 10
#define PROGMEM
#ifndef _BV
#define _BV(bit) (1u << (bit))
#endif

class __FlashStringHelper;
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))

uint32_t millis();
uint32_t micros();
void delay(uint32_t ms);
void delayMicroseconds(unsigned int us);
void pinMode(uint8_t pin, uint8_t mode);
void digitalWrite(uint8_t pin, uint8_t val);
int digitalRead(uint8_t pin);
int analogRead(uint8_t pin);
void analogWrite(uint8_t pin, int val);
unsigned long pulseIn(uint8_t pin, uint8_t state, unsigned long timeout_us = 1000000UL);

// Print = 글자 하나를 쓰는 write만 있으면 나머지 print를 줌 (Arduino와 같은 모양 · 쓰는 만큼만)
class Print {
 public:
  virtual ~Print() {}
  virtual size_t write(uint8_t c) = 0;
  virtual size_t write(const uint8_t* buf, size_t n);
  size_t print(const char* s);
  size_t print(const __FlashStringHelper* s) { return print(reinterpret_cast<const char*>(s)); }
  size_t print(char c) { return write((uint8_t)c); }
  size_t print(unsigned char v) { return print((unsigned long)v); }
  size_t print(int v) { return print((long)v); }
  size_t print(unsigned int v) { return print((unsigned long)v); }
  size_t print(long v);
  size_t print(unsigned long v);
  size_t print(double v, int digits = 2);
  size_t println() { return write((uint8_t)'\n'); }
  template <typename T>
  size_t println(T v) {
    const size_t n = print(v);
    return n + println();
  }
};

// Serial = TCP 소켓 (sim_main.cpp가 연결) · ArduinoJson은 write() 두 개로 씀
class HostSerial : public Print {
 public:
  using Print::write;
  void begin(unsigned long baud) { (void)baud; }
  int available();
  int read();
  size_t write(uint8_t c) override;
  int availableForWrite() { return 63; }  // 메가 보내기 버퍼 64바이트가 비었을 때
  void flush() {}
  explicit operator bool() const { return true; }
};
extern HostSerial Serial;
