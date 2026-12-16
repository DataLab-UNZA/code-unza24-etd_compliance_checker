"""Regression on the 8 held-out theses (analysis/heldout/, session 14), after the session 15 fixes.

The PDFs are not committed: download them into samples/heldout/ (see analysis/heldout/README.md); the tests are skipped
when they are absent. These theses are now SEEN: fixes made from them are tuned on them, so they guard against
regressions only. The held-out accuracy figure stays the v0.8.3 one (89.4% / 89.8%).

Each expectation names the v0.8.3 error it guards (17-session14_build_notes.md) or the decision of December 11, 2026
(TTL-06 strict, LNG-08 any outer double marks, PAG-07 page centre, ABS-04 'multiple 1.15' is not single, TXT-01
Background as Chapter One and a Discussion section inside Findings).
"""

from pathlib import Path

import pytest

from etdcheck.engine import check_file

HELDOUT = Path(__file__).parent.parent / "samples" / "heldout"

EXPECTED = {
    ("unza-4785.pdf", "unza-2024"): {
        "DEC-01": "pass",  # "SIGNED DECLARATION" heading
        "DEC-02": "pass",
        "CPY-03": "fail",  # "NOTICE OF COPY RIGHT" page found; it is numbered ii
        "CPY-04": "na",  # no '©' line: nothing to compare
        "CPY-05": "na",
        "LNG-08": "warning",  # outer double marks alongside single ones (decision)
    },
    ("unza-4785.pdf", "unza-2015"): {
        "CPY-01": "pass",  # "NOTICE OF COPY RIGHT" is a copyright declaration
        "DEC-01": "pass",
        "DEC-04": "pass",  # "Signature / Date" columns of '……' lines
    },
    ("unza-5880.pdf", "unza-2024"): {
        "PRD-02": "pass",  # 11 pt ruled tables and 8 pt appendix questionnaire are not body text
        "PAG-04": "fail",  # xi is followed by 2: Arabic numbering does not start at 1
        "TTL-07": "fail",  # 'UNIVERSITY OF ZAMBIA – ZIMBABWE OPEN UNIVERSITY': no 'The'
        "LNG-02": "pass",  # 'MI' (motivation inherited) is not miles
        "CPY-04": "pass",  # '© 2018' with the name on a line below
        "TXT-01": "pass",  # Findings chapter with a '4.4 Discussion' section (decision)
        "PAG-07": "warning",  # 14 mm right of the page centre (decision: page centre)
    },
    ("unza-7353.pdf", "unza-2024"): {
        "DEC-01": "pass",  # "this work is mine"
        "ABS-04": "fail",  # pitch 1.32 (decision)
        "PAG-04": "pass",
        "TTL-03": "pass",  # session 17: the text layer's '1' is painted over by a white box; no visible number
    },
    ("unza-7353.pdf", "unza-2015"): {"TTL-06": "fail"},  # 'for the award of': strict wording (decision)
    ("unza-7528.pdf", "unza-2015"): {"TTL-07": "fail", "LNG-08": "warning"},  # 'Zambia-Zimbabwe Open University'
    ("unza-8116.pdf", "unza-2024"): {"LNG-01": "pass", "TTL-06": "fail"},  # 'literal' is not 'liter' + 'al'
    ("unza-8154.pdf", "unza-2024"): {
        "PRE-02": "pass",  # lists of figures and tables set mid-page on page xi
        "PAG-03": "pass",  # contents pages beginning "CHAPTER 3" are not main text
        "TXT-01": "pass",
    },
    ("unza-8550.pdf", "unza-2024"): {
        "PRE-02": "pass",  # upper-case Roman contents pages with entries split over two lines
        "PAG-01": "pass",  # '136' centred above diagram text on the appendix page
        "PAG-03": "pass",
        "TXT-01": "pass",  # 'BACKGROUND' as Chapter One (decision)
        "REF-04": "pass",  # 'Washington, Dc: Manoff Group' continues the entry
        "CPY-04": "fail",  # 'Copyright @ University of Zambia 2019' names the university
        "CPY-05": "pass",
    },
    ("unza-8839.pdf", "unza-2024"): {"PRE-04": "pass"},  # 'Table 1. 1' numbering; two Tables 4.5
}

NOT_IN_MESSAGE = {
    ("unza-8116.pdf", "LNG-04"): ["tezhi", "umbo"],  # fragments of Itezhi-tezhi and Ng‟umbo
    ("unza-8550.pdf", "LNG-04"): ["chitenge", "ofthe", "beofferedto"],  # italic nearly everywhere; missing spaces
    ("unza-8839.pdf", "LNG-04"): ["nonlife"],  # non + life
}


def _path(name: str) -> Path:
    path = HELDOUT / name
    if not path.exists():
        pytest.skip(f"{name} not downloaded into samples/heldout/ (see analysis/heldout/README.md)")
    return path


@pytest.mark.samples
@pytest.mark.parametrize("key", sorted(EXPECTED), ids=lambda k: f"{k[0][:9]}-{k[1][5:]}")
def test_heldout(key):
    name, profile = key
    got = {r.rule: r.status for r in check_file(_path(name), profile=profile, only=set(EXPECTED[key])).results}
    assert got == EXPECTED[key]


@pytest.mark.samples
@pytest.mark.parametrize("key", sorted(NOT_IN_MESSAGE), ids=lambda k: f"{k[0][:9]}-{k[1]}")
def test_heldout_message(key):
    name, rule = key
    (res,) = check_file(_path(name), only={rule}).results
    for word in NOT_IN_MESSAGE[key]:
        assert word not in res.message, res.message


@pytest.mark.samples
def test_heldout_merged_discussion_is_named():
    (res,) = check_file(_path("unza-5880.pdf"), only={"TXT-01"}).results
    assert "Accepted as merged: Discussion as section" in res.message
