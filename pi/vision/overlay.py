"""확인용 그림 — 매트 · 구역 · 마커 · 상자 · 번호 · 평면도 미니맵 (개발 · 디버그 전용).

실제 관제 화면에서는 비전 Pi가 좌표만 보내고 브라우저가 그려요 (vision.md 2장) → 여기 그림은 노트북 확인용.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import cv2
import numpy as np

from .floor import FloorMapper, MatLayout, Zone, plan_to_mat

ZONE_BGR: dict[str, tuple[int, int, int]] = {"B": (240, 216, 184), "D": (181, 211, 230)}  # 3D 설계 색
OK_BGR = (60, 200, 60)
BAD_BGR = (150, 150, 150)
TRACK_BGR = (0, 140, 255)
MARKER_BGR = (255, 80, 255)


@dataclass(frozen=True)
class BoxInfo:
    """그릴 상자 하나 · reason이 비어 있으면 통과한 감지."""
    x1: float
    y1: float
    x2: float
    y2: float
    score: float
    reason: str = ""


def _segment(mapper: FloorMapper, a: tuple[float, float], b: tuple[float, float], size: tuple[int, int],
             n: int = 24) -> np.ndarray | None:
    """매트 위 선분 → 화면 위 꺾은선 px [n, 2] (렌즈 왜곡으로 휘어 보임)."""
    t = np.linspace(0.0, 1.0, n)[:, None]
    pts = np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t  # [n, 2] m
    px, ok = mapper.mat_to_image(pts, size)
    if not ok.all():
        return None
    return px


def _poly(img: np.ndarray, px: np.ndarray | None, color: tuple[int, int, int], thick: int, closed: bool = False) -> None:
    if px is None or len(px) < 2:
        return
    cv2.polylines(img, [np.round(px).astype(np.int32).reshape(-1, 1, 2)], closed, color, thick, cv2.LINE_AA)


def draw_floor(img: np.ndarray, mapper: FloorMapper, layout: MatLayout, zones: Sequence[Zone],
               detected: dict[int, np.ndarray] | None = None,
               doors_cm: dict[str, list[tuple[float, float]]] | None = None) -> np.ndarray:
    """매트 테두리 · 0.5 m 격자 · 구역 · 문 · 마커를 프레임 위에 그려요 (img를 고쳐서 돌려줌)."""
    h, w = img.shape[:2]
    size = (w, h)
    thick = max(1, w // 700)
    W, D = layout.size_m
    for x in np.arange(0.5, W - 1e-6, 0.5):
        _poly(img, _segment(mapper, (x, 0), (x, D), size), (200, 200, 200), 1)
    for y in np.arange(0.5, D - 1e-6, 0.5):
        _poly(img, _segment(mapper, (0, y), (W, y), size), (200, 200, 200), 1)
    for z in zones:
        pts = plan_to_mat(np.asarray(z.polygon_cm), layout.k)
        color = ZONE_BGR.get(z.name, (220, 220, 220))
        for i in range(len(pts)):
            _poly(img, _segment(mapper, tuple(pts[i]), tuple(pts[(i + 1) % len(pts)]), size), color, thick + 1)
        c = pts.mean(axis=0)
        cp, ok = mapper.mat_to_image(c[None], size)
        if ok[0]:
            cv2.putText(img, z.name, tuple(np.round(cp[0]).astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 1.2 * thick,
                        color, 2 * thick, cv2.LINE_AA)
    corners = [(0, 0), (W, 0), (W, D), (0, D)]
    for i in range(4):
        _poly(img, _segment(mapper, corners[i], corners[(i + 1) % 4], size), (40, 40, 40), thick + 1)
    for name, seg in (doors_cm or {}).items():
        if len(seg) >= 2:
            a, b = plan_to_mat(np.asarray(seg[:2]), layout.k)
            _poly(img, _segment(mapper, tuple(a), tuple(b), size, 8), (28, 137, 232), thick * 3)
    for mid, c in (detected or {}).items():
        color = MARKER_BGR if layout.marker(mid) is not None else BAD_BGR
        _poly(img, c, color, thick + 1, closed=True)
        cv2.putText(img, str(mid), tuple(np.round(c[0]).astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 0.8 * thick,
                    color, 2 * thick, cv2.LINE_AA)
    return img


def draw_boxes(img: np.ndarray, boxes: Sequence[BoxInfo]) -> np.ndarray:
    thick = max(1, img.shape[1] // 700)
    for b in boxes:
        color = OK_BGR if not b.reason else BAD_BGR
        p1 = (int(round(b.x1)), int(round(b.y1)))
        p2 = (int(round(b.x2)), int(round(b.y2)))
        cv2.rectangle(img, p1, p2, color, thick + (0 if b.reason else 1))
        label = f"{b.score:.2f}" + (f" {b.reason}" if b.reason else "")
        cv2.putText(img, label, (p1[0], max(12, p1[1] - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5 * thick, color,
                    thick, cv2.LINE_AA)
        if not b.reason:
            cv2.circle(img, (int(round((b.x1 + b.x2) / 2)), p2[1]), 3 * thick, color, -1)
    return img


def draw_tracks(img: np.ndarray, mapper: FloorMapper | None, persons: Sequence[tuple[int, float, float, str]]) -> np.ndarray:
    """persons = [(id, x_m, y_m, zone)] → 발 위치에 번호 · 구역."""
    if mapper is None:
        return img
    h, w = img.shape[:2]
    thick = max(1, w // 700)
    for pid, x, y, zone in persons:
        px, ok = mapper.mat_to_image(np.array([[x, y]]), (w, h))
        if not ok[0]:
            continue
        p = tuple(np.round(px[0]).astype(int))
        cv2.circle(img, p, 6 * thick, TRACK_BGR, 2 * thick)
        cv2.putText(img, f"#{pid} {zone}", (p[0] + 8 * thick, p[1] + 4 * thick), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7 * thick, TRACK_BGR, 2 * thick, cv2.LINE_AA)
    return img


def plan_view(layout: MatLayout, zones: Sequence[Zone], persons: Sequence[tuple[int, float, float, str]],
              width_px: int = 320, doors_cm: dict[str, list[tuple[float, float]]] | None = None) -> np.ndarray:
    """위에서 본 평면도 (모형 평면 · 사람 점) BGR [H, W, 3]."""
    pw, ph = layout.plan_cm
    s = (width_px - 20) / pw  # px per cm
    H = int(round(ph * s)) + 40
    img = np.full((H, width_px, 3), 255, np.uint8)

    def P(x_cm: float, y_cm: float) -> tuple[int, int]:
        return int(round(10 + x_cm * s)), int(round(30 + y_cm * s))

    for z in zones:
        pts = np.array([P(x, y) for x, y in z.polygon_cm], np.int32)
        cv2.fillPoly(img, [pts], ZONE_BGR.get(z.name, (230, 230, 230)))
        cv2.polylines(img, [pts], True, (90, 90, 90), 1, cv2.LINE_AA)
        cx, cy = np.mean(z.polygon_cm, axis=0)
        cv2.putText(img, z.name, P(cx - 2, cy + 2), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (90, 90, 90), 1, cv2.LINE_AA)
    for seg in (doors_cm or {}).values():
        if len(seg) >= 2:
            cv2.line(img, P(*seg[0]), P(*seg[1]), (28, 137, 232), 3, cv2.LINE_AA)
    counts: dict[str, int] = {}
    for pid, x, y, zone in persons:
        cx, cy = x * 100.0 / layout.k, y * 100.0 / layout.k
        cv2.circle(img, P(cx, cy), 5, TRACK_BGR, -1, cv2.LINE_AA)
        cv2.putText(img, str(pid), (P(cx, cy)[0] + 6, P(cx, cy)[1] - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1,
                    cv2.LINE_AA)
        counts[zone] = counts.get(zone, 0) + 1
    txt = "  ".join(f"{k}:{v}" for k, v in sorted(counts.items())) or "no person"
    cv2.putText(img, f"k={layout.k:g}  {txt}", (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    return img


def paste(dst: np.ndarray, src: np.ndarray, x: int, y: int) -> np.ndarray:
    """src를 dst의 (x, y)에 붙임 (넘치는 부분은 자름)."""
    h = min(src.shape[0], dst.shape[0] - y)
    w = min(src.shape[1], dst.shape[1] - x)
    if h > 0 and w > 0:
        dst[y:y + h, x:x + w] = src[:h, :w]
    return dst


def hud(img: np.ndarray, lines: Sequence[str]) -> np.ndarray:
    thick = max(1, img.shape[1] // 900)
    y = 24 * thick
    for line in lines:
        cv2.putText(img, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * thick, (0, 0, 0), 4 * thick, cv2.LINE_AA)
        cv2.putText(img, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * thick, (255, 255, 255), thick, cv2.LINE_AA)
        y += 24 * thick
    return img
