"""ABS: abstract (25.1(d), 25.7)."""

from __future__ import annotations

import re

from .base import Context, ev, failed, not_checkable, passed, rule

WORD_RE = re.compile(r"[A-Za-z0-9À-ɏ]+(?:['’\-][A-Za-z0-9À-ɏ]+)*")


def count_words(text: str) -> int:
    return len(WORD_RE.findall(text))


@rule("ABS-01")
def abstract_words(ctx: Context, spec):
    st = ctx.structure
    if not st.abstract_pages:
        return not_checkable("No page headed 'Abstract' found before the main text.")
    limit = spec.params["max_words"]
    n = count_words(st.abstract_text)
    pages = [ctx.doc.pages[i] for i in st.abstract_pages]
    measured = {"words": n, "max_words": limit, "pages": [p.label for p in pages]}
    if st.abstract_excluded:
        measured["excluded"] = st.abstract_excluded
    note = " (keywords line not counted)" if st.abstract_excluded else ""
    if n <= limit:
        return passed(f"Abstract has {n} words{note}; limit {limit}.", **measured)
    return failed(f"Abstract has {n} words{note}; at most {limit} allowed.", [ev(p) for p in pages], **measured)
