# ETD Compliance Checker

Checks electronic theses and dissertations (ETDs) against the format requirements of the
University of Zambia *Regulations and Guidelines for Postgraduate Studies* (February 2024):
section 25 (format), section 26 (PhD by cumulative publications) and the programme word limits.

It is a **pre-submission self-check** for students and a **batch tool** for research on
repository-scale compliance. It reports clause by clause; it never "approves" a thesis.

A [DataLab Research Group](https://datalab.unza.zm) project. Planned web app:
https://datalab.unza.zm/apps/etd-compliance/

## Status (v0.4.0)

| | |
|---|---|
| Rule catalogue | 60 rules in `etdcheck/profiles/unza-2024.yaml` (text, clause, severity, parameters) |
| Implemented | 51 rules. Typography and pagination: PRD-01/02/03/04/05/06, PAG-01/02/03/04/06/07. Structure: PRE-01/02/04, ABS-01/02/03/04/06, TXT-01/02/03, LEN-01. Title, copyright and declaration (fuzzy wording): TTL-01 to TTL-07, CPY-01 to CPY-05, DEC-01/02/04, ABS-05. Referencing: REF-01 to REF-04. Language: LNG-01/02/05/06/07/08/09 |
| Self-confirm | 7 manual rules (paper, binding, gazetteers, ...) are listed for the student to confirm |
| Pending | 2 rules (DEC-03, LNG-04: optional LLM layer), reported as `not_implemented` (never silently skipped); see `etdcheck rules --pending` |
| Input | Digital PDF and DOCX. Scanned PDFs are reported as not checkable. DOCX is rendered to PDF with LibreOffice (headless) so every rule runs on one path, and the settings declared in the file (section page size and margins, body font, size and line spacing) decide PRD-01 to PRD-06 and ABS-04; reports note that LibreOffice may lay out slightly differently from Word |

## Install and run

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
# DOCX input also needs LibreOffice on PATH (soffice), e.g. sudo apt install libreoffice-writer

etdcheck check thesis.pdf                            # grouped text summary
etdcheck check thesis.pdf --format json --out r.json  # full JSON report
etdcheck check thesis.pdf --programme taught_masters  # programme-specific rules
etdcheck check thesis.docx                           # DOCX (LibreOffice rendering + declared settings)
etdcheck batch theses/ --jobs 4 --out results.jsonl --csv results.csv
etdcheck rules                                       # catalogue + implementation status
```

Programmes: `taught_masters`, `masters_monograph`, `masters_publication`, `phd`, `phd_cumulative`.

## Report

One JSON object per thesis: `file, profile, programme, engine_version, pages, scanned, summary,
source_format, notes, structure, results[]` (`source_format` is `pdf` or `docx`; `notes` carries
report-level caveats such as the DOCX rendering note). For DOCX layout rules, `measured.source` is
`declared` and the rendered measurement sits under `measured.rendered`. Each result has `rule, clause, category, severity, status, message,
measured, evidence[]`; evidence gives `page_index` (0-based), `page_label` (printed number or
`p.N`), and a `bbox` in PDF points where relevant. Statuses: `pass`, `fail` (a "shall" is
broken), `warning` (a should/preferred is not met), `manual`, `na`, `not_checkable`,
`not_implemented`, `engine_error`.

## Design

```
etdcheck/
  profiles/   rule catalogues (YAML): text/params/severity live here, not in code
  extract/    PDF -> Document model (PyMuPDF): spans with font/size/bbox, lines, images,
              printed page numbers detected from the page content, running headers, outline;
              structure.py: outline -> on-page headings (fuzzy section names, chapter
              patterns) -> table of contents (entries resolved to physical pages); gives
              ordered preliminaries, chapters, references, appendices, captions
  rules/      one function per rule id, registered with @rule("PRD-01")
  engine.py   profile x Document -> Report
  cli.py      etdcheck check | batch | rules
tests/        synthetic PDFs built per test (one compliant, one violating per rule),
              coverage test, regression on real ETDs in samples/ (not committed)
```

`tests/test_coverage.py` fails if any catalogue rule has no implementation, is not manual and
is not scheduled in its `PENDING` list.

## Development

```sh
pytest            # synthetic tests; sample tests run if samples/ is populated
sh samples/fetch_samples.sh && pytest -m samples
ruff check . && ruff format --check .
```

## Licence

AGPL-3.0-or-later (PyMuPDF is AGPL-3.0). Copyright (C) 2026 Lighton Phiri, DataLab Research Group, University of Zambia.
