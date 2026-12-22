# 🎛 메가 본 코드 틀 설계

> 🎯 메가 한 대에 세 파트 모듈을 함께 올리는 틀 · 👤 박지원 (모듈은 각 파트) · 🌿 `part/integration` · 상태 💡 **초안 (2026-12-16) — 모듈 모양은 1차 측정 뒤 팀이 정함**

> 지금은 integration 모듈(에어샤워 · 상태 LED · 통신 · 안전 감시 · 서보 줄)과 **가짜 모듈**(`air` · `th` 자리)로만 틀을 검증해요. 다른 파트 폴더(`firmware/main/src/air-clean/` · `temp-humid/`)는 건드리지 않아요.

## 1. 원칙

| 원칙 | 뜻 |
|---|---|
| 메가 = PLC | 측정 · 자동 제어 · 안전 규칙의 최종 판단은 메가 ([`control-system.md`](control-system.md) 1장) |
| 0.1초 박자 | 모듈 `update`는 0.1초마다 · 통신 받기와 서보 줄은 `loop`마다 |
| 막지 않기 | `delay` 없이, 오래 걸리는 일은 여러 박자로 나눠요 → 메시지가 깨지지 않고 안전 검사가 늦지 않음 |
| 안전 상태가 기본 | 켜질 때 · 비상 정지 · 워치독 리셋 뒤 모두 "문 닫힘 · 출력 끔"에서 시작 |

## 2. 구조

```mermaid
flowchart TB
  MAIN["main.ino<br/>모듈 표 · loop"]

  subgraph INT["🧩 src/integration · 틀"]
    COMM["comm<br/>줄 받기 · 명령 나누기 · hello · hb · tel · evt · ack"]
    MODE["mode<br/>자동 · 수동 · 비상 정지 · 시간 제한"]
    SAFE["safety<br/>안전 감시 · trip · reset"]
    SERVO["servos<br/>서보 줄 세우기 · 한 번에 1개"]
    SH["sh · 에어샤워<br/>출입 순서"]
    LED["status_led<br/>상태 색"]
    MOCK["mock_air · mock_th<br/>가짜 모듈 (임시)"]
  end

  subgraph PARTS["다른 파트 · 각자 폴더"]
    AIR["src/air-clean<br/>🌬 air 모듈"]
    TH["src/temp-humid<br/>🌡 th 모듈"]
  end

  MAIN --> COMM
  MAIN --> MODE
  MAIN --> SAFE
  MAIN --> SERVO
  MAIN --> SH
  MAIN --> LED
  MAIN -.->|"G2 전"| MOCK
  MAIN -.->|"G2 뒤"| AIR
  MAIN -.->|"G2 뒤"| TH
```

## 3. 한 박자 (0.1초) 순서

| 순서 | 하는 일 | 언제 |
|---|---|---|
| ① | `comm_poll()` — 받은 글자를 줄로 모아 명령 처리 | `loop`마다 (박자와 상관없이) |
| ② | 각 모듈 `update(now)` | 0.1초마다 |
| ③ | `mode` · `safety` 검사 (시간 제한 · 연결 끊김 · trip) | 0.1초마다 |
| ④ | `servo_step(now)` — 서보 줄 한 단계 | `loop`마다 |
| ⑤ | 보낼 것: `hb` +0.0초 · `air` +0.1초 · `th` +0.3초 · `sh` +0.5초 · `evt` · `ack`는 바로 | 1초 안에서 나눠서 ([`interface.md`](interface.md) 2장) |
| ⑥ | 워치독 리셋 (2초 안에 못 돌면 메가 재시작 → 안전 상태) | `loop`마다 |

## 4. 모듈 약속 💡

각 파트는 `src/<파트>/` 안에 아래 6개 함수를 만들어요. 이름 앞은 묶음 이름(`air` · `th` · `sh`)이에요.

```cpp
void air_begin();                         // 핀 설정 · 안전 상태 · 서보 등록
void air_update(uint32_t now);            // 0.1초마다 · 막지 않기 (5ms 목표 · 30ms 이하)
void air_tel(JsonObject v);               // 1초마다 · 내 묶음 값 채우기 (값 이름 · 단위는 내가 정함)
bool air_apply(const Cmd& c, Reply& r);   // 내 키(air.*)면 처리하고 true · 아니면 false
void air_safe();                          // 비상 정지 → 내 구동부 안전 상태
bool air_can_reset();                     // 위험 원인이 사라졌는지 (reset 허락)
```

틀이 주는 것:

| 함수 · 형 | 뜻 |
|---|---|
| `struct Cmd { uint16_t id; Op op; char k[13]; float v; char vs[8]; }` | 받은 명령 (`vs`는 글자 값 · `mode`에만) |
| `struct Reply { bool ok; const char* why; }` | 결과 · 거절이면 `why` (12자 이하 상수 문자열) |
| `evt_send(src, name, why)` | 이벤트 보내기 (`why`는 없어도 됨) |
| `safety_trip(why)` | 위험 → 비상 정지 요청 |
| `servo_add(pin, safe_deg, settle_ms)` → `id` | 서보 등록 (켜질 때 안전 각도로) |
| `servo_request(id, deg)` · `servo_moving(id)` | 서보 움직임 요청 · 움직이는 중인지 |
| `mode_get()` | 지금 모드 (`MODE_AUTO` · `MODE_MANUAL` · `MODE_ESTOP`) |

main.ino의 모듈 표 (예):

```cpp
const Module MODULES[] = {
  // src    begin       update       tel       apply       safe       can_reset
  { "air", air_begin, air_update, air_tel, air_apply, air_safe, air_can_reset },
  { "th",  th_begin,  th_update,  th_tel,  th_apply,  th_safe,  th_can_reset  },
  { "sh",  sh_begin,  sh_update,  sh_tel,  sh_apply,  sh_safe,  sh_can_reset  },
};
```

## 5. 모듈 규칙 — 메시지가 깨지지 않게

| 규칙 | 이유 |
|---|---|
| `delay()` 금지 (`setup` 제외) · `update` 한 번 5ms 목표 · 30ms 이하 | 메가 수신 버퍼 63바이트 · 파이는 0.1초에 한 줄 → 50ms 넘게 멈추면 넘칠 수 있음 ([`interface.md`](interface.md) 10장) |
| DHT11은 한 박자에 센서 하나 | 한 번 읽는 데 약 25ms (라이브러리 `delay` 포함 · 확인 필요) |
| `pulseIn`은 시간 제한 10ms 이하 | 기본 1초 → 센서가 빠지면 루프가 1초 멈춤 |
| `Serial` 직접 쓰지 않기 · 디버그는 `evt_send` | 파이 연결 줄에 다른 글자가 섞이면 메시지가 깨짐 |
| `String` · `new` 금지 · 고정 크기 버퍼 | SRAM 8KB · 조각나면 오래 돌다 멈춤 |
| 서보는 `servo_request`로만 · `Servo.write` 직접 금지 | 서보 전원 5V 2A는 "한 번에 1개" 기준 ([`power.md`](../../hardware/power.md) 4번) |
| Timer0 · Timer5 설정을 바꾸지 않기 · Timer3 · Timer4 주파수를 바꾸면 알리기 | `millis` · 서보 라이브러리 · 같은 타이머 핀이 함께 바뀜 (9장) |
| 위험은 `apply`에서 거절 + 진행 중 위험은 `safety_trip` | 수동 명령도 안전 규칙을 통과해야 실행 ([`control-system.md`](control-system.md) 6장) |

## 6. 모드

```mermaid
stateDiagram-v2
  state "🟢 auto" as AUTO
  state "🟠 manual" as MAN
  state "🔴 estop" as STOP

  [*] --> AUTO: 켜짐 (안전 상태에서)
  AUTO --> MAN: mode manual (출입 순서 중이면 busy)
  MAN --> AUTO: mode auto
  MAN --> AUTO: 마지막 수동 명령 뒤 10분
  MAN --> AUTO: 파이 연결 3초 끊김
  AUTO --> STOP: estop · safety_trip
  MAN --> STOP: estop · safety_trip
  STOP --> AUTO: reset (모든 모듈 can_reset일 때)
```

> "자동 + 목표 변경"([`control-system.md`](control-system.md) 5장)은 메가에서는 자동 모드 안의 `sp` 명령이에요 · 메가 모드는 3개

## 7. 안전 감시

| 규칙 | 누가 판단 | 한계값 |
|---|---|---|
| 두 문 동시 열림 금지 | `sh` 순서 + `safety`가 두 번 확인 | 🧩 integration |
| 수동 10분 → 자동 | `mode` | 🧩 integration (제안) |
| 파이 연결 3초 끊김 → 수동이면 자동 | `mode` | 🧩 integration (제안) |
| 펠티어는 키트 팬이 돌 때만 · 결빙 · 과열 차단 | `th` 모듈 → `apply` 거절 · `safety_trip` | 🌡 temp-humid |
| 워치독 2초 | 틀 | 🧩 integration |
| 비상 정지 → 모든 모듈 `safe()` · 서보 힘 풀기 | 틀 | 각 파트 (`safe` 안의 내용) |

## 8. 서보 줄 세우기

```mermaid
flowchart LR
  REQ["servo_request(id, deg)"] --> Q["줄 (8칸)<br/>같은 서보는 마지막 요청만"]
  Q --> ONE["한 번에 1개<br/>attach → 각도 → settle_ms 기다림 → detach"]
  ONE --> DONE["다음 서보"]
```

| 규칙 | 값 (제안) |
|---|---|
| 동시에 움직이는 서보 | 1개 (power.md "한 번에 1개") |
| 움직임 시간 `settle_ms` | 서보마다 · 기본 800ms (가정 · 서보 시험 D1 뒤 고침) |
| 다 움직이면 | detach (떨림 · 전류 줄이기 · DHT11이 인터럽트를 끌 때 서보가 떨릴 수 있음 (확인 필요)) |
| 켜질 때 | 등록한 서보를 하나씩 안전 각도로 · 각도를 먼저 쓰고 attach (켤 때 튀지 않게) |
| 비상 정지 | 줄 비우기 · 모두 detach (문을 손으로 움직일 수 있게) · `reset` 뒤 하나씩 안전 각도로 |
| 줄이 넘침 | `evt` `servo` `queue_full` |

## 9. 메가 자원표

| 자원 | 쓰는 곳 | 주의 |
|---|---|---|
| Timer0 | `millis` · `delay` · D4 · D13 PWM | 설정 바꾸지 않기 |
| Timer1 | D11 · D12 팬 PWM 25kHz (🌬) | 서보가 13개를 넘으면 서보 라이브러리도 Timer1을 씀 → 지금 7개라 괜찮음 |
| Timer2 | D9 · D10 PWM · `tone()` | 비어 있음 |
| Timer3 | D3 · D5 펠티어 PWM (🌡) · D2 | D2는 회전수 입력 · 주파수를 바꾸면 D2 · D3 · D5가 함께 |
| Timer4 | D6 가습실 팬 (🌡) · D7 · D8 | 주파수를 바꾸면 D6 · D7 · D8이 함께 |
| Timer5 | 서보 라이브러리 (12개까지) | D44 · D45 · D46은 `analogWrite` 못 씀 |
| 외부 인터럽트 | INT0 · INT1 = D21 · D20 I2C · INT2 · INT3 · INT4 = D19 · D18 · D2 팬 회전수 · INT5 = D3 (펠티어 출력) | 남는 외부 인터럽트 없음 |
| Serial | USB = 파이 연결 | 다른 용도 금지 |
| Serial1 | D18 · D19 | ⛔ 못 씀 (팬 회전수 핀) |
| Serial2 | D17 RX2 = PM-G7 · D16 TX2 | D16은 PM-G7 명령용으로 남겨 둠 (확인 필요) |
| Serial3 · SPI | D14 · D15 · D50~D53 | 비어 있음 (RFID는 파이) |
| 남는 핀 | PWM: D4 · D7 · D8 · D9 · D10 · D13(보드 LED) · 디지털: D44~D46 · D50~D53 · 아날로그: A5~A15 | D31~D33 · D41~D43 · D47~D49는 RGB LED (10장) |

## 10. RGB LED 핀 · 색 💡

| 모듈 | 용도 | 핀 (제안) | 방식 |
|---|---|---|---|
| #1 | 상태 표시 | D41 R · D42 G · D43 B | 디지털 7색 |
| #2 | **안쪽 문 위 안내** (B 쪽을 봄 · v4) | D47 R · D48 G · D49 B | 디지털 |
| #3 | **바깥문 위 안내** (바깥을 봄 · v4) | D31 R · D32 G · D33 B | 디지털 |

> v4 (12/22 · 결정 46): #2 · #3은 미니어처 조명 대신 문 안내로 써요. 장식은 모두 뺐어요 (결정 47).

**#1 상태 표시**

| 상태 | 색 | 깜빡임 |
|---|---|---|
| 켜지는 중 (`hello` 전) | 보라 (R+B) | 켜짐 |
| 자동 · 대기 | 초록 | 켜짐 |
| 출입 순서 중 | 파랑 | 켜짐 |
| 수동 | 노랑 (R+G) | 켜짐 |
| 비상 정지 | 빨강 | 1초에 2번 |
| 파이 연결 끊김 | 지금 색 ↔ 흰색 | 1초에 1번 |

**#2 · #3 문 안내** (단계별 표 → [`air-shower.md`](air-shower.md) 3-5)

| 뜻 | 색 | 깜빡임 |
|---|---|---|
| 카드를 대세요 (대기 · 빈 방) | 흰색 (R+G+B) | 켜짐 |
| 들어가세요 (그 문으로 에어샤워실에 들어가는 사람) | 초록 | 켜짐 |
| 기다리세요 | 빨강 | 켜짐 |
| 사람이 확인해야 함 (시간 초과 · 초음파 고장 · 비상 정지) | 빨강 | 1초에 2번 |

> 모듈이 공통 음극(HIGH = 켜짐)인지 공통 양극인지, 저항이 붙어 있는지는 시험 스케치에서 확인 (확인 필요) · 핀 하나 20mA 이하

## 11. 가짜 모듈 — G2 전까지

| 파일 | 뜻 |
|---|---|
| `src/integration/mock_air.*` · `mock_th.*` | `air` · `th` 묶음 자리를 가짜 값으로 채움 · 값 이름은 [`pi/common/channels_placeholder.json`](../../pi/common/channels_placeholder.json)과 같음 (가정) |
| `config.h`의 `USE_MOCK_AIR` · `USE_MOCK_TH` | 1이면 가짜 · 진짜 모듈이 오면 0으로 바꾸고 모듈 표만 바꿈 |

## 12. 메모리 · 컴파일

> 조건: 2026-12-18 · arduino-cli 1.6.0 · `arduino:avr` 코어 1.8.8 · FQBN `arduino:avr:mega` · ArduinoJson 6.21.6 · Servo 1.3.0 · `USE_MOCK_AIR=1` · `USE_MOCK_TH=1` (기본값) · 노트북에서 컴파일만 (메가에 올리지 않음)

| 항목 | 값 |
|---|---|
| 보드 | Arduino Mega 2560 · SRAM 8KB(8192바이트) · 플래시 256KB(253,952바이트 사용 가능) |
| 라이브러리 | ArduinoJson 6.21.6 · Servo 1.3.0 (`framework.h`가 6.21.x만 받음) |

| 대상 | 플래시 | 전역 변수(SRAM) | 전역 뒤 남은 SRAM |
|---|---|---|---|
| `firmware/main` | 25,364바이트 (9%) | 2,002바이트 (24%) | 6,190바이트 |
| `integration/servo` | 6,990바이트 (2%) | 489바이트 (5%) | 7,703바이트 |
| `integration/hc-sr04` | 6,808바이트 (2%) | 248바이트 (3%) | 7,944바이트 |
| `integration/rgb-led` | 5,452바이트 (2%) | 296바이트 (3%) | 7,896바이트 |

- 남은 SRAM = 8192 − 전역 변수. `firmware/main`은 6,190바이트로 [`test-plan.md`](test-plan.md)의 기준(남은 SRAM 1,500바이트 이상, 가정)을 넘어요. 다만 스택 · 힙 사용분은 빠지지 않은 값이라 실제 `hb`의 `ram`은 이보다 작아요.
- 호스트 시험 벡터: 통과 50 · 실패 0 · 건너뜀 1(`manual_timeout`, `--slow` 전용) · 39.0초 (host-sim, `socket://127.0.0.1:7001`, 같은 조건).
- 최대 루프 시간(`lmax`)과 실행 중 남은 SRAM(`hb`의 `ram`)은 메가 실물에서만 알 수 있어요 (확인 필요) → 관제 화면 시스템 탭.

## 13. 시험 순서 (토요일 이후 · 메가 필요)

| 순서 | 시험 | 확인할 숫자 |
|---|---|---|
| 1 | 컴파일 · 업로드 · `hello` 받기 | 업로드 성공 · `proto: 2` |
| 2 | 시험 벡터 ([`pi/tools/proto_check.py`](../../pi/tools)) | 전부 통과 |
| 3 | 1시간 연속 · `hb`의 `loop` · `lmax` · `ram` | 최대 루프 시간(ms) · 남은 SRAM(바이트) |
| 4 | 명령 100번 · 재전송 · 중복 | 실패 0 · 응답 시간(ms) |
| 5 | 서보 7개 동시 요청 → 하나씩 | 순서 · 시간 |
| 6 | 파이 연결 끊기 · 비상 정지 · reset | 자동 복귀 · 안전 상태 |

## 🔗 관련

- 메시지 형식 → [`interface.md`](interface.md) · 관제 설계 → [`control-system.md`](control-system.md) · 에어샤워 → [`air-shower.md`](air-shower.md)
- 코드 → [`firmware/main/`](../../firmware/main) · 핀 → [`hardware/pinmap.md`](../../hardware/pinmap.md) · 전원 → [`hardware/power.md`](../../hardware/power.md)
