// 🎯 목적: RGB LED #1 (상태 표시) 시험 — 공통 음극/양극 확인 · 7색 · 핀 확인
// 📍 핀 (제안 · firmware/main/README.md 10장): D41 R · D42 G · D43 B
// 👤 담당: integration · 박지원
// 📅 2026-12-24
//
// 시리얼 모니터 115200 · 줄 끝 "Newline"
//   t        ① 극성 시험 — R 핀만 HIGH · G · B는 LOW
//              빨강만 켜짐 → 공통 음극 (HIGH = 켜짐) → k
//              초록 + 파랑(청록)이 켜지고 빨강은 꺼짐 → 공통 양극 (LOW = 켜짐) → a
//              아무것도 안 켜짐 → 공통 핀(음극은 GND · 양극은 5V) · 배선 확인
//   k · a    ② 극성 정하기: k 공통 음극 · a 공통 양극 → 결과를 config.h RGB_COMMON_ANODE에 (0 · 1)
//   c red    색: off · red · green · blue · yellow · cyan · purple · white
//   s        자동 색 바꾸기 시작 · 멈춤 (1초마다)
//   ?        도움말
// 출력: CSV time_ms,color,polarity,r_level,g_level,b_level (# 줄은 설명)
// ⚠️ 핀 하나 20mA 이하 · LED 기판에 저항이 없으면 색마다 220~330Ω (확인 필요) · 처음엔 핀을 입력(꺼짐)으로 둬요
// 밝기가 필요하면 PWM 핀: D7 · D8 · D9 (firmware/main/README.md 10장)

static const uint8_t PINS[3] = {41, 42, 43};

struct Color {
  const char* name;
  uint8_t rgb;  // bit0 R · bit1 G · bit2 B
};
static const Color COLORS[] = {
  {"off", 0}, {"red", 1}, {"green", 2}, {"blue", 4}, {"yellow", 3}, {"cyan", 6}, {"purple", 5}, {"white", 7},
};
static const uint8_t N_COLORS = sizeof(COLORS) / sizeof(COLORS[0]);

static bool anode = false;      // false 공통 음극 (가정) · true 공통 양극
static bool cycling = false;
static uint8_t cycle_i = 0;
static uint32_t cycle_ms = 0;

static char line[16];
static uint8_t line_len = 0;

static void help() {
  Serial.println(F("# rgb-led 시험 · t 극성 시험 → k(공통 음극) 또는 a(공통 양극) · c <색> · s 자동 · ?"));
  Serial.println(F("# 색: off red green blue yellow cyan purple white · D41/42/43"));
}

static void print_state(const char* color, uint8_t r, uint8_t g, uint8_t b) {
  Serial.print(millis());
  Serial.print(',');
  Serial.print(color);
  Serial.print(',');
  Serial.print(anode ? F("anode") : F("cathode"));
  Serial.print(',');
  Serial.print(r ? F("HIGH") : F("LOW"));
  Serial.print(',');
  Serial.print(g ? F("HIGH") : F("LOW"));
  Serial.print(',');
  Serial.println(b ? F("HIGH") : F("LOW"));
}

static void drive(uint8_t r, uint8_t g, uint8_t b, const char* label) {  // 핀 레벨 그대로
  pinMode(PINS[0], OUTPUT);
  pinMode(PINS[1], OUTPUT);
  pinMode(PINS[2], OUTPUT);
  digitalWrite(PINS[0], r);
  digitalWrite(PINS[1], g);
  digitalWrite(PINS[2], b);
  print_state(label, r, g, b);
}

static void set_color(const Color& c) {
  const uint8_t on = anode ? LOW : HIGH;
  const uint8_t off = anode ? HIGH : LOW;
  drive((c.rgb & 1) ? on : off, (c.rgb & 2) ? on : off, (c.rgb & 4) ? on : off, c.name);
}

static void polarity_test() {
  Serial.println(F("# 극성 시험: R=HIGH · G=LOW · B=LOW"));
  Serial.println(F("#  빨강만 → 공통 음극 → k  ·  초록+파랑(청록) → 공통 양극 → a  ·  안 켜짐 → 공통 핀 · 배선 확인"));
  drive(HIGH, LOW, LOW, "test");
}

static void run(char* s) {
  char* arg = s + 1;
  while (*arg == ' ') arg++;
  switch (s[0]) {
    case 't': cycling = false; polarity_test(); break;
    case 'k': anode = false; Serial.println(F("# 공통 음극 (HIGH = 켜짐) → config.h RGB_COMMON_ANODE 0")); set_color(COLORS[0]); break;
    case 'a': anode = true; Serial.println(F("# 공통 양극 (LOW = 켜짐) → config.h RGB_COMMON_ANODE 1")); set_color(COLORS[0]); break;
    case 'c':
      cycling = false;
      for (uint8_t i = 0; i < N_COLORS; i++) {
        if (strcmp(arg, COLORS[i].name) == 0) {
          set_color(COLORS[i]);
          return;
        }
      }
      Serial.println(F("# 색: off red green blue yellow cyan purple white"));
      break;
    case 's':
      cycling = !cycling;
      cycle_ms = millis() - 1000;
      Serial.println(cycling ? F("# 자동 시작") : F("# 자동 멈춤"));
      break;
    case '?': help(); break;
    default: Serial.println(F("# 모르는 명령 · ?")); break;
  }
}

void setup() {
  Serial.begin(115200);
  for (uint8_t i = 0; i < 3; i++) pinMode(PINS[i], INPUT);  // 처음엔 입력 = 두 극성 모두 꺼짐
  help();
  Serial.println(F("# 먼저 t (극성 시험)"));
  Serial.println(F("time_ms,color,polarity,r_level,g_level,b_level"));
}

void loop() {
  while (Serial.available() > 0) {
    const char ch = (char)Serial.read();
    if (ch == '\r') continue;
    if (ch == '\n') {
      line[line_len] = '\0';
      if (line_len > 0) run(line);
      line_len = 0;
    } else if (line_len < sizeof(line) - 1) {
      line[line_len++] = ch;
    }
  }
  if (cycling && millis() - cycle_ms >= 1000) {
    cycle_ms = millis();
    cycle_i = (uint8_t)((cycle_i + 1) % N_COLORS);
    set_color(COLORS[cycle_i]);
  }
}
