# Mock-ups and built screens (traceability record)

Every mock-up shown to Lighton before a build, and every set of screens captured after one, is kept in `docs/mockups/<version>-<topic>/`. A mock-up is a self-contained HTML file (`mockup-<version>-<topic>_rN.html`, N = revision) with a rendered image beside it (`.png`, 1366 px wide); built screens are named `etdcheck-<version>-<topic>_built-<n>-<what>.png`, with the script that captured them. Each row names the SRS requirements the screens serve. Add a row in the same commit as the screens (SRS NFR-14, SDD D15).

From session 09 on, a mock-up of any new or changed screen is shown to Lighton and approved before it is built (Lighton, December 8, 2026).

| Version | Folder | Mock-up | Built screens | FRs |
|---|---|---|---|---|
| 0.5.0 | — | — (plan shared in text, session 07) | not kept (captured in the session only) | FR-17 to FR-26 |
| 0.6.0 | `0.6.0-document_view_built` | — (plan shared in text and approved, session 08; modelled on Turnitin Feedback Studio) | 11: summary, document view, issue clicked, flag clicked with note, layers (margins only), next issue in filtered view, phone, phone bottom sheet, batch table with Marked PDF, PhD thesis, Word file | FR-20, FR-25, FR-27 to FR-35, FR-40, FR-43 |

Annotated PDF sample for 0.6.0 (not committed, as it is a real thesis): sent to Lighton in session 08 as `etdcheck08-annotated_sample-unza-9165.pdf`.
