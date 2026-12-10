# ETD Compliance Checker

Checks electronic theses and dissertations (ETDs) against the format requirements of the
University of Zambia *Regulations and Guidelines for Postgraduate Studies* (February 2024):
section 25 (format), section 26 (PhD by cumulative publications) and the programme word limits.

It is a **pre-submission self-check** for students and a **batch tool** for research on
repository-scale compliance. It reports clause by clause; it never "approves" a thesis.

A [DataLab Research Group](https://datalab.unza.zm) project. Web app (live since December 8, 2026):
https://datalab.unza.zm/apps/etd-compliance/ (About page: /apps/etd-compliance/about/)

## Status (v0.8.2)

| | |
|---|---|
| Rule catalogues | Two thesis editions: `unza-2024` (default; February 2024 regulations, 60 rules) and `unza-2015` (March 2015 regulations, section 26, 50 rules; same ids where the requirement is the same); and research proposals, `unza-2024-proposal` (February 2024 regulations 11(e), 23 and 24, 25 rules) |
| Implemented | All 53 automatic rules of 2024 (43 of 2015). Typography and pagination: PRD-01/02/03/04/05/06, PAG-01/02/03/04/06/07. Structure: PRE-01/02/04, ABS-01/02/03/04/06, TXT-01/02/03, LEN-01. Title, copyright and declaration (fuzzy wording): TTL-01 to TTL-07, CPY-01 to CPY-05, DEC-01/02/04, ABS-05. Referencing: REF-01 to REF-04. Language: LNG-01/02/04/05/06/07/08/09. Text-reading: DEC-03, LNG-04 (rule-based first pass; optional LLM second opinion) |
| Self-confirm | 7 manual rules (paper, binding, gazetteers, ...) are listed for the student to confirm |
| LLM layer | Optional and off by default: `--llm URL#MODEL` asks a free open-weight model (e.g. Qwen3-8B through Ollama or vLLM) for a second opinion on DEC-03 and LNG-04. The web service never uses it |
| Accuracy | `analysis/accuracy/`: hand-checked labels for 8 sample theses x automatic rules x both editions; v0.8.1 agreed on 96.5% (2024) and 98.3% (2015) of units; see its README |
| Repository study | `analysis/`: sample drawing from netd.ac.zm, the manifest, and summaries of the batch run over 217 UNZA theses (2015-2025) against both editions |
| Web | FastAPI service with a SQLite job queue and one worker process; Next.js static front end (upload, grouped results, page viewer with the region boxed, "Needs your check" tick list, batch table with CSV/JSON download, print summary), an About page and a Turnitin-style document view (whole thesis, numbered highlights, issue panel linked both ways, layer toggles, bottom sheet on phones). Up to 20 files, 50 MB each and 200 MB together, per check. Uploads are deleted after 24 hours. "Report a wrong result" form under every finding and in the header: emails the finding (never the thesis) to the DataLab team; messages kept 30 days |
| Deployment | Apache + systemd on the DataLab server (API, worker, clean-up timer every 15 minutes); mail settings in a root-only file on the server; see `deploy/README.md` |
| Annotated PDF | The thesis with every fail/warning marked (highlight or rectangle, numbered flag in the margin, a note per issue with rule, clause, message and fix) and a "Compliance summary" cover page; from the web page (follows the layers shown), the API or `etdcheck check --annotate` |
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
etdcheck check thesis.pdf --annotate marked.pdf      # also write the thesis with every issue marked
etdcheck check thesis.pdf --annotate m.pdf --layers fail   # fails only
etdcheck batch theses/ --jobs 4 --out results.jsonl --csv results.csv
etdcheck check old.pdf --profile unza-2015            # March 2015 regulations
etdcheck batch pdfs/ --manifest sample.csv --profile unza-2024,unza-2015   # each file read once, both editions
etdcheck check thesis.pdf --llm http://localhost:11434#qwen3:8b   # optional LLM second opinion (DEC-03, LNG-04)
etdcheck rules                                       # catalogue + implementation status
```

Programmes: `taught_masters`, `masters_monograph`, `masters_publication`, `phd`, `phd_cumulative`.

## Web service

```sh
pip install -e ".[api]"
export ETDCHECK_DATA=/srv/etdcheck/var        # SQLite database, uploads, reports, page images
uvicorn etdcheck.api:app --port 8010          # API (routes /jobs, /rules, /health)
python -m etdcheck.worker                     # one worker: checks queued files one at a time
python -m etdcheck.worker --cleanup           # delete jobs older than 24 hours (run from a timer)

cd web && npm ci && npm run build              # static site in web/out, base path /apps/etd-compliance
```

On the server the static site is served at `/apps/etd-compliance/` and the API is proxied from
`/apps/etd-compliance/api/` to uvicorn (`NEXT_PUBLIC_BASE_PATH` and `NEXT_PUBLIC_API_URL` override
the defaults at build time). For a local trial of both in one process:
`ETDCHECK_WEB_DIR=web/out uvicorn etdcheck.api:app --port 8765`, then open
http://localhost:8765/apps/etd-compliance/ with a worker running.

API: `POST /jobs` (multipart `files` 1..20 PDF/DOCX, 50 MB each, `programme`, optional `profile`),
`GET /jobs/{id}` (status per file, report and page sizes once done), `GET /jobs/{id}/files/{file}/pages/{index}.png`,
`GET /jobs/{id}/files/{file}/annotated.pdf?statuses=fail,warning&categories=TTL,PRD` (annotated PDF of
the layers chosen; cached per layer set and deleted with the job), `GET /jobs/{id}/results.csv|results.json`, `GET /rules`, `GET /health`. Job ids are random 128-bit
tokens; there are no accounts. Each rule in the profile carries a one-line `fix` shown in the UI.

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
  annotate.py annotated PDF; issue numbering shared with web/src/lib/issues.ts
              (tests/fixtures/issues_report.json keeps the two in step)
  api.py      FastAPI service; jobs.py SQLite queue + storage; worker.py job worker and clean-up
web/          Next.js static front end (same stack as Road Condition Monitor)
tests/        synthetic PDFs built per test (one compliant, one violating per rule),
              coverage test, regression on real ETDs in samples/ (not committed)
```

`tests/test_coverage.py` fails if any catalogue rule has no implementation, is not manual and
is not scheduled in its `PENDING` list.

## Documentation

`docs/SRS.md` (requirements, ISO/IEC/IEEE 29148), `docs/SDD.md` (design, IEEE 1016, with UML views) and
`docs/MOCKUPS.md` (mock-ups shown before a build and the screens captured after it, in `docs/mockups/`)
are updated in the same commit as each change.

## Development

```sh
pytest            # synthetic tests; sample tests run if samples/ is populated
sh samples/fetch_samples.sh && pytest -m samples
ruff check . && ruff format --check .
cd web && npm test && npm run lint && npm run build
```

## Licence

AGPL-3.0-or-later (PyMuPDF is AGPL-3.0). Copyright (C) 2026 Lighton Phiri, DataLab Research Group, University of Zambia.
