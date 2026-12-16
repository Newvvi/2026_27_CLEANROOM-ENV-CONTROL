# 🧩 integration · 통합·관제 · 전체 관리

> 🎯 두 파트를 하나의 시스템으로 묶고 관제 · 출입 · 전기 · 구조를 맡아요 · 👤 박지원 (`Newvvi`) · 🌿 `part/integration`

## 🧭 범위

| 무엇 | 부품 · 파일 | 핀 (제안) |
|---|---|---|
| 🖥 수집 · 저장 · 웹 관제 | Raspberry Pi 4 ↔ Mega (USB 시리얼) | — |
| 🪪 출입 | RFID RC522 · 안쪽 자동문 · 바깥문 잠금 서보 · HC-SR04 | Pi SPI · D28 · D29 · D34 · D35 |
| 📷 관제 카메라 | OV5647 (대여) | Pi CSI |
| 💡 상태 표시 | RGB LED | 미정 |
| 🎛 메가 통합 본 코드 | `firmware/main/` | — |
| ⚡ 전원 · 배선 | 어댑터 · 퓨즈 · MOSFET · 공통 GND | [`power.md`](../../hardware/power.md) |
| 📐 구조 · 도면 | 3D 설계 · 실측 반영 | [`hardware/design/`](../../hardware/design) |
| 🐙 저장소 · 노션 관리 | 결정 로그 · 부품 목록 · 핀맵 | `hardware/` · `docs/` |

## 📍 현재 상태

| 날짜 | 상태 |
|---|---|
| 2026-12-16 | 🚀 12/21 3명이 학교 부품 확인 (박지원 주도) → 국내 구매 → 전기 부품이 오면 박지원 주도로 3명이 전기 설계 · 작업 |

## 📂 내 파일

| 위치 | 내용 |
|---|---|
| [`firmware/integration/`](../../firmware/integration) | 시험 스케치: `servo` · `hc-sr04` · `rgb-led` |
| [`firmware/main/`](../../firmware/main) | 메가 통합 본 코드 (`main.ino` · `src/integration/`) |
| [`pi/`](../../pi) | 라즈베리파이: `collector` · `dashboard` · `access` · `camera` |
| [`data/integration/`](../../data/integration) | 측정 샘플 CSV |
| [`hardware/`](../../hardware) | 공통 문서 관리 (부품 · 핀 · 전원 · 설계) |
| [`LOG.md`](LOG.md) | 진행 기록 |

## 🔗 관련

- 결정 → [8 · 9 · 14 · 25 · 27 · 30~32](../../docs/decisions/README.md)
- 3D 설계 도구 → [웹으로 열기](https://newvvi.github.io/2026_27_CLEANROOM-ENV-CONTROL/3d/cleanroom_3d_editor.html)
