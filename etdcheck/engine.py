"""Run a profile over a Document and build a Report."""

from __future__ import annotations

import re
import traceback
from pathlib import Path

from . import __version__
from .extract import load
from .extract.model import Document
from .extract.structure import detect
from .profile import PROGRAMMES, Profile, RuleSpec, load_profile
from .report import Report, Result
from .rules import REGISTRY, Context


def _result(spec: RuleSpec, status: str, message: str, measured=None, evidence=None) -> Result:
    return Result(
        rule=spec.id,
        clause=spec.clause,
        category=spec.category,
        severity=spec.severity,
        status=status,
        message=message,
        measured=measured or {},
        evidence=evidence or [],
    )


def translate_clauses(message: str, mapping: dict[str, str]) -> str:
    """Rule code cites 2024 clause numbers in its messages; another edition maps them to its own (one pass)."""
    if not mapping:
        return message
    keys = sorted(mapping, key=len, reverse=True)
    pat = re.compile(r"(?<![\d.])(" + "|".join(re.escape(k) for k in keys) + r")(?![\d])")
    return pat.sub(lambda m: mapping[m.group(1)], message)


def run_rule(spec: RuleSpec, ctx: Context) -> Result:
    if ctx.programme and spec.applies and PROGRAMMES[ctx.programme] not in spec.applies:
        return _result(spec, "na", f"Does not apply to {ctx.programme.replace('_', ' ')}.")
    if spec.check == "manual":
        return _result(spec, "manual", f"Please confirm: {spec.text}")
    fn = REGISTRY.get(spec.id)
    if fn is None:
        return _result(spec, "not_implemented", f"Not yet implemented ({spec.check} check): {spec.text}")
    if ctx.doc.scanned:
        return _result(spec, "not_checkable", "Scanned (image-only) PDF: text and layout cannot be read; OCR support is planned.")
    try:
        out = fn(ctx, spec)
    except Exception as exc:  # a bug in one rule must not sink the report
        return _result(spec, "engine_error", f"{type(exc).__name__}: {exc}", {"trace": traceback.format_exc(limit=3)})
    if out.status:
        status = out.status
    elif out.ok:
        status = "pass"
    else:
        status = "fail" if spec.severity == "error" else "warning"
    return _result(spec, status, out.message, out.measured, out.evidence)


def check_document(doc: Document, profile: Profile, programme: str | None = None, only: set[str] | None = None, llm=None) -> Report:
    if programme is not None and programme not in PROGRAMMES:
        raise ValueError(f"Unknown programme {programme!r}; choose from {', '.join(PROGRAMMES)}")
    st = detect(doc)
    ctx = Context(doc=doc, structure=st, programme=programme, llm=llm)
    if profile.kind == "proposal":
        from .rules.proposal import adapt_structure

        adapt_structure(ctx)
    results = [run_rule(spec, ctx) for spec in profile.rules if not only or spec.id in only]
    for r in results:
        r.message = translate_clauses(r.message, profile.message_clauses)
    structure = st.to_dict()
    return Report(
        file=Path(doc.path).name,
        profile=profile.id,
        programme=programme,
        engine_version=__version__,
        pages=doc.page_count,
        scanned=doc.scanned,
        structure=structure,
        results=results,
        source_format=doc.source_format,
        notes=list(doc.notes) + ([f"LLM second opinion for DEC-03 and LNG-04: {llm.model} at {llm.base_url}"] if llm else []),
    )


def check_file(
    path: str | Path, profile: str | Profile = "unza-2024", programme: str | None = None, only: set[str] | None = None, llm=None
) -> Report:
    prof = load_profile(profile) if isinstance(profile, str) else profile
    return check_document(load(path), prof, programme, only, llm)


def check_file_profiles(path: str | Path, profiles: list[str], programme: str | None = None, llm=None) -> list[Report]:
    """Read a file once and check it against several editions (the repository batch run, FR-48)."""
    doc = load(path)
    return [check_document(doc, load_profile(p), programme, None, llm) for p in profiles]
