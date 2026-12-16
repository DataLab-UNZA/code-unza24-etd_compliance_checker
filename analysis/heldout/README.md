# Held-out evaluation (session 14, December 10, 2026)

A fair estimate of the checker's accuracy on theses that were not used to develop or tune it (SRS FR-58, SDD D31). Plan
approved by Lighton Phiri, December 10, 2026 (8 theses). The development-set figures in `../accuracy/` were measured on the
theses the fixes were made on; these are not.

## Set
`draw_heldout.py` rebuilds the session 10 repository sample (netd.ac.zm, seed 20261208, 217 UNZA theses 2015-2025), removes
the 8 development theses (`samples/`) and the 3 that failed to download, and draws 5 doctoral and 3 Master's theses with seed
20261210, at least 2 from before 2020. `manifest.csv`:

| Thesis | Level, year | Faculty | Notes |
|---|---|---|---|
| unza-4785 | PhD, 2017 | Humanities and Social Sciences (Gender) | Word; "NOTICE OF COPY RIGHT"; declaration before copyright |
| unza-5880 | PhD, 2018 | Institute of Distance Education (Finance, with ZOU) | Word, Helvetica; 216 x 288 mm pages; "Dissertation" |
| unza-7353 | Master's, 2021 | Education | Word; US Letter; title page numbered 1 |
| unza-7528 | PhD, 2022 | Institute of Distance Education (Educational Psychology, with ZOU) | Word; US Letter; no tables or figures |
| unza-8116 | Master's, 2020 | Humanities and Social Sciences (Linguistics) | Word; many Zambian proper names |
| unza-8154 | Master's, 2019 | Education (Child and Adolescent Psychology) | Word; US Letter; page 2 printed twice |
| unza-8550 | PhD, 2019 | Nursing Sciences | Word; upper-case Roman preliminaries |
| unza-8839 | PhD, 2024 | Graduate School of Business | Word; page numbers at the side; "Dissertation" |

All eight are Word-made PDFs (the plan hoped for a LaTeX thesis; none was drawn). The PDFs are not committed; re-download with
`curl -L https://netd.ac.zm/theses/<id>/pdf`.

## Labels (frozen before the checker was run)
768 units (8 theses x 53 automatic rules for 2024 + 43 for 2015). Labels were written by hand in `make_gold.py` from
evidence gathered without the engine: `indep_evidence.py` and `indep_deep.py` (pdfplumber and pdftotext; nothing imported from
`etdcheck`, which reads PDFs with PyMuPDF), the pdftotext text of each page, and page renders where needed. Non-English word
candidates were listed with the pyspellchecker word list (a dependency the engine also uses), then judged by reading.
`gold_heldout.csv` (30 labels marked uncertain) was written at 14:43 on December 10, 2026 (SHA-256 3cdaef10...bff323f) before
the first checker run on these theses. Labelling conventions follow session 12 (e.g. a signature line counts as signed; the
2024 DEC-04 is met by any thesis; Latin phrases such as et al., status quo, per se count as English; Zambian proper names do not
need italics). Lighton chose to accept Claude's labels without his own adjudication (December 10, 2026), so this is a
single-labeller evaluation.

When the disagreements were reviewed, 4 labelling errors (8 units) were found and are listed with their evidence in
`gold_corrections.csv`; the frozen file is not changed. Both figures are reported.

## Results (strict: warnings count as flags; 95% Wilson intervals)
`python analysis/heldout/score_heldout.py analysis/heldout/runs/v0.8.3.jsonl analysis/heldout/runs/v0.8.1.jsonl`

| Edition | Version | Labels | Agreement | False alarms | Missed | Not checkable | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|---|
| Feb 2024 | v0.8.3 | frozen | 379/424 (89.4%; 86.1-92.0) | 27 | 6 | 12 | 0.859 | 0.965 | 0.909 |
| Mar 2015 | v0.8.3 | frozen | 309/344 (89.8%; 86.2-92.6) | 28 | 6 | 1 | 0.793 | 0.947 | 0.863 |
| Feb 2024 | v0.8.3 | reviewed | 383/424 (90.3%; 87.1-92.8) | 23 | 6 | 12 | 0.880 | 0.966 | 0.921 |
| Mar 2015 | v0.8.3 | reviewed | 313/344 (91.0%; 87.5-93.6) | 24 | 6 | 1 | 0.822 | 0.949 | 0.881 |
| Feb 2024 | v0.8.1 | reviewed | 380/424 (89.6%; 86.4-92.2) | 23 | 9 | 12 | 0.878 | 0.949 | 0.912 |
| Mar 2015 | v0.8.1 | reviewed | 311/344 (90.4%; 86.8-93.1) | 24 | 8 | 1 | 0.820 | 0.932 | 0.872 |

Compared with the development set (v0.8.3: 98.3% and 99.7%, no false alarms or misses), the held-out figures are about 8-9
points lower: the development-set figures overstate accuracy on unseen theses. The session 12-13 fixes helped a little on
unseen theses (v0.8.1 -> v0.8.3: 3 fewer misses in 2024, 2 in 2015; false alarms unchanged).

## What v0.8.3 got wrong (reviewed labels; units over both editions)
Mostly structure detection on layouts the eight development theses did not have, not the rule logic.
- False alarms (47): TXT-01 6 (Findings chapter with a Discussion section; "BACKGROUND" as Chapter One; chapters read from a
  contents line; thematic analysis chapters), LNG-04 6 ('status quo' and 'per se', fragments of names such as 'tezhi' and 'umbo',
  'chitenge' already in italics), DEC-01 4 ("SIGNED DECLARATION" heading not found; "this work is mine" not read as own work),
  PRE-02 4 (lists of tables/figures/abbreviations present but missed after upper-case Roman or duplicated page numbers),
  PAG-03 4 (contents/list pages taken as main text), TTL-06 4 ('of the degree' / 'for the award of' wording differences the
  labels accept), PAG-01, PAG-04, PAG-07, PRD-02 (12 pt text read as another size), PRD-05, PRE-04 (8839: "Table 1. 1"
  numbering), REF-04 (a continuation line 'Washington' taken as an entry) and LNG-02 ('MI' read as miles) 2 each; CPY-01
  ("NOTICE OF COPY RIGHT"), DEC-04 (signature columns headed "Signature Date"), LNG-01 ('literal' listed as a US spelling) 1 each.
- Missed (12): LNG-08 6 (outer double quotes used alongside single ones; the rule passes when single marks are the majority),
  ABS-04 2 (abstract at 1.32 line pitch called single), PAG-04 2 (5880: Arabic numbering starts at 2), TTL-07 2 (2024: no
  'The'; 2015: 'The University of Zambia-Zimbabwe Open University').
- Not checkable (13): CPY-02 to CPY-05 where the copyright line has no '©' with the name on the same line or the page was not
  found; DEC-02 where the declaration was not found.

These are fixed in a later release and the held-out set then becomes a regression set; the held-out figure stays the v0.8.3
figure, because fixes made after seeing these errors are tuned on these theses.

## Session 15: fixes, decisions and the regression check (December 11, 2026)
v0.8.4 fixes the v0.8.3 errors above (SRS FR-59, SDD D32) and applies Lighton's rule decisions of December 11, 2026
(FR-60, D33: TTL-06 strict; LNG-08 any outer double marks; PAG-07 page centre; ABS-04 'multiple 1.15' not single; TXT-01
Background as Chapter One and a Discussion section inside Findings). From here on this set is a REGRESSION set: v0.8.4
was tuned on it, so its figures below are not accuracy estimates, and the published held-out figure stays v0.8.3.

`labels_session15.csv` (14 units) puts the decisions and consistency with the development labels on top of the reviewed
labels: TTL-06 (4 units, strict), PAG-07 on 5880 (2), loan phrases and a Bemba word in roman for LNG-04 (6; the development
labels mark 'status quo' in roman as non-compliant, so the held-out acceptance was inconsistent), and 7353's figure on p.54
(2; first ink at 38.5 mm from the left edge). `score_heldout.py` prints a third line, "s15", with these labels.

| Edition | Version | Labels | Agreement | False alarms | Missed | Not checkable |
|---|---|---|---|---|---|---|
| Feb 2024 | v0.8.3 | s15 | 390/424 (92.0%) | 16 | 6 | 12 |
| Mar 2015 | v0.8.3 | s15 | 320/344 (93.0%) | 17 | 6 | 1 |
| Feb 2024 | v0.8.4 | reviewed | 416/424 (98.1%) | 7 | 1 | 0 |
| Mar 2015 | v0.8.4 | reviewed | 336/344 (97.7%) | 7 | 1 | 0 |
| Feb 2024 | v0.8.4 | s15 | 423/424 (99.8%) | 0 | 1 | 0 |
| Mar 2015 | v0.8.4 | s15 | 343/344 (99.7%) | 0 | 1 | 0 |

The one remaining miss is 8154 PRE-04 (both editions): v0.8.3 flagged it for a wrong reason (chapters it took to be missing
from the contents); with the contents read correctly, the real faults (an entry '4.2.1 Traditions/Culture' that is not in
the text, and section 1.2 listed on page 2 where page 2 is printed twice) fall under the tolerance for one unlocated entry
and for repeated page numbers. Regression tests: `tests/test_heldout.py` (put the PDFs in `samples/heldout/`).

## Paper track's test set (December 16, 2026)
The paper track (etdcheckpaper26) measures accuracy on its own 40 test theses with adjudicated labels; the tool must never be tuned on them. `paper_test_set.csv` copies them from the paper repo (data/sample/split.csv, set = test; handle 123456789/N is netd id unza-N; all 40 have a handle) and `draw_heldout.py` always leaves them out, together with the development theses and any earlier held-out manifest (`--exclude`). Checked: none of the 8 development or 8 first held-out theses is in the paper's test set. The paper cites no tool-internal accuracy figures.

## Files
`draw_heldout.py`, `manifest.csv`, `indep_evidence.py`, `indep_deep.py`, `make_gold.py` -> `gold_heldout.csv`,
`gold_corrections.csv`, `labels_session15.csv`, `paper_test_set.csv`, `score_heldout.py`, `runs/v0.8.1.jsonl`, `runs/v0.8.3.jsonl`,
`runs/v0.8.4.jsonl` (rule and status only).

## Second held-out set (session 16, December 16, 2026)
A second set of 8 theses never seen (`../heldout2/`) gives the post-fix estimate for v0.8.4: 86.3% / 87.8% frozen, 88.2% /
90.4% reviewed. Its draw also leaves out this set (`--exclude manifest.csv`).

## Session 17: v0.8.5 (December 16, 2026)
`labels_session17.csv` (7 units) applies Lighton's December 16, 2026 decisions (CPY-01 close form: 7353, 7528, 8839; the
1.5 mm margin tolerance: 7353 PRD-06, whose corrected 23.9 mm is within it), the strict TTL-06 wording without the old
for/of excuse (8550) and one visible-page correction (7353's title-page '1' is painted over by a white box). The scorer
prints it as "s17": v0.8.5 423/424 (99.8%) and 343/344 (99.7%); v0.8.4 on the same labels 417/424 and 342/344. No unit got
worse. `runs/v0.8.5.jsonl`.
