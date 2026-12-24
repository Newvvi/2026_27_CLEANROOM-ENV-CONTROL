# 🪪 출입 카드

RC522 #1(들어가기)과 #2(나가기)로 카드를 읽는 코드예요. 지금은 카드 읽기 시험까지만 있어요. 카드 등록, 안/밖 기억, 문 열기는 아직 없어요.

| 파일 | 하는 일 |
|---|---|
| [`rc522.py`](rc522.py) | SPI로 RC522와 이야기하고 카드 번호를 읽음 |
| [`card_test.py`](card_test.py) | 두 리더를 번갈아 읽고, 끝나면 리더별 횟수를 보여 주는 시험 |

배선은 [`pinmap.md`](../../hardware/pinmap.md)의 RC522 #1과 #2예요. 파이에서 SPI를 켜고(`/dev/spidev0.0`과 `/dev/spidev0.1`이 보여야 해요) `spidev`, `lgpio`가 있는 파이썬으로 돌려요.

```bash
cd pi
python3 -m access.card_test --version-only   # 연결 확인: 0x00이나 0xFF면 배선 문제
python3 -m access.card_test                  # 카드 읽기, Ctrl+C로 끝
```

- RST 선을 두 리더가 함께 써서, 이 프로그램은 한 번에 하나만 돌려요. 두 개를 돌리면 나중 것이 먼저 것의 리더를 초기화해요.
- 읽는 리더의 안테나만 켜요. 한 바퀴에 둘 다 읽히면 나가기를 먼저 출력해요.
- 같은 카드는 한 번 세면 2초 동안 두 리더 모두에서 다시 세지 않아요. 한 리더에 계속 대고 있으면 한 번으로 세고, 1초 넘게 안 보이면 뗀 것으로 봐요. 시간은 [`config.default.json`](../common/config.default.json)의 `access.debounce_s`예요.
- 카드 번호는 뒤 4자리만 화면에 보이고 파일에는 남기지 않아요. 코드, 기록, 커밋에도 실제 번호를 적지 않아요.
