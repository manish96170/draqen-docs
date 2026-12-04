# UI: Admin / Integrations (Git, Slack, Teams, Email, Webhooks, API keys, Applications, MCP) (reviewed)

Tier: P, after first release (default, owner may change); see `README-ui-set.md` section 1b.

Pattern (N14 b, Nov 20): settings rows, source badges, draft/publish bar, entitlement locks and permission gates follow design-system 5.37 and `ui/admin.md` section 3; this spec lists only its differences. Full text slimming of the repeated parts is a follow-up (see `review/ui-design/RESOLUTION.md`).
Provenance: Nov 16 answers. Related: `12-api-conventions.md` sections 9 and 11, ADR-004, ADR-008, `09-automation-rules-and-loops.md`.

## 1. Integrations overview page
Cards per integration: status (connected/error/not set up), scope (workspace/team), last event, entitlement badge, "Configure". Credentials stored encrypted (`integrations.config_enc`, KMS key per stack), never returned by the API; rotate/disconnect buttons; every change audited.

## 2. Git (GitLab, GitHub, Bitbucket) (decided)
| Capability | Notes |
|---|---|
| Connect | OAuth app per workspace **or** access token; self-hosted provider URLs (GitLab on-prem, GitHub Enterprise, Bitbucket Server) with custom CA option |
| Provider webhooks | Draqen shows the webhook URL + secret to paste (or auto-registers via OAuth); signature verified; events: push, PR/MR opened/updated/merged/closed, review, checks/pipeline status |
| Repositories | Link repos to teams; per-repo branch naming format (`{key}-{slug}`), default target branch |
| Key linking | `DQ-123` found in branch name, PR/MR title/description or commit message links to the issue (case-insensitive, `lin123` style shorthand off by default) |
| PR + checks status | Issue shows PRs with state and CI/check result; gates can require `pr_merged` |
| Create branch | Button on issue creates branch via provider API (from default branch) and links it; copy-branch-name shortcut |
| Status mapping | Per team: PR opened -> In Review (Code Review), PR merged -> Code Merged etc., implemented as seeded rules (R4.5) |
| Safety | Mapping never moves an issue backwards unless configured; respects gates; actor shown as the integration |

## 3. Slack and Microsoft Teams (decided)
Capabilities: channel notifications, create issue from message (message action), link unfurl, slash commands (create/search/assign), two-way thread sync (thread <-> comments, internal vs external choice per mapping), DM notifications, intake channel (Asks-style), interactive buttons (assign, change status, set priority).
- **Routing rules (new requirement):** "post to channel(s) when text matches". Rule form: scope (team/project/type), **text conditions on title and description** with operators contains / not contains / starts with, combined with **ALL** (AND) or **ANY** (OR) across one or several words and across fields (e.g. title contains "refund" AND description contains "chargeback", or title contains any of [a, b, c]); plus the normal filter builder for other fields (priority, labels, customer...); target = one or more channels (Slack and Teams); message template with smart values; optional thread per issue; rate limit and dedupe (once per issue per rule). It is the same rule engine (trigger issue created/updated + "notify" action), exposed in a simple "Channel routing" page; stored as normal rules with owner and run history.
- Workspace connection via OAuth (Slack app, Teams app/bot); channel pickers; test message; per-user account linking for DMs and "create as me".
- Privacy: internal comments never posted to customer-shared channels (channel marked internal/external); Slack Connect channels flagged external.

## 4. Email (decided)
Outbound provider (SES, SMTP, SendGrid, Mailgun) with test send; **support addresses** mapped to team/issue type/template; inbound config via SES or IMAP with test fetch; **custom sender domain** with SPF/DKIM/DMARC guide and live verification status; **templates** per event and language with preview (smart values, branding); **bounce and complaint handling** with suppression list; **loop protection** (ignore auto-replies/`Auto-Submitted`, rate limit per sender, de-dupe by Message-ID); **email attachments** stored on the ticket (size/type limits, scan hook); thread matching by headers and `[DQ-123]` token.

## 5. Webhooks (outbound) (decided in conventions)
List/create/edit/disable, URL, resource types, team scope, secret reveal-once/rotate, **include internal data opt-in** (warning, permission `webhook.internal.enable`, audited), delivery log (status, attempts, response code, latency, redeliver button), auto-disable notice after failures, test event button, payload samples.

## 6. API keys, Applications, MCP
- **API keys:** personal (my account) and workspace-scoped (admin created, owned by an app user); scopes read/write/admin, team restriction, expiry (required by policy if set), last-used, rotate/revoke, shown once.
- **OAuth applications:** create app (name, redirect URIs, scopes, webhook settings), client id/secret, **actor authorization** (app acts as app user or on behalf of a user), revoke, third-party app approval list (admin must approve before users can authorise, as Linear).
- **MCP server:** enable/disable, endpoint URL, token management, tool allow-list per scope, usage log. Auth via OAuth or API key.
- Rate-limit usage panel (Linear-style headers: requests/cost used vs plan).

### 6a. Linear-parity additions (Added Nov 23 (batch 26, `review/linear-settings-parity.md`); proposals awaiting owner, not owner decisions.)
- **Naming.** The nav label is **Applications** (installed and approved third-party apps, Linear's name); the page is unchanged. Internal names (`oauth_apps`, `/admin/oauth-apps`, flag `f19.oauth`) do not change.
- **Asks = intake (historical proposed interpretation of the Nov 24 batch; Dec 4 2026: the internal-request design stays open, Q-ITSM-1, Q-ITSM-2, Q-ITSM-4; approved scope CAP-ITSM-2 unchanged).** Linear's Asks (Slack, email and web-form intake) were read, in the Nov 24 batch, as delivered by existing features (a proposed interpretation; whether they cover internal requests, and whether more units are needed, is not confirmed): email-to-ticket (F16), Slack and Teams create-from-message and channel routing (F20, `intake_sources kind='slack'`), customer portal `/portal/new` (F14, F16). Anonymous web forms stay deferred (`04-phases.md`). The settings shell entry **Asks** (Settings > Features > Asks, proposal awaiting owner) is one read-only overview of the intake sources a workspace has: email addresses, Slack and Teams channel routes and the portal form, each with its team and template, linking to the pages that edit them. It owns no data of its own.
- **MCP connectors (outbound, after first release).** Second tab of the MCP page: allow-listed outbound MCP servers that Loops and agents may call (name, https URL, auth kind, secret reference in the vault, per-connector tool allow-list, enable switch, test connection). Off by default; `F28-U48` to `U50`. Distinct from the MCP **server** above (inbound).
- **Google Sheets (after first release).** One-way scheduled sync of a saved view to a sheet (OAuth, token in the vault); off by default; F21-U41 to U43. Until then use view export (CSV, JSON, XLSX) or the read-only BI credentials (F23).
- **Contact, community, status links** are not integrations; see `ui/shell.md` 2.3.

## 7. API
`GET /v1/integrations`, `POST /v1/integrations/{type}/connect`, `POST /v1/integrations/{id}/test`, `DELETE /v1/integrations/{id}`, `GET/POST /v1/channel-routes`, `GET/POST /v1/email/addresses`, `POST /v1/email/domains/verify`, `GET/POST /v1/webhooks`, `GET /v1/webhooks/{id}/deliveries`, `POST /v1/webhooks/{id}/redeliver`, `GET/POST /v1/api-keys`, `GET/POST /v1/oauth-apps`, `GET/PATCH /v1/mcp`.

## 8. Decisions (Nov 16)
Create-PR/MR deferred; Slack/Teams thread sync posts external comments only by default, internal opt-in per mapping. Status: **reviewed**.

## 9. Added Nov 17
- **Banned scope:** when the API returns `account_banned` (conventions section 15), webhooks, integrations, API keys and OAuth applications pages show a banner "Account banned: integrations are paused", all create/edit/test actions are disabled, nothing is deleted, and deliveries resume after unban. The full-page ban screen (F25 U35) replaces the page when the whole workspace is banned.
- **IP allow-list switch:** API keys page (admin) shows a toggle "Apply the IP allow-list to API keys and OAuth tokens" (`security.ip_allowlist_applies_to_tokens`, default on). Turning it off opens a warning dialog and is audited.
- **MCP:** Dynamic Client Registration toggle is off by default; enabling it shows that new clients wait for admin approval.
- **Docs:** API reference and guides are public; the interactive explorer link requires login.

**Data access:** `ui/data-access.md`. This page differs: admin saves are online-only (not queued); the effective value and source come from the response.
