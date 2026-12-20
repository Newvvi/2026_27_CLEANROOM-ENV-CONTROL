# 🔎 verify — integration 검증 안내

> 🎯 사람 · AI(Claude Code 등)가 integration 코드를 **같은 방법으로 다시 확인**하는 안내 · 👤 박지원 · 🌿 `part/integration` · 상태 🧭 (2026-12-19)

> 🤖 AI가 검증할 때: [`AGENTS.md`](../../AGENTS.md) → 이 파일 → `cd pi` → `python -m tools.verify` → 아래 "기대값"과 비교 → "변경별 검토"를 보며 코드를 읽어요. 실패하면 고치기 전에 사용자에게 알려요. 숫자는 **조건과 함께** [`LOG.md`](LOG.md)에 적어요.

## 1. 한 번에 돌리기

```bash
cd pi
python -m pip install -r requirements.txt               # 한 번 (비전까지: -r requirements-vision.txt)
python -m tools.verify                                   # 전부 · 약 3~4분
python -m tools.verify --quick                           # 비전 · AVR 빼고
python -m tools.verify --only dashboard --keep           # 한 단계만 · 로그 · 임시 DB 남기기
```

- 윈도우 PowerShell도 같아요 (`cd pi` → `python -m tools.verify`).
- 실패 0이면 끝 코드 0 · 준비물이 없으면 그 단계는 **⏭ 건너뜀** (실패 아님 · 이유가 표에 나와요).
- 시험용 PIN · 세션 키는 실행할 때마다 무작위로 만들고 저장하지 않아요 · `pi/.env`는 읽지 않아요.
- 코드 → [`pi/tools/verify.py`](../../pi/tools/verify.py) · 비전 합성 시험 → [`pi/vision/selftest.py`](../../pi/vision/selftest.py)

| 단계 | 하는 일 | 준비물 |
|---|---|---|
| `clock` | 시각 점프 회귀 시험 (`tools.clock_check`) | — |
| `vectors-sim` | 가짜 메가 ↔ 시험 벡터 55개 (`--slow` 1개 제외) | — |
| `vectors-fw` | 펌웨어를 PC용으로 빌드(`firmware/integration/host-sim`) ↔ 같은 벡터 | C++ 컴파일러 (g++ · clang++ · `pip install ziglang`) + ArduinoJson 6.21.x (`ARDUINOJSON_DIR` 또는 Arduino IDE 라이브러리) |
| `collector` | collector ↔ 가짜 메가 40초 (`--local-bus` · 임시 DB) | — |
| `dashboard` | collector + 관제 서버 ↔ 가짜 메가 → 화면 파일 · 로그인 · 역할 · 명령 · 감사 기록 | — |
| `vision` | 합성 장면 → 렌즈 보정 → 바닥 → 가짜 감지 → 추적 → V0 평가 (마커 · 고정 스탠드) | `requirements-vision.txt` |
| `avr` | 메가 본 코드 AVR 컴파일 (`arduino-cli compile --fqbn arduino:avr:mega`) | arduino-cli + `arduino:avr` 코어 + ArduinoJson · Servo 라이브러리 |

## 2. 기대값 (2026-12-19 · 클라우드 리눅스 · Python 3 · 실제 메가 · 파이 · 브라우저 아님)

| 단계 | 결과 |
|---|---|
| `clock` | 통과 |
| `vectors-sim` | 통과 54 · 실패 0 · 건너뜀 1 · 약 45초 |
| `vectors-fw` | 빌드 OK (g++ · ArduinoJson 6.21.6) · 통과 54 · 실패 0 · 건너뜀 1 · 약 46초 |
| `collector` | 40초 · samples 1,209 · agg_1m 66 · events 6 · traceback 0 |
| `dashboard` | 화면 파일 · `/api/health` 200 · 로그인 없이 · 틀린 PIN 거절 · operator 목표값 403 · engineer `mode manual` · `mode auto` · `estop` · `reset` → done · 감사 기록 200 |
| `vision` | 마커 · 고정 스탠드 모두 재현율 0.980 · 정밀도 1.000 · 위치 오차 중앙값 0.061m · p90 0.095m (합성 · 가짜 감지기) |
| `avr` | 이 PC엔 arduino-cli가 없어 건너뜀 → 같은 날 avr-gcc 직접 빌드로 플래시 25,746B (약 10%) · 전역 RAM 2,013B (약 24.6%) (가짜 공기/온습도) |

### 2-1. 노트북에서 다시 (2026-12-20 · 윈도우 11 · Python 3.11 · 실제 메가 · 파이 아님)

| 단계 | 결과 |
|---|---|
| `clock` | 통과 |
| `vectors-sim` | 통과 54 · 실패 0 · 건너뜀 1 · 45.4초 |
| `vectors-fw` | 빌드 OK (zig c++ · ArduinoJson 6.21.6) · 통과 54 · 실패 0 · 건너뜀 1 · 46.0초 |
| `collector` | 40초 · samples 1,152 · agg_1m 36 · events 5 · traceback 0 |
| `dashboard` | 클라우드와 같음 (전부 통과) |
| `vision` | 클라우드와 같은 숫자 (재현율 0.980 · 정밀도 1.000 · 중앙값 0.061m · p90 0.095m) |
| `avr` | ✅ arduino-cli 1.6.0 · `arduino:avr` 1.8.8 · 플래시 25,746B (10%) · 전역 RAM 2,013B (24%) |

→ 7단계 모두 실패 0. 노트북에선 `vectors-fw`에 C++ 컴파일러(`pip install ziglang`)와 `ARDUINOJSON_DIR`, `vision`에 `requirements-vision.txt`가 필요해요 (없으면 ⏭ 건너뜀).

숫자가 조금 다른 건 괜찮아요 (samples는 시간 · PC에 따라). **실패 0 · 시험 벡터 실패 0**이 기준이에요.

## 3. 변경별 검토 (2026-12-19 · `integration/review-s1-v0`)

| 커밋 주제 | 볼 곳 | 확인할 것 |
|---|---|---|
| 메가 본 코드 고침 | `firmware/main/src/integration/framework.h`(`ms_passed`) · `sh.cpp` · `comm.cpp` · `mode.cpp` · `servos.cpp` · `main.ino` | `millis()` 넘침에도 시간 비교가 맞는지 · 에어샤워 문 열림 대기 `SH_PREP_MS` 초과 → 다른 문 닫고 `seq_timeout` · 거리 NaN을 "나감"으로 보지 않음 · 같은 id 비상 정지도 실행 · 워치독 자체 시험(`.noinit` 표시) |
| 파이 메시지 · collector · 가짜 메가 | `pi/common/protocol.py` · `protocol_vectors.json`(새 벡터 4개: `estop_out_open_enter` · `estop_out_open` · `reset_out_open` · `doors_closed_after_out_reset`) · `pi/collector/historian.py` · `service.py` · `alarms.py` · `pi/sim/fake_mega.py` | 메시지 검사 (src · 숫자 · 길이) · 시각 보정이 두 번 적용되지 않는지 · 1분 집계 합치기 · 재연결 때 묵은 경보 정리 · 가짜 메가와 펌웨어가 같은 벡터를 통과 |
| 관제 화면 S1 | `pi/dashboard/static/` (`index.html` · `app.js` · `app.css` · `zones.json`) · `auth.py` · `app.py` · `dev.py` | 회색 바탕 L1~L4 · 경보 띠 · 팀원별 PIN(`CR_OPERATOR_PINS`) · engineer만 목표값 · 위험 명령 확인 창 · `/test`는 예전 API 시험 페이지 |
| 비전 V0 | `pi/vision/source.py` · `pipeline.py` · `detector.py` · `calibrate.py` · `evaluate.py` · `selftest.py` | 영상 입력(사진 폴더 · 영상 · 웹캠 · picamera2) · 감지기 비율 유지 · 평가 기준 (vision.md 9장) |
| 파이 설치 · 운영 | `pi/deploy/` | systemd 경로 · 사용자 · udev ID(2341:0042 · 2341:0010) · `cr-settime` 범위 검사 · mosquitto 리스너 · 비밀이 `.env`에만 있는지 |

## 4. 아직 확인 안 된 것 (하드웨어 · 실제 환경)

- [ ] **T5** 실제 메가에 올려 시험 벡터 (`python -m tools.proto_check --port COM5`) · 워치독 자체 시험 · `lmax` · 실제 `ram` → [`test-plan.md`](test-plan.md)
- [x] **실제 브라우저**로 관제 화면 — 2026-12-20 노트북 Edge · 아래 5장 · 캡처 [`images/dashboard-s1/`](images/dashboard-s1)
- [ ] **파이 설치**: [`pi/deploy/README.md`](../../pi/deploy/README.md) 순서대로 → `python3 deploy/preflight.py` 통과 · 재부팅 뒤 서비스 자동 시작 · 핫스팟 접속
- [ ] **비전 실제**: 6mm 렌즈 보정 · 인쇄 매트 · 사람 · 파이 4 FPS · 설치 시간 (V0 7번째 기준)
- [x] arduino-cli로 `avr` 단계 — 2026-12-20 노트북 · 2-1장
- [ ] 토 · 일에 정할 것 → [`control-architecture.md`](control-architecture.md) 15장

## 5. 실제 브라우저 확인 (사람 · 5분)

```bash
cd pi
python -m sim                                                         # 창 1 · 가짜 메가
python -m dashboard.dev --set collector.port=socket://127.0.0.1:7000  # 창 2 → http://127.0.0.1:8080
```

- 창 2 전에 시험 PIN: PowerShell `$env:CR_OPERATOR_PINS="eng:2580:engineer,op:1470"` · bash `export CR_OPERATOR_PINS=eng:2580:engineer,op:1470` (리셋 · 목표값은 eng · 시험 뒤 지우기 · 12/20부터 공유 PIN은 운영자 권한)
결과 (2026-12-20 · 노트북 Edge · Playwright로 조작 · 가짜 메가 · 시험 PIN은 끝난 뒤 지움) → 캡처 [`images/dashboard-s1/`](images/dashboard-s1)

- [x] L1 정면 그림 — 빗금 · 색 정상 (Edge에서 검은 상자 없음)
- [x] 경보 띠 · 확인(ack): 리셋 뒤 "복귀 · 미확인 1" → "모두 확인" → 미확인 0 · ① 처음 표시
- [ ] 보류(shelve): 높음(1) 경보는 버튼이 막혀 있음(설계대로). 가짜 메가로 중간 · 낮음 경보를 만들 수 없어 실제 보류는 아직 → 메가 · 센서 시험 때
- [x] 로그인 창 · 수동 ↔ 자동 · 정지 요청 확인 창 → 비상 정지 화면 → 리셋 → 자동 (모두 done)
- [x] L2 구역 · L3 추세 그래프 · CSV 내보내기(200 · `text/csv`) · L4 진단 (시스템 · 감사 기록)
- [x] 휴대폰 폭(390px) 가로 넘침 0px · 겹침 없음 · 콘솔 오류 0
- 고친 것 (12/20): 휴대폰 시간선 "이벤트 · 감사" 칸이 한 글자씩 줄바꿈 → 줄바꿈 없음 · 고른 탭이 화면 밖 → 보이게 스크롤 · `favicon` 404 → 빈 아이콘 · 시각 출처 `assumed` 영어 그대로 → "가정 · NTP 모름"

## 🔗 관련

- 인계 → [`handoff.md`](handoff.md) · 기록 → [`LOG.md`](LOG.md) · 시험 계획 → [`test-plan.md`](test-plan.md) · 메시지 형식 → [`interface.md`](interface.md)
