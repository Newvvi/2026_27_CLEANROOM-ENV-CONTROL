# 🎛 firmware/main

> 🎯 메가 한 대에 올라가는 통합 본 코드 · 👤 박지원 (모듈은 각 파트) · 🌿 각 파트 브랜치 → main

## 📂 내용

| 위치 | 내용 | 담당 |
|---|---|---|
| `main.ino` | 통합 본 코드 (아직 없음 · 2차에서 작성) | 🧩 박지원 |
| [`src/air-clean/`](src/air-clean) | 공기·청정 모듈 (`.h` · `.cpp`) | 🌬 임건우 |
| [`src/temp-humid/`](src/temp-humid) | 온습도 모듈 | 🌡 허남현 |
| [`src/integration/`](src/integration) | 출입 · 상태 표시 · 시리얼 통신 모듈 | 🧩 박지원 |

## 🧭 왜 이렇게 나눴나

- Arduino IDE는 스케치 폴더 안(`src/` 포함)의 파일만 함께 컴파일해요. 그래서 파트 모듈을 이 폴더 안 `src/<파트>/`에 둬요.
- 각 파트는 시험 스케치(`firmware/<파트>/`)에서 확인한 코드를 모듈로 옮겨요.
- 모듈 모양(함수 이름 · 주고받는 값)은 1차 측정 뒤 팀이 정해요.

## 🔗 관련

- 핀 → [`hardware/pinmap.md`](../../hardware/pinmap.md) · 시스템 구성 → [README](../../README.md#-시스템-구성)
