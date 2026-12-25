"""Check that pictures / labels of people and model weights cannot reach git.   python -s tools/exhibition/guard.py [--install-hook]

1. .gitignore rules: sample video, frame, label, package and weight paths inside this repository must be ignored.
2. New files: staged or untracked (not ignored) videos, archives, weights, YOLO label files, and pictures outside the drawing
   folders (그림/, docs/, svg/) are listed -> exit 1.  New pictures inside the drawing folders are only shown: look at them.
--install-hook  also writes .git/hooks/pre-commit so every commit runs this check (this clone only).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent                          # standard library only: runs with any Python 3
PICTURE = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".heic"}
NEVER = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v", ".h264", ".mjpeg", ".zip", ".pt", ".pth", ".onnx", ".npz"}
DRAWINGS = {"그림", "docs", "svg"}
LABEL = re.compile(r"\s*\d+(\s+[01]?\.\d+){4,5}\s*")
SAMPLES = ["ai-model/vision_data/images/a__000001.jpg", "ai-model/vision_data/labels/a__000001.txt", "ai-model/vision_data/frames.json",
           "ai-model/cleanroom_vision_data/draft/a__000001.txt", "ai-model/frame.jpg", "ai-model/runs_exhibition/exhibition_B_320/log.jsonl",
           "ai-model/dist/rc_v2_code.zip", "pi/vision/frame.jpg", "pi/vision/frame.png", "pi/vision/local/models/a.onnx", "exhibition_data.zip",
           *(f"{d}clip{x}" for d in ("", "ai-model/", "pi/vision/") for x in (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".h264", ".mjpeg")),
           *(f"{d}best{x}" for d in ("", "ai-model/", "pi/vision/") for x in (".pt", ".pth", ".onnx"))]


def git(repo: Path, *a: str) -> str:
    return subprocess.run(["git", "-c", "core.quotepath=off", *a], cwd=repo, capture_output=True, text=True, encoding="utf-8").stdout


def looks_like_label(p: Path) -> bool:
    if p.suffix.lower() != ".txt" or not p.is_file() or p.stat().st_size > 100_000:
        return False
    lines = [ln for ln in p.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    return bool(lines) and all(LABEL.fullmatch(ln) for ln in lines)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--install-hook", action="store_true")
    a = ap.parse_args()
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    repo = Path(top.stdout.strip())
    if top.returncode:
        print("Git 저장소가 아니라 확인할 것이 없어요 (Colab 등)")
        return 0
    open_ = [s for s in SAMPLES if subprocess.run(["git", "check-ignore", "-q", "--no-index", s], cwd=repo).returncode]
    print(f"1. .gitignore: 견본 {len(SAMPLES)}개 중 {len(SAMPLES) - len(open_)}개 차단" + (f" · 안 막힘 {open_}" if open_ else ""))
    staged = [f for f in git(repo, "diff", "--cached", "--name-only", "--diff-filter=ACR", "-z").split("\0") if f]
    new = [f for f in git(repo, "ls-files", "--others", "--exclude-standard", "-z").split("\0") if f]
    bad, look = [], []
    for tag, f in [("커밋 대기", f) for f in staged] + [("새 파일", f) for f in new]:
        p = Path(f)
        if p.suffix.lower() in PICTURE:
            (look if DRAWINGS & set(p.parts[:-1]) else bad).append((tag, f))
        elif p.suffix.lower() in NEVER or looks_like_label(repo / f):
            bad.append((tag, f))
    print(f"2. 커밋될 수 있는 사진·영상·라벨·가중치: {len(bad)}개")
    for tag, f in bad:
        print(f"   [{tag}] {f}")
    for tag, f in look:
        print(f"   [{tag}] {f}: 도면 폴더의 그림이에요. 사람이 찍힌 사진이 아닌지 눈으로 보세요")
    if a.install_hook:
        hook = Path(git(repo, "rev-parse", "--git-path", "hooks/pre-commit").strip())
        hook = hook if hook.is_absolute() else repo / hook
        if hook.exists():
            print(f"3. 훅은 이미 있어서 건드리지 않았어요: {hook}")
        else:
            hook.parent.mkdir(parents=True, exist_ok=True)
            hook.write_text(f'#!/bin/sh\nexec "{Path(sys.executable).as_posix()}" -s "{Path(__file__).resolve().as_posix()}"\n', encoding="utf-8", newline="\n")
            hook.chmod(0o755)
            print(f"3. 커밋할 때마다 이 검사를 돌려요: {hook}")
    print("통과" if not (open_ or bad) else "막힘: 위 파일을 저장소 밖으로 옮기거나 스테이징에서 빼세요")
    return 1 if open_ or bad else 0


if __name__ == "__main__":
    sys.exit(main())
