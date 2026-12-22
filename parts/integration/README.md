# 🧩 integration · 통합·관제 · 전체 관리

> 🎯 두 파트를 하나의 시스템으로 묶고, **💨 에어샤워실**과 **🖥 관제 프로그램**을 직접 만들어요 · 👤 박지원 (`Newvvi`) · 🌿 `part/integration`

| 상태 표시 | 뜻 |
|---|---|
| ✅ 확정 | 팀 결정 · 결정 로그에 있음 |
| 🧭 계획 | integration 파트 계획 · 진행하며 다듬음 |
| 💡 제안 | 다른 파트와 함께 정해야 함 · 회의에서 ✅ |
| 🔨 진행 · ⏳ 대기 | 작업 중 · 앞 단계를 기다림 |

## 🗺 한눈에

```mermaid
flowchart LR
  ME["🧩 integration<br/>박지원"]

  subgraph OWN["🏗 직접 만드는 것"]
    O1["💨 에어샤워실"]
    O2["🖥 관제 프로그램"]
    O3["🎛 메가 통합 본 코드<br/>+ 메가 ↔ 파이 통신"]
    O4["⚡ 전기 · 전원"]
    O5["👁 비전 재실 관제<br/>🧭 계획"]
  end

  subgraph PAIR["🤝 2인 1조"]
    P1["🌡 가습기<br/>with 허남현"]
    P2["🌬 청정 구역 차압<br/>with 임건우"]
  end

  subgraph BASE["📐 바탕"]
    B1["전체 수치 · 규격 · 설계 버전"]
    B2["GitHub · 노션 · 회의"]
  end

  ME --> OWN
  ME --> PAIR
  ME --> BASE
```

## 🪪 역할 카드

**직함**: 시스템 통합 · 관제 리드 (System Integration & Control Lead) — 현업의 설비 모니터링 시스템(FMS) 담당 + 시스템 엔지니어

| 구분 | 무엇 | 결과물 | 상태 |
|---|---|---|---|
| 🏗 소유 | 💨 에어샤워실 | 출입 · 문 연동 · 분사 순서가 동작하는 모듈 → [`air-shower.md`](air-shower.md) | 🧭 |
| 🏗 소유 | 🖥 관제 프로그램 | 수집 · 기록 · 실시간 화면 · 자동/수동 제어 · 경보 → [`control-system.md`](control-system.md) | 🧭 |
| 🏗 소유 | 👁 비전 재실 관제 | 외부 카메라로 사람 위치 → 평면도 · 기록 · 경보 (차압 제어에 관여 안 함) → [`vision.md`](vision.md) | 🧭 |
| 🏗 소유 | 🎛 메가 통합 본 코드 + 통신 | `firmware/main` · 메시지 형식 → [`interface.md`](interface.md) | 💡 |
| 🏗 소유 | ⚡ 전기 · 전원 | 배선 · 전원 계통 · 켜고 끄는 순서 → [`hardware/power.md`](../../hardware/power.md) | ✅ 결정 27 |
| 🤝 파트너 | 가습기 · 청정 구역 차압 | 그 팀과 함께 회의하며 연결 부분을 맞춤 | ✅ |
| 📐 설계 | 전체 수치 · 규격 | 각 팀과 협의해 확정 · 설계 v3.x → v4.1 | ✅ 결정 25 |
| 🐙 운영 | GitHub · 노션 | 결정 로그 · 작업 보드 · 저장소 규칙 | ✅ 결정 32 |

> **경계 한 줄** — 다른 파트의 "얼마로 어떻게 유지할지"는 그 파트가 정해요. integration은 "어떻게 연결되고, 어떻게 보이고, 위험할 때 어떻게 멈추는지"를 책임져요.

## 🏗 시스템 속 위치

```mermaid
flowchart TB
  WEB["🌐 브라우저<br/>노트북 · 휴대폰"]

  subgraph PI["🖥 라즈베리파이 4"]
    API["웹 서버 · API"]
    DB[("기록 DB")]
    BR["시리얼 다리"]
    ACC["출입 · 카메라"]
  end

  MEGA["🎛 아두이노 메가<br/>자동 제어 · 안전 규칙"]
  VIS["👁 비전 Pi<br/>외부 HQ 카메라"]

  subgraph HW["현장"]
    AIR["🌬 차압 · 팬 · 먼지"]
    TH["🌡 제습 · 재가열 · 가습"]
    SH["💨 에어샤워 문 · 초음파"]
  end

  WEB <-->|"HTTP · WebSocket"| API
  API --- DB
  API <--> BR
  API --- ACC
  VIS -.->|"MQTT 좌표"| API
  BR <-->|"USB 시리얼 · JSON"| MEGA
  MEGA <--> AIR
  MEGA <--> TH
  MEGA <--> SH

  classDef mine fill:#EEEDFE,stroke:#534AB7,color:#3C3489
  classDef air fill:#E6F1FB,stroke:#185FA5,color:#0C447C
  classDef th fill:#FAECE7,stroke:#993C1D,color:#712B13
  class WEB,API,DB,BR,ACC,MEGA,SH,VIS mine
  class AIR air
  class TH th
```

<sub>🟪 integration · 🟦 air-clean · 🟧 temp-humid — 메가 본 코드의 틀은 integration, 그 안의 제어 모듈은 각 파트</sub>

## 🚦 진행 — 날짜 대신 관문으로

```mermaid
flowchart LR
  G0["G0<br/>학교 부품 확인<br/>12/21"] --> G1["G1<br/>전기 부품 도착"]
  G1 --> G2["G2<br/>두 파트 1차 결과<br/>1/15"]
  G2 --> G3["G3<br/>우드락 구성<br/>2월"]
  G3 --> G4["G4<br/>본체 · 시연<br/>3월~"]
```

| 관문 | 그 전에 끝낼 것 | 열리면 할 것 | 상태 |
|---|---|---|---|
| **G0** 학교 부품 확인 | 확인 목록 (`bom.md` 🏫) | BOM 갱신 → 남은 부품 국내 주문 | ✅ 학교 확인 12/21 · 📦 박지원 · 임건우 주문 (12/22) · 허남현 구매분 확인 필요 |
| **G1** 전기 부품 도착 | 전기 작업 순서표 · 검수표 | 3명이 함께 전기 설계 · 작업 (주도) | ⏳ |
| **G2** 두 파트 1차 결과 | 관제 뼈대(S1) · 메시지 형식 초안 · 내 시험 스케치 · RFID 시험 | 두 파트 값을 파이로 모으기 | 🧭 |
| **G3** 우드락 구성 | 메가 본 코드 틀 · 출입 순서 확정 | 에어샤워실 제작 · 전체 연결 · 수동 제어 | 🧭 |
| **G4** 본체 · 시연 | 시연 순서 · 사전 점검 스크립트 | 3D 관제 · 시연 모드 | 🧭 |

> 관문을 기다리는 동안의 우선순위: 🔴 다른 파트를 막는 일 (부품 · 전기 · 핀 · 치수) → 🟡 부품 없이 할 수 있는 준비 (관제 뼈대 · RFID · 시험 스케치) → 🟢 결과가 온 뒤의 통합

## 🤝 2인 1조 — 선 긋기

| 그 파트가 정함 | integration이 함께 책임짐 |
|---|---|
| 목표 수치 · 제어 방식 · 부품 선택 | 핀 · 전원 · 배선 · 장착 위치 · 메가 ↔ 파이 데이터 · 통합 본 코드에 넣기 |

## 📍 현재 상태

| 날짜 | 상태 |
|---|---|
| 2026-12-22 | 📐 **설계 v4.1** (결정 53 ~ 56 💡 · [바뀐 것 29개](../../hardware/design/CHANGES_v4.1.md)): 메인 센서 AHT20+BMP280을 작업 높이 한가운데로 · 센서 17 → 12개와 이름 통일 → [`sensors.md`](sensors.md) · 에어샤워실 평평한 바닥 · 배기 그릴 · 뒷벽 구멍 25개 · 바깥 팬 상자 · 3D가 예전 배치로 열리던 문제 고침 · ⏳ 🌡 허남현 (DHT11 · 제어에 AHT20 쓰기) · 🌬 임건우 (가스 센서 자리) · 키트 스펀지 · HEPA 남는 조각 실측 |
| 2026-12-22 | 📐 설계 v4 (결정 45 ~ 52 💡): 멀티탭 6구 2개 · 가습실과 급수병을 아래에서 받침 · MQ-135 ③을 청정 구역으로 · 리턴 플랩 축 3mm 비킴 + 아래 스토퍼 · 구멍 6 × 5 ×3 · 나가기 RC522 #2 · 문 안내 LED · 출입 순서 v0.3 (컴퓨터로 따라가 문제 0) · 에어샤워 팬 흡입구 Ø11 · 외부 HQ 카메라 자리 · 장비 모형 · 사람 · 3D 선 뺌 · 제어부 20 × 12 × 11 2층 · 배선도 v4 → [`return-flap.md`](return-flap.md) · [`air-shower.md`](air-shower.md) · ⏳ 임건우 플랩 확인 · RC522 1개 더 · 메가 코드는 아직 v0.2 순서 |
| 2026-12-22 | 🧪 공정 기준표 💡 (결정 44): 노광 공정을 목표 숫자의 기준으로 · 먼지 개수 값 2개 · 습도 낮음 경보 40% → [`process-basis.md`](process-basis.md) |
| 2026-12-22 | 📐 설계 v3.8 (결정 43): 펠티어 키트 JK-A-CH1 ×2 + TEC1-12706 ×2 확정 (박지원) · 키트를 다는 벽 아크릴 5T 💡 · 🛒 구매 진행 중 → [`bom.md`](../../hardware/bom.md) · ⏳ 키트 실측 뒤 벽 구멍 · 배선 문서는 v3.8로 맞추는 중 |
| 2026-12-22 | 📐 설계 v3.7 · 🔌 배선도 v3.7 (결정 42 💡): 하부 리턴 8cm · 재순환 주름관 안지름 7cm · 순환 팬 없음 · 안쪽 전체 높이 72.5cm · 가습실 팬 12V 💡 · 재단표 · 배선 길이 다시 계산 · ⏳ 주름관 바깥지름 실측 · 가습실 팬 고르기 (🌡) · 🗓️ 회의 정리 → [`meeting-2026-12-22.md`](meeting-2026-12-22.md) (12/21까지 바뀐 것 · 정할 것) · 🔌 5V 3A 어댑터 (DC 단자) 3개 이상 있음 → 서보 보드 먼저 💡 |
| 2026-12-21 | 🔌 AOD4184 모듈은 − 쪽만 끊음 (판매자 배선도) · 🛒 레버 일체형 PCT-212 ×2 · 213 ×3 · 214 ×2 · 🏷 모듈 이름 AOD4184 · ⏳ 실물 단자 순서 · 광절연 확인 (검수 10) · 📐 설계 v3.6 (청정 구역 24×20×20 기준 · 결정 41 💡) · 🔌 배선도 v3.6 (결정 40 💡) · 재단표 다시 뽑음 (우드락 3장) · ✅ 저장소 전체 v3.6 맞춤 (메인 README 그림 · 표 · 배선 길이 · 리본 · 비전 평면 다시 계산) · ⏳ 가습실 · 막이판 서랍 크기 확인 (🌡) · HEPA 풍속 · 패킹 (🌬) |
| 2026-12-20 | ✅ 하드웨어 없이 할 수 있는 것 끝: 노트북에서 검증 7단계 실패 0 (AVR 컴파일 포함) · 관제 화면 실제 Edge 확인 · 캡처 [`images/dashboard-s1/`](images/dashboard-s1) · ⏸ 실제 카메라 보류 · ⏳ 실제 메가 T5 · 파이 설치 → [`handoff.md`](handoff.md) |
| 2026-12-19 | 🔨 하드웨어 없이 할 수 있는 것 마무리: 코드 검토 고침 · 시험 벡터 통과 54 · 실패 0 (가짜 메가 · 호스트 빌드) · 관제 화면 S1 (L1~L4 · 경보 띠 · 팀원별 PIN · 명령 확인) · 비전 V0 (합성 영상 재현율 0.980 · 위치 오차 중앙값 0.061m) · 운영 파일 [`pi/deploy`](../../pi/deploy) · 한 번에 검증 [`verify.md`](verify.md) · ⏳ 실제 메가 T5 · 실제 브라우저 · 파이 설치 확인 → [`handoff.md`](handoff.md) |
| 2026-12-18 | 🔨 시험 기간 준비: 메시지 형식 v0.2 · 메가 본 코드 틀 · 시험 계획 · 현업 관제 적용안 · 로드맵 · 배선 · 리본 · 재단 · 전기 준비 초안 · 🚧 코드 (관제 S1 · 가짜 메가 벡터 통과 50 · 실패 0 · 비전 V0) · 메가 본 코드 AVR 컴파일 ✅ (플래시 9% · RAM 24%) → 이어서: [`handoff.md`](handoff.md) |
| 2026-12-16 | 🧭 역할 · 관제 프로그램 · 에어샤워 · 메시지 형식 · 👁 비전 재실 관제 설계 문서화 · 📷 카메라 동작 확인(12/04) · 📐 설계 v3.5 (내부 카메라 리본 30cm 부족 → 결정 34 💡) · ⏳ 12/21 학교 부품 확인 (주도) → 국내 구매 → 전기 부품이 오면 3명 전기 작업 (주도) |

## 📂 내 파일

| 위치 | 내용 |
|---|---|
| [`control-system.md`](control-system.md) | 🖥 관제 프로그램 설계 (구조 · 양방향 제어 · 모드 · 화면 · 만드는 순서) |
| [`air-shower.md`](air-shower.md) | 💨 에어샤워실 설계 (구성 · 출입 순서 · 시험 · 정할 것) |
| [`interface.md`](interface.md) | 🔌 메가 ↔ 파이 메시지 형식 (💡 v0.2 · 출입 순서 v0.3 제안 포함) |
| [`sensors.md`](sensors.md) | 🌡 센서 12개 이름 · 자리 · 목적 · 짝 · 보정 순서 (💡 결정 53 ~ 55) |
| [`return-flap.md`](return-flap.md) | 🌬 리턴 플랩 · 청정 구역 바닥 구조 (💡 결정 45 · 임건우 확인 필요) |
| [`vision.md`](vision.md) | 👁 비전 재실 관제 설계 (카메라 역할 · 보정 · 전시 키트 · 기준 · 관문) |
| [`meeting-2026-12-22.md`](meeting-2026-12-22.md) | 🗓️ 12/22 회의 정리 (파트별 바뀐 것 · 정할 것) |
| [`handoff.md`](handoff.md) | 🔁 이어서 하기 (상태 · 순서 · 돌려 보기) |
| [`verify.md`](verify.md) | 🔎 검증 안내 (`python -m tools.verify` · 기대값 · 변경별 검토 · 확인 안 된 것) |
| [`control-architecture.md`](control-architecture.md) | 🏭 현업 관제 방식 적용안 (💡) |
| [`process-basis.md`](process-basis.md) | 🧪 공정 기준표 (노광 공정 기준 · 목표 숫자의 이유 · 먼지 개수 · 정전기 💡) |
| [`roadmap.md`](roadmap.md) | 🗺 로드맵 (트랙 × 관문 · 정할 것 · 위험) |
| [`mega-framework.md`](mega-framework.md) | 🎛 메가 본 코드 틀 (💡) |
| [`test-plan.md`](test-plan.md) | 🧪 시험 계획 T1~T9 |
| [`harness.md`](harness.md) · [`camera-ribbon.md`](camera-ribbon.md) · [`cut-sheet.md`](cut-sheet.md) · [`electrical-prep.md`](electrical-prep.md) | 🔌 배선 길이 · 📷 리본 · 🪚 재단 · 🔧 전기 준비 (초안) |
| [`LOG.md`](LOG.md) | 📒 진행 기록 |
| [`firmware/integration/`](../../firmware/integration) | 시험 스케치: `servo` · `hc-sr04` · `rgb-led` |
| [`firmware/main/`](../../firmware/main) | 메가 통합 본 코드 (`main.ino` · `src/integration/`) |
| [`pi/`](../../pi) | 라즈베리파이: `collector` · `dashboard` · `access` · `camera` · `vision` |
| [`data/integration/`](../../data/integration) | 측정 샘플 CSV |
| [`hardware/`](../../hardware) | 공통 문서 관리 (부품 · 핀 · 전원 · 설계) |

## 🔗 관련

- 결정 → [8 · 9 · 14 · 25 · 26 · 27 · 30~56](../../docs/decisions/README.md)
- 핀 → [`hardware/pinmap.md`](../../hardware/pinmap.md) · 3D 설계 도구 → [웹으로 열기](https://newvvi.github.io/2026_27_CLEANROOM-ENV-CONTROL/3d/cleanroom_3d_editor.html)
