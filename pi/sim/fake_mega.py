"""가짜 메가 — interface.md v0.2처럼 행동하는 TCP 서버 (pyserial `socket://127.0.0.1:7000`).

- 연결하면 메가처럼 리셋 → `boot_ms` 뒤 hello → hb(+0.0초) · air(+0.1) · th(+0.3) · sh(+0.5)
- 모든 op · 모드 · 같은 id 8개 기억 · 연결 끊김 3초 · 수동 10분 · 비상 정지 · reset
- 서보 줄 (한 번에 하나 · `servo_ms`) · 출입 순서 (6장 그대로) · 사람 모형 (`person`, 기본 끔)
- 고장 흉내: ack 버리기 · 명령 버리기 · 깨진 줄 · 느린 ack · null 값 · N초 뒤 리셋 · 조용히 있기

`MegaModel`은 시각(`now`, ms)을 받아서만 움직여요 → 시험에서 시간을 직접 넣을 수 있어요.
"""

from __future__ import annotations

import heapq
import itertools
import json
import logging
import math
import random
import socket
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Callable

from common.channels import ChannelRegistry
from common.protocol import (
    MAX_MEGA_LINE,
    MAX_PI_CONTENT,
    OPS,
    PROTO,
    BadLine,
    Command,
    is_number,
    parse_pi_line,
)

log = logging.getLogger(__name__)

# `sp` 키: (최소, 최대, 기본) — sh는 interface.md 5장 · air · th는 가짜 목표값 (가정)
SP_SPEC: dict[str, tuple[float, float, float]] = {
    "sh.blow_s": (3, 60, 10),
    "sh.wait_s": (5, 120, 20),
    "sh.leave_s": (5, 120, 30),
    "sh.occ_cm": (2, 20, 5),
    "th.rh": (30, 70, 45),
    "th.t": (18, 28, 23),
    "air.dp_pa": (5, 25, 12),
}
# `set` 키: (최소, 최대, 켜기/끄기만) — air · th 이름은 k 12자 제한 때문에 짧게 (가정 · 각 파트가 정함)
SET_SPEC: dict[str, tuple[float, float, bool]] = {
    "sh.door_out": (0, 1, True),
    "sh.door_in": (0, 1, True),
    "sh.blow": (0, 1, True),
    "air.fan_ch": (0, 100, False),
    "air.fan_sh": (0, 100, False),
    "th.dehum": (0, 100, False),
    "th.reheat": (0, 100, False),
    "th.hum_fan": (0, 1, True),
}
DOOR_KEYS = {"sh.door_out": "door_out", "sh.door_in": "door_in"}
DEDUPE_SIZE = 8
SERVO_QUEUE_SIZE = 8
OCC_CLEAR_MS = 1000  # "occ 아님 1초"
TEL_OFFSETS_MS = (("air", 100), ("th", 300), ("sh", 500))
PART_GAP_MS = 50  # 200바이트가 넘는 묶음을 나눠 보낼 때 간격
BLOW_FAN_PCT = 80
OCC_DIST_CM = 12.0


@dataclass
class SimConfig:
    boot_ms: int = 500
    servo_ms: int = 800
    manual_timeout_s: float = 600.0
    link_timeout_s: float = 3.0
    person: bool = False
    walk_ms: int = 1500
    fw: str = "0.1.0-sim"


@dataclass
class Faults:
    drop_ack_pct: float = 0.0
    drop_cmd_pct: float = 0.0
    garbage_pct: float = 0.0
    slow_ack_ms: int = 0
    null_pct: float = 0.0
    reset_after_s: float | None = None
    silence_after_s: float | None = None
    silence_for_s: float = 0.0


@dataclass
class Door:
    name: str
    state: str = "closed"  # tel 값: closed · open · moving
    settled: str = "closed"  # 마지막으로 다 움직인 상태 (unknown = 비상 정지로 중간에 멈춤)


class ServoQueue:
    """서보 줄 — 한 번에 하나 · 같은 서보는 마지막 요청만 (firmware/main/README.md 8장)."""

    def __init__(self, settle_ms: int, size: int = SERVO_QUEUE_SIZE) -> None:
        self.settle_ms = settle_ms
        self.size = size
        self.queue: list[tuple[str, str]] = []
        self.active: tuple[str, str, float] | None = None

    def request(self, servo: str, target: str) -> bool:
        self.queue = [(s, t) for s, t in self.queue if s != servo]
        if len(self.queue) >= self.size:
            return False
        self.queue.append((servo, target))
        return True

    def pending(self, servo: str) -> str | None:
        for s, t in self.queue:
            if s == servo:
                return t
        return None

    def busy_with(self, servo: str) -> bool:
        return self.pending(servo) is not None or (self.active is not None and self.active[0] == servo)

    def moving(self, servo: str) -> str | None:
        """지금 움직이는 서보의 목표 (그 서보가 아니면 None)."""
        if self.active is not None and self.active[0] == servo:
            return self.active[1]
        return None

    def opening(self, servo: str) -> bool:
        if self.pending(servo) == "open":
            return True
        return self.active is not None and self.active[0] == servo and self.active[1] == "open"

    def step(self, now: float) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
        finished: list[tuple[str, str]] = []
        started: list[tuple[str, str]] = []
        if self.active is not None and now >= self.active[2]:
            finished.append((self.active[0], self.active[1]))
            self.active = None
        if self.active is None and self.queue:
            servo, target = self.queue.pop(0)
            self.active = (servo, target, now + self.settle_ms)
            started.append((servo, target))
        return finished, started

    def clear(self) -> None:
        self.queue.clear()
        self.active = None


class Person:
    """사람 모형 — 순서가 문을 열면 걸어서 지나가요 (`--demo`)."""

    def __init__(self, walk_ms: int) -> None:
        self.walk_ms = walk_ms
        self.where = "out"  # out · shower · in
        self.heading = "in"
        self._until: float | None = None
        self._dest = ""

    @property
    def in_shower(self) -> bool:
        return self.where == "shower"

    def step(self, now: float, doors: dict[str, Door], seq_kind: str | None) -> None:
        if self._until is not None:
            if now >= self._until:
                self.where = self._dest
                self._until = None
                if self.where == "out":
                    self.heading = "in"
                elif self.where == "in":
                    self.heading = "out"
            return
        out_open = doors["door_out"].state == "open"
        in_open = doors["door_in"].state == "open"
        if self.where == "out" and out_open and seq_kind == "in":
            self._walk(now, "shower")
        elif self.where == "in" and in_open and seq_kind == "out":
            self._walk(now, "shower")
        elif self.where == "shower":
            if self.heading == "in" and in_open:
                self._walk(now, "in")
            elif self.heading == "out" and out_open:
                self._walk(now, "out")

    def _walk(self, now: float, dest: str) -> None:
        self._until = now + self.walk_ms
        self._dest = dest


def _dumps(msg: dict[str, Any]) -> str:
    return json.dumps(msg, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


class MegaModel:
    """메가 동작 (통신 · 모드 · 안전 · 서보 · 에어샤워 · 가짜 air/th). 모든 메서드는 `now`(ms)를 받아요."""

    def __init__(
        self,
        cfg: SimConfig,
        channels: ChannelRegistry,
        rng: random.Random,
        emit: Callable[[dict[str, Any]], None],
        faults: Faults | None = None,
    ) -> None:
        self.cfg = cfg
        self.channels = channels
        self.rng = rng
        self.faults = faults or Faults()
        self._emit_fn = emit
        self.lock = threading.RLock()
        self._empty_cm = (channels.get("sh.dist_cm").sim_base if channels.get("sh.dist_cm") else None) or 18.4
        self.boots = 0
        self._reset(0.0)

    # ── 켜짐 · 리셋 ──
    def _reset(self, now: float) -> None:
        self.t0 = now
        self.booted = False
        self.hello_due = now + self.cfg.boot_ms
        self.mode = "auto"
        self.trip: str | None = None
        self.sp = {k: float(d) for k, (_lo, _hi, d) in SP_SPEC.items()}
        self.out: dict[str, float] = {"air.fan_ch": 55, "air.fan_sh": 0, "th.dehum": 0, "th.reheat": 0, "th.hum_fan": 0}
        self.blow = False
        self.doors = {"door_out": Door("door_out"), "door_in": Door("door_in")}
        self.servo = ServoQueue(self.cfg.servo_ms)
        self.phase = "idle"
        self.seq: dict[str, Any] | None = None
        self.occ = False
        self._occ_clear_since: float | None = None
        self.dist: float | None = self._empty_cm
        self.interlock_trip = False  # 두 문 감시가 trip을 보냈음 (조건이 풀릴 때까지 다시 보내지 않음)
        self.ring: OrderedDict[int, dict[str, Any]] = OrderedDict()
        self.rx_buf = bytearray()
        self.rx_overflow = False
        self.last_rx = now
        self.link_ok = True
        self.last_manual = now
        self.cycle = 0.0
        self.sent: set[str] = set()
        self._parts: dict[str, list[dict[str, Any]]] = {}
        self._parts_done: dict[str, int] = {}
        self.person = Person(self.cfg.walk_ms) if self.cfg.person else None
        self._phys_t = now
        self.phys = {"dp": self.sp["air.dp_pa"], "pm": 0.0, "rpm_sh": 0.0, "rpm_ch": 2100 * 0.55}
        self.stats = {"rx_lines": 0, "bad_lines": 0, "acks": 0, "dups": 0}

    def boot(self, now: float) -> None:
        """메가 리셋 (포트를 열 때 · 시험용 재시작)."""
        with self.lock:
            self.boots += 1
            self._reset(now)

    def ms(self, now: float) -> int:
        return max(0, int(now - self.t0))

    def _emit(self, msg: dict[str, Any]) -> None:
        self._emit_fn(msg)

    def _evt(self, now: float, src: str, name: str, why: str | None = None) -> None:
        msg: dict[str, Any] = {"t": "evt", "ms": self.ms(now), "src": src, "name": name}
        if why:
            msg["why"] = why
        self._emit(msg)

    # ── 받기 ──
    def feed_bytes(self, data: bytes, now: float, drop_line: Callable[[], bool] | None = None) -> None:
        """받은 글자 — 줄로 모아 처리 (부트 중에는 버림 · \\r 무시 · 56바이트 넘으면 too_long)."""
        with self.lock:
            if not self.booted:
                return
            for byte in data:
                if byte == 0x0D:
                    continue
                if byte == 0x0A:
                    line, over = bytes(self.rx_buf), self.rx_overflow
                    self.rx_buf.clear()
                    self.rx_overflow = False
                    if drop_line and line and drop_line():
                        continue
                    self._line(line, over, now)
                    continue
                if self.rx_overflow:
                    continue
                if len(self.rx_buf) >= MAX_PI_CONTENT:
                    self.rx_overflow = True
                    self.rx_buf.clear()
                    continue
                self.rx_buf.append(byte)

    def _line(self, content: bytes, overflow: bool, now: float) -> None:
        if not overflow and not content.strip():
            return  # 빈 줄은 무시
        self.stats["rx_lines"] += 1
        if overflow:
            self.stats["bad_lines"] += 1
            self._evt(now, "comm", "bad_line", "too_long")
            return
        parsed = parse_pi_line(content)
        if parsed is None:
            return
        if not (isinstance(parsed, BadLine) and parsed.why != "missing"):
            self._rx_activity(now)  # 펌웨어 comm.cpp와 같게: JSON으로 읽힌 줄만 "파이가 살아 있음"
        if isinstance(parsed, BadLine):
            self.stats["bad_lines"] += 1
            self._evt(now, "comm", "bad_line", parsed.why)
            return
        if parsed.op == "ping":
            return
        assert parsed.id is not None
        prev = self.ring.get(parsed.id)
        if prev is not None:
            self.stats["dups"] += 1
            if parsed.op == "estop":
                self._enter_estop(now, "cmd")  # 펌웨어와 같게: 같은 id라도 비상 정지는 다시 실행 (interface.md 4장)
            self._emit({**prev, "dup": True})
            return
        ok, why = self._execute(parsed, now)
        ack: dict[str, Any] = {"t": "ack", "id": parsed.id, "ok": ok}
        if why:
            ack["why"] = why
        self.ring[parsed.id] = ack
        while len(self.ring) > DEDUPE_SIZE:
            self.ring.popitem(last=False)
        self.stats["acks"] += 1
        self._emit(ack)

    def _rx_activity(self, now: float) -> None:
        self.last_rx = now
        if not self.link_ok:
            self.link_ok = True
            self._evt(now, "comm", "link_ok")

    # ── 실행 (확인 순서: op → estop/reset → 비상 정지 → op별) ──
    def _execute(self, c: Command, now: float) -> tuple[bool, str | None]:
        if c.op not in OPS:
            return False, "unknown_op"
        if c.op == "estop":
            self._enter_estop(now, "cmd")
            return True, None
        if c.op == "reset":
            if self.mode != "estop":
                return False, "bad_mode"
            if self.trip is not None:
                return False, "not_ready"
            self._reset_from_estop(now)
            return True, None
        if self.mode == "estop":
            return False, "estop"
        was_manual = self.mode == "manual"
        if c.op == "mode":
            res = self._cmd_mode(c, now)
        elif c.op == "sp":
            res = self._cmd_sp(c)
        elif c.op == "set":
            res = self._cmd_set(c, now)
        else:
            return self._cmd_seq(c, now)  # enter · exit
        if was_manual and self.mode == "manual" and res[0]:
            self.last_manual = now  # 펌웨어와 같게: 성공한 mode · sp · set만 수동 시간 제한을 다시 시작
        return res

    def _cmd_mode(self, c: Command, now: float) -> tuple[bool, str | None]:
        if c.v not in ("auto", "manual"):
            return False, "range"
        if c.v == "manual":
            if self.seq is not None:
                return False, "busy"
            if self.mode != "manual":
                self.mode = "manual"
                self.last_manual = now
                self._evt(now, "mode", "to_manual", "cmd")
            return True, None
        if self.mode != "auto":
            self._to_auto(now, "cmd")
        return True, None

    def _cmd_sp(self, c: Command) -> tuple[bool, str | None]:
        if c.k is None or c.k not in SP_SPEC:
            return False, "unknown_k"
        lo, hi, _d = SP_SPEC[c.k]
        if not is_number(c.v) or not lo <= c.v <= hi:
            return False, "range"
        self.sp[c.k] = float(c.v)
        return True, None

    def _cmd_set(self, c: Command, now: float) -> tuple[bool, str | None]:
        if self.mode != "manual":
            return False, "bad_mode"
        if c.k is None or c.k not in SET_SPEC:
            return False, "unknown_k"
        lo, hi, binary = SET_SPEC[c.k]
        if not is_number(c.v) or not lo <= c.v <= hi or (binary and c.v not in (0, 1)):
            return False, "range"
        if c.k in DOOR_KEYS:
            name = DOOR_KEYS[c.k]
            if c.v == 1:
                other = "door_in" if name == "door_out" else "door_out"
                if self.doors[other].state != "closed" or self.servo.busy_with(other):
                    return False, "interlock"
                self._door(now, name, "open")
            else:
                self._door(now, name, "closed")
            return True, None
        if c.k == "sh.blow":
            self._set_blow(now, c.v == 1)
            return True, None
        self.out[c.k] = float(c.v)
        return True, None

    def _cmd_seq(self, c: Command, now: float) -> tuple[bool, str | None]:
        if self.mode != "auto":
            return False, "bad_mode"
        doors_idle = all(d.state == "closed" for d in self.doors.values()) and self.servo.active is None and not self.servo.queue
        if self.seq is not None or not doors_idle:
            return False, "busy"
        kind = "in" if c.op == "enter" else "out"
        self.seq = {"kind": kind, "timed_out": False, "deadline": None}
        if kind == "in":
            self._evt(now, "sh", "enter_start")
            self.phase = "in_open1"
            self._door(now, "door_out", "open")
        else:
            self._evt(now, "sh", "exit_start")
            self.phase = "out_open2"
            self._door(now, "door_in", "open")
        return True, None

    # ── 모드 · 안전 ──
    def _enter_estop(self, now: float, why: str) -> None:
        if self.mode == "estop":
            return
        self.mode = "estop"
        self._evt(now, "mode", "to_estop", why)
        if self.blow:
            self._set_blow(now, False)
        if self.seq is not None:
            self._evt(now, "sh", "seq_abort")
            self.seq = None
            self.phase = "idle"
        if self.servo.active is not None:
            self.doors[self.servo.active[0]].settled = "unknown"  # 중간에 힘이 풀림
        self.servo.clear()  # 서보 힘을 풀어 문을 손으로 움직일 수 있게
        for k in ("air.fan_sh", "th.dehum", "th.reheat", "th.hum_fan"):
            self.out[k] = 0

    def _reset_from_estop(self, now: float) -> None:
        self.mode = "auto"
        self._evt(now, "mode", "to_auto", "reset")
        # 두 문을 하나씩 닫힘으로 — 닫혀 있지 않은 문(열림 · 중간에 멈춤)부터 (닫힌 문을 먼저 움직이면 두 문 감시에 걸림)
        names = sorted(("door_in", "door_out"), key=lambda n: self._door_shut(n))
        for name in names:
            self._door(now, name, "closed", force=True)

    def _to_auto(self, now: float, why: str) -> None:
        self.mode = "auto"
        self._evt(now, "mode", "to_auto", why)
        self._set_blow(now, False)
        self.out["air.fan_sh"] = 0
        for name, d in self.doors.items():  # 수동에서 열어 둔 문은 자동이 닫아요 (가정)
            if d.state != "closed" or self.servo.opening(name):
                self._door(now, name, "closed")

    def inject_trip(self, why: str, now: float, latched: bool = True) -> None:
        """시험용 — 모듈이 위험을 알림 → 비상 정지 (`latched`면 clear_trip() 전까지 reset 거절)."""
        with self.lock:
            self._evt(now, "safety", "trip", why)
            if latched:
                self.trip = why
            self._enter_estop(now, "trip")

    def clear_trip(self) -> None:
        with self.lock:
            self.trip = None

    # ── 문 · 분사 ──
    def _door(self, now: float, name: str, target: str, force: bool = False) -> None:
        d = self.doors[name]
        if not force and not self.servo.busy_with(name) and d.settled == target and d.state == target:
            return
        if not self.servo.request(name, target):
            self._evt(now, "servo", "queue_full")

    def _set_blow(self, now: float, on: bool) -> None:
        if on == self.blow:
            return
        self.blow = on
        self._evt(now, "sh", "blow_start" if on else "blow_end")

    # ── 박자 ──
    def tick(self, now: float) -> None:
        with self.lock:
            if not self.booted:
                if now >= self.hello_due:
                    self.booted = True
                    self.last_rx = now
                    self.last_manual = now
                    self.cycle = now
                    self.sent = set()
                    self._emit({"t": "hello", "fw": self.cfg.fw, "proto": PROTO})
                return
            self._servo_step(now)
            self._occupancy(now)
            if self.seq is not None:
                self._seq_step(now)
            self._watchdogs(now)
            self._physics(now)
            self._schedule(now)

    def _door_shut(self, name: str) -> bool:
        """문이 확실히 닫혀 있음 — 다 움직인 상태가 닫힘이고, 움직이는 중이면 닫힘 → 닫힘(다시 닫기)일 때만.

        tel의 `moving`이 비상 정지 뒤에 남아 있어도(서보 힘이 풀려 멈춤) 서보 줄 기준으로 봐요 (메가 safety.cpp와 같은 생각).
        """
        d = self.doors[name]
        target = self.servo.moving(name)
        if target is None:
            return d.settled == "closed"
        return d.settled == "closed" and target == "closed"

    def _servo_step(self, now: float) -> None:
        finished, started = self.servo.step(now)
        for name, target in finished:
            d = self.doors[name]
            prev = d.settled
            d.settled = target
            d.state = target
            if prev != target:
                self._evt(now, "sh", f"{name}_{'open' if target == 'open' else 'closed'}")
        for name, _target in started:
            self.doors[name].state = "moving"
        # 안전 감시 (두 번째 확인) — 비상 정지 중에는 서보가 멈춰 있어 보지 않고, trip은 조건이 생길 때 한 번만
        conflict = self.mode != "estop" and not self._door_shut("door_out") and not self._door_shut("door_in")
        if conflict and not self.interlock_trip:
            self.inject_trip("interlock", now, latched=False)
        self.interlock_trip = conflict

    def _occupancy(self, now: float) -> None:
        if self.person is not None:
            self.person.step(now, self.doors, self.seq["kind"] if self.seq else None)
        base = OCC_DIST_CM if (self.person is not None and self.person.in_shower) else self._empty_cm
        noise = (self.channels.get("sh.dist_cm").sim_noise if self.channels.get("sh.dist_cm") else 0.3) or 0.0
        self.dist = round(base + self.rng.gauss(0, noise), 2)
        raw = self.dist is not None and self.dist < self._empty_cm - self.sp["sh.occ_cm"]
        if raw:
            self._occ_clear_since = None
            if not self.occ:
                self.occ = True
                if self.phase in ("in_open1", "out_open2"):  # 펌웨어와 같게: 들어오기 기다릴 때만 알림
                    self._evt(now, "sh", "detected")
        elif self.occ:
            if self._occ_clear_since is None:
                self._occ_clear_since = now
            elif now - self._occ_clear_since >= OCC_CLEAR_MS:
                self.occ = False
                self._occ_clear_since = None
                if self.phase in ("in_open2", "out_open1"):  # 펌웨어와 같게: 나가기 기다릴 때만 알림
                    self._evt(now, "sh", "left")

    def _seq_step(self, now: float) -> None:
        s = self.seq
        assert s is not None
        d_out, d_in = self.doors["door_out"], self.doors["door_in"]

        def start_timer(seconds: float) -> None:
            if s["deadline"] is None:
                s["deadline"] = now + seconds * 1000

        def expired() -> bool:
            return s["deadline"] is not None and now >= s["deadline"]

        def go(phase: str, door: str | None = None, target: str = "closed", timed_out: bool = False) -> None:
            s["deadline"] = None
            if timed_out:
                s["timed_out"] = True
            self.phase = phase
            if door:
                self._door(now, door, target)

        def closed(d: Door) -> bool:
            return d.state == "closed" and not self.servo.busy_with(d.name)

        p = self.phase
        if p == "in_open1" and d_out.state == "open":
            start_timer(self.sp["sh.wait_s"])
            if self.occ:
                go("in_close1", "door_out")
            elif expired():
                self._door(now, "door_out", "closed")  # 펌웨어 sh.cpp와 같게: 문 닫기 → 바로 seq_timeout → idle
                self._end_seq(now, "seq_timeout")
        elif p == "in_close1" and closed(d_out):
            if s["timed_out"]:
                self._end_seq(now, "seq_timeout")
            else:
                go("in_blow")
                self._set_blow(now, True)
                start_timer(self.sp["sh.blow_s"])
        elif p == "in_blow" and expired():
            self._set_blow(now, False)
            go("in_open2", "door_in", "open")
        elif p == "in_open2" and d_in.state == "open":
            start_timer(self.sp["sh.leave_s"])
            if not self.occ:
                go("in_close2", "door_in")
            elif expired():
                self._evt(now, "sh", "seq_timeout")  # 펌웨어와 같게: 먼저 seq_timeout → 문 닫힘 단계 (seq_done 없음)
                go("in_close2", "door_in", timed_out=True)
        elif p == "in_close2" and closed(d_in):
            self._end_seq(now, None if s["timed_out"] else "seq_done")
        elif p == "out_open2" and d_in.state == "open":
            start_timer(self.sp["sh.wait_s"])
            if self.occ:
                go("out_close2", "door_in")
            elif expired():
                self._door(now, "door_in", "closed")  # 펌웨어 sh.cpp와 같게: 문 닫기 → 바로 seq_timeout → idle
                self._end_seq(now, "seq_timeout")
        elif p == "out_close2" and closed(d_in):
            if s["timed_out"]:
                self._end_seq(now, "seq_timeout")
            else:
                go("out_open1", "door_out", "open")
        elif p == "out_open1" and d_out.state == "open":
            start_timer(self.sp["sh.leave_s"])
            if not self.occ:
                go("out_close1", "door_out")
            elif expired():
                self._evt(now, "sh", "seq_timeout")  # 펌웨어와 같게: 먼저 seq_timeout → 문 닫힘 단계 (seq_done 없음)
                go("out_close1", "door_out", timed_out=True)
        elif p == "out_close1" and closed(d_out):
            self._end_seq(now, None if s["timed_out"] else "seq_done")

    def _end_seq(self, now: float, name: str | None) -> None:
        self.seq = None
        self.phase = "idle"
        if name:
            self._evt(now, "sh", name)

    def _watchdogs(self, now: float) -> None:
        if self.link_ok and now - self.last_rx >= self.cfg.link_timeout_s * 1000:
            self.link_ok = False
            self._evt(now, "comm", "link_lost")
            if self.mode == "manual":
                self._to_auto(now, "link")
        if self.mode == "manual" and now - self.last_manual >= self.cfg.manual_timeout_s * 1000:
            self._to_auto(now, "timeout")

    def left_s(self, now: float) -> int:
        if self.seq is None or self.seq["deadline"] is None:
            return 0
        return max(0, math.ceil((self.seq["deadline"] - now) / 1000))

    # ── 가짜 air · th (지연 1차 · 문이 열리면 차압이 떨어지고 먼지가 늘어남) ──
    def _physics(self, now: float) -> None:
        dt = max(0.0, (now - self._phys_t) / 1000.0)
        self._phys_t = now
        if dt <= 0:
            return

        def lag(cur: float, target: float, tau: float) -> float:
            return cur + (target - cur) * (1 - math.exp(-dt / tau))

        drop = 0.0
        if self.doors["door_out"].state != "closed":
            drop += 9.0
        if self.doors["door_in"].state != "closed":
            drop += 6.0
        self.phys["dp"] = lag(self.phys["dp"], max(0.5, self.sp["air.dp_pa"] - drop), 1.5)
        self.phys["pm"] = lag(self.phys["pm"], 6.0 if drop else 0.0, 4.0 if drop else 20.0)
        fan_sh = BLOW_FAN_PCT if self.blow else self.out["air.fan_sh"]
        self.phys["rpm_sh"] = lag(self.phys["rpm_sh"], 1650 * fan_sh / 100, 1.0)
        self.phys["rpm_ch"] = lag(self.phys["rpm_ch"], 2100 * self.out["air.fan_ch"] / 100, 1.5)

    def _num(self, tag: str, value: float | None = None) -> float | None:
        ch = self.channels.get(tag)
        if self.faults.null_pct and self.rng.random() * 100 < self.faults.null_pct:
            return None  # 센서 오류 흉내
        base = value if value is not None else (ch.sim_base if ch and ch.sim_base is not None else 0.0)
        noise = ch.sim_noise if ch and ch.sim_noise else 0.0
        return round(base + (self.rng.gauss(0, noise) if noise else 0.0), 2)

    def bundle(self, src: str, now: float) -> dict[str, Any]:
        if src == "sh":
            return {
                "door_out": self.doors["door_out"].state,
                "door_in": self.doors["door_in"].state,
                "dist_cm": self.dist,
                "occ": self.occ,
                "blow": self.blow,
                "phase": self.phase,
                "left_s": self.left_s(now),
            }
        special: dict[str, Any] = {
            "air.dp_pa": self._num("air.dp_pa", self.phys["dp"]),
            "air.fan_ch_pct": round(self.out["air.fan_ch"], 2),
            "air.fan_sh_pct": BLOW_FAN_PCT if self.blow else round(self.out["air.fan_sh"], 2),
            "air.rpm_ch1": self._num("air.rpm_ch1", self.phys["rpm_ch"]),
            "air.rpm_ch2": self._num("air.rpm_ch2", self.phys["rpm_ch"] - 10),
            "air.rpm_sh": self._num("air.rpm_sh", self.phys["rpm_sh"]) if self.phys["rpm_sh"] > 1 else 0,
            "air.pm25": self._num("air.pm25", 3 + self.phys["pm"]),
            "th.rh_main": self._num("th.rh_main", self.sp["th.rh"]),
            "th.t_main": self._num("th.t_main", self.sp["th.t"]),
            "th.rh_work": self._num("th.rh_work", self.sp["th.rh"] + 1),
            "th.t_work": self._num("th.t_work", self.sp["th.t"] + 0.2),
            "th.pel_dehum_pct": round(self.out["th.dehum"], 2),
            "th.pel_reheat_pct": round(self.out["th.reheat"], 2),
            "th.hum_fan": bool(self.out["th.hum_fan"]),
        }
        out: dict[str, Any] = {}
        for ch in self.channels.by_src(src):
            if ch.tag in special:
                out[ch.key] = special[ch.tag]
            elif ch.kind == "bool":
                out[ch.key] = False
            elif ch.kind == "number":
                out[ch.key] = self._num(ch.tag)
        return out

    def tel_lines(self, src: str, now: float) -> list[dict[str, Any]]:
        """한 묶음 → tel 줄 (200바이트가 넘으면 같은 src로 나눠요 · 보고서 참고)."""
        v = self.bundle(src, now)
        ms = self.ms(now)
        whole = {"t": "tel", "ms": ms, "src": src, "v": v}
        if len(_dumps(whole)) + 1 <= MAX_MEGA_LINE:
            return [whole]
        parts: list[dict[str, Any]] = []
        cur: dict[str, Any] = {}
        for key, value in v.items():
            trial = {**cur, key: value}
            if cur and len(_dumps({"t": "tel", "ms": ms, "src": src, "v": trial})) + 1 > MAX_MEGA_LINE:
                parts.append(cur)
                cur = {key: value}
            else:
                cur = trial
        if cur:
            parts.append(cur)
        return [{"t": "tel", "ms": ms, "src": src, "v": p} for p in parts]

    def _schedule(self, now: float) -> None:
        if now - self.cycle >= 1000:
            self.cycle += 1000 * math.floor((now - self.cycle) / 1000)
            self.sent = set()
            self._parts = {}
        off = now - self.cycle
        if "hb" not in self.sent:
            self.sent.add("hb")
            self._emit({
                "t": "hb", "ms": self.ms(now), "mode": self.mode,
                "loop": self.rng.choice((1, 2, 2, 3)), "lmax": self.rng.randint(14, 33),
                "ram": 2210 + self.rng.randint(-8, 8),
            })
        for src, offset in TEL_OFFSETS_MS:
            if src in self.sent or off < offset:
                continue
            parts = self._parts.get(src)
            if parts is None:
                parts = self._parts[src] = self.tel_lines(src, now)
                self._parts_done[src] = 0
            done = self._parts_done.get(src, 0)
            while done < len(parts) and off >= offset + done * PART_GAP_MS:
                self._emit({**parts[done], "ms": self.ms(now)})  # ms는 보내는 순간 (나눠 보낸 줄의 ms가 줄지 않게)
                done += 1
            self._parts_done[src] = done
            if done >= len(parts):
                self.sent.add(src)


class FakeMegaServer:
    """TCP 서버 하나 = 시리얼 포트 하나 (새로 연결하면 이전 연결을 닫고 메가처럼 리셋)."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 7000,
        cfg: SimConfig | None = None,
        faults: Faults | None = None,
        *,
        channels: ChannelRegistry | None = None,
        seed: int | None = None,
        reset_on_connect: bool = True,
    ) -> None:
        self.host = host
        self.port = port
        self.cfg = cfg or SimConfig()
        self.faults = faults or Faults()
        self.rng = random.Random(seed)
        self.reset_on_connect = reset_on_connect
        self.model = MegaModel(self.cfg, channels or ChannelRegistry.load(), self.rng, self._on_emit, self.faults)
        self._sock: socket.socket | None = None
        self._conn: socket.socket | None = None
        self._conn_lock = threading.Lock()
        self._gen = 0
        self._connected_at = 0.0
        self._fault_flags: set[str] = set()
        self._silent_until = 0.0
        self._out: list[tuple[float, int, bytes, int]] = []
        self._seq = itertools.count()
        self._out_cond = threading.Condition()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self.address: tuple[str, int] = (host, port)
        self.stats = {"connections": 0, "tx_lines": 0, "dropped_acks": 0, "garbage": 0, "dropped_cmds": 0}

    @staticmethod
    def now() -> float:
        return time.monotonic() * 1000.0

    # ── 시작 · 정지 ──
    def start(self) -> tuple[str, int]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.host, self.port))
        sock.listen(2)
        sock.settimeout(0.2)
        self._sock = sock
        self.address = sock.getsockname()[:2]
        self.model.boot(self.now())  # 연결 전에도 켜져 있는 메가
        for target, name in ((self._accept_loop, "sim-accept"), (self._tick_loop, "sim-tick"), (self._writer_loop, "sim-tx")):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            self._threads.append(t)
        log.info("가짜 메가 대기: socket://%s:%s", *self.address)
        return self.address

    @property
    def url(self) -> str:
        return f"socket://{self.address[0]}:{self.address[1]}"

    def stop(self) -> None:
        self._stop.set()
        with self._out_cond:
            self._out_cond.notify_all()
        self._close_conn()
        if self._sock is not None:
            self._sock.close()
        for t in self._threads:
            t.join(timeout=1.0)

    def reboot(self) -> None:
        """시험용 — 연결은 그대로 두고 메가만 재시작 (ms가 0부터)."""
        self.model.boot(self.now())

    def silence(self, seconds: float) -> None:
        """시험용 — 지금부터 seconds 동안 아무것도 보내지 않음 (메가 멈춤 흉내)."""
        self._silent_until = self.now() + seconds * 1000

    # ── 내부 ──
    def _close_conn(self, only: socket.socket | None = None) -> None:
        """연결 닫기 — `only`를 주면 지금 연결이 그 연결일 때만 (옛 reader가 새 연결을 닫지 않게)."""
        conn: socket.socket | None
        with self._conn_lock:
            if only is not None and self._conn is not only:
                conn = only  # 옛 연결만 닫음
            else:
                conn, self._conn = self._conn, None
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass

    def _accept_loop(self) -> None:
        assert self._sock is not None
        while not self._stop.is_set():
            try:
                conn, addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self._close_conn()
            with self._out_cond:
                self._out.clear()
            with self._conn_lock:
                self._gen += 1
                self._conn = conn
            self._connected_at = self.now()
            self._fault_flags = set()
            self.stats["connections"] += 1
            if self.reset_on_connect:
                self.model.boot(self.now())  # 포트를 열면 메가가 리셋 (DTR)
            log.info("연결: %s (gen %s)", addr, self._gen)
            threading.Thread(target=self._reader, args=(conn, self._gen), name="sim-rx", daemon=True).start()

    def _drop_cmd(self) -> bool:
        if self.faults.drop_cmd_pct and self.rng.random() * 100 < self.faults.drop_cmd_pct:
            self.stats["dropped_cmds"] += 1
            return True
        return False

    def _reader(self, conn: socket.socket, gen: int) -> None:
        while not self._stop.is_set() and gen == self._gen:
            try:
                data = conn.recv(4096)
            except OSError:
                break
            if not data:
                break
            self.model.feed_bytes(data, self.now(), self._drop_cmd)
        self._close_conn(conn)  # 이 reader의 연결만 (그사이 새 연결이 왔으면 새 연결은 그대로)

    def _tick_loop(self) -> None:
        while not self._stop.wait(0.01):
            now = self.now()
            f = self.faults
            if self._conn is not None:
                since = (now - self._connected_at) / 1000.0
                if f.reset_after_s is not None and since >= f.reset_after_s and "reset" not in self._fault_flags:
                    self._fault_flags.add("reset")
                    log.info("고장 흉내: 리셋")
                    self.model.boot(now)
                if f.silence_after_s is not None and since >= f.silence_after_s and "silence" not in self._fault_flags:
                    self._fault_flags.add("silence")
                    self.silence(f.silence_for_s)
            try:
                self.model.tick(now)
            except Exception:  # noqa: BLE001 — 가짜 메가가 시험 도중 죽지 않게
                log.exception("모델 오류")

    def _on_emit(self, msg: dict[str, Any]) -> None:
        now = self.now()
        if now < self._silent_until:
            return
        f = self.faults
        line = (_dumps(msg) + "\n").encode("ascii")
        due = now
        if msg.get("t") == "ack":
            if f.drop_ack_pct and self.rng.random() * 100 < f.drop_ack_pct:
                self.stats["dropped_acks"] += 1
                return
            due += f.slow_ack_ms
        if f.garbage_pct and self.rng.random() * 100 < f.garbage_pct:
            self.stats["garbage"] += 1
            junk = self.rng.choice([b"\xff\xfe@#\n", line[: max(3, len(line) // 2)].rstrip(b"\n") + b"\n", b"{{{\n"])
            self._queue(now, junk)
        self._queue(due, line)

    def _queue(self, due: float, line: bytes) -> None:
        with self._out_cond:
            heapq.heappush(self._out, (due, next(self._seq), line, self._gen))
            self._out_cond.notify()

    def _writer_loop(self) -> None:
        while not self._stop.is_set():
            with self._out_cond:
                while not self._out and not self._stop.is_set():
                    self._out_cond.wait(0.2)
                if self._stop.is_set():
                    return
                due, _s, line, gen = self._out[0]
                wait = (due - self.now()) / 1000.0
                if wait > 0:
                    self._out_cond.wait(min(wait, 0.05))
                    continue
                heapq.heappop(self._out)
            conn = self._conn
            if conn is None or gen != self._gen:
                continue
            try:
                conn.sendall(line)
                self.stats["tx_lines"] += 1
            except OSError:
                self._close_conn(conn)
