# Count change proposal B50: six platform follow-ups and the units of the batch 50 feature documents

Status: **CONFIRMED by the owner on Dec 7 2026 (batch 51, B51-1 and B51-2): the 6 platform and 12 first-release units counted, the 41 units of section 4 listed and uncounted with the tag `after`; sizes and dependencies remain the assistant's proposal. Applied in the PR `docs: batch 51 confirmed rows`: 1,257 units, 1,465.5 session-days, critical path unchanged at 28.5 days (19 units), 0 problems, 128 after-first-release units (134.5 days, not counted).** Original status: Proposed / awaiting owner confirmation. Written Dec 7 2026. Nothing here is counted. No unit row, `work-units.csv`, `work-units.json` or `19-build-order.md` was edited for this proposal. The counts on main stay **1,239 units, 1,450.0 session-days, critical path 28.5 days (19 units), 0 problems** (script output, `python3 docs/tools/work-units/build.py`).

Style: as `COUNT-CHANGE-PROPOSAL.md` (batch 45). Owner inputs: batch 50, `features/DECISIONS-ANSWERED.md` (B50-1, B50-10 to B50-18).

## 1. What the owner already chose, and what is still to confirm
- **B50-1 (chosen by the owner, Dec 7 2026):** count the six platform follow-ups. The owner picked "Count all six". The ids, sizes and dependencies in section 2 are **the assistant's proposal inside that choice**.
- **B50-10 to B50-18 (decisions of scope and release):** they place the facet panel, filter keys, display options and insights as **first release** or **after the first release**. They do not approve units; the units in sections 3 and 4 are the assistant's proposal and need the owner's confirmation of figures.
- **Time tracking, F31, F09b:** B50-4, B50-5 and B50-15 (H4) approve answers, not unit counts. B44-16 and B44-17 state that placement is to be set later; the units are therefore tagged `after` here (uncounted) as a proposal.

## 2. Platform follow-ups (B50-1; counted if confirmed)
| Id | Title | Side | Size | Days | Depends on | Source |
|---|---|---|---|---|---|---|
| F00-U113 | Postgres flags.Source (reads entitlement and settings tables; dbtest) | api | S | 0.5 | F00-U18 F00-U88 F00-U81 | WAVE1-BATCH11 3.3 |
| F00-U114 | api-profile LimiterStore (transaction-only counterpart of ratelimit.PgStore) | api | S | 0.5 | F00-U19 F00-U97 | WAVE1-BATCH11 3.3 |
| F00-U115 | S3 object-store adapter (object_lock, conditional_put) and licence re-check of the s3 module | api | M | 1.0 | F00-U15 F00-U24 F00-U64 | WAVE1-BATCH11 3.3 |
| F00-U116 | SQS DLQ recorder (system.dlq_message_received) and catalogue entry check | api | S | 0.5 | F00-U15 F00-U24 | WAVE1-BATCH11 3.3 |
| F00-U117 | migrate entrypoint (custom-resource profile, MIGRATE_ON_BOOT); one owner with U26 dq migrate and U30 | api | M | 1.0 | F00-U06 F00-U24 | WAVE1-BATCH11 3.3 |
| F00-U118 | Events consumer registry at App level, payload spill resolver, tick-jobs republish dispatcher (module registration contract) | api | M | 1.0 | F00-U13 F00-U23 F00-U24 | WAVE1-BATCH11 3.3 |
Reasoning for the sizes: `flags.Source`, `LimiterStore` and the DLQ recorder are one-file adapters with a dbtest (S); the S3 adapter adds a new SDK module and a licence re-check (M); `migrate` overlaps U26 and U30 and needs one owner (M); the consumer registry changes the module registration contract (M). `authz.SnapshotLoader` is **not** a unit here: F02 owns it (needs F02-48). Paths and acceptance texts come from `build/WAVE1-BATCH11.md` section 3.3 and are written into the F00 table when confirmed. U118 is the prerequisite of consequence 3 of B50-19 (`build/WAVE1-BATCH13.md`).

## 3. Units placed in the first release by the owner (counted if confirmed)
| Id | Title | Side | Size | Days | Depends on | Source |
|---|---|---|---|---|---|---|
| F07-U35 | API facets endpoint | api | M | 1.0 | F07-U04 F07-U10 F08-U19 F00-U66 | F07b |
| F07-U36 | UI facet panel, tabs, local source, mobile sheet | ui | L | 2.0 | F07-U35 F07-U33 F26-U13 | F07b |
| F07-U37 | UI See issues chip, chip bar, URL params | ui | M | 1.0 | F07-U36 F07-U12 | F07b |
| F07-U38 | Facet placement settings and per-view display key | api+ui | S | 0.5 | F00-U20 F07-U36 | F07b |
| F08-U47 | Host slots for the facet panel (team, project, cycle lists) | ui | S | 0.5 | F07-U36 U-F10-22 F11-22 | F07b |
| F07-U39 | Relation-type filter keys | api+ui | M | 1.0 | F07-U02 F07-U04 F07-U10 | F07c |
| F07-U41 | added_to_cycle, release, auto_closed keys and cyclemembership.Planned | api+ui | M | 1.0 | F07-U04 | F07c |
| F07-U42 | Quick value filter input | ui | M | 1.0 | F07-U12 F07-U13 | F07c |
| F08-U46 | Identifier-list route and page | ui | S | 0.5 | F08-U09 F07-U15 | F07c |
| F08-U48 | Group by parent (board) and team | ui+api | M | 1.0 | F08-U09 F08-U22 F08-U45 | F08b |
| F08-U49 | Group total count or estimate | ui+api | S | 0.5 | F08-U45 F08-U19 | F08b |
| F08-U50 | Set as default for everyone | api+ui | M | 1.0 | F07-U30 F08-U09 | F08b |

## 4. Units tagged `after` (listed, not counted, mirror of how the tool treats `after`)
| Id | Title | Side | Size | Days | Depends on | Source |
|---|---|---|---|---|---|---|
| F07-U40 | Link and PR filter keys | api | M | 1.0 | F07-U39 | F07c |
| F08-U51 | Group by release and SLA status, Focus on My issues | ui+api | M | 1.0 | F08-U48 | F08b |
| F10-X1 | Project and initiative display extras, timeline year zoom (id to assign) | ui | M | 1.0 | F08-U09 | F08b |
| F20-X1 | PR counts into issue_stats and PR chip (id to assign) | api+ui | M | 1.0 | F20-U05 | F08b |
| F08-U52 | Insights Effort and Triage time | api | S | 0.5 | F08-U42 | F08c |
| F08-U53 | Insights points, percentiles, scatter | api+ui | M | 1.0 | F08-U52 F08-U43 | F08c |
| F08-U54 | Insights series endpoint and charts | api+ui | M | 1.0 | F08-U43 | F08c |
| F08-U55 | Insights click-to-filter | ui | S | 0.5 | F07-U37 F08-U43 | F08c |
| F10-X2 | Insights host on project issue list (id to assign) | ui | S | 0.5 | F08-U43 U-F10-22 | F08c |
| F31-U01 | AI filter API | api | M | 1.0 | F07-U08 F27-I47 | F31 |
| F31-U02 | AI filter UI | ui | S | 0.5 | F31-U01 F07-U12 | F31 |
| F31-U03 | AI filter conformance and abuse tests | infra | S | 0.5 | F31-U01 F31-U02 | F31 |
| F05-U38 | Timers model and API | api | M | 1.0 | F05-U10 F05-U21 | F05b |
| F05-U39 | Timer heartbeat, stale, expire jobs | api | M | 1.0 | F05-U38 F00-U16 | F05b |
| F05-U40 | Timer UI | ui | M | 1.0 | F05-U38 F26-U13 | F05b |
| F05-U41 | Idle, recovery, offline | ui | M | 1.0 | F05-U39 | F05b |
| F05-U42 | Worklog export and audit view | api+ui | S | 0.5 | F05-U10 | F05b |
| F09-32 | Internal audience on intake sources | api | M | 1.0 | F16-U17 | F09b |
| F09-33 | Request forms | api | L | 2.0 | F09-32 F16-U12 | F09b |
| F09-34 | Rotation mode | api | M | 1.0 | F09-09 | F09b |
| F09-35 | Forms admin and requester UI | ui | L | 2.0 | F09-33 F09-34 | F09b |
| F09-36 | SLA and CSAT for internal requests | api | S | 0.5 | F09-32 | F09b |
| F09-37 | On-call interface and sync | api+ui | M | 1.0 | F09-34 | F09b |
| F32-U01 | Timesheet migration | api | M | 1.0 | F05-U10 | F32 |
| F32-U02 | Timesheet service | api | L | 2.0 | F32-U01 | F32 |
| F32-U03 | Locks.Covers integration, imports pending | api | M | 1.0 | F32-U01 F05-U26 | F32 |
| F32-U04 | Timesheet UI | ui | L | 2.0 | F32-U02 | F32 |
| F32-U05 | Timesheet tests | infra | M | 1.0 | F32-U02 F32-U03 | F32 |
| F33-U01 | Billing migration | api | M | 1.0 | F32-U01 | F33 |
| F33-U02 | Rates service | api | M | 1.0 | F33-U01 | F33 |
| F33-U03 | Snapshot worker | api | M | 1.0 | F33-U02 F32-U02 | F33 |
| F33-U04 | Reports and budgets | api | L | 2.0 | F33-U03 | F33 |
| F33-U05 | CSV export and statements | api | M | 1.0 | F33-U03 | F33 |
| F33-U06 | Billing UI | ui | L | 2.0 | F33-U02 F33-U04 F33-U05 | F33 |
| F34-U01 | Resource planning migration | api | M | 1.0 | F00-U112 | F34 |
| F34-U02 | Availability and leave | api | M | 1.0 | F34-U01 | F34 |
| F34-U03 | F11 feed | api | S | 0.5 | F34-U02 | F34 |
| F34-U04 | Allocations and reports | api | L | 2.0 | F34-U02 F32-U02 | F34 |
| F34-U05 | Forecast | api+ui | M | 1.0 | F34-U04 | F34 |
| F34-U06 | Leave UI | ui | M | 1.0 | F34-U02 | F34 |
| F34-U07 | Planner UI | ui | L | 2.0 | F34-U04 | F34 |
Ids written `F10-X1`, `F10-X2` and `F20-X1` are placeholders: the real ids are assigned inside the F10 and F20 tables when confirmed. Units of F09b carry **no** release placement from the owner (B44-16); `after` is the assistant's provisional tag so that nothing is counted without a decision.

## 5. Figures if everything in sections 2 and 3 is confirmed (arithmetic from the tables above; the critical path is NOT computed here)
| Figure | Now | If confirmed | Change |
|---|---|---|---|
| Counted units | 1,239 | **1,257** | +18 (6 platform, 12 first release) |
| Session-days (counted) | 1,450.0 | **1,465.5** | +15.5 (4.5 platform, 11.0 first release) |
| After-first-release units (tag `after`) | 87 (89.5 days) | **128** (134.5 days) | +41 units, +45.0 days |
| Critical path | 28.5 days (19 units) | **to be read from the script** | the new units depend on built or existing units only (section 6) and the longest new chain is F07-U35, F07-U36, F07-U37 (4.0 days); it can raise the path only if it starts after units on the current path |
| Tool problems | 0 | must be 0 | see section 6 |
If the owner confirms only B50-1: 1,245 units, 1,454.5 session-days. If the owner confirms B50-1 and the first-release units but not the `after` units: 1,257 units, 1,465.5 session-days.

## 6. How the confirmation is applied (steps for the next session; nothing is done now)
1. The work-unit tool **reads the tables of the feature documents** (the CSV and JSON are outputs). Rows are therefore added to the document tables, not to the CSV. The unit tables of the new documents (F05b, F07b, F07c, F08b, F08c, F09b, F31 to F34) are written in the document's own column layout and have **no Files and Parallel columns**; they must be rewritten into the tool's layout (`ID | Title | Side | [Slice] | Files | Depends on | Acceptance | Size | Parallel`) before they are read. Until then they are excluded by `PROPOSAL_DOC_FILES` in `tools/work-units/build.py` and by a heading that does not contain "work units".
2. The six platform rows go into the F00 table (section 10, after U112); first-release rows go into the F07 and F08 tables (or into the addendum files with their names removed from `PROPOSAL_DOC_FILES`); `after` rows keep the slice tag `after`.
3. Run the tool: expect the figures of section 5 and **0 problems**; read the new critical path; commit `19-build-order.md`, `work-units.csv` and `work-units.json` only in the PR that carries the confirmed counts.
4. Features F31 to F34 are new feature ids; `build.py` accepts `F\d\d` names; `SKIP-LIST.md` groups must be extended (`skiplist.py`, `group_of`) for the `after` units.
5. Record the confirmation as the next numbered batch of `DECISIONS-ANSWERED.md`.

## 7. Known open points for the owner
- The F08 `source` line numbers in the generated CSV are stale by 5 lines after the catalogue rows were added to F08 9.6 (docs only); they refresh at the next confirmed count change.
- The feature documents carry data-model requests (columns `issues.cycle_added_at`, `issues.closed_origin`, `issue_stats.pr_*`, `worklogs.timer_id`, `workspace_members.manager_id`, `intake_sources.audience`, tables of F05b, F32 to F34); these are requests to the owning domains and are not part of any count.
- New atoms and events of the new documents are proposals for catalogue addenda; none was added to `catalogs/`.

## 8. As applied (batch 51)
The placeholders `F10-X1`, `F20-X1`, `F10-X2` became `F08-U56`, `F08-U57` and `F08-U58` (they sit in the F08b and F08c tables; their owning features are named in their titles). `F08-U46` and `F08-U47` sit in the F08b table. All unit tables use the tool's column layout; `PROPOSAL_DOC_FILES` in `build.py` is empty.
