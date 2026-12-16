"""LNG: language and style rules that need structure (25.5(f), 25.5(h))."""

from __future__ import annotations

import re

from ..extract.model import Line, Page
from ..extract.structure import Caption, name_kind, ruled_regions
from .base import Context, ev, failed, not_checkable, page_list, passed, rule

_PCT_RE = re.compile(r"\d\s?%")
_WORD_RE = re.compile(r"[A-Za-z]{3,}")
_SOURCE_RE = re.compile(r"(^|\b)(sources?|adapted\s+from|reproduced\s+from|data\s+from|credit)\s*([:.\-–]|$)", re.IGNORECASE)
_CITED_RE = re.compile(r"\([^()]*[A-Za-z][^()]*\b(?:19|20)\d{2}[a-z]?\)")  # "(Raphael. G, 2016)" in the caption
_SOURCE_START_RE = re.compile(r"^\s*(\(?(?:sources?|adapted|reproduced|courtesy|after)\b)", re.IGNORECASE)


def _inside(bbox, region, pad: float = 2.0) -> bool:
    cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
    return region[0] - pad <= cx <= region[2] + pad and region[1] - pad <= cy <= region[3] + pad


def _paragraph_like(ln: Line, text_width: float) -> bool:
    """Running text, not a table row: wide line with several ordinary words."""
    t = ln.text
    words = _WORD_RE.findall(t)
    nums = re.findall(r"\d+(?:[.,]\d+)?", t)
    return (ln.bbox[2] - ln.bbox[0]) >= 0.55 * text_width and len(words) >= 6 and len(words) >= 1.5 * len(nums)


@rule("LNG-07")
def percent_in_text(ctx: Context, spec):
    st = ctx.structure
    if st.main_start is None:
        return not_checkable("Start of the main text not found.")
    last = st.main_end if st.main_end is not None else len(ctx.doc.pages) - 1
    caption_lines = {(c.page, c.line) for c in st.captions}
    hits: list[tuple[Page, Line]] = []
    in_tables = 0
    pages_with_tables = 0
    for p in ctx.doc.pages[st.main_start : last + 1]:
        lines = [(i, ln) for i, ln in enumerate(p.lines) if i not in set(p.furniture) and ln.text]
        cand = [(i, ln) for i, ln in lines if _PCT_RE.search(ln.text) and (p.index, i) not in caption_lines]
        if not cand:
            continue
        width = max(ln.bbox[2] - ln.bbox[0] for _i, ln in lines)
        cand = [(i, ln) for i, ln in cand if _paragraph_like(ln, width)]
        if not cand:
            continue
        regions = ruled_regions(p)
        pages_with_tables += bool(regions)
        for _i, ln in cand:
            if any(_inside(ln.bbox, r) for r in regions):
                in_tables += 1
                continue
            hits.append((p, ln))
    measured = {"occurrences": len(hits), "pages": len({p.index for p, _ in hits}), "skipped_in_ruled_tables": in_tables}
    measured["pages_with_ruled_tables"] = pages_with_tables
    signs = sum(len(_PCT_RE.findall(ln.text)) for _p, ln in hits)
    measured["signs"] = signs
    if not hits:
        return passed("No '%' sign in running text of the main text (tables and captions excluded).", **measured)
    minimum = int(spec.params.get("min_signs", 1))
    if signs < minimum:  # decision December 16, 2026 (Lighton): fail on 3 or more '%' in running text
        return passed(
            f"'%' appears {signs} time(s) in running text (page(s) {page_list(sorted({p.index: p for p, _ in hits}.values(), key=lambda p: p.index))}); "
            f"fewer than {minimum}, accepted as a slip. Prefer 'percent' in text.",
            **measured,
        )
    examples = [ln.text.strip()[:90] for _p, ln in hits[:3]]
    measured["examples"] = examples
    pages = sorted({p.index: p for p, _ in hits}.values(), key=lambda p: p.index)
    return failed(
        f"'%' used in running text {len(hits)} time(s) on {len(pages)} page(s) ({page_list(pages)}); 25.5(f) requires 'percent' in text, '%' only in tables. "
        f'Example: "{examples[0]}"',
        [ev(p, ln.bbox) for p, ln in hits[:100]],
        **measured,
    )


def _window(ctx: Context, cap: Caption, next_cap_line: dict) -> list[Line]:
    """Lines that may carry the caption's source note: below the caption until the next caption or
    heading on the page (spilling onto the next page for continued tables), plus the lines just
    above a figure caption (some styles put the source between the figure and its caption)."""
    pages = ctx.doc.pages
    p = pages[cap.page]
    lines = [(i, ln) for i, ln in enumerate(p.lines) if i not in set(p.furniture) and ln.text]
    pos = next((k for k, (i, _ln) in enumerate(lines) if i == cap.line), None)
    if pos is None:
        return []
    out = []
    stop = next_cap_line.get((cap.page, cap.line))
    for i, ln in lines[pos + 1 :]:
        if stop is not None and i >= stop:
            break
        nk = name_kind(ln.text)
        if nk and len(ln.text) < 60:
            break
        out.append(ln)
    if stop is None and cap.page + 1 < len(pages):
        nxt = pages[cap.page + 1]
        for i, ln in [(i, ln) for i, ln in enumerate(nxt.lines) if i not in set(nxt.furniture) and ln.text][:40]:
            if any(c.page == nxt.index and c.line == i for c in ctx.structure.captions):
                break
            out.append(ln)
    if cap.kind == "figure":
        # only lines directly above the caption (within ~2.5 lines), not text before the figure itself
        out += [ln for _i, ln in lines[max(0, pos - 3) : pos] if 0 <= cap.bbox[1] - ln.bbox[3] <= 2.5 * (ln.bbox[3] - ln.bbox[1])]
    return out


@rule("LNG-09")
def sources_stated(ctx: Context, spec):
    st = ctx.structure
    if st.main_start is None:
        return not_checkable("Start of the main text not found.")
    caps = [c for c in st.captions if not c.in_lists and c.page >= st.main_start]
    if not caps:
        return passed("No table or figure captions found in the main text or appendices.", captions=0)
    # next caption on the same page, by line index
    next_cap_line: dict = {}
    by_page: dict[int, list[Caption]] = {}
    for c in caps:
        by_page.setdefault(c.page, []).append(c)
    for page_caps in by_page.values():
        page_caps.sort(key=lambda c: c.line)
        for a, b in zip(page_caps, page_caps[1:], strict=False):
            next_cap_line[(a.page, a.line)] = b.line
    missing = []
    cited_in_caption = 0
    for c in caps:
        lines = _window(ctx, c, next_cap_line)
        if _SOURCE_RE.search(c.text) or _CITED_RE.search(c.text):
            cited_in_caption += 1
            continue
        if not any(_SOURCE_RE.search(ln.text) or _SOURCE_START_RE.match(ln.text) for ln in lines):
            missing.append(c)
    n_t = sum(c.kind == "table" for c in caps)
    n_f = len(caps) - n_t
    measured = {"tables": n_t, "figures": n_f, "without_source": len(missing), "source_in_caption": cited_in_caption}
    if not missing:
        note = f" ({cited_in_caption} by a citation in the caption)" if cited_in_caption else ""
        return passed(f"All {n_t} tables and {n_f} figures state a source beneath them{note}.", **measured)
    pages = ctx.doc.pages
    first = missing[0]
    return failed(
        f"{len(missing)} of {len(caps)} tables/figures have no 'Source:' line beneath them (25.5(h)); first: "
        f"{first.kind.capitalize()} {first.label} on page {pages[first.page].label}. A citation in the caption, e.g. '(Banda, 2021)', is accepted.",
        [ev(pages[c.page], c.bbox, note=f"{c.kind} {c.label}") for c in missing[:100]],
        **measured,
    )
