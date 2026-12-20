"""운영 권한 — `.env`의 PIN으로 로그인 → 서명한 쿠키 (관람은 로그인 없이 보기만).

PIN 두 가지 방법 (둘 다 `pi/.env` · 저장소에 올리지 않음 · 예시는 `pi/deploy/env.example`):

- `CR_OPERATOR_PINS=op1:<PIN>:engineer,op2:<PIN>,op3:<PIN>` — 팀원마다 PIN (control-architecture.md 5 · 8장).
  `표시:PIN[:역할]` · 역할은 `operator`(기본) 또는 `engineer` · 기록의 `who`는 `op1`처럼 (이름 대신 표시).
- `CR_OPERATOR_PIN=<PIN>` — 공유 PIN 하나 (예전 방식). 역할은 `operator` (엔지니어 일은 `CR_OPERATOR_PINS`에 `:engineer`) · `who`는 `operator#ab12`
  (세션마다 다른 짧은 표시 · 개인 정보 없음).

둘 다 없으면 로그인이 꺼져요 → 화면은 보기만 (서버 시작 때 경고 · `/api/me`의 `login_hint`).
쿠키: `cr_session` · HttpOnly · SameSite=Strict · 기본 8시간. 실패가 많으면 잠깐 막아요 (기본 1분에 5번).
"""

from __future__ import annotations

import hmac
import re
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Callable

from itsdangerous import BadSignature, URLSafeTimedSerializer

COOKIE = "cr_session"
ROLES = ("operator", "engineer")
LABEL = re.compile(r"^[A-Za-z0-9_-]{1,16}$")
_WEAK = {"1234", "4321", "1212", "2580", "0852", "123456", "654321", "123123"}  # 경고만 (막지는 않음)
LOGIN_HINT = ("pi/.env에 CR_OPERATOR_PIN=<PIN> (공유 하나) 또는 CR_OPERATOR_PINS=op1:<PIN>:engineer,op2:<PIN> "
              "(팀원마다)를 넣고 서비스를 다시 시작하세요 — pi/deploy/README.md")


@dataclass(frozen=True)
class Session:
    sid: str
    who: str
    role: str = "operator"


@dataclass(frozen=True)
class Account:
    label: str | None  # None = 공유 PIN
    pin: str
    role: str


def parse_accounts(pins: str | None, pin: str | None) -> tuple[list[Account], list[str]]:
    """(계정 목록, 경고 목록) — 경고에는 PIN 자체를 넣지 않아요."""
    accounts: list[Account] = []
    warnings: list[str] = []
    for item in (pins or "").split(","):
        item = item.strip()
        if not item:
            continue
        parts = item.split(":")
        if len(parts) not in (2, 3) or not LABEL.match(parts[0]) or not parts[1]:
            warnings.append(f"CR_OPERATOR_PINS 항목 형식이 틀림 (표시:PIN[:역할]) → '{parts[0][:16]}' 건너뜀")
            continue
        label, value = parts[0], parts[1]
        role = parts[2] if len(parts) == 3 else "operator"
        if role not in ROLES:
            warnings.append(f"CR_OPERATOR_PINS '{label}'의 역할 '{role[:16]}'를 모름 → operator")
            role = "operator"
        if any(a.label == label for a in accounts):
            warnings.append(f"CR_OPERATOR_PINS 표시 '{label}'가 두 번 → 뒤의 것 건너뜀")
            continue
        if any(hmac.compare_digest(a.pin, value) for a in accounts):
            warnings.append(f"CR_OPERATOR_PINS '{label}'의 PIN이 다른 사람과 같음 → 건너뜀 (누가 했는지 구분이 안 돼요)")
            continue
        accounts.append(Account(label, value, role))
    if pin:
        if accounts:
            warnings.append("CR_OPERATOR_PINS가 있어서 CR_OPERATOR_PIN(공유)은 쓰지 않아요")
        else:
            accounts.append(Account(None, pin, "operator"))
    for a in accounts:
        if len(a.pin) < 4 or a.pin in _WEAK or len(set(a.pin)) == 1:
            warnings.append(f"PIN이 너무 쉬움 ({a.label or '공유 PIN'}) — 4자리 이상 · 같은 숫자 반복 · 1234 같은 순서 피하기")
    return accounts, warnings


class Auth:
    def __init__(
        self,
        pin: str | None,
        secret: str | None,
        *,
        pins: str | None = None,
        session_hours: float = 8.0,
        max_fail: int = 5,
        window_s: float = 60.0,
        mono: Callable[[], float] = time.monotonic,
    ) -> None:
        self.accounts, self.warnings = parse_accounts(pins, pin or None)
        if any(a.label for a in self.accounts):
            self.source: str | None = "CR_OPERATOR_PINS"
        else:
            self.source = "CR_OPERATOR_PIN" if self.accounts else None
        self.ephemeral_secret = not secret  # 비밀이 없으면 실행마다 새로 → 서버를 다시 시작하면 다시 로그인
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
        return bool(self.accounts)

    def login(self, pin: str, client: str) -> tuple[str, Session | None]:
        """(`ok` · `bad` · `locked` · `disabled`, 세션)."""
        if not self.enabled:
            return "disabled", None
        now = self._mono()
        with self._lock:
            recent = [t for t in self._fails.get(client, []) if now - t < self.window_s]
            self._fails[client] = recent
            if len(recent) >= self.max_fail:
                return "locked", None
            match: Account | None = None
            for a in self.accounts:  # 모두 비교 (몇 번째 계정인지 시간 차로 새지 않게)
                if hmac.compare_digest(pin.encode("utf-8"), a.pin.encode("utf-8")) and match is None:
                    match = a
            if match is None:
                recent.append(now)
                return "bad", None
            self._fails.pop(client, None)
        return "ok", self._new_session(match)

    def check_pin(self, pin: str, client: str) -> str:
        """예전 API — `ok` · `bad` · `locked` · `disabled`."""
        return self.login(pin, client)[0]

    @staticmethod
    def _new_session(account: Account) -> Session:
        sid = secrets.token_hex(8)
        return Session(sid=sid, who=account.label or f"operator#{sid[:4]}", role=account.role)

    def issue(self, sess: Session | None = None) -> tuple[str, Session]:
        if sess is None:  # 예전 API (공유 PIN 하나일 때)
            sess = self._new_session(self.accounts[0] if self.accounts else Account(None, "", "operator"))
        return self._ser.dumps({"sid": sess.sid, "who": sess.who, "role": sess.role}), sess

    def verify(self, token: str | None) -> Session | None:
        if not token:
            return None
        try:
            data = self._ser.loads(token, max_age=self.max_age)
        except BadSignature:  # SignatureExpired도 여기
            return None
        if not isinstance(data, dict) or data.get("sid") in self._revoked:
            return None
        role = str(data.get("role", "operator"))
        return Session(sid=str(data.get("sid")), who=str(data.get("who")), role=role if role in ROLES else "operator")

    def revoke(self, sid: str) -> None:
        with self._lock:
            self._revoked.add(sid)
