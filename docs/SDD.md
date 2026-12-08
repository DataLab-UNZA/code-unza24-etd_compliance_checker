# Software Design Description (SDD)
## ETD Compliance Checker: checking UNZA theses and dissertations against the postgraduate format regulations

| Item | Value |
|---|---|
| Document | SDD, structured per IEEE 1016-2009 |
| Requirements | docs/SRS.md (FR-n, NFR-n) |
| Current version | 1.0, December 8, 2026 (software v0.6.0). Next D16. |

## Change history

| Version | Date | Change |
|---|---|---|
| 1.0 | December 8, 2026 | Session 08: first version, written after the fact from the approved architecture (session 02) and the build notes of sessions 03 to 08. D1 to D15. |

How this document is kept: every session that changes the design adds a numbered decision (next free D number, the version and FRs it serves) and updates the views it touches, in the same commit as the code.

## 1. Introduction
This SDD describes how the checker is built: its parts, data, interfaces, the main interactions and the deployment. Readers: developers of later sessions and the maintainer. Design viewpoints follow IEEE 1016: context, composition, logical/data, interface, interaction, deployment.

## 2. Design decisions and rationale

### D1. PyMuPDF for PDF reading; AGPL-3.0 (0.1.0; FR-4; Lighton, December 7, 2026)
Fast (a whole thesis in about 1 to 2 s on CPU), gives span-level font, size, flags and boxes, page labels and renders in one library. Its AGPL-3.0 licence makes the repository AGPL-3.0. pdfplumber (MIT) was the slower fallback.

### D2. Rules as data, logic as code (0.1.0; FR-1, FR-2)
The profile YAML holds text, clause, severity, parameters and fix; `etdcheck/rules/` holds one function per rule id registered with `@rule("PRD-01")`. A coverage test ties the two together. Pattern taken from veraPDF validation profiles.

### D3. One Document model for all inputs (0.1.0; FR-4, FR-10)
`extract/` turns any input into one model (pages, spans, lines, images, labels, outline, structure). Word files are rendered with LibreOffice headless and read as PDFs, plus python-docx declared settings for the layout rules (0.4.0), so every rule has one code path.

### D4. Structure detection in three passes (0.2.0; FR-6)
Outline (bookmarks) first, then on-page headings with fuzzy section names and chapter patterns, then the table of contents resolved to physical pages. Gives ordered preliminaries, chapters, references, appendices and captions to the dependent rules.

### D5. No layout ML in version 1 (0.1.0; FR-5)
The rules need fonts, positions and text, which digital PDFs expose; ML (deepdoctection, YOLO) only helps scanned theses, which are reported as not checkable.

### D6. Fuzzy matching with rapidfuzz for prescribed wording (0.3.0; FR-7)

### D7. SQLite job table and one worker process (0.5.0; FR-19, NFR-9)
No Redis or Celery: the claim is atomic (`BEGIN IMMEDIATE`), WAL mode, a stuck file is re-queued after 30 minutes. Enough for department scale; more workers can run in parallel.

### D8. API and worker inside the package, optional `[api]` extra (0.5.0; Lighton approved, December 8, 2026)
`etdcheck/api.py`, `jobs.py`, `worker.py`; the web app in `web/` at the top level.

### D9. Static Next.js front end, same stack and colours as Road Condition Monitor (0.5.0; NFR-12)
`output: "export"`, base path `/apps/etd-compliance`, no Node process on the server.

### D10. Evidence boxes drawn in the browser over cached page PNGs (0.5.0; FR-21; Lighton approved, December 8, 2026)
Pages are rendered once at 110 dpi; boxes are SVG in PDF points over the image (viewBox = page size), so one image serves any number of findings and layers.

### D11. Issue numbering defined once, implemented twice, tested against one fixture (0.6.0; FR-27)
`number_issues` in `etdcheck/annotate.py` and `numberIssues` in `web/src/lib/issues.ts`; `tests/fixtures/issues_report.json` holds an input and the expected numbering, read by both `tests/test_annotate.py` and `web/tests/issues.test.ts`. Numbers are per finding (not per place) so they stay small and stable when layers change.

### D12. Document view: one scroll, lazy pages, one panel instance (0.6.0; FR-28 to FR-35, NFR-5)
Pages are fixed-size boxes (aspect ratio from `page_sizes`) so the scroll height is known before images load; an IntersectionObserver whose root is the scroll box loads images 1500 px ahead. Flags are placed by `flagPositions` (moved down on overlap; same rule as the PDF). The issue panel is mounted once: a side panel on screens 768 px and wider, a bottom sheet below that (two mounted copies broke the panel-scroll link in testing).

### D13. Annotated PDF with PyMuPDF annotations plus stamped numbers (0.6.0; FR-36 to FR-39)
Highlight annotations on the words whose centre lies in the box (at most 60 words and a box under a quarter of the page), otherwise a rectangle annotation; a dashed rectangle for page-level findings. Pop-up notes are not shown by every viewer or on paper, so each issue's number is also drawn into the page content in the margin and listed on the cover. The cover is HTML laid out with `pymupdf.Story`, inserted before page 1; page labels become Summary-1.. then the original labels shifted; a "Compliance summary" bookmark is added first.

### D14. Annotated PDFs built on demand and cached per layer set (0.6.0; FR-40, NFR-4, NFR-1)
`GET .../annotated.pdf?statuses=&categories=`; cache file `<file dir>/annotated/<statuses>[_<categories>].pdf`; it lives in the job's folder, so the 24-hour clean-up removes it with the job.

### D15. Living documentation (0.6.0; NFR-14; Lighton, December 8, 2026)
SRS, SDD and docs/MOCKUPS.md are updated in the same commit as the code; mock-ups (HTML with a rendered image) are shown to Lighton before a new screen is built, and the built screens are captured after, in `docs/mockups/<version>-<topic>/`.

## 3. Context view

```mermaid
flowchart LR
  S[Student / supervisor<br/>browser] -->|upload, view, download| W[ETD Compliance Checker<br/>datalab.unza.zm/apps/etd-compliance]
  R[Researcher<br/>paper track] -->|etdcheck batch| C[CLI]
  C --> E[Engine + profile]
  W --> E
  N[netd.ac.zm] -->|sample ETDs for tests| T[Test suite]
  G[UNZA PG regulations 2024] -.->|encoded as| P[profiles/unza-2024.yaml]
  P --> E
```

## 4. Composition view

```mermaid
flowchart TB
  subgraph etdcheck[Python package etdcheck]
    X[extract/<br/>pdf.py, docx.py, structure.py, model.py] --> EN[engine.py]
    PR[profile.py + profiles/*.yaml] --> EN
    RU[rules/ one function per rule] --> EN
    EN --> RP[report.py JSON, text, CSV]
    RP --> AN[annotate.py annotated PDF]
    CLI[cli.py check, batch, rules] --> EN
    CLI --> AN
    API[api.py FastAPI] --> JB[jobs.py SQLite store]
    WK[worker.py] --> JB
    WK --> EN
    API --> AN
  end
  subgraph web[web/ Next.js static]
    UP[app/page.tsx upload] --> JOB[app/job/page.tsx]
    JOB --> RV[ReportView summary + PageViewer]
    JOB --> DV[DocumentView]
    JOB --> BT[BatchTable]
    LIB[lib/group.ts, lib/issues.ts, lib/api.ts]
  end
  web -->|HTTP /api| API
```

## 5. Logical / data view

```mermaid
erDiagram
  JOBS ||--o{ FILES : has
  JOBS { text id PK  real created  text programme  text profile }
  FILES { text id PK  text job_id FK  int seq  text name  text format  int bytes  text status  text error  real created  real started  real finished }
```

Files on disk under `ETDCHECK_DATA` (default `./var`): `jobs.sqlite3`; `jobs/<job>/<file>/` holds `upload.pdf|upload.docx`, `render.pdf` (Word), `report.json`, `pages.json` (page sizes in points), `pages/<index>.png`, `annotated/<layers>.pdf`. Everything under `jobs/<job>/` is deleted with the job.

Report JSON (the interface with the paper track, NFR-8): `file, profile, programme, engine_version, pages, scanned, source_format, summary{status: count}, notes[], structure{}, results[{rule, clause, category, severity, status, message, measured{}, evidence[{page_index, page_label, bbox[x0,y0,x1,y1] in PDF points or null, note}]}]`.

Issue (web and PDF): a result with status fail or warning plus its number `n` (D11).

## 6. Interface view

### 6.1 Command line
| Command | Purpose |
|---|---|
| `etdcheck check FILE [--programme P] [--profile ID] [--format text\|json] [--out F] [--only IDS] [--strict] [--annotate OUT.pdf] [--layers fail,warning]` | One file |
| `etdcheck batch DIR [--out results.jsonl] [--csv F] [--jobs N] [--recursive]` | Folder to JSON lines |
| `etdcheck rules [--pending] [--format json]` | Catalogue and status |
| `python -m etdcheck.worker [--once] [--poll S] [--cleanup] [--data DIR]` | Worker; 24-hour clean-up |

### 6.2 HTTP API (relative to the API root, `/apps/etd-compliance/api/` on the server)
| Route | Purpose |
|---|---|
| `POST /jobs` | multipart `files` (1 to 20, 50 MB each), `programme`, optional `profile`; 202 `{job, files}`; 413/415/422 reject the whole upload |
| `GET /jobs/{job}` | status per file, queue position, report and `page_sizes` when done, `expires` |
| `GET /jobs/{job}/files/{file}/pages/{index}.png` | page image (0-based index), cached |
| `GET /jobs/{job}/files/{file}/annotated.pdf?statuses=fail,warning&categories=TTL,PRD` | annotated PDF of the layers chosen; 404 until done; 422 unknown status or section |
| `GET /jobs/{job}/results.json`, `results.csv` | batch downloads |
| `GET /rules?profile=` | sections and rules (clause, text, fix) |
| `GET /health`, `/docs` | health, Swagger |

### 6.3 Screens
| Screen | Route | FRs | Built screens |
|---|---|---|---|
| Upload | `/` | FR-17 | v0.5.0 (session 07 notes) |
| Summary tab | `/job/?id=&file=` | FR-20 to FR-24, FR-43 | `docs/mockups/0.6.0-document_view_built/` |
| Document view tab | `/job/?id=&file=&view=document` | FR-27 to FR-35, FR-40 | `docs/mockups/0.6.0-document_view_built/` |
| Batch table | `/job/?id=` (several files) | FR-25, FR-43 | `docs/mockups/0.6.0-document_view_built/` |

## 7. Interaction view: upload, check, explore, download

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant D as SQLite + files
  participant W as Worker
  B->>A: POST /jobs (files, programme)
  A->>D: job + files rows, uploads (all or nothing)
  A-->>B: 202 {job}
  loop every 2 s until done
    B->>A: GET /jobs/{job}
    A-->>B: status / report + page sizes
  end
  W->>D: claim next queued file
  W->>W: extract (LibreOffice for .docx), structure, rules
  W->>D: report.json, pages.json, status done
  B->>A: GET pages/{i}.png (as pages near the view)
  A->>D: render once, cache
  B->>B: numberIssues, marks, layers (no server call)
  B->>A: GET annotated.pdf?layers of this view
  A->>D: annotate once per layer set, cache
  A-->>B: thesis-annotated.pdf
```

## 8. Deployment view (planned, session 09)

```mermaid
flowchart LR
  U[Browser] -->|HTTPS| WS[DataLab web server<br/>Apache, to be confirmed]
  WS -->|/apps/etd-compliance/ static| O[web/out]
  WS -->|/apps/etd-compliance/api/ proxy| UV[uvicorn etdcheck.api:app<br/>127.0.0.1]
  UV --- DB[(ETDCHECK_DATA<br/>outside web root)]
  WK[etdcheck-worker.service] --- DB
  TM[etdcheck-cleanup.timer hourly] --- DB
```
Server needs Python 3.11+, `pip install -e ".[api]"`, libreoffice-writer (ideally ttf-mscorefonts-installer). Upload limits at the web server must allow 50 MB per file (decision on the request cap in session 09).

## 9. Security and privacy
Unguessable job ids (128 bits) are the only access control (NFR-2); file names are sanitised; types are sniffed from bytes; uploads larger than 50 MB are cut off while streaming; all job data is deleted after 24 hours (NFR-1); CORS only for development; the annotated PDF and page images are served only for finished files of an existing job.

## 10. Requirements traceability

| Requirements | Design | Code | Tests |
|---|---|---|---|
| FR-1 to FR-3, FR-12, FR-13 | D2 | profile.py, rules/, report.py, profiles/unza-2024.yaml | test_coverage.py, test_rules_synthetic.py |
| FR-4 to FR-9, FR-11 | D1, D3 to D6 | extract/, engine.py, rules/ | test_rules_synthetic.py, test_samples.py |
| FR-10, FR-41 | D3 | extract/docx.py | test_docx.py, test_annotate.py::test_docx_annotated_from_rendering |
| FR-14 to FR-16, FR-42 | D2 | cli.py | test_engine_cli.py, test_annotate.py::test_cli_annotate |
| FR-17 to FR-19, FR-26, NFR-1, NFR-2, NFR-9 | D7, D8 | api.py, jobs.py, worker.py | test_api.py |
| FR-20 to FR-25 | D9, D10 | web/src/components/ReportView.tsx, PageViewer.tsx, BatchTable.tsx, lib/group.ts | web/tests/group.test.ts, Playwright walk-through (session notes) |
| FR-27 | D11 | annotate.py, web/src/lib/issues.ts | test_annotate.py::test_numbering_matches_shared_fixture, web/tests/issues.test.ts |
| FR-28 to FR-35, NFR-5 | D12 | web/src/components/DocumentView.tsx, lib/issues.ts | web/tests/issues.test.ts, Playwright walk-through |
| FR-36 to FR-40, FR-43, NFR-4 | D13, D14 | annotate.py, api.py | test_annotate.py, test_api.py::test_annotated_pdf_download |
| NFR-14 | D15 | docs/ | review at each commit |
