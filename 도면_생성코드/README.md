# 📐 설계 원본과 그림 만들기

[첫 화면](../README.md)

치수와 자리는 **`gen_design.js` 한 파일**에서 고쳐요. 3D 페이지, 그림, 선 길이 표, 재단표는 모두 여기서 나와요.

```bash
python3 도면_생성코드/make_all.py            # 고친 뒤 모두 다시 만들기
python3 도면_생성코드/make_all.py --check    # 다시 만들지 않고, 달라지는 파일이 있는지만 보기
python3 도면_생성코드/tools/clash.py         # 부품끼리 겹치거나 문이 걸리는 곳 찾기
```

필요한 것: Python 3.11 이상, Node.js, `cairosvg`(PNG와 PDF를 만들 때). three.js는 3D 페이지에 든 것을 꺼내 써서 따로 설치하지 않아요.

## 무엇을 고치면 무엇이 바뀌나

| 고치는 파일 | 바뀌는 것 |
|---|---|
| `gen_design.js` | `design.json`, [3D 페이지](../docs/3d)와 그 안의 구역 치수 표, 구조 · 센서 · 플랩 · 에어샤워 · 전시 · 노광 복장 그림, [선 길이 표](../전기/선_길이.md), [재단표](../구조/재단표.md) |
| `part_shapes.js` | 3D 페이지에 보이는 부품의 모양만. 임건우의 [cleanroom-cad-studio](https://github.com/ygw2357/cleanroom-cad-studio) `js/geometry.js`를 옮긴 것이고 출처는 파일 맨 위에 있어요. 자리와 크기는 `gen_design.js`가 정하고, 겹침 검사와 그림도 그 값을 봐요 |
| `gen_wiring.py` | 전기 도면 7장과 `전기/배선도_모음_인쇄용.pdf`, 어댑터 문서의 핀맵 표. 배선 내용의 기준은 [전원과 배선](../전기/전원과_배선.md)과 [핀맵](../전기/전체_핀맵.md)라서 그쪽을 먼저 고쳐요 |
| `gen_pinmap.py` | 보드 핀맵 2장(메가, 파이)과 `전기/핀맵_모음_인쇄용.pdf`의 1, 2쪽. 핀이 `전체_핀맵.md`나 어댑터 도면과 다르면 `make_all.py`가 알려요 |
| `gen_breadboard.py` | 센서 레일 브레드보드 핀맵(MB-102)과 `전기/핀맵_모음_인쇄용.pdf`의 3쪽. 부품이나 신호 핀이 센서 레일 도면, `전체_핀맵.md`와 다르면 `make_all.py`가 알려요 |
| `gen_solder.py` | 만능기판 납땜 배치도 2장(서보 보드, 팬 보드)과 `전기/납땜배치도_모음_인쇄용.pdf`. 뒷면의 이음이 회로와 다르면 `make_all.py`가 알려요 |
| `tools/readme_figs.py` | 저장소 첫 화면 그림 2장, 파트 페이지 그림 4장, AI 모델 개발 그림 1장 |

SVG는 `svg/`에, PNG는 쓰는 문서 옆의 `그림/`에 같은 이름으로 나와요. 관제 화면 캡처(`파트/통합관제/그림/관제화면_*.png`)만 직접 찍은 것이에요.

## 설계가 바뀌면

1. `gen_design.js`나 `gen_wiring.py`에서 좌표나 배선을 고쳐요.
2. `python3 도면_생성코드/make_all.py`를 돌려요.
3. 핀이 바뀌면 `전기/전체_핀맵.md`와 `firmware/main/src/integration/config.h`를 함께 고쳐요.
4. 바꾼 까닭을 [결정 기록](../docs/결정_기록.md)에 적어요.

버전과 날짜는 `gen_design.js` 맨 위 `REV`에 있어요. 그림 제목이 모두 이 값을 읽어요.

## 도구

| 파일 | 하는 일 |
|---|---|
| `tools/clash.py` | 겹침, 문이 도는 자리, 카메라 시야 검사 |
| `tools/harness.py` | 선 길이 표 |
| `tools/cut_sheet.py` | 우드락 재단표와 판 수. 판 크기가 다르면 `--board 가로 세로`, 두께가 다르면 `--thick` |
| `tools/camera_ribbon.py` | 안쪽 카메라를 나중에 켤 때의 리본 길이와 보이는 범위 계산 |
| `tools/return_flap.py --table` | 리턴 플랩의 넓이와 힘 계산 |
| `tools/overview.py`, `sensor_table.py`, `air_shower.py`, `exhibition.py`, `gowning.py`, `kit_air.py` | 그림 한 장씩. 겹치거나 작은 글자를 찾으면 `[확인]`으로 알려 줘요 |

## 부품을 재면 고칠 값

모든 숫자는 3D 좌표로 계산한 값이고, 벽 두께는 0으로 그려요. 판 두께는 재단표에서 더해요.

| 잰 것 | 고칠 곳 |
|---|---|
| 부품 크기, 벽 구멍 | `gen_design.js`의 그 부품 자리 |
| 부품에 달린 선 길이 | `tools/harness.py`의 `LEAD` |
| 어댑터 선 길이, 꺾임 여유 | `tools/harness.py`의 `ADAPTER_CM`, `SLACK` |
| 우드락 두께와 판 크기 | `make_all.py`의 `THICK`, `BOARD`. 두께가 바뀌면 `gen_design.js`의 문과 플랩 두께도 맞춰요 |
