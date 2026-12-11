"""Unit checks for the session 15 fixes (held-out errors and the December 11, 2026 decisions)."""

from etdcheck.extract.structure import _CAPTION_RE, name_kind, norm_label
from etdcheck.rules.frontmatter import _OWN_RE, _other_institution
from etdcheck.rules.language import _PAIR_S, _UNIT_ABBR, _UNITS_RE, _US_FALSE, _US_RE
from etdcheck.rules.spacing import describe_abstract
from etdcheck.rules.textread import _english, _english_like


def test_caption_labels_with_spaces():
    for text, label in [("Table 1. 1: Pula", "1.1"), ("Table 2 1: country", "2.1"), ("Table 3.2: x", "3.2"), ("Figure 4. Map", "4")]:
        m = _CAPTION_RE.match(text)
        assert m and norm_label(m.group("label")) == label


def test_heading_names():
    assert name_kind("SIGNED DECLARATION")[0] == "declaration"
    assert name_kind("NOTICE OF COPY RIGHT")[0] == "copyright"


def test_own_work_phrasings():
    assert _OWN_RE.search("I do hereby declare that this work is mine and that")
    assert _OWN_RE.search("(a) Represents my work")


def test_partner_university_on_the_foot():
    assert _other_institution("The University of Zambia-Zimbabwe Open University")
    assert not _other_institution("THE UNIVERSITY OF ZAMBIA LUSAKA 2021")
    assert not _other_institution("The University of Zambia, Lusaka, May 2024")


def test_us_spelling_false_friends():
    hits = [m.group(0).lower() for m in _US_RE.finditer("a literal reading; literally; the liter of water")]
    assert [h for h in hits if h not in _US_FALSE] == ["liter"]


def test_unit_abbreviations_are_lower_case():
    m = _UNITS_RE.search("model 1 MI was")
    assert m and m.group(1).lower() in _UNIT_ABBR and m.group(1) != m.group(1).lower()  # skipped by LNG-02
    assert _UNITS_RE.search("about 5 mi away").group(1) == "mi"


def test_abstract_spacing_reading():
    assert describe_abstract(1.15) == "single"
    assert describe_abstract(1.21) == "single"  # LaTeX single
    assert describe_abstract(1.32) == "1.15-multiple"  # Word 'multiple 1.15' (decision December 11, 2026)
    assert describe_abstract(1.72) == "one-and-a-half"


def test_nested_double_marks_inside_single():
    t = "He said ‘they called it “home” at last’ and left."
    singles = [m.span() for m in _PAIR_S.finditer(t)]
    start = t.index("“")
    assert any(a < start < b for a, b in singles)


def test_run_together_and_prefixed_words_are_english():
    spell = _english()
    for w in ("beofferedto", "ofthe", "nonlife"):
        assert _english_like(spell, w)
    for w in ("isonde", "salaula", "chitenge", "umutima", "abantu"):
        assert not _english_like(spell, w)
