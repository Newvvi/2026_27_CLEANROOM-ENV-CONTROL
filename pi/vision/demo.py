"""가짜 비전 재료 — 시연 순서대로 움직이는 가짜 사람과 그 장면을 그린 가짜 영상 (하드웨어 없이 관제 화면을 만들 때).

OpenCV 없이 돌아요. 그림은 Pillow로 그리고, Pillow가 없으면 1×1 회색 JPEG를 보내요 (자동 검사용).
실제 카메라 그림이 아니라서 그림마다 "FAKE VIDEO"라고 적어요.
"""
from __future__ import annotations

import base64
import io
import threading
import time
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .config import VisionConfig
    from .publish import Publisher
    from .stream import FrameStream

W, H = 640, 480
Box = tuple[float, float, float, float, float, bool]  # x, y, w, h (그림에 대한 비율) · 점수 · 셈에 넣었는지
_GRAY = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDABsSFBcUERsXFhceHBsgKEIrKCUlKFE6PTBCYFVlZF9VXVtqeJmBanGQc1tdhbWGkJ6jq62rZ4C8ybqm"
    "x5moq6T/2wBDARweHigjKE4rK06kbl1upKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKT/wAARCAABAAED"
    "ASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKB"
    "kaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZ"
    "mqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQF"
    "BgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5"
    "OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX"
    "2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCeiiigD//Z")


def demo_measurements(t: float, k: float) -> list[tuple[float, float]]:
    """시연 순서: 밖 → 바깥문 → D (3초 대기 · 분사) → 안쪽 문 → B · 12초 뒤 둘째 · 셋째 사람.

    좌표는 모형 cm로 정하고 k배 → 매트 m. 26초마다 반복.
    """
    t = t % 26.0

    def lerp(a: tuple[float, float], b: tuple[float, float], u: float) -> tuple[float, float]:
        u = min(max(u, 0.0), 1.0)
        return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u

    path = [((44.0, 10.0), 0.0), ((31.0, 10.0), 3.0), ((31.0, 10.0), 6.0), ((16.0, 10.0), 9.0), ((10.0, 6.0), 12.0),
            ((10.0, 6.0), 26.0)]   # 모형 평면 (38 × 20 · 문 가운데 y 10)
    pts: list[tuple[float, float]] = []
    for (a, ta), (b, tb) in zip(path[:-1], path[1:]):
        if ta <= t <= tb:
            pts.append(lerp(a, b, (t - ta) / max(tb - ta, 1e-9)))
            break
    if t >= 12.0:
        pts.append(lerp((44.0, 14.0), (16.0, 15.0), (t - 12.0) / 6.0))
    if t >= 15.0:
        pts.append(lerp((44.0, 6.0), (20.0, 5.0), (t - 15.0) / 6.0))
    return [(x * k / 100.0, y * k / 100.0) for x, y in pts]


def _screen(x_cm: float, y_cm: float) -> tuple[float, float, float]:
    """모형 평면 cm → 그림 px와 그 자리의 1m 크기 (앞쪽이 아래, 크게)."""
    d = 1.0 / (2.35 - 0.045 * y_cm)               # y 0 = 뒤 · 20 = 앞
    return W / 2 + (x_cm - 19.0) * 22.0 * d, 95.0 + 420.0 * d, 235.0 * d


def picture(t: float) -> tuple[Any, list[Box]]:
    """t초의 가짜 장면 → (Pillow 그림 또는 None, 사람 상자)."""
    people = sorted(demo_measurements(t, 100.0), key=lambda p: p[1])  # k = 100이면 m 값이 곧 모형 cm
    boxes: list[Box] = []
    for x, y in people:
        sx, sy, m = _screen(x, y)
        bw, bh = 0.52 * m, 1.7 * m
        x0, x1 = max(0.0, sx - bw / 2), min(float(W), sx + bw / 2)
        y0, y1 = max(0.0, sy - bh), min(float(H), sy)
        if x1 - x0 > 4 and y1 - y0 > 4:
            boxes.append((x0 / W, y0 / H, (x1 - x0) / W, (y1 - y0) / H, 0.8, x <= 38.0 + 6.0 and sy <= H))
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None, boxes
    img = Image.new("RGB", (W, H), (150, 152, 154))
    dr = ImageDraw.Draw(img)
    dr.rectangle((0, 262, W, H), fill=(122, 120, 116))
    for x0, x1, fill in ((0.0, 24.0, (205, 214, 222)), (24.0, 38.0, (222, 216, 200))):
        dr.polygon([_screen(x, y)[:2] for x, y in ((x0, 0), (x1, 0), (x1, 20), (x0, 20))], fill=fill, outline=(60, 60, 60))
    for x, y in people:
        sx, sy, m = _screen(x, y)
        dr.ellipse((sx - .24 * m, sy - .05 * m, sx + .24 * m, sy + .05 * m), fill=(96, 95, 92))
        for s in (-1, 1):
            dr.rectangle((sx + s * .09 * m - .06 * m, sy - .8 * m, sx + s * .09 * m + .06 * m, sy), fill=(52, 58, 72))
        dr.rounded_rectangle((sx - .22 * m, sy - 1.42 * m, sx + .22 * m, sy - .72 * m), .09 * m, fill=(232, 234, 236))
        dr.ellipse((sx - .11 * m, sy - 1.68 * m, sx + .11 * m, sy - 1.42 * m), fill=(196, 170, 148))
    try:
        font = ImageFont.load_default(20)
    except TypeError:  # Pillow 10.1 미만
        font = ImageFont.load_default()
    dr.text((10, H - 32), f"FAKE VIDEO  t={t % 26.0:04.1f}s", fill=(245, 245, 245), font=font)
    return img, boxes


def encode(img: Any, width: int, quality: int) -> tuple[bytes, int, int]:
    if img is None:
        return _GRAY, 1, 1
    if img.width != width:
        img = img.resize((width, round(img.height * width / img.width)))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue(), img.width, img.height


def run(pub: "Publisher", stream: "FrameStream", cfg: "VisionConfig", stop: threading.Event, hz: float = 10.0) -> None:
    """추적기 없이 도는 가짜 비전 (관제 서버 개발용 · dashboard.dev --demo-vision)."""
    t0, k = time.monotonic(), cfg.mat.k
    while not stop.wait(1.0 / hz):
        now = time.monotonic()
        t, ts = now - t0, time.time()
        people = []
        for i, (x, y) in enumerate(demo_measurements(t, k), start=1):
            cx, cy = x * 100.0 / k, y * 100.0 / k
            zone = "out" if cx > 38.0 or not 0.0 <= cy <= 20.0 else "D" if cx >= 24.0 else "B"
            if cx * k / 100.0 <= cfg.mat.plan_cm[0] * k / 100.0 + cfg.mat.margin_m:
                people.append(SimpleNamespace(id=i, x=x, y=y, zone=zone, conf=0.8))
        pub.persons(ts, people, now)
        pub.status(ts, hz, 4, True, now, k=k)
        if stream.due(now):
            img, boxes = picture(t)
            stream.send(img, boxes, ts, now)
