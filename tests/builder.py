"""Builds small synthetic theses with PyMuPDF so every rule has a passing and a failing fixture.

The default ``Spec`` complies with every rule implemented so far; each test changes one
field to break exactly one requirement. Layout (default):

  title, copyright, declaration, abstract, acknowledgements, contents, list of tables,
  list of figures, abbreviations | 6 chapter pages (one chapter each; Results carries a ruled
  table and a figure, both with "Source:" lines) | references | Appendix A, Appendix B

The contents page and the lists carry real printed page numbers, computed from the plan.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from etdcheck.extract.model import mm_to_pt
from etdcheck.extract.pdf import int_to_roman

WORDS = (
    "the study examined how postgraduate students prepare theses and dissertations for examination "
    "and whether formatting requirements in the regulations are understood and applied consistently "
    "across schools data were collected from repositories surveys and interviews with examiners"
).split()

PAGE_SIZES = {"a4": (210.0, 297.0), "letter": (215.9, 279.4)}
NUM_WORDS = "ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN".split()

PRELIMS = [
    "title",
    "copyright",
    "declaration",
    "abstract",
    "acknowledgements",
    "contents",
    "list_of_tables",
    "list_of_figures",
    "abbreviations",
]
CHAPTERS = ["INTRODUCTION", "LITERATURE REVIEW", "METHODOLOGY", "RESULTS", "DISCUSSION", "CONCLUSION AND RECOMMENDATIONS"]
CUMULATIVE_PRELIMS = ["title", "acknowledgements", "contents", "list_of_papers", "abbreviations", "abstract"]
CUMULATIVE_CHAPTERS = [
    "INTRODUCTION",
    "AIMS OF THE STUDY",
    "SUMMARIES OF INDIVIDUAL PAPERS",
    "METHODOLOGICAL CONSIDERATIONS",
    "DISCUSSION",
    "FUTURE WORK",
]
HEADINGS = {
    "declaration": "DECLARATION",
    "approval": "CERTIFICATE OF APPROVAL",
    "abstract": "ABSTRACT",
    "acknowledgements": "ACKNOWLEDGEMENTS",
    "contents": "TABLE OF CONTENTS",
    "list_of_tables": "LIST OF TABLES",
    "list_of_figures": "LIST OF FIGURES",
    "abbreviations": "LIST OF ABBREVIATIONS",
    "list_of_papers": "LIST OF PAPERS",
}
TABLE_CAPTION = "Table 1: Respondents by school"
FIGURE_CAPTION = "Figure 1: Conceptual framework"


@dataclass
class Spec:
    page_size: str = "a4"
    left_mm: float = 40
    right_mm: float = 25
    top_mm: float = 25
    bottom_mm: float = 25
    font: str = "tiro"  # PyMuPDF base-14 Times-Roman; "helv" = Helvetica
    size: float = 12
    line_spacing: float = 1.5  # body text
    prelim_style: str = "roman_lower"  # roman_lower | roman_upper | arabic | none
    main_style: str = "arabic"  # arabic | roman_lower | none
    number_from_bottom_mm: float = 20
    number_offset_mm: float = 0  # horizontal offset from page centre
    number_at_top: bool = False
    title_numbered: bool = False
    copyright_numbered: bool = False
    include_copyright: bool = True
    abstract_words: int = 300
    main_pages: int = 6
    skip_numbers_on: set[int] = field(default_factory=set)  # physical indices with no printed number
    main_restart_at: int | None = None  # physical index where Arabic numbering restarts at 1
    wide_page: int | None = None  # physical index whose text runs into the left margin
    letter_page: int | None = None  # physical index set to US Letter
    # --- session 04: structure
    prelims: list[str] | None = None  # order of preliminary pages (default PRELIMS)
    chapters: list[str] | None = None  # chapter titles (default CHAPTERS)
    chapter_style: str = "chapter"  # chapter -> "CHAPTER ONE: TITLE"; plain -> "TITLE"
    abstract_paragraphs: int = 1
    abstract_spacing: float = 1.15  # Word "single"
    abstract_pages: int = 1  # 2 -> the abstract fills page one and runs onto a second page
    abstract_after_main: bool = False  # abstract placed after the first main-text page
    references: bool = True
    appendices: list[str] = field(default_factory=lambda: ["A", "B"])
    appendices_before_refs: bool = False
    appendix_numbered: bool = True  # print page numbers on appendix pages
    appendix_restart: bool = False  # appendix pages numbered from 1 again
    table: bool = True
    table_source: bool = True
    figure: bool = True
    figure_source: bool = True
    percent_in_text: bool = False  # "45%" instead of "45 percent" in a paragraph
    toc_offset: int = 0  # added to the printed page of the Chapter Two entry in the contents
    lof_offset: int = 0  # added to the printed page of the Figure 1 entry in the list of figures
    cumulative: bool = False  # PhD by cumulative publications layout (s26)
    drop_chapter: str | None = None  # remove one chapter title from the plan
    # --- session 05: title page, copyright, declaration, abstract heading
    title: str = "AUTOMATIC VERIFICATION OF THESIS FORMAT"
    title_tops_cm: tuple = (6, 10, 16, 23)  # title, by + name, statement, university + date
    title_offset_mm: float = 0  # horizontal shift of the title lines
    title_width_mm: float | None = None  # wrap width of the title block (None = text area)
    title_left: bool = False  # title lines flush left instead of centred (session 06)
    by_line: bool = True
    name: str = "Jane Banda"
    statement: str = (
        "A Dissertation submitted to the University of Zambia in partial fulfilment of the requirements "
        "for the award of the degree of Master of Science in Computer Science"
    )
    university: str = "The University of Zambia"
    date: str = "May, 2024"
    copyright_text: str = "© 2024 by Jane Banda. All rights reserved."
    copyright_at_top: bool = False
    declaration_text: str = (
        "I, Jane Banda, declare that this dissertation represents my own work and that it has not previously been "
        "submitted for a degree, diploma or other qualification at this or another university."
    )
    declaration_signature: bool = True
    abstract_header: bool = True  # title and author under the ABSTRACT heading (25.7(b))
    # --- session 05: referencing and language
    ref_style: str = "harvard"  # harvard | numeric | mixed
    ref_order: tuple = ("Banda", "Mwale", "Phiri")
    uncited_reference: bool = False  # adds "Zulu (2019)", never cited
    missing_reference: bool = False  # cites "Tembo (2017)", which has no entry
    us_spellings: bool = False
    imperial_units: bool = False
    words_and_figures: bool = False  # "ten (10)"
    small_digits: bool = False  # numbers up to ten as figures in running text
    quote_style: str = "single"  # single | double | stop_outside


# ------------------------------------------------------------------ drawing helpers


class Writer:
    def __init__(self, page, spec: Spec, left_mm: float | None = None):
        self.page = page
        self.spec = spec
        self.left = mm_to_pt(spec.left_mm if left_mm is None else left_mm)
        self.right = page.rect.width - mm_to_pt(spec.right_mm)
        self.bottom = page.rect.height - mm_to_pt(spec.bottom_mm)
        self.font = pymupdf.Font(spec.font)
        self.y = mm_to_pt(spec.top_mm)

    def text(self, x, y, s, bold=False, size=None):
        self.page.insert_text((x, y), s, fontname="tibo" if bold else self.spec.font, fontsize=size or self.spec.size)

    def heading(self, s: str):
        fs = self.spec.size
        w = pymupdf.get_text_length(s, fontname="tibo", fontsize=fs)
        self.y += fs
        self.text((self.page.rect.width - w) / 2, self.y, s, bold=True)
        self.y += fs

    def line(self, s: str, bold: bool = False):
        self.y += self.spec.size * self.spec.line_spacing
        self.text(self.left, self.y, s, bold=bold)

    def para(self, words, n_words: int | None = None, spacing: float | None = None, stop_at_bottom=True) -> int:
        """Justified-looking paragraph (left-aligned lines filled to the measure). Returns words written."""
        lh = self.spec.size * (spacing or self.spec.line_spacing)
        written, line = 0, []
        self.y += lh * 0.5
        for w in words:
            if n_words is not None and written >= n_words:
                break
            trial = " ".join(line + [w])
            if self.font.text_length(trial, fontsize=self.spec.size) > self.right - self.left:
                if self.y + lh > self.bottom and stop_at_bottom:
                    return written
                self.y += lh
                self.text(self.left, self.y, " ".join(line))
                line = []
            line.append(w)
            written += 1
        if line and self.y + lh <= self.bottom:
            self.y += lh
            self.text(self.left, self.y, " ".join(line))
        return written

    def sentence(self, s: str):
        self.para(iter(s.split()), None)


def _number(page, spec: Spec, text: str):
    fs = spec.size
    w = pymupdf.get_text_length(text, fontname=spec.font, fontsize=fs)
    x = page.rect.width / 2 - w / 2 + mm_to_pt(spec.number_offset_mm)
    y = mm_to_pt(12) + fs if spec.number_at_top else page.rect.height - mm_to_pt(spec.number_from_bottom_mm)
    page.insert_text((x, y), text, fontname=spec.font, fontsize=fs)


def _fmt(style: str, value: int) -> str | None:
    if style == "arabic":
        return str(value)
    if style == "roman_lower":
        return int_to_roman(value)
    if style == "roman_upper":
        return int_to_roman(value).upper()
    return None


def _chapter_heading(spec: Spec, k: int, title: str) -> str:
    return title if spec.chapter_style == "plain" else f"CHAPTER {NUM_WORDS[k]}: {title}"


def _table(w: Writer, source: bool):
    w.line(TABLE_CAPTION, bold=True)
    x0, x1 = w.left, w.left + 300
    top = w.y + 6
    rows = [("School", "Respondents", "Share"), ("Education", "40", "45%"), ("Natural Sciences", "30", "34%"), ("Law", "18", "21%")]
    rh = 18
    for r, row in enumerate(rows):
        y = top + r * rh
        for c, cell in enumerate(row):
            w.text(x0 + 4 + c * 100, y + 13, cell)
    for r in range(len(rows) + 1):
        w.page.draw_line((x0, top + r * rh), (x1, top + r * rh), width=0.6)
    for c in range(4):
        w.page.draw_line((x0 + c * 100, top), (x0 + c * 100, top + len(rows) * rh), width=0.6)
    w.y = top + len(rows) * rh
    if source:
        w.line("Source: Field data (2024)")


def _figure(w: Writer, source: bool):
    top = w.y + 10
    w.page.draw_rect(pymupdf.Rect(w.left + 40, top, w.left + 260, top + 90), width=1)
    w.page.draw_rect(pymupdf.Rect(w.left + 60, top + 20, w.left + 140, top + 60), width=0.8)
    w.y = top + 90
    w.line(FIGURE_CAPTION, bold=True)
    if source:
        w.line("Source: Author (2024)")


def _centred(page, spec: Spec, top_cm: float, text: str, offset_mm: float = 0, width_mm: float | None = None, left: bool = False) -> float:
    """Centred, wrapped block whose first line's top is at top_cm; returns the y of the last baseline."""
    fs = spec.size
    maxw = mm_to_pt(width_mm or (PAGE_SIZES[spec.page_size][0] - spec.left_mm - spec.right_mm))
    lines, cur = [], []
    for word in text.split():
        trial = " ".join(cur + [word])
        if cur and pymupdf.get_text_length(trial, fontname=spec.font, fontsize=fs) > maxw:
            lines.append(" ".join(cur))
            cur = []
        cur.append(word)
    if cur:
        lines.append(" ".join(cur))
    y = mm_to_pt(top_cm * 10) + 0.8 * fs
    for k, ln in enumerate(lines):
        tw = pymupdf.get_text_length(ln, fontname=spec.font, fontsize=fs)
        # centred on the text area between the margins (as Word does), so the binding margin is kept
        x = mm_to_pt(spec.left_mm) + (0 if left else (maxw - tw) / 2) + mm_to_pt(offset_mm)
        page.insert_text((x, y + k * fs * 1.5), ln, fontname=spec.font, fontsize=fs)
    return y + (len(lines) - 1) * fs * 1.5


def _title_page(page, spec: Spec):
    t_title, t_by, t_stmt, t_foot = spec.title_tops_cm
    _centred(page, spec, t_title, spec.title, spec.title_offset_mm, width_mm=spec.title_width_mm, left=spec.title_left)
    if spec.by_line:
        _centred(page, spec, t_by, "by")
        _centred(page, spec, t_by + 0.8, spec.name)
    else:
        _centred(page, spec, t_by, spec.name)
    if spec.statement:
        _centred(page, spec, t_stmt, spec.statement)
    _centred(page, spec, t_foot, spec.university)
    _centred(page, spec, t_foot + 0.8, spec.date)


CITED = {"Banda": 2021, "Mwale": 2020, "Phiri": 2018, "Zulu": 2019}
REFERENCE_TEXT = {
    "Banda": "Banda, J. (2021) Thesis formatting in Zambian universities. Lusaka: UNZA Press.",
    "Mwale": "Mwale, K. (2020) Supervision in Africa. Higher Education, 9(1), pp. 33-48.",
    "Phiri": "Phiri, L. (2018) Digital libraries and theses. Journal of Libraries, 4(2), pp. 1-20.",
    "Zulu": "Zulu, M. (2019) Repositories and open access. Lusaka: DataLab.",
}


def _ref_names(spec: Spec) -> list[str]:
    names = list(spec.ref_order)
    if spec.uncited_reference:
        names.append("Zulu")
    return names


def _citation_sentences(spec: Spec, i: int) -> list[str]:
    """Sentences added to main-text page i (citations and the language knobs)."""
    numbers = {n: k + 1 for k, n in enumerate(_ref_names(spec))}
    style = spec.ref_style
    if style == "mixed":
        style = "numeric" if i % 2 else "harvard"
    # vary the wording per page: identical lines at the same place on every page look like running headers
    adj = ["earlier", "recent", "related", "regional", "national", "comparative", "further", "other"][i % 8]
    if style == "numeric":
        out = [
            f"This {adj} view is supported by work [{numbers['Banda']}] and by studies [{numbers['Mwale']}], while similar {adj} findings were reported in [{numbers['Phiri']}]."
        ]
    else:
        out = [
            f"This {adj} view is supported by work (Banda, 2021; Mwale, 2020) and by studies of supervision.",
            f"Phiri (2018) reported similar {adj} findings for theses in digital libraries.",
        ]
    if i == 0:
        if spec.missing_reference:
            out.append("A further survey of regulations has been reported (Tembo, 2017) for other universities in the region.")
        if spec.us_spellings:
            out.append(
                "The center analyzed the behavior of students and their color preferences, and the behavior of examiners was modeled "
                "with favorable results; the labeled data and the behavior of the center were analyzed again in the program."
            )
        if spec.imperial_units:
            out.append("The campus covers 25 acres and lies about 12 miles from the city centre of Lusaka in Zambia.")
        if spec.words_and_figures:
            out.append("A total of ten (10) schools and twenty (20) departments took part in the survey of thesis formatting.")
        if spec.small_digits:
            out.append(
                "The sample included 3 schools, 4 departments, 2 libraries, 5 examiners, 6 supervisors and 7 students who answered every question of the survey."
            )
        # straight quotes: the base-14 Times font used here cannot draw curly ones
        q = {"single": ("'", "'", "."), "double": ('"', '"', "."), "stop_outside": ("'", "'", "outside")}[spec.quote_style]
        for _k in range(3):
            if q[2] == "outside":
                out.append(
                    f"One examiner said the guidelines were {q[0]}clear and easy to follow in every school{q[1]}. Another agreed with this view."
                )
            else:
                out.append(
                    f"One examiner said the guidelines were {q[0]}clear and easy to follow in every school.{q[1]} Another agreed with this view."
                )
    return out


# ------------------------------------------------------------------ plan


def _plan(spec: Spec) -> list[dict]:
    prelims = list(spec.prelims or (CUMULATIVE_PRELIMS if spec.cumulative else PRELIMS))
    if not spec.include_copyright and "copyright" in prelims:
        prelims.remove("copyright")
    chapters = list(spec.chapters or (CUMULATIVE_CHAPTERS if spec.cumulative else CHAPTERS))
    if spec.drop_chapter:
        chapters.remove(spec.drop_chapter)
    abstract_late = spec.abstract_after_main
    if abstract_late and "abstract" in prelims:
        prelims.remove("abstract")
    plan: list[dict] = []
    for kind in prelims:
        if kind == "abstract":
            plan += [{"kind": "abstract", "part": i} for i in range(spec.abstract_pages)]
        else:
            plan.append({"kind": kind})
    n_main = max(spec.main_pages, len(chapters))
    starts = {int(k * n_main / len(chapters)): k for k in range(len(chapters))}
    for i in range(n_main):
        k = starts.get(i)
        plan.append({"kind": "main", "i": i, "chapter": k, "title": chapters[k] if k is not None else None})
        if abstract_late and i == 0:
            plan.append({"kind": "abstract", "part": 0, "late": True})
    end = []
    if spec.references:
        end.append({"kind": "references"})
    apps = [{"kind": "appendix", "id": a} for a in spec.appendices]
    if spec.appendices_before_refs:
        end = apps + end
    else:
        end = end + apps
    plan += end
    # printed numbers
    roman, arabic, in_main = 1, 1, False
    for idx, item in enumerate(plan):
        if item["kind"] == "main":
            in_main = True
            if spec.main_restart_at == idx:
                arabic = 1
        if not in_main:
            item["value"], item["style"] = roman, spec.prelim_style
            roman += 1
        else:
            if item["kind"] == "appendix" and spec.appendix_restart and item["id"] == spec.appendices[0]:
                arabic = 1
            item["value"], item["style"] = arabic, spec.main_style
            arabic += 1
        item["label"] = _fmt(item["style"], item["value"])
    for item in plan:
        if item["kind"] == "title":
            item["print"] = spec.title_numbered
        elif item["kind"] == "copyright":
            item["print"] = spec.copyright_numbered
        elif item["kind"] == "appendix":
            item["print"] = spec.appendix_numbered
        else:
            item["print"] = True
    return plan


def _results_index(plan: list[dict]) -> int:
    mains = [i for i, it in enumerate(plan) if it["kind"] == "main"]
    for i in mains:
        if plan[i].get("title") == "RESULTS":
            return i
    return mains[-1]


def build(path: Path, spec: Spec | None = None) -> Path:
    spec = spec or Spec()
    plan = _plan(spec)
    doc = pymupdf.open()
    w_mm, h_mm = PAGE_SIZES[spec.page_size]
    words = itertools.cycle(WORDS)
    res_idx = _results_index(plan)
    label_of = {i: it["label"] for i, it in enumerate(plan)}
    chap_k = 0
    for idx, item in enumerate(plan):
        pw, ph = (215.9, 279.4) if spec.letter_page == idx else (w_mm, h_mm)
        page = doc.new_page(width=mm_to_pt(pw), height=mm_to_pt(ph))
        kind = item["kind"]
        w = Writer(page, spec, left_mm=spec.left_mm - 15 if spec.wide_page == idx else None)
        if kind == "title":
            _title_page(page, spec)
        elif kind == "copyright":
            _centred(page, spec, 3.0 if spec.copyright_at_top else 14.5, spec.copyright_text)
        elif kind == "approval":
            w.heading("CERTIFICATE OF APPROVAL")
            w.sentence("This dissertation of Jane Banda is approved as fulfilling the requirements for the award of the degree.")
        elif kind == "abstract":
            if item["part"] == 0:
                w.heading("ABSTRACT")
                if spec.abstract_header:
                    for t in (spec.title, spec.name):
                        tw = pymupdf.get_text_length(t, fontname="tibo", fontsize=spec.size)
                        w.y += spec.size * 1.3
                        w.text((page.rect.width - tw) / 2, w.y, t, bold=True)
                    w.y += spec.size * 0.5
            if spec.abstract_pages > 1 and item["part"] == 0:
                w.para(words, None, spacing=spec.abstract_spacing)
            elif spec.abstract_pages > 1:
                w.para(words, 40, spacing=spec.abstract_spacing)
            else:
                n = spec.abstract_words
                parts = spec.abstract_paragraphs
                for k in range(parts):
                    share = n // parts + (1 if k < n % parts else 0)
                    w.para(words, share, spacing=spec.abstract_spacing)
                    w.y += spec.size * 0.8 if parts > 1 else 0
        elif kind == "contents":
            w.heading("TABLE OF CONTENTS")
            entries = []
            for i, it in enumerate(plan):
                if it["kind"] in HEADINGS and it["kind"] != "contents" and i > idx and not (it["kind"] == "abstract" and it.get("part")):
                    entries.append((HEADINGS[it["kind"]], label_of[i]))
                elif it["kind"] == "main" and it.get("title"):
                    k = sum(1 for j in range(i) if plan[j]["kind"] == "main" and plan[j].get("title"))
                    lab = label_of[i]
                    if k == 1 and spec.toc_offset and lab and lab.isdigit():
                        lab = str(int(lab) + spec.toc_offset)
                    entries.append((_chapter_heading(spec, k, it["title"]), lab))
                elif it["kind"] == "references":
                    entries.append(("REFERENCES", label_of[i]))
                elif it["kind"] == "appendix":
                    entries.append((f"APPENDIX {it['id']}: QUESTIONNAIRE", label_of[i]))
            for title, lab in entries:
                w.line(f"{title} ........................ {lab or ''}".rstrip())
        elif kind in ("list_of_tables", "list_of_figures"):
            w.heading(HEADINGS[kind])
            if kind == "list_of_tables" and spec.table:
                w.line(f"{TABLE_CAPTION} ........................ {label_of[res_idx]}")
            if kind == "list_of_figures" and spec.figure:
                lab = label_of[res_idx]
                if spec.lof_offset and lab and lab.isdigit():
                    lab = str(int(lab) + spec.lof_offset)
                w.line(f"{FIGURE_CAPTION} ........................ {lab}")
        elif kind == "abbreviations":
            w.heading("LIST OF ABBREVIATIONS")
            for ab, full in (("DRGS", "Directorate of Research and Graduate Studies"), ("ETD", "Electronic Thesis and Dissertation")):
                w.line(f"{ab}      {full}")
        elif kind == "list_of_papers":
            w.heading("LIST OF PAPERS")
            for i in range(1, 4):
                w.line(f"Paper {int_to_roman(i).upper()}: Banda J. (2023) A study of thesis formatting, part {i}.")
        elif kind == "declaration":
            w.heading(HEADINGS[kind])
            w.sentence(spec.declaration_text)
            if spec.declaration_signature:
                w.y += spec.size * 2
                w.line("Signature: ..............................      Date: ..............................")
        elif kind == "acknowledgements":
            w.heading(HEADINGS[kind])
            w.para(words, 120)
        elif kind == "main":
            if item.get("title"):
                w.heading(_chapter_heading(spec, chap_k, item["title"]))
                chap_k += 1
            w.para(words, 20 + 9 * item["i"])
            for sent in _citation_sentences(spec, item["i"]):
                w.sentence(sent)
            if idx == res_idx and (spec.table or spec.figure):
                w.para(words, 40)
                if spec.table:
                    _table(w, spec.table_source)
                pct, pct2, pct3 = ("45%", "30%", "25%") if spec.percent_in_text else ("45 percent", "30 percent", "25 percent")
                w.sentence(
                    f"About {pct} of the respondents from the School of Education agreed that the formatting requirements were clear and consistently applied."
                )
                # three signs: LNG-07 fails on 3 or more (decision December 16, 2026)
                w.sentence(f"A further {pct2} were unsure about the margins, while the remaining {pct3} said the rules were unclear.")
                if spec.figure:
                    _figure(w, spec.figure_source)
            w.para(words)
        elif kind == "references":
            w.heading("REFERENCES")
            for k, name in enumerate(_ref_names(spec)):
                ref = REFERENCE_TEXT[name]
                w.line(f"[{k + 1}] {ref}" if spec.ref_style == "numeric" else ref)
                w.y += spec.size * 0.6
        elif kind == "appendix":
            w.heading(f"APPENDIX {item['id']}: QUESTIONNAIRE" if item["id"] else "APPENDIX")  # "" = unlettered heading
            w.para(words, 150)
        if item["label"] and item["print"] and idx not in spec.skip_numbers_on:
            _number(page, spec, item["label"])
    doc.save(path)
    doc.close()
    return path
