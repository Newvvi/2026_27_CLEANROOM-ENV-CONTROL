"""인쇄용 쪽(PDF · PNG) 만들기 — 외부 PDF 라이브러리 없이.

- 좌표는 mm · 원점은 종이 왼쪽 위 · y는 아래로 (그림 좌표와 같음).
- 도형(사각형 · 선 · 마커 칸)은 PDF 벡터 → 어떤 크기로 인쇄해도 가장자리가 또렷해요.
- 글자는 Pillow로 고해상도(기본 12 px/mm ≈ 305 dpi) 그림을 만들어 투명도(SMask)와 함께 넣어요
  (한글 글꼴을 PDF에 넣는 복잡한 과정을 피하려고).
- 그림(보정판)은 무손실(Flate)로 넣어요 · JPEG 압축 없음.
- render_page()는 같은 내용을 PNG로 그려요 (미리 보기 · 시험에서 마커 감지 확인용).
"""
from __future__ import annotations

import io
import os
import time
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

MM_TO_PT: float = 72.0 / 25.4
Color = tuple[float, float, float]  # 0~1 RGB

BLACK: Color = (0.0, 0.0, 0.0)
WHITE: Color = (1.0, 1.0, 1.0)
GRAY: Color = (0.55, 0.55, 0.55)
LIGHT: Color = (0.85, 0.85, 0.85)


def hex_color(h: str) -> Color:
    """"#b8d8f0" → (0.72, 0.85, 0.94)."""
    h = h.lstrip("#")
    return int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0


# ---------------------------------------------------------------- 글꼴
_FONT_CANDIDATES: tuple[tuple[str, str], ...] = (
    # (보통, 굵게) 파일 이름 · 아래 폴더들에서 찾아요 (시스템 글꼴 폴더 · 개인 경로 아님)
    ("malgun.ttf", "malgunbd.ttf"),
    ("NotoSansCJK-Regular.ttc", "NotoSansCJK-Bold.ttc"),
    ("NotoSansKR-Regular.otf", "NotoSansKR-Bold.otf"),
    ("AppleSDGothicNeo.ttc", "AppleSDGothicNeo.ttc"),
    ("NanumGothic.ttf", "NanumGothicBold.ttf"),
)
# 글꼴에 없는 기호는 ASCII로 바꿔 그려요 (예: 나눔고딕에는 → · ≥가 없음)
_FALLBACK: dict[str, str] = {"→": "->", "←": "<-", "↑": "^", "≥": ">=", "≤": "<=", "°": " deg", "×": "x",
                             "—": "-", "–": "-", "①": "1.", "②": "2.", "③": "3.", "⚠": "!"}
_GLYPH_CACHE: dict[tuple[str, str], bool] = {}


def _has_glyph(font: Any, path: Path | None, ch: str) -> bool:
    """글꼴에 ch 모양이 있는지 · 없는 글자(.notdef)와 그림이 같으면 없음으로 봐요."""
    key = (str(path), ch)
    if key not in _GLYPH_CACHE:
        a = font.getmask(ch)
        b = font.getmask("\U0010fffd")
        _GLYPH_CACHE[key] = not (a.size == b.size and bytes(a) == bytes(b))
    return _GLYPH_CACHE[key]


def _safe(s: str, font: Any, path: Path | None) -> str:
    return "".join(_FALLBACK[c] if c in _FALLBACK and not _has_glyph(font, path, c) else c for c in s)


def _font_dirs() -> list[Path]:
    dirs: list[Path] = []
    win = os.environ.get("WINDIR")
    if win:
        dirs.append(Path(win) / "Fonts")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        dirs.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    dirs += [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".fonts",
             Path("/System/Library/Fonts"), Path("/Library/Fonts")]
    return [d for d in dirs if d.is_dir()]


def _find_file(name: str, dirs: list[Path]) -> Path | None:
    for d in dirs:
        p = d / name
        if p.is_file():
            return p
    for d in dirs:  # 리눅스는 하위 폴더 (truetype/nanum/...)
        if d.name in ("Fonts",) and os.name == "nt":
            continue
        for p in d.rglob(name):
            return p
    return None


@dataclass(frozen=True)
class Fonts:
    regular: Path | None
    bold: Path | None

    @property
    def korean(self) -> bool:
        """한글을 그릴 수 있는 글꼴이 있는지 (없으면 영어 문구를 써요)."""
        return self.regular is not None


def find_fonts(user_font: str | None = None) -> Fonts:
    """--font로 받은 글꼴 → 시스템 한글 글꼴 → 없음(영어 문구 + Pillow 기본 글꼴)."""
    if user_font:
        p = Path(user_font)
        if not p.is_file():
            raise FileNotFoundError(f"글꼴 파일이 없어요: {user_font}")
        return Fonts(p, p)
    dirs = _font_dirs()
    for reg, bold in _FONT_CANDIDATES:
        r = _find_file(reg, dirs)
        if r is not None:
            b = _find_file(bold, dirs) or r
            return Fonts(r, b)
    return Fonts(None, None)


_TEXT_CACHE: dict[tuple[Any, ...], tuple[np.ndarray, float, float]] = {}


def text_raster(s: str, size_mm: float, ppm: float, fonts: Fonts, bold: bool = False,
                anchor: str = "la") -> tuple[np.ndarray, float, float]:
    """글자 → (투명도 uint8 [H, W], 왼쪽 위 x 오프셋 mm, y 오프셋 mm) · 오프셋은 기준점(anchor) 기준."""
    from PIL import Image, ImageDraw, ImageFont

    key = (s, round(size_mm, 4), round(ppm, 4), fonts, bold, anchor)
    hit = _TEXT_CACHE.get(key)
    if hit is not None:
        return hit
    size_px = max(4, int(round(size_mm * ppm)))
    path = fonts.bold if bold else fonts.regular
    font = ImageFont.truetype(str(path), size_px) if path else ImageFont.load_default(size=size_px)
    s = _safe(s, font, path)
    l, t, r, b = font.getbbox(s, anchor=anchor)
    w, h = max(1, int(np.ceil(r - l)) + 2), max(1, int(np.ceil(b - t)) + 2)
    img = Image.new("L", (w, h), 0)
    ImageDraw.Draw(img).text((1 - l, 1 - t), s, font=font, fill=255, anchor=anchor)
    out = (np.asarray(img, np.uint8), (l - 1) / ppm, (t - 1) / ppm)
    _TEXT_CACHE[key] = out
    return out


# ---------------------------------------------------------------- 쪽
@dataclass
class Page:
    """한 쪽 · 그리기 명령을 모아 두었다가 PDF 또는 PNG로 내보내요."""
    width_mm: float
    height_mm: float
    ops: list[tuple[Any, ...]] = field(default_factory=list)

    def rect(self, x: float, y: float, w: float, h: float, fill: Color | None = None,
             stroke: Color | None = None, width: float = 0.3) -> None:
        self.ops.append(("rect", x, y, w, h, fill, stroke, width))

    def line(self, x1: float, y1: float, x2: float, y2: float, color: Color = BLACK, width: float = 0.3,
             dash: tuple[float, float] | None = None) -> None:
        self.ops.append(("poly", [(x1, y1), (x2, y2)], False, None, color, width, dash))

    def poly(self, pts: list[tuple[float, float]], closed: bool = True, fill: Color | None = None,
             stroke: Color | None = BLACK, width: float = 0.3, dash: tuple[float, float] | None = None) -> None:
        self.ops.append(("poly", list(pts), closed, fill, stroke, width, dash))

    def circle(self, cx: float, cy: float, r: float, fill: Color | None = None, stroke: Color | None = BLACK,
               width: float = 0.3) -> None:
        self.ops.append(("circle", cx, cy, r, fill, stroke, width))

    def arrow(self, x1: float, y1: float, x2: float, y2: float, color: Color = BLACK, width: float = 0.5,
              head: float = 3.0) -> None:
        """(x1, y1) → (x2, y2) 화살표 · head = 머리 길이 mm."""
        v = np.array([x2 - x1, y2 - y1], float)
        n = float(np.hypot(*v))
        if n < 1e-9:
            return
        u = v / n
        p = np.array([-u[1], u[0]])
        base = np.array([x2, y2]) - u * head
        self.line(x1, y1, float(base[0]), float(base[1]), color, width)
        tip = [(x2, y2), tuple(base + p * head * 0.45), tuple(base - p * head * 0.45)]
        self.poly([(float(a), float(b)) for a, b in tip], closed=True, fill=color, stroke=None)

    def text(self, x: float, y: float, s: str, size: float = 4.0, color: Color = BLACK, anchor: str = "la",
             bold: bool = False) -> None:
        """size = 글자 크기(mm, em) · anchor는 Pillow 규칙 (la 왼쪽-위, mm 가운데, rs 오른쪽-기준선 …)."""
        if s:
            self.ops.append(("text", x, y, s, size, color, anchor, bold))

    def cells(self, x: float, y: float, size: float, cells: np.ndarray) -> None:
        """정사각형 칸 무늬(ArUco 마커) · cells uint8 [n, n] (0 검정 · 255 흰색) → 벡터 사각형."""
        self.ops.append(("cells", x, y, size, np.asarray(cells, np.uint8).copy()))

    def image(self, x: float, y: float, w: float, h: float, pixels: np.ndarray) -> None:
        """회색 그림 uint8 [H, W] (보정판) · 확대 · 축소는 최근접(부드럽게 하지 않음)."""
        self.ops.append(("image", x, y, w, h, np.ascontiguousarray(pixels, np.uint8)))


# ---------------------------------------------------------------- PDF
def _n(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _rgb(c: Color) -> str:
    return f"{_n(c[0])} {_n(c[1])} {_n(c[2])}"


def _runs(cells: np.ndarray, value: int) -> list[tuple[int, int, int]]:
    """칸 배열에서 value인 가로 줄 조각 → [(행, 시작 열, 길이)]."""
    out: list[tuple[int, int, int]] = []
    for r in range(cells.shape[0]):
        c = 0
        row = cells[r]
        while c < row.shape[0]:
            if row[c] == value:
                c0 = c
                while c < row.shape[0] and row[c] == value:
                    c += 1
                out.append((r, c0, c - c0))
            else:
                c += 1
    return out


def _pdf_text_string(s: str) -> str:
    """PDF 정보 사전용 문자열 (UTF-16BE 16진수 · 한글 가능)."""
    return "<FEFF" + s.encode("utf-16-be").hex().upper() + ">"


class _Pdf:
    def __init__(self) -> None:
        self.objs: list[bytes] = []

    def new(self) -> int:
        self.objs.append(b"")
        return len(self.objs)

    def put(self, num: int, body: str | bytes) -> None:
        self.objs[num - 1] = body.encode("latin-1") if isinstance(body, str) else body

    def stream(self, header: str, data: bytes) -> int:
        num = self.new()
        z = zlib.compress(data, 9)
        self.put(num, f"<< {header} /Filter /FlateDecode /Length {len(z)} >>\nstream\n".encode("latin-1")
                 + z + b"\nendstream")
        return num

    def image(self, pixels: np.ndarray, smask: int | None = None) -> int:
        h, w = pixels.shape[:2]
        cs = "/DeviceGray" if pixels.ndim == 2 else "/DeviceRGB"
        extra = f" /SMask {smask} 0 R" if smask else ""
        return self.stream(f"/Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace {cs} "
                           f"/BitsPerComponent 8 /Interpolate false{extra}", pixels.tobytes())

    def write(self, path: Path, root: int, info: int) -> None:
        buf = io.BytesIO()
        buf.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = []
        for i, body in enumerate(self.objs, start=1):
            offsets.append(buf.tell())
            buf.write(f"{i} 0 obj\n".encode("latin-1") + body + b"\nendobj\n")
        xref = buf.tell()
        buf.write(f"xref\n0 {len(self.objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
        for off in offsets:
            buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
        buf.write(f"trailer\n<< /Size {len(self.objs) + 1} /Root {root} 0 R /Info {info} 0 R >>\n"
                  f"startxref\n{xref}\n%%EOF\n".encode("latin-1"))
        path.write_bytes(buf.getvalue())


def write_pdf(pages: list[Page], path: str | Path, fonts: Fonts, title: str = "", text_ppm: float = 12.0) -> Path:
    """쪽들 → PDF 파일 (쪽 크기 = 실제 크기 · 100%로 인쇄)."""
    out = Path(path)
    pdf = _Pdf()
    catalog, pages_num = pdf.new(), pdf.new()
    kids: list[int] = []
    for page in pages:
        W, H = page.width_mm * MM_TO_PT, page.height_mm * MM_TO_PT
        xo: dict[str, int] = {}
        c = io.StringIO()
        c.write(f"q {_n(MM_TO_PT)} 0 0 {_n(-MM_TO_PT)} 0 {_n(H)} cm 0 J 0 j\n")
        for op in page.ops:
            kind = op[0]
            if kind == "rect":
                _, x, y, w, h, fill, stroke, width = op
                if fill is not None:
                    c.write(f"{_rgb(fill)} rg {_n(x)} {_n(y)} {_n(w)} {_n(h)} re f\n")
                if stroke is not None:
                    c.write(f"{_rgb(stroke)} RG {_n(width)} w [] 0 d {_n(x)} {_n(y)} {_n(w)} {_n(h)} re S\n")
            elif kind == "poly":
                _, pts, closed, fill, stroke, width, dash = op
                path_s = f"{_n(pts[0][0])} {_n(pts[0][1])} m " + " ".join(
                    f"{_n(px)} {_n(py)} l" for px, py in pts[1:]) + (" h" if closed else "")
                d = f"[{_n(dash[0])} {_n(dash[1])}] 0 d" if dash else "[] 0 d"
                if fill is not None and closed:
                    c.write(f"{_rgb(fill)} rg {path_s} f\n")
                if stroke is not None:
                    c.write(f"{_rgb(stroke)} RG {_n(width)} w {d} {path_s} S\n")
            elif kind == "circle":
                _, cx, cy, r, fill, stroke, width = op
                k = 0.5523 * r
                p = (f"{_n(cx + r)} {_n(cy)} m "
                     f"{_n(cx + r)} {_n(cy + k)} {_n(cx + k)} {_n(cy + r)} {_n(cx)} {_n(cy + r)} c "
                     f"{_n(cx - k)} {_n(cy + r)} {_n(cx - r)} {_n(cy + k)} {_n(cx - r)} {_n(cy)} c "
                     f"{_n(cx - r)} {_n(cy - k)} {_n(cx - k)} {_n(cy - r)} {_n(cx)} {_n(cy - r)} c "
                     f"{_n(cx + k)} {_n(cy - r)} {_n(cx + r)} {_n(cy - k)} {_n(cx + r)} {_n(cy)} c h")
                if fill is not None:
                    c.write(f"{_rgb(fill)} rg {p} f\n")
                if stroke is not None:
                    c.write(f"{_rgb(stroke)} RG {_n(width)} w [] 0 d {p} S\n")
            elif kind == "cells":
                _, x, y, size, cells = op
                n = cells.shape[0]
                cs = size / n
                parts = [f"{_n(x + c0 * cs)} {_n(y + r * cs)} {_n(ln * cs)} {_n(cs)} re"
                         for r, c0, ln in _runs(cells, 0)]
                c.write("0 0 0 rg " + " ".join(parts) + " f\n" if parts else "")
                parts = [f"{_n(x + c0 * cs)} {_n(y + r * cs)} {_n(ln * cs)} {_n(cs)} re"
                         for r, c0, ln in _runs(cells, 255)]
                c.write("1 1 1 rg " + " ".join(parts) + " f\n" if parts else "")
            elif kind == "image":
                _, x, y, w, h, pixels = op
                name = f"Im{len(xo) + 1}"
                xo[name] = pdf.image(pixels)
                c.write(f"q {_n(w)} 0 0 {_n(-h)} {_n(x)} {_n(y + h)} cm /{name} Do Q\n")
            elif kind == "text":
                _, x, y, s, size, color, anchor, bold = op
                alpha, ox, oy = text_raster(s, size, text_ppm, fonts, bold, anchor)
                h_px, w_px = alpha.shape
                col = np.empty((h_px, w_px, 3), np.uint8)
                col[:] = [int(round(v * 255)) for v in color]
                mask = pdf.image(alpha)
                name = f"Im{len(xo) + 1}"
                xo[name] = pdf.image(col, smask=mask)
                w, h = w_px / text_ppm, h_px / text_ppm
                c.write(f"q {_n(w)} 0 0 {_n(-h)} {_n(x + ox)} {_n(y + oy + h)} cm /{name} Do Q\n")
            else:
                raise ValueError(f"모르는 그리기 명령: {kind}")
        c.write("Q\n")
        content = pdf.stream("", c.getvalue().encode("latin-1"))
        res = " ".join(f"/{k} {v} 0 R" for k, v in xo.items())
        pnum = pdf.new()
        pdf.put(pnum, f"<< /Type /Page /Parent {pages_num} 0 R /MediaBox [0 0 {_n(W)} {_n(H)}] "
                      f"/Resources << /XObject << {res} >> >> /Contents {content} 0 R >>")
        kids.append(pnum)
    pdf.put(pages_num, f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>")
    pdf.put(catalog, f"<< /Type /Catalog /Pages {pages_num} 0 R >>")
    info = pdf.new()
    stamp = time.strftime("D:%Y%m%d%H%M%S")
    pdf.put(info, f"<< /Title {_pdf_text_string(title)} /Producer (pi/vision/markers.py) /CreationDate ({stamp}) >>")
    out.parent.mkdir(parents=True, exist_ok=True)
    pdf.write(out, catalog, info)
    return out


# ---------------------------------------------------------------- PNG
def _px(v: float, ppm: float) -> int:
    return int(round(v * ppm))


def _c255(c: Color) -> tuple[int, int, int]:
    return int(round(c[0] * 255)), int(round(c[1] * 255)), int(round(c[2] * 255))


def _dashed(draw: Any, pts: list[tuple[float, float]], color: tuple[int, int, int], width: int,
            dash: tuple[float, float]) -> None:
    on, off = dash
    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
        length = float(np.hypot(x2 - x1, y2 - y1))
        if length <= 0:
            continue
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        t = 0.0
        while t < length:
            t2 = min(length, t + on)
            draw.line([(x1 + ux * t, y1 + uy * t), (x1 + ux * t2, y1 + uy * t2)], fill=color, width=width)
            t = t2 + off


def render_page(page: Page, ppm: float, fonts: Fonts) -> np.ndarray:
    """쪽 → RGB uint8 [H, W, 3] (ppm = px/mm)."""
    from PIL import Image, ImageDraw

    W, H = max(1, _px(page.width_mm, ppm)), max(1, _px(page.height_mm, ppm))
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    for op in page.ops:
        kind = op[0]
        if kind == "rect":
            _, x, y, w, h, fill, stroke, width = op
            box = [_px(x, ppm), _px(y, ppm), _px(x + w, ppm) - 1, _px(y + h, ppm) - 1]
            if box[2] < box[0] or box[3] < box[1]:
                continue
            if fill is not None:
                draw.rectangle(box, fill=_c255(fill))
            if stroke is not None:
                draw.rectangle(box, outline=_c255(stroke), width=max(1, _px(width, ppm)))
        elif kind == "poly":
            _, pts, closed, fill, stroke, width, dash = op
            p = [(px * ppm, py * ppm) for px, py in pts]
            if fill is not None and closed:
                draw.polygon(p, fill=_c255(fill))
            if stroke is not None:
                lw = max(1, _px(width, ppm))
                q = p + [p[0]] if closed else p
                if dash:
                    _dashed(draw, q, _c255(stroke), lw, (dash[0] * ppm, dash[1] * ppm))
                else:
                    draw.line(q, fill=_c255(stroke), width=lw)
        elif kind == "circle":
            _, cx, cy, r, fill, stroke, width = op
            box = [(cx - r) * ppm, (cy - r) * ppm, (cx + r) * ppm, (cy + r) * ppm]
            draw.ellipse(box, fill=_c255(fill) if fill is not None else None,
                         outline=_c255(stroke) if stroke is not None else None, width=max(1, _px(width, ppm)))
        elif kind == "cells":
            _, x, y, size, cells = op
            n = cells.shape[0]
            cs = size / n
            for r in range(n):
                for col in range(n):
                    v = int(cells[r, col])
                    draw.rectangle([_px(x + col * cs, ppm), _px(y + r * cs, ppm),
                                    _px(x + (col + 1) * cs, ppm) - 1, _px(y + (r + 1) * cs, ppm) - 1],
                                   fill=(v, v, v))
        elif kind == "image":
            _, x, y, w, h, pixels = op
            size = (max(1, _px(x + w, ppm) - _px(x, ppm)), max(1, _px(y + h, ppm) - _px(y, ppm)))
            im = Image.fromarray(pixels).resize(size, Image.NEAREST).convert("RGB")
            canvas.paste(im, (_px(x, ppm), _px(y, ppm)))
        elif kind == "text":
            _, x, y, s, size, color, anchor, bold = op
            alpha, ox, oy = text_raster(s, size, ppm, fonts, bold, anchor)
            a = Image.fromarray(alpha)
            layer = Image.new("RGB", a.size, _c255(color))
            canvas.paste(layer, (_px(x + ox, ppm), _px(y + oy, ppm)), mask=a)
    return np.asarray(canvas, np.uint8)


def save_png(page: Page, path: str | Path, ppm: float, fonts: Fonts) -> Path:
    from PIL import Image

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    dpi = ppm * 25.4
    Image.fromarray(render_page(page, ppm, fonts)).save(out, dpi=(dpi, dpi))
    return out
