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
against those frozen labels (`python score.py score runs/v0.8.3.jsonl gold_labels.csv out/`).
Human check: the 14 uncertain units plus a random 10% (77 units) are in Lighton's adjudication sheet
(Google Sheet "docs-datalab26-etd_compliance_checker-accuracy_adjudication-session12"; same rows as `adjudication_sample.csv`).

## Results (strict: warnings count as flags)

| Edition | Version | Agreement | False alarms | Missed | Not checkable | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|
| Feb 2024 | v0.8.1 | 409/424 (96.5%) | 2 | 6 | 7 | 0.988 | 0.965 | 0.976 |
| Mar 2015 | v0.8.1 | 338/344 (98.3%) | 2 | 4 | 0 | 0.982 | 0.966 | 0.974 |
| Feb 2024 | v0.8.2 | 417/424 (98.3%) | 0 | 0 | 7 | 1.000 | 1.000 | 1.000 |
| Mar 2015 | v0.8.2 | 343/344 (99.7%) | 0 | 0 | 1 | 1.000 | 1.000 | 1.000 |
| Feb 2024 | v0.8.3 | 417/424 (98.3%) | 0 | 0 | 7 | 1.000 | 1.000 | 1.000 |
| Mar 2015 | v0.8.3 | 343/344 (99.7%) | 0 | 0 | 1 | 1.000 | 1.000 | 1.000 |
| Feb 2024 | v0.8.4 | 423/424 (99.8%) | 0 | 0 | 1 | 1.000 | 1.000 | 1.000 |
| Mar 2015 | v0.8.4 | 343/344 (99.7%) | 0 | 0 | 1 | 1.000 | 1.000 | 1.000 |

The v0.8.2 figures are on the same eight theses the fixes were made on (development set); the v0.8.1 figures are the
fair estimate. Per-rule counts: `results/per_rule-v0.8.1.csv`, `results/per_rule-v0.8.2.csv`, `results/per_rule-v0.8.3.csv`.
v0.8.3 (session 13: proposal fixes and three shared reference-parser fixes) gives the same status and message as v0.8.2 on all
768 units.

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

## Session 13: the data rebuilt and kept (December 10, 2026)
Session 12's CSV files (`*.csv` was git-ignored) were lost with its workspace. `rebuild_gold.py` rebuilt `gold_overrides.csv`
from the v0.8.1 and v0.8.2 runs and the 14 uncertain labels of the adjudication sheet (20 overrides); frozen again, the labels
reproduce all four session 12 rows above exactly, so the published figures stand. Now committed: `manifest.csv` (programme
types), `gold_overrides.csv`, `gold_labels.csv`, `adjudication_sample.csv` (the 91 sheet rows), `results/per_rule-*.csv` and
`runs/v*.jsonl` (each release's run reduced to rule and status; no thesis text). To score a new release:
`etdcheck batch samples --profile unza-2024,unza-2015 --manifest analysis/accuracy/manifest.csv --out r.jsonl`, reduce it like
`runs/` and run `score.py score`.
Lighton's adjudication: the "Your label" column of the sheet was still blank at the v0.8.3 release, so checker-vs-human
agreement is not reported yet; when he fills it in, copy his labels into `adjudication_sample.csv` (your_label, your_comment),
update `gold_overrides.csv` where he disagrees, re-freeze and re-score.

## Session 14: adjudication decision and held-out figures (December 10, 2026)
Lighton chose to accept Claude's labels for the 91-unit adjudication sample without labelling it himself, so `your_label`
stays blank and these figures are a single-labeller evaluation (no Cohen's kappa). A fair estimate on 8 theses not used for
development is in `../heldout/` (v0.8.3: 89.4% of 424 units for 2024, 89.8% of 344 for 2015, against frozen labels).

## Session 15: v0.8.4 (December 11, 2026)
v0.8.4 (fixes for the held-out errors and Lighton's rule decisions of December 11, 2026; SRS FR-59, FR-60) does not
regress on this set: no unit got worse, and 6 units improved (7245 CPY-02 to CPY-05 and 8802 CPY-04, CPY-05 now "does not
apply", as labelled, instead of "not checkable"): 423/424 (2024) and 343/344 (2015). The remaining two not-checkable
units are 8478 CPY-05 (a '©' line without a year) and 7245 DEC-04 (2015; scanned Approval page). Messages, not statuses, changed
for LNG-08 (outer double marks counted), PAG-04, PRD-02 and TTL-07. `runs/v0.8.4.jsonl`, `results/per_rule-v0.8.4.csv`.

## Session 16: second held-out set (December 16, 2026)
The post-fix estimate for v0.8.4 is in `../heldout2/` (8 theses never seen, labels frozen before the run): 86.3% (2024) and
87.8% (2015) against frozen labels, 88.2% and 90.4% reviewed. The development-set figures above are not accuracy estimates.

## Session 17: v0.8.5 (December 16, 2026)
Lighton's December 16, 2026 decisions (CPY-01 close form, DEC-04 2015 close wording), the strict TTL-06 wording without the
old for/of excuse, and one visible-page correction (9276's title-page '1' is painted over by a white box) change 8 labels,
listed with reasons in `labels_session17.csv`; `gold_labels.csv` is not changed. Score with
`python score.py score runs/v0.8.5.jsonl gold_labels.csv out/ labels_session17.csv`: v0.8.5 423/424 (99.8%) and 343/344
(99.7%), the same units as v0.8.4 on the original labels; no unit got worse. `runs/v0.8.5.jsonl`, `results/per_rule-v0.8.5.csv`.
