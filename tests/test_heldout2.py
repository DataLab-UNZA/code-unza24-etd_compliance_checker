"""Regression on the second held-out set (analysis/heldout2/, session 16), after the session 17 fixes.

The PDFs are not committed: download them into samples/heldout2/ (see analysis/heldout2/README.md); the tests are skipped
when they are absent. These theses are now SEEN: fixes made from them are tuned on them, so they guard against
regressions only. The published held-out-2 figure stays the v0.8.4 one (86.3% / 87.8% frozen, 88.2% / 90.4% reviewed).

Each expectation names the v0.8.4 error it guards (20-session16_build_notes.md item 6) or Lighton's decisions of
December 16, 2026 (LNG-01 any US spelling; CPY-01 2024 and DEC-04 2015 close wording; LNG-07 three or more '%';
PRD-05 1.5 mm; PAG-07 +-5 mm; PAG-01 2015 title and copyright pages exempt).
"""

from pathlib import Path

import pytest

from etdcheck.engine import check_file

HELDOUT2 = Path(__file__).parent.parent / "samples" / "heldout2"

EXPECTED = {
    ("unza-4894.pdf", "unza-2024"): {
        "ABS-01": "pass",  # 'ABSTRACT' alone at the foot of p.xiii, 488 words on p.xiv
        "ABS-02": "fail",  # heading and text on two pages
        "ABS-04": "fail",  # 'multiple 1.15'
        "ABS-06": "pass",
        "CPY-01": "pass",  # '© Georgina Hamaimbo 2016' + 'All copyrights reserved' under 'COPYRIGHT DECLARATION' (decision)
        "CPY-03": "fail",  # the copyright page is numbered v
        "PAG-07": "warning",  # 26.0 mm up: outside 20 +- 5 mm (decision)
        "PRE-04": "warning",  # Table 8's list title differs from its caption
    },
    ("unza-4894.pdf", "unza-2015"): {"CPY-01": "pass", "ABS-05": "warning"},
    ("unza-5888.pdf", "unza-2024"): {"PRE-02": "pass", "PRD-05": "fail"},  # 'ACRONOMYS'; 38.1 mm (decision)
    ("unza-5888.pdf", "unza-2015"): {"DEC-04": "pass"},  # 'recommend that this Thesis has fulfilled' (decision)
    ("unza-7861.pdf", "unza-2024"): {
        "TTL-03": "pass",  # a hidden '1' under a white box: no visible number
        "PAG-01": "fail",  # contents pages unnumbered (visible numbers)
        "PAG-02": "pass",
        "PAG-04": "pass",
        "PAG-07": "warning",  # visible numbers about 26 mm up
        "PRD-06": "pass",  # trailing spaces and a padded banner image are not content in the margin
        "LNG-07": "pass",  # one '%' (decision: 3 or more)
        "REF-02": "warning",  # initials with and without full stops
    },
    ("unza-8500.pdf", "unza-2024"): {
        "TTL-03": "pass",  # '© 2023' at the title page's foot no longer makes it the copyright page
        "TTL-05": "pass",
        "CPY-01": "fail",  # the real copyright page has no '©' line
        "CPY-04": "na",
        "CPY-05": "na",
        "PAG-04": "fail",  # Arabic numbering starts at 13
        "PAG-07": "pass",  # landscape pages not judged
        "TTL-06": "fail",  # 'for the award for the degree of' (strict)
    },
    ("unza-8500.pdf", "unza-2015"): {"TTL-07": "pass", "PAG-04": "fail"},
    ("unza-8806.pdf", "unza-2024"): {
        "TTL-06": "fail",  # 'requirements for the degree of' (strict: the for/of swap is not excused)
        "TXT-01": "pass",  # 'Orientation of the Study' as Chapter One
        "DEC-03": "na",  # 'the ministry has published a document' is not the candidate's published work
        "CPY-01": "pass",  # '© 2023 Oliver Kabaso' + 'All rights reserved' (decision)
    },
    ("unza-8806.pdf", "unza-2015"): {"DEC-04": "pass", "TTL-06": "pass"},  # 'approves this thesis'; 2015 'for the degree'
    ("unza-8997.pdf", "unza-2024"): {"LNG-02": "pass", "CPY-01": "pass", "TTL-03": "pass"},  # '(2011, Miles'; hidden 'i'
    ("unza-8997.pdf", "unza-2015"): {"DEC-04": "pass"},  # '____Date:____' lines
    ("unza-9157.pdf", "unza-2024"): {"DEC-02": "pass"},  # 'Signature-------- Date--------'
    ("unza-9298.pdf", "unza-2024"): {"CPY-01": "pass", "LNG-01": "warning"},  # '© 2025 by Mutale Peggy'; any US spelling
}


@pytest.mark.parametrize("key", sorted(EXPECTED), ids=lambda k: f"{k[0]}-{k[1]}")
def test_heldout2_regression(key):
    pdf = HELDOUT2 / key[0]
    if not pdf.exists():
        pytest.skip(f"{pdf} not downloaded (see analysis/heldout2/README.md)")
    got = {r.rule: r.status for r in check_file(pdf, profile=key[1]).results}
    want = EXPECTED[key]
    assert {k: got.get(k) for k in want} == want
