# 💨 에어샤워실 설계

> 🎯 청정 구역에 들어가기 전 먼지를 털어 내고, 출입을 기록하는 모듈 · 👤 박지원 · 🌿 `part/integration` · 상태 🧭 계획 (2026-12-16 · 출입 순서 v0.2 💡)

## 1. 위치 — D 구역 (14 × 26 × 30cm)

```mermaid
flowchart LR
  OUT["🚶 외부"] -->|"🪪 RFID"| D1["🚪 바깥문<br/>서보 D29 · 직접 여닫음"]
  D1 --> SH["💨 에어샤워실<br/>분사 · 격자 바닥 · 초음파"]
  SH --> D2["🚪 안쪽 자동문<br/>서보 D28"]
  D2 --> B["✨ B 청정 구역<br/>양압 +10~15Pa"]

  classDef mine fill:#EEEDFE,stroke:#534AB7,color:#3C3489
  classDef air fill:#E6F1FB,stroke:#185FA5,color:#0C447C
  class D1,SH,D2 mine
  class B air
```

## 2. 구성

| 부품 | 역할 | 연결 | 상태 |
|---|---|---|---|
| RFID RC522 + 카드 · 키태그 | 출입 인증 · 기록 | Pi SPI · 3.3V | ✅ 보유 · 🔨 시험 예정 |
| 서보 · 바깥문 (문을 직접 여닫음 · 12/16 확인) | 외부 ↔ 에어샤워실 | Mega D29 | ✅ |
| 서보 · 안쪽 자동문 | 에어샤워실 ↔ 청정 구역 | Mega D28 | ✅ |
| HC-SR04 초음파 | 안에 사람(모형)이 있는지 | Mega D34 · D35 | ✅ 보유 |
| P12 Pro #3 분사 팬 | 위에서 아래로 바람 | Mega D12 · 회전수 D2 | 💡 담당 정리 필요 (결정 13 · 26) |
| 격자 바닥 | 떨어진 먼지가 아래로 | 구조 | 🧭 우드락 단계에서 |
| 📷 OV5647 #1 | 출입 장면 관제 영상 (사람 감지는 외부 HQ 카메라 → [`vision.md`](vision.md)) | 관제 Pi CSI · 리본 길이 확인 필요 (결정 34 💡) | ✅ 동작 확인 (12/04) |

> 문 상태는 서보 각도로 판단하고, 안 되면 도어 센서를 산다 (결정 23 · 26)

> 🧭 전시 모드 💡: 실제 사람은 모형 에어샤워실에 들어갈 수 없어서, 바닥 매트의 D 칸 진입을 비전이 감지해 "진입 감지"(초음파) 대신 보내요 · 메가가 최종 판단 → [`vision.md`](vision.md) 7장

## 3. 출입 순서 💡 v0.2

> 메가 단계 이름 · 시간 · 이벤트 → [`interface.md`](interface.md) 6장 · 카드 처리 → 파이 `access` · 순서 실행 · 안전 → 메가

| 누가 | 하는 일 |
|---|---|
| 🖥 파이 `access` | 카드 확인 → 카드가 **밖**이면 `enter`, **안**이면 `exit` 명령 · `seq_done`을 받은 뒤에만 카드의 안/밖을 바꿈 |
| 🎛 메가 `sh` | 문 · 분사 순서 실행 · 시간 초과 · 두 문 동시 열림 금지 (최종 판단) |
| 🌐 관제 화면 | 운영자 "나가기" 버튼 (카드를 잃었을 때 예비) · 단계와 남은 시간 표시 |

### 들어갈 때 (`enter`)

```mermaid
stateDiagram-v2
  state "대기 · 두 문 닫힘" as IDLE
  state "카드 확인 (파이)" as AUTH
  state "바깥문 열림 · 진입 기다림" as OPEN1
  state "바깥문 닫힘" as CLOSE1
  state "분사" as BLOW
  state "안쪽 문 열림 · 통과 기다림" as OPEN2
  state "안쪽 문 닫힘" as CLOSE2

  [*] --> IDLE
  IDLE --> AUTH: RFID 태그 (카드가 밖)
  AUTH --> IDLE: 등록 안 된 카드 · 순서 중 · 수동 · 비상 정지
  AUTH --> OPEN1: enter
  OPEN1 --> CLOSE1: 초음파 감지
  OPEN1 --> IDLE: 시간 초과 · 문 닫음
  CLOSE1 --> BLOW
  BLOW --> OPEN2: 분사 끝
  OPEN2 --> CLOSE2: 통과 (감지 없음 1초) · 시간 초과
  CLOSE2 --> IDLE: seq_done → 카드 = 안
```

### 나갈 때 (`exit` · 분사 없음)

```mermaid
stateDiagram-v2
  state "대기 · 두 문 닫힘" as IDLE
  state "카드 확인 (파이)" as AUTH
  state "안쪽 문 열림 · 진입 기다림" as OPEN2
  state "안쪽 문 닫힘" as CLOSE2
  state "바깥문 열림 · 나감 기다림" as OPEN1
  state "바깥문 닫힘" as CLOSE1

  [*] --> IDLE
  IDLE --> AUTH: 안에 있는 카드를 다시 태그 · 화면 버튼
  AUTH --> OPEN2: exit
  OPEN2 --> CLOSE2: 초음파 감지
  OPEN2 --> IDLE: 시간 초과 · 문 닫음
  CLOSE2 --> OPEN1
  OPEN1 --> CLOSE1: 나감 (감지 없음 1초) · 시간 초과
  CLOSE1 --> IDLE: seq_done → 카드 = 밖
```

| 규칙 | 이유 |
|---|---|
| ⛔ 두 문은 절대 동시에 열리지 않음 | 청정 구역 차압이 무너짐 · 순서 코드와 안전 감시가 두 번 확인 · 메가가 최종 판단 |
| 나갈 때는 분사하지 않음 | 결정 26 💡 |
| 분사 시간 · 바람 세기는 클린룸 공정 규칙을 조사한 뒤 결정 | 결정 26 💡 · 지금은 `sh.blow_s` 기본 10초 (가정) |
| 카드는 안/밖을 기억 (출입 통제의 안티패스백과 같은 방식) | 같은 카드로 두 번 들어가기 막기 · 안에 있는 사람 수 = 안에 있는 카드 수 |
| 시간 초과 · 비상 정지면 카드 안/밖을 바꾸지 않음 | 실제로 지나갔는지 모름 → 운영자가 화면에서 고침 (기록 남김) |
| 모든 단계는 관제 이벤트로 기록 | 출입 – 오염 추적 ([`control-system.md`](control-system.md) 확장 C) |

## 4. 시험 순서

| 순서 | 시험 | 확인할 숫자 | 관문 |
|---|---|---|---|
| 1 | RFID: 파이 SPI 켜기 → 카드 UID 읽기 | 읽기 거리 (cm) · 성공률 | 지금 |
| 2 | 서보: 문 열림 · 닫힘 각도 | 각도 (°) · 걸리는 시간 (s) | 지금 |
| 3 | 초음파: 에어샤워실 안 감지 거리 | 거리 (cm) · 잘못 감지 횟수 | 지금 |
| 4 | 순서 전체를 메가에서 · 관제 화면에 표시 (가짜 메가로 먼저 → [`interface.md`](interface.md) 시험 벡터) | 한 번 통과 시간 (s) · 들어갈 때 · 나갈 때 | G3 |
| 5 | 청정 구역에 붙여서 문 열림 때 차압 변화 (임건우와 함께) | 떨어진 차압 (Pa) · 회복 시간 (s) | G3 |

## 5. 함께 정할 것

| 무엇 | 누구와 | 언제 |
|---|---|---|
| 분사 팬 담당: (A) integration이 팬까지 · (B) 공기 파트가 팬 제어, integration은 분사 신호만 | 🌬 임건우 | 다음 정기 회의 |
| 분사 시간 · 바람 세기 | 🌬 임건우 | 공정 규칙 조사 뒤 |
| 에어샤워실 ↔ 청정 구역 사이 기밀 · 문 크기 | 🌬 임건우 | 우드락 실측 때 |

## 🔗 관련

- 파트 메인 → [`README.md`](README.md) · 핀 → [`hardware/pinmap.md`](../../hardware/pinmap.md) · 3D 배치 → [3D 설계 도구](https://newvvi.github.io/2026_27_CLEANROOM-ENV-CONTROL/3d/cleanroom_3d_editor.html)
