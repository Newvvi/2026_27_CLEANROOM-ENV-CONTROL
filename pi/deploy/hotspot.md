# 📶 핫스팟

전시장처럼 인터넷이 없는 곳에서 제어부 파이가 와이파이를 직접 만들어요. 노트북, 휴대폰, 비전 파이가 여기에 붙어요. 실제 파이에서는 아직 해 보지 않았어요 (확인 필요).

## 만들기

Raspberry Pi OS Bookworm(NetworkManager) 기준이에요. `<SSID>`와 `<비밀번호>`는 `pi/.env`의 `CR_HOTSPOT_SSID`, `CR_HOTSPOT_PASSWORD`와 같게 적어요.

```bash
sudo nmcli con add type wifi ifname wlan0 con-name cleanroom-hotspot autoconnect yes ssid "<SSID>" \
  802-11-wireless.mode ap 802-11-wireless.band bg ipv4.method shared \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "<비밀번호>"
sudo nmcli con modify cleanroom-hotspot connection.autoconnect-priority 100
sudo nmcli con up cleanroom-hotspot
nmcli -g IP4.ADDRESS dev show wlan0      # 보통 10.42.0.1/24
```

- 붙는 기기의 주소는 파이가 나눠 줘요. 따로 설치할 것은 없어요.
- 비전 파이는 `vision/config.json`의 `mqtt.host`를 `10.42.0.1`로 적어요.
- 집이나 학교 와이파이로 돌아가려면 `sudo nmcli con down cleanroom-hotspot`을 해요. 파이를 다시 켜면 핫스팟이 먼저 켜져요.

## 확인

| 할 일 | 맞으면 |
|---|---|
| 휴대폰을 핫스팟에 연결 | 주소가 `10.42.0.x` |
| 휴대폰에서 `http://10.42.0.1:8080` 열기 | 관제 화면이 보임 |
| 파이에서 `.venv/bin/python deploy/preflight.py` | MQTT와 관제 화면이 PASS |

설치 순서는 [파이 설치](README.md)에 있어요.
