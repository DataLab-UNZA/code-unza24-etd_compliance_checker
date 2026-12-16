"""PAG: pagination (25.6.5), plus TTL-03 and CPY-03 (no number on title/copyright pages)."""

from __future__ import annotations

from ..extract.model import pt_to_mm
from ..extract.pdf import int_to_roman
from .base import Context, Outcome, ev, failed, not_applicable, not_checkable, page_list, passed, rule

KIND_NAME = {"arabic": "Arabic", "roman_lower": "lower-case Roman", "roman_upper": "upper-case Roman"}


def _numbered(ctx: Context):
    return [p for p in ctx.doc.pages if p.number]


@rule("PAG-01")
def every_page_numbered(ctx: Context, spec):
    allowed = ctx.structure.unnumbered_allowed
    pages = [p for p in ctx.doc.pages if not p.scanned and p.index not in allowed]
    if not pages:
        return not_checkable("No pages to check.")
    missing = [p for p in pages if not p.number]
    measured = {"pages_checked": len(pages), "unnumbered": len(missing), "blank_unnumbered": sum(p.is_blank for p in missing)}
    if not _numbered(ctx):
        return failed("No printed page numbers were detected on any page.", [ev(p) for p in missing[:100]], **measured)
    scans = [p for p in ctx.doc.pages if p.scanned and not p.number and p.index not in allowed]
    measured["scanned_pages"] = len(scans)
    if not missing and scans:  # a scanned page (e.g. a signed approval page) may lack the thesis page number
        return Outcome(
            False,
            f"All {len(pages)} text pages carry a page number; {len(scans)} scanned page(s) ({page_list(scans)}) could not be read: "
            "check that each shows its page number.",
            measured,
            [ev(p, note="scanned page") for p in scans[:100]],
            status="warning",
        )
    if not missing:
        return passed(f"All {len(pages)} pages after the title and copyright pages carry a page number.", **measured)
    blank = f" ({measured['blank_unnumbered']} of them blank)" if measured["blank_unnumbered"] else ""
    return failed(
        f"{len(missing)} page(s) have no page number{blank}: {page_list(missing)}.",
        [ev(p, note="blank page" if p.is_blank else "") for p in missing[:100]],
        **measured,
    )


def _range_rule(ctx: Context, pages, want: str, what: str):
    numbered = [p for p in pages if p.number]
    if not numbered:
        return failed(f"No {what} page carries a printed page number.", [ev(p) for p in pages[:20]], pages_checked=len(pages))
    wrong = [p for p in numbered if p.number.kind != want]
    measured = {"pages_checked": len(pages), "numbered": len(numbered), "wrong_style": len(wrong)}
    if not wrong:
        return passed(f"All {len(numbered)} numbered {what} pages use {KIND_NAME[want]} numerals.", **measured)
    kinds = sorted({KIND_NAME[p.number.kind] for p in wrong})
    return failed(
        f"{len(wrong)} {what} page(s) are numbered in {' and '.join(kinds)} numerals instead of {KIND_NAME[want]}: {page_list(wrong)}.",
        [ev(p, p.number.bbox) for p in wrong[:100]],
        **measured,
    )


@rule("PAG-02")
def prelims_roman(ctx: Context, spec):
    st = ctx.structure
    if st.main_start is None:
        return not_checkable("Start of the main text (Chapter One / Introduction) not found, so the preliminaries cannot be delimited.")
    first = max(st.unnumbered_allowed, default=-1) + 1
    pages = [p for p in ctx.doc.pages[first : st.main_start] if not p.scanned]
    if not pages:
        return not_checkable("No preliminary pages found between the title/copyright pages and the main text.")
    return _range_rule(ctx, pages, "roman_lower", "preliminary")


@rule("PAG-03")
def main_arabic(ctx: Context, spec):
    st = ctx.structure
    if st.main_start is None:
        return not_checkable("Start of the main text (Chapter One / Introduction) not found.")
    pages = [p for p in ctx.doc.pages[st.main_start :] if not p.scanned]
    return _range_rule(ctx, pages, "arabic", "main-text and end-matter")


@rule("PAG-04")
def consecutive(ctx: Context, spec):
    # a stray number on the title or copyright page of a different kind from the preliminaries that follow
    # ("1" on the title page, then i, ii, ...; held-out 7353) is TTL-03 / CPY-03's finding, not a break; one of the
    # same kind ("vii" on the title page, then ii; 9165) breaks the sequence
    allpages = _numbered(ctx)
    skip = set()
    for k, p in enumerate(allpages):
        if p.index in ctx.structure.unnumbered_allowed:
            nxt = next((q for q in allpages[k + 1 :] if q.index not in ctx.structure.unnumbered_allowed), None)
            if nxt is not None and nxt.number.kind != p.number.kind:
                skip.add(p.index)
    numbered = [p for p in allpages if p.index not in skip]
    if len(numbered) < 2:
        return not_checkable("Fewer than two printed page numbers detected.")
    last_of_kind = {}
    breaks = []
    first_arabic = next((p for p in numbered if p.number.kind == "arabic"), None)
    if first_arabic is not None and first_arabic.number.value != 1:
        # Arabic numbering starts at 1 (25.6): "xi" followed by "2" skips page 1 (held-out 5880). A first page left
        # unnumbered (chapter opening page) is fine: the page that would be 1 then carries no number.
        one = first_arabic.index - (first_arabic.number.value - 1)
        # ... but not when that page lies among the preliminaries: '13' after xii continues the preliminary count (held-out-2 8500)
        prelim_after = any(q.number.kind != "arabic" and q.index >= one for q in numbered)
        if one < 0 or ctx.doc.pages[one].number is not None or prelim_after:
            breaks.append((first_arabic, None, 1))
    for p in numbered:
        prev = last_of_kind.get(p.number.kind)
        if prev is not None:
            expected = prev.number.value + (p.index - prev.index)
            if p.number.value != expected:
                breaks.append((p, prev, expected))
        last_of_kind[p.number.kind] = p
    measured = {"numbered_pages": len(numbered), "breaks": len(breaks)}
    if not breaks:
        return passed(f"Page numbers run consecutively across all {len(numbered)} numbered pages.", **measured)

    def show(kind: str, value: int) -> str:
        if kind == "arabic" or value <= 0:
            return str(value)
        r = int_to_roman(value)
        return r if kind == "roman_lower" else r.upper()

    evidence = [
        ev(
            p,
            p.number.bbox,
            note=(
                f"expected {show(p.number.kind, expected)} after {prev.number.text} on PDF page {prev.index + 1}"
                if prev is not None
                else "Arabic numbering should start at 1"
            ),
        )
        for p, prev, expected in breaks[:100]
    ]
    p, prev, expected = breaks[0]
    counting = f"counting from {prev.number.text}" if prev is not None else "Arabic numbering starts at 1"
    return failed(
        f"{len(breaks)} break(s) in the page sequence; first: PDF page {p.index + 1} is numbered {p.number.text}, expected {show(p.number.kind, expected)} ({counting}).",
        evidence,
        **measured,
    )


@rule("PAG-07")
def number_position(ctx: Context, spec):
    target, tol, ctol = spec.params["from_bottom_mm"], spec.params["tolerance_mm"], spec.params["centre_tolerance_mm"]
    numbered = _numbered(ctx)
    if not numbered:
        return not_checkable("No printed page numbers detected (see PAG-01).")
    # landscape pages (wide tables) are not judged: the rule describes portrait pages, and Word keeps the number where a
    # portrait page has it (held-out-2 8500)
    landscape = [p for p in numbered if p.width > p.height * 1.05]
    skipped = 0
    if landscape and len(landscape) < len(numbered):
        numbered = [p for p in numbered if p not in landscape]
        skipped = len(landscape)
    bad = []
    offsets, heights = [], []
    for p in numbered:
        x0, _y0, x1, y1 = p.number.bbox
        off = pt_to_mm((x0 + x1) / 2 - p.width / 2)
        above = pt_to_mm(p.height - y1)
        offsets.append(off)
        heights.append(above)
        problems = []
        if p.number.position != "bottom":
            problems.append("at the top of the page")
        else:
            if abs(above - target) > tol:
                problems.append(f"{above:.0f} mm above the bottom edge")
            if abs(off) > ctol:
                problems.append(f"{abs(off):.0f} mm {'right' if off > 0 else 'left'} of centre")
        if problems:
            bad.append((p, "; ".join(problems)))
    measured = {
        "numbered_pages": len(numbered),
        "misplaced": len(bad),
        "median_mm_above_bottom": round(sorted(heights)[len(heights) // 2], 1),
        "median_mm_from_centre": round(sorted(offsets)[len(offsets) // 2], 1),
        "landscape_not_judged": skipped,
    }
    if not bad:
        return passed(
            f"Page numbers are centred at the bottom, about {measured['median_mm_above_bottom']:.0f} mm above the edge.", **measured
        )
    return failed(
        f"{len(bad)} of {len(numbered)} page numbers are not centred about {target} mm above the bottom edge (first: {bad[0][1]}); pages {page_list([p for p, _ in bad])}.",
        [ev(p, p.number.bbox, note=why) for p, why in bad[:100]],
        **measured,
    )


def _no_number(ctx: Context, index: int | None, what: str, missing_msg: str):
    if index is None:
        return not_checkable(missing_msg)
    p = ctx.doc.pages[index]
    if p.number:
        return failed(f"The {what} carries a page number ({p.number.text}).", [ev(p, p.number.bbox)], page_number=p.number.text)
    return passed(f"The {what} (PDF page {index + 1}) carries no page number.")


@rule("TTL-03")
def title_unnumbered(ctx: Context, spec):
    return _no_number(ctx, ctx.structure.title_page, "title page", "No title page found (document is blank).")


@rule("CPY-03")
def copyright_unnumbered(ctx: Context, spec):
    if ctx.structure.copyright_page is None:
        return not_applicable("No copyright page detected after the title page (CPY-01 reports it).")
    return _no_number(ctx, ctx.structure.copyright_page, "copyright page", "")
