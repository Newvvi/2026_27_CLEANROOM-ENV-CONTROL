# 🧪 Cleanroom Env Control

**클린룸 환경 자동 유지 및 통합 관제 시스템**
반도체 클린룸 축소 모델에서 🌬 차압 · 🌡 온도 · 💧 습도 · 🌫 미세먼지를 측정하고 자동으로 유지하는 시스템

| 📍 단계 | 📐 설계 | 🛠 하드웨어 | 💻 소프트웨어 |
|---|---|---|---|
| 🚀 12/21(월) 시작 · 학교 부품 확인 → 1차 목표 · 전기 부품이 오면 전기 작업 | 설계 v4.1 (B 청정 구역 24 × 20 × 20 기준 · 2026-12-22) · 배선 v4.1 (2026-12-22) | Raspberry Pi 4 · Arduino Mega 2560 | C++ (Arduino) · Python |

---

## 🏗 구조 (설계 v4.1)

![정면도 · 측면도 v4.1](docs/images/overview_v4.1.png)

📋 **v4에서 무엇이 바뀌었나** → [v4 → v4.1 바뀐 것 목록](hardware/design/CHANGES_v4.1.md) (도면마다 들어갔는지 표시) · 📡 **센서 이름과 목적** → [센서 배치표](parts/integration/sensors.md)

🧊 **3D로 돌려 보고 편집하기** → [웹으로 열기](https://newvvi.github.io/2026_27_CLEANROOM-ENV-CONTROL/3d/cleanroom_3d_editor.html) (컴퓨터 · 휴대폰) · [`docs/3d/`](docs/3d) (파일 내려받기) · 설계 데이터 → [`hardware/design/`](hardware/design) · Claude 계정 없이 사용 가능

| 구역 | 크기 (cm) | 역할 |
|---|---|---|
| 🏭 A 상류 챔버 | 38 × 20 × 35 | 외기 · 재순환 공기를 거르고 제습 · 재가열 · 가습 |
| 🌀 팬 · 분배 · HEPA | 24 × 20 × 9.5 | P12 Pro ×2 → 분배 공간 → HEPA |
| ✨ B 청정 구역 | **24 × 20 × 20** | 양압(+10~15Pa 목표) 유지 · 바닥에 리턴 플랩 3개 (6 × 5) · 전체 설계의 기준 크기 (결정 41 💡) |
| 💨 D 에어샤워실 | 14 × 20 × 20 | RFID로 들어가고 나가기 · 문 안내 LED 💡 · 뒷벽 밖 팬 상자 → 뒷벽 구멍 25개로 분사 · 평평한 바닥판 · 바깥문 양옆 벽 아래 배기 그릴 2개 (결정 56 💡) · 공정 순서를 보여 주는 용도 |
| 🔄 C 하부 리턴 | 24 × 20 × **8** | 리턴 플랩 ×3 (축 3mm 비킴 + 아래 스토퍼 · 결정 45 💡) · 재순환 주름관 안지름 7 → 상류 챔버 (순환 팬 없음 · 결정 42 💡) |
| ❄️ 제습 통로 (A 안) | 6.4 × 10 × 8.6 | 냉각 방열판(핀 세로)을 감싼 투명 통로 · 바람 일부만 천천히 통과 → 응결수는 아래 서랍으로 |
| 🌫 가습실 (A 안) | 13.5 × 18 × 12 | 기화식 · 12V 팬 80mm 💡 · 위쪽 경첩 문이 열려 바람을 아래(청정 구역 쪽)로 꺾음 |

<sub>크기는 가로 × 깊이 × 높이 · 안쪽 치수 (벽 두께 0) · 안쪽 전체 38 × 20 × 72.5 · 바깥 약 39.5 × 21 × 77 (5T · 다리 포함 · 결정 41 · 42) · 그림은 `hardware/design/tools/overview.py`로 설계 데이터에서 만들어요 · 치수는 통합 파트가 만든 임시 치수 (결정 25 · 각 파트가 직접 만들면서 정하면 그 값을 기준으로 해요) · 정면은 아크릴(전시), 나머지는 포맥스 · 3단 모듈로 분리</sub>

## 🧭 시스템 구성

```mermaid
flowchart LR
  subgraph SEN[📡 센서]
    S1[PM-G7 · PPD42NS]
    S2[★ AHT20+BMP280 메인 → 파이<br/>DHT11 ×3 · NTC ×2]
    S3[SDP810 차압]
    S4[MQ-135 ×2 · HC-SR04]
  end
  SEN --> AR[🎛 Arduino Mega<br/>측정 · 구동]
  AR <-->|USB Serial| PI[🖥 Raspberry Pi 4<br/>기록 · 판단 · 웹 관제]
  AR -->|PWM| FAN[🌀 P12 Pro ×3]
  AR -->|MOSFET 3| HFAN[🌫 가습실 12V 팬 ×1 💡]
  AR -->|MOSFET| TEC[❄️ 제습 키트 · 🔥 재가열 키트]
  AR --> SRV[⚙️ 서보 ×7<br/>문 · 플랩 · 댐퍼]
  RFID[🪪 RFID] --> PI
  CAM[📷 OV5647] --> PI
  VIS[👁 HQ 카메라 · 비전 Pi<br/>사람 위치 · 계획] -.->|MQTT| PI
  PI --> WEB[🌐 관제 화면]
  PSU[🔌 어댑터<br/>12V 10A ×2 · 12V 5A · 5V ×3] -. 12V .-> FAN
  PSU -. 12V .-> TEC
  PSU -. 5V .-> SRV
  PSU -. 12V .-> HFAN
```

- 🔌 전원 · 배선 → [`hardware/power.md`](hardware/power.md) · 핀 → [`hardware/pinmap.md`](hardware/pinmap.md)
- 📦 부품 목록 (보유 · 구매 · 학교 요청) → [`hardware/bom.md`](hardware/bom.md)
- ⚡ 전기 전체 도면 v4.1 → [⓪ 전체](docs/images/wiring_v4.1_full_0_overview.png) · [① 펠티어 키트](docs/images/wiring_v4.1_full_1_peltier.png) · [② 팬 보드](docs/images/wiring_v4.1_full_2_fanboard.png) · [③ 5V 보드](docs/images/wiring_v4.1_full_3_5v.png) · [④ 신호 · 파이](docs/images/wiring_v4.1_full_4_signals_pi.png) · [PDF](docs/images/wiring_v4.1_full.pdf)
- 🌬 리턴 플랩 그림 설명 → [`return-flap.md`](parts/integration/return-flap.md) · 💨 에어샤워 출입 순서 → [`air-shower.md`](parts/integration/air-shower.md) · 👁 외부 카메라 자리 → [`vision.md`](parts/integration/vision.md)
- 🔗 배선 길이 · 우드락 재단 · 카메라 리본 (설계 v4.1 계산) → [`harness.md`](parts/integration/harness.md) · [`cut-sheet.md`](parts/integration/cut-sheet.md) · [`camera-ribbon.md`](parts/integration/camera-ribbon.md)
- 🧭 결정 로그 → [`docs/decisions/`](docs/decisions)

## 👥 역할

| 파트 | 담당 | 범위 | 🏠 집 · 진행 기록 | 🌿 브랜치 |
|---|---|---|---|---|
| 🌬 공기·청정 | 임건우 | 차압, 팬, 필터, 먼지 센서 | [`parts/air-clean`](parts/air-clean) | `part/air-clean` |
| 🌡 온습도 | 허남현 | 제습 · 재가열 키트, 기화식 가습, 온습도 센서 | [`parts/temp-humid`](parts/temp-humid) | `part/temp-humid` |
| 🧩 통합·관제 · 전체 관리 | 박지원 | 라즈베리파이, 데이터, 관제 화면, 출입, 전기 · 구조 | [`parts/integration`](parts/integration) | `part/integration` |

> 📋 영역별 책임 범위(R&R) · 일정 → 📒 노션 (팀 전용)
> 🐙 GitHub: 저장소 전체는 박지원 · 파트 폴더는 각 담당이 관리 ([CODEOWNERS](.github/CODEOWNERS) · [결정 32](docs/decisions/README.md)) · `main`은 PR로만 합쳐요

## 📂 저장소 구조

```
├── AGENTS.md        🤖 AI 공통 규칙 (모든 AI가 먼저 읽음)
├── parts/           👥 파트별 집 · 범위 · 현재 상태 · 진행 기록 (LOG.md)
├── firmware/        🎛 아두이노 메가 · <파트>/ 시험 스케치 · main/ 통합 본 코드
├── pi/              🖥 라즈베리파이 · 수집 · 관제 화면 · 출입 · 카메라 · 비전
├── hardware/        📐 공통 · 핀맵 · 전원 · 부품 목록 · 설계 데이터
├── data/            📊 <파트>/ 측정 샘플 (원본은 드라이브)
├── docs/            📚 결정 로그 · 그림 · 🧊 3D 설계 도구 · 시작 안내
└── scripts/         🛠 저장소 설정 스크립트
```

> 파트 이름 `air-clean` · `temp-humid` · `integration`은 브랜치 · 폴더 · 커밋 · 라벨에서 모두 같아요

## 🗺 로드맵

| 단계 | 내용 | 상태 |
|---|---|---|
| 📊 1차 측정 | 센서 값 받기 · 보정 · 차압 / 온습도 시험 · 1/15까지 1차 목표 (차압: 청정 구역 구성 · 측정 · 유지 / 온습도: 기화식 가습기 제작) | 🚀 12/21 시작 · 전기 부품이 오기 전까지 먼저 진행 |
| ⚡ 0차 전기 | 어댑터 · 퓨즈 · MOSFET · 배선 (배선도 v3.7) | 12/21 학교 부품 확인 → 국내 구매 → 부품이 오면 박지원 주도로 3명 진행 |
| 🎛 2차 | 차압 · 온습도 제어 · 통합 · 2월까지 우드락 구성 완료 | 예정 |
| 📦 3차 | 본체 제작 · 전체 통합 · 시연 · 3월 이후 캡스톤 디자인 수업에서 진행 | 예정 |

> 목요일은 3명 전체 회의 (12월만 화요일 · 12/22 · 12/29) · 월 · 화 · 수 · 금은 각자 진행에 맞춰 필요한 만큼 ([결정 31](docs/decisions/README.md))
> 임시 목표 수치: 온도 21±1°C · 습도 45±5% · 차압 외부보다 내부 +10~15Pa (각 팀이 시험하며 조정)

## 🔗 링크

- 🐙 GitHub (여기) — 설계 · 배선 · 부품 · 결정의 **원본**
- 📒 Notion (팀 전용) — 일정 · 역할(R&R) · 할 일 · 회의록
- 📁 [Google Drive](https://drive.google.com/drive/folders/1VJQIIZx4PPXjgUougvZJCLtndTSsHTmV) — 도면 원본 · 사진 · 영상 · 원본 데이터
- 💬 카카오톡 — 대화 · 정한 것은 [결정 로그](docs/decisions)에 남겨요
- 📜 [CHANGELOG](CHANGELOG.md) — 단계별 변경 요약 · 릴리스 계획

## 🚀 처음이라면

| 누구 | 읽을 것 |
|---|---|
| 👤 사람 | [docs/getting-started.md](docs/getting-started.md) → [CONTRIBUTING.md](CONTRIBUTING.md) → 내 파트 [`parts/`](parts) |
| 🤖 AI | [AGENTS.md](AGENTS.md) (Claude · Codex · Cursor · Copilot · Gemini 공통) |

## 👥 Team

1210 · 박지원 · 임건우 · 허남현
