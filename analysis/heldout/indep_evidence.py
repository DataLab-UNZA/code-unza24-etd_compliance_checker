"""Engine-free evidence for the held-out labels (session 14).

Uses pdfplumber and pdftotext only (the checker uses PyMuPDF); imports nothing from etdcheck. For each thesis it writes
evidence/<id>.json (measurements) and evidence/<id>.txt (pdftotext -layout of every page, page-separated) for hand labelling.
Run before the checker is run on the held-out set.

    python analysis/heldout/indep_evidence.py /path/to/pdfs/*.pdf --out /home/claude/heldout_evidence
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import statistics
import subprocess
from pathlib import Path

import pdfplumber

MM = 25.4 / 72
US = (
    r"\b(behaviou?r?s?|behavior\w*|colou?rs?|color\w*|favor\w*|center\w*|analyz\w+|modeling|modeled|labor\b|program\b|programs\b|"
    r"defense|license\b|catalog\b|fulfill\b|enrollment|traveled|traveling|counseling|counselor\w*|judgment|aging|"
    r"neighbor\w*|honor\w*|endeavor\w*|percent\b)"
)
US_ONLY = re.compile(
    r"\b(behavior\w*|color\w*|favor\w*|center|centers|centered|analyz\w+|modeling|modeled|labor|defense|"
    r"catalog|fulfill|enrollment|traveled|traveling|counseling|counselor\w*|neighbor\w*|honor\w*|endeavor\w*)\b",
    re.I,
)
NUMW = r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|[a-z]+ty)\s*\(\d+\)"
IMPERIAL = re.compile(r"\b\d[\d,.]*\s*(miles?|feet|foot|ft|inch(es)?|yards?|pounds?|lbs?|acres?|gallons?|°F|ounces?|oz)\b", re.I)
PAGENUM = re.compile(r"^([ivxlcdm]+|\d{1,3})$", re.I)


def page_numbers(p) -> dict | None:
    H, W = p.height, p.width
    ws = [w for w in p.extract_words() if PAGENUM.match(w["text"]) and (w["top"] > H * 0.86 or w["bottom"] < H * 0.1)]
    if not ws:
        return None
    w = max(ws, key=lambda w: w["top"])
    alone = [x for x in p.extract_words() if abs(x["top"] - w["top"]) < 3]
    if len(alone) > 2:
        return None
    return {
        "text": w["text"],
        "from_bottom_mm": round((H - w["bottom"]) * MM, 1),
        "centre_off_mm": round(((w["x0"] + w["x1"]) / 2 - W / 2) * MM, 1),
        "where": "bottom" if w["top"] > H * 0.86 else "top",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdfs", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for f in a.pdfs:
        tid = Path(f).stem
        txt = subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True, text=True).stdout
        pages_txt = txt.split("\f")
        (out / f"{tid}.txt").write_text("".join(f"\n===== PDF page {i + 1} =====\n{t}" for i, t in enumerate(pages_txt)), "utf-8")
        ev: dict = {"file": f"{tid}.pdf", "pages": []}
        fonts, sizes, ratios = collections.Counter(), collections.Counter(), []
        with pdfplumber.open(f) as pdf:
            n = len(pdf.pages)
            for i, p in enumerate(pdf.pages):
                W, H = p.width, p.height
                words = [w for w in p.extract_words(extra_attrs=["fontname", "size"]) if w["text"].strip()]
                row = {
                    "pdf": i + 1,
                    "w_mm": round(W * MM),
                    "h_mm": round(H * MM),
                    "num": page_numbers(p),
                    "first": " ".join(w["text"] for w in words[:8]),
                }
                body = [w for w in words if not (PAGENUM.match(w["text"]) and (w["top"] > H * 0.86 or w["bottom"] < H * 0.1))]
                if body:
                    row["L"] = round(min(w["x0"] for w in body) * MM, 1)
                    row["R"] = round((W - max(w["x1"] for w in body)) * MM, 1)
                    row["T"] = round(min(w["top"] for w in body) * MM, 1)
                    row["B"] = round((H - max(w["bottom"] for w in body)) * MM, 1)
                    imgs = [im for im in p.images if im["x1"] - im["x0"] > 20]
                    if imgs:
                        row["imgL"] = round(min(im["x0"] for im in imgs) * MM, 1)
                        row["imgR"] = round((W - max(im["x1"] for im in imgs)) * MM, 1)
                if 0.15 * n < i < 0.7 * n:
                    lines = [l for l in p.extract_text_lines() if len(l["text"]) > 70]
                    for l in lines:
                        for c in l["chars"][:5]:
                            fonts[re.sub(r"^[A-Z]{6}\+", "", c["fontname"])] += 1
                            sizes[round(c["size"], 1)] += 1
                    g = [b["top"] - a["top"] for a, b in zip(lines, lines[1:]) if 0 < b["top"] - a["top"] < 45]
                    if len(g) > 4:
                        ratios.append(statistics.median(g) / statistics.median([c["size"] for l in lines for c in l["chars"][:3]]))
                ev["pages"].append(row)
        ev["body_fonts"] = fonts.most_common(4)
        ev["body_sizes"] = sizes.most_common(4)
        ev["pitch_ratio_median"] = round(statistics.median(ratios), 2) if ratios else None
        full = "\n".join(pages_txt)
        ev["us_only"] = collections.Counter(m.lower() for m in US_ONLY.findall(full)).most_common(15)
        ev["word_and_figure"] = [m.group(0) for m in re.finditer(NUMW, full, re.I)][:10]
        ev["imperial"] = [m.group(0) for m in IMPERIAL.finditer(full)][:10]
        ev["percent_lines"] = sum(1 for l in full.splitlines() if "%" in l and len(l.split()) > 10)
        ev["source_lines"] = sum(1 for l in full.splitlines() if re.match(r"\s*Sources?\s*:", l))
        ev["captions"] = sum(1 for l in full.splitlines() if re.match(r"\s*(Table|Figure|Fig\.)\s+\d+(\.\d+)?\s*[:.\-–]?\s+[A-Z]", l))
        ev["double_quotes"] = len(re.findall(r"[“\"]", full))
        ev["single_quotes_open"] = len(re.findall(r"(?:^|\s)[‘']\w", full))
        (out / f"{tid}.json").write_text(json.dumps(ev, indent=0), "utf-8")
        print(tid, n, "pages")


if __name__ == "__main__":
    main()
