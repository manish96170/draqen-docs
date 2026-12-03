# ADR-015: Work hierarchy (Initiative, Project, Epic, Issue, Sub-issue)

Status: **Proposed, amended Dec 2 2026: the flat-only initiative model is SUPERSEDED for the hierarchy point by an owner decision (owner-approved Dec 2 2026, W1B7-O1, section 13): initiatives allow multiple parents (sub-initiatives, up to five levels). The rest of the ADR stays as below.** Earlier status: the owner approved the direction on Nov 24 2026; the refinements below (R3 copy-once, R7 same-team rule, R8 move behaviour, R4 epics off by default, the flat initiative shape) are autopilot picks awaiting owner.** Binding owner decisions of Nov 24: Initiatives are built and counted in the plan (workspace-level group of projects, off by default per workspace; "flat, one level" was the Nov 24 wording and is superseded by section 13); hierarchy Initiative > Project > Epic > Issue > Sub-issue with every level above Issue optional; **owner-approved Nov 24: initiatives are counted in the plan as tier GA (not in the first release)**. Companion analysis of admin tiers: `review/hierarchy-and-admin-tiers.md` (part B). Section 8 is now applied (batch 27, `features/DECISIONS-ANSWERED.md`); section 12 lists what was changed.

Builds on: `data-model/02-issues-core.md` 3.2, 3.3 (`issue_types`, `issue_type_rules`), F04 RULE-6, `data-model/04-planning-views-content.md` 5 (projects), F10, catalog B8 and E5, glossary "Linear and Jira naming", `ui/planning.md` 4a, DECISIONS-ANSWERED PAR-5 and R2-S3.

## 1. Context

Owner goal: **simple, not over-engineered**. People leave heavy tools (Jira) for simpler ones (Linear). Every extra level, link or rule is something the user must understand and something we must keep consistent in the sync engine, imports, search and permissions.

Owner proposal (A):

| Level | Rule |
|---|---|
| Initiative | optional, workspace level, groups projects |
| Project | optional, cross-team, highest grouping of work, holds issues directly or through epics |
| Epic | optional, belongs to exactly one team, an issue type (no new table), may optionally belong to one project |
| Issue | belongs to one team |
| Sub-issue | always has a parent issue |

Generic cross-team work goes in a project. Team-specific work goes under an epic. Simplifying rules proposed: an issue has at most one epic and one project; if its epic is in a project the issue's project is derived and not independently settable; epics default off per team; initiatives default off per workspace; a sub-issue depth cap.

## 2. What the docs already say (verified against the files)

1. **The Epic already exists as an issue type.** `issue_types.level` = 2 epic, 1 issue, 0 sub-issue (`02` 3.2). Seed rules: `epic -> issue`, `epic -> bug`, `issue -> sub_issue`, `bug -> sub_issue` (`02` seed; `03` seed 1412-1418). The link epic -> issue **is `parent_id`**, not a separate `epic_id` column. So "an issue has at most one epic" is already true (one `parent_id`), and "no new table for epics" is already the design.
2. **Epics are enabled per team** through `team_issue_types` (`03` 3.x, R2). The Software blueprint enables `epic`; Support and Blank do not. "Epics default off per team" therefore needs no new mechanism, only a decision about the Software seed.
3. **Depth cap exists:** setting `issues.max_sub_issue_depth`, integer 1..10, **default 5**, workspace scope (`03` settings 825, 841; F04 RULE-6; trigger `issues_parent_guard` walks at most 10 ancestors).
4. **Project is already cross-team and optional:** `projects` + `project_teams` (many teams, one primary), `issues.project_id` (nullable, one project per issue), `project_members` (notification list only, "NOT a permission source"), grants through `role_assignments` with `scope_type='project'` (`04` 5.1 to 5.3, `01` 3.18).
5. **Parent same-team rule is not written down.** F04 RULE-6 checks type rules, level, cycle and depth, not team. The UI fixes the team from the parent context (F04 UI, "Sub-issue add"). A move (`POST /v1/issues/{ref}/move`) clears `label_ids`, `component_ids`, `cycle_id` and has `include_sub_issues` default false; it does **not** say what happens to `parent_id` or to children left behind. This is a gap that exists today, independent of the proposal.
6. **Initiative is not built.** Catalog E5 P2, sequenced P3; `04` decision 2 says no table; `11-data-model.md` sketches `initiatives(id, name, owner_id, parent_initiative_id, status, target_date)` and `initiative_projects`; F21 skips Linear initiatives (`skipped_unsupported`); `ui/planning.md` 4a leaves "separate table versus hierarchy level" open, proposal: separate table.
7. **Rollups:** R2-S3 dropped issue `rollup_*` and `demand.*` at launch. Viewer-computed `child_count` / `child_done_count` stay. Projects keep their own consumer-maintained counters (`scope_count`, `completed_count`, `progress_pct`, `restricted_count`), which are F10, not F04 rollups.
8. **Naming (glossary, PAR-5):** Linear Initiative = Jira Plans Initiative level above Epic; Linear Project is closest to a Jira Epic. UNVERIFIED against Atlassian docs (the docs say so themselves).

Consequence: **about 90 percent of the proposal is already the current design.** The genuinely new items are (a) the derived-project rule, (b) the same-team parent rule and its move behaviour, (c) the Initiative level, (d) the seed default for epics.

## 3. Comparison (Linear and Jira claims are UNVERIFIED unless a Draqen doc says otherwise)

| Aspect | Linear (UNVERIFIED) | Jira (UNVERIFIED) | Draqen today | Owner proposal |
|---|---|---|---|---|
| Levels above issue | Initiative > Project | Initiative (Plans, Premium) > Epic | Project (Epic as type) | Initiative > Project; Epic as type |
| Epic | none | issue type, hierarchy level 1 | issue type, level 2 | same |
| Cross-team grouping | Project | none natively (Epic is per project) | Project | Project |
| Issue in more than one group | one project, one parent | one epic (parent) | one project, one parent | same, plus derivation rule |
| Sub-issue depth | several levels (limit UNVERIFIED) | one level (Sub-task) | setting, default 5 | setting (default open) |
| Custom levels | no | yes (Premium) | `issue_types.level` 0..9 | no more than today |

Honest reading: Draqen is already **Jira's Epic plus Linear's Project**, i.e. one level more than Linear. That extra level is the epic, and it is cheap because it is a type. The proposal adds Initiative on top, which equals Linear's top level, so the total depth Initiative > Project > Epic > Issue > Sub-issue is **one deeper than Linear and one deeper than Jira's default** (Epic > Story > Sub-task plus Initiative). Teams that switch on everything will have five nesting levels; that is the main user-facing complexity, which is why every optional level must be off by default.

## 4. Recommendation per rule

| # | Proposed rule | Verdict | Reason and refined form |
|---|---|---|---|
| R1 | Epic = issue type, one team, no new table | **Yes, already so** | Keep. Epic is always in the team of its row (`issues.team_id`), nothing to add. |
| R2 | Issue has at most one epic and one project | **Yes, already so** | One `parent_id`, one `project_id`. State it in the glossary. A *bug* or *issue* under an epic counts as "has an epic". A sub-issue's epic is its ancestor, not stored. |
| R3 | If the epic is in a project the issue's project is derived, not settable | **Change: default, not derive** | Enforced derivation needs a trigger or guard, a bulk re-point of all descendants whenever the epic's project changes (up to thousands of rows), project counter adjustments, sync deltas for every child, audit rows, and security-level interplay (S-7). Cost about 3 units and a permanent source of "why can't I change this" support questions. Refined rule: **when an issue gets an epic parent (create or set parent) and has no project, copy the epic's project once. After that `project_id` is an ordinary field.** The project issue list can add a filter "under epics of this project" later if needed. Cost about 0.3 unit. Revisit enforcement only if owners report drift. |
| R4 | Epics default off per team | **Yes (seed change)** | Use `team_issue_types`. Change the Software blueprint to ship epic **disabled** (one admin switch "Epics" in team settings, which already exists as the type list). No new setting. Support and Blank already ship without it. |
| R5 | Initiatives default off per workspace | **Yes, when built** | One workspace setting `planning.initiatives_enabled` (default false), no entitlement split. Hides the page, the project picker field and API write paths with `404 feature_disabled`. |
| R6 | Sub-issue depth cap | **Keep setting, change nothing** | `issues.max_sub_issue_depth` already exists (1..10, default 5). The depth counts the epic: epic 0, issue 1, sub-issue 2, sub-sub 3. Recommendation: **leave the default at 5** (no doc change), advertise 2 as the "simple" preference in the setting help text. Lowering it later never breaks existing data (guard checks on write only). |
| R7 | Parent and child must be in the same team (new, implied by "epic belongs to one team") | **Yes, one rule for all parents** | Add to RULE-6: `parent.team_id = child.team_id`. Cross-team work belongs to a project, not to a parent link. This removes the cross-team parent cases (counters, visibility, workflow resolution per team, cycle membership). |
| R8 | Moves between teams | **Define it, minimal** | `move` always moves the issue **with its descendants** (the flag `include_sub_issues` becomes default true and a descendant set above 250 is a job, reusing batch rules); the moved issue's `parent_id` is cleared if the parent stays behind (added to `cleared`: `parent_id`). Moving an epic moves all its children (same path). `project_id` is kept (projects are cross-team). `cycle_id` is cleared as today. |
| R9 | Delete an epic | **Reuse RULE-26** | Children are detached (`parent_id` null) by default; cascade stays opt-in. Same for deleting an issue with sub-issues. No epic-specific rule. |
| R10 | Delete a project | **Reuse F10 delete** | Issues keep living, `project_id` set null by the existing project delete path; epics in the project keep their data. Initiative delete (later): projects detach. |
| R11 | Archived items | **Reuse** | Archived epic: children keep `parent_id`, shown under "archived epic" chip, counted by viewer-computed counts as today. Archived project: issues keep `project_id`, hidden from default pickers. Archiving never cascades. |
| R12 | Rollups | **None added** | Epic progress = viewer-computed `child_count`/`child_done_count` (already launched). Project progress = existing project counters. **Initiative shows its projects' progress side by side, with no aggregate percentage** (that would be a new rollup, R2-S3). |
| R13 | Visibility (S1) | **Reuse the single visibility sentence (ADR-008, R2-X1)** | Epic with a security level: children are separate rows with their own levels (S-2 inheritance on create, S-7 rollup exclusion). Initiative lists only projects the viewer may read; any count is viewer-computed; no "N hidden". Projects have no security level (only `visibility internal/customer_visible`); an initiative is internal-only in v1. |
| R14 | Permissions | **No new scope** | Epic = issue atoms, team scope. Project = existing `project.*` atoms and `scope_type='project'`. Initiative later = four atoms (`initiative.read/create/edit/delete`) at workspace scope; no initiative-scoped assignments. |
| R15 | Search and filters | **Two filter fields, no new engine** | Add filter keys `epic` (ancestor of type epic; resolved through `parent_id` for depth 1, indexed) and, later, `initiative` (through `initiative_projects`, Dec 3 2026; the filter also matches descendants of the chosen initiative, section 13.5). Group-by `project` and `epic` (the second only when epics are enabled in the team). Epic is already filterable as `issue_type`. |
| R16 | Boards and roadmaps | **Nothing new at launch** | Roadmap stays projects only (`ui/planning.md` 3). Epic roadmap bars are **not** proposed. Initiative grouping of the roadmap is the only addition, when initiatives exist (one more "group by" option). |
| R17 | API shape (Linear conventions) | **No new resources except initiatives** | Epics are `/v1/issues` with `issue_type_id`. Issue gets no new field. `GET /v1/initiatives` (+ `POST`, `PATCH`, `DELETE`) later; project body gets `initiative_id`; the initiative hierarchy is the resource `/v1/initiative-relations` (section 13, F10 4.1). Names follow Linear: `initiative`, `project`, `issue`, `parent`. |
| R18 | Sync engine (F26, F17) | **Small** | Epics are windowed issues, so an issue in the window may reference an epic outside it: the existing `fetchEntity` fallback covers it (UI shows the parent chip from `include=parent`). Initiatives are a tiny synced-metadata entity like Project (add to `ui/data-access.md` and to the F26 registry). Notifications: epic subscribers follow the issue rules; initiative updates later feed Pulse (F17), not now. |
| R19 | Jira import (F21) | **Mostly done** | Epic (hierarchy level 1) -> Draqen epic type when epics are enabled in the target team, else the existing fallback (label `epic:<name>` + relation, F21 RULE-20). Epic Link / `parent` -> `parent_id`. Plans initiative: Jira exposes it as an issue type above Epic (UNVERIFIED): import as an issue of an `Initiative`-named type is **rejected** (would add a level); import as an `initiatives` row only when initiatives are enabled, otherwise counted `skipped_unsupported` like today. |
| R20 | Linear import | **Project and Initiative** | Linear Project -> Draqen Project (already). Linear Initiative -> `initiatives` row and `initiative_projects` links when initiatives are enabled (Dec 3 2026; was `projects.initiative_id`) (replaces `skipped_unsupported`); Linear sub-initiatives and their multiple parents are imported as `initiative_relations` (amended Dec 2 2026, section 13; the earlier flattening to the root is withdrawn). Linear has no epic, so nothing to map. Linear sub-issues -> `parent_id` (same team required; cross-team Linear sub-issues UNVERIFIED as possible, import must keep them but cannot: they are imported detached with a `relates` relation and `parent_cross_team` warning). |

## 5. Decision (proposed)

### 5.1 Model
```
Initiative (later; Dec 2 2026: DAG, many parents, depth <= 5, section 13)  M --- N Project   (initiative_projects since Dec 3 2026, section 13.6; there is no projects.initiative_id column in production; batch 27 had one initiative per project)
Project (optional)        1 --- * Issue     (issues.project_id, nullable)
Epic = Issue of type epic, team-scoped, optional; Epic 1 --- * Issue (issues.parent_id)
Issue 1 --- * Sub-issue (issues.parent_id), depth <= issues.max_sub_issue_depth
```
- One `parent_id`, one `project_id`, one `team_id` per issue. Nothing else.
- Parent and child are in the same team (new guard, R7).
- Project may hold issues directly or through epics; the project field of an issue is an ordinary field with a one-time default from its epic (R3).
- No `epic_id`, no `initiative_id` on issues, no `epics` table, no initiative-project join table.

### 5.2 Defaults
| Switch | Where | Default |
|---|---|---|
| Epic type | `team_issue_types` per team | **off** in blueprints (change Software seed) |
| Initiatives | workspace setting `planning.initiatives_enabled` | **off** |
| Sub-issue depth | `issues.max_sub_issue_depth` | 5 (unchanged) |
| Projects | existing | on (no switch) |

### 5.3 Initiative shape (batch 27: built, tier GA, counted; the shape below is the autopilot pick awaiting owner, the build decision is owner-approved Nov 24)
- **One table `initiatives`** (`id, workspace_id, name, slug, description, status, owner_id, target_date, sort_key`, standard columns). **Not** the two-table many-to-many and **no sub-initiatives** (drop `parent_initiative_id` and `initiative_projects` from the `11-data-model.md` sketch). **SUPERSEDED Dec 2 2026 (owner-approved, section 13): the hierarchy lives in the join table `initiative_relations`, not in a `parent_initiative_id` column. SUPERSEDED Dec 3 2026 (owner-approved Dec 3 2026, W1B7-Q1 adopt, section 13.6): the join table `initiative_projects` is adopted and a project may belong to several initiatives.** The batch 27 text "a project belongs to at most one initiative through `projects.initiative_id`" no longer holds.
- Status values: reuse the project status set (fixed). **Superseded Dec 3 2026 (owner-approved W1B7-O7 to include status, names owner-approved W1B7-P8):** single choice `proposed, planned, active, completed, canceled`, plus priority, labels and saved views in the first release (section 13.8).
- Updates: initiatives share the project update model (table `initiative_updates`, one update service, schedule and reminders, one Slack route). Fields: owner, target date, health (set by the latest update), status (fixed `planned, started, completed, canceled`). Still no progress percentage and no health auto-suggest. Observed Linear (`research/linear-settings-observed.md` 4.4): sub-initiatives are Enterprise-only there, which supported flat on that plan; the owner overrode this on Dec 2 2026 (section 13: Linear's public docs describe sub-initiatives with multiple parents). Tables, setting `planning.initiatives_enabled`, units U-F10-34 to U-F10-44 and F21-U44 are in the docs (section 12).
- Counter-view (**adopted, owner-approved Dec 3 2026, W1B7-Q1**): a project in several initiatives is a Linear feature (section 13.6 has the evidence: the Linear UI picker is a multi-select and Linear's public GraphQL schema documents the rule). `initiative_projects` is a plain new table; `projects.initiative_id` is never created in production (simplified Dec 3 2026, owner-approved W1B7-O6: no copy, no dual-write, no read-only phase, no contract drop).

## 6. Complexity cost (work units)

Unit = one row in a feature-doc work-unit table (F04-Unn, F10-Unn, F21 rows). Sizes are estimates, not sourced; S about 1 to 2 days, M about 3 to 5.

| Item | Phase | Units | Where |
|---|---|---|---|
| Epic as type (already designed) | launch | 0 | none |
| Same-team parent guard, move carries children, clears parent (R7, R8) | launch | **1 M** | F04 (guard + move + tests), `02` triggers |
| Epic seed off in Software blueprint (R4) | launch | **0.2 S** | `03` seed, F03 blueprint |
| Default project from epic, one-time (R3 refined) | launch | **0.3 S** | F04 create/set-parent path |
| Filter keys `epic`, group-by project/epic (R15) | launch | 0.5 S | F04-U17 registry, F07 |
| **Total now** | | **about 2 units** | |
| Enforced derivation (owner R3 as written) | not recommended | 3 M + ongoing | F04, F10 counters, F26 deltas |
| Initiative table, API, list and detail, setting, atoms (R5, R14, 5.3) | P3 | **4 to 5 units** (1 migration, 1 API, 1 UI list/detail, 1 roadmap grouping + project field, 0.5 sync registry + atoms) | F10 or new F10b, `04`, F26, F02 atoms |
| Linear initiative import, Jira Plans initiative import | P3 | 1 S | F21 |
| **Total with initiatives** | | **about 7 to 8 units** | |

For scale: F10 has 28 work units, F04 many more; the proposal in refined form adds about 2 units at launch and 5 to 6 later, not a new subsystem.

## 7. Where the proposal adds complexity (honest list)

1. **Five levels** are more than Linear (4) and more than Jira's default Epic > Story > Sub-task (3, plus Initiative in Premium, UNVERIFIED). Mitigation: every optional level is off by default; a small team sees Project > Issue > Sub-issue, which is Linear.
2. **Two ways to group the same issue** (epic and project) will confuse new users ("where do I put this?"). The proposed guidance sentence ("cross-team goes in a project, team-specific goes under an epic") must appear in the UI help and the create dialog hint. Not solved by data design.
3. **Derived project** (as proposed) is the single most expensive rule; see R3.
4. **Moves** with parents and children are the classic source of bugs; R8 keeps it to "carry children, clear parent" with the existing batch machinery.
5. Initiatives add a page, a setting, a sync entity, atoms and an import path for a hierarchy that Linear itself positions as optional (and, after section 13, a second table `initiative_relations`).

## 8. Consequences if accepted (docs and units that would change; nothing is changed by this ADR)

| Doc | Change |
|---|---|
| `data-model/02-issues-core.md` | 3.3 and `issues_parent_guard`: same-team check; move operation: `cleared` list adds `parent_id`, `include_sub_issues` default true (3.x move) |
| `features/F04-issues-core.md` | RULE-6 (+ same team), move endpoint text and request default, create path default project from epic, filter registry (`epic`), RULE-26 note "epic uses the same rule", units F04-U17 and the move unit |
| `data-model/03-workflow-fields-config.md` | Software blueprint seed: epic disabled; help text of `issues.max_sub_issue_depth` |
| `features/F03-workspace-teams-blueprints.md` | blueprint table: Software epic off |
| `features/F21-import-sync-export.md` | RULE-20 (Epic when enabled, cross-team parent warning), 1286 (initiatives mapped when enabled, P3) |
| `ui/planning.md` 4a, `02-feature-catalog.md` E5, `04-phases.md`, `11-data-model.md` 109-110, `glossary.md` | Initiative shape: table `initiatives` plus `initiative_relations` (Dec 2 2026), `projects.initiative_id`; E5 P3 text |
| `ui/data-access.md`, `features/F26-ui-shell-sync-engine.md` | add `Initiative` to synced metadata (P3) |
| `features/F02-members-roles-access.md`, `catalogs/permissions.md` | four `initiative.*` atoms (P3) |

## 9. Options considered

| Option | Verdict |
|---|---|
| Owner proposal as written (derived project enforced, two-table initiatives with sub-initiatives) | Rejected: costs about 3 extra units plus support burden for little value |
| **Refined proposal (this ADR)** | **Proposed** |
| Drop Epic, copy Linear exactly (Initiative > Project > Issue > Sub-issue) | Cheapest and the simplest story, but loses team-level grouping and breaks Jira imports (Epic Link); epics cost nothing extra as a type, so keep them, default off |
| Add `epic_id` column to issues beside `parent_id` | Rejected: two overlapping links, double the guards |
| Cross-team parents allowed | Rejected: conflicts with "epic belongs to one team"; projects exist for that |
| Initiative as a hierarchy level above epic (issue type) | Rejected: Initiative groups projects, not issues; would make a project a type of issue, no |

## 10. Questions for the owner (defaults are used if not answered; Nov 24: the direction and the initiative build are approved, the five answers below remain autopilot picks awaiting owner)

1. Same-team rule for **all** parent links, including sub-issues (default yes)?
2. Software blueprint ships with epic **off** (default yes)?
3. Project default copied from the epic once, not enforced (default yes)?
4. Initiative: ~~flat~~ (superseded Dec 2 2026: multiple parents, section 13), several initiatives per project (**owner-approved Dec 3 2026, W1B7-Q1 adopt**, section 13.6), build in P3 (default yes)?
5. Keep depth default 5 (default yes)?

## 11. Unverified claims

All statements about how Linear and Jira behave (depth limits, cross-team sub-issues, projects in several initiatives, Jira Plans initiative as issue type, Premium gating) are **UNVERIFIED** against vendor documentation; they come from product knowledge. Work-unit sizes are estimates.

## 12. Applied in batch 27 (Nov 24 2026)

| Doc | What changed |
|---|---|
| `data-model/02-issues-core.md` | `issues_parent_guard`: same-team rule, move carries children and clears the parent, default project from epic (copy once) |
| `data-model/03-workflow-fields-config.md` | Software blueprint ships epic disabled; settings `planning.initiatives_enabled`, update schedules, Slack route; depth help text |
| `data-model/04-planning-views-content.md` | `initiatives` (5.13), `initiative_updates` (5.14), `project_statuses` (5.12, category-based), `projects.status_id`, `status_category`; `projects.initiative_id` is not created; `initiative_projects` (5.16, Dec 3 2026) is the only storage; initiative parity columns and `initiative_label_assignments` (5.17, Dec 3 2026) |
| `features/F04`, `F10`, `F21` | units F04-U42 to U44, U-F10-34 to U-F10-44, F21-U44 (Jira Plans and Linear initiative mappings) |
| `ui/planning.md` 4a | initiative pages (list, detail, roadmap row), project statuses |
| Tiers | initiatives GA and counted (owner-approved Nov 24); epics off by default per team; five levels only when every optional level is switched on |
| Seats (admin tiers, owner-approved Nov 24) | a person in two workspaces counts as one seat in each workspace (seat policy per workspace) |

Project label and sub-initiative import: a Linear project in several initiatives imports ALL its links (Dec 3 2026, section 13.7; the first-link-only warning `multi_initiative` is withdrawn); Linear sub-initiatives were flattened in batch 27 (warning `sub_initiative_flattened`); **withdrawn Dec 2 2026**, they are imported as `initiative_relations` (section 13.7). Unverified: all Linear and Jira behaviour statements remain from product knowledge or the 2026-11-24 observation of one workspace on one plan.

## 13. Amendment, Dec 2 2026: initiatives with multiple parents (owner-approved Dec 2 2026, W1B7-O1)

Decision (owner-approved Dec 2 2026): **initiatives MUST allow multiple parents** (sub-initiatives, nesting up to five levels, as Linear documents). The flat-only, single-level initiative model of sections 5.1 and 5.3 is superseded for this point only. Nothing else in this ADR changes. Process rule of the same day (D-B, W1B7-O2, `features/DECISIONS-ANSWERED.md` batch 34): no simplification of plan or schema without evidence; no feature removed, weakened or deferred to simplify. Evidence for the Linear behaviour: `https://linear.app/docs/sub-initiatives` ("nest Initiatives up to five levels deep", "Initiatives can have multiple parents", a parent includes the projects of its sub-initiatives, filters on a parent include the projects of all sub-initiatives) and `https://linear.app/docs/initiatives` (Active Projects "rolls up data ... including projects from any sub-initiatives"; guests cannot see initiatives; a project of a private team stays restricted while the initiative is listed). Linear plan note: sub-initiatives are Enterprise-only in Linear; Draqen has no plan gate on the hierarchy (D-B: no weakening; a plan gate would be a separate owner decision, see W1B7-H5).

### 13.1 Model

```
Initiative M --- N Initiative      (initiative_relations: parent_initiative_id -> child_initiative_id; a DAG, not a tree)
Initiative M --- N Project         (initiative_projects since Dec 3 2026, section 13.6)
```
- New table `initiative_relations` (`data-model/04-planning-views-content.md` 5.15): `workspace_id, parent_initiative_id, child_initiative_id, sort_key, created_by_id, created_at`, unique `(parent, child)`, composite tenant FKs, check `parent <> child`.
- **Cycle prevention (rule):** a link is rejected when the child is the parent or an ancestor of the parent. Enforced in the service in the same transaction under a per-workspace advisory lock (`pg_advisory_xact_lock(hashtext('initiative_relations'), hashtext(workspace_id::text))`), with a deferred constraint trigger as the database backstop. The walk includes soft-deleted and archived initiatives so a restore can never close a cycle.
- **Depth rule:** the longest chain through the new link, counted in levels (a root is level 1), is at most 5 (a constant in v1; not a setting). Check: `levels_above(parent) + levels_below(child) <= 5`, where both counts include the node itself.
- Multiple parents are allowed; two parents of one child may share an ancestor (diamond). A project's rollups do not double count (13.4).
- Initiatives stay internal-only (no per-initiative visibility in v1), off by default per workspace, workspace-scope atoms.

### 13.2 What changes where (all applied on Dec 2 2026, branch `docs/owner-decisions-dec2`)

| Doc | Change |
|---|---|
| `data-model/04-planning-views-content.md` | decision row 2, 5.1 `projects.initiative_id` note, 5.13 text, new 5.15 `initiative_relations`, ERD, migration step; table count 376 to 377 |
| `features/F10-projects-roadmap.md` | scope paragraph, section 4.1 (API), events and sync, RULE-63..70, units U-F10-34/36/38/39/40/43/44 amended, new units U-F10-47..51 |
| `features/F21-import-sync-export.md` | no flattening: `initiative_relations` imported, F21-U44 amended, RULE-20a |
| `catalogs/addenda/F10b-events.md`, `F10b-permissions.md` | events `initiative.parent_added`, `initiative.parent_removed` (reorder reuses `initiative.updated`); atom `initiative.relation.manage`; merged catalogues regenerated |
| `ui/planning.md` 4a.1, 4a.4 | tree with shared children, add-parent picker, cycle error, rollup display |
| `ui/data-access.md`, `features/F26-ui-shell-sync-engine.md` | sync entity `InitiativeRelation` |
| `glossary.md`, `02-feature-catalog.md` E5, `04-phases.md`, `11-data-model.md`, `review/hierarchy-and-admin-tiers.md`, `review/ui-design/MOCK-TODO.md` | wording and the mock row |

### 13.3 Proposals awaiting owner (inferred while applying the decision; defaults are used in the docs until answered)

| ID | Proposal | Why it was inferred |
|---|---|---|
| W1B7-H1 | Depth 5 means five levels counted including both ends (a root is level 1), constant, not a setting | Linear says "up to five levels deep"; the counting convention is not stated |
| W1B7-H2 | Rollup rule 13.4 (distinct-project union, never a sum of children) | Not stated by Linear's pages; required so one project cannot count twice in one parent's totals |
| W1B7-H3 | Deleting (soft) an initiative keeps its relation rows hidden; restore brings the hierarchy back; children with no other parent become roots while it is deleted | Mirrors project delete and restore (30 days) |
| W1B7-H4 | New atom `initiative.relation.manage` (granted as `initiative.edit`) | A separate atom lets an admin limit who can restructure the hierarchy |
| W1B7-H5 | No plan gate on sub-initiatives (Linear gates them to Enterprise) | D-B: do not weaken a feature to differentiate plans without an owner decision |

### 13.4 Rollup semantics (proposal W1B7-H2)

For initiative X, `projects(X)` = the SET of distinct projects linked directly to X or to any descendant of X (depth at most 4 below X), restricted to projects the viewer may read (the visibility function, ADR-008; counts are viewer-computed, never stored, no "N hidden"). Totals (project count, count by status category, count by health, progress) are computed over that set, never as the sum of the children's totals. Consequences: a project reachable through two children of X, or linked to X and to a descendant of X, counts once in X; it may count once in each of two different parents (each parent's own total is correct). Progress is shown as a distribution (side by side) as in section R12 of this ADR: no aggregate percentage is stored; a displayed "x of y projects completed" is computed over the same set. Initiative health stays the health of its own latest update; the rollup shows the health distribution of its projects, as Linear's Active Projects column does. Display option "direct projects only" (Linear has it) restricts the set to the initiative's own links.

### 13.5 Visibility rule

Initiatives are readable by internal members only (guests and customers get 404, unchanged). A relation row is returned only when the viewer can read both ends; with today's model that is every internal member. If private (team-led) initiatives are added later, the hierarchy walk and the rollups traverse only initiatives the viewer can read (an unreadable intermediate initiative contributes nothing and is never named in a cycle or depth error). The filter `initiative = X` matches projects of X and of all descendants of X.

### 13.6 A project may belong to several initiatives (W1B7-Q1, **owner-approved Dec 3 2026: adopt**)

**Decision (owner-approved Dec 3 2026, closes W1B7-Q1, options (a)/(b) adopt):** the join table `initiative_projects` is adopted. A project may belong to several initiatives; a project cannot be linked to an initiative and also to one of its ancestors or descendants. Table count 377 to 378. Details: `data-model/04-planning-views-content.md` 5.16, `features/F10-projects-roadmap.md` 4.2 and RULE-71..74, units U-F10-52 to U-F10-57. This is an owner decision, not a simplification candidate (`review/simplification-evidence-ledger.md`).

**Proposals awaiting owner (inferred while applying the decision; the docs use these defaults until answered):** (1) when `initiative_relations` changes, adding a parent edge that would put a linked project under an initiative and its ancestor is **rejected** (`422 initiative_project_conflict`, no automatic resolution), under the same advisory lock; Linear's GraphQL instead removes overlapping parent links on a relation move, which Draqen does not copy; (2) rollups count a project once per initiative (set semantics, never summed across a diamond); (3) importer: all links are imported, a link that would conflict is skipped with a warning; (4) new atom `initiative.project.manage` with the grants of `initiative.relation.manage`; (5) deleting an initiative removes its project links (restore does not re-link). **Status Dec 3 2026:** proposals (2) rollup set semantics, (3) importer and (4)/(5) atom `initiative.project.manage` and delete behaviour are **owner-approved Dec 3 2026 (W1B7-O4, O5)**; proposal (1) was superseded by W1B7-P7 below, which is **owner-approved Dec 3 2026 (later answer, batch 37): reject by default plus a server-side opt-in resolve**.

**Hierarchy edge vs linked project (the owner asked what Linear does; evidence, Dec 3 2026, from Linear's public GraphQL schema `https://raw.githubusercontent.com/linear/linear/master/packages/sdk/src/schema.graphql`, fetched Dec 3 2026).** Quoted descriptions: `InitiativeToProject`: "The association that includes a project in an initiative and stores its manual ordering there. A project can support multiple initiatives, but cannot be linked to both an initiative and one of its ancestors or descendants." `initiativeToProjectCreate`: "Links an accessible, active project to an accessible, active initiative. Neither may be read-only. The link is rejected if the project is already in that initiative or one of its ancestors or descendants. App users need initiative:write scope." `initiativeRelationCreate`: "Adds a child initiative to a parent. Both must be accessible and unarchived, and the workspace must support sub-initiatives. When the new parent overlaps the child's existing hierarchy, the overlapping parent links are removed as part of the move. Cycles and excessive nesting are rejected." `initiativeRelationUpdate`: "Changes a child initiative's ordering within its parent. The relation's endpoints remain unchanged. Both initiatives must be visible to you." What the schema says: a project link is rejected on overlap; moving or creating an initiative parent link removes overlapping PARENT links. What Linear does when a relation edit would make an already-linked PROJECT sit under an initiative and its ancestor: **UNDETERMINED**, not documented in the pages or schema text we have. **Draqen decision W1B7-P7 (owner-approved Dec 3 2026, later answer; supersedes the client-side guided resolve):** the relation edit (and a project link create) is rejected by default with `422 initiative_project_conflict`; the problem body lists the conflicting projects, the initiatives involved (which side is kept, which side a resolve would unlink) and, when available, the exact link ids a resolve would remove. An explicit opt-in body object `resolve {strategy: unlink_conflicting_projects, link_ids}` makes the SERVER remove exactly those links in the same transaction under the same advisory lock, with `initiative.project_removed` per removed link (`reason=hierarchy_resolve`), one audit entry, the removed links in the response, `409 resolve_stale` when the set changed meanwhile, and both atoms `initiative.relation.manage` and `initiative.project.manage` (a link resolve needs the latter only). Never silent without the opt-in; idempotent; resolve is offered only when every conflicting item is readable by the caller (no leak) and at most 100 links. The opt-in is in the body, not the query, because the idempotency hash covers the body but not the query string. UI: a confirmation dialog ("N projects will be removed from <initiative> to keep <A> as parent of <B>") and a toast naming the count. **Undo is NOT in the first release**: undoing must also delete the new edge and restore the links atomically, which needs a server undo token (U-F10-72, after the first release, proposal awaiting owner). Specified in `features/F10-projects-roadmap.md` 4.2a, RULE-73, U-F10-69 and U-F10-70.

**Applied Dec 3 2026 (branch `docs/initiative-projects`):** `data-model/04` 5.16 (+1 table, decision row 20, ERD, migration step 3b), 5.1 `initiative_id` column removed from the plan (W1B7-O6, later pass), 5.13 and 5.15 text; `features/F10-projects-roadmap.md` 4.2, RULE-71..74, units U-F10-52 to U-F10-57 and amendments of U-F10-34/36/38/40/43/44/48/49/51, D-F10-10 resolved; `features/F21-import-sync-export.md` RULE-20b, F21-U44 amended, F21-U45; `catalogs/addenda/F10c-*.md`; `ui/planning.md` 4a.1; `ui/data-access.md`, `features/F26-ui-shell-sync-engine.md` (sync entity `InitiativeProject`); `glossary.md`; `11-data-model.md`; `review/ui-design/MOCK-TODO.md` M-INIT-2; `review/simplification-evidence-ledger.md`; `features/DECISIONS-ANSWERED.md` batch 35.

**Evidence obtained Dec 3 2026 (read-only UI observation, sanitised: `docs/review/linear-menu-audit/LINEAR-INITIATIVES-OBSERVED.md`).** On a Linear project page the right panel has a plural **Initiatives** section and an **Add initiative...** button that stays after one initiative is linked; the picker is a checklist (`aria-multiselectable`) listing every initiative with the linked ones checked, with type-to-filter. No live example of a project in two initiatives was seen, no "ancestor" hint text appeared (the workspace had no nested initiatives, so the ancestor rule is UNDETERMINED in the UI; it stays documented only in Linear's public GraphQL schema). Reading: Linear's UI and its GraphQL schema agree that a project can belong to several initiatives. This is evidence under D-B. The same observation recorded: fixed five initiative statuses (Proposed, Planned, Active, Completed, Canceled), priority (none, urgent, high, medium, low), initiative labels, one lead team with a derived "Contributing teams" group, built-in Active / Planned / All tabs and an "Add new view" on the initiative page, no visibility property seen, no sub-initiative UI on a non-Enterprise plan.

Evidence collected Dec 2 2026:

- `https://linear.app/docs/initiatives`, `https://linear.app/docs/sub-initiatives`, `https://linear.app/docs/projects`: **do not state it.** Verdict from these pages: UNVERIFIED.
- Observation notes (`research/linear-settings-observed.md`, `review/linear-menu-audit/LINEAR-OBSERVED.md`): show the shortcut "initiatives `P then N`" on a project (plural, weak hint only). UNVERIFIED.
- **New, documented Linear behaviour:** Linear's public GraphQL schema (`https://raw.githubusercontent.com/linear/linear/master/packages/sdk/src/schema.graphql`, linked from `https://linear.app/llms.txt`) describes the join entity `InitiativeToProject`: "A project can support multiple initiatives, but cannot be linked to both an initiative and one of its ancestors or descendants." Its mutation `initiativeToProjectCreate` is "rejected if the project is already in that initiative or one of its ancestors or descendants". It also describes `InitiativeRelation` (parent is `initiative`, child is `relatedInitiative`, `sortOrder` per parent, "Cycles and excessive nesting depth are prevented"; creating a parent that overlaps the child's existing hierarchy removes the overlapping parent links as part of the move). This is vendor API documentation, not a UI observation; it is strong evidence but the owner has kept the question open.
- How to verify read-only in the UI: in a Linear workspace with initiatives enabled, open a project's properties (or its overview) and check whether the Initiatives field accepts a second initiative that is not an ancestor or descendant of the first; do not create anything in a customer workspace. Done read-only on Dec 3 2026 for the multi-select part (see the evidence above); the ancestor rule stays UNVERIFIED in the UI and is taken from the GraphQL schema.

Adopted; **simplified migration (owner-approved Dec 3 2026, W1B7-O6):** the only storage is the new table `initiative_projects(workspace_id, initiative_id, project_id, sort_key, created_by_id, created_at)` with the Linear rule "never both an initiative and its ancestor/descendant". `projects.initiative_id` does **not exist in production at all**: no legacy column, no backfill, no dual-write, no read-only phase, no contract migration and no contract unit (U-F10-54 is withdrawn; no initiative data exists before the first release, so nothing needs migrating). Rollups 13.4 already work over a set of projects. Table count 377 to 378.

### 13.7 Import (F21)

Linear initiatives, sub-initiatives and **every parent link** are imported as `initiatives` rows and `initiative_relations`; nothing is flattened. A link that would exceed depth 5 or close a cycle in the target (cannot occur if the source obeys the same rules) is skipped with a warning and listed in the loss report. A Linear project in several initiatives (Dec 3 2026, W1B7-Q1 adopted): every link is imported into `initiative_projects` after all `initiative_relations` exist, through the same service as the API; a link that would put the project under an initiative and its ancestor or descendant is skipped with warning `initiative_project_link_skipped` and listed in the loss report (F21 RULE-20b). The warning `multi_initiative` is withdrawn.

### 13.8 Other Linear initiative properties noticed (not part of this decision)

The Linear page lists initiative priority, labels and label groups, a lead team, initiative ID (`I-n`), status values Proposed, Planned, Active, Completed, Canceled, resources and saved initiative views (Enterprise). **Owner-approved Dec 3 2026 (W1B7-O7, closes W1B7-Q2a):** FIRST RELEASE: initiative status (single choice Proposed, Planned, Active, Completed, Canceled; the status names Proposed, Planned, Active, Completed, Canceled with default Planned are owner-approved, W1B7-P8), priority (none, urgent, high, medium, low), initiative labels (ONE shared label set: `project_labels` gets an `applies_to` column, plus one join table `initiative_label_assignments`, +1 table, 378 to 379; mechanism decided by the assistant on the owner's delegation, section 13.9), saved views of initiatives (reusing `saved_views`, built-in tabs Active, Planned, All plus custom views). AFTER THE FIRST RELEASE: lead team (single team FK; picker groups No lead team, Contributing teams derived from the initiative's projects, Your teams) and private or team-visibility initiatives (needs visibility and security tests). The owner also asked whether label groups, the initiative id `I-n` and initiative resources belong in the plan: under rule D-B (all Linear functionality is required, no feature cut) they are REQUIRED parity items scheduled AFTER the first release, with the simplest designs in 13.9 (proposals awaiting owner for timing and shape). Details: `data-model/04` 5.13 and 5.17, F10 4.1 and units U-F10-58 to U-F10-68.

**IDEA I-1 (proposal awaiting owner, NOT adopted, not in Linear: needs evidence under D-B): link an initiative to a label** so that issues carrying the label are attached to or roll up under the initiative, and/or **convert a deleted initiative into a label** so its history can still group issues. It stays unadopted; no unit, no table. The owner can answer these FIVE concrete questions (also in `features/DECISIONS-ANSWERED.md` batch 37): **Q1** what should attaching do: (a) filter only (the initiative page lists issues carrying the label), (b) roll the issues up into initiative progress and health, (c) both; **Q2** cardinality: one label per initiative or many, and may one label attach to several initiatives; **Q3** which labels: existing issue labels, or only the new initiative-scoped labels (`applies_to`); **Q4** a deleted initiative: offer "convert to label" always, only on request, or never, and what happens to its history, projects and issues; **Q5** double counting and permission: an issue that is in a project of the initiative AND carries the label counts once (recommended), and who may attach (initiative editors or label managers). Minimal design sketch (no units, no tables added): a set-valued link between initiative and issue label, either a join table `initiative_issue_labels(workspace_id, initiative_id, label_id)` with unique pair, or a nullable label reference `initiatives.issue_label_id`; reads compute `issues(X) = issues of projects(X) UNION issues carrying the label`, a DISTINCT set, never summed, viewer-computed through the visibility function, nothing stored. Cost estimate if adopted: 1 table or column, 1 migration unit (S), 1 service and rollup extension (M), 1 UI unit (M), 1 test unit (M), about 3.5 session-days, counted only if the owner adopts it.

### 13.9 Decisions of Dec 3 2026 (later answers: status names, label mechanism, after-release shapes)

- **Status names (W1B7-P8): owner-approved.** Proposed, Planned, Active, Completed, Canceled; default Planned.
- **Initiative labels (W1B7-P9): decided by the assistant on the owner's delegation Dec 3 2026 ("look and decide, simple clean approach"); the owner may overturn.** ONE shared label set: the table `project_labels` (called planning labels in prose, name unchanged) gets `applies_to text[]` (`project`, `initiative`, at least one, default `{project}`), plus the join table `initiative_label_assignments` already planned; 379 tables in total, no further table. The UI keeps Linear's names: "Project labels" and "Initiative labels" are two views of the same table filtered by `applies_to`. **Why:** (1) foreign keys and tombstones, which a label-id array lacks; (2) one label admin UI and one merge path; (3) Linear's separate sets are reproduced by `applies_to` (an admin can make a label initiative-only); (4) label groups later by `parent_id` on the same table; (5) the cheapest sync (one label entity). **Rejected:** a `label_ids uuid[]` on `initiatives` (no referential integrity, no reverse index for "initiatives with label X", dangling ids after a label purge, no per-row actor) and a separate initiative label set (2 more tables, 380 and 381, a duplicated admin UI and merge logic). Cost of the choice: the `applies_to` scope is enforced by the service and a guard trigger, not by a foreign key.
- **Lead team and private initiatives (W1B7-O8): owner-approved IN PRINCIPLE** ("yes if simpler, clearer and secure"), in the after-first-release slice. Shape: `initiatives.lead_team_id` (nullable single team FK) and `initiatives.visibility` in (`workspace`, `team`). **Visibility set for `team`: the lead team's members, the initiative owner and holders of `initiative.edit`.** Evaluated against simple, clear, secure: (a) lead team plus the teams of the initiative's projects (rejected: the audience changes silently when a project is linked, an editor of a project could widen a private initiative's audience, and the visibility function would be circular with project and link visibility); (b) an explicit `initiative_teams` join table (more flexible, +1 table to 380, a second admin surface; NOT adopted, and adopting it would need the owner to reconfirm); (c) lead team only (chosen: one FK, no new table, stable and explicit). Contributing teams stay a display-only picker group. Limitation: one team sees a private initiative.
- **Label groups, initiative id `I-n`, initiative resources (W1B7-O9): REQUIRED parity under rule D-B, scheduled AFTER the first release; proposals awaiting owner for timing and shape.** Label groups: `parent_id` on the same label table, one level. `I-n`: `initiatives.number` from a per-workspace counter column like issue numbers, never reused. Resources: reuse the `project_resources` row shape (link or file) with a nullable `initiative_id`, no new table. Units U-F10-73 to U-F10-80, tagged `after`.
