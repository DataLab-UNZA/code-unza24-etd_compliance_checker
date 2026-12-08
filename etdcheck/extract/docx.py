"""DOCX path: LibreOffice headless renders the file to PDF so every layout rule runs on one
path (``load_pdf``); python-docx then reads what the author *declared* (section page size and
margins, body font, size and line spacing), which is more exact than geometry measured on a
rendering. Rules use the declared reading when it is available and keep the rendered
measurement alongside it.

LibreOffice may lay out a document slightly differently from Word (font substitution, line
breaking), so DOCX reports carry a note saying so.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .model import Document
from .pdf import load_pdf

RENDER_NOTE = (
    "DOCX file: layout was measured on a LibreOffice rendering, which may differ slightly from Word "
    "(line and page breaks, substituted fonts); page size, margins, body font, size and line spacing "
    "are read from the settings declared in the file."
)

EMU_PER_MM = 36000
TWIPS_PER_PT = 20

# Styles that are not running body text.
NON_BODY_STYLE = re.compile(
    r"heading|title|caption|toc|table of figures|footnote|endnote|header|footer|quote|bibliograph|"
    r"reference|list|table|tof|index|subtitle|no spacing",
    re.I,
)
HEADING_STYLE = re.compile(r"heading|title", re.I)


class ConversionError(RuntimeError):
    pass


@dataclass
class SectionInfo:
    width_mm: float
    height_mm: float
    left_mm: float
    right_mm: float
    top_mm: float
    bottom_mm: float
    gutter_mm: float = 0.0
    mirrored: bool = False

    @property
    def binding_mm(self) -> float:
        """Binding-edge margin: left (inside when margins are mirrored) plus gutter."""
        return self.left_mm + self.gutter_mm


@dataclass
class ParaInfo:
    text: str
    style: str
    font: str | None
    size_pt: float | None
    spacing_rule: str  # multiple | exact | at_least | unknown
    spacing_value: float | None  # multiple (e.g. 1.5) or points

    @property
    def n_chars(self) -> int:
        return sum(1 for c in self.text if not c.isspace())

    @property
    def spacing_ratio(self) -> float | None:
        """Line pitch / font size, on the same scale as the PDF measurement (spacing.py)."""
        if self.spacing_value is None:
            return None
        if self.spacing_rule == "multiple":
            return round(self.spacing_value * 1.15, 2)  # Word single = 1.15 x size for Times-like fonts
        if self.spacing_rule in ("exact", "at_least") and self.size_pt:
            return round(self.spacing_value / self.size_pt, 2)
        return None


@dataclass
class DocxInfo:
    sections: list[SectionInfo] = field(default_factory=list)
    paragraphs: list[ParaInfo] = field(default_factory=list)

    def body_paragraphs(self, min_words: int = 15) -> list[ParaInfo]:
        """Running-text paragraphs: enough words, a body style, not the (single-spaced) abstract."""
        abstract = {id(p) for p in self.abstract_paragraphs()}
        return [
            p for p in self.paragraphs if len(p.text.split()) >= min_words and not NON_BODY_STYLE.search(p.style) and id(p) not in abstract
        ]

    def dominant(self, attr: str, paras: list[ParaInfo] | None = None):
        """(value, share by characters) of a paragraph attribute over body paragraphs."""
        paras = self.body_paragraphs() if paras is None else paras
        c: Counter = Counter()
        for p in paras:
            v = getattr(p, attr)
            if v is not None:
                c[v] += p.n_chars
        total = sum(c.values())
        if not total:
            return None, 0.0
        v, n = c.most_common(1)[0]
        return v, n / total

    def abstract_paragraphs(self) -> list[ParaInfo]:
        out: list[ParaInfo] = []
        inside = False
        for p in self.paragraphs:
            t = p.text.strip()
            if not inside:
                if re.fullmatch(r"abstract[.:]?", t, re.I):
                    inside = True
                continue
            if not t:
                continue
            words = t.split()
            if HEADING_STYLE.search(p.style) or (len(words) <= 6 and t.upper() == t and any(ch.isalpha() for ch in t)):
                if out:
                    break
                continue  # title/author lines under the heading
            if len(words) >= 8:
                out.append(p)
        return out


# ---------------------------------------------------------------- python-docx reading


def _w(tag: str) -> str:
    return "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}" + tag


def _theme_fonts(document) -> dict[str, str]:
    """minor/major latin typefaces from the theme part (Word default body font comes from it)."""
    out: dict[str, str] = {}
    try:
        for rel in document.part.rels.values():
            if rel.reltype.endswith("/theme"):
                xml = rel.target_part.blob.decode("utf8", "ignore")
                for kind in ("minor", "major"):
                    m = re.search(rf"<a:{kind}Font>\s*<a:latin typeface=\"([^\"]*)\"", xml)
                    if m:
                        out[kind] = m.group(1)
    except Exception:
        pass
    return out


def _rfonts_name(rpr, theme: dict[str, str]) -> str | None:
    if rpr is None:
        return None
    rf = rpr.find(_w("rFonts"))
    if rf is None:
        return None
    name = rf.get(_w("ascii")) or rf.get(_w("hAnsi"))
    if name:
        return name
    th = rf.get(_w("asciiTheme")) or rf.get(_w("hAnsiTheme"))
    if th:
        return theme.get("major" if th.startswith("major") else "minor")
    return None


def _sz(rpr) -> float | None:
    if rpr is None:
        return None
    sz = rpr.find(_w("sz"))
    if sz is not None and sz.get(_w("val")):
        return int(sz.get(_w("val"))) / 2
    return None


def _spacing(ppr) -> tuple[str, float] | None:
    if ppr is None:
        return None
    sp = ppr.find(_w("spacing"))
    if sp is None or sp.get(_w("line")) is None:
        return None
    line = int(sp.get(_w("line")))
    rule = sp.get(_w("lineRule")) or "auto"
    if rule == "auto":
        return "multiple", round(line / 240, 2)
    return ("exact" if rule == "exact" else "at_least"), line / TWIPS_PER_PT


def _style_chain(style):
    seen = 0
    while style is not None and seen < 20:
        yield style
        style = style.base_style
        seen += 1


def read_docx(path: str) -> DocxInfo:
    import docx  # python-docx

    d = docx.Document(path)
    theme = _theme_fonts(d)
    styles_el = d.styles.element
    dd = styles_el.find(_w("docDefaults"))
    def_rpr = dd.find(f"{_w('rPrDefault')}/{_w('rPr')}") if dd is not None else None
    def_ppr = dd.find(f"{_w('pPrDefault')}/{_w('pPr')}") if dd is not None else None
    default_font = _rfonts_name(def_rpr, theme) or theme.get("minor")
    default_size = _sz(def_rpr) or 10.0  # OOXML default is 10 pt
    default_spacing = _spacing(def_ppr) or ("multiple", 1.0)
    mirrored = d.settings.element.find(_w("mirrorMargins")) is not None

    info = DocxInfo()
    for s in d.sections:
        mm = lambda v: round((v or 0) / EMU_PER_MM, 1)  # noqa: E731
        info.sections.append(
            SectionInfo(
                width_mm=mm(s.page_width),
                height_mm=mm(s.page_height),
                left_mm=mm(s.left_margin),
                right_mm=mm(s.right_margin),
                top_mm=mm(s.top_margin),
                bottom_mm=mm(s.bottom_margin),
                gutter_mm=mm(s.gutter),
                mirrored=mirrored,
            )
        )

    for p in d.paragraphs:
        text = p.text
        chain = list(_style_chain(p.style))
        # paragraph-level properties: direct, then style chain, then defaults
        spacing = _spacing(p._p.pPr)
        font = size = None
        for st in chain:
            spacing = spacing or _spacing(st.element.pPr)
            font = font or _rfonts_name(st.element.rPr, theme)
            size = size or _sz(st.element.rPr)
        spacing = spacing or default_spacing
        p_font = font or default_font
        p_size = size or default_size
        # run-level overrides, weighted by characters
        fc: Counter = Counter()
        sc: Counter = Counter()
        for r in p.runs:
            n = sum(1 for c in r.text if not c.isspace())
            if not n:
                continue
            rpr = r._r.rPr
            rs = None
            if r.style is not None and r.style.name != "Default Paragraph Font":
                rs = r.style.element.rPr
            fc[_rfonts_name(rpr, theme) or _rfonts_name(rs, theme) or p_font] += n
            sc[_sz(rpr) or _sz(rs) or p_size] += n
        info.paragraphs.append(
            ParaInfo(
                text=text,
                style=p.style.name if p.style is not None else "",
                font=fc.most_common(1)[0][0] if fc else p_font,
                size_pt=sc.most_common(1)[0][0] if sc else p_size,
                spacing_rule=spacing[0],
                spacing_value=spacing[1],
            )
        )
    return info


# ---------------------------------------------------------------- LibreOffice conversion


def soffice_binary() -> str | None:
    for name in ("soffice", "libreoffice"):
        b = shutil.which(name)
        if b:
            return b
    return None


def convert_to_pdf(path: str, outdir: str | None = None, timeout: int = 180) -> str:
    """Render a DOCX to PDF with LibreOffice headless; returns the PDF path."""
    binary = soffice_binary()
    if binary is None:
        raise ConversionError("LibreOffice (soffice) is not installed; DOCX files cannot be rendered.")
    outdir = outdir or tempfile.mkdtemp(prefix="etdcheck-docx-")
    profile = tempfile.mkdtemp(prefix="etdcheck-lo-")  # isolated profile: parallel runs do not lock each other
    try:
        proc = subprocess.run(
            [
                binary,
                f"-env:UserInstallation=file://{profile}",
                "--headless",
                "--norestore",
                "--convert-to",
                "pdf:writer_pdf_Export",
                "--outdir",
                outdir,
                path,
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, "HOME": profile},
        )
    except subprocess.TimeoutExpired as exc:
        raise ConversionError(f"LibreOffice timed out after {timeout} s") from exc
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    pdf = Path(outdir) / (Path(path).stem + ".pdf")
    if not pdf.exists():
        raise ConversionError(f"LibreOffice could not convert the file: {(proc.stderr or proc.stdout).strip()[:300]}")
    return str(pdf)


def load_docx(path: str, outdir: str | None = None) -> Document:
    pdf = convert_to_pdf(path, outdir)
    doc = load_pdf(pdf)
    doc.path = path
    doc.source_format = "docx"
    doc.rendered_pdf = pdf
    doc.notes.append(RENDER_NOTE)
    try:
        doc.docx = read_docx(path)
    except Exception as exc:  # declared settings are a bonus; the rendering still gets checked
        doc.notes.append(f"Declared DOCX settings could not be read ({type(exc).__name__}); rendered layout only.")
    return doc
