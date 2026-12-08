"""Format-neutral document model.

Every extractor (PDF; DOCX via a LibreOffice rendering plus declared settings) produces a ``Document``.
Coordinates are PDF points (1/72 inch) in the page's displayed orientation,
origin at the top-left corner, y growing downwards.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

PT_PER_MM = 72.0 / 25.4

BBox = tuple[float, float, float, float]


def pt_to_mm(value: float) -> float:
    return value / PT_PER_MM


def mm_to_pt(value: float) -> float:
    return value * PT_PER_MM


@dataclass
class Span:
    text: str
    font: str
    size: float
    bold: bool
    italic: bool
    bbox: BBox

    @property
    def n_chars(self) -> int:
        return sum(1 for c in self.text if not c.isspace())


@dataclass
class Line:
    spans: list[Span]
    bbox: BBox

    @property
    def text(self) -> str:
        return "".join(s.text for s in self.spans).strip()


@dataclass
class PageNumber:
    """A page number printed on the page (detected from content, not PDF labels)."""

    text: str
    kind: str  # arabic | roman_lower | roman_upper
    value: int
    position: str  # bottom | top
    bbox: BBox


@dataclass
class Page:
    index: int  # 0-based physical page index
    width: float
    height: float
    lines: list[Line] = field(default_factory=list)
    images: list[BBox] = field(default_factory=list)
    drawings: list[BBox] = field(default_factory=list)
    pdf_label: str = ""  # PDF /PageLabels value, if the file defines one
    number: PageNumber | None = None  # printed page number, if detected
    furniture: list[int] = field(default_factory=list)  # indices of header/footer lines
    scanned: bool = False

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)

    @property
    def content_lines(self) -> list[Line]:
        """Lines that are not page numbers or running headers/footers."""
        skip = set(self.furniture)
        return [ln for i, ln in enumerate(self.lines) if i not in skip]

    @property
    def is_blank(self) -> bool:
        return not any(ln.text for ln in self.lines) and not self.images

    @property
    def label(self) -> str:
        """Human-facing label: the printed page number, else "p.N" (physical page N)."""
        return self.number.text if self.number else f"p.{self.index + 1}"


@dataclass
class Document:
    path: str
    pages: list[Page]
    metadata: dict
    outline: list[tuple[int, str, int]]  # (level, title, 0-based page index)
    scanned: bool = False
    renderer: Callable[[int, int], bytes] | None = None
    table_finder: Callable[[int], list[BBox]] | None = None
    source_format: str = "pdf"  # pdf | docx
    rendered_pdf: str | None = None  # DOCX: the LibreOffice rendering the layout rules ran on
    docx: object | None = None  # DOCX: extract.docx.DocxInfo (declared page setup, fonts, spacing)
    notes: list[str] = field(default_factory=list)  # report-level notes (e.g. DOCX rendering caveat)
    _tables: dict = field(default_factory=dict, repr=False)

    @property
    def page_count(self) -> int:
        return len(self.pages)

    def tables(self, page_index: int) -> list[BBox]:
        """Ruled table regions on a page (PyMuPDF find_tables), computed on demand and cached."""
        if self.table_finder is None:
            return []
        if page_index not in self._tables:
            try:
                self._tables[page_index] = self.table_finder(page_index)
            except Exception:  # table detection is best effort
                self._tables[page_index] = []
        return self._tables[page_index]

    def render(self, page_index: int, dpi: int = 100) -> bytes:
        """PNG bytes of one page (used by the web UI for highlighting)."""
        if self.renderer is None:
            raise RuntimeError("This document has no renderer")
        return self.renderer(page_index, dpi)
