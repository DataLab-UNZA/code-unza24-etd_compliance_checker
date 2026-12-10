"""Research proposal profile (unza-2024-proposal, sections 23-24; session 12): synthetic proposals built with PyMuPDF."""

from __future__ import annotations

import pymupdf
import pytest

from etdcheck.engine import check_file

A4 = (595.28, 841.89)
LOREM = (
    "This study examines how postgraduate students prepare research proposals at the University of Zambia and how the "
    "format guidelines are applied by departments when proposals are reviewed and approved for fieldwork. "
)
SECTIONS = [
    "1.0 INTRODUCTION",
    "1.1 Background",
    "1.2 Statement of the Problem",
    "1.3 Purpose of the Study",
    "1.4 Study Objectives",
    "1.5 Research Questions",
    "1.6 Significance of the Study",
    "1.7 Theoretical Framework",
    "1.8 Scope of the Study",
    "1.9 Operational Definitions",
    "1.10 Ethical Considerations",
    "2.0 LITERATURE REVIEW",
    "3.0 METHODOLOGY",
    "3.1 Research Design",
    "3.2 Study Area",
    "3.3 Study Population",
    "3.4 Study Sample",
    "3.5 Sampling Techniques",
    "3.6 Data Collection Instruments",
    "3.7 Data Collection Procedure",
    "3.8 Data Analysis",
]
TITLE = "STUDENT PREPARATION OF RESEARCH PROPOSALS AT THE UNIVERSITY OF ZAMBIA"
STATEMENT = {
    "masters": [
        "A proposal submitted to the University of Zambia in partial fulfilment of the",
        "requirements for the award of the degree of Master of Science in Computer Science",
    ],
    "phd": [
        "A proposal submitted to the University of Zambia in fulfilment of the requirements",
        "of the degree of Doctor of Philosophy in Computer Science",
    ],
}


def _centred(page, y, text, size=12, bold=False):
    font = "tibo" if bold else "tiro"
    w = pymupdf.get_text_length(text, fontname=font, fontsize=size)
    page.insert_text(((A4[0] - w) / 2, y), text, fontname=font, fontsize=size)


def build(
    path,
    *,
    level="masters",
    title=TITLE,
    sections=SECTIONS,
    objectives=3,
    refs_heading="REFERENCES",
    n_refs=12,
    ref_year=2020,
    body_pages=None,
    ethics="Clearance will be obtained from the University of Zambia Research Ethics Committee.",
    appendix="Appendix A: Interview Guide",
    foot=("THE UNIVERSITY OF ZAMBIA", "LUSAKA", "2026"),
):
    doc = pymupdf.open()
    cover = doc.new_page(width=A4[0], height=A4[1])
    _centred(cover, 170, title, 12, True)
    _centred(cover, 285, "MWILA BANDA")
    for i, line in enumerate(STATEMENT[level]):
        _centred(cover, 455 + 18 * i, line)
    for i, line in enumerate(foot):
        _centred(cover, 650 + 18 * i, line)
    page, y, num = None, 0, 0

    def new_page():
        nonlocal page, y, num
        num += 1
        page = doc.new_page(width=A4[0], height=A4[1])
        page.insert_text((A4[0] / 2 - 3, A4[1] - 57), str(num), fontname="tiro", fontsize=12)
        y = 100

    def line(text, bold=False, x=113):
        nonlocal y
        if page is None or y > 740:
            new_page()
        page.insert_text((x, y), text, fontname="tibo" if bold else "tiro", fontsize=12)
        y += 21

    def para(n=3):
        words = (LOREM * 4).split()
        for k in range(n):
            line(" ".join(words[k * 12 : k * 12 + 12]))

    for s in sections:
        line(s, bold=True)
        if "Objectives" in s:
            line("Specific objectives")
            for k in range(objectives):
                line(f"{k + 1}. To determine aspect {k + 1} of proposal preparation among postgraduate students.")
        elif "Ethical" in s:
            line(ethics)
        else:
            para()
    while body_pages and num < body_pages:
        para(6)
    new_page()
    line(refs_heading, bold=True)
    for k in range(n_refs):
        line(f"Banda{chr(65 + k)}, M. ({ref_year}). Proposal writing in Zambia. Journal of Education, {k + 3}(2), 10-20.")
    if appendix:
        new_page()
        line(appendix, bold=True)
        para(2)
    doc.save(path)
    return path


def run(tmp_path, programme="taught_masters", **kw):
    path = build(tmp_path / "proposal.pdf", level="phd" if programme == "phd" else "masters", **kw)
    rep = check_file(path, profile="unza-2024-proposal", programme=programme)
    return {r.rule: r for r in rep.results}


def test_compliant_proposal(tmp_path):
    got = run(tmp_path)
    for rid in ("TTL-03", "TTL-06", "TTL-07", "PRP-01", "PRP-02", "PRP-03", "PRP-05", "PRP-06", "PRP-07", "PRP-08", "PRP-09", "PRP-10"):
        assert got[rid].status == "pass", (rid, got[rid].message)
    assert got["PRP-04"].status == "na"  # framework optional for Master's


@pytest.mark.parametrize(
    ("kw", "rid", "status"),
    [
        ({"refs_heading": "BIBLIOGRAPHY"}, "PRP-06", "fail"),
        ({"sections": [s for s in SECTIONS if "Scope" not in s and "Sampling" not in s]}, "PRP-03", "fail"),
        ({"objectives": 4}, "PRP-05", "warning"),
        ({"title": " ".join(["ON"] * 22)}, "PRP-02", "warning"),
        ({"body_pages": 12}, "PRP-01", "warning"),
        ({"ref_year": 2010}, "PRP-07", "warning"),
        ({"ethics": "Participants will be treated with respect and consent will be sought."}, "PRP-08", "warning"),
        ({"appendix": "Appendix 1: Interview Guide"}, "PRP-10", "warning"),
        ({"foot": ("University of Zambia", "LUSAKA", "May, 2026")}, "TTL-07", "fail"),
        ({"sections": SECTIONS[11:12] + SECTIONS[:11] + SECTIONS[12:]}, "PRP-09", "fail"),
    ],
)
def test_deviations(tmp_path, kw, rid, status):
    got = run(tmp_path, **kw)
    assert got[rid].status == status, got[rid].message


def test_phd_framework_and_objectives(tmp_path):
    got = run(tmp_path, programme="phd", objectives=5)
    assert got["PRP-05"].status == "pass"
    assert got["PRP-04"].status == "pass"
    assert got["TTL-06"].status == "pass", got["TTL-06"].message
    got = run(tmp_path, programme="phd", sections=[s for s in SECTIONS if "Framework" not in s])
    assert got["PRP-04"].status == "fail"
