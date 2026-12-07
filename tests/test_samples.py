"""Regression on real ETDs in samples/ (not committed; see samples/SOURCES.md). Skipped when absent.

Expected statuses were checked by hand against the page images in session 03 (December 7, 2026):
e.g. 9165 prints "vii" on its title page and has a 627-word two-page abstract; 9180 is US Letter,
prints "1" on its title page and repeats page numbers 28 and 52 at the start of Chapters 3 and 5;
9382 (LaTeX) uses 25/20 mm side margins and places page numbers about 9 mm from the bottom edge.
"""

from pathlib import Path

import pytest

from etdcheck.engine import check_file

SAMPLES = Path(__file__).parent.parent / "samples"

EXPECTED = {
    "unza-8802.pdf": {
        "TTL-03": "pass",
        "CPY-03": "fail",
        "ABS-01": "pass",
        "PRD-01": "pass",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PAG-01": "pass",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "pass",
        "PAG-07": "pass",
    },
    "unza-9016.pdf": {
        "TTL-03": "pass",
        "CPY-03": "fail",
        "ABS-01": "pass",
        "PRD-01": "fail",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PAG-01": "pass",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "pass",
        "PAG-07": "pass",
    },
    "unza-9165.pdf": {
        "TTL-03": "fail",
        "CPY-03": "fail",
        "ABS-01": "fail",
        "PRD-01": "pass",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PAG-01": "pass",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "fail",
        "PAG-07": "pass",
    },
    "unza-9180.pdf": {
        "TTL-03": "fail",
        "CPY-03": "fail",
        "ABS-01": "pass",
        "PRD-01": "fail",
        "PRD-02": "pass",
        "PRD-03": "pass",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PAG-01": "pass",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "fail",
        "PAG-07": "pass",
    },
    "unza-9382.pdf": {
        "TTL-03": "pass",
        "CPY-03": "pass",
        "ABS-01": "pass",
        "PRD-01": "pass",
        "PRD-02": "pass",
        "PRD-03": "warning",
        "PRD-05": "fail",
        "PRD-06": "fail",
        "PAG-01": "fail",
        "PAG-02": "pass",
        "PAG-03": "pass",
        "PAG-04": "pass",
        "PAG-07": "warning",
    },
}


@pytest.mark.samples
@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_sample(name):
    path = SAMPLES / name
    if not path.exists():
        pytest.skip(f"{name} not downloaded (see samples/SOURCES.md)")
    got = {r.rule: r.status for r in check_file(path, only=set(EXPECTED[name])).results}
    assert got == EXPECTED[name]
