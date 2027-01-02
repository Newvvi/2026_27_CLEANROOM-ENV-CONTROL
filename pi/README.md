# 🖥 라즈베리파이 코드

[첫 화면](../README.md)

Raspberry Pi 4에서 도는 파이썬 코드예요. 메가가 보내는 값을 저장하고, 관제 화면을 보여 주고, 화면에서 누른 명령을 메가로 보내요. 제어는 메가가 해서 파이가 꺼져도 모형은 돌아요.

| 폴더 | 하는 일 |
|---|---|
| [`collector/`](collector) | 메가와 USB로 이야기하고 값, 이벤트, 경보를 SQLite에 저장 |
| [`dashboard/`](dashboard) | 웹 관제 화면과 API, PIN 로그인 |
| [`vision/`](vision) | 외부 카메라로 사람 위치 찾기 ([안내](vision/README.md)) |
| [`common/`](common) | 메시지 형식, 설정, 시각, 시험 벡터 |
| [`sim/`](sim) | 가짜 메가 (하드웨어 없이 개발할 때) |
| [`tools/`](tools) | 한 번에 검증, 시험 벡터, 시리얼 저장 |
| [`deploy/`](deploy) | 파이에 설치하고 켤 때마다 돌게 하기 ([안내](deploy/README.md)) |

카드로 드나들기([`access/`](access), RC522)는 카드 읽기 시험까지 있고, 서비스는 만들 것이에요. 안쪽 카메라 OV5647은 지금은 모형이라 영상 서비스(`camera`)는 켤 때 만들어요 ([결정 74](../docs/결정_기록.md)).

## 하드웨어 없이 띄우기

Python 3.11 이상이 필요해요.

```bash
cd pi
python -m pip install -r requirements.txt
python -m sim                                                         # 창 1: 가짜 메가
python -m dashboard.dev --set collector.port=socket://127.0.0.1:7000  # 창 2: http://127.0.0.1:8080
```

창 2의 명령 끝에 `--demo-vision`을 붙이면 가짜 사람 3명과 가짜 영상도 나와요. 영상은 [시험용 PIN](../docs/시험_방법.md)으로 로그인해야 보이고, 그림을 그리는 데 Pillow가 필요해요.

고친 뒤에는 `python -m tools.verify`로 전부 확인해요. 자세한 것은 [시험과 돌려 보기](../docs/시험_방법.md)에 있어요.

## 규칙

- PIN, 와이파이와 MQTT 비밀번호는 `pi/.env`에만 적어요. 저장소에 올라가지 않아요. 견본은 [`env.example`](deploy/env.example)이에요.
- 설정 기본값은 [`config.default.json`](common/config.default.json)에 있어요.
- 메시지를 바꾸면 [메시지 형식](../docs/메가_라즈베리파이_메시지_형식.md)과 [`protocol_vectors.json`](common/protocol_vectors.json)을 같이 고쳐요.
