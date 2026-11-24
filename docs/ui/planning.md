# UI: Planning: Projects, Cycles, Roadmap, Releases (reviewed)

Tier: mixed (some pages L, some P, after first release); see `README-ui-set.md` section 1b.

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
| Members and project roles | members list, project lead, **role field defaults** (Developer lead, Product lead...) inherited by new issues (`project_role_defaults`) |
| Milestones | name, target date, progress, issues grouped by milestone |

Keyboard: `C` create issue in project, `Shift+P` add selected issues to project, `Mod+I` toggle details sidebar.

## 2. Cycles (per team; Phase-2 build wave but in the full launch)
| Area | Behaviour |
|---|---|
| Current cycle | Header with dates, progress ring, scope change (added/removed after start), issues list/board, capacity vs estimate bar |
| Cycle list | Upcoming, current, past with completion %, velocity; cooldown periods shown |
| Charts | Burndown, velocity, capacity, scope creep, cumulative flow (lazy chunk, rollups from `cycle_snapshots`) |
| Planning view | Two panes: team backlog (filterable) and next cycle; drag or `Enter` / `Shift+Enter` to assign (08 cycle planning); capacity per member (`member_capacity`), warns when over capacity |
| Review notes | Per cycle summary doc (what shipped, carried over, learnings), template, shareable |
| Complete flow | At end (auto or manual): choose per unfinished issue rollover to next cycle / backlog / keep; auto-rollover setting default; summary posted as review note; undo within 24 h |

Settings come from team settings (start day, length, cooldown, auto-create N ahead, auto-rollover, capacity).

## 3. Roadmap
Timeline of projects (initiatives as group rows when enabled, 4a.1) grouped by team/lead/status; bars show progress; dependencies as arrows; today line; zoom (month/quarter/year); **filters** by team, lead, label, status, priority; **drag to change dates** (writes start/target dates, audited, permission `project.edit`); milestone markers; export PNG/CSV; **share roadmap** as a read-only link (token, expiry, revocable, optional hide-fields setting, respects customer-visibility so internal items are excluded). Lazy chunk.

**Per-company share (decided Nov 17):** a share restricted to one customer organisation shows **only the projects linked to that organisation** (Customer > Projects linked, `customer_projects`); with no links the share is empty and the dialog warns. **Cross-company authorisation (Enterprise, cross-company mode):** company A can grant company B view access to a project (or team) via Admin > Organisations > Sharing; granted projects appear in B's project list and roadmap read-only with a "Shared by A" badge; company C sees nothing; roadmap share links never use these grants. Spec: `features/F10-projects-roadmap.md` RULE-56, 56a.

## 4. Releases
**One name (batch 28, owner decision Nov 24: Linear names win).** The user-facing object is a **Release**. Jira's "Version" (scope container with fix and affects fields) and Linear's release publication (notes, pipeline stage) are the two faces of the same thing: one Release has a state, a scope of issues, and optional release notes. Tables `versions` and `releases`, the term key `version`, atoms and routes keep their names (internal). Owner doc: this section and `features/F11-cycles-releases.md`; other docs link here.

List per team/project with state (planned, in progress, released, archived), date, progress by issues, issues fixed in / affecting the release; **release notes** generator: group issues by type/label, edit rich text, publish to a shareable page, optionally post to Slack/Teams and email customers; issue fields "Affects release" and "Fix release" (`affects_versions`/`fix_versions`, internal names) link issues; release page shows scope and unresolved issues with "move to next release" action.

### 4a. Initiatives, project statuses and project settings pages (batch 27, Nov 24 2026)
Decision status: **Initiatives are built and counted, tier GA (owner decision Nov 24; the GA tier and the counting are owner-approved)**. The page shapes below are autopilot picks awaiting owner. Linear and Jira statements are UNVERIFIED unless marked "observed" (`research/linear-settings-observed.md`).

**4a.1 Initiatives (flat, off by default).** Setting `planning.initiatives_enabled` (Settings > Features > Initiatives, default off). When off: no sidebar entry, no picker field, no roadmap group, API `404 feature_disabled`. Guests and customers never see initiatives. Linear's Initiative maps to the Jira Plans Initiative level above Epic (UNVERIFIED); a Linear Project is closer to a Jira Epic. Sub-initiatives are Enterprise-only in the observed Linear plan, so Draqen has one level.
- **List** `/initiatives`: table of initiatives, columns name, status (`planned, started, completed, canceled`), health, owner, target date, projects (count the viewer may see), latest update age; group by status or owner; keyboard `C` creates; empty state explains the level and links to the setting.
- **Detail** `/initiatives/:slug`, tabs **Overview** (summary, description, owner, dates, health from the latest update), **Projects** (projects of the initiative with their own status, health and progress side by side; no aggregate percentage; add or remove project; a project belongs to one initiative), **Updates** (feed and composer, same component and reminders as project updates, health picker), **Settings** (name, slug, icon, archive, delete: projects are detached).
- **Roadmap**: group-by option "Initiative" (only when enabled): one row per initiative spanning the earliest start to the latest target of its visible projects, projects as bars under it. Project properties sidebar gets an **Initiative** field (picker, none allowed).
- **Update model shared with projects:** workspace update schedule (cadence none, weekly, biweekly, monthly; reminders to leads or owners) and one Slack route for all project and initiative updates (Settings > Projects > Updates, Settings > Features > Initiatives). Observed Linear rule copied loosely: updates are posted to Slack only when the item has at least one non-private team.
- Units: U-F10-34 to U-F10-44 (F10), F21-U44 (imports).

**4a.2 Project statuses (category-based, replaces the fixed six).** Observed Linear model: five fixed categories (Backlog, Planned, In Progress, Completed, Canceled) with several admin-managed custom statuses inside each category. Draqen: table `project_statuses` (`data-model/04` 5.12), workspace level, Settings > Projects > Statuses (`ui/admin-workspace.md` 3c). Seed rows Backlog, Planned, In Progress, Paused (in `started`, autopilot pick), Completed, Canceled. Teams cannot define their own set yet (observed Linear allows inherit or override; recorded later). Filters, counters, roadmap colours and timestamps use the category.

**4a.3 Project templates manager** (Settings > Projects > Templates, `ui/admin-workspace.md` 3f), **project labels** (`ui/admin-workspace.md` 1a, 3d), **project updates** (3e). Table `project_templates`, atom `project.template.manage`, units U-F10-13 and U-F10-26 (admin page), U-F10-41 (statuses, labels, updates settings).

## 5. API
`/v1/projects` (+ `/milestones`, `/updates`, `/dependencies`, `/resources`, `/members`), `/v1/cycles`, `/v1/cycles/{id}/complete`, `/v1/cycles/{id}/snapshots`, `/v1/roadmap?filter=`, `/v1/roadmap/shares`, `/v1/releases`, `/v1/releases/{id}/notes`.

## 6. Decisions (Nov 16)
1. Initiatives stay out of the full launch (can be added later; catalog P3). 2. Shared roadmap = token link, optionally restricted to a customer org, expiring and revocable. 3. Project templates ship a recurring project-update reminder rule, **off by default**. Status: **reviewed**.
4. (Nov 17) Roadmap share per customer org = projects linked via `customer_projects` only; cross-company project sharing via `organization_grants` (D-F10-3).

**Data access:** `ui/data-access.md`. This page differs: Synced/windowed: Project, Milestone, Cycle, Release, Issue (windowed), Team, Member. On demand: project updates, resources, dependencies, roadmap shares, cycle snapshots, release notes via RTK Query. Mutations: project/milestone/cycle/release edits, cycle complete, roadmap drag (queued where the entity is synced). Server fallback: `fetchEntity` and `serverQuery` for older issues.
