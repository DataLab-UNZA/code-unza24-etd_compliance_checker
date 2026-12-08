"""Command line: etdcheck check | batch | rules."""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from . import __version__
from .engine import check_document, check_file
from .extract import load
from .profile import PROGRAMMES, available_profiles, load_profile
from .report import batch_csv, to_text
from .rules import REGISTRY

SUFFIXES = {".pdf", ".docx"}


def _check_one(args: tuple[str, str, str | None]) -> dict:
    path, profile, programme = args
    try:
        return check_file(path, profile, programme).to_dict()
    except Exception as exc:
        return {"file": Path(path).name, "profile": profile, "error": f"{type(exc).__name__}: {exc}", "results": []}


def cmd_check(a) -> int:
    only = set(a.only.split(",")) if a.only else None
    doc = load(a.file)
    rep = check_document(doc, load_profile(a.profile), a.programme, only)
    out = rep.to_json() if a.format == "json" else to_text(rep, load_profile(a.profile).categories)
    if a.out:
        Path(a.out).write_text(out + "\n", encoding="utf-8")
    else:
        print(out)
    if a.annotate:
        from .annotate import annotate

        src = doc.rendered_pdf or a.file  # DOCX: mark the LibreOffice rendering the rules ran on
        layers = set(a.layers.split(",")) if a.layers else None
        Path(a.annotate).write_bytes(annotate(src, rep.to_dict(), a.profile, layers))
        print(f"Annotated PDF written to {a.annotate}", file=sys.stderr)
    return 1 if a.strict and rep.summary["fail"] else 0


def cmd_batch(a) -> int:
    root = Path(a.dir)
    files = sorted(p for p in (root.rglob("*") if a.recursive else root.iterdir()) if p.suffix.lower() in SUFFIXES)
    if not files:
        print(f"No PDF/DOCX files in {root}", file=sys.stderr)
        return 2
    jobs = [(str(f), a.profile, a.programme) for f in files]
    reports = []
    with open(a.out, "w", encoding="utf-8") as fh, ProcessPoolExecutor(max_workers=a.jobs) as pool:
        futures = {pool.submit(_check_one, j): j[0] for j in jobs}
        for i, fut in enumerate(as_completed(futures), 1):
            rep = fut.result()
            reports.append(rep)
            fh.write(json.dumps(rep, ensure_ascii=False) + "\n")
            status = rep.get("error") or ", ".join(f"{k} {v}" for k, v in rep.get("summary", {}).items() if v)
            print(f"[{i}/{len(jobs)}] {rep['file']}: {status}", file=sys.stderr)
    if a.csv:
        Path(a.csv).write_text(batch_csv(reports), encoding="utf-8")
    return 0


def cmd_rules(a) -> int:
    prof = load_profile(a.profile)
    rows = []
    for r in prof.rules:
        impl = "manual" if r.check == "manual" else ("implemented" if r.id in REGISTRY else "not implemented")
        if a.pending and impl != "not implemented":
            continue
        rows.append((r.id, r.clause, r.check, r.severity, impl, r.text))
    if a.format == "json":
        keys = ["id", "clause", "check", "severity", "implementation", "text"]
        print(json.dumps([dict(zip(keys, row, strict=True)) for row in rows], indent=2, ensure_ascii=False))
    else:
        for row in rows:
            print(f"{row[0]:<7} {row[2]:<13} {row[3]:<8} {row[4]:<16} {row[5][:90]}")
        n_impl = sum(1 for r in prof.rules if r.id in REGISTRY)
        n_man = sum(1 for r in prof.rules if r.check == "manual")
        print(f"\n{prof.id}: {len(prof.rules)} rules, {n_impl} implemented, {n_man} manual, {len(prof.rules) - n_impl - n_man} pending")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="etdcheck", description="Check an ETD against postgraduate format regulations.")
    ap.add_argument("--version", action="version", version=f"etdcheck {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--profile", default="unza-2024", help=f"rule profile ({', '.join(available_profiles())}) or a YAML path")
    common.add_argument("--programme", choices=sorted(PROGRAMMES), help="programme type (enables programme-specific rules)")

    c = sub.add_parser("check", parents=[common], help="check one file")
    c.add_argument("file")
    c.add_argument("--format", choices=["text", "json"], default="text")
    c.add_argument("--out", help="write the report to this file")
    c.add_argument("--only", help="comma-separated rule ids")
    c.add_argument("--annotate", metavar="OUT.pdf", help="also write the thesis with every issue marked")
    c.add_argument("--layers", help="with --annotate: fail, warning or fail,warning (default both)")
    c.add_argument("--strict", action="store_true", help="exit 1 if any rule fails")
    c.set_defaults(fn=cmd_check)

    b = sub.add_parser("batch", parents=[common], help="check every PDF/DOCX in a folder -> JSON lines")
    b.add_argument("dir")
    b.add_argument("--out", default="results.jsonl")
    b.add_argument("--csv", help="also write one row per (file, rule)")
    b.add_argument("--jobs", type=int, default=2)
    b.add_argument("--recursive", action="store_true")
    b.set_defaults(fn=cmd_batch)

    r = sub.add_parser("rules", parents=[common], help="list the rule catalogue and implementation status")
    r.add_argument("--format", choices=["text", "json"], default="text")
    r.add_argument("--pending", action="store_true", help="only rules not yet implemented")
    r.set_defaults(fn=cmd_rules)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
