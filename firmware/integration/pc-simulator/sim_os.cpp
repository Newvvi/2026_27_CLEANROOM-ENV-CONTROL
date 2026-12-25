// 🎯 목적: pc-simulator 운영체제 부분 — Winsock · POSIX 소켓 · 단조 시계 · 자식 프로세스 (윈도우 · 리눅스 · 맥)
// 📍 핀: 없음
// 👤 담당: integration · 박지원
// 📅 2026-12-17
#include "sim_os.h"

#include <chrono>
#include <cstring>
#include <thread>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <mmsystem.h>
#include <process.h>
typedef SOCKET os_sock;
#else
#include <arpa/inet.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <signal.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>
typedef int os_sock;
#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0
#endif
#endif

bool sim_net_init() {
#ifdef _WIN32
  timeBeginPeriod(1);  // select 대기를 1ms 단위로 (기본 15.6ms → loop가 느려 보임)
  WSADATA wsa;
  return WSAStartup(MAKEWORD(2, 2), &wsa) == 0;
#else
  signal(SIGPIPE, SIG_IGN);  // 상대가 끊은 뒤 send해도 죽지 않게
  return true;
#endif
}

sim_sock sim_listen(const char* host, uint16_t port) {
  const os_sock s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
#ifdef _WIN32
  if (s == INVALID_SOCKET) return SIM_BAD_SOCK;
#else
  if (s < 0) return SIM_BAD_SOCK;
  int yes = 1;  // 다시 실행할 때 같은 포트를 바로 쓰게 (윈도우는 SO_REUSEADDR 뜻이 달라서 쓰지 않음)
  setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
#endif
  sockaddr_in addr;
  memset(&addr, 0, sizeof(addr));
  addr.sin_family = AF_INET;
  addr.sin_port = htons(port);
  inet_pton(AF_INET, host, &addr.sin_addr);
  if (bind(s, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0 || listen(s, 1) != 0) {
    sim_close((sim_sock)s);
    return SIM_BAD_SOCK;
  }
  return (sim_sock)s;
}

sim_sock sim_accept(sim_sock listener) {
  const os_sock c = accept((os_sock)listener, nullptr, nullptr);
#ifdef _WIN32
  if (c == INVALID_SOCKET) return SIM_BAD_SOCK;
#else
  if (c < 0) return SIM_BAD_SOCK;
#endif
  int one = 1;  // 짧은 줄을 바로 보냄
  setsockopt(c, IPPROTO_TCP, TCP_NODELAY, reinterpret_cast<const char*>(&one), sizeof(one));
  return (sim_sock)c;
}

void sim_close(sim_sock s) {
  if (s == SIM_BAD_SOCK) return;
#ifdef _WIN32
  closesocket((SOCKET)s);
#else
  close((int)s);
#endif
}

static bool readable(sim_sock s, int timeout_ms) {
  fd_set rd;
  FD_ZERO(&rd);
#ifdef _WIN32
  FD_SET((SOCKET)s, &rd);
#else
  FD_SET((int)s, &rd);
#endif
  timeval tv;
  tv.tv_sec = timeout_ms / 1000;
  tv.tv_usec = (timeout_ms % 1000) * 1000;
  return select((int)s + 1, &rd, nullptr, nullptr, &tv) > 0;
}

int sim_recv(sim_sock s, uint8_t* buf, int cap) {
  if (!readable(s, 0)) return 0;
#ifdef _WIN32
  const int n = recv((SOCKET)s, reinterpret_cast<char*>(buf), cap, 0);
#else
  const int n = (int)recv((int)s, buf, (size_t)cap, 0);
#endif
  return n > 0 ? n : -1;  // 읽을 수 있는데 0 → 상대가 닫음
}

bool sim_send_all(sim_sock s, const uint8_t* buf, size_t n) {
  while (n > 0) {
#ifdef _WIN32
    const int k = send((SOCKET)s, reinterpret_cast<const char*>(buf), (int)n, 0);
#else
    const int k = (int)send((int)s, buf, n, MSG_NOSIGNAL);
#endif
    if (k <= 0) return false;
    buf += k;
    n -= (size_t)k;
  }
  return true;
}

void sim_wait_readable(sim_sock s, int timeout_ms) { (void)readable(s, timeout_ms); }

uint64_t sim_now_us() {
  using namespace std::chrono;
  return (uint64_t)duration_cast<microseconds>(steady_clock::now().time_since_epoch()).count();
}

void sim_sleep_ms(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }

bool sim_self_exe(char* buf, size_t cap) {
#ifdef _WIN32
  const DWORD n = GetModuleFileNameA(nullptr, buf, (DWORD)cap);
  return n > 0 && n < cap;
#else
  const ssize_t n = readlink("/proc/self/exe", buf, cap - 1);
  if (n <= 0) return false;
  buf[n] = '\0';
  return true;
#endif
}

int sim_spawn_wait(const char* exe, char* const* argv) {
#ifdef _WIN32
  const intptr_t rc = _spawnv(_P_WAIT, exe, argv);
  return (int)rc;
#else
  const pid_t pid = fork();
  if (pid < 0) return -1;
  if (pid == 0) {
    execv(exe, argv);
    _exit(127);
  }
  int status = 0;
  if (waitpid(pid, &status, 0) < 0) return -1;
  return WIFEXITED(status) ? WEXITSTATUS(status) : -1;
#endif
}
