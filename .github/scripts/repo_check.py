#!/usr/bin/env python3
"""저장소 자동 검사 — 설치 없이 되는 것만 (표준 라이브러리 · 몇 초).

문서 링크, 핀 번호, 설계와 그림이 서로 어긋나면 GitHub에 올릴 때 바로 알려 줘요. 설명: docs/verify.md 1장

    python .github/scripts/repo_check.py              # 전부
    python .github/scripts/repo_check.py links pins   # 고른 것만

검사
  links   문서 안 상대 링크 · 그림이 실제로 있는지 (없는 제목으로 가는 링크는 ⚠️ 알림만)
  pins    pinmap.md의 핀 번호 = 메가 코드 · 시험 스케치 · 센서 표 · 관제 채널 · 3D 설계
  design  make_all.py --check (설계 = 3D 페이지 · 그림 · 표) · clash.py (겹침) · 리턴 플랩 계산표
  files   Python · JSON 문법 · 스케치 폴더 이름 = .ino 이름

파일을 지우거나 옮겨도 돼요: 없는 파일은 건너뛰고 "건너뜀"으로 적어요.
끝 코드: 0 = ❌ 없음 · 1 = ❌ 있음 (⚠️와 건너뜀은 실패가 아님)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.parse
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IN_ACTIONS = os.environ.get("GITHUB_ACTIONS") == "true"
errors = warns = 0

PINMAP = "hardware/pinmap.md"
CONFIG_H = "firmware/main/src/integration/config.h"
CHANNELS = "pi/common/channels_placeholder.json"
LATEST = "docs/3d/design_latest.json"
MAKE_ALL = "hardware/design/make_all.py"
CLASH = "hardware/design/tools/clash.py"
FLAP, FLAP_DOC = "hardware/design/tools/return_flap.py", "parts/air-clean/return-flap.md"
# 코드의 핀 이름에 이 글자가 있으면 pinmap 줄에 뒤의 말이 있어야 해요 (다른 부품 핀과 바뀐 것 찾기)
PIN_WORDS = {"DOOR_OUT": "바깥문", "DOOR_IN": "안쪽", "US_": "HC-SR04", "TRIG": "HC-SR04", "ECHO": "HC-SR04",
             "LED": "RGB LED"}


# ── 알림 ──
def report(kind: str, path: str, line: int, msg: str) -> None:
    global errors, warns
    if kind == "error":
        errors += 1
    else:
        warns += 1
    print(f"  {'❌' if kind == 'error' else '⚠️'} {path}:{line} · {msg}")
    if IN_ACTIONS:  # PR의 바뀐 파일 화면에 그 줄로 표시돼요
        print(f"::{kind} file={path},line={line}::{msg.replace('%', '%25')}")


def error(path: str, line: int, msg: str) -> None:
    report("error", path, line, msg)


def warn(path: str, line: int, msg: str) -> None:
    report("warning", path, line, msg)


def skip(msg: str) -> None:
    print(f"  ⏭ 건너뜀: {msg}")


# ── 파일 ──
@cache
def tracked() -> tuple[str, ...]:
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True).stdout
    return tuple(f for f in out.decode("utf-8").split("\0") if f and (ROOT / f).is_file())


@cache
def read(path: str) -> str:
    return (ROOT / path).read_text("utf-8")


def have(path: str) -> bool:
    if path in tracked():
        return True
    skip(f"{path} 없음")
    return False


# ── links ──
MD_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HTML_LINK = re.compile(r"(?:href|src)=\"([^\"]+)\"")


def slug(title: str) -> str:
    """GitHub이 제목으로 만드는 주소 (글자 · 결합 문자 · 숫자 · _ · - · 빈칸만 남김)."""
    title = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", title)
    title = re.sub(r"[`*]|<[^>]+>", "", title).strip().lower()
    keep = (c for c in title if c in " -" or unicodedata.category(c)[0] in "LM" or unicodedata.category(c) in ("Nd", "Pc"))
    return "".join(keep).replace(" ", "-")


def md_lines(path: str):
    """(줄 번호, 줄) — 코드 칸(```)은 뺌."""
    code = False
    for i, line in enumerate(read(path).splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            code = not code
        elif not code:
            yield i, line


@cache
def headings(path: str) -> frozenset[str]:
    seen: dict[str, int] = {}
    out = set(re.findall(r"(?:id|name)=\"([^\"]+)\"", read(path)))
    for _, line in md_lines(path):
        if m := re.match(r" {0,3}#{1,6}\s+(.*?)\s*#*$", line):
            s = slug(m[1])
            out.add(f"{s}-{seen[s]}" if s in seen else s)
            seen[s] = seen.get(s, 0) + 1
    return frozenset(out)


def check_links() -> None:
    files = set(tracked())
    dirs = {str(p) for f in files for p in Path(f).parents}
    docs = [f for f in tracked() if f.endswith(".md")]
    n = 0
    for doc in docs:
        for i, line in md_lines(doc):
            text = re.sub(r"`[^`]*`", "", line) if "](" not in "".join(re.findall(r"`[^`]*`", line)) else \
                re.sub(r"`[^`]*\]\([^`]*`", "", line)
            for url in MD_LINK.findall(text) + HTML_LINK.findall(text):
                if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:|//", url):
                    continue  # 바깥 주소는 안 봐요 (남의 사이트가 잠깐 느려도 실패로 뜨기 때문)
                n += 1
                path, _, frag = url.partition("#")
                path, frag = urllib.parse.unquote(path.split("?")[0]), urllib.parse.unquote(frag)
                target = doc if not path else path.lstrip("/") if path.startswith("/") else \
                    os.path.normpath(os.path.join(os.path.dirname(doc), path)).replace(os.sep, "/")
                if target not in files and target not in dirs:
                    error(doc, i, f"링크가 가리키는 파일이 없어요: {url}")
                elif frag and target.endswith(".md") and frag not in headings(target):
                    warn(doc, i, f"문서는 열리지만 그 제목이 없어요: {url}")
    print(f"  문서 {len(docs)}개 · 저장소 안 링크 {n}개를 봤어요")


# ── pins ──
PIN = re.compile(r"(?<![A-Za-z0-9])([DA]\d{1,2})(?![0-9A-Za-z])")


def pinmap() -> tuple[dict[str, tuple[str, int]], set[str]]:
    """({핀: (줄 글, 줄 번호)}, 빈 핀)."""
    used: dict[str, tuple[str, int]] = {}
    empty: set[str] = set()
    for i, line in md_lines(PINMAP):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) < 3:
            continue
        pins = PIN.findall(cells[0])
        if "비움" in cells[0] + cells[1]:
            empty.update(pins)
            continue
        for p in pins:
            if p in used:
                error(PINMAP, i, f"{p}가 두 줄에 있어요 (먼저 나온 곳: {used[p][1]}번째 줄)")
            used[p] = (line, i)
    return used, empty


def code_pins(path: str):
    """코드에 적힌 (이름, 핀, 줄 번호)."""
    for i, line in enumerate(read(path).splitlines(), 1):
        body = line.split("//")[0]
        if m := re.search(r"#define\s+(PIN_\w+)\s+(A?\d+)\b", body) or \
                re.search(r"\b(PIN_\w+)\s*=\s*(A?\d+)\s*;", body):
            yield m[1], m[2], i
        elif m := re.search(r"\b(PINS\w*)\s*(?:\[[^\]]*\])+\s*=\s*(\{.*\})", body):
            for n in re.findall(r"A?\d+", m[2]):
                yield m[1], n, i


def check_pins() -> None:
    if not have(PINMAP):
        return
    used, empty = pinmap()
    if not used:
        warn(PINMAP, 1, "핀 표를 읽지 못해서 핀 검사를 건너뛰었어요 · 표 모양이 바뀌었으면 .github/scripts/repo_check.py도 고쳐요")
        return
    for p in sorted(empty & set(used)):
        error(PINMAP, used[p][1], f"{p}가 쓰는 핀이면서 빈 핀으로도 적혀 있어요")

    def same(path: str, line: int, pin: str, what: str, word: str = "") -> None:
        if pin not in used:
            error(path, line, f"{what}: {pin}는 {PINMAP}에 {'빈 핀으로' if pin in empty else '없는 핀으로'} 되어 있어요")
        elif word and word not in used[pin][0]:
            error(path, line, f"{what}: {pin}는 {PINMAP}에서 {word}의 핀이 아니에요 ({used[pin][1]}번째 줄)")

    n = 0
    for f in tracked():  # 메가 코드 · 시험 스케치
        if f.startswith("firmware/") and f.endswith((".h", ".cpp", ".ino")) and "/host-sim/" not in f:
            seen: dict[str, str] = {}
            for name, num, i in code_pins(f):
                if num in seen:
                    error(f, i, f"{name}와 {seen[num]}가 같은 핀({num})을 써요")
                seen[num] = name
                word = next((w for k, w in PIN_WORDS.items() if k in name), "")
                same(f, i, num if num.startswith("A") else f"D{num}", name, word)
                n += 1
    if have(CHANNELS):  # 관제 화면 채널
        for i, line in enumerate(read(CHANNELS).splitlines(), 1):
            if m := re.search(r"\"tag\": *\"([^\"]+)\".*\"pin\": *\"([^\"]+)\"", line):
                for p in PIN.findall(m[2]):
                    same(CHANNELS, i, p, m[1])
                    n += 1
    table: dict[str, tuple[str, set[str]]] = {}  # 센서 번호 → (부품, 핀)
    doc = next((f for f in tracked() if f.endswith("/sensors.md")), "")
    if not doc:
        skip("sensors.md 없음")
    else:
        for i, line in md_lines(doc):
            if m := re.match(r"\|\s*\**(S\d+) ([^|]+?)\**\s*\|([^|]+)\|([^|]+)\|", line):
                part, pins = m[3].strip(), set(PIN.findall(m[4]))
                table[m[1]] = (part, pins)
                for p in pins:
                    same(doc, i, p, f"{m[1]} {part}", part)
                    n += 1
        if not table:
            warn(doc, 1, "센서 표를 읽지 못해서 센서 핀은 건너뛰었어요 · 표 모양이 바뀌었으면 .github/scripts/repo_check.py도 고쳐요")
    if have(LATEST):  # 3D 설계의 센서 이름과 서보 이름
        in3d: dict[str, set[str]] = {}
        for o in json.loads(read(LATEST))["objects"]:
            text = o.get("part", "")
            if (m := re.match(r"(S\d+) ", text)) and "—" in text:
                in3d.setdefault(m[1], set()).update(PIN.findall(text.split("—", 1)[1]))
            elif "서보" in text:
                for p in sorted(set(PIN.findall(text.split("서보", 1)[1]))):
                    if p not in used or "서보" not in used[p][0]:
                        error(LATEST, 1, f"3D의 {text}: {p}는 {PINMAP}에서 서보 핀이 아니에요")
                    n += 1
        for s in sorted(set(table) | set(in3d), key=lambda x: int(x[1:])) if table and in3d else []:
            if s not in in3d:
                error(doc, 1, f"{s}가 센서 표에는 있는데 3D 설계에는 없어요")
            elif s not in table:
                error(doc, 1, f"{s}가 3D 설계에는 있는데 센서 표에는 없어요")
            elif in3d[s] - table[s][1]:
                error(doc, 1, f"{s} 핀이 달라요: 센서 표 {sorted(table[s][1])} · 3D {sorted(in3d[s])}")
            n += 1
    print(f"  쓰는 핀 {len(used)}개 · 빈 핀 {len(empty)}개 · {n}곳을 견줬어요")


# ── design ──
def run_tool(path: str, *args: str) -> tuple[int, list[str]]:
    p = subprocess.run([sys.executable, "-B", str(ROOT / path), *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", timeout=120, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return p.returncode, [x.rstrip() for x in (p.stdout + p.stderr).splitlines() if x.strip()]


def table_rows(lines: list[str]) -> list[str]:
    """표의 내용 줄만 (제목 줄과 |---| 줄은 뺌)."""
    rows: list[str] = []
    body = False
    for x in lines:
        if re.fullmatch(r"\|[|\- :]+", x):
            body = True
        elif not x.startswith("|"):
            body = False
        elif body:
            rows.append(x)
    return rows


def check_design() -> None:
    if have(MAKE_ALL):
        code, out = run_tool(MAKE_ALL, "--check")
        old = [x.removeprefix("다름:").strip() for x in out if x.startswith("다름:")]
        for f in old:
            error(f.replace("\\", "/"), 1, f"설계(gen_design.js, gen_wiring.py)와 달라요 → python {MAKE_ALL} 로 다시 만들어요")
        if code and not old:
            error(MAKE_ALL, 1, f"실행이 안 돼요: {out[-1] if out else '까닭 없음'}")
        for x in out:
            if x.startswith("[확인]"):
                warn(MAKE_ALL, 1, x.removeprefix("[확인]").strip())
        if not code:
            print(f"  make_all.py --check · {out[-1]}")
    if have(CLASH):
        code, out = run_tool(CLASH)
        for x in (table_rows(out) or out[-1:]) if code else []:
            error(CLASH, 1, f"부품이 겹치거나 문이 걸려요: {x}")
        if not code:
            print(f"  clash.py · {out[-1]}")
    if have(FLAP) and have(FLAP_DOC):
        code, out = run_tool(FLAP, "--table")
        have_rows = {x.rstrip() for x in read(FLAP_DOC).splitlines()}
        rows = table_rows(out)
        old = [r for r in rows if r not in have_rows]
        if code or not rows:
            error(FLAP, 1, f"계산표를 만들지 못했어요: {out[-1] if out else '까닭 없음'}")
        elif old:
            error(FLAP_DOC, 1, f"계산표 {len(old)}줄이 설계와 달라요 (예: {old[0][:60]}) → python {FLAP} --table")
        else:
            print(f"  return_flap.py --table · {len(rows)}줄이 문서와 같아요")


# ── files ──
def check_files() -> None:
    n = 0
    for f in tracked():
        try:
            if f.endswith(".py"):
                compile(read(f), f, "exec")
            elif f.endswith(".json"):
                json.loads(read(f))
            elif f.endswith(".ino"):
                if Path(f).stem != Path(f).parent.name:
                    error(f, 1, "스케치 이름과 폴더 이름이 달라요 → Arduino IDE가 열지 못해요")
            else:
                continue
            n += 1
        except SyntaxError as e:
            error(f, e.lineno or 1, f"Python {sys.version_info[0]}.{sys.version_info[1]}에서 문법 오류: {e.msg}")
        except json.JSONDecodeError as e:
            error(f, e.lineno, f"JSON 문법 오류: {e.msg}")
    print(f"  Python · JSON · 스케치 {n}개를 봤어요")


CHECKS = {"links": check_links, "pins": check_pins, "design": check_design, "files": check_files}


def main() -> int:
    names = sys.argv[1:] or list(CHECKS)
    if unknown := [n for n in names if n not in CHECKS]:
        print(f"모르는 검사: {', '.join(unknown)} · 고를 수 있는 것: {', '.join(CHECKS)}")
        return 2
    for name in names:
        print(f"▶ {name}")
        CHECKS[name]()
    print(f"\n{'❌ 고칠 것 ' + str(errors) + '개' if errors else '✅ 어긋난 곳 없음'} · ⚠️ {warns}개")
    return 1 if errors else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
