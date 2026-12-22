# 📚 설계 문서

클린룸 모형이 어떻게 움직이도록 정했는지 적은 문서예요. 상자를 만들고 배선하는 문서는 [`hardware/`](../hardware)에 있어요.

처음이면 1~3번만 읽어도 전체가 잡혀요. 나머지는 필요할 때 열어요.

| 순서 | 문서 | 답하는 질문 |
|---|---|---|
| 1 | [process-basis.md](process-basis.md) | 왜 온도 21°C, 습도 45%, 차압 +10~15Pa인가 |
| 2 | [control-system.md](control-system.md) | 누가 무엇을 움직이고, 고장 나면 어떻게 멈추나 |
| 3 | [3D 모형](https://newvvi.github.io/2026_27_CLEANROOM-ENV-CONTROL/3d/cleanroom_3d_editor.html) ([보는 법](3d/README.md)) | 부품이 어디에 어떤 크기로 들어가나 |
| | [air-shower.md](air-shower.md) | 에어샤워실의 바람 길과 문 순서는 어떻게 되나 |
| | [return-flap.md](return-flap.md) | 차압을 맞추는 바닥 문은 어떻게 움직이나 |
| | [sensors.md](sensors.md) | 센서 15개를 왜 거기에 두고 어떻게 보정하나 |
| | [interface.md](interface.md) | 메가와 라즈베리파이는 어떤 메시지를 주고받나 |
| | [vision.md](vision.md) | 바깥 카메라로 사람 위치를 어떻게 찾나 |
| | [verify.md](verify.md) | 하드웨어 없이 어떻게 시험하고, 부품이 오면 무엇을 재나 |
| | [decisions/](decisions/README.md) | 언제 무엇을 왜 정했나 |

그림은 [`images/`](images)에 있고 [`hardware/design/`](../hardware/design)의 스크립트가 만들어요. 관제 화면 캡처(`images/dashboard-s1/`)만 직접 찍은 것이에요.
