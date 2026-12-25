"""메가 ↔ 파이 메시지 형식 v0.3 — docs/메가_라즈베리파이_메시지_형식.md를 코드로.

- 파이 → 메가: `encode_cmd()` (한 줄 56바이트 이하 · 키 순서 id · op · k · v)
- 파이 → 메가 온습도 값: `encode_env()` (2초마다 · id 없음 · 답 없음)
- 메가 → 파이: `decode_mega_line()` (200바이트 이하 · 형식 검사)
- 메가가 파이 줄을 읽는 규칙: `parse_pi_line()` (가짜 메가와 시험이 같은 규칙을 쓰도록)
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Any

PROTO = 2
BAUD = 115200
MAX_PI_LINE = 56  # 파이 → 메가 · 줄 끝(\n) 포함
MAX_PI_CONTENT = MAX_PI_LINE - 1  # \n 뺀 내용 (\r은 메가가 무시)
MAX_MEGA_LINE = 200  # 메가 → 파이
MAX_LEN_BY_T = {"hello": 64, "hb": 96, "tel": 200, "evt": 128, "ack": 72}  # 메가_라즈베리파이_메시지_형식.md 2장 · 줄 끝 포함 (가장 긴 ack는 65)
MAX_K_LEN = 12
MAX_V_LEN = 6
MAX_WHY_LEN = 12
ID_MIN, ID_MAX = 1, 9999

CMD_OPS = ("mode", "sp", "set", "estop", "reset", "enter", "exit", "clear")  # id · ack가 있는 명령
OPS = ("ping", *CMD_OPS, "env")  # ping · env는 id · ack 없음
MODES = ("auto", "manual", "estop")
SETTABLE_MODES = ("auto", "manual")
MSG_TYPES = ("hello", "hb", "tel", "evt", "ack")
SH_PHASES = (
    "idle", "in_open1", "in_close1", "in_blow", "in_open2", "in_close2",
    "out_open2", "out_close2", "out_open1", "out_close1",
    "drain", "drain_close", "fault", "fault_close",
)
DOOR_STATES = ("closed", "open", "moving", "ajar")  # ajar: 닫으라고 했는데 덜 닫힘 (문 접점)
# `env`(파이의 메인 온습도 값)로 받는 범위 — 센서가 낼 수 있는 값 (메가 temp_humid_reference.cpp와 같게)
ENV_T_MIN, ENV_T_MAX = -40.0, 85.0  # 양 끝 값은 안 받음
ENV_H_MIN, ENV_H_MAX = 0.0, 100.0
BAD_LINE_WHY = ("parse", "too_long", "missing")
MODE_WHY = ("cmd", "timeout", "link", "trip", "reset")
SEQ_END = ("seq_done", "seq_timeout", "seq_abort")

# 8장 거절 이유 (모듈 이유는 각 파트가 정함 · 12자 이하)
REJECT_WHY = {
    "bad_mode": "지금 모드에서 안 됨",
    "estop": "비상 정지 중 (reset만 됨)",
    "busy": "출입 순서가 도는 중 · 안에 사람이 있음",
    "interlock": "두 문이 동시에 열리게 됨",
    "range": "범위 밖 값",
    "unknown_k": "모르는 키",
    "unknown_op": "모르는 명령",
    "not_ready": "아직 준비되지 않음 (enter: 차압 · 먼지 / reset · th.kit_ok: 위험 원인이 남음)",
    "sensor": "에어샤워 거리 센서 값이 없음",
    "door": "문이 끝까지 닫히지 않음",
}

# 7장 이벤트 이름
EVENTS: dict[str, tuple[str, ...]] = {
    "comm": ("bad_line", "link_lost", "link_ok"),
    "mode": ("to_auto", "to_manual", "to_estop"),
    "safety": ("trip",),
    "sh": (
        "enter_start", "exit_start", "detected", "left",
        "door_out_open", "door_out_closed", "door_in_open", "door_in_closed",
        "blow_start", "blow_end", "seq_done", "seq_timeout", "seq_abort",
        "drain_start", "sensor_fault", "sensor_ok", "door_jam",
    ),
    "ready": ("start_ok", "fan_bad", "ready", "not_ready"),
    "th": (
        "env_src", "leak", "leak_ok", "kit_dehum_off", "kit_dehum_ok", "kit_reheat_off", "kit_reheat_ok",
        "kit_stuck", "frost", "frost_end",
    ),
    "servo": ("queue_full",),
}

_K_RE = re.compile(r"^[a-z][a-z0-9]*\.[a-z0-9_]+$")


class ProtocolError(ValueError):
    """형식 오류 — `why`는 짧은 이유 (메가_라즈베리파이_메시지_형식.md 7 · 8장 이름을 따름)."""

    def __init__(self, why: str, detail: str = "") -> None:
        super().__init__(f"{why}: {detail}" if detail else why)
        self.why = why
        self.detail = detail


def valid_id(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and ID_MIN <= value <= ID_MAX


def next_id(current: int) -> int:
    """9999 다음은 1."""
    return ID_MIN if current >= ID_MAX else current + 1


def is_number(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # float로 바꿀 수 없을 만큼 큰 정수 (10**400)
        return False


def fmt_number(value: float | int) -> str:
    """소수 2자리까지 · 뒤의 0 없음 (50 · 50.5 · -100.5)."""
    if not is_number(value):
        raise ProtocolError("range", f"숫자가 아님: {value!r}")
    if isinstance(value, int):
        return str(value)
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def validate_k(k: str) -> None:
    if not isinstance(k, str) or not _K_RE.match(k):
        raise ProtocolError("unknown_k", f"k 모양은 <묶음>.<이름>: {k!r}")
    if len(k) > MAX_K_LEN:
        raise ProtocolError("unknown_k", f"k는 {MAX_K_LEN}자 이하: {k!r} ({len(k)}자)")


def encode_cmd(op: str, cmd_id: int | None = None, k: str | None = None, v: Any = None) -> bytes:
    """파이 → 메가 한 줄 (줄 끝 포함). 규칙에 맞지 않으면 ProtocolError."""
    if op not in OPS:
        raise ProtocolError("unknown_op", op)
    if op == "ping":
        if cmd_id is not None or k is not None or v is not None:
            raise ProtocolError("range", "ping에는 id · k · v 없음")
        return b'{"op":"ping"}\n'
    if op == "env":
        raise ProtocolError("unknown_op", "env는 encode_env()로")
    if not valid_id(cmd_id):
        raise ProtocolError("missing", f"id는 {ID_MIN}~{ID_MAX}: {cmd_id!r}")
    parts = [f'"id":{cmd_id}', f'"op":"{op}"']
    if op in ("sp", "set"):
        if k is None:
            raise ProtocolError("unknown_k", "k 없음")
        validate_k(k)
        if not is_number(v):
            raise ProtocolError("range", f"{op}의 v는 숫자: {v!r}")
        text = fmt_number(v)
        if len(text) > MAX_V_LEN:
            raise ProtocolError("range", f"v는 {MAX_V_LEN}자 이하: {text}")
        parts += [f'"k":"{k}"', f'"v":{text}']
    elif op == "mode":
        if k is not None or v not in SETTABLE_MODES:
            raise ProtocolError("range", f"mode의 v는 auto · manual: {v!r}")
        parts.append(f'"v":"{v}"')
    elif k is not None or v is not None:
        raise ProtocolError("range", f"{op}에는 k · v 없음")
    line = ("{" + ",".join(parts) + "}\n").encode("ascii")
    if len(line) > MAX_PI_LINE:
        raise ProtocolError("too_long", f"{len(line)}바이트 > {MAX_PI_LINE}")
    return line


def env_ok(t: Any, h: Any) -> bool:
    """메인 온습도 값이 센서가 낼 수 있는 범위인가."""
    return is_number(t) and is_number(h) and ENV_T_MIN < t < ENV_T_MAX and ENV_H_MIN <= h <= ENV_H_MAX


def encode_env(t: float, h: float) -> bytes:
    """파이 → 메가: 메인 온습도 값 (°C · %RH · 소수 1자리). 범위 밖이면 ProtocolError."""
    if not env_ok(t, h):
        raise ProtocolError("range", f"온습도 값: {t!r} · {h!r}")
    return f'{{"op":"env","t":{t:.1f},"h":{h:.1f}}}\n'.encode("ascii")


def _reject_constant(name: str) -> Any:
    raise ValueError(f"JSON에 {name} 없음")


def _parse_float(text: str) -> float | None:
    value = float(text)
    return value if math.isfinite(value) else None  # 1e400 → inf → null (센서 오류와 같게)


def _parse_int(text: str) -> int | None:
    value = int(text)
    try:
        float(value)
    except OverflowError:
        return None  # float로 나타낼 수 없는 정수 → null (뒤에서 계산하다 죽지 않게)
    return value


def _loads(text: str) -> Any:
    """JSON 읽기 — NaN · Infinity 거절 · 나타낼 수 없는 숫자는 null."""
    return json.loads(text, parse_constant=_reject_constant, parse_float=_parse_float, parse_int=_parse_int)


# ── 메가 → 파이 ──

def _is_ms(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def _is_str(x: Any) -> bool:
    return isinstance(x, str) and x != ""


_SRC_RE = re.compile(r"^[a-z0-9_]+$")


def _is_src(x: Any) -> bool:
    """묶음 · 이벤트 출처 — 버스 토픽 · 태그 이름에 들어가요 (`+` · `/` 등이 오면 토픽이 깨짐)."""
    return isinstance(x, str) and len(x) <= 16 and _SRC_RE.match(x) is not None


_REQUIRED: dict[str, dict[str, Any]] = {
    "hello": {"fw": _is_str, "proto": lambda x: isinstance(x, int) and not isinstance(x, bool)},
    "hb": {"ms": _is_ms, "mode": lambda x: x in MODES, "loop": is_number, "lmax": is_number, "ram": is_number},
    "tel": {"ms": _is_ms, "src": _is_src, "v": lambda x: isinstance(x, dict)},
    "evt": {"ms": _is_ms, "src": _is_src, "name": _is_str},
    "ack": {"id": valid_id, "ok": lambda x: isinstance(x, bool)},
}


def validate_mega_msg(msg: dict[str, Any]) -> None:
    t = msg.get("t")
    if t not in _REQUIRED:
        raise ProtocolError("unknown_t", repr(t))
    for key, check in _REQUIRED[t].items():
        if key not in msg or not check(msg[key]):
            raise ProtocolError("missing", f"{t}.{key}")
    if "why" in msg and not isinstance(msg["why"], str):
        raise ProtocolError("missing", f"{t}.why는 글자")
    if "dup" in msg and not isinstance(msg["dup"], bool):
        raise ProtocolError("missing", f"{t}.dup은 true/false")
    if "q" in msg and not isinstance(msg["q"], bool):
        raise ProtocolError("missing", f"{t}.q는 true/false")


def decode_mega_line(raw: bytes | str) -> dict[str, Any]:
    """메가 → 파이 한 줄 → dict. 규칙에 맞지 않으면 ProtocolError (`parse` · `too_long` · `missing` · `unknown_t`)."""
    if isinstance(raw, str):
        raw = raw.encode("utf-8", "replace")
    data = raw.replace(b"\r", b"").rstrip(b"\n")
    if len(data) + 1 > MAX_MEGA_LINE:
        raise ProtocolError("too_long", f"{len(data) + 1}바이트")
    try:
        msg = _loads(data.decode("ascii"))
    except UnicodeDecodeError:
        raise ProtocolError("parse", "ASCII가 아님") from None
    except ValueError as exc:
        raise ProtocolError("parse", str(exc)) from None
    if not isinstance(msg, dict):
        raise ProtocolError("parse", "JSON 객체가 아님")
    validate_mega_msg(msg)
    limit = MAX_LEN_BY_T[msg["t"]]
    if len(data) + 1 > limit:
        raise ProtocolError("too_long", f"{msg['t']} {len(data) + 1}바이트 > {limit}")
    return msg


def encode_mega_msg(msg: dict[str, Any]) -> bytes:
    """메가 → 파이 줄 만들기 (가짜 메가용 · 공백 없는 JSON + \\n)."""
    return (json.dumps(msg, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


# ── 메가가 파이 줄을 읽는 규칙 (가짜 메가 · 시험) ──

@dataclass(frozen=True)
class Command:
    """메가가 읽은 파이 명령 — op 확인 · 값 검사는 실행할 때 (unknown_op · range …)."""

    op: str
    id: int | None
    k: str | None = None
    v: Any = None


@dataclass(frozen=True)
class BadLine:
    """`ack`를 보낼 수 없는 줄 → `evt comm bad_line` + why."""

    why: str


def parse_pi_line(content: bytes) -> Command | BadLine | None:
    """줄 하나(줄 끝 \\n 뺀 것). 빈 줄은 None (무시)."""
    content = content.replace(b"\r", b"")
    if not content.strip():
        return None
    if len(content) > MAX_PI_CONTENT:
        return BadLine("too_long")
    try:
        obj = _loads(content.decode("ascii"))
    except (UnicodeDecodeError, ValueError):
        return BadLine("parse")
    if not isinstance(obj, dict):
        return BadLine("parse")
    op = obj.get("op")
    raw_id = obj.get("id")
    if op == "ping":
        return Command("ping", raw_id if valid_id(raw_id) else None)
    if op == "env":
        t, h = obj.get("t"), obj.get("h")
        return Command("env", None, None, (float(t), float(h))) if env_ok(t, h) else BadLine("missing")
    if not isinstance(op, str) or not op or not valid_id(raw_id):
        return BadLine("missing")
    k = obj.get("k")
    return Command(op, raw_id, k if isinstance(k, str) else None, obj.get("v"))
