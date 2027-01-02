# 📊 측정 데이터

[첫 화면](../README.md)

코드 시험에 쓰는 **작은 샘플만** 둬요. 원본은 팀 드라이브에 있어요.

지금 있는 샘플은 [공기·청정의 먼지 센서 PPD42NS](air-clean/README.md)예요.

| 항목 | 규칙 |
|---|---|
| 자리 | `data/<파트>/` (`air-clean`, `temp-humid`, `integration`). 처음 넣을 때 폴더를 만들어요 |
| 파일 이름 | `YYYYMMDD_<부품>_<조건>.csv`. 예: `20270105_sdp810_door-closed.csv` |
| 첫 줄 | 단위를 붙인 열 이름. 예: `time_s,dp_pa,pm25_ugm3` |
| 잰 조건 | 장소, 시간, 설정을 `파트/<파트>/작업기록.md`에 함께 적어요 |

메가 시험 스케치의 값은 [`serial_log.py`](../pi/tools/serial_log.py)가 이 이름으로 저장하고, 맨 앞에 PC 시각 열을 붙여요.

```bash
cd pi
python -m tools.serial_log --port COM5 --part sdp810 --cond door-closed --out ../data/air-clean
```

윈도우가 아니면 `COM5` 자리에 `/dev/ttyACM0`처럼 적어요. 정한 시간만 받으려면 `--duration 600`(초)을 붙여요.
