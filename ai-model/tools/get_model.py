"""Download the detector ONNX (not stored in this repository) and check its sha256.

  python ai-model/tools/get_model.py            # B_320, the model the exhibition camera runs
  python ai-model/tools/get_model.py S1_HN2     # the old RC car model, only for tools/eval_runs.py

Files go to pi/vision/local/models/ (ignored by git), where pi/vision/config.example.json looks for them.  They come from
the RC car repository at the commit where that project ended, so later changes there cannot change the model.
"""
from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[2] / "pi" / "vision" / "local" / "models"
URL = ("https://raw.githubusercontent.com/Newvvi/2026_RC-CAR-PROJECT_UPGRADE/2f57663c5e38f81e3089f5a018544befd8002333/"
       "rc-car-person-detection/07_post-project/2026-12-06_pi4-model-zoo/models/")
MODELS = {  # name -> (file, sha256)
    "B_320": ("rc_v2_B_320x240_fp32.onnx", "035453c6e1a08c9d7972ce96935986f78929844ffbdd00868418100d0b0c290d"),
    "S1_HN2": ("s1_hn2_320x240_fp32.onnx", "25e11b869c17dbeedc45feaffe15d7c87315acdc90ced30b765840b05acd4149"),
}


def model_path(name: str) -> Path:
    return MODEL_DIR / MODELS[name][0]


def need(path: Path) -> Path:
    """the model file, or stop with the command that downloads it"""
    if not Path(path).is_file():
        name = next((n for n in MODELS if model_path(n) == Path(path)), None)
        raise SystemExit(f"모델 파일이 없어요: {path}" + (f"\n받기: python ai-model/tools/get_model.py {name}" if name else ""))
    return Path(path)


def download(name: str) -> Path:
    file, sha = MODELS[name]
    p = MODEL_DIR / file
    if not p.is_file():
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".part")
        urllib.request.urlretrieve(URL + file, tmp)
        tmp.replace(p)
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != sha:
        raise SystemExit(f"sha256이 달라요: {p}\n받은 값 {got}\n맞는 값 {sha}\n파일을 지우고 다시 받으세요")
    return p


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    for n in sys.argv[1:] or ["B_320"]:
        if n not in MODELS:
            raise SystemExit(f"모르는 이름: {n} (고를 수 있는 것: {', '.join(MODELS)})")
        print(f"{n}: {download(n)} (sha256 맞음)")
