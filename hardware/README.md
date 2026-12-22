# 📐 hardware

상자를 만들고 전기를 잇는 데 필요한 문서예요. 만드는 순서대로 열면 돼요. 관리는 박지원이 하고, 각 파트는 자기 파트 줄을 고쳐요.

| 순서 | 문서 | 여기서 알 수 있는 것 |
|---|---|---|
| 1 | [bom.md](bom.md) | 무엇이 필요하고, 왜 골랐고, 누가 가지고 있나 |
| 2 | [cut-sheet.md](cut-sheet.md) | 우드락을 어떤 크기로 자르고, 어떻게 조립하나 |
| 3 | [electrical-prep.md](electrical-prep.md) | 전기를 어떤 순서로 조립하고, 검사하고, 처음 켜나 |
| 4 | [power.md](power.md) | 어댑터에서 부품까지 + 쪽과 − 쪽이 어떻게 이어지나 |
| 5 | [harness.md](harness.md) | 선이 몇 cm 필요한가, 안쪽 카메라를 나중에 켜려면 어떻게 하나 |
| 6 | [pinmap.md](pinmap.md) | 메가와 파이의 몇 번 핀에 무엇을 꽂나 |

완성된 모습은 [정면도](../docs/images/overview.png)와 [3D](../docs/3d)에서 봐요.

## 설계 파일

[design/](design)에 3D 좌표(`design.json`)와 그것을 만드는 스크립트가 있어요. 도면과 선 길이, 재단표의 숫자는 모두 이 좌표에서 나와요. 자세한 것은 [design/README.md](design/README.md)에 있어요.

설계가 바뀌면 이렇게 고쳐요.

1. `design/`의 스크립트에서 좌표나 배선을 고쳐요.
2. `python3 hardware/design/make_all.py`를 돌려요. 3D, 도면 그림, harness.md와 cut-sheet.md의 자동 표가 한 번에 다시 만들어져요.
3. 핀이 바뀌면 `pinmap.md`와 펌웨어의 `config.h`를 함께 고쳐요.
4. 바꾼 까닭을 [결정 기록](../docs/decisions/README.md)에 적어요.
