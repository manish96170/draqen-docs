# UI: Admin / Settings area (draft v0.1)

Status: structure decided Nov 16; each sub-page gets its own doc later (`ui/admin-*.md`).

## 1. Shape
Inside the app: `Settings` in the sidebar bottom block opens a settings layout (left menu + content). Entries are filtered by permission and plan. Instance-level console (super admin) is separate (P2) and only for instance operators.

## 2. Menu groups
| Group | Pages |
|---|---|
| Workspace | General (name, slug, language, branding, theme), Terminology, Blueprints, Security policy, Plan and usage |
| Teams | Team list; per team: General, Members, Workflow (statuses, transitions), Issue types, Estimates, Cycles, Triage, SLA, Templates, Components, Customer visibility, Email channel |
| Members and access | Members, Invitations, Groups, Roles and permissions, Customers and customer admins, Auth realms |
| Workflow and fields | Issue types, Statuses/Workflows, Fields (matrix), Role fields, Labels, Priorities names, Resolutions, Versions |
| Automation | Rules (form builder), Gates, Run history, Incoming webhooks, Loops (Phase 4) |
| Integrations | Git (GitLab/GitHub/Bitbucket), Slack, Teams, Email (in/out), Webhooks, API keys, OAuth apps, MCP |
| Data | Import (wizard), Sync connectors, Export, Retention, Audit log, Translation and glossary |
| Notifications | Workspace defaults, per-user overrides, locked types |
| Billing | Plan, seats, entitlements (SaaS only) |
Personal settings (Preferences, shortcuts, notifications, API keys of my own) are separate under the user menu.

## 3. Cross-cutting behaviour
- **Draft and publish** for Workflow, Fields, Roles, Rules (decided): admin edits a draft, sees a diff, validates (e.g. issues in a deleted status need a mapping), publishes; each publish is a version with restore and audit entry. Other settings save immediately.
- **Components and pattern (N14 b):** the settings page, `SettingRow`/`PrefRow`, `SourceBadge`, `DraftPublishBar`, `EntitlementLock` and `PermissionGate` are specified once in design-system 5.37; the `admin-*.md` specs describe fields and differences only.
- **Inheritance (X1):** every setting page shows effective value and source (workspace/team/user) with "override here" / "reset".
- **Impact preview:** before destructive changes show affected counts (issues, rules, fields).
- **Search** inside settings (`Mod+K` finds settings).
- Everything honours plan entitlements (locked items show an upgrade note, not hidden, for sales clarity; on internal plan nothing locked).

## 4. Page specs
One doc each: `admin-workspace`, `admin-teams`, `admin-access` (roles matrix, realms), `admin-workflow` (list + matrix), `admin-fields` (matrix), `admin-automation` (rule builder, gates), `admin-integrations`, `admin-data` (import, export, audit, glossary), `admin-sla`. **No spec yet:** `admin-notifications` (needed by `inbox.md`), billing and plan usage (F25), instance console. Page index of record: `13-ui-pages-inventory.md`.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Team, Member, Group, Status, Workflow, IssueType, Label, Component, CustomFieldDef, FieldConfig, Setting, Branding, Terminology are synced metadata: after an admin change the delta refreshes them (config epochs), the admin page does not write them locally |
| On demand / RTK Query | admin lists and editors are server-driven RTK Query endpoints (`api` in `defineFeature`); drafts, publish and impact previews are server calls |
| Mutations | admin saves are online-only (not queued), with the effective value and source taken from the response |
| Server fallback | server only |
