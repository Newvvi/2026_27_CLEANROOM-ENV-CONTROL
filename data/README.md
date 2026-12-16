# 📊 data

> 🎯 측정 데이터 **작은 샘플**만 · 👤 파트별 · 🌿 각 파트 브랜치

## 📂 내용

| 위치 | 파트 |
|---|---|
| [`air-clean/`](air-clean) | 🌬 공기·청정 |
| [`temp-humid/`](temp-humid) | 🌡 온습도 |
| [`integration/`](integration) | 🧩 통합·관제 |

## ✍️ 규칙

| 항목 | 규칙 |
|---|---|
| 파일 이름 | `YYYYMMDD_<부품>_<조건>.csv` → `20261221_sdp810_door-closed.csv` |
| 첫 줄 | 단위를 붙인 열 이름 → `time_s,dp_pa,pm25_ugm3` |
| 크기 | 코드 시험용 작은 샘플만 · 원본은 📁 [구글 드라이브](https://drive.google.com/drive/folders/1VJQIIZx4PPXjgUougvZJCLtndTSsHTmV) |
| 조건 | 측정 조건(장소 · 시간 · 설정)은 `parts/<파트>/LOG.md`에 함께 기록 |

## 🔗 관련

- 기록 형식 → [`AGENTS.md` 5장](../AGENTS.md#5-형식)
