"""설정 — JSON(비밀 없음) + .env(비밀만).

순서 (뒤가 이김): `common/config.default.json` → `local/config.json` → 환경 변수 `CR_CONFIG` 파일 →
`--config` 파일 → `--set a.b=값`. 비밀은 `.env`(또는 `CR_ENV_FILE`)와 `CR_*` 환경 변수에서만 읽어요.
"""

from __future__ import annotations

import copy
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

PI_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PI_DIR / "common" / "config.default.json"
LOCAL_CONFIG = PI_DIR / "local" / "config.json"
DEFAULT_ENV_FILE = PI_DIR / ".env"

# JSON에 이런 이름의 키가 있으면 비밀로 보고 거절해요 (비밀은 .env에만)
_SECRET_KEY = re.compile(r"(password|passwd|secret|token|psk|pin_code|operator_pin)$", re.IGNORECASE)

SECRET_ENV_KEYS = (
    "CR_OPERATOR_PIN",
    "CR_OPERATOR_PINS",
    "CR_SESSION_SECRET",
    "CR_MQTT_USER",
    "CR_MQTT_PASSWORD",
    "CR_HOTSPOT_SSID",
    "CR_HOTSPOT_PASSWORD",
)


class ConfigError(ValueError):
    """설정이 잘못됨."""


def deep_merge(base: Mapping[str, Any], over: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = copy.deepcopy(dict(base))
    for key, value in over.items():
        if isinstance(value, Mapping) and isinstance(out.get(key), Mapping):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def set_dotted(data: dict[str, Any], dotted: str, value: Any) -> None:
    node = data
    parts = dotted.split(".")
    for part in parts[:-1]:
        nxt = node.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            node[part] = nxt
        node = nxt
    node[parts[-1]] = value


def parse_set_args(items: list[str] | None) -> dict[str, Any]:
    """`["a.b=1", "c=socket://x"]` → `{"a.b": 1, "c": "socket://x"}` (값은 JSON이면 JSON으로)."""
    out: dict[str, Any] = {}
    for item in items or []:
        if "=" not in item:
            raise ConfigError(f"--set 형식은 key=value: {item!r}")
        key, raw = item.split("=", 1)
        try:
            out[key.strip()] = json.loads(raw)
        except ValueError:
            out[key.strip()] = raw
    return out


def parse_env_file(path: Path) -> dict[str, str]:
    """`.env` 읽기 (python-dotenv가 있으면 그것으로)."""
    try:
        from dotenv import dotenv_values

        return {k: v for k, v in dotenv_values(path).items() if v is not None}
    except ImportError:
        pass
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip().removeprefix("export ").strip()] = value.strip().strip("'\"")
    return out


def _check_no_secrets(data: Any, where: str = "") -> None:
    if isinstance(data, Mapping):
        for key, value in data.items():
            path = f"{where}.{key}" if where else str(key)
            if _SECRET_KEY.search(str(key)) and value not in (None, ""):
                raise ConfigError(f"비밀로 보이는 키 {path!r}는 JSON이 아니라 .env에 두세요")
            _check_no_secrets(value, path)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"설정 파일을 읽을 수 없음: {path} ({exc})") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"설정 파일은 JSON 객체여야 해요: {path}")
    return data


@dataclass
class Config:
    data: dict[str, Any]
    env: dict[str, str] = field(default_factory=dict)
    pi_dir: Path = PI_DIR

    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.data
        for part in dotted.split("."):
            if not isinstance(node, Mapping) or part not in node:
                return default
            node = node[part]
        return node

    def section(self, name: str) -> dict[str, Any]:
        value = self.get(name, {})
        return dict(value) if isinstance(value, Mapping) else {}

    def secret(self, name: str, default: str | None = None) -> str | None:
        value = self.env.get(name)
        return value if value else default

    def path(self, dotted: str, default: str | None = None) -> Path:
        raw = self.get(dotted, default)
        if raw is None:
            raise ConfigError(f"경로 설정 없음: {dotted}")
        p = Path(str(raw))
        return p if p.is_absolute() else self.pi_dir / p

    def with_overrides(self, overrides: Mapping[str, Any]) -> "Config":
        data = copy.deepcopy(self.data)
        for key, value in overrides.items():
            set_dotted(data, key, value)
        _check_no_secrets(data)
        return Config(data, dict(self.env), self.pi_dir)

    def with_env(self, **env: str) -> "Config":
        merged = dict(self.env)
        merged.update(env)
        return Config(copy.deepcopy(self.data), merged, self.pi_dir)


def load_config(
    extra: str | Path | None = None,
    *,
    env_file: str | Path | None = None,
    overrides: Mapping[str, Any] | None = None,
    environ: Mapping[str, str] | None = None,
    read_local: bool = True,
) -> Config:
    environ = os.environ if environ is None else environ
    data = _read_json(DEFAULT_CONFIG)
    files: list[Path] = []
    if read_local and LOCAL_CONFIG.exists():
        files.append(LOCAL_CONFIG)
    if environ.get("CR_CONFIG"):
        files.append(Path(environ["CR_CONFIG"]))
    if extra:
        files.append(Path(extra))
    for path in files:
        data = deep_merge(data, _read_json(path))
    _check_no_secrets(data)

    env: dict[str, str] = {}
    env_path = Path(env_file or environ.get("CR_ENV_FILE") or DEFAULT_ENV_FILE)
    if env_path.exists():
        env.update(parse_env_file(env_path))
    env.update({k: v for k, v in environ.items() if k.startswith("CR_")})
    cfg = Config(data, env)
    if overrides:
        cfg = cfg.with_overrides(overrides)
    return cfg
