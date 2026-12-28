"""외부 카메라 그림 — 비전이 보낸 가장 새 JPEG 한 장만 메모리에 들고 있다가 로그인한 화면에 넘겨줘요.

- 디스크에 쓰지 않고, KEEP_S가 지나면 메모리에서도 지워요 (영상은 저장하지 않음).
- `cr/…` 상태나 WebSocket에는 싣지 않아요. 나가는 길은 `GET /api/vision/frame` 하나예요 (권한 `video`).
- 보는 사람이 있을 때만 `vision/frame_req`를 보내서, 아무도 안 보면 비전 파이가 그림을 만들지 않아요.
"""

from __future__ import annotations

import base64
import binascii
import json
import math
import threading
import time
from dataclasses import dataclass
from typing import Any

from common import topics
from common.bus import Bus

KEEP_S = 10.0
MAX_BYTES = 600_000
MAX_BOXES = 50


@dataclass(frozen=True)
class VideoFrame:
    n: int            # 이 서버가 받은 순서 (비전이 다시 켜져도 이어짐)
    rx: float         # 받은 시각 (time.monotonic)
    jpg: bytes
    boxes: str        # JSON [[x, y, w, h, 점수, 셈], …]


def parse_boxes(raw: Any) -> str:
    out = []
    for b in raw if isinstance(raw, list) else []:
        if not isinstance(b, list) or len(b) != 6 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in b):
            continue
        out.append([round(min(max(float(v), 0.0), 1.0), 4) for v in b[:5]] + [int(bool(b[5]))])
        if len(out) >= MAX_BOXES:
            break
    return json.dumps(out, separators=(",", ":"))


class VideoHub:
    def __init__(self, bus: Bus) -> None:
        self.bus = bus
        self._lock = threading.Lock()
        self._frame: VideoFrame | None = None
        self._n = 0
        self._asked = float("-inf")
        # LiveState와 같은 필터를 써요 (vision/frame을 따로 구독하면 브로커가 같은 그림을 두 번 보낼 수 있음)
        self._token: int | None = bus.subscribe(topics.VISION_ALL, self._on)

    def stop(self) -> None:
        if self._token is not None:
            self.bus.unsubscribe(self._token)
            self._token = None

    def _on(self, topic: str, p: dict[str, Any]) -> None:
        if topic != topics.VISION_FRAME:
            return
        raw = p.get("jpg")
        if not isinstance(raw, str) or len(raw) > MAX_BYTES * 4 // 3 + 4:
            return
        try:
            jpg = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError):
            return
        if not jpg.startswith(b"\xff\xd8"):
            return
        with self._lock:
            self._n += 1
            self._frame = VideoFrame(self._n, time.monotonic(), jpg, parse_boxes(p.get("boxes")))

    def ask(self) -> None:
        """보는 사람이 있다고 비전에 알림 (1초에 한 번까지)."""
        now = time.monotonic()
        with self._lock:
            if now - self._asked < 1.0:
                return
            self._asked = now
        self.bus.publish(topics.VISION_FRAME_REQ, {})

    def latest(self) -> VideoFrame | None:
        with self._lock:
            if self._frame is not None and time.monotonic() - self._frame.rx > KEEP_S:
                self._frame = None
            return self._frame

    def tick(self) -> None:
        """보는 사람이 없어도 오래된 그림을 지움 (service.py가 1초마다)."""
        self.latest()
