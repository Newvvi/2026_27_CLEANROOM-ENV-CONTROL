# 🚀 Getting Started

> 🎯 GitHub이 처음이어도 이 순서대로 하면 돼요 · 👤 모두 · 🌿 내 파트 브랜치

## 1️⃣ 준비

| 도구 | 용도 |
|---|---|
| [GitHub Desktop](https://desktop.github.com/) | 🖱 버튼으로 Git 사용 (처음이면 추천) |
| [VS Code](https://code.visualstudio.com/) | ✏️ 코드 편집 |
| [Arduino IDE](https://www.arduino.cc/en/software) | 🎛 아두이노 업로드 |

## 2️⃣ 저장소 내 컴퓨터로 가져오기 (Clone)

GitHub Desktop → `File` → `Clone repository` → `2026_27_CLEANROOM-ENV-CONTROL`

## 3️⃣ 내 브랜치로 바꾸기 (처음 한 번)

GitHub Desktop 위쪽 `Current branch` → 내 파트 브랜치 선택

| 파트 | 브랜치 |
|---|---|
| 🌬 공기·청정 (임건우) | `part/air-clean` |
| 🌡 온습도 (허남현) | `part/temp-humid` |
| 🧩 통합·관제 (박지원) | `part/integration` |

## 4️⃣ 기본 흐름

```mermaid
flowchart LR
  A[⬇️ Pull<br/>최신 받기] --> B[🔄 Update from main<br/>main 반영]
  B --> C[✏️ 작업 + LOG 기록]
  C --> D[✅ Commit]
  D --> E[⬆️ Push]
  E --> F[🔀 Pull Request<br/>회의 날 · 단위 끝]
```

| 단계 | GitHub Desktop | 터미널 |
|---|---|---|
| ⬇️ 최신 받기 | `Fetch origin` → `Pull` | `git pull` |
| 🔄 main 반영 | `Branch` → `Update from main` | `git fetch origin && git merge origin/main` |
| ✅ 저장 | 왼쪽 아래 Summary에 `종류(파트): 설명` → `Commit` | `git add .` → `git commit -m "docs(air-clean): 메모"` |
| ⬆️ 올리기 | `Push origin` | `git push` |
| 🔀 합치기 요청 | `Branch` → `Create Pull Request` | GitHub 웹 |

> 💡 작업 **시작 전에 항상 Pull + Update from main** — 충돌을 줄이는 가장 쉬운 방법
> 🤖 AI에게 맡길 때는 "AGENTS.md를 먼저 읽고 `<내 파트>` 파트로 작업해 줘"라고 시작해요

## ⚠️ 올리면 안 되는 것

- 🔑 비밀번호 · 와이파이 정보 (`.env`)
- 📦 큰 영상 · 원본 데이터 · zip → 📁 드라이브로

## 🏷 라벨 · 마일스톤 · 보호 규칙 맞추기 (관리자만)

[GitHub CLI](https://cli.github.com/) 설치 → `gh auth login` → 저장소 폴더에서

```bash
bash scripts/setup-github.sh
```

## 🔗 관련

- 규칙 요약 → [`CONTRIBUTING.md`](../CONTRIBUTING.md) · AI 규칙 → [`AGENTS.md`](../AGENTS.md)
