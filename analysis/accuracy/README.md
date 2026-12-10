# Accuracy evaluation (session 12, December 10, 2026)

Developer evaluation of the checker's automatic rules against hand-checked labels (SRS FR-54, SDD D27). Plan approved by
Lighton Phiri, December 10, 2026. The paper track's two-annotator gold standard remains the definitive evaluation.

## Set and unit
- 8 sample theses (`samples/`, see `samples/SOURCES.md`): 5 doctoral, 3 master's, 2022-2025, Word and LaTeX. Programme
  types in `manifest.csv` (the three "partial fulfilment" dissertations are taught master's).
- Unit: thesis x automatic rule x edition (unza-2024: 424 units; unza-2015: 344). Manual-check rules are excluded.
- Label: C compliant, N non-compliant, NA not applicable. A flag is fail or warning.

## Labelling
Every unit of the v0.8.1 run was checked against evidence gathered without the engine: page renders, extracted text
(pdftotext), and margins, line pitch, font size, page numbers, number formats and US spellings measured with pdfplumber
(`indep_margins.py`, `indep_checks.py`). `gold_overrides.csv` holds every unit where the label differs from the v0.8.1
verdict or is uncertain, with its evidence. `python score.py freeze ...` wrote `gold_labels.csv` once; later runs are scored
against those frozen labels (`python score.py score results.jsonl gold_labels.csv out/`).
Human check: the 14 uncertain units plus a random 10% (77 units) are in Lighton's adjudication sheet
(Google Sheet "docs-datalab26-etd_compliance_checker-accuracy_adjudication-session12"; same rows as `adjudication_sample.csv`).

## Results (strict: warnings count as flags)

| Edition | Version | Agreement | False alarms | Missed | Not checkable | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|
| Feb 2024 | v0.8.1 | 409/424 (96.5%) | 2 | 6 | 7 | 0.988 | 0.965 | 0.976 |
| Mar 2015 | v0.8.1 | 338/344 (98.3%) | 2 | 4 | 0 | 0.982 | 0.966 | 0.974 |
| Feb 2024 | v0.8.2 | 417/424 (98.3%) | 0 | 0 | 7 | 1.000 | 1.000 | 1.000 |
| Mar 2015 | v0.8.2 | 343/344 (99.7%) | 0 | 0 | 1 | 1.000 | 1.000 | 1.000 |

The v0.8.2 figures are on the same eight theses the fixes were made on (development set); the v0.8.1 figures are the
fair estimate. Per-rule counts: `results/per_rule-v0.8.1.csv`, `results/per_rule-v0.8.2.csv`.

What the v0.8.1 errors were: LNG-04 false alarm (thesis 9180, "malware"; item level, only 9 of 19 listed words were
non-English, 7 of 8 in v0.8.2); ABS-02 failing a one-page abstract for its word count (9276); DEC-04 (2015) "not found" for
a scanned Approval page and PAG-01 missing that page's absent number (7245); LNG-01 tolerance hiding 1 to 4 US spellings
(5 theses); 2015 TTL-07 passing a date with day/month and a missing "THE" (3 theses).

Limits: one labeller (Claude) with Lighton adjudicating a sample; thesis-level units hide item-level counts (e.g. how many
of PRD-06's flagged pages are right); eight theses; the fixes were tuned on this set.

## Cross-check with the 2024 capstone annotations (Kami, 2015 edition)
The 10 annotated ETDs of session 06 (shared drive "2024 | ICT 4014 | Group CM2S"): of 22 annotator notes that map to an
automatic rule, v0.8.2 flags 19. Not flagged: Med1 ABS-01 (annotator error: 450 words), SHM1 TTL-06 (the note is about
how loosely the degree is named, not the statement wording), ED1 TTL-07 (title-case "The University of Zambia" where the
2015 example is in capitals; casing is not checked).
