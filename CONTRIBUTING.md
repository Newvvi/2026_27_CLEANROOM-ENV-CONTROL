# 👥 CONTRIBUTING — 함께 작업하는 방법

> 사람용 요약이에요. AI는 [`AGENTS.md`](AGENTS.md)를 읽어요 (내용은 같아요).

## 🌿 브랜치

```mermaid
flowchart BT
  A[part/air-clean<br/>🌬 임건우] -->|PR| M[main<br/>🔒 보호 · 외부에 보이는 정리본]
  B[part/temp-humid<br/>🌡 허남현] -->|PR| M
  C[part/integration<br/>🧩 박지원] -->|PR| M
```

| 브랜치 | 누가 | 규칙 |
|---|---|---|
| `main` | 모두 (PR로만) | 직접 올리기 · 강제 덮어쓰기 · 삭제 금지 · 승인 1명 · merge commit만 |
| `part/<파트>` | 그 파트 담당 | 자유롭게 올림 · 삭제 · 강제 덮어쓰기 금지 |
| `work/<파트>-<주제>` | 필요할 때만 | 잠깐 쓰는 작업 브랜치 · 다 쓰면 삭제 |

> `part/air-clean`이 있으면 Git 규칙상 `part/air-clean/…` 브랜치를 만들 수 없어서, 잠깐 쓰는 브랜치는 `work/`로 시작해요.

## 🔁 하루 흐름

| 순서 | GitHub Desktop | 터미널 |
|---|---|---|
| 1. 내 브랜치로 | `Current branch` → `part/<내 파트>` | `git switch part/<파트>` |
| 2. 최신 받기 | `Fetch origin` → `Pull` | `git pull` |
| 3. main 반영 | `Branch` → `Update from main` | `git fetch origin && git merge origin/main` |
| 4. 작업 | 내 파트 폴더에서 | |
| 5. 기록 | `parts/<파트>/LOG.md` 맨 위에 추가 | |
| 6. 저장 | Summary에 `종류(파트): 설명` → `Commit` | `git commit -m "feat(air-clean): …"` |
| 7. 올리기 | `Push origin` | `git push` |
| 8. 합치기 | `Branch` → `Create Pull Request` | GitHub 웹에서 PR |

> PR은 한 단위가 끝났을 때나 정기 회의 날에 열어요 (12월은 화요일 · 1월부터 목요일).

## ✍️ 커밋 · PR

- 커밋: `feat` · `fix` · `test` · `data` · `docs` · `chore` + `(파트)` → `feat(air-clean): SDP810 차압 값 읽기`
- PR 제목도 같은 형식 · 본문은 템플릿대로 (무엇 · 확인 방법 · 노션 작업 ID · 결정 #)
- 합치기는 **Create a merge commit**만 써요 (squash · rebase는 꺼 둠)

## 🏷 라벨 · 마일스톤

| 종류 | 라벨 |
|---|---|
| 파트 | `air-clean` · `temp-humid` · `integration` · `common` |
| 종류 | `bug` · `feature` · `docs` · `hardware` · `data` · `question` |
| 단계 | `0차` · `1차` · `2차` · `3차` (마일스톤과 같음) |

## ⛔ 올리지 않는 것

비밀번호 · 와이파이 정보 · 큰 영상 · 원본 데이터 · zip → 📁 구글 드라이브

## 🔗 관련

- 처음이라면 → [`docs/getting-started.md`](docs/getting-started.md) · 파트별 집 → [`parts/`](parts)
