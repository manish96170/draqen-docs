# UI: Planning: Projects, Cycles, Roadmap, Releases (reviewed)

Provenance: Nov 16 answers. Related: `11-data-model.md` 3.5, `ui/issue-list.md`, `ui/admin-teams.md`.

## 1. Projects
**List** (`/projects`, `G P`): grouping (status, lead, team, health, priority), filters, columns (lead, health, progress %, target date, teams, priority, labels), saved views, create `C` in context, inline status/health/lead pickers, favorites.
**Detail** (`/project/:id`) with tabs: Overview (description rich text, properties sidebar, latest update, milestones with progress, resources/links), Issues (same list/board component scoped to project), Updates (feed), Documents (Phase 2 docs), Dependencies, Graph (burn-up/progress), Settings.
| Feature (decided) | Behaviour |
|---|---|
| Status | backlog, planned, started, paused, completed, canceled (names via terminology/config) |
| Health | on track / at risk / off track, set manually in updates; optional auto-suggest from progress vs dates |
| Progress | % by issue count or estimate-weighted (setting), scope-change aware; **progress graph** (burn-up with scope line, target date marker) |
| Priority and labels | project priority (same 5 levels) and project labels |
| Dependencies | project A blocks/is blocked by B; warnings when dates conflict; shown on roadmap |
| Templates | project templates (milestones, default issues, role defaults, documents) |
| Updates | post with health, body, mentions; notifies subscribers/members; update reminders on a cadence (optional rule) |
| Resources | links and files attached to project |
| Members and roles | members list, project lead, **role field defaults** (Developer lead, Product lead...) inherited by new issues (`project_role_defaults`) |
| Milestones | name, target date, progress, issues grouped by milestone |
Keyboard: `C` create issue in project, `Shift+P` add selected issues to project, `Mod+I` toggle details sidebar.

## 2. Cycles (per team; Phase-2 build wave but in launch scope)
| Area | Behaviour |
|---|---|
| Current cycle | Header with dates, progress ring, scope change (added/removed after start), issues list/board, capacity vs estimate bar |
| Cycle list | Upcoming, current, past with completion %, velocity; cooldown periods shown |
| Charts | Burndown, velocity, capacity, scope creep, cumulative flow (lazy chunk, rollups from `cycle_snapshots`) |
| Planning view | Two panes: team backlog (filterable) and next cycle; drag or `Shift+C` to assign; capacity per member (`member_capacity`), warns when over capacity |
| Review notes | Per cycle summary doc (what shipped, carried over, learnings), template, shareable |
| Complete flow | At end (auto or manual): choose per unfinished issue rollover to next cycle / backlog / keep; auto-rollover setting default; summary posted as review note; undo within 24 h |
Settings come from team settings (start day, length, cooldown, auto-create N ahead, auto-rollover, capacity).

## 3. Roadmap
Timeline of projects (and optionally initiatives later) grouped by team/lead/status; bars show progress; dependencies as arrows; today line; zoom (month/quarter/year); **filters** by team, lead, label, status, priority; **drag to change dates** (writes start/target dates, audited, permission `project.edit`); milestone markers; export PNG/CSV; **share roadmap** as a read-only link (token, expiry, revocable, optional hide-fields setting, respects customer-visibility so internal items are excluded). Lazy chunk.

**Per-company share (decided Nov 17):** a share restricted to one customer organisation shows **only the projects linked to that organisation** (Customer > Projects linked, `customer_projects`); with no links the share is empty and the dialog warns. **Cross-company authorisation (Enterprise, cross-company mode):** company A can grant company B view access to a project (or team) via Admin > Organisations > Sharing; granted projects appear in B's project list and roadmap read-only with a "Shared by A" badge; company C sees nothing; roadmap share links never use these grants. Spec: `features/F10-projects-roadmap.md` RULE-56, 56a.

## 4. Releases (versions)
List per team/project with state (planned, in progress, released, archived), date, progress by issues, issues fixed in / affecting version; **release notes** generator: group issues by type/label, edit rich text, publish to a shareable page, optionally post to Slack/Teams and email customers; fields `affects_versions`/`fix_versions` link issues; release page shows scope and unresolved issues with "move to next release" action.

## 5. API
`/v1/projects` (+ `/milestones`, `/updates`, `/dependencies`, `/resources`, `/members`), `/v1/cycles`, `/v1/cycles/{id}/complete`, `/v1/cycles/{id}/snapshots`, `/v1/roadmap?filter=`, `/v1/roadmap/shares`, `/v1/releases`, `/v1/releases/{id}/notes`.

## 6. Decisions (Nov 16)
1. Initiatives stay out of launch scope (can be added later; catalog P3). 2. Shared roadmap = token link, optionally restricted to a customer org, expiring and revocable. 3. Project templates ship a recurring project-update reminder rule, **off by default**. Status: **reviewed**.
4. (Nov 17) Roadmap share per customer org = projects linked via `customer_projects` only; cross-company project sharing via `organization_grants` (D-F10-3).

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Project, Milestone, Cycle, Release, Issue (windowed), Team, Member |
| On demand / RTK Query | project updates, resources, dependencies, roadmap shares, cycle snapshots, release notes via RTK Query |
| Mutations | project/milestone/cycle/release edits, cycle complete, roadmap drag (queued where the entity is synced) |
| Server fallback | `fetchEntity` and `serverQuery` for older issues |
