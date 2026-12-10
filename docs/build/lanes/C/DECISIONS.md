# Decisions, Lane C: workflow, views, triage, cycles

Scope: F06 workflow, fields, gates (44), F07 filters, search, views (47), F08 list, board layouts (59.5), F09 triage, my issues, home (35), F11 cycles, releases, jobs (33.5).
Remaining: ~219 session-days (Dec 9 2026 snapshot). Migration hours 08 to 11.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 11 2026 owner decisions that touch lane C (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- Q4: F06-01 replaces the `issues_status_guard` stub and ships tests of every transition outcome; no F04 writer before it. A3 and A4: `x-permissions-mode`, `[none]`, `[authenticated]`; sweep your own fragments.
- Still open (board section b): issue-type and batch operation ownership, `GateFailed` shape (M04), `expected_version` versus `If-Match`.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- OWNER (api #155): issue types: which fragment owns the four operations and which shape wins; a convention for body-dependent atoms (`x-permissions-conditional`).
- OWNER (api #154): `batchUpdateIssues` and `undoIssueChange` ownership; contract-first reading of the F06-17 and F08-U01 dependencies.

(none yet)
