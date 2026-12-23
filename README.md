# 클린룸 모형: 온도, 습도, 기압을 스스로 지키는 작은 방

**클린룸**은 반도체를 만드는 아주 깨끗한 방이에요. 먼지 하나가 칩을 못 쓰게 만들 수 있어서, 공기를 늘 깨끗하고 똑같게 지켜요.

우리는 그 방을 책상 위 크기로 줄여 만들고 있어요. 센서가 온도, 습도, 기압을 재고, 작은 컴퓨터가 팬과 문을 움직여 스스로 맞춰요. 벤처창업동아리(1210)의 세 명이 만들어요.

![클린룸 모형을 앞에서 잘라 본 그림. 바깥 공기가 위에서 들어와 필터를 거쳐 청정 구역을 지나고 다시 도는 길과, 세 파트가 맡은 곳](docs/images/readme_section.png)

[**3D 모형**](https://newvvi.github.io/2026_27_CLEANROOM-ENV-CONTROL/3d/cleanroom_3d_editor.html)에서는 이 상자를 돌려 보며 부품이 어디에 들어가는지 볼 수 있어요. 크기와 바람 세기는 책상 위에 맞게 줄였고, 진짜 반도체를 만들지는 않아요. 실제 공장의 장치가 모형에서 무엇이 되었는지는 [견준 표](docs/process-basis.md#5-실제-공장의-무엇을-옮겼나)에 있어요.

## 온도, 습도, 기압을 지키는 방법

클린룸에서는 이 세 값이 흔들리지 않아야 해요.

| | 목표 | 벗어나면 |
|---|---|---|
| **온도** | 21 ± 1°C | 재료가 늘고 줄어서 회로 무늬가 어긋나요 |
| **습도** | 45 ± 5% | 습하면 빛을 받는 약품이 변하고, 건조하면 정전기가 생겨요 |
| **기압** | 바깥보다 10~15Pa 높게 | 바깥보다 낮아지면 먼지가 틈으로 들어와요 |

![재고, 목표와 비교하고, 벗어난 만큼 움직이고, 다시 재는 네 걸음. 온도, 습도, 기압이 낮을 때와 높을 때 하는 일](docs/images/readme_control.png)

이 숫자로 시작한 까닭은 [목표 숫자의 근거](docs/process-basis.md)에 있어요. 아직 실물로 재 보기 전이라, 숫자와 방법은 재 보면서 고쳐 가요.

## 세 파트

한 사람이 한 파트씩 맡아 만들어요.

| 파트 | 하는 일 | 담당 |
|---|---|---|
| [**공기·청정**](parts/air-clean/README.md) | 필터로 먼지를 거르고, 바닥의 작은 문을 여닫아 기압을 지켜요 | 임건우 ([@ygw2357](https://github.com/ygw2357)) |
| [**온습도**](parts/temp-humid/README.md) | 공기에서 습기를 빼거나 더하고, 알맞은 온도로 데워요 | 허남현 ([@namhyon0-star](https://github.com/namhyon0-star)) |
| [**통합·관제**](parts/integration/README.md) | 들어가기 전에 먼지를 터는 에어샤워실과 지켜보는 화면을 만들고, 위험하면 멈추게 해요 | 박지원 ([@Newvvi](https://github.com/Newvvi)) |

## 설계와 코드

세 파트가 함께 쓰는 문서와, 모형을 움직이는 코드예요.

| 내용 | 문서와 폴더 |
|---|---|
| 제어 구조, 정지, 고장 때 동작 | [관제와 제어 설계](docs/control-system.md) |
| 센서 자리와 보정 | [센서](docs/sensors.md) |
| 핀, 전원, 배선 | [핀맵](hardware/pinmap.md), [전원과 배선](hardware/power.md) |
| 부품, 재단표, 도면을 만드는 스크립트 | [부품 목록](hardware/bom.md), [재단표](hardware/cut-sheet.md), [`hardware/design/`](hardware/design) |
| 아두이노 메가 코드 (C++) | [`firmware/main/`](firmware/main) |
| 라즈베리파이 코드 (Python) | [`pi/`](pi) |
| 메가와 라즈베리파이가 주고받는 메시지 | [메시지 형식](docs/interface.md) |
| 하드웨어 없이 돌려 보기, 부품 시험 | [시험하는 법](docs/verify.md) |
| 정한 것과 까닭, 버전마다 바뀐 것 | [결정 기록](docs/decisions/README.md), [바뀐 흐름](CHANGELOG.md) |
| 작업 규칙 | [`AGENTS.md`](AGENTS.md) |
