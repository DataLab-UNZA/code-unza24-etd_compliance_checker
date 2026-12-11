"""ABS: abstract (25.1(d), 25.7)."""

from __future__ import annotations

import re
from statistics import median

from ..extract.model import Line
from ..extract.structure import name_kind
from .base import Context, ev, failed, not_checkable, passed, rule
from .declared import with_declared
from .spacing import ABSTRACT_SINGLE_MAX, describe_abstract, pitches

WORD_RE = re.compile(r"[A-Za-z0-9À-ɏ]+(?:['’\-][A-Za-z0-9À-ɏ]+)*")
NO_ABSTRACT = "No page headed 'Abstract' found before the main text."


def count_words(text: str) -> int:
    return len(WORD_RE.findall(text))


def _abstract_lines(ctx: Context):
    """[(page, row)] of the abstract body (heading and keywords line excluded).

    Lines on the same baseline are merged into one row: inline mathematics and font changes
    split a visual line into several extracted lines, which would look like short lines."""
    out: list[tuple[object, Line]] = []
    for pi, i in ctx.structure.abstract_lines:
        page = ctx.doc.pages[pi]
        ln = page.lines[i]
        if out and out[-1][0] is page:
            last = out[-1][1]
            h = min(ln.bbox[3] - ln.bbox[1], last.bbox[3] - last.bbox[1])
            overlap = min(ln.bbox[3], last.bbox[3]) - max(ln.bbox[1], last.bbox[1])
            if h > 0 and overlap >= 0.5 * h:
                bbox = (
                    min(last.bbox[0], ln.bbox[0]),
                    min(last.bbox[1], ln.bbox[1]),
                    max(last.bbox[2], ln.bbox[2]),
                    max(last.bbox[3], ln.bbox[3]),
                )
                out[-1] = (page, Line(spans=last.spans + ln.spans, bbox=bbox))
                continue
        out.append((page, ln))
    return out


@rule("ABS-01")
def abstract_words(ctx: Context, spec):
    st = ctx.structure
    if not st.abstract_pages:
        return not_checkable(NO_ABSTRACT)
    limit = spec.params["max_words"]
    n = count_words(st.abstract_text)
    pages = [ctx.doc.pages[i] for i in st.abstract_pages]
    measured = {"words": n, "max_words": limit, "pages": [p.label for p in pages]}
    if st.abstract_excluded:
        measured["excluded"] = st.abstract_excluded
    note = " (keywords line not counted)" if st.abstract_excluded else ""
    if n <= limit:
        return passed(f"Abstract has {n} words{note}; limit {limit}.", **measured)
    if spec.params.get("or_one_page") and len(pages) == 1:  # 2015 26.9.1: "500 words or one page"
        return passed(f"Abstract has {n} words{note} but fits on one page; 500 words or one page is allowed.", **measured)
    alt = " or one page" if spec.params.get("or_one_page") else ""
    return failed(
        f"Abstract has {n} words{note} over {len(pages)} pages; at most {limit} words{alt} allowed.", [ev(p) for p in pages], **measured
    )


@rule("ABS-02")
def abstract_one_page(ctx: Context, spec):
    # Session 12 (Lighton, December 10, 2026): ABS-02 judges the page length only; the 500-word limit is ABS-01's, so an
    # over-long abstract that fits on one page is reported once (replaces the December 7 "both" decision).
    st = ctx.structure
    if not st.abstract_pages:
        return not_checkable(NO_ABSTRACT)
    pages = [ctx.doc.pages[i] for i in st.abstract_pages]
    n = count_words(st.abstract_text)
    measured = {"pages": len(pages), "page_labels": [p.label for p in pages], "words": n}
    if len(pages) == 1:
        return passed(f"Abstract fits on one page (page {pages[0].label}).", **measured)
    return failed(
        f"Abstract runs over {len(pages)} pages ({', '.join(p.label for p in pages)}); 25.1(d) requires one page.",
        [ev(p) for p in pages],
        **measured,
    )


def _paragraph_breaks(lines) -> list[tuple[object, object, str]]:
    """Breaks between paragraphs: a blank-line gap, or a short line followed by more text.

    Leading short lines (an author/title heading under "Abstract", 25.7(b)) are ignored.
    """
    if len(lines) < 2:
        return []
    width = max(ln.bbox[2] - ln.bbox[0] for _p, ln in lines)
    while len(lines) > 1 and (lines[0][1].bbox[2] - lines[0][1].bbox[0]) < 0.75 * width:
        lines = lines[1:]
    left = min(ln.bbox[0] for _p, ln in lines)
    gaps = [b.bbox[3] - a.bbox[3] for (pa, a), (pb, b) in zip(lines, lines[1:], strict=False) if pa is pb and b.bbox[3] > a.bbox[3]]
    usual = median(gaps) if gaps else 0
    breaks = []
    for (pa, a), (pb, b) in zip(lines, lines[1:], strict=False):
        gap = pa is pb and usual > 0 and (b.bbox[3] - a.bbox[3]) > 1.3 * usual
        short_prev = (a.bbox[2] - a.bbox[0]) < 0.75 * width
        if gap:
            breaks.append((pb, b, "blank line"))
        elif short_prev:
            breaks.append((pb, b, "indent" if b.bbox[0] > left + 12 else "short line"))
    return breaks


@rule("ABS-03")
def abstract_single_paragraph(ctx: Context, spec):
    st = ctx.structure
    if not st.abstract_pages:
        return not_checkable(NO_ABSTRACT)
    lines = _abstract_lines(ctx)
    if len(lines) < 2:
        return not_checkable("Abstract text too short to judge paragraphs.")
    breaks = _paragraph_breaks(lines)
    paras = len(breaks) + 1
    if paras == 1:
        return passed(f"Abstract is a single paragraph ({len(lines)} lines).", paragraphs=1)
    return failed(
        f"Abstract has {paras} paragraphs; 25.1(d) requires a single paragraph.",
        [ev(p, ln.bbox, note=f"new paragraph ({why})") for p, ln, why in breaks[:20]],
        paragraphs=paras,
    )


@rule("ABS-04")
@with_declared("abstract_spacing")
def abstract_single_spaced(ctx: Context, spec):
    st = ctx.structure
    if not st.abstract_pages:
        return not_checkable(NO_ABSTRACT)
    by_page: dict[int, list] = {}
    for p, ln in _abstract_lines(ctx):
        by_page.setdefault(p.index, []).append(ln)
    ratios = [r for lns in by_page.values() for r in pitches(lns)]
    if len(ratios) < 3:
        return not_checkable("Too few abstract lines to measure line spacing.")
    r = round(median(ratios), 2)
    kind = describe_abstract(r)
    measured = {"line_pitch_to_size": r, "spacing": kind, "lines_measured": len(ratios)}
    pages = [ctx.doc.pages[i] for i in st.abstract_pages]
    if r <= ABSTRACT_SINGLE_MAX:
        return passed(f"Abstract is single-spaced (line pitch {r} x font size).", **measured)
    shown = "set at Word's 'multiple 1.15', wider than single" if kind == "1.15-multiple" else f"{kind}-spaced"
    return failed(
        f"Abstract is {shown} (line pitch {r} x font size); 25.1(d) and 25.7(b) require single spacing.",
        [ev(p) for p in pages],
        **measured,
    )


@rule("ABS-06")
def abstract_before_main(ctx: Context, spec):
    st = ctx.structure
    if st.abstract_pages:
        if st.main_start is None or st.abstract_pages[0] < st.main_start:
            p = ctx.doc.pages[st.abstract_pages[0]]
            return passed(f"Abstract (page {p.label}) precedes the main text.", abstract_page=p.label)
    later = [
        h for h in st.headings if (name_kind(h.text) or ("",))[0] == "abstract" and st.main_start is not None and h.page >= st.main_start
    ]
    if later:
        p = ctx.doc.pages[later[0].page]
        return failed(f"The abstract (page {p.label}) comes after the start of the main text.", [ev(p, later[0].bbox)])
    return not_checkable(NO_ABSTRACT)
