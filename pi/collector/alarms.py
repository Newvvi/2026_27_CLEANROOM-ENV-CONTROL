"""경보 엔진 — ISA-18.2 방식.

상태: `normal` → (조건 · on_delay) → `unack` → 확인 → `acked` → (조건 사라짐 · off_delay) → `normal`
      `unack`에서 조건이 사라지면 → `rtn_unack` → 확인 → `normal`
더하기: 우선순위 1~3 (1이 가장 급함) · hi/lo + deadband · 오래된 값(stale) · 이벤트 경보 ·
운영자 보류(shelve · 시간이 지나면 풀림) · 설계상 억제(예: 문이 열려 있는 동안과 닫힌 뒤 N초 동안 차압 낮음을 새로 울리지 않음) ·
first-out (같은 묶음에서 처음 울린 경보 표시).
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

STATES = ("normal", "unack", "acked", "rtn_unack")
TYPES = ("hi", "lo", "eq", "ne", "stale", "event")
_OPS: dict[str, Callable[[Any, Any], bool]] = {
    "eq": lambda a, b: a == b,
    "ne": lambda a, b: a != b,
    "gt": lambda a, b: _num(a) and a > b,
    "ge": lambda a, b: _num(a) and a >= b,
    "lt": lambda a, b: _num(a) and a < b,
    "le": lambda a, b: _num(a) and a <= b,
    "in": lambda a, b: a in b,
}


def _num(x: Any) -> bool:
    if not isinstance(x, (int, float)) or isinstance(x, bool):
        return False
    try:
        return math.isfinite(x)
    except OverflowError:  # float로 바꿀 수 없을 만큼 큰 정수
        return False


class AlarmConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Cond:
    tag: str
    op: str
    value: Any

    def test(self, values: dict[str, Any]) -> bool:
        if self.tag not in values:
            return False
        try:
            return bool(_OPS[self.op](values[self.tag], self.value))
        except TypeError:
            return False


@dataclass(frozen=True)
class DoorSuppress:
    tags: tuple[str, ...]
    after_open_s: float
    after_close_s: float = 0.0


@dataclass(frozen=True)
class AlarmDef:
    id: str
    type: str
    msg: str
    priority: int = 2
    group: str = "sys"
    tag: str | None = None
    limit: float | None = None
    value: Any = None
    deadband: float = 0.0
    on_delay_s: float = 0.0
    off_delay_s: float = 0.0
    stale_s: float = 5.0
    match: dict[str, Any] | None = None
    hold_s: float = 10.0
    when: tuple[Cond, ...] = ()
    suppress: tuple[Cond, ...] = ()
    door: DoorSuppress | None = None
    assumed: bool = False

    def tags_used(self) -> set[str]:
        out = {c.tag for c in self.when + self.suppress}
        if self.tag:
            out.add(self.tag)
        if self.door:
            out.update(self.door.tags)
        return out


def _conds(items: Iterable[dict[str, Any]] | None) -> tuple[Cond, ...]:
    out = []
    for c in items or []:
        if c.get("op") not in _OPS:
            raise AlarmConfigError(f"조건 op는 {list(_OPS)}: {c}")
        out.append(Cond(str(c["tag"]), str(c["op"]), c.get("value")))
    return tuple(out)


def load_defs(path: Path) -> list[AlarmDef]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    defaults = raw.get("defaults", {})
    defs: list[AlarmDef] = []
    seen: set[str] = set()
    for item in raw.get("alarms", []):
        d = {**defaults, **item}
        aid = str(d.get("id", ""))
        if not aid or aid in seen:
            raise AlarmConfigError(f"경보 id가 없거나 겹침: {aid!r}")
        seen.add(aid)
        if d.get("type") not in TYPES:
            raise AlarmConfigError(f"{aid}: type은 {TYPES}")
        if int(d.get("priority", 2)) not in (1, 2, 3):
            raise AlarmConfigError(f"{aid}: priority는 1~3")
        if d["type"] in ("hi", "lo") and not _num(d.get("limit")):
            raise AlarmConfigError(f"{aid}: hi · lo에는 limit(숫자)")
        if d["type"] in ("hi", "lo", "eq", "ne", "stale") and not d.get("tag"):
            raise AlarmConfigError(f"{aid}: tag 필요")
        door = d.get("door_suppress")
        defs.append(AlarmDef(
            id=aid, type=d["type"], msg=str(d.get("msg", aid)), priority=int(d.get("priority", 2)),
            group=str(d.get("group", "sys")), tag=d.get("tag"), limit=d.get("limit"), value=d.get("value"),
            deadband=float(d.get("deadband", 0)), on_delay_s=float(d.get("on_delay_s", 0)),
            off_delay_s=float(d.get("off_delay_s", 0)), stale_s=float(d.get("stale_s", 5)),
            match=d.get("match"), hold_s=float(d.get("hold_s", 10)),
            when=_conds(d.get("when")), suppress=_conds(d.get("suppress")),
            door=DoorSuppress(tuple(door["tags"]), float(door.get("after_open_s", 0)), float(door.get("after_close_s", 0)))
            if door else None,
            assumed=bool(d.get("assumed", False)),
        ))
    return defs


@dataclass
class Alarm:
    d: AlarmDef
    state: str = "normal"
    active: bool = False
    raw: bool = False
    raw_since: float = 0.0
    value: Any = None
    since_ts: float | None = None
    shelved_until: float | None = None
    shelved_by: str | None = None
    shelve_reason: str = ""
    suppressed: bool = False
    first_out: bool = False
    event_until: float = -math.inf
    quiet_at: float = -math.inf  # 마지막으로 억제(when · suppress · 문)된 시각 → stale은 그 뒤부터 다시 셈
    was_quiet: bool = False
    history: list[str] = field(default_factory=list)


class AlarmEngine:
    """스레드 하나에서만 써요 (collector 루프). 바뀐 것은 전이(dict) 목록으로 돌려줘요."""

    def __init__(
        self,
        defs: list[AlarmDef],
        *,
        mono: Callable[[], float] = time.monotonic,
        wall: Callable[[], float] = time.time,
        max_shelve_min: float = 15,
        allow_shelve_p1: bool = False,
    ) -> None:
        self._mono = mono
        self._wall = wall
        self.max_shelve_min = max_shelve_min
        self.allow_shelve_p1 = allow_shelve_p1
        self.alarms: dict[str, Alarm] = {d.id: Alarm(d) for d in defs}
        self.values: dict[str, Any] = {}
        self.seen_at: dict[str, float] = {}
        self._door: dict[str, tuple[bool, float]] = {}
        self._door_tags = {t for d in defs if d.door for t in d.door.tags}
        self._by_tag: dict[str, list[Alarm]] = {}
        for a in self.alarms.values():
            for tag in a.d.tags_used():
                self._by_tag.setdefault(tag, []).append(a)
        self.started = mono()

    @classmethod
    def from_file(cls, path: Path, **kw: Any) -> "AlarmEngine":
        return cls(load_defs(path), **kw)

    # ── 입력 ──
    def update(self, tag: str, value: Any, now: float | None = None) -> list[dict[str, Any]]:
        now = self._mono() if now is None else now
        self.values[tag] = value
        if value is not None:  # null(센서 오류)은 "값이 왔다"로 치지 않음 → stale 경보가 잡아요
            self.seen_at[tag] = now
        if tag in self._door_tags:
            is_open = value != "closed"
            prev = self._door.get(tag)
            if prev is None:
                self._door[tag] = (is_open, now if is_open else -math.inf)
            elif prev[0] != is_open:
                self._door[tag] = (is_open, now)
        out: list[dict[str, Any]] = []
        for a in self._by_tag.get(tag, []):
            out += self._eval(a, now)
        return out

    def seen(self, key: str, now: float | None = None) -> None:
        """묶음이 들어온 시각 (`tel/air` 등) — stale 경보용."""
        self.seen_at[key] = self._mono() if now is None else now

    def on_event(self, evt: dict[str, Any], now: float | None = None) -> list[dict[str, Any]]:
        now = self._mono() if now is None else now
        out: list[dict[str, Any]] = []
        for a in self.alarms.values():
            m = a.d.match
            if a.d.type == "event" and m and all(evt.get(k) == v for k, v in m.items()):
                a.event_until = now + a.d.hold_s
                a.value = evt.get("why") or evt.get("name")
                out += self._eval(a, now)
        return out

    def tick(self, now: float | None = None) -> list[dict[str, Any]]:
        now = self._mono() if now is None else now
        out: list[dict[str, Any]] = []
        for a in self.alarms.values():
            if a.shelved_until is not None and now >= a.shelved_until:
                out += self._unshelve(a, "system", "shelve_expire")
            out += self._eval(a, now)
        return out

    # ── 운영자 ──
    def ack(self, alarm_id: str, who: str, reason: str = "", now: float | None = None) -> list[dict[str, Any]]:
        targets = list(self.alarms.values()) if alarm_id == "*" else [a for a in [self.alarms.get(alarm_id)] if a]
        out: list[dict[str, Any]] = []
        for a in targets:
            prev = a.state
            if prev == "unack":
                a.state = "acked"
            elif prev == "rtn_unack":
                a.state = "normal"
                a.first_out = False
            else:
                continue
            out.append(self._tr(a, "ack", prev, who=who, reason=reason))
        return out

    def shelve(self, alarm_id: str, minutes: float, who: str, reason: str = "", now: float | None = None) -> list[dict[str, Any]]:
        a = self.alarms.get(alarm_id)
        if a is None:
            return []
        now = self._mono() if now is None else now
        if minutes <= 0:
            return self._unshelve(a, who, "unshelve", reason) if a.shelved_until is not None else []
        if (a.d.priority == 1 and not self.allow_shelve_p1) or not reason.strip():
            return []  # 높음(1)은 보류 불가 · 사유 필수 — MQTT로 바로 와도 같은 규칙 (docs/control-system.md 6장)
        minutes = min(float(minutes), self.max_shelve_min)
        prev = a.state
        a.shelved_until = now + minutes * 60
        a.shelved_by = who
        a.shelve_reason = reason
        a.state = "normal"
        return [self._tr(a, "shelve", prev, who=who, reason=reason or f"{minutes:g}분")]

    def _unshelve(self, a: Alarm, who: str, action: str, reason: str = "") -> list[dict[str, Any]]:
        prev = a.state
        a.shelved_until = None
        a.shelved_by = None
        a.shelve_reason = ""
        a.state = "unack" if a.active else "normal"
        return [self._tr(a, action, prev, who=who, reason=reason)]

    # ── 평가 ──
    def _raw(self, a: Alarm, now: float) -> bool | None:
        d = a.d
        if d.type == "stale":
            since = self.seen_at.get(str(d.tag), self.started)
            if not a.active:  # 억제가 막 풀렸으면(예: 다시 연결) 그때부터 stale_s를 기다려요
                since = max(since, a.quiet_at)
            return now - since > d.stale_s
        if d.type == "event":
            return now < a.event_until
        if d.tag not in self.values:
            return None
        v = self.values[d.tag]
        a.value = v
        if d.type in ("hi", "lo"):
            if not _num(v):
                return None  # null(센서 오류)은 판단하지 않고 그대로 · stale 경보가 따로 봄
            lim = float(d.limit)  # type: ignore[arg-type]
            if d.type == "hi":
                return v > (lim - d.deadband if a.raw else lim)
            return v < (lim + d.deadband if a.raw else lim)
        if d.type == "eq":
            return bool(v == d.value)
        return bool(v != d.value)

    def _door_window(self, d: AlarmDef, now: float) -> bool:
        if d.door is None:
            return False
        for tag in d.door.tags:
            st = self._door.get(tag)
            if st is None:
                continue
            is_open, since = st
            if is_open:  # 문이 열려 있는 동안은 계속 억제 · 닫힌 뒤 after_close_s 동안 회복 (docs/control-system.md 6장)
                return True
            if not is_open and now - since < d.door.after_close_s:
                return True
        return False

    def _eval(self, a: Alarm, now: float) -> list[dict[str, Any]]:
        d = a.d
        enabled = all(c.test(self.values) for c in d.when)
        blocked = any(c.test(self.values) for c in d.suppress) or self._door_window(d, now)
        quiet = not enabled or blocked
        if quiet or a.was_quiet:
            a.quiet_at = now  # 억제가 풀리는 순간도 적어 둠
        a.was_quiet = quiet
        raw = self._raw(a, now)
        if raw is None:
            raw = a.raw
        a.suppressed = blocked and enabled
        if not enabled or (blocked and not a.active):
            raw = False  # 설계상 억제: 새로 울리지 않음 (이미 울린 경보는 그대로 판단)
        if raw != a.raw:
            a.raw = raw
            a.raw_since = now
        if raw and not a.active and now - a.raw_since >= d.on_delay_s:
            return self._set_active(a, True)
        if not raw and a.active and now - a.raw_since >= d.off_delay_s:
            return self._set_active(a, False)
        return []

    def _set_active(self, a: Alarm, active: bool) -> list[dict[str, Any]]:
        prev = a.state
        a.active = active
        if a.shelved_until is not None:
            return []
        if active:
            a.since_ts = self._wall()
            if prev == "normal":
                a.first_out = not any(
                    o is not a and o.d.group == a.d.group and o.active and o.state != "normal"
                    for o in self.alarms.values()
                )
            if prev in ("normal", "rtn_unack"):
                a.state = "unack"
            action = "activate"
        else:
            if prev == "unack":
                a.state = "rtn_unack"
            elif prev == "acked":
                a.state = "normal"
                a.first_out = False
            action = "clear"
        if a.state == prev:
            return []
        return [self._tr(a, action, prev)]

    def _tr(self, a: Alarm, action: str, prev: str, *, who: str | None = None, reason: str = "") -> dict[str, Any]:
        return {
            "ts": self._wall(), "alarm": a.d.id, "action": action, "state": a.state, "prev": prev,
            "active": a.active, "shelved": a.shelved_until is not None, "suppressed": a.suppressed,
            "first_out": a.first_out, "priority": a.d.priority, "group": a.d.group, "msg": a.d.msg,
            "value": a.value, "limit": a.d.limit if a.d.limit is not None else a.d.value, "who": who,
            "reason": reason, "assumed": a.d.assumed,
        }

    def snapshot(self) -> dict[str, Any]:
        now, wall = self._mono(), self._wall()
        items = []
        counts = {"unack": 0, "acked": 0, "rtn_unack": 0, "active": 0, "shelved": 0, "suppressed": 0, "p1_unack": 0}
        for a in self.alarms.values():
            d = a.d
            shelved = a.shelved_until is not None
            items.append({
                "id": d.id, "msg": d.msg, "priority": d.priority, "group": d.group, "type": d.type, "tag": d.tag,
                "limit": d.limit if d.limit is not None else d.value, "value": a.value, "state": a.state,
                "active": a.active, "shelved": shelved,
                "shelved_until": wall + (a.shelved_until - now) if shelved else None,  # type: ignore[operator]
                "shelved_by": a.shelved_by, "suppressed": a.suppressed, "first_out": a.first_out,
                "since": a.since_ts if a.active else None, "assumed": d.assumed,
            })
            if a.state in counts:
                counts[a.state] += 1
            counts["active"] += int(a.active)
            counts["shelved"] += int(shelved)
            counts["suppressed"] += int(a.suppressed)
            counts["p1_unack"] += int(a.state == "unack" and d.priority == 1)
        return {"alarms": items, "counts": counts}
