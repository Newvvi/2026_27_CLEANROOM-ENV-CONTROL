# 👁 vision

> 🎯 외부 HQ 카메라로 사람 감지 · 바닥 위치 · 추적 → MQTT `vision/*`로 관제에 전달 (비전 Pi) · 👤 박지원 · 🌿 `part/integration` · 상태 🚧 V0 코드 (합성 데이터로만 시험 · 실제 카메라 · 모델 · 매트는 확인 전)

설계 → [`parts/integration/vision.md`](../../parts/integration/vision.md) · 비전은 **보기 · 기록 · 경보**만 해요 (차압 · 팬 제어 안 함).

## 📂 내용

| 위치 | 내용 |
|---|---|
| [`pipeline.py`](pipeline.py) | 본 프로그램 — 프레임 → 감지 → 발 위치 → 바닥(매트 m) → 구역 → 추적 → MQTT · 평가용 기록 |
| [`detector.py`](detector.py) | 사람 감지 — RC카 B 모델(320×240 · ONNX Runtime) · 전처리 · NMS는 RC카와 같게 |
| [`floor.py`](floor.py) | 바닥 보정 — 매트 마커 → 호모그래피 · 렌즈 보정 적용 · 구역 판정 · 좌표 확인 CLI |
| [`calibrate.py`](calibrate.py) | 렌즈 보정 — ChArUco 보정판 사진 · 영상 → `intrinsics.json` |
| [`evaluate.py`](evaluate.py) | V0 평가 — pipeline 기록 + 매트 기준점 → 위치 오차 · 재현율 · 정밀도 · FPS · 지연 (vision.md 9장) |
| [`markers.py`](markers.py) · [`sheet.py`](sheet.py) | 인쇄 파일 — ChArUco 보정판 · 바닥 마커 A4 · 바닥 매트 (PDF · PNG · 기준점 CSV) |
| [`track.py`](track.py) | 여러 사람 추적 — 칼만 + 가까운 순 짝짓기 · 구역 출입 · 최대 인원 이벤트 |
| [`publish.py`](publish.py) | MQTT 보내기 · `--demo` 가짜 비전 (관제 화면 개발용) |
| [`source.py`](source.py) | 프레임 — picamera2 · 영상 파일 · 웹캠 · 사진 폴더 |
| [`aruco.py`](aruco.py) · [`overlay.py`](overlay.py) | ArUco · ChArUco 공통 · 디버그 화면 그리기 |
| [`config.py`](config.py) · [`config.example.json`](config.example.json) | 설정 읽기 · 설정 견본 (→ `config.json`으로 복사 · 저장소에 안 올라감) |
| [`rig-plan.py`](rig-plan.py) | 전시 키트 계산 — 렌즈 · 매트 크기별 스탠드 거리 · 기울기 · 필요한 바닥 (핀홀 · 계산값 · 표준 라이브러리만) |
| `local/` | 내 컴퓨터에만 — 렌즈 · 바닥 보정 · 모델 · 기록 (`pi/.gitignore`의 `local/`이 무시) |

## ▶️ 실행 순서 — 인쇄물 → 보정 → 실행 → 평가

모든 명령은 **`pi/` 폴더에서** 실행해요. 설정 안의 상대 경로는 `pi/vision/` 기준이에요.

```bash
# 0. 설치 (비전 Pi · 노트북) — picamera2는 apt의 python3-picamera2 (venv는 --system-site-packages)
pip install -r requirements-vision.txt
cp vision/config.example.json vision/config.json          # 고쳐 쓰기 · 저장소에 안 올라감

# 1. 인쇄물 (저장소 밖 폴더 → 구글 드라이브) · 100% 인쇄 → 10 cm 막대를 자로 확인
python -m vision.markers --out ../../vision-print          # 보정판 a3 · a4 · 바닥 마커 A4 4장 · 매트 k 3 · 5 · 8 · 기준점 CSV
#    → 마커 한 변을 실측해서 config.json mat.marker_size_m

# 2. 렌즈 보정 (집에서 한 번 · 초점 · 조리개 링 고정 뒤 · 2028×1520으로 20~30장)
python -m vision.calibrate --images vision/local/calib-shots --board a3 --square-mm <칸 실측> \
    --out vision/local/intrinsics.json --lens-note "HQ 6mm f/4 · 초점 2.5 m" --preview vision/local/undistort.jpg

# 3. 바닥 확인 (매트를 깔고 한 장 찍어서) → 카메라 높이 · 기울기가 rig-plan.py 표와 맞는지
python -m vision.floor detect vision/local/frame.jpg --config vision/config.json --overlay vision/local/floor.jpg

# 4. 실행
python -m vision.pipeline --config vision/config.json                                  # 파이 카메라 → 브로커
python -m vision.pipeline --config vision/config.json --source 0 --dry-run --show       # 노트북 웹캠 · 화면
python -m vision.pipeline --config vision/config.json --save-floor vision/local/floor.json   # 고정 스탠드 대비 저장

# 5. 평가 (V0) — 기준점 P01~P12에 차례로 서서 녹화 → 기록 → 평가
python -m vision.pipeline --config vision/config.json --source vision/local/v0.mp4 --dry-run --quiet \
    --log-csv vision/local/track.csv --stats-out vision/local/stats.json > /dev/null
python -m vision.evaluate --gt ../../vision-print/gt_points_k3.csv --template vision/local/segments.csv   # 빈 틀 → 시각 채우기
python -m vision.evaluate --log vision/local/track.csv --gt ../../vision-print/gt_points_k3.csv \
    --segments vision/local/segments.csv --stats vision/local/stats.json --json-out vision/local/eval.json
```

- 하드웨어 없이 관제 화면을 만들 때: `python -m vision.publish --demo --dry-run`
- 감지기만 확인: `python -m vision.detector --config vision/config.json photo.jpg --out vision/local/det/`
- 전시 키트 계산: `python3 vision/rig-plan.py` (6mm · 4mm × 5배 · 8배) · `--lens 6 --scale 3` · `--height 2.0`
- ⚠ `--save-debug` 영상 · V0 녹화에는 사람이 나와요 → 저장소에 올리지 않고 드라이브에 (vision.md 11장)

## ⚙️ 설정

`config.json` = JSON · `_`로 시작하는 키는 메모(무시) · 빠진 키는 기본값 · 모르는 키는 경고 뒤 무시. 견본: [`config.example.json`](config.example.json) (집 V0용 `mat.k = 3` · markers.py 인쇄 안내의 "집 시험 k = 3" · vision.md 9장은 "작은 매트"라고만 적혀 있어 확인 필요).

| 키 | 기본값 | 뜻 |
|---|---|---|
| `camera.source` | `picamera2` | `picamera2` · 웹캠 번호 · 영상 파일 · 사진 폴더 (CLI `--source`가 우선) |
| `camera.size` · `sensor_size` | 2028 × 1520 | 처리 프레임 크기 · IMX477 전체 화각 센서 모드 (다른 모드는 화면을 잘라 씀 · 확인 필요) |
| `camera.fps` | 10 | 카메라 목표 FPS · 사진 폴더의 프레임 간격 |
| `camera.intrinsics` | `""` | 렌즈 보정 JSON (`calibrate.py` 결과) · 파일이 아직 없으면 경고 뒤 렌즈 보정 없이 |
| `camera.rotate_180` | false | 카메라를 거꾸로 달았을 때 |
| `mat.k` | 5 (견본 3) | 매트 배율 (모형 평면 × k) · 인쇄한 매트와 같아야 해요 |
| `mat.plan_cm` | 38 × 20 | 모형 평면 (B 24 + D 14) × 깊이 20 cm (설계 v3.6) |
| `mat.dictionary` · `marker_ids` | DICT_4X4_50 · 40 41 42 43 | 귀퉁이 마커 (뒤-왼 · 뒤-오 · 앞-오 · 앞-왼) |
| `mat.marker_size_m` · `marker_inset_m` | 0.15 · 0.02 | 마커 한 변 (인쇄 뒤 **실측값**) · 매트 가장자리 → 마커 바깥 변 |
| `mat.extra_markers` | [] | 더 붙인 마커 `[{"id":44,"center_m":[x,y],"size_m":0.15}]` |
| `mat.min_markers` | 2 | 바닥 보정에 필요한 최소 마커 수 |
| `mat.redetect_s` | 10 | 마커를 다시 찾는 간격 (auto: 바닥 갱신 · fixed: 마커 수 · 어긋남 확인만) · 0 = 시작할 때만 |
| `mat.margin_m` | 0.3 | 매트 밖 이 거리까지는 `out`으로 유지 · 더 멀면 버림 |
| `mat.floor_mode` | `auto` | `auto` (마커 → 실패하면 floor_file) · `fixed` (floor_file만 · 고정 스탠드) |
| `mat.floor_file` | `""` | `--save-floor`로 저장한 바닥 보정 · auto에서 없거나 깨져도 멈추지 않음 · fixed에서는 필수 |
| `zones[]` | B 0~26 · D 26~40 | `name` · `rect_cm` 또는 `polygon_cm` (모형 cm) · `max_persons` (over_capacity · null = 안 봄) |
| `doors_cm` | outer x 40 · inner x 26 | 문 자리 (그림 · 인쇄용) |
| `detector.model` · `sha256` | `""` | ONNX 경로 (저장소에 없음 · RC카 model zoo) · sha256을 비우면 검사 안 함 |
| `detector.threshold` · `nms_iou` · `max_det` · `threads` | 0.25 · 0.5 · 100 · 3 | RC카 B 모델 운영값 |
| `detector.letterbox` · `pad_value` | true · 114 | RC카와 같은 전처리 |
| `detector.pre_size` | 448 × 336 | 감지 전에 **비율을 지켜** INTER_AREA로 줄임 (RC카 카메라 크기) · null = 안 함 |
| `filter.bottom_margin_px` | 3 | 상자 아래가 화면 아래 끝에서 이 안이면 발이 잘린 것으로 보고 버림 (`edge`) |
| `filter.use_size_filter` · `min_height_m` · `max_height_m` · `size_tolerance` | true · 1.0 · 2.1 · 0.35 | 그 자리 사람 키로 예상한 상자 높이 ±35% 밖이면 버림 (`size` · 렌즈 보정이 있을 때만) |
| `tracker.gate_m` · `min_hits` · `coast_s` · `lost_timeout_s` | 0.7 · 2 · 0.5 · 1.5 | 짝짓기 거리 · 번호 공개 · 예측으로 버티는 시간 · 지우는 시간 |
| `tracker.meas_std_m` · `accel_std_mps2` | 0.08 · 2.0 | 칼만 잡음 |
| `tracker.zone_debounce` · `zone_margin_cm` · `event_zones` | 2 · 1.0 · B D | 구역 바뀜 확인 횟수 · 경계 안쪽 여유 · 이벤트를 내는 구역 |
| `mqtt.host` · `port` · `client_id` · `keepalive_s` | localhost · 1883 · vision-pi · 30 | 브로커 |
| `mqtt.username` · `password_env` | `""` · VISION_MQTT_PASSWORD | 비밀번호는 **환경 변수에만** |
| `mqtt.topics` · `qos` | vision/persons · events · status · 0 1 0 | 주제 · QoS |
| `mqtt.persons_hz` · `status_hz` · `lwt` | 5 · 1 · true | 보내는 빈도 · 끊기면 브로커가 vision_lost를 대신 보냄 |

## 📐 좌표

| 좌표 | 원점 · 방향 | 단위 |
|---|---|---|
| 프레임 px | 왼쪽 위 · u 오른쪽 · v 아래 (처리 프레임 크기 기준) | px |
| 매트 | **뒤-왼쪽 귀퉁이 (ID 40 · B 쪽)** · x → 오른쪽(D 쪽) · y → 앞(카메라 쪽) · z → 바닥 아래 | m |
| 모형 평면 | 매트 m × 100 ÷ k · B x 0~24 · D x 24~38 · 깊이 0~20 (3D 설계 v3.6의 x와 같음 · y = z_3d + 10) | cm |

- 카메라는 매트 **앞쪽**에 서서 뒤쪽을 봐요 → 화면 왼쪽 B · 오른쪽 D · 마커 그림의 위쪽은 매트 뒤를 향해요.
- 발 위치 = 상자 아래 가운데 → 렌즈 왜곡 보정 → 호모그래피 → 매트 m → 구역 (매트 밖 margin 안은 `out`).
- 구역 경계는 반열림 (왼쪽 · 뒤쪽 경계 포함) → 한 점이 두 구역에 겹치지 않아요.

## 📨 메시지

JSON 한 줄 · 빈칸 없음 · `ts` = 유닉스 시각(초 · 비전 Pi 시계) · 좌표 · conf 소수 2자리 · vision.md 3장 형식 그대로.

| 주제 | 언제 | 예시 |
|---|---|---|
| `vision/persons` | 약 5 Hz (사람이 없어도 빈 목록) | `{"ts":1797379200.2,"persons":[{"id":3,"x_m":1.12,"y_m":0.64,"zone":"D","conf":0.81}]}` |
| `vision/events` | 일이 생겼을 때 (QoS 1) | `{"ts":1797379201.0,"name":"zone_enter","id":3,"zone":"B"}` |
| `vision/status` | 1 Hz | `{"ts":1797379201.0,"fps":5.1,"markers":4,"ok":true}` (`markers` = 보이는 매트 마커 수 · `ok` = 바닥 보정 있음) |

vision.md에 예시가 없는 이벤트 항목 — 💡 제안

| 이벤트 | 항목 | 언제 |
|---|---|---|
| `zone_leave` | `ts` · `name` · `id` · `zone` | 구역에서 나감 · 사라짐 |
| `over_capacity` | `ts` · `name` · `zone` · `count` · `max` | 구역 인원이 `max_persons`를 넘는 순간 한 번 |
| `count_mismatch` | `ts` · `name` · `zone` · `rfid` · `camera` | RFID 인원 ≠ 카메라 인원 (V1 · RFID 인원을 어디서 받을지 미정) |
| `vision_lost` | `ts` · `name` · `reason` | `camera`(읽기 실패) · `no_floor`(바닥 보정 없음) · `mqtt_disconnect`(LWT · 끊긴 시각을 몰라 `"ts":null`) |

- 영상 파일 · 사진 폴더로 돌릴 때는 보내는 간격을 **영상 속 시각**으로 맞춰요 → 최대 속도로 돌려도 영상 1초마다 persons 5번 · status 1번.
- `--log-csv` 기록 (evaluate.py): `t_s,ts,frame,kind,id,x_m,y_m,zone,conf,n_det,n_used,latency_ms,floor_ok,markers` · kind = `frame`(프레임마다) · `meas`(걸러낸 뒤 · 추적 전) · `track`(추적 결과)

## 🧪 합성 시험 (2026-12-19 · 실제 카메라 · 모델 없이)

조건: 이 PC (Python 3.13.18 · OpenCV 5.1.0) · 그림은 모두 합성 · 사람 감지는 **가짜 감지기**(정답 상자 + 2 px 잡음 · 놓침 2% · 엉뚱한 상자 1.5%) · 사람 한 명이 P01~P12에 3초씩 · 10 FPS 53초(530장) · 결과 파일은 저장소 밖

| 시험 | 조건 | 결과 |
|---|---|---|
| 렌즈 보정 | 합성 IMX477 2028×1520 + 6mm(가정 왜곡) · a3 보정판 28장 | 재투영 RMS 0.078 px · fx 1936.0 (참 1935.4 · +0.03%) · 화각 55.3° × 42.9° (rig-plan.py 계산값과 같음) · 화면 전체에서 참 렌즈와 차이 중앙값 0.5 · 최대 1.7 px |
| 위치 · 방 1 | 6mm · 높이 2.3 m · 스탠드 2.00 m · 기울기 29.1° (rig-plan.py k 3) · 마커 auto · 상자 가운데 x = 발 가운데 | 바닥 맞춤 0.0 cm · 위치 오차 중앙값 1.3 cm · p90 2.2 cm · 재현율 0.964 · 정밀도 1.000 · 구역 맞음 100% |
| 위치 · 방 2 | 높이 2.0 m · 스탠드 2.2 m · 22.6° · 방향 −2° · 옆 −5 cm · 마커 auto | 중앙값 1.3 cm · p90 2.3 cm · 재현율 0.984 |
| 방 1 저장값으로 방 2 (fixed) | 스탠드가 바뀐 경우 | 경고 "저장값과 18 cm 달라요" · 중앙값 14.5 cm (고정 스탠드 기준 20 cm 안이지만 실제로는 어긋남) |
| 메시지 | 사진 폴더 · 최대 속도 (약 90 fps) | persons 265 · status 62 · events 12 (53초 영상) |
| 오류 | 깨진 floor_file · 마커 없음 · k가 다른 floor_file · 렌즈 보정 파일 없음 | 멈추지 않고 경고 + `vision_lost no_floor` · fixed에서 파일 문제면 이유를 말하고 끝 코드 2 |

⚠ 합성에서 본 두 가지 (실제 V0에서 확인 필요)
- **상자 가운데 ≠ 발 가운데**: 카메라가 내려다보면 매트 옆쪽 사람은 바깥으로 기울어 보여요 → 상자 가운데 x가 바깥으로 밀림. 합성(k 3)에서 가장자리 점 ±8~9 cm · 전체 중앙값 5.5 cm (발 가운데를 쓰면 1.3 cm).
- **발끝**: 상자 아래 끝이 발 가운데보다 12 cm 앞(발끝)이라고 두면 y가 +12 cm 밀려 중앙값 13.3 cm → V0 기준(10 cm) 못 미침. 실제 치우침은 `evaluate.py`의 "평균 치우침" · 점별 오차로 확인 → 보정 방법은 V0 결과를 보고 정해요.

## ⚠ 확인 필요 (하드웨어 · 모델이 있어야)

- picamera2 설정 · 센서 시각 · 전체 화각 모드 (Pi 4 + HQ 카메라)
- 실제 B 모델(ONNX) 감지 성능 — 위에서 비스듬히 보는 시점 (RC카는 낮은 시점으로 학습) · Pi 4 FPS · 지연
- 실제 MQTT 브로커 연결 · LWT
- 인쇄 배율 · 매트 실측 · 마커 크기 · 실제 렌즈 왜곡 · 보정 RMS
- 설치 시간 (≤ 10분) · 방을 옮겨도 같은지

## 🔗 관련

- 설계 → [`parts/integration/vision.md`](../../parts/integration/vision.md) · 관제 서비스 → [`control-system.md`](../../parts/integration/control-system.md) 2장 · 메시지 → [`interface.md`](../../parts/integration/interface.md)
- 버스 토픽 → [`pi/common/topics.py`](../common/topics.py) · 관제 화면 → [`pi/dashboard/`](../dashboard)
