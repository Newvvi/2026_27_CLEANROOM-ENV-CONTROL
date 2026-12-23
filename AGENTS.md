# AGENTS.md: 이 저장소에서 일하는 규칙

AI(Claude, Codex, Cursor, Copilot, Gemini)가 작업 전에 읽는 파일이에요. 사람에게도 같은 규칙이에요. 규칙은 **이 파일 하나에만** 적어요. `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`는 이 파일을 가리키기만 해요.

## 1. 프로젝트

반도체 클린룸의 축소 모형에서 차압, 온도, 습도, 먼지를 재고 자동으로 유지하는 시스템이에요. Arduino Mega 2560이 재고 바로 제어하고, Raspberry Pi 4가 기록하고 웹 화면으로 보여 줘요. 벤처창업동아리(1210)의 3명이 만들어요.

**1차 제작 목표:** 온도 21 ± 1°C, 습도 45 ± 5%, 차압 바깥보다 +10~15Pa. 시험하며 조정할 수 있고, 바꾸는 것은 팀이 정해요.

처음이면 [`README.md`](README.md)로 전체를 보고, 작업할 파트의 `README.md`와 `LOG.md`를 읽어요.

## 2. 파트

이름이 브랜치, 폴더, 커밋에서 모두 같아요.

| 파트 | 담당 (GitHub) | 맡은 것 | 고치는 폴더 |
|---|---|---|---|
| `air-clean` | 임건우 (`ygw2357`) | 차압, 팬, 필터, 먼지와 가스 센서 | `parts/air-clean/`, `firmware/air-clean/`, `firmware/main/src/air-clean/`, `data/air-clean/` |
| `temp-humid` | 허남현 (`namhyon0-star`) | 제습, 재가열, 가습, 온습도 센서 | `parts/temp-humid/`, `firmware/temp-humid/`, `firmware/main/src/temp-humid/`, `data/temp-humid/` |
| `integration` | 박지원 (`Newvvi`) | 전체 관리, 관제, 에어샤워실, 전기, 구조 | 나머지 전부 (`parts/integration/`, `firmware/main/`, `firmware/integration/`, `pi/`, `hardware/`, `docs/`) |

- 어느 파트 일인지 모르면 **먼저 물어요**: "어느 파트(`air-clean`, `temp-humid`, `integration`)인가요?"
- 다른 파트의 폴더는 읽기만 해요.
- `hardware/`, `docs/`, `README.md`는 함께 쓰는 곳이에요. 다른 파트는 자기 줄만 고치고 PR에 적어요. 리뷰할 사람은 [`CODEOWNERS`](.github/CODEOWNERS)가 정해요.

## 3. 어디에 무엇이 있나

같은 값은 **한 곳에만** 적고 다른 곳에서는 링크해요. 아래가 그 한 곳이에요.

| 찾는 것 | 원본 |
|---|---|
| 목표 숫자, 경보 기준과 까닭 | [`docs/process-basis.md`](docs/process-basis.md) |
| 제어 규칙, 정지, 고장 때 동작, 화면, 권한 | [`docs/control-system.md`](docs/control-system.md) |
| 리턴 플랩 (차압 맞추기) | [`parts/air-clean/return-flap.md`](parts/air-clean/return-flap.md) |
| 가습, 재가열, TEC1-12706을 끄는 기준 | [`parts/temp-humid/temp-humid-control.md`](parts/temp-humid/temp-humid-control.md) |
| 에어샤워실과 문 순서 | [`parts/integration/air-shower.md`](parts/integration/air-shower.md) |
| 센서 이름(S1~S15), 자리, 보정 | [`docs/sensors.md`](docs/sensors.md) |
| 메가와 파이가 주고받는 메시지 | [`docs/interface.md`](docs/interface.md) |
| 카메라로 사람 위치 찾기 | [`parts/integration/vision.md`](parts/integration/vision.md) |
| 시험하는 법, 통과 기준 | [`docs/verify.md`](docs/verify.md) |
| 핀 번호 | [`hardware/pinmap.md`](hardware/pinmap.md) |
| 전원과 배선, 켜고 끄는 순서 | [`hardware/power.md`](hardware/power.md) |
| 부품과 고른 까닭 | [`hardware/bom.md`](hardware/bom.md) |
| 치수, 3D, 도면을 만드는 곳 | [`hardware/design/`](hardware/design) |
| 메가 코드의 구조와 모듈 약속 | [`firmware/main/README.md`](firmware/main/README.md) |
| 라즈베리파이 코드 | [`pi/README.md`](pi/README.md) |
| 정한 것과 까닭 | [`docs/decisions/README.md`](docs/decisions/README.md) |
| 파트의 지금 상태, 진행 기록 | `parts/<파트>/README.md`, `parts/<파트>/LOG.md` |
| 판마다 바뀐 것 | [`CHANGELOG.md`](CHANGELOG.md) |

일정, 할 일, 회의록은 팀 노션에, 사진과 원본 데이터는 팀 드라이브에 있어요. 둘 다 팀 전용이에요.

## 4. 작업 순서

**시작할 때**

```bash
git switch part/<파트>
git pull
git fetch origin && git merge origin/main
```

그다음 `parts/<파트>/README.md`와 `LOG.md`의 최근 기록 3개를 읽어요.

**작업할 때**

- 시킨 것만 해요. 더 고치면 좋을 것을 찾으면 고치지 말고 알려요.
- 값이 서로 다르면 3장의 원본을 따르고, 다른 쪽을 고쳐요. 원본끼리 다르거나 무엇이 맞는지 모르면 물어요.
- 바꾸면 **함께 고칠 것**이 있어요.

| 바꾼 것 | 함께 고칠 것 |
|---|---|
| 핀 | `hardware/pinmap.md`, `firmware/main/src/integration/config.h`, `hardware/design/gen_wiring.py`, `hardware/design/gen_pinmap.py`. 박지원에게 확인 |
| 치수, 부품 자리 | `hardware/design/gen_design.js`를 고친 뒤 `python3 hardware/design/make_all.py` |
| 메시지 형식 | `docs/interface.md`, `pi/common/protocol.py`, `pi/common/protocol_vectors.json`, 메가의 통신 코드 |
| 센서 추가, 삭제 | `docs/sensors.md`, `hardware/pinmap.md`, `hardware/bom.md` |
| 파일 이름, 자리 | 그 파일을 가리키는 링크 전부 (`git grep <옛 이름>`이 0이 될 때까지) |

**끝날 때**

1. 확인해요: `python3 hardware/design/make_all.py --check` (설계), `cd pi && python -m tools.verify` (코드). 무엇을 돌렸고 무엇을 못 돌렸는지 그대로 말해요.
2. `parts/<파트>/LOG.md` 맨 위에 기록하고 `README.md`의 "지금 상태"를 고쳐요.
3. 바뀐 파일을 사람에게 보여 주고, 확인받은 뒤 커밋하고 자기 브랜치로 push해요. 올리면 [GitHub 자동 검사](docs/verify.md#올리면-github이-돌리는-검사)가 돌아요. ✗가 뜨면 까닭을 보고 고쳐요.
4. 한 덩어리가 끝났거나 정기 회의 날이면 `part/<파트>` → `main` PR을 열어요.

## 5. 브랜치와 합치기

| 브랜치 | 규칙 |
|---|---|
| `main` | 바깥에 보이는 정리본. PR로만 합치고 승인 1명이 필요해요 |
| `part/<파트>` | 담당이 계속 쓰는 브랜치. 지우거나 강제로 덮어쓰지 않아요 |
| `work/<파트>-<주제>` | 잠깐 쓰고 지우는 브랜치. `part/air-clean/...` 같은 이름은 Git이 만들지 못해서 `work/`로 시작해요 |

합칠 때는 **merge commit만** 써요. 파트 브랜치를 계속 쓰기 때문에 squash나 rebase로 합치면 다음에 충돌이 나요.

## 6. 형식

**커밋과 PR 제목:** `종류(파트): 무엇을 했는지`. 한국어로 적어요. 예: `feat(air-clean): SDP810 차압 값 읽기`

| `feat` | `fix` | `test` | `data` | `docs` | `chore` |
|---|---|---|---|---|---|
| 새 기능, 새 스케치 | 고침 | 시험 코드, 결과 | 측정 샘플 | 문서, 도면 | 정리, 설정 |

**LOG.md:** 최신이 맨 위예요.

```markdown
## 2026-12-21

- **한 일:** 결과는 숫자와 잰 조건(센서, 시간, 장소)을 함께
- **왜:** 정한 까닭. 결정 번호가 있으면 번호
- **다음:** 이어서 할 것
```

**이름**

- 폴더와 파일은 영어 소문자와 하이픈으로 적어요 (`fan-pwm`). 파이썬 파일은 밑줄을 써요.
- 파일 이름에 버전이나 날짜를 넣지 않아요. 옛 판은 git 기록에 있어요.
- 아두이노 스케치는 폴더 이름과 `.ino` 이름이 같아야 열려요 (`sdp810/sdp810.ino`). 맨 위 주석에 목적, 핀, 담당, 날짜를 적어요.
- 측정 데이터는 `YYYYMMDD_<부품>_<조건>.csv`이고, 첫 줄은 단위를 붙인 열 이름이에요 (`time_s,dp_pa`).

**결정 기록**

- 새 결정은 다음 번호로 추가하고 상태는 **제안**으로 적어요. **확정은 사람이** 정한 뒤에만 써요. 확정도 "지금 이 방향으로 간다"는 뜻이라, 재 보고 바뀔 수 있어요.
- 옛 결정은 지우거나 고쳐 쓰지 않아요. 바뀌면 새 번호를 달고 옛 줄에 `→ 새 번호`를 적어요.

**설계 버전:** 구조나 배선이 바뀌면 `gen_design.js`의 `REV`를 올리고, `CHANGELOG.md`에 바뀐 것과 결정 번호를 적어요. "바뀐 것 목록" 문서를 따로 만들지 않아요.

## 7. 문서 쓰는 법

- 한 번 읽고 이해되게 써요. 문서의 첫 두 문장에는 무엇을 다루고 언제 쓰는 문서인지 적어요.
- **글의 목표나 요청받은 말을 문구로 옮겨 적지 않아요.** "쉬운 소개", "쉽게 말하면", "궁금하면 여기로", "개발자라면"처럼 문서나 읽는 사람을 설명하는 말은 빼요. 하는 일을 바로 적고, 다음 글로는 제목의 순서와 문장 속 링크로 이어요.
- 한국어 "해요" 말투로 짧게 써요. 어려운 말은 처음 나올 때 괄호로 풀어요. 아이콘은 폴더 `README.md`의 제목에만 하나 써요.
- 숫자는 **조건과 함께** 적어요. 재지 않은 값에는 `(계산)`, `(추정)`, `(확인 필요)`를 붙여요. 없는 시험 결과를 지어내지 않아요.
- 아직 코드에 없는 기능을 되는 것처럼 쓰지 않아요. "정함, 코드는 아직"이라고 적고 [`docs/interface.md` 12장](docs/interface.md#12-코드에-아직-없는-것)에 올려요.
- 전기 이야기는 **정확한 부품 이름**으로 적어요. "모듈", "펠티어 쪽" 같은 말은 쓰지 않아요 (TEC1-12706 소자인지, 쿨링 키트 JK-A-CH1의 팬인지). 배선은 + 쪽과 − 쪽을 나눠 적고, 다이오드 같은 부품은 어느 선의 어디에 붙는지 적어요.
- 부품은 지금 쓰는 것과 고른 까닭 한 줄만 적어요. 탈락한 후보 비교는 남기지 않아요.
- 동아리 이름은 **벤처창업동아리(1210)** 로 적어요. "1210"만 쓰지 않아요.
- **첫 화면(`README.md`)에는 세 가지만** 둬요: 프로젝트의 큰 틀, 온도·습도·기압을 지키는 방법, 파트와 문서로 가는 길. 소개는 부품 이름 대신 일상 말로 써요. 출입 순서, 관제 화면 캡처, 진행 상황처럼 바뀌는 것은 넣지 않아요.
- **한 파트의 로직과 그림은 `parts/<파트>/`에** 둬요. 파트 `README.md`는 하는 일 한 문장, 그림, 일상 말로 푼 동작 순서로 시작하고, 숫자와 부품은 그 아래에 적어요.
- 새 폴더에는 무엇이 들었는지 적은 `README.md`를 둬요 (스케치 폴더는 `.ino`의 맨 위 주석으로 대신).
- 새 문서를 만들기 전에 3장의 원본에 넣을 수 있는지 먼저 봐요. GitHub 쓰는 법이나 회의록은 저장소에 두지 않아요.
- `docs/images/`와 `docs/3d/`의 그림과 3D, `harness.md`와 `cut-sheet.md`의 자동 표는 손으로 고치지 않아요. 만드는 스크립트를 고쳐요.
- `docs/`는 GitHub Pages로 공개돼요. 3D 주소가 바뀌지 않게 `docs/3d/`의 자리와 이름을 유지해요.

## 8. 하지 않는 것

- `main`에 직접 push, force push, 파트 브랜치 삭제
- 비밀번호, PIN, 와이파이, API 키, 개인 정보 올리기. `pi/.env`에만 적어요 (git이 무시해요)
- **구글 드라이브와 노션의 주소나 ID 적기.** 이 저장소는 누구나 봐요. "팀 드라이브", "팀 노션"이라고만 적어요
- 영수증 사진, 주문 번호, 영상, 원본 데이터, zip 올리기. 팀 드라이브에 둬요
- 안전 규칙(두 문 인터록, 과열과 누수 막기, 정지)을 메가 밖으로 옮기거나 시험 없이 바꾸기
- 220V를 직접 배선하는 방법 안내하기. 220V는 완제품 어댑터와 멀티탭으로만 써요
