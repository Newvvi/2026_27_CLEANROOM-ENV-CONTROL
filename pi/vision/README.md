# 👁 비전

[첫 화면](../../README.md) › [라즈베리파이 코드](../README.md)

모형 앞에 세운 외부 HQ 카메라로 사람을 찾고, 바닥 매트 위 위치를 계산해 영상과 함께 MQTT로 관제 화면에 보내요. **보기, 기록, 경보만** 하고 차압이나 팬은 건드리지 않아요. 후드와 마스크는 아직 보지 않아요 ([계획](../../파트/통합관제/카메라_사람감지.md#9-복장과-행동-보기-계획)). 왜 이렇게 만들었는지는 [비전 설계](../../파트/통합관제/카메라_사람감지.md)에 있어요.

지금은 첫 판(V0)이에요. 위치와 인원은 합성 그림으로만 시험했어요. 사람 찾기 모델은 실제 카메라로 찍은 사진 1장에서 1명을 찾는 것과 [파이 4에서의 속도, 온도](../../파트/통합관제/카메라_사람감지.md#파이에서-잰-속도와-온도)까지 봤어요 (2026-12-26). 실제 영상과 인쇄한 매트로는 아직 안 해 봤어요 (확인 필요).

## 파일

| 파일 | 하는 일 |
|---|---|
| [`pipeline.py`](pipeline.py) | 본 프로그램. 프레임 → 사람 찾기 → 발 위치 → 매트 좌표 → 구역 → 추적 → MQTT |
| [`source.py`](source.py) | 프레임 받기 (파이 카메라, 웹캠, 영상, 사진 폴더) |
| [`detector.py`](detector.py) | 사람 찾기. 모델 B(320 × 240, ONNX Runtime). 모델의 학습과 채점은 [AI 모델 개발](../../ai-model/README.md) |
| [`floor.py`](floor.py), [`aruco.py`](aruco.py) | 매트 귀퉁이의 ArUco 마커(네모 무늬)로 화면 점을 바닥 좌표로 바꾸기 |
| [`track.py`](track.py) | 여러 사람을 이어서 따라가기, 구역 출입과 인원 이벤트 |
| [`publish.py`](publish.py) | MQTT 보내기. `--demo`는 가짜 사람 |
| [`stream.py`](stream.py) | 관제 화면에서 누가 볼 때만 그림을 줄여 보내기 |
| [`demo.py`](demo.py) | 가짜 사람과 가짜 영상 (OpenCV 없이) |
| [`calibrate.py`](calibrate.py) | 렌즈 보정 (체스판 모양 ChArUco 보정판 사진으로) |
| [`markers.py`](markers.py), [`sheet.py`](sheet.py) | 인쇄 파일 만들기 (보정판, 마커, 매트, 기준점) |
| [`evaluate.py`](evaluate.py), [`selftest.py`](selftest.py) | 위치 오차와 재현율 계산, 합성 장면으로 스스로 시험 |
| [`rig-plan.py`](rig-plan.py) | 렌즈와 매트 크기마다 스탠드 거리와 기울기 계산 |
| [`config.example.json`](config.example.json) | 설정 견본. `config.json`으로 복사해서 써요 |

## 실행 순서

명령은 모두 `pi/` 폴더에서 실행해요. `vision/config.json`과 `vision/local/`은 저장소에 올라가지 않아요.

```bash
# 0. 설치 (picamera2는 apt의 python3-picamera2, venv는 --system-site-packages로)
pip install -r requirements-vision.txt
cp vision/config.example.json vision/config.json
python ../ai-model/tools/get_model.py              # 사람을 찾는 모델 받기 (vision/local/models/에 저장)

# 1. 인쇄물: 배율 100%로 인쇄하고 10cm 막대를 자로 재요. 마커 한 변을 잰 값은 config.json의 mat.marker_size_m에
python -m vision.markers --out ../../vision-print

# 2. 렌즈 보정: 초점과 조리개를 고정한 뒤 2028×1520 사진 20~30장
python -m vision.calibrate --images vision/local/calib-shots --board a3 --square-mm <칸 실측> \
    --out vision/local/intrinsics.json --preview vision/local/undistort.jpg

# 3. 바닥 확인: 매트를 깔고 한 장 찍어서
python -m vision.floor detect vision/local/frame.jpg --config vision/config.json --overlay vision/local/floor.jpg

# 4. 실행
python -m vision.pipeline --config vision/config.json                                       # 파이 카메라 → MQTT
python -m vision.pipeline --config vision/config.json --source 0 --dry-run --show            # 노트북 웹캠, 화면만
python -m vision.pipeline --config vision/config.json --save-floor vision/local/floor.json   # 스탠드를 고정할 때 바닥 값 저장

# 5. 평가: 기준점 P01~P12에 차례로 서서 녹화한 영상으로
python -m vision.pipeline --config vision/config.json --source vision/local/v0.mp4 --dry-run --quiet \
    --log-csv vision/local/track.csv --stats-out vision/local/stats.json > /dev/null
python -m vision.evaluate --gt ../../vision-print/gt_points_k5.csv --template vision/local/segments.csv   # 빈 표 → 선 시각 채우기
python -m vision.evaluate --log vision/local/track.csv --gt ../../vision-print/gt_points_k5.csv \
    --segments vision/local/segments.csv --stats vision/local/stats.json --json-out vision/local/eval.json
```

카메라 없이 해 볼 수 있는 것도 있어요.

```bash
python -m vision.publish --demo --dry-run     # 가짜 사람 3명이 움직이는 메시지
python -m vision.selftest                     # 합성 장면으로 전체 시험
python vision/rig-plan.py --lens 6 --scale 10 # 스탠드 거리와 기울기
```

인쇄 파일은 팀 드라이브에 둬요. 녹화와 `--save-debug` 그림에는 사람이 나오니 저장소에 올리지 않아요.

## 설정

`_`로 시작하는 키는 메모라 읽지 않고, 빠진 키는 기본값을 써요. 자주 고치는 것만 적었어요. 나머지는 [`config.py`](config.py)에 있어요.

| 키 | 견본 값 | 뜻 |
|---|---|---|
| `camera.source` | `picamera2` | 웹캠 번호, 영상 파일, 사진 폴더도 돼요 |
| `camera.rotate_180` | `false` | 카메라를 거꾸로 달았을 때 `true` |
| `mat.k` | 5 | 매트 배율. 인쇄한 매트와 같아야 해요 (집 시험 5, 전시 10) |
| `mat.plan_cm` | 24 × 20 | 모형의 청정 구역 바닥 크기. 에어샤워실은 카메라에 안 보여서 뺐어요 (결정 145) |
| `mat.marker_size_m` | 0.15 | 마커 한 변. **인쇄해서 잰 값**으로 |
| `mat.floor_mode` | `auto` | `auto`는 마커로 바닥을 찾고 안 되면 저장한 값, `fixed`는 저장한 값만 |
| `zones` | B 0~24 | 구역의 x 범위(cm)와 최대 인원 |
| `doors_cm` | 안쪽 문 x 24, 뒤에서 6~15 | 실제 크기 공간의 문 0.9m를 10으로 나눈 자리 (그림과 인쇄용) |
| `detector.model` | `local/models/…onnx` | 모델 파일은 저장소에 없어요. 위 0번의 `get_model.py`로 받아요 |
| `mqtt.host` | `localhost` | 관제 파이의 주소 |
| `mqtt.username` | `cleanroom` | MQTT 서버에 만든 이름과 같아야 해요 ([파이 설치](../deploy/README.md)) |
| `mqtt.password_env` | `VISION_MQTT_PASSWORD` | 비밀번호를 담은 환경 변수의 이름. 비밀번호는 `pi/.env`에만 적어요 |
| `stream.enabled` | `true` | `false`면 영상을 보내지 않고 사람 위치만 보내요 |
| `stream.width`, `fps`, `quality` | 640, 5, 70 | 보내는 그림의 폭(px), 1초에 최대 장수, JPEG 품질. 비전 파이가 느리거나 뜨거우면 `fps`부터 줄여요 |

## 좌표

| 좌표 | 원점과 방향 | 단위 |
|---|---|---|
| 화면 | 왼쪽 위에서 오른쪽, 아래로 | 픽셀 |
| 매트 | 뒤쪽 왼 귀퉁이(마커 40, 청정 구역 쪽)에서 x는 오른쪽, y는 카메라 쪽 | m |
| 모형 | 매트 좌표 × 100 ÷ `k`. 청정 구역 x 0~24, 깊이 0~20 | cm |

카메라는 매트 앞에서 뒤쪽을 봐요. 발 위치는 사람 상자의 아래쪽 가운데로 잡아요. 매트를 살짝 벗어나면 구역이 `out`이 되고, 0.3m보다 멀면 버려요.

## 메시지

JSON 한 줄이고 `ts`는 비전 파이의 유닉스 시각(초)이에요.

| 주제 | 언제 | 예 |
|---|---|---|
| `vision/persons` | 1초에 5번 (사람이 없으면 빈 목록) | `{"ts":1797379200.2,"persons":[{"id":3,"x_m":0.72,"y_m":0.64,"zone":"B","conf":0.81}]}` |
| `vision/status` | 1초에 1번 | `{"ts":1797379201.0,"fps":5.1,"markers":4,"ok":true,"k":5.0}` (`k`는 매트 배율) |
| `vision/events` | 일이 생겼을 때 | `{"ts":1797379201.0,"name":"zone_enter","id":3,"zone":"B"}` |
| `vision/frame` | 누가 볼 때만, 1초에 5장까지 | `{"ts":1797379200.2,"n":12,"w":640,"h":480,"jpg":"…","boxes":[[0.41,0.22,0.08,0.39,0.81,1]]}` |
| `vision/frame_req` | 관제 서버가 보냄. 누가 보는 동안 1초에 1번 | `{}` |

`jpg`는 base64로 바꾼 JPEG예요. `boxes`는 왼쪽, 위, 폭, 높이(그림에 대한 비율), 점수, 위치를 잡았는지(1 또는 0)예요. 마지막 요청에서 5초가 지나면 그림을 보내지 않아요.

이벤트는 `zone_enter`, `zone_leave`(구역 출입), `over_capacity`(최대 인원 넘음), `vision_lost`(카메라, 바닥 값, MQTT 가운데 하나가 끊김)예요. `count_mismatch`(카드 인원과 카메라 인원이 다름)는 카드 인원을 어디서 받을지 정한 뒤에 써요.

## 합성 시험 결과

PC에서, 그림은 모두 합성이고 사람 찾기는 정답에 잡음을 섞은 가짜 감지기를 썼어요. **실제 카메라의 성능이 아니에요.**

| 시험 | 조건 | 결과 |
|---|---|---|
| 전체 시험 (`vision.selftest --fixed`) | 2027-01-02, 5배 매트, 높이 2.0m | 재현율 0.980, 정밀도 1.000, 위치 오차 중앙값 0.041m, p90 0.069m |
| 렌즈 보정 (6mm, 28장) | 2026-12-19 | 오차 RMS 0.078픽셀 |
| 스탠드를 옮긴 뒤 다시 보정 안 함 (`fixed`) | 2026-12-19, 예전 3배 매트 | 경고가 나오고 오차 중앙값 0.145m |

실제로 할 때 먼저 볼 것이 두 가지예요.

- **옆으로 밀림:** 내려다보면 매트 가장자리의 사람이 바깥으로 기울어 보여요. 예전 3배 매트의 합성에서는 가장자리가 8~9cm 밀렸어요.
- **앞으로 밀림:** 상자 아래 끝이 발끝이면 발 가운데보다 12cm쯤 앞으로 나와요. `evaluate.py`의 "평균 치우침"을 보고 보정 방법을 정해요.
