"""Extractors: file -> Document."""

from __future__ import annotations

from pathlib import Path

from .model import Document
from .pdf import load_pdf


class UnsupportedFormat(ValueError):
    pass


def load(path: str | Path) -> Document:
    path = str(path)
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        return load_pdf(path)
    if suffix == ".docx":
        raise UnsupportedFormat(
            "DOCX support (LibreOffice conversion + python-docx styles) arrives in a later version; export to PDF for now."
        )
    raise UnsupportedFormat(f"Unsupported file type: {suffix or 'none'}")
