"""Regression on real ETDs in samples/ (not committed; see samples/SOURCES.md). Skipped when absent.

Expected statuses were checked by hand against the page images.
Session 03 (December 7, 2026): 9165 prints "vii" on its title page and has a 627-word two-page
abstract; 9180 is US Letter, prints "1" on its title page and repeats page numbers 28 and 52 at the
start of Chapters 3 and 5; 9382 (LaTeX) uses 25/20 mm side margins and places page numbers about
9 mm from the bottom edge.
Session 04 (December 7, 2026), structure-dependent rules:
- PRE-01: 8478 and 9180 put the declaration before the copyright page; 8802 and 9165 put the
  acknowledgements before the abstract.
- PRE-04: 8478 lists Chapter One at page 1, but page 1 is a "Definitions" page (which also breaks
  PAG-02) and Chapter One starts on page 2; 9165's list of figures is stale (Figure 1 listed 65,
  printed on 74; Figures 4-10 about seven pages early); 9382's TOC gives Declaration iii and
  Approval iv although the Abstract is printed iv.
- ABS: 8478 (613 words, 2 pages, 4 paragraphs), 9165 (6 paragraphs over 2 pages), 9016 (double
  spacing running onto page vi), 9382 (4 paragraphs); 7245 is one paragraph (inline mathematics
  splits its lines, merged before measuring); only 9276 is single-spaced.
- TXT-02: 9382 (LaTeX) places Appendices A-C (p. 57) before the References (p. 73).
- PAG-06: 8802 numbers its appendices 1 and 3 (no Appendix 2); 9180 numbers them 1-4; 9165 uses
  I, II; 9276 includes an ethics letter whose second page shows the letter's own "1".
- LNG-07: "%" in running text in seven of eight theses (e.g. 8478 "found 100% ESBL production").
- LNG-09: 9016 states no source under any of its 22 tables/figures; 9180 cites sources in most
  captions ("(Raphael. G, 2016)"), which is accepted.
- TXT-01 warns for the two mathematics theses (7245, 9382), whose chapters are topical.
Session 05 (December 7, 2026), fuzzy and text rules, checked on the page images and the text:
- Title page: no sample places the title at 6 cm (2.5-4.5 cm), so TTL-01 warns for all eight;
  8478 and 9165 set the title in title case and 9276 justifies it ("BASIN" flush left) (TTL-02);
  seven of eight give the year only at the foot (TTL-07; 8802 "3RD MAY 2024" passes); 7245 and
  8802 omit "to the University of Zambia" from the submission statement (TTL-06).
- Copyright: only 9382 uses the prescribed "© 2025 by Zielesa Zulu. All rights reserved." (CPY-01);
  only 9276 and 9382 centre it (CPY-02); 9016 writes "© Peter M.Musonda" against "MAPALO PETER
  MUSONDA" on the title page (CPY-04); 7245 has no copyright page; 8478's © is a Symbol-font "Ó".
- Declaration: 7245 puts the declaration wording under "Preface" (accepted, reported); 9276 does
  not say the work is the candidate's own (DEC-01); 9016's "Signed: Date:" has no line (DEC-02).
- ABS-05: none of the eight repeats the author and title in the abstract heading.
Session 06 (December 8, 2026), after the accuracy spot-check on 10 annotated ETDs, checked on the text:
- TTL-06 now fails any missing or replaced word other than an article (a lone for/of swap is only
  reported): 9016 omits "the degree of", 9165 has "in fulfilment of the award of" (no "requirements"),
  9382 omits "award of the"; 8478 ("requirements for the degree", PhD template "of") still passes.
- Referencing: 7245, 8802 and 9382 use numeric citations (REF-01 warns: Harvard is the default);
  8802 cites [179] although its list ends at [137]; 9382 never cites [4], [11], [19], [23], [24],
  [34], [37]; 9180 numbers a Harvard list and mixes "(2023)." and ", 2013." entries (REF-02), and
  cites "Creswell, 2014" with only a 2018 entry; out-of-order entries in 9165, 9180 and 9276
  (e.g. 9276 "Azadeh" after "Azam"). Author-date REF-03 counts are high on real theses and include
  some extraction misses (e.g. "Darko Adjei"); treat them as pointers, not exact numbers.
- LNG-01: 8802 (behavior, artifacts), 9016 (favor), 9276 (modeling); "-ize" is not counted
  (Oxford British). LNG-05: 9180 "two (02)", 9276 "Four (4)". LNG-08: double outer quotation
  marks in 8478, 8802, 9165, 9180.
Session 15 (December 11, 2026): CPY-02 to CPY-05 are "na" (not "not_checkable") when there is no copyright page
or no '©' line: CPY-01 reports that, and there is nothing to compare (7245, 8802). Held-out regressions are in
test_heldout.py.
"""

from pathlib import Path

import pytest

from etdcheck.engine import check_file

SAMPLES = Path(__file__).parent.parent / "samples"

EXPECTED = {
    "unza-7245.pdf": {
        "ABS-01": "pass",
        "ABS-02": "pass",
        "ABS-03": "pass",
        "ABS-04": "fail",
        "ABS-05": "warning",
        "ABS-06": "pass",
        "CPY-01": "fail",
        "CPY-02": "na",  # session 15: no copyright page / no © line
        "CPY-03": "na",  # session 15: no copyright page / no © line
        "CPY-04": "na",  # session 15: no copyright page / no © line
        "CPY-05": "na",  # session 15: no copyright page / no © line
        "DEC-01": "pass",
        "DEC-02": "pass",
        "DEC-04": "pass",
        "LNG-01": "warning",  # session 12: any US spelling is reported
        "LNG-02": "pass",
        "LNG-05": "pass",
        "LNG-06": "pass",
        "LNG-07": "pass",
        "LNG-08": "pass",
        "LNG-09": "pass",
        "PAG-01": "warning",  # session 12: scanned Approval page (PDF page 6) has no readable number
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "pass",
        "PAG-06": "na",
        "PAG-07": "warning",
        "PRD-01": "fail",
        "PRD-02": "pass",
        "PRD-03": "warning",
        "PRD-04": "pass",
        "PRD-05": "pass",
        "PRD-06": "fail",
        "PRE-01": "pass",
        "PRE-02": "pass",
        "PRE-04": "pass",
        "REF-01": "warning",
        "REF-02": "pass",
        "REF-03": "warning",
        "REF-04": "na",
        "TTL-01": "warning",
        "TTL-02": "pass",
        "TTL-03": "pass",
        "TTL-04": "pass",
        "TTL-05": "pass",
        "TTL-06": "fail",
        "TTL-07": "fail",
        "TXT-01": "warning",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-8478.pdf": {
        "ABS-01": "fail",
        "ABS-02": "fail",
        "ABS-03": "fail",
        "ABS-04": "fail",
        "ABS-05": "warning",
        "ABS-06": "pass",
        "CPY-01": "fail",
        "CPY-02": "warning",
        "CPY-03": "fail",
        "CPY-04": "pass",
        "CPY-05": "not_checkable",
        "DEC-01": "pass",
        "DEC-02": "pass",
        "DEC-04": "pass",
        "LNG-01": "warning",  # session 12: any US spelling is reported
        "LNG-02": "pass",
        "LNG-05": "pass",
        "LNG-06": "pass",
        "LNG-07": "fail",
        "LNG-08": "warning",
        "LNG-09": "fail",
        "PAG-01": "pass",
        "PAG-02": "fail",
        "PAG-03": "pass",
        "PAG-04": "pass",
        "PAG-06": "pass",
        "PAG-07": "warning",
        "PRD-01": "pass",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-04": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PRE-01": "fail",
        "PRE-02": "pass",
        "PRE-04": "warning",
        "REF-01": "pass",
        "REF-02": "pass",
        "REF-03": "warning",
        "REF-04": "pass",
        "TTL-01": "warning",
        "TTL-02": "fail",
        "TTL-03": "pass",
        "TTL-04": "pass",
        "TTL-05": "pass",
        "TTL-06": "fail",  # session 17: 'requirements for the degree' is a difference (strict; the for/of swap is no longer excused)
        "TTL-07": "fail",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-8802.pdf": {
        "ABS-01": "pass",
        "ABS-02": "pass",
        "ABS-03": "pass",
        "ABS-04": "fail",
        "ABS-05": "warning",
        "ABS-06": "pass",
        "CPY-01": "fail",
        "CPY-02": "warning",
        "CPY-03": "fail",
        "CPY-04": "na",  # session 15: no copyright page / no © line
        "CPY-05": "na",  # session 15: no copyright page / no © line
        "DEC-01": "pass",
        "DEC-02": "pass",
        "DEC-04": "pass",
        "LNG-01": "warning",
        "LNG-02": "pass",
        "LNG-05": "pass",
        "LNG-06": "pass",
        "LNG-07": "fail",
        "LNG-08": "warning",
        "LNG-09": "fail",
        "PAG-01": "pass",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "pass",
        "PAG-06": "fail",
        "PAG-07": "pass",
        "PRD-01": "pass",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-04": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PRE-01": "fail",
        "PRE-02": "pass",
        "PRE-04": "pass",
        "REF-01": "warning",
        "REF-02": "pass",
        "REF-03": "warning",
        "REF-04": "na",
        "TTL-01": "warning",
        "TTL-02": "pass",
        "TTL-03": "pass",
        "TTL-04": "pass",
        "TTL-05": "pass",
        "TTL-06": "fail",
        "TTL-07": "pass",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9016.pdf": {
        "ABS-01": "pass",
        "ABS-02": "fail",
        "ABS-03": "pass",
        "ABS-04": "fail",
        "ABS-05": "warning",
        "ABS-06": "pass",
        "CPY-01": "fail",
        "CPY-02": "warning",
        "CPY-03": "fail",
        "CPY-04": "fail",
        "CPY-05": "pass",
        "DEC-01": "pass",
        "DEC-02": "warning",
        "DEC-04": "pass",
        "LNG-01": "warning",
        "LNG-02": "pass",
        "LNG-05": "pass",
        "LNG-06": "pass",
        "LNG-07": "fail",
        "LNG-08": "pass",
        "LNG-09": "fail",
        "PAG-01": "pass",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "pass",
        "PAG-06": "pass",
        "PAG-07": "pass",
        "PRD-01": "fail",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-04": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PRE-01": "pass",
        "PRE-02": "pass",
        "PRE-04": "pass",
        "REF-01": "pass",
        "REF-02": "pass",
        "REF-03": "warning",
        "REF-04": "pass",
        "TTL-01": "warning",
        "TTL-02": "pass",
        "TTL-03": "pass",
        "TTL-04": "pass",
        "TTL-05": "pass",
        "TTL-06": "fail",
        "TTL-07": "fail",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9165.pdf": {
        "ABS-01": "fail",
        "ABS-02": "fail",
        "ABS-03": "fail",
        "ABS-04": "fail",
        "ABS-05": "warning",
        "ABS-06": "pass",
        "CPY-01": "pass",  # session 17 decision: a close copyright form passes
        "CPY-02": "warning",
        "CPY-03": "fail",
        "CPY-04": "pass",
        "CPY-05": "pass",
        "DEC-01": "pass",
        "DEC-02": "pass",
        "DEC-04": "pass",
        "LNG-01": "warning",  # session 12: any US spelling is reported
        "LNG-02": "pass",
        "LNG-05": "pass",
        "LNG-06": "pass",
        "LNG-07": "fail",
        "LNG-08": "warning",
        "LNG-09": "fail",
        "PAG-01": "pass",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "fail",
        "PAG-06": "fail",
        "PAG-07": "pass",
        "PRD-01": "pass",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-04": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PRE-01": "fail",
        "PRE-02": "pass",
        "PRE-04": "warning",
        "REF-01": "pass",
        "REF-02": "pass",
        "REF-03": "warning",
        "REF-04": "warning",
        "TTL-01": "warning",
        "TTL-02": "fail",
        "TTL-03": "fail",
        "TTL-04": "pass",
        "TTL-05": "pass",
        "TTL-06": "fail",
        "TTL-07": "fail",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9180.pdf": {
        "ABS-01": "pass",
        "ABS-02": "pass",
        "ABS-03": "pass",
        "ABS-04": "fail",
        "ABS-05": "warning",
        "ABS-06": "pass",
        "CPY-01": "pass",  # session 17 decision: a close copyright form passes
        "CPY-02": "warning",
        "CPY-03": "fail",
        "CPY-04": "pass",
        "CPY-05": "pass",
        "DEC-01": "pass",
        "DEC-02": "pass",
        "DEC-04": "pass",
        "LNG-01": "warning",  # session 12: any US spelling is reported
        "LNG-02": "pass",
        "LNG-05": "fail",
        "LNG-06": "pass",
        "LNG-07": "fail",
        "LNG-08": "warning",
        "LNG-09": "fail",
        "PAG-01": "pass",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "fail",
        "PAG-06": "fail",
        "PAG-07": "pass",
        "PRD-01": "fail",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-04": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PRE-01": "fail",
        "PRE-02": "pass",
        "PRE-04": "pass",
        "REF-01": "pass",
        "REF-02": "warning",
        "REF-03": "warning",
        "REF-04": "warning",
        "TTL-01": "warning",
        "TTL-02": "pass",
        "TTL-03": "fail",
        "TTL-04": "pass",
        "TTL-05": "pass",
        "TTL-06": "pass",
        "TTL-07": "fail",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9276.pdf": {
        "ABS-01": "fail",
        "ABS-02": "pass",  # session 12: one page; the 662 words are ABS-01's
        "ABS-03": "pass",
        "ABS-04": "pass",
        "ABS-05": "warning",
        "ABS-06": "pass",
        "CPY-01": "pass",  # session 17 decision: a close copyright form passes
        "CPY-02": "pass",
        "CPY-03": "fail",
        "CPY-04": "pass",
        "CPY-05": "pass",
        "DEC-01": "fail",
        "DEC-02": "pass",
        "DEC-04": "pass",
        "LNG-01": "warning",
        "LNG-02": "pass",
        "LNG-05": "fail",
        "LNG-06": "pass",
        "LNG-07": "fail",
        "LNG-08": "pass",
        "LNG-09": "fail",
        "PAG-01": "pass",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "fail",
        "PAG-06": "fail",
        "PAG-07": "pass",
        "PRD-01": "fail",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-04": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PRE-01": "pass",
        "PRE-02": "pass",
        "PRE-04": "pass",
        "REF-01": "pass",
        "REF-02": "pass",
        "REF-03": "warning",
        "REF-04": "warning",
        "TTL-01": "warning",
        "TTL-02": "fail",
        "TTL-03": "pass",  # session 17: the text layer's '1' is under a white box; no visible number
        "TTL-04": "pass",
        "TTL-05": "pass",
        "TTL-06": "pass",
        "TTL-07": "fail",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9382.pdf": {
        "ABS-01": "pass",
        "ABS-02": "pass",
        "ABS-03": "fail",
        "ABS-04": "fail",
        "ABS-05": "warning",
        "ABS-06": "pass",
        "CPY-01": "pass",
        "CPY-02": "pass",
        "CPY-03": "pass",
        "CPY-04": "pass",
        "CPY-05": "pass",
        "DEC-01": "pass",
        "DEC-02": "pass",
        "DEC-04": "pass",
        "LNG-01": "warning",  # session 12: any US spelling is reported
        "LNG-02": "pass",
        "LNG-05": "pass",
        "LNG-06": "pass",
        "LNG-07": "fail",
        "LNG-08": "pass",
        "LNG-09": "fail",
        "PAG-01": "fail",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "pass",
        "PAG-06": "pass",
        "PAG-07": "warning",
        "PRD-01": "pass",
        "PRD-02": "pass",
        "PRD-03": "warning",
        "PRD-04": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PRE-01": "pass",
        "PRE-02": "fail",
        "PRE-04": "warning",
        "REF-01": "warning",
        "REF-02": "pass",
        "REF-03": "warning",
        "REF-04": "na",
        "TTL-01": "warning",
        "TTL-02": "pass",
        "TTL-03": "pass",
        "TTL-04": "pass",
        "TTL-05": "pass",
        "TTL-06": "fail",
        "TTL-07": "fail",
        "TXT-01": "warning",
        "TXT-02": "fail",
        "TXT-03": "na",
    },
}

# LEN-01 needs the programme type; word counts exclude preliminaries, references and appendices
LENGTH = {
    "unza-9016.pdf": ("taught_masters", "warning"),  # about 11,600 words
    "unza-9180.pdf": ("taught_masters", "pass"),  # about 21,900 words
    "unza-8802.pdf": ("phd", "warning"),  # about 26,800 words, below 65,000
}


def _path(name: str) -> Path:
    path = SAMPLES / name
    if not path.exists():
        pytest.skip(f"{name} not downloaded (see samples/SOURCES.md)")
    return path


@pytest.mark.samples
@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_sample(name):
    got = {r.rule: r.status for r in check_file(_path(name), only=set(EXPECTED[name])).results}
    assert got == EXPECTED[name]


@pytest.mark.samples
@pytest.mark.parametrize("name", sorted(LENGTH))
def test_sample_length(name):
    programme, status = LENGTH[name]
    (res,) = check_file(_path(name), programme=programme, only={"LEN-01"}).results
    assert res.status == status, res.message
