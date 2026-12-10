"""Rebuild gold_overrides.csv from the v0.8.1 and v0.8.2 runs and the adjudication sheet (session 13, December 10, 2026).

Session 12's CSV files were git-ignored and lost with its workspace. They can be rebuilt because session 12 recorded that
v0.8.2 had no false alarms and no misses against the frozen labels: where v0.8.2 changed a v0.8.1 verdict, v0.8.2's verdict
is the label; where v0.8.2 newly says "not checkable" on a unit v0.8.1 flagged (7245's scanned Approval page), the v0.8.1
flag was the error, so the label is C. The 14 uncertain units come from the adjudication sheet (Claude's label and evidence).
The rebuild is accepted only if `score.py` then reproduces session 12's four published rows exactly (README).

Usage: python rebuild_gold.py runs/v0.8.1.jsonl runs/v0.8.2.jsonl adjudication_sample.csv gold_overrides.csv
"""

import csv
import json
import sys

from score import SKIP, predicted


def load(path):
    out = {}
    for line in open(path):
        rep = json.loads(line)
        for r in rep["results"]:
            if r["status"] not in SKIP:
                out[(rep["profile"], rep["file"], r["rule"])] = r["status"]
    return out


def main(v1, v2, sheet, out):
    a, b = load(v1), load(v2)
    adj = {}
    for row in csv.DictReader(open(sheet, newline="")):
        if row["why"] == "uncertain":
            adj[(f"unza-{row['regulations']}", row["file"], row["rule"].upper())] = row
    rows = []
    for key, s1 in sorted(a.items()):
        p1, p2 = predicted(s1), predicted(b.get(key, s1))
        if key in adj:
            rows.append({"profile": key[0], "file": key[1], "rule": key[2], "gold": adj[key]["claude_label"], "uncertain": "yes",
                         "evidence": adj[key]["claude_evidence"]})  # fmt: skip
        elif p1 != p2 and p2 != "NC" and p1 != "NC":
            rows.append({"profile": key[0], "file": key[1], "rule": key[2], "gold": p2, "uncertain": "",
                         "evidence": f"v0.8.1 {s1} corrected in v0.8.2 ({b[key]}); see README 'What the v0.8.1 errors were'"})  # fmt: skip
        elif p2 == "NC" and p1 == "N":
            rows.append({"profile": key[0], "file": key[1], "rule": key[2], "gold": "C", "uncertain": "",
                         "evidence": "v0.8.1 flagged a scanned page it could not read; v0.8.2 says not checkable"})  # fmt: skip
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["profile", "file", "rule", "gold", "uncertain", "evidence"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} overrides ({sum(r['uncertain'] == 'yes' for r in rows)} uncertain)")


if __name__ == "__main__":
    main(*sys.argv[1:5])
