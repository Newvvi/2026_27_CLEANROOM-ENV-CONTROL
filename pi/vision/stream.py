"""외부 카메라 그림을 관제 화면으로 — 가장 새 프레임을 작은 JPEG로 줄여 MQTT `vision/frame`에 실어 보내요.

- 관제 서버가 `vision/frame_req`를 보내는 동안만 보내요 (보는 사람이 없으면 줄이기 · 압축도 안 함).
- 저장하지 않고, retained로도 남기지 않아요. 로그인 확인은 관제 서버가 해요 (`pi/dashboard/video.py`).
- 사람 상자는 그림에 그리지 않고 숫자로 같이 보내요 → 화면이 같은 프레임 위에 그림.

{"ts":…, "n":12, "w":640, "h":480, "jpg":"<base64>", "boxes":[[x, y, w, h, 점수, 1]]}
  x · y · w · h = 그림에 대한 비율(0~1) · 마지막 칸 1 = 인원에 셈, 0 = 안 셈 (매트 밖 · 발이 잘림 · 크기가 안 맞음)
"""
from __future__ import annotations

import base64
import json
import time
from typing import Any, Callable, Iterable, Sequence

from .config import StreamConfig, TopicsConfig

Encode = Callable[[Any, int, int], tuple[bytes, int, int]]


def encode_bgr(img: Any, width: int, quality: int) -> tuple[bytes, int, int]:
    """BGR [H, W, 3] → JPEG (폭 width까지 줄임 · 키우지는 않음)."""
    import cv2

    h, w = img.shape[:2]
    if w > width:
        img = cv2.resize(img, (width, round(h * width / w)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        raise RuntimeError("JPEG 압축 실패")
    return buf.tobytes(), img.shape[1], img.shape[0]


def boxes_of(dets: Sequence[Any], reasons: Sequence[str], size: tuple[int, int]) -> list[tuple[float, ...]]:
    """감지 상자(px) → 그림에 대한 비율 · reason이 비어 있으면 인원에 센 것."""
    w, h = size
    return [(d.x1 / w, d.y1 / h, (d.x2 - d.x1) / w, (d.y2 - d.y1) / h, d.score, not r) for d, r in zip(dets, reasons)]


class FrameStream:
    def __init__(self, cfg: StreamConfig, topics: TopicsConfig, sink: Any, encode: Encode = encode_bgr,
                 clock: Callable[[], float] = time.monotonic, log: Callable[[str], None] | None = None) -> None:
        self.cfg, self.topics, self.sink, self.encode, self.clock, self.log = cfg, topics, sink, encode, clock, log
        self.n = 0
        self._until = float("-inf")
        self._last = float("-inf")
        self._failed = False
        subscribe = getattr(sink, "subscribe", None)  # --dry-run처럼 받을 수 없는 곳이면 보내지 않음
        if cfg.enabled and subscribe is not None:
            subscribe(topics.frame_req, self.request)

    def request(self) -> None:
        self._until = self.clock() + self.cfg.hold_s

    def due(self, now: float) -> bool:
        """지금 보낼 차례인지 (보는 사람이 있고 간격이 지남)."""
        return self.cfg.enabled and now < self._until and now - self._last >= 0.8 / self.cfg.fps

    def send(self, img: Any, boxes: Iterable[Sequence[float]], ts: float, now: float) -> bool:
        """그림 문제로 사람 감지가 멈추지 않게 오류는 한 번만 알리고 넘어가요."""
        self._last = now
        try:
            jpg, w, h = self.encode(img, self.cfg.width, self.cfg.quality)
            self.n += 1
            msg = {"ts": round(ts, 3), "n": self.n, "w": w, "h": h, "jpg": base64.b64encode(jpg).decode("ascii"),
                   "boxes": [[*(round(float(v), 4) for v in b[:4]), round(float(b[4]), 2), int(bool(b[5]))] for b in boxes]}
            return bool(self.sink.send_latest(self.topics.frame, json.dumps(msg, separators=(",", ":"))))
        except Exception as e:  # noqa: BLE001
            if not self._failed and self.log:
                self.log(f"[stream] 그림을 못 보냄: {e}")
            self._failed = True
            return False
