# ADR-015: Work hierarchy (Initiative, Project, Epic, Issue, Sub-issue)

Status: **Proposed: the owner approved the direction on Nov 24 2026; the refinements below (R3 copy-once, R7 same-team rule, R8 move behaviour, R4 epics off by default, the flat initiative shape) are autopilot picks awaiting owner.** Binding owner decisions of Nov 24: Initiatives are built and counted in the plan (flat, one level, workspace-level group of projects, off by default per workspace); hierarchy Initiative > Project > Epic > Issue > Sub-issue with every level above Issue optional; **owner-approved Nov 24: initiatives are counted in the plan as tier GA (not in the first release)**. Companion analysis of admin tiers: `review/hierarchy-and-admin-tiers.md` (part B). Section 8 is now applied (batch 27, `features/DECISIONS-ANSWERED.md`); section 12 lists what was changed.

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
| R15 | Search and filters | **Two filter fields, no new engine** | Add filter keys `epic` (ancestor of type epic; resolved through `parent_id` for depth 1, indexed) and, later, `initiative` (through `projects.initiative_id`). Group-by `project` and `epic` (the second only when epics are enabled in the team). Epic is already filterable as `issue_type`. |
| R16 | Boards and roadmaps | **Nothing new at launch** | Roadmap stays projects only (`ui/planning.md` 3). Epic roadmap bars are **not** proposed. Initiative grouping of the roadmap is the only addition, when initiatives exist (one more "group by" option). |
| R17 | API shape (Linear conventions) | **No new resources except initiatives** | Epics are `/v1/issues` with `issue_type_id`. Issue gets no new field. `GET /v1/initiatives` (+ `POST`, `PATCH`, `DELETE`) later; project body gets `initiative_id`. Names follow Linear: `initiative`, `project`, `issue`, `parent`. |
| R18 | Sync engine (F26, F17) | **Small** | Epics are windowed issues, so an issue in the window may reference an epic outside it: the existing `fetchEntity` fallback covers it (UI shows the parent chip from `include=parent`). Initiatives are a tiny synced-metadata entity like Project (add to `ui/data-access.md` and to the F26 registry). Notifications: epic subscribers follow the issue rules; initiative updates later feed Pulse (F17), not now. |
| R19 | Jira import (F21) | **Mostly done** | Epic (hierarchy level 1) -> Draqen epic type when epics are enabled in the target team, else the existing fallback (label `epic:<name>` + relation, F21 RULE-20). Epic Link / `parent` -> `parent_id`. Plans initiative: Jira exposes it as an issue type above Epic (UNVERIFIED): import as an issue of an `Initiative`-named type is **rejected** (would add a level); import as an `initiatives` row only when initiatives are enabled, otherwise counted `skipped_unsupported` like today. |
| R20 | Linear import | **Project and Initiative** | Linear Project -> Draqen Project (already). Linear Initiative -> `initiatives` row and `projects.initiative_id` when initiatives are enabled (replaces `skipped_unsupported`); Linear sub-initiatives are flattened to the root (see 5.3). Linear has no epic, so nothing to map. Linear sub-issues -> `parent_id` (same team required; cross-team Linear sub-issues UNVERIFIED as possible, import must keep them but cannot: they are imported detached with a `relates` relation and `parent_cross_team` warning). |

## 5. Decision (proposed)

### 5.1 Model
```
Initiative (later, flat)  1 --- * Project   (projects.initiative_id, nullable, one initiative per project)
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
- **One table `initiatives`** (`id, workspace_id, name, slug, description, status, owner_id, target_date, sort_key`, standard columns). **Not** the two-table many-to-many and **no sub-initiatives** (drop `parent_initiative_id` and `initiative_projects` from the `11-data-model.md` sketch). A project belongs to at most one initiative through `projects.initiative_id`.
- Status values: reuse the project status set (fixed).
- Updates: initiatives share the project update model (table `initiative_updates`, one update service, schedule and reminders, one Slack route). Fields: owner, target date, health (set by the latest update), status (fixed `planned, started, completed, canceled`). Still no progress percentage and no health auto-suggest. Observed Linear (`research/linear-settings-observed.md` 4.4): sub-initiatives are Enterprise-only there, which supports flat. Tables, setting `planning.initiatives_enabled`, units U-F10-34 to U-F10-44 and F21-U44 are in the docs (section 12).
- Counter-view: a project in several initiatives is a Linear feature (UNVERIFIED). If owners need it, `initiative_projects` is an expand-only migration later (copy `initiative_id` rows into a join table, keep the column read-only for one release).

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
5. Initiatives add a page, a setting, a sync entity, atoms and an import path for one level that Linear itself positions as optional.

## 8. Consequences if accepted (docs and units that would change; nothing is changed by this ADR)

| Doc | Change |
|---|---|
| `data-model/02-issues-core.md` | 3.3 and `issues_parent_guard`: same-team check; move operation: `cleared` list adds `parent_id`, `include_sub_issues` default true (3.x move) |
| `features/F04-issues-core.md` | RULE-6 (+ same team), move endpoint text and request default, create path default project from epic, filter registry (`epic`), RULE-26 note "epic uses the same rule", units F04-U17 and the move unit |
| `data-model/03-workflow-fields-config.md` | Software blueprint seed: epic disabled; help text of `issues.max_sub_issue_depth` |
| `features/F03-workspace-teams-blueprints.md` | blueprint table: Software epic off |
| `features/F21-import-sync-export.md` | RULE-20 (Epic when enabled, cross-team parent warning), 1286 (initiatives mapped when enabled, P3) |
| `ui/planning.md` 4a, `02-feature-catalog.md` E5, `04-phases.md`, `11-data-model.md` 109-110, `glossary.md` | Initiative shape: single table, `projects.initiative_id`, no sub-initiatives; E5 P3 text |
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
4. Initiative: flat, one initiative per project, build in P3 (default yes)?
5. Keep depth default 5 (default yes)?

## 11. Unverified claims

All statements about how Linear and Jira behave (depth limits, cross-team sub-issues, projects in several initiatives, Jira Plans initiative as issue type, Premium gating) are **UNVERIFIED** against vendor documentation; they come from product knowledge. Work-unit sizes are estimates.

## 12. Applied in batch 27 (Nov 24 2026)

| Doc | What changed |
|---|---|
| `data-model/02-issues-core.md` | `issues_parent_guard`: same-team rule, move carries children and clears the parent, default project from epic (copy once) |
| `data-model/03-workflow-fields-config.md` | Software blueprint ships epic disabled; settings `planning.initiatives_enabled`, update schedules, Slack route; depth help text |
| `data-model/04-planning-views-content.md` | `initiatives` (5.13), `initiative_updates` (5.14), `project_statuses` (5.12, category-based), `projects.status_id`, `status_category`, `initiative_id` |
| `features/F04`, `F10`, `F21` | units F04-U42 to U44, U-F10-34 to U-F10-44, F21-U44 (Jira Plans and Linear initiative mappings) |
| `ui/planning.md` 4a | initiative pages (list, detail, roadmap row), project statuses |
| Tiers | initiatives GA and counted (owner-approved Nov 24); epics off by default per team; five levels only when every optional level is switched on |
| Seats (admin tiers, owner-approved Nov 24) | a person in two workspaces counts as one seat in each workspace (seat policy per workspace) |

Project label and sub-initiative import: a Linear project in several initiatives is imported into the first (warning `multi_initiative`); Linear sub-initiatives are flattened (warning `sub_initiative_flattened`). Unverified: all Linear and Jira behaviour statements remain from product knowledge or the 2026-11-24 observation of one workspace on one plan.
