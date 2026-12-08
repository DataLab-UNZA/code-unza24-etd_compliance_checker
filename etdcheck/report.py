"""Result objects and the JSON report (shared interface with the paper track)."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import asdict, dataclass, field

# pass/fail/warning: checked; manual: student must self-confirm; na: rule does not apply to
# this programme; not_checkable: the file does not allow the check (e.g. scanned, section not
# found); not_implemented: rule in the catalogue without code yet; engine_error: bug, reported.
STATUSES = ["pass", "fail", "warning", "manual", "na", "not_checkable", "not_implemented", "engine_error"]


@dataclass
class Evidence:
    page_index: int
    page_label: str
    bbox: list[float] | None = None
    note: str = ""


@dataclass
class Result:
    rule: str
    clause: str
    category: str
    severity: str
    status: str
    message: str
    measured: dict = field(default_factory=dict)
    evidence: list[Evidence] = field(default_factory=list)


@dataclass
class Report:
    file: str
    profile: str
    programme: str | None
    engine_version: str
    pages: int
    scanned: bool
    structure: dict
    results: list[Result]
    source_format: str = "pdf"
    notes: list[str] = field(default_factory=list)

    @property
    def summary(self) -> dict:
        counts = {s: 0 for s in STATUSES}
        for r in self.results:
            counts[r.status] += 1
        return counts

    def to_dict(self) -> dict:
        d = asdict(self)
        d["summary"] = self.summary
        order = [
            "file",
            "profile",
            "programme",
            "engine_version",
            "pages",
            "scanned",
            "summary",
            "source_format",
            "notes",
            "structure",
            "results",
        ]
        return {k: d[k] for k in order}

    def to_json(self, indent: int | None = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


def to_text(report: Report, categories: list[dict]) -> str:
    """Plain-text summary grouped by category in regulation order, failures first."""
    rank = {"fail": 0, "engine_error": 1, "warning": 2, "not_checkable": 3, "pass": 4, "manual": 5, "na": 6, "not_implemented": 7}
    out = [f"{report.file}  ({report.pages} pages, profile {report.profile})"]
    s = report.summary
    out.append("  " + ", ".join(f"{k}: {v}" for k, v in s.items() if v))
    for cat in categories:
        rows = sorted((r for r in report.results if r.category == cat["id"]), key=lambda r: (rank[r.status], r.rule))
        if not rows:
            continue
        out.append(f"\n{cat['name']} (s{cat['clause']})")
        for r in rows:
            pages = ", ".join(e.page_label for e in r.evidence[:8])
            more = f" [pages {pages}{' ...' if len(r.evidence) > 8 else ''}]" if pages else ""
            out.append(f"  {r.status.upper():<15} {r.rule:<7} {r.message}{more}")
    return "\n".join(out)


def batch_csv(reports: list[dict]) -> str:
    """One row per (file, rule) for spreadsheets and the paper track's joins."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["file", "rule", "category", "severity", "status", "message"])
    for rep in reports:
        for r in rep.get("results", []):
            w.writerow([rep["file"], r["rule"], r["category"], r["severity"], r["status"], r["message"]])
    return buf.getvalue()
