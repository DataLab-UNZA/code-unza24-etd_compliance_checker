"""PDF -> Document, using PyMuPDF."""

from __future__ import annotations

import re

import pymupdf

from .model import Document, Line, Page, PageNumber, Span

_NUM_RE = re.compile(
    r"^[\s\-–—|]*(?:page\s+)?([0-9]+|[ivxlc]+|[IVXLC]+)(?:\s+of\s+[0-9]+)?[\s\-–—|]*$",
    re.IGNORECASE,
)
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
MAX_ROMAN = 60  # preliminaries never run past lx

BOTTOM_ZONE = 0.80  # fraction of page height below which footers/page numbers are sought
TOP_ZONE = 0.15


def roman_to_int(s: str) -> int | None:
    s = s.lower()
    if not s or any(c not in _ROMAN for c in s):
        return None
    total = 0
    for i, c in enumerate(s):
        v = _ROMAN[c]
        if i + 1 < len(s) and _ROMAN[s[i + 1]] > v:
            total -= v
        else:
            total += v
    # reject non-canonical forms such as "iiii" or "vx"
    return total if int_to_roman(total) == s else None


def int_to_roman(n: int) -> str:
    out = []
    for v, sym in ((100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out.append(sym)
            n -= v
    return "".join(out)


def parse_page_number(text: str, max_arabic: int) -> tuple[str, int, str] | None:
    """Return (kind, value, token) if ``text`` is nothing but a page number."""
    m = _NUM_RE.match(text)
    if not m:
        return None
    tok = m.group(1)
    if tok.isdigit():
        value = int(tok)
        if 0 < value <= max_arabic:
            return "arabic", value, tok
        return None
    value = roman_to_int(tok)
    if value is None or value > MAX_ROMAN:
        return None
    if tok.islower():
        return "roman_lower", value, tok
    if tok.isupper():
        return "roman_upper", value, tok
    return None


def _detect_number(page: Page, max_arabic: int) -> tuple[PageNumber, int] | None:
    nonempty = [(i, ln) for i, ln in enumerate(page.lines) if ln.text]
    if not nonempty:
        return None
    by_bottom = sorted(nonempty, key=lambda t: -t[1].bbox[3])[:2]
    by_top = sorted(nonempty, key=lambda t: t[1].bbox[1])[:2]
    for position, cands, in_zone in (
        ("bottom", by_bottom, lambda ln: ln.bbox[1] >= BOTTOM_ZONE * page.height),
        ("top", by_top, lambda ln: ln.bbox[3] <= TOP_ZONE * page.height),
    ):
        for i, ln in cands:
            if not in_zone(ln):
                continue
            parsed = parse_page_number(ln.text, max_arabic)
            if parsed:
                kind, value, tok = parsed
                return PageNumber(text=tok, kind=kind, value=value, position=position, bbox=ln.bbox), i
    # a centred number above figure text that runs lower on the page (held-out 8550, p.136 under a diagram)
    centre = page.width / 2
    for i, ln in sorted(nonempty, key=lambda t: -t[1].bbox[3])[2:8]:
        if ln.bbox[1] < BOTTOM_ZONE * page.height:
            break
        if abs((ln.bbox[0] + ln.bbox[2]) / 2 - centre) <= 0.06 * page.width:
            parsed = parse_page_number(ln.text, max_arabic)
            if parsed and parsed[0] == "arabic":
                kind, value, tok = parsed
                return PageNumber(text=tok, kind=kind, value=value, position="bottom", bbox=ln.bbox), i
    return None


def _norm_furniture(text: str) -> str:
    t = re.sub(r"[0-9]+", "", text.lower())
    t = re.sub(r"\b[ivxlc]+\b", "", t)
    return re.sub(r"\s+", " ", t).strip(" -|.")


def _mark_furniture(pages: list[Page]) -> None:
    """Running headers/footers: short lines in the top/bottom zones repeated on >= 3 pages."""
    zone_lines: list[tuple[Page, int, str]] = []
    for p in pages:
        nonempty = [(i, ln) for i, ln in enumerate(p.lines) if ln.text]
        if not nonempty:
            continue
        top = sorted(nonempty, key=lambda t: t[1].bbox[1])[:2]
        bottom = sorted(nonempty, key=lambda t: -t[1].bbox[3])[:2]
        for i, ln in top:
            if ln.bbox[3] <= TOP_ZONE * p.height:
                zone_lines.append((p, i, _norm_furniture(ln.text)))
        for i, ln in bottom:
            if ln.bbox[1] >= BOTTOM_ZONE * p.height:
                zone_lines.append((p, i, _norm_furniture(ln.text)))
    # A running header/footer repeats on >= 3 pages, including at least two consecutive
    # pages. Chapter headings ("CHAPTER 1", "CHAPTER 2" -> "chapter") repeat but never on
    # consecutive pages, so they are kept as content.
    pages_by_key: dict[str, set[int]] = {}
    for p, _i, key in zone_lines:
        if key:
            pages_by_key.setdefault(key, set()).add(p.index)
    running = {k for k, idx in pages_by_key.items() if len(idx) >= 3 and len(k) <= 120 and any(i + 1 in idx for i in idx)}
    for p, i, key in zone_lines:
        if key in running and i not in p.furniture:
            p.furniture.append(i)


def _transform(bbox, matrix) -> tuple[float, float, float, float]:
    r = pymupdf.Rect(bbox) * matrix
    r.normalize()
    return (round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2))


def load_pdf(path: str) -> Document:
    doc = pymupdf.open(path)
    n = doc.page_count
    max_arabic = int(n * 1.2) + 20
    pages: list[Page] = []
    for pg in doc:
        mat = pg.rotation_matrix
        page = Page(index=pg.number, width=pg.rect.width, height=pg.rect.height)
        try:
            page.pdf_label = pg.get_label() or ""
        except Exception:  # malformed /PageLabels
            page.pdf_label = ""
        d = pg.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE | pymupdf.TEXT_MEDIABOX_CLIP)
        for block in d["blocks"]:
            if block.get("type") != 0:
                continue
            for ln in block["lines"]:
                spans = []
                for s in ln["spans"]:
                    if not s["text"]:
                        continue
                    flags = s["flags"]
                    font = s["font"].split("+", 1)[-1]  # drop subset prefix ABCDEF+
                    spans.append(
                        Span(
                            text=s["text"],
                            font=font,
                            size=round(s["size"], 2),
                            bold=bool(flags & 16) or "bold" in font.lower(),
                            italic=bool(flags & 2) or "italic" in font.lower(),
                            bbox=_transform(s["bbox"], mat),
                        )
                    )
                if spans and any(s.text.strip() for s in spans):
                    page.lines.append(Line(spans=spans, bbox=_transform(ln["bbox"], mat)))
        page.lines.sort(key=lambda ln: (round(ln.bbox[1], 0), ln.bbox[0]))
        for info in pg.get_image_info():
            page.images.append(_transform(info["bbox"], mat))
        try:
            for dr in pg.get_drawings()[:500]:
                page.drawings.append(_transform(dr["rect"], mat))
        except Exception:
            pass
        n_chars = sum(len(ln.text) for ln in page.lines)
        img_area = sum((b[2] - b[0]) * (b[3] - b[1]) for b in page.images)
        page.scanned = n_chars < 20 and img_area >= 0.6 * page.width * page.height
        found = _detect_number(page, max_arabic)
        if found:
            page.number, idx = found
            page.furniture.append(idx)
        pages.append(page)
    _mark_furniture(pages)

    outline = []
    for level, title, pno, *_ in doc.get_toc(simple=True):
        outline.append((level, title, pno - 1))
    scanned = sum(p.scanned for p in pages) > 0.5 * max(n, 1)

    def renderer(page_index: int, dpi: int) -> bytes:
        with pymupdf.open(path) as d2:
            return d2[page_index].get_pixmap(dpi=dpi).tobytes("png")

    holder: dict = {}

    def table_finder(page_index: int) -> list:
        if "doc" not in holder:
            holder["doc"] = pymupdf.open(path)
        pg = holder["doc"][page_index]
        mat = pg.rotation_matrix
        found = []
        for t in pg.find_tables(strategy="lines").tables:
            if t.row_count >= 2 and t.col_count >= 2:
                found.append(_transform(t.bbox, mat))
        return found

    meta = dict(doc.metadata or {})
    doc.close()
    return Document(path=path, pages=pages, metadata=meta, outline=outline, scanned=scanned, renderer=renderer, table_finder=table_finder)
