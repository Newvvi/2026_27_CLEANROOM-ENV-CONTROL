#!/usr/bin/env bash
# 🎯 이 파이의 세팅을 폴더 하나에 모으기. 새 SD에서 그 폴더의 setup.sh를 돌리면 같은 파이가 돼요
# 👤 integration · 박지원 · 📅 2026-12-25 · 읽기만 하고 sudo를 쓰지 않아요
#
#   bash pi/deploy/save_settings.sh       → ~/cleanroom-pi-kit/
#
# ⚠️ saved/에는 PIN과 비밀번호가 들어 있어요. 저장소나 단체 채팅에 올리지 않아요
# 측정 기록(pi/local/*.db)과 이 파이에서만 쓰던 다른 폴더는 담지 않아요
set -euo pipefail
umask 077

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO="$HOME/2026_27_CLEANROOM-ENV-CONTROL"
[ ! -f "$HERE/../requirements.txt" ] || REPO=$(cd "$HERE/../.." && pwd)
KIT="$HOME/cleanroom-pi-kit"
cd "$REPO/pi"
[ -f .env ] || { echo "❌ pi/.env가 없어요. 설치를 먼저 해요" >&2; exit 1; }
mkdir -p "$KIT"

for f in setup.sh save_settings.sh hotspot_test.sh; do
  [ "$HERE" = "$KIT" ] || cp "$HERE/$f" "$KIT/$f"
done

# 저장소에 올리지 않는 파일 가운데 새 SD에도 있어야 하는 것 (pi/ 기준)
rm -rf "$KIT/saved.new"
for f in .env local/config.json local/cards.json vision/config.json \
  vision/local/intrinsics.json vision/local/floor.json vision/local/models/*.onnx; do
  [ ! -f "$f" ] || install -D -m 0600 "$f" "$KIT/saved.new/$f"
done
rm -rf "$KIT/saved"
mv "$KIT/saved.new" "$KIT/saved"

{
  python3 -c 'import sys; print("# python %d.%d" % sys.version_info[:2])'
  .venv/bin/pip freeze --local --disable-pip-version-check
} > "$KIT/constraints.txt"

dpkg-query -W -f='${Package} ${Version}\n' > "$KIT/packages.txt"
export PATH="$HOME/bin:$PATH:/usr/sbin"
show() { printf '\n## %s\n' "$1"; shift; "$@" 2>&1 || true; }
{
  echo "저장한 때: $(date '+%F %T %Z')"
  show "보드" sh -c 'tr -d "\0" < /proc/device-tree/model; echo'
  show "OS" sh -c '. /etc/os-release; echo "$PRETTY_NAME"; uname -rm; python3 --version'
  show "저장소" git log -1 --format='%H %ci'
  show "저장소에서 바뀐 파일" git status --short
  show "I2C, SPI (0이 켜짐)" sh -c 'raspi-config nonint get_i2c; raspi-config nonint get_spi'
  show "그룹" id -nG
  show "서비스" systemctl is-enabled mosquitto cleanroom-collector cleanroom-dashboard
  show "핫스팟" nmcli -f connection.autoconnect,connection.autoconnect-priority,802-11-wireless.ssid,802-11-wireless.band,802-11-wireless-security.pmf con show cleanroom-hotspot
  show "arduino-cli" sh -c 'arduino-cli version; arduino-cli core list; arduino-cli lib list'
  show "/boot/firmware/config.txt" grep -vE '^[[:space:]]*(#|$)' /boot/firmware/config.txt
} > "$KIT/record.txt"

cat > "$KIT/README.txt" <<'TXT'
새 SD를 제어부 파이로 만들기
1. Raspberry Pi Imager로 Raspberry Pi OS (64-bit)를 구워요. 사용자, 집 와이파이, SSH를 이때 넣어요.
2. 이 폴더를 새 파이로 복사해요:   scp -r cleanroom-pi-kit <사용자>@<새 파이 주소>:
3. 설치해요 (인터넷 필요):         ssh -t <사용자>@<새 파이 주소> "bash ~/cleanroom-pi-kit/setup.sh"
4. 다시 켜고, setup.sh가 끝에 알려 준 점검 명령을 돌려요.

saved/에는 PIN과 비밀번호가 있어요. 공개 저장소나 단체 채팅에 올리지 않아요.
TXT

echo "✅ $KIT ($(du -sh "$KIT" | cut -f1))"
(cd "$KIT" && find . -type f | sort)
