// 🎯 목적: 운전 모드 — 자동 · 수동 · 비상 정지 · 수동 10분 · 연결 끊김 (firmware/main/README.md 6장)
// 📍 핀: 없음
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include "framework.h"

const char* mode_name(Mode m);              // "auto" · "manual" · "estop"
void mode_set(Mode m, const char* why);     // 바뀔 때만 evt mode to_* (why)
void mode_cmd(const Cmd& c, Reply& r);      // op mode
void mode_touch(uint32_t now);              // 수동 명령이 왔음 → 10분 다시
void mode_tick(uint32_t now);               // ③ 수동 10분 시간 제한
void mode_link_lost();                      // 파이 연결 3초 끊김 → 수동이면 자동
