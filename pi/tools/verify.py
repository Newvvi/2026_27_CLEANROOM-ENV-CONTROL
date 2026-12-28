"""integration 한 번에 검증 — 하드웨어 없이 돌릴 수 있는 시험을 차례로 실행하고 표로 보여 줘요.

🎯 목적: 코드를 고친 뒤(사람 · AI) 같은 방법으로 다시 확인 · 👤 integration · 박지원 · 📅 2026-12-19
안내: docs/시험_방법.md (무엇을 보는지 · 기대값 · 확인 안 된 것)

    cd pi
    python -m tools.verify                    # 전부 (약 3~4분)
    python -m tools.verify --quick            # 비전 · AVR 빼고 (약 3분)
    python -m tools.verify --only vectors-sim,dashboard
    python -m tools.verify --list

단계
  clock        시각 점프 회귀 시험 (tools.clock_check)
  vectors-sim  가짜 메가(python -m sim) ↔ 시험 벡터 (tools.protocol_check)
  vectors-fw   펌웨어 호스트 빌드(firmware/integration/pc-simulator) ↔ 시험 벡터 · C++ 컴파일러 + ArduinoJson 6.21.x 필요
  collector    S1 읽기 시험(tools.env_check · 가짜 I2C) + collector ↔ 가짜 메가 (--local-bus · 임시 DB) → samples · 1분 집계 · traceback 0
  dashboard    collector + 관제 서버(dashboard.dev) ↔ 가짜 메가 → 화면 파일 · 로그인 · 역할 · 명령
  vision       비전 합성 자체 시험 (python -m vision.selftest) · opencv 필요
  avr          메가 본 코드 AVR 컴파일 (arduino-cli · arduino:avr:mega) · arduino-cli 필요

끝 코드: 0 = 실패 없음 (건너뜀은 실패 아님) · 1 = 실패 있음.
시험용 PIN · 세션 키는 실행할 때마다 무작위로 만들고 어디에도 저장하지 않아요. pi/.env는 읽지 않아요.
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

PI_DIR = Path(__file__).resolve().parent.parent
REPO = PI_DIR.parent
PY = sys.executable
STAGES = ("clock", "vectors-sim", "vectors-fw", "collector", "dashboard", "vision", "avr")
SLOW = ("vision", "avr")


class Skip(Exception):
    pass


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_port(port: int, timeout: float = 20.0, proc: subprocess.Popen | None = None) -> None:
    t_end = time.monotonic() + timeout
    while time.monotonic() < t_end:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError(f"프로세스가 먼저 끝남 (끝 코드 {proc.returncode})")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"127.0.0.1:{port}가 {timeout:.0f}초 안에 열리지 않음")


def start(args: list[str], log: Path, env: dict | None = None, cwd: Path = PI_DIR) -> subprocess.Popen:
    f = open(log, "wb")  # noqa: SIM115 — 프로세스가 끝날 때까지 열어 둠
    return subprocess.Popen(args, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, env=env)


def stop(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(5)


def run(args: list[str], timeout: float, env: dict | None = None, cwd: Path = PI_DIR) -> tuple[int, str]:
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def base_env(tmp: Path) -> dict:
    env = dict(os.environ)
    empty = tmp / "empty.env"
    empty.write_text("", encoding="utf-8")
    env["CR_ENV_FILE"] = str(empty)  # 진짜 pi/.env를 읽지 않게
    for k in list(env):
        if k.startswith("CR_") and k not in ("CR_ENV_FILE",):
            del env[k]
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def tmp_paths(tmp: Path) -> list[str]:
    d = tmp / "data"
    return ["--set", f"paths.data_dir={d}", "--set", f"paths.db={d / 'cleanroom.db'}",
            "--set", f"paths.export_dir={d / 'export'}", "--set", f"paths.reports_dir={d / 'reports'}"]


def summary_line(out: str) -> str:
    m = re.findall(r"통과 \d+ · 실패 \d+ · 건너뜀 \d+ · [\d.]+초", out)
    return m[-1] if m else ""


# ── 단계 ──
def st_clock(tmp: Path) -> str:
    rc, out = run([PY, "-m", "tools.clock_check"], 120, env=base_env(tmp))
    if rc != 0 or "통과" not in out:
        raise AssertionError(out[-800:])
    return "통과"


def vectors_against(port: int, tmp: Path) -> str:
    rc, out = run([PY, "-m", "tools.protocol_check", "--port", f"socket://127.0.0.1:{port}", "--no-csv"], 300,
                  env=base_env(tmp))
    line = summary_line(out)
    if rc != 0:
        fails = [ln for ln in out.splitlines() if "실패" in ln or "FAIL" in ln][:10]
        raise AssertionError((line or "요약 없음") + "\n" + "\n".join(fails))
    return line


def st_vectors_sim(tmp: Path) -> str:
    port = free_port()
    sim = start([PY, "-m", "sim", "--port", str(port)], tmp / "sim-vectors.log", env=base_env(tmp))
    try:
        wait_port(port, proc=sim)
        return vectors_against(port, tmp)
    finally:
        stop(sim)


def st_vectors_fw(tmp: Path) -> str:
    hs = REPO / "firmware" / "integration" / "pc-simulator"
    exe = tmp / ("pc-simulator" + (".exe" if os.name == "nt" else ""))
    rc, out = run([PY, str(hs / "build.py"), "--out", str(exe)], 600, cwd=hs)
    if rc != 0:
        if "찾지 못했어요" in out or "컴파일러가 없어요" in out:
            raise Skip(out.strip().splitlines()[-1])
        raise AssertionError("빌드 실패\n" + out[-1500:])
    port = free_port()
    fw = start([str(exe), "--port", str(port)], tmp / "pc-simulator.log")
    try:
        wait_port(port, proc=fw)
        time.sleep(0.5)  # 확인하느라 연 연결이 끊기면 pc-simulator이 포트를 잠깐(약 0.06초) 닫았다가 다시 열어요
        return "빌드 OK · " + vectors_against(port, tmp)
    finally:
        stop(fw)


def st_collector(tmp: Path, seconds: float = 40.0) -> str:
    env = base_env(tmp)
    rc, out = run([PY, "-m", "tools.env_check"], 60, env=env)
    if rc != 0 or "통과" not in out:
        raise AssertionError("S1 읽기 시험 실패\n" + out[-1500:])
    port = free_port()
    sim = start([PY, "-m", "sim", "--port", str(port)], tmp / "sim-collector.log", env=env)
    col = None
    try:
        wait_port(port, proc=sim)
        log = tmp / "collector.log"
        col = start([PY, "-m", "collector", "--local-bus", "--set", f"collector.port=socket://127.0.0.1:{port}",
                     *tmp_paths(tmp), "--log-level", "WARNING"], log, env=env)
        t_end = time.monotonic() + seconds
        while time.monotonic() < t_end:
            if col.poll() is not None:
                raise AssertionError("collector가 먼저 끝남\n" + log.read_text("utf-8", "replace")[-1500:])
            time.sleep(1)
    finally:
        stop(col)
        stop(sim)
    text = (tmp / "collector.log").read_text("utf-8", "replace")
    if "Traceback" in text:
        raise AssertionError("traceback 있음\n" + text[-2000:])
    db = tmp / "data" / "cleanroom.db"
    if not db.exists():
        raise AssertionError("DB가 만들어지지 않음")
    con = sqlite3.connect(db)
    try:
        n = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("samples", "agg_1m", "events")}
    finally:
        con.close()
    if n["samples"] < 100:
        raise AssertionError(f"samples가 너무 적음: {n}")
    return f"S1 읽기 통과 · {seconds:.0f}초 · samples {n['samples']} · agg_1m {n['agg_1m']} · events {n['events']} · traceback 0"


class Client:
    def __init__(self, base: str):
        self.base = base
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def req(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict | str]:
        data = None if body is None else json.dumps(body).encode()
        r = urllib.request.Request(self.base + path, data=data, method=method,
                                   headers={"Content-Type": "application/json"} if data else {})
        try:
            with self.op.open(r, timeout=15) as resp:
                status, raw = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read()
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, raw.decode("utf-8", "replace")


def check_video(anon: Client, op: Client) -> None:
    """가짜 비전으로: 영상은 로그인한 사람만 · 사람 위치는 누구나 · 그림은 /api/state에 안 실림."""
    st, _ = anon.req("GET", "/api/vision/frame")
    assert st == 401, f"로그인 없이 영상 → {st}"
    for _ in range(5):
        with op.op.open(op.base + "/api/vision/frame", timeout=15) as r:
            status, jpg, head = r.status, r.read(), r.headers
        if status == 200:
            break
    assert status == 200 and jpg[:2] == b"\xff\xd8", f"operator 영상 → {status}"
    boxes = json.loads(head["X-Boxes"])
    assert isinstance(boxes, list) and all(len(b) == 6 for b in boxes), f"사람 상자 {boxes}"
    st, state = anon.req("GET", "/api/state")
    vis = state["vision"]
    assert st == 200 and vis["status"]["k"] > 0 and "persons" in vis["persons"] and vis["age"]["persons"] < 3, vis
    assert "jpg" not in json.dumps(state) and "vision/frame" not in json.dumps(state), "/api/state에 영상이 실림"


def st_dashboard(tmp: Path) -> str:
    env = base_env(tmp)
    pin_eng, pin_op = f"{secrets.randbelow(9000) + 1000}", f"{secrets.randbelow(9000) + 1000}"
    while pin_op == pin_eng:
        pin_op = f"{secrets.randbelow(9000) + 1000}"
    env["CR_OPERATOR_PINS"] = f"verify-eng:{pin_eng}:engineer,verify-op:{pin_op}"
    env["CR_SESSION_SECRET"] = secrets.token_hex(32)
    port, web = free_port(), free_port()
    sim = start([PY, "-m", "sim", "--port", str(port)], tmp / "sim-dashboard.log", env=env)
    srv = None
    checks: list[str] = []
    try:
        wait_port(port, proc=sim)
        srv = start([PY, "-m", "dashboard.dev", "--set", f"collector.port=socket://127.0.0.1:{port}",
                     "--set", "dashboard.host=127.0.0.1", "--set", f"dashboard.port={web}", *tmp_paths(tmp), "--demo-vision"],
                    tmp / "dashboard.log", env=env)
        wait_port(web, timeout=30, proc=srv)
        base = f"http://127.0.0.1:{web}"
        anon = Client(base)
        for path in ("/", "/test", "/static/app.js", "/static/app.css", "/static/zones.json", "/api/health"):
            st, _ = anon.req("GET", path)
            assert st == 200, f"GET {path} → {st}"
        checks.append("화면 파일 · /api/health 200")
        time.sleep(3)  # 메가 hello · 첫 상태
        st, _ = anon.req("POST", "/api/commands", {"op": "mode", "v": "manual"})
        assert st in (401, 403), f"로그인 없이 명령 → {st}"
        bad = "0000" if "0000" not in (pin_eng, pin_op) else "9999"
        st, _ = anon.req("POST", "/api/login", {"pin": bad})
        assert st == 401, f"틀린 PIN → {st}"
        checks.append("로그인 없이 · 틀린 PIN 거절")
        op = Client(base)
        st, me = op.req("POST", "/api/login", {"pin": pin_op})
        assert st == 200, f"operator 로그인 → {st} {me}"
        st, body = op.req("POST", "/api/commands", {"op": "sp", "k": "sh.blow_s", "v": 12, "reason": "verify"})
        assert st == 403, f"operator 목표값 → {st} {body}"
        checks.append("operator 목표값 403")
        check_video(anon, op)
        checks.append("영상 로그인 없이 401 · operator JPEG · 상태에는 영상 없음")
        eng = Client(base)
        st, me = eng.req("POST", "/api/login", {"pin": pin_eng})
        assert st == 200, f"engineer 로그인 → {st} {me}"
        done = []
        for cmd in ({"op": "mode", "v": "manual"}, {"op": "mode", "v": "auto"}, {"op": "estop"}, {"op": "reset"}):
            st, body = eng.req("POST", "/api/commands", cmd)
            state = body.get("state") if isinstance(body, dict) else body
            assert st == 200 and state == "done", f"{cmd} → {st} {body}"
            done.append(cmd["op"] + ("" if "v" not in cmd else " " + cmd["v"]))
        checks.append("engineer " + " · ".join(done) + " → done")
        st, audit = eng.req("GET", "/api/audit")
        assert st == 200, f"/api/audit → {st}"
        checks.append("감사 기록 200")
    finally:
        stop(srv)
        stop(sim)
    text = (tmp / "dashboard.log").read_text("utf-8", "replace")
    if "Traceback" in text:
        raise AssertionError("서버 로그에 traceback\n" + text[-2000:])
    return " · ".join(checks)


def st_vision(tmp: Path) -> str:
    import importlib.util
    missing = [m for m in ("cv2", "numpy", "PIL") if importlib.util.find_spec(m) is None]
    if missing:
        raise Skip(f"비전 패키지 없음 ({', '.join(missing)}) → pip install -r requirements-vision.txt")
    rc, out = run([PY, "-m", "vision.selftest", "--out", str(tmp / "vision"), "--fixed"], 900, env=base_env(tmp))
    (tmp / "vision.log").write_text(out, encoding="utf-8")
    res = []
    for name in ("markers", "fixed"):
        f = tmp / "vision" / name / "eval.json"
        if f.exists():
            res.append(f"{name} {summarize_eval(json.loads(f.read_text(encoding='utf-8')))}")
    if rc != 0:
        raise AssertionError(" / ".join(res) + "\n" + out[-2000:])
    return " / ".join(res)


def summarize_eval(e: dict) -> str:
    def find(*keys):
        for k in keys:
            cur = e
            for part in k.split("."):
                cur = cur.get(part) if isinstance(cur, dict) else None
            if isinstance(cur, (int, float)):
                return cur
        return None

    rec = find("result.recall", "recall")
    prec = find("result.precision", "precision")
    med = find("result.err_median_m", "err_median_m")
    p90 = find("result.err_p90_m", "err_p90_m")
    parts = []
    for label, v, fmt in (("재현율", rec, "{:.3f}"), ("정밀도", prec, "{:.3f}"), ("오차 중앙값", med, "{:.3f}m"),
                          ("p90", p90, "{:.3f}m")):
        if v is not None:
            parts.append(f"{label} {fmt.format(v)}")
    return " · ".join(parts) or "결과 파일 있음"


def st_avr(tmp: Path) -> str:
    cli = shutil.which("arduino-cli")
    if not cli:
        raise Skip("arduino-cli 없음 (12/18 노트북에서는 arduino-cli 1.6.0 · avr 1.8.8로 확인)")
    rc, out = run([cli, "compile", "--fqbn", "arduino:avr:mega", "--build-path", str(tmp / "avr"),
                   str(REPO / "firmware" / "main")], 900)
    if rc != 0:
        raise AssertionError(out[-2000:])
    found = re.findall(r"(?:Sketch uses|스케치는)[^\n]*\n[^\n]*", out)
    return " ".join(found[0].split()) if found else "컴파일 OK"


FUNCS = {"clock": st_clock, "vectors-sim": st_vectors_sim, "vectors-fw": st_vectors_fw, "collector": st_collector,
         "dashboard": st_dashboard, "vision": st_vision, "avr": st_avr}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.verify", description=__doc__.split("\n")[0])
    ap.add_argument("--only", help="쉼표로 단계 고르기: " + ",".join(STAGES))
    ap.add_argument("--skip", help="쉼표로 빼기")
    ap.add_argument("--quick", action="store_true", help="vision · avr 빼기")
    ap.add_argument("--keep", action="store_true", help="임시 폴더(로그 · DB) 남기기")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    if a.list:
        print("\n".join(STAGES))
        return 0
    chosen = [s.strip() for s in a.only.split(",")] if a.only else list(STAGES)
    bad = [s for s in chosen if s not in STAGES]
    if bad:
        ap.error(f"모르는 단계: {bad}")
    skip = set(s.strip() for s in a.skip.split(",")) if a.skip else set()
    if a.quick:
        skip |= set(SLOW)
    chosen = [s for s in chosen if s not in skip]

    tmp = Path(tempfile.mkdtemp(prefix="cr-verify-"))
    rows = []
    print(f"검증 시작 · Python {sys.version.split()[0]} · {sys.platform} · 임시 폴더 {tmp}")
    for name in chosen:
        print(f"\n▶ {name} …", flush=True)
        t0 = time.monotonic()
        try:
            detail, mark = FUNCS[name](tmp), "✅ 통과"
        except Skip as exc:
            detail, mark = str(exc), "⏭ 건너뜀"
        except Exception as exc:  # noqa: BLE001
            detail, mark = f"{type(exc).__name__}: {exc}", "❌ 실패"
        dt = time.monotonic() - t0
        first = detail.splitlines()[0] if detail else ""
        print(f"  {mark} ({dt:.0f}초) {first}")
        if mark.startswith("❌") and "\n" in detail:
            print("    " + detail.replace("\n", "\n    ")[:3000])
        rows.append((name, mark, dt, first))

    print("\n| 단계 | 결과 | 시간 | 내용 |\n|---|---|---|---|")
    for name, mark, dt, first in rows:
        print(f"| {name} | {mark} | {dt:.0f}초 | {first} |")
    if a.keep:
        print(f"\n로그 · DB: {tmp}")
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    fails = sum(1 for r in rows if r[1].startswith("❌"))
    print(f"\n실패 {fails} · 건너뜀 {sum(1 for r in rows if r[1].startswith('⏭'))} · 통과 {sum(1 for r in rows if r[1].startswith('✅'))}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
