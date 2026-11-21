# Parallel build plan (elastic: as many sessions as can run safely)

**Session count is not fixed (decided Nov 16).** It can be fewer or many more than ten. The limit is not the number of sessions but how many independent, well-specified work units exist at a moment without creating bugs or merge conflicts. The plan therefore defines *work units* with clear boundaries, and the integrator launches as many sessions as there are ready units.

## Ready-unit rule (when a unit may start)
A unit is **ready** when all are true: (1) its feature doc is `reviewed`; (2) the contract section (`contract/<module>.yaml`) is merged; (3) its dependency units have merged **interfaces** (not necessarily implementations); (4) it owns files no other active unit touches; (5) a fixture/mocks set exists for what it consumes; (6) CI can run its tests alone. Units that fail any check wait.

## Splitting finer for more parallelism
Streams below are the coarse level. Each stream splits into sub-units by **vertical slice or operation** (e.g. issues: create, update, list/filter, relations, subscribers, drafts, templates; each is a handler + service + repo + tests + UI piece). With the small-files rule (one handler per file), tens or hundreds of units can run at once. Stop adding sessions when merge-train wait time exceeds build time, or CI/integration failures start rising; reduce then.

## Throttle signals
Add sessions while: CI green rate stays above 90%, merge queue under ~1 day, no two units edit one file. Slow down when: repeated conflicts, flaky tests, contract churn, or review backlog.


Principle: since launch happens only when everything is done, the goal is **maximum parallelism with minimum blocking**. That needs (1) stable shared interfaces first, (2) disjoint code ownership, (3) mocks so UI never waits for API and the API never waits for UI.

## Wave 0: shared foundation (blocks everything; 1-2 weeks, 3-4 sessions)
| Session | Deliverable |
|---|---|
| F1 Repo and CI | Repos, lint, small-file rule, CDK skeleton, docker compose, `dq` CLI skeleton, Floci spike |
| F2 Contract | `openapi.yaml` conventions, error model, pagination/filter schemas, generated Go stubs, JS/Python/Go SDK pipeline, mock server |
| F3 Core backend kit | Router, authz (`Can`), tenancy/RLS middleware, DB layer (rds/proxy/neon), migrations, outbox/queue interface, entitlements, settings inheritance, config versioning (draft/publish) framework, event bus |
| F4 UI kit | `<draqen-app>` shell, router, keymap, design tokens/theming, i18n, Redux/RTK Query setup, shared components (picker, popover, virtual list, editor wrapper), perf budget in CI |
Nothing else starts until F2 and F3 interfaces are merged (stubs may be empty but signatures frozen).

## Wave 1: domain streams (coarse level; split into many sub-units as above)
Backend sessions own `internal/<module>/`; UI sessions own `src/features/<name>/`. Each pair works from its feature doc and the mock server.
| # | Stream | Backend module | UI feature | Depends on |
|---|---|---|---|---|
| 1 | Identity and access | tenancy, auth realms, roles, groups, customers, invitations | admin-access, members | F2, F3 |
| 2 | Issues core | issues, types, keys, relations, subscribers, drafts, templates | issue-create, issue-detail | F2, F3 |
| 3 | Workflow and fields | statuses, transitions, field configs, role fields, gates registry, versions | admin-workflow, admin-fields | stream 2 schema (draft ok) |
| 4 | Comments and collaboration | comments, reactions, attachments/files, mentions, rich text (JSON/text/markdown) | comments UI, editor | stream 2 schema |
| 5 | Views and search | filter AST, query language, saved views, search (FTS/trigram), layouts | issue-list, board, command menu | stream 2 schema |
| 6 | Planning | projects, milestones, components, cycles, releases/versions, roadmap data | projects, cycles, roadmap pages | stream 2 schema |
| 7 | Service desk | customers, SLA, calendars, email in/out, canned responses, CSAT | support queue, customer layout | streams 1, 2, 4 |
| 8 | Notifications and realtime | notifications, prefs, SSE/poll, email sender, Slack/Teams/push | inbox, bell, prefs | stream 2 events |
| 9 | Automation and integrations | rules engine, triggers/actions, webhooks (out/in), git adapters, API keys, OAuth | admin-automation, admin-integrations | streams 2, 3 events |
| 10 | Data in/out and reporting | importers (Linear/Jira/CSV/GitHub), sync, export, audit, retention, dashboards, rollups, translation/glossary | admin-data, dashboards | streams 2, 3 schemas |
UI-only helper sessions: shell/navigation (ui/shell.md), customer mode, responsive/PWA, accessibility.

## Wave 2: integration and hardening
End-to-end flows, performance at 1M issues, security review, load tests, docs/SDK polish, SOC2-ish controls, HA profile, Floci-based CI suite, migration rehearsal.
Wave 3 (still before launch): Loops/AI (Phase 4 scope), graph workflow editor, offline queue, bridge/cross-company mode if in scope.

## Rules that make parallel sessions safe
1. **Feature doc `reviewed` before a session starts**; the session may only change its module and shared files via PR to F2/F3 owners.
2. **Contract-first:** API changes land in `openapi.yaml` first (owned per module section files `contract/<module>.yaml`, merged by tooling), so two sessions never edit the same YAML.
3. **Database:** one migration directory per module with timestamp prefix and a module tag; cross-module FKs only to tables declared in `11-data-model.md`; one session owns the shared `issues` table (stream 2), others request columns through the doc.
4. **Events are the integration seam:** modules publish/consume `issue_events` and outbox topics defined in `docs/events.md` (to write); no module calls another module's repo, only its service interface.
5. **Mocks:** each module ships a fixture set (`testdata/`) and the UI mock server serves them so UI sessions can finish without the real API.
6. **Small files + tests:** every PR includes unit tests and a contract test; CI enforces the line limits.
7. **Daily merge train:** a single integrator session (or human) merges, runs the full suite on Floci, and resolves conflicts.
8. **Definition of done:** feature doc updated, OpenAPI updated, SDKs regenerated, i18n keys added, permission atoms registered, entitlement key set, metrics/log fields present.

## Docs still needed before launching 10 sessions
`events.md` (event and outbox catalogue), `permissions.md` (full permission atom list), `i18n-keys.md` convention, `design-system.md` (tokens, components), per-module feature docs (reviewed), `testing-strategy.md`, `ci-cd.md`. Sessions can start (as many as there are ready units) once Wave 0 is merged and these docs exist.
