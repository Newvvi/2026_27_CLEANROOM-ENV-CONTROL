"""사람 감지 — `detect(frame_bgr) -> list[Detection]` · RC카 B 모델(rc_v2_B_320x240) ONNX Runtime 구현.

RC카 프로젝트와 똑같이 옮겼어요 (읽기 전용 참고 · 2026-12-16 확인)
- 전처리: rc-car-person-detection/07_post-project/2026-12-08_detector-v2-research/src/rc_detector_v2/preprocess.py
  = rc_car_v2/src/ai/Preprocess.cpp letterbox(): scale = min(W/w, H/h) · 새 크기 round · 여백 (W-new)//2 왼쪽 · 위
  · cv2 INTER_LINEAR · 여백 값 114 · BGR→RGB · /255 · NCHW
- 출력: boxes [1, N, 4] (입력 px x1y1x2y2) + scores [1, N] (sigmoid 적용됨) · N = 1580 (stride 8 · 16 · 32)
- 걸러내기: rc_car_v2 PersonDetector.cpp decodeBoxesScoresXyxy — score ≥ 임계값(NaN 제외) · 유한값 · 너비 · 높이 > 1 px
- NMS: Preprocess.cpp nms() — 점수 내림차순 (같으면 x · y · w · h 작은 순) · IoU > 0.5면 지움 · 최대 100개
- 되돌리기: unletterbox() — (x − 여백) ÷ scale → 원본 px · 0 ~ W(H)로 자름
- 설정값: rc_car_v2/config/config.json "rc_v2_B_320" (conf 0.25 · nms 0.5 · max_det 100 · intra 3 threads · spin 끔)
- 더한 것 하나: pre_size — 큰 프레임(2028×1520)을 먼저 INTER_AREA로 줄여 RC카 카메라 크기(448×336)와 비슷한 그림을
  만든 뒤 위 전처리를 그대로 적용 (6배 INTER_LINEAR 축소의 계단 현상 방지). 비율은 지켜요: s = min(pw/w, ph/h) →
  (round(w·s), round(h·s)) · 남는 부분은 letterbox가 채움. config 기본값 (448, 336)으로 **켜져 있음** · 끄려면
  detector.pre_size = null 또는 detector CLI의 --no-pre (OrtDetector를 직접 만들 때의 기본값은 끔)

실행 예 (pi/ 폴더에서)
  python -m vision.detector --model models/rc_v2_B_320x240_fp32.onnx photo1.jpg photo2.jpg --out out/
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, Sequence

import cv2
import numpy as np

PAD_VALUE = 114


@dataclass(frozen=True)
class Detection:
    """사람 상자 하나 (프레임 px · x1 < x2 · y1 < y2)."""
    x1: float
    y1: float
    x2: float
    y2: float
    score: float

    @property
    def foot(self) -> tuple[float, float]:
        """발 위치 = 상자 아래 가운데 (README "좌표")."""
        return (self.x1 + self.x2) / 2.0, self.y2

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1


class PersonDetector(Protocol):
    def detect(self, frame_bgr: np.ndarray) -> list[Detection]: ...


# ---------------------------------------------------------------- 전처리 (RC카와 같음)
@dataclass(frozen=True)
class Letterbox:
    sx: float      # 원본 1 px당 입력 px (x)
    sy: float
    px: float      # 왼쪽 여백 (입력 px)
    py: float      # 위 여백
    src_w: int
    src_h: int

    def to_source(self, boxes: np.ndarray) -> np.ndarray:
        """입력 px 상자 [N, 4] xyxy → 원본 px [N, 4] (이미지 안으로 자름) · float32 (C++ float와 같게)."""
        b = np.asarray(boxes, np.float32).copy()
        b[:, [0, 2]] = (b[:, [0, 2]] - np.float32(self.px)) / np.float32(self.sx)
        b[:, [1, 3]] = (b[:, [1, 3]] - np.float32(self.py)) / np.float32(self.sy)
        b[:, [0, 2]] = b[:, [0, 2]].clip(0, self.src_w)
        b[:, [1, 3]] = b[:, [1, 3]].clip(0, self.src_h)
        return b


def letterbox(bgr: np.ndarray, w: int, h: int, stretch: bool = False, pad: int = PAD_VALUE,
              interp: int = cv2.INTER_LINEAR) -> tuple[np.ndarray, Letterbox]:
    """BGR uint8 [h0, w0, 3] → 입력 캔버스 uint8 [h, w, 3] (아직 BGR) + 되돌리기 정보."""
    h0, w0 = bgr.shape[:2]
    if stretch:
        out = bgr if (w0, h0) == (w, h) else cv2.resize(bgr, (w, h), interpolation=interp)
        return out, Letterbox(w / w0, h / h0, 0.0, 0.0, w0, h0)
    s = min(w / w0, h / h0)
    nw, nh = int(round(w0 * s)), int(round(h0 * s))
    pw, ph = w - nw, h - nh
    left, top = pw // 2, ph // 2
    r = bgr if (nw, nh) == (w0, h0) else cv2.resize(bgr, (nw, nh), interpolation=interp)
    if pw or ph:
        r = cv2.copyMakeBorder(r, top, ph - top, left, pw - left, cv2.BORDER_CONSTANT, value=(pad,) * 3)
    return r, Letterbox(s, s, float(left), float(top), w0, h0)


def to_tensor(canvas_bgr: np.ndarray) -> np.ndarray:
    """uint8 BGR [h, w, 3] → float32 RGB 0~1 [1, 3, h, w]."""
    return np.ascontiguousarray(canvas_bgr[:, :, ::-1].transpose(2, 0, 1)[None], dtype=np.float32) / 255.0


# ---------------------------------------------------------------- 출력 해석 (RC카 C++와 같음)
def decode(boxes: np.ndarray, scores: np.ndarray, threshold: float) -> tuple[np.ndarray, np.ndarray]:
    """boxes [N, 4] · scores [N] (입력 px) → 임계값 · 유한값 · 크기(> 1 px) 통과분 ([M, 4], [M])."""
    b = np.asarray(boxes, np.float32).reshape(-1, 4)
    s = np.asarray(scores, np.float32).reshape(-1)
    if len(b) != len(s):
        raise ValueError(f"boxes/scores 개수가 달라요 ({len(b)} vs {len(s)})")
    with np.errstate(invalid="ignore"):
        keep = s >= np.float32(threshold)                  # NaN은 False
        keep &= np.isfinite(b.sum(axis=1))
        keep &= (b[:, 2] - b[:, 0] > 1.0) & (b[:, 3] - b[:, 1] > 1.0)
    return b[keep], s[keep]


def iou_one(box: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    """상자 하나 [4] 와 여러 개 [M, 4] 의 IoU [M] (cv::Rect2f와 같은 float32 계산)."""
    x1 = np.maximum(box[0], boxes[:, 0])
    y1 = np.maximum(box[1], boxes[:, 1])
    x2 = np.minimum(box[2], boxes[:, 2])
    y2 = np.minimum(box[3], boxes[:, 3])
    inter = np.where((x2 > x1) & (y2 > y1), (x2 - x1) * (y2 - y1), np.float32(0))
    a = (box[2] - box[0]) * (box[3] - box[1])
    b = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    uni = a + b - inter
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(uni > 0, inter / uni, np.float32(0)).astype(np.float32)


def nms(boxes: np.ndarray, scores: np.ndarray, iou_thr: float, max_det: int) -> np.ndarray:
    """RC카 nms(): 점수 내림차순(같으면 x · y · w · h 작은 순) → IoU > iou_thr 지움 → 남은 순서의 번호 [K]."""
    n = len(scores)
    if n == 0 or max_det <= 0:
        return np.zeros(0, np.int64)
    b = boxes.astype(np.float32)
    w, h = b[:, 2] - b[:, 0], b[:, 3] - b[:, 1]
    order = np.lexsort((h, w, b[:, 1], b[:, 0], -scores.astype(np.float32)))  # 마지막 키가 1순위
    removed = np.zeros(n, bool)
    keep: list[int] = []
    for pos, i in enumerate(order):
        if removed[i]:
            continue
        keep.append(int(i))
        if len(keep) >= max_det:
            break
        rest = order[pos + 1:]
        rest = rest[~removed[rest]]
        if len(rest):
            removed[rest[iou_one(b[i], b[rest]) > np.float32(iou_thr)]] = True
    return np.asarray(keep, np.int64)


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- ONNX Runtime
@dataclass
class Timing:
    pre_ms: float = 0.0
    infer_ms: float = 0.0
    post_ms: float = 0.0


@dataclass
class OrtDetector:
    """RC카 B 모델 감지기 · detect()는 프레임 px 상자를 돌려줘요."""
    model_path: str
    threshold: float = 0.25
    nms_iou: float = 0.5
    max_det: int = 100
    threads: int = 3
    stretch: bool = False
    pad_value: int = PAD_VALUE
    expected_sha256: str = ""
    pre_size: tuple[int, int] | None = None   # (w, h) · 프레임이 이보다 크면 먼저 INTER_AREA로 줄임
    last: Timing = field(default_factory=Timing)

    def __post_init__(self) -> None:
        import onnxruntime as ort

        p = Path(self.model_path)
        if not p.is_file():
            raise FileNotFoundError(f"모델 파일이 없어요: {p} (config detector.model · 받기: python ai-model/tools/get_model.py)")
        if self.expected_sha256:
            got = sha256_file(p)
            if got.lower() != self.expected_sha256.lower():
                raise ValueError(f"모델 sha256이 달라요: {got[:12]}… (기대 {self.expected_sha256[:12]}…)")
        so = ort.SessionOptions()
        so.intra_op_num_threads = int(self.threads)
        so.inter_op_num_threads = 1
        so.add_session_config_entry("session.intra_op.allow_spinning", "0")  # RC카 spin false
        self.session = ort.InferenceSession(str(p), so, providers=["CPUExecutionProvider"])
        inp = self.session.get_inputs()[0]
        self.input_name = inp.name
        _, _, H, W = inp.shape
        if not isinstance(W, int) or not isinstance(H, int):
            raise ValueError(f"입력 크기가 고정된 모델이어야 해요 (받은 모양 {inp.shape})")
        self.input_w, self.input_h = W, H
        outs = [o.name for o in self.session.get_outputs()]
        self.boxes_name = "boxes" if "boxes" in outs else outs[0]
        self.scores_name = "scores" if "scores" in outs else outs[1]

    def raw(self, frame_bgr: np.ndarray) -> tuple[np.ndarray, np.ndarray, Letterbox]:
        """전처리 + 추론 → (boxes [N, 4] 입력 px, scores [N], Letterbox)."""
        t0 = time.perf_counter()
        src = frame_bgr
        if self.pre_size:
            h0, w0 = frame_bgr.shape[:2]
            s = min(self.pre_size[0] / w0, self.pre_size[1] / h0)  # 비율 유지 (남는 부분은 letterbox가 채움)
            if s < 1.0:
                nw, nh = max(1, int(round(w0 * s))), max(1, int(round(h0 * s)))
                src = cv2.resize(frame_bgr, (nw, nh), interpolation=cv2.INTER_AREA)
        canvas, lb = letterbox(src, self.input_w, self.input_h, self.stretch, self.pad_value)
        x = to_tensor(canvas)
        t1 = time.perf_counter()
        b, s = self.session.run([self.boxes_name, self.scores_name], {self.input_name: x})
        t2 = time.perf_counter()
        self.last.pre_ms, self.last.infer_ms = (t1 - t0) * 1e3, (t2 - t1) * 1e3
        return np.asarray(b, np.float32).reshape(-1, 4), np.asarray(s, np.float32).reshape(-1), lb

    def detect(self, frame_bgr: np.ndarray) -> list[Detection]:
        if frame_bgr is None or frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3:
            raise ValueError("BGR uint8 [H, W, 3] 프레임이 필요해요")
        b, s, lb = self.raw(frame_bgr)
        t2 = time.perf_counter()
        b, s = decode(b, s, self.threshold)
        keep = nms(b, s, self.nms_iou, self.max_det)
        out: list[Detection] = []
        if len(keep):
            src = lb.to_source(b[keep])                       # [K, 4] letterbox 원본(줄인 그림) px
            if lb.src_w != frame_bgr.shape[1] or lb.src_h != frame_bgr.shape[0]:
                src = src * np.array([frame_bgr.shape[1] / lb.src_w, frame_bgr.shape[0] / lb.src_h] * 2, np.float32)
            for (x1, y1, x2, y2), sc in zip(src, s[keep]):
                out.append(Detection(float(x1), float(y1), float(x2), float(y2), float(sc)))
        self.last.post_ms = (time.perf_counter() - t2) * 1e3
        return out


def load_detector(cfg: "DetectorConfigLike", base_dir: Path | None = None, model_override: str | None = None) -> OrtDetector:
    """설정 → OrtDetector (상대 경로는 base_dir 기준)."""
    spec = (model_override or cfg.model or "").strip()
    if not spec:
        raise ValueError("detector.model이 비어 있어요 (config.json 또는 --model)")
    path = Path(spec)
    if not path.is_absolute() and base_dir is not None:
        path = (base_dir / path).resolve()
    pre = tuple(int(v) for v in cfg.pre_size) if cfg.pre_size else None
    return OrtDetector(str(path), cfg.threshold, cfg.nms_iou, cfg.max_det, cfg.threads, not cfg.letterbox,
                       cfg.pad_value, "" if model_override else cfg.sha256, pre)  # type: ignore[arg-type]


class DetectorConfigLike(Protocol):
    model: str
    sha256: str
    threshold: float
    nms_iou: float
    max_det: int
    threads: int
    letterbox: bool
    pad_value: int
    pre_size: tuple[int, int] | None


# ---------------------------------------------------------------- CLI
def _read(path: str) -> np.ndarray:
    img = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit(f"그림을 읽을 수 없어요: {path}")
    return img


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vision.detector", description="사람 감지 확인 (RC카 B 모델 · ONNX Runtime)")
    ap.add_argument("images", nargs="+")
    ap.add_argument("--model", help="ONNX 경로 (없으면 config detector.model)")
    ap.add_argument("--config")
    ap.add_argument("--thr", type=float, help="임계값 (기본 config · 0.25)")
    ap.add_argument("--threads", type=int)
    ap.add_argument("--out", help="상자를 그린 그림을 저장할 폴더")
    ap.add_argument("--no-pre", action="store_true", help="pre_size 축소 끄기 (RC카와 완전히 같은 전처리)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    from .config import load_config
    cfg = load_config(a.config)
    if a.thr is not None:
        cfg.detector.threshold = a.thr
    if a.threads:
        cfg.detector.threads = a.threads
    if a.no_pre:
        cfg.detector.pre_size = None
    det = load_detector(cfg.detector, cfg.base_dir, a.model)
    print(f"모델 {Path(det.model_path).name} · 입력 {det.input_w}×{det.input_h} · 임계값 {det.threshold} · "
          f"threads {det.threads} · 먼저 줄이기 {det.pre_size or '안 함'}")
    times: list[float] = []
    for path in a.images:
        img = _read(path)
        dets = det.detect(img)
        if len(times) or len(a.images) == 1:
            times.append(det.last.pre_ms + det.last.infer_ms + det.last.post_ms)
        print(f"{Path(path).name}: {len(dets)}명 · 전처리 {det.last.pre_ms:.1f} · 추론 {det.last.infer_ms:.1f} · "
              f"후처리 {det.last.post_ms:.1f} ms")
        for d in dets:
            print(f"  ({d.x1:.0f}, {d.y1:.0f}, {d.x2:.0f}, {d.y2:.0f}) score {d.score:.3f}")
        if a.out:
            vis = img.copy()
            for d in dets:
                cv2.rectangle(vis, (int(d.x1), int(d.y1)), (int(d.x2), int(d.y2)), (60, 200, 60), 2)
                cv2.putText(vis, f"{d.score:.2f}", (int(d.x1), max(12, int(d.y1) - 4)), cv2.FONT_HERSHEY_SIMPLEX,
                            0.5, (60, 200, 60), 1, cv2.LINE_AA)
            out = Path(a.out) / (Path(path).stem + "_det.jpg")
            out.parent.mkdir(parents=True, exist_ok=True)
            ok, buf = cv2.imencode(".jpg", vis)
            if ok:
                buf.tofile(str(out))
    if times:
        print(f"처리 시간 중앙값 {float(np.median(times)):.1f} ms (첫 장 제외 · 이 컴퓨터 기준)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
