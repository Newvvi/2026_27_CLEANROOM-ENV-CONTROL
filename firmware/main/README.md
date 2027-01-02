# 메가 본 코드

[첫 화면](../../README.md) › [아두이노 코드](../README.md)

Arduino Mega 2560 한 대에 세 파트의 코드를 함께 올리는 틀이에요. 내 파트 코드를 여기에 넣는 사람은 4장과 5장을, 메가에 처음 올려 보는 사람은 1장과 11장을 보면 돼요. 주고받는 줄의 모양은 [메시지 형식](../../docs/메가_라즈베리파이_메시지_형식.md), 운전 규칙은 [관제와 제어 설계](../../docs/관제와_제어_설계.md), 핀은 [핀맵](../../전기/전체_핀맵.md)이 원본이에요. 이 문서는 정한 모습을 적어요. 지금 코드가 어디까지 왔는지는 [메시지 형식](../../docs/메가_라즈베리파이_메시지_형식.md) 머리말과 [12장](../../docs/메가_라즈베리파이_메시지_형식.md#12-코드에-아직-없는-것)에 있어요.

| 위치 | 내용 | 담당 |
|---|---|---|
| [`main.ino`](main.ino) | 모듈 표와 0.1초 박자 | 박지원 |
| [`src/integration/`](src/integration) | 틀(통신, 모드, 안전 감시, 서보 줄), 켜는 순서와 준비됨, 온습도 기준값, TEC1-12706 보호, 누수 감지, 에어샤워, 문 안내 LCD, 상태 LED, 비상 정지 시연 버튼, 가짜 모듈 | 박지원 |
| `src/air-clean/` | 공기·청정 모듈 `air` (폴더는 넣을 때 만듦) | 임건우 |
| `src/temp-humid/` | 온습도 모듈 `th` (폴더는 넣을 때 만듦) | 허남현 |

Arduino IDE는 스케치 폴더 안의 파일만 함께 컴파일해요. 그래서 파트 모듈도 이 폴더 안 `src/<파트>/`에 둬요. 각 파트는 시험 스케치(`firmware/<파트>/`)로 부품을 확인한 뒤 그 코드를 모듈로 옮겨요.

## 1. 준비

| 항목 | 값 |
|---|---|
| 보드 | Arduino Mega 2560 (FQBN `arduino:avr:mega`), SRAM 8,192바이트, 쓸 수 있는 플래시 253,952바이트 |
| 라이브러리 | ArduinoJson **6.21.x** (7은 힙을 써서 `framework.h`가 막음), Servo 1.3.0 |
| 설정 | [`config.h`](src/integration/config.h) 한 곳 (기능 스위치, 핀, 시간, 문 각도) |
| 메가 없이 돌려 보기 | [`pc-simulator`](../integration/pc-simulator)이 이 코드를 PC용으로 빌드해요. 명령은 [시험 방법](../../docs/시험_방법.md) |

컴파일 크기는 플래시 29,754바이트(약 12%), 전역 변수 2,425바이트(약 29%)예요. 공기와 온습도는 가짜 모듈로 두고 2026-12-23에 리눅스 PC에서 avr-gcc로 컴파일만 한 값(0.3.0, LCD1602를 넣기 전)이라, arduino-cli로 하면 조금 다를 수 있어요. 실제 메가에서 남는 SRAM과 가장 긴 루프 시간은 `hb`의 `ram`, `lmax`로 확인해요 (확인 필요).

## 2. 구조

```mermaid
flowchart TB
  MAIN["main.ino<br/>모듈 표, loop"]

  subgraph INT["src/integration (틀)"]
    COMM["communication<br/>줄 받기, 명령 나누기, 보내기"]
    MODE["mode<br/>자동, 수동, 비상 정지"]
    SAFE["safety<br/>안전 감시, reset"]
    SERVO["servos<br/>서보 줄, 한 번에 1개"]
    READY["ready<br/>팬 먼저, 준비됨"]
    ENV["temp_humid_reference<br/>S1, 끊기면 없음"]
    KIT["cooling_kit_protection<br/>TEC1-12706 보호"]
    LEAK["leak<br/>누수 감지"]
    SH["air_shower<br/>에어샤워 출입 순서"]
    LED["status_led<br/>상태 색"]
    LCD["door_lcd<br/>문 안내 단어"]
    BTN["stop_button<br/>비상 정지 시연 버튼"]
    MOCK["mock_air_clean, mock_temp_humid<br/>가짜 모듈"]
  end

  subgraph PARTS["파트 모듈"]
    AIR["src/air-clean<br/>air"]
    TH["src/temp-humid<br/>th"]
  end

  MAIN --> COMM & MODE & SAFE & SERVO & READY & ENV & LEAK & SH & LED & LCD & BTN
  MAIN -.->|"진짜 th가 오면"| KIT
  MAIN -.->|"파트 코드가 오기 전"| MOCK
  MAIN -.->|"온 뒤"| AIR & TH
```

가짜 모듈은 `air`와 `th` 자리를 가짜 값으로 채워요. 값 이름은 [`channels_placeholder.json`](../../pi/common/channels_placeholder.json)과 같아요. 진짜 모듈이 오면 `config.h`의 `USE_MOCK_AIR`나 `USE_MOCK_TH`를 0으로 바꾸고 `main.ino`의 모듈 표에 한 줄을 넣어요.

## 3. 한 박자(0.1초) 순서

| 하는 일 | 언제 |
|---|---|
| `comm_poll()`: 쌓인 줄을 조금 내보내고, 받은 글자를 줄로 모아 명령 처리 | `loop`마다 |
| `env_tick`: 제어에 쓸 온습도 값 고르기 (S1, 없음) | 0.1초마다 |
| 각 모듈의 `update(now)` | 0.1초마다 |
| `ready_tick`: 팬 먼저 30초, 준비됨 판단 | 0.1초마다 |
| `mode`, `safety` 검사 (시간 제한, 연결 끊김, 위험) | 0.1초마다 |
| `servo_step(now)`: 서보 줄 한 단계 | `loop`마다 |
| 보내기: `hb` +0.0초, `air` +0.1초, `th` +0.3초, `sh` +0.5초, `evt`와 `ack`는 바로 | 1초를 나눠서 |
| 워치독 되돌리기 (2초 안에 못 돌면 메가 재시작) | `loop`마다 |

켜질 때, 비상 정지, 워치독 재시작 뒤에는 모두 **안전 상태**에서 시작해요: 문 닫힘(비상 정지 때는 서보 힘 풀기), TEC1-12706 ×2와 가습실 12V 팬과 P12 Pro #3(에어샤워) 끔, **P12 Pro ×2(HEPA 팬)와 쿨링 키트 팬은 계속**.

## 4. 모듈 약속

각 파트는 `src/<파트>/` 안에 함수 6개를 만들어요. 이름 앞은 묶음 이름(`air`, `th`, `sh`)이에요. 파트 파일은 `#include "../integration/framework.h"` 하나만 불러요.

```cpp
void air_begin();                         // 핀 설정, 안전 상태, 서보 등록
void air_update(uint32_t now);            // 0.1초마다. 막지 않기 (5ms 목표, 30ms 이하)
void air_tel(JsonObject v);               // 1초마다. 내 묶음 값 채우기 (값 이름과 단위는 파트가 정함)
bool air_apply(const Cmd& c, Reply& r);   // 내 키(air.*)면 처리하고 true, 아니면 false
void air_safe();                          // 비상 정지 때 내 구동부 (P12 Pro ×2는 정한 출력으로 계속). 에어샤워 P12 Pro #3은 sh_safe()가 끔
bool air_can_reset();                     // 위험 원인이 사라졌는지 (reset 허락)
```

틀이 주는 것:

| 함수, 형 | 뜻 |
|---|---|
| `struct Cmd { uint16_t id; Op op; char k[13]; float v; char vs[8]; }` | 받은 명령. `vs`는 글자 값이고 `mode`에만 있음 |
| `struct Reply { bool ok; const char* why; }` | 결과. 거절이면 `why`에 12자 이하 상수 문자열 |
| `evt_send(src, name, why)`, `evt_send_v(src, name, why, v)` | 이벤트 보내기 (`why`는 없어도 됨), 숫자 값도 함께 |
| `safety_trip(why)` | 위험해서 비상 정지 요청 |
| `servo_add(pin, safe_deg, settle_ms)` → `id` | 서보 등록. 켜질 때 안전 각도로 감 |
| `servo_request(id, deg)`, `servo_moving(id)` | 서보 움직임 요청, 움직이는 중인지 |
| `mode_get()` | 지금 모드 (`MODE_AUTO`, `MODE_MANUAL`, `MODE_ESTOP`) |
| `ready_start_ok()` | 팬 먼저 30초가 끝남. 거짓이면 리턴 플랩, TEC1-12706, 가습실 12V 팬을 움직이지 않기 |
| `sh_in_open()` | 안쪽 문이 열려 있거나 움직이는 중. 참이면 플랩 조절을 멈추고 기다리기 |

공기 모듈이 넘겨 줄 것 (0.1~1초마다, 못 읽었으면 `NAN`):

| 함수 | 뜻 |
|---|---|
| `ready_fans(now, rpm1, rpm2)` | P12 Pro ×2 회전수. 켠 지 30초 뒤 이 값으로 시작해도 되는지 봄 |
| `ready_feed(now, dp_pa, dust_n05)` | S9 차압과 S7의 0.5µm 이상 먼지 수. 준비됨을 판단 |

에어샤워 P12 Pro #3(D12, D2)은 공기 모듈이 아니라 통합의 에어샤워 코드 `air_shower`가 `sh_blow()`를 보고 돌려요 (박지원, 결정 134, 코드는 아직). D12는 공기 모듈의 D11과 Timer1을 함께 써요.

온습도 모듈이 쓸 것:

| 함수 | 뜻 |
|---|---|
| `env_get(now, &t, &rh)` | 제어에 쓸 온습도. `ENV_NONE`이면 제습, 재가열, 가습실 팬을 끔 |
| `env_set_backup(now, t, rh)` | 안 씀. S2 DHT11을 빼서 부르는 곳이 없음 (결정 123, 코드에서 지울 것) |
| `kit_request(KIT_DEHUM, pct)`, `kit_request(KIT_REHEAT, pct)` | 원하는 세기 %. 제습은 80, 재가열은 30에서 자름. D3와 D5에 직접 쓰지 않기 |
| `kit_out_pct(k)`, `kit_ntc_c(k)`, `kit_lock_why(k)` | 지금 나가는 세기, S11과 S12 온도, 꺼진 이유 |
| `leak_wet()` | 참이면 가습실 12V 팬을 끄고 가습실 문을 닫기 |

`main.ino`의 모듈 표:

```cpp
const Module MODULES[] = {
  // src    begin       update       tel       apply       safe       can_reset
  { "air", air_begin, air_update, air_tel, air_apply, air_safe, air_can_reset },
  { "th",  th_begin,  th_update,  th_tel,  th_apply,  th_safe,  th_can_reset  },
  { "kit", kit_begin, kit_tick,   nullptr, kit_apply, kit_safe, nullptr       },  // 진짜 th가 오면 저절로 들어감
  { "leak", leak_begin, leak_update, nullptr, nullptr, nullptr, nullptr       },
  { "sh",  sh_begin,  sh_update,  sh_tel,  sh_apply,  sh_safe,  sh_can_reset  },
};
```

`kit`과 `leak`은 값을 따로 보내지 않아요. 온도와 세기는 `th` 묶음에 넣고, 꺼짐과 누수는 `th` 이벤트로 나가요.

## 5. 모듈 규칙

| 규칙 | 이유 |
|---|---|
| `delay()` 금지 (`setup` 제외). `update` 한 번은 5ms 목표, 30ms 이하 | 메가가 50ms 넘게 멈추면 수신 버퍼(63바이트)가 넘칠 수 있음 ([시간 예산](../../docs/메가_라즈베리파이_메시지_형식.md#10-시간-예산)) |
| `pulseIn`은 시간 제한 10ms 이하 | 기본 1초라 센서 선이 빠지면 루프가 1초 멈춤 |
| `Serial`을 직접 쓰지 않기. 확인용 글은 `evt_send` | 파이 연결 줄에 다른 글자가 섞이면 메시지가 깨짐 |
| `String`, `new` 금지. 고정 크기 버퍼 | SRAM이 8KB라 조각나면 오래 돌다가 멈춤 |
| 서보는 `servo_request`로만 | 서보 7개를 한 번에 1개씩 움직이는 줄. 전원은 5V 3A ([전원과 배선](../../전기/전원과_배선.md#서보-보드-만능기판-1)) |
| Timer0, Timer5 설정은 바꾸지 않기. Timer1은 한 곳에서만 설정 | 9장 |
| 위험한 명령은 `apply`에서 거절. 내 부품만 끄면 되는 위험은 그 부품만 끄고, 모형 전체가 위험하면 `safety_trip` | 수동 명령도 안전 규칙을 통과해야 실행됨 |

## 6. 모드

```mermaid
stateDiagram-v2
  state "자동 auto" as AUTO
  state "수동 manual" as MAN
  state "비상 정지 estop" as STOP

  [*] --> AUTO: 켜짐 (안전 상태에서, 팬 먼저)
  AUTO --> MAN: mode manual (출입 순서 중이면 busy)
  MAN --> AUTO: mode auto
  MAN --> AUTO: 마지막 수동 명령 뒤 10분
  MAN --> AUTO: 파이 연결 3초 끊김
  AUTO --> STOP: estop, safety_trip (시연 버튼도)
  MAN --> STOP: estop, safety_trip (시연 버튼도)
  STOP --> AUTO: reset (모든 모듈이 can_reset일 때, 팬 먼저)
```

목표값 바꾸기(`sp`)는 자동 모드 안에서 해요. 메가의 모드는 이 3개뿐이고, 준비 상태는 자동 모드 안의 값이에요 ([관제와 제어 설계 5장](../../docs/관제와_제어_설계.md#5-준비-상태)).

`safe()`에서 무엇을 끄고 무엇을 남길지는 [정지 두 단계 표](../../docs/관제와_제어_설계.md#4-정지-두-단계)를 따라요. `th_safe()`는 TEC1-12706 두 개와 가습실 12V 팬을 꺼요. `reset`은 정지만 풀어요. 그 뒤와 켜질 때는 [팬 먼저 30초](../../docs/관제와_제어_설계.md#켜는-순서와-끄는-순서) 순서를 따라 한꺼번에 켜지지 않아요.

## 7. 안전 감시

| 규칙 | 판단하는 곳 | 값을 정하는 파트 |
|---|---|---|
| 두 문이 함께 열리지 않게. 닫힘은 문 접점(D22, D24)으로 확인 | `sh` 순서와 `safety`가 두 번 확인 | 통합 |
| 비상 정지면 모든 모듈의 `safe()`, 서보 힘 풀기. P12 Pro ×2와 쿨링 키트 팬은 계속 | 틀 | 통합 |
| 수동 10분 뒤 자동, 파이 연결 3초 끊기면 수동에서 자동 | `mode` | 통합 |
| 비상 정지 시연 버튼(D33)이 30ms 넘게 LOW면 비상 정지. 누르고 있는 동안은 `reset` 거절. 선이 빠지면 안 누름으로 읽혀 정식 비상 정지를 대신하지 않음 | [`stop_button`](src/integration/stop_button.h) | 통합 |
| 워치독 2초 | 틀 | 통합 |
| TEC1-12706 과열과 얼음: NTC S11(A0), S12(A1) 값으로 그 키트만 끄기. 비상 정지가 아님 ([기준](../../파트/온습도/온습도_제어.md#tec1-12706을-끄는-기준)) | [`cooling_kit_protection`](src/integration/cooling_kit_protection.h) | 온습도 |
| 재가열 TEC1-12706은 최대 30% | `cooling_kit_protection` | 온습도 |
| 누수 센서 S13(A3)이 젖으면 가습실 12V 팬을 끄고 가습실 문을 닫음. 비상 정지가 아님 | 감지는 `leak`, 팬과 문은 `th` 모듈 | 통합 |
| 가습실 12V 팬은 가습실 문이 열려 있을 때만 켬 (결정 100). 지금 가짜 `th`는 팬을 늘 끈 값으로 보냄 | `th` 모듈 | 온습도 |

쿨링 키트 JK-A-CH1의 팬은 전원이 들어오면 늘 돌아요. 메가가 켜고 끄지 않으니 "팬이 도는지"는 방열판 온도(S11, S12)로 알아봐요.

## 8. 서보 줄

서보 7개가 5V 3A 어댑터 하나를 나눠 쓰고, 코드는 한 번에 1개만 움직여요. 전원은 리턴 플랩 3개가 동시에 움직이는 경우까지 보고 정했지만 (결정 79), 코드는 아직 동시 동작을 하지 않아요.

```mermaid
flowchart LR
  REQ["servo_request(id, deg)"] --> Q["줄 8칸<br/>같은 서보는 마지막 요청만"]
  Q --> ONE["한 번에 1개<br/>attach → 각도 → settle_ms → detach"]
  ONE --> DONE["다음 서보"]
```

| 규칙 | 값 |
|---|---|
| 움직임 시간 `settle_ms` | 서보마다 따로, 기본 800ms (추정, 서보 시험 T1 뒤 고침) |
| 다 움직이면 | detach. 떨림과 전류를 줄임 |
| 켜질 때 | 각도를 먼저 쓰고 attach (튀지 않게). 하나씩 안전 각도로 |
| 비상 정지 | 줄을 비우고 모두 detach (문을 손으로 열 수 있게). `reset` 뒤 하나씩 안전 각도로 |
| 줄이 넘치면 | `evt`의 `servo` `queue_full` |

## 9. 메가 자원

핀 하나하나의 쓰임은 [핀맵](../../전기/전체_핀맵.md)에 있고, 여기는 겹치면 안 되는 타이머와 포트만 적어요.

| 자원 | 쓰는 곳 | 주의 |
|---|---|---|
| Timer0 | `millis`, `delay`, D4와 D13 PWM | 설정을 바꾸지 않기 |
| Timer1 | D11(P12 Pro ×2), D12(에어샤워 P12 Pro #3) 25kHz PWM | 두 핀이 같은 타이머라 **25kHz 설정은 틀에서 한 번만**. D12를 0%로 먼저 둔 뒤 켬. 서보가 13개를 넘으면 서보 라이브러리도 쓰는데, 지금은 7개 |
| Timer2 | D9, D10 PWM, `tone()` | 비어 있음 |
| Timer3 | D3, D5 (AOD4184 #1, #2) | D2도 이 타이머지만 회전수 입력으로 씀. 주파수를 바꾸면 D3와 D5가 함께 바뀜 |
| Timer4 | D6 (AOD4184 #3), D7, D8 | 주파수를 바꾸면 셋이 함께 바뀜 |
| Timer5 | 서보 라이브러리 (12개까지) | D44, D45, D46은 `analogWrite`를 못 씀 |
| 외부 인터럽트 | D21, D20 = I2C, D19, D18, D2 = 팬 회전수, D3 = PWM 출력 | 남은 것 없음 |
| Serial | USB, 파이 연결 | 다른 용도 금지 |
| Serial1 | D18, D19 | 회전수 핀이라 못 씀 |
| Serial2 | D17 RX2 = PM-G7 | D16 TX2는 PM-G7 명령용으로 비워 둠 (확인 필요) |
| Serial3, SPI | D14, D15, D50~D53 | 비어 있음 (RFID는 파이에 붙음) |
| 남는 핀 | PWM D7~D10, D13(보드 LED), D44~D46. 디지털 D14~D16, D23, D36, D40, D50~D53. 아날로그 A5~A15 | |

## 10. 상태 LED

RGB LED #1(D41 R, D42 G, D43 B)이 메가의 상태를 보여 줘요. 문 안내 LCD1602 #2, #3의 단어는 [에어샤워실](../../파트/통합관제/에어샤워실.md#3-출입-순서)에 있고, 코드는 [`door_lcd.cpp`](src/integration/door_lcd.cpp)예요. LCD 하나에 한 글자씩 번갈아 보내서 루프를 오래 붙잡지 않고, LCD가 없으면 건너뛰고 1초마다 다시 찾아요.

| 상태 | 색 | 깜빡임 |
|---|---|---|
| 켜지는 중 (`hello` 전) | 보라 (R+B) | 켜짐 |
| 자동, 준비 중 | 초록 | 1초에 1번 |
| 자동, 준비됨 | 초록 | 켜짐 |
| 출입 순서 중, 안의 사람을 내보내는 중 | 파랑 | 켜짐 |
| 출입 이상 (`fault`: 초음파 고장, 문이 안 닫힘) | 빨강 | 켜짐 |
| 수동 | 노랑 (R+G) | 켜짐 |
| 비상 정지 | 빨강 | 1초에 2번 |
| 파이 연결 끊김 | 지금 색과 흰색 번갈아 | 1초에 1번 |

LED가 공통 음극(HIGH = 켜짐)인지 공통 양극인지는 시험 스케치 [`rgb-led`](../integration/rgb-led)로 먼저 확인하고 `config.h`의 `RGB_COMMON_ANODE`에 적어요. 밝기를 조절하고 싶으면 PWM 핀(D4, D7~D10, D13)으로 옮겨야 해요.

## 11. 워치독 시험

워치독은 메가가 2초 넘게 멈추면 스스로 다시 켜는 기능이에요. 일부 메가(옛 stk500v2 부트로더, 호환 보드)는 워치독 재시작 뒤 부트로더 안에서 다시 리셋돼 끝없이 재시작해요 (확인 필요). 그래서 `config.h`의 `USE_WATCHDOG`은 0이고, 그 메가에서 한 번 시험한 뒤에 켜요. 진짜 온습도 모듈을 넣을 때는 꼭 켜야 해요. 메가가 멈추면 TEC1-12706이 켜진 채 남기 때문이고, 안 켜면 컴파일이 멈춰요.

| 순서 | 할 일 | 확인 |
|---|---|---|
| 1 | `USE_WATCHDOG 1`, `WDT_SELFTEST 1`로 바꿔 업로드 | 컴파일과 업로드 성공 |
| 2 | 시리얼 모니터를 115200, 줄 끝 "Newline"으로 열기 (열면 메가가 리셋돼요) | `{"t":"hello",...}` |
| 3 | 약 10초 뒤 `"src":"wdt","name":"selftest_hang"` 이벤트를 보내고 일부러 멈춤 | 2초 동안 아무것도 안 옴 |
| 4 | 워치독 재시작 → `hello` → `"name":"selftest_ok"` | 통과. 그 뒤로 멈추지 않음 |
| 5 | `WDT_SELFTEST 0`, `USE_WATCHDOG 1`로 다시 업로드 | 결과를 [통합관제 작업기록](../../파트/통합관제/작업기록.md)에 적기 |

- 실패: 3 뒤로 `hello`가 다시 오지 않거나 계속 재시작해요 (보드 LED가 빠르게 깜빡일 수 있음). USB를 뽑았다 꽂아서 끄고 `USE_WATCHDOG 0`으로 다시 올려요.
- 재시작이 시험 때문인지는 `.noinit` 표시(`fw_wdt_test_arm`, `fw_wdt_test_returned`)로 알아봐요. 메가 기본 부트로더가 MCUSR의 WDRF를 지울 수 있어서예요. `selftest_ok` 없이 10초마다 다시 멈추면 부트로더가 그 SRAM 자리를 덮어쓴 거예요 (확인 필요).
- 시리얼 모니터를 다시 열 때마다 시험이 한 번 더 도는 것은 정상이에요.
