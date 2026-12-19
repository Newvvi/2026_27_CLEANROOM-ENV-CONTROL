"""프레임 가져오기 — picamera2 · 영상 파일 · 웹캠 번호 · 사진 폴더 (모두 BGR uint8 [H, W, 3]).

Frame.t는 추적용 타임라인(초): 실시간 소스는 단조 시계, 파일은 영상 속 시각 → 빨리 돌려도 속도 계산이 맞음.
Frame.t_capture는 지연 측정용(time.monotonic 기준 촬영 시각) · picamera2는 센서 시각으로 보정해요.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".bmp")


@dataclass
class Frame:
    image: np.ndarray   # BGR uint8 [H, W, 3]
    index: int
    t: float            # 타임라인 s (추적 dt)
    t_capture: float    # time.monotonic() 기준 촬영 시각 (지연 측정)
    wall: float         # time.time() (메시지 ts)


class FrameSource(Protocol):
    name: str
    live: bool

    def read(self) -> Frame | None: ...
    def close(self) -> None: ...


def _rotate(img: np.ndarray, rot180: bool) -> np.ndarray:
    return cv2.rotate(img, cv2.ROTATE_180) if rot180 else img


class Picamera2Source:
    """HQ 카메라 (IMX477) · 전체 화각 센서 모드 고정 · RGB888(메모리 순서 BGR = OpenCV 그대로).

    ⚠ 하드웨어 없이 작성 · 토요일 이후 확인 필요 (picamera2는 apt의 python3-picamera2 · venv는 --system-site-packages)
    """
    live = True

    def __init__(self, size: tuple[int, int], sensor_size: tuple[int, int] | None, fps: float,
                 rotate_180: bool = False) -> None:
        from picamera2 import Picamera2  # type: ignore[import-not-found]

        self.name = "picamera2"
        self.cam = Picamera2()
        try:
            self._start(size, sensor_size, fps, rotate_180)
        except BaseException:
            self.cam.close()  # 설정 · 시작에 실패해도 카메라를 놓아 줌 (다음 실행이 "busy"로 막히지 않게)
            raise
        self.index = 0
        self.t0 = time.monotonic()

    def _start(self, size: tuple[int, int], sensor_size: tuple[int, int] | None, fps: float,
               rotate_180: bool) -> None:
        kwargs: dict = {"main": {"size": tuple(size), "format": "RGB888"},
                        "controls": {"FrameRate": float(fps)}, "buffer_count": 4}
        try:
            from libcamera import Transform  # type: ignore[import-not-found]
            if rotate_180:
                kwargs["transform"] = Transform(hflip=1, vflip=1)
        except ImportError:
            pass
        try:
            config = self.cam.create_video_configuration(sensor={"output_size": tuple(sensor_size)}, **kwargs) \
                if sensor_size else self.cam.create_video_configuration(**kwargs)
        except TypeError:  # 옛 picamera2: sensor 인자 없음 → raw 크기로 센서 모드 고르기
            config = self.cam.create_video_configuration(raw={"size": tuple(sensor_size)}, **kwargs) \
                if sensor_size else self.cam.create_video_configuration(**kwargs)
        self.cam.configure(config)
        self.cam.start()

    def read(self) -> Frame | None:
        req = self.cam.capture_request()
        try:
            img = req.make_array("main")
            md = req.get_metadata()
        finally:
            req.release()
        now = time.monotonic()
        age = 0.0
        ts_ns = md.get("SensorTimestamp") if isinstance(md, dict) else None
        if ts_ns and hasattr(time, "CLOCK_BOOTTIME"):
            age = max(0.0, (time.clock_gettime_ns(time.CLOCK_BOOTTIME) - int(ts_ns)) / 1e9)  # type: ignore[attr-defined]
            if age > 2.0:  # 시계 기준이 다르면 무시
                age = 0.0
        if img.ndim == 3 and img.shape[2] == 4:
            img = img[:, :, :3]
        f = Frame(np.ascontiguousarray(img), self.index, now - self.t0, now - age, time.time() - age)
        self.index += 1
        return f

    def close(self) -> None:
        try:
            self.cam.stop()
        finally:
            self.cam.close()


class VideoSource:
    """영상 파일 또는 웹캠 번호 (cv2.VideoCapture) · pace=True면 파일을 원래 속도로 재생."""

    def __init__(self, spec: str | int, size: tuple[int, int] | None = None, pace: bool = False,
                 rotate_180: bool = False) -> None:
        self.live = isinstance(spec, int)
        self.name = f"webcam {spec}" if self.live else Path(str(spec)).name
        self.cap = cv2.VideoCapture(spec)
        if not self.cap.isOpened():
            raise RuntimeError(f"열 수 없어요: {spec}")
        if self.live and size:
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
        self.fps = float(self.cap.get(cv2.CAP_PROP_FPS) or 0.0) or 10.0
        self.pace = pace and not self.live
        self.rot = rotate_180
        self.index = 0
        self.t0 = time.monotonic()

    def read(self) -> Frame | None:
        ok, img = self.cap.read()
        if not ok or img is None:
            return None
        now = time.monotonic()
        if self.live:
            t = now - self.t0
        else:
            t = self.index / self.fps
            if self.pace:
                wait = self.t0 + t - now
                if wait > 0:
                    time.sleep(wait)
                    now = time.monotonic()
        f = Frame(_rotate(img, self.rot), self.index, t, now, time.time())
        self.index += 1
        return f

    def close(self) -> None:
        self.cap.release()


class FolderSource:
    """사진 폴더 (이름순) · fps 간격의 타임라인."""
    live = False

    def __init__(self, folder: str | Path, fps: float = 5.0, rotate_180: bool = False) -> None:
        self.files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in IMAGE_EXT)
        if not self.files:
            raise RuntimeError(f"사진이 없어요: {folder}")
        self.name = Path(folder).name
        self.fps = fps
        self.rot = rotate_180
        self.index = 0

    def read(self) -> Frame | None:
        while self.index < len(self.files):
            p = self.files[self.index]
            img = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
            i = self.index
            self.index += 1
            if img is None:
                continue
            now = time.monotonic()
            return Frame(_rotate(img, self.rot), i, i / self.fps, now, time.time())
        return None

    def close(self) -> None:
        pass


def open_source(spec: str, size: tuple[int, int], sensor_size: tuple[int, int] | None, fps: float,
                rotate_180: bool = False, pace: bool = False) -> FrameSource:
    """"picamera2" · 숫자(웹캠) · 폴더 · 영상 파일."""
    if spec == "picamera2":
        return Picamera2Source(size, sensor_size, fps, rotate_180)
    if spec.isdigit():
        return VideoSource(int(spec), size, False, rotate_180)
    p = Path(spec)
    if p.is_dir():
        return FolderSource(p, fps, rotate_180)
    if p.is_file():
        return VideoSource(str(p), None, pace, rotate_180)
    raise FileNotFoundError(f"소스를 찾을 수 없어요: {spec} (picamera2 · 웹캠 번호 · 사진 폴더 · 영상 파일)")
