# UI: Admin / Team settings (reviewed)

Pattern (N14 b, Nov 20): settings rows, source badges, draft/publish bar, entitlement locks and permission gates follow design-system 5.37 and `ui/admin.md` section 3; this spec lists only its differences. Full text slimming of the repeated parts is a follow-up (see `review/ui-design/RESOLUTION.md`).
Provenance: Nov 16 answers. Related: `ui/admin-workflow.md`, `ui/issue-list.md`, `11-data-model.md`.

## 1. Pages (per team, plus Teams list)
Teams list (create, archive, reorder, private/sub-teams), then per team:
| Tab | Settings |
|---|---|
| General | Key (issue prefix, immutable after first issue unless confirmed), name, icon, colour, description, private team, parent team (sub-team inherits workflow/cycles/labels per toggles), default language/timezone override |
| Members | Add/remove, team role (owner/member) plus workspace role scope assignments (ui/admin-access.md), invitations |
| Workflow | Default workflow, enabled issue types and their workflows, transition mode, status visibility, duplicate behaviour (ui/admin-workflow.md) |
| Cycles | On/off, start day, duration, cooldown, auto-create N ahead, auto-rollover, capacity on/off |
| Triage | On/off, who can triage (roles/groups), default triage assignee, auto-routing rules, snooze options |
| Estimates | Scale (points/t-shirt/hours/none), time tracking on/off, remaining-estimate auto-reduce, customer-visible worklogs |
| Service desk | On/off, SLA policy, business-hours calendar, support email address(es), queue defaults, canned responses, CSAT on/off (default off), customer visibility mode and hide-label, assignee display to customers |
| Defaults | Default assignee, component default assignees, auto-assign-to-self rules, templates (default per type), default priority, default labels, role-field defaults |
| Git | Linked repositories, branch naming format (`{key}-{slug}`), status mapping (PR open -> In Review, merged -> Code Merged), auto-link by key |
| Collaboration and visibility | Comment feature switches (threads, reactions, edit window, delete, resolve, canned, translate, inline), internal/external default, customer assignee display, notification defaults for the team |
| Realtime (after first release, section 2a) | `realtime.mode`, `realtime.poll_interval_s`, `realtime.push_channels` with requested and effective mode |

Everything shows effective value + source (X1 inheritance: workspace default, team override).

### 1a. Issue templates manager (Added Nov 23 (batch 26, `review/linear-settings-parity.md`); proposals awaiting owner, not owner decisions.)
The Defaults tab lists the team's issue templates (`issue_templates`, F04-U24 picker, `Alt+C`); a workspace-level list sits in Settings > Issues > Issue templates with the same table, scope column (workspace or team) and permission `issue.template.manage`. Planned page, tier GA (after first release); about 2 units (M UI, S API glue) not yet in a feature table.
Per-team settings are reachable from the settings shell group **Your teams** (`/admin/team/:team`, `ui/shell.md` 2.4); the Teams list has a **New team** dialog (key, blueprint, private, parent).

### 1b. Create-team dialog (batch 27; spec, autopilot picks awaiting owner)
`New team` on the Teams list (`team.create`, entitlement `teams.max`, `private_teams` for private, `sub_teams.max_depth` for a parent) opens `CreateTeamDialog` (F03-25): **Name** (required, 1 to 60), **Key** (auto from the name, 2 to 6 letters, editable until the first issue; uniqueness check on blur, alias collisions refused), **Blueprint** (Software, Support, Blank; applies workflow, issue types, epics off by default), **Privacy** (workspace-visible default, or private), **Parent team** (optional picker; shows the inherited settings note, depth limit 3), **Icon and colour** (optional). Submit `POST /v1/teams`; success opens the new team's settings (`/admin/team/:team`) and emits `team.created`. Errors: `key_taken`, `plan_limit` (402 with upgrade link), `parent_depth_exceeded`. Keyboard: `Enter` submits, `Esc` cancels, focus starts in Name. Observed Linear: nested teams inherit settings and workflows from the parent and roll up in the parent's views; Draqen's team tree (`team_closure`, settings resolution through ancestors, F03 RULE-11) already covers this, no new unit.

## 2. Behaviour
- Private teams: invisible to non-members in lists/search/pickers; admins see them in admin only.
- Archiving a team requires choosing what happens to issues (move to another team / keep readonly).
- Team key change shows impact (old links redirect via `external_refs`).
- Sub-teams: toggles for what is inherited (workflow, cycles, labels, templates, SLA); overrides allowed.
- Changes that affect gates/rules/fields use draft and publish where applicable (workflow, fields, roles, rules); simple settings save immediately.


## 2a. Realtime (settings section, F17 8.6a) - after first release (N2)
The Realtime admin pages are not built in the first release (F17-U39 is in F17 10.1); the poll interval stays a setting and a config key (`realtime.poll_interval_s`). This section is the target design. The same section in `admin-workspace.md` is the workspace-level copy; keep one owner when it is built.
A **Realtime** section appears on the team settings page (tab **Realtime**, after Collaboration) and overrides the workspace value for this team. It edits `realtime.mode`, `realtime.poll_interval_s`, `realtime.push_channels` (each shows value + source: workspace default or team override) and shows the **requested** mode (what this scope asks for, default `Hybrid`) next to the **effective** mode (what the server actually serves) with the reason (Nov 19, F17 8.6a, ADR-012 amendment).
| Control | Behaviour |
|---|---|
| Mode radio | `Poll only` (no live connections, no connection cost) / `Hybrid` (default: push for the chosen channels, poll the rest) / `Push` (everything live). Sets the **requested** mode only. Reset to inherited |
| Effective mode line | Under the radio: `Requested: Hybrid` / `Effective: Poll every 5 s` with a reason badge from `GET /v1/me/realtime-config`: `push_disabled_instance` = "Live push is not deployed or is switched off on this instance", `plan` = "Your plan does not include live connections (or the connection cap is reached)", `scope_poll` = "This team requests poll-only". Hidden when requested equals effective (then it shows `Effective: Hybrid`) |
| Infra-off hint | When the reason is `push_disabled_instance` because deployment flag `features.push` is off, a non-blocking info banner: "Realtime push is not enabled on this deployment. Your setting (Hybrid) is saved and takes effect automatically once an instance admin deploys it; until then everyone polls every {{interval}} s." Instance admins also get a link to the console Realtime page (kill switch) and to the F27 deploy docs; other roles see no link. The Push channels, Test connection and cost hint for push are shown disabled with the same reason; the interval slider stays editable (it is the live behaviour) |
| Interval | slider **plus number input**, integers **1..60 s** (presets 1, 2, 5, 10; default 5). Shows **"Effective interval: N s"** and the limit that applied (`requested`, `instance floor`, `plan floor`, `server back-off`) e.g. "You asked for 1 s; served at 5 s (plan floor, Free)". Below **2 s** a warning: "Very frequent polling: about {{reqs}} requests per active user per hour; costs rise fast" |
| Push channels | switches `issue`, `inbox`, `thread` (hybrid only; `list` and `presence` appear in push mode) |
| Cost hint | live estimate from the cost model (F27 6.7a): requests per active user-hour (3600 / interval) and the per-200/10k user estimate for the chosen mode |
| Test connection | opens a probe connection with a single-use ticket, reports ok + latency, or "Blocked (will poll)"; always safe, no data |

Permissions: `workspace.settings.edit` (workspace) / `team.settings.collaboration.edit` (team); instance floor and kill switch only in the instance console (`instance.settings.manage`). Saved immediately (simple setting), audited, emits `realtime_policy.updated`; connected clients re-read the config within seconds (poll-only clients via `X-Realtime-Config-Version`).

## 3. API
`GET/POST /v1/teams`, `PATCH /v1/teams/{id}`, `GET/PATCH /v1/teams/{id}/settings` (returns value + source per key), `GET/POST /v1/teams/{id}/members`, plus sub-resources per tab.

## 4. Decisions (Nov 16)
Teams can be re-parented with an inheritance preview. SLA policy per team with optional override per issue type. Status: **reviewed**.

**Data access:** `ui/data-access.md`. This page differs: admin saves are online-only (not queued); the effective value and source come from the response.
