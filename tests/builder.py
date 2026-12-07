"""Builds tiny synthetic theses with PyMuPDF so every rule has a passing and a failing fixture.

The default ``Spec`` complies with every rule implemented so far; each test changes one
field to break exactly one requirement.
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


@dataclass
class Spec:
    page_size: str = "a4"
    left_mm: float = 40
    right_mm: float = 25
    top_mm: float = 25
    bottom_mm: float = 25
    font: str = "tiro"  # PyMuPDF base-14 Times-Roman; "helv" = Helvetica
    size: float = 12
    line_spacing: float = 1.5
    prelim_style: str = "roman_lower"  # roman_lower | roman_upper | arabic | none
    main_style: str = "arabic"  # arabic | roman_lower | none
    number_from_bottom_mm: float = 20
    number_offset_mm: float = 0  # horizontal offset from page centre
    number_at_top: bool = False
    title_numbered: bool = False
    copyright_numbered: bool = False
    include_copyright: bool = True
    abstract_words: int = 300
    main_pages: int = 5
    skip_numbers_on: set[int] = field(default_factory=set)  # physical indices with no printed number
    main_restart_at: int | None = None  # physical index where Arabic numbering restarts at 1
    wide_page: int | None = None  # physical index whose text runs into the left margin
    letter_page: int | None = None  # physical index set to US Letter


def _fill(page, spec: Spec, start_y: float, words, n_words: int | None = None, left_mm: float | None = None):
    left = mm_to_pt(spec.left_mm if left_mm is None else left_mm)
    right = page.rect.width - mm_to_pt(spec.right_mm)
    bottom = page.rect.height - mm_to_pt(spec.bottom_mm)
    lh = spec.size * spec.line_spacing
    font = pymupdf.Font(spec.font)
    y = start_y + spec.size
    written = 0
    line: list[str] = []
    for w in words:
        if n_words is not None and written >= n_words:
            break
        trial = " ".join(line + [w])
        if font.text_length(trial, fontsize=spec.size) > right - left:
            page.insert_text((left, y), " ".join(line), fontname=spec.font, fontsize=spec.size)
            y += lh
            line = []
            if y > bottom:
                return written
        line.append(w)
        written += 1
    if line and y <= bottom:
        page.insert_text((left, y), " ".join(line), fontname=spec.font, fontsize=spec.size)
    return written


def _heading(page, spec: Spec, text: str) -> float:
    y = mm_to_pt(spec.top_mm) + spec.size
    width = pymupdf.get_text_length(text, fontname="tibo", fontsize=spec.size)
    page.insert_text(((page.rect.width - width) / 2, y), text, fontname="tibo", fontsize=spec.size)
    return y + spec.size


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


def build(path: Path, spec: Spec | None = None) -> Path:
    spec = spec or Spec()
    doc = pymupdf.open()
    w_mm, h_mm = PAGE_SIZES[spec.page_size]
    words = itertools.cycle(WORDS)
    plan = ["title"] + (["copyright"] if spec.include_copyright else []) + ["declaration", "abstract", "acknowledgements", "contents"]
    plan += [f"main{i}" for i in range(spec.main_pages)]
    roman = 1
    arabic = 1
    for idx, kind in enumerate(plan):
        pw, ph = (215.9, 279.4) if spec.letter_page == idx else (w_mm, h_mm)
        page = doc.new_page(width=mm_to_pt(pw), height=mm_to_pt(ph))
        if kind == "title":
            for top_cm, text in (
                (6, "AUTOMATIC VERIFICATION OF THESIS FORMAT"),
                (10, "by"),
                (12, "Jane Banda"),
                (23, "The University of Zambia"),
            ):
                y = mm_to_pt(top_cm * 10)
                tw = pymupdf.get_text_length(text, fontname=spec.font, fontsize=spec.size)
                page.insert_text(((page.rect.width - tw) / 2, y), text, fontname=spec.font, fontsize=spec.size)
            page.insert_text((page.rect.width / 2 - 30, mm_to_pt(250)), "May, 2024", fontname=spec.font, fontsize=spec.size)
            label = _fmt(spec.prelim_style, roman) if spec.title_numbered else None
            roman += 1
        elif kind == "copyright":
            text = "© 2024 by Jane Banda. All rights reserved."
            tw = pymupdf.get_text_length(text, fontname=spec.font, fontsize=spec.size)
            page.insert_text(((page.rect.width - tw) / 2, page.rect.height / 2), text, fontname=spec.font, fontsize=spec.size)
            label = _fmt(spec.prelim_style, roman) if spec.copyright_numbered else None
            roman += 1
        elif kind == "abstract":
            y = _heading(page, spec, "ABSTRACT")
            _fill(page, spec, y, words, spec.abstract_words)
            label = _fmt(spec.prelim_style, roman)
            roman += 1
        elif kind in ("declaration", "acknowledgements", "contents"):
            heading = {"declaration": "DECLARATION", "acknowledgements": "ACKNOWLEDGEMENTS", "contents": "TABLE OF CONTENTS"}[kind]
            y = _heading(page, spec, heading)
            if kind == "contents":
                for i, entry in enumerate(["CHAPTER ONE: INTRODUCTION", "CHAPTER TWO: LITERATURE REVIEW", "REFERENCES"]):
                    page.insert_text(
                        (mm_to_pt(spec.left_mm), y + 30 + i * 18),
                        f"{entry} ........................ {i * 10 + 1}",
                        fontname=spec.font,
                        fontsize=spec.size,
                    )
            else:
                _fill(page, spec, y, words, 120)
            label = _fmt(spec.prelim_style, roman)
            roman += 1
        else:
            i = int(kind[4:])
            if spec.main_restart_at == idx:
                arabic = 1
            y = _heading(page, spec, "CHAPTER ONE: INTRODUCTION") if i == 0 else mm_to_pt(spec.top_mm)
            _fill(page, spec, y, words, left_mm=spec.left_mm - 15 if spec.wide_page == idx else None)
            label = _fmt(spec.main_style, arabic)
            arabic += 1
        if label and idx not in spec.skip_numbers_on:
            _number(page, spec, label)
    doc.save(path)
    doc.close()
    return path
