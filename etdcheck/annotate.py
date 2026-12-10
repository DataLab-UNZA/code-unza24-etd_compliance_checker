"""Annotated PDF: the checked thesis with every issue marked, like Turnitin's "Current View".

Each fail/warning ("issue") gets one number, in the same order as the web report and document
view: categories in regulation (profile) order, fails before warnings, then rule id. On the
pages, each evidence item is marked with
  * a highlight on the words inside its box (text), or a rectangle (margins, page numbers,
    images, large blocks), or a dashed frame round the page when the finding has no box;
  * a numbered flag stamped in the left margin (part of the page, so it prints and shows in
    every viewer);
  * a pop-up note on the annotation: "n. RULE (clause c) Fail: message Fix: fix".
A "Compliance summary" cover page lists every issue with its number and pages (including
whole-document findings that have no page), and the "Needs your check" tick list.
"""

from __future__ import annotations

import html
import io
import re
from datetime import date
from pathlib import Path

import pymupdf

from .profile import Profile, load_profile

AUTHOR = "ETD Compliance Checker"
ISSUE_STATUSES = ("fail", "warning")
CAP = 30  # marks per issue; the note says "and N more"
COLOURS = {"fail": (0.86, 0.15, 0.15), "warning": (0.96, 0.62, 0.04)}
HIGHLIGHT_MAX_WORDS = 60  # above this (or a box over a quarter of the page) draw a rectangle
LABEL = {"fail": "Fail", "warning": "Warning"}


def _natural(s: str) -> list:
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


def number_issues(report: dict, categories: list[dict]) -> list[dict]:
    """Issues in report order with their numbers (1-based). Must match web/src/lib/issues.ts."""
    order = {c["id"]: i for i, c in enumerate(categories)}
    issues = [r for r in report.get("results", []) if r["status"] in ISSUE_STATUSES]
    issues.sort(key=lambda r: (order.get(r["category"], 99), ISSUE_STATUSES.index(r["status"]), _natural(r["rule"])))
    return [dict(r, n=i) for i, r in enumerate(issues, 1)]


def select(issues: list[dict], statuses: set[str] | None = None, categories: set[str] | None = None) -> list[dict]:
    """The layers switched on: by status and by category. Numbers are kept (stable across layers)."""
    return [i for i in issues if (not statuses or i["status"] in statuses) and (not categories or i["category"] in categories)]


def note_text(issue: dict, fix: str) -> str:
    s = f"{issue['n']}. {issue['rule']} (clause {issue['clause']}) {LABEL[issue['status']]}: {issue['message']}"
    return s + (f" Fix: {fix}" if fix else "")


def _pages(issue: dict) -> str:
    labels = []
    for e in issue.get("evidence", []):
        lab = e.get("page_label") or ""
        if not lab or re.fullmatch(r"p\.\d+", lab):  # unnumbered page: "[N]" (page in the file), never "p. p.N"
            lab = f"[{e['page_index'] + 1}]"
        if lab not in labels:
            labels.append(lab)
    if not labels:
        return "whole document"
    shown = ", ".join(labels[:12]) + (f" and {len(labels) - 12} more" if len(labels) > 12 else "")
    return ("p. " if len(labels) == 1 else "pp. ") + shown


class _Flags:
    """Numbered flags in the left margin, moved down when two would overlap."""

    R = 7.5

    def __init__(self):
        self.used: dict[int, list[tuple[float, float]]] = {}

    def place(self, page: pymupdf.Page, y: float, n: int, colour) -> None:
        taken = self.used.setdefault(page.number, [])
        h = page.rect.height
        y = min(max(y, self.R + 2), h - self.R - 2)
        x = self.R + 3
        while any(abs(y - ty) < 2 * self.R + 1 and abs(x - tx) < 2 * self.R + 1 for tx, ty in taken):
            y += 2 * self.R + 2
            if y > h - self.R - 2:  # column full: start another one to the right
                y, x = self.R + 2, x + 2 * self.R + 3
        taken.append((x, y))
        label = str(n)
        size = 7.5 if len(label) < 3 else 6
        page.draw_circle((x, y), self.R, color=(1, 1, 1), fill=colour, width=0.8, overlay=True)
        w = pymupdf.get_text_length(label, fontname="hebo", fontsize=size)
        page.insert_text((x - w / 2, y + size * 0.36), label, fontname="hebo", fontsize=size, color=(1, 1, 1), overlay=True)


def _mark(page: pymupdf.Page, bbox, colour, note: str, words: list) -> pymupdf.Annot:
    pr = page.rect
    if bbox is None:  # the finding is about the whole page
        a = page.add_rect_annot(pr + (4, 4, -4, -4))
        a.set_border(width=1.2, dashes=[4, 3])
    else:
        r = pymupdf.Rect(bbox) & pr
        inside = [pymupdf.Rect(w[:4]) for w in words if pymupdf.Rect(w[:4]).intersects(r) and r.contains(_centre(w))]
        big = r.get_area() > pr.get_area() / 4
        if inside and len(inside) <= HIGHLIGHT_MAX_WORDS and not big:
            a = page.add_highlight_annot(inside)
            a.set_opacity(0.45)
        else:
            a = page.add_rect_annot(r + (-2, -2, 2, 2))
            a.set_border(width=1.2)
    a.set_colors(stroke=colour)
    a.set_info(title=AUTHOR, content=note, subject="ETD compliance issue")
    a.update()
    return a


def _centre(w) -> pymupdf.Point:
    return pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)


def _cover_html(
    report: dict, issues: list[dict], shown: list[dict], fixes: dict, profile: Profile, manual: list[dict], filtered: str
) -> str:
    e = html.escape
    s = report.get("summary", {})
    counts = ", ".join(
        f"{s.get(k, 0)} {name}" for k, name in [("fail", "fail"), ("warning", "warning"), ("pass", "pass"), ("manual", "need your check")]
    )
    notes = list(report.get("notes", []))
    if report.get("source_format") == "docx":
        notes.append(
            "This Word file was converted to PDF with LibreOffice; the marks are on that rendering, which may differ slightly from Word's layout."
        )
    if report.get("scanned"):
        notes.append(
            "This looks like a scanned (image-only) PDF, so text and layout could not be read: only whole-document findings are listed."
        )
    out = [
        "<h1>ETD compliance summary</h1>",
        f"<p class='meta'>{e(report.get('file', ''))} &middot; {e(profile.title)} &middot; checked {date.today().strftime('%B %-d, %Y')} &middot; checker v{e(report.get('engine_version', ''))}</p>",
        f"<p><b>Results:</b> {e(counts)}.</p>",
        "<p>Each issue has a number. The same number is in a coloured circle in the left margin of every page where the issue was found "
        "(red = fail, amber = warning), and the marked text or region carries a note with the rule, the clause and how to fix it. "
        "This report checks the format against the regulations; it does not approve a thesis.</p>",
    ]
    if filtered:
        out.append(f"<p class='meta'>Showing: {e(filtered)} ({len(shown)} of {len(issues)} issues).</p>")
    for n in notes:
        out.append(f"<p class='note'>{e(n)}</p>")
    out.append("<h2>To fix</h2>")
    if not shown:
        out.append("<p>No issues in the layers shown.</p>")
    for i in shown:
        cls = "fail" if i["status"] == "fail" else "warn"
        fix = fixes.get(i["rule"], "")
        out.append(
            f"<p class='issue'><span class='{cls}'>{i['n']}. {LABEL[i['status']]}</span> "
            f"<b>{e(i['rule'])}</b> (clause {e(i['clause'])}, {e(_pages(i))}): {e(i['message'])}"
            + (f"<br/><i>Fix:</i> {e(fix)}" if fix else "")
            + "</p>"
        )
    if manual:
        out.append("<h2>Needs your check</h2><p class='meta'>These cannot be read from the file. Tick each once you have confirmed it.</p>")
        for m in manual:
            text = next((r.text for r in profile.rules if r.id == m["rule"]), m["message"])
            out.append(f"<p class='tick'>&#9744; {e(text)} ({e(m['rule'])}, {e(m['clause'])})</p>")
    return "\n".join(out)


CSS = """
* {font-family: sans-serif;}
body {font-size: 9.5pt; line-height: 1.3;}
h1 {font-size: 17pt; margin: 0 0 4pt 0; color: #0f766e;}
h2 {font-size: 12pt; margin: 10pt 0 4pt 0; color: #0f766e;}
p {margin: 0 0 4pt 0;}
.meta {color: #64748b; font-size: 8.5pt;}
.note {background-color: #e0f2fe; padding: 3pt;}
.issue {margin-bottom: 5pt;}
.fail {color: #dc2626; font-weight: bold;}
.warn {color: #b45309; font-weight: bold;}
.tick {margin-bottom: 2pt;}
"""


def _cover(body: str) -> pymupdf.Document:
    story = pymupdf.Story(html=body, user_css=CSS)
    rect = pymupdf.paper_rect("a4")
    where = rect + (54, 54, -54, -54)
    fh = io.BytesIO()
    writer = pymupdf.DocumentWriter(fh)
    more = True
    while more:
        dev = writer.begin_page(rect)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    buf = pymupdf.open("pdf", fh.getvalue())
    for k, p in enumerate(buf):  # footer
        p.insert_text((54, rect.height - 30), f"Compliance summary {k + 1}/{len(buf)}  -  {AUTHOR}", fontsize=7, color=(0.4, 0.45, 0.5))
    return buf


def annotate(
    pdf_path: str | Path,
    report: dict,
    profile: Profile | str | None = None,
    statuses: set[str] | None = None,
    categories: set[str] | None = None,
    cap: int = CAP,
) -> bytes:
    """Return the annotated PDF (summary cover page + marked pages) as bytes."""
    prof = profile if isinstance(profile, Profile) else load_profile(profile or report.get("profile") or "unza-2024")
    fixes = {r.id: r.fix for r in prof.rules}
    issues = number_issues(report, prof.categories)
    shown = select(issues, statuses, categories)
    manual = [r for r in report.get("results", []) if r["status"] == "manual"]
    filtered = []
    if statuses and set(statuses) != set(ISSUE_STATUSES):
        filtered.append(" and ".join(LABEL[s] + "s" for s in ISSUE_STATUSES if s in statuses))
    if categories:
        names = {c["id"]: c["name"] for c in prof.categories}
        filtered.append(
            ", ".join(
                names.get(c, c) for c in sorted(categories, key=lambda c: [x["id"] for x in prof.categories].index(c) if c in names else 99)
            )
        )

    doc = pymupdf.open(pdf_path)
    try:
        flags = _Flags()
        words_cache: dict[int, list] = {}
        for i in shown:
            colour = COLOURS[i["status"]]
            ev = [e for e in i.get("evidence", []) if 0 <= e.get("page_index", -1) < len(doc)]
            note = note_text(i, fixes.get(i["rule"], ""))
            if len(ev) > cap:
                note += f" (Marked on the first {cap} of {len(ev)} places; see the summary page.)"
            seen_pages: set[int] = set()
            for e in ev[:cap]:
                page = doc[e["page_index"]]
                words = words_cache.setdefault(page.number, page.get_text("words"))
                _mark(page, e.get("bbox"), colour, note, words)
                if page.number not in seen_pages:  # one flag per issue per page
                    seen_pages.add(page.number)
                    y = e["bbox"][1] + 6 if e.get("bbox") else 20
                    flags.place(page, y, i["n"], colour)
        labels = doc.get_page_labels()
        cover = _cover(_cover_html(report, issues, shown, fixes, prof, manual, "; ".join(filtered)))
        k = len(cover)
        doc.insert_pdf(cover, start_at=0)
        rules = [dict(r, startpage=r["startpage"] + k) for r in labels]
        if not rules:
            rules = [{"startpage": k, "prefix": "", "style": "D", "firstpagenum": 1}]
        doc.set_page_labels([{"startpage": 0, "prefix": "Summary-", "style": "D", "firstpagenum": 1}, *rules])
        toc = doc.get_toc(simple=True)  # already shifted: outline items point at page objects
        doc.set_toc([[1, "Compliance summary", 1], *toc])
        meta = doc.metadata or {}
        meta["subject"] = f"Annotated by {AUTHOR} ({len(shown)} issues marked)"
        doc.set_metadata(meta)
        return doc.tobytes(garbage=3, deflate=True)
    finally:
        doc.close()


def annotated_name(file_name: str) -> str:
    stem = Path(file_name).stem or "thesis"
    return f"{stem}-annotated.pdf"
