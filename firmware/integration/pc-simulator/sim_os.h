// 🎯 목적: pc-simulator 운영체제 부분 — TCP 소켓 · 시간 · 자기 자신 다시 실행 (Arduino.h와 섞지 않으려고 따로)
// 📍 핀: 없음
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#pragma once
#include <stddef.h>
#include <stdint.h>

typedef intptr_t sim_sock;
const sim_sock SIM_BAD_SOCK = -1;

bool sim_net_init();
sim_sock sim_listen(const char* host, uint16_t port);   // 실패하면 SIM_BAD_SOCK
sim_sock sim_accept(sim_sock listener);                  // 연결이 올 때까지 기다림
void sim_close(sim_sock s);
int sim_recv(sim_sock s, uint8_t* buf, int cap);        // 기다리지 않음 · >0 받은 수 · 0 없음 · -1 끊김
bool sim_send_all(sim_sock s, const uint8_t* buf, size_t n);
void sim_wait_readable(sim_sock s, int timeout_ms);
uint64_t sim_now_us();                                   // 단조 시계
void sim_sleep_ms(int ms);
bool sim_self_exe(char* buf, size_t cap);
int sim_spawn_wait(const char* exe, char* const* argv);  // 자식 실행 · 끝날 때까지 기다림 · 종료 코드
