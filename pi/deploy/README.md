# 🚀 deploy

> 🎯 제어부 파이(Raspberry Pi 4)에 관제를 서비스로 설치 · 운영하는 파일 · 👤 박지원 · 🌿 `part/integration` · 상태 💡 초안 (2026-12-19 · **실제 파이에서는 아직 안 해 봄** → 파이에서 확인 필요)

## 📂 내용

| 위치 | 내용 |
|---|---|
| [`env.example`](env.example) | `pi/.env` 견본 — 운영 PIN · 세션 키 · MQTT · 핫스팟 (진짜 값은 `.env`에만) |
| [`systemd/`](systemd) | 서비스 3개: `cleanroom-collector` · `cleanroom-dashboard` · `cleanroom-vision`(비전 파이만) · 죽으면 3~5초 뒤 다시 |
| [`99-cleanroom-mega.rules`](99-cleanroom-mega.rules) | udev — 메가를 늘 `/dev/mega`로 |
| [`cr-settime`](cr-settime) · [`sudoers.d/cr-settime`](sudoers.d/cr-settime) | 관제 화면(브라우저) 시각으로 파이 시각 맞추기 — 이 도우미 하나만 sudo |
| [`mosquitto-cleanroom.conf`](mosquitto-cleanroom.conf) | MQTT 브로커 — 파이 안은 그대로 · 핫스팟 쪽은 비밀번호 |
| [`hotspot.md`](hotspot.md) | 인터넷 없는 곳에서 파이가 와이파이를 만들기 (nmcli) |
| [`preflight.py`](preflight.py) | 사전 점검 — 설정 · PIN · 패키지 · 메가 포트 · 디스크 · 시각 · 서비스 · MQTT · 관제 화면 |

## 🛠 설치 (한 번)

> 아래 경로 `/home/pi/2026_27_CLEANROOM-ENV-CONTROL` · 사용자 `pi`는 예시예요. 다르면 `systemd/*.service`와 `sudoers.d/cr-settime`을 같이 고쳐요.

```bash
# 0) 저장소 · 파이썬 (Raspberry Pi OS Bookworm · Python 3.11)
cd ~ && git clone https://github.com/Newvvi/2026_27_CLEANROOM-ENV-CONTROL.git
cd ~/2026_27_CLEANROOM-ENV-CONTROL/pi
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
sudo usermod -aG dialout pi          # 시리얼 권한 (다시 로그인해야 적용)

# 1) 비밀 — 견본을 복사하고 <...>를 바꿔요
cp deploy/env.example .env && nano .env && chmod 600 .env

# 2) MQTT 브로커
sudo apt install -y mosquitto mosquitto-clients
sudo cp deploy/mosquitto-cleanroom.conf /etc/mosquitto/conf.d/cleanroom.conf
sudo mosquitto_passwd -c /etc/mosquitto/cleanroom.passwd cleanroom   # .env의 CR_MQTT_PASSWORD와 같게
sudo systemctl restart mosquitto

# 3) 메가 → /dev/mega
sudo cp deploy/99-cleanroom-mega.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger && ls -l /dev/mega

# 4) 시각 도우미 (파이 4는 시계 배터리가 없어요 · 인터넷이 없으면 브라우저 시각으로)
sudo install -m 0755 -o root -g root deploy/cr-settime /usr/local/sbin/cr-settime
sudo install -m 0440 -o root -g root deploy/sudoers.d/cr-settime /etc/sudoers.d/cr-settime
sudo visudo -c

# 5) 서비스
sudo cp deploy/systemd/cleanroom-collector.service deploy/systemd/cleanroom-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cleanroom-collector cleanroom-dashboard

# 6) 점검
python3 deploy/preflight.py
```

- 핫스팟 → [`hotspot.md`](hotspot.md) · 비전 파이는 `cleanroom-vision.service`만 (설정 `vision/config.json` ← `vision/config.example.json`)
- 로그 보기: `journalctl -u cleanroom-collector -f` · 다시 시작: `sudo systemctl restart cleanroom-dashboard`
- 코드를 바꾼 뒤: `git pull && sudo systemctl restart cleanroom-collector cleanroom-dashboard`

## 🔑 운영 로그인 (PIN)

- `.env`에 PIN이 없으면 화면은 **보기만** 돼요 (조작 · 경보 확인 버튼 꺼짐 · 서버 로그에 경고).
- 팀원마다: `CR_OPERATOR_PINS=jiwon:<PIN>:engineer,gunwoo:<PIN>,namhyun:<PIN>` → 기록(감사 로그)에 누가 했는지 남아요. 역할 `engineer`만 목표값(`sp`)을 바꿔요 (사유 필수).
- 공유 하나: `CR_OPERATOR_PIN=<PIN>` (역할 operator · 이름은 `operator#xxxx` · 목표값 · 리셋 · 보류는 `CR_OPERATOR_PINS`의 engineer로).
- PIN을 5번 틀리면 60초 잠김 (`dashboard.login_max_fail` · `login_window_s`).

## 🧪 파이 없이 (노트북 · 개발)

```bash
cd pi
python -m sim                                                         # 창 1 · 가짜 메가 (127.0.0.1:7000)
python -m dashboard.dev --set collector.port=socket://127.0.0.1:7000  # 창 2 · collector + 관제 화면 한 프로세스 → http://127.0.0.1:8080
python deploy/preflight.py --no-services
```

## 🔗 관련

- 관제 구조 → [`parts/integration/control-architecture.md`](../../parts/integration/control-architecture.md) (3장 운영) · 인계 → [`handoff.md`](../../parts/integration/handoff.md)
- 시각 맞춤 코드 → [`../dashboard/clock.py`](../dashboard/clock.py) · 설정 기본값 → [`../common/config.default.json`](../common/config.default.json)
