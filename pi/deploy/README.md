# 🚀 파이 설치

제어부 라즈베리파이 4에 관제를 서비스로 설치하는 파일과 순서예요. 실제 파이에서는 아직 해 보지 않았어요 (확인 필요).

| 파일 | 하는 일 |
|---|---|
| [`env.example`](env.example) | `pi/.env` 견본. 진짜 PIN과 비밀번호는 `.env`에만 적어요 |
| [`systemd/`](systemd) | 서비스 3개: `cleanroom-collector`, `cleanroom-dashboard`, `cleanroom-vision`(비전 파이만). 멈추면 몇 초 뒤 다시 켜져요 |
| [`99-cleanroom-mega.rules`](99-cleanroom-mega.rules) | 메가를 늘 `/dev/mega`로 부르기 |
| [`cr-settime`](cr-settime), [`sudoers.d/cr-settime`](sudoers.d/cr-settime) | 로그인한 노트북의 시각으로 파이 시각 맞추기. 이 프로그램 하나만 sudo를 써요 |
| [`mosquitto-cleanroom.conf`](mosquitto-cleanroom.conf) | 비전 파이와 주고받는 MQTT 서버 설정. 네트워크 쪽은 비밀번호가 필요해요 |
| [`hotspot.md`](hotspot.md) | 인터넷이 없는 곳에서 파이가 와이파이 만들기 |
| [`preflight.py`](preflight.py) | 켜기 전 점검: 설정, PIN, 패키지, 메가 포트, 메인 온습도 센서 S1, 디스크, 시각, 서비스, 화면 |

## 설치 (한 번만)

사용자는 `pi`, 폴더는 `/home/pi/2026_27_CLEANROOM-ENV-CONTROL`로 적었어요. 다르면 `systemd/*.service`와 `sudoers.d/cr-settime`도 같이 고쳐요.

```bash
# 0) 저장소, 파이썬 (Raspberry Pi OS Bookworm, Python 3.11)
cd ~ && git clone https://github.com/Newvvi/2026_27_CLEANROOM-ENV-CONTROL.git
cd ~/2026_27_CLEANROOM-ENV-CONTROL/pi
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
sudo usermod -aG dialout,i2c pi      # 시리얼 · I2C 권한 (다시 로그인해야 적용)
sudo raspi-config nonint do_i2c 0    # I2C 켜기 → /dev/i2c-1 (메인 온습도 센서 S1 AHT20+BMP280 · 0이 켜기예요)

# 1) 비밀: 견본을 복사하고 <...>를 바꿔요
cp deploy/env.example .env && nano .env && chmod 600 .env

# 2) MQTT 브로커
sudo apt install -y mosquitto mosquitto-clients
sudo cp deploy/mosquitto-cleanroom.conf /etc/mosquitto/conf.d/cleanroom.conf
sudo mosquitto_passwd -c /etc/mosquitto/cleanroom.passwd cleanroom   # .env의 CR_MQTT_PASSWORD와 같게
sudo systemctl restart mosquitto

# 3) 메가 → /dev/mega
sudo cp deploy/99-cleanroom-mega.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger && ls -l /dev/mega

# 4) 시각 도우미 (파이 4는 시계 부품이 없어서, 인터넷이 없으면 브라우저 시각으로 맞춰요)
sudo install -m 0755 -o root -g root deploy/cr-settime /usr/local/sbin/cr-settime
sudo install -m 0440 -o root -g root deploy/sudoers.d/cr-settime /etc/sudoers.d/cr-settime
sudo visudo -c

# 5) 서비스
sudo cp deploy/systemd/cleanroom-collector.service deploy/systemd/cleanroom-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cleanroom-collector cleanroom-dashboard

# 6) 점검 (패키지가 .venv 안에 있어서 그 파이썬으로)
.venv/bin/python deploy/preflight.py
```

- MQTT 서버는 핫스팟 주소 `10.42.0.1`에서도 듣게 되어 있어요. 그 주소가 없으면 시작하지 못할 수 있으니 [핫스팟](hotspot.md)을 먼저 켜고 2)를 해요 (확인 필요).
- 비전 파이에는 `cleanroom-vision.service`만 설치해요. `vision/config.example.json`을 `vision/config.json`으로 복사하고, `mqtt.username`을 2)에서 만든 이름 `cleanroom`으로, `mqtt.host`를 제어부 파이 주소로 고쳐요.

## 운영

| 할 일 | 명령 |
|---|---|
| 로그 보기 | `journalctl -u cleanroom-collector -f` |
| 다시 시작 | `sudo systemctl restart cleanroom-dashboard` |
| 코드를 바꾼 뒤 | `git pull && sudo systemctl restart cleanroom-collector cleanroom-dashboard` |
| 점검 | `.venv/bin/python deploy/preflight.py` (서비스가 없는 노트북에서는 `--no-services`) |

microSD는 갑자기 망가질 수 있어서, 설치가 끝나면 카드 이미지를 한 번 복사해 두는 게 좋아요 (추천).

## 로그인 PIN

- `.env`에 PIN이 없으면 화면은 보기만 돼요.
- 팀원마다 하나씩 써요: `CR_OPERATOR_PINS=op1:<PIN>:engineer,op2:<PIN>,op3:<PIN>`. 누가 눌렀는지 기록에 남아요.
- 목표값 바꾸기, 비상 정지 해제, 경보 보류는 `engineer`만 할 수 있어요. 나머지 권한은 [관제 문서](../../docs/control-system.md#8-권한)에 있어요.
- PIN을 5번 틀리면 60초 동안 잠겨요.
