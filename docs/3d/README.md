# 🧊 3D 설계 도구

클린룸 3D 배치를 돌려 보고 **컴퓨터에서 편집**하는 도구예요. (설계 v3.3)

## ▶️ 여는 방법

1. [`cleanroom_3d_editor.html`](cleanroom_3d_editor.html)을 **Raw로 내려받기**
2. 크롬에서 파일을 더블클릭

> GitHub 화면에서는 HTML이 그림으로 열리지 않아요. 꼭 내려받아서 열어요.
> 외부 서버 없이 파일 하나로 동작해요.

## ✏️ 편집 · 저장

| 기능 | 방법 |
|---|---|
| 이동 · 크기 · 회전 | `W` `E` `R` 키 · 오른쪽 패널 숫자 입력 |
| 복제 · 삭제 · 되돌리기 | `Ctrl+D` · `Delete` · `Ctrl+Z` |
| 저장 | 브라우저에 자동 저장 · **JSON 내려받기**로 백업 |

편집한 설계는 JSON으로 내려받아 [`hardware/design/`](../../hardware/design)에 버전 이름으로 올려요.
(예: `design_v3.4.json`) → 도구의 **JSON 불러오기**로 다시 열 수 있어요.

## 📁 관련 파일

| 파일 | 내용 |
|---|---|
| [`hardware/design/design_v3.3.json`](../../hardware/design/design_v3.3.json) | v3.3 설계 데이터 (부품 위치 · 크기 · 색) · 글자라서 변경 내역을 볼 수 있어요 |
| [`hardware/design/gen_design_v3.3.js`](../../hardware/design/gen_design_v3.3.js) | 위 데이터를 만든 스크립트 (치수 변수 · 부품 설명이 읽기 쉽게 들어 있어요) |
| [`docs/images/overview_v3.3.png`](../images/overview_v3.3.png) | 정면도 · 측면도 미리보기 |

## 🗒 버전 규칙

바꿀 때마다 버전을 올려요 (v3.3 → v3.4 · 규격 확정은 v4). 노션 설계 문서의 **버전 기록** 표와 같이 맞춰요.
