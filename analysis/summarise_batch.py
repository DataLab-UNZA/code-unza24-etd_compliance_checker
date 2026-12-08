"""Summarise a repository batch run (results.jsonl from ``etdcheck batch --manifest ... --profile unza-2024,unza-2015``).

Writes, next to --outdir:
  batch_theses.csv      one row per (thesis, edition): year, level, faculty, page count, scanned, status counts
  batch_rules.csv       one row per (edition, rule): pass / fail / warning / na / not_checkable / engine_error / manual,
                        and the compliance rate = pass / (pass + fail + warning) over theses where the rule was decided
  batch_years.csv       one row per (edition, year, level): theses, mean share of decided automatic rules passed
Compliance rates are the checker's output, not a gold standard; per-rule accuracy is measured by the paper track.

    python analysis/summarise_batch.py results.jsonl --outdir analysis
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

STATUSES = ["pass", "fail", "warning", "na", "not_checkable", "engine_error", "manual", "not_implemented"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--outdir", default="analysis")
    a = ap.parse_args()
    out = Path(a.outdir)
    reps = [json.loads(line) for line in open(a.results, encoding="utf-8")]

    theses = []
    rules: dict[tuple[str, str], Counter] = defaultdict(Counter)
    years: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for r in reps:
        m = r.get("meta", {})
        s = r.get("summary", {})
        theses.append(
            {
                "id": m.get("id"),
                "edition": r["profile"],
                "year": m.get("year"),
                "degree_level": m.get("degree_level"),
                "faculty": m.get("faculty"),
                "pages": r.get("pages"),
                "scanned": r.get("scanned"),
                **{k: s.get(k, 0) for k in STATUSES},
            }
        )
        for x in r["results"]:
            rules[(r["profile"], x["rule"])][x["status"]] += 1
        decided = [x for x in r["results"] if x["status"] in ("pass", "fail", "warning")]
        if decided and not r.get("scanned"):
            years[(r["profile"], str(m.get("year")), m.get("degree_level"))].append(
                sum(x["status"] == "pass" for x in decided) / len(decided)
            )

    with open(out / "batch_theses.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(theses[0]))
        w.writeheader()
        w.writerows(sorted(theses, key=lambda t: (t["edition"], str(t["year"]), t["id"])))
    with open(out / "batch_rules.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["edition", "rule", *STATUSES, "decided", "compliance_rate"])
        for (ed, rule), c in sorted(rules.items()):
            dec = c["pass"] + c["fail"] + c["warning"]
            w.writerow([ed, rule, *[c[k] for k in STATUSES], dec, f"{c['pass'] / dec:.3f}" if dec else ""])
    with open(out / "batch_years.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["edition", "year", "degree_level", "theses", "mean_share_passed"])
        for (ed, y, lvl), v in sorted(years.items()):
            w.writerow([ed, y, lvl, len(v), f"{sum(v) / len(v):.3f}"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
