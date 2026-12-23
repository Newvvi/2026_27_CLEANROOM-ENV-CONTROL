"""채널 목록 — `channels_placeholder.json`(메가 tel 값) + 파이가 만드는 값(`mega.*` · `sys.*`).

태그는 `<묶음>.<이름>` (`tel`의 `src` + `v` 안의 키). air · th는 각 파트가 정하기 전 임시 이름이에요.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

CHANNELS_FILE = Path(__file__).resolve().parent / "channels_placeholder.json"


@dataclass(frozen=True)
class Channel:
    tag: str
    label: str
    kind: str  # number · enum · bool
    unit: str | None = None
    owner: str = "integration"
    status: str = "draft"
    pin: str | None = None
    values: tuple[str, ...] | None = None
    sim_base: float | None = None
    sim_noise: float | None = None
    derived: bool = False  # 파이가 만드는 값 (메가 tel이 아님)

    @property
    def src(self) -> str:
        return self.tag.split(".", 1)[0]

    @property
    def key(self) -> str:
        return self.tag.split(".", 1)[1]

    @property
    def numeric(self) -> bool:
        return self.kind == "number"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["values"] = list(self.values) if self.values else None
        return {k: v for k, v in d.items() if v is not None}

    def csv_column(self) -> str:
        """CSV 열 이름 — 단위를 붙여요 (AGENTS.md 6장 · `th_t_main_c` · `air_dp_pa`)."""
        name = self.tag.replace(".", "_").lower()
        unit = re.sub(r"[^a-z0-9]", "", (self.unit or "").lower())
        if unit and not name.endswith("_" + unit):
            name = f"{name}_{unit}"
        return name


DERIVED: tuple[Channel, ...] = (
    Channel("mega.mode", "메가 모드", "enum", values=("auto", "manual", "estop"), derived=True),
    Channel("mega.loop", "평균 루프 시간", "number", "ms", derived=True),
    Channel("mega.lmax", "최대 루프 시간", "number", "ms", derived=True),
    Channel("mega.ram", "남은 SRAM", "number", "B", derived=True),
    Channel("sys.link_online", "메가 연결", "bool", derived=True),
    Channel("sys.version_ok", "형식 버전 일치 (proto 2)", "bool", derived=True),
    Channel("sys.clock_ok", "파이 시각 동기", "bool", derived=True),
)


@dataclass
class ChannelRegistry:
    channels: list[Channel] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._by_tag = {c.tag: c for c in self.channels}

    @classmethod
    def load(cls, path: Path | None = None, *, with_derived: bool = True) -> "ChannelRegistry":
        raw = json.loads((path or CHANNELS_FILE).read_text(encoding="utf-8"))
        out: list[Channel] = []
        for item in raw.get("channels", []):
            sim = item.get("sim") or {}
            out.append(
                Channel(
                    tag=item["tag"],
                    label=item.get("label", item["tag"]),
                    kind=item.get("kind", "number"),
                    unit=item.get("unit"),
                    owner=item.get("owner", "integration"),
                    status=item.get("status", "draft"),
                    pin=item.get("pin"),
                    values=tuple(item["values"]) if item.get("values") else None,
                    sim_base=sim.get("base"),
                    sim_noise=sim.get("noise"),
                )
            )
        if with_derived:
            out.extend(DERIVED)
        return cls(out)

    def get(self, tag: str) -> Channel | None:
        return self._by_tag.get(tag)

    def by_src(self, src: str) -> list[Channel]:
        return [c for c in self.channels if c.src == src and not c.derived]

    def sources(self) -> list[str]:
        seen: list[str] = []
        for c in self.channels:
            if not c.derived and c.src not in seen:
                seen.append(c.src)
        return seen

    def tags(self) -> list[str]:
        return [c.tag for c in self.channels]

    def to_list(self) -> list[dict[str, Any]]:
        return [c.to_dict() for c in self.channels]
