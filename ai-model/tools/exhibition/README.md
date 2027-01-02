# 🎥 전시 영상 채점과 추가 학습

[첫 화면](../../../README.md) › [AI 모델 개발](../../README.md) › [도구](../README.md)

전시 카메라로 찍은 영상에서 모델 B가 사람을 얼마나 찾는지 채점하고, 모자랄 때만 이어서 학습하는 도구예요. 카메라 시험을 한 뒤에 써요.

카메라 높이가 달라도 그대로 써요 (지금 계획은 2.0m). `--height`는 메모일 뿐이고 계산에는 쓰지 않아요.

```mermaid
flowchart LR
  V[시험 영상] --> F[extract_frames] --> D[draft_labels] --> L[review_labels] --> S{score_exhibition}
  S -- 둘 다 0.95 이상 --> OK["그대로 사용"]
  S -- 임계값만 바꾸면 통과 --> T["임계값 바꾸기"]
  S -- 모자람 --> P[make_ft_data] --> C["코랩에서 run_ft"] --> S2["안 쓴 영상으로 다시 채점"] --> B[compare_to_baseline]
```

## 1. 사람 영상은 저장소 밖에만

- 데이터 폴더는 `~/cleanroom_vision_data`예요. Git 저장소 안의 경로를 넣으면 모든 도구가 멈추고, 이 검사를 끄는 옵션은 없어요.
- `python -s tools/exhibition/guard.py`는 `.gitignore`가 막는지, 올라갈 수 있는 사진, 영상, 라벨, 가중치가 있는지 봐요. `--install-hook`을 붙이면 커밋할 때마다 스스로 검사해요.

## 2. 채점 (노트북)

`ai-model/` 폴더에서 차례로 실행해요. 영상은 따로 찍은 것으로 3개 이상 준비해요. 같은 영상을 학습과 마지막 채점에 함께 쓰지 않기 위해서예요.

```bash
python tools/get_model.py                                                          # 처음 한 번
python -s tools/exhibition/extract_frames.py D:/cam/clip1.mp4 D:/cam/clip2.mp4 D:/cam/clip3.mp4
python -s tools/exhibition/draft_labels.py          # yolo26x가 라벨 초안을 만듦 (먼저 pip install ultralytics)
python -s tools/exhibition/review_labels.py         # 브라우저에서 고치기. Space = 확인하고 다음
python -s tools/exhibition/score_exhibition.py      # 끝 코드 0 통과, 1 모자람, 2 판정 못 함
```

- **448 × 336도 함께:** `score_exhibition.py --model <320 모델.onnx> <448 모델.onnx>`로 한 번에 채점해요. 고르는 기준은 [실제 영상으로 채점 2장](../../개발_과정/4_실제영상_채점.md#2-입력-크기-고르기)에 있어요.
- **판정:** 채점하는 영상의 모든 사진을 확인해야 통과나 모자람이 나와요. 다 확인한 영상만 채점하려면 `--sessions clip1 clip2`를 써요.
- **빨리 보기:** 라벨 없이 `extract_frames.py ... --persons 2`처럼 화면 속 사람 수만 적으면 임시 점수가 나와요. 통과 판정은 하지 않아요.
- **파이와 같은 조건:** 줄이는 순서(448 × 336 → 모델 입력), 임계값 0.25, NMS 0.5가 [`pi/vision`](../../../pi/vision/README.md)과 같아요. 스모크 시험이 두 코드의 상자가 같은지 견줘요.

## 3. 추가 학습 (코랩, 모자랄 때만)

```bash
python -s tools/exhibition/make_ft_data.py          # 영상 단위로 학습용, 고르기용, 마지막 채점용으로 나눔
python -s tools/pack_code.py                        # 코랩에 올릴 코드 묶음
```

1. 구글 드라이브의 `rc_v2` 폴더에 `exhibition_data.zip`, `rc_v2_code.zip`, `rc_v2_data.zip`, `init/rc_v2_p3_kd_B_s1_best.pt`를 둬요.
2. [`train_exhibition_colab.ipynb`](../../train_exhibition_colab.ipynb)를 T4로 열고 `CU_LEFT`에 화면의 남은 단위를 적은 뒤 Ctrl+F9를 눌러요.
3. `runs_exhibition/exhibition_B_320/model.onnx`를 받아 `score_exhibition.py --model`로 채점해요. 학습에 쓴 영상은 저절로 빠져요.

| 설정 | 입력 | 예상 단위 (여유 30% 포함, 추정) |
|---|---|---:|
| `exhibition_B_320` (기본) | 320 × 240 | 1.3 |
| `exhibition_B_448` | 448 × 336 | 2.0 |

RC카 학습에서 잰 값(T4 1.36단위/시간)으로 계산했고, 이 설정으로 GPU에서 재 본 적은 없어요.

- **예산:** 단위를 더 사지 않아요. `CU_LEFT`에서 `CU_RESERVE`를 뺀 만큼으로 끝나지 않는 학습은 시작하지 않아요. 중간에 멈춰도 가장 좋은 모델을 ONNX로 남겨요.
- **예전 성능 지키기:** 예전 사진을 45% 섞고, 예전 검증 사진의 mAP가 0.02 넘게 떨어진 모델은 고르지 않아요. 그런 모델이 더 좋았으면 `model_any.onnx`로 따로 남겨요.
- **마지막 채점용 영상:** 한 번 학습 묶음에 넣은 영상은 마지막 채점에 쓸 수 없어요 (`ft_history.json`에 기록). 묶음만 만들고 학습하지 않았으면 `--last-unused`로 그 기록을 빼요.
- **학습 사진을 바꿨을 때:** `runs_exhibition/exhibition_B_320` 폴더의 이름을 바꾼 뒤 실행해요. 옛 결과와 섞이지 않게 그대로는 시작하지 않아요.
- **메모리:** 사진을 RAM에 올리지 않고(`cache=False`) 읽는 일꾼은 하나(`workers=1`)예요.

## 4. 새 모델로 바꾸기

1. `python -s tools/compare_to_baseline.py <새 모델.onnx> --exhibition ~/cleanroom_vision_data`로 예전 사진과 전시 영상 둘 다 견줘요. 끝 코드 0일 때만 바꿔요.
2. 파일을 파이의 `pi/vision/local/models/`에 넣고 `pi/vision/config.json`의 `detector.model`을 고쳐요. 입력 크기는 모델 파일에서 읽어요.
3. 파이에서 `cd pi && python -m vision.detector --model vision/local/models/<새 모델.onnx> <사진들>`로 1장에 걸리는 시간을 재요.
