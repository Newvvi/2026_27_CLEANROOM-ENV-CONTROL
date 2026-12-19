# 🖼 dashboard-s1

> 🎯 관제 화면 S1을 실제 브라우저로 연 캡처 · 👤 박지원 (`Newvvi`) · 🌿 `integration/review-s1-v0`

조건: 2026-12-20 · 윈도우 11 노트북 · Microsoft Edge (Playwright로 조작) · **가짜 메가**(`python -m sim`) + `python -m dashboard.dev` · 실제 메가 · 파이 · 센서 아님 → 값은 모두 가짜 메가가 만든 값이에요.
PC 이름은 `05`에서 "노트북"으로 가렸어요. `operator#…`은 시험할 때마다 새로 만든 무작위 이름이에요.

## 📂 내용

| 위치 | 내용 |
|---|---|
| [`01-l1-overview.png`](01-l1-overview.png) | L1 한눈에 (로그인 전) · 정면 그림 A·B·C·D · 구역 카드 · 운전·연결 |
| [`02-login.png`](02-login.png) | 로그인 창 (PIN 패드) |
| [`03-l2-zone.png`](03-l2-zone.png) | L2 구역 (B 청정) · 정상 범위 막대 · 10분 그래프 · 구역 경보 · 조작 |
| [`04-l3-trend.png`](04-l3-trend.png) | L3 추세 (1시간) · 경보 한계 점선 |
| [`05-l4-diag.png`](05-l4-diag.png) | L4 진단 · 메가 연결 통계 · hb · 서비스 · 시각 · 로그인 설정 |
| [`06-alarms-log.png`](06-alarms-log.png) | 경보 · 기록 (경보 · 이력 · 시간선) |
| [`07-estop-confirm.png`](07-estop-confirm.png) | 정지 요청 확인 창 ("물리 비상 정지가 아니에요") |
| [`08-estop-active.png`](08-estop-active.png) | 비상 정지 중 — 빨간 모드 칩 · 경보 띠 ① 처음 · 리셋 버튼 |
| [`09-phone-l1.png`](09-phone-l1.png) | 휴대폰 폭 390px · L1 |
| [`10-phone-alarms.png`](10-phone-alarms.png) | 휴대폰 폭 390px · 경보 (리셋 뒤 "복귀 · 미확인") |
| [`11-alarm-unacked.png`](11-alarm-unacked.png) | 리셋 뒤 미확인 경보 → "모두 확인" 전 |

## 🔗 관련

- 확인 항목 · 결과 → [`../../verify.md`](../../verify.md) 5장
- 관제 화면 설계 → [`../../control-system.md`](../../control-system.md) · 코드 → [`pi/dashboard/`](../../../../pi/dashboard)
