# 📐 hardware

> 🎯 핀맵 · 전원 · 부품 · 설계처럼 **모든 파트가 함께 쓰는** 하드웨어 문서 · 👤 박지원 관리 · 각 파트는 자기 줄 · 🌿 각자 자기 브랜치에서

## 📂 내용

| 파일 | 내용 | 기준 |
|---|---|---|
| [`pinmap.md`](pinmap.md) | 아두이노 · 라즈베리파이 핀 | 배선도 v4.1 |
| [`power.md`](power.md) | 어댑터 · 12V · 5V · 퓨즈 · GND · 켜고 끄는 순서 | 배선도 v4.1 |
| [`bom.md`](bom.md) | 부품 목록 · 보유 · 구매 · 학교 요청 | 설계 v4.1 |
| [`purchases.md`](purchases.md) | 구매 내역 · 개인별 → 합계 | 2026-12-22 |
| **[`design/CHANGES_v4.1.md`](design/CHANGES_v4.1.md)** | **v4 → v4.1에서 바뀐 것과 도면별 반영 여부** | 설계 v4.1 |
| [`design/`](design) | 3D 설계 데이터(JSON) · 생성 스크립트 · 배선도 생성 스크립트(`gen_wiring_full_v4.1.py` · 이전 `gen_wiring_full_v4.py` · `gen_wiring_full_v3.8.py` · `gen_wiring_v3.7.py` · 이전 `gen_wiring_v3.6.py` · `gen_wiring_v3.5.py`) | 설계 v4.1 (청정 구역 24×20×20 · 결정 41 ~ 43 · 45 ~ 49) |

## ✍️ 규칙

- 각 파트는 **자기 파트 줄만** 고치고 PR 설명에 적어요 (박지원이 확인)
- ⚠️ 핀 번호는 **제안**이에요. 시험 뒤 바뀌면 `pinmap.md`와 배선도를 함께 고쳐요
- 설계를 바꾸면 버전을 올려요 (v3.7 → v3.8 → v4 → v4.1 · 박지원 12/22 · 버전을 올리면 `design/tools/changes.py`로 바뀐 것 목록도 함께 만들기 · 규격 확정은 회의와 실측 뒤)
- 🖼 배선도 다시 만들기: `python3 hardware/design/gen_wiring_full_v4.1.py docs/images` → SVG를 브라우저로 열어 PNG로 저장

## 🔗 관련

- 3D 도구 → [`docs/3d/`](../docs/3d) · 그림 → [`docs/images/`](../docs/images) · 📁 도면 원본 · 이전 버전 → 구글 드라이브
