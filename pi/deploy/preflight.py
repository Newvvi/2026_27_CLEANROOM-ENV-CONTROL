#!/usr/bin/env python3
"""사전 점검 — 전시 · 시험 전에 파이에서 한 번 (표준 라이브러리만 · 바꾸는 것 없음).

🎯 목적: 메가 포트 · 디스크 · 시각 · 서비스 · 설정 · 비밀(.env)을 확인해 PASS / WARN / FAIL로 보여 줘요
👤 integration · 박지원 · 📅 2026-12-19 · (파이에서 확인 필요 — 이 PC에서는 리눅스가 아닌 항목이 WARN으로 나와요)

    cd pi && .venv/bin/python deploy/preflight.py   # 끝 코드 0 = FAIL 없음
    python3 deploy/preflight.py --no-services       # 서비스 없이 (노트북 · 개발)
"""

from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path

PI_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PI_DIR))

from common import timeutil  # noqa: E402
from common.config import ConfigError, load_config  # noqa: E402

SERVICES = ("mosquitto", "cleanroom-collector", "cleanroom-dashboard")
PACKAGES = ("fastapi", "uvicorn", "serial", "paho.mqtt", "itsdangerous")
OPTIONAL_PACKAGES = ("websockets",)  # 없으면 관제 화면이 2초마다 다시 읽기 (requirements.txt 주석)
MIN_FREE_GB = 1.0

results: list[tuple[str, str, str]] = []


def report(level: str, name: str, detail: str) -> None:
    results.append((level, name, detail))
    mark = {"PASS": "✅", "WARN": "⚠️ ", "FAIL": "❌"}[level]
    print(f"{mark} {level:<4} {name:<14} {detail}")


def check_config():
    try:
        cfg = load_config()
    except (ConfigError, OSError, ValueError) as exc:
        report("FAIL", "설정", f"읽기 실패: {exc}")
        return None
    report("PASS", "설정", "common/config.default.json" + (" + local/config.json" if (PI_DIR / "local/config.json").exists() else ""))
    return cfg


def check_env(cfg) -> None:
    env_file = PI_DIR / ".env"
    if not env_file.exists():
        report("WARN", ".env", "없음 → 로그인 꺼짐(보기만) · deploy/env.example을 복사해요")
    if cfg is None:
        return
    if cfg.secret("CR_OPERATOR_PINS") or cfg.secret("CR_OPERATOR_PIN"):
        report("PASS", "운영 PIN", "있음 (값은 보여 주지 않아요)")
    else:
        report("WARN", "운영 PIN", "없음 → 화면은 보기만 · CR_OPERATOR_PINS 또는 CR_OPERATOR_PIN")
    if not cfg.secret("CR_SESSION_SECRET"):
        report("WARN", "세션 키", "CR_SESSION_SECRET 없음 → 서버를 다시 켜면 다시 로그인")


def check_port(cfg) -> None:
    port = str(cfg.get("collector.port", "/dev/mega")) if cfg else "/dev/mega"
    if port.startswith("socket://"):
        report("WARN", "메가 포트", f"{port} (가짜 메가 · 시험용 설정)")
        return
    if os.path.exists(port):
        real = os.path.realpath(port)
        ok_rw = os.access(real, os.R_OK | os.W_OK)
        report("PASS" if ok_rw else "FAIL", "메가 포트",
               f"{port} → {real}" + ("" if ok_rw else " · 읽기/쓰기 권한 없음 (dialout 그룹?)"))
        return
    others = glob.glob(str(cfg.get("collector.port_fallback_glob", "/dev/serial/by-id/*"))) if cfg else []
    if others:
        report("WARN", "메가 포트", f"{port} 없음 · 다른 장치 {len(others)}개 → udev 규칙(99-cleanroom-mega.rules) 확인")
    else:
        report("FAIL", "메가 포트", f"{port} 없음 · USB 장치 없음 → 메가 USB · 전원 확인")


def check_env_sensor(cfg) -> None:
    """메인 센서 S1 (AHT20+BMP280) — 한 번 읽어 봐요 (collector가 도는 중이면 읽지 않고 장치 파일만)."""
    path = str(cfg.get("collector.env_dev", "") or "") if cfg else "/dev/i2c-1"
    if not path:
        report("WARN", "온습도 S1", "설정에서 꺼짐 (collector.env_dev) → 메가는 예비 S2로 제어")
        return
    if not os.path.exists(path):
        report("WARN", "온습도 S1", f"{path} 없음 → sudo raspi-config nonint do_i2c 0 · 그동안 메가는 예비 S2로 제어")
        return
    if not os.access(path, os.R_OK | os.W_OK):
        report("FAIL", "온습도 S1", f"{path} 읽기/쓰기 권한 없음 (i2c 그룹?)")
        return
    if shutil.which("systemctl") and subprocess.run(["systemctl", "is-active", "--quiet", "cleanroom-collector"],
                                                    check=False).returncode == 0:
        report("PASS", "온습도 S1", f"{path} 있음 (값은 관제 화면에서 — collector가 읽는 중)")
        return
    from collector.env_sensor import AHT20_ADDR, EnvError, I2CDevice, open_bmp280, read_aht20, read_bmp280

    try:
        dev = I2CDevice(path, AHT20_ADDR)
        try:
            t, h = read_aht20(dev)
        finally:
            dev.close()
        report("PASS", "온습도 S1", f"AHT20 {t:.1f}C · {h:.0f}%")
    except (OSError, EnvError, IndexError) as exc:
        report("FAIL", "온습도 S1", f"AHT20 답 없음 ({exc}) → SDA GPIO2 · SCL GPIO3 · 3.3V · GND 선 확인")
    try:
        dev, calib = open_bmp280(path)
        try:
            p = read_bmp280(dev, calib)
        finally:
            dev.close()
        report("PASS", "절대기압 S1", f"BMP280 {p:.1f}hPa")
    except (OSError, EnvError) as exc:
        report("WARN", "절대기압 S1", f"BMP280 답 없음 ({exc}) → 화면의 절대기압만 비어요 · 온습도와 차압은 그대로")


def check_disk(cfg) -> None:
    target = cfg.path("paths.data_dir") if cfg else PI_DIR / "local"
    probe = target if target.exists() else PI_DIR
    free_gb = shutil.disk_usage(probe).free / 1e9
    report("PASS" if free_gb >= MIN_FREE_GB else "FAIL", "디스크", f"{probe} 남은 {free_gb:.1f} GB (기준 {MIN_FREE_GB} GB)")


def check_clock() -> None:
    st = timeutil.clock_status(assume_ok_non_linux=False)
    if st.ok:
        report("PASS", "시각", f"맞음 ({st.source})")
    elif not timeutil.IS_LINUX:
        report("WARN", "시각", "리눅스가 아님 · 파이에서 다시 확인")
    else:
        report("WARN", "시각", "미동기 → 운영 노트북으로 관제 화면에 로그인하면 맞춰요 (기록은 나중에 고쳐짐)")


def check_packages() -> None:
    missing = [p for p in PACKAGES if importlib.util.find_spec(p.split(".")[0]) is None]
    if missing:
        report("FAIL", "파이썬 패키지", "없음: " + ", ".join(missing) + " → pip install -r requirements.txt")
    else:
        report("PASS", "파이썬 패키지", f"{len(PACKAGES)}개 있음 (Python {sys.version.split()[0]})")
    opt = [p for p in OPTIONAL_PACKAGES if importlib.util.find_spec(p) is None]
    if opt:
        report("WARN", "선택 패키지", "없음: " + ", ".join(opt) + " → 실시간 대신 2초마다 다시 읽기")


def check_services() -> None:
    if shutil.which("systemctl") is None:
        report("WARN", "서비스", "systemctl 없음 (파이가 아님)")
        return
    for name in SERVICES:
        r = subprocess.run(["systemctl", "is-active", name], capture_output=True, text=True, check=False)
        state = r.stdout.strip() or r.stderr.strip()
        report("PASS" if state == "active" else "FAIL", "서비스", f"{name}: {state}")


def check_tcp(name: str, host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=2):
            report("PASS", name, f"{host}:{port} 열림")
            return True
    except OSError as exc:
        report("FAIL", name, f"{host}:{port} 안 열림 ({exc.__class__.__name__})")
        return False


def check_dashboard(cfg) -> None:
    port = int(cfg.get("dashboard.port", 8080)) if cfg else 8080
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=3) as r:
            body = json.loads(r.read().decode())
        report("PASS" if body.get("ok") else "FAIL", "관제 화면", f"/api/health → {body}")
    except (OSError, ValueError) as exc:
        report("FAIL", "관제 화면", f"127.0.0.1:{port} 응답 없음 ({exc.__class__.__name__})")
        return
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/system", timeout=3) as r:
            sysinfo = json.loads(r.read().decode())
        link = json.dumps(sysinfo, ensure_ascii=False)
        report("PASS", "시스템", link[:160] + ("…" if len(link) > 160 else ""))
    except (OSError, ValueError):
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-services", action="store_true", help="서비스 · 포트 · 관제 화면 확인 건너뜀")
    a = ap.parse_args()
    print(f"사전 점검 · {PI_DIR}")
    cfg = check_config()
    check_env(cfg)
    check_packages()
    check_port(cfg)
    check_env_sensor(cfg)
    check_disk(cfg)
    check_clock()
    if not a.no_services:
        check_services()
        if cfg is None or cfg.get("bus.kind", "mqtt") == "mqtt":
            check_tcp("MQTT", str(cfg.get("bus.host", "127.0.0.1")) if cfg else "127.0.0.1",
                      int(cfg.get("bus.port", 1883)) if cfg else 1883)
        check_dashboard(cfg)
    fails = sum(1 for r in results if r[0] == "FAIL")
    warns = sum(1 for r in results if r[0] == "WARN")
    print(f"\nFAIL {fails} · WARN {warns} · PASS {len(results) - fails - warns}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
