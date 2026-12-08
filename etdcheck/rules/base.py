"""Rule registry and helpers. One function per rule id; text/params/severity come from YAML."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from ..extract.model import Document, Page
from ..extract.structure import Structure
from ..profile import RuleSpec
from ..report import Evidence

REGISTRY: dict[str, Callable[[Context, RuleSpec], Outcome]] = {}


def rule(*ids: str):
    """Register a function as the implementation of one or more rule ids."""

    def deco(fn):
        for rid in ids:
            if rid in REGISTRY:
                raise ValueError(f"Rule {rid} registered twice")
            REGISTRY[rid] = fn
        return fn

    return deco


@dataclass
class Context:
    doc: Document
    structure: Structure
    programme: str | None = None
    cache: dict = field(default_factory=dict)  # shared parses (reference list, citations) across rules
    llm: object | None = None  # optional etdcheck.llm.LLMClient (FR-47); never set by the web service


@dataclass
class Outcome:
    ok: bool | None  # True pass, False violation, None = see status
    message: str
    measured: dict = field(default_factory=dict)
    evidence: list[Evidence] = field(default_factory=list)
    status: str | None = None  # explicit status for na / not_checkable


def passed(message: str, **measured) -> Outcome:
    return Outcome(True, message, measured)


def failed(message: str, evidence: list[Evidence] | None = None, **measured) -> Outcome:
    return Outcome(False, message, measured, evidence or [])


def not_checkable(message: str, **measured) -> Outcome:
    return Outcome(None, message, measured, status="not_checkable")


def not_applicable(message: str) -> Outcome:
    return Outcome(None, message, status="na")


def ev(page: Page, bbox=None, note: str = "") -> Evidence:
    return Evidence(page_index=page.index, page_label=page.label, bbox=list(bbox) if bbox else None, note=note)


def page_list(pages: list[Page], limit: int = 10) -> str:
    labels = [p.label for p in pages[:limit]]
    return ", ".join(labels) + (f" and {len(pages) - limit} more" if len(pages) > limit else "")
