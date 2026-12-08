"""Draw the repository sample for the batch run (SRS FR-48) from the Zambia National ETD Portal (netd.ac.zm).

Stratified by year (2015-2025) and degree level: per year, up to 4 doctoral theses and Master's dissertations to make 20,
drawn with a fixed seed so the sample can be drawn again. Only records with a PDF. Writes the manifest used by
``etdcheck batch --manifest`` and downloads the PDFs (never committed).

    python analysis/sample_repository.py --out analysis/repository_sample.csv --pdfs /tmp/etd-pdfs
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

PORTAL = "https://netd.ac.zm"
YEARS = range(2015, 2026)
PER_YEAR, DOCTORAL = 20, 4
SEED = 20261208
PROGRAMME = {"Doctoral": "phd", "Masters": "taught_masters"}  # Master's type is not in the metadata; see the brief


def get(url: str, raw: bool = False, tries: int = 3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                data = r.read()
            return data if raw else json.loads(data)
        except Exception:  # noqa: BLE001
            if k == tries - 1:
                raise
            time.sleep(3)


def ids(year: int, level: str) -> list[str]:
    out, page = [], 1
    while True:
        q = urllib.parse.urlencode(
            [
                ("per_page", 100),
                ("page", page),
                ("f[institution_ssim][]", "University of Zambia"),
                ("f[year_ssim][]", str(year)),
                ("f[degree_level_ssim][]", level),
                ("f[full_text_ssim][]", "PDF available"),
            ]
        )
        d = get(f"{PORTAL}/catalog.json?{q}")
        out += [x["links"]["self"].rsplit("/", 1)[1] for x in d["data"]]
        if not d["meta"]["pages"]["next_page"]:
            return sorted(out)
        page += 1


def meta(tid: str) -> dict:
    a = get(f"{PORTAL}/theses/{tid}.json")["data"]["attributes"]
    v = lambda k: "; ".join(a.get(k, {}).get("attributes", {}).get("value", []) or [])  # noqa: E731
    return {"degree": v("degree_ssim"), "faculty": v("faculty_tsim"), "discipline": v("discipline_tsim")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="analysis/repository_sample.csv")
    ap.add_argument("--pdfs", default="/tmp/etd-pdfs")
    a = ap.parse_args()
    rng = random.Random(SEED)
    rows = []
    for y in YEARS:
        doc, mas = ids(y, "Doctoral"), ids(y, "Masters")
        pick_d = rng.sample(doc, min(DOCTORAL, len(doc)))
        pick_m = rng.sample(mas, min(PER_YEAR - len(pick_d), len(mas)))
        for tid, level in [(t, "Doctoral") for t in pick_d] + [(t, "Masters") for t in pick_m]:
            rows.append({"file": f"{tid}.pdf", "programme": PROGRAMME[level], "id": tid, "year": y, "degree_level": level, **meta(tid)})
        print(f"{y}: {len(doc)} doctoral, {len(mas)} Master's with PDFs -> {len(pick_d)} + {len(pick_m)}", file=sys.stderr)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    pdfs = Path(a.pdfs)
    pdfs.mkdir(parents=True, exist_ok=True)
    for r in rows:
        dest = pdfs / r["file"]
        if not dest.exists():
            try:
                dest.write_bytes(get(f"{PORTAL}/theses/{r['id']}/pdf", raw=True))
            except Exception as exc:  # noqa: BLE001
                print(f"download failed {r['id']}: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
