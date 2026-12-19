# 🤖 AGENTS.md — AI 작업 안내

> 이 저장소에서 일하는 **모든 AI**(Claude · Codex · Cursor · Copilot · Gemini 등)가 가장 먼저 읽는 파일이에요. 사람이 읽어도 같은 내용이에요.
> 규칙이 바뀌면 **이 파일 하나만** 고쳐요. `CLAUDE.md` · `GEMINI.md` · `.github/copilot-instructions.md`는 이 파일을 가리키기만 해요.

## 1. 프로젝트 한 줄

반도체 클린룸 축소 모델에서 🌬 차압 · 🌡 온도 · 💧 습도 · 🌫 미세먼지를 측정하고 자동으로 유지하는 시스템이에요. Arduino Mega 2560(측정 · 구동) + Raspberry Pi 4(기록 · 판단 · 웹 관제). 팀 1210, 3명.

## 2. 파트 — 이 이름이 브랜치 · 폴더 · 커밋 · 라벨에서 모두 같아요

| 파트 | 뜻 | 담당 (GitHub) | 브랜치 | 🏠 집 | 💻 코드 | 📊 데이터 |
|---|---|---|---|---|---|---|
| `air-clean` | 🌬 공기·청정 — 차압 · 팬 · 필터 · 먼지 · 가스 | 임건우 (`ygw2357`) | `part/air-clean` | [`parts/air-clean/`](parts/air-clean) | `firmware/air-clean/` | `data/air-clean/` |
| `temp-humid` | 🌡 온습도 — 제습 · 재가열 · 가습 · 온습도 센서 | 허남현 (`namhyon0-star`) | `part/temp-humid` | [`parts/temp-humid/`](parts/temp-humid) | `firmware/temp-humid/` | `data/temp-humid/` |
| `integration` | 🧩 통합·관제 · 전체 관리 — 파이 · 관제 · 출입 · 전기 · 구조 | 박지원 (`Newvvi`) | `part/integration` | [`parts/integration/`](parts/integration) | `firmware/integration/` · `firmware/main/` · `pi/` | `data/integration/` |
| `common` | 공통 — 전원 · 배선 · 부품 · 핀 · 결정 | 박지원 관리, 모두 자기 줄 | 각자 자기 브랜치에서 | — | `hardware/` · `docs/` | — |

> 누구의 작업인지 모르면 먼저 물어보세요: "어느 파트(`air-clean` · `temp-humid` · `integration`)인가요?"

## 3. 지도 — 무엇을 찾나 → 어디

| 찾는 것 | 위치 |
|---|---|
| 파트의 범위 · 현재 상태 · 다음 할 일 | `parts/<파트>/README.md` |
| 파트의 진행 기록 | `parts/<파트>/LOG.md` |
| 부품 하나를 시험하는 스케치 | `firmware/<파트>/<부품>/<부품>.ino` |
| 메가 통합 본 코드 | `firmware/main/main.ino` · 파트 모듈은 `firmware/main/src/<파트>/` |
| 라즈베리파이 코드 | `pi/` (`collector` · `dashboard` · `access` · `camera` · `vision`) |
| 핀 번호 | `hardware/pinmap.md` |
| 전원 · 배선 · 켜고 끄는 순서 | `hardware/power.md` · `docs/images/wiring_v*.png` |
| 부품 (보유 · 구매 · 학교 요청) | `hardware/bom.md` |
| 3D 설계 데이터 · 도구 | `hardware/design/` · `docs/3d/` |
| 팀이 정한 것과 바뀐 흐름 | `docs/decisions/README.md` |
| 측정 데이터 샘플 | `data/<파트>/` (원본은 구글 드라이브) |
| 단계별 변경 요약 | `CHANGELOG.md` |
| integration 코드 검증 (한 번에) | `parts/integration/verify.md` · `cd pi` → `python -m tools.verify` |
| 사람용 작업 안내 | `CONTRIBUTING.md` · `docs/getting-started.md` |

일정 · 할 일 · 역할은 팀 노션에 있어요(AI는 열 수 없음). 사용자가 노션 작업 ID를 알려 주면 커밋 · PR에 적어요.

## 4. 작업 순서

### ▶️ 시작할 때

1. 이 파일 → `parts/<파트>/README.md` → `parts/<파트>/LOG.md` 최근 기록 3개를 읽어요.
2. 내 브랜치로 바꾸고 main의 최신 내용을 합쳐요.

```bash
git switch part/<파트>
git pull
git fetch origin && git merge origin/main
```

### ✏️ 작업할 때

- **내 파트 폴더만** 고쳐요. 다른 파트 폴더는 읽기만 해요.
- 공통 파일(`hardware/` · `docs/decisions/` · `README.md`)은 **내 파트 줄만** 고치고, PR 설명에 적어요.
- 핀을 바꾸면 `hardware/pinmap.md`와 배선도를 함께 고치고 박지원에게 확인받아요.

### ⏹ 끝날 때

1. `parts/<파트>/LOG.md` **맨 위**에 기록을 추가해요 (5장 형식).
2. `parts/<파트>/README.md`의 "📍 현재 상태"를 고쳐요.
3. 바뀐 파일 목록을 사용자에게 보여 주고 확인받은 뒤 커밋 → `git push` (내 브랜치로).
4. 한 단위가 끝났거나 정기 회의 날이면 PR을 열어요: `part/<파트>` → `main`.

## 5. 형식

### 커밋 메시지 — `종류(파트): 무엇을 했는지` (한국어)

| 종류 | 언제 |
|---|---|
| `feat` | 새 기능 · 새 스케치 |
| `fix` | 고침 |
| `test` | 시험 코드 · 시험 결과 |
| `data` | 측정 데이터 샘플 |
| `docs` | 문서 · 기록 |
| `chore` | 정리 · 설정 |

예: `feat(air-clean): SDP810 차압 값 읽기` · `docs(temp-humid): 기화식 가습 시험 기록`

### LOG.md 기록 — 최신이 맨 위

```markdown
## 2026-12-21 · 제목
- 한 일:
- 왜:
- 결과: 숫자 + 조건 (센서 · 시간 · 장소)
- 다음:
```

### 이름

- 폴더 · 파일: 영어 소문자 + 하이픈 (`sdp810`, `fan-pwm`)
- 아두이노 스케치: **폴더 이름 = `.ino` 이름** (`sdp810/sdp810.ino`) — Arduino IDE 규칙
- 스케치 맨 위 주석: 목적 · 사용 핀 · 담당 · 날짜
- 데이터: `YYYYMMDD_<부품>_<조건>.csv`, 첫 줄은 단위를 붙인 열 이름 (`time_s,pm25_ugm3`)
- 문서는 한국어, 코드 식별자는 영어, 주석은 한국어 가능

### 새 폴더를 만들면

같은 모양의 `README.md`를 둬요 (아두이노 스케치 폴더는 `.ino` 맨 위 주석으로 대신):

```markdown
# <아이콘> <폴더 이름>

> 🎯 목적 · 👤 담당 · 🌿 브랜치

## 📂 내용
| 위치 | 내용 |

## 🔗 관련
```

## 6. 지켜야 할 것

- 숫자는 **조건과 함께** 적어요. 직접 확인하지 않은 값은 `(추정)` · `(확인 필요)`로 표시해요.
- 결정 로그(`docs/decisions/`)에는 **💡 제안**으로만 추가해요. ✅ 확정은 회의 뒤 사람이 바꿔요.
- 이전 결정 · 기록은 지우지 않아요. 바뀌면 새 번호 · 새 기록을 추가해요.
- 팀이 정하지 않은 목표 수치 · 역할을 사실처럼 쓰지 않아요.

## 7. 하지 않는 것

- ⛔ `main`에 직접 push · force push · 브랜치 삭제 (보호 규칙으로 막혀 있어요)
- ⛔ 다른 파트 폴더 수정
- ⛔ 비밀번호 · 와이파이 · 키 · 개인 정보 올리기 (`.env`는 무시돼요)
- ⛔ 큰 파일 (영상 · 원본 데이터 · zip) — 구글 드라이브로
- ⛔ squash · rebase로 main에 합치기 — **merge commit만** (파트 브랜치는 계속 쓰기 때문)
