"""바닥 위치 — 매트 마커로 호모그래피 → 발 위치(px) → 매트 위 위치(m) → 모형 평면(cm) → 구역.

좌표계 (README "📐 좌표" · vision.md 1장)
- 프레임 px: u 오른쪽 · v 아래 (처리 프레임 크기 기준)
- 매트 m: 원점 = 매트 뒤-왼쪽 귀퉁이 (B 쪽) · x → 오른쪽(D 쪽) · y → 앞(카메라 쪽) · z → 바닥 아래
- 모형 평면 cm = 매트 m × 100 ÷ k · B는 x 0~24 · D는 x 24~38 (3D 설계 v3.7의 x와 같음 · y = z_3d + 10)
- 마커 그림의 위쪽은 매트 뒤(y = 0 쪽)를 향해요 → 꼭짓점 순서: 뒤-왼 · 뒤-오 · 앞-오 · 앞-왼

실행 예 (pi/ 폴더에서)
  python -m vision.floor detect frame.jpg --config vision/config.json --save vision/local/floor.json --overlay out.jpg
  python -m vision.floor map --config vision/config.json --floor vision/local/floor.json --px 1012,1400
  python -m vision.floor pick frame.jpg --config vision/config.json     (클릭 → 좌표 · 창이 필요)
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

from . import aruco
from .config import MatConfig, VisionConfig, ZoneConfig, load_config

CORNER_NAMES: tuple[str, ...] = ("뒤-왼쪽", "뒤-오른쪽", "앞-오른쪽", "앞-왼쪽")
CORNER_NAMES_EN: tuple[str, ...] = ("back-left", "back-right", "front-right", "front-left")
OUTSIDE = "out"


class FloorError(RuntimeError):
    """바닥 보정을 할 수 없음 (이유는 메시지에)."""


# ---------------------------------------------------------------- 매트 · 마커 배치
@dataclass(frozen=True)
class MarkerPlacement:
    id: int
    center_m: tuple[float, float]
    size_m: float
    corner: str = ""  # 사람이 읽는 이름 (뒤-왼쪽 …)

    def corners_m(self) -> np.ndarray:
        """매트 위 꼭짓점 [4, 2] m · 감지 순서와 같음 (마커 위쪽 = 매트 뒤)."""
        cx, cy = self.center_m
        h = self.size_m / 2.0
        return np.array([[cx - h, cy - h], [cx + h, cy - h], [cx + h, cy + h], [cx - h, cy + h]], np.float64)


@dataclass(frozen=True)
class MatLayout:
    k: float
    plan_cm: tuple[float, float]
    markers: tuple[MarkerPlacement, ...]
    dictionary: str = "DICT_4X4_50"

    @property
    def size_m(self) -> tuple[float, float]:
        return self.plan_cm[0] * self.k / 100.0, self.plan_cm[1] * self.k / 100.0

    @property
    def ids(self) -> tuple[int, ...]:
        return tuple(m.id for m in self.markers)

    def marker(self, marker_id: int) -> MarkerPlacement | None:
        for m in self.markers:
            if m.id == marker_id:
                return m
        return None


def corner_layout(k: float, plan_cm: tuple[float, float] = (38.0, 20.0), ids: Sequence[int] = (40, 41, 42, 43),
                  size_m: float = 0.15, inset_m: float = 0.02, dictionary: str = "DICT_4X4_50",
                  extra: Sequence[dict[str, Any]] = ()) -> MatLayout:
    """네 귀퉁이 마커 배치 · 마커 바깥 변이 매트 가장자리에서 inset_m 안쪽."""
    w, d = plan_cm[0] * k / 100.0, plan_cm[1] * k / 100.0
    c = inset_m + size_m / 2.0
    if 2 * c > min(w, d):
        raise ValueError(f"마커({size_m} m)가 매트({w:.2f} × {d:.2f} m)에 비해 너무 커요")
    centers = [(c, c), (w - c, c), (w - c, d - c), (c, d - c)]
    ms = [MarkerPlacement(int(i), (round(x, 6), round(y, 6)), size_m, name)
          for i, (x, y), name in zip(ids, centers, CORNER_NAMES)]
    for e in extra:
        ms.append(MarkerPlacement(int(e["id"]), (float(e["center_m"][0]), float(e["center_m"][1])),
                                  float(e.get("size_m", size_m)), str(e.get("name", "추가"))))
    if len({m.id for m in ms}) != len(ms):
        raise ValueError("마커 ID가 겹쳐요")
    return MatLayout(float(k), (float(plan_cm[0]), float(plan_cm[1])), tuple(ms), dictionary)


def layout_from_config(mat: MatConfig) -> MatLayout:
    return corner_layout(mat.k, mat.plan_cm, mat.marker_ids, mat.marker_size_m, mat.marker_inset_m,
                         mat.dictionary, mat.extra_markers)


def mat_to_plan(xy_m: np.ndarray, k: float) -> np.ndarray:
    """매트 m [N, 2] → 모형 평면 cm [N, 2] (× 100 ÷ k)."""
    return np.asarray(xy_m, np.float64) * (100.0 / k)


def plan_to_mat(xy_cm: np.ndarray, k: float) -> np.ndarray:
    """모형 평면 cm [N, 2] → 매트 m [N, 2]."""
    return np.asarray(xy_cm, np.float64) * (k / 100.0)


# ---------------------------------------------------------------- 구역
@dataclass(frozen=True)
class Zone:
    name: str
    polygon_cm: tuple[tuple[float, float], ...]
    max_persons: int | None = None

    def contains(self, x: float, y: float) -> bool:
        """다각형 안인지 (반열린 경계: 왼쪽 · 뒤쪽 경계 포함, 오른쪽 · 앞쪽 경계 제외 → 두 구역에 겹치지 않음)."""
        inside = False
        pts = self.polygon_cm
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 > y) != (y2 > y):
                xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                if x < xi:
                    inside = not inside
        return inside

    def depth(self, x: float, y: float) -> float:
        """경계까지 거리 cm (안쪽 +, 바깥 −)."""
        best = math.inf
        pts = self.polygon_cm
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            dx, dy = x2 - x1, y2 - y1
            L = dx * dx + dy * dy
            t = 0.0 if L == 0 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L))
            best = min(best, math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)))
        return best if self.contains(x, y) else -best


def zones_from_config(zcfg: Sequence[ZoneConfig]) -> list[Zone]:
    out: list[Zone] = []
    for z in zcfg:
        if z.rect_cm is not None:
            x0, y0, x1, y1 = (float(v) for v in z.rect_cm)
            poly = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
        else:
            poly = tuple((float(p[0]), float(p[1])) for p in (z.polygon_cm or []))
        if len(poly) < 3:
            raise ValueError(f"구역 {z.name}: 꼭짓점이 3개 이상이어야 해요")
        out.append(Zone(z.name, poly, z.max_persons))
    return out


def classify(x_cm: float, y_cm: float, zones: Sequence[Zone]) -> str:
    """모형 평면 cm → 구역 이름 (앞에 적힌 구역 우선) · 어디에도 없으면 'out'."""
    for z in zones:
        if z.contains(x_cm, y_cm):
            return z.name
    return OUTSIDE


# ---------------------------------------------------------------- 렌즈 (내부 값)
_UNDISTORT_CRITERIA = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 40, 1e-9)


def undistort_points(p: np.ndarray, K: np.ndarray, dist: np.ndarray) -> np.ndarray:
    """왜곡된 px [N, 1, 2] → 왜곡을 뺀 px [N, 1, 2] · 수렴할 때까지 반복 (기본 5번은 가장자리 오차가 남음).

    OpenCV 4.x는 undistortPointsIter, 5.x는 undistortPoints(criteria=…)라서 둘 다 받아요.
    """
    if hasattr(cv2, "undistortPointsIter"):
        return cv2.undistortPointsIter(p, K, dist, None, K, _UNDISTORT_CRITERIA)
    return cv2.undistortPoints(p, K, dist, R=None, P=K, criteria=_UNDISTORT_CRITERIA)


@dataclass
class Intrinsics:
    K: np.ndarray            # [3, 3]
    dist: np.ndarray         # [N] (k1 k2 p1 p2 k3 …)
    size: tuple[int, int]    # 보정한 프레임 크기 (w, h)
    rms_px: float | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | Path) -> "Intrinsics":
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(np.asarray(d["camera_matrix"], np.float64).reshape(3, 3),
                   np.asarray(d["dist_coeffs"], np.float64).ravel(),
                   (int(d["image_size"][0]), int(d["image_size"][1])), d.get("rms_px"), d)

    def scaled(self, size: tuple[int, int]) -> "Intrinsics":
        """다른 해상도(같은 화각 · 잘라내기 없음)로 K 맞추기 · 왜곡 계수는 그대로."""
        if tuple(size) == tuple(self.size):
            return self
        sx, sy = size[0] / self.size[0], size[1] / self.size[1]
        if abs(sx - sy) / max(sx, sy) > 0.01:
            raise ValueError(f"화면 비율이 달라요 ({self.size} → {size}) · 같은 센서 모드 · 화각으로 보정하세요")
        K = self.K.copy()
        K[0, :] *= sx
        K[1, :] *= sy
        return Intrinsics(K, self.dist.copy(), (int(size[0]), int(size[1])), self.rms_px, self.meta)

    def undistort_px(self, px: np.ndarray) -> np.ndarray:
        """왜곡된 px [N, 2] → 왜곡을 뺀 px [N, 2] (같은 K)."""
        p = np.asarray(px, np.float64).reshape(-1, 1, 2)
        if len(p) == 0:
            return np.zeros((0, 2))
        return undistort_points(p, self.K, self.dist).reshape(-1, 2)

    def distort_px(self, px: np.ndarray) -> np.ndarray:
        """왜곡을 뺀 px [N, 2] → 실제(왜곡된) px [N, 2]."""
        p = np.asarray(px, np.float64).reshape(-1, 2)
        if len(p) == 0:
            return np.zeros((0, 2))
        fx, fy, cx, cy = self.K[0, 0], self.K[1, 1], self.K[0, 2], self.K[1, 2]
        n = np.stack([(p[:, 0] - cx) / fx, (p[:, 1] - cy) / fy, np.ones(len(p))], 1)  # [N, 3]
        out, _ = cv2.projectPoints(n.reshape(-1, 1, 3), np.zeros(3), np.zeros(3), self.K, self.dist)
        return out.reshape(-1, 2)


# ---------------------------------------------------------------- 바닥 보정
@dataclass
class CameraPose:
    """마커로 구한 카메라 자세 (매트 좌표 · 설치 확인용)."""
    rvec: np.ndarray        # [3] 매트 → 카메라
    tvec: np.ndarray        # [3]
    height_m: float         # 바닥에서 카메라까지
    tilt_deg: float         # 아래로 기울어진 각 (rig-plan.py의 "기울기"와 비교)
    yaw_deg: float          # 매트 뒤쪽을 정면으로 볼 때 0 · 오른쪽으로 돌면 +
    stand_back_m: float     # 카메라 바로 아래 바닥 → 매트 앞 끝 (rig-plan.py의 "스탠드 거리")
    lateral_m: float        # 매트 가운데 줄에서 옆으로 벗어난 거리 (+ = D 쪽)

    def to_dict(self) -> dict[str, Any]:
        return {"rvec": [round(float(v), 6) for v in self.rvec], "tvec": [round(float(v), 6) for v in self.tvec],
                "height_m": round(self.height_m, 3), "tilt_deg": round(self.tilt_deg, 2),
                "yaw_deg": round(self.yaw_deg, 2), "stand_back_m": round(self.stand_back_m, 3),
                "lateral_m": round(self.lateral_m, 3)}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CameraPose":
        return cls(np.asarray(d["rvec"], np.float64), np.asarray(d["tvec"], np.float64), float(d["height_m"]),
                   float(d["tilt_deg"]), float(d["yaw_deg"]), float(d["stand_back_m"]), float(d["lateral_m"]))


@dataclass
class FloorCalibration:
    H: np.ndarray                    # [3, 3] 기준 프레임 px (undistorted이면 왜곡 뺀 px) → 매트 m
    image_size: tuple[int, int]      # 기준 프레임 크기
    undistorted: bool                # True면 렌즈 보정 값이 함께 있어야 해요
    marker_ids: list[int]
    rms_m: float                     # 마커 꼭짓점 맞춤 오차 (m)
    max_err_m: float
    loo_rms_m: float | None          # 마커 하나씩 빼고 맞춘 뒤 그 마커의 오차 (교차 확인 · 마커 3개 이상)
    w_sign: float                    # 바닥 앞쪽 점의 동차 좌표 부호 (수평선 위 점 걸러내기)
    k: float
    mat_size_m: tuple[float, float]
    source: str = "markers"          # markers | file
    created: str = ""
    pose: CameraPose | None = None
    lens: str = ""                   # 렌즈 보정 파일 메모

    def to_dict(self) -> dict[str, Any]:
        return {"H": [[float(v) for v in row] for row in self.H], "image_size": list(self.image_size),
                "undistorted": self.undistorted, "marker_ids": self.marker_ids, "rms_m": round(self.rms_m, 5),
                "max_err_m": round(self.max_err_m, 5),
                "loo_rms_m": None if self.loo_rms_m is None else round(self.loo_rms_m, 5),
                "w_sign": self.w_sign, "k": self.k, "mat_size_m": list(self.mat_size_m), "created": self.created,
                "pose": self.pose.to_dict() if self.pose else None, "lens": self.lens,
                "note": "pi/vision/floor.py 바닥 보정 · 고정 스탠드 대비 (vision.md 4장 ③)"}

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return p

    @classmethod
    def load(cls, path: str | Path) -> "FloorCalibration":
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(np.asarray(d["H"], np.float64).reshape(3, 3), (int(d["image_size"][0]), int(d["image_size"][1])),
                   bool(d["undistorted"]), [int(i) for i in d.get("marker_ids", [])], float(d.get("rms_m", 0.0)),
                   float(d.get("max_err_m", 0.0)), d.get("loo_rms_m"), float(d.get("w_sign", 1.0)), float(d["k"]),
                   (float(d["mat_size_m"][0]), float(d["mat_size_m"][1])), "file", d.get("created", ""),
                   CameraPose.from_dict(d["pose"]) if d.get("pose") else None, d.get("lens", ""))


def _apply_h(H: np.ndarray, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """동차 변환 · pts [N, 2] → (변환 [N, 2], w [N])."""
    p = np.asarray(pts, np.float64).reshape(-1, 2)
    q = p @ H[:, :2].T + H[:, 2]  # [N, 3]
    w = q[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        out = q[:, :2] / w[:, None]
    return out, w


def _fit_h(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """src px [N, 2] → dst m [N, 2] 호모그래피 · 8점 이상이면 RANSAC(3 cm) 뒤 LM 정리."""
    if len(src) >= 8:
        H, _mask = cv2.findHomography(src, dst, cv2.RANSAC, 0.03, maxIters=2000, confidence=0.999)
    else:
        H, _mask = cv2.findHomography(src, dst, 0)
    if H is None or not np.all(np.isfinite(H)) or abs(np.linalg.det(H)) < 1e-18:
        raise FloorError("호모그래피를 구할 수 없어요 (마커가 한 줄로 늘어섰거나 너무 작음)")
    return H / H[2, 2] if abs(H[2, 2]) > 1e-12 else H


def estimate_pose(obj_m: np.ndarray, img_px: np.ndarray, intr: Intrinsics,
                  mat_size_m: tuple[float, float]) -> CameraPose | None:
    """마커 꼭짓점(매트 m [N, 2] · 왜곡된 px [N, 2]) → 카메라 자세 (평면 PnP · IPPE)."""
    obj3 = np.concatenate([np.asarray(obj_m, np.float64), np.zeros((len(obj_m), 1))], 1)  # [N, 3]
    try:
        ok, rvec, tvec = cv2.solvePnP(obj3, np.asarray(img_px, np.float64), intr.K, intr.dist,
                                      flags=cv2.SOLVEPNP_IPPE)
    except cv2.error:
        return None
    if not ok:
        return None
    R, _ = cv2.Rodrigues(rvec)
    C = (-R.T @ tvec).ravel()            # 카메라 위치 (매트 좌표 · z 아래)
    axis = R.T @ np.array([0.0, 0.0, 1.0])  # 광축 방향
    tilt = math.degrees(math.asin(float(np.clip(axis[2], -1.0, 1.0))))
    yaw = math.degrees(math.atan2(float(axis[0]), float(-axis[1])))
    return CameraPose(rvec.ravel(), tvec.ravel(), float(-C[2]), tilt, yaw,
                      float(C[1] - mat_size_m[1]), float(C[0] - mat_size_m[0] / 2.0))


def solve_floor(detected: dict[int, np.ndarray], layout: MatLayout, intr: Intrinsics | None,
                image_size: tuple[int, int], min_markers: int = 2, max_rms_m: float = 0.05) -> FloorCalibration:
    """감지된 마커 → 바닥 보정 · 실패하면 FloorError (이유 포함)."""
    use = [m for m in layout.markers if m.id in detected]
    if len(use) < min_markers:
        seen = sorted(detected)
        raise FloorError(f"매트 마커 {len(use)}개만 보여요 (필요 {min_markers}개 · 설정 ID {list(layout.ids)} · "
                         f"화면의 ID {seen})")
    img = np.concatenate([detected[m.id] for m in use])   # [4M, 2] 왜곡된 px
    obj = np.concatenate([m.corners_m() for m in use])    # [4M, 2] m
    ints = intr.scaled(image_size) if intr is not None else None
    und = ints.undistort_px(img) if ints is not None else img
    H = _fit_h(und, obj)
    proj, w = _apply_h(H, und)
    err = np.linalg.norm(proj - obj, axis=1)              # [4M]
    rms = float(np.sqrt(np.mean(err ** 2)))
    if not np.isfinite(rms) or rms > max_rms_m:
        raise FloorError(f"마커 위치가 설정과 맞지 않아요 (맞춤 오차 {rms * 100:.1f} cm) · "
                         "마커 ID · 크기 · 방향(위쪽 = 매트 뒤) · k를 확인하세요")
    loo: float | None = None
    if len(use) >= 3:
        errs: list[np.ndarray] = []
        for i in range(len(use)):
            keep = np.r_[0:4 * i, 4 * (i + 1):len(und)]
            try:
                Hi = _fit_h(und[keep], obj[keep])
            except FloorError:
                continue
            pi, _ = _apply_h(Hi, und[4 * i:4 * i + 4])
            errs.append(np.linalg.norm(pi - obj[4 * i:4 * i + 4], axis=1))
        if errs:
            e = np.concatenate(errs)
            loo = float(np.sqrt(np.mean(e ** 2)))
    pose = estimate_pose(obj, img, ints, layout.size_m) if ints is not None else None
    lens = str(intr.meta.get("lens_note", "")) if intr is not None else ""
    return FloorCalibration(H, (int(image_size[0]), int(image_size[1])), ints is not None, [m.id for m in use], rms,
                            float(err.max()), loo, 1.0 if float(np.mean(w)) >= 0 else -1.0, layout.k, layout.size_m,
                            "markers", time.strftime("%Y-%m-%dT%H:%M:%S"), pose, lens)


# ---------------------------------------------------------------- 변환기
class FloorMapper:
    """프레임 px ↔ 매트 m (렌즈 보정 + 호모그래피 · 프레임 크기가 달라도 비율로 맞춤)."""

    def __init__(self, cal: FloorCalibration, intr: Intrinsics | None) -> None:
        if cal.undistorted and intr is None:
            raise ValueError("이 바닥 보정은 렌즈 보정 값과 함께 만들었어요 → camera.intrinsics를 지정하세요")
        self.cal = cal
        self.intr = intr.scaled(cal.image_size) if (intr is not None and cal.undistorted) else None
        self.Hinv = np.linalg.inv(cal.H)
        self.w_sign_inv = float(np.sign(np.mean(_apply_h(self.Hinv, np.array(
            [[cal.mat_size_m[0] / 2, cal.mat_size_m[1] / 2]]))[1])) or 1.0)

    def _scale(self, frame_size: tuple[int, int]) -> tuple[float, float]:
        return self.cal.image_size[0] / frame_size[0], self.cal.image_size[1] / frame_size[1]

    def image_to_mat(self, px: np.ndarray, frame_size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
        """프레임 px [N, 2] → (매트 m [N, 2], 유효 [N] bool · 수평선 위의 점은 False)."""
        p = np.asarray(px, np.float64).reshape(-1, 2)
        if len(p) == 0:
            return np.zeros((0, 2)), np.zeros(0, bool)
        sx, sy = self._scale(frame_size)
        b = p * [sx, sy]
        if self.intr is not None:
            b = self.intr.undistort_px(b)
        xy, w = _apply_h(self.cal.H, b)
        valid = (w * self.cal.w_sign > 1e-12) & np.all(np.isfinite(xy), axis=1)
        return xy, valid

    def mat_to_image(self, xy: np.ndarray, frame_size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
        """매트 m [N, 2] → (프레임 px [N, 2], 유효 [N] bool · 카메라 뒤쪽은 False)."""
        q = np.asarray(xy, np.float64).reshape(-1, 2)
        if len(q) == 0:
            return np.zeros((0, 2)), np.zeros(0, bool)
        b, w = _apply_h(self.Hinv, q)
        valid = (w * self.w_sign_inv > 1e-12) & np.all(np.isfinite(b), axis=1)
        if self.intr is not None:
            b = np.where(valid[:, None], b, 0.0)
            b = self.intr.distort_px(b)
        sx, sy = self._scale(frame_size)
        return b / [sx, sy], valid

    def expected_height_px(self, xy_m: np.ndarray, height_m: float, frame_size: tuple[int, int]) -> np.ndarray:
        """매트 위 (x, y)에 선 키 height_m 사람의 화면 세로 길이 px [N] · 자세를 모르면 NaN."""
        p = np.asarray(xy_m, np.float64).reshape(-1, 2)
        pose = self.cal.pose
        if pose is None or self.intr is None or len(p) == 0:
            return np.full(len(p), np.nan)
        foot = np.concatenate([p, np.zeros((len(p), 1))], 1)
        head = np.concatenate([p, np.full((len(p), 1), -height_m)], 1)  # z는 아래가 + → 머리는 −
        pts = np.concatenate([foot, head]).reshape(-1, 1, 3)
        img, _ = cv2.projectPoints(pts, pose.rvec, pose.tvec, self.intr.K, self.intr.dist)
        img = img.reshape(-1, 2)
        n = len(p)
        _, sy = self._scale(frame_size)
        return np.abs(img[:n, 1] - img[n:, 1]) / sy


def report_lines(cal: FloorCalibration, detected: dict[int, np.ndarray] | None = None,
                 layout: MatLayout | None = None) -> list[str]:
    """사람이 읽는 바닥 보정 요약."""
    lines = [f"바닥 보정: 마커 {len(cal.marker_ids)}개 {cal.marker_ids} · 맞춤 오차 RMS {cal.rms_m * 100:.2f} cm "
             f"(최대 {cal.max_err_m * 100:.2f} cm)"
             + (f" · 하나씩 빼고 확인 RMS {cal.loo_rms_m * 100:.2f} cm" if cal.loo_rms_m is not None else "")
             + (" · 렌즈 보정 적용" if cal.undistorted else " · ⚠ 렌즈 보정 없이 (오차가 커질 수 있음)")]
    if detected and layout:
        for m in layout.markers:
            if m.id in detected:
                c = detected[m.id]
                side = float(np.mean(np.linalg.norm(c - np.roll(c, -1, axis=0), axis=1)))
                lines.append(f"  ID {m.id} ({m.corner}) 보임 · 한 변 약 {side:.0f} px")
            else:
                lines.append(f"  ID {m.id} ({m.corner}) 안 보임")
    if cal.pose is not None:
        p = cal.pose
        lines.append(f"카메라 (마커로 계산): 높이 {p.height_m:.2f} m · 기울기 {p.tilt_deg:.1f}° · "
                     f"매트 앞 끝까지 {p.stand_back_m:.2f} m · 옆 {p.lateral_m:+.2f} m · 방향 {p.yaw_deg:+.1f}° "
                     "→ rig-plan.py 표와 비교")
    return lines


# ---------------------------------------------------------------- CLI
def _read_image(path: str) -> np.ndarray:
    buf = np.fromfile(path, np.uint8)  # 윈도우 한글 경로 대비
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit(f"그림을 읽을 수 없어요: {path}")
    return img


def _load_intr(cfg: VisionConfig, override: str | None) -> Intrinsics | None:
    p = Path(override) if override else cfg.resolve(cfg.camera.intrinsics)
    if p is None:
        return None
    if not p.is_file():
        print(f"⚠ 렌즈 보정 파일이 없어요: {p} → 렌즈 보정 없이 진행", file=sys.stderr)
        return None
    return Intrinsics.load(p)


def _parse_px(s: str) -> tuple[float, float]:
    a, b = s.split(",")
    return float(a), float(b)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vision.floor", description="바닥 보정 (매트 마커 → 호모그래피) · 좌표 확인")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("detect", help="그림에서 매트 마커를 찾아 바닥 보정 · 결과 저장")
    d.add_argument("image")
    d.add_argument("--save", help="바닥 보정 JSON 저장 경로 (고정 스탠드 대비)")
    d.add_argument("--overlay", help="확인용 그림 저장 (매트 · 구역 · 마커 표시)")
    m = sub.add_parser("map", help="프레임 px → 매트 m · 모형 cm · 구역")
    m.add_argument("--floor", required=True)
    m.add_argument("--px", action="append", required=True, help="u,v (여러 번 가능)")
    m.add_argument("--frame-size", help="w,h (기본: 바닥 보정의 프레임 크기)")
    k = sub.add_parser("pick", help="그림을 클릭해서 좌표 보기 (창이 필요 · q로 끝)")
    k.add_argument("image")
    k.add_argument("--floor", help="없으면 그림에서 마커를 찾아요")
    for s in (d, m, k):
        s.add_argument("--config", help="config.json (없으면 기본값)")
        s.add_argument("--intrinsics", help="렌즈 보정 JSON (config보다 우선)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    cfg = load_config(a.config)
    layout = layout_from_config(cfg.mat)
    zones = zones_from_config(cfg.zones)
    intr = _load_intr(cfg, a.intrinsics)

    if a.cmd == "detect":
        img = _read_image(a.image)
        h, w = img.shape[:2]
        det = aruco.detect_markers(img, aruco.make_detector(layout.dictionary))
        try:
            cal = solve_floor(det, layout, intr, (w, h), cfg.mat.min_markers)
        except FloorError as e:
            print(f"✗ {e}")
            return 2
        for line in report_lines(cal, det, layout):
            print(line)
        if a.save:
            print(f"저장: {cal.save(a.save)}")
        if a.overlay:
            from . import overlay
            out = overlay.draw_floor(img.copy(), FloorMapper(cal, intr), layout, zones, det)
            ok, buf = cv2.imencode(Path(a.overlay).suffix or ".jpg", out)
            if ok:
                Path(a.overlay).parent.mkdir(parents=True, exist_ok=True)
                buf.tofile(a.overlay)
                print(f"확인 그림: {a.overlay}")
        return 0

    if a.cmd == "map":
        cal = FloorCalibration.load(a.floor)
        mapper = FloorMapper(cal, intr)
        fs = _parse_px(a.frame_size) if a.frame_size else cal.image_size
        fs_i = (int(fs[0]), int(fs[1]))
        pts = np.array([_parse_px(s) for s in a.px])
        xy, valid = mapper.image_to_mat(pts, fs_i)
        for (u, v), (x, y), ok in zip(pts, xy, valid):
            if not ok:
                print(f"px ({u:.1f}, {v:.1f}) → 바닥에 닿지 않음 (수평선 위)")
                continue
            px_, py_ = mat_to_plan(np.array([[x, y]]), cal.k)[0]
            print(f"px ({u:.1f}, {v:.1f}) → 매트 ({x:.3f}, {y:.3f}) m → 모형 ({px_:.1f}, {py_:.1f}) cm → "
                  f"{classify(px_, py_, zones)}")
        return 0

    # pick (GUI · 노트북에서 확인 필요)
    img = _read_image(a.image)
    h, w = img.shape[:2]
    if a.floor:
        cal = FloorCalibration.load(a.floor)
        det: dict[int, np.ndarray] = {}
    else:
        det = aruco.detect_markers(img, aruco.make_detector(layout.dictionary))
        cal = solve_floor(det, layout, intr, (w, h), cfg.mat.min_markers)
    mapper = FloorMapper(cal, intr)
    from . import overlay
    base = overlay.draw_floor(img.copy(), mapper, layout, zones, det)
    scale = min(1.0, 1280.0 / w)
    view = cv2.resize(base, None, fx=scale, fy=scale) if scale < 1 else base.copy()

    def on_click(event: int, x: int, y: int, _flags: int, _param: Any) -> None:
        if event != cv2.EVENT_LBUTTONDOWN:
            return
        u, v = x / scale, y / scale
        xy, ok = mapper.image_to_mat(np.array([[u, v]]), (w, h))
        if not ok[0]:
            print(f"px ({u:.0f}, {v:.0f}) → 바닥 밖")
            return
        pc = mat_to_plan(xy, cal.k)[0]
        zone = classify(pc[0], pc[1], zones)
        print(f"px ({u:.0f}, {v:.0f}) → 매트 ({xy[0, 0]:.3f}, {xy[0, 1]:.3f}) m → 모형 ({pc[0]:.1f}, {pc[1]:.1f}) cm → {zone}")
        cv2.circle(view, (x, y), 4, (0, 0, 255), -1)
        cv2.putText(view, f"{xy[0, 0]:.2f},{xy[0, 1]:.2f} {zone}", (x + 6, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 0, 255), 1, cv2.LINE_AA)

    cv2.namedWindow("floor pick")
    cv2.setMouseCallback("floor pick", on_click)
    while True:
        cv2.imshow("floor pick", view)
        if (cv2.waitKey(30) & 0xFF) in (ord("q"), 27):
            break
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
