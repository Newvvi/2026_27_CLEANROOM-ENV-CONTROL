#!/usr/bin/env python3
"""카메라 리본 세 안 비교 — A 파이를 관통부 24 옆으로 · B 긴 리본 · C 카메라를 에어샤워실로 (결정 34).

계산 규칙 (모두 어림이라 실물로 확인해요)
  · 리본 폭 1.6cm: 면 안에서 90° 꺾기 1번 = 1.6cm · 면 밖으로 굽히기 1번 = 0.5cm · 여유 10%
  · 라즈베리파이 4 기판 8.5 × 5.6cm · CSI 단자는 USB-C 쪽 끝에서 4.65cm, HDMI 쪽 끝에서 1.1cm (추정)
  · OV5647 화각 53.5° × 41.4° (추정) · 보이는 비율 = 바닥이나 문을 1cm 점으로 나눠, 화각 안에 있고 가리는 물체가 없는 점의 비율
실행: python3 hardware/design/tools/camera_ribbon.py   → hardware/harness.md의 카메라 리본 절에서 써요
"""
from __future__ import annotations

import argparse
import math
from itertools import product
from pathlib import Path

import harness
import model as m
from model import Vec

SET_CM = 30.0                     # OV5647에 들어 있는 리본
FOLD, BEND, SLACK = 1.6, 0.5, 0.10
HFOV, VFOV = 53.5, 41.4
PI_W, PI_H, CSI_U, CSI_V = 8.5, 5.6, 4.65, 1.1
Rect = tuple[float, float, float, float]   # x0 · x1 · y0 · y1


def need(raw: float, folds: int, bends: int) -> float:
    return (raw + folds * FOLD + bends * BEND) * (1 + SLACK)


def long_ribbon(objs: list[dict], b: harness.Box) -> tuple[float, float]:
    """B: 카메라 → 뒷벽 안 → 관통부 24 → 뒷벽 밖 → 제어부 위층 파이. (경로, 필요)"""
    cam, gate = m.one(objs, "22", "카메라 보드"), m.center(m.one(objs, "24"))
    lo, hi = m.aabb(m.one(objs, "23", "라즈베리파이 4 (관제)"))
    csi: Vec = (lo[0] + CSI_U, hi[1], hi[2] - CSI_V)
    path = m.polyline([(1.3, cam["y"] - 1.3, cam["z"]), (1.3, b.yp, b.zin), (gate[0], b.yp, b.zin), (gate[0], b.yp, b.zb), (b.t0[0], b.yp, b.zb), b.t0])
    return path, need(path + m.manhattan([b.t0, csi]), 2, 4)


def pi_by_gate(objs: list[dict], b: harness.Box) -> tuple[float, Rect]:
    """A: 뒷벽 밖에서 파이를 놓을 수 있는 자리 가운데 리본이 가장 짧은 곳. (필요, 기판 자리)"""
    lo24, hi24 = m.aabb(m.one(objs, "24"))
    keep: list[Rect] = [(hi24[0], b.t0[0], b.yp - 1, b.yp + 1)]                     # 24로 오는 선 묶음
    for o, pad in [(m.one(objs, "S9", "SDP810"), 1.0), (m.one(objs, "24"), 1.0)] + [(o, 0.0) for o in m.by_part(objs, "0") if "버클 뒤" in o["name"]] \
            + [(o, 0.5) for o in m.by_part(objs, "20") if "통" in o["name"]]:
        lo, hi = m.aabb(o)
        keep.append((lo[0] - pad, hi[0] + pad, lo[1] - pad, hi[1] + pad))
    keep += [(x - 1.5, x + 1.5, y - 1.5, y + 1.5) for g in ("P-D", "P-C") for _, x, y in [b.gates[g]]]
    cam: Vec = (1.3, m.one(objs, "22", "카메라 보드")["y"] - 1.3, m.one(objs, "22", "카메라 보드")["z"])
    # 기판 방향 4가지: (폭, 높이, CSI 단자 x, y)
    turns = [(PI_W, PI_H, CSI_U, CSI_V), (PI_H, PI_W, PI_H - CSI_V, CSI_U), (PI_W, PI_H, PI_W - CSI_U, PI_H - CSI_V), (PI_H, PI_W, CSI_V, PI_W - CSI_U)]
    best = (1e9, (0.0, 0.0, 0.0, 0.0))
    for (w, h, u, v), ix, iy in product(turns, range(0, 77), range(0, 72)):
        r: Rect = (ix * 0.5, ix * 0.5 + w, iy * 0.5, iy * 0.5 + h)
        if r[1] > b.wt or r[3] > 27.3 or any(r[0] < k[1] and k[0] < r[1] and r[2] < k[3] and k[2] < r[3] for k in keep):
            continue
        cx, cy = r[0] + u, r[2] + v
        for i, yc in product(range(int(lo24[0] * 2) + 1, int(hi24[0] * 2)), (lo24[1] + 0.5, b.yp, hi24[1] - 0.5)):
            xc = i / 2
            raw = m.polyline([cam, (1.3, yc, b.zin), (xc, yc, b.zin), (xc, yc, b.zb)]) + m.manhattan([(xc, yc, b.zb), (cx, yc, b.zb), (cx, cy, b.zb - 1)])
            n = need(raw, 1 + (abs(cx - xc) > 0.5 and abs(cy - yc) > 0.5), 4)
            if n < best[0]:
                best = (n, r)
    return best


def camera_in_shower(objs: list[dict], b: harness.Box) -> tuple[float, Vec]:
    """C: 에어샤워실 오른벽 뒤쪽(바깥문 경첩 뒤)에 단 카메라 → 제어부의 상자 쪽 모서리에 세운 파이. (필요, 렌즈 자리)"""
    lo, _ = m.aabb(m.one(objs, "23"))
    q: Vec = (lo[0] + 0.5, lo[1] + 7.0, m.aabb(m.one(objs, "23"))[1][2] - 0.5)
    y, z = b.yb0 + 11, b.zb + 2.7
    raw = m.manhattan([(b.wt - 0.6, y - 1.25, z), (b.xr, y - 1.25, z), (b.xr, q[1], z), (b.xr, q[1], q[2]), q])
    return need(raw, 1, 4), (b.wt - 0.9, y, z)


def seen(objs: list[dict], b: harness.Box, cam: Vec, aim: Vec, door_open: bool) -> dict[str, float]:
    """면마다 보이는 비율 (%)."""
    f = m.norm(m.sub(aim, cam))
    r = m.norm(m.cross(f, (0.0, 1.0, 0.0)))
    u = m.cross(r, f)
    solids = [m.aabb(o) for o in objs if m.part_id(o) in ("S1", "S2", "S6", "S7", "S10")] + [m.aabb(m.one(objs, k, "서보")) for k in ("15", "17")]
    door = m.aabb(m.one(objs, "17", "문"))[1][1]
    cells = lambda a, z: [a + 0.5 + i for i in range(int(z - a))]  # noqa: E731
    faces = {
        "청정 구역 바닥": [((x, b.yb0, z), (0.0, 1.0, 0.0)) for x in cells(0, b.wb) for z in cells(-10, 10)],
        "안쪽 문": [((b.wb, y, z), (-1.0 if cam[0] < b.wb else 1.0, 0.0, 0.0)) for y in cells(b.yb0, door) for z in cells(-4.5, 5.5)],
        "에어샤워실 바닥": [((x, b.yb0, z), (0.0, 1.0, 0.0)) for x in cells(b.wb, b.wt) for z in cells(-10, 10)],
    }

    def visible(p: Vec, n: Vec) -> bool:
        d = m.sub(p, cam)
        fwd = m.dot(d, f)
        if fwd < 0.5 or abs(math.degrees(math.atan2(m.dot(d, r), fwd))) > HFOV / 2 or abs(math.degrees(math.atan2(m.dot(d, u), fwd))) > VFOV / 2:
            return False
        if -m.dot(m.norm(d), n) < math.cos(math.radians(80)):              # 너무 누운 시선
            return False
        if (cam[0] - b.wb) * (p[0] - b.wb) < 0:                           # 칸막이를 지남 → 열린 문 구멍으로만
            q = m.add(cam, m.mul(d, (b.wb - cam[0]) / d[0]))
            if not (door_open and b.yb0 <= q[1] <= door and -4.5 <= q[2] <= 5.5):
                return False
        steps = [m.add(cam, m.mul(d, i / 60)) for i in range(4, 59)]
        return not any(all(lo[i] <= q[i] <= hi[i] for i in range(3)) for q in steps for lo, hi in solids)

    return {k: 100 * sum(visible(p, n) for p, n in pts) / len(pts) for k, pts in faces.items()}


def report(objs: list[dict]) -> str:
    b = harness.Box(objs)
    o = m.one(objs, "22", "촬영 범위")
    apex: Vec = (m.one(objs, "22", "카메라 보드")["x"] + 0.3, *m.center(m.one(objs, "22", "카메라 보드"))[1:])
    path, n_b = long_ribbon(objs, b)
    n_a, rect = pi_by_gate(objs, b)
    n_c, pos_c = camera_in_shower(objs, b)

    def view(cam: Vec, aim: Vec) -> str:
        shut, opened = seen(objs, b, cam, aim, False), seen(objs, b, cam, aim, True)
        return ", ".join(f"{k} {v:.0f}%" + (f" (문이 열리면 {opened[k]:.0f}%)" if opened[k] - v > 1 else "") for k, v in shut.items())

    now, shower = view(apex, m.center(o)), view(pos_c, (b.wb + 1, b.yb0, 3.0))
    rows = [
        ["A. 파이를 관통부 24 옆으로", f"**{m.f1(n_a)}**", "됨", f"기판 자리: 뒷벽 밖 x {m.f1(rect[0])}~{m.f1(rect[1])}, y {m.f1(rect[2])}~{m.f1(rect[3])}", now],
        ["B. 긴 리본", f"**{m.f1(n_b)}**", "안 됨", f"제어부까지 경로만 {m.f1(path)}", now],
        ["C. 카메라를 에어샤워실 오른벽으로", f"**{m.f1(n_c)}**", "됨" if n_c <= SET_CM else "안 됨", f"렌즈 자리 {m.fv(pos_c)}, 파이는 제어부의 상자 쪽 모서리", shower],
    ]
    return m.md_table(["안", "리본 필요 (cm, 계산)", f"세트 리본 {m.f1(SET_CM)}cm로", "자리", "보이는 비율 (계산)"], rows)


def main() -> None:
    ap = argparse.ArgumentParser(description="카메라 리본 세 안 비교")
    ap.add_argument("--design", type=Path, default=m.DESIGN)
    print(report(m.load(ap.parse_args().design)))


if __name__ == "__main__":
    main()
