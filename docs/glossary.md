# Glossary of review and decision codes

One page for the short codes used across the docs (round 3, T11). Codes are ids of a source document, not of a feature.

| Code | Meaning | Where |
|---|---|---|
| R1 to R24 | Rulings of the data-model reconciliation (for example R2 team issue types owned by 03, R3 priority levels, R4 no `settings` jsonb on teams, R11 event naming, R15 job names, R18 registry contributions, R21 user reference columns, R23 draft domains, R24 audit levels) | `data-model/99-reconciliation.md` |
| S1 | Issue security levels feature (not the spike) | `features/S1-issue-security-levels.md` |
| S1 to S16 (inside 99 or 02) | Reconciliation or spike items with that number (for example S9 actor vocabulary, S10 config drafts, S16 no `actor_kind`); read the file that cites it | `99-reconciliation.md`, `spikes/` |
| S4 | Neon and Lambda spike (database access modes, `SET LOCAL ROLE`, pooler checks) | `spikes/` |
| S8 | Issue list spike (predicate shape, indexes, counters) | `spikes/` |
| D-xxx-n | Decision n of an area (D-sd service desk, D-wfc workflow and field config, D-auto automation, D-evt events, D-F21-15 decision 15 of feature F21, D-perm permissions) | `features/DECISIONS-ANSWERED.md`, `data-model/98-decisions-register.md` |
| P-xx | Patch or review finding of one reviewer (P-B1 performance blocker 1) | `review/round3/` |
| W-Mn, W-Bn | Workflow reviewer finding, major or blocker | `review/round3/F06.md` |
| I-, D-, P-, S8- | Round 3 reviewer prefixes: identity, data, performance, spike | `review/round3/` |
| R2-xx | Round 2 API review item | `review/api-docs-round2/` |
| DEC-1 to DEC-5 | Round 3 triage A decisions (roles, lock order, retention, tiers and splits, DDL source of truth) | `review/round3/triage-a/` |
| F00 to F30 | Feature docs; `F06a` and `F06b` are the two halves of F06 | `features/` |
| U05, F06-12 | Work unit ids; `F06-12` is numeric and stable across the F06 split | `19-build-order.md` |
| AN-nn | "Apply now" item of an apply plan | `review/*/APPLY-PLAN.md` |
| INST, STD, PART-M, PART-D, RLS-STD, SYS-ONLY | Table shorthands of `data-model/06` section 0 | `data-model/06` |
| Tier | `launch`, `GA`, `later`: when a table or unit ships; every new behaviour is off by default | data-model files |

## Names: Linear first (batch 28, owner decision Nov 24 2026)

**Rule.** Wherever Linear has a name for a feature, the user-facing name is the Linear name: UI specs, navigation, page titles, docs prose, i18n string values and the page inventory (`13-ui-pages-inventory.md`). The Jira name stays only as an "also known as" alias in this glossary and in the importer documentation (F21 Jira mapping), because the importer must map Jira terms. Where Linear has no equivalent (gates, components, issue types, Epic, reporter, auth realms and the like) the existing Draqen name stays. **Internal identifiers do not change**: database tables and columns, atoms, event types, API fields and paths, route paths, flags, unit ids, component names. Only user-facing text and display names change. Jira equivalents come from product knowledge and are UNVERIFIED unless a Draqen doc says otherwise. Proposals marked (P) are naming picks made in batch 28 that the owner has not confirmed.

| Draqen UI name (Linear) | Jira alias (importer and glossary only) | Internal identifier (unchanged) | Notes |
|---|---|---|---|
| Security & access | Account security (2SV, API tokens, sessions); retired Draqen name "Account and security" | route `/preferences/account`, i18n `prefs.section.account`, F01 | Personal page. **Profile** is its first card and also its own side-nav entry (one page, two entries) |
| Profile | Profile and visibility | `prefs.account.profile.label` | Personal |
| Workspace security | Authentication policies, Atlassian Guard; retired "Security policy" | `/admin/security`, `workspaces.security_policy`, atoms `security_policy.*`, `GET /v1/workspace/security-policy` | Admin policy page (2FA, providers, SSO domains, sessions, IP list, API key and webhook policy) |
| Issue security levels | Issue security levels (the Jira name is the same); retired "Security levels" as a page name | `/admin/security-levels`, `security_levels`, atoms `security.level.*`, feature S1 | No Linear equivalent. Never a bare "Security" in a nav entry or title |
| Audit log | Audit log | `/admin/audit` | Unchanged |
| Permissions | Permission schemes, global permissions; retired "Roles and permissions" | `/admin/roles`, `roles`, `permission_atoms`, `role_assignments` | The matrix editor. Roles stay the object; the page is named Permissions (Linear). Groups keep their name |
| Applications | Manage apps, OAuth credentials; retired "OAuth apps" | `/admin/oauth-apps`, `oauth_apps`, `/v1/oauth-apps`, flag `f19.oauth`, atoms `oauth_app.*` | Prose may say "OAuth applications" for the technical object |
| Usage & limits | Billing usage, product limits; retired "Plan and usage", "Plan, usage and limits" | `/admin/workspace/plan`, `/plan`, `plan.usage.read`, `usage_counters`, `PlanUsagePage` | Meters, seats, limits. Shortcut `G Shift+P` |
| Billing | Atlassian billing; retired "Plan and billing" | `/admin/billing`, `/billing`, `billing.read` | Separate page (plan, invoices, payment) |
| Releases | Versions, fix versions, affects versions; retired "Versions" | tables `versions`, `releases`, `release_pipelines`; term key `version`; fields `affects_versions`, `fix_versions`; `/v1/releases` | One user-facing object: a Release has a scope, a state and optional notes (`ui/planning.md` 4, F11). Issue fields read "Affects release" and "Fix release". The `en` default of term `version` is "Release". es and fr seeds await native review |
| Cycles | Sprints | `cycles` | |
| Subscribers | Watchers | `issue_subscribers`, shortcut `Shift+W` | |
| Initiatives | Initiative level of Jira Plans (Advanced Roadmaps), above Epic. Not the Epic | `initiatives`, `initiative_relations` | ADR-015 (multiple parents since Dec 2 2026; a project may belong to several initiatives through `initiative_projects` since Dec 3 2026); GA, off by default |
| Projects | Closest to an Epic (cross-team deliverable with lead, dates, health, updates) | `projects` | ADR-015. Jira "project" (a container of issues) is a **Team** in Draqen |
| Epic (kept) | Epic | issue type, level 2 | Owner keeps the name: no Linear equivalent as an issue type |
| Customer requests | JSM customers and organisations; Jira Product Discovery insights; retired settings page name "Customers and organisations" | `/customers/requests`, `/admin/customers` | The settings page is "Customer requests (settings)" in lists where both appear |
| Asks | Linear Asks: intake of **internal** workplace and IT requests (Slack, email, web forms) that become issues in triage. The earlier comparison to JSM request channels (portal, email, widget, Slack) described the external customer channel and is not the Asks concept | `intake_sources`, `/portal/new`, F16, F20, F14, F09 | Settings entry **Asks** is a read-only overview of intake sources (`ui/admin-integrations.md` 6a) (P). Owner-approved boundary, Dec 4 2026: Asks (internal requests) and support tickets (external customers) are distinct; the object model of an internal request is Missing specification |
| Views | Filters, saved filters; retired capitalised "Saved views" | `saved_views`, `/views` | |
| SLAs | JSM SLAs (goals, calendars); retired page name "SLA policies" | `/admin/sla`, `sla_policies` | The object stays "SLA policy" in prose |
| Import & export | Import external system, backup manager; retired page name "Import wizard" | `/admin/import`, `/admin/export`, component `ImportWizard` | Import and Export are two tabs of one page; the Jira words appear only in the importer (F21) |
| Workspace | Jira settings, System, Products; retired titles "Workspace settings", "General and terminology" | `/admin/general`, aliases `/admin/workspace`, `/admin/terminology`, `/admin/regional` | |
| Code & reviews | None native (dev panel) | `/preferences/code-reviews`, F29 | Personal page; retired "Code and reviews" |
| AI & agents | Atlassian Intelligence, Rovo admin | `ai.*` atoms, `/admin/ai` | Retired "AI and agents" |
| Download apps | None | `features.downloadApp` | One entry in the Help menu (merges "Download desktop app" and "Install app"; native app is a non-goal, PWA install after first release) |
| Status | Atlassian status | `help.status_url` | A Help-menu link. The realtime and sync indicator is "Sync status" |
| Loops | Jira Automation plus Rovo agents | F18 Layer 2 | After first release |
| Pulse | no equivalent found | F17-U46, U47 | After first release |
| Documents | Confluence pages | `/docs`, F12 | |
| Members | People, user management | `/admin/members` | |
| Labels | Labels | `labels`, `/admin/labels` | |
| Templates | Description templates, issue templates | `issue_templates`, `project_templates`, `document_templates` | See Templates and Blueprints below |
| Blueprints | Jira project templates (configuration), company-managed project types | `blueprints`, `/admin/blueprints`, `blueprint.apply` | See below |

**Kept names (no Linear equivalent, Jira-derived or Draqen-own).** Components, Issue types, Workflows, Gates, Rules, Epic, Reporter (distinct from creator: the requester), Auth realms, Groups, Access tools, Terminology, Strict data rules, Knowledge base, Support queue, Macros, Canned responses, Sync connectors, Webhooks, API keys, MCP server, Instance console. A Linear name that exists only on the Linear side and is not planned stays out of the UI.

**The eight rows of `review/linear-settings-parity.md` that were "planned under another name"** now use one name each: Profile (row 2) and Security & access (row 5) = `/preferences/account` as above; Asks (row 23); Permissions (row 33); Applications (row 37); Usage & limits (row 39, Billing separate); Download desktop app and Download apps (rows 45, 52) merged into the one Help-menu entry **Download apps**; Status (row 51) = the Help-menu link, not the sync indicator.

### Templates and Blueprints (strict meaning)

- **Template** = prefilled content. Kinds: issue templates (`issue_templates`, bug templates per type), project templates (`project_templates`), document templates (`document_templates`), update templates, rule templates (`rule_templates`), email templates (branding), dashboard role templates. Applying a template copies content into one new object.
- **Blueprint** = a whole workspace or team configuration package (issue types, workflows, roles, fields, terminology, settings, rules, SLAs, dashboards, and the templates it ships), applied at setup or applied later with a merge preview, saved from an existing workspace or team, and exported or imported as a signed file (`ui/admin-workspace.md` 3, F03). Built-in: Software team, Support, Blank.
- Never call a configuration package a template; never call a content preset a blueprint. A blueprint may ship templates; a template never carries configuration. The applier part kind `team_template` (`F03`) is an internal identifier and means a team blueprint.
- Importer wording (F21): a Jira **project template** (the configuration a Jira project is created from) maps to a **Blueprint**; Jira issue-description templates map to issue **Templates**.

### Internal request, support ticket, triage responsibility, ITSM (ITSM boundary, Owner-approved Dec 4 2026, CAP-ITSM-1)

- **Internal request** (the Linear Asks equivalent): a workplace or IT request, handled through triage in the owner-approved parity scope. Who may raise one (workspace members only, or also people without an account) and how requesters are authenticated are Missing specification. Its object model (an issue in triage, a separate object, or an issue created from a form) is Missing specification.
- **Support ticket**: an external customer's request on the customer service desk (F14, F15, F16): customers, SLA, queue, email. Not the same concept as an internal request.
- **Triage responsibility**: the members who receive or are automatically assigned incoming triage items (F09 `triage.responsible_mode`, RULE-16). Rotation by an external on-call schedule is Missing specification.
- **ITSM**: no separate native ITSM product. Incident, problem and change management, CMDB, IT asset management, a full service catalogue and an enterprise on-call platform are an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026).

### Retired user-facing names (checked by `tools/naming-check.py`)

Account and security; Roles and permissions; OAuth apps; Plan and usage; Plan, usage and limits; Plan and billing; Security policy; Security levels (as a page or nav name); Customers and organisations; Labels, components, versions; Saved views; Import wizard (as a page name); Workspace settings (as a page name); General and terminology; SLA policies (as a page name); Code and reviews; AI and agents; Install app; Download desktop app (as a menu entry); Asks (intake); Releases (versions); Jira terms Sprint, Watchers, Fix version and Affects version outside the importer.

## Linear and Jira naming (added Nov 23, batch 26; superseded by the table above)

Kept for history. Jira equivalents come from product knowledge and are UNVERIFIED against Atlassian docs unless a Draqen doc says otherwise.

| Linear term | Closest Jira term | Draqen |
|---|---|---|
| Initiative | **Initiative level of Jira Plans (Advanced Roadmaps)**, the hierarchy level above Epic. **Not the Epic.** | Built in batch 27: tier GA, counted, off by default per workspace (owner decision Nov 24; ADR-015). **Amended Dec 2 2026 (owner-approved Dec 2 2026): an initiative may have several parents (sub-initiatives, up to five levels, `initiative_relations`); the batch 27 "flat, one level" wording is superseded** (ADR-015 section 13); **amended Dec 3 2026 (owner-approved Dec 3 2026): a project may belong to several initiatives (`initiative_projects`, the only storage; `projects` has no `initiative_id` column), never to an initiative and also one of its ancestors or descendants**; **initiative status** is the single choice Proposed, Planned, Active, Completed, Canceled (default Planned; owner-approved Dec 3 2026, W1B7-P8) with priority, labels and saved views in the first release, lead team and private initiatives after it (owner-approved Dec 3 2026, W1B7-O7); `ui/planning.md` 4a.1, 4a.4 |
| Attached issue label | An ordinary issue label attached to ONE initiative so that the issues carrying it roll into the initiative's progress (computed, nothing moved; adopted by the owner Dec 3 2026 (batch 39), after the first release; not in Linear: verified in its GraphQL schema Dec 3 2026). Not an initiative label | table `initiative_issue_labels` (`data-model/04` 5.18) | ADR-015 13.10 |
| Project | Closest to an Epic (cross-team deliverable with lead, dates, health, milestones, updates) | F10 Projects; Epic also exists as an issue type (level 2) |
| Release | Version (fix version) and release notes | One Release object since batch 28 (F11) |
| Asks | Linear Asks (internal requests; distinct from external support tickets, Owner-approved boundary Dec 4 2026); the JSM channel comparison applies to the external customer channel only | F16 + F20 + F14 intake (`ui/admin-integrations.md` 6a) |
| Loops | Jira Automation plus Rovo agents | F18 Layer 1 rules and Layer 2 Loops (after first release) |
| Pulse | no equivalent found | after first release, F17 |
| Applications | Manage apps, OAuth credentials | F19b, page "Applications" |
