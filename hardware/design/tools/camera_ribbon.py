#!/usr/bin/env python3
"""카메라 리본 근거 — 결정 34 💡의 (A) 파이 옮기기 · (B) 긴 리본 · (C) 카메라 옮기기를 숫자로 비교해요.

목적: 우드락 실측 전에 세 안의 리본 길이 · 보이는 범위를 미리 계산 → parts/integration/camera-ribbon.md
기준 (설계 v4 · 3D 좌표 계산값 · 모두 가정 · 치수는 setup()이 설계 JSON의 구역에서 읽음)
  - 지금 경로 = v3.8까지 3D 25번 구간 5개 (gen_design_v3.x.js) 그대로 · v4부터 3D에 선을 안 그려서 같은 규칙으로 여기서 계산
  - 리본은 15핀 1mm 피치 FFC · 폭 약 1.6cm (추정)
    · 리본 면 안에서 90° 꺾기 = 45° 접기 1번 = 폭만큼 (1.6cm) 더 듦 (추정)
    · 리본 면 밖으로 굽히기 = 1번에 0.5cm (추정 · 굽힘 반지름 여유)
    · 여유 10% (리본은 늘어나지 않음 · 단자 꽂을 여유)
  - 파이 4 기판 8.5 × 5.6cm · CSI 단자 가운데 = USB-C 쪽 끝에서 4.65cm · HDMI 쪽 끝에서 1.1cm (추정 · 실물 확인 필요)
  - 화각 OV5647 표준 렌즈 53.5° × 41.4° (추정 · 모듈 렌즈 확인 필요) · 화면 가로는 바닥과 나란히
  - 보이는 범위 = 화각 안 + 가리는 물체 없음 (장비 · 받침대 · 팬 · 칸막이) · 문짝 자체가 가리는 것은 무시
실행: python3 hardware/design/tools/camera_ribbon.py [--design 파일]
담당: 박지원 (integration) · 2026-12-16 · 표준 라이브러리만
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import model as m
from model import Vec

SET_CM = 30.0          # 세트 리본 (결정 23)
RIBBON_W = 1.6         # 리본 폭 (추정)
FOLD_CM = RIBBON_W     # 면 안 90° 꺾기 1번
BEND_CM = 0.5          # 면 밖 굽힘 1번
SLACK_R = 0.10         # 리본 여유
HFOV, VFOV = 53.5, 41.4  # OV5647 표준 렌즈 (추정 · 모듈 렌즈 확인 필요)
PI_W, PI_H = 8.5, 5.6
CSI_U, CSI_V = 4.65, 1.1   # 기판 모서리(USB-C · HDMI 쪽)에서 CSI 단자 가운데 (추정)
# 아래 값은 설계 v4 기본값 (v3.7과 같음) · main()이 setup(objs)로 설계 JSON에서 다시 계산해요 (v3.5 · v3.6 → 그때와 같은 숫자)
ZH = 10.0                  # 상자 안 깊이의 반 (뒷벽 z = -ZH)
WB, WT = 24.0, 38.0        # B · D 칸막이 x · D 오른벽 x
YB0, YB1 = 8.0, 28.0       # B 바닥 y · 하단 모듈 위 y
DOOR_TOP = 22.0            # 3D 15 · 17 문 열림구 위 끝 y
DOOR_Z = 5.0               # 문 열림구 z 반폭
DOOR_Z0 = -4.97            # 바깥문 문짝 뒤 끝 z (경첩 쪽)
PI_Z_CONN = -12.2          # 뒷벽(-ZH)에 받침 1cm로 붙였을 때 단자 입구 z (추정)
PI_Z_BACK = -12.6          # 기판 + 부품 뒤 끝 (추정)
ZB, ZIN = -11.2, -9.7
CAM_CONN_X = 1.3           # 카메라 보드의 리본 단자 x (25번 경로 시작점)
XR = 39.2                  # 오른벽 밖 경로 x (harness.py R2와 같음)
Q_B: Vec = (47.0, -0.5, -12.5)   # (B) 제어부 바닥에 눕힌 파이의 CSI 단자 (가정 · 23 왼쪽 뒤 +3 · +1.5 · 앞 −3.5)
Q_C: Vec = (44.5, 5.0, -9.5)     # (C) 제어부 왼쪽 앞 모서리에 세운 파이의 CSI 단자 (가정 · 가장 가까운 경우)
MODULE_TOP = 27.3                # 하단 모듈 위 (버클 · 패킹 아래 0.7)


def setup(objs: list[dict]) -> None:
    """설계 JSON의 구역 · 23 · 문에서 위 치수를 다시 읽어요."""
    global ZH, WB, WT, YB0, YB1, DOOR_TOP, DOOR_Z, DOOR_Z0, PI_Z_CONN, PI_Z_BACK, ZB, ZIN, XR, Q_B, Q_C, MODULE_TOP
    (_, YB0, bz0), (WB, YB1, _) = m.aabb(m.zone(objs, "B 청정 구역"))
    (_, _, _), (WT, _, _) = m.aabb(m.zone(objs, "D 에어샤워실"))
    ZH = -bz0
    door = next(o for o in objs if m.part_id(o) == "17" and o["name"] == "문")
    (_, _, dz0), (_, DOOR_TOP, _) = m.aabb(door)
    DOOR_Z = round(-dz0)
    DOOR_Z0 = dz0
    PI_Z_CONN, PI_Z_BACK = -ZH - 2.2, -ZH - 2.6
    ZB, ZIN = -ZH - 1.2, -ZH + 0.3
    XR = WT + 1.2
    (cx0, cy0, _), (_, cy1, cz1) = m.aabb(m.one(objs, "23"))
    Q_B = (cx0 + 3.0, cy0 + 1.5, cz1 - 3.5)
    if m.has(objs, "23", "라즈베리파이 4 (관제)"):   # v4부터: 제어부 위층에 놓인 실제 자리 (HDMI 변이 앞 · USB-C 쪽 끝이 왼쪽)
        lo, hi = m.aabb(m.one(objs, "23", "라즈베리파이 4 (관제)"))
        Q_B = (round(lo[0] + CSI_U, 2), hi[1], round(hi[2] - CSI_V, 2))
    Q_C = (cx0 + 0.5, cy0 + 7.0, cz1 - 0.5)
    MODULE_TOP = YB1 - 0.7


def need_len(raw: float, folds: int, bends: int, slack: float = SLACK_R) -> float:
    return (raw + folds * FOLD_CM + bends * BEND_CM) * (1 + slack)


# ---------- 지금 경로 ----------
def current_path(objs: list[dict]) -> tuple[list[Vec], list[dict]]:
    segs = sorted(m.by_part(objs, "25"), key=lambda s: int(s["name"].split()[-1])) if m.has(objs, "25", "") else []
    if segs:
        return m.chain(segs), segs
    # v4부터 3D에 선을 그리지 않음 (박지원 12/22) → 25번이 쓰던 꺾은점 그대로
    cam, (px, py, _) = m.one(objs, "22", "카메라 보드"), m.center(m.one(objs, "24"))
    pts: list[Vec] = [(CAM_CONN_X, round(cam["y"] - 1.3, 2), cam["z"]), (CAM_CONN_X, py, ZIN), (px, py, ZIN), (px, py, ZB),
                      (WT + 7.0, py, ZB), (WT + 7.0, 6.0, ZB)]
    return pts, []


# ---------- (A) 파이를 B 뒷벽 밖에 ----------
@dataclass
class Placement:
    rot: int                 # 0: HDMI 쪽이 아래 · 90 · 180 · 270 (반시계)
    x0: float
    y0: float
    w: float
    h: float
    conn: Vec
    cross: Vec               # 24를 지나는 자리 (바깥)
    raw: float
    folds: int
    bends: int

    @property
    def need(self) -> float:
        return need_len(self.raw, self.folds, self.bends)


def csi_point(rot: int, x0: float, y0: float) -> tuple[float, float, float, float]:
    """회전별 기판 크기와 CSI 단자 위치 (뒷벽 밖에서 볼 때 x · y)."""
    if rot == 0:      # 긴 변 가로 · HDMI 변이 아래
        return PI_W, PI_H, x0 + CSI_U, y0 + CSI_V
    if rot == 180:    # HDMI 변이 위
        return PI_W, PI_H, x0 + PI_W - CSI_U, y0 + PI_H - CSI_V
    if rot == 90:     # 긴 변 세로 · HDMI 변이 오른쪽
        return PI_H, PI_W, x0 + PI_H - CSI_V, y0 + CSI_U
    return PI_H, PI_W, x0 + CSI_V, y0 + PI_W - CSI_U   # 270: HDMI 변이 왼쪽


def keepouts(objs: list[dict]) -> list[tuple[str, float, float, float, float]]:
    """뒷벽 밖에서 피할 사각형 (x0, x1, y0, y1) · 이름."""
    out = []
    lo, hi = m.aabb(m.one(objs, "S9", "SDP810"))
    out.append(("SDP810 (+1cm)", lo[0] - 1, hi[0] + 1, lo[1] - 1, hi[1] + 1))
    lo, hi = m.aabb(m.one(objs, "24"))
    out.append(("관통부 24 (+1cm · 다른 선 15가닥도 지나감)", lo[0] - 1, hi[0] + 1, lo[1] - 1, hi[1] + 1))
    import harness as h   # 같은 관통부 · 선 띠 가정을 쓰려고
    h.setup(objs)
    yp = h.G["yp"]
    out.append((f"24로 오는 다른 선 띠 (harness.md · y {m.f1(yp)})", hi[0], h.T0[0], yp - 1.0, yp + 1.0))
    for k in ("P-D", "P-C"):
        _, px, py, _ = h.PASS[k]
        out.append((f"💡 {k} 관통부 (harness.md 가정)", px - 1.5, px + 1.5, py - 1.5, py + 1.5))
    for o in m.by_part(objs, "0"):
        if o["name"].startswith("버클 뒤"):
            lo, hi = m.aabb(o)
            out.append((o["name"], lo[0], hi[0], lo[1], hi[1]))
    return out


def overlaps(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]


def option_a(objs: list[dict]) -> tuple[list[Placement], list[tuple[str, str]]]:
    cam_conn: Vec = current_path(objs)[0][0]
    lo24, hi24 = m.aabb(m.one(objs, "24"))
    kos = keepouts(objs)
    found: list[Placement] = []
    for rot in (0, 90, 180, 270):
        for ix in range(0, int(WT * 2) + 1):
            for iy in range(0, 72):
                x0, y0 = ix * 0.5, iy * 0.5
                w, h, cx, cy = csi_point(rot, x0, y0)
                rect = (x0, x0 + w, y0, y0 + h)
                if rect[1] > WT or rect[3] > MODULE_TOP:
                    continue
                if any(overlaps(rect, k[1:]) for k in kos):
                    continue
                best: Placement | None = None
                for xc10 in range(int((lo24[0] + 0.5) * 10), int((hi24[0] - 0.5) * 10) + 1, 5):
                    for yc in (lo24[1] + 0.5, (lo24[1] + hi24[1]) / 2, hi24[1] - 0.5):
                        xc = xc10 / 10
                        inside = [cam_conn, (cam_conn[0], yc, ZIN), (xc, yc, ZIN), (xc, yc, ZB)]
                        raw_in = m.polyline(inside)
                        out_pts = [(xc, yc, ZB), (cx, yc, ZB), (cx, cy, PI_Z_CONN)]
                        raw_out = m.manhattan(out_pts)
                        folds = 1 + (1 if abs(cx - xc) > 0.5 and abs(cy - yc) > 0.5 else 0)
                        p = Placement(rot, x0, y0, w, h, (cx, cy, PI_Z_CONN), (xc, yc, ZB), raw_in + raw_out, folds, 4)
                        if best is None or p.need < best.need:
                            best = p
                if best is not None:
                    found.append(best)
    found.sort(key=lambda p: p.need)
    # 손으로 고른 자리: 24 바로 위 · 24 왼쪽 · 24 오른쪽(SDP810 쪽) — 왜 안 되는지도 보여 줌
    named: list[tuple[str, str]] = []
    mid24 = (lo24[0] + hi24[0]) / 2
    checks = [
        ("24 바로 위 (가로 · HDMI 변 아래)", 0, mid24 - CSI_U, hi24[1] + 1.0),
        ("24 왼쪽 (세로 · HDMI 변 오른쪽)", 90, lo24[0] - 1.0 - PI_H, lo24[1] - 3.5),
        ("24 오른쪽 (가로)", 0, hi24[0] + 1.0, lo24[1] - 1.5),
        ("24 아래 (가로)", 0, mid24 - CSI_U, lo24[1] - 1.0 - PI_H),
    ]
    for label, rot, x0, y0 in checks:
        w, h, cx, cy = csi_point(rot, x0, y0)
        rect = (x0, x0 + w, y0, y0 + h)
        hits = [k[0] for k in kos if overlaps(rect, k[1:])]
        if rect[3] > MODULE_TOP:
            hits.append("하단 모듈 위(버클 · 패킹)를 넘음")
        cand = [p for p in found if p.rot == rot and abs(p.x0 - x0) < 0.26 and abs(p.y0 - y0) < 0.26]
        if hits or not cand:
            named.append((label, "✗ " + (" · ".join(hits) if hits else "자리 없음")))
        else:
            p = cand[0]
            named.append((label, f"✓ 필요 {m.f1(p.need)}cm (여유 {m.f1(SET_CM - p.need)}cm) · 기판 x {m.f1(p.x0)}~"
                                 f"{m.f1(p.x0 + p.w)} · y {m.f1(p.y0)}~{m.f1(p.y0 + p.h)}"))
    return found, named


# ---------- 보이는 범위 ----------
Box = tuple[Vec, Vec]


GPIO_U, GPIO_V = 3.25, 0.35  # 40핀 헤더 가운데: USB-C 쪽 끝에서 3.25cm · HDMI 반대 변에서 0.35cm (추정)
USBC_U = 1.12                # USB-C 단자 가운데: USB-C 쪽 끝에서 1.12cm · HDMI 변 (추정)


def a_other_cables(objs: list[dict], p: Placement) -> list[list[str]]:
    """(A) 자리에서 파이에 붙는 다른 선 길이 — harness.py 경로 규칙 (벽 따라 · 문 피함 · 여유 20%) 그대로."""
    import harness as h   # 같은 경로 규칙을 쓰려고 (순환 import 피함)
    assert p.rot == 0, "가로 · HDMI 변 아래 자리만 계산"
    h.setup(objs)
    runs = {r.key: r for r in h.build_runs(objs)}
    spi, rf = runs["Pi SPI"], runs["Pi SPI"].pts[-1]
    g: Vec = (p.x0 + GPIO_U, p.y0 + p.h - GPIO_V, ZB)
    alts = []
    for y_pass, how in ((DOOR_TOP + 1.0, "바깥문 위"), (YB0 / 2, "바깥문 아래")):
        pts = [g, (h.XR, g[1], ZB), (h.XR, y_pass, ZB), (h.XR, y_pass, rf[2]), (h.XR, rf[1], rf[2]), rf]
        alts.append((m.manhattan(pts), how))
    raw, how = min(alts)
    spi_need = m.ceil_to(raw * (1 + h.SLACK), h.STEP_CM)
    usb: Vec = (p.x0 + p.w, p.y0 + p.h / 2, ZB)                  # USB-A 4개가 있는 짧은 변
    usb_raw = m.manhattan([usb, (h.T0[0], usb[1], ZB), h.T0]) + h.IN_ZONE_CM
    pwr: Vec = (p.x0 + USBC_U, p.y0, ZB)                         # USB-C (HDMI 변)
    pwr_raw = m.manhattan([h.T0, (pwr[0], h.T0[1], ZB), pwr]) + h.IN_ZONE_CM
    ceil = lambda v: m.f1(m.ceil_to(v * (1 + h.SLACK), h.STEP_CM))  # noqa: E731
    return [
        ["카메라 리본 (CSI)", f"30cm 세트로 안 닿음 (지금 경로 {m.f1(m.polyline(current_path(objs)[0]))}cm)",
         f"**{m.f1(p.need)}** ✓ (30cm 세트)", "이 가로 자리 기준 (여유 10%)"],
        ["RFID RC522 SPI (7가닥)", f"{m.f1(spi.need)}", f"**{m.f1(spi_need)}** ({how}로)",
         f"40핀 헤더 {m.fv(g)} → 뒷벽 밖 → 오른벽 밖 · 경로 {m.f1(raw)}cm × 1.2"],
        ["파이 USB → 메가 USB", "제어부 안 (짧음)", f"**{ceil(usb_raw)}**", "USB-A 변 → 뒷벽 밖 → 제어부 + 안 10cm (메가는 23에 그대로)"],
        ["파이 전원 USB-C (W&T 5V 3A)", "제어부 안 (짧음)", f"**{ceil(pwr_raw)}**",
         "제어부 옆 멀티탭 (harness.md 표 4 가정) → 뒷벽 밖 → USB-C"],
    ]


def occluders(objs: list[dict]) -> list[Box]:
    pids = {"M1", "M2", "M3", "M4", "M5", "S1", "S2", "S3", "S4", "S7", "S10", "S16", "15", "17", "20"}
    if m.has(objs, "S1", "AHT20"):   # v4.1 번호: 청정 구역 안 센서
        pids = (pids - {"S3", "S4", "S16"}) | {"S6"}
    out: list[Box] = []
    for o in objs:
        pid = m.part_id(o)
        if pid not in pids:
            continue
        if pid in ("15", "17") and not o["name"].startswith("서보"):
            continue  # 문짝 · 문틀 턱은 제외 (문은 '열림/닫힘'으로 따로)
        if pid == "20" and (o["name"] != "P12 Pro" or o["z"] < -ZH):   # v4.1 팬은 뒷벽 밖이라 가리지 않음
            continue
        out.append(m.aabb(o))
    return out


def seg_hits_box(p: Vec, q: Vec, b: Box) -> bool:
    t0, t1 = 1e-6, 1 - 1e-6
    for i in range(3):
        d = q[i] - p[i]
        lo, hi = b[0][i], b[1][i]
        if abs(d) < 1e-12:
            if p[i] < lo or p[i] > hi:
                return False
            continue
        ta, tb = (lo - p[i]) / d, (hi - p[i]) / d
        if ta > tb:
            ta, tb = tb, ta
        t0, t1 = max(t0, ta), min(t1, tb)
        if t0 > t1:
            return False
    return True


def blocked_by_partition(p: Vec, q: Vec, door_open: bool) -> bool:
    xw = WB
    if (p[0] - xw) * (q[0] - xw) >= 0:
        return False
    t = (xw - p[0]) / (q[0] - p[0])
    y = p[1] + t * (q[1] - p[1])
    z = p[2] + t * (q[2] - p[2])
    if not (0 <= y <= YB1 and -ZH <= z <= ZH):
        return False
    in_door = -DOOR_Z <= z <= DOOR_Z and YB0 <= y <= DOOR_TOP
    return not (door_open and in_door)


@dataclass
class Cam:
    label: str
    pos: Vec
    aim: Vec

    def basis(self) -> tuple[Vec, Vec, Vec]:
        f = m.norm(m.sub(self.aim, self.pos))
        r = m.norm(m.cross(f, (0.0, 1.0, 0.0)))
        u = m.cross(r, f)
        return f, r, u


def in_fov(cam: Cam, basis: tuple[Vec, Vec, Vec], pt: Vec) -> bool:
    f, r, u = basis
    d = m.sub(pt, cam.pos)
    zc = m.dot(d, f)
    if zc <= 0.5:
        return False
    return (abs(math.degrees(math.atan2(m.dot(d, r), zc))) <= HFOV / 2
            and abs(math.degrees(math.atan2(m.dot(d, u), zc))) <= VFOV / 2)


def grid(a0: float, a1: float, step: float) -> list[float]:
    n = int(round((a1 - a0) / step))
    return [a0 + step * (i + 0.5) for i in range(n)]


Target = tuple[Vec, Vec]   # (점, 면의 바깥 방향) · 문 자리는 방향 0 → 카메라 쪽으로 정함
GRAZE_DEG = 80.0           # 면과 80°보다 더 누운 시선은 '안 보임' (가정)


def targets(objs: list[dict], step: float) -> dict[str, list[Target]]:
    eq = [m.aabb(m.one(objs, k, n)) for k, n in (("M1", "노광기"), ("M2", "식각기"), ("M3", "증착기"))
          if m.has(objs, k, n)]   # v4부터 장식 장비 없음 → 바닥만 봄
    covers = [m.aabb(o) for o in objs if m.part_id(o) in ("M1", "M2", "M3", "M5")
              or (m.part_id(o) == "S7" and o["name"] == "받침대")]

    def covered(x: float, z: float) -> bool:
        return any(b[0][0] <= x <= b[1][0] and b[0][2] <= z <= b[1][2] and b[0][1] <= YB0 + 0.3 for b in covers)

    up: Vec = (0.0, 1.0, 0.0)
    t: dict[str, list[Target]] = {}
    yf = YB0 + 0.05
    t["B 바닥"] = [((x, yf, z), up) for x in grid(0, WB, step) for z in grid(-ZH, ZH, step) if not covered(x, z)]
    t["D 바닥"] = [((x, yf, z), up) for x in grid(WB, WT, step) for z in grid(-ZH, ZH, step)]
    eq_pts: list[Target] = []
    for lo, hi in eq:
        eq_pts += [((x, hi[1] + 0.05, z), up) for x in grid(lo[0], hi[0], step) for z in grid(lo[2], hi[2], step)]
        eq_pts += [((x, y, hi[2] + 0.05), (0.0, 0.0, 1.0)) for x in grid(lo[0], hi[0], step)
                   for y in grid(lo[1], hi[1], step)]
    if eq_pts:
        t["B 장비 (윗면 · 앞면)"] = eq_pts
    dy, dz = grid(YB0, DOOR_TOP, step), grid(-DOOR_Z, DOOR_Z, step)
    t["안쪽 문 자리"] = [((WB, y, z), (0.0, 0.0, 0.0)) for y in dy for z in dz]
    t["바깥문 자리 (안에서)"] = [((WT - 0.05, y, z), (-1.0, 0.0, 0.0)) for y in dy for z in dz]
    return t


def coverage(cam: Cam, tg: dict[str, list[Target]], occ: list[Box], door_open: bool) -> dict[str, float]:
    basis = cam.basis()
    occ_use = [b for b in occ if not all(b[0][i] - 0.01 <= cam.pos[i] <= b[1][i] + 0.01 for i in range(3))]
    cos_min = math.cos(math.radians(GRAZE_DEG))
    res: dict[str, float] = {}
    for name, pts in tg.items():
        seen = 0
        for p, n in pts:
            if n == (0.0, 0.0, 0.0):          # 문 자리: 카메라가 있는 쪽을 바라보는 면
                n = (-1.0, 0.0, 0.0) if cam.pos[0] < p[0] else (1.0, 0.0, 0.0)
                q: Vec = (p[0] + 0.05 * n[0], p[1], p[2])
            else:
                q = p
            ray = m.norm(m.sub(cam.pos, q))
            if m.dot(ray, n) < cos_min:
                continue
            if not in_fov(cam, basis, q):
                continue
            if blocked_by_partition(cam.pos, q, door_open):
                continue
            if any(seg_hits_box(cam.pos, q, b) for b in occ_use):
                continue
            seen += 1
        res[name] = 100.0 * seen / len(pts) if pts else 0.0
    return res


# ---------- (C) 30cm로 닿는 카메라 자리 ----------
@dataclass
class CSpot:
    label: str
    pos: Vec      # 렌즈 자리
    conn: Vec     # 리본 단자 (보드 아래 끝)
    raw: float
    folds: int
    bends: int

    @property
    def need(self) -> float:
        return need_len(self.raw, self.folds, self.bends)


def reach_right_wall(yc: float, zc: float) -> CSpot:
    conn: Vec = (WT - 0.6, yc - 1.25, zc)
    pts = [conn, (XR, conn[1], zc), (XR, Q_C[1], zc), (XR, Q_C[1], Q_C[2]), Q_C]
    folds = 1 if abs(conn[1] - Q_C[1]) > 0.5 and abs(zc - Q_C[2]) > 0.5 else 0
    return CSpot(f"D 오른벽 안 (y {m.f1(yc)} · z {m.f1(zc)})", (WT - 0.9, yc, zc), conn, m.manhattan(pts), folds, 4)


def reach_back_wall(x: float, yc: float) -> CSpot:
    conn: Vec = (x, yc - 1.25, -ZH + 0.4)
    pts = [conn, (x, conn[1], ZB), (Q_C[0], conn[1], ZB), (Q_C[0], Q_C[1], ZB), Q_C]
    folds = 1 if abs(x - Q_C[0]) > 0.5 and abs(conn[1] - Q_C[1]) > 0.5 else 0
    zone = "B" if x < WB else "D"
    return CSpot(f"{zone} 뒷벽 안 (x {m.f1(x)} · y {m.f1(yc)})", (x, yc, -ZH + 0.7), conn, m.manhattan(pts), folds, 4)


# D 오른벽 카메라 깊이 3곳: 뒷벽 + 1.5 · 뒷벽 + 4 (문 경첩에 닿으면 가운데) · 문짝 뒤 끝 − 1.33
# (v3.5: z -11.5 · -9 · -6.8 · v3.6: -8.5 · -7.4 · -6.3)
RW_Z: tuple[float, ...] = (-8.5, -7.4, -6.3)


def grills_on(objs: list[dict]) -> bool:
    return m.has(objs, "19", "배기 그릴")


def option_c(objs: list[dict]) -> tuple[list[CSpot], CSpot, CSpot]:
    global RW_Z
    z_first, z_last = -ZH + 1.5, round(DOOR_Z0 - 1.33, 1)
    z_mid = -ZH + 4.0 if -ZH + 4.0 < z_last else round((z_first + z_last) / 2, 1)
    RW_Z = (z_first, z_mid, z_last)
    if m.has(objs, "20", "노즐 구멍"):          # v4.1: 팬 상자가 뒷벽 밖에 붙은 자리와 구멍 25개를 피함
        bs = [m.aabb(o) for o in m.by_part(objs, "20") if o["name"].startswith("상자 ")]
        fan_lo, fan_hi = (tuple(min(b[0][i] for b in bs) for i in range(3)), tuple(max(b[1][i] for b in bs) for i in range(3)))
    else:
        fan_lo, fan_hi = m.aabb(m.one(objs, "20", "P12 Pro"))
    grills = [m.aabb(o) for o in m.by_part(objs, "19") if o["name"].startswith("배기 그릴")]   # v4.1: 바깥벽 아래 배기 그릴
    feas: list[CSpot] = []
    yis = range(int((YB0 + 1.5) * 2), int((YB1 - 1.5) * 2) + 1)   # 보드 가운데 y: 바닥 + 1.5 ~ 모듈 위 − 1.5
    xis_d = range(int((WB + 0.5) * 2), int((WT - 0.5) * 2) + 1)   # D 뒷벽
    for yi in yis:
        yc = yi * 0.5
        for zc in RW_Z:                          # 문 경첩 · D29 서보 뒤쪽
            if any(g[0][1] - 1.3 <= yc <= g[1][1] + 1.3 and g[0][2] - 1.3 <= zc <= g[1][2] + 1.3 for g in grills):
                continue
            s = reach_right_wall(yc, zc)
            if s.need <= SET_CM:
                feas.append(s)
        for xi in xis_d:
            x = xi * 0.5
            on_fan = (fan_lo[0] - 1.3 <= x <= fan_hi[0] + 1.3) and (fan_lo[1] - 1.3 <= yc <= fan_hi[1] + 1.3)
            if on_fan:
                continue
            s = reach_back_wall(x, yc)
            if s.need <= SET_CM:
                feas.append(s)
    best_b = min((reach_back_wall(xi * 0.5, yi * 0.5) for xi in range(1, int(WB * 2)) for yi in yis),
                 key=lambda s: s.need)
    best_d_back = min((reach_back_wall(xi * 0.5, yi * 0.5) for xi in xis_d for yi in yis
                       if not ((fan_lo[0] - 1.3 <= xi * 0.5 <= fan_hi[0] + 1.3)
                               and (fan_lo[1] - 1.3 <= yi * 0.5 <= fan_hi[1] + 1.3))), key=lambda s: s.need)
    return feas, best_b, best_d_back


def best_aim(spot_pos: Vec, label: str, tg_coarse: dict[str, list[Target]], occ: list[Box]) -> Cam:
    best: tuple[float, Cam] | None = None
    for ax in (WB + 1.0, WB + 4.0, WB + 7.0):
        for ay in (YB0, YB0 + 4.0, YB0 + 8.0):
            for az in (-2.0, 3.0, 8.0):
                cam = Cam(label, spot_pos, (ax, ay, az))
                cv = coverage(cam, tg_coarse, occ, door_open=False)
                score = cv["D 바닥"] + cv["안쪽 문 자리"] + cv["바깥문 자리 (안에서)"]
                if best is None or score > best[0]:
                    best = (score, cam)
    assert best is not None
    return best[1]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--design", type=Path, default=m.DESIGN_LATEST)
    a = ap.parse_args()
    objs = m.load(a.design)
    setup(objs)
    pts, segs = current_path(objs)
    print(f"<!-- camera_ribbon.py · {a.design.name} -->\n")

    # 1. 지금 경로
    print("### 1 · 지금 경로 (3D 25번 구간 5개)\n" if segs else "### 1 · 지금 경로 (구간 5개 · 3D에는 안 그림)\n")
    rows = []
    names = ["카메라 단자 → 뒷벽 안 모서리 (아래로 비스듬히)", "뒷벽 안을 따라 관통부 24까지", "24 통과 (벽 두께 자리)",
             "뒷벽 밖을 따라 제어부 위까지", "제어부(23) 윗면까지 내려감"]
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        rows.append([i + 1, names[i] if i < len(names) else "", m.fv(p), m.fv(q), m.f1(m.dist(p, q))])
    total = m.polyline(pts)
    rows.append(["합", "", "", "", f"**{m.f1(total)}**"])
    print(m.md_table(["구간", "설명", "시작", "끝", "길이 (cm)"], rows) + "\n")
    print(f"- 구간 길이 합 {m.f1(total)}cm{f" (3D 라벨 '직선 약 {round(total)}cm'와 같음)" if segs else ""} · 축 방향만 쓰면 "
          f"{m.f1(m.manhattan(pts))}cm (첫 구간을 꺾으면)\n")

    # 2. (B) 긴 리본
    in_zone = m.manhattan([pts[-1], Q_B])
    on_shelf = m.has(objs, "23", "라즈베리파이 4 (관제)")
    b10 = need_len(total + in_zone, 2, 4, 0.10)
    b20 = need_len(total + in_zone, 2, 4, 0.20)
    print("### 2 · (B) 긴 리본 — 필요한 길이\n")
    print(m.md_table(["항목", "cm", "근거"], [
        ["3D 경로", m.f1(total), "표 1"],
        ["제어부 안 (윗면 → 위층 파이 4 단자)" if on_shelf else "제어부 안 (윗면 → 바닥에 눕힌 파이 단자)", m.f1(in_zone), f"단자 {m.fv(Q_B)} (가정)"],
        ["면 안 꺾기 2번", m.f1(2 * FOLD_CM), "뒷벽 안 모서리 · 제어부 위 모서리 (폭 1.6cm씩 · 추정)"],
        ["면 밖 굽힘 4번", m.f1(4 * BEND_CM), "벽 들어감 · 나옴 · 카메라 · 파이 단자 (0.5cm씩 · 추정)"],
        ["합 (여유 전)", m.f1(total + in_zone + 2 * FOLD_CM + 4 * BEND_CM), ""],
        ["여유 10% / 20%", f"**{m.f1(b10)} / {m.f1(b20)}**", "→ 판매 길이 중 그다음 길이 (확인 필요)"],
    ]) + "\n")

    # 3. (A)
    found, named = option_a(objs)
    print("### 3 · (A) 파이를 B 뒷벽 밖 · 관통부 24 바로 옆에\n")
    print(f"- 하단 모듈 뒷벽 밖 (x 0~{m.f1(WT)} · y 0~{m.f1(MODULE_TOP)}) 0.5cm 간격 · 4방향으로 기판을 놓아 보고 피할 곳과 겹치지 않는 자리 "
          f"{len(found)}개 중 리본이 짧은 순\n")
    rows = []
    rot_name = {0: "가로 · HDMI 변 아래", 180: "가로 · HDMI 변 위", 90: "세로 · HDMI 변 오른쪽", 270: "세로 · HDMI 변 왼쪽"}
    for p in found[:5]:
        rows.append([rot_name[p.rot], f"x {m.f1(p.x0)}~{m.f1(p.x0 + p.w)} · y {m.f1(p.y0)}~{m.f1(p.y0 + p.h)}",
                     m.fv(p.conn), m.fv(p.cross), m.f1(p.raw), f"{p.folds} · {p.bends}", f"**{m.f1(p.need)}**",
                     m.f1(SET_CM - p.need)])
    print(m.md_table(["방향", "기판 자리 (뒷벽 밖에서 본 x · y)", "CSI 단자", "24 통과점", "길이", "꺾기 · 굽힘",
                      "필요 (여유 10%)", "30cm 남음"], rows) + "\n")
    print(m.md_table(["손으로 고른 자리", "결과"], named) + "\n")
    print("- 피할 곳: " + " · ".join(k[0] for k in keepouts(objs)) + "\n")
    a0 = next(p for p in found if p.rot == 0)
    print(f"#### (A)로 길이가 바뀌는 다른 선 · 가로(HDMI 변 아래) 자리 중 가장 짧은 곳 (x {m.f1(a0.x0)}~{m.f1(a0.x0 + a0.w)} · "
          f"y {m.f1(a0.y0)}~{m.f1(a0.y0 + a0.h)}) 기준\n")
    print(m.md_table(["선", "파이가 제어부 23에 (지금)", "(A) 파이가 B 뒷벽 밖에", "근거"], a_other_cables(objs, a0)) + "\n")

    # 4. (C)
    feas, best_b, best_d_back = option_c(objs)
    print("### 4 · (C) 제어부 파이에서 30cm로 닿는 카메라 자리\n")
    print(f"- 파이 CSI 단자를 제어부의 상자 쪽 모서리 {m.fv(Q_C)}에 둔다고 가정 (가장 가까운 경우)")
    print(f"- B 안에서 가장 가까운 자리: {best_b.label} → 필요 {m.f1(best_b.need)}cm → ✗ 30cm 넘음")
    print(f"- D 뒷벽 ({"에어샤워 팬 상자" if m.has(objs, "20", "노즐 구멍") else "에어샤워 팬"} 자리 제외)에서 가장 가까운 자리: {best_d_back.label} → 필요 {m.f1(best_d_back.need)}cm"
          + (" → ✗" if best_d_back.need > SET_CM else " → ✓"))
    rw = [s for s in feas if s.label.startswith("D 오른벽")]
    if rw:
        ys = sorted({s.pos[1] for s in rw})
        print(f"- ✓ 닿는 곳: D 오른벽 안 · 뒤쪽 (z {m.f1(RW_Z[0])} ~ {m.f1(RW_Z[-1])}) · 보드 가운데 높이 y {m.f1(ys[0])} ~ "
              f"{m.f1(ys[-1])} (D 바닥 {m.f1(YB0)}에서 {m.f1(ys[0] - YB0)} ~ {m.f1(ys[-1] - YB0)}cm 위) · {len(rw)}곳\n")

    # 5. 보이는 범위
    occ = occluders(objs)
    tg = targets(objs, 1.0)
    tg_coarse = targets(objs, 2.0)
    cams: list[tuple[str, Cam, bool]] = []
    cam22 = m.one(objs, "22", "카메라 보드")
    pos22: Vec = (cam22["x"] + 0.3, cam22["y"], cam22["z"])  # 렌즈 = 보드 앞 (gen_design의 22번 카메라 보드)
    cams.append(("지금 22 · (A) · (B)", Cam("22", pos22, (WB, YB0 + 7.0, 2.0)), True))
    # (C) 후보: 30cm로 닿는 D 오른벽 자리 중 높이 · 깊이를 나눠 평가 → 점수(D 바닥 + 안쪽 문 + 바깥문) 높은 2곳
    scored: list[tuple[float, CSpot, Cam]] = []
    for s in rw:
        if s.pos[1] - YB0 not in (2.0, 5.0, 8.0, 11.0, 14.0, 15.5):
            continue
        cam = best_aim(s.pos, s.label, tg_coarse, occ)
        cv = coverage(cam, tg_coarse, occ, door_open=False)
        scored.append((cv["D 바닥"] + cv["안쪽 문 자리"] + cv["바깥문 자리 (안에서)"], s, cam))
    scored.sort(key=lambda t: t[0], reverse=True)
    picked: list[CSpot] = []
    for i, (_score, s, cam) in enumerate(scored[:2]):
        cams.append((f"C{i + 1} · {s.label} · 필요 {m.f1(s.need)}cm", cam, False))
        picked.append(s)
    worst = scored[-1] if scored else None
    if worst is not None:
        cams.append((f"참고 · {worst[1].label} · 필요 {m.f1(worst[1].need)}cm ({"" if grills_on(objs) else "팬 옆 · "}점수 가장 낮음)", worst[2], False))
    print("### 5 · 보이는 범위 (화각 53.5° × 41.4° · 추정 · 모듈 렌즈 확인 필요)\n")
    head = ["카메라", "렌즈 자리", "겨냥점"]
    keys = list(tg.keys())
    rows = []
    results: list[tuple[str, dict[str, float], dict[str, float]]] = []
    for label, cam, in_b in cams:
        closed = coverage(cam, tg, occ, door_open=False)
        opened = coverage(cam, tg, occ, door_open=True)
        results.append((label, closed, opened))
        row = [label, m.fv(cam.pos), m.fv(cam.aim)]
        for k in keys:
            other_side = (in_b and k in ("D 바닥", "바깥문 자리 (안에서)")) or (not in_b and k.startswith("B "))
            if other_side:
                row.append(f"{m.f1(closed[k])} / 열림 {m.f1(opened[k])}")
            else:
                row.append(m.f1(closed[k]))
        rows.append(row)
    print(m.md_table(head + [k + " %" for k in keys], rows) + "\n")
    print("- 숫자 = 그 면을 1cm 간격 점으로 나눠 화각 안 · 가리는 물체 없이 · 면과 80°보다 누운 시선이 아닌 점의 비율 (%) · "
          "다른 구역은 '안쪽 문 닫힘 / 열림' (열림 = 문 구멍이 비었다고 가정 · 문짝은 무시)\n")

    # 6. 비교 요약
    best_a = found[0] if found else None
    cur = results[0]

    def eq_txt(d: dict[str, float]) -> str:
        return f" · 장비 {m.f1(d['B 장비 (윗면 · 앞면)'])}" if "B 장비 (윗면 · 앞면)" in d else ""

    def seen(r: tuple[str, dict[str, float], dict[str, float]], in_b: bool) -> str:
        _, c, o = r
        if in_b:
            return (f"B 바닥 {m.f1(c['B 바닥'])}{eq_txt(c)} · 안쪽 문 {m.f1(c['안쪽 문 자리'])} · "
                    f"D 바닥 (문 열림) {m.f1(o['D 바닥'])}")
        return (f"D 바닥 {m.f1(c['D 바닥'])} · 안쪽 문 {m.f1(c['안쪽 문 자리'])} · 바깥문 {m.f1(c['바깥문 자리 (안에서)'])} · "
                f"B 바닥 (문 열림) {m.f1(o['B 바닥'])}{eq_txt(o)}")

    print("### 6 · 비교 숫자\n")
    table6 = [
        ["(A) 파이를 24 옆으로", f"{m.f1(best_a.need)} (가장 짧은 자리)" if best_a else "—",
         "✓" if best_a and best_a.need <= SET_CM else "✗", "22 그대로", seen(cur, True)],
        ["(B) 긴 리본", f"{m.f1(b10)} ~ {m.f1(b20)}", "✗", "22 그대로", seen(cur, True)],
    ]
    for i, (spot, res) in enumerate(zip(picked, results[1:3])):
        table6.append([f"(C) C{i + 1} · {spot.label}", m.f1(spot.need), "✓" if spot.need <= SET_CM else "✗",
                       "D 오른벽 안 (에어샤워실)", seen(res, False)])
    print(m.md_table(["안", "리본 필요 (계산값 · 여유 10%)", "세트 30cm", "카메라 자리", "보이는 것 (%)"], table6))


if __name__ == "__main__":
    main()
