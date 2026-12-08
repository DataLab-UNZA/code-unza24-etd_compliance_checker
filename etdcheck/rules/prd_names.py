"""Font-name normalisation shared by PRD-03 and the DOCX declared reading."""

from __future__ import annotations

import re


def font_family(font: str) -> str:
    f = font.split("+", 1)[-1]
    f = re.split(r"[,\-]", f, maxsplit=1)[0]
    f = re.sub(r"(PSMT|MT|PS)$", "", f)
    return re.sub(r"[^a-z0-9]", "", f.lower())


TNR = {"timesnewroman", "timesnewromanps"}
TNR_EQUIVALENTS = {"times", "timesroman", "nimbusromno9l", "nimbusroman", "texgyretermes", "liberationserif", "tinos", "stixtwotext"}


def is_times(family: str) -> bool:
    return family in TNR or family in TNR_EQUIVALENTS
