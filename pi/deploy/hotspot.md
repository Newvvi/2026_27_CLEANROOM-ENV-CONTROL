# 📶 핫스팟 — 전시장 · 실험실에서 인터넷 없이

> 🎯 제어부 파이가 와이파이를 직접 만들어 운영 노트북 · 휴대폰 · 비전 파이가 붙게 · 👤 박지원 · 🌿 `part/integration` · (파이에서 확인 필요)

## 만들기 (Raspberry Pi OS Bookworm · NetworkManager)

```bash
# <SSID> · <비밀번호>는 pi/.env의 CR_HOTSPOT_SSID · CR_HOTSPOT_PASSWORD와 같게 (저장소에 적지 않아요)
sudo nmcli con add type wifi ifname wlan0 con-name cleanroom-hotspot autoconnect yes ssid "<SSID>" \
  802-11-wireless.mode ap 802-11-wireless.band bg ipv4.method shared \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "<비밀번호>"
sudo nmcli con modify cleanroom-hotspot connection.autoconnect-priority 100
sudo nmcli con up cleanroom-hotspot
nmcli -g IP4.ADDRESS dev show wlan0      # 보통 10.42.0.1/24
```

- 관제 화면: `http://10.42.0.1:8080` (운영 노트북 브라우저 → 이때 파이 시각도 맞춰요)
- 비전 파이: `vision/config.json`의 `mqtt.host`를 `10.42.0.1`로
- 집 · 학교 와이파이로 돌아가기: `sudo nmcli con down cleanroom-hotspot` (자동 연결 우선순위 때문에 켜질 때는 핫스팟이 먼저)
- `ipv4.method shared`가 DHCP를 줘요 → 따로 dnsmasq를 설치하지 않아요

## 확인

| 할 일 | 기대 |
|---|---|
| 휴대폰에서 SSID가 보임 · 접속 | IP 10.42.0.x |
| 휴대폰 브라우저 `http://10.42.0.1:8080` | 관제 화면 L1 |
| `python3 deploy/preflight.py` | MQTT · 관제 화면 PASS |

## 🔗 관련

- 설치 순서 → [`README.md`](README.md) · 비밀 견본 → [`env.example`](env.example) · MQTT 비밀번호 → [`mosquitto-cleanroom.conf`](mosquitto-cleanroom.conf)
