# Feature catalog

Priority: P0 = needed to replace Linear internally (MVP), P1 = Linear parity, P2 = Jira parity/enterprise, P3 = later.
Source: L = Linear, J = Jira, N = new. IDs are stable; reference them in tickets and commits.

Note (Stage 1 review): P0 to P3 is the original parity ranking, not a release schedule and not a cancellation. "P3 = later" never meant "not planned". Scheduling is in `04-phases.md` (build waves; all planned work launches together, with the first-release slice defined by `build/SKIP-LIST.md`). Where the two differ, `04-phases.md` governs: for example G4 SLAs (P2 here, Phase 1 there), G8 email channel (P2 here, Phase 1 there), G10 CSAT and G11 knowledge base (P3 here, Phase 2 there). Owner-confirmed long-term capabilities (owner brief of Stage 1, Dec 4 2026): worklogs and time tracking (E12), documents (M1), knowledge base (G11), full customer service desk (G1 to G12). Time tracking has five owner-confirmed layers (F05 1.2); layers 2 to 5 (time capture, timesheets, cost and billing, resource planning) are Missing specification and not placed. ITSM boundary (Owner-approved, Dec 4 2026): internal workplace and IT requests (Linear Asks equivalent, G6) are in parity scope and distinct from external customer tickets (G1 to G5); separate native ITSM modules (incident, problem, change, CMDB, IT asset management, full service catalogue, enterprise on-call platform) are an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026) and have no catalogue rows.

## A. Platform & tenancy
| ID | Feature | Pri | Src |
|---|---|---|---|
| A1 | Workspace (tenant), teams, members | P0 | L,J |
| A2 | Auth: SSO via host dashboard token (JWT), API keys | P0 | N |
| A3 | Roles & permissions (admin/member/guest), team-level | P0 | L,J |
| A4 | Fine-grained permission schemes, issue-level security | P2 | J |
| A5 | SAML SSO, SCIM provisioning | P2 | J,L |
| A6 | Audit log | P1 | J |
| A7 | Multi-tenant isolation (row level security) | P1 | N |
| A8 | Cloud/on-prem bridge (workspace linking) | P3 | N |

## B. Issues (core)
| ID | Feature | Pri | Src |
|---|---|---|---|
| B1 | Issue CRUD: title, markdown description, status, priority, assignee, labels, estimate, due date | P0 | L,J |
| B2 | Human identifiers (TEAM-123), per-team sequence | P0 | L |
| B3 | Sub-issues and parent | P0 | L,J |
| B4 | Relations: blocks, blocked by, relates, duplicate | P1 | L,J |
| B5 | Comments, threads, mentions, reactions | P0 | L,J |
| B6 | Attachments and file upload (S3/MinIO) | P1 | L,J |
| B7 | Activity history per issue | P0 | L,J |
| B8 | Issue types and hierarchy (epic/story/bug) | P2 | J |
| B9 | Templates | P1 | L |
| B10 | Bulk edit, move between teams | P1 | L,J |
| B11 | Subscribers/watchers | P1 | L,J |
| B12 | Archive, delete, restore | P1 | L,J |
| B13 | Triage inbox | P1 | L |
| B14 | Recurring issues | P3 | L |

## C. Workflow engine (our differentiator)
| ID | Feature | Pri | Src |
|---|---|---|---|
| C1 | Statuses per team with categories (backlog/unstarted/started/done/canceled) | P0 | L,J |
| C2 | Configurable transitions (allowed from -> to), per-team strict/free mode | P1 | J |
| C3 | Transition validators: required fields, required comment, required approver | P0 | J,N |
| C4 | Conditions (role/field based) | P1 | J |
| C5 | Post-functions/automations: set field, assign, comment, webhook, create issue | P1 | J,L |
| C6 | Rule triggers: on create/update/transition/schedule/SLA breach | P1 | J |
| C7 | Auto-close/auto-archive, auto-assign, round-robin | P2 | L |
| C8 | Git-driven status (PR open/merged) | P1 | L |
| C9 | Approvals | P2 | J |

## D. Custom fields
| ID | Feature | Pri | Src |
|---|---|---|---|
| D1 | Field types: text, number, select, multi-select, date, user, URL, checkbox | P0 | J |
| D2 | Per-team/issue-type field config and required flag | P1 | J |
| D3 | Cascading selects, formulas | P3 | J |

## E. Planning
| ID | Feature | Pri | Src |
|---|---|---|---|
| E1 | Projects with lead, members, target date, status, progress | P0 | L |
| E2 | Milestones | P1 | L |
| E3 | Cycles (Jira sprints are an alias): auto create, rollover, burndown | P1 | L,J |
| E4 | Roadmap timeline view | P2 | L,J |
| E5 | Initiatives (group of projects with owner, target date, health, updates; **multiple parents, sub-initiatives up to five levels, owner-approved Dec 2 2026; a project may belong to several initiatives, owner-approved Dec 3 2026**; Jira Plans initiative level above Epic, not Epic) | **GA tier, counted in the plan (owner decision Nov 24, batch 27)**: units U-F10-34 to U-F10-44 and U-F10-47 to U-F10-51; off by default per workspace | L |
| E6 | Releases (Jira versions are an alias), components | P2 | J |
| E7 | Backlog planning, estimates | P1 | J |
| E8 | Project updates (health posts) | P2 | L |

## F. Views & query
| ID | Feature | Pri | Src |
|---|---|---|---|
| F1 | List view with grouping, ordering, filters | P0 | L |
| F2 | Board (kanban), drag and drop | P0 | L,J |
| F3 | Saved/custom views, shareable | P1 | L |
| F4 | Query language (JQL-like) | P2 | J |
| F5 | Full-text search | P0 | L,J |
| F6 | Semantic search (vectors) | P2 | N |
| F7 | Swimlanes, WIP limits | P2 | J |
| F8 | Timeline/Gantt, calendar view | P3 | J |

## G. Customers & support
| ID | Feature | Pri | Src |
|---|---|---|---|
| G1 | Customers and customer requests linked to issues | P1 | L |
| G2 | Customer tiers/revenue, prioritisation by demand | P2 | L |
| G3 | Intake channels: email, forms, API (commerce-api) | P1 | L,N |
| G4 | SLAs | P2 | L,J |
| G5 | Service desk/portal (external customer service desk; the customer shell and portal are specified in F14, F16; separate native ITSM modules are not part of this row: Explicit non-goal at this stage, owner may revisit, recorded Dec 4 2026) | P3 | J |

## H. Notifications & collaboration
| ID | Feature | Pri | Src |
|---|---|---|---|
| H1 | In-app inbox and realtime updates | P0 | L |
| H2 | Email notifications and digests | P1 | L,J |
| H3 | Slack integration | P1 | L |
| H4 | Notification preferences | P1 | L |

## I. Analytics & dashboards
| ID | Feature | Pri | Src |
|---|---|---|---|
| I1 | Insights: cycle time, throughput, burndown, velocity | P1 | L |
| I2 | Configurable dashboards with widgets | P2 | J |
| I3 | CSV/JSON export | P1 | L,J |

## J. Integrations & extensibility
| ID | Feature | Pri | Src |
|---|---|---|---|
| J1 | Public REST API (Linear-style conventions) + OpenAPI, API keys, Applications, actor authorization | P0 | L,J |
| J2 | Webhooks (signed, retries) | P0 | L,J |
| J3 | GitHub/GitLab integration | P1 | L |
| J4 | MCP server for AI agents | P1 | L |
| J5 | Import from Linear and Jira (we already have scripts to reuse) | P0 | N |
| J6 | Apps/plugin framework | P3 | J |

## K. AI
| ID | Feature | Pri | Src |
|---|---|---|---|
| K1 | Embeddings for issues/comments | P2 | N |
| K2 | Duplicate detection | P2 | L |
| K3 | Auto triage (labels, priority, assignee suggestion) | P2 | L |
| K4 | Summaries, natural-language filters | P3 | N |

## L. Frontend shell
| ID | Feature | Pri | Src |
|---|---|---|---|
| L1 | Embeddable module with mount/unmount API | P0 | N |
| L2 | Optimistic updates, offline-tolerant cache | P1 | L |
| L3 | Command palette and keyboard shortcuts | P1 | L |
| L4 | Theming, whitelabel (matches our dashboard) | P1 | N |
| L5 | Standalone app mode (for on-prem) | P2 | N |
| L6 | i18n, accessibility | P2 | J |

## Additions after reading Linear's official docs (Nov 2026)
| ID | Feature | Pri | Src |
|---|---|---|---|
| C10 | Rule run history, versions, dry-run, enable/disable | P1 | L |
| C11 | Loops: agent automation with schedule/event/webhook triggers | P3 | L |
| C12 | Loop capabilities and access (team scope, code access, web access) | P3 | L |
| C13 | Loop templates and published-version restore | P3 | L |
| C14 | Per-loop AI budget and usage dashboard | P3 | N |
| A9 | Private teams and sub-teams (inheritance of workflow/cycles/labels) | P2 | L |
| B15 | Create-issue-by-URL (`new?title=&team=&links=`) for commerce-api/dashboard deep links | P1 | L |
| B16 | Description history | P2 | L |
| B17 | Inline comments on description text | P2 | L |
| B18 | Undo for delete/move | P1 | L |
| E9 | Project dependencies, project priority/status/labels/templates | P2 | L |
| E10 | Releases (release notes, pipeline) | P2 | L |
| E11 | Initiative and project updates | P2 | L |
| G6 | Asks (internal workplace and IT request intake via Slack, email, web forms; distinct from external customer tickets G1 to G5; owner-approved parity scope Dec 4 2026; detailed requirements Missing specification beyond F09, F16, F20) | P2 | L |
| H5 | Snooze and reminders on notifications | P1 | L |
| M1 | Documents (project/team docs, comments) | P2 | L |
| M2 | Pulse (activity digest) | P3 | L |
| M3 | Favorites and My Issues | P1 | L |
| F9 | Command menu with prefix search (`i `, `p `, `u `, `t `, `l `, `f `, `d `) | P1 | L |
| F10 | Shortcut system, see `08-keyboard-shortcuts.md` | P0 | L |
| J7 | OAuth 2.0 apps and app manifests | P3 | L |
| J8 | Importers: Jira, GitHub Issues, Linear (CSV/API), CLI | P0 | L |
| N1 | Agent platform: third-party agents as assignees/delegates | P3 | L |

## Additions from Nov 13 requirements
| ID | Feature | Pri | Src |
|---|---|---|---|
| A10 | Configurable roles, scoped grants, custom permission sets (ADR-008) | P0 | J,N |
| A11 | External users: customer org, customer admin, guests with expiry | P1 | J,N |
| A12 | Workspace security policy: require 2FA/SSO, auth provider allow-list, IP allow-list | P1 | N |
| B19 | Built-in fields Acceptance criteria and Resolution notes (+ Resolution value) | P0 | J |
| B20 | Internal vs external (customer) comments | P0 | J |
| B21 | Issue visibility and sharing with customers | P1 | N |
| D4 | Field configuration: required (always/on create/on transition), rename labels per language, show/hide, customer visible/editable | P0 | J,N |
| E12 | Time tracking: original estimate, remaining, worklogs, time spent, customer-visible worklogs (layer 1 of five owner-confirmed layers; layers 2 to 5, time capture, timesheet management, cost and billing, resource planning, are Missing specification and outside the first release, order L2, L3, L4, L5, owner-approved Dec 5 2026, batch 44; F05 1.2) | P1 | J |
| E12b | Time capture: timers, sessions, idle handling, correction (layer 2; Missing specification; not ranked; no owner decision) | - | J |
| E12c | Timesheet management: timesheets, submission, approval, period locking (layer 3; Missing specification; not ranked; no owner decision) | - | J |
| E12d | Cost and billing: billing and cost rates, budgets, exports (layer 4; Missing specification; not ranked; no owner decision) | - | J |
| E12e | Resource planning: capacity, leave, utilization, allocation, forecasting (layer 5; Missing specification; not ranked; no owner decision) | - | J |
| E13 | Estimate scales: points, t-shirt, hours (per team) | P0 | L,J |
| B22 | Issue types (bug/story/task/support request) with per-type field configuration | P1 | J |
| O1 | UI i18n with admin string overrides | P1 | N |
| O2 | On-demand content translation with pluggable provider | P2 | N |
| O3 | Translation glossary: keep / replace terms and sentences per language and scope | P2 | N |
| O4 | Translate-my-reply preview for support agents | P3 | N |
| B23 | Rich text editor with JSON storage, derived text/Markdown (ADR-007) | P0 | N |

## Additions Nov 14
| ID | Feature | Pri | Src |
|---|---|---|---|
| B22 | (updated) Fully configurable issue types: names, icons, levels, allowed parent/child, per-type fields | P0 | J,N |
| B24 | Terminology settings: rename Issue/Sub-issue/Project/Cycle/etc. per workspace and language | P0 | N |
| A13 | Workspace blueprints (starter packs) applied on creation; editable later | P0 | N |
| A14 | Configurable auth realms per workspace (staff vs customers) | P1 | N |
| C15 | Workflows bound to team or issue type (now core, decided Nov 16) | P1 | J |

## Additions from Round 1
| ID | Feature | Pri | Src |
|---|---|---|---|
| G7 | Business-hours calendars and holidays | P2 | J |
| G8 | Two-way email-to-ticket channel | P2 | J |
| G9 | Canned responses | P2 | J |
| G10 | CSAT survey, default off, enable per workspace/team | P3 | J |
| G11 | Knowledge base | P3 | J |
| E14 | Releases: affects / fix release fields | P2 | J |
| D5 | Environment field type | P1 | J |
| B25 | Bug templates per issue type | P1 | J |
| A15 | Deployment mode: workspace-per-company vs cross-company workspace | P2 | N |
| X1 | Settings inheritance (workspace default, team override) as a platform pattern | P0 | N |

## Additions from Rounds 4-6
| ID | Feature | Pri | Src |
|---|---|---|---|
| C16 | Pluggable gate type registry (required_fields, role_in, pr_merged first) | P1 | N |
| C17 | Inline gate prompt (422 gate_failed with missing[], atomic retry) | P1 | N |
| D6 | Field types incl. issue_ref, project_ref, file, multiuser | P1 | J |
| F11 | Layouts: board, timeline, swimlanes, dependency graph | P1/P2 | L,J |
| F12 | Filter AST + text query language, two-way builder | P1 | J |
| E15 | Cycle cooldown, capacity planning | P2 | L,J |
| H6 | Microsoft Teams integration, web push | P2 | L |
| J9 | Git adapters: GitLab, GitHub, Bitbucket | P1/P2 | L |
| H7 | Pluggable email sender | P1 | N |

## Additions from Rounds 7-9
| ID | Feature | Pri | Src |
|---|---|---|---|
| P1 | Plans and entitlements (server-side feature flags per plan, licence file for on-prem) | P1 | N |
| P2 | Instance admin console (global settings, workspaces, health) | P1 | N |
| P3 | Config draft and publish, config export/import (as code) | P2 | N |
| C18 | Transition permissions per group, default open | P1 | J |
| C19 | Rules `run_as` restricted actor and allowed groups | P2 | N |
| G12 | Customer visibility modes (org / own), hide-from-customers label | P1 | N |
| G13 | Escalations and SLA pause statuses | P2 | J |
| B26 | Upload limits (default 10 MB, workspace up to 25 MB, instance cap 100 MB) and scanner hook | P1 | N |
| Q1 | Offline cache and queued writes | P2 | N |

## Additions from Rounds 10-13
| ID | Feature | Pri | Src |
|---|---|---|---|
| I4 | Dashboards: built-in + custom widget dashboards, shareable per role | P1 | J |
| I5 | Widget types: distribution, trend, burndown/velocity, flow, SLA, filter list, customer, time, KPI | P1/P2 | J |
| I6 | Scheduled reports, share links, BI read-only access, Analytics interface for ClickHouse/DuckDB | P2 | N |
| J10 | External sync connectors Linear/Jira (one-way first, two-way later) | P2 | N |
| J11 | Importer engine with admin wizard and CLI, dry-run toggle, incremental re-run | P1 | N |
| R1 | Observability levels (minimal default) and OpenTelemetry | P1 | N |
| R2 | Deployment profiles: standard vs HA backup/availability | P2 | N |

| C20 | Status visibility per team/role/group; delete status with required replacement | P1 | N |

| P4 | Vouchers and discounts created by instance super admin for hosted workspaces (seat/plan scoped, expiry, limits) | P2 | N |
| P5 | Configurable seat policy (default: all active humans count) | P1 | N |

| S1 | Issue security levels (Jira-style): restrict an issue to chosen people/groups/roles regardless of team; default per team/type/project | P1 | J |
| R3 | Retention importance flag and "delete not important" cleanup for emails, notifications and files | P2 | N |

## Additions Nov 18 (F29 code reviews, Linear Diffs equivalent; `features/F29-code-reviews.md`)
Levels are selectable per team and per project by settings key `reviews.mode` (`off`, `list`, `full`, `full_ai`; default `list`).
| ID | Feature | Pri | Src |
|---|---|---|---|
| RV1 | Reviews list (sidebar section, Created / To review tabs, grouping, sorting, filters incl. provider labels, show draft / closed, extra fields, pin group) over a metadata PR mirror (level A) | P1 | L |
| RV2 | Snooze reviews (period, until new comment, until re-review), badge counters, team review requests option (teams of 10 or fewer) | P1 | L |
| RV3 | Richer PR panel on the issue (review state, checks, size with `[*]`, labels, reviewers, preview links, risk, stack) | P1 | L |
| RV4 | PR page: Overview, Files, unified / split diff, inline threads, reactions, resolve (level B) | P1 | L |
| RV5 | Submit review (approve, request changes, comment) and merge from Draqen with strategy preference; provider rights checked live | P1 | L |
| RV6 | Commit-by-commit filter, hide test / generated / reviewed, file viewed marks, structural highlighting | P1 | L |
| RV7 | `.gitattributes` review categories, implementation vs total line counts, Draqen built-in heuristics | P1 | L |
| RV8 | Provider label edit and filter; auto-convert draft PRs; open PRs by URL host swap (`/r/{provider}/...`) | P2 | L |
| RV9 | Stacked PRs (native where supported, inferred from branches) | P2 | L |
| RV10 | Risk score with areas and "on behalf of" agent attribution via `draqen:extension` blocks (`linear:extension` compatible) | P2 | L |
| RV11 | AI guided review (Guide tab) and Draqen risk scorer (level C, plan `reviews_ai`, per-repo AI consent, token budget) | P2 | L,N |
| RV12 | Provider adapters GitLab, GitHub, Bitbucket Cloud and Server behind the `ReviewProvider` interface with capability flags | P1 | N |
| RV13 | Code-access security model: admin opt-in per repo, user's own provider token, no code at rest, audit of code reads, secret-scan warnings, hostile-diff hardening | P1 | N |
| RV14 | Shared service-token code cache (option 2, off by default, TTL in S3/memory) | P3 | N |
| RV15 | Code theme and personal review settings (merge strategy, notifications per type, auto-convert) | P1 | L |

## Additions Nov 20 (F30 archive tiering; `features/F30-archive-tiering.md`)
| ID | Feature | Pri | Src |
|---|---|---|---|
| AR1 | Daily job moves issues closed more than `archive.after_days` (default 365, 90..1825) to compressed, encrypted object storage; stub row stays for links; searchable by title, key and every external source id (Jira, Linear, GitHub...), no full text until restored; admin chooses extra searchable fields in the migration wizard | P1 | Owner Nov 20 |
| AR2 | Restore-on-read of an archived issue (read-only, Archived badge), admin unarchive, include-archived option in search | P1 | Owner Nov 20 |
| AR3 | Archive excluded from sync and local store; retention, legal hold and erasure reach archives; storage metering | P1 | Owner Nov 20 |
| AR4 | Admin page Admin > Data > Archive (flag `features.archive`, default off) | P1 | Owner Nov 20 |
| AR5 | Archived search: not full-text at launch; stubs found by title, Draqen key and all source ids (Jira key, Linear identifier and uuid, GitHub or GitLab ref); results labelled Archived, limited filters; lookup by source id (`GET /v1/issues/by-external-id`); setting `archive.stub_search_fields` chosen in the migration wizard step and editable later (rebuild job) | P1 | Owner Nov 20 (D-F30-3) |
