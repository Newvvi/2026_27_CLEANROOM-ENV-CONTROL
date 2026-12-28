"""관제 서버 — FastAPI REST + WebSocket. 전체 API는 이 파일의 `@app` 경로들 (따로 README는 없음).

읽기(GET · /ws)는 로그인 없이 누구나 (관람 화면). 외부 카메라 영상(`/api/vision/frame`)만 로그인이 필요해요. 조작은 로그인한 사람만, 역할에 따라 (`PERMS`):
운영(`operator`) = 영상 보기 · 경보 확인 · 모드 · 수동 조작 · 정지 요청 · 출입 · 나가기 버튼 · 시각 맞춤,
엔지니어(`engineer`) = 그 위에 비상 정지 리셋 · 목표값(`sp` · 사유 필수) · 경보 보류 · 카드 안/밖 고침.
오류 모양: `{"detail": {"reason": "<짧은 영어 코드>", ...}}`.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import io
import logging
import math
import platform
import re
import shutil
import sqlite3
import time
import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from collector import db as hdb
from collector.export import write_raw, write_wide_1m
from common import __version__, timeutil, topics
from common.bus import Bus
from common.channels import ChannelRegistry
from common.config import Config
from common.protocol import CMD_OPS, ProtocolError, encode_cmd

from .auth import COOKIE, LOGIN_HINT, Auth, Session
from .clock import ClockService
from .live import LiveState, WsHub
from .video import VideoHub

log = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"
CARD_LABEL = re.compile(r"^(card|tag|key|test)-\d{1,4}$")
DAY = re.compile(r"^\d{8}$")
MAX_TREND_TAGS = 12
MAX_RAW_SPAN_S = 86400 + 3600
MAX_WIDE_SPAN_S = 31 * 86400
OPERATOR_PERMS = frozenset({"ack", "cmd", "access_exit", "clock", "video"})  # clock: 운영 노트북 로그인 때 시각 맞춤 (12/16 결정)
PERMS: dict[str, frozenset[str]] = {
    "viewer": frozenset(),
    "operator": OPERATOR_PERMS,
    "engineer": OPERATOR_PERMS | {"sp", "shelve", "reset", "access_card"},
}


class LoginBody(BaseModel):
    pin: str = Field(min_length=1, max_length=32)


class CommandBody(BaseModel):
    op: str = Field(max_length=8)
    k: str | None = Field(default=None, max_length=12)
    v: str | float | int | None = None
    reason: str = Field(default="", max_length=200)
    wait: bool = True


class AckBody(BaseModel):
    alarm: str = Field(min_length=1, max_length=40)
    reason: str = Field(default="", max_length=200)


class ShelveBody(BaseModel):
    minutes: float = Field(gt=0, le=60)
    reason: str = Field(min_length=1, max_length=200)


class ReasonBody(BaseModel):
    reason: str = Field(default="", max_length=200)


class ExitBody(BaseModel):
    card: str | None = Field(default=None, max_length=16)
    reason: str = Field(default="", max_length=200)


class CardBody(BaseModel):
    inside: bool
    reason: str = Field(min_length=1, max_length=200)


class ClockBody(BaseModel):
    browser_epoch_ms: int = Field(ge=0)


class Ctx:
    def __init__(self, bus: Bus, cfg: Config, auth: Auth, clock: ClockService, live: LiveState, hub: WsHub,
                 video: VideoHub) -> None:
        self.bus, self.cfg, self.auth, self.clock, self.live, self.hub = bus, cfg, auth, clock, live, hub
        self.video = video
        d = cfg.section("dashboard")
        self.cmd_wait_s = float(d.get("cmd_wait_s", 4.5))
        self.video_wait_s = float(d.get("video_wait_s", 1.0))
        self.camera_url: str | None = d.get("camera_url")
        self.max_shelve_min = float(cfg.get("alarms.max_shelve_min", 15))
        self.db_path = cfg.path("paths.db")
        self.channels = ChannelRegistry.load()
        self.started = time.time()

    def audit(self, who: str, action: str, *, target: str | None = None, reason: str = "", result: str = "ok",
              data: Any = None) -> None:
        self.bus.publish(topics.SYS_AUDIT, {"who": who, "action": action, "target": target, "reason": reason,
                                            "result": result, "data": data})

    @contextlib.contextmanager
    def db(self) -> Iterator[sqlite3.Connection | None]:
        if not self.db_path.exists():
            yield None
            return
        conn = hdb.connect(self.db_path, readonly=True)
        try:
            yield conn
        except sqlite3.OperationalError as exc:
            raise HTTPException(503, {"reason": "db_unavailable", "detail": str(exc)[:200]}) from exc
        finally:
            conn.close()


def _ctx(request: Request) -> Ctx:
    return request.app.state.ctx  # type: ignore[no-any-return]


def current_session(request: Request) -> Session | None:
    return _ctx(request).auth.verify(request.cookies.get(COOKIE))


def require_operator(request: Request) -> Session:
    sess = current_session(request)
    if sess is None:
        raise HTTPException(401, {"reason": "login_required"})
    return sess


def require(perm: str) -> Any:
    """이 권한이 있는 세션만 (없으면 401 로그인 필요 · 403 역할 부족)."""

    def dep(request: Request) -> Session:
        sess = require_operator(request)
        if perm not in PERMS.get(sess.role, frozenset()):
            raise HTTPException(403, {"reason": "role_required", "need": perm, "role": sess.role})
        return sess

    return Depends(dep)


def _time_range(t0: float | None, t1: float | None, minutes: float | None, default_min: float = 60) -> tuple[float, float]:
    end = time.time() if t1 is None else t1
    start = end - (minutes if minutes is not None else default_min) * 60 if t0 is None else t0
    if not (math.isfinite(start) and math.isfinite(end)) or start >= end:
        raise HTTPException(400, {"reason": "bad_range"})
    if end - start > 400 * 86400:
        raise HTTPException(400, {"reason": "range_too_long"})
    return start, end


def _split(value: str | None) -> list[str]:
    return [x.strip() for x in (value or "").split(",") if x.strip()]


def _host_uptime() -> float | None:
    try:
        return float(Path("/proc/uptime").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def _cpu_temp() -> float | None:
    try:
        return round(int(Path("/sys/class/thermal/thermal_zone0/temp").read_text().strip()) / 1000.0, 1)
    except (OSError, ValueError):
        return None


def create_app(
    bus: Bus,
    cfg: Config,
    *,
    auth: Auth | None = None,
    clock: ClockService | None = None,
    live: LiveState | None = None,
) -> FastAPI:
    d = cfg.section("dashboard")
    if auth is None:
        auth = Auth(cfg.secret("CR_OPERATOR_PIN"), cfg.secret("CR_SESSION_SECRET"),
                    pins=cfg.secret("CR_OPERATOR_PINS"),
                    session_hours=float(d.get("session_hours", 8)), max_fail=int(d.get("login_max_fail", 5)),
                    window_s=float(d.get("login_window_s", 60)))
    for warning in auth.warnings:
        log.warning("로그인 설정: %s", warning)
    if not auth.enabled:  # 서버는 그대로 켜요 — 보기(관람)는 되고, 조작 버튼만 잠겨요
        log.warning("운영 PIN 없음 → 로그인 꺼짐 (화면은 보기만). %s", LOGIN_HINT)
    elif auth.ephemeral_secret:
        log.info("CR_SESSION_SECRET 없음 → 서버를 다시 시작하면 다시 로그인해야 해요 (괜찮으면 그대로)")
    hub = WsHub(int(d.get("ws_queue", 500)))
    if live is None:
        live = LiveState(bus, recent=int(d.get("recent_events", 200)))
        live.start()
    live.add_listener(hub.publish_threadsafe)
    ctx = Ctx(bus, cfg, auth, clock or ClockService(bus, cfg), live, hub, VideoHub(bus))

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        hub.attach(asyncio.get_running_loop())
        ctx.clock.publish_status(force=True)
        yield
        hub.loop = None

    app = FastAPI(title="cleanroom dashboard", version=__version__, lifespan=lifespan,
                  docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
    app.state.ctx = ctx
    allow_shelve_p1 = bool(d.get("allow_shelve_p1", False))  # 경보 원칙 v0: 높음(1)은 보류 불가

    @app.middleware("http")
    async def origin_guard(request: Request, call_next: Any) -> Response:
        """바꾸는 요청은 같은 출처에서만 (SameSite=Strict 쿠키와 함께 CSRF 막기)."""
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origin = request.headers.get("origin")
            if origin and urlsplit(origin).netloc != request.headers.get("host", ""):
                return JSONResponse({"detail": {"reason": "bad_origin"}}, status_code=403)
        response: Response = await call_next(request)
        path = request.url.path
        if path == "/" or path.startswith("/static/"):  # 키오스크가 옛 화면 파일을 붙잡지 않게 (ETag로 다시 확인)
            response.headers["Cache-Control"] = "no-cache"
        elif path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    # ── 로그인 ──
    def me(request: Request) -> dict[str, Any]:
        sess = current_session(request)
        role = sess.role if sess else "viewer"
        out: dict[str, Any] = {"role": role, "who": sess.who if sess else None, "login_enabled": ctx.auth.enabled,
                               "perms": sorted(PERMS.get(role, frozenset())), "pin_source": ctx.auth.source}
        if not ctx.auth.enabled:
            out["login_hint"] = LOGIN_HINT
        return out

    @app.get("/api/me")
    def get_me(request: Request) -> dict[str, Any]:
        return me(request)

    @app.post("/api/login")
    def login(body: LoginBody, request: Request, response: Response) -> dict[str, Any]:
        client = request.client.host if request.client else "unknown"
        result, new = ctx.auth.login(body.pin, client)
        if result == "disabled":
            raise HTTPException(503, {"reason": "login_disabled", "hint": LOGIN_HINT})
        if result == "locked":
            ctx.audit("anonymous", "login", result="locked")
            raise HTTPException(429, {"reason": "locked", "retry_s": int(ctx.auth.window_s)})
        if result == "bad" or new is None:
            ctx.audit("anonymous", "login", result="bad_pin")
            raise HTTPException(401, {"reason": "bad_pin"})
        token, sess = ctx.auth.issue(new)
        response.set_cookie(COOKIE, token, max_age=ctx.auth.max_age, httponly=True, samesite="strict", path="/")
        ctx.audit(sess.who, "login", data={"role": sess.role})
        return {"role": sess.role, "who": sess.who, "perms": sorted(PERMS.get(sess.role, frozenset()))}

    @app.post("/api/logout")
    def logout(request: Request, response: Response) -> dict[str, Any]:
        sess = current_session(request)
        if sess is not None:
            ctx.auth.revoke(sess.sid)
            ctx.audit(sess.who, "logout")
        response.delete_cookie(COOKIE, path="/")
        return {"role": "viewer"}

    # ── 상태 ──
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "ts": time.time(), "version": __version__}

    @app.get("/api/state")
    def state(request: Request) -> dict[str, Any]:
        return {**ctx.live.snapshot(), "me": me(request), "clock_status": ctx.clock.status(),
                "camera_url": ctx.camera_url}

    # ── 외부 카메라 영상 (로그인한 사람만 · 저장 안 함) ──
    @app.get("/api/vision/frame")
    async def vision_frame(after: int = 0, sess: Session = require("video")) -> Response:
        """`after`와 다른 새 그림이 올 때까지 잠깐 기다렸다가 JPEG 한 장 · 없으면 204."""
        ctx.video.ask()
        t_end = time.monotonic() + ctx.video_wait_s
        while True:
            f = ctx.video.latest()
            if f is not None and f.n != after:
                return Response(f.jpg, media_type="image/jpeg", headers={
                    "X-Frame": str(f.n), "X-Age": f"{time.monotonic() - f.rx:.2f}", "X-Boxes": f.boxes})
            if time.monotonic() >= t_end:
                return Response(status_code=204)
            await asyncio.sleep(0.03)

    @app.get("/api/channels")
    def channels() -> dict[str, Any]:
        return {"channels": ctx.channels.to_list()}

    @app.get("/api/trend")
    def trend(tags: str, t0: float | None = None, t1: float | None = None, minutes: float | None = None,
              points: int = 600) -> dict[str, Any]:
        tag_list = _split(tags)
        if not tag_list or len(tag_list) > MAX_TREND_TAGS:
            raise HTTPException(400, {"reason": "bad_tags", "max": MAX_TREND_TAGS})
        start, end = _time_range(t0, t1, minutes)
        points = max(10, min(int(points), 5000))
        with ctx.db() as conn:
            if conn is None:
                return {"t0": start, "t1": end, "series": {}}
            return hdb.trend(conn, tag_list, start, end, points)

    @app.get("/api/export.csv")
    def export_csv(day: str | None = None, kind: str = "1m", tags: str | None = None,
                   t0: float | None = None, t1: float | None = None) -> Response:
        if kind not in ("raw", "1m"):
            raise HTTPException(400, {"reason": "bad_kind"})
        if day is not None:
            if not DAY.match(day):
                raise HTTPException(400, {"reason": "bad_day"})
            try:
                start, end = timeutil.local_day_bounds(dt.datetime.strptime(day, "%Y%m%d").date())
            except ValueError as exc:
                raise HTTPException(400, {"reason": "bad_day"}) from exc
            stamp = day
        else:
            start, end = _time_range(t0, t1, None, default_min=24 * 60)
            stamp = timeutil.day_stamp(start)
        if end - start > (MAX_RAW_SPAN_S if kind == "raw" else MAX_WIDE_SPAN_S):
            raise HTTPException(400, {"reason": "range_too_long"})
        buf = io.StringIO()
        with ctx.db() as conn:
            if conn is not None:
                if kind == "raw":
                    write_raw(conn, start, end, buf, _split(tags))
                else:
                    write_wide_1m(conn, start, end, buf, ctx.channels, _split(tags))
        name = f"{stamp}_historian_{kind}.csv"
        return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/events")
    def events(t0: float | None = None, t1: float | None = None, minutes: float | None = None,
               kinds: str = "evt,cmd,alarm,access,audit", limit: int = 200) -> dict[str, Any]:
        start, end = _time_range(t0, t1, minutes, default_min=24 * 60)
        with ctx.db() as conn:
            items = [] if conn is None else hdb.timeline(conn, t0=start, t1=end, kinds=_split(kinds),
                                                          limit=max(1, min(limit, 2000)))
        return {"items": items}

    def _table(table: str, t0: float | None, t1: float | None, minutes: float | None, limit: int) -> dict[str, Any]:
        start, end = _time_range(t0, t1, minutes, default_min=7 * 24 * 60)
        with ctx.db() as conn:
            rows = [] if conn is None else hdb.list_table(conn, table, t0=start, t1=end, limit=max(1, min(limit, 2000)))
        return {"items": rows}

    # ── 경보 ──
    def check_alarm(alarm_id: str, *, allow_all: bool = False) -> None:
        if allow_all and alarm_id == "*":
            return
        snap = ctx.live.alarms
        if snap is None:
            raise HTTPException(503, {"reason": "no_alarm_state"})
        if alarm_id not in {a.get("id") for a in snap.get("alarms", [])}:
            raise HTTPException(404, {"reason": "unknown_alarm"})

    @app.get("/api/alarms")
    def alarms() -> dict[str, Any]:
        return ctx.live.alarms or {"alarms": [], "counts": {}, "unavailable": True}

    @app.get("/api/alarms/history")
    def alarm_history(t0: float | None = None, t1: float | None = None, minutes: float | None = None,
                      limit: int = 200) -> dict[str, Any]:
        return _table("alarm_history", t0, t1, minutes, limit)

    @app.post("/api/alarms/ack", status_code=202)
    def alarm_ack(body: AckBody, sess: Session = require("ack")) -> dict[str, Any]:
        check_alarm(body.alarm, allow_all=True)
        ctx.bus.publish(topics.ALARM_ACK, {"alarm": body.alarm, "who": sess.who, "reason": body.reason})
        ctx.audit(sess.who, "alarm_ack", target=body.alarm, reason=body.reason, result="sent")
        return {"sent": True}

    @app.post("/api/alarms/{alarm_id}/shelve", status_code=202)
    def alarm_shelve(alarm_id: str, body: ShelveBody, sess: Session = require("shelve")) -> dict[str, Any]:
        check_alarm(alarm_id)
        if not allow_shelve_p1 and any(a.get("id") == alarm_id and a.get("priority") == 1
                                       for a in (ctx.live.alarms or {}).get("alarms", [])):
            raise HTTPException(409, {"reason": "p1_no_shelve"})
        if body.minutes > ctx.max_shelve_min:
            raise HTTPException(400, {"reason": "too_long", "max_minutes": ctx.max_shelve_min})
        ctx.bus.publish(topics.ALARM_SHELVE, {"alarm": alarm_id, "minutes": body.minutes, "who": sess.who,
                                              "reason": body.reason})
        ctx.audit(sess.who, "alarm_shelve", target=alarm_id, reason=body.reason, result="sent",
                  data={"minutes": body.minutes})
        return {"sent": True}

    @app.post("/api/alarms/{alarm_id}/unshelve", status_code=202)
    def alarm_unshelve(alarm_id: str, body: ReasonBody | None = None,
                       sess: Session = require("shelve")) -> dict[str, Any]:
        check_alarm(alarm_id)
        reason = body.reason if body else ""
        ctx.bus.publish(topics.ALARM_SHELVE, {"alarm": alarm_id, "minutes": 0, "who": sess.who, "reason": reason})
        ctx.audit(sess.who, "alarm_unshelve", target=alarm_id, reason=reason, result="sent")
        return {"sent": True}

    # ── 명령 ──
    @app.get("/api/commands")
    def commands(t0: float | None = None, t1: float | None = None, minutes: float | None = None,
                 limit: int = 200) -> dict[str, Any]:
        return _table("commands", t0, t1, minutes, limit)

    @app.post("/api/commands")
    def post_command(body: CommandBody, sess: Session = require("cmd")) -> JSONResponse:
        if body.op not in CMD_OPS:
            raise HTTPException(400, {"reason": "unknown_op"})
        if body.op == "reset" and "reset" not in PERMS.get(sess.role, frozenset()):  # 비상 정지 해제 = 엔지니어 (docs/관제와_제어_설계.md 8장)
            raise HTTPException(403, {"reason": "role_required", "need": "reset", "role": sess.role})
        if body.op == "sp":  # 목표값 변경 = 엔지니어 · 사유 필수 (docs/관제와_제어_설계.md 8장)
            if "sp" not in PERMS.get(sess.role, frozenset()):
                raise HTTPException(403, {"reason": "role_required", "need": "sp", "role": sess.role})
            if not body.reason.strip():
                raise HTTPException(400, {"reason": "reason_required"})
        try:
            encode_cmd(body.op, 9999, body.k, body.v)
        except ProtocolError as exc:
            raise HTTPException(400, {"reason": exc.why, "detail": exc.detail}) from exc
        rid = uuid.uuid4().hex[:12]
        if body.wait:
            ctx.live.expect("cmd_res", rid)
        ctx.bus.publish(topics.CMD_REQ, {"rid": rid, "op": body.op, "k": body.k, "v": body.v, "who": sess.who,
                                         "src": "dashboard", "reason": body.reason})
        res = ctx.live.wait("cmd_res", rid, ctx.cmd_wait_s) if body.wait else None
        if res is None:
            return JSONResponse({"rid": rid, "state": "pending"}, status_code=202)
        return JSONResponse(res)

    @app.get("/api/commands/{rid}")
    def command(rid: str) -> dict[str, Any]:
        res = ctx.live.result("cmd_res", rid)
        if res is not None:
            return res
        with ctx.db() as conn:
            row = None if conn is None else conn.execute(
                "SELECT * FROM commands WHERE rid=? ORDER BY id DESC LIMIT 1", (rid,)).fetchone()
        if row is None:
            raise HTTPException(404, {"reason": "unknown_rid"})
        return dict(row)

    # ── 출입 ──
    def access_online() -> None:
        """access 서비스가 없으면 기다리지 않고 바로 503 (요청이 갈 곳이 없음)."""
        st = ctx.live.services.get("access")
        if not st or st.get("state") != "online":
            raise HTTPException(503, {"reason": "access_offline", "state": (st or {}).get("state")})

    @app.get("/api/access")
    def access(limit: int = 50) -> dict[str, Any]:
        with ctx.db() as conn:
            log_rows = [] if conn is None else hdb.list_table(conn, "access_log", limit=max(1, min(limit, 500)))
        return {"state": ctx.live.access, "log": log_rows}

    @app.post("/api/access/exit")
    def access_exit(body: ExitBody, sess: Session = require("access_exit")) -> JSONResponse:
        if body.card is not None and not CARD_LABEL.match(body.card):
            raise HTTPException(400, {"reason": "bad_label"})
        access_online()
        rid = uuid.uuid4().hex[:12]
        ctx.live.expect("access_event", rid)
        ctx.bus.publish(topics.ACCESS_REQ, {"rid": rid, "action": "exit_button", "card": body.card, "who": sess.who,
                                            "reason": body.reason})
        res = ctx.live.wait("access_event", rid, ctx.cmd_wait_s + 1.0)
        if res is None:
            return JSONResponse({"rid": rid, "result": "pending"}, status_code=202)
        return JSONResponse(res, status_code=200 if res.get("result") in ("sent", "done") else 409)

    @app.put("/api/access/cards/{label}")
    def access_card(label: str, body: CardBody, sess: Session = require("access_card")) -> JSONResponse:
        if not CARD_LABEL.match(label):
            raise HTTPException(400, {"reason": "bad_label"})
        access_online()
        rid = uuid.uuid4().hex[:12]
        ctx.live.expect("access_event", rid)
        ctx.bus.publish(topics.ACCESS_REQ, {"rid": rid, "action": "set_inside", "card": label, "inside": body.inside,
                                            "who": sess.who, "reason": body.reason})
        res = ctx.live.wait("access_event", rid, 2.0)
        if res is None:
            return JSONResponse({"rid": rid, "result": "pending"}, status_code=202)
        return JSONResponse(res, status_code=200 if res.get("result") == "done" else 409)

    # ── 시스템 · 기록 ──
    @app.get("/api/system")
    def system() -> dict[str, Any]:
        base = ctx.db_path.parent if ctx.db_path.parent.exists() else ctx.cfg.pi_dir
        disk = shutil.disk_usage(base)
        with ctx.db() as conn:
            info = None if conn is None else hdb.db_info(conn, ctx.db_path)
        return {
            "version": __version__, "python": platform.python_version(), "platform": platform.platform(terse=True),
            "host_uptime_s": _host_uptime(), "app_uptime_s": round(time.time() - ctx.started, 1),
            "cpu_temp_c": _cpu_temp(),
            "disk": {"total_bytes": disk.total, "free_bytes": disk.free,
                     "used_pct": round(100.0 * (disk.total - disk.free) / disk.total, 1) if disk.total else None},
            "services": ctx.live.services, "link": ctx.live.link, "hello": ctx.live.hello,
            "clock": ctx.clock.status(), "db": info, "camera_url": ctx.camera_url,
        }

    @app.get("/api/system/diag")
    def diag() -> dict[str, Any]:
        link = ctx.live.link or {}
        return {
            "bus": dict(ctx.bus.stats), "ws": {"clients": len(ctx.hub.clients), "dropped": ctx.hub.dropped},
            "link_stats": link.get("stats"), "link_state": link.get("state"),
            "auth": {"login_enabled": ctx.auth.enabled, "ephemeral_secret": ctx.auth.ephemeral_secret,
                     "source": ctx.auth.source, "accounts": len(ctx.auth.accounts), "warnings": ctx.auth.warnings},
            "config": {"bus": ctx.cfg.get("bus.kind"), "port": ctx.cfg.get("collector.port"),
                       "cmd_wait_s": ctx.cmd_wait_s, "max_shelve_min": ctx.max_shelve_min,
                       "allow_shelve_p1": allow_shelve_p1},
        }

    @app.get("/api/audit")
    def audit(t0: float | None = None, t1: float | None = None, minutes: float | None = None,
              limit: int = 200) -> dict[str, Any]:
        return _table("audit", t0, t1, minutes, limit)

    @app.get("/api/clock")
    def clock_status() -> dict[str, Any]:
        return ctx.clock.status()

    @app.post("/api/clock/sync")
    def clock_sync(body: ClockBody, sess: Session = require("clock")) -> dict[str, Any]:
        code, res = ctx.clock.sync(body.browser_epoch_ms, sess.who)
        if code != 200:
            raise HTTPException(code, res)
        return res

    # ── WebSocket ──
    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        kinds = set(_split(websocket.query_params.get("kinds"))) or None
        await websocket.accept()
        client = ctx.hub.add(kinds)

        async def sender() -> None:
            while True:
                await websocket.send_json(await client.queue.get())

        async def receiver() -> None:
            while True:
                if await websocket.receive_text() == "ping":
                    with contextlib.suppress(asyncio.QueueFull):
                        client.queue.put_nowait({"type": "pong", "ts": time.time()})

        try:
            await websocket.send_json({"type": "snapshot", "data": ctx.live.snapshot()})
            tasks = {asyncio.create_task(sender()), asyncio.create_task(receiver())}
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in pending:
                task.cancel()
            for task in pending | done:
                with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, RuntimeError):
                    await task
        except WebSocketDisconnect:
            pass
        finally:
            ctx.hub.remove(client)

    # ── 화면 (관제 화면 index.html · API 시험 화면 test.html) ──
    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/test", include_in_schema=False)
    def test_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "test.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app
