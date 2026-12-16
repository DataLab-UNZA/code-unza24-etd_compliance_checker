"""REF: referencing (25.8, Appendix A); session 05."""

from __future__ import annotations

import re

from rapidfuzz import fuzz

from ..extract.references import Citations, RefEntry, fold, parse_citations, parse_entries, style_counts
from .base import Context, Outcome, ev, failed, not_applicable, not_checkable, passed, rule

MIN_CITES = 5


def _data(ctx: Context) -> tuple[list[RefEntry], Citations]:
    if "refs" not in ctx.cache:
        ctx.cache["refs"] = (parse_entries(ctx.doc, ctx.structure), parse_citations(ctx.doc, ctx.structure))
    return ctx.cache["refs"]


def _style(ctx: Context) -> tuple[str | None, dict]:
    """Dominant in-text style: author-date | numeric | footnote, with counts."""
    entries, cit = _data(ctx)
    counts = style_counts(cit)
    measured = {f"{k.replace('-', '_')}_citations": v for k, v in counts.items()}
    measured["reference_entries"] = len(entries)
    measured["numbered_entries"] = sum(e.label is not None for e in entries)
    style, n = counts.most_common(1)[0]
    if n < MIN_CITES:
        return None, measured
    return style, measured


@rule("REF-01")
def referencing_system(ctx: Context, spec):
    entries, _cit = _data(ctx)
    style, measured = _style(ctx)
    if style is None:
        if not entries:
            return not_checkable("No reference list and too few in-text citations found to tell the referencing system.", **measured)
        return failed(
            "Too few in-text citations recognised to tell the referencing system (Harvard author-date is the default, 25.8(a)).", **measured
        )
    measured["style"] = style
    if style == "author-date":
        apa = sum(e.year_in_parens for e in entries)
        fam = "APA-like '(Year).' after the authors" if entries and apa > 0.5 * len(entries) else "Harvard 'Author, Year.'"
        return passed(f"Author-date referencing (Harvard family; list entries mostly {fam}).", **measured)
    name = "numeric (bracketed numbers)" if style == "numeric" else "footnote (notes) referencing"
    return failed(
        f"In-text citations use {name}. Harvard author-date is the default (25.8(a)); another recognised system is acceptable only if agreed with the supervisor (25.8(b)).",
        **measured,
    )


@rule("REF-02")
def referencing_consistent(ctx: Context, spec):
    entries, cit = _data(ctx)
    style, measured = _style(ctx)
    if style is None:
        return not_checkable("Too few citations recognised to judge consistency.", **measured)
    issues: list[str] = []
    counts = style_counts(cit)
    total = sum(counts.values())
    for other, n in counts.items():
        if other != style and n >= MIN_CITES and n >= 0.15 * total:
            issues.append(f"{n} {other} citations alongside {counts[style]} {style} ones")
    if entries:
        numbered = sum(e.label is not None for e in entries)
        if 0 < numbered < len(entries) and min(numbered, len(entries) - numbered) >= max(2, 0.1 * len(entries)):
            issues.append(f"{numbered} of {len(entries)} reference entries are numbered, the rest are not")
        if style == "numeric" and numbered < 0.5 * len(entries):
            issues.append("numeric citations but the reference list is not numbered")
        dated = [e for e in entries if e.year and e.year != "n.d."]
        paren = sum(e.year_in_parens for e in dated)
        minority = min(paren, len(dated) - paren)
        if dated and minority >= 3 and minority >= 0.15 * len(dated):
            issues.append(f"year in brackets after the authors in {paren} entries but not in {len(dated) - paren}")
        # initials with and without full stops ('Alexander, C (2013)' beside 'Best, E. and Khan, J. V. (1993)';
        # held-out-2 7861)
        dotted = undotted = 0
        for e in entries:
            lead = e.text.split("(", 1)[0][:80] if "(" in e.text[:80] else ""
            if not lead:
                continue
            if re.search(r"\b[A-Z]\.", lead):
                dotted += 1
            elif re.search(r",\s*[A-Z](?:[\s,]+[A-Z])*[\s,]*$", lead.rstrip()):
                undotted += 1
        few = min(dotted, undotted)
        if few >= 5 and few >= 0.25 * (dotted + undotted):
            issues.append(f"initials with full stops in {dotted} entries and without in {undotted}")
    if issues:
        return failed("Referencing is not consistent: " + "; ".join(issues) + ".", **measured)
    return passed(f"One referencing method ({style}) used consistently.", **measured)


def _match(c_surname: str, c_year: str, e: RefEntry) -> bool:
    if not e.year:
        return False
    cy, ey = c_year.replace(" ", ""), e.year
    if cy[:4] != ey[:4] and not (cy.startswith("n.d") and ey.startswith("n.d")):
        return False
    if len(cy) > 4 and len(ey) > 4 and cy[4:] != ey[4:]:
        return False
    a, b = fold(c_surname), fold(e.surname)
    if a and b and (a == b or fuzz.ratio(a, b) >= 85):
        return True
    # organisation authors: "(WHO, 2019)" -> "World Health Organization (WHO) ..."; "(Ministry of Health, 2020)"
    head = e.text[:120]
    return bool(a) and len(a) >= 2 and (c_surname in head or a in fold(head)[: len(a) + 40])


@rule("REF-03")
def referencing_complete(ctx: Context, spec):
    entries, cit = _data(ctx)
    style, measured = _style(ctx)
    if not entries:
        return not_checkable("No reference list found.", **measured)
    if style is None:
        return not_checkable("Too few in-text citations recognised.", **measured)
    pages = {e.page for e in entries}
    first_page = ctx.doc.pages[min(pages)]
    if style == "numeric":
        cited = {n for n, _p in cit.numeric}
        labels = {e.label for e in entries if e.label is not None}
        if not labels:
            return not_checkable("Numeric citations, but the reference list is not numbered.", **measured)
        missing = sorted(n for n in cited if n not in labels)
        uncited = sorted(n for n in labels if n not in cited)
        measured.update(cited_numbers=len(cited), missing_entries=len(missing), uncited_entries=len(uncited))
        if not missing and not uncited:
            return passed(f"All {len(labels)} numbered entries are cited and every citation has an entry.", **measured)
        parts = []
        if missing:
            parts.append(f"{len(missing)} cited number(s) with no entry ({', '.join(map(str, missing[:8]))})")
        if uncited:
            parts.append(f"{len(uncited)} entr{'y' if len(uncited) == 1 else 'ies'} never cited ([{'], ['.join(map(str, uncited[:8]))}])")
        return failed("Referencing is incomplete: " + "; ".join(parts) + ".", [ev(first_page)], **measured)
    if style == "footnote":
        return not_checkable("Footnote referencing: citation-to-entry matching is not implemented for notes.", **measured)
    keys = {(c.surname, c.year) for c in cit.author_date}
    unmatched = sorted(k for k in keys if not any(_match(k[0], k[1], e) for e in entries))
    dated = [e for e in entries if e.year]
    uncited = [e for e in dated if not any(_match(s, y, e) for s, y in keys)]
    measured.update(distinct_citations=len(keys), missing_entries=len(unmatched), uncited_entries=len(uncited))
    if not unmatched and not uncited:
        return passed(f"All {len(keys)} distinct citations have entries and all {len(dated)} dated entries are cited.", **measured)
    parts = []
    if unmatched:
        parts.append(f"{len(unmatched)} cited source(s) not in the list (e.g. {'; '.join(f'{s} {y}' for s, y in unmatched[:6])})")
    if uncited:
        parts.append(
            f"{len(uncited)} entr{'y' if len(uncited) == 1 else 'ies'} not cited in the text (e.g. {'; '.join(f'{e.surname} {e.year}' for e in uncited[:6])})"
        )
    evidence = [ev(ctx.doc.pages[e.page], e.bbox, e.text[:80]) for e in uncited[:10]]
    return failed("Referencing is incomplete: " + "; ".join(parts) + ".", evidence or [ev(first_page)], **measured)


@rule("REF-04")
def alphabetical(ctx: Context, spec) -> Outcome:
    entries, _cit = _data(ctx)
    style, measured = _style(ctx)
    if not entries:
        return not_checkable("No reference list found.", **measured)
    if style in ("numeric", "footnote"):
        return not_applicable(f"{style.capitalize()} referencing: the list follows citation order, not the alphabet.")
    keyed = [(fold(e.surname), e) for e in entries if fold(e.surname)]
    out_of_order = [(a, b) for (ka, a), (kb, b) in zip(keyed, keyed[1:], strict=False) if kb < ka]
    measured.update(entries=len(keyed), out_of_order=len(out_of_order))
    if not out_of_order:
        return passed(f"Reference list ({len(keyed)} entries) is in alphabetical order of first author.", **measured)
    examples = "; ".join(f"'{b.surname}' after '{a.surname}'" for a, b in out_of_order[:5])
    evidence = [ev(ctx.doc.pages[b.page], b.bbox, f"{b.surname} after {a.surname}") for a, b in out_of_order[:10]]
    return failed(
        f"{len(out_of_order)} entr{'y is' if len(out_of_order) == 1 else 'ies are'} out of alphabetical order ({examples}).",
        evidence,
        **measured,
    )
