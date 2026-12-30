// 목적: PM-G7 (S7 먼지-청정) 미세먼지 센서 단독 읽기 시험
// 핀: D17 RX2 (전기/전체_핀맵.md) · PM-G7 TX → D17 S · PM-G7 RX 연결 안 함 (5V 금지)
// 담당: air-clean 임건우
// 날짜: 2026-12-29
//
// 보드: Arduino Mega 2560 + Mega Sensor Shield V2.0 (VCC → D17 V, GND → D17 G. 5V 2A 센서 레일에는 꽂지 않음)
// 시리얼 모니터: 115200 · 줄 끝 "Newline"
//   p   멈춤 · 계속
//   ?   도움말
//
// 출력: CSV (# 줄은 설명 · serial_log.py와 호환)
//   time_ms,pm1_atm_ugm3,pm25_atm_ugm3,pm10_atm_ugm3,pm1_cf1_ugm3,pm25_cf1_ugm3,pm10_cf1_ugm3,cnt03_per_01l,cnt05_per_01l,cnt10_per_01l,cnt25_per_01l,cnt50_per_01l,cnt100_per_01l,ok
// 기록 예: python -m tools.serial_log --port COM5 --part pm-g7 --cond room --out ../data/air-clean

static const uint8_t PIN_PM_RX = 17;  // Serial2 RX2 (D17)

static uint8_t frame[32];
static uint8_t idx = 0;
static bool paused = false;

static unsigned long total_bytes = 0;
static unsigned long bad_hdr_bytes = 0;
static unsigned long bad_len_frames = 0;
static unsigned long bad_chk_frames = 0;
static unsigned long ok_frames = 0;
static unsigned long last_status_ms = 0;
static unsigned long last_ok_ms = 0;

static uint8_t raw_sample[24];
static uint8_t raw_sample_len = 0;

static uint16_t read_u16(const uint8_t *buf, uint8_t pos) {
  return ((uint16_t)buf[pos] << 8) | buf[pos + 1];
}

static void print_hex_byte(uint8_t b) {
  if (b < 0x10) Serial.print('0');
  Serial.print(b, HEX);
}

static void help() {
  Serial.println(F("# pm-g7 시험 · p 멈춤/계속 · ? 도움말 · RX=D17 (Serial2 9600bps)"));
  Serial.println(F("# PM-G7 RX 핀에는 5V를 연결하지 않아요 (TX2 드라이버 비활성화)"));
}

static void print_frame_csv(const uint8_t *buf) {
  const uint16_t pm1_cf1  = read_u16(buf, 4);
  const uint16_t pm25_cf1 = read_u16(buf, 6);
  const uint16_t pm10_cf1 = read_u16(buf, 8);

  const uint16_t pm1_atm  = read_u16(buf, 10);
  const uint16_t pm25_atm = read_u16(buf, 12);
  const uint16_t pm10_atm = read_u16(buf, 14);

  const uint16_t cnt03  = read_u16(buf, 16);
  const uint16_t cnt05  = read_u16(buf, 18);
  const uint16_t cnt10  = read_u16(buf, 20);
  const uint16_t cnt25  = read_u16(buf, 22);
  const uint16_t cnt50  = read_u16(buf, 24);
  const uint16_t cnt100 = read_u16(buf, 26);

  Serial.print(millis());
  Serial.print(',');
  Serial.print(pm1_atm);
  Serial.print(',');
  Serial.print(pm25_atm);
  Serial.print(',');
  Serial.print(pm10_atm);
  Serial.print(',');
  Serial.print(pm1_cf1);
  Serial.print(',');
  Serial.print(pm25_cf1);
  Serial.print(',');
  Serial.print(pm10_cf1);
  Serial.print(',');
  Serial.print(cnt03);
  Serial.print(',');
  Serial.print(cnt05);
  Serial.print(',');
  Serial.print(cnt10);
  Serial.print(',');
  Serial.print(cnt25);
  Serial.print(',');
  Serial.print(cnt50);
  Serial.print(',');
  Serial.print(cnt100);
  Serial.println(F(",1"));
}

static void handle_cmd(char ch) {
  switch (ch) {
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

void setup() {
  Serial.begin(115200);
  Serial2.begin(9600);

  // TX2는 쓰지 않으므로 송신부를 꺼서 5V 출력 위험을 없앰
  UCSR2B &= ~_BV(TXEN2);
  pinMode(PIN_PM_RX, INPUT);

  help();
  Serial.print(F("# 시작 D17 레벨="));
  Serial.println(digitalRead(PIN_PM_RX));
  Serial.println(F("time_ms,pm1_atm_ugm3,pm25_atm_ugm3,pm10_atm_ugm3,pm1_cf1_ugm3,pm25_cf1_ugm3,pm10_cf1_ugm3,cnt03_per_01l,cnt05_per_01l,cnt10_per_01l,cnt25_per_01l,cnt50_per_01l,cnt100_per_01l,ok"));

  last_status_ms = millis();
  last_ok_ms = last_status_ms;
}

void loop() {
  while (Serial.available() > 0) {
    const char ch = (char)Serial.read();
    if (ch == '\r' || ch == '\n' || ch == ' ') continue;
    handle_cmd(ch);
  }

  while (Serial2.available() > 0) {
    const uint8_t b = (uint8_t)Serial2.read();
    total_bytes++;
    if (raw_sample_len < sizeof(raw_sample)) {
      raw_sample[raw_sample_len++] = b;
    }

    if (idx == 0) {
      if (b == 0x42) {
        frame[idx++] = b;
      } else {
        bad_hdr_bytes++;
      }
    } else if (idx == 1) {
      if (b == 0x4D) {
        frame[idx++] = b;
      } else if (b == 0x42) {
        bad_hdr_bytes++;
        idx = 1;
        frame[0] = 0x42;
      } else {
        bad_hdr_bytes += 2;
        idx = 0;
      }
    } else {
      frame[idx++] = b;
      if (idx == 4) {
        const uint16_t len = read_u16(frame, 2);
        if (len != 28) {
          bad_len_frames++;
          idx = 0;
        }
      } else if (idx == 32) {
        uint16_t sum = 0;
        for (uint8_t i = 0; i < 30; i++) {
          sum += frame[i];
        }
        const uint16_t expected = read_u16(frame, 30);
        if (sum == expected) {
          ok_frames++;
          last_ok_ms = millis();
          if (!paused) {
            print_frame_csv(frame);
          }
        } else {
          bad_chk_frames++;
        }
        idx = 0;
      }
    }
  }

  const unsigned long now = millis();
  if (!paused && now - last_status_ms >= 2000UL && now - last_ok_ms >= 2000UL) {
    last_status_ms = now;
    Serial.print(F("# [WAIT] bytes="));
    Serial.print(total_bytes);
    Serial.print(F(" ok="));
    Serial.print(ok_frames);
    Serial.print(F(" bad_hdr="));
    Serial.print(bad_hdr_bytes);
    Serial.print(F(" bad_len="));
    Serial.print(bad_len_frames);
    Serial.print(F(" bad_chk="));
    Serial.print(bad_chk_frames);
    Serial.print(F(" D17="));
    Serial.print(digitalRead(PIN_PM_RX));
    if (raw_sample_len > 0) {
      Serial.print(F(" raw="));
      for (uint8_t i = 0; i < raw_sample_len; i++) {
        print_hex_byte(raw_sample[i]);
        if (i + 1 < raw_sample_len) Serial.print(' ');
      }
      raw_sample_len = 0;
    }
    Serial.println();
  }
}
