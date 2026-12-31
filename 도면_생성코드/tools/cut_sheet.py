#!/usr/bin/env python3
"""우드락 재단표 — 3D 치수로 자를 판과 조각을 뽑고, 판이 몇 장 필요한지 어림해요.

기준 (우드락을 받으면 두께와 판 크기를 재고 다시 돌려요)
  · 3D의 구역 치수는 안쪽 치수이고, 판 두께는 바깥으로 붙여요 → 부품이 들어갈 자리를 지켜요.
  · 맞대는 순서: 바닥판 위에 옆판(왼 · 오른 · 칸막이) → 앞뒤판이 옆판 끝을 덮음 → 천장판이 맨 위.
  · 가로판(B 바닥 · D 천장 · 팬 판 · A 오른쪽 바닥)은 옆판 사이에 끼워요 → 그 두께만큼 벽이 높아져요.
  · 팬 판처럼 빼는 판은 사방 0.2cm 틈 · 자를 때 조각마다 0.3cm 여유.
실행: python3 도면_생성코드/tools/cut_sheet.py [--board 90 60] [--thick 0.5]   → 구조/재단표.md의 자동 표
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import model as m

FILM_EDGE = 0.8  # 필름이 창보다 사방으로 넓은 만큼 (글루건 자리)
CUT = 0.3      # 조각마다 자르기 여유 (가정)
STAIRS = "바깥 계단"
LEG = 2        # 받침 다리 높이
Vec = m.Vec


@dataclass
class Piece:
    group: str      # 묶음 (상자 판은 하단 · 중단 · 상단)
    name: str
    qty: int
    w: float
    h: float
    ply: int = 1    # 겹 수
    note: str = ""

    @property
    def cuts(self) -> int:
        return self.qty * self.ply


def rng(lo: float, hi: float) -> str:
    return f"{m.f1(lo)}~{m.f1(hi)}"


class Design:
    def __init__(self, objs: list[dict], t: float) -> None:
        self.o, self.t = objs, t
        z = lambda n: m.zone(objs, n)  # noqa: E731
        self.wb, self.wd, self.dep = z("B 청정 구역")["sx"], z("D 에어샤워실")["sx"], z("B 청정 구역")["sz"]
        self.hc, self.hb, self.ha = z("C 하부 리턴")["sy"], z("B 청정 구역")["sy"], z("A 상류 챔버")["sy"]
        b1, d0, d1 = m.aabb(z("B 청정 구역"))[1][1], *(p[1] for p in m.aabb(z("분배 공간")))
        self.hh, self.hd, self.hf = d0 - b1, d1 - d0, m.aabb(z("A 상류 챔버"))[0][1] - d1
        self.w_out, self.d_out = self.wb + self.wd + 3 * t, self.dep + 2 * t
        self.h_low = self.hc + t + self.hb
        self.h_mid = self.hh + self.hd + t + self.hf
        self.h_top = self.ha + t

    def frames(self) -> list[dict]:
        """틀 상자의 바깥 크기 (3D 페이지의 구역 치수 표). y = 3D에서 그 틀이 있는 높이, vh = 부피를 셀 높이 (받침 다리는 뺌)."""
        a, c = m.aabb(m.zone(self.o, "A 상류 챔버")), m.aabb(m.zone(self.o, "C 하부 리턴"))
        b1 = m.aabb(m.zone(self.o, "B 청정 구역"))[1][1]
        x, z = (c[0][0], a[1][0]), (c[0][2], c[1][2])
        rows = [("상단 틀", self.h_top + self.t, a[0][1], a[1][1], "천장판 포함"), ("중단 틀", self.h_mid, b1, a[0][1], "HEPA와 팬 판이 있는 칸"),
                ("하단 틀", self.t + self.h_low, c[0][1], b1, "바닥판 포함 · 받침 다리는 뺌")]
        out = [{"name": n, "w": self.w_out, "d": self.d_out, "h": h, "vh": h, "y": [y0, y1], "note": note} for n, h, y0, y1, note in rows]
        vh = sum(r[1] for r in rows)
        out.append({"name": "전체 틀", "w": self.w_out, "d": self.d_out, "h": vh + LEG, "vh": vh, "y": [c[0][1] - LEG, a[1][1]], "note": f"높이는 받침 다리 {m.f1(LEG)}cm 포함 · 부피는 다리를 뺌"})
        for f in out:
            f.update(x=list(x), z=list(z), t=self.t)
        return out

    def one(self, pid: str, name: str) -> dict:
        return m.one(self.o, pid, name)

    def box(self, pid: str, name: str) -> tuple[Vec, Vec]:
        return m.aabb(self.one(pid, name))

    def door(self, pid: str) -> tuple[float, float, float, float]:
        """벽 구멍 폭 · 높이 · 경첩 z · 바닥 y."""
        z0, z1, y0, y1 = m.door_hole(self.o, pid)
        return z1 - z0, y1 - y0, z0, y0


def panels(d: Design) -> list[Piece]:
    t, wt = d.t, d.wb + d.wd
    gl, gh = d.box("24", "관통부")
    sdp = m.center(d.one("S9", "포트 → 청정"))
    noz = [o for o in m.by_part(d.o, "20") if o["name"].startswith("노즐 구멍")]
    nx, ny = sorted({o["x"] for o in noz}), sorted({o["y"] for o in noz})
    lo, slot = d.one("2", "벽 구멍 14×4"), d.one("2", "벽 구멍 14×2.8")
    wi, hi, zi, yi = d.door("15")
    wo, ho, zo, yo = d.door("17")
    grills = ", ".join(f"{m.f1(o['sz'])} × {m.f1(o['sy'])} (z {rng(o['z'] - o['sz'] / 2, o['z'] + o['sz'] / 2)}, y {rng(o['y'] - o['sy'] / 2, o['y'] + o['sy'] / 2)})"
                       for o in m.by_part(d.o, "19") if o["name"].startswith("배기 그릴"))
    fl = []
    for i in (1, 2, 3):
        le, ri = d.one("16", f"문틀 {i} 왼쪽"), d.one("16", f"문틀 {i} 오른쪽")
        x0, x1 = le["x"] + le["sx"] / 2, ri["x"] - ri["sx"] / 2
        fl.append(f"{i}번 x {rng(x0, x1)}, z {rng(le['z'] - le['sz'] / 2, le['z'] + le['sz'] / 2)}")
    fans = [o for o in m.by_part(d.o, "12") if o["name"].startswith("날개")]
    pf, dr = d.box("3", "서랍 틀 앞"), d.box("5", "앞판")
    k4, k7 = d.one("4", "벽 구멍"), d.one("7", "벽 구멍")
    il, ih = d.box("1", "외기 필터")
    lid, pit = d.box("11", "뚜껑 ("), d.one("24-2", "선 구멍")
    link = d.one("24-3", "선 구멍")
    films: dict[str, str] = {}
    for tag, names in (("L", ("청정 구역", "하부 리턴", "에어샤워실")), ("M", ("분배 공간", "중단 오른쪽")), ("T", ("가습실 아래", "가습실 옆", "가습실 위", "재가열", "제습"))):
        ws = []
        for name in names:
            f, r = d.one("29", f"투명 필름 · {name}"), FILM_EDGE
            ws.append(f"{name} {m.f1(f['sx'] - 2 * r)} × {m.f1(f['sy'] - 2 * r)} (x {rng(f['x'] - f['sx'] / 2 + r, f['x'] + f['sx'] / 2 - r)}, y {rng(f['y'] - f['sy'] / 2 + r, f['y'] + f['sy'] / 2 - r)})")
        films[tag] = "창 " + " / ".join(ws) + f" · 안쪽 면에 사방 {m.f1(FILM_EDGE)} 넓은 필름을 한 장씩"
    leaf, film, edge = d.one("15", "문"), d.one("15", "투명 필름 (문 쪽"), d.one("15", "투명 필름 (경첩 쪽")
    P = Piece
    return [
        P("하단", "L1 앞판", 1, d.w_out, d.h_low, note=f"{films['L']} · 오른쪽 아래 x {rng(d.wb, wt)}, y {rng(0, d.hc)}은 조작부라 안 뚫고, 핀이 닿는 세 곳에 선 구멍만 2 × 0.5"),
        P("하단", "L2 뒤판", 1, d.w_out, d.h_low, note=f"관통부 24: {m.f1(gh[0] - gl[0])} × {m.f1(gh[1] - gl[1])} (x {rng(gl[0], gh[0])}, y {rng(gl[1], gh[1])}) · SDP810 포트 Ø0.5 (x {m.f1(sdp[0])}, y {m.f1(sdp[1])}) · "
          f"노즐 구멍 Ø{m.f1(noz[0]['sx'])} ×{len(noz)} (x {rng(nx[0], nx[-1])} 간격 {m.f1(nx[1] - nx[0])}, y {rng(ny[0], ny[-1])} 간격 {m.f1(ny[1] - ny[0])}) · 조작부 선 구멍 {m.f1(pit['sx'])} × {m.f1(pit['sy'])} (x {rng(pit['x'] - pit['sx'] / 2, pit['x'] + pit['sx'] / 2)}, y {rng(pit['y'] - pit['sy'] / 2, pit['y'] + pit['sy'] / 2)}) · 선 구멍 P-D, P-C"),
        P("하단", "L3 왼판", 1, d.dep, d.h_low, note=f"재순환 구멍 {m.f1(lo['sz'])} × {m.f1(lo['sy'])} (z {rng(lo['z'] - lo['sz'] / 2, lo['z'] + lo['sz'] / 2)}, y {rng(lo['y'] - lo['sy'] / 2, lo['y'] + lo['sy'] / 2)})"),
        P("하단", "L4 오른판", 1, d.dep, d.h_low, note=f"바깥문 {m.f1(wo)} × {m.f1(ho)} (z {rng(zo, zo + wo)}, y {rng(yo, yo + ho)}) · 배기 그릴 {grills} · RC522 이음 선 구멍 {m.f1(link['sz'])} × {m.f1(link['sy'])} (z {rng(link['z'] - link['sz'] / 2, link['z'] + link['sz'] / 2)}, y {rng(link['y'] - link['sy'] / 2, link['y'] + link['sy'] / 2)})"),
        P("하단", "L5 칸막이 (B · D 사이)", 1, d.dep, d.h_low, note=f"안쪽 문 {m.f1(wi)} × {m.f1(hi)} (z {rng(zi, zi + wi)}, y {rng(yi, yi + hi)})"),
        P("하단", "L6 B 바닥", 1, d.wb, d.dep, note=f"리턴 플랩 구멍 {m.f1(x1 - x0)} × {m.f1(le['sz'])} ×3: " + " / ".join(fl)),
        P("하단", "L7 D 천장", 1, d.wd, d.dep, note="구멍 없음"),
        P("하단", "L8 바닥판", 1, d.w_out, d.d_out, note="구멍 없음"),
        P("중단", "M1 앞판", 1, d.w_out, d.h_mid, note=films["M"]),
        P("중단", "M2 뒤판", 1, d.w_out, d.h_mid, note="선 구멍 P-M (팬 판 위)"),
        P("중단", "M3 왼판, M4 오른판", 2, d.dep, d.h_mid, note="구멍 없음"),
        P("중단", f"M5 칸막이 (x {m.f1(d.wb)})", 1, d.dep, d.h_mid, note="오른쪽 x 24~38은 막힌 빈 공간"),
        P("중단", "M6 팬 판", 1, d.wb - 0.4, d.dep - 0.4, note=f"P12 Pro 구멍 Ø{m.f1(fans[0]['sx'])} ×2 (x {', '.join(m.f1(o['x']) for o in fans)}, z 0) · 나사 구멍은 실물에 맞춤"),
        P("상단", "T1 앞판", 1, d.w_out, d.h_top, note=f"프리필터 서랍 {m.f1(pf[1][0] - pf[0][0])} × 2 (y {rng(pf[0][1], pf[1][1])}) · 막이판 서랍 {m.f1(dr[1][0] - dr[0][0] - 1)} × {m.f1(dr[1][1] - dr[0][1] - 0.9)} (서랍 앞판보다 사방 약 0.5 작게, x {rng(dr[0][0] + 0.5, dr[1][0] - 0.5)}, y {rng(dr[0][1] + 0.45, dr[1][1] - 0.45)}) · 물 채우는 구멍 {m.f1(lid[1][0] - lid[0][0] - 1.4)} × {m.f1(lid[1][1] - lid[0][1] - 1.4)} (x {rng(lid[0][0] + 0.7, lid[1][0] - 0.7)}, y {rng(lid[0][1] + 0.7, lid[1][1] - 0.7)}) · {films['T']}"),
        P("상단", "T2 뒤판", 1, d.w_out, d.h_top, note="선 구멍 P-A (가습실 뒤)"),
        P("상단", "T3 왼판", 1, d.dep, d.h_top, note=f"재순환 구멍 {m.f1(slot['sz'])} × {m.f1(slot['sy'])} (z {rng(slot['z'] - slot['sz'] / 2, slot['z'] + slot['sz'] / 2)}, y {rng(slot['y'] - slot['sy'] / 2, slot['y'] + slot['sy'] / 2)})"),
        P("상단", "T4 오른판 (쿨링 키트 벽)", 1, d.dep, d.h_top, 2, f"JK-A-CH1 구멍 2개, 세로 × 앞뒤: 제습 약 {m.f1(k4['sy'])} × {m.f1(k4['sz'])} (y {m.f1(k4['y'])}), 재가열 약 {m.f1(k7['sy'])} × {m.f1(k7['sz'])} (y {m.f1(k7['y'])}, 키트를 90° 돌림), z 0 · 스펀지 실물을 재고 뚫음 · 선 구멍 P-K4, P-K7 · ㄴ자 앵글 볼트 구멍"),
        P("상단", "T5 천장", 1, d.w_out, d.d_out, note=f"외기 흡입구 {m.f1(ih[0] - il[0])} × {m.f1(ih[2] - il[2])} (x {rng(il[0], ih[0])}, z {rng(il[2], ih[2])})"),
        P("상단", f"T6 A 오른쪽 바닥 (x {m.f1(d.wb)}~{m.f1(wt)})", 1, d.wd, d.dep, note="막이판 서랍 기둥 2개가 섬"),
        P("문", "G1 안쪽 문, G2 바깥문", 2, leaf["sz"], leaf["sy"], note=f"L5, L4에서 뚫어 낸 {m.f1(wi)} × {m.f1(hi)} 조각을 다듬어 씀 · 투명 필름 {m.f1(film['sz'] + edge['sz'])} × {m.f1(film['sy'])} 한 장씩"),
        P("문", "G3 가습실 문", 1, 12, 10, note="위쪽 경첩"),
        P("문", "G4 외기 문", 1, 12, 12),
        P("문", "G5 리턴 플랩", 3, d.one("16", "플랩 1")["sx"], d.one("16", "플랩 1")["sz"], note="L6에서 뚫어 낸 조각 · 축 홈 Ø3mm (가운데에서 3mm)"),
    ]


def tray(group: str, name: str, w: float, dep: float, h: float, t: float, note: str) -> list[Piece]:
    """바닥판 한 장 + 그 위에 선 턱 4개."""
    return [Piece(group, f"{name} 바닥", 1, w, dep, note=note),
            Piece(group, f"{name} 턱, 앞뒤", 2, w, h - t), Piece(group, f"{name} 턱, 옆", 2, dep - 2 * t, h - t)]


def small(d: Design) -> list[Piece]:
    t, one, P = d.t, d.one, Piece
    s = lambda pid, name, a, b: (one(pid, name)[a], one(pid, name)[b])  # noqa: E731
    out: list[Piece] = []
    # 계단
    st = [o for o in m.by_part(d.o, "28")]
    out += [P(STAIRS, o["name"].split(" (")[0], 1, o["sx"], o["sz"], 2, "층계참" if "층계참" in o["name"] else "") for o in st]
    # 가습실 받침 묶음
    g = "가습실과 물받이 (9)"
    leg, bar, plate, pad, band = one("9", "다리판 앞"), one("9", "다리 가로대"), one("9", "받침판 = 바깥 물받이"), one("9", "가습실 받침 띠 1"), one("9", "팬 판 받침 띠 앞")
    lip, inn, ilip = one("9", "물받이 턱 앞"), one("9", "안쪽 물받이 바닥"), one("9", "안쪽 물받이 턱 앞")
    hum = m.zone(d.o, "가습실 벽")
    out += [
        P(g, "팬 판 받침 띠", 2, band["sx"], band["sz"], 2, "중단 앞판과 뒤판 안쪽, 팬 판 바로 아래에 붙임"),
        P(g, "다리판", 2, leg["sx"], leg["sy"], 2, "팬 판 앞뒤 테두리 위 · 뒤판 아래에 팬 선 홈 2 × 1 (x 11~13)"),
        P(g, "다리 가로대", 1, bar["sz"], bar["sy"], 2),
        P(g, "받침판 (바깥 물받이)", 1, plate["sx"], plate["sz"], 2, "안쪽에 필름 한 장을 이음 없이 깜 · 왼쪽 뒤에 Water Sensor(S13)를 세움"),
        P(g, "바깥 물받이 턱, 앞뒤", 2, lip["sx"], lip["sy"]), P(g, "바깥 물받이 턱, 옆", 2, plate["sz"] - 2 * t, lip["sy"]),
        P(g, "안쪽 물받이 바닥", 1, inn["sx"], inn["sz"], note="안쪽에 필름 한 장 · 밑에 꼬치 Ø3mm 2개를 괴어 바깥 물받이에서 띄움"),
        P(g, "안쪽 물받이 턱, 앞뒤", 2, ilip["sx"], ilip["sy"]), P(g, "안쪽 물받이 턱, 옆", 2, inn["sz"] - 2 * t, ilip["sy"]),
        P(g, "가습실 받침 띠", 2, pad["sz"], pad["sx"], 4, "네 겹으로 높이 2 · 안쪽 물받이 안에 섬"),
        P(g, "가습실 위, 아래", 2, hum["sx"], hum["sz"], note="아래판에 구멍 Ø1 ×4 (물 트레이 앞뒤, 흘린 물이 안쪽 물받이로 내려감)"), P(g, "가습실 앞, 뒤", 2, hum["sx"], hum["sy"] - 2 * t, note="앞판에 확인 창 7 × 10 (안쪽 면에 필름, 왼쪽 끝에서 0.75, 아래 끝에서 0.5) · 물길이 지나는 구멍 3.8 × 3 (T1의 물 채우는 구멍 뒤)"),
        P(g, "가습실 왼쪽 (팬), 오른쪽 (문)", 2, hum["sz"] - 2 * t, hum["sy"] - 2 * t, note="왼쪽 팬 구멍 Ø7.2 (가운데가 바닥에서 7) · 오른쪽 문 구멍 10 × 8 · 문 턱 둘레에 스펀지 띠"),
        P(g, "가습실 문 턱, 위아래", 2, 10.6, 0.6), P(g, "가습실 문 턱, 옆", 2, 8.0, 0.6),
        P(g, "물길 (11), 바닥", 1, *s("11", "물길 바닥", "sx", "sz"), note="반 두께로 깎고 필름을 깜 · 가습실 쪽으로 기울임"), P(g, "물길 (11), 옆 턱", 2, *s("11", "물길 옆 턱 1", "sz", "sy")),
        P(g, "물 채우는 구멍 뚜껑 (11)", 1, *s("11", "뚜껑 (", "sx", "sy"), note="안쪽 둘레에 스펀지 띠"),
    ]
    # 책상 위 받침
    g = "책상 위 받침 (6 · 21 · 27)"
    out += [
        *tray(g, "응결수 병 쟁반", 8, 8, 2, t, "안쪽에 필름 한 장"),
    ]
    lift = [o for o in m.by_part(d.o, "27") if o["name"].startswith("띄움 받침")]
    for (dep, h) in sorted({(o["sz"], o["sy"]) for o in lift}, reverse=True):
        n = sum(1 for o in lift if (o["sz"], o["sy"]) == (dep, h))
        out.append(P(g, f"멀티탭 · 어댑터 받침 (폭 2, 길이 {m.f1(dep)})", n, dep, h, 4, "네 겹을 세워서 씀"))
    # 센서 자리
    g = "센서와 표시 자리 (S1 · S7 · S10 · 18-3 · 26 · 31-3)"
    out += [
        P(g, "S1 팔", 1, *s("S1", "뒷벽 팔", "sz", "sy"), note="청정 구역 뒷벽에 글루건"),
        P(g, "S1 받침판", 1, *s("S1", "센서 받침판", "sx", "sy"), note="AHT20+BMP280"),
        P(g, "PM-G7 가림판", 1, *s("S7", "가림판 (우드락", "sx", "sz"), note="꼬치 Ø3mm 2개로 PM-G7 위 1.5cm"),
        P(g, "HC-SR04 선반 (S10)", 1, *s("S10", "초음파 선반", "sx", "sz"), note="칸막이와 L1 살에 붙임"),
        P(g, "RC522 모형 받침판 (18-3)", 1, 6.4, 4.4, note="안쪽 문 칸막이의 청정 구역 쪽 · 선 없음"),
        P(g, "LCD1602 받침판 (26)", 2, 8.4, 4, note="#2는 모형 RC522 바로 위, #3은 바깥문 옆 바깥면"),
        P(g, "LCD1602 #3 받침 (26)", 2, 2, 3.6, 2, "바깥문 벽에서 LCD를 띄움"),
        P(g, "비상 정지 모형 바탕판 (31-3)", 1, *s("31-3", "노란 바탕판", "sy", "sz")),
    ]
    # 문과 바람 길
    g = "문틀, 리턴 플랩, HEPA 틀"
    out += [
        P(g, "문턱 (15 · 17), 아래에만", 2, *s("15", "문턱", "sz", "sy"), note="문 구멍 안 아래쪽에 붙임 · 지나는 자리는 높이 7.5"), P(g, "외기 문 턱 (1)", 1, 10, 0.8),
        P(g, "플랩 문틀, 옆", 6, *s("16", "문틀 1 왼쪽", "sz", "sy")), P(g, "플랩 문틀, 앞뒤", 6, *s("16", "문틀 1 앞", "sx", "sy"), note="축 구멍 Ø3mm"),
        P(g, "플랩 스토퍼, 끝", 3, *s("16", "스토퍼 1 끝", "sz", "sx")), P(g, "플랩 스토퍼, 앞뒤", 6, *s("16", "스토퍼 1 앞", "sx", "sz")),
        P(g, "HEPA 틀, 앞뒤", 4, d.wb, 1), P(g, "HEPA 틀, 옆", 4, d.dep - 2, 1),
    ]
    # 에어샤워
    g = "에어샤워 (19 · 20)"
    fl, sd, md = one("19", "바닥판"), one("19", "바닥 받침 왼쪽"), one("19", "바닥 받침 가운데")
    out += [P(g, "바닥판", 1, fl["sz"], fl["sx"], note="윗면을 B 바닥과 맞춤"), P(g, "바닥 받침, 옆", 2, sd["sz"], sd["sy"], 2), P(g, "바닥 받침, 가운데", 1, md["sz"], md["sy"], 2)]
    for part, note in (("안쪽 통", "구멍 벽에 붙임"), ("필터 틀", "마스크 필터 한 장을 끼움 · 앞뒤 이음매는 글루건"), ("바깥 통", "P12 Pro가 뒤에 들어감")):
        a, b = one("20", f"{part} 위"), one("20", f"{part} 왼쪽")
        out += [P(g, f"{part}, 위아래", 2, a["sx"], a["sz"], note=note), P(g, f"{part}, 옆", 2, b["sy"], b["sz"])]
    lg = one("20", "팬 상자 다리판 왼쪽")
    out += [
        P(g, "팬 앞 받침 띠, 위아래", 2, *s("20", "받침 띠 위", "sx", "sz")), P(g, "팬 앞 받침 띠, 옆", 2, *s("20", "받침 띠 왼쪽", "sy", "sz")),
        P(g, "팬 상자 다리판", 2, lg["sz"], lg["sy"] + 2 * t, 2, f"3D 높이 {m.f1(lg['sy'])} + 판 2장 두께 {m.f1(2 * t)}"),
        P(g, "팬 상자 다리 가로대", 1, *s("20", "팬 상자 다리 가로대", "sx", "sy"), 2),
    ]
    # 상류 챔버 안과 관
    g = "상류 챔버 안과 재순환 관 (1 ~ 7)"
    up2 = 3 * t
    wl = one("2", "투명 필름 · 관 왼쪽 아래")
    tubes = [w for w in d.o if w["name"].startswith("투명 필름 · 관")]

    def win(face: str, k: str) -> str:
        """바람 천이 보이는 창 (필름에서 겹치는 폭을 뺀 구멍)."""
        ws = [w for w in tubes if f"관 {face}" in w["name"]]
        ys = ", ".join(rng(w["y"] - w["sy"] / 2 + FILM_EDGE, w["y"] + w["sy"] / 2 - FILM_EDGE) for w in ws)
        return f"창 {m.f1(ws[0][k] - 2 * FILM_EDGE)} × {m.f1(ws[0]['sy'] - 2 * FILM_EDGE)} {len(ws)}개, 아래에서 {ys}"
    ds, dl, hs, hb, big, side, cap, tr, fp, baf = one("4-1", "통로 판 앞"), one("4-1", "통로 판 왼쪽"), one("4-2", "가림판"), one("4-2", "가림판 받침 앞"), one("2", "벽 쪽 판"), one("2", "옆판 뒤"), one("2", "막는 판 아래"), one("5", "물받이 판"), one("5", "앞판"), one("5", "막이판")
    out += [
        P(g, "제습 통로 (4-1), 앞뒤", 2, ds["sx"], ds["sy"], note="핀 양옆에 붙여 세움 · 핀과 틈 약 0.5mm · 실물 핀을 재고 자름"), P(g, "제습 통로 (4-1), 왼쪽", 1, dl["sz"], dl["sy"], note="작은 팬 바로 위"),
        P(g, "더운 바람 가림판 (4-2)", 1, hs["sx"], hs["sz"], note="벽 밖, 제습 키트 위"), P(g, "더운 바람 가림판 받침 (4-2)", 2, hb["sx"], hb["sy"]),
        P(g, "막이판 서랍 (5), 바닥", 1, tr["sx"], tr["sz"], note="안쪽에 필름 한 장"), P(g, "막이판 서랍 (5), 앞판", 1, fp["sx"], fp["sy"]), P(g, "막이판 서랍 (5), 막이판", 1, baf["sz"], baf["sy"]),
        P(g, "막이판 서랍 (5), 옆 턱", 2, tr["sz"], 1.2), P(g, "막이판 서랍 (5), 뒤 턱", 1, tr["sx"], 1.2),
        P(g, "프리필터 서랍 틀 (3), 앞뒤", 2, d.wb + d.wd - 1, 1, 4), P(g, "프리필터 서랍 틀 (3), 옆", 2, d.dep - 3, 1, 4, "네 겹으로 두께 2"),
        P(g, "외기 필터 틀 (1), 앞뒤", 2, 12, 1, 4), P(g, "외기 필터 틀 (1), 옆", 2, 10, 1, 4, "네 겹으로 두께 2"),
        P(g, "재순환 관 (2), 바깥 판", 1, big["sy"] + up2, big["sz"], note=f"3D 높이 {m.f1(big['sy'])} + 판 3장 두께 {m.f1(up2)} · 상자를 조립한 뒤 재서 자름 · {win('왼쪽', 'sz')} · 앞 모서리에서 {m.f1(big['z'] + big['sz'] / 2 - wl['z'] - wl['sz'] / 2 + FILM_EDGE)}"),
        P(g, "재순환 관 (2), 벽 쪽 판", 1, big["sy"] + up2, big["sz"], note="아래 14 × 4, 위 14 × 2.8 구멍 · L3, T3의 구멍에 대고 그려서 뚫음 · 구멍 둘레에 스펀지 띠 6mm 폭 × 3mm"),
        P(g, "재순환 관 (2), 옆판 뒤", 1, side["sy"] + up2, side["sx"]), P(g, "재순환 관 (2), 옆판 앞", 1, side["sy"] + up2, side["sx"], note=f"{win('앞', 'sx')} · 폭 가운데"), P(g, "재순환 관 (2), 위아래 막는 판", 2, cap["sz"], cap["sx"], note="옆판 사이에 끼움"),
        P(g, "재순환 관 (2), 속 버팀", 2, 4, 4, note="높이 1/3, 2/3 자리에 세로로 세워 바깥 판이 눌리지 않게 함 · 창 사이에 옴"),
        P(g, "이슬 받이 (7) 바닥", 1, 4.5, 8, note="재가열 키트의 바깥 작은 방열판 아래, 필름 한 장"), P(g, "이슬 받이 (7) 턱, 긴 쪽", 2, 8, 0.5), P(g, "이슬 받이 (7) 턱, 짧은 쪽", 2, 3.5, 0.5),
        P("책상 위 받침 (6 · 21 · 27)", "상자 받침 다리 (21)", 4, 2, 2, 4, "네 겹으로 높이 2"),
    ]
    return out


def pack(pieces: list[Piece], bw: float, bh: float) -> int:
    """선반 채우기 (높은 조각부터, 처음 맞는 자리에, 돌리기 허용) → 판 수."""
    items = []
    for p in pieces:
        w, h = sorted((p.w + CUT, p.h + CUT), reverse=True)         # 긴 변을 가로로
        if w > bw or h > bh:
            raise ValueError(f"판보다 큼: {p.name} {p.w} × {p.h}")
        items += [(w, h)] * p.cuts
    items.sort(key=lambda it: (it[1], it[0]), reverse=True)
    sheets: list[tuple[list[list[float]], list[float]]] = []        # (선반 [높이, 쓴 폭], [쓴 높이])
    for w, h in items:
        for shelves, used in sheets:
            slot = next(((sh, a) for sh in shelves for a, b in ((w, h), (h, w)) if b <= sh[0] + 1e-9 and sh[1] + a <= bw + 1e-9), None)
            if slot:
                slot[0][1] += slot[1]
                break
            if used[0] + h <= bh + 1e-9:
                shelves.append([h, w])
                used[0] += h
                break
        else:
            sheets.append(([[h, w]], [h]))
    return len(sheets)


def area(pieces: list[Piece]) -> float:
    return math.fsum((p.w + CUT) * (p.h + CUT) * p.cuts for p in pieces)


def count_table(ps: list[Piece], bw: float, bh: float) -> str:
    rows = []
    for label, use in (("바깥 계단을 빼고", [p for p in ps if p.group != STAIRS]), ("바깥 계단까지", ps)):
        a = area(use)
        rows.append([label, sum(p.cuts for p in use), f"{a / 1e4:.2f}", f"**{pack(use, bw, bh)}장**", f"{100 * a / (bw * bh * pack(use, bw, bh)):.0f}%"])
    return m.md_table(["무엇", "조각 수 (겹까지 셈)", "넓이 (m², 자르기 여유 포함)", f"{m.f1(bw)} × {m.f1(bh)} 판", "판 사용률"], rows)


def report(objs: list[dict], board: tuple[float, float] = (90, 60), t: float = 0.5) -> str:
    d = Design(objs, t)
    ps, ss = panels(d), small(d)
    h_low, h_mid, h_top = t + d.h_low, d.h_mid, d.h_top + t
    floor = 2 + t + d.hc + t
    qty = lambda p: f"{p.qty}" + (f" ({p.ply}겹 → {p.cuts}장)" if p.ply > 1 else "")  # noqa: E731
    rows = [[p.name, qty(p), f"{m.f1(p.w)} × {m.f1(p.h)}", p.note] for p in ps]
    parts = []
    for g in dict.fromkeys(p.group for p in ss):
        parts += [f"**{g}**", m.md_table(["조각", "수량", "크기 (cm)", "메모"], [[p.name, qty(p), f"{m.f1(p.w)} × {m.f1(p.h)}", p.note] for p in ss if p.group == g])]
    return "\n\n".join([
        f"### 판 수 ({m.f1(t * 10)}mm 우드락, 어림)", count_table(ps + ss, *board),
        "### 바깥 크기 (cm)",
        m.md_table(["폭", "깊이", "하단 높이 (바닥판 포함)", "중단 높이", "상단 높이 (천장 포함)", "합 (받침 다리 2 포함)"],
                   [[m.f1(d.w_out), m.f1(d.d_out), m.f1(h_low), m.f1(h_mid), m.f1(h_top), m.f1(h_low + h_mid + h_top + 2)]]),
        f"실물의 에어샤워실 바닥은 책상에서 {m.f1(floor)}cm예요 (받침 다리 2 + 바닥판 {m.f1(t)} + 하부 리턴 {m.f1(d.hc)} + 바닥 {m.f1(t)}). 3D는 판 두께를 안 그려서 10cm로 보여요. "
        f"조립한 뒤 높이를 재고, 1cm 모자라면 계단 맨 밑에 24 × {m.f1(m.one(objs, '28', '1단')['sz'])}을 두 겹으로 한 단 더 깔아요.",
        "### 상자 판과 문", m.md_table(["판", "수량", "크기 (cm)", "뚫을 곳 (3D 좌표)"], rows),
        "### 작은 조각", *parts,
    ])


def main() -> None:
    ap = argparse.ArgumentParser(description="우드락 재단표")
    ap.add_argument("--design", type=Path, default=m.DESIGN)
    ap.add_argument("--board", type=float, nargs=2, default=(90.0, 60.0), metavar=("가로", "세로"))
    ap.add_argument("--thick", type=float, default=0.5, help="우드락 두께 (cm)")
    a = ap.parse_args()
    print(report(m.load(a.design), tuple(a.board), a.thick))


if __name__ == "__main__":
    main()
