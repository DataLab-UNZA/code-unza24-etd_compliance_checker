"""Draw the held-out evaluation set (session 14, plan approved by Lighton Phiri, December 10, 2026).

Rebuilds the session 10 repository sample (same seed, analysis/sample_repository.py) without downloading it, drops the
eight development theses (samples/), then draws 5 doctoral and 3 Master's theses with a fixed seed, at least 2 of them
from before 2020. The list is written before any labelling or checker run on these theses.

    python analysis/heldout/draw_heldout.py --out analysis/heldout/manifest.csv
    python analysis/heldout/draw_heldout.py --seed NEW --exclude analysis/heldout/manifest.csv --out analysis/heldout2/manifest.csv

The paper track's 40 test theses (paper_test_set.csv) are always left out (paper track brief, December 16, 2026).
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sample_repository as sr  # noqa: E402

SEED = 20261210
DEV = {"unza-8802", "unza-9016", "unza-9165", "unza-9180", "unza-9382", "unza-7245", "unza-8478", "unza-9276"}
FAILED = {"unza-5034", "unza-5031", "unza-6425"}  # HTTP 500 in session 10
HERE = Path(__file__).resolve().parent


def paper_test() -> set[str]:
    """The paper track's 40 test theses (etdcheckpaper26 data/sample/split.csv, set = test; copied to
    paper_test_set.csv, December 16, 2026). They are never drawn, so the tool is not tuned on the paper's test set.
    Handle 123456789/N is netd id unza-N; the 4 seed items without a handle are capstone-only."""
    return {r["netd_id"] for r in csv.DictReader(open(HERE / "paper_test_set.csv")) if r["netd_id"]}


def used_before(paths: list[str]) -> set[str]:
    """Ids in earlier held-out manifests (a second draw leaves out the first held-out set)."""
    return {r["id"] for p in paths for r in csv.DictReader(open(p))}


def population() -> list[dict]:
    rng = random.Random(sr.SEED)
    rows = []
    for y in sr.YEARS:
        doc, mas = sr.ids(y, "Doctoral"), sr.ids(y, "Masters")
        pick_d = rng.sample(doc, min(sr.DOCTORAL, len(doc)))
        pick_m = rng.sample(mas, min(sr.PER_YEAR - len(pick_d), len(mas)))
        rows += [{"id": t, "year": y, "degree_level": "Doctoral"} for t in pick_d]
        rows += [{"id": t, "year": y, "degree_level": "Masters"} for t in pick_m]
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="analysis/heldout/manifest.csv")
    ap.add_argument("--seed", type=int, default=SEED, help="a new seed for a second held-out set")
    ap.add_argument("--exclude", nargs="*", default=[], help="earlier held-out manifests to leave out")
    a = ap.parse_args()
    excluded = DEV | FAILED | paper_test() | used_before(a.exclude)
    pool = [r for r in population() if r["id"] not in excluded]
    rng = random.Random(a.seed)
    while True:  # redraw until the pre-2020 quota holds (deterministic for the seed)
        d = rng.sample([r for r in pool if r["degree_level"] == "Doctoral"], 5)
        m = rng.sample([r for r in pool if r["degree_level"] == "Masters"], 3)
        if sum(r["year"] < 2020 for r in d + m) >= 2:
            break
    rows = sorted(d + m, key=lambda r: r["id"])
    for r in rows:
        r.update(sr.meta(r["id"]))
        r["file"] = f"{r['id']}.pdf"
        r["programme"] = sr.PROGRAMME[r["degree_level"]]
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "programme", "id", "year", "degree_level", "degree", "faculty", "discipline"])
        w.writeheader()
        w.writerows(rows)
    print(f"pool {len(pool)}; drew {len(rows)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
