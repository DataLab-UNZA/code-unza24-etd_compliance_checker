"""One compliant and at least one violating synthetic fixture per implemented rule."""

import pytest

# rule id -> list of Spec overrides that must make the rule fail (or warn, for warning rules)
VIOLATIONS = {
    "PRD-01": [{"page_size": "letter"}, {"letter_page": 7}],
    "PRD-02": [{"size": 11}, {"size": 14}],
    "PRD-03": [{"font": "helv"}],
    "PRD-05": [{"left_mm": 30}, {"wide_page": 8}],
    "PRD-06": [{"right_mm": 18}, {"top_mm": 15}, {"bottom_mm": 18}],
    "PAG-01": [{"skip_numbers_on": {8}}, {"prelim_style": "none"}],
    "PAG-02": [{"prelim_style": "arabic"}, {"prelim_style": "roman_upper"}, {"prelim_style": "none"}],
    "PAG-03": [{"main_style": "roman_lower"}, {"main_style": "none"}],
    "PAG-04": [{"main_restart_at": 9}],
    "PAG-07": [{"number_from_bottom_mm": 8}, {"number_offset_mm": 40}, {"number_at_top": True}],
    "ABS-01": [{"abstract_words": 520, "line_spacing": 1.0}],
    "TTL-03": [{"title_numbered": True}],
    "CPY-03": [{"copyright_numbered": True}],
}


@pytest.mark.parametrize("rule_id", sorted(VIOLATIONS))
def test_compliant_fixture_passes(run, rule_id):
    res = run(rule_id)
    assert res.status == "pass", res.message


@pytest.mark.parametrize("rule_id,overrides", [(r, o) for r, cases in sorted(VIOLATIONS.items()) for o in cases])
def test_violation_detected(run, rule_id, overrides):
    res = run(rule_id, **overrides)
    assert res.status in ("fail", "warning"), f"{overrides}: {res.status} {res.message}"
    assert res.message


def test_failures_carry_evidence(run):
    res = run("PAG-01", skip_numbers_on={8})
    assert [e.page_index for e in res.evidence] == [8]


def test_skipped_number_keeps_sequence_consecutive(run):
    # an unnumbered page still counts in the sequence (25.6.5(b)): numbers either side stay consecutive
    assert run("PAG-04", skip_numbers_on={8}).status == "pass"


def test_copyright_missing_is_not_checkable(run):
    assert run("CPY-03", include_copyright=False).status == "not_checkable"


def test_abstract_word_count(run):
    res = run("ABS-01", abstract_words=480, line_spacing=1.0)
    assert res.status == "pass"
    assert res.measured["words"] == 480
