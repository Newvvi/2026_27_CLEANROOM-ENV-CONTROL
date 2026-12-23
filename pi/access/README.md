# 🪪 출입 카드

RC522 #1로 카드를 읽는 코드예요. 지금은 카드 읽기 시험까지만 있어요. 카드 등록, 안/밖 기억, 문 열기는 아직 없어요.

| 파일 | 하는 일 |
|---|---|
| [`rc522.py`](rc522.py) | SPI로 RC522와 이야기하고 카드 번호를 읽음 |
| [`card_test.py`](card_test.py) | 카드를 대면 읽었다고 출력하는 시험 |

배선은 [`pinmap.md`](../../hardware/pinmap.md)의 RC522 #1이에요. 파이에서 SPI를 켜고(`/dev/spidev0.0`이 보여야 해요) `spidev`, `lgpio`가 있는 파이썬으로 돌려요.

```bash
cd pi
python3 -m access.card_test --version-only   # 연결 확인: 0x00이나 0xFF면 배선 문제
python3 -m access.card_test                  # 카드 읽기, Ctrl+C로 끝
```

- 같은 카드는 마지막으로 보인 뒤 2초가 지나야 다시 세요. 계속 대고 있으면 한 번으로 세요. 시간은 [`config.default.json`](../common/config.default.json)의 `access.debounce_s`예요.
- 카드 번호는 뒤 4자리만 화면에 보이고 파일에는 남기지 않아요. 코드, 기록, 커밋에도 실제 번호를 적지 않아요.
