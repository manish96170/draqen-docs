# Feature doc conventions v2 (binding for all feature docs in `features/`)

Goal: a build session (or a team of sessions) can implement the feature end to end with **zero questions and near-zero blockers**. Anything not decided is listed with a recommended default and the doc is written using the default.

## Inputs every writer must read first
`data-model/00-conventions.md`, `data-model/01..06` (your tables), `data-model/99-reconciliation.md`, `catalogs/permissions.md` + `catalogs/addenda/*-permissions.md`, `catalogs/events.md` + addenda, `12-api-conventions.md`, ADRs 001-012, `15-performance-budget.md`, `16-editions-and-plans.md`, `18-parallel-build-plan.md`, the `ui/*.md` pages named in your brief, `14-discovery-questions.md` (decisions), `08-keyboard-shortcuts.md`.

## Required sections (file `features/<ID>-<slug>.md`)
1. **Summary and scope** (in/out of scope; launch scope; links to ui pages, ADRs, data-model sections).
2. **Dependencies**: interfaces you consume (module, function/API, what you assume) and interfaces you provide (Go interfaces / events / REST / store entities) with exact signatures so other units can code against them in parallel.
3. **Data**: tables used (owner file+section), new columns/indexes needed (as requests, never redefine others' tables), migration ordering note.
4. **API contract**: complete OpenAPI 3.1 fragment (paths, methods, params, request/response schemas, error codes incl. `gate_failed`, pagination/filter use, permission atoms per operation, entitlement keys, rate-limit cost, idempotency/`expected_version` behaviour). Must be valid YAML in fenced blocks. Put it at the end of the section as one block `contract/<module>.yaml` content.
5. **Events, notifications, webhooks, realtime**: exactly the catalogue names emitted/consumed, payload deltas if any.
6. **Permissions and visibility**: atoms (existing names only; new ones go to `catalogs/addenda/F<ID>-permissions.md`), scopes, customer/guest/security-level behaviour, audit level.
7. **Business rules and edge cases**: numbered, each testable (RULE-n), including concurrency, soft delete/undo, limits by plan, import/sync origin, tenant isolation, error messages (i18n keys).
8. **Backend design**: Go package layout (`internal/<module>/...` with one handler per file <= ~80 lines per the small-files rule), key algorithms with pseudocode, SQL for the hot queries (with the indexes they rely on), transaction boundaries, outbox writes, jobs and schedulers.
9. **UI design** (if the feature has UI): feature folder `src/features/<name>/`, components with props and states (loading/empty/error/forbidden/offline), sync-store entities read/written, local indexes, mutations (optimistic behaviour and rollback), server fallbacks, keyboard shortcuts (reference `08-keyboard-shortcuts.md`), i18n keys list, a11y, responsive behaviour, smoothness rules from ADR-012, Shadow DOM concerns.
10. **Work units**: table `ID | title | side (api/ui/infra/docs) | files to create (exact paths) | depends on (unit IDs and interfaces) | acceptance criteria (testable) | size (S/M/L) | can run in parallel with`. Each unit <= one focused session; target 6-30 units per feature. Include a unit for contract tests, one for seed/fixtures/mocks, one for e2e.
11. **Test plan**: unit, contract (OpenAPI conformance), integration (Floci/docker), security (tenant isolation, visibility, IDOR, injection), performance (volumes and p95 from the budget), accessibility, i18n pseudo-locale, migration tests. Specific scenarios, not generalities.
12. **Observability**: log fields, metrics, traces, alarms, dashboards specific to the feature.
13. **Rollout**: feature flag/entitlement keys, migrations ordering, backfills, kill switch, docs to update.
14. **DECISIONS-NEEDED**: `D-<ID>-<n>` with options, recommended default (already used in the doc), impact if wrong. Only real uncertainties.
15. **Definition of done** checklist.

## Quality bar
Self-contained for implementers: names, columns, endpoints, events and atoms must match the data model and catalogues exactly (verify by reading). If something you need does not exist, define it in your doc as a request and add events/atoms to your own addenda files `catalogs/addenda/F<ID>-events.md` and `catalogs/addenda/F<ID>-permissions.md` (same table formats as the catalogues). Do not edit other docs. Prefer concrete (pseudocode, SQL, JSON, YAML) over prose. No filler.
