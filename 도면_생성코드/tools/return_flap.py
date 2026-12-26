#!/usr/bin/env python3
"""리턴 플랩 (16 · B 바닥과 C 하부 리턴 사이의 문 3개) 그림과 계산 → 도면_생성코드/svg/리턴플랩_도면.svg

축을 가운데에서 한쪽으로 3mm 옮겨서, 청정 구역의 압력이 넓은 쪽을 눌러 저절로 닫히는 쪽으로 가요.
계산에 쓴 가정 (조립한 뒤 SDP810으로 다시 재요)
  · 바람 양 Q = Cd · A · √(2ΔP/ρ), Cd 0.62 (얇은 구멍), ρ 1.2
  · 재순환 관 안쪽 14 × 4cm 손실 = 4.4 · ½ρv² (입구, 꺾임 2번, 위쪽 좁은 구멍, 출구, 벽 마찰)
  · 열린 넓이 = 위에서 내려다봤을 때 플랩과 스토퍼가 안 가리는 넓이 (작게 잡음)
실행: python3 도면_생성코드/tools/return_flap.py [--out 그림을 둘 폴더] [--table]   → --table이면 계산 표도 출력 (파트/공기청정/리턴플랩.md)
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import draw as d
import model as m

RHO, CD, K_DUCT, A_DUCT = 1.2, 0.62, 4.4, 14.0 * 4.0
G_CM = 9.80665e-5          # 1 g·cm = 9.80665e-5 N·m
Y_FLOOR = 8.0


@dataclass
class Flap:
    x0: float
    x1: float
    z0: float
    z1: float
    ax: float       # 축 자리
    ay: float
    lip: float      # 스토퍼가 구멍 안으로 나온 길이
    t: float        # 문 두께
    gap: float      # 문과 구멍 사이 틈

    @property
    def L(self) -> float:
        return self.z1 - self.z0

    @property
    def wide(self) -> float:
        return self.ax - self.x0

    @property
    def narrow(self) -> float:
        return self.x1 - self.ax


def read(objs: list[dict]) -> list[Flap]:
    out = []
    for i in range(1, sum(1 for o in m.by_part(objs, "16") if o["name"].startswith("축 ")) + 1):
        a, le, ri = (m.one(objs, "16", n) for n in (f"축 {i}", f"문틀 {i} 왼쪽", f"문틀 {i} 오른쪽"))
        st, fl = m.one(objs, "16", f"스토퍼 {i} 끝"), m.one(objs, "16", f"플랩 {i}")
        x0, x1 = le["x"] + le["sx"] / 2, ri["x"] - ri["sx"] / 2
        out.append(Flap(x0, x1, le["z"] - le["sz"] / 2, le["z"] + le["sz"] / 2, a["x"], a["y"], st["x"] + st["sx"] / 2 - x0, fl["sy"], (x1 - x0 - fl["sx"]) / 2))
    return out


def area(f: Flap, deg: float) -> float:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    cover = lambda r: (r - f.gap) * c + f.t / 2 * s   # noqa: E731
    return max(0.0, f.wide - cover(f.wide) - f.lip) * (f.L - 2 * f.lip) + max(0.0, f.narrow - cover(f.narrow)) * f.L


def need_area(q: float, dp: float) -> float:
    return q / 3600 / (CD * math.sqrt(2 * dp / RHO)) * 1e4


def flow(a_cm2: float, dp: float) -> float:
    return CD * a_cm2 * 1e-4 * math.sqrt(2 * dp / RHO) * 3600


def duct_dp(q: float) -> float:
    v = q / 3600 / (A_DUCT * 1e-4)
    return K_DUCT * 0.5 * RHO * v * v


def torque(f: Flap, dp: float) -> tuple[float, float]:
    """닫힌 문을 누르는 힘 (치우친 축, 끝에 경첩을 달았다면) · g·cm."""
    a, b, L = f.wide - f.gap, f.narrow - f.gap, f.L - 2 * f.gap
    return dp * L / 100 * (a * a - b * b) / 2 * 1e-4 / G_CM, dp * L / 100 * (a + b) ** 2 / 2 * 1e-4 / G_CM


def spread(fl: list[Flap], w: float, dep: float) -> tuple[float, float]:
    rs = []
    for i in range(int(w * 4) + 1):
        for j in range(int(dep * 4) + 1):
            x, z = i / 4, -dep / 2 + j / 4
            rs.append(min(math.hypot(max(f.x0 - x, 0, x - f.x1), max(f.z0 - z, 0, z - f.z1)) for f in fl))
    return max(rs), math.fsum(rs) / len(rs)


def report(fl: list[Flap], w: float, dep: float) -> str:
    f, n, f1 = fl[0], len(fl), m.f1
    tot = lambda a, fs=fl: f1(math.fsum(area(x, a) for x in fs))    # noqa: E731
    up = lambda a: f1(max(0.0, f.ay + (f.wide - f.gap) * math.sin(math.radians(a)) + f.t / 2 * math.cos(math.radians(a)) - Y_FLOOR))   # noqa: E731
    far, mean = spread(fl, w, dep)
    leak = n * f.gap * (f.L + 2 * f.narrow)
    return "\n".join([
        "### 표 1. 바람 양과 필요한 구멍 넓이\n",
        m.md_table(["재순환 바람 (m³/h)", "B에서 내려오는 속도 (m/s)", "관 14 × 4 손실 (Pa)", "필요 넓이, 5Pa (cm²)", "10Pa (cm²)", "15Pa (cm²)"],
                   [[q, f"{q / 3600 / (w * dep * 1e-4):.2f}", f1(duct_dp(q)), *(f1(need_area(q, p)) for p in (5, 10, 15))] for q in (15, 20, 30, 40)]),
        "\n### 표 2. 여는 각도와 열린 넓이\n",
        m.md_table(["각도", f"{n}개 합 (cm²)", f"{n - 1}개만 (cm²)", "넓은 쪽 끝이 바닥 위로 (cm)"], [[f"{a}°", tot(a), tot(a, fl[1:]), up(a)] for a in (0, 20, 30, 45, 60, 70, 80)]),
        "\n### 표 3. 닫힌 문을 누르는 힘 (1개)\n",
        m.md_table(["B와 C의 압력 차", "치우친 축 (g·cm)", "끝에 경첩을 달았다면 (g·cm)"], [[f"{p}Pa", *(f"{v:.1f}" for v in torque(f, p))] for p in (5, 10, 15, 30)]),
        f"\n- 구멍 합 {f1(n * (f.x1 - f.x0) * f.L)}cm², 관 14 × 4 넓이 {f1(A_DUCT)}cm²",
        f"- 바닥에서 가장 가까운 구멍까지: 가장 먼 곳 {f1(far)}cm, 평균 {f1(mean)}cm",
        f"- 닫혔을 때 새는 틈 (스토퍼 없는 좁은 쪽) 약 {f1(leak)}cm² → 10Pa에서 약 {f1(flow(leak, 10))}m³/h. C로 가서 다시 HEPA를 지나요."])


# ── 그림 ──
def section(sh: d.Sheet, objs: list[dict], f: Flap, ox: float, oy: float, deg: float, S: float) -> None:
    """앞에서 자른 모습 · (ox, oy) = 구멍 왼쪽 끝, 바닥 윗면."""
    X = lambda x: ox + (x - f.x0) * S          # noqa: E731
    Y = lambda y: oy + (Y_FLOOR - y) * S       # noqa: E731

    def cut(q: dict, fill: str) -> None:
        sh.rect(X(q["x"] - q["sx"] / 2), Y(q["y"] + q["sy"] / 2), q["sx"] * S, q["sy"] * S, fill)
    for side in ("왼쪽", "오른쪽"):
        cut(m.one(objs, "16", f"문틀 1 {side}"), "#d9b98a")
    for a, b in ((f.x0 - 1.5, f.x0), (f.x1, f.x1 + 1.3)):
        sh.rect(X(a), Y(Y_FLOOR), (b - a) * S, 0.5 * S, "#e9e4d6")
    cut(m.one(objs, "16", "스토퍼 1 끝"), "#e8590c")
    cut(m.one(objs, "16", "스펀지 1 끝"), "#ffd43b")
    cx, cy, a, b = X(f.ax), Y(f.ay), (f.wide - f.gap) * S, (f.narrow - f.gap) * S
    sh.raw(f'<g transform="rotate({deg} {cx:.1f} {cy:.1f})">')
    sh.rect(cx - a, cy - f.t / 2 * S, a, f.t * S, "#74c0fc")
    sh.rect(cx, cy - f.t / 2 * S, b, f.t * S, "#d0ebff")
    sh.raw("</g>")
    sh.circle(cx, cy, 0.17 * S, d.INK)


def side_view(sh: d.Sheet, objs: list[dict], f: Flap, ox: float, oy: float, S: float) -> None:
    """축을 따라 자른 옆모습 (플랩 1 · 왼쪽이 뒤, 오른쪽이 앞)."""
    sv, ear, horn = (m.one(objs, "16", n) for n in ("서보 1 SG90", "서보 1 귀", "서보 1 혼"))
    axis, flap = m.one(objs, "16", "축 1"), m.one(objs, "16", "플랩 1")
    zb = sv["z"] - sv["sz"] / 2
    Z = lambda z: ox + (z - zb) * S            # noqa: E731
    Y = lambda y: oy + (Y_FLOOR - y) * S       # noqa: E731
    blue = "#4263eb"

    def box(za: float, zc: float, ya: float, yc: float, fill: str) -> None:
        sh.rect(Z(za), Y(yc), (zc - za) * S, (yc - ya) * S, fill)
    box(zb - 0.6, f.z0, Y_FLOOR - 0.5, Y_FLOOR, "#e9e4d6")
    box(f.z1, f.z1 + 1.2, Y_FLOOR - 0.5, Y_FLOOR, "#e9e4d6")
    for side in ("뒤", "앞"):
        q = m.one(objs, "16", f"문틀 1 {side}")
        box(q["z"] - q["sz"] / 2, q["z"] + q["sz"] / 2, q["y"] - q["sy"] / 2, q["y"] + q["sy"] / 2, "#d9b98a")
    box(flap["z"] - flap["sz"] / 2, flap["z"] + flap["sz"] / 2, flap["y"] - flap["sy"] / 2, flap["y"] + flap["sy"] / 2, "#74c0fc")
    top = sv["y"] + sv["sy"] / 2
    box(zb, zb + sv["sz"], top, Y_FLOOR - 0.5, "#ffd43b")
    box(zb, zb + sv["sz"], sv["y"] - sv["sy"] / 2, top, blue)
    box(ear["z"] - ear["sz"] / 2, ear["z"] + ear["sz"] / 2, ear["y"] - ear["sy"] / 2, ear["y"] + ear["sy"] / 2, "#2b46b8")
    h0 = horn["z"] - horn["sy"] / 2
    box(h0, h0 + horn["sy"], horn["y"] - horn["sz"] / 2, horn["y"] + horn["sz"] / 2, "#ffffff")
    a0 = axis["z"] - axis["sy"] / 2
    box(a0, a0 + axis["sy"], f.ay - 0.15, f.ay + 0.15, d.INK)
    sh.text(Z(zb + 0.9), Y(sv["y"]) + 1, "SG90", 16, "#fff", "middle", 700)
    sh.text(Z(flap["z"]), Y(f.ay) + 40, "플랩 1", 16, d.INK, "middle", 700)
    sh.text(Z(flap["z"]), Y(Y_FLOOR) - 14, "B 청정 구역", 15, d.BLUE, "middle", 700)
    sh.text(Z(zb + 0.9), Y(Y_FLOOR) - 14, "바닥판 5T", 14, d.GRAY, "middle")
    low = Y(6.0)
    for x, y0, tx, t in ((Z(h0 + 0.3), Y(6.3), Z(h0 + 0.3), "혼 (팔은 0.6까지 자름)"), (Z(f.z1 + 0.25), Y(6.3), Z(f.z1 + 0.25), "문틀, 축 구멍")):
        sh.path([(x, y0), (x, low + 16)], d.GRAY, 1.4)
        sh.text(tx, low + 32, t, 14, d.INK, "middle")


def draw(doc: dict) -> tuple[d.Sheet, float]:
    objs = doc["objects"]
    fl = read(objs)
    f, f1 = fl[0], m.f1
    B = m.zone(objs, "B 청정 구역")
    sh = d.Sheet("리턴플랩_도면", 1000, "리턴 플랩 3개: 청정 구역 바닥에서 공기를 내보내는 문", d.caption(doc["rev"], "단위 cm", "이 문을 열고 닫아 차압을 맞춰요"))
    S, oy = 48.0, 270.0
    for ox, deg, t in ((130, 0, "① 닫힘"), (630, 70, "② 열림 (70°)")):
        sh.head(ox - 100, 124, t)
        section(sh, objs, f, ox, oy, deg, S)
        for yy, zone, how in ((oy - 128, "B 청정 구역", "압력 높음"), (oy + 146, "C 하부 리턴", "압력 낮음")):
            sh.text(ox + 6 * S + 70, yy, zone, 15, d.BLUE, "end", 700)
            sh.text(ox + 6 * S + 70, yy + 20, how, 14, d.GRAY, "end")
    ox, cx = 130.0, 130 + f.wide * S
    for i in range(4):
        sh.arrow([(ox + 20 + i * 37, 196), (ox + 20 + i * 37, 284)], d.RED, 4)
    for i in range(3):
        sh.arrow([(cx + 24 + i * 40, 212), (cx + 24 + i * 40, 284)], "#e67700", 2.4)
    sh.text(ox - 100, 160, "압력이 위에서 누름", 15, d.RED, weight=600)
    y = oy + 116
    for a, b, t, c in ((ox, cx, f"넓은 쪽 {f1(f.wide)}", d.RED), (cx, ox + 6 * S, f"좁은 쪽 {f1(f.narrow)}", "#c25e00")):
        for x in (a + 2, b - 2):
            sh.path([(x, y - 7), (x, y + 7)], c, 1.8)
        sh.path([(a + 2, y), (b - 2, y)], c, 1.8)
        sh.text((a + b) / 2, y + 18, t, 15, c, "middle", 600)
    sh.para(ox - 100, y + 52, ("넓은 쪽이 더 세게 눌려서 저절로 닫혀요.", "주황 스토퍼와 노란 스펀지가 받쳐 줘요."), 16)
    ox = 630.0
    cx = ox + f.wide * S
    sh.arrow([(ox + 40, 160), (ox + 56, 372)], d.BLUE, 5)
    sh.arrow([(cx + 92, 160), (cx + 92, 372)], d.BLUE, 5)
    sh.para(ox - 100, y + 52, ("양쪽을 미는 힘이 거의 지워져서", "작은 서보(SG90)로도 움직여요."), 16)
    # 축을 따라 자른 옆모습
    y0 = y + 128
    sh.rule(y0 - 24)
    sh.head(30, y0 + 6, "③ 서보 자리: 축을 따라 자른 옆모습 (왼쪽이 뒤, 오른쪽이 앞)")
    side_view(sh, objs, f, 70.0, y0 + 66, S)
    sh.dots(610, y0 + 50, ("플랩마다 SG90 1개, 모두 3개예요.", "바닥 밑에 눕혀서 축과 일직선으로 둬요.", "노란 1mm 틈은 두꺼운 양면테이프예요.", "혼과 꼬치를 이어 플랩을 돌려요.", "선은 C를 지나 뒤판 구멍으로 나가요."), 15)
    # 바닥 위에서 본 모습
    y0 += 252
    sh.rule(y0 - 24)
    sh.head(30, y0 + 6, "④ 청정 구역 바닥을 위에서 본 모습 (24 × 20)")
    s, dep = 24.0, B["sz"]
    fx, fy = 60.0, y0 + 60
    X = lambda x: fx + x * s                    # noqa: E731
    Z = lambda z: fy + (z + dep / 2) * s        # noqa: E731
    sh.text(X(12), fy - 16, "뒷벽", 14, d.GRAY, "middle")
    sh.rect(X(0), Z(-10), 24 * s, dep * s, "#f7f4ea", d.INK, 2.6)
    door = m.one(objs, "15", "문틀 턱 (위)")
    hz = door["z"] - door["sz"] / 2
    r = 10 * s
    sh.raw(f'<path d="M{X(24):.1f} {Z(hz):.1f}h{-r:.1f}A{r:.1f} {r:.1f} 0 0 0 {X(24):.1f} {Z(hz + 10):.1f}Z" fill="#ffe3e3" stroke="{d.RED}" stroke-width="1.5" stroke-dasharray="7 5"/>')
    sh.para(X(20.3), Z(-0.5), ("안쪽 문이", "도는 자리"), 15, d.RED, "middle")
    for i, (q, pin) in enumerate(zip(fl, ("D27", "D38", "D39")), 1):
        sv = m.one(objs, "16", f"서보 {i} SG90")
        sh.rect(X(sv["x"] - sv["sx"] / 2), Z(sv["z"] - sv["sz"] / 2), sv["sx"] * s, sv["sz"] * s, "#dbe4ff", "#4263eb", 1.6, 0, "5 4")
        sh.text(X(sv["x"]), Z(sv["z"]), "SG90", 14, "#2b46b8", "middle", 700)
        sh.rect(X(q.x0), Z(q.z0), q.wide * s, q.L * s, "#74c0fc")
        sh.rect(X(q.ax), Z(q.z0), q.narrow * s, q.L * s, "#d0ebff")
        sh.path([(X(q.ax), Z(q.z0) - 9), (X(q.ax), Z(q.z1) + 7)], d.INK, 4)
        sh.text(X((q.x0 + q.ax) / 2), Z((q.z0 + q.z1) / 2) - 10, f"플랩 {i}", 16, d.INK, "middle", 700)
        sh.text(X((q.x0 + q.ax) / 2), Z((q.z0 + q.z1) / 2) + 12, pin, 14, d.INK, "middle")
    # 바닥 가까이 있는 센서
    s6, arm, brd = m.one(objs, "S6"), m.one(objs, "S1", "뒷벽 팔"), m.one(objs, "S1", "센서 받침판")
    pm, port = m.one(objs, "S7", "받침대"), m.center(m.one(objs, "S9", "포트 → 청정"))
    sh.rect(X(s6["x"] - s6["sx"] / 2), Z(s6["z"] - s6["sz"] / 2), s6["sx"] * s, s6["sz"] * s, "#e67700", "none", op=0.9)
    sh.text(X(s6["x"]), Z(s6["z"]), "S6", 14, "#fff", "middle", 700)
    sh.text(X(s6["x"]) - 42, Z(s6["z"]) - 34, "MQ-135", 14, "#b35c00", "middle")
    for q in (arm, brd):
        sh.rect(X(q["x"] - q["sx"] / 2), Z(q["z"] - q["sz"] / 2), q["sx"] * s, max(q["sz"] * s, 6), "#0b5563", "none")
    sh.text(X(brd["x"]) + 54, Z(brd["z"]) + 2, "S1 · S2", 14, d.TEAL, weight=600)
    sh.circle(X(pm["x"]), Z(pm["z"]), 7, d.PURPLE)
    sh.text(X(pm["x"]) - 12, Z(pm["z"]) + 1, "S7 PM-G7 받침대", 14, d.PURPLE, "end", 600)
    sh.circle(X(port[0]), Z(-10), 5, d.PINK)
    sh.text(X(port[0]) + 10, fy - 16, "S9 SDP810 구멍", 14, d.PINK, weight=600)
    sh.rect(X(0) - 8, Z(-8.5), 8, 7 * s, d.BLUE, "none")
    sh.text(X(0.4), Z(-8), "재순환 관 (바닥 밑)", 14, d.BLUE)
    sh.text(X(12), Z(10) + 18, "정면", 14, d.GRAY, "middle")
    # 오른쪽 숫자
    rx = X(24) + 34
    a70 = math.fsum(area(q, 70) for q in fl)
    off, edge = torque(f, 15)
    far, _ = spread(fl, B["sx"], dep)
    sh.head(rx, fy + 6, "크기", 17)
    yy = sh.dots(rx, fy + 36, (f"구멍 {f1(f.x1 - f.x0)} × {f1(f.L)}, {len(fl)}개", f"문 {f1(f.x1 - f.x0 - 2 * f.gap)} × {f1(f.L - 2 * f.gap)}, 우드락 5T", "축: 나무 꼬치 Ø3mm", "파란 점선: SG90 (바닥 밑)",
                               f"70°에서 열린 넓이 {f1(a70)}cm²", f"  (관은 {f1(A_DUCT)}cm²)"), 15)
    sh.head(rx, yy + 16, "이렇게 정한 까닭", 17)
    sh.dots(rx, yy + 46, ("압력이 문을 닫는 쪽으로 밀어요.", "  서보가 멈춰도 안 열려요.", f"15Pa에서 누르는 힘 {f1(off)}g·cm.", f"  끝에 경첩이면 {f1(edge)}g·cm.",
                          "하나가 고장 나도 둘을 80°로", "  열면 37.6cm²가 나와요.", f"어디서든 {f1(far)}cm 안에 구멍이", "  있어 고르게 빠져요."), 15)
    end = Z(10) + 44
    sh.text(30, end + 8, "넓이와 힘은 계산값이에요. 조립한 뒤 SDP810 값으로 다시 맞춰요.", 14, d.GRAY)
    return sh, end + 34


def main() -> None:
    ap = argparse.ArgumentParser(description="리턴 플랩 그림과 계산")
    ap.add_argument("--out", type=Path, default=d.OUT)
    ap.add_argument("--table", action="store_true", help="계산 표도 출력")
    a = ap.parse_args()
    doc = m.load_doc()
    if a.table:
        b = m.zone(doc["objects"], "B 청정 구역")
        print(report(read(doc["objects"]), b["sx"], b["sz"]))
    sh, h = draw(doc)
    print(sh.save(h, a.out))


if __name__ == "__main__":
    main()
