"""DEC-03 and LNG-04: rules that need a reading of the text (session 10; SRS FR-47, SDD D21).

Each has a rule-based first pass that always runs (the deployed tool), and an optional LLM second
opinion when the caller passes a client (``Context.llm``; CLI ``--llm``). Without the LLM the
findings are framed as things to look at, since only a reader can be sure.
"""

from __future__ import annotations

import re
from collections import Counter

from .base import Context, ev, failed, not_applicable, not_checkable, passed, rule
from .frontmatter import _declaration
from .language import _pages

# ------------------------------------------------------------------ DEC-03

_PUB_RE = re.compile(
    # 'has published' (active: 'the ministry has published a document', held-out-2 8806) is not a signal; 'has been published' is
    r"\b(?:(?:has|have|had)\s+been|was|were)\s+(?:published|accepted\s+for\s+publication|submitted\s+for\s+publication|"
    r"submitted\s+to\s+(?:the\s+)?(?:journal|conference))\b|\blist\s+of\s+(?:publications|papers)\b|"
    r"\bpublications?\s+(?:arising|from\s+this\s+(?:thesis|dissertation|study|research))\b",
    re.IGNORECASE,
)
_DECL_PUB_RE = re.compile(r"\b(publish\w*|papers?|articles?|journals?|manuscripts?|conference)\b", re.IGNORECASE)


def _publication_signals(ctx: Context, limit: int = 6) -> list[tuple[int, str]]:
    """Places where the thesis says some of its content was published or submitted (not in the reference list)."""
    st = ctx.structure
    if st.prelim("list_of_papers") is not None:
        sec = st.prelim("list_of_papers")
        return [(sec.start, "list of papers")]
    end = st.main_end if st.main_end is not None else len(ctx.doc.pages) - 1
    out = []
    for p in ctx.doc.pages[: end + 1]:
        for line in p.content_lines:
            m = _PUB_RE.search(line.text)
            if m and not re.search(r"\(\s*\d{4}\s*\)|et al", line.text):  # a citation of someone else's work is not a signal
                out.append((p.index, line.text.strip()[:160]))
                break
        if len(out) >= limit:
            break
    return out


@rule("DEC-03")
def declaration_mentions_published_work(ctx: Context, spec):
    signals = _publication_signals(ctx)
    if not signals:
        return not_applicable("No sign that published or submitted work is incorporated, so the declaration need not mention it.")
    got = _declaration(ctx)
    if got is None:
        return not_checkable("Declaration not found (see DEC-01).")
    sec, text, pages, _ = got
    mentions = bool(_DECL_PUB_RE.search(text))
    where = "; ".join(f"page {ctx.doc.pages[i].label}: '{t[:80]}'" for i, t in signals[:2])
    measured = {"signals": len(signals), "declaration_mentions": mentions, "method": "rules"}
    if ctx.llm is not None:
        ans = ctx.llm.ask_json(
            "You check PhD and Master's theses against university regulations. Answer only with JSON.",
            "Regulation: if published work or material from the candidate's other work has been incorporated, the declaration "
            "must indicate this.\n\nPassages from the thesis that may indicate incorporated published work:\n"
            + "\n".join(f"- {t}" for _, t in signals)
            + f"\n\nDeclaration text:\n{text[:3000]}\n\n"
            'Reply {"incorporates_published_work": true|false, "declaration_indicates_it": true|false, "reason": "<one sentence>"}',
        )
        measured.update(method="llm", model=ctx.llm.model, llm_answer=ans)
        if ans.get("incorporates_published_work") is False:
            return not_applicable(f"Model reading: no published work is incorporated ({ans.get('reason', '')}).")
        mentions = bool(ans.get("declaration_indicates_it"))
    if mentions:
        return passed(f"The thesis refers to published or submitted work ({where}) and the declaration mentions it.", **measured)
    return failed(
        f"The thesis refers to published or submitted work ({where}), but the declaration on page {pages[0].label} does not say so; "
        "25.1(c) asks the declaration to indicate incorporated published work.",
        [ev(pages[0]), *[ev(ctx.doc.pages[i], note="published work") for i, _ in signals[:3]]],
        **measured,
    )


# ------------------------------------------------------------------ LNG-04

# Latin and other loan phrases that style guides usually set in italics (et al., i.e., e.g., etc., via and versus are
# normally roman and are not listed).
_LOAN_PHRASES = [
    "per se", "ad hoc", "a priori", "a posteriori", "vice versa", "in situ", "in vivo", "in vitro", "inter alia",
    "status quo", "de facto", "de jure", "bona fide", "par excellence", "sine qua non", "mutatis mutandis", "prima facie",
    "raison d'être", "laissez-faire", "laissez faire", "de novo", "ex post", "ex ante", "ceteris paribus", "modus operandi",
]  # fmt: skip
_PREFIXES = frozenset("multi socio spatio meso ethno inter intra micro macro pre post non anti semi bio geo agro hydro".split())
_ROMAN_RE = re.compile(r"^[ivxlcdm]+$")
_LOAN_WORDS = frozenset(w for p in _LOAN_PHRASES for w in p.split() if len(w) > 3)
_LOAN_RE = re.compile(r"\b(" + "|".join(re.escape(p) for p in _LOAN_PHRASES) + r")\b", re.IGNORECASE)
_WORD_RE = re.compile(r"[A-Za-z][a-z]{3,}")
_SPELL = None
# Shape of a word in Zambian Bantu orthography: syllables of consonant(s) + vowel, ending in a vowel, no q/x and c only
# in "ch" (Bemba, Nyanja, Tonga, Lozi, ...). Technical English terms rarely fit it (vancomycin, streamflow, symplectic).
_BANTU_RE = re.compile(r"^(?:(?:ch|[bdfghjklmnprstvwyz]){0,3}[aeiou])+$")
_BRITISH = [
    (r"is(ation|e|ed|es|ing|er|ers)", r"iz\1"),
    (r"ys(e|ed|es|ing)$", r"yz\1"),
    (r"our", "or"),
    (r"tre(s)?$", r"ter\1"),
    (r"bre(s)?$", r"ber\1"),
    (r"ogue(s)?$", r"og\1"),
    (r"ence$", r"ense"),
    (r"lled$", r"led"),
    (r"lling$", r"ling"),
]


_ENGLISH_ENDINGS = re.compile(r"(ive|ate|ble|ise|ize|ure|ple|ine|ide|ase|ome|ose|ene|ane|one|ite|ure|ute|ude|age|ance|ence|ia|ae)$")


def _bantu_like(w: str) -> bool:
    """Bantu-shaped and without English endings or consonant+r/l clusters (tr, pl, gr: rare in Zambian languages)."""
    return bool(_BANTU_RE.match(w)) and not _ENGLISH_ENDINGS.search(w) and not re.search(r"[bcdfgkptv][rl]", w)


# English technical words the word list lacks and that happen to be Bantu-shaped (session 12 accuracy evaluation).
_TECHNICAL = frozenset("malware serotype serotypes pathotype pathotypes genotype phenotype metadata".split())


def _run_together(freq, w: str, parts: int) -> bool:
    """``w`` is 2-``parts`` common English words written without spaces."""
    if freq[w] > 50000 and len(w) >= 2:
        return True
    if parts == 1:
        return False
    return any(freq[w[:i]] > 50000 and _run_together(freq, w[i:], parts - 1) for i in range(2, len(w) - 1))


def _english_like(spell, w: str) -> bool:
    """A technical compound ("metadata", "foodborne", "landuse"), a known term or a one-letter slip ("showe")."""
    if w in _TECHNICAL or w.endswith("borne"):
        return True
    freq = spell.word_frequency
    for i in range(2, len(w) - 1):  # two common English words ("meta" + "data", "land" + "use"; "ofthe", a missing space)
        a, b = w[:i], w[i:]
        if freq[a] > 20000 and freq[b] > 20000 and min(len(a), len(b)) >= 3:
            return True
        if freq[a] > 2_000_000 and freq[b] > 2_000_000:
            return True
    if len(w) >= 9 and _run_together(freq, w, 3):  # "beofferedto": missing spaces (held-out 8550)
        return True
    pre = next((x for x in _PREFIXES if w.startswith(x) and len(w) - len(x) >= 3), None)
    if pre and freq[w[len(pre) :]] > 20000:  # "nonlife", "postharvest"
        return True
    if len(w) >= 5:
        near = spell.edit_distance_1(w) if hasattr(spell, "edit_distance_1") else set()
        if any(c[:3] == w[:3] and (c in spell.word_frequency) and spell.word_frequency[c] > 50000 for c in near):
            return True
    return False


def _known(spell, w: str) -> bool:
    if w in spell.word_frequency or spell.known([w]):
        return True
    for pat, rep in _BRITISH:  # British spellings are English too (the word list is American)
        alt = re.sub(pat, rep, w)
        if alt != w and (alt in spell.word_frequency or spell.known([alt])):
            return True
    return False


def _english():
    global _SPELL
    if _SPELL is None:
        from spellchecker import SpellChecker

        _SPELL = SpellChecker(language="en")
    return _SPELL


def _candidates(ctx: Context) -> tuple[Counter, Counter, dict[str, int], dict[str, str], int]:
    """Roman-type words in running text that may be non-English.

    Returns (strong, broad, ...): ``strong`` are loan phrases, words italicised elsewhere in the thesis, and unknown words
    shaped like Bantu-language words (the rule-based pass reports these); ``broad`` are all unknown words, which only
    the optional LLM reads (technical terms dominate them).
    """
    spell = _english()
    roman: Counter = Counter()
    first_page: dict[str, int] = {}
    context: dict[str, str] = {}
    italic_somewhere: Counter = Counter()
    capitalised: Counter = Counter()
    name_endings: set[str] = set()
    words_seen = 0
    for pi in _pages(ctx):
        prev_end = ""
        for line in ctx.doc.pages[pi].content_lines:
            for tok in re.findall(r"[A-Z][A-Za-z'’‟‛ʼ]{4,}", line.text):
                tok = re.sub(r"['’‟‛ʼ]", "", tok).lower()
                name_endings.update(tok[i:] for i in range(1, len(tok) - 3))
            hyphen_cont, prev_end = prev_end.endswith("-"), line.text.rstrip()
            if len(line.text.split()) < 6:  # headings, table cells, captions
                continue
            first_word = True
            for span in line.spans:
                if span.italic:
                    italic_somewhere.update(w.lower() for w in _WORD_RE.findall(span.text))
                    first_word = False
                    continue
                for m in _LOAN_RE.finditer(span.text):
                    w = m.group(1).lower()
                    roman[w] += 1
                    first_page.setdefault(w, pi)
                    context.setdefault(w, line.text[:140])
                for m in _WORD_RE.finditer(span.text):
                    w = m.group(0)
                    words_seen += 1
                    at_start = first_word and not span.text[: m.start()].strip()
                    first_word = False
                    before = span.text[m.start() - 1 : m.start()] if m.start() else ""
                    after = span.text[m.end() : m.end() + 1]
                    if before.isalpha() or after.isalpha():
                        continue  # part of a word with non-ASCII letters: "Kırmusaoğlu", "Páramo"
                    if after == "-" or before in "'’‟‛ʼ`-" and before or w.lower() in _LOAN_WORDS:
                        continue  # "multi-", "socio-"; "Hang'ombe", "Ng‟umbo" (part of a name); "in vitro"
                    if at_start and hyphen_cont:
                        continue  # "Itezhi-" + "tezhi" across a line break
                    if w.lower() in _PREFIXES or _ROMAN_RE.match(w.lower()):
                        continue
                    if w[0].isupper():
                        capitalised[w.lower()] += 1  # names of people, places, languages are not italicised
                        continue
                    low = w.lower()
                    if _known(spell, low):
                        continue
                    roman[low] += 1
                    first_page.setdefault(low, pi)
                    context.setdefault(low, line.text[:140])
    for w in list(roman):
        if " " not in w and capitalised[w] > roman[w]:  # mostly written as a name
            del roman[w]
        elif " " not in w and w in name_endings:  # the end of a name ("Itezhi-tezhi", "Ngumbo"): a fragment
            del roman[w]
        elif italic_somewhere[w] >= 2 * roman[w] and italic_somewhere[w] >= 2:
            del roman[w]  # set in italics nearly everywhere ("chitenge"): an occasional slip is not reported
    strong = Counter({w: n for w, n in roman.items() if " " in w or (_bantu_like(w) and not _english_like(spell, w))})
    broad = Counter({w: n for w, n in roman.items() if n >= 2 or w in strong})
    return strong, broad, first_page, context, words_seen


@rule("LNG-04")
def non_english_italic(ctx: Context, spec):
    if not _pages(ctx):
        return not_checkable("Main text not found.")
    strong, broad, first, context, seen = _candidates(ctx)
    measured = {"candidates": len(strong), "unknown_words": len(broad), "words_seen": seen, "method": "rules"}
    cands = strong
    words = [w for w, _ in strong.most_common(60)]
    if broad and ctx.llm is not None:
        cands = broad
        words = list(dict.fromkeys([w for w, _ in strong.most_common(30)] + [w for w, _ in broad.most_common(60)]))[:80]
        listing = "\n".join(f'- {w}: "{context[w]}"' for w in words)
        ans = ctx.llm.ask_json(
            "You help check theses written in English at a Zambian university. Answer only with JSON.",
            "Which of these words or phrases, as used in the quoted line, are NOT English (for example Bemba, Nyanja, Tonga or "
            "Lozi words, or Latin or French phrases)? Ignore technical terms, names of chemicals, software, species, misspellings "
            "and abbreviations.\n" + listing + '\n\nReply {"non_english": ["word", ...]}',
        )
        chosen = {str(w).lower() for w in ans.get("non_english", [])}
        words = [w for w in words if w in chosen]
        measured.update(method="llm", model=ctx.llm.model, llm_answer=ans)
    measured["flagged"] = words[:30]
    if not words:
        return passed("No non-English words or phrases found in roman type in the running text.", **measured)
    shown = ", ".join(f"{w} (page {ctx.doc.pages[first[w]].label}, {cands[w]}x)" for w in words[:8])
    more = f" and {len(words) - 8} more" if len(words) > 8 else ""
    lead = (
        "Non-English words or phrases not in italics or underlined"
        if ctx.llm is not None
        else "Possibly non-English words or phrases not in italics or underlined (not in the English word list; please check each)"
    )
    return failed(
        f"{lead}: {shown}{more}. Italicise or underline those that are not English (25.5(d)).",
        [ev(ctx.doc.pages[first[w]], note=w) for w in words[:10]],
        **measured,
    )
