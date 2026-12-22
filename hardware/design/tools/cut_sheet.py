#!/usr/bin/env python3
"""우드락 재단표 초안 — 3D 구역 치수로 벽 · 바닥 · 칸막이 · 문 판을 뽑고 장수를 어림해요.

목적: 노션 작업 #11 · 우드락 구성(G3) 전에 자를 판 목록을 미리 만들기 → parts/integration/cut-sheet.md
초안 · 우드락 실측 뒤 수정 (결정 25: 치수 · 두께는 만들면서 실측)
기준 (가정)
  - 3D 구역 치수 = 안쪽(공기 공간) 치수 · 판 두께 t는 바깥으로 붙임 (부품이 들어갈 공간을 지킴)
  - 맞댐: 바닥판이 맨 아래 → 옆판(왼 · 오른 · 칸막이)이 그 위에 서고 → 앞뒤판이 옆판 끝을 덮음 → 천장판은 맨 위
  - 하단 · 중단 · 상단 모듈은 따로 상자 (모듈 사이 패킹 · 버클) · 바깥 크기를 셋 다 같게 맞춤
  - 안쪽 가로판(B 바닥 · D 천장 · 팬 판 · A 오른쪽 바닥)은 옆판 사이에 끼움 → 그 두께만큼 벽이 높아짐
  - 빼는 판(팬 판)은 3D처럼 사방 0.2cm 틈 (안쪽 치수 − 0.4)
  - 우드락 한 장 90 × 60cm (확인 필요 · 판매 규격 600×900mm) · 자를 때 판마다 0.3cm 여유 (가정)
실행: python3 hardware/design/tools/cut_sheet.py [--board 90 60] [--design 파일]
담당: 박지원 (integration) · 2026-12-16 · v3.6 (12/21): 뚫을 곳 · 띠 · 참고 치수를 설계 JSON에서 읽음 · 기본 설계 design_v3.8.json · 표준 라이브러리만
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import model as m
from model import Vec

THICK = (0.5, 1.0)   # 우드락 5T · 10T (확인 필요)
CUT_MARGIN = 0.3     # 판마다 자르기 여유 (가정)
GAP = 0.4            # 빼는 판 틈 합 (3D: 안쪽 치수 − 0.4)


@dataclass
class Dims:
    wb: float    # B 폭
    wd: float    # D 폭
    dep: float   # 깊이
    hc: float    # C 높이
    hb: float    # B 높이
    hhepa: float
    hdist: float
    hfan: float
    ha: float


def dims(objs: list[dict]) -> Dims:
    a, dist = m.zone(objs, "A 상류 챔버"), m.zone(objs, "분배 공간")
    b, c, d = m.zone(objs, "B 청정 구역"), m.zone(objs, "C 하부 리턴"), m.zone(objs, "D 에어샤워실")
    lo_b, hi_b = m.aabb(b)
    lo_dist, hi_dist = m.aabb(dist)
    lo_a, _ = m.aabb(a)
    return Dims(b["sx"], d["sx"], b["sz"], c["sy"], b["sy"], lo_dist[1] - hi_b[1], dist["sy"],
                lo_a[1] - hi_dist[1], a["sy"])


F = Callable[[float], float]


@dataclass
class Panel:
    no: str
    name: str
    module: str
    part: str
    qty: int
    w: F
    h: F
    holes: str
    note: str = ""
    front: bool = False    # 설계상 정면 아크릴 (2차)
    ref: bool = False      # 다른 파트 부품 (참고)
    ply: int = 1           # 1cm로 만들 겹 수 (5T일 때만 겹침 · 10T는 1장)


def _box(objs: list[dict], pid: str, name: str | None = None) -> tuple[Vec, Vec]:
    return m.aabb(m.one(objs, pid, name))


def _r(lo: float, hi: float) -> str:
    return f"{m.f1(lo)}~{m.f1(hi)}"


def _door(objs: list[dict], pid: str) -> tuple[float, float, float, float]:
    """벽 문 (15 · 17): 폭 w · 높이 h · 경첩 z0 · 바닥 y0 — 위 문틀 턱(폭 = 문 폭)에서 읽음."""
    d = m.one(objs, pid, "문")
    top = m.one(objs, pid, "문틀 턱 (위)")
    w, h = top["sz"], d["sy"]
    return w, h, top["z"] - w / 2, d["y"] - h / 2


def panels(dm: Dims, objs: list[dict]) -> list[Panel]:
    """판 목록 · 뚫을 곳은 설계 JSON에서 읽음 (v3.6부터 · 💡 P-* 관통 자리는 배선 계산(harness.py) 가정값)."""
    W_out: F = lambda t: dm.wb + dm.wd + 3 * t   # noqa: E731  왼 + 칸막이 + 오른
    D_out: F = lambda t: dm.dep + 2 * t           # noqa: E731
    H_low: F = lambda t: dm.hc + t + dm.hb        # noqa: E731  C + B 바닥 + B
    H_mid: F = lambda t: dm.hhepa + dm.hdist + t + dm.hfan  # noqa: E731  HEPA + 분배 + 팬 판 + 팬
    H_top: F = lambda t: dm.ha + t                # noqa: E731  A + 오른쪽 바닥
    k = lambda v: (lambda t: v)                   # noqa: E731  두께와 상관없음
    dep: F = k(dm.dep)
    wt = dm.wb + dm.wd
    P = Panel
    # 설계에서 읽는 값
    # v3.7부터 먼지 받이 서랍 · 바닥 타공 없음 · 재순환 주름관 안지름 7 · D 바깥벽 배기구 (v3.5 · v3.6 JSON도 그대로 계산됨)
    if m.has(objs, "19", "먼지 받이 서랍"):
        dl, dh = _box(objs, "19", "먼지 받이 서랍")
        l1_hole = (f"먼지 받이 서랍 구멍 약 {m.f1(dh[0] - dl[0])} × 2 "
                   f"(D 아래 · x {_r(dl[0], dh[0])} · y {_r(dl[1], dh[1])})")
    else:
        l1_hole = "—"
    gl, gh = _box(objs, "24")
    sdp = m.center(m.one(objs, "S9", "포트 → 청정"))
    duct_lo = m.one(objs, "2", "관 아래")
    duct_hi = m.one(objs, "2", "관 위") if m.has(objs, "2", "관 위") else duct_lo
    wi, hi_, zi, yi = _door(objs, "15")
    wo, ho, zo, yo = _door(objs, "17")
    axis = [o for o in m.by_part(objs, "16") if o["name"].startswith("축 ")]
    f1o = m.one(objs, "16", "플랩 1")
    if axis:   # v4부터: 치우친 축 · 문틀을 바닥 밑에 매닮 · 구멍 = 문틀 왼 · 오른 안쪽 × 앞 · 뒤 안쪽
        nfl = len(axis)
        parts16 = []
        for i in range(1, nfl + 1):
            le, ri = m.one(objs, "16", f"문틀 {i} 왼쪽"), m.one(objs, "16", f"문틀 {i} 오른쪽")
            hx0, hx1, hzc, hzl = le["x"] + le["sx"] / 2, ri["x"] - ri["sx"] / 2, le["z"], le["sz"]
            parts16.append(f"{i}번 x {_r(hx0, hx1)} · z {_r(hzc - hzl / 2, hzc + hzl / 2)}")
        flap_hole = f"리턴 플랩 구멍 {m.f1(hx1 - hx0)} × {m.f1(hzl)} ×{nfl} ({' / '.join(parts16)})"
        flap_note = "💡 한 장으로 자르고 구멍 3개 · 밑면에 문틀 · 스토퍼 · SG90 (return-flap.md)"
        flap_w, flap_h = f1o["sx"], f1o["sz"]
    else:
        lips = [o for o in m.by_part(objs, "16") if o["name"].startswith("문틀 턱")]
        flaps = " · ".join(_r(o["x"] - 4.6, o["x"] + 0.4) for o in lips)
        fz, fs, nfl = lips[0]["z"], f1o["sx"], len(lips)
        flap_hole = f"리턴 플랩 구멍 {m.f1(fs)} × {m.f1(fs)} ×{nfl} (x {flaps} · z {_r(fz - fs / 2, fz + fs / 2)})"
        flap_note, flap_w, flap_h = "", fs, fs
    holes = [o for o in m.by_part(objs, "21") if o["name"].startswith("구멍")]
    if holes:
        hx = sorted({o["x"] for o in holes}); hz = sorted({o["z"] for o in holes})
        l8 = ("C · D 먼지 받이 아래", f"타공 Ø1.2 ×{len(holes)} (C 아래 · x {_r(hx[0], hx[-1])} · z {_r(hz[0], hz[-1])})",
              "3D는 타공판을 따로 끼움 → 바닥판에 바로 뚫는다고 가정")
    else:
        l8 = ("C · D 아래", "—", "구멍 없음 (v3.7)")
    vent = ""
    if m.has(objs, "19", "배기구"):
        vl, vh = _box(objs, "19", "배기구")
        vent = f" · 💡 배기구 {m.f1(vh[2] - vl[2])} × {m.f1(vh[1] - vl[1])} (z {_r(vl[2], vh[2])} · y {_r(vl[1], vh[1])} · 안쪽 부직포)"
    grills = [o for o in m.by_part(objs, "19") if o["name"].startswith("배기 그릴")]
    if grills:   # v4.1부터: 바깥문 양옆 벽 아래 그릴 2개 (바닥 밑 배기구는 없앰)
        vent = " · 💡 배기 그릴 " + " / ".join(
            f"{m.f1(o['sz'])} × {m.f1(o['sy'])} (z {_r(o['z'] - o['sz'] / 2, o['z'] + o['sz'] / 2)} · y {_r(o['y'] - o['sy'] / 2, o['y'] + o['sy'] / 2)})" for o in grills) + " · 바깥에 부직포"
    if m.has(objs, "2", "벽 구멍 Ø7"):
        h_lo, h_hi = m.one(objs, "2", "벽 구멍 Ø7"), m.one(objs, "2", "벽 구멍 14")
        duct_l3 = (f"재순환 주름관 구멍 Ø{m.f1(h_lo['sx'])} (C · 가운데 y {m.f1(h_lo['y'])} · z {m.f1(h_lo['z'])} · 관은 바깥에서 맞댐)")
        duct_t3 = (f"💡 재순환 납작 구멍 {m.f1(h_hi['sz'])} × {m.f1(h_hi['sy'])} (z {_r(h_hi['z'] - h_hi['sz'] / 2, h_hi['z'] + h_hi['sz'] / 2)} · "
                   f"y {_r(h_hi['y'] - h_hi['sy'] / 2, h_hi['y'] + h_hi['sy'] / 2)} · 판 위 가장자리에서 따냄 · 바깥에 변환 상자)")
    else:
        duct_l3 = f"재순환 주름관 Ø5 (C · y {m.f1(duct_lo['y'])} · z {m.f1(duct_lo['z'])} · 보류)"
        duct_t3 = f"재순환 주름관 Ø5 (y {m.f1(duct_hi['y'])} · z {m.f1(duct_hi['z'])} · 보류)"
    fans = [o for o in m.by_part(objs, "12") if o["name"].startswith("날개")]
    fan_d = fans[0]["sx"]
    pf_lo, pf_hi = _box(objs, "3", "서랍 틀 앞")
    dr_lo, dr_hi = _box(objs, "5", "앞판")
    hose = m.one(objs, "11", "급수 호스 1")
    k4 = m.one(objs, "4", "펠티어"); k7 = m.one(objs, "7", "펠티어")
    sp = m.one(objs, "4", "스펀지")
    if m.has(objs, "4", "벽 구멍"):   # v3.8부터: 키트 JK-A-CH1 · 알루미늄 덧판 없음 · ㄴ자 앵글 (💡) · v4부터 벽은 우드락 2겹
        w4, w7 = m.one(objs, "4", "벽 구멍"), m.one(objs, "7", "벽 구멍")
        kit_t4 = (f"💡 제습 키트 구멍 약 {m.f1(w4['sy'])} × {m.f1(w4['sz'])} (y {m.f1(k4['y'])} · z {m.f1(k4['z'])}) · "
                  f"💡 재가열 키트 구멍 약 {m.f1(w7['sy'])} × {m.f1(w7['sz'])} (y {m.f1(k7['y'])} · z {m.f1(k7['z'])}) · "
                  f"실물 키트를 재고 뚫음 (스펀지 바깥 약 {m.f1(sp['sy'])} × {m.f1(sp['sz'])} · 사진 비율 추정) · ㄴ자 앵글 볼트 구멍 · 💡 P-K4 · P-K7 선 구멍")
        kit_note = ("💡 5T는 2겹 (합 1cm · 10T는 1장) · 키트 구멍마다 위아래 알루미늄 ㄴ자 앵글 + 넓은 와셔" if m.has(objs, "9", "다리판")
                    else "💡 투명 아크릴 5T (우드락 아님) · 키트 구멍마다 위아래 알루미늄 ㄴ자 앵글")
    else:
        a4 = m.one(objs, "4", "알루미늄"); a7 = m.one(objs, "7", "알루미늄")
        kit_t4 = (f"제습 키트 구멍 약 {m.f1(sp['sy'])} × {m.f1(sp['sz'])} (y {m.f1(k4['y'])} · z {m.f1(k4['z'])} · 덧판 {m.f1(a4['sy'])} × {m.f1(a4['sz'])}가 덮음) · "
                  f"재가열 키트 구멍 약 {m.f1(sp['sy'])} × {m.f1(sp['sz'])} (y {m.f1(k7['y'])} · z {m.f1(k7['z'])} · 덧판 {m.f1(a7['sy'])} × {m.f1(a7['sz'])}) · "
                  "💡 P-K4 · P-K7 선 구멍")
        kit_note = "설계: 오른쪽 아크릴 · 키트 구멍 = 키트 스펀지 크기 (확인 필요)"
    il, ih = _box(objs, "1", "외기 필터")
    cas = m.one(objs, "1", "카세트 틀 앞")
    intake = ""   # v4부터: 에어샤워 팬 바로 뒤 흡입구
    if m.has(objs, "20", "흡입구"):
        ho20 = m.one(objs, "20", "흡입구")
        intake = f" · 에어샤워 팬 흡입구 Ø{m.f1(ho20['sx'])} (x {m.f1(ho20['x'])} · y {m.f1(ho20['y'])} · 바깥면에 부직포)"
    noz = [o for o in m.by_part(objs, "20") if o["name"].startswith("노즐 구멍")]
    if noz:   # v4.1부터: 팬은 뒷벽 밖 상자 · 뒷벽은 구멍 벽
        nx, ny = sorted({o["x"] for o in noz}), sorted({o["y"] for o in noz})
        intake = (f" · 에어샤워 노즐 구멍 Ø{m.f1(noz[0]['sx'])} ×{len(noz)} (x {_r(nx[0], nx[-1])} 간격 {m.f1(nx[1] - nx[0])} · "
                  f"y {_r(ny[0], ny[-1])} 간격 {m.f1(ny[1] - ny[0])})")
    return [
        # ---------- 하단 (C · B · D · D 바닥 아래) ----------
        P("L1", "하단 앞판", "하단", "B · D 정면", 1, W_out, H_low,
          l1_hole,
          "설계: 정면 아크릴", front=True),
        P("L2", "하단 뒤판", "하단", "B · D 뒷벽", 1, W_out, H_low,
          f"관통부 24 · {m.f1(gh[0] - gl[0])} × {m.f1(gh[1] - gl[1])} (x {_r(gl[0], gh[0])} · y {_r(gl[1], gh[1])}) · "
          f"SDP810 포트 Ø약 0.5 (x {m.f1(sdp[0])} · y {m.f1(sdp[1])}) · 💡 P-D · P-C (배선 계산에서 다시 정함){intake}"),
        P("L3", "하단 왼판", "하단", "B · C 왼벽", 1, dep, H_low,
          duct_l3),
        P("L4", "하단 오른판", "하단", "D 바깥벽", 1, dep, H_low,
          f"바깥문 {m.f1(wo)} × {m.f1(ho)} (z {_r(zo, zo + wo)} · y {_r(yo, yo + ho)}){vent}"),
        P("L5", "칸막이 B · D 사이", "하단", "15 안쪽 자동문 벽", 1, dep, H_low,
          f"안쪽 자동문 {m.f1(wi)} × {m.f1(hi_)} (z {_r(zi, zi + wi)} · y {_r(yi, yi + hi_)})"),
        P("L6", "B 바닥 (B · C 사이)", "하단", "B · 16 리턴 플랩", 1, k(dm.wb), dep,
          flap_hole, flap_note),
        P("L7", "D 천장", "하단", "D 위", 1, k(dm.wd), dep, "—", "BH1750(선택) 아래에 붙음" if m.has(objs, "S16", "") else ""),
        P("L8", "하단 바닥판", "하단", l8[0], 1, W_out, D_out, l8[1], l8[2]),
        # ---------- 중단 (HEPA · 분배 · 팬) ----------
        P("M1", "중단 앞판", "중단", "분배 정면", 1, W_out, H_mid, "—", "설계: 정면 아크릴", front=True),
        P("M2", "중단 뒤판", "중단", "분배 뒷벽", 1, W_out, H_mid, "💡 P-M 팬 선 (팬 판 위 · 배선 계산에서 다시 정함)"),
        P("M3", "중단 왼판", "중단", "", 1, dep, H_mid, "—"),
        P("M4", "중단 오른판", "중단", "", 1, dep, H_mid, "—"),
        P("M5", f"중단 칸막이 (x {m.f1(dm.wb)})", "중단", "분배 오른쪽 막음", 1, dep, H_mid, "—",
          f"3D에 x {m.f1(dm.wb)}~{m.f1(wt)} 중단 구역 없음 → 막힌 빈 공간으로 가정 (확인 필요)"),
        P("M6", "팬 판", "중단", "12 팬 판", 1, k(dm.wb - GAP), k(dm.dep - GAP),
          f"팬 구멍 Ø{m.f1(fan_d)} ×{len(fans)} (x {' · '.join(m.f1(o['x']) for o in fans)} · z {m.f1(fans[0]['z'])}) · 팬 나사 구멍 (확인 필요)",
          "설계: 포맥스 5T · 빼는 판"),
        # ---------- 상단 (A 상류 챔버) ----------
        P("T1", "상단 앞판", "상단", "A 정면", 1, W_out, H_top,
          f"프리필터 서랍 구멍 {m.f1(pf_hi[0] - pf_lo[0])} × 2 (y {_r(pf_lo[1], pf_hi[1])}) · "
          f"막이판 서랍 구멍 약 {m.f1(dr_hi[0] - dr_lo[0])} × {m.f1(dr_hi[1] - dr_lo[1])} (x {_r(dr_lo[0], dr_hi[0])} · y {_r(dr_lo[1], dr_hi[1])} · 확인 필요)",
          "설계: 정면 아크릴", front=True),
        P("T2", "상단 뒤판", "상단", "A 뒷벽", 1, W_out, H_top, "💡 P-A (가습실 뒤 · 배선 계산에서 다시 정함)"),
        P("T3", "상단 왼판", "상단", "A 왼벽", 1, dep, H_top,
          f"급수 호스 Ø0.6 (y {m.f1(hose['y'])} · z {m.f1(hose['z'])}) · {duct_t3}"),
        P("T4", "상단 오른판", "상단", "4 · 7 키트 벽", 1, dep, H_top,
          kit_t4, kit_note, ply=2 if m.has(objs, "9", "다리판") else 1),
        P("T5", "상단 천장", "상단", "1 외기 흡입구", 1, W_out, D_out,
          f"외기 흡입구 {m.f1(ih[0] - il[0])} × {m.f1(ih[2] - il[2])} (x {_r(il[0], ih[0])} · z {_r(il[2], ih[2])} · 카세트 {m.f1(cas['sx'])} × {m.f1(cas['sx'])})"),
        P("T6", f"A 오른쪽 바닥 (x {m.f1(dm.wb)}~{m.f1(wt)})", "상단", "중단 빈 공간 위", 1, k(dm.wd), dep, "—",
          "팬 판 옆을 막는 판 (가정 · 받침 기둥 2개가 섬)"),
        # ---------- 문 ----------
        P("G1", "안쪽 자동문", "문", "15 · 서보 D28", 1, k(wi), k(hi_), "서보 혼 자리 (실측)"),
        P("G2", "바깥문", "문", "17 · 서보 D29", 1, k(wo), k(ho), "서보 혼 자리 (실측)", "서보가 문을 직접 여닫음 (12/16)"),
        P("G3", "가습실 문", "문", "8 · 서보 D30", 1, k(12.0), k(10.0), "—", "🌡 온습도 파트 (참고)", ref=True),
        P("G4", "외기 문", "문", "1 · 서보 D26", 1, k(12.0), k(12.0), "—", "🌬 공기 파트 (참고)", ref=True),
        P("G5", "리턴 플랩", "문", "16 · 서보 D27 · D38 · D39", nfl, k(flap_w), k(flap_h), "축 홈 Ø3mm (가운데에서 3mm)" if axis else "—", "🌬 공기 파트 (참고)", ref=True),
    ]


@dataclass
class Strip:
    name: str
    part: str
    qty: int
    w: float
    h: float
    note: str = ""
    ply: int = 1           # 5T일 때 겹 수 (10T는 1장)


def strips(dm: Dims, objs: list[dict]) -> list[Strip]:
    wi, hi_, _, _ = _door(objs, "15")
    gx = [o for o in m.by_part(objs, "19") if o["name"].startswith("격자 가로")]
    gz = [o for o in m.by_part(objs, "19") if o["name"].startswith("격자 세로")]
    ax = [o for o in m.by_part(objs, "16") if o["name"].startswith("축 ")]
    if ax:   # v4부터: 바닥 밑 문틀 · 스토퍼 조각
        g = lambda n: m.one(objs, "16", n)   # noqa: E731
        n = len(ax)
        flap_strips = [
            Strip("리턴 플랩 문틀 · 왼 · 오른", "16", 2 * n, g("문틀 1 왼쪽")["sz"], g("문틀 1 왼쪽")["sy"], "💡 바닥 밑에 매닮 · 5T · 🌬 참고"),
            Strip("리턴 플랩 문틀 · 앞 · 뒤", "16", 2 * n, g("문틀 1 앞")["sx"], g("문틀 1 앞")["sy"], "💡 축 구멍 Ø3mm (가운데에서 오른쪽 3mm) · 🌬 참고"),
            Strip("리턴 플랩 스토퍼 · 끝", "16", n, g("스토퍼 1 끝")["sz"], g("스토퍼 1 끝")["sx"], "💡 넓은 쪽 아래 (C 쪽) · 🌬 참고"),
            Strip("리턴 플랩 스토퍼 · 앞 · 뒤", "16", 2 * n, g("스토퍼 1 앞")["sx"], g("스토퍼 1 앞")["sz"], "💡 넓은 쪽 아래만 · 🌬 참고"),
        ]
    else:
        flap_strips = [Strip("리턴 플랩 턱", "16", len([o for o in m.by_part(objs, "16") if o["name"].startswith("문틀 턱")]), 5.0, 0.8, "🌬 참고")]
    support = []
    if m.has(objs, "9", "다리판"):   # v4부터: 가습실 다리 · 급수병 기둥 (벽에 거는 ㄴ 받침 대신)
        leg, bar = m.one(objs, "9", "다리판 앞"), m.one(objs, "9", "다리 가로대")
        cs, cf, top = m.one(objs, "11", "기둥 판 왼쪽"), m.one(objs, "11", "기둥 판 앞"), m.one(objs, "11", "선반 (기둥 윗판)")
        support = [
            Strip("가습실 다리판", "9", 2, leg["sy"], leg["sx"], "💡 팬 판 위에 세움 · 5T는 2겹", 2),
            Strip("가습실 다리 가로대", "9", 1, bar["sz"], bar["sy"], "💡 두 다리판 사이 · 5T는 2겹", 2),
            Strip("급수병 기둥 · 앞 · 뒤", "11", 2, cf["sy"], cf["sx"], "💡 책상 ~ 윗판 · 속 빈 네모 기둥"),
            Strip("급수병 기둥 · 왼 · 오른", "11", 2, cs["sy"], cs["sz"], "💡 앞뒤 판 사이에 끼움 · 10T면 폭 7"),
            Strip("급수병 윗판", "11", 1, top["sx"], top["sz"], "💡 병과 급수 컵이 올라감"),
        ]
    if gx:
        shower = [
            Strip("에어샤워 격자 · 가로", "19", len(gx), gx[0]["sx"], 0.5, "3D 각재 0.5 × 0.5"),
            Strip("에어샤워 격자 · 세로", "19", len(gz), gz[0]["sz"], 0.5, ""),
        ]
    else:   # v4.1부터: 평평한 바닥 + 뒷벽 밖 팬 상자
        s = lambda pid, n: m.one(objs, pid, n)   # noqa: E731
        fl, sd, md = s("19", "바닥판"), s("19", "바닥 받침 왼쪽"), s("19", "바닥 받침 가운데")
        bt, bl, st_, sl = s("20", "상자 위판"), s("20", "상자 왼판"), s("20", "받침 띠 위"), s("20", "받침 띠 왼쪽")
        lg, lb, ft, fs_ = s("20", "팬 상자 다리판 왼쪽"), s("20", "팬 상자 다리 가로대"), s("20", "필터 틀 위"), s("20", "필터 틀 왼쪽")
        shower = [
            Strip("에어샤워 바닥판", "19", 1, fl["sz"], fl["sx"], "💡 윗면을 B 바닥 윗면과 맞춤"),
            Strip("에어샤워 바닥 받침 · 옆", "19", 2, sd["sz"], sd["sy"], "💡 양쪽 벽 아래에 붙임 · 5T는 2겹", 2),
            Strip("에어샤워 바닥 받침 · 가운데", "19", 1, md["sz"], md["sy"], "💡 처짐 막기 · 5T는 2겹", 2),
            Strip("팬 상자 · 위 · 아래", "20", 2, bt["sx"], bt["sz"], "💡 뒷벽 밖 · 5T"),
            Strip("팬 상자 · 왼 · 오른", "20", 2, bl["sy"], bl["sz"], "💡 위아래 판 사이에 끼움 · 꼬치 구멍 Ø3mm"),
            Strip("팬 상자 받침 띠 · 위 · 아래", "20", 2, st_["sx"], st_["sz"], "💡 팬이 뒷벽에서 3cm 떨어지게"),
            Strip("팬 상자 받침 띠 · 왼 · 오른", "20", 2, sl["sy"], sl["sz"], ""),
            Strip("팬 상자 다리판", "20", 2, lg["sy"], lg["sz"], "💡 책상 ~ 상자 밑 · 5T는 2겹", 2),
            Strip("팬 상자 다리 가로대", "20", 1, lb["sx"], lb["sy"], "💡 두 다리판 사이 · 5T는 2겹", 2),
            Strip("필터 틀 · 위 · 아래", "20", 2, ft["sx"], ft["sz"], "💡 갈아 끼움 · 상자 뒤에 고무줄로 고정"),
            Strip("필터 틀 · 왼 · 오른", "20", 2, fs_["sy"], fs_["sz"], ""),
        ]
    return [
        *support,
        Strip("문틀 턱 · 자유단", "15 · 17", 2, 0.8, hi_, "3D 두께 0.4"),
        Strip("문틀 턱 · 위", "15 · 17", 2, wi, 0.6, "3D 두께 0.4"),
        Strip("가습실 문 턱 · 위 · 아래", "8", 2, 10.6, 0.6, "🌡 참고"),
        Strip("가습실 문 턱 · 옆", "8", 2, 8.0, 0.6, "🌡 참고"),
        Strip("외기 문 턱", "1", 1, 10.0, 0.8, "🌬 참고"),
        *flap_strips,
        Strip("HEPA 틀 · 가로 변", "14", 4, dm.wb, 1.0, "아래 틀 · 위 틀 각 2 · 3D 두께 0.5"),
        Strip("HEPA 틀 · 세로 변", "14", 4, dm.dep - 2, 1.0, ""),
        *shower,
    ]


def refs(objs: list[dict]) -> list[tuple[str, str, str, str]]:
    hum = m.zone_in(objs, "9")
    dry = m.zone_in(objs, "4-1")
    tray = m.one(objs, "5", "물받이"); front = m.one(objs, "5", "앞판"); baf = m.one(objs, "5", "막이판")
    pf = m.one(objs, "3", "부직포")
    f1 = m.f1
    if m.has(objs, "19", "먼지 받이 서랍"):
        du = m.one(objs, "19", "먼지 받이 서랍")
        var = [("먼지 받이 서랍", "19", f"{f1(du['sx'])} × {f1(du['sz'])} × {f1(du['sy'])}", "🧩 에어샤워")]
    else:
        bx, wing = m.one(objs, "2", "변환 상자 (둥근"), m.one(objs, "2", "변환 상자 앞쪽")
        var = [("재순환 변환 상자 (Ø7 관 → 14 × 2.8 구멍)", "2",
                f"{f1(bx['sx'])} × {f1(bx['sz'])} × {f1(bx['sy'])} + 앞쪽 날개 {f1(wing['sx'])} × {f1(wing['sz'])} × {f1(wing['sy'])} (바깥 치수)",
                "💡 우드락 조각으로 만듦 · 🌬"),
               ("주름관 맞댐 테두리", "2", "Ø10 · 가운데 구멍 Ø7", "💡 L3 바깥에 붙임 · 🌬")]
    return [
        ("가습실 상자", "9", f"{f1(hum['sx'])} × {f1(hum['sy'])} × {f1(hum['sz'])} (가로 × 높이 × 깊이)", "설계: 아크릴 2T · 물 · 🌡"),
        ("제습 통로", "4-1", f"{f1(dry['sx'])} × {f1(dry['sy'])} × {f1(dry['sz'])} (오른쪽은 A 오른벽)", "설계: 아크릴 2T · 🌡"),
        ("막이판 서랍", "5", f"물받이 {f1(tray['sx'])} × {f1(tray['sz'])} · 앞판 {f1(front['sx'])} × {f1(front['sy'])} · 막이판 {f1(baf['sz'])} × {f1(baf['sy'])}", "5° 기울임 · 물 · 🌡"),
        ("프리필터 서랍 틀", "3", f"{f1(pf['sx'] + 2)} × {f1(pf['sz'] + 2)} × 2 (띠 1cm)", "🌬"),
        ("외기 필터 카세트 틀", "1", "12 × 12 × 2 (띠 1cm)", "🌬"),
        *var,
        *([] if m.has(objs, "9", "다리판") else [("급수병 선반", "11", "9 × 9", "🌡")]),
        ("받침 다리", "21", "2 × 2 × 2 ×4", "높이 2 (책상 ~ 바닥판)"),
    ]


def pack(pieces: list[tuple[str, float, float]], bw: float, bh: float) -> list[list[tuple[str, float, float, float, float]]]:
    """선반 채우기 (높이 큰 순 · 처음 맞는 선반) · 돌리기 허용 · 판마다 여유 CUT_MARGIN."""
    items = []
    for name, w, h in pieces:
        w2, h2 = w + CUT_MARGIN, h + CUT_MARGIN
        if w2 < h2 and h2 <= bw:          # 긴 변을 가로로
            w2, h2 = h2, w2
        if w2 > bw or h2 > bh:
            w2, h2 = h2, w2
        if w2 > bw or h2 > bh:
            raise ValueError(f"판보다 큼: {name} {w} × {h}")
        items.append((name, w2, h2))
    items.sort(key=lambda it: (it[2], it[1]), reverse=True)
    sheets: list[dict] = []   # {'shelves': [[y, h, used_w]], 'used_h': float, 'pieces': [...]}
    for name, w, h in items:
        placed = False
        for sh in sheets:
            for shelf in sh["shelves"]:
                y, sh_h, used = shelf
                for ww, hh in ((w, h), (h, w)):
                    if hh <= sh_h + 1e-9 and used + ww <= bw + 1e-9:
                        sh["pieces"].append((name, used, y, ww, hh))
                        shelf[2] = used + ww
                        placed = True
                        break
                if placed:
                    break
            if placed:
                break
            if sh["used_h"] + h <= bh + 1e-9:
                sh["shelves"].append([sh["used_h"], h, w])
                sh["pieces"].append((name, 0.0, sh["used_h"], w, h))
                sh["used_h"] += h
                placed = True
                break
        if not placed:
            sheets.append({"shelves": [[0.0, h, w]], "used_h": h, "pieces": [(name, 0.0, 0.0, w, h)]})
    return [sh["pieces"] for sh in sheets]


def piece_list(ps: list[Panel], ss: list[Strip], t: float, skip_front: bool, skip_ref: bool) -> list[tuple[str, float, float]]:
    out = []
    for p in ps:
        if (skip_front and p.front) or (skip_ref and p.ref):
            continue
        n = p.qty * (p.ply if t < 0.75 else 1)
        for i in range(n):
            out.append((p.no if n == 1 else f"{p.no}-{i + 1}", p.w(t), p.h(t)))
    for s in ss:
        if skip_ref and "참고" in s.note:
            continue
        for i in range(s.qty * (s.ply if t < 0.75 else 1)):
            out.append((s.name, s.w, s.h))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--design", type=Path, default=m.DESIGN_LATEST)
    ap.add_argument("--board", type=float, nargs=2, default=(90.0, 60.0), metavar=("W", "H"))
    a = ap.parse_args()
    objs = m.load(a.design)
    dm = dims(objs)
    ps, ss = panels(dm, objs), strips(dm, objs)
    bw, bh = a.board
    print(f"<!-- cut_sheet.py · {a.design.name} · 판 {m.f1(bw)} × {m.f1(bh)}cm -->\n")

    print("### 1 · 3D에서 가져온 안쪽 치수 (cm)\n")
    print(m.md_table(["B 폭", "D 폭", "깊이", "C 높이", "B 높이", "HEPA", "분배", "팬", "A 높이"],
                     [[m.f1(v) for v in (dm.wb, dm.wd, dm.dep, dm.hc, dm.hb, dm.hhepa, dm.hdist, dm.hfan, dm.ha)]]) + "\n")

    print("### 2 · 바깥 크기 (판 두께별)\n")
    rows = []
    for t in THICK:
        w = dm.wb + dm.wd + 3 * t
        d = dm.dep + 2 * t
        h_low, h_mid, h_top = dm.hc + t + dm.hb + t, dm.hhepa + dm.hdist + t + dm.hfan, dm.ha + t + t
        rows.append([f"{m.f1(t * 10)} mm", m.f1(w), m.f1(d), m.f1(h_low), m.f1(h_mid), m.f1(h_top),
                     m.f1(h_low + h_mid + h_top), m.f1(h_low + h_mid + h_top + 2)])
    print(m.md_table(["두께", "폭 (x)", "깊이 (z)", "하단 (바닥판 포함)", "중단", "상단 (천장 포함)", "합 (다리 빼고)",
                      "다리 2 포함"], rows) + "\n")
    print(f"- 3D 모델 (두께 0): 폭 {m.f1(dm.wb + dm.wd)} · 깊이 {m.f1(dm.dep)} · 높이 "
          f"{m.f1(dm.hc + dm.hb + dm.hhepa + dm.hdist + dm.hfan + dm.ha)} (다리 빼고)\n")

    print("### 3 · 판 목록\n")
    rows = []
    for p in ps:
        d5 = f"{m.f1(p.w(THICK[0]))} × {m.f1(p.h(THICK[0]))}"
        d10 = f"{m.f1(p.w(THICK[1]))} × {m.f1(p.h(THICK[1]))}"
        same = d5 == d10
        rows.append([p.no, p.name, p.module, p.part, f"{p.qty} (5T는 {p.qty * p.ply})" if p.ply > 1 else p.qty, d5, "〃" if same else d10, p.holes, p.note])
    print(m.md_table(["번호", "판", "모듈", "구역 · 부품", "수량", "5mm일 때 (가로 × 세로)", "10mm일 때", "뚫을 곳 (3D 좌표)",
                      "메모"], rows) + "\n")

    print("### 4 · 띠 · 작은 조각 (두께와 상관없음)\n")
    print(m.md_table(["조각", "부품", "수량", "크기", "메모"],
                     [[s.name, s.part, f"{s.qty} (5T는 {s.qty * s.ply})" if s.ply > 1 else s.qty, f"{m.f1(s.w)} × {m.f1(s.h)}", s.note] for s in ss]) + "\n")

    print("### 5 · 참고 · 다른 파트 · 안쪽 부품 (장수 계산에서 뺌)\n")
    print(m.md_table(["부품", "3D 번호", "치수 (3D)", "메모"], refs(objs)) + "\n")

    print(f"### 6 · 장수 어림 (판 {m.f1(bw)} × {m.f1(bh)}cm · 확인 필요)\n")
    rows = []
    for t in THICK:
        for label, skip_front, skip_ref in (("전부 (정면 · 참고 문 포함)", False, False),
                                            ("정면 3장 빼고 (2차 아크릴)", True, False),
                                            ("정면 · 참고 문 · 참고 띠 빼고", True, True)):
            pcs = piece_list(ps, ss, t, skip_front, skip_ref)
            area = sum((w + CUT_MARGIN) * (h + CUT_MARGIN) for _, w, h in pcs)
            sheets = pack(pcs, bw, bh)
            rows.append([f"{m.f1(t * 10)} mm", label, len(pcs), m.f1(area / 100) + " dm²",
                         math.ceil(area / (bw * bh) - 1e-9), f"**{len(sheets)}**",
                         m.f1(100 * area / (len(sheets) * bw * bh)) + "%"])
    print(m.md_table(["두께", "범위", "조각 수", "넓이 합 (여유 포함)", "넓이로 최소", "배치해 본 장수", "판 사용률"], rows) + "\n")
    print("- 배치: 높이 큰 순 · 선반 채우기 (돌리기 허용) · 실제로는 결 · 칼선 · 실수 여유가 더 필요 → 팀이 예비 장수를 정함\n")

    print("### 7 · 배치 예 (5mm · 정면 3장 빼고)\n")
    sheets = pack(piece_list(ps, ss, THICK[0], True, False), bw, bh)
    for i, sh in enumerate(sheets):
        names = sorted({n for n, *_ in sh})
        print(f"- 판 {i + 1}: " + " · ".join(names))


if __name__ == "__main__":
    main()
