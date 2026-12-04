# Draqen Stage 1 review: feature coverage matrix

Status: review deliverable, documentation only. Date of the review and of every competitor fetch: **2026-12-04**.
Scope: compares what Draqen **specifies** (docs), what the **code** contains today (`draqen-api`, `draqen-ui`), and what the **mock** shows (`draqen-mock-ui`) against Linear, Jira (Software, Service Management, Work Management where relevant) and relevant alternatives. No production code, migration or UI was changed. Nothing here is an owner decision: every row carries one classification from the legend in section 1.2, and every proposal is labelled as a proposal.

Product direction used as the yardstick (from the owner brief of Stage 1 (Dec 4 2026), not a new decision): Draqen is a powerful Jira and Linear alternative. Linear is the benchmark for speed, usability, keyboard workflows, project management and developer experience; Jira is the benchmark for configurable workflows, enterprise permissions, advanced planning, custom fields, administration, automation and service management. Worklogs and time tracking, documents, a knowledge base and a full customer service desk are confirmed long-term capabilities; their existing release deferrals are preserved (long-term commitment does not imply first-release delivery).

All Draqen paths below are relative to `docs/` unless they start with a repository name. **Baseline for line numbers:** commit ff948c2, the head of branch `docs/stage1-review` when the review started (`git show ff948c2:docs/<path>`). A correction pass was editing the same tree while this review ran (for example `00-vision.md`, `02-feature-catalog.md`, `04-phases.md`, `features/F10-projects-roadmap.md`), so some contradictions in section 9 may already be corrected in the working tree. "First release" and "after first release" follow the unit tables and `build/SKIP-LIST.md`: counted units versus the skip list. `04-phases.md` states that its phases are build waves, not separate releases, and that Draqen launches only when everything planned is finished (04-phases.md:3); the phase labels below are the build waves.

## Contents
1. Method, sources, classification legend
2. Capability-area matrix
3. Customer service management versus full ITSM
4. Time tracking
5. Jira and Linear migration fidelity
6. Initiative hierarchy
7. Extension platform, AI and MCP
8. Evaluation backlog (proposals for evaluation, not decisions)
9. Contradictions found
10. Questions for the owner
11. The ten most important gaps
12. Unverified register
13. Classification counts

---

## 1. Method, sources, classification legend

### 1.1 Method and limits
1. Read the Draqen planning set: catalog (`02-feature-catalog.md`), benchmarks (`01-benchmarks.md`), competitor analysis (`06-competitor-analysis.md`), Linear deep dive (`07-linear-deep-dive.md`), phases (`04-phases.md`), editions (`16-editions-and-plans.md`), automation (`09-automation-rules-and-loops.md`), feature docs F00 to F30 and S1, the UI specs (`ui/*`), the owner answer log (`14-discovery-questions.md`, `features/DECISIONS-ANSWERED.md`, batches 1 to 41) and the UI design review (`review/ui-design/*`).
2. Checked the code. `draqen-api` was inspected through `origin/main` at commit 45c7ddf (2026-12-04, read-only; the local working checkout is 115 commits behind and was not used for the verdict). `draqen-ui` and `draqen-mock-ui` were inspected read-only.
3. Fetched public vendor documentation on 2026-12-04 (register in 1.5). Where a page could not be fetched or did not state a claim, the claim is marked **Not verified**. Vendor marketing pages were used for capability existence only, not for limits or prices.
4. Every competitor statement carries a source id (for example LN2, JR4). A statement with no source id is either a Draqen statement with a path, or is flagged Not verified.
5. Limits: web search was unavailable (HTTP 402) during the review, so only directly fetched pages are cited. ServiceNow (HTTP 403 / timeout) and Height (connection reset) could not be reached and are therefore Not verified everywhere they appear. Plan and price gating of competitor features changes often; plan statements are as read on the fetch date.

### 1.2 Classification legend (exactly one per cell)
| Classification | Meaning in this document |
|---|---|
| Owner-approved | An owner answer or decision is recorded (discovery answers in `14-discovery-questions.md`, `features/DECISIONS-ANSWERED.md` rows marked owner-approved or answered by "take your picks"). Details inside the same row that the log marks as proposals are named in the comment. |
| Proposed / awaiting owner approval | Written in the docs, but the log marks it a proposal, an autopilot pick or "awaiting owner". |
| Superseded decision | A decision that a later owner decision replaced. |
| Deferred to a later release | Specified, with an explicit "after first release" or later-phase tag. Deferred is not cancelled. |
| Explicit non-goal | The docs or an owner answer say it is not wanted (now). Revisitable unless the text says otherwise. |
| Missing specification | The capability is expected by the product direction or the brief, but no doc specifies it (or the specification has a hole). |
| Mock-only behaviour | Shown in `draqen-mock-ui` with no specification behind it. |
| Implemented | Working code in `draqen-api` or `draqen-ui` main, verified. |
| Partially implemented | A building block specific to the capability exists in code; the capability is not usable. |
| Not implemented | No code. Docs or a mock screen exist at most. |
| Not verified | Evidence could not be obtained in this review. |

Application rules:
- In the matrix, the column **Classification** is the specification state (one value per row) and **Code state** is the code state (one of Implemented, Partially implemented, Not implemented, Not verified). A mock screen never raises a Code state and never makes a requirement.
- "Partially implemented" is used only where `draqen-api` contains a component specific to the capability (for example the audit hash-chain tables for audit). The generic platform kit (tenancy, outbox, jobs) is named in 1.4 and is not counted as progress for product features.
- Owner provenance: a discovery row marked answered in `14-discovery-questions.md` counts as owner-approved. Catalog priorities (P0 to P3) and the plan table of `16-editions-and-plans.md` ("proposal for discussion") do not.

### 1.3 Draqen sources (relative to `docs/`)
Catalog and planning: `02-feature-catalog.md`, `04-phases.md`, `01-benchmarks.md`, `06-competitor-analysis.md`, `07-linear-deep-dive.md`, `09-automation-rules-and-loops.md`, `16-editions-and-plans.md`, `00-vision.md`, `glossary.md`, `adr/015-work-hierarchy.md`, `build/SKIP-LIST.md`.
Owner log: `14-discovery-questions.md`, `features/DECISIONS-ANSWERED.md` (batches 1 to 41; batch 34 to 39 for initiatives, batch 41 public repositories).
Feature docs: `features/F00-platform-kit.md` to `features/F30-archive-tiering.md`, `features/S1-issue-security-levels.md`. UI: `ui/*.md`, `review/ui-design/MOCK-TODO.md`, `review/ui-design/RESOLUTION.md`.

### 1.4 Code and mock evidence
| Repository | Evidence found (read-only) | Verdict |
|---|---|---|
| `draqen-api` (origin/main 45c7ddf, 2026-12-04) | `internal/platform/` has about 1,000 files including tests: authorization engine (`authz`, `authzepoch`), `entitlements`, `events`, `outbox`, `idempotency`, `ratelimit`, `usage`, `jobs`, `queue`, `scheduler`, `settings`, `flags`, `tenancy`, `tenantkms`, `visibility`, `router`, `apperr`, `obs`, `migrate`, `usercursor`. 16 SQL migrations, all in `db/migrations/platform`, create about 30 platform tables plus partitions (audit log with hash chain and anchors, change log, outbox, consumer inbox, idempotency keys, rate-limit buckets, plans, licences, entitlements, settings, usage counters, jobs). `contract/platform.yaml` defines two paths (`/health`, `/version`); the per-module contract files are 5-line stubs. | The platform kit is largely built. **No product module** exists: every `internal/<module>` (issues, workflow, rules, timelog, sla, customers, kb, docs, importer and the other 50) holds only `doc.go` and `ports.go`. No `issues`, `workspaces`, `members` or `worklogs` table exists. `cmd/server/main.go` is an empty stub. |
| `draqen-ui` (origin/main, 2026-12-04) | 4 JavaScript files; `src/features/*` and `src/platform/*` contain README and `.gitkeep` scaffolding only. | Not implemented. |
| `draqen-mock-ui` (origin/main 5449a71) | Fake-data prototype with about 100 route pages (issues, initiatives, projects, cycles, releases, KB, docs, customers, support queue, SLA admin, webhooks, MCP, import, translation, dashboards) and a Worklog tab on issue detail. No timesheet, timer, incident, change, CMDB or catalog page. `pages/initiative-detail/page.jsx` still models a project in one initiative and `pages/initiatives/page.jsx` has no parent links, which lags the owner decisions of 2026-12-02 and 2026-12-03 (MOCK-TODO rows M-INIT-1 to M-INIT-10 are not built). | Evidence of look, keyboard feel and flow only. The specs win (`review/ui-design/MOCK-TODO.md:3`). |

### 1.5 Competitor source register (fetched 2026-12-04)
| Id | URL | Used for |
|---|---|---|
| LN1 | https://linear.app/llms.txt | Linear docs index (feature list, no time-tracking or SLA page present) |
| LN2 | https://linear.app/docs/jira-to-linear.md | Jira to Linear importer: mapped data, what is not imported, sync, deletable import |
| LN3 | https://linear.app/docs/import-issues.md | Importer overview and sources (Jira, GitHub Issues, Asana, Shortcut, Linear, CLI) |
| LN4 | https://linear.app/docs/exporting-data.md | Workspace and view CSV export, fields, limits |
| LN5 | https://linear.app/docs/triage.md | Triage; Triage Intelligence, Rules, Responsibility on Business and Enterprise |
| LN6 | https://linear.app/docs/automations.md | Automations (formerly Loops): agent-driven, schedule or event triggers, MCP connectors |
| LN7 | https://linear.app/docs/customer-requests.md | Customer requests and integrations |
| LN8 | https://linear.app/docs/linear-asks.md | Asks (Business and Enterprise) |
| LN9 | https://linear.app/docs/documents.md | Documents |
| LN10 | https://linear.app/docs/insights.md, /dashboards.md, /audit-log.md, /releases.md | Insights (Business, Enterprise), Dashboards (Enterprise), Audit log (Enterprise), Releases (Business, Enterprise) |
| LN11 | https://linear.app/docs/mcp.md, /agents-in-linear.md, /linear-agent.md | MCP server, agent platform, Linear Agent |
| LN12 | https://linear.app/docs/members-roles.md, /billing-and-plans.md | Roles (all users are admins on Free), billing basis |
| JR1 | https://www.atlassian.com/software/jira/service-management/features | JSM capability list and plans |
| JR2 | https://www.atlassian.com/software/jira/service-management/features/incident-management | JSM incident swarming, on-call, alert aggregation, postmortems, problem tickets |
| JR3 | https://www.atlassian.com/software/jira/features | Jira Software feature overview (customizable fields and workflows, permissions, SAML and SSO, automation, APIs) |
| JR4 | https://support.atlassian.com/jira-cloud-administration/docs/configure-time-tracking/ | Jira native time tracking and estimates |
| JR5 | https://support.atlassian.com/jira-cloud-administration/docs/configure-issue-security-schemes/ | Work item security schemes and levels |
| JR6 | https://support.atlassian.com/jira-cloud-administration/docs/import-data-from-a-csv-file/ | Jira CSV import, including worklog entries |
| JR7 | https://support.atlassian.com/jira-service-management-cloud/docs/what-are-request-types/ | JSM request types |
| JR8 | https://developer.atlassian.com/cloud/jira/platform/rest/v3/intro/ | Jira Cloud REST API v3 |
| JR9 | https://www.atlassian.com/software/jira/pricing | Jira plans (Free, Standard, Premium, Enterprise) |
| JR10 | https://www.atlassian.com/software/confluence/features | Confluence pages, whiteboards, databases, permissions, analytics |
| AL1 | https://plane.so/pricing | Plane: worklogs, workflows and approvals, intake, pages, custom properties, templates, audit logs, self-host |
| AL2 | https://docs.plane.so/importers/overview | Plane importers (Asana, Confluence, ClickUp, CSV, Jira, Linear, Notion), MCP server, agents |
| AL3 | https://www.jetbrains.com/youtrack/features/ | YouTrack: time tracking, helpdesk, knowledge base, Gantt, apps, imports |
| AL4 | https://docs.github.com/en/issues/planning-and-tracking-with-projects/learning-about-projects/about-projects | GitHub Projects |
| AL5 | https://www.shortcut.com/ | Shortcut (stories, iterations, epics, objectives, docs, automations) |
| AL6 | https://clickup.com/features/time-tracking | ClickUp time tracking |
| AL7 | https://www.tempo.io/products/timesheets | Tempo Timesheets |
| AL8 | https://www.getharvest.com/features | Harvest |
| AL9 | https://clockify.me/features | Clockify |
| AL10 | https://toggl.com/track/features/ | Toggl Track |
| AL11 | https://www.freshworks.com/freshservice/features/ | Freshservice |
| AL12 | https://www.freshworks.com/freshdesk/features/ | Freshdesk |
| AL13 | https://www.zendesk.com/service/ | Zendesk |
| AL14 | https://www.helpscout.com/ | Help Scout |
| AL15 | https://www.notion.com/product/docs | Notion docs and wikis |
| AL16 | https://docs.gitlab.com/ee/user/project/time_tracking.html | GitLab time tracking |

Not reachable (Not verified): ServiceNow (https://www.servicenow.com/products/itsm.html returned HTTP 403, a second page timed out), Height (https://height.app connection reset; whether the product is still offered is Not verified), Jira Plans / Advanced Roadmaps, Jira Work Management specifics, Jira Data Center specifics beyond the JSM plan page.

---

## 2. Capability-area matrix

Columns: Draqen spec = feature ids, build wave and unit tags; Classification = spec state; Code state per 1.4. Competitor cells cite sources. "Best alt." is the strongest competitor for that area among those fetched.

| # | Capability area | Draqen spec (F-ids, release phase) | Classification | Code state | Linear | Jira | Best alt. | Gap / comment |
|---|---|---|---|---|---|---|---|---|
| M01 | Issues core: types, keys, hierarchy, sub-issues, relations, comments (internal and external), attachments, history, templates, undo, bulk, multi-assignee | F04, F05; Phase 1; first release (`02-feature-catalog.md` B1 to B26; `14-discovery-questions.md` R3.1 to R3.5) | Owner-approved | Not implemented | Core concept (LN1 index: issues, parent and sub-issues, templates, delete and archive) | Core (JR3) | Jira for configurable types; Linear for speed | Multi-assignee and internal/external comments exceed Linear. Detail-level proposals inside F04 and F05 are not separately classified here. |
| M02 | Workflows, transitions, gates (validators), per-transition permissions | F06 (launch gate types `comment_required`, `pr_merged`; field requirements via F06b); Phase 1 (`14-discovery-questions.md` R4.1 to R4.5) | Owner-approved | Not implemented | Workflow states per team with categories; required-field gates not documented (`00-vision.md:4` says Linear lacks them; Not verified externally) | Customizable workflows (JR3); validators, conditions and post-functions are named in `01-benchmarks.md` but Not verified in JR3 | Jira; Plane lists "Workflows + Approvals" (AL1) | Draqen specifies a gate registry that is pluggable (`02-feature-catalog.md` C16). Graph workflow editor deferred (F06 out of scope, "Wave 3"). |
| M03 | Workflow approvals (approver gate, request approvals) | `02-feature-catalog.md` C9 (P2); `04-phases.md:30` Phase 3 | Deferred to a later release | Not implemented | Not verified | Approvals are a JSM and Jira workflow capability (JR1 lists change management; approval detail Not verified) | Plane per-transition approvers (AL1) | `14-discovery-questions.md` R4.3 recorded "approval not requested" for Phase 1. The deferral is preserved. |
| M04 | UAT approvals and test-case management | `04-phases.md:39` "Not scheduled"; R1.6 | Explicit non-goal | Not implemented | Not applicable | Marketplace apps (Not verified) | Not verified | Owner answer R1.6: no test-case management, no UAT approvals (UAT can be a status). Revisit only through a question (section 10, Q13). |
| M05 | Custom fields and field configuration (required, hidden, per team and issue type, customer-visible) | F06b; launch types text, number, date, select, user, checkbox; workspace and team layers (F06b:15) | Owner-approved | Not implemented | Linear docs index has no custom-field page; the Jira importer page says custom fields do not import (LN1, LN2). Native custom fields: Not verified | Custom fields, screens, field configurations (JR3) | Jira; Plane custom properties and custom work item types (AL1) | The remaining owner-listed field types (url, multiselect, multiuser, issue_ref, project_ref, file) are trimmed from launch (F06b:15); their unit and release are not specified. See rows M06 and M06b and contradiction C-09. The original F06-24 acceptance "all 12 types create/edit" was restored (RF C-102). |
| M06 | Convert/backfill, role defaults, lifecycle dialogs for fields | F06b `[later]` units F06-14, F06-15, F06-26 (F06b:16) | Deferred to a later release | Not implemented | Not verified | Jira has many field types (JR3, count Not verified) | Jira | Deferral preserved. |
| M06b | The six further owner-listed field types: url, multiselect, multiuser, issue_ref, project_ref, file (R5.1 lists twelve types) | `14-discovery-questions.md` R5.1 (answered); F06b:15 trims the launch slice to six types; F06-24 acceptance "all 12 types create/edit" | Missing specification | Not implemented | Not verified | Jira has many field types (JR3, count Not verified) | Jira | No unit and no release is named for the six types, so this is not a recorded deferral. Not cancelled. Q-31. |
| M07 | Formula and cascading fields | `04-phases.md:39` not scheduled; R5.1 "No formula, no cascading" | Explicit non-goal | Not implemented | Not verified | Cascading select exists in Jira (Not verified in a fetched page) | Jira | Owner answer says "kept out of schema until asked". |
| M08 | Roles, permissions, scoped grants, custom roles, external users, guests | F02, ADR-008; Phase 1 (`02-feature-catalog.md` A3, A10, A11 from the Nov 13 requirements) | Owner-approved | Partially implemented | Roles Admin, Member, Guest; all users admin on Free (LN12); private teams (LN1) | Permission schemes, project roles (JR3 "permissions and privacy controls"; scheme detail Not verified) | Jira | Code: `internal/platform/authz` engine, `authz_epochs` table and `visibility` exist; no roles, members or grants tables. Custom roles gated to Plus (`16-editions-and-plans.md:10`, plan table is a proposal). |
| M09 | Issue security levels (restricted issues) | S1, F22 part C; plan Plus and above (`16-editions-and-plans.md:70`) | Owner-approved | Not implemented | Not verified | Work item security schemes and levels (JR5) | Jira | Catalog S1 priority P1. |
| M10 | SSO (OIDC, native SAML SP), local login with TOTP, magic link, SAML SLO | F01 (F01:26) | Owner-approved | Not implemented | SAML on Enterprise (`16-editions-and-plans.md` records Linear's plan table; LN1 lists SAML and SCIM pages) | SAML and SSO (JR3) | Jira, Linear parity | Draqen also lists WebAuthn and passkeys as out (D-F01-9, F01:26). |
| M11 | SCIM provisioning | Referred to from F01:26 ("other feature"), F02:29 ("F03 auth and security"), `04-phases.md:30` Phase 3, `16-editions-and-plans.md` Enterprise; F19:30 lists SCIM as not in v1 for F19 | Missing specification | Not implemented | SCIM page exists (LN1) | Not verified | Linear | No feature doc owns SCIM although group sources `scim` exist in F02 enums (F02:714). Contradiction C-08. |
| M12 | Projects, milestones, project updates, dependencies, templates, roadmap and share links | F10; Phase 2; first release (`14-discovery-questions.md` R6) | Owner-approved | Not implemented | Projects, milestones, priority, status, labels, dependencies, templates, graph (LN1) | Epics and Plans (Plans: Not verified) | Linear | Project statuses are category-based, owner direction (PST-1, batch 27). |
| M13 | Initiatives with several parents and projects in several initiatives | F10 4.1, 4.2; ADR-015 section 13; `ui/planning.md` 4a; GA tier, off by default | Owner-approved | Not implemented | Initiatives and sub-initiatives (LN1) | Plans initiative level (Not verified) | Linear | Detail in section 6. Mock lags the decision. |
| M14 | Cycles (sprints), auto-create, rollover, capacity, burndown, velocity | F11; Phase 2 (R6.2) | Owner-approved | Not implemented | Cycles (LN1) | Sprints (JR3 agile reports named in `01-benchmarks.md`; Not verified) | Linear for cycle automation; Jira for scrum depth | Draqen cycle capacity is per member versus estimate; time-off aware capacity not specified (see section 4). |
| M15 | Releases and versions (affects and fix release), release notes | F11; Phase 2 (R1.6) | Owner-approved | Not implemented | Releases on Business and Enterprise (LN10) | Versions, components (JR3 named in `01-benchmarks.md`) | Jira | Jira's "Version" is an alias of "Release" in Draqen (`glossary.md`). |
| M16 | Release pipelines, Pulse, team permission defaults (Linear parity extras) | F11-32, F11-33, F17-U46, F17-U47, F03-36; after first release (GAP-2, batch 27) | Proposed / awaiting owner approval | Not implemented | Pulse and release pipelines exist (LN1, LN10) | Not applicable | Linear | Autopilot picks recorded as awaiting owner (`features/DECISIONS-ANSWERED.md:503`). |
| M17 | Views, filters, saved views, query language (AST and text), display options | F07, F08; Phase 1 (R5.3 to R5.5) | Owner-approved | Not implemented | Custom views, filters, display options (LN1) | JQL (named in `01-benchmarks.md`; Not verified in the fetched Jira pages) | Jira for query depth; Linear for views UX | Two-way builder and text query are specified. |
| M18 | Full-text search, command menu prefix search | F07 (F5, F9 ids); Phase 1 | Owner-approved | Not implemented | Search (LN1); prefix search recorded in `07-linear-deep-dive.md` | JQL (named in `01-benchmarks.md`) | Linear | |
| M19 | Semantic search, embeddings, duplicate detection, triage suggestions, reply drafts | `02-feature-catalog.md` F6, K1 to K4; `14-discovery-questions.md` R7.4; Phase 4 | Missing specification | Not implemented | Triage Intelligence on Business and Enterprise (LN5) | Atlassian Intelligence named on JSM page (JR1) | Linear, JSM | Owner answered the list; the order is "to be set later" (R7.4); no feature document or units exist (DR AIX-3), so this is not a release deferral. |
| M20 | Boards, swimlanes, timeline, dependency graph | F08; Phase 1 and 2 (R5.4) | Owner-approved | Not implemented | Board layout, timeline (LN1) | Boards, swimlanes (JR3 named in `01-benchmarks.md`) | Jira for swimlane and WIP configuration | WIP limits are catalog F7 (P2); not located as a unit in F08 (Not verified). |
| M21 | Calendar layout | `04-phases.md:39` not scheduled; R5.4 "Calendar not requested" | Explicit non-goal | Not implemented | Not verified | Not verified | ClickUp (Not verified) | See Q13. |
| M22 | Keyboard-first speed, command menu, optimistic UI, performance budget | `08-keyboard-shortcuts.md`, `15-performance-budget.md`, F26; R2 principle "speed is the product" | Owner-approved | Not implemented | Benchmark (`07-linear-deep-dive.md`) | Slower, configurable (benchmark view) | Linear | Mock demonstrates the keymap (Mock-only for feel). Keys of batch 33 are proposals awaiting owner (`features/DECISIONS-ANSWERED.md:576`). |
| M23 | Deterministic automation rules (triggers, conditions, actions, schedules, incoming webhooks, run history, dry run) | F18, `09-automation-rules-and-loops.md` Layer 1; engine core Phase 1 and 2 (R7.1 to R7.3) | Owner-approved | Not implemented | Linear has predefined condition and action Triage Rules (LN5) and agent-driven Automations, formerly Loops (LN6) | Automation rules (JR3 "automation") | Jira | Draqen ten triggers and nine actions at launch (F18:11). Rules run after commit from the outbox. Outbox and jobs exist in the platform kit. |
| M24 | AI agents and Loops (natural-language automations, budgets, templates, run history) | F18 section 9.6, F18-30 to F18-36; `02-feature-catalog.md` C11 to C14, N1 (P3); Phase 4; entitlements `ai`, `ai_byo_key`, `loops` | Proposed / awaiting owner approval | Not implemented | Automations (formerly Loops), Linear Agent, cloud coding agent, agent platform (LN6, LN11, LN1) | Rovo and agents named on the Jira page (JR3) | Linear | Kept separate from deterministic rules by `09-automation-rules-and-loops.md`. Proposal status from PAR-3 (`features/DECISIONS-ANSWERED.md:478`). Section 7. |
| M25 | REST API, OpenAPI, idempotency, pagination, rate limits, error model | F19, F28, `12-api-conventions.md`; API v1.0.0 slices (R2-X5) | Owner-approved | Partially implemented | GraphQL API (`07-linear-deep-dive.md`) | REST v3 (JR8) | Jira (REST) | Code: idempotency, rate limit, router, problem errors in the platform kit; two paths, `/health` and `/version`, are defined in the API contract; no server binary is wired (the entry point is empty), so no endpoint runs. GraphQL is an explicit non-goal in F19 and F28. |
| M26 | Webhooks (signed, retries), incoming webhooks, API keys, OAuth apps with actor authorization | F19; slices a, b, c (OAuth is slice b, flag off) | Owner-approved | Not implemented | Webhooks, OAuth 2.0 with actor authorization (`07-linear-deep-dive.md`) | Webhooks, OAuth (JR8; Not verified in detail) | Linear | All off by default (F19:22). |
| M27 | SDKs (JS, Python, Go), `dq` CLI, MCP server, API explorer, mock server | F28 (F28a, b, c) | Owner-approved | Not implemented | TypeScript SDK; MCP server (LN11) | Not verified | Linear, Plane (MCP server, AL2) | MCP is off by default and read tools first (D-05). Section 7. |
| M28 | Git integration (GitHub, GitLab, Bitbucket), Slack, Teams, email notifications | F20, F17; Phase 1 and 2 (R6.3, R6.5) | Owner-approved | Not implemented | GitHub, GitLab, Slack, Teams, Sentry (LN1) | Bitbucket, Slack, Teams (not fetched; Not verified) | Linear | Create PR from Draqen is deferred (F20:15). |
| M29 | Code review inside the tracker (Reviews list, diff, merge, AI guide) | F29; levels off, list, full, full_ai (owner decision, F29 1.1); P1 and P2 | Owner-approved | Not implemented | Reviews (LN1) | Not applicable | Linear | AI level C is Phase 3 to 4 and plan placement is a proposal (`16-editions-and-plans.md` F29 amendment). |
| M30 | Import (Linear, Jira, CSV, GitHub Issues) and export | F21; adapters staged, see section 5 (R13.1, R13.2) | Owner-approved | Not implemented | Importers: Jira, GitHub Issues, Asana, Shortcut, Linear, CLI (LN3) | Jira CSV import including worklogs (JR6) | Plane (AL2), YouTrack continuous import (AL3) | Section 5. |
| M31 | Two-way sync with Linear and Jira | F21 sync; first release inbound one-way; two-way flag after first release (F21:24) | Deferred to a later release | Not implemented | Jira sync after import (LN2) | Not applicable | Linear | Conflict with the owner answer "built now" (C-04). |
| M32 | Inbox, notification preferences, snooze, reminders, realtime push | F17; hybrid realtime (batch 1) | Owner-approved | Not implemented | Inbox, notifications (LN1) | Notifications | Linear | Realtime floors per plan are a proposal (`16-editions-and-plans.md`, "PROPOSAL, unverified"). |
| M33 | Dashboards, widgets, scheduled reports, share links, BI access | F23; nine widget types (R10.1 to R10.4) | Owner-approved | Not implemented | Insights on Business and Enterprise; Dashboards on Enterprise (LN10) | Dashboards and gadgets (Not verified in fetched pages) | Jira, Linear | Dashboards on Free in Draqen versus Enterprise-only in Linear (`16-editions-and-plans.md:62` and `:74`). |
| M34 | Documents (project, team, cycle docs; versions; lock mode; optional live co-editing) | F12; Phase 2; owner decisions of Nov 19 (collab off by default, add-on) | Owner-approved | Not implemented | Documents (LN9) | Confluence pages, whiteboards, databases, real-time editing, page analytics (JR10) | Confluence, Notion (AL15) | Documents are internal only in v1; no whiteboards or databases (F12 out of scope). The old vision non-goal was superseded by the owner brief of Stage 1 (RF C-001). |
| M35 | Knowledge base (internal, customer, public site, deflection, translations, review flow) | F13; Plus and above (D-F13-1); Phase 2 (`04-phases.md`; the F13 header said Phase 3 until RF C-020) | Owner-approved | Not implemented | Not verified (Linear docs index lists no KB) | Knowledge management in JSM, Confluence (JR1, JR10) | JSM with Confluence; Zendesk (AL13) | Customer-facing sharing is KB only; documents are internal. |
| M36 | Customer service desk: customers, contacts, tiers, health, requests, queue, macros, canned replies, CSAT, email channel, portal shell | F14, F16; Phase 1 and 2 (R1.2, R1.3, R1.5) | Owner-approved | Not implemented | Customer requests, Asks, Zendesk and Intercom integrations (LN7, LN8) | JSM customer portal and request types (JR1, JR7) | Zendesk, Freshdesk (AL12, AL13) | Section 3.3. Voice and chat channels out of scope (F16:21). |
| M37 | SLA policies, business-hours calendars, escalations, pause rules | F15; first release (R1.5, R8.2) | Owner-approved | Not implemented | SLA page not found in the docs index (LN1) | JSM SLAs (named in `01-benchmarks.md`; Not verified in JR1) | Freshdesk multiple SLA policies (AL12), YouTrack Helpdesk SLAs (AL3) | Plan placement conflicts (C-03). |
| M38 | Time tracking: worklogs, estimates, remaining, billable flag, customer-visible, rollups, time widgets | F05b (U10, U21), F23; Pro and above | Owner-approved | Not implemented | No time-tracking page in the docs index (LN1); native support Not verified | Native time tracking always on in Jira Cloud (JR4) | Tempo, Harvest, Clockify | Section 4. |
| M39 | Timers, timesheets, approvals, rates, budgets, invoicing | Not specified | Missing specification | Not implemented | Not verified | Tempo Timesheets (AL7) | Harvest, Clockify (AL8, AL9) | Section 4. |
| M40 | Audit log (hash chain, anchors, SIEM sinks), retention, legal hold, workspace export | F22 parts A and B; audit Phase 2 (R9.2) | Owner-approved | Partially implemented | Audit log on Enterprise (LN10) | Audit (named in `01-benchmarks.md`) | Jira | Code: tables `audit_log`, `audit_payloads`, `audit_chain_heads`, `audit_anchors`, sealing migration; no endpoints. Legal hold text conflicts (C-07). |
| M41 | Multi-tenancy, row-level security, tenant keys, entitlements and plans, licences, usage meters, billing | F03, F25, F27, ADR-013; plan table is a proposal (`16-editions-and-plans.md` title) | Owner-approved | Partially implemented | SaaS only (`06-competitor-analysis.md`) | Cloud and Data Center (JR1 for JSM plans) | Plane self-host (AL1) | Code: forced RLS on tenant partitions, `tenantkms`, `plans`, `plan_entitlements`, `licences`, `usage_*` tables. No workspace or member tables. Plan values are proposals except decided rows. |
| M42 | Self-hosting and editions (cloud stack, on-prem, standalone mode, embed in a host) | F27, F01 standalone, ADR-003, ADR-005; R12 | Owner-approved | Partially implemented | None (SaaS) | Data Center for JSM (JR1) | Plane (self-host and cloud, AL1) | `draqen-api/deploy` exists; deployment not verified end to end (Not verified). |
| M43 | Translation and glossary (UI strings, content translation, reply preview) | F24; O1 to O3 (Nov 13 requirements) | Owner-approved | Not implemented | Not verified | Not verified | Zendesk (Not verified) | Plus and above (proposal table). |
| M44 | Archive tiering of old issues | F30; after first release (batch 13) | Deferred to a later release | Not implemented | Not applicable | Not applicable | Not applicable | Units F30 (18 units) are not counted. |
| M45 | Templates, blueprints, terminology, settings inheritance, draft/publish config, config as code | F03, `02-feature-catalog.md` A13, B24, P3, X1; R9.1 | Owner-approved | Not implemented | Templates (LN1) | Not verified | Plane project templates with states, workflows and automation (AL1) | Config as code is gated to Plus in the proposal table. |
| M46 | Triage and intake (triage inbox, Asks-style intake, web forms) | F09, F16 intake sources; B13 | Owner-approved | Not implemented | Triage; Asks on Business and Enterprise (LN5, LN8) | JSM portal (JR1) | Plane Intake email and forms (AL1) | Anonymous forms are not requested (R1.5) and listed not scheduled. |
| M47 | Mobile and offline: responsive web, PWA, offline read cache and queued writes | `ui/responsive-pwa.md`, `02-feature-catalog.md` Q1 (P2); R2.4, R9.5 | Owner-approved | Not implemented | Native apps exist (LN1 "Download Linear") | JSM mobile app (JR1) | Linear | Native mobile apps are a non-goal for now in `00-vision.md:17`. |
| M48 | Native mobile and desktop apps | `00-vision.md:17` "Mobile native apps" non-goal | Explicit non-goal | Not implemented | Linear apps (LN1) | JSM mobile app (JR1) | Linear | Mock row only. Revisit by question (Q14). |

---

## 3. Customer service management versus full ITSM

### 3.1 The boundary, from the docs
What Draqen specifies is a **customer service desk on the same data as engineering work**, not an ITIL service-management suite:
- **Customers (F14, features/F14-customers.md)**: customer organisations, contacts (one organisation per contact), verified domains, tiers and contracts, health score, customer requests with demand and revenue ranking, merge, CSV import and CRM connectors (Salesforce and HubSpot launch connectors per D-F14-5), visibility modes, currency conversion, and the customer-facing shell (My tickets, New ticket, Knowledge base, Organisation, Profile) with the customer ticket page (F14 1.2).
- **SLA (F15, features/F15-sla-calendars.md)**: versioned policies, three metrics (triage, first response, resolution), business or calendar time, calendars and holidays, pause rules, escalations (notify, set priority, reassign, run a rule), overrides, reports, customer-visible due time (F15 section 1).
- **Support desk and email (F16, features/F16-support-desk-email.md)**: SLA queue, claim, collision warning, composer with canned responses and macros, ticket merge, CSAT (default off), two-way email (SES, IMAP, SendGrid, Mailgun), intake sources email, form, Slack, api. Out of scope: voice and chat channels, Gmail and Graph API inbound, anonymous forms, Teams intake (F16:21).
- **Knowledge base (F13, features/F13-knowledge-base.md)**: internal, customer and public audiences, deflection, article review flow.
- **Cross-cutting**: internal versus external comments, security levels, customer-visible worklogs, translation, rules and webhooks.

The owner brief of Stage 1 (Dec 4 2026) confirms the full customer service desk as a long-term capability (existing release deferrals kept), and `00-vision.md` was corrected accordingly (`REVIEW-FIXES.md` C-001 to C-003); the owner answers R1.2 and R1.5 (`14-discovery-questions.md`) approve the customer service desk as well. What the brief does not state is the boundary to ITSM practices: no document defines incident, problem, change, configuration or asset processes, so each ITSM process is evaluated separately below as a Missing specification, not as a non-goal.

### 3.2 ITSM processes (each evaluated separately)
| # | ITSM area | What Draqen specifies | Classification | Code state | JSM | Freshservice | ServiceNow | Comment |
|---|---|---|---|---|---|---|---|---|
| I01 | Full ITSM service desk as a bundle | Before the correction `00-vision.md:16` listed "full ITSM service desk" as a non-goal "for now"; the line was superseded by the owner brief of Stage 1 (Dec 4 2026, `REVIEW-FIXES.md` C-001 to C-003); `02-feature-catalog.md:87` G5 Service desk/portal is rank P3 (a parity rank, not a schedule) | Missing specification | Not implemented | JSM markets request, incident, problem, change, asset, configuration, knowledge management (JR1) | Incident, change, problem, asset, CMDB, service catalog, on-call (AL11) | Not verified | The customer service desk is confirmed; whether and which ITSM practices (the rest of this table) belong to Draqen is not stated: owner question Q1 (RF Q-01). Historical note: this row was first written as an Explicit non-goal before the vision text was corrected. |
| I02 | Request management (customer tickets, portal, queue, assign, reply) | F14, F16 | Owner-approved | Not implemented | Request management and portal (JR1) | Omnichannel support, portal (AL11) | Not verified | This is the customer service desk core. |
| I03 | Request types and per-type request forms | Not specified. F16 forms are a source (`kind form`, authenticated only, F16:569); issue types exist (catalog B22) | Missing specification | Not implemented | Request types categorise customer requests (JR7) | Service catalog (AL11) | Not verified | Whether a customer ticket form varies by issue type is not stated. Q3. |
| I04 | Incident management (record, impact and urgency, major incident, swarming, postmortem) | Not specified. The word "incident" appears only in operations, security-level and incident-mode wording (F27, S1, F05 kill switch) | Missing specification | Not implemented | Incident swarming, alerts, postmortems, problem tickets (JR2) | Incident management, major incident management (AL11) | Not verified | Building blocks that exist in specs: issue types, priority, SLA, rules, incoming webhook trigger (F18), relations. No incident-specific model. |
| I05 | Alert intake and aggregation | Not specified. Incoming webhooks create rule runs (F18), not alerts | Missing specification | Not implemented | Centralize alerts (JR2) | Not verified | Not verified | |
| I06 | On-call schedules, rotations, escalation to people, paging | Not specified | Missing specification | Not implemented | On-call capabilities (JR2) | On-call management with automated escalations (AL11) | Not verified | SLA escalations (F15) notify or reassign; they are not on-call. Linear triage responsibility is a rotating owner for triage (LN5) and is covered by Draqen triage specs only as intake (Not verified for rotation). |
| I07 | Problem management (problem record, linked incidents, root cause, known error, workaround) | Not specified. Issue relations exist (blocks, relates, duplicate) | Missing specification | Not implemented | Group incidents to problems, root-cause analysis, workarounds (JR1) | Problem management with linked incidents and timeline root cause (AL11) | Not verified | |
| I08 | Change management and change enablement (change types, risk, CAB, change calendar, approvals) | Not specified. Workflow approvals are C9 (below) | Missing specification | Not implemented | Change management with development-tool context (JR1) | Change management with risk and impact (AL11) | Not verified | Building blocks: gates (F06), git links (F20), releases (F11). F11 declares release approvals and deployment tracking out of scope. |
| I09 | Approvals as a mechanism (single or multi approver, approver gates) | `02-feature-catalog.md` C9 (P2), `04-phases.md:30` Phase 3; discovery R4.3 "approval not requested" for Phase 1 | Deferred to a later release | Not implemented | Approvals within JSM change and request flows (JR1; detail Not verified) | Change approvals (AL11; detail Not verified) | Not verified | Also referenced: customer admin approvals of pending members (F14 line 23, `customer.org.member.manage`), which is membership, not request approval. |
| I10 | CMDB and configuration management (items, relationships, dependency mapping) | Not specified | Missing specification | Not implemented | Configuration management with service dependencies (JR1) | CMDB with automated discovery, dependency mapping (AL11) | Not verified | The words CMDB and configuration item do not occur in the docs. |
| I11 | Asset management (inventory, ownership, lifecycle) | Not specified (hits for "asset" in the docs refer to files and static assets) | Missing specification | Not implemented | Asset management (JR1) | IT Asset Management (AL11) | Not verified | |
| I12 | Service catalogue and request fulfilment (catalogue items, fulfilment workflows, approvals per item) | Not specified | Missing specification | Not implemented | Service request management, request types (JR1, JR7) | Service catalog and self-service portal (AL11) | Not verified | Workflows per issue type (catalog C15) and rules could realise parts; no catalogue concept. |
| I13 | Knowledge management for support (article linked to tickets, deflection, insert in reply) | F13: deflection while typing a ticket, insert link or excerpt in the composer, internal articles searchable from the composer, create article from a no-result query | Owner-approved | Not implemented | Knowledge management with self-service and deflection (JR1) | Knowledge management (AL11) | Not verified | "Create article from a resolved ticket" is not specified (Not verified in F13). |
| I14 | SLA management | F15 | Owner-approved | Not implemented | SLAs named in the JSM context (`01-benchmarks.md`; Not verified in JR1) | Not verified | Not verified | Operational level agreements and underpinning contracts are not specified (Missing specification, part of I01). |
| I15 | Employee-facing service desks (IT, HR, facilities as separate service projects) | Not specified; teams and blueprints exist (F03) | Missing specification | Not implemented | Use cases HR and business teams (JR1 lists Customer Service, HR, Business Teams) | Enterprise Service Management (AL11) | Not verified | |
| I16 | Public service status page and incident communication to customers | Not specified. F27 mentions an operator status page for disaster recovery steps only | Missing specification | Not implemented | Not verified | Not verified | Not verified | |

### 3.3 Customer service management (CSM) coverage
| # | Capability | Draqen spec | Classification | Code state | Zendesk / Freshdesk / Help Scout / JSM CSM | Comment |
|---|---|---|---|---|---|---|
| S01 | Shared queue, claim, round-robin, collision warning | F16 | Owner-approved | Not implemented | Freshdesk shared inboxes (AL12); Help Scout shared inbox (AL14, detail Not verified) | |
| S02 | Macros and canned responses | F16 | Owner-approved | Not implemented | Not verified in fetched pages | Canned is Pro, CSAT Plus in the proposal table. |
| S03 | Email channel with threading, bounces, loop protection | F16 | Owner-approved | Not implemented | Not verified | SES, SMTP, SendGrid, Mailgun outbound; IMAP and SES inbound. |
| S04 | Voice and chat channels | F16:21 out of scope (voice and chat) | Explicit non-goal | Not implemented | Zendesk lists voice (AL13); Freshdesk lists multichannel (Not verified detail) | Evaluation EB-21. |
| S04b | SMS | R6.3 "No SMS" (a notification channel answer, `14-discovery-questions.md:65`); `04-phases.md` Not scheduled lists SMS | Explicit non-goal | Not implemented | Not verified | Revisitable by question (Q13); the discovery answer concerns notification channels, not a support intake channel. |
| S04c | Social channels and WhatsApp | No document or owner answer found that excludes them (F16:21 names only voice and chat) | Not verified | Not implemented | Not verified | Whether they are wanted is open; see EB-21. |
| S05 | SLA with business hours and escalations | F15 | Owner-approved | Not implemented | Freshdesk multiple SLA policies and time or event automations (AL12) | |
| S06 | CSAT surveys | F16, default off, per workspace or team (R1.5) | Owner-approved | Not implemented | Freshdesk CSAT metrics (AL12) | |
| S07 | Customer portal, My tickets, organisation view | F14 customer shell | Owner-approved | Not implemented | Freshdesk customer portal (AL12) | Custom-domain portal is later (F14 1.4). |
| S08 | Customer organisations, tiers, health, revenue demand | F14 | Owner-approved | Not implemented | Not verified | Linear customer requests are the closest benchmark (LN7). |
| S09 | AI assistance (reply drafts, deflection, triage) | R7.4 ("Phase 4 order to be set later"; AI scope stays pending, DR AIX-3) | Missing specification | Not implemented | Freddy AI (AL12), Help Scout Copilot (AL14), Zendesk AI (AL13) |  |
| S10 | Multilingual tickets and translate-my-reply | F24 (O4 P3 in catalog) | Owner-approved | Not implemented | Freshdesk multilingual conversations (AL12) | |

### 3.4 Questions for the owner (ITSM and CSM)
See section 10: Q1, Q3, Q4, Q9, Q16.

---

## 4. Time tracking

Specified in `features/F05-issue-detail-collaboration.md` (worklogs) and `features/F23-dashboards-analytics.md` (time widgets). Entitlement `time_tracking`, Pro and above (F05:20, `16-editions-and-plans.md:17`). The units F05-U10 (worklogs and duration parser) and F05-U21 (UI) are in slice b, counted for the first release (F05:30). The long-term commitment is confirmed by the owner brief of Stage 1 (Dec 4 2026); the owner answers confirm the Worklog tab (R3.5) and the time widget (R10.2).

| # | Sub-feature | Draqen spec | Classification | Code state | Jira native | Tempo | Harvest | Clockify | Toggl | Linear | Others |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T01 | Log time on an issue (seconds 1 to 604,800, start date, description) | F05 RULE-50 (F05:1024) | Owner-approved | Not implemented | Log work, always enabled in Jira Cloud spaces (JR4) | Log time in Jira (AL7) | Timesheets (AL8) | Timer and manual entry (AL9) | Not verified | No time-tracking page in the docs index (LN1); native support Not verified | GitLab estimate and spent (AL16) |
| T02 | Duration input (`1h 30m`, `1.5h`, `1d`) and shortcut `W` | F05 RULE-52; `time_tracking.hours_per_day` default 8 | Owner-approved | Not implemented | Working hours per day and time display format configurable (JR4) | Not verified | Not verified | Not verified | Not verified | Not verified | |
| T03 | Original estimate, remaining estimate, auto or manual remaining, time-spent rollups to parents | F04 fields; F05 RULE-50, RULE-53; E12, E13 | Owner-approved | Not implemented | Original and remaining estimate (JR4) | Not verified | Not verified | Not verified | Compare estimated and actual time (AL10) | Estimates scale only (LN1 estimates page; no time) | GitLab estimate (AL16) |
| T04 | Billable flag with workspace default | F05 RULE-50 (`time_tracking.billable_default`, `is_billable`); Jira import sets false (F21:1315) | Owner-approved | Not implemented | Not verified | Capture billable hours in Jira (AL7) | Track billable (AL8) | Billable hours (AL9) | Track billable minutes (AL10) | Not verified | ClickUp billable flag (AL6) |
| T05 | Customer-visible worklogs | F05 RULE-51, setting `estimates.customer_visible_worklogs`, atoms `worklog.read.customer`, `worklog.visibility.set` | Owner-approved | Not implemented | Not verified | Not verified | Not verified | Not verified | Not verified | Not applicable | Draqen-specific |
| T06 | Worklog permissions and own-only edit | F05 section 4 table (`worklog.read`, `create`, `edit`, `delete`, `visibility.set`; own_only for most roles) | Owner-approved | Not implemented | Grant log-work permission to users, groups, roles (JR4) | Approvals by team (AL7) | Control who sees cost rates (AL8) | Roles (AL9) | Not verified | Not applicable | |
| T07 | Time reports and widgets (logged by user, by project, billable split) | F23 rollup `daily_time_stats`; widget type "time" (R10.2) | Owner-approved | Not implemented | Burn-up and time-spent reports are Tempo features (AL7); Jira native reports Not verified | Burn-up, time spent reports (AL7) | Reports (AL8) | Reports (AL9) | Reports (AL10) | Not applicable | |
| T08 | Time per person visible to anyone with analytics access for the team | D-F23-9, owner decision batch 7 | Owner-approved | Not implemented | Not verified | Team roll-ups (AL7) | Not verified | Not verified | Not verified | Not applicable | |
| T09 | Events, webhooks and API for worklogs | F05 events `worklog.created/updated/deleted`; F19 model `Worklog`; endpoints `/v1/issues/{id}/worklogs`, `/v1/worklogs/{id}` | Owner-approved | Not implemented | REST API (JR8; worklog endpoints Not verified) | Not verified | API (AL8 lists developer docs) | Not verified | Not verified | Not applicable | |
| T10 | Import of worklogs from Jira | F21 mapping `worklog.worklogs[]` to `worklogs`, `is_billable=false`, sum mismatch warning (F21:1308, F21:1315) | Owner-approved | Not implemented | Jira CSV import accepts worklog entries, in seconds (JR6) | Not applicable | Not applicable | Not applicable | Not applicable | Jira importer does not list worklogs (LN2) | |
| T11 | Export of worklogs (workspace export, view export) | F21 RULE-55 per-entity files; worklogs not named | Missing specification | Not implemented | Not verified | Not verified | Not verified | Not verified | Not verified | Not applicable | The export file list should name worklogs. |
| T12 | Timers (start, stop, running indicator, idle prompt) | Not specified (only SLA timers exist) | Missing specification | Not implemented | Not verified | Not verified | Timer (AL8) | Timer, auto tracker, kiosk (AL9) | Automated tracking, online timer (AL10) | Not applicable | ClickUp one-click timers (AL6) |
| T13 | Timesheets (weekly or calendar entry views, copy last week) | Not specified | Missing specification | Not implemented | Not verified | Timesheets (AL7) | Timesheets (AL8) | Timesheet, calendar (AL9) | Timesheet reports (AL10) | Not applicable | |
| T14 | Timesheet submission, approval and period locking | Not specified (workflow approvals C9 are a different feature) | Missing specification | Not implemented | Not verified | Approvals, roll up by team (AL7) | Review and lock a whole week (AL8) | Approval (AL9) | Not verified | Not applicable | ClickUp approve, lock (AL6) |
| T15 | Billable rates and cost rates (per person, project, customer) | Not specified | Missing specification | Not implemented | Not verified | Costs, CapEx versus OpEx (AL7) | Rates, job costing (AL8) | Rates (AL9) | Time billing (AL10) | Not applicable | |
| T16 | Budgets (hours or amount) per project or customer with alerts | Not specified. Rules could alert on custom thresholds (F18) | Missing specification | Not implemented | Not verified | Budgeting insights (AL7) | Project budgets (AL8) | Budgeting (AL9) | Stay on budget (AL10) | Not applicable | |
| T17 | Invoicing and accounting integrations, expenses | Not specified. F25 invoices are Draqen's own subscription billing | Missing specification | Not implemented | Not verified | Not verified | Invoices, expenses (AL8) | Invoicing, expenses (AL9) | Invoice clients (AL10) | Not applicable | ClickUp timer to invoice (AL6) |
| T18 | Capacity planning with time off, resource scheduling | Cycle capacity per member versus estimate only (F11, R6.2); time off not specified | Missing specification | Not implemented | Not verified | Not verified | Forecast, time off (AL8) | Time off (AL9) | Capacity planning (AL10) | Cycle capacity in estimates (LN1 cycles) | |
| T19 | Audit and edit control (backdating limits, locked periods, edit history) | Not specified. `started_at` may not be more than one day in the future (RULE-50); no past lock | Missing specification | Not implemented | Not verified | Not verified | Timesheet lock (AL8) | Not verified | Not verified | Not applicable | |
| T20 | Customer time statements and billing reports | Not specified; only per-worklog visibility (T05) | Missing specification | Not implemented | Not verified | Not verified | Invoices from time (AL8) | Client billing and reporting (AL9) | Not verified | Not applicable | |
| T21 | Time rollup to epics and initiatives | Rollups to ancestors by trigger (F05 RULE-53); epic as issue type; initiative level not specified | Missing specification | Not implemented | Not verified | Not verified | Not verified | Not verified | Not verified | Not applicable | GitLab time tracking for epics, GA in 18.1 (AL16) |
| T22 | Integrations: payroll, browser extension, desktop or mobile timers | Not specified | Missing specification | Not implemented | Not verified | Not verified | Not verified | Desktop, mobile, 100+ integrations (AL9) | Windows and Mac apps (AL10) | Not applicable | |

Mock evidence: the mock has a Worklog tab on issue detail only (no timer or timesheet page). The tab is specified (R3.5), so it is not extra scope; any mock affordance beyond F05 RULE-50 to RULE-53 is not a requirement.

---

## 5. Jira and Linear migration fidelity

What F21 specifies (`features/F21-import-sync-export.md`): one importer engine used by an admin wizard and a CLI; source adapters; mapping with dry run (writes nothing, RULE-6), rollback with an impact token (RULE-24), incremental re-run keyed by hash (RULE-21), placeholders for users (RULE-11, RULE-12), re-hosted attachments (RULE-16), status history up to 100 entries per issue (option), a report zip with `summary.json`, `mapping.csv` and warnings (F21:142), counters `skipped_unsupported`, warnings such as `restricted_comment`, `unsupported_node`, and a quarantine security level `imported_unmapped`. Adapter scope: first release Linear (API key and OAuth), Jira Cloud, Jira CSV, generic CSV; after first release Jira XML (U38), GitHub Issues (U39), Jira Server/DC REST (U31, U34), compatibility CSV exports (U40) (F21:21, `build/SKIP-LIST.md` group "F21 later adapters").

| # | Data class | Draqen F21 spec | Classification | Code state | Linear importer or exporter | Jira CSV import or other importers | Fidelity and loss-report comment |
|---|---|---|---|---|---|---|---|
| X01 | Core issue fields (title, description, priority, estimate, dates, creator, assignee) | Mapped (F21 8.5.1, 8.5.2); title truncated at 250 characters with a warning (F21 8.5.1) | Owner-approved | Not implemented | Jira to Linear maps summary, description, assignee, creator, priority, estimate, due date, created date (LN2) | Not applicable | Draqen is richer on Jira (resolution, environment, security, versions). |
| X02 | Status history and transitions | Status changes only, option `import_status_history` default true, 100 per issue (F21:1319) | Owner-approved | Not implemented | Jira to Linear: status best-effort; history not listed (LN2) | Not applicable | The 100-entry cap is not reported as a loss (Missing specification, X02c). |
| X02b | Full field-by-field history | F21:28 "historical field-by-field history import except status history (option)" | Explicit non-goal | Not implemented | Not applicable | Not applicable | Whether the omission appears in the loss report is not specified (X02d). |
| X02c | Disclosure of status history truncated at the 100-entry cap | Not specified | Missing specification | Not implemented | Not applicable | Not applicable | No counter or warning is named for truncation. |
| X02d | Disclosure of field-by-field history that is not imported | Not specified (only `skipped_unsupported` counters for unsupported objects) | Missing specification | Not implemented | Not applicable | Not applicable | |
| X03 | Comments (internal and external, threads, authors) | Imported; Jira restricted comment becomes internal with warning `restricted_comment`; JSM public flag maps to external; Linear default internal (F21 8.5) | Owner-approved | Not implemented | Comments imported by Linear (LN2) | JR6 CSV: Not verified for comments | Thread depth: max 1, deeper flattened (F21 8.5.1). |
| X04 | Attachments and inline images | Re-hosted, `uploads.linear.app` fetched with the API key header (F21 8.5.1) | Owner-approved | Not implemented | Copied; oversize or blocked types become links; credentials needed for CSV import (LN2) | Not applicable | Failed copies reported in `attachments_ok` versus `attachments_expected` of `mapping.csv` (F21:142). |
| X05 | Relations (blocks, duplicate, relates), parent and sub-issues | RULE-19, RULE-20; `Epic Link` and `parent` to `parent_id` (F21 8.5.2) | Owner-approved | Not implemented | Parent and child kept; Epic becomes Project (LN2) | Not applicable | Jira link types mapped by name containing block or duplicate, else relates. |
| X06 | Worklogs | Imported, `is_billable=false`, sum compared with `timespent` (F21:1308, 1315) | Owner-approved | Not implemented | Not in the Linear mapping table (LN2) | CSV import supports worklogs (JR6) | Draqen goes beyond Linear's importer. |
| X07 | Custom fields | Mapped or created; type suggestions option to select, multi to multiselect, number, date, user, text; noise list skipped (F21 8.5.2) | Owner-approved | Not implemented | "Custom fields will not import to Linear" (LN2) | Not applicable | Draqen launch has six field types (C-09), so some Jira types need a fallback. Fallback behaviour is not specified (Missing specification). |
| X08 | Users, placeholders, watchers, mentions | Placeholders, claim by verified email, watchers to subscribers (RULE-11, RULE-12) | Owner-approved | Not implemented | Unmatched email: external user as author, not assignee (LN2) | Not applicable | No-email accounts cannot be matched. |
| X09 | Labels, components, versions, sprints | Labels merged by name, components created, versions to Releases, Sprint to Cycle (F21 8.5.2) | Owner-approved | Not implemented | Components to labels, type to label, labels (LN2) | Not applicable | |
| X10 | Projects, milestones, cycles from Linear | Mapped, completed cycles imported as completed (F21 8.5.1) | Owner-approved | Not implemented | Linear-to-Linear importer exists (LN3) | Plane imports teams, projects, work items, cycles (AL1) | |
| X11 | Linear initiatives import: project-to-initiative links | F21 RULE-20b, F21-U44, F21-U45; ANS W1B7-O4 (batch 36); when `planning.initiatives_enabled` | Owner-approved | Not implemented | Not applicable | Not applicable | A conflicting link is skipped with `initiative_project_link_skipped` and listed in the loss report (owner-approved, W1B7-O4). |
| X11b | Linear sub-initiative parent links imported as `initiative_relations`, no flattening, skip with `initiative_link_skipped` | F21 RULE-20a; ANS W1B7-H7 (batch 34) | Proposed / awaiting owner approval | Not implemented | Not applicable | Not applicable | The multi-parent model itself is owner-approved (W1B7-O1); this importer and its conflict handling were never answered. |
| X11c | Jira Plans initiative becomes an initiative row | INI-3 (batch 27 autopilot pick) | Proposed / awaiting owner approval | Not implemented | Not applicable | Jira Plans initiative becomes an initiative row (batch 27 pick) | Mapping of initiative status, priority, labels, saved views and lead team on import is not specified (Q-14). |
| X12 | Linear roadmaps, views, templates, SLA fields | Not imported, counted `skipped_unsupported` (F21:28, F21:1288) | Explicit non-goal | Not implemented | Not applicable | Not applicable | Draqen has equivalents for views and templates, so the loss is a fidelity gap to confirm (RF Q-13). |
| X12b | Linear documents and customer needs | Not imported, counted `skipped_unsupported` (F21:28); targets exist in Draqen (documents F12, customer requests F14), confirmed long-term capabilities | Missing specification | Not implemented | Not applicable | Not applicable | The owner brief of Stage 1 (Dec 4 2026) confirms documents and the customer service desk; whether Linear documents and customer needs should be imported into them is not specified (RF Q-13). Not cancelled. |
| X13 | Jira workflows, transitions, screens, schemes | Statuses mapped by name or category; workflow transitions are not imported and statuses are set directly (RULE-14) | Missing specification | Not implemented | Linear imports status best-effort (LN2) | Not applicable | No rule for importing Jira workflow definitions, validators or screens. Q5. |
| X14 | Jira permission schemes, project roles, issue security schemes | Issue security level to S1 level, unmapped to quarantine level `imported_unmapped` (F21:1376) | Owner-approved | Not implemented | Not applicable | Jira security levels (JR5) | Permission schemes and project roles: Missing specification. |
| X15 | Jira automation rules, filters, boards, dashboards | Not mentioned | Missing specification | Not implemented | Not imported (LN2) | Not applicable | |
| X16 | JSM request data (request participants, portal, SLA values, approvals) | `Request participants` and `SLA` fields skipped (F21:1320) | Explicit non-goal | Not implemented | Not applicable | Not applicable | Draqen recomputes SLAs; no history backfill (F15 D-F15-9). |
| X17 | Issue keys and links | `external_refs` with old keys aliased; `Draqen-Import-Job` header | Owner-approved | Not implemented | Issue key used in backlink or matched (LN2) | Not applicable | Jira key changes tracked from changelog (F21 8.5.2). |
| X18 | Rollback and re-run | Rollback with impact token and blocked edited items; incremental re-run (RULE-21, RULE-24) | Owner-approved | Not implemented | Imports deletable within 7 days; "Migrated" label (LN2) | Not applicable | Draqen rollback has no 7-day limit stated; blocked when edited. |
| X19 | Sync after import | Inbound one-way first; outbound and two-way after first release (F21:24, U32) | Deferred to a later release | Not implemented | Jira sync after API import; CSV import cannot sync (LN2) | Not applicable | See C-04 for the conflicting statement. |
| X20 | Jira Server and Data Center | REST adapter and export file (D-F21-3); units U31, U34 after first release | Deferred to a later release | Not implemented | Not verified | Not applicable | F21:28 lists the same adapter as out of scope (C-02). |
| X21 | Other sources: GitHub Issues, Asana, Shortcut, ClickUp, Notion, Confluence | GitHub Issues after first release; Asana, Trello, Monday adapters out of scope (F21:28) | Explicit non-goal | Not implemented | Linear: GitHub Issues, Asana, Shortcut, Linear, CLI (LN3) | Plane: Asana, Confluence, ClickUp, CSV, Jira, Linear, Notion (AL2) | Evaluation EB-16. |
| X22 | Export from Draqen | Workspace JSON plus attachments zip, view CSV, JSON, XLSX, scheduled export, redaction, security-level filtering (F21 1.2) | Owner-approved | Not implemented | Workspace CSV (named fields), view CSV capped at 250 (members) or 2,000 (admins), 12-hour link (LN4) | Not verified | Draqen specifies a richer, restricted-data-aware export. |
| X23 | Linear and Jira compatible CSV exports from Draqen (leave path) | F21-U40 after first release | Deferred to a later release | Not implemented | Not applicable | Not applicable | |
| X24 | Dry run and loss preview before cutover | RULE-6, report | Owner-approved | Not implemented | Not stated in LN2 | Not applicable | |

Loss reporting verdict: F21 specifies counters and warnings for unsupported items, a report zip and a downloadable mapping. It does not specify a single "what will be lost" summary page listing categories like workflows, permission schemes, automation or dashboards, because those are not in scope. The scope boundary should be written down per source (Q5, Q6).

---

## 6. Initiative hierarchy

### 6.1 What the owner approved
Classification applies to the decision as recorded in `features/DECISIONS-ANSWERED.md`. Details that the log marks as proposals are named in the note.

| Decision | Id and batch | Classification | Date | Note |
|---|---|---|---|---|
| Hierarchy Initiative above Project above Epic above Issue above Sub-issue; every level above Issue optional; Epic is an issue type of one team | HIE-1, batch 27 | Owner-approved | Nov 24 | Refinements HIE-2 (copy-once project, same-team rule, epics off by default) are autopilot picks awaiting owner (Proposed). |
| Initiatives are built, counted as tier GA, off by default (`planning.initiatives_enabled`) | INI-1, INI-2, batch 27 | Owner-approved | Nov 24 | "Flat, one level" and "fixed status set planned, started, completed, canceled" were part of these rows and are superseded (next two rows). |
| Flat (one level) initiatives; one initiative per project; Linear multi-initiative projects imported to the first; Linear sub-initiatives flattened | INI-3, batch 27 | Superseded decision | Nov 24 | Superseded Dec 2 and Dec 3 by O1, O3, O4. INI-3 was an autopilot pick, never owner-approved. |
| Initiatives must allow multiple parents (sub-initiatives, up to five levels, cycle-safe, tenant-scoped, visibility-filtered rollups) | W1B7-O1, batch 34 | Owner-approved | Dec 2 | |
| Evidence rule: no simplification without evidence; no Linear functionality removed or weakened | W1B7-O2, batch 34 | Owner-approved | Dec 2 | Drives Q17. |
| A project may belong to several initiatives; join table `initiative_projects`; never an initiative and one of its ancestors or descendants | W1B7-O3, batch 35 | Owner-approved | Dec 3 | |
| Rollups count the distinct set of projects; importer imports every link and skips conflicts; warning `multi_initiative` withdrawn | W1B7-O4, batch 36 | Owner-approved | Dec 3 | |
| Atom `initiative.project.manage`; deleting an initiative removes its links; restore does not re-link | W1B7-O5, batch 36 | Owner-approved | Dec 3 | |
| No `projects.initiative_id` column in production at all | W1B7-O6, batch 36 | Owner-approved | Dec 3 | |
| Initiative parity, first release: status, priority, labels, saved views; after first release: lead team, private initiatives | W1B7-O7, batch 36 | Owner-approved | Dec 3 | |
| Edge conflict: reject by default plus opt-in server-side `resolve` with dialog and toast | W1B7-P7, batch 37 | Owner-approved | Dec 3 | Request shape accepted in B39-6(d); undo of a resolve is after first release. |
| Initiative status names Proposed, Planned, Active, Completed, Canceled; default Planned | W1B7-P8, batch 37 | Owner-approved | Dec 3 | Replaces the INI-3 set. |
| One shared label set (`applies_to`) for project and initiative labels | W1B7-P9, batch 37 | Owner-approved | Dec 3 | Decided by the assistant on the owner's delegation; confirmed by B39-6(h). |
| Lead team and private initiatives in principle; `visibility` in (`workspace`, `team`) | W1B7-O8, batch 37 | Owner-approved | Dec 3 | "Yes if simpler, clearer and secure"; the visibility set is the assistant's design (Proposed). |
| Label groups, short ids `I-n`, initiative resources are required parity, after first release | W1B7-O9, batch 37; B39-6(e) | Owner-approved | Dec 3 | Timing and shape accepted in batch 39. |
| Issue labels attachable to an initiative (computed rollup, one label to one initiative, 20 per initiative); delete flow with Convert to a label; Promote to initiative; computed Initiative filter; no auto-created labels | B38-1 to B38-11, accepted B39-1 to B39-6 | Owner-approved | Dec 3 | After first release. Not a Linear parity item (verified in Linear's public schema, B38-9). |
| Depth counted including both ends (a root is level 1), a constant in v1 | W1B7-H1, batch 34 | Proposed / awaiting owner approval | Dec 2 | No closing row found. |
| Delete, archive and restore rules (H3), no plan gate on sub-initiatives (H5), API and UI shapes (H6) | W1B7-H3, H5, H6, batch 34 | Proposed / awaiting owner approval | Dec 2 | Parts later adopted by O5, B39-6. |

Classification for the matrix row M13: **Owner-approved** (code: Not implemented).

### 6.2 Do the documents agree?
Classification here is the state of the initiative claim made in that document.

| Document | Classification | Agrees? | Evidence |
|---|---|---|---|
| `features/F10-projects-roadmap.md` | Owner-approved | Yes, with stale words | F10:19 and sections 4.1 to 4.4 carry multi-parent, `initiative_projects` and the status set `proposed, planned, active, completed, canceled` (F10:940). F10:13 still reads "Status (6)" for project status and F10:19 tells the reader to read it as the category (C-10). |
| `features/F11-cycles-releases.md` | Owner-approved | Not affected | F11 puts initiatives out of scope; owned by F10. |
| `features/F23-dashboards-analytics.md` | Owner-approved | Not affected | F23 puts initiatives out of scope for dashboards; no initiative widget. Rollups are viewer-computed in F10 RULE-67. |
| `adr/015-work-hierarchy.md` | Superseded decision | Mostly; two stale passages | Status line and section 13 updated; lines 86 and 99 keep the batch 27 shapes (C-05). |
| `ui/planning.md` | Superseded decision | Mostly; one stale line | 4a.1, 4a.4, 4a.5 updated; line 79 says initiatives stay out of the full launch (C-06). |
| `features/F21-import-sync-export.md` | Owner-approved | Yes | RULE-20a, RULE-20b, F21-U44, F21-U45. |
| `02-feature-catalog.md` E5, `04-phases.md:33`, `glossary.md`, `11-data-model.md:109` | Owner-approved | Yes | Multi-parent and several initiatives recorded. |
| `data-model/04-planning-views-content.md` | Owner-approved | Yes | Status check (5.13), tables 5.15 and 5.16. |
| `draqen-mock-ui` | Mock-only behaviour | No | `pages/initiative-detail/page.jsx` removes a project from other initiatives when added elsewhere (single initiative) and the seed has `projectIds` only, no parents. Mock rows M-INIT-1 to M-INIT-10 are not built (`review/ui-design/MOCK-TODO.md`). Not a requirement. |
| `draqen-api` | Not implemented | Not applicable | No initiative table or module code. |

### 6.3 Contradictions on initiatives
See section 9 (C-05, C-06, C-10). They are reported, not fixed.

---

## 7. Extension platform, AI and MCP

| # | Item | Spec and source | Classification | Code state | Linear | Jira | Other | Comment |
|---|---|---|---|---|---|---|---|---|
| E01 | MCP server (remote, streamable HTTP, read tools first; write tools opted in per tool; off by default; consent screen) | F28 3.2, 8.9, U23, U26; D-05 (batch 15, "take your picks") | Owner-approved | Not implemented | MCP server, remote (LN11) | Not verified | Plane MCP server (AL2) | Draqen MCP is off per workspace and instance (R2-O3). |
| E02 | MCP dynamic client registration | D-16, built but off, instance flag | Owner-approved | Not implemented | Not verified | Not verified | | |
| E03 | MCP write tools, per-tool opt-in (new tools enter off) | F28c; ANS B15 D-05 | Owner-approved | Not implemented | Not verified | Not verified | | Slice c of F28. |
| E03b | MCP customer-visible writes (`save_comment_public`, `save_customer`) as a separate opt-in, and the presets `read_only` (default), `triage`, `support`, `full` | F28c; ANS B18 R2-O5 (batch 18, "take your picks") | Not verified | Not implemented | Not verified | Not verified | | The R2-O5 row mixes items it marks "(proposal)" with these two, which it does not mark; `DECISION-REGISTER.md` AIX-6 treats them as proposals. Whether the owner's pick covers them is unresolved: owner question Q-16. Not approved here. |
| E04 | Outbound MCP connectors (Draqen agents calling external MCP servers) | F28 9.5, F28-U48 to U50; PAR-3, after first release | Proposed / awaiting owner approval | Not implemented | MCP connectors in Automations (LN6) | Not verified | Plane agents with MCP connectors (AL2) | |
| E05 | OAuth 2.0 apps with actor authorization (user or app), client credentials, consent | F19b, flag off, P2 | Owner-approved | Not implemented | OAuth 2.0 with actor authorization (`07-linear-deep-dive.md`) | OAuth (JR8; Not verified) | | |
| E06 | Third-party app approvals and admin management | `16-editions-and-plans.md` Linear-aligned row (Pro and above) | Proposed / awaiting owner approval | Not implemented | Third-party app approvals (LN1) | Not verified | | Plan row is a proposal table entry; not a spec in a feature doc. |
| E07 | Marketplace or global app registry; hosted tool marketplace; third-party tool plugin API | F19:28 (D-F19-2), F28:23; D-19, R2-O10 | Explicit non-goal | Not implemented | Integration Directory (LN1) | Marketplace and apps (named in `01-benchmarks.md`: "marketplace-style apps"; Not verified) | | Catalog J6 "Apps/plugin framework" is P3 and is not specified in any feature doc; the non-goal covers v1. |
| E08 | In-product extension runtime for third-party code (custom UI panels, custom workflow functions, custom field types) | Not specified. Internal registries exist for gates (C16), actions, widgets | Missing specification | Not implemented | Agent platform and app manifests (`02-feature-catalog.md` J7; Linear app manifests, Not verified) | Not verified | | Needed if "Jira-class extensibility" is a goal; Q9. |
| E09 | Agent platform: third-party agents as assignees and delegates | `02-feature-catalog.md` N1 (P3); F29 1.4 boundary line | Proposed / awaiting owner approval | Not implemented | Agent platform with interaction guidelines (LN1, LN11) | Agents named on the Jira page (JR3) | Plane agents, triggers, scope (AL2) | Catalog items added from Linear docs (Nov 2026) are planner additions. |
| E10 | AI providers: Bedrock via IAM, BYO API key, pluggable; token budgets | `14-discovery-questions.md` R7.5 | Owner-approved | Not implemented | AI credits (LN12) | Not verified | YouTrack accepts OpenAI, Google or Anthropic APIs (AL3) | Plan allowance table rows are proposals (`16-editions-and-plans.md`). |
| E11 | AI triage suggestions, duplicate detection, natural-language search, reply drafts | R7.4; Phase 4 | Missing specification | Not implemented | Triage Intelligence (LN5) | Atlassian Intelligence (JR1) | Freshdesk Freddy AI (AL12) |  |
| E12 | Loops and agent automations: natural language, schedule or event, restricted actor, budget, versions, templates, run history | `09-automation-rules-and-loops.md` Layer 2; F18-30 to F18-36 | Proposed / awaiting owner approval | Not implemented | Automations (formerly Loops) (LN6) | Not verified | | Owner R7.4 gave the idea and asked to confirm the restricted-actor reading; units are autopilot. The doc still says "Loops"; Linear now says Automations (LN6). |
| E13 | AI guided code review and risk score | F29 RV11; entitlement `reviews_ai` (proposal) | Proposed / awaiting owner approval | Not implemented | Linear Reviews, Code Intelligence (LN1) | Not applicable |  |  |
| E14 | Cloud coding agent that writes and opens PRs | Boundary line in F29 1.4: reviews yes, cloud coding agent no | Explicit non-goal | Not implemented | Cloud coding agent (LN1) | Not applicable | | Conflicts with the evidence rule that all Linear functionality is required (W1B7-O2); see Q17. |
| E15 | Public SDKs and CLI | F28a, b | Owner-approved | Not implemented | TypeScript SDK | Not verified | | |

---

## 8. Evaluation backlog (proposals for evaluation, not decisions)

Nothing below is approved or scheduled. Each row records a competitor capability that Draqen does not yet specify (classification applies to Draqen's current state), why it may matter and the question to put to the owner. Rule D-B (W1B7-O2) says no Linear functionality is removed or weakened; items that are Linear functionality therefore need an explicit schedule or exception.

| # | Capability | Source | Why it matters | Suggested question | Classification (Draqen today) |
|---|---|---|---|---|---|
| EB-01 | Linear Intake: turn conversations and feedback into issues automatically | LN1 (Linear Intake page) | Direct Linear feature; fills the Asks and customer feedback loop | Should intake from conversations be required parity, and when? | Missing specification |
| EB-02 | Linear Agent (chat), Code Intelligence, Triage Intelligence | LN1, LN5, LN11 | Linear's current core pitch; Draqen has only a Phase 4 list | Which agent features are required parity under D-B? | Missing specification |
| EB-03 | Linear Automations naming and triggers (Slack message and emoji triggers, MCP connectors) | LN6 | Draqen docs still say Loops; naming parity and Slack message triggers | Rename to Automations in docs? Add Slack message trigger? | Missing specification |
| EB-04 | Linear cloud coding agent | LN1 | Delegate issue to an agent that opens a PR | Keep the boundary of F29 1.4 or reopen it? | Explicit non-goal |
| EB-05 | JSM request types with per-type forms | JR7 | Core of a service catalogue and portal | Do customer ticket forms vary by issue type? | Missing specification |
| EB-06 | JSM incident swarming, alert aggregation, on-call, postmortems | JR2 | Needed if Draqen serves operations teams | In scope long term? Which release? | Missing specification |
| EB-07 | JSM change management with development context and approvals | JR1 | Pairs with C9 approvals and git links | Add change enablement as a defined process? | Missing specification |
| EB-08 | JSM Assets and Configuration management; Freshservice CMDB with discovery and dependency mapping | JR1, AL11 | Required for asset-centric ITSM | In or out? | Missing specification |
| EB-09 | Freshservice service catalogue and on-call with major incident management | AL11 | Complete ITSM suite shape | In or out? | Missing specification |
| EB-10 | Timesheet approval and period locking | AL7, AL8, AL6 | Billing and payroll integrity | Required with time tracking? | Missing specification |
| EB-11 | Timers with idle prompt, auto tracker, kiosk | AL9, AL10, AL6 | Capture rate; entry friction | Add timers (T12)? | Missing specification |
| EB-12 | Billable and cost rates, budgets and alerts, invoices, expenses | AL8, AL9, AL10 | Professional-services and agency use | Which of these, and are invoices generated in Draqen or exported? | Missing specification |
| EB-13 | Capacity planning with time off | AL10, AL9, AL8 | Cycle capacity without leave is inaccurate | Add leave to capacity? | Missing specification |
| EB-14 | Plane Workflows and Approvals (who may approve each transition) | AL1 | Matches deferred C9; shows approval is a pricing feature elsewhere | Pull C9 earlier? | Deferred to a later release |
| EB-15 | Plane project templates that carry states, workflows and automation; Teamspaces | AL1 | Fast project setup | Align F10 templates with workflows? | Missing specification |
| EB-16 | Importers for Asana, Shortcut, ClickUp, Notion, Confluence, YouTrack (continuous import) | LN3, AL2, AL3 | Sales and onboarding speed | Which sources after Jira and Linear? | Explicit non-goal |
| EB-17 | YouTrack Helpdesk with flexible SLAs and a free tier of agents; Knowledge Base in the same product | AL3 | Competes with a bundled desk and KB | Pricing or packaging question, not a spec question | Missing specification |
| EB-18 | GitHub Projects iteration fields, built-in automations and Actions integration, insights charts | AL4 | Developer-native workflow inside the repo host | Is a GitHub Actions or Projects sync needed beyond F20? | Missing specification |
| EB-19 | Confluence whiteboards, databases, page analytics, anonymous access and public links | JR10 | Draqen documents omit whiteboards and databases (F12 out of scope) | Are database views or whiteboards long-term? | Explicit non-goal |
| EB-20 | Notion databases and wiki in the same workspace | AL15 | Free-form knowledge | Same as EB-19 | Explicit non-goal |
| EB-21 | Omnichannel voice and chat for customer service | AL13, AL12 | Parity with Zendesk or Freshdesk desks | Which channels beyond email, form, Slack, API? | Explicit non-goal |
| EB-21b | Social channels and WhatsApp for customer service | AL13, AL12 | Parity with Zendesk or Freshdesk desks | Are they wanted? (no source excludes them) | Not verified |
| EB-22 | Jira-style advanced planning (Plans: capacity, scenarios, cross-project dependencies) | Not verified (page not fetched) | Jira is the planning benchmark | Verify first, then decide | Not verified |
| EB-23 | Jira extension ecosystem (apps, Forge or Connect-style runtime) | `01-benchmarks.md` "marketplace-style apps"; vendor detail Not verified | Extensibility benchmark | Is a plugin runtime ever wanted? | Missing specification |
| EB-24 | Linear Pulse, release pipelines, team permission defaults | LN1, LN10 | Already proposals (M16) | Approve or defer? | Proposed / awaiting owner approval |
| EB-25 | Time rollup to initiatives and epics | AL16 | Portfolio cost view | Add to F23? | Missing specification |
| EB-26 | Public status page and customer incident communication | Not verified (vendor page not fetched) | Common in service desks | In or out? | Missing specification |
| EB-27 | Shortcut-style Objectives or OKR linkage | AL5 | Strategy to work alignment | Do initiatives cover this? | Missing specification |
| EB-28 | Help Scout AI drafts and workflow automation inside the inbox | AL14 | Support productivity | Part of the Phase 4 reply drafts list (R7.4), whose order is not set | Missing specification |

---

## 9. Contradictions found

Reported only. Correction is the job of the correction backlog. The classification column names the state of the affected claim (for example Superseded decision for text that a later owner decision replaced), not the severity.

| Id | Classification (of the affected claim) | Contradiction | Where (file:line) | Note |
|---|---|---|---|---|
| C-01 | Superseded decision | (Resolved by the owner brief of Stage 1 and RF C-001 to C-003.) Vision listed "Time tracking/billing, wiki/docs product, full ITSM service desk" as non-goals, while worklogs (E12, F05), documents (F12), a knowledge base (F13) and a service desk (F14 to F16) are specified for launch | `00-vision.md:16` versus `02-feature-catalog.md:169` (E12), `04-phases.md:15,17,27`, `features/F12-documents-collab-editing.md:1`, `features/F05-issue-detail-collaboration.md:1` | `00-vision.md:19` itself flagged it as undecided; the owner brief of Stage 1 (Dec 4 2026) confirms the four capabilities. `PLAN-FOR-REVIEW.md:28` called the vision text stale. |
| C-02 | Deferred to a later release | Jira Server and Data Center REST adapter is both in scope (F21 section 1.2 and 8.5.3b, D-F21-3) and explicitly out of scope | `features/F21-import-sync-export.md:21` and `:1342` versus `:28`; owner answer `features/DECISIONS-ANSWERED.md:52` | Backup zip is out; REST adapter is in per D-F21-3. |
| C-03 | Proposed / awaiting owner approval | SLAs for Pro: "basic" in one row, "no" in another and in D-F15-6 | `16-editions-and-plans.md:12` versus `:60`; `features/DECISIONS-ANSWERED.md:78` | `features/F16-support-desk-email.md:4` states `email_channel` Pro basic. |
| C-04 | Owner-approved | Two-way sync: "decided build later, not dropped" and "after first release" versus owner answer "built now, enabled first for our workspace" | `features/F21-import-sync-export.md:24` and `:49` versus `:1664`; `features/DECISIONS-ANSWERED.md:53` | `14-discovery-questions.md:131` says ship one-way first. |
| C-05 | Superseded decision | ADR-015 section 5.1 still says no initiative-project join table, and the initiative Updates bullet still lists the old status set `planned, started, completed, canceled` | `adr/015-work-hierarchy.md:86` and `:99` | Section 13 and line 97 carry the supersession marks. |
| C-06 | Superseded decision | `ui/planning.md` says initiatives stay out of the full launch (catalog P3) while initiatives are GA tier, counted | `ui/planning.md:79` versus `ui/planning.md:48`; `features/DECISIONS-ANSWERED.md:495` (INI-2) | Section 4a of the same file is correct. |
| C-07 | Superseded decision | Phase list "Not scheduled" includes user erasure and legal hold, while the catalog and F30/F22 specify erasure and legal hold reaching archives | `04-phases.md:39` versus `02-feature-catalog.md:271`, `features/F30-archive-tiering.md:16`, `features/F22-audit-retention-security-levels.md:3` | `14-discovery-questions.md:91` (R9.2) recorded "not requested"; later owner decision Nov 20 (batch 13) changed it. F22:15 keeps the legal hold UI out of launch. |
| C-08 | Missing specification | SCIM has no owning feature doc: F01 points to "other feature", F02 points to "F03 auth and security", F03 has no SCIM section, F19 lists SCIM among items not in v1 | `features/F01-auth-realms-sessions.md:26`, `features/F02-members-roles-access.md:29`, `features/F19-webhooks-api-keys-oauth.md:30`, `04-phases.md:30`, `16-editions-and-plans.md` (Enterprise row) | Classified Missing specification in M11. |
| C-09 | Missing specification | Field types: F06b launch scope is six types (text, number, date, select, user, checkbox) but the unit acceptance for the field editor said "all 12 types create/edit" (restored in RF C-102) and `14-discovery-questions.md` R5.1 lists twelve; no unit or release is named for the other six | `features/F06b-fields-and-field-config.md:15` and `:27` versus `:31`; `features/F06-workflow-fields-gates.md:28` | Not a recorded deferral: F06b's later units cover conversion, role defaults and lifecycle dialogs only |
| C-10 | Superseded decision | F10 still names project status "(6)" while owner direction PST-1 made statuses category-based | `features/F10-projects-roadmap.md:13` versus `:19` and `ui/planning.md:57` | F10:19 contains the reading note, so the conflict is wording only. |
| C-11 | Superseded decision | Stale feature numbers: F16 refers to "F15 customers" and "F17 sla module"; F13 lists "F11 translation service", "F06 notifications", "F07 rich text" | `features/F16-support-desk-email.md:21` and `:37`; `features/F13-knowledge-base.md:5` | Real owners are F14 (customers), F15 (SLA), F24 (translation), F17 (notifications). |
| C-12 | Proposed / awaiting owner approval | Phase labels disagree: F16 says Phase 2, `04-phases.md` puts G1, G3, G4, G8, G9 in Phase 1; F13 says Phase 3, `04-phases.md` says KB in Phase 2; catalog G11 is P3 and F13 priority is P1; G5 is P3 while F14 and F16 are launch scope | `features/F16-support-desk-email.md:4` versus `04-phases.md:17`; `features/F13-knowledge-base.md:4` versus `04-phases.md:27`; `02-feature-catalog.md:87` and `:194` | `04-phases.md:3` says phases are build waves, which reduces the impact. |
| C-13 | Missing specification | Launch policy: "Draqen launches only when everything planned is finished" versus the "first release" and "after first release" tags in unit tables and the skip list | `04-phases.md:3` versus `build/SKIP-LIST.md:1` (section 1) | Possibly intentional (counted versus not counted); the meaning of "first release" should be stated once. |
| C-14 | Missing specification | Product docs say Linear has no required-field gates and use "Loops" as Linear's term; Linear's current docs name them Automations (formerly Loops) | `00-vision.md:4`, `09-automation-rules-and-loops.md:3` versus LN6 | External drift, not an internal contradiction. |

---

## 10. Questions for the owner

Each question has the section that raised it. Answers are not assumed.

| Id | Question |
|---|---|
| Q1 | The owner brief of Stage 1 confirms worklogs and time tracking, documents, the knowledge base and the full customer service desk, and `00-vision.md` now says so. What remains: is "full ITSM" (incident, problem, change, CMDB, assets, service catalogue) a long-term goal, a non-goal, or only partly in scope, and where does the customer service desk end (section 3)? |
| Q2 | Time tracking depth (section 4): which of timers, timesheets, approvals and locking, rates, budgets, invoicing or accounting integrations, capacity with time off are long-term commitments, and in what order? |
| Q3 | Request types and catalogue (I03, I12): should a customer ticket form depend on request or issue type, and is a service catalogue wanted? |
| Q4 | Which ITSM processes are in scope, if any: incident, problem, change enablement, CMDB, asset management, on-call and alerting (I04 to I11, I15, I16)? For each: in, out, later? |
| Q5 | Jira migration scope: should the importer cover workflow definitions, permission schemes, project roles, screens, automation rules, filters, boards and dashboards, or document them as not migrated (X13 to X15)? |
| Q6 | Linear migration: confirm that Linear documents, customer needs, roadmaps, views and templates stay unimported although Draqen has documents, customer requests, views and templates (X12). |
| Q7 | Jira Server and Data Center adapter: confirm it is in scope after the first release (C-02). |
| Q8 | Two-way sync timing: built now and enabled for the owner's workspace first, or after first release (C-04)? |
| Q9 | Extension platform: is a third-party code runtime (custom UI, workflow functions, field types) or a marketplace a long-term goal, given the v1 non-goal (E07, E08)? |
| Q10 | AI and Loops (E12): approve or change the PAR-3 proposals; rename to Automations to follow Linear? |
| Q11 | Authorise the correction backlog to fix the stale initiative text (C-05, C-06, C-10). |
| Q12 | SLA plan tier: Pro basic or none (C-03)? |
| Q13 | Revisit the owner non-goals under the "powerful alternative" direction: calendar layout, test-case management and UAT approvals, formula and cascading fields, anonymous forms (M04, M07, M21)? |
| Q14 | Native mobile and desktop apps: still a non-goal (M48)? |
| Q15 | Approve or defer the GAP-2 Linear parity extras (Pulse, release pipelines, team permission defaults) (M16). |
| Q16 | Customer-facing status page and incident communication (I16): in or out? |
| Q17 | Under rule D-B (no Linear functionality removed or weakened), which of Linear's current agent features (Intake, Agent, Triage Intelligence, cloud coding agent, Automations) are required parity and by when (EB-01 to EB-04)? |
| Q18 | Which document owns SCIM (C-08), and in which release? |
| Q19 | State the meaning of "first release" versus "launch only when everything is finished" once (C-13). |

---

## 11. The ten most important gaps

1. **No product code.** Every product module is a stub; the API exposes two endpoints and no product table exists. Only the platform kit is built. (Not implemented)
2. **Time tracking stops at worklogs.** No timers, timesheets, approvals, rates, budgets, invoicing or export of worklogs are specified (T11 to T22, M39). Tempo, Harvest and Clockify cover these. (Missing specification)
3. **ITSM processes are unspecified** (incident, problem, change, CMDB, assets, service catalogue, on-call). JSM and Freshservice cover all of them (section 3.2). (Missing specification)
4. **The vision contradicted the product scope** on time tracking, documents and the service desk (C-01); the owner brief of Stage 1 confirms them and the vision was corrected (RF C-001 to C-003). The ITSM boundary stays open (Q1). (Superseded decision)
5. **SCIM has no owner doc** although it is promised for Enterprise (C-08, M11). (Missing specification)
6. **Migration scope holes.** Jira workflows, permission schemes, screens, automation, filters, boards, dashboards and JSM data are not specified, and Linear documents, customer needs and views are skipped although Draqen has the features (X12, X12b to X16). (Missing specification)
7. **No extension runtime.** Marketplace is a v1 non-goal and no in-product extension model is specified, so Jira-class extensibility is not covered (E07, E08). (Explicit non-goal for the marketplace; Missing specification for a runtime)
8. **Linear's agent features are unscheduled against rule D-B** (Intake, Agent, Triage Intelligence, Automations, cloud coding agent) (EB-01 to EB-04, Q17). (Missing specification)
9. **Advanced planning versus Jira is Not verified.** Draqen specifies initiatives, roadmap, cycles and capacity, but Jira Plans parity (scenarios, cross-project capacity) was not evidenced (EB-22). (Not verified)
10. **Customer service channels stop at email, form, Slack and API.** Voice and chat are out of scope (F16:21; Explicit non-goal) while Zendesk and Freshdesk are omnichannel; social channels and WhatsApp have no source either way (S04c, EB-21; Not verified).

---

## 12. Unverified register

| # | Item | Classification | Why unverified |
|---|---|---|---|
| U1 | ServiceNow ITSM capabilities | Not verified | Page returned HTTP 403 and a second page timed out |
| U2 | Height (existence and features) | Not verified | Connection reset |
| U3 | Jira Plans (Advanced Roadmaps) capabilities | Not verified | Page not fetched |
| U4 | Jira Work Management specifics, Jira Data Center specifics | Not verified | Not fetched |
| U5 | Jira workflow validators, conditions, post-functions, approvals in fetched pages | Not verified | Pages fetched list "customizable workflows" only |
| U6 | Whether Linear has custom fields, time tracking or SLAs natively | Not verified | The docs index and importer page show no such pages; absence of a page is not proof |
| U7 | Linear workflow automations other than agent-driven ones, and Linear Triage Responsibility rotation details | Not verified | Not read in full |
| U8 | Jira dashboards, gadgets, reports, boards, JQL function detail | Not verified | Not fetched |
| U9 | Help Scout, Zendesk, Freshdesk feature depth beyond the listed items | Not verified | Marketing pages only |
| U10 | Help Scout shared inbox and Docs | Not verified | Page title and AI features only |
| U11 | Plane and YouTrack importer data fidelity | Not verified | Importer lists only |
| U12 | `draqen-api` deployment (CDK) end to end | Not verified | Directory exists; not exercised |
| U13 | Whether `draqen-api` origin/main is the true upstream main | Not verified | Tracking ref from the local clone, last fetched 2026-12-04; not refreshed |
| U14 | F20, F23, F08 unit-level details (WIP limits, widget types) beyond cited lines | Not verified | Not read in full |
| U15 | Whether the owner ever approved the old vision non-goals in `00-vision.md` | Not verified | Provenance not recorded; moot for the four confirmed capabilities (owner brief of Stage 1, Dec 4 2026) |

---

## 13. Classification counts

Counts are by table row, counted separately for the specification classification (all tables with a `Classification` column except the contradictions and evaluation backlog) and for the code state (tables with a `Code state` column). The evaluation backlog classifications are counted in their own line.

Columns S2 to S12 are the section numbers. S2 to S7 are the capability, ITSM and CSM, time tracking, migration, initiative and extension tables. S8 is the evaluation backlog, S9 the contradictions, S12 the unverified register. The Not implemented cell in S6 is the `draqen-api` row of 6.2 (a code claim recorded in a document-agreement table). The legend table of section 1.2 is not counted.

| Classification | S2 | S3 | S4 | S5 | S6 | S7 | S8 | S9 | S12 | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| Owner-approved | 35 | 11 | 10 | 16 | 21 | 6 | 0 | 1 | 0 | 100 |
| Proposed / awaiting owner approval | 2 | 0 | 0 | 2 | 2 | 5 | 1 | 2 | 0 | 14 |
| Superseded decision | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 6 | 0 | 9 |
| Deferred to a later release | 4 | 1 | 0 | 3 | 0 | 0 | 1 | 1 | 0 | 10 |
| Explicit non-goal | 4 | 2 | 0 | 4 | 0 | 2 | 5 | 0 | 0 | 17 |
| Missing specification | 4 | 13 | 12 | 5 | 0 | 2 | 20 | 4 | 0 | 60 |
| Mock-only behaviour | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| Implemented | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Partially implemented | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Not implemented | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| Not verified | 0 | 1 | 0 | 0 | 0 | 1 | 2 | 0 | 15 | 19 |
| **Rows** | 49 | 28 | 22 | 30 | 28 | 16 | 29 | 14 | 15 | 231 |

Code state (columns "Code state", sections 2, 3, 4, 5 and 7, 145 rows): **Implemented 0**, **Partially implemented 5** (M08 permissions, M25 API conventions, M40 audit, M41 tenancy and entitlements, M42 deployment), **Not implemented 140**, Not verified 0. No product capability is Implemented; the five partial rows rest only on platform-kit components (1.4).

Reading the table (Dec 4 2026, review round 1; the rows added by splitting compound rows are S04b, S04c, M06b, E03b, X02b to X02d, X11b, X11c, X12b, EB-21b): 100 rows record owner approval; 60 are Missing specification; 10 are deferrals that are preserved; 17 are explicit non-goals; 19 are Not verified (15 are the unverified register).


