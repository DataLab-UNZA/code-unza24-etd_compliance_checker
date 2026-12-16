# Software Design Description (SDD)
## ETD Compliance Checker: checking UNZA theses and dissertations against the postgraduate format regulations

| Item | Value |
|---|---|
| Document | SDD, structured per IEEE 1016-2009 |
| Requirements | docs/SRS.md (FR-n, NFR-n) |
| Current version | 1.10, December 16, 2026 (software v0.8.5). Next D37. |

## Change history

| Version | Date | Change |
|---|---|---|
| 1.0 | December 8, 2026 | Session 08: first version, written after the fact from the approved architecture (session 02) and the build notes of sessions 03 to 08. D1 to D15. |
| 1.1 | December 8, 2026 | Session 09: deployment as built (D16 to D19); section 8 rewritten from the plan to the live server; sections 6.3, 9 and 10 updated. |
| 1.2 | December 8, 2026 | Session 10: the 2015 edition, re-checking, the text-reading rules and the batch run (D20 to D23); sections 6.1 to 6.3 and 10 updated. |
| 1.3 | December 9, 2026 | Session 11: Report a wrong result (D24); sections 6.2, 6.3, 8, 9 and 10 updated. |
| 1.4 | December 10, 2026 | Session 12: research proposal profile (D25), scanned preliminary pages (D26), accuracy evaluation harness and the session 12 rule changes (D27); sections 6.3 and 10 updated. |
| 1.5 | December 10, 2026 | Session 13: proposal structure from the proposal's own headings (D28), heading and list recognition fixed on 11 real proposals and three shared reference-parser fixes (D29), evaluation data version-controlled and rebuilt (D30), proposal wording on the upload page (FR-55); sections 6.3 and 10 updated. |
| 1.6 | December 10, 2026 | Session 14: held-out evaluation set and scoring (D31); section 10 updated. No code change. |
| 1.10 | December 16, 2026 | Session 17: D35 (rule interpretations decided by Lighton, December 16, 2026) and D36 (fixes from the second held-out set); section 10 updated. Software v0.8.5. |
| 1.9 | December 16, 2026 | Session 16: second held-out evaluation (D34, Figure 6); section 10 updated. No software change. |
| 1.8 | December 16, 2026 | Session 15 (continued): the five diagrams drawn as figures (docs/figures/, PNG with their Mermaid sources) so the Google Docs copy shows pictures, not diagram code; the context view now names the three profiles and the accuracy evaluation. No software change. |
| 1.7 | December 11, 2026 | Session 15: fixes for the held-out errors (D32) and the rule interpretations decided by Lighton with the session 15 regression labels (D33); section 10 updated. Software v0.8.4. |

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

### D16. Apache settings file included in the HTTPS site, same pattern as the other apps (0.7.0; FR-44)
The server runs Apache 2.4 (not nginx, as plan 04 section 3 assumed). `deploy/apache/etdcheck.conf` is installed in `/etc/apache2/conf-available/` and included in the `datalab.unza.zm` HTTPS virtual host after Road Condition Monitor's and Pothole Labelling's files: the static export is served by Apache with `Alias`, the API is proxied to uvicorn on 127.0.0.1:8003. Nothing in the Drupal site changes, and removing one Include line takes the app down. Job pages and the API carry `X-Robots-Tag: noindex`.

### D17. 200 MB per check, enforced by the API, with Apache as backstop (0.7.0; FR-49, NFR-13)
1 GB requests (20 x 50 MB) are too much for a 2 GB server. The API counts bytes across files while streaming and stops at 200 MB, deleting the whole job (as for one file over 50 MB); the upload page checks the total before sending; Apache's `LimitRequestBody` (210 MB) only catches what would never reach the API, and the front end turns its HTML 413 into a plain message.

### D18. Release tarball installed by `deploy/install.sh`; Node only where the code is built (0.7.0; FR-44)
The repository is private and the server has no GitHub access or Node. A release is the repository files plus the built `web/out`, copied to the server and installed by `deploy/install.sh`: LibreOffice Writer (no GUI) with Liberation, Carlito and Caladea fonts (metric matches for Times New Roman, Arial, Calibri and Cambria; the Microsoft core fonts are not installed because they need a separate licence download), a system user `etdcheck`, a virtual environment in `/opt/etdcheck/venv`, the code in `/opt/etdcheck/app` and the pages in `/opt/etdcheck/www` (the previous ones kept as `*.bak-<time>` for roll-back), the systemd units, and the Apache file (the site is backed up before the Include line is added; `apache2ctl configtest` before reload).

### D19. systemd units with shared-server limits and a private state folder (0.7.0; NFR-1, NFR-15)
`etdcheck-api.service` (uvicorn, one process, port 8003), `etdcheck-worker.service` (`Restart=always`) and `etdcheck-cleanup.timer` (every 15 minutes, not hourly, so nothing outlives the 24-hour promise by more than a quarter of an hour). Data in `/var/lib/etdcheck` (systemd `StateDirectory`, mode 0700, `UMask=0077`, so files are readable only by `etdcheck`). `Nice=19`, `CPUWeight=20`, idle I/O, `MemoryHigh`/`MemoryMax` (API 450/600 MB, worker 750/900 MB), `OOMScoreAdjust=900`, `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`, `NoNewPrivileges`, following potholes-api.service.

### D20. A second edition as a derived profile with the same rule ids (0.8.0; FR-46)
`unza-2015.yaml` is generated from `unza-2024.yaml` and the March 2015 text by a one-off script (kept with the session 10 notes): a rule that says the same thing keeps its id, clause, text and fix follow 2015, ten rules with no 2015 basis are dropped, and edition-specific behaviour is a parameter of the shared code (`capitals`, `templates` and `any_designation`, `edition: 2015`, `any_form`, `required`, `or_one_page`, `variety`, `order`, LEN ranges), not a second implementation. Rule code cites 2024 clause numbers in its messages; the profile's `message_clauses` map turns them into 2015 numbers when the report is built (`engine.translate_clauses`). Same ids let the paper track join results across editions. Alternative rejected: separate 2015 rule functions (duplicated logic, two places to fix).

### D21. Text-reading rules: a rule-based first pass, the LLM only as an optional second opinion (0.8.0; FR-47, NFR-16)
DEC-03 looks for places where the thesis says its work was published or submitted (not citations of others) and checks that the declaration mentions publication; with no such sign it does not apply. LNG-04 lists roman-type loan phrases (in situ, per se, ...) and lower-case words that are not in the English word list (pyspellchecker, MIT; British spellings mapped first) and are shaped like Zambian Bantu-language words; technical terms, Roman numerals, prefixes and name fragments are skipped. With `--llm URL#MODEL` (`etdcheck/llm.py`, OpenAI-style chat endpoint, temperature 0, JSON answer, `<think>` stripped) the model judges the broader list or the declaration, and its answer and model name go into `measured` and the report notes. Free open-weight models only (default Qwen3-8B, Apache-2.0); the worker never builds a client (tested). Lighton approved the plan, December 8, 2026.

### D22. Re-checking against another edition copies the job, not the clock (0.8.0; FR-50, NFR-1)
`POST /jobs/{id}/recheck` creates a new job whose `created` time is the original upload time and hard-links (or copies) the uploaded files into it, so the worker treats it like any job and the clean-up still deletes everything 24 hours after the upload. The web app shows the edition as a chip with "Change regulations" on the summary and batch views.

### D23. Batch: read once, check against several editions; a manifest carries per-thesis data (0.8.0; FR-48)
`etdcheck batch --profile a,b` loads each file once and runs each profile on the same Document (`engine.check_file_profiles`); `--manifest` gives each file its programme and copies other columns (portal id, year, level, faculty) into the line's `meta`, so the paper track can group results without another join. The sample is drawn by `analysis/sample_repository.py` (fixed seed) and summarised by `analysis/summarise_batch.py`; PDFs and the full JSON lines are not committed.

### D24. Report a wrong result: SMTP from the API with a Google app password; one JSON file per message (0.8.1; FR-51, NFR-17; Lighton approved, December 9, 2026)
`POST /feedback` (etdcheck/feedback.py) validates the message, writes it to `<data>/feedback/<time>-<id>.json` and sends a plain-text email over SMTP (STARTTLS 587) from `lighton.phiri@unza.ac.zm` (a Google app password) to datalab@unza.zm and lighton.phiri@unza.ac.zm, with the user's address (if given) as Reply-To. Settings come from `/etc/etdcheck/mail.env` (root, 0600, read by systemd's `EnvironmentFile=`), so the password is never in the repository. Lighton's UNZA account was chosen (work mail goes through it, December 9, 2026) over his own Google Workspace account and over the server's own mail (no SPF/DKIM for the server, likely spam); the cost is that the password on the server can send as him, so it lives only in the root-only file and can be revoked from his Google account at any time. Files rather than SQLite rows: messages are few, need no queries, and are removed by the same clean-up timer after 30 days. The rate limit counts recent files with the same salted address hash. If sending fails or mail is not configured the message is still kept and the API answers 502, so the form tells the user to email instead. In the browser one `FeedbackDialog` is mounted in the layout and opened by a window event from the header, the About page and each finding ("Is this wrong? Tell us"), so the summary and document view need no shared state.

### D25. Research proposals as a third profile with their own heading finder (0.8.2; FR-52; Lighton's request, December 10, 2026)
Proposals are checked by a profile like the two thesis editions (`profiles/unza-2024-proposal.yaml`), so the engine, API, worker, web pages, annotated PDF and the report form needed no change. Rules that state the same requirement as a thesis rule keep its id with the proposal's clause and wording (TTL-02 centred without capitals as in 2015; TTL-03; TTL-06 with the two proposal statements as `templates`; TTL-07 with `foot: lusaka_year`, the 2015 code path; PRD-02 and PRD-04 as warnings because 23.1.1 only recommends them; PRD-03; REF-02/03). Proposal-only rules are `rules/proposal.py` (PRP-01 to PRP-10, PRP-11 to PRP-16 manual). A proposal has a cover page and then numbered sections, so the PRP rules find headings themselves: lines of at most ten words, without a final full stop or contents leader, whose text minus numbering ("1.2", "CHAPTER ONE:", "(a)") equals or is at least 90% similar (rapidfuzz) to a 24.x heading name or a common synonym ("Problem Statement", "Materials and Methods"). The cover-page title for PRP-02 is the first block of rows, because the thesis title parser ends the title at "by", which a proposal does not have. In the web app the chooser shows a third card; a proposal result shows "Research proposal format" and no "Change regulations" (swapping a proposal with a thesis edition makes no sense). Tested on synthetic proposals (`tests/test_proposal.py`); no real proposal has been run yet.

### D26. Scanned preliminary pages: say "check by eye" rather than guess (0.8.2; FR-53)
A page with almost no text and a full-page image (`Page.scanned`) cannot be read without OCR, which the checker does not do. DEC-04 (2015) returns `not_checkable` naming the scanned preliminary page(s) when no Certificate of Approval is found in the text, instead of failing; PAG-01 warns when a scanned page outside the title/copyright pages has no readable page number. Found in the accuracy evaluation: thesis 7245's signed Approval page is a scan.

### D27. Accuracy evaluation with frozen gold labels; rule changes it led to (0.8.2; FR-54; plan approved by Lighton, December 10, 2026)
`analysis/accuracy/`: the unit is thesis x automatic rule x edition (8 samples, 768 units). Every unit of the v0.8.1 run was checked against independent evidence (page renders, text, and margins, spacing, fonts and page labels measured with pdfplumber rather than the engine's PyMuPDF), and `score.py freeze` writes `gold_labels.csv` once: the v0.8.1 verdict where confirmed, `gold_overrides.csv` (with evidence) where not. `score.py score` compares any later run with those frozen labels (correct, false alarm, missed, not checkable; precision, recall, F1 for non-compliance; warnings counted as flags, and a lenient figure with warnings as passes). Labels marked uncertain and a random 10% are in Lighton's adjudication sheet. Changes made from it: LNG-04 no longer flags technical compounds, one-letter typos or fragments of accented names (Kırmusaoğlu); ABS-02 judges page length only; LNG-01 reports any US spelling (`min_count: 1`); the 2015 TTL-07 fails a date with day or month and a missing "THE". Because the fixes were made on the same eight theses, the after-fix figures are development-set figures; the v0.8.1 figures are the fair estimate until a held-out set is labelled.

### D28. A proposal's structure comes from its own headings (0.8.3; FR-56)
The thesis structure detector looks for chapters, preliminaries and end matter; a proposal starts its numbered sections on
page 1 or 2 and often ends its reference list mid-page, so on 4 of 11 real proposals the referencing rules found no list.
A profile now has `kind` (thesis by default; `kind: proposal` in `unza-2024-proposal.yaml`). For a proposal the engine calls
`rules/proposal.adapt_structure` after `detect()` and before any rule: the main text starts at the Introduction heading, the
reference list runs from the References (or Bibliography) heading to the page before the Appendices, and the main text ends
on the references page (or the page before when the heading is at the top). REF-02, REF-03 and PRP-07 then use the shared
reference parser (`extract/references.parse_entries`) on those pages; PRP-07 no longer has a splitter of its own. Thesis
profiles are untouched.

### D29. Heading, list and title recognition from real proposals; three shared parser fixes (0.8.3; FR-56)
`proposal.sections()` accepts a line as a heading only if it is set apart (numbered, bold, in capitals or larger than the
body), not smaller than the body text (figure labels and table cells are about 10 pt), not wrapped in brackets, and not
inside a drawn frame smaller than the page; a filled box hugging the text is highlighting, not a frame. A heading is
normalised keeping "/" and ":", then matched whole and in parts ("X and Y", "X or Y", "X/Y", "X: Y", plus "research design"
from "research approach and design"); names of three or more words also match as a prefix; a run-in bold label ("Aim:")
counts; on page 1 only a numbered heading counts; a body section found only after the References heading is dropped. One
line may name several sections. PRP-05 counts list markers alone on their line ("O1.", "i.", "1.4.1." with a zero-width
space) and unnumbered "To <verb>" sentences, and stops at the next numbered sub-heading. `cover_title()` skips the
university, school, department and label rows above the title ("RESEARCH PROPOSAL", "... SUMMARY OF PROJECT PROPOSAL"),
drops "TITLE:" and ends at By/Student/Supervisor/the statement. TTL-06 names the profile's own statement when none is found.
Shared with theses (`extract/references.py`): a list label followed by a zero-width space; an APA entry ending with a DOI or
URL and no full stop counts as finished; a bracketed acronym inside a citation group ("(... (IPCC), 2022)") is flattened
before the bracket pattern runs. Thesis results on the 768-unit accuracy set are identical to v0.8.2, status and message.

### D30. Evaluation data in the repository; session 12's labels rebuilt (0.8.3; FR-57)
`*.csv` and `results*.jsonl` were git-ignored, so session 12's gold labels, overrides and manifest stayed in its workspace
and were lost. `.gitignore` now keeps `analysis/accuracy/*.csv`, `results/*.csv` and `runs/*.jsonl`; runs are stored as
rule and status only (no thesis text, about 36 KB per release). `rebuild_gold.py` rebuilt `gold_overrides.csv` from the
v0.8.1 and v0.8.2 runs (where v0.8.2 changed a verdict, its verdict is the label, as session 12 found it had no errors; a
unit v0.8.1 flagged and v0.8.2 calls not checkable is C) and the 14 uncertain labels of the adjudication sheet; frozen
again, it reproduces all four published rows (2024 and 2015, v0.8.1 and v0.8.2) exactly. Lighton's own labels in the sheet
were still blank at the v0.8.3 release, so agreement with him is not yet reported. Session 14: Lighton accepted Claude's
labels without his own (December 10, 2026); the evaluation is reported as single-labeller and no kappa is computed.

### D31. Held-out evaluation set, labelled before the checker is run (0.8.3; FR-58)
The development-set figures (D27) are measured on the theses the fixes were tuned on. `analysis/heldout/draw_heldout.py`
draws 5 doctoral and 3 Master's theses (seed 20261210, at least 2 before 2020) from the session 10 repository sample,
excluding the 8 development theses. Labels come only from evidence gathered without the engine (`indep_evidence.py`,
`indep_deep.py`: pdfplumber and pdftotext, no `etdcheck` import; the engine reads PDFs with PyMuPDF) and from reading the
pages; `make_gold.py` writes `gold_heldout.csv`, frozen (timestamp and SHA-256 in the README) before any run on these
theses. Labelling errors found when disagreements are reviewed go into `gold_corrections.csv` with their evidence; the
frozen file is never edited, and `score_heldout.py` reports both. Releases made after the set's errors were seen are tuned
on it, so their held-out scores are regression checks, not new accuracy estimates. v0.8.3: 2024 89.4% (frozen) / 90.3%
(reviewed), 2015 89.8% / 91.0%; most errors are structure detection on layouts the development theses lacked.


### D32. Held-out errors fixed in the shared structure and text readers (0.8.4; FR-59)
The v0.8.3 errors on the held-out set were mostly structure detection on Word layouts the development theses lacked, so
the fixes sit in the shared readers, each guarded by a held-out regression test (`tests/test_heldout.py`) and a unit test
(`tests/test_session15.py`):
- Contents pages (`structure._find_lists`): a page that starts with a chapter-like heading continues the contents when at
  least 30% of its rows carry dot leaders (a chapter's first page has none); a line that ends in dot leaders is an entry
  with its page number on the next line, never a heading (8550, 8154). Further list headings below the first lines of a
  contents/list page become their own preliminary sections (8154 sets three lists on page xi).
- Names: "signed declaration", "notice of copyright"; `normalise` reads "copy right" as "copyright" (4785). "Copyright @"
  starts a © line; a © line that names only the University of Zambia records the institution (CPY-04 fails it); a name
  below "© 2018" is compared with the title page (5880). CPY-02 to CPY-05 return "does not apply" when there is no
  copyright page or no © line (CPY-01 reports that).
- Page numbers (`pdf._detect_number`): when the two lowest lines are not a number, a centred Arabic number up to six lines
  higher in the bottom zone is accepted (8550: '136' above diagram labels). PAG-04 checks that Arabic numbering starts at 1
  (a first page left unnumbered is allowed) and ignores a title or copyright page number of a different kind from the
  preliminaries that follow (7353 '1' then i; 9165 'vii' then ii still breaks).
- Text: LNG-01 skips 'literal(ly)'; LNG-02 skips upper-case unit abbreviations (acronyms such as 'MI'); LNG-04 drops words
  that end a capitalised name (Itezhi-tezhi, Ngumbo), words after ‟ ‛ ʼ, line-start continuations of a hyphenated word,
  words italicised at least twice as often as they appear in roman, run-together common words and prefixed compounds.
- References: in block (not hanging) lists an entry starts only where the author pattern has a year on the line or an
  initial after the comma, so "Washington, Dc: Manoff Group" continues the entry (8550).
- Captions and lists: labels written "1. 1" or "2 1" are read as 1.1 and 2.1 (`norm_label`); PRE-04 accepts any caption
  carrying a repeated label (8839 has two Tables 4.5).
- PRD-02 counts only main-text pages (references and appendices excluded, as for LEN-01) and skips text inside ruled table
  regions (5880: 11 pt tables, an 8 pt questionnaire).
- TTL-07 (2024) fails a foot without 'The' (as 2015 already did); both editions fail a partner university named on the
  university line ('The University of Zambia-Zimbabwe Open University', 7528).
Development set: no unit changed for the worse; 6 units improved (CPY-02 to CPY-05 'does not apply' where the labels say
so). v0.8.4 is 423/424 (2024) and 343/344 (2015).

### D33. Rule interpretations decided by Lighton; session 15 regression labels (0.8.4; FR-60)
Lighton decided five interpretations on December 11, 2026 (one form; Claude's recommendation given for each): TTL-06
strict (recommended accepting function-word differences; not taken), LNG-08 any outer double marks (recommended; taken),
PAG-07 page centre (recommended either centre; not taken), ABS-04 'multiple 1.15' not single (recommended; taken), TXT-01
Background as Chapter One and a Discussion section inside Findings (recommended; taken). Implementation: LNG-08 counts double
pairs not nested inside a single pair and flags 3 or more; ABS-04 uses `ABSTRACT_SINGLE_MAX` = 1.26 (PDF and DOCX paths),
while body-text spacing keeps `SINGLE_MAX` = 1.38 so 1.15-multiple body text is still not read as 1.5; TXT-01 looks for
"N.x Discussion" in the Results chapter's contents entries or lines. TTL-06 and PAG-07 are unchanged. The decisions are in
the rule notes of both profiles.
The held-out labels predate the decisions, and two label sets were inconsistent: the development labels mark 'status quo'
in roman as non-compliant (9165) while the held-out labels accepted it. To keep the development set from regressing, the
checker keeps flagging loan phrases, and `analysis/heldout/labels_session15.csv` applies the decisions and that consistency
on top of the reviewed labels (14 units, each with its reason and evidence, e.g. 7353's figure ink at 38.5 mm). The
scorer prints a third line, "s15", for regression checks of later releases only. v0.8.4 on the held-out set: 99.8% / 99.7%
(s15), 98.1% / 97.7% (reviewed); one miss remains (8154 PRE-04: a contents entry for a heading not in the text and a
duplicated page '2', now accepted by the repeated-number tolerance). These are not accuracy estimates: the published
held-out figure stays v0.8.3.

### D34. A second held-out set for an honest post-fix estimate (0.8.4; FR-61; draw approved by Lighton, December 16, 2026)
Once v0.8.4 was tuned on the first held-out set's errors, that set could only show regressions. A second set of 8 theses
(seed 20261216) gives the estimate the paper and the About page can rely on. `draw_heldout.py --exclude` leaves out the
development theses, the first set and the paper track's 40 test theses, so the tool is never tuned or evaluated on the
paper's test set. Labels follow Lighton's December 11, 2026 decisions and the paper's annotation guide v1.3 where it is more
specific; units where the guide reads a rule differently from the profile text are marked '[guide]' so the scorer can show
both views. The labels were frozen (09:05, SHA-256 01f60c0a...2cd1f, committed locally) before the first run.
Result for v0.8.4 (Figure 6): 86.3% / 87.8% (2024 / 2015) against the frozen labels and 88.2% / 90.4% after 17 documented
labelling corrections, against 90.3% / 91.0% for v0.8.3 on the first set and 99.8% / 99.7% on the development set. The fixes
of D32 did not raise accuracy measurably on unseen theses; the remaining errors are again mostly structure detection on new
layouts (an abstract heading alone at the foot of a page, '©' on the title page, a hidden text layer of page numbers,
unusual headings), plus one wording miss against the strict TTL-06 decision (8806). Errors are reported, not fixed: fixing
them makes this set seen as well, so the next fix release should be paired with a third draw.

![Figure 6. Agreement with the labels on the development set and the two held-out sets, with 95% Wilson intervals](figures/fig-sdd-6-heldout_accuracy.png)

*Figure 6. Agreement with the labels on the development set and the two held-out sets, with 95% Wilson intervals. Source: `analysis/heldout2/fig_heldout_accuracy.py` (matplotlib).*

### D35. The tool and the annotation guide read the rules the same way (0.8.5; FR-62; decided by Lighton, December 16, 2026)
Session 16 found seven places where the paper's annotation guide (v1.3) and the tool read a rule differently. Lighton
decided all seven in one form, taking Claude's recommendation each time, and the guide follows: LNG-01 (2024) any US
spelling (a mixed thesis is not consistently British; it stays a warning); CPY-01 (2024) and DEC-04 (2015) accept close
wording, because the elements the clauses ask for are present and a missing 'by' is not worth an error; LNG-07 fails at
3 or more '%' in running text, like LNG-08's 3 pairs; PRD-05 keeps the 1.5 mm tolerance, which exists for measurement
noise only (a 1.5-inch Word margin, 38.1 mm, is below 40 mm); PAG-07's 'about 20 mm' is 15-25 mm; PAG-01 (2015) exempts
the title and copyright pages as 2024 does. Each decision is a `decision:` field in the profile, appended to the rule's
notes by `profile.py`, so it shows wherever the notes do. Labels that the decisions change are overridden, with reasons, in
`labels_session17.csv` for each set (development 8 units, first held-out 7, second held-out 15), which the scorers read as
an extra line ("s17"); the frozen and reviewed labels are not changed.

### D36. Fixes from the second held-out set: what is visible, and where a section really starts (0.8.5; FR-63)
Most v0.8.4 errors on the second set came from reading the text layer where a reader sees the printed page:
- Hidden text. Word can paint a footer's white box over another footer's numbers; PyMuPDF still returns both. `pdf.py`
  now drops margin-zone text that a later opaque white box (in drawing order, `get_texttrace` seqno against
  `get_drawings` seqno) covers. This fixed 7861 (PDF-page numbers under the visible ones) and showed that 9276, 7353 and
  8997 have no visible title-page number: their labels were corrected (the labeller had read the text layer).
- Margins measured by ink: trailing spaces are trimmed from span boxes, and images within 28 mm of an edge are measured by
  their non-white pixels (a logo saved with white padding is not content in the margin); scanned-page detection still uses
  the full image box.
- Structure: a '©' line at the foot of a page that carries a submission statement is a title page, not a copyright page
  (8500); a "COPYRIGHT DECLARATION" heading up to 10 pages after the title page is found (4894); a preliminary heading alone
  at the foot of a page starts its section on the next page and counts that page in the abstract (4894, whose abstract was
  not found at all); 'Orientation of the Study' is the Introduction as Chapter One (8806); 'ACRONOMYS' is a list of
  acronyms (5888); a numbered list counts in the references only if the numbering starts the list (7861's appendix
  questionnaire had turned its author-date list into a 12-entry numbered one).
- Rules: PAG-04 fails Arabic numbering that continues the preliminary count (13 after xii); PAG-07 leaves landscape pages
  out; TTL-06 no longer excuses a 'for'/'of' swap, which the strict decision of December 11 had left in place (8806, 8500,
  and development/first-set theses whose labels are updated to the decision); DEC-03 needs 'has been published', not
  'has published'; DEC-02 accepts dashed lines; DEC-04 finds '____Date:____'; LNG-02 no longer reads '(2011, Miles' as
  miles; PRE-04 compares list titles with captions (only real retitlings, not a caption cut at its first line); REF-02
  reports initials with and without full stops.
Result (regression lines, session 17 labels): development 99.8% / 99.7%, first held-out 99.8% / 99.7%, second held-out
98.6% / 98.3% (v0.8.4 on the same labels: 89.9% / 90.7%); no unit got worse on any set. Remaining disagreements on the
second set are labels marked uncertain (LNG-04 loan words and species names, TTL-02, PAG-06, ABS-01 2015) and CPY-02 on
4894 (text block centred at 38% of the page height, labelled not centred). These are not accuracy estimates: the second
set is now seen, and the next estimate needs a third draw.

## 3. Context view

![Figure 1. Context view: users, the checker, the rule profiles and the sources of test theses](figures/fig-sdd-1-context.png)

*Figure 1. Context view: users, the checker, the rule profiles and the sources of test theses. Source: `figures/fig-sdd-1-context.mmd` (Mermaid; render with `npx @mermaid-js/mermaid-cli -i FILE.mmd -o FILE.png -t neutral -b white -s 2`).*

## 4. Composition view

![Figure 2. Composition view: packages and modules of the checker](figures/fig-sdd-2-composition.png)

*Figure 2. Composition view: packages and modules of the checker. Source: `figures/fig-sdd-2-composition.mmd` (Mermaid; render with `npx @mermaid-js/mermaid-cli -i FILE.mmd -o FILE.png -t neutral -b white -s 2`).*

## 5. Logical / data view

![Figure 3. Logical data view: the job queue tables (jobs and their files)](figures/fig-sdd-3-data_model.png)

*Figure 3. Logical data view: the job queue tables (jobs and their files). Source: `figures/fig-sdd-3-data_model.mmd` (Mermaid; render with `npx @mermaid-js/mermaid-cli -i FILE.mmd -o FILE.png -t neutral -b white -s 2`).*

Files on disk under `ETDCHECK_DATA` (default `./var`): `jobs.sqlite3`; `jobs/<job>/<file>/` holds `upload.pdf|upload.docx`, `render.pdf` (Word), `report.json`, `pages.json` (page sizes in points), `pages/<index>.png`, `annotated/<layers>.pdf`. Everything under `jobs/<job>/` is deleted with the job.

Report JSON (the interface with the paper track, NFR-8): `file, profile, programme, engine_version, pages, scanned, source_format, summary{status: count}, notes[], structure{}, results[{rule, clause, category, severity, status, message, measured{}, evidence[{page_index, page_label, bbox[x0,y0,x1,y1] in PDF points or null, note}]}]`.

Issue (web and PDF): a result with status fail or warning plus its number `n` (D11).

## 6. Interface view

### 6.1 Command line
| Command | Purpose |
|---|---|
| `etdcheck check FILE [--programme P] [--profile unza-2024\|unza-2015] [--llm URL#MODEL] [--format text\|json] [--out F] [--only IDS] [--strict] [--annotate OUT.pdf] [--layers fail,warning]` | One file |
| `etdcheck batch DIR [--profile ID[,ID]] [--manifest CSV] [--llm URL#MODEL] [--out results.jsonl] [--csv F] [--jobs N] [--recursive]` | Folder to JSON lines, one line per file and edition |
| `etdcheck about-counts` | The About page counts (web/src/app/about/counts.json) |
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
| `GET /profiles` | editions: id, title, short name, rule count, default |
| `POST /jobs/{job}/recheck` | form `profile`; the same files against another edition; 202 `{job, files}`; 410 if the files are gone |
| `GET /rules?profile=` | sections and rules (clause, text, fix) |
| `POST /feedback` | JSON: `kind`, `text` (1 to 2,000 characters), optional `email`, `include`, and the finding (`job`, `file`, `rule`, `clause`, `status`, `message`, `page`, `profile`, `programme`); 200 sent; 422 invalid; 429 more than 5 an hour; 502 kept but not sent (D24) |
| `GET /health`, `/docs` | health, Swagger |

### 6.3 Screens
| Screen | Route | FRs | Built screens |
|---|---|---|---|
| Upload (with "Which regulations?": February 2024, March 2015, Research proposal; proposal wording when Research proposal is chosen) | `/` | FR-17, FR-46, FR-49, FR-52, FR-55 | mock-ups `docs/mockups/0.8.0-regulations_chooser/`, `docs/mockups/0.8.3-proposal_upload_wording/`; built `docs/mockups/0.8.0-regulations_built/`, `docs/mockups/0.8.3-proposal_upload_built/` |
| About (both editions) | `/about/` | FR-45, FR-46 | mock-up `docs/mockups/0.7.0-about_page/`; built `docs/mockups/0.8.0-regulations_built/` |
| Edition chip and Change regulations (summary and batch) | `/job/` | FR-46, FR-50 | mock-up `docs/mockups/0.8.0-regulations_chooser/`; built `docs/mockups/0.8.0-regulations_built/` |
| Summary tab | `/job/?id=&file=` | FR-20 to FR-24, FR-43 | `docs/mockups/0.6.0-document_view_built/` |
| Document view tab | `/job/?id=&file=&view=document` | FR-27 to FR-35, FR-40 | `docs/mockups/0.6.0-document_view_built/` |
| Batch table | `/job/?id=` (several files) | FR-25, FR-43 | `docs/mockups/0.6.0-document_view_built/` |
| Report a wrong result (dialog over any page; "Is this wrong? Tell us" under each finding, "Report a problem" in the header and on About) | all | FR-51 | mock-up `docs/mockups/0.8.0-feedback_form/`; built `docs/mockups/0.8.1-feedback_form_built/` |

## 7. Interaction view: upload, check, explore, download

![Figure 4. Interaction view: upload, check, explore and download](figures/fig-sdd-4-interaction_sequence.png)

*Figure 4. Interaction view: upload, check, explore and download. Source: `figures/fig-sdd-4-interaction_sequence.mmd` (Mermaid; render with `npx @mermaid-js/mermaid-cli -i FILE.mmd -o FILE.png -t neutral -b white -s 2`).*

## 8. Deployment view (as deployed, session 09, December 8, 2026)

![Figure 5. Deployment view on the DataLab server](figures/fig-sdd-5-deployment.png)

*Figure 5. Deployment view on the DataLab server. Source: `figures/fig-sdd-5-deployment.mmd` (Mermaid; render with `npx @mermaid-js/mermaid-cli -i FILE.mmd -o FILE.png -t neutral -b white -s 2`).*
Server: `datalab` (Ubuntu 26.04.1 LTS, 1 core, 1.9 GB memory, Apache 2.4.66, Python 3.14.4, LibreOffice 26.2), reached by SSH by the maintainer (access details are kept outside the repository). Files: `deploy/apache/etdcheck.conf`, `deploy/systemd/`, `deploy/install.sh`, `deploy/README.md`. Linked from https://datalab.unza.zm/apps (Drupal node 97). Decisions D16 to D19; mail D24.

## 9. Security and privacy
Unguessable job ids (128 bits) are the only access control (NFR-2); file names are sanitised; types are sniffed from bytes; uploads larger than 50 MB per file or 200 MB per check are cut off while streaming and nothing of them is kept (D17); on the server the data folder is private to the `etdcheck` user and job pages and the API are marked noindex (D16, D19); all job data is deleted after 24 hours (NFR-1); CORS only for development; the annotated PDF and page images are served only for finished files of an existing job. The feedback form sends no file, flattens line breaks in every header field, keeps messages 30 days with only a salted hash of the address, limits each address to 5 an hour and drops submissions that fill the hidden trap field; the mail password is only in a root-only file on the server (D24, NFR-17).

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
| FR-44, NFR-1, NFR-13, NFR-15 | D16 to D19 | deploy/ | live smoke test, session 09 (docs/mockups/0.7.0-deployment_built/shots09.py) |
| FR-45 | D9 | web/src/app/about/page.tsx, about/counts.json | test_coverage.py::test_about_page_counts_match_the_profiles |
| FR-46 | D20 | profiles/unza-2015.yaml, engine.py, rules/, web/src/app/page.tsx, components/EditionChip.tsx | test_editions_llm.py, test_api.py::test_profiles_and_recheck, shots10.py |
| FR-47, NFR-16 | D21 | rules/textread.py, llm.py | test_editions_llm.py |
| FR-48 | D23 | cli.py, engine.py, analysis/ | test_editions_llm.py (engine), the session 10 run |
| FR-50 | D22 | api.py, jobs.py, components/EditionChip.tsx | test_api.py::test_profiles_and_recheck, shots10.py |
| FR-51, NFR-17 | D24 | feedback.py, api.py, worker.py, deploy/install.sh, web/src/components/FeedbackDialog.tsx, lib/feedback.ts | test_feedback.py, web/tests/feedback.test.ts, shots11.py (live) |
| FR-52 | D25 | profiles/unza-2024-proposal.yaml, rules/proposal.py, rules/frontmatter.py (TTL-07 `foot`), web/src/lib/api.ts, web/src/components/EditionChip.tsx | test_proposal.py, test_coverage.py, test_api.py |
| FR-53 | D26 | rules/frontmatter.py (DEC-04), rules/pag.py (PAG-01) | test_samples.py (unza-7245) |
| FR-54 | D27 | analysis/accuracy/score.py, gold_overrides.csv, gold_labels.csv | re-scored each release |
| FR-55 | — | web/src/app/page.tsx | mock-up `docs/mockups/0.8.3-proposal_upload_wording/` (approved); built `docs/mockups/0.8.3-proposal_upload_built/` |
| FR-56 | D28, D29 | profile.py (`kind`), engine.py, rules/proposal.py, rules/frontmatter.py (TTL-06), extract/references.py | test_proposal.py (session 13 cases); analysis/proposals/README.md (11 real proposals) |
| FR-57 | D30 | analysis/accuracy/rebuild_gold.py, *.csv, runs/, results/, .gitignore | rebuild reproduces session 12's figures; re-scored each release |
| FR-58 | D31 | analysis/heldout/ (draw_heldout.py, indep_*.py, make_gold.py, gold_heldout.csv, gold_corrections.csv, score_heldout.py, runs/) | v0.8.3 scored; later releases re-scored as regression |
| FR-59 | D32 | tests/test_heldout.py (held-out theses, skipped when absent), tests/test_session15.py, tests/test_samples.py (development set) | met 0.8.4 |
| FR-60 | D33 | tests/test_session15.py (abstract spacing, nested marks), tests/test_heldout.py (decided units), analysis/heldout/labels_session15.csv | met 0.8.4 |
| FR-61 | D34 | analysis/heldout2/ (manifest.csv, make_gold.py, gold_heldout2.csv, FROZEN.txt, gold_corrections2.csv, score_heldout2.py, runs/, fig_heldout_accuracy.py) | v0.8.4 scored; seen from v0.8.5 (regression only) |
| FR-62 | D35 | profiles/unza-2024.yaml, unza-2015.yaml (`decision:`, params `close_form`, `min_signs`, `tolerance_mm`), profile.py, rules/frontmatter.py, rules/lng.py | tests/test_heldout2.py (decided units), analysis/*/labels_session17.csv |
| FR-63 | D36 | extract/pdf.py, extract/structure.py, extract/references.py, rules/pag.py, prd.py, frontmatter.py, sections.py, textread.py, language.py, refs.py | tests/test_heldout2.py, tests/test_heldout.py, tests/test_samples.py; met 0.8.5 |
| NFR-18 | — | web/src/app/layout.tsx, components/FeedbackDialog.tsx | mock-up `docs/mockups/0.8.2-phone_header/`; built `docs/mockups/0.8.2-proposal_and_header_built/` |
| FR-49 | D17 | api.py, web/src/app/page.tsx, web/src/lib/api.ts | test_api.py::test_too_large_together_is_rejected_and_removed |
