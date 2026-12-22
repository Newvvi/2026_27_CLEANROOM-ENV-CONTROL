# 🔌 메가 ↔ 파이 메시지 형식

> 🎯 메가와 파이가 주고받는 말의 규칙 · 👤 박지원 (값 이름은 각 파트) · 🌿 `part/integration` · 상태 💡 **초안 v0.2 (2026-12-16) · 출입 순서 6장만 v0.3 (2026-12-22 · 결정 46) — 회의에서 확정 전**

## 0. v0.1 → v0.2 바뀐 점

| 바뀐 것 | 왜 |
|---|---|
| 파이 → 메가 줄에서 `"t":"cmd"`를 빼고 `op`만 · 키를 짧게 (`target` → `k` · `value` → `v`) | 메가 수신 버퍼가 64바이트(실제로 담기는 건 63)라 한 줄을 **56바이트 이하**로 (10장) |
| `tel`을 묶음마다 한 줄씩 (`src`: `air` · `th` · `sh`) | 한 줄이 길면 보내는 동안 메가 루프가 멈춰요 · 파트마다 따로 시험 가능 |
| `hello` 추가 (켜질 때 한 번 · 펌웨어 · 형식 버전) | 파이가 메가 재시작과 버전 차이를 알 수 있게 (9장) |
| `enter` · `exit` 명령 추가 | RFID는 파이, 문은 메가 → 자동 모드에서 출입 순서를 시작할 명령이 없었어요 |
| 같은 `id`가 다시 오면 실행하지 않고 `ack`만 | `ack`만 잃어버렸을 때 명령이 두 번 실행되는 것을 막아요 |
| 길이 · 간격 · 시간 제한 · `sh` 값 이름 · `evt` 이름 · 거절 이유 목록 | 메가 코드와 파이 코드를 같은 규칙으로 만들기 위해 |

> 시험 벡터 52개(정상 · 깨진 줄 · 너무 긴 줄 · 같은 `id` · 연결 끊김 · 출입 순서 · 비상 정지)는 [`pi/common/protocol_vectors.json`](../../pi/common/protocol_vectors.json) 하나로 두고, 가짜 메가와 실제 메가를 같은 벡터로 시험해요.

### 🆕 출입 순서 v0.3에서 바뀌는 점 💡 (12/22 · 결정 46)

> ⚠️ 메가 코드(`sh.cpp`)와 시험 벡터 52개는 **아직 v0.2**예요. 회의에서 정하면 코드 · 벡터 · 이 문서를 함께 맞춰요. 줄 모양은 그대로라 `proto`는 2예요.

| 바뀐 것 | 왜 |
|---|---|
| `phase`에 `drain` · `drain_close` · `fault` · `fault_close` 추가 | 안에 사람이 남거나 초음파가 고장 나도 가두지 않고 바깥문을 열어 둠 |
| 문이 닫힌 뒤마다 `occ`를 다시 확인 | 문이 닫히는 동안 도로 나가거나 되돌아오는 경우 |
| 순서 중 온 `exit` 한 건은 기억 (`ack`에 `"q":true`) | 안에 있는 사람의 요청이 사라지지 않게 |
| `op` `clear` 추가 (운영자 "비었음 확인") | 초음파가 고장일 때 사람이 눈으로 확인 |
| `sp` 키 `sh.ilk_s` · `sh.purge_s` 추가 | 문 사이 쉼 · 분사 뒤 쉼 |
| 60초마다 빈 방 거리를 다시 재는 것 뺌 | 가만히 선 사람을 빈 방으로 배움 |

## 1. 한눈에

```mermaid
flowchart LR
  M["🎛 메가"] -->|"hello · 켜질 때<br/>hb · 1초마다 상태<br/>tel · 1초마다 묶음별 측정값<br/>evt · 일이 생겼을 때<br/>ack · 명령 결과"| P["🖥 파이 collector"]
  P -->|"ping · 1초마다<br/>명령 op · id 붙여서"| M
```

| 항목 | 값 (제안) |
|---|---|
| 연결 | USB 시리얼 · 115200bps · 8N1 |
| 형식 | 한 줄에 JSON 하나 · 줄 끝 `\n` · ASCII만 (메가는 `\r`을 무시) |
| 시각 | 메가는 켜진 뒤 시간(`ms`)만 · 실제 시각은 파이가 받을 때 붙여요 |
| 버전 | `proto: 2` (이 문서) |

## 2. 메가 → 파이

| `t` | 언제 | 예시 | 최대 |
|---|---|---|---|
| `hello` | 켜질 때 한 번 (`setup` 끝) | `{"t":"hello","fw":"0.1.0","proto":2}` | 64바이트 |
| `hb` | 1초마다 | `{"t":"hb","ms":121000,"mode":"auto","loop":2,"lmax":31,"ram":2210}` | 96바이트 |
| `tel` | 1초마다 · 묶음마다 한 줄 · 박자를 나눠서 | `{"t":"tel","ms":121500,"src":"sh","v":{"door_out":"closed","door_in":"closed","dist_cm":27.5,"occ":false,"blow":false,"phase":"idle","left_s":0}}` | 200바이트 |
| `evt` | 일이 생겼을 때 | `{"t":"evt","ms":121340,"src":"sh","name":"door_out_open"}` | 128바이트 |
| `ack` | 명령을 받은 뒤 | `{"t":"ack","id":17,"ok":true}` · `{"t":"ack","id":18,"ok":false,"why":"interlock"}` | 72바이트 (가장 긴 ack: id 9999 · 이유 12자 · `"dup":true` = 65바이트) |

- `hb`: `mode` (`auto` · `manual` · `estop`) · `loop` 지난 1초 평균 루프 시간(ms) · `lmax` 최대 루프 시간(ms) · `ram` 남은 SRAM(바이트)
- `evt`에는 필요하면 `why`(짧은 이유)와 `v`(값)를 붙여요
- 같은 `id`가 다시 와서 실행하지 않고 보낸 `ack`에는 `"dup":true` (비상 정지 `estop`만 예외: 같은 `id`여도 다시 실행)

`tel` 묶음 — **묶음 안의 값 이름과 단위는 각 파트가 정해요.**

| `src` | 파트 | 들어갈 값 (예) | 보내는 때 (1초 안에서 · 제안) |
|---|---|---|---|
| — | 🧩 integration | `hb` | +0.0초 |
| `air` | 🌬 air-clean | 차압 · 팬 % · 회전수 · 먼지 · 가스 | +0.1초 |
| `th` | 🌡 temp-humid | 구역별 온도 · 습도 · 펠티어 출력 · 가습 · NTC | +0.3초 |
| `sh` | 🧩 integration | 5장 | +0.5초 |

## 3. 파이 → 메가 — 한 줄 56바이트 이하

| `op` | 뜻 | 예시 | 되는 모드 |
|---|---|---|---|
| `ping` | 살아 있음 (1초마다 · `id` · `ack` 없음) | `{"op":"ping"}` | 모두 |
| `mode` | 모드 바꾸기 (`auto` · `manual`) | `{"id":12,"op":"mode","v":"manual"}` | 비상 정지가 아닐 때 |
| `sp` | 목표값 바꾸기 | `{"id":13,"op":"sp","k":"th.rh","v":50}` | 자동 · 수동 |
| `set` | 출력 직접 조작 | `{"id":14,"op":"set","k":"sh.door_in","v":1}` | 수동만 |
| `estop` | 비상 정지 | `{"id":15,"op":"estop"}` | 모두 |
| `reset` | 비상 정지 뒤 다시 시작 → 자동 | `{"id":16,"op":"reset"}` | 비상 정지만 |
| `enter` | 들어가는 순서 시작 (파이가 카드를 확인한 뒤) | `{"id":17,"op":"enter"}` | 자동만 |
| `exit` | 나가는 순서 시작 (나가기 RFID #2 · #1에 안 카드를 다시 찍음 · 화면 버튼) | `{"id":18,"op":"exit"}` | 자동만 |
| `clear` 💡 v0.3 | 운영자가 에어샤워실이 비었음을 눈으로 확인 | `{"id":19,"op":"clear"}` | `fault`일 때만 |

- `k`는 `<묶음>.<이름>` · **12자 이하** (예: `th.rh` · `sh.door_in` · `air.fan_pct`)
- `v`는 숫자(6자 이하 · 켜기/끄기는 1/0) 또는 짧은 글자(`mode`만)
- `id`는 1~9999 · 파이가 1씩 올려요 (collector는 시작할 때 무작위 값에서 시작 → 재시작 뒤 같은 `id`를 피함)
- 가장 긴 줄: `{"id":9999,"op":"set","k":"xxxxxxxxxxxx","v":-100.5}` = 52바이트 + 줄 끝 = 53바이트

## 4. 규칙 (숫자는 제안)

| 규칙 | 값 |
|---|---|
| 한 줄 길이 | 파이 → 메가 56바이트 이하 (줄 끝 포함) · 메가 → 파이 200바이트 이하 |
| 보내는 간격 | 파이는 0.1초에 한 줄까지 · 명령은 한 번에 하나 (`ack`를 받거나 포기한 뒤 다음) |
| `ack` 기다리기 | 1초 안에 없으면 같은 `id`로 다시 · 최대 2번 → 그래도 없으면 화면에 "응답 없음" |
| 같은 `id` | 메가는 최근 8개 `id`와 결과를 기억 → 같은 `id`가 오면 실행하지 않고 같은 `ack` + `"dup":true` · 단 `estop`은 안전을 위해 다시 실행하고 같은 `ack` + `"dup":true` |
| 연결 확인 | 메가: 파이 줄(`ping` · 명령)이 3초 동안 없으면 `link_lost` → 수동이면 자동으로 · 파이: 메가 줄이 3초 동안 없으면 화면 "오프라인" |
| 수동 시간 제한 | 마지막 수동 명령 뒤 10분 → 자동 복귀 (`to_auto` · `why: timeout`) |
| 출입 순서 중 | 순서가 도는 동안 `mode manual` · 두 번째 `enter`는 `busy`로 거절 · `exit`는 한 건을 기억(`ack` `ok:true` · `"q":true`)했다가 다음 `enter`보다 먼저 · 두 번째 `exit`부터 `busy` (💡 v0.3 · v0.2는 `exit`도 `busy`) |
| 모르는 · 깨진 줄 | 실행하지 않아요 · `id`가 있으면 `ack` `ok:false` (`unknown_op` 등) · `id`를 읽을 수 없으면 `evt` `comm` `bad_line` (+ `why`) · 빈 줄은 무시 · `ping`은 `id`가 있어도 `ack` 없음 |
| 값 | 숫자는 소수 2자리까지 · 센서 오류는 `null` (JSON에는 NaN이 없음) · 참/거짓 필드(`ok` · `dup` · `occ` · `blow`)는 `true`/`false` · 출력 켜기/끄기 값은 1/0 |

## 5. `sh` 묶음 — 🧩 integration

| 이름 | 값 | 뜻 |
|---|---|---|
| `door_out` | `closed` · `open` · `moving` | 바깥문 (D29 · 서보가 문을 직접 여닫음 · 12/16 확인) — 명령한 각도 + 움직이는 시간으로 판단 (결정 26) |
| `door_in` | 〃 | 안쪽 문 (D28) |
| `dist_cm` | 숫자 · `null` | 초음파 거리 (중앙값 · 에코가 없으면 `null`) |
| `occ` | `true` · `false` | 에어샤워실 안에 사람(모형)이 있음 · 거리가 `null`이면 `true` (모르면 있음 · 💡 v0.3) · 문이 움직이는 동안은 새로 판단하지 않음 |
| `blow` | `true` · `false` | 분사 요청 중 (팬을 누가 돌릴지는 결정 13 · 26 → 신호로만 나눠 둠) |
| `phase` | 6장 | 출입 순서 단계 |
| `left_s` | 숫자 | 지금 단계의 남은 시간(초 · 없으면 0) |

`sh` 목표값 (`sp`로 바꿈 · 기본값은 가정 · 시험 뒤 고침):

| `k` | 기본 | 범위 | 뜻 · 근거 |
|---|---|---|---|
| `sh.blow_s` | 10 | 3~60 | 분사 시간(초) · 결정 26 조사 뒤 정함 (가정) |
| `sh.wait_s` | 20 | 5~120 | 문을 연 뒤 들어오기를 기다리는 시간(초) (가정) |
| `sh.purge_s` 💡 | 3 | 0~30 | 분사 뒤 쉬는 시간(초) · 제조사 자료 2 ~ 4초 |
| `sh.ilk_s` 💡 | 1.5 | 0.5~10 | 한 문이 닫힌 뒤 다른 문까지(초) · 차압 회복을 보고 정함 |
| `sh.leave_s` | 30 | 5~120 | 다음 문을 연 뒤 나가기를 기다리는 시간(초) (가정) |
| `sh.occ_cm` | 5 | 2~20 | 빈 상태 거리보다 이만큼 가까우면 `occ` (가정 · 초음파 시험 뒤) |

수동 모드 `set` 키: `sh.door_out` · `sh.door_in` (1 열기 · 0 닫기 · 두 문 동시 열림은 `interlock`) · `sh.blow` (1 · 0)

## 6. 출입 순서 — `phase` 💡 v0.3

> 사람이 보는 설명 · 그림 · LED 색 → [`air-shower.md`](air-shower.md) 3장 · 꼬임 검사 → [`pi/tools/airlock_check.py`](../../pi/tools/airlock_check.py) (v0.3 문제 0개 · 추상 모델)

들어갈 때 (`enter`):

```mermaid
stateDiagram-v2
  state "idle · 두 문 닫힘 · 빈 방" as IDLE
  state "in_open1 · 바깥문 열고 기다림" as O1
  state "in_close1 · 바깥문 닫고 확인" as C1
  state "in_blow · 분사 + 퍼지" as BL
  state "in_open2 · 안쪽 문 열고 기다림" as O2
  state "in_close2 · 안쪽 문 닫고 확인" as C2
  state "drain · 바깥문만 열어 둠" as DR
  state "drain_close · 바깥문 닫고 확인" as DC

  [*] --> IDLE
  IDLE --> O1: enter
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

나갈 때 (`exit` · 분사 없음 · 결정 26):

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
| 켜질 때 · `reset` 뒤 | 항상 | 두 문을 하나씩 닫고 확인 → 비었으면 `idle` · 있으면 `drain` |
| `fault` | `dist_cm`이 계속 `null` | 안쪽 문을 먼저 닫음 → 바깥문을 열어 둠 · 새 `enter` · `exit` 거절(`sensor`) · 운영자 `clear`를 받아야 `fault_close` |
| `fault_close` | `clear` 뒤 | 바깥문을 닫고 다시 확인 → 초음파가 정상이고 비었으면 `idle` · 아니면 다시 `fault` · `drain` |

| 규칙 | 뜻 |
|---|---|
| ⛔ 두 문은 동시에 열리지 않음 | 순서 코드와 안전 감시가 두 번 확인 (메가가 최종 판단) |
| "닫힘"은 움직이는 시간이 끝난 뒤 | 서보는 실제 위치를 못 읽어요 → 각도 명령 + 시간 (결정 26) · 걸림은 시험으로 확인 |
| 시간 초과 | 문을 닫고 **비었을 때만** `idle`로 · 사람이 있으면 바깥문을 열어 둠 (가두지 않음) · 파이는 카드 안/밖 상태를 바꾸지 않음 |
| 문 사이 쉼 | "닫힘" 확인 뒤 `ilk_s`를 쉬고 다른 문 (각 `close` 단계에 포함) |
| 새 `exit` | 순서 중이면 한 건 기억 → `idle`이 되면 먼저 실행 |
| 비상 정지 | 분사 끔 · 순서 중단(`seq_abort`) · 서보 힘을 풀어 문을 손으로 움직일 수 있게 · `reset` 뒤 두 문을 하나씩 닫힘으로 |
| 카드 안/밖 | 파이 `access`가 카드마다 기억 → 밖이면 `enter`, 안이면 `exit` · `seq_done`을 받아야 바꿈 (12/16 결정 · 화면 버튼은 예비) |

## 7. 이벤트 이름 — `evt`

| `src` | `name` | 언제 |
|---|---|---|
| `comm` | `bad_line` | `ack`를 보낼 수 없는 줄 (`why`: `parse` 깨짐 · `too_long` 너무 긺 · `missing` `id`(1~9999)나 `op`가 없음) |
| `comm` | `link_lost` · `link_ok` | 파이 줄이 3초 동안 없음 · 다시 들어옴 |
| `mode` | `to_auto` · `to_manual` · `to_estop` | 모드가 바뀜 (`why`: `cmd` · `timeout` · `link` · `trip` · `reset`) |
| `safety` | `trip` | 모듈이 위험을 알림 → 비상 정지 (`why`: 모듈의 이유) |
| `sh` | `enter_start` · `exit_start` | 출입 순서 시작 |
| `sh` | `detected` · `left` | 에어샤워실 안 감지 · 나감 |
| `sh` | `door_out_open` · `door_out_closed` · `door_in_open` · `door_in_closed` | 문 상태가 바뀜 (움직임이 끝난 뒤) |
| `sh` | `blow_start` · `blow_end` | 분사 |
| `sh` | `seq_done` · `seq_timeout` · `seq_abort` | 순서 끝 · 시간 초과 · 중단 |
| `sh` | `drain_start` · `sensor_fault` · `sensor_ok` 💡 v0.3 | 바깥문만 열어 내보내기 시작 · 초음파 고장 · 다시 정상 |
| `servo` | `queue_full` | 서보 줄이 넘침 (진단용) |

## 8. 거절 이유 — `ack`의 `why`

| `why` | 뜻 |
|---|---|
| `bad_mode` | 지금 모드에서 안 됨 (예: 자동에서 `set` · 수동에서 `enter`) |
| `estop` | 비상 정지 중 (`reset`만 돼요) |
| `busy` | 출입 순서가 도는 중 (기억한 `exit`가 이미 있을 때 포함) |
| `sensor` 💡 v0.3 | 초음파 고장 → 비었는지 몰라서 새로 시작하지 않음 |
| `interlock` | 두 문이 동시에 열리게 됨 |
| `range` | 범위 밖 값 |
| `unknown_k` | 모르는 키 |
| `unknown_op` | 모르는 명령 |
| `not_ready` | 위험 원인이 남아 있어 `reset` 거절 |
| 모듈 이유 | 각 파트가 정함 · 12자 이하 (예: `kit_fan_off`) |

## 9. 메가 리셋 · 시각 주의

| 사실 | 영향 | 대응 |
|---|---|---|
| 파이가 USB 시리얼 포트를 열면 메가가 리셋돼요 (아두이노 자동 리셋) | collector를 다시 시작하면 메가도 처음부터 | 메가는 켜질 때 안전 상태(문 닫힘 · 출력 끔) → `hello` · 파이는 `hello`를 받은 뒤 명령 · 포트는 계속 열어 둠 · 전시 때 자동 리셋을 끌지는 (확인 필요) |
| 메가 전원은 파이 USB ([`power.md`](../../hardware/power.md) 7번) | 파이 전원이 끊기면 메가도 꺼져요 | "파이가 멈춰도 메가는 자동 운전 계속"은 파이 프로그램만 멈췄을 때 맞아요 |
| `ms`는 메가가 켜진 뒤 시간 | 리셋되면 0부터 | 파이는 `hello`가 오거나 `ms`가 줄면 "메가 재시작" 이벤트 |
| 파이 4에는 시계(RTC)가 없고 전시장에는 인터넷이 없음 | 껐다 켜면 파이 시각이 틀려요 | 운영 노트북으로 관제 화면에 로그인하면(운영자 · 엔지니어) 그 시각으로 맞춤 (12/16 결정 → [`control-system.md`](control-system.md)) |

## 10. 시간 예산 (계산 · 메가에서 실측 필요)

| 항목 | 계산 | 규칙 |
|---|---|---|
| 115200bps · 8N1 | 1ms에 약 11.5바이트 | — |
| 메가 수신 버퍼 | 64바이트 (실제로 담기는 건 63) | 파이 → 메가 한 줄 56바이트 이하 · 0.1초에 한 줄 → 메가 루프가 50ms 넘게 멈추지 않으면 넘치지 않아요 |
| 메가 송신 버퍼 | 64바이트 | 200바이트 한 줄은 `Serial.print`에서 약 12ms 기다림 → 묶음을 다른 때에 보냄 (2장) |
| DHT 라이브러리 | 읽는 동안 약 4~5ms 인터럽트를 끄는 경우가 많음 (확인 필요) | 그 사이 들어온 글자는 깨질 수 있음 → 재전송으로 흡수 · 한 박자에 센서 하나 |
| HC-SR04 `pulseIn` | 기본 시간 제한 1초 | 10ms 이하로 지정 (에어샤워실 높이 30cm면 충분) |

## 11. 각 파트 모듈이 지킬 것

| 약속 | 뜻 |
|---|---|
| 📥 읽기 | 내 센서 값을 `tel`의 내 묶음으로 채워 줌 |
| 📤 적용 | 내 키(`air.*` · `th.*`)의 `set` · `sp`를 받아 구동부에 반영 · 안 되면 이유(`why`)와 함께 거절 |
| 🛡 한계 | 내 부품의 안전 한계를 메가 코드에 넣고, 위험하면 비상 정지를 요청 |
| ⏱ 막지 않기 | `delay` 쓰지 않기 · 한 번에 오래 걸리는 일은 나눠서 → 함수 모양 · 시간 규칙은 [`mega-framework.md`](mega-framework.md) 💡 |

> 모듈 모양(함수 이름)은 1차 측정 뒤 [`firmware/main/`](../../firmware/main)에서 함께 정해요. 지금은 💡 초안과 integration 모듈로만 검증해요.

## 🔗 관련

- 관제 설계 → [`control-system.md`](control-system.md) · 메가 본 코드 틀 → [`mega-framework.md`](mega-framework.md) · 에어샤워 → [`air-shower.md`](air-shower.md) · 파트 메인 → [`README.md`](README.md)
- 결정 로그에 💡로 올린 뒤 회의에서 ✅
