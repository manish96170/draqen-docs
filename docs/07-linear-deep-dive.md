# Linear deep dive (from official docs)

Source: https://linear.app/llms.txt and linked `.md` pages, read Nov 2026.

## Concept model (we mirror this)
Workspace > Teams (private teams, sub-teams that inherit workflow/cycles/labels) > Issues (parent/sub-issues, relations, templates) ; Projects (milestones, priority, status, labels, dependencies, updates, templates) ; Initiatives (parent/sub-initiatives; Jira equivalent: the Initiative level of Jira Plans above Epic, not the Epic, see `glossary.md`) ; Cycles (repeating, automatic) ; Views (custom views, board/list/timeline layout, filters, display options) ; Releases ; Documents ; Inbox ; Pulse ; Dashboards and Insights (project graph, cycle graph).

## Intake
Triage (accept/decline/duplicate/snooze), **Asks** (intake from Slack, email, web forms), Customer Requests (Zendesk, Intercom, Salesforce, Gong, Front integrations).

**Asks, Triage and on-call (official Linear documentation, accessed Dec 4 2026; Native (documented) unless stated).** Asks (`https://linear.app/docs/linear-asks`, "Linear Asks"; Business and Enterprise plans) is documented as intake for internal requests (including IT and support requests such as hardware and access) through Slack, email and web forms; each Ask becomes an issue that normally starts in the team's triage (default team templates can override the triage status); templates standardise intake and web forms are Enterprise only (`.../linear-asks-slack`, `.../linear-asks-email`, `.../linear-asks-web-forms`). Triage (`https://linear.app/docs/triage`, "Triage") documents rules (conditions to actions, evaluated top down), Triage Intelligence (AI suggestions for assignee, label, duplicates), and **triage responsibility**: fixed member list, automatic assignment that rotates in turn, skipping inactive members, members without team access and members who are out of office, without balancing workload. The same page states that PagerDuty, OpsGenie, Rootly or incident.io schedules can optionally be connected to drive the rotation of first responders (**Integration**: the schedule source is external; the rotation and responsibility feature is native), and that other providers can use an open API. PagerDuty and OpsGenie also have official Linear-crafted triage-responsibility pages (`.../integrations/pagerduty-triage`, `.../opsgenie-triage`), and incident.io and Rootly have their own integration pages (`https://linear.app/integrations/incident-io`, `.../rootly`): incident.io describes synchronised updates, and Rootly creates issues and sub-issues for incidents and action items and marks the issue Done when the incident resolves (**Integration**). No official Linear documentation page was found for incident management, problem management, change management, CMDB, IT asset management, a service catalogue or an on-call platform: those are **Not verified** as Linear native capabilities (absence of a page is not proof of absence). Draqen consequence: `00-vision.md` (ITSM boundary, Owner-approved, Dec 4 2026).

## AI and automation (new vs our first catalog)
- **Linear Agent** (chat with Cmd/Ctrl+J), Code Intelligence, cloud coding agent, **Triage Intelligence**, agent platform (third-party agents with Agent Interaction Guidelines), MCP server and MCP connectors.
- **Loops** (the feature we discussed): see `09-automation-rules-and-loops.md`.
- Billing via **AI credits**; usage and limits page.

## Workspace management
Login methods, SAML, SCIM, roles, audit log, security settings (who can manage loops/templates), third-party app approvals, export, billing, importers (Jira, GitHub, Asana, Shortcut, Linear-to-Linear, CLI).

## Developer platform
GraphQL API, TypeScript SDK, webhooks, OAuth 2.0 (incl. actor authorization, app manifests), attachments, file upload, `linear.new` URL to pre-fill issue creation (params in URL).

## Features to add to our catalog
See additions section at the bottom of `02-feature-catalog.md`.

## Linear quality bar we must match
Instant UI (optimistic), keyboard everywhere, command menu with prefix search (`i `, `p `, `u `, `t `, `l `, `f `, `d `), undo (Cmd+Z) for delete/move, search shorthand (`lin123`), 500-result cap, filters via `@` mentions, saved views from any filter (Alt+V), custom themes.
