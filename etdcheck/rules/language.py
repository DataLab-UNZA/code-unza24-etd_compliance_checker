"""LNG: British English, units, numbers and quotation marks (25.4, 25.5(a), (e), (g)); session 05.

Text checked: the abstract and the main text (preliminaries, references and appendices excluded:
25.4 exempts sources and quotations). Quoted passages inside quotation marks are removed before the
spelling count.
"""

from __future__ import annotations

import re
from collections import Counter

from ..extract.frontmatter import page_rows
from ..extract.references import page_text
from .base import Context, ev, failed, not_checkable, passed, rule

# US-only spellings (British form in brackets in the message). -ize/-ization is NOT counted by default:
# Oxford British spelling uses it too; set params.count_ize to count it.
_US = {
    "color": "colour", "behavior": "behaviour", "favor": "favour", "honor": "honour", "labor": "labour",
    "neighbor": "neighbour", "rumor": "rumour", "humor": "humour", "vigor": "vigour", "endeavor": "endeavour",
    "harbor": "harbour", "odor": "odour", "savor": "savour", "flavor": "flavour", "armor": "armour",
    "center": "centre", "fiber": "fibre", "liter": "litre", "theater": "theatre", "caliber": "calibre",
    "meager": "meagre", "somber": "sombre", "defense": "defence", "offense": "offence", "pretense": "pretence",
    "analyze": "analyse", "paralyze": "paralyse", "catalyze": "catalyse", "catalog": "catalogue", "analog": "analogue",
    "fulfillment": "fulfilment", "enrollment": "enrolment",
    "skillful": "skilful", "willful": "wilful", "installment": "instalment", "aging": "ageing",
    "mold": "mould", "plow": "plough", "artifact": "artefact", "aluminum": "aluminium", "maneuver": "manoeuvre",
    "traveled": "travelled", "traveling": "travelling", "traveler": "traveller", "modeled": "modelled",
    "modeling": "modelling", "labeled": "labelled", "labeling": "labelling", "canceled": "cancelled",
    "signaled": "signalled", "fueled": "fuelled", "counseling": "counselling", "counselor": "counsellor",
    "leveled": "levelled", "totaled": "totalled", "jewelry": "jewellery", "tumor": "tumour", "anemia": "anaemia",
    "diarrhea": "diarrhoea", "hemorrhage": "haemorrhage", "pediatric": "paediatric", "orthopedic": "orthopaedic",
    "leukemia": "leukaemia", "esophagus": "oesophagus", "edema": "oedema", "anesthesia": "anaesthesia",
    "hemoglobin": "haemoglobin", "gynecology": "gynaecology", "estrogen": "oestrogen",
    "neighborhood": "neighbourhood", "analyzing": "analysing", "fulfills": "fulfils", "enrolls": "enrols",
}  # fmt: skip
_SUFFIX = r"(?:s|d|ed|ing|al|ally|able|ably|ful|ist|ists|er|ers|ite|ites|ization|izations)?"
_US_RE = re.compile(r"\b(" + "|".join(sorted(_US, key=len, reverse=True)) + r")" + _SUFFIX + r"\b", re.IGNORECASE)
_US_FALSE = {"literal", "literals", "literally", "literalist", "literalism", "literalness"}  # "liter" + "al" (held-out 8116)
_IZE_RE = re.compile(r"\b[a-z]{3,}(?:iz(?:e|es|ed|ing|ation|ations))\b", re.IGNORECASE)
_IZE_EXEMPT = {
    "size",
    "sizes",
    "sized",
    "sizing",
    "seize",
    "seized",
    "seizes",
    "seizing",
    "prize",
    "prizes",
    "capsize",
    "baize",
    "maize",
    "citizen",
}
_QUOTED_RE = re.compile(r"[“\"][^”\"]{0,400}[”\"]|‘[^’]{0,400}’")

_UNITS_RE = re.compile(
    r"\b\d(?:[\d,.]*\d)?\s*(?:-\s*)?(miles?|mi\b|feet|foot|ft\b|inch(?:es)?|yards?|yd\b|lbs?\b|pounds\b|ounces?|oz\b|gallons?|gal\b|"
    r"acres?|°\s?F\b|fahrenheit|mph\b|psi\b|bushels?|quarts?|pints?|fl\.?\s?oz)",
    re.IGNORECASE,
)
_UNIT_ABBR = {"mi", "ft", "yd", "lb", "lbs", "oz", "gal", "mph", "psi"}
_WORDS = (
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
)
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety hundred thousand".split()
_BOTH_RE = re.compile(
    r"\b((?:" + "|".join(_WORDS + _TENS) + r")(?:[- ](?:" + "|".join(_WORDS) + r"))?)\s*\(\s*\d[\d,]*\s*\)", re.IGNORECASE
)
# a digit 1-10 standing alone in running text (not part of a number, date, section, citation or unit)
_SMALL_RE = re.compile(
    r"(?<![\w.,/()\[\]:-])(10|[1-9])(?![\w.,/%:)\]°-])(?!\s*(?:%|percent|per\b|cm|mm|km|m\b|kg|g\b|ml|l\b|h\b|hrs?|min|s\b|years?|months?|weeks?|days?|hours?|minutes?|°))"
)
_SMALL_BEFORE = re.compile(
    r"(?:table|figure|fig\.|chapter|section|page|pp?\.|equation|eq\.|appendix|item|question|step|phase|stage|level|grade|model|"
    r"hypothesis|objective|paper|no\.|number|version|v|class|group|wave|round|part|rq|h|q|ho|ha|step|article|act|cap\.?|"
    r"article|clause|paragraph|line|rule|scale|likert|point|of|and|to|between|from|vs\.?|or|=|<|>|±|\+)\s*$",
    re.IGNORECASE,
)
_SPELLED_SMALL_RE = re.compile(r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\b", re.IGNORECASE)


def _british(word: str) -> str:
    stem = max((k for k in _US if word.startswith(k)), key=len, default="")
    if not stem:
        return "British form"
    rest = word[len(stem) :]
    brit = _US[stem]
    if rest.startswith(("ed", "ing", "er")) and (stem.endswith(("ize", "yze")) or brit.endswith(("tre", "bre"))):
        brit = brit[:-1]  # analyse + d; centre + ed -> centred, fibre + ed -> fibred
    return brit + rest


def _running_rows(ctx: Context) -> list[tuple[int, str]]:
    """Paragraph-like rows only (no headings, table rows or displayed equations), per page."""
    if "lng_rows" in ctx.cache:
        return ctx.cache["lng_rows"]
    out = []
    for pi in _pages(ctx):
        rows = page_rows(ctx.doc.pages[pi])
        if not rows:
            continue
        width = max(r.bbox[2] - r.bbox[0] for r in rows)
        keep = []
        for r in rows:
            words = re.findall(r"[A-Za-z]{3,}", r.text)
            nums = re.findall(r"\d+(?:[.,]\d+)?", r.text)
            if r.bbox[2] - r.bbox[0] >= 0.55 * width and len(words) >= 6 and len(words) >= 1.5 * len(nums) and not _MATH_RE.search(r.text):
                keep.append(r.text)
        out.append((pi, re.sub(r"(\w)- (?=[a-z])", r"\1", " ".join(keep))))
    ctx.cache["lng_rows"] = out
    return out


_MATH_RE = re.compile(r"[=∈≤≥±◦∑∫→×√∞≈≠∀∃∂∇]|\b[a-z]\s*[<>]\s*\w")


def _pages(ctx: Context) -> list[int]:
    st = ctx.structure
    out = list(dict.fromkeys(st.abstract_pages))
    if st.main_start is not None:
        end = st.main_end if st.main_end is not None else len(ctx.doc.pages) - 1
        out += list(range(st.main_start, end + 1))
    return out


def _texts(ctx: Context) -> list[tuple[int, str]]:
    if "lng_texts" not in ctx.cache:
        ctx.cache["lng_texts"] = [(pi, page_text(ctx.doc, pi)) for pi in _pages(ctx)]
    return ctx.cache["lng_texts"]


def _examples(c: Counter, n: int = 6) -> str:
    return ", ".join(f"{w} ({k})" for w, k in c.most_common(n))


_ENGLISH_COMMON = frozenset(
    "the of and to in a is that for are was with as by on be this were from or which at an not have it their these has been".split()
)


@rule("LNG-01")
def british_english(ctx: Context, spec):
    texts = _texts(ctx)
    if not texts:
        return not_checkable("Main text not found.")
    if spec.params.get("variety") == "any":  # 2015 26.5.1: English, no variety prescribed
        sample = " ".join(t for _, t in texts[:40]).lower().split()
        share = sum(w in _ENGLISH_COMMON for w in sample) / max(len(sample), 1)
        measured = {"common_english_share": round(share, 3), "words_sampled": len(sample)}
        if share >= 0.15:
            return passed("Written in English (no particular spelling variety is required by 26.5.1).", **measured)
        return failed(
            "The main text does not read as English; 26.5.1 requires English unless the Board approved another language.", **measured
        )
    hits: Counter = Counter()
    ize: Counter = Counter()
    words = 0
    pages: dict[str, int] = {}
    for pi, t in texts:
        t = _QUOTED_RE.sub(" ", t)
        words += len(t.split())
        for m in _US_RE.finditer(t):
            w = m.group(0).lower()
            if w in _US_FALSE:
                continue
            hits[w] += 1
            pages.setdefault(w, pi)
        for m in _IZE_RE.finditer(t):
            w = m.group(0).lower()
            if w not in _IZE_EXEMPT:
                ize[w] += 1
    count_ize = spec.params.get("count_ize", False)
    n = sum(hits.values()) + (sum(ize.values()) if count_ize else 0)
    rate = 1000 * n / max(words, 1)
    measured = {
        "us_spellings": sum(hits.values()),
        "distinct": len(hits),
        "per_1000_words": round(rate, 2),
        "ize_forms": sum(ize.values()),
        "words": words,
    }
    ize_note = (
        f" '-ize' forms ({sum(ize.values())}, e.g. {', '.join(list(ize)[:3])}) are accepted as Oxford British spelling." if ize else ""
    )
    max_rate = spec.params.get("max_per_1000", 0.5)
    if n >= spec.params.get("min_count", 5) and rate > max_rate:
        evidence = [ev(ctx.doc.pages[pages[w]], note=w) for w, _ in hits.most_common(5)]
        brit = "; ".join(f"{w} -> {_british(w)}" for w, _ in hits.most_common(3))
        return failed(
            f"{n} US spellings ({rate:.1f} per 1,000 words): {_examples(hits)}. British forms: {brit}.{ize_note}", evidence, **measured
        )
    return passed(f"British spelling: {n} US-only spelling(s) in {words:,} words.{ize_note}", **measured)


@rule("LNG-02")
def si_units(ctx: Context, spec):
    texts = _texts(ctx)
    if not texts:
        return not_checkable("Main text not found.")
    # abbreviations are lower case ("5 mi", "6 ft"); "MI" is an acronym (held-out 5880: motivation inherited)
    hits: list[tuple[int, str]] = [
        (pi, m.group(0))
        for pi, t in texts
        for m in _UNITS_RE.finditer(t)
        if not (m.group(1).lower() in _UNIT_ABBR and m.group(1) != m.group(1).lower())
    ]
    measured = {"non_si": len(hits)}
    if not hits:
        return passed("No imperial (non-SI) units found in the text.", **measured)
    ex = "; ".join(h for _p, h in hits[:6])
    return failed(
        f"{len(hits)} non-SI measurement(s) (e.g. {ex}); use metric/SI units unless the context requires otherwise (information).",
        [ev(ctx.doc.pages[p], note=h) for p, h in hits[:10]],
        **measured,
    )


@rule("LNG-05")
def words_and_figures(ctx: Context, spec):
    texts = _texts(ctx)
    if not texts:
        return not_checkable("Main text not found.")
    hits = [(pi, m.group(0)) for pi, t in texts for m in _BOTH_RE.finditer(t)]
    measured = {"occurrences": len(hits)}
    if not hits:
        return passed("Numbers are not written in both words and figures together.", **measured)
    ex = "; ".join(f"'{h}'" for _p, h in hits[:5])
    return failed(
        f"{len(hits)} number(s) written in words and figures together (e.g. {ex}); write one or the other (25.5(e)).",
        [ev(ctx.doc.pages[p], note=h) for p, h in hits[:10]],
        **measured,
    )


@rule("LNG-06")
def small_numbers(ctx: Context, spec):
    texts = _running_rows(ctx)
    if not texts:
        return not_checkable("Main text not found.")
    digits: list[tuple[int, str]] = []
    spelled = 0
    for pi, t in texts:
        t2 = _QUOTED_RE.sub(" ", t)
        spelled += len(_SPELLED_SMALL_RE.findall(t2))
        for m in _SMALL_RE.finditer(t2):
            before = t2[max(0, m.start() - 14) : m.start()]
            if _SMALL_BEFORE.search(before):
                continue
            after = t2[m.end() : m.end() + 3]
            if re.match(r"\s*[A-Z]{1,3}\b|\s*\(", after):
                continue
            digits.append((pi, t2[max(0, m.start() - 25) : m.end() + 20].strip()))
    measured = {"digits_up_to_ten": len(digits), "spelled_up_to_ten": spelled}
    if len(digits) < 5 or len(digits) <= spelled:
        return passed(f"Numbers up to ten mostly spelled out ({spelled} in words, {len(digits)} as figures).", **measured)
    ex = "; ".join(f"'...{s}...'" for _p, s in digits[:3])
    return failed(
        f"{len(digits)} numbers up to ten written as figures in running text, against {spelled} in words (e.g. {ex}); in general spell out numbers up to ten (25.5(e), advisory).",
        [ev(ctx.doc.pages[p], note=s) for p, s in digits[:10]],
        **measured,
    )


# quotation pairs, curly or straight ("students' views" apostrophes are not openings: an opening mark follows a space)
_PAIR_S = re.compile(r"(?:‘|(?<![\w’'])')(?=\S)([^‘’'\n]{2,300}?)(?:’|')(?![A-Za-z])")
_PAIR_D = re.compile(r"(?:“|(?<![\w\"])\")(?=\S)([^“”\"\n]{2,300}?)(?:”|\")")


@rule("LNG-08")
def quotation_marks(ctx: Context, spec):
    texts = _texts(ctx)
    if not texts:
        return not_checkable("Main text not found.")
    dbl = sgl = out = inside = dbl_outer = 0
    first_dbl = first_out = None
    for pi, t in texts:
        singles = [m.span() for m in _PAIR_S.finditer(t)]
        for rx, is_double in ((_PAIR_D, True), (_PAIR_S, False)):
            for m in rx.finditer(t):
                if is_double:
                    dbl += 1
                    if not any(a < m.start() and m.end() <= b for a, b in singles):  # not nested inside single marks
                        dbl_outer += 1
                        first_dbl = pi if first_dbl is None else first_dbl
                else:
                    sgl += 1
                if m.group(1).rstrip().endswith((".", "?", "!")):
                    inside += 1
                elif t[m.end() : m.end() + 1] == "." and t[m.end() : m.end() + 3] != "...":
                    out += 1  # closing mark, then the full stop ("... (Banda, 2021)." is the citation case: not counted)
                    first_out = pi if first_out is None else first_out
    measured = {
        "double_quotes": dbl,
        "double_outer": dbl_outer,
        "single_quotes": sgl,
        "full_stop_outside": out,
        "full_stop_inside": inside,
    }
    problems, evidence = [], []
    # any outer double marks are flagged, not only a double-mark majority (decision December 11, 2026); 3 or more,
    # so that a stray straight quote or an apostrophe pair does not decide the result
    if dbl_outer >= 3:
        problems.append(f"double quotation marks used as the outer marks {dbl_outer} times ({sgl} single pairs)")
        evidence.append(ev(ctx.doc.pages[first_dbl], note="double quotation marks"))
    if out >= 3 and out > inside:
        problems.append(f"full stop placed after the closing quotation mark {out} times (inside {inside})")
        evidence.append(ev(ctx.doc.pages[first_out], note="full stop outside"))
    if problems:
        return failed(
            "Quotation style: "
            + "; ".join(problems)
            + ". Exterior marks are single, interior double, with the full stop inside the final mark except when a citation follows (25.5(g)).",
            evidence,
            **measured,
        )
    if dbl + sgl == 0:
        return passed("No quotations found in the text.", **measured)
    nested = f", {dbl} double inside them" if dbl else ""
    return passed(f"Quotations use single outer marks ({sgl} single{nested}).", **measured)
