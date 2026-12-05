# Skip list: what is skipped, deferred or held back from the plan

Status: living tracker, started Nov 23 2026 (owner request, `features/DECISIONS-ANSWERED.md` batch 23). Planning docs only.
Companion: [SEQUENCE.md](SEQUENCE.md) (waves, batches, critical path, what each skipped item unblocks). Batch plans: [WAVE1-BATCH1.md](WAVE1-BATCH1.md), [WAVE1-BATCH2.md](WAVE1-BATCH2.md), [WAVE1-BATCH3.md](WAVE1-BATCH3.md), [WAVE1-BATCH4.md](WAVE1-BATCH4.md), [WAVE1-BATCH5.md](WAVE1-BATCH5.md), [WAVE1-BATCH6.md](WAVE1-BATCH6.md) (merged), [WAVE1-BATCH7.md](WAVE1-BATCH7.md) (proposal awaiting owner).

## How this file stays true

- Sections marked **GENERATED** are rewritten by `python3 tools/work-units/skiplist.py` (run from `docs/`). The script reads the unit tables of `features/F*.md`, `tools/work-units/work-units.json` and the file list of `spikes/reports/`. It stops with an error if a skipped unit has no group, if the unit set disagrees with `build.py` (`after_first_release_units`), or if a unit is both counted and skipped. `python3 tools/work-units/skiplist.py --check` exits 1 when the files are stale.
- Sections marked **maintained by hand** are decisions, reviews and plans. Each row names the file it comes from so it can be checked. When a row is resolved, change its status and move it to section 7; do not silently delete it.
- Re-run order after any feature-doc change: `python3 tools/work-units/build.py`, then `python3 tools/work-units/skiplist.py`.
- Nothing here is a new decision. Proposals are labelled as proposals. Numbers about Postgres, Neon, AWS prices and legal claims stay **UNVERIFIED** unless a spike report measured them.

Counts on Dec 3 (unit counts from the script, rows counted by hand; the counts of sections 3 to 5 were not recounted since Nov 23): **103 units not counted** (110.5 session-days; section 1, generated); **20** held-back items (section 2; H19 and H20 added Dec 1); **9** spike gates covering 56 gated units plus the 18 F30 units (section 3); **20** spikes or reviews skipped or not run (section 4); **44** deferred, rejected or open findings (section 5: 14 + 11 + 8 + 11); **36** open owner decision rows (section 6; O30 and O31 added Dec 1 for batch 6 results and the batch 7 proposal).

## 1. Units not in the counted first release (GENERATED)

<!-- BEGIN GENERATED: skipped-units (python3 tools/work-units/skiplist.py) -->
Generated from the unit tables of `features/F*.md` (slice tag `after`, F17 and F26 slice `c`, the whole F30 table, F21-U35 and U36) and cross-checked against `build.py` (87 `after` units, 89.5 days) and the counted table (`work-units.json`, 1239 units).

**107 units, 114.0 session-days not counted** (S/M/L = 28/58/21). Counted units that name any of them in their dependency text: **none**.

| Group | Units | Days | Why skipped | Entry criteria | Gated by |
|---|---|---|---|---|---|
| F05 later units (canned and translate hooks, inline anchored comments) | 2 | 1.5 | R3B-C2 and R3B-O2 (batch 20): first release keeps F05 slices a and b; these two are fast-follow. | F05-U19, U04, U18 merged; flags `comments.allow_translate`, `canned`, `issue_detail.inline_comments` stay default off. | owner schedule only; no spike |
| F17 slice c and F26 slice c (strict data rules, browser store keys, encrypted store) | 8 | 11.0 | R3B-C1 (batch 20), D-BDB-8 (no encryption by default; `security.strict_data_rules` is an Enterprise add-on). | F17-U15 and F26-U10, U20, U39 merged; spike S13 run; strict numbers D-BDB-17 (approved Nov 21) used as the test targets. | spike S13 (brief only, not run); D-BDB-8, D-BDB-17 |
| F21 later adapters, two-way sync flag and compat exports | 6 | 4.5 | R3B-C3 (batch 20): Jira Server/DC, Jira XML, GitHub adapters, Linear and Jira compat CSV and the two-way sync rollout flag are after the first release. | F21 slices a to c merged (U12, U13, U16, U18, U21, U24); egress rules RULE-58 reused; two-way flag on for our workspace only. | owner schedule only; no spike |
| F21 units that follow F30 (external ids, stub-search wizard step) | 2 | 1.5 | Batch 17 D1: F30 is after the first release; these two units only make sense with F30-U16 and U17. | F30 entry criteria closed (F30 section 1.5) and F30-U16, U17 merged. | same gate as F30 (spike S12, counsel review) |
| Settings parity units (custom emojis, Google Sheets, AI and agents, Loops, MCP connectors, agent personalization) | 17 | 18.5 | Proposals awaiting owner (batch 26, `review/linear-settings-parity.md` autopilot picks 2 and 3): none of these is in the first release. | Phase 4 entry for AI and Loops (`04-phases.md`); entitlements `ai`, `ai_byo_key`, `loops` and every flag default off; F18-19 and F28-U26 merged; owner confirms the picks. | owner confirmation of batch 26 picks; no spike |
| Admin tier deferrals (cross-company mode, access reviews, operator tier; batch 27) | 14 | 17.5 | Owner decision Nov 24 (`review/hierarchy-and-admin-tiers.md` B3): defer the cross-company mode, the operator tier and access reviews until the first MSP customer, a hosted operator organisation or a compliance ask. | First MSP customer or compliance request; F02-13 and F02-18 merged; the deferred tables (`organizations`, `organization_grants`, `access_reviews`, `instance_operator_scopes`) are expand-only migrations. | owner schedule only; no spike |
| Batch 27 observed-feature units (Pulse, release pipelines, team permission defaults) | 5 | 4.5 | Proposals awaiting owner (batch 27): Linear features seen in the settings observation, off by default behind entitlements; not in the first release. | Owner confirms the picks; entitlements `release_pipelines`, `team_permission_defaults` and flag `pulse.enabled` default off; F17-U11, F11-14, F03-09 merged. | owner confirmation of batch 27 picks; no spike |
| Issue menu pass units after the first release (view insights, convert to project, coding tools; batch 33) | 6 | 5.5 | Proposals awaiting owner (batch 33, W1B7-I1, W1B7-C1, W1B7-O1): the first-release menu, folders, drafts and reminders ship counted; insights (Plus), Convert to > Project and the Open in coding tools list are later. | Owner confirms the batch 33 picks; entitlement `view_insights` and flags `features.issueInsights`, `issues.convert_project.enabled` default off; F08-U19 and F07-U14 merged; F10-U04 merged. | owner confirmation of batch 33 picks; no spike |
| Initiative parity after the first release: lead team, private initiatives, undo of a resolve, label groups, initiative ids and resources (Dec 3 2026) | 14 | 12.5 | Owner-approved Dec 3 2026 (W1B7-O7): status, priority, labels and saved views of initiatives are in the first release; lead team and private initiatives follow it because they need visibility and security tests (owner-approved in principle, W1B7-O8). Undo of a resolve, label groups, initiative ids `I-n` and initiative resources are REQUIRED parity items scheduled after the first release; their timing and shape are proposals awaiting owner (W1B7-O9, W1B7-P7). | U-F10-36, U-F10-48, U-F10-49 and U-F10-38 merged and released; the visibility function of F10 section 6 reused; owner confirms the lead team and `team` visibility shape (F10 RULE-78). | owner confirmation of the shape; no spike |
| Issue labels attached to an initiative, delete with Convert to a label, computed Initiative filter, Promote to initiative (batch 38, Dec 3 2026) | 11 | 10.5 | Owner wishes of Dec 3 2026, all adopted by the owner the same day (batch 39: the table `initiative_issue_labels`, the computed rollup, the timing after the first release, the conversion subset, the limits; ADR-015 13.10). Not a Linear parity feature (verified in Linear's public GraphQL schema), so it follows the first release. | U-F10-36, U-F10-49, U-F10-53, U-F10-38 and U-F10-39 merged and released; F07-U04 and F08-U19 merged; F00-U14 queue available; the owner adoption is recorded (batch 39); the table is already counted (380 tables in the data model, 5.18). | a measurement of the rollup at 100,000 issues (proposal: p95 under 300 ms) before any cache |
| Post-launch units named after the first release (GCP Pub/Sub queue, OCI Queue, Splunk HEC and syslog sinks, issues fast-follow contract tests; Dec 5 2026) | 4 | 3.5 | Owner decision Dec 5 2026 (B10, accepting the recommended answers): F27-I55 and F27-I57 (F27 section 11 lists them as post-launch), F22-U-34 (F22 section 1: built right after launch, flag off at launch) and F04-U39 (second pass of U19 for the fast-follow operations) are not in the counted first release. | First release shipped; F27-I54 and I56 merged (I55, I57), F22-U-8 merged (U-34), F04-U19, U15, U16, U37 and U38 merged (U39); I57 keeps its decision gate on the OCI Queue service limits. | owner schedule only; no spike |
| F30 archive tiering (18 units, table kept in the doc, not counted) | 18 | 23.0 | Batch 17 D1 (after the first release); R3B-A1 measure first; R3B-R1 bounded copies; R3B-A2 auto-unarchive. | F30 section 1.5: spike S12 run with bytes per table on a 100k-issue seed, at least 80 percent of bytes in the heavy history tables (proposal), counsel sign-off on the 30 and 35 day numbers, D-F30-6 confirmed, plan gate error 402 or 422 answered (X5), `tiered` tombstone reason, single `Problem` schema. | spike S12 (brief only, not run); counsel review; X5 |

**F05 later units (canned and translate hooks, inline anchored comments)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F05:F05-U31 | UI: canned-response and translate hooks in the composer (half of U19) | S | after | F05-U19 | none | features/F05-issue-detail-collaboration.md:1289 |
| F05:F05-U32 | UI: inline anchored comments and anchor protocol (half of U04 and U18) | M | after | F05-U04, F05-U18 | none | features/F05-issue-detail-collaboration.md:1290 |

**F17 slice c and F26 slice c (strict data rules, browser store keys, encrypted store)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F17:F17-U42 | Browser store keys: table, derivation, epochs, rotation and revoke core | M | c | F00-U48, F01-U10, F17-U15 | none | features/F17-notifications-realtime.md:1245 |
| F17:F17-U43 | Storage-key endpoints, rate limits, revoke consumers, events | L | c | F17-U42, F17-U22, F01-U10 | none | features/F17-notifications-realtime.md:1246 |
| F17:F17-U44 | Strict data rules policy: overlay, enable and disable, delivery, entitlement gate, hook registry | L | c | F17-U42, F17-U31, F03-04, F03-05 | none | features/F17-notifications-realtime.md:1247 |
| F17:F17-U45 | Admin UI: Strict data rules page and Data > Local data section | M | c | F17-U44, F03-23, F03-20 | none | features/F17-notifications-realtime.md:1248 |
| F26:F26-U48 | Crypto layer in the sync worker: key client, codec, locked state, key sharing, graceful re-key | L | c | U10, U20, U39, F17-U43 | none | features/F26-ui-shell-sync-engine.md:1026 |
| F26:F26-U49 | Strict profile applier: policy watcher, plaintext to encrypted generation, caps, memory mode | M | c | U48, U13, U20, F17-U44 | none | features/F26-ui-shell-sync-engine.md:1027 |
| F26:F26-U50 | UI: Locked screen, strict banners, devices in Preferences | M | c | U48, U21, U22 | none | features/F26-ui-shell-sync-engine.md:1028 |
| F26:F26-U51 | Encrypted-case test suite and benchmark harness | M | c | U48, U49, U50, U29, U30 | none | features/F26-ui-shell-sync-engine.md:1030 |

**F21 later adapters, two-way sync flag and compat exports**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F21:F21-U31 | Jira Server/DC REST adapter (source) | L | after | U03, U04, U06, U12 | none | features/F21-import-sync-export.md:1570 |
| F21:F21-U32 | Two-way sync flag and rollout gate | S | after | U16, U18 | none | features/F21-import-sync-export.md:1571 |
| F21:F21-U34 | UI: Jira Server/DC connect step | S | after | U24, U31 | none | features/F21-import-sync-export.md:1573 |
| F21:F21-U38 | Jira XML adapter (half of U12) | S | after | U12 | none | features/F21-import-sync-export.md:1575 |
| F21:F21-U39 | GitHub adapter (half of U13) | S | after | U03, U04, U06 | none | features/F21-import-sync-export.md:1576 |
| F21:F21-U40 | Linear and Jira compat CSV exports (half of U21) | S | after | U21 | none | features/F21-import-sync-export.md:1577 |

**F21 units that follow F30 (external ids, stub-search wizard step)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F21:F21-U35 | External ids for every source and sink (D-F30-3) | M | after | U08, U09, U10, U11, U12, U13, U31, F30-U16 | none | features/F21-import-sync-export.md:1594 |
| F21:F21-U36 | UI: wizard step "What stays searchable after archive" | S | after | U24, U25, F30-U17 | none | features/F21-import-sync-export.md:1595 |

**Settings parity units (custom emojis, Google Sheets, AI and agents, Loops, MCP connectors, agent personalization)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F05:F05-U33 | Custom emojis: table, upload, shortcode resolver (after first release, proposal) | M | after | F05-U10, F05-U13 | none | features/F05-issue-detail-collaboration.md:1291 |
| F05:F05-U34 | UI: Custom emoji picker tab and Settings > Custom emojis (after first release, proposal) | M | after | F05-U33, F26-U21 | none | features/F05-issue-detail-collaboration.md:1292 |
| F05:F05-U35 | Emoji import mapping (Linear and Jira reactions) (after first release, proposal) | S | after | F05-U33, F21-U13 | none | features/F05-issue-detail-collaboration.md:1293 |
| F18:F18-30 | AI & agents: settings registry, entitlement wiring, usage read API (after first release, proposal) | M | after | F18-19 | none | features/F18-rules-engine.md:1306 |
| F18:F18-31 | AI providers, token budget and per-repo consent (after first release, proposal) | M | after | F18-30 | none | features/F18-rules-engine.md:1307 |
| F18:F18-32 | UI: Settings > Features > AI & agents (`/admin/ai`) (after first release, proposal) | M | after | F18-30, F18-31, F26-U21 | none | features/F18-rules-engine.md:1308 |
| F18:F18-33 | Loops: definition model, store, versions, templates (after first release, proposal) | M | after | F18-02, F18-07 | none | features/F18-rules-engine.md:1309 |
| F18:F18-34 | Loops: runner, schedule and event triggers, credit meter, run history (after first release, proposal) | L | after | F18-33, F18-09, F18-14 | none | features/F18-rules-engine.md:1310 |
| F18:F18-35 | Loops: approvals and safety checks (after first release, proposal) | M | after | F18-34 | none | features/F18-rules-engine.md:1311 |
| F18:F18-36 | UI: Settings > Features > Loops (list, editor, run history, versions, templates) (after first release, proposal) | L | after | F18-33, F18-34, F18-35, F18-21 | none | features/F18-rules-engine.md:1312 |
| F21:F21-U41 | Google Sheets connector: OAuth, token vault, sheet picker (after first release, proposal) | M | after | F20, F21-U21 | none | features/F21-import-sync-export.md:1578 |
| F21:F21-U42 | Google Sheets scheduled sync from a saved view (after first release, proposal) | M | after | F21-U41, F07 | none | features/F21-import-sync-export.md:1579 |
| F21:F21-U43 | UI: Settings > Integrations > Google Sheets (after first release, proposal) | S | after | F21-U41, F21-U42 | none | features/F21-import-sync-export.md:1580 |
| F26:F26-U55 | UI: Agent personalization section in Preferences (after first release, proposal) | S | after | F26-U22, F18-31 | none | features/F26-ui-shell-sync-engine.md:1035 |
| F28:F28-U48 | MCP connectors (outbound): allow-list, store, secret reference (after first release, proposal) | M | after | F28-U26, F18-33 | none | features/F28-sdks-cli-mcp-explorer.md:1127 |
| F28:F28-U49 | MCP connector client: tool discovery, per-loop tool scope, egress guard (after first release, proposal) | L | after | F28-U48, F28-U23, F18-34 | none | features/F28-sdks-cli-mcp-explorer.md:1128 |
| F28:F28-U50 | UI: Settings > Integrations > MCP connectors (after first release, proposal) | M | after | F28-U48, F26-U21 | none | features/F28-sdks-cli-mcp-explorer.md:1129 |

**Admin tier deferrals (cross-company mode, access reviews, operator tier; batch 27)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F02:F02-19 | Access reviews (generate, items, decide, sign-off, CSV) (after first release, batch 27) | L | after | F02-13, F02-18 | none | features/F02-members-roles-access.md:2114 |
| F02:F02-22 | Organisations (cross-company) (after first release, batch 27) | M | after | F02-06 | none | features/F02-members-roles-access.md:2117 |
| F02:F02-39 | Org grants contract, mocks, migration request (after first release, batch 27) | S | after | F02-01 | none | features/F02-members-roles-access.md:2131 |
| F02:F02-40 | Grants service, repo and handlers (after first release, batch 27) | L | after | F02-22, F02-39, 01 `organization_grants` | none | features/F02-members-roles-access.md:2132 |
| F02:F02-41 | L1c grant extension and authzcache grants (after first release, batch 27) | L | after | F02-03, F02-39, 01 L1c provider | none | features/F02-members-roles-access.md:2133 |
| F02:F02-42 | Grant expiry job, revocation hooks, notices (after first release, batch 27) | M | after | F02-40, F02-20 | none | features/F02-members-roles-access.md:2134 |
| F02:F02-43 | UI: Organisation sharing tab, grant and revoke dialogs (after first release, batch 27) | L | after | F02-39, F02-23, F02-26 | none | features/F02-members-roles-access.md:2135 |
| F02:F02-44 | UI: Share-with-company entry points and shared-by badge (after first release, batch 27) | S | after | F02-39, F02-43 | none | features/F02-members-roles-access.md:2136 |
| F02:F02-45 | Cross-org leakage matrix and property tests (after first release, batch 27) | L | after | F02-40, F02-41, F02-42 | none | features/F02-members-roles-access.md:2137 |
| F02:F02-47 | E2E: org sharing journey (after first release, batch 27) | M | after | F02-43, F02-44, F02-45 | none | features/F02-members-roles-access.md:2139 |
| F10:U-F10-31 | Grant-aware project reads (cross-company) (after first release, batch 27) | M | after | U-F10-04, F02-41 | none | features/F10-projects-roadmap.md:1524 |
| F10:U-F10-32 | UI: share dialog warning and shared-by badge (after first release, batch 27) | S | after | U-F10-19, F02-44 | none | features/F10-projects-roadmap.md:1525 |
| F10:U-F10-33 | Tests: per-org share and cross-org project leakage (after first release, batch 27) | M | after | U-F10-30, U-F10-31, U-F10-32 | none | features/F10-projects-roadmap.md:1526 |
| F25:U50 | Operator tier and scopes (after first release, batch 27) | M | after | U45, U14 | none | features/F25-billing-plans-instance-admin.md:1538 |

**Batch 27 observed-feature units (Pulse, release pipelines, team permission defaults)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F03:F03-36 | Team permission defaults (workspace baseline a team may only tighten; Enterprise entitlement `team_permission_defaults`) (after first release, batch 27, proposal) | M | after | F03-09, F02-13 | none | features/F03-workspace-teams-blueprints.md:1775 |
| F11:F11-32 | Release pipelines: table `release_pipelines`, `versions.pipeline_id`, continuous and scheduled kinds with stages (after first release, batch 27, proposal) | M | after | F11-14, 04 7.4 | none | features/F11-cycles-releases.md:1387 |
| F11:F11-33 | UI: Settings > Features > Releases (pipeline list, create, stages editor) (after first release, batch 27, proposal) | M | after | F11-32, F26-U21 | none | features/F11-cycles-releases.md:1389 |
| F17:F17-U46 | Pulse feed and summary schedule (workspace default plus personal override) (after first release, batch 27, proposal) | M | after | F17-U11, U-F10-10 | none | features/F17-notifications-realtime.md:1250 |
| F17:F17-U47 | UI: Pulse page and Settings > Features > Pulse, personal schedule in Preferences (after first release, batch 27, proposal) | S | after | F17-U46, F26-U21 | none | features/F17-notifications-realtime.md:1251 |

**Issue menu pass units after the first release (view insights, convert to project, coding tools; batch 33)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F07:F07-U34 | API: `saved_views.insights` (measure, slice, segment, options) in view create and PATCH; per-user override | S | after | F07-U14, F07-U30 | none | features/F07-filters-search-views.md:1432 |
| F08:F08-U42 | API: `POST /v1/issue-views/insights` (measure, slice, segment, caps, cache) | M | after | F08-U19, F07-U04, F23-U4 | none | features/F08-list-board-layouts.md:1199 |
| F08:F08-U43 | UI: view insights side panel (controls, chart, table, display options, copy and export, save with view) | L | after | F08-U42, F07-U34, F08-U09 | none | features/F08-list-board-layouts.md:1200 |
| F10:U-F10-45 | API: Convert an issue to a project (`POST /v1/issues/{ref}/convert-to-project`, `projects.converted_from_issue_id`, resolution `converted`, undo) (after first release, batch 33, proposal) | M | after | U-F10-04, U-F10-05, U-F10-35 | none | features/F10-projects-roadmap.md:1537 |
| F10:U-F10-46 | UI: Convert to > Project dialog (what will happen, lead, teams, comments checkbox) (after first release, batch 33, proposal) | S | after | U-F10-45, F08-U37, U-F10-20 | none | features/F10-projects-roadmap.md:1538 |
| F26:F26-U58 | Preferences: Open in tools (coding tool URL templates) and the Open in submenu entries (after first release, batch 33, proposal) | S | after | F26-U57, F26-U22 | none | features/F26-ui-shell-sync-engine.md:1034 |

**Initiative parity after the first release: lead team, private initiatives, undo of a resolve, label groups, initiative ids and resources (Dec 3 2026)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F10:U-F10-64 | Migration: `initiatives.lead_team_id` and `initiatives.visibility` (+ checks, index) (after first release, Dec 3 2026, owner-approved in principle W1B7-O8; no new table) | S | after | U-F10-34, 04 5.13 | none | features/F10-projects-roadmap.md:1555 |
| F10:U-F10-65 | API: initiative lead team (PATCH, filter `lead_team`, event through `initiative.updated`) (after first release, Dec 3 2026, proposal awaiting owner) | S | after | U-F10-64, U-F10-36 | none | features/F10-projects-roadmap.md:1556 |
| F10:U-F10-66 | API: private and team-visibility initiatives (visibility function applied to list, get, rollup, relation walks, project links, sync, search, webhooks and notifications) (after first release, Dec 3 2026, owner-approved in principle W1B7-O8) | L | after | U-F10-65, U-F10-48, U-F10-49, U-F10-38 | none | features/F10-projects-roadmap.md:1557 |
| F10:U-F10-67 | UI: lead team picker (groups No lead team, Contributing teams derived from the initiative's projects, Your teams) and visibility control (after first release, Dec 3 2026, proposal awaiting owner) | M | after | U-F10-61, U-F10-65, U-F10-66 | none | features/F10-projects-roadmap.md:1558 |
| F10:U-F10-68 | Tests: initiative visibility and security (leak matrix across list, get, rollup, relations, links, sync, search, webhooks, export, notifications) (after first release, Dec 3 2026, proposal awaiting owner) | M | after | U-F10-66, U-F10-67 | none | features/F10-projects-roadmap.md:1559 |
| F10:U-F10-72 | API and UI: undo of a resolve (server undo token valid 10 minutes: removes the new edge or link and restores the removed links with their positions in one transaction; Undo action on the toast) (after first release, Dec 3 2026, accepted by the owner Dec 3 2026 (batch 39), W1B7-P7) | M | after | U-F10-69, U-F10-70 | none | features/F10-projects-roadmap.md:1563 |
| F10:U-F10-73 | Migration: `project_labels.parent_id` (self composite FK, one level, checks) for label groups (after first release, Dec 3 2026, REQUIRED parity, accepted by the owner Dec 3 2026 (batch 39), W1B7-O9) | S | after | U-F10-58, 04 5.4 | none | features/F10-projects-roadmap.md:1564 |
| F10:U-F10-74 | API: label groups (create group, move label into or out of a group, archive group, picker listing grouped) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | M | after | U-F10-73, U-F10-59 | none | features/F10-projects-roadmap.md:1565 |
| F10:U-F10-75 | UI: label groups on both label pages and in the pickers (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | M | after | U-F10-74, U-F10-71, U-F10-41 | none | features/F10-projects-roadmap.md:1566 |
| F10:U-F10-76 | Migration and API: initiative id `I-n` (counter column, `initiatives.number`, ordered backfill, lookup by `I-12`, filter and search) (after first release, Dec 3 2026, REQUIRED parity, owner-accepted Dec 3 2026, batch 39, W1B7-O9) | M | after | U-F10-34, U-F10-36 | none | features/F10-projects-roadmap.md:1567 |
| F10:U-F10-77 | UI: initiative id display and search (`I-n` in list, detail header, copy id, command palette lookup) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | S | after | U-F10-76, U-F10-39 | none | features/F10-projects-roadmap.md:1568 |
| F10:U-F10-78 | Migration and API: initiative resources (documents and links; `project_resources.initiative_id`, exactly-one check, routes, events `initiative.resource_added\|removed` through `catalogs/addenda/F10d-events.md`) (after first release, Dec 3 2026, REQUIRED parity, owner-accepted Dec 3 2026, batch 39, W1B7-O9) | M | after | U-F10-34, U-F10-36, U-F10-12 | none | features/F10-projects-roadmap.md:1569 |
| F10:U-F10-79 | UI: initiative Resources section (add link or file, reorder, remove) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | S | after | U-F10-78, U-F10-39 | none | features/F10-projects-roadmap.md:1570 |
| F10:U-F10-80 | Tests: after-release initiative parity (undo, label groups, `I-n` race, resources, visibility with groups) and E2E (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | M | after | U-F10-72, U-F10-75, U-F10-77, U-F10-79 | none | features/F10-projects-roadmap.md:1571 |

**Issue labels attached to an initiative, delete with Convert to a label, computed Initiative filter, Promote to initiative (batch 38, Dec 3 2026)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F10:U-F10-81 | Migration: `initiative_issue_labels` (+ unique `(workspace_id, label_id)`, composite FKs, guard trigger for group and archived labels, index, RLS) (after first release, Dec 3 2026, owner-adopted Dec 3 2026, batch 39; +1 table, 380) | S | after | U-F10-34, `data-model/02` 3.8 | none | features/F10-projects-roadmap.md:1572 |
| F10:U-F10-82 | API: attach, detach and list issue labels of an initiative (4.3), label delete and merge guard, sync provider `InitiativeIssueLabel`, picker field `include=initiative` (after first release, Dec 3 2026, owner-approved permission and set semantics, mechanics adopted with the owner's answers, batch 39) | M | after | U-F10-81, U-F10-36, U-F10-38, F04-U10 | none | features/F10-projects-roadmap.md:1573 |
| F10:U-F10-83 | API: initiative rollup issue block (`issues {total, completed, by_status_category, overdue}` over the RULE-82 set, `scope=all` and `direct`) (after first release, Dec 3 2026, set semantics owner-approved, rest owner-adopted, batch 39) | M | after | U-F10-49, U-F10-82 | none | features/F10-projects-roadmap.md:1574 |
| F10:U-F10-84 | API: computed `Initiative` filter and `initiatives` column for issues (registry field, SQL compile through projects and attached labels with descendants, Go evaluator, page-level lookup for the column) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | M | after | U-F10-82, F07-U02, F07-U04, F07-U07, F08-U19 | none | features/F10-projects-roadmap.md:1575 |
| F10:U-F10-85 | UI: initiative page Labels section (attach picker with type-to-filter, labels already on another initiative greyed with the initiative name when readable, chips with **Detach label**, **See issues** link, issue block of the rollup, no issue rows) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | M | after | U-F10-82, U-F10-83, U-F10-39 | none | features/F10-projects-roadmap.md:1576 |
| F10:U-F10-86 | UI: `Initiative` filter chip, filter builder entry and list column in the issue screens, JS query engine form (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39) | S | after | U-F10-84, F07-U18, F07-U19 | none | features/F10-projects-roadmap.md:1577 |
| F10:U-F10-87 | API: delete with Convert to a label (preview, start, job `initiative.convert_to_label`, chunked idempotent apply, finalise, progress SSE, status, cancel, audit entry, `converted_to_label_id` on `initiative.deleted`) (after first release, Dec 3 2026, concept owner-approved, mechanics adopted with the owner's answers, batch 39) | L | after | U-F10-36, U-F10-53, U-F10-82, F00-U14, F04-U18 | none | features/F10-projects-roadmap.md:1578 |
| F10:U-F10-88 | UI: delete dialog with Convert to a label (three steps, summary counts, progress toast and final toast, Archive instead link, name clash handling) (after first release, Dec 3 2026, concept owner-approved, layout adopted with the owner's answers, batch 39) | M | after | U-F10-87, U-F10-39 | none | features/F10-projects-roadmap.md:1579 |
| F10:U-F10-89 | Tests: attached issue labels (no double counting in the four overlap cases, detach, permission matrix, tenant isolation, label lifecycle, concurrent attach of one label to two initiatives (exactly one wins), filter parity, sync) and E2E | M | after | U-F10-82, U-F10-83, U-F10-84, U-F10-85, U-F10-86 | none | features/F10-projects-roadmap.md:1580 |
| F10:U-F10-90 | Tests: delete with Convert to a label (resume after kill, idempotent rerun, cancel, drift, permission, tenant, restore, large set with 100,000 issues, no data loss assertions) and E2E | M | after | U-F10-87, U-F10-88 | none | features/F10-projects-roadmap.md:1581 |
| F10:U-F10-91 | API and UI: Promote to initiative (create an initiative named after the project and link the project; one request through existing services, idempotent, nothing moved) (after first release, Dec 3 2026, owner-accepted Dec 3 2026, batch 39, owner accepted RULE-88, batch 39) | S | after | U-F10-36, U-F10-53, U-F10-55 | none | features/F10-projects-roadmap.md:1582 |

**Post-launch units named after the first release (GCP Pub/Sub queue, OCI Queue, Splunk HEC and syslog sinks, issues fast-follow contract tests; Dec 5 2026)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F04:F04-U39 | Contract tests, fast-follow operations (second pass of U19; after first release, owner decision Dec 5 2026 (B10), was slice ff) | S | after | F04-U19, F04-U15, F04-U16, F04-U37, F04-U38 | none | features/F04-issues-core.md:2424 |
| F22:U-34 | Splunk HEC and syslog sinks (right after launch) (after first release, owner decision Dec 5 2026 (B10)) | M | after | U-8 | none | features/F22-audit-retention-security-levels.md:1012 |
| F27:I55 | GCP Pub/Sub queue adapter and push endpoint (post-launch) (after first release, owner decision Dec 5 2026 (B10)) | M | after | I54, F00-U14, I52 | none | features/F27-infra-deploy-observability.md:1507 |
| F27:I57 | OCI Queue adapter (post-launch, service unverified) (after first release, owner decision Dec 5 2026 (B10)) | M | after | I56, F00-U14 | none | features/F27-infra-deploy-observability.md:1509 |

**F30 archive tiering (18 units, table kept in the doc, not counted)**

| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |
|---|---|---|---|---|---|---|
| F30:F30-U01 | Contract, schemas, error codes, settings and flag registry seeds | S | - | F04-U01 | none | features/F30-archive-tiering.md:462 |
| F30:F30-U02 | Migrations, store, per-table archive inventory, EXPLAIN check | L | - | F04-U05 F27-I02 | none | features/F30-archive-tiering.md:463 |
| F30:F30-U03 | Archive object format: frames, index, AES-GCM envelope, writer and reader | L | - | F27-I47 F27-I50 | none | features/F30-archive-tiering.md:464 |
| F30:F30-U04 | Tier job and verification state machine | L | - | F30-U02 F30-U03 F27-I36 F04-U31 | none | features/F30-archive-tiering.md:465 |
| F30:F30-U05 | Read path: restore-on-read, cache, merge, stub-aware handlers | L | - | F30-U03 F04-U17 F22 | none | features/F30-archive-tiering.md:466 |
| F30:F30-U06 | Write guard, unarchive, relations and merge rules | M | - | F30-U05 F04-U09 F04-U13 | none | features/F30-archive-tiering.md:467 |
| F30:F30-U07 | Sync exclusion and scope clamp | M | - | F30-U02 F17-U14 F17-U31 | none | features/F30-archive-tiering.md:468 |
| F30:F30-U08 | Search, filters, views, counts and relations on stubs | M | - | F30-U02 F07-U02 F07-U12 | none | features/F30-archive-tiering.md:469 |
| F30:F30-U09 | Retention, erasure, legal hold, workspace purge, export | L | - | F30-U04 F22 F21-U21 | none | features/F30-archive-tiering.md:470 |
| F30:F30-U10 | Usage metering, plan limits, billing counters | S | - | F30-U04 F25-U04 | none | features/F30-archive-tiering.md:471 |
| F30:F30-U11 | Admin UI: Admin > Data > Archive | M | - | F30-U01 F26-U21 | none | features/F30-archive-tiering.md:472 |
| F30:F30-U12 | Issue UI: badge, read-only view, include-archived toggle, command menu | M | - | F30-U05 F30-U08 F26-U15 | none | features/F30-archive-tiering.md:473 |
| F30:F30-U13 | Janitor, verification sampling, alarms, dashboards, runbook | M | - | F30-U04 F27-I20 | none | features/F30-archive-tiering.md:474 |
| F30:F30-U14 | Fixtures, fakes, contract tests | M | - | F30-U01 F27-I47 | none | features/F30-archive-tiering.md:475 |
| F30:F30-U15 | Integration, security, performance and e2e suites | L | - | F30-U05 F30-U06 F30-U07 F30-U08 F30-U09 F30-U12 | none | features/F30-archive-tiering.md:476 |
| F30:F30-U16 | External ids table, backfill, lookup API and stub search projection | M | - | F30-U02 F04-U05 | none | features/F30-archive-tiering.md:477 |
| F30:F30-U17 | Stub search setting, `archive.rebuild_stubs` job, cost estimate | M | - | F30-U16 F30-U04 F30-U05 | none | features/F30-archive-tiering.md:478 |
| F30:F30-U18 | UI: archived search results, stub-search settings and rebuild progress | M | - | F30-U16 F30-U17 F30-U11 F07-U12 | none | features/F30-archive-tiering.md:479 |
<!-- END GENERATED: skipped-units -->

Order in which the groups come back into the plan (**proposal**, see SEQUENCE.md): F05 and F21 later units first (no spike), then F17c with F26c once S13 has run, then F30 with its two F21 units after S12 and counsel review. Nothing here is on the critical path.

## 2. Held back from the Wave 1 batches (maintained by hand)

Source: `build/WAVE1-BATCH1.md` (merged: U01, U02, U03, U04, U42 into `draqen-api` main `91544a1`), `build/WAVE1-BATCH2.md` (merged: U05, U08, U25, U41, U56, U72, U73, F27-I47 into `draqen-api` main `bdf8ce6`), `build/WAVE1-BATCH3.md` (merged: U06, U09, U10, U12, U22, U48, U75 into `draqen-api` main `903c6a5`), `build/WAVE1-BATCH4.md` (merged: U80, U07, U17, U40, U18, U82, U11, U52 into `draqen-api` main `c7a3bb7`), `build/WAVE1-BATCH5.md` (merged: U81, U76, U62, U55, U19, U14, U77 into `bb3ce00`; U29 not merged), `build/WAVE1-BATCH6.md` (merged: U95, U87, U79, U63, U58, U88, U13, U16 into `a840573`; then the U58 follow-up #51 into `8e544e5` and U29 #34 into `b093f51`), `build/WAVE1-BATCH7.md` (proposal, awaiting owner approval; baseline `b093f51`).

| # | Unit | Held back from | Reason | Moves to |
|---|---|---|---|---|
| H1 | F28-U24 MCP reference resolver | batch 1 (weakest pick, dropped, not merged) | Needs services 01, 02, 03 and a local Postgres for its EXPLAIN test (`testdb` is U07) | batch 3 or later |
| H2 | F00-U05 DB layer | batch 1 | Needs U01 and U02 merged | batch 2 (proposed) |
| H3 | F00-U25 Lints | batch 1 | Needs U01; merges last in batch 2 so it can lint the other seven | batch 2 (proposed); drop order if capacity is short: I47, U41, then U25 to batch 3 |
| H4 | F00-U41 Registry aggregation codegen | batch 1 | Needs U03 | batch 2 (proposed) |
| H5 | F00-U56 Foundation contract components | batch 1 | Needs U04 | batch 2 (proposed) |
| H6 | F28-U01 Contract merge tool | batches 1 and 2 | Needs the `_base.yaml` of U56; running in parallel would need a stub that couples two PRs | batch 3 |
| H7 | F00-U40 | batch 1 | Needs U12 events (merged batch 3) | **done**: U40 merged in batch 4 (`draqen-api` #22) |
| H8 | F27-I47 Ports package | batch 2 (optional 8th) | Interfaces and fakes only; signatures freeze, so it needs the same owner sign-off as U42 | first to drop from batch 2; a later batch |
| H9 | F00-U06 migrations runner, U07 testdb | batch 2 | Need U05 merged; U06 merged in batch 3 | U07 **merged in batch 4** (`draqen-api` #25) |
| H10 | F00-U09 tenancy resolver, U10 authz, U11 visibility, U12 events | batch 2 | U09, U10 and U12 are in batch 3 (U05 and U08 merged); U11 needs U10, so batch 4; the `authz.Plan` terms accessor is proposed in `WAVE1-BATCH3.md` section 9 (D1 below) | U09, U10, U12 merged in batch 3; U11 **merged in batch 4** (`draqen-api` #29) |
| H11 | F00-U43 resolver, U44 router | batch 2 | Need U05 (merged); U43 also needs the control-store schema and U07, U44 the multi-company runtime | batch 5 or later (U44 behind the AWS and Neon spikes) |
| H12 | F00-U43..U55 runtime, F27-I01..I03 and anything needing Neon, AWS or CDK | batches 1 and 2 | External services; U55 (Neon specifics) and the U44 runtime wait for S4 and the Neon key | after the AWS and Neon spikes (section 3) |
| H13 | F12-U00 collab spike | batches 1 and 2 (excluded by instruction) | Collab is off by default; lock mode is the default path (S2b); S2 report exists, real-AWS confirmation pending | only if collab is scheduled, after the AWS sandbox run |
| H14 | F08-U03, F04, F05, F06, F09 to F26 units | batches 1 and 2 | Their real dependencies (tables, services, contracts of other features) are not merged; units whose dependency text is free ("F3 kit", "01 tables") are not counted as unblocked | later batches, by dependency level (SEQUENCE.md) |
| H16 | F00-U13 relay, U14 queue and jobs, U15, U16, U19, U20, U21, U23 | batch 4 selection | U14 needs the `jobs` tables (U81); U19 and U20 need U18 (merged batch 4); U13, U15, U16 need U14; U21 needs U20; U23 needs U13 to U16, U19 to U21 | **U14 and U19 merged in batch 5**; **U13 and U16 merged in batch 6** (`draqen-api` #46, #43); U15 (needs AWS or Floci), U20 (needs the settings tables U96), U21, U23 and U24 in batch 7 and later (proposal `WAVE1-BATCH7.md`) |
| H17 | F00-U62 NextSyncID helper and lock-order lint, U63, U65 per-user cursor, U67 partition job | batch 4 selection | U62 `dbtest` needs `workspace_sync` (U80, merged); `NextSyncID` already exists (U12), so U62 is the lint; U63 needs U62; U65 and U67 add migrations named `0008_` and `0010_` while the runner takes timestamp names (O22) and U67 must reuse U80's `partition_registry` | **U62 merged in batch 5**; **U63 merged in batch 6** (`draqen-api` #44, on the real roles of U58); U65 and U67 after the rename (proposal `20260101000700_user_cursor.sql`, `20260101000800_partition_classes.sql`; batch 6 used `...000500`, `...000505`, `...000510`, `...000515`, so `...000520` to `...000590` and `...000600` (U96) are taken or reserved) |
| H18 | F00-U76 shared registry decoder, U77 CI wiring, U78 spectral baseline, U79 allow-list burn-down, U81 platform runtime tables, U83 credential expires_at, U84 events lints | batch 4 selection | U76 after U82 (merged); U77 edits the Makefile (owner CI PR); U78 needs F28-U01; U79 edits `db/open.go` (after U55); U81 waits for the owner choice (O22); U83 waits for O23; U84 is a fill-in | **U76, U77, U81 merged in batch 5**; **U79 merged in batch 6** (`draqen-api` #41; the allow baseline is 1); U78 after F28-U01; U83 unchanged; U84 a fill-in of batch 7 |
| H19 | F00-U29 tenant-isolation suite (PR #34), U57 oracle suite, U61 zero-rows suite | batches 5 and 6 | **U29 (#34) merged Dec 2 2026 (`b093f51`, five review rounds)**; U57 still needs F04-U36; U61 needs U57 (U29 no longer blocks it) | U57 and U61 stay held; the U29 exemptions that remain end with F00-U97 (marker `internal/platform/ratelimit/.u97-pgstore-landed`); which of the 17 table decisions the owner approved before the merge is UNVERIFIED (batch 38a) |
| H20 | F00-U59 definer lint, U60 two-step claim helper, U64 audit sealer, U66 epochs, U97 limiter store, U98 Neon suites on real roles, U99 CI follow-ups, U85 inbox claim, U96 settings tables | batch 6 selection | U58 merged; U97, U59, U60 and U85 depend on the limiter and relay definer interfaces (W1B6-3, W1B6-4, owner-approved, follow-up PR in flight); U96 first, then U20 | batch 7 (**approved Dec 3 2026, batch 39**; `WAVE1-BATCH7.md`) |
| H15 | F00-U74 fragment extension normalisation | proposal only (id reserved, no row; follow-ups U75 to U79 added in batch 24) | Not in U56's card; must exist before F28-U01 and before any fragment is merged with the U04 generator | needs owner approval (O11) |

The units of section 1 are also held out of every batch. F28-U24 was dropped from batch 1 by choice, not by dependency.

## 3. Units that need external services, and the spikes that gate them

Source: `spikes/README.md` (Dependencies and go/no-go tables, AWS sandbox plan), `HANDOFF.md` sections 5 to 7, `build/WAVE1-BATCH2.md` section 1.

### 3.1 State, units and days per spike (GENERATED)

<!-- BEGIN GENERATED: external-units (python3 tools/work-units/skiplist.py) -->
Spike gates come from `spikes/README.md` (Dependencies table). A spike counts as **run** only when its report file exists in `spikes/reports/`; state below is read from the file system. Unit ids are checked against the work-unit data.

| Spike | Report | State | Units gated | Days | Needs |
|---|---|---|---|---|---|
| S4 Lambda cold start + DB modes | `S4-report.md` | **not run** (blocked: AWS sandbox approval; Neon key now due) | 9 | 12.5 | AWS sandbox (us-east-2) and the Neon key; Neon is the default database, so the Neon arm decides the defaults |
| S6 Hybrid push | `S6-report.md` | **not run** (blocked: AWS sandbox) | 4 (+1 id not in the table: F17:F17-U32) | 3.5 | AWS sandbox; push is off by default, so only the push half waits |
| S9 Tier move by logical replication | `S9-report.md` | **not run** (blocked: AWS sandbox) | 23 | 33.5 | Docker Postgres locally, RDS pair in the AWS sandbox; Neon optional |
| S10 Fair queueing | `S10-report.md` | **not run** (blocked: AWS sandbox) | 4 (+1 id not in the table: F17:F17-U32) | 5.0 | Docker or Floci locally, SQS and Lambda in the AWS sandbox |
| S8 re-run (restrictive RLS cost, H14 Neon parity) | `S8-report.md` | report present (GO-WITH-CHANGES); re-run and Neon parity not run | 5 | 8.0 | Neon key for H14; report exists (GO-WITH-CHANGES), the re-run list is the open part |
| S2 / S2b real-AWS confirmation | `S2-report.md`, `S2b-report.md` | report present (GO); real-AWS confirmation not run | 3 | 9.0 | AWS sandbox; collab is off by default, lock mode is the default path |
| S13 AES-GCM segment overhead | `S13-report.md` | **not run** (brief only) | 8 | 11.0 | browsers only (Chromium, Firefox, WebKit); no AWS |
| S12 Archive restore latency | `S12-report.md` | **not run** (brief only) | all 18 F30 units (not counted) | 23.0 | S3 or object store measurement; counsel review is a separate gate |
| S11 Fleet + PoolSet, schemas per database | `S11-report.md` | **brief missing** | 0 | 0.0 | brief not written; gates selling the schema tier or any silo (D-MC-12, D-MC-16), no work-unit id |

Units per spike:

| Spike | Unit | Name | Size | Slice |
|---|---|---|---|---|
| S4 | F00:U05 | DB layer | L | - |
| S4 | F00:U55 | Neon DB mode specifics (`dbAccess=neon` default) | M | - |
| S4 | F27:I02 | `migrate` bootstrap action for the DB roles (the SQL script is F00-U58, merged batch 6) | S | - |
| S4 | F27:I05 | Data stack: RDS (`dbAccess=rds`, selectable mode) | M | - |
| S4 | F27:I06 | RDS Proxy mode (Neon moved to I70-I72) | M | - |
| S4 | F27:I13 | Compute stack: api, authorizer, HTTP API | L | - |
| S4 | F27:I70 | Neon data stack: SSM DSN parameters, `neon.*` config, synth checks (region list, plan vs PrivateLink, concurrency x PoolMax < 10,000, no VPC) | M | - |
| S4 | F27:I71 | `dq neon bootstrap\|rotate\|branch\|doctor` and Neon API client | L | - |
| S4 | F27:I72 | Neon DR: nightly dump job, standby project and logical replication, `dq db restore-dr`, `dq failover` Neon path, restore drill | L | - |
| S6 | F17:F17-U33 | Hybrid channel policy (`realtime.mode`; legacy name `rt.mode`) | S | b |
| S6 | F26:F26-U14 | Delta, poll loop, apply, tombstones, rescope (issues, metadata, `Notification`) | M | - |
| S6 | F27:I15 | Realtime: stream Function URL and collab WebSocket API (both gated) | M | - |
| S6 | F27:I35 | Hybrid realtime infra: separate push WebSocket API, fan-out, poll sizing, kill switch | M | - |
| S9 | F00:U43 | TenantResolver, placement cache, control store | M | - |
| S9 | F00:U44 | db.Router and PoolSet | L | - |
| S9 | F00:U45 | Placement fence and set_context extension | M | - |
| S9 | F00:U46 | Fleet migration runner | L | - |
| S9 | F00:U47 | Admission gate, per-company limits and queue fairness | L | - |
| S9 | F00:U48 | Tenant KMS (envelope) and tenant cache keys | M | - |
| S9 | F00:U49 | Per-placement fan-out for relay, scheduler and workers | L | - |
| S9 | F00:U50 | Tenant-table registry generator and move/restore tooling | L | - |
| S9 | F00:U51 | Isolation negative suite N1 to N14 | L | - |
| S9 | F00:U52 | Tenancy lints | S | - |
| S9 | F00:U53 | Tenant observability fields and metrics | S | - |
| S9 | F00:U54 | Runbooks for fleet and pools | S | - |
| S9 | F25:U45 | Control-plane migrations and seeds | M | - |
| S9 | F25:U46 | Provisioning orchestrator | L | - |
| S9 | F25:U47 | Move orchestrator (tier and database moves) | L | - |
| S9 | F25:U48 | Lifecycle: suspend, read-only, export, delete, crypto-shred, restore-one-company | L | - |
| S9 | F25:U49 | Support access: grants, consent, session, expiry | M | - |
| S9 | F25:U50 | Operator tier and scopes (after first release, batch 27) | M | after |
| S9 | F25:U51 | Tenant summary, usage rollup and cost report | M | - |
| S9 | F25:U52 | Console API: companies, placements, limits, moves, fleet | L | - |
| S9 | F25:U53 | Console UI: companies list, detail, placement card, create dialog, move wizard, limits | L | - |
| S9 | F25:U54 | Console UI: fleet and databases, support access pages; company Admin support access page | L | - |
| S9 | F25:U55 | Lifecycle e2e and runbooks | M | - |
| S10 | F27:I08 | Messaging stack: queues, DLQs, scheduler | M | - |
| S10 | F27:I14 | Workers, scheduler targets, ESMs | M | - |
| S10 | F27:I37 | Instance Jobs API (queues, ticks, kinds, runs) | L | - |
| S10 | F27:I38 | `dq job`, `dq tick`, `dq queue` commands | M | - |
| S8 | F00:U10 | authz engine | L | - |
| S8 | F00:U11 | Visibility composer and layers | L | - |
| S8 | F00:U12 | events.Unit, outbox, change_log, sync id | L | - |
| S8 | F04:F04-U05 | Event writer (issue_events, outbox, change_log, sync_id) | M | core |
| S8 | F26:F26-U13 | Bootstrap protocol (manifest, chunks, resume, progress) | M | - |
| S2 | F12:F12-U00 | Wave 0 collab spike | L | - |
| S2 | F12:F12-U17 | Shared editor package + parity profiles | L | - |
| S2 | F27:I15 | Realtime: stream Function URL and collab WebSocket API (both gated) | M | - |
| S13 | F17:F17-U42 | Browser store keys: table, derivation, epochs, rotation and revoke core | M | c |
| S13 | F17:F17-U43 | Storage-key endpoints, rate limits, revoke consumers, events | L | c |
| S13 | F17:F17-U44 | Strict data rules policy: overlay, enable and disable, delivery, entitlement gate, hook registry | L | c |
| S13 | F17:F17-U45 | Admin UI: Strict data rules page and Data > Local data section | M | c |
| S13 | F26:F26-U48 | Crypto layer in the sync worker: key client, codec, locked state, key sharing, graceful re-key | L | c |
| S13 | F26:F26-U49 | Strict profile applier: policy watcher, plaintext to encrypted generation, caps, memory mode | M | c |
| S13 | F26:F26-U50 | UI: Locked screen, strict banners, devices in Preferences | M | c |
| S13 | F26:F26-U51 | Encrypted-case test suite and benchmark harness | M | c |

**Units whose title, files or acceptance mention Neon:** 17 (F00 9, F27 8). They need a real Neon project for their database-backed acceptance, or a documented skip:

F00:U05, F00:U102, F00:U44, F00:U55, F00:U58, F00:U60, F00:U77, F00:U98, F00:U99, F27:I02, F27:I04, F27:I06, F27:I25, F27:I26, F27:I70, F27:I71, F27:I72
<!-- END GENERATED: external-units -->

### 3.2 What blocks them, in order (maintained by hand)

| Step | What | State on Nov 23 | Blocks |
|---|---|---|---|
| E1 | Neon project and key (`NEON_API_KEY`, `NEON_DATABASE_URL`, same region as the spike Lambda, `aws-us-east-2`) | **Not recorded as received.** The owner said on Nov 21 it arrives Nov 22, so it is now due. Environment variables only, never in chat, files or commits | every Neon arm: S4 Neon arm (primary mode), S8 H14 parity, S9 optional arm, F00-U55, F27-I70..I72 acceptance |
| E2 | CDK app and load harness in `spikes-work/aws/` (no cost), then `cdk diff`, resource list and cost estimate shown to the owner | Not written | owner approval of the USD 98 ceiling (S4 40, S6 25, S2 confirm 8, S2b confirm 7, S9 10, S10 8; prices UNVERIFIED) |
| E3 | AWS sandbox run: profile `default`, us-east-2 only, resources `dqspike-*` | **Not run**; account check and read-only permission check come first | S4, S6, S2 and S2b confirmations, S9 RDS part, S10 |
| E4 | S4 (RDS and Lambda arms first, Neon arm after E1) | **Not run**; report not written | F00-U05 defaults, F27-I02, I05, I06, I13, I70..I72, the `dbAccess` default |
| E5 | S6 push profiles A to D and soak | **Not run**; push is off by default, so only F17-U33, F27-I35, the stream half of F27-I15 and F26-U14 wait | `pushTransport` default |
| E6 | S2 and S2b real-AWS confirmations (S-1, S-2, S-5, S-6; polling p95; lock burst) | **Not run** | F12 `Y` units and the lock-mode cost line |
| E7 | S9 tier move (local part can run any time on Docker; RDS part in E3) | **Not run**, brief only | silo tier, F00-U43..U54 acceptance, F25 move wizard, DDL rule for tenant tables (replica identity) |
| E8 | S10 fair queueing | **Not run**, brief only | F27 queue and worker constructs, `queue_weight`, `jobs_max_running`, F17-U32 |
| E9 | S8 re-run: restrictive RLS cost, `workspace_sync` at 200 tx/s, per-`Admit` upsert, claim latency, 250-item batch; admin `list_my_assigned`; cold-cache RDS numbers | **Not run** | F00-U10, U11, U12 numbers, F04-U05, F26-U13 chunk size, the UNVERIFIED limiter numbers of R2-X6 |
| E10 | Teardown proof: tag query returns zero `dqspike-*` resources; bootstrap stack removed if we created it | Not applicable until E3 | closing the sandbox |

What Wave 1 can do meanwhile: batches 1 and 2 contain no unit that needs Neon, AWS or CDK. Any DB-backed test sits behind a `dbtest` tag and is reported as skipped, never as passing.

## 4. Spikes and reviews skipped or not run (maintained by hand)

Cross-check from the file system:

<!-- BEGIN GENERATED: spike-reports (python3 tools/work-units/skiplist.py) -->
Reports present in `spikes/reports/` (12): `S1`, `S2`, `S2b`, `S3`, `S5`, `S7`, `S8`, `S9-local`, `SL1`, `SL2`, `SL3`, `SL3b`.

Briefs without a report (not run): `S10`, `S12`, `S13`, `S4`, `S6`, `S9`. Spike ids with no brief: S11 (listed in `multi-company-deployment.md` D-MC-12 and D-MC-16).
<!-- END GENERATED: spike-reports -->

| # | Item | State | Why | Entry or trigger | Source |
|---|---|---|---|---|---|
| R1 | S4 Lambda cold start + DB modes | not run | needs AWS sandbox and the Neon key (3.2) | E1 to E3 | `spikes/README.md` row 4 |
| R2 | S6 hybrid push | not run | needs AWS sandbox; push off by default | E3 | row 6 |
| R3 | S9 tier move | not run, brief only | AWS RDS part; local part is free | before any silo is sold | row 9 |
| R4 | S10 fair queueing | not run, brief only | AWS part | before any silo is sold | row 10 |
| R5 | S11 fleet + PoolSet, max schemas per database | **brief missing** | never written (D-MC-12, D-MC-16) | write the brief before the schema tier or any silo is sold | `multi-company-deployment.md` sections 14 and 15 |
| R6 | S12 archive restore latency and bytes per table | not run, brief only (1.75 d) | F30 is after the first release | F30 entry criteria (F30 1.5) | `spikes/S12-archive-restore-latency.md` |
| R7 | S13 AES-GCM segment overhead | not run, brief only (1 d) | F17c and F26c are after the first release; the 50k-issue cost in `browser-database.md` 16.9 stays an estimate | before F17-U42 or F26-U48 | `spikes/S13-aes-gcm-segment-overhead.md` |
| R8 | F12 collab spike: real-AWS confirmation of S2 | deferred | collab is off by default, highest plan only; lock mode is the default path | collab scheduled for a workspace | S2 and S2b reports, F12 section 10 |
| R9 | S2b real-AWS polling confirmation, Chrome background-tab heartbeat check | not run | AWS sandbox | E3 | `spikes/README.md` row 2b |
| R10 | S8 Neon parity H14, admin `list_my_assigned`, cold-cache RDS numbers, restrictive-RLS re-run | not run | Neon key; re-run list in R2-X6 | E1, E9 | `spikes/reports/S8-report.md` |
| R11 | S7 acceptance gates: Firefox and WebKit, real device, Chrome trace | not run | the local run was Chromium only | build and test phase | `spikes/README.md` row 7 |
| R12 | S1 adoption-rule override "owner to confirm"; Floci gaps (authorizer cache, streaming abort, SES inbound, RDS Proxy, CodeDeploy canary) | open | covered by a nightly real-AWS smoke that does not exist yet | CI build | row 1 |
| R13 | SL1 real touch and pen on iPhone, iPad, Android; DnD keyboard announcements | moved to the build and test phase (owner, Nov 21) | needs hardware | written test cases, not launch blockers | `spikes/MANUAL-CHECKS.md` section 1 |
| R14 | SL2 chart: real-pointer p95, VoiceOver and NVDA reading, colour-filter check | moved to the build and test phase (owner, Nov 21) | needs hardware and a person | same | `spikes/MANUAL-CHECKS.md` sections 2 and 3 |
| R15 | SL3 diff viewer screen-reader reading | moved to the build and test phase | same | same | `spikes/MANUAL-CHECKS.md` section 2c |
| R16 | SL3b follow-ups: Firefox cold TS 343 ms and Go 163 ms stay behind plain text; precompiled grammars rejected | SL3b **was run** (GO, conditional); the HANDOFF line "not run" is stale | F29 follow-up | F29 viewer unit | `spikes/reports/SL3b-report.md` |
| R17 | SL2 "newer chart options" research | UNVERIFIED (web search HTTP 402) | tool failure | redo once search works | `spikes/reports/SL2-report.md` section 8 |
| R18 | Keyboard layout checks on real layouts (leader chord `Mod+Shift+Space`, eight replaced browser-reserved bindings) | moved to the build and test phase (owner, Nov 21); the synthetic test passes | needs real keyboards | written test cases | `review/keyboard-manual-check.md`, `tools/keymap-layouts/layout-test.mjs` |
| R19 | Counsel review of the retention numbers (30 day non-current versions, 35 day backups) and every legal claim in F30, F22, F17: GDPR, trial-abuse hashing, ban text, OCI terms | not done | owner task | before F30 is scheduled; before launch for ban and retention text | `review/round3/FINAL-STATUS.md` T4; HANDOFF section 5 |
| R20 | Goldfish round 4; Goldfish review of `PLAN-FOR-REVIEW.md`; Goldfish re-review of `draqen-api` and `draqen-ui` (owner item 5, Nov 21) | **not run**. Done so far: API docs rounds 1 and 2, UI rounds 1 and 2, data model and dependency round 3. No record of a repo re-review before Wave 1 batch 1 | the owner starts Goldfish in a separate session | owner decision | `HANDOFF.md` sections 3 and 8; DECISIONS-ANSWERED, owner decisions Nov 21 |

## 5. Deferred, rejected or still open review findings (maintained by hand)

Status words: **deferred** = accepted, work later; **rejected** = not a defect or wrong, reason given; **open** = needs the owner or a spike.

### 5.1 F00-U00 and Wave 1 batch 1 (`review/pr1-f00-u00/`, `review/wave1-batch1/`, DECISIONS-ANSWERED batches 21 and 22)

| # | Finding | Status | Reason | Closes when |
|---|---|---|---|---|
| D1 | PR1-D1 `authz.Plan` exposes no L3 terms for `visibility.LayerProvider` (`Terms()` accessor) | deferred | adding it later breaks every `Plan` implementation | proposal: `Terms() []Term` added by U10 (`WAVE1-BATCH3.md` section 9), awaiting owner |
| D2 | PR1-D2 module path `github.com/manish96170/draqen-api`, Go 1.26 pin, `db.Config.Profile` zero value fails closed | deferred (owner) | docs follow the code; the owner has not confirmed | owner confirms |
| D3 | PR1-D3 `files.Presigner` and `App.Files` | deferred to F05-U05 | no file service in F00 | F05-U05 |
| D4 | PR1 R2-M06 the SQS port needs `Subscribe` | **rejected** | Lambda consumes through the event source mapping; unsupported by design | never |
| D5 | W1B1 M04 gate schema: F00 `GateInfo{RuleID, Message, Missing}` vs F06 4.3 and conventions `gates[]` | open (owner) | two specs disagree | owner picks (O1) |
| D6 | W1B1 U03 per-event `Topics` vs the events.md 5.1 pattern table | open (owner) | derived per event from its codes | owner picks (O2) |
| D7 | W1B1 U42 `Placement.Epoch` through a `Resolver.Epoch` method | **rejected** | the spec has no such method; the epoch comes through `Resolve` | never |
| D8 | W1B1 U04 M07 reviewer wanted `1/object` accepted | partly rejected | the rejection is deliberate fail-closed behaviour | never |
| D9 | W1B1 U42 M01 `fanout` and `tenantcache` missing from the card | deferred into units F00-U72 and F00-U73 | not in the U42 file list | batch 2 |
| D10 | Scheduler origin mapping for `reqctx.ForJob` (no `scheduler` actor type, S9) | deferred | needs S9 and the tenancy actor model | S9 patch |
| D11 | Committing generated Go; CI needs a docs checkout and `python3` for the U03 generators | deferred | decision not taken; the CI PR belongs to the owner | O9 |
| D12 | Owner and billing exceptions for suspended and pending_deletion statuses | deferred | belongs to U47 | U47 |
| D13 | Normalising fragments that use `x-rate-limit-cost`, prose `x-rate-cost`, `x-internal`, `x-draqen-*`, `x-atom` | deferred | not in U56; proposed unit F00-U74 | O11 |
| D14 | Flaky baseline `testkit/TestQueueKeepsOtherQueuesAndDeliversLivePublishes`; 122 spectral warnings | deferred | recorded, not fixed inside a unit PR | a CI hygiene unit |

### 5.2 API conventions and API docs reviews (`docs/review/api-docs/`, `api-docs-round2/`, conventions page section 18)

| # | Finding | Status | Reason | Closes when |
|---|---|---|---|---|
| A1 | X5 `entitlement_required` 402 (F19) vs 403 (F00) | open | code defaults to 403; 402 through instance config `api.entitlement_status` | O3 |
| A2 | X6 write cost 5 + 0.1 per field (F19) vs 2 (F21) | open | no decision recorded | O4 |
| A3 | X8 tie rule for equal gate `position` | open (owner F06) | no decision recorded | O5 |
| A4 | X10 ADR-010 text stale against the conventions page | open | ADR not edited | O6 |
| A5 | H5 duplicate F29 id: rename `F29-mock-coverage.md` | **not applied** | `draqen-mock-ui/scripts/hub-sync.mjs` names the path | when the hub script is updated |
| A6 | Embedded OpenAPI YAML of F04 4.12 and F19 4.2 only patched; the 35 `draqen-api/contract` fragments are placeholders | deferred | full re-derivation is the paste unit F28-U39 (with F00-U56, F04-U01, F19-01, F28-U01) | paste check run (`contract/PASTE-LOG.md`) |
| A7 | G1 to G3 missing capabilities (round 1) | **rejected** as defects, accepted as non-goals | not in decided scope; claims about Linear and Jira were from memory (UNVERIFIED) | never |
| A8 | F5 and E6 missing Alternatives and Risks sections | **rejected** (partly) | repo standard v2 did not require them; added later in round 3 AB-12 for S1, F05, F17, F21, F30 | done for those docs |
| A9 | D5 `api_usage_hourly` has no writer | **rejected** (partly) | F19-03 and F28 R-F28-3 define the batched writer | never |
| A10 | Round 2 numbers marked UNVERIFIED or proposal: mint limit 10 per session per hour, MCP workspace cap, derived `save_*` key, limiter capacities | open | need the S8 re-run and a limiter measurement | E9 |
| A11 | MCP, OpenAPI 3.1 generator, Postgres subtransaction and Neon throughput claims | UNVERIFIED | reviewer recall | measured in a spike |

### 5.3 UI design reviews (`docs/review/ui-design/`, `ui-design-round2/`)

| # | Finding | Status | Reason | Closes when |
|---|---|---|---|---|
| U1 | C6.o old counts and `Mod+;` inside decision records | **rejected** | records keep the original item text on purpose | never |
| U2 | C7.a1 "review paths dead" and C7.h out-of-set links | **rejected** | the targets exist (19 citations checked) | never |
| U3 | C10.b canvas fallbacks, print, RTL, pseudo-locale CI | deferred (batch 17 D7) | not needed for launch | after launch |
| U4 | C12.c ship only `poll_interval_s`, defer the resolver and plan floors | partly rejected | the ADR-012 amendments are owner decisions and stay | never |
| U5 | C15.b `SyncTombstone.reason` vs F30 `tiered` | deferred | moot while F30 is not counted | F30 entry criteria |
| U6 | N.11 GDPR erasure through backups vs the 30-day claim | not checked, UNVERIFIED | needs counsel and a read of backup retention | R19 |
| U7 | C15.e ADR statuses (ADR-008, ADR-013, ADR-014 Proposed) | ADR-008 is **Accepted** (batch 17 D8, Nov 22; the ADR file says Accepted); ADR-013 and ADR-014 are still Proposed and open | a status change is the owner's | O19 |
| U8 | Mock palette change (MOCK-TODO 15), F27-I35 deferral, admin spec slimming | deferred | mock code not edited during review | mock work |

### 5.4 Round 3 data model and dependency review (`docs/review/round3/FINAL-STATUS.md`)

| # | Theme | Status | Remaining item |
|---|---|---|---|
| T1 | Tenant isolation foundation | partly | `SET LOCAL ROLE` through the Neon pooler unverified (S4 step 12); the two-pool fallback is written in ADR-011 |
| T2 | Security-level and customer visibility leaks | partly | matrix tests S1-T01..T30 specified, not written; F18 rule flag and F16 inbound attachment gate not read; the p95 load criterion needs the S8 re-run |
| T3 | Write serialisation and hot rows | partly | load gates (32 concurrent creators, 200 tx/s with notification writers) not run; sequence-plus-horizon rejected, not measured |
| T4 | Retention, erasure, partitioning, legal hold | partly | counsel review of the 30 and 35 day numbers; F30 unscheduled until S12 |
| T5 | Scope and launch slices | fixed | F22 security units are tagged by a slice paragraph, not split into numeric units until scheduled |
| T6 | Contract drift between docs | partly | CI contract diff job (F19 RULE-5a) not built; X5, X6, X8, X10 open; F28 SDK verifier alignment unchecked |
| T7 | Untrusted input and egress | partly | all caps are proposals; fuzz and bomb tests not written; ClamAV cost on Lambda UNVERIFIED |
| T8 | Cost on scale-to-zero and serverless | **open** | F17 cost figures UNVERIFIED (reviewer arithmetic about 10 times); S13 and a stream cost run; the ADR-011 one-minute tick text (06 28.13.4) not updated |
| T10 | DDL, migration, structure | fixed | one dangling reference and 6 tables without parsed columns remain (pre-existing) |
| T11 | Self-containment and patch layering | partly | AB-11 leftovers in F05, F17, F21; AN-11 `//` comments in json fences; AN-10 section pointers in `02` |
| T12 | Tables cut until legal sign-off: `account_identifiers`, `trial_abuse_signals`, `automation_detections` | deferred | legal review (R19) |

## 6. Open owner decisions with the proposed pick (maintained by hand)

All picks are proposals until the owner answers; none is binding. The owner's usual answer is "take your picks" (the recommended option).

| # | Decision | Proposed pick | Source |
|---|---|---|---|
| O1 | M04 gate schema | F06 4.3 and the conventions win: additive `GateFailure` builder, `GateInfo` kept as legacy | batch 22 W1B1-O1 |
| O2 | U03 `Topics` | keep derived per event | batch 22 W1B1-O2 |
| O3 | X5 entitlement status | keep default 403, 402 through instance config `api.entitlement_status`; update the F19 text | batch 21, conventions section 7 |
| O4 | X6 write cost 5 + 0.1 per field vs 2 | no proposal recorded; suggestion: F19 value is the default, F21 a documented override | conventions section 18 |
| O5 | X8 tie rule for equal gate `position` | no proposal recorded (owner F06); suggestion: lowest id | conventions section 18 |
| O6 | X10 ADR-010 refresh | edit ADR-010 to point at the conventions page (suggestion) | conventions section 18 |
| O7 | Module path, Go 1.26 pin, `db.Config.Profile` zero value | keep as merged | PR1-D2 |
| O8 | `authz.Plan` terms accessor shape | merged in U10 as proposed (`Terms() []Term`, `Term{Kind, Col, IDs, Negated, Group, Strs}`); awaiting owner confirmation | PR1-D1 |
| O9 | Commit generated Go; CI gets a docs checkout and `python3` | do not commit; the owner adds a small CI PR | batch 2 question 6 |
| O10 | Batch 2 size | 8 units; drop I47, then U41, then U25 if capacity is short | batch 2 question 1 |
| O11 | New unit F00-U74 to normalise fragment extensions before F28-U01 | approve, size S to M | batch 2 question 3 |
| O12 | Renames of `f21-data.yaml` to `import-sync-export.yaml` and `f22-audit-retention-security.yaml` to `audit-retention-security.yaml` (U56 acceptance; module-slug naming rule) | **owner-confirmed Dec 5 2026 (B44-4); applied in the F21, F22, F28 docs, `repo-layout.md` and `19-build-order.md` (batch 45)** | batch 2 question 4 |
| O13 | Add the pre-review self-check to the implementer prompt | yes | batch 2 question 5 |
| O14 | Branch protection on `draqen-api` main still holds the required checks | confirm | batch 2 question 7 |
| O18 | Batch 2 open proposals (awaiting owner): `Router.Probe` on the frozen `Router` (U05 M04); `Deps.Middleware` (U08 M13); `lintkit` package, `allow.baseline` 1 to 4 and the M07 flag exemptions (U25); M06 auth entry point with U23 and identity; M05 `is_admin` from identity; scheduler timeouts 60 s statement and 5 min wall; F00-U48 `key.go` ownership; M04 gate schema; U03 `Topics`; 30 s fan-out default and `Result`/`SkipReason`; `MustKey` and the cache boundary rule; F30 and F17 key wrapping | recorded as proposals, none decided | `review/wave1-batch2/*-RESOLUTION.md`, DECISIONS-ANSWERED batch 24 |
| O19 | Batch 3: `Deps.Middleware`, `Plan.Terms()`, SQL classifier for `migrationlint` (`pg_query_go` cgo or fail-closed tokenizer), batch size 7 | proposals in `WAVE1-BATCH3.md` section 9 | batch 3 |
| O20 | Follow-up units added in batch 24: U75 contract dedupe (M), U76 shared registry decoder (S), U77 CI wiring for generators and lints (S), U78 spectral baseline (S), U79 allow-list burn-down (S) | approve ids and sizes | DECISIONS-ANSWERED batch 24 |
| O21 | Batch 4: size 8 (U80, U07, U11, U17, U18, U40, U52, U82), new units U80 and U82 | proposals in `WAVE1-BATCH4.md` section 9 | batch 4 |
| O22 | Platform runtime tables (U81: one unit versus per-unit migrations) and migration file names (`0006_` to `0012_` versus the runner's timestamp form) | proposals in `WAVE1-BATCH4.md` section 9 | batch 25 |
| O23 | Credential `expires_at` in `reqctx` (U83), share-level clamp (U10 B04) | approve the additive field | batch 25 |
| O24 | Batch 3 open proposals (awaiting owner): U10 B04, M04, M05, M08 to M12; U12 B03, M01, M03, M05, M04 and M07 follow-ups (U84); U48 M04 GCM nonce budget (recommend per-message subkeys); U22 M03, M06, email hash HMAC; U06 lock key and role name, `CLI.Open`; U09 `workspace_inactive`, `/v1/*`-only kinds, `is_admin`, auth entry point; `Router.Probe` | listed in F00 16.2 and `WAVE1-BATCH4.md` section 9 | DECISIONS-ANSWERED batch 25 |
| O25 | Batch 26 settings parity picks (help links off by default, `G S` and `O W`, no Log out key, Initiative mapping, 17 after-first-release units for agent personalization, custom emojis, Google Sheets, AI and agents, Loops, MCP connectors) | confirm or change; all are proposals | batch 26 (`features/DECISIONS-ANSWERED.md` PAR-1 to PAR-9) |
| O26 | Batch 4 open proposals (awaiting owner): U80 M01, M04 to M08, N01, N02, retention 2 versus 3 days, `MaxRange`; U17 M04 `change_group_id`, 5xx-after-commit, 4xx replay, M05, M06, N01, additive `db.TxFence`; U18 B01, B02, B04, B05, M02, M04 to M07, N01; U82 B02 conditional gate and 438 classifications; U11 M02, M03, M05, B05 and the `Terms()` over-hide; U40 M02 to M07; U07 M01, N01; U52 B08, M04, `ReviewedStartup`; follow-ups U85 to U95 (ids and sizes) | confirm or change; all are proposals | batch 29 (`features/DECISIONS-ANSWERED.md` W1B4-2) |
| O27 | Batch 5: size 8 (U81, U14, U19, U62, U29, U55, U76, U77); U81 as one unit and its file name; U19 and the frozen `Meter.Used`; smaller U55 (Neon opt-in smoke only); U62 as lint only; split of the roles migration (F27-I02) from the AWS parts | proposals in `WAVE1-BATCH5.md` section 9 | batch 5 |
| O28 | Batch 5 open proposals (awaiting owner): U29 per-table policies or exemptions with owner and expiry after U58 and who signs; U81 M01 to M03, M05, N01, `enforced_in` and `owner_domain`, **D-conv-1** (surrogate id versus the lint); U19 B02 Postgres adapter, B10 bucket key against U81 M03, R2-B01 atomic reservation, `Subject.KeyID`, `Delta.Batch`, `UsageRow.Batch`, oauth application id on `reqctx.Actor` (U09), client plus IP for the token endpoint, 2,500 per hour (UNVERIFIED); U14 system-job alert stream, RULE-22 wording, U60 overlap; U55 M05, M07, parser dependency, constants policy, `pgx` `Prepare`, PgBouncer provenance, spikes endpoint id, the `temp_join.go` edit; U62 M06 `MaxRange`; U76 G01 override-file docs; perf-lints tolerated cases; U77 M04, m02, required `dbtest` check; new units U96 to U99 (ids and sizes), U58 size L and the F27-I02 split | confirm or change; all are proposals | batch 30 (`features/DECISIONS-ANSWERED.md` W1B5-2, W1B5-3) |
| O29 | Batch 6: size 8 (U58 first, then U95, U13, U16, U63, U88, U79, U87); U58 grants policy choices and later-migration grants; migration names for U65 and U67 | proposals in `WAVE1-BATCH6.md` section 9 | batch 6 |
| O30 | Batch 6 open proposals (awaiting owner), full list in `features/DECISIONS-ANSWERED.md` batch 32 (W1B6-9): ~~U29 per-table decisions and the PR #34 rework~~ (U29 merged Dec 2; approvals UNVERIFIED, batch 38a); the U88 flush role and `Row.Batch`; ~~`rate_limit_buckets` interface; relay tenant loader and inbox claim~~ (built by #51); partition grants (parity kept, FORCE RLS asserted); U13 egress and `Ctx` writer (F19); U16 `Register` shape, one `Scheduler` per `db.DB`, hard tick bound; U79 `expires` upper bound; U87 write-envelope mode and required-key list; U95 hostname identity and Windows; PR #48 guard design; ~~a zero-baseline `golangci` hygiene unit~~ (numbered F00-U100, approved, batch 39); required checks on `main` (an owner GitHub setting) | recommendations in the RESOLUTION files; none decided | batch 32 |
| O31 | ~~Batch 7: size and picks, migration file names, five owner questions~~ **answered Dec 3 2026 (batch 39, all recommended answers)**: the 8 units U99, U85, U66, U64, U96, U98, U59, U97 approved, the renumbered migration names (U96 `...000600`, U66 `...000610`, U85 `...000620`, U64 `...000630`; the merger renames a file merged out of order), U64 now and U66 through `SET LOCAL ROLE draqen_definer` with an additive `db.TxInfo` field (second review round mandatory), the CI hygiene unit numbered **F00-U100** (M, 1.0 d, counted: units 1,226 to 1,227), F01 and F02 database-only parts after U20, U21 and U23 merge with the Floci spike in parallel. Still UNVERIFIED: which of the 17 U29 table decisions the owner approved before #34 merged | the owner states the U29 answer (batch 38a question 1) | batch 39 |
| O32 | Batch 34 (Dec 2 2026): owner-approved W1B7-O1 (initiatives with multiple parents; no skipped unit, five counted units U-F10-47 to U-F10-51 added) and W1B7-O2 (evidence rule D-B: no simplification, no feature removed, weakened or deferred to simplify). Open proposals awaiting owner: W1B7-H1 to H5 (depth counting, rollup rule, soft-delete links, link atom, no plan gate), W1B7-Q1 (project in several initiatives, needs evidence), W1B7-Q2 (initiative property parity), the ledger spikes S14 to S21 | confirm or change; nothing is adopted from the ledger | `features/DECISIONS-ANSWERED.md` batch 34, `review/simplification-evidence-ledger.md` |
| O33 | Batch 35 (Dec 3 2026): owner-approved W1B7-O3 (a project may belong to several initiatives; six counted units U-F10-52, 53, 55, 56, 57 and F21-U45 added); proposal awaiting owner: U-F10-54 (contract drop of `projects.initiative_id`, after the first release, skip group `contract-later`) and the proposals W1B7-P1 to P6 | confirm or change the proposals | batch 35 (`features/DECISIONS-ANSWERED.md`) |
| O34 | ~~Batch 38 (Dec 3 2026): issue labels attached to an initiative, delete flow with Convert to a label, conversions (ADR-015 13.10)~~ **answered and adopted by the owner Dec 3 2026 (batch 39, all recommended answers)**: the table `initiative_issue_labels` (380 tables), the computed rollup, timing AFTER the first release, the conversion subset, the limits (20 labels per initiative, 5,000 projects per conversion); units U-F10-81 to U-F10-91 stay after the first release (11 units, 10.5 days, skip group `initiative-attach-later`) | nothing open; the rollup measurement (p95 300 ms at 100,000 issues) stays an evidence gate | batch 39 (`features/DECISIONS-ANSWERED.md`) |
| O15 | Scheduler origin mapping for `ForJob` | decide with S9 | batch 22 |
| O16 | S1 adoption-rule override ("proposed, owner to confirm") | confirm | spikes README row 1 |
| O17 | D-MC-1..16 multi-company defaults (schema tier timing, who may choose silo, move pause 30 s target vs S9's 5 s goal, max schemas per database 200 UNVERIFIED) | accept the defaults except D-MC-12 and D-MC-16, which need S11 and S9 | `multi-company-deployment.md` section 14 |
| O18 | D-PRC-2..12 pricing defaults (Pro 8, Plus 16, Enterprise from 24, poll floors, idle-aware tick, Neon Scale for pooled prod) | accept; re-verify prices at S4 | `pricing-and-cost-model.md` |
| O19 | ADR-013 and ADR-014 status Proposed to Accepted (ADR-008 was set to Accepted by batch 17 D8 on Nov 22: nothing left to do for it) | accept; ADR-013 after the S9 and S10 results | UI round 2 D8 |
| O20 | F04-U31 split recommendation | accept the split when F04 is scheduled | HANDOFF section 5 |
| O21 | Legal and counsel reviews (R19) | owner schedules | HANDOFF section 5 |
| O22 | AWS sandbox: approve the USD 98 ceiling after `cdk diff` and the estimate; deliver the Neon key | owner action (E1, E2) | HANDOFF section 6 |

## 7. Closed items (moved here when resolved)

None yet. Examples of what moves here: O1 once the owner answers, S4 once its report exists, a skipped unit once it is counted again.
