"""Annotated PDF (etdcheck/annotate.py), the CLI --annotate option and the API download."""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf
import pytest
from builder import Spec, build

from etdcheck.annotate import AUTHOR, COLOURS, annotate, number_issues, select
from etdcheck.cli import main
from etdcheck.engine import check_file
from etdcheck.profile import load_profile

FIXTURE = Path(__file__).parent / "fixtures" / "issues_report.json"
PROFILE = load_profile("unza-2024")


@pytest.fixture(scope="module")
def failing(tmp_path_factory):
    d = tmp_path_factory.mktemp("bad")
    pdf = build(d / "bad.pdf", Spec(left_mm=30, size=11, title_numbered=True, abstract_words=650, table_source=False))
    return pdf, check_file(pdf, PROFILE, "taught_masters").to_dict()


@pytest.fixture(scope="module")
def compliant(tmp_path_factory):
    pdf = build(tmp_path_factory.mktemp("ok") / "ok.pdf", Spec())
    return pdf, check_file(pdf, PROFILE, "taught_masters").to_dict()


def _annots(doc):
    return [a for p in doc for a in p.annots()]


def test_numbering_matches_shared_fixture():
    """Same fixture and expected order as web/tests/issues.test.ts, so web and PDF numbers agree."""
    fx = json.loads(FIXTURE.read_text())
    got = [(i["n"], i["rule"]) for i in number_issues(fx["report"], fx["categories"])]
    assert got == [tuple(x) for x in fx["expected"]]


def test_select_keeps_numbers():
    fx = json.loads(FIXTURE.read_text())
    issues = number_issues(fx["report"], fx["categories"])
    warn = select(issues, {"warning"})
    assert warn and all(i["status"] == "warning" for i in warn)
    assert [i["n"] for i in warn] == [i["n"] for i in issues if i["status"] == "warning"]
    ttl = select(issues, None, {"TTL"})
    assert {i["category"] for i in ttl} == {"TTL"}


def test_failing_thesis_is_marked(failing):
    pdf, report = failing
    out = pymupdf.open("pdf", annotate(pdf, report, PROFILE))
    issues = number_issues(report, PROFILE.categories)
    assert {"PRD-05", "PRD-02", "TXT-01"} & {i["rule"] for i in issues}
    k = len(out) - len(pymupdf.open(pdf))
    assert k >= 1 and "ETD compliance summary" in out[0].get_text()
    cover = "".join(out[p].get_text() for p in range(k))
    for i in issues:
        assert f"{i['n']}. " in cover and i["rule"] in cover
    ann = _annots(out)
    assert ann and all(a.info["title"] == AUTHOR for a in ann)
    contents = " ".join(a.info["content"] for a in ann)
    for i in issues:
        if i["evidence"]:
            assert f"{i['n']}. {i['rule']} (clause {i['clause']})" in contents
    colours = {tuple(round(c, 2) for c in a.colors["stroke"]) for a in ann}
    assert colours <= {tuple(round(c, 2) for c in v) for v in COLOURS.values()}
    assert out.get_toc()[0][1] == "Compliance summary"
    assert out.get_page_labels()[0]["prefix"] == "Summary-"


def test_compliant_thesis_has_cover_only(compliant):
    pdf, report = compliant
    issues = number_issues(report, PROFILE.categories)
    out = pymupdf.open("pdf", annotate(pdf, report, PROFILE))
    assert len(_annots(out)) == sum(min(len(i["evidence"]), 30) for i in issues)
    assert "ETD compliance summary" in out[0].get_text()


def test_layer_filter(failing):
    pdf, report = failing
    issues = number_issues(report, PROFILE.categories)
    prd = [i for i in issues if i["category"] == "PRD" and i["evidence"]]
    assert prd
    out = pymupdf.open("pdf", annotate(pdf, report, PROFILE, categories={"PRD"}))
    rules = {a.info["content"].split(" ")[1] for a in _annots(out)}
    assert rules == {i["rule"] for i in prd}
    assert "Showing:" in out[0].get_text()


def test_cap_per_issue(failing):
    pdf, report = failing
    out = pymupdf.open("pdf", annotate(pdf, report, PROFILE, cap=1))
    per_rule: dict[str, int] = {}
    for a in _annots(out):
        r = a.info["content"].split(" ")[1]
        per_rule[r] = per_rule.get(r, 0) + 1
    assert per_rule and max(per_rule.values()) == 1


def test_cli_annotate(failing, tmp_path, capsys):
    pdf, _ = failing
    out = tmp_path / "marked.pdf"
    main(
        [
            "check",
            str(pdf),
            "--programme",
            "taught_masters",
            "--annotate",
            str(out),
            "--layers",
            "fail",
            "--format",
            "json",
            "--out",
            str(tmp_path / "r.json"),
        ]
    )
    doc = pymupdf.open(out)
    assert all(" Fail:" in a.info["content"] for a in _annots(doc))
    assert "Annotated PDF written" in capsys.readouterr().err


def test_docx_annotated_from_rendering(tmp_path):
    from etdcheck.extract.docx import soffice_binary

    if soffice_binary() is None:
        pytest.skip("LibreOffice not installed")
    from docx_builder import DocxSpec, build_docx

    src = build_docx(tmp_path / "t.docx", DocxSpec(left_mm=30))
    out = tmp_path / "t-annotated.pdf"
    assert main(["check", str(src), "--programme", "taught_masters", "--annotate", str(out), "--out", str(tmp_path / "r.txt")]) == 0
    doc = pymupdf.open(out)
    assert "converted to PDF with LibreOffice" in " ".join(doc[0].get_text(flags=0).split())
    assert any("PRD-05" in a.info["content"] for a in _annots(doc))
