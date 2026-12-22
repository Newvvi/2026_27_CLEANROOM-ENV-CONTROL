# 🧊 3D 설계 도구

클린룸 3D 배치를 돌려 보고 **컴퓨터에서 편집**하는 도구예요. (설계 v4)
Claude 계정이 없어도 쓸 수 있어요. 외부 서버 없이 **파일 하나**로 동작해요.

## ▶️ 여는 방법 (3가지)

| 방법 | 어떻게 | 언제 |
|---|---|---|
| 🌐 **웹 주소** (GitHub Pages) | `https://newvvi.github.io/2026_27_CLEANROOM-ENV-CONTROL/3d/cleanroom_3d_editor.html` | 휴대폰 · 컴퓨터 모두 · 항상 최신 · ✅ 설정 완료 |
| 💻 **파일 내려받기** | [`cleanroom_3d_editor.html`](cleanroom_3d_editor.html) → Raw로 내려받기 → 크롬에서 더블클릭 | 컴퓨터 · 설정 없이 바로 |
| 📁 드라이브 | `04_도면_최신본`의 `3D설계도구_v4.html` 내려받기 | 컴퓨터 |

> GitHub 파일 화면에서는 HTML이 그림으로 열리지 않아요. 내려받거나 웹 주소로 열어요.

## ✅ 웹 주소 설정 (완료)

GitHub **Settings → Pages**에서 **main / docs** 로 켜 두었어요. 저장소가 **공개**라서 주소를 아는 사람은 누구나 볼 수 있어요.

## 🧩 화면 규칙

| 기기 | 동작 |
|---|---|
| 📱 휴대폰 | **보기 전용** · 저장소의 최신 설계(`design_latest.json`)가 자동으로 떠요 |
| 💻 컴퓨터 | 편집 가능 · 브라우저에 자동 저장 · 「저장소 최신본 불러오기」 버튼 (웹 주소로 열었을 때) |

## ✏️ 편집한 설계를 팀과 나누기

1. 도구에서 **JSON 내려받기**
2. 새 버전 이름으로 [`hardware/design/`](../../hardware/design)에 올리기 (예: `design_v3.9.json`)
3. 같은 내용을 **`docs/3d/design_latest.json`**에도 덮어쓰기 → 팀원 휴대폰과 「저장소 최신본 불러오기」에 반영
4. 큰 변경이면 [`docs/decisions/`](../decisions)에 한 줄 추가

> 도구 안의 「팀 저장본」 버튼은 Claude에서 열었을 때만 보여요. 저장소 방식에서는 쓰지 않아요.

## 📁 관련 파일

| 파일 | 내용 |
|---|---|
| [`design_latest.json`](design_latest.json) | 지금 기준 최신 설계 (휴대폰이 읽는 파일) |
| [`hardware/design/design_v4.json`](../../hardware/design/design_v4.json) | v4 보관본 (v3.8 · v3.7 · v3.6 · v3.5 · v3.4 · v3.3 파일도 같은 폴더에 있어요) · 글자라서 GitHub에서 변경 내용을 비교할 수 있어요 |
| [`hardware/design/gen_design_v4.js`](../../hardware/design/gen_design_v4.js) | 설계 데이터 생성 스크립트 (three.js 필요 · 실행하면 `seed.json`) · 맨 위 치수 값만 바꾸면 전체가 따라 움직여요 |
| [`docs/images/overview_v4.png`](../images/overview_v4.png) | 정면도 · 측면도 미리보기 (v4) · 설계 JSON에서 [`overview.py`](../../hardware/design/tools/overview.py)로 만들어요 (`python3 hardware/design/tools/overview.py`) · 옛 그림 `overview_v3.4.png` · `overview_v3.6.png` · `overview_v3.7.png` · `overview_v3.8.png`는 기록으로 남김 |

## 🗒 버전 규칙

바꿀 때마다 버전을 올려요 (v3.8 → v4 → v4.1 · v4는 바뀐 것이 커서 박지원이 올린 번호이고, 규격 확정은 회의와 실측 뒤). 버전을 올리면 정면도 · 측면도도 `overview.py`로 다시 만들어요.

> **v4 (12/22 · [결정 45 ~ 49](../decisions/README.md) 💡)** · 구역 치수는 v3.8 그대로
> - 리턴 플랩: 가운데에서 3mm 비킨 축 + 아래 스토퍼 · 구멍 6 × 5 ×3 (앞 2 · 뒤 1) → [그림 설명](../../parts/integration/return-flap.md)
> - 출입: 나가기 RC522 #2 · 문 위 안내 LED #2 · #3 · 초음파 자리 옮김 · 서는 자리 표시 → [순서 v0.3](../../parts/integration/air-shower.md)
> - 에어샤워 팬 흡입구 Ø11 + 부직포 · 외부 HQ 카메라(30번 · 처음에는 숨김) · 라즈베리 파이 4 · Mega 2560 · 멀티탭 자리
> - 뺀 것: 장비 모형 M1 ~ M5 · 사람 · 카메라 리본 선(25번). 예전 모습은 `design_v3.8.json`에 남아 있어요
> - v3.8 때 컴퓨터에 자동 저장한 작업은 덮어쓰지 않고 남겨 둠
>
> v3.8 (12/22): **펠티어 키트 JK-A-CH1 ×2 + TEC1-12706 ×2 실제 치수** ([결정 43](../decisions/README.md)) · 키트마다 큰 팬 · 작은 팬 · 상단 오른판 아크릴 5T와 ㄴ자 앵글 💡 · 구역 치수는 v3.7 그대로 · 컴퓨터 자동 저장 키를 새로 바꿔서 v3.7 때 저장한 작업은 덮어쓰지 않고 남겨 둠

> v3.7 (12/22): **하부 리턴 높이 8cm · 재순환 주름관 안지름 7cm** ([결정 42](../decisions/README.md) 💡) · 순환 팬 없음 · 바닥 바늘구멍 · 에어샤워 먼지 받이 뺌 · 에어샤워 배기구 10×2 · 주름관 위쪽 납작 구멍 + 변환 상자 · 안쪽 전체 높이 72.5 · 컴퓨터 자동 저장 키를 새로 바꿔서 v3.6 때 저장한 작업은 덮어쓰지 않고 남겨 둠

> v3.6 (12/21): **청정 구역(B) 24 × 20 × 20 기준으로 전체 재설계** ([결정 41](../decisions/README.md)) · HEPA · 팬 판 · 타공판 · 에어샤워 · 상자 깊이 20 · 문 10×14 · 장비 · 센서 자리 다시 맞춤 · 상류 챔버 높이 35와 안쪽 장치는 그대로 · 컴퓨터 자동 저장 키를 새로 바꿔서 v3.5 때 저장한 작업은 덮어쓰지 않고 남겨 둠

> v3.5 (12/16): 22번 카메라 역할 표시 (영상만 · 사람 감지는 외부 HQ 카메라) · 25번 카메라 리본 경로 추가 (직선 약 74cm · [결정 34](../decisions/README.md) 💡) · 구조 변화 없음
