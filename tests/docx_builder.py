"""Builds small synthetic theses as DOCX (python-docx) for the DOCX path.

The default ``DocxSpec`` complies with the layout rules that read declared settings (PRD-01..06,
ABS-04); each test changes one field. Formatting is set the way students usually do it: on the
Normal style (font, size, spacing), with direct paragraph spacing on the abstract.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

WORDS = (
    "the study examined how postgraduate students prepare theses and dissertations for examination "
    "and whether formatting requirements in the regulations are understood and applied consistently "
    "across schools data were collected from repositories surveys and interviews with examiners"
).split()

CHAPTERS = ["INTRODUCTION", "LITERATURE REVIEW", "METHODOLOGY", "RESULTS", "DISCUSSION", "CONCLUSION"]


@dataclass
class DocxSpec:
    page_mm: tuple[float, float] = (210.0, 297.0)
    left_mm: float = 40.0
    right_mm: float = 25.0
    top_mm: float = 25.0
    bottom_mm: float = 25.0
    gutter_mm: float = 0.0
    font: str = "Times New Roman"
    size: float = 12.0
    body_spacing: float = 1.5  # multiple
    abstract_spacing: float = 1.0
    paras_per_chapter: int = 4


def _words(n: int, offset: int = 0) -> str:
    out = [WORDS[(i + offset) % len(WORDS)] for i in range(n)]
    out[0] = out[0].capitalize()
    return " ".join(out) + "."


def _centre(doc, text: str, bold: bool = False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.bold = bold
    return p


def _break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def build_docx(path: Path, spec: DocxSpec | None = None) -> Path:
    spec = spec or DocxSpec()
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(spec.page_mm[0]), Mm(spec.page_mm[1])
    sec.left_margin, sec.right_margin = Mm(spec.left_mm), Mm(spec.right_mm)
    sec.top_margin, sec.bottom_margin = Mm(spec.top_mm), Mm(spec.bottom_mm)
    sec.gutter = Mm(spec.gutter_mm)

    normal = doc.styles["Normal"]
    normal.font.name = spec.font
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), spec.font)
    normal.font.size = Pt(spec.size)
    normal.paragraph_format.line_spacing = spec.body_spacing
    normal.paragraph_format.space_after = Pt(6)
    for h in ("Heading 1", "Title"):
        st = doc.styles[h]
        st.font.name = spec.font
        st.font.size = Pt(14)

    # title page
    for t in ("AUTOMATIC CHECKING OF THESIS FORMAT", "", "by", "", "Mapalo Banda", ""):
        _centre(doc, t)
    _centre(
        doc,
        "A dissertation submitted to the University of Zambia in partial fulfilment of the requirements for the degree of Master of Science in Computer Science",
    )
    _centre(doc, "The University of Zambia")
    _centre(doc, "Lusaka")
    _centre(doc, "May 2024")
    _break(doc)
    _centre(doc, "© 2024 by Mapalo Banda. All rights reserved.")
    _break(doc)
    _centre(doc, "DECLARATION", bold=True)
    doc.add_paragraph(
        "I, Mapalo Banda, declare that this dissertation represents my own work and that it has not previously been submitted for a degree at this or any other university."
    )
    _break(doc)
    _centre(doc, "ABSTRACT", bold=True)
    ab = doc.add_paragraph(_words(250))
    ab.paragraph_format.line_spacing = spec.abstract_spacing
    _break(doc)

    for k, title in enumerate(CHAPTERS, 1):
        doc.add_heading(f"CHAPTER {k}: {title}", level=1)
        for j in range(spec.paras_per_chapter):
            doc.add_paragraph(_words(120, offset=k * 7 + j))
        _break(doc)
    doc.add_heading("REFERENCES", level=1)
    doc.add_paragraph("Banda, M. (2020). Thesis formatting in practice. Lusaka: UNZA Press.")
    doc.save(path)
    return path
