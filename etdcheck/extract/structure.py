"""Section detection (session 04).

Finds the parts of a thesis that the rules refer to, in this order of trust:

1. PDF outline (bookmarks), when the file has one;
2. on-page headings: the first lines of each page, matched against known section names
   (rapidfuzz, so "Acknowledgment" and "LIST OF FIGURES, MAPS AND ILLUSTRATIONS" match) and
   chapter patterns ("CHAPTER ONE: INTRODUCTION", "Chapter 1" + "Introduction", LaTeX "1" +
   "Introduction", and "1.0 INTRODUCTION" when no chapter headings exist);
3. the table of contents: entries are parsed with their printed page numbers and resolved to
   physical pages, to fill gaps (and for PRE-04, which checks the TOC against the pages).

Output: ordered preliminaries, chapters with titles and page ranges, the end-matter references,
appendices (with their letters), table/figure captions with page and bbox, and ruled table
regions (Document.tables: PyMuPDF find_tables, run lazily by the rules that need it). The fields used by the
session 03 rules (title_page, copyright_page, abstract_*, toc_pages, main_start) are unchanged.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from .frontmatter import CopyrightInfo, TitleInfo, parse_copyright_page, parse_title_page
from .model import BBox, Document, Line, Page
from .pdf import roman_to_int

HEAD_LINES = 4  # a heading must be among the first content lines of its page

# ------------------------------------------------------------------ section names

NAMES: dict[str, list[str]] = {
    "copyright": [
        "copyright",
        "copyright declaration",
        "copyright page",
        "copyright notice",
        "copyright statement",
        "notice of copyright",
    ],
    "declaration": [
        "declaration",
        "signed declaration",
        "author's declaration",
        "authors declaration",
        "declaration of originality",
        "student's declaration",
        "candidate's declaration",
        "declaration of authenticity",
        "statement of originality",
    ],
    "approval": ["certificate of approval", "approval", "approval page", "approval statement", "certification", "certificate"],
    "dedication": ["dedication", "dedications"],
    "abstract": ["abstract"],
    "acknowledgements": ["acknowledgements", "acknowledgement", "acknowledgments", "acknowledgment"],
    "preface": ["preface", "foreword"],
    "toc": ["table of contents", "contents", "table of content"],
    "list_of_tables": ["list of tables", "tables"],
    "list_of_figures": [
        "list of figures",
        "list of figures maps and illustrations",
        "list of figures and illustrations",
        "list of illustrations",
        "list of maps",
        "list of figures and maps",
        "list of plates",
        "list of charts",
        "figures",
    ],
    "list_of_abbreviations": [
        "list of abbreviations",
        "list of abbreviations and acronyms",
        "list of acronyms and abbreviations",
        "abbreviations and acronyms",
        "acronyms and abbreviations",
        "list of acronyms",
        "abbreviations",
        "acronyms",
        "acronomys",  # a common misspelling (held-out-2 5888)
        "list of symbols",
        "list of symbols and terms",
        "list of symbols and abbreviations",
        "nomenclature",
    ],
    "list_of_papers": [
        "list of papers",
        "list of publications",
        "publications",
        "list of published papers",
        "list of appended papers",
        "papers included in the thesis",
        "papers included in this thesis",
        "list of included papers",
    ],
    "definitions": [
        "definitions",
        "definition of terms",
        "definition of key terms",
        "operational definitions",
        "operational definition of terms",
        "glossary",
        "glossary of terms",
    ],
    "references": [
        "references",
        "reference",
        "bibliography",
        "reference list",
        "list of references",
        "works cited",
        "literature cited",
        "references and bibliography",
    ],
    "appendices": ["appendices", "appendix", "annexes", "annexures"],
    "index": ["index"],
}
PRELIM_KINDS = {
    "copyright",
    "declaration",
    "approval",
    "dedication",
    "abstract",
    "acknowledgements",
    "preface",
    "toc",
    "list_of_tables",
    "list_of_figures",
    "list_of_abbreviations",
    "list_of_papers",
    "definitions",
}
LIST_KINDS = {"toc", "list_of_tables", "list_of_figures", "list_of_abbreviations", "list_of_papers"}
# bare names that are also ordinary words: only accepted as headings when the line is styled
WEAK_NAMES = {"tables", "figures", "publications", "certificate", "certification", "approval", "reference", "index", "appendix"}

_NUM_WORDS = {
    w: i
    for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
        "sixteen seventeen eighteen nineteen twenty".split()
    )
}
_CHAP_RE = re.compile(
    r"^chapter\s+(?P<n>\d{1,2}|[ivxl]{1,6}|" + "|".join(_NUM_WORDS) + r")\b\s*[:.\-–—]?\s*(?P<title>.*)$",
    re.IGNORECASE,
)
_NUMBERED_TOP_RE = re.compile(r"^(?P<n>\d{1,2})(?:\.0)?\.?\s+(?P<title>[A-Za-z][^.]{2,90})$")
_BARE_NUM_RE = re.compile(r"^(?P<n>\d{1,2})$")
_APPX_RE = re.compile(
    r"^(?:annexure|appendix|annex)\s*(?P<id>[A-Z]{1,2}\d{0,2}|\d{1,2}|[IVX]{1,5})\b\s*[:.\-–—)]?\s*(?P<title>.*)$",
    re.IGNORECASE,
)
_CAPTION_RE = re.compile(
    r"^(?P<kind>table|figure|fig\.?|map|plate|chart|graph|diagram)\s*:?\s*"
    r"(?P<label>\d{1,2}(?:\.?\s)\d{1,3}(?=\s*[:\-–—])|\d{1,2}(?:[.\-–]\d{1,3}){0,2}[a-z]?|[IVX]{1,5})\b\s*(?P<sep>[:.\-–—])?\s*(?P<text>.*)$",
    re.IGNORECASE,
)
_NOT_CAPTION_START = re.compile(
    r"^(shows?|presents?|illustrates?|indicates?|summari[sz]es?|depicts?|gives?|reveals?|displays?|below|above|"
    r"and|or|to|in|on|of|was|were|is|are|has|have|also|further|then|which|that|lists?|contains?|highlights?|describes?|"
    r"provides?|compares?|demonstrates?|outlines?|captures?|further)\b",
)
_LEADER_RE = re.compile(r"(?:(?:\.\s?){3,}|…{1,}|_{3,}|·{3,})")
_ENTRY_RE = re.compile(r"^(?P<title>.*?)[\s.…_·]*?(?<=[\s.…_·])(?P<page>\d{1,4}|[ivxlcIVXLC]{1,7})\s*$")
_TRAILING_LEADER_RE = re.compile(r"(?:(?:\.\s?){3,}|…{2,}|_{3,}|·{3,})[\s.…]*$")
_ABSTRACT_RE = re.compile(r"^abstract\s*[:.]?$", re.IGNORECASE)
_KEYWORDS_RE = re.compile(r"^key\s?words?\s*[:\-]", re.IGNORECASE)
_SECTION_NO_RE = re.compile(r"^(?P<num>\d{1,2}(?:\.\d{1,3}){0,4})\.?\s+")
_INTRO_RE = re.compile(r"^(general\s+)?introduction$", re.IGNORECASE)


def norm_label(label: str) -> str:
    """'1. 1' and '2 1' (held-out 8839) -> '1.1' and '2.1'; '3.' -> '3'."""
    return re.sub(r"\.?\s+", ".", label.strip()).rstrip(".")


def normalise(text: str) -> str:
    """Lower-case, letters/apostrophes only, leading numbering ("7.", "1.0", "A.") removed."""
    t = text.lower().replace("’", "'")
    t = re.sub(r"^\s*(?:\d{1,2}(?:\.\d{1,2})*\.?|[ivx]{1,4}\.)\s+", "", t)
    t = re.sub(r"[^a-z' ]+", " ", t)
    t = re.sub(r"\bcopy right\b", "copyright", t)  # "NOTICE OF COPY RIGHT" (held-out 4785)
    return re.sub(r"\s+", " ", t).strip(" '")


def name_kind(text: str) -> tuple[str, float] | None:
    """Known section name -> (kind, score 0-100), or None."""
    t = normalise(text)
    if not t or len(t) > 60:
        return None
    best: tuple[str, float] | None = None
    for kind, variants in NAMES.items():
        for v in variants:
            if t == v:
                return kind, 100.0
            if len(v) >= 8:
                s = fuzz.ratio(t, v)
                if s >= 90 and (best is None or s > best[1]):
                    best = (kind, s)
    return best


def _chapter_number(tok: str) -> int | None:
    t = tok.lower()
    if t.isdigit():
        return int(t)
    if t in _NUM_WORDS:
        return _NUM_WORDS[t]
    return roman_to_int(t)


# ------------------------------------------------------------------ result types


@dataclass
class Section:
    kind: str  # title, copyright, declaration, ..., chapter, references, appendix, appendices, index
    title: str
    start: int  # 0-based physical page index
    end: int  # inclusive
    method: str  # heading | outline | toc | text | position
    number: int | None = None  # chapter number
    letter: str | None = None  # appendix identifier as printed ("A", "B2", "3")
    bbox: BBox | None = None  # heading line


@dataclass
class TocEntry:
    title: str
    page_text: str  # printed page number as listed
    level: int  # 1 = chapter / named section; 2+ = numbered subsection depth
    listed_on: int  # physical page of the TOC line
    target: int | None = None  # resolved physical page index
    bbox: BBox | None = None


@dataclass
class Caption:
    kind: str  # table | figure
    label: str  # "3", "2.1"
    text: str
    page: int
    bbox: BBox
    line: int  # index into page.lines
    in_lists: bool = False  # caption-like line on a TOC/list page (not a real caption)


@dataclass
class Heading:
    page: int
    text: str
    bbox: BBox
    size: float
    bold: bool


@dataclass
class Structure:
    title_page: int | None = None
    copyright_page: int | None = None
    abstract_pages: list[int] = field(default_factory=list)
    abstract_text: str = ""
    abstract_excluded: list[str] = field(default_factory=list)
    abstract_lines: list[tuple[int, int]] = field(default_factory=list)  # (page, line index) of abstract body
    toc_pages: list[int] = field(default_factory=list)
    main_start: int | None = None
    main_start_method: str = ""
    main_end: int | None = None  # last page of the main text (before references/appendices)
    body_size: float = 12.0
    preliminaries: list[Section] = field(default_factory=list)
    chapters: list[Section] = field(default_factory=list)
    references: Section | None = None
    appendices: list[Section] = field(default_factory=list)
    other_end_matter: list[Section] = field(default_factory=list)  # e.g. a references heading inside chapters, index
    headings: list[Heading] = field(default_factory=list)  # every styled first-lines heading (TXT-03, PRE-04)
    toc_entries: list[TocEntry] = field(default_factory=list)
    list_entries: dict[str, list[TocEntry]] = field(default_factory=dict)  # list_of_tables / list_of_figures
    captions: list[Caption] = field(default_factory=list)
    title_info: TitleInfo | None = None  # parsed title page (session 05)
    copyright_info: CopyrightInfo | None = None
    abstract_header: list[tuple[int, int]] = field(default_factory=list)  # author/title lines after the heading

    @property
    def unnumbered_allowed(self) -> set[int]:
        return {p for p in (self.title_page, self.copyright_page) if p is not None}

    def prelim(self, kind: str) -> Section | None:
        return next((s for s in self.preliminaries if s.kind == kind), None)

    def pages_of(self, kinds: set[str]) -> set[int]:
        out: set[int] = set()
        for s in self.preliminaries:
            if s.kind in kinds:
                out.update(range(s.start, s.end + 1))
        return out

    @property
    def list_pages(self) -> set[int]:
        return self.pages_of(LIST_KINDS) | set(self.toc_pages)

    @property
    def end_matter_start(self) -> int | None:
        starts = [s.start for s in ([self.references] if self.references else []) + self.appendices]
        return min(starts) if starts else None

    def to_dict(self) -> dict:
        """Compact summary for the JSON report (geometry and text left out)."""

        def sec(s: Section) -> dict:
            d = {"kind": s.kind, "title": s.title, "pages": [s.start, s.end], "method": s.method}
            if s.number is not None:
                d["number"] = s.number
            if s.letter:
                d["letter"] = s.letter
            return d

        return {
            "title_page": self.title_page,
            "copyright_page": self.copyright_page,
            "abstract_pages": self.abstract_pages,
            "toc_pages": self.toc_pages,
            "main_start": self.main_start,
            "main_start_method": self.main_start_method,
            "main_end": self.main_end,
            "body_size_pt": self.body_size,
            "preliminaries": [sec(s) for s in self.preliminaries],
            "chapters": [sec(s) for s in self.chapters],
            "references": sec(self.references) if self.references else None,
            "appendices": [sec(s) for s in self.appendices],
            "toc_entries": len(self.toc_entries),
            "captions": {
                "table": sum(c.kind == "table" and not c.in_lists for c in self.captions),
                "figure": sum(c.kind == "figure" and not c.in_lists for c in self.captions),
            },
        }


# ------------------------------------------------------------------ helpers


def _text_lines(page: Page) -> list[tuple[int, Line]]:
    skip = set(page.furniture)
    return [(i, ln) for i, ln in enumerate(page.lines) if i not in skip and ln.text]


def _head(page: Page, n: int = HEAD_LINES) -> list[tuple[int, Line]]:
    return _text_lines(page)[:n]


def _line_size(ln: Line) -> float:
    c: Counter = Counter()
    for s in ln.spans:
        c[round(s.size, 1)] += max(s.n_chars, 1)
    return c.most_common(1)[0][0] if c else 0.0


def _line_bold(ln: Line) -> bool:
    chars = sum(s.n_chars for s in ln.spans)
    bold = sum(s.n_chars for s in ln.spans if s.bold)
    return chars > 0 and bold >= 0.6 * chars


def _is_upper(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 3 and sum(c.isupper() for c in letters) >= 0.85 * len(letters)


def _centred(ln: Line, page: Page) -> bool:
    mid = (ln.bbox[0] + ln.bbox[2]) / 2
    return abs(mid - page.width / 2) < 0.06 * page.width and (ln.bbox[2] - ln.bbox[0]) < 0.8 * page.width


def _styled(ln: Line, page: Page, body: float) -> bool:
    return _line_bold(ln) or _is_upper(ln.text) or _line_size(ln) >= body + 1.0 or _centred(ln, page)


def _body_size(doc: Document) -> float:
    c: Counter = Counter()
    for p in doc.pages:
        for _i, ln in _text_lines(p):
            for s in ln.spans:
                c[round(s.size * 2) / 2] += s.n_chars
    return c.most_common(1)[0][0] if c else 12.0


# ------------------------------------------------------------------ page-number resolution


class PageResolver:
    """Printed page number (as listed in a TOC) -> physical page index."""

    def __init__(self, doc: Document):
        self.n = len(doc.pages)
        self.anchors: dict[str, list[tuple[int, int]]] = {"arabic": [], "roman": []}
        for p in doc.pages:
            if p.number:
                group = "arabic" if p.number.kind == "arabic" else "roman"
                self.anchors[group].append((p.index, p.number.value))

    def resolve(self, text: str, after: int = 0) -> int | None:
        t = text.strip()
        if t.isdigit():
            group, value = "arabic", int(t)
        else:
            v = roman_to_int(t)
            if v is None:
                return None
            group, value = "roman", v
        anchors = self.anchors[group]
        if not anchors:
            return None
        exact = [i for i, v in anchors if v == value and i >= after]
        if exact:
            return exact[0]
        below = [(v, i) for i, v in anchors if v <= value]
        if below:
            best_v = max(v for v, _ in below)
            idx = min((i for v, i in below if v == best_v and i >= after), default=None)
            if idx is None:
                idx = min(i for v, i in below if v == best_v)
            cand = idx + (value - best_v)
        else:
            v0, i0 = min((v, i) for i, v in anchors)
            cand = i0 - (v0 - value)
        return cand if 0 <= cand < self.n else None


# ------------------------------------------------------------------ detection


def detect(doc: Document) -> Structure:
    st = Structure()
    pages = doc.pages
    nonblank = [p for p in pages if not p.is_blank]
    if not nonblank:
        return st
    st.body_size = _body_size(doc)
    st.title_page = nonblank[0].index
    first = nonblank[0].text.lower()
    looks_title = bool(
        re.search(r"\bsubmitted\b|partial fulfil|requirements? (for|of) the", first)
    )  # '© 2023' at a title page's foot (held-out-2 8500)
    if len(nonblank) > 1 and ("©" in first or "all rights reserved" in first) and len(first.split()) < 60 and not looks_title:
        # 25.1(b) says the copyright page "immediately precedes the title page": accept that order too
        st.copyright_page, st.title_page = nonblank[0].index, nonblank[1].index

    _find_copyright(doc, st)
    raw = _scan_headings(doc, st)
    _find_lists(doc, st, raw)
    _find_main_start(doc, st, raw)
    _find_chapters(doc, st, raw)
    _find_end_matter(doc, st, raw)
    _build_preliminaries(doc, st, raw)
    st.title_info = parse_title_page(doc.pages[st.title_page])
    if st.copyright_page is not None:
        st.copyright_info = parse_copyright_page(doc.pages[st.copyright_page])
    _find_abstract(doc, st)
    _find_captions(doc, st)
    _parse_lists(doc, st)
    return st


def _find_copyright(doc: Document, st: Structure) -> None:
    if st.copyright_page is not None:
        return
    window = [p for p in doc.pages[: st.title_page + 4] if p.index != st.title_page and not p.is_blank]
    for p in window:
        t = p.text.lower()
        head = [ln.text for _i, ln in _head(p, 2)]
        if "©" in t or ("copyright" in t and "reserved" in t) or any((name_kind(h) or ("",))[0] == "copyright" for h in head):
            st.copyright_page = p.index
            return
    # a "COPYRIGHT DECLARATION" page further into the preliminaries, after the declaration and dedication (held-out-2 4894):
    # only a heading counts this far from the title page
    for p in doc.pages[st.title_page + 4 : st.title_page + 10]:
        if p.is_blank:
            continue
        head = [ln.text for _i, ln in _head(p, 2)]
        if any((name_kind(h) or ("",))[0] == "copyright" for h in head) and not any(".." in h for h in head):
            st.copyright_page = p.index
            return


@dataclass
class _Raw:
    page: int
    kind: str  # named kind | chapter | appendix | numbered_top | intro
    title: str
    bbox: BBox
    line: int
    number: int | None = None
    letter: str | None = None
    score: float = 100.0


def _scan_headings(doc: Document, st: Structure) -> list[_Raw]:
    body = st.body_size
    found: list[_Raw] = []
    for p in doc.pages:
        if p.is_blank or p.index in (st.title_page, st.copyright_page):
            continue
        head = _head(p)
        for k, (i, ln) in enumerate(head):
            text = ln.text.strip()
            if _LEADER_RE.search(text) and (_ENTRY_RE.match(text) or _TRAILING_LEADER_RE.search(text)):
                continue  # a TOC/list entry (page number on the same or the next line), not a heading
            styled = _styled(ln, p, body)
            nxt = head[k + 1][1] if k + 1 < len(head) else None
            if styled and len(text) <= 160:
                st.headings.append(Heading(p.index, text, ln.bbox, _line_size(ln), _line_bold(ln)))
            m = _CHAP_RE.match(text)
            if m and k <= 1 and (styled or k == 0) and len(text) <= 160:
                n = _chapter_number(m.group("n"))
                title = m.group("title").strip(" :.-–—")
                if not title and nxt is not None and _styled(nxt, p, body) and len(nxt.text) <= 120:
                    title = nxt.text.strip()
                if n is not None:
                    found.append(_Raw(p.index, "chapter", title, ln.bbox, i, number=n))
                    break
            m = _BARE_NUM_RE.match(text)
            if m and k <= 1 and nxt is not None and _line_size(ln) >= body + 4 and _styled(nxt, p, body) and len(nxt.text) <= 120:
                found.append(_Raw(p.index, "chapter", nxt.text.strip(), ln.bbox, i, number=int(m.group("n"))))
                break
            m = _APPX_RE.match(text)
            if m and (m.group("id").islower() or normalise(text) in NAMES["appendices"]):
                m = None  # "Annexes", "appendix to chapter ..." are not lettered appendix headings
            if m and (styled or k == 0) and len(text) <= 200:
                found.append(_Raw(p.index, "appendix", m.group("title").strip(), ln.bbox, i, letter=m.group("id")))
                break
            nk = name_kind(text) if len(text) <= 70 else None
            if nk and (styled or k == 0) and not (normalise(text) in WEAK_NAMES and not (styled and k == 0)):
                found.append(_Raw(p.index, nk[0], text, ln.bbox, i, score=nk[1]))
                if nk[0] == "appendices":
                    continue  # "APPENDICES" divider often followed by "Appendix A: ..." on the same page
                break
            m = _NUMBERED_TOP_RE.match(text)
            if m and k <= 1 and (_line_bold(ln) or _is_upper(text)) and len(text) <= 100:
                found.append(_Raw(p.index, "numbered_top", m.group("title").strip(), ln.bbox, i, number=int(m.group("n"))))
                break
            if _INTRO_RE.match(text) and styled:
                found.append(_Raw(p.index, "intro", text, ln.bbox, i))
                break
        _orphan_heading(doc, p, body, found)
    return found


def _orphan_heading(doc: Document, p: Page, body: float, found: list[_Raw]) -> None:
    """A preliminary heading left alone at the foot of a page, its text starting on the next page ('ABSTRACT' at the
    foot of p.xiii, held-out-2 4894): the section starts on the next page."""
    if p.index + 1 >= len(doc.pages) or any(
        r.page == p.index and r.line >= 0 and r.kind in PRELIM_KINDS and r.bbox[1] > 0.7 * p.height for r in found
    ):
        return
    lines = [(i, ln) for i, ln in enumerate(p.lines) if i not in p.furniture and ln.text.strip()]
    if not lines:
        return
    i, ln = lines[-1]
    text = ln.text.strip()
    nk = name_kind(text) if len(text) <= 40 else None
    if not nk or nk[1] < 100 or nk[0] not in PRELIM_KINDS or ln.bbox[1] < 0.75 * p.height or not _styled(ln, p, body):
        return
    nxt = doc.pages[p.index + 1]
    if any(r.page == nxt.index for r in found):
        return
    found.append(_Raw(nxt.index, nk[0], text, ln.bbox, -1))


def _find_lists(doc: Document, st: Structure, raw: list[_Raw]) -> None:
    """Table of contents pages: the TOC heading page plus following pages dense with entries."""
    toc_heads = [r for r in raw if r.kind == "toc"]
    if not toc_heads:
        # no heading: fall back to leader-dense pages in the first quarter
        for p in doc.pages[: max(30, len(doc.pages) // 4)]:
            lines = [t for t, _b in _rows(p)]
            leaders = sum(1 for t in lines if _LEADER_RE.search(t) and _ENTRY_RE.match(t))
            if len(lines) >= 6 and leaders >= 0.5 * len(lines):
                st.toc_pages.append(p.index)
        return
    start = toc_heads[0].page
    st.toc_pages = [start]
    heads_by_page = {r.page: r for r in raw}
    for p in doc.pages[start + 1 : start + 15]:
        r = heads_by_page.get(p.index)
        lines = [t for t, _b in _rows(p)]
        leaders = sum(1 for t in lines if _LEADER_RE.search(t))
        if r is not None and r.kind != "toc":
            # "CHAPTER TWO: LITERATURE REVIEW ....." at the top of a contents page is an entry, not a chapter
            # (held-out 8550, 8154): a chapter's first page has no dot leaders
            if not (r.kind in ("chapter", "numbered_top", "intro", "appendix") and lines and leaders >= 0.3 * len(lines)):
                break
        entries = sum(1 for t in lines if _ENTRY_RE.match(t))
        if not lines or entries < 0.3 * len(lines):
            break
        st.toc_pages.append(p.index)


def _find_main_start(doc: Document, st: Structure, raw: list[_Raw]) -> None:
    after = max(st.toc_pages, default=st.title_page or 0)
    for _level, title, pno in doc.outline:
        t = title.strip()
        if (_CHAP_RE.match(t) or _INTRO_RE.match(t) or re.match(r"^(1\.?0?\s+)?introduction\b", t, re.I)) and 0 <= pno < len(doc.pages):
            if pno > after:
                st.main_start, st.main_start_method = pno, "outline"
                return
    chapters = [r for r in raw if r.kind == "chapter" and r.page > after]
    if chapters:
        st.main_start, st.main_start_method = chapters[0].page, "heading"
        return
    for kind in ("numbered_top", "intro"):
        cands = [r for r in raw if r.kind == kind and r.page > after and (kind == "intro" or r.number == 1)]
        if cands:
            st.main_start, st.main_start_method = cands[0].page, "heading"
            return
    for p in doc.pages[(st.title_page or 0) + 1 :]:
        if p.number and p.number.kind == "arabic" and p.number.value == 1:
            st.main_start, st.main_start_method = p.index, "arabic_page_1"
            return


def _find_chapters(doc: Document, st: Structure, raw: list[_Raw]) -> None:
    if st.main_start is None:
        return
    chaps = [r for r in raw if r.kind == "chapter" and r.page >= st.main_start]
    method = "heading"
    if not chaps:
        chaps = [r for r in raw if r.kind == "numbered_top" and r.page >= st.main_start]
    if not chaps and doc.outline:
        # outline level-1 entries after the main start that are not named sections
        chaps = []
        for level, title, pno in doc.outline:
            if level == 1 and pno >= st.main_start and not name_kind(title) and not _APPX_RE.match(title):
                chaps.append(_Raw(pno, "chapter", title.strip(), (0, 0, 0, 0), -1, number=len(chaps) + 1))
        method = "outline"
    # keep a monotone chapter sequence: a number that jumps ahead is accepted only when no
    # later candidate carries the expected number (so "Chapter 6: ..." in an outline-of-thesis
    # paragraph does not displace Chapter 2)
    expected = None
    last_page = -1
    for k, r in enumerate(chaps):
        if r.page <= last_page or r.number is None:
            continue
        if expected is not None and r.number != expected:
            if r.number < expected or any(c.number == expected for c in chaps[k + 1 :]):
                continue
        expected = r.number + 1
        last_page = r.page
        st.chapters.append(Section("chapter", r.title, r.page, r.page, method, number=r.number, bbox=r.bbox))
    if not st.chapters:
        # at least the main text as one block, so end-matter detection has an anchor
        st.chapters.append(Section("chapter", "", st.main_start, st.main_start, "position"))


def _find_end_matter(doc: Document, st: Structure, raw: list[_Raw]) -> None:
    n = len(doc.pages)
    if not st.chapters:
        return
    last_chapter = st.chapters[-1].start
    refs = [r for r in raw if r.kind == "references" and r.page > last_chapter]
    appx = [r for r in raw if r.kind in ("appendix", "appendices") and r.page > (st.main_start or 0)]
    first_appx = min((r.page for r in appx if r.page > last_chapter), default=None)
    if refs:
        # the end-matter list is the last references heading before the appendices
        before = [r for r in refs if first_appx is None or r.page < first_appx] or refs
        r = before[-1]
        st.references = Section("references", r.title, r.page, r.page, "heading", bbox=r.bbox)
    else:
        # cumulative theses and chapter-end lists: a references heading inside the last chapter
        inner = [r for r in raw if r.kind == "references" and r.page >= (st.main_start or 0)]
        for r in inner:
            st.other_end_matter.append(Section("references", r.title, r.page, r.page, "heading", bbox=r.bbox))
    anchor = st.references.start if st.references else last_chapter
    appx = [r for r in appx if r.page > anchor or (first_appx is not None and r.page >= first_appx)]
    for r in appx:
        if r.kind == "appendices":
            st.appendices.append(Section("appendices", r.title, r.page, r.page, "heading", bbox=r.bbox))
        else:
            st.appendices.append(Section("appendix", r.title, r.page, r.page, "heading", letter=r.letter, bbox=r.bbox))
    for r in raw:
        if r.kind == "index" and r.page > last_chapter:
            st.other_end_matter.append(Section("index", r.title, r.page, r.page, "heading", bbox=r.bbox))

    # page ranges
    starts = sorted(
        [(c.start, "c", c) for c in st.chapters]
        + ([(st.references.start, "r", st.references)] if st.references else [])
        + [(a.start, "a", a) for a in st.appendices],
        key=lambda t: t[0],
    )
    for k, (_s, _t, sec) in enumerate(starts):
        nxt = starts[k + 1][0] if k + 1 < len(starts) else n
        sec.end = max(sec.start, nxt - 1)
    st.main_end = (st.end_matter_start or n) - 1


def _build_preliminaries(doc: Document, st: Structure, raw: list[_Raw]) -> None:
    limit = st.main_start if st.main_start is not None else min(len(doc.pages), 30)
    secs: list[Section] = []
    if st.title_page is not None:
        secs.append(Section("title", "", st.title_page, st.title_page, "position"))
    have_copyright = False
    for r in raw:
        if r.page >= limit or r.kind not in PRELIM_KINDS:
            continue
        if any(s.start == r.page for s in secs):
            continue
        if r.kind == "toc" and r.page != (st.toc_pages[0] if st.toc_pages else r.page):
            continue
        secs.append(Section(r.kind, r.title, r.page, r.page, "heading", bbox=r.bbox))
        have_copyright |= r.kind == "copyright"
    if st.copyright_page is not None and not have_copyright and not any(s.start == st.copyright_page for s in secs):
        secs.append(Section("copyright", "", st.copyright_page, st.copyright_page, "text"))
    if st.toc_pages and not any(s.kind == "toc" for s in secs):
        secs.append(Section("toc", "", st.toc_pages[0], st.toc_pages[0], "text"))
    secs.sort(key=lambda s: s.start)
    for k, s in enumerate(secs):
        nxt = secs[k + 1].start if k + 1 < len(secs) else limit
        s.end = max(s.start, nxt - 1)
    # several lists set on one page ("LIST OF FIGURES ... LIST OF TABLES ... LIST OF APPENDICES" in mid-page;
    # held-out 8154): a further list heading below the first lines of a contents/list page
    have = {s.kind for s in secs}
    extra: list[Section] = []
    for s in [s for s in secs if s.kind in LIST_KINDS]:
        for idx in range(s.start, s.end + 1):
            p = doc.pages[idx]
            for i, ln in _text_lines(p):
                t = ln.text.strip()
                if len(t) > 60 or _LEADER_RE.search(t) or not _styled(ln, p, st.body_size):
                    continue
                nk = name_kind(t)
                if nk and nk[1] >= 95 and nk[0] in LIST_KINDS - {"toc"} and nk[0] not in have and normalise(t) not in WEAK_NAMES:
                    nxt = next((l2.text for j, l2 in _text_lines(p) if j > i), "")
                    if _LEADER_RE.search(nxt) and not re.search(r"[A-Za-z]{3}", _LEADER_RE.sub("", nxt)):
                        continue  # "LIST OF TABLES" + ".......... xi" is a contents entry
                    extra.append(Section(nk[0], t, idx, s.end, "heading", bbox=ln.bbox))
                    have.add(nk[0])
    st.preliminaries = sorted(secs + extra, key=lambda s: (s.start, s.bbox[1] if s.bbox else 0))


def _find_abstract(doc: Document, st: Structure) -> None:
    sec = st.prelim("abstract")
    if sec is None:
        return
    words: list[str] = []
    for p in doc.pages[sec.start : sec.end + 1]:
        if p.index > sec.start + 2:
            break
        if p.index != sec.start:
            # a following page continues the abstract only if the text ran to the foot of the previous one
            # (or stopped mid-sentence); otherwise it is an untitled page such as a dedication
            prev = doc.pages[p.index - 1]
            last = [ln for (pi, li) in st.abstract_lines if pi == prev.index for ln in [prev.lines[li]]]
            ends_sentence = bool(last) and last[-1].text.rstrip().endswith((".", "!", "?", ")"))
            if not last or (last[-1].bbox[3] < 0.85 * prev.height and ends_sentence):
                break
        lines = _text_lines(p)
        st.abstract_pages.append(p.index)
        started = p.index != sec.start
        if not started and not any(_ABSTRACT_RE.match(ln.text) or name_kind(ln.text) == ("abstract", 100.0) for _i, ln in lines):
            started = True  # heading left at the foot of the previous page (held-out-2 4894): that page is part of it
            if p.index > 0:
                st.abstract_pages.insert(len(st.abstract_pages) - 1, p.index - 1)
        before = len(st.abstract_lines)
        stop = False
        for i, ln in lines:
            t = ln.text
            if not started:
                if _ABSTRACT_RE.match(t) or name_kind(t) == ("abstract", 100.0):
                    started = True
                continue
            if not words and len(st.abstract_header) < 4 and _header_line(t, st):
                st.abstract_header.append((p.index, i))  # 25.7(b) heading: author and title, not abstract text
                continue
            if _KEYWORDS_RE.match(t):
                st.abstract_excluded.append(t)
                stop = True
                break
            nk = name_kind(t)
            if nk and nk[0] in PRELIM_KINDS and nk[0] != "abstract" and len(t) < 60:
                stop = True
                break
            words.append(t)
            st.abstract_lines.append((p.index, i))
        if p.index != sec.start and len(st.abstract_lines) == before:
            st.abstract_pages.pop()  # a following page with no abstract text (a blank page with a number) is not part of it
        if stop:
            break
    st.abstract_text = re.sub(r"-\n(?=[a-z])", "", "\n".join(words))


def _header_line(text: str, st: Structure) -> bool:
    """A line right after the abstract heading that repeats the title or the author's name."""
    ti = st.title_info
    if ti is None or len(text) > 200:
        return False
    t = normalise(text)
    if len(t) < 4:
        return False
    title = normalise(ti.title)
    if title and len(t) >= 10 and fuzz.partial_ratio(t, title) >= 90:
        return True
    name = normalise(ti.name)
    return bool(name) and fuzz.token_set_ratio(t, name) >= 90 and len(t) <= len(name) + 25


def _find_captions(doc: Document, st: Structure) -> None:
    list_pages = st.list_pages
    for p in doc.pages:
        if p.index == st.title_page or p.is_blank:
            continue
        for i, ln in _text_lines(p):
            t = ln.text.strip()
            m = _CAPTION_RE.match(t)
            if not m:
                continue
            rest = m.group("text").strip()
            if m.group("sep") is None and not _line_bold(ln):
                if not rest or not rest[0].isupper():
                    continue
            if rest and _NOT_CAPTION_START.match(rest):
                continue  # "Table 6. above shows ...", "Figure 2 shows ..." are references, not captions
            kind = "table" if m.group("kind").lower() == "table" else "figure"
            cap = Caption(kind, norm_label(m.group("label")), rest, p.index, ln.bbox, i, in_lists=p.index in list_pages)
            if p.index in list_pages and not _LEADER_RE.search(t) and not _ENTRY_RE.match(t):
                cap.in_lists = True
            st.captions.append(cap)


def _rows(page: Page) -> list[tuple[str, BBox]]:
    """Content lines merged into visual rows (LaTeX TOCs set the page number as a separate line)."""
    rows: list[list[Line]] = []
    for _i, ln in _text_lines(page):
        if rows:
            last = rows[-1][-1]
            h = min(ln.bbox[3] - ln.bbox[1], last.bbox[3] - last.bbox[1])
            overlap = min(ln.bbox[3], last.bbox[3]) - max(ln.bbox[1], last.bbox[1])
            if h > 0 and overlap >= 0.5 * h and ln.bbox[0] >= last.bbox[0]:
                rows[-1].append(ln)
                continue
        rows.append([ln])
    out = []
    for row in rows:
        text = "  ".join(ln.text.strip() for ln in row)
        bbox = (min(ln.bbox[0] for ln in row), min(ln.bbox[1] for ln in row), max(ln.bbox[2] for ln in row), max(ln.bbox[3] for ln in row))
        out.append((text, bbox))
    return out


def ruled_regions(page: Page) -> list[BBox]:
    """Cheap table regions: clusters of >= 3 drawn rules/cell borders spanning >= 100 pt.

    PyMuPDF find_tables (Document.tables) is exact but costs 0.2-0.8 s per page, too slow to run on
    every page with a percent sign; this is used for exclusions, find_tables for display.
    """
    rects = [r for r in page.drawings if (r[2] - r[0]) * (r[3] - r[1]) < 0.5 * page.width * page.height]
    rects.sort(key=lambda r: r[1])
    clusters: list[list] = []
    for r in rects:
        for c in clusters:
            if r[1] <= c[3] + 20 and r[0] <= c[2] + 5 and r[2] >= c[0] - 5:
                c[0], c[1], c[2], c[3] = min(c[0], r[0]), min(c[1], r[1]), max(c[2], r[2]), max(c[3], r[3])
                c[4] += 1
                break
        else:
            clusters.append([r[0], r[1], r[2], r[3], 1])
    return [(c[0], c[1], c[2], c[3]) for c in clusters if c[4] >= 3 and c[2] - c[0] >= 100]


def _parse_entries(doc: Document, page_indices: list[int], skip_head: bool) -> list[TocEntry]:
    entries: list[TocEntry] = []
    for idx in page_indices:
        p = doc.pages[idx]
        rows = _rows(p)
        if skip_head and rows and name_kind(rows[0][0]):
            rows = rows[1:]
        buf = ""
        for t, bbox in rows:
            t = t.strip()
            m = _ENTRY_RE.match(t)
            title = m.group("title").strip() if m else ""
            has_leader = bool(_LEADER_RE.search(t))
            title_clean = re.sub(r"\s+", " ", _LEADER_RE.sub(" ", (buf + " " + title).strip())).strip(" .…_·")
            if m and title_clean and (has_leader or re.search(r"[A-Za-z]{2}", title)) and not title_clean.isdigit():
                level = 1
                num = _SECTION_NO_RE.match(title_clean)
                if num:
                    level = num.group("num").count(".") + 1
                    if num.group("num").endswith(".0"):
                        level = 1
                entries.append(TocEntry(title_clean, m.group("page"), level, idx, bbox=bbox))
                buf = ""
            elif len(t) < 200:
                buf = (buf + " " + t).strip()
                if len(buf) > 300:
                    buf = ""
    return entries


def _parse_lists(doc: Document, st: Structure) -> None:
    resolver = PageResolver(doc)
    st.toc_entries = _parse_entries(doc, st.toc_pages, skip_head=True)
    after = (max(st.toc_pages) + 1) if st.toc_pages else 0
    for e in st.toc_entries:
        e.target = resolver.resolve(e.page_text, after=0 if not e.page_text.isdigit() else after)
        if e.target is not None and e.page_text.isdigit():
            after = e.target
    for kind in ("list_of_tables", "list_of_figures"):
        sec = st.prelim(kind)
        if sec is None:
            continue
        ents = _parse_entries(doc, list(range(sec.start, sec.end + 1)), skip_head=True)
        a = (st.main_start or 0) if st.main_start is not None else 0
        for e in ents:
            e.target = resolver.resolve(e.page_text, after=a)
        st.list_entries[kind] = ents
