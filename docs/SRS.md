# Software Requirements Specification (SRS)
## ETD Compliance Checker: checking UNZA theses and dissertations against the postgraduate format regulations

| Item | Value |
|---|---|
| Document | SRS, structured per ISO/IEC/IEEE 29148:2018 |
| Product | ETD Compliance Checker (`etdcheck`), DataLab Research Group, University of Zambia |
| Repository | DataLab-UNZA/code-unza24-etd_compliance_checker |
| Address | https://datalab.unza.zm/apps/etd-compliance/ (live since December 8, 2026) |
| Owner | Lighton Phiri (Principal Investigator) |
| Current version | 1.10, December 16, 2026 (software v0.8.5). Next FR-64, next NFR-19. |

## Change history

| Version | Date | Change |
|---|---|---|
| 1.0 | December 8, 2026 | Session 08: first version, written after the fact from the decisions of tool sessions 02 to 08 (the approved architecture and development plan, the rule catalogue and the build notes) so that from now on every change is recorded here. FR-1 to FR-48, NFR-1 to NFR-14. Requirements met by v0.1.0 to v0.6.0 are marked with the version that met them. |
| 1.1 | December 8, 2026 | Session 09: deployed on the DataLab server (Apache, systemd); FR-44 and FR-45 met; FR-49 (200 MB per check) added; NFR-1 clean-up timer every 15 minutes; NFR-13 upload limits decided; NFR-15 (shared-server resource limits) added. Software v0.7.0. |
| 1.2 | December 8, 2026 | Session 10: FR-46 (unza-2015 profile and the regulations chooser, mock-up 0.8.0 r1), FR-47 (DEC-03 and LNG-04: rule-based first pass, optional LLM second opinion) and FR-48 (repository batch run) met; FR-50 (Change regulations) and FR-51 (Report a wrong result form, planned) added; NFR-16 (no LLM in the web service) added; DEC-04's clause note corrected to 2015 26.2(d). Full coverage in both profiles. Software v0.8.0. |
| 1.3 | December 9, 2026 | Session 11: FR-51 (Report a wrong result form, mock-up 0.8.0 r1 approved) met; NFR-17 (form privacy and abuse limits) added; the About page (with a privacy line on reports) and the DataLab Apps entry (Drupal node 97, revision 240) link to the now public source code. Deployed December 9, 2026. Software v0.8.1. |
| 1.4 | December 10, 2026 | Session 12: FR-52 (research proposals against sections 11(e), 23 and 24 of the February 2024 regulations; Lighton's urgent request, December 10, 2026), FR-53 (scanned preliminary pages reported for checking by eye), FR-54 (accuracy evaluation kept in the repository); NFR-18 (phone header on one line, mock-up 0.8.2 r1 approved). Rule decisions by Lighton, December 10, 2026: ABS-02 judges page length only; LNG-01 reports any US spelling; 2015 TTL-07 fails a date with day or month and a missing 'THE'. |
| 1.5 | December 10, 2026 | Session 13: FR-55 (proposal wording on the upload page, mock-up 0.8.3 r1 approved by Lighton, December 10, 2026), FR-56 (proposal checks validated on 11 real proposals, with the fixes they showed), FR-57 (evaluation data version-controlled; session 12's labels rebuilt and verified). Software v0.8.3. |
| 1.6 | December 10, 2026 | Session 14: FR-58 (held-out evaluation on 8 theses not used for development, plan approved by Lighton, December 10, 2026; v0.8.3 89.4% (2024) and 89.8% (2015) against frozen labels). Lighton accepted Claude's labels for the session 12 adjudication sample (single-labeller evaluation). No software change. |
| 1.10 | December 16, 2026 | Session 17: FR-62 (seven rule interpretations decided by Lighton, December 16, 2026, so the tool and the paper's annotation guide agree) and FR-63 (fixes for the second held-out set's errors). Regression lines (session 17 labels): development set 99.8% (2024) / 99.7% (2015), first held-out set 99.8% / 99.7%, second held-out set 98.6% / 98.3%; no unit got worse. Published held-out estimates stay v0.8.3 (first set) and v0.8.4 (second set). Software v0.8.5. |
| 1.9 | December 16, 2026 | Session 16: FR-61 (second held-out evaluation on 8 theses never seen, draw approved by Lighton, December 16, 2026; labels frozen before the run; v0.8.4 86.3% (2024) and 87.8% (2015) against frozen labels, 88.2% and 90.4% reviewed). Errors reported, not fixed. No software change. |
| 1.8 | December 16, 2026 | Session 15 (continued): Figure 1 (system context) in 2.1 and Figure 2 (use cases) in 2.2, at Lighton's request for design artefacts in the documents. No requirement changed. |
| 1.7 | December 11, 2026 | Session 15: FR-59 (fixes for the v0.8.3 errors found on the held-out set) and FR-60 (rule interpretations decided by Lighton, December 11, 2026: TTL-06 strict wording; LNG-08 any outer double quotation marks; PAG-07 centred on the page; ABS-04 Word 'multiple 1.15' is not single; TXT-01 "Background" as Chapter One and a Discussion section inside Findings accepted). Development set v0.8.4: 99.8% (2024) and 99.7% (2015), no regression; held-out set used for regression only (the held-out figure stays v0.8.3). Software v0.8.4. |

How this document is kept: every session that adds or changes behaviour adds requirements here (next free number, who decided and when, the version that meets it) and a line in this change history, in the same commit as the code. Requirements are never renumbered; a dropped requirement is struck through with the reason.

## 1. Introduction

### 1.1 Purpose
This SRS states what the ETD Compliance Checker must do. It is written for Lighton Phiri (owner), developers of later sessions, the paper track (etdcheckpaper26), which uses the checker's output for its evaluation, and any future maintainer (for example the DataLab server administrator).

### 1.2 Scope
The checker reads an electronic thesis or dissertation (ETD) as a PDF or Word (.docx) file and reports, clause by clause, how far its format follows the University of Zambia "Regulations and Guidelines for Postgraduate Studies" (February 2024), sections 25 and 26 and the programme word limits in section 3, or, for older theses, the March 2015 "Regulations for Postgraduate Training", section 26. It is a self-check for students before submission and a batch tool for research; it never approves a thesis. In scope: the rule catalogue, the checking engine, a command line, a web service with a job queue, a web interface (summary, document view, batch table) and an annotated PDF. Out of scope for version 1: user accounts, checking content quality or plagiarism, OCR of scanned theses, and paid AI services.

### 1.3 Definitions
| Term | Meaning |
|---|---|
| ETD | Electronic thesis or dissertation |
| Rule | One requirement of the regulations, with an id (e.g. PRD-05), the clause it comes from, a check type and a severity, kept in a profile |
| Profile | A versioned YAML rule catalogue for one edition of the regulations (`unza-2024`, the default, and `unza-2015`; a rule that says the same thing in both keeps the same id) |
| Finding | The result of one rule on one file: pass, fail, warning, needs your check (manual), does not apply (na), could not check (not_checkable), not checked yet (not_implemented) or checker error (engine_error) |
| Issue | A finding with status fail or warning; issues are numbered in report order |
| Evidence | Where a finding was found: physical page index, printed page label and, where known, a box on the page |
| Job | One upload of 1 to 20 files, identified by an unguessable id |
| Layer | A group of issues the reader can show or hide (fails, warnings, each section of the regulations) |

### 1.4 References (original sources)
1. University of Zambia, Regulations and Guidelines for Postgraduate Studies, February 2024. https://graduate.unza.zm/images/files/PG_Regulations_Guidelines_rev.pdf
2. University of Zambia, Regulations for Postgraduate Training, March 2015. https://graduate.unza.zm/images/files/pg_regulations.pdf
3. Chibesa, Shansonga, Muwele, Mooka and Phiri, Automatic Electronic Thesis and Dissertation Guidelines Verification (ICT 4014 capstone, 2024). https://datalab.unza.zm/publications/85
4. ISO/IEC/IEEE 29148:2018, Systems and software engineering — Life cycle processes — Requirements engineering.
5. Rule catalogues: `etdcheck/profiles/unza-2024.yaml` (60 rules) and `etdcheck/profiles/unza-2015.yaml` (50 rules); part of this specification, see section 3.2.
6. Existing checkers analysed in session 02 (veraPDF https://docs.verapdf.org/validation/, PAC https://pac.pdf-accessibility.org, Adobe Acrobat accessibility checker) and Turnitin Feedback Studio (session 08, https://help.turnitin.com/feedback-studio/lti/instructor/feedback-studio-navigation/using-feedback-studio.htm).

## 2. Overall description

### 2.1 Product perspective
A new product, built from scratch (Lighton, December 7, 2026: the 2024 capstone code is not reused). It continues the capstone's aim with a rule catalogue, a tested engine and a web service on the DataLab server beside Road Condition Monitor. It can later act as a quality gate for the Zambia National ETD Portal (netd.ac.zm).

![Figure 1. System context](figures/fig-srs-1-context.png)

*Figure 1. System context: who uses the checker, its parts, and the regulations and theses it draws on. Source: `figures/fig-srs-1-context.mmd`.*

### 2.2 Stakeholders and user classes
| User class | Needs |
|---|---|
| Postgraduate student (main user) | Upload a draft, see what does not follow the regulations, where, and how to fix it; print or download the result for a supervisor |
| Supervisor / examiner | Read a student's report or annotated PDF; examiners asked that the tool not be prescriptive (capstone interviews), hence "self-check" |
| Postgraduate coordinator / Directorate | Check several theses at once (batch table, CSV) |
| Researcher (paper track) | Batch CLI with JSON per rule, for accuracy evaluation and repository-scale compliance trends |
| Administrator | Deploy, monitor, clean up |

![Figure 2. Use cases](figures/fig-srs-2-use_cases.png)

*Figure 2. Use cases by user class (FR-17 to FR-52). Source: `figures/fig-srs-2-use_cases.mmd`.*

### 2.3 Operating environment
Python 3.11+, PyMuPDF; LibreOffice (headless) for Word files; FastAPI + uvicorn; SQLite; a static Next.js site served by the DataLab web server (Apache per the Road Condition Monitor notes; to be confirmed in session 09). Browsers: current Chrome, Firefox, Safari and Edge, on computers and phones.

### 2.4 Constraints
- AGPL-3.0 licence (PyMuPDF) (Lighton, December 7, 2026).
- No paid AI API; any LLM work uses free open-weight models only (Lighton, December 7, 2026).
- Real ETDs are never committed to the repository (samples are fetched from netd.ac.zm).
- Nothing that depends on others acting (e.g. DNS changes): hosted under datalab.unza.zm/apps/.
- Commits authored as Lighton Phiri only.

### 2.5 Assumptions and dependencies
Digital (text) PDFs expose fonts, positions and text; Word files render in LibreOffice close to Word; the regulations' text is as in reference 1 (where the 2015 and 2024 editions conflict, the 2024 edition applies, with an unza-2015 profile planned for older theses).

## 3. Requirements

Priorities use MoSCoW: M = must, S = should, C = could, W = won't in version 1. "Met" gives the software version that first met the requirement.

### 3.1 Functional requirements

| ID | Requirement (who decided, date) | Priority | Met |
|---|---|---|---|
| FR-1 | The rules live in a versioned YAML profile, one rule per requirement, each with id, clause, text, check type (deterministic, fuzzy, llm, manual), severity, the programmes it applies to and parameters; code holds only the logic (Lighton approved plan, December 7, 2026). | M | 0.1.0 |
| FR-2 | The profile covers ALL requirements of sections 25 and 26 and the programme word limits; a coverage test fails if a catalogue rule has no implementation, is not manual and is not listed as pending (Lighton, December 7, 2026). | M | 0.1.0 |
| FR-3 | Every rule gives one of eight statuses (pass, fail, warning, manual, na, not_checkable, not_implemented, engine_error); no rule is silently skipped (plan, December 7, 2026). | M | 0.1.0 |
| FR-4 | The checker reads digital PDFs: text, fonts, sizes, positions, images, page sizes, printed page numbers, running headers and the outline (plan, December 7, 2026). | M | 0.1.0 |
| FR-5 | A scanned (image-only) PDF is detected and its layout rules reported as not_checkable with a plain explanation (plan, December 7, 2026). | M | 0.1.0 |
| FR-6 | The checker finds the parts of the thesis (title page, copyright, declaration, approval, abstract, acknowledgements, contents and lists, chapters, references, appendices, captions) from the outline, then on-page headings, then the table of contents (session 04, December 7, 2026). | M | 0.2.0 |
| FR-7 | Prescribed wording (submission statement, copyright line, declaration) is checked by fuzzy matching and the difference is reported (session 05, December 7, 2026). | M | 0.3.0 |
| FR-8 | Implementation decisions confirmed by Lighton: LNG-01 accepts -ize; REF-01 numeric or footnote styles give a warning; TTL-07 a date with a day passes; DEC-01/02 wording under another heading is accepted and reported (Lighton, December 8, 2026). | M | 0.4.0 |
| FR-9 | Ambiguous clauses: PRE-01 accepts either copyright/title order and reports it; ABS-02 enforces both 500 words and one page; PRD-04 accepts double or 1.5 spacing; DEC-04 Certificate of Approval is information only (Lighton, December 7, 2026). | M | 0.2.0 |
| FR-10 | Word (.docx) files are rendered to PDF with LibreOffice so all rules run on one path; the page size, margins, body font, size and line spacing declared in the file decide PRD-01 to PRD-06 and ABS-04; the report notes that LibreOffice may lay out slightly differently from Word (session 06, December 8, 2026). | M | 0.4.0 |
| FR-11 | The programme type (taught Master's, Master's by monograph, Master's by publication, PhD, PhD by publications) is chosen by the user and switches programme-specific rules (word limits, THESIS/DISSERTATION) (plan, December 7, 2026). | M | 0.2.0 |
| FR-12 | Each finding carries the rule, clause, category, severity, status, a message with what was measured, the measured values and evidence (page index, printed label, box) (plan section 4, December 7, 2026). | M | 0.1.0 |
| FR-13 | Each rule has a one-line "how to fix" shown to students; the rule text is unchanged (Lighton, December 8, 2026). | M | 0.5.0 |
| FR-14 | CLI `etdcheck check` gives a grouped text summary or JSON; `--only` limits rules; `--strict` exits 1 on any fail (plan, December 7, 2026). | M | 0.1.0 |
| FR-15 | CLI `etdcheck batch` checks every PDF/DOCX in a folder in parallel to JSON lines (one per file) and optionally CSV (one row per file and rule), for the paper track (plan, December 7, 2026). | M | 0.1.0 |
| FR-16 | CLI `etdcheck rules` lists the catalogue with implementation status; `--pending` lists only unimplemented rules (session 03, December 7, 2026). | S | 0.1.0 |
| FR-17 | Web upload: drag and drop or choose 1 to 20 PDF/DOCX files, at most 50 MB each; programme type required; profile defaults to UNZA 2024; type, size and count checked before upload; a privacy line explains the 24-hour deletion (Lighton, December 8, 2026: 20 files). | M | 0.5.0 |
| FR-18 | The server sniffs each file's type from its bytes and rejects the whole upload if any file is refused (all or nothing) (session 07, December 8, 2026). | M | 0.5.0 |
| FR-19 | Files are checked by a background worker; the page shows queued (with position), running, done or error per file and updates by itself every 2 seconds (session 07). | M | 0.5.0 |
| FR-20 | Results page (Summary tab): header with counts, scanned and DOCX notes; findings grouped by section of the regulations in regulation order, fails first, sections with fails open; each finding shows status, rule, clause, message, fix (fail/warning) and page chips (session 07; checker analysis items 2 to 5). | M | 0.5.0 |
| FR-21 | Details panel: the page image with the finding's region boxed, previous/next across its evidence (arrow keys), requirement text and how to fix; Esc closes; full screen on phones (Lighton approved, December 8, 2026: boxes drawn in the browser). | M | 0.5.0 |
| FR-22 | "Needs your check" tick list for manual rules; ticks kept in the browser per job and file (session 07). | M | 0.5.0 |
| FR-23 | "Not checked" list (does not apply, not checked yet), collapsed (session 07). | S | 0.5.0 |
| FR-24 | Print summary: a "To fix" list and the self-confirmed list, for saving as PDF (session 07). | S | 0.5.0 |
| FR-25 | Batch table for several files: files by sections, red fails, amber warnings, green tick, a Fails column, CSV and JSON download (session 07). | M | 0.5.0 |
| FR-26 | Results stay available through the job link for 24 hours and the page says when they will be deleted (session 07). | M | 0.5.0 |
| FR-27 | Issues (fails and warnings) are numbered 1..n in report order: sections in regulation order, fails before warnings, then rule id; one number per finding, used on every page where it was found; the same numbering in the web view and the annotated PDF (Lighton, December 8, 2026, Turnitin model). | M | 0.6.0 |
| FR-28 | Document view tab: the whole thesis as one scroll of page images, loaded as the reader approaches them (Lighton, December 8, 2026). | M | 0.6.0 |
| FR-29 | On each page, every issue with a box is shaded (red fail, amber warning); a finding about a whole page is shown as a dashed frame; a numbered flag sits in the left margin once per issue per page; flags never overlap (Lighton, December 8, 2026). | M | 0.6.0 |
| FR-30 | Issue panel beside the pages: "Whole document" issues first (no page), then issues by section, each numbered, with status, rule, clause and message; the selected issue shows its fix and its pages (Lighton, December 8, 2026). | M | 0.6.0 |
| FR-31 | Two-way linking: choosing an issue in the panel scrolls the pages to it and makes its marks pulse; choosing a mark or flag on a page selects the issue in the panel and opens a note on the page with the message and fix (Lighton, December 8, 2026). | M | 0.6.0 |
| FR-32 | Previous/next issue buttons and keys j/k step through the visible issues, wrapping round (Lighton approved plan, December 8, 2026). | S | 0.6.0 |
| FR-33 | Layers: the reader can show or hide fails, warnings and each section that has issues, and show all again; numbers do not change when layers change (Lighton, December 8, 2026). | M | 0.6.0 |
| FR-34 | Zoom (60 to 200 %) and a page-number box to jump to a page (plan approved, December 8, 2026). | S | 0.6.0 |
| FR-35 | On phones the issue panel is a bottom sheet over the pages (Lighton, December 8, 2026). | M | 0.6.0 |
| FR-36 | Annotated PDF: the thesis with each issue marked: a highlight on the words inside its box, or a rectangle for margins, page numbers, images and large blocks, or a dashed frame for page-level findings; red fail, amber warning (Lighton, December 8, 2026). | M | 0.6.0 |
| FR-37 | In the annotated PDF each issue's number is printed in a coloured circle in the left margin (so it shows in every viewer and on paper) and each mark carries a note "n. RULE (clause c) Fail/Warning: message Fix: fix" from "ETD Compliance Checker" (Lighton approved recommendation, December 8, 2026). | M | 0.6.0 |
| FR-38 | The annotated PDF starts with a "Compliance summary" cover: counts, how to read the marks, notes (Word rendering, scanned file, layers shown), the numbered "To fix" list with pages, including issues with no page, and the "Needs your check" tick list (Lighton, December 8, 2026: cover page chosen). | M | 0.6.0 |
| FR-39 | At most 30 marks per issue in the annotated PDF; the note says how many places were marked of how many (plan approved, December 8, 2026). | S | 0.6.0 |
| FR-40 | The annotated PDF downloaded from the document view follows the layers switched on ("this view"); from the summary page and the batch table it has all fails and warnings (Lighton, December 8, 2026, Turnitin "Current View"). | M | 0.6.0 |
| FR-41 | A Word file's annotated PDF marks the LibreOffice rendering and says so on the cover (plan approved, December 8, 2026). | M | 0.6.0 |
| FR-42 | CLI `etdcheck check --annotate OUT.pdf [--layers fail,warning]` writes the annotated PDF (plan approved, December 8, 2026). | S | 0.6.0 |
| FR-43 | Summary page buttons "View in document", "Download annotated PDF" and "Print summary"; a "Marked PDF" link per file in the batch table (plan approved, December 8, 2026). | M | 0.6.0 |
| FR-44 | Deployment at https://datalab.unza.zm/apps/etd-compliance/ with the API under /apps/etd-compliance/api/ (plan, December 7, 2026; deployment plan approved by Lighton, December 8, 2026). | M | 0.7.0 |
| FR-45 | An About page: what the checker checks, which regulations, that it does not approve a thesis, and the privacy policy (plan section 5, December 7, 2026; mock-up 0.7.0 r1 approved by Lighton, December 8, 2026). Linked from the header of every page and from the DataLab Apps page (Lighton, December 8, 2026). Its rule counts follow the profile (tested). | S | 0.7.0 |
| FR-46 | A profile for the March 2015 regulations (unza-2015, section 26) selectable for older theses: chosen on the upload page ("Which regulations?", February 2024 by default; mock-up 0.8.0 r1, plan approved by Lighton, December 8, 2026), with `--profile` in the command line and `profile` in the API; the edition is shown on the results, the print summary and the annotated PDF cover; the About page gives the counts for both editions (session 02, December 7, 2026; session 10). | S | 0.8.0 |
| FR-47 | DEC-03 and LNG-04 are checked by a rule-based first pass everywhere (published-work signals vs the declaration; roman-type loan phrases and Bantu-shaped words not in the English word list), with an optional LLM second opinion behind `--llm URL#MODEL` (OpenAI-style endpoint: Ollama, vLLM, llama.cpp), free open-weight models only (default Qwen3-8B), never in the web service (NFR-16) (Lighton, December 7, 2026; plan approved December 8, 2026). | C | 0.8.0 |
| FR-48 | Repository batch run for the paper track: a stratified sample of UNZA theses from the national ETD portal (`analysis/sample_repository.py`, 20 per year 2015-2025, up to 4 doctoral, fixed seed), each read once and checked against both editions (`etdcheck batch --manifest --profile unza-2024,unza-2015`), summarised by rule, year and level (`analysis/summarise_batch.py`) (plan, December 7, 2026; session 10). | S | 0.8.0 |
| FR-49 | A check is refused, with nothing kept, when its files together exceed 200 MB; the upload page warns before sending and explains the web server's refusal in plain words (Lighton approved, December 8, 2026). | M | 0.7.0 |
| FR-50 | "Change regulations": the files of a check can be checked again against the other edition without uploading them again (`POST /jobs/{id}/recheck`); the new check keeps the original upload time, so the files are still deleted 24 hours after upload (Lighton approved the plan, December 8, 2026). | S | 0.8.0 |
| FR-51 | "Report a wrong result": a form under every finding and in the header sends the rule, clause, status, message, file name, edition, programme and the user's words (and optional reply address) by email to datalab@unza.zm and lighton.phiri@unza.ac.zm; the user can untick the finding and file name; the thesis is never sent. Also linked from the About page. If sending fails, the form asks the user to email lighton.phiri@unza.ac.zm (Lighton, December 8, 2026; mock-up 0.8.0 r1 approved and sending account lighton.phiri@unza.ac.zm agreed, December 9, 2026). | S | 0.8.1 |
| FR-52 | Research proposals: the checker has a third choice, "Research proposal" (profile `unza-2024-proposal`, 25 rules), for Master's and PhD proposals against the February 2024 regulations 11(e), 23 and 24: cover page (centred, unnumbered, the 23.1.2(iii) statement, "THE UNIVERSITY OF ZAMBIA, LUSAKA" and the year only), recommended length (10 pages), 12 pt Times New Roman and 1.5 spacing (warnings, as 23.1.1 only recommends them), title of at most 20 words, the sections of 24.1-24.4 as headings and their order, framework compulsory for PhD, at most 3/5 specific objectives, References not Bibliography, at least 10 journal articles from the past ten years, ethics clearance stated, appendix labels; content items (SMART objectives, literature critique, the summary of 1, 3 or 5 pages) are listed for the student to confirm. A proposal result has no "Change regulations". Requested by Lighton, December 10, 2026; the chooser card was built without a separate mock-up because of the urgency and was shown to him built. | Must | 0.8.2 |
| FR-53 | A scanned (image-only) page among the preliminaries is reported for checking by eye: DEC-04 (2015) returns "not checkable" naming the scanned page instead of "not found", and PAG-01 warns that a scanned page's number cannot be read (scans whose number is read from the page are not reported). Found in the session 12 accuracy evaluation (7245's signed Approval page). | Should | 0.8.2 |
| FR-54 | Accuracy evaluation: the hand-checked gold labels (8 sample theses x automatic rules x both editions, frozen from the v0.8.1 run), the scoring script and per-rule results are kept in `analysis/accuracy/` so each release can be re-scored (`score.py score`). | Should | 0.8.2 |
| FR-55 | When "Research proposal" is chosen, the upload page speaks of proposals: heading "Check your research proposal", an introduction naming sections 23 and 24 and what is checked, a note that the quality of the title, problem statement, objectives, literature review and design and the separate summary are for the student to check, a programme hint naming what depends on the programme (statement, number of objectives, framework) and a "Not an approval" line about the supervisor and the departmental presentation; the thesis choices keep their wording. Mock-up 0.8.3 r1 approved by Lighton as drawn, December 10, 2026. | Should | 0.8.3 |
| FR-56 | The proposal checks are validated on real proposals: 11 proposals (8 PhD, 3 Master's) that Lighton reviewed as supervisor or Postgraduate Coordinator, used with his approval (December 10, 2026), processed privately and recorded anonymously in `analysis/proposals/README.md`. They showed, and v0.8.3 fixes: headings found in figures and abbreviation lists and compound headings missed (PRP-03, PRP-09), list numbers on their own line (PRP-05), label rows and 'By' read as the title (PRP-02), the reference list not found or split (REF-02, REF-03, PRP-07), no cover year (PRP-07) and the thesis wording in TTL-06's message. Thesis results are unchanged (FR-57). | Must | 0.8.3 |
| FR-57 | The evaluation data are kept in the repository, not only in a session's workspace: `gold_overrides.csv`, `gold_labels.csv`, `adjudication_sample.csv`, `manifest.csv`, per-rule results and each release's run reduced to rule and status (`runs/`, no thesis text). Session 12's files were lost with its workspace; `rebuild_gold.py` rebuilt them from the v0.8.1 and v0.8.2 runs and the adjudication sheet, and they reproduce session 12's four published figures exactly. | Should | 0.8.3 |
| FR-58 | Held-out evaluation: 8 UNZA theses drawn with a fixed seed from the session 10 repository sample, excluding the development theses (`analysis/heldout/`), labelled by hand from engine-free evidence and frozen before the checker was run on them; each release is scored against the frozen labels and the documented corrections (`score_heldout.py`, Wilson 95% intervals). The held-out figure of a release is reported only for releases made before the set's errors were seen (v0.8.3: 89.4% of 424 units for 2024, 89.8% of 344 for 2015); later releases use the set for regression. | Should | 0.8.3 |
| FR-59 | The v0.8.3 errors found on the held-out set are fixed (session 15): contents pages whose first line is a chapter entry ("CHAPTER TWO: LITERATURE REVIEW ....", entries with the page number on the next line) are read as contents, not as the main text; headings ending in dot leaders are contents entries; lists set mid-page below another list are found; "SIGNED DECLARATION" and "NOTICE OF COPY RIGHT" headings; "this work is mine"; DEC-04 counts '……' signature columns; CPY-02 to CPY-05 do not apply when there is no copyright page or no '©' line, a '©' line naming the University of Zambia fails CPY-04, and a name below '© 2018' is compared; LNG-01 no longer reads 'literal' as 'liter'; LNG-02 ignores upper-case 'MI', 'FT' (acronyms); LNG-04 ignores name fragments (Itezhi-tezhi, Ng‟umbo), words in italics nearly everywhere, missing spaces ('ofthe') and prefixed compounds ('nonlife'); REF-04 does not start an entry at a place of publication ('Washington, Dc:'); PRE-04 reads 'Table 1. 1' and repeated table numbers; PRD-02 ignores ruled tables and the end matter; PAG-01 finds a centred number above figure text; PAG-04 reports Arabic numbering that starts above 1 and ignores a stray title-page number of another kind; TTL-07 (2024) fails a missing 'The' and both editions fail a partner university named on the same line. Regression tests on the held-out theses (`tests/test_heldout.py`, skipped when the PDFs are absent). | Must | 0.8.4 |
| FR-60 | Rule interpretations decided by Lighton, December 11, 2026 (one form, with Claude's recommendations): TTL-06 compares the submission statement strictly ('of the degree' for 'for the award of the degree' fails; recommendation to accept was not taken); LNG-08 flags any outer double quotation marks (3 or more pairs not nested in single marks), not only a double-mark majority; PAG-07 measures centring from the page centre, not the text block (recommendation 'either' not taken); ABS-04 single spacing is Word 'Single' or LaTeX single (line pitch up to about 1.25 x font size), so Word 'multiple 1.15' (about 1.32) is flagged; TXT-01 accepts "Background" as the Introduction when it is Chapter One and a Results/Findings chapter with a numbered Discussion section as a merged chapter. Recorded in the rule notes of both profiles. | Must | 0.8.4 |
| FR-61 | Second held-out evaluation (session 16; draw approved by Lighton, December 16, 2026): 8 more theses drawn with seed 20261216 from the session 10 repository sample, leaving out the development theses, the first held-out set and the paper track's 40 test theses (`analysis/heldout2/`); labelled by hand from engine-free evidence under Lighton's December 11, 2026 decisions and the paper's annotation guide v1.3, frozen (timestamp and SHA-256) before the checker was run, and scored with Wilson 95% intervals (`score_heldout2.py`). This is the post-fix accuracy estimate for v0.8.4: 86.3% of 424 units (2024) and 87.8% of 344 (2015) against the frozen labels; 88.2% and 90.4% after 17 documented labelling corrections. The errors are reported in `analysis/heldout2/README.md` and not fixed, so the set stays unseen until a fix release is decided. | Should | 0.8.4 |
| FR-62 | Rule interpretations decided by Lighton, December 16, 2026 (one form, Claude's recommendation taken on all seven), so the tool and the paper's annotation guide agree: LNG-01 (2024) reports any US spelling (warning), not only a US majority; CPY-01 (2024) accepts a close form of '© <year> by <name>. All rights reserved.' ('©', the year and the name in any order, 'by' optional, 'All rights reserved' on the line or elsewhere on the copyright page); DEC-04 (2015) accepts an approval statement worded differently ('recommend', 'approves') if it approves the thesis or dissertation for the degree and the page has spaces to sign and date; LNG-07 fails on 3 or more '%' in running text (one or two are accepted as slips); PRD-05 keeps the 1.5 mm tolerance (measurement noise only, so a 38.1 mm margin fails); PAG-07 'about 20 mm' means 15-25 mm (tolerance 5 mm, was 6 mm); PAG-01 (2015) exempts the title and copyright pages. Recorded as `decision:` fields in both profiles, shown in the rule notes. | Must | 0.8.5 |
| FR-63 | Fixes for the v0.8.4 errors found on the second held-out set (session 17): page-margin text painted over by a later white box is not read (hidden page numbers); a '©' at the foot of a title page no longer makes it the copyright page; a 'COPYRIGHT DECLARATION' page further into the preliminaries is found; a preliminary heading alone at the foot of a page starts its section on the next page (the abstract, the list of acronyms); 'Orientation of the Study' is the Introduction as Chapter One; 'has published' (active) is not a published-work signal; dashed signature lines; '____Date:____' lines; '(2011, Miles' is not a unit; 'ACRONOMYS'; Arabic numbering that continues the preliminary count fails PAG-04; landscape pages are not judged by PAG-07; trailing spaces and the white padding of near-edge images are not margin content; the 'for'/'of' swap in TTL-06 is no longer excused (strict wording); PRE-04 compares list titles with captions; a numbered appendix questionnaire no longer turns an author-date reference list into a numbered one; REF-02 reports initials with and without full stops. Regression tests on both held-out sets (`tests/test_heldout.py`, `tests/test_heldout2.py`, skipped when the PDFs are absent). The second held-out set is now seen: regression only. | Must | 0.8.5 |

### 3.2 Rule requirements
The 60 rules of `etdcheck/profiles/unza-2024.yaml` are requirements of this SRS by reference (reference 5): their ids, clauses, text, check types, severities, programmes and fixes are the specification of what is checked. Status at v0.8.0: 53 implemented, 7 manual (self-confirm), 0 pending. The 50 rules of `unza-2015.yaml` (reference 2, section 26) are requirements in the same way: 43 implemented, 7 manual; the header of that file lists what was dropped or changed from 2024. Sections: PRE Preliminaries and order (25.1); TTL Title page (25.1(a)); CPY Copyright page (25.1(b)); DEC Declaration (25.1(c)); ABS Abstract (25.1(d), 25.7); TXT Main text and end matter (25.2, 25.3, 26); LNG Language and style (25.4, 25.5); PRD Typography, spacing and margins (25.6.1 to 25.6.4); PAG Pagination (25.6.5); REF Referencing (25.8, Appendix A); LEN Length (3.4.3.3, 3.6.3, 3.8.7.1, 3.8.9.1); SUB Submission and binding (self-confirm). A change to rule text requires a brief to the paper track.

### 3.3 Non-functional requirements

| ID | Requirement (who decided, date) | Priority | Met |
|---|---|---|---|
| NFR-1 | Privacy: uploads, renders, page images, reports and annotated PDFs are deleted 24 hours after upload by a clean-up command run from a timer every 15 minutes (so nothing outlives 24 hours by more than a quarter of an hour; Lighton approved, December 8, 2026); the data folder is readable only by the service user; nothing is kept for research (plan, December 7, 2026). | M | 0.5.0 (timer and folder permissions: 0.7.0) |
| NFR-2 | No accounts; a job is reached only through its random 128-bit id (session 07, December 8, 2026). | M | 0.5.0 |
| NFR-3 | A typical thesis is checked in under a minute on the server (1 to 3 s each in the sandbox) (plan, December 7, 2026). | M | 0.5.0 |
| NFR-4 | Each page image is rendered once (110 dpi) and cached; each annotated PDF is built once per layer set and cached (sessions 07, 08). | S | 0.6.0 |
| NFR-5 | The document view stays usable on a 220-page thesis: only pages near the view load (3 of 222 at the top) (session 08). | M | 0.6.0 |
| NFR-6 | Works on phones and computers; phone layout for every screen (session 07, 08). | M | 0.6.0 |
| NFR-7 | Plain, student-facing wording: status names "Fail", "Warning", "Needs your check", "Does not apply", "Could not check", "Not checked yet" (session 07). | M | 0.5.0 |
| NFR-8 | The report JSON is a stable interface for the paper track: precision/recall per rule is a join on (file, rule) (plan section 4, December 7, 2026). | M | 0.1.0 |
| NFR-9 | Reliability: a file left running more than 30 minutes is re-queued; an error in one file is stored and shown, never stopping the worker (session 07). | M | 0.5.0 |
| NFR-10 | Tests: synthetic compliant and violating PDFs and DOCX per rule, regression on real ETDs, API tests, web logic tests; all pass before a commit (plan, December 7, 2026). | M | 0.1.0 |
| NFR-11 | British English in the interface and documents. | M | 0.5.0 |
| NFR-12 | Same visual style as Road Condition Monitor so DataLab apps look alike (session 07). | S | 0.5.0 |
| NFR-13 | Upload limits: 50 MB per file, 20 files and 200 MB per check (FR-49), enforced by the API; Apache refuses requests over 210 MB as a backstop (session 07; decided with Lighton, December 8, 2026: the server is too small for 1 GB uploads, and 20 typical theses of 2 to 15 MB still fit). | M | 0.7.0 |
| NFR-14 | Documentation: this SRS, the SDD and the mock-up record (docs/MOCKUPS.md) are updated in the same commit as each change; mock-ups are shown to Lighton before a new screen is built (Lighton, December 8, 2026). | M | 0.6.0 |
| NFR-15 | Shared server: the checker must not starve the DataLab website or the other apps on the 1-core, 2 GB server. The API and the worker run at the lowest CPU and I/O priority with memory caps (API 600 MB, worker 900 MB including LibreOffice) and are the first to be stopped under memory pressure; one check runs at a time (session 09, December 8, 2026). | M | 0.7.0 |
| NFR-16 | The web service never calls a language model: the worker builds no LLM client, so every website report is rule-based and the same file always gets the same report; LLM output appears only in command-line runs that ask for it, and the report says which model was used (Lighton, December 7, 2026; session 10). | M | 0.8.0 |
| NFR-17 | Report a wrong result: messages are kept on the server for 30 days (deleted by the clean-up timer), with the sender's network address stored only as a salted hash; at most 5 messages per address per hour; a hidden trap field drops bot submissions; the mail password lives only in a root-only file on the server, never in the repository, hand-offs or messages (Lighton, December 8 and 9, 2026). | M | 0.8.1 |
| NFR-18 | Phone header: on screens narrower than 640 px the header stays on one line ("ETD Checker", "New check", "About", "Report"); wider screens are unchanged. Mock-up 0.8.2 r1, approved by Lighton, December 10, 2026. | Should | 0.8.2 |

## 4. Verification
Each FR and NFR is verified by the tests named in SDD section 10 (traceability) and, for screens, by the built-screen captures in `docs/mockups/` (see docs/MOCKUPS.md).
