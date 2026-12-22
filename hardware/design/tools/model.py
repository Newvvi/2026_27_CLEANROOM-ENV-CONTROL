#!/usr/bin/env python3
"""설계 3D 데이터 공통 도구 — JSON 읽기 · 좌표 · 꺾은선 길이 · 표 출력.

좌표 (설계 v4.1 · 단위 cm · gen_design_v4.1.js와 같음 · 구역 치수는 v3.7과 같음 · 괄호는 v3.6)
  x  왼쪽 → 오른쪽   0 = B 왼쪽 벽 · 24 = B | D 칸막이 · 38 = D 오른쪽 벽 (바깥문 벽)
  y  아래 → 위       0 = 상자 바닥 · -2 = 책상 면 (다리 2cm) · 8 (6) = B 바닥 · 28 (26) = 하단 모듈 위 · 37.5 (35.5) = 중단 위 · 72.5 (70.5) = A 천장
  z  뒤 → 앞         -10 = 뒷벽 · +10 = 정면 (아크릴 쪽)
3D 모델에는 벽 두께가 없어요 (0) → 두께는 우드락 실측 뒤 반영 (결정 25)
담당: 박지원 (integration) · 2026-12-16 · 표준 라이브러리만 (Python 3.11 이상)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Iterable, Sequence

Vec = tuple[float, float, float]

DESIGN: Path = Path(__file__).resolve().parent.parent / "design_v3.5.json"
# v3.6 (12/21): cut_sheet.py · harness.py · camera_ribbon.py · overview.py 모두 치수를 JSON에서 읽어 DESIGN_LATEST(v4.1)를 기본으로 씀.
# DESIGN(v3.5)은 옛 버전 비교 · 회귀 확인용 (--design ../design_v3.5.json · ../design_v3.6.json · ../design_v3.7.json · ../design_v3.8.json으로 돌리면 그때 문서 숫자가 그대로 나옴)
DESIGN_LATEST: Path = Path(__file__).resolve().parent.parent / "design_v4.1.json"


def version(doc: dict) -> str:
    """doc['v'] → 'v3.8' · 뒷자리가 0이면 'v4' (12/22 박지원: v3.9 대신 v4)."""
    big, small = divmod(int(doc["v"]), 10)
    return f"v{big}.{small}" if small else f"v{big}"


def load(path: Path = DESIGN) -> list[dict]:
    """설계 JSON의 objects 목록."""
    with path.open(encoding="utf-8") as f:
        return json.load(f)["objects"]


def part_id(o: dict) -> str:
    """'22 관제 카메라 …' → '22' · 'S9 차압 …' → 'S9' · '구역' → '구역'."""
    return str(o["part"]).split(" ")[0]


def by_part(objs: Iterable[dict], pid: str) -> list[dict]:
    return [o for o in objs if part_id(o) == pid]


def one(objs: Iterable[dict], pid: str, name: str | None = None) -> dict:
    """부품 번호(pid) 안에서 이름에 name이 들어간 첫 물체 · 없으면 KeyError."""
    for o in by_part(objs, pid):
        if name is None or name in o["name"]:
            return o
    raise KeyError(f"3D 모델에 없음: 부품 {pid} · 이름 {name}")


def part_label(objs: Iterable[dict], pid: str) -> str:
    """부품 번호의 전체 라벨 (3D 도구에 보이는 이름)."""
    for o in objs:
        if part_id(o) == pid:
            return str(o["part"])
    raise KeyError(pid)


def zone_in(objs: Iterable[dict], pid: str) -> dict:
    """부품 번호(pid) 안의 구역(zone) 물체."""
    for o in by_part(objs, pid):
        if o["type"] == "zone":
            return o
    raise KeyError(pid)


def has(objs: Iterable[dict], pid: str, name: str) -> bool:
    """부품 번호(pid) 안에 이름에 name이 들어간 물체가 있는지 (버전마다 다른 부품 확인용)."""
    return any(name in o["name"] for o in by_part(objs, pid))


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
    """축 정렬 상자 (회전은 무시 · 회전한 문 · 판은 근사)."""
    c, s = center(o), size(o)
    return (
        (c[0] - s[0] / 2, c[1] - s[1] / 2, c[2] - s[2] / 2),
        (c[0] + s[0] / 2, c[1] + s[1] / 2, c[2] + s[2] / 2),
    )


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
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def dist(a: Vec, b: Vec) -> float:
    d = sub(a, b)
    return math.sqrt(dot(d, d))


def manhattan(pts: Sequence[Vec]) -> float:
    """꺾은선 길이 — 구간마다 |dx| + |dy| + |dz| (축 방향 직선 구간의 합)."""
    return sum(abs(b[0] - a[0]) + abs(b[1] - a[1]) + abs(b[2] - a[2]) for a, b in zip(pts, pts[1:]))


def polyline(pts: Sequence[Vec]) -> float:
    """꺾은선 길이 — 구간마다 직선 거리."""
    return sum(dist(a, b) for a, b in zip(pts, pts[1:]))


def euler_xyz_dir(rx_deg: float, ry_deg: float, rz_deg: float) -> Vec:
    """three.js Euler 'XYZ' (R = Rx · Ry · Rz)로 돌린 +y 방향 — 'cyl' 구간의 방향."""
    a, b, c = (math.radians(v) for v in (rx_deg, ry_deg, rz_deg))
    x, y, z = -math.sin(c), math.cos(c), 0.0                                  # Rz
    x, z = x * math.cos(b) + z * math.sin(b), -x * math.sin(b) + z * math.cos(b)  # Ry
    y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)   # Rx
    return (x, y, z)


def seg_ends(o: dict) -> tuple[Vec, Vec]:
    """'cyl' 구간(gen_design의 seg)의 두 끝점."""
    d = euler_xyz_dir(o["rx"], o["ry"], o["rz"])
    half = mul(d, float(o["sy"]) / 2)
    c = center(o)
    return sub(c, half), add(c, half)


def chain(segs: Sequence[dict]) -> list[Vec]:
    """순서대로 이어진 구간들 → 꺾은점 목록 (가까운 끝끼리 연결)."""
    ends = [seg_ends(s) for s in segs]
    if len(ends) == 1:
        return [ends[0][0], ends[0][1]]
    a0, a1 = ends[0]
    b0, b1 = ends[1]
    joint_is_a1 = min(dist(a1, b0), dist(a1, b1)) <= min(dist(a0, b0), dist(a0, b1))
    pts: list[Vec] = [a0, a1] if joint_is_a1 else [a1, a0]
    for e0, e1 in ends[1:]:
        pts.append(e1 if dist(e0, pts[-1]) <= dist(e1, pts[-1]) else e0)
    return pts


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
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)
