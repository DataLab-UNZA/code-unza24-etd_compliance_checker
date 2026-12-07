"""Minimal structure pass (session 03).

Finds only what the first rules need: title page, copyright page, abstract span
and the start of the main text. Full section detection (outline -> TOC ->
heading heuristics -> fuzzy names) replaces this in session 04; the
``Structure`` fields stay the same so rules do not change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import Document, Page

_CHAPTER_RE = re.compile(
    r"^(chapter\s+(one|1|i)\b|1\.?\s+introduction\b|introduction$|chapter\s+one\s*[:.\-]?\s*introduction)",
    re.IGNORECASE,
)
_TOC_HEADING_RE = re.compile(r"^(table\s+of\s+contents|contents)$", re.IGNORECASE)
_PRELIM_HEADING_RE = re.compile(
    r"^(acknowledge?ments?|dedication|table\s+of\s+contents|contents|list\s+of\s+\w+.*|preface|"
    r"declaration|copyright.*|abbreviations.*|acronyms.*|certificate\s+of\s+approval|approval)$",
    re.IGNORECASE,
)
_ABSTRACT_RE = re.compile(r"^abstract\s*[:.]?$", re.IGNORECASE)
_KEYWORDS_RE = re.compile(r"^key\s?words?\s*[:\-]", re.IGNORECASE)
_LEADER_RE = re.compile(r"(\.{4,}|…{2,}|\s{3,})\s*([0-9]+|[ivxlc]+)\s*$", re.IGNORECASE)
HEAD_LINES = 4  # a heading must be among the first lines of the page


@dataclass
class Structure:
    title_page: int | None = None
    copyright_page: int | None = None
    abstract_pages: list[int] = field(default_factory=list)
    abstract_text: str = ""
    abstract_excluded: list[str] = field(default_factory=list)
    toc_pages: list[int] = field(default_factory=list)
    main_start: int | None = None
    main_start_method: str = ""

    @property
    def unnumbered_allowed(self) -> set[int]:
        return {p for p in (self.title_page, self.copyright_page) if p is not None}


def _head(page: Page, n: int = HEAD_LINES) -> list[str]:
    return [ln.text for ln in page.content_lines if ln.text][:n]


def _is_toc_page(page: Page) -> bool:
    lines = [ln.text for ln in page.content_lines if ln.text]
    if any(_TOC_HEADING_RE.match(t) for t in lines[:HEAD_LINES]):
        return True
    leaders = sum(1 for t in lines if _LEADER_RE.search(t))
    return len(lines) >= 6 and leaders >= 0.5 * len(lines)


def detect(doc: Document) -> Structure:
    st = Structure()
    pages = doc.pages
    nonblank = [p for p in pages if not p.is_blank]
    if not nonblank:
        return st
    st.title_page = nonblank[0].index

    for p in pages[st.title_page + 1 : st.title_page + 4]:
        t = p.text.lower()
        if "©" in t or ("copyright" in t and "reserved" in t):
            st.copyright_page = p.index
            break

    st.toc_pages = [p.index for p in pages[: max(30, len(pages) // 4)] if _is_toc_page(p)]

    # main text start: outline first, then heading on page
    for _level, title, pno in doc.outline:
        if _CHAPTER_RE.match(title.strip()) and 0 <= pno < len(pages):
            st.main_start, st.main_start_method = pno, "outline"
            break
    if st.main_start is None:
        for p in pages[st.title_page + 1 :]:
            if p.index in st.toc_pages:
                continue
            if any(_CHAPTER_RE.match(t) for t in _head(p)):
                st.main_start, st.main_start_method = p.index, "heading"
                break
    if st.main_start is None:
        for p in pages[st.title_page + 1 :]:
            if p.number and p.number.kind == "arabic" and p.number.value == 1:
                st.main_start, st.main_start_method = p.index, "arabic_page_1"
                break

    _find_abstract(doc, st)
    return st


def _find_abstract(doc: Document, st: Structure) -> None:
    limit = st.main_start if st.main_start is not None else min(len(doc.pages), 20)
    start = None
    for p in doc.pages[:limit]:
        if p.index in st.toc_pages:
            continue
        if any(_ABSTRACT_RE.match(t) for t in _head(p)):
            start = p.index
            break
    if start is None:
        return
    words: list[str] = []
    for p in doc.pages[start : min(start + 3, limit)]:
        lines = [ln.text for ln in p.content_lines if ln.text]
        if p.index != start and lines and _PRELIM_HEADING_RE.match(lines[0]):
            break
        st.abstract_pages.append(p.index)
        started = p.index != start
        stop = False
        for t in lines:
            if not started:
                if _ABSTRACT_RE.match(t):
                    started = True
                continue
            if _KEYWORDS_RE.match(t):
                st.abstract_excluded.append(t)
                stop = True
                break
            if _PRELIM_HEADING_RE.match(t):
                stop = True
                break
            words.append(t)
        if stop:
            break
    st.abstract_text = re.sub(r"-\n(?=[a-z])", "", "\n".join(words))
