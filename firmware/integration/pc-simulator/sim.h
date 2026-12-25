// 🎯 목적: pc-simulator 안쪽 약속 — Arduino 대역(arduino_stub.cpp) ↔ 실행부(sim_main.cpp)
// 📍 핀: 없음
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include <stdint.h>
#include "sim_os.h"

extern bool g_sim_verbose;

void sim_board_reset_clock();              // millis() = 0부터
void sim_serial_attach(sim_sock s);        // Serial = 이 소켓
bool sim_serial_connected();
void sim_serial_flush();                   // 모아 둔 보낼 글자를 보냄
int sim_servo_angle(uint8_t pin);          // 서보가 마지막으로 받은 각도 (-1 아직)
uint32_t sim_servo_since(uint8_t pin);     // 그 각도가 된 때 (ms)
uint32_t sim_servo_violations();           // 서보 2개 이상이 동시에 attach된 횟수 (0이어야 함)
int sim_pwm(uint8_t pin);                  // 마지막 analogWrite 값 (0~255)
// 아래 셋은 실행부(sim_main.cpp · scenario_test.cpp)가 만들어요
unsigned long sim_echo_us(uint8_t pin, uint32_t now_ms);  // pulseIn 대역 (사람 모형)
int sim_digital_in(uint8_t pin, uint32_t now_ms);         // 문 닫힘 접점 등 · -1이면 마지막에 쓴 값
int sim_analog_in(uint8_t pin, uint32_t now_ms);          // 0~1023
