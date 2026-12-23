# 👥 파트

세 명이 한 파트씩 맡아요. 궁금한 파트를 누르면 쉬운 설명이 먼저 나오고, 아래에 자세한 내용이 있어요.

| 파트 | 무엇을 하나 | 누가 | 브랜치 | 자세한 문서 |
|---|---|---|---|---|
| [**공기·청정**](air-clean/README.md) | 공기를 거르고 기압을 바깥보다 높게 지켜요 | 임건우 | `part/air-clean` | [리턴 플랩](air-clean/return-flap.md) |
| [**온습도**](temp-humid/README.md) | 습기를 빼고 더하고, 온도를 맞춰요 | 허남현 | `part/temp-humid` | [온습도 맞추기](temp-humid/temp-humid-control.md) |
| [**통합·관제**](integration/README.md) | 하나로 묶고, 에어샤워실과 지켜보는 화면을 만들어요 | 박지원 | `part/integration` | [에어샤워실](integration/air-shower.md), [카메라로 사람 보기](integration/vision.md) |

파트마다의 로직과 그림은 그 파트 폴더에 둬요. 세 파트가 함께 쓰는 문서는 [`docs/`](../docs)와 [`hardware/`](../hardware)에 있어요. 일을 시작할 때는 내 파트의 `README.md`와 `LOG.md`를 먼저 읽어요.
