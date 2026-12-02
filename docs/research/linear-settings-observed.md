# Linear settings, observed structure

- **Date:** 2026-11-24.
- **Method:** read-only observation of the Settings pages, the workspace menu and the help menu, by an agent, with the owner's permission, in an already-logged-in browser. Nothing was clicked that saves, creates, deletes, invites or connects. No company data is recorded: names, emails, amounts, keys, webhook URLs and customer names are replaced by placeholders or left out. Wording is paraphrased; option labels are quoted as short facts.
- **Caveat:** this reflects ONE workspace, on ONE paid plan (the middle tier, below Enterprise), on ONE date. Controls marked "Enterprise" were visible but locked, so their inner options were not seen. Features may differ on other plans and change over time.
- **Evidence note:** facts below are "observed". Anything inferred is marked "inferred".

Scope levels used below: **personal** (per user), **team**, **workspace**.

---

## 1. Personal settings

### 1.1 Preferences (personal)
Purpose: per-user app behaviour and look.
- General: default home view (options include the Linear Agent as home), display names (full name or other forms), first day of the week, convert text emoticons to emoji, which key submits a comment (Enter or modifier+Enter).
- Interface and theme: app sidebar customisation (visibility, order, badge style), font size, pointer cursors, underline links, disable animated images and emoji, interface theme (system, light, dark, with separate light and dark theme choices), code theme and code font with a live preview, "use theme background".
- Everything here is personal; nothing is team or workspace scoped.

### 1.2 Profile (personal)
Purpose: identity and workspace membership.
- Fields: profile picture, email (shown, not editable inline), full name, title (job title), username.
- "Workspace access" block with a self-service "Leave workspace" action.

### 1.3 Notifications (personal)
Purpose: how this user is notified.
- Inbox: "Priority inbox" toggle that splits important items from the rest; "Priority notifications" chooses which notification types count as priority (11 types).
- Push notifications, per channel: Desktop, Mobile, Email, Slack. Each shows a summary such as disabled, enabled for all, or enabled for a subset of types.
- Updates from the vendor: changelog, show updates in sidebar, changelog newsletter, marketing and onboarding mail.
- Other emails: invite accepted, privacy and legal changes, data processing agreement changes.
- A separate "Agent" notification group exists at the bottom (inferred: agent session notifications).

### 1.4 Code & reviews (personal)
Purpose: personal settings for in-app pull request review.
- Review: enable code reviews (adds a Reviews item to the sidebar), auto-convert draft pull requests when approved or a review is requested, default merge strategy (repository default or other), code theme for diffs.
- Notifications for review activity, each a toggle or sub-choice: comments and reviews (with "exclude bots"), review requests (personal), review requests for git-host teams you belong to (with a team-size threshold), check failures, removal from a merge queue.
- External tools: choose coding tools issues can be opened in, git attachment format (for example title), "on git branch copy, move issue to the team's first started status", "on open in coding tool, move issue to started" (both can be bypassed with a modifier key).
- Git host links: external review tool for pull request links, "open review links in the app" for GitHub and one other review tool, a browser extension.

### 1.5 Security & access (personal)
Purpose: this user's sessions and credentials.
- Sessions: list of devices (browser, OS, city, last seen) with Log out and "Revoke all".
- Passkeys: list and "New passkey".
- Personal API keys: list, "New API key"; each key shows created and last used dates, a permission scope (full access, or a count of permissions) and a team scope (count of teams).
- Commit signing key: used by the cloud coding agent to sign commits ("Add key").
- Authorized applications: OAuth apps the user approved, with scope (read, write) and Revoke.

### 1.6 Connected accounts (personal)
Purpose: link personal identities to attribute actions across tools.
- Slack (message attribution and notifications), Calendar (sync out-of-office status), a notes tool (preview issues, projects, views), the git host (review code and attribute git actions).
- Link to "MCP connectors" in Agent personalization.

### 1.7 Agent personalization (personal)
Purpose: personal settings for the built-in AI agent.
- Guidance: free-text personal instructions for the agent.
- "Enable suggested actions on comments".
- Skills: reusable prompts, auto-picked by the agent or run through slash commands (personal list, empty here).
- MCP connectors: personal connectors for the agent, with "Add connector"; admins control which connectors are available.

---

## 2. Issues (workspace scope)

### 2.1 Labels
Purpose: workspace-level issue labels.
- Actions: "New group", "New label". Labels can be grouped.
- Columns: name, description, used-in issue count, last applied, created.
- Labels also exist per team (section 8); the workspace set is shared by all teams.

### 2.2 Templates
Purpose: issue templates available to every team. Text states that team-only templates live in team settings.
- Empty state here; "New template".

### 2.3 SLAs
Purpose: deadlines applied to issues automatically.
- "Enable SLAs" (workspace-wide toggle).
- Automation rules: add or remove an SLA based on filters ("Add rule").
- Description frames SLAs as useful both for customer response times and internal bug standards.

---

## 3. Projects (workspace scope)

### 3.1 Labels
Purpose: labels for projects. "New group", "New label". Empty here. Teams can also have their own project labels.

### 3.2 Templates
Purpose: project templates for any team. Empty here; team templates exist separately.

### 3.3 Statuses
Purpose: the workflow every project follows.
- Statuses are grouped into fixed categories: **Backlog, Planned, In Progress, Completed, Canceled**. Within each category the workspace can have several custom statuses, each with a name, optional description and a project count.
- Observed: one category holds an externally managed status (an imported one shown as "managed internally by" the source tool), which indicates statuses can be owned by an integration or import.
- Teams can inherit these statuses or define their own (section 8, "Project statuses").

### 3.4 Updates
Purpose: project status posts.
- Update schedule: how often updates are expected; project leads get reminders. Option seen: "No expectation for updates", with Edit.
- Slack: send all project updates to a channel. Posted only when the project has at least one non-private team.
- The page's description says updates carry progress and health, are posted by project members, and subscribers get them in their inbox.

---

## 4. Features (workspace scope)

### 4.1 AI & agents
Purpose: switch on and tune AI.
- Usage: remaining credit balance, "Enable usage feedback" (sharing feedback, not for training).
- Linear Agent: workspace configuration toggle; "Code Intelligence" (lets agent and Loops analyse code); "Triage Intelligence" (finds related issues, infers team, project, labels and assignee).
- Agent integrations: Slack (create issues from messages), "Asks for Slack" (settings and issue templates).
- Installed Agents: third-party agents act as teammates; "Available integrations" browse; "Installed agents guidance" (free-text context for installed agents).
- AI: "Resolved thread summaries" toggle; "Suggest branch name in prompts" toggle.

### 4.2 Linear Code (cloud coding agent)
Purpose: run a coding agent in cloud sandboxes against issues.
- Enable toggle, credit-based billing note.
- Agent configuration: which agent powers it (a third-party coding agent was selected), model choice, inference provider per vendor with a "who runs and pays" choice (vendor credits or own key, inferred).
- "Require signed commits" (users must upload a signing key first), "Pin sandbox region" (region pinning costs more).
- Environments: reusable environments, "New environment".
- Trusted external sources: sources allowed to start coding sessions; otherwise a member must approve.
- Repository access for Loops: which repositories Loops may use.

### 4.3 Loops
Purpose: agent workflows triggered by schedules or workspace changes.
- Enable toggle (disabled here), "Manage loops" list, usage across loops (spend this week).
- Capabilities: "Allow loops to access code" with repository selection.
- Trusted trigger sources: allowlist of external sources and integrations; each loop adds the sources it trusts; "Webhook triggers" is one source type, with a count of loops using it.
- Loops use AI credits. Loops also appear at team level (triage loops, team loops).

### 4.4 Initiatives
Purpose: group projects toward one strategic effort.
- "Enable Initiatives"; visible to all non-guest members (guests cannot see them).
- Initiative updates: same model as project updates: update schedule (expected frequency, owner gets reminders), Slack channel for all updates (only workspace-level initiatives or those led by a public team are posted).
- Initiative labels: manage labels for initiatives (count shown).
- Hierarchy facts: initiatives group several projects. **Sub-initiatives** (nesting) are listed on the billing comparison as an Enterprise-only feature, so on this plan initiatives are one level only. *Dec 2 2026 note:* Linear's public docs (`https://linear.app/docs/sub-initiatives`) say initiatives nest up to five levels and can have multiple parents; Draqen builds this (owner-approved Dec 2 2026, ADR-015 section 13). Whether a project may belong to several initiatives is not stated in the three public doc pages (UNVERIFIED there); Linear's public GraphQL schema describes it (ADR-015 13.6). Initiatives can be workspace-level or tied to a team (see Permissions: "Workspace initiatives"; team setting "hide initiatives in the team sidebar").
- Owner, health and updates: described in the page text (owner writes updates; progress and health are the update content). Initiative fields beyond that were not visible in settings (inferred: name, owner, status, target date, health, labels, projects).

### 4.5 Documents
Purpose: only document templates at workspace level (empty here, "New template"). Team document templates exist separately.

### 4.6 Customer requests
Purpose: attach customers and their requests to issues and projects.
- "Enable Customer requests" (workspace-wide).
- Manage customers: customer list (hundreds here) with import.
- Issue routing: new issues created from a customer page go to a default team's triage or backlog; "Default team for customer requests" is a setting.
- Customer statuses (custom set, example categories: active, prospect, churned, lost) and customer tiers (custom set, size based).
- Display options: revenue formatting (annual or monthly display; imports must be annual), revenue currency.
- Customer attributes data source: sync from an external source; "Enable manual edits" toggle.
- Excluded domains and emails (never create requests); generic domains and emails (common mail providers are built in, custom ones addable).

### 4.7 Releases
Purpose: track which issues ship in which release.
- Release pipelines: "New pipeline". Two kinds, described on the page: **continuous** (captures changes as they deploy) and **scheduled** (planned releases with stages, target dates and freezes). Tab "Active".

### 4.8 Pulse
Purpose: one feed of all project and initiative updates.
- "Enable Pulse" (workspace-wide).
- Summary notifications (morning delivery): "Default workspace schedule" (weekly in this workspace) and "Your personal schedule" (overrides the default; "Never" here). So the digest cadence is workspace default plus personal override.

### 4.9 Asks
Purpose: let anyone, including non-members, submit structured requests.
- Channels: Slack (anyone in a connected Slack workspace submits through templated forms; shows who enabled it and when) and Email (a custom address per Ask inbox, shows last used).
- Each email address is linked to a team and a template (inferred from the list row showing a name and team).
- Asks needs the Enterprise tier according to the billing comparison, though a form of it was already enabled here (plan feature list is "Linear Asks"; treat the gating as uncertain).

### 4.10 Emojis
Purpose: workspace custom emoji. "Upload". Empty here.

---

## 5. Integrations (workspace scope)

### 5.1 All integrations
Directory with search and a list of enabled ones. Groups: Essentials, Agents (coding agents such as Codex, Cursor, Copilot, Devin, Sentry, others), AI clients (MCP clients such as Cursor, ChatGPT, Claude, Windsurf), Engineering (GitHub, GitLab, PagerDuty, others), plus more groups (design, support, data). Observed enabled: GitHub, GitLab, Slack, Asks for Slack, Google Sheets.

### 5.2 GitHub
- Connection to an organisation, with a "code access" flag and the user's own account link.
- Reviews & commits: generate review guides (structured sections for large PRs), automatically link or create issues on merge (otherwise only suggests), link commits to issues by keywords (needs a webhook), two-way GitHub issue sync.
- Repositories: "Add repository".
- Comments in GitHub: post back-links for private and public repos separately.
- Branch naming: a format template (example uses the identifier).

### 5.3 GitLab
- Token-based connection with expiry and automatic rotation (next rotation date shown).
- Branch format (same template idea), linkbacks (private/internal and public repos separately; private team issue titles omitted).

### 5.4 Slack
- Connected workspaces list; personal account connection separate.
- Linkbacks (reply with issue link once per 60 minutes per thread, at most 5 issues per message; private team issues excluded), unfurls (rich previews, actions from the unfurl menu; private team links not unfurled).
- Issue templates available in Slack (team or workspace templates).
- Project channels: create and link channels to projects, auto-create for new projects, channel prefix (example "p-"), members invited and updates posted.
- Agent in Slack: mention or DM; private-channel behaviour (allow, sync threads by default); Code Intelligence toggle.
- Per-team channel notifications live in team settings, Notifications.

### 5.5 Google Sheets
- Sync issues, sync projects, sync initiatives to a sheet automatically (three toggles); last update time shown.

---

## 6. Administration (workspace scope)

### 6.1 Workspace
- Logo, name, URL slug.
- Time and region: first month of the fiscal year (for quarterly, half-year, yearly grouping), data region (set at creation, cannot change).
- Member onboarding (welcome message, announcements, default home view): locked, Enterprise.
- Danger zone: delete workspace (scheduled).

### 6.2 Teams
- Table (Active, with Export CSV, "Create team"): name, key, description, visibility (workspace-visible here), members, issues, created date. Tab "Active" (inferred: archived or retired tab).

### 6.3 Members (skipped in detail)
Purpose: list, invite, role and last-seen for people; Export CSV, Invite, filters. Columns: name, email, role, team count, joined, last seen. Roles seen: Member (and, per the permissions page, Admin and Guest exist). Contents not recorded.

### 6.4 Permissions
Purpose: who may do what, in three blocks. Each row is a dropdown ("All members" or "Only admins"; more options on Enterprise).
- Members and teams: new user invitations (only admins here), team creation (all members here).
- Workspace management: workspace initiatives (who may create workspace-level ones), manage workspace labels, manage workspace templates, manage pinned views, manage loops, modify agent guidance (admins only).
- API and integrations: API key creation, import and sync data (including issue-sync links to a tracker; admins only).
- **Team permission defaults** (baseline for every team; teams may only make it stricter): settings management (settings, workflows, cycles), member management (excluding guests), loop management, "Restrict membership" (how members can be added). All four were locked on this plan (Enterprise).
- Hierarchy fact: workspace admins are automatically team owners of every team.

### 6.5 Security (workspace)
- Workspace access: invite links toggle; approved email domains for self sign-up (with date added).
- Authentication methods: Google, email and passkey (admins and guests can always use them), SAML and SCIM (Enterprise), token issuer trust for the MCP sign-in, "Disable authentication bypass for admins".
- File uploads: restrict file types (Enterprise; images and video always allowed).
- Integrations and applications: "Review third-party applications" (control which apps can be installed), "reduce personal information from support integrations" (Enterprise), "Prevent guests from interacting with agents".
- AI and agents: share usage data toggle, "Enable agent web access" (warns workspace content may go to external services), trusted external sources (managed in Loops).
- Compliance: HIPAA mode (Enterprise).

### 6.6 MCP connectors
- "Enable connectors", "Manage connectors" (choose allowed ones: all, or an allowlist), connector directory with "Add connector", and a Connections list (name, endpoint host, connection count).

### 6.7 API
- OAuth applications (list, with updated date), Webhooks (list; created for entity create/update/delete events; each has a name, label and endpoint, not recorded), API keys: "API key creation" (which members may create) and "Issued keys" (admin list of all members' keys, count shown).

### 6.8 Applications
- List of authorised third-party applications with how and when installed, number of members who authorised each, and revoke (inferred).

### 6.9 Billing (skipped in detail)
Plan, seat count, renewal, Manage, and an Enterprise comparison. Only the Enterprise-only feature names matter: sub-initiatives, a call-recorder integration, SAML authentication, domain claiming, audit log, data warehouse sync, Asks. No amounts recorded.

### 6.10 Usage & limits
- Usage explorer (by team, feature, user).
- AI credits (apply to the coding agent and Loops): balance, add credits, automatic reload.
- Spend limits: set at workspace, user and Loop level.

### 6.11 Import & export
- Import assistant: choices include Asana, Shortcut, GitHub, Jira, and Linear; plus a CLI importer (Asana CSV, Jira CSV, GitHub API, Pivotal Tracker CSV, Shortcut CSV, Trello JSON). Previous imports list with an "active import" marker.
- Export: issue data as CSV, emailed link, with an "Include private teams" selector.

---

## 7. Workspace menu and help menu
- Workspace menu: Settings (shortcut G then S), Invite and manage members, Download desktop app, Switch workspace (O then W), Log out (Option+Shift+Q).
- Help menu: Docs, Contact us, Keyboard shortcuts (Cmd+/), vendor status, Download apps, Settings (G then S), community chat, Bring your own key (BYOK), What's new items (Mobile Diffs), Full changelog.
- Main sidebar (observed top level): Search, Create new issue, Inbox, Reviews, Documents, My issues, Pulse, Agent, Drafts; then a Workspace group with Members, Customers, Initiatives, Projects, Teams, Views; then Favorites (folders) and teams.

---

## 8. Team settings (observed for one team; same layout for all teams)

Overview page lists: General, Members, Access and permissions, Team hierarchy, Issues (Labels, Statuses, Estimates, Recurring issues), Projects (Labels, Statuses), Workflows (Templates, Triage, Cycles, Automations, Slack), AI & agents (Team agents, Agent skills, Agent connectors, Loops, Project updates, Resolved thread summaries), Danger zone (Leave team, Retire team, Delete team).

### 8.1 General
Name, identifier (used in issue IDs), description, timezone (used for schedules, dates, cycle starts), "Hide initiatives in the team sidebar", "Enable detailed issue history" (one history entry per change, for audit).

### 8.2 Members
Team member list with "Add a member", Export CSV, role column (not recorded).

### 8.3 Access and permissions
- Team access: Public to workspace (other choices exist, inferred: private).
- Restrict membership: "Allow anyone with access to join" (other values inferred).
- Team permissions, each "All team members" or a narrower set: settings management, label management, template management (including recurring issues), pinned view management, agent skills management, loop management, member management (excluding guests).
- Workspace admins are always team owners.

### 8.4 Team hierarchy
**Teams can be nested.** Parent team: settings and workflows are inherited from the parent. Subteams: members, issues and projects of sub-teams show in parent team views.

### 8.5 Issue labels
Team labels (count shown), added to the workspace ones.

### 8.6 Issue statuses
- Grouped in fixed categories: **Triage, Backlog, Unstarted, Started, Completed, Canceled**; several custom statuses per category, each with a name, description and issue count; "Duplicate" is a status in the Canceled category.
- Setting "Issue ordering": where an issue lands in manually ordered lists when its status moves later (first or other).

### 8.7 Estimates
Estimation scale (here Fibonacci 0 to 8; other scales exist, inferred), "Allow zero estimates", "Extended estimate scale", "Count unestimated issues" (as 1 point or 0).

### 8.8 Recurring issues
Create issues on a schedule; each gets a due date and a new instance after the due date passes. "New recurring issue".

### 8.9 Project labels and project statuses (team)
Team project labels. Project statuses: "Inherit statuses from workspace" toggle; if off the team keeps its own set in the same five categories.

### 8.10 Templates (team)
Three kinds of template: **issue, project, document**. Issue templates here included form-style templates (form fields) as well as plain ones. "Default issue template": pre-select a template, separately for issues created by team members and by non-members; form templates cannot be a default for members.

### 8.11 Triage
- Enable triage for the team (issues from outside members land in a triage inbox first), "Require explicit prioritization" before leaving triage.
- Triage responsibility: an action when a new issue enters triage (for example none, or assign someone/rotation, inferred).
- Triage rules (automatic processing and routing, "Add rule"), Triage loops (agent loops, count).
- Triage Intelligence: enable, sources (entire workspace or narrower), behaviour per suggestion kind (assignee, project, label, team, duplicate, related issue) set to Show, hide or auto-apply, plus free-text guidance.

### 8.12 Cycles
Enable cycles; duration (here 1 week), cooldown duration, start day, auto-create cycles (how many ahead), cycle automation: auto-add issues by status type (active issues and due date, started, completed), carry over unfinished work.

### 8.13 Automations (Workflow)
- Create issues by email: a team email address.
- Pull request and commit automations: move issue on draft PR open, PR or commit open, review request or activity, ready for merge, merge; "Branch-specific rules" for target branches.
- Auto-close: close parent when last sub-issue closes, close sub-issues when parent closes, auto-close stale issues after N months with a chosen resulting status.
- Auto-archive closed items and finished cycles after a period; a project archives after completion and all its issues archived.

### 8.14 Slack (team notifications)
Connect a channel for the team; toggles for: new project update, issue added to team, issue completed or canceled, issue changes status, comments on issues, issue added to triage. Slack project channels: auto-create (inherited from workspace).

### 8.15 AI & agents (team)
Team agents (guidance), Agent skills and connectors shared with the team, Project updates (customise how auto-written project updates read), Resolved thread summaries toggle. Team loops managed here.

### 8.16 Danger zone
Leave team, Retire team (read-only: blocks new and changed issues, keeps history), Delete team (30-day restoration window).

---

## 9. Observations that change Draqen's plan

Compared with `docs/review/linear-settings-parity.md` (rows referenced by number).

### 9.1 UNVERIFIED marks that can now be replaced by observations
- Row 1 Preferences: personal; settings listed in 1.1. Row 2 Profile: fields in 1.2. Row 3 Notifications: channels Desktop, Mobile, Email, Slack plus a priority inbox split (1.3). Row 4 Code & reviews: confirmed personal, with notification toggles and auto-move-to-started on branch copy (1.4). Row 5 Security & access: sessions, passkeys, personal API keys with scopes, commit signing key, authorised apps (1.5). Row 6 Connected accounts: Slack, calendar, notes tool, git host (1.6). Row 7 Agent personalization: personal guidance, suggested actions, skills, MCP connectors; so the "probably" can become fact and the row's "NOT planned" should be reconsidered.
- Rows 8 to 10: labels have groups; issue templates workspace and team scope; SLAs are enable plus automation rules by filter, not a per-team table (2.3).
- Row 13 Statuses (projects): projects have custom statuses in five fixed categories, teams may inherit or override; Draqen's fixed six statuses differ. Row 14 Updates: schedule, reminders, Slack channel confirmed.
- Row 15 and 16: AI settings, Triage Intelligence, Code Intelligence, Linear Code settings (3.1, 4.2).
- Row 20 Customer requests: statuses, tiers, revenue, default team routing, data-source sync, excluded domains (4.6). Row 22 Pulse: confirmed a feed of project and initiative updates plus workspace default and personal digest schedule (4.8). Row 24 Emojis: custom emoji upload confirmed. Row 25 to 29: integration facts in section 5; Google Sheets is a three-entity sync (issues, projects, initiatives), not a one-off export.
- Rows 30 to 32, 35, 38: Workspace fields, MCP connector allowlist, billing exist as described.
- Rows 43 to 58: menu entries confirmed; the help menu also holds BYOK, a status link and a community link.

### 9.2 Differences or gaps for Draqen
- **Loops** are a settings area with trusted trigger sources, repository access, spend tracking and per-team management. Check `09` covers: allowlist of trigger sources, webhook triggers, per-loop spend limits, and team-level loop permission.
- **Asks** is a submission channel (Slack and email) with templates, separate from internal members; check F13 and F14 cover anonymous or external submitters and per-address template and team routing.
- **Releases**: two pipeline kinds (continuous, scheduled with stages, target dates, freezes). Draqen has release or version concepts only partly; add a pipeline concept.
- **Pulse**: weekly or daily digest with workspace default and personal override. Draqen has only M2 at P3; this is small and worth lifting.
- **Initiative updates** share the project update model: schedule, reminders, Slack channel. Draqen F10 should reuse one update entity for both.
- **Project statuses**: Draqen's fixed six status set is narrower; consider categories with custom statuses per category and "inherit from workspace" at team level.
- **Issue statuses** use six categories including Triage and Duplicate under Canceled; check Draqen's categories match, including "issue ordering on status change".
- **Usage & limits**: spend limits at workspace, user and Loop level, and a usage explorer by team, feature, user. Only partly in Draqen.
- **Team automations** list: PR event to status mapping with branch-specific rules, auto-close of parents and sub-issues, stale auto-close, auto-archive. Verify F-series covers each, plus "detailed issue history" as an opt-in.
- **Triage Intelligence** has per-suggestion Show/Hide/auto-apply behaviour and a source scope; **triage rules and triage loops** are separate from intelligence.
- **Recurring issues, estimates options (zero, extended, count unestimated)** are per team.
- **Team templates have three kinds** (issue, project, document), form-style issue templates, and a default per audience (members, non-members).
- **Import** lists Jira, Asana, Shortcut, GitHub, Linear and a CLI importer: an importer from the same sources would be a competitive baseline.

### 9.3 Hierarchy facts
- Teams nest (parent and sub-teams); sub-teams inherit settings and workflows from the parent and roll up into the parent's views.
- Initiatives group projects; nesting of initiatives (sub-initiatives) is Enterprise-only. Initiatives can be workspace-level or team-led and are hidden from guests.
- Issue statuses and project statuses are both category-based with custom statuses within each category.
- Customer requests attach to issues and projects; new issues from a customer page route to a default team's triage or backlog.
- Cycles are per team, with timezone from the team.

### 9.4 Permission-scope facts
- Roles seen: Admin, Member, Guest. Workspace admins are automatically team owners.
- Workspace-level permission rows: invitations, team creation, workspace initiatives, workspace labels, workspace templates, pinned views, loops, agent guidance, API key creation, import and sync data. Values: All members or Only admins.
- Team-level permission rows: settings, labels, templates and recurring issues, pinned views, agent skills, loops, member management; plus team access (public to workspace or other) and restrict-membership. Workspace has "team permission defaults" that teams can only tighten (Enterprise-gated).
- Private teams exist (Slack and linkback behaviour treats private team issues specially: not unfurled, titles omitted, project updates not posted to Slack unless one non-private team).
- Guests: cannot see initiatives, can be blocked from agents, excluded from member-management rules.
- API keys have a permission scope and a team scope per key.

### 9.5 Plan gating seen (Business tier vs Enterprise)
Enterprise-only: SAML and SCIM, domain claiming, audit log, data warehouse sync, sub-initiatives, welcome message and announcements, restrict file uploads, HIPAA mode, team permission defaults, support-integration data minimisation. Useful for Draqen's own edition split (`16-editions-and-plans.md`).
