#!/usr/bin/env python3
"""그림 그리기 도우미 — 모든 도면이 같은 글꼴, 글자 크기, 색, 화살표를 쓰게 해요.

Sheet에 그리고 save()하면 SVG가 나와요. 글자 자리를 기억해 두었다가 problems()가 알려 줘요.
  · 겹친 글자 · 그림 밖으로 나간 글자 · 너무 작은 글자 (폭 1000px 기준 12px 아래)
PNG와 PDF는 make_all.py가 만들어요. 표준 라이브러리만 써요.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, Sequence

OUT = Path(__file__).resolve().parents[3] / "docs" / "images"
FONT = "'Noto Sans KR','Noto Sans CJK KR','Apple SD Gothic Neo','Malgun Gothic','WenQuanYi Zen Hei',sans-serif"
INK, GRAY, LINE = "#212529", "#5c636a", "#ced4da"
RED, ORANGE, GREEN, BLUE, PURPLE, TEAL, PINK = "#d02b2b", "#d9580a", "#2b8a3e", "#1864ab", "#6741d9", "#0b7285", "#c2255c"
MIN_PX = 12.0       # 폭 1000px로 볼 때 가장 작은 글자


def esc(t: object) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tw(t: str, size: float) -> float:
    """글자 폭 어림 (px). 한글 1칸, 그 밖은 0.58칸."""
    return size * math.fsum(1.0 if ord(c) > 0x2E80 or c in "①②③④⑤⑥⑦⑧⑨⑩→←↔↑↓★●" else 0.4 if c in " .,:·'()|" else 0.6 for c in t)


def n1(v: float) -> str:
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


class Sheet:
    def __init__(self, name: str, w: int, title: str, sub: str = "", big: float = 26) -> None:
        self.name, self.w, self.title, self.o = name, w, title, []
        self.boxes: list[tuple[float, float, float, float, str]] = []
        self.small: list[str] = []
        self.y = 24.0
        if title:
            self.text(30, 38, title, big, weight=700)
            self.y = 62.0
            if sub:
                self.text(30, 68, sub, 15, GRAY)
                self.y = 92.0

    # ── 글자 ──
    def text(self, x: float, y: float, t: str, size: float = 15, fill: str = INK, anchor: str = "start", weight: int = 400, halo: bool = False) -> None:
        w = tw(t, size) * (1.04 if weight >= 600 else 1)
        x0 = x - (0 if anchor == "start" else w if anchor == "end" else w / 2)
        self.boxes.append((x0, y - size * 0.5, x0 + w, y + size * 0.5, t))
        if size * 1000 / self.w < MIN_PX - 1e-6:
            self.small.append(t)
        h = ' stroke="#fff" stroke-width="4" stroke-linejoin="round" paint-order="stroke"' if halo else ""
        if halo:
            self.o.append(f'<text x="{n1(x)}" y="{n1(y + size * 0.36)}" text-anchor="{anchor}" font-size="{n1(size)}" font-weight="{weight}" fill="#fff"{h}>{esc(t)}</text>')
        self.o.append(f'<text x="{n1(x)}" y="{n1(y + size * 0.36)}" text-anchor="{anchor}" font-size="{n1(size)}" font-weight="{weight}" fill="{fill}">{esc(t)}</text>')

    def para(self, x: float, y: float, lines: Iterable[str], size: float = 15, fill: str = INK, anchor: str = "start", weight: int = 400, gap: float = 1.5) -> float:
        for t in lines:
            self.text(x, y, t, size, fill, anchor, weight)
            y += size * gap
        return y

    def dots(self, x: float, y: float, lines: Iterable[str], size: float = 15, gap: float = 1.7) -> float:
        """점 목록 · 한 줄이 두 칸 띄고 시작하면 앞줄에 이어진 줄."""
        for t in lines:
            if not t.startswith("  "):
                self.circle(x + 4, y, 3, INK)
            self.text(x + 16, y, t.strip(), size)
            y += size * gap
        return y

    # ── 도형 ──
    def rect(self, x: float, y: float, w: float, h: float, fill: str = "#fff", stroke: str = INK, sw: float = 1.2, rx: float = 0, dash: str = "", op: float = 1) -> None:
        self.o.append(f'<rect x="{n1(x)}" y="{n1(y)}" width="{n1(w)}" height="{n1(h)}" rx="{n1(rx)}" fill="{fill}" fill-opacity="{op:g}" stroke="{stroke}" stroke-width="{sw:g}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def circle(self, x: float, y: float, r: float, fill: str = "#fff", stroke: str = "none", sw: float = 1.2) -> None:
        self.o.append(f'<circle cx="{n1(x)}" cy="{n1(y)}" r="{n1(r)}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:g}"/>')

    def poly(self, pts: Sequence[tuple[float, float]], fill: str = "#fff", stroke: str = INK, sw: float = 1, op: float = 1, dash: str = "", so: float = 1) -> None:
        p = " ".join(f"{n1(x)},{n1(y)}" for x, y in pts)
        self.o.append(f'<polygon points="{p}" fill="{fill}" fill-opacity="{op:g}" stroke="{stroke}" stroke-width="{sw:g}" stroke-opacity="{so:g}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def path(self, pts: Sequence[tuple[float, float]], color: str = INK, sw: float = 2, dash: str = "", close: bool = False, round_: float = 0) -> None:
        """꺾은 선 · round_ = 꺾이는 곳 둥글기."""
        d = f"M{n1(pts[0][0])} {n1(pts[0][1])}"
        for i in range(1, len(pts)):
            x, y = pts[i]
            if round_ and i < len(pts) - 1:
                a, b = _toward((x, y), pts[i - 1], round_), _toward((x, y), pts[i + 1], round_)
                d += f"L{n1(a[0])} {n1(a[1])}Q{n1(x)} {n1(y)} {n1(b[0])} {n1(b[1])}"
            else:
                d += f"L{n1(x)} {n1(y)}"
        self.o.append(f'<path d="{d}{"Z" if close else ""}" fill="none" stroke="{color}" stroke-width="{sw:g}" stroke-linejoin="round" stroke-linecap="butt"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def raw(self, s: str) -> None:
        self.o.append(s)

    def arrow(self, pts: Sequence[tuple[float, float]], color: str = INK, sw: float = 3, dash: str = "", round_: float = 0, both: bool = False) -> None:
        """끝에 화살촉이 있는 꺾은 선."""
        h = 5 + 2.4 * sw
        pts = list(pts)
        tips = [(pts[-1], pts[-2])] + ([(pts[0], pts[1])] if both else [])
        pts[-1] = _toward(pts[-1], pts[-2], h * 0.8)
        if both:
            pts[0] = _toward(tips[1][0], tips[1][1], h * 0.8)
        self.path(pts, color, sw, dash, round_=round_)
        for (x1, y1), (x0, y0) in tips:
            a = math.atan2(y1 - y0, x1 - x0)
            p = [(x1, y1)] + [(x1 - h * math.cos(a + s * 0.42), y1 - h * math.sin(a + s * 0.42)) for s in (1, -1)]
            self.o.append(f'<polygon points="{" ".join(n1(u) + "," + n1(v) for u, v in p)}" fill="{color}"/>')

    # ── 묶음 ──
    def num(self, x: float, y: float, t: str, r: float = 11, fill: str = "#fff", color: str = INK, stroke: str = INK, size: float = 0) -> None:
        """번호 동그라미 (긴 번호는 알약 모양)."""
        size = size or (13 if r <= 11 else r * 1.05)
        w = max(2 * r, tw(t, size) + 10)
        self.rect(x - w / 2, y - r, w, 2 * r, fill, stroke, 1.3, r)
        self.text(x, y, t, size, color, "middle", 700)

    def box(self, x: float, y: float, w: float, h: float, lines: Sequence[str], fill: str = "#fff", stroke: str = INK, size: float = 14, anchor: str = "middle", rx: float = 6, dash: str = "", color: str = INK) -> None:
        """글자가 든 네모 · 첫 글자가 *면 굵게."""
        self.rect(x, y, w, h, fill, stroke, 1.3, rx, dash)
        lh = size * 1.42
        yy = y + h / 2 - (len(lines) - 1) * lh / 2
        tx = x + w / 2 if anchor == "middle" else x + 10
        for ln in lines:
            b = ln.startswith("*")
            self.text(tx, yy, ln.lstrip("*"), size, color, anchor, 700 if b else 400)
            if tw(ln.lstrip("*"), size) > w - 4:
                self.small.append("상자보다 긴 글: " + ln)
            yy += lh

    def head(self, x: float, y: float, t: str, size: float = 19) -> None:
        self.text(x, y, t, size, INK, "start", 700)

    def rule(self, y: float, x0: float = 30, x1: float | None = None) -> None:
        self.path([(x0, y), (x1 or self.w - 30, y)], LINE, 1.5)

    # ── 끝 ──
    def problems(self, h: float) -> list[str]:
        out = [f"작은 글자: {t}" if not t.startswith("상자") else t for t in self.small]
        b = self.boxes
        for i, p in enumerate(b):
            if p[0] < 2 or p[2] > self.w - 2 or p[1] < 2 or p[3] > h - 2:
                out.append(f"그림 밖 글자: {p[4]}")
            for q in b[i + 1:]:
                if min(p[2], q[2]) - max(p[0], q[0]) > 1.5 and min(p[3], q[3]) - max(p[1], q[1]) > 1.5:
                    out.append(f"겹친 글자: {p[4]} ↔ {q[4]}")
        return out

    def svg(self, h: float) -> str:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{h:.0f}" viewBox="0 0 {self.w} {h:.0f}" font-family="{FONT}">\n'
                f"<title>{esc(self.title or self.name)}</title>\n" f'<rect width="{self.w}" height="{h:.0f}" fill="#ffffff"/>\n' + "\n".join(self.o) + "\n</svg>\n")

    def save(self, h: float, out: Path = OUT) -> Path:
        for p in self.problems(h):
            print(f"  [확인] {self.name}: {p}")
        path = Path(out) / f"{self.name}.svg"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.svg(h), encoding="utf-8", newline="\n")
        return path


def _toward(p: tuple[float, float], q: tuple[float, float], d: float) -> tuple[float, float]:
    """p에서 q 쪽으로 d만큼 간 자리 (반을 넘지 않음)."""
    n = math.dist(p, q) or 1.0
    k = min(d, n / 2) / n
    return p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k


def caption(rev: dict, *rest: str) -> str:
    return " · ".join([rev["ver"], rev["date"], *rest])
