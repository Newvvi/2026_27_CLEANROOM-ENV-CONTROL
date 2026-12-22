# 🌬 air-clean · 공기·청정

> 🎯 청정 구역의 차압(양압) 유지와 공기 청정 · 👤 임건우 (`ygw2357`) · 🌿 `part/air-clean`

## 🧭 범위

| 무엇 | 부품 | 핀 (제안) |
|---|---|---|
| 차압 측정 · 유지 | SDP810-125Pa | D20 · D21 (I2C) |
| 팬 (챔버 ×2 · 에어샤워 ×1) | ARCTIC P12 Pro ×3 | PWM D11 · D12 · 회전수 D18 · D19 · D2 |
| 미세먼지 | PM-G7 · PPD42NS | D17 · D25 |
| 가스 | MQ-135 ×2 | A2 외기 (기준) · A4 청정 (비교) |
| 외기 문 · 리턴 플랩 | 서보 ×4 | D26 · D27 · D38 · D39 |

> 핀은 [`hardware/pinmap.md`](../../hardware/pinmap.md)가 기준이에요. 시험 뒤 바뀌면 거기를 먼저 고쳐요.

## 📍 현재 상태

| 날짜 | 상태 |
|---|---|
| 2026-12-16 | 🚀 12/21 시작 · 🎯 1/15 1차 목표: 청정 구역 구성 · 차압 측정 · 유지 |

> 임시 목표: 차압 외부보다 내부 +10~15Pa (결정 21 · 팀이 시험하며 조정)

## 📂 내 파일

| 위치 | 내용 |
|---|---|
| [`firmware/air-clean/`](../../firmware/air-clean) | 시험 스케치: `pm-g7` · `ppd42ns` · `sdp810` · `mq-135` · `fan-pwm` |
| [`firmware/main/src/air-clean/`](../../firmware/main/src/air-clean) | 통합 본 코드에 들어갈 공기·청정 모듈 |
| [`data/air-clean/`](../../data/air-clean) | 측정 샘플 CSV |
| [`LOG.md`](LOG.md) | 진행 기록 |

## 🔗 관련

- 부품 → [`hardware/bom.md`](../../hardware/bom.md) · 전원 → [`hardware/power.md`](../../hardware/power.md)
- 결정 → [13 · 21 · 22 · 26](../../docs/decisions/README.md) (26 에어샤워는 💡 제안)
