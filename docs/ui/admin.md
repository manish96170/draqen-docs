# UI: Admin / Settings area (draft v0.1)

Tier: P, after first release (default, owner may change); see `README-ui-set.md` section 1b.

Status: structure decided Nov 16; each sub-page gets its own doc later (`ui/admin-*.md`).

## 1. Shape
Inside the app: `Settings` in the sidebar bottom block opens a settings layout (left menu + content). Entries are filtered by permission and plan. Instance-level console (super admin) is separate (P2) and only for instance operators.

## 2. Menu groups
| Group | Pages |
|---|---|
| Workspace | General (name, slug, language, branding, theme), Terminology, Blueprints, Workspace security, Strict data rules, Realtime (after first release), Usage & limits |
| Teams | Team list; per team: General, Members, Workflow (statuses, transitions), Issue types, Estimates, Cycles, Triage, SLAs, Templates, Components, Customer visibility, Email channel |
| Members and access | Members, Invitations, Groups, Permissions, Customers and customer admins, Auth realms |
| Workflow and fields | Issue types, Statuses/Workflows, Fields (matrix), Role fields, Labels, Priorities names, Resolutions, Releases |
| Automation | Rules (form builder), Gates, Run history, Incoming webhooks, Loops (Phase 4) |
| Integrations | Git (GitLab/GitHub/Bitbucket), Slack, Teams, Email (in/out), Webhooks, API keys, Applications, MCP |
| Data | Import & export (Import wizard and Export tabs), Sync connectors, Retention, Audit log, Translation and glossary, Local data on devices (Archive: after first release, F30) |
| Notifications | Workspace defaults, per-user overrides, locked types |
| Billing | Billing: plan, seats, invoices (SaaS only); meters and limits are on Usage & limits |

Personal settings (Preferences, shortcuts, notifications, API keys of my own) are separate under the user menu.

**Settings shell grouping (added Nov 23, batch 26; proposal awaiting owner).** The menu is presented the way Linear groups it: Personal, Issues, Projects, Features, Integrations, Administration, Your teams (`ui/shell.md` 2.4 lists every entry and its page). The older groups above remain the page ownership map (which `ui/admin-*.md` specifies a page). New entries: **AI & agents** and **Loops** (Features; Loops was listed under Automation, Phase 4; spec in `features/F18-rules-engine.md` 9.6, units F18-30 to F18-36, after first release), **MCP connectors** (Integrations; F28-U48 to U50), **Google Sheets** (Integrations, after first release), **Custom emojis** (Features, after first release), **Pulse** (Features, after first release, a feed of project updates plus the notification digest, F17), **Project labels, templates, statuses, updates** and **Issue templates** (planned pages, `ui/planning.md` 4a, `ui/admin-teams.md` 1a), **Document templates** (`ui/knowledge-docs.md`), **Applications** (= OAuth applications) and **Usage & limits** (= Billing). **Admin Notifications** still has no spec.

## 3. Cross-cutting behaviour
- **Draft and publish** for Workflow, Fields, Roles, Rules (decided): admin edits a draft, sees a diff, validates (e.g. issues in a deleted status need a mapping), publishes; each publish is a version with restore and audit entry. Other settings save immediately.
- **Components and pattern (N14 b):** the settings page, `SettingRow`/`PrefRow`, `SourceBadge`, `DraftPublishBar`, `EntitlementLock` and `PermissionGate` are specified once in design-system 5.37; the `admin-*.md` specs describe fields and differences only.
- **Inheritance (X1):** every setting page shows effective value and source (workspace/team/user) with "override here" / "reset".
- **Impact preview:** before destructive changes show affected counts (issues, rules, fields).
- **Search** inside settings (`Mod+K` finds settings).
- Everything honours plan entitlements (locked items show an upgrade note, not hidden, for sales clarity; on internal plan nothing locked).

## 4. Page specs
One doc each: `admin-workspace`, `admin-teams`, `admin-access` (roles matrix, realms), `admin-workflow` (list + matrix), `admin-fields` (matrix), `admin-automation` (rule builder, gates), `admin-integrations`, `admin-data` (import, export, audit, glossary), `admin-sla`. **No spec yet:** `admin-notifications` (needed by `inbox.md`), billing and plan usage (F25), instance console. Page index of record: `13-ui-pages-inventory.md`.

**Data access:** `ui/data-access.md`. This page differs: admin saves are online-only (not queued); the effective value and source come from the response.
