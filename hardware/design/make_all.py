#!/usr/bin/env python3
"""설계에서 나오는 것을 한 번에 다시 만들어요.

  python3 hardware/design/make_all.py           모두 다시 만들기
  python3 hardware/design/make_all.py --check   파일은 그대로 두고, 다시 만들면 달라지는 것이 있는지만 보기 (있으면 종료 코드 1)

순서: gen_design.js → design.json → 3D 페이지 · 그림(SVG) · 표 → PNG · PDF
필요한 것: Python 3.11 이상 · Node.js (설계 치수를 바꿀 때) · cairosvg (PNG와 PDF를 만들 때)
three r128은 3D 페이지 안에 든 것을 꺼내 써요 (따로 설치하지 않아요).
"""
from __future__ import annotations

import argparse
import hashlib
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
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE / "tools"), str(HERE)]
sys.dont_write_bytecode = True

import air_shower  # noqa: E402
import cut_sheet  # noqa: E402
import exhibition  # noqa: E402
import gen_pinmap  # noqa: E402
import gen_solder  # noqa: E402
import gen_wiring  # noqa: E402
import harness  # noqa: E402
import overview  # noqa: E402
import readme_figs  # noqa: E402
import return_flap  # noqa: E402
import sensor_table  # noqa: E402

DESIGN = HERE / "design.json"
LATEST = ROOT / "docs/3d/design_latest.json"
PAGE = ROOT / "docs/3d/cleanroom_3d_editor.html"
IMAGES = ROOT / "docs/images"
PDFS = {"wiring_": (IMAGES / "wiring.pdf", "클린룸 전기 도면"), "pinmap_": (IMAGES / "pinmap.pdf", "클린룸 핀맵"),
        "solder_": (IMAGES / "solder.pdf", "클린룸 납땜 배치도")}    # 그림 이름의 앞부분 → PDF, 제목
PNG_W = 1600                                    # PNG 폭 (px)
BOARD, THICK = (90, 60), 0.5                    # 우드락 판 크기와 두께 (cm)
PICS = {"sensor": "sensor_table", "flap": "return_flap", "door": "air_shower", "exh": "exhibition_camera"}    # 3D 페이지 버튼 → 그림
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


def texts(raw: str) -> dict[Path, str]:
    doc = json.loads(raw)
    out: dict[Path, str] = {DESIGN: raw, LATEST: raw}
    draws = [t.draw(doc) for t in (overview, sensor_table, return_flap, air_shower, exhibition)]
    draws += [f(doc) for f in readme_figs.FIGS]
    draws += gen_wiring.sheets(doc) + gen_pinmap.sheets(doc) + gen_solder.sheets(doc)
    for sh, h in draws:
        notes.extend(f"{sh.name}: {p}" for p in sh.problems(h))
        out[IMAGES / f"{sh.name}.svg"] = sh.svg(h)

    page = PAGE.read_text("utf-8")
    page = between(page, '<script type="application/json" id="seed">', "</script>", raw.replace("</", "<\\/"), PAGE.name)
    for key, name in PICS.items():
        page = between(page, f"<!-- 자동: {name}.svg -->", "<!-- /자동 -->", "\n" + out[IMAGES / f"{name}.svg"], PAGE.name)
    out[PAGE] = page

    objs = doc["objects"]
    for md, mark, body in ((ROOT / "hardware/harness.md", "harness.py", harness.report(objs)),
                           (ROOT / "hardware/cut-sheet.md", "cut_sheet.py --board 90 60", cut_sheet.report(objs, BOARD, THICK))):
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

    pdf = cairocffi.PDFSurface(str(path), 10, 10)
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
    with path.open("ab") as f:                           # PDF 끝에 붙이는 주석 줄
        f.write(f"%svg-sha256 {mark}\n".encode())


# ── 4. 견주기 · 쓰기 ──
def main() -> int:
    ap = argparse.ArgumentParser(description="설계에서 나오는 그림 · 표 · 3D 페이지를 다시 만들기")
    ap.add_argument("--check", action="store_true", help="파일을 바꾸지 않고 다른 것만 찾기 (다르면 종료 코드 1)")
    ap.add_argument("--png", action="store_true", help="SVG가 그대로여도 PNG와 PDF를 다시 만들기")
    a = ap.parse_args()

    new = texts(design_text())
    svgs = {p: t for p, t in new.items() if p.suffix == ".svg"}
    pdfs = {path: ([t for p, t in sorted(svgs.items()) if p.name.startswith(pre)], title) for pre, (path, title) in PDFS.items()}
    stale = [p for p, t in new.items() if not p.exists() or p.read_text("utf-8") != t]
    pngs = [p.with_suffix(".png") for p, t in svgs.items() if a.png or png_mark(p.with_suffix(".png")) != sha(t)]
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
        for p in pngs:
            make_png(svgs[p.with_suffix(".svg")], p, name)
            print("바꿈:", p.relative_to(ROOT))
        for p in old_pdfs:
            pages, title = pdfs[p]
            make_pdf(pages, json.loads(new[DESIGN])["rev"]["date"], sha("".join(pages)), p, name, title)
            print("바꿈:", p.relative_to(ROOT))
    print("끝났어요." if stale or pngs or old_pdfs else "바뀐 것이 없어요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
