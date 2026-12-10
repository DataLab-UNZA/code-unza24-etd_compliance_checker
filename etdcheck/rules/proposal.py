"""PRP rules: research proposals, February 2024 regulations sections 23 and 24 (session 12; SRS FR-52, SDD D25).

A proposal has a cover page and then numbered sections (no preliminaries), so these rules find the section headings
themselves: short lines (at most ten words, no full stop at the end, not a contents line) whose text, without its
numbering, matches a heading name of 24.1-24.5 closely. The thesis rules reused by the profile (title page, typography,
referencing) work unchanged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from rapidfuzz import fuzz

from ..extract.frontmatter import _INSTITUTION_RE, page_rows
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
    ("sample", "Study Sample", ["study sample", "sample", "sample size", "sample size determination", "sample and sampling"]),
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
    t = re.sub(r"[^a-z ]", " ", t.lower().replace("&", " and "))
    return re.sub(r"\s+", " ", t).strip()


def _heading_like(text: str) -> bool:
    words = text.split()
    return 0 < len(words) <= 10 and not text.rstrip().endswith((".", ",", ";")) and not _LEADER_RE.search(text)


def sections(ctx: Context) -> list[Found]:
    """First occurrence of each 24.x heading after the cover page, in reading order."""
    if "prp_sections" in ctx.cache:
        return ctx.cache["prp_sections"]
    found: dict[str, Found] = {}
    for p in ctx.doc.pages[1:]:
        for ln in p.content_lines:
            text = ln.text
            if not _heading_like(text):
                continue
            n = _norm(text)
            if not n:
                continue
            for key, _, names in SECTIONS:
                if key in found:
                    continue
                if any(n == a or (len(n) > 6 and fuzz.ratio(n, a) >= 90) for a in names):
                    found[key] = Found(key, p.index, text, ln.bbox)
                    break
    out = sorted(found.values(), key=lambda f: (f.page, f.bbox[1]))
    ctx.cache["prp_sections"] = out
    return out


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


def cover_title(page) -> str:
    """The first block of rows on the cover page, skipping university/school/department lines and logos.

    A proposal cover page has no "by" line (23.1.2: title, then the student's name), so the thesis title parser, which
    ends the title at "by", would take the name for the title."""
    rows = [r for r in page_rows(page) if not (_INSTITUTION_RE.search(r.text) and len(r.text.split()) <= 8)]
    if not rows:
        return ""
    block = [rows[0]]
    for r in rows[1:]:
        prev = block[-1]
        h = max(prev.bbox[3] - prev.bbox[1], 1.0)
        if r.bbox[1] - prev.bbox[3] > 1.2 * h:
            break
        block.append(r)
    return " ".join(r.text for r in block)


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


_ITEM_RE = re.compile(r"^\s*(\(?[ivx]{1,4}[.)]|\(?[a-h][.)]|\d{1,2}[.)]|[•●▪◦\-–])\s+\S")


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
    items = [ln for ln in block.splitlines() if _ITEM_RE.match(ln)]
    limit = 5 if level.startswith("phd") else 3
    measured = {"objectives": len(items), "limit": limit}
    if not items:
        return not_checkable("Specific objectives not found as a numbered or bulleted list.", **measured)
    page = ctx.doc.pages[start.page]
    if len(items) <= limit:
        return passed(f"{len(items)} specific objectives (at most {limit}).", **measured)
    return failed(
        f"{len(items)} specific objectives; 23.1.4(e)(i) allows at most {limit} for {'PhD' if limit == 5 else 'Master’s'} students.",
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
_JOURNAL_RE = re.compile(r"\b\d+\s*\(\s*\d+[\-–]?\d*\s*\)|journal|\bvol\.|\bdoi\b|https?://doi", re.I)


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
    if year is None:
        return not_checkable("Proposal year not found on the cover page.")
    stop = _get(ctx, "appendices")
    lines = []
    for p in ctx.doc.pages[r.page : (stop.page if stop and stop.page > r.page else len(ctx.doc.pages))]:
        lines += [ln.text for ln in p.content_lines if (p.index, ln.bbox[1]) > (r.page, r.bbox[1])]
    entries, cur = [], ""
    for t in lines:  # an entry starts with "Surname, I." / an organisation followed by a year
        if re.match(r"^[A-Z][\w'’\-]+(,|\s+\()", t) and cur:
            entries.append(cur)
            cur = t
        else:
            cur = (cur + " " + t).strip()
    if cur:
        entries.append(cur)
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
            f"About {len(recent)} journal articles from {year - window} to {year} in the references (at least {need}).", **measured
        )
    return failed(
        f"About {len(recent)} journal articles from {year - window} to {year} found among {len(entries)} references; 23.1.5(e) asks for at "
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
