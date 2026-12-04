# Linear settings parity analysis (Nov 23, 2026)

Scope: feature-name comparison of Linear's Settings sidebar, workspace menu and help menu against what Draqen plans (docs) and what the mock UI shows. Source of truth: three screenshots from the owner (Nov 23, 9:35 PM), transcribed in the request. No Linear workspace was opened and no company data was used. The mock UI repo (`draqen-mock-ui`) was read only.

**Evidence rule (updated Nov 24, batch 27).** "What it does" cells now carry the facts observed in Linear's settings on 2026-11-24 (`research/linear-settings-observed.md`: one workspace, one paid plan below Enterprise, read-only); UNVERIFIED stays only on Jira equivalents and on anything not observed. Original rule: "What it does" is marked **UNVERIFIED** unless the behaviour is confirmed in `docs/07-linear-deep-dive.md`, `docs/06-competitor-analysis.md`, `docs/09-automation-rules-and-loops.md` or `docs/research/`. Those sources are thin: `docs/07` is a 26-line summary and `docs/research/` holds only `plane-lab.md`. Jira equivalents are from general product knowledge and are also UNVERIFIED unless a Draqen doc states them.

**Status values.**
- `planned`: a feature doc, a UI spec section and a route in `docs/13-ui-pages-inventory.md` exist.
- `other name`: planned, but under a different (often Jira-derived) name.
- `partly`: some of it is planned (catalog row, data model, atom, spec line) but a feature doc, UI spec, route or one sub-part is missing.
- `NOT planned`: nothing found after searching `features/*.md`, `ui/*.md`, `13-ui-pages-inventory.md`, `02-feature-catalog.md`, `adr/`, `data-model/`, `catalogs/` and the settings registry (`data-model/03`).

## 1. Headline finding: why the owner cannot see these settings in the mock

The default mock persona is `admin` on the `Enterprise` plan (`src/store/settingsSlice.js`), so nothing is hidden by permission or plan. The cause is navigation, not missing pages:

1. **No settings entry point.** `Sidebar.jsx` has a workspace name label (no menu) and a bottom "Customize" button. `TopBar.jsx` has back/forward, breadcrumbs, search, a help icon (opens the shortcut dialog only), a bell and a mode toggle. There is no workspace menu, no user menu and no help menu. The only ways to reach `/admin/*` and `/preferences/*` are the command menu ("Go to ...", built from the page inventory) or typing the URL.
2. **No single Settings sidebar.** Only `area === 'Admin'` pages are wrapped by `SettingsShell` (`src/shell/routes.jsx`). Its left menu has the groups workspace, teams, access, workflow, automation, integrations, data and security. The five `/preferences/*` pages are not wrapped, so Personal settings have no side nav. Linear shows Personal, Issues, Projects, Features, Integrations, Administration and Your teams in one sidebar.
3. **No "Your teams" group** in the settings nav. Team settings open as an in-page view of `/admin/teams`; the planned route `/admin/team/:team` is only an alias that redirects to the list (`pages/aliases.js`).
4. **Docs do plan the entry points**: `ui/shell.md` (bottom of sidebar: Settings, help/shortcuts `Mod+/`, user menu with profile, preferences, theme, language, sign out via host), `ui/shell.md` (top: workspace switcher when the user has several workspaces) and `features/F26-ui-shell-sync-engine.md` (`UserMenu`, `navigation.items`, `workspaceSwitcher` host flag). The mock simply did not build them.

## 2. Parity table

Mock column: route in `draqen-mock-ui/src/pages` (inventory `src/pages/inventory.js`), or `missing`. "Doc" paths are under `docs/`.

### 2.1 Settings sidebar: Personal

| # | Linear item | What it does | Jira equivalent | Draqen status | Mock UI | Gap and recommendation | Resolution (batch 26) |
|---|---|---|---|---|---|---|---|
|  1 | Preferences | Personal app preferences (theme, language, defaults). Observed Nov 24: default home view, display names, first weekday, emoticon conversion, submit key; theme, fonts, sidebar layout (all personal). | Personal settings / Profile and visibility | planned: F26-U22, `ui/preferences.md`, `/preferences`, `/preferences/shortcuts` | `/preferences`, `/preferences/shortcuts` built | None for content. Mock gap: no side nav for Personal pages (see 1.2). Add to the mock only. | resolved: side nav Personal (`ui/shell.md` 2.4), mock; **batch 27:** resolved: observed; side nav Personal |
|  2 | Profile | Name, avatar, username. Observed Nov 24: picture, email, name, title, username; self-service Leave workspace. | Atlassian account Profile and visibility | planned, name aligned in batch 28 (was: other name): `ui/preferences.md` "Account and security" section Profile (name, avatar, role titles, managed by host or realm) | Card "Profile" on `/preferences/account`, read-only "managed by host" | Docs only: state that Linear "Profile" = a section of Account and security, and show it as an anchor entry in the settings nav. No new unit. | resolved: mapping in `ui/preferences.md`; nav entry "Profile, security and access"; **batch 27:** resolved: observed; add Leave workspace to Account (self-service, last-owner guard) in `ui/preferences.md` |
|  3 | Notifications | Delivery channels per notification type. Observed Nov 24: channels Desktop, Mobile, Email, Slack; priority inbox split with 11 priority types; vendor-update mails. | Personal Email notifications; admin notification schemes | planned: F17, `ui/preferences.md`, `/preferences/notifications` | `/preferences/notifications` built | None. (Admin Notifications page has no spec and no mock, see section 5.) | resolved: in the side nav; **batch 27:** resolved: observed; Admin Notifications spec `ui/admin-notifications.md` |
|  4 | Code & reviews | Personal code-review settings (diff theme, accounts). Observed Nov 24: personal review toggles, auto-convert drafts, default merge strategy, review notification toggles, coding-tool and branch-copy behaviour. | None native (Bitbucket / dev panel) | planned: F29, `ui/reviews.md` section 9, `/preferences/code-reviews` | `/preferences/code-reviews` built | None. | resolved: in the side nav; **batch 27:** resolved: observed (matches `ui/reviews.md` 9) |
|  5 | Security & access | Personal security: likely sessions, tokens. Observed Nov 24: device sessions with revoke all, passkeys, personal API keys with permission and team scope, commit signing key, authorised apps. | Atlassian account Security (2SV, API tokens, sessions) | planned, name aligned in batch 28 (was: other name): "Account and security" (`ui/preferences.md`, F01): sessions list/revoke, 2FA status, personal API keys. Passkeys deferred (F01 D-F01-9) | `/preferences/account` built (sessions, 2FA chip, key mint) | Docs only: `13-ui-pages-inventory.md` lists "Sessions/devices" as "no mock" but the mock has it (stale row). Passkeys: defer (owner F01, TOTP + recovery now). | resolved: mapping in `ui/preferences.md`; stale row removed from `13`; **batch 27:** resolved: observed; passkeys stay deferred (F01 D-F01-9), per-key team scope noted for F19 |
|  6 | Connected accounts | Link personal Slack and Git accounts. Observed Nov 24: Slack, Calendar, notes tool, git host. | Connected apps / linked accounts | planned: F20 `ConnectedAccountsSection`, F01 D-F01-11, `ui/preferences.md`, `ui/reviews.md` | Only a "Connected accounts" card inside `/preferences/code-reviews` (Git providers); no Slack row, no own entry | Mock only: add Slack/Teams rows and a Personal nav entry. No doc change. | docs resolved (mapping, nav entry); open in mock: Slack and Teams rows not added; **batch 27:** resolved: Slack and Teams rows specified (`ui/preferences.md`, F20-U38) |
|  7 | Agent personalization | Probably personal instructions for the AI agent. Observed Nov 24: free-text guidance, suggested actions, personal skills, personal MCP connectors. | Rovo personal settings (UNVERIFIED) | NOT planned (no personal AI preference anywhere in `ui/preferences.md`, F26 or `catalogs`) | missing | Defer with the AI feature (row 15). When the AI feature doc exists, add one row to `ui/preferences.md` ("AI") gated by entitlement `ai`, default off. ~1 S unit. | proposal awaiting owner: after first release, F26-U55; **batch 27:** resolved: observed; after first release with the AI feature (F26-U55) |

### 2.2 Settings sidebar: Issues

| # | Linear item | What it does | Jira equivalent | Draqen status | Mock UI | Gap and recommendation | Resolution (batch 26) |
|---|---|---|---|---|---|---|---|
|  8 | Labels (issues) | Workspace and team issue labels. Observed Nov 24: grouped labels (New group, New label), used-in count, workspace set shared by all teams plus team labels. | Labels (free text) plus Components | planned: F04, `ui/admin-workspace.md`, `/admin/labels` | `/admin/labels` built (tabs: label, component, version) | None. | resolved: in the side nav; **batch 27:** resolved: observed; label groups are a delta (section 8) |
|  9 | Templates (issues) | Issue templates per team/workspace. Observed Nov 24: workspace and team scope; three kinds (issue, project, document); form-style issue templates; default per audience. | Description/issue templates (Premium, UNVERIFIED); Draqen also has bug templates per type (catalog B25) | partly: table `issue_templates` (tier GA), F04-U24 `TemplatePicker`, `Alt+C`, team "Defaults" tab (`ui/admin-teams.md`), `ui/admin.md` team Templates tab. No workspace-level manage page, no route in `13` | Create-dialog template picker only; team tabs are General, Members, Workflow, Cycles, Triage, Estimates, Service desk, Defaults, Git, Reviews, Collaboration, Realtime (no Templates manager) | Docs: add an inventory row "Templates (workspace and team)" under F04/`ui/admin-teams.md`. Mock: add a Templates tab. Effect ~2 units (M UI + S API glue), GA tier, not in first release. | docs resolved (`ui/admin-teams.md` 1a); mock placeholder; units not yet in a feature table; **batch 27:** resolved: manager spec `ui/admin-workspace.md` 3b, F04-U43; form templates not planned (delta) |
|  10 | SLAs | SLA policies per team. Observed Nov 24: workspace-wide Enable SLAs plus automation rules adding or removing an SLA by filter. | JSM SLAs (goals, calendars) | planned: F15, `ui/admin-sla.md`, `/admin/sla`, `/admin/calendars`, `/admin/escalations` | `/admin/sla` built (calendars and pause as tabs) | None. | resolved: in the side nav; **batch 27:** resolved: observed; SLA assignment by rule is a delta check for F15 (section 8) |

### 2.3 Settings sidebar: Projects

| # | Linear item | What it does | Jira equivalent | Draqen status | Mock UI | Gap and recommendation | Resolution (batch 26) |
|---|---|---|---|---|---|---|---|
|  11 | Labels (projects) | Project labels, separate from issue labels. Concept confirmed in `07` ("labels") Observed Nov 24: project labels with groups, plus team project labels. | No equivalent (Epic labels are issue labels) | partly: table `project_labels`, F10 RULE-34, atom `project.label.manage`; no admin page, no UI spec section | missing (`/admin/labels` has issue label, component, version tabs only) | Docs: add a "Project labels" tab to `ui/admin-workspace.md` and `13`. Mock: add the tab. ~1 S unit (F10-U12 covers the API). | docs resolved (`ui/admin-workspace.md` 1a); mock placeholder; **batch 27:** resolved: spec `ui/admin-workspace.md` 3d, U-F10-41 |
|  12 | Templates (projects) | Project templates. Confirmed in `07` Observed Nov 24: workspace project templates plus team templates. | Project templates (different meaning: creates a Jira project of a type) | partly: table `project_templates`, `ui/planning.md` Templates, blueprint presets "Feature project", "Bug bash", reminder rule off by default; no manage page or route | missing | Docs: add "Project templates" manager to `ui/planning.md` and `13`. Mock: add a tab next to project labels. ~1 M unit. | docs resolved (`ui/planning.md` 4a); mock placeholder; **batch 27:** resolved: spec 3f, U-F10-13, U-F10-26 |
|  13 | Statuses (projects) | Customisable project status set. Observed Nov 24: five fixed categories (Backlog, Planned, In Progress, Completed, Canceled) with custom statuses in each; import-managed status; teams inherit or override. | None (Jira Plans derives epic status from the workflow) | partly: fixed 6 statuses (`backlog planned started paused completed canceled`, `data-model/04` decision 1), names via terminology (F10 RULE-60); no admin page | `PROJECT_STATUSES` constant (`store/planning.js`), no settings page | Docs only: record an explicit decision "project statuses are fixed, rename via terminology" in `ui/planning.md` so the gap is closed on paper. Revisit only if the owner asks for custom project statuses. | resolved on paper: fixed set (`ui/planning.md` 4a); **batch 27:** resolved: category-based statuses built (`data-model/04` 5.12, U-F10-34, U-F10-35, U-F10-41); team override later |
|  14 | Updates (projects) | Project update posts, health, reminders. Confirmed in `07` Observed Nov 24: update schedule with lead reminders, Slack channel for all updates (non-private teams only). | None native (Atlassian Home project updates, UNVERIFIED) | planned: F10 (`project_updates`, cadence setting `projects.update_reminder_cadence_days`, reminder rule off by default), `ui/planning.md` | `/project/:id` Overview "Latest update" and per-project reminder switch (SettingsTab); no workspace default | Docs only: add the workspace default cadence to `ui/admin-workspace.md` (setting key already exists). | resolved (`ui/admin-workspace.md` 1a); mock placeholder; **batch 27:** resolved: settings `planning.project_update_schedule`, `planning.updates_slack_route_id`, spec 3e |

### 2.4 Settings sidebar: Features

| # | Linear item | What it does | Jira equivalent | Draqen status | Mock UI | Gap and recommendation | Resolution (batch 26) |
|---|---|---|---|---|---|---|---|
|  15 | AI & agents | Enable AI features, agent, triage intelligence, providers. Linear Agent, Triage Intelligence and agent platform listed in `07`; settings Observed Nov 24: credit balance, agent, Code and Triage Intelligence, Slack agent, installed agents, summaries. | Atlassian Intelligence / Rovo admin (UNVERIFIED) | partly: catalog K1-K4, N1; `04-phases.md` Phase 4; atoms `ai.use`, `ai.triage.suggest`, `ai.reply.draft`, `ai.duplicate.detect`, `ai.provider.manage`, `ai.usage.read`, `agent.assign`; entitlements `ai`, `ai_agents`, `ai_byo_key`; setting `ai.duplicate_detection`. **No feature doc, no UI spec, no route** | missing (only per-repo AI consent in `/admin/reviews`) | Docs: write a feature doc (suggest `F31-ai-and-agents`) and a `/admin/ai` inventory row (provider, token budget, usage, consent). Mock: optional locked stub using `EntitlementLock`. Build after first release; est. 25-35 units. | proposal awaiting owner: F18 9.6, units F18-30 to F18-32 after first release; mock placeholder; **batch 27:** proposal awaiting owner: unchanged (F18 9.6, after first release) |
|  16 | Linear Code | Code intelligence and cloud coding agent (named in `07`; settings Observed Nov 24: enable toggle, agent and model choice, signed commits, sandbox region, environments, trusted sources.) | None native (Bitbucket, Rovo Dev; UNVERIFIED) | partly: F29 covers code reviews, repo code access, AI guided review (`reviews_ai`); cloud coding agent not planned (catalog N1 agents P3) | `/admin/reviews`, `/reviews`, `/review/:id` built | Non-goal for a cloud coding agent in the near term. Docs: one line in F29 and the AI feature doc stating the boundary (reviews yes, coding agent no). | resolved: boundary in F29 1.4 and F18 9.6; **batch 27:** proposal awaiting owner: non-goal for the cloud coding agent, unchanged |
|  17 | Loops | Agent-driven automations on schedule or events, with run history, versions, templates, AI credits. Confirmed in `09` Observed Nov 24: enable toggle, allowed repos, trusted trigger sources with webhook triggers, spend tracking, team loops. | Jira Automation rules (deterministic) plus Rovo agents | partly: `09-automation-rules-and-loops.md` Layer 2 (Phase 4), catalog C11-C14, atoms `loop.*`, entitlement `loops`, `ui/admin.md` lists "Loops (Phase 4)". **No feature doc, no UI spec, no route** | missing (`/admin/rules` has rules, gates, run history, templates, no Loops tab) | Docs: feature doc (next to F18), inventory row `/admin/loops`. Mock: disabled "Loops" tab with plan lock. Est. 15-20 units (F18 has 29). Off by default by design. | proposal awaiting owner: F18 9.6, units F18-33 to F18-36 after first release; mock placeholder; **batch 27:** proposal awaiting owner: F18 9.6 covers; trusted-source allowlist and per-loop spend limit checked in section 8 |
|  18 | Initiatives | Group projects (parent and sub-initiatives). Confirmed in `07` Observed Nov 24: Enable Initiatives, visible to non-guests, schedule, Slack channel, labels; sub-initiatives Enterprise-only (Dec 2 2026: owner decided Draqen builds them, with multiple parents, ADR-015 section 13). | See section 3: **Jira Plans (Advanced Roadmaps) Initiative level above Epic**, not Epic itself | partly (deferred): catalog E5 says P2, `04-phases.md` and `ui/planning.md` decision 1 say P3 / out of launch; F10, F11, F23 list it out of scope; `data-model/04` decision 2 "no table" | missing | Docs: reconcile E5 (P2) with Phase P3; record the modelling choice (separate `initiatives` table grouping projects vs a hierarchy level above epic). Not a first-release item. Est. 8-12 units after launch. | resolved: mapping in `glossary.md`, `ui/planning.md` 4a, `07`, catalog E5; modelling choice stays open; **batch 27:** resolved: built flat, GA, counted (owner decision Nov 24) |
|  19 | Documents | Project and team docs with comments. Confirmed in `07` Observed Nov 24: document templates only at workspace level; team templates separate. | Confluence pages | planned: F12, `ui/knowledge-docs.md`, `/docs` | `/docs` built | Docs only: document template management ("Manage templates", F12) has no admin route. Add a line to `13`. | resolved: line in `ui/knowledge-docs.md`; mock placeholder; **batch 27:** resolved: observed |
|  20 | Customer requests | Customer needs linked to issues, CRM integrations (Zendesk, Intercom, Salesforce, Gong, Front per `07`) Observed Nov 24: enable, default team, statuses and tiers, revenue display, data-source sync, excluded domains. | JSM customers and organisations; Jira Product Discovery insights (UNVERIFIED) | planned: F14, `ui/customers-support.md`, `/customers`, `/customers/requests`, `/admin/customers`; CRM connect in F14 | all three built | None. Linear's third-party desk integrations are a non-goal: Draqen has its own desk (F16). | resolved: in the side nav; **batch 27:** resolved: observed; compare with F14 in section 8 |
|  21 | Releases | Releases with notes and pipelines. Confirmed in `07` Observed Nov 24: release pipelines, continuous or scheduled (stages, target dates, freezes). | Versions / Releases (fix versions, release notes) | planned: F11 (versions plus release publication artefact, `releases.max_pipelines`), `ui/planning.md` 5, `/releases`, versions tab in `/admin/labels` | `/releases` built | None. Naming note: Draqen splits Jira "Version" (scope) from Linear "Release" (publication). | resolved: mock placeholder (settings entry); **batch 27:** proposal awaiting owner: table `release_pipelines`, F11-32, F11-33 (after) |
|  22 | Pulse | Activity feed or digest. Listed in `07` only; behaviour Observed Nov 24: enable Pulse, feed of updates, summary digest with workspace default and personal override. | None; closest is Atlassian Home updates, Jira "Your work" (UNVERIFIED) | partly: catalog M2 (P3) only; notification digests exist in F17 (`notification_digests`) | missing | Defer. Docs: add one line to F17 or F10 defining Pulse as "feed of project/initiative updates plus digest". Est. 4-6 units, P3. | proposal awaiting owner: defined in F17, after first release; mock placeholder; **batch 27:** proposal awaiting owner: F17-U46, F17-U47 (after) |
|  23 | Asks | Intake from Slack, email, web forms. Confirmed in `07` Observed Nov 24: Slack forms and email addresses, each tied to a team and template; may need Enterprise. | JSM request channels: portal, email, widget, Slack/Teams intake | planned, name aligned in batch 28 (was: other name): catalog G6 "Asks"; delivered by service-desk intake: F16 email-to-ticket, F14/F16 portal (`/portal/new`), F20 Slack/Teams (`intake_sources kind='slack'`, create issue from message, channel routing). Anonymous web forms deferred (`04-phases.md`) | `/portal/new` and `/admin/integrations` (chat, email tabs); no unified intake page | Docs only: add a mapping table "Asks = F16 + F20 + F14 portal" to `ui/admin-integrations.md` so the catalog row is traceable. Anonymous web forms stay deferred. | resolved: mapping in `ui/admin-integrations.md` 6a; mock placeholder; **batch 27:** resolved: confirmed as covered by intake (F16, F20); no new unit |
|  24 | Emojis | Workspace custom emoji. Observed Nov 24: upload custom emoji. | Confluence custom emoji (Jira has none) | NOT planned (reactions store unicode or `:shortcode:`, F05 RULE-18, `reactions.emoji`; only a preference "emoji conversion") | missing | Defer or non-goal. If wanted: table `custom_emojis`, picker, import mapping (F21). Est. 3-4 units, behind a flag default off. | proposal awaiting owner: F05-U33 to U35 after first release; **batch 27:** resolved: observed; F05-U33 to U35 (after) |

### 2.5 Settings sidebar: Integrations

| # | Linear item | What it does | Jira equivalent | Draqen status | Mock UI | Gap and recommendation | Resolution (batch 26) |
|---|---|---|---|---|---|---|---|
|  25 | All integrations | Directory of integrations. Observed Nov 24: directory with Essentials, Agents, AI clients, Engineering groups. | Apps / Marketplace | planned: F20, `ui/admin-integrations.md`, `/admin/integrations` (overview, git, chat, email, crm tabs); apps framework J6 is P3 | `/admin/integrations` built | Marketplace-style directory is a non-goal; the overview tab is enough. | resolved: in the side nav; **batch 27:** resolved: observed |
|  26 | GitHub | Link PRs, sync status. Observed Nov 24: org connection, review guides, auto-link on merge, commit keywords, two-way issue sync, branch format. | GitHub for Jira, dev panel | planned: F20, F29 | Git tab in `/admin/integrations`, `/admin/reviews` | None. | resolved: in the side nav; **batch 27:** resolved: observed (F20, F29) |
|  27 | GitLab | Same for GitLab. Observed Nov 24: token connection with rotation, branch format, linkbacks. | GitLab for Jira | planned: F20, F29 | Git tab, `/admin/reviews` | None. | resolved: in the side nav; **batch 27:** resolved: observed |
|  28 | Slack | Notifications, create from message, unfurl. Observed Nov 24: linkbacks, unfurls, issue templates in Slack, project channels, agent in Slack. | Jira Cloud for Slack, JSM ChatOps | planned: F20 (`ui/admin-integrations.md` section 3) | "Slack and Teams" tab | None. | resolved: in the side nav; **batch 27:** resolved: observed; project channels auto-create is a delta (section 8) |
|  29 | Google Sheets | Probably sync or export issues to a sheet. Observed Nov 24: syncs issues, projects and initiatives to a sheet. | Jira Cloud for Sheets (Atlassian app) | NOT planned as an integration. Partial cover: view export CSV/JSON/XLSX (`ui/admin-data.md`), read-only BI credentials (F23) | missing | Non-goal for first release. Offer export plus BI access instead. If asked later: scheduled sheet sync (OAuth to Google), est. 3-5 units, off by default. | proposal awaiting owner: F21-U41 to U43 after first release; **batch 27:** resolved: observed; F21-U41 to U43 (after) should add initiatives |

### 2.6 Settings sidebar: Administration

| # | Linear item | What it does | Jira equivalent | Draqen status | Mock UI | Gap and recommendation | Resolution (batch 26) |
|---|---|---|---|---|---|---|---|
|  30 | Workspace | Name, URL, logo, regional, security basics. Observed Nov 24: logo, name, URL, fiscal year start, data region fixed at creation, danger zone. | Jira settings, System, Products | planned: F03, `ui/admin-workspace.md`, `/admin/general` (aliases `/admin/workspace`, `/admin/terminology`, `/admin/regional`), `/admin/branding` | `/admin/general`, `/admin/branding` built | None. | resolved: in the side nav; **batch 27:** resolved: observed; fiscal year start is a delta (section 8) |
|  31 | Teams | Team list and per-team settings. Observed Nov 24: table of teams (name, key, visibility, members, issues) with CSV export. | Projects list, project settings | planned: F03, `ui/admin-teams.md`, `/admin/teams`, `/admin/team/:team` | `/admin/teams` built; per-team route is an alias | See row 40. | resolved: in the side nav; **batch 27:** resolved: observed |
|  32 | Members | Invite, roles, suspend. Observed Nov 24: list, invite, roles Admin, Member, Guest, last seen, CSV export. | People / user management | planned: F02, `ui/admin-access.md`, `/admin/members` | built with InviteDialog and bulk CSV | None. | resolved: in the side nav; **batch 27:** resolved: observed |
|  33 | Permissions | Who may invite, create teams, manage templates. `07` lists "security settings (who can manage loops/templates)" Observed Nov 24: three blocks of All members or Only admins rows; team permission defaults Enterprise-gated; admins are team owners. | Permission schemes, global permissions | planned (named "Roles and permissions"): F02, ADR-008, `/admin/roles`, `/admin/groups`, `/admin/access-tools` | built | None. | resolved: in the side nav; **batch 27:** resolved: observed; team defaults F03-36 (after) |
|  34 | Security | Login methods, SAML, SCIM, approvals. Confirmed in `07` Observed Nov 24: invite links, approved domains, auth methods, SAML and SCIM Enterprise, file type restriction, HIPAA mode Enterprise. | Atlassian Guard / authentication policies | planned: F01, F22, `/admin/security`, `/admin/auth`, `/admin/security-levels`, `/admin/audit`, `/admin/retention` | built | None. SCIM is listed in F01/F02 as another feature; confirm an owner before build (not a settings-page gap). | resolved: in the side nav; **batch 27:** resolved: observed |
|  35 | MCP connectors | Connect the agent to external MCP servers (use in Loops per `09`: "Tools = Draqen API plus MCP connectors") Observed Nov 24: enable connectors, allowlist, directory, connections list. | Rovo / Atlassian MCP connections (UNVERIFIED) | partly: only a mention in `09`. Draqen's planned MCP is the **server** (F28, `/admin/mcp`, inbound); the **outbound connector** list is not specified anywhere | `/admin/mcp` (server only) | Real doc gap. Add an "MCP connectors" section to the Loops/AI feature doc: allow-listed outbound servers, per-loop tool scope, secrets in vault. Est. 3-5 units inside the Loops estimate. Off by default. | proposal awaiting owner: F28 9.5, units F28-U48 to U50 after first release; **batch 27:** proposal awaiting owner: unchanged (F28 9.5, after first release) |
|  36 | API | API keys, webhooks, OAuth. Confirmed in `07` Observed Nov 24: OAuth apps, webhooks, API key creation permission, issued keys list. | API tokens, webhooks, OAuth 2.0 apps | planned: F19, F28, `/admin/api-keys`, `/admin/webhooks`, `/admin/api-usage` | all three built | None. | resolved: in the side nav; **batch 27:** resolved: observed |
|  37 | Applications | Installed and approved third-party apps (`07`: "third-party app approvals", OAuth) Observed Nov 24: authorised third-party applications with member counts and revoke. | Manage apps / OAuth credentials | planned, name aligned in batch 28 (was: other name): "OAuth apps" (F19b, flag `f19.oauth` off, P2), `ui/admin-integrations.md` section 6 incl. approvals | `/admin/oauth-apps` built | Docs only: rename or alias the inventory label "OAuth apps" to "Applications" in the settings nav. | resolved: nav label "Applications"; **batch 27:** resolved: observed |
|  38 | Billing | Plan, seats, invoices. Observed Nov 24: plan, seats, renewal, Manage, Enterprise comparison. | Atlassian billing | planned: F25, `/admin/billing` (aliases `/billing`, `/plan`); `13` says "no ui spec" (tier T) | `/admin/billing` built | Docs: a UI spec for billing is still missing (known, tier T). | resolved in nav; the billing UI spec is still missing (tier T); **batch 27:** resolved: spec `ui/admin-billing.md` |
|  39 | Usage & limits | Plan usage and AI credits (`07`: "usage and limits page", AI credits) Observed Nov 24: usage explorer by team, feature, user; credits; spend limits at workspace, user and Loop level. | Billing usage / product limits | planned, name aligned in batch 28 (was: other name): usage meters on `/admin/billing` (F25 `usage_counters`), `/admin/api-usage`, `G Shift+P` "Plan and usage"; AI usage `ai.usage.read` and per-loop budget C14 come with Phase 4 | `/admin/billing` meters, `/admin/api-usage` | Docs only: name the page "Plan, usage and limits" in the nav. AI usage panel arrives with the AI feature doc. | resolved: label "Plan, usage and limits"; **batch 27:** resolved: label and spec in `ui/admin-billing.md`; explorer and spend limits later |
|  40 | Import & export | Importers and workspace export. Confirmed in `07` Observed Nov 24: import assistant (Asana, Shortcut, GitHub, Jira, Linear), CLI importer, CSV export with private teams selector. | Import external system, backup manager | planned: F21, `/admin/import`, `/admin/export`, `/admin/sync` | built | None. | resolved: in the side nav; **batch 27:** resolved: observed (F21) |

### 2.7 Settings sidebar: Your teams

| # | Linear item | What it does | Jira equivalent | Draqen status | Mock UI | Gap and recommendation | Resolution (batch 26) |
|---|---|---|---|---|---|---|---|
|  41 | (team list) | One settings entry per team. Observed Nov 24: per-team settings listed under the teams group. | Project settings per project | planned: `ui/admin-teams.md` per-team tabs, route `/admin/team/:team`, F03 | Teams list plus in-page team settings (12 tabs); settings nav has no per-team entries; route is an alias | Mock only: add a "Your teams" group to `SettingsShell` linking to real `/admin/team/:team` routes. No doc change. | resolved: group Your teams, `/admin/team/:team` opens the team settings; **batch 27:** resolved: group Your teams |
|  42 | Create a team | Create team (name, key, parent, privacy). Observed Nov 24: create team (name, key, parent, privacy). | Create project | planned: F03, `ui/admin-teams.md` ("create, archive, reorder, private/sub-teams") | "New team" button exists on `/admin/teams` with no dialog | Mock only: add the create dialog (key, blueprint, private, parent). | docs resolved (`ui/admin-teams.md` 1a); open in mock: no create dialog; **batch 27:** resolved: dialog spec `ui/admin-teams.md` 1b |

### 2.8 Workspace menu (top-left)

| # | Linear item | What it does | Jira equivalent | Draqen status | Mock UI | Gap and recommendation | Resolution (batch 26) |
|---|---|---|---|---|---|---|---|
|  43 | Settings (`G` then `S`) | Opens settings. Observed Nov 24: Settings entry with G then S. | Cog menu, Settings | partly: entry planned (`ui/shell.md` bottom, F26 nav); **no `G S` binding in `08-keyboard-shortcuts.md`** (the key pair is free) | missing (no menu entry, no binding in `keymap/shortcuts.js`) | Docs: add `G S` (Settings) to `08` and `shortcuts.json`. Mock: workspace menu plus binding. ~1 S unit (F26-U07/U21). In first-release slice (shell). | resolved: `G S` in `08`, F26-U54, mock; **batch 27:** resolved: observed |
|  44 | Invite and manage members | Shortcut to member invite. Observed Nov 24: Invite and manage members entry. | Invite people / People | planned: F02, `/admin/members` | page built, menu entry missing | Mock only: add the menu entry. | resolved: workspace menu, mock; **batch 27:** resolved: observed |
|  45 | Download desktop app | Link to native desktop app. Observed Nov 24: Download desktop app entry. | None (web; mobile apps) | planned, name aligned in batch 28 (was: other name): install as PWA, **after first release**, standalone mode only (`ui/responsive-pwa.md`); fullscreen `G F` replaces the desktop window (`ui/shell.md`). No native app | missing | Non-goal for a native app (Draqen embeds in a host). Add menu item "Install app" only in standalone PWA mode after first release. | proposal awaiting owner: hidden by default (host flag), native app non-goal; **batch 27:** proposal awaiting owner: unchanged |
|  46 | Switch workspace (`O` then `W`) | Switch between workspaces. Observed Nov 24: Switch workspace with O then W. | Switch site (Atlassian) | partly: workspace switcher planned (`ui/shell.md`, F26 other-workspaces list, host flag `workspaceSwitcher`); **no `O W` binding** (`O` chords: `O I`, `O L/U/T/F`, `O R`) | missing (sidebar shows workspace name only) | Docs: add `O W` to `08`. Mock: switcher in the workspace menu, shown only with 2+ workspaces. ~1 S unit. | resolved: `O W` in `08`, F26-U54, mock (needs 2+ workspaces); **batch 27:** resolved: observed |
|  47 | Log out (`Opt+Shift+Q`) | Sign out. Observed Nov 24: Log out with Option+Shift+Q. | Log out | planned: F26 `UserMenu` "sign out (host event)", command-menu sign-out, D-F26-5 (pending mutations at sign-out) | missing (no user menu) | Mock: add user menu with simulated host sign-out. **Do not copy `Opt+Shift+Q`**: the keymap rule forbids Alt+Shift+letter (`keymap.test.js`, `08`). Give it a command-menu entry only. | resolved: no key; menus and command menu entry; **batch 27:** resolved: observed; no key in Draqen (Alt+Shift forbidden) |

### 2.9 Help menu

| # | Linear item | What it does | Jira equivalent | Draqen status | Mock UI | Gap and recommendation | Resolution (batch 26) |
|---|---|---|---|---|---|---|---|
|  48 | Docs | Link to product docs. Observed Nov 24: Docs link. | Help, Documentation | partly: developer docs site (F28 `DocsURL`), customer KB (F13); no help-links setting, no Help menu in `ui/shell.md` (only "help/shortcuts") | help icon opens shortcut dialog only | Docs: add settings `help.docs_url` and `help.contact_url` (workspace or host-provided via the embed `features` object). Mock: Help menu. ~1 S unit. | proposal awaiting owner: `help.docs_url`, off by default, F26-U53; **batch 27:** resolved: observed |
|  49 | Contact us | Contact the vendor. Observed Nov 24: Contact us link. | Contact support | NOT planned (Draqen is the support tool, not a vendor-support channel; `F16` "Contact us" is a customer-site link) | missing | Non-goal as a fixed entry. Replace with the configurable `help.contact_url` above (host decides). | proposal awaiting owner: `help.contact_url`, off by default; **batch 27:** resolved: observed |
|  50 | Keyboard shortcuts (`Cmd+/`) | Shortcut help dialog. Observed Nov 24: Keyboard shortcuts with Cmd+/. | Keyboard shortcuts dialog (`?`) | planned: `08`, F26-U07, `Mod+/` and `?` | help icon opens `ShortcutHelp`; `/preferences/shortcuts` | None. | resolved: Help menu entry; **batch 27:** resolved: observed |
|  51 | Status | Link to the vendor status page. Observed Nov 24: status page link. | Atlassian status | planned, name aligned in batch 28 (was: other name): sync/realtime status chip and popover (F26, F17), `/instance/health` (superadmin), operator status page (F27 runbook) | `RealtimeChip`, `ConnectedSyncStatus`, `/instance/health` | Docs only: add optional `help.status_url`. | proposal awaiting owner: `help.status_url`, off by default; **batch 27:** resolved: observed |
|  52 | Download apps | Links to desktop and mobile apps. Observed Nov 24: Download apps link. | Atlassian mobile apps | planned, name aligned in batch 28 (was: other name): PWA install, after first release (see row 45) | missing | Same as row 45. | proposal awaiting owner: same as 45; **batch 27:** resolved: observed |
|  53 | Settings (duplicate of row 43; counted once in the summary) | Same as 43 Observed Nov 24: Settings (duplicate of 43). | Same | partly (see 43) | missing | See row 43. | resolved (duplicate of 43); **batch 27:** resolved: duplicate |
|  54 | Slack community | Vendor community link. Observed Nov 24: community chat link. | Atlassian Community | NOT planned | missing | Non-goal (vendor-specific). Covered by an optional `help.community_url` if a host wants it. | proposal awaiting owner: `help.community_url`, off by default; **batch 27:** resolved: observed |
|  55 | What's new | In-app release notes panel. Observed Nov 24: What's new items and full changelog. | Atlassian "What's new" / release notes | partly: only API changelog (F28 RULE-44, docs-site) and blueprint changelogs; no in-app panel | missing | Defer. Cheapest: a link to the docs-site changelog via `help.changelog_url`. ~1 S unit. | proposal awaiting owner: `help.changelog_url`; no in-app panel; **batch 27:** resolved: observed |
|  56 | What's new: BYOK | Bring your own AI key (named in the menu). Observed Nov 24: Bring your own key entry in the menu. | None | partly: entitlement `ai_byo_key` (Enterprise, `16-editions-and-plans.md`), atom `ai.provider.manage`, Phase 4 "Bedrock/BYO key providers"; no UI spec | missing | Covered by the AI feature doc (row 15). | covered by the AI row (15); **batch 27:** resolved: observed |
|  57 | What's new: Mobile Diffs | Mobile diff review. Observed Nov 24: Mobile Diffs item. | None | planned: F29 phone layout (`ui/reviews.md` responsive: unified diffs, bottom sheet, 44 px targets) | `/review/:id` built; phone behaviour not verified here | None in docs. Verify phone layout when the mock gets its mobile pass. | open: verify the phone layout in the mock mobile pass; **batch 27:** resolved: phone acceptance specified (`ui/reviews.md` 11) |
|  58 | What's new: Full changelog | Link to the vendor changelog. Observed Nov 24: Full changelog link. | Release notes | partly: see row 55 | missing | See row 55. | proposal awaiting owner: same as 55; **batch 27:** resolved: observed |

## 3. Linear to Jira naming: checking the owner's examples

| Linear name | Jira name | Verified relationship and Draqen mapping |
|---|---|---|
| Initiative | **Initiative level in Jira Plans (Advanced Roadmaps)**, a configurable hierarchy level above Epic | The owner's mapping is half right. A Linear Initiative groups Projects (parent and sub-initiatives confirmed in `07`), so it matches the Plans Initiative level, **not the Epic**. A Linear **Project** (cross-team deliverable with lead, dates, health, milestones, updates) is closer to a Jira Epic. UNVERIFIED against Atlassian docs; based on product knowledge. Draqen already has both Epic (issue type, level 2, `data-model/02`) and Projects (F10). **Initiative is the one missing level.** |
| Release | Version / Release (fix version) | Draqen F11 keeps both: Jira-style versions (`affects_versions`, `fix_versions`) and a Linear-style release publication artefact. Planned. |
| Asks | JSM request channels (portal, email, widget, Slack/Teams) | Planned as service-desk intake (F16, F20, F14). The catalog row G6 uses the Linear name; no feature uses it. |
| Loops | Jira Automation plus Rovo agents | Draqen splits it: Layer 1 Rules (F18, deterministic, Jira-like) and Layer 2 Loops (agent, Phase 4). Doc `09`. |
| Customer requests | JSM customers and organisations; Jira Product Discovery insights (UNVERIFIED) | Planned as F14 customers and demand list. |
| Documents | Confluence pages | F12 and F13. |
| Pulse | No Jira equivalent found | Catalog M2 only. |
| Applications | Manage apps, OAuth credentials | F19b "OAuth apps". |
| Usage & limits | Billing usage, product limits | F25 meters, F19 API usage. |

## 4. Summary

**Counts per status** (57 unique items: the 58 rows minus the duplicate Settings row 53):

| Status | Count |
|---|---|
| planned | 28 (36 after batch 28: the 8 "other name" rows now use the Linear name) |
| other name | 8 (0 after batch 28) |
| partly | 16 |
| NOT planned | 5 |
| Total | 57 |

**Prioritised list of real gaps.**

A. Gaps in the mock only (documented but not built; this is what the owner is seeing). Priority 1.

| Pri | Gap | Owner feature | Effect on work units | Conflicts? |
|---|---|---|---|---|
| 1 | Workspace menu, user menu, help menu, one Settings sidebar (Personal + Admin + Your teams), real `/admin/team/:team` routes, create-team dialog, Connected accounts entry | F26 shell (U21, U22), F03 | No new product units (inside F26-U21 L). Mock work only, about 2-3 days | None. Shell is in the first-release slice. |

B. NOT planned (5 items). Priority by value.

| Pri | Gap | Recommended owner | Effect on work units (estimate by analogy; not in `work-units.csv`) | Conflicts? |
|---|---|---|---|---|
| 2 | Help links (Docs, Contact us, Status, Community, Changelog) as host/workspace settings instead of fixed vendor links | F26 shell, F03 settings | 1 S setting plus 1 S menu = about 1 day | No. Plain chrome, links hidden when unset. First-release slice. |
| 3 | Agent personalization | AI feature doc (F31) plus `ui/preferences.md` | 1 S | No: entitlement `ai`, default off. After first release. |
| 4 | Custom emojis | F05 plus F03 admin | 3-4 units | No: flag default off. After first release or non-goal. |
| 5 | Google Sheets integration | F21 export or F23 | 3-5 units | No: off by default. Non-goal now. |
| - | Slack community | none | 0 | Non-goal (vendor-specific). |

C. Partly planned: the doc gaps that matter (a feature is "planned" but cannot be built or tested from the docs).

| Pri | Gap | Recommended owner | Effect on work units (estimate) | Conflicts? |
|---|---|---|---|---|
| 2 | `G S` and `O W` shortcuts missing in `08` and `shortcuts.json`; no `Opt+Shift+Q` (forbidden by keymap rule) | F26-U07, `08` | 1 S | None. First-release slice. |
| 3 | AI & agents has no feature doc, UI spec or route (atoms and entitlements exist) | New F31 | 25-35 units | None if each AI feature stays off by default; Phase 4. |
| 4 | Loops has no feature doc or route; MCP connectors (outbound) unspecified | New feature next to F18 | 15-20 units, of which connectors 3-5 | None (`loops` entitlement, default off); Phase 4. |
| 5 | Project labels, project templates, project statuses (fixed set) have no admin page or spec | F10 plus `ui/admin-workspace.md` | 2-3 units | None. After first release (tier P). |
| 6 | Issue templates manager (workspace and team) has no route | F04, F03 | 2-3 units | None. Table tier is GA (after first release). |
| 7 | Initiatives (E5 says P2, Phases says P3, no table) | F10 | 8-12 units | None. Keep out of the first release. |
| 8 | Pulse (catalog line only) | F17 or F10 | 4-6 units | None. P3. |
| 9 | What's new (no in-app panel) | F28, F26 | 1 S (link) | None. |

**Totals if everything above is built:** about 70-100 units beyond today's 1,155 (average 1.19 days per unit in `work-units.csv`), almost all in Phase 4 and after the first release. The first-release slice only gains about 3-4 small units (menus, shortcuts, help links).

## 5. Planned pages the mock lacks (what the owner could not see)

From `13-ui-pages-inventory.md` ("Pages named in the docs without a mock route") checked against `src/pages`:

| Planned page or entry | Doc source | In the mock? |
|---|---|---|
| Workspace menu, user menu, help menu | `ui/shell.md`, F26 `UserMenu` | missing (not an inventory row at all) |
| Personal settings side nav (Preferences, Profile, Notifications, Code & reviews, Account) | `ui/preferences.md` | missing (five pages exist, no shared layout) |
| Settings sidebar "Your teams" and `/admin/team/:team` | `ui/admin-teams.md` | alias only |
| Admin Notifications | `ui/admin.md` section 4, `ui/inbox.md` | missing (no spec either) |
| Preferences > Sync diagnostics | F26 status chip and popover | missing |
| Admin > Strict data rules | `ui/admin-workspace.md` 6a | missing |
| Admin > Data > Local data on devices | `ui/admin-data.md` 3a | missing |
| Admin > Data > Archive | F30 section 9 | missing (after first release) |
| Project code-review settings `/projects/:id/settings/reviews` | `ui/reviews.md` section 8 | missing |
| Status screens 404, maintenance, banned; standalone login; customer profile | `ui/shell.md`, F25, F01 | missing (no spec either) |
| Insights: TV wall `/tv/<token>`, `/dashboards/tv`, share link `/s/<token>` | `ui/dashboards.md` | missing |
| Provider link resolver `/r/{provider}/{path}` | `ui/reviews.md` | missing |
| Issue and project Templates managers, Project labels, AI, Loops | rows 9, 11, 12, 15, 17 above | missing |

The inventory in `13` is stale in places: "Sessions/devices", "Organisations > Sharing", "Team code-review settings" and "Realtime settings" are listed "no mock", but the mock has them (`preferences-account` sessions card, `admin-customers/Sharing.jsx`, `admin-teams/ReviewsTab.jsx`, Realtime tab in `TeamSettings.jsx`). `tools/pages-inventory/build.py` needs a rerun.

## 6. Method and limits

- Mock checked: `src/pages/inventory.js`, `src/pages/aliases.js`, `src/pages/settings-shell/*`, `src/shell/{Sidebar,TopBar,navModel,globalCommands}`, `src/keymap/shortcuts.js`, page folders for admin, preferences, project-detail and releases. No code was run.
- Docs searched with case-insensitive greps over `docs/` for each Linear name and likely Draqen synonyms. "NOT planned" rows were searched under: Agent personali*, Emoji, Google Sheets, Contact us, Slack community.
- Unit estimates come from the `work-units.csv` sizing (S 0.5 d, M 1 d, L 2 d) applied by analogy to similar features; they are not planning commitments.
- Screenshots 2 and 3 were taken from the transcription in the request; only screenshot 1 was opened to confirm the sidebar wording.

## 7. Resolution (Nov 23 2026, batch 26)

The autopilot picks were applied. **None of them is an owner decision; every item marked "proposal awaiting owner" can be changed or dropped.**

| Pick | Applied in |
|---|---|
| 1. Help links (Docs, Contact us, Community, Status, What's new) are host-configurable settings, hidden by default | `ui/shell.md` 2.3, `data-model/03` rows `help.*_url`, `ui/admin-workspace.md` 1a, F26-U53; mock Help menu and review-toolbar switch |
| 2. Agent personalization, custom emojis, Google Sheets: after first release | F26-U55, F05-U33 to U35, F21-U41 to U43 (tag `after`, not counted) |
| 3. AI and agents, Loops, outbound MCP connectors | F18 9.6 and F18-30 to F18-36; F28 9.5 and F28-U48 to U50 (tag `after`); boundary line in F29 1.4 |
| 4. `G S` and `O W`; log out without a key | `08-keyboard-shortcuts.md` (tables and conflict check), F26-U54, mock keymap (`G S`, `O W`, no log out binding; alternative `G Shift+Q` not applied) |
| 5. Initiative maps to the Jira Plans initiative level, not Epic | `glossary.md`, `ui/planning.md` 4a, `07-linear-deep-dive.md`, catalog E5, F10 scope line |
| 6. Mock | workspace menu, help menu, user menu, one settings side nav with placeholders (mock `REVIEW.md` section "Settings shell and menus") |

Counts: counted first-release units 1,154 to 1,156 (+2, +1.0 day: F26-U53, F26-U54); critical path unchanged (22.0 days). After first release 16 to 33 units (+17, +18.5 days); the skip list holds 53 units, 60.0 days. Still open from this file: row 6 (Slack and Teams rows in Connected accounts, mock), rows 9 and 11 to 14 (units for the planned settings pages are not in a feature table), row 42 (create-team dialog, mock), row 57 (phone layout check), the Initiative modelling choice, an Admin Notifications spec.

## 7a. Open items of section 7: status after batch 27 (Nov 24 2026)

| Open item | Status |
|---|---|
| Slack and Teams rows in Connected accounts | resolved in docs: `ui/preferences.md`, F20-U38 (mock is a later step) |
| Rows 9, 11 to 14: units for planned settings pages | resolved: F04-U43, U-F10-41, U-F10-13 and U-F10-26, specs `ui/admin-workspace.md` 3b to 3f |
| Row 42 create-team dialog | resolved in docs: `ui/admin-teams.md` 1b (mock is a later step) |
| Row 57 phone layout of `/review/:id` | resolved in docs: acceptance in `ui/reviews.md` 11 (verification is the mock mobile pass) |
| Initiative modelling choice | resolved Nov 24: table `initiatives`, GA, counted (owner decision Nov 24); the word "flat" is **superseded Dec 2 2026 (owner-approved, W1B7-O1): several parents, up to five levels**, and a project may belong to several initiatives (owner-approved Dec 3 2026, W1B7-O3) |
| Admin Notifications spec | **reopened Dec 4 2026 (Stage 1 review): `ui/admin-notifications.md` is cited but the file does not exist: Missing specification**; unit F17-U48 |
| Billing UI spec | **reopened Dec 4 2026 (Stage 1 review): `ui/admin-billing.md` is cited but the file does not exist: Missing specification** |

## 8. Observed-vs-planned deltas (batch 27, Nov 24 2026)

Compared with `research/linear-settings-observed.md` (one workspace, one plan below Enterprise, 2026-11-24). "Planned" is the state after batch 27. Everything marked proposal is awaiting owner.

| # | Observed in Linear | Draqen plan | Delta and decision |
|---|---|---|---|
| D1 | Initiatives; sub-initiatives Enterprise-only; updates share the project model; Slack channel; labels | ~~Flat initiatives~~ (superseded Dec 2 2026), GA, counted, shared update model, Slack route | Owner decision. ~~No initiative labels, no sub-initiatives~~ (initiative labels adopted Dec 3 2026, W1B7-O7, owner-approved; sub-initiatives below); Google Sheets sync of initiatives only after first release. **Sub-initiatives part superseded Dec 2 2026 (owner-approved): multiple parents, up to five levels (ADR-015 section 13)** |
| D2 | Teams nest; sub-teams inherit settings and roll up in parent views | `team_closure`, depth cap 3, settings through ancestors (F03) | Present, closed; no new unit |
| D3 | Issue statuses in six categories (Triage, Backlog, Unstarted, Started, Completed, Canceled), Duplicate under Canceled, custom statuses per category | Draqen status categories exist (`statuses.category`) | Check at implementation that Triage and Duplicate map; "issue ordering on status change" setting not planned (delta, S unit if wanted) |
| D4 | Project statuses: five categories, custom statuses, team inherit or override | Workspace-level custom statuses in five categories | Built; team override later |
| D5 | Loops with trusted trigger sources, repository access, spend tracking | F18 9.6 after first release | Allowlist of trigger sources and per-loop spend limits to be confirmed when F18-30 to F18-36 are built; no change now |
| D6 | Asks: Slack forms and email addresses tied to a team and template | Intake sources (F16, F20) | Confirmed covered |
| D7 | Releases: continuous and scheduled pipelines | `release_pipelines` (later, F11-32, F11-33) | Proposal; clash with the F11 plan-limit word "pipeline" resolved by renaming the limit to release scopes in UI copy |
| D8 | Pulse feed plus summary schedule (workspace default, personal override) | F17-U46, F17-U47 (after) | Proposal |
| D9 | Usage and limits: explorer by team, feature, user; spend limits at workspace, user, Loop level | Meters and AI budget only | Explorer and spend limits later, with F18 |
| D10 | Team permission defaults that teams can only tighten, Enterprise-gated | Settings `team_defaults.*`, entitlement `team_permission_defaults`, F03-36 (after) | Proposal; tier Enterprise |
| D11 | Templates of three kinds; form-style issue templates; default per audience | Issue templates (plain and bug), project templates, document templates | Form templates and non-member default not planned |
| D12 | Triage Intelligence per-suggestion Show, hide or auto-apply; triage rules and triage loops | F09, F18 9.6 | Per-suggestion behaviour to confirm with the AI feature |
| D13 | Team automations: PR event to status mapping with branch rules, auto-close parents and sub-issues, stale auto-close, auto-archive; detailed issue history opt-in | F20, F06, F18 | Verify each at implementation; no new unit now |
| D14 | Recurring issues, estimate options (zero, extended scale, count unestimated) per team | Not found in F04, F11 | Gap, not planned in this batch (about 2 units); proposal for the owner to decide |
| D15 | Workspace: fiscal year start; project channel auto-create in Slack (prefix); member onboarding message (Enterprise); Slack linkback limits | Not planned | Fiscal year start and Slack project channels: gaps (S units each), not planned in this batch |
| D16 | Customer requests: default team routing, tiers, excluded and generic domains, revenue display | F14 | Verify excluded and generic domain lists exist (F14 domain rules) at implementation |
| D17 | Import sources include Asana, Shortcut, GitHub, Jira, Linear | F21 adapters (Linear, Jira, GitHub, CSV) | Asana and Shortcut adapters not planned (non-goal list) |
| D18 | Admin roles Admin, Member, Guest; admins are team owners | 12 roles, Owner and Admin | Draqen is richer; no change |

## 9. Naming consolidation (batch 28, Nov 24 2026)

Owner decision (binding): **Linear names win** in every user-facing place; Jira names survive only as aliases in `glossary.md` and in the importer documentation. The authoritative table is `glossary.md` "Names: Linear first". The eight rows that were "planned under another name" are now one name each:

| Row | Before (two names) | Now (one name) | Where applied |
|---|---|---|---|
| 2 Profile and 5 Security & access | "Account and security" | **Profile** (first card, own nav entry) and **Security & access** (rest of the page), route unchanged | `ui/preferences.md`, `ui/shell.md` 2.4, `i18n-keys.md` `prefs.section.account`, `13` |
| 23 Asks | "Asks (intake)", intake sources | **Asks** (read-only overview of intake sources, proposal) | `ui/shell.md`, `ui/admin-integrations.md` 6a, `13` |
| 33 Permissions | "Roles and permissions" | **Permissions** | `ui/shell.md`, `ui/admin-access.md`, `13`, catalogs |
| 37 Applications | "OAuth apps" | **Applications** | `ui/admin-integrations.md`, F19, F01, F25, `13`, catalogs |
| 39 Usage & limits | "Plan and usage", "Plan, usage and limits" | **Usage & limits**; **Billing** stays a separate page | F03, F25, `ui/shell.md`, `i18n-keys.md`, `08` `G Shift+P`, `13` |
| 45 Download desktop app and 52 Download apps | "Install app", "Download desktop app" | **Download apps**: one Help-menu entry | `ui/shell.md` 2.3, F26-U53, F26-U54, `i18n-keys.md` |
| 51 Status | "Status" vs the sync status chip | **Status** is the Help-menu link `help.status_url`; the chip is "Sync status" | `ui/shell.md` 2.3 |

Other names changed in the same pass: "Security policy" to **Workspace security**; "Security levels" to **Issue security levels**; "Customers and organisations" (settings page) to **Customer requests**; "Labels, components, versions" to **Labels, components, releases**; Jira "Version" to **Release** (one object, F11, `ui/planning.md` 4); "Saved views" to **Views**; "SLA policies" (page) to **SLAs**; "Import wizard" (page) to **Import & export**; "Workspace settings" and "General and terminology" to **Workspace**; "Code and reviews" to **Code & reviews**; "AI and agents" to **AI & agents**. Mock follow-up: `review/ui-design/MOCK-TODO.md`.

