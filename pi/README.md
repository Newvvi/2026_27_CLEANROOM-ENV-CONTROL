# 🖥 pi

> 🎯 Raspberry Pi 4 코드 — 수집 · 저장 · 관제 · 출입 · 비전 · 👤 박지원 · 🌿 `part/integration`

## 📂 내용

| 위치 | 내용 |
|---|---|
| [`collector/`](collector) | 📥 메가 → USB 시리얼 데이터 수신 · 저장 |
| [`dashboard/`](dashboard) | 🌐 웹 관제 화면 |
| [`deploy/`](deploy) | 🚀 파이 설치 · 운영 (systemd · udev · MQTT · 핫스팟 · 사전 점검) |
| [`access/`](access) | 🪪 RFID RC522 출입 (SPI) |
| [`camera/`](camera) | 📷 OV5647 관제 카메라 (CSI · 영상만) |
| [`vision/`](vision) | 👁 외부 HQ 카메라 사람 감지 · 바닥 위치 (비전 Pi · V0 코드) |

## ✍️ 규칙

- Python · 폴더마다 실행 방법을 `README.md`에 적어요
- 비밀번호 · 와이파이 정보는 `.env`에 (저장소에 올라가지 않아요)

## 🔗 관련

- 핀 · 연결 → [`hardware/pinmap.md`](../hardware/pinmap.md#-raspberry-pi-4) · 기록 → [`parts/integration/LOG.md`](../parts/integration/LOG.md)
