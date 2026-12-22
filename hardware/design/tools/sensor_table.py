#!/usr/bin/env python3
"""센서 이름표 한 장 (이름 · 부품 · 핀 · 자리 · 목적 · 짝 · 뺀 센서 · 보정 방법) — 설계 v4.1부터.

이름 = 종류-자리(역할) · 같은 색 = 같은 종류 = 서로 비교하고 함께 보정 · 까닭과 계산은 parts/integration/sensors.md
센서 이름과 개수는 설계 JSON과 맞는지 확인하고, 다르면 멈춤.
실행: python3 hardware/design/tools/sensor_table.py [--design 파일] [--out docs/images]  → sensor_table_<버전>.svg + 표(마크다운)
담당: 박지원 (integration) · 2026-12-22 · 표준 라이브러리만
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import model as m
from overview import FONT, esc, text, tw

# (종류, 짝 · 보정, [(이름, 부품, 핀, 자리, 목적, 옛 이름)])
GROUPS = [
    ("온습도", "S1이 기준 · S2 ~ S4는 S1 옆에 모아 함께 보정한 뒤 제자리로", [
        ("S1 온습도·기압-청정 (메인 · 기준)", "AHT20+BMP280", "파이 GPIO2 · GPIO3 (3.3V)", "작업 높이 한가운데", "결과로 쓰는 온도 · 습도 · 기압", "S1-2"),
        ("S2 온습도-청정 (예비)", "DHT11", "메가 D23", "메인 바로 옆", "파이나 메인이 멈추면 메가가 대신 씀", "S2"),
        ("S3 온습도-HEPA 앞 (감시)", "DHT11", "메가 D36", "A 챔버 바닥 · 팬 판 위", "너무 습하거나 뜨거운 공기가 HEPA로 가기 전에 알기", "S6"),
        ("S4 온습도-외기 (비교)", "DHT11", "메가 D40", "윗면 · 외기 흡입구 옆", "들어오는 바깥 공기와 안쪽을 비교", "S5"),
    ]),
    ("가스", "S5와 S6을 바깥 공기에 나란히 두고 한 번 맞춘 뒤 비교", [
        ("S5 가스-외기 (기준)", "MQ-135", "메가 A2", "윗면 · 외기 흡입구 옆", "안쪽 가스가 바깥보다 높은지 볼 때 기준", "S13 · MQ①"),
        ("S6 가스-청정 (비교)", "MQ-135", "메가 A4", "B 바닥 · 리턴 플랩 3 옆", "안에서 생긴 가스 알기 (HEPA는 가스를 못 거름)", "S15 · MQ③"),
    ]),
    ("먼지", "S7과 S8 비교 · 부품이 달라서 숫자가 아니라 줄어든 정도를 봄", [
        ("S7 먼지-청정 (메인)", "PM-G7", "메가 D17 (RX2)", "작업 높이", "결과로 쓰는 먼지 값", "S7"),
        ("S8 먼지-외기 (비교)", "PPD42NS", "메가 D25", "윗면 · 외기 흡입구 옆 · 세워서", "바깥 먼지와 비교", "S8"),
    ]),
    ("차압", "혼자 씀 · 두 구멍을 같은 곳에 두고 0을 맞춤", [
        ("S9 차압-청정↔외기", "SDP810", "메가 D20 · D21", "B 뒷벽 밖", "청정 구역 기압이 바깥보다 높은지", "S9"),
    ]),
    ("사람", "혼자 씀", [
        ("S10 사람-에어샤워실", "HC-SR04", "메가 D34 · D35", "에어샤워실 안쪽 문 옆", "사람이 서면 문 닫고 바람 시작", "S10"),
    ]),
    ("방열판", "각각 펠티어 쿨링 키트를 지킴", [
        ("S11 방열판-제습 (얼음 막기)", "NTC MF5A-3", "메가 A0", "제습 키트 작은 방열판", "얼기 전에 펠티어 소자 끄기", "S11"),
        ("S12 방열판-재가열 (과열 막기)", "NTC MF5A-3", "메가 A1", "재가열 키트 큰 방열판", "너무 뜨거우면 펠티어 소자 끄기", "S12"),
    ]),
]
REMOVED = [
    ("DHT11 청정 위", "옛 S1 · D22", "메인과 겨우 몇 cm 떨어진 같은 공기 · DHT11 오차가 두 자리 차이보다 큼"),
    ("DHT11 청정 아래", "옛 S3 · D24", "위와 같음 · 메인 하나로 충분"),
    ("DHT11 에어샤워실", "옛 S4 · D37", "문 순서와 바람 시간에 온습도를 쓰지 않음"),
    ("MQ-135 바깥문", "옛 S14 · MQ② · A3", "외기 흡입구 옆 센서와 같은 바깥 공기를 잼"),
    ("BH1750 밝기", "옛 S16", "문서에 목적이 없고, 밝기로 움직이는 장치도 없음"),
]
W = 1080


def wrap(t: str, size: float, w: float) -> list[str]:
    lines, cur = [], ""
    for word in t.split(" "):
        n = (cur + " " + word).strip()
        if tw(n, size) > w and cur:
            lines.append(cur)
            cur = word
        else:
            cur = n
    return lines + [cur]


def svg(objs: list[dict], ver: str, date: str) -> str:
    color = {}
    for o in objs:
        if o.get("badge") and m.part_id(o).startswith("S"):
            color.setdefault(o["badge"].split("-")[0].replace("★ ", "").split("·")[0], o["color"])
    main_c = next(o["color"] for o in objs if o.get("main"))
    color["온습도"] = next(o["color"] for o in objs if m.part_id(o) == "S2")
    o: list[str] = []
    y = 48.0
    n = sum(len(g[2]) for g in GROUPS)
    o.append(text(40, y, f"센서 이름과 목적 {ver} · 모두 {n}개", 34, weight=700))
    y += 40
    o.append(text(40, y, f"{date} 고침 · 이름 = 종류-자리(역할) · 색이 같으면 같은 종류라서 서로 비교하고 함께 보정해요", 19, "#495057"))
    y += 34
    for g, pair, rows in GROUPS:
        y += 22
        o.append(f'<rect x="40" y="{y - 13:.0f}" width="26" height="26" rx="6" fill="{color[g]}"/>')
        o.append(text(76, y, g, 23, weight=700))
        o.append(text(86 + tw(g, 23), y, pair, 17, "#495057"))
        y += 26
        for name, part, pin, place, why, old in rows:
            main = "(메인 · 기준)" in name
            h = 62
            bg, c1, c2 = (main_c, "#ffffff", "#e3fafc") if main else ("#f8f9fa", "#212529", "#495057")
            o.append(f'<rect x="40" y="{y:.0f}" width="1000" height="{h}" rx="8" fill="{bg}"/>')
            o.append(f'<rect x="40" y="{y:.0f}" width="8" height="{h}" rx="3" fill="{color[g]}"/>')
            o.append(text(62, y + 20, ("★ " if main else "") + name, 19, c1, weight=700))
            o.append(text(62, y + 44, f"{part} · {pin}", 16, c2))
            o.append(text(510, y + 20, why, 18, c1))
            o.append(text(510, y + 44, f"자리: {place}", 16, c2))
            y += h + 6
    y += 26
    o.append(text(40, y, "뺀 센서 5개", 23, weight=700))
    y += 32
    for a, b, c in REMOVED:
        o.append(text(50, y, "✕", 18, "#c92a2a", weight=700))
        o.append(text(76, y, a, 18, weight=700))
        o.append(text(250, y, b, 16, "#495057"))
        o.append(text(420, y, c, 17))
        y += 30
    y += 18
    o.append(text(40, y, "온습도 보정 순서 (DHT11 3개)", 23, weight=700))
    y += 34
    for i, line in enumerate((
            "보정할 때만 메인 센서 S1 오른쪽 빈 자리 두 곳에 S3, S4를 꽂아 모아요.",
            "10 ~ 15분 두었다가 S1과의 차이를 센서마다 따로 저장해요.",
            "S3은 HEPA 앞으로, S4는 외기 흡입구 옆으로 돌려놓고 저장한 차이만큼 빼서 써요."), 1):
        o.append(f'<circle cx="56" cy="{y:.0f}" r="13" fill="#fff" stroke="#212529" stroke-width="1.5"/>')
        o.append(text(56, y, str(i), 15, anchor="middle", weight=700))
        o.append(text(80, y, line, 18))
        y += 34
    H = y + 6
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H:.0f}" viewBox="0 0 {W} {H:.0f}" font-family="{esc(FONT)}">',
                      f'<rect width="{W}" height="{H:.0f}" fill="#ffffff"/>', *o, "</svg>"])


def table() -> str:
    out = ["| 번호 · 이름 | 부품 | 핀 | 자리 | 목적 | 짝 · 보정 | v4 이름 |", "|---|---|---|---|---|---|---|"]
    for _, pair, rows in GROUPS:
        for name, part, pin, place, why, old in rows:
            s = "**" if "메인 · 기준" in name else ""
            out.append(f"| {s}{name}{s} | {part} | {pin} | {place} | {why} | {pair} | {old} |")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--design", type=Path, default=m.DESIGN_LATEST)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[3] / "docs" / "images")
    a = ap.parse_args()
    doc = json.loads(a.design.read_text(encoding="utf-8"))
    objs = doc["objects"]
    parts = {o["part"].split(" — ")[0].strip() for o in objs if m.part_id(o).startswith("S")}
    mine = {r[0] for g in GROUPS for r in g[2]}
    if parts != mine:
        raise SystemExit(f"설계 JSON과 센서 이름이 달라요: {sorted(parts ^ mine)}")
    ver, date = m.version(doc), doc.get("rev", {}).get("date", "")
    print(table())
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"sensor_table_{ver}.svg").write_text(svg(objs, ver, date), encoding="utf-8")


if __name__ == "__main__":
    main()
