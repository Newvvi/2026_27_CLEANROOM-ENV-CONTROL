#!/usr/bin/env python3
"""설계 데이터 읽기 — 좌표 계산과 표 출력을 모아 둔 곳 (다른 도구가 가져다 써요).

좌표 (cm · gen_design.js와 같음)
  x  왼쪽 → 오른쪽   0 = B 왼쪽 벽 · 24 = B와 D 사이 벽 · 38 = D 오른쪽 벽 (바깥문 벽)
  y  아래 → 위       −2 = 책상 · 0 = 상자 바닥 · 8 = B 바닥 · 28 = B 천장 · 37.5 = A 바닥 · 72.5 = A 천장
  z  뒤 → 앞         −10 = 뒷벽 · +10 = 정면
벽 두께는 0으로 계산해요. 판 두께는 재단표(cut_sheet.py)에서 더해요.
표준 라이브러리만 써요 (Python 3.11 이상).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Iterable, Sequence

Vec = tuple[float, float, float]
DESIGN: Path = Path(__file__).resolve().parent.parent / "design.json"


def load_doc(path: Path = DESIGN) -> dict:
    return json.loads(Path(path).read_text("utf-8"))


def load(path: Path = DESIGN) -> list[dict]:
    """설계 JSON의 물체 목록."""
    return load_doc(path)["objects"]


def visible(doc: dict) -> list[dict]:
    """처음 화면에 보이는 물체 (전시 배치처럼 숨긴 부품은 뺌)."""
    return [o for o in doc["objects"] if o["part"] not in doc.get("hidden", [])]


def part_id(o: dict) -> str:
    """'22 안쪽 카메라 …' → '22' · 'S9 차압 …' → 'S9'."""
    return str(o["part"]).split(" ")[0]


def by_part(objs: Iterable[dict], pid: str) -> list[dict]:
    return [o for o in objs if part_id(o) == pid]


def one(objs: Iterable[dict], pid: str, name: str | None = None) -> dict:
    """부품 번호(pid) 안에서 이름에 name이 들어간 첫 물체 · 없으면 KeyError."""
    for o in by_part(objs, pid):
        if name is None or name in o["name"]:
            return o
    raise KeyError(f"3D 설계에 없음: 부품 {pid} · 이름 {name}")


def has(objs: Iterable[dict], pid: str, name: str = "") -> bool:
    return any(name in o["name"] for o in by_part(objs, pid))


def door_hole(objs: list[dict], pid: str) -> tuple[float, float, float, float]:
    """사람이 지나는 문(15 안쪽 · 17 바깥)의 벽 구멍: z0 · z1 · y0 · y1. 문턱 0.5는 이 구멍 안 아래에 있어요."""
    sill, film = one(objs, pid, "문턱"), one(objs, pid, "투명 필름 (경첩 쪽")
    z0, z1 = sill["z"] - sill["sz"] / 2, sill["z"] + sill["sz"] / 2
    return (z0, z1, sill["y"] - sill["sy"] / 2, film["y"] + film["sy"] / 2 - film["sz"])     # 필름은 위로 옆과 같은 만큼 넓음


def zone(objs: Iterable[dict], name: str) -> dict:
    for o in objs:
        if o["type"] == "zone" and o["name"] == name:
            return o
    raise KeyError(name)


def center(o: dict) -> Vec:
    return (float(o["x"]), float(o["y"]), float(o["z"]))


def size(o: dict) -> Vec:
    return (float(o["sx"]), float(o["sy"]), float(o["sz"]))


def aabb(o: dict) -> tuple[Vec, Vec]:
    """축에 맞춘 상자의 두 모서리 (회전은 무시)."""
    c, s = center(o), size(o)
    return (tuple(c[i] - s[i] / 2 for i in range(3)), tuple(c[i] + s[i] / 2 for i in range(3)))  # type: ignore[return-value]


def rot(rx: float, ry: float, rz: float) -> list[list[float]]:
    """three.js Euler 'XYZ' (도) → 회전 행렬 R = Rx · Ry · Rz."""
    a, b, c = (math.radians(v) for v in (rx, ry, rz))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return [[cb * cc, -cb * sc, sb],
            [ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb],
            [sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb]]


def corners(o: dict) -> list[Vec]:
    """돌아간 상자의 모서리 8개."""
    r, (hx, hy, hz), c = rot(o["rx"], o["ry"], o["rz"]), (v / 2 for v in size(o)), center(o)
    return [tuple(c[i] + r[i][0] * x + r[i][1] * y + r[i][2] * z for i in range(3))  # type: ignore[misc]
            for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]


def sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a: Vec, k: float) -> Vec:
    return (a[0] * k, a[1] * k, a[2] * k)


def dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a: Vec) -> Vec:
    return mul(a, 1 / math.sqrt(dot(a, a)))


def dist(a: Vec, b: Vec) -> float:
    return math.dist(a, b)


def manhattan(pts: Sequence[Vec]) -> float:
    """꺾은선 길이 — 벽을 따라 축 방향으로만 갈 때. fsum: 파이썬 버전이 달라도 같은 값."""
    return math.fsum(abs(b[i] - a[i]) for a, b in zip(pts, pts[1:]) for i in range(3))


def polyline(pts: Sequence[Vec]) -> float:
    """꺾은선 길이 — 점과 점을 똑바로 이을 때."""
    return math.fsum(dist(a, b) for a, b in zip(pts, pts[1:]))


def ceil_to(v: float, step: float) -> float:
    return math.ceil(v / step - 1e-9) * step


def f1(v: float) -> str:
    """소수 한 자리 · 끝의 .0은 뺌."""
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def fv(p: Vec) -> str:
    return "(" + ", ".join(f1(c) for c in p) + ")"


def md_table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    return "\n".join(out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])
