"""ArUco · ChArUco 공통 도구 — 마커 사전 · 감지기 · 보정판(ChArUco) 규격.

- OpenCV ≥ 4.8 의 새 API(ArucoDetector · CharucoDetector)만 써요 (5.x에서도 확인).
  apt의 python3-opencv 4.6은 옛 API라 안 돼요 → requirements-vision.txt의 pip 버전을 쓰세요.
- 보정판은 행 수가 홀수(5×7 · 7×9)라 OpenCV 4.6 이전의 "legacy" 무늬와도 같아요.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

DICTIONARY_NAMES: tuple[str, ...] = (
    "DICT_4X4_50", "DICT_4X4_100", "DICT_4X4_250", "DICT_5X5_50", "DICT_5X5_100",
    "DICT_6X6_50", "DICT_6X6_100", "DICT_APRILTAG_36h11",
)


def get_dictionary(name: str) -> cv2.aruco.Dictionary:
    """"DICT_4X4_50" → 사전 객체."""
    if not hasattr(cv2.aruco, name):
        raise ValueError(f"모르는 ArUco 사전: {name} (예: {', '.join(DICTIONARY_NAMES[:4])})")
    return cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, name))


def detector_parameters(subpix: bool = True) -> cv2.aruco.DetectorParameters:
    """바닥 마커용 감지 설정 · 꼭짓점 서브픽셀 보정(호모그래피 정확도)."""
    p = cv2.aruco.DetectorParameters()
    if subpix:
        p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        p.cornerRefinementWinSize = 5
        p.cornerRefinementMaxIterations = 50
        p.cornerRefinementMinAccuracy = 0.01
    return p


def make_detector(dictionary_name: str, subpix: bool = True) -> cv2.aruco.ArucoDetector:
    return cv2.aruco.ArucoDetector(get_dictionary(dictionary_name), detector_parameters(subpix))


def to_gray(image: np.ndarray) -> np.ndarray:
    """BGR [H, W, 3] 또는 회색 [H, W] → 회색 uint8 [H, W]."""
    if image.ndim == 2:
        return image
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def detect_markers(image: np.ndarray, detector: cv2.aruco.ArucoDetector) -> dict[int, np.ndarray]:
    """마커 감지 → {ID: 꼭짓점 [4, 2] float64 (마커 그림의 왼쪽 위부터 시계 방향)}.

    같은 ID가 두 번 보이면 더 큰 쪽을 써요 (예비 A4 마커가 화면에 같이 있을 때).
    """
    corners, ids, _rejected = detector.detectMarkers(to_gray(image))
    out: dict[int, np.ndarray] = {}
    if ids is None:
        return out
    for c, i in zip(corners, ids.ravel()):
        pts = np.asarray(c, np.float64).reshape(4, 2)  # [4, 2]
        mid = int(i)
        if mid in out and polygon_area(out[mid]) >= polygon_area(pts):
            continue
        out[mid] = pts
    return out


def polygon_area(pts: np.ndarray) -> float:
    """다각형 넓이 (px²) · pts [N, 2]."""
    x, y = pts[:, 0], pts[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2.0)


def marker_cells(dictionary_name: str, marker_id: int) -> np.ndarray:
    """마커 무늬 → 칸 배열 uint8 [n+2, n+2] (0 검정 · 255 흰색 · 테두리 1칸 포함).

    배열의 0행이 마커의 위쪽이에요 (감지 꼭짓점 순서의 기준).
    """
    d = get_dictionary(dictionary_name)
    n = int(d.markerSize) + 2
    if not 0 <= marker_id < len(d.bytesList):
        raise ValueError(f"{dictionary_name}에는 ID 0~{len(d.bytesList) - 1}만 있어요 (받은 값 {marker_id})")
    cells = cv2.aruco.generateImageMarker(d, marker_id, n, borderBits=1)  # [n, n] 1 px = 1칸
    return np.where(cells > 127, 255, 0).astype(np.uint8)


# ---------------------------------------------------------------- ChArUco 보정판
@dataclass(frozen=True)
class BoardSpec:
    """ChArUco 보정판 규격 (인쇄 · 보정이 같은 값을 써야 해요)."""
    name: str
    page_mm: tuple[float, float]     # 종이 (가로, 세로) mm · 세로 방향
    squares: tuple[int, int]         # (가로 칸, 세로 칸)
    square_mm: float
    marker_mm: float
    dictionary: str = "DICT_4X4_50"

    @property
    def board_mm(self) -> tuple[float, float]:
        return self.squares[0] * self.square_mm, self.squares[1] * self.square_mm

    @property
    def n_markers(self) -> int:
        return self.squares[0] * self.squares[1] // 2

    @property
    def n_corners(self) -> int:
        return (self.squares[0] - 1) * (self.squares[1] - 1)

    def scaled(self, square_mm: float | None = None, marker_mm: float | None = None) -> "BoardSpec":
        """인쇄 뒤 실측한 칸 크기로 바꾼 규격 (마커는 같은 비율로 · 따로 주면 그 값)."""
        if square_mm is None and marker_mm is None:
            return self
        sq = square_mm if square_mm is not None else self.square_mm
        mk = marker_mm if marker_mm is not None else self.marker_mm * sq / self.square_mm
        return BoardSpec(self.name, self.page_mm, self.squares, sq, mk, self.dictionary)

    def to_dict(self) -> dict[str, object]:
        return {"name": self.name, "squares": list(self.squares), "square_mm": round(self.square_mm, 3),
                "marker_mm": round(self.marker_mm, 3), "dictionary": self.dictionary,
                "page_mm": list(self.page_mm)}


# 6mm 렌즈 · f/4에서 1~2 m 거리로 들고 찍는 것을 기준으로 고른 크기 (마커 한 칸이 5 px 이상 · 계산값)
BOARD_PRESETS: dict[str, BoardSpec] = {
    "a4": BoardSpec("a4", (210.0, 297.0), (5, 7), 33.0, 24.0),   # 마커 칸 4 mm
    "a3": BoardSpec("a3", (297.0, 420.0), (7, 9), 38.0, 28.0),
}


def make_board(spec: BoardSpec) -> cv2.aruco.CharucoBoard:
    """규격 → OpenCV 보정판 (길이 단위 m)."""
    board = cv2.aruco.CharucoBoard(spec.squares, spec.square_mm / 1000.0, spec.marker_mm / 1000.0,
                                   get_dictionary(spec.dictionary))
    board.setLegacyPattern(False)
    return board


def board_image(spec: BoardSpec, px_per_mm: float) -> np.ndarray:
    """보정판 그림 uint8 [H, W] (OpenCV가 그린 그대로 → 감지기와 무늬가 항상 같음)."""
    w = int(round(spec.board_mm[0] * px_per_mm))
    h = int(round(spec.board_mm[1] * px_per_mm))
    return make_board(spec).generateImage((w, h), marginSize=0, borderBits=1)


def make_charuco_detector(spec: BoardSpec) -> cv2.aruco.CharucoDetector:
    board = make_board(spec)
    params = cv2.aruco.DetectorParameters()
    cp = cv2.aruco.CharucoParameters()
    return cv2.aruco.CharucoDetector(board, cp, params)


def detect_charuco(image: np.ndarray, detector: cv2.aruco.CharucoDetector
                   ) -> tuple[np.ndarray, np.ndarray]:
    """보정판 안쪽 꼭짓점 → (꼭짓점 [N, 2] float32, ID [N] int32) · 못 찾으면 N = 0."""
    ch_corners, ch_ids, _mk_corners, _mk_ids = detector.detectBoard(to_gray(image))
    if ch_ids is None or ch_corners is None or len(ch_ids) == 0:
        return np.zeros((0, 2), np.float32), np.zeros(0, np.int32)
    return np.asarray(ch_corners, np.float32).reshape(-1, 2), np.asarray(ch_ids, np.int32).ravel()
