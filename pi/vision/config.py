"""설정 읽기 — config.json(JSON)을 기본값 위에 덮어써요.

- JSON에는 주석이 없어서 `_`로 시작하는 키는 메모로 보고 무시해요 (예: "_note").
- 상대 경로(모델 · 렌즈 보정 · 바닥 보정 파일)는 **설정 파일이 있는 폴더** 기준이에요.
- 필드 설명은 README.md "⚙️ 설정" 표에 있어요.
"""
from __future__ import annotations

import copy
import json
import sys
from dataclasses import asdict, dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any


@dataclass
class CameraConfig:
    source: str = "picamera2"                 # picamera2 | 영상 파일 | 웹캠 번호 | 사진 폴더 (CLI --source가 우선)
    size: tuple[int, int] = (2028, 1520)      # 처리 프레임 크기 (px)
    sensor_size: tuple[int, int] = (2028, 1520)  # IMX477 전체 화각 모드 (picamera2만)
    fps: float = 10.0                         # 카메라 목표 FPS (picamera2 · 사진 폴더의 시간 간격)
    intrinsics: str = ""                      # calibrate.py 결과 JSON (비우면 렌즈 보정 없이)
    rotate_180: bool = False                  # 카메라를 거꾸로 달았을 때


@dataclass
class MatConfig:
    k: float = 5.0                            # 매트 배율 (모형 평면 × k)
    plan_cm: tuple[float, float] = (38.0, 20.0)  # 모형 평면 (B 24 + D 14) × 깊이 20 cm
    dictionary: str = "DICT_4X4_50"
    marker_ids: tuple[int, int, int, int] = (40, 41, 42, 43)  # 뒤-왼쪽 · 뒤-오른쪽 · 앞-오른쪽 · 앞-왼쪽
    marker_size_m: float = 0.15               # 마커 한 변 (인쇄 뒤 실측값으로)
    marker_inset_m: float = 0.02              # 매트 가장자리 → 마커 바깥 변
    extra_markers: list[dict[str, Any]] = field(default_factory=list)  # [{"id":44,"center_m":[x,y],"size_m":0.15}]
    min_markers: int = 2                      # 바닥 보정에 필요한 최소 마커 수
    redetect_s: float = 10.0                  # 자동 모드에서 마커를 다시 찾는 간격 (0 = 시작할 때만)
    margin_m: float = 0.3                     # 매트 밖 이 거리까지는 "out"으로 유지, 더 멀면 버림
    floor_mode: str = "auto"                  # auto (마커 → 실패 시 floor_file) | fixed (floor_file만)
    floor_file: str = ""                      # 저장해 둔 바닥 보정 (고정 스탠드 대비)


@dataclass
class ZoneConfig:
    name: str = ""
    rect_cm: tuple[float, float, float, float] | None = None  # x0, y0, x1, y1 (모형 평면 cm)
    polygon_cm: list[tuple[float, float]] | None = None       # rect_cm 대신 다각형
    max_persons: int | None = None            # 최대 인원 (over_capacity) · None = 검사 안 함


@dataclass
class DetectorConfig:
    model: str = ""                           # ONNX 경로 (저장소에 올리지 않음)
    sha256: str = ""                          # 비우면 검사 안 함
    threshold: float = 0.25                   # RC카 B 모델 운영 임계값
    nms_iou: float = 0.5
    max_det: int = 100
    threads: int = 3                          # ORT intra-op threads (RC카 Pi 4 측정 조건)
    letterbox: bool = True
    pad_value: int = 114
    pre_size: tuple[int, int] | None = (448, 336)  # 감지 전 INTER_AREA 축소 (RC카 카메라 크기와 같게 · null = 안 함)


@dataclass
class FilterConfig:
    bottom_margin_px: float = 3.0             # 상자 아래 끝이 화면 아래에서 이 안쪽이면 발이 잘린 것으로 봄
    use_size_filter: bool = True              # 렌즈 보정 + 카메라 자세가 있을 때만 동작
    min_height_m: float = 1.0                 # 서 있는 자리에서 기대하는 키 범위
    max_height_m: float = 2.1
    size_tolerance: float = 0.35              # 기대 상자 높이 범위를 ±35% 넓힘


@dataclass
class TrackerConfig:
    gate_m: float = 0.7                       # 예측 위치와 이 거리 안에서만 짝짓기
    min_hits: int = 2                         # 이만큼 연속으로 잡혀야 번호를 공개
    coast_s: float = 0.5                      # 감지가 끊겨도 이 시간까지는 예측 위치로 보냄
    lost_timeout_s: float = 1.5               # 이 시간 동안 안 보이면 지움 (zone_leave)
    meas_std_m: float = 0.08                  # 측정 잡음 (m)
    accel_std_mps2: float = 2.0               # 가속도 잡음 (m/s²) · 등속 모델
    zone_debounce: int = 2                    # 구역이 바뀐 것을 연속 이만큼 확인한 뒤 이벤트
    zone_margin_cm: float = 1.0               # 새 구역 경계에서 이만큼(모형 cm) 안쪽이어야 바뀜
    event_zones: tuple[str, ...] = ("B", "D")


@dataclass
class TopicsConfig:
    persons: str = "vision/persons"
    events: str = "vision/events"
    status: str = "vision/status"
    frame: str = "vision/frame"
    frame_req: str = "vision/frame_req"


@dataclass
class QosConfig:
    persons: int = 0
    events: int = 1
    status: int = 0


@dataclass
class MqttConfig:
    host: str = "localhost"
    port: int = 1883
    client_id: str = "vision-pi"
    keepalive_s: int = 30
    username: str = ""
    password_env: str = "VISION_MQTT_PASSWORD"  # 비밀번호는 환경 변수에서만 (저장소에 올리지 않음)
    topics: TopicsConfig = field(default_factory=TopicsConfig)
    qos: QosConfig = field(default_factory=QosConfig)
    persons_hz: float = 5.0
    status_hz: float = 1.0
    lwt: bool = True                          # 끊기면 브로커가 vision_lost 이벤트를 대신 보냄


@dataclass
class StreamConfig:
    """관제 화면으로 보내는 그림 (stream.py) · 보는 사람이 있을 때만."""
    enabled: bool = True
    width: int = 640                          # 보내는 그림의 폭 px (세로는 비율대로)
    fps: float = 5.0                          # 1초에 몇 장까지
    quality: int = 70                         # JPEG 품질
    hold_s: float = 5.0                       # 마지막 요청 뒤 이만큼만 더 보냄


@dataclass
class VisionConfig:
    camera: CameraConfig = field(default_factory=CameraConfig)
    mat: MatConfig = field(default_factory=MatConfig)
    zones: list[ZoneConfig] = field(default_factory=lambda: [
        ZoneConfig(name="B", rect_cm=(0.0, 0.0, 24.0, 20.0), max_persons=2),
        ZoneConfig(name="D", rect_cm=(24.0, 0.0, 38.0, 20.0), max_persons=None),
    ])
    doors_cm: dict[str, list[tuple[float, float]]] = field(default_factory=lambda: {
        "outer": [(38.0, 5.0), (38.0, 15.0)],   # 문 z -5 ~ 5 → y = z + 10
        "inner": [(24.0, 5.0), (24.0, 15.0)],
    })
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    filter: FilterConfig = field(default_factory=FilterConfig)
    tracker: TrackerConfig = field(default_factory=TrackerConfig)
    mqtt: MqttConfig = field(default_factory=MqttConfig)
    stream: StreamConfig = field(default_factory=StreamConfig)
    base_dir: Path = field(default_factory=Path.cwd)  # 상대 경로 기준 (설정 파일 폴더)

    def resolve(self, p: str | Path | None) -> Path | None:
        """설정 안의 경로 → 절대 경로 (비어 있으면 None)."""
        if p is None or str(p) == "":
            return None
        q = Path(p).expanduser()
        return q if q.is_absolute() else (self.base_dir / q).resolve()

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("base_dir", None)
        return d


def _build(cls: type, data: dict[str, Any], path: str, warn: list[str]) -> Any:
    obj = cls()
    names = {f.name for f in fields(cls)}
    for key, value in data.items():
        if key.startswith("_"):
            continue
        if key not in names or key == "base_dir":
            warn.append(f"모르는 설정 키 무시: {path}{key}")
            continue
        cur = getattr(obj, key)
        if is_dataclass(cur) and isinstance(value, dict):
            setattr(obj, key, _build(type(cur), value, f"{path}{key}.", warn))
        elif key == "zones" and isinstance(value, list):
            setattr(obj, key, [_build(ZoneConfig, z, f"{path}zones[{i}].", warn) for i, z in enumerate(value)])
        elif isinstance(cur, tuple) and isinstance(value, list):
            setattr(obj, key, tuple(value))
        elif key in ("rect_cm",) and isinstance(value, list):
            setattr(obj, key, tuple(float(v) for v in value))
        elif key == "polygon_cm" and isinstance(value, list):
            setattr(obj, key, [tuple(float(v) for v in p) for p in value])
        elif key == "doors_cm" and isinstance(value, dict):
            setattr(obj, key, {k: [tuple(float(v) for v in p) for p in pts] for k, pts in value.items()
                               if not k.startswith("_")})
        elif isinstance(cur, float) and isinstance(value, int) and not isinstance(value, bool):
            setattr(obj, key, float(value))
        else:
            setattr(obj, key, value)
    return obj


def config_from_dict(data: dict[str, Any], base_dir: Path | None = None,
                     warn: list[str] | None = None) -> VisionConfig:
    """dict → VisionConfig (모르는 키는 warn 목록에 적고 무시)."""
    w: list[str] = [] if warn is None else warn
    cfg = _build(VisionConfig, copy.deepcopy(data), "", w)
    cfg.base_dir = (base_dir or Path.cwd()).resolve()
    validate(cfg)
    return cfg


def load_config(path: str | Path | None, quiet: bool = False) -> VisionConfig:
    """설정 파일 읽기 · path가 None이면 기본값 (현재 폴더 기준)."""
    if path is None:
        return default_config()
    p = Path(path).expanduser().resolve()
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    warn: list[str] = []
    cfg = config_from_dict(data, base_dir=p.parent, warn=warn)
    if warn and not quiet:
        for msg in warn:
            print(f"[config] {msg}", file=sys.stderr)
    return cfg


def default_config() -> VisionConfig:
    cfg = VisionConfig()
    validate(cfg)
    return cfg


def validate(cfg: VisionConfig) -> None:
    """명백히 잘못된 값만 막아요 (ValueError)."""
    m = cfg.mat
    if m.k <= 0:
        raise ValueError("mat.k는 0보다 커야 해요")
    if len(m.plan_cm) != 2 or min(m.plan_cm) <= 0:
        raise ValueError("mat.plan_cm은 [가로, 깊이] (cm, 0보다 큼)")
    if len(m.marker_ids) != 4 or len(set(m.marker_ids)) != 4:
        raise ValueError("mat.marker_ids는 서로 다른 ID 4개 (뒤-왼쪽 · 뒤-오른쪽 · 앞-오른쪽 · 앞-왼쪽)")
    if m.marker_size_m <= 0 or m.marker_inset_m < 0:
        raise ValueError("mat.marker_size_m > 0 · mat.marker_inset_m ≥ 0")
    if m.floor_mode not in ("auto", "fixed"):
        raise ValueError("mat.floor_mode는 auto 또는 fixed")
    if not 1 <= m.min_markers <= 4 + len(m.extra_markers):
        raise ValueError("mat.min_markers는 1 이상 · 마커 수 이하")
    names = [z.name for z in cfg.zones]
    if len(set(names)) != len(names) or any(not n for n in names):
        raise ValueError("zones의 name은 비어 있지 않고 서로 달라야 해요")
    for z in cfg.zones:
        if (z.rect_cm is None) == (z.polygon_cm is None):
            raise ValueError(f"구역 {z.name}: rect_cm 또는 polygon_cm 중 하나만")
        if z.name == "out":
            raise ValueError("구역 이름 'out'은 매트 밖 표시용이라 쓸 수 없어요")
    d = cfg.detector
    if not 0.0 < d.threshold < 1.0 or not 0.0 < d.nms_iou <= 1.0 or d.max_det < 1:
        raise ValueError("detector.threshold (0~1) · nms_iou (0~1] · max_det ≥ 1")
    t = cfg.tracker
    if t.gate_m <= 0 or t.min_hits < 1 or t.lost_timeout_s <= 0 or t.meas_std_m <= 0 or t.zone_debounce < 1:
        raise ValueError("tracker 값은 0보다 커야 해요 (min_hits · zone_debounce ≥ 1)")
    q = cfg.mqtt
    if q.persons_hz <= 0 or q.status_hz <= 0:
        raise ValueError("mqtt.persons_hz · status_hz > 0")
    s = cfg.stream
    if s.fps <= 0 or s.hold_s <= 0 or not 160 <= s.width <= 1280 or not 10 <= s.quality <= 95:
        raise ValueError("stream: fps · hold_s > 0 · width 160~1280 · quality 10~95")
