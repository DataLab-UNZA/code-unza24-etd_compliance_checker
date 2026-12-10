"""Engine-free measurements of the harder rules for one held-out thesis (session 14). pdfplumber only; no etdcheck import.

    python analysis/heldout/indep_deep.py thesis.pdf --abstract 5 --main 17-189 --refs 190-210 --toc 8-12 --title 1

Pages are PDF page numbers (1-based), found by reading the thesis. Prints title-page blocks, abstract measures, main-text
word count, TOC/list page checks, reference-list order and citation/entry matching, numbers, Latin phrases and
non-English candidates in roman type.
"""

from __future__ import annotations

import argparse
import collections
import re
import statistics

import pdfplumber

MM = 25.4 / 72
LATIN = r"\b(et al|per se|ad hoc|vice versa|inter alia|status quo|a priori|bona fide|de facto|de jure|vis-à-vis|vis-a-vis|ipso facto|prima facie|in situ|ex post|ex ante|sine qua non|modus operandi|i\.e|e\.g|etc|viz|ibid|sic|cf|via)\b"


def rng(s: str) -> list[int]:
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


def lines_of(p):
    return [l for l in p.extract_text_lines() if l["text"].strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--title", type=int, default=1)
    ap.add_argument("--abstract", default="")
    ap.add_argument("--main", required=True)
    ap.add_argument("--refs", required=True)
    ap.add_argument("--toc", default="")
    a = ap.parse_args()
    pdf = pdfplumber.open(a.pdf)
    P = pdf.pages
    # printed page number -> pdf page
    printed = {}
    for i, p in enumerate(P):
        H = p.height
        for w in p.extract_words():
            if re.fullmatch(r"[ivxlcdm]+|\d{1,3}", w["text"], re.I) and (w["top"] > H * 0.86 or w["bottom"] < H * 0.1):
                printed.setdefault(w["text"].lower(), i + 1)

    # title page
    p = P[a.title - 1]
    ls = lines_of(p)
    print("TITLE PAGE (top cm, centre offset mm, text):")
    for l in ls:
        print(f"  {l['top'] * MM / 10:5.1f} {((l['x0'] + l['x1']) / 2 - p.width / 2) * MM:+6.1f} {l['text'][:80]}")

    # abstract
    if a.abstract:
        words, pitches, paras, sizes = 0, [], 1, []
        for n in rng(a.abstract):
            ls = [l for l in lines_of(P[n - 1]) if not re.fullmatch(r"\s*([ivxlcdm]+|\d+)\s*", l["text"], re.I)]
            body = [l for l in ls if not re.fullmatch(r"\s*ABSTRACT\s*", l["text"], re.I)]
            words += sum(len(re.findall(r"[A-Za-z0-9][\w'’\-./%]*", l["text"])) for l in body)
            g = [y["top"] - x["top"] for x, y in zip(body, body[1:])]
            sz = statistics.median([c["size"] for l in body for c in l["chars"]]) if body else 12
            sizes.append(sz)
            if g:
                med = statistics.median(g)
                pitches.append(med / sz)
                paras += sum(1 for x in g if x > med * 1.45)
                # indented first lines also start paragraphs
                left = statistics.median([l["x0"] for l in body])
                paras += sum(1 for l in body[1:] if l["x0"] - left > 15)
        print(
            f"ABSTRACT pages {a.abstract}: ~{words} words; pitch/size {[round(x, 2) for x in pitches]}; paragraph breaks ~{paras}; size {sizes}"
        )

    # main text words
    mw = 0
    for n in rng(a.main):
        t = P[n - 1].extract_text() or ""
        mw += len(re.findall(r"[A-Za-z0-9][\w'’\-./%]*", t))
    print(f"MAIN TEXT pdf {a.main}: ~{mw} words (incl. tables/captions/footnotes, page numbers)")

    # TOC check
    if a.toc:
        bad, ok = [], 0
        main_txt = {}
        for n in rng(a.toc):
            for l in (P[n - 1].extract_text() or "").splitlines():
                m = re.match(r"\s*(.+?)[ .…_]{2,}\s*([ivxlcdm]+|\d+)\s*$", l, re.I)
                if not m:
                    continue
                head, pg = m.group(1).strip(" .…"), m.group(2).lower()
                tgt = printed.get(pg)
                if not tgt:
                    bad.append((head[:40], pg, "no such page"))
                    continue
                key = re.sub(r"[^a-z]", "", head.lower())[-28:]
                hit = None
                for d in (0, -1, 1):
                    k = tgt + d
                    if 1 <= k <= len(P):
                        if k not in main_txt:
                            main_txt[k] = re.sub(r"[^a-z]", "", (P[k - 1].extract_text() or "").lower())
                        if key and key in main_txt[k]:
                            hit = d
                            break
                if hit == 0:
                    ok += 1
                else:
                    bad.append((head[:40], pg, "off by %s" % hit if hit is not None else "not found there"))
        print(f"TOC/LISTS: {ok} entries ok, {len(bad)} not: {bad[:12]}")

    # references
    ref_lines = []
    for n in rng(a.refs):
        p = P[n - 1]
        for l in lines_of(p):
            if re.fullmatch(r"\s*([ivxlcdm]+|\d+)\s*", l["text"], re.I) or re.fullmatch(
                r"\s*(REFERENCES|BIBLIOGRAPHY|References)\s*", l["text"]
            ):
                continue
            ref_lines.append((l["x0"], l["text"]))
    if ref_lines:
        left = min(x for x, _ in ref_lines)
        entries, cur = [], ""
        for x, t in ref_lines:
            if x - left < 6 and re.match(r"\s*(\[\d+\]|\d+\.|[A-Z][A-Za-z'’\-]+|[A-Z]{2,})", t) and cur:
                entries.append(cur)
                cur = t
            else:
                cur = (cur + " " + t).strip()
        entries.append(cur)
        numeric = sum(1 for e in entries if re.match(r"\s*(\[\d+\]|\d+\.)", e)) > len(entries) / 2
        keys, firsts = [], []
        for e in entries:
            sm = re.match(r"\s*([A-Z][\w'’\-]+(?: [A-Z][\w'’\-]+)?)", e)
            ym = re.search(r"\b(1[89]\d\d|20[0-3]\d)[a-z]?\b", e)
            if sm:
                firsts.append(sm.group(1).split()[0])
            if sm and ym:
                keys.append((sm.group(1).split()[0].lower(), ym.group(0)))
        disorder = [(a_, b_) for a_, b_ in zip(firsts, firsts[1:]) if a_.lower() > b_.lower() and a_.lower()[:3] != b_.lower()[:3]]
        styles = collections.Counter(
            "(Year)." if re.search(r"\(\d{4}[a-z]?\)", e[:120]) else "Year." if re.search(r"[,.] \d{4}[a-z]?\.", e[:120]) else "other"
            for e in entries
        )
        print(f"REFS: {len(entries)} entries; numeric={numeric}; styles {dict(styles)}; alphabetical breaks {len(disorder)} {disorder[:6]}")
        main = " ".join((P[n - 1].extract_text() or "") for n in rng(a.main)).replace("\n", " ")
        cites = set()
        for m in re.finditer(
            r"([A-Z][A-Za-z'’\-]+)(?: et al\.?| and [A-Z][A-Za-z'’\-]+| & [A-Z][A-Za-z'’\-]+)?,? \(?((?:19|20)\d\d)[a-z]?", main
        ):
            cites.add((m.group(1).lower(), m.group(2)))
        numcites = len(re.findall(r"\[\d+(?:[,–-]\s*\d+)*\]", main))
        kset = {(s, y[:4]) for s, y in keys}
        stop = {
            "in",
            "the",
            "this",
            "table",
            "figure",
            "chapter",
            "by",
            "since",
            "from",
            "between",
            "and",
            "of",
            "for",
            "on",
            "at",
            "to",
            "as",
            "zambia",
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
            "act",
            "census",
            "section",
            "until",
            "after",
            "before",
            "during",
        }
        uncited = sorted(k for k in kset if not any(k[0] == c[0] and k[1] == c[1] for c in cites))
        missing = sorted(c for c in cites if c[0] not in stop and c not in kset and not any(c[0] == k[0] and c[1] == k[1] for k in kset))
        print(
            f"CITES: {len(cites)} author-year cites, {numcites} [n] cites; entries not cited {len(uncited)} {uncited[:8]}; cites not in list {len(missing)} {missing[:10]}"
        )

    # numbers, Latin, candidates
    main_t = " ".join((P[n - 1].extract_text() or "") for n in rng(a.main))
    figs = len(re.findall(r"(?<![\d.,%(/:\-])\b[1-9]\b(?![\d.,%)/:\-])", main_t))
    wordsn = len(re.findall(r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\b", main_t, re.I))
    print(f"NUMBERS: single digits as figures ~{figs}; words one-ten {wordsn}")
    roman_latin = collections.Counter()
    for n in rng(a.main):
        p = P[n - 1]
        ws = p.extract_words(extra_attrs=["fontname"])
        txt = " ".join(w["text"] for w in ws if "Italic" not in w["fontname"] and "Oblique" not in w["fontname"])
        for m in re.finditer(LATIN, txt, re.I):
            roman_latin[m.group(1).lower()] += 1
    print(f"LATIN in roman type: {dict(roman_latin)}")
    quotes = re.findall(r"[“\"][^”\"]{3,120}[”\"]", main_t)
    singles = re.findall(r"(?:^|\s)[‘'][^’']{3,120}[’']", main_t)
    print(f"QUOTES: double-quoted spans {len(quotes)}, single-quoted spans {len(singles)}; e.g. {quotes[:2]}")


if __name__ == "__main__":
    main()
