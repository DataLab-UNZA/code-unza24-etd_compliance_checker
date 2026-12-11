"""Line-spacing measurement shared by PRD-04 (body 1.5/double) and ABS-04 (abstract single).

Spacing is measured as baseline-to-baseline pitch divided by font size, between consecutive
lines of the same paragraph (same size, similar left edge, gap below 2.6 x size so paragraph
breaks and headings are ignored). Reference values for 12 pt text:
  Word single 1.15, Word "multiple 1.15" 1.32, Word 1.5 lines 1.72, Word double 2.3;
  LaTeX single 1.21, \\onehalfspacing 1.5, \\doublespacing 2.0.
"""

from __future__ import annotations

from statistics import median

from ..extract.model import Line, Page

SINGLE_MAX = 1.38  # ratios up to this are single (incl. Word "1.15 multiple") when telling body text from 1.5/double
# ABS-04 (decision December 11, 2026): single spacing means Word "Single" (1.15) or LaTeX single (1.21); Word's
# "multiple 1.15" (1.32) is wider than single and is flagged
ABSTRACT_SINGLE_MAX = 1.26


def _size(ln: Line) -> float:
    big = max(ln.spans, key=lambda s: s.n_chars)
    return big.size


def pitches(lines: list[Line], body: float | None = None, min_width: float = 0.0) -> list[float]:
    """Pitch/size ratios between consecutive lines of running text."""
    out = []
    for a, b in zip(lines, lines[1:], strict=False):
        sa, sb = _size(a), _size(b)
        if abs(sa - sb) > 0.6 or sa <= 0:
            continue
        if body is not None and abs(sa - body) > 0.6:
            continue
        if min_width and ((a.bbox[2] - a.bbox[0]) < min_width or (b.bbox[2] - b.bbox[0]) < min_width):
            continue
        d = b.bbox[3] - a.bbox[3]
        if not (0.8 * sa < d < 2.6 * sa):
            continue
        if abs(a.bbox[0] - b.bbox[0]) > 0.35 * max(a.bbox[2] - a.bbox[0], 1) and abs(a.bbox[2] - b.bbox[2]) > 30:
            continue  # different column / table cell
        out.append(d / sa)
    return out


def page_ratio(page: Page, body: float) -> tuple[float | None, int]:
    lines = [ln for ln in page.content_lines if ln.text]
    if not lines:
        return None, 0
    width = max(ln.bbox[2] - ln.bbox[0] for ln in lines)
    ps = pitches(lines, body, min_width=0.6 * width)
    return (median(ps) if ps else None), len(ps)


def describe_abstract(ratio: float) -> str:
    if ratio <= ABSTRACT_SINGLE_MAX:
        return "single"
    if ratio <= SINGLE_MAX:
        return "1.15-multiple"
    return describe(ratio)


def describe(ratio: float) -> str:
    if ratio <= SINGLE_MAX:
        return "single"
    if ratio < 1.9:
        return "one-and-a-half"
    return "double"
