# Decisions, Lane C: workflow, views, triage, cycles

Scope: F06 workflow, fields, gates (44), F07 filters, search, views (47), F08 list, board layouts (59.5), F09 triage, my issues, home (35), F11 cycles, releases, jobs (33.5).
Remaining: ~219 session-days (Dec 9 2026 snapshot). Migration hours 08 to 11.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 15 2026: F06-04 validation code table (OWNER answer recorded as B66-CODES1; table NOT yet approved)
- **DECIDED (owner, Dec 15 2026, board item 52, D15-5, Option A):** the PROCESS. Simon writes ONE table of all eight codes here; the owner approves it once (board item 54); only then do the codes go into the contract, i18n and the data model through normal PRs. The codes themselves are NOT approved.
- **Simon to do:** replace the placeholder below with the table, one docs-only PR in this file (no claim needed for a decisions entry). Columns: code, meaning, HTTP status, where used (file in api #213), proposed i18n key (`validation.<code>` per F06 RULE-61), data-model/contract change needed. Each code must map to a documented rule (cite it); a code that maps to none is struck or becomes an owner question.
- **The eight (names from api #213, state: merged; Michael's reading, Simon confirms):** `workflow.multiple_default_status`, `workflow.default_status_category`, `workflow.transition_endpoint_unknown`, `workflow.acl_subject_missing` (warning), `workflow.gate_transition_unknown` (the five not in 03 3.32); `workflow.validation_facts_missing`, `workflow.removed_status_facts_missing`, `workflow.status_name_in_use` (the three new). Simon: also say whether the other op-time codes of `draft/errors.go` (`workflow.op_unknown`, `op_args_invalid`, `id_in_use`, `status_not_found`, `transition_not_found`, `remove_default_status`, `status_remove_needs_plan`, `transition_invalid`, `transition_duplicate`, `system_key_taken`, `sort_key_exhausted`; `too_many_statuses` is already in 03 3.32) belong in the same table; the api #213 PR body says the doc lists no op-error codes. If so the table has more than eight rows; tell Michael.
- **What api #213 exposes today (checked Dec 15 2026):** the eight are Go constants in `internal/workflow/validate/types.go` and `internal/workflow/draft/errors.go` only. They appear in no contract fragment, i18n file or data-model doc, and F06-06 (HTTP) is not built, so no client can receive them yet. FLAG: the code is merged before approval; F06-06 must not expose them in the contract until item 54 is approved.
- **Table (Simon fills):** (none yet)

### Dec 15 2026: F07 printer grammar, Option B (OWNER answer recorded as B63-GRAM1)
- **DECIDED (owner, Dec 15 2026, board item 49, D15-2):** extend the grammar to write every valid filter shape. No Normalize rewrite rules, no tightening of `Validate`.
- **Simon to do:** propose the concrete syntax additions here and in the api #211 PR body for the shapes listed in B63-GRAM1; Michael confirms; then lane C updates the F07 grammar section (8.4.1 to 8.4.5).
- **Unconfirmed (not owner):** the syntax itself. Nothing is decided about it.

### Dec 11 2026 sync 8: DECIDED A3 and A4 apply to your fragments (sweep open as api #175)
- **DECIDED A3, A4 (Dec 10 2026):** all atoms listed, `x-permissions-mode: any|all`, `[none]`, `[authenticated]`. Your sweep of `workflow.yaml`, `fields.yaml` and `issue-views.yaml` is open as api #175 (not merged as of Dec 10 2026 21:30 UTC). Contract pastes F07-U01 (api #172), F09-01 (#173) and F11-19 (#174) are open; their claims are docs #100, #102 and #104, F06-01 is docs #98.
- Q4 stands (DECIDED, Dec 10 2026): F06-01 replaces `issues_status_guard` and ships tests of every transition outcome; no DELETE on `statuses`; no F04 writer before it.
- From api #165 (open question for lane C): `project_role_defaults.project_id -> projects` (workflow module, F06-01) is not written because the table does not exist yet; whoever lands second adds the FK (`NOT VALID`, then `VALIDATE`). Also `cycle_completion_items.prev_status_id -> statuses` is also for F06-01.

### Dec 11 2026 owner decisions that touch lane C (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- Q4: F06-01 replaces the `issues_status_guard` stub and ships tests of every transition outcome; no F04 writer before it. A3 and A4: `x-permissions-mode`, `[none]`, `[authenticated]`; sweep your own fragments.
- Still open (board section b): issue-type and batch operation ownership, `GateFailed` shape (M04), `expected_version` versus `If-Match`.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- OWNER (api #155): issue types: which fragment owns the four operations and which shape wins; a convention for body-dependent atoms (`x-permissions-conditional`; PROPOSED-BY-LANE-A, B58-PERM1, awaiting owner OK).
- OWNER (api #154): `batchUpdateIssues` and `undoIssueChange` ownership; contract-first reading of the F06-17 and F08-U01 dependencies.

(none yet)
