"""DOCX declared settings for the layout rules (PRD-01..06, ABS-04).

For a DOCX the rules first measure the LibreOffice rendering as for any PDF. ``with_declared``
then lets the settings the author declared in the file decide where they are more exact:
page size and margins from the section setup, body font/size/spacing from the paragraph and
style properties (character-weighted over body paragraphs). The rendered measurement is kept
under ``measured["rendered"]``. Margins are the exception: a declared margin can be fine while
a wide table or image still runs into it, so either reading failing fails the rule.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps

from .base import Context, Outcome, failed, passed
from .prd_names import font_family, is_times
from .spacing import SINGLE_MAX, describe, describe_abstract

A4 = (210.0, 297.0)


def with_declared(kind: str) -> Callable:
    def deco(fn):
        @wraps(fn)
        def wrapper(ctx: Context, spec) -> Outcome:
            out = fn(ctx, spec)
            info = getattr(ctx.doc, "docx", None)
            if info is None:
                return out
            judge = JUDGES[kind]
            declared = judge(info, spec, ctx)
            if declared is None:
                out.measured["declared"] = "not available"
                return out
            if out.status is not None and out.status != "not_checkable":
                return out
            rendered = {k: v for k, v in out.measured.items() if k != "declared"}
            if kind in ("left_margin", "other_margins") and out.ok is False and declared.ok:
                # content (tables, images) runs into a margin the file declares correctly
                declared = failed(
                    f"{declared.message} However, on the rendering {out.message[0].lower()}{out.message[1:]}",
                    out.evidence,
                    **declared.measured,
                )
            declared.measured["rendered"] = rendered
            declared.measured["source"] = "declared"
            if not declared.evidence:
                declared.evidence = out.evidence if declared.ok is False else []
            return declared

        return wrapper

    return deco


# ---------------------------------------------------------------- judges


def _page_size(info, spec, ctx):
    secs = info.sections
    if not secs:
        return None
    tol = spec.params["tolerance_mm"]
    bad = [
        (i, s)
        for i, s in enumerate(secs, 1)
        if abs(min(s.width_mm, s.height_mm) - A4[0]) > tol or abs(max(s.width_mm, s.height_mm) - A4[1]) > tol
    ]
    sizes = [f"{s.width_mm:g} x {s.height_mm:g} mm" for s in secs]
    if not bad:
        return passed(f"All {len(secs)} section(s) declare A4 paper.", declared_sizes=sizes)
    desc = "; ".join(f"section {i}: {s.width_mm:g} x {s.height_mm:g} mm" for i, s in bad)
    return failed(f"{len(bad)} of {len(secs)} section(s) declare a paper size other than A4 ({desc}).", declared_sizes=sizes)


def _margins_for(sides: tuple[str, ...], label: str, verb: str):
    def judge(info, spec, ctx):
        secs = [s for s in info.sections if s.height_mm >= s.width_mm]  # portrait; landscape pages are rotated material
        if not secs:
            return None
        min_mm, tol = spec.params["min_mm"], spec.params["tolerance_mm"]
        values = {
            "left": [s.binding_mm for s in secs],
            "right": [s.right_mm for s in secs],
            "top": [s.top_mm for s in secs],
            "bottom": [s.bottom_mm for s in secs],
        }
        measured = {f"declared_min_{side}_margin_mm": round(min(values[side]), 1) for side in sides}
        if any(s.gutter_mm for s in secs):
            measured["gutter_mm"] = max(s.gutter_mm for s in secs)
        if any(s.mirrored for s in secs):
            measured["mirrored_margins"] = True
        short = {side: round(min(values[side]), 1) for side in sides if min(values[side]) < min_mm - tol}
        if not short:
            return passed(f"{label} declared in the file {verb} at least {min_mm} mm in all {len(secs)} section(s).", **measured)
        desc = ", ".join(f"{side} {v} mm" for side, v in short.items())
        return failed(f"{label} declared in the file {verb} below {min_mm} mm ({desc}).", **measured)

    return judge


def _body_size(info, spec, ctx):
    size, share = info.dominant("size_pt")
    if size is None:
        return None
    target, tol = spec.params["body_size_pt"], spec.params["tolerance_pt"]
    m = {"declared_body_size_pt": size, "declared_share": round(share, 3), "body_paragraphs": len(info.body_paragraphs())}
    if abs(size - target) > tol:
        return failed(f"Body text is declared as {size:g} pt (on {share:.0%} of body-paragraph characters); {target} pt required.", **m)
    return passed(f"Body text is declared as {size:g} pt.", **m)


def _body_font(info, spec, ctx):
    font, share = info.dominant("font")
    if font is None:
        return None
    m = {"declared_font": font, "declared_share": round(share, 3)}
    if is_times(font_family(font)):
        return passed(f"Body text is declared in {font} ({share:.0%} of body-paragraph characters).", **m)
    return failed(f"Body text is declared in {font}; Times New Roman is preferred (25.6.2 says preferred, not required).", **m)


def _ratio_reading(paras, describe=describe):
    from collections import Counter

    c: Counter = Counter()
    for p in paras:
        r = p.spacing_ratio
        if r is not None:
            c[describe(r)] += p.n_chars
    total = sum(c.values())
    if not total:
        return None, 0.0, {}
    kind, n = c.most_common(1)[0]
    return kind, n / total, dict(c)


def _body_spacing(info, spec, ctx):
    paras = info.body_paragraphs()
    kind, share, dist = _ratio_reading(paras)
    if kind is None:
        return None
    m = {"declared_spacing": kind, "declared_share": round(share, 3), "declared_spacing_chars": dist}
    if kind == "single":
        return failed(f"Body paragraphs are declared single-spaced ({share:.0%} of body text); 1.5 or double spacing required.", **m)
    single = dist.get("single", 0) / max(sum(dist.values()), 1)
    if single >= 0.10:
        return failed(f"Body text is declared {kind}-spaced overall, but {single:.0%} of body text is declared single-spaced.", **m)
    return passed(f"Body text is declared {kind}-spaced.", **m)


def _abstract_spacing(info, spec, ctx):
    paras = info.abstract_paragraphs()
    kind, share, dist = _ratio_reading(paras, describe_abstract)
    if kind is None:
        return None
    first = paras[0]
    m = {
        "declared_spacing": kind,
        "declared_rule": first.spacing_rule,
        "declared_value": first.spacing_value,
        "abstract_paragraphs": len(paras),
    }
    if kind == "single":
        return passed("Abstract is declared single-spaced.", **m)
    return failed(f"Abstract is declared {kind}-spaced; 25.1(d) and 25.7(b) require single spacing.", **m)


JUDGES = {
    "page_size": _page_size,
    "left_margin": _margins_for(("left",), "Left (binding) margin", "is"),
    "other_margins": _margins_for(("top", "bottom", "right"), "Top, bottom and outer margins", "are"),
    "body_size": _body_size,
    "body_font": _body_font,
    "body_spacing": _body_spacing,
    "abstract_spacing": _abstract_spacing,
}

__all__ = ["with_declared", "SINGLE_MAX"]
