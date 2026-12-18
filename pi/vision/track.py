"""여러 사람 추적 — 매트 좌표(m) 위 등속 칼만 필터 + 가까운 순 짝짓기 → 번호 · 구역 출입 이벤트.

- 상태 [x, y, vx, vy] (m, m/s) · 측정 [x, y] · 가속도 잡음 모델 (RC카 KalmanBox와 같은 등속 가정 · 바닥 좌표로 단순화)
- 짝짓기: 예측 위치와 측정의 거리가 짧은 쌍부터 (gate_m 안에서만) — vision.md 3장 "가까운 순 짝짓기"
- 번호 공개: min_hits번 잡힌 뒤 · 지움: lost_timeout_s 동안 안 보이면 (구역 안이었으면 zone_leave)
- 구역 바꾸기: 새 구역 경계에서 zone_margin_cm(모형 cm) 안쪽 + zone_debounce번 연속일 때만 → 경계에서 깜빡임 방지
- over_capacity: 구역 인원이 max_persons를 넘는 순간 한 번 (다시 내려가면 재무장)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np

from .config import TrackerConfig
from .floor import OUTSIDE, Zone, classify

INIT_SPEED_STD = 1.5  # 처음 보일 때 속도 불확실성 (m/s · 걷는 속도 정도)


@dataclass(frozen=True)
class Measurement:
    x: float      # 매트 m
    y: float
    conf: float


@dataclass(frozen=True)
class ZoneEvent:
    name: str                 # zone_enter | zone_leave | over_capacity
    id: int | None
    zone: str
    ts: float                 # 벽시계 (time.time())
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PersonState:
    id: int
    x: float                  # 매트 m
    y: float
    zone: str
    conf: float
    vx: float = 0.0
    vy: float = 0.0


@dataclass
class _Track:
    id: int
    x: np.ndarray             # [4] x, y, vx, vy
    P: np.ndarray             # [4, 4]
    t: float                  # 상태 시각 (타임라인 s)
    last_update: float
    hits: int = 1
    confirmed: bool = False
    zone: str = OUTSIDE
    pending: str = ""
    pending_n: int = 0
    conf: float = 0.0


class Tracker:
    def __init__(self, cfg: TrackerConfig, zones: Sequence[Zone], k: float) -> None:
        self.cfg = cfg
        self.zones = list(zones)
        self.k = float(k)
        self.tracks: list[_Track] = []
        self.next_id = 1
        self._over: dict[str, bool] = {}
        self.event_zones = set(cfg.event_zones)

    # ---------------------------------------------------------- 칼만
    def _predict(self, tr: _Track, t: float) -> None:
        dt = t - tr.t
        if dt <= 0:
            return
        F = np.eye(4)
        F[0, 2] = F[1, 3] = dt
        q = self.cfg.accel_std_mps2 ** 2
        d2, d3, d4 = dt * dt, dt ** 3 / 2.0, dt ** 4 / 4.0
        Q = q * np.array([[d4, 0, d3, 0], [0, d4, 0, d3], [d3, 0, d2, 0], [0, d3, 0, d2]])
        tr.x = F @ tr.x
        tr.P = F @ tr.P @ F.T + Q
        tr.t = t

    def _update(self, tr: _Track, m: Measurement) -> None:
        r = self.cfg.meas_std_m ** 2
        S = tr.P[:2, :2] + r * np.eye(2)          # [2, 2]
        K = tr.P[:, :2] @ np.linalg.inv(S)         # [4, 2]
        y = np.array([m.x, m.y]) - tr.x[:2]
        tr.x = tr.x + K @ y
        IKH = np.eye(4)
        IKH[:, :2] -= K
        tr.P = IKH @ tr.P @ IKH.T + K @ (r * np.eye(2)) @ K.T  # Joseph 형식 (대칭 유지)

    # ---------------------------------------------------------- 구역
    def _plan(self, x: float, y: float) -> tuple[float, float]:
        return x * 100.0 / self.k, y * 100.0 / self.k

    def _zone_named(self, name: str) -> Zone | None:
        for z in self.zones:
            if z.name == name:
                return z
        return None

    def _zone_step(self, tr: _Track, ts: float, events: list[ZoneEvent]) -> None:
        px, py = self._plan(float(tr.x[0]), float(tr.x[1]))
        cand = classify(px, py, self.zones)
        if cand == tr.zone:
            tr.pending, tr.pending_n = "", 0
            return
        margin = self.cfg.zone_margin_cm
        if cand == OUTSIDE:
            cur = self._zone_named(tr.zone)
            deep = cur is None or cur.depth(px, py) <= -margin
        else:
            z = self._zone_named(cand)
            deep = z is not None and z.depth(px, py) >= margin
        if not deep:
            tr.pending, tr.pending_n = "", 0
            return
        tr.pending_n = tr.pending_n + 1 if tr.pending == cand else 1
        tr.pending = cand
        if tr.pending_n >= self.cfg.zone_debounce:
            self._switch(tr, cand, ts, events)

    def _switch(self, tr: _Track, new: str, ts: float, events: list[ZoneEvent]) -> None:
        old = tr.zone
        tr.zone, tr.pending, tr.pending_n = new, "", 0
        if old in self.event_zones:
            events.append(ZoneEvent("zone_leave", tr.id, old, ts))
        if new in self.event_zones:
            events.append(ZoneEvent("zone_enter", tr.id, new, ts))

    # ---------------------------------------------------------- 한 번 갱신
    def update(self, meas: Sequence[Measurement], t: float, ts: float) -> list[ZoneEvent]:
        """t = 타임라인 초 (프레임 시각 · dt 계산용) · ts = 벽시계 (이벤트 시각)."""
        cfg = self.cfg
        events: list[ZoneEvent] = []
        for tr in self.tracks:
            self._predict(tr, t)
        # 가까운 순 짝짓기
        pairs: list[tuple[float, int, int]] = []
        for ti, tr in enumerate(self.tracks):
            for mi, m in enumerate(meas):
                d = float(np.hypot(m.x - tr.x[0], m.y - tr.x[1]))
                if d <= cfg.gate_m:
                    pairs.append((d, ti, mi))
        pairs.sort()
        used_t: set[int] = set()
        used_m: set[int] = set()
        for _d, ti, mi in pairs:
            if ti in used_t or mi in used_m:
                continue
            used_t.add(ti)
            used_m.add(mi)
            tr, m = self.tracks[ti], meas[mi]
            self._update(tr, m)
            tr.last_update = t
            tr.hits += 1
            tr.conf = m.conf
        for mi, m in enumerate(meas):
            if mi in used_m:
                continue
            P = np.diag([cfg.meas_std_m ** 2, cfg.meas_std_m ** 2, INIT_SPEED_STD ** 2, INIT_SPEED_STD ** 2])
            self.tracks.append(_Track(self.next_id, np.array([m.x, m.y, 0.0, 0.0]), P, t, t, conf=m.conf))
            self.next_id += 1
        # 번호 공개 · 구역
        for tr in self.tracks:
            if tr.last_update != t:
                continue
            if not tr.confirmed and tr.hits >= cfg.min_hits:
                tr.confirmed = True
                px, py = self._plan(float(tr.x[0]), float(tr.x[1]))
                tr.zone = classify(px, py, self.zones)
                if tr.zone in self.event_zones:
                    events.append(ZoneEvent("zone_enter", tr.id, tr.zone, ts))
            elif tr.confirmed:
                self._zone_step(tr, ts, events)
        # 지우기
        keep: list[_Track] = []
        for tr in self.tracks:
            age = t - tr.last_update
            if (not tr.confirmed and age > cfg.coast_s) or (tr.confirmed and age > cfg.lost_timeout_s):
                if tr.confirmed and tr.zone in self.event_zones:
                    events.append(ZoneEvent("zone_leave", tr.id, tr.zone, ts))
                continue
            keep.append(tr)
        self.tracks = keep
        # 최대 인원
        counts = self.counts()
        for z in self.zones:
            if z.max_persons is None:
                continue
            n = counts.get(z.name, 0)
            if n > z.max_persons and not self._over.get(z.name, False):
                events.append(ZoneEvent("over_capacity", None, z.name, ts, {"count": n, "max": z.max_persons}))
                self._over[z.name] = True
            elif n <= z.max_persons:
                self._over[z.name] = False
        return events

    def counts(self) -> dict[str, int]:
        """번호가 공개된 사람의 구역별 인원 (잠깐 가려진 사람 포함)."""
        out: dict[str, int] = {}
        for tr in self.tracks:
            if tr.confirmed:
                out[tr.zone] = out.get(tr.zone, 0) + 1
        return out

    def persons(self, t: float) -> list[PersonState]:
        """보낼 사람 목록 · coast_s 안에 잡힌 사람만 (위치는 필터 값)."""
        out: list[PersonState] = []
        for tr in self.tracks:
            if tr.confirmed and t - tr.last_update <= self.cfg.coast_s:
                out.append(PersonState(tr.id, float(tr.x[0]), float(tr.x[1]), tr.zone, tr.conf,
                                       float(tr.x[2]), float(tr.x[3])))
        return sorted(out, key=lambda p: p.id)

    def reset(self) -> None:
        self.tracks.clear()
        self._over.clear()
