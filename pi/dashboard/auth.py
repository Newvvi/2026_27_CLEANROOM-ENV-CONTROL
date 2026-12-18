"""운영 권한 — `.env`의 `CR_OPERATOR_PIN`으로 로그인 → 서명한 쿠키 (관람은 로그인 없이 보기만).

쿠키: `cr_session` · HttpOnly · SameSite=Strict · 기본 8시간. 실패가 많으면 잠깐 막아요 (기본 1분에 5번).
`who`는 이름이 아니라 `operator#ab12` (세션마다 다른 짧은 표시 · 개인 정보 없음).
"""

from __future__ import annotations

import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Callable

from itsdangerous import BadSignature, URLSafeTimedSerializer

COOKIE = "cr_session"


@dataclass(frozen=True)
class Session:
    sid: str
    who: str
    role: str = "operator"


class Auth:
    def __init__(
        self,
        pin: str | None,
        secret: str | None,
        *,
        session_hours: float = 8.0,
        max_fail: int = 5,
        window_s: float = 60.0,
        mono: Callable[[], float] = time.monotonic,
    ) -> None:
        self.pin = pin or None
        self.ephemeral_secret = not secret  # 비밀이 없으면 실행마다 새로 → 다시 시작하면 다시 로그인
        self._ser = URLSafeTimedSerializer(secret or secrets.token_hex(32), salt="cr-session-v1")
        self.max_age = int(session_hours * 3600)
        self.max_fail = max_fail
        self.window_s = window_s
        self._mono = mono
        self._fails: dict[str, list[float]] = {}
        self._revoked: set[str] = set()
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return self.pin is not None

    def check_pin(self, pin: str, client: str) -> str:
        """`ok` · `bad` · `locked` · `disabled`."""
        if not self.enabled:
            return "disabled"
        now = self._mono()
        with self._lock:
            recent = [t for t in self._fails.get(client, []) if now - t < self.window_s]
            self._fails[client] = recent
            if len(recent) >= self.max_fail:
                return "locked"
            assert self.pin is not None
            if hmac.compare_digest(pin.encode("utf-8"), self.pin.encode("utf-8")):
                self._fails.pop(client, None)
                return "ok"
            recent.append(now)
            return "bad"

    def issue(self) -> tuple[str, Session]:
        sid = secrets.token_hex(8)
        sess = Session(sid=sid, who=f"operator#{sid[:4]}")
        return self._ser.dumps({"sid": sid, "who": sess.who, "role": sess.role}), sess

    def verify(self, token: str | None) -> Session | None:
        if not token:
            return None
        try:
            data = self._ser.loads(token, max_age=self.max_age)
        except BadSignature:  # SignatureExpired도 여기
            return None
        if not isinstance(data, dict) or data.get("sid") in self._revoked:
            return None
        return Session(sid=str(data.get("sid")), who=str(data.get("who")), role=str(data.get("role", "operator")))

    def revoke(self, sid: str) -> None:
        with self._lock:
            self._revoked.add(sid)
