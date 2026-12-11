"""Title page and copyright page parsing (session 05).

The title page of 25.1(a) has four blocks: the title (about 6 cm from the top), "by" and the
candidate's name (10 cm), the submission statement (16 cm), and "The University of Zambia" with
the date as Month, Year (23 cm). Real title pages add student numbers, schools, "Lusaka",
supervisors and logos, so each block is found by its wording, not by position.
The copyright page of 25.1(b) carries "© <year> by <name>. All rights reserved."
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import BBox, Page

MONTHS = "january february march april may june july august september october november december".split()
_MONTH_RE = re.compile(r"\b(" + "|".join(MONTHS) + r")\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
_BY_RE = re.compile(r"^by\s*:?\s*(?P<rest>.*)$", re.IGNORECASE)
_UNI_RE = re.compile(r"university\s*of\s*zambia", re.IGNORECASE)
_STATEMENT_RE = re.compile(r"\b(submitted|fulfil+ment|fulfuilment|requirements?)\b", re.IGNORECASE)
_DEGREE_WORDS_RE = re.compile(r"\b(degree|award|master|doctor|philosophy|bachelor|in\s+partial)\b", re.IGNORECASE)
_DESIGNATION_RE = re.compile(r"^\s*(an?\s+)?(dissertation|thesis)\b", re.IGNORECASE)
_INSTITUTION_RE = re.compile(
    r"university\s*of\s*zambia|^\s*(the\s+)?school\s+of|^\s*(the\s+)?department\s+of|^\s*lusaka\b|\bcentre\b|^\s*supervisors?\b|^\s*co-?supervisors?\b",
    re.IGNORECASE,
)
_STUDENT_NO_RE = re.compile(r"^\s*(\(?\s*(student|computer|sin|reg)\.?\s*(no|number|id)\.?\s*:?\s*)?\d{6,12}\s*\)?\s*$", re.IGNORECASE)
# a "©" set in the Symbol font comes out as "Ó" (8478); accept it only at the start of the line
_COPY_SYM_RE = re.compile(
    r"(©|\(c\)|^\s*Ó\s|^\s*copyright\s+(?:©\s*)?(?:19|20)\d{2}|^\s*copyright\s*@)", re.IGNORECASE
)  # "Copyright @ University of Zambia 2019" (held-out 8550)


@dataclass
class Row:
    text: str
    bbox: BBox


@dataclass
class TitleInfo:
    page: int
    rows: list[Row]
    title_rows: list[Row] = field(default_factory=list)
    by_row: Row | None = None
    name: str = ""
    name_row: Row | None = None
    statement_rows: list[Row] = field(default_factory=list)
    university_row: Row | None = None
    date_row: Row | None = None
    year: str | None = None
    month: str | None = None

    @property
    def title(self) -> str:
        return " ".join(r.text for r in self.title_rows).strip()

    @property
    def statement(self) -> str:
        return re.sub(r"\s+", " ", " ".join(r.text for r in self.statement_rows)).strip()

    @property
    def text(self) -> str:
        return "\n".join(r.text for r in self.rows)


@dataclass
class CopyrightInfo:
    page: int
    rows: list[Row]
    line: str = ""  # the "©" line, joined with a following "All rights reserved" line
    line_rows: list[Row] = field(default_factory=list)
    year: str | None = None
    name: str = ""
    institution: str = ""  # the © line names an institution instead of a person ("University of Zambia")


def page_rows(page: Page, keep: re.Pattern | None = None) -> list[Row]:
    """Content rows of a page. ``keep``: furniture lines matching it are kept (a "[11]" reference label
    at the top of a page is taken for a running header, 8802)."""
    from dataclasses import replace

    from .structure import _rows  # local import: structure imports this module

    if keep is not None and page.furniture:
        page = replace(page, furniture=[i for i in page.furniture if not keep.fullmatch(page.lines[i].text.strip())])
    return [Row(re.sub(r"\s+", " ", t).strip(), b) for t, b in _rows(page) if t.strip()]


def _blocks(rows: list[Row]) -> list[list[int]]:
    """Group row indices into blocks separated by gaps larger than 1.2 line heights."""
    out: list[list[int]] = []
    for i, r in enumerate(rows):
        if out:
            prev = rows[out[-1][-1]]
            h = max(prev.bbox[3] - prev.bbox[1], r.bbox[3] - r.bbox[1], 1.0)
            if r.bbox[1] - prev.bbox[3] <= 1.2 * h:
                out[-1].append(i)
                continue
        out.append([i])
    return out


def clean_name(text: str) -> str:
    t = re.sub(r"\(.*?\)|\[|\]", " ", text)
    t = re.sub(r"\d+", " ", t)
    t = re.sub(r"\.(?=\S)", ". ", t)  # "M.Musonda" -> "M. Musonda"
    t = re.sub(r"[^A-Za-zÀ-ÿ'’.\- ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip(" .,-")


def parse_title_page(page: Page) -> TitleInfo:
    rows = page_rows(page)
    info = TitleInfo(page=page.index, rows=rows)
    if not rows:
        return info
    by_idx = next((i for i, r in enumerate(rows) if _BY_RE.match(r.text) and len(r.text) < 60), None)
    stmt_idx = next(
        (
            i
            for i, r in enumerate(rows)
            if (_STATEMENT_RE.search(r.text) or _DESIGNATION_RE.match(r.text)) and (by_idx is None or i > by_idx)
        ),
        None,
    )
    if stmt_idx is None and by_idx is not None:
        # statement placed above "by" (e.g. title, statement, "By: name"): accept a row that says "submitted"
        stmt_idx = next(
            (i for i in range(by_idx) if re.search(r"\bsubmitted\b", rows[i].text, re.I) and _STATEMENT_RE.search(rows[i].text)),
            None,
        )
    # title: the rows before "by" (or before the statement), minus institution lines and "SUBMITTED"
    stop = by_idx if by_idx is not None else (stmt_idx if stmt_idx is not None else len(rows))
    if stmt_idx is not None and stop is not None and stmt_idx < stop:
        stop = stmt_idx
    cand = [
        i for i in range(stop) if not _INSTITUTION_RE.search(rows[i].text) and rows[i].text.lower().strip(" .") not in ("submitted", "a")
    ]
    if cand:
        for blk in _blocks([rows[i] for i in cand]):
            sel = [rows[cand[k]] for k in blk]
            if sum(len(r.text) for r in sel) >= 10:
                info.title_rows = sel
                break
    # "by" and the name
    if by_idx is not None:
        info.by_row = rows[by_idx]
        rest = _BY_RE.match(rows[by_idx].text).group("rest").strip()
        if re.search(r"[A-Za-z]{2}", rest):
            info.name, info.name_row = clean_name(rest), rows[by_idx]
        else:
            for r in rows[by_idx + 1 : by_idx + 4]:
                if _STUDENT_NO_RE.match(r.text) or _STATEMENT_RE.search(r.text) or _DESIGNATION_RE.match(r.text):
                    continue
                if re.search(r"[A-Za-z]{2}", r.text):
                    info.name, info.name_row = clean_name(r.text), r
                    break
    # submission statement: its block, up to the institution/date lines
    if stmt_idx is not None:
        blocks = _blocks(rows)
        blk = next(b for b in blocks if stmt_idx in b)
        for i in [i for i in blk if i >= stmt_idx]:
            t = rows[i].text
            wording = _STATEMENT_RE.search(t) or _DEGREE_WORDS_RE.search(t)
            if i > stmt_idx and ((_INSTITUTION_RE.search(t) and not wording) or _YEAR_RE.fullmatch(t.strip(" .,")) or i == by_idx):
                break
            info.statement_rows.append(rows[i])
    # foot: university line and date (after the statement when there is one)
    after = (rows.index(info.statement_rows[-1]) + 1) if info.statement_rows else (by_idx or 0) + 1
    tail = rows[after:]
    uni = [r for r in tail if _UNI_RE.search(r.text) and not _STATEMENT_RE.search(r.text)]
    if uni:
        info.university_row = uni[0]
    dated = [r for r in tail if _YEAR_RE.search(r.text) and len(r.text) < 40]
    if dated:
        info.date_row = dated[-1]
        info.year = _YEAR_RE.search(dated[-1].text).group(1)
        m = _MONTH_RE.search(dated[-1].text)
        info.month = m.group(1) if m else None
    return info


def parse_copyright_page(page: Page) -> CopyrightInfo:
    rows = page_rows(page)
    info = CopyrightInfo(page=page.index, rows=rows)
    for k, r in enumerate(rows):
        if not _COPY_SYM_RE.search(r.text):
            continue
        if re.fullmatch(r"\s*copyright( declaration| page| notice| statement)?\s*", r.text, re.IGNORECASE):
            continue
        line_rows = [r]
        if "reserved" not in r.text.lower() and k + 1 < len(rows) and "reserved" in rows[k + 1].text.lower() and len(rows[k + 1].text) < 40:
            line_rows.append(rows[k + 1])
        text = " ".join(x.text for x in line_rows)
        text = re.sub(r"^\s*Ó(?=\s)", "©", text)
        info.line, info.line_rows = re.sub(r"\s+", " ", text).strip(), line_rows
        y = _YEAR_RE.search(text)
        info.year = y.group(1) if y else None
        inst = re.search(r"(?i)\b(?:the\s+)?university\s+of\s+zambia\b|\bunza\b", text)
        name = re.sub(r"(?i)all rights reserved\.?|©|\(c\)|@|\bcopyright\b|\bunza\b|\b(?:the\s+)?university of zambia\b", " ", text)
        name = re.sub(r"(?i)^\s*by\b|\s+by\s+", " ", name)
        info.name = clean_name(name)
        if inst and not re.search(r"[A-Za-z]{2}", re.sub(r"(19|20)\d{2}", "", info.name or "")):
            info.name, info.institution = "", inst.group(0).strip()
        break
    return info
