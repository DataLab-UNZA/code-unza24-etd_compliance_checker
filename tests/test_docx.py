"""DOCX path: LibreOffice rendering + declared settings (python-docx)."""

import json

import pytest
from docx_builder import DocxSpec, build_docx

from etdcheck.engine import check_file
from etdcheck.extract.docx import read_docx, soffice_binary

pytestmark = pytest.mark.skipif(soffice_binary() is None, reason="LibreOffice (soffice) not installed")

LAYOUT = ["PRD-01", "PRD-02", "PRD-03", "PRD-04", "PRD-05", "PRD-06", "ABS-04"]

# rule -> overrides that must make it fail (warn for PRD-03, a "preferred" rule)
VIOLATIONS = {
    "PRD-01": [{"page_mm": (215.9, 279.4)}],
    "PRD-02": [{"size": 11}],
    "PRD-03": [{"font": "Arial"}],
    "PRD-04": [{"body_spacing": 1.0}],
    "PRD-05": [{"left_mm": 30}],
    "PRD-06": [{"top_mm": 15}, {"right_mm": 18}],
    "ABS-04": [{"abstract_spacing": 1.5}],
}


@pytest.fixture(scope="module")
def compliant(tmp_path_factory):
    path = build_docx(tmp_path_factory.mktemp("docx") / "compliant.docx")
    return check_file(path, only=set(LAYOUT))


def test_compliant_docx_passes_from_declared_settings(compliant):
    assert compliant.source_format == "docx"
    assert any("LibreOffice" in n for n in compliant.notes)
    for r in compliant.results:
        assert r.status == "pass", (r.rule, r.message)
        assert r.measured.get("source") == "declared", r.rule
        assert "rendered" in r.measured, r.rule


def test_report_json_carries_format_and_notes(compliant):
    d = json.loads(compliant.to_json())
    assert d["source_format"] == "docx" and d["notes"]


@pytest.mark.parametrize("rule_id,overrides", [(r, o) for r, os in VIOLATIONS.items() for o in os])
def test_docx_violation(tmp_path, rule_id, overrides):
    path = build_docx(tmp_path / "bad.docx", DocxSpec(**overrides))
    (res,) = check_file(path, only={rule_id}).results
    assert res.status in ("fail", "warning"), (rule_id, overrides, res.message)
    assert res.measured.get("source") == "declared"
    assert "declare" in res.message


def test_gutter_counts_towards_binding_margin(tmp_path):
    path = build_docx(tmp_path / "gutter.docx", DocxSpec(left_mm=30, gutter_mm=10))
    (res,) = check_file(path, only={"PRD-05"}).results
    assert res.status == "pass", res.message
    assert res.measured["gutter_mm"] == 10


def test_read_docx_resolves_style_chain_and_theme(tmp_path):
    from docx import Document

    path = tmp_path / "plain.docx"
    d = Document()  # python-docx default template: body font from the theme, no explicit size on Normal
    for _ in range(3):
        d.add_paragraph("word " * 40)
    d.save(path)
    info = read_docx(str(path))
    font, _ = info.dominant("font")
    size, _ = info.dominant("size_pt")
    assert font  # resolved through the theme (minor font), not None
    assert size and size > 0
