"""PRP rules: research proposals, February 2024 regulations sections 23 and 24 (session 12; SRS FR-52, SDD D25).

A proposal has a cover page and then numbered sections (no preliminaries), so these rules find the section headings
themselves: short lines (at most ten words, no full stop at the end, not a contents line) whose text, without its
numbering, matches a heading name of 24.1-24.5 closely. The thesis rules reused by the profile (title page, typography,
referencing) work unchanged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date as _date

from rapidfuzz import fuzz

from ..extract.frontmatter import _INSTITUTION_RE, page_rows
from ..extract.references import parse_entries
from ..extract.structure import Section
from ..profile import PROGRAMMES
from .base import Context, ev, failed, not_applicable, not_checkable, page_list, passed, rule

# 24.1-24.5, in order; each entry: key, display name, accepted heading names (lower case, numbering removed)
SECTIONS = [
    ("introduction", "Introduction", ["introduction"]),
    ("background", "Background", ["background", "background to the study", "background of the study", "background information"]),
    ("problem", "Statement of the Problem", ["statement of the problem", "problem statement", "statement of the research problem"]),
    (
        "aim",
        "Aim or Purpose of the Study",
        [
            "aim of the study",
            "purpose of the study",
            "aim",
            "purpose",
            "aim and purpose of the study",
            "study aim",
            "research aim",
            "aim of the research",
            "purpose of the research",
        ],
    ),
    (
        "objectives",
        "Study Objectives",
        ["study objectives", "objectives", "research objectives", "objectives of the study", "general objective", "specific objectives"],
    ),
    ("questions", "Research Questions", ["research questions", "research question", "study questions"]),
    (
        "significance",
        "Significance of the Study",
        [
            "significance of the study",
            "significance",
            "significance of the research",
            "justification",
            "rationale",
            "justification of the study",
        ],
    ),
    (
        "framework",
        "Theoretical or Conceptual Framework",
        ["theoretical framework", "conceptual framework", "theoretical and conceptual framework", "theoretical or conceptual framework"],
    ),
    (
        "scope",
        "Scope of the Study",
        ["scope of the study", "scope", "delimitation of the study", "delimitations", "scope and delimitations"],
    ),
    (
        "definitions",
        "Operational Definitions",
        [
            "operational definitions",
            "operational definition of terms",
            "definition of terms",
            "definitions of key terms",
            "operational definitions of terms",
            "definition of key terms",
        ],
    ),
    ("ethics", "Ethical Considerations", ["ethical considerations", "ethical consideration", "ethics", "ethical issues"]),
    ("literature", "Literature Review", ["literature review", "review of literature", "review of related literature"]),
    (
        "methodology",
        "Methodology or Materials and Methods",
        ["methodology", "research methodology", "materials and methods", "methods", "research methods", "methods and materials"],
    ),
    ("design", "Research Design", ["research design", "study design"]),
    (
        "site",
        "Study Area or Site",
        ["study area", "study site", "study area or site", "research site", "study setting", "location of the study"],
    ),
    ("population", "Study Population", ["study population", "population", "target population", "population of the study"]),
    (
        "sample",
        "Study Sample",
        [
            "study sample",
            "sample",
            "sample size",
            "sample size determination",
            "sample and sampling",
            "sample adequacy",
            "sample size estimation",
        ],
    ),
    (
        "sampling",
        "Sampling Techniques",
        [
            "sampling techniques",
            "sampling technique",
            "sampling procedure",
            "sampling procedures",
            "sampling method",
            "sampling methods",
            "sampling",
        ],
    ),
    (
        "instruments",
        "Instruments for Data Collection",
        ["instruments for data collection", "data collection instruments", "research instruments", "data collection tools", "instruments"],
    ),
    (
        "procedure",
        "Procedure for Data Collection",
        [
            "procedure for data collection",
            "data collection procedure",
            "data collection procedures",
            "data collection",
            "data collection methods",
        ],
    ),
    (
        "analysis",
        "Data Analysis",
        [
            "data analysis",
            "data analysis procedures",
            "data analysis methods",
            "methods of data analysis",
            "data analysis instruments and procedures",
        ],
    ),
    ("references", "References", ["references", "reference list", "list of references"]),
    ("bibliography", "Bibliography", ["bibliography"]),
    ("appendices", "Appendices", ["appendices", "appendix", "annexes", "annex"]),
]
OPTIONAL = {"framework", "bibliography", "appendices"}  # framework: compulsory for PhD only (PRP-04)
_NUM_RE = re.compile(r"^\s*((chapter|section|part)\s+(\w+)\s*[:.\-–]?\s*|\d+(\.\d+)*\.?\s+|[ivx]+\.\s+|[a-z]\)\s+|\([a-z]\)\s+)", re.I)
_LEADER_RE = re.compile(r"\.{4,}|…{2,}|\s\d+\s*$")
_APPX_RE = re.compile(r"^\s*(appendix|annex)\s+([A-Z]|[IVX]+|\d+)\b", re.I)


@dataclass
class Found:
    key: str
    page: int
    text: str
    bbox: tuple


def _norm(text: str) -> str:
    t = _NUM_RE.sub("", text.strip())
    t = re.sub(r"[^a-z /:]", " ", t.lower().replace("&", " and "))
    t = re.sub(r"\s*([/:])\s*", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def _heading_like(text: str) -> bool:
    words = text.split()
    return 0 < len(words) <= 10 and not text.rstrip().endswith((".", ",", ";")) and not _LEADER_RE.search(text)


_END_KEYS = ("references", "bibliography", "appendices")


def _styled(ln, body: float) -> bool:
    """A heading is set apart from running text: numbered, bold, in capitals or larger than the body text (session 13: on real
    proposals, plain words in figures and abbreviation lists, e.g. 'objectives)', 'methods', matched heading names)."""
    t = ln.text.strip()
    if t.startswith("(") and not re.match(r"^\([a-z]\)\s", t) or t.endswith(")"):
        return False
    spans = [s for s in ln.spans if s.text.strip()]
    if not spans or max(s.size for s in spans) < body - 0.75:
        return False  # smaller than the body text: a figure label or table cell
    if _NUM_RE.match(t):
        return True
    if all(s.bold for s in spans):
        return True
    letters = [c for c in t if c.isalpha()]
    if letters and all(c.isupper() for c in letters) and len(letters) > 3:
        return True
    return max(s.size for s in spans) >= body + 1.0


def _in_box(page, bbox) -> bool:
    """Inside a drawn frame smaller than the page (a figure or table cell), where headings do not occur."""
    x0, y0, x1, y1 = bbox
    for d in page.drawings:
        if (d[2] - d[0]) > 0.9 * page.width and (d[3] - d[1]) > 0.8 * page.height:
            continue  # page border
        if max(abs(d[0] - x0), abs(d[1] - y0), abs(d[2] - x1), abs(d[3] - y1)) <= 3:
            continue  # highlighting or shading that hugs the text, not a frame
        if d[0] - 1 <= x0 and d[1] - 1 <= y0 and x1 <= d[2] + 1 and y1 <= d[3] + 1:
            return True
    return False


def _run_in(ln) -> str:
    """The bold label of a run-in heading ('Aim:' followed by text on the same line), else ''."""
    spans = [s for s in ln.spans if s.text.strip()]
    if len(spans) < 2 or not spans[0].bold:
        return ""
    m = re.match(r"^\s*([^:]{2,60}):", ln.text)
    label = m.group(1).strip() if m else ""
    bold = "".join(s.text for s in ln.spans if s.bold)
    if not label or len(label.split()) > 6 or label not in bold:
        return ""
    return label


def _parts(n: str) -> list[str]:
    """A compound heading names several sections: 'introduction and background', 'research approach and design' (also
    'research design'), 'study population and units of analysis', 'aim: purpose'."""
    parts = [p.strip() for p in re.split(r" and | or |/|:", n) if p.strip()]
    out = [n] + parts
    for a, b in zip(parts, parts[1:], strict=False):
        if len(b.split()) == 1 and len(a.split()) >= 2:
            out.append(" ".join(a.split()[:-1] + [b]))
    return out


def _match(cand: str, names: list[str]) -> bool:
    for a in names:
        if cand == a or (len(cand) > 6 and fuzz.ratio(cand, a) >= 90):
            return True
        if len(a.split()) >= 3 and cand.startswith(a + " "):  # 'operational definition of terms as used in the study'
            return True
    return False


def sections(ctx: Context) -> list[Found]:
    """First occurrence of each 24.x heading after the cover page, in reading order."""
    if "prp_sections" in ctx.cache:
        return ctx.cache["prp_sections"]
    body = getattr(ctx.structure, "body_size", None) or 12.0
    found: dict[str, Found] = {}
    for p in ctx.doc.pages:
        for ln in p.content_lines:
            text = ln.text
            if _in_box(p, ln.bbox):
                continue
            if not (_heading_like(text) and _styled(ln, body)):
                text = _run_in(ln)  # 'Aim: The main objective is ...' with the label in bold
                if not text:
                    continue
            if p.index == 0 and not re.match(r"^\s*\d+(\.\d+)*\.?\s+[A-Za-z]", text):
                continue  # on the cover page only a numbered heading counts (a proposal that starts on page 1)
            n = _norm(text)
            if not n:
                continue
            cands = _parts(n)
            for key, _, names in SECTIONS:
                if key in found:
                    continue
                if any(_match(c, names) for c in cands):
                    found[key] = Found(key, p.index, text, ln.bbox)
    out = sorted(found.values(), key=lambda f: (f.page, f.bbox[1]))
    ends = [(f.page, f.bbox[1]) for f in out if f.key in _END_KEYS]
    if ends:  # a body section named only after the references (e.g. 'Data Collection Instruments' as an appendix) is not there
        out = [f for f in out if f.key in _END_KEYS or (f.page, f.bbox[1]) < min(ends)]
    ctx.cache["prp_sections"] = out
    return out


def adapt_structure(ctx: Context) -> None:
    """Set the main text and the reference list from the proposal's own headings (SDD D28).

    The thesis structure detector looks for chapters and end matter; a proposal starts its numbered sections on page 1 or 2
    and its list may sit mid-page, so the referencing rules (REF-02, REF-03) found no list in 4 of 11 real proposals."""
    st = ctx.structure
    secs = sections(ctx)
    intro = next((f for f in secs if f.key == "introduction"), None)
    refs = next((f for f in secs if f.key in ("references", "bibliography")), None)
    if intro is not None:
        st.main_start = intro.page
    if refs is None:
        return
    after = [f.page for f in secs if f.key == "appendices" and f.page >= refs.page]
    end = after[0] - 1 if after and after[0] > refs.page else after[0] if after else len(ctx.doc.pages) - 1
    st.references = Section("references", refs.text, refs.page, max(end, refs.page), "heading", bbox=refs.bbox)
    page_h = ctx.doc.pages[refs.page].height
    st.main_end = refs.page if refs.bbox[1] > page_h / 3 else max(refs.page - 1, st.main_start or 0)


def _get(ctx: Context, key: str) -> Found | None:
    return next((f for f in sections(ctx) if f.key == key), None)


def _level(ctx: Context) -> str | None:
    return PROGRAMMES.get(ctx.programme) if ctx.programme else None


def _end_pages(ctx: Context) -> int:
    """Index of the first page of the references (or bibliography/appendices), else the page count."""
    ends = [f.page for f in sections(ctx) if f.key in ("references", "bibliography", "appendices")]
    return min(ends) if ends else len(ctx.doc.pages)


def _text_between(ctx: Context, start: Found, stop_keys: tuple[str, ...] = ()) -> str:
    """Text from a heading to the next detected heading (any 24.x heading)."""
    secs = sections(ctx)
    later = [f for f in secs if (f.page, f.bbox[1]) > (start.page, start.bbox[1])]
    nxt = later[0] if later else None
    out = []
    for p in ctx.doc.pages[start.page : (nxt.page if nxt else len(ctx.doc.pages) - 1) + 1]:
        for ln in p.content_lines:
            pos = (p.index, ln.bbox[1])
            if pos <= (start.page, start.bbox[1]) or (nxt and pos >= (nxt.page, nxt.bbox[1])):
                continue
            out.append(ln.text)
    return "\n".join(out)


@rule("PRP-01")
def proposal_length(ctx: Context, spec):
    limit = spec.params.get("max_pages", 10)
    end = _end_pages(ctx)
    body = [p for p in ctx.doc.pages[1:end] if not p.is_blank]
    if not body:
        return not_checkable("No pages found between the cover page and the references.")
    n = len(body)
    measured = {"pages": n, "limit": limit}
    if n <= limit:
        return passed(f"{n} pages between the cover page and the references (recommended maximum {limit}).", **measured)
    return failed(
        f"{n} pages between the cover page and the references ({body[0].label} to {body[-1].label}); 23.1.1 recommends at most {limit}, "
        "excluding the title page, references and appendices.",
        [ev(body[0]), ev(body[-1])],
        **measured,
    )


_LABEL_RE = re.compile(r"\bproposal\b|\bsummary\b|^\s*(a\s+)?(phd|master'?s|doctoral)\b", re.I)
_STOP_RE = re.compile(
    r"^\s*(by\b|student|supervisor|co-supervisor|principal investigator|candidate|name\b|computer\s+no|a (research )?proposal submitted)",
    re.I,
)


def cover_title(page) -> str:
    """The title on the cover page: the first block of rows after the university/school/department lines.

    Session 13 (11 real proposals): label rows before or after the title ('RESEARCH PROPOSAL', 'TWENTY-PAGE SUMMARY OF
    PROJECT PROPOSAL', 'A PhD Research Proposal') are not part of it, a 'TITLE:' prefix is dropped, and the block ends at
    'By', 'Student', 'Supervisor' or the submission statement, which often follow the title without a gap."""
    rows = page_rows(page)
    while rows and len(rows[0].text.split()) <= 8 and (_INSTITUTION_RE.search(rows[0].text) or _LABEL_RE.search(rows[0].text)):
        rows = rows[1:]  # university, school, department and label rows above the title (not a place name within it)
    if not rows:
        return ""
    block = [rows[0]]
    for r in rows[1:]:
        prev = block[-1]
        h = max(prev.bbox[3] - prev.bbox[1], 1.0)
        if r.bbox[1] - prev.bbox[3] > 1.2 * h or _STOP_RE.match(r.text) or (_LABEL_RE.search(r.text) and len(r.text.split()) <= 5):
            break
        block.append(r)
    title = " ".join(r.text for r in block)
    title = re.split(r"\s(?:by|student\s*:)\s", title, maxsplit=1, flags=re.I)[0]
    return re.sub(r"^\s*title\s*:\s*", "", title, flags=re.I).strip()


@rule("PRP-02")
def title_length(ctx: Context, spec):
    page = ctx.doc.pages[0]
    title = cover_title(page)
    if not title:
        return not_checkable("Title not found on the cover page.")
    ti = type("T", (), {"title": title, "page": 0})
    words = re.findall(r"[A-Za-z0-9][\w'’\-]*", ti.title)
    limit = spec.params.get("max_words", 20)
    measured = {"words": len(words), "title": ti.title[:200]}
    if len(words) <= limit:
        return passed(f"Title has {len(words)} words (at most {limit}).", **measured)
    return failed(f"Title has {len(words)} words; 23.1.3(v) allows at most {limit}.", [ev(ctx.doc.pages[ti.page])], **measured)


@rule("PRP-03")
def required_sections(ctx: Context, spec):
    got = {f.key for f in sections(ctx)}
    want = [(k, name) for k, name, _ in SECTIONS if k not in OPTIONAL]
    missing = [name for k, name in want if k not in got]
    measured = {"found": sorted(got), "missing": missing}
    if not missing:
        return passed(f"All {len(want)} sections of 24.1-24.4 found as headings.", **measured)
    return failed(
        f"{len(missing)} of {len(want)} sections of the 24.1-24.4 format not found as headings: {', '.join(missing)}. "
        "A section under another name is not recognised; check it.",
        **measured,
    )


@rule("PRP-04")
def framework(ctx: Context, spec):
    level = _level(ctx)
    f = _get(ctx, "framework")
    if level is None:
        if f:
            return passed(f"Theoretical or conceptual framework found ('{f.text}', page {ctx.doc.pages[f.page].label}).")
        return not_checkable("Choose the programme type: the framework is compulsory for PhD proposals and optional for Master's.")
    if level != "phd":
        return not_applicable("Optional for Master's proposals (23.1.4(j)).")
    if f:
        return passed(f"Theoretical or conceptual framework found ('{f.text}', page {ctx.doc.pages[f.page].label}).")
    return failed("No Theoretical or Conceptual Framework heading found; 23.1.4(j) makes it compulsory for PhD proposals.")


# A list marker, with the item text after it or alone on its line (Word list numbers are often a line of their own):
# i. / (a) / 1. / 1.4.1. / O1. / bullets. Session 13, real proposals.
_ITEM_RE = re.compile(r"^\s*(\(?[ivx]{1,4}[.)]|\(?[a-h][.)]|(\d{1,2}\.){1,3}\d{0,2}\.?|\d{1,2}\)|[Oo]\d{1,2}[.:)]?|[•●▪◦\-–])(\s+\S|\s*$)")
_SUBHEAD_RE = re.compile(r"^\d+(\.\d+)+\.?\s+(?!To\b)[A-Z]")
_TO_RE = re.compile(r"^\s*To\s+[a-z]")
_ZW_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")


def _count_items(block: str) -> int:
    """List items, plus unnumbered 'To <verb> ...' objectives that start a sentence (a list number lost in the PDF)."""
    n, prev_end, prev_marker = 0, True, False
    for raw in block.splitlines():
        ln = _ZW_RE.sub("", raw).strip()
        if not ln:
            continue
        if _SUBHEAD_RE.match(ln):
            break  # the next numbered section ('1.9 Conceptual definitions'), not an objective
        if _ITEM_RE.match(ln):
            n += 1
            prev_marker = not re.search(r"\s\S", ln)  # marker alone: its text follows on the next line
        elif _TO_RE.match(ln) and prev_end and not prev_marker:
            n += 1
            prev_marker = False
        else:
            prev_marker = False
        prev_end = ln.endswith((".", ";", ":")) or prev_marker
    return n


@rule("PRP-05")
def objectives_count(ctx: Context, spec):
    level = _level(ctx)
    if level is None:
        return not_checkable("Choose the programme type: at most three specific objectives for Master's, five for PhD.")
    start = next((f for f in sections(ctx) if f.key == "objectives"), None)
    if start is None:
        return not_checkable("No objectives heading found.")
    text = _text_between(ctx, start)
    m = re.search(r"specific objectives?", text, re.I)
    block = text[m.end() :] if m else text
    stop = re.search(r"\n\s*(\d+(\.\d+)*\.?\s+)?(research questions?|research hypothes|significance)", block, re.I)
    block = block[: stop.start()] if stop else block
    n = _count_items(block)
    limit = 5 if level.startswith("phd") else 3
    measured = {"objectives": n, "limit": limit}
    if not n:
        return not_checkable("Specific objectives not found as a numbered or bulleted list.", **measured)
    page = ctx.doc.pages[start.page]
    if n <= limit:
        return passed(f"{n} specific objectives (at most {limit}).", **measured)
    return failed(
        f"{n} specific objectives; 23.1.4(e)(i) allows at most {limit} for {'PhD' if limit == 5 else 'Master’s'} students.",
        [ev(page, start.bbox)],
        **measured,
    )


@rule("PRP-06")
def references_not_bibliography(ctx: Context, spec):
    b, r = _get(ctx, "bibliography"), _get(ctx, "references")
    if b:
        return failed(
            f"The source list is headed '{b.text}' (page {ctx.doc.pages[b.page].label}); 23.4 requires References, not a bibliography.",
            [ev(ctx.doc.pages[b.page], b.bbox)],
        )
    if r:
        return passed(f"'{r.text}' heading on page {ctx.doc.pages[r.page].label}.")
    return failed("No References heading found (23.4).")


_YEAR_RE = re.compile(r"\((19|20)(\d{2})[a-z]?\)|\b(19|20)(\d{2})[a-z]?[.,)]")
_JOURNAL_RE = re.compile(
    r"\b\d+\s*\(\s*\d+[\-–]?\d*\s*\)|journal|\bvol\.|\bdoi\b|https?://doi|,\s*\d{1,4},\s*(pp?\.\s*)?e?\d+[\-–]\d+", re.I
)


@rule("PRP-07")
def recent_journal_articles(ctx: Context, spec):
    r = _get(ctx, "references")
    if r is None:
        return not_checkable("No References section found.")
    year = None
    ti = ctx.structure.title_info
    if ti is not None and getattr(ti, "year", None):
        year = int(ti.year)
    if year is None:
        m = re.findall(r"\b(20\d{2})\b", " ".join(ln.text for ln in ctx.doc.pages[0].content_lines))
        year = int(m[-1]) if m else None
    # the shared list parser (numbered labels, hanging indent, gaps), on the pages set by adapt_structure (SDD D28);
    # session 13: the earlier "Surname, I." splitter found 1-3 entries in numbered lists
    entries = [e.text for e in parse_entries(ctx.doc, ctx.structure)]
    note = ""
    if year is None:  # no date on the cover (itself a TTL-07 finding): count back from the latest year cited
        years = [int(m.group(1) or m.group(3)) * 100 + int(m.group(2) or m.group(4)) for e in entries for m in [_YEAR_RE.search(e)] if m]
        years = [y for y in years if y <= _date.today().year]
        if not years:
            return not_checkable("Proposal year not found on the cover page.")
        year = max(years)
        note = f" (no year on the cover page; counted back from the latest year cited, {year})"
    need, window = spec.params.get("min_articles", 10), spec.params.get("years", 10)
    recent = []
    for e in entries:
        m = _YEAR_RE.search(e)
        if not m:
            continue
        y = int((m.group(1) or m.group(3)) + (m.group(2) or m.group(4)))
        if year - window <= y <= year and _JOURNAL_RE.search(e):
            recent.append(e[:80])
    measured = {"entries": len(entries), "recent_journal_articles": len(recent), "since": year - window}
    if len(recent) >= need:
        return passed(
            f"About {len(recent)} journal articles from {year - window} to {year} in the references (at least {need}){note}.", **measured
        )
    return failed(
        f"About {len(recent)} journal articles from {year - window} to {year} found among {len(entries)} references{note}; 23.1.5(e) asks for at "
        f"least {need} journal articles from the past ten years (entries recognised by volume(issue), 'Journal' or a DOI; check by eye).",
        [ev(ctx.doc.pages[r.page], r.bbox)],
        **measured,
    )


@rule("PRP-08")
def ethics_clearance(ctx: Context, spec):
    f = _get(ctx, "ethics")
    if f is None:
        return not_checkable("No Ethical Considerations heading found (see PRP-03).")
    text = re.sub(r"\s+", " ", _text_between(ctx, f)).lower()
    ok = re.search(r"clearance|approval|approved|permission", text) and re.search(
        r"university of zambia|unza|research ethics|ethics committee|ethics review|\brec\b|nhrec|nasrec|hsshrec|unzabrec", text
    )
    page = ctx.doc.pages[f.page]
    if ok:
        return passed(f"Ethical Considerations (page {page.label}) states that ethical clearance will be obtained.")
    return failed(
        f"Ethical Considerations (page {page.label}) does not say that clearance will be obtained from the University of Zambia "
        "ethics committee (23.1.4(l)).",
        [ev(page, f.bbox)],
    )


@rule("PRP-09")
def section_order(ctx: Context, spec):
    order = ["introduction", "literature", "methodology", "references", "appendices"]
    pos = {f.key: (f.page, f.bbox[1]) for f in sections(ctx)}
    present = [k for k in order if k in pos]
    if len(present) < 2:
        return not_checkable("Too few main sections found to check their order.")
    names = {k: n for k, n, _ in SECTIONS}
    wrong = [(a, b) for a, b in zip(present, present[1:], strict=False) if pos[a] > pos[b]]
    seq = " > ".join(names[k] for k in sorted(present, key=lambda k: pos[k]))
    if not wrong:
        return passed(f"Main sections in the 24 order: {seq}.")
    a, b = wrong[0]
    return failed(
        f"{names[b]} comes before {names[a]}; section 24 orders Introduction, Literature Review, Methodology, References, "
        f"Appendices. Found: {seq}."
    )


@rule("PRP-10")
def appendix_labels(ctx: Context, spec):
    labels = []
    first_page = None
    for p in ctx.doc.pages[_end_pages(ctx) :]:
        for ln in p.content_lines:
            m = _APPX_RE.match(ln.text)
            if m and _heading_like(ln.text):
                labels.append(m.group(2))
                first_page = first_page if first_page is not None else p
    if not labels:
        return not_applicable("No appendices (optional in a proposal, 23.5).")
    style = (
        "letter" if all(re.fullmatch(r"[A-Z]", x) for x in labels) else "roman" if all(re.fullmatch(r"[IVX]+", x) for x in labels) else ""
    )
    if style:
        return passed(f"Appendices labelled {', '.join(labels[:8])} ({'letters' if style == 'letter' else 'Roman numerals'}).")
    return failed(
        f"Appendices labelled {', '.join(labels[:8])}; 23.5 uses Roman numerals (Appendix I, II) or letters (Appendix A, B).",
        [ev(first_page)] if first_page else [],
    )


__all__ = ["sections", "page_list"]
