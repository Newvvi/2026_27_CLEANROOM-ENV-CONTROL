# 🌡 temp-humid · 온습도

> 🎯 청정 구역의 온도 · 습도 유지 (제습 · 재가열 · 가습) · 👤 허남현 (`namhyon0-star`) · 🌿 `part/temp-humid`

## 🧭 범위

| 무엇 | 부품 | 핀 (제안) |
|---|---|---|
| ❄️ 제습 키트 · 🔥 재가열 키트 | JK-A-CH1 ×2 + 펠티어 소자 TEC1-12706 ×2 + MOSFET 기판 AOD4184 ×2 | D3 · D5 |
| 🌫 기화식 가습 | 가습실 12V 팬 80mm (80×80×20 · 0.2A · 2선) + MOSFET 기판 AOD4184 ×1 · 가습실 문 서보 | D6 · D30 |
| 온습도 센서 | DHT11 ×6 | D22 · D23 · D24 · D36 · D37 · D40 |
| 결빙 · 과열 차단 | NTC 써미스터 MF5A-3 10K 5% ×2 (📦 결제 완료) | A0 · A1 |
| 조도 (선택) | BH1750 | I2C |

> 핀은 [`hardware/pinmap.md`](../../hardware/pinmap.md)가 기준이에요. 펠티어는 키트 팬이 도는 상태에서만 켜요 ([`power.md`](../../hardware/power.md) 규칙).

## 📍 현재 상태

| 날짜 | 상태 |
|---|---|
| 2026-12-16 | 🚀 12/21 시작 · 🎯 1/15 1차 목표: 기화식 가습기 제작 |

> 임시 목표: 온도 21±1°C · 습도 45±5% (결정 21 · 팀이 시험하며 조정)

## 📂 내 파일

| 위치 | 내용 |
|---|---|
| [`firmware/temp-humid/`](../../firmware/temp-humid) | 시험 스케치: `dht11` · `ntc` · `peltier` · `bh1750` · `humidifier-fan` |
| [`firmware/main/src/temp-humid/`](../../firmware/main/src/temp-humid) | 통합 본 코드에 들어갈 온습도 모듈 |
| [`data/temp-humid/`](../../data/temp-humid) | 측정 샘플 CSV |
| [`LOG.md`](LOG.md) | 진행 기록 |

## 🔗 관련

- 부품 → [`hardware/bom.md`](../../hardware/bom.md) · 전원 · 펠티어 배선 → [`hardware/power.md`](../../hardware/power.md)
- 결정 → [11 · 12 · 21 · 27](../../docs/decisions/README.md)
