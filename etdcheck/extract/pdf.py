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


_NEAR_EDGE = 28 * 72 / 25.4  # images closer than 28 mm to an edge are measured by their ink, not their box


def _ink_box(doc, pg, info) -> tuple[float, float, float, float]:
    """An image's box shrunk to its non-white pixels when the box comes near the page edge: a logo saved with white
    padding is not content in the margin (held-out-2 7861, title-page banner). Unrotated images only."""
    x0, y0, x1, y1 = info["bbox"]
    W, H = pg.rect.width, pg.rect.height
    if not info.get("xref") or min(x0, y0, W - x1, H - y1) > _NEAR_EDGE or x1 - x0 < 20 or y1 - y0 < 20:
        return (x0, y0, x1, y1)
    t = info.get("transform")
    if t and (abs(t[1]) > 1e-3 or abs(t[2]) > 1e-3 or t[0] <= 0 or t[3] <= 0):
        return (x0, y0, x1, y1)  # rotated or flipped: keep the box
    try:
        pix = pymupdf.Pixmap(doc, info["xref"])
        if pix.n - pix.alpha != 3:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
        if pix.alpha:
            pix = pymupdf.Pixmap(pix, 0)
        step = max(1, max(pix.width, pix.height) // 200)
        w, h, n, buf = pix.width, pix.height, pix.n, pix.samples
        xs, ys = [], []
        for yy in range(0, h, step):
            row = yy * pix.stride
            for xx in range(0, w, step):
                k = row + xx * n
                if min(buf[k], buf[k + 1], buf[k + 2]) < 200:
                    xs.append(xx)
                    ys.append(yy)
        if not xs:
            return (x0, y0, x1, y1)
        sx, sy = (x1 - x0) / w, (y1 - y0) / h
        return (x0 + min(xs) * sx, y0 + min(ys) * sy, x0 + (max(xs) + step) * sx, y0 + (max(ys) + step) * sy)
    except Exception:
        return (x0, y0, x1, y1)


def _covered_text(pg) -> set[tuple[str, int, int]]:
    """Text in the top or bottom margin that a later opaque white box paints over (a Word footer pasted over another
    footer's page numbers: held-out-2 7861). Returns (text, x0, y0) keys of the hidden spans; empty in most PDFs."""
    H = pg.rect.height
    try:
        boxes = [
            (dr["seqno"], dr["rect"])
            for dr in pg.get_drawings()[:500]
            if dr.get("fill") == (1.0, 1.0, 1.0)
            and (dr.get("fill_opacity") or 1.0) >= 0.99
            and (dr["rect"].y0 > 0.85 * H or dr["rect"].y1 < 0.15 * H)
            and dr["rect"].width < 0.5 * pg.rect.width
        ]
        if not boxes:
            return set()
        out = set()
        for t in pg.get_texttrace():
            if t["type"] != 0 or t.get("opacity", 1) == 0:
                continue
            b = pymupdf.Rect(t["bbox"])
            for seq, r in boxes:
                if seq > t["seqno"] and r.contains(pymupdf.Point((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2)):
                    text = "".join(chr(c[0]) for c in t["chars"]).strip()
                    if text:
                        out.add((text, round(t["bbox"][0]), round(t["bbox"][1])))
        return out
    except Exception:  # malformed drawings or text trace: keep everything
        return set()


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
        covered = _covered_text(pg)
        for block in d["blocks"]:
            if block.get("type") != 0:
                continue
            for ln in block["lines"]:
                spans = []
                for s in ln["spans"]:
                    if not s["text"]:
                        continue
                    if covered and (s["text"].strip(), round(s["bbox"][0]), round(s["bbox"][1])) in covered:
                        continue  # painted over by a white box drawn later: not visible (held-out-2 7861)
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
        raw_images = []
        for info in pg.get_image_info(xrefs=True):
            raw_images.append(_transform(info["bbox"], mat))
            page.images.append(_transform(_ink_box(doc, pg, info), mat))
        try:
            for dr in pg.get_drawings()[:500]:
                page.drawings.append(_transform(dr["rect"], mat))
        except Exception:
            pass
        n_chars = sum(len(ln.text) for ln in page.lines)
        img_area = sum((b[2] - b[0]) * (b[3] - b[1]) for b in raw_images)  # a scanned page's image box, padding and all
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
