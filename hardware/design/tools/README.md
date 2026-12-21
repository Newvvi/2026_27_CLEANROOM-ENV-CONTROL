# 🧮 tools

> 🎯 3D 설계 데이터 (`design_v3.5.json`)에서 배선 길이 · 카메라 리본 · 우드락 재단 숫자를 다시 계산하는 스크립트 · 👤 박지원 · 🌿 `part/integration`

## 📂 내용

| 위치 | 내용 |
|---|---|
| [`model.py`](model.py) | 공통 — 설계 JSON 읽기 · 부품 찾기 · 좌표 · 꺾은선 길이 · 마크다운 표 |
| [`harness.py`](harness.py) | 배선 길이 표 (pinmap · power의 연결 32개 · 관통부 · I2C · 어댑터) → [`harness.md`](../../../parts/integration/harness.md) |
| [`camera_ribbon.py`](camera_ribbon.py) | 카메라 리본 세 안 (A 파이 옮기기 · B 긴 리본 · C 카메라 옮기기) 길이 · 보이는 범위 → [`camera-ribbon.md`](../../../parts/integration/camera-ribbon.md) |
| [`cut_sheet.py`](cut_sheet.py) | 우드락 판 목록 · 바깥 크기 · 장수 어림 (5mm · 10mm) → [`cut-sheet.md`](../../../parts/integration/cut-sheet.md) |

## ▶️ 실행

```bash
python3 hardware/design/tools/harness.py
python3 hardware/design/tools/camera_ribbon.py
python3 hardware/design/tools/cut_sheet.py --board 90 60
```

- Python 3.11 이상 · 표준 라이브러리만 (설치할 것 없음) · Windows는 `py -3` · 3.11 · 3.14에서 출력이 같음을 확인 (2026-12-17)
- 출력은 마크다운이에요 → 문서의 표를 이 출력으로 바꿔 붙여요
- `--design 파일`: 다른 설계 JSON (기본: `cut_sheet.py`는 `../design_v3.6.json` · `harness.py` · `camera_ribbon.py`는 관통부 · 제어부 좌표가 v3.5 값으로 코드에 있어 `../design_v3.5.json` · v3.6 배선 · 리본 길이는 전기 설계 갱신 때 다시 계산) · `--board 가로 세로`: 우드락 판 크기 cm (`cut_sheet.py`만)
- 숫자는 모두 **3D 좌표 계산값 + 가정** (벽 두께 0) · 실측 전이에요

## ✏️ 실측 뒤 고칠 값

| 스크립트 | 값 | 지금 (가정) |
|---|---|---|
| `harness.py` | `T0` · `E_TABLE` (제어부 출구) | (47, 6, −14.2) · (46, −1, −14.2) |
| 〃 | `PASS` (관통부) | 24 + 💡 6곳 (P-D · P-A · P-M · P-C · P-K4 · P-K7) |
| 〃 | `IN_ZONE_CM` · `SLACK` · `JUMPER_CM` | 10cm · 20% · 20cm (추정) |
| 〃 | 각 `Run`의 `lead_cm` (장치 자체 선) | 서보 약 25 (추정) · P12 Pro 40 (제조사 표기) · 나머지 확인 필요 |
| `camera_ribbon.py` | `CSI_U` · `CSI_V` (파이 CSI 단자 자리) | 4.65 · 1.1cm (추정) |
| 〃 | `HFOV` · `VFOV` (화각) | 53.5° · 41.4° (추정 · 모듈 렌즈 확인 필요) |
| 〃 | `FOLD_CM` · `BEND_CM` · `SLACK_R` | 1.6 · 0.5cm · 10% (추정) |
| `cut_sheet.py` | `THICK` (우드락 두께) | 0.5 · 1.0cm (확인 필요) |
| 〃 | `CUT_MARGIN` · `GAP` | 0.3 · 0.4cm |

## 🔗 관련

- 3D 설계 데이터 · 생성 스크립트 → [`hardware/design/`](..) · 3D 도구 안내 → [`docs/3d/`](../../../docs/3d)
- 결과 문서 → [`harness.md`](../../../parts/integration/harness.md) · [`camera-ribbon.md`](../../../parts/integration/camera-ribbon.md) · [`cut-sheet.md`](../../../parts/integration/cut-sheet.md) · 전기 작업 준비 → [`electrical-prep.md`](../../../parts/integration/electrical-prep.md)
