// 🎯 목적: 메가 ↔ 파이 통신 (메가_라즈베리파이_메시지_형식.md v0.3) — main.ino가 부르는 함수
// 📍 핀: USB 시리얼 (Serial · 115200 8N1)
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include "framework.h"

void comm_begin();                         // Serial 시작
void comm_send_hello();                    // setup 끝에 한 번
void comm_poll();                          // ① loop마다 · 쌓인 줄을 조금씩 내보내고 받은 글자를 줄로 모아 명령 처리
void comm_link_tick(uint32_t now);         // ③ 파이 줄이 3초 동안 없으면 link_lost
void comm_send_scheduled(uint32_t now);    // ⑤ 0.1초 박자 · hb +0.0 · air +0.1 · th +0.3 · sh +0.5초
void comm_loop_mark();                     // loop 시작마다 (hb의 loop · lmax)
void comm_flush();                         // 쌓인 줄이 다 나갈 때까지 기다림 (일부러 멈추기 전에만)
bool comm_link_up();
