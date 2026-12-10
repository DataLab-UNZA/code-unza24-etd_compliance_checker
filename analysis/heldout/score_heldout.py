"""Score runs on the held-out set against the frozen labels and against the labels after the documented corrections
(gold_corrections.csv: labelling errors found when disagreements were reviewed). Prints Wilson 95% intervals.

    python analysis/heldout/score_heldout.py runs/v0.8.3.jsonl [runs/v0.8.1.jsonl ...]
"""

import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
P = {"fail": "N", "warning": "N", "pass": "C", "na": "NA", "not_checkable": "NC"}


def wilson(k, n, z=1.96):
    if not n:
        return (0, 0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def load(corrected):
    g = {(r["profile"], r["file"], r["rule"]): r["gold"] for r in csv.DictReader(open(HERE / "gold_heldout.csv"))}
    if corrected:
        for r in csv.DictReader(open(HERE / "gold_corrections.csv")):
            g[(r["profile"], r["file"], r["rule"])] = r["gold"]
    return g


def score(run, gold):
    out = {}
    for line in open(run):
        rep = json.loads(line)
        for r in rep["results"]:
            k = (rep["profile"], rep["file"], r["rule"])
            if k not in gold or r["status"] not in P:
                continue
            d = out.setdefault(rep["profile"], {"n": 0, "ok": 0, "fa": 0, "mi": 0, "nc": 0, "tp": 0})
            p, g = P[r["status"]], gold[k]
            d["n"] += 1
            if p == "NC":
                d["nc"] += 1
            elif p == g or (p in ("C", "NA") and g in ("C", "NA")):
                d["ok"] += 1
                d["tp"] += p == "N"
            elif p == "N":
                d["fa"] += 1
            else:
                d["mi"] += 1
    return out


for run in sys.argv[1:]:
    for corrected in (False, True):
        for prof, d in score(run, load(corrected)).items():
            pr = d["tp"] / (d["tp"] + d["fa"])
            rc = d["tp"] / (d["tp"] + d["mi"])
            a = wilson(d["ok"], d["n"])
            print(
                f"{Path(run).stem} {'reviewed' if corrected else 'frozen  '} {prof}: {d['ok']}/{d['n']} ({d['ok'] / d['n']:.1%}, 95% CI "
                f"{a[0]:.1%}-{a[1]:.1%}); false alarms {d['fa']}, missed {d['mi']}, not checkable {d['nc']}; precision {pr:.3f}, "
                f"recall {rc:.3f}, F1 {2 * pr * rc / (pr + rc):.3f}"
            )
