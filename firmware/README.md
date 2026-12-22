# 🎛 firmware

> 🎯 Arduino Mega 2560 코드 · 👤 파트별 담당 · 🌿 각 파트 브랜치

## 📂 내용

| 위치 | 내용 | 담당 |
|---|---|---|
| [`air-clean/`](air-clean) | 🌬 공기·청정 시험 스케치 | 임건우 |
| [`temp-humid/`](temp-humid) | 🌡 온습도 시험 스케치 | 허남현 |
| [`integration/`](integration) | 🧩 서보 · 초음파 · RGB LED 시험 스케치 | 박지원 |
| [`main/`](main) | 메가 통합 본 코드 · 파트 모듈은 `main/src/<파트>/` | 박지원 (모듈은 각 파트) |

## 🧪 시험 스케치

| 폴더 | 대상 | 파트 |
|---|---|---|
| `air-clean/pm-g7/` | PM-G7 (PMS7003 계열) | 🌬 |
| `air-clean/ppd42ns/` | Shinyei PPD42NS | 🌬 |
| `air-clean/sdp810/` | SDP810-125Pa 차압 | 🌬 |
| `air-clean/mq-135/` | MQ-135 ×2 (외기 · 청정) | 🌬 |
| `air-clean/fan-pwm/` | P12 Pro 25kHz PWM · 회전수 | 🌬 |
| `temp-humid/dht11/` | DHT11 ×3 (청정 예비 · HEPA 앞 · 외기) | 🌡 |
| `temp-humid/ntc/` | NTC 10k (결빙 · 과열) | 🌡 |
| `temp-humid/peltier/` | 제습 · 재가열 키트 (MOSFET) | 🌡 |
| `temp-humid/bh1750/` | BH1750 (설계 v4.1에서 안 씀) | 🌡 |
| `temp-humid/humidifier-fan/` | 가습실 12V 팬 80mm 💡 (AOD4184 모듈 #3 · D6) | 🌡 |
| `integration/servo/` | 서보 ×7 (문 · 플랩 · 댐퍼 · 가습실 문 각도) | 🧩 |
| `integration/hc-sr04/` | 초음파 (에어샤워) | 🧩 |
| `integration/rgb-led/` | RGB LED (상태 · 미니어처 조명) | 🧩 |

## ✍️ 스케치 규칙

- 폴더 이름 = `.ino` 이름 → `sdp810/sdp810.ino` (Arduino IDE가 이렇게 해야 열려요)
- 새 부품은 소문자 · 하이픈 이름으로 내 파트 폴더 안에 추가
- 핀은 [`hardware/pinmap.md`](../hardware/pinmap.md) 기준
- 맨 위 주석:

```cpp
// 🎯 목적: SDP810 차압 값 읽기
// 📍 핀: D20 SDA · D21 SCL (hardware/pinmap.md)
// 👤 담당: air-clean · 임건우
// 📅 2026-12-21
```

## 🔗 관련

- 핀 → [`hardware/pinmap.md`](../hardware/pinmap.md) · 전원 → [`hardware/power.md`](../hardware/power.md)
- 시험 결과 기록 → `parts/<파트>/LOG.md`
