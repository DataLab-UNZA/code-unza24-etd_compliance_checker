"""Score checker results against the hand-checked gold labels (session 12 developer evaluation).

Usage:
  python analysis/accuracy/score.py freeze baseline.jsonl gold_overrides.csv gold_labels.csv
  python analysis/accuracy/score.py score results.jsonl gold_labels.csv out_dir
results.jsonl: `etdcheck batch samples --profile unza-2024,unza-2015 --manifest analysis/accuracy/manifest.csv`.
Gold label per unit (thesis x rule x edition): C compliant, N non-compliant, NA not applicable.
Every unit of the v0.8.1 baseline run was checked by hand; `freeze` takes the baseline verdict where it was confirmed and
the gold_overrides.csv label (with its evidence) where it was not, and writes gold_labels.csv once. `score` compares any
later run with those frozen labels. Flag = fail or warning (strict); the "warnings as passes" figure is the lenient one.
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

SKIP = {"manual", "not_implemented", "engine_error"}


def predicted(status: str) -> str:
    return {"fail": "N", "warning": "N", "pass": "C", "na": "NA", "not_checkable": "NC"}[status]


def freeze(baseline: str, overrides: str, gold_out: str) -> None:
    ov = {}
    with open(overrides, newline="") as fh:
        for row in csv.DictReader(fh):
            ov[(row["profile"], row["file"], row["rule"])] = row
    rows = []
    for line in open(baseline):
        rep = json.loads(line)
        for r in rep["results"]:
            if r["status"] in SKIP:
                continue
            key = (rep["profile"], rep["file"], r["rule"])
            o = ov.get(key)
            pred = predicted(r["status"])
            gold = o["gold"] if o else ("NA" if pred == "NC" else pred)
            rows.append(
                {
                    "profile": key[0],
                    "file": key[1],
                    "rule": r["rule"],
                    "baseline_status": r["status"],
                    "gold": gold,
                    "uncertain": (o or {}).get("uncertain", ""),
                    "evidence": (o or {}).get("evidence", ""),
                }
            )
    with open(gold_out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(results: str, gold_file: str, out: str, overrides: str | None = None) -> None:
    gold = {(g["profile"], g["file"], g["rule"]): g for g in csv.DictReader(open(gold_file, newline=""))}
    if overrides:  # session 17: labels_session17.csv (Lighton's December 16, 2026 decisions; regression checks only)
        for r in csv.DictReader(open(overrides, newline="")):
            gold[(r["profile"], r["file"], r["rule"])] = dict(gold[(r["profile"], r["file"], r["rule"])], gold=r["gold"])
    units = []
    for line in open(results):
        rep = json.loads(line)
        for r in rep["results"]:
            g = gold.get((rep["profile"], rep["file"], r["rule"]))
            if g is None or r["status"] in SKIP:
                continue
            units.append(
                {
                    "profile": g["profile"],
                    "file": g["file"],
                    "rule": g["rule"],
                    "status": r["status"],
                    "gold": g["gold"],
                    "uncertain": g["uncertain"],
                    "evidence": g["evidence"],
                }
            )
    Path(out).mkdir(parents=True, exist_ok=True)
    with open(Path(out) / "units.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(units[0]))
        w.writeheader()
        w.writerows(units)

    def outcome(u, warn_as_pass=False):
        s = u["status"]
        if warn_as_pass and s == "warning":
            s = "pass"
        p, g = predicted(s), u["gold"]
        if p == "NC":
            return "not_checkable"
        if g == "NA" or p == "NA":
            return "correct" if g == p else ("false_alarm" if p == "N" else "missed" if g == "N" else "correct")
        if p == g:
            return "correct"
        return "false_alarm" if p == "N" else "missed"

    rows = []
    for prof in ("unza-2024", "unza-2015"):
        per = defaultdict(lambda: defaultdict(int))
        for u in units:
            if u["profile"] == prof:
                per[u["rule"]][outcome(u)] += 1
                per[u["rule"]]["tp"] += predicted(u["status"]) == "N" and u["gold"] == "N"
                per[u["rule"]]["n"] += 1
        tot = defaultdict(int)
        for rule in sorted(per):
            d = per[rule]
            for k, v in d.items():
                tot[k] += v
            rows.append(
                {
                    "profile": prof,
                    "rule": rule,
                    **{k: d.get(k, 0) for k in ("n", "correct", "false_alarm", "missed", "not_checkable", "tp")},
                }
            )
        fa, mi, tp = tot["false_alarm"], tot["missed"], tot["tp"]
        prec = tp / (tp + fa) if tp + fa else 0
        rec = tp / (tp + mi) if tp + mi else 0
        lenient = defaultdict(int)
        for u in units:
            if u["profile"] == prof:
                lenient[outcome(u, True)] += 1
        print(
            f"{prof}: units {tot['n']}, correct {tot['correct']} ({tot['correct'] / tot['n']:.1%}), false alarms {fa}, missed {mi}, "
            f"not checkable {tot['not_checkable']}; non-compliance precision {prec:.3f}, recall {rec:.3f}, F1 {2 * prec * rec / (prec + rec):.3f}; "
            f"warnings as passes: correct {lenient['correct']}, false alarms {lenient['false_alarm']}, missed {lenient['missed']}"
        )
    with open(Path(out) / "per_rule.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    {"freeze": freeze, "score": main}[sys.argv[1]](*sys.argv[2:6])
