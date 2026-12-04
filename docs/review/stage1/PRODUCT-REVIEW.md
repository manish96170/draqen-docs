# Draqen Stage 1 review: executive product review

Status: review deliverable, documentation only. Branch `docs/stage1-review`. Date Dec 4 2026. Nothing in this file is a new owner decision. No production code, migration or UI was changed. Every statement below is a summary of one of the five detailed reports; the report section ids are given so each claim can be checked.

Public-repository hygiene: the six deliverables and the diff were checked with targeted patterns (local absolute paths, 12-digit account ids, key and token patterns, employer terms) and no hit was found; this is not an exhaustive secret scan. A pre-existing internal integration identifier in `00-vision.md` line 5 (present at the baseline, not introduced by this review, not repeated here) is flagged for a separate public-repository hygiene decision by the owner.

Classification labels (exactly one per finding in the reports): Owner-approved | Proposed / awaiting owner approval | Superseded decision | Deferred to a later release | Explicit non-goal | Missing specification | Mock-only behaviour | Implemented | Partially implemented | Not implemented | Not verified.

Abbreviations: FC = `FEATURE-COVERAGE.md`; DR = `DECISION-REGISTER.md`; IR = `IMPLEMENTATION-READINESS.md`; MD = `MOCK-DOCS-ALIGNMENT.md`; RF = `REVIEW-FIXES.md`; ANS = `features/DECISIONS-ANSWERED.md` (`B<n>` = batch n).

## 1. Product direction (restated, not changed)

Draqen is a self-hostable Jira and Linear alternative, not a clone. It is meant to be a powerful alternative to both:

- **Linear is the benchmark** for speed, usability, keyboard workflows, project management and developer experience.
- **Jira is the benchmark** for configurable workflows, enterprise permissions, advanced planning, custom fields, administration, automation and service management.
- **Owner-confirmed long-term capabilities**, each keeping its existing release deferrals: worklogs and time tracking (in five layers, DR CAP-TT-1), documents, a knowledge base, and a full customer service desk (DR CAP-1 to CAP-6). Deferred is not cancelled.
- **ITSM boundary** (owner-approved Dec 4 2026, DR CAP-ITSM-1 to CAP-ITSM-3, ANS batch 42): no separate native ITSM product; the equivalent of Linear native capabilities only; internal requests are distinct from external customer tickets (section 6).
- **Rule D-B** (owner-approved, batch 34): no Linear functionality removed or weakened; no simplification without evidence.
- **Separation of deterministic automation from AI.** Rules (F18, Layer 1) are declarative, deterministic and run after commit. AI agents and Loops (Layer 2) are budgeted, attributed and separate (DR AIX-4).

## 2. The six deliverables

| # | File (under `docs/review/stage1/`) | Purpose |
|---|---|---|
| 1 | `FEATURE-COVERAGE.md` | Capability matrix: what Draqen specifies, what the code and the mock contain, compared with Linear, Jira and alternatives; ITSM versus customer service; time tracking; migration; initiatives; extension, AI and MCP; contradictions; owner questions; ten gaps |
| 2 | `DECISION-REGISTER.md` | Every recorded decision with one classification; the pending register (ITSM, time, AI, MCP, extension, migration, pricing, infra); decisions the docs treat as settled without an owner row; decisions needed before first production implementation |
| 3 | `IMPLEMENTATION-READINESS.md` | State of the code per feature area, blockers and dependencies, spikes, critical path, readiness per release train, risks, definition of ready, recommended order (proposal) |
| 4 | `MOCK-DOCS-ALIGNMENT.md` | Route-level and surface-level comparison of the clickable mock and the specifications; mock-only behaviours; documented requirements without mock coverage; contradictions; mock numbers versus claims |
| 5 | `REVIEW-FIXES.md` | File-by-file correction log (113 corrections), the open backlog by file, the de-duplicated owner questions (31), how to re-run the checks |
| 6 | `PRODUCT-REVIEW.md` (this file) | Executive summary, positions, blockers, proposals |

## 3. Findings per report, with counts

Counts are taken from the final version of each report. A finding is one classified row.

### 3.1 FC (feature coverage): 243 classified rows (FC section 13, recomputed by script in the Stage 1 follow-up and its review round 1; 231 before the follow-up)

| Classification | Rows |
|---|---|
| Owner-approved | 105 |
| Proposed / awaiting owner approval | 15 |
| Superseded decision | 10 |
| Deferred to a later release | 10 |
| Explicit non-goal | 29 |
| Missing specification | 52 |
| Mock-only behaviour | 1 |
| Implemented | 0 |
| Partially implemented | 0 |
| Not implemented | 1 |
| Not verified | 20 |

Code state of the 153 capability rows (FC sections 2 to 5 and 7; 145 before the seven ITSM rows I17 to I23 and, in review round 1, row T21b were added): Implemented 0, Partially implemented 5 (permissions, API conventions, audit, tenancy and entitlements, deployment), Not implemented 148. Sixteen contradictions (FC section 9), 19 owner questions (FC section 10), ten gaps (FC section 11), 16 unverified items (FC section 12).

Note on FC row I01: it was first written as an Explicit non-goal before the vision text was corrected, then as a Missing specification (round 1), and is again an Explicit non-goal, now for the separate ITSM modules only, on the strength of the owner follow-up brief of Dec 4 2026 (DR CAP-ITSM-3), not of the old vision line. Compound FC rows were split into atomic rows (S04b, S04c, M06b, E03b, X02b to X02d, X11b, X11c, X12b, EB-21b); the follow-up added the ITSM rows I17 to I23, the contradictions C-15 and C-16 and the unverified item U16.

### 3.2 DR (decision register): 245 rows (DR section 7; 210 before the Stage 1 follow-up)

| Classification | Decided | Pending | Suspect | Total |
|---|---|---|---|---|
| Owner-approved | 73 | 0 | 0 | 73 |
| Proposed / awaiting owner approval | 9 | 42 | 0 | 51 |
| Superseded decision | 12 | 0 | 4 | 16 |
| Deferred to a later release | 11 | 0 | 0 | 11 |
| Explicit non-goal | 5 | 0 | 0 | 5 |
| Missing specification | 0 | 33 | 0 | 33 |
| Mock-only behaviour | 2 | 0 | 0 | 2 |
| Implemented | 0 | 0 | 0 | 0 |
| Partially implemented | 1 | 0 | 0 | 1 |
| Not implemented | 4 | 1 | 0 | 5 |
| Not verified | 28 | 5 | 15 | 48 |
| **Rows** | 145 | 81 | 19 | 245 |

Aggregate rows stand for many source items (for example 310 default decisions of `DECISIONS-FDOCS.md` and 80 of the data-model register were accepted as defaults without an owner row: SUS-7). Nineteen decisions are treated as settled by the docs but have no owner row (DR section 5).

### 3.3 IR (implementation readiness): 243 findings (IR 1.3; 233 before the Stage 1 follow-up)

| Classification | Findings |
|---|---|
| Owner-approved | 6 |
| Proposed / awaiting owner approval | 59 |
| Superseded decision | 6 |
| Deferred to a later release | 6 |
| Explicit non-goal | 3 |
| Missing specification | 25 |
| Mock-only behaviour | 4 |
| Implemented | 23 |
| Partially implemented | 17 |
| Not implemented | 70 |
| Not verified | 24 |
| **Total classified findings** | **243** |

### 3.4 MD (mock to documentation alignment): 125 rows (MD section 8, revised version)

MD has a revision: the first version compared the docs with a stale local mock checkout (`2467ace`); the revision redoes the mock side against the remote `origin/main` (`5449a71`), which already contains the issue-menu work. The final numbers below are from the revision. In MD no row uses Implemented or Partially implemented any more (review round 1): those labels are reserved for verified product code, which MD did not examine. What exists only in the mock is classified Mock-only behaviour, and the build state is the separate Mock state column (main 81, partial 13, none 30, n/a 1).

| By alignment status | Rows |
|---|---|
| Aligned | 66 |
| Mock ahead of docs | 1 |
| Docs ahead of mock | 20 |
| Contradiction | 12 |
| Mock-only behaviour | 8 |
| Not covered by mock | 18 |

| By classification | Rows |
|---|---|
| Owner-approved | 20 |
| Proposed / awaiting owner approval | 30 |
| Superseded decision | 1 |
| Deferred to a later release | 5 |
| Explicit non-goal | 0 |
| Missing specification | 7 |
| Mock-only behaviour | 44 |
| Implemented | 0 |
| Partially implemented | 0 |
| Not implemented | 11 |
| Not verified | 7 |

Section 7 of MD (19 contradiction entries, outside the 125 rows) now has its own Classification column: Mock-only behaviour 8, Superseded decision 3, Proposed / awaiting owner approval 3, Missing specification 2, Not verified 2, Owner-approved 1 (MD section 8.5).
### 3.5 RF (review fixes): 113 corrections (141 atomic rows after review round 1; 177 with the 36 follow-up rows of A8 to A10), 50 open backlog rows, 31 owner questions

The correction log covers C-001 to C-113; compound rows were split into suffixed atomic rows (for example C-001b) so that every row has exactly one classification, and RF section 7 (Review round 1) lists every finding of the two independent reviews with its resolution. The contradictions of FC section 9 that are mechanical corrections were fixed (initiative status lines, glossary, catalogue addendum, field types, stale feature numbers, Jira Server wording, SCIM and erasure ownership notes, naming note). Contradictions that need an owner decision were recorded with both sides and put in the questions list, not resolved: F21 two-way sync timing, Jira Server and Data Center adapter timing, SLA on the Pro plan, F01 and F02 start gate, "Loops" versus "Automations", ownership of SCIM and of the erasure request entry point (RF section 2, C-099 to C-113).

## 4. Confirmed capabilities and their deferrals

All four are owner-confirmed (DR CAP-1 to CAP-4). The confirmation comes from the owner brief of Stage 1 (Dec 4 2026); no row of `DECISIONS-ANSWERED.md` records the confirmation itself (DR SUS-19, owner question RF Q-04). Batch 42 (Dec 4 2026) records the follow-up decisions: time tracking in five layers and the ITSM boundary. The stale non-goal line of `00-vision.md` was superseded and corrected (RF C-001 to C-003).

| Capability | Where specified | Release position | Deferrals preserved | Code state |
|---|---|---|---|---|
| Worklogs and time tracking | F05 slice b, F05 1.2, catalogue E12 | Layer 1 in Phase 1, counted; layers 2 to 5 not placed | F05-U31 and U32 stay after the first release (they are not time tracking layers); every other deferral preserved; layers 2 to 5 are not moved into the first release; their detailed requirements are a Missing specification (section 7) | Not implemented |
| Documents | F12 | Phase 2 | no release deferral found for F12: its units are counted (`19-build-order.md`) and `build/SKIP-LIST.md` has no F12 group. Live co-editing is default off with the single-editor lock as the default mode and is gated by plan or add-on; that is an enablement default recorded in the F12 header and ADR-012 (DR SUS-1), not a deferral of the capability | Not implemented |
| Knowledge base | F13 | Phase 2, Plus plan and above | public KB site and portal pages deferred from the embedded first release (N20) | Not implemented |
| Full customer service desk | F14, F15, F16, F13, F20 | Phase 1 core (queue, canned responses, SLA, email), Phase 2 calendars, CSAT, KB | customer tiers and Asks (G2, G6) are in the catalogue but in no phase (RF Q-05); separate native ITSM modules are an Explicit non-goal at this stage (section 6) | Not implemented |

Other preserved deferrals (DR CAP-6, DEF-1 to DEF-9): archive tiering F30, strict data rules slice c, launch-slice deferrals (N2), initiative after-release units, SDK and CLI follow-ups, later importer adapters, the schema-per-company tier, SIEM sinks, Phase 3 items. None is cancelled.

## 5. Where the product stands against the benchmarks

Linear parity (speed, keyboard, projects) is the best specified area: issue lists, menus, keys, views, projects, cycles, releases and initiatives are specified in depth, and the mock demonstrates keyboard feel (mock evidence only, never a requirement). Jira parity is specified for configurable workflows with gates, fields and layers, roles and permissions, rules, audit, retention and import. It is thin or missing for advanced planning (Jira Plans is native in Jira Premium and Enterprise, FC JR11; whether Draqen matches scenarios and cross-project capacity is not compared, FC EB-22, Not verified), for a plugin or app runtime (Missing specification, FC E07, E08) and for the detail of internal requests (section 6). The ten largest gaps are listed in FC section 11.

## 6. ITSM boundary position

Specified and owner-approved: a **customer service desk** on the same data as engineering work (requests, portal, queue and claim, canned responses and macros, two-way email, SLA with calendars and escalations, CSAT, knowledge base with deflection, customer organisations, CRM connectors). Customer-service capabilities S01 to S03, S05 to S08, S10 and I02, I13, I14 are Owner-approved (AI assistance, S09, is a Missing specification); voice and chat channels are an Explicit non-goal (FC section 3.3, S04, F16:21) and SMS likewise (S04b); social channels and WhatsApp have no source either way (Not verified, S04c).

Owner-approved (Dec 4 2026, DR CAP-ITSM-1 to CAP-ITSM-3, ANS batch 42): Draqen does not currently add a separate, full ITSM product. Where Linear has a relevant native capability, Draqen provides an equivalent; a third-party integration is not proof of a native capability. Two concepts stay distinct: external customer support tickets (F14 to F16, the Owner-approved customer service desk, not weakened) and internal workplace and IT requests (Asks equivalent; boundary Owner-approved, details Missing specification).

In parity scope (Owner-approved boundary): internal request intake; request forms and templates; triage queues and ownership; routing, prioritisation, assignment; triage responsibility and rotation; integration with external on-call providers (PagerDuty, OpsGenie, Rootly, incident.io). Separate native modules for incident, problem and change management, CMDB, IT asset management, a full service catalogue and an enterprise on-call or alerting platform are an Explicit non-goal at this stage (the owner may revisit). The official Linear sources behind the table are in FC section 3.5 (accessed Dec 4 2026). In the table, **Owner-approved** means the capability belongs in Draqen's long-term product direction; **Missing specification** means the detailed object model, field behaviour, provider selection, integration direction, permissions, acceptance criteria and release placement are not decided. A row with Missing specification details does not cancel or weaken an approved capability.

| Process | What Draqen specifies | Position | Linear (official docs, Dec 4 2026) | Source |
|---|---|---|---|---|
| Internal requests (Asks equivalent) | Slack intake (F20), intake sources (F16), triage (F09); object model not stated | Owner-approved (boundary); details Missing specification | Native: Linear Asks (FC LS1) | FC I17 |
| Request forms and templates | F04 issue templates; external customer form (F16); an internal-request form or template is not specified | Capability: Owner-approved (in parity scope, DR CAP-ITSM-2). Detail (form fields and behaviour, templates per channel, object model, permissions, acceptance criteria, release placement): Missing specification (Q-ITSM-1, Q-ITSM-4) | Native: Asks Slack and web forms (FC LS2, LS4) | FC I18 |
| Triage queue and ownership | F09 | Owner-approved | Native: triage (FC LS5) | FC I19 |
| Routing, prioritisation, assignment | F09 section 5.4, F18 | Owner-approved; AI routing is a Missing specification | Native: triage rules, Triage Intelligence (FC LS5, LS6) | FC I20 |
| Triage responsibility and rotation | F09 RULE-16 (differs from Linear in balancing) | Owner-approved; the difference is an owner question (Q-ITSM-3) | Native: triage (FC LS5) | FC I21 |
| External on-call provider integration | No integration with an on-call provider is specified yet (F20 covers Git, Slack and Teams only) | Capability: Owner-approved (appropriate integrations with external on-call providers are in parity scope, DR CAP-ITSM-2). Detail (which providers, direction, schedule source, permissions, acceptance criteria, release placement): Missing specification (Q-ITSM-5) | Integration (FC LS5, LS9 to LS11) | FC I22, I23 |
| Incident management | Nothing | Explicit non-goal (at this stage; owner may revisit) | Not verified as native (FC LS13); incident.io and Rootly are Integration | FC I04 |
| Alert intake and aggregation | Nothing | Missing specification (owner question Q-ITSM-7: inside or outside the excluded enterprise on-call or alerting platform) | Not verified (FC LS13) | FC I05 |
| On-call platform | Nothing | Explicit non-goal (same wording) | Not verified as native; providers are Integration | FC I06 |
| Problem management | Nothing | Explicit non-goal (same wording) | Not verified | FC I07 |
| Change management | Nothing; approvals C9 remain Deferred to a later release | Explicit non-goal (same wording) | Not verified | FC I08, I09 |
| CMDB | Nothing | Explicit non-goal (same wording) | Not verified | FC I10 |
| IT asset management | Nothing | Explicit non-goal (same wording) | Not verified | FC I11 |
| Service catalogue | Nothing | Explicit non-goal (same wording) | Not verified (forms and templates are Native) | FC I12 |
| Public status page and incident communication | Nothing for customers | Missing specification (not covered by the decision) | Not verified | FC I16 |
| SLA management | F15 | Owner-approved (operational and underpinning agreements are Missing specification) | Native: SLAs on Business and Enterprise (FC LN13) | FC I14 |

Code state of every row above: Not implemented. Open owner questions: Q-ITSM-1 to Q-ITSM-8 (DR section 3.1).

## 7. Time tracking position

Owner-confirmed direction (Dec 4 2026, DR CAP-TT-1, ANS batch 42): time tracking is a committed long-term capability in five layers: L1 worklog foundation, L2 time capture, L3 timesheet management, L4 cost and billing, L5 resource planning (`features/F05-issue-detail-collaboration.md` 1.2). L1 is specified and keeps its first-release placement: estimates, remaining time with automatic or manual mode, worklogs per issue (create, edit, delete, duration parser), a billable flag (boolean), customer-visible worklogs, rollups to `daily_time_stats`, permission atoms and the `time_tracking` entitlement (Pro in the proposed plan matrix; plan placement is Proposed, RF Q-03); Jira worklogs are imported (F21). Documents only, not code (Not implemented).

Detailed requirements of L2 to L5 (timers and sessions, idle handling and correction; timesheets, approvals, period locking; billing and cost rates, budgets, exports; capacity, leave, allocation, forecasting) and the L1 gaps (worklog export, worklog audit view, time rollup to initiatives) are Missing specification; epic and issue-ancestor time rollup is specified (F05 RULE-53) but conflicts with the `rollup_*` deferral of `data-model/02-issues-core.md` 3.6b (unresolved) and are not placed in any release; they were not moved into the first release (DR CAP-TT-3 to CAP-TT-8). Design hypotheses (not decided, not requirements): L2 would probably build on L1; L3 would summarise L1 entries and period locking, if adopted, would constrain L1 edits; L4 would need trustworthy time plus rates; L5 might use L1, L3 and L4 data, though some designs may not need approved timesheets or cost data. Proposed work units and placement (Proposed / awaiting owner approval; DR CAP-TT-9): L2 and L3 first after the first release, then L4, then L5. Owner questions: Q-TT-1 to Q-TT-12 (DR section 3.2). Four stubs in RF appendix B are proposals only, not requirements. The mock shows a read-only worklog tab and an unbuilt key hint (Mock-only behaviour; the spec key is `W`). Layers 2 to 5 are none of them a blocker of the first release.

## 8. Migration fidelity position

Specified (F21): Linear import (API key and OAuth), Jira Cloud (token and OAuth), Jira CSV, generic CSV with presets, users as placeholders, statuses, priorities, types, labels, components, versions, custom fields (map or create), projects, milestones, cycles, issues, sub-issues, relations, comments with visibility, attachments (re-hosted), worklogs, watchers, Jira security levels, initiative links; rollback, incremental re-run, dry run, loss counters, compatible exports.

Gaps (Missing specification unless stated; RF appendix C):

- no single per-source fidelity report and no acceptance criterion for the goal "no data loss";
- field-level history beyond status history is an Explicit non-goal for the importer (FC X02b); whether skipped field history and truncation at the 100-entry cap appear in the loss report is a Missing specification (FC X02c, X02d);
- Jira workflow definitions, validators, permission schemes, project roles, screens, automation rules, filters, boards and dashboards are not specified as imported or as reported not migrated;
- Linear documents and customer needs have a target in Draqen (F12, F14), both confirmed capabilities, but are `skipped_unsupported`: Missing specification (FC X12b); roadmaps, views and templates likewise are `skipped_unsupported` (Explicit non-goal of the importer, FC X12);
- initiative status, priority, labels, saved views and lead team have no import mapping (Missing specification); skipping a conflicting project-to-initiative link (`initiative_project_link_skipped`) is owner-approved (W1B7-O4), whereas the import of sub-initiative parent links with `initiative_link_skipped` is a proposal awaiting owner (H7; FC X11, X11b);
- two recorded owner answers disagree with unit tags: the Jira Server/Data Center REST adapter is in scope but tagged after the first release; two-way sync is "built now, enabled first for our workspace" while its units are tagged after the first release. Both are recorded in F21 as conflicts, not resolved (RF C-104, C-105; Q-11, Q-12).

## 9. Automation versus AI separation

Preserved. Layer 1, deterministic rules (F18, Phase 1; counted per evaluation; run after commit; gates run in the originating transaction), is Owner-approved. Layer 2, Loops and agent-driven automation, is separate: its own entitlement (`loops`, `ai`), token budgets, run history, and the rule "a Loop never edits a rule" (a proposal). Nothing in the review merges them. Naming note: Linear's current docs call its agent-driven automations "Automations (formerly Loops)"; the docs use "Loops" for Layer 2. Under owner rule NAM-1 (batch 28) Linear names win in user-facing text. A naming note was added to `09-automation-rules-and-loops.md`; no rename was made or decided (RF C-109, Q-17).

## 10. Pending AI, MCP and extension proposals (all still pending)

Approved base only: AI scope families with a pluggable provider (AIX-0), run-as and allowed groups (AIX-0b), the rules engine terms (AIX-0c), MCP off by default with read tools first and per-tool writes (INT-6; the presets and the customer-visible write opt-in of R2-O5 are Not verified, INT-6b), and the marketplace and third-party plugin API as non-goals for v1 (NG-1). Everything below stays Proposed / awaiting owner approval, or Missing specification, until the owner answers (DR section 4; RF Q-15 to Q-18).

| Id | Proposal | Class |
|---|---|---|
| AIX-1 | Loops (agent-driven automations), Phase 4 | Proposed / awaiting owner approval |
| AIX-2 | AI and agents settings page | Proposed / awaiting owner approval |
| AIX-3 | AI features: embeddings, duplicate detection, auto triage, summaries, reply drafts (no feature document or units) | Missing specification |
| AIX-4 | Separation of rules from Loops, separate entitlements | Proposed / awaiting owner approval |
| AIX-5 | Outbound MCP connectors | Proposed / awaiting owner approval |
| AIX-6 | MCP server scope beyond the approved read tools (mint limit, derived idempotency key, caps, OAuth metadata, stdio proxy) | Proposed / awaiting owner approval |
| INT-6b | MCP presets and customer-visible write opt-in (R2-O5 does not mark them as proposals; provenance ambiguous) | Not verified |
| AIX-7 | AI guided code review and agent boundary | Proposed / awaiting owner approval |
| AIX-8 | AI metering and pricing | Proposed / awaiting owner approval |
| AIX-9 | Agent users and delegation surface | Missing specification |
| AIX-10 | Extension platform (apps, plugins, extension points, marketplace); catalogue J6 is P3 with no ADR or feature document | Missing specification |
| AIX-11 | Webhooks versus an extension runtime | Proposed / awaiting owner approval |

Also pending: Linear parity extras (Pulse, release pipelines, team permission defaults), and which of Linear's current agent features are required parity under rule D-B (FC EB-01 to EB-04, EB-24).

## 11. Initiative decision verification result

The owner-approved initiative set (batches 27 and 34 to 39) was checked across F10, F11, F17 to F19, F21, F23, F24, F26, ADR-015, the data model, the UI specifications, the catalogue, the glossary, the event catalogue and the mock (RF appendix A). Result:

- **Consistent** in F10, the data model and the new UI sections: several parents, five levels, cycle safety, distinct-set rollups, several initiatives per project, no `projects.initiative_id`, five statuses with default Planned, shared label set, attached labels, convert on delete.
- **Contradictions found and corrected:** stale statuses and wording in F10, ADR-015 (join table, status set, `initiative_id`), `ui/planning.md`, `glossary.md`, the catalogue addendum (status enum, delete payload), `11-data-model.md`, the settings parity review; ADR status lines annotated (RF C-026 to C-052, C-099 to C-101, C-106).
- **Still open:** ADR-015 is Proposed as a whole (RF Q-19); eight detail proposals W1B7-H1 to H8 were never answered (Q-20); F21 has no mapping for initiative properties (Q-14); F18, F19, F22, F24, F26, F28 do not address initiative events, translation, audit entries, models or sync entities (Q-23, Q-24); the base `catalogs/events.md` still has the old project status enum while the addendum overrides it; F23 has no initiative dimension (Q-22).
- **Mock:** none of the ten initiative rows M-INIT-1 to M-INIT-10 is built; the mock still shows flat initiatives, four statuses and one initiative per project (Mock-only behaviour; not a requirement; MD I-01 to I-03).
- **Code:** no initiative table or module exists (Not implemented).

## 12. What is implemented

Only the **platform kit** (F00) is implemented, and only as libraries and migrations. Per IR section 1.4: 59 of its 96 counted units are merged (60 units counting F27-I47, 60.5 of 1,435.0 session-days, 4.2 percent); `main` of the API repository is `45c7ddf` with 67 merged pull requests and none open. No binary runs: the entry points are empty stubs, bootstrap and the config engine panic with "not implemented", the queue and Lambda adapters do not exist, and only two routes (`/health`, `/version`) are in the API contract. FC counts 0 of 153 capability rows as Implemented and 5 as Partially implemented on kit components only. IR counts 23 implemented and 17 partially implemented findings, all about the kit, tooling or documentation.

Everything in F01 to F30, every production screen, and every confirmed capability is **Not implemented**. The docs and the mock do not change that. The mock (`draqen-mock-ui`) is evidence for look and keyboard feel, not for product behaviour; its numbers (303 tests, 163.1 KB gzip on the remote main `5449a71`) were re-run by MD, its smoke suites were not.

## 13. Top blockers before production implementation

From IR 1.5 and DR section 6 (nothing here is a new decision):

1. The AWS spend ceiling is not approved and no CDK app or harness exists; this blocks the spikes S4, S6, S9, S10 and the real-AWS parts of S2.
2. U15 (queue and Lambda adapters) needs Floci or AWS; it blocks U23 (bootstrap), U24, U30 and so the F01 and F02 start gate. The two start gates in the docs differ (RF C-110, Q-29).
3. U21 (config engine) and U23 (bootstrap) are unbuilt; nothing is wired into a process.
4. The contract fragments are placeholders (34 files; only two routes have content); the paste check has never run; no feature module meets the ready-unit rule.
5. No Neon project or key; Neon arms of the spikes are unmeasured while Neon is the default database.
6. About 36 owner questions of TODO 7.3 to 7.6 are unanswered; ADR-004, 005, 006, 009, 013 and 014 are Proposed while code or specifications rely on them (RF Q-21).
7. No required status checks on `main`; several CI jobs are placeholders.
8. Spikes S9, S10, S11 not run or not written; the tenancy runtime and the instance console cannot start.
9. Legal reviews not done (licence, ban text, trial-abuse hashing, retention numbers, hosting terms); blocks launch and archive tiering, not the platform kit.
10. Audit integrity residuals in U64 and U66.

Product-scope blockers (specification, not code): the internal-request details (the ITSM boundary itself is decided), the requirements of time tracking layers 2 to 5, the plan matrix, the extension platform and AI scope, migration scope, SCIM ownership (RF Q-01 to Q-18).

## 14. Recommended next steps (PROPOSAL awaiting owner; nothing below is decided)

All steps keep rule D-B: no feature is cut or deferred to save effort; items tagged "after the first release" stay planned.

1. **Owner answers, no code:** the 31 questions of RF section 4, in batches, starting with those that block design (Q-01, Q-02, Q-03, Q-06, Q-11, Q-12, Q-19 to Q-21, Q-29, Q-30). Record the answers as the next batch of `DECISIONS-ANSWERED.md`.
2. **Owner governance actions:** required checks on `main`, the AWS trust restriction, approval of the AWS sandbox ceiling after a `cdk diff` and cost estimate.
3. **Platform kit:** finish units that need neither AWS nor an open decision (U21 first), split U15 into the part testable with fakes and the Floci part, then U23.
4. **Specification work after the answers:** internal-request specification (after Q-ITSM-1), time tracking layers 2 to 5 (L2 to L5 specifications before any work unit), a migration fidelity report and acceptance criterion, SCIM owner document, `ui/admin-notifications.md` and `ui/admin-billing.md`, AI and extension scope documents, and the glossary entries for the confirmed capabilities.
5. **Contract and CI:** paste the first contract fragments and run the paste check; make the size-budget and contract-diff CI steps real.
6. **Then the feature order of `ROADMAP.md`:** F01 and F02 database-only parts, F03, F04 core, F06, F05, F07, F19 and F28 (API slice), the UI scaffold and the critical chain, planning, service desk, platform admin.
7. **In parallel:** legal reviews and counsel before any hosted trial, ban or retention text ships; re-run the quality checks listed in RF section 6 after every documentation batch.

## 15. Owner questions and unverified items

The 31 de-duplicated questions with report section ids are in `REVIEW-FIXES.md` section 4. The unverified registers are FC section 12 (16 items), IR section 9, MD section 9 and DR section 2.17. Rendering and links: when this report was first consolidated no renderer or link checker had been run on the six files (only table column counts); that limitation is historical. The Stage 1 follow-up and its review round 1 then ran a CommonMark parser with tables (`markdown-it-py`) over every changed Markdown file, a table-column comparison against the committed version (0 new malformed rows) and a check of Markdown inline links with a relative target (none broken). The reports cite files as backticked paths, not Markdown links, so a backticked path was checked only by script over the lines this follow-up added; the only unresolved targets are intentional (files cited as not existing, shorthand data-model names and removed working notes). A graphical rendering was not produced (UNVERIFIED). Details: `REVIEW-FIXES.md` 8.7 and 9. Items that this consolidation could not verify: whether every correction in `REVIEW-FIXES.md` matches the unchanged text of the five detailed reports line by line (the reports keep their own line numbers from the review baseline); competitor statements for ServiceNow plan gating, Height and Jira Plans limits (not reachable or not fetched; the existence of ServiceNow modules and Jira Plans features is evidenced in FC 1.7); and smoke suites, accessibility runs and the i18n audit of the mock (not run).
