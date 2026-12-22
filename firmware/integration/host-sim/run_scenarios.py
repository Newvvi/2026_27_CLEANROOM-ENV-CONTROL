# 🎯 목적: 상황 시험을 만들고 하나씩 실행 (scenario_test.cpp · 가상 시간이라 전부 1분 안팎)
# 📍 핀: 없음
# 👤 담당: integration · 박지원
# 📅 2026-12-23
"""메가 없이 firmware/main의 출입 · 정지 · 준비됨 · 온습도 값 · TEC1-12706 보호 · 누수를 확인해요.

    python run_scenarios.py                     # 전부
    python run_scenarios.py enter jam_out       # 고른 것만
    python run_scenarios.py enter -v            # 오간 줄까지
    python run_scenarios.py -- --arduinojson <.../ArduinoJson/src>   # -- 뒤는 build.py로
"""
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def main():
    argv = sys.argv[1:]
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    mine = argv[:argv.index("--")] if "--" in argv else argv
    names = [a for a in mine if not a.startswith("-")]
    opts = [a for a in mine if a.startswith("-")]
    build = subprocess.run([sys.executable, str(HERE / "build.py"), "--test", *extra], capture_output=True, text=True)
    if build.returncode:
        print(build.stdout[-4000:], build.stderr[-8000:], sep="\n")
        return build.returncode
    exe = str(HERE / "build" / ("scenario-test" + (".exe" if os.name == "nt" else "")))
    names = names or subprocess.run([exe, "--list"], capture_output=True, text=True).stdout.split()
    bad = [n for n in names if subprocess.run([exe, n, *opts]).returncode]
    print(f"\n{len(names) - len(bad)}개 통과 · {len(bad)}개 실패" + (": " + " ".join(bad) if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
