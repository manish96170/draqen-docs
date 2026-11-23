# Linear deep dive (from official docs)

Source: https://linear.app/llms.txt and linked `.md` pages, read Nov 2026.

## Concept model (we mirror this)
Workspace > Teams (private teams, sub-teams that inherit workflow/cycles/labels) > Issues (parent/sub-issues, relations, templates) ; Projects (milestones, priority, status, labels, dependencies, updates, templates) ; Initiatives (parent/sub-initiatives; Jira equivalent: the Initiative level of Jira Plans above Epic, not the Epic, see `glossary.md`) ; Cycles (repeating, automatic) ; Views (custom views, board/list/timeline layout, filters, display options) ; Releases ; Documents ; Inbox ; Pulse ; Dashboards and Insights (project graph, cycle graph).

## Intake
Triage (accept/decline/duplicate/snooze), **Asks** (intake from Slack, email, web forms), Customer Requests (Zendesk, Intercom, Salesforce, Gong, Front integrations).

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
