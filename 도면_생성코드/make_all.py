#!/usr/bin/env python3
"""설계에서 나오는 것을 한 번에 다시 만들어요.

  python3 도면_생성코드/make_all.py           모두 다시 만들기
  python3 도면_생성코드/make_all.py --check   파일은 그대로 두고, 다시 만들면 달라지는 것이 있는지만 보기 (있으면 종료 코드 1)

순서: gen_design.js → design.json → 3D 페이지 · 그림(SVG) · 표 → PNG · PDF
필요한 것: Python 3.11 이상 · Node.js (설계 치수를 바꿀 때) · cairosvg (PNG와 PDF를 만들 때)
three r128은 3D 페이지 안에 든 것을 꺼내 써요 (따로 설치하지 않아요).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE / "tools"), str(HERE)]
sys.dont_write_bytecode = True

import air_shower  # noqa: E402
import cut_sheet  # noqa: E402
import foam_walls  # noqa: E402
import exhibition  # noqa: E402
import gowning  # noqa: E402
import gen_breadboard  # noqa: E402
import gen_pinmap  # noqa: E402
import gen_solder  # noqa: E402
import gen_wiring  # noqa: E402
import harness  # noqa: E402
import kit_air  # noqa: E402
import overview  # noqa: E402
import readme_figs  # noqa: E402
import return_flap  # noqa: E402
import sensor_table  # noqa: E402

DESIGN = HERE / "design.json"
LATEST = ROOT / "docs/3d/design_latest.json"
PAGE = ROOT / "docs/3d/cleanroom_3d_editor.html"
SVG = HERE / "svg"
WIRING = {      # 전기 도면 → 신호 핀맵 표를 넣을 문서 (전체 도면에는 표가 없음)
    "전기_전체_배선도": "", "12V10A_제습키트_배선도": "12V10A_제습키트", "12V10A_재가열키트_배선도": "12V10A_재가열키트",
    "12V5A_팬보드_배선도": "12V5A_팬보드", "5V3A_서보보드_배선도": "5V3A_서보보드", "5V2A_센서레일_배선도": "5V2A_센서레일",
    "5V3A_라즈베리파이_메가_배선도": "5V3A_라즈베리파이_메가"}
PDFS = {        # PDF → 제목, 쪽 순서대로 그림 이름
    ROOT / "전기/배선도_모음_인쇄용.pdf": ("클린룸 전기 도면", tuple(WIRING)),
    ROOT / "전기/핀맵_모음_인쇄용.pdf": ("클린룸 핀맵", ("메가쉴드_핀맵", "라즈베리파이_핀맵", "5V2A_센서레일_브레드보드_핀맵")),
    ROOT / "전기/납땜배치도_모음_인쇄용.pdf": ("클린룸 납땜 배치도", ("5V3A_서보보드_납땜배치도", "12V5A_팬보드_납땜배치도"))}
PNGS = {        # PNG를 두는 폴더 → 그림 이름
    "전기/그림": tuple(n for _, names in PDFS.values() for n in names),
    "구조/그림": ("상자_전체_도면", "센서_자리_도면", "에어샤워실_도면", "리턴플랩_도면", "전시카메라_배치도"),
    "docs/그림": ("공기가_도는_길", "온도_습도_기압_제어", "노광구역_복장"),
    "파트/공기청정/그림": ("공기청정_동작",),
    "파트/온습도/그림": ("온습도_동작", "쿨링키트_바람_도면"),
    "파트/통합관제/그림": ("센서에서_화면까지", "에어샤워실_출입순서", "사람감지_발전과정")}
FOLDER = {name: folder for folder, names in PNGS.items() for name in names}
PNG_W = 1600                                    # PNG 폭 (px)
BOARD, THICK = (90, 60), 0.5                    # 우드락 판 크기와 두께 (cm)
PICS = {"sensor": "센서_자리_도면", "flap": "리턴플랩_도면", "door": "에어샤워실_도면", "exh": "전시카메라_배치도", "gown": "노광구역_복장"}    # 3D 페이지 버튼 → 그림
FONTS = ("Noto Sans CJK KR", "Noto Sans KR", "NanumGothic", "Apple SD Gothic Neo", "Malgun Gothic", "WenQuanYi Zen Hei")
notes: list[str] = []


# ── 1. 설계 ──
def design_text() -> str:
    """gen_design.js를 돌린 결과. Node.js가 없으면 지금 design.json을 그대로 써요."""
    node = shutil.which("node")
    if not node:
        notes.append("Node.js가 없어 gen_design.js는 건너뛰었어요. 지금 design.json으로 만들어요.")
        return DESIGN.read_text("utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        three = re.search(r"<script>/\* three\.js r128.*?\*/\n(.*?)</script>", PAGE.read_text("utf-8"), re.S)
        if not three:
            raise SystemExit("3D 페이지에서 three.js를 찾지 못했어요.")
        lib = Path(tmp) / "node_modules/three"
        lib.mkdir(parents=True)
        (lib / "index.js").write_text(three.group(1), "utf-8")
        env = {**os.environ, "NODE_PATH": str(lib.parent)}
        out = Path(tmp) / "design.json"
        r = subprocess.run([node, str(HERE / "gen_design.js"), str(out)], env=env, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("gen_design.js가 멈췄어요:\n" + r.stderr[-1500:])
        return out.read_text("utf-8")


# ── 2. 글자로 된 것 (SVG · 3D 페이지 · 표) ──
def between(text: str, start: str, end: str, body: str, where: str) -> str:
    """start와 end 사이만 바꿔 끼우기."""
    a = text.find(start)
    b = text.find(end, a + len(start))
    if a < 0 or b < 0:
        raise SystemExit(f"{where}: 자동으로 채우는 자리({start})를 찾지 못했어요.")
    return text[:a + len(start)] + body + text[b:]


def pin_table(rows: list[tuple[str, ...]]) -> str:
    """전기 도면의 "신호 핀맵" → 어댑터 문서의 표."""
    lines = ["| 보드 핀 | 부품 | 부품 쪽 핀, 선 색 | 비고 |", "| --- | --- | --- | --- |"]
    for part, end, board, note in rows:
        part, end, board, note = (" ".join(x.strip().lstrip("*") for x in c.split("|")) for c in (part, end, board, note))
        lines.append(f"| **{board}** | {part} | {end} | {note} |")
    return "\n".join(lines)


def png_path(svg: Path) -> Path:
    return ROOT / FOLDER[svg.stem] / f"{svg.stem}.png"


def texts(raw: str) -> dict[Path, str]:
    doc = json.loads(raw)
    out: dict[Path, str] = {DESIGN: raw, LATEST: raw}
    draws = [t.draw(doc) for t in (overview, sensor_table, return_flap, air_shower, exhibition, gowning, kit_air)]
    draws += [f(doc) for f in readme_figs.FIGS]
    draws += gen_wiring.sheets(doc) + gen_pinmap.sheets(doc) + gen_solder.sheets(doc) + gen_breadboard.sheets(doc)
    for sh, h in draws:
        notes.extend(f"{sh.name}: {p}" for p in sh.problems(h))
        out[SVG / f"{sh.name}.svg"] = sh.svg(h)
        if WIRING.get(sh.name):
            md = ROOT / f"전기/{WIRING[sh.name]}.md"
            out[md] = between(md.read_text("utf-8"), "<!-- 자동: 핀맵 -->", "<!-- /자동 -->", f"\n\n{pin_table(sh.pinrows)}\n\n", md.name)

    page = PAGE.read_text("utf-8")
    page = between(page, '<script type="application/json" id="seed">', "</script>", raw.replace("</", "<\\/"), PAGE.name)
    frames = json.dumps(cut_sheet.Design(doc["objects"], THICK).frames(), ensure_ascii=False)
    page = between(page, '<script type="application/json" id="frames">', "</script>", frames, PAGE.name)
    walls = json.dumps(foam_walls.walls(doc["objects"]), ensure_ascii=False)
    page = between(page, '<script type="application/json" id="walls">', "</script>", walls, PAGE.name)
    shapes = (HERE / "part_shapes.js").read_text("utf-8").replace("</", "<\\/")
    page = between(page, "<script>/* 자동: part_shapes.js */", "</script>", "\n" + shapes, PAGE.name)
    for key, name in PICS.items():
        page = between(page, f"<!-- 자동: {name}.svg -->", "<!-- /자동 -->", "\n" + out[SVG / f"{name}.svg"], PAGE.name)
    out[PAGE] = page

    objs = doc["objects"]
    for md, mark, body in ((ROOT / "전기/선_길이.md", "harness.py", harness.report(objs)),
                           (ROOT / "구조/재단표.md", "cut_sheet.py --board 90 60", cut_sheet.report(objs, BOARD, THICK))):
        out[md] = between(md.read_text("utf-8"), f"<!-- 자동: {mark} -->", "<!-- /자동 -->", f"\n\n{body}\n\n", md.name)
    return out


# ── 3. PNG · PDF (컴퓨터마다 글꼴이 달라 그림 대신 "어느 SVG에서 나왔는지"를 적어 두고 견줘요) ──
def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def png_mark(path: Path) -> str:
    """PNG 안에 적어 둔 SVG 해시."""
    data = path.read_bytes() if path.exists() else b""
    m = re.search(rb"tEXtsvg-sha256\0([0-9a-f]{64})", data)
    return m.group(1).decode() if m else ""


def pdf_mark(path: Path) -> str:
    m = re.search(rb"svg-sha256 ([0-9a-f]{64})", path.read_bytes() if path.exists() else b"")
    return m.group(1).decode() if m else ""


def font() -> str:
    exe = shutil.which("fc-list")
    if not exe:
        return {"darwin": "Apple SD Gothic Neo", "win32": "Malgun Gothic"}.get(sys.platform, FONTS[0])
    have = subprocess.run([exe, ":", "family"], capture_output=True, text=True).stdout
    return next((f for f in FONTS if f in have), FONTS[0])


def for_cairo(svg: str, name: str) -> bytes:
    svg = re.sub(r'font-family="[^"]*"', f'font-family="{name}"', svg)
    if name == "WenQuanYi Zen Hei":              # 이 글꼴에 없는 글자
        svg = svg.replace("−", "-").replace("•", "·")
    return svg.encode("utf-8")


def make_png(svg: str, path: Path, name: str) -> None:
    import cairosvg
    data = cairosvg.svg2png(bytestring=for_cairo(svg, name), output_width=PNG_W)
    body = b"tEXt" + b"svg-sha256\0" + sha(svg).encode()
    chunk = struct.pack(">I", len(body) - 4) + body + struct.pack(">I", zlib.crc32(body))
    path.write_bytes(data[:33] + chunk + data[33:])      # 8(서명) + 25(IHDR) 바로 뒤


def make_pdf(svgs: list[str], date: str, mark: str, path: Path, name: str, title: str) -> None:
    """SVG 여러 장을 한 PDF로 (한 장 = 한 쪽)."""
    import cairocffi
    from cairosvg.parser import Tree
    from cairosvg.surface import PDFSurface

    buf = io.BytesIO()                                   # 파일 이름이 한글이라 메모리에 만든 뒤 써요
    pdf = cairocffi.PDFSurface(buf, 10, 10)
    pdf.set_metadata(cairocffi.PDF_METADATA_TITLE, title)
    pdf.set_metadata(cairocffi.PDF_METADATA_CREATE_DATE, date + "T00:00:00Z")

    class Page(PDFSurface):
        def _create_surface(self, width: float, height: float):
            pdf.set_size(width, height)
            return pdf, width, height
    for svg in svgs:
        Page(Tree(bytestring=for_cairo(svg, name)), None, 96)
        pdf.show_page()
    pdf.finish()
    path.write_bytes(buf.getvalue() + f"%svg-sha256 {mark}\n".encode())      # 끝줄은 주석


# ── 4. 견주기 · 쓰기 ──
def main() -> int:
    ap = argparse.ArgumentParser(description="설계에서 나오는 그림 · 표 · 3D 페이지를 다시 만들기")
    ap.add_argument("--check", action="store_true", help="파일을 바꾸지 않고 다른 것만 찾기 (다르면 종료 코드 1)")
    ap.add_argument("--png", action="store_true", help="SVG가 그대로여도 PNG와 PDF를 다시 만들기")
    a = ap.parse_args()

    new = texts(design_text())
    svgs = {p: t for p, t in new.items() if p.suffix == ".svg"}
    pdfs = {path: ([svgs[SVG / f"{n}.svg"] for n in names], title) for path, (title, names) in PDFS.items()}
    stale = [p for p, t in new.items() if not p.exists() or p.read_text("utf-8") != t]
    pngs = {png_path(p): t for p, t in svgs.items() if a.png or png_mark(png_path(p)) != sha(t)}
    old_pdfs = [p for p, (pages, _) in pdfs.items() if a.png or pdf_mark(p) != sha("".join(pages))]

    for t in dict.fromkeys(notes):
        print("[확인]", t)
    if a.check:
        bad = [*stale, *pngs, *old_pdfs]
        for p in bad:
            print("다름:", p.relative_to(ROOT))
        print("make_all.py를 돌려 다시 만들어 주세요." if bad else f"모두 같아요 (파일 {len(new) + len(svgs) + len(pdfs)}개)")
        return 1 if bad else 0

    for p in stale:
        p.write_text(new[p], encoding="utf-8", newline="\n")
        print("바꿈:", p.relative_to(ROOT))
    if pngs or old_pdfs:
        try:
            import cairosvg  # noqa: F401
        except ImportError:
            print("cairosvg가 없어 PNG와 PDF는 못 만들었어요: pip install cairosvg")
            return 1
        name = font()
        for p, t in pngs.items():
            make_png(t, p, name)
            print("바꿈:", p.relative_to(ROOT))
        for p in old_pdfs:
            pages, title = pdfs[p]
            make_pdf(pages, json.loads(new[DESIGN])["rev"]["date"], sha("".join(pages)), p, name, title)
            print("바꿈:", p.relative_to(ROOT))
    print("끝났어요." if stale or pngs or old_pdfs else "바뀐 것이 없어요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
