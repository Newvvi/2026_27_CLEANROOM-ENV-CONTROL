# 🎛 아두이노 코드

[첫 화면](../README.md)

Arduino Mega 2560에 올리는 코드예요. 모형을 움직이는 본 코드와, 부품을 하나씩 확인하는 시험 스케치가 있어요.

| 위치 | 내용 |
|---|---|
| [`main/`](main) | 메가 본 코드. 제어, 안전 감시, 파이와 통신. 설명은 [`main/README.md`](main/README.md) |
| [`integration/servo/`](integration/servo) | 서보 7개의 각도와 움직이는 시간 |
| [`integration/hc-sr04/`](integration/hc-sr04) | 에어샤워실 초음파의 빈 거리와 사람 감지 |
| [`integration/rgb-led/`](integration/rgb-led) | RGB LED #1의 극성과 색 |
| [`air-clean/pm-g7/`](air-clean/pm-g7) | 먼지 센서 PM-G7의 PM2.5와 입자 개수 (실제 메가에서는 아직 시험하지 않음) |
| [`air-clean/ppd42ns/`](air-clean/ppd42ns) | 먼지 센서 PPD42NS의 30초 평균 (Uno R3로 잰 값은 있고, 이 스케치는 실제 메가에서 아직 돌려 보지 않음) |
| [`air-clean/sdp810/`](air-clean/sdp810) | 차압 센서 SDP810-125Pa의 차압과 온도 (Uno R3 단독 시험은 통과, 이 스케치는 실제 메가에서 아직 시험하지 않음) |
| [`air-clean/fan-pwm/`](air-clean/fan-pwm) | P12 Pro의 속도와 회전수 (실제 메가에서는 아직 시험하지 않음) |
| [`integration/pc-simulator/`](integration/pc-simulator) | 본 코드를 PC에서 돌리는 빌드 (메가 없이 시험) |

공기·청정과 온습도 시험 스케치는 `air-clean/<부품>/`, `temp-humid/<부품>/`에 넣어요. 본 코드에 들어갈 모듈은 `main/src/<파트>/`에 넣고 [모듈 약속](main/README.md#4-모듈-약속)을 따라요.

## 시험 스케치 쓰는 법

- 폴더 이름과 `.ino` 이름을 같게 해요 (`sdp810/sdp810.ino`). 그래야 Arduino IDE가 열어요. 이름은 소문자와 하이픈으로 써요.
- 핀은 [핀맵](../전기/전체_핀맵.md)을 따라요. 바꿔야 하면 핀맵을 먼저 고쳐요.
- 시리얼은 115200으로 맞추고, 값은 첫 줄에 단위가 붙은 열 이름을 넣은 CSV로 보내요. 그러면 [`serial_log.py`](../pi/tools/serial_log.py)가 그대로 [파일로 저장](../data/README.md)해요.
- 맨 위에 이렇게 적어요.

```cpp
// 목적: SDP810 차압 값 읽기
// 핀: D20 SDA, D21 SCL (전기/전체_핀맵.md)
// 담당: air-clean 임건우
// 날짜: 2026-12-21
```

## 돌려 보기

- 시험 순서와 통과 기준은 [부품 시험](../docs/시험_방법.md#4-부품-시험)에 있어요.
- 메가 없이 본 코드를 시험하는 명령은 [시험 벡터](../docs/시험_방법.md#시험-벡터)에 있어요.
