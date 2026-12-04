# Draqen: plan for independent design review

Single input document for a design-review workflow. It summarises about 84,000 lines of Markdown under `docs/` (roughly 1,000+ pages) so a reviewer can judge the whole plan without reading it all. Written Nov 19 2026. Nothing has been built yet except the mock UI and spike code; there is no production code to review.

How to read it: every claim names its source file (paths relative to this file). Counts come from generated reports (`19-build-order.md` from `tools/work-units/build.py`, `catalogs/MERGE-REPORT.md` from `catalogs/tools/merge.py`), re-run on Nov 19. Anything marked **(unverified)** is from memory, an estimate, or a statement in a doc that this summary could not check against a measurement. Prices are AWS list prices from memory and must be re-checked.

---

## 1. What Draqen is

**Goal.** An issue tracker in the Linear/Jira class that the owner's company controls: cheaper per seat, deeply customisable (for example required-field gates on status transitions, which Linear lacks), with customer management and service desk on the same data. Source: `00-vision.md`.

**First user.** The company's own team (about 200 users): replace Linear, with import from Linear and Jira and no data loss. Also customers of the company (support portal), guests, and later other companies.

**Users and member types.** Three hard member types: `internal`, `customer`, `guest`. Twelve built-in roles (`catalogs/MERGE-REPORT.md`; role list in `data-model/01-identity-access.md`). Customer and guest types can never hold internal-only permissions (`adr/008-authorization.md`).

**Deployment modes** (same Go binary and same UI bundle everywhere):
| Mode | Shape | Source |
|---|---|---|
| Our cloud (first production target) | AWS serverless: API Gateway HTTP API, Lambda (arm64 Go), Postgres (RDS or Neon), S3, CloudFront, SQS, EventBridge Scheduler, SES. Region configurable; ours is multi-region, primary `us-west-2`, DR `us-east-1` | `adr/011-serverless-architecture.md`, `features/F27-infra-deploy-observability.md` |
| Embedded in the company dashboard | `<draqen-app>` web component in Shadow DOM, loaded lazily; host provides the login token (Firebase) | `adr/003-ui-embedding.md`, `adr/006-auth-and-routing.md` |
| Standalone cloud for other customers | same bundle with its own login (Firebase, OIDC, SAML, local password + TOTP) | `adr/006-auth-and-routing.md`, `features/F01-auth-realms-sessions.md` |
| Self-hosted / on-prem | Docker compose (api, worker, Postgres, MinIO); signed licence file; Cloud Run and Helm are placeholders | `adr/005-deployment.md`, `features/F25-billing-plans-instance-admin.md` |
| Later (not v1) | multi-tenant SaaS at scale, "bridge" linking on-prem to a cloud workspace | `00-vision.md`, `04-phases.md` |

**Launch policy (decided Nov 16).** Draqen launches only when everything planned is finished. "Phases" in `04-phases.md` are build waves for parallel AI sessions, not releases. Anything labelled Phase 2+ is still in launch scope. Only the "Not scheduled" list is out (initiatives [superseded Nov 24 2026: built and counted, batch 27; Stage 1 review annotation], calendar layout, test-case management, SMS, user erasure, legal hold [Stage 1 review annotation: F22/F30 and batch 19 DEC-3 specify erasure targets and a hold flag, but `04-phases.md` still lists both as Not scheduled and does not decide their timing; specification versus schedule is an open owner question, Q-08], anonymous web forms). Consequence for the reviewer: scope is very large (1,044 work units, 1,273 session-days) and there is no staged MVP to cut to unless the owner changes the policy.

**Stale text to know about.** `00-vision.md` still lists wiki/docs and full service desk as non-goals, but F12 (documents), F13 (knowledge base), F14-F16 (customers, SLA, support desk) are in launch scope. `README-docs-index.md` still says "ADR 001..011" and "360 tables (see docs/db/EXTRACT-REPORT.md)". Treat the F-docs and ADRs as authoritative.

---

## 2. Key decisions and why

Status legend: A = accepted by the owner, S = accepted after a spike, P = ADR file still says "Proposed" but later docs build on it (see risk R12).

| # | Decision | Choice | Alternatives rejected (and why) | Source |
|---|---|---|---|---|
| 1 | Backend language and stack | **Go**, one modular monolith, `chi`, `sqlc`, `oapi-codegen`, migrations expand/contract; Lambda `provided.al2023` arm64. Small-file rule (handler <= 80 lines) enforced by a lint (A) | Rust (slower to build), Kotlin/Java (cold starts), .NET (footprint), Python (core API; allowed for AI workers), TypeScript (team preference). Console-editable functions dropped | `adr/002-backend-language.md`, `adr/011-serverless-architecture.md` |
| 2 | API style | **REST + OpenAPI** with Linear's conventions (cursor pagination, comparator filters, leaky-bucket rate limits with cost units, signed webhooks, `DQ-123` ids). SDKs JS, Python, Go, plus CLI and MCP (A) | GraphQL (what Linear uses; owner chose REST). Composite view-model endpoints if round trips grow, not GraphQL | `adr/010-api-style.md`, `12-api-conventions.md` |
| 3 | Database | **PostgreSQL 16** (pgvector, JSONB for config blobs only, FTS). RDS `t4g.small` single-AZ for our prod; Neon free tier for dev and staging; `dbAccess: rds | rds-proxy | neon` switch (P/A) | DynamoDB as primary (ad-hoc filters, no joins, AWS-only, breaks on-prem). Aurora Global DB reserved but not built | `adr/001-database.md`, `adr/001-addendum-neon.md`, `adr/011-serverless-architecture.md` section 5 |
| 4 | Serverless shape | **One `api` Lambda** with a table-driven router, plus separate `worker-events`, `worker-jobs`, `scheduler`, `email-in`, `authorizer` (and `stream`/`push`/`collab` only if flags on). Queue = Postgres transactional outbox then SQS; webhooks and jobs on the same path | Per-module or per-route Lambdas (more cold starts, more connections). Kafka/RabbitMQ/Redis (ops, not needed below about 5k events/s). `apiShape` flag can split later | `adr/011-serverless-architecture.md`, `adr/004-queue-and-jobs.md` |
| 5 | Tenancy | Shared database, `workspace_id` on every business table, composite FKs `(workspace_id, x_id)`, **forced RLS** on `app.workspace_id`, fail closed; app role `draqen_app` is NOBYPASSRLS | Schema-per-tenant or database-per-tenant (not stated as evaluated in the docs; **unverified** that it was considered) | `data-model/00-conventions.md`, `diagrams/A08-tenancy-and-data-model-map.md` |
| 6 | Visibility layers | Visibility is **SQL predicates inside every list/get**, never post-filtered: L0 tenant, L1 teams, L1b security level, L1c organisation and grants, L2 member type (customer/guest rules), L3 permission plan. Single-resource misses answer 404 | Post-filtering in code (leaks counts, pagination, search ranking) | `adr/008-authorization.md`, `diagrams/A06-security-layers.md`, `data-model/01-identity-access.md` 4.4 |
| 7 | Authorization | Configurable RBAC with scoped grants, deny wins, small fixed condition vocabulary (`own_only`, `same_customer`, `status_category`), one function `authz.Can`; permission atoms from a generated catalogue (420 atoms) | ABAC with free-form conditions (arbitrary code); org-owned roles (deferred, roles are workspace-wide at launch) | `adr/008-authorization.md`, `catalogs/MERGE-REPORT.md` |
| 8 | Authentication | Embedded mode: host gives a token provider (Firebase ID token verified locally in Go via JWKS); JIT provisioning; **auth realms** per member type (firebase, oidc, saml broker, local, magic link); instance super admin has a separate realm | Bundling Firebase SDK in the element; auto-linking accounts by email from untrusted issuers (rejected) | `adr/006-auth-and-routing.md`, `features/F01-auth-realms-sessions.md`, `features/DECISIONS-ANSWERED.md` batch 3 |
| 9 | Realtime policy | **Hybrid**: push only for the open issue, inbox and active comment thread; everything else polls (default 5 s). Push is **off by default** (`features.push=off`); a per-scope *requested* mode vs a server-computed *effective* mode. Separate push WebSocket API, never shared with collab | Push for everything (message cost dominates at scale); SSE on Lambda (about USD 1.05 per connected user per month **(unverified)**); polling only (misses the < 1 s target for the open issue) | `adr/012-ui-sync-engine.md` item 7 and amendments, `features/F17-notifications-realtime.md` 8.6a, `features/F27...` 6.7 and 6.11 |
| 10 | Collaboration default-off | Live co-editing (Yjs) of documents is **off by default everywhere**; documents use a **single-editor lock** (heartbeat 30 s, expiry 90 s, autosave 5 s, poll 5 s). Co-editing is an Enterprise entitlement or paid add-on enabled by the instance super admin; max 10 editors per room (cap 25). WebSocket infra deployed only when `features.collab` is set (S) | Always-on collab (cost and complexity); container server as default (about USD 51/month standing **(unverified)**). Issue descriptions and comments stay last-write-wins with versions | `features/F12-documents-collab-editing.md` (top and section 12), `spikes/reports/S2-report.md`, `S2b-report.md` |
| 11 | Plans, billing, ban | Plans Free/Pro/Plus/Enterprise/Internal mapped to Linear's limits; entitlements are data (93 keys); Stripe adapter first; no overage billing (usage pauses a feature). Trial 30 d, grace 30 d, then **ban** (no read-only by default); banned scope has no export/import/egress; bot detection; trial-abuse flags (A) | Read-only after expiry; overage billing in v1; self-signup workspaces (flag exists, off) | `16-editions-and-plans.md`, `features/F25-billing-plans-instance-admin.md`, `features/DECISIONS-ANSWERED.md` batch 2 and 6, `diagrams/A10-plans-licensing-ban.md` |
| 12 | Translation and glossary | On-demand, never destructive. Pluggable providers (LibreTranslate, Google, AWS Translate, DeepL, Bedrock). **Our own glossary layer** protects terms with placeholders, independent of provider; scopes workspace/team/customer; switch-off per customer and per security level; monthly char budget | Relying on provider-native glossaries (kept only as an optional retry path) | `adr/009-i18n-translation.md`, `features/F24-translation-glossary.md` |
| 13 | Code reviews | In-app PR review (Linear Diffs equivalent), setting `reviews.mode` = off / list / full / full_ai per workspace, team, project. `list` keeps all code at the provider; `full` needs per-repo opt-in and the viewer's own provider account | Always-on code mirroring; creating PRs from Draqen (deferred) | `features/F29-code-reviews.md` |
| 14 | Import and sync | One importer engine (Linear API, Jira Cloud API, Jira Server/DC export file and REST adapter, GitHub Issues, CSV) with a private fast path (250-item chunks, one `sync_id` per chunk, audited gate bypass) or the public API path. Two-way sync built but enabled for our workspace first (`f21.sync_two_way`) | One-off scripts only; Jira export file only | `features/F21-import-sync-export.md`, `features/DECISIONS-ANSWERED.md` batch 5 |
| 15 | Local-first sync engine | Scoped IndexedDB bootstrap + delta by `sync_id`, local query engine in a Web Worker over the same filter AST, optimistic mutations with idempotency keys and `expected_version`, RTK entity slices. **Scope decided Nov 20 (N1 = C): partial local-first, only metadata, `Notification` and the windowed `Issue` set are local; everything else server-first; poll-only realtime at launch.** Raw `idb`, chunk-segment persistence; default 50k issues in memory (100k allowed), IDB soft cap 120 MB (S) | Dexie; per-row IDB persistence; server-driven lists only (fails the "Linear-smooth" goal) | `adr/012-ui-sync-engine.md`, `features/F26-ui-shell-sync-engine.md`, `spikes/reports/S7-report.md` |
| 16 | UI embedding | `<draqen-app>` custom element, React 19 inside an **open** Shadow DOM (closed root fails in Safari), TipTap with `injectCSS:false`; own React copy so host React 17 is unaffected; first-load JS budget 180 KB gzip (target 160) (S) | Light-DOM slot, iframe (kept only as fallback); Preact alias (breaks the own-React rule) | `adr/003-ui-embedding.md`, `adr/007-rich-text.md`, `design-system.md` 7.5, `spikes/reports/S3-report.md`, `S5-report.md` |
| 17 | Rich text | ProseMirror JSON canonical (`*_json`) plus derived `*_text` in the same transaction; Markdown generated on demand; node whitelist enforced server-side | Markdown canonical (lossy); HTML canonical (sanitisation risk) | `adr/007-rich-text.md` |
| 18 | `sync_id` allocation | Per-workspace **counter row**, allocated as the last statement before commit, one id per bulk chunk | Postgres sequence (not commit-ordered; measured p99 263 ms vs 14 ms at 200 tx/s in the S8 spike) | `catalogs/events.md` 1.4, `spikes/PATCH-LOG.md` |
| 19 | CI integration backbone | **Floci** local AWS emulator for CI stage 7, with a nightly real-AWS smoke. Adoption **overrides** the original 80% rule and is marked "proposed, owner to confirm" (D-ci-15) | `sam local` + testcontainers + nightly real-AWS (the fallback) | `ci-cd.md` sections 17-18, `spikes/reports/S1-report.md` |

---

## 3. Architecture on one page

```
 Browser / host dashboard (React 17)            API client / SDK / CLI / MCP
        |  <draqen-app> (Shadow DOM, React 19,          |
        |  IndexedDB sync store + worker engine)        |
        v                                               v
  WAF (prod) -> CloudFront ---- /ui /kb /share ---> S3 (bundle, KB site)
        |
        +-- /v1/* ---> API Gateway HTTP API --> Lambda authorizer (cache 60 s)
                                   |
                                   v
                          Lambda `api` (router, authz, handlers, 512-1024 MB, reserved concurrency 40)
                                   |  pgx pool 1-2 per instance
                                   v
              Postgres (RDS | RDS Proxy | Neon)  -- RLS forced, outbox, change_log (sync_id)
                                   |
        outbox relay --> SQS --> Lambda `worker-events` (webhooks, notifications, rules, SLA, sync fan-out)
                           SQS --> Lambda `worker-jobs` (import/export/reports, up to 15 min)
        EventBridge Scheduler --> Lambda `scheduler` (SLA ticks, cycles, retention, daily jobs)
        SES --> S3 --> Lambda `email-in`          S3 presigned URLs for files

  Optional, absent by default (CDK flags):
     features.push=ws|sse   -> separate push WebSocket API + Lambda (or `stream` Function URL)
     features.collab=apigw|container -> collab WebSocket API + Lambda, or Fargate + ALB (about USD 51/month, unverified)
     reportsRenderer=lambda-container -> headless-Chromium PNG/PDF renderer
     secondaryRegions / haReplica / failover=auto -> DR profiles
```

Request order in the API (one DB transaction for writes): token, realm, membership, account-state (ban) gate, `authz.Can` plus entitlement, RLS, visibility predicate, projection, then gates, business change, `sync_id`, history rows, outbox and change_log. Automation rules run **after commit** from the outbox; gates and SLA recompute run in-transaction (`data-model/99-reconciliation.md` R11).

Diagrams (Mermaid, rendered by `diagrams/render.sh`; viewer `diagrams/viewer.html`):
- System and AWS: `diagrams/A01-system-context.md`, `A02-aws-deployment.md`, `A03-backend-modules.md`
- UI and sync: `diagrams/A04-frontend-architecture.md`, `A05-sync-and-realtime.md`
- Security and data: `diagrams/A06-security-layers.md`, `A07-data-flow-write-path.md`, `A08-tenancy-and-data-model-map.md`
- Delivery and commercial: `diagrams/A09-environments-and-cicd.md`, `A10-plans-licensing-ban.md`
- Flows FL01-FL15 in `diagrams/flows/` (auth, issue lifecycle, comments, views, customer visibility, service desk, rules, realtime, integrations, import/export, planning, docs/KB/translation, admin config, billing/ban, access control); background jobs in `diagrams/jobs/01..11`.
- Database: generated ER diagrams, per-table reference and an offline interactive explorer for every table, column and FK: `db/README.md`, `db/explorer/index.html` (rebuild with `bash docs/db/build.sh`).
- Browser database (local-first IndexedDB store of the UI sync engine, not the server Postgres): `browser-database.md` (stores, size model, limits, eviction, quota, wipe, decisions D-BDB-1..17; all accepted or resolved Nov 20 batch 14, incl. D-BDB-8: no encryption by default, workspace policy `strict_data_rules` (default off, Enterprise or add-on) forces the strict profile with encryption at rest, section 16; customer members 5,000 issues and 25 MB cap; D-BDB-17 strict numbers owner-approved Nov 21, resolved), `diagrams/A13-browser-database.md`, offline explorer `browser-db/index.html` (served at `/browser-db/` by the mock UI).
- Strict data rules add-on price (corrected by the owner Nov 20, batch 15): **per user, about 15 per user per month list price, **owner-approved Nov 21**, configurable by the superadmin** (add-on price catalogue `billing.addon_prices.strict_data_rules`, never hardcoded); Enterprise includes it. The earlier 49 per workspace is withdrawn (`pricing-and-cost-model.md` 2.7). D-BDB-17 (numeric strict values) resolved Nov 21.
- F00-U00 frozen interfaces (Nov 23, batch 21): `draqen-api` PR 1 merged after two reviews; the Go interfaces in F00 2.2 were aligned to the code (staged `events.Unit` with `Seal`, epoch pair per transaction, leased and fenced idempotency claims, `NextSyncID(ctx, tx, n)`). No unit added or resized: 1,142 units, 1,369.5 session-days, critical path 22.0 days; 371 tables, 5,258 columns (+`idempotency_keys.claimed_until`, `generation`). Open: X5 (default 403), `authz.Plan` terms accessor (U10/U11), module path and Go 1.26 pin.
- Wave 1 batch 1 merged (Nov 23, batch 22): F00-U01, U02, U03, U04, U42 in `draqen-api` main `91544a1` after independent review and evidence-first fixes; docs synced (event count 825, error codes `key_minting_disabled` and `account_banned`, tenancy 16.2 additions). Units 1,144 (+F00-U72, U73), 1,370.5 session-days, critical path 22.0 days (16 units). Open, proposed and awaiting owner: M04 gate schema (F06 and conventions win), U03 per-event `Topics`. Batch 2 plan: `docs/build/WAVE1-BATCH2.md`.
- Wave 1 batch 2 merged (Nov 23, batch 24): F00-U05, U08, U25, U41, U56, U72, U73 and F27-I47 in `draqen-api` main `bdf8ce6` (about 64 review findings in 8 PRs, evidence-first fixes); docs synced; open owner items kept as proposals; follow-up units F00-U75 to U79 added (1,149 units, 1,373.5 session-days, critical path 22.0 days); batch 3 proposal in `build/WAVE1-BATCH3.md`.
- Wave 1 batch 3 merged (Nov 23, batch 25): F00-U06, U09, U10, U12, U22, U48, U75 in `draqen-api` main `903c6a5` (77 review findings in 7 PRs, 18 Blockers, evidence-first fixes); docs synced; open owner items kept as proposals; follow-up units F00-U80 to U84 added (1,154 units, 1,377.5 session-days, critical path 22.0 days); batch 4 proposal in `build/WAVE1-BATCH4.md`.
- Wave 1 batch 5 merged (Nov 24, batch 30): F00-U81, U76, perf lints, U62, U55, U19, U14, U77 in `draqen-api` main `bb3ce00` (about 130 review finding rows in 9 PRs, two rounds for five of them; U29 not merged: 43 failures on the new tables, per-table owner decisions needed after the roles migration); lints now fail closed; a Docker incident (unfiltered `docker rm`, 39 GB of leaked volumes) produced container rules; docs synced; open owner items kept as proposals; follow-up units F00-U96 to U99 added (1,174 units, 1,388.5 session-days, critical path 22.0 days); batch 6 proposed in `build/WAVE1-BATCH6.md` (roles migration U58 first, then U95, U13, U16, U63, U88, U79, U87)
- Wave 1 batch 4 merged (Nov 24, batch 29): F00-U80, U07, U17, U40, U18, U82, U11, U52 in `draqen-api` main `c7a3bb7` (95 review findings in 8 PRs, 38 Blockers, evidence-first fixes); docs synced; open owner items kept as proposals; follow-up units F00-U85 to U95 added (1,170 units, 1,385.0 session-days, critical path unchanged); batch 5 proposed in `build/WAVE1-BATCH5.md` (U81, U14, U19, U62, U29, U55, U76, U77)
- Round 3 triage B (Nov 22, batch 20): R3B-S1..S5, L1, L2, C1..C3, R1, A1, A2, I1, O1..O3 and AB-01..AB-16 with the recommended options (`review/round3/triage-b/`).
- Data model round 3, triage A (Nov 22, batch 19): all five decisions DEC-1 to DEC-5 and Q1 to Q10 with the recommended option (`review/round3/triage-a/`, `features/DECISIONS-ANSWERED.md` batch 19). Effects: +15 units (1,152 in total, 1,382.5 session-days, critical path unchanged at 22.0 days), no runtime role with BYPASSRLS, one lock order, retention classes S, M, L, launch, GA and later tags on every table of 01, 02 and 06, `06` split into `06b` to `06e`, F06 split into F06a and F06b, three trial-abuse tables cut until legal sign-off, DDL moved to `db/ddl/` and checked on PostgreSQL 16.
- API docs review round 2 (Nov 22, batch 18): every R2 item resolved with the recommended option (`review/api-docs-round2/`, `features/DECISIONS-ANSWERED.md` batch 18). Effects on the plan: +23 units (1,137 then, 1,368.0 session-days), slice tags with per-slice definitions of done and a CI rule in the work-unit tool, API v1.0.0 = F04 core + F19a + F19c + F28a + MCP read tools, one visibility rule with a fail-closed backstop (F04-U36) and an oracle suite (F00-U57), rotate is minting, MCP visibility ceiling, no rollups or hidden counts at launch, conventions page cut to cross-cutting rules.
- API docs review (Nov 20, batch 15): D-01..D-19 resolved with option (a) each; see `features/DECISIONS-ANSWERED.md` batch 15 and `review/api-docs/RESOLUTION.md`. Effects on the plan: +10 units (1,134 in total), contract tooling units F00-U56 and F28-U36..U40, client-id map unit F26-U52, F19-28..30 security units, `draqen-ops` binary split from `dq`, MCP off by default with read-only tools.

---

## 4. Data model overview

Six domain files under `data-model/`, plus conventions (`00`), interview patches (`96`), decisions register (`98`, 160 lines, 13 items still marked "ASK USER") and cross-domain rulings (`99`).

| File | Domain | Heading-counted tables (approx.) |
|---|---|---|
| `01-identity-access.md` | tenancy, users, realms, roles, groups, API keys, OAuth, shares, organisations | about 35 |
| `02-issues-core.md` | issues, comments, labels, files, worklogs, events, security levels, `team_issue_counts` | about 36 |
| `03-workflow-fields-config.md` | workflows, statuses, gates, custom fields, settings registry, config drafts/versions, i18n | about 37 |
| `04-planning-views-content.md` | projects, cycles, releases, saved views, dashboards, documents, KB | about 68 |
| `05-service-desk.md` | customers, SLA, calendars, email channel, CSAT | about 43 |
| `06-automation-integrations-platform.md` | rules, webhooks, integrations, notifications, audit, outbox, change_log, entitlements, usage, translation, embeddings, jobs | about 119 |

Table count is now generated: **371 tables** (`docs/db/EXTRACT-REPORT.md`), replacing the earlier 296 and about 338. Since Nov 22 (batch 19) the generated DDL is applied to an empty PostgreSQL 16 on every `db/build.sh` run (525 statements, 0 errors); table definitions are still not hand-run SQL, so column types stay approximate (R13).

**Generated catalogues** (`catalogs/MERGE-REPORT.md`, deterministic merge, 0 open conflicts, 0 validation errors):
| Item | Count |
|---|---|
| Permission atoms | 420 (417 static, 3 dynamic families); 54 added by addenda |
| Events | 782 (544 base, 238 added); 19 style warnings (verb tense) |
| Plan entitlement keys | 93 |
| `requires` edges | 143 |
| Event amendments and enum extensions | 87 |

**Conventions that shape everything** (`data-model/00-conventions.md`): UUIDv7 ids generated by the app; `text + CHECK` instead of PG enums; JSONB only for documented config blobs, custom field values, snapshots; monthly range partitions on `issue_events`, `audit_log`, `rule_runs`, `webhook_deliveries`, `notifications`, `doc_updates`; keyset pagination, no OFFSET; fractional-index `sort_key`; sizing assumption up to 10k users, 1M issues, 10M comments/events per workspace; every list filter needs a listed supporting index (the issues table has about 57 indexes after the S8 patch, index size 1.48x heap, **measured locally only**).

**The seven invariants that matter most** (my selection from `data-model/01` 4.1, `02` section 4, `99-reconciliation.md`):
1. **Tenant isolation**: RLS forced on every business table, composite tenant FKs, `app.set_context` per request; unset GUC returns zero rows. (`01` 4.1)
2. **Member-type ceiling**: customer/guest never hold internal-only atoms (trigger on allow rows) and `member_type` is immutable per membership. (`01` 4.1, ADR-008)
3. **Visibility is in the query**: a restricted issue (security level) is invisible with all its comments, attachments, worklogs, relations, subscribers and events; shares never bypass levels; parent rollups exclude hidden children. (`02` invariants 27-31, S1)
4. **Customer isolation**: customer predicate is appended to every issue, comment, search and count query and cannot be removed by API filters; precedence is hide-label > explicit share > `customer_shared` AND mode AND filter. (`02` 10, 18; `05` 7.2)
5. **Write-transaction contract**: gates and validators run in the write tx; automation after commit; every event row has a `sync_id` allocated last from `workspace_sync`; machine-caused events carry `chain_id` and `chain_depth + 1` (loop guard). (`02` 7, 24; `catalogs/events.md` 1.1, 1.4)
6. **Number and key integrity**: `(team_id, number)` unique and never reused, via `team_counters`; team keys never reused, retired keys redirect through `team_key_aliases`; at least one active Owner (constraint trigger). (`02` 1; `01` 4.1)
7. **Seats and plans**: every active human (internal, customer, guest) is a seat by default; placeholders and stubs never count; `workspace_plans` is the only plan source; a banned scope denies at the authz gate before any other check. (`01` 4.1.1, `99` R8-R9, F25)

**Tenancy and RLS approach in short.** Instance-level tables (plans, atoms, languages, licences, instance admins) have no `workspace_id` and are read-only to tenants. Everything else carries `workspace_id`. Roles in play: `draqen_app` (runtime, no DDL, NOBYPASSRLS), `draqen_migrator` (owner), `draqen_auth` (pre-tenant lookups), `draqen_reporting` (BI schema). Restrictive RLS member-type guards are a second layer for internal data (D-issues-3).

---

## 5. Security model summary

Layers, in order (`diagrams/A06-security-layers.md`): token (JWT via JWKS, API key hash, OAuth, view-as, render tokens) -> realm (provider allowed per member type, 2FA claim, SSO required, IP allow-list incl. tokens by default, session age) -> membership (JIT, invitations, domain-join rules) -> account-state gate (ban) -> authz and entitlement (deny wins; `entitlement_required` 402) -> RLS -> SQL visibility predicate -> field and comment projection -> audit.

Other controls: envelope-encrypted integration credentials with rotation; SSRF-safe outbound HTTP (`safehttp`); signed webhooks; rich-text node whitelist (no raw HTML); view-as is read-only and intersects the data scope; elevations are time-boxed; audit log with per-workspace hash chain and hourly anchors to S3 Object Lock; separate instance super admin realm; break-glass recovery off by default; per-function least-privilege IAM, permission boundary, three KMS keys in prod; WAF in prod.

**Leakage tests** (`testing-strategy.md`; stated as release blockers, never skipped):
- RLS: raw `SELECT` on every `workspace_id` table under workspace A returns only A; insert with B's id fails; unset GUC returns zero rows; `FORCE ROW LEVEL SECURITY` asserted from `pg_class`.
- Differential search test: a restricted issue with a unique token must not change any non-member response (ranking, snippet, counts, suggestions).
- Pagination oracle: walk with page sizes 1, 7, 50, 250; union equals oracle; `total_count` equals visible count only; hidden counts appear only on dashboard/export endpoints behind a setting.
- Sync tombstones: after revocation, a raw IndexedDB dump contains no trace of the entity id or title.
- Customer matrix for all customer visibility branches; timing-leak test advisory in PR, blocking nightly (D-test-4).
- Fuzzing of filter AST, `order_by`, `custom_fields.<key>`, `fields=`, `include=`; ZAP nightly; external pen test before launch, then yearly (D-test-10).

**Known limits stated by the docs**: Shadow DOM is encapsulation, not a security boundary (ADR-003); automation detection on banned accounts is best-effort; the "AI sees a flag" payload is advisory; trial-abuse matching must use hashed identifiers.

---

## 6. Feature map (F00-F30, plus S1; F30 archive tiering added Nov 20, 18 units, after the first release since Nov 22 and not counted)

Units and session-days from `19-build-order.md` section 2 (re-generated Nov 22 after the UI round 2 decisions: **1,142 units, 1,369.5 session-days (batch 20: slice tags move 16 units out of the count)** (batch 19 added 15 units, +14.5 days: F00-U58..U71 and F06-41; batch 18 added 23 units, +14.5 days: F04 slice splits and backstop, F19 slice splits, F28 slice splits, F00-U57 oracle suite; F30 archive tiering, 18 units, 23.0 days, and F21-U35, U36 are after the first release and not counted; F21 is 34 units, 45.0 days; includes 8 strict-data-rules units F17-U42..U45, F26-U48..U51, 11.0 days); S/M/L = 0.5/1/2 days). "Needs" lists the main hard dependencies named in the F-docs; every unit also depends on `F00:U00`.

| ID | One line | Units | Days | Main needs |
|---|---|---|---|---|
| F00 | Go platform kit: frozen interfaces, clock/ids/sqlb, authz engine, visibility composer, outbox, `sync_id`, config engine, `dq` CLI, Floci e2e | 50 | 59.5 | none (root) |
| F01 | Auth realms, sessions, JWT/OIDC/SAML/local/magic link, deploy-time superadmin | 36 | 40.0 | F00 |
| F02 | Members, roles, groups, access requests, elevations, view-as, seats | 47 | 64.0 | F00, F01 |
| F03 | Workspace, teams, blueprints, settings framework, draft/publish, plan and usage view | 35 | 43.5 | F00, F02 |
| F04 | Issues core: write model, create flow, keys, events writer, bulk writer | 35 | 39.5 | F00, F03, F06 |
| F05 | Issue detail: rich text, comments, attachments, checklist, worklogs, relations, history | 30 | 36.0 | F04 |
| F06 | Workflows, statuses, gates, custom fields, field configs | 32 | 44.5 | F00, F03 |
| F07 | Filter AST, query language, search (FTS prefix), saved views, command menu | 31 | 37.5 | F04, F26 |
| F08 | Team issues page: list, board, table, timeline, graph layouts | 30 | 43.5 | F07, F26 |
| F09 | Triage, My issues, Home, favorites, recents | 26 | 31.0 | F04, F07 |
| F10 | Projects and roadmap | 33 | 34.5 | F04, F14 |
| F11 | Cycles, releases, versions, schedulers | 31 | 33.0 | F04, F10 |
| F12 | Documents: single-editor lock (default), optional Yjs collab, versions, comments | 42 | 51.5 | F05, F26, spike S2 |
| F13 | Knowledge base, public site, review flow | 30 | 36.5 | F07, F12 |
| F14 | Customers, contacts, tiers, health, merge, CRM connectors (Salesforce, HubSpot) | 43 | 58.5 | F02, F04 |
| F15 | SLA policies, calendars, clock engine | 32 | 34.5 | F04, F14 |
| F16 | Support desk workspace and two-way email channel | 32 | 40.0 | F14, F15, F05 |
| F17 | Notifications, inbox, `/v1/sync` bootstrap and delta, hybrid realtime | 33 | 33.5 | F00, F04, F26 |
| F18 | Rules engine, rule builder, loop guard, quota metering | 29 | 31.5 | F04, F17 |
| F19 | Webhooks, API keys, OAuth apps, rate limits, OpenAPI | 30 | 33.5 | F00, F02 |
| F20 | Integrations framework: GitHub/GitLab/Bitbucket, Slack, Teams, vault | 37 | 47.0 | F18, F04 |
| F21 | Import (Linear, Jira, CSV, GitHub), two-way sync, export | 34 | 45.0 | F04, F05 |
| F22 | Audit log and hash chain, retention, issue security levels (S1) | 37 | 43.0 | F02, F04 |
| F23 | Dashboards, analytics, snapshots renderer (off by default) | 29 | 42.0 | F07, F26 |
| F24 | Translation and protected glossary | 30 | 27.5 | F05, F25 |
| F25 | Billing, plans, entitlements, usage, licence, ban, instance admin console | 55 | 68.0 | F02, F03 |
| F26 | UI shell, `<draqen-app>`, design system kit, local-first sync engine | 48 | 56.0 | F17 contracts, F27 repo |
| F27 | CDK stacks, CI/CD, DR, observability, cost switches | 72 | 83.0 | F00 |
| F28 | SDKs (JS, Python, Go), CLI, MCP server, explorer, mock server | 40 | 48.5 | F19, F27 |
| F29 | Code reviews: PR mirror, diff viewer, threads, merge, AI guide | 41 | 61.5 | F20, F26, F05 |
| F30 | Archive tiering (after first release, draft, not counted): cold storage for issues closed over a year, stubs, restore-on-read, erasure, metering, stub search by title, key and source ids | 0 counted (18 deferred) | 0 (23.0 deferred) | F04, F17, F22, F25, F27 |
| S1 | Issue security levels (spec lives in `features/S1-issue-security-levels.md`, built under F22) | in F22 | in F22 | F02, F04 |

**Totals:** 1,144 units; 223 S, 587 M, 334 L; 0 file-ownership conflicts; 0 cycles; 0 unresolved unit references (soft edges: `19-build-order.md` section 9). Largest features by days: F27 83.0, F25 68.0, F02 64.0, F29 61.5, F00 59.5.

**Known gaps in cross-feature interfaces.** `features/INTEGRATION-REPORT.md` lists 15 mismatches; units B1-B11 were proposed there. Whether each was folded into the F-docs is not confirmed in this summary **(unverified)**; `build.py` reports 0 unresolved references, which suggests most were. The report's Task C (realtime) is superseded by the owner's hybrid decision of Nov 17.

---

## 7. Delivery plan

**Waves** (`19-build-order.md` section 10, `18-parallel-build-plan.md`, `spikes/README.md`):
1. **Wave 0 (days 0-6): spikes S1-S8** plus `F00:U00` (freeze interfaces). Eight spikes, 24 session-days total, wall clock about 6-7 days with 3-4 sessions.
2. **Wave 1** (after `F00:U00` merges): 81 units ready at once (day-one width): platform kit, plus every feature's migrations, contract and fixture roots.
3. **Wave 2**: identity, members, workspace, issues core (F01-F04, F06). They unlock everything; they get review capacity first.
4. **Wave 3**: domain streams F05-F18 in parallel; UI on mocks as soon as each feature's contract and fixtures land.
5. **Wave 4**: integration-heavy (F19-F23, F25, F28), then hardening (E2E, perf, security, pen test).

**Critical path (Nov 20: 22.0 session-days, 16 units; was 22.5 before the UI decisions, when it ended in the F26 realtime units):** `F00:U00` -> F20 contract, vault, inbound edge, GitHub adapter, repo links -> F29 migrations, mode resolver, PR mirror sync, PR detail, file diff streaming, `CodeDiffView`, PR page, threads/merge, E2E/perf/a11y, docs. Note the critical path is dominated by F29 (code review), the newest and least verified feature (R4).

**Parallelism (lower bounds, zero merge latency):**
| Sessions | Working days | Calendar | Utilisation |
|---|---|---|---|
| 5 | 272.0 | 54 weeks | 100% |
| 10 | 136.5 | 27 weeks | 99% |
| 20 | 69.0 | 14 weeks | 98% |
| 40 | 35.0 | 7 weeks | 97% |
| 80 | 22.0 | 4.4 weeks | 77% |
The doc itself says to add 20-40% for review, conflicts and rework. Maximum useful width is 196 units (level 3); depth is 16 levels. Review capacity is not modelled; at 40+ sessions the merge queue is the bottleneck (`19-build-order.md` section 11). Level sizes: 1, 82, 151, 196, 180, 133, 95, 77, 57, 35, 19, 11, 3, 2, 1, 1 (levels 0-15).

**Repo layout** (`repo-layout.md`): `draqen/draqen-api` (Go: `cmd/{server,lambda,worker,scheduler,dq}`, `internal/<module>/` with `doc.go`, `ports.go`, one handler per file, `internal/platform/*`, `internal/gen/`, `contract/<module>.yaml`, `db/migrations/<module>/`, `deploy/{cdk,compose}`); `draqen/draqen-ui` (React 19, `src/platform/*` for store, sync, router, keymap, i18n; `src/features/*`; `e2e/`); `draqen/docs`; `draqen/draqen-mock-ui` (clickable mock, 91 routes); `draqen/spikes-code/` (throwaway). Git status shows `draqen-api`, `draqen-ui`, `draqen-mock-ui`, `spikes-work` and `docs` as untracked in the parent repo, so nothing is committed yet **(from `git status`, Nov 19)**.

**Testing and CI** (`testing-strategy.md`, `ci-cd.md`): pyramid 60/15/15/5/5 (unit/contract/integration/E2E/non-functional); real Postgres via testcontainers with a non-superuser role; AWS pieces on Floci; Playwright in Chromium plus WebKit and Firefox nightly; every `RULE-n` in an F-doc maps to a named test; merge train; canary 10%/5 min in prod; environment budgets dev USD 30, staging 60, prod 150 (D-ci-6; F27 uses 20/30/150, an inconsistency, R14).

---

## 8. Spike results

Eight Wave 0 spikes (`spikes/README.md`, reports in `spikes/reports/`). Local-only verdicts need a real-AWS or real-browser confirmation.

| # | Spike | Verdict | Key facts | Pending |
|---|---|---|---|---|
| S1 | Floci as CI backbone | **GO-WITH-FALLBACK** | Scoreboard 9 pass / 8 partial / 1 not tested of 18; stack up in about 51 s; strict 80% rule NOT met; adopted with tuned config (authorizer cache, streaming abort, SES inbound, RDS Proxy, CodeDeploy canary not emulated, covered by nightly real-AWS smoke) | Owner to confirm override (D-ci-15); first 20 CI runs re-evaluate |
| S2 | Collab transport (Yjs) | **GO (optional collab)** | V1 API Gateway WebSocket + Lambda + Postgres viable on protocol and cost; V2 container for latency-critical rooms | S-1, S-2, S-5, S-6 and P4 margin need real AWS (Saturday sandbox) |
| S2b | Lock default + polling | **GO** | 45 scripted and browser checks pass; polling at 1,000 clients and 5 s uses about 9% of one core locally; three conditions applied in F12 12.15 | Real-AWS polling cost and latency; Chrome background-tab throttling of the heartbeat worker |
| S3 | TipTap in Shadow DOM | **GO, open shadow root** | 13/13 P0 cases in Chromium, Firefox, WebKit; closed root fails Safari; editor chunk 143.4 KB gz (+14.3 tables) lazy-loaded | none |
| S4 | Go Lambda cold start and DB modes | **PENDING** (Saturday sandbox) | Thresholds: cold p50 < 150, p95 < 300, p99 < 500 ms; zero connection errors at burst 500 | Whole spike; blocks default `dbAccess`, pool settings, provisioned-concurrency decision |
| S5 | First-load bundle 180 KB | **PASS (<= 160 target)** | Skeleton 107.8 KB gz (92.6 KB brotli); allocation re-based (React 66, RTK+router 14, sync shell 10, shell 18, kit 35, slack 27 = 170) | Real features will add weight; mock UI measured 169.7 KB gz |
| S6 | Hybrid push over WebSocket | **PENDING** (Saturday sandbox) | Default deployments ship push off, so not on the critical path | Whole spike; blocks `pushTransport` default and F17 push units |
| S7 | Sync engine prototype | **GO with one design change** | Segment-layout IDB persistence; 50k default feasible, 100k feasible; CI budgets 50k < 10 ms, 100k < 30 ms | Firefox, WebKit, real device, Chrome trace remain acceptance gates |
| S8 | Visibility + RLS at 1M issues | **GO-WITH-CHANGES** (applied) | 3 new indexes, customer predicate as UNION, exact `team_issue_counts`, FTS prefix for title search; counter-row `sync_id` decided | Neon parity run (H14), `list_my_assigned` for admins, cold-cache RDS numbers, `count(DISTINCT)` over UNION |

**Wave 0 gate status.** Gate passes when every required spike is GO or GO-WITH-FALLBACK. S4 and S6 are PENDING, so the gate is not yet formally passed. The sandbox plan (`spikes/README.md` last section) is a proposal only: no AWS resource, IAM role, budget, or Neon project exists yet; hard cap USD 80, expected USD 30-35 **(unverified)**; its IAM JSON must be validated with IAM Access Analyzer before use.

**UI library spikes SL1-SL3 (run Nov 20, N11):** SL1 drag and drop NO-GO, keep the own pointer-events engine; SL2 charts GO-with-fallback (`d3-shape` + `d3-array` + own scales, 12.2 KB gz; own primitives are the fallback), graph layout libraries NO-GO (own layered layout); SL3 diff engine GO (jsdiff with `maxEditLength` guard) and own viewer (no library fits 15 KB). No unit size changed; totals then were 1,116 units, 1,359.0 session-days, critical path 22.0 days (16 units), 0 file-ownership conflicts (now 1,134 units, 1,378.0 session-days, same critical path). N23 resolved: keep partial local-first (C). **SL3b (Shiki cold start) run Nov 20: GO, conditional**: Shiki with `createJavaScriptRegexEngine({target:'ES2018'})` (WebKit cold TS 1,484 to 115 ms), idle warm-up, plain text first; precompiled grammars rejected; F29 keeps Shiki. SL2 graph layout NO-GO (own layered layout with cycle handling). JSON diff `keyOrder: 'ignore'` default (`'respect'` option). Final colour-blind-safe chart palette `#6D86CD #E1760F #2AA775 #BA2B57 #266D8B #8525F2 #D31B0C #8A9099` (design-system 2.4, min simulated dE 12.2). Follow-ups (proposals, not decisions): incremental chart update; owner device checks pending; the SL2 "newer chart options" research is UNVERIFIED (search failed HTTP 402).

Patch history (what changed in the docs after the spikes): `spikes/PATCH-LOG.md`. It quotes 1,028 units; the current generated total is 1,137 (1,114 before the Nov 22 batch 18; 1,134 before the Nov 22 batch 17 moved F30 and F21-U35, U36 out of the first-release table; was 1,116 at the SL pass) (1,103 before the Nov 20 UI decisions deferred 7 push and PWA units, 1,096 after them, +15 for F30 on Nov 20 batch 13, +5 for the D-F30-3 stub-search decision). Use 1,137 (1,134 via 1,124: +8 on Nov 20 batch 14 addendum 2: strict data rules F17-U42..U45 and F26-U48..U51, 11.0 days, not on the critical path). The batch 14 actor-column scheme and the customer cache 5,000 issues changed no unit count.

---

## 9. Cost picture

All figures are from F27 (`features/F27-infra-deploy-observability.md` sections 6.7a, 6.12, 15) and are **unverified**: list prices from memory, assumptions about usage (200 named users, about 120 active per day, 4 h/day, 22 days), no measurement yet. S4/S6/S2b real-AWS runs are meant to replace them.

**Standing (idle) costs, our prod, `minimal` profile, both WebSocket flags off:** about **USD 93/month**. Biggest lines: RDS `t4g.small` plus 50 GB about USD 30; WAF about 16 (at 200 users); NAT instance plus public IPv4 about 8; three KMS keys 4; Lambda 7.5; API Gateway HTTP 11; CloudWatch 5. With push and collab both on: about USD 97.

**Per-environment estimate (F27 section 15):**
| Environment / variant | USD per month |
|---|---|
| Prod, shipped defaults (push off, collab off) | about 93 |
| Prod, our config (push on via WebSocket) | about 97 |
| Staging (Neon free, no VPC, no WAF) | about 5 |
| Dev | about 1 |
| All environments, no DR region | about 103 (about USD 0.52 per user) |
| Prod standard DR (`secondaryRegions: [us-east-1]`, manual) | about 112 (+15) |
| Warm replica, manual failover | about 153 (+56) |
| Automatic failover | about 160 (+63) |
| Observability `standard` / `full` | about 111 / 127 |
| Multi-AZ RDS (`backupProfile: ha`) | about 135 |
| RDS Proxy | +22 |
| Container collab path (ALB + Fargate) | about +51 only if enabled |

**Polling vs push (6.7a):** poll 5 s costs about USD 7.7/month at 200 users and about 386 at 10k users; poll 1 s is about 37 and 1,880; hybrid over WebSocket about 9 and 444; push over SSE on Lambda about 210 at 200 users (not recommended). Doubling the poll interval halves the cost. Instance floor `realtime.min_poll_interval_s=2` is proposed so shared hosted tenants cannot choose 1 s.

**Lock-mode polling (S2b):** at 1,000 clients and 5 s, 200 req/s, about USD 0.90 per hour on the HTTP API (REST API is 3x). Request rates measured locally; prices unverified. Estimated WAL for drafts: 1.6 GB/hour for 100 editors at 100 KB drafts before delta compression (target about 210 MB/hour, not measured).

**Collab:** V1 break-even against V2 container about 1,500 editor-hours per month **(unverified)**; spike cost threshold was <= USD 0.10 per editor-hour.

**Not costed anywhere I could find:** Bedrock/LLM usage for translation and AI features; Stripe fees; Neon paid plan for prod; Textract/virus scanning; support and on-call cost; the cost of running 40 parallel AI sessions during the build.

---

## 10. Known risks and open questions

Pulled from `REVIEW-PACK.md` section 3, `features/DECISIONS-ANSWERED.md` caveats, `spikes/PATCH-LOG.md` "not applied" lists, `data-model/98-decisions-register.md`, and my own reading.

| # | Risk or question | Evidence |
|---|---|---|
| R1 | **Rule-quota math.** Every evaluation of a matching enabled rule counts (D-auto-1 / D-F18-1 resolved as "yes, every evaluation"), but the decision register still lists D-auto-1 as "ASK USER" with a different default (matched executions only). Free is 100 evaluations per month, Pro 5,000, Plus 50,000, Enterprise 500,000. One busy workspace can exhaust Free in minutes; each fire of a scheduled rule counts (D-F18-2). Exceeding the limit pauses the rule (`limit_throttled`), no overage billing | `16-editions-and-plans.md` rule limits; `features/F18-rules-engine.md` RULE-12/13; `REVIEW-PACK.md` |
| R2 | **Ban and export block legality.** Ban (no read-only, no export, no egress) is specified for hosted deployments; for customer-hosted installs a technical ban cannot be enforced and blocking personal-data export can conflict with GDPR access/portability. Bot detection is best-effort; trial-abuse matching needs hashed identifiers and retention limits. The doc says legal review before shipping the text; none done | `features/DECISIONS-ANSWERED.md` batch 2 caveats; F25 |
| R3 | **Provider API mappings for code reviews** (GitHub, GitLab, Bitbucket reviews, threads, merge, checks) are from memory and unverified | `REVIEW-PACK.md` section 3; F29 |
| R4 | **Critical path runs through F29**, the newest feature (status "draft", P1/P2, 40 units, 61 days). No other feature depends on F29 ("Blocks: nothing"), yet it sets the lower bound. Reordering or cutting it would shorten the critical path | `19-build-order.md` section 5; F29 header |
| R5 | **Serverless pitfalls not yet measured:** Lambda cold start, DB connections (reserved concurrency 40, `max_connections` about 225 is unverified), RDS Proxy pinning with RLS GUCs (`app.set_context`), authorizer cache semantics (not emulated by Floci), API Gateway 29 s limit and 6 MB payload, WebSocket connect storms. S4 and S6 are pending | `spikes/README.md`; F27 10.3 |
| R6 | **`sync_id` counter row is a per-workspace write hotspot.** Mitigations decided (allocate last, one per chunk, alarm, escape hatch to sequence plus visibility horizon, not built). Measured only on a laptop | `catalogs/events.md` 1.4; S8 report |
| R7 | **Local-first scope.** The sync engine plus a local query engine over filter AST that must match the server SQL compiler is a large correctness surface (differential tests planned). Firefox, WebKit, real-device numbers missing. Memory at 50k-100k issues may not fit low-end devices | ADR-012; S7 report; `testing-strategy.md` section 13 |
| R8 | **Collab and editor:** the pending real-AWS confirmations (S2, S2b); heartbeat in a worker under background-tab throttling not yet manually checked; known globals/listener waiver for TipTap in Shadow DOM | S2/S2b/S3 reports; F12 12.15 |
| R9 | **Cross-company mode** (organisation grants, L1c) is a new visibility branch added late (D-F10-3); not transitive; Enterprise-only and default off; security review needed | `data-model/01` 4.4; A06 section 6 |
| R10 | **Floci adoption override** is "proposed, owner to confirm" (D-ci-15). The decision register file `98` is the integrator's, and PATCH-LOG item 14 says the override is not yet recorded there | `ci-cd.md` section 17; PATCH-LOG |
| R11 | **Open "ASK USER" items** still in the decisions register (13 rows), e.g. D-auto-9 secret storage (envelope vs other), D-auto-13 unspecified plan numbers (custom fields, webhooks count, translation chars, AI tokens, storage), D-plan-5 documents shared with customers, D-plan-6 KB audiences, D-wfc-2 `user_prefs` scope. Some may already be answered in `DECISIONS-ANSWERED.md` without the register being updated | `data-model/98-decisions-register.md` |
| R12 | **ADR statuses are stale.** (Stage 1 review annotation, Dec 4 2026: this row is itself stale. Per the ADR files today: ADR-001, 002, 003, 008, 010, 011, 012 Accepted, 007 Accepted (JSON canonical, converters Proposed); ADR-004, 005, 006, 009, 013, 014, 015 still Proposed, each with a status note; see `review/stage1/DECISION-REGISTER.md` section 2.15.) Original text: ADR-001, 003, 004, 005, 006, 008, 009 still say "Proposed" although later docs treat them as decided; 002, 010, 011 "Accepted"; 007 "Accepted (JSON canonical)"; 012 "Accepted by direction" with proposal defaults | `adr/*.md` headers |
| R13 | **Counts are not reconciled:** table count (296 vs about 338), PATCH-LOG unit count (1,028 vs 1,044), D-ci-6 budgets vs F27 budgets (dev 30/20, staging 60/30, prod 150/150). No generated report counts tables | see sections 4, 8, 7 |
| R14 | **Unit sizing is optimistic.** S/M/L = 0.5/1/2 days for all docs, but F06 defines L as 3-4 days; recomputing with L = 3.5 is suggested by the report itself. The calendar tables assume zero merge latency. 1,273 session-days of AI work needs human review; review capacity is not modelled | `19-build-order.md` section 11 |
| R15 | **Mock UI**: about 880 hard-coded English strings remain; some admin pages keep data in memory only; mock first-load already 169.7 KB gz (budget 180) before real features | `REVIEW-PACK.md`; `../draqen-mock-ui/REVIEW.md` |
| R16 | **Data residency and multi-region:** our prod is multi-region with RDS cross-region replica, pilot-light, RPO 5 min / RTO 4 h; the failover state machine with fencing is spec only, drilled nowhere. Aurora Global is "reserved, not built" | F27 section 11, ADR-011 section 9 |
| R17 | **Customer-hosted licence enforcement:** self-hosted with no licence gets a 30-day Enterprise trial then Free; a determined customer controls the server, so the licence gates updates and features only | DECISIONS-ANSWERED batch 2; F25 |
| R18 | **Integration interface gaps** may remain (INTEGRATION-REPORT B1-B11 proposals): confirm each exists as a unit | `features/INTEGRATION-REPORT.md` |
| R19 | **Pen test timing:** external pen test is "before launch"; with launch-everything policy there is no earlier checkpoint for the visibility and RLS design except spike S8 and the internal leakage suite | D-test-10 |
| R20 | **Linear/Jira parity not benchmarked line by line in this summary.** Competitor and parity docs exist (`06-competitor-analysis.md`, `07-linear-deep-dive.md`, `02-feature-catalog.md`) but I did not diff them against F00-F29 | not checked |

**Questions the owner has not answered (from the docs):** price points (D-F25-1, set later in data); legal review of ban text; which sandbox AWS account and budget alias for Saturday; Neon paid plan for the S4/S8 parity run; whether to keep "launch only when everything is finished" given the scope.

---

## 11. Reading list (12 files, in order)

1. `REVIEW-PACK.md`: what the owner asked reviewers to check and the known weak spots.
2. `00-vision.md` and `04-phases.md`: goals, non-goals (partly stale), launch policy.
3. `features/DECISIONS-ANSWERED.md`: every product-owner answer with the caveats written next to ban and export.
4. `adr/011-serverless-architecture.md`: deployment shape, DB modes, Floci, regions, DR.
5. `adr/008-authorization.md` and `diagrams/A06-security-layers.md`: authorization layers and the full visibility predicate.
6. `data-model/00-conventions.md` and `data-model/02-issues-core.md` (sections 3.28, 4, 6.2): conventions, invariants, security-level and customer predicates.
7. `data-model/99-reconciliation.md`: binding cross-domain rulings that override the domain files.
8. `adr/012-ui-sync-engine.md` and `features/F26-ui-shell-sync-engine.md` (section 8): local-first engine, budgets, amendments.
9. `features/F27-infra-deploy-observability.md` sections 6.7a, 6.11, 6.12, 15: feature gating and the full cost model.
10. `19-build-order.md` (sections 2, 5, 6, 10, 11): units, critical path, calendar, risks.
11. `spikes/README.md` and `spikes/PATCH-LOG.md`: gate status, sandbox plan, what spike reports changed.
12. `testing-strategy.md` (leakage, RLS, sync tombstones, section 13) and `features/F25-billing-plans-instance-admin.md` (ban state machine, entitlement resolver): the evidence plan for security and the commercial layer.

Extras if time: `16-editions-and-plans.md`, `features/F12-documents-collab-editing.md` (top block and section 12), `features/F29-code-reviews.md` section 1, `ci-cd.md` sections 17-18, `catalogs/MERGE-REPORT.md`.

---

## 12. Questions we want reviewers to attack

**A. Security and leakage paths**
1. Find a path where restricted (security-level) or internal data reaches a customer, guest, or another workspace: search ranking and snippets, counts, board column totals, sync bootstrap and delta, webhooks, exports, embeddings and AI context, notification text, SLA and dashboard rollups, KB public site, share links, view-as, translation cache.
2. Does the UNION-shaped customer predicate (S8) plus restrictive RLS guards stay correct for every combination of share, hide label, `customer_shared`, mode `org`/`own`, and security level? Where could a missing predicate on a new table go unnoticed (is there an automated check that every table with `workspace_id` has RLS and every list query goes through the composer)?
3. RLS and connection poolers: `app.set_context` per request with RDS Proxy or Neon pgbouncer: any session-state leakage between tenants? What about `SET LOCAL` vs session GUCs in transaction pooling?
4. Token handling in embedded mode (token provider, view-as, render tokens, OAuth, API keys intersected with owner permission): confused-deputy and replay risks; SSRF in outbound integrations, webhooks and import adapters; XSS through rich text, KB public pages and email HTML.
5. Ban lock: can a banned scope still egress data through webhooks, scheduled exports, integrations, SLA emails, rule actions, or cached sync data on the client?

**B. Serverless pitfalls**
6. One `api` Lambda with reserved concurrency 40 and 1-2 connections per instance: what breaks under burst, deploy canary, migration lock, long import jobs, or the authorizer cache not matching revocation?
7. Is the outbox-to-SQS relay safe on Lambda (who polls the outbox, ordering, duplicate delivery, backlog after outage)? Is the scheduler design (class W jobs with local-hour hashing) robust to DST and partial failure?
8. Cost traps: polling cost at scale, WAF request cost, NAT, logs; are the "default-off" switches enough to keep idle cost near the quoted figure?

**C. Data model risks**
9. 300+ tables, about 57 indexes on `issues`: write amplification, bulk-update time, index budget 1.48x; partitioning and retention of high-volume tables; `sync_id` hotspot; `team_issue_counts` trigger correctness under concurrency.
10. JSONB use (custom fields, config blobs), `text + CHECK` enums, fractional-index sort keys: migration and performance risks; naming drift between domain files and addenda; events (782) and atoms (420) as generated code: what happens when a catalogue changes after launch?

**D. Over-scoping and sequencing**
11. Given "launch only when everything is finished", which features should be cut or deferred (F29 full/AI levels, F23 renderer, two-way sync, CRM connectors, cross-company mode, collab, translation providers, native SAML broker)? What is the smallest slice that still replaces Linear for the company's own team?
12. Does the critical path and the Wave 1 fan-out (81 units after `F00:U00`) hold if `F00:U00` interfaces change? Is a single frozen-interfaces unit realistic for a 35-unit kit?
13. Are 1,137 units realistic for AI sessions given review capacity, merge conflicts, and the 20-40% rework allowance? Which units are hidden-coupling hotspots (F04-U31 `issues.port.*`, F26/F17 contracts)?
14. Should S4 and S6 gate Wave 1, or can `F00` start before them? Are the spike thresholds sensible?

**E. Missing requirements versus Linear and Jira**
15. Compare against Linear (cycles, triage, projects, initiatives, views, insights, SLAs, releases, diffs, agents, integrations) and Jira (workflow schemes, issue security, permission schemes, boards/filters/JQL, components/versions, service management queues and approvals, automation, marketplace). Which table-stakes behaviours are missing, mis-scoped, or only in the "Not scheduled" list (initiatives, calendar layout, test management, approvals are Phase 3, formula and cascading fields)?
16. Jira parity gaps likely: JQL equivalent coverage (F07 query language), bulk operations, workflow validators and post-functions vs gates and rules, notification schemes, issue-level permission schemes vs roles plus security levels, SSO/SCIM maturity (SCIM is listed Phase 3).
17. Accessibility, mobile (native apps are non-goals), offline write durability when IndexedDB quota fails, i18n coverage at launch (en regional, es, es-MX, fr, fr-CA).

**F. Commercial and legal**
18. Seat counting that includes customers and guests; no credit for removed seats; 100-evaluation Free rule quota; archived issues counting toward the Free 250-issue limit (differs from Linear): are these commercially defensible?
19. GDPR: ban blocking export, retention and purge, translation providers receiving customer text, audit hash chain vs erasure, trial-abuse fingerprinting.

Please report findings as `review-findings.md` with columns: ID, severity (blocker/major/minor/nit), area, finding, evidence (file and section), recommendation, decision needed from owner (yes/no plus 2-3 options), per `REVIEW-PACK.md` section 2.
