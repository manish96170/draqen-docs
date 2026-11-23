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
| Members and roles | members list, project lead, **role field defaults** (Developer lead, Product lead...) inherited by new issues (`project_role_defaults`) |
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
Timeline of projects (and optionally initiatives later) grouped by team/lead/status; bars show progress; dependencies as arrows; today line; zoom (month/quarter/year); **filters** by team, lead, label, status, priority; **drag to change dates** (writes start/target dates, audited, permission `project.edit`); milestone markers; export PNG/CSV; **share roadmap** as a read-only link (token, expiry, revocable, optional hide-fields setting, respects customer-visibility so internal items are excluded). Lazy chunk.

**Per-company share (decided Nov 17):** a share restricted to one customer organisation shows **only the projects linked to that organisation** (Customer > Projects linked, `customer_projects`); with no links the share is empty and the dialog warns. **Cross-company authorisation (Enterprise, cross-company mode):** company A can grant company B view access to a project (or team) via Admin > Organisations > Sharing; granted projects appear in B's project list and roadmap read-only with a "Shared by A" badge; company C sees nothing; roadmap share links never use these grants. Spec: `features/F10-projects-roadmap.md` RULE-56, 56a.

## 4. Releases (versions)
List per team/project with state (planned, in progress, released, archived), date, progress by issues, issues fixed in / affecting version; **release notes** generator: group issues by type/label, edit rich text, publish to a shareable page, optionally post to Slack/Teams and email customers; fields `affects_versions`/`fix_versions` link issues; release page shows scope and unresolved issues with "move to next release" action.

### 4a. Settings pages for projects (Added Nov 23 (batch 26, `review/linear-settings-parity.md`); proposals awaiting owner, not owner decisions.)
- **Project templates** manager (Settings > Projects): list, create from a project, edit, delete; blueprint presets "Feature project" and "Bug bash" stay read-only; the recurring update-reminder rule inside a template is created disabled (RULE-24). Planned page, table `project_templates`, atom `project.template.manage`, tier P.
- **Project labels**: see `ui/admin-workspace.md` 1a.
- **Project statuses**: the set is **fixed** (`backlog planned started paused completed canceled`, `data-model/04` decision 1); admins rename the names through terminology (F10 RULE-60) and cannot add or remove statuses. The Settings entry shows the six names and the rename link only. Revisit only if the owner asks for custom project statuses.
- **Project updates**: workspace default cadence (`ui/admin-workspace.md` 1a).
- **Initiatives and naming.** Linear's Initiative groups projects (parent and sub-initiatives). In Jira terms it corresponds to the **Initiative level of Jira Plans (Advanced Roadmaps), the hierarchy level above Epic**, not to the Epic; a Linear Project is closer to a Jira Epic. UNVERIFIED against Atlassian docs (product knowledge). Draqen already has the Epic (issue type, level 2) and Projects (F10); the Initiative level is the one missing level and stays after the first release (E5 is P2 in the catalog and P3 in `04-phases.md`; the sequencing that counts is P3). Modelling choice (a separate `initiatives` table grouping projects, per `11-data-model.md`, versus a hierarchy level above Epic) is open: proposal, separate table.

## 5. API
`/v1/projects` (+ `/milestones`, `/updates`, `/dependencies`, `/resources`, `/members`), `/v1/cycles`, `/v1/cycles/{id}/complete`, `/v1/cycles/{id}/snapshots`, `/v1/roadmap?filter=`, `/v1/roadmap/shares`, `/v1/releases`, `/v1/releases/{id}/notes`.

## 6. Decisions (Nov 16)
1. Initiatives stay out of the full launch (can be added later; catalog P3). 2. Shared roadmap = token link, optionally restricted to a customer org, expiring and revocable. 3. Project templates ship a recurring project-update reminder rule, **off by default**. Status: **reviewed**.
4. (Nov 17) Roadmap share per customer org = projects linked via `customer_projects` only; cross-company project sharing via `organization_grants` (D-F10-3).

**Data access:** `ui/data-access.md`. This page differs: Synced/windowed: Project, Milestone, Cycle, Release, Issue (windowed), Team, Member. On demand: project updates, resources, dependencies, roadmap shares, cycle snapshots, release notes via RTK Query. Mutations: project/milestone/cycle/release edits, cycle complete, roadmap drag (queued where the entity is synced). Server fallback: `fetchEntity` and `serverQuery` for older issues.
