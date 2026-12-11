# Decisions, Lane D: planning, docs, KB, customers

Scope: F10 projects, roadmap (64), F12 documents, collab editing (51.5), F13 knowledge base (36.5), F14 customers (60.5).
Remaining: ~213 session-days (Dec 9 2026 snapshot). Migration hours 12 to 15.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 11 2026 sync 10: DECIDED B58-PERM1 and B58-EMAIL1, implemented
- **DECIDED B58-PERM1 (owner "ok", Dec 11 2026), implemented in api #186:** the `updateDocument`, `updateCustomer`, `acquireEditLock`, `putDocumentContent` operations list only the always-required atom. Owner to confirm: `submitReview` `any`; `listSlaOverrides` reading.
- **DECIDED B58-EMAIL1, implemented in api #185.** **OWNER:** role-switch allowlist entry for the resolver file.
- B58-SUPPORT-BP stays a RECOMMENDATION (no answer).
### Dec 11 2026 sync 9: OWNER items from api #178 and #182 (no owner answer recorded)
- **PROPOSED-BY-LANE-A, awaiting owner OK (B58-PERM1, Dec 11 2026; the owner asked for an explanation, see DECISIONS-ANSWERED batch 58) (api #178, PASTE-LOG `docs.md`):** recommendation: `x-permissions` lists only always-required atoms, the handler checks `doc.create` for a cross-scope move, later `x-permissions-conditional`. TODO lane D: follow-up PR in api after the OK. `updateDocument` is `all` of `[doc.edit, doc.create]`, but `doc.create` applies only to a cross-scope move (RULE-4), so a static `all` over-restricts the common path once the runtime reads the mode. Options: keep; one required atom (`doc.edit`, the handler checks `doc.create`); a future `x-permissions-conditional`. Not decided.
- **RECOMMENDATION awaiting owner OK (B58-SUPPORT-BP, Dec 11 2026):** step 12 of the base migrations note (Support blueprint JSON, a built-in "Support desk" workspace template) is not built (no built-in blueprints and no signing key from F03-37); defer until the F03 blueprint units land; who authors and signs built-in blueprints is a later decision.
- **DECIDED (B58-EMAIL1, Dec 11 2026, delegated to lane A; api PR number to be filled by the next sync):** `email_messages` unique per (workspace, provider, provider message id), `ON CONFLICT DO NOTHING` for ingestion dedupe; `email.resolve_email_provider_message` must not pick arbitrarily when per-mailbox providers reuse ids.
- Not owner: lane B confirms the step 5 hand-off (no `ALTER TABLE issues` needed); the five definer rows in `docs/data-model/01` section 3.0.3 are a docs follow-up.
### Dec 11 2026 sync 8: DECIDED A3, A4, A5, A7 (given Dec 10 2026, batch 57; landed)
- **DECIDED A7:** F10-92: no DELETE for `draqen_app` on `*_versions`, `*_snapshots` and `kb_feedback` (retention role only); KB daily stats (`kb_daily_stats`, `kb_article_stats_daily`) are written through `draqen_rollup`; merged migrations are immutable. Landed in api #171 as the expand migration `kb/20261210120400_history_grants_followup.sql`. No retention role exists yet, so purge of these rows is owner-run until F22.
- **DECIDED A5:** `docs.collab` exists in the catalogue (docs #97, api #168); `createCollabTicket` now has `x-entitlement: docs.collab`.
- **DECIDED A3, A4:** swept in api #177: kb (9 operations, mode `any`; `prepareKbInsert` and `searchKb` say "plus" in prose but the doc form is a pipe, read as `any`), customers (6: `getCustomer` `any`, five `all`; `updateCustomer` picks an atom by a body value, so the stricter `all` is recorded), kb-public is `[none]` everywhere. Open: the docs fragment (`docs.yaml`, 7 first-atom operations) is part of the sla and docs sweep in flight.
- Still OWNER (from api #165 and #171): the `projects.status_id` FK to `project_statuses` (U-F10-47), the FK from `project_role_defaults` (workflow module, lane C), confirmation of the partition classes (planning_events and rollups L, dashboard_schedule_runs M, doc_updates and kb_search_log S) and of the three unpartitioned `daily_issue_stats_*` rollups; `kb_public_redirect*`, `kb_public_record_*` and the `auth.resolve_*` functions are not built. api #171 left three duplicate cascade FKs: a later contract file must drop `fk_cycle_snapshots_cycle_id`, `fk_project_snapshots_project_id` and `fk_doc_snapshots_document_id`. If F12 compaction must delete old `doc_snapshots`, it needs the retention path (A7 includes `*_snapshots`).

### Dec 11 2026 owner decisions that touch lane D (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- A7: F10-92, no DELETE for `draqen_app` on `*_versions`, `*_snapshots`, `kb_feedback`; KB daily stats via `draqen_rollup`; change only by a new expand migration. A5: `docs.collab` catalogue key. A3 and A4: `x-permissions-mode`, `[none]`, `[authenticated]`; sweep your own fragments.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- OWNER (api #164, F12; the `docs.collab` key is DECIDED A5, Dec 10 2026): docs entitlement gating (`listDocuments` gated by the source, other writes ungated) versus RULE-10; catalogue key `docs.collab` (RULE-41, plan Enterprise or add-on `docs_collab`).
- OWNER (api #161, F14): identity `JobRef` lacks `import_job_id`; make the import start response keep it (extend `JobRef` or a local schema) or confirm it equals `job_id`.
- OWNER (api #157, F13): `x-audit` classes for publish, unpublish, archive, delete and public-site changes; `x-write-envelope` for `KbArticleWrite`; rich text limits; public `{path}` slashes; `kb_public` as an operation entitlement.

(none yet)
