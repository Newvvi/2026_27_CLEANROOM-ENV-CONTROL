# 🚀 파이 설치

[첫 화면](../../README.md) › [라즈베리파이 코드](../README.md)

제어부 라즈베리파이 4에 관제를 서비스로 설치하는 파일과 순서예요. 2026-12-25에 실제 파이에 설치해서, 다시 켜면 관제 화면이 저절로 뜨는 것까지 봤어요 ([조건과 결과](../../파트/통합관제/작업기록.md#2026-12-25)). 핫스팟에 휴대폰으로 붙는 것도 확인했어요. 메가와 센서를 꽂은 채로 하는 확인은 아직이에요 (확인 필요).

| 파일 | 하는 일 |
|---|---|
| [`env.example`](env.example) | `pi/.env`에 들어가는 값 설명. 진짜 PIN과 비밀번호는 `.env`에만 적어요 |
| [`setup.sh`](setup.sh) | 설치를 한 번에. 저장한 세팅이 있으면 그대로 되살리기 |
| [`save_settings.sh`](save_settings.sh) | 이 파이의 세팅을 폴더 하나에 모으기 |
| [`hotspot_test.sh`](hotspot_test.sh) | 와이파이를 몇 분 끊고 핫스팟 시험하기 |
| [`systemd/`](systemd) | 서비스 3개: `cleanroom-collector`, `cleanroom-dashboard`, `cleanroom-vision`(비전 파이만). 멈추면 몇 초 뒤 다시 켜져요 |
| [`99-cleanroom-mega.rules`](99-cleanroom-mega.rules) | 메가를 늘 `/dev/mega`로 부르기 |
| [`cr-settime`](cr-settime), [`sudoers.d/cr-settime`](sudoers.d/cr-settime) | 로그인한 노트북의 시각으로 파이 시각 맞추기. 이 프로그램 하나만 sudo를 써요 |
| [`mosquitto-cleanroom.conf`](mosquitto-cleanroom.conf) | 비전 파이와 주고받는 MQTT 서버 설정. 네트워크 쪽은 비밀번호가 필요해요 |
| [핫스팟 설정](핫스팟_설정.md) | 인터넷이 없는 곳에서 파이가 와이파이 만들기 |
| [`preflight.py`](preflight.py) | 켜기 전 점검: 설정, PIN, 패키지, 메가 포트, 메인 센서 S1(온습도, 절대기압), 디스크, 시각, 서비스, 화면 |

## 설치 (한 번만)

Raspberry Pi OS 64비트 (Debian 13 trixie, Python 3.13) 기준이에요. 평소에 쓰는 사용자로 로그인하고, 이름은 `pi`가 아니어도 돼요. 인터넷이 필요해요.

```bash
cd ~ && git clone https://github.com/Newvvi/2026_27_CLEANROOM-ENV-CONTROL.git
bash ~/2026_27_CLEANROOM-ENV-CONTROL/pi/deploy/setup.sh
sudo reboot
```

다시 켜지면 점검해요.

```bash
cd ~/2026_27_CLEANROOM-ENV-CONTROL/pi && .venv/bin/python deploy/preflight.py
```

메가를 꽂지 않았으면 "메가 포트"만 FAIL이고, PIN을 넣기 전이면 "운영 PIN"이 WARN이에요. 둘 다 정상이에요.

[`setup.sh`](setup.sh)는 여러 번 돌려도 돼요. 이미 있는 `.env`와 저장소는 그대로 둬요. 이미 설치한 파이 4에서 `--skip-upgrade`로 돌려 38초 만에 끝났고, 다시 켠 뒤에도 서비스 3개가 켜졌어요 (2026-12-25).

| 차례 | 하는 일 | 이렇게 하는 까닭 |
|---|---|---|
| 1 | 패키지, I2C, SPI, 와이파이 나라, 권한 | S1은 I2C, RC522는 SPI를 써요 |
| 2 | 저장소 받기 | |
| 3 | `pi/.env` 만들기 | MQTT와 핫스팟 비밀번호를 새로 만들고 PIN은 비워 둬요 |
| 4 | `.venv`와 파이썬 패키지 | `--system-site-packages`로 만들어야 apt로 깐 `spidev`, `lgpio`, `picamera2`가 보여요 |
| 5 | MQTT 서버 | 비밀번호 파일의 주인을 mosquitto로 바꿔요. 핫스팟이 꺼져 `10.42.0.1`이 없어도 시작하게 `ip_nonlocal_bind`를 켜요 |
| 6 | 메가 포트 이름, 시각 도우미, 서비스 2개 | 저장소 파일은 그대로 두고 `/etc`의 사본에서만 사용자와 폴더를 바꿔요 |
| 7 | [핫스팟](핫스팟_설정.md) | 아는 와이파이가 없을 때만 켜져요 |
| 8 | arduino-cli, 사람 감지 모델 | 파이에서 메가에 올리거나 비전을 할 때만 써요 |

비전 파이는 아직 이 스크립트로 만들지 않아요. `cleanroom-vision.service`만 넣고, `vision/config.json`의 `mqtt.username`은 `cleanroom`, `mqtt.host`는 제어부 파이 주소로 고쳐요. 비밀번호는 비전 파이의 `pi/.env`에 `VISION_MQTT_PASSWORD`로 적어요.

## 새 SD로 옮기기

전시용 SD를 새로 만들거나 SD가 망가졌을 때, 저장해 둔 세팅으로 같은 파이를 만들어요. PIN, 핫스팟 비밀번호, 파이썬 패키지 버전이 그대로 따라가요.

1. **저장:** 파이에서 `bash pi/deploy/save_settings.sh`를 돌려요. `~/cleanroom-pi-kit/` 폴더가 생겨요. PIN이나 설정을 바꾸면 다시 돌려요.
2. **보관:** 노트북에서 `scp -r <사용자>@<파이 주소>:cleanroom-pi-kit .`로 가져와요. `saved/`에 PIN과 비밀번호가 있어서 **저장소나 단체 채팅에 올리지 않아요.**
3. **새 SD:** Raspberry Pi Imager로 Raspberry Pi OS (64-bit)를 구워요. 사용자, 와이파이, SSH는 Imager에서 넣어요.
4. **되살리기:** 폴더를 새 파이에 복사하고 설치해요.

```bash
scp -r cleanroom-pi-kit <사용자>@<새 파이 주소>:
ssh -t <사용자>@<새 파이 주소> "bash ~/cleanroom-pi-kit/setup.sh && sudo reboot"
```

측정 기록(`pi/local/*.db`)과 저장소 밖의 폴더는 옮기지 않아요. 필요하면 따로 복사해요. 새 SD에서 처음부터 해 보는 것은 아직이에요 (확인 필요).

### 막혔을 때

| 보이는 것 | 까닭과 고치는 법 |
|---|---|
| mosquitto가 시작하지 않고 기록에 `Unable to open pwfile` | 비밀번호 파일을 root만 읽을 수 있어요. `setup.sh`를 다시 돌려요 |
| mosquitto 기록에 `Cannot assign requested address` | 핫스팟이 꺼져 `10.42.0.1`이 없어요. `sysctl net.ipv4.ip_nonlocal_bind`가 1인지 보고, 아니면 `setup.sh`를 다시 돌려요 |
| `cleanroom-*` 서비스 기록에 `status=217/USER`나 `status=200/CHDIR` | 서비스 파일의 사용자나 폴더가 달라요. 저장소 파일을 그대로 복사하지 말고 `setup.sh`를 다시 돌려요 |
| `No module named 'spidev'` (`lgpio`, `picamera2`도 같음) | `.venv`를 `--system-site-packages` 없이 만들었어요. `setup.sh`를 다시 돌리면 새로 만들어요 |

mosquitto 기록은 `sudo journalctl -u mosquitto -n 20`과 `/var/log/mosquitto/mosquitto.log`에 있어요.

## 운영

| 할 일 | 명령 |
|---|---|
| 로그 보기 | `journalctl -u cleanroom-collector -f` |
| 다시 시작 | `sudo systemctl restart cleanroom-dashboard` |
| 코드를 바꾼 뒤 | `git pull && sudo systemctl restart cleanroom-collector cleanroom-dashboard` |
| 점검 | `.venv/bin/python deploy/preflight.py` (서비스가 없는 노트북에서는 `--no-services`) |

microSD는 갑자기 망가질 수 있어서, 설정을 바꿀 때마다 [세팅을 저장](#새-sd로-옮기기)해 둬요. 측정 기록까지 통째로 남기려면 카드 이미지도 복사해 둬요.

## 로그인 PIN

- `.env`에 PIN이 없으면 화면은 보기만 돼요. `nano .env`로 넣고 `sudo systemctl restart cleanroom-dashboard`를 해요. 그다음 [세팅을 다시 저장](#새-sd로-옮기기)해요.
- 팀원마다 하나씩 써요: `CR_OPERATOR_PINS=op1:<PIN>:engineer,op2:<PIN>,op3:<PIN>`. 누가 눌렀는지 기록에 남아요.
- 목표값 바꾸기, 비상 정지 해제, 경보 보류는 `engineer`만 할 수 있어요. 나머지 권한은 [관제 문서](../../docs/관제와_제어_설계.md#8-권한)에 있어요.
- PIN을 5번 틀리면 60초 동안 잠겨요.
