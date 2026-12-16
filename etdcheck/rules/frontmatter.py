"""Title page, copyright page, declaration and abstract heading (25.1(a)-(c), 25.7(b)); session 05."""

from __future__ import annotations

import difflib
import re

from rapidfuzz import fuzz

from ..extract.frontmatter import page_rows
from ..extract.model import Page, pt_to_mm
from ..extract.structure import _is_upper, name_kind, normalise
from ..profile import PROGRAMMES
from .base import Context, Outcome, ev, failed, not_applicable, not_checkable, page_list, passed, rule

TEMPLATES = {
    "masters": "A Dissertation submitted to the University of Zambia in partial fulfilment of the requirements for the award of the degree of",
    "phd": "A Thesis submitted to the University of Zambia in fulfilment of the requirements of the degree of",
}
DESIGNATION = {"masters": "DISSERTATION", "phd": "THESIS"}
_WORDING = {"masters": "Master's", "phd": "doctoral", "partial": "'partial fulfilment'", "full": "'in fulfilment'"}
_DEGREE_RE = re.compile(
    r"\b(master|masters|doctor|doctorate|bachelor|postgraduate|m\.?\s?sc|m\.?\s?a\b|m\.?\s?ed|mba|m\.?\s?phil|ph\.?\s?d|ll\.?\s?m)",
    re.IGNORECASE,
)
_PHD_RE = re.compile(r"doctor\s+of\s+philosophy|\bph\.?\s?d\b|doctorate|\bdoctor\s+of\b", re.IGNORECASE)
_MASTERS_RE = re.compile(r"\bmaster'?s?\b|\bm\.?\s?sc\b|\bmba\b|\bm\.?\s?phil\b|\bll\.?\s?m\b", re.IGNORECASE)


def _title(ctx: Context):
    st = ctx.structure
    if st.title_page is None or st.title_info is None:
        return None
    return st.title_info


def _page(ctx: Context, idx: int) -> Page:
    return ctx.doc.pages[idx]


def _cm(v: float) -> float:
    return round(pt_to_mm(v) / 10, 1)


def _level(ctx: Context, ti) -> tuple[str | None, str]:
    """Document type (masters | phd) from the programme the user chose, else from the degree named on the title page."""
    if ctx.programme:
        kind = PROGRAMMES[ctx.programme]
        return ("phd" if kind.startswith("phd") else "masters"), "programme chosen"
    text = ti.statement or ti.text
    if _PHD_RE.search(text):
        return "phd", "degree named on the title page"
    if _MASTERS_RE.search(text):
        return "masters", "degree named on the title page"
    return None, ""


# ------------------------------------------------------------------ TTL


@rule("TTL-01")
def title_blocks(ctx: Context, spec):
    ti = _title(ctx)
    if ti is None or not ti.rows:
        return not_checkable("Title page not found.")
    want = spec.params.get("block_tops_cm", [6, 10, 16, 23])
    tol = spec.params.get("tolerance_cm", 1.0)
    found = {
        "title": ti.title_rows[0] if ti.title_rows else None,
        "by and name": ti.by_row or ti.name_row,
        "submission statement": ti.statement_rows[0] if ti.statement_rows else None,
        "university and date": ti.university_row or ti.date_row,
    }
    measured, off, missing = {}, [], []
    for (label, row), target in zip(found.items(), want, strict=False):
        if row is None:
            missing.append(label)
            continue
        top = _cm(row.bbox[1])
        measured[label.replace(" ", "_") + "_top_cm"] = top
        if abs(top - target) > tol:
            off.append(f"{label} at {top} cm (expected about {target} cm)")
    page = _page(ctx, ti.page)
    if missing and len(missing) == 4:
        return not_checkable("Title page blocks not recognised.")
    if off or missing:
        parts = off + [f"{m} not found" for m in missing]
        return failed("Title page layout: " + "; ".join(parts) + ".", [ev(page)], **measured)
    return passed(f"Title page blocks at about {', '.join(str(t) for t in want)} cm from the top.", **measured)


@rule("TTL-02")
def title_centred_caps(ctx: Context, spec):
    ti = _title(ctx)
    if ti is None or not ti.title_rows:
        return not_checkable("Title not found on the title page.")
    page = _page(ctx, ti.page)
    centre = page.width / 2
    tol = 12 / 25.4 * 72  # 12 mm: centred on the page or on the text area (40/25 mm margins shift it 7.5 mm)
    off = [r for r in ti.title_rows if abs((r.bbox[0] + r.bbox[2]) / 2 - centre) > tol]
    # Left-aligned or justified titles (accuracy spot-check, session 06): a line clearly shorter than the
    # widest title line but starting at the same left edge is not centred, however near the centre it falls.
    if len(ti.title_rows) >= 2:
        widest = max(ti.title_rows, key=lambda r: r.bbox[2] - r.bbox[0])
        w0 = widest.bbox[2] - widest.bbox[0]
        mm = 72 / 25.4
        for r in ti.title_rows:
            if r is widest or r in off:
                continue
            shorter = w0 - (r.bbox[2] - r.bbox[0])
            if shorter >= 5 * mm and abs(r.bbox[0] - widest.bbox[0]) <= 1.5 * mm:
                off.append(r)
    need_caps = spec.params.get("capitals", True)
    caps = _is_upper(ti.title)
    measured = {"title": ti.title[:200], "capitals": caps, "lines_not_centred": len(off)}
    problems = []
    if off:
        problems.append(
            "not centred (" + "; ".join(f"'{r.text[:40]}' at {pt_to_mm(r.bbox[0]):.0f}-{pt_to_mm(r.bbox[2]):.0f} mm" for r in off[:3]) + ")"
        )
    if need_caps and not caps:
        problems.append("not in capital letters")
    if problems:
        return failed(
            f"Title '{ti.title[:80]}' is " + " and ".join(problems) + ".",
            [ev(page, r.bbox) for r in (off or ti.title_rows[:1])],
            **measured,
        )
    return passed("Title is centred and in capital letters." if need_caps else "Title is centred.", **measured)


@rule("TTL-04")
def designation(ctx: Context, spec):
    ti = _title(ctx)
    if ti is None or not ti.rows:
        return not_checkable("Title page not found.")
    level, source = _level(ctx, ti)
    text = ti.statement or ti.text
    has_d = bool(re.search(r"\bdissertation\b", text, re.IGNORECASE))
    has_t = bool(re.search(r"\bthesis\b", text, re.IGNORECASE))
    found = "dissertation" if has_d and not has_t else "thesis" if has_t and not has_d else ("both" if has_d else "none")
    measured = {"designation": found, "level": level, "level_from": source}
    page = _page(ctx, ti.page)
    if level is None:
        return not_checkable(
            "Programme not given and no degree named on the title page; choose the programme type to check the designation.", **measured
        )
    want = DESIGNATION[level]
    lvl = "Master's" if level == "masters" else "doctoral"
    if found == want.lower():
        return passed(f"Designated {want} for a {lvl} manuscript ({source}).", **measured)
    if found == "none":
        return failed(f"Title page does not say DISSERTATION or THESIS; a {lvl} manuscript is designated {want}.", [ev(page)], **measured)
    if found == "both":
        return failed(f"Title page uses both 'dissertation' and 'thesis'; a {lvl} manuscript is designated {want}.", [ev(page)], **measured)
    return failed(f"Title page says {found.upper()}, but a {lvl} manuscript ({source}) is designated {want}.", [ev(page)], **measured)


@rule("TTL-05")
def by_name(ctx: Context, spec):
    ti = _title(ctx)
    if ti is None or not ti.rows:
        return not_checkable("Title page not found.")
    page = _page(ctx, ti.page)
    if ti.by_row is None:
        return failed("Title page has no 'by' line before the candidate's name.", [ev(page)])
    words = re.findall(r"[A-Za-zÀ-ÿ'’\-]+", ti.name)
    if not ti.name or not 2 <= len(words) <= 7:
        return failed("'by' is not followed by the candidate's name.", [ev(page, ti.by_row.bbox)], name=ti.name)
    return passed(f"'by' followed by the name '{ti.name}'.", name=ti.name)


def _missing_words(found: str, template: str) -> tuple[list[str], list[str]]:
    a, b = found.split(), template.split()
    missing, extra = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op in ("replace", "delete"):
            extra.append(" ".join(a[i1:i2]))
        if op in ("replace", "insert"):
            missing.append(" ".join(b[j1:j2]))
    return missing, extra


TRIVIAL_WORDS = {"the", "a", "an"}  # dropped articles are reported but do not fail TTL-06


def _norm_stmt(text: str) -> str:
    t = text.lower().replace("’", "'")
    t = re.sub(r"fulfill?ment", "fulfilment", t)  # US/UK spelling of the same word
    t = re.sub(r"[^a-z' ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@rule("TTL-06")
def submission_statement(ctx: Context, spec):
    ti = _title(ctx)
    if ti is None or not ti.rows:
        return not_checkable("Title page not found.")
    page = _page(ctx, ti.page)
    stmt = ti.statement
    if not stmt:
        tpl = next(iter((spec.params.get("templates") or {}).values()), "")  # the profile's wording (proposals: "A proposal ...")
        lead = (
            tpl.split(" in ")[0]
            if tpl and not spec.params.get("any_designation")
            else "A Dissertation/Thesis submitted to the University of Zambia"
        )
        return failed(f"No submission statement ('{lead} ...') on the title page.", [ev(page)])
    m = _DEGREE_RE.search(stmt)
    prefix, slot = (stmt[: m.start()], stmt[m.start() :]) if m else (stmt, "")
    templates = spec.params.get("templates") or TEMPLATES
    any_designation = spec.params.get("any_designation", False)  # 2015: "A thesis/dissertation submitted ..."
    norm = (lambda t: _norm_stmt(t).replace("dissertation", "thesis")) if any_designation else _norm_stmt
    level, source = _level(ctx, ti)
    candidates = [level] if level and level in templates else list(templates)
    scored = sorted(((fuzz.ratio(norm(prefix), norm(templates[k])) / 100, k) for k in candidates), reverse=True)
    score, k = scored[0]
    threshold = spec.params.get("min_similarity", 0.85)
    measured = {"statement": stmt[:300], "similarity": round(score, 2), "template": k, "degree": slot.strip(" .")[:120]}
    missing, extra = _missing_words(norm(prefix), norm(templates[k]))
    # The wording is prescribed verbatim (25.1(a)): beyond the similarity threshold, any missing or
    # replaced word other than an article fails (accuracy spot-check, session 06: annotators flagged
    # 'for the Degree of', 'at the Graduate School of Business' and a missing 'degree of').
    real_missing = [m for m in missing if set(m.split()) - TRIVIAL_WORDS]
    real_extra = [e for e in extra if set(e.split()) - TRIVIAL_WORDS]
    # session 17: the 'for'/'of' swap is no longer excused (strict wording, decision December 11, 2026; held-out-2 8806, 8500)
    if score >= threshold and slot and not real_missing and not real_extra:
        diff = (
            ("; small differences: " + ", ".join([f"missing '{m}'" for m in missing[:2]] + [f"'{e}'" for e in extra[:2]]))
            if missing or extra
            else ""
        )
        return passed(
            f"Submission statement matches the {_WORDING.get(k, k)} wording (similarity {score:.2f}); degree: '{slot.strip(' .')[:80]}'{diff}.",
            **measured,
        )
    detail = []
    if missing:
        detail.append("missing '" + "', '".join(missing[:3]) + "'")
    if extra:
        detail.append("instead has '" + "', '".join(extra[:3]) + "'")
    if not slot:
        detail.append("no degree named")
    ev_rows = [ev(page, r.bbox) for r in ti.statement_rows[:3]]
    return failed(
        f"Submission statement differs from the prescribed wording (similarity {score:.2f}): {'; '.join(detail)}. "
        f"Prescribed: '{templates[k].replace('A Dissertation', 'A thesis/dissertation') if any_designation else templates[k]} (degree) in (programme)'.",
        ev_rows,
        **measured,
    )


@rule("TTL-07")
def university_and_date(ctx: Context, spec):
    ti = _title(ctx)
    if ti is None or not ti.rows:
        return not_checkable("Title page not found.")
    page = _page(ctx, ti.page)
    if spec.params.get("edition") == 2015 or spec.params.get("foot") == "lusaka_year":  # 2015 26.2(a); proposals 23.1.2
        return _foot_2015(ti, page)
    problems, notes = [], []
    uni = ti.university_row
    measured = {"university": uni.text if uni else None, "date": ti.date_row.text if ti.date_row else None}
    if uni is None:
        problems.append("'The University of Zambia' not found after the submission statement")
    else:
        if uni.bbox[1] < 0.5 * page.height:
            problems.append(f"'{uni.text}' is in the upper half of the page ({_cm(uni.bbox[1])} cm), not at the foot")
        if not re.search(r"\bthe\s+university", uni.text, re.IGNORECASE):  # held-out 5880, 8550 (2024 as in 2015)
            problems.append(f"written '{uni.text}' (prescribed 'The University of Zambia')")
        elif _other_institution(uni.text):
            problems.append(f"written '{uni.text}' (prescribed 'The University of Zambia' alone)")
    if ti.date_row is None:
        problems.append("no date at the foot (Month, Year)")
    elif not ti.month:
        problems.append(f"date given as '{ti.date_row.text}' (year only); write Month, Year, e.g. 'May, {ti.year}'")
    if problems:
        return failed(
            "Title page foot: " + "; ".join(problems + notes) + ".", [ev(page, (uni or ti.date_row or ti.rows[-1]).bbox)], **measured
        )
    msg = f"'{uni.text}' and the date '{ti.date_row.text}' at the foot of the title page"
    return passed(msg + (f"; note: {notes[0]}" if notes else "") + ".", **measured)


def _other_institution(text: str) -> bool:
    """'The University of Zambia-Zimbabwe Open University': words after 'Zambia' other than Lusaka and a date."""
    m = re.search(r"zambia", text, re.IGNORECASE)
    if not m:
        return False
    rest = re.sub(r"(?i)\blusaka\b|\b(19|20)\d{2}\b|" + _MONTHS_ALT, " ", text[m.end() :])
    return bool(re.search(r"[A-Za-z]{3,}", rest))


_MONTHS_ALT = r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b"


def _foot_2015(ti, page):
    """26.2(a)(vi)-(vii): THE UNIVERSITY OF ZAMBIA / LUSAKA and the date (year only)."""
    uni = ti.university_row
    measured = {"university": uni.text if uni else None, "date": ti.date_row.text if ti.date_row else None}
    problems, notes = [], []
    if uni is None:
        problems.append("'THE UNIVERSITY OF ZAMBIA' not found after the submission statement")
    else:
        if uni.bbox[1] < 0.5 * page.height:
            problems.append(f"'{uni.text}' is in the upper half of the page ({_cm(uni.bbox[1])} cm), not at the foot")
        if not re.search(r"\bthe\s+university", uni.text, re.IGNORECASE):  # session 12 (Lighton): 'THE' is prescribed
            problems.append(f"written '{uni.text}' (prescribed 'THE UNIVERSITY OF ZAMBIA')")
        elif _other_institution(uni.text):  # a joint programme's partner named on the same line (held-out 7528)
            problems.append(f"written '{uni.text}' (prescribed 'THE UNIVERSITY OF ZAMBIA' alone)")
        below = " ".join(r.text for r in ti.rows if r.bbox[1] >= uni.bbox[1] - 2)
        if not re.search(r"\blusaka\b", below, re.IGNORECASE):
            problems.append("'LUSAKA' not found with the university name")
    if ti.date_row is None:
        problems.append("no year at the foot")
    elif ti.month or re.search(r"\b\d{1,2}(st|nd|rd|th)?\b(?!\d)", re.sub(r"(19|20)\d{2}", "", ti.date_row.text)):
        problems.append(f"date given as '{ti.date_row.text}'; the year only is prescribed")
    if problems:
        return failed(
            "Title page foot: " + "; ".join(problems + notes) + ".", [ev(page, (uni or ti.date_row or ti.rows[-1]).bbox)], **measured
        )
    msg = f"'{uni.text}', Lusaka and the date '{ti.date_row.text}' at the foot of the title page"
    return passed(msg + (f"; note: {notes[0]}" if notes else "") + ".", **measured)


# ------------------------------------------------------------------ CPY

_CPY_RE = re.compile(r"^©\s*(19|20)\d{2}\s+by\s+[^.]+?(\.\s*|\s+)all rights reserved\.?$", re.IGNORECASE)


@rule("CPY-01")
def copyright_line(ctx: Context, spec):
    st = ctx.structure
    if st.copyright_page is None or st.copyright_info is None:
        if spec.params.get("any_form"):
            return failed("No copyright declaration found among the preliminaries (26.2(b)).")
        return failed("No copyright page found; 25.1(b) requires '© <year> by <name>. All rights reserved.'")
    ci = st.copyright_info
    page = _page(ctx, ci.page)
    if spec.params.get("any_form"):  # 2015: a "Copyright Declaration", wording not prescribed
        found = re.sub(r"\s+", " ", ci.line or "").strip()
        return passed(f"Copyright declaration found on page {page.label}" + (f": '{found[:120]}'." if found else "."), line=found or None)
    if not ci.line:
        return failed("Copyright page has no '©' line; the prescribed text is '© <year> by <name>. All rights reserved.'", [ev(page)])
    line = re.sub(r"\s+", " ", ci.line).strip()
    canon = f"© {ci.year or '<year>'} by {ci.name or '<name>'}. All rights reserved."
    score = fuzz.ratio(line.lower(), canon.lower()) / 100
    measured = {"line": line, "similarity": round(score, 2)}
    if _CPY_RE.match(line) or score >= 0.9:
        return passed(f"Copyright line '{line}' follows the prescribed form.", **measured)
    if spec.params.get("close_form") and ci.year and ci.name:
        # decision December 16, 2026 (Lighton): a close form passes: '©', the year and the name in any order, 'by'
        # optional, and 'All rights reserved' on the line or elsewhere on the copyright page
        page_text = re.sub(r"\s+", " ", page.text).lower()
        if re.search(r"all\s+(copy)?rights?\s+(are\s+)?reserved", page_text):
            return passed(
                f"Copyright line '{line}' with 'All rights reserved' on the page: a close form of the prescribed '{canon}' (accepted).",
                **measured,
            )
    issues = []
    if not ci.year:
        issues.append("no year")
    elif not re.match(r"^©\s*(19|20)\d{2}", line):
        issues.append("year not right after ©")
    if not re.search(r"\bby\b", line, re.IGNORECASE):
        issues.append("no 'by'")
    if "reserved" not in line.lower():
        issues.append("'All rights reserved.' not on the line")
    return failed(
        f"Copyright line '{line}' differs from '{canon}'" + (f" ({', '.join(issues)})." if issues else "."),
        [ev(page, ci.line_rows[0].bbox)],
        **measured,
    )


@rule("CPY-02")
def copyright_centred(ctx: Context, spec):
    st = ctx.structure
    if st.copyright_page is None:
        return not_applicable("No copyright page found (CPY-01 reports it).")
    page = _page(ctx, st.copyright_page)
    rows = page_rows(page)
    if not rows:
        return not_checkable("Copyright page has no text.")
    x0, y0 = min(r.bbox[0] for r in rows), min(r.bbox[1] for r in rows)
    x1, y1 = max(r.bbox[2] for r in rows), max(r.bbox[3] for r in rows)
    tol_x = 12 / 25.4 * 72
    off_x = [r for r in rows if abs((r.bbox[0] + r.bbox[2]) / 2 - page.width / 2) > tol_x]
    vc = (y0 + y1) / 2 / page.height
    measured = {"block_centre_from_top_pct": round(100 * vc), "lines_not_centred": len(off_x)}
    problems = []
    if abs(vc - 0.5) > 0.15:
        problems.append(f"the text sits {'high' if vc < 0.5 else 'low'} on the page (block centre {100 * vc:.0f}% from the top)")
    wide = all(r.bbox[2] - r.bbox[0] > 0.6 * page.width for r in rows)
    if off_x and not wide:
        problems.append(f"{len(off_x)} line(s) not centred horizontally")
    if problems:
        return failed("Copyright text is not centred: " + "; ".join(problems) + ".", [ev(page, (x0, y0, x1, y1))], **measured)
    return passed("Copyright text is centred vertically and horizontally.", **measured)


def _same_name(a: str, b: str) -> float:
    return fuzz.token_sort_ratio(normalise(a), normalise(b)) / 100


@rule("CPY-04")
def copyright_name(ctx: Context, spec):
    st = ctx.structure
    ti, ci = st.title_info, st.copyright_info
    if ci is None or not ci.line:
        return not_applicable("No '©' line on a copyright page, so there is no name to compare (CPY-01 reports the missing line).")
    if ti is None or not ti.name:
        return not_checkable("Candidate's name not found on the title page.")
    if not ci.name and ci.institution:
        return failed(
            f"The copyright line names '{ci.institution}', not the candidate ('{ti.name}'); 25.1(b) prescribes the candidate's name.",
            [ev(_page(ctx, ci.page), ci.line_rows[0].bbox)],
            title_page=ti.name,
            copyright_page=ci.institution,
        )
    if not ci.name:
        # "© 2018" with the name on a line of its own further down the page (held-out 5880)
        row = next((r for r in ci.rows if len(r.text) <= 60 and _same_name(ti.name, r.text) >= 0.9), None)
        if row is not None:
            return passed(
                f"Name '{row.text.strip()}' on the copyright page (below the '©' line) matches the title page.",
                title_page=ti.name,
                copyright_page=row.text.strip(),
            )
        return not_checkable("No name found on the copyright ('©') line or below it.")
    s = _same_name(ti.name, ci.name)
    measured = {"title_page": ti.name, "copyright_page": ci.name, "similarity": round(s, 2)}
    if s >= 0.9:
        return passed(f"Name on the copyright page ('{ci.name}') matches the title page.", **measured)
    return failed(
        f"Name on the copyright page ('{ci.name}') differs from the title page ('{ti.name}').",
        [ev(_page(ctx, ci.page), ci.line_rows[0].bbox), ev(_page(ctx, ti.page), ti.name_row.bbox if ti.name_row else None)],
        **measured,
    )


@rule("CPY-05")
def copyright_year(ctx: Context, spec):
    st = ctx.structure
    ti, ci = st.title_info, st.copyright_info
    if ci is None or not ci.line:
        return not_applicable("No '©' line on a copyright page, so there is no year to compare (CPY-01 reports the missing line).")
    if not ci.year:
        return not_checkable("No year on the copyright ('©') line.")
    if ti is None or not ti.year:
        return not_checkable("No year found at the foot of the title page.")
    measured = {"title_page": ti.year, "copyright_page": ci.year}
    if ti.year == ci.year:
        return passed(f"Copyright year {ci.year} matches the title page.", **measured)
    return failed(
        f"Copyright year {ci.year} differs from the title page year {ti.year}.", [ev(_page(ctx, ci.page), ci.line_rows[0].bbox)], **measured
    )


# ------------------------------------------------------------------ DEC

_OWN_RE = re.compile(
    r"\b(my|own|the\s+author'?s?)\s+(own\s+)?(original\s+)?(independent\s+)?(work|research|investigation|effort)\b"
    r"|\b(?:is|are|was)\s+(?:entirely\s+)?(?:my|the\s+candidate'?s?)\s+own\b|\boriginal\s+work\b|\bwork\s+of\s+my\s+own\b|\bown\s+work\b"
    r"|\b(?:work|thesis|dissertation)\s+is\s+(?:entirely\s+|wholly\s+)?mine\b",
    re.IGNORECASE,
)
_PRIOR_RE = re.compile(
    r"\b(not|never)\b[^.;]{0,90}?\b(submitted|presented|accepted|offered|used)\b|\bno\s+material\b[^.;]{0,80}?\b(accepted|submitted|presented)\b"
    r"|\bneither\b[^.;]{0,140}?\bnor\b[^.;]{0,140}?\b(submitted|presented)\b",
    re.IGNORECASE,
)
_OWN_PROTO = ["this is my own work", "represents my own work", "is my original work", "is the result of my own research"]
_PRIOR_PROTO = ["has not previously been submitted for a degree", "has not been submitted to any other university"]


def _section_text(ctx: Context, sec) -> tuple[str, list[Page]]:
    pages = ctx.doc.pages[sec.start : min(sec.end, sec.start + 1) + 1]
    text = " ".join(" ".join(r.text for r in page_rows(p)) for p in pages)
    text = re.sub(r"(\w)-\s+(?=[a-z])", r"\1", text).replace("’", "'")
    return re.sub(r"\s+", " ", text), pages


def _declaration(ctx: Context):
    """(section, text, pages, heading_found). Falls back to a preliminary page that carries the wording (7245: "Preface")."""
    key = "declaration"
    if key in ctx.cache:
        return ctx.cache[key]
    st = ctx.structure
    sec = st.prelim("declaration")
    out = None
    if sec is not None:
        out = (sec, *_section_text(ctx, sec), True)
    else:
        for s in st.preliminaries:
            if s.kind in ("title", "abstract", "toc", "list_of_tables", "list_of_figures", "list_of_abbreviations", "copyright"):
                continue
            text, pages = _section_text(ctx, s)
            if _says(text, _OWN_RE, _OWN_PROTO) and _says(text, _PRIOR_RE, _PRIOR_PROTO):
                out = (s, text, pages, False)
                break
    ctx.cache[key] = out
    return out


def _says(text: str, rx: re.Pattern, protos: list[str]) -> bool:
    if rx.search(text):
        return True
    low = text.lower()
    return any(fuzz.partial_ratio(p, low) >= 90 for p in protos)


@rule("DEC-01")
def declaration_wording(ctx: Context, spec):
    got = _declaration(ctx)
    if got is None:
        return failed("No declaration found among the preliminaries (25.1(c)).")
    sec, text, pages, headed = got
    own, prior = _says(text, _OWN_RE, _OWN_PROTO), _says(text, _PRIOR_RE, _PRIOR_PROTO)
    measured = {"own_work": own, "not_previously_submitted": prior, "headed_declaration": headed}
    if own and prior:
        where = "" if headed else f" (found under '{sec.title or sec.kind}' on page {pages[0].label}, not on a page headed Declaration)"
        return passed(
            "Declaration states that the work is the candidate's own and has not previously been submitted" + where + ".", **measured
        )
    missing = []
    if not own:
        missing.append("that the work is the candidate's own")
    if not prior:
        missing.append("that it has not previously been submitted for a degree, diploma or other qualification")
    return failed("Declaration does not state " + " or ".join(missing) + ".", [ev(pages[0])], **measured)


_TYPED_LINE_RE = re.compile(r"[._…‥_]{6,}|…{2,}|_{4,}|(?:\.\s){5,}|[-–—]{8,}")  # dashed lines (held-out-2 9157)


@rule("DEC-02")
def declaration_signed(ctx: Context, spec):
    got = _declaration(ctx)
    if got is None:
        return not_checkable("No declaration found.")
    page = got[2][0]
    W, H = page.width, page.height
    imgs = [
        b for b in page.images if (b[2] - b[0]) * (b[3] - b[1]) < 0.4 * W * H and b[0] > 2 and b[1] > 2 and b[2] < W - 2 and b[3] < H - 2
    ]
    # thin rules away from the running header/footer zones (LaTeX header rules sit about 30 mm from the top)
    lines = [b for b in page.drawings if (b[3] - b[1]) <= 3 and 30 <= (b[2] - b[0]) < 0.9 * W and 0.15 * H < b[1] < 0.9 * H]
    typed = [r for r in page_rows(page) if _TYPED_LINE_RE.search(r.text)]
    measured = {"images": len(imgs), "drawn_lines": len(lines), "typed_lines": len(typed)}
    if imgs:
        return passed("Declaration page carries an image (signature); its authenticity cannot be verified.", **measured)
    if typed:
        return passed(f"Declaration page has a signature line ('{typed[0].text[:40]}').", **measured)
    if lines:
        return passed("Declaration page has a drawn signature line.", **measured)
    return failed("No signature image or signature line found on the declaration page.", [ev(page)], **measured)


@rule("DEC-04")
def approval_page(ctx: Context, spec):
    st = ctx.structure
    sec = st.prelim("approval")
    listed = next((e for e in st.toc_entries if (name_kind(e.title) or ("",))[0] == "approval"), None)
    if spec.params.get("required"):
        return _approval_required(ctx, spec, sec, listed)
    if sec is None and listed is not None:
        return passed(
            f"Certificate of Approval listed in the contents (page {listed.page_text}); information only, not required by the 2024 regulations.",
            present=True,
        )
    if sec is None:
        return passed("No Certificate of Approval page found; the 2024 regulations no longer list one (information only).", present=False)
    page = ctx.doc.pages[sec.start]
    return Outcome(
        True,
        f"Certificate of Approval found on page {page.label} (required by the 2015 rules, not listed in 2024; information only).",
        {"present": True},
        [ev(page)],
    )


def _approval_required(ctx: Context, spec, sec, listed):
    """2015 26.2(d): the Certificate of Approval is required, with the approval statement and spaces to sign and date."""
    if sec is None:
        end = ctx.structure.main_start if ctx.structure.main_start is not None else min(len(ctx.doc.pages), 15)
        scans = [p for p in ctx.doc.pages[:end] if p.scanned]
        if scans:  # e.g. a signed approval page inserted as a scan (no text to read)
            listed_on = f"; the contents list it on page {listed.page_text}" if listed else ""
            return Outcome(
                None,
                f"No Certificate of Approval found in the text{listed_on}. Preliminary page(s) {page_list(scans)} are scanned images: "
                "check by eye that one of them is the Certificate of Approval with the approval statement and signatures.",
                {"present": None},
                [ev(p, note="scanned page") for p in scans],
                status="not_checkable",
            )
        where = f" (the contents list it on page {listed.page_text}, but the page itself was not found)" if listed else ""
        return failed(f"No Certificate of Approval found among the preliminaries{where}; 26.2(d) requires one.", present=False)
    text, pages = _section_text(ctx, sec)
    low = re.sub(r"\s+", " ", text.lower())
    wording = spec.params.get("wording", "has been approved as")
    probe = low.find("approved")
    window = low[max(0, probe - 60) : probe + 200] if probe >= 0 else low[:300]
    score = fuzz.partial_ratio(wording.lower(), window) / 100 if window else 0.0
    signs = len(re.findall(r"(examiner|signature|signed|_{5,}|\.{8,}|…{4,})", low))
    dated = bool(re.search(r"(?<![a-z])date(?![a-z])", low))  # '____Date:____' (held-out-2 8997)
    measured = {"present": True, "similarity": round(score, 2), "signature_marks": signs, "date_space": dated}
    problems = []
    close = (
        spec.params.get("close_form")
        and re.search(r"\b(approv\w*|recommend\w*)\b", low)
        and re.search(r"\b(thesis|dissertation)\b", low)
        and re.search(r"\b(degree|award|fulfil\w*|requirements?)\b", low)
    )
    measured["close_form"] = bool(close) and (probe < 0 or score < 0.6)
    if (probe < 0 or score < 0.6) and not close:
        problems.append(
            "the approval statement ('This thesis/dissertation of ... has been approved as fulfilling the requirements ...') was not found"
        )
    if signs < 2:
        problems.append("no spaces for the examiners' signatures")
    if not dated:
        problems.append("no space for the date of approval")
    first = pages[0]
    if problems:
        return failed(f"Certificate of Approval on page {first.label}: " + "; ".join(problems) + ".", [ev(first)], **measured)
    if measured["close_form"]:
        return Outcome(
            True,
            f"Certificate of Approval on page {first.label} with an approval statement worded differently from 26.2(d) "
            "(accepted as a close form) and spaces to sign and date.",
            measured,
            [ev(first)],
        )
    return Outcome(
        True,
        f"Certificate of Approval on page {first.label} with the approval statement and spaces to sign and date.",
        measured,
        [ev(first)],
    )


# ------------------------------------------------------------------ ABS-05


@rule("ABS-05")
def abstract_heading(ctx: Context, spec):
    st = ctx.structure
    sec = st.prelim("abstract")
    if sec is None:
        return not_checkable("Abstract not found.")
    ti = st.title_info
    if ti is None or not ti.title:
        return not_checkable("Title page title not found, so the abstract heading cannot be compared with it.")
    page = ctx.doc.pages[sec.start]
    body = {li for pi, li in st.abstract_lines if pi == page.index}
    first_body = min(body) if body else len(page.lines)
    header: list[str] = [page.lines[li].text for pi, li in st.abstract_header if pi == page.index]
    header += [
        ln.text
        for i, ln in enumerate(page.lines)
        if i < first_body and i not in page.furniture and ln.text and (page.index, i) not in st.abstract_header
    ]
    htext = normalise(" ".join(header))
    title = normalise(ti.title)
    t_score = fuzz.partial_ratio(title, htext) / 100 if htext and len(htext) >= 0.6 * len(title) else 0.0
    n_score = fuzz.token_set_ratio(normalise(ti.name), htext) / 100 if ti.name and htext else 0.0
    measured = {"title_similarity": round(t_score, 2), "author_similarity": round(n_score, 2), "heading": " | ".join(header)[:200]}
    missing = [w for w, s in (("title", t_score), ("author", n_score)) if s < 0.85]
    if not missing:
        return passed("Abstract heading carries the author and the title.", **measured)
    return failed(f"Abstract heading does not show the {' or the '.join(missing)} (25.7(b)).", [ev(page)], **measured)
