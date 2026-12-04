# 📐 hardware

핀맵 · 전원처럼 **코드와 함께 바뀌는 텍스트**를 둡니다.

| 파일 | 내용 | 기준 |
|---|---|---|
| [`pinmap.md`](pinmap.md) | 아두이노 · 라즈베리파이 핀 | 배선도 v3.5 · 설계 v3.4 |
| [`power.md`](power.md) | 어댑터 · 12V · 5V · 퓨즈 · GND | 배선도 v3.5 |
| [`bom.md`](bom.md) | 부품 목록 · 보유 · 구매 · 학교 요청 | 배선도 v3.5 |

| 위치 | 내용 |
|---|---|
| 🧊 [`design/`](design) | 3D 설계 데이터(JSON) · 생성 스크립트 · 배선도 생성 스크립트(`gen_wiring_v3.5.py`) → 도구는 [`docs/3d/`](../docs/3d) |
| 📁 Google Drive | 도면 원본 · 이전 버전 |
| 🖼 [`docs/images/`](../docs/images) | 배선도 · 정면도 그림 (PNG) |

> ⚠️ 핀 번호는 **제안**이에요. 부품을 받아 시험한 뒤 바뀌면 이 파일과 배선도를 같이 고쳐요.
> 🖼 배선도 다시 만들기: `python3 hardware/design/gen_wiring_v3.5.py docs/images` → SVG를 PNG로 변환 (`rsvg-convert`)
