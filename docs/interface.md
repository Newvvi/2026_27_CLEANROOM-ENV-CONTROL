# 메가 ↔ 파이 메시지 형식

아두이노 메가 2560(아래 "메가", 제어와 안전)과 라즈베리파이 4(아래 "파이", 기록과 화면)가 USB 선 하나로 주고받는 말의 규칙이에요. 메가 코드, 파이 코드, 시험 도구를 고칠 때 이 문서를 기준으로 봐요. 관리는 박지원이 하고, 각 파트의 값 이름은 그 파트가 정해요.

**메가 코드의 상태.** 이 문서와 다른 설계 문서는 정한 모습(v0.3)을 적어요. 저장소의 메가 코드(`FW_VERSION "0.3.1"`), 가짜 메가, 시험 벡터도 v0.3이에요. 컴퓨터에서만 돌려 봤고 실제 메가에서는 아직이에요 (확인 필요). 무엇이 아직 없는지는 [12장](#12-코드에-아직-없는-것) 표에만 적어요.

## 1. 한눈에

```mermaid
flowchart LR
  M["메가"] -->|"hello · 켜질 때<br/>hb · 1초마다 상태<br/>tel · 1초마다 묶음별 측정값<br/>evt · 일이 생겼을 때<br/>ack · 명령 결과"| P["파이 collector"]
  P -->|"ping · 1초마다<br/>env · 2초마다 S1 온습도<br/>명령 op · id 붙여서"| M
```

| 항목 | 값 |
|---|---|
| 연결 | USB 시리얼, 115200bps, 8N1 |
| 형식 | 한 줄에 JSON 하나, 줄 끝 `\n`, ASCII만 (메가는 `\r`을 무시) |
| 시각 | 메가는 켜진 뒤 시간(`ms`)만 보냄. 실제 시각은 파이가 받을 때 붙임 |
| 버전 | `proto: 2` |

## 2. 메가 → 파이

| `t` | 언제 | 예시 | 최대 |
|---|---|---|---|
| `hello` | 켜질 때 한 번 (`setup` 끝) | `{"t":"hello","fw":"0.3.1","proto":2}` | 64바이트 |
| `hb` | 1초마다 | `{"t":"hb","ms":121000,"mode":"auto","loop":2,"lmax":31,"ram":2210}` | 96바이트 |
| `tel` | 1초마다, 묶음마다 한 줄 | `{"t":"tel","ms":121500,"src":"sh","v":{"door_out":"closed","door_in":"closed","dist_cm":18.4,"occ":false,"blow":false,"phase":"idle","left_s":0,"ready":true}}` | 200바이트 |
| `evt` | 일이 생겼을 때 | `{"t":"evt","ms":121340,"src":"sh","name":"door_out_open"}` | 128바이트 |
| `ack` | 명령을 받은 뒤 | `{"t":"ack","id":17,"ok":true}` 또는 `{"t":"ack","id":18,"ok":false,"why":"interlock"}` | 72바이트 (가장 긴 것이 65바이트) |

- `hb`의 `mode`는 `auto`, `manual`, `estop` 가운데 하나예요. `loop`는 지난 1초의 평균 루프 시간(ms), `lmax`는 최대 루프 시간(ms), `ram`은 남은 SRAM(바이트)이에요.
- `evt`에는 필요하면 `why`(짧은 이유)와 `v`(값)를 붙여요.
- `tel`이 200바이트를 넘으면 메가가 같은 `ms`와 `src`로 여러 줄에 나눠 보내요. 파이는 합쳐서 읽어요.

`tel`은 파트마다 한 묶음이에요. 한 줄이 길면 보내는 동안 메가 루프가 멈추기 때문에 1초 안에서 때를 나눠 보내요.

| `src` | 파트 | 들어가는 값 | 보내는 때 |
|---|---|---|---|
| — | integration | `hb` | +0.0초 |
| `air` | air-clean | 차압, P12 Pro 출력 %와 회전수, 먼지, 가스 | +0.1초 |
| `th` | temp-humid | S2~S4(DHT11) 온도와 습도, 제습·재가열 TEC1-12706 출력 %, 가습실 12V 팬, S11·S12(NTC) | +0.3초 |
| `sh` | integration | [5장](#5-sh-묶음) | +0.5초 |

메인 온습도 센서 S1(AHT20+BMP280)은 파이에 꽂혀 있어서 `tel`에 없어요. 파이가 직접 읽어 같은 채널 목록에 `th.t_main`, `th.rh_main`으로 넣어요. 채널 이름의 원본은 [`channels_placeholder.json`](../pi/common/channels_placeholder.json)이에요.

누수(S13), TEC1-12706을 끈 이유([표](../parts/temp-humid/temp-humid-control.md#tec1-12706을-끄는-기준)), 지금 S1과 S2 가운데 어느 값을 쓰는지는 바뀔 때만 `th` 이벤트로 보내요 ([7장](#7-이벤트-이름-evt)).

## 3. 파이 → 메가 (한 줄 56바이트 이하)

| `op` | 뜻 | 예시 | 되는 모드 |
|---|---|---|---|
| `ping` | 살아 있음. 1초마다. `id`와 `ack` 없음 | `{"op":"ping"}` | 모두 |
| `env` | S1 온도(`t`)와 습도(`h`). 2초마다. `id`와 `ack` 없음 | `{"op":"env","t":21.34,"h":45.2}` | 모두 |
| `mode` | 모드 바꾸기 (`auto`, `manual`) | `{"id":12,"op":"mode","v":"manual"}` | 비상 정지가 아닐 때 |
| `sp` | 목표값 바꾸기 | `{"id":13,"op":"sp","k":"th.rh","v":45}` | 자동, 수동 |
| `set` | 출력 직접 조작 | `{"id":14,"op":"set","k":"sh.door_in","v":1}` | 수동만 |
| `estop` | 비상 정지 | `{"id":15,"op":"estop"}` | 모두 |
| `reset` | 비상 정지 풀기 → 자동 (팬 먼저, 한꺼번에 켜지지 않음) | `{"id":16,"op":"reset"}` | 비상 정지만 |
| `enter` | 들어가는 순서 시작 (파이가 카드를 확인한 뒤) | `{"id":17,"op":"enter"}` | 자동 + 준비됨 |
| `exit` | 나가는 순서 시작 (카드를 다시 찍음, 화면 버튼) | `{"id":18,"op":"exit"}` | 자동만 |
| `clear` | 운영자가 에어샤워실이 비었음을 눈으로 확인 | `{"id":19,"op":"clear"}` | `fault`나 `drain` 단계일 때만 |

- `k`는 `<묶음>.<이름>`이고 12자 이하예요 (예: `th.rh`, `sh.door_in`, `air.fan_pct`).
- `v`는 숫자(6자 이하, 켜기와 끄기는 1과 0)이거나 짧은 글자(`mode`만)예요.
- `id`는 1~9999이고 파이가 1씩 올려요. collector는 무작위 값에서 시작해서, 다시 켜져도 같은 `id`를 피해요.
- 가장 긴 줄은 `{"id":9999,"op":"set","k":"xxxxxxxxxxxx","v":-100.5}` = 52바이트, 줄 끝까지 53바이트예요.

### 온습도 값 보내기 (`env`)

제습·재가열 TEC1-12706과 가습실 12V 팬은 메가가 켜고 끄는데, 정확한 센서 S1은 파이에 있어요. DHT11은 오차가 ±2°C, ±5%라서 목표 21 ± 1°C, 45 ± 5%를 맞출 수 없어요. 그래서 파이가 S1 값을 메가로 보내요. 이미 있는 USB 선으로 보내서 배선은 바뀌지 않고, 줄 모양도 그대로라 `proto`는 2예요.

| 규칙 | 값 |
|---|---|
| 보내는 것 | 온도(°C)와 습도(%)를 한 줄에, 2초마다 |
| 안 보내는 때 | 파이가 S1을 못 읽을 때. 지난 값을 되풀이하지 않음 |
| 10초 넘게 안 옴 | 메가가 S2(DHT11, D23) 값에 그동안 배운 차이를 더해 씀 |
| S2도 없음 | 제습·재가열 TEC1-12706과 가습실 12V 팬을 끔 |
| 다시 옴 | 바로 S1 값으로 돌아감 |

`sp`로 보내지 않는 까닭은 `sp`가 수동 모드의 10분 제한을 계속 늘리고, 비상 정지 중에는 거절되고, 같은 `id`를 가리는 기억 칸 8개를 다 채우기 때문이에요. 값은 2초마다 새로 오니까 한 번 잃어버려도 다시 보낼 필요가 없어요. S2 보정값을 재는 법은 [`sensors.md`](sensors.md#3-보정-순서)에 있어요.

## 4. 규칙

| 규칙 | 값 |
|---|---|
| 한 줄 길이 | 파이 → 메가 56바이트 이하(줄 끝 포함), 메가 → 파이 200바이트 이하 |
| 보내는 간격 | 파이는 0.1초에 한 줄까지. 명령은 한 번에 하나 (`ack`를 받거나 포기한 뒤 다음) |
| `ack` 기다리기 | 1초 안에 없으면 같은 `id`로 다시, 최대 2번. 그래도 없으면 화면에 "응답 없음" |
| 같은 `id` | 메가는 최근 8개의 `id`와 결과를 기억해요. 같은 `id`가 오면 실행하지 않고 같은 `ack`에 `"dup":true`를 붙여요. `estop`만 안전을 위해 다시 실행해요 |
| 연결 확인 | 메가: 파이 줄이 3초 동안 없으면 `link_lost`, 수동이었으면 자동으로. 파이: 메가 줄이 3초 동안 없으면 화면에 "오프라인" |
| 수동 시간 제한 | 마지막 수동 명령 뒤 10분이 지나면 자동으로 (`to_auto`, `why`: `timeout`) |
| 출입 순서 중 | `mode manual`과 두 번째 `enter`는 `busy`로 거절. `exit`는 한 건을 기억(`ack`에 `"q":true`)했다가 다음 `enter`보다 먼저 실행. 두 번째 `exit`부터 `busy` |
| 준비 중 | `enter`를 `not_ready`로 거절. `exit`는 늘 받음 |
| 모르는 줄, 깨진 줄 | 실행하지 않아요. `id`가 있으면 `ack` `ok:false`(`unknown_op` 등), `id`를 읽을 수 없으면 `evt` `comm` `bad_line`과 `why`. 빈 줄은 무시. `ping`은 `id`가 있어도 `ack` 없음 |
| 값 | 숫자는 소수 2자리까지. 센서 오류는 `null`(JSON에는 NaN이 없음). `ok`, `dup`, `q`, `occ`, `blow`, `ready`는 `true`와 `false`, 출력 켜기와 끄기는 1과 0 |

## 5. `sh` 묶음

에어샤워실과 두 문의 상태예요. 관리는 integration이에요.

| 이름 | 값 | 뜻 |
|---|---|---|
| `door_out` | `closed`, `open`, `moving`, `ajar` | 바깥문(서보 D29, 접점 S14 D22). `closed` = 움직임 시간 0.8초가 끝나고 접점도 이어짐. `ajar` = 닫으라고 했는데 접점이 안 이어짐 |
| `door_in` | 위와 같음 | 안쪽 문(서보 D28, 접점 S15 D24) |
| `dist_cm` | 숫자, `null` | HC-SR04 거리(중앙값). 에코가 없으면 `null` |
| `occ` | `true`, `false` | 에어샤워실 안에 사람(모형)이 있음. 거리가 `null`이면 `true`(모르면 있다고 봄). 문이 움직이는 동안은 새로 판단하지 않음 |
| `blow` | `true`, `false` | 분사 요청 중. 이 신호로 P12 Pro #3(D12)를 돌림 |
| `phase` | 6장 | 출입 순서 단계 |
| `left_s` | 숫자 | 지금 단계의 남은 시간(초). 없으면 0 |
| `ready` | `true`, `false` | 준비됨 = 차압과 먼지가 맞아 들어가기를 받는 상태. 조건은 [`control-system.md`](control-system.md#5-준비-상태) |

`sp`로 바꾸는 목표값이에요. 기본값은 가정이고 시험한 뒤 고쳐요.

| `k` | 기본 | 범위 | 뜻 |
|---|---|---|---|
| `sh.blow_s` | 10 | 3~60 | 분사 시간(초) |
| `sh.purge_s` | 3 | 0~30 | 분사 뒤 쉬는 시간(초). 제조사 자료 2~4초 |
| `sh.wait_s` | 20 | 5~120 | 문을 연 뒤 들어오기를 기다리는 시간(초) |
| `sh.leave_s` | 30 | 5~120 | 다음 문을 연 뒤 나가기를 기다리는 시간(초) |
| `sh.ilk_s` | 1.5 | 0.5~10 | 한 문이 닫힌 뒤 다른 문을 열기까지 쉬는 시간(초) |
| `sh.occ_cm` | 5 | 2~20 | 빈 방 거리보다 이만큼 가까우면 `occ` |
| `sh.dc` | 1 | 0, 1 | 문 접점을 볼지. 접점이 고장 났을 때 운영자가 0으로 바꿔 접점 없이 운전 |

온습도 묶음에는 `th.kit_ok`가 있어요. 과열로 꺼진 TEC1-12706을 사람이 1을 보내 다시 켜는 값이고, 아직 뜨겁거나 NTC가 고장이면 `not_ready`로 거절해요.

수동 모드의 `set` 키는 `sh.door_out`과 `sh.door_in`(1 열기, 0 닫기, 두 문이 함께 열리게 되면 `interlock`), `sh.blow`(1, 0)예요.

## 6. 출입 순서 (`phase`)

사람이 보는 설명과 문 위 LCD의 단어는 [`air-shower.md`](../parts/integration/air-shower.md#3-출입-순서)에 있어요. 여기는 코드가 따르는 단계 이름과 넘어가는 조건이에요. 순서가 꼬이지 않는지는 [`airlock_check.py`](../pi/tools/airlock_check.py)로 검사해요.

들어갈 때 (`enter`):

```mermaid
stateDiagram-v2
  state "idle · 두 문 닫힘 · 빈 방" as IDLE
  state "in_open1 · 바깥문 열고 기다림" as O1
  state "in_close1 · 바깥문 닫고 확인" as C1
  state "in_blow · 분사 + 쉬기" as BL
  state "in_open2 · 안쪽 문 열고 기다림" as O2
  state "in_close2 · 안쪽 문 닫고 확인" as C2
  state "drain · 바깥문만 열어 둠" as DR
  state "drain_close · 바깥문 닫고 확인" as DC

  [*] --> IDLE
  IDLE --> O1: enter (준비됨일 때)
  O1 --> C1: occ · wait_s 초과
  C1 --> BL: 닫힘 · occ
  C1 --> O1: 닫힘 · 비었음
  C1 --> IDLE: wait_s 초과였고 비었음 · seq_timeout
  BL --> O2: blow_s + purge_s 끝
  O2 --> C2: 비었음 1초 · leave_s 초과
  C2 --> IDLE: 닫힘 · 비었음 · seq_done
  C2 --> O2: 닫힘 · occ
  C2 --> DR: leave_s 초과였고 occ · seq_abort
  DR --> DC: 비었음 1초
  DC --> DR: occ
  DC --> IDLE: 닫힘 · 비었음
```

나갈 때 (`exit`, 분사 없음):

```mermaid
stateDiagram-v2
  state "idle · 두 문 닫힘 · 빈 방" as IDLE
  state "out_open2 · 안쪽 문 열고 기다림" as O2
  state "out_close2 · 안쪽 문 닫고 확인" as C2
  state "out_open1 · 바깥문 열고 기다림" as O1
  state "out_close1 · 바깥문 닫고 확인" as C1

  [*] --> IDLE
  IDLE --> O2: exit · 기억해 둔 exit
  O2 --> C2: occ · wait_s 초과
  C2 --> O1: 닫힘 · occ
  C2 --> O2: 닫힘 · 비었음
  C2 --> IDLE: wait_s 초과였고 비었음 · seq_timeout
  O1 --> C1: 비었음 1초
  O1 --> O1: leave_s 초과 · 닫지 않음 · seq_timeout
  C1 --> IDLE: 닫힘 · 비었음 · seq_done
  C1 --> O1: 닫힘 · occ
```

| 그 밖의 단계 | 언제 | 하는 일 |
|---|---|---|
| 켜질 때, `reset` 뒤 | 항상 | 두 문을 하나씩 닫고 확인. 비었으면 `idle`, 사람이 있으면 `drain` |
| `fault` | 초음파 고장(`dist_cm`이 계속 `null`), 또는 문이 안 닫힘(`door_jam`) | 안쪽 문은 닫아 두고 바깥문은 열어 둠. 덜 닫힌 문이 안쪽 문이면 바깥문도 열지 않음. 새 `enter`와 `exit`는 거절 (`sensor` 또는 `door`). 운영자의 `clear`를 받아야 `fault_close` |
| `fault_close` | `clear` 뒤 | 바깥문을 닫고 다시 확인. 초음파와 문이 정상이고 비었으면 `idle`, 아니면 다시 `fault`나 `drain` |

| 규칙 | 뜻 |
|---|---|
| 두 문은 동시에 열리지 않음 | 순서 코드와 안전 감시가 따로 확인하고 메가가 최종 판단 |
| 준비됨이 아니면 새 `enter` 거절 (`not_ready`) | `exit`는 항상 됨. 도는 순서는 끊지 않음 |
| 접점이 안 이어지면 닫힘이 아님 | 다른 문을 열지 않음. 2번 더 밀어 보고, 그래도 안 되면 `door_jam` 이벤트를 보내고 `fault`로 |
| 닫힐 때마다 `occ`를 다시 확인 | 문이 닫히는 동안 도로 나가거나 되돌아오는 사람이 있음 |
| 시간 초과 | 문을 닫고 비었을 때만 `idle`로. 사람이 있으면 바깥문을 열어 둠(가두지 않음). 파이는 카드의 안/밖을 바꾸지 않음 |
| 문 사이 쉼 | 닫힘을 확인한 뒤 `ilk_s`를 쉬고 다른 문 (각 `close` 단계에 들어 있음) |
| 비상 정지 | 분사 끔(P12 Pro ×2는 계속), 순서 중단(`seq_abort`), 서보 힘을 풀어 문을 손으로 움직일 수 있게. `reset` 뒤 두 문을 하나씩 닫음 |
| 카드의 안/밖 | 파이가 카드마다 기억해서 밖이면 `enter`, 안이면 `exit`. `seq_done`을 받아야 바꿈 |
| 빈 방 거리 | `idle`이고 두 문이 닫혔을 때만 천천히 고침. 시간이 지났다고 다시 재지 않음 (가만히 선 사람을 빈 방으로 배우지 않게) |

## 7. 이벤트 이름 (`evt`)

| `src` | `name` | 언제 |
|---|---|---|
| `comm` | `bad_line` | `ack`를 보낼 수 없는 줄 (`why`: `parse` 깨짐, `too_long` 너무 긺, `missing` `id`나 `op`가 없음) |
| `comm` | `link_lost`, `link_ok` | 파이 줄이 3초 동안 없음, 다시 들어옴 |
| `mode` | `to_auto`, `to_manual`, `to_estop` | 모드가 바뀜 (`why`: `cmd`, `timeout`, `link`, `trip`, `reset`) |
| `ready` | `start_ok`, `fan_bad` | 켜진 지 30초 뒤 P12 Pro ×2의 회전수가 정상이라 나머지를 시작함, 정상이 아니라 시작하지 않음 (`v`: 느린 쪽 rpm) |
| `ready` | `ready`, `not_ready` | 준비됨이 됨, 조건이 깨져 준비 중으로 돌아감 |
| `safety` | `trip` | 위험을 알아채 비상 정지 (`why`: 파트가 정한 이유). TEC1-12706 과열과 누수는 비상 정지가 아님 |
| `sh` | `enter_start`, `exit_start` | 출입 순서 시작 |
| `sh` | `detected`, `left` | 에어샤워실 안 감지, 나감 |
| `sh` | `door_out_open`, `door_out_closed`, `door_in_open`, `door_in_closed` | 문 상태가 바뀜 (움직임이 끝난 뒤) |
| `sh` | `blow_start`, `blow_end` | 분사 |
| `sh` | `seq_done`, `seq_timeout`, `seq_abort` | 순서 끝, 시간 초과, 중단 |
| `sh` | `drain_start`, `sensor_fault`, `sensor_ok` | 바깥문만 열어 내보내기 시작, 초음파 고장, 다시 정상 |
| `sh` | `door_jam` | 2번 더 밀어도 문이 안 닫힘 (`why`: `out` 바깥문, `in` 안쪽 문). 열라고 했는데 접점이 그대로 이어져 있으면 알리기만 함 (`out_shut`, `in_shut`) |
| `th` | `env_src` | 제어에 쓰는 온습도 값이 바뀜 (`why`: `main` S1, `backup` S2, `none` 없음) |
| `th` | `kit_dehum_off`, `kit_reheat_off` | 메가가 제습, 재가열 TEC1-12706을 끔 (`why`: [끈 이유](../parts/temp-humid/temp-humid-control.md#tec1-12706을-끄는-기준), `v`: 온도) |
| `th` | `kit_dehum_ok`, `kit_reheat_ok` | 사람이 `th.kit_ok`로 풂 |
| `th` | `frost`, `frost_end` | S11이 0°C 아래라 제습을 쉼, 녹아서 다시 켬 |
| `th` | `kit_stuck` | 껐는데도 온도가 돌아오지 않음 (`why`: `dehum`, `reheat`) |
| `th` | `leak`, `leak_ok` | 누수 감지선 S13이 젖음, 마름 |
| `servo` | `queue_full` | 서보 줄이 넘침 (진단용) |

## 8. 거절 이유 (`ack`의 `why`)

| `why` | 뜻 |
|---|---|
| `bad_mode` | 지금 모드에서 안 됨 (예: 자동에서 `set`, 수동에서 `enter`) |
| `estop` | 비상 정지 중. `estop`과 `reset`만 됨 |
| `busy` | 출입 순서가 도는 중 (기억한 `exit`가 이미 있을 때 포함) |
| `not_ready` | 준비됨이 아니라 `enter` 거절, 또는 위험 원인이 남아 있어 `reset` 거절 |
| `sensor` | 초음파 고장이라 비었는지 모름 |
| `door` | 덜 닫힌 문이 있음 |
| `interlock` | 두 문이 동시에 열리게 됨 |
| `range` | 범위 밖 값 |
| `unknown_k`, `unknown_op` | 모르는 키, 모르는 명령 |
| 파트가 정한 이유 | 12자 이하 |

## 9. 메가 리셋과 시각

| 사실 | 대응 |
|---|---|
| 파이가 USB 시리얼 포트를 열면 메가가 리셋돼요 (아두이노 자동 리셋) | 메가는 켜질 때 안전 상태(문 닫힘, P12 Pro ×2와 쿨링 키트 팬만 돎)로 시작하고 `hello`를 보냄. 파이는 `hello`를 받은 뒤 명령을 보내고 포트를 계속 열어 둠. 전시 때는 파이에서 `stty -hupcl`로 DTR 신호를 유지 (확인 필요) |
| 메가 전원은 파이 USB에서 와요 ([`power.md`](../hardware/power.md) 멀티탭 6번 구) | "파이가 멈춰도 메가는 계속 자동 운전"은 파이 프로그램만 멈췄을 때 맞아요. 파이 전원이 끊기면 메가도 꺼짐 |
| `ms`는 메가가 켜진 뒤 시간이에요 | 파이는 `hello`가 오거나 `ms`가 1초 넘게 줄면 "메가 재시작"으로 기록 |
| 파이 4에는 시계(RTC)가 없고 전시장에는 인터넷이 없어요 | 운영 노트북으로 관제 화면에 로그인하면 그 시각으로 맞춤 ([`control-system.md`](control-system.md#9-기록과-시각)) |

## 10. 시간 예산

계산값이고 메가에서 재야 해요 (확인 필요).

| 항목 | 계산 | 규칙 |
|---|---|---|
| 115200bps, 8N1 | 1ms에 약 11.5바이트 | |
| 메가 수신 버퍼 | 64바이트, 실제로 담기는 것은 63바이트 | 파이 → 메가 한 줄을 56바이트 이하로, 0.1초에 한 줄. 메가 루프가 50ms 넘게 멈추지 않으면 넘치지 않음 |
| 메가 송신 버퍼 | 64바이트 | 200바이트 한 줄은 `Serial.print`에서 약 12ms 기다림. 그래서 묶음을 다른 때에 보냄 |
| DHT 라이브러리 | 읽는 동안 약 4~5ms 인터럽트를 끔 (확인 필요) | 그 사이 들어온 글자는 깨질 수 있음. 다시 보내기로 흡수하고, 한 박자에 센서 하나만 읽음 |
| HC-SR04 `pulseIn` | 기본 시간 제한 1초 | 10ms로 지정 (거리 약 171cm까지. 에어샤워실 안쪽 빈 거리는 약 18.4cm) |

## 11. 파트 코드가 지킬 것

- 읽기: 내 센서 값을 `tel`의 내 묶음에 넣어요.
- 적용: 내 키(`air.*`, `th.*`)의 `set`과 `sp`를 받아 출력에 반영하고, 안 되면 이유와 함께 거절해요.
- 한계: 내 부품의 안전 한계를 메가 코드에 넣어요. 내 부품만 끄면 되는 일은 그 부품만 끄고, 모형 전체가 위험할 때만 비상 정지를 요청해요.
- 막지 않기: `delay`를 쓰지 않고 오래 걸리는 일은 나눠서 해요.

함수 모양과 시간 규칙은 [`firmware/main/README.md`](../firmware/main/README.md)에 있어요.

## 12. 코드에 아직 없는 것

모두 정했고 코드는 아직이에요. 코드를 고치면 줄을 지워요. 표에 없는 것은 코드에 있고 컴퓨터에서 [시험](verify.md)했어요.

| 설계 | 지금 코드 | 고칠 곳 |
|---|---|---|
| 차압과 먼지 재기, P12 Pro ×2 돌리기(정지에도 정한 출력), 리턴 플랩으로 차압 맞추기([규칙](../parts/air-clean/return-flap.md#1-하는-일)) | 켜는 순서와 준비됨 판단(`ready`)은 있음. 거기 들어오는 회전수, 차압, 먼지는 **가짜 값**(`mock_air.cpp`) | 공기 코드. 잰 값을 `ready_fans()`와 `ready_feed()`로 넘기고, `air_safe()`에서 P12 Pro ×2를 끄지 않음 |
| 제습, 재가열 세기 정하기, 가습실 팬과 문(D30)으로 습도 맞추기, 누수일 때 그 팬을 끄고 문을 닫기 | 끄는 기준과 30% 제한(`kit_guard`), S1과 S2 바꿔 쓰기(`env_ref`), 누수 감지(`leak`)는 있음. 얼마나 켤지 정하는 부분이 없고 **가짜 값**(`mock_th.cpp`)을 보냄 | 온습도 코드. `env_get()`으로 읽고 `kit_request()`로 요청하고 `leak_wet()`을 봄 |
| 메가 센서 S2~S9 읽기 | 가짜 값. S10, S13, S14, S15는 읽고, S11과 S12는 온습도 코드가 들어오면 `kit_guard`가 읽음 | 공기와 온습도 코드 |
| 워치독 켜기 | 있지만 꺼 둠 (`USE_WATCHDOG 0`). `kit_guard`를 쓰려면 꼭 켜야 해서, 안 켜면 컴파일이 멈춤. [시험](../firmware/main/README.md#11-워치독-시험) 뒤 켬 | `config.h` |
| RFID 카드 처리 서비스 | 없음. 화면 버튼으로만 `enter`, `exit` | 파이 `access` 서비스 (새로 만듦) |

경보 설정 상태는 [`process-basis.md` 2장](process-basis.md#2-경보-두-단계)에 있어요.

## 관련 문서

- 운전 모드, 정지, 경보, 화면: [`control-system.md`](control-system.md)
- 메가 코드 구조: [`firmware/main/README.md`](../firmware/main/README.md)
- 시험 벡터와 돌려 보기: [`verify.md`](verify.md)
