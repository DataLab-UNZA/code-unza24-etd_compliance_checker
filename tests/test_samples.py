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
        "ABS-06": "pass",
        "CPY-03": "not_checkable",
        "LNG-07": "pass",
        "LNG-09": "pass",
        "PAG-01": "pass",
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
        "TTL-03": "pass",
        "TXT-01": "warning",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-8478.pdf": {
        "ABS-01": "fail",
        "ABS-02": "fail",
        "ABS-03": "fail",
        "ABS-04": "fail",
        "ABS-06": "pass",
        "CPY-03": "fail",
        "LNG-07": "fail",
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
        "TTL-03": "pass",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-8802.pdf": {
        "ABS-01": "pass",
        "ABS-02": "pass",
        "ABS-03": "pass",
        "ABS-04": "fail",
        "ABS-06": "pass",
        "CPY-03": "fail",
        "LNG-07": "fail",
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
        "TTL-03": "pass",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9016.pdf": {
        "ABS-01": "pass",
        "ABS-02": "fail",
        "ABS-03": "pass",
        "ABS-04": "fail",
        "ABS-06": "pass",
        "CPY-03": "fail",
        "LNG-07": "fail",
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
        "TTL-03": "pass",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9165.pdf": {
        "ABS-01": "fail",
        "ABS-02": "fail",
        "ABS-03": "fail",
        "ABS-04": "fail",
        "ABS-06": "pass",
        "CPY-03": "fail",
        "LNG-07": "fail",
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
        "TTL-03": "fail",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9180.pdf": {
        "ABS-01": "pass",
        "ABS-02": "pass",
        "ABS-03": "pass",
        "ABS-04": "fail",
        "ABS-06": "pass",
        "CPY-03": "fail",
        "LNG-07": "fail",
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
        "TTL-03": "fail",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9276.pdf": {
        "ABS-01": "fail",
        "ABS-02": "fail",
        "ABS-03": "pass",
        "ABS-04": "pass",
        "ABS-06": "pass",
        "CPY-03": "fail",
        "LNG-07": "fail",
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
        "TTL-03": "fail",
        "TXT-01": "pass",
        "TXT-02": "pass",
        "TXT-03": "na",
    },
    "unza-9382.pdf": {
        "ABS-01": "pass",
        "ABS-02": "pass",
        "ABS-03": "fail",
        "ABS-04": "fail",
        "ABS-06": "pass",
        "CPY-03": "pass",
        "LNG-07": "fail",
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
        "TTL-03": "pass",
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
