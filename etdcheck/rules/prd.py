"""PRD: production specifications (25.6.1-25.6.3)."""

from __future__ import annotations

from collections import Counter
from statistics import median

from ..extract.model import Page, Span, pt_to_mm
from ..extract.structure import ruled_regions
from .base import Context, ev, failed, not_checkable, page_list, passed, rule
from .declared import with_declared
from .prd_names import TNR, TNR_EQUIVALENTS, font_family  # noqa: F401
from .spacing import SINGLE_MAX, describe, page_ratio

KNOWN_SIZES_MM = {
    "A4": (210.0, 297.0),
    "Letter": (215.9, 279.4),
    "Legal": (215.9, 355.6),
    "A5": (148.0, 210.0),
    "A3": (297.0, 420.0),
    "B5": (176.0, 250.0),
}


def _size_name(w_mm: float, h_mm: float) -> str:
    a, b = sorted((w_mm, h_mm))
    for name, (x, y) in KNOWN_SIZES_MM.items():
        if abs(a - x) <= 2 and abs(b - y) <= 2:
            return name
    return f"{w_mm:.1f} x {h_mm:.1f} mm"


@rule("PRD-01")
@with_declared("page_size")
def a4_pages(ctx: Context, spec) -> object:
    w0, h0, tol = spec.params["width_mm"], spec.params["height_mm"], spec.params["tolerance_mm"]
    bad = []
    sizes = Counter()
    for p in ctx.doc.pages:
        w, h = pt_to_mm(p.width), pt_to_mm(p.height)
        a, b = sorted((w, h))
        sizes[_size_name(w, h)] += 1
        if abs(a - w0) > tol or abs(b - h0) > tol:
            bad.append(p)
    if not bad:
        return passed(f"All {len(ctx.doc.pages)} pages are A4.", page_sizes=dict(sizes))
    names = Counter(_size_name(pt_to_mm(p.width), pt_to_mm(p.height)) for p in bad)
    desc = ", ".join(f"{n} x {k}" for k, n in names.most_common())
    return failed(
        f"{len(bad)} of {len(ctx.doc.pages)} pages are not A4 ({desc}); pages {page_list(bad)}.",
        [ev(p) for p in bad],
        page_sizes=dict(sizes),
        non_a4_pages=len(bad),
    )


# ---------------------------------------------------------------- body text helpers


def body_pages(ctx: Context) -> list[Page]:
    """Main-text pages if the main text was found, else everything after the first pages."""
    start = ctx.structure.main_start
    if start is None:
        start = min(3, len(ctx.doc.pages))
    end = ctx.structure.main_end if ctx.structure.main_end is not None and ctx.structure.main_end >= start else len(ctx.doc.pages) - 1
    # references and appendices excluded (held-out 5880: an 8 pt questionnaire in the appendices)
    return [p for p in ctx.doc.pages[start : end + 1] if not p.scanned and not p.is_blank]


def body_spans(page: Page) -> list[Span]:
    return [s for ln in page.content_lines for s in ln.spans if s.text.strip()]


def _inside(bbox, region, pad: float = 2.0) -> bool:
    return bbox[0] >= region[0] - pad and bbox[1] >= region[1] - pad and bbox[2] <= region[2] + pad and bbox[3] <= region[3] + pad


def _size_key(size: float) -> float:
    return round(size * 2) / 2


def _dominant(counter: Counter) -> tuple[object, float]:
    total = sum(counter.values())
    if not total:
        return None, 0.0
    key, n = counter.most_common(1)[0]
    return key, n / total


@rule("PRD-02")
@with_declared("body_size")
def body_size(ctx: Context, spec) -> object:
    target, tol = spec.params["body_size_pt"], spec.params["tolerance_pt"]
    pages = body_pages(ctx)
    overall: Counter = Counter()
    off_pages = []
    for p in pages:
        c: Counter = Counter()
        tables = ruled_regions(p) if p.drawings else []
        for ln in p.content_lines:
            if tables and any(_inside(ln.bbox, r) for r in tables):
                continue  # table text may be smaller (held-out 5880: 11 pt tables on 12 pt pages)
            for s in ln.spans:
                if s.text.strip():
                    c[_size_key(s.size)] += s.n_chars
        overall.update(c)
        size, _share = _dominant(c)
        if size is not None and sum(c.values()) >= 300 and abs(size - target) > tol:
            off_pages.append((p, size))
    size, share = _dominant(overall)
    if size is None:
        return not_checkable("No body text found.")
    measured = {
        "dominant_size_pt": size,
        "share_at_dominant": round(share, 3),
        "pages_checked": len(pages),
        "top_sizes": {str(k): v for k, v in overall.most_common(4)},
    }
    if abs(size - target) > tol:
        return failed(
            f"Body text is {size:g} pt (on {share:.0%} of main-text characters); {target} pt required.",
            [ev(p, note=f"{s:g} pt") for p, s in off_pages[:50]],
            **measured,
        )
    limit = max(3, 0.10 * len(pages))
    if len(off_pages) >= limit:
        return failed(
            f"Body text is {target} pt overall, but {len(off_pages)} main-text pages are mostly another size; pages {page_list([p for p, _ in off_pages])}.",
            [ev(p, note=f"{s:g} pt") for p, s in off_pages[:50]],
            off_pages=len(off_pages),
            **measured,
        )
    note = f" ({len(off_pages)} page(s) mostly in another size, e.g. tables)" if off_pages else ""
    return passed(f"Body text is {size:g} pt{note}.", off_pages=len(off_pages), **measured)


@rule("PRD-03")
@with_declared("body_font")
def body_font(ctx: Context, spec) -> object:
    c: Counter = Counter()
    raw: Counter = Counter()
    for p in body_pages(ctx):
        for s in body_spans(p):
            c[font_family(s.font)] += s.n_chars
            raw[s.font] += s.n_chars
    fam, share = _dominant(c)
    if fam is None:
        return not_checkable("No body text found.")
    measured = {"dominant_font": raw.most_common(1)[0][0], "share": round(share, 3), "top_fonts": dict(raw.most_common(4))}
    if fam in TNR:
        return passed(f"Body text is in Times New Roman ({share:.0%} of main-text characters).", **measured)
    if fam in TNR_EQUIVALENTS:
        return passed(f"Body text is in {measured['dominant_font']}, a Times-compatible typeface.", equivalent=True, **measured)
    return failed(
        f"Body text is in {measured['dominant_font']}; Times New Roman is preferred (25.6.2 says preferred, not required).",
        **measured,
    )


# ---------------------------------------------------------------- margins


def _trimmed(s) -> tuple[float, float, float, float]:
    """A span's box without its trailing spaces (Word keeps them in the text layer; held-out-2 7861 measured 24.3 mm
    where the ink ends at 25.4 mm)."""
    x0, y0, x1, y1 = s.bbox
    n, k = len(s.text), len(s.text) - len(s.text.rstrip())
    if 0 < k < n:
        x1 -= (x1 - x0) * k / n
    return (x0, y0, x1, y1)


def _content_box(p: Page) -> tuple[float, float, float, float] | None:
    boxes = [_trimmed(s) for s in body_spans(p)]
    page_area = p.width * p.height
    # images that touch the page edge are full-bleed backgrounds or borders, not content set inside the margins (8478)
    edge = 1.0
    boxes += [
        b
        for b in p.images
        if (b[2] - b[0]) * (b[3] - b[1]) < 0.9 * page_area
        and b[0] > edge
        and b[1] > edge
        and b[2] < p.width - edge
        and b[3] < p.height - edge
    ]
    boxes = [b for b in boxes if b[2] > 0 and b[3] > 0 and b[0] < p.width and b[1] < p.height]
    if not boxes:
        return None
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def page_margins(p: Page) -> dict | None:
    box = _content_box(p)
    if box is None:
        return None
    return {
        "left": pt_to_mm(max(box[0], 0)),
        "top": pt_to_mm(max(box[1], 0)),
        "right": pt_to_mm(max(p.width - box[2], 0)),
        "bottom": pt_to_mm(max(p.height - box[3], 0)),
    }


def _portrait_pages(ctx: Context) -> list[Page]:
    return [p for p in ctx.doc.pages if not p.scanned and not p.is_blank and p.height >= p.width]


@rule("PRD-05")
@with_declared("left_margin")
def binding_margin(ctx: Context, spec) -> object:
    return _margin_rule(ctx, spec, ("left",), "Left (binding) margin", "is")


@rule("PRD-06")
@with_declared("other_margins")
def other_margins(ctx: Context, spec) -> object:
    return _margin_rule(ctx, spec, ("top", "bottom", "right"), "Top, bottom and outer margins", "are")


def _margin_rule(ctx: Context, spec, sides: tuple[str, ...], label: str, verb: str):
    min_mm, tol = spec.params["min_mm"], spec.params["tolerance_mm"]
    pages = _portrait_pages(ctx)
    bad = []
    mins = {s: None for s in sides}
    for p in pages:
        m = page_margins(p)
        if m is None:
            continue
        for s in sides:
            mins[s] = m[s] if mins[s] is None else min(mins[s], m[s])
        short = [s for s in sides if m[s] < min_mm - tol]
        if short:
            bad.append((p, {s: round(m[s], 1) for s in short}))
    measured = {f"min_{s}_margin_mm": (round(v, 1) if v is not None else None) for s, v in mins.items()}
    measured["pages_checked"] = len(pages)
    skipped = len([p for p in ctx.doc.pages if p.height < p.width])
    if skipped:
        measured["landscape_pages_skipped"] = skipped
    if not pages:
        return not_checkable("No text pages to measure.")
    if not bad:
        return passed(f"{label} {verb} at least {min_mm} mm on all {len(pages)} measured pages.", **measured)
    worst_side, worst = min(((s, v) for _, d in bad for s, v in d.items()), key=lambda t: t[1])
    return failed(
        f"{label}: {len(bad)} of {len(pages)} pages fall below {min_mm} mm (smallest: {worst_side} {worst} mm); pages {page_list([p for p, _ in bad])}.",
        [ev(p, note=", ".join(f"{s} {v} mm" for s, v in d.items())) for p, d in bad[:100]],
        pages_below=len(bad),
        **measured,
    )


# ---------------------------------------------------------------- line spacing


@rule("PRD-04")
@with_declared("body_spacing")
def body_spacing(ctx: Context, spec) -> object:
    # Decision (December 7, 2026): double or one-and-a-half spacing accepted (25.6.2 vs 25.2).
    # Single spacing is allowed for footnotes and indented quotations: only full-width lines at
    # the body size are measured, so footnotes (smaller) and indented quotations (narrower) drop out.
    st = ctx.structure
    pages = body_pages(ctx)
    if st.main_end is not None:
        pages = [p for p in pages if p.index <= st.main_end]
    body = st.body_size
    per_page = []
    for p in pages:
        r, n = page_ratio(p, body)
        if r is not None and n >= 6:
            per_page.append((p, r))
    if not per_page:
        return not_checkable("Not enough running text to measure line spacing.")
    overall = round(median(r for _p, r in per_page), 2)
    single = [(p, r) for p, r in per_page if r <= SINGLE_MAX]
    measured = {
        "line_pitch_to_size": overall,
        "spacing": describe(overall),
        "pages_measured": len(per_page),
        "single_spaced_pages": len(single),
    }
    if overall <= SINGLE_MAX:
        return failed(
            f"Body text is single-spaced (line pitch {overall} x font size on {len(per_page)} measured pages); 1.5 or double spacing required.",
            [ev(p, note=f"pitch {r:.2f} x size") for p, r in single[:50]],
            **measured,
        )
    limit = max(3, 0.10 * len(per_page))
    if len(single) >= limit:
        return failed(
            f"Body text is {describe(overall)}-spaced overall, but {len(single)} main-text pages are single-spaced; pages {page_list([p for p, _ in single])}.",
            [ev(p, note=f"pitch {r:.2f} x size") for p, r in single[:50]],
            **measured,
        )
    note = f" ({len(single)} page(s) single-spaced, e.g. block quotations or lists)" if single else ""
    return passed(f"Body text is {describe(overall)}-spaced (line pitch {overall} x font size){note}.", **measured)
