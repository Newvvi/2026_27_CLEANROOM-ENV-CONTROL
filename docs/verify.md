# 시험과 돌려 보기

코드를 고친 사람이 "아직 맞게 도는지"를 확인하고, 부품이 오면 무엇을 어떤 순서로 재는지 보는 문서예요. 하드웨어가 없어도 1~3장은 노트북에서 할 수 있어요. 결과는 숫자와 조건을 함께 [통합 LOG](../parts/integration/LOG.md)에 적어요.

| 하고 싶은 일 | 볼 곳 |
|---|---|
| 고친 코드가 맞는지 한 번에 확인 | [1장](#1-한-번에-확인) |
| 가짜 메가로 관제 화면 띄워 보기 | [2장](#2-하드웨어-없이-띄워-보기) |
| 부품을 받아서 재기 | [4장](#4-부품-시험) |
| 다 만든 모형이 목표를 지키는지 | [5장](#5-모형-전체-시험) |

## 1. 한 번에 확인

```bash
cd pi
python -m pip install -r requirements.txt        # 한 번만. 비전까지: requirements-vision.txt
python -m tools.verify                           # 전부, 3~5분
python -m tools.verify --quick                   # 비전과 메가 컴파일 빼고
python -m tools.verify --only dashboard --keep   # 한 단계만, 로그와 임시 DB 남기기
```

Python 3.11 이상이면 되고 윈도우 PowerShell에서도 같아요. **실패가 0이면 통과**예요 (끝 코드 0). 준비물이 없는 단계는 "건너뜀"으로 나오고 실패가 아니에요. 시험용 PIN은 실행할 때마다 새로 만들고 저장하지 않아요. `pi/.env`는 읽지 않아요.

| 단계 | 하는 일 | 더 필요한 것 | 2026-12-20 결과 |
|---|---|---|---|
| `clock` | 파이 시각이 갑자기 바뀔 때의 시험 | | 통과 |
| `vectors-sim` | 가짜 메가에 시험 벡터 | | 통과 54, 실패 0, 건너뜀 1, 45초 |
| `vectors-fw` | 메가 코드를 PC용으로 빌드해 같은 벡터 | C++ 컴파일러(g++, clang++, `pip install ziglang`), ArduinoJson 6.21.x (`ARDUINOJSON_DIR`) | 통과 54, 실패 0, 건너뜀 1, 46초 |
| `collector` | 가짜 메가 값을 40초 기록 | | 초 기록 1,152줄, 1분 집계 36줄, 이벤트 5개, 오류 0 |
| `dashboard` | 화면 파일, 로그인, 역할, 명령, 감사 기록 | | 전부 통과 (틀린 PIN 거절, 운영자의 목표값 변경 403) |
| `vision` | 합성 장면으로 사람 위치 찾기 | `requirements-vision.txt` | 재현율 0.980, 정밀도 1.000, 위치 오차 중앙값 0.061m, p90 0.095m |
| `avr` | 실제 메가용 컴파일 | arduino-cli, `arduino:avr` 코어, Servo | 플래시 25,746바이트, 전역 RAM 2,013바이트 |

조건은 윈도우 11 노트북, Python 3.11, 가짜 메가예요. 그날의 설계(에어샤워 v0.2)로 돌린 값이고, 줄 수는 PC에 따라 조금 달라요.

**v0.3 코드 결과 (2026-12-23, 리눅스 PC, 가짜 메가).** 시험 벡터는 가짜 메가와 메가 코드 모두 통과 62, 실패 0, 건너뜀 1이에요. 출입과 고장 상황은 44개를 모두 통과했어요. 메가용 컴파일은 플래시 29,754바이트, 전역 RAM 2,425바이트예요. 차압, 먼지, 팬 회전수, 온습도는 가짜 값이에요. 비전은 이날 돌리지 않았어요.

### 시험 벡터

메가가 받을 줄과 돌려줄 답을 적어 둔 파일이 [`protocol_vectors.json`](../pi/common/protocol_vectors.json)이에요. 가짜 메가, PC용으로 빌드한 메가 코드, 실제 메가에 **같은 벡터**를 넣어 셋이 똑같이 답하는지 봐요.

**케이스 60개 + 켜짐 1개 + 관찰 2개 = 63개.** 기본 실행은 62개예요. `manual_timeout`(수동 10분)은 오래 걸려서 `--slow`를 붙일 때만 돌아요. 다른 문서는 이 숫자를 적지 않고 여기로 링크해요.

```bash
python -m tools.proto_check --list                          # 시험 목록
python -m tools.proto_check --port socket://127.0.0.1:7000  # 가짜 메가 (먼저 python -m sim)
python -m tools.proto_check --port socket://127.0.0.1:7001  # PC용 메가 코드 (firmware/integration/host-sim/build.py)
python -m tools.proto_check --port COM5                     # 실제 메가 (윈도우. 리눅스는 /dev/ttyACM0)
```

결과 표는 `pi/local/reports/`에 남고 저장소에는 올라가지 않아요.

### 올리면 GitHub이 돌리는 검사

브랜치에 push하면 GitHub이 스스로 돌리고, 결과는 저장소의 **Actions** 탭과 커밋 옆 표시(✓, ✗)로 보여요. ✗가 떠도 합치는 것은 막지 않아요. 누르면 어느 파일의 몇째 줄인지 나와요.

| 검사 | 언제 | 하는 일 |
|---|---|---|
| [`docs-check.yml`](../.github/workflows/docs-check.yml) | push할 때마다 | [`repo_check.py`](../.github/scripts/repo_check.py): 문서 링크, 핀 번호, 설계와 그림, 파일 문법. 그리고 자바스크립트 문법 |
| [`code-check.yml`](../.github/workflows/code-check.yml) | `firmware/`나 `pi/`가 바뀔 때 | 스케치를 모두 실제 메가용으로 컴파일하고, 위의 `clock`부터 `dashboard`까지 다섯 단계를 돌려요. 비전은 빼요 |

스케치에 새 라이브러리를 쓰면 `code-check.yml`의 `LIBS`에 이름과 버전을 한 줄 더해요. 안 적으면 그 스케치는 건너뛰고 노란 알림이 떠요.

### 그 밖의 검사

| 명령 (저장소 맨 위에서) | 확인하는 것 |
|---|---|
| `python3 .github/scripts/repo_check.py` | 올리기 전에 문서, 핀, 설계, 문법을 한 번에 (몇 초, Node.js 필요) |
| `python3 firmware/integration/host-sim/run_scenarios.py` | 메가 코드를 PC용으로 빌드해 출입, 문 걸림, 정지, 준비됨, 온습도 값 끊김, TEC1-12706 과열, 누수 44가지를 가상 시간으로 돌림. `vectors-fw`와 같은 준비물이 필요하고, 자동 검사에는 없음 |
| `python3 pi/tools/airlock_check.py` | 출입 순서가 꼬이지 않는지 모든 경우를 따라감 ([결과](../parts/integration/air-shower.md#순서가-꼬이지-않는지-검사)) |
| `python3 hardware/design/tools/return_flap.py` | 리턴 플랩 계산표 ([표](../parts/air-clean/return-flap.md)) |
| `python3 hardware/design/make_all.py --check` | 설계 파일과 그림, 선 길이 표, 재단표가 서로 맞는지 ([설명](../hardware/design/README.md)) |

## 2. 하드웨어 없이 띄워 보기

```bash
cd pi
python -m sim                                                         # 창 1: 가짜 메가
python -m dashboard.dev --set collector.port=socket://127.0.0.1:7000  # 창 2: http://127.0.0.1:8080
```

버튼까지 눌러 보려면 창 2를 열기 전에 시험용 PIN을 정해요. PIN이 없으면 보기만 돼요. 끝나면 지워요.

```bash
export CR_OPERATOR_PINS=eng:2580:engineer,op:1470        # bash
$env:CR_OPERATOR_PINS="eng:2580:engineer,op:1470"        # PowerShell
```

화면을 고친 뒤에는 이것을 눈으로 봐요.

- L1 정면 그림의 색과 회색 빗금(끊긴 값)이 보이는지
- 정지 요청 → 확인 창 → 비상 정지 화면 → 리셋 → 자동 (리셋은 `eng`로만)
- 경보: 리셋 뒤 "복귀, 미확인"으로 남고 "모두 확인"을 누르면 0이 되는지
- 목표값은 `eng`만 바꿀 수 있는지
- L3 그래프와 CSV 내려받기, L4 진단
- 폭 390px(휴대폰)에서 옆으로 넘치지 않는지, 브라우저 콘솔 오류 0

2026-12-20에 Edge로 위 항목을 확인했어요. 경보 보류 버튼만 실제로 못 눌러 봤어요. 가짜 메가가 중간·낮은 경보를 만들지 못해서예요.

| 정지 요청 확인 창 | 경보와 기록 | 휴대폰 |
|---|---|---|
| ![정지 요청 확인 창](images/dashboard-s1/07-estop-confirm.png) | ![경보와 기록 화면](images/dashboard-s1/06-alarms-log.png) | <img src="images/dashboard-s1/09-phone-l1.png" alt="휴대폰 폭의 L1 화면" width="180"> |

캡처 속 값은 모두 가짜 메가가 만든 값이고, 센서 이름은 지금 표보다 예전 것이에요.

## 3. 고친 뒤 특히 볼 것

| 고친 곳 | 확인할 것 |
|---|---|
| 메가 코드 (`firmware/main`) | `millis()`가 넘쳐도 시간 비교가 맞는지 (`ms_passed`). 같은 id의 비상 정지도 실행되는지. 가짜 메가와 **같은 벡터**를 통과하는지. `run_scenarios.py`가 모두 통과하는지 |
| 메시지, 기록 (`pi/common`, `pi/collector`) | 벡터 파일을 함께 고쳤는지. 시각 보정이 두 번 들어가지 않는지. 다시 연결됐을 때 묵은 경보가 정리되는지 |
| 관제 화면 (`pi/dashboard`) | 역할별 권한, 위험한 명령의 확인 창, 끊긴 값이 정상처럼 보이지 않는지 |
| 비전 (`pi/vision`) | [vision.md 6장](../parts/integration/vision.md#6-시험-방법) 기준 |
| 파이 설치 (`pi/deploy`) | 비밀번호가 `.env`에만 있는지, udev ID, 시각 도우미의 범위 검사, `preflight.py` 통과 |

## 4. 부품 시험

다른 파트를 기다리지 않고 할 수 있는 순서예요. T5는 메가와 USB 케이블만 있으면 돼요. 통과 기준은 시작값이고 실측을 보고 고쳐요.

순서: **T5 → T3 → T10 → T2 → T1 → T9** (메가), **T6 → T4** (파이). T7은 안쪽 카메라를 켤 때, T8은 비전을 할 때 해요.

| 시험 | 준비물 | 방법 | 통과 기준 |
|---|---|---|---|
| **T5 메가 통신** | 메가, USB A-B | `firmware/main` 업로드 → `proto_check --port` → 1시간 두고 `hb`의 `lmax`, `ram` 기록 → 명령 100번 보내기 | `hello`에 `proto: 2`, 벡터 전부 통과, `lmax` 30ms 이하, 남은 SRAM 1,500바이트 이상, 재시작 없음, 명령 실패 0 |
| **T3 RGB LED** | RGB LED #1, `rgb-led` 스케치 | 핀 표시 사진 → 공통 음극인지 양극인지 → 7색 | 7색이 나오고 1m 밖에서 구별됨, 핀 하나 20mA 이하 |
| **T10 문 위 LCD** | LCD1602 + I2C 백팩 ×2, `firmware/main` | 레일 5V에 VCC, GND, 쉴드에 SDA, SCL → 켜고 단어 보기 → 백라이트와 대비(백팩의 파란 저항) 맞추기 → 하나를 뺐다가 다시 꽂기 | 두 개 모두 READY / TAP CARD가 1m 밖에서 읽힘. 하나를 빼도 문 순서가 돌고 `lmax` 30ms 이하, 다시 꽂으면 5초 안에 단어가 돌아옴 |
| **T2 초음파** | HC-SR04, 14 × 20 × 20cm 상자, 키 7cm 넘는 사람 모형 | 정면 벽 안쪽 문 옆에 달고 빈 상자 2분 → 모형 2분 → 자리 3곳 → 벽 가까이 → 문을 천천히 여닫기 | 빈 거리(계산값 18.4cm)와 모형의 차이가 표준편차의 5배 이상, 잘못 감지 0회/2분. 이 차이로 `sh.occ_cm`을 정함 |
| **T1 서보 7개** | SG90 ×5, SF006C ×2, 서보 보드의 5V (메가 5V 핀으로 돌리지 않기), `servo` 스케치 | 하나씩 0 → 180° 천천히 → 문을 달고 열림·닫힘 각도 → 슬로모션으로 시간 → 7개를 동시에 요청 | 걸리지 않고 1초 이하, 7개가 하나씩 차례로. SF006C는 문을 손으로 막았을 때 클러치가 미끄러지고, 놓은 뒤 닫힘 각도가 그대로. 값을 `config.h`에 |
| **T9 워치독** | 메가 | [시험 순서](../firmware/main/README.md#11-워치독-시험) | 멈춘 뒤 `hello`가 다시 오고 정상 |
| **T6 파이 서비스** | 파이 4, microSD, T5를 마친 메가 | [`pi/deploy`](../pi/deploy/README.md) 설치 → 핫스팟 → 노트북으로 시각 맞춤 → `preflight.py` | 전원을 켜고 2분 안에 화면 "온라인", 휴대폰 2대 접속, 점검 전부 통과 |
| **T4 RFID** | RC522 (**3.3V만**), 카드, 키태그 | SPI 켜기 → 0, 1, 2, 3, 4cm에서 20번씩 → 우드락 한 장을 사이에 두고 반복 → 두 개를 번갈아 | 우드락을 두고 2cm에서 20번 중 19번 이상. 선 100cm에서 안 되면 SPI 속도를 낮춤 |
| **T7 안쪽 카메라** (지금은 모형, 결정 74) | OV5647, 파이 한 대 더 | `rpicam-hello --list-cameras` → 화면에서 영상 → 30cm 거리에서 보이는 폭 재기 | 640×480, 초당 10장 이상, CPU 30% 이하 |
| **T8 비전 렌즈 보정** | HQ 카메라, 6mm 렌즈, 인쇄한 ChArUco 보드 (A3) | [`pi/vision`](../pi/vision/README.md) 순서 | 다시 그린 점의 오차 RMS 0.5픽셀 이하 |

기록 파일은 [`data/README.md`](../data/README.md) 이름 규칙을 따라요. 예: `20270105_hc-sr04_empty.csv`, `20270105_rc522_distance.csv`(`distance_cm,board_mm,tries,ok`). 시리얼 값은 [`serial_log.py`](../pi/tools/serial_log.py)가 PC 시각을 붙여 저장해요. 장소, 전원(USB인지 어댑터인지), 부품 이름을 LOG에 함께 적어요. 센서 보정은 [`sensors.md`](sensors.md#3-보정-순서)에 있어요.

## 5. 모형 전체 시험

같은 시험을 가짜 메가로 먼저, 실제 모형에서 한 번 더 해요. 공장 시험(FAT)과 현장 시험(SAT)을 나누는 방식이에요 ([EU GMP Annex 15](https://health.ec.europa.eu/system/files/2016-11/2015-10_annex15_0.pdf)).

| 차례 | 확인 |
|---|---|
| 설치 | 배선이 도면과 같은지, 메가 코드 버전, 센서 영점(차압 0Pa) |
| 동작 | 아래 인터록 전부, 경보, 모드 바꾸기, 파이 연결 끊기, 정지와 리셋, 출입 |
| 성능 | 30분 연속 + 10분마다 출입 1번을 하면서 6장의 숫자 기록 |

인터록은 위험한 동작을 막는 규칙이에요. "상황 시험"은 [`run_scenarios.py`](#그-밖의-검사)의 이름이에요.

| 번호 | 조건 | 메가가 할 일 | 시험 |
|---|---|---|---|
| I-01 | 한 문이 열린 채 다른 문 열기 | 거절 `interlock` | 벡터 `interlock`, `dup_rejected` |
| I-02 | 한 문이 닫힌 뒤 1.5초가 지나기 전에 다른 문 | 기다림 | 상황 시험 `exit` |
| I-03 | 문이 열린 채 분사 | 분사하지 않음 | 상황 시험 `enter` |
| I-04 | 수동 중 파이 연결 끊김 | 자동으로 돌아감 | 벡터 `link_lost` |
| I-05 | 비상 정지 중 다른 명령 | `reset`만 받음 | 벡터 `estop_blocks_*` |
| I-06 | [TEC1-12706을 끄는 기준](../parts/temp-humid/temp-humid-control.md#tec1-12706을-끄는-기준)의 각 줄 | 그 키트의 TEC1-12706만 끔. 다른 키트와 P12 Pro ×2는 계속 | 상황 시험 `kit_*` (계산 모형). 실물은 온습도 코드가 들어온 뒤 |
| I-07 | 준비됨이 아닐 때 `enter` | 거절 `not_ready`. `exit`는 됨 | 상황 시험 `boot`, `boot_exit`, `ready_lost` |
| I-08 | 누수 감지선 S13이 젖음 (젖은 휴지) | 가습실 12V 팬 끔, 가습실 문 닫음, 경보. 나머지는 계속 | 감지는 상황 시험 `leak`. 팬과 문은 모형 |
| I-09 | 문에 물건을 끼움 | 2번 더 밀고 `door_jam`. 바깥문이 걸리면 바깥문은 열린 채, 안쪽 문은 닫힌 채. 안쪽 문이 걸리면 바깥문은 열리지 않음 | 상황 시험 `jam_*`, 그다음 모형 |
| I-10 | 정지 요청, 그리고 `reset` | 정지 중에도 P12 Pro ×2는 돎. `reset` 뒤 팬 먼저, 30초 뒤 나머지 ([순서](control-system.md#켜는-순서와-끄는-순서)) | 상황 시험 `boot`, `estop`, 그다음 모형 |
| I-11 | S1 선을 뽑음 | 10초 뒤 S2 값으로 제어. 다시 꽂으면 S1로 | 상황 시험 `env`, 그다음 모형 |

메가 코드에 아직 없는 규칙이 있어요 ([어떤 것](interface.md#12-코드에-아직-없는-것)). 그 줄은 코드가 들어온 뒤 시험해요.

함께 재는 것도 있어요.

| 시험 | 누구와 |
|---|---|
| 출입 순서 전체 시간(들어가기, 나가기), 문이 열릴 때 떨어지는 차압과 돌아오는 시간 | 임건우 |
| 세 파트 코드를 한 메가에 올렸을 때의 `lmax`, `ram` | 임건우, 허남현 |
| TEC1-12706 두 개와 팬이 도는 동안 서보와 센서 값이 흔들리지 않는지 | 허남현 |

## 6. 결과로 보여 줄 숫자

모두 파이에 1초마다 남는 기록에서 계산해요. 목표 숫자의 까닭은 [`process-basis.md`](process-basis.md)에 있어요 (결정 21, 44).

| 숫자 | 어떻게 구하나 |
|---|---|
| 차압이 +10~15Pa에 있던 시간 (%) | S9 SDP810 |
| 온도 21 ± 1°C, 습도 45 ± 5%에 있던 시간 (%) | S1 AHT20+BMP280 |
| 0.5µm보다 큰 먼지가 바깥에 비해 줄어든 비율 (%) | S7 PM-G7 하나를 바깥, 팬 끔, 팬 켬 자리로 옮겨 비교 |
| 문이 열린 뒤 차압과 먼지 수가 돌아오는 시간 (초) | 출입 이벤트와 S9, S7 기록을 묶음 |
| 경보 수, 경보 뒤 정상으로 돌아온 시간 | 경보 기록 |
| 명령을 보내고 실행되기까지 (ms), 실패한 메시지 수 | 명령 기록, 시험 벡터 결과 |
| 연속으로 돈 시간, 메가 재시작 수 | `hello`와 `hb` 기록 |
| 외부 카메라의 위치 오차와 인원 정확도 (비전을 할 때) | [V0 평가](../parts/integration/vision.md#6-시험-방법) |

## 7. 아직 확인하지 못한 것

- 실제 메가: 시험 벡터, 워치독, `lmax`, 남은 SRAM (T5, T9)
- 파이: 설치, 재부팅 뒤 자동 시작, 핫스팟 (T6)
- 비전: 실제 렌즈와 매트, 파이 4의 속도, 설치 시간
- 설계에는 있고 코드에 없는 것: [`interface.md` 12장](interface.md#12-코드에-아직-없는-것)
