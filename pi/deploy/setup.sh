#!/usr/bin/env bash
# 🎯 라즈베리파이 4를 제어부 파이로 만들기: 패키지, 관제 서비스, MQTT, 핫스팟, 메가 업로드 도구, 사람 감지 모델
# 👤 integration · 박지원 · 📅 2026-12-25 · 여러 번 돌려도 돼요 (있는 비밀값과 저장소는 그대로 둬요)
#
#   bash pi/deploy/setup.sh               저장소 안에서. 비밀값은 새로 만들어요
#   bash ~/cleanroom-pi-kit/setup.sh      save_settings.sh로 저장해 둔 세팅을 새 SD에 되살릴 때
#   --skip-upgrade                        시스템 업데이트를 건너뛰어요
set -euo pipefail

REPO_URL=https://github.com/Newvvi/2026_27_CLEANROOM-ENV-CONTROL.git
MODEL=vision/local/models/rc_v2_B_320x240_fp32.onnx
MODEL_URL=https://raw.githubusercontent.com/Newvvi/2026_RC-CAR-PROJECT_UPGRADE/main/rc-car-person-detection/07_post-project/2026-12-06_pi4-model-zoo/models/rc_v2_B_320x240_fp32.onnx
MODEL_SHA=035453c6e1a08c9d7972ce96935986f78929844ffbdd00868418100d0b0c290d

say() { printf '\n▶ %s\n' "$*"; }
warn() { printf '⚠️  %s\n' "$*" >&2; }
die() { printf '❌ %s\n' "$*" >&2; exit 1; }

UPGRADE=1
for arg in "$@"; do
  case "$arg" in
    --skip-upgrade) UPGRADE=0 ;;
    *) die "모르는 옵션: $arg" ;;
  esac
done

ME=$(id -un)
[ "$ME" != root ] || die "sudo 없이 평소 쓰는 사용자로 돌려요 (필요한 곳에서만 sudo를 써요)"
[ "$(uname -m)" = aarch64 ] || warn "64비트 라즈베리파이 OS가 아니에요: $(uname -m)"

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
KIT=${CR_KIT:-}                                       # saved/가 있는 세팅 폴더
[ -n "$KIT" ] || { [ ! -d "$HERE/saved" ] || KIT=$HERE; }
REPO="$HOME/2026_27_CLEANROOM-ENV-CONTROL"
[ ! -f "$HERE/../requirements.txt" ] || REPO=$(cd "$HERE/../.." && pwd)

say "1/8 패키지, I2C, SPI"
sudo true
sudo apt-get update
if [ "$UPGRADE" = 1 ]; then
  sudo DEBIAN_FRONTEND=noninteractive apt-get -y \
    -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold full-upgrade
fi
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y git curl openssl build-essential \
  python3-venv python3-pip python3-spidev python3-lgpio i2c-tools mosquitto mosquitto-clients
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-picamera2 rpicam-apps
sudo raspi-config nonint do_i2c 0                     # 0이 켜기 · S1 온습도 센서
sudo raspi-config nonint do_spi 0                     # 0이 켜기 · RC522 #1, #2
sudo raspi-config nonint do_wifi_country KR
sudo timedatectl set-timezone Asia/Seoul
sudo usermod -aG dialout,i2c,spi,gpio,video "$ME"

say "2/8 저장소"
[ -d "$REPO/.git" ] || git clone "$REPO_URL" "$REPO"
NEWER="$REPO/pi/deploy/setup.sh"
if [ -f "$NEWER" ] && [ "$(realpath "$NEWER")" != "$(realpath "$HERE/setup.sh")" ]; then
  echo "저장소의 setup.sh로 이어서 해요"
  CR_KIT=$KIT exec bash "$NEWER" --skip-upgrade
fi
cd "$REPO/pi"
git log -1 --format='%h %s'

say "3/8 저장한 세팅과 비밀값"
if [ -n "$KIT" ]; then
  # 이미 있는 파일은 덮어쓰지 않아요
  (cd "$KIT/saved" && find . -type f -print) | while IFS= read -r f; do
    if [ -e "$f" ]; then
      echo "그대로 둠: $f"
    else
      install -D -m 0600 "$KIT/saved/$f" "$f"
      echo "되살림: $f"
    fi
  done
  [ ! -f .env ] || sed -i 's/\r$//' .env              # 윈도우에서 고쳤을 때
fi
if [ ! -f .env ]; then
  (umask 077; cat > .env <<ENV
CR_OPERATOR_PINS=
CR_SESSION_SECRET=$(openssl rand -hex 32)
CR_MQTT_USER=cleanroom
CR_MQTT_PASSWORD=$(openssl rand -hex 16)
CR_HOTSPOT_SSID=CLEANROOM
CR_HOTSPOT_PASSWORD=$(openssl rand -hex 6)
ENV
  )
  echo "새로 만듦: .env (PIN은 비어 있어요)"
fi
chmod 600 .env
value() { sed -n "s/^$1=//p" .env | tail -n 1; }
[ -n "$(value CR_MQTT_PASSWORD)" ] || die "pi/.env에 CR_MQTT_PASSWORD가 없어요"

say "4/8 파이썬"
# apt로 깐 spidev, lgpio, picamera2가 보여야 해요
if [ -d .venv ] && ! grep -qi '^include-system-site-packages = true' .venv/pyvenv.cfg; then
  mv .venv ".venv.old.$(date +%s)"
fi
[ -d .venv ] || python3 -m venv --system-site-packages .venv
pip_install() { .venv/bin/pip install --disable-pip-version-check -r requirements.txt -r requirements-vision.txt "$@"; }
PY=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')
SAVED_PY=""
[ -z "$KIT" ] || [ ! -f "$KIT/constraints.txt" ] || read -r SAVED_PY < "$KIT/constraints.txt"
if [ "$SAVED_PY" = "# python $PY" ]; then                               # 저장한 때와 같은 버전으로
  pip_install -c "$KIT/constraints.txt" || { warn "저장한 버전으로는 안 돼서 최신으로 깔아요"; pip_install; }
else
  pip_install
fi
.venv/bin/python -c "import fastapi, serial, paho.mqtt, cv2, onnxruntime, spidev, lgpio" ||
  warn "불러오지 못한 패키지가 있어요 (바로 위 줄)"
.venv/bin/python -c "import picamera2" 2>/dev/null || warn "picamera2를 못 불러와요. 카메라에만 필요해요"

say "5/8 MQTT 서버"
# 핫스팟이 꺼져 10.42.0.1이 없어도 mosquitto가 시작하게
echo 'net.ipv4.ip_nonlocal_bind=1' | sudo tee /etc/sysctl.d/90-cleanroom-mqtt.conf >/dev/null
sudo sysctl -q -p /etc/sysctl.d/90-cleanroom-mqtt.conf
sudo install -m 0644 deploy/mosquitto-cleanroom.conf /etc/mosquitto/conf.d/cleanroom.conf
sudo install -m 0600 -o root -g root /dev/null /etc/mosquitto/cleanroom.passwd
printf 'cleanroom:%s\n' "$(value CR_MQTT_PASSWORD)" | sudo tee /etc/mosquitto/cleanroom.passwd >/dev/null
sudo mosquitto_passwd -U /etc/mosquitto/cleanroom.passwd                # 암호화
sudo chown mosquitto:mosquitto /etc/mosquitto/cleanroom.passwd          # root만 읽을 수 있으면 시작하지 못해요
sudo systemctl enable mosquitto
sudo systemctl restart mosquitto

say "6/8 메가 포트, 시각 도우미, 관제 서비스"
# 저장소 파일은 사용자 pi 기준이라, 설치하는 사본에서만 지금 사용자로 바꿔요
sudo install -m 0644 deploy/99-cleanroom-mega.rules /etc/udev/rules.d/
sudo udevadm control --reload
sudo udevadm trigger
sudo install -m 0755 -o root -g root deploy/cr-settime /usr/local/sbin/cr-settime
RULE=$(mktemp)
sed "s/^pi ALL=/$ME ALL=/" deploy/sudoers.d/cr-settime > "$RULE"
sudo visudo -cf "$RULE" >/dev/null
sudo install -m 0440 -o root -g root "$RULE" /etc/sudoers.d/cr-settime
rm -f "$RULE"
for s in collector dashboard; do
  sed -e "s#/home/pi/2026_27_CLEANROOM-ENV-CONTROL#$REPO#g" -e "s#^User=pi\$#User=$ME#" \
    "deploy/systemd/cleanroom-$s.service" | sudo tee "/etc/systemd/system/cleanroom-$s.service" >/dev/null
done
sudo systemctl daemon-reload
sudo systemctl enable cleanroom-collector cleanroom-dashboard
sudo systemctl restart cleanroom-collector cleanroom-dashboard

say "7/8 핫스팟"
SSID=$(value CR_HOTSPOT_SSID)
PSK=$(value CR_HOTSPOT_PASSWORD)
if [ -n "$SSID" ] && [ "${#PSK}" -ge 8 ]; then
  nmcli -g connection.id con show cleanroom-hotspot >/dev/null 2>&1 ||
    sudo nmcli con add type wifi ifname wlan0 con-name cleanroom-hotspot autoconnect no \
      ssid "$SSID" 802-11-wireless.mode ap >/dev/null
  # 까닭은 핫스팟_설정.md: 아는 와이파이가 없을 때만 켜지게 -10, PMF는 끄기
  sudo nmcli con modify cleanroom-hotspot 802-11-wireless.ssid "$SSID" 802-11-wireless.band bg ipv4.method shared \
    wifi-sec.key-mgmt wpa-psk wifi-sec.pmf disable wifi-sec.psk "$PSK" \
    connection.autoconnect-priority -10 connection.autoconnect yes
  nmcli -f NAME,AUTOCONNECT,AUTOCONNECT-PRIORITY con show
else
  warn "pi/.env에 핫스팟 이름이나 8자 이상 비밀번호가 없어서 건너뛰었어요"
fi

say "8/8 메가 업로드 도구, 사람 감지 모델 (관제에는 없어도 돼요)"
arduino_tools() {
  # 버전은 GitHub 자동 검사와 같은 곳에서 읽어요
  local yml="$REPO/.github/workflows/code-check.yml" core cli
  core=$(sed -n 's/^ *CORE: *//p' "$yml" | head -n 1)
  cli=$(sed -n '/setup-arduino-cli/,/version:/s/^ *version: *"\(.*\)"/\1/p' "$yml" | head -n 1)
  export PATH="$HOME/bin:$PATH"
  if ! command -v arduino-cli >/dev/null; then
    mkdir -p "$HOME/bin"
    curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh |
      BINDIR="$HOME/bin" sh -s "$cli" || return 1
    # shellcheck disable=SC2016
    grep -qs 'HOME/bin' "$HOME/.bashrc" || echo 'export PATH="$HOME/bin:$PATH"' >> "$HOME/.bashrc"
  fi
  arduino-cli core update-index && arduino-cli core install "$core" || return 1
  sed -n '/^ *LIBS: |/,/^ *steps:/s/^ *\(.*@[0-9.]*\) *$/\1/p' "$yml" | while IFS= read -r lib; do
    arduino-cli lib install "$lib" </dev/null || exit 1
  done
}
person_model() {
  mkdir -p "$(dirname "$MODEL")"
  [ -f "$MODEL" ] || curl -fL -o "$MODEL" "$MODEL_URL" || return 1
  echo "$MODEL_SHA  $MODEL" | sha256sum -c || return 1
  [ -f vision/config.json ] || cp vision/config.example.json vision/config.json
}
arduino_tools || warn "arduino-cli 설치에 실패했어요. 인터넷을 보고 다시 돌려요"
person_model || warn "사람 감지 모델을 받지 못했어요. 인터넷을 보고 다시 돌려요"

say "끝"
[ -n "$(value CR_OPERATOR_PINS)" ] || echo "- PIN 넣기: nano $REPO/pi/.env → sudo systemctl restart cleanroom-dashboard"
echo "- 다시 켜기: sudo reboot"
echo "- 켜진 뒤 점검: cd $REPO/pi && .venv/bin/python deploy/preflight.py"
