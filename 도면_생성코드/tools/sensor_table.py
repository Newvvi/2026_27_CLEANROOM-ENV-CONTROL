#!/usr/bin/env python3
"""센서 그림 — 센서 15개가 어디에 있고, 무슨 부품이고, 어느 핀인지 한 장으로 → 도면_생성코드/svg/센서_자리_도면.svg

이름 = 종류-자리 (역할). 색이 같으면 같은 종류예요. 목적과 보정 방법은 구조/센서_자리와_보정.md에 있어요.
센서 번호와 이름은 3D 설계(design.json)와 맞는지 보고, 다르면 멈춰요. 자리도 3D에서 읽어요.
실행: python3 도면_생성코드/tools/sensor_table.py [--out 그림을 둘 폴더]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import draw as d
import model as m
from overview import View

# (종류, 한 줄 설명, [(번호, 이름, 부품, 핀)])
GROUPS = [
    ("온습도", "S1이 기준, S2 ~ S4는 S1 옆에서 맞춤", [
        ("S1", "온습도·기압-청정 (메인)", "AHT20+BMP280", "파이 GPIO2 · 3"), ("S2", "온습도-청정 (예비)", "DHT11", "Mega D23"),
        ("S3", "온습도-HEPA 앞 (감시)", "DHT11", "Mega D36"), ("S4", "온습도-외기 (비교)", "DHT11", "Mega D40")]),
    ("가스", "S5와 S6을 비교", [("S5", "가스-외기 (기준)", "MQ-135", "Mega A2"), ("S6", "가스-청정 (비교)", "MQ-135", "Mega A4")]),
    ("먼지", "S7과 S8을 비교", [("S7", "먼지-청정 (메인)", "PM-G7", "Mega D17"), ("S8", "먼지-외기 (비교)", "PPD42NS", "Mega D25")]),
    ("차압", "안쪽이 바깥보다 높은지", [("S9", "차압-청정↔외기", "SDP810", "Mega D20 · D21")]),
    ("사람", "에어샤워실에 사람이 있는지", [("S10", "사람-에어샤워실", "HC-SR04", "Mega D34 · D35")]),
    ("방열판", "TEC1-12706을 끌 때를 앎", [("S11", "방열판-제습", "NTC MF5A-3", "Mega A0"), ("S12", "방열판-재가열", "NTC MF5A-3", "Mega A1")]),
    ("누수", "물이 새면 가습을 멈춤", [("S13", "누수-가습실", "구리선 2가닥", "Mega A3")]),
    ("문 닫힘", "문이 정말 닫혔는지", [("S14", "문 닫힘-바깥문", "은박지 접점", "Mega D22"), ("S15", "문 닫힘-안쪽 문", "은박지 접점", "Mega D24")]),
]
HIDE = {"0", "11", "6", "21", "23", "24", "26", "27", "28", "2", "30", "31", "31-2", "31-3", "32"}   # 센서 자리를 볼 때 필요 없는 것


def check(objs: list[dict]) -> dict[str, dict]:
    """번호 → 배지 물체 · 이름이 다르면 멈춤."""
    want = {i: f"{i} {n}" for _, _, rows in GROUPS for i, n, _, _ in rows}
    have = {m.part_id(o): o for o in objs if o.get("badge") and m.part_id(o).startswith("S")}
    bad = [(k, want.get(k), have.get(k, {}).get("badge")) for k in sorted(set(want) | set(have)) if want.get(k) != have.get(k, {}).get("badge")]
    if bad:
        raise SystemExit(f"센서 이름이 3D 설계와 달라요 (번호, 이 표, 3D): {bad}")
    return have


def draw(doc: dict) -> tuple[d.Sheet, float]:
    objs = m.visible(doc)
    have = check(objs)
    n = len(have)
    sh = d.Sheet("센서_자리_도면", 1000, f"센서 {n}개의 자리와 핀", d.caption(doc["rev"], "앞에서 본 모습", "색이 같으면 같은 종류"))
    v = View(False, 36, 150, 0, 79, 8.3)
    v.draw(sh, [o for o in objs if m.part_id(o) not in HIDE and not m.part_id(o).startswith("S") and "넘침" not in o["name"]], 0.3)
    for t, x, y in (("A 상류 챔버", 12, 64), ("분배 공간", 12, 32.5), ("B 청정 구역", 7, 25.5), ("C 하부 리턴", 12, 2), ("D 에어샤워실", 31, 26.5)):
        px, py = v.at((x, y, 0))
        sh.text(px, py, t, 14, d.GRAY, "middle", 700, halo=True)
    # 점 → 번호 (사람이 읽기 좋은 자리로 직접 정함, cm)
    off = {"S1": (-2.8, 3.4), "S2": (1.6, 3.8), "S3": (0, 3.4), "S4": (2.6, 2.6), "S5": (-2.2, 3.4), "S6": (-0.6, 3.4), "S7": (-3.8, 1.2), "S8": (-3.6, 0.8), "S9": (2.9, 2), "S10": (2.4, 3),
           "S11": (3.6, 1.8), "S12": (3.8, -1.8), "S13": (-0.8, -3.8), "S14": (4.4, 0.2), "S15": (-0.4, -3.6)}
    for sid, o in have.items():
        x, y = v.at(m.center(o))
        dx, dy = off[sid]
        cx, cy = x + dx * v.s, y - dy * v.s
        sh.path([(x, y), (cx, cy)], o["color"] if sid not in ("S14", "S15") else d.GRAY, 2)
        sh.circle(x, y, 5, o["color"], "#fff", 1.5)
        dark = sid in ("S1", "S7", "S8", "S9", "S10", "S13", "S5", "S6")
        sh.num(cx, cy, sid, 13 if sid != "S1" else 15, o["color"], "#fff" if dark else d.INK, "#fff" if dark else d.INK, 14)
    # 표
    x, y = 446.0, 118.0
    for g, why, rows in GROUPS:
        c = have[rows[0][0]]["color"] if g != "온습도" else have["S2"]["color"]
        sh.rect(x, y - 9, 18, 18, c, "none", 0, 4)
        sh.text(x + 26, y, g, 17, weight=700)
        sh.text(x + 36 + d.tw(g, 17), y, why, 14, d.GRAY)
        y += 25
        for sid, name, part, pin in rows:
            main = sid == "S1"
            if main:
                sh.rect(x + 20, y - 12, 514, 24, "#e3f4f7", "none", 0, 4)
            sh.text(x + 28, y, sid, 14, weight=700)
            sh.text(x + 66, y, name, 14, weight=700 if main else 400)
            sh.text(x + 258, y, part, 14)
            sh.text(x + 392, y, pin, 14)
            y += 24
        y += 12
    base = v.at((0, 0, 0))[1]
    sh.text(30, base + 24, "S1만 라즈베리파이 4에, 나머지는 Mega 2560에 이어요", 14, d.GRAY)
    return sh, max(y, base + 50)


def main() -> None:
    ap = argparse.ArgumentParser(description="센서 그림")
    ap.add_argument("--out", type=Path, default=d.OUT)
    a = ap.parse_args()
    sh, h = draw(m.load_doc())
    print(sh.save(h, a.out))


if __name__ == "__main__":
    main()
