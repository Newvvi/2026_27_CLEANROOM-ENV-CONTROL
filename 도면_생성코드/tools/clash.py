#!/usr/bin/env python3
"""겹침 검사 — 서로 다른 부품이 같은 자리를 차지하는지 설계 좌표로 확인해요.

돌아간 물체는 돌아간 상자로, 원통은 둘러싼 상자로 봐요. 그래서 원통끼리는 실제보다 조금 넓게 잡혀요.
0.1cm 이하로 닿는 것은 붙어 있는 것으로 봐요. 구역과 시야(투명), 일부러 겹친 자리(MEANT)는 빼요.
문 2개는 문에 붙은 자석과 함께 닫힘부터 90°까지 돌려 보고 문턱에 안 걸리는지도 보고, 안쪽 카메라 자리에서 안쪽 문을 보는 줄도 막힌 곳이 없는지 봐요 (나중에 켤 수 있게).
실행: python3 도면_생성코드/tools/clash.py   (문제가 있으면 종료 코드 1)
"""
from __future__ import annotations

import argparse
import math
import sys
from itertools import combinations
from pathlib import Path

import model as m

TOUCH = 0.1   # cm · 이만큼까지는 맞닿은 것
# 일부러 겹친 자리: (부품, 부품, 물체 이름에 든 말)
MEANT = [
    ("0", "14", "패킹"),              # 패킹이 눌려서 HEPA 아래 틀을 감쌈
    ("0", "12", "패킹"),              # 패킹은 벽 두께 위에 앉음 (3D는 벽 두께를 0으로 그려서 겹쳐 보임)
    ("4", "S11", "벽 구멍"),           # 벽 구멍은 빈자리 표시
    ("4-1", "4-3", "입구 조절판"),      # 조절판이 칼라의 틈으로 지나감
    ("5", "6", "니플"),               # 호스가 니플에 끼워짐
]
SOFT = ("스펀지 띠", "고무자석 조각")          # 닫힌 문이 일부러 누르거나 닿는 것


def axes(o: dict) -> list[m.Vec]:
    r = m.rot(o["rx"], o["ry"], o["rz"])
    return [(r[0][i], r[1][i], r[2][i]) for i in range(3)]


def depth(a: dict, b: dict) -> float:
    """두 상자가 파고든 깊이 (cm) · 떨어져 있으면 0 이하 (분리축 정리)."""
    A, B, d = axes(a), axes(b), m.sub(m.center(b), m.center(a))
    ha, hb = [v / 2 for v in m.size(a)], [v / 2 for v in m.size(b)]
    best = 1e9
    for ax in A + B + [m.cross(p, q) for p in A for q in B]:
        n = m.dot(ax, ax) ** 0.5
        if n < 1e-6:
            continue
        ax = m.mul(ax, 1 / n)
        gap = sum(h * abs(m.dot(ax, v)) for h, v in zip(ha + hb, A + B)) - abs(m.dot(ax, d))
        best = min(best, gap)
        if best <= TOUCH:
            break
    return best


def solid(doc: dict) -> list[dict]:
    return [o for o in m.visible(doc) if o["type"] not in ("zone", "cone")]


def clashes(doc: dict) -> list[tuple[str, str, str, float]]:
    """(부품 쌍, 물체, 물체, 깊이 cm) · 부품 쌍마다 가장 깊은 것 하나."""
    worst: dict[tuple[str, str], tuple[str, str, str, float]] = {}
    for a, b in combinations(solid(doc), 2):
        pa, pb = m.part_id(a), m.part_id(b)
        if pa == pb or any({pa, pb} == set(k[:2]) and k[2] in a["name"] + b["name"] for k in MEANT):
            continue
        v = depth(a, b)
        if v > TOUCH and v > worst.get((pa, pb), ("", "", "", 0.0))[3]:
            worst[(pa, pb)] = (f"{pa} ↔ {pb}", a["name"], b["name"], v)
    return list(worst.values())


def door_sweep(doc: dict, pid: str, hinge: tuple[float, float]) -> list[tuple[str, str, str, float]]:
    """문을 닫힘 0°부터 90°까지 5°씩 돌려 보며 걸리는 물체 (−x 쪽으로 열림). 문에 붙은 자석과 철 조각도 같이 돌아요."""
    objs, leaf = solid(doc), m.one(doc["objects"], pid, "문")
    moving = [leaf] + [o for o in objs if "문 쪽" in o["name"] and abs(o["x"] - leaf["x"]) < leaf["sz"]]
    base = -leaf["ry"]                                  # 그림에서 열려 있는 각도
    fixed = [o for o in objs if all(o is not v for v in moving) and not o["name"].startswith(SOFT)
             and (m.part_id(o) != pid or "문턱" in o["name"])]
    out: dict[str, tuple[str, str, str, float]] = {}
    for deg in range(0, 91, 5):
        t = math.radians(deg - base)
        for o in moving:
            dx, dz = o["x"] - hinge[0], o["z"] - hinge[1]
            at = dict(o, x=hinge[0] + dx * math.cos(t) - dz * math.sin(t), z=hinge[1] + dx * math.sin(t) + dz * math.cos(t), ry=o["ry"] - (deg - base))
            for f in fixed:
                v = depth(at, f)
                if v > TOUCH and v > out.get(f["name"], ("", "", "", 0.0))[3]:
                    out[f["name"]] = (f"{pid} 문 {deg}° ↔ {m.part_id(f)}", o["name"], f["name"], v)
    return list(out.values())


def camera_blocked(doc: dict) -> list[tuple[str, str, str, float]]:
    """안쪽 카메라 → 안쪽 문 자리(네 모서리와 가운데) 줄을 막는 물체."""
    objs = solid(doc)
    cam, door = m.center(m.one(objs, "22", "카메라 보드")), m.one(objs, "15", "문")
    z0, z1, _, _ = m.door_hole(doc["objects"], "15")
    x, y, h, z, w = 24.0, door["y"], door["sy"] / 2, (z0 + z1) / 2, (z1 - z0) / 2
    pts = [(x, y, z)] + [(x, y + a * (h - 0.5), z + b * (w - 0.5)) for a in (-1, 1) for b in (-1, 1)]
    out = {}
    for pt in pts:
        n = 200
        for i in range(8, n - 8):
            q = m.add(cam, m.mul(m.sub(pt, cam), i / n))
            for o in objs:
                if m.part_id(o) in ("22", "15", "S15"):
                    continue
                r, d = axes(o), m.sub(q, m.center(o))
                if all(abs(m.dot(ax, d)) < v / 2 for ax, v in zip(r, m.size(o))):
                    out[o["name"]] = ("22 카메라 → 안쪽 문", "보는 줄", o["name"], 0.0)
    return list(out.values())


def problems(doc: dict) -> list[tuple[str, str, str, float]]:
    hinge = {pid: (x, m.door_hole(doc["objects"], pid)[0]) for pid, x in (("15", 24.0), ("17", 38.0))}
    return clashes(doc) + door_sweep(doc, "15", hinge["15"]) + door_sweep(doc, "17", hinge["17"]) + camera_blocked(doc)


def main() -> int:
    ap = argparse.ArgumentParser(description="부품 겹침 검사")
    ap.add_argument("--design", type=Path, default=m.DESIGN)
    a = ap.parse_args()
    rows = problems(m.load_doc(a.design))
    print(f"겹침 검사: {len(rows)}곳")
    if rows:
        print(m.md_table(["부품", "물체", "물체", "깊이 (cm)"], [[p, x, y, m.f1(v)] for p, x, y, v in rows]))
    return 1 if rows else 0


if __name__ == "__main__":
    sys.exit(main())
