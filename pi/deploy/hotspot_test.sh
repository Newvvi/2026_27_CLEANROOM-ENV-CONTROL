#!/usr/bin/env bash
# 🎯 와이파이를 몇 분 끊어서 핫스팟이 저절로 켜지는지 보고, 원래 와이파이로 되돌리기
# 👤 integration · 박지원 · 📅 2026-12-25
#
#   sudo bash pi/deploy/hotspot_test.sh        5분 (숫자를 붙이면 그만큼)
#   cat /var/log/cleanroom-hotspot-test.log    돌아온 뒤 결과 보기
#
# 끊는 동안 SSH가 멈춰요. 시험은 파이 안에서 혼자 돌고, 되돌아오지 못하면 파이를 다시 켜요
set -u
LOG=/var/log/cleanroom-hotspot-test.log
HOTSPOT=cleanroom-hotspot
PATH=$PATH:/usr/sbin:/sbin
now_on() { nmcli -g GENERAL.CONNECTION dev show wlan0 2>/dev/null | sed 's/^--$//'; }

if [ "${1:-}" != --run ]; then
  [ "$(id -u)" = 0 ] || { echo "sudo로 돌려요" >&2; exit 1; }
  MINUTES=${1:-5}
  case "$MINUTES" in *[!0-9]* | "" | 0) echo "분은 1 이상의 숫자예요" >&2; exit 1 ;; esac
  nmcli -g connection.id con show "$HOTSPOT" >/dev/null 2>&1 || { echo "$HOTSPOT이 없어요. setup.sh를 먼저 돌려요" >&2; exit 1; }
  BACK=$(nmcli -g GENERAL.CON-UUID dev show wlan0 2>/dev/null)
  [ -n "$BACK" ] && [ "$(now_on)" != "$HOTSPOT" ] || { echo "와이파이에 붙어 있을 때 돌려요" >&2; exit 1; }
  install -m 0700 "$0" /run/cleanroom-hotspot-test.sh
  systemd-run --quiet --collect --unit=cleanroom-hotspot-test \
    bash /run/cleanroom-hotspot-test.sh --run "$MINUTES" "$BACK" || exit 1
  echo "3초 뒤 와이파이를 끊고 ${MINUTES}분 뒤 되돌아와요. 그동안 휴대폰을 핫스팟에 연결하고 http://10.42.0.1:8080 을 열어요"
  exit 0
fi

MINUTES=$2
BACK=$3
exec >"$LOG" 2>&1
START=$(date +%s)

go_back() {
  trap - EXIT
  echo
  echo "== 되돌리기 $(date +%T)"
  for _ in 1 2 3 4 5 6; do
    if nmcli --wait 30 con up uuid "$BACK" >/dev/null 2>&1; then
      echo "원래 와이파이로 돌아옴: 예"
      echo
      echo "== NetworkManager 기록"
      journalctl --no-pager -o short -u NetworkManager -u wpa_supplicant --since "@$START" |
        grep -iE 'hotspot|supplicant|auto-activating|key setting|AP-' | tail -n 60
      chmod 0644 "$LOG"
      exit 0
    fi
    sleep 10
  done
  echo "원래 와이파이로 돌아옴: 아니요. 파이를 다시 켜요"
  journalctl --no-pager -u NetworkManager -u wpa_supplicant --since "@$START" | tail -n 100
  chmod 0644 "$LOG"
  sync
  systemctl reboot
}
trap go_back EXIT
trap 'exit 1' TERM INT

echo "== 핫스팟 시험 $(date '+%F %T'), ${MINUTES}분"
nmcli -f connection.autoconnect,connection.autoconnect-priority,802-11-wireless-security.pmf con show "$HOTSPOT"
sleep 3
nmcli con down uuid "$BACK" >/dev/null
DOWN=$(date +%s)
echo
echo "시각      wlan0                채널  붙은 기기  관제 화면"
UP="" MOST=0 WEB=아니요 FORCED="" OTHER=""
while [ $(($(date +%s) - DOWN)) -lt $((MINUTES * 60)) ]; do
  sleep 5
  on=$(now_on) ch=- n=0 web=-
  if [ "$on" = "$HOTSPOT" ] && nmcli -g GENERAL.STATE dev show wlan0 | grep -q '^100'; then
    [ -n "$UP" ] || UP=$(($(date +%s) - DOWN))
    ch=$(iw dev wlan0 info | sed -n 's/.*channel \([0-9]*\).*/\1/p')
    n=$(iw dev wlan0 station dump | grep -c '^Station')
    [ "$n" -le "$MOST" ] || MOST=$n
    if curl -fsS -m 3 -o /dev/null http://10.42.0.1:8080/api/health; then web=열림 WEB=예; else web=안열림; fi
  elif [ -n "$on" ] && [ "$on" != "$HOTSPOT" ]; then
    OTHER=$on
  fi
  printf '%s  %-20s %-5s %-9s %s\n' "$(date +%T)" "${on:--}" "${ch:--}" "$n" "$web"
  if [ -z "$UP$FORCED$OTHER" ] && [ $(($(date +%s) - DOWN)) -ge 90 ]; then
    FORCED=1
    echo "90초 동안 저절로 켜지지 않아서 직접 켜 봐요"
    nmcli --wait 45 con up "$HOTSPOT"
  fi
done

echo
echo "== 결과"
if [ -z "$UP" ]; then
  echo "핫스팟이 켜짐: 아니요"
elif [ -n "$FORCED" ]; then
  echo "핫스팟이 켜짐: 직접 켰을 때만"
else
  echo "핫스팟이 켜짐: 저절로, ${UP}초 뒤"
fi
[ -z "$OTHER" ] || echo "다른 와이파이에 붙음: $OTHER (그 와이파이를 끄고 다시 시험해요)"
echo "파이에서 관제 화면이 열림: $WEB"
echo "동시에 붙은 기기: 최대 ${MOST}대"
