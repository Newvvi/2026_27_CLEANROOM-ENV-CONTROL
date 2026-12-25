#!/usr/bin/env python3
"""pc-simulator 빌드 — firmware/main 틀(main.ino + src/integration)을 노트북용 실행 파일로.

🎯 목적: 메가 없이 같은 펌웨어 소스를 돌려 시험 벡터를 확인 · 👤 integration · 박지원 · 📅 2026-12-17

컴파일러: --cxx로 고르거나, 환경 변수 CXX → g++ → clang++ → zig(`python -m ziglang c++`) 순서로 찾아요.
ArduinoJson 6.21.x: --arduinojson <.../ArduinoJson/src> 또는 환경 변수 ARDUINOJSON_DIR,
없으면 Arduino IDE 라이브러리 폴더(~/Documents/Arduino/libraries · ~/Arduino/libraries)에서 찾아요.

    python build.py                       # → build/pc-simulator(.exe)
    python build.py -D USE_MOCK_TH=0      # config.h 스위치 바꾸기
    python run_scenarios.py               # 상황 시험 (이 파일의 --test로 만들어 전부 실행)
"""
import argparse
import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
MAIN = HERE.parent.parent / "main"


def find_arduinojson(arg):
    home = pathlib.Path.home()
    candidates = [arg, os.environ.get("ARDUINOJSON_DIR"),
                  home / "Documents" / "Arduino" / "libraries" / "ArduinoJson" / "src",
                  home / "Arduino" / "libraries" / "ArduinoJson" / "src"]
    for c in candidates:
        if c and (pathlib.Path(c) / "ArduinoJson.h").is_file():
            return pathlib.Path(c)
    sys.exit("ArduinoJson 6.21.x를 찾지 못했어요 → --arduinojson <.../ArduinoJson/src>")


def find_compiler(arg):
    if arg == "zig":
        return [sys.executable, "-m", "ziglang", "c++"]
    if arg:
        return [arg]
    for name in (os.environ.get("CXX"), "g++", "clang++"):
        if name and shutil.which(name):
            return [name]
    try:
        import ziglang  # noqa: F401  (pip install ziglang)
        return [sys.executable, "-m", "ziglang", "c++"]
    except ImportError:
        sys.exit("C++ 컴파일러가 없어요 → g++ · clang++ 또는 `pip install ziglang` (docs/시험_방법.md 1장)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cxx", help="컴파일러 (g++ · clang++ · zig · 경로)")
    ap.add_argument("--arduinojson", help="ArduinoJson/src 폴더")
    ap.add_argument("--out", help="실행 파일 경로 (기본 build/pc-simulator)")
    ap.add_argument("-D", dest="defines", action="append", default=[], help="NAME=VALUE (config.h 스위치)")
    ap.add_argument("--test", action="store_true", help="상황 시험(scenario_test.cpp)을 만듦 → build/scenario-test · 실행은 run_scenarios.py")
    a = ap.parse_args()

    exe = ".exe" if os.name == "nt" else ""
    out = pathlib.Path(a.out) if a.out else HERE / "build" / (("scenario-test" if a.test else "pc-simulator") + exe)
    out.parent.mkdir(parents=True, exist_ok=True)
    sources = [HERE / "main_ino.cpp"] + sorted((MAIN / "src" / "integration").glob("*.cpp"))
    sources += [HERE / "arduino_stub.cpp", HERE / "sim_lcd.cpp"]
    sources += [HERE / "scenario_test.cpp"] if a.test else [HERE / "sim_os.cpp", HERE / "sim_main.cpp"]
    flags = ["-std=gnu++17", "-O1", "-Wall", "-Wextra",
             "-I", str(HERE / "stubs"), "-I", str(find_arduinojson(a.arduinojson)),
             # AVR과 같은 숫자 형식 (float · long) → 출력이 메가와 같게
             "-DARDUINOJSON_USE_DOUBLE=0", "-DARDUINOJSON_USE_LONG_LONG=0",
             "-DARDUINOJSON_ENABLE_STD_STRING=0", "-DARDUINOJSON_ENABLE_STD_STREAM=0"]
    if a.test:  # 진짜 모듈이 온 뒤와 같은 설정 (air · th가 할 일은 scenario_test.cpp가 넣음)
        flags += ["-DUSE_MOCK_AIR=0", "-DUSE_MOCK_TH=0"]
    flags += ["-D" + d for d in a.defines]
    cmd = find_compiler(a.cxx) + flags + [str(p) for p in sources] + ["-o", str(out)]
    if os.name == "nt":
        cmd += ["-lws2_32", "-lwinmm"]
    print(" ".join(cmd))
    rc = subprocess.call(cmd)
    if rc == 0:
        print(f"OK → {out}")
    sys.exit(rc)


if __name__ == "__main__":
    main()
