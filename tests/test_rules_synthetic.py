"""One compliant and at least one violating synthetic fixture per implemented rule."""

import pytest
from builder import PRELIMS

# rule id -> list of Spec overrides that must make the rule fail (or warn, for warning rules)
# Physical page indices: 0 title, 1 copyright, 2-8 preliminaries, 9-14 chapters, 15 references, 16-17 appendices.
VIOLATIONS = {
    "PRD-01": [{"page_size": "letter"}, {"letter_page": 7}],
    "PRD-02": [{"size": 11}, {"size": 14}],
    "PRD-03": [{"font": "helv"}],
    "PRD-04": [{"line_spacing": 1.15}, {"line_spacing": 1.0}],
    "PRD-05": [{"left_mm": 30}, {"wide_page": 10}],
    "PRD-06": [{"right_mm": 18}, {"top_mm": 15}, {"bottom_mm": 18}],
    "PAG-01": [{"skip_numbers_on": {8}}, {"prelim_style": "none"}],
    "PAG-02": [{"prelim_style": "arabic"}, {"prelim_style": "roman_upper"}, {"prelim_style": "none"}],
    "PAG-03": [{"main_style": "roman_lower"}, {"main_style": "none"}],
    "PAG-04": [{"main_restart_at": 11}],
    "PAG-06": [{"appendices": ["1", "2"]}, {"appendices": ["A", "C"]}, {"appendix_numbered": False}, {"appendix_restart": True}],
    "PAG-07": [{"number_from_bottom_mm": 8}, {"number_offset_mm": 40}, {"number_at_top": True}],
    "ABS-01": [{"abstract_words": 520, "abstract_spacing": 1.0}],
    "ABS-02": [{"abstract_pages": 2, "abstract_spacing": 2.3}],  # words over 500 are ABS-01 only (session 12)
    "ABS-03": [{"abstract_paragraphs": 2}, {"abstract_paragraphs": 4}],
    "ABS-04": [{"abstract_spacing": 1.5}, {"abstract_spacing": 2.0}],
    "ABS-06": [{"abstract_after_main": True}],
    "PRE-01": [
        {
            "prelims": [
                "title",
                "copyright",
                "declaration",
                "acknowledgements",
                "abstract",
                "contents",
                "list_of_tables",
                "list_of_figures",
                "abbreviations",
            ]
        },
        {
            "prelims": [
                "title",
                "declaration",
                "copyright",
                "abstract",
                "acknowledgements",
                "contents",
                "list_of_tables",
                "list_of_figures",
                "abbreviations",
            ]
        },
        {
            "prelims": [
                "title",
                "copyright",
                "declaration",
                "abstract",
                "acknowledgements",
                "list_of_tables",
                "contents",
                "list_of_figures",
                "abbreviations",
            ]
        },
    ],
    "PRE-02": [
        {"prelims": [p for p in PRELIMS if p != "acknowledgements"]},
        {"prelims": [p for p in PRELIMS if p != "list_of_tables"]},
        {"prelims": [p for p in PRELIMS if p != "list_of_figures"]},
    ],
    "PRE-04": [{"toc_offset": 1}, {"toc_offset": -1}, {"lof_offset": 2}],
    "TXT-01": [{"chapters": ["INTRODUCTION", "LITERATURE REVIEW", "RESULTS", "CONCLUSION"]}, {"drop_chapter": "METHODOLOGY"}],
    "TXT-02": [{"references": False}, {"appendices_before_refs": True}],
    "LNG-07": [{"percent_in_text": True}],
    "LNG-09": [{"table_source": False}, {"figure_source": False}],
    "TTL-03": [{"title_numbered": True}],
    "CPY-03": [{"copyright_numbered": True}],
    # ---------------- session 05: fuzzy and text rules
    "TTL-01": [{"title_tops_cm": (3, 10, 16, 23)}, {"title_tops_cm": (6, 10, 13, 19)}],
    "TTL-02": [
        {"title": "Automatic Verification of Thesis Format"},
        {"title_offset_mm": 30},
        # session 06: flush-left multi-line title whose lines sit near the centre anyway
        {
            "title": "AUTOMATIC VERIFICATION OF THESIS FORMAT AGAINST THE POSTGRADUATE REGULATIONS OF ZAMBIA",
            "title_left": True,
            "title_offset_mm": 20,
            "title_width_mm": 120,
        },
    ],
    "TTL-04": [
        {
            "statement": "A Thesis submitted to the University of Zambia in partial fulfilment of the requirements for the award of the degree of Master of Science in Computer Science"
        },
        {
            "statement": "Submitted to the University of Zambia in partial fulfilment of the requirements for the award of the degree of Master of Science in Computer Science"
        },
    ],
    "TTL-05": [{"by_line": False}],
    "TTL-06": [
        {"statement": "A Dissertation submitted in fulfilment of a degree of Master of Science in Computer Science"},
        {"statement": ""},
        # session 06: wording is verbatim; a dropped "award of the" fails even at high similarity
        {
            "statement": "A Dissertation submitted to the University of Zambia in partial fulfilment of the requirements for the degree of Master of Science in Computer Science"
        },
    ],
    "TTL-07": [{"date": "2024"}, {"university": "Lusaka"}],
    "CPY-01": [{"copyright_text": "© Jane Banda, 2024"}, {"include_copyright": False}],
    "CPY-02": [{"copyright_at_top": True}],
    "CPY-04": [{"copyright_text": "© 2024 by John Phiri. All rights reserved."}],
    "CPY-05": [{"copyright_text": "© 2023 by Jane Banda. All rights reserved."}],
    "DEC-01": [
        {
            "declaration_text": "I, Jane Banda, declare that this dissertation has not previously been submitted for a degree at this or another university."
        },
        {
            "declaration_text": "I, Jane Banda, declare that this dissertation represents my own work and that all sources have been acknowledged."
        },
        {"prelims": [p for p in PRELIMS if p != "declaration"]},
    ],
    "DEC-02": [{"declaration_signature": False}],
    "ABS-05": [{"abstract_header": False}],
    "REF-01": [{"ref_style": "numeric"}],
    "REF-02": [{"ref_style": "mixed"}],
    "REF-03": [{"uncited_reference": True}, {"missing_reference": True}],
    "REF-04": [{"ref_order": ("Phiri", "Banda", "Mwale")}],
    "LNG-01": [{"us_spellings": True}],
    "LNG-02": [{"imperial_units": True}],
    "LNG-05": [{"words_and_figures": True}],
    "LNG-06": [{"small_digits": True}],
    "LNG-08": [{"quote_style": "double"}, {"quote_style": "stop_outside"}],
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


def test_copyright_missing_does_not_apply(run):
    # session 15: no copyright page -> CPY-02 to CPY-05 do not apply (CPY-01 reports the missing page)
    assert run("CPY-03", include_copyright=False).status == "na"


def test_abstract_word_count(run):
    res = run("ABS-01", abstract_words=480, abstract_spacing=1.0)
    assert res.status == "pass"
    assert res.measured["words"] == 480


# ---------------------------------------------------------------- session 04 specifics


def test_copyright_before_title_accepted(run):
    # decision December 7, 2026: either title/copyright order passes PRE-01, and the order is reported
    order = ["copyright", "title"] + PRELIMS[2:]
    res = run("PRE-01", prelims=order)
    assert res.status == "pass", res.message
    assert "precedes the title page" in res.message


def test_double_spacing_accepted(run):
    res = run("PRD-04", line_spacing=2.0)
    assert res.status == "pass", res.message
    assert res.measured["spacing"] == "double"


def test_percent_inside_ruled_table_ignored(run):
    res = run("LNG-07")  # the default table holds "45%" cells
    assert res.status == "pass"
    assert res.measured["skipped_in_ruled_tables"] == 0  # table rows are not paragraph-like at all


def test_list_of_abbreviations_not_needed_without_abbreviations(run):
    res = run("PRE-02", prelims=[p for p in PRELIMS if p != "abbreviations"])
    assert res.status == "pass", res.message


def test_no_appendices_is_na(run):
    assert run("PAG-06", appendices=[]).status == "na"
    assert run("TXT-02", appendices=[]).status == "pass"


def test_toc_wrong_page_evidence(run):
    res = run("PRE-04", toc_offset=1)
    assert res.measured["wrong_page"] == 1
    assert "LITERATURE REVIEW" in res.evidence[0].note


def test_two_page_abstract_reported(run):
    res = run("ABS-02", abstract_pages=2, abstract_spacing=2.3)
    assert res.measured["pages"] == 2
    assert res.measured["words"] <= 500  # fails on length alone


def test_cumulative_structure(run):
    assert run("TXT-03", programme="phd_cumulative", cumulative=True).status == "pass"
    res = run("TXT-03", programme="phd_cumulative", cumulative=True, drop_chapter="FUTURE WORK")
    assert res.status == "fail" and "future work" in res.message
    res = run(
        "TXT-03",
        programme="phd_cumulative",
        cumulative=True,
        chapters=[
            "INTRODUCTION",
            "SUMMARIES OF INDIVIDUAL PAPERS",
            "AIMS OF THE STUDY",
            "METHODOLOGICAL CONSIDERATIONS",
            "DISCUSSION",
            "FUTURE WORK",
        ],
    )
    assert res.status == "fail" and "comes before" in res.message
    assert run("TXT-03", programme="phd").status == "na"
    assert run("TXT-03").status == "na"


def test_length_by_programme(run):
    assert run("LEN-01").status == "not_checkable"  # programme not given
    res = run("LEN-01", programme="taught_masters")  # ~3,000 words
    assert res.status == "warning" and "below" in res.message
    assert "references and appendices excluded" in res.message
    res = run("LEN-01", programme="taught_masters", main_pages=60)
    assert res.status == "pass", res.message
    assert 20000 <= res.measured["words"] <= 35000


# ---------------------------------------------------------------- session 05 specifics


def test_designation_follows_programme(run):
    assert run("TTL-04", programme="phd").status == "fail"  # default title page says Dissertation
    res = run("TTL-04")
    assert res.status == "pass" and res.measured["level_from"] == "degree named on the title page"


def test_statement_slots_and_similarity(run):
    res = run("TTL-06")
    assert res.measured["similarity"] == 1.0
    assert res.measured["degree"] == "Master of Science in Computer Science"
    phd = (
        "A Thesis submitted to the University of Zambia in fulfilment of the requirements of the degree of "
        "Doctor of Philosophy in Computer Science"
    )
    assert run("TTL-06", programme="phd", statement=phd).status == "pass"


def test_copyright_before_title_parsed(run):
    order = ["copyright", "title"] + PRELIMS[2:]
    assert run("CPY-04", prelims=order).status == "pass"


def test_certificate_of_approval_is_information_only(run):
    assert run("DEC-04").measured["present"] is False
    res = run("DEC-04", prelims=PRELIMS[:3] + ["approval"] + PRELIMS[3:])
    assert res.status == "pass" and res.measured["present"] is True


def test_abstract_heading_not_counted_as_abstract_words(run):
    assert run("ABS-01", abstract_words=480, abstract_spacing=1.0).measured["words"] == 480


def test_numeric_list_is_not_alphabetised(run):
    assert run("REF-04", ref_style="numeric", ref_order=("Phiri", "Banda", "Mwale")).status == "na"
    assert run("REF-03", ref_style="numeric").status == "pass"


def test_ize_is_oxford_british(run):
    res = run("LNG-01")
    assert res.status == "pass" and res.measured["us_spellings"] == 0


def test_statement_tolerates_spelling_and_preposition(run):
    us = (
        "A Dissertation submitted to the University of Zambia in partial fulfillment of the requirements "
        "for the award of the degree of Master of Science in Computer Science"
    )
    assert run("TTL-06", statement=us).status == "pass"
    phd_for = (
        "A Thesis submitted to the University of Zambia in fulfilment of the requirements for the degree of "
        "Doctor of Philosophy in Computer Science"
    )
    res = run("TTL-06", programme="phd", statement=phd_for)
    # session 17: a for/of swap is no longer excused (strict wording, decision December 11, 2026)
    assert res.status == "fail" and "missing 'of'" in res.message


def test_declaration_neither_nor_wording(run):
    text = (
        "I, Jane Banda, declare that this study is my own piece of work and that neither I nor anyone at this "
        "University nor any other institution submitted this study for degree purposes."
    )
    assert run("DEC-01", declaration_text=text).status == "pass"


def test_unlettered_appendix_heading_fails(run):
    res = run("PAG-06", appendices=[""])
    assert res.status == "fail", res.message
    assert "carries no letter" in res.message
