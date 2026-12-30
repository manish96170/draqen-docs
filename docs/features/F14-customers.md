# F14 Customers (customers, contacts, domains, requests and demand, tiers, health, merge, import/CRM, visibility, currency, customer shell)

Status: draft for build. Conventions: `features/_CONVENTIONS-v2.md`. Owner module: `internal/customers` (module tag `desk`, stream 7 of `18-parallel-build-plan.md`). Written against `data-model/05-service-desk.md` v0.4 (tables 3.1 to 3.10, section 7), `data-model/01` (3.8 `domain_join_rules`, 3.9 `workspace_members`, 3.27 `issue_shares`), `data-model/03` (settings 3.29.1), `catalogs/events.md` 3.13 + `addenda/05-events.md` + `addenda/F14-events.md`, `catalogs/permissions.md` 2.10 + `addenda/F14-permissions.md`.

## 1. Summary and scope

### 1.1 What this feature is
Everything about **customer organisations** in a workspace: the staff area (`/customers`), the data and rules behind it, and the **customer-facing shell** (My tickets, New ticket, Knowledge base, Organisation, Profile) with the behaviour of the customer ticket page. The support queue, SLA engine, canned responses, macros, CSAT and the email pipeline are other features; F14 supplies them the customer data they consume (`ResolveByEmail`, `SLABinding`, `CustomerScope`, health badge, customer context panel data).

### 1.2 In scope (launch = all of it unless marked)
| # | Area | Source |
|---|---|---|
| 1 | Customers list (filter, group, sort, saved views of entity type `customer`, keyset pagination) and detail with tabs Overview, Contacts, Tickets, Requests, Projects, SLA and contract, Activity, Settings | `ui/customers-support.md` section 1 |
| 2 | Contacts (**one organisation per contact**), stub users, invitation, customer-admin role, move contact between customers (staff) | 05 3.5, D-sd-1 |
| 3 | Domains: sender-domain mapping (`customer_domains`), DNS/attestation verification, auto-join rules through 01 `domain_join_rules` | 05 3.4, R14, D-sd-16 |
| 4 | Customer requests (feedback capture, sources, state), link to issues, **demand** counts and revenue, ranking, "top requested" | 05 3.6, 3.7 |
| 5 | Tiers and contracts (tier CRUD, contract fields, SLA policy/calendar pins) | 05 3.1, 3.2 |
| 6 | Health score: config, nightly + event-driven calculation, explain, badge | 05 3.3, 3.2.2 |
| 7 | Merge duplicates (job, audited, reversible `customer_merge.undo_days` = 7 days default, finalize) | 05 3.9, 3.10 |
| 8 | CSV import (customers and contacts) and the **CRM connector interface**; public batch upsert; `external_refs` | `ui/customers-support.md`, 12 section 14 |
| 9 | Customer visibility: mode (`org`/`own`), hide label, per-customer filter AST, assignee display, `customers.show_*` toggles per workspace and team, preview and recompute | 05 section 7, R8.3 |
| 10 | Currency conversion: workspace currency, admin rate table, ARR base amounts, demand revenue | P05.3, D-sd-9 |
| 11 | Customer-facing shell and customer ticket page behaviour; customer admin features (own org members, approvals) | `ui/shell.md` 4, `ui/issue-detail.md` 7, `ui/issue-create.md` 7 |
| 12 | Counters (`open_issue_count`, `breached_open_count`, `last_activity_at`) and nightly reconcile | 05 3.2 |

### 1.3 Out of scope (owned elsewhere, only interfaces here)
Support queue and agent workspace (F-service-desk queue), SLA engine and policy admin (`sla`), CSAT surveys and results, email inbound/outbound pipeline (we only provide sender resolution), canned responses, macros, issue create/detail internals and field config (issues feature; the customer page is the same component with a customer projection), KB content and search (KB feature; the shell links to it), auth realms and invitation internals (01), generic import wizard engine (06; F14 supplies the entity adapters), Salesforce/HubSpot adapters (post-launch, interface only), webhooks delivery (06), restricted-issue (security level) predicate (S1/01/02).

### 1.4 Launch scope vs later
Launch: items 1 to 12, CSV + API batch-upsert **and native Salesforce and HubSpot connectors** (D-F14-5, answered batch 8; all behind the one `Upserter`). Later: customer portal on a custom domain (branding), multi-org contacts (D-sd-1 chose one org), health history sparkline, per-customer SLA reports (04).

**Release boundary (Stage 1 review).** F14 is the customers part of the owner-confirmed long-term capability "full customer service desk" (owner brief of Stage 1, Dec 4 2026): F14 customers and shell, F15 SLA policies, calendars and clock engine, F16 agent desk and email channel, F13 knowledge base. In `04-phases.md`, customers, intake, SLA, canned responses, the email channel and customer visibility are Phase 1 and business-hours calendars, CSAT and the knowledge base are Phase 2; these are build waves of one launch, and the counted first-release units cover F14 to F16. The public KB site and customer-portal pages are deferred from the *embedded* first release (ANS N20, F26 9.4); that is a deferral, not a cancellation. This feature covers **external customer support tickets** only. Internal workplace and IT requests (the Linear Asks equivalent) are a distinct concept in the owner-approved parity scope (Owner-approved, Dec 4 2026, CAP-ITSM-1); they are not customer tickets; an internal request is an issue in triage reusing the workflow, the issue key and the F16 intake sources (owner-approved Dec 5 2026, batch 44, B44-16); whether it ever references a customer record, and its SLA applicability, are Missing specification (owner questions; their detailed requirements are also Missing specification; see F09 and `00-vision.md`). Separate native ITSM modules (incident, problem, change, CMDB, IT asset management, full service catalogue, enterprise on-call platform) are an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026). Customer tiers (G2) and Asks (G6, the internal-request intake, not a customer feature) are listed in the catalogue but not in a phase of `04-phases.md`: scheduling is not stated there (Not verified).

### 1.5 Entitlements
Everything staff-side requires entitlement `customers` (Pro and above; Free has none, `16-editions-and-plans.md`). Limit `customers.max` (proposal Pro 100, Plus 1000, Enterprise unlimited): creation beyond it returns `402 entitlement_required` with `feature: "customers.max"`. The customer shell itself needs `service_desk` on at least one team (`/v1/me/navigation` hides "New ticket" otherwise).

## 2. Dependencies

### 2.1 Interfaces consumed
Signatures are assumptions on other units' public Go packages; where a unit does not yet publish one, it is listed under section 14 or in 3.4 as a request.

| From | Interface | Used for |
|---|---|---|
| 01 identity | `identity.CreateStub(ctx, tx, ws, email, name string, customerID *uuid.UUID) (userID uuid.UUID, err error)` | contacts from email/import |
| 01 | `identity.SetMemberCustomer(ctx, tx, ws, userID uuid.UUID, customerID *uuid.UUID) error` (S8) | link contact/move/merge; mirrors `workspace_members.customer_id` in the same transaction |
| 01 | `identity.InviteCustomerMember(ctx, tx, ws uuid.UUID, in InviteCustomerIn) (invID uuid.UUID, err error)` with `{CustomerID, Email, Name, RoleKey enum(customer_admin,customer_user), InvitedBy}`; returns `seat_limit_reached` (402) | invites by staff and customer admins |
| 01 | `identity.AssignCustomerRole(ctx, tx, ws, userID, customerID uuid.UUID, roleKey string) error` and `RevokeCustomerRole(...)` (`role_assignments` scope `customer`) | customer admin flag |
| 01 | `identity.UpsertDomainJoinRule(ctx, tx, ws uuid.UUID, in DomainJoinRuleIn) (ruleID uuid.UUID, err error)` / `DeleteDomainJoinRule` / `ListDomainJoinRules(ws, customerID)` | auto-join (modes `match_only`, `approval`, `auto_join`) |
| 01 | `identity.ListPendingMembers(ctx, ws, customerID)` and `identity.DecidePendingMember(ctx, tx, ws, userID uuid.UUID, approve bool, decidedBy uuid.UUID)` | customer admin approvals |
| 01 | `identity.CustomerAdminLimits(ctx, ws, customerID) (Limits, error)` (`{MaxInvitesPerDay int, MaxMembers int, CanPromote bool}` from `security_policy`) | customer admin guardrails |
| 01 | `identity.IsFreeMailDomain(domain string) bool` (deny-list, same as 01) | domain validation |
| 01 authz | `authz.Can(ctx, actor, atom, scope) error`, `authz.CustomerScope(ctx, actor) (CustomerScope, error)` is **provided by F14** (see 2.2) | all handlers |
| 02 issues | `issues.port.Query(ctx, actor, q IssueQuery) (Page[IssueRow], error)` (applies `VisibleIssues` for customer actors) | customer tickets tab, `/me/tickets`, demand lists |
| 02 | `issues.port.PublishDenormalised(ctx, tx, ws uuid.UUID, issueIDs []uuid.UUID, fields []string) error` (emits sync change packets for `demand_*` columns without bumping `issues.version`) | demand rollup |
| 02 | `issues.port.RepointCustomer(ctx, tx, ws, from, to uuid.UUID, batch int, afterID uuid.UUID) (moved []uuid.UUID, next uuid.UUID, err error)` | merge (issue reporter org), undo takes explicit ids: `issues.port.SetCustomerForIDs(ctx, tx, ws, ids []uuid.UUID, to uuid.UUID) error` |
| 02 | table columns `issues.customer_id, visibility, status_category, sla_state, demand_*, reporter_id, last_customer_reply_at` | see 3.2 |
| 03 settings | `settings.Get(ctx, ws, key string, scope Scope) (SettingValue, error)`, `settings.Set(ctx, tx, ws, key string, scope Scope, v any, by uuid.UUID) error`, `settings.Effective(ctx, ws, key string, teamID *uuid.UUID) (any, source string)` | visibility defaults, display toggles, currency/rates |
| 03 | `fieldconfig.CustomerForm(ctx, ws, teamID, typeID uuid.UUID) ([]FieldSpec, error)` (effective fields where `customer_visible` and `customer_editable`) | New ticket form |
| 04 | `saved_views` with `entity_type='customer'` (system key `customers.all`, `customers.mine`, `customers.at_risk`), `views.Compile(entity, filterAST) (sql, args)` | list filters; F14 registers the customer field whitelist (3.5) |
| 05 other units | `sla.ResolveBinding(ctx, ws, customerID) (SLABinding, error)` (effective policy/calendar and source); event `sla.rebase_customer` job kind | SLA tab; tier change |
| 05 other units | `csat.AverageForCustomer(ctx, ws, customerID, since time.Time) (avg float64, n int, err error)` | health signal |
| 06 | `jobs.Enqueue(ctx, tx, kind string, payload any, opts JobOpts) error` (`opts.DedupeKey`, `opts.Delay`), `outbox.Emit(ctx, tx, evt Event) error`, `audit.Log(ctx, tx, AuditEntry) error`, `entitlements.Check(ctx, ws, key string) error`, `entitlements.Limit(ctx, ws, key string) (int, error)` | all |
| 06 | `importer.RegisterEntity(kind string, a EntityImporter)` with `EntityImporter{Validate(row, mapping) []RowError; Apply(ctx, tx, batch []Row, opts ApplyOpts) (ApplyResult, error)}` and `external_refs` kinds `customer`, `customer_contact`, `customer_request` | CSV import adapters |
| 06 | `sync_connectors` row type `crm` (request R-F14-5 in 3.4) | connector registry |
| KB | `GET /v1/kb/search`, `GET /v1/kb/articles` (audience customers) | shell KB item and deflection (UI only) |
| CSAT | `GET /v1/issues/{id}/csat-prompt`, `POST /v1/csat/responses` | customer ticket page prompt (UI only) |

### 2.2 Interfaces provided
```go
package customers // internal/customers/service.go

type Service interface {
    // Reads (cached per request; tenant from ctx)
    Get(ctx context.Context, idOrSlug string) (*Customer, error)
    GetMany(ctx context.Context, ids []uuid.UUID) (map[uuid.UUID]*CustomerLite, error)

    // Email channel (05 6.4 step 6): contact by lower(email), else verified/known customer_domains match.
    ResolveByEmail(ctx context.Context, email string) (Resolution, error)
    // 01 Q-3: join rules may only use verified domains of the same customer.
    IsDomainVerified(ctx context.Context, customerID uuid.UUID, domain string) (bool, error)

    // Visibility inputs, produced once per request for customer-type actors (05 7.1).
    CustomerScope(ctx context.Context, actor authz.Actor) (CustomerScope, error)
    // Effective assignee display: customer.assignee_display > team setting > workspace setting > "team".
    EffectiveDisplay(ctx context.Context, customerID *uuid.UUID, teamID uuid.UUID) (DisplaySettings, error)

    // SLA (05 4.9): pins only; resolution lives in package sla.
    SLAPins(ctx context.Context, customerID uuid.UUID) (policyID, calendarID *uuid.UUID, tierID *uuid.UUID, err error)

    // Currency
    ToWorkspaceCurrency(ctx context.Context, cents int64, ccy string) (out int64, ok bool, err error)
    FxVersion(ctx context.Context) (string, error)

    // Demand (called inside the caller's tx)
    RecomputeDemand(ctx context.Context, tx pgx.Tx, issueIDs []uuid.UUID) error

    // Merge hooks used by the issues service when tickets are merged (issue.merged moves request links).
    MoveRequestLinks(ctx context.Context, tx pgx.Tx, fromIssue, toIssue uuid.UUID) error
}

type Resolution struct {
    CustomerID *uuid.UUID; ContactID *uuid.UUID; UserID *uuid.UUID
    CreateContact bool          // domain says create_contacts_from_email
    Method string               // "contact" | "domain" | "none"
}

type CustomerScope struct {
    UserID uuid.UUID; CustomerID *uuid.UUID
    Mode string                  // "org" | "own" (forced "own" when CustomerID == nil)
    HideLabelIDs []uuid.UUID     // label + children
    FilterAST json.RawMessage; FilterVersion int // compiled by search module, cache key (customer_id, filter_version)
}
```
Events emitted: section 5. REST: section 4. Store entities (client): section 9.

### 2.3 Dependency order for parallel work
F14 backend units only need 01 (membership), 02 (issues columns) and 06 (jobs/outbox) **interfaces**; with the mocks in unit U-02 the UI units and the backend units run in parallel (section 10).

## 3. Data

### 3.1 Tables used (all owned by `05-service-desk.md`; none redefined)
| Table | 05 section | F14 usage |
|---|---|---|
| `customer_tiers` | 3.1 | tier CRUD |
| `customers` | 3.2 (+3.2.1 visibility filter, 3.2.2 health signals) | all |
| `customer_health_configs` | 3.3 | health config |
| `customer_domains` | 3.4 | sender-domain mapping, verification |
| `customer_contacts` | 3.5 | contacts |
| `customer_requests`, `customer_request_issues` | 3.6, 3.7 | requests, demand |
| `customer_notes` | 3.8 | notes |
| `customer_merges`, `customer_merge_items` | 3.9, 3.10 | merge |
| `domain_join_rules`, `workspace_members`, `role_assignments`, `issue_shares`, `invitations` | 01 3.8, 3.9, 3.16, 3.27, 3.10 | written only through the 01 API (never direct SQL) |
| `issues` | 02 | read `customer_id, visibility, status_category, sla_state, reporter_id`; write only `demand_request_count, demand_customer_count, demand_revenue_cents` |
| `issue_sla`, `csat_responses` | 05 4.12, 5.8 | read for health signals |
| `settings` | 03 | `customers.*`, `service_desk.show_assignee_to_customers`, `customer_merge.undo_days` |
| `import_jobs`, `external_refs`, `jobs`, `outbox`, `audit_log` | 06/02 | import, CRM ids, async |
| `customer_events` (event store named in the catalogue) | 06 events | Activity tab |

### 3.2 Columns relied on (verified against the owner files)
`customers`: all columns of 05 3.2 including `visibility_mode`, `visibility_filter`, `visibility_filter_version`, `hide_label_id`, `assignee_display`, `health_*`, `open_issue_count`, `breached_open_count`, `last_activity_at`, `merged_into_customer_id`, `origin*`, `version`, `archived_at`, `deleted_at`, `search`.
`customer_contacts.status` values `active|invited|disabled`; `source` values `manual|invite|email|import|auto_join|crm`.
`issues` (02, R5 names): `customer_id`, `visibility` (`internal|customer_shared`), `status_category`, `sla_state`, `reporter_id`, `demand_request_count`, `demand_customer_count`, `demand_revenue_cents`.

### 3.3 Settings used (03 registry spelling; this wins over older `customer.*` spellings in 05 prose)
| Key | Type, default | Scopes | Written by F14 |
|---|---|---|---|
| `customers.visibility_mode` | `org`\|`own`, `org` | workspace (team scope exists but is **ignored by predicates**, D-sd-17) | `PUT /v1/customers/display-settings` |
| `customers.hide_label_id` | uuid or null | workspace | same |
| `service_desk.show_assignee_to_customers` | `names`\|`team`\|`hidden`, `team` | workspace, team | same |
| `customers.show_labels` / `show_components` / `show_sla_due` | bool, false | workspace, team | same |
| `customers.show_priority` / `show_issue_type` | bool, true | workspace, team | same |
| `customers.currency` | ISO 4217, `USD` | workspace | `PUT /v1/customers/fx-rates` |
| `customers.fx_rates` | `{"v":1,"base":"USD","rates":{"EUR":0.92},"as_of":"2026-11-01"}` | workspace | same |
| `customer_merge.undo_days` | int 1..30, 7 | workspace | read only (03 settings UI) |

### 3.4 Requests to other domains (new columns, tables, indexes; never redefined here)
| # | To | Request | Reason |
|---|---|---|---|
| R-F14-1 | 05 `customers` | add `arr_base_cents bigint null` (ARR converted to the workspace currency) and `arr_base_fx_version text null`; replace index `(workspace_id, arr_cents desc nulls last, id)` by `(workspace_id, arr_base_cents desc nulls last, id) WHERE deleted_at IS NULL`. Maintained by the service in the same transaction as `arr_cents`/`currency` writes and by job `customer.arr_rebase` | sorting and summing mixed currencies correctly; list p95 |
| R-F14-2 | 05 `customers` | add index `(workspace_id, lower(name), id) WHERE deleted_at IS NULL AND merged_into_customer_id IS NULL` (default sort name) and `(workspace_id, status, id) WHERE deleted_at IS NULL` | list default order |
| R-F14-3 | 05 `customer_merges` | extend `state` check to `running`, `merged`, `undoing`, `undone`, `finalized`, `failed`; add `error text null`, `progress jsonb not null default '{}'` (`{"v":1,"by_entity":{"contact":{"total":12,"done":12}}}`) | merge is a multi-batch job, the row must exist while running |
| R-F14-4 | 05 `customer_merge_items` | extend `entity_type` check by `project_link`, `csat_survey`, `external_ref`, `csat_response` | everything carrying a customer id must be repointed and reversible |
| R-F14-5 | 06 `sync_connectors` | allow `system in ('salesforce','hubspot','generic_crm')`, `entity_scope text` in (`issues`,`customers`) default `issues`; add `schedule_cron text`, `conflict_policy text` (`crm_wins|draqen_wins|newest_wins|field_owner`, default `field_owner`), `mapping_version int`, `last_error jsonb` | CRM connector rows (native at launch) |
| R-F14-6 | 06 `feature_registry` | entitlement keys `crm_salesforce`, `crm_hubspot` (default Plus and Enterprise, per `16-editions-and-plans.md`); instance setting `integrations.crm.enabled` default true | connector gating |
| R-F14-6 | 05 new table `customer_projects` (defined here, owner 05) | see DDL below; events `customer.project_linked|unlinked` already in the catalogue | "Projects linked" tab |
| R-F14-7 | 05 `customer_health_configs` | add `signal_params jsonb not null default '{"v":1,"open_escalations":{"bad_at":5},"sla_breaches":{"bad_at":10},"csat":{"min_responses":3},"ticket_volume_trend":{"bad_at":1.0}}'` | normalisation constants are admin-tunable, schema in 8.3 |
| R-F14-8 | 02 `issues` | index `ix_issues_cust_cat (workspace_id, customer_id, status_category) WHERE deleted_at IS NULL AND customer_id IS NOT NULL` | counters refresh and customer ticket counts |
| R-F14-9 | 05 `customer_contacts` | add `invited_at timestamptz null`, `invitation_id uuid null` (no FK; 01 `invitations` is not a tenant parent for this) | show "invited, resend" state |
| R-F14-10 | 01 | expose the functions in 2.1 (`SetMemberCustomer`, `InviteCustomerMember`, `DecidePendingMember`, `CustomerAdminLimits`, `ListPendingMembers`, `UpsertDomainJoinRule`) | contract only |

DDL for R-F14-6 (module `service_desk`, standard columns and RLS per 05 section 0):
```sql
CREATE TABLE customer_projects (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  customer_id uuid NOT NULL,
  project_id uuid NOT NULL,
  linked_by_id uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, customer_id, project_id),
  FOREIGN KEY (workspace_id, customer_id) REFERENCES customers(workspace_id, id),
  FOREIGN KEY (workspace_id, project_id)  REFERENCES projects(workspace_id, id)
);
CREATE INDEX ON customer_projects (workspace_id, project_id);   -- project > customers chip, merge
ALTER TABLE customer_projects ENABLE ROW LEVEL SECURITY; ALTER TABLE customer_projects FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON customer_projects USING (workspace_id = current_setting('app.workspace_id')::uuid)
  WITH CHECK (workspace_id = current_setting('app.workspace_id')::uuid);
```

### 3.5 Migration ordering
F14 adds nothing before 05 migration 3 (`create_customers`) and 4 (`create_customer_requests_merges`). New F14 migrations in `db/migrations/service_desk/` run after 05 migration 4 and after 02's issues columns (05 migration 5):
1. `f14_001_customers_arr_base` (R-F14-1, R-F14-2, R-F14-9; backfill `arr_base_cents = arr_cents` where `currency` = workspace currency, else null, then job `customer.arr_rebase` once)
2. `f14_002_merge_states` (R-F14-3, R-F14-4)
3. `f14_003_customer_projects` (R-F14-6)
4. `f14_004_health_signal_params` (R-F14-7)
5. `f14_005_issue_index_cust_cat` (R-F14-8, `CREATE INDEX CONCURRENTLY`, non-transactional step)
All expand-only. Zero-downtime: new columns are nullable; code tolerates null `arr_base_cents` (falls back to on-the-fly conversion for display, excludes from sort).

### 3.6 Customer field whitelist for the list filter language (`entity_type='customer'`)
`name` (string comparators), `slug`, `status`, `tier.key`, `tier.id`, `owner.id` (`"me"` allowed), `owner.email`, `health_band`, `health_score`, `open_issue_count`, `breached_open_count`, `last_activity_at` (relative dates), `contract_end` (relative dates), `contract_plan`, `origin`, `domains.domain` (to-many `any`), `has_open_requests` (bool), `created_at`; **financial** (need `customer.financial.read`, else `403 forbidden`): `arr_cents`, `arr_base_cents`, `currency`, `contract_start`. Unknown field: `400 validation_failed` code `unknown_filter_field`. Max 20 leaf conditions, depth 4.

### 3.7 API contract (OpenAPI 3.1, file `contract/customers.yaml`)
Placed at the end of section 4.

## 4. API contract

### 4.1 Cross-cutting rules
- Path `{customer_id}` accepts UUID **or slug** (12 section 2). Static paths (`/customers/groups`, `/health-config`, `/fx-rates`, `/display-settings`, `/import`, `/batch-upsert`) win over `{customer_id}`; the router registers them first and slugs `groups, health-config, fx-rates, display-settings, import, batch-upsert` are reserved (slug generator appends `-1`).
- Writes: `PATCH` partial; `null` clears; `expected_version` in the body (customers, tiers, requests, health config) -> `409 conflict` with the current object; `Idempotency-Key` honoured 24 h on every POST/PATCH; responses `{ success, <entity>, last_sync_id }`.
- Pagination: `first` (default 50, max 250) + `after`; `{nodes, page_info}`; `?count=true` adds `total_count`.
- Errors: `application/problem+json`; codes `unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, entitlement_required, internal`. F14 endpoints never return `gate_failed` themselves; the customer shell calls issue endpoints (reopen, edit, comment) that do, and the shared problem schema is reused in the UI (section 9.8).
- Customer-type actors only reach the `/v1/me/*` endpoints, `GET /v1/customers/{own}` (projection `CustomerPublic`) and issue/KB endpoints; every other path returns `403 forbidden` before any query (member-type ceiling) and never `404`.
- Rate-limit cost per 12 section 8: 1 per returned object, 0.1 per scalar; batch-upsert 1 per item; import start cost 50; recompute endpoints cost 100 and are limited to 1 per minute per workspace (`429 ratelimited`).
- `x-permission`, `x-entitlement`, `x-audit`, `x-rate-cost` are vendor extensions used by the contract tests (section 11).

### 4.2 Endpoint table (summary; schemas in 4.3)
| Method | Path | Permission | Notes |
|---|---|---|---|
| GET | `/v1/customers` | `customer.read` | filter, `order_by`, keyset |
| POST | `/v1/customers` | `customer.create` | 201; default tier; limit `customers.max` |
| GET | `/v1/customers/groups` | `customer.read` | group counts by tier/owner/status/health_band |
| GET/PATCH/DELETE | `/v1/customers/{customer_id}` | `customer.read` / `customer.edit` / `customer.delete`; customer type `customer.org.read` | `include=` tier, owner, domains, sla_binding, financial |
| POST | `.../archive`, `.../restore` | `customer.edit` | |
| GET | `.../summary` | `customer.read` | counters, SLA health, demand, last activity |
| GET | `.../tickets` | `customer.read` + `issue.read` | staff view of the customer's issues |
| GET | `.../activity` | `customer.read` | `customer_events` feed |
| PATCH | `.../settings` | `customer.visibility.manage` | mode, filter, hide label, assignee display; audit security |
| POST | `.../settings/preview` | `customer.visibility.manage` | dry run |
| GET/POST | `.../contacts` | `customer.read` / `customer.contact.manage` | |
| PATCH/DELETE | `.../contacts/{contact_id}` | `customer.contact.manage` | |
| POST | `.../contacts/{contact_id}/invite`, `/move` | `customer.contact.manage` | |
| GET/POST | `.../domains`; DELETE `.../domains/{domain_id}`; POST `.../domains/{domain_id}/verify` | `customer.domain.manage` (read: `customer.read`) | audit security |
| GET/POST/PATCH/DELETE | `.../notes` | `customer.read` / `customer.note.manage` | internal only |
| GET/POST/DELETE | `.../projects` | `customer.read` / `customer.edit` + `project.read` (link and unlink) | link: `409 conflict` on a duplicate link, `422 project_link_limit` at 500 live links (RULE-76); unlink: `404 not_found` when the project is not linked (RULE-76) |
| GET | `.../requests` | `customer_request.read` | alias of `/v1/customer-requests?customer_id=` |
| GET | `.../health` | `customer.read` | explain |
| POST | `.../merge` | `customer.merge` | 202; job |
| GET | `/v1/customer-merges/{merge_id}` | `customer.merge` | progress |
| POST | `/v1/customer-merges/{merge_id}/undo` | `customer.merge` | 202 |
| CRUD | `/v1/customer-tiers` | `customer.read` / `customer.tier.manage` | archive needs `move_customers_to` |
| GET/PUT | `/v1/customers/health-config` | `customer.read` / `customer.health.manage` | |
| POST | `/v1/customers/health-config/recompute` | `customer.health.manage` | 202 |
| GET/PUT | `/v1/customers/fx-rates` | `customer.read` / `customer.tier.manage` | |
| GET/PUT | `/v1/customers/display-settings` | `customer.read` / `customer.visibility.manage` | workspace and team |
| POST/GET | `/v1/customers/import`, `/v1/customers/import/template` | `customer.import` | creates a 06 import job |
| POST | `/v1/customers/batch-upsert` | `customer.create` + `customer.edit` | max 250, CRM public path |
| CRUD | `/v1/customer-requests` | `customer_request.*` | |
| POST/DELETE | `/v1/customer-requests/{id}/issues[/{issue_id}]` | `customer_request.link` + `issue.update` | demand rollup |
| GET | `/v1/issues/{issue_id}/demand`, `/v1/demand/top-requested` | `customer_request.read` | revenue stripped without `customer.financial.read` |
| GET | `/v1/me/customer` | `customer.org.read` | |
| GET/POST/PATCH/DELETE | `/v1/me/customer/contacts[/{contact_id}]` | `customer.org.member.manage` | customer admins |
| GET/POST | `/v1/me/customer/pending-members[/{user_id}/approve\|reject]` | `customer.org.member.manage` | |
| GET | `/v1/me/tickets` | `issue.read` | customer shell list |
| GET | `/v1/me/ticket-form` | `issue.create` | New ticket page config |

### 4.3 Contract

```yaml
# contract/customers.yaml
openapi: 3.1.0
info: { title: Draqen customers API, version: 1.0.0 }
servers: [ { url: /v1 } ]
security: [ { bearer: [] } ]
tags: [ { name: customers }, { name: customer-requests }, { name: customer-admin }, { name: customer-shell } ]
paths:
  /customers:
    get:
      operationId: listCustomers
      tags: [customers]
      summary: List customers (keyset)
      x-permission: customer.read
      x-entitlement: customers
      x-rate-cost: "1 per object"
      parameters:
        - $ref: '#/components/parameters/First'
        - $ref: '#/components/parameters/After'
        - $ref: '#/components/parameters/Count'
        - { name: filter, in: query, schema: { type: string, description: URL-encoded JSON filter AST (3.6 whitelist) } }
        - { name: q, in: query, schema: { type: string, maxLength: 100 }, description: prefix/trigram name search }
        - { name: order_by, in: query, schema: { type: string, enum: [name, arr_base_cents, last_activity_at, open_issue_count, health_score, created_at], default: name } }
        - { name: order_dir, in: query, schema: { type: string, enum: [asc, desc], default: asc } }
        - { name: include_archived, in: query, schema: { type: boolean, default: false } }
        - { name: include, in: query, schema: { type: string }, description: "csv of tier,owner,financial" }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      operationId: createCustomer
      tags: [customers]
      x-permission: customer.create
      x-entitlement: customers
      x-audit: log
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerCreate' } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerEnvelope' } } } }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/groups:
    get:
      operationId: groupCustomers
      tags: [customers]
      x-permission: customer.read
      parameters:
        - { name: group_by, in: query, required: true, schema: { type: string, enum: [tier, owner, status, health_band] } }
        - { name: filter, in: query, schema: { type: string } }
      responses:
        '200':
          description: ok
          content: { application/json: { schema: { type: object, required: [groups], properties: { groups: { type: array, items: { type: object, required: [key, count], properties: { key: { type: [string, 'null'] }, label: { type: string }, count: { type: integer } } } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}:
    parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
    get:
      operationId: getCustomer
      tags: [customers]
      x-permission: "customer.read (staff) | customer.org.read (customer type, own org, projection CustomerPublic)"
      parameters: [ { name: include, in: query, schema: { type: string }, description: "csv of tier,owner,domains,sla_binding,financial" } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { oneOf: [ { $ref: '#/components/schemas/CustomerEnvelope' }, { $ref: '#/components/schemas/CustomerPublic' } ] } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        default: { $ref: '#/components/responses/Problem' }
    patch:
      operationId: updateCustomer
      tags: [customers]
      x-permission: "customer.edit; contract and revenue fields also customer.financial.edit"
      x-audit: "log; contract fields emit customer.contract_updated"
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerPatch' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerEnvelope' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      operationId: deleteCustomer
      tags: [customers]
      summary: Soft delete (purged after 30 days). Refused while active members exist.
      x-permission: customer.delete
      x-audit: security
      parameters: [ { name: confirm_name, in: query, required: true, schema: { type: string } } ]
      responses:
        '200': { description: deleted, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/archive:
    post:
      operationId: archiveCustomer
      tags: [customers]
      x-permission: customer.edit
      parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerEnvelope' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/restore:
    post:
      operationId: restoreCustomer
      tags: [customers]
      x-permission: customer.edit
      parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerEnvelope' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/summary:
    get:
      operationId: getCustomerSummary
      tags: [customers]
      x-permission: customer.read
      parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerSummary' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/tickets:
    get:
      operationId: listCustomerTickets
      tags: [customers]
      summary: Issues of this customer (staff view; all visibilities the staff may see)
      x-permission: "customer.read + issue.read"
      parameters:
        - { $ref: '#/components/parameters/CustomerId' }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: filter, in: query, schema: { type: string } }
        - { name: state, in: query, schema: { type: string, enum: [open, closed, all], default: open } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/IssuePageRef' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/activity:
    get:
      operationId: listCustomerActivity
      tags: [customers]
      x-permission: customer.read
      parameters: [ { $ref: '#/components/parameters/CustomerId' }, { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ActivityPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/settings:
    patch:
      operationId: updateCustomerSettings
      tags: [customers]
      summary: Visibility mode, filter, hide label, assignee display for one customer (null = inherit)
      x-permission: customer.visibility.manage
      x-audit: security
      parameters: [ { $ref: '#/components/parameters/CustomerId' }, { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerSettingsPatch' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerEnvelope' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        '422': { $ref: '#/components/responses/Problem' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/settings/preview:
    post:
      operationId: previewCustomerSettings
      tags: [customers]
      x-permission: customer.visibility.manage
      parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerSettingsPatch' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/SettingsPreview' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/contacts:
    parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
    get:
      operationId: listContacts
      tags: [customers]
      x-permission: customer.read
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: q, in: query, schema: { type: string } }
        - { name: status, in: query, schema: { type: string, enum: [active, invited, disabled] } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ContactPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      operationId: createContact
      tags: [customers]
      x-permission: customer.contact.manage
      x-audit: log
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ContactCreate' } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/ContactEnvelope' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/contacts/{contact_id}:
    parameters: [ { $ref: '#/components/parameters/CustomerId' }, { $ref: '#/components/parameters/ContactId' } ]
    patch:
      operationId: updateContact
      tags: [customers]
      x-permission: customer.contact.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ContactPatch' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ContactEnvelope' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      operationId: removeContact
      tags: [customers]
      summary: Archive the contact and detach the membership (membership customer_id set null; user stays)
      x-permission: customer.contact.manage
      x-audit: log
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/contacts/{contact_id}/invite:
    post:
      operationId: inviteContact
      tags: [customers]
      x-permission: customer.contact.manage
      parameters: [ { $ref: '#/components/parameters/CustomerId' }, { $ref: '#/components/parameters/ContactId' } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { role: { type: string, enum: [customer_admin, customer_user], default: customer_user } } } } } }
      responses:
        '202': { description: invitation sent, content: { application/json: { schema: { $ref: '#/components/schemas/ContactEnvelope' } } } }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/contacts/{contact_id}/move:
    post:
      operationId: moveContact
      tags: [customers]
      summary: Move a contact (and its membership) to another customer; one organisation per contact
      x-permission: customer.contact.manage
      x-audit: security
      parameters: [ { $ref: '#/components/parameters/CustomerId' }, { $ref: '#/components/parameters/ContactId' } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [to_customer_id], properties: { to_customer_id: { type: string, format: uuid } } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ContactEnvelope' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/domains:
    parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
    get:
      operationId: listDomains
      tags: [customers]
      x-permission: customer.read
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Domain' } } } } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      operationId: addDomain
      tags: [customers]
      x-permission: customer.domain.manage
      x-audit: security
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/DomainCreate' } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/Domain' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/domains/{domain_id}:
    delete:
      operationId: removeDomain
      tags: [customers]
      summary: Refused (409 domain_in_use) while an auto-join rule uses it unless remove_join_rule=true
      x-permission: customer.domain.manage
      x-audit: security
      parameters:
        - { $ref: '#/components/parameters/CustomerId' }
        - { name: domain_id, in: path, required: true, schema: { type: string, format: uuid } }
        - { name: remove_join_rule, in: query, schema: { type: boolean, default: false } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/domains/{domain_id}/verify:
    post:
      operationId: verifyDomain
      tags: [customers]
      x-permission: customer.domain.manage
      x-audit: security
      parameters:
        - { $ref: '#/components/parameters/CustomerId' }
        - { name: domain_id, in: path, required: true, schema: { type: string, format: uuid } }
      requestBody: { content: { application/json: { schema: { type: object, properties: { method: { type: string, enum: [dns, attestation], default: dns } } } } } }
      responses:
        '200': { description: result (verified or still pending), content: { application/json: { schema: { $ref: '#/components/schemas/Domain' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/notes:
    parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
    get:
      operationId: listNotes
      tags: [customers]
      x-permission: customer.read
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/NotePage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      operationId: createNote
      tags: [customers]
      x-permission: customer.note.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/NoteWrite' } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/Note' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/notes/{note_id}:
    parameters: [ { $ref: '#/components/parameters/CustomerId' }, { name: note_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    patch:
      operationId: updateNote
      tags: [customers]
      x-permission: "customer.note.manage (own_only)"
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/NoteWrite' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Note' } } } }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      operationId: deleteNote
      tags: [customers]
      x-permission: "customer.note.manage (own_only)"
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/projects:
    parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
    get:
      operationId: listCustomerProjects
      tags: [customers]
      x-permission: "customer.read (projects the actor can read)"
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { type: object, required: [project_id, linked_at], properties: { project_id: { type: string, format: uuid }, name: { type: string }, key: { type: string }, linked_at: { type: string, format: date-time } } } } } } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      operationId: linkCustomerProject
      tags: [customers]
      x-permission: "customer.edit + project.read"
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [project_id], properties: { project_id: { type: string, format: uuid } } } } } }
      responses:
        '201': { description: linked, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        '422': { description: "project_link_limit (500 live links per customer, RULE-76)", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/projects/{project_id}:
    delete:
      operationId: unlinkCustomerProject
      tags: [customers]
      x-permission: "customer.edit + project.read"
      parameters: [ { $ref: '#/components/parameters/CustomerId' }, { name: project_id, in: path, required: true, schema: { type: string, format: uuid } } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/requests:
    get:
      operationId: listCustomerRequestsForCustomer
      tags: [customer-requests]
      x-permission: customer_request.read
      parameters: [ { $ref: '#/components/parameters/CustomerId' }, { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' }, { name: state, in: query, schema: { type: string, enum: [open, addressed, declined] } } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/RequestPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/health:
    get:
      operationId: explainCustomerHealth
      tags: [customers]
      x-permission: customer.read
      parameters: [ { $ref: '#/components/parameters/CustomerId' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/HealthExplain' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/{customer_id}/merge:
    post:
      operationId: mergeCustomer
      tags: [customers]
      summary: Merge this (source) customer into target_customer_id; async job
      x-permission: customer.merge
      x-audit: security
      parameters: [ { $ref: '#/components/parameters/CustomerId' }, { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/MergeRequest' } } } }
      responses:
        '202': { description: accepted, content: { application/json: { schema: { $ref: '#/components/schemas/Merge' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customer-merges/{merge_id}:
    get:
      operationId: getCustomerMerge
      tags: [customers]
      x-permission: customer.merge
      parameters: [ { $ref: '#/components/parameters/MergeId' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Merge' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        default: { $ref: '#/components/responses/Problem' }
  /customer-merges/{merge_id}/undo:
    post:
      operationId: undoCustomerMerge
      tags: [customers]
      x-permission: customer.merge
      x-audit: security
      parameters: [ { $ref: '#/components/parameters/MergeId' } ]
      responses:
        '202': { description: accepted, content: { application/json: { schema: { $ref: '#/components/schemas/Merge' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customer-tiers:
    get:
      operationId: listTiers
      tags: [customers]
      x-permission: customer.read
      parameters: [ { name: include_archived, in: query, schema: { type: boolean, default: false } } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Tier' } } } } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      operationId: createTier
      tags: [customers]
      x-permission: customer.tier.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/TierWrite' } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/Tier' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customer-tiers/{tier_id}:
    parameters: [ { name: tier_id, in: path, required: true, schema: { type: string } } ]
    patch:
      operationId: updateTier
      tags: [customers]
      x-permission: customer.tier.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/TierWrite' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Tier' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      operationId: archiveTier
      tags: [customers]
      summary: Archive; customers must be moved first (move_customers_to)
      x-permission: customer.tier.manage
      parameters: [ { name: move_customers_to, in: query, schema: { type: string, format: uuid } } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/health-config:
    get:
      operationId: getHealthConfig
      tags: [customers]
      x-permission: customer.read
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/HealthConfig' } } } }
        default: { $ref: '#/components/responses/Problem' }
    put:
      operationId: putHealthConfig
      tags: [customers]
      x-permission: customer.health.manage
      x-audit: log
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/HealthConfig' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/HealthConfig' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/health-config/recompute:
    post:
      operationId: recomputeHealth
      tags: [customers]
      x-permission: customer.health.manage
      x-rate-cost: 100
      responses:
        '202': { description: accepted, content: { application/json: { schema: { $ref: '#/components/schemas/JobRef' } } } }
        '429': { $ref: '#/components/responses/Problem' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/fx-rates:
    get:
      operationId: getFxRates
      tags: [customers]
      x-permission: customer.read
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/FxRates' } } } }
        default: { $ref: '#/components/responses/Problem' }
    put:
      operationId: putFxRates
      tags: [customers]
      x-permission: customer.tier.manage
      x-audit: log
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/FxRates' } } } }
      responses:
        '200': { description: ok (customer.arr_rebase queued), content: { application/json: { schema: { $ref: '#/components/schemas/FxRates' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/display-settings:
    get:
      operationId: getDisplaySettings
      tags: [customers]
      x-permission: customer.read
      parameters: [ { name: team_id, in: query, schema: { type: string, format: uuid } } ]
      responses:
        '200': { description: effective values with their source, content: { application/json: { schema: { $ref: '#/components/schemas/DisplaySettings' } } } }
        default: { $ref: '#/components/responses/Problem' }
    put:
      operationId: putDisplaySettings
      tags: [customers]
      x-permission: customer.visibility.manage
      x-audit: security
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/DisplaySettingsWrite' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/DisplaySettings' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/import:
    post:
      operationId: startCustomerImport
      tags: [customers]
      summary: Create a 06 import job (source csv, entity customers or contacts)
      x-permission: customer.import
      x-rate-cost: 50
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerImportStart' } } } }
      responses:
        '202': { description: job created, content: { application/json: { schema: { $ref: '#/components/schemas/JobRef' } } } }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        default: { $ref: '#/components/responses/Problem' }
  /customers/import/template:
    get:
      operationId: getCustomerImportTemplate
      tags: [customers]
      x-permission: customer.import
      parameters: [ { name: entity, in: query, required: true, schema: { type: string, enum: [customers, contacts] } } ]
      responses:
        '200': { description: csv template, content: { text/csv: { schema: { type: string } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customers/batch-upsert:
    post:
      operationId: batchUpsertCustomers
      tags: [customers]
      summary: CRM public path; matches by external_ref then by name; idempotent per item
      x-permission: "customer.create + customer.edit"
      x-rate-cost: "1 per item"
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/BatchUpsert' } } } }
      responses:
        '200': { description: per-item results, content: { application/json: { schema: { $ref: '#/components/schemas/BatchUpsertResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customer-requests:
    get:
      operationId: listCustomerRequests
      tags: [customer-requests]
      x-permission: customer_request.read
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: customer_id, in: query, schema: { type: string } }
        - { name: issue_id, in: query, schema: { type: string } }
        - { name: state, in: query, schema: { type: string, enum: [open, addressed, declined] } }
        - { name: source, in: query, schema: { type: string } }
        - { name: unlinked, in: query, schema: { type: boolean }, description: only requests with no linked issue }
        - { name: q, in: query, schema: { type: string } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/RequestPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      operationId: createCustomerRequest
      tags: [customer-requests]
      x-permission: customer_request.create
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/RequestCreate' } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/RequestEnvelope' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customer-requests/{request_id}:
    parameters: [ { name: request_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    get:
      operationId: getCustomerRequest
      tags: [customer-requests]
      x-permission: customer_request.read
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/RequestEnvelope' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        default: { $ref: '#/components/responses/Problem' }
    patch:
      operationId: updateCustomerRequest
      tags: [customer-requests]
      x-permission: "customer_request.edit (own_only)"
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/RequestPatch' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/RequestEnvelope' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      operationId: deleteCustomerRequest
      tags: [customer-requests]
      x-permission: customer_request.delete
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /customer-requests/{request_id}/issues:
    post:
      operationId: linkRequestToIssue
      tags: [customer-requests]
      x-permission: "customer_request.link + issue.update on the issue's team"
      parameters: [ { name: request_id, in: path, required: true, schema: { type: string, format: uuid } } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [issue_id], properties: { issue_id: { type: string, description: uuid or identifier } } } } } }
      responses:
        '200': { description: linked; demand counters in the response, content: { application/json: { schema: { $ref: '#/components/schemas/LinkResult' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        default: { $ref: '#/components/responses/Problem' }
  /customer-requests/{request_id}/issues/{issue_id}:
    delete:
      operationId: unlinkRequestFromIssue
      tags: [customer-requests]
      x-permission: "customer_request.link"
      parameters: [ { name: request_id, in: path, required: true, schema: { type: string, format: uuid } }, { name: issue_id, in: path, required: true, schema: { type: string } } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/LinkResult' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /issues/{issue_id}/demand:
    get:
      operationId: getIssueDemand
      tags: [customer-requests]
      x-permission: customer_request.read
      parameters: [ { name: issue_id, in: path, required: true, schema: { type: string } } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/IssueDemand' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        default: { $ref: '#/components/responses/Problem' }
  /demand/top-requested:
    get:
      operationId: topRequested
      tags: [customer-requests]
      x-permission: customer_request.read
      parameters:
        - { name: by, in: query, schema: { type: string, enum: [customers, requests, revenue], default: customers } }
        - { name: team_id, in: query, schema: { type: string, format: uuid } }
        - { name: project_id, in: query, schema: { type: string, format: uuid } }
        - { name: limit, in: query, schema: { type: integer, minimum: 1, maximum: 50, default: 10 } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/TopRequested' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /me/customer:
    get:
      operationId: getMyCustomer
      tags: [customer-shell]
      x-permission: customer.org.read
      responses:
        '200': { description: own organisation projection, content: { application/json: { schema: { $ref: '#/components/schemas/CustomerPublic' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        default: { $ref: '#/components/responses/Problem' }
  /me/customer/contacts:
    get:
      operationId: listMyOrgContacts
      tags: [customer-admin]
      x-permission: "customer.org.member.manage (same_customer)"
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/OrgContactPage' } } } }
        default: { $ref: '#/components/responses/Problem' }
    post:
      operationId: inviteMyOrgContact
      tags: [customer-admin]
      x-permission: "customer.org.member.manage (same_customer)"
      x-audit: security
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/OrgInvite' } } } }
      responses:
        '201': { description: invited, content: { application/json: { schema: { $ref: '#/components/schemas/OrgContact' } } } }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        '409': { $ref: '#/components/responses/Conflict' }
        '429': { $ref: '#/components/responses/Problem' }
        default: { $ref: '#/components/responses/Problem' }
  /me/customer/contacts/{contact_id}:
    parameters: [ { $ref: '#/components/parameters/ContactId' } ]
    patch:
      operationId: updateMyOrgContact
      tags: [customer-admin]
      x-permission: "customer.org.member.manage (same_customer)"
      x-audit: security
      requestBody: { required: true, content: { application/json: { schema: { type: object, properties: { role: { type: string, enum: [customer_admin, customer_user] }, name: { type: string }, title: { type: string } } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/OrgContact' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
    delete:
      operationId: removeMyOrgContact
      tags: [customer-admin]
      x-permission: "customer.org.member.manage (same_customer)"
      x-audit: security
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
        default: { $ref: '#/components/responses/Problem' }
  /me/customer/pending-members:
    get:
      operationId: listMyOrgPending
      tags: [customer-admin]
      x-permission: "customer.org.member.manage (same_customer)"
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { type: object, required: [user_id, email, requested_at], properties: { user_id: { type: string, format: uuid }, email: { type: string, format: email }, name: { type: [string, 'null'] }, requested_at: { type: string, format: date-time } } } } } } } } }
        default: { $ref: '#/components/responses/Problem' }
  /me/customer/pending-members/{user_id}/{decision}:
    post:
      operationId: decideMyOrgPending
      tags: [customer-admin]
      x-permission: "customer.org.member.manage (same_customer)"
      x-audit: security
      parameters:
        - { name: user_id, in: path, required: true, schema: { type: string, format: uuid } }
        - { name: decision, in: path, required: true, schema: { type: string, enum: [approve, reject] } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Success' } } } }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        default: { $ref: '#/components/responses/Problem' }
  /me/tickets:
    get:
      operationId: listMyTickets
      tags: [customer-shell]
      summary: Customer ticket list; VisibleIssues applied server-side
      x-permission: issue.read
      x-rate-cost: "1 per object"
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: scope, in: query, schema: { type: string, enum: [mine, org, shared], default: mine }, description: "mine = reporter is me; org = every visible ticket (equals mine+shared in own mode); shared = reached me through an issue_shares grant" }
        - { name: state, in: query, schema: { type: string, enum: [open, closed, all], default: open } }
        - { name: q, in: query, schema: { type: string, maxLength: 200 } }
        - { name: filter, in: query, schema: { type: string }, description: restricted to customer_visible fields }
        - { name: order_by, in: query, schema: { type: string, enum: [updated_at, created_at], default: updated_at } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/IssuePageRef' } } } }
        default: { $ref: '#/components/responses/Problem' }
  /me/ticket-form:
    get:
      operationId: getMyTicketForm
      tags: [customer-shell]
      x-permission: issue.create
      parameters: [ { name: form_id, in: query, schema: { type: string, format: uuid }, description: intake source id (kind form); omitted = list of forms } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/TicketForm' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        default: { $ref: '#/components/responses/Problem' }
components:
  securitySchemes: { bearer: { type: http, scheme: bearer } }
  parameters:
    CustomerId: { name: customer_id, in: path, required: true, schema: { type: string }, description: uuid or slug }
    ContactId: { name: contact_id, in: path, required: true, schema: { type: string, format: uuid } }
    MergeId: { name: merge_id, in: path, required: true, schema: { type: string, format: uuid } }
    First: { name: first, in: query, schema: { type: integer, minimum: 1, maximum: 250, default: 50 } }
    After: { name: after, in: query, schema: { type: string } }
    Count: { name: count, in: query, schema: { type: boolean, default: false } }
    IdempotencyKey: { name: Idempotency-Key, in: header, schema: { type: string, maxLength: 200 } }
  responses:
    Problem: { description: error, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    NotFound: { description: not found (also used for hidden objects), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    Conflict: { description: "conflict (expected_version, duplicate name/slug/domain/email, domain_in_use, merge_chain, field_owned_by_sync, has_active_members)", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    EntitlementRequired: { description: "entitlement_required (feature customers, customers.max, seats)", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    GateFailed: { description: "422 gate_failed, returned by issue endpoints used from the customer shell", content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string }
        code: { type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, internal] }
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields: { type: array, items: { type: object, properties: { path: { type: string }, message: { type: string }, code: { type: string } } } }
        extensions: { type: object, additionalProperties: true }
    Success: { type: object, required: [success], properties: { success: { type: boolean }, last_sync_id: { type: integer } } }
    JobRef: { type: object, required: [job_id], properties: { job_id: { type: string, format: uuid }, import_job_id: { type: string, format: uuid } } }
    PageInfo: { type: object, required: [has_next_page], properties: { has_next_page: { type: boolean }, has_previous_page: { type: boolean }, start_cursor: { type: [string, 'null'] }, end_cursor: { type: [string, 'null'] } } }
    IssuePageRef:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: { type: array, items: { $ref: './issues.yaml#/components/schemas/Issue' } }
        page_info: { $ref: '#/components/schemas/PageInfo' }
        total_count: { type: integer }
    Tier:
      type: object
      required: [id, key, name, sort_key, version]
      properties:
        id: { type: string, format: uuid }
        key: { type: string, pattern: '^[a-z0-9_]{1,40}$' }
        name: { type: string }
        color: { type: [string, 'null'], pattern: '^#[0-9A-Fa-f]{6}$' }
        sort_key: { type: string }
        sla_policy_id: { type: [string, 'null'], format: uuid }
        sla_calendar_id: { type: [string, 'null'], format: uuid }
        is_default: { type: boolean }
        customer_count: { type: integer }
        archived_at: { type: [string, 'null'], format: date-time }
        version: { type: integer }
    TierWrite:
      type: object
      properties:
        key: { type: string, pattern: '^[a-z0-9_]{1,40}$', description: immutable after create }
        name: { type: string, maxLength: 60 }
        color: { type: [string, 'null'] }
        sla_policy_id: { type: [string, 'null'], format: uuid }
        sla_calendar_id: { type: [string, 'null'], format: uuid }
        is_default: { type: boolean }
        before_id: { type: string, format: uuid, description: reorder }
        expected_version: { type: integer }
    Money:
      type: object
      required: [cents, currency]
      properties: { cents: { type: integer, format: int64 }, currency: { type: string, minLength: 3, maxLength: 3 } }
    Customer:
      type: object
      required: [id, name, slug, status, version, created_at, updated_at]
      properties:
        id: { type: string, format: uuid }
        name: { type: string }
        slug: { type: string }
        status: { type: string, enum: [prospect, active, churned, archived] }
        tier_id: { type: [string, 'null'], format: uuid }
        tier: { $ref: '#/components/schemas/Tier' }
        organization_id: { type: [string, 'null'], format: uuid }
        owner_id: { type: [string, 'null'], format: uuid }
        description: { $ref: './issues.yaml#/components/schemas/RichText' }
        website_url: { type: [string, 'null'], format: uri }
        logo_url: { type: [string, 'null'] }
        contract_plan: { type: [string, 'null'] }
        contract_start: { type: [string, 'null'], format: date }
        contract_end: { type: [string, 'null'], format: date }
        arr: { description: stripped without customer.financial.read, oneOf: [ { $ref: '#/components/schemas/Money' }, { type: 'null' } ] }
        arr_base: { description: stripped without customer.financial.read, oneOf: [ { $ref: '#/components/schemas/Money' }, { type: 'null' } ] }
        visibility_mode: { type: [string, 'null'], enum: [org, own, null] }
        visibility_filter: { oneOf: [ { $ref: '#/components/schemas/VisibilityFilter' }, { type: 'null' } ] }
        hide_label_id: { type: [string, 'null'], format: uuid }
        assignee_display: { type: [string, 'null'], enum: [names, team, hidden, null] }
        sla_policy_id: { type: [string, 'null'], format: uuid }
        sla_calendar_id: { type: [string, 'null'], format: uuid }
        sla_binding: { $ref: '#/components/schemas/SlaBinding' }
        health_score: { type: [integer, 'null'], minimum: 0, maximum: 100 }
        health_band: { type: [string, 'null'], enum: [good, watch, at_risk, null] }
        health_computed_at: { type: [string, 'null'], format: date-time }
        open_issue_count: { type: integer }
        breached_open_count: { type: integer }
        last_activity_at: { type: [string, 'null'], format: date-time }
        merged_into_customer_id: { type: [string, 'null'], format: uuid }
        domains: { type: array, items: { $ref: '#/components/schemas/Domain' } }
        origin: { type: string, enum: [native, imported, synced] }
        origin_source: { type: [string, 'null'] }
        synced_fields: { type: array, items: { type: string }, description: fields owned by an active CRM connector (read-only in UI) }
        version: { type: integer }
        archived_at: { type: [string, 'null'], format: date-time }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
    CustomerPublic:
      type: object
      required: [id, name, slug]
      properties:
        id: { type: string, format: uuid }
        name: { type: string }
        slug: { type: string }
        logo_url: { type: [string, 'null'] }
        assignee_display: { type: string, enum: [names, team, hidden] }
        can_manage_members: { type: boolean }
    CustomerEnvelope: { type: object, required: [success, customer], properties: { success: { type: boolean }, customer: { $ref: '#/components/schemas/Customer' }, last_sync_id: { type: integer } } }
    CustomerPage:
      type: object
      required: [nodes, page_info]
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Customer' } }, page_info: { $ref: '#/components/schemas/PageInfo' }, total_count: { type: integer } }
    CustomerCreate:
      type: object
      required: [name]
      properties:
        name: { type: string, minLength: 1, maxLength: 200 }
        slug: { type: string, pattern: '^[a-z0-9-]{1,80}$' }
        status: { type: string, enum: [prospect, active, churned], default: active }
        tier_id: { type: string, format: uuid }
        owner_id: { type: string, format: uuid }
        description: { $ref: './issues.yaml#/components/schemas/RichText' }
        website_url: { type: string, format: uri }
        contract_plan: { type: string }
        contract_start: { type: string, format: date }
        contract_end: { type: string, format: date }
        arr_cents: { type: integer, format: int64, minimum: 0 }
        currency: { type: string, minLength: 3, maxLength: 3 }
        domains: { type: array, maxItems: 20, items: { $ref: '#/components/schemas/DomainCreate' } }
        organization_id: { type: string, format: uuid }
    CustomerPatch:
      type: object
      properties:
        name: { type: string, minLength: 1, maxLength: 200 }
        slug: { type: string }
        status: { type: string, enum: [prospect, active, churned] }
        tier_id: { type: [string, 'null'], format: uuid }
        owner_id: { type: [string, 'null'], format: uuid }
        description: { $ref: './issues.yaml#/components/schemas/RichText' }
        website_url: { type: [string, 'null'] }
        logo_file_id: { type: [string, 'null'], format: uuid }
        contract_plan: { type: [string, 'null'] }
        contract_start: { type: [string, 'null'], format: date }
        contract_end: { type: [string, 'null'], format: date }
        arr_cents: { type: [integer, 'null'], format: int64, minimum: 0 }
        currency: { type: [string, 'null'] }
        sla_policy_id: { type: [string, 'null'], format: uuid }
        sla_calendar_id: { type: [string, 'null'], format: uuid }
        expected_version: { type: integer }
    VisibilityFilter:
      type: object
      required: [schema_version, filter]
      properties: { schema_version: { type: integer, const: 1 }, filter: { type: object, additionalProperties: true } }
    CustomerSettingsPatch:
      type: object
      properties:
        visibility_mode: { type: [string, 'null'], enum: [org, own, null] }
        visibility_filter: { oneOf: [ { $ref: '#/components/schemas/VisibilityFilter' }, { type: 'null' } ] }
        hide_label_id: { type: [string, 'null'], format: uuid }
        assignee_display: { type: [string, 'null'], enum: [names, team, hidden, null] }
        expected_version: { type: integer }
    SettingsPreview:
      type: object
      required: [affected_estimate, filter_cost]
      properties:
        affected_estimate: { type: integer }
        newly_hidden: { type: integer, description: customer_shared issues that stop being visible to org members }
        newly_visible: { type: integer }
        member_count: { type: integer }
        filter_cost: { type: object, required: [level, estimated_rows], properties: { level: { type: string, enum: [ok, slow, refused] }, estimated_rows: { type: integer } } }
    SlaBinding:
      type: object
      properties:
        policy_id: { type: [string, 'null'], format: uuid }
        policy_source: { type: string, enum: [customer, tier, none] }
        calendar_id: { type: [string, 'null'], format: uuid }
        calendar_source: { type: string, enum: [customer, tier, team_or_default] }
    CustomerSummary:
      type: object
      required: [open_issue_count, breached_open_count]
      properties:
        open_issue_count: { type: integer }
        breached_open_count: { type: integer }
        at_risk_open_count: { type: integer }
        waiting_on_customer_count: { type: integer }
        closed_30d: { type: integer }
        opened_30d: { type: integer }
        open_requests: { type: integer }
        linked_issue_count: { type: integer }
        last_activity_at: { type: [string, 'null'], format: date-time }
        health_band: { type: [string, 'null'] }
        csat_avg_90d: { type: [number, 'null'] }
        hidden_count: { type: integer, description: "reserved; returned only when security.show_hidden_counts is true; not launched (R2-S11), the field is absent from the first-release contract and is not in required" }
    ActivityPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: { type: array, items: { type: object, required: [id, type, created_at], properties: { id: { type: string }, type: { type: string }, actor: { type: object, additionalProperties: true }, summary: { type: string }, data: { type: object, additionalProperties: true }, created_at: { type: string, format: date-time } } } }
        page_info: { $ref: '#/components/schemas/PageInfo' }
    Contact:
      type: object
      required: [id, customer_id, email, status, source, version]
      properties:
        id: { type: string, format: uuid }
        customer_id: { type: string, format: uuid }
        user_id: { type: [string, 'null'], format: uuid }
        email: { type: string, format: email }
        name: { type: [string, 'null'] }
        title: { type: [string, 'null'] }
        phone: { type: [string, 'null'] }
        locale: { type: [string, 'null'] }
        is_primary: { type: boolean }
        is_billing_contact: { type: boolean }
        role: { type: string, enum: [customer_admin, customer_user, none] }
        status: { type: string, enum: [active, invited, disabled] }
        source: { type: string, enum: [manual, invite, email, import, auto_join, crm] }
        is_stub: { type: boolean }
        last_seen_at: { type: [string, 'null'], format: date-time }
        invited_at: { type: [string, 'null'], format: date-time }
        version: { type: integer }
    ContactEnvelope: { type: object, required: [success, contact], properties: { success: { type: boolean }, contact: { $ref: '#/components/schemas/Contact' }, last_sync_id: { type: integer } } }
    ContactPage: { type: object, required: [nodes, page_info], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Contact' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    ContactCreate:
      type: object
      required: [email]
      properties:
        email: { type: string, format: email }
        name: { type: string }
        title: { type: string }
        phone: { type: string }
        locale: { type: string }
        is_primary: { type: boolean }
        is_billing_contact: { type: boolean }
        role: { type: string, enum: [customer_admin, customer_user, none], default: none }
        invite: { type: boolean, default: false }
    ContactPatch:
      type: object
      properties:
        name: { type: string }
        title: { type: [string, 'null'] }
        phone: { type: [string, 'null'] }
        locale: { type: [string, 'null'] }
        is_primary: { type: boolean }
        is_billing_contact: { type: boolean }
        role: { type: string, enum: [customer_admin, customer_user, none] }
        status: { type: string, enum: [active, disabled] }
        expected_version: { type: integer }
    OrgContact:
      type: object
      required: [id, email, role, status]
      properties:
        id: { type: string, format: uuid }
        email: { type: string, format: email }
        name: { type: [string, 'null'] }
        title: { type: [string, 'null'] }
        role: { type: string, enum: [customer_admin, customer_user] }
        status: { type: string, enum: [active, invited, disabled] }
    OrgContactPage: { type: object, required: [nodes, page_info], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/OrgContact' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    OrgInvite:
      type: object
      required: [email]
      properties: { email: { type: string, format: email }, name: { type: string }, role: { type: string, enum: [customer_admin, customer_user], default: customer_user } }
    Domain:
      type: object
      required: [id, domain, create_contacts_from_email]
      properties:
        id: { type: string, format: uuid }
        domain: { type: string }
        create_contacts_from_email: { type: boolean }
        verified_at: { type: [string, 'null'], format: date-time }
        verification: { type: object, properties: { method: { type: string, enum: [dns, attestation] }, txt_name: { type: string }, txt_value: { type: string }, checks_until: { type: [string, 'null'], format: date-time } } }
        join_rule: { type: [object, 'null'], properties: { id: { type: string, format: uuid }, mode: { type: string, enum: [match_only, approval, auto_join] }, role_key: { type: string, enum: [customer_admin, customer_user] }, is_enabled: { type: boolean } } }
    DomainCreate:
      type: object
      required: [domain]
      properties:
        domain: { type: string, pattern: '^[a-z0-9.-]+\.[a-z]{2,}$' }
        create_contacts_from_email: { type: boolean, default: true }
        join: { type: object, required: [mode], properties: { mode: { type: string, enum: [match_only, approval, auto_join] }, role_key: { type: string, enum: [customer_user], default: customer_user } }, description: auto_join needs a verified domain }
        verify_method: { type: string, enum: [dns, attestation], default: dns }
    Note:
      type: object
      required: [id, customer_id, author_id, body, is_pinned, created_at]
      properties: { id: { type: string, format: uuid }, customer_id: { type: string, format: uuid }, author_id: { type: string, format: uuid }, body: { $ref: '#/components/schemas/NoteBody' }, is_pinned: { type: boolean }, edited_at: { type: [string, 'null'], format: date-time }, created_at: { type: string, format: date-time } }
    NoteBody: { type: object, description: 'ADR-007 envelope: json is {schema:1, doc:{...}} (a strict local NoteRichTextDoc, F14-U-08-contract); text is the derived plain text (read-only)', properties: { json: { $ref: '#/components/schemas/NoteRichTextDoc' }, text: { type: string, maxLength: 200000, readOnly: true } } }
    NoteWriteBody: { type: object, description: 'json is the ADR-007 envelope {schema:1, doc}; the client text is ignored', properties: { json: { $ref: '#/components/schemas/NoteRichTextDoc' } } }
    NoteWrite: { type: object, properties: { body: { $ref: '#/components/schemas/NoteWriteBody' }, is_pinned: { type: boolean } } }
    NoteCreate: { type: object, required: [body], properties: { body: { $ref: '#/components/schemas/NoteWriteBody' }, is_pinned: { type: boolean } } }
    NotePage: { type: object, required: [nodes, page_info], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Note' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    Request:
      type: object
      required: [id, customer_id, source, body, state, version]
      properties:
        id: { type: string, format: uuid }
        customer_id: { type: string, format: uuid }
        contact_id: { type: [string, 'null'], format: uuid }
        source: { type: string, enum: [manual, email, call, slack, api, portal, import] }
        source_ref: { type: [string, 'null'] }
        title: { type: [string, 'null'], maxLength: 200 }
        body: { $ref: './issues.yaml#/components/schemas/RichText' }
        state: { type: string, enum: [open, addressed, declined] }
        needs_priority: { type: [integer, 'null'], minimum: 0, maximum: 4 }
        linked_issues: { type: array, items: { type: object, properties: { id: { type: string, format: uuid }, identifier: { type: string }, title: { type: string }, status_category: { type: string } } } }
        created_by: { type: object, additionalProperties: true }
        created_at: { type: string, format: date-time }
        version: { type: integer }
    RequestEnvelope: { type: object, required: [success, request], properties: { success: { type: boolean }, request: { $ref: '#/components/schemas/Request' }, last_sync_id: { type: integer } } }
    RequestPage: { type: object, required: [nodes, page_info], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Request' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    RequestCreate:
      type: object
      required: [customer_id, body]
      properties:
        customer_id: { type: string }
        contact_id: { type: string, format: uuid }
        source: { type: string, enum: [manual, email, call, slack, api, portal, import], default: manual }
        source_ref: { type: string }
        title: { type: string, maxLength: 200 }
        body: { $ref: './issues.yaml#/components/schemas/RichText' }
        needs_priority: { type: integer, minimum: 0, maximum: 4 }
        issue_ids: { type: array, maxItems: 20, items: { type: string } }
    RequestPatch:
      type: object
      properties:
        contact_id: { type: [string, 'null'], format: uuid }
        title: { type: [string, 'null'] }
        body: { $ref: './issues.yaml#/components/schemas/RichText' }
        state: { type: string, enum: [open, addressed, declined] }
        needs_priority: { type: [integer, 'null'] }
        expected_version: { type: integer }
    LinkResult:
      type: object
      required: [success, demand]
      properties: { success: { type: boolean }, demand: { $ref: '#/components/schemas/DemandCounters' }, last_sync_id: { type: integer } }
    DemandCounters:
      type: object
      required: [request_count, customer_count]
      properties: { request_count: { type: integer }, customer_count: { type: integer }, revenue: { oneOf: [ { $ref: '#/components/schemas/Money' }, { type: 'null' } ], description: workspace currency; null without customer.financial.read } }
    IssueDemand:
      type: object
      required: [issue_id, demand, customers]
      properties:
        issue_id: { type: string, format: uuid }
        demand: { $ref: '#/components/schemas/DemandCounters' }
        customers: { type: array, items: { type: object, required: [customer_id, name, request_count], properties: { customer_id: { type: string, format: uuid }, name: { type: string }, tier_key: { type: [string, 'null'] }, request_count: { type: integer }, arr_base: { oneOf: [ { $ref: '#/components/schemas/Money' }, { type: 'null' } ] } } } }
        requests: { type: array, items: { $ref: '#/components/schemas/Request' } }
    TopRequested:
      type: object
      required: [nodes, currency]
      properties:
        currency: { type: string }
        fx_version: { type: string }
        nodes: { type: array, items: { type: object, required: [issue_id, identifier, title, demand], properties: { issue_id: { type: string, format: uuid }, identifier: { type: string }, title: { type: string }, status_category: { type: string }, demand: { $ref: '#/components/schemas/DemandCounters' } } } }
        hidden_count: { type: integer }
    HealthConfig:
      type: object
      required: [is_enabled, window_days, weights, bands]
      properties:
        is_enabled: { type: boolean }
        window_days: { type: integer, minimum: 7, maximum: 365 }
        weights: { type: object, required: [open_escalations, sla_breaches, csat, ticket_volume_trend], properties: { open_escalations: { type: number, minimum: 0, maximum: 1 }, sla_breaches: { type: number, minimum: 0, maximum: 1 }, csat: { type: number, minimum: 0, maximum: 1 }, ticket_volume_trend: { type: number, minimum: 0, maximum: 1 } }, description: must sum to 1.0 (tolerance 0.001) }
        bands: { type: object, required: [healthy_min, watch_min], properties: { healthy_min: { type: integer, minimum: 1, maximum: 100 }, watch_min: { type: integer, minimum: 0, maximum: 99 } } }
        signal_params: { type: object, additionalProperties: true }
        recompute_cron: { type: string, default: '0 3 * * *' }
        version: { type: integer }
        expected_version: { type: integer }
    HealthExplain:
      type: object
      required: [enabled]
      properties:
        enabled: { type: boolean }
        score: { type: [integer, 'null'] }
        band: { type: [string, 'null'] }
        computed_at: { type: [string, 'null'], format: date-time }
        window_days: { type: integer }
        signals: { type: object, additionalProperties: { type: object, properties: { value: { type: number }, score: { type: number }, weight: { type: number }, responses: { type: integer } } } }
        missing: { type: array, items: { type: string } }
        fx_version: { type: [string, 'null'] }
    FxRates:
      type: object
      required: [base, rates]
      properties:
        base: { type: string, minLength: 3, maxLength: 3, description: the workspace currency (setting customers.currency) }
        rates: { type: object, additionalProperties: { type: number, exclusiveMinimum: 0 }, maxProperties: 170, description: "units of that currency per 1 unit of base" }
        as_of: { type: string, format: date }
        fx_version: { type: string, readOnly: true }
        stale: { type: boolean, readOnly: true, description: as_of older than 90 days }
        missing_currencies: { type: array, readOnly: true, items: { type: string }, description: customer currencies with no rate }
        expected_version: { type: integer }
    DisplaySettings:
      type: object
      properties:
        scope: { type: string, enum: [workspace, team] }
        team_id: { type: [string, 'null'], format: uuid }
        values: { type: object, additionalProperties: { type: object, properties: { value: {}, source: { type: string, enum: [default, workspace, team] } } } }
    DisplaySettingsWrite:
      type: object
      required: [scope, values]
      properties:
        scope: { type: string, enum: [workspace, team] }
        team_id: { type: string, format: uuid }
        values:
          type: object
          additionalProperties: false
          properties:
            'service_desk.show_assignee_to_customers': { type: [string, 'null'], enum: [names, team, hidden, null] }
            'customers.show_labels': { type: [boolean, 'null'] }
            'customers.show_components': { type: [boolean, 'null'] }
            'customers.show_sla_due': { type: [boolean, 'null'] }
            'customers.show_priority': { type: [boolean, 'null'] }
            'customers.show_issue_type': { type: [boolean, 'null'] }
            'customers.visibility_mode': { type: string, enum: [org, own], description: workspace scope only }
            'customers.hide_label_id': { type: [string, 'null'], format: uuid, description: workspace scope only }
    MergeRequest:
      type: object
      required: [target_customer_id]
      properties:
        target_customer_id: { type: string, format: uuid }
        field_choices: { type: object, additionalProperties: { type: string, enum: [source, target] }, description: "per scalar field of customers (tier_id, owner_id, arr_cents, ...); default target wins, null target fields take the source value" }
        confirm_name: { type: string, description: must equal the source name }
    Merge:
      type: object
      required: [id, source_customer_id, target_customer_id, state, undo_until]
      properties:
        id: { type: string, format: uuid }
        source_customer_id: { type: string, format: uuid }
        target_customer_id: { type: string, format: uuid }
        state: { type: string, enum: [running, merged, undoing, undone, finalized, failed] }
        performed_by_id: { type: string, format: uuid }
        performed_at: { type: string, format: date-time }
        undo_until: { type: string, format: date-time }
        counts: { type: object, additionalProperties: { type: integer } }
        progress: { type: object, additionalProperties: true }
        skipped_conflicts: { type: array, items: { type: object, properties: { entity_type: { type: string }, entity_id: { type: string, format: uuid }, reason: { type: string } } } }
        error: { type: [string, 'null'] }
    CustomerImportStart:
      type: object
      required: [entity, file_id]
      properties:
        entity: { type: string, enum: [customers, contacts] }
        file_id: { type: string, format: uuid, description: from POST /v1/files/presign + complete }
        mapping: { type: object, additionalProperties: { type: string }, description: "csv header -> field key" }
        on_match: { type: string, enum: [skip, update, error], default: update }
        dry_run: { type: boolean, default: true }
        delimiter: { type: string, enum: [',', ';', "\t"], default: ',' }
    BatchUpsert:
      type: object
      required: [items]
      properties:
        system: { type: string, description: "connector key for external_refs (e.g. hubspot)", maxLength: 40 }
        items: { type: array, minItems: 1, maxItems: 250, items: { type: object, required: [external_id], properties: { external_id: { type: string }, name: { type: string }, status: { type: string }, tier_key: { type: string }, owner_email: { type: string, format: email }, domains: { type: array, items: { type: string } }, website_url: { type: string }, contract_plan: { type: string }, contract_start: { type: string, format: date }, contract_end: { type: string, format: date }, arr_cents: { type: integer, format: int64 }, currency: { type: string }, contacts: { type: array, maxItems: 100, items: { $ref: '#/components/schemas/ContactCreate' } } } } }
    BatchUpsertResult:
      type: object
      required: [results]
      properties:
        results: { type: array, items: { type: object, required: [index, outcome], properties: { index: { type: integer }, outcome: { type: string, enum: [created, updated, unchanged, error] }, customer_id: { type: string, format: uuid }, error: { $ref: '#/components/schemas/Problem' } } } }
    TicketForm:
      type: object
      properties:
        forms: { type: array, items: { type: object, required: [id, title], properties: { id: { type: string, format: uuid }, title: { type: string }, team_id: { type: string, format: uuid }, issue_type_id: { type: [string, 'null'], format: uuid } } } }
        form: { type: object, properties: { id: { type: string, format: uuid }, title: { type: string }, success_message: { type: string }, fields: { type: array, items: { type: object, required: [key, type, required], properties: { key: { type: string }, type: { type: string }, label: { type: string }, help: { type: [string, 'null'] }, required: { type: boolean }, options: { type: array, items: { type: object, additionalProperties: true } } } } }, allow_attachments: { type: boolean }, max_attachment_bytes: { type: integer } } }
```

## 5. Events, notifications, webhooks, realtime

### 5.1 Emitted (catalogue names; payloads per `catalogs/events.md` 3.13, `addenda/05-events.md`, `addenda/F14-events.md`)
| Trigger (API/job) | Event(s) | Notes |
|---|---|---|
| create customer (ui/api/import/batch/auto_join) | `customer.created` | `source` enum incl. `batch_upsert`; domains added in the same tx also emit `customer_domain.added` |
| PATCH customer | `customer.updated` (one rollup per tx, `changed[]`, `updated_from`) plus the specific ones below | |
| tier change | `customer.tier_changed` | consumed by SLA (`sla.rebase_customer` job) |
| owner change | `customer.owner_changed` | NT assignment to the new owner |
| contract/ARR/currency change | `customer.contract_updated` (no values in payload, audit before/after) | triggers `customer.arr_rebase` |
| SLA pin change | `customer.sla_binding_changed` | |
| visibility/hide label/assignee display (customer, workspace or team) | `customer.visibility_changed` | audit `security`; consumer `dq-jobs-bulk` `visibility` |
| archive/restore | `customer.updated` with `archived_at` in `changed[]` | |
| delete | `customer.deleted` | |
| contact create/update/remove/move/link user | `customer.contact_added`, `customer.contact_updated`, `customer.contact_removed` | move = removed (old) + added (new) in one tx |
| note | `customer.note_added`, `customer.note_updated`, `customer.note_deleted` | mentions notify through `mention` |
| domain | `customer_domain.added`, `customer_domain.removed`, `customer_domain.verified` | join rules emit 01's `domain_join_rule.*` |
| project link | `customer.project_linked`, `customer.project_unlinked` | |
| request | `customer_request.created|updated|deleted|linked|unlinked` | `linked` carries `demand_count`, `demand_revenue` (null without financial) |
| tier CRUD | `customer_tier.created|updated|archived` | |
| health config | `customer_health_config.updated` | |
| health crossing | `customer.health_changed` | NT system_notice to owner |
| merge | `customer.merged`, `customer.merge_reverted`, `customer.merge_finalized` | idempotency `customer_merge:{merge_id}:{state}` |
| FX | `customer_fx_rates.updated` | addendum F14 |
| nightly demand reconcile | `customer_demand.recomputed` | addendum F14 |
| visibility recompute job | `issue.visibility_changed` (02's event, `reason=customer_settings`) per batch | sync tombstones |

All are internal visibility. The outbox row is written in the same transaction as the data change; `sync_id` increments per transaction.

### 5.2 Consumed
| Event | Handler | Effect |
|---|---|---|
| `issue.created`, `issue.deleted`, `issue.restored`, `issue.status_changed`, `issue.customer_changed`, `issue.merged`, `issue.moved` | `counters.Consumer` | enqueue `customer.counters_refresh` for the old and new customer (dedupe 5 s); `issue.created` also bumps `last_activity_at` |
| `comment.created` (external) | `counters.Consumer` | `UPDATE customers SET last_activity_at = $1 WHERE id = $2 AND (last_activity_at IS NULL OR last_activity_at < $1)` |
| `issue_sla.breached`, `issue_sla.met`, `issue_sla.stopped`, `issue_sla.set` | `counters.Consumer` | counters refresh; `breached` also enqueues delayed health recompute |
| `csat_response.submitted` | `health.Consumer` | delayed health recompute |
| `issue.merged` (ticket merge) | `demand.Consumer` | `MoveRequestLinks(source, target)` then recompute both |
| `domain_join_rule.created|updated|deleted` (01) | `domains.Consumer` | refresh the `join_rule` projection cache |
| `member.stub_created`, `invitation.accepted` (01) | `contacts.Consumer` | link `customer_contacts.user_id`, status `active`, emit `customer.contact_updated` |
| `setting.updated` for `customers.*`, `service_desk.show_assignee_to_customers` | `visibility.Consumer` | invalidate scope cache; `customers.currency|fx_rates` also enqueue `customer.arr_rebase` |
| `import_job.completed` (entity customers/contacts) | `importer.Consumer` | enqueue `customer.demand_reconcile` if ARR touched, `customer.health_recompute` |

`customer.tier_changed` and `customer.sla_binding_changed` are consumed by the SLA unit, not here.

### 5.3 Notifications
No new notification types. Used: `system_notice` (health band change to the owner; FX rates missing, deduped 24 h; merge finished or failed to the performer; domain verification failed after 72 h to `customer.domain.manage` holders), `assignment` (owner changed), `mention` (notes), `ticket_reply|ticket_status|ticket_survey` (customer audience, produced by issues/comments and rendered by the customer shell notification centre).

### 5.4 Webhooks
Models `Customer` (`create|update|remove`) and `CustomerRequest` (`create|update|remove`). Payloads exclude `arr_cents`, contract fields, notes, health and the visibility filter unless the webhook has `include_internal` (12 section 9). `customer.merged` is delivered as `Customer/update` for the target and `Customer/remove` for the source.

### 5.5 Realtime and sync
SSE invalidations (`GET /v1/events`) for entity types `customer`, `customer_contact`, `customer_request`, `customer_note`, `customer_tier`, `customer_health_config`, coalesced 250 ms. Channels: `customers` (list) and `customer:{id}` (detail). Customer-type actors only receive `issue:*` invalidations for visible issues and `me:customer` for own-org changes. Audience filtering uses `audience.customer_ids` of the envelope.

## 6. Permissions and visibility

### 6.1 Atoms (existing names only; endpoint map in `addenda/F14-permissions.md`)
`customer.read`, `customer.org.read`, `customer.create`, `customer.edit`, `customer.delete`, `customer.merge`, `customer.financial.read`, `customer.financial.edit`, `customer.contact.manage`, `customer.note.manage` (`own_only`), `customer.visibility.manage`, `customer.tier.manage`, `customer.health.manage`, `customer.domain.manage`, `customer.import`, `customer.org.member.manage` (`same_customer`), `customer_request.read|create|edit|delete|link`; atoms of other domains: `issue.read`, `issue.create`, `issue.update`, `issue.reopen`, `project.read`, `kb.read`, `csat.respond`, `me.profile.edit`.

### 6.2 Scopes
`customer.*` atoms accept scope `workspace` or `customer` (a grant scoped to one customer, for example an account-manager role). Lists apply the scope as `c.id = ANY(allowed)` compiled from `authz.Scopes(actor, atom)` (no post-filtering). `customer.visibility.manage` also accepts scope `team` (display settings of that team).

### 6.3 Member-type behaviour
| Member type | Can do |
|---|---|
| internal | per role grants (defaults in the catalogue matrix: OW/AD/SL everything except `domain.manage` (OW, AD only); PM create, edit, financial, contact, note, tier; SA read, create, contact, note, requests) |
| customer | only `/v1/me/*`, own-org projection `CustomerPublic` (`id, name, slug, logo_url, assignee_display, can_manage_members`), issue and KB endpoints, `csat.respond`, notification centre. Customer admins add `customer.org.member.manage` limited to the own customer. Any other F14 path: `403 forbidden` before any DB read. Customers never see tier, owner, notes, requests, health, contract, ARR, visibility settings, domains, other orgs, demand. |
| guest | none of F14 (no `customer.*` atoms); they only open issues shared with them (01) |
| app/API key | creator's subset; `batch-upsert` needs a key with `write` scope plus `customer.create` and `customer.edit` |

### 6.4 Audit levels
`log`: create/edit customer, contacts, notes, requests, tiers, health config, FX rates, import. `security`: delete, merge/undo, domains, visibility settings (customer, workspace or team display), contact move, customer-admin invite/remove/role change, approval decisions. A list request that included financial fields writes one `customer.financial_read` audit row (not one per row).

### 6.5 Restricted (security-level) issues
All issue lists, counts and links run through the central visibility function (S1). `summary` and top-requested return `hidden_count` only when `security.show_hidden_counts` is true; not launched (R2-S11), the field is absent from the first-release contract. Linking a request to an issue the actor cannot see is refused with 404. Health and counters are stored over all issues (no titles leak).

## 7. Business rules and edge cases

Each rule is a test case id (`RULE-n`) referenced by section 11.

**Customers**
- RULE-1 Slug: generated from the name (`^[a-z0-9-]{1,80}$`), unique per workspace among non-deleted rows; reserved words `groups, health-config, fx-rates, display-settings, import, batch-upsert, me` get a `-1` suffix. Name is unique case-insensitively among non-deleted, non-merged customers -> `409 conflict` code `customer_name_taken` (i18n `customers.error.name_taken`).
- RULE-2 Create: missing `tier_id` -> the default tier (null if none exists); missing `status` -> `active`. `owner_id` must be an active internal member (`422 validation_failed` `owner_not_internal`).
- RULE-3 `arr_cents` and `currency` are both set or both null (`422` `arr_currency_pair`); `currency` is a known ISO 4217 code; `contract_end >= contract_start`. Writing `arr_cents, currency, contract_*` needs `customer.financial.edit` (`403` with `fields:[{path:"arr_cents",code:"financial_edit_required"}]`). Reading them without `customer.financial.read` strips `arr`, `arr_base`, `contract_*` and demand revenue; filter or order on them -> `403`.
- RULE-4 `status='archived'` only through `POST /archive` (hidden from the default list, members and tickets kept); `restore` returns `active`. Archived customers cannot receive new contacts or requests (`409` `customer_archived`).
- RULE-5 DELETE is a soft delete (`deleted_at`; job `customer.purge` after 30 days; restorable until then). Refused (`409` `has_active_members`) while any contact with `status in (active, invited)` exists; `confirm_name` must equal the name (`422`). Tickets keep `customer_id`; at purge time a referenced row stays as a tombstone (shown "(deleted)").
- RULE-6 Limit `customers.max` counts rows with `deleted_at is null and merged_into_customer_id is null and archived_at is null`; exceeding -> `402 entitlement_required` `feature:"customers.max"`; import and batch-upsert stop creating at the limit and report per item.
- RULE-7 `expected_version` mismatch -> `409 conflict` with the current object. PATCH without it is allowed (SQL updates only supplied columns).
- RULE-8 Customers merged away (`merged_into_customer_id` set) are excluded from every list, picker, group count and limit count; `GET /customers/{source}` still returns the row (200) with `merged_into_customer_id` so old links redirect.
- RULE-9 Tenant isolation: every query runs in a tenant transaction (`SET LOCAL app.workspace_id`); a UUID from another workspace returns `404`; contract tests assert it for every path parameter.

**Contacts and customer admins**
- RULE-10 One organisation per contact: `lower(email)` is unique across all non-archived contacts of the workspace (service check under `pg_advisory_xact_lock(hashtextextended(ws||':'||lower(email),0))`, because 05's unique index is per customer). Duplicate -> `409` `contact_exists` with `extensions.customer_name` (staff only; customer admins get the neutral `contact_unavailable`).
- RULE-11 Creating a contact: existing customer-type user with that email and no org -> link (`SetMemberCustomer`); existing customer-type user in another org -> `409` `contact_exists`; existing internal user -> `409` `email_belongs_to_staff`. No user: contact row without `user_id` (`active` if no invite, `invited` after invite). `invite=true` calls `InviteCustomerMember`; seat exhaustion -> `402` `seat_limit_reached`.
- RULE-12 A contact whose email matches a stub (`users.status='stub'`) links to it (`user_id` set, `is_stub=true` until claimed); the stub's membership gets `customer_id` via `SetMemberCustomer` in the same tx (S8).
- RULE-13 At most one `is_primary` per customer: setting a new one clears the old one in the same transaction.
- RULE-14 Role `customer_admin` is a `role_assignments` row (scope customer) created/revoked through 01; role `none` means a contact without login. Changing the role of a contact without `user_id` -> `409` `contact_has_no_account`.
- RULE-15 Removing a contact archives the row and sets the membership's `customer_id = null` (the user keeps their own reported tickets in `own` mode; removing the account is a 01 action). A customer admin cannot remove or demote the last customer admin (`409` `last_admin`); staff can.
- RULE-16 Move contact: target customer active and not archived; email uniqueness unchanged; membership repointed with `SetMemberCustomer`; role assignment re-created at the target as `customer_user` (admin flag kept only with `keep_role=true`, default false); old tickets keep their `customer_id` and stay visible to the contact only through `own` mode or shares; emits removed + added; audit `security`.
- RULE-17 Customer-admin guardrails (`/v1/me/customer/contacts`): invited email domain must be a **verified** domain of the customer (staff unrestricted); the check is lifted only when the workspace setting `customers.invite_any_domain` is true (default **false**, writable only by the instance superadmin, audit `security`; D-F14-7 answered, enforced in F02 `invites/domain_guard.go`, error `422 invite_domain_not_allowed` with `extensions.allowed_domains`); a customer admin invites `customer_user` only and promotion to admin is staff-only while `customer_admin_policy.can_grant_admin` stays false (D-F02-6); count and rate limits from `identity.CustomerAdminLimits` (`429` `invite_quota`, `409` `member_limit`); promotion to admin only if `CanPromote`; every action audited `security`; a customer admin never sees staff, other orgs, contact `source`, `phone` or `last_seen_at`.
- RULE-18 Pending approvals (join rule `mode='approval'`): listed to customer admins and staff; approve creates the contact (`source='auto_join'`) and activates the membership (seat check); reject sets the membership `removed`; decisions are final and audited.

**Domains**
- RULE-19 Domain: lower-case, `^[a-z0-9.-]+\.[a-z]{2,}$`, not in the free-mail deny-list (`422` `free_mail_domain`), unique per workspace (`409` `domain_taken`, naming the other customer to staff). Subdomains are separate entries (no wildcards).
- RULE-20 Verification method `dns` creates token `draqen-verify=<32 random bytes base64url>` expected as TXT at `_draqen-verify.<domain>`; job `customer.domain_verify` polls every 15 min for 72 h (resolver timeout 5 s, 3 tries, TXT only); method `attestation` (staff with `customer.domain.manage`) sets `verified_by_id`, audit `security`. Token cleared on success.
- RULE-21 Inbound sender resolution uses contacts first, then domains (verified or staff-entered; unverified domains still map for **email resolution** but never for joining). `auto_join` and `approval` join rules require `verified_at is not null` (01 check + `IsDomainVerified`).
- RULE-22 Removing a domain with a join rule -> `409` `domain_in_use` unless `remove_join_rule=true` (deletes the rule; existing members stay). Adding a domain with `join.mode` creates the 01 rule in the same transaction; failure rolls back both.

**Requests and demand**
- RULE-23 A request belongs to one customer for life (`customer_id` not patchable). Source values per 05.
- RULE-24 Link needs `customer_request.link` and `issue.update` on the issue's team and a visible issue (else `404`); linking the same pair twice is idempotent (200, no event); max 50 issues per request and 2000 requests per issue (`422` `link_limit`).
- RULE-25 Demand columns are recomputed for the touched issue ids inside the same transaction as link/unlink/delete/restore/ticket-merge/move; they never bump `issues.version` or `updated_at`; a sync packet is published through `issues.port.PublishDenormalised`.
- RULE-26 `demand_request_count` = non-deleted linked requests; `demand_customer_count` = distinct `customer_request_issues.customer_id`; `demand_revenue_cents` = sum over those distinct customers of `customers.arr_base_cents` (null counts 0; a currency without rate counts 0 and raises the FX notice). Revenue is never returned without `customer.financial.read` (null in the API, `403` when ordering by it).
- RULE-27 Ranking: `order_by=demand_customer_count|demand_request_count|demand_revenue_cents` and grouping by demand buckets are served by the issues list through 02's index 16; `GET /demand/top-requested` uses the same indexes with `LIMIT` behind the central visibility function; restricted issues are excluded and counted in `hidden_count`.
- RULE-28 Deleting a request unlinks it (recompute); restoring within 30 days relinks only while the issue still exists; purge hard-deletes links.
- RULE-29 Ticket merge (issues feature): `MoveRequestLinks(source, target)` moves links, dropping duplicates `(request_id, target)`, then recomputes both issues.

**Health**
- RULE-30 Health is off by default. Enabling queues a full recompute; disabling nulls `health_*` on all customers by a batch job and hides the badge. Only `status='active'` customers are scored.
- RULE-31 Score = round(100 x sum(w_i x s_i) / sum(w_i)) over computable signals; a signal without data (csat below `min_responses`) is dropped (recorded in `missing`) and weights renormalise; with fewer than 2 computable signals the score is null. Weights sum to 1.0 +/- 0.001 on save (`422` `weights_sum`).
- RULE-32 Band: `>= healthy_min` good, `>= watch_min` watch, else at_risk. Hysteresis: a customer leaves its current band only when the score passes the threshold by 2 points; `customer.health_changed` only on band change; the first computation emits nothing.
- RULE-33 Event-driven recompute is debounced 10 minutes per customer (job dedupe key); the nightly job at `recompute_cron` covers everyone; manual recompute is limited to 1/min/workspace.
- RULE-34 `health_signals` always stores normalised scores and weights so the badge is explainable; any monetary value would carry `currency` and `fx_version` (none in v1).

**Merge**
- RULE-35 Preconditions (`409`): source != target; both exist, not deleted, not archived, not already merged; no `running`/`undoing` merge involving either; no chain: the source must not be the target of an unfinalised merge and the target must not be the source of one (`merge_chain`). `confirm_name` equals the source name (`422`).
- RULE-36 Merge runs as job `customer.merge` (state `running`), per entity type in batches of 1000 in this order: `domain`, `join_rule`, `contact`, `member`, `role_assignment`, `request`, `request_issue`, `note`, `project_link`, `issue_share`, `external_ref`, `csat_survey`, `csat_response`, `issue_reporter`. Each batch first inserts `customer_merge_items`, then repoints. Rows owned by 01 (`member`, `join_rule`, `role_assignment`, `issue_share`) are repointed only through 01's API; `issue_reporter` = `issues.customer_id` through `issues.port.SetCustomerForIDs`.
- RULE-37 Conflicts: a contact with the same email on the target and a domain already on the target keep the **target** row; the dropped source row id goes to `source_snapshot.dropped`; the dropped contact's membership is repointed to the target and its contact row archived; counts reported in `customer.merged.skipped`.
- RULE-38 Scalar fields: target wins unless `field_choices[field]='source'`; target null fields are filled from the source (recorded so undo restores). Counters are recomputed, not summed; `last_activity_at` = max.
- RULE-39 During `running`, writes to the **source** return `409` `merge_in_progress`; at `merged` the source gets `merged_into_customer_id`, `status='archived'`, `archived_at`.
- RULE-40 After the merge, moved tickets follow the **target's** visibility mode, filter, hide label and assignee display (the dialog shows `newly_hidden/newly_visible`); SLA pins of the target apply; if the effective policy/calendar of a moved open ticket changes, enqueue `sla.rebase_customer`.
- RULE-41 Undo (`POST /customer-merges/{id}/undo`) is allowed while `state in (merged, failed)` and `now < undo_until`; the job (`state='undoing'`) repoints items back, restores the source row from `source_snapshot` and un-archives it. An item whose current owner is no longer the target (changed after the merge) is **skipped** and reported (`skipped_conflicts`, reason `changed_since_merge`); rows created on the target after the merge stay there. Result `customer.merge_reverted`.
- RULE-42 `undo_until = performed_at + customer_merge.undo_days` (default 7, max 30), read when the merge starts and frozen on the row. At `undo_until` job `customer.merge_finalize` (also swept by `tick-expiry` via index `(workspace_id, state, undo_until)`) sets `finalized`, deletes items, keeps the archived source; undo afterwards -> `409` `merge_finalized`.
- RULE-43 A failed batch retries 3 times (backoff 30 s); then `state='failed'`, `error` set, performer notified; retry with the same `Idempotency-Key` resumes; undo is allowed from `failed` for items already moved.

**Import and CRM**
- RULE-44 CSV import uses the 06 engine: UTF-8 (BOM tolerated), delimiter `, ; \t`, header required, <= 50,000 rows and <= 20 MB; dry run is default and yields a downloadable error CSV; `on_match=update` overwrites only **non-empty** cells; matching order: `external_id` column (kind `customer`, system `csv`) -> exact name (case-insensitive) -> create. `origin='imported'`, `origin_source='csv'`, `import_job_id` set. Rollback is 06's rollback (deletes created rows, restores updated ones from `before`).
- RULE-45 Contacts CSV requires `email` and (`customer_external_id` or `customer_name`); unknown customer -> row error; email owned by another org -> row error `contact_exists` (never silently moved).
- RULE-46 `batch-upsert`: <= 250 items, each in its own savepoint (one failing item does not fail the batch), idempotent on `(system, external_id)` plus `Idempotency-Key`; response lists `created|updated|unchanged|error` per index; creation stops at `customers.max`.
- RULE-47 Fields owned by an active CRM connector (06 `sync_field_sets` owner `external`) are read-only to users: PATCH returns `409` `field_owned_by_sync` listing the fields; the UI renders them locked with the connector name; `origin='synced'` customers show the connector link.
- RULE-48 A CRM connector writes customers only through the shared `Upserter` (same service as `batch-upsert`, `actor_type='sync'`), so rules, limits, audit and events are identical; deletion in the CRM archives (never deletes) the customer.

**Visibility**
- RULE-49 Effective mode: customer's `visibility_mode`, else workspace `customers.visibility_mode`, else `org`; forced `own` when the member has no `customer_id`. Team-scope values of `customers.visibility_mode` and `customers.hide_label_id` are ignored by predicates and rejected on write (`422` `team_scope_not_supported`, D-sd-17).
- RULE-50 Predicate order (05 7.2): hide label (label + children) beats everything; an explicit `issue_shares` grant (user or organisation) beats mode, filter and `visibility='internal'`; otherwise `visibility='customer_shared'` AND mode AND filter. Restricted (security-level) issues are additionally ANDed (05 7.7).
- RULE-51 The per-customer filter is saved only if it passes: JSON schema (`schema_version:1`), field whitelist (`team, type, status.category, priority, labels, components, project, created_at`, custom fields with `customer_visible`), <= 20 leaves, depth <= 4, compile dry run, cost check: `EXPLAIN (FORMAT JSON)` estimate > 100,000 rows -> level `slow` (saved with warning); > 1,000,000 -> `422` `filter_too_expensive`.
- RULE-52 Any change to mode, filter, hide label or assignee display: bumps `visibility_filter_version` when the filter changes, writes audit before/after, emits `customer.visibility_changed` (with `affected_estimate`), invalidates `CustomerScope` caches (key `(customer_id, filter_version)`, TTL 60 s plus explicit invalidation on the event) and enqueues `customer.visibility_recompute` so customer clients get sync tombstones. Evaluation is always at query time; there is no stored visible-ids cache.
- RULE-53 Assignee display precedence: `customers.assignee_display` > team setting `service_desk.show_assignee_to_customers` of the issue's team > workspace setting > `team`. `customers.show_*` toggles resolve team > workspace. Applied in issue objects, comment authors, history, notification emails and CSAT mails; a `customer_visible` field is effective only when its `customers.show_*` toggle is on (03 note).
- RULE-54 Customer-type actors cannot read or infer these settings: the `GET /customers/{own}` projection has no mode, filter, hide label; the shell's filter UI uses the `customer_visible` whitelist.

**Currency**
- RULE-55 Workspace currency `customers.currency` (default USD) is the `base` of `customers.fx_rates`; `rates[ccy]` = units of `ccy` per 1 base. Conversion: `base_major = ccy_major / rate`, rounded half-up to the base minor unit with each currency's ISO 4217 exponent (JPY 0, USD 2, KWD 3). Same currency = identity. Rates > 0 with <= 8 decimals; base absent from `rates`; <= 170 entries; unknown codes -> `422` `unknown_currency`.
- RULE-56 Missing rate: `arr_base_cents = null`, excluded from sums, sorted last, listed in `missing_currencies`; one `system_notice` per 24 h to `customer.tier.manage` holders; the list shows a "no rate" badge.
- RULE-57 `fx_version` = first 12 hex chars of SHA-256 of canonical JSON `{base, rates (sorted), as_of}`. Saving rates or base enqueues `customer.arr_rebase` (batch 1000, sets `arr_base_cents` and `arr_base_fx_version`), then `customer.demand_reconcile` and (health enabled) `customer.health_recompute`. Changing the base requires `confirm_rebase=true` (`422` otherwise).
- RULE-58 `as_of` older than 90 days sets `stale=true` (UI warning); no automatic rate fetch (D-sd-9: static admin table).

**Customer shell and ticket page**
- RULE-59 The layout is selected by `member_type='customer'` (guests get the same layout without Organisation). Navigation comes from `GET /v1/me/navigation`: `my_tickets`; `new_ticket` only if a form exists; `knowledge_base` only with `kb.read` and at least one customer-audience article; `organisation` only for customer admins; `profile`. A staff route typed manually shows the 403 page.
- RULE-60 `GET /v1/me/tickets` runs `VisibleIssues` with the CustomerScope; `scope=mine` adds `reporter_id = me`; `scope=org` adds nothing (in `own` mode equals mine plus shared); `scope=shared` = via an active `issue_shares` grant only. Sort `updated_at desc, id desc` (keyset); `state=open` = `status_category not in (completed, canceled)`. Search `q` uses FTS over title and external comments of visible issues only.
- RULE-61 Ticket page = issue detail component with the customer projection: only `customer_visible` fields, status as `customer_label`, assignee per RULE-53, **external comments only** (no Internal toggle or lock icon, no mention of staff-only users), attachments with `visibility='customer'`, worklogs only if `estimates.customer_visible_worklogs`, SLA due only if `customers.show_sla_due`, labels/components only if their toggles are on and the label is `customer_visible`.
- RULE-62 A field is editable only if `customer_editable`; the server rejects others with `403 forbidden` (`fields[]`) and the UI never renders inputs for them; comments are editable by the author within `comments.allow_edit_window_minutes`; an external comment cannot become internal.
- RULE-63 Reopen: button only when `status_category in (completed, canceled)` and `issue.reopen`; calls `POST /v1/issues/{id}/reopen`; `422 gate_failed` opens a **customer-safe gate dialog** (shows `gate.message` and `missing[].field` only for customer-editable fields, never rule ids); success appears in history.
- RULE-64 Customer replies: composer fixed to external; attachments up to the team limit with scan state shown; sending offline queues locally with a pending badge and the same `Idempotency-Key`.
- RULE-65 Hidden or unknown ticket (hide label, other org, restricted, deleted): `404 not_found` identical in body and timing to a non-existent key; the shell shows a not-found page linking to My tickets. A ticket merged into another visible ticket shows "This ticket was merged into KEY"; if the target is not visible: "closed as duplicate" without the key.
- RULE-66 CSAT: when a survey is open for the ticket (`state in (scheduled, sent)`, in-ticket delivery on) and the status category is completed, show the in-ticket prompt (1-5 stars + comment); answering calls `POST /v1/csat/responses`; the prompt disappears after answering and on reopen.
- RULE-67 New ticket: forms come from `intake_sources` kind `form` enabled for teams with `service_desk.enabled`; fields = effective customer-visible and customer-editable fields of the chosen type (`fieldconfig.CustomerForm`); title >= 3 chars; while typing the title (>= 3 chars, 300 ms debounce, max 1 request/s) the page calls KB search and shows up to 5 suggestions; "this solved it" records deflection (KB feature) and discards the draft; submit uses an `Idempotency-Key` created when the form opens; a failed submit keeps the draft; drafts autosave to IndexedDB (`draqen:<ws>:<user>`, key `ticket_draft:<form_id>`) and are wiped on sign-out.
- RULE-68 A customer without organisation (stub, free-mail) uses the shell normally, sees only own and shared tickets, has no Organisation item; the New ticket form creates the ticket with `customer_id = null` and `reporter_id = me`.
- RULE-69 Totals shown to customers use the same predicate; no count of hidden objects is ever returned to customers (`hidden_count` is staff-only).

**Counters and misc**
- RULE-70 `open_issue_count`, `breached_open_count`, `last_activity_at` are eventually consistent (<= 10 s p95) and reconciled nightly by `customer.counters_reconcile` (batch 500 customers, no events). The detail page shows live numbers from `summary` (computed query), not the cached columns. **Approximate where security levels are used (Michael's call under B93, owner decision pending, QD-14):** the cached columns are computed by a job without a user, and the restrictive policy `issues.security_level_guard` hides every issue under a security level from it, so in a workspace that uses security levels the cached `open_issue_count` and `breached_open_count` can be lower than the live numbers (list sorts and filters on them are approximate; the per-actor `summary` is exact for what the actor can see). The merged API repository defines a worker-only `customers.issue_counts` SECURITY DEFINER function, but the counter implementation's refresh and reconciliation SQL remains app-role and is not wired to it. **Doc gaps recorded (QD-13):** the counter SQL of 8.5 counts archived issues and merged-away sources although data-model 02 `LIVE` excludes archived issues, and F14 5.2 has no request event although data-model 05 names requests as a source of `last_activity_at`; B (exclude archived) and C (live-timer reading of breached) are pending alternatives behind a setting, not built.
- RULE-71 Notes are internal only, rich text, pinned first (max 5 pinned), edit/delete own (or all with the unconditioned grant), soft delete 30 days; mentions of customer-type users are refused.
- RULE-72 Every list endpoint is keyset-paged and index-backed; `count=true` runs a bounded count (`LIMIT 100001`) and returns `total_count` with `total_count_capped:true` when capped.
- RULE-73 User-facing errors are i18n keys under `customers.error.*` / `portal.error.*`; the API `message` is English and `extensions.i18n_key` carries the key.
- RULE-74 Roadmap shares per customer (D-F10-3 answered): a roadmap share restricted to one customer (`restrict_customer_id`, F10 RULE-55) shows **only projects linked to that customer through `customer_projects`**, intersected with `visibility='customer_visible'`; an org with no links gets an empty roadmap with a staff-facing warning at share creation. Link is `customer.edit` + `project.read` and unlink is `customer.edit` + `project.read` (RULE-76; Projects tab) and both emit `customer.project_linked|unlinked`, which F10 consumes to refresh live shares. The previous "all customer_visible projects" behaviour is gone; there is no fallback.
- RULE-75 Cross-company interplay (F02 RULE-70..75, Enterprise): customer organisations are **not** shared by organisation grants. When company B reads an issue of company A through an `organization_grants` row, the customer chip, customer name, requests and demand pill of A's customer are redacted (`customer: null`, `customer_hidden: true`) and B's customer-facing endpoints are unaffected; B never sees A's customers list, tiers or health. Test: leak matrix row "granted issue with customer" in `security_test.go`.
- RULE-76 Customer-project links (F14-U-08; owner answer Dec 22 2026, Option A; Michael's calls Dec 22 2026, not owner words): a customer has at most 500 live project links (hard cap, a fixed technical limit, NOT a plan or entitlement limit); linking a 501st returns `422 project_link_limit` (i18n key `customers.error.project_link_limit`). Unlinking requires `project.read` AND `customer.edit` (stricter than the earlier `customer.edit` alone), so a link to a project the actor cannot read cannot be probed or removed. Unlinking a project that is not linked returns `404 not_found`; linking a project that is already linked returns `409 conflict`.
- RULE-77 Customer note size limit (F14-U-08; owner answer Dec 23 2026, Option A, B92-NOTELIMIT1, covers the number 200000 as a fixed technical limit, NOT a plan or entitlement limit): the serialized note body envelope `{schema:1, doc}` (`body.json`) is at most 200000 bytes (`NoteMaxBytes` in the service). An over-limit note is refused `422`, field `body`, code `richtext_too_large`. The 200000 `maxLength` on the read-only `NoteBody.text` in `contract/customers.yaml` mirrors it and is not the enforced input check. The unit (bytes of the serialized envelope, not characters of `body.text`) and the error code are Michael's clarification from the built code (derived), not owner words; Michael tells the owner so the owner can object.

## 8. Backend design

### 8.1 Package layout (`internal/customers`, one handler per file <= ~80 lines)
```
internal/customers/
  service.go            // Service interface (2.2) + constructor wiring
  model.go              // Customer, Contact, Domain, Request, Tier, HealthConfig structs, JSON tags
  errors.go             // sentinel errors -> problem codes
  store/                // SQL only (pgx), one file per aggregate
    customers.go contacts.go domains.go requests.go notes.go tiers.go merges.go health.go projects.go list_query.go
  http/                 // chi handlers; each file exports Register(r chi.Router, d Deps)
    routes.go
    customers_list.go customers_create.go customers_get.go customers_patch.go customers_delete.go
    customers_archive.go customers_restore.go customers_groups.go customers_summary.go customers_tickets.go customers_activity.go
    settings_patch.go settings_preview.go
    contacts_list.go contacts_create.go contacts_patch.go contacts_delete.go contacts_invite.go contacts_move.go
    domains_list.go domains_add.go domains_remove.go domains_verify.go
    notes_list.go notes_write.go projects.go
    requests_list.go requests_write.go requests_link.go demand_issue.go demand_top.go
    merge_start.go merge_get.go merge_undo.go
    tiers.go health_config.go health_explain.go fx_rates.go display_settings.go
    import_start.go import_template.go batch_upsert.go
    me_customer.go me_contacts.go me_pending.go me_tickets.go me_ticket_form.go
  visibility/           // scope.go, filter_validate.go, filter_cost.go, preview.go, recompute_job.go, display.go
  fx/                   // table.go, convert.go, exponent.go, version.go, rebase_job.go
  demand/               // rollup.go, reconcile_job.go, consumer.go
  health/               // signals.go, normalise.go, compute.go, bands.go, job.go, consumer.go
  merge/                // plan.go, entities.go, run_job.go, undo_job.go, finalize_job.go, snapshot.go
  domains/              // verify_job.go, dns.go, resolve.go, joinrule.go
  contacts/             // link.go, consumer.go, admin_guard.go
  counters/             // refresh_job.go, reconcile_job.go, consumer.go
  importer/             // customers_adapter.go, contacts_adapter.go, template.go
  crm/                  // connector.go, registry.go, upsert.go, fieldowner.go
  events/               // emit.go (typed constructors for every event in 5.1)
  jobs/register.go
  testdata/fixtures.go
db/migrations/service_desk/f14_00{1..5}_*.sql
contract/customers.yaml
```

### 8.2 List query (hot path)
Keyset on `(sort_value, id)` with the indexes of 05 3.2 plus R-F14-1/2. Example for `order_by=name`:
```sql
SELECT c.* FROM customers c
WHERE c.workspace_id = $1 AND c.deleted_at IS NULL AND c.merged_into_customer_id IS NULL
  AND ($2::bool OR c.archived_at IS NULL)
  AND (lower(c.name), c.id) > (lower($3), $4)          -- cursor (omitted on first page)
  AND <compiled filter AST>                              -- whitelist 3.6, parameterised
  AND <scope predicate: c.id = ANY($5) when the actor has only customer-scoped grants>
ORDER BY lower(c.name), c.id
LIMIT $6 + 1;                                           -- index (workspace_id, lower(name), id)
```
Sorting by a nullable column uses `NULLS LAST`; cursor tuples carry a null flag `(is_null, value, id)`, implemented once in `store/list_query.go` for the 6 allowed sort fields. `include=tier,owner` is loaded after the page is chosen (`WHERE id = ANY($ids)`, one query each, no N+1). Text search `q`: `name ILIKE $q || '%'` or trigram `name % $q` (index `gin(name gin_trgm_ops)`), max 100 chars.

Groups: `SELECT tier_id, count(*) FROM customers WHERE workspace_id=$1 AND deleted_at IS NULL AND merged_into_customer_id IS NULL [AND filter] GROUP BY tier_id` (index `(workspace_id, tier_id)`); likewise `health_band`, `status`, `owner_id` (< 20 ms at 10k customers).

### 8.3 Health computation
```go
// health/compute.go
func ComputeWorkspace(ctx, ws) error {
  cfg := store.GetHealthConfig(ws); if !cfg.IsEnabled { return nil }
  since := now().AddDate(0, 0, -cfg.WindowDays); mid := since.Add(window/2)
  esc  := store.OpenEscalations(ws)           // map[customer]int
  brc  := store.SLABreaches(ws, since)        // map[customer]int
  csat := store.CsatAverages(ws, since)       // map[customer]{avg,n}
  vol  := store.VolumeTrend(ws, since, mid)   // map[customer]float64
  for batch := range customers.ActiveIDs(ws, 500) {
    for _, id := range batch {
      sigs, missing := map[string]Signal{}, []string{}
      sigs["open_escalations"]    = Signal{Value: esc[id], Score: clamp01(1 - float(esc[id])/p.OpenEscalations.BadAt)}
      sigs["sla_breaches"]        = Signal{Value: brc[id], Score: clamp01(1 - float(brc[id])/p.SLABreaches.BadAt)}
      if c := csat[id]; c.n >= p.Csat.MinResponses { sigs["csat"] = Signal{Value: c.avg, Responses: c.n, Score: (c.avg-1)/4} } else { missing = append(missing, "csat") }
      sigs["ticket_volume_trend"] = Signal{Value: vol[id], Score: clamp01(1 - clamp01(vol[id]/p.Volume.BadAt))}
      score, band, ok := Combine(cfg.Weights, sigs, prevBand, cfg.Bands)   // renormalise, hysteresis (RULE-31/32)
      store.SaveHealth(tx, id, score, band, snapshot(sigs, missing, cfg.WindowDays, fxVersion))
      if ok && prevBand != "" && band != prevBand { emit(customer.health_changed) }
    }
  }
}
```
Signal SQL (all bounded by `workspace_id` and the window):
```sql
-- open_escalations: open issues at risk or breached (sla_state is on issue_support, not on issues: corrected Dec 25 2026, api #264)
SELECT i.customer_id, count(*) FROM issues i
JOIN issue_support sp ON sp.workspace_id = i.workspace_id AND sp.issue_id = i.id
WHERE i.workspace_id=$1 AND i.customer_id IS NOT NULL AND i.deleted_at IS NULL
  AND i.status_category NOT IN ('completed','canceled') AND sp.sla_state IN ('at_risk','breached')
GROUP BY i.customer_id;
-- sla_breaches in window (distinct issues), index issue_sla (workspace_id, breached_at)
SELECT i.customer_id, count(DISTINCT s.issue_id) FROM issue_sla s JOIN issues i ON i.id = s.issue_id
WHERE s.workspace_id=$1 AND s.breached_at >= $2 AND i.customer_id IS NOT NULL AND i.deleted_at IS NULL GROUP BY 1;  -- live issues only (RULE-30; deleted_at added Dec 25 2026, api #264)
-- csat, index csat_responses (workspace_id, customer_id, created_at desc)
SELECT customer_id, avg(score)::float8, count(*) FROM csat_responses
WHERE workspace_id=$1 AND customer_id IS NOT NULL AND created_at >= $2 GROUP BY 1;
-- volume trend: (recent half - prior half) / greatest(prior half, 1); $3 = window midpoint
SELECT customer_id,
  (count(*) FILTER (WHERE created_at >= $3) - count(*) FILTER (WHERE created_at < $3))::float8
   / greatest(count(*) FILTER (WHERE created_at < $3), 1)
FROM issues WHERE workspace_id=$1 AND customer_id IS NOT NULL AND created_at >= $2 AND deleted_at IS NULL GROUP BY 1;
```
Event-driven recompute runs the same four queries with `AND customer_id = $n`. Nightly cost for 10k customers and 1M issues < 60 s; work is chunked by customer-id ranges so each statement stays < 5 s (`statement_timeout=15s`), in `dq-jobs-bulk`.

### 8.4 FX
```go
// fx/convert.go
type Table struct { Base string; Rates map[string]decimal.Decimal; AsOf time.Time; Version string }
func (t Table) Convert(cents int64, from string) (int64, bool) {
  if from == t.Base { return cents, true }
  r, ok := t.Rates[from]; if !ok || r.IsZero() { return 0, false }
  major := decimal.New(cents, -exp(from))                 // ISO 4217 exponent
  baseMajor := major.Div(r)                                // rate = units of `from` per 1 base
  return baseMajor.Shift(int32(exp(t.Base))).Round(0).IntPart(), true   // half-up
}
```
The table is read from `settings` once per request (cached 60 s, invalidated on `setting.updated`). `arr_base_cents` is written with `arr_cents`/`currency` in the same statement; job `customer.arr_rebase`:
```sql
UPDATE customers SET arr_base_cents = $conv, arr_base_fx_version = $v, updated_at = now()
WHERE workspace_id=$1 AND id = ANY($ids) AND arr_cents IS NOT NULL AND arr_base_fx_version IS DISTINCT FROM $v;  -- conversion done in Go per row, keyset batches of 1000
```

### 8.5 Demand rollup and counters
```sql
-- RecomputeDemand(tx, issueIDs): one set-based statement
WITH link AS (
  SELECT cri.issue_id, cri.request_id, cri.customer_id
  FROM customer_request_issues cri
  JOIN customer_requests r ON r.workspace_id=cri.workspace_id AND r.id=cri.request_id AND r.deleted_at IS NULL
  WHERE cri.workspace_id=$1 AND cri.issue_id = ANY($2)),                 -- index (workspace_id, issue_id)
per_customer AS (
  SELECT l.issue_id, l.customer_id, coalesce(c.arr_base_cents,0) AS arr
  FROM (SELECT DISTINCT issue_id, customer_id FROM link) l
  JOIN customers c ON c.workspace_id=$1 AND c.id=l.customer_id),
agg AS (
  SELECT i.id AS issue_id,
         (SELECT count(*) FROM link WHERE link.issue_id=i.id)                    AS req,
         (SELECT count(*) FROM per_customer p WHERE p.issue_id=i.id)             AS cust,
         (SELECT coalesce(sum(arr),0) FROM per_customer p WHERE p.issue_id=i.id) AS rev
  FROM issues i WHERE i.workspace_id=$1 AND i.id = ANY($2))
UPDATE issues i SET demand_request_count=a.req, demand_customer_count=a.cust, demand_revenue_cents=a.rev
FROM agg a WHERE i.workspace_id=$1 AND i.id=a.issue_id
  AND (i.demand_request_count, i.demand_customer_count, i.demand_revenue_cents) IS DISTINCT FROM (a.req, a.cust, a.rev)
RETURNING i.id;                                    -- ids go to issues.port.PublishDenormalised
```
Reconcile (`customer.demand_reconcile`): keyset over issues having demand or links in 2000-id chunks with the same statement; an ARR change of one customer enqueues a targeted reconcile over `SELECT issue_id FROM customer_request_issues WHERE customer_id=$1` (index `(workspace_id, customer_id, issue_id)`).

Counters refresh (per customer, coalesced 5 s):
```sql
UPDATE customers c SET open_issue_count = s.open_cnt, breached_open_count = s.breached_cnt
FROM (SELECT count(*) FILTER (WHERE status_category NOT IN ('completed','canceled'))                         AS open_cnt,
             count(*) FILTER (WHERE status_category NOT IN ('completed','canceled') AND sla_state='breached') AS breached_cnt
      FROM issues WHERE workspace_id=$1 AND customer_id=$2 AND deleted_at IS NULL) s      -- ix_issues_cust_cat
WHERE c.workspace_id=$1 AND c.id=$2 AND (c.open_issue_count, c.breached_open_count) IS DISTINCT FROM (s.open_cnt, s.breached_cnt);
```

### 8.6 Merge job (pseudocode)
```go
func RunMerge(ctx, m Merge) error {                            // state running
  for _, ent := range orderedEntities {                        // RULE-36
    var after uuid.UUID
    for {
      tx := begin(ws)
      ids, next := ent.SelectBatch(tx, m.Source, after, 1000)  // keyset by id
      if len(ids) == 0 { tx.Commit(); break }
      ids = ent.ResolveConflicts(tx, m, ids)                   // RULE-37: drop+record, repoint member of dropped contact
      insertItems(tx, m.ID, ent.Type, ids)                     // ON CONFLICT DO NOTHING (resume safe)
      ent.Repoint(tx, ids, m.Target)                           // through 01/02 APIs for foreign tables
      updateProgress(tx, m.ID, ent.Type, len(ids))
      tx.Commit(); after = next
    }
  }
  tx := begin(ws)
  applyScalarFields(tx, m)                                     // RULE-38, records field_choices
  markSource(tx, m)                                            // merged_into_customer_id, status archived
  recomputeCounters(tx, m.Target)                              // + health, demand_reconcile, sla.rebase_customer if binding differs
  setState(tx, m.ID, "merged"); emit(customer.merged); audit(security)
  enqueueDelayed("customer.merge_finalize", m.ID, m.UndoUntil)
  tx.Commit()
}
func UndoMerge(ctx, m Merge) error {                           // state undoing
  require(now < m.UndoUntil && m.State in {merged, failed})
  for ent in reverse(orderedEntities) { for batch in items(m, ent.Type) {
    still := ent.StillOnTarget(tx, ids, m.Target)              // current owner == target ?
    ent.Repoint(tx, still, m.Source); skipped += ids - still   // RULE-41
  }}
  restoreSourceRow(tx, snapshot); recomputeCounters(both); setState("undone"); emit(customer.merge_reverted)
}
```
Resume safety: a batch writes items before repointing and uses `ON CONFLICT DO NOTHING`; a restarted job re-selects the source rows not yet repointed.

### 8.7 Inbound sender resolution (provided to the email pipeline)
```go
func (s *svc) ResolveByEmail(ctx context.Context, email string) (Resolution, error) {
  e := strings.ToLower(strings.TrimSpace(email))
  if c := store.ContactByEmail(ctx, e); c != nil {            // index (workspace_id, lower(email))
    return Resolution{CustomerID: &c.CustomerID, ContactID: &c.ID, UserID: c.UserID, Method: "contact"}, nil
  }
  for _, d := range candidates(domainOf(e)) {                  // a.b.acme.com -> b.acme.com -> acme.com, max 4, free-mail never
    if dm := store.DomainByName(ctx, d); dm != nil {           // unique (workspace_id, domain)
      return Resolution{CustomerID: &dm.CustomerID, CreateContact: dm.CreateContactsFromEmail, Method: "domain"}, nil
    }
  }
  return Resolution{Method: "none"}, nil
}
```

### 8.8 CRM connector interface
```go
package crm // internal/customers/crm

type Connector interface {
    Key() string                       // "salesforce" | "hubspot" | "generic_crm" | "csv" | "api"
    Capabilities() Caps                // Pull, Push, Webhook bool
    FieldMap() []FieldRule             // customer field <-> external field, owner "external" | "draqen" | "both"
    Pull(ctx context.Context, cursor string, limit int) (Page, error)          // Page{Accounts, Contacts []External*, Next string, Deleted []string}
    Push(ctx context.Context, changes []Change) ([]PushResult, error)          // optional (Caps.Push)
    ParseWebhook(r *http.Request) ([]ExternalChange, error)                    // optional (Caps.Webhook)
}
type ExternalAccount struct {
    ExternalID, Name, Status, OwnerEmail, TierKey, Website, ContractPlan string
    ContractStart, ContractEnd *time.Time
    ARRCents *int64; Currency string; Domains []string; Raw json.RawMessage
}
// Shared writer used by batch-upsert, connectors and the CSV adapter:
func (u *Upserter) Upsert(ctx context.Context, actor Actor, system string, items []ExternalAccount, opts UpsertOpts) []Result
```
Launch ships four connectors: `api` (the public `batch-upsert`), `csv`, and native `salesforce` and `hubspot` (8.8.1). The credential-free two need no setup. A connector is scheduled by 06 `sync_connectors` (`tick-integrations`; cursor stored there). Field ownership comes from `FieldMap`, mirrored to `sync_field_sets`; `Upserter` enforces `field_owned_by_sync` for non-connector actors and records `external_refs(kind='customer', system=Key, external_id)`.

#### 8.8.1 Native connectors: Salesforce and HubSpot (launch, D-F14-5)
Both implement `crm.Connector` and the F20 `CRMAdapter` (type `salesforce` / `hubspot` registered in the F20 adapter registry; credentials vault, SSRF-safe HTTP, health state machine and OAuth state handling are reused from F20, nothing is re-implemented here). Entities: Account / Company -> customer, Contact -> customer contact. Writes always go through the `Upserter` (RULE-48).
- **OAuth app setup.** Salesforce: Connected App with OAuth 2.0 authorization-code + PKCE, scopes `api refresh_token offline_access`, production and sandbox login hosts, per-workspace client id/secret (or the instance-level app when `integrations.crm.shared_app=true`), API version pinned (`v61.0`), `My Domain` instance URL stored per connection. HubSpot: public app (OAuth, scopes `crm.objects.companies.read|write`, `crm.objects.contacts.read|write`, `crm.schemas.companies.read`, `oauth`), token refresh before expiry. The admin page walks through creating the app (copy callback URL, paste client id/secret), "Connect", "Test connection", "Disconnect" (revokes). Secrets are write-only and envelope-encrypted by F20 vault; disconnect keeps `external_refs`.
- **Field mapping UI and model.** `crm_field_maps` document per connector (versioned, stored in `sync_connectors.config`, mirrored to `sync_field_sets`): rows `{external_field, customer_field, direction pull|push|both, owner external|draqen|both, transform none|lower|trim|date|currency_minor|domain_list|enum_map}`; defaults seeded per connector (Name, Website -> domains, Industry -> custom field, Owner email, AnnualRevenue / `annualrevenue` -> ARR, tier from picklist via `enum_map`). Custom CRM fields discovered by `describe` (Salesforce `sobjects/Account/describe`, HubSpot properties API). Validation: required `ExternalID` and `Name`; type compatibility table; at most one mapping per customer field; unmapped fields ignored. A dry-run **preview** pulls 20 sample records and shows the mapped customer and the diff, no writes.
- **Sync schedule.** Per connector: manual, every 15 min (min), hourly, daily at HH:MM in workspace time zone (`schedule_cron`); incremental by cursor (`SystemModstamp` / `hs_lastmodifieddate`); "Sync now" button; initial backfill is paged and resumable; deleted/merged CRM records archive the customer (RULE-48). Webhook push (Salesforce Change Data Capture / HubSpot webhooks) is optional and only triggers an early pull.
- **Conflict policy.** `conflict_policy`: `field_owner` (default: per-field owner in the map decides), `crm_wins`, `draqen_wins`, `newest_wins` (compare `updated_at` vs CRM modstamp, tie -> CRM). Conflicts are recorded in `crm_sync_conflicts` view data (field, both values, decision) and shown in the run report; push of `both` fields uses the same policy; loop prevention via `actor_type='sync'` origin tag and value-equality skip.
- **Rate limits and errors.** Token-bucket per connection: Salesforce respects `Sforce-Limit-Info` (stop at 80 % of daily API allocation, resume next window, notify), HubSpot 100 req/10 s burst and daily cap with `Retry-After`; 429/503 exponential backoff with jitter (1 s .. 5 min, 6 attempts); per-page size 200 (SF) / 100 (HubSpot); a run that fails keeps its cursor and is marked `partial`; 3 consecutive failed runs set the connection `error` and `system_notice` to admins; 401 -> `needs_reauth`.
- **API (all under `/v1/customers/crm`, atom `customer.manage` + entitlement `crm_<system>`):** `GET /connections`, `POST /connections/{system}/oauth/start`, `GET /connections/{system}/oauth/callback`, `POST /connections/{id}/test`, `DELETE /connections/{id}`, `GET|PUT /connections/{id}/mapping`, `POST /connections/{id}/mapping/preview`, `GET /connections/{id}/fields`, `GET|PUT /connections/{id}/schedule`, `PUT /connections/{id}/conflict-policy`, `POST /connections/{id}/sync`, `GET /connections/{id}/runs` (+`/{run}/conflicts`). Errors: `crm_not_connected` 409, `crm_rate_limited` 429 (`retry_after`), `crm_mapping_invalid` 422.
- **Events:** `crm_sync.completed|failed`, `crm_connection.created|disconnected|needs_reauth` (06 events request); audit level `security` for connect/disconnect/credential changes, `log` for mapping/schedule edits.

### 8.9 Visibility settings save and preview
```go
func SaveCustomerSettings(ctx context.Context, id uuid.UUID, in SettingsPatch) error {
  tx := begin(ws); c := store.LockCustomer(tx, id)             // SELECT ... FOR UPDATE
  checkVersion(c, in.ExpectedVersion)
  if in.FilterSet {
    validate(in.Filter)                                        // schema, whitelist, <=20 leaves, depth 4
    if filterCost(tx, in.Filter).Level == "refused" { return Unprocessable("filter_too_expensive") }
  }
  if in.HideLabelID != nil { requireLabelExists(tx, *in.HideLabelID) }
  store.UpdateVisibility(tx, id, in)                           // bumps visibility_filter_version if filter changed; version+1
  audit.Log(tx, "customer.visibility_changed", before, after)
  events.Emit(tx, VisibilityChanged{Scope: "customer", CustomerID: id, AffectedEstimate: estimate(tx, id)})
  jobs.Enqueue(tx, "customer.visibility_recompute", payload{id}, dedupe)
  return tx.Commit()
}
// filterCost: compile -> EXPLAIN (FORMAT JSON) SELECT 1 FROM issues i WHERE i.workspace_id=$1 AND i.customer_id=$2 AND <filter_sql>; read Plan."Plan Rows".
```
`preview` computes, for the proposed settings, two bounded counts (`LIMIT 100001`): issues of the customer visible under the old settings but not the new (newly hidden) and vice versa, evaluated for the `org` viewer shape; `own`-mode flips are reported only inside `affected_estimate`.

### 8.10 Jobs and schedulers
| Job kind | Trigger | Queue | Idempotency / limits |
|---|---|---|---|
| `customer.merge`, `customer.merge_finalize` | API; delayed + `tick-expiry` sweep | `dq-jobs-bulk` | batch 1000; resumable |
| `customer.health_recompute` | nightly (`recompute_cron`), events (10 min debounce), manual | `dq-jobs-bulk` | dedupe `ws:customer`; chunked |
| `customer.demand_reconcile` | nightly 04:00 UTC, FX/ARR change | `dq-jobs-bulk` | 2000 issues per statement |
| `customer.counters_refresh` / `customer.counters_reconcile` | events (5 s coalescing) / nightly 04:30 UTC | `dq-jobs-default` / bulk | |
| `customer.visibility_recompute` | `customer.visibility_changed` | `dq-jobs-bulk` | 1000 issues per batch, emits `issue.visibility_changed` at <= 2000/s |
| `customer.domain_verify` | domain added | `dq-jobs-default` | every 15 min for 72 h |
| `customer.arr_rebase` | FX/ARR/currency change | `dq-jobs-bulk` | skips rows at the current `fx_version` |
| `customer.import_apply` | 06 import engine | `dq-jobs-bulk` | |
| `customer.purge` | daily | `dq-jobs-bulk` | soft-deleted > 30 days; tombstone if referenced |

### 8.11 Transactions and outbox
Every mutating handler: begin tenant tx -> authz -> entitlement/limit -> write rows -> outbox events -> audit -> commit. No network I/O inside a transaction (DNS checks, email, and any 01 call that sends mail run in jobs or after commit); 01 calls that only touch the database run **inside** the transaction through the passed `tx`. Jobs are enqueued inside the tx through the transactional jobs outbox.

## 9. UI design

Two feature folders: staff `src/features/customers/`, customer shell `src/features/customer-portal/`. Both are lazy chunks and run inside the Shadow DOM (ADR-003): popovers, menus, dialogs and toasts render into the shell's portal container inside the shadow root.

### 9.1 Routes
| Route | Layout | Component | Permission |
|---|---|---|---|
| `/customers` | staff | `CustomersPage` | `customer.read` |
| `/customers/:slug` (`?tab=overview|contacts|tickets|requests|projects|sla|activity|settings`) | staff | `CustomerDetailPage` | `customer.read` |
| `/customers/requests` | staff | `RequestsPage` (global list) | `customer_request.read` |
| `/admin/customers` (Tiers, Health, Currency, Display, Import) | admin | `CustomerAdminPage` | per section atom |
| `/tickets`, `/tickets/new`, `/tickets/:key` | customer | `customer-portal/*` | `issue.read` / `issue.create` |
| `/kb`, `/kb/:slug` | customer | KB feature | `kb.read` |
| `/organisation` | customer | `OrganisationPage` | `customer.org.member.manage` |
| `/profile` | customer | preferences (reduced) | `me.profile.edit` |

### 9.2 Staff components (`src/features/customers/`)
| Component | Props (key ones) | States and behaviour |
|---|---|---|
| `CustomersPage` | none | Header (title, count, **New customer**, view tabs from saved views `entity_type=customer`, filter `F`, display `Shift+V`, group by), `CustomerTable`. Loading: cached rows instantly, skeleton only on first-ever load. Empty (none): onboarding card (create, import CSV). Empty (filter): "No customers match" + clear. Error: retry with request id. Forbidden: 403 page. Offline: read-only banner, create disabled. |
| `CustomerTable` | `rows, columns, groupBy, onOpen` | Virtualised, 44 px rows. Columns: Name (+logo), Tier chip, Owner avatar, Open tickets (+breached badge), SLA health (bar `breached_open_count/open_issue_count`), ARR (`arr_base`, original on hover; column hidden without financial read), Last activity, Health badge. Roving tabindex, `X` select, bulk: set owner, set tier, archive (confirm). |
| `HealthBadge` | `score, band, onExplain` | Colour + icon + text (Good, Watch, At risk). Disabled health: nothing; not computed: "n/a". Click opens `HealthPopover` (signals with bars, weights, missing, window, computed at). |
| `CreateCustomerDialog` | `onCreated` | Name (autofocus), tier, owner, domains (chips), ARR+currency (financial only), website; duplicate-name hint from local index; `Mod+Enter` submits. |
| `CustomerDetailPage` | `slug, tab` | Header (logo, name, tier, status menu, health badge, owner, **Merge**, **Archive**, more), tab bar, panels lazy per tab. Merged-away customer: banner linking to the target. |
| `OverviewTab` | `customer` | Inline-editable properties (optimistic), description (rich text), domains list, pinned notes, KPIs from `summary`, top requests, contract card; synced fields show a lock + connector name. |
| `ContactsTab` | `customerId` | Table (name, email, title, role, status, last seen), `AddContactDialog`, row menu (invite/resend, make primary, change role, move via `MoveContactDialog`, remove); pending approvals section on top. |
| `TicketsTab` | `customerId` | Embeds the issue list component with fixed filter `customer = id`, open/closed/all toggle, support-oriented columns; local query engine when issues are in the store, else server. |
| `RequestsTab` | `customerId` | List (title/excerpt, source icon, state chip, contact, linked issue chips, `needs_priority`), `CaptureRequestDialog` (`N` in tab), link/unlink via issue picker, state menu. |
| `ProjectsTab` | `customerId` | Linked projects, link picker (`project.read`), unlink. |
| `SlaContractTab` | `customerId` | Contract card (plan, start/end, renewal badge when <= 60 days, ARR original + base), tier, pinned SLA policy/calendar pickers, effective binding read-out (source customer/tier/none), "applies to N open tickets". |
| `ActivityTab` | `customerId` | Keyset infinite list of `customer_events` with actor, summary, diff chips; type filter. |
| `SettingsTab` | `customerId` | `VisibilityForm` (mode Inherit/Organisation/Own tickets; hide label picker with "inherit"; assignee display select; filter editor reusing the saved-view builder with the 3.2.1 whitelist), live validation, `PreviewPanel` (calls `settings/preview`: "N tickets become hidden, M visible; filter cost ok/slow"); save asks confirmation when `newly_hidden > 0`. `DomainsPanel` (add, TXT name/value with copy, status chips, join mode select, attest button). Danger zone (delete with name confirmation). |
| `MergeDialog` | `source` | Step 1 pick target (excludes source and merged), step 2 counts + field conflict table (tier, owner, ARR, SLA pins; radio source/target) + visibility preview, step 3 type source name, submit. Then progress toast (poll `GET /customer-merges/{id}` every 2 s or SSE) and banner "Merged. Undo until <date>" with **Undo**. |
| `CustomerAdminPage` | | `TiersSection` (reorder with keyboard alternative, colour, default, pinned SLA, archive with "move customers to"), `HealthSection` (enable, window, weight sliders with live sum, band thresholds, advanced `signal_params`, "Recompute now"), `CurrencySection` (workspace currency, rate rows, as-of, stale/missing warnings, CSV paste), `DisplaySection` (workspace and per-team toggles: assignee display, labels, components, SLA due, priority, type; workspace visibility mode and hide label), `ImportSection` (entity, upload, mapping, dry-run report, start, progress, rollback). |
| `TopRequestedWidget` | `by, teamId, projectId` | Dashboard widget (registered with 04): ranked issues with demand pills (customers, requests, revenue for financial readers). |
| `DemandPanel` | `issueId` | Issue detail sidebar section for staff: demand counters, requests, link button; lazy. |
| `CustomerPicker` | `value, onChange, allowNone` | Local-index search (< 50 ms), server fallback above 20k customers; used by issue create/detail, requests, merge. |
| `useCustomerContext(customerId)` | hook | Data for the support queue's customer context panel: card (tier, SLA binding, health), contact history, recent tickets, open requests, pinned notes, projects, flags. |

### 9.3 Customer shell components (`src/features/customer-portal/`)
| Component | Behaviour |
|---|---|
| `PortalShell` | Simplified layout chosen by `member_type`: top bar (workspace logo/name, nav My tickets, New ticket, Knowledge base, Organisation (if allowed), KB search, notification bell, profile menu). Phones: bottom tab bar (My tickets, New, KB, Menu). No sidebar, teams, cycles or staff command menu entries. Branding tokens from the workspace. |
| `MyTicketsPage` | Tabs **Mine / Organisation / Shared with me** (Organisation only in `org` mode), open/closed toggle, search, table on desktop and card list on phones, keyset infinite scroll (windowed). Columns: key, title, status (customer label), updated, requester (org tab), assignee display. Empty states per tab with a New ticket button. RTK Query `listMyTickets` with persisted last-page cache (IndexedDB) so the page opens instantly and revalidates. |
| `NewTicketPage` | Form picker (when > 1 form), dynamic fields from `getMyTicketForm`, attachments dropzone (progress, scan state), `DeflectionSuggestions` (KB search), draft autosave, submit `Mod+Enter`, success view with link and key. |
| `TicketPage` | Issue detail in customer mode (RULE-61..66): header (key, title, status chip), meta card (requester, created/updated, assignee display, priority if enabled), description, editable fields (only `customer_editable`), conversation (external comments, composer without internal toggle), attachments, history (whitelisted events), `ReopenButton`, `CsatPrompt`, merged banner. Realtime via SSE invalidation of `issue:{id}` or 20 s polling in Lambda mode. |
| `OrganisationPage` | Org name and logo; for customer admins a members table (invite dialog with domain hint, role select, remove with confirm, pending approvals). Plain users do not get the item. |
| `GateDialogCustomer` | Customer-safe rendering of `gate_failed` (RULE-63). |

### 9.4 Sync-store entities, local indexes, mutations (ADR-012)
| Entity (slice) | Scope | Local indexes | Notes |
|---|---|---|---|
| `customers` (light) | staff; bootstrap up to 20,000 rows: `id, name, slug, status, tier_id, owner_id, open_issue_count, breached_open_count, health_band, health_score, last_activity_at, logo_url, merged_into_customer_id`; never financial fields | by `tier_id`, `owner_id`, `status`, `health_band`, name prefix | financial and contract data fetched per detail page (`include=financial`), kept in RTK Query cache only (not persisted to IndexedDB) |
| `customer_tiers` | staff | by id | tiny |
| `customer_contacts`, `customer_requests`, `customer_notes`, `customer_projects` | per detail page (RTK Query, 60 s cache) | | PII not in bootstrap |
| `customer_health_config`, `fx_rates` | admin pages only | | |
| customer shell | no sync slices; server-driven lists via RTK Query with persisted last-page cache (`my_tickets:{scope}:{state}`), ticket page cached 5 min | | ADR-012 point 5 |

Mutations: customer PATCH (optimistic on light fields; `409` rolls back with "Updated by X" and reload), bulk tier/owner (optimistic, one toast with Undo `Mod+Z` for 10 s calling the inverse PATCH), contacts (optimistic list edit), request create (optimistic insert with temp id replaced on response), link/unlink (optimistic chip; demand counters from the response), merge (not optimistic: job status). Shell: comment send (optimistic append with pending badge), reopen (waits for `200` or gate), field edit (optimistic). Server fallbacks: customer picker above 20k customers, filters not computable locally (`domains.domain`, `has_open_requests`), any financial sort/filter, `groups`.

### 9.5 Keyboard shortcuts (see `08-keyboard-shortcuts.md`; additions are proposals for `shortcuts.json`)
| Context | Keys | Action | Status |
|---|---|---|---|
| global staff | `G` then `U` | Customers | proposal |
| `/customers` | `J/K`, `Enter`, `X`, `Shift+X`, `Mod+A`, `F`, `Shift+V`, `Alt+V` | navigate, select, filter, display, save view | existing |
| `/customers` | `N` | New customer (global `C` keeps creating issues) | proposal |
| customer detail | `1` ... `8` | switch tabs in order | proposal |
| customer detail | `E` | edit focused property | proposal |
| requests tab | `N` | capture request | proposal |
| anywhere | `Mod+K` -> "Merge customer..." | command menu entry | |
| dialogs | `Mod+Enter` submit, `Esc` close | | existing |
| customer shell | `C` | New ticket (global create maps to the page) | existing mapping |
| customer shell | `G` then `M` | My tickets | existing mapping |
| customer shell | `G` then `K` | Knowledge base | proposal |
| customer shell | `/` | focus KB search | existing |
| ticket page | `Mod+Enter` | send reply | existing |

Single-letter keys never fire inside inputs; chords time out at 1 s (KeymapProvider).

### 9.6 i18n keys (`customers.*` staff, `portal.*` shell; sources `locales/en/customers.json`, `portal.json`)
`customers.title`, `.new`, `.empty.none|filter`, `.col.name|tier|owner|open|sla|arr|last_activity|health`, `.status.prospect|active|churned|archived`, `.health.good|watch|at_risk|na`, `.health.signal.open_escalations|sla_breaches|csat|ticket_volume_trend`, `.health.missing`, `.tab.overview|contacts|tickets|requests|projects|sla|activity|settings`, `.contract.plan|start|end|arr|renewal_in`, `.contacts.add|invite|resend|primary|move|remove|role.admin|role.user|role.none|status.active|invited|disabled|pending`, `.domains.add|verify|txt_name|txt_value|verified|pending|attest|join.mode.match_only|approval|auto_join`, `.requests.capture|source.manual|email|call|slack|api|portal|import|state.open|addressed|declined|link|unlink|demand`, `.demand.customers|requests|revenue|top`, `.visibility.title|mode.inherit|org|own|hide_label|assignee_display|filter|preview.hidden|visible|cost.ok|slow|refused|confirm`, `.merge.title|pick_target|conflicts|confirm_name|running|done|undo|undo_until|failed|chain`, `.import.entity|upload|mapping|dry_run|errors|start|rollback`, `.fx.title|base|rates|as_of|stale|missing|rebase_confirm`, `.locked_by_sync`, `.error.name_taken|contact_exists|email_belongs_to_staff|domain_taken|free_mail_domain|domain_in_use|has_active_members|merge_in_progress|merge_chain|merge_finalized|filter_too_expensive|weights_sum|arr_currency_pair|field_owned_by_sync|last_admin|seat_limit_reached|limit_reached`; `portal.nav.my_tickets|new_ticket|knowledge_base|organisation|profile`, `portal.tickets.tab.mine|org|shared`, `portal.tickets.empty.*`, `portal.tickets.state.open|closed`, `portal.ticket.reopen|reopened|merged_into|closed_duplicate|attachments|add_reply|send|pending|not_found`, `portal.new.title|form|deflection.title|deflection.solved|submit|success|draft_saved`, `portal.org.title|invite|role|remove|pending|approve|reject|domain_hint|last_admin`, `portal.csat.prompt|thanks`, `portal.error.*`. ICU plurals; no concatenated sentences; dates and currency via `Intl` in the user's locale; ARR always shows the currency code. CI checks `en-XA` and `de`.

### 9.7 Accessibility
Tables are `role="grid"` with roving tabindex and `aria-selected`; sortable headers use `aria-sort`; health and SLA status never by colour alone (icon + text); dialogs trap focus inside the shadow root and return focus to the trigger; preview results announced via `aria-live="polite"`; merge/import progress uses `role="progressbar"` with text; every input has a visible label and `aria-describedby` for errors; touch targets >= 44 px in the shell; `prefers-reduced-motion` disables slides; tier reordering has Up/Down buttons and `Alt+Up/Down`; the shell meets WCAG 2.2 AA (contrast >= 4.5:1; the branding editor warns below it).

### 9.8 Responsive and smoothness rules (ADR-012, `15-performance-budget.md`)
- Staff: table from 1024 px; below, a card list with the same virtualisation; detail tabs become a scrollable bar; dialogs go full-screen on phones.
- Customer shell is phone-first: single column, bottom tab bar, sticky reply composer above the keyboard (`visualViewport`), no hover-only controls, pull-to-refresh.
- Interaction < 100 ms perceived: list opens from cache without spinner; detail header from the light `customers` slice instantly; heavy tabs lazy with prefetch on tab hover/focus; animations 120-180 ms transform/opacity only; none during virtual scroll; focus never lost on re-render; skeletons only on first-ever load; toasts with Undo; at most two stacked modals; route changes prefetched on hover/idle; View Transitions for list -> detail where supported.
- Budgets: customers chunk < 60 KB gz; portal first load (shell + My tickets, excluding editor) < 45 KB gz, LCP < 2 s on slow-4G emulation; 10k-row list at 60 fps; `GET /v1/customers` p95 < 150 ms.
- Shadow DOM: all overlays (pickers, filter builder, dialogs, toasts, date pickers) mount into the shell portal root; focus restore and `composedPath()` handling in the KeymapProvider; stylesheets adopted into the shadow root; file inputs and drag-drop use shadow-aware event targets; `draqen:navigate` emitted on route change (`/customers/:slug`, `/tickets/:key`).

## 10. Work units

Sizes: S <= 0.5 day, M 1-2 days, L ~3 days. Interfaces of section 2 are mocked in U-02 so units are not blocked by other features.

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| U-01 | Migrations f14_001..005 | infra | `db/migrations/service_desk/f14_001_customers_arr_base.sql`, `f14_002_merge_states.sql`, `f14_003_customer_projects.sql`, `f14_004_health_signal_params.sql`, `f14_005_issue_index_cust_cat.sql` | 05 migrations 3-5 | applies on a DB with 1M issues in < 5 min (index concurrently); RLS on `customer_projects`; up/down idempotent; `EXPLAIN` of list queries uses the new indexes | M | U-02, U-03 |
| U-02 | Fixtures, mocks, seed | infra | `internal/customers/testdata/fixtures.go`, `mock_identity.go`, `mock_issues.go`, `mock_settings.go`, `src/features/customers/mocks/handlers.ts`, `src/features/customer-portal/mocks/handlers.ts` | none | seed: 3 tiers, 200 customers (10k via flag), 2000 contacts, 500 requests, 3 merged customers; MSW bodies validate against `contract/customers.yaml` | M | U-01, U-03 |
| U-03 | OpenAPI contract + generated stubs | docs | `contract/customers.yaml` (from 4.3), `internal/customers/http/api_gen.go`, `src/features/customers/api/types.ts` | none | Spectral clean, all `$ref` resolve, Go + TS generation compiles | S | U-01, U-02 |
| U-04 | Customers store + list/get/create/patch | api | `store/customers.go`, `store/list_query.go`, `http/customers_list.go`, `customers_create.go`, `customers_get.go`, `customers_patch.go`, `http/routes.go`, `service.go`, `model.go`, `errors.go` | U-01, U-03 | RULE-1..9; keyset on the 6 sorts; financial stripping; `expected_version` 409; list p95 < 150 ms at 10k rows | L | U-05, U-06 |
| U-05 | Tiers, archive/restore/delete/groups/summary/activity | api | `store/tiers.go`, `http/tiers.go`, `customers_archive.go`, `customers_restore.go`, `customers_delete.go`, `customers_groups.go`, `customers_summary.go`, `customers_activity.go` | U-04 | RULE-2, 4, 5, 6; tier archive needs move; summary equals counters; groups < 20 ms at 10k | M | U-06, U-07 |
| U-06 | Contacts and customer-admin linkage | api | `store/contacts.go`, `contacts/link.go`, `contacts/admin_guard.go`, `http/contacts_list.go`, `contacts_create.go`, `contacts_patch.go`, `contacts_delete.go`, `contacts_invite.go`, `contacts_move.go` | U-04, mock identity | RULE-10..16; race test (concurrent creates of one email -> one success); move keeps tickets | L | U-05, U-07 |
| U-07 | Domains, verification, join rules, `ResolveByEmail` | api | `store/domains.go`, `domains/verify_job.go`, `domains/dns.go`, `domains/resolve.go`, `domains/joinrule.go`, `http/domains_list.go`, `domains_add.go`, `domains_remove.go`, `domains_verify.go` | U-04, mock identity | RULE-19..22; fake-resolver DNS check; auto_join needs verified; parent-domain resolution; `IsDomainVerified` contract test | M | U-05, U-06 |
| U-08 | Notes and projects | api | `store/notes.go`, `store/projects.go`, `http/notes_list.go`, `notes_write.go`, `projects.go` | U-04 | RULE-71; `own_only` edit; link/unlink events | S | U-09 |
| U-09 | Requests, link, demand rollup | api | `store/requests.go`, `demand/rollup.go`, `demand/consumer.go`, `demand/reconcile_job.go`, `http/requests_list.go`, `requests_write.go`, `requests_link.go`, `demand_issue.go`, `demand_top.go` | U-04, mock issues | RULE-23..29; rollup in same tx; no `issues.version` bump; revenue null without financial; top-requested uses 02 index 16 (EXPLAIN test) | L | U-08, U-10 |
| U-10 | FX table, ARR rebase, currency | api | `fx/table.go`, `fx/convert.go`, `fx/exponent.go`, `fx/version.go`, `fx/rebase_job.go`, `http/fx_rates.go` | U-04 | RULE-3, 55..58; property tests (JPY/KWD/USD, half-up, identity); rebase idempotent; missing-rate notice dedupe | M | U-09, U-11 |
| U-11 | Health config, computation, explain | api | `health/signals.go`, `normalise.go`, `compute.go`, `bands.go`, `job.go`, `consumer.go`, `store/health.go`, `http/health_config.go`, `health_explain.go` | U-04, U-05 | RULE-30..34; golden tests of score/bands/hysteresis; nightly job on 10k customers < 60 s; weights validation | L | U-10, U-12 |
| U-12 | Counters and reconcile | api | `counters/refresh_job.go`, `counters/reconcile_job.go`, `counters/consumer.go` | U-04, R-F14-8 | RULE-70; consumer idempotent; lag <= 10 s p95 in integration; reconcile repairs injected drift | M | U-11, U-13 |
| U-13 | Visibility: settings, validation, preview, recompute, display settings | api | `visibility/scope.go`, `filter_validate.go`, `filter_cost.go`, `preview.go`, `recompute_job.go`, `display.go`, `http/settings_patch.go`, `settings_preview.go`, `display_settings.go` | U-04, search compiler (mock) | RULE-49..54; scope cache invalidation; cost levels; event + audit; team-scope mode write rejected | L | U-12, U-14 |
| U-32 | Customer visibility fragment provider | api | `internal/customers/visibility/filter.go` | U-05, U-06 | `customers.VisibilityFilter(ctx context.Context, tx pgx.Tx, customerID uuid.UUID) (visibility.Fragment, error)` (F00 `visibility.LayerProvider` contract; replaces the `(frag, args, err)` spelling used by F04). Test: customer sees only `customer_shared` issues of own org; tenant isolation | S | F04-U17 |
| U-14 | Merge (run, undo, finalize) | api | `merge/plan.go`, `entities.go`, `run_job.go`, `undo_job.go`, `finalize_job.go`, `snapshot.go`, `store/merges.go`, `http/merge_start.go`, `merge_get.go`, `merge_undo.go` | U-04, U-06, U-07, U-09, mocks of 01/02 | RULE-35..43; resumable after kill mid-batch; undo restores exact snapshot; 7-day boundary with fake clock; chain refused | L | U-13, U-15 |
| U-15 | CSV import adapters + template | api | `importer/customers_adapter.go`, `importer/contacts_adapter.go`, `importer/template.go`, `http/import_start.go`, `import_template.go` | U-04, U-06, 06 engine mock | RULE-44, 45; 50k-row dry run < 60 s; error CSV; rollback test | M | U-14, U-16 |
| U-16 | CRM interface, upserter, batch-upsert | api | `crm/connector.go`, `crm/registry.go`, `crm/upsert.go`, `crm/fieldowner.go`, `http/batch_upsert.go` | U-04, U-06, U-07 | RULE-46..48; per-item savepoints; idempotent replay; field-owner lock test | M | U-15 |
| U-17 | Customer shell API (`/v1/me/*`) | api | `http/me_customer.go`, `me_contacts.go`, `me_pending.go`, `me_tickets.go`, `me_ticket_form.go` | U-06, U-13, mock issues | RULE-17, 18, 59..61, 68; customer actor gets 403 on every other F14 path; own/org/shared scopes verified | L | U-14..U-16 |
| U-18 | Events, jobs registration, audit wiring | api | `events/emit.go`, `jobs/register.go` | U-04 | every event of 5.1 has a typed constructor tested against the catalogue payload; jobs registered with queues | S | most |
| U-19 | UI: customers list | ui | `src/features/customers/CustomersPage.tsx`, `CustomerTable.tsx`, `HealthBadge.tsx`, `CreateCustomerDialog.tsx`, `store/customersSlice.ts`, `hooks/useCustomersQuery.ts`, `routes.tsx` | U-02, U-03 | 10k rows at 60 fps (Playwright trace); keyboard nav; empty/loading/error/forbidden/offline states; saved views | L | U-20, U-22 |
| U-20 | UI: detail (overview, contacts, projects, activity) | ui | `CustomerDetailPage.tsx`, `tabs/OverviewTab.tsx`, `ContactsTab.tsx`, `ProjectsTab.tsx`, `ActivityTab.tsx`, `dialogs/AddContactDialog.tsx`, `MoveContactDialog.tsx` | U-02, U-03 | optimistic edit + rollback on 409; synced-field lock; pending approvals; a11y checks | L | U-19, U-21 |
| U-21 | UI: tickets, requests, SLA/contract, demand panel, top-requested widget | ui | `tabs/TicketsTab.tsx`, `RequestsTab.tsx`, `SlaContractTab.tsx`, `dialogs/CaptureRequestDialog.tsx`, `DemandPanel.tsx`, `TopRequestedWidget.tsx`, `hooks/useCustomerContext.ts` | U-02, U-03 | request capture inserts optimistic row; link updates demand pill from response; widget hides revenue without financial read | L | U-20, U-22 |
| U-22 | UI: settings tab (visibility, domains) and merge dialog | ui | `tabs/SettingsTab.tsx`, `VisibilityForm.tsx`, `PreviewPanel.tsx`, `DomainsPanel.tsx`, `dialogs/MergeDialog.tsx`, `MergeProgress.tsx` | U-02, U-03 | preview before save, confirm when `newly_hidden>0`; copyable DNS instructions; merge flow with progress + Undo banner (fake-clock e2e) | L | U-19..U-21 |
| U-23 | UI: admin sections | ui | `admin/CustomerAdminPage.tsx`, `TiersSection.tsx`, `HealthSection.tsx`, `CurrencySection.tsx`, `DisplaySection.tsx`, `ImportSection.tsx` | U-02, U-03 | live weight sum; rate-table validation; stale/missing banners; import dry-run report; keyboard tier reorder | L | U-19..U-22 |
| U-24 | UI: customer shell (layout, My tickets, Organisation) | ui | `src/features/customer-portal/PortalShell.tsx`, `MyTicketsPage.tsx`, `OrganisationPage.tsx`, `api/portalApi.ts`, `routes.tsx` | U-02, U-03, shell unit (L1) | layout by member_type; staff routes 403; phone-first; persisted cache opens < 100 ms | L | U-25 |
| U-25 | UI: customer ticket page + New ticket | ui | `src/features/customer-portal/TicketPage.tsx`, `src/features/customer-portal/ReopenButton.tsx`, `src/features/customer-portal/CsatPrompt.tsx`, `src/features/customer-portal/GateDialogCustomer.tsx`, `src/features/customer-portal/NewTicketPage.tsx`, `src/features/customer-portal/DeflectionSuggestions.tsx`, `src/features/customer-portal/drafts.ts` | U-02, U-03, issue detail component | RULE-61..67; draft survives reload; idempotent submit; customer-safe gate dialog; 404 page identical for hidden/unknown | L | U-24 |
| U-26 | i18n, a11y, pseudo-locale pass | ui | `locales/en/customers.json`, `locales/en/portal.json`, `locales/de/customers.json`, `locales/de/portal.json`, `src/features/customers/__tests__/a11y.spec.ts` | U-19..U-25 | no hard-coded strings (lint), `en-XA` screenshots, axe 0 serious violations | M | U-27 |
| U-27 | Contract tests | api | `internal/customers/contract_test.go` | U-03, U-04..U-17 | every operation validated for request/response/errors; permission matrix over `x-permission` for 12 role codes | M | U-28 |
| U-28 | Security tests | api | `internal/customers/security_test.go` | U-04..U-17 | tenant isolation, IDOR, customer ceiling, visibility fuzz, injection (filter AST, `q`), CSV formula injection (cells starting `= + - @` stored literally, exported with a leading `'`) | M | U-27 |
| U-29 | Integration + performance tests | infra | `internal/customers/integration_test.go`, `perf/customers_k6.js`, `scripts/seed_customers_10k.go` | U-04..U-17 | scenarios of 11.3 green; budgets of 11.5 met | M | U-30 |
| U-30 | E2E (Playwright) | ui | `e2e/customers/staff.spec.ts`, `merge.spec.ts`, `portal.spec.ts`, `customer_admin.spec.ts` | U-19..U-25, U-04..U-17 | 12 journeys of 11.9 pass on Chromium + WebKit; portal on a phone viewport | L | U-29 |
| U-31 | Docs and registry | docs | `docs/customers/admin-guide.md`, `docs/customers/api-guide.md` | all | documents import columns, FX behaviour, merge/undo, visibility precedence table | S | all |
| U-33 | Sync provider for customer (staff, lite) | api | `internal/customers/syncprov/customer.go` | U-04, F17-U14 | Registers `syncapi.Provider{Type, Bootstrap, Hydrate, Coarse}` for Customer (staff, lite projection) with `authz.SQL` projection in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test: leak matrix (customer, guest, team change) and Hydrate(500 ids) p95 < 120 ms | S | F17-U14 |
| U-34 | Invite-any-domain setting and customer-admin guard wiring | api | `internal/customers/invitepolicy/domains.go`, `internal/customers/http/me_contacts_invite_guard.go` | U-06, U-07, F02-46 | RULE-17; `customers.invite_any_domain` default false, only instance superadmin can set (workspace Owner 403); customer admin invite to foreign domain -> `invite_domain_not_allowed`; flag true allows and audits | S | U-35 |
| U-35 | Customer-linked projects for roadmap shares and cross-company redaction | api | `internal/customers/projectlinks/linked_ids.go`, `internal/customers/visibility/grant_redact.go`, `internal/customers/http/projects_linked_ids.go` | U-08, U-32, U-F10-19 | RULE-74, 75; `LinkedProjectIDs(ctx, customerID)` used by F10 share renderer; org with no links -> empty list; granted issue from another org returns `customer: null`; leak matrix row green | S | U-34 |
| U-36 | Salesforce connector: OAuth app, client, pull/push | api | `crm/salesforce/{oauth,client,describe,pull,push,limits}.go` | U-16, F20-U37 | connect (prod+sandbox) with PKCE, token refresh, incremental pull by `SystemModstamp`, push for `both` fields, `Sforce-Limit-Info` 80 % stop, 401 -> needs_reauth; against recorded fixtures | L | U-37 |
| U-37 | HubSpot connector: OAuth app, client, pull/push | api | `crm/hubspot/{oauth,client,properties,pull,push,limits}.go` | U-16, F20-U37 | OAuth with refresh, search-API incremental pull by `hs_lastmodifieddate`, association contact->company, 429 `Retry-After` handling, push for `both` fields; recorded fixtures | L | U-36 |
| U-38 | Field-mapping engine + defaults + preview | api | `crm/mapping/{model,defaults,transform,validate,preview}.go`, `http/crm_mapping.go` | U-16 | transforms table-driven (enum_map, currency_minor, domain_list), validation rules, preview does no writes, mapping versioned, defaults per connector | M | U-36 |
| U-39 | Sync runner: schedule, conflict policy, runs and report | api | `crm/sync/{runner,schedule_job,conflict,runs,cursor}.go`, `http/crm_sync.go` | U-16, U-38 | cron incl. DST, resumable backfill, four conflict policies with golden table, loop prevention, `partial` runs keep cursor, 3 failures -> connection error + notice | L | U-40 |
| U-40 | Shared rate-limit + backoff client wrapper | api | `crm/ratelimit/{bucket,backoff,budget}.go` | U-16 | token bucket and jittered backoff deterministic with fake clock; daily budget stop and resume; 429/503/Retry-After table | S | U-39 |
| U-41 | CRM entitlement, connection endpoints, events and audit | api | `http/crm_connections.go`, `http/crm_runs.go`, `crm/events.go` | U-16, U-39 | all endpoints of 8.8.1 enforce `crm_<system>` entitlement (402), `customer.manage`, tenant isolation; events and audit rows; contract conforms | M | U-42 |
| U-42 | UI: CRM settings (connect wizard, mapping, schedule, conflicts, runs) | ui | `src/features/customers/crm/{CrmSettingsPage,ConnectWizard,MappingEditor,SchedulePicker,ConflictPolicyForm,RunsTable,ConflictsDrawer}.tsx` | U-41 mocks | OAuth wizard with copy-callback step, mapping editor with preview diff, schedule/policy forms, runs table with conflicts, states (loading, empty, error, needs_reauth, forbidden), keyboard + aria, pseudo-locale | L | U-41 |
| U-43 | Per-connector tests: Salesforce and HubSpot | infra | `crm/salesforce/connector_test.go`, `crm/hubspot/connector_test.go`, `crm/testdata/salesforce/*.json`, `crm/testdata/hubspot/*.json`, `e2e/customers/crm.spec.ts` | U-36..U-42 | per connector: connect, backfill 10k accounts, incremental, delete -> archive, each conflict policy, rate-limit pause/resume, revoked token, mapping change; e2e wizard-to-first-sync on mock CRM servers | L | |
| U-44 | Service desk base migrations: data-model 05 section 13 steps 1 to 13 (40 tables of domain 05; F14-U-01 f14_001 to 005 and F16-U01 steps 14 to 16 stay where they are; owner F14 because F14 cites steps 3 to 5; size L) | api | `db/migrations/{customers,sla,desk,email}/<ts>_*.sql` and `db/migrations/issues/<ts>_alter_issues_service_desk_columns.sql` (step 5, non-transactional); the 13 steps of 05 section 13 are split by the module that owns the tables: customers 10 tables, sla 13, desk 9 (canned responses, macros, CSAT, presence), email 8; file name stems `create_customer_tiers_calendars`, `create_sla_policies`, `create_customers`, `create_customer_requests_merges`, `create_issue_sla`, `create_canned_macros`, `create_csat`, `create_email_channel`, `create_presence`, `create_system_functions`, `seed_service_desk_blueprint`, `create_triggers_and_constraints` per module as needed; (names from 05 section 13, which states that timestamps are assigned at merge) | F00-U06, F00-U58, F00-U112 | creates the 40 tables listed in COUNT-CHANGE-PROPOSAL.md as 05 section 3 defines them (not `customer_projects`, `email_templates`, `queue_rr_state`), in the order of the 13 steps, with the deferred FKs of step 2 and the five `SECURITY DEFINER` and claim functions of step 11, step 5 (columns on `issues`, owned by 02, ordered here) in a separate non-transactional file with `CONCURRENTLY` indexes, step 12 as idempotent blueprint JSON in the `blueprints` table of 03, immutability triggers of step 13, RLS in the file of its table; F14-U-01, F15-U01 and F16-U01 then apply on top | L | none |

## 11. Test plan

### 11.1 Unit
- `fx`: table-driven conversions (USD<->EUR, JPY exponent 0, KWD exponent 3, half-up at .5, rate 0 rejected, base in rates rejected, `Version` stable under key order).
- `health`: golden cases for Combine (renormalisation, < 2 signals -> null, hysteresis at threshold +/-1 and +/-2), normalisers at 0, `bad_at`, 2x `bad_at`.
- `visibility`: filter validator (whitelist, depth 4, 21 leaves rejected, unknown field), scope matrix (mode x null customer x hide label x share), display precedence matrix.
- `merge/entities`: each repointer with conflict fixtures (same email, same domain), snapshot round trip.
- `domains`: candidate list for `a.b.acme.com`, free-mail reject, IDN `xn--` accepted, trailing dot stripped, uppercase lowered.
- `crm/upsert`: match order, `field_owned_by_sync`, per-item isolation.

### 11.2 Contract (OpenAPI conformance)
Spectral lint; every operation exercised against the Go handlers with fixtures; assertions: status codes in the spec, `problem+json` shape, `x-permission` honoured for the 12 roles, `x-entitlement` -> 402 on a Free workspace, pagination (`first` > 250 -> 400), `Idempotency-Key` replay returns the same body without duplicate events, `expected_version` conflict returns the current object.

### 11.3 Integration (Floci/docker, Postgres 16 with RLS)
1. Create a customer with 2 domains and the default tier: outbox events in the same tx; a forced rollback leaves nothing.
2. DNS verify with a fake resolver and fake clock (15-minute polling); `auto_join` rule creation allowed only after verification.
3. Inbound resolution: contact beats domain; parent-domain match; free-mail never matches.
4. Contact race: 20 concurrent creates of one email across 3 customers -> exactly one success.
5. Request link/unlink/delete/restore/ticket-merge keep `demand_*` correct; FX change -> reconcile fixes revenue; missing rate -> 0 and one `system_notice`.
6. Health: 10 seeded customers -> expected scores; band change emits one event; disabling nulls all.
7. Merge: source with 1,000 contacts, 5,000 issues, 300 requests; kill the worker at batch 3 -> resume completes; undo within the window restores counts exactly; after `undo_until` (fake clock) finalize deletes items and undo -> 409; chain refused; write to source during `running` -> 409.
8. Visibility: customer user in `org` vs `own`, hide label with child label, explicit share, per-customer filter; changing settings emits tombstones and the client list shrinks without reload (SSE).
9. Import: 10k-row CSV dry run then real; rerun with `on_match=update` idempotent; rollback removes created rows.
10. Batch upsert replay with the same `Idempotency-Key`; item-level errors.
11. Customer admin invites: seat limit -> 402; domain restriction -> 422.
12. Counters: create/close/reopen/delete issues -> counts within 10 s; nightly reconcile repairs a corrupted counter.

### 11.4 Security
- Tenant isolation: for each of the 48 paths use an id from workspace B with a token of workspace A -> 404; RLS test with a mismatching `app.workspace_id` returns 0 rows.
- IDOR on `/v1/me/*`: customer of org A requests tickets/contacts of org B by id -> 404.
- Member-type ceiling: customer and guest tokens against every non-`/me` F14 path -> 403 with zero DB queries (pgx tracer assertion).
- Visibility leaks: a customer token asking for an issue hidden by label, filter, security level or other org gets the same status, body and timing as a non-existent key (median difference < 5 ms over 200 samples); counts, facets, search and suggestions never include hidden rows; `GET /customers/{own}` exposes no settings, ARR, health or tier.
- Financial stripping: without `customer.financial.read` no `arr*`, `contract_*`, demand revenue in list, detail, webhook payloads, events, search or exports; order/filter by them -> 403.
- Injection: SQL metacharacters in filter AST values and field names (whitelist), `q` with `%` and quotes, CSV formulas, rich-text XSS in notes and requests (ADR-007 sanitiser), unicode look-alike domains (punycode normalised, mixed-script rejected).
- DNS verification SSRF: TXT lookups only, no HTTP fetch.
- Rate limits: batch-upsert cost accounting; recompute 1/min.
- Audit: each `security` action writes before/after; merge rows carry a source snapshot hash.

### 11.5 Performance (10k users, 10k customers, 1M issues, 10M events)
| Scenario | Budget |
|---|---|
| `GET /v1/customers?first=50`, any sort, 3 filters | p95 < 150 ms |
| `GET /v1/customers/{id}` with includes | p95 < 100 ms |
| `GET /v1/customers/{id}/summary` (50k-issue customer) | p95 < 200 ms |
| `GET /v1/customers/groups` | p95 < 50 ms |
| `GET /v1/me/tickets` (customer with 50k tickets, org mode, hide label and filter) | p95 < 150 ms first page |
| `POST /customer-requests/{id}/issues` | p95 < 120 ms |
| `GET /demand/top-requested` | p95 < 100 ms |
| Nightly health, 10k customers | < 60 s |
| Merge of 5k issues + 1k contacts | < 90 s, no statement > 5 s |
| CSV import 50k rows (dry run) | < 60 s |
| Client | 10k-row list 60 fps, INP < 100 ms; portal LCP < 2 s on slow 4G |

### 11.6 Accessibility
axe-core on every page and dialog (0 serious/critical); keyboard-only walkthroughs (create customer, merge, import, invite member, reply to a ticket); screen-reader labels for health and SLA badges; reduced-motion run; 200% zoom and 320 px width for the portal; contrast check with three branding palettes.

### 11.7 i18n pseudo-locale
`en-XA` expands strings by 40% without truncating critical controls; RTL (`ar`) smoke on the portal (mirrored layout, numbers LTR); currency/date snapshots in `de-DE` and `ja-JP`; lint forbids string concatenation.

### 11.8 Migration tests
Apply `f14_001..005` on a populated schema (1M issues) with concurrent writes; `arr_base_cents` backfill correctness (same currency, other currency with and without rate); down scripts leave data intact; a policy-check query finds no table without RLS.

### 11.9 E2E journeys (Playwright)
(1) create customer -> add domain -> verify -> add contact -> invite; (2) capture a request from a call note -> link to an issue -> demand pill and top-requested widget; (3) change currency and rates -> revenue ranking changes; (4) set hide label and per-customer filter with preview -> customer user sees the ticket disappear live; (5) merge -> progress -> undo; (6) CSV import with mapping and errors; (7) tier archive with move; (8) enable health -> badge -> explain popover; (9) customer: sign in -> My tickets (phone viewport) -> open ticket -> reply -> attachment; (10) customer: New ticket with deflection and draft recovery; (11) customer: reopen with gate dialog; (12) customer admin: invite, approve pending, remove, last-admin guard.

## 12. Observability
- Log fields: `workspace_id, actor_id, actor_type, customer_id, merge_id, import_job_id, job_kind, request_id, fx_version, rows, batch, duration_ms`; no PII bodies (emails hashed `sha256:8` at info level).
- Metrics: `customers_list_latency_ms`, `customers_total{status}` (hourly gauge), `customer_merge_duration_s`, `customer_merge_items{entity}`, `customer_merge_failed_total`, `customer_health_job_duration_s`, `customer_health_recomputed_total`, `customer_counters_lag_s`, `customer_counters_drift_fixed_total`, `customer_demand_drift_fixed_total`, `customer_visibility_recompute_issues_total`, `customer_fx_missing_total`, `customer_import_rows_total{outcome}`, `customer_domain_verify_total{result}`, `portal_requests_total{route,status}`, `portal_ticket_404_total`, `customer_admin_invites_total{result}`.
- Traces: spans `customers.list`, `customers.visibility.compile`, `customers.merge.batch{entity}`, `customers.health.compute`, `customers.demand.recompute`.
- Alarms: merge `failed` > 0 (page); merge running > 30 min; counter drift fixed per night > 1% of customers (consumer bug); demand drift fixed > 100; domain verify failure spike; visibility recompute backlog > 10 min; health job > 10 min; 5xx on `/v1/me/*` > 1% (page, customer-facing); list p95 > 300 ms for 10 min.
- Dashboards: "Customers" (latency, job durations, `dq-jobs-bulk` depth for customer kinds, drift counters), "Customer shell" (latency by route, 404 rate, ticket create success, deflection rate from KB), "Merges" (running/failed/undone per week).
- Audit: `audit_log` rows with before/after for the `security` operations of 6.4; retention 2 years (06).

## 13. Rollout
- Entitlements: `customers` (Pro+) gates all staff endpoints and the nav item; limit `customers.max`; the shell needs `service_desk` on a team plus the customer member type. Feature flags (06; default on in dev, off in prod until ready): `f14.customers`, `f14.portal`, `f14.merge`, `f14.health`, `f14.import`, `f14.fx`. Kill switches: a flag off returns `404` for its endpoints and hides its UI; `f14.portal` off sends customers to a static maintenance page.
- Migration order: 05 migrations 3-5, then `f14_001..005` (3.5). Backfills: `customer.arr_rebase` once per workspace after `f14_001`; `customer.counters_reconcile` once; `customer.demand_reconcile` once; health is off by default so nothing to backfill.
- Rollback: UI flags first; the schema is expand-only (nullable columns); code reading `arr_base_cents` tolerates null; `customer_projects` may stay empty.
- Release order: contract + migrations -> API units behind flags -> staff UI (internal workspace) -> health/FX/merge/import by flag -> portal (pilot customers) -> docs.
- Docs to update: `ui/customers-support.md` (status, shell and settings details), `13-ui-pages-inventory.md` (routes of 9.1), `08-keyboard-shortcuts.md` (proposals of 9.5), `catalogs/events.md` and `catalogs/permissions.md` (merge `addenda/F14-*.md` at the next catalogue revision), `data-model/05-service-desk.md` (requests R-F14-1..10), `14-discovery-questions.md` (decisions below once accepted), admin and API guides (U-31).

## 14. DECISIONS-NEEDED
Defaults below are already used throughout this doc.

| ID | Question | Options | Recommended default (used) | Impact if wrong |
|---|---|---|---|---|
| D-F14-1 | Two domain lists (05 `customer_domains` for email resolution, 01 `domain_join_rules` for auto-join; 01's text says 05 drops its table, 05 v0.4 keeps both, D-sd-16): how does the API present them? | (a) one `/domains` resource writing `customer_domains` and optionally the 01 rule in one tx; (b) two admin screens | (a) | (b) doubles admin steps and allows drift; (a) needs 01's `UpsertDomainJoinRule` (R-F14-10) |
| D-F14-2 | Does an unverified, staff-entered domain map inbound email to a customer? | yes (staff-trusted) / only verified | yes; joining always needs verified | "only verified" delays onboarding; "yes" lets a staff typo route mail to the wrong customer (mitigated: unique domain per workspace, audit) |
| D-F14-3 | Parent-domain matching (`eu.acme.com` -> `acme.com`) in `ResolveByEmail` | exact only / parent labels (max 4) | parent labels | exact-only leaves subdomain senders without an org; parent matching could attach a subsidiary to the parent (fix: register the subdomain) |
| D-F14-4 | Health normalisation constants and meaning of "open escalations" (open issues with `sla_state in (at_risk, breached)`) | fixed / admin-tunable `signal_params` | admin-tunable (R-F14-7), defaults 5, 10, 3, 1.0 | fixed constants do not fit small and large accounts; tunable adds one column and a UI block |
| D-F14-5 | CRM at launch | adapters now / interface only | **ANSWERED (batch 8): native Salesforce and HubSpot connectors at launch** behind `Upserter`, plus CSV and batch upsert | none |
| D-F14-6 | Contact removal | detach membership (customer_id null) / suspend membership | detach | detached users still sign in and see own tickets; suspension is harsher and needs a 01 call (staff can still remove the account in Admin > Members) |
| D-F14-7 (ANSWERED Nov 17: enforce; instance superadmin can enable `customers.invite_any_domain` per workspace) | Customer admins may invite only addresses on the customer's verified domains | enforce / allow any | enforce | "allow any" lets a customer admin pull outsiders in (seat cost, data exposure); "enforce" blocks consultants (workaround: staff add them) |
| D-F14-8 | Should `own`-mode customers see an Organisation ticket tab? | no (follow mode) / read-only list | no | showing org tickets would contradict the mode the admin chose |
| D-F14-9 | New shortcuts (`G U`, `N`, `1..8`, `G K`, `E`, `N`) | register / command menu only | register as proposals | conflicts with host shortcuts or Linear parity expectations |
| D-F14-10 | FX history: only the current table (03 config versions keep old values); base change needs `confirm_rebase` | keep a rate history table / current only | current only | no historical revenue reports at past rates (04 rollups would need snapshots) |
| D-F14-11 | Do declined requests count toward demand (05: "not deleted")? | count / exclude declined | count | excluding lowers the rank of requests the team decided against; counting keeps "customers asked for this" honest |
| D-F14-12 | `customers.max` limits (Pro 100, Plus 1000, Enterprise unlimited) | 05 proposal / other | 05 proposal | pricing |
| D-F14-13 | Merge needs states `running/undoing/failed` and extra item types (R-F14-3/4) | accept async job / one synchronous transaction | accept (async job) | a synchronous merge times out above ~20k rows and blocks the source for long |
| D-F14-14 (ANSWERED Nov 17, D-F10-3) | Roadmap share restricted to one org | all customer_visible / only projects linked via `customer_projects` | only linked projects (RULE-74) | empty roadmaps until links exist; staff warned at share creation |

## 15. Definition of done
- [ ] Units U-01..U-31 merged; `contract/customers.yaml` equals the implemented routes (conformance test green).
- [ ] RULE-1..73 each covered by at least one automated test (traceability table in `internal/customers/RULES_TESTS.md`).
- [ ] Migrations f14_001..005 applied on staging, backfills complete; `customer_projects` has RLS (policy-check query green).
- [ ] Permission matrix test passes for all 12 role codes; customer and guest ceilings verified; financial stripping verified in API, events, webhooks and exports.
- [ ] Tenant-isolation and visibility-leak security suites green (no timing difference for hidden tickets).
- [ ] Performance budgets of 11.5 met on the 10k-customer / 1M-issue dataset; UI budgets (60 fps, bundle sizes, LCP) enforced in CI.
- [ ] Merge, undo and finalize proven with kill/resume and fake-clock tests; the undo window honours `customer_merge.undo_days`.
- [ ] Health, FX, demand and counters-reconcile jobs scheduled, alarmed and idempotent.
- [ ] axe 0 serious violations; `en-XA` and `de` pass; RTL smoke on the portal.
- [ ] Dashboards and alarms of section 12 exist; runbooks for a failed merge and a stuck recompute written.
- [ ] Feature flags and entitlements configured, kill switches tested; docs of section 13 updated; `addenda/F14-events.md` and `addenda/F14-permissions.md` reviewed and queued for the catalogue merge.
- [ ] DECISIONS-NEEDED D-F14-1..13 reviewed by a human (defaults accepted or the doc updated).

