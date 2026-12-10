# Research proposal checks on real proposals (session 13, December 10, 2026)

The `unza-2024-proposal` profile (session 12) had been tested only on synthetic proposals. In session 13 it was run on 11 real
proposals that Lighton Phiri reviewed as supervisor or Postgraduate Coordinator (8 PhD, 3 Master's; Computer Science, Health
Informatics, Artificial Intelligence; 2025-2026; one Word file, ten PDFs). Lighton approved their use for this; they were
processed only in a private workspace and are not in this repository. They are named P01-P11 here (no student names).

Each result was hand-checked against the text and page renders. Table: v0.8.2 verdict → v0.8.3 verdict (one value where
unchanged). P pass, W warning, F fail, NC not checkable, NA not applicable.

| Proposal | TTL-06 | TTL-07 | REF-02 | REF-03 | PRP-01 | PRP-02 | PRP-03 | PRP-04 | PRP-05 | PRP-06 | PRP-07 | PRP-08 | PRP-09 | PRP-10 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P01-phd | F | F | NC→P | NC→W | W | W | F | F | P | P | W | NC | P | NA |
| P02-phd | F | F | P | W | W | W | F | P | P | P | W→P | P | P | NA |
| P03-phd | P | P | P | W | W | P | P | P | NC→P | P | P | P | P | P |
| P04-phd | F | F | P | P | W | W→P | F | P | NC→W | P | W→P | P | P | NA |
| P05-phd | P | P | P→W | NC→W | W | P | F→P | P | P | P | W→P | P | P | NA |
| P06-phd | F | F | P | W | W | W→P | F→P | P | NC→P | P | P | P | P | P |
| P07-phd | F | F | P | W | W | P | F | P | NC→P | P | NC→P | P | F→P | NA |
| P08-phd | F | F | P | NC→W | W | W | P | P | P | P | W | P | P | W |
| P09-msc | P | P | P | W | P | P | F→P | NA | P | P | W | P | P | P |
| P10-msc | F | P | P | NC→P | P | P | P | NA | NC→P | P | W | P | P | NA |
| P11-msc | P | P | W | NC→P | P | P | P | NA | NC→W | P | W→P | W | P | P |

## What was wrong in v0.8.2, and the fix (all changes checked by hand)
- **Section headings (PRP-03, and through it PRP-08, PRP-09).** Plain words in figures and abbreviation lists matched heading
  names ('objectives)' in a diagram, 'Population' in a figure box, 'methods' in an abbreviation list), which also put
  Methodology before the Literature Review in P07 (false PRP-09 fail). Compound headings were missed: 'Rationale and statement
  of the problem', 'Study Population and Units of Analysis', 'Research Approach and Design', 'Data Collection /Instruments',
  'Operational definition of terms as used in the study'. Fix: a heading must be set apart (numbered, bold, capitals or larger)
  and not smaller than the body text; Word highlighting (a filled box hugging the text) is not a frame; "X and Y", "X/Y",
  "X: Y" headings are split; names of three or more words match as a prefix; a run-in bold label ('Aim: ...') counts; a body
  section named only after the References (an appendix 'Data Collection Instruments') does not; a numbered heading on page 1
  counts (P01 has no separate cover). All 21 sections are now found in 7 of 11 (3 before); the remaining misses were checked
  and are real (e.g. P02 has no Study Population or Sample section; P01 is a twenty-page summary in another format).
- **Objectives (PRP-05).** 6 of 11 not countable: Word list numbers come out as a line of their own ('O1.', 'i.', '1.4.1.' with a
  zero-width space), and P11's fourth objective lost its number. Fix: markers alone on a line count, as do unnumbered
  'To <verb> ...' sentences; the next numbered sub-heading ends the list. All 11 counted and checked: P04 has 6 (PhD limit 5),
  P11 has 4 (Master's limit 3).
- **Cover title (PRP-02).** Label rows were read as the title ('RESEARCH PROPOSAL' -> 2 words in P07; 'TWENTY -PAGE SUMMARY OF
  PROJECT PROPOSAL TITLE: ... Student:' -> 46 words in P01), and 'By' plus the name were appended when no gap followed the
  title (P06). Fix: label rows are skipped, 'TITLE:' is dropped, the title ends at By/Student/Supervisor/the statement; only
  the university/school/department rows above the title are skipped ('LUSAKA, ZAMBIA' ending P03's title is kept).
- **References (REF-02, REF-03, PRP-07).** The thesis structure detector (chapters, end matter) found no reference list in 4
  proposals, and PRP-07's own splitter saw 1-3 entries in numbered lists. Fix (SDD D28): for a proposal profile the main text
  and the reference pages come from the proposal's own headings, and PRP-07 uses the shared list parser. Three fixes to the
  shared parser, which also serves theses: a list number followed by a zero-width space ('1.​'); APA entries that end
  with a DOI or URL and no full stop (P03: 21 false "cited but not in the list" -> 2); a bracketed acronym inside a citation
  group, '(Adger, 2006; Intergovernmental Panel on Climate Change (IPCC), 2022)', which hid the whole group (P08: 39 entries
  reported as uncited -> 30, the rest mostly real: 'GRZ' cited, 'Government of the Republic of Zambia' listed).
- **PRP-07 without a cover year (P07).** Counts back from the latest year cited and says so (TTL-07 already reports the
  missing date).
- **TTL-06 message.** A missing statement is now described with the profile's wording ('A proposal submitted to the
  University of Zambia ...'), not 'A Dissertation/Thesis submitted ...'.

Thesis results are unchanged: v0.8.3 gives the same status and message as v0.8.2 on all 768 units of the accuracy set
(`../accuracy/`).

## Remaining limits
- REF-03 still misses a citation split across two pages, and cannot pair an abbreviated corporate author with its spelt-out
  list entry ('FAO' / 'Food and Agriculture Organization'); both are reported as a warning to check.
- P11's REF-02 '7 footnote citations alongside 30 numeric ones' was not traced (possibly superscripts that are not notes).
- PRP-01 warns on 8 of 11 (11 to 66 pages between the cover and the references); 23.1.1 recommends at most 10, so it is a
  warning, not a fail.
