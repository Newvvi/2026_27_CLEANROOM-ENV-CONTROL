// 🎯 목적: pc-simulator용 Servo 대역 — 각도 · attach 상태를 핀별로 기록 (한 번에 1개 규칙을 여기서 검사)
// 📍 핀: 없음 (가짜)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include <stdint.h>

class Servo {
 public:
  uint8_t attach(int pin);
  uint8_t attach(int pin, int min_us, int max_us);
  void detach();
  void write(int value);
  int read() const { return angle_; }
  bool attached() const { return attached_; }

 private:
  int pin_ = -1;
  int angle_ = 90;  // 진짜 라이브러리처럼 기본 90° (write 없이 attach하면 90°로 튐)
  bool attached_ = false;
};
