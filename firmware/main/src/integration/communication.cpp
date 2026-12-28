// 🎯 목적: 메가 ↔ 파이 통신 — 줄 받기(넘침 처리) · 명령 나누기 · 같은 id 막기(최근 8개) · hello · hb · tel · evt · ack
// 📍 핀: USB 시리얼 (Serial · 115200 8N1) · 다른 용도 금지
// 👤 담당: integration · 박지원
// 📅 2026-12-28
//
// 규칙은 docs/메가_라즈베리파이_메시지_형식.md v0.3 · 시험은 pi/common/protocol_vectors.json
// JSON: 받기는 ArduinoJson 6 (고정 크기 문서 · 받은 줄 버퍼 안에서 바로 해석 · 힙 없음)
//       보내기는 tel만 ArduinoJson (모듈 약속이 JsonObject) · hb · evt · ack · hello는 직접 씀 (메모리 절약)
//       모든 줄은 보내기 줄(tx)에 먼저 쌓고 loop마다 조금씩 내보냄 (loop가 USB를 기다리지 않게)
#include "communication.h"
#include "temp_humid_reference.h"
#include "mode.h"
#include "safety.h"

static const char SRC_COMM[] = "comm";

// ── 받기 ────────────────────────────────────────────────────
static char rx_buf[COMM_RX_MAX + 1];
static uint8_t rx_len = 0;
static bool rx_over = false;  // 줄이 COMM_RX_MAX를 넘음 → 줄 끝까지 버리고 bad_line too_long
static bool rx_bad = false;   // ASCII 글자가 아닌 것이 섞임 → bad_line parse

// ── 연결 ────────────────────────────────────────────────────
static uint32_t last_rx_ms = 0;
static bool link_up = true;   // 켜진 뒤 3초 안에 파이 줄이 없으면 link_lost

// ── 같은 id (최근 DEDUPE_SIZE개와 결과) ────────────────────────
struct Seen {
  uint16_t id;  // 0 = 빈 칸
  bool ok;
  bool queued;
  const char* why;
};
static Seen seen[DEDUPE_SIZE];
static uint8_t seen_next = 0;

// ── JSON 문서 (전역 고정 크기 → 컴파일 결과의 "전역 변수"에 보임) ────
static StaticJsonDocument<JSON_OBJECT_SIZE(10)> in_doc;
static StaticJsonDocument<JSON_OBJECT_SIZE(TEL_MAX_FIELDS)> out_doc;

// ── loop 시간 (hb) ──────────────────────────────────────────
static uint32_t lp_last_us = 0;
static uint32_t lp_sum_us = 0;
static uint32_t lp_max_us = 0;
static uint32_t lp_count = 0;
static bool lp_started = false;

static uint8_t slot = 0;  // 0.1초 박자 번호 0~9

// ── 남은 SRAM ───────────────────────────────────────────────
#ifdef __AVR__
extern "C" {
extern char* __brkval;
extern char __heap_start;
}
static int16_t free_ram() {
  char top;
  const char* heap_end = __brkval ? __brkval : &__heap_start;
  return (int16_t)(&top - heap_end);
}
#else
static int16_t free_ram() { return 4321; }  // pc-simulator: 고정값
#endif

// ── 보내기 줄 ────────────────────────────────────────────────
// Serial의 보내기 버퍼는 64바이트라 200바이트 줄을 바로 쓰면 loop가 10ms 넘게 기다려요.
// 여기에 쌓아 두고 loop마다 Serial에 빈 만큼만 옮겨요. 글자 순서는 쌓은 그대로예요.
// 줄이 꽉 차면 버리지 않고 앞 글자가 나갈 때까지 기다려요 (잘린 줄이 생기지 않게).
static_assert(COMM_TX_QUEUE >= 256 && (COMM_TX_QUEUE & (COMM_TX_QUEUE - 1)) == 0, "COMM_TX_QUEUE: 256, 512, 1024");

class TxQueue : public Print {
 public:
  using Print::write;
  size_t write(uint8_t c) override {
    if (count_ == COMM_TX_QUEUE) pop();
    buf_[(head_ + count_) & (COMM_TX_QUEUE - 1)] = c;
    count_++;
    return 1;
  }
  void drain() {  // 기다리지 않고 보낼 수 있는 만큼만
    int room = Serial.availableForWrite();
    while (room-- > 0 && count_) pop();
  }
  void flush_all() {  // 다 나갈 때까지 기다림
    while (count_) pop();
    Serial.flush();
  }

 private:
  void pop() {  // Serial 버퍼가 꽉 찼으면 Serial.write가 기다림
    Serial.write(buf_[head_]);
    head_ = (head_ + 1) & (COMM_TX_QUEUE - 1);
    count_--;
  }
  uint8_t buf_[COMM_TX_QUEUE];
  uint16_t head_ = 0;
  uint16_t count_ = 0;
};
static TxQueue tx;

void comm_flush() { tx.flush_all(); }

// ── 보내기 도우미 ─────────────────────────────────────────────
static char* u32_text(uint32_t x, char* p) {  // 돌려줌: 글자 끝
  char rev[10];
  uint8_t n = 0;
  do {
    rev[n++] = (char)('0' + x % 10);
    x /= 10;
  } while (x);
  while (n) *p++ = rev[--n];
  return p;
}

// 소수 2자리까지 · 끝의 0은 지움 · NAN → null · 돌려줌: 글자 수 (NUM_TEXT_MAX 안)
#define NUM_TEXT_MAX 16
static size_t num2_text(float x, char* out) {
  if (isnan(x) || isinf(x)) {
    strcpy(out, "null");
    return 4;
  }
  const bool big = x > 1.0e6f || x < -1.0e6f;  // 큰 값은 정수로
  long c = big ? (long)x : (long)(x * 100.0f + (x < 0.0f ? -0.5f : 0.5f));
  char* p = out;
  if (c < 0) {
    *p++ = '-';
    c = -c;
  }
  p = u32_text((uint32_t)(big ? c : c / 100), p);
  const uint8_t f = big ? 0 : (uint8_t)(c % 100);
  if (f) {
    *p++ = '.';
    *p++ = (char)('0' + f / 10);
    if (f % 10) *p++ = (char)('0' + f % 10);
  }
  *p = '\0';
  return (size_t)(p - out);
}

static void print_num2(float x) {
  char text[NUM_TEXT_MAX];
  num2_text(x, text);
  tx.print(text);
}

static void put_str(const __FlashStringHelper* key_part, const char* value) {  // ,"key":"value"
  tx.print(key_part);
  tx.print(value);
  tx.print('"');
}

static uint8_t u32_digits(uint32_t x) {
  uint8_t n = 1;
  while (x >= 10) {
    x /= 10;
    n++;
  }
  return n;
}

static void evt_core(const char* src, const char* name, const char* why, bool has_v, float v) {
  tx.print(F("{\"t\":\"evt\",\"ms\":"));
  tx.print(millis());
  put_str(F(",\"src\":\""), src);
  put_str(F(",\"name\":\""), name);
  if (why) put_str(F(",\"why\":\""), why);
  if (has_v) {
    tx.print(F(",\"v\":"));
    print_num2(v);
  }
  tx.print(F("}\n"));
}

void evt_send(const char* src, const char* name, const char* why) { evt_core(src, name, why, false, 0.0f); }
void evt_send_v(const char* src, const char* name, const char* why, float v) { evt_core(src, name, why, true, v); }

static void ack_send(uint16_t id, bool ok, const char* why, bool queued, bool dup) {
  tx.print(F("{\"t\":\"ack\",\"id\":"));
  tx.print(id);
  tx.print(ok ? F(",\"ok\":true") : F(",\"ok\":false"));
  if (!ok && why) put_str(F(",\"why\":\""), why);
  if (ok && queued) tx.print(F(",\"q\":true"));  // 기억해 둠 (exit)
  if (dup) tx.print(F(",\"dup\":true"));
  tx.print(F("}\n"));
}

void comm_send_hello() {
  tx.print('\n');  // 리셋 전에 보내다 만 줄 조각이 hello 앞에 붙지 않게 먼저 줄을 끊음 (파이는 빈 줄을 무시)
  tx.print(F("{\"t\":\"hello\",\"fw\":\"" FW_VERSION "\",\"proto\":"));
  tx.print(PROTO_VERSION);
  tx.print(F("}\n"));
}

static void send_hb(uint32_t now) {
  const float avg_ms = lp_count ? (float)lp_sum_us / (float)lp_count / 1000.0f : 0.0f;
  const float max_ms = (float)lp_max_us / 1000.0f;
  lp_sum_us = 0;
  lp_max_us = 0;
  lp_count = 0;
  tx.print(F("{\"t\":\"hb\",\"ms\":"));
  tx.print(now);
  put_str(F(",\"mode\":\""), mode_name(mode_get()));
  tx.print(F(",\"loop\":"));
  print_num2(avg_ms);
  tx.print(F(",\"lmax\":"));
  print_num2(max_ms);
  tx.print(F(",\"ram\":"));
  tx.print(free_ram());
  tx.print(F("}\n"));
}

// tel 값 하나의 글자 수. 소수는 text에 글자로도 만들어 둠 → 한 번만 바꿔요.
// (메가에서 ArduinoJson으로 소수를 바꾸면 하나에 1ms쯤 걸려요 · 가상 실행 값)
static size_t value_prepare(JsonVariant x, char* text) {
  text[0] = '\0';
  if (x.is<float>() && !x.is<long>()) {
    const float f = x.as<float>();
    if (!(f > 1.0e6f || f < -1.0e6f)) return num2_text(f, text);
  }
  return measureJson(x);  // 정수 · 참거짓 · 글자 · null · 아주 큰 소수
}

// tel 한 묶음. COMM_TX_MAX를 넘으면 v의 값들을 나눠 같은 ms · src로 여러 줄 (파이는 값 이름별로 합침)
static void send_tel(const Module& m, uint32_t now) {
  out_doc.clear();
  JsonObject v = out_doc.to<JsonObject>();
  m.tel(v);
  if (out_doc.overflowed()) evt_send(SRC_COMM, "tel_full", m.src);  // TEL_MAX_FIELDS를 늘려요
  // {"t":"tel","ms":N,"src":"xx","v":{ ... }}
  const size_t head = 16 + u32_digits(now) + 8 + strlen(m.src) + 7;
  char text[NUM_TEXT_MAX];
  JsonObject::iterator it = v.begin();
  size_t n = it != v.end() ? value_prepare(it->value(), text) : 0;
  do {
    tx.print(F("{\"t\":\"tel\",\"ms\":"));
    tx.print(now);
    put_str(F(",\"src\":\""), m.src);
    tx.print(F(",\"v\":{"));
    size_t len = head + 2;  // + "}}"
    bool first = true;
    while (it != v.end()) {
      const char* key = it->key().c_str();
      const size_t add = (first ? 0 : 1) + strlen(key) + 3 + n;
      if (!first && len + add > COMM_TX_MAX) break;  // 다음 줄로
      if (!first) tx.print(',');
      tx.print('"');
      tx.print(key);
      tx.print(F("\":"));
      if (text[0]) tx.print(text);
      else serializeJson(it->value(), tx);
      len += add;
      first = false;
      ++it;
      if (it != v.end()) n = value_prepare(it->value(), text);
    }
    tx.print(F("}}\n"));
  } while (it != v.end());
}

static uint8_t tel_slot(const char* src, uint8_t index) {  // 메가_라즈베리파이_메시지_형식.md 2장 · 1초 안에서 나눠 보냄
  if (strcmp(src, "air") == 0) return 1;
  if (strcmp(src, "th") == 0) return 3;
  if (strcmp(src, "sh") == 0) return 5;
  return (uint8_t)(7 + index % 3);  // 그 밖의 묶음
}

void comm_send_scheduled(uint32_t now) {
  if (slot == 0) send_hb(now);
  for (uint8_t i = 0; i < fw_module_count(); i++) {
    const Module& m = fw_module(i);
    if (m.tel && tel_slot(m.src, i) == slot) send_tel(m, now);
  }
  slot = (uint8_t)((slot + 1) % 10);
}

void comm_loop_mark() {
  const uint32_t t = micros();
  if (lp_started) {
    const uint32_t dt = t - lp_last_us;
    lp_sum_us += dt;
    lp_count++;
    if (dt > lp_max_us) lp_max_us = dt;
  }
  lp_started = true;
  lp_last_us = t;
}

// ── 연결 ────────────────────────────────────────────────────
bool comm_link_up() { return link_up; }

static void link_seen(uint32_t now) {
  last_rx_ms = now;
  if (!link_up) {
    link_up = true;
    evt_send(SRC_COMM, "link_ok");
  }
}

void comm_link_tick(uint32_t now) {
  // last_rx_ms는 handle_line의 millis()라서 loop 맨 앞의 now보다 조금 뒤일 수 있어요 → 부호 있는 비교 (ms_passed)
  if (link_up && ms_passed(now, last_rx_ms, LINK_TIMEOUT_MS)) {
    link_up = false;
    evt_send(SRC_COMM, "link_lost");
    mode_link_lost();  // 수동이면 자동으로 (why: link)
  }
}

// ── 명령 ────────────────────────────────────────────────────
static Op parse_op(const char* s) {
  static const char* const NAMES[] = {"ping", "mode", "sp", "set", "estop", "reset", "enter", "exit", "clear", "env"};
  for (uint8_t i = 0; i < sizeof(NAMES) / sizeof(NAMES[0]); i++) {
    if (strcmp(s, NAMES[i]) == 0) return (Op)i;
  }
  return OP_UNKNOWN;
}

static void copy_text(char* dst, size_t cap, JsonVariant v) {  // 너무 길면 "" (잘라서 다른 키와 같아지지 않게)
  dst[0] = '\0';
  if (!v.is<const char*>()) return;
  const char* s = v.as<const char*>();
  const size_t n = strlen(s);
  if (n < cap) memcpy(dst, s, n + 1);
}

static Reply dispatch(const Cmd& c, uint32_t now) {
  Reply r = {true, nullptr, false};
  switch (c.op) {
    case OP_UNKNOWN:
      reply_no(r, WHY_UNKNOWN_OP);
      return r;
    case OP_ESTOP:  // 모든 모드 · 이미 비상 정지면 ok만
      safety_estop(WHY_CMD);
      return r;
    case OP_RESET:  // 비상 정지에서만
      safety_reset(r);
      return r;
    default:
      break;
  }
  const Mode m = mode_get();
  if (m == MODE_ESTOP) {  // 비상 정지 중에는 reset · estop만
    reply_no(r, WHY_ESTOP);
    return r;
  }
  switch (c.op) {
    case OP_MODE:
      mode_cmd(c, r);
      break;
    case OP_SP:  // 자동 · 수동
      if (!fw_apply(c, r)) reply_no(r, WHY_UNKNOWN_K);
      break;
    case OP_SET:  // 수동만
      if (m != MODE_MANUAL) reply_no(r, WHY_BAD_MODE);
      else if (!fw_apply(c, r)) reply_no(r, WHY_UNKNOWN_K);
      break;
    case OP_ENTER:  // 자동만 (준비 중이면 sh가 enter만 not_ready로 거절 · 나가기는 됨)
    case OP_EXIT:
    case OP_CLEAR:
      if (m != MODE_AUTO) reply_no(r, WHY_BAD_MODE);
      else if (!fw_apply(c, r)) reply_no(r, WHY_UNKNOWN_OP);
      break;
    default:
      reply_no(r, WHY_UNKNOWN_OP);
      break;
  }
  if (r.ok && mode_get() == MODE_MANUAL && (c.op == OP_MODE || c.op == OP_SP || c.op == OP_SET)) {
    mode_touch(now);  // 수동 10분 시간 제한을 다시 시작
  }
  return r;
}

static void handle_line() {
  const uint32_t now = millis();
  if (rx_over) {
    evt_send(SRC_COMM, "bad_line", "too_long");
    return;
  }
  if (rx_len == 0) return;  // 빈 줄은 무시
  if (rx_bad) {
    evt_send(SRC_COMM, "bad_line", "parse");
    return;
  }
  rx_buf[rx_len] = '\0';
  const DeserializationError err = deserializeJson(in_doc, rx_buf, rx_len);  // char* → 버퍼 안에서 해석 (복사 없음)
  if (err || !in_doc.is<JsonObject>()) {
    evt_send(SRC_COMM, "bad_line", "parse");
    return;
  }
  JsonObject o = in_doc.as<JsonObject>();
  link_seen(now);  // 읽을 수 있는 줄 = 파이가 살아 있음

  JsonVariant opv = o["op"];
  if (!opv.is<const char*>()) {
    evt_send(SRC_COMM, "bad_line", "missing");
    return;
  }
  const Op op = parse_op(opv.as<const char*>());
  if (op == OP_PING) return;  // id가 있어도 ack 없음
  if (op == OP_ENV) {         // 파이의 AHT20 값 (2초마다) · id · ack 없음 · 같은 줄이 또 와도 괜찮아요
    JsonVariant tv = o["t"];
    JsonVariant hv = o["h"];
    if (!tv.is<float>() || !hv.is<float>() || !env_from_pi(now, tv.as<float>(), hv.as<float>())) {
      evt_send(SRC_COMM, "bad_line", "missing");
    }
    return;
  }

  JsonVariant idv = o["id"];
  const long id = idv.is<long>() ? idv.as<long>() : 0;
  if (id < 1 || id > 9999) {
    evt_send(SRC_COMM, "bad_line", "missing");
    return;
  }

  for (uint8_t i = 0; i < DEDUPE_SIZE; i++) {  // 같은 id → 실행하지 않고 같은 ack + dup
    if (seen[i].id == (uint16_t)id) {
      if (op == OP_ESTOP) {  // 비상 정지는 같은 id여도 실행 (여러 번 해도 결과가 같음 · id가 겹쳐 묻히지 않게)
        safety_estop(WHY_CMD);
        ack_send(seen[i].id, true, nullptr, false, true);
        return;
      }
      ack_send(seen[i].id, seen[i].ok, seen[i].why, seen[i].queued, true);
      return;
    }
  }

  Cmd c;
  c.id = (uint16_t)id;
  c.op = op;
  copy_text(c.k, sizeof(c.k), o["k"]);
  copy_text(c.vs, sizeof(c.vs), o["v"]);
  JsonVariant vv = o["v"];
  c.v = vv.is<float>() ? vv.as<float>() : NAN;

  const Reply r = dispatch(c, now);
  ack_send(c.id, r.ok, r.why, r.queued, false);
  seen[seen_next].id = c.id;
  seen[seen_next].ok = r.ok;
  seen[seen_next].why = r.ok ? nullptr : r.why;
  seen[seen_next].queued = r.queued;
  seen_next = (uint8_t)((seen_next + 1) % DEDUPE_SIZE);
}

void comm_begin() {
  Serial.begin(COMM_BAUD);
  last_rx_ms = millis();
}

void comm_poll() {
  tx.drain();
  int n = Serial.available();  // 지금 와 있는 만큼만 (loop를 오래 붙잡지 않게)
  while (n-- > 0) {
    const int ch = Serial.read();
    if (ch < 0) break;
    if (ch == '\r') continue;  // \r은 무시 (\r\n 허용)
    if (ch == '\n') {
      handle_line();
      rx_len = 0;
      rx_over = false;
      rx_bad = false;
      continue;
    }
    if (rx_over) continue;
    if (rx_len >= COMM_RX_MAX) {
      rx_over = true;
      continue;
    }
    if ((ch < 0x20 && ch != '\t') || ch > 0x7E) rx_bad = true;
    rx_buf[rx_len++] = (char)ch;
  }
}
