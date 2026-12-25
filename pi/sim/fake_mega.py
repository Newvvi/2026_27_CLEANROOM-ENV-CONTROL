"""가짜 메가 — 메가_라즈베리파이_메시지_형식.md v0.3처럼 행동하는 TCP 서버 (pyserial `socket://127.0.0.1:7000`).

- 연결하면 메가처럼 리셋 → `boot_ms` 뒤 hello → hb(+0.0초) · air(+0.1) · th(+0.3) · sh(+0.5)
- 모든 op · 모드 · 같은 id 8개 기억 · 연결 끊김 3초 · 수동 10분 · 비상 정지 · reset
- 서보 줄 (한 번에 하나 · `servo_ms`) · 출입 순서 (6장 · 메가 air_shower.cpp와 같은 단계) · 사람 모형 (`person`, 기본 끔)
- 켜는 순서 · 준비됨: 기본은 기다리지 않음 (`real_times`면 진짜 시간 — 팬 먼저 30초 · 준비됨 30초)
- 고장 흉내: ack 버리기 · 명령 버리기 · 깨진 줄 · 느린 ack · null 값 · N초 뒤 리셋 · 조용히 있기 · 거리 센서 끊김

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

# `sp` 키: (최소, 최대, 기본) — sh는 메가_라즈베리파이_메시지_형식.md 5장 · air · th는 가짜 목표값 (가정)
SP_SPEC: dict[str, tuple[float, float, float]] = {
    "sh.blow_s": (3, 60, 10),
    "sh.wait_s": (5, 120, 20),
    "sh.leave_s": (5, 120, 30),
    "sh.occ_cm": (2, 20, 5),
    "sh.ilk_s": (0.5, 10, 1.5),
    "sh.purge_s": (0, 30, 3),
    "th.rh": (30, 70, 45),
    "th.t": (18, 28, 21),
    "air.dp_pa": (5, 25, 12),
}
SP_FLAGS: dict[str, tuple[int, ...]] = {"sh.dc": (0, 1), "th.kit_ok": (1,)}  # 정해진 값만 받는 키 (문 접점 보기 · 잠근 키트 풀기)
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
OCC_CLEAR_MS = 1000  # "occ 아님 1초" = 나감
OCC_SETTLE_MS = 500  # 문이 멈춘 뒤 이만큼은 감지를 바꾸지 않음
OCC_IDLE_MS = 2000  # 대기 중 감지가 이만큼 이어지면 drain
DIST_DEAD_MS = 3000  # 거리 값이 이만큼 없으면 sensor_fault
DIST_OK_MS = 1000
ENV_STALE_MS = 10000  # env가 이만큼 안 오면 S2(DHT11) 값으로
READY_DP_PA = 10.0
READY_CNT05 = 35.0
FAN_RPM_MIN = 300.0
IN_SEQ = ("in_open1", "in_close1", "in_blow", "in_open2", "in_close2", "out_open2", "out_close2", "out_open1", "out_close1")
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
    real_times: bool = False  # 팬 먼저 · 준비됨을 진짜 시간으로
    fw: str = "0.3.1-sim"

    @property
    def fan_first_ms(self) -> int:
        return 30000 if self.real_times else 0

    @property
    def ready_ms(self) -> tuple[int, int, int]:
        """(이어져야 준비됨 · 이어서 깨지면 준비 중 · 문이 닫힌 뒤 세지 않는 시간)"""
        return (30000, 10000, 15000) if self.real_times else (0, 0, 0)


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
    dist_dead_after_s: float | None = None  # 켜진 뒤 N초부터 거리 값 null
    dist_dead_for_s: float = 10.0


@dataclass
class Door:
    name: str
    state: str = "closed"  # tel 값: closed · open · moving
    settled: str = "closed"  # 마지막으로 다 움직인 상태 (unknown = 비상 정지로 중간에 멈춤)
    tgt: str | None = "closed"  # 지금 목표 (None = 비상 정지로 끊겨 모름)
    told: str | None = None  # 마지막으로 evt를 보낸 상태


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
            if seq_kind == "drain" and out_open:
                self._walk(now, "out")
            elif self.heading == "in" and in_open:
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
        self.phase = "drain_close"  # 켜지면 두 문을 닫고 안을 본 뒤 idle
        self.step = 0
        self.phase_t = now
        self.busy_t = now
        self.timed_out = False
        self.exit_q = False
        self.fault_why = ""
        self.occ = True  # 모르면 "사람 있음"
        self.still_t = self.empty_t = now
        self.dist: float | None = self._empty_cm
        self.dist_val_t = self.dist_null_t = now
        self.dist_dead = False
        self.started = False  # 팬 먼저가 끝남
        self.start_t = now
        self.fan_told = False
        self.ready = False
        self.ready_acc = 0.0
        self.ready_t = now
        self.door_open_t = now
        self.env: tuple[float, float] | None = None
        self.env_t = now
        self.env_src = ""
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
        self.phys = {"dp": self.sp["air.dp_pa"], "pm": 0.0, "rpm_sh": 0.0, "rpm_ch": 2100 * 0.55, "cnt05": 10.0}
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

    def _evt(self, now: float, src: str, name: str, why: str | None = None, v: float | None = None) -> None:
        msg: dict[str, Any] = {"t": "evt", "ms": self.ms(now), "src": src, "name": name}
        if why:
            msg["why"] = why
        if v is not None:
            msg["v"] = round(v, 2)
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
            self._rx_activity(now)  # 펌웨어 communication.cpp와 같게: JSON으로 읽힌 줄만 "파이가 살아 있음"
        if isinstance(parsed, BadLine):
            self.stats["bad_lines"] += 1
            self._evt(now, "comm", "bad_line", parsed.why)
            return
        if parsed.op == "ping":
            return
        if parsed.op == "env":  # 메인 온습도 값 · id · ack 없음
            self.env, self.env_t = parsed.v, now
            return
        assert parsed.id is not None
        prev = self.ring.get(parsed.id)
        if prev is not None:
            self.stats["dups"] += 1
            if parsed.op == "estop":
                self._enter_estop(now, "cmd")  # 펌웨어와 같게: 같은 id라도 비상 정지는 다시 실행 (메가_라즈베리파이_메시지_형식.md 4장)
            self._emit({**prev, "dup": True})
            return
        ok, why = self._execute(parsed, now)
        ack: dict[str, Any] = {"t": "ack", "id": parsed.id, "ok": ok}
        if ok and why == "q":
            ack["q"] = True  # 기억해 둠 (exit)
        elif why:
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
            return self._cmd_seq(c, now)  # enter · exit · clear
        if was_manual and self.mode == "manual" and res[0]:
            self.last_manual = now  # 펌웨어와 같게: 성공한 mode · sp · set만 수동 시간 제한을 다시 시작
        return res

    def _cmd_mode(self, c: Command, now: float) -> tuple[bool, str | None]:
        if c.v not in ("auto", "manual"):
            return False, "range"
        if c.v == "manual":
            if self.phase in IN_SEQ:
                return False, "busy"
            if self.mode != "manual":
                self.mode = "manual"
                self.exit_q = False
                self._go(now, "idle")
                self.last_manual = now
                self._evt(now, "mode", "to_manual", "cmd")
            return True, None
        if self.mode != "auto":
            self._to_auto(now, "cmd")
        return True, None

    def _cmd_sp(self, c: Command) -> tuple[bool, str | None]:
        if c.k in SP_FLAGS:
            return (True, None) if is_number(c.v) and c.v in SP_FLAGS[c.k] else (False, "range")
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
        if c.op == "clear":  # 사람이 안을 눈으로 보고 알림
            if self.phase == "fault":
                if self.dist_dead:
                    return False, "sensor"
                self._go(now, "fault_close")
                return True, None
            if self.phase == "drain":
                self._go(now, "drain_close")
                return True, None
            return False, "bad_mode"
        if self.phase in ("fault", "fault_close"):
            return False, self.fault_why
        idle = self.phase == "idle" and not self.occ
        if c.op == "enter":
            if not idle or self.exit_q:
                return False, "busy"
            if not self.ready:
                return False, "not_ready"  # 차압 · 먼지가 아직
            self._start_seq(now, "in")
        else:  # 나가기는 준비 중에도 됨
            if self.exit_q:
                return False, "busy"
            if not idle:
                self.exit_q = True  # 지금 순서가 끝나면 이어서
                return True, "q"
            self._start_seq(now, "out")
        self._fsm(now)
        return True, None

    # ── 모드 · 안전 ──
    def _enter_estop(self, now: float, why: str) -> None:
        if self.mode == "estop":
            return
        self.mode = "estop"
        self._evt(now, "mode", "to_estop", why)
        if self.blow:
            self._set_blow(now, False)
        if self.phase in IN_SEQ:
            self._evt(now, "sh", "seq_abort")
        self._go(now, "idle")
        self.exit_q = False
        if self.servo.active is not None:
            self.doors[self.servo.active[0]].settled = "unknown"  # 중간에 힘이 풀림
            self.doors[self.servo.active[0]].tgt = None
        self.servo.clear()  # 서보 힘을 풀어 문을 손으로 움직일 수 있게
        for k in ("air.fan_sh", "th.dehum", "th.reheat", "th.hum_fan"):
            self.out[k] = 0  # P12 Pro ×2 (air.fan_ch)는 그대로 돌아요

    def _reset_from_estop(self, now: float) -> None:
        self.mode = "auto"
        self._evt(now, "mode", "to_auto", "reset")
        self._shut_all(now)
        self._go(now, "drain_close")
        self._ready_restart(now)

    def _shut_all(self, now: float) -> None:
        """두 문을 하나씩 닫힘으로 — 닫혀 있지 않은 문(열림 · 중간에 멈춤)부터 (닫힌 문을 먼저 움직이면 두 문 감시에 걸림)."""
        for name in sorted(("door_in", "door_out"), key=lambda n: self._door_shut(n)):
            self.doors[name].told = None  # 닫힘 evt를 다시 보냄
            self._door(now, name, "closed", force=True)

    def _to_auto(self, now: float, why: str) -> None:
        self.mode = "auto"
        self._evt(now, "mode", "to_auto", why)
        self._set_blow(now, False)
        self.out["air.fan_sh"] = 0
        shut = self._closed("door_out") and self._closed("door_in")
        self._go(now, "idle" if shut else "drain_close")  # 수동에서 열어 둔 문은 자동이 닫고 안을 봐요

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
        if not force and d.tgt == target:
            return  # 이미 그쪽 (움직이는 중 포함)
        if not self.servo.request(name, target):
            self._evt(now, "servo", "queue_full")
            return
        d.tgt = target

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
                    self._shut_all(now)
                    self.dist_val_t = self.dist_null_t = self.still_t = self.empty_t = now
                    self._go(now, "drain_close")
                    self._ready_restart(now)
                return
            self._env_step(now)
            self._servo_step(now)
            self._occupancy(now)
            if self.mode == "auto":
                self._fsm(now)
            self._physics(now)
            self._ready_step(now)
            self._watchdogs(now)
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
            d.settled = target
            d.state = target
            if d.told != target:
                d.told = target
                self._evt(now, "sh", f"{name}_{'open' if target == 'open' else 'closed'}")
        for name, _target in started:
            self.doors[name].state = "moving"
        # 안전 감시 (두 번째 확인) — 비상 정지 중에는 서보가 멈춰 있어 보지 않고, trip은 조건이 생길 때 한 번만
        conflict = self.mode != "estop" and not self._door_shut("door_out") and not self._door_shut("door_in")
        if conflict and not self.interlock_trip:
            self.inject_trip("interlock", now, latched=False)
        self.interlock_trip = conflict

    # ── 온습도 값 출처 · 켜는 순서 · 준비됨 (메가 temp_humid_reference.cpp · ready.cpp와 같은 규칙) ──
    def _env_step(self, now: float) -> None:
        src = "main" if self.env is not None and now - self.env_t < ENV_STALE_MS else "backup"  # S2는 늘 있다고 봄
        if src != self.env_src:
            self.env_src = src
            self._evt(now, "th", "env_src", src)

    def _ready_restart(self, now: float) -> None:
        self.started = self.fan_told = self.ready = False
        self.ready_acc = 0.0
        self.start_t = self.ready_t = now
        self.door_open_t = now

    def _ready_step(self, now: float) -> None:
        dt, self.ready_t = now - self.ready_t, now
        if not self.started and now - self.start_t >= self.cfg.fan_first_ms:
            if self.phys["rpm_ch"] >= FAN_RPM_MIN:
                self.started = True
                self._evt(now, "ready", "start_ok")
            elif not self.fan_told:
                self.fan_told = True
                self._evt(now, "ready", "fan_bad", v=self.phys["rpm_ch"])
        if any(d.settled != "closed" for d in self.doors.values()):
            self.door_open_t = now
        hold, lost, after = self.cfg.ready_ms
        if now - self.door_open_t < after:
            return  # 문이 열린 동안과 닫힌 뒤 잠깐은 세지 않음
        dp = self.phys["dp"] if self.cfg.real_times else self.sp["air.dp_pa"]  # 기본은 목표값으로 (문을 닫자마자 다시 시험할 수 있게)
        good = dp >= READY_DP_PA and self.phys["cnt05"] < READY_CNT05
        if good == self.ready:
            self.ready_acc = 0.0
            return
        self.ready_acc += dt
        if self.ready_acc >= (hold if good else lost):
            self.ready, self.ready_acc = good, 0.0
            self._evt(now, "ready", "ready" if good else "not_ready")

    # ── 에어샤워 순서 (메가 air_shower.cpp와 같은 단계) ──
    def _seq_kind(self) -> str | None:
        return next((k for k in ("in", "out", "drain") if self.phase.startswith(k)), None)

    def _occupancy(self, now: float) -> None:
        if self.person is not None:
            self.person.step(now, self.doors, self._seq_kind())
        base = OCC_DIST_CM if (self.person is not None and self.person.in_shower) else self._empty_cm
        noise = (self.channels.get("sh.dist_cm").sim_noise if self.channels.get("sh.dist_cm") else 0.3) or 0.0
        self.dist = round(base + self.rng.gauss(0, noise), 2)
        dead_at = self.faults.dist_dead_after_s
        if dead_at is not None and dead_at * 1000 <= now - self.t0 < (dead_at + self.faults.dist_dead_for_s) * 1000:
            self.dist = None
        if self.dist is None:
            self.dist_null_t = now
        else:
            self.dist_val_t = now
        if not self.dist_dead and now - self.dist_val_t >= DIST_DEAD_MS:
            self.dist_dead = True
            self._evt(now, "sh", "sensor_fault")
        elif self.dist_dead and now - self.dist_null_t >= DIST_OK_MS:
            self.dist_dead = False
            self._evt(now, "sh", "sensor_ok")

        if any(self.servo.busy_with(n) for n in self.doors):
            self.still_t = self.empty_t = now  # 움직이는 문이 거리 값을 흔듦 → 앞의 판단 그대로
            return
        if now - self.still_t < OCC_SETTLE_MS:
            self.empty_t = now
            return
        self.occ = self.dist is None or self._empty_cm - self.dist >= self.sp["sh.occ_cm"]  # 모르면 "사람 있음"
        if self.occ:
            self.empty_t = now

    def _closed(self, name: str) -> bool:
        d = self.doors[name]
        return d.tgt == "closed" and d.state == "closed" and not self.servo.busy_with(name)

    def _go(self, now: float, phase: str) -> None:
        self.phase = phase
        self.step = 0
        self.phase_t = self.busy_t = now

    def _start_seq(self, now: float, kind: str) -> None:
        self.timed_out = False
        self._set_blow(now, False)
        self._evt(now, "sh", "enter_start" if kind == "in" else "exit_start")
        self._go(now, "in_open1" if kind == "in" else "out_open2")

    def _finish(self, now: float, name: str) -> None:
        self._evt(now, "sh", name)
        self.timed_out = False
        self._go(now, "idle")

    def _start_drain(self, now: float) -> None:
        self._evt(now, "sh", "drain_start")
        self.timed_out = False
        self._go(now, "drain")

    def _open_step(self, now: float, door: str, other: str) -> bool:
        """다른 문이 닫힌 뒤에 연다 → 다 열렸으면 True (phase_t = 열린 때)."""
        if self.step == 0:
            self._door(now, other, "closed")
            if self._closed(other):
                self._door(now, door, "open")
                self.step = 1
            return False
        if self.step == 1:
            if self.doors[door].state == "open":
                self.step = 2
                self.phase_t = now
            return False
        return True

    def _close_step(self, now: float, door: str) -> bool:
        """닫는다 → 닫히고 ilk_s가 지나면 True (그때 안을 다시 봄)."""
        self._door(now, door, "closed")
        if not self._closed(door):
            self.phase_t = now
            return False
        return self._past(now, self.sp["sh.ilk_s"])

    def _past(self, now: float, seconds: float) -> bool:
        return now - self.phase_t >= seconds * 1000

    def _fsm(self, now: float) -> None:
        if self.phase != "fault" and self.dist_dead:
            self._set_blow(now, False)
            if self.phase in IN_SEQ:
                self._evt(now, "sh", "seq_abort")
            self.exit_q = self.timed_out = False
            self.fault_why = "sensor"
            self._go(now, "fault")
        p, sp = self.phase, self.sp
        if p == "idle":
            self._door(now, "door_out", "closed")
            self._door(now, "door_in", "closed")
            if not self.occ:
                self.busy_t = now
                if self.exit_q:
                    self.exit_q = False
                    self._start_seq(now, "out")
            elif now - self.busy_t >= OCC_IDLE_MS:
                self._start_drain(now)
        elif p in ("in_open1", "out_open2"):  # 들어오기를 기다림
            door, other = ("door_out", "door_in") if p == "in_open1" else ("door_in", "door_out")
            if not self._open_step(now, door, other):
                return
            if self.occ and self.dist is not None:
                self._evt(now, "sh", "detected")
                self.timed_out = False
            elif self._past(now, sp["sh.wait_s"]):
                self.timed_out = True
            else:
                return
            self._go(now, "in_close1" if p == "in_open1" else "out_close2")
        elif p in ("in_close1", "out_close2"):
            if not self._close_step(now, "door_out" if p == "in_close1" else "door_in"):
                return
            if self.occ:
                self.timed_out = False
                if p == "in_close1":
                    self._set_blow(now, True)
                self._go(now, "in_blow" if p == "in_close1" else "out_open1")
            elif self.timed_out:
                self._finish(now, "seq_timeout")
            else:  # 들어왔다가 도로 나감 → 다시 기다림
                self._go(now, "in_open1" if p == "in_close1" else "out_open2")
        elif p == "in_blow":
            if self.step == 0:
                if self._past(now, sp["sh.blow_s"]):
                    self._set_blow(now, False)
                    self.step = 1
            elif self._past(now, sp["sh.blow_s"] + sp["sh.purge_s"]):
                self._go(now, "in_open2")
        elif p == "in_open2":
            if not self._open_step(now, "door_in", "door_out"):
                return
            if now - self.empty_t >= OCC_CLEAR_MS:
                self._evt(now, "sh", "left")
                self._go(now, "in_close2")
            elif self._past(now, sp["sh.leave_s"]):
                self.timed_out = True
                self._go(now, "in_close2")
        elif p == "in_close2":
            if not self._close_step(now, "door_in"):
                return
            if not self.occ:
                self._finish(now, "seq_done")
            elif self.timed_out:  # 안 나감 → 바깥으로 내보냄
                self._evt(now, "sh", "seq_abort")
                self._start_drain(now)
            else:
                self._go(now, "in_open2")
        elif p == "out_open1":  # 밖으로 나갈 때까지 열어 둠
            if not self._open_step(now, "door_out", "door_in"):
                return
            if now - self.empty_t >= OCC_CLEAR_MS:
                self._evt(now, "sh", "left")
                self._go(now, "out_close1")
            elif not self.timed_out and self._past(now, sp["sh.leave_s"]):
                self.timed_out = True
                self._evt(now, "sh", "seq_timeout")
        elif p == "out_close1":
            if self._close_step(now, "door_out"):
                if self.occ:
                    self._go(now, "out_open1")
                else:
                    self._finish(now, "seq_done")
        elif p == "drain":
            if self._open_step(now, "door_out", "door_in") and now - self.empty_t >= OCC_CLEAR_MS:
                self._go(now, "drain_close")
        elif p in ("drain_close", "fault_close"):
            a, b = self._close_step(now, "door_out"), self._close_step(now, "door_in")
            if a and b:
                if self.occ:
                    self._start_drain(now)
                else:
                    self._go(now, "idle")
        elif p == "fault":  # 안쪽 문은 닫고 바깥문은 열어 둠 · clear까지
            self._door(now, "door_in", "closed")
            if self._closed("door_in"):
                self._door(now, "door_out", "open")

    def _watchdogs(self, now: float) -> None:
        if self.link_ok and now - self.last_rx >= self.cfg.link_timeout_s * 1000:
            self.link_ok = False
            self._evt(now, "comm", "link_lost")
            if self.mode == "manual":
                self._to_auto(now, "link")
        if self.mode == "manual" and now - self.last_manual >= self.cfg.manual_timeout_s * 1000:
            self._to_auto(now, "timeout")

    def left_s(self, now: float) -> int:
        total = {"in_open1": self.sp["sh.wait_s"], "out_open2": self.sp["sh.wait_s"],
                 "in_open2": self.sp["sh.leave_s"], "out_open1": self.sp["sh.leave_s"],
                 "in_blow": self.sp["sh.blow_s"] + self.sp["sh.purge_s"]}.get(self.phase)
        if total is None:
            return 0
        passed = (now - self.phase_t) / 1000 if self.phase == "in_blow" or self.step == 2 else 0.0
        return max(0, math.ceil(total - passed))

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
        self.phys["cnt05"] = 10.0 + self.phys["pm"]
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
                "ready": self.ready,
            }
        special: dict[str, Any] = {
            "air.dp_pa": self._num("air.dp_pa", self.phys["dp"]),
            "air.fan_ch_pct": round(self.out["air.fan_ch"], 2),
            "air.fan_sh_pct": BLOW_FAN_PCT if self.blow else round(self.out["air.fan_sh"], 2),
            "air.rpm_ch1": self._num("air.rpm_ch1", self.phys["rpm_ch"]),
            "air.rpm_ch2": self._num("air.rpm_ch2", self.phys["rpm_ch"] - 10),
            "air.rpm_sh": self._num("air.rpm_sh", self.phys["rpm_sh"]) if self.phys["rpm_sh"] > 1 else 0,
            "air.pm25": self._num("air.pm25", 3 + self.phys["pm"]),
            "air.cnt05": round(self.phys["cnt05"] + self.rng.gauss(0, 1)),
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
