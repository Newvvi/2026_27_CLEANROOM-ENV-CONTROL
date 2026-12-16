# 👁 vision

> 🎯 외부 HQ 카메라로 사람 감지 · 바닥 위치 · 추적 → MQTT로 관제에 전달 (비전 Pi) · 👤 박지원 · 🌿 `part/integration` · 상태 🧭 계획 (감지 코드는 V0부터)

## 📂 내용

| 위치 | 내용 |
|---|---|
| [`rig-plan.py`](rig-plan.py) | 전시 키트 계산 — 렌즈 · 매트 크기별 스탠드 거리 · 기울기 · 필요한 바닥 (핀홀 모델 · 계산값 · 표준 라이브러리만) |

## ▶️ 실행

```bash
python3 pi/vision/rig-plan.py                          # 6mm · 4mm × 매트 5배 · 8배 (설계 문서의 표)
python3 pi/vision/rig-plan.py --lens 6 --scale 3 10    # 다른 렌즈 · 배율
python3 pi/vision/rig-plan.py --height 2.0             # 카메라 높이 바꾸기
```

## 🔗 관련

- 설계 → [`parts/integration/vision.md`](../../parts/integration/vision.md) · 관제 서비스 → [`control-system.md`](../../parts/integration/control-system.md) 2장
