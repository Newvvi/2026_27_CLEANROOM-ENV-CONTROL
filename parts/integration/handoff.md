# 🔁 이어서 하기 — integration 인계

> 🎯 시험 기간(2026-12-16 ~ 12-18)에 AI가 진행한 integration 작업의 상태와, 나중에 사람 · AI가 이어서 할 순서 · 👤 박지원 · 🌿 `part/integration` · 상태 🔨 진행 중 (2026-12-21까지 반영)

> 🤖 AI가 이어서 할 때: [`AGENTS.md`](../../AGENTS.md) → 이 파일 → [`LOG.md`](LOG.md) 맨 위 3개를 읽어요. 검증은 [`verify.md`](verify.md) (`cd pi` → `python -m tools.verify`). 커밋은 단위마다 · PR은 열어만 두고 합치지 않아요 (사람이 merge commit으로). PR #4는 12/18에 합쳐짐 · 12/19 작업은 `integration/review-s1-v0` → `part/integration` 초안 PR. 지난 세션의 백그라운드 작업은 이어지지 않아요 → 이 파일과 코드에서 다시 시작해요.

## 1. 문서 — 끝난 것

| 문서 | 내용 | 상태 |
|---|---|---|
| [`interface.md`](interface.md) | 메가 ↔ 파이 메시지 형식 v0.2 | 💡 결정 35 · 12/22 회의 |
| [`mega-framework.md`](mega-framework.md) | 메가 본 코드 틀 (모듈 6함수 · 서보 대기열 · 모드 · 자원 지도) | 💡 결정 38 · §12 컴파일 숫자 ✅ (12/18) |
| [`air-shower.md`](air-shower.md) | 출입 순서 **v0.3** (바깥 RC522 #2로 나가기 · 문 안내등 · 닫힌 뒤 다시 확인) · D29 직접 여닫음 · ⚠️ 메가 코드 `sh.cpp`와 시험 벡터는 아직 v0.2 | 💡 결정 36 · 46 |
| [`test-plan.md`](test-plan.md) | 시험 T1~T9 · 토 T5 → T3 → T2 · 일 T1 → T9 · T6 → T4 → T7 | 🧭 |
| [`control-architecture.md`](control-architecture.md) | 현업 관제(FMCS · ISA-101 · ISA-18.2 · ALCOA+ 등) → 우리 적용안 · 토 · 일에 정할 것 (15장) | 💡 |
| [`roadmap.md`](roadmap.md) | 8개 트랙 × 5개 관문 · 정할 것 달력 · 위험 Top 10 | 🧭 |
| [`harness.md`](harness.md) · [`camera-ribbon.md`](camera-ribbon.md) · [`cut-sheet.md`](cut-sheet.md) · [`electrical-prep.md`](electrical-prep.md) | 배선 길이 · 카메라 리본 세 안 · 우드락 재단 · G1 전기 작업 순서 (3D 계산값 · 초안) | 🧭 실측 뒤 스크립트 다시 실행 |
| [`pi/common/protocol_vectors.json`](../../pi/common/protocol_vectors.json) | 시험 벡터 (메가 응답 기준) | ✅ |

## 2. 코드 — 🔍 검토 1회 고침 (2026-12-19) · 하드웨어 시험 전

| 위치 | 내용 | 확인한 것 |
|---|---|---|
| `pi/sim` | 가짜 메가 (TCP `127.0.0.1:7000`) | ✅ 시험 벡터 통과 54 · 실패 0 · 건너뜀 1 (수동 10분 · `--slow`) · 45.5초 (12/19 · 클라우드 리눅스) · 비상 정지 · 리셋 때 문 처리 |
| `pi/tools` | `proto_check` (벡터 실행 · CSV 보고서 → `pi/local/reports/`, 저장소에 안 올라감) · `serial_log` | ✅ 위와 같음 |
| `pi/common` | 메시지 형식 · 버스(LocalBus) · 토픽 · 설정 · 시각 도구 | ✅ 벡터 · collector 시험으로 함께 확인 · 메시지 검사 강화 (12/19) |
| `pi/collector` | 메가 연결 · 명령 · 기록(SQLite) · 경보 · 내보내기 | ✅ 연기 시험 통과 (2026-12-19 · 가짜 메가 · `--local-bus` · 약 75 s: samples 2266 · events 6 · agg_1m 69행 · traceback 0) · `tools.clock_check` 통과 |
| `pi/dashboard` | FastAPI 서버 · PIN 로그인 · 실시간 · 시각 맞춤 · `static/` | ✅ 화면 S1 (L1~L4 · 경보 띠 · 팀원별 PIN · 역할 · 명령 확인 · 감사 기록) · API · 로그인 · 명령 확인 (12/19 · 가짜 메가) · ⏳ 실제 브라우저 확인 필요 (jsdom만 · L1 정면 그림 빗금) · 개발: `python -m dashboard.dev` |
| `pi/deploy` | 파이 설치 · 운영 (systemd · udev `/dev/mega` · MQTT · 시각 도우미 · 핫스팟 · 사전 점검) | 🧭 사전 점검만 이 PC에서 실행 · 파이 설치는 확인 필요 |
| `pi/vision` | ArUco · 바닥 좌표 · 감지기 · 추적 · 인쇄물 · 영상 입력 | ✅ V0 코드 (`source.py` · `calibrate.py` · `evaluate.py` · `selftest.py`) · 합성 영상 재현율 0.980 · 위치 오차 중앙값 0.061m (12/19 · PC · `python -m vision.selftest`) · ⏳ 실제 카메라 · 파이 |
| `firmware/main` · `firmware/main/src/integration` | 본 코드 틀 (comm · mode · safety · servos · sh · status_led · 가짜 공기/온습도) | ✅ 호스트 빌드 ↔ 시험 벡터 통과 54 · 실패 0 · 건너뜀 1 (46.4초 · 12/19) · AVR 컴파일 플래시 25,746B (약 10%) · 전역 RAM 2,013B (약 24.6%) (avr-gcc · 가짜 공기/온습도 · 12/19) · 실제 메가 실행은 아직 |
| `firmware/integration/host-sim` | 펌웨어를 PC에서 돌리는 빌드 (TCP `127.0.0.1:7001`) · `build.py` (g++ → clang++ → zig 순서로 찾음) | ✅ zig c++ (12/18) · g++ (12/19) · ArduinoJson 6.21.6 필요 |
| `firmware/integration/servo` · `hc-sr04` · `rgb-led` | 부품 시험 스케치 | ✅ AVR 컴파일: 플래시 servo 6,990B · hc-sr04 6,808B · rgb-led 5,452B |

## 3. 돌려 보기

```bash
cd pi
python -m sim                                               # 창 1 · 가짜 메가
python -m tools.proto_check --port socket://127.0.0.1:7000  # 창 2 · 시험 벡터
python -m tools.proto_check --list                          # 시험 목록
python -m tools.proto_check --port COM5                     # 실제 메가 (T5 · 윈도우)
python -m tools.proto_check --port socket://127.0.0.1:7001  # 펌웨어 호스트 빌드
python -m dashboard.dev --set collector.port=socket://127.0.0.1:7000  # 관제 화면 → http://127.0.0.1:8080
python -m tools.verify                                      # 위 시험을 한 번에 (verify.md)
```

- 필요: Python 3.11 이상 · `pyserial` · 서버는 FastAPI · uvicorn (`pi/requirements.txt` · 비전은 `pi/requirements-vision.txt` — 2026-12-18 Windows venv에서 버전 확인, 파이 설치는 확인 필요)
- 배선 · 리본 · 재단 숫자: `python hardware/design/tools/harness.py` 등 → [`hardware/design/tools/`](../../hardware/design/tools)

## 4. 다음 할 일 (순서)

| # | 할 일 | 어디 |
|---|---|---|
| 1 | ✅ 코드 검토 1회 · 고침 (12/19) → 초안 PR을 사람이 보고 합치기 | `pi/` · `firmware/` |
| 2 | 관제 화면 S1: ✅ 서버 + 화면 · 운영 파일 (12/19) · ✅ 실제 Edge 확인 · 캡처 (12/20 · [`images/dashboard-s1/`](images/dashboard-s1)) → 남은 것: 파이에 [`pi/deploy`](../../pi/deploy) 설치 · `preflight.py` 통과 · 보류(shelve)는 실제 경보로 | `pi/dashboard` · `pi/deploy` |
| 3 | 비전 V0: ✅ `source.py` · 보정 · 평가 · 인쇄물 다시 만듦 (12/19) → ⏸ 실제 카메라 일은 보류 (12/20 결정): 인쇄물 구글 드라이브 (팀 확인 뒤) · 실제 6mm 렌즈 보정 · 설치 시간 측정 | `pi/vision` · [`vision.md`](vision.md) |
| 4 | 펌웨어: ✅ 컴파일 (12/19 다시 · 12/20 노트북 arduino-cli로도 같은 크기) → 남은 것: 실제 메가로 T5 (맨 메가 + 시험 벡터) · 워치독 자체 시험 · `lmax` · 실제 `ram` | `firmware/` · [`test-plan.md`](test-plan.md) |
| 5 | ✅ 노션 작업 5개 상태 갱신 (12/18) · 나머지는 12/22 회의 뒤 | 노션 |

## 5. 정할 것

- 12/22 회의 정리 (12/21까지 바뀐 것 · 정할 것) → [`meeting-2026-12-22.md`](meeting-2026-12-22.md)
- 12/21 AOD4184 배선 · 일체형 레버 변경부터는 `part/integration`에만 있어요 (`main`은 PR #9까지)

- [`control-architecture.md`](control-architecture.md) 15장: 전원 복귀 뒤 자동 시작? · `reset` 뒤 바로 자동? · 비상 정지 때 서보 문 · 나갈 때 퍼지 · 물리 비상 정지 버튼 · 화면 버튼 이름 · 연결 끊김 3초/5초
- ⛔ 팬 TACH 10kΩ 풀업은 **5V로** — 12V로 풀업하면 메가 핀이 망가져요 · 5V 출처는 Mega 5V + 직렬 10kΩ 제안 (결정 40 💡) · 12/22 회의에서 정하기 ([`electrical-prep.md`](electrical-prep.md) · [`harness.md`](harness.md) 10장)
- 3D와 문서가 다른 곳 (관통부 · BH1750 I2C 길이 · 어댑터 접지) → [`harness.md`](harness.md) 10장
- 12/22 회의 안건 (노션 12/22 회의 페이지 · 통합 · 관제 안건)

## 6. AI로 이어서 할 때 드는 양 (2026-12-18 · 실측 + 추정)

> 재는 법: Claude Code 대화 기록의 usage 합계 · **W = 입력 + 2 × 캐시 쓰기 + 0.1 × 캐시 읽기 + 5 × 출력** (입력 토큰으로 환산 · 가중치는 공개 API 가격 비율로 가정)

| 무엇 | W (백만) | 비고 |
|---|---|---|
| 시험 기간 작업 전체 (12/16 ~ 12/18) | 약 33 | 본 세션 약 11.6 + 에이전트 5개 약 20.7 + 기타 |
| 조사 에이전트 (출처 89개) | 4.4 | 완료 |
| 배선 · 리본 · 재단 · 전기 문서 에이전트 | 4.8 | 완료 |
| 비전 에이전트 | 4.1 | 중간에 멈춤 |
| 펌웨어 에이전트 | 3.8 | 거의 완료 |
| 파이 서버 에이전트 | 3.6 | 중간에 멈춤 |

- 주간 한도로 바꾸면: 12/18 "5% 남음" 기준 · 주간 시작 시각을 몰라 **1% ≈ 0.34 ~ 0.8M W (범위)** → 작업 전 · 뒤에 `/usage` %를 보면 정확해져요

| 남은 일 | W (백만 · 추정) | 주간 % (1% ≈ 0.6M 가정) | 시간 (추정) |
|---|---|---|---|
| 코드 검토 (code-reviewer) | 2 ~ 4 | 3 ~ 7% | 30 ~ 60분 |
| 관제 화면 S1 마무리 (서버 · 화면 · requirements · 운영) | 4 ~ 7 | 7 ~ 12% | 1 ~ 2시간 |
| 비전 V0 마무리 | 2 ~ 3 | 3 ~ 5% | 40 ~ 80분 |
| ~~펌웨어 실제 컴파일 · §12 숫자~~ ✅ 12/18 | 실제 0.2 (Sonnet · 같은 가중치) | — | 실제 3분 |
| ~~requirements · collector 연기 시험~~ ✅ 12/18 | 실제 0.16 (Sonnet) | — | 실제 3.0분 |
| 드라이브 정리 (~~노션~~ ✅ 12/18 · 실제 0.09M · 0.2분) | 0.3 ~ 1 | 1 ~ 2% | 10 ~ 20분 |
| **합계 (남은 것)** | **8.5 ~ 14.5** | **14 ~ 25%** | 반나절 |

- 12/18 실측: 작고 분명한 단위를 Sonnet 에이전트에 맡기면 **0.1 ~ 0.3M W · 몇 분** (위 추정보다 훨씬 쌈) → 큰 개발도 잘게 나누면 위 표보다 적게 들 수 있어요 · 12/18 "5% 남음" 이후 쓴 양 약 1.8M W
- 아끼는 법: **새 세션에서 시작** (이 세션은 문맥이 커서 호출 한 번에 약 3 ~ 7만 W) · 에이전트는 한 번에 1 ~ 2개 (12/17에 5개를 동시에 돌리다 5시간 한도에 걸림) · 기계적인 일(컴파일 · 정리)은 Sonnet

## 🔗 관련

- 파트 메인 → [`README.md`](README.md) · 기록 → [`LOG.md`](LOG.md) · 결정 35~39 💡 → [`docs/decisions/`](../../docs/decisions/README.md) · PR → `part/integration` → `main` #4
