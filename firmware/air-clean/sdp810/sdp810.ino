// 목적: SDP810-125Pa (S9 차압-청정↔외기) 차압·온도 단독 읽기 시험
// 핀: D20 SDA, D21 SCL (전기/전체_핀맵.md) · 전원은 5V 2A 센서 레일, GND 공통
// 담당: air-clean 임건우
// 날짜: 2026-12-31
//
// 보드: Arduino Mega 2560 + Mega Sensor Shield V2.0
// 주의: 외부 라이브러리 없이 <Wire.h>만 사용 (주소 0x25, CRC-8 0x31).
//       초기화·재연결 전 SDA/SCL LOW 고정(쇼트·역연결·접촉 불량)을 감지하고 주소 스캔을 출력합니다.
// 시리얼 모니터: 115200 · 줄 끝 "Newline"
//   z   영점 맞춤 (양쪽 호스 개방 상태에서 실행)
//   r   영점 초기화 (0.00 Pa)
//   p   멈춤 · 계속
//   ?   도움말
//
// 출력: CSV (# 줄은 설명 · serial_log.py와 호환)
//   time_ms,dp_pa,dp_raw_pa,temp_c,zero_offset_pa,scale_factor,ok
// 기록 예: python -m tools.serial_log --port COM5 --part sdp810 --cond open-zero --out ../data/air-clean

#include <Wire.h>

static const uint8_t PIN_SDP_SDA = 20;  // I2C SDA (D20)
static const uint8_t PIN_SDP_SCL = 21;  // I2C SCL (D21)

static const uint8_t SDP810_ADDR         = 0x25;
static const uint8_t CMD_STOP_MSB        = 0x3F;
static const uint8_t CMD_STOP_LSB        = 0xF9;
static const uint8_t CMD_CONT_DP_AVG_MSB = 0x36;
static const uint8_t CMD_CONT_DP_AVG_LSB = 0x15;

static const unsigned long READ_INTERVAL_MS  = 500UL;
static const unsigned long RETRY_INTERVAL_MS = 2000UL;
static const float DEFAULT_DP_SCALE = 240.0f;  // SDP810-125Pa 기본 스케일 팩터
static const float TEMP_SCALE       = 200.0f;  // 온도 스케일 팩터 (°C)

static bool wire_active = false;
static bool sensor_ready = false;
static bool has_valid_sample = false;
static bool paused = false;

static float zero_offset_pa = 0.0f;
static float last_raw_pa = 0.0f;
static float dp_scale = DEFAULT_DP_SCALE;

static unsigned long ok_count = 0;
static unsigned long err_count = 0;
static unsigned long last_read_ms = 0;
static unsigned long last_retry_ms = 0;

static uint8_t calc_crc8(uint8_t b0, uint8_t b1) {
  uint8_t crc = 0xFF;
  const uint8_t data[2] = { b0, b1 };
  for (uint8_t i = 0; i < 2; i++) {
    crc ^= data[i];
    for (uint8_t bit = 0; bit < 8; bit++) {
      if (crc & 0x80) crc = (uint8_t)((crc << 1) ^ 0x31);
      else crc <<= 1;
    }
  }
  return crc;
}

static void print_hex_addr(uint8_t addr) {
  Serial.print(F("0x"));
  if (addr < 0x10) Serial.print('0');
  Serial.print(addr, HEX);
}

static bool check_i2c_idle(uint8_t &sda_state, uint8_t &scl_state) {
  if (wire_active) {
    Wire.end();
    wire_active = false;
  }
  pinMode(PIN_SDP_SDA, INPUT_PULLUP);
  pinMode(PIN_SDP_SCL, INPUT_PULLUP);
  delay(2);
  sda_state = (uint8_t)digitalRead(PIN_SDP_SDA);
  scl_state = (uint8_t)digitalRead(PIN_SDP_SCL);
  return (sda_state == HIGH && scl_state == HIGH);
}

static void begin_wire_safe() {
  Wire.begin();
  Wire.setClock(100000UL);
#if defined(WIRE_HAS_TIMEOUT)
  Wire.setWireTimeout(25000, true);
#endif
  wire_active = true;
}

static void print_i2c_scan() {
  bool found = false;
  for (uint8_t addr = 0x08; addr <= 0x77; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      if (found) Serial.print(',');
      print_hex_addr(addr);
      found = true;
    }
  }
  if (!found) Serial.print(F("none"));
}

static bool try_init_sdp810(bool is_recover) {
  uint8_t sda_state = HIGH;
  uint8_t scl_state = HIGH;
  if (!check_i2c_idle(sda_state, scl_state)) {
    sensor_ready = false;
    err_count++;
    Serial.print(F("# [ERR] code=BUS_LOW sda="));
    Serial.print(sda_state);
    Serial.print(F(" scl="));
    Serial.print(scl_state);
    Serial.println(F(" (SDA/SCL LOW: 쇼트·역연결·접촉 불량 확인)"));
    return false;
  }

  begin_wire_safe();

  // 이전 연속 측정 중지 시도 (실패 무시)
  Wire.beginTransmission(SDP810_ADDR);
  Wire.write(CMD_STOP_MSB);
  Wire.write(CMD_STOP_LSB);
  Wire.endTransmission();
  delay(10);

  // 연속 차압 측정 시작 (Average till read, 온도 보정)
  Wire.beginTransmission(SDP810_ADDR);
  Wire.write(CMD_CONT_DP_AVG_MSB);
  Wire.write(CMD_CONT_DP_AVG_LSB);
  const uint8_t err = Wire.endTransmission();
  if (err != 0) {
    sensor_ready = false;
    err_count++;
    Serial.print(F("# [ERR] code=NO_SENSOR addr=0x25 err="));
    Serial.print(err);
    Serial.print(F(" sda=1 scl=1 scan="));
    print_i2c_scan();
    Serial.println();
    return false;
  }

  delay(25);
  sensor_ready = true;
  Serial.println(is_recover ? F("# [ACK] reconnected addr=0x25") : F("# [ACK] started addr=0x25"));
  return true;
}

static void help() {
  Serial.println(F("# sdp810 시험 · z 영점 맞춤 · r 영점 초기화 · p 멈춤/계속 · ? 도움말"));
  Serial.println(F("# I2C: D20 SDA, D21 SCL (5V 2A 센서 레일, GND 공통, 0x25)"));
}

static void handle_cmd(char ch) {
  switch (ch) {
    case 'z':
    case 'Z':
      if (!has_valid_sample) {
        Serial.println(F("# [ERR] code=NO_DATA (유효 측정값 수신 후 영점 가능)"));
      } else {
        zero_offset_pa = last_raw_pa;
        Serial.print(F("# [ACK] zero_offset_pa="));
        Serial.println(zero_offset_pa, 2);
      }
      break;
    case 'r':
    case 'R':
      zero_offset_pa = 0.0f;
      Serial.println(F("# [ACK] zero_offset_pa=0.00"));
      break;
    case 'p':
    case 'P':
      paused = !paused;
      Serial.println(paused ? F("# 멈춤") : F("# 계속"));
      break;
    case '?':
      help();
      break;
    default:
      Serial.println(F("# 모르는 명령 · ?"));
      break;
  }
}

static void read_sdp810() {
  const uint8_t received = Wire.requestFrom((uint8_t)SDP810_ADDR, (uint8_t)9);
  if (received != 9) {
    while (Wire.available() > 0) (void)Wire.read();
    err_count++;
    sensor_ready = false;
    uint8_t sda_state = HIGH;
    uint8_t scl_state = HIGH;
    if (!check_i2c_idle(sda_state, scl_state)) {
      Serial.print(F("# [ERR] code=BUS_LOW sda="));
      Serial.print(sda_state);
      Serial.print(F(" scl="));
      Serial.println(scl_state);
    } else {
      Serial.println(F("# [ERR] code=NO_SENSOR addr=0x25"));
    }
    return;
  }

  uint8_t buf[9];
  for (uint8_t i = 0; i < 9; i++) {
    buf[i] = Wire.read();
  }

  if (calc_crc8(buf[0], buf[1]) != buf[2] ||
      calc_crc8(buf[3], buf[4]) != buf[5] ||
      calc_crc8(buf[6], buf[7]) != buf[8]) {
    err_count++;
    Serial.println(F("# [ERR] code=CRC_FAIL addr=0x25"));
    return;
  }

  const int16_t dp_raw    = (int16_t)(((uint16_t)buf[0] << 8) | buf[1]);
  const int16_t temp_raw  = (int16_t)(((uint16_t)buf[3] << 8) | buf[4]);
  const int16_t scale_raw = (int16_t)(((uint16_t)buf[6] << 8) | buf[7]);

  dp_scale = (scale_raw > 0) ? (float)scale_raw : DEFAULT_DP_SCALE;

  const float raw_pa = (float)dp_raw / dp_scale;
  const float dp_pa  = raw_pa - zero_offset_pa;
  const float temp_c = (float)temp_raw / TEMP_SCALE;

  last_raw_pa = raw_pa;
  has_valid_sample = true;
  ok_count++;

  if (paused) return;

  Serial.print(millis());
  Serial.print(',');
  Serial.print(dp_pa, 2);
  Serial.print(',');
  Serial.print(raw_pa, 2);
  Serial.print(',');
  Serial.print(temp_c, 1);
  Serial.print(',');
  Serial.print(zero_offset_pa, 2);
  Serial.print(',');
  Serial.print((int)(dp_scale + 0.5f));
  Serial.println(F(",1"));
}

void setup() {
  Serial.begin(115200);
  help();
  try_init_sdp810(false);
  Serial.println(F("time_ms,dp_pa,dp_raw_pa,temp_c,zero_offset_pa,scale_factor,ok"));

  const unsigned long now = millis();
  last_read_ms = now;
  last_retry_ms = now;
}

void loop() {
  while (Serial.available() > 0) {
    const char ch = (char)Serial.read();
    if (ch == '\r' || ch == '\n' || ch == ' ') continue;
    handle_cmd(ch);
  }

  const unsigned long now = millis();
  if (!sensor_ready) {
    if (now - last_retry_ms >= RETRY_INTERVAL_MS) {
      last_retry_ms = now;
      if (try_init_sdp810(true)) {
        last_read_ms = now;
      }
    }
    return;
  }

  if (now - last_read_ms >= READ_INTERVAL_MS) {
    last_read_ms = now;
    read_sdp810();
  }
}
