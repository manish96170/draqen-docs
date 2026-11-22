# Draqen docs index (Nov 17)

Product: `00-vision` .. `09-automation-rules-and-loops`, `13-ui-pages-inventory`, `14-discovery-questions` (every answer), `15-performance-budget`, `16-editions-and-plans`.
Decisions: `adr/001..011`. API: `12-api-conventions`. UI: `ui/*.md` (reviewed pages).
Data: `data-model/00-conventions`, `01..06` domain files (372 tables (see docs/db/EXTRACT-REPORT.md); `06` is split into `06`, `06b-account-lifecycle`, `06c-code-reviews`, `06d-multi-company-control-plane`, `06e-archive-tiering-and-browser-keys`; generated DDL in `db/ddl/`, migration order in `db/migrations-order.md`), `96-interview-patches`, `98-decisions-register`, `99-reconciliation`.
Database explorer and diagrams (generated from the six domain files; counts, FK graph, Mermaid ER per subsystem): `db/README.md`, offline interactive explorer `db/explorer/index.html` (`open docs/db/explorer/index.html`), rebuild `bash docs/db/build.sh`.
Browser database (the real per-user IndexedDB local-first store of the sync engine, not the server Postgres): `browser-database.md`, diagrams `diagrams/A13-browser-database.md`, interactive explorer with size calculator and eviction simulator `browser-db/index.html` (rebuild `python3 docs/browser-db/build.py`; mock UI serves it at `/browser-db/`).
Catalogs: `catalogs/permissions.md`, `catalogs/events.md`, `catalogs/addenda/*` (to merge).
Features: `features/S1-issue-security-levels.md`, template and index in `features/`.
Build: `04-phases` (build waves, single launch), `18-parallel-build-plan`.
Still to write: design-system, testing-strategy, ci-cd, i18n-keys, per-module feature docs, Wave 0 spikes (Floci, collab editing, Lambda cold start + DB connections).
Nov 20 additions: `features/F30-archive-tiering.md` (cold archive of old closed issues, 18 units; archived stubs searchable by title, key and every source id, D-F30-3 resolved Nov 20), `spikes/S12-archive-restore-latency.md` (brief), `data-model/06` section 31 (5 tables: manifests, runs, tombstones, `issue_external_ids`, `issue_archive_search`), `jobs-and-schedulers.md` 4.9a, `pricing-and-cost-model.md` 2.6, `catalogs/addenda/F30-*.md`, `tools/keymap-layouts/layout-test.mjs` (keyboard layout fixture test), `08-keyboard-shortcuts.md` Layout check, `review/ui-design/DECISIONS-NEEDED.md` N23, `features/DECISIONS-ANSWERED.md` batch 13.
