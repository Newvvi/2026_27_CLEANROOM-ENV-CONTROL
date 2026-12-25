"""best.pt -> ONNX at the input size you choose (CPU, no training, no Colab units).

  python -s tools/export_model.py C:/.../rc_v2_p3_kd_B_s1_best.pt --input 448x336     # -> pi/vision/local/models/rc_v2_B_448x336_fp32.onnx
  python -s tools/export_model.py runs_exhibition/exhibition_B_320/best.pt --out new.onnx

The network is fully convolutional, so the same weights run at a larger input: small people are found more often, the
Pi gets slower.  Without --input the size the model was trained at is used.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools"), str(ROOT / "tools" / "exhibition")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("best", type=Path)
    ap.add_argument("--input", default="", metavar="WxH", help="multiples of 32 on the wide side and 16 on the high side, e.g. 320x240, 448x336")
    ap.add_argument("--out", type=Path, default=None, help="needed for every best.pt other than p3_kd_B_s1")
    a = ap.parse_args()
    import torch

    from common import BASE_PT_SHA, sha256_file, utf8
    from get_model import MODEL_DIR
    from rc_detector_v2.config import ModelConfig
    from rc_detector_v2.train import export_onnx
    utf8()
    if not a.best.is_file():
        raise SystemExit(f"없는 파일이에요: {a.best}")
    ck = torch.load(a.best, map_location="cpu", weights_only=True)
    w, h = map(int, a.input.lower().split("x")) if a.input else ck["input"]
    if w % 32 or h % 16:
        raise SystemExit(f"{w}x{h}: 가로는 32, 세로는 16의 배수여야 해요")
    out = a.out
    if out is None:
        if sha256_file(a.best) != BASE_PT_SHA:
            raise SystemExit("p3_kd_B_s1의 best.pt가 아니에요. 다른 모델과 이름이 섞이지 않게 --out을 적으세요")
        out = MODEL_DIR / f"rc_v2_B_{w}x{h}_fp32.onnx"
    info = export_onnx(ModelConfig.from_dict(ck["model_cfg"]), ck["ema"], w, h, out)
    print(f"{out} · {w}x{h} · PyTorch와 점수 차이 최대 {info['max_abs_diff_scores']:.1e} · sha256 {sha256_file(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
