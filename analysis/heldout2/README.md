# Second held-out evaluation (session 16, December 16, 2026)

An honest post-fix accuracy estimate for v0.8.4 (SRS FR-61, SDD D34). The first held-out set (`../heldout/`) became a
regression set when v0.8.4 was tuned on its errors; this set has never been seen by the checker's developers. Draw
approved by Lighton Phiri, December 16, 2026.

## Set
`python analysis/heldout/draw_heldout.py --seed 20261216 --exclude analysis/heldout/manifest.csv --out analysis/heldout2/manifest.csv`
rebuilds the session 10 repository sample and leaves out the 8 development theses, the 3 that failed to download, the
first held-out set and the paper track's 40 test theses (`../heldout/paper_test_set.csv`): pool 205; 5 doctoral and 3
Master's theses, 2 from before 2020.

| Thesis | Level, year | Faculty | Notes |
|---|---|---|---|
| unza-4894 | PhD, 2016 | Education (Sociology of Education) | Word, US Letter; title page numbered i; abstract heading alone at the foot of p.xiii |
| unza-5888 | PhD, 2018 | Institute of Distance Education (Business Administration, with ZOU) | Word, A4 with 20 Letter/landscape pages; title not in capitals; "ACRONOMYS" |
| unza-7861 | Master's, 2022 (title page 2017) | Institute of Distance Education (Peace, Leadership and Conflict Resolution, with ZOU) | Word, Letter; hidden PDF-page numbers in the text layer under the visible ones; no copyright page |
| unza-8500 | Master's, 2023 | Veterinary Medicine | Word, A4; '© 2023' on the title page; Arabic numbering continues from the preliminaries (13) |
| unza-8806 | PhD, 2023 | Education (Educational Administration) | Word, Letter; margins 15-22 mm; page numbers 11 mm up |
| unza-8997 | PhD, 2024 | Agricultural Sciences (Home Economics) | Word, Letter; 'i' on both the title and copyright pages |
| unza-9157 | Master's, 2025 | Veterinary Medicine (Food Safety) | Word, Letter; "Page N of 108" at the bottom right, restarting in the appendices |
| unza-9298 | PhD, 2025 | Education (Religious Studies) | Word, Letter; declaration without an own-work statement |

All eight are Word-made PDFs again. Looking for a LaTeX thesis, the PDF producer was read for 193 of the 205 pool theses:
none of the 101 readable ones was LaTeX (104 unreadable), so none was swapped in (that would make the draw non-random).
PDFs are not committed: `curl -sSL -o samples/heldout2/unza-ID.pdf https://netd.ac.zm/theses/unza-ID/pdf`.

## Labels (frozen before the checker was run)
768 units (8 theses x 53 automatic rules for 2024 + 43 for 2015), written by hand in `make_gold.py` from engine-free evidence
(`../heldout/indep_evidence.py`, `indep_deep.py`, pdftotext page text, and page renders: for 7861 and 9157 the visible page
numbers were read from rendered strips because the text layer holds other numbers). Rules applied: Lighton's decisions of
December 11, 2026 and the paper track's annotation guide v1.3 where it is more specific (tolerances: positions +-5 mm,
margins fail only if more than 2 mm under the minimum; LNG-01 2024 fails only if US spellings outnumber British ones;
LNG-07 fails on 3 or more '%' in running text; roman loan phrases fail LNG-04; any outer double marks fail LNG-08). Labels
where the guide differs from the tool profile's wording carry '[guide]' in the evidence (10 units). 32 labels are marked
uncertain. `gold_heldout2.csv` was frozen at 09:05 CAT on December 16, 2026, SHA-256
01f60c0aa5bfa1153e43666daed7906d01de036a4c9832f262e4d52152a2cd1f (`FROZEN.txt`, committed in e4a7283 before the first run; the CSV itself was then still excluded by `.gitignore` and is committed with the results, its hash unchanged).
Single labeller (Claude), as for the first set.

Reviewing the disagreements found 7 labelling errors (17 units), listed with evidence in `gold_corrections2.csv`; the frozen
file is not changed: PRD-06 on 6 theses (the three pages sampled as the guide asks passed, but wide tables and figures elsewhere
come within 4-21 mm of the edge), PRD-01 on 5888 (20 Letter pages), TTL-07 (2015) on 4894 (no 'THE', as labelled for 5880 in
the first set) and REF-04 on 8500 ('Central Statistics Office' after 'Cook').

## Results (strict: warnings count as flags; 95% Wilson intervals)
`python analysis/heldout2/score_heldout2.py analysis/heldout2/runs/v0.8.4.jsonl --list`

| Edition | Labels | Agreement | False alarms | Missed | Not checkable | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|
| Feb 2024 | frozen | 366/424 (86.3%; 82.7-89.3) | 35 | 15 | 8 | 0.813 | 0.910 | 0.859 |
| Mar 2015 | frozen | 302/344 (87.8%; 83.9-90.8) | 27 | 11 | 4 | 0.801 | 0.908 | 0.852 |
| Feb 2024 | reviewed | 374/424 (88.2%; 84.8-90.9) | 27 | 15 | 8 | 0.856 | 0.914 | 0.884 |
| Mar 2015 | reviewed | 311/344 (90.4%; 86.8-93.1) | 18 | 11 | 4 | 0.868 | 0.915 | 0.891 |

Sensitivity (frozen labels): without the 32 uncertain labels 88.7% / 90.3%; without the 10 '[guide]' labels 88.4% / 88.3%.

![Figure 6. Accuracy on the development set and the two held-out sets](../../docs/figures/fig-sdd-6-heldout_accuracy.png)

The second set's figures (v0.8.4) are at or slightly below the first set's (v0.8.3: 90.3% / 91.0% reviewed), with
overlapping intervals: the session 15 fixes did not raise accuracy measurably on theses that were not used to make them.
The development-set figures (99.8% / 99.7%) overstate accuracy on unseen theses by about 10 points.

## What v0.8.4 got wrong (reviewed labels, units over both editions)
83 disagreements: 50 checker errors, 20 rule-interpretation differences, 13 on labels marked uncertain. Not fixed in this
session (fixing them would make this set seen too).
- Checker errors (50). Structure detection again, on layouts the development and first held-out theses did not have:
  - 4894: abstract heading alone at the foot of the page before the text, so the whole abstract is not found (10 units not
    checkable); "COPYRIGHT DECLARATION" heading not found (CPY-01 2015 false alarm, CPY-02 and CPY-03 missed).
  - 8500: '© 2023' on the title page makes it the copyright page, so page 2 is taken as the title page (TTL-03, TTL-05 x2,
    TTL-07 false alarms; CPY-02, CPY-03 missed; CPY-04, CPY-05 not checkable); Arabic numbering continuing from the
    preliminaries (13) passes PAG-04 (2); landscape pages' numbers flagged by PAG-07 (2).
  - 7861: a hidden text layer of PDF-page numbers under the visible numbers (TTL-03, PAG-02 x2 false alarms; PAG-01 x2 and
    PAG-07 x2 missed); PRD-06 flagged at 21.3 mm where the engine-free measurement finds no page under 25 mm (2); REF-02
    mixed reference forms passed (2).
  - 8806: TTL-06 passed 'requirements for the degree of' as a small difference (similarity 0.98) although the December 11
    decision makes the wording strict (2); "Orientation of the Study" not read as the Introduction (TXT-01, 2); DEC-03
    triggered by 'the ministry has published a document' (2).
  - Others: 5888 "ACRONOMYS" heading not found (PRE-02, 2); 9157 dashed signature lines not read (DEC-02, 2); 8997 date lines
    not seen on the approval page (DEC-04 2015, 1); 8997 'Miles' (a surname) read as a unit (LNG-02, 2); 4894 PRE-04 passed
    with a list title that differs from its caption and a section missing from the contents (2).
- Interpretation differences (20), where the frozen labels follow guide v1.3 and the tool is stricter: LNG-01 2024 (8; the
  tool flags any US spelling, the guide only a US majority), CPY-01 2024 (4; '© year Name' with 'All rights reserved'
  nearby accepted by the guide as close to the template), DEC-04 2015 (2; approval pages worded 'recommend' / 'approves'),
  LNG-07 (2; one '%'), PRD-05 (2; 38.1 mm within the guide's 2 mm tolerance), PAG-07 (2; 26.0 mm up, outside the guide's
  +-5 mm, tool passes).
- Uncertain labels (13): LNG-04 (6: 'vis-a vis' in 4894 and species names in 9157 missed; a French organisation name in
  7861 flagged), on 7861 TTL-02 (2), PAG-06 (2) and PAG-04 (2, the hidden numbers again), and ABS-01 2015 on 4894 (1).

## Files
`manifest.csv`, `make_gold.py` -> `gold_heldout2.csv`, `FROZEN.txt`, `gold_corrections2.csv`, `score_heldout2.py`,
`runs/v0.8.4.jsonl` (rule and status only), `fig_heldout_accuracy.py` -> `docs/figures/fig-sdd-6-heldout_accuracy.png`.

## Session 17: decisions, fixes and v0.8.5 (December 16, 2026)
Lighton decided the seven guide-vs-tool differences (SRS FR-62, SDD D35; Claude's recommendation each time): LNG-01 any US
spelling; CPY-01 (2024) and DEC-04 (2015) close wording passes; LNG-07 fails at 3 or more '%'; PRD-05 tolerance 1.5 mm; PAG-07
15-25 mm; PAG-01 (2015) title and copyright pages exempt. The checker errors listed above were fixed (FR-63, D36), so this
set is now SEEN: from v0.8.5 it is a regression set, and the published estimate stays v0.8.4 (table above).
`labels_session17.csv` (15 units) applies the decisions (LNG-01 x8, PRD-05 x2) and five labelling corrections found while
fixing: 8997's title-page 'i' is painted over by a white box (TTL-03; PAG-04 x2, visible numbers run i, ii, ...), 4894's
abstract has 488 words (ABS-01 2024), and the 2015 'full' wording of TTL-06 is 'requirements for the degree of' (8806).
The scorer prints it as "s17" (`--list --s17` lists the remaining disagreements).

| Release | Labels | 2024 | 2015 |
|---|---|---|---|
| v0.8.4 | s17 | 381/424 (89.9%) | 312/344 (90.7%) |
| v0.8.5 | s17 | 418/424 (98.6%) | 338/344 (98.3%) |

Remaining (12 units): 11 on labels marked uncertain (LNG-04 x6, TTL-02 x2, PAG-06 x2, ABS-01 2015) and CPY-02 on 4894
(the copyright text block is centred at 38% of the page height; labelled not centred). `runs/v0.8.5.jsonl`.
Regression tests: `tests/test_heldout2.py` (PDFs in `samples/heldout2/`, skipped when absent).
