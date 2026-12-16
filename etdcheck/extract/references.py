"""Reference list entries and in-text citations (session 05, REF-01 to REF-04).

Entries: rows of the end-matter reference pages, split at numeric labels ("[12]", "12."), at a
hanging indent (entry starts flush left, continuations indented), or, for flush-left lists, at a
vertical gap / a new "Surname, I." start after a finished line. Each entry keeps its label, first
author's surname and year.

Citations in the main text: author-date ("(Banda, 2021; Phiri et al., 2018a)", "Banda (2021)"),
numeric ("[3]", "[4-6, 9]") and footnote markers (small raised digits).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from .frontmatter import Row, page_rows
from .model import Document
from .structure import Structure, name_kind

YEAR = r"(?:1[89]\d{2}|20[0-4]\d)[a-z]?"
_YEAR_RE = re.compile(r"\b(" + YEAR + r")\b|\b(n\.\s?d\.?)", re.IGNORECASE)
_LABEL_RE = re.compile(r"^\s*(?:\[(?P<b>\d{1,4})\]|(?P<d>\d{1,4})\.(?=[\s​])|\((?P<p>\d{1,4})\))[\s​]*")
_BARE_LABEL_RE = re.compile(r"\[\d{1,4}\]")
_CONT_RE = re.compile(r"^\s*(https?:|www\.|doi\b|DOI\b|[a-z]|\d)")
_AUTHOR_START_RE = re.compile(
    r"^[A-ZÀ-Ý][A-Za-zÀ-ÿ'’\-]+(?:\s+[A-Za-zÀ-ÿ'’\-]+){0,3}\s*,\s*[A-ZÀ-Ý]|^[A-ZÀ-Ý][A-Za-zÀ-ÿ'’\-&. ]{2,80}\("
    + r"(?:"
    + YEAR
    + r"|n\.d\.)"
)

STOP = {
    "table", "tables", "figure", "figures", "fig", "chapter", "section", "page", "pages", "appendix", "equation", "eq",
    "see", "in", "the", "this", "that", "and", "or", "of", "for", "from", "to", "since", "by", "as", "between",
    "after", "before", "during", "until", "on", "at", "about", "around", "act", "no", "vol", "part", "article",
    "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
    "december", "spring", "summer", "autumn", "winter", "year", "years", "census", "phase", "wave", "study", "survey",
    "cf", "eg", "ie", "also", "e", "i", "ibid", "op", "cit", "additionally", "however", "moreover", "furthermore",
    "according", "similarly", "therefore", "thus", "while", "whereas", "although", "recently", "besides", "again",
    "finally", "firstly", "secondly", "notably", "specifically", "indeed", "likewise", "here", "there", "these",
    "those", "such", "both", "other", "others", "earlier", "later", "previous", "previously", "where", "when",
    "author", "authors", "researcher", "researchers", "own", "source", "sources", "adapted", "field", "data",
}  # fmt: skip


_FOLD = str.maketrans({"ı": "i", "ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "ß": "ss", "æ": "ae", "œ": "oe", "đ": "d"})


def fold(text: str) -> str:
    """Lower-case ASCII letters only (diacritics removed) - for comparing surnames."""
    t = unicodedata.normalize("NFKD", text.translate(_FOLD))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", t.lower())


@dataclass
class RefEntry:
    text: str
    page: int
    bbox: tuple
    label: int | None = None
    surname: str = ""
    year: str = ""  # "2019", "2019a", "n.d." or ""
    year_in_parens: bool = False  # "(2019)" right after the authors (APA-like) vs ", 2019." (Harvard-like)


@dataclass
class Citation:
    surname: str
    year: str
    page: int
    text: str
    narrative: bool = False


@dataclass
class Citations:
    author_date: list[Citation] = field(default_factory=list)
    numeric: list[tuple[int, int]] = field(default_factory=list)  # (number, page)
    footnote_markers: int = 0
    words: int = 0


# ------------------------------------------------------------------ reference list


def reference_pages(st: Structure) -> list[int]:
    if st.references is not None:
        return list(range(st.references.start, st.references.end + 1))
    return []


def _entry_meta(e: RefEntry) -> None:
    t = e.text
    m = _LABEL_RE.match(t)
    if m:
        e.label = int(m.group("b") or m.group("d") or m.group("p"))
        t = t[m.end() :]
    y = _YEAR_RE.search(t[:300])
    if y:
        e.year = (y.group(1) or "n.d.").lower()
        e.year_in_parens = y.start() > 0 and t[y.start() - 1] == "("
    first = re.match(r"\s*([^\W\d_][\w'’\-]*(?:\s+(?:van|von|de|da|du|le|la|del|der|di)\s+[^\W\d_][\w'’\-]*)?)", t)
    if first:
        e.surname = first.group(1)


def parse_entries(doc: Document, st: Structure) -> list[RefEntry]:
    pages = reference_pages(st)
    rows: list[tuple[int, Row]] = []
    for k, pi in enumerate(pages):
        prs = page_rows(doc.pages[pi], keep=_BARE_LABEL_RE)
        if k == 0:
            # the list starts after the REFERENCES heading, which may sit mid-page below the last chapter
            head = next((j for j, r in enumerate(prs) if (name_kind(r.text) or ("",))[0] == "references"), None)
            if head is not None:
                prs = prs[head + 1 :]
        rows += [(pi, r) for r in prs]
    if not rows:
        return []
    # a numbered list counts only if the numbering starts the list: a numbered questionnaire in an unlabelled appendix
    # read as part of the references must not turn an author-date list into a numbered one (held-out-2 7861)
    use_labels = _sequential_labels([r.text for _p, r in rows]) >= 3 and any(_label(r.text) is not None for _p, r in rows[:3])
    # hanging indent: per page, entry starts sit at the leftmost x, continuations clearly to the right
    lefts: dict[int, float] = {}
    for pi in pages:
        xs = sorted(round(r.bbox[0]) for p, r in rows if p == pi)
        if xs:
            lefts[pi] = xs[0]
    indented = sum(1 for p, r in rows if r.bbox[0] > lefts[p] + 8)
    hanging = not use_labels and indented >= 0.2 * len(rows) and indented < 0.85 * len(rows)
    pitches = [
        b.bbox[1] - a.bbox[1] for (pa, a), (pb, b) in zip(rows, rows[1:], strict=False) if pa == pb and 0 < b.bbox[1] - a.bbox[1] < 60
    ]
    pitch = sorted(pitches)[len(pitches) // 2] if pitches else 14.0
    entries: list[RefEntry] = []
    prev: tuple[int, Row] | None = None
    last_label = 0
    for pi, r in rows:
        if use_labels:
            n = _label(r.text)
            start = n is not None and (last_label < n <= last_label + 3 or (not entries and n <= 5))
            if start:
                last_label = n
        elif hanging:
            # flush left AND looks like an entry start (a year early on, or "Surname, I."): a wrapped line set
            # flush left by mistake ("Zambia. Ghana Mining Journal, 33-40" in 9276) continues the entry
            start = r.bbox[0] <= lefts[pi] + 3 and (bool(_YEAR_RE.search(r.text[:150])) or bool(_AUTHOR_START_RE.match(r.text)))
        else:
            gap = (r.bbox[1] - prev[1].bbox[1]) if prev and prev[0] == pi else None
            last = prev[1].text.rstrip() if prev is not None else ""
            # APA entries often end with a DOI or URL and no full stop (session 13, proposal P03)
            finished = prev is not None and (last.endswith((".", ")", "]")) or bool(re.search(r"(https?://|doi\.org/|www\.)\S+$", last)))
            # an author start has a year on the line or an initial after the comma: "Washington, Dc: Manoff Group"
            # is a place of publication continuing the entry (held-out 8550)
            author = bool(_AUTHOR_START_RE.match(r.text)) and (
                bool(_YEAR_RE.search(r.text[:150])) or bool(re.match(r"^[^,]{2,60},\s*[A-ZÀ-Ý]\.", r.text))
            )
            start = prev is None or (gap is not None and gap > 1.35 * pitch) or (finished and author)
        if start and not use_labels and _CONT_RE.match(r.text):
            start = False  # a wrapped URL or DOI, or a line starting in lower case, continues the entry
        if start or not entries:
            entries.append(RefEntry(r.text, pi, r.bbox))
        else:
            e = entries[-1]
            e.text = re.sub(r"(\w)-$", r"\1", e.text) + ("" if e.text.endswith("-") else " ") + r.text
        prev = (pi, r)
    for e in entries:
        _entry_meta(e)
    # drop debris: page furniture or headings that are not entries (no year and very short)
    return [e for e in entries if len(e.text) >= 15]


def _label(text: str) -> int | None:
    m = _LABEL_RE.match(text)
    if not m:
        return None
    if m.group("d") and len(m.group("d")) > 3:
        return None  # "2020. Title" is a year on a continuation line
    return int(m.group("b") or m.group("d") or m.group("p"))


def _sequential_labels(texts: list[str]) -> int:
    """How many rows carry a list label that continues the previous label (1, 2, 3 ...)."""
    last, hits = 0, 0
    for t in texts:
        n = _label(t)
        if n is not None and last < n <= last + 3:
            hits += 1
            last = n
    return hits


# ------------------------------------------------------------------ citations

_PAREN_RE = re.compile(r"\(([^()]{3,400})\)")
_NUM_CITE_RE = re.compile(
    r"\[(\d{1,3}(?:\s*[-–,]\s*\d{1,3}){0,12})(?:\s*,\s*(?:p|pp|ch|chap|sec|section|thm|theorem|lemma|prop|def|cor|eq)\.?[^\]]{0,30})?\]",
    re.IGNORECASE,
)
_PART_RE = re.compile(
    r"^(?:(?:e\.\s?g\.|i\.\s?e\.|see(?:\s+also)?|cf\.?|as\s+cited\s+in|cited\s+in|adapted\s+from|in)\s*,?\s+)?"
    r"(?P<auth>[A-ZÀ-Ý][^\d();]{0,120}?)[,\s]+(?P<years>(?:" + YEAR + r"|n\.\s?d\.)(?:\s*[,&]\s*(?:" + YEAR + r"))*)\b",
)
_LEAD_RE = re.compile(r"([^\W\d_][\w'’\-]+)(?:,\s*[^\W\d_][\w'’\-]+)*,\s*(?:and|&)?\s*$")
_NARR_RE = re.compile(
    r"(?P<auth>[A-ZÀ-Ý][A-Za-zÀ-ÿ'’\-]+(?:\s+(?:and|&)\s+[A-ZÀ-Ý][A-Za-zÀ-ÿ'’\-]+|\s+et\s+al\.?)?)(?:'s|’s)?\s*\((?P<year>"
    + YEAR
    + r")(?:[,:;][^)]{0,40})?\)"
)


def _surname(auth: str) -> str:
    for tok in re.findall(r"[A-Za-zÀ-ÿ'’\-]+", auth):
        if fold(tok) in STOP or len(fold(tok)) < 2:
            continue
        if tok[0].isupper():
            return tok
        return ""
    return ""


def _main_pages(st: Structure, n: int) -> range:
    if st.main_start is None:
        return range(0)
    end = st.main_end if st.main_end is not None else n - 1
    return range(st.main_start, end + 1)


def page_text(doc: Document, pi: int) -> str:
    text = " ".join(r.text for r in page_rows(doc.pages[pi]))
    return re.sub(r"(\w)- (?=[a-z])", r"\1", text)


def parse_citations(doc: Document, st: Structure) -> Citations:
    out = Citations()
    body = st.body_size or 12.0
    for pi in _main_pages(st, len(doc.pages)):
        text = page_text(doc, pi)
        out.words += len(text.split())
        # an acronym in brackets inside a citation, "(Adger, 2006; Intergovernmental Panel on Climate Change (IPCC), 2022)",
        # hid the whole group from the bracket pattern (session 13, a proposal with 39 cited entries reported as uncited)
        flat = re.sub(r"\(([A-Z][A-Za-z&]{1,11})\)", r"\1", text)
        for m in _PAREN_RE.finditer(flat):
            inner = m.group(1)
            if not _YEAR_RE.search(inner):
                continue
            for part in re.split(r";", inner):
                pm = _PART_RE.match(part.strip())
                if not pm:
                    continue
                sn = _surname(pm.group("auth"))
                if not sn:
                    continue
                for y in re.findall(YEAR + r"|n\.\s?d\.", pm.group("years")):
                    out.author_date.append(Citation(sn, y.lower().replace(" ", ""), pi, part.strip()[:80]))
        for m in _NARR_RE.finditer(text):
            sn = _surname(m.group("auth"))
            lead = _LEAD_RE.search(text[max(0, m.start() - 100) : m.start()])
            if lead:
                sn = _surname(lead.group(1)) or sn  # "Antwi, Ankrah, and Frimpong (2020)" -> Antwi
            if sn:
                out.author_date.append(Citation(sn, m.group("year").lower(), pi, m.group(0)[:80], narrative=True))
        for m in _NUM_CITE_RE.finditer(text):
            for n in _expand(m.group(1)):
                out.numeric.append((n, pi))
        out.footnote_markers += _footnotes(doc.pages[pi], body)
    return out


def _footnotes(page, body: float) -> int:
    """Footnotes on a page: small-type lines in the lower part that start with a number ("12 Ibid., p. 4").

    Counting raised digits in the text alone would count mathematical superscripts (7245, 9382).
    """
    n = 0
    for ln in page.content_lines:
        if ln.bbox[1] < 0.55 * page.height or not ln.spans:
            continue
        first = ln.spans[0]
        t = first.text.strip()
        small = max(s.size for s in ln.spans) <= 0.85 * body
        if small and re.match(r"^\d{1,3}\b", t) and len(ln.text) > 8 and re.search(r"[A-Za-z]{3}", ln.text):
            n += 1
    return n


def _expand(spec: str) -> list[int]:
    out: list[int] = []
    for part in re.split(r"\s*,\s*", spec):
        rng = re.split(r"\s*[-–]\s*", part)
        if len(rng) == 2 and rng[0].isdigit() and rng[1].isdigit() and 0 < int(rng[1]) - int(rng[0]) < 50:
            out += list(range(int(rng[0]), int(rng[1]) + 1))
        elif part.isdigit():
            out.append(int(part))
    return [n for n in out if n > 0]


def style_counts(cit: Citations) -> Counter:
    return Counter({"author-date": len(cit.author_date), "numeric": len(cit.numeric), "footnote": cit.footnote_markers})
