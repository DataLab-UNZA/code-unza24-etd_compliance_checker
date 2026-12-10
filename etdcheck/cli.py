"""Command line: etdcheck check | batch | rules."""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from . import __version__
from .engine import check_document, check_file_profiles
from .extract import load
from .profile import PROGRAMMES, available_profiles, load_profile
from .report import batch_csv, to_text
from .rules import REGISTRY

SUFFIXES = {".pdf", ".docx"}


def _llm(a):
    if not getattr(a, "llm", None):
        return None
    from .llm import LLMClient

    return LLMClient.from_spec(a.llm)


def _check_one(args: tuple) -> list[dict]:
    """One file against one or more profiles (read once); ``meta`` (from --manifest) is copied into each line."""
    path, profiles, programme, meta, llm_spec = args
    llm = None
    if llm_spec:
        from .llm import LLMClient

        llm = LLMClient.from_spec(llm_spec)
    try:
        reps = [r.to_dict() for r in check_file_profiles(path, profiles, programme, llm)]
    except Exception as exc:
        reps = [{"file": Path(path).name, "profile": p, "error": f"{type(exc).__name__}: {exc}", "results": []} for p in profiles]
    for r in reps:
        if meta:
            r["meta"] = meta
    return reps


def cmd_check(a) -> int:
    only = set(a.only.split(",")) if a.only else None
    doc = load(a.file)
    rep = check_document(doc, load_profile(a.profile), a.programme, only, _llm(a))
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
    profiles = a.profile.split(",")
    if a.manifest:  # file,programme[,other columns]: per-file programme, other columns copied into "meta"
        import csv

        with open(a.manifest, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        jobs = []
        for row in rows:
            f = root / row.pop("file")
            prog = row.pop("programme", "") or a.programme
            if f.exists():
                jobs.append((str(f), profiles, prog or None, row, a.llm))
    else:
        files = sorted(p for p in (root.rglob("*") if a.recursive else root.iterdir()) if p.suffix.lower() in SUFFIXES)
        jobs = [(str(f), profiles, a.programme, None, a.llm) for f in files]
    if not jobs:
        print(f"No PDF/DOCX files in {root}", file=sys.stderr)
        return 2
    reports = []
    with open(a.out, "w", encoding="utf-8") as fh, ProcessPoolExecutor(max_workers=a.jobs) as pool:
        futures = {pool.submit(_check_one, j): j[0] for j in jobs}
        for i, fut in enumerate(as_completed(futures), 1):
            for rep in fut.result():
                reports.append(rep)
                fh.write(json.dumps(rep, ensure_ascii=False) + "\n")
                status = rep.get("error") or ", ".join(f"{k} {v}" for k, v in rep.get("summary", {}).items() if v)
                print(f"[{i}/{len(jobs)}] {rep['file']} ({rep['profile']}): {status}", file=sys.stderr)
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


def about_counts() -> dict:
    """The About page table (web/src/app/about/counts.json): per edition and group, checked / you check / pending."""
    out = []
    pids = sorted(available_profiles(), reverse=True)
    for pid in [p for p in pids if "proposal" not in p] + [p for p in pids if "proposal" in p]:  # theses, then proposals
        prof = load_profile(pid)
        cats = []
        for c in prof.categories:
            rs = [r for r in prof.rules if r.category == c["id"]]
            cats.append(
                {
                    "id": c["id"],
                    "name": c["name"],
                    "clause": c["clause"],
                    "checked": sum(r.id in REGISTRY and r.check != "manual" for r in rs),
                    "manual": sum(r.check == "manual" for r in rs),
                    "pending": sum(r.check != "manual" and r.id not in REGISTRY for r in rs),
                }
            )
        out.append({"profile": prof.id, "short": prof.short, "title": prof.title, "categories": cats})
    return {"profiles": out}


def cmd_about_counts(a) -> int:
    print(json.dumps(about_counts(), indent=1, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="etdcheck", description="Check an ETD against postgraduate format regulations.")
    ap.add_argument("--version", action="version", version=f"etdcheck {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--profile", default="unza-2024", help=f"rule profile ({', '.join(available_profiles())}) or a YAML path")
    common.add_argument("--programme", choices=sorted(PROGRAMMES), help="programme type (enables programme-specific rules)")
    common.add_argument(
        "--llm",
        metavar="URL#MODEL",
        help="optional LLM second opinion for DEC-03 and LNG-04, e.g. http://localhost:11434#qwen3:8b (free open-weight models)",
    )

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
    b.add_argument("--manifest", help="CSV with file,programme[,...] columns; other columns are copied into each line as meta")
    b.add_argument("--csv", help="also write one row per (file, rule)")
    b.add_argument("--jobs", type=int, default=2)
    b.add_argument("--recursive", action="store_true")
    b.set_defaults(fn=cmd_batch)

    ac = sub.add_parser("about-counts", help="print the About page counts (web/src/app/about/counts.json)")
    ac.set_defaults(fn=cmd_about_counts)

    r = sub.add_parser("rules", parents=[common], help="list the rule catalogue and implementation status")
    r.add_argument("--format", choices=["text", "json"], default="text")
    r.add_argument("--pending", action="store_true", help="only rules not yet implemented")
    r.set_defaults(fn=cmd_rules)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
