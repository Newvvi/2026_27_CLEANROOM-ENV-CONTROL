# 🖥 관제 프로그램 설계

> 🎯 클린룸 전체를 보고 · 기록하고 · 사이트에서 명령하는 프로그램 · 👤 박지원 · 🌿 `part/integration` · 상태 🧭 계획 (2026-12-16) · 🔨 S1 진행 중 (2026-12-17)

> 🏭 현업 관제(FMCS · SCADA · HMI) 방식을 우리 규모로 옮긴 안 → [`control-architecture.md`](control-architecture.md) · 메시지 형식 v0.2 → [`interface.md`](interface.md) · 메가 본 코드 틀 → [`mega-framework.md`](mega-framework.md)

## 1. 원칙 — 제어는 메가, 판단 · 기록 · 화면은 파이

실제 반도체 클린룸의 설비 관제도 두 층이에요. 현장 제어기(**PLC**)가 장비를 직접 움직이고, 관제 프로그램(**SCADA**)이 보고 명령해요. 우리는 **메가 = PLC**, **파이 + 사이트 = SCADA**예요.

| 층 | 하는 일 | 멈추면? |
|---|---|---|
| 🎛 메가 | 0.1초마다 센서 읽기 · 자동 제어 · 안전 규칙 최종 판단 | 시스템 정지 → 모든 구동부 안전 상태 |
| 🖥 파이 | 기록 · 경보 · 사이트 · 명령 전달 | **메가는 자동 운전을 계속해요** |
| 🌐 브라우저 | 보기 · 명령 버튼 | 다른 화면으로 다시 접속하면 돼요 |

## 2. 구조

```mermaid
flowchart TB
  subgraph CLIENT["🌐 보는 곳"]
    LAP["💻 노트북"]
    PHONE["📱 휴대폰 · QR"]
  end

  subgraph PI["🖥 라즈베리파이 4 · 서비스"]
    WEB["web<br/>FastAPI · 화면 · API · WebSocket"]
    COL["collector<br/>시리얼 다리 · 기록 · 경보"]
    ACC["access<br/>RFID 출입"]
    CAM["camera<br/>실시간 영상"]
    DB[("SQLite")]
    BUS{{"MQTT · 서비스 사이 연결"}}
  end

  MEGA["🎛 아두이노 메가"]
  VPI["👁 비전 Pi<br/>vision · 외부 HQ 카메라 🧭"]

  LAP <--> WEB
  PHONE <--> WEB
  WEB <--> BUS
  COL <--> BUS
  ACC --> BUS
  CAM --> WEB
  VPI -.->|"MQTT"| BUS
  COL --> DB
  WEB --> DB
  COL <-->|"USB 시리얼"| MEGA
```

| 서비스 | 폴더 | 하는 일 |
|---|---|---|
| `collector` | [`pi/collector/`](../../pi/collector) | 메가와 시리얼로 대화 · 1초마다 기록 · 경보 검사 · 명령 전달 |
| `web` | [`pi/dashboard/`](../../pi/dashboard) | 사이트 화면 · API · WebSocket으로 실시간 값 밀어주기 · 권한 |
| `access` | [`pi/access/`](../../pi/access) | RFID 카드 읽기 → 출입 이벤트 |
| `camera` | [`pi/camera/`](../../pi/camera) | OV5647 실시간 영상 |
| `vision` | [`pi/vision/`](../../pi/vision) | 🧭 비전 Pi에서 외부 HQ 카메라로 사람 감지 · 바닥 위치 → MQTT `vision/*` → [`vision.md`](vision.md) |

> 서비스를 나누면 하나가 멈춰도 나머지는 계속 돌아요. 처음에는 `collector` + `web` 둘로 시작하고, MQTT는 출입 · 카메라 · 비전을 붙일 때 넣어요.

## 3. 기술 구성 🧭

| 역할 | 기술 | 고른 이유 |
|---|---|---|
| 서버 | Python · **FastAPI** · uvicorn | WebSocket 기본 지원 · API 설명서 자동 생성 (`/docs`) · Flask와 비슷한 문법 |
| 메가 연결 | `pyserial` · JSON 한 줄 | 사람이 읽을 수 있어 디버깅이 쉬움 → [`interface.md`](interface.md) |
| 서비스 사이 | **MQTT** (mosquitto) | 음성 프로젝트에서 사용 경험 · 출입 · 카메라 · AI를 독립 프로그램으로 · 💡 개발 · 시험은 같은 토픽 이름을 쓰는 프로그램 안 버스(LocalBus)로 시작 → MQTT로 바꿔도 서비스 코드는 그대로 |
| 저장 | **SQLite** + CSV 내보내기 | 파일 하나 · 1초 1줄 = 하루 86,400줄 |
| 화면 | HTML · CSS · JS + uPlot 또는 Chart.js | 가볍게 시작 → 커지면 Svelte · Vue |
| 3D 관제 | **three.js** | 기존 [3D 설계 도구](../../docs/3d)가 three.js → 모델 재사용 |
| 카메라 | picamera2 · MJPEG | 브라우저 `<img>` 하나로 실시간 영상 |
| 사람 감지 🧭 | ONNX Runtime · RC카 B 모델(320×240) · OpenCV(ArUco · 호모그래피) | RC카 프로젝트에서 Pi 4 p50 58.6 ms/장 실측 · 코드 재사용 → [`vision.md`](vision.md) |
| 운영 | systemd 자동 시작 · 사전 점검 스크립트 | 전원만 켜면 시작 · 시연 전 3분 점검 |
| 접속 | 파이 와이파이 핫스팟 · `http://10.42.0.1:8080` (`pi/deploy/hotspot.md`) | 전시장 인터넷 없이 · 외부 라이브러리도 파이에 저장 |
| 시각 💡 | 접속한 노트북 · 휴대폰의 브라우저 시각으로 파이 시계를 맞춤 · 원래 기록 시각은 덮어쓰지 않음 | 파이에 RTC 없음 · 전시장 인터넷 없음 (결정 37) |

## 4. 양방향 — 값은 위로, 명령은 아래로

```mermaid
sequenceDiagram
  autonumber
  participant B as 🌐 브라우저
  participant W as 🖥 web
  participant C as 🖥 collector
  participant M as 🎛 메가

  loop 1초마다
    M->>C: 측정값 한 줄 (tel)
    C->>C: 기록 · 경보 검사
    C->>W: 새 값
    W-->>B: WebSocket으로 밀어주기
  end

  B->>W: 버튼 · 습도 가습 팬 켜기
  W->>W: 권한 확인 · 명령 기록
  W->>C: 명령 (cmd · id 17)
  C->>M: 시리얼로 전달
  M->>M: 안전 규칙 검사
  alt 통과
    M->>C: 실행 완료 (ack · ok)
  else 거절
    M->>C: 거절 + 이유 (ack · 키트 팬 정지 중)
  end
  C->>W: 결과
  W-->>B: 화면에 반영
```

> 시리얼 115200bps(초당 약 11,500바이트)에서 명령 한 줄(56바이트 이하)은 약 5ms · 값 한 줄(200바이트 이하)은 약 17ms → 버튼부터 화면 반영까지 보통 1초 이내 (추정 · 형식 v0.2 → [`interface.md`](interface.md))

## 5. 운전 모드

```mermaid
stateDiagram-v2
  state "🟢 자동" as AUTO
  state "🔵 자동 + 목표 변경" as SET
  state "🟠 수동 (시연)" as MAN
  state "🔴 비상 정지" as STOP

  [*] --> AUTO
  AUTO --> SET: 목표값 변경
  SET --> AUTO: 적용 완료
  AUTO --> MAN: 운영 권한으로 전환
  MAN --> AUTO: 직접 복귀
  MAN --> AUTO: 시간 제한 · 연결 끊김
  AUTO --> STOP: 비상 정지 · 위험 감지
  MAN --> STOP: 비상 정지 · 위험 감지
  STOP --> AUTO: 원인 확인 뒤 재시작
```

| 모드 | 누가 조절 | 사이트에서 할 수 있는 것 |
|---|---|---|
| 🟢 자동 | 메가가 목표값 유지 | 보기 |
| 🔵 자동 + 목표 변경 | 메가 | 목표값만 바꾸기 (범위는 각 파트가 정함) |
| 🟠 수동 | 사람 | 팬 % · 펠티어 · 가습 · 문을 직접 조작 |
| 🔴 비상 정지 | 메가 | 모든 구동부를 안전 상태로 · 어느 화면에서든 1순위 |

> 💡 현업에서는 비상 정지 뒤 **리셋이 곧 재시작이 아니에요.** `reset` 뒤 바로 자동으로 돌아갈지, 준비 상태에서 운영자가 시작할지는 토 · 일에 정해요 → [`control-architecture.md`](control-architecture.md) 15장

## 6. 안전 규칙 — 시연해도 안전한 이유 💡

| 규칙 | 누가 판단 | 한계값은 누가 |
|---|---|---|
| 수동 명령도 안전 규칙을 통과해야 실행 | 메가 | 각 파트 |
| 펠티어는 키트 팬이 돌 때만 | 메가 | 🌡 temp-humid · [`power.md`](../../hardware/power.md) |
| 결빙 · 과열이면 펠티어 차단 (NTC) | 메가 | 🌡 temp-humid |
| 에어샤워 두 문은 동시에 열리지 않음 | 메가 | 🧩 integration |
| 수동 모드 시간 제한 (예: 10분) → 자동 복귀 | 메가 | 🧩 integration |
| 파이와 연결이 끊기면 → 자동 복귀 | 메가 | 🧩 integration · [`interface.md`](interface.md) |
| 관람 / 운영 권한 분리 (운영만 제어) | 파이 | 🧩 integration |
| 💡 화면 버튼은 메가에 정지를 "요청" · 물리 전원 차단은 멀티탭 A(12V) 끄기 💡 결정 50 (화면 버튼은 비상 정지 요건을 못 채움) | 메가 · 사람 | 🧩 integration · [`power.md`](../../hardware/power.md) |

## 7. 화면 구성

| 화면 | 내용 | 권한 |
|---|---|---|
| 🏠 대시보드 | 구역별 상태 카드 (차압 · 온도 · 습도 · 먼지) · 현재 모드 · 경보 | 관람 |
| 📈 추세 | 시간별 그래프 · 기간 선택 · CSV 내보내기 | 관람 |
| 🎛 제어 | 모드 전환 · 목표값 · 수동 출력 · 비상 정지 | 운영 |
| 🧊 3D 관제 | 3D 모델 위에 실시간 값을 색으로 | 관람 |
| 💨 출입 · 에어샤워 | 출입 기록 · 카메라 · 문 상태 · 분사 진행 | 관람 |
| 👁 비전 🧭 | 내부 · 외부 영상 · 평면도 위 사람 · 구역 인원 · 출입 대조 경보 | 관람 (휴대폰은 평면도 · 숫자만) |
| 🔔 이벤트 | 경보 · 명령 · 출입을 한 시간선에 | 관람 |
| 🎬 시연 | 시나리오 버튼 (예: 문 열림 → 차압 회복 보기) | 운영 |
| ⚙️ 시스템 | 연결 상태 · 센서 보정값 · 버전 | 운영 |

> 💡 화면 9개를 현업 고성능 HMI(ISA-101)처럼 4단계로 묶어요: L1 한눈에 · L2 파트 화면 · L3 설비 상세 · L4 시스템. 회색 바탕에 색은 이상일 때만 쓰고, 모든 화면 위에 경보 띠를 둬요 → [`control-architecture.md`](control-architecture.md) 3장

## 8. 사이트 vs 앱 → 사이트 (반응형 + PWA)

| 항목 | 🌐 사이트 | 📱 앱 |
|---|---|---|
| 개발 | 코드 하나로 노트북 · 휴대폰 · 태블릿 | 플랫폼별 또는 크로스플랫폼 학습 |
| 설치 | 주소 · QR만 · 홈 화면 추가 (PWA) | 설치 파일 배포 · iOS 번거로움 |
| 실시간 · 양방향 | ✅ WebSocket | ✅ 같은 수준 |
| 수정 반영 | 파이에서 고치면 바로 | 다시 빌드 · 설치 |
| 전시 | 관람객도 QR로 바로 | 관람객 설치 불가 |

> 앱도 결국 같은 파이 API를 불러요. **API를 먼저 제대로** 만들면, 나중에 앱은 화면만 새로 만들면 돼요.

## 9. 하루의 흐름

| 순간 | 하드웨어 | 소프트웨어 |
|---|---|---|
| ⏻ 켤 때 | `power.md` 순서 → 메가 자가 점검 | 서비스 자동 시작 → 메가 연결 확인 → 화면 "온라인" → 노트북 · 휴대폰으로 운영자 · 엔지니어가 로그인하면 시각 맞춤 |
| 🟢 평상시 | 메가 자동 제어 | 1초마다 기록 · 그래프 · 경보 |
| 💨 출입 | RFID (들어가기 #1 · 💡 나가기 #2) → 문 · 분사 순서 v0.3 💡 ([`air-shower.md`](air-shower.md)) | 출입 기록 + 카메라 + 차압 변화를 묶어 표시 |
| 🎬 시연 | 수동 명령을 안전 규칙 안에서 | 제어 화면 · 시연 시나리오 |
| ⚠️ 이상 | 메가가 먼저 안전 차단 | 경보 · 이벤트 기록 |
| ⏹ 끌 때 | 펠티어 끔 → 키트 팬 30초 → 전원 | "정지 순서" 안내 |

## 10. 만드는 순서

```mermaid
flowchart LR
  S1["S1 · 지금<br/>가짜 메가로<br/>화면 · 명령 완성"] --> S2["S2<br/>실제 메가 연결<br/>내 스케치로 시험"]
  S2 --> S3["S3 · G2<br/>두 파트 값 연결"]
  S3 --> S4["S4 · G3<br/>수동 제어 · 안전 규칙<br/>에어샤워 연동"]
  S4 --> S5["S5 · G4<br/>3D 관제 · 시연 모드<br/>확장"]
```

| 단계 | 내용 | 필요한 하드웨어 | 상태 |
|---|---|---|---|
| S1 | 가짜 메가(시뮬레이터) → collector → web → 실시간 화면 · 모드 전환 버튼 | 없음 (노트북에서도 가능) | 🔨 진행 중 (12/17 · 시험 기간) |
| S2 | [`interface.md`](interface.md) 형식으로 실제 메가 연결 · `servo` · `hc-sr04` · `rgb-led` | 메가 · 파이 | ⏳ |
| S3 | 두 파트의 1차 값 · 그래프 · 기록 | 두 파트 모듈 | ⏳ G2 |
| S4 | 수동 제어 · 안전 규칙 · 출입 연동 | 우드락 모형 | ⏳ G3 |
| S5 | 3D 관제 · 시연 모드 · 확장 | 완성 모형 | ⏳ G4 |

## 11. 확장

| 확장 | 내용 | 시점 | 상태 |
|---|---|---|---|
| A. 안전 · 상태 관리 | 정상 · 경고 · 비상 정지 상태와 자동 복귀 (5 · 6장) | S4 | 🧭 |
| B. 3D 실시간 관제 | 3D 모델 위 실시간 값 | S5 | 🧭 |
| C. 출입 – 오염 추적 | 출입 뒤 차압 · 먼지 변화를 한 시간선에 | S4 | 🧭 |
| D. AI 이상 탐지 | 팬 · 차압 · 먼지로 필터 막힘 · 이상 경고 | 데이터가 쌓인 뒤 | 선택 |
| E. 모바일 알림 | PWA 웹 푸시 | S5 | 선택 |
| F. 비전 재실 관제 | 외부 카메라 사람 위치 → 평면도 · 출입 인원 대조 · 최대 인원 경보 · 먼지 기록에 상태 표시 (차압 제어에 관여 안 함) → [`vision.md`](vision.md) | S5 · 전시 전 | 🧭 |

> 현업 방식에서 가져올 순서 (경보 관리 · 감사 추적 · KPI · 예지 보전 · 시운전) → [`control-architecture.md`](control-architecture.md) 14장

## 🔗 관련

- 파트 메인 → [`README.md`](README.md) · 에어샤워 → [`air-shower.md`](air-shower.md) · 메시지 형식 → [`interface.md`](interface.md)
- 현업 방식 적용안 → [`control-architecture.md`](control-architecture.md) · 메가 본 코드 틀 → [`mega-framework.md`](mega-framework.md) · 시험 계획 → [`test-plan.md`](test-plan.md) · 로드맵 → [`roadmap.md`](roadmap.md)
