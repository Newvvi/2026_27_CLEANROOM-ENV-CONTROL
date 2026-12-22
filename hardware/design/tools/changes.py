#!/usr/bin/env python3
"""v4 → v4.1 바뀐 것 목록 — 만든 파일을 실제로 열어 보고 반영 여부를 표시함.

항목마다 '들어 있어야 할 글자'(!로 시작하면 '없어야 할 글자')를 적어 두고 3D · 정면도와 측면도 · 전기 도면 · 문서에서 찾음.
하나라도 빠지면 ❌로 찍고 끝 코드 1. main 칸은 GitHub main 브랜치의 같은 파일을 git으로 읽어서 봄 (--main).
글자로 못 보는 것(이름표 겹침, 색, 크기)은 그림을 눈으로 확인함.
실행: python3 hardware/design/tools/changes.py [--main origin/main]
  → hardware/design/CHANGES_v4.1.md · docs/images/changes_v4.1.svg
담당: 박지원 (integration) · 2026-12-22 · 표준 라이브러리만 (git 필요)
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import model as m
from overview import FONT, esc, text
from sensor_table import wrap

ROOT = Path(__file__).resolve().parents[3]
HTML = "docs/3d/cleanroom_3d_editor.html"
OV = "docs/images/overview_v4.1.svg"
EL = [f"docs/images/wiring_v4.1_full_{n}.svg" for n in ("0_overview", "1_peltier", "2_fanboard", "3_5v", "4_signals_pi")]
OV_MAIN, EL_MAIN = "docs/images/overview_v4.svg", [p.replace("v4.1", "v4") for p in EL]
SENS, PIN, PWR, CUT, HAR = "parts/integration/sensors.md", "hardware/pinmap.md", "hardware/power.md", "parts/integration/cut-sheet.md", "parts/integration/harness.md"
AIR = "parts/integration/air-shower.md"
CH = "pi/common/channels_placeholder.json"
N = None     # 해당 없음

# (묶음, 항목, v4, v4.1, 누가 언제, {3d, ov, el, doc: (파일, [글자])})
ITEMS = [
    ("센서", "메인 센서", "작고 보조 센서와 같은 색 · 이름표가 겹쳐 안 보임 · 처음 v4에는 아예 없었음", "AHT20+BMP280(온도 · 습도 · 기압)을 작업 높이 한가운데에 두고 진한 색과 큰 이름표로 표시", "박지원 20:47",
     {"3d": ["★ 온습도·기압-청정 (메인)", '"main":true'], "ov": ["★ 온습도·기압-청정 (메인)"], "el": ["★ 메인 센서"], "doc": (SENS, ["S1 온습도·기압-청정 (메인 · 기준)"])}),
    ("센서", "DHT11 개수", "6개", "3개 (청정 예비 · HEPA 앞 감시 · 외기 비교) · 청정 위, 청정 아래, 에어샤워실은 뺌", "박지원 20:50",
     {"3d": ["S2 온습도-청정 (예비)", "S3 온습도-HEPA 앞 (감시)", "S4 온습도-외기 (비교)", "!온습도 · 에어샤워실", "!온습도 · 청정 위"], "ov": ["S3 온습도-HEPA 앞 (감시)", "!에어샤워실 (DHT11"], "el": ["DHT11 ×3", "!DHT11 ×6"], "doc": (SENS, ["DHT11 6개 → 3개"])}),
    ("센서", "DHT11 보정 자리", "없음", "메인 센서 옆 빈 자리 2곳 (보정할 때만 꽂음)", "박지원 20:50",
     {"3d": ["보정 자리 1", "보정 자리 2"], "ov": N, "el": N, "doc": (SENS, ["보정 순서"])}),
    ("센서", "MQ-135 ③ 자리와 이름", "책상 위 · MQ③ 실내", "청정 구역 바닥, 리턴 플랩 3 옆 · 가스-청정 (비교)", "박지원 18:07 · 18:09",
     {"3d": ["S6 가스-청정 (비교)", "!실내 기준", "!MQ③"], "ov": ["가스-청정 (비교)", "!MQ③"], "el": ["가스-청정 (비교)", "!MQ-135 ③"], "doc": (PIN, ["가스-청정 (비교)"])}),
    ("센서", "MQ-135 ② 바깥문", "바깥문 옆 1개", "뺌 (외기 흡입구 옆과 같은 바깥 공기) · 가스 센서는 3개 → 2개", "박지원 20:54",
     {"3d": ["S5 가스-외기 (기준)", "!가스 · 바깥문", "!MQ②"], "ov": ["가스-외기 (기준)", "!MQ②"], "el": ["MQ-135 ×2", "!MQ-135 ×3"], "doc": (PIN, ["A3 (비움)"])}),
    ("센서", "BH1750 밝기 센서", "선택 부품으로 그려 둠", "뺌 (목적이 문서에 없고, 밝기로 움직이는 장치도 없음)", "박지원 21:23",
     {"3d": ["!BH1750"], "ov": ["!BH1750"], "el": ["!BH1750"], "doc": (SENS, ["BH1750"])}),
    ("센서", "센서 이름과 번호", "S1 ~ S16, MQ①②③처럼 섞여 있음", "종류-자리(역할)로 통일 · S1 ~ S12 · 같은 종류는 같은 색", "박지원 20:54",
     {"3d": ["먼지-청정 (메인)", "먼지-외기 (비교)", "차압-청정↔외기", "사람-에어샤워실", "방열판-제습"], "ov": ["먼지-청정 (메인)", "차압-청정↔외기", "사람-에어샤워실"], "el": ["먼지-청정 (메인)", "차압-청정↔외기", "사람-에어샤워실"], "doc": (PIN, ["먼지-청정 (메인)", "차압-청정↔외기", "사람-에어샤워실"])}),
    ("센서", "바깥 먼지 센서 PPD42NS 자리", "B 왼벽 바깥", "윗면, 외기 흡입구 옆 (급수병 기둥 자리를 비움)", "박지원 18:09 뒤 따라 바뀜",
     {"3d": ["S8 먼지-외기 (비교) — PPD42NS (메가 D25 · 세워서 · 윗면)"], "ov": ["먼지-외기 (비교)"], "el": N, "doc": (SENS, ["S8 먼지-외기 (비교)"])}),
    ("구조", "가습실 받침", "우드락 벽에 거는 ㄴ 받침", "팬 판 위에 세운 우드락 2겹 다리판", "박지원 18:05 · 18:09",
     {"3d": ["아래에서 우드락 다리로 받침", "!벽 받침"], "ov": ["아래에서 우드락 다리로 받침"], "el": N, "doc": (CUT, ["가습실 다리판"])}),
    ("구조", "급수병 받침", "벽에 거는 선반", "책상부터 올라오는 9 × 9cm 우드락 기둥", "박지원 18:05 · 18:09",
     {"3d": ["책상부터 우드락 기둥"], "ov": ["책상부터 우드락 기둥"], "el": N, "doc": (CUT, ["급수병 기둥"])}),
    ("구조", "펠티어 쿨링 키트를 다는 벽", "투명 아크릴 5mm", "우드락 5mm 2겹 + ㄴ자 앵글 + 넓은 와셔", "박지원 (벽은 직접 만듦)",
     {"3d": ["벽에 볼트 + 넓은 와셔"], "ov": N, "el": N, "doc": (CUT, ["우드락 5T 2겹"])}),
    ("구조", "펠티어 쿨링 키트 벽 구멍 2개", "7 × 7cm · 키트에 든 단열 스펀지(약 7.2 × 7.7cm)보다 작아 안 들어감", "7.4 × 7.9cm (스펀지 + 사방 1mm) · 제습과 재가열 둘 다 · 실물 스펀지를 재고 뚫기", "박지원 21:08",
     {"3d": ["벽 구멍 약 7.4×7.9", "!구멍 약 7×7", "키트 JK-A-CH1", "펠티어 소자 TEC1-12706"], "ov": N, "el": N, "doc": (CUT, ["제습 키트 구멍 약 7.4 × 7.9", "재가열 키트 구멍 약 7.4 × 7.9"])}),
    ("구조", "5mm 우드락 장수", "3장", "4장 (다리, 기둥, 2겹 벽이 늘어남)", "계산 결과",
     {"3d": N, "ov": N, "el": N, "doc": (CUT, ["모두 **4장**"])}),
    ("에어샤워", "바닥", "격자 바닥 (구멍 뚫린 우드락)", "청정 구역 바닥과 높이가 같은 평평한 판 · 가운데 받침판으로 처짐을 막음", "박지원 21:09",
     {"3d": ["바닥판 (B 바닥과 같은 높이)", "!에어샤워실 바닥 격자"], "ov": ["평평한 바닥", "!바닥 격자"], "el": N, "doc": (AIR, ["평평한 바닥판"])}),
    ("에어샤워", "바람이 나가는 곳", "바닥 밑 10 × 2cm 배기구", "바깥문 양옆 벽 아래 그릴 2개 (4 × 8cm, 3.4 × 4cm) · 부직포 · 바닥 밑 구멍은 막음", "박지원 21:09",
     {"3d": ["배기 그릴 뒤 4×8", "배기 그릴 앞 3.4×4"], "ov": ["배기 그릴"], "el": N, "doc": (CUT, ["배기 그릴"])}),
    ("에어샤워", "바람이 나오는 곳", "팬이 방 안에서 바로 붊", "뒷벽에 지름 1cm 구멍 25개 · 왼쪽 두 줄이 서는 자리를 향함", "박지원 21:12",
     {"3d": ["노즐 구멍 25", "노즐 구멍 25개"], "ov": ["노즐 구멍 25개"], "el": N, "doc": (CUT, ["노즐 구멍 Ø1 ×25"])}),
    ("에어샤워", "팬 자리", "뒷벽 안쪽", "뒷벽 바깥 우드락 상자 · 팬과 벽 사이에 빈 공간 3cm · 책상까지 다리로 받침", "박지원 21:13",
     {"3d": ["상자 위판", "(빈 공간 3)", "팬 상자 다리판 왼쪽"], "ov": ["팬 상자 (뒷벽 밖"], "el": N, "doc": (AIR, ["빈 공간 3cm"])}),
    ("에어샤워", "팬 앞 필터", "흡입구에 부직포 1장", "갈아 끼우는 필터 틀 · 남는 HEPA를 쓰고, 없으면 마스크 필터 · 주름 접어 넣음", "박지원 21:16",
     {"3d": ["필터 틀 위", "필터 주름 1", "필터 (갈아 끼움)"], "ov": N, "el": N, "doc": (AIR, ["마스크 필터"])}),
    ("전기", "멀티탭", "8구 1개", "6구 2개 · A는 12V 어댑터, B는 5V 충전기와 파이", "박지원 18:02",
     {"3d": ["멀티탭 A (6구) 12V", "멀티탭 B (6구) 5V · 파이", "!8구"], "ov": ["6구 멀티탭 2개", "!8구"], "el": ["멀티탭 A", "멀티탭 B", "!8구"], "doc": (PWR, ["6구 2개"])}),
    ("전기", "상태 LED #1", "3D에 없음", "제어부 앞에 넣음 (D41 ~ D43)", "구매 내역과 대조하다 찾음",
     {"3d": ["RGB LED #1 (상태 표시)"], "ov": N, "el": ["RGB LED #1 상태 표시"], "doc": (PIN, ["RGB LED #1"])}),
    ("전기", "공통 GND 커넥터", "사지 않은 PCT-1-5", "산 PCT-214 (4구)", "구매 내역과 대조하다 찾음",
     {"3d": N, "ov": N, "el": ["PCT-214", "!PCT-1-5"], "doc": (PWR, ["공통 GND (PCT-214)"])}),
    ("전기", "5V 센서 레일에 꽂는 수", "13곳", "9곳 · 메인 센서는 파이 3.3V에 따로", "센서를 줄인 결과",
     {"3d": N, "ov": N, "el": ["센서 9곳", "!센서 13곳"], "doc": (PWR, ["센서 9곳"])}),
    ("전기", "센서 선 길이", "메인 센서 줄이 표에 없음", "새 자리로 모두 다시 계산 · 메인 센서 약 135cm", "센서를 옮긴 결과",
     {"3d": N, "ov": N, "el": ["선 약 135cm"], "doc": (HAR, ["★ 온습도·기압-청정 (메인)"])}),
    ("화면", "이름표 겹침", "센서 이름표가 서로 가림", "겹치지 않는 자리로 밀고 선으로 이음", "박지원 20:47",
     {"3d": ["leadBox"], "ov": ["★ 온습도·기압-청정 (메인)"], "el": N, "doc": N}),
    ("화면", "가습실 문 옆 파란 화살표 2개", "공기 흐름을 보여 주는 화살표가 3D에 있음", "뺌 (정면 · 측면도에는 처음부터 없었음)", "박지원 21:07",
     {"3d": ["!가습 공기 흐름", "!꺾인 바람"], "ov": N, "el": N, "doc": ("docs/3d/README.md", ["화살표 2개를 뺐"])}),
    ("화면", "버전과 고친 시각", "고쳐도 계속 v4라고만 적힘", "제목에 v4.1과 고친 날짜, 시각을 적음", "박지원 20:56",
     {"3d": ["클린룸 3D 설계 v4.1", "@DATE 고침"], "ov": ["클린룸 설계 v4.1", "@DATE 고침"], "el": ["v4.1 · @DATE 고침"], "doc": ("README.md", ["overview_v4.1"])}),
    ("화면", "3D가 예전 배치로 열리던 것", "한 번 만진 컴퓨터는 고친 파일을 열어도 저장된 예전 배치가 뜸", "버전마다 저장 칸을 나눔 · 새 파일은 늘 새 배치로 열림", "원인을 찾아 고침",
     {"3d": ["SEED.rev"], "ov": N, "el": N, "doc": ("docs/3d/README.md", ["저장 칸"])}),
    ("화면", "3D 단추", "없음", "메인 센서 보기 · 센서 설명 · v4.1에서 바뀐 것", "박지원 20:47 · 20:56",
     {"3d": ['id="tMain"', 'data-exp="sensor"', 'data-exp="chg"'], "ov": N, "el": N, "doc": ("docs/3d/README.md", ["메인 센서 보기"])}),
    ("화면", "관제 화면의 센서 이름", "뺀 센서와 옛 이름", "새 이름 12개로 맞춤 (연습용 값)", "센서 이름을 바꾼 결과",
     {"3d": N, "ov": N, "el": N, "doc": (CH, ["온도-청정 (메인)", "가스-외기 (기준)", "!air.gas_door", "!th.t_top"])}),
]
COLS = [("3d", "3D"), ("ov", "정면 · 측면도"), ("el", "전기 도면"), ("doc", "문서")]


def read(path: str, ref: str | None) -> str:
    if ref is None:
        p = ROOT / path
        s = p.read_text(encoding="utf-8") if p.exists() else ""
    else:
        r = subprocess.run(["git", "-C", str(ROOT), "show", f"{ref}:{path}"], capture_output=True)
        s = r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""
    if path == HTML and s:                       # 부품 데이터와 화면 글자만 봄 (설명 그림 · 3D 라이브러리는 뺌)
        s = re.sub(r'<div id="explain".*?</div>\s*</div>\s*<div id="err"', '<div id="err"', s, flags=re.S)
    if path.endswith(".svg"):
        s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#x27;", "'").replace("&quot;", '"')
    return s


def ok(src: str, pats: list[str], date: str) -> bool:
    if not src:
        return False
    for p in pats:
        neg = p.startswith("!")
        q = p.lstrip("!").replace("@DATE", date)
        if (q in src) == neg:
            return False
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--main", default="origin/main")
    a = ap.parse_args()
    rev = json.loads(m.DESIGN_LATEST.read_text(encoding="utf-8"))["rev"]
    date, ver = rev["date"], rev["ver"]
    now = {"3d": read(HTML, None), "ov": read(OV, None), "el": "\n".join(read(p, None) for p in EL)}
    old = {"3d": read(HTML, a.main), "ov": read(OV, a.main) or read(OV_MAIN, a.main), "el": "\n".join(read(p, a.main) or read(q, a.main) for p, q in zip(EL, EL_MAIN))}
    sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", a.main], capture_output=True, text=True).stdout.strip()
    rows, bad = [], []
    for g, name, before, after, who, chk in ITEMS:
        cell, main_cell = {}, []
        for k, _ in COLS:
            c = chk[k]
            if c is N:
                cell[k] = "—"
                continue
            new_s, old_s, pats = (read(c[0], None), read(c[0], a.main), c[1]) if k == "doc" else (now[k], old[k], c)
            cell[k] = "✅" if ok(new_s, pats, date) else "❌"
            main_cell.append(ok(old_s, pats, date))
            if cell[k] == "❌":
                bad.append(f"{name} · {k}: " + ", ".join(p for p in pats if not ok(new_s, [p], date)))
        rows.append((g, name, before, after, who, cell, "✅" if all(main_cell) else "일부" if any(main_cell) else "❌"))
    done = sum(r[6] == "✅" for r in rows)
    state = "아직 합치지 않음" if done < len(rows) else f"**{ver}** · 합쳐짐"
    md = [f"# 📋 {'v4 → ' + ver} 바뀐 것", "",
          f"> 🎯 처음 v4(12/22 17시, `9b645f7`) 뒤로 바뀐 것을 하나도 빼지 않고 적은 목록 · {date} 고침 · 👤 박지원 · 🌿 `part/integration`",
          "> ✅ = 만든 파일을 열어 확인함 · — = 그 그림에는 나오지 않는 것 · 표는 [`tools/changes.py`](tools/changes.py)가 파일을 읽어 만들어요 (손으로 고치지 않아요)", "",
          "| 어디 | 지금 들어 있는 것 |", "|---|---|",
          f"| 🌿 `part/integration` · 노션 · 드라이브 04_도면_최신본 | **{ver}** (아래 {len(rows)}개 모두) |",
          f"| 🌳 `main` (`{sha}`) | {'고치기 전 **v4** · ' if done < len(rows) else ''}{state} ({len(rows)}개 가운데 {done}개 반영) |", ""]
    for g in dict.fromkeys(r[0] for r in rows):
        md += [f"## {g}", "", "| 항목 | v4 | v4.1 | 까닭 | " + " | ".join(n for _, n in COLS) + " | main |", "|---|---|---|---|" + ":-:|" * (len(COLS) + 1)]
        md += [f"| **{r[1]}** | {r[2]} | {r[3]} | {r[4]} | " + " | ".join(r[5][k] for k, _ in COLS) + f" | {r[6]} |" for r in rows if r[0] == g]
        md.append("")
    md += ["## v4에서 그대로인 것", "",
           "리턴 플랩(치우친 축, 아래 스토퍼), 문 순서 v0.3, 나가기 RFID, 문 안내 LED, 외부 카메라, 장식 뺌, 제어부 2층은 처음 v4에 이미 들어 있었고 v4.1에도 그대로예요.", "",
           "## 🔗 관련", "", "- 센서 이름, 자리, 계산 → [`parts/integration/sensors.md`](../../parts/integration/sensors.md)",
           "- 도면 → [정면도 · 측면도](../../docs/images/overview_v4.1.png) · [전기 전체 PDF](../../docs/images/wiring_v4.1_full.pdf) · [3D](../../docs/3d/cleanroom_3d_editor.html)",
           "- 왜 바꿨는지 → [결정 50 ~ 56](../../docs/decisions/README.md) (💡 제안)", ""]
    (ROOT / "hardware/design/CHANGES_v4.1.md").write_text("\n".join(md), encoding="utf-8")
    (ROOT / "docs/images/changes_v4.1.svg").write_text(svg(rows, ver, date), encoding="utf-8")
    print("\n".join(md[:9]))
    print(f"\n항목 {len(rows)}개 · 빠진 것 {len(bad)}개")
    for b in bad:
        print("❌", b)
    return 1 if bad else 0


def svg(rows, ver: str, date: str) -> str:
    W, o, y = 1080, [], 48.0
    o.append(text(40, y, f"v4 → {ver} 바뀐 것 · 모두 {len(rows)}개", 34, weight=700))
    y += 40
    o.append(text(40, y, f"{date} 고침 · ✓ = 만든 파일을 열어 확인함 · 줄표 = 그 그림에는 안 나오는 것", 19, "#495057"))
    y += 30
    cx = [760, 838, 916, 994]
    g0 = None
    for i, (g, name, before, after, _, cell, _) in enumerate(rows, 1):
        if g != g0:
            y += 34
            o.append(text(40, y, g, 24, "#0b5563", weight=700))
            for x, t in zip(cx, ("3D", "정면도", "전기", "문서")):
                o.append(text(x, y, t, 17, "#495057", "middle", 700))
            y += 22
            g0 = g
        a, b = wrap("전: " + before, 17, 640), wrap("지금: " + after, 18, 620)
        h = 40 + 24 * len(a) + 25 * len(b) + 8
        o.append(f'<rect x="40" y="{y:.0f}" width="1000" height="{h}" rx="8" fill="#f8f9fa"/>')
        o.append(text(58, y + 22, f"{i}. {name}", 20, weight=700))
        yy = y + 50
        for s in a:
            o.append(text(58, yy, s, 17, "#868e96"))
            yy += 24
        for s in b:
            o.append(text(58, yy, s, 18))
            yy += 25
        for x, (k, _) in zip(cx, COLS):
            t, c = {"✅": ("✓", "#2b8a3e"), "❌": ("✕", "#c92a2a"), "—": ("–", "#adb5bd")}[cell[k]]
            o.append(text(x, y + h / 2, t, 28, c, "middle", 700))
        y += h + 8
    H = y + 24
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H:.0f}" viewBox="0 0 {W} {H:.0f}" font-family="{esc(FONT)}">',
                      f'<rect width="{W}" height="{H:.0f}" fill="#ffffff"/>', *o, "</svg>"])


if __name__ == "__main__":
    sys.exit(main())
