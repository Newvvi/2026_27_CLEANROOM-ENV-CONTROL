#!/usr/bin/env python3
"""리턴 플랩 (16 · B 바닥 ↔ C 하부 리턴) 계산 + 설명 그림 — 설계 v4부터.

구조 (박지원 12/22): 축을 가운데에서 한쪽으로 3mm 치우치게 → B 기압이 넓은 쪽을 눌러 저절로 닫히는 쪽으로 밀림 → 밀리는 쪽(C)에 스토퍼
개수 · 구멍 크기 · 바닥 배치는 💡 제안 (박지원 "임의로 우선 편성") · 공기 파트 확인 필요
기준 · 가정 (모두 추정이며 조립 뒤 SDP810으로 다시 잼)
  - 유량식 Q = Cd · A · √(2ΔP/ρ) · Cd 0.62 (얇은 구멍) · ρ 1.2
  - 재순환 관 안지름 7cm 손실 = K · ½ρv² · K 3.5 (입구 1 + 꺾임 2번 + 출구 1 어림)
  - 열린 넓이 = 구멍을 위에서 내려다봤을 때 플랩 · 스토퍼가 가리지 않는 넓이 (보수적으로 작게 잡음)
  - HEPA 압력 손실 값이 없어서 실제 유량은 모름 → 15 ~ 40 m³/h 범위로 봄 (확인 필요)
실행: python3 hardware/design/tools/return_flap.py [--design 파일] [--out docs/images]  → 표(마크다운) + return_flap_<버전>.svg
담당: 박지원 (integration) · 2026-12-22 · 표준 라이브러리만 · 🌬 임건우(공기 · 청정) 확인 필요
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import model as m
from overview import FONT, circle, esc, text

RHO, CD, K_DUCT, D_DUCT = 1.2, 0.62, 3.5, 7.0
G_CM = 9.80665e-5          # 1 g·cm = 9.80665e-5 N·m
SG90_STALL = 1800.0        # g·cm (4.8V 표기 1.8kgf·cm)


@dataclass
class Flap:
    x0: float; x1: float; z0: float; z1: float   # noqa: E702  구멍
    ax: float; ay: float                          # noqa: E702  축
    lip: float
    t: float
    gap: float

    @property
    def L(self) -> float:
        return self.z1 - self.z0

    @property
    def wide(self) -> float:      # 축 ~ 구멍 왼쪽 끝
        return self.ax - self.x0

    @property
    def narrow(self) -> float:
        return self.x1 - self.ax


def read(objs: list[dict]) -> list[Flap]:
    axes = [o for o in m.by_part(objs, "16") if o["name"].startswith("축 ")]
    if not axes:
        raise SystemExit("이 설계에는 치우친 축 플랩이 없어요 (v4부터)")
    out = []
    for i, a in enumerate(axes, 1):
        le, ri = m.one(objs, "16", f"문틀 {i} 왼쪽"), m.one(objs, "16", f"문틀 {i} 오른쪽")
        st, fl = m.one(objs, "16", f"스토퍼 {i} 끝"), m.one(objs, "16", f"플랩 {i}")
        x0, x1 = le["x"] + le["sx"] / 2, ri["x"] - ri["sx"] / 2
        out.append(Flap(x0, x1, le["z"] - le["sz"] / 2, le["z"] + le["sz"] / 2, a["x"], a["y"],
                        st["x"] + st["sx"] / 2 - x0, fl["sy"], (x1 - x0 - fl["sx"]) / 2))
    return out


def area(f: Flap, deg: float) -> float:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    cover = lambda r: (r - f.gap) * c + f.t / 2 * s   # noqa: E731
    return (max(0.0, f.wide - cover(f.wide) - f.lip) * (f.L - 2 * f.lip) + max(0.0, f.narrow - cover(f.narrow)) * f.L)


def need_area(q: float, dp: float) -> float:
    return q / 3600 / (CD * math.sqrt(2 * dp / RHO)) * 1e4


def flow(a_cm2: float, dp: float) -> float:
    return CD * a_cm2 * 1e-4 * math.sqrt(2 * dp / RHO) * 3600


def duct_dp(q: float) -> float:
    v = q / 3600 / (math.pi * (D_DUCT / 200) ** 2)
    return K_DUCT * 0.5 * RHO * v * v


def torque(f: Flap, dp: float) -> tuple[float, float]:
    """(치우친 축, 같은 크기를 끝 경첩으로 할 때) g·cm · 닫힌 상태에서 누르는 힘."""
    a, b, L = f.wide - f.gap, f.narrow - f.gap, f.L - 2 * f.gap
    off = dp * L / 100 * (a * a - b * b) / 2 * 1e-4 / G_CM
    edge = dp * L / 100 * (a + b) ** 2 / 2 * 1e-4 / G_CM
    return off, edge


def spread(fl: list[Flap], w: float, d: float) -> tuple[float, float]:
    far = tot = n = 0.0
    for i in range(int(w * 4) + 1):
        for j in range(int(d * 4) + 1):
            x, z = i / 4, -d / 2 + j / 4
            r = min(math.hypot(max(f.x0 - x, 0, x - f.x1), max(f.z0 - z, 0, z - f.z1)) for f in fl)
            far, tot, n = max(far, r), tot + r, n + 1
    return far, tot / n


def report(fl: list[Flap], w: float, d: float) -> str:
    f, n, f1 = fl[0], len(fl), m.f1
    duct = math.pi * D_DUCT ** 2 / 4
    out = ["### 표 1 · 바람 양과 필요한 구멍 넓이\n",
           m.md_table(["재순환 바람 (m³/h)", "B에서 내려오는 속도 (m/s)", f"관 Ø{f1(D_DUCT)} 손실 (Pa)", "필요 넓이 · 5Pa", "10Pa", "15Pa (cm²)"],
                      [[q, f"{q / 3600 / (w * d * 1e-4):.2f}", f1(duct_dp(q)), *(f1(need_area(q, p)) for p in (5, 10, 15))] for q in (15, 20, 30, 40)]),
           "\n### 표 2 · 여는 각도와 열린 넓이\n",
           m.md_table(["각도", f"{n}개 합 (cm²)", f"{n - 1}개만 (1개 고장)", "넓은 쪽 끝이 바닥 위로 (cm)"],
                      [[f"{a}°", f1(sum(area(x, a) for x in fl)), f1(sum(area(x, a) for x in fl[1:])),
                        f1(max(0.0, f.ay + (f.wide - f.gap) * math.sin(math.radians(a)) + f.t / 2 * math.cos(math.radians(a)) - Y_FLOOR))]
                       for a in (0, 20, 30, 45, 60, 70, 80)]),
           "\n### 표 3 · 문을 누르는 힘 (닫힌 상태 · 1개)\n",
           m.md_table(["B와 C의 기압 차", "치우친 축 (g·cm)", "끝 경첩이었다면 (g·cm)"],
                      [[f"{p}Pa", f"{torque(f, p)[0]:.1f}", f"{torque(f, p)[1]:.1f}"] for p in (5, 10, 15, 30)])]
    far, mean = spread(fl, w, d)
    leak = n * f.gap * (f.L + 2 * f.narrow)
    out.append(f"\n- 구멍 합 {f1(n * (f.x1 - f.x0) * f.L)}cm² · 관 Ø{f1(D_DUCT)} 넓이 {f1(duct)}cm²\n"
               f"- 고르게 빠지는 정도: 바닥에서 가장 가까운 구멍까지 가장 먼 곳 {f1(far)}cm · 평균 {f1(mean)}cm\n"
               f"- 닫혔을 때 새는 틈(스토퍼 없는 좁은 쪽) 약 {f1(leak)}cm² → 10Pa에서 약 {f1(flow(leak, 10))} m³/h · C로 가서 다시 HEPA를 지나므로 밖으로 새지 않음")
    return "\n".join(out)


# ---------- 그림 ----------
INK, RED, BLUE, GRAY = "#212529", "#c92a2a", "#1864ab", "#495057"
Y_FLOOR = 8.0


def rect(x, y, w, h, fill, extra="") -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" {extra}/>'


def arrow(x0, y0, x1, y1, color, w=4) -> str:
    a = math.atan2(y1 - y0, x1 - x0)
    h = 4 * w
    p = [(x1, y1)] + [(x1 - h * math.cos(a + s * 0.45), y1 - h * math.sin(a + s * 0.45)) for s in (1, -1)]
    return (f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1 - 0.7 * h * math.cos(a):.1f}" y2="{y1 - 0.7 * h * math.sin(a):.1f}" stroke="{color}" stroke-width="{w}"/>'
            f'<polygon points="{" ".join(f"{u:.1f},{v:.1f}" for u, v in p)}" fill="{color}"/>')


def section(objs, f: Flap, ox: float, oy: float, deg: float, S: float = 52) -> list[str]:
    """앞에서 자른 모습 · (ox, oy) = 구멍 왼쪽 · 바닥 윗면."""
    X = lambda x: ox + (x - f.x0) * S          # noqa: E731
    Y = lambda y: oy + (Y_FLOOR - y) * S       # noqa: E731
    o = []
    el = [q for q in m.by_part(objs, "16")]
    for q in el:
        if q["name"] in ("문틀 1 왼쪽", "문틀 1 오른쪽"):
            o.append(rect(X(q["x"] - q["sx"] / 2), Y(q["y"] + q["sy"] / 2), q["sx"] * S, q["sy"] * S, "#d9b98a", f'stroke="{INK}"'))
    for a, b in ((f.x0 - 1.5, f.x0), (f.x1, f.x1 + 1.3)):
        o.append(rect(X(a), Y(Y_FLOOR), (b - a) * S, 0.5 * S, "#e9e4d6", f'stroke="{INK}"'))
    st, sp = m.one(objs, "16", "스토퍼 1 끝"), m.one(objs, "16", "스펀지 1 끝")
    o.append(rect(X(st["x"] - st["sx"] / 2), Y(st["y"] + st["sy"] / 2), st["sx"] * S, st["sy"] * S, "#e8590c", f'stroke="{INK}"'))
    o.append(rect(X(sp["x"] - sp["sx"] / 2), Y(sp["y"] + sp["sy"] / 2), sp["sx"] * S, sp["sy"] * S, "#ffd43b", f'stroke="{INK}" stroke-width="0.8"'))
    cx, cy = X(f.ax), Y(f.ay)
    a, b = (f.wide - f.gap) * S, (f.narrow - f.gap) * S
    o.append(f'<g transform="rotate({deg} {cx:.1f} {cy:.1f})">'
             + rect(cx - a, cy - f.t / 2 * S, a, f.t * S, "#74c0fc", f'stroke="{INK}"')
             + rect(cx, cy - f.t / 2 * S, b, f.t * S, "#d0ebff", f'stroke="{INK}"') + "</g>")
    o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{0.15 * S:.1f}" fill="{INK}"/>')
    return o


def svg(objs: list[dict], fl: list[Flap], ver: str) -> str:
    f, W, f1 = fl[0], 1080, m.f1
    B = m.zone(objs, "B 청정 구역")
    wb, dep = B["sx"], B["sz"]
    o: list[str] = []
    t = lambda x, y, s, z=22, c=INK, a="start", w=400: o.append(text(x, y, s, z, c, a, w))   # noqa: E731
    t(40, 48, f"리턴 플랩 {ver} · 축을 3mm 치우치게 + 아래 스토퍼", 34, w=700)
    t(40, 90, "청정 구역(B) 바닥에서 하부 리턴(C)으로 공기를 내보내는 문 · 앞에서 자른 모습 · 단위 cm", 20, GRAY)
    # ① 닫힘
    oy = 300
    for ox, deg, title in ((150, 0, "① 닫힘"), (670, 70, "② 열림 (70°)")):
        t(ox - 100, 140, title, 28, w=700)
        o += section(objs, f, ox, oy, deg)
    S = 52
    ox = 150
    cx = ox + f.wide * S
    for i in range(4):
        o.append(arrow(ox + 22 + i * 40, 208, ox + 22 + i * 40, 318, RED, 5))
    for i in range(3):
        o.append(arrow(cx + 26 + i * 44, 208, cx + 26 + i * 44, 318, "#f08c00", 3))
    t(ox - 100, 185, "B 기압이 위에서 누름", 21, RED, w=600)
    y = oy + 135
    for a, b, s, c in ((ox, cx, f"넓은 쪽 {f1(f.wide)}", RED), (cx, ox + 6 * S, f"좁은 쪽 {f1(f.narrow)}", "#e67700")):
        o.append(f'<path d="M{a + 2:.1f} {y - 8}v16M{a + 2:.1f} {y}H{b - 2:.1f}M{b - 2:.1f} {y - 8}v16" stroke="{c}" stroke-width="2" fill="none"/>')
        t((a + b) / 2, y + 24, s, 20, c, "middle", 600)
    t(ox - 100, y + 82, "넓은 쪽이 더 세게 눌려서 저절로 닫힘", 23, w=600)
    t(ox - 100, y + 112, "주황 스토퍼 + 노란 스펀지가 받쳐 더 안 밀림", 21, GRAY)
    ox = 670
    cx = ox + f.wide * S
    o.append(arrow(ox + 45, 175, ox + 60, 420, BLUE, 6))
    o.append(arrow(cx + 95, 175, cx + 95, 420, BLUE, 6))
    t(ox - 10, 185, "B → C 바람", 21, BLUE, "end", 600)
    t(ox - 100, y + 82, "양쪽에 미는 힘이 거의 서로 지워짐", 23, w=600)
    t(ox - 100, y + 112, "넓은 쪽은 B로, 좁은 쪽은 C로 돌아감", 21, GRAY)
    # ③ 바닥 위에서 본 모습
    Y0 = 590
    o.append(f'<line x1="40" y1="{Y0 - 22}" x2="{W - 40}" y2="{Y0 - 22}" stroke="#ced4da" stroke-width="2"/>')
    t(40, Y0 + 14, "③ B 바닥을 위에서 본 모습 (24 × 20 · 우드락 5T 한 장)", 28, w=700)
    s = 26.0
    fx, fy = 70, Y0 + 76
    X = lambda x: fx + x * s                    # noqa: E731
    Z = lambda z: fy + (z + dep / 2) * s        # noqa: E731
    t(X(wb / 2), fy - 20, "뒷벽", 18, GRAY, "middle")
    o.append(rect(X(0), Z(-dep / 2), wb * s, dep * s, "#f4f0e4", f'stroke="{INK}" stroke-width="3"'))
    door = m.one(objs, "15", "문")
    hz, r = -4.5, 10.0
    o.append(f'<path d="M{X(wb)} {Z(hz)}L{X(wb - r)} {Z(hz)}A{r * s} {r * s} 0 0 0 {X(wb)} {Z(hz + r)}Z" fill="#ffe3e3" stroke="{RED}" stroke-width="1.5" stroke-dasharray="7 5"/>')
    t(X(wb - 4.7), Z(-0.6), "안쪽 자동문이", 18, RED, "middle")
    t(X(wb - 4.7), Z(0.4), "도는 자리", 18, RED, "middle")
    pins = ("D27", "D38", "D39")
    for i, q in enumerate(fl, 1):
        sv = m.one(objs, "16", f"서보 {i} SG90")
        o.append(rect(X(sv["x"] - sv["sx"] / 2), Z(sv["z"] - sv["sz"] / 2), sv["sx"] * s, sv["sz"] * s, "none", f'stroke="{GRAY}" stroke-width="2" stroke-dasharray="6 4"'))
        t(X(sv["x"]), Z(sv["z"]), "SG90", 15, GRAY, "middle")
        o.append(rect(X(q.x0), Z(q.z0), q.wide * s, q.L * s, "#74c0fc", f'stroke="{INK}" stroke-width="1.5"'))
        o.append(rect(X(q.ax), Z(q.z0), q.narrow * s, q.L * s, "#d0ebff", f'stroke="{INK}" stroke-width="1.5"'))
        o.append(f'<line x1="{X(q.ax)}" y1="{Z(q.z0) - 12}" x2="{X(q.ax)}" y2="{Z(q.z1) + 8}" stroke="{INK}" stroke-width="5"/>')
        t(X((q.x0 + q.ax) / 2), Z((q.z0 + q.z1) / 2) - 12, f"플랩 {i}", 20, INK, "middle", 700)
        t(X((q.x0 + q.ax) / 2), Z((q.z0 + q.z1) / 2) + 14, pins[i - 1], 18, INK, "middle")
    pm = m.one(objs, "S7", "받침대")
    o.append(f'<circle cx="{X(pm["x"])}" cy="{Z(pm["z"])}" r="8" fill="{INK}"/>')
    t(X(pm["x"]) - 14, Z(pm["z"]) + 1, "PM-G7 받침대", 17, INK, "end")
    o.append(rect(X(0) - 8, Z(-8.5), 8, 7 * s, BLUE))
    t(X(0.4), Z(-5.6), "재순환 관", 17, BLUE)
    t(X(0.4), Z(-4.7), "(바닥 밑 C)", 17, BLUE)
    t(X(wb / 2), Z(dep / 2) + 26, "정면 (앞)", 18, GRAY, "middle")
    # 오른쪽 숫자
    rx = X(wb) + 34
    a70, a80 = sum(area(q, 70) for q in fl), sum(area(q, 80) for q in fl)
    off, edge = torque(f, 15)
    far, mean = spread(fl, wb, dep)
    lines = [("정한 값 (💡 제안)".replace("💡 ", ""), 1), (f"문 {len(fl)}개 · 구멍 6 × 5", 0), (f"문짝 {f1(f.x1 - f.x0 - 2 * f.gap)} × {f1(f.L - 2 * f.gap)} · 5T", 0),
             (f"70°에서 열린 넓이 {f1(a70)}cm²", 0), (f"(관 Ø7 = {f1(math.pi * 49 / 4)}cm²보다 넓음)", 2), ("축: 나무 꼬치 Ø3mm", 0), ("스토퍼는 아래 한 곳만", 0),
             ("SG90은 바닥 밑에 붙임", 0)]
    yy = fy + 16
    for s_, k in lines:
        t(rx, yy, s_, 24 if k == 1 else 20 if k == 0 else 17, INK if k != 2 else GRAY, w=700 if k == 1 else 400)
        yy += 42 if k == 1 else 36
    # ④ 설명
    Y1 = fy + dep * s + 74
    o.append(f'<line x1="40" y1="{Y1 - 20}" x2="{W - 40}" y2="{Y1 - 20}" stroke="#ced4da" stroke-width="2"/>')
    t(40, Y1 + 16, "④ 왜 이렇게 했나", 28, w=700)
    why = [
        "문이 밀리는 문제: B 기압이 C보다 높아서 문은 늘 아래로 눌려요. 넓은 쪽 아래에 스토퍼를 두면 거기서 멈춰요.",
        f"바람 저항 문제: 축 양쪽이 같이 눌려 힘이 지워져요. 15Pa에서 끝 경첩이면 {f1(edge)}g·cm, 이 구조는 {f1(off)}g·cm예요.",
        "3개인 이유: 하나가 고장 나도 둘을 80°까지 열면 관 넓이만큼 나와요. 서보 핀과 보드도 그대로 써요.",
        f"앞 2개, 뒤 1개인 이유: 바닥 어디서든 구멍이 {f1(far)}cm 안에 있어 공기가 한쪽으로만 쏠리지 않아요.",
        "서보는 문이 스펀지에 닿는 각도에서 멈춰요. 더 밀면 서보가 뜨거워져요.",
        "숫자는 계산값이에요. 조립한 뒤 SDP810 기압 센서로 다시 재요.",
    ]
    yy = Y1 + 62
    for i, line in enumerate(why, 1):
        o.append(circle(56, yy, str(i)))
        t(76, yy, line, 19.5)
        yy += 37
    H = yy + 12
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H:.0f}" viewBox="0 0 {W} {H:.0f}" font-family="{esc(FONT)}">',
                      f'<rect width="{W}" height="{H:.0f}" fill="#ffffff"/>', *o, "</svg>"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--design", type=Path, default=m.DESIGN_LATEST)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[3] / "docs" / "images")
    a = ap.parse_args()
    doc = json.loads(a.design.read_text(encoding="utf-8"))
    objs = doc["objects"]
    fl = read(objs)
    B = m.zone(objs, "B 청정 구역")
    ver = m.version(doc)
    print(f"<!-- return_flap.py · {a.design.name} -->\n")
    print(report(fl, B["sx"], B["sz"]))
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"return_flap_{ver}.svg").write_text(svg(objs, fl, ver), encoding="utf-8")


if __name__ == "__main__":
    main()
