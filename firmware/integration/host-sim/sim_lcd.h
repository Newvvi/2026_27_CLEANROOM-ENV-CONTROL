// 🎯 목적: LCD1602 + I2C 백팩(PCF8574) 대역 — 핀 전압을 읽어 화면에 뜬 글자를 만들어요 (door_lcd 시험)
// 📍 핀: config.h의 LCD1602 핀 4개 (가짜)
// 👤 담당: integration · 박지원
// 📅 2026-12-24
#pragma once
#include <stdint.h>

#include <string>

void sim_lcd_plug(int i, bool on, uint8_t addr = 0x27);  // i = 0 안쪽 문 · 1 바깥문. 처음엔 둘 다 안 꽂혀 있음
std::string sim_lcd_text(int i, int row);                // 화면 한 줄 (16칸)
void sim_lcd_drive(uint8_t pin, bool low);               // 메가가 핀을 LOW로 당김 · 놓음
int sim_lcd_read(uint8_t pin);                           // LCD 핀이 아니면 -1
