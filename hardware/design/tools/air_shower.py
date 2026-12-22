#!/usr/bin/env python3
"""에어샤워실 평면 + 문 순서 · 안내 LED 설명 그림 (설계 v4부터) — 자리는 설계 JSON에서 읽고 순서는 air-shower.md 3장(v0.3 💡)과 같아요.

실행: python3 hardware/design/tools/air_shower.py [--design 파일] [--out docs/images]  → air_shower_<버전>.svg
담당: 박지원 (integration) · 2026-12-22 · 표준 라이브러리만
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import model as m
from overview import FONT, esc, text

W, H = 1080, 1700
INK, GRAY, RED, GREEN, BLUE = "#212529", "#495057", "#e03131", "#2f9e44", "#1864ab"
LED = {"W": ("#ffffff", "흰"), "G": (GREEN, "초록"), "R": (RED, "빨강")}
# (하는 일, 안쪽 문, 바깥문, 안쪽 LED, 바깥 LED)
ENTER = [
    ("바깥 RFID에 카드를 댐", "닫힘", "닫힘", "R", "G"),
    ("바깥문이 열림 · 노란 자리에 섬", "닫힘", "열림", "R", "G"),
    ("바깥문이 닫힘 · 초음파로 다시 확인", "닫힘", "닫힘", "R", "R"),
    ("바람을 붐 · 3초 쉬며 먼지를 뺌", "닫힘", "닫힘", "R", "R"),
    ("안쪽 문이 열림 · 청정 구역으로 감", "열림", "닫힘", "R", "R"),
    ("비었는지 확인하고 닫음 · 카드 = 안", "닫힘", "닫힘", "W", "W"),
]
EXIT = [
    ("정면의 나가기 RFID에 카드를 댐", "닫힘", "닫힘", "G", "R"),
    ("안쪽 문이 열림 · 노란 자리에 섬", "열림", "닫힘", "G", "R"),
    ("안쪽 문이 닫힘 · 초음파로 다시 확인", "닫힘", "닫힘", "R", "R"),
    ("바깥문이 열림 · 밖으로 감 (바람 없음)", "닫힘", "열림", "R", "R"),
    ("비었는지 확인하고 닫음 · 카드 = 밖", "닫힘", "닫힘", "W", "W"),
]


def plan(objs: list[dict], ox: float, oy: float, s: float) -> list[str]:
    """D와 B 오른쪽 끝을 위에서 본 모습 · x 오른쪽 · z 아래(정면)."""
    o: list[str] = []
    new = m.has(objs, "20", "노즐 구멍")   # v4.1부터: 팬이 뒷벽 밖 상자에 있음
    px = lambda x: ox + (x - 17) * s   # noqa: E731
    pz = lambda z: oy + (z + (20 if new else 10)) * s   # noqa: E731

    def rect(b: dict, fill: str, op: float = 1, stroke: str = INK) -> None:
        o.append(f'<rect x="{px(b["x"] - b["sx"] / 2):.1f}" y="{pz(b["z"] - b["sz"] / 2):.1f}" width="{b["sx"] * s:.1f}" height="{b["sz"] * s:.1f}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}"/>')

    o.append(f'<rect x="{px(17):.1f}" y="{pz(-10):.1f}" width="{7 * s:.1f}" height="{20 * s:.1f}" fill="#e7f5ff"/>')
    o.append(f'<rect x="{px(24):.1f}" y="{pz(-10):.1f}" width="{14 * s:.1f}" height="{20 * s:.1f}" fill="#fff4e6"/>')
    o.append(f'<path d="M{px(17):.1f} {pz(-10):.1f}H{px(38):.1f}V{pz(10):.1f}H{px(17):.1f}" fill="none" stroke="{INK}" stroke-width="4"/>')
    o.append(f'<path d="M{px(24):.1f} {pz(-10):.1f}V{pz(10):.1f}" stroke="{INK}" stroke-width="4"/>')
    fan = m.one(objs, "20", "P12 Pro")
    if new:
        p20 = m.by_part(objs, "20")
        for b in p20:
            if b["name"].startswith(("상자 왼판", "상자 오른판", "필터 틀 왼쪽", "필터 틀 오른쪽")):
                rect(b, "#e9c46a")
            elif b["name"].startswith("받침 띠") and "쪽" in b["name"]:
                rect(b, "#f4e3b5")
        rect(fan, "#74c0fc")
        zs = [b for b in p20 if b["name"].startswith("필터 주름")]
        o.append(f'<path d="M' + "L".join(f'{px(b["x"]):.1f} {pz(b["z"] + (b["sz"] / 2 if i % 2 else -b["sz"] / 2)):.1f}' for i, b in enumerate(zs)) + '" fill="none" stroke="#868e96" stroke-width="3"/>')
        for x in sorted({b["x"] for b in p20 if b["name"].startswith("노즐 구멍")}):
            o.append(f'<path d="M{px(x - 0.5):.1f} {pz(-10):.1f}H{px(x + 0.5):.1f}" stroke="#fff" stroke-width="5"/>')
            o.append(f'<path d="M{px(x):.1f} {pz(-9.7):.1f}V{pz(-7.2):.1f}m-5 -9l5 9l5 -9" fill="none" stroke="{BLUE}" stroke-width="2.5"/>')
        o.append(text(px(23.6), pz(-18), "필터 (갈아 끼움)", 17, INK, "end", 600))
        o.append(text(px(23.6), pz(-14.25), "에어샤워 팬", 17, INK, "end", 600))
        o.append(text(px(23.6), pz(-11.5), "빈 공간 3cm", 17, INK, "end", 600))
        o.append(text(px(33.6), pz(-8.6), "구멍 25개", 17, BLUE, "start", 600))
        for b in m.by_part(objs, "19"):
            if b["name"].startswith("배기 그릴"):
                o.append(f'<path d="M{px(38):.1f} {pz(b["z"] - b["sz"] / 2):.1f}V{pz(b["z"] + b["sz"] / 2):.1f}" stroke="#e8590c" stroke-width="9"/>')
        o.append(text(px(38.5), pz(-7.4), "배기 그릴 (벽 아래)", 17, "#e8590c", "start", 600))
        o.append(text(px(38.8), pz(5.2), "배기 그릴", 17, "#e8590c", "start", 600))
    else:
        hole = m.one(objs, "20", "흡입구")
        rect(fan, "#74c0fc")
        o.append(f'<path d="M{px(hole["x"] - hole["sx"] / 2):.1f} {pz(-10):.1f}H{px(hole["x"] + hole["sx"] / 2):.1f}" stroke="#74c0fc" stroke-width="6"/>')
        o.append(text(px(31), pz(-8.7), "에어샤워 팬 · 바로 뒤 흡입구 Ø11", 17, INK, "middle", 600))
    # 문 자리와 문이 도는 자리 (안쪽 문은 B 쪽 · 바깥문은 D 쪽으로 열림 · 경첩 z −4.5 쪽)
    for x, c, lab in ((24, RED, "안쪽 문"), (38, RED, "바깥문")):
        r = 10 * s
        o.append(f'<path d="M{px(x):.1f} {pz(-5):.1f}V{pz(5):.1f}A{r:.1f} {r:.1f} 0 0 1 {px(x) - r * (0.7 if x == 24 else 1):.1f} {pz(-5) + r * (0.714 if x == 24 else 0):.1f}" fill="none" stroke="{c}" stroke-width="1.5" stroke-dasharray="6 5"/>')
        o.append(f'<path d="M{px(x):.1f} {pz(-5):.1f}V{pz(5):.1f}" stroke="{c}" stroke-width="7"/>')
    o.append(text(px(23.5), pz(-3.6), "안쪽 문", 18, RED, "end", 700))
    o.append(text(px(38.5), pz(-3.6), "바깥문", 18, RED, "start", 700))
    st = next(b for b in objs if "서는 자리" in b["name"] or "서는 자리" in b["part"] and b["type"] == "box")
    rect(st, "#ffd43b", 0.9)
    o.append(text(px(st["x"]), pz(st["z"]) - 11, "서는", 18, INK, "middle", 700))
    o.append(text(px(st["x"]), pz(st["z"]) + 11, "자리", 18, INK, "middle", 700))
    us = m.one(objs, "S10")
    o.append(f'<path d="M{px(us["x"]):.1f} {pz(8.4):.1f}L{px(us["x"] - 2.2):.1f} {pz(1):.1f}H{px(us["x"] + 2.8):.1f}Z" fill="#0b7285" fill-opacity="0.12"/>')
    rect(us, "#0b7285")
    o.append(text(px(29.4), pz(9.2), "초음파 HC-SR04", 17, "#0b7285", "start", 600))
    for pid, nm, lab, dx, dy, an in (("18", "RFID", "들어가기 RFID", 0.7, 0, "start"), ("18-2", "RFID", "나가기 RFID (정면 바깥)", 0, 1.3, "middle")):
        b = m.one(objs, pid, nm)
        rect(b, "#5f3dc4")
        o.append(text(px(b["x"] + dx), pz(b["z"] + dy), lab, 18, "#5f3dc4", an, 700))
    for nm, lab, dx, an in (("RGB LED #2", "LED", -0.8, "end"), ("RGB LED #3", "LED", 1.0, "start")):
        b = m.one(objs, "26", nm)
        o.append(f'<circle cx="{px(b["x"] + (-0.5 if dx < 0 else 0.6)):.1f}" cy="{pz(b["z"]):.1f}" r="11" fill="{GREEN}" stroke="#fff" stroke-width="3"/>')
        o.append(text(px(b["x"] + dx) + (-6 if dx < 0 else 6), pz(b["z"]), lab, 18, GREEN, an, 700))
    o.append(text(px(18.2), pz(8.8), "청정 구역 B", 18, BLUE, "start", 700))
    return o


def side(objs: list[dict], ox: float, oy: float, s: float) -> tuple[list[str], float]:
    """바람 길 · 옆에서 자른 모습 (왼쪽이 뒤) · v4.1부터."""
    o: list[str] = []
    pz = lambda z: ox + (z + 20) * s    # noqa: E731
    py = lambda y: oy + (24 - y) * s    # noqa: E731

    def rect(b: dict, fill: str, stroke: str = INK, op: float = 1) -> None:
        o.append(f'<rect x="{pz(b["z"] - b["sz"] / 2):.1f}" y="{py(b["y"] + b["sy"] / 2):.1f}" width="{b["sz"] * s:.1f}" height="{b["sy"] * s:.1f}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}"/>')

    o.append(f'<rect x="{pz(-10):.1f}" y="{py(24):.1f}" width="{20 * s:.1f}" height="{16 * s:.1f}" fill="#fff4e6"/>')
    p19, p20 = m.by_part(objs, "19"), m.by_part(objs, "20")
    for b in p20:
        if b["name"].startswith("팬 상자 다리판 왼쪽"):
            rect(b, "#f4e3b5")
        elif b["name"].startswith(("상자 위판", "상자 아래판", "필터 틀 위", "필터 틀 아래")):
            rect(b, "#e9c46a")
        elif b["name"].startswith(("받침 띠 위", "받침 띠 아래")):
            rect(b, "#f4e3b5")
        elif b["name"] == "P12 Pro":
            rect(b, "#74c0fc")
        elif b["name"] == "필터 주름 1":
            rect(b, "#ced4da")
    for b in p19:
        if b["name"].startswith("바닥판"):
            rect(b, "#868e96")
        elif b["name"].startswith("배기 그릴"):
            rect(b, "#ffd8a8", "#e8590c")
            o.append(text(pz(b["z"]), py(b["y"]), "배기", 17, "#e8590c", "middle", 700))
    o.append(f'<path d="M{pz(-10):.1f} {py(24):.1f}V{py(0):.1f}M{pz(10):.1f} {py(24):.1f}V{py(0):.1f}" stroke="{INK}" stroke-width="5"/>')
    o.append(f'<path d="M{pz(-20):.1f} {py(-2):.1f}H{pz(12):.1f}" stroke="{GRAY}" stroke-width="3"/>')
    ys = sorted({b["y"] for b in p20 if b["name"].startswith("노즐 구멍")})
    for y in ys:
        o.append(f'<path d="M{pz(-10):.1f} {py(y + 0.5):.1f}V{py(y - 0.5):.1f}" stroke="#fff" stroke-width="7"/>')
        o.append(f'<path d="M{pz(-10.8):.1f} {py(y):.1f}H{pz(-2.2):.1f}m-9 -5l9 5l-9 5" fill="none" stroke="{BLUE}" stroke-width="2.5"/>')
    st = m.one(objs, "19", "서는 자리")
    o.append(f'<rect x="{pz(st["z"] - 1.6):.1f}" y="{py(20):.1f}" width="{3.2 * s:.1f}" height="{12 * s:.1f}" rx="14" fill="#ffd43b" fill-opacity="0.55" stroke="#f08c00" stroke-dasharray="6 5"/>')
    o.append(text(pz(st["z"]), py(14), "사람", 18, INK, "middle", 700))
    o.append(f'<path d="M{pz(3):.1f} {py(17):.1f}C{pz(6):.1f} {py(17):.1f} {pz(7.6):.1f} {py(16):.1f} {pz(7.6):.1f} {py(13.2):.1f}m-5 -9l5 9l5 -9" fill="none" stroke="#e8590c" stroke-width="2.5"/>')
    for z, y, t in ((-18, 22.3, "필터"), (-14.25, 22.3, "팬"), (-11.5, 22.3, "빈 공간")):
        o.append(text(pz(z), py(y), t, 17, INK, "middle", 600))
    o.append(f'<path d="M{pz(-20) - 34:.1f} {py(14.5):.1f}H{pz(-20) - 4:.1f}m-9 -5l9 5l-9 5" fill="none" stroke="{BLUE}" stroke-width="2.5"/>')
    o.append(text(pz(0), py(22.6), "에어샤워실", 18, BLUE, "middle", 700))
    o.append(text(pz(0), py(4), "바닥 아래는 막힌 빈칸", 17, GRAY, "middle"))
    return o, py(-2)


def steps(y: float, title: str, sub: str, rows: list[tuple]) -> tuple[list[str], float]:
    o = [text(40, y, title, 28, INK, "start", 700), text(40, y + 34, sub, 19, GRAY)]
    y += 74
    for x, t in ((655, "안쪽 문"), (755, "바깥문"), (870, "안쪽 LED"), (985, "바깥 LED")):
        o.append(text(x, y, t, 19, GRAY, "middle", 600))
    y += 34
    for i, (t, a, b, l2, l3) in enumerate(rows, 1):
        if i % 2:
            o.append(f'<rect x="32" y="{y - 21}" width="{W - 64}" height="42" rx="6" fill="#f1f3f5"/>')
        o.append(f'<circle cx="58" cy="{y}" r="15" fill="{INK}"/>' + text(58, y, str(i), 18, "#fff", "middle", 700))
        o.append(text(86, y, t, 22, INK))
        for x, v in ((655, a), (755, b)):
            o.append(text(x, y, v, 21, "#c92a2a" if v == "열림" else GRAY, "middle", 700 if v == "열림" else 400))
        for x, v in ((870, l2), (985, l3)):
            c, n = LED[v]
            o.append(f'<circle cx="{x - 26}" cy="{y}" r="12" fill="{c}" stroke="{INK}" stroke-width="1.5"/>' + text(x - 6, y, n, 20, INK))
        y += 42
    return o, y


def svg(objs: list[dict], ver: str) -> str:
    o = [text(40, 48, f"에어샤워 {ver} · 문 순서와 안내 LED", 34, INK, "start", 700),
         text(40, 90, "버튼은 모형 안에 못 누르니 카드 리더 두 개를 모두 바깥면에 둠 · 제안", 21, GRAY)]
    o.append(text(40, 140, "① 위에서 본 자리", 28, INK, "start", 700))
    new = m.has(objs, "20", "노즐 구멍")
    o += plan(objs, 60, 180, 24)
    x = 790
    o.append(text(x, 250, "LED 색 (각 문 위)", 22, INK, "start", 700))
    for i, (c, a, b) in enumerate((("#fff", "흰", "카드를 대세요"), (GREEN, "초록", "들어가세요"), (RED, "빨강", "기다리세요"), (RED, "빨강 깜빡", "사람이 확인해야 함"))):
        y = 292 + i * 38
        o.append(f'<circle cx="{x + 12}" cy="{y}" r="12" fill="{c}" stroke="{INK}" stroke-width="1.5"' + (' stroke-dasharray="4 4"' if i == 3 else "") + "/>")
        o.append(text(x + 34, y, f"{a}: {b}", 19, INK))
    for i, t in enumerate(("문을 향해 걸어오는", "사람에게만 초록.", "반대로 나오는 중이면", "문이 열려 있어도 빨강.")):
        o.append(text(x, 462 + i * 27, t, 19, GRAY))
    y0, num = 780, "②③④"
    if new:
        y0, num = 1000, "③④⑤"
        o.append(text(40, y0, "② 바람이 지나가는 길 (옆에서 자른 모습)", 28, INK, "start", 700))
        o.append(text(40, y0 + 34, "밖 → 필터 → 팬 → 빈 공간 3cm → 구멍 25개 → 사람 → 벽 아래 배기 그릴 → 밖", 19, GRAY))
        a, y0 = side(objs, 84, y0 + 66, 19)
        o += a
        for i, (t, b) in enumerate((("필터", "남는 HEPA, 없으면"), ("", "마스크 필터를 주름 접어 씀"), ("빈 공간", "바람이 구멍마다"), ("", "고르게 나오게 함"), ("배기", "바깥문 양옆 벽 아래 2개"), ("", "실제처럼 바닥 높이에서 뺌"),
                                    ("크기", "사람이 들어가는 방이 아니라"), ("", "공정 순서를 보여 주는 모형"))):
            yy = 1100 + i * 30 + (i // 2) * 18
            if t:
                o.append(text(712, yy, t, 20, INK, "start", 700))
            o.append(text(800, yy, b, 19, GRAY))
        y0 += 56
    a, y = steps(y0, f"{num[0]} 들어갈 때", "밖 → 에어샤워실 → 청정 구역", ENTER)
    o += a
    a, y = steps(y + 24, f"{num[1]} 나갈 때", "청정 구역 → 에어샤워실 → 밖", EXIT)
    o += a
    y += 24
    o.append(text(40, y, f"{num[2]} 꼬이지 않게 하는 규칙", 28, INK, "start", 700))
    for i, t in enumerate(("두 문은 절대 같이 안 열림. 한쪽이 다 닫히고 1.5초 뒤에 다른 쪽을 엶.",
                           "문이 닫힌 뒤 한 번 더 확인. 아무도 없으면 바람 없이 그 문을 다시 엶.",
                           "못 나간 사람이 있으면 바깥문을 열어 두고 빨강을 깜빡임. 가두지 않음.",
                           "순서 도중에 온 나가기 카드는 기억했다가 먼저 처리함.",
                           "초음파가 고장 나면 사람이 있다고 보고 새로 들이지 않음.")):
        yy = y + 44 + i * 36
        o.append(f'<circle cx="56" cy="{yy}" r="5" fill="{INK}"/>' + text(74, yy, t, 21, INK))
    h = y + 44 + 5 * 36 + 10
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h:.0f}" viewBox="0 0 {W} {h:.0f}" font-family="{esc(FONT)}">'
            f'<title>에어샤워 문 순서와 안내 LED (설계 {ver})</title><rect width="{W}" height="{h:.0f}" fill="#fff"/>' + "\n".join(o) + "</svg>\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--design", type=Path, default=m.DESIGN_LATEST)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[3] / "docs" / "images")
    a = ap.parse_args()
    objs, ver = m.load(a.design), m.version(json.loads(a.design.read_text(encoding="utf-8")))
    p = a.out / f"air_shower_{ver}.svg"
    p.write_text(svg(objs, ver), encoding="utf-8")
    print(p)


if __name__ == "__main__":
    main()
