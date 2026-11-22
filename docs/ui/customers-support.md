# UI: Customers and Support agent workspace (reviewed)

Tier: P, after first release (default, owner may change); see `README-ui-set.md` section 1b.

Provenance: Nov 16 answers. Related: ADR-008, `ui/issue-detail.md`, `ui/inbox.md`, `11-data-model.md` 3.9, 3.13.

## 1. Customers (staff view, `/customers`)
| Feature (decided) | Behaviour |
|---|---|
| List | Name, tier, owner (account manager), open tickets, SLA health, ARR/revenue, last activity, health score; filter/group/saved views (entity type customers) |
| Detail | Tabs: Overview (properties, domains, notes), Contacts (customer admins/users, invite, roles), Tickets (issue list scoped), Requests, Projects linked (these links drive per-customer roadmap shares: a roadmap link restricted to this customer shows only its linked projects), SLA and contract, Activity, Settings (visibility mode/filter, hide label, assignee display) |
| Requests | Capture feedback/needs: body, source (email, call note, Slack, API), linked issues; **demand count** per issue |
| Tiers and contracts | Tier names configurable; contract fields (start/end, plan, ARR); SLA policy and business-hours calendar per customer or tier |
| Demand ranking | Issue lists sortable/groupable by number of customers/requests or summed revenue; "top requested" widget |
| Health score | Configurable score from signals (open escalations, SLA breaches, CSAT, ticket volume trend); shown as badge; weights in settings |
| Merge | Merge duplicate customers (contacts, tickets, requests move; audited, reversible 7 days) |
| Import / CRM | CSV import with mapping; connector interface for CRM sync (Salesforce/HubSpot later), `external_refs` |

Customer admins (portal) invite customer users only, on verified domains of their organisation (instance superadmin may lift via `customers.invite_any_domain`). Customer organisations are not shared by cross-company grants: a granted issue shows no customer chip to the other company.
Permissions: `customer.read`, `customer.edit`, `customer.merge`, revenue fields behind `customer.financial.read`.

## 2. Support agent workspace (decided; extends Support queue tab)
Route `/support/queue` (ticket workspace `/support/ticket/:id`). Layout: left queue, centre ticket (issue detail with conversation emphasis), right **customer context** panel.
| Feature | Behaviour |
|---|---|
| SLA queue | Columns: SLA countdown (first response / resolution, paused indicator), status, priority, customer, assignee, last customer reply, channel; views: Unassigned, Mine, Breaching soon, Waiting on customer, All |
| Claim | One-key claim (`I` assign to me), "claim next" button; round-robin/auto-assign by rule optional |
| Collision warning | Presence/typing indicator on a ticket; warning when another agent is composing or replied within N seconds; send anyway option |
| Sender name | Customer emails go out from the support address/team name by default; staff first names ("Maria from Acme Support") can be enabled per team or project (`service_desk.email.sender_name_mode`: `address` / `agent_first_name`); the composer shows the resolved From line; forced to the address form when the customer hides assignee names |
| Agent composer | External reply vs internal note toggle (default external), canned responses (`/`, or `Mod+Shift+Space` then `R`), merge fields, translate-my-reply preview (O4), attachments, send & set status (e.g. Send & Resolve `Mod+Enter` variants), follow-up reminder |
| Merge tickets | Merge into another ticket (conversation/attachments/subscribers combine, source closed as duplicate with link, undo window) |
| CSAT results | Per team/agent/period: response rate, score, comments, drill to tickets; CSAT survey default off, enabled per workspace or team |
| Macros | Named action bundles: canned reply + field changes + status + assignee + labels in one click; admin- and personal-owned; usage stats |
| SLA reporting | Cancelled tickets are excluded from SLA compliance by default; setting `sla.cancelled_in_compliance` includes them (labelled in reports) |
| Chat replies | Slack/Teams thread replies become internal comments; a message starting `#internal` is internal, `#customer` or `#external` posts an external comment (staff only, link must allow external replies; otherwise internal with a notice) |
| Customer context | Customer card (tier, SLA, health), contact history, recent tickets, open requests, notes, linked projects, internal flags |

Realtime: the queue is a local query over synced issues and the open conversation uses the `issue:<id>`/`thread` push channels when push is effective, else the poll (ADR-012, F17 RULE-42); presence uses lightweight heartbeat endpoint (`POST /v1/presence`, expires in 30 s).

## 3. Admin configuration pieces (belong to team settings, listed for completeness)
SLA policies and calendars, canned responses library (shared/personal, categories, per-language), macros, CSAT survey templates, tier definitions, health score weights, queue views.

## 4. API
`/v1/customers` (+contacts, requests, notes, merge), `/v1/customer-requests`, `/v1/tickets/queue?view=`, `/v1/presence`, `/v1/canned-responses`, `/v1/macros` and `POST /v1/issues/{id}/macros/{id}/run`, `/v1/csat/results`, `/v1/issues/{id}/merge`.

## 5. Decisions (Nov 16)
CSAT sent by email link and in-ticket prompt (1-5 stars + comment, after Resolved with a delay setting). Presence via polling heartbeat is acceptable in Lambda-only mode. Status: **reviewed**.

## 6. Decisions (Nov 17)
D-F16-2 sender name per team/project; D-F15-1 cancelled tickets excluded from compliance unless `sla.cancelled_in_compliance`; D-F20-2 chat reply visibility tags; D-F14-7 invite domain enforcement; D-F10-3 roadmap share by linked projects. Status: **reviewed**.

**Data access:** `ui/data-access.md`. This page differs: Synced/windowed: Issue (windowed, support teams), Member, Status, Team. On demand: Customer (windowed, optional), customer requests, canned responses, macros, CSAT via RTK Query; presence via `POST /v1/presence` heartbeat. Mutations: reply, internal note, merge, status and assignee change and macro run are online (not queued). Server fallback: `serverQuery` for the queue outside local scope.
