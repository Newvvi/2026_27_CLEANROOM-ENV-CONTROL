#!/usr/bin/env python3
"""3D 페이지의 "우드락 보기"에 덧그리는 벽판 — 설계 좌표에서 판과 구멍을 뽑아요.

3D는 벽 두께를 0으로 그려서, 판도 얇게(0.1cm) 바깥으로 붙여 그려요. 실제로 자를 크기는 재단표(cut_sheet.py)에 있어요.
정면 테두리와 조작부, B 바닥, 팬 판은 설계에 물체로 있어서 여기에는 없어요.
판 하나 = {n 이름, p 판에 수직인 축, at 자리, d 바깥 쪽(±1), r [u0, v0, u1, v1], h 구멍 목록} · u, v는 x면 (z, y), y면 (x, z), z면 (x, y)
"""
from __future__ import annotations

import model as m

UV = {"x": (2, 1), "y": (0, 2), "z": (0, 1)}


def walls(objs: list[dict]) -> list[dict]:
    box = lambda n: m.aabb(m.zone(objs, n))  # noqa: E731
    a, b, c = box("A 상류 챔버"), box("B 청정 구역"), box("C 하부 리턴")
    (x0, _, z0), (x1, y4, z1) = a
    xm, y0, y1, y3 = b[1][0], c[0][1], b[1][1], a[0][1]

    def hole(o: dict, p: str) -> list[float]:
        lo, hi = m.aabb(o)
        u, v = UV[p]
        return [round(k, 2) for k in (lo[u], lo[v], hi[u], hi[v])]

    def door(pid: str) -> list[float]:
        top, d = m.one(objs, pid, "문틀 턱 (위)"), m.one(objs, pid, "문")
        return [round(k, 2) for k in (top["z"] - top["sz"] / 2, d["y"] - d["sy"] / 2, top["z"] + top["sz"] / 2, d["y"] + d["sy"] / 2)]

    def named(pid: str, start: str, p: str) -> list[list[float]]:
        return [hole(o, p) for o in m.by_part(objs, pid) if o["name"].startswith(start)]

    out: list[dict] = []

    def board(n: str, p: str, at: float, d: int, r: tuple[float, float, float, float], h: list[list[float]]) -> None:
        out.append({"n": n, "p": p, "at": at, "d": d, "r": list(r), "h": h})

    for tag, lo, hi in (("L", y0, y1), ("M", y1, y3), ("T", y3, y4)):
        left = {"L": named("2", "벽 구멍 14×4", "x"), "T": named("2", "벽 구멍 14×2.8", "x")}.get(tag, [])
        right = {"L": [door("17"), *named("19", "배기 그릴", "x")], "T": named("4", "벽 구멍", "x") + named("7", "벽 구멍", "x")}.get(tag, [])
        back = named("24", "관통부", "z") + named("24-2", "선 구멍", "z") + named("20", "노즐 구멍", "z") if tag == "L" else []
        board(f"{tag} 왼판", "x", x0, -1, (z0, lo, z1, hi), left)
        board(f"{tag} 오른판", "x", x1, 1, (z0, lo, z1, hi), right)
        board(f"{tag} 뒤판", "z", z0, -1, (x0, lo, x1, hi), back)
        if tag != "T":
            board(f"{tag} 칸막이", "x", xm, 1, (z0, lo, z1, hi), [door("15")] if tag == "L" else [])
    board("L 바닥판", "y", y0, -1, (x0, z0, x1, z1), [])
    board("L 에어샤워실 천장", "y", y1, 1, (xm, z0, x1, z1), [])
    board("T 오른쪽 바닥", "y", y3, -1, (xm, z0, x1, z1), [])
    board("T 천장", "y", y4, 1, (x0, z0, x1, z1), named("1", "외기 필터", "y"))
    return out
