"""Rules that depend on detected structure: PRE (25.1), TXT (25.2, 25.3, 26), PAG-06, LEN-01."""

from __future__ import annotations

import re
from collections import Counter

from rapidfuzz import fuzz

from ..extract.structure import Section, norm_label, normalise
from .abstract import count_words
from .base import Context, ev, failed, not_applicable, not_checkable, passed, rule

KIND_LABEL = {
    "title": "title page",
    "copyright": "copyright page",
    "declaration": "declaration",
    "approval": "certificate of approval",
    "dedication": "dedication",
    "abstract": "abstract",
    "acknowledgements": "acknowledgements",
    "preface": "preface",
    "toc": "table of contents",
    "list_of_tables": "list of tables",
    "list_of_figures": "list of figures",
    "list_of_abbreviations": "list of abbreviations",
    "list_of_papers": "list of papers",
    "definitions": "definitions",
}

# 25.1 order; title and copyright share a rank (decision December 7, 2026: either order accepted)
PRE_ORDER = {
    "title": 0,
    "copyright": 0,
    "declaration": 2,
    "abstract": 3,
    "acknowledgements": 4,
    "toc": 5,
    "list_of_tables": 6,
    "list_of_figures": 7,
    "list_of_abbreviations": 8,
}


def _label(ctx: Context, sec: Section) -> str:
    return ctx.doc.pages[sec.start].label


# ------------------------------------------------------------------ PRE


@rule("PRE-01")
def prelim_order(ctx: Context, spec):
    st = ctx.structure
    if st.main_start is None:
        return not_checkable("Start of the main text not found, so the preliminaries cannot be delimited.")
    order = PRE_ORDER
    if spec.params.get("order"):  # 2015: a strict order that includes the certificate of approval
        order = {k: i for i, k in enumerate(spec.params["order"])}
    seq = [s for s in st.preliminaries if s.kind in order]
    if len(seq) < 2:
        return not_checkable("Fewer than two of the listed preliminary sections were found.")
    found = " > ".join(KIND_LABEL[s.kind] for s in seq)
    others = sorted({KIND_LABEL[s.kind] for s in st.preliminaries if s.kind not in order})
    tp, cp = st.title_page, st.copyright_page
    order_note = ""
    if tp is not None and cp is not None and order["title"] == order["copyright"]:
        order_note = " Copyright page " + ("follows" if cp > tp else "precedes") + " the title page (either order accepted)."
    measured = {"order_found": [s.kind for s in seq]}
    if others:
        measured["not_ranked"] = others
    out = []
    for k, s in enumerate(seq):
        later_lower = [t for t in seq[k + 1 :] if order[t.kind] < order[s.kind]]
        if later_lower:
            out.append((s, later_lower[0]))
    extra = f" Not ranked by 25.1: {', '.join(others)}." if others else ""
    if not out:
        return passed(f"Preliminaries are in the 25.1 order: {found}.{order_note}{extra}", **measured)
    first, before = out[0]
    return failed(
        f"Preliminaries out of the 25.1 order: {KIND_LABEL[first.kind]} (page {_label(ctx, first)}) comes before "
        f"{KIND_LABEL[before.kind]} (page {_label(ctx, before)}). Found: {found}.{order_note}{extra}",
        [ev(ctx.doc.pages[s.start], s.bbox, note=f"{KIND_LABEL[s.kind]} before {KIND_LABEL[b.kind]}") for s, b in out],
        **measured,
    )


_ACRONYM_RE = re.compile(r"\b([A-Z]{3,6})s?\b")
_NOT_ACRONYMS = {"II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII", "OK", "TV", "AM", "PM", "USA", "UK"}


def acronyms_used(ctx: Context) -> Counter:
    st = ctx.structure
    if st.main_start is None:
        return Counter()
    c: Counter = Counter()
    last = st.main_end if st.main_end is not None else len(ctx.doc.pages) - 1
    for p in ctx.doc.pages[st.main_start : last + 1]:
        for ln in p.content_lines:
            t = ln.text
            letters = [ch for ch in t if ch.isalpha()]
            if not letters or sum(ch.isupper() for ch in letters) > 0.5 * len(letters):
                continue  # headings in capitals
            for m in _ACRONYM_RE.finditer(t):
                tok = m.group(1)
                if tok not in _NOT_ACRONYMS:
                    c[tok] += 1
    return c


@rule("PRE-02")
def prelims_present(ctx: Context, spec):
    st = ctx.structure
    if st.main_start is None:
        return not_checkable("Start of the main text not found, so the preliminaries cannot be delimited.")
    tables = [c for c in st.captions if c.kind == "table" and not c.in_lists and c.page >= st.main_start]
    figures = [c for c in st.captions if c.kind == "figure" and not c.in_lists and c.page >= st.main_start]
    acr = {k: v for k, v in acronyms_used(ctx).items() if v >= 2}
    needed = {"acknowledgements": "always", "toc": "always"}
    if tables:
        needed["list_of_tables"] = f"{len(tables)} table captions"
    if figures:
        needed["list_of_figures"] = f"{len(figures)} figure captions"
    if len(acr) >= 5:
        needed["list_of_abbreviations"] = f"{len(acr)} abbreviations used, e.g. {', '.join(sorted(acr, key=lambda k: -acr[k])[:5])}"
    present = {s.kind for s in st.preliminaries}
    missing = [k for k in needed if k not in present]
    measured = {
        "required": list(needed),
        "missing": missing,
        "table_captions": len(tables),
        "figure_captions": len(figures),
        "abbreviations_used": len(acr),
    }
    if not missing:
        return passed(f"Required preliminaries present: {', '.join(KIND_LABEL[k] for k in needed)}.", **measured)
    why = "; ".join(f"{KIND_LABEL[k]} ({needed[k]})" for k in missing)
    note = (
        " Abbreviations used only in the bibliography may be listed at its head instead (25.1(i))."
        if "list_of_abbreviations" in missing
        else ""
    )
    return failed(f"Missing preliminary section(s): {why}.{note}", **measured)


def _norm(text: str) -> str:
    t = text.lower().replace("’", "'")
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _where(ctx: Context, idx: int) -> str:
    p = ctx.doc.pages[idx]
    return f"page {p.number.text}" if p.number else f"unnumbered PDF page {idx + 1}"


def _same_number(ctx: Context, idx: int) -> list[int]:
    """Physical pages printing the same number as page idx (Word section breaks can repeat numbers)."""
    num = ctx.doc.pages[idx].number
    if num is None:
        return [idx]
    return [p.index for p in ctx.doc.pages if p.number and p.number.kind == num.kind and p.number.value == num.value]


def _page_norm(ctx: Context, idx: int, cache: dict) -> str:
    if idx not in cache:
        p = ctx.doc.pages[idx]
        cache[idx] = _norm(" ".join(ln.text for ln in p.content_lines))
    return cache[idx]


def _on_page(title: str, ctx: Context, idx: int, cache: dict, allow_lists: bool = False) -> bool:
    t = _norm(title)[:80]
    if len(t) < 3 or not (0 <= idx < len(ctx.doc.pages)):
        return False
    if not allow_lists and idx in cache.setdefault("_skip", set()):
        return False
    text = _page_norm(ctx, idx, cache)
    if t in text:
        return True
    return len(t) >= 8 and fuzz.partial_ratio(t, text) >= 90


def _retitled(listed: str, caption: str) -> bool:
    """The list gives the table or figure a different title from its caption: words added or dropped in the middle,
    not a caption cut at its first line or a list entry cut short (either may be a prefix of the other)."""
    cap = _norm(caption)
    if len(cap) < 12 or not caption.strip()[:1].isupper():  # 'represents the ...': a sentence, not a caption
        return False
    a, b = sorted((listed, cap), key=len)
    if b.startswith(a[: max(12, len(a) - 3)]):
        return False
    return fuzz.ratio(listed, cap) < 85 and fuzz.partial_ratio(a, b) < 85


@rule("PRE-04")
def toc_matches(ctx: Context, spec):
    st = ctx.structure
    entries = [e for e in st.toc_entries if e.target is not None]
    if not entries:
        return not_checkable("No table of contents entries with page numbers were found.")
    cache: dict = {"_skip": set(st.list_pages)}  # never "find" an entry on the contents/list pages themselves
    wrong, unlocated = [], []
    for e in entries:
        if any(_on_page(e.title, ctx, i, cache, allow_lists=True) for i in _same_number(ctx, e.target)):
            continue
        near = [i for d in (1, -1, 2, -2, 3, -3) for i in [e.target + d] if _on_page(e.title, ctx, i, cache)]
        if near:
            wrong.append((e, near[0]))
        else:
            unlocated.append(e)
    # list of tables / figures against the captions
    caps: dict = {}
    for c in st.captions:
        if not c.in_lists:  # a label can be used twice (held-out 8839: two Tables 4.5); any of them may match
            caps.setdefault((c.kind, c.label), []).append(c)
    list_checked = 0
    retitled = []
    for ents in st.list_entries.values():
        for e in ents:
            m = re.match(
                r"^(table|figure|fig\.?|map|plate|chart)\s*:?\s*(\d{1,2}(?:\.?\s)\d{1,3}(?=\s*[:\-–—])|\d{1,2}(?:[.\-–]\d{1,3}){0,2})",
                e.title,
                re.I,
            )
            if not m or e.target is None:
                continue
            ck = "table" if m.group(1).lower() == "table" else "figure"
            found = caps.get((ck, norm_label(m.group(2))))
            if not found:
                continue
            list_checked += 1
            here = _same_number(ctx, e.target)
            if not any(c.page in here for c in found):
                wrong.append((e, found[0].page))
                continue
            # the listed title must match the caption (held-out-2 4894: 'Type of Teacher One Wanted to be by Gender
            # and Location' listed, 'Type of Teacher by Gender and Location' captioned)
            listed = _norm(re.sub(r"^\s*[:.\-–—]\s*", "", e.title[m.end() :]))
            if len(listed) >= 12 and all(_retitled(listed, c.text) for c in found):
                retitled.append((e, found[0]))
    # chapters missing from the TOC
    toc_norm = [_norm(e.title) for e in st.toc_entries]
    absent = []
    for c in st.chapters:
        t = _norm(c.title)
        if len(t) >= 5 and st.toc_entries and not any(t in x or fuzz.partial_ratio(t, x) >= 90 for x in toc_norm):
            absent.append(c)
    measured = {
        "toc_entries_checked": len(entries),
        "list_entries_checked": list_checked,
        "wrong_page": len(wrong),
        "not_located": len(unlocated),
        "chapters_missing_from_toc": len(absent),
        "list_titles_differing": len(retitled),
    }
    bad = bool(wrong) or bool(absent) or bool(retitled) or (len(unlocated) >= 3 and len(unlocated) > 0.25 * len(entries))
    if not bad:
        note = f" ({len(unlocated)} entr{'y' if len(unlocated) == 1 else 'ies'} could not be located in the text)" if unlocated else ""
        return passed(f"{len(entries)} contents entries and {list_checked} list entries point to the right pages{note}.", **measured)
    pages = ctx.doc.pages
    evidence = [
        ev(pages[e.listed_on], e.bbox, note=f"'{e.title[:60]}' listed on page {e.page_text}, found on {_where(ctx, found)}")
        for e, found in wrong[:60]
    ]
    evidence += [ev(pages[c.start], c.bbox, note=f"chapter '{c.title[:60]}' not in the table of contents") for c in absent]
    evidence += [
        ev(pages[e.listed_on], e.bbox, note=f"'{e.title[:60]}' (page {e.page_text}) not found near that page") for e in unlocated[:20]
    ]
    parts = []
    if wrong:
        e, found = wrong[0]
        parts.append(
            f"{len(wrong)} entr{'y' if len(wrong) == 1 else 'ies'} point to the wrong page (first: '{e.title[:50]}' listed as {e.page_text}, found on {_where(ctx, found)})"
        )
    if absent:
        parts.append(f"{len(absent)} chapter(s) missing from the table of contents")
    if retitled:
        e, c = retitled[0]
        parts.append(f"{len(retitled)} list title(s) differ from the caption (first: '{e.title[:60]}' against the caption '{c.text[:60]}')")
    evidence += [ev(pages[c.page], c.bbox, note=f"listed as '{e.title[:60]}'") for e, c in retitled[:20]]
    if unlocated and (len(unlocated) >= 3 and len(unlocated) > 0.25 * len(entries)):
        parts.append(f"{len(unlocated)} of {len(entries)} entries could not be found near their listed pages")
    return failed("Table of contents / lists do not match the text: " + "; ".join(parts) + ".", evidence, **measured)


# ------------------------------------------------------------------ TXT

CHAPTER_ROLES = {
    "Introduction": ["introduction", "background", "orientation"],  # 'Orientation of the Study' (held-out-2 8806)
    "Literature Review": [
        "literature",
        "related work",
        "theoretical framework",
        "conceptual framework",
        "review of",
        "state of the art",
        "theoretical and conceptual",
    ],
    "Methodology": ["methodology", "methods", "method", "research design", "materials and", "approach"],
    "Results": ["results", "findings", "data analysis", "analysis", "presentation", "evaluation", "experiment"],
    "Discussion": ["discussion"],
    "Conclusion and Recommendations": ["conclusion", "recommendation", "concluding", "summary"],
}


def chapter_titles(ctx: Context) -> list[tuple[Section, str]]:
    st = ctx.structure
    out = []
    for c in st.chapters:
        title = c.title
        if not title and c.number is not None:
            # take the title from the TOC entry "Chapter N ..." if the page heading had none
            for e in st.toc_entries:
                if e.target == c.start and e.level == 1:
                    title = e.title
                    break
        out.append((c, title))
    return out


def _numbered_section_in(ctx: Context, chap: Section, word: str) -> str | None:
    """A numbered section heading ("4.4 Discussion ...") containing ``word`` inside chapter ``chap``."""
    st = ctx.structure
    num = chap.number
    pat = re.compile(rf"^{num}\.\d{{1,2}}\.?\s+(?P<t>.{{3,100}})$" if num is not None else r"^\d{1,2}\.\d{1,2}\.?\s+(?P<t>.{3,100})$")
    for e in st.toc_entries:
        if e.level == 2 and e.target is not None and chap.start <= e.target <= chap.end:
            m = pat.match(e.title)
            if m and word in normalise(m.group("t")):
                return e.title
    for p in ctx.doc.pages[chap.start : chap.end + 1]:
        for ln in p.content_lines:
            m = pat.match(ln.text.strip())
            if m and word in normalise(m.group("t")).split()[:4]:
                return ln.text.strip()
    return None


@rule("TXT-01")
def chapter_organisation(ctx: Context, spec):
    st = ctx.structure
    if st.main_start is None or not st.chapters or st.chapters[0].method == "position":
        return not_checkable("No chapter headings were detected.")
    titles = chapter_titles(ctx)
    found: dict[str, Section] = {}
    for k, (c, t) in enumerate(titles):
        n = normalise(t)
        for role, keys in CHAPTER_ROLES.items():
            if role == "Introduction" and k > 0:
                keys = [x for x in keys if x not in ("background", "orientation")]  # Introduction only as Chapter One
            if role not in found and any(re.search(rf"\b{re.escape(x)}", n) for x in keys):
                found[role] = c
    # merged chapters (decision December 11, 2026): a Results chapter with a numbered Discussion section
    # ("4.4 Discussion of the findings") covers the Discussion
    merged = []
    res = found.get("Results")
    if "Discussion" not in found and res is not None:
        sec = _numbered_section_in(ctx, res, "discussion")
        if sec:
            found["Discussion"] = res
            merged.append(f"Discussion as section '{sec[:50]}' of chapter {res.number if res.number is not None else '-'}")
    missing = [r for r in CHAPTER_ROLES if r not in found]
    listing = "; ".join(f"{c.number if c.number is not None else '-'}. {t[:50]}" for c, t in titles)
    measured = {"chapters": len(titles), "roles_found": list(found), "missing": missing}
    if merged:
        measured["merged"] = merged
    if not missing:
        extra = f" Accepted as merged: {'; '.join(merged)}." if merged else ""
        return passed(f"{len(titles)} chapters cover Introduction to Conclusion ({listing}).{extra}", **measured)
    return failed(
        f"No chapter recognisable as {', '.join(missing)} (25.2; merged chapters accepted). Chapters: {listing}.",
        [ev(ctx.doc.pages[c.start], c.bbox) for c, _t in titles],
        **measured,
    )


@rule("TXT-02")
def end_matter(ctx: Context, spec):
    st = ctx.structure
    if st.main_start is None:
        return not_checkable("Start of the main text not found.")
    pages = ctx.doc.pages
    appx = [a for a in st.appendices if a.kind == "appendix"] or st.appendices
    if st.references is None:
        inner = [s for s in st.other_end_matter if s.kind == "references"]
        if inner:
            return failed(
                f"No references list after the main text; reference lists found only inside chapters (pages {', '.join(pages[s.start].label for s in inner[:10])}).",
                [ev(pages[s.start], s.bbox) for s in inner[:20]],
            )
        return failed("No references or bibliography section found after the main text (25.3).")
    r = st.references
    measured = {"references_page": pages[r.start].label, "appendices": len(appx)}
    before = [a for a in appx if a.start < r.start]
    if before:
        return failed(
            f"Appendices (from page {pages[before[0].start].label}) come before the references (page {pages[r.start].label}); 25.3 lists references, then appendices.",
            [ev(pages[before[0].start], before[0].bbox), ev(pages[r.start], r.bbox)],
            **measured,
        )
    tail = f", followed by {len(appx)} appendix heading(s) from page {pages[appx[0].start].label}" if appx else "; no appendices"
    return passed(f"References (page {pages[r.start].label}) follow the main text{tail}.", **measured)


CUMULATIVE_ORDER = [
    ("title", ["__title__"]),
    ("acknowledgement", ["acknowledgement", "acknowledgment"]),
    ("contents", ["table of contents", "contents"]),
    ("list of papers", ["list of papers", "list of publications", "publications", "papers included", "appended papers"]),
    ("abbreviations", ["abbreviation", "acronym"]),
    ("abstract", ["abstract"]),
    ("introduction", ["introduction"]),
    ("aims of the study", ["aims", "aim of", "objectives"]),
    ("summaries of individual papers", ["summar", "overview of the papers", "synopsis"]),
    ("methodological considerations", ["methodolog", "methods"]),
    ("discussion", ["discussion"]),
    ("future work", ["future", "further research", "further work"]),
    ("references", ["references", "bibliography"]),
    ("appendix (the papers)", ["appendix", "appendices", "paper i", "paper 1", "papers"]),
]


@rule("TXT-03")
def cumulative_structure(ctx: Context, spec):
    if ctx.programme != "phd_cumulative":
        return not_applicable("Applies only to a PhD by cumulative publications (26).")
    st = ctx.structure
    # landmarks: every styled heading plus TOC entries resolved to pages
    toc = set(st.toc_pages) | st.list_pages
    # headings on contents/list pages are entries, not sections; the sections themselves come from structure
    marks = [(h.page, normalise(h.text)) for h in st.headings if h.page not in toc]
    marks += [(e.target, normalise(e.title)) for e in st.toc_entries if e.target is not None]
    marks += [(s.start, KIND_LABEL.get(s.kind, s.kind)) for s in st.preliminaries]
    if st.references:
        marks.append((st.references.start, "references"))
    marks += [(a.start, "appendix") for a in st.appendices]
    marks.sort()
    found: list[tuple[str, int]] = []
    missing = []
    pos = -1
    for name, keys in CUMULATIVE_ORDER:
        if keys == ["__title__"]:
            page = st.title_page
        else:
            cands = [p for p, t in marks if any(k in t for k in keys)]
            after = [p for p in cands if p >= pos]
            page = after[0] if after else (cands[0] if cands else None)
        if page is None:
            missing.append(name)
            continue
        found.append((name, page))
        pos = max(pos, page)
    disorder = [(a, b) for (a, pa), (b, pb) in zip(found, found[1:], strict=False) if pb < pa]
    pages = ctx.doc.pages
    measured = {"found": {n: pages[p].label for n, p in found}, "missing": missing}
    if not missing and not disorder:
        return passed("All 14 parts required by s26 are present and in order.", **measured)
    parts = []
    if missing:
        parts.append(f"missing: {', '.join(missing)}")
    if disorder:
        parts.append(", ".join(f"{b} comes before {a}" for a, b in disorder[:5]))
    return failed(f"PhD by publications structure (s26) not followed - {'; '.join(parts)}.", **measured)


# ------------------------------------------------------------------ PAG-06


def _appendix_letter_group(letter: str, roman_mode: bool) -> str | None:
    """ "B2" -> "B"; numbers ("3") and Roman numerals ("II") -> None (not alphabetical)."""
    if roman_mode and re.fullmatch(r"[IVX]+", letter):
        return None
    m = re.match(r"^([A-Z]{1,2})\d*$", letter)
    return m.group(1) if m else None


@rule("PAG-06")
def appendix_naming(ctx: Context, spec):
    st = ctx.structure
    appx = [a for a in st.appendices if a.kind == "appendix" and a.letter]
    if not appx:
        bare = [
            a
            for a in st.appendices
            if a.kind == "appendices" and re.fullmatch(r"\s*(appendix|annex(ure)?)\s*[:.]?\s*", a.title or "", re.I)
        ]
        if bare:
            # a single heading "APPENDIX" with no letter (accuracy spot-check, session 06): 25.6.5(d) names them Appendix A, B, ...
            pg = ctx.doc.pages[bare[0].start]
            return failed(
                f"Appendix heading '{bare[0].title.strip()}' on page {pg.label} carries no letter; appendices are named Appendix A, B, C, ...",
                [ev(pg, bare[0].bbox)],
                appendices=[],
            )
        if st.appendices:
            return not_checkable("An appendices section was found but no 'Appendix X' headings could be read.")
        return not_applicable("No appendices detected.")
    pages = ctx.doc.pages
    ids = [a.letter for a in appx]
    problems, evidence = [], []
    roman_mode = any(re.fullmatch(r"[IVX]{2,}", i) for i in ids)
    non_alpha = [a for a in appx if _appendix_letter_group(a.letter, roman_mode) is None]
    if non_alpha:
        problems.append(f"appendices are numbered ({', '.join(a.letter for a in non_alpha[:6])}) instead of lettered A, B, C, ...")
        evidence += [ev(pages[a.start], a.bbox, note=f"Appendix {a.letter}") for a in non_alpha[:30]]
    else:
        groups = []
        for a in appx:
            g = _appendix_letter_group(a.letter, roman_mode)
            if not groups or groups[-1] != g:
                groups.append(g)
        expected = [chr(ord("A") + i) for i in range(len(groups))]
        if groups != expected:
            skipped = sorted(set(expected) - set(groups))
            problems.append(
                f"appendix letters run {', '.join(groups)} (expected {', '.join(expected)}{'; missing ' + ', '.join(skipped) if skipped else ''})"
            )
    # pagination continues from the main text in Arabic numerals
    first = appx[0].start
    anchor = next((p for p in reversed(pages[:first]) if p.number and p.number.kind == "arabic"), None)
    app_pages = [p for p in pages[first:] if not p.is_blank]
    numbered = [p for p in app_pages if p.number]
    breaks = []
    for p in numbered:
        if p.number.kind != "arabic":
            breaks.append((p, "not Arabic"))
        elif anchor is not None and p.number.value != anchor.number.value + (p.index - anchor.index):
            breaks.append((p, f"expected {anchor.number.value + (p.index - anchor.index)}"))
    if not numbered:
        problems.append("appendix pages carry no page numbers")
    elif breaks:
        problems.append(
            f"{len(breaks)} appendix page(s) do not continue the main-text numbering (first: page {breaks[0][0].label}, {breaks[0][1]})"
        )
        evidence += [ev(p, p.number.bbox, note=why) for p, why in breaks[:30]]
    measured = {"appendices": ids, "appendix_pages": len(app_pages), "numbered": len(numbered), "pagination_breaks": len(breaks)}
    unnumbered = len(app_pages) - len(numbered)
    if not problems:
        note = f" ({unnumbered} unnumbered page(s), see PAG-01)" if unnumbered else ""
        return passed(
            f"Appendices {ids[0]}-{ids[-1]} are lettered in order and numbered on from the main text (from page {pages[first].label}){note}.",
            **measured,
        )
    return failed("Appendices: " + "; ".join(problems) + ".", evidence or [ev(pages[first], appx[0].bbox)], **measured)


# ------------------------------------------------------------------ LEN-01


def main_text_words(ctx: Context) -> tuple[int, int, int]:
    st = ctx.structure
    last = st.main_end if st.main_end is not None else len(ctx.doc.pages) - 1
    n = 0
    for p in ctx.doc.pages[st.main_start : last + 1]:
        n += count_words(" ".join(ln.text for ln in p.content_lines))
    return n, st.main_start, last


@rule("LEN-01")
def length(ctx: Context, spec):
    st = ctx.structure
    if ctx.programme is None:
        return not_checkable("Programme type not given; the word range depends on it (choose it when uploading, or --programme).")
    if st.main_start is None:
        return not_checkable("Start of the main text not found.")
    lo, hi = spec.params["ranges"][ctx.programme]
    n, a, b = main_text_words(ctx)
    pages = ctx.doc.pages
    scope = (
        f"main text, pages {pages[a].label}-{pages[b].label}; preliminaries, references and appendices excluded; "
        "tables, captions and footnotes in the main text included"
    )
    measured = {"words": n, "range": [lo, hi], "programme": ctx.programme, "first_page": pages[a].label, "last_page": pages[b].label}
    prog = ctx.programme.replace("_", " ")
    limit = f"limit of {hi:,}" if lo == 0 else f"range of {lo:,}-{hi:,}"
    if lo <= n <= hi:
        return passed(f"About {n:,} words ({scope}); {prog} {limit}.", **measured)
    side = "below" if n < lo else "above"
    return failed(f"About {n:,} words ({scope}), {side} the {prog} {limit}.", **measured)
