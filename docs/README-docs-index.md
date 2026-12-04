# Draqen docs index (Nov 17)

Product: `00-vision` .. `09-automation-rules-and-loops`, `13-ui-pages-inventory`, `14-discovery-questions` (every answer), `15-performance-budget`, `16-editions-and-plans`.
Decisions: `adr/001..011`. API: `12-api-conventions`. UI: `ui/*.md` (reviewed pages).
Data: `data-model/00-conventions`, `01..06` domain files (372 tables (see docs/db/EXTRACT-REPORT.md); `06` is split into `06`, `06b-account-lifecycle`, `06c-code-reviews`, `06d-multi-company-control-plane`, `06e-archive-tiering-and-browser-keys`; generated DDL in `db/ddl/`, migration order in `db/migrations-order.md`), `96-interview-patches`, `98-decisions-register`, `99-reconciliation`.
Database explorer and diagrams (generated from the six domain files; counts, FK graph, Mermaid ER per subsystem): `db/README.md`, offline interactive explorer `db/explorer/index.html` (`open docs/db/explorer/index.html`), rebuild `bash docs/db/build.sh`.
Browser database (the real per-user IndexedDB local-first store of the sync engine, not the server Postgres): `browser-database.md`, diagrams `diagrams/A13-browser-database.md`, interactive explorer with size calculator and eviction simulator `browser-db/index.html` (rebuild `python3 docs/browser-db/build.py`; mock UI serves it at `/browser-db/`).
Catalogs: `catalogs/permissions.md`, `catalogs/events.md`, `catalogs/addenda/*` (merged by `catalogs/tools/merge.py`: 438 atoms, 825 events, 95 entitlement keys).
Features: `features/S1-issue-security-levels.md`, template and index in `features/`.
Build: `04-phases` (build waves, single launch), `18-parallel-build-plan`, `build/WAVE1-BATCH1.md`, `build/WAVE1-BATCH2.md` and `build/WAVE1-BATCH3.md` and `build/WAVE1-BATCH4.md` and `build/WAVE1-BATCH5.md` (all merged, U29 held) and `build/WAVE1-BATCH6.md` (proposal), `build/SKIP-LIST.md` (everything skipped, deferred or held back, with owner decisions and spike gates) and `build/SEQUENCE.md` (waves, batches, critical path); `tools/work-units/skiplist.py` regenerates their unit parts.
Still to write: design-system, testing-strategy, ci-cd, i18n-keys, per-module feature docs, Wave 0 spikes (Floci, collab editing, Lambda cold start + DB connections).
Nov 20 additions: `features/F30-archive-tiering.md` (cold archive of old closed issues, 18 units; archived stubs searchable by title, key and every source id, D-F30-3 resolved Nov 20), `spikes/S12-archive-restore-latency.md` (brief), `data-model/06` section 31 (5 tables: manifests, runs, tombstones, `issue_external_ids`, `issue_archive_search`), `jobs-and-schedulers.md` 4.9a, `pricing-and-cost-model.md` 2.6, `catalogs/addenda/F30-*.md`, `tools/keymap-layouts/layout-test.mjs` (keyboard layout fixture test), `08-keyboard-shortcuts.md` Layout check, `review/ui-design/DECISIONS-NEEDED.md` N23, `features/DECISIONS-ANSWERED.md` batch 13.
Dec 2 2026 additions (batch 34): `review/simplification-evidence-ledger.md` (every simplification candidate of the two independent reviews with the evidence required; none adopted; proposed spikes S14 to S21), `adr/015-work-hierarchy.md` section 13 (initiatives with multiple parents), `data-model/04` 5.15 `initiative_relations`, `catalogs/addenda/F10b-*.md`. Dec 3 2026 (batch 35): `data-model/04` 5.16 `initiative_projects` (a project may belong to several initiatives, owner-approved W1B7-Q1), `catalogs/addenda/F10c-*.md`, F10 4.2 and RULE-71..74.

Stage 1 product review (Dec 4 2026, documentation only; nothing in it is an owner decision; every finding carries one classification and nothing is claimed implemented because a document or the mock exists): in `review/stage1/`.

| Deliverable | Purpose |
|---|---|
| `FEATURE-COVERAGE.md` | capability matrix against Linear, Jira and alternatives: ITSM, time tracking, migration, initiatives, AI and extensions, contradictions, gaps |
| `DECISION-REGISTER.md` | every recorded decision classified; pending, suspect and needed-before-implementation lists |
| `IMPLEMENTATION-READINESS.md` | what the code contains, blockers, spikes, critical path, risks, proposed order of work |
| `MOCK-DOCS-ALIGNMENT.md` | mock versus specifications (the mock is evidence, not a requirement); revised for a stale mock base |
| `REVIEW-FIXES.md` | 113 corrections, the open backlog by file, the de-duplicated owner questions, how to re-run the checks |
| `PRODUCT-REVIEW.md` | executive summary, positions, blockers, proposals |
