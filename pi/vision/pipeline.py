"""비전 파이프라인 — 프레임 → 사람 감지 → 발 위치 → 바닥(매트 m) → 구역 → 추적 → MQTT.

실행 예 (pi/ 폴더에서)
  python -m vision.pipeline --config vision/config.json                                  # 파이 카메라 → 브로커
  python -m vision.pipeline --config vision/config.json --source 0 --dry-run --show       # 노트북 웹캠 · 화면 출력
  python -m vision.pipeline --config vision/config.json --source clip.mp4 --dry-run \\
      --log-csv out/track.csv --stats-out out/stats.json                                   # 녹화 영상 → 평가용 기록

바닥 보정
  auto  — 켤 때 매트 마커로 풀고 redetect_s마다 다시 (사람이 마커를 가리면 이전 값 유지) · 실패하면 floor_file
          · floor_file이 없거나 깨져도 멈추지 않고 "바닥 없음"(vision_lost no_floor)으로 계속
  fixed — floor_file만 (고정 스탠드 · 마커 없음) · --save-floor로 auto에서 얻은 값을 저장해 두면 돼요
          · redetect_s마다 마커를 세기만 해서 vision/status markers에 보냄 · 마커로 푼 바닥이 저장값과
            10 cm 넘게 다르면 경고 (스탠드가 움직였나요?)
걸러내기: 상자 아래가 화면 아래 끝에 닿음(발이 잘림 edge) · 수평선 위(horizon) · 매트 + margin 밖(outside)
          · 그 자리 사람 키(1.0 ~ 2.1 m)로 예상한 화면 높이와 너무 다름(size · 렌즈 보정이 있을 때만)
지연 = 촬영 시각(picamera2는 센서 시각) → 이 프레임 처리 끝 · FPS = 처리한 프레임 ÷ 걸린 시간
보내는 간격 (persons_hz · status_hz): 실시간 소스는 단조 시계 · 영상 파일 · 사진 폴더는 영상 속 시각(frame.t) 기준
  → 녹화 영상을 최대 속도로 돌려도 영상 1초마다 persons 5번 · status 1번 (dry-run 기록이 비지 않음)
--log-csv 기록 (evaluate.py) · kind = frame(프레임마다 1줄 · n_det · n_used · latency_ms · floor_ok · markers)
  · meas(걸러낸 뒤 감지 · 추적 전) · track(추적 결과)

⚠ picamera2 · MQTT 브로커 · 실제 매트로는 하드웨어 없이 작성 · 토요일 이후 확인 필요
⚠ --save-debug 영상에는 사람이 나와요 → 저장소에 올리지 않음 (파트/통합관제/카메라_사람감지.md 7장 · 개인정보)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence, TextIO

import cv2
import numpy as np

from .aruco import detect_markers, make_detector
from .config import FilterConfig, VisionConfig, load_config
from .detector import Detection, PersonDetector, load_detector
from .floor import (FloorCalibration, FloorError, FloorMapper, Intrinsics, Zone, classify, layout_from_config,
                    solve_floor, zones_from_config)
from .overlay import BoxInfo, draw_boxes, draw_floor, draw_tracks, hud, paste, plan_view
from .publish import Publisher, make_publisher
from .source import Frame, FrameSource, open_source
from .stream import FrameStream, boxes_of
from .track import Measurement, PersonState, Tracker

Log = Callable[[str], None]


def _err(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def load_intrinsics(cfg: VisionConfig, override: str | None = None, log: Log = _err) -> Intrinsics | None:
    """camera.intrinsics (설정 폴더 기준) 또는 --intrinsics · 비우면 렌즈 보정 없이.

    설정에 적은 파일이 아직 없으면 (calibrate 전) 경고만 하고 렌즈 보정 없이 (floor.py CLI와 같음) ·
    --intrinsics로 직접 준 파일이 없으면 오류.
    """
    if override is not None:
        return Intrinsics.load(override) if override else None
    p = cfg.resolve(cfg.camera.intrinsics) if cfg.camera.intrinsics else None
    if p is None:
        return None
    if not p.is_file():
        log(f"⚠ 렌즈 보정 파일이 없어요: {p} → 렌즈 보정 없이 (위치 오차가 커질 수 있음 · python -m vision.calibrate)")
        return None
    return Intrinsics.load(p)


# ---------------------------------------------------------------- 바닥 보정 관리
def floor_shift_m(a: FloorMapper, b: FloorMapper, size_m: tuple[float, float]) -> float:
    """두 바닥 보정이 매트 네 모서리 · 가운데를 얼마나 다르게 보는지 (최대 m)."""
    w, h = size_m
    pts = np.array([[0, 0], [w, 0], [w, h], [0, h], [w / 2, h / 2]], np.float64)  # [5, 2]
    px, ok1 = a.mat_to_image(pts, a.cal.image_size)
    back, ok2 = b.image_to_mat(px, a.cal.image_size)
    good = ok1 & ok2
    if not good.any():
        return math.inf
    return float(np.max(np.linalg.norm(back[good] - pts[good], axis=1)))


class FloorState:
    """auto: 마커로 풀기 · 다시 찾기 · 실패하면 floor_file / fixed: floor_file만."""

    def __init__(self, cfg: VisionConfig, intr: Intrinsics | None, mode: str, log: Log = _err) -> None:
        if mode not in ("auto", "fixed"):
            raise ValueError("floor 모드는 auto 또는 fixed")
        self.cfg, self.intr, self.mode, self.log = cfg, intr, mode, log
        self.layout = layout_from_config(cfg.mat)
        self.aruco = make_detector(cfg.mat.dictionary)
        self.cal: FloorCalibration | None = None
        self.mapper: FloorMapper | None = None
        self.detected: dict[int, np.ndarray] = {}   # 마지막 확인 때 보인 매트 마커 {id: [4, 2] px}
        self.markers_seen = 0
        self.last_check = -math.inf
        self.last_error = ""
        self._logged: dict[str, str] = {}
        self.fallback_tried = False
        self.last_shift_m: float | None = None      # 마커로 푼 바닥과 쓰는 바닥의 차이 (m · 확인했을 때만)
        self.drift_warned = False
        self.floor_file = cfg.resolve(cfg.mat.floor_file) if cfg.mat.floor_file else None
        if mode == "fixed" and not self.load_file():
            why = self.last_error or f"파일이 없어요: {self.floor_file}"
            raise FloorError(f"fixed 모드인데 mat.floor_file을 쓸 수 없어요 · {why}")

    @property
    def ok(self) -> bool:
        return self.mapper is not None

    def _use(self, cal: FloorCalibration, mapper: FloorMapper, msg: str | None) -> None:
        if abs(cal.k - self.cfg.mat.k) > 1e-6:
            raise FloorError(f"바닥 보정의 k={cal.k:g} ≠ 설정 mat.k={self.cfg.mat.k:g}")
        self.cal, self.mapper = cal, mapper
        if msg:
            self.log(f"[floor] {msg}")

    def _fail(self, msg: str, kind: str = "markers") -> None:
        """같은 이유는 한 번만 찍어요 (마커 · 파일 이유를 따로 기억)."""
        if msg != self._logged.get(kind):
            self.log(f"[floor] {msg}")
        self._logged[kind] = msg
        self.last_error = msg

    def load_file(self) -> bool:
        """저장된 바닥 보정 → 성공하면 True · 없거나 깨졌으면 이유를 남기고 False (멈추지 않음)."""
        self.fallback_tried = True
        if self.floor_file is None:
            return False
        if not self.floor_file.is_file():
            self._fail(f"저장된 바닥 보정 파일이 없어요: {self.floor_file}", "file")
            return False
        try:
            cal = FloorCalibration.load(self.floor_file)
            self._use(cal, FloorMapper(cal, self.intr),
                      f"저장된 바닥 보정 사용: {self.floor_file.name} (만든 때 {cal.created})")
        except (FloorError, ValueError, OSError, KeyError, TypeError, IndexError, np.linalg.LinAlgError) as e:
            self._fail(f"저장된 바닥 보정을 쓸 수 없어요 ({self.floor_file.name}): {type(e).__name__}: {e} → 바닥 없음", "file")
            return False
        return True

    def check(self, image: np.ndarray, t: float) -> None:
        """마커 찾기 → (auto면) 바닥 보정 갱신. 마커가 줄면(가림) 이전 값 유지 · 크게(10 cm↑) 바뀌면 새 값.

        fixed면 마커 수만 세고, 마커로 풀 수 있으면 저장값과 비교만 해요 (바꾸지 않음).
        어떤 오류도 밖으로 내보내지 않아요 (로그만 · 이전 값 유지).
        """
        self.last_check = t
        try:
            found = detect_markers(image, self.aruco)
        except cv2.error as e:
            self._fail(f"마커 찾기 오류: {e}")
            return
        self.detected = {i: c for i, c in found.items() if i in self.layout.ids}
        self.markers_seen = len(self.detected)
        size = (image.shape[1], image.shape[0])
        if self.mode != "auto":
            self._compare_fixed(found, size)
            return
        try:
            cal = solve_floor(found, self.layout, self.intr, size, self.cfg.mat.min_markers)
            new = FloorMapper(cal, self.intr)
        except (FloorError, ValueError, cv2.error, np.linalg.LinAlgError) as e:
            self._fail(str(e))
            return
        self.last_error = ""
        self._logged.pop("markers", None)
        msg = (f"마커 {len(cal.marker_ids)}개로 바닥 보정 · 맞춤 오차 {cal.rms_m * 100:.1f} cm"
               + (f" · 하나 빼고 {cal.loo_rms_m * 100:.1f} cm" if cal.loo_rms_m is not None else ""))
        if self.mapper is None or self.cal is None:
            self._use(cal, new, msg)
            return
        shift = floor_shift_m(self.mapper, new, self.layout.size_m)
        self.last_shift_m = shift
        if self.cal.source == "file" or len(cal.marker_ids) >= len(self.cal.marker_ids) or shift > 0.10:
            note = f" · 이전과 {shift * 100:.0f} cm 차이 (카메라가 움직였나요?)" if shift > 0.03 else ""
            self._use(cal, new, msg + note if (note or self.cal.source == "file") else None)

    def _compare_fixed(self, found: dict[int, np.ndarray], size: tuple[int, int]) -> None:
        """fixed: 마커로 풀 수 있으면 저장값과 비교 → 10 cm 넘게 다르면 경고 (값은 바꾸지 않음)."""
        if self.mapper is None or self.markers_seen < self.cfg.mat.min_markers:
            return
        try:
            cal = solve_floor(found, self.layout, self.intr, size, self.cfg.mat.min_markers)
            shift = floor_shift_m(self.mapper, FloorMapper(cal, self.intr), self.layout.size_m)
        except (FloorError, ValueError, cv2.error, np.linalg.LinAlgError):
            return  # 비교는 덤 · 못 해도 조용히
        self.last_shift_m = shift
        if shift > 0.10 and not self.drift_warned:
            self.drift_warned = True
            self.log(f"[floor] ⚠ 마커로 푼 바닥이 저장값과 {shift * 100:.0f} cm 달라요 (스탠드가 움직였나요?) · "
                     "fixed 모드라 저장값을 계속 써요 → auto로 바꾸거나 --save-floor로 다시 저장")
        elif shift <= 0.05 and self.drift_warned:
            self.drift_warned = False
            self.log(f"[floor] 마커로 푼 바닥이 다시 저장값과 맞아요 ({shift * 100:.0f} cm)")


# ---------------------------------------------------------------- 감지 → 바닥 측정
def to_measurements(dets: Sequence[Detection], frame_size: tuple[int, int], mapper: FloorMapper,
                    mat_size_m: tuple[float, float], fcfg: FilterConfig, margin_m: float
                    ) -> tuple[list[Measurement], list[str], np.ndarray]:
    """감지 상자 → (측정 목록, 상자별 이유 ["" = 사용], 매트 m [N, 2] · 못 구하면 NaN)."""
    W, H = frame_size
    n = len(dets)
    reasons = [""] * n
    xy = np.full((n, 2), np.nan)
    if n == 0:
        return [], reasons, xy
    foot = np.array([d.foot for d in dets], np.float64)            # [N, 2] 상자 아래 가운데 px
    m, valid = mapper.image_to_mat(foot, frame_size)                # [N, 2] m · [N]
    use_size = fcfg.use_size_filter and mapper.cal.pose is not None and mapper.intr is not None
    if use_size:
        lo = mapper.expected_height_px(m, fcfg.min_height_m, frame_size) * (1.0 - fcfg.size_tolerance)  # [N]
        hi = mapper.expected_height_px(m, fcfg.max_height_m, frame_size) * (1.0 + fcfg.size_tolerance)
    mw, mh = mat_size_m
    out: list[Measurement] = []
    for i, d in enumerate(dets):
        if d.y2 >= H - fcfg.bottom_margin_px:
            reasons[i] = "edge"
            continue
        if not valid[i]:
            reasons[i] = "horizon"
            continue
        x, y = float(m[i, 0]), float(m[i, 1])
        xy[i] = (x, y)
        if x < -margin_m or y < -margin_m or x > mw + margin_m or y > mh + margin_m:
            reasons[i] = "outside"
            continue
        if use_size and np.isfinite(lo[i]) and not (lo[i] <= d.height <= hi[i]):
            reasons[i] = "size"
            continue
        out.append(Measurement(x, y, float(d.score)))
    return out, reasons, xy


# ---------------------------------------------------------------- 기록 · 통계
def _pct(v: Sequence[float], q: float) -> float | None:
    return float(np.percentile(np.asarray(v, np.float64), q)) if len(v) else None


@dataclass
class Stats:
    frames: int = 0
    t_first: float | None = None
    t_last: float = 0.0
    fps_ema: float = 0.0
    latency_ms: list[float] = field(default_factory=list)
    stage_ms: dict[str, list[float]] = field(default_factory=lambda: {k: [] for k in
                                                                       ("marker", "detect", "floor", "track", "video", "draw")})
    detections: int = 0
    used: int = 0
    reasons: dict[str, int] = field(default_factory=dict)
    events: dict[str, int] = field(default_factory=dict)

    def tick(self, now: float) -> float:
        if self.frames and now > self.t_last:
            inst = 1.0 / (now - self.t_last)
            self.fps_ema = inst if self.fps_ema == 0 else 0.8 * self.fps_ema + 0.2 * inst
        if self.t_first is None:
            self.t_first = now
        self.t_last = now
        self.frames += 1
        return self.fps_ema

    def fps(self) -> float | None:
        if self.t_first is None or self.frames < 2 or self.t_last <= self.t_first:
            return None
        return (self.frames - 1) / (self.t_last - self.t_first)

    def summary(self) -> dict[str, Any]:
        def r(v: float | None, n: int = 1) -> float | None:
            return None if v is None else round(v, n)
        return {"frames": self.frames, "fps": r(self.fps(), 2),
                "latency_ms": {"p50": r(_pct(self.latency_ms, 50)), "p90": r(_pct(self.latency_ms, 90)),
                               "max": r(max(self.latency_ms) if self.latency_ms else None)},
                "stage_ms_p50": {k: r(_pct(v, 50), 2) for k, v in self.stage_ms.items() if v},
                "detections": self.detections, "used": self.used, "filtered": dict(sorted(self.reasons.items())),
                "events": dict(sorted(self.events.items()))}


class CsvLog:
    """평가용 기록 (evaluate.py --log) · kind = frame(프레임마다) | meas(걸러낸 뒤 감지 · 추적 전) | track(추적 결과).

    frame 줄만 뒤 5칸(n_det · n_used · latency_ms · floor_ok · markers)을 채우고, meas · track 줄은 비워요.
    """
    HEADER = ["t_s", "ts", "frame", "kind", "id", "x_m", "y_m", "zone", "conf",
              "n_det", "n_used", "latency_ms", "floor_ok", "markers"]

    def __init__(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        self.f: TextIO = open(p, "w", newline="", encoding="utf-8")
        self.w = csv.writer(self.f)
        self.w.writerow(self.HEADER)

    def write_frame(self, frame: Frame, n_det: int, n_used: int, latency_ms: float, floor_ok: bool,
                    markers: int) -> None:
        self.w.writerow([f"{frame.t:.3f}", f"{frame.wall:.3f}", frame.index, "frame", "", "", "", "", "",
                         n_det, n_used, f"{latency_ms:.1f}", int(floor_ok), markers])

    def write(self, frame: Frame, meas: Sequence[Measurement], persons: Sequence[PersonState],
              zone_of: Callable[[float, float], str]) -> None:
        for m in meas:
            self.w.writerow([f"{frame.t:.3f}", f"{frame.wall:.3f}", frame.index, "meas", "", f"{m.x:.4f}",
                             f"{m.y:.4f}", zone_of(m.x, m.y), f"{m.conf:.3f}"])
        for p in persons:
            self.w.writerow([f"{frame.t:.3f}", f"{frame.wall:.3f}", frame.index, "track", p.id, f"{p.x:.4f}",
                             f"{p.y:.4f}", p.zone, f"{p.conf:.3f}"])

    def close(self) -> None:
        self.f.close()


# ---------------------------------------------------------------- 디버그 화면
def draw_debug(frame: Frame, dets: Sequence[Detection], reasons: Sequence[str], persons: Sequence[PersonState],
               floor: FloorState, zones: Sequence[Zone], cfg: VisionConfig, lines: Sequence[str]) -> np.ndarray:
    img = frame.image.copy()
    if floor.mapper is not None:
        draw_floor(img, floor.mapper, floor.layout, zones, floor.detected, cfg.doors_cm)
    draw_boxes(img, [BoxInfo(d.x1, d.y1, d.x2, d.y2, d.score, r) for d, r in zip(dets, reasons)])
    ps = [(p.id, p.x, p.y, p.zone) for p in persons]
    draw_tracks(img, floor.mapper, ps)
    pv = plan_view(floor.layout, zones, ps, width_px=max(240, img.shape[1] // 4), doors_cm=cfg.doors_cm)
    paste(img, pv, img.shape[1] - pv.shape[1] - 10, 10)
    return hud(img, lines)


# ---------------------------------------------------------------- 실행
@dataclass
class RunOptions:
    floor_mode: str | None = None       # None = config mat.floor_mode
    intrinsics: str | None = None       # None = config camera.intrinsics · "" = 렌즈 보정 없이
    max_frames: int = 0
    startup_s: float = 3.0              # 켤 때 매 프레임 마커를 찾는 시간 (그 뒤 floor_file로)
    show: bool = False
    display_width: int = 1014
    save_debug: str | None = None
    log_csv: str | None = None
    stats_out: str | None = None
    save_floor: str | None = None
    report_s: float = 5.0               # 터미널에 상태를 찍는 간격 (0 = 안 찍음)


def run(cfg: VisionConfig, source: FrameSource, detector: PersonDetector, pub: Publisher,
        opts: RunOptions | None = None, log: Log = _err) -> dict[str, Any]:
    """메인 반복 · 끝나면 통계 dict (exit_code 포함)."""
    o = opts or RunOptions()
    intr = load_intrinsics(cfg, o.intrinsics, log)
    floor = FloorState(cfg, intr, o.floor_mode or cfg.mat.floor_mode, log)
    zones = zones_from_config(cfg.zones)
    tracker = Tracker(cfg.tracker, zones, cfg.mat.k)
    stream = FrameStream(cfg.stream, cfg.mqtt.topics, pub.sink, log=log)
    stats = Stats()
    csvlog = CsvLog(o.log_csv) if o.log_csv else None
    writer: cv2.VideoWriter | None = None
    t_start: float | None = None
    lost_sent = False
    saved_floor = False
    last_report = -math.inf
    exit_code = 0

    def zone_of(x: float, y: float) -> str:
        return classify(x * 100.0 / cfg.mat.k, y * 100.0 / cfg.mat.k, zones)

    try:
        while not (o.max_frames and stats.frames >= o.max_frames):
            try:
                frame = source.read()
            except Exception as e:  # noqa: BLE001 — 카메라 오류도 vision_lost로 알림
                log(f"[source] 읽기 실패: {e}")
                frame = None
            if frame is None:
                if source.live:
                    pub.lost(time.time(), "camera")
                    exit_code = 2
                break
            if t_start is None:
                t_start = frame.t
            size = (frame.image.shape[1], frame.image.shape[0])
            # 1) 바닥 보정
            tm0 = time.perf_counter()
            if floor.mode == "fixed":
                # 마커 수만 세서 status에 보냄 (+ 저장값과 비교) · redetect_s = 0이면 시작할 때만
                if frame.t - floor.last_check >= (cfg.mat.redetect_s if cfg.mat.redetect_s > 0 else math.inf):
                    floor.check(frame.image, frame.t)
            else:
                starting = floor.mapper is None and frame.t - t_start < o.startup_s
                interval = 0.0 if starting else (cfg.mat.redetect_s if cfg.mat.redetect_s > 0 else math.inf)
                if floor.mapper is None and not starting:
                    interval = min(interval, 2.0)
                if frame.t - floor.last_check >= interval:
                    floor.check(frame.image, frame.t)
                if floor.mapper is None and not starting and not floor.fallback_tried:
                    floor.load_file()
                if o.save_floor and not saved_floor and floor.cal is not None and floor.cal.source == "markers":
                    floor.cal.save(o.save_floor)
                    saved_floor = True
                    log(f"[floor] 저장: {o.save_floor} (고정 스탠드 모드: mat.floor_mode=fixed · floor_file)")
            if floor.mapper is None and not lost_sent and (floor.mode == "fixed" or frame.t - t_start >= o.startup_s):
                pub.lost(frame.wall, "no_floor")
                lost_sent = True
            tm1 = time.perf_counter()
            # 2) 사람 감지
            dets = detector.detect(frame.image)
            tm2 = time.perf_counter()
            # 3) 발 위치 → 매트 m · 걸러내기
            if floor.mapper is not None:
                meas, reasons, _xy = to_measurements(dets, size, floor.mapper, floor.layout.size_m, cfg.filter,
                                                     cfg.mat.margin_m)
            else:
                meas, reasons = [], ["no_floor"] * len(dets)
            tm3 = time.perf_counter()
            # 4) 추적 · 구역 · 보내기
            events = tracker.update(meas, frame.t, frame.wall)
            persons = tracker.persons(frame.t)
            for ev in events:
                pub.event(ev)
                stats.events[ev.name] = stats.events.get(ev.name, 0) + 1
            now = time.monotonic()
            pub_clock = now if source.live else frame.t   # 파일은 영상 속 시각으로 보내는 간격을 맞춤
            pub.persons(frame.wall, persons, pub_clock)
            fps = stats.tick(now)
            pub.status(frame.wall, fps, floor.markers_seen, floor.ok, pub_clock, k=cfg.mat.k)
            tm4 = time.perf_counter()
            stats.latency_ms.append((time.monotonic() - frame.t_capture) * 1e3)
            for k, v in (("marker", tm1 - tm0), ("detect", tm2 - tm1), ("floor", tm3 - tm2), ("track", tm4 - tm3)):
                stats.stage_ms[k].append(v * 1e3)
            if stream.due(now):  # 관제 화면에서 보는 사람이 있을 때만
                tv = time.perf_counter()
                stream.send(frame.image, boxes_of(dets, reasons, size), frame.wall, now)
                stats.stage_ms["video"].append((time.perf_counter() - tv) * 1e3)
            stats.detections += len(dets)
            stats.used += len(meas)
            for r in reasons:
                if r:
                    stats.reasons[r] = stats.reasons.get(r, 0) + 1
            if csvlog:
                csvlog.write_frame(frame, len(dets), len(meas), stats.latency_ms[-1], floor.ok, floor.markers_seen)
                csvlog.write(frame, meas, persons, zone_of)
            # 5) 디버그 화면 · 영상
            if o.show or o.save_debug:
                td = time.perf_counter()
                lat = stats.latency_ms[-1]
                lines = [f"fps {fps:.1f}  latency {lat:.0f} ms  det {len(dets)} used {len(meas)}",
                         f"floor {'OK' if floor.ok else '--'} ({floor.cal.source if floor.cal else '-'})  "
                         f"markers {floor.markers_seen}  persons {len(persons)}"]
                vis = draw_debug(frame, dets, reasons, persons, floor, zones, cfg, lines)
                if o.save_debug:
                    if writer is None:
                        Path(o.save_debug).parent.mkdir(parents=True, exist_ok=True)
                        writer = cv2.VideoWriter(o.save_debug, cv2.VideoWriter_fourcc(*"mp4v"),
                                                 float(cfg.camera.fps), (vis.shape[1], vis.shape[0]))
                    writer.write(vis)
                if o.show:
                    s = o.display_width / vis.shape[1]
                    cv2.imshow("vision", cv2.resize(vis, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
                               if s < 1 else vis)
                    if (cv2.waitKey(1) & 0xFF) in (ord("q"), 27):
                        break
                stats.stage_ms["draw"].append((time.perf_counter() - td) * 1e3)
            if o.report_s and now - last_report >= o.report_s:
                last_report = now
                det_ms = stats.stage_ms["detect"][-1]
                log(f"[vision] 프레임 {stats.frames} · {fps:.1f} fps · 감지 {det_ms:.0f} ms · 지연 "
                    f"{stats.latency_ms[-1]:.0f} ms · 바닥 {'OK' if floor.ok else '없음'} · 마커 {floor.markers_seen}"
                    f" · 사람 {len(persons)} {tracker.counts()}")
    except KeyboardInterrupt:
        log("[vision] 중지 (Ctrl+C)")
    finally:
        if csvlog:
            csvlog.close()
        if writer is not None:
            writer.release()
        if o.show:
            cv2.destroyAllWindows()
    summary = stats.summary()
    summary.update({"exit_code": exit_code, "source": source.name, "live": bool(source.live),
                    "floor_mode": floor.mode, "floor_source": floor.cal.source if floor.cal else None,
                    "floor": floor.cal.to_dict() if floor.cal else None,
                    "floor_shift_m": None if floor.last_shift_m is None else round(floor.last_shift_m, 4),
                    "markers_last": floor.markers_seen, "messages": dict(pub.count)})
    if o.stats_out:
        p = Path(o.stats_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m vision.pipeline", description="비전 파이프라인 (감지 → 바닥 → 구역 → 추적 → MQTT)")
    ap.add_argument("--config", help="config.json (없으면 기본값 · 모델 경로가 필요해요)")
    ap.add_argument("--source", help="picamera2 | 웹캠 번호 | 영상 파일 | 사진 폴더 (기본 camera.source)")
    ap.add_argument("--fps", type=float, help="사진 폴더의 프레임 간격 (기본 camera.fps)")
    ap.add_argument("--pace", action="store_true", help="영상 파일을 원래 속도로 재생 (기본: 최대 속도)")
    ap.add_argument("--model", help="ONNX 경로 (config detector.model 대신)")
    ap.add_argument("--intrinsics", help="렌즈 보정 JSON (config 대신 · 빈 문자열 = 렌즈 보정 없이)")
    ap.add_argument("--floor", choices=["auto", "fixed"], help="바닥 보정 모드 (config mat.floor_mode 대신)")
    ap.add_argument("--save-floor", help="마커로 처음 얻은 바닥 보정을 이 파일로 저장 (고정 스탠드 대비)")
    ap.add_argument("--dry-run", action="store_true", help="브로커 대신 화면에 `주제 JSON` 줄")
    ap.add_argument("--show", action="store_true", help="디버그 창 (q = 끝)")
    ap.add_argument("--save-debug", help="디버그 영상 저장 (.mp4 · 사람이 나오니 저장소에 올리지 않기)")
    ap.add_argument("--log-csv", help="측정 · 추적 기록 CSV (evaluate.py --log)")
    ap.add_argument("--stats-out", help="FPS · 지연 통계 JSON (evaluate.py --stats)")
    ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--quiet", action="store_true", help="주기 상태 줄 끄기")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    cfg = load_config(a.config)
    spec = a.source or cfg.camera.source
    det = load_detector(cfg.detector, cfg.base_dir, a.model)
    if a.save_debug:
        _err("⚠ 디버그 영상에는 사람이 나와요 → 저장소 · 공유 폴더에 올리지 마세요")
    opts = RunOptions(floor_mode=a.floor, intrinsics=a.intrinsics, max_frames=a.max_frames, show=a.show,
                      save_debug=a.save_debug, log_csv=a.log_csv, stats_out=a.stats_out, save_floor=a.save_floor,
                      report_s=0.0 if a.quiet else 5.0)
    # 보내는 곳 → 카메라 순서 · 둘 다 finally에서 닫음 (어디서 실패해도 picamera2가 켜진 채 남지 않게)
    pub = make_publisher(cfg.mqtt, a.dry_run, log=_err)
    try:
        src = open_source(spec, cfg.camera.size, cfg.camera.sensor_size, a.fps or cfg.camera.fps,
                          cfg.camera.rotate_180, a.pace)
        try:
            summary = run(cfg, src, det, pub, opts)
        finally:
            src.close()
    except FloorError as e:  # fixed 모드인데 floor_file을 쓸 수 없음
        _err(f"[floor] ✗ {e}")
        return 2
    finally:
        pub.close()
    lat = summary["latency_ms"]
    _err(f"[vision] 끝 · 프레임 {summary['frames']} · {summary['fps']} fps · 지연 p50 {lat['p50']} / p90 {lat['p90']} ms"
         f" · 걸러냄 {summary['filtered']} · 이벤트 {summary['events']}")
    return int(summary["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
