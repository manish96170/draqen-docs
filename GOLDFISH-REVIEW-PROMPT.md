Paste this in the Goldfish (EGM) review session (opencode --standalone --agent egm), started from <DRAQEN_ROOT>:

---
Use the egm-review skill to review the design plan in <DRAQEN_ROOT>/docs/PLAN-FOR-REVIEW.md.

Context: Draqen is a self-hostable Linear/Jira-style issue tracker with a service desk, written docs-first (no production code yet). PLAN-FOR-REVIEW.md is the single input document (about 367 lines, 12 sections) and section 11 lists the 12 most important files to read; section 12 lists the questions I want attacked. Keep the reading list narrow: that summary plus the files it links in section 11. Do not read .env files, secrets or credentials. Do not edit the plan files; write review artifacts only as the workflow asks, and ask me before writing.

Please focus on: (1) security and tenant-leakage paths in the visibility/authorization design (data-model/01 section 4.4, features/S1-issue-security-levels.md, catalogs/permissions.md), (2) serverless and cost pitfalls (adr/011, features/F27, docs/spikes/reports), (3) data model risks (data-model/00..06, 99-reconciliation.md, plus the generated database docs in docs/db/ with EXTRACT-REPORT.md and DATA-MODEL-FIX-LIST.md, and the browser-side IndexedDB design in docs/browser-database.md), (4) over-scoping and sequencing risks (docs/19-build-order.md, docs/04-phases.md, docs/18-parallel-build-plan.md), (5) requirements we may be missing compared with Linear and Jira, (6) the local-first sync engine and the Shadow DOM embedding (adr/012, adr/003, spike reports S3/S7).

Report findings as a table: ID, severity (blocker/major/minor/nit), area, finding, evidence (file + section), recommendation, and a decision-needed column with 2-3 options. Group by theme. Known weak spots are listed in docs/REVIEW-PACK.md section 3 and PLAN-FOR-REVIEW.md section 10: confirm or refute them rather than repeating them.
---
After the review: copy the findings table back to <DRAQEN_ROOT>/docs/review-findings.md (or tell the Draqen session where it is saved) so the main session can ask the owner the decision questions.
