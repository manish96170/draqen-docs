# Discovery questions log

Purpose: collect every product decision before coding. Each round: questions asked, answers, resulting doc changes. Status: OPEN / ANSWERED.
Rounds are ordered by dependency: R1 product scope and users, R2 workspace/admin, R3 issues, R4 workflow/fields, R5 views/boards/search, R6 planning, R7 customers/portal, R8 notifications/integrations, R9 automation/AI, R10 reporting, R11 UI design system, R12 ops/non-functional, R13 migration/cutover.
After each round, a page-level doc is written in `ui/` and a data/API addendum in the feature doc.

## Round 1: Product scope and users (PARTIAL: R1.1-R1.4 answered)
| Q | Answer | Consequence |
|---|---|---|
| R1.1 users | Engineers, QA, support, PMs, ops/management, external customers | Needs roles for all six; QA implies test/UAT workflows; ops implies dashboards early |
| R1.2 main use | Dev tracker + service desk + both linked | Core model must serve both: issue types, customers, SLAs, internal/external comments are core, not add-ons |
| R1.3 portal | Same app, limited by permissions (no separate portal) | One UI with permission-driven hiding; need a "customer mode" layout (simplified nav) driven by role, not a second codebase. Security rests on API enforcement (ADR-008) |
| R1.4 scale | Up to ~10k users, 1M issues per workspace | Postgres is fine; need proper indexes, keyset pagination, search via tsvector/trigram (consider OpenSearch only past this); partition events; plan load tests at 1M issues |
Open follow-ups: see R1.5+ below.

### R1.5-R1.8 answers
| Q | Answer | Consequence |
|---|---|---|
| R1.5 service desk | SLAs with timers, business-hours calendars, two-way email-to-ticket, canned responses, CSAT, knowledge base. **CSAT is off by default; can be enabled per workspace or per team.** Anonymous web forms not requested | New features G4 (SLA), G7 calendars, G8 email channel, G9 canned responses, G10 CSAT (setting at workspace and team level, team overrides), G11 knowledge base (Phase 3). Settings need a **scope-inheritance pattern** (workspace default, team override) used everywhere |
| R1.6 QA | Bug templates, affects/fix versions, environment fields. No test-case management, no UAT approvals (UAT can be a status) | Releases/versions table pulled to Phase 2 with issue fields `affects_versions[]`, `fix_versions[]`; environment = custom field type; templates per issue type |
| R1.7 tenancy | **Deployment mode flag**: default = one workspace per company (isolated, customers inside it). Setting `cross_company_workspaces` (off by default) enables a shared workspace with several companies | Data model already has `customers`/orgs; add instance setting `multi_company_mode` and `organizations` concept shared across workspaces when enabled. Auth realms and RLS must work in both modes |
| R1.8 migration | Nothing migrated now. Later, onboarding companies needs Jira and Linear importers as a product feature | J5/J8 become self-service importer wizard (Phase 2), not a day-one need. Phase 1 no longer blocked by import |

## Round 2: Shell, navigation, theming, devices (R2.1-R2.4 answered)
| Q | Answer | Consequence |
|---|---|---|
| R2.1 nav | Fast, keyboard-first, simple; hybrid acceptable | Left sidebar (Linear-like) as primary + contextual tabs inside a team/project page. Everything reachable by Cmd+K. Max two nesting levels visible |
| R2.2 size | Both fill-area and full-screen, user toggles | `<draqen-app mode="embedded|fullscreen">`, toggle button + shortcut; fullscreen uses the Fullscreen API or fixed overlay inside shadow root; host receives `draqen:mode` event |
| R2.3 theme | Light+dark, follow host theme, per-workspace branding, custom themes; all configurable | Design tokens as CSS variables (`--dq-*`); theme = JSON of tokens; sources: built-in, host-provided, workspace branding, user custom. Precedence: user > workspace > host > default. Contrast checker in admin |
| R2.4 devices | Desktop, tablet, phone web, PWA | Responsive breakpoints from day one; touch targets; PWA only works in standalone mode (not inside host); offline = read cache + queued writes, Phase 2 |
| Perf principle | "Skip whatever is slow; speed is the product" | Performance budget doc needed (13a below): interaction under 100 ms, list render virtualised, optimistic updates, no spinners for cached data, initial module under a size budget, lazy chunks |

## Round 3: Issue basics (R3.1-R3.5 answered)
| Q | Answer | Consequence |
|---|---|---|
| R3.1 key | Team key + number | As modelled (`team_counters`) |
| R3.2 default fields | Core (status, priority, assignee, reporter, labels), planning links (project, milestone, cycle, parent, components), text fields (title, description, acceptance criteria, resolution notes, resolution), **multi-assignee**. Dates/effort and versions/env not default-on (available as optional fields admin can enable) | `issue_assignees(issue_id, user_id, is_primary)` table; `issues.assignee_id` stays as the primary (denormalised). Field configs ship with dates/effort/versions/env `visible=false` in default blueprint |
| R3.3 priority | Linear scale (None, Urgent, High, Medium, Low) | Fixed 5 levels; names and colours localisable via terminology; SLA maps per level. Custom levels deferred |
| R3.4 components | In Phase 1 | `components(id, workspace_id, team_id, name, description, lead_id, default_assignee_id, archived_at)`, `issue_components`. Default assignee applied on create if none given (gate-safe rule) |
| R3.5 detail layout | Two-column plus tabs | Main: title, description, acceptance criteria, resolution notes, sub-issues, activity/comments; right: properties; tabs for Comments / History / Worklog / Links |

## Round 4: Workflow and gates (R4.1-R4.5 answered)
| Q | Answer | Consequence |
|---|---|---|
| R4.1 statuses | Linear default blueprint: Triage, Backlog, Todo, In Progress, In Review, Done, Canceled | Software blueprint seeds these with categories. (Your Code Review / Code Merged / UAT statuses are just admin-added statuses; no code change.) |
| R4.2 transitions | Per-team option: free movement + gates, or strict transition map | `teams.settings.transition_mode = free|strict`; `workflow_transitions` pulled into Phase 1 for strict mode (C2 to P1) |
| R4.3 gate types | Required fields, role restriction, linked-PR-merged. Not requested: required comment, approval, sub-issues complete, no open blockers | Phase 1 gates: `required_fields`, `role_in`. `pr_merged` needs git integration (J3) so ships with it. Gate type registry is pluggable so the others can be added later without schema change |
| R4.4 failure UX | Prompt inline: dialog asks for the missing fields then completes the move | API returns `422 gate_failed` with machine-readable `missing[]`; UI shows form and retries with `PATCH` carrying both status and the fields in one atomic request |
| R4.5 auto status | PR open -> "Code Review" (maps to In Review), PR merged -> "Code Merged" (maps to a status admin chooses) | Git integration rules are configurable mappings: event -> target status per team. Seeded as automation rules, not hardcoded |

## Round 5: Fields, views, filters (R5.1-R5.5 answered)
| Q | Answer | Consequence |
|---|---|---|
| R5.1 field types | text, number, date, checkbox, URL; single/multi select; user, multi-user; reference (issue/project); file. No formula, no cascading; "environment" is just a select with presets | `custom_field_defs.type` enum: text, number, date, checkbox, url, select, multiselect, user, multiuser, issue_ref, project_ref, file. Formula/cascading kept out of schema until asked |
| R5.2 field scope | Workspace-wide definition, enabled per team and issue type | `custom_field_defs.scope` is always workspace; enablement/required lives in `field_configs`. Drop team scope from defs |
| R5.3 list/table | Grouping, sub-grouping, column picker, table mode (inline edit), nested sub-issues, manual order | `saved_views.display` schema: layout, group_by[2], columns[], sort, show_sub_issues, density. Manual order uses `sort_key` per view-scope; manual ordering only applies when view has no grouping conflicts (documented) |
| R5.4 layouts | Board, timeline, swimlanes, graph (dependency graph). Calendar not requested | Timeline needs start/due dates (visible when layout chosen); graph needs `issue_relations`. Layouts are lazy chunks |
| R5.5 filters | Visual builder with AND/OR + text query language | Filter AST is canonical; query language parses to/from AST (builder shows the text, text shows builder). Grammar doc needed: `features/F4-query-language.md` (moves F4 from P2 to P1.5) |

## Round 6: Planning, notifications, git (R6.1-R6.5 answered)
| Q | Answer | Consequence |
|---|---|---|
| R6.1 planning | Projects+milestones, cycles, releases, roadmap, project updates, documents. Initiatives not requested (kept as P3) | Cycles and projects both required. `documents` table needed (Phase 2). Releases move to Phase 2 |
| R6.2 cycles | Auto-create, auto-rollover, burndown, cooldown, capacity | `teams.cycle_settings` (start day, length, cooldown, auto-create N ahead, rollover on/off); `cycle_snapshots` daily job; capacity = sum of member capacity vs estimate (new `member_capacity` table) |
| R6.3 channels | Inbox, email, Slack, web push, Microsoft Teams. No SMS | `notification_channels` registry; Slack and Teams as integrations (Applications); web push via VAPID. Per-user, per-event preference matrix |
| R6.4 email | Pluggable (SES, SMTP, SendGrid, Mailgun) | `EmailSender` interface, config per instance, optionally per workspace (white label domain) |
| R6.5 git | GitLab, GitHub, Bitbucket, plus key-based linking (branch/PR title contains DQ-123) | `git_links` generic; provider adapters behind interface; webhooks from providers verified per integration |

## Round 7: Rules and AI (answered)
| Q | Answer | Consequence |
|---|---|---|
| R7.1 triggers | Issue events, comment events, schedule, SLA events, git events, incoming webhook | Trigger registry; incoming webhook uses `Webhook-Id` idempotency (as Linear) and per-rule secret |
| R7.2 actions | Set fields, comment, notify, outbound webhook, create issue, cascade (e.g. parent done when children done). Assign not selected (but kept via Set fields on assignee) | Action registry; cascade needs loop guard (max depth, no self-trigger within one transaction chain) |
| R7.3 builder | When/If/Then form first, canvas later | Rules stored as JSON graph-compatible (list of steps now, nodes/edges later) so canvas needs no migration |
| R7.4 AI | Triage suggestions, duplicate detection, NL search, reply drafts, agent loops | Phase 4 order to be set later. Note on loops: **"loops are not only for support; a group of people may only move status e.g. UAT -> In Progress"** I read this as role-restricted transitions (R4.3 role_in gate) plus loops able to act as a restricted actor. **Please confirm** |
| R7.5 AI provider | Bedrock via IAM roles, or BYO API key; pluggable | `ai_providers` config per workspace: `bedrock` (IAM), `api_key` (encrypted), later `local`. Token budgets per workspace |

## Round 8: Permissions detail, SLA, customers, email (answered)
| Q | Answer | Consequence |
|---|---|---|
| R7.6 loops/groups | Both: transition permissions by group AND automations scoped to groups; **all configurable, default is no restriction (anyone can move between statuses)** | Transition permission atoms `workflow.transition.<from>.<to>` default-allow for all roles in blueprint; admin can deny/allow per group. Rules/loops get `run_as` (restricted actor role) and `allowed_groups` |
| R8.1 SLA | Response + resolution targets per priority. Per-tier not requested | `sla_policies(id, team_id, name)`, `sla_targets(policy_id, priority, first_response_s, resolution_s)`, `issue_sla(issue_id, policy_id, started_at, paused_total_s, breach_at...)` |
| R8.2 SLA clock | Pause on chosen statuses, visible remaining time in lists, escalations (75%/100%). Business-hours calendar not ticked here but kept (R1.5 asked for calendars) | `statuses.pauses_sla bool`; escalation steps in policy; list column "SLA" using precomputed `sla_due_at` for sorting |
| R8.3 customer visibility | Interpreted: default = whole customer organisation sees the org's issues; **a configurable "hidden" label (admin picks which label) hides an issue from customers**; strict mode setting = customers see only issues they reported; customers can edit limited fields and reopen | `customer_visibility_mode` per workspace/customer: `org` (default) or `own`; `hide_from_customers_label_id`; field-level `customer_editable`; permission `issue.reopen` for customer role. **Please confirm interpretation** |
| R8.4 inbound email | Both SES inbound and IMAP polling | `InboundEmail` interface, two adapters; thread matching by `Message-ID`/`In-Reply-To` and `[DQ-123]` token in subject; `email_messages` table (raw stored in S3) |

## Round 9: Admin, compliance, files, realtime, offline (answered)
| Q | Answer | Consequence |
|---|---|---|
| R9.1 admin | Instance admin console, config export/import, draft-and-publish config. Basic settings also in in-app settings. **Plans: Free/Pro/Plus/Enterprise; expensive features go to higher plans** | Entitlements system (`plans`, `entitlements`, `workspace_plan`) checked server side per feature flag; see `16-editions-and-plans.md` (proposal). Config versioning: `config_drafts`/`config_versions` for workflow, fields, roles, rules |
| R9.2 compliance | Audit log, retention policies, workspace export. Not requested: user erasure, legal hold | Phase 2 for audit; retention jobs; export job to S3 zip |
| R9.3 attachments | Default 10 MB, configurable up to 25 MB by workspace admin; up to 100 MB only by us (instance config, no UI). Virus scan later, cheaply | `limits.max_upload_bytes` instance cap (100 MB) > workspace setting (<=25 MB) > default 10 MB. Scan hook interface (`Scanner`), noop first; cheap options later: ClamAV in worker container, or S3 + GuardDuty Malware Protection (verify cost) |
| R9.4 realtime | Targeted: issue detail and inbox live; lists refresh on focus/interval | SSE/polling behind `Realtime` interface; list invalidation by workspace-level "changed" channel |
| R9.5 offline | Read cache + queued writes | Phase 2: IndexedDB cache, mutation queue with conflict detection via `version`; UI shows pending/failed state. Standalone/PWA mode primarily; embedded works while host page is open |

### Confirmations (Nov 16)
- R8.3 confirmed, plus: **per-customer visibility filter**. Each customer org can have its own saved filter (filter AST, same as saved views) that defines which issues it may see; combined with mode `org`/`own` and the hide label (all conditions AND). Data: `customers.visibility_filter jsonb`. Compiled to SQL predicate on every query (ADR-008).
- R7.6 confirmed as "both, configurable, default unrestricted".

## Round 10: Reporting (answered)
| Q | Answer | Consequence |
|---|---|---|
| R10.1 | Built-in dashboards plus custom widget dashboards, shareable per role | `dashboards(id, workspace_id, owner_id, scope, layout jsonb)`, `dashboard_widgets(dashboard_id, type, config jsonb(filter AST, group_by, metric), position)`, share via role/group |
| R10.2 | All nine widget types: distribution, trend, burndown/velocity, flow metrics, SLA, filter list, customer, time, KPI | Widget registry; each widget declares a `metric query` spec evaluated by the Analytics interface |
| R10.3 | CSV export, scheduled reports (email), BI access, share links | Read-only DB role + documented views (`reporting` schema) for BI; share links = signed token with scope and expiry, revocable; scheduled reports use job queue |
| R10.4 | Postgres rollups now; architecture allows ClickHouse/DuckDB later | `Analytics` interface (`Query(spec) -> series`); adapter 1: Postgres reading rollup tables (`daily_issue_stats`, `cycle_snapshots`, `sla_stats`); events already append-only so a future sink can replicate `issue_events` (outbox topic `analytics`) |

## Round 11a: Core UI behaviour (answered)
| Q | Answer | Consequence |
|---|---|---|
| R11.1 create | Global modal (C), inline quick add, issue type picker, create-more, duplicate hints while typing, templates. Minimal-then-expand not chosen | One `IssueComposer` component reused by modal, inline add and sub-issue add. Duplicate hints call `search` with debounce (text now, vectors later) |
| R11.2 open | Peek panel from list, expandable to full page | Route `/issues/:key` renders full page; list selection renders the same component in a side panel (URL gets `?peek=KEY`); Esc closes |
| R11.3 editor | Slash menu, mentions, image paste, checklists, tables, code blocks, emoji, embeds, markdown shortcuts | TipTap extension set fixed in `ADR-007` schema v1; embeds restricted to allow-listed hosts (sanitised); editor is a lazy chunk |
| R11.4 density | User setting | `--dq-density` token (compact/comfortable); default compact for staff, comfortable for customer members |
| R11.5 customer shell | Simplified customer layout: My tickets, New ticket, Knowledge base; no team/cycle concepts | Shell chooses layout by `member_type`; customer routes subset; all server-enforced |

## Round 12: Operations (answered)
| Q | Answer | Consequence |
|---|---|---|
| R12.1 | Local, Dev, Staging, Prod. No per-PR preview stacks (Neon branches can still give per-session DBs) | CDK stacks `dev`, `staging`, `prod` from one app; env config only via env vars |
| R12.2 | Our prod: AWS serverless (Lambda + RDS Postgres, CDK) | Serverless constraints from ADR-005 apply to prod: connection pooling, outbox -> SQS, polling/managed push for realtime |
| R12.3 | Backup/HA is a deployment parameter: standard by default (daily snapshots, 7-day PITR), switchable to HA (Multi-AZ, cross-region) | CDK context `profile: standard|ha`; runbook for restore tests |
| R12.4 | All observability supported, **minimal by default** (structured logs + request IDs + errors), the rest toggled by config | `observability.level` = minimal/standard/full; OpenTelemetry built in but exporters off by default; log retention short by default to save cost |
| R12.5 | Trunk-based, CI deploy to staging, manual promote to prod | Pipeline doc in `17-ci-cd.md` later; DB migrations expand/contract |

## Round 13: Import, sync, Phase 1 scope (answered)
| Q | Answer | Consequence |
|---|---|---|
| R13.1 importers | Linear, Jira, CSV, GitHub Issues; incremental re-run; dry run available as an optional toggle | One importer engine, source adapters, `external_refs` for idempotency; dry run is a toggle (default off) |
| R13.2 UX | Admin wizard and CLI, sharing one engine | Engine is a Go package with job runner; wizard and CLI are thin clients |
| R13.3 our cutover | **Two-way sync with Linear/Jira if possible, else one-way Linear -> Draqen; Draqen can also sync out to Linear or Jira via API keys** | New feature class: external sync connectors (J10). Two-way needs conflict rules (last-writer by `updated_at`, field ownership map, loop prevention via `external_refs` + origin tag). Risk: complex; ship one-way first, two-way per field set later |
| R13.4 Phase 1 | **Dev + support in Phase 1** | Phase 1 grows (see updated `04-phases.md`); timeline estimate raised |

## API decision (Nov 16)
"API same as Linear" -> ADR-010 and `12-api-conventions.md`. Main consequence: ~~GraphQL, not REST/OpenAPI~~ **(reversed the same day: API.1 below keeps REST with Linear-style rules, ADR-010 Accepted Nov 16; Stage 1 review annotation)**.
| API.1 | **REST with Linear-style rules** (not GraphQL) | ADR-010 rewritten, GraphQL notes reverted |
| API.2 | API keys, Applications, actor authorization (no service accounts as a separate type; use app users) | `api_keys`, `oauth_apps`, `oauth_grants`, `app_users` tables (P2 for OAuth) |
| API.3 | JS SDK, Go SDK, MCP server, CLI, API explorer | Generated from OpenAPI; CLI shares the importer engine |
| API.4 | Linear's numbers by plan | Config defaults in `12-api-conventions.md` section 8 |

## Serverless and tooling (Nov 16)
| Item | Answer | Consequence |
|---|---|---|
| Python SDK | Add | SDKs: JS, Python, Go |
| Serverless on AWS | Yes, first-class | ADR-011 |
| Small files, editable in AWS console | Yes | Forces an interpreted runtime (Node.js or Python); Go can no longer be the API language. **Needs your pick** |
| Local like serverless with Floci | Yes | `dq dev` (fast) and `dq up` (Floci) modes; Phase 0 spike to verify Floci gaps |
| "Plan something better" | Open | ADR-011 section 8 lists improvements |

### Serverless answers (Nov 16)
| Q | Answer | Consequence |
|---|---|---|
| S.1 language | Keep Go | ADR-002 stands |
| S.2 shape | "Which is faster and cheaper" | Analysis in ADR-011: one `api` Lambda (modular monolith) + separate workers is both fastest (fewest cold starts/connections) and cheapest to operate; splittable by CDK flag |
| S.3 DB | Configurable: RDS, RDS+Proxy, or Neon in prod | `dbAccess` / `DB_MODE` setting, same code |
| S.4 console edit | Dropped because Go | Small-files rule kept for maintainability and parallel work |

### API follow-ups (Nov 16)
| Q | Answer | Consequence |
|---|---|---|
| Explorer in prod | Behind login | Explorer route requires auth; off for unauthenticated |
| Import/sync path | Both public API and private fast path; **imported/created-by-sync items labelled "Migrated"** | `issues.origin`, `origin_source` fields + system label (see conventions section 14). Filter `origin: {eq: "imported"}` |

## Round 14: Page design (Nov 16)
Webhooks: admin can opt in per webhook to include internal data (audit logged, permission `webhook.internal.enable`). Shell, issue list and issue detail answers are captured directly in `ui/shell.md`, `ui/issue-list.md`, `ui/issue-detail.md`. New requirement: configurable role fields (Developer, Dev lead, Product lead) per workspace/team/project with inherited defaults; comment features individually disable-able by admin.

## Round 15: Admin and launch policy (Nov 16)
| Q | Answer | Consequence |
|---|---|---|
| Admin organisation | Grouped settings inside the app | `ui/admin.md` |
| Workflow editor | List first, graph later | List + transition matrix now; graph editor is a later wave but in launch scope |
| Field config editor | Matrix table | As proposed |
| Draft/publish | Answered "all four and none"; **because everything ships together, build draft/publish for workflow, fields, roles, rules** | Config versioning (`config_versions`) designed in from the start, not retrofitted |
| Launch | **Only when everything is finished**; phases exist to enable as many parallel sessions as are safe | New `18-parallel-build-plan.md`; design interfaces up front so sessions do not block each other |

## Round 16: Workspace and team settings (Nov 16)
Terminology: 14 renameable terms (no arbitrary UI-string override unless Linear does it, believed not, unverified). Blueprints: apply-once + additive re-apply + custom blueprints, exportable/importable/shareable across deployments without logging into the source (config only, no secrets/data). Branding: logo, colours, custom domain, email templates, footer/legal; deployment default overridden per workspace. Regional: languages, timezone, formats, first weekday, RTL, business hours. Team settings: all nine tabs.

## Round 17: Data model, permissions and events (Nov 16)
Six domain data-model files, a 366-atom permission catalogue and a 484+ event catalogue were produced in parallel, then reconciled (`data-model/99-reconciliation.md`). Gates run in-transaction; rules run after commit. All writers recorded real open questions as `D-<domain>-<n>` for interview; recommended defaults are already used so nothing blocks implementation.
