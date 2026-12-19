# 🎛 firmware/main

> 🎯 메가 한 대에 올라가는 통합 본 코드 · 👤 박지원 (모듈은 각 파트) · 🌿 각 파트 브랜치 → main

## 📂 내용

| 위치 | 내용 | 담당 |
|---|---|---|
| `main.ino` | 통합 본 코드 💡 초안 — 모듈 표 · 0.1초 박자 ([`mega-framework.md`](../../parts/integration/mega-framework.md)) | 🧩 박지원 |
| [`src/air-clean/`](src/air-clean) | 공기·청정 모듈 (`.h` · `.cpp`) | 🌬 임건우 |
| [`src/temp-humid/`](src/temp-humid) | 온습도 모듈 | 🌡 허남현 |
| [`src/integration/`](src/integration) | 출입 · 상태 표시 · 시리얼 통신 모듈 | 🧩 박지원 |

## 🧭 왜 이렇게 나눴나

- Arduino IDE는 스케치 폴더 안(`src/` 포함)의 파일만 함께 컴파일해요. 그래서 파트 모듈을 이 폴더 안 `src/<파트>/`에 둬요.
- 각 파트는 시험 스케치(`firmware/<파트>/`)에서 확인한 코드를 모듈로 옮겨요.
- 모듈 모양(함수 이름 · 주고받는 값)은 1차 측정 뒤 팀이 정해요.

## 📦 준비

| 항목 | 값 |
|---|---|
| 보드 | Arduino Mega 2560 (FQBN `arduino:avr:mega`) |
| 라이브러리 | ArduinoJson **6.21.x** (7은 힙을 써서 안 받음 · `framework.h`가 확인) · Servo 1.3.0 |
| 설정 | [`src/integration/config.h`](src/integration/config.h) 한 곳 (기능 스위치 · 핀 · 시간) |
| 메가 없이 시험 | [`../integration/host-sim/`](../integration/host-sim) 빌드 → `pi/tools/proto_check.py --port socket://127.0.0.1:7001` |

## 🐕 워치독 시험

`config.h`의 `USE_WATCHDOG`은 기본 0(끔)이에요. 일부 메가(옛 stk500v2 부트로더 · 호환 보드)는 워치독 리셋 뒤 부트로더 안에서 다시 리셋돼 스케치까지 오지 못하고 계속 재시작해요 (확인 필요). 그래서 켜기 전에 그 메가에서 한 번 시험해요.

| 순서 | 할 일 | 확인 |
|---|---|---|
| 1 | `config.h`에서 `USE_WATCHDOG 1` · `WDT_SELFTEST 1`로 바꿔 업로드 | 컴파일 · 업로드 성공 |
| 2 | 시리얼 모니터 115200 · 줄 끝 "Newline" (모니터를 열면 메가가 리셋돼요) | `{"t":"hello",...}` |
| 3 | 켜진 뒤 약 10초 → `{"t":"evt",...,"src":"wdt","name":"selftest_hang"}` 뒤 일부러 멈춤 | 2초 동안 아무것도 안 옴 |
| 4 | 워치독 리셋 → 다시 `hello` → `{"t":"evt",...,"src":"wdt","name":"selftest_ok"}` | ✅ 통과 · 그 뒤로 멈추지 않음 |
| 5 | 통과하면 `WDT_SELFTEST 0` · `USE_WATCHDOG 1`로 다시 업로드 · 결과는 `parts/integration/LOG.md` | |

- ❌ 실패: 3 뒤로 `hello`가 다시 오지 않음 · 계속 재시작 (보드 LED가 빠르게 깜빡일 수 있음) → USB를 뽑았다 꽂아 끄고 `USE_WATCHDOG 0`으로 다시 업로드 · 부트로더 교체는 박지원과 정해요.
- 리셋 뒤 "시험 멈춤 뒤"인지는 MCUSR의 WDRF가 아니라 `.noinit` 표시(`fw_wdt_test_arm` · `fw_wdt_test_returned`)로 판단해요. 메가 기본 부트로더가 MCUSR을 지울 수 있어서예요. 4에서 `selftest_ok` 없이 `hello`만 계속 오고 10초마다 다시 멈추면 부트로더가 그 SRAM 자리를 덮어쓴 것 (확인 필요) → 결과를 LOG에 적고 박지원에게 알려 주세요.
- 시리얼 모니터를 다시 열 때마다(= 리셋) 시험이 한 번 더 돌아요 (정상).

## 🔗 관련

- 핀 → [`hardware/pinmap.md`](../../hardware/pinmap.md) · 시스템 구성 → [README](../../README.md#-시스템-구성)
