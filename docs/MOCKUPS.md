# Mock-ups and built screens (traceability record)

Every mock-up shown to Lighton before a build, and every set of screens captured after one, is kept in `docs/mockups/<version>-<topic>/`. A mock-up is a self-contained HTML file (`mockup-<version>-<topic>_rN.html`, N = revision) with a rendered image beside it (`.png`, 1366 px wide); built screens are named `etdcheck-<version>-<topic>_built-<n>-<what>.png`, with the script that captured them. Each row names the SRS requirements the screens serve. Add a row in the same commit as the screens (SRS NFR-14, SDD D15).

From session 09 on, a mock-up of any new or changed screen is shown to Lighton and approved before it is built (Lighton, December 8, 2026).

| Version | Folder | Mock-up | Built screens | FRs |
|---|---|---|---|---|
| 0.5.0 | — | — (plan shared in text, session 07) | not kept (captured in the session only) | FR-17 to FR-26 |
| 0.6.0 | `0.6.0-document_view_built` | — (plan shared in text and approved, session 08; modelled on Turnitin Feedback Studio) | 11: summary, document view, issue clicked, flag clicked with note, layers (margins only), next issue in filtered view, phone, phone bottom sheet, batch table with Marked PDF, PhD thesis, Word file | FR-20, FR-25, FR-27 to FR-35, FR-40, FR-43 |
| 0.7.0 | `0.7.0-about_page` | `mockup-0.7.0-about_page_r1.html` (+ `-desktop.png`, `-phone.png`): About page. Shown to Lighton and approved, December 8, 2026 (built as drawn; the approval line names "examiners and the University" rather than an office) | — | FR-45 |
| 0.7.0 | `0.7.0-deployment_built` | — (deployment plan shared in text and approved, December 8, 2026) | 8, captured on the live site https://datalab.unza.zm/apps/etd-compliance/ with `shots09.py`: upload, About (full page), summary (PhD unza-9165), document view, batch (unza-7245, unza-9276, unza-9382), DOCX document view, About on a phone, DataLab Apps page entry | FR-17, FR-20 to FR-45, FR-49 |
| 0.8.0 | `0.8.0-regulations_chooser` | `mockup-0.8.0-regulations_chooser_r1.html` (+ `-desktop.png`, `-phone.png`): "Which regulations?" on the upload page, edition chip and "Change regulations" on the results. Plan approved by Lighton, December 8, 2026 | — | FR-46, FR-50 |
| 0.8.0 | `0.8.0-regulations_built` | — | 5, captured on a local copy with `shots10.py`: upload with March 2015 chosen, summary (unza-9016, 2015), summary after Change regulations (2024), About with both editions (not drawn separately: the existing table gained a second edition's columns), upload on a phone | FR-45, FR-46, FR-50 |
| 0.8.0 | `0.8.0-feedback_form` | `mockup-0.8.0-feedback_form_r1.html` (+ `-desktop.png`): "Is this wrong? Tell us" under each finding, "Report a problem" in the header, the form, and the email that arrives. Shown to Lighton, December 8, 2026; approved as drawn, December 9, 2026 | — | FR-51 |
| 0.8.1 | `0.8.1-feedback_form_built` | — | 7, captured on the live site with `shots11.py` (sends one real test message): summary with "Is this wrong? Tell us", the form opened from a finding, sent, document view issue with the link, "Report a problem" from the header, About with the Source code link, the form on a phone | FR-45, FR-51 |
| 0.8.2 | `0.8.2-phone_header` | `mockup-0.8.2-phone_header_r1.html` (+ `-phone.png`): the header on a 390 px phone, now and proposed ("ETD Checker", "Report", one line). Shown to Lighton and approved as drawn, December 10, 2026 | — | NFR-18 |
| 0.8.2 | `0.8.2-proposal_and_header_built` | — (the "Research proposal" chooser card was built without a separate mock-up because Lighton asked for proposals urgently, December 10, 2026; shown to him built) | 4, captured on the live site with `shots12.py` (sends no messages): phone header, upload with Research proposal chosen, a proposal summary (synthetic proposal from tests/test_proposal.py), unnumbered pages named "page 3 of the file" instead of "p. p.3" (unza-9382) | FR-52, NFR-18 |
| 0.8.3 | `0.8.3-proposal_upload_wording` | `mockup-0.8.3-proposal_upload_wording_r1.html` (+ `-desktop.png`): the upload page now and proposed with "Research proposal" chosen (heading, introduction, drop-zone line, a note on what is checked by hand, programme hint, "Not an approval"). Shown to Lighton and approved as drawn, December 10, 2026 | — | FR-55 |
| 0.8.3 | `0.8.3-proposal_upload_built` | — | captured on the live site with `shots13.py` (sends no messages): upload with Research proposal chosen, upload with February 2024 chosen (thesis wording unchanged), the proposal upload on a phone | FR-55 |
| 0.8.4 | — | — (no screen added or changed: rule fixes and interpretations only, session 15) | none kept; smoke-tested on the live site after deployment, December 11, 2026: a held-out thesis (unza-8550) checked through the API (2024), its results page, Change regulations to 2015, About; no console errors | FR-59, FR-60 |
| 0.8.5 | — | — (no screen added or changed: rule decisions and fixes only, session 17; messages and rule notes show the new wording) | none kept; smoke-tested on the live site after deployment, December 16, 2026 | FR-62, FR-63 |


## Gallery

The approved mock-ups and the main built screens, for readers of the document (all the images are in the folders above).

### Approved mock-ups

![Figure 1. Mock-up 0.7.0 r1: About page (approved December 8, 2026)](mockups/0.7.0-about_page/mockup-0.7.0-about_page_r1-desktop.png)

*Figure 1. Mock-up 0.7.0 r1: About page (approved December 8, 2026).*

![Figure 2. Mock-up 0.8.0 r1: "Which regulations?" chooser on the upload page (approved December 8, 2026)](mockups/0.8.0-regulations_chooser/mockup-0.8.0-regulations_chooser_r1-desktop.png)

*Figure 2. Mock-up 0.8.0 r1: "Which regulations?" chooser on the upload page (approved December 8, 2026).*

![Figure 3. Mock-up 0.8.0 r1: Report a wrong result form (approved December 9, 2026)](mockups/0.8.0-feedback_form/mockup-0.8.0-feedback_form_r1-desktop.png)

*Figure 3. Mock-up 0.8.0 r1: Report a wrong result form (approved December 9, 2026).*

![Figure 4. Mock-up 0.8.2 r1: one-line phone header (approved December 10, 2026)](mockups/0.8.2-phone_header/mockup-0.8.2-phone_header_r1-phone.png)

*Figure 4. Mock-up 0.8.2 r1: one-line phone header (approved December 10, 2026).*

![Figure 5. Mock-up 0.8.3 r1: upload page wording for research proposals (approved December 10, 2026)](mockups/0.8.3-proposal_upload_wording/mockup-0.8.3-proposal_upload_wording_r1-desktop.png)

*Figure 5. Mock-up 0.8.3 r1: upload page wording for research proposals (approved December 10, 2026).*

### Built screens

![Figure 6. Built 0.8.3: upload page](mockups/0.8.3-proposal_upload_built/etdcheck-0.8.3-proposal_upload_built-1-upload_research_proposal.png)

*Figure 6. Built 0.8.3: upload page.*

![Figure 7. Built 0.6.0: results summary](mockups/0.6.0-document_view_built/etdcheck-0.6.0-document_view_built-1-summary.png)

*Figure 7. Built 0.6.0: results summary.*

![Figure 8. Built 0.6.0: document view with an issue selected](mockups/0.6.0-document_view_built/etdcheck-0.6.0-document_view_built-3-issue_clicked.png)

*Figure 8. Built 0.6.0: document view with an issue selected.*

![Figure 9. Built 0.6.0: a flag on the page, with its note](mockups/0.6.0-document_view_built/etdcheck-0.6.0-document_view_built-4-flag_clicked_popover.png)

*Figure 9. Built 0.6.0: a flag on the page, with its note.*

![Figure 10. Built 0.6.0: phone, issue panel as a bottom sheet](mockups/0.6.0-document_view_built/etdcheck-0.6.0-document_view_built-8-phone_bottom_sheet.png)

*Figure 10. Built 0.6.0: phone, issue panel as a bottom sheet.*

![Figure 11. Built 0.7.0: batch table for several files](mockups/0.7.0-deployment_built/etdcheck-0.7.0-deployment_built-5-batch.png)

*Figure 11. Built 0.7.0: batch table for several files.*

![Figure 12. Built 0.8.0: results against the March 2015 regulations, with Change regulations](mockups/0.8.0-regulations_built/etdcheck-0.8.0-regulations_built-2-summary_2015.png)

*Figure 12. Built 0.8.0: results against the March 2015 regulations, with Change regulations.*

![Figure 13. Built 0.8.1: Report a wrong result, opened from a finding](mockups/0.8.1-feedback_form_built/etdcheck-0.8.1-feedback_form_built-2-form_from_finding.png)

*Figure 13. Built 0.8.1: Report a wrong result, opened from a finding.*

![Figure 14. Built 0.8.2: results for a research proposal](mockups/0.8.2-proposal_and_header_built/etdcheck-0.8.2-proposal_and_header_built-3-proposal_summary.png)

*Figure 14. Built 0.8.2: results for a research proposal.*

![Figure 15. Built 0.7.0: About page on the live site](mockups/0.7.0-deployment_built/etdcheck-0.7.0-deployment_built-2-about.png)

*Figure 15. Built 0.7.0: About page on the live site.*

Annotated PDF from the live site (0.7.0, unza-9165, 225 pages, 170 marks): sent to Lighton in session 09 as `etdcheck09-annotated_live-unza-9165.pdf`, not committed.

Annotated PDF sample for 0.6.0 (not committed, as it is a real thesis): sent to Lighton in session 08 as `etdcheck08-annotated_sample-unza-9165.pdf`.
