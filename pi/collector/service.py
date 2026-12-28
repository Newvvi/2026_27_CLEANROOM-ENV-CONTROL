"""collector — 메가 ↔ 버스 다리 · 기록 · 경보 · 명령 전달 · 시각 품질 · 메인 온습도(S1)를 메가로.

루프 하나(이 스레드)에서 시리얼 읽기 · 명령 줄 · 경보를 모두 처리해요. 버스 핸들러는 inbox에 넣기만 해요.
"""

from __future__ import annotations

import datetime as dt
import logging
import queue
import random
import threading
import time
from pathlib import Path
from typing import Any, Callable

from common import timeutil, topics
from common.bus import Bus
from common.channels import ChannelRegistry
from common.config import Config
from common.protocol import ProtocolError, decode_mega_line, encode_cmd, encode_env
from common.service import StatusPublisher

from .alarms import AlarmEngine
from .commands import CommandQueue, CommandRequest, IdAllocator
from .db import Q_OK, Q_UNSYNCED
from .env_sensor import EnvSensor
from .export import export_day
from .historian import Historian
from .link import SerialLink, resolve_port

log = logging.getLogger(__name__)
PING = encode_cmd("ping")
MAIN_TAGS = ("t_main", "rh_main", "p_main")  # 파이가 직접 읽는 값 (S1 AHT20+BMP280) → 메가의 th 묶음에 얹어 보내요
MS_BACK_REBOOT = 1000  # ms가 이만큼 넘게 줄면 메가 재시작 (조금 줄어드는 것은 줄 순서가 섞인 것 · 메가_라즈베리파이_메시지_형식.md 9장)


class Collector:
    def __init__(
        self,
        bus: Bus,
        cfg: Config,
        *,
        wall: Callable[[], float] = time.time,
        mono: Callable[[], float] = time.monotonic,
        rng: random.Random | None = None,
        opener: Callable[..., Any] | None = None,
        clock_status_fn: Callable[[], timeutil.ClockStatus] | None = None,
        env: EnvSensor | None = None,
    ) -> None:
        c = cfg.section("collector")
        self.bus, self.cfg = bus, cfg
        self.wall, self.mono = wall, mono
        self.port_cfg = str(c.get("port", "/dev/mega"))
        self.fallback = c.get("port_fallback_glob")
        self.baud = int(c.get("baud", 115200))
        self.hello_timeout = float(c.get("hello_timeout_s", 5.0))
        self.offline_after = float(c.get("offline_after_s", 3.0))
        self.ping_period = float(c.get("ping_period_s", 1.0))
        self.reconnect_s = float(c.get("reconnect_s", 2.0))
        self.min_gap = float(c.get("min_line_gap_s", 0.1))
        self.expect_proto = int(c.get("expect_proto", 2))
        self.link_publish_s = float(c.get("link_publish_s", 5.0))
        self._opener = opener
        if env is None:  # 가짜 메가(socket://)에 붙을 때는 켜지 않아요
            dev = "" if self.port_cfg.startswith("socket://") else str(c.get("env_dev") or "")
            env = EnvSensor(dev, period_s=float(c.get("env_period_s", 2.0)), stale_s=float(c.get("env_stale_s", 6.0)),
                            mono=mono)
        self.env = env
        self.env_period = env.period_s
        self.next_env = 0.0
        self.channels = ChannelRegistry.load()
        h = cfg.section("historian")
        self.hcfg = h
        self.hist = Historian(cfg.path("paths.db"), commit_interval_s=float(h.get("commit_interval_s", 2.0)),
                              commit_max_rows=int(h.get("commit_max_rows", 500)))
        a = cfg.section("alarms")
        self.alarms = AlarmEngine.from_file(cfg.path("alarms.file"), mono=mono, wall=wall,
                                            max_shelve_min=float(a.get("max_shelve_min", 15)),
                                            allow_shelve_p1=bool(a.get("allow_shelve_p1", False)))
        self.alarm_publish_s = float(a.get("publish_s", 10.0))
        self._clock_status_fn = clock_status_fn or (
            lambda: timeutil.clock_status(assume_ok_non_linux=bool(cfg.get("clock.assume_ok_non_linux", True))))
        st = self._clock_status_fn()
        self.clock_ok, self.clock_source, self.boot_id = st.ok, st.source, st.boot_id
        self.clock_recheck_s = float(cfg.get("clock.recheck_s", 30.0))
        self.epoch = timeutil.EpochTracker(wall, mono)
        self.pending_delta = 0.0
        self.started_wall = wall()
        self.cmdq = CommandQueue(
            self._send_cmd, self._on_cmd_result, ack_timeout_s=float(c.get("ack_timeout_s", 1.0)),
            max_retries=int(c.get("max_retries", 2)), queue_max=int(c.get("queue_max", 32)),
            ids=IdAllocator(rng), mono=mono,
        )
        self.inbox: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue()
        self.status = StatusPublisher(bus, "collector")
        self.link: SerialLink | None = None
        self.link_state = "closed"  # closed · waiting_hello · online · offline · version_mismatch
        self.port_used = ""
        self.hello: dict[str, Any] | None = None
        self.proto_ok: bool | None = None
        self.opened_at = 0.0
        self.last_rx: float | None = None
        self.last_ms: int | None = None
        self.got_lines = False
        self.got_hello = False
        self.next_open = 0.0
        self.next_ping = 0.0
        self.mode: str | None = None
        self.bundles: dict[str, dict[str, Any]] = {}
        self._enum_last: dict[str, tuple[Any, float]] = {}
        self._sys_last: dict[str, Any] = {}
        self._services: dict[str, str] = {}
        self.reboots = 0
        self.bad_lines = 0
        self.line_errors = 0
        self._export_tried: dt.date | None = None
        self._export_busy = False
        self._link_event: dict[str, Any] | None = None
        self._link_error = ""
        self._alarm_dirty = True
        self._next = {"alarm_tick": 0.0, "alarm_pub": 0.0, "link_pub": 0.0, "clock": 0.0, "retention": 0.0, "export": 0.0}
        self._subs: list[int] = []

    # ── 시작 · 정지 ──
    def start(self) -> None:
        self.hist.start()
        self.env.start()
        for topic in (topics.CMD_REQ, topics.ALARM_ACK, topics.ALARM_SHELVE, topics.SYS_CLOCK, topics.ACCESS_EVENT,
                      topics.SYS_AUDIT, topics.VISION_EVENTS, topics.SYS_STATUS_ALL):
            self._subs.append(self.bus.subscribe(topic, self._enqueue))
        self.hist.event(self.epoch.stamp(), None, "sys", "collector_start", why=self.port_cfg, q=self._q())
        self.status.set("online", port=self.port_cfg)
        self._apply_sys_tags()
        self._publish_link()

    def close(self) -> None:
        for token in self._subs:
            self.bus.unsubscribe(token)
        self._subs.clear()
        self.cmdq.abort_all("stop")
        self.env.close()
        if self.link is not None:
            self.link.close()
        self.hist.event(self.epoch.stamp(), None, "sys", "collector_stop", q=self._q())
        self.hist.stop()
        self.status.offline()

    def _enqueue(self, topic: str, payload: dict[str, Any]) -> None:
        self.inbox.put((topic, payload))

    # ── 한 바퀴 ──
    def step(self) -> None:
        now = self.mono()
        self._poll_clock_jump()
        if self.link is None or not self.link.is_open:
            if self.link_state != "closed":
                self._on_port_closed()
            if now >= self.next_open:
                self._try_open(now)
        if self.link is not None and self.link.is_open:
            for raw in self.link.read_lines():
                try:
                    self._handle_line(raw)
                except Exception:  # noqa: BLE001 — 이상한 줄 하나로 collector가 죽지 않게
                    self.line_errors += 1
                    self.bad_lines += 1
                    log.exception("줄 처리 오류: %r", raw[:80])
            if not self.link.is_open:
                self._on_port_closed()
        else:
            time.sleep(0.05)
        self._drain_inbox()
        now = self.mono()
        self._check_timeouts(now)
        self._ping(now)
        self._env(now)
        self.cmdq.tick()
        self._periodic(now)

    # ── 포트 ──
    def _try_open(self, now: float) -> None:
        url = resolve_port(self.port_cfg, self.fallback)
        self.link = SerialLink(url, self.baud, min_gap_s=self.min_gap, opener=self._opener)
        try:
            self.link.open()
        except Exception as exc:  # noqa: BLE001 — SerialException · OSError · ValueError
            self.next_open = now + self.reconnect_s
            if str(exc) != self._link_error:
                log.warning("포트를 열 수 없음 (%s): %s", url, exc)
                self._link_error = str(exc)
                self._publish_link()
            self.link = None
            return
        self._link_error = ""
        self.port_used = url
        self.link_state = "waiting_hello"
        self.opened_at = now
        self.last_rx = None
        self.last_ms = None
        self.got_lines = self.got_hello = False
        self.hello = None
        self.proto_ok = None
        log.info("포트 열림: %s → hello 기다림 (메가 리셋)", url)
        self.hist.event(self.epoch.stamp(), None, "link", "port_open", why=url, q=self._q())
        self._publish_link()
        self._apply_sys_tags()

    def _on_port_closed(self) -> None:
        self.cmdq.abort_all("offline")
        prev = self.link_state
        self.link_state = "closed"
        self.next_open = self.mono() + self.reconnect_s
        if prev != "closed":
            why = self.link.last_error if self.link else ""
            self.hist.event(self.epoch.stamp(), None, "link", "port_closed", why=why[:120] or None, q=self._q())
            self._publish_link()
        self._apply_sys_tags()

    def _set_link_state(self, state: str, event: str | None = None) -> None:
        if state == self.link_state:
            return
        log.info("메가 연결: %s → %s (%s)", self.link_state, state, event or "")
        self.link_state = state
        self.hist.event(self.epoch.stamp(), None, "link", f"link_{state}", why=event, q=self._q())
        if event:
            self._link_event = {"event": event}
        self._publish_link()
        self._apply_sys_tags()

    def _check_timeouts(self, now: float) -> None:
        if self.link is None or not self.link.is_open:
            return
        if self.link_state == "waiting_hello" and now - self.opened_at >= self.hello_timeout:
            if self.got_lines:
                self.hist.event(self.epoch.stamp(), None, "link", "no_hello", why="리셋 없이 연결됨 (DTR?)", q=self._q())
                self._set_link_state("online", "no_hello")
            else:
                self._set_link_state("offline", "no_lines")
        elif self.link_state in ("online", "version_mismatch") and self.last_rx is not None \
                and now - self.last_rx >= self.offline_after:
            self._set_link_state("offline", "silent")

    def _ping(self, now: float) -> None:
        if self.link is None or not self.link.is_open or self.link_state == "waiting_hello":
            return  # hello 전에는 보내지 않음 (부트로더 보호)
        if now >= self.next_ping:
            self.link.write_line(PING)
            self.next_ping = now + self.ping_period

    def _env(self, now: float) -> None:
        """메인 온습도(S1) → 메가 (제어용) · 기록 · 경보. 값이 없으면 보내지 않고 None으로 적어요 (예비 S2 값으로 채우지 않음).

        절대기압(BMP280)은 기록하고 화면에 보여 주기만 해요.
        """
        if not self.env.enabled or now < self.next_env:
            return
        self.next_env = now + self.env_period
        value = self.env.latest()
        if value is not None and self._blocked() is None and self.link is not None:
            self.link.write_line(encode_env(*value))
        ts, q = self.epoch.stamp(), self._q()
        bundle = self.bundles.setdefault("th", {})  # 화면에는 메가의 다음 tel/th에 얹혀 나가요
        for key, v in zip(MAIN_TAGS, (*(value or (None, None)), self.env.latest_pressure())):
            v = None if v is None else round(v, 2)
            bundle[key] = v
            self._value(ts, f"th.{key}", v, q)

    def _blocked(self) -> str | None:
        if self.link is None or not self.link.is_open or self.link_state in ("closed", "offline", "waiting_hello"):
            return "offline"
        if self.proto_ok is False:
            return "version_mismatch"
        return None

    def _send_cmd(self, line: bytes) -> bool:
        if self._blocked() or self.link is None:
            return False
        return self.link.write_line(line)

    # ── 받은 줄 ──
    def _handle_line(self, raw: bytes) -> None:
        if not raw.strip():
            return  # 빈 줄 — 메가가 hello 앞에 보내는 줄바꿈 (깨진 줄로 세지 않음)
        ts = self.epoch.stamp()
        try:
            msg = decode_mega_line(raw)
        except ProtocolError as exc:
            self.bad_lines += 1
            log.debug("읽을 수 없는 줄 (%s): %r", exc.why, raw[:80])
            return
        self.last_rx = self.mono()
        self.got_lines = True
        if self.link_state == "offline":
            self._set_link_state("online" if self.proto_ok is not False else "version_mismatch", "restored")
        t = msg["t"]
        if t == "hello":
            self._on_hello(msg, ts)
            return
        if t == "ack":
            self.cmdq.on_ack(msg)
            return
        ms = int(msg["ms"])
        if self.last_ms is not None and ms < self.last_ms - MS_BACK_REBOOT:
            self._on_reboot("ms_back", ts)
            self.last_ms = ms
        elif self.last_ms is None or ms > self.last_ms:
            self.last_ms = ms  # 조금 줄어든 ms(줄 순서가 섞임)는 재시작이 아니고 기준도 되돌리지 않아요
        if t == "hb":
            self._on_hb(msg, ts)
        elif t == "tel":
            self._on_tel(msg, ts)
        elif t == "evt":
            self._on_evt(msg, ts)

    def _on_hello(self, msg: dict[str, Any], ts: float) -> None:
        reboot = self.got_hello or self.last_ms is not None
        self.got_hello = True
        self.hello = {"fw": msg["fw"], "proto": msg["proto"]}
        self.proto_ok = msg["proto"] == self.expect_proto
        self.last_ms = None
        self.bundles.clear()
        if reboot:
            self._on_reboot("hello", ts)
        else:
            self.hist.event(ts, None, "link", "mega_hello", why=f"fw {msg['fw']} · proto {msg['proto']}", q=self._q())
        self.bus.publish(topics.MEGA_HELLO, {"ts": ts, "fw": msg["fw"], "proto": msg["proto"], "proto_ok": self.proto_ok,
                                             "reboot": reboot, "reboots": self.reboots})
        if not self.proto_ok:
            log.error("메가 형식 버전 %s ≠ %s → 명령을 막아요", msg["proto"], self.expect_proto)
        self.next_ping = self.mono()
        self._set_link_state("online" if self.proto_ok else "version_mismatch", "hello")
        self._apply_sys_tags()

    def _on_reboot(self, why: str, ts: float) -> None:
        self.reboots += 1
        log.warning("메가 재시작 감지 (%s)", why)
        self.cmdq.abort_all("mega_reboot", include_queued=False)
        self.hist.event(ts, None, "link", "mega_reboot", why=why, q=self._q())
        self._link_event = {"event": "reboot", "why": why}
        self._publish_link()

    def _on_hb(self, msg: dict[str, Any], ts: float) -> None:
        self.mode = msg["mode"]
        q = self._q()
        self.bus.publish(topics.MEGA_HB, {**msg, "ts": ts, "q": q})
        for key in ("mode", "loop", "lmax", "ram"):
            self._value(ts, f"mega.{key}", msg[key], q)

    def _on_tel(self, msg: dict[str, Any], ts: float) -> None:
        src, v = str(msg["src"]), msg["v"]
        main = MAIN_TAGS if src == "th" and self.env.enabled else ()  # 파이가 직접 읽는 값
        v = {k: x for k, x in v.items() if k not in main}  # 메가의 시험용 가짜 값이 진짜 S1 값을 덮지 않게
        bundle = self.bundles.setdefault(src, {})
        bundle.update(v)
        q = self._q()
        payload: dict[str, Any] = {"ts": ts, "ms": msg["ms"], "src": src, "v": dict(bundle), "q": q}
        if len(v) < sum(k not in main for k in bundle):
            payload["part"] = sorted(v)
        self.bus.publish(topics.mega_tel(src), payload)
        self.alarms.seen(f"tel/{src}")
        for key, value in v.items():
            self._value(ts, f"{src}.{key}", value, q)

    def _on_evt(self, msg: dict[str, Any], ts: float) -> None:
        q = self._q()
        self.hist.event(ts, msg.get("ms"), str(msg["src"]), str(msg["name"]), msg.get("why"), msg.get("v"), q)
        self.bus.publish(topics.MEGA_EVT, {**msg, "ts": ts, "q": q})
        self._transitions(self.alarms.on_event(msg))

    def _value(self, ts: float, tag: str, value: Any, q: int) -> None:
        """기록 (글자 · 참거짓은 바뀔 때 + keyframe마다) + 경보 판단."""
        if isinstance(value, (str, bool)):
            last = self._enum_last.get(tag)
            keyframe = float(self.hcfg.get("enum_keyframe_s", 60))
            if last is None or last[0] != value or self.mono() - last[1] >= keyframe:
                self._enum_last[tag] = (value, self.mono())
                self.hist.sample(ts, tag, value, q)
        else:
            self.hist.sample(ts, tag, value, q)
        self._transitions(self.alarms.update(tag, value))

    def _transitions(self, trs: list[dict[str, Any]]) -> None:
        q = self._q()
        for tr in trs:
            self.hist.alarm(tr, q)
            self.bus.publish(topics.ALARM_EVENT, tr)
            self._alarm_dirty = True

    def _apply_sys_tags(self) -> None:
        values = {
            "sys.link_online": self.link_state in ("online", "version_mismatch"),
            "sys.version_ok": self.proto_ok is not False,
            "sys.clock_ok": self.clock_ok,
        }
        for tag, value in values.items():
            if self._sys_last.get(tag) != value:
                self._sys_last[tag] = value
                self._value(self.epoch.stamp(), tag, value, self._q())

    def _on_cmd_result(self, res: dict[str, Any]) -> None:
        ts = self.epoch.stamp()
        self.hist.command(res, ts, self._q())
        self.bus.publish(topics.CMD_RES, {**res, "ts": ts})
        level = logging.INFO if res["state"] == "done" else logging.WARNING
        log.log(level, "명령 %s %s %s → %s %s", res["op"], res.get("k") or "", "" if res.get("v") is None else res["v"],
                res["state"], res.get("why") or "")

    # ── 버스에서 온 요청 ──
    def _drain_inbox(self) -> None:
        while True:
            try:
                topic, p = self.inbox.get_nowait()
            except queue.Empty:
                return
            try:
                self._handle_bus(topic, p)
            except Exception:  # noqa: BLE001
                log.exception("요청 처리 오류 (%s)", topic)

    def _handle_bus(self, topic: str, p: dict[str, Any]) -> None:
        q = self._q()
        ts = float(p.get("ts") or self.epoch.stamp())
        who = str(p.get("who") or "unknown")[:40]
        if topic == topics.CMD_REQ:
            self.cmdq.submit(CommandRequest.from_payload(p), blocked=self._blocked())
        elif topic == topics.ALARM_ACK:
            self._transitions(self.alarms.ack(str(p.get("alarm", "")), who, str(p.get("reason", ""))[:200]))
        elif topic == topics.ALARM_SHELVE:
            self._transitions(self.alarms.shelve(str(p.get("alarm", "")), float(p.get("minutes", 0)), who,
                                                 str(p.get("reason", ""))[:200]))
        elif topic == topics.SYS_CLOCK:
            self._on_clock_msg(p)
        elif topic == topics.ACCESS_EVENT:
            self.hist.access(ts, p.get("card"), str(p.get("action", "")), p.get("result"), p.get("reason"),
                             p.get("source"), p.get("seq"), q)
        elif topic == topics.SYS_AUDIT:
            self.hist.audit(ts, who, str(p.get("action", "")), p.get("target"), p.get("reason"), p.get("result"),
                            p.get("data"), q)
        elif topic == topics.VISION_EVENTS:
            self.hist.event(ts, None, "vision", str(p.get("name", "")), str(p.get("zone") or "") or None, p, q)
        elif topic.startswith(topics.SYS_STATUS_PREFIX + "/"):
            service, state = str(p.get("service", topic.rsplit("/", 1)[-1])), str(p.get("state", ""))
            if self._services.get(service) != state:
                self._services[service] = state
                self.hist.event(ts, None, "sys", f"service_{state}", why=service, q=q)

    # ── 시각 ──
    def _q(self) -> int:
        return Q_OK if self.clock_ok else Q_UNSYNCED

    def _poll_clock_jump(self) -> None:
        delta = self.epoch.check()
        if delta is not None:
            self._on_clock_jump(delta)

    def _on_clock_jump(self, delta: float) -> None:
        """시각이 바뀐 순간 — 미동기면 지금까지 쓴 q=0 줄(옛 시각)을 바로 옮겨요.

        기록기 줄은 순서대로 처리되므로 이 뒤에 넣는 줄(이미 새 시각)은 옮겨지지 않아요. 시각이 맞았다는 확인이 오면
        q만 0 → 2로 바꿔요 (다시 옮기지 않음 → 점프 뒤 줄이 미래로 가지 않음).
        """
        log.warning("파이 시각이 %+.3f초 바뀜", delta)
        if not self.clock_ok:
            self.hist.shift_unsynced(delta)  # 아래 clock_jump 이벤트(새 시각)보다 먼저
            self.pending_delta += delta
        self.hist.event(self.epoch.stamp(), None, "sys", "clock_jump", why=f"{delta:+.3f}s",
                        data={"delta_s": delta, "clock_ok": self.clock_ok}, q=self._q())

    def _clock_became_ok(self, source: str, who: str | None, browser_offset: float | None, use_offset: bool) -> None:
        if self.pending_delta or not use_offset:
            # 점프를 이 collector가 보았으면 그 순간 이미 옮겼어요 → q만 바꿈
            self.hist.correct_clock(0.0, source=source, who=who, browser_offset_s=browser_offset)
        else:
            # collector가 켜지기 전에 맞춘 시각 → 이번 실행 전에 쓴 줄만 브라우저 차이만큼 (이미 옮겼으면 기록기가 건너뜀)
            self.hist.correct_clock(float(browser_offset or 0.0), source=source, who=who,
                                    browser_offset_s=browser_offset, before_start_only=True)
        self.pending_delta = 0.0

    def _on_clock_msg(self, p: dict[str, Any]) -> None:
        if p.get("boot_id") and p["boot_id"] != self.boot_id:
            return  # 지난 부팅의 retained 메시지
        self._poll_clock_jump()  # 확인보다 점프를 먼저 처리 (점프 직후 같은 바퀴에서 확인이 오는 경우)
        ok = bool(p.get("clock_ok"))
        source = str(p.get("source") or "browser")
        if ok and not self.clock_ok:
            from_before_start = bool(p.get("applied")) and float(p.get("ts") or 0) < self.started_wall
            self._clock_became_ok(source, p.get("by"), p.get("offset_s"), from_before_start)
        if ok != self.clock_ok or source != self.clock_source:
            self.hist.event(self.epoch.stamp(), None, "sys", "clock_sync" if ok else "clock_state",
                            why=source, data=p, q=Q_OK if ok else Q_UNSYNCED)
        self.clock_ok, self.clock_source = ok, source
        self._apply_sys_tags()

    def _recheck_clock(self) -> None:
        self._poll_clock_jump()
        st = self._clock_status_fn()
        if st.ok and not self.clock_ok:
            self._clock_became_ok(st.source, None, None, False)
            self.hist.event(self.epoch.stamp(), None, "sys", "clock_sync", why=st.source, q=Q_OK)
            self.clock_ok, self.clock_source = True, st.source
            self._apply_sys_tags()

    # ── 주기 작업 ──
    def _periodic(self, now: float) -> None:
        n = self._next
        if now >= n["alarm_tick"]:
            n["alarm_tick"] = now + 1.0
            self._transitions(self.alarms.tick(now))
        if self._alarm_dirty or now >= n["alarm_pub"]:
            self._alarm_dirty = False
            n["alarm_pub"] = now + self.alarm_publish_s
            self.bus.publish(topics.ALARM_STATE, self.alarms.snapshot())
        if now >= n["link_pub"]:
            self._publish_link()
        if not self.clock_ok and now >= n["clock"]:
            n["clock"] = now + self.clock_recheck_s
            self._recheck_clock()
        if self.clock_ok and now >= n["retention"]:
            n["retention"] = now + 3600
            h = self.hcfg
            self.hist.retention(self.wall(), float(h.get("raw_days", 7)), float(h.get("agg_days", 365)),
                                float(h.get("log_days", 365)))
        if now >= n["export"]:
            n["export"] = now + 60
            self._maybe_export()
        self.status.tick(link=self.link_state, queue=self.cmdq.depth, reboots=self.reboots, clock_ok=self.clock_ok)

    def _maybe_export(self) -> None:
        h = self.hcfg
        if not h.get("export_daily", True) or not self.clock_ok or self._export_busy:
            return
        local = dt.datetime.fromtimestamp(self.wall())
        if (local.hour, local.minute) < (int(h.get("export_hour", 0)), int(h.get("export_minute", 5))):
            return
        day = local.date() - dt.timedelta(days=1)
        if self._export_tried == day:
            return  # 어제는 이미 해 봄 (기록이 없어 파일이 없어도 매분 다시 찾지 않음)
        out_dir: Path = self.cfg.path("paths.export_dir")
        if (out_dir / f"{day:%Y%m%d}_historian_1m.csv").exists():
            self._export_tried = day
            return
        channels = self.channels

        def job(conn: Any) -> None:
            made = export_day(conn, day, out_dir, channels)
            if made:
                log.info("하루 CSV 내보냄: %s", ", ".join(p.name for p in made))
            else:
                log.info("하루 CSV 건너뜀: %s 기록 없음", day)

        self._export_busy = True
        threading.Thread(target=self._export_job, args=(job, day), name="export", daemon=True).start()

    def _export_job(self, job: Callable[[Any], None], day: dt.date) -> None:
        try:
            self.hist.call(job, timeout=600)
            self._export_tried = day
        except Exception:  # noqa: BLE001 — 실패하면 다음 분에 다시
            log.exception("CSV 내보내기 실패")
        finally:
            self._export_busy = False

    def _publish_link(self) -> None:
        self._next["link_pub"] = self.mono() + self.link_publish_s
        stats = dict(self.link.stats) if self.link else {}
        stats.update({f"cmd_{k}": v for k, v in self.cmdq.stats.items()})
        stats["bad_lines"] = self.bad_lines
        stats["line_errors"] = self.line_errors
        if self.env.enabled:
            stats.update({f"env_{k}": v for k, v in self.env.stats.items()})
        payload: dict[str, Any] = {
            "state": self.link_state,
            "port": self.port_used or self.port_cfg,
            "fw": self.hello["fw"] if self.hello else None,
            "proto": self.hello["proto"] if self.hello else None,
            "proto_ok": self.proto_ok,
            "mode": self.mode,
            "reboots": self.reboots,
            "last_rx_age_s": None if self.last_rx is None else round(self.mono() - self.last_rx, 2),
            "queue": self.cmdq.depth,
            "error": self._link_error or None,
            "stats": stats,
        }
        if self._link_event:
            payload["event"] = self._link_event
            self._link_event = None
        self.bus.publish(topics.MEGA_LINK, payload)


def run(bus: Bus, cfg: Config, stop_event: threading.Event) -> None:
    col = Collector(bus, cfg)
    col.start()
    try:
        while not stop_event.is_set():
            col.step()
    finally:
        col.close()
