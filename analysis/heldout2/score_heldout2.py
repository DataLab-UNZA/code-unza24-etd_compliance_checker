"""Score a run on the second held-out set against the frozen labels (gold_heldout2.csv). Same counting as
analysis/heldout/score_heldout.py (warnings count as flags; pass and na agree with C and NA; Wilson 95% intervals),
the reviewed labels (gold_corrections2.csv), and two sensitivity lines on the frozen labels: without the labels marked uncertain, and without the '[guide]' labels.

    python analysis/heldout2/score_heldout2.py analysis/heldout2/runs/v0.8.4.jsonl [--list [--s17]]

Session 17: s17 = reviewed + labels_session17.csv (Lighton's December 16, 2026 decisions and corrections found while
fixing this set's errors). This set is SEEN from v0.8.5 on: s17 is a regression line, not an accuracy estimate.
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


FROZEN = {(r["profile"], r["file"], r["rule"]): r for r in csv.DictReader(open(HERE / "gold_heldout2.csv"))}
REVIEWED = {k: dict(v) for k, v in FROZEN.items()}
for r in csv.DictReader(open(HERE / "gold_corrections2.csv")):  # labelling errors found when disagreements were reviewed
    REVIEWED[(r["profile"], r["file"], r["rule"])].update(gold=r["gold"], evidence=r["reason"])
S17 = {k: dict(v) for k, v in REVIEWED.items()}
for r in csv.DictReader(open(HERE / "labels_session17.csv")):  # session 17: decisions of December 16, 2026 + corrections
    S17[(r["profile"], r["file"], r["rule"])].update(gold=r["gold"], evidence=r["reason"])
GOLD = FROZEN


def score(run, keep=lambda g: True):
    out, wrong = {}, []
    for line in open(run):
        rep = json.loads(line)
        for r in rep["results"]:
            k = (rep["profile"], rep["file"], r["rule"])
            if k not in GOLD or r["status"] not in P or not keep(GOLD[k]):
                continue
            d = out.setdefault(rep["profile"], {"n": 0, "ok": 0, "fa": 0, "mi": 0, "nc": 0, "tp": 0})
            p, g = P[r["status"]], GOLD[k]["gold"]
            d["n"] += 1
            if p == "NC":
                d["nc"] += 1
                wrong.append(("not checkable", *k, g, r["status"]))
            elif p == g or (p in ("C", "NA") and g in ("C", "NA")):
                d["ok"] += 1
                d["tp"] += p == "N"
            elif p == "N":
                d["fa"] += 1
                wrong.append(("false alarm", *k, g, r["status"]))
            else:
                d["mi"] += 1
                wrong.append(("missed", *k, g, r["status"]))
    return out, wrong


def line(name, prof, d):
    pr = d["tp"] / (d["tp"] + d["fa"]) if d["tp"] + d["fa"] else 0
    rc = d["tp"] / (d["tp"] + d["mi"]) if d["tp"] + d["mi"] else 0
    a = wilson(d["ok"], d["n"])
    f1 = 2 * pr * rc / (pr + rc) if pr + rc else 0
    print(f"{name} {prof}: {d['ok']}/{d['n']} ({d['ok'] / d['n']:.1%}, 95% CI {a[0]:.1%}-{a[1]:.1%}); false alarms {d['fa']}, "
          f"missed {d['mi']}, not checkable {d['nc']}; precision {pr:.3f}, recall {rc:.3f}, F1 {f1:.3f}")


run = sys.argv[1]
for GOLD, label in ((FROZEN, "frozen"), (REVIEWED, "reviewed"), (S17, "s17")):
    out, _ = score(run)
    for prof, d in out.items():
        line(f"{Path(run).stem} {label:9}", prof, d)
GOLD = FROZEN
for name, keep in (("certain  ", lambda g: not g["uncertain"]),
                   ("no-guide ", lambda g: "[guide]" not in g["evidence"])):
    out, wrong = score(run, keep)
    for prof, d in out.items():
        line(f"{Path(run).stem} {name}", prof, d)
if "--list" in sys.argv:
    GOLD = S17 if "--s17" in sys.argv else REVIEWED
    _, wrong = score(run)
    for w in sorted(wrong, key=lambda w: (w[0], w[3], w[2], w[1])):
        g = GOLD[w[1:4]]
        print(f"{w[0]:13} {w[3]:7} {w[2]:14} {w[1]:9} gold {w[4]:2}{'?' if g['uncertain'] else ' '} tool {w[5]:13} | {g['evidence']}")
