# 🧰 도구

[첫 화면](../../README.md) › [AI 모델 개발](../README.md)

`ai-model/` 폴더에서 실행해요. 명령은 [실행 방법](../실행_방법.md)에 있어요.

**지금 쓰는 것**

| 파일 | 하는 일 |
|---|---|
| [`exhibition/`](exhibition/README.md) | 전시 영상에서 사진 뽑기, 라벨, 채점, 추가 학습 |
| `get_model.py` | 모델 B를 받고 sha256 확인 |
| `export_model.py` | 학습한 `best.pt`를 ONNX로 내보내기 (448 × 336도) |
| `compare_to_baseline.py` | 새 모델을 모델 B와 견줘 바꿀지 판정 |
| `diagnose_errors.py` | 놓친 사람과 잘못 찾은 상자의 원인 나누기 |
| `pack_code.py` | 코랩에 올릴 코드 묶음 |
| `smoke_exhibition.py` | 전시용 도구 전체를 그린 그림으로 시험 |

**RC카 실험에서 만든 것** (위의 도구가 일부를 불러 써요)

| 파일 | 하는 일 |
|---|---|
| `eval_v2.py`, `eval_runs.py`, `seed_mean.py` | 공개 사진으로 채점, 여러 학습을 한 번에 비교, 두 번 학습한 평균 |
| `prepare_coco_person.py` | 학습 사진 묶음 만들기 |
| `kd_labels.py` | 지식 증류에 쓸 교사의 답 만들기 |
| `contract_tests.py`, `smoke_model.py`, `smoke_pipeline.py` | 전처리와 내보낸 모델이 맞는지, 구조마다 도는지, 코랩 흐름이 끝까지 가는지 시험 |
| `latency_map/` | 파이 4 속도 지도에 쓸 모델 내보내기, 결과 합치기 |
| `dataset_stats.py`, `video_leak.py` | 학습 사진의 통계, 같은 영상이 학습과 시험에 섞였는지 보기 |
