#!/usr/bin/env python3
"""노광 구역 복장 그림: 입는 순서와 카메라로 볼 것 → 도면_생성코드/svg/노광구역_복장.svg

내용의 원본은 docs/노광구역_기준.md의 3장(입는 순서)과 7장(카메라로 볼 것)이에요. 그 표를 고치면 여기의 WEAR도 고쳐요.
실행: python3 도면_생성코드/tools/gowning.py [--out 그림을 둘 폴더]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import draw as d
import model as m

SUIT, EDGE, GLOVE, MASK, LENS, SKIN = "#e9eff5", "#8fa0b2", "#8fc1e3", "#cfe2f2", "#9fd0e8", "#e3b596"
# 순서대로 (이름, 지킬 것, 카메라로 보나)
WEAR = (("헤어넷", "머리카락을 모두 넣어요", False), ("덧신", "신발 끈까지 덮어요", False), ("속장갑", "방진복에 맨손이 닿지 않게", False),
        ("마스크", "코와 입을 덮어요", True), ("후드", "얼굴만 나오고 목까지 덮어요", True), ("전신 방진복", "후드 자락을 안에 넣어요", False),
        ("부츠", "바짓단 위로 올려 신어요", False), ("보안경", "약품이 눈에 튀지 않게", False), ("겉장갑", "소매 끝을 덮어요 (선택)", False))


def person(sh: d.Sheet, x: float, y: float) -> None:
    """앞에서 본 사람. (x, y) = 머리 꼭대기 가운데."""
    for k in (-1, 1):
        sh.poly([(x + k * 6, y + 300), (x + k * 58, y + 300), (x + k * 52, y + 470), (x + k * 14, y + 470)], SUIT, EDGE, 2)        # 다리
        sh.rect(x + k * 33 - 23, y + 440, 46, 74, "#dbe4ec", EDGE, 2, 8)                                                            # 부츠
        sh.rect(x + k * 35 - 29, y + 502, 58, 22, "#dbe4ec", EDGE, 2, 10)
        sh.poly([(x + k * 62, y + 132), (x + k * 88, y + 150), (x + k * 112, y + 318), (x + k * 82, y + 322)], SUIT, EDGE, 2)        # 팔
        sh.rect(x + k * 98 - 17, y + 310, 34, 50, GLOVE, "#4f8fb8", 2, 13)                                                          # 겉장갑
    sh.rect(x - 64, y + 124, 128, 200, SUIT, EDGE, 2, 22)                                                                           # 몸통
    sh.path([(x, y + 140), (x, y + 322)], EDGE, 3)
    sh.poly([(x - 30, y + 84), (x + 30, y + 84), (x + 60, y + 136), (x, y + 158), (x - 60, y + 136)], "#f8fafc", EDGE, 2)           # 후드 자락
    sh.raw(f'<ellipse cx="{x:g}" cy="{y + 52:g}" rx="45" ry="52" fill="#f8fafc" stroke="{EDGE}" stroke-width="2"/>')
    sh.raw(f'<ellipse cx="{x:g}" cy="{y + 56:g}" rx="31" ry="35" fill="{SKIN}" stroke="{EDGE}" stroke-width="1.5"/>')
    sh.rect(x - 32, y + 36, 64, 20, LENS, "#3f5f7d", 2, 8)
    sh.poly([(x - 30, y + 60), (x + 30, y + 60), (x + 24, y + 84), (x, y + 93), (x - 24, y + 84)], MASK, "#5b8fb5", 2)


def draw(doc: dict) -> tuple[d.Sheet, float]:
    sh = d.Sheet("노광구역_복장", 1000, "노광 구역에서 입는 것", d.caption(doc["rev"], "Class 100 기준", "옷은 예시이고 산 물건이 아님"))
    x, y = 262, 140
    person(sh, x, y)
    tags = {"후드": (-1, 30, (-42, 30)), "보안경": (-1, 76, (-31, 46)), "전신 방진복": (-1, 232, (-62, 232)),
            "마스크": (1, 76, (28, 74)), "겉장갑": (1, 336, (114, 336)), "부츠": (1, 484, (56, 484))}
    for i, (name, _, seen) in enumerate(WEAR, 1):
        if name not in tags:
            continue
        side, ty, (px, py) = tags[name]
        c = d.ORANGE if seen else d.GRAY
        end = x + side * 128 if name != "겉장갑" else x + 128
        sh.path([(x + px, y + py), (end, y + ty)], c, 2)
        sh.num(end + side * 11, y + ty, str(i), 11, c if seen else "#fff", "#fff" if seen else d.INK, c)
        sh.text(end + side * 28, y + ty, name, 16, c if seen else d.INK, "start" if side > 0 else "end", 700)
    sh.head(560, 124, "입는 순서")
    yy = 164
    for i, (name, how, seen) in enumerate(WEAR, 1):
        sh.rect(552, yy - 24, 418, 48, "#fff4e6" if seen else "#f8f9fa", d.ORANGE if seen else d.LINE, 1.3, 8)
        sh.num(578, yy, str(i), 12, d.ORANGE if seen else "#fff", "#fff" if seen else d.INK, d.ORANGE if seen else d.INK)
        sh.text(602, yy - 10, name, 16, d.INK, "start", 700)
        sh.text(602, yy + 11, how, 14, d.GRAY)
        if seen:
            sh.text(958, yy, "카메라로 봄", 14, d.ORANGE, "end", 700)
        yy += 56
    end = 690
    sh.rule(end)
    last = sh.dots(30, end + 28, ("주황색은 카메라로 쓰지 않은 사람을 찾으려는 것이에요. 코드와 모델은 아직 없어요.",
                                  "1, 2, 3번은 다른 옷 안에 있어 그림에 안 보여요. 벗을 때는 거꾸로 벗어요.",
                                  "팹마다 순서와 종류가 조금 달라요. 출처는 docs/노광구역_기준.md에 있어요."), 15)
    return sh, last + 10


def main() -> None:
    ap = argparse.ArgumentParser(description="노광 구역 복장 그림")
    ap.add_argument("--out", type=Path, default=d.OUT)
    a = ap.parse_args()
    sh, h = draw(m.load_doc())
    print(sh.save(h, a.out))


if __name__ == "__main__":
    main()
