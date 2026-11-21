# Data model v0.4: service desk (`05-service-desk.md`)

Domain: customers, SLA, support tooling (canned responses, macros, CSAT), email channel, intake sources, presence. Follows `00-conventions.md` (binding) and `99-reconciliation.md` (binding, wins over earlier text; rulings R1, R3, R5, R9, R10, R14, R16, R18, R21 applied here, see the `Resolved requests` section; interview patches `96-interview-patches.md` P05 and PCAT applied in v0.4, answers in `98-decisions-register.md`). Postgres 16+. Sources: `14-discovery-questions.md` (R1.5, R8.1-R8.4, R8.3 confirmation), `ui/customers-support.md`, `ui/admin-sla.md`, `ui/admin-integrations.md` section 4, `ui/admin-teams.md`, `ui/issue-detail.md` sections 6-7, `ui/inbox.md`, ADR-004, ADR-008, ADR-011, `12-api-conventions.md`, `16-editions-and-plans.md`.

## 0. Reading guide and shared column rules

**Standard columns.** Every table below has these four columns unless its block says `no-std`; they are not repeated in each column table:

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | uuid | no | `uuidv7()` (or app-generated) | PK (except composite-PK join tables and `no-std` tables) |
| `workspace_id` | uuid | no | none | tenant key; FK to `workspaces(id)`; every other FK in this file to a tenant table is composite `(workspace_id, x_id) -> x(workspace_id, id)` |
| `created_at` | timestamptz | no | `now()` | |
| `updated_at` | timestamptz | no | `now()` | set by trigger `set_updated_at()` |

**Implicit constraints on every standard table:** `unique (workspace_id, id)` (so children can use composite FKs), `ALTER TABLE .. ENABLE ROW LEVEL SECURITY; ALTER TABLE .. FORCE ROW LEVEL SECURITY;`, policy `tenant_isolation USING (workspace_id = current_setting('app.workspace_id')::uuid) WITH CHECK (same)`. Only exceptions are called out under "RLS note" (the cross-tenant lookup functions in section 7.6).

**Users are global**: columns that point at a person use `users(id)` (not composite) and the person's workspace membership is checked in the service layer.

**Cross-domain references** used here (names/PKs only, never redefined; each target was checked against the owner's file, see the FK verification table in section 11): `workspaces`, `users` (01), `workspace_members`, `workspace_organizations`, `domain_join_rules`, `issue_shares`, `teams`, `team_key_aliases`, `roles`, `role_assignments` (01), `issues`, `issue_labels`, `labels`, `issue_types`, `issue_templates`, `comments`, `files`, `attachments`, `external_refs`, `issue_events` (02), `statuses`, `team_issue_types`, `status_visibility`, `field_configs`, `settings`, `languages` (instance-level, PK `code`), `blueprints` (03), `saved_views` (04), `integrations`, `import_jobs`, `rules`, `notifications`, `outbox`, `entitlements` (06).

**Enum rule:** `text` + `CHECK (col in (...))`; value lists are written in the notes column.

## 1. Scope and decisions

Covers: customer organisations and everything attached to them; the SLA engine (policies, calendars, per-issue timers, escalations, overrides); agent tooling (canned responses, macros); CSAT; the two-way email channel; intake sources; presence; the SQL strategy that makes customers see only what they may see.

| # | Decision | Source |
|---|---|---|
| 1 | Customers are organisations inside one workspace (`customers`); contacts link to `users` with `member_type=customer` | 11 section 7, R1.7 |
| 2 | Visibility: `org` (default) or `own` mode, admin-chosen hide-label, per-customer filter AST, all ANDed; compiled to SQL on every query | R8.3 + confirmation Nov 16, ADR-008 |
| 3 | Customers may edit limited fields (`customer_editable`) and reopen (`issue.reopen`) | R8.3 |
| 4 | Assignee display to customers: `names` / `team` / `hidden`, workspace default `team`, team and customer override | issue-detail decision 3 |
| 5 | Demand count per issue, revenue ranking, "top requested" | customers-support section 1 |
| 6 | Health score from configurable signals and weights | customers-support section 1 |
| 7 | Customer merge: audited, reversible for 7 days | customers-support section 1 |
| 8 | SLA: response + resolution targets per priority, business or calendar time, optional issue-type override; policy is versioned, changes apply to new tickets, "recalculate open tickets" optional with preview count | R8.1, admin-sla |
| 9 | Pause on chosen statuses or filter conditions via `sla_pause_rules` (authoritative, R3; the workflow editor toggle writes a workspace-level pause rule), pause reasons logged; escalation steps at 50/75/100% and after breach; applicability = ordered filters, first match, default fallback; overrides with required reason (`sla.override`) | R8.2, admin-sla, R3 |
| 10 | Scheduler finds work through indexed `issue_sla.next_check_at` (tick `tick-sla`); emits `issue_sla.set`, `issue_sla.at_risk`, `issue_sla.breached` (webhook `IssueSLA` actions `set`, `high_risk`, `breached`) | admin-sla, ADR-011, events.md 3.14 and 6 |
| 11 | Triage SLA uses the same engine (metric `triage`) | admin-sla |
| 12 | Canned responses shared/personal, categories, per language, merge fields; macros = action bundles with usage stats | customers-support |
| 13 | CSAT default off, enabled per workspace or team (settings inheritance), email link + in-ticket prompt, 1-5 stars + comment, send delay after Resolved | R1.5, customers-support section 5 |
| 14 | Email: SES inbound and IMAP polling, thread by `Message-ID`/`In-Reply-To` and `[DQ-123]` token, raw stored in S3, bounce/complaint suppression, loop protection, custom sender domain, attachments through scan hook | R8.4, admin-integrations 4 |
| 15 | Presence is a 30 s TTL heartbeat that must work in Lambda-only mode | customers-support section 2 and 5 |
| 16 | Plans: entitlement keys `customers`, `service_desk`, `sla`, `email_channel`, `canned` (Pro), `csat` (Plus), none in Free (`catalogs/permissions.md` 1.7); counts are limits in `entitlements` rows | 16-editions |
| 17 | Queue views are system saved views (owned by `saved_views`, seeded here) | customers-support section 2 |
| 18 | `issue_shares` is owned by 01 (R1): per-user grants (`grantee_user_id`) only; this file only references it in the visibility predicate | R1 |
| 19 | `calendars.is_default` is the single source of business hours (R10); the regional editor in 03 reads/writes it through this domain's API | R10 |
| 20 | Customer auto-join domains live only in 01 `domain_join_rules` (R14); `customer_domains` here only maps sender domains to customers for the email channel | R14 |
| 21 | Unknown email requesters become `users.status='stub'` rows (R9); they never count as seats | R9 |
| 22 | SLA rollups for reports are owned by 04 (`sla_stats_daily`, 04 12.5), fed by `issue_sla` rows and `issue_sla.*` events; no SLA rollup table here | 04 request |

## 2. ERD

```mermaid
erDiagram
  customer_tiers ||--o{ customers : classifies
  customers ||--o{ customer_domains : owns
  customers ||--o{ customer_contacts : has
  customers ||--o{ customer_requests : raises
  customers ||--o{ customer_notes : has
  customers ||--o{ customer_projects : "linked to"
  customers ||--o{ customer_merges : "target of"
  customer_merges ||--o{ customer_merge_items : lists
  customer_requests ||--o{ customer_request_issues : links
  issues ||--o{ customer_request_issues : demanded_by
  workspace_organizations ||--o{ customers : groups
  users ||--o{ customer_contacts : "is"
  calendars ||--o{ calendar_hours : has
  calendars ||--o{ holidays : has
  calendars ||--o{ sla_calendar_assignments : assigned
  sla_policies ||--o{ sla_policy_versions : versions
  sla_policy_versions ||--o{ sla_targets : has
  sla_policy_versions ||--o{ sla_pause_rules : "has (scope policy_version)"
  statuses ||--o{ sla_pause_rules : "workspace-level toggle"
  sla_policy_versions ||--o{ sla_escalation_steps : has
  sla_policies ||--o{ sla_applicability_rules : selected_by
  issues ||--o{ issue_sla : timers
  sla_policy_versions ||--o{ issue_sla : applied
  issue_sla ||--o{ issue_sla_pauses : pauses
  issue_sla ||--o{ sla_overrides : overridden
  canned_response_categories ||--o{ canned_responses : groups
  canned_responses ||--o{ canned_response_translations : translated
  csat_survey_templates ||--o{ csat_surveys : used
  csat_surveys ||--o| csat_responses : answered
  issues ||--o{ csat_surveys : asks
  intake_sources ||--o| email_addresses : "email kind"
  email_domains ||--o{ email_addresses : sends_from
  email_addresses ||--o{ email_messages : routes
  email_messages ||--o{ email_suppressions : caused
  issues ||--o{ email_messages : thread
  email_messages ||--o{ email_message_attachments : carries
  issues ||--o{ issue_email_participants : cc
  issues ||--o{ presence : viewers
  teams ||--o{ email_templates : overrides
  teams ||--o| queue_rr_state : cursor
```

## 3. Tables: customers

### 3.1 `customer_tiers`
Purpose: configurable tier names (Standard, Premium, Enterprise) and the defaults a tier brings (SLA policy, calendar). Tier names are data, not an enum.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `key` | text | no | | slug, immutable, `^[a-z0-9_]{1,40}$` |
| `name` | text | no | | display, localisable through terminology if needed |
| `color` | text | yes | | `#RRGGBB` |
| `sort_key` | text collate "C" | no | | fractional index |
| `sla_policy_id` | uuid | yes | | FK `sla_policies`; pinned policy for this tier (section 4.9 precedence) |
| `sla_calendar_id` | uuid | yes | | FK `calendars` |
| `is_default` | boolean | no | false | applied to new customers; at most one |
| `archived_at` | timestamptz | yes | | |
| `version` | int | no | 1 | |

Constraints: `unique (workspace_id, key)`; partial unique `(workspace_id) where is_default and archived_at is null`; composite FKs to sla_policies/calendars.
Indexes: `(workspace_id, sort_key) where archived_at is null` (tier pickers); FK indexes on `sla_policy_id`, `sla_calendar_id`.
Retention: archive only; delete refused if customers reference it (service moves them first).
Events: `customer_tier.created`, `customer_tier.updated`, `customer_tier.archived` (all three in `catalogs/addenda/05-events.md`; a customer's tier change is `customer.tier_changed`). Permissions: `customer.tier.manage`, read through `customer.read`. Plan: entitlement `customers`. Referenced by 04 `kb_audience_scopes` (scope type tier, target `customer_tiers(workspace_id,id)`).

### 3.2 `customers`
Purpose: customer organisation. Staff list/detail (`/customers`), visibility settings, contract data, health, merge target.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `name` | text | no | | 1-200 chars |
| `slug` | text | no | | unique per workspace, URL-safe, generated from name |
| `status` | text | no | `'active'` | `prospect`, `active`, `churned`, `archived` |
| `tier_id` | uuid | yes | | FK `customer_tiers`; default tier applied by service on insert |
| `organization_id` | uuid | yes | | cross-company mode (R14): composite FK `(workspace_id, organization_id) -> workspace_organizations(workspace_id, organization_id)` (01 3.11); null in single-company mode |
| `owner_id` | uuid | yes | | account manager, FK `users(id)` |
| `description_json` | jsonb | yes | | rich text (ADR-007) |
| `description_text` | text | yes | | derived |
| `website_url` | text | yes | | |
| `logo_file_id` | uuid | yes | | FK `files` |
| `contract_plan` | text | yes | | free text (their plan name, not ours) |
| `contract_start` | date | yes | | |
| `contract_end` | date | yes | | renewal date; check `contract_end >= contract_start` |
| `arr_cents` | bigint | yes | | annual recurring revenue in minor units; read needs `customer.financial.read` (API strips the field, not SQL) |
| `currency` | char(3) | yes | | ISO 4217; required when `arr_cents` is set |
| `arr_base_cents` | bigint | yes | | ARR converted to the workspace currency (`customers.currency`) with the rate table `customers.fx_rates`; written by the service in the same transaction as `arr_cents`/`currency` and by job `customer.arr_rebase`; null = not yet converted (readers fall back to on-the-fly conversion for display and exclude the row from revenue sort). Same read gate as `arr_cents` (F14 R-F14-1) |
| `arr_base_fx_version` | text | yes | | `fx_version` of the rate table used for `arr_base_cents` (stale detection by the rebase job) |
| `visibility_mode` | text | yes | | null = inherit setting `customers.visibility_mode` (03; team override possible); `org` or `own` |
| `visibility_filter` | jsonb | yes | | filter AST wrapper, section 3.2.1 |
| `visibility_filter_version` | int | no | 0 | bumped on every change (compiled-predicate cache key) |
| `hide_label_id` | uuid | yes | | FK `labels`; null = inherit setting `customers.hide_label_id` (01 calls this `hide_from_customers_label_id` in its notes; the column here is `hide_label_id`) |
| `assignee_display` | text | yes | | null = inherit team then workspace setting `service_desk.show_assignee_to_customers`; `names`, `team` (team name only), `hidden` (catalogue values; S5: 03's setting enum now uses the same `team`, no mapping; D-sd-17) |
| `sla_policy_id` | uuid | yes | | pinned policy (beats tier) |
| `sla_calendar_id` | uuid | yes | | calendar override (beats tier) |
| `health_score` | smallint | yes | | 0-100; null = not computed or health disabled |
| `health_band` | text | yes | | `good`, `watch`, `at_risk` (as `customer.health_changed`) |
| `health_signals` | jsonb | yes | | snapshot used for the score, section 3.2.2 |
| `health_computed_at` | timestamptz | yes | | |
| `open_issue_count` | int | no | 0 | denormalised, eventually consistent (reconciled nightly) |
| `breached_open_count` | int | no | 0 | open issues with a breached SLA timer |
| `last_activity_at` | timestamptz | yes | | last external comment/ticket/request |
| `merged_into_customer_id` | uuid | yes | | set when merged away (row stays for 7+ days, then archived) |
| `origin` | text | no | `'native'` | `native`, `imported`, `synced` (11 section 6.3) |
| `origin_source` | text | yes | | `csv`, `salesforce`, ... |
| `import_job_id` | uuid | yes | | FK `import_jobs` |
| `version` | int | no | 1 | optimistic concurrency |
| `archived_at` | timestamptz | yes | | |
| `deleted_at` | timestamptz | yes | | soft delete, purge after 30 days |
| `search` | tsvector | no | generated | `to_tsvector('simple', name || ' ' || coalesce(description_text,''))` stored |

Constraints: `unique (workspace_id, id)` (target of 01 `workspace_members.customer_id`, `domain_join_rules.customer_id`, 02 `issues.customer_id`, 04 `share_links.restrict_customer_id`, 06 customer-scoped rows; R14); `unique (workspace_id, slug) where deleted_at is null`; `unique (workspace_id, lower(name)) where deleted_at is null and merged_into_customer_id is null`; checks: `visibility_mode in ('org','own')`, `assignee_display in ('names','team','hidden')`, `status in (...)`, `health_score between 0 and 100`, `(arr_cents is null) = (currency is null)`; composite FKs to `customer_tiers`, `labels`, `sla_policies`, `calendars`, `import_jobs`, `workspace_organizations`, self FK `(workspace_id, merged_into_customer_id)`. Index on `(workspace_id, organization_id) where organization_id is not null` (cross-company filter).

Indexes (query served):
- `(workspace_id, tier_id) where deleted_at is null` customers list filter by tier.
- `(workspace_id, owner_id) where deleted_at is null` "my accounts".
- `(workspace_id, arr_base_cents desc nulls last, id) where deleted_at is null` sort by revenue in the workspace currency (keyset; replaces the `arr_cents` index, F14 R-F14-1: mixed currencies cannot be ordered by `arr_cents`).
- `(workspace_id, lower(name), id) where deleted_at is null and merged_into_customer_id is null` default list order by name (F14 R-F14-2).
- `(workspace_id, status, id) where deleted_at is null` status filter (F14 R-F14-2).
- `(workspace_id, last_activity_at desc nulls last, id)` sort by last activity.
- `(workspace_id, open_issue_count desc, id)` sort by open tickets.
- `(workspace_id, health_score, id)` sort/filter by health.
- GIN `search`; GIN `name gin_trgm_ops` (picker autocomplete, import matching).
- `(workspace_id, merged_into_customer_id) where merged_into_customer_id is not null` (merge undo lookups).
- FK indexes on `hide_label_id`, `sla_policy_id`, `sla_calendar_id`, `logo_file_id`.

RLS: standard. Customer-type members may read **only their own row, and only `id, name, slug, logo, assignee_display`** (atom `customer.org.read`, condition `same_customer`) (enforced by the API projection and by authz scope `customer`), never `arr_cents`, notes, health, contract.
Soft delete / retention: `deleted_at`; purge job after 30 days; tickets are never deleted with the customer (they keep `customer_id`, row stays as archived tombstone if referenced).
Events (catalog `catalogs/events.md` 3.13): `customer.created`, `customer.updated` (rollup; archive and restore are `customer.updated` with `archived_at` in `changed[]`), `customer.deleted`, `customer.merged`, `customer.merge_reverted`, `customer.tier_changed`, `customer.owner_changed`, `customer.health_changed`, `customer.contract_updated`, `customer.sla_binding_changed` (policy/calendar pin changed), `customer.visibility_changed` (audited, security relevant). `customer.merge_finalized` is registered in the addenda. Webhook model `Customer`.
Permissions: `customer.read`, `customer.org.read` (customer type, own org), `customer.create`, `customer.edit`, `customer.delete`, `customer.merge`, `customer.financial.read`, `customer.financial.edit`, `customer.visibility.manage` (visibility mode/filter/hide label/assignee display; audit `security`), `customer.import`. Scope `customer`. Plan: entitlement `customers`.

#### 3.2.1 JSONB `customers.visibility_filter` (schema version 1)
Wrapper around the same filter AST used by saved views (`12-api-conventions` section 5), restricted to a whitelist of fields (issue fields only, no relations to internal-only data: `team`, `type`, `status.category`, `priority`, `labels`, `components`, `project`, `created_at`, custom fields marked `customer_visible`). Validated on save (JSON Schema + compile dry run + max 20 leaf conditions, max depth 4). Null = no extra restriction.
```json
{
  "schema_version": 1,
  "filter": {
    "and": [
      { "team": { "key": { "in": ["SUP", "ONB"] } } },
      { "type": { "key": { "neq": "internal_task" } } },
      { "or": [ { "priority": { "lte": 2 } }, { "labels": { "name": { "in": ["public-roadmap"] } } } ] }
    ]
  }
}
```

#### 3.2.2 JSONB `customers.health_signals` (schema version 1)
Any monetary value used by a signal (for example revenue-weighted volume) is the **converted** amount in the workspace currency (rate table `customers.fx_rates`, P05.3); the snapshot records `currency` and `fx_version`. Raw values and normalised 0-1 sub-scores at compute time (so the UI can explain the badge).
```json
{
  "schema_version": 1,
  "computed_at": "2026-11-16T03:00:00Z",
  "window_days": 90,
  "signals": {
    "open_escalations": { "value": 2, "score": 0.4, "weight": 0.30 },
    "sla_breaches":     { "value": 3, "score": 0.5, "weight": 0.30 },
    "csat":             { "value": 3.8, "responses": 12, "score": 0.7, "weight": 0.25 },
    "ticket_volume_trend": { "value": 0.45, "score": 0.55, "weight": 0.15 }
  },
  "missing": []
}
```

### 3.3 `customer_health_configs`
Purpose: one row per workspace; weights, windows, band thresholds. `unique (workspace_id)`.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `is_enabled` | boolean | no | false | off by default (no badge) |
| `window_days` | smallint | no | 90 | `check between 7 and 365` |
| `weights` | jsonb | no | default below | schema below |
| `bands` | jsonb | no | `{"healthy_min":70,"watch_min":40}` | score >= healthy_min good; >= watch_min watch; else at_risk |
| `signal_params` | jsonb | no | default below | admin-tunable normalisation constants per signal (F14 R-F14-7) |
| `recompute_cron` | text | no | `'0 3 * * *'` | UTC cron for nightly job; event-driven recompute is debounced 10 min |
| `version` | int | no | 1 | |

JSONB `signal_params` v1 (default): `{"v":1,"open_escalations":{"bad_at":5},"sla_breaches":{"bad_at":10},"csat":{"min_responses":3},"ticket_volume_trend":{"bad_at":1.0}}`; `bad_at` is the raw value that normalises to a signal score of 0, `min_responses` is the CSAT sample below which the signal is dropped and weights are renormalised (service-validated, positive numbers, unknown keys rejected).

JSONB `weights` v1: `{"schema_version":1,"open_escalations":0.30,"sla_breaches":0.30,"csat":0.25,"ticket_volume_trend":0.15}`. Weights must sum to 1.0 (service check, tolerance 0.001); a signal that cannot be computed (no CSAT responses) is dropped and remaining weights renormalised, recorded in `health_signals.missing`.
Index: none beyond unique. Events: `customer_health_config.updated` (addenda). Permission: `customer.health.manage`. Retention: none. A band crossing emits `customer.health_changed`; bands `healthy_min` / `watch_min` map to `good` / `watch` / `at_risk`.

### 3.4 `customer_domains`
Purpose: email domains owned by a customer, used **only** to resolve an inbound sender to a customer (email channel, step 6 of the pipeline in 6.4) and to pre-fill contacts. **Auto-join of users is not stored here** (R14): self-signup and domain auto-join are administered exclusively in 01 `domain_join_rules` (`member_type='customer'`, `customer_id`, `role_id`, `requires_approval`). Service rule: a `domain_join_rules` row for a customer must use a domain listed (and verified) here; removing the domain here is refused while such a rule exists (D-sd-16).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `customer_id` | uuid | no | | FK `customers` |
| `domain` | citext | no | | lower-case, no `@`, check `domain ~ '^[a-z0-9.-]+\.[a-z]{2,}$'`; free-mail domains (gmail.com ...) rejected by service using the same deny-list as 01 |
| `create_contacts_from_email` | boolean | no | true | unknown sender on this domain creates a contact (and a stub user, R9) on inbound email |
| `verified_at` | timestamptz | yes | | domain ownership proof (DNS TXT or staff attestation `verified_by_id`) |
| `verified_by_id` | uuid | yes | | staff user attesting without DNS, `users(id)` |
| `verification_token` | text | yes | | DNS TXT value, cleared when verified |

Constraints: `unique (workspace_id, domain)` (a domain belongs to exactly one customer in a workspace).
Indexes: unique above serves inbound lookup `WHERE domain = $1`; `(customer_id)`.
Events: `customer_domain.added`, `customer_domain.removed`, `customer_domain.verified` (addenda). Permission: `customer.domain.manage` (audit `security`). Retention: hard delete on remove (audited). Plan: `customers`.

### 3.5 `customer_contacts`
Purpose: people of a customer. **A contact belongs to exactly one organisation** (interview answer D-sd-1; unique `(workspace_id, user_id)` on contacts). A contact normally has a `users` row (member_type customer); it can exist without login before the first invite (CRM import).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `customer_id` | uuid | no | | FK `customers` |
| `user_id` | uuid | yes | | FK `users(id)`; null until the contact has an account or a stub (`users.status='stub'`, R9; stub members are `member_type='customer'` and never count as seats) |
| `email` | citext | no | | primary email; equals `users.email` when linked |
| `name` | text | yes | | |
| `title` | text | yes | | job title |
| `phone` | text | yes | | |
| `is_primary` | boolean | no | false | main contact; at most one per customer |
| `is_billing_contact` | boolean | no | false | informational |
| `locale` | text | yes | | FK `languages(code)`; used for CSAT/email language |
| `source` | text | no | `'manual'` | `manual`, `invite`, `email`, `import`, `auto_join`, `crm` |
| `status` | text | no | `'active'` | `active`, `invited`, `disabled` |
| `last_seen_at` | timestamptz | yes | | last ticket activity |
| `invited_at` | timestamptz | yes | | when the latest invitation was sent ("invited, resend" state; F14 R-F14-9) |
| `invitation_id` | uuid | yes | | id of 01's `invitations` row of that invitation; **no FK** (01 `invitations` is not a tenant parent for contacts) |
| `archived_at` | timestamptz | yes | | |

The **customer admin** capability is a `role_assignments` row (scope `customer`) in domain 01, not a column here. The authoritative membership used by visibility predicates is `workspace_members.customer_id` (01); this table is the CRM-style mirror and is kept in sync by the service in the same transaction (contract: services here call 01's membership API in the same transaction; see Q-1 to Q-3).
Constraints: `unique (workspace_id, customer_id, lower(email)) where archived_at is null`; `unique (workspace_id, user_id) where user_id is not null and archived_at is null` (one org per user, D-sd-1); partial unique `(customer_id) where is_primary and archived_at is null`.
Indexes: `(workspace_id, lower(email))` (inbound sender resolution: contact by email across customers); `(customer_id) where archived_at is null` (contacts tab); `(user_id)`; trigram on `email, name` (picker).
Events: `customer.contact_added`, `customer.contact_updated` (also when `user_id` gets linked or a stub is claimed), `customer.contact_removed`. Permissions: `customer.contact.manage` (staff), customer admins use `customer.org.member.manage` scoped to own customer, `customer.read`. Retention: archive on removal; email retained for ticket history; hard purge only with workspace purge (user erasure not requested).

### 3.6 `customer_requests`
Purpose: captured feedback/needs ("Requests" tab). Linked to issues through `customer_request_issues` for demand counting.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `customer_id` | uuid | no | | FK `customers` |
| `contact_id` | uuid | yes | | FK `customer_contacts` |
| `source` | text | no | `'manual'` | `manual`, `email`, `call`, `slack`, `api`, `portal`, `import` |
| `source_ref` | text | yes | | URL or external id (Slack permalink, email message id) |
| `source_email_message_id` | uuid | yes | | FK `email_messages` when created from an email (added by migration 9) |
| `title` | text | yes | | optional short summary, max 200 |
| `body_json` | jsonb | no | | rich text (ADR-007) |
| `body_text` | text | no | | derived |
| `state` | text | no | `'open'` | `open`, `addressed`, `declined` |
| `needs_priority` | smallint | yes | | 0-4 how important to the customer (not issue priority) |
| `created_by_type` | text | no | `'user'` | `user`, `rule`, `app`, `import`, `system` |
| `created_by_id` | uuid | yes | | |
| `origin` | text | no | `'native'` | as customers |
| `external_ref` | text | yes | | CRM id (also in `external_refs`) |
| `search` | tsvector | no | generated | on `title`, `body_text` |
| `archived_at` | timestamptz | yes | | |
| `deleted_at` | timestamptz | yes | | |

Constraints: `state`, `source`, `needs_priority between 0 and 4` checks; FK composites.
Indexes: `(customer_id, created_at desc, id desc) where deleted_at is null` (Requests tab keyset); `(workspace_id, state, created_at desc)` (global requests list); GIN `search`; `(contact_id)`; `(source_email_message_id)`.
Events: `customer_request.created`, `customer_request.updated`, `customer_request.deleted`, `customer_request.linked`, `customer_request.unlinked`. Webhook model `CustomerRequest`. Permissions: `customer_request.read`, `customer_request.create`, `customer_request.edit` (condition `own_only`), `customer_request.delete`, `customer_request.link`. Retention: soft delete, purge 30 days. Plan: `customers`. `external_refs` (02, R20) kind `customer_request` holds the CRM id.

### 3.7 `customer_request_issues`
Purpose: many-to-many request to issue; source of the demand rollup.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `request_id` | uuid | no | | FK `customer_requests` |
| `issue_id` | uuid | no | | FK `issues` |
| `customer_id` | uuid | no | | denormalised from the request (needed for distinct-customer counts and merge) |
| `linked_by_id` | uuid | yes | | `users(id)` |
| `linked_at` | timestamptz | no | `now()` | |

PK `(request_id, issue_id)` (no `id`, no `updated_at`; `workspace_id` and `created_at` replaced by `linked_at`; composite FKs include `workspace_id`). Indexes: `(workspace_id, issue_id)` (demand recompute, "requests on this issue"); `(workspace_id, customer_id, issue_id)` (customer's linked issues; distinct customer counts).
Rollup (maintained in the same transaction as link/unlink/merge and by a batch job when `arr_cents` changes): `issues.demand_request_count` = count of linked requests (not deleted), `issues.demand_customer_count` = count distinct `customer_id`, `issues.demand_revenue_cents` = sum of `arr_cents` over the distinct customers (customers without `arr_cents` count 0; each customer's `arr_cents` is converted from `customers.currency` to the workspace currency (setting `customers.currency`) with the admin-maintained rate table `customers.fx_rates` at rollup time; a missing rate counts 0 and raises a `system_notice`; D-sd-9 answered). These columns live on `issues` (R5; names fixed by the ruling) so list sort and group are plain indexed columns; a nightly reconcile job fixes drift.
Events: `customer_request.linked`, `customer_request.unlinked`. Permissions: `customer_request.link` and `issue.update` on the issue's team. Retention: cascade on request hard purge.

### 3.8 `customer_notes`
Purpose: internal notes on an account. Always internal; never returned to customer members.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `customer_id` | uuid | no | | FK `customers` |
| `author_id` | uuid | no | | `users(id)` |
| `body_json` / `body_text` | jsonb / text | no | | rich text + derived |
| `is_pinned` | boolean | no | false | pinned notes show in the customer context panel |
| `edited_at` | timestamptz | yes | | |
| `deleted_at` | timestamptz | yes | | |

Indexes: `(customer_id, is_pinned desc, created_at desc, id desc) where deleted_at is null`. Events: `customer.note_added`, `customer.note_updated`, `customer.note_deleted` (visibility internal; mentions notify through `mention`). Permissions: read through `customer.read` (internal member types only), write through `customer.note.manage` (condition `own_only` means own notes). Retention: soft delete, purge 30 days.

### 3.9 `customer_merges` and 3.10 `customer_merge_items`
Purpose: merge history; undo for 7 days (`customers-support` section 1).

`customer_merges`:

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `source_customer_id` | uuid | no | | merged away |
| `target_customer_id` | uuid | no | | survives |
| `performed_by_id` | uuid | no | | `users(id)` |
| `performed_at` | timestamptz | no | `now()` | |
| `undo_until` | timestamptz | no | `performed_at + interval '7 days'` | set by service from workspace setting (default 7 days, max 30) |
| `state` | text | no | `'running'` | `running` (job in progress, row exists from the first batch), `merged`, `undoing`, `undone` (event `customer.merge_reverted`), `finalized`, `failed` (F14 R-F14-3) |
| `error` | text | yes | | failure detail when `state='failed'` |
| `progress` | jsonb | no | `'{}'` | `{"v":1,"by_entity":{"contact":{"total":12,"done":12}}}`, updated per batch |
| `undone_at` / `undone_by_id` | timestamptz / uuid | yes | | |
| `source_snapshot` | jsonb | no | | the source row as it was (fields, visibility, tier, owner) so undo restores it exactly; schema `{"schema_version":1,"customer":{...columns...},"domains":[{"id","domain"}],"counts":{"contacts":12,"issues":340,"requests":9,"notes":4,"members":12}}` |
| `field_choices` | jsonb | yes | | which target fields were overwritten by source values during merge, `{"tier_id":"source"}` |

Indexes: `(workspace_id, state, undo_until)` (finalise job); `(target_customer_id)`; `(source_customer_id)`.
Constraint: `source <> target`; at most one live row per source: partial unique `(source_customer_id) where state in ('running','merged','undoing')`; chains are blocked until finalised.

`customer_merge_items` (no-std; PK `(merge_id, entity_type, entity_id)`; `workspace_id` + composite FK to `customer_merges`):

| Column | Type | Null | Notes |
|---|---|---|---|
| `merge_id` | uuid | no | |
| `entity_type` | text | no | `contact`, `domain`, `request`, `note`, `issue_reporter` (`issues.customer_id`), `member` (`workspace_members.customer_id`), `join_rule` (`domain_join_rules.customer_id`), `role_assignment`, `request_issue`, `issue_share` (`issue_shares.customer_id`), `project_link` (`customer_projects`), `csat_survey`, `external_ref`, `csat_response` (F14 R-F14-4: everything carrying a customer id is repointed and reversible) |
| `entity_id` | uuid | no | row moved |

Merge algorithm: one transaction per entity type in batches of 1000 (job), each batch writes items first, then repoints rows; target conflicts (same email contact, same domain) are resolved by keeping the target row and recording the dropped source row id in `source_snapshot`. Undo repoints items back, restores the source row, and fails with `conflict` if a moved row was since edited in a way that makes it ambiguous (item is skipped and listed in the result). After `undo_until` the finalise job sets `state='finalized'`, deletes the items, archives the source customer.
Events: `customer.merged`, `customer.merge_reverted`, `customer.merge_finalized`, `customer.merge_failed` (addenda; the last one when `state='failed'`). The merge repoints rows owned by 01 (`workspace_members.customer_id`, `domain_join_rules.customer_id`, `role_assignments` of scope customer) through 01's membership API, never by direct SQL on those tables. Permissions: `customer.merge` (audit `security`). Retention: `customer_merges` kept 1 year (audit), items purged on finalize.

### 3.11 `issue_shares` (owned by 01, R1; not defined here)
01 `3.27 issue_shares` is the only definition. Columns the visibility predicate relies on: `workspace_id`, `issue_id`, `grantee_user_id` (composite FK to `workspace_members(workspace_id,user_id)`; a `guest` or `customer` member), `level` (`view`, `comment`, `edit`), `expires_at`, `revoked_at`. Its supporting indexes are `(workspace_id, grantee_user_id) WHERE revoked_at IS NULL` and `(workspace_id, issue_id) WHERE revoked_at IS NULL` (01).
Consequences for this file: (1) 01's `issue_shares` carries both `user_id` and `customer_id` (organisation grantee), so sharing one ticket with a whole customer org is one share row with `customer_id` set (D-sd-13), and it also works on `visibility='internal'` tickets (S7). (2) `customer_merge_items` has an `issue_share` entity (`issue_shares.customer_id`, repointed through 01's API). (3) Events and atoms are 01's (`issue_share.created`, `issue_share.revoked`, atom `issue.share.guest`, catalog 2.1); this domain emits nothing about shares. (4) The predicate checks `revoked_at IS NULL` and `expires_at` at query time (never trusts the expiry job), see 7.2.

### 3.12 `customer_projects`
Purpose: links a customer organisation to a project ("Projects linked" tab of the customer page; optional per-organisation roadmap shares). Requested by F14 (R-F14-6) and F10 (R-F10-7). **D-F10-3 ANSWERED Nov 17: option (b)**: a roadmap share restricted to one customer organisation (`share_links.restrict_customer_id`, 04) lists **only projects linked here** (empty links give an empty roadmap, no fallback); see Owner-answer patches P1.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `customer_id` | uuid | no | | composite FK `(workspace_id, customer_id) -> customers(workspace_id, id)` |
| `project_id` | uuid | no | | composite FK `(workspace_id, project_id) -> projects(workspace_id, id)` (04) |
| `linked_by_id` | uuid | yes | | `users(id)` |

Constraints: `unique (workspace_id, customer_id, project_id)`. Indexes: the unique (customer page tab); `(workspace_id, project_id)` (project > customers chip, merge repoint).
Events: `customer.project_linked`, `customer.project_unlinked` (catalogue 3.13, existing). Permission: `customer.edit` to link or unlink, read through `customer.read` and `project.read`. Merge: items of `entity_type='project_link'` (3.10); on a conflicting `(customer, project)` the target row wins. Retention: hard delete on unlink or customer purge. Plan: entitlement `customers`.

## 4. Tables: SLA

### 4.1 Model in one paragraph
A **policy version** holds targets per `(priority, issue type override)`. When an issue is created or a relevant field changes, the engine resolves its policy (4.9), calendar (4.2) and target, and writes one `issue_sla` row per **metric** (`first_response`, `resolution`, `triage`). Each row carries `started_at`, `target_s`, accumulated pause time in SLA-seconds, and a materialised `due_at`; the scheduler wakes only at `next_check_at`. Everything is recomputed from events, never by polling every issue.

### 4.2 `calendars`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `name` | text | no | | |
| `description` | text | yes | | |
| `time_zone` | text | no | | IANA name (`Europe/Berlin`), validated against tzdata |
| `is_24x7` | boolean | no | false | when true `calendar_hours` rows are ignored (and forbidden by check in service); wall-clock arithmetic in UTC |
| `is_default` | boolean | no | false | workspace default; **the single source of business hours (R10)**: 03 `workspace_regional.business_hours` is dropped and the regional editor reads and writes this calendar through this domain's API |
| `version` | int | no | 1 | bumped on any change to hours/holidays (cache key) |
| `archived_at` | timestamptz | yes | | |

Constraints: partial unique `(workspace_id) where is_default and archived_at is null`; `unique (workspace_id, lower(name)) where archived_at is null`; a non-24x7 calendar needs at least one hours row (service check; deferred constraint trigger `calendar_has_hours`).
Indexes: unique ones. Events: `sla_calendar.created`, `sla_calendar.updated` (payload lists `affected_open_sla_count`), `sla_calendar.deleted` (archive and delete both emit it; delete is refused while referenced by a tier, customer, assignment or open `issue_sla`). Permissions: `sla.calendar.manage`; the regional editor in 03 also needs `workspace.regional.manage` and calls this API. Plan: entitlement `sla` (limit key `sla.calendars.max`, Pro 1). Workspace creation (`config.Init`, 03) calls `sla.SeedCalendars(workspace_id, timezone)` which inserts the two calendars of section 9 (default = business hours in the workspace time zone from `workspace_regional.timezone`); nothing is read from `workspace_regional` after that.

### 4.3 `calendar_hours`
Weekly pattern; several intervals per day allowed (lunch break). Intervals never cross midnight: an overnight shift is two rows (`22:00-24:00` on day d and `00:00-06:00` on day d+1).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `calendar_id` | uuid | no | | FK `calendars` ON DELETE CASCADE |
| `weekday` | smallint | no | | ISO 1=Mon..7=Sun |
| `start_minute` | smallint | no | | local minutes since midnight, 0..1439 |
| `end_minute` | smallint | no | | 1..1440, `> start_minute` |

Constraints: checks above; overlap prevention with `EXCLUDE USING gist (calendar_id WITH =, weekday WITH =, int4range(start_minute, end_minute) WITH &&)` (needs `btree_gist`). Index: `(calendar_id, weekday, start_minute)` (calendar load). Events: part of `sla_calendar.updated`. Retention: cascade.

### 4.4 `holidays`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `calendar_id` | uuid | no | | FK `calendars` ON DELETE CASCADE |
| `holiday_date` | date | no | | local date in the calendar's time zone |
| `name` | text | no | | |
| `kind` | text | no | `'closed'` | `closed` (no working time) or `reduced` (use `hours`) |
| `hours` | jsonb | yes | | required when `reduced`: `{"schema_version":1,"intervals":[{"start_minute":540,"end_minute":780}]}` |
| `source` | text | no | `'manual'` | `manual`, `ics`, `preset` |

Constraints: `unique (calendar_id, holiday_date)`; `check ((kind='reduced') = (hours is not null))`. Index: the unique one serves "holidays between d1 and d2". Import: ICS parser expands `VEVENT` all-day entries into rows (recurring rules expanded for 3 years ahead; a yearly refresh job for `source='ics'` entries when an `ics_url` is stored in calendar settings, D-sd-7 default: no refresh, manual re-import). Events: `sla_holiday.added`, `sla_holiday.removed` (ICS import emits one `added` with all dates). Retention: past holidays older than 5 years pruned.

### 4.5 `sla_calendar_assignments`
Purpose: which calendar a team (or workspace) uses. Customer and tier calendars are columns on `customers`/`customer_tiers`.

| Column | Type | Null | Notes |
|---|---|---|---|
| `team_id` | uuid | yes | null = workspace-level assignment (equivalent to `is_default`, kept for symmetry only when no default exists; resolver prefers `calendars.is_default`) |
| `calendar_id` | uuid | no | |

Constraints: `unique (workspace_id, team_id) nulls not distinct`. Index: unique. Events: `sla_calendar.assigned` (addenda). Permissions: `sla.calendar.manage`, `team.settings.servicedesk.edit`.

### 4.6 `sla_policies`
Header; content is in versions.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `team_id` | uuid | yes | | null = workspace-wide policy usable by any team; set = team policy |
| `name` | text | no | | |
| `description` | text | yes | | |
| `is_enabled` | boolean | no | true | disabled policies are skipped by resolution; running timers keep their version |
| `is_default` | boolean | no | false | fallback for its scope (team or workspace) |
| `current_version_id` | uuid | yes | | FK `sla_policy_versions` (deferrable initially deferred) |
| `version` | int | no | 1 | optimistic concurrency of the header (API `expected_version`); bumped on header edit and on publish. Not the content number, which is `sla_policy_versions.version` (the API names it `content_version`) (F15 Q-F15-2) |
| `archived_at` | timestamptz | yes | | |

Constraints: partial unique `(workspace_id, team_id) nulls not distinct where is_default and archived_at is null`; `unique (workspace_id, team_id, lower(name)) nulls not distinct where archived_at is null`.
Indexes: `(workspace_id, team_id) where archived_at is null and is_enabled`. Events: `sla_policy.created`, `sla_policy.updated` (publishing a new version is an update; payload `recalculate_open`, `open_count`), `sla_policy.archived`, `sla_policy.recalculation_requested`. Permissions: `sla.policy.manage` (policy, targets, applicability), `sla.escalation.manage` (escalation steps), `sla.recalculate`. Plan: entitlement `sla`; limit `sla.policies.max` (proposal: Pro 3, Plus 20, Enterprise unlimited).

### 4.7 `sla_policy_versions`
Immutable once created (service enforces; DB trigger `forbid_update` rejects updates except `is_current`-style pointer on the header).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `policy_id` | uuid | no | | FK `sla_policies` |
| `version` | int | no | | 1.. per policy; `unique (policy_id, version)` |
| `reopen_behavior` | text | no | `'resume'` | `resume` (resolution timer continues, time between resolve and reopen is not counted) or `restart` (new timer from reopen); D-sd-3 |
| `skip_first_response_if_staff_created` | boolean | no | true | tickets created by an internal member without a customer message start no first-response timer |
| `count_automated_replies` | boolean | no | false | auto-replies/rule-posted comments do not stop first-response |
| `escalate_when_paused` | boolean | no | false | reserved; steps never fire while paused (kept false and rejected if true in v1) |
| `change_note` | text | yes | | |
| `created_by_id` | uuid | no | | |

Events: `sla_policy.updated` (payload: version, `recalculate_open: bool`, `open_count`), plus `sla_policy.recalculation_requested` when the job is queued. Retention: versions referenced by any `issue_sla` are never deleted; unreferenced old versions may be pruned after 1 year.
"Recalculate open tickets" (optional per change, default offered yes with preview count): job `sla.rebase_policy` repoints running `issue_sla` rows of that policy to the new version and recomputes with the algorithm in 4.12 (started_at stays, target changes). Without it, only issues whose policy is resolved after publication use the new version.

### 4.8 `sla_targets`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `policy_version_id` | uuid | no | | FK `sla_policy_versions` |
| `priority` | smallint | no | | 0..4 (0 none) |
| `issue_type_id` | uuid | yes | | FK `issue_types`; null = all types; set = override for that type |
| `triage_s` | int | yes | | null = no triage timer; check `> 0` |
| `triage_mode` | text | no | `'business'` | `business` or `calendar` |
| `first_response_s` | int | yes | | null = no first-response timer |
| `first_response_mode` | text | no | `'business'` | |
| `resolution_s` | int | yes | | null = no resolution timer |
| `resolution_mode` | text | no | `'business'` | |

Constraints: `unique (policy_version_id, priority, issue_type_id) nulls not distinct`; checks on modes and positive seconds; at least one of the three durations not null; `first_response_s <= resolution_s` when both set (warning only in UI, check in service).
Lookup: `WHERE policy_version_id=$1 AND priority=$2 AND (issue_type_id=$3 OR issue_type_id IS NULL) ORDER BY issue_type_id NULLS LAST LIMIT 1` (most specific wins). Index: the unique one.
No row for the priority/type = no timer for that metric (not "infinite"). Business mode with a 24x7 calendar behaves as calendar time.
Events: part of `sla_policy.updated`. Permission: `sla.policy.manage`.

### 4.9 `sla_applicability_rules`
Purpose: ordered rules choosing a policy for an issue (admin-sla "Applicability").

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `team_id` | uuid | yes | | null = workspace-level list (evaluated after the team's list) |
| `sort_key` | text collate "C" | no | | order within `(workspace, team)` |
| `name` | text | no | | |
| `filter` | jsonb | no | | filter AST wrapper `{"schema_version":1,"filter":{...}}`; fields: issue type, customer tier (`customer.tier.key`), labels, team, `channel`, priority, customer, custom fields |
| `policy_id` | uuid | no | | FK `sla_policies` (policy team must be null or equal this rule's team) |
| `is_enabled` | boolean | no | true | |

Indexes: `(workspace_id, team_id, sort_key) where is_enabled` (resolution loads the list into memory, cached by `max(updated_at)`). Events: `sla_applicability.updated` (addenda). Permission: `sla.policy.manage`.

**Resolution order** (`ResolvePolicy(issue)`), first hit wins:
1. `customers.sla_policy_id` of the issue's customer (`issues.customer_id`), if the policy is enabled and (policy team null or equals issue team).
2. `customer_tiers.sla_policy_id` of that customer's tier, same checks.
3. The issue team's applicability rules by `sort_key`, then workspace-level rules (filter evaluated in memory on the issue snapshot; same AST evaluator as saved views).
4. `team_issue_types.sla_policy_id` for (issue team, issue type) (03, R2; per-type override of the team policy), if the policy is enabled.
5. Team default policy (`is_default`, team = issue team), then workspace default policy.
6. None: no `issue_sla` rows.
Calendar resolution: `customers.sla_calendar_id` > `customer_tiers.sla_calendar_id` > `sla_calendar_assignments(team)` > `calendars.is_default`. (D-sd-8 records this precedence as a decision.)
Explicit pinned customer/tier policy beats applicability rules by design: it is the only way to express "this customer always gets Gold" without editing filters.

### 4.10 `sla_pause_rules`
Authoritative pause definition (R3). **03 drops `statuses.pauses_sla`**; the workflow editor's "pauses SLA" toggle, the blueprint seeds and the SLA policy editor all read and write this table. No other table or column decides whether a clock is paused.

Two scopes, because policy versions are immutable but the status toggle is not tied to a policy:
- `scope='workspace'`: applies to every policy (and to issues without a matching policy it is simply never evaluated). Mutable, edited by the workflow editor toggle (written inside the 03 publish transaction through `sla.SetStatusPause(status_id, applies_to, reason_key, enabled)`) and seeded by blueprints (Support: "Waiting on customer").
- `scope='policy_version'`: belongs to one immutable policy version; used for filter pauses (a label such as `pending-third-party`) and for status pauses that only one policy wants.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `scope` | text | no | `'policy_version'` | `workspace`, `policy_version` |
| `policy_version_id` | uuid | yes | | FK `sla_policy_versions`; required iff `scope='policy_version'` |
| `kind` | text | no | | `status` or `filter` |
| `status_id` | uuid | yes | | composite FK `statuses(workspace_id,id)` (03); required when `kind='status'` (e.g. "Waiting on customer") |
| `filter` | jsonb | yes | | required when `kind='filter'` (only allowed for `scope='policy_version'`); wrapper AST `{"schema_version":1,"filter":{...}}`, e.g. label `pending-third-party`; evaluated on the issue snapshot |
| `applies_to` | text | no | `'resolution'` | `all`, `first_response`, `resolution`, `triage` (default: only resolution; first response keeps running while waiting) |
| `reason_key` | text | no | | `waiting_on_customer`, `waiting_on_third_party`, `custom`; plus `reason_label` shown in the log |
| `reason_label` | text | yes | | free text for `custom` |
| `position` | smallint | no | 0 | |
| `is_enabled` | boolean | no | true | workspace-scope rules are toggled, not deleted |
| `source` | text | no | `'policy'` | `workflow_editor`, `blueprint`, `policy`; informational (who created it) |

Constraints: `check ((scope='policy_version') = (policy_version_id is not null))`; `check ((kind='status') = (status_id is not null) and (kind='filter') = (filter is not null))`; `check (scope='policy_version' or kind='status')`; `unique (workspace_id, status_id, applies_to) where scope='workspace'`. Immutability trigger applies only to `scope='policy_version'` rows (they are rewritten as part of a new version).
Indexes: `(policy_version_id) where scope='policy_version'`; `(workspace_id, status_id) where scope='workspace' and is_enabled` (evaluation on status change loads these per issue's status).
Effect of a change to a workspace-scope rule: job `sla.reevaluate_pause(status_id)` walks open issues in that status (index `issues(status_id)` from 02) and pauses or resumes their timers, writing `issue_sla_pauses` rows; it runs in batches and never fires escalations for time already elapsed. Deleting a status (03 `status_deletion_plans`) deletes its workspace rule after reassigning issues and is **refused** while a current policy version references the status; 03 must offer a replacement status.
Semantics: an issue is paused for a metric when **any enabled** matching rule (workspace-scope or the issue's policy version) applies to that metric. Timers of metric `first_response` are not paused by default so "waiting on customer" does not stop the first-response clock (it is already stopped by then).
Events: `sla_pause_rule.updated` (addenda; workspace-scope changes only, audit); the pause itself is `issue_sla.paused`. Permissions: the workflow-editor toggle needs `sla.policy.manage` in addition to the workflow edit atom of 03 (03's addendum writes `sla.manage`, which is not a catalog atom and is read as `sla.policy.manage`); the write happens in the publish transaction under the publisher; edits in the policy editor use `sla.policy.manage`. The toggle also emits 03's `status.updated` (`changed` includes the SLA pause flag). Plan: `sla`. On workspaces without entitlement `sla` the toggle is hidden and rows are ignored.

### 4.11 `sla_escalation_steps`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `policy_version_id` | uuid | no | | FK |
| `metric` | text | no | | `first_response`, `resolution`, `triage` |
| `trigger_kind` | text | no | | `percent` (of effective target consumed) or `after_breach` |
| `percent` | smallint | yes | | 1..99 for `percent` (breach itself = the implicit step at 100, see below) |
| `offset_s` | int | yes | | seconds after breach for `after_breach`, measured in the timer's own mode, `> 0` |
| `webhook_event` | text | yes | | `high_risk` (step firing emits `issue_sla.at_risk`, webhook `IssueSLA/high_risk`), or null (step emits `issue_sla.escalation_triggered`) |
| `actions` | jsonb | no | `'[]'` | list of rule-engine actions, schema below |
| `position` | smallint | no | 0 | |

An implicit step at 100% (breach) always exists per timer: it sets `breached_at`, emits `issue_sla.breached` (webhook `IssueSLA/breached`) and runs the actions of an explicit step with `trigger_kind='percent', percent=100` if configured (allowed value 100 only for this reason: check `percent between 1 and 100`). Defaults seeded: 50 (notify assignee), 75 (`high_risk`, notify assignee + lead), 100 (notify channel, bump priority), breach+4h (reassign to lead).
Constraints: `check ((trigger_kind='percent') = (percent is not null) and (trigger_kind='after_breach') = (offset_s is not null))`; `unique (policy_version_id, metric, trigger_kind, percent, offset_s) nulls not distinct`.
Index: `(policy_version_id, metric, position)`.
JSONB `actions` (schema version 1, same action vocabulary as the rule engine registry in 06; executed with `actor_type='system'` and `origin_tag='sla'` (R6 values), respecting gates unless `bypass_gates` which escalations never set):
```json
{ "schema_version": 1, "items": [
  { "type": "notify", "targets": ["assignee", "team_lead", {"group_id": "0192..."}, {"channel_route_id": "0192..."}], "template": "sla_warning" },
  { "type": "set_field", "field": "priority", "value": 1 },
  { "type": "reassign", "to": {"role_field": "team_lead"} },
  { "type": "run_rule", "rule_id": "0192..." }
] }
```
(`actions` is stored as that object, not a bare array, so it can be versioned.) Events: part of `sla_policy.updated`; firing emits `issue_sla.at_risk` or `issue_sla.escalation_triggered` (with the implicit 100% step `issue_sla.breached`). Permission: `sla.escalation.manage`.

### 4.12 `issue_sla`
Purpose: the per-issue timer; the only high-volume table of the SLA engine (up to 3 rows per issue, normally 2: 2M-3M rows at 1M issues).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `issue_id` | uuid | no | | FK `issues` ON DELETE CASCADE |
| `metric` | text | no | | `first_response`, `resolution`, `triage` |
| `policy_id` | uuid | no | | FK `sla_policies` |
| `policy_version_id` | uuid | no | | FK `sla_policy_versions` |
| `calendar_id` | uuid | no | | FK `calendars`; frozen at start (D-sd-7) |
| `calendar_version` | int | no | | calendar version used for the last computation |
| `time_mode` | text | no | | `business` or `calendar` (from target) |
| `target_s` | int | no | | effective target seconds from `sla_targets` at last (re)resolve |
| `extension_s` | int | no | 0 | added by overrides (`extend`), may be negative via `reduce`; `target_s + extension_s > 0` |
| `started_at` | timestamptz | no | | clock start (issue creation, or reopen restart/reset) |
| `paused_since` | timestamptz | yes | | non-null while paused |
| `paused_total_s` | int | no | 0 | SLA-seconds (in this timer's `time_mode` and calendar) spent paused before `paused_since` |
| `due_at` | timestamptz | yes | | materialised breach instant `Advance(started_at, target_s + extension_s + paused_total_s)`; while paused it holds the value as if resumed now is NOT used: it keeps the last running value (stale by design) and `state='paused'` tells consumers to ignore it for countdowns |
| `state` | text | no | `'running'` | `running`, `paused`, `met` (stop condition reached before or after breach), `stopped` (override stop / no longer applicable; event `issue_sla.stopped` reasons `deleted`, `canceled`, `override`, `policy_detached`) |
| `breached_at` | timestamptz | yes | | the true breach instant (`due_at` at the time), not the detection time; stays set even if later met |
| `stopped_at` | timestamptz | yes | | when `met`/`stopped` |
| `elapsed_s` | int | yes | | SLA-seconds consumed at stop = `Work(started_at, stopped_at) - paused_total_s` (reports) |
| `next_check_at` | timestamptz | yes | | earliest unfired escalation step or breach instant; null when paused/stopped/met |
| `fired_step_ids` | uuid[] | no | `'{}'` | steps already executed for this `started_at` epoch |
| `epoch` | int | no | 1 | incremented by `reset`/`restart`; part of event idempotency keys |
| `recomputed_at` | timestamptz | no | `now()` | |
| `version` | int | no | 1 | bumped by every engine or override write; guard for override `expected_version` and for the recompute guard in events.md (F15 Q-F15-1) |
| `stop_reason` | text | yes | | set when `state` is `met` or `stopped`; check in `first_reply`, `completed`, `triage_accepted`, `triage_left`, `canceled`, `deleted`, `override`, `policy_detached`, `triage_declined`; UI label, reports and resume-from-stop logic (F15 Q-F15-3) |

Constraints: `unique (issue_id, metric)`; checks on enums; `check (state <> 'paused' or paused_since is not null)`; `check (state in ('met','stopped') or stopped_at is null)`; `check (next_check_at is null or state = 'running')`.
Indexes (each with its query):
1. `(next_check_at) where next_check_at is not null` : scheduler (`state='running'` implied by check); this index only holds running timers, small.
2. `(workspace_id, due_at) where state = 'running'` : "Breaching soon" slice for dashboards/widgets (also covered on issues by `sla_next_due_at`).
3. `(issue_id)` via unique: issue SLA block, recompute.
4. `(workspace_id, policy_version_id) where state in ('running','paused')` : rebase job and "recalculate open tickets" preview count.
5. `(workspace_id, breached_at) where breached_at is not null` : breach reports.
6. `(workspace_id, calendar_id) where state in ('running','paused')` : calendar change impact count.
7. `(workspace_id, started_at)` and `(workspace_id, stopped_at) where stopped_at is not null` : 04's per-date recompute windows for `sla_stats_daily` (F15 Q-F15-4; created `CONCURRENTLY`).
Queue/list sorting by SLA uses **`issues.sla_next_due_at`** (R5), not a join: the engine writes, in the same transaction, `issues.sla_next_due_at = min(due_at) over running timers` and `issues.sla_state` with exactly the R5 values `none` (no `issue_sla` rows), `ok`, `at_risk` (past a `high_risk` step), `breached` (any timer has `breached_at`), `paused` (all remaining live timers paused). When every timer is `met`/`stopped` the state is `ok`, or `breached` if any timer breached; there is no `met` value on `issues`. `issues.has_sla` is generated by 02 (`sla_state <> 'none'`) and is **not** written here. `issues.sla_next_due_at` and `issues.sla_state` are the only issue columns this domain writes (besides `demand_*`).
RLS: standard; the scheduler role is the only system-wide reader (7.6).
Retention: lives with the issue; deleted with the issue; for archived issues rows stay.
Events (catalog 3.14, stored in `issue_events` store `IE`, ordering scope issue): `issue_sla.set` (timer started, re-resolved or rebased; payload `cause`), `issue_sla.paused`, `issue_sla.resumed`, `issue_sla.due_changed` (priority, recalc, calendar, tier, override), `issue_sla.at_risk`, `issue_sla.escalation_triggered`, `issue_sla.breached`, `issue_sla.met`, `issue_sla.stopped`, `issue_sla.overridden`. Old-to-catalog name map: started/rebased/reset/extended -> `set` or `due_changed`, warned -> `at_risk`, escalated -> `escalation_triggered`. Webhook (model `IssueSLA`): `set` <- `issue_sla.set`; `high_risk` <- `issue_sla.at_risk`; `breached` <- `issue_sla.breached`. Visibility: **internal always** (events.md section 7 rule R9: SLA internals are never customer-visible); the earlier optional customer SLA exposure is removed (D-sd-14).
Permissions: `sla.read` (see timers), `sla.override`, `sla.recalculate`, `sla.report.read`. Plan: entitlement `sla`; non-24x7 calendars are bounded by limit `sla.calendars.max` (Pro 1, Plus+ unlimited, proposal).

#### The clock algorithm
Notation: `W(cal, t1, t2)` = working seconds between instants (calendar mode: `t2 - t1`; business mode: sum over the calendar's open intervals). `Adv(cal, t, s)` = the instant where `W(cal, t, x) = s`, the inverse. Both are pure functions in the Go package `sla/clock`, calendar loaded from an in-memory cache keyed by `(calendar_id, version)`.

Invariant: for a running timer `due_at = Adv(cal, started_at, target_s + extension_s + paused_total_s)`. `paused_total_s` is measured in the same SLA-time unit (`W` over each pause interval), so the formula is exact for business time as well.

Triggering events -> `Recompute(issue_id, reason)` (called inside the transaction of the change, by the module `sla` hook registered on the issues service; D-sd-5):

| Event | Effect |
|---|---|
| `issue.created` (catalog; in-transaction service hook) | resolve policy + calendar + targets; create rows for metrics with a target; `started_at = created_at`; `first_response` skipped if `skip_first_response_if_staff_created` and creator is internal and no customer message; `triage` only if the issue is created in a triage-category status; evaluate pause rules immediately |
| `issue.status_changed` | evaluate pause rules (pause/resume); if new category is completed/canceled: stop `resolution` (`met`, `stopped_at=now`, `elapsed_s`), stop `first_response` and `triage` if still running only when the policy says so (default: first-response keeps running until a reply, but a canceled/completed issue stops it as `stopped`, not breached); if leaving the triage category set triage `met`; on reopen (completed -> not completed) apply `reopen_behavior` |
| `issue.priority_changed`, `issue.type_changed` | re-resolve target; `target_s` changes, `started_at` and `paused_total_s` stay (due moves); already-breached timers keep `breached_at` |
| `issue.moved`, `issue.customer_changed`, `issue.label_added`, `issue.label_removed` | re-resolve policy/calendar; if policy or calendar changed: rebase = convert consumed time to the new policy (below); labels also re-evaluate filter pause rules |
| `comment.created` (external, `is_first_staff_reply`, author internal member, actor type user or `count_automated_replies`) | `first_response` -> `met` if still running |
| `comment.created` (external, author customer) | re-evaluate pause rules (statuses may be changed by automations, not by the engine); `issues.last_customer_reply_at` is maintained by 02's comment service |
| `email_message.sent` (outbound agent reply) | same as an external agent comment (email replies create the external comment first, so normally no extra work) |
| `POST /v1/issues/{id}/sla/override` (`sla.override`) | see overrides |
| `sla_policy.updated` with `recalculate_open` (job queued as `sla_policy.recalculation_requested`) | batch rebase |
| `customer.tier_changed`, `customer.sla_binding_changed` | re-resolve policy/calendar of open tickets of that customer (async job through the `events-sla` queue, batched) |
| `issue.completed`, `issue.canceled`, `issue.reopened`, `issue.deleted`, `issue.restored` | stop / reopen / stop-and-detach per the status rule above |
| `sla_calendar.updated` | no automatic change; admin can run "recalculate affected tickets" (preview count) which runs rebase with the new `calendar_version` (D-sd-7) |
| scheduler tick | process due `next_check_at` (below) |

Pause/resume (evaluated against the enabled `sla_pause_rules` of both scopes, 4.10): on becoming paused: `paused_since = now`, `state='paused'`, `next_check_at = null`, insert `issue_sla_pauses` row (reason). On resume: `paused_total_s += W(cal, paused_since, now)`, `paused_since = null`, `state='running'`, `due_at = Adv(cal, started_at, target_s + extension_s + paused_total_s)`, close pause row with `work_s`.

Escalation instants (for an unfired step, effective target `T = target_s + extension_s`):
- percent p: `Adv(cal, started_at, floor(T * p / 100) + paused_total_s)`
- breach (100): `due_at`
- after_breach: `Adv(cal, due_at, offset_s)` in the timer's mode.
`next_check_at = min(instants of unfired steps incl. the implicit breach step)`; `due_at` itself is the instant of the last percent step. Computed in one pass at every recompute.

Scheduler (EventBridge Scheduler every minute -> `scheduler` Lambda -> job `sla.tick`, or `cmd/worker` loop every 30 s in container mode):
```sql
-- system role (BYPASSRLS, section 7.6); claim in one statement
WITH due AS (
  SELECT id FROM issue_sla
  WHERE next_check_at IS NOT NULL AND next_check_at <= now() + interval '30 seconds'
  ORDER BY next_check_at
  LIMIT 500
  FOR UPDATE SKIP LOCKED)
SELECT s.* FROM issue_sla s JOIN due USING (id);
```
For each row (inside a transaction with `app.workspace_id` set to the row's workspace): re-read under lock; if `state='running'` fire every unfired step whose instant `<= now()` in ascending instant order (catch-up after outage is safe: `breached_at = due_at`, not `now()`), append to `fired_step_ids`, enqueue step actions and events through the outbox with idempotency key `sla:{issue_sla_id}:{epoch}:{step_id|breach}`; recompute `next_check_at`; commit. Rows with `next_check_at` within 30 s ahead are processed at their instant by a delayed job (SQS delay seconds) rather than waiting for the next tick; precision target: events within 60 s of the instant in Lambda mode, 5 s in worker mode. If a pause started between claim and execution the lock re-read sees `state='paused'` and does nothing.

Business-hours arithmetic (`W`, `Adv`):
1. Load calendar: tz, weekly intervals per weekday, holiday map by local date.
2. Convert the start instant to local date/time in `time_zone`. Iterate local dates. For each date: if a holiday `closed` -> skip; if `reduced` -> use its intervals; else weekly intervals of its weekday.
3. Each interval `[start_minute, end_minute)` is resolved to instants in UTC by the rules in "DST" below; the interval length is the **real elapsed** seconds between the two instants.
4. `W` clips each interval to `[t1, t2)` and sums. `Adv` consumes intervals in order until `s` seconds are used, returns the instant inside the interval where it runs out (at an exact interval end it returns that end instant; for a start instant outside hours the first working instant is used).
5. Bounds: horizon 400 local days from `t1` for `Adv` (return error `sla_horizon_exceeded`, the timer is set to `calendar` mode fallback and flagged in the audit log); weekly fast-forward: when a whole week has no holidays and `s` exceeds weekly capacity, skip `floor(s / weekly_capacity)` weeks in one step. Cost per call is O(days) and a calendar day is O(intervals); typical 8-hour target = 1-3 iterations.
6. A calendar with zero weekly capacity is rejected at save.

DST handling (all conversions with IANA tzdata, `time_zone` on the calendar, not the user):
- **Gap** (spring forward, local time does not exist, e.g. 02:30 on the change day): the instant resolves forward by the gap length (02:30 -> 03:30). An interval starting inside a gap starts at the first valid instant after the gap; an interval ending inside a gap ends at the gap start.
- **Overlap** (fall back, local time occurs twice): an interval **start** resolves to the first occurrence; an interval **end** resolves to the last occurrence. So a calendar open 00:00-06:00 on a fall-back day counts 7 real hours, and spring-forward 5 real hours. For normal office hours (09-17) nothing changes.
- 24x7 / `calendar` mode ignores time zones entirely (UTC seconds), so a "24 hour" target is always 86400 s.
- Holidays are matched on the **local date**, never on UTC date.
- Calendar tz change = `calendar.updated`; running timers keep the old computation until recalculated.
- Tests (required, in `sla/clock`): property tests `W(t, Adv(t, s)) = s`, monotonicity, DST transition days for `Europe/Berlin`, `America/New_York`, `Australia/Lord_Howe` (30 min DST), `Asia/Kolkata` (no DST, half-hour offset), midnight-crossing, holiday on a Friday, `reduced` days.

Rebase when policy/calendar/target changes (not a restart): `consumed = W(old_cal, started_at, now) - paused_total_s` (or up to `paused_since` if paused); then `started_at = now`, `paused_total_s = 0`, `extension_s = 0`, `target_s = max(1, new_target - consumed)` converted to the new mode if it changed (consumed is taken as the same number of seconds), `epoch` unchanged, `fired_step_ids` reset only for steps whose percent threshold is now in the future (steps already past stay fired). Audit entry `sla.rebased` with old/new values. Priority/type changes with the same policy do **not** rebase: they only swap `target_s` (due moves because `started_at` stays).

### 4.13 `issue_sla_pauses`
Purpose: "pause reasons logged"; reports on time waiting on customer.

| Column | Type | Null | Notes |
|---|---|---|---|
| `issue_sla_id` | uuid | no | FK `issue_sla` ON DELETE CASCADE |
| `issue_id` | uuid | no | denormalised for issue-history queries |
| `paused_at` | timestamptz | no | |
| `resumed_at` | timestamptz | yes | null while open |
| `reason_key` | text | no | from pause rule or `manual`; also `resolved` and `detached` for gap rows written on reopen-resume and on re-attach of a policy (F15 Q-F15-5) |
| `counted` | boolean | no | true; false for a pause that began after the breach (not subtracted from `paused_total_s`), so `paused_total_s` can be re-derived exactly when a calendar changes (F15 Q-F15-5, RULE-23/31 there) |
| `rule_id` | uuid | yes | `sla_pause_rules.id` that matched (no FK: version-scope rows may be pruned and workspace-scope rows may be deleted) |
| `status_id` | uuid | yes | status at pause time |
| `work_s` | int | yes | SLA-seconds paused (set on resume) |

Indexes: `(issue_sla_id, paused_at)`; `(workspace_id, reason_key, paused_at)` (reports); partial `(issue_sla_id) where resumed_at is null` (one open pause: enforced by partial unique). Retention: with the issue; no separate expiry.

### 4.14 `sla_overrides`
Append-only log of manual interventions (audited, `sla.override`).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `issue_sla_id` | uuid | no | | FK |
| `issue_id` | uuid | no | | denormalised |
| `action` | text | no | | `extend`, `reduce`, `stop`, `reset`, `resume_stopped` |
| `delta_s` | int | yes | | for `extend`/`reduce`, SLA-seconds, `> 0` |
| `reason` | text | no | | required, 5..1000 chars (check `length(trim(reason)) >= 5`) |
| `actor_id` | uuid | no | | `users(id)` |
| `before` / `after` | jsonb | no | | `{state, due_at, target_s, extension_s, paused_total_s, breached_at}` snapshots |

Effects: `extend`: `extension_s += delta`; `reduce`: `extension_s -= delta` (min effective target 60 s); `stop`: `state='stopped'`, `next_check_at=null`; `reset`: `started_at=now`, `paused_total_s=0`, `extension_s=0`, `breached_at=null`, `fired_step_ids='{}'`, `epoch+1`, `state` re-evaluated; `resume_stopped`: back to running with the timer re-based as reset. Indexes: `(issue_id, created_at desc)`, `(workspace_id, created_at desc)` (override audit report). Events: `issue_sla.overridden` (payload `action` enum extended in the addenda with `reduce`, `resume_stopped`), together with `issue_sla.due_changed` (cause `override`) or `issue_sla.stopped` (reason `override`); audit level `security`. Permission: `sla.override` (scopes workspace, team, customer). Retention: 2 years (audit).

### 4.15 SLA reporting rollups (owned by 04, R-accepted)
`sla_stats_daily` is owned by 04 (monthly-partitioned rollup, 04 12.5, S1); no SLA rollup table lives in this file. 04's refresh job (`sla.rollup`) uses events only as dirty markers and recomputes each date from these sources, which this domain guarantees: `issue_sla` columns `id, issue_id, metric, policy_id, started_at, state, stopped_at, breached_at, elapsed_s, target_s, extension_s, paused_total_s` (authoritative for every measure except at-risk counts), joined to `issues` (`team_id, priority, customer_id, assignee_id, deleted_at`); and `issue_events` rows `issue_sla.at_risk` (payload `sla_id`, `team_id` from S15) for the at-risk count. Events read as markers: `issue_sla.set|met|breached|at_risk|stopped|due_changed` (04's `issue_sla.started` is the catalog's `issue_sla.set`). Payloads carry `sla_id, kind` (= `issue_sla.metric`), `policy_id, policy_version, calendar_id`, and the envelope `scope` carries `team_id`, `customer_id` (the issue's `customer_id`), `issue_id`; `met` and `breached` also carry `priority`, `elapsed_s`, `paused_s`, `target_s` (amendment in `catalogs/addenda/05-events.md`). A rebase resets `started_at` (04 counts it again); `breached_at` is the true breach instant. Health scoring (3.3) reads `issue_sla.breached_at` joined to `issues.customer_id` directly (bounded by the `(workspace_id, breached_at)` index), not `sla_stats_daily`.

## 5. Tables: agent tooling and CSAT

### 5.1 `canned_response_categories`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `name` | jsonb | no | | per-language names `{"en":"Billing","de":"Abrechnung"}`; at least the workspace default language |
| `team_id` | uuid | yes | | null = workspace-wide |
| `sort_key` | text collate "C" | no | | |
| `archived_at` | timestamptz | yes | | |

Index: `(workspace_id, team_id, sort_key) where archived_at is null`. Events: `canned_category.created`, `canned_category.updated`, `canned_category.deleted` (addenda; archive emits `deleted`). Permission: `canned.manage` (unconditioned grant = shared library). Plan: `canned`.

### 5.2 `canned_responses`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `scope` | text | no | | `workspace`, `team`, `personal` |
| `team_id` | uuid | yes | | required for `team` scope (check) |
| `owner_id` | uuid | yes | | required for `personal`, creator for shared |
| `category_id` | uuid | yes | | FK `canned_response_categories` |
| `title` | text | no | | picker label, max 120 |
| `shortcut` | text | yes | | slash trigger without slash, `^[a-z0-9_-]{1,32}$`, e.g. `refund` for `/refund` |
| `default_language` | text | no | | FK `languages(code)`; the translation row with this code must exist |
| `merge_fields` | text[] | no | `'{}'` | derived list of fields used (validation + preview) |
| `visibility` | text | no | `'external'` | default visibility the composer sets: `external` or `internal` |
| `is_active` | boolean | no | true | |
| `usage_count` | int | no | 0 | total, approximate (batched increments) |
| `last_used_at` | timestamptz | yes | | |
| `sort_key` | text collate "C" | no | | |
| `version` | int | no | 1 | |
| `archived_at` | timestamptz | yes | | |

Constraints: scope checks (`scope='team'` requires `team_id`; `scope='personal'` requires `owner_id`); unique `(workspace_id, shortcut) where scope='workspace' and shortcut is not null and archived_at is null`; unique `(workspace_id, team_id, shortcut) where scope='team' ...`; unique `(workspace_id, owner_id, shortcut) where scope='personal' ...` (resolution order personal > team > workspace).
Indexes: `(workspace_id, scope, team_id, sort_key) where archived_at is null and scope <> 'personal'` (shared library); `(workspace_id, owner_id, sort_key) where scope='personal' and archived_at is null` (my responses); `(category_id)`; `(workspace_id, shortcut)` picker slash lookup; trigram on `title` (picker search).
Events: `canned_response.created`, `canned_response.updated`, `canned_response.deleted` (archive emits `deleted`), `canned_response.used` (catalog: analytics-only, no durable store; a batched consumer folds it into `template_usage_daily`; the per-use trace is the comment). Permissions: `canned.read` (insert), `canned.manage` (condition `own_only` = personal responses; shared and team responses need the unconditioned grant). Settings key `comments.allow_canned` (registry contribution, see `Registry contributions`) gates insertion. Plan: entitlement `canned`. Customers never see this table.

### 5.3 `canned_response_translations`
| Column | Type | Null | Notes |
|---|---|---|---|
| `canned_response_id` | uuid | no | FK ON DELETE CASCADE |
| `language_code` | text | no | FK `languages(code)` |
| `subject` | text | yes | used when the reply is sent as email subject suffix/title (optional) |
| `body_json` | jsonb | no | rich text; merge fields as inline nodes `{"type":"smart_value","attrs":{"key":"customer.name","fallback":"there"}}` (ADR-007 schema extension registered here) |
| `body_text` | text | no | derived |
| `is_machine_translated` | boolean | no | default false; set when generated by translation service, marked in picker |

PK `(canned_response_id, language_code)` (no-std id; has `workspace_id`, timestamps). Pick order at insert time: ticket's customer language (`customer_contacts.locale` or `issues.source_lang`) -> workspace default language -> response `default_language`; the agent can switch language in the picker.
Merge fields (allow-listed, rendered server-side at insert so the agent sees the result): `customer.name`, `customer.tier`, `contact.name`, `contact.first_name`, `issue.key`, `issue.title`, `issue.status`, `issue.url` (portal link), `agent.name`, `agent.first_name`, `team.name`, `sla.due_at` (only when agent chooses), `workspace.name`. Unknown or missing values use `fallback` or empty string; unknown keys are rejected on save. Index: PK. Events: part of `canned_response.updated`.

### 5.4 `macros`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `scope` | text | no | | `workspace`, `team`, `personal` |
| `team_id` | uuid | yes | | |
| `owner_id` | uuid | yes | | |
| `name` | text | no | | |
| `description` | text | yes | | |
| `actions` | jsonb | no | | schema 5.4.1 |
| `shortcut` | text | yes | | command palette alias |
| `is_active` | boolean | no | true | |
| `is_valid` | boolean | no | true | false when a referenced status/label/user/canned response disappeared |
| `validation_errors` | jsonb | yes | | `[{"index":2,"code":"status_not_found","ref":"0192.."}]` |
| `usage_count` | int | no | 0 | approximate total |
| `last_used_at` | timestamptz | yes | | |
| `sort_key` | text collate "C" | no | | |
| `version` | int | no | 1 | |
| `archived_at` | timestamptz | yes | | |

Constraints: same scope checks as canned responses; `unique (workspace_id, scope, team_id, owner_id, lower(name)) nulls not distinct where archived_at is null`.
Indexes: as canned responses (shared library by team; mine); `(workspace_id, is_valid) where not is_valid` (admin attention list).
Run semantics: `POST /v1/issues/{id}/macros/{id}/run` (`macro.run`) executes all actions in **one transaction** through the normal issue service (gates, permissions, field configs apply to the **running user**; a macro can never grant what the agent lacks). Failure of any step rolls back everything and returns the failing step index (`422 gate_failed` keeps the standard shape so the UI can prompt for missing fields and retry). Success emits `macro.executed` (stored in `issue_events`, shows in History with the macro name) plus the events of each individual change, each carrying `source='macro'`.
Events: `macro.created`, `macro.updated`, `macro.deleted` (archive emits `deleted`), `macro.executed`. Permissions: `macro.read` (list), `macro.run`, `macro.manage` (condition `own_only` = personal macros). Plan: entitlement `service_desk` (the catalog keeps macros under it).

#### 5.4.1 JSONB `macros.actions` (schema version 1)
```json
{
  "schema_version": 1,
  "items": [
    { "type": "reply", "canned_response_id": "0192a...", "language": "ticket", "visibility": "external" },
    { "type": "comment", "visibility": "internal", "body_json": { "type": "doc", "content": [] } },
    { "type": "set_status", "status_id": "0192b..." },
    { "type": "set_priority", "value": 2 },
    { "type": "assign", "to": "me" },
    { "type": "add_labels", "label_ids": ["0192c..."] },
    { "type": "remove_labels", "label_ids": [] },
    { "type": "set_field", "field": "resolution", "value": "Fixed" },
    { "type": "add_subscribers", "user_ids": [] },
    { "type": "set_visibility", "value": "customer_shared" }
  ]
}
```
`assign.to`: `me`, `unassigned`, `{"user_id": ...}`, `{"group_id": ..., "strategy":"round_robin"}`. `language`: `ticket` (auto) or a code. Order is execution order; max 20 items. Reply actions are placed first by the editor convention (not enforced).

### 5.5 `template_usage_daily`
Usage stats without a row per use (no-std, rollup upsert `ON CONFLICT .. DO UPDATE SET uses = uses + EXCLUDED.uses`; incremented by a batched consumer of `macro.executed` and `canned_response.used`).

| Column | Type | Null | Notes |
|---|---|---|---|
| `workspace_id` | uuid | no | |
| `entity_type` | text | no | `canned_response`, `macro` |
| `entity_id` | uuid | no | |
| `day` | date | no | UTC |
| `team_id` | uuid | yes | key column `team_key` (nil UUID if null) |
| `user_id` | uuid | no | agent |
| `uses` | int | no | |
| `csat_sum` | int | no | default 0; sum of scores of tickets resolved within 24 h after use (macro effectiveness), optional |
| `csat_count` | int | no | default 0 |

PK `(workspace_id, entity_type, entity_id, day, team_key, user_id)`. Index: `(workspace_id, entity_type, day)`. Retention: 400 days. Permission: `canned.manage` / `macro.manage` (unconditioned grant) to read usage of shared items, anyone sees own personal stats.

### 5.6 `csat_survey_templates`
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `name` | text | no | | |
| `team_id` | uuid | yes | | null = workspace template; teams pick via settings `csat.template_id` |
| `is_default` | boolean | no | false | one default per scope |
| `scale_max` | smallint | no | 5 | check `= 5` in v1 (1-5 stars) |
| `question` | jsonb | no | | per language: `{"en":"How did we do on {{issue.key}}?"}`; merge fields as canned responses |
| `comment_prompt` | jsonb | yes | | per language |
| `thanks_message` | jsonb | yes | | per language |
| `allow_comment` | boolean | no | true | |
| `comment_required_below` | smallint | yes | | require comment when score is below this (e.g. 3) |
| `deliver_email` | boolean | no | true | email link delivery |
| `deliver_in_ticket` | boolean | no | true | prompt in the ticket for the customer |
| `expires_after_days` | smallint | no | 14 | survey link validity |
| `email_template_key` | text | no | `'csat_request'` | key in branding email templates (03) |
| `version` | int | no | 1 | |
| `archived_at` | timestamptz | yes | | |

Constraints: partial unique default per `(workspace_id, team_id) nulls not distinct`; check at least one delivery true. Index: `(workspace_id, team_id) where archived_at is null`. Events: `csat_template.created`, `csat_template.updated`, `csat_template.archived` (addenda). Permission: `csat.manage`. Plan: entitlement `csat`.
Enablement: **not here.** Settings keys in `settings` (03 registry; `csat.enabled` already exists there, the rest are registry contributions, see `Registry contributions`; inheritance X1, **default off**): `csat.enabled` (bool, workspace default false, team override), `csat.template_id`, `csat.send_delay_s` (default 3600, `Resolved` + delay), `csat.min_interval_days_per_contact` (default 7, do not survey the same contact more than once per interval), `csat.exclude_labels`.

### 5.7 `csat_surveys`
One row per survey sent for a resolution.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `issue_id` | uuid | no | | FK `issues` |
| `template_id` | uuid | no | | FK; `template_version` int copied |
| `team_id` | uuid | no | | denormalised |
| `customer_id` | uuid | yes | | denormalised |
| `recipient_user_id` | uuid | yes | | requester (customer member) |
| `recipient_email` | citext | yes | | for stub/contact without user |
| `agent_id` | uuid | yes | | assignee/resolver at resolution time (reports per agent) |
| `language_code` | text | no | | FK `languages(code)` used to render |
| `state` | text | no | `'scheduled'` | `scheduled`, `sent`, `answered`, `expired`, `cancelled`, `skipped` |
| `skip_reason` | text | yes | | catalog values `disabled`, `opted_out`, `recent` (min interval per contact), `reopened`; this file adds `no_recipient`, `suppressed_address`, `excluded_label` (payload amendment in the addenda) |
| `scheduled_at` | timestamptz | no | | resolution time + delay |
| `sent_at` / `answered_at` | timestamptz | yes | | |
| `expires_at` | timestamptz | no | | |
| `token_hash` | bytea | no | | SHA-256 of the link token; token format `<workspace_short_id>.<32 random bytes base64url>` shown only in the email |
| `delivery_email_message_id` | uuid | yes | | FK `email_messages` |
| `in_ticket_shown_at` | timestamptz | yes | | first time the in-ticket prompt was rendered |

Constraints: `unique (token_hash)` globally (no workspace in index); `unique (issue_id, scheduled_at)`; one open (`scheduled`/`sent`) survey per issue: partial unique `(issue_id) where state in ('scheduled','sent')`.
Indexes: `(scheduled_at) where state='scheduled'` (sender job, system role); `(workspace_id, issue_id)`; `(workspace_id, team_id, answered_at)`; `(workspace_id, recipient_user_id, sent_at desc)` (interval rule); `(expires_at) where state='sent'`.
Lifecycle: created by a rule-like consumer on `issue.status_changed` into a completed-category status when CSAT effective-enabled; cancelled on reopen before sending; if the contact is in `email_suppressions` only in-ticket delivery remains.
Events: `csat_survey.scheduled`, `csat_survey.sent`, `csat_survey.expired`, `csat_survey.skipped` (cancellation on reopen is `skipped` with reason `reopened`). Idempotency: catalog `T` keys. Customer visibility profile `P-CSAT` for `sent`. Permission: `csat.read`. Retention: 2 years. Timer: tick `tick-expiry` handles `send_at` / `expires_at` (events.md 6).

### 5.8 `csat_responses`
| Column | Type | Null | Notes |
|---|---|---|---|
| `survey_id` | uuid | no | FK, `unique` (one response per survey) |
| `issue_id` | uuid | no | denormalised |
| `team_id` / `customer_id` / `agent_id` | uuid | no/yes/yes | denormalised from survey for reports |
| `score` | smallint | no | `check between 1 and 5` |
| `comment_text` | text | yes | max 4000, plain text |
| `source` | text | no | `email_link`, `in_ticket` |
| `language_code` | text | yes | |
| `answered_by_id` | uuid | yes | when answered in-ticket (authenticated) |
| `ip_hash` | bytea | yes | HMAC of IP for abuse analysis, not reversible |

Indexes: `(workspace_id, team_id, created_at desc)` (CSAT results per team/period); `(workspace_id, agent_id, created_at desc)`; `(workspace_id, customer_id, created_at desc)` (health signal); `(workspace_id, score, created_at)`; `(issue_id)`.
Visibility: internal only; customers see their own answer on the survey they just filled, nothing else. Events: `csat_response.submitted` (no webhook in the catalog; notifies the team lead through `system_notice` if score <= `csat.alert_below` setting, default 2). Permissions: `csat.read` (condition `own_only` limits agents to their own surveys), `csat.respond` (customer type, condition `same_customer`; the token endpoint is unauthenticated and does not use it). Public endpoint `POST /v1/csat/{token}` is unauthenticated: resolves workspace via `resolve_csat_token()` (7.6), validates `expires_at` and state, writes inside a tenant transaction, rate limited per token and IP. Retention: 2 years, then rolled up into per-month aggregates in a rollup-style job (aggregates retained 5 years).

## 6. Tables: email channel and intake

### 6.1 `email_domains`
Custom sender domain verification (SPF/DKIM/DMARC).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `domain` | citext | no | | e.g. `support.acme.com` |
| `integration_id` | uuid | yes | | composite FK `integrations(workspace_id,id)` (06) with `type='email_sender'` (outbound provider whose identity is verified); null = instance default provider |
| `status` | text | no | `'pending'` | `pending`, `verified`, `failed`, `disabled` |
| `spf_status` / `dkim_status` / `dmarc_status` | text | no | `'unknown'` | `unknown`, `pass`, `fail`, `missing` |
| `dns_records` | jsonb | no | | records the admin must create: `{"schema_version":1,"records":[{"type":"CNAME","name":"sel1._domainkey.support.acme.com","value":"...","purpose":"dkim","status":"pass"}]}` |
| `last_checked_at` | timestamptz | yes | | |
| `verified_at` | timestamptz | yes | | |
| `next_check_at` | timestamptz | yes | | next DNS re-check instant, read by `tick-integrations` (15 min while `pending`, daily while `verified`; null for `failed`/`disabled`) (F16-R1) |

Constraints: `unique (domain)` globally (instance wide, two workspaces cannot claim one domain); statuses checks. Indexes: `(workspace_id)`; unique; `(next_check_at) where status in ('pending','verified')` (scheduler, F16-R1; the one cross-tenant index, read by the scheduler role only). Verification job `email.domain.verify` re-checks every 15 min while pending (max 72 h) then daily while verified (drops to `failed` and notifies on regression). Events: `email_domain.created`, `email_domain.removed` (addenda), `email_domain.verification_changed` (catalog; covers verified, failed and regression; tick `tick-integrations` drives the DNS checks). Permission: `email.domain.verify`. Plan: entitlement `email_channel`; limit `email.custom_domains.max` (0 on Pro, proposal: Plus 5).

### 6.2 `intake_sources`
Purpose: where tickets come from and what a new ticket looks like; email kind is complemented by `email_addresses`.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `kind` | text | no | | `email`, `form`, `slack`, `api` |
| `name` | text | no | | |
| `team_id` | uuid | no | | FK `teams`; where tickets land |
| `issue_type_id` | uuid | yes | | FK `issue_types`; null = team default type for service desk |
| `integration_id` | uuid | yes | | composite FK `integrations(workspace_id,id)` (06), required for `kind='slack'` (type `slack`); null for others (06 request accepted) |
| `template_id` | uuid | yes | | FK `issue_templates` (02) applied on creation |
| `default_priority` | smallint | yes | | 0-4; null = template/team default |
| `default_assignee_id` | uuid | yes | | null = team triage rules decide |
| `initial_status_id` | uuid | yes | | null = team default (Triage when triage is on) |
| `default_visibility` | text | no | `'customer_shared'` | tickets from this source: `customer_shared` or `internal` |
| `is_enabled` | boolean | no | true | |
| `config` | jsonb | no | `'{}'` | kind-specific, schema 6.2.1 |
| `last_received_at` | timestamptz | yes | | health display |
| `archived_at` | timestamptz | yes | | |

Constraints: `kind` check (`email`, `form`, `slack`, `api`: the values of `issues.channel` fixed by R5; Teams intake is D-sd-15); `check ((kind='slack') = (integration_id is not null))`; `check (kind <> 'email' or config = '{}')` (email config lives in `email_addresses`). Indexes: `(workspace_id, team_id) where archived_at is null`; `(workspace_id, kind)`. Events: `intake_source.created`, `intake_source.updated` (enable/disable), `intake_source.deleted` (archive). Permissions: `intake.manage` (addenda) and `team.settings.servicedesk.edit` for the team scope. Plan: `service_desk`. Created issues carry `issues.intake_source_id` and `issues.channel` (= kind; R5).

#### 6.2.1 `config` by kind (schema version 1)
```json
// kind = form (authenticated customer form; anonymous forms are not requested, R1.5)
{ "schema_version": 1, "title": {"en":"Contact support"}, "fields": ["title","description","priority","attachments"],
  "custom_fields": ["environment"], "allowed_origins": ["https://app.acme.com"], "success_message": {"en":"Thanks, we got it"} }
// kind = slack
{ "schema_version": 1, "channel_ids": ["C024BE91L"], "trigger": "reaction", "reaction": "ticket",
  "reply_in_thread": true, "post_external_comments_only": true }
// kind = api
{ "schema_version": 1, "allowed_api_key_ids": [], "allow_customer_assertion": true }
```
`api` source: callers pass `intake_source_id` + `customer`/`requester` fields; `allow_customer_assertion` lets trusted keys set `customer_id` (requires `issue.create.on_behalf`, addenda).

### 6.3 `email_addresses`
Support addresses and inbound transport.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `intake_source_id` | uuid | no | | FK `intake_sources` (kind email), `unique` (1:1); team/type/template mapping lives there |
| `address` | citext | no | | `support@acme.com` |
| `display_name` | text | yes | | outbound From name; supports `{{agent.first_name}} from {{workspace.name}}` |
| `domain_id` | uuid | yes | | FK `email_domains`; null only for the instance default sender domain |
| `inbound_mode` | text | no | | `ses`, `imap`, `forward` (forwarding alias handled by SES rule or provider webhook) |
| `inbound_integration_id` | uuid | yes | | composite FK `integrations` with `type='email_inbound'`; IMAP credentials/SES config references (encrypted in `integrations.config_enc`, never here); null for instance-level SES |
| `inbound_state` | text | no | `'unverified'` | `unverified`, `ok`, `error`, `disabled` |
| `inbound_last_polled_at` | timestamptz | yes | | IMAP |
| `inbound_cursor` | text | yes | | IMAP UID validity + last UID (`"4112:9087"`) |
| `inbound_last_error` | text | yes | | |
| `outbound_integration_id` | uuid | yes | | composite FK `integrations` with `type='email_sender'`; null = domain's or instance default provider |
| `reply_to_mode` | text | no | `'same'` | `same` (reply-to = address) or `token` (plus-address `support+t-<ticketid>.<hmac>@`, D-sd-10 off by default) |
| `sender_policy` | text | no | `'anyone'` | `anyone`, `known_domains`, `known_contacts`; others get `unknown_sender_action` |
| `unknown_sender_action` | text | no | `'quarantine'` | `quarantine` (stored `email_messages.status='quarantined'`, shown in a review list), `reject_silent`, `create_ticket` (only meaningful for `known_*` policies) |
| `send_ack` | boolean | no | true | auto acknowledgement on new ticket (subject to loop rules) |
| `ack_template_key` | text | no | `'ticket_received'` | branding template key |
| `signature_json` / `signature_text` | jsonb / text | yes | | appended to outbound agent replies |
| `max_attachment_bytes` | int | no | 10485760 | capped by workspace/instance limits (R9.3) |
| `is_enabled` | boolean | no | true | |

Constraints: **global** `unique (address)` (instance wide: inbound routing maps an address to one workspace); `address` lowercase check; check `inbound_mode <> 'imap' or inbound_integration_id is not null`; `reply_to_mode`, `sender_policy`, `unknown_sender_action` checks.
Indexes: unique address (inbound lookup, section 7.6 function); `(workspace_id, is_enabled)`; `(inbound_mode, inbound_last_polled_at) where inbound_mode='imap' and is_enabled` (poller picks the most overdue); FK indexes.
Events: `email_address.created`, `email_address.updated` (also state changes verified/errored/disabled, in `changed[]`), `email_address.deleted`. Permissions: `email.address.manage`; connecting the provider credentials is `integration.email.manage` (06). Plan: entitlement `email_channel`; limit `email.addresses.max` (Pro 1, Plus 10, Enterprise unlimited, proposal).

### 6.4 `email_messages`
One row per inbound or outbound message. High-volume (≈ 3 per ticket); **not** partitioned in v1 (headers only, bodies stripped, raw in S3). If a workspace exceeds ~20M rows add partitioning by `created_at` (DECISIONS: none needed under the sizing assumptions: 1M issues x 3 = 3M rows).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `direction` | text | no | | `in`, `out` |
| `purpose` | text | no | `'ticket'` | `ticket` (conversation mail), `ack` (auto acknowledgement), `notification` (06 notification email), `csat`, `system` |
| `template_key` | text | yes | | branding email template key (03) for generated mail |
| `notification_id` | uuid | yes | | 06 `notifications.id`, **no FK** (partitioned table); set for `purpose='notification'` |
| `status` | text | no | | in: `received`, `processed`, `matched`, `ticket_created`, `quarantined`, `dropped_loop`, `dropped_auto_reply`, `dropped_suppressed`, `dropped_spam`, `dropped_rate_limited`, `dropped_too_large`, `failed`; out: `queued`, `sending`, `sent`, `delivered`, `deferred`, `bounced`, `complained`, `suppressed`, `failed` |
| `status_detail` | text | yes | | human reason |
| `email_address_id` | uuid | yes | | FK `email_addresses`; the support address involved (null for instance-level notification mail) |
| `issue_id` | uuid | yes | | FK `issues`; null while unmatched/quarantined |
| `comment_id` | uuid | yes | | FK `comments`; the comment this message became (in) or was generated from (out) |
| `match_method` | text | yes | | `in_reply_to`, `references`, `subject_token`, `reply_token`, `new_ticket`, `manual` |
| `message_id_header` | text | no | | normalised `Message-ID` without angle brackets, max 998; outbound generated `<uuid@sender-domain>` |
| `in_reply_to` | text | yes | | normalised |
| `references_ids` | text[] | no | `'{}'` | normalised, last 20 kept |
| `thread_key` | text | yes | | root Message-ID of the thread (first of References, or own id) |
| `from_address` | citext | no | | |
| `from_name` | text | yes | | |
| `to_addrs` / `cc_addrs` / `bcc_addrs` | jsonb | no | `'[]'` | `[{"address":"a@b.c","name":"A"}]` (bcc only outbound) |
| `reply_to_address` | citext | yes | | |
| `subject` | text | yes | | |
| `body_text` | text | yes | | stripped new content (quoted history and signature removed) as used for the comment; full content in raw |
| `body_has_html` | boolean | no | false | |
| `raw_s3_key` | text | yes | | `email/{workspace_id}/{yyyy}/{mm}/{id}.eml`, KMS encrypted; null when raw not retained (outbound may store the rendered MIME) |
| `raw_size_bytes` | int | yes | | |
| `raw_sha256` | bytea | yes | | integrity and dedupe |
| `is_auto_submitted` | boolean | no | false | `Auto-Submitted != no`, `Precedence: bulk/junk/list`, `X-Autoreply`, `X-Auto-Response-Suppress`, or empty `Return-Path: <>` |
| `auto_reason` | text | yes | | which header triggered |
| `spam_score` | real | yes | | provider verdict/score |
| `provider` | text | yes | | `ses`, `smtp`, `sendgrid`, `mailgun`, `imap` (outbound provider = the `email_sender` integration config) |
| `provider_message_id` | text | yes | | provider's id (SES MessageId) for webhooks correlation |
| `attempts` | smallint | no | 0 | outbound |
| `next_attempt_at` | timestamptz | yes | | outbound retry (jobs queue handles execution; this is informational + manual retry) |
| `sent_at` | timestamptz | yes | | |
| `delivered_at` | timestamptz | yes | | |
| `received_at` | timestamptz | yes | | inbound arrival at our edge |
| `bounced_at` | timestamptz | yes | | |
| `bounce_type` | text | yes | | `hard` (permanent), `soft` (transient), `undetermined` |
| `bounce_diagnostic` | text | yes | | SMTP status/diagnostic code, truncated 1000 |
| `bounced_address` | citext | yes | | which recipient bounced |
| `complained_at` | timestamptz | yes | | |
| `created_by_type` / `created_by_id` | text / uuid | yes | | outbound author (`user`, `rule`, `system`) |
| `importance` | text | no | `'normal'` | `normal`, `not_important`, `keep` (P05.2, D-sd-11 answer). `not_important` rows are the only ones removed by the "delete not important" purge; `keep` rows are exempt from age purge and from that purge |
| `marked_by_id` | uuid | yes | | `users(id)`; who set `importance` to a non-default value (null while `normal`) |
| `marked_at` | timestamptz | yes | | when it was marked |

Constraints: `check (importance in ('normal','not_important','keep'))`, `check ((importance='normal') = (marked_at is null))`; `unique (workspace_id, direction, message_id_header)` (dedupe of redelivered inbound and idempotent outbound); direction/status checks (status must belong to the direction list: `check ((direction='in' and status in (...)) or (direction='out' and status in (...)))`); `check (direction='out' or received_at is not null)`.
Indexes:
- `(workspace_id, message_id_header)` served by the unique: thread matching step 1 (`In-Reply-To`/`References` lookup uses `message_id_header = ANY($ids)` over both directions).
- `(workspace_id, issue_id, created_at, id) where issue_id is not null` conversation view and "email thread" panel.
- `(workspace_id, thread_key)` thread fallback.
- `(workspace_id, from_address, received_at desc) where direction='in'` sender lookups, loop analysis.
- `(workspace_id, status, created_at desc) where status in ('quarantined','failed','bounced')` quarantine/failed review lists.
- `(provider, provider_message_id) where provider_message_id is not null` bounce/complaint webhook correlation (system endpoint resolves workspace via this index through the security-definer function, 7.6).
- `(next_attempt_at) where direction='out' and status in ('queued','deferred')` retry sweeper.
- `(comment_id)`, `(email_address_id)`.
- `(workspace_id, created_at, id) where importance='not_important'` purge preview (sum of `raw_size_bytes` and row count shown before the admin confirms "delete not important").

Importance and purge (P05.2): agents with `email.message.mark` set `importance` on a message (or in bulk from the quarantine or failed lists); the job `retention.purge_not_important` (owned by 06, permission `retention.cleanup`) first returns a **preview** (rows and bytes of S3 raw objects that would be freed), and on confirmation deletes only `not_important` raw objects and sets `raw_s3_key` null (the row and `body_text` stay as long as the issue lives; rows of quarantined mail follow the 30-day rule). Notification importance is 06's. Every change emits `email_message.importance_changed` (audit) and the purge emits `retention.cleanup_executed` (06).

Inbound pipeline (module `email`, edge `POST /v1/email/inbound` for SES, poller job for IMAP; both write the same function `ProcessInbound(raw)`):
1. Store raw in S3 (key above), compute `raw_sha256`; resolve workspace/address via `resolve_inbound_address()`; unknown recipient -> drop, no row.
2. Parse headers; insert `email_messages` (`status='received'`); unique violation on Message-ID -> duplicate, stop (idempotent).
3. **Loop protection** (section 6.7): auto-submitted/auto-reply, our own outbound Message-ID in `References` from an auto responder, sender equals one of our support addresses, per-sender rate limit, suppression -> status `dropped_*`, no ticket, no ack, still stored.
4. Sender policy (`sender_policy`/`unknown_sender_action`), spam verdict.
5. **Thread matching** in order: (a) `In-Reply-To` then each `References` id (newest first) against `email_messages.message_id_header` -> issue; (b) `[DQ-123]` token in subject matched by regex `\[([A-Z][A-Z0-9]{1,9}-\d+)\]` against issue keys (keys of renamed teams resolve through 01 `team_key_aliases` (R13), moved issues through 02 `external_refs`); (c) optional reply token. A match by (b) or (c) alone is accepted only if the sender is a participant of the ticket (reporter, contact of the ticket's customer, listed in `issue_email_participants`, or an internal user); otherwise it is treated as a new ticket referencing the old key in the description (prevents ticket hijack by guessing keys, D-sd-10). A closed/resolved ticket matched by a customer reply is reopened per team setting `service_desk.reopen_on_customer_reply` (default yes within `reopen_window_days` default 30, else a new ticket linked as "related").
6. Resolve customer/contact: contact by `lower(email)` -> contact; else `customer_domains` match -> create contact (and stub user, D-sd-2) when `create_contacts_from_email`; else no customer. 
7. Create ticket (intake source mapping, template, type, visibility) or comment (`visibility='external'`, author = contact's user, `source='email'`, `email_message_id`), files from attachments (6.5) after the scan hook, `issue_email_participants` updated (From as requester, To/Cc as cc excluding our addresses).
8. `status='ticket_created'` or `matched`; events; SLA recompute runs in the same transaction as the issue/comment creation.
Outbound: an external comment on an email-channel ticket (or any ticket whose requester prefers email, per notification prefs) enqueues job `email.send` through the `EmailSender` interface: From = the ticket's support address (or team default), Reply-To per `reply_to_mode`, `Message-ID` generated and stored **before** sending, `In-Reply-To`/`References` = latest message in thread, subject = `Re: <title> [DQ-123]`, recipients = requester + `issue_email_participants.role='cc'`, never anyone in `email_suppressions`, assignee name rendered per customer `assignee_display`. Internal comments never produce mail. Provider webhooks (SES SNS, SendGrid, Mailgun) update delivery/bounce/complaint, a hard bounce or complaint inserts into `email_suppressions`. Notification email from 06 (`purpose='notification'`) goes through the same sender and the same suppression check; usage counter `emails_sent` (06) is incremented per `sent`.
Retention: DB rows follow the issue; **raw S3 objects: lifecycle 180 days by default** (setting `retention.email_raw_days`, workspace configurable 30 days to forever through retention policies in 06; D-sd-11 answered 180; rows with `importance='keep'` are exempt from the age purge); on expiry `raw_s3_key` is set null by the retention job and body_text remains. Quarantined messages are purged after 30 days unless released.
Events (catalog 3.15): `email_message.received`, `email_message.matched` (`match_by` includes `new_ticket`, so there is no separate ticket-created event), `email_message.rejected` (reasons `auto_reply`, `loop`, `rate_limited`, `spam`, `suppressed`, `too_large`; maps the `dropped_*` statuses), `email_message.queued`, `email_message.sent`, `email_message.bounced`, `email_message.complained`, `email_message.failed`; registered in the addenda: `email_message.quarantined`, `email_message.released`, `email_message.delivered`, `email_message.importance_changed`. Idempotency `X` (Message-ID). Visibility internal (email metadata is staff only). Webhook: none.
Permissions: `email.message.read` (staff on the issue's team; raw download needs `email.raw.read`), `email.quarantine.manage`, `email.message.mark` (all four in the addenda), `retention.cleanup` (06, runs the purge), sending a reply is `comment.create.external`. Plan: entitlement `email_channel`.

### 6.5 `email_message_attachments`
Join between a message and `files`/`attachments` (02).

| Column | Type | Null | Notes |
|---|---|---|---|
| `email_message_id` | uuid | no | FK ON DELETE CASCADE |
| `file_id` | uuid | no | FK `files` (stored in S3, scan hook status in `files.status`) |
| `attachment_id` | uuid | yes | FK `attachments` once attached to the issue/comment |
| `content_id` | text | yes | inline image `cid:` |
| `disposition` | text | no | `attachment` or `inline` |
| `original_filename` | text | yes | |
| `skipped_reason` | text | yes | `too_large`, `blocked_type`, `scan_failed`, `limit_count` (file not stored, placeholder note added to the comment) |

PK `(email_message_id, file_id)` with nullable `file_id`? Use `id uuid` PK instead (rows with `skipped_reason` have no file): `file_id` nullable, check `(file_id is null) = (skipped_reason is not null)`. Indexes: `(email_message_id)`, `(file_id)`. Limits: size per `email_addresses.max_attachment_bytes`, max 20 files per message, blocked extensions list (`.exe .scr .bat ...`) instance config. Events: part of `email.matched`. Retention: with message.

### 6.6 `issue_email_participants`
Who receives outbound replies for a ticket (requester + CC list), independent of subscribers.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `issue_id` | uuid | no | | FK |
| `email` | citext | no | | |
| `name` | text | yes | | |
| `role` | text | no | | `requester`, `cc` |
| `contact_id` | uuid | yes | | FK `customer_contacts` |
| `user_id` | uuid | yes | | |
| `added_from_message_id` | uuid | yes | | FK `email_messages` |
| `is_muted` | boolean | no | false | unsubscribed from replies |
| `removed_at` | timestamptz | yes | | agent removed |

Constraints: `unique (issue_id, email) where removed_at is null`. Indexes: `(issue_id) where removed_at is null`; `(workspace_id, lower(email))`. Events: `issue_participant.added`, `issue_participant.removed` (addenda). Permissions: `issue.update`, `comment.create.external`. Visibility: customers see only their own entry. Retention: with issue.

### 6.7 `email_suppressions` and `email_loop_state`
`email_suppressions` (**owned here, R16**; 06 provider hooks and the unsubscribe endpoint reference it; the bounce/complaint webhook handler of 06 calls `email.AddSuppression`):

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `address` | citext | no | | |
| `reason` | text | no | | `bounce_hard`, `bounce_soft_repeated` (3 soft bounces within 7 days), `complaint`, `manual`, `unsubscribe` (catalog payload enum is `bounce`, `complaint`, `manual`; amended in the addenda) |
| `integration_id` | uuid | yes | | composite FK `integrations` (`email_sender`) that reported the bounce; 06 integration hooks write through this table (R16) |
| `source_message_id` | uuid | yes | | FK `email_messages` |
| `expires_at` | timestamptz | yes | | soft bounce suppression expires after 7 days; hard/complaint never |
| `created_by_id` | uuid | yes | | null = system |
| `released_at` | timestamptz | yes | | removed from list (kept for audit) |

Constraints: `unique (workspace_id, address) where released_at is null`. Indexes: that unique (outbound check `address = ANY($recipients)`); `(expires_at) where expires_at is not null and released_at is null`. Events: `email_suppression.added`, `email_suppression.removed` (release). Permissions: `email.suppression.manage` (release; audit `log`). Scope: per workspace (a complaint in workspace A never blocks B; instance-wide provider suppression is the provider's own list).

`email_loop_state` (no-std, `UNLOGGED`, operational counters; loss is harmless):

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `workspace_id` | uuid | no | | |
| `sender_address` | citext | no | | |
| `window_started_at` | timestamptz | no | `now()` | fixed 1 h window |
| `inbound_count` | int | no | 0 | |
| `blocked_until` | timestamptz | yes | | set when `inbound_count > 20` (default `service_desk.email.max_per_sender_per_hour`) |
| `last_ack_at` | timestamptz | yes | | acknowledgement/auto-reply throttle: at most one ack per sender per 10 min, never to auto-submitted senders |
| `auto_reply_count_24h` | smallint | no | 0 | senders flagged as robots (>= 3 auto replies) get no further mail except the first ack |
| `updated_at` | timestamptz | no | `now()` | |

PK `(workspace_id, sender_address)`. Index: `(updated_at)` (cleanup job deletes rows idle > 24 h). Upsert per inbound message. Rules recap: (1) never send auto-mail (ack, CSAT, notifications) to an address that sent `Auto-Submitted`/bulk or whose `auto_reply_count_24h >= 3`; (2) all our automatic mail carries `Auto-Submitted: auto-generated`, `X-Auto-Response-Suppress: All`, `Precedence: bulk`; (3) a message whose `References` contains only our auto messages and `is_auto_submitted` is dropped; (4) dedupe by Message-ID (unique). RLS: standard.

### 6.8 `presence`
Decision: a **Postgres `UNLOGGED` table** behind the `Presence` interface (adapters: `pg_unlogged` default, `memory` single-process dev, `redis` optional). Reason: Lambda has no shared memory, a heartbeat of 10 s from 500 concurrent agents is ~50 writes/s, unlogged tables skip WAL and replication (data loss on crash is irrelevant, TTL is 30 s) (D-sd-6).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `workspace_id` | uuid | no | | |
| `issue_id` | uuid | no | | FK `issues` ON DELETE CASCADE |
| `user_id` | uuid | no | | `users(id)` |
| `state` | text | no | `'viewing'` | `viewing`, `composing` |
| `composing_visibility` | text | yes | | `external`, `internal` when composing (shows the warning "Maria is writing a reply to the customer") |
| `client_id` | text | no | | tab id, so two tabs of the same user count as one entry (PK has user only; last write wins) |
| `heartbeat_at` | timestamptz | no | `now()` | |
| `expires_at` | timestamptz | no | `now() + interval '30 seconds'` | |

PK `(workspace_id, issue_id, user_id)`; no `id`, no `created_at/updated_at`. API: `POST /v1/presence {issue_id, state, composing_visibility}` upsert (`ON CONFLICT (workspace_id, issue_id, user_id) DO UPDATE SET state=.., heartbeat_at=now(), expires_at=now()+interval '30 seconds'`); clients heartbeat every 10 s while the ticket is open and visible; the response of the POST carries `others[]` (rows with `expires_at > now()` excluding the caller, joined with `users` for name and avatar in one query, F17 R7) so clients need no second call, the 10 s heartbeat doubles as the poll; `GET /v1/issues/{id}/presence` returns rows with `expires_at > now()` excluding self; ticket lists may batch via `GET /v1/presence?issue_ids=` (max 50). Collision warning also checks `comments.created_at > now() - N seconds` by another agent (N = `service_desk.collision_window_s`, default 120).
Indexes: PK (reads by issue); `(expires_at)` for the cleanup job `presence.sweep` (every 60 s deletes `expires_at < now() - interval '1 minute'`, plus opportunistic delete in the upsert path). Customer members never read or write presence rows (their API calls are rejected `forbidden`; internal-only data).
Events: none (high frequency, ephemeral; events.md 1.8 ephemeral channels); no outbox; SSE `presence` invalidation is optional and coalesced to 2 s. Permission: `servicedesk.presence` plus `issue.read` and internal member type. Retention: 30 s TTL plus sweep; crash recovery truncates the table on start (UNLOGGED tables are empty after a crash anyway). Plan: entitlement `service_desk`.

### 6.9 `email_templates`
Purpose: per event, language and optional team override of the customer-facing emails (replaces 03's `branding.email_templates.templates` blob; D-F16-1). Instance defaults live in code (never rows): event keys `ticket_received`, `ticket_reply`, `ticket_status`, `ticket_resolved`, `ticket_merged`, `csat_request`, `sla_warning_customer`, `ticket_quarantine_reject`. Adopted from F16 section 3.2.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `team_id` | uuid | yes | | null = workspace level; composite FK `(workspace_id, team_id) -> teams(workspace_id, id)` |
| `event_key` | text | no | | one of the keys above; checked in service (registry is code-side) |
| `language_code` | text | no | | FK `languages(code)` (03) |
| `subject` | text | no | | `char_length between 1 and 300` |
| `body_json` | jsonb | no | | ADR-007 rich text with `smart_value` nodes |
| `body_html` | text | no | | sanitised, derived on save |
| `body_text` | text | no | | derived on save |
| `is_enabled` | boolean | no | true | |
| `version` | int | no | 1 | optimistic concurrency |

Constraints: `unique nulls not distinct (workspace_id, team_id, event_key, language_code)`. Indexes: the unique. Resolution order: team row for the language, workspace row for the language, team row in the default language, workspace row in the default language, instance default in the recipient language, instance default `en`.
Events: `email_template.created` (first override), `email_template.updated`, `email_template.reset` (override deleted) (addendum F16). Permission: `email.template.manage`. Retention: none. Plan: entitlement `email_channel`.

### 6.10 `queue_rr_state`
Purpose: round-robin cursor for optional queue auto-assign (`service_desk.queue.auto_assign = round_robin`; D-F16-3). `no-std` (no `id`, no `created_at`): PK `(workspace_id, team_id)`.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `team_id` | uuid | no | | composite FK `(workspace_id, team_id) -> teams(workspace_id, id)` |
| `last_user_id` | uuid | yes | | last agent assigned; `users(id)` |
| `updated_at` | timestamptz | no | `now()` | |

The assign consumer updates the row under `SELECT .. FOR UPDATE` in the assignment transaction, so concurrent tickets never pick the same agent. Standard RLS. Events: none of its own (the assignment emits `queue.round_robin_assigned`, addendum F16). Retention: with the team.

## 7. Customer visibility, internal/external rules, SQL strategy

### 7.1 Inputs resolved per request (once, cached per request)
For an actor with `member_type='customer'` the authz layer produces a `CustomerScope`:
- `uid` (user id), `cust` (= `workspace_members.customer_id`, may be null for a customer-type member without organisation, e.g. an email stub on a free-mail domain),
- `mode`: `customers.visibility_mode` of `cust`, else the workspace value of setting `customers.visibility_mode` (03; its team-scope override is not used for list predicates, D-sd-17), else `org`; **forced to `own` when `cust` is null**,
- `hide_ids`: `customers.hide_label_id` else the workspace value of setting `customers.hide_label_id`; expanded to the label plus its child labels (resolved from `labels.parent_label_id`), empty array when unset,
- `filter_sql`: compiled `customers.visibility_filter` (cache key `(customer_id, visibility_filter_version)`), or `TRUE`,
- `extra`: any `visibility_policies` (P2) are out of scope.
The branch of the predicate (`org` or `own`, with or without hide label/filter) is chosen **in Go at compile time** so PostgreSQL sees a simple predicate and picks indexes (no `CASE` or `OR :param IS NULL` patterns).

### 7.2 The issue visibility predicate (`VisibleIssues`), org mode
> **Spike patch (Nov 19), S8 (shape only; semantics unchanged):** the single `OR EXISTS` predicate cannot use the customer indexes (measured p95 org 116 ms, own 1,147 ms, guest 437 ms at 1M issues, c=1). `VisibleIssues` is compiled as the **two-branch UNION** below (p95 9.3 / 12.7 / 5.8 ms). 01 4.4 (L2) owns the generic composition and carries the identical text; keep the two in sync. Every subquery carries `workspace_id = $1` as a constant.
```sql
-- alias i = issues. $1=workspace_id $2=uid $3=cust (viewer's workspace_members.customer_id; compared with issues.customer_id) $4=hide_ids uuid[] (hide-label NOT EXISTS omitted when empty)
SELECT u.* FROM (
  (SELECT <cols> FROM issues i                                  -- branch 1: mode (org here; own mode: i.reporter_id = $2)
    WHERE i.workspace_id = $1 AND i.deleted_at IS NULL AND i.archived_at IS NULL
      AND i.visibility = 'customer_shared'
      AND i.customer_id = $3                                     -- org mode
      AND ( <filter_sql> )                                       -- per-customer filter AST compiled, or omitted; applies to this branch only
      AND NOT EXISTS (SELECT 1 FROM issue_labels il WHERE il.workspace_id = $1 AND il.issue_id = i.id AND il.label_id = ANY($4))   -- hide label, always wins
      AND <L1b> AND <keyset on i>
    ORDER BY i.updated_at DESC, i.id DESC LIMIT 50)
  UNION
  (SELECT <cols> FROM issue_shares s JOIN issues i ON i.workspace_id = s.workspace_id AND i.id = s.issue_id   -- branch 2: explicit share (user or organisation grantee); bypasses mode, filter and visibility='internal', never the hide label (S7)
    WHERE s.workspace_id = $1 AND (s.user_id = $2 OR s.customer_id = $3) AND s.revoked_at IS NULL   -- $3 null for guests/unmapped stubs: second arm never matches
      AND (s.expires_at IS NULL OR s.expires_at > now())
      AND i.deleted_at IS NULL AND i.archived_at IS NULL
      AND NOT EXISTS (<hide label as above>) AND <L1b> AND <keyset on i>
    ORDER BY i.updated_at DESC, i.id DESC LIMIT 50)
) u ORDER BY u.updated_at DESC, u.id DESC LIMIT 50
```
`<cols>` includes `i.updated_at` and `i.id`. Single GET adds `AND i.id = $n` to both branches; counts use `count(DISTINCT i.id)` over the union (not yet measured); search appends the same branches before ranking.
`own` mode replaces the org line with `i.reporter_id = $2` in branch 1 (only `reporter_id`, as in 01 4.4 and 02 6.2). 01's `guest` branch (shares only) uses the same `EXISTS`; the customer-type branch above is the 01 L2 layer with its composition order, and 01 4.4 stays the owner of the generic composition. `issues.customer_id` is the only org link on an issue (S6; the reporter's own org is their membership's `customer_id`). 01's `issue_shares` has both `user_id` and `customer_id` (organisation grantee), and the predicate reads both. The filter, mode and hide label are ANDed as decided in R8.3. Precedence (S7, D-sd-4, same wording in 02 6.2): the hide label wins over everything, including shares and the customer's own tickets; an explicit share (a deliberate, audited act needing `issue.share.guest` / `issue.share.customer`) wins over mode, filter and `visibility='internal'`; with no share, `customer_shared` AND mode AND filter decide.
Everything built on issues uses the same fragment: **sub-issues, relations, linked issues, parents, search hits, suggestions, duplicate hints, mentions pickers, notifications counts, dashboards counts, exports**. `GET /v1/issues/{id}` appends `AND i.id = $n` and answers `404 not_found` when no row (never `403`, so existence does not leak). `total_count`, group counts, facets, "mine" counts and `include=` relations use the same predicate in their own queries; the compiler refuses to build a query for a customer actor that does not include `VisibleIssues` (unit test + `EXPLAIN` guard in CI).
The customer's own filter in the UI (their list filters) is parsed with a **restricted field whitelist** (only `customer_visible` fields) and ANDed after the predicate.

### 7.3 Supporting indexes (requests R-3 to domain 02)
- `ix_issues_cust_org (workspace_id, customer_id, updated_at desc, id desc) WHERE deleted_at IS NULL AND visibility = 'customer_shared'` (02 3.6.1 item 26): org-mode "My organisation's tickets" keyset list.
- `ix_issues_cust_own (workspace_id, reporter_id, updated_at desc, id desc) WHERE deleted_at IS NULL AND visibility = 'customer_shared'` (02 3.6.1 item 22): own-mode list ("My tickets").
- `issue_labels (label_id, issue_id)` : hide-label anti-join from the label side (the PK `(issue_id, label_id)` already serves the NOT EXISTS probe).
- `issue_shares` indexes are owned by 01 (3.11): `(workspace_id, user_id, issue_id)` and `(workspace_id, customer_id, issue_id)`, both partial on `revoked_at IS NULL`, serve the EXISTS probe.
*Spike patch (Nov 19): measured on 1M issues, 2 vCPU: the UNION branches use `ix_issues_cust_org`/`ix_issues_cust_own` and `issue_shares`, p95 5.8-12.7 ms at c=1 and 50-57 ms at c=8 (S8 H3); `own` mode at c=32 saturates (180 ms), not a latency figure.* Expected cost: the NOT EXISTS probe is a PK index lookup per candidate row; at 10k users and a customer with 50k tickets a first page (50) costs 50-200 probes. Lists for customers always carry `LIMIT` (keyset). **Would not hold:** a customer filter AST that needs a join to large custom-field tables with no index; mitigated by the whitelist, depth/leaf caps (20), and a compile-time cost warning shown to the admin on save with an EXPLAIN-based row estimate (> 100k estimated rows scanned shows "slow filter" and refuses saving beyond 1M).

### 7.4 Related objects (derive from the issue predicate)
| Object | Customer sees it when |
|---|---|
| comment | `c.visibility = 'external' AND c.deleted_at IS NULL` and parent issue passes `VisibleIssues`; internal comments are excluded **in SQL**, replies to an internal thread root are excluded as well; the author name is rendered according to assignee display (internal staff shown as team name or "Support" unless `names`); `@mention` of internal-only users in an external comment is flagged in the composer |
| comment edit/visibility change | external comment cannot become internal after `customer_seen_at` (02 column) is set; changing visibility after that requires audit entry (ADR-008) and emits `comment.visibility_changed`; customers can edit only their own comments within setting `comments.allow_edit_window_minutes` (03) |
| worklog | `w.is_customer_visible` (02 column) AND team setting `estimates.customer_visible_worklogs` is on; aggregates (`time_spent_s`) are hidden unless that setting is on |
| attachment | `a.visibility = 'customer'` (default for customer-uploaded and email attachments, `internal` for staff uploads unless chosen), and its comment (if any) is external |
| issue fields | field is returned only if its `field_configs.customer_visible` (03) is true for (type, team); custom fields default hidden; priority, status, title, description, type, created/updated, resolution notes visible only if configured (blueprint default, aligned with 03 P03.2 and settings `customers.show_priority|issue_type`: **status, title, description, external comments, priority, issue type**, plus resolution, attachments, requester, customer, created/updated; **labels, components and SLA due are off by default**, each an admin toggle `customers.show_labels|components|sla_due` per workspace and team); `customer_editable` per field decides PATCH; the server returns an already filtered object and rejects PATCH of hidden fields with `403 forbidden` |
| status | via `status_visibility` (03) the customer sees `statuses.customer_label` (03, R24) if provided, otherwise status name; hidden statuses are shown as the nearest visible predecessor category label |
| assignee / role fields | per `assignee_display` (customer, else team/workspace setting `service_desk.show_assignee_to_customers`; default for the customer-visible assignee is `team`, the team name, P05.5): `names` (name and avatar), `team` (team name), `hidden` (nothing). Applies in issue object, comments' authors, events, notification emails and the CSAT request. Role fields (Developer, Lead...) are never shown to customers |
| history (`issue_events`) | whitelist of event types (events.md section 7 profiles): `issue.created`, `issue.status_changed`, `comment.created` (external only), `issue.reopened`, `attachment.created` (customer visible only), field changes only for `customer_visible` fields; actor rendered per assignee display; rule/loop/import actor badges hidden |
| SLA | never by default: customer-visible SLA due time is **off** (setting `customers.show_sla_due`, workspace and team scope, default false, P05.1, D-sd-14 answer); when an admin turns it on, only the `due_at` of the running resolution and first-response timers is returned (no pause reasons, escalations, overrides or internal targets) through projection profile `P-SLA` (to register in events.md section 7) |
| relations, git links, sub-issues | only linked issues passing `VisibleIssues`; git links, versions are not returned; labels and components only when the admin toggles `customers.show_labels` / `customers.show_components` are on (default off; labels additionally limited to those marked `customer_visible`) |
| security-level (restricted) issues | never, unless the customer's user is a dynamic member `customer_admins_of_issue_customer` of the issue's level (section 7.7) |
| access requests | customers and guests cannot file or see them (`access.request.create` is internal only, D-perm-12) |
| customer notes, requests, health, contract | never |
| email messages | never (only the resulting external comment is visible); a customer sees their own sent mail through the comment |
| canned responses, macros, presence, internal queue views | never |
| CSAT | only the survey being answered (by token or in-ticket) |
| notifications | only types `ticket_reply`, `ticket_status`, `ticket_survey` (events.md 7 R10) for issues passing the predicate; internal comment events are never delivered |
| search | customer search queries run with `VisibleIssues` and only index columns they may read (title, description text of customer-visible issues, external comment text) |
| webhooks/exports | not available to customers; staff webhooks exclude internal data unless `include_internal` (12 section 9) |

Rule of thumb implemented in code (`authz.Fields(actor, type)` returns the whitelist): **deny by default for customer and guest member types; allow by explicit configuration.** Internal member types see everything their role allows; internal data can never be granted to customer types (ADR-008 layer 1, enforced in code and by a `CHECK` trigger on `role_permissions` in domain 01).

### 7.5 What staff may do about visibility
`issue.visibility` is `customer_shared` for anything created by a customer or from a `customer_shared` intake source, `internal` for staff-created tickets unless the team default (`service_desk.default_visibility`) or the agent says otherwise; flipping it needs `issue.visibility.customer.set` and emits `issue.visibility_changed`; a hide label added to a customer-visible ticket immediately removes it from the customer's lists (predicate is evaluated on each query, no caches of visible ids). The hide label also hides tickets the customer created themselves (hide label wins, D-sd-4; e.g. security reports); no notification is sent to the customer.

### 7.6 Cross-tenant system access (RLS exceptions)
Inbound mail, CSAT links, email provider webhooks, and the SLA/CSAT/email schedulers must act before `app.workspace_id` is known. Pattern: the Postgres role `draqen_system` (defined by 06: `BYPASSRLS`, narrow grants; **no direct grants on this domain's tables** except the listed scans) and `SECURITY DEFINER` functions owned by a locked-down definer role with `search_path` pinned (same pattern as 04 `public_resolve_share` and 01 `auth.resolve_realm`):
| Function | Returns | Used by |
|---|---|---|
| `resolve_inbound_address(addr citext)` | `(workspace_id, email_address_id, intake_source_id)` or null | SES inbound / IMAP poller |
| `resolve_csat_token(token_hash bytea)` | `(workspace_id, survey_id)` | `POST /v1/csat/{token}` |
| `resolve_email_provider_message(provider text, pmid text)` | `(workspace_id, email_message_id)` | bounce/complaint webhooks |
| `claim_due_sla(limit int)` | rows of `issue_sla` (`workspace_id`, `id`) claimed `FOR UPDATE SKIP LOCKED` | scheduler tick |
| `claim_due_csat(limit int)` | `(workspace_id, survey_id)` | CSAT sender |
After resolution the worker opens a normal tenant transaction with `SET LOCAL app.workspace_id`. The functions return ids only, never row data.

### 7.7 Restricted (security-level) issues (S1, P05.6)
`issues.security_level_id` and the level predicate belong to 02 and 01 (central visibility function, layer after team privacy and before the customer layer). For this domain:
- The customer predicate of 7.2 is ANDed with the level predicate: a customer-type actor passes it only if the issue has no level, or the actor matches the level through the dynamic member `customer_admins_of_issue_customer` (customer admins of `issues.customer_id`). Other customer members, `own`-mode reporters and share grantees never see a restricted issue, even when they reported it or hold a share (a share cannot widen a level).
- Staff queue views (9.1), the SLA queue, "Breaching soon", customer detail ticket lists and `customer_request_issues` links apply the same level predicate (no post-filtering). Linking a request to an issue the agent cannot see is refused with 404.
- **Counts and reports**: demand rollups (`demand_*`), customer counters, SLA reports and CSAT views are computed on all issues for storage but returned through 04's dashboard contract as `{visible, hidden_count}` (setting `security.show_hidden_counts`); no titles or breakdowns of restricted rows. Timers keep running on restricted issues (escalations notify only people who may see the level; non-members are removed from escalation targets for that issue and the event is audited).
- Email: inbound mail matched to a restricted issue by a non-member sender is treated as a new ticket (no thread leak); outbound mail and notifications go only to level members; `email_message.*` events for restricted issues are internal and suppressed for webhooks unless opted in.
- Customer-facing events and CSAT surveys for restricted issues are sent only to dynamic-member customer admins.

## 8. Invariants and business rules

Enforced in DB:
- Tenant isolation: RLS + composite FKs everywhere; `email_addresses.address`, `email_domains.domain`, `csat_surveys.token_hash` are the only global uniques.
- Enum/value lists, ranges (`priority 0..4`, score 1..5, minutes 0..1440), non-overlapping `calendar_hours`, one default policy/calendar/tier per scope, one open `issue_sla` pause per timer, one running survey per issue, one primary contact per customer, one `merged` merge per source.
- Pause-rule shape (`scope`/`policy_version_id`/`kind`/`status_id` checks); `reason` length on overrides; `sla_state` values from R5.
- State-shape checks on `issue_sla` (`paused` has `paused_since`, `next_check_at` only when running).
- Immutability: `sla_policy_versions` and children (`sla_pause_rules` only for `scope='policy_version'`), `sla_overrides`, `email_messages` core columns (trigger rejects updates to header/raw columns; status/delivery columns updatable), `csat_responses` (no update).
- Cascade: `calendar_hours`, `holidays`, `canned_response_translations`, `email_message_attachments` on parent delete; `issue_sla` and children on issue delete.

Enforced in service:
- Policy/calendar/target resolution (4.9), clock algorithm, pause evaluation, escalation firing, rebase.
- Customer visibility predicate and field projection (section 7), authz scope `customer`, `member_type` permission ceiling.
- Weights sum, health computation, demand rollups (also reconciled by nightly job), customer counters.
- Merge algorithm and undo conflicts, domain auto-join approvals, free-mail domain blocklist.
- Macro validation and atomic execution, canned response merge fields allow-list, shortcut resolution order.
- Email pipeline, loop protection, sender policy, subject-token participant check, suppression and rate limits, attachment limits, scan hook.
- CSAT scheduling rules (interval, enablement inheritance, exclusions).
- Entitlement and limit checks (`entitlement_required` 402/403): keys `customers`, `service_desk`, `sla`, `email_channel`, `csat`, `canned`; limits `sla.policies.max`, `sla.calendars.max`, `email.addresses.max`, `email.custom_domains.max`.

Sizing check (1M issues, 10M events/workspace): `issue_sla` 2-3M rows with a tiny hot partial index (running timers with future `next_check_at`, typically < 10% of rows); `email_messages` ~3M rows; `customer_requests` low; all list queries keyset with indexes above. Queries that would not hold: unfiltered `count(*)` on `issue_sla` (use 04 `sla_stats_daily`), customer filter ASTs without index support (7.3), presence write storm above ~500 writes/s (switch adapter to Redis).

## 9. Example rows and seed data

Seeded by the **Support** blueprint (applied through `workspace_blueprint_applications`; 03 owns the mechanism and calls `sla.ApplyPreset` / `sla.SeedCalendars` here, this section owns the rows). **Software team** blueprint seeds nothing from this file except the default calendar (24x7) and `canned_response_categories` empty; **Blank** seeds only the default calendar. Service desk stays off for Software/Blank until the admin enables it on a team (plan permitting).

```yaml
calendars:
  - { key: 24x7,        name: "24x7",                is_24x7: true,  is_default: false, time_zone: UTC }
  - { key: business,    name: "Business hours",      is_24x7: false, is_default: true,  time_zone: "<workspace timezone>" }
calendar_hours:  # business: Mon-Fri 09:00-12:30 and 13:30-17:30
  weekdays 1-5: [{start_minute: 540, end_minute: 750}, {start_minute: 810, end_minute: 1050}]
customer_tiers:
  - { key: standard,   name: Standard,   is_default: true }
  - { key: premium,    name: Premium,    sla_policy: "Premium support" }
sla_policies:
  - name: "Standard support"  is_default: true
    versions[1]: { reopen_behavior: resume, skip_first_response_if_staff_created: true }
    targets (priority: first_response / resolution, business time):
      1 urgent:  1h / 4h
      2 high:    4h / 1 business day (8h of the calendar = 28800 s)
      3 medium:  8h / 3 business days
      4 low:     1 business day / 5 business days
      0 none:    8h / 5 business days
      type override "Incident" priority 1: 30 min / 2h  (calendar time)
    triage targets: 4 business hours for all priorities
    # pause rules are NOT in the policy version for the status case: workspace-scope rule (R3), shown by the workflow editor toggle
    pause_rules (policy version scope): []   # filter pauses only, none seeded
    escalation_steps (resolution and first_response):
      - { percent: 50, actions: notify assignee }
      - { percent: 75, webhook_event: high_risk, actions: notify assignee + team lead }
      - { percent: 100, actions: notify support channel route, set priority one level up if > urgent }
      - { after_breach: 14400, actions: reassign to team lead }
  - name: "Premium support" (targets halved, 24x7 calendar via tier)
sla_pause_rules:   # scope: workspace, source: blueprint (editor shows "Pauses SLA" on the status)
  - { scope: workspace, kind: status, status: "Waiting on customer", applies_to: resolution, reason_key: waiting_on_customer }
sla_applicability_rules:
  - { sort: a0, name: "Incidents",  filter: type.key = incident,        policy: "Standard support" }
canned_response_categories: [Greetings, Billing, Troubleshooting, Closing]
canned_responses:
  - { scope: workspace, shortcut: hello, title: "Greeting",  default_language: en,
      body: "Hi {{contact.first_name|there}}, thanks for contacting {{workspace.name}}. ..." }
  - { scope: workspace, shortcut: resolved, title: "Mark resolved", visibility: external }
macros:
  - { scope: workspace, name: "Reply & resolve",
      actions: [{type: reply, canned_response: resolved}, {type: set_status, status: Resolved}] }
  - { scope: workspace, name: "Waiting on customer",
      actions: [{type: reply, canned_response: need-info}, {type: set_status, status: "Waiting on customer"}] }
csat_survey_templates:
  - { name: "Default", scale_max: 5, question: {en: "How would you rate the support you received on {{issue.key}}?"}, deliver_email: true, deliver_in_ticket: true, expires_after_days: 14 }
settings (03): csat.enabled=false, csat.template_id=<Default>, csat.send_delay_s=3600,
  customers.visibility_mode=org, service_desk.show_assignee_to_customers=team, service_desk.collision_window_s=120
intake_sources + email_addresses: none (created by the admin when connecting an address)
saved_views (system, see 9.1)
customer_health_configs: is_enabled=false, default weights
```

### 9.1 System queue views (rows for `saved_views`, domain 04 owns the table)
Each is `is_system=true`, `system_key`, `entity_type='issue'`, `scope='team'` (instantiated per team with service desk on, route `/teams/:key/queue`; 04 `saved_views` spells entity types singular), filter in the common AST (`12` section 5); `sla_next_due_at` is the sortable field named `sla_due` in the API; relative durations are ISO-8601 from now.
```json
[
 {"system_key":"queue.unassigned","name":"Unassigned","filter":{"assignee":{"null":true},"status":{"type":{"nin":["completed","canceled"]}}},"order_by":[["sla_due","asc"],["id","asc"]]},
 {"system_key":"queue.mine","name":"Mine","filter":{"assignee":{"id":{"eq":"me"}},"status":{"type":{"nin":["completed","canceled"]}}},"order_by":[["sla_due","asc"],["id","asc"]]},
 {"system_key":"queue.breaching_soon","name":"Breaching soon","filter":{"status":{"type":{"nin":["completed","canceled"]}},"sla_state":{"in":["ok","at_risk"]},"sla_due":{"lte":"PT2H"}},"order_by":[["sla_due","asc"],["id","asc"]]},
 {"system_key":"queue.waiting_on_customer","name":"Waiting on customer","filter":{"sla_state":{"eq":"paused"},"status":{"type":{"nin":["completed","canceled"]}}},"order_by":[["last_customer_reply_at","asc"],["id","asc"]]},
 {"system_key":"queue.all","name":"All open","filter":{"status":{"type":{"nin":["completed","canceled"]}}},"order_by":[["sla_due","asc"],["id","asc"]]}
]
```
Columns (display): SLA countdown, status, priority, customer, assignee, last customer reply, channel. "Waiting on customer" is defined as "any timer paused by a pause rule"; teams without pause rules fall back to `last_agent_reply_at > last_customer_reply_at` (02 column names) (system view variant `queue.waiting_on_customer_replies`, same file, picked by the service when no pause rule exists).

### 9.2 Mapping of the 03 blueprint preset `default_support_policy`
03's blueprint JSON carries `{"preset":"default_support_policy","params":{"targets":{"urgent":{"first_response_s":3600,"resolution_s":14400},"high":{...},"medium":{...},"low":{...}},"escalations":[75,100],"calendar":"workspace_business_hours"}}`. `sla.ApplyPreset` maps it to: one `sla_policies` row `Standard support` (`is_default=true`), version 1 with `sla_targets` per priority (urgent=1, high=2, medium=3, low=4, none=0 copies medium), `time_mode='business'` unless `calendar` is `24x7`, `sla_escalation_steps` at the listed percents (action `notify assignee`, 75 carries `webhook_event='high_risk'`), and `calendar` key `workspace_business_hours` resolves to `calendars.is_default`. The workspace-scope pause rule for "Waiting on customer" is created by the workflow part of the blueprint (status flag `pauses_sla` in the blueprint JSON is converted by 03's applier into `sla.SetStatusPause`). 03's rule preset `sla.start_on_create` is not needed: SLA start is a service hook (catalog 4.3), not a rule (R11).

Indexes for these (owned and created by 02 on `issues`, verified against its list; 02 index 14 is `(team_id, sla_due_at, id)` and must be renamed to `sla_next_due_at` per R5): `(workspace_id, team_id, sla_next_due_at, id) WHERE deleted_at IS NULL AND sla_state IN ('ok','at_risk','breached')` (active SLA sort), `(workspace_id, team_id, last_customer_reply_at desc nulls last, id) WHERE deleted_at IS NULL`, plus the standard assignee partial index from 02.

## 10. Events and permission summary

Every name below is exactly one of `catalogs/events.md` / `catalogs/permissions.md`, or is registered in `catalogs/addenda/05-events.md` / `catalogs/addenda/05-permissions.md` (marked **A**). Old draft names are mapped in the addenda file (section "Name map").

Events emitted (internal visibility unless stated):
- Customers: `customer.created`, `customer.updated`, `customer.deleted`, `customer.merged`, `customer.merge_reverted`, `customer.merge_finalized` **A**, `customer.merge_failed` **A**, `customer.project_linked|unlinked`, `customer.tier_changed`, `customer.owner_changed`, `customer.health_changed`, `customer.contract_updated`, `customer.sla_binding_changed`, `customer.visibility_changed`, `customer.contact_added|updated|removed`, `customer.note_added|updated|deleted`, `customer_request.created|updated|deleted|linked|unlinked`, `customer_tier.created|updated|archived` **A**, `customer_health_config.updated` **A**, `customer_domain.added|removed|verified` **A**.
- SLA: `sla_policy.created|updated|archived|recalculation_requested`, `sla_applicability.updated` **A**, `sla_pause_rule.updated` **A**, `sla_calendar.created|updated|deleted`, `sla_calendar.assigned` **A**, `sla_holiday.added|removed`, `issue_sla.set|paused|resumed|due_changed|at_risk|escalation_triggered|breached|met|stopped|overridden` (never customer-visible).
- Tooling and CSAT: `canned_category.created|updated|deleted` **A**, `canned_response.created|updated|deleted|used`, `macro.created|updated|deleted|executed`, `csat_template.created|updated|archived` **A**, `csat_survey.scheduled|sent|expired|skipped` (`sent` customer-visible via `P-CSAT`), `csat_response.submitted` (own response via `P-CSAT`).
- Email and intake: `email_domain.created|removed` **A**, `email_domain.verification_changed`, `email_address.created|updated|deleted`, `intake_source.created|updated|deleted`, `email_message.received|matched|rejected|queued|sent|bounced|complained|failed`, `email_message.quarantined|released|delivered|importance_changed` **A**, `email_suppression.added|removed`, `issue_participant.added|removed` **A**.
- Templates and queue (F16 addendum): `email_template.created|updated|reset`, `queue.round_robin_assigned`.
- Not emitted: presence (ephemeral), share events (01), usage rollups.
Idempotency keys follow the catalog letters: customer events `V`/`N` (`C` ordering); `issue_sla.*` timer events `T` (`type:entity_id:due_epoch_s[:step]`, equivalent to `sla:{issue_sla_id}:{epoch}:{step|breach}` here), state events `V`; `email_message.*` `X` (`email:{workspace_id}:{direction}:{message_id_header}`); `csat_survey.*` `T`/`N`; merge events `N` (`customer_merge:{merge_id}:{state}`). Ordering per `issue_id` for `issue_sla.*` and `email_message.*` (outbox partition key = issue id). Consumers: webhooks (`IssueSLA`, `Customer`, `CustomerRequest`), notifications (`sla_warning`, `sla_breached`/`sla_breach`, `customer_reply`, `ticket_reply`, `ticket_status`, `ticket_survey`, `system_notice`), rules (SLA triggers `sla_warning`, `sla_breached`), analytics (04 `sla_stats_daily`), realtime (queue invalidation, `queue:<team>` channels).

Permission atoms used (catalog names; **A** = registered in `catalogs/addenda/05-permissions.md`):
`customer.read`, `customer.org.read`, `customer.create`, `customer.edit`, `customer.delete`, `customer.merge`, `customer.financial.read`, `customer.financial.edit`, `customer.contact.manage`, `customer.note.manage`, `customer.visibility.manage`, `customer.tier.manage`, `customer.health.manage`, `customer.domain.manage`, `customer.import`, `customer.org.member.manage` (01 area), `customer_request.read|create|edit|delete|link`, `servicedesk.read`, `servicedesk.queue.claim`, `servicedesk.queue.manage`, `servicedesk.presence`, `sla.read`, `sla.policy.manage`, `sla.calendar.manage`, `sla.escalation.manage`, `sla.override`, `sla.recalculate`, `sla.report.read`, `macro.read`, `macro.run`, `macro.manage`, `canned.read`, `canned.manage`, `csat.read`, `csat.manage`, `csat.respond`, `email.address.manage`, `email.domain.verify`, `email.suppression.manage`, `email.template.manage` (03/06 templates), `email.message.read` **A**, `email.raw.read` **A**, `email.quarantine.manage` **A**, `email.message.mark` **A**, `intake.manage` **A**, `issue.create.on_behalf` **A**; atoms of other domains used: `issue.read`, `issue.update`, `issue.create`, `issue.reopen`, `issue.merge`, `issue.share.guest`, `issue.visibility.customer.set`, `comment.create.external`, `comment.read.internal`, `team.settings.servicedesk.edit`, `workspace.regional.manage`, `workflow.publish`, `integration.email.manage`, `retention.cleanup` (06), `security.level.override` (01/02, applied by the central predicate, not by this file). Customer and guest member types never receive anything except atoms whose member types include them (`customer.org.read`, `customer.org.member.manage`, `csat.respond`, `issue.reopen`, `comment.*`, `issue.read`).

## 11. Requests to other domains

Requests R-1 to R-9 of the first draft are closed or replaced by rulings (see `Resolved requests`). Open requests after reconciliation:

| # | To | Table.column / change | Type | Reason |
|---|---|---|---|---|
| Q-1 | 01 identity-access | relax `workspace_members` CHECK `(member_type='customer') = (customer_id IS NOT NULL)` so a customer-type member **may** have `customer_id IS NULL` (email stub from a free-mail domain, `own` mode only); `customer_id IS NOT NULL` still implies `member_type='customer'` | check | stub requesters without organisation (D-sd-1, R9) |
| Q-2 | 01 | role `Customer user` default assigned to stub members; stub claim (magic link) flips `users.status 'stub' -> 'active'` and keeps the `users.id` so `customer_contacts.user_id` stays valid | behaviour | R9 |
| Q-3 | 01 | `domain_join_rules` rows with `member_type='customer'` must reference a domain verified in `customer_domains` of the same customer (service check at write; 01 calls `customers.IsDomainVerified(customer_id, domain)`) | service contract | R14, D-sd-16 |
| Q-4 | 02 issues-core | exact R5 column names on `issues`: `customer_id`, `visibility`, `intake_source_id`, `channel`, `sla_next_due_at`, `sla_state`, generated `has_sla`, `demand_customer_count`, `demand_request_count`, `demand_revenue_cents` (bigint minor units of the workspace reporting currency), `last_customer_reply_at`; plus `last_agent_reply_at` (02 name; the old `last_staff_reply_at` is not used). Remove `sla_due_at`, `customer_count`, `customer_request_count`, `intake_channel` (R5 names win). Indexes 14, 16, 20 re-keyed to `sla_next_due_at` / `demand_customer_count` | columns | R5 |
| Q-5 | 02 | settled by S6: `issues.customer_id` is the customer organisation, `reporter_customer_id` was dropped (note only); one customer key, used by every predicate, index and event payload in 02 and 05 | semantics | S6 (resolved) |
| Q-6 | 02 | `unique (workspace_id, id)` on `issues`, `comments`, `files`, `attachments`, `issue_templates`, `labels`; `comments.source` (`web,email,api,slack,rule`), `comments.email_message_id` (FK to `email_messages`), `comments.customer_seen_at`; `attachments.kind='email'`; `issues_touch` denormalised set includes `sla_next_due_at`, `sla_state`, `demand_*` | columns | R6, FKs |
| Q-7 | 02 | hooks: issues service calls `sla.Recompute(issue_id, reason)` inside the transaction on create, status, priority, type, team (`issue.moved`), customer, labels and on external comment insert; ticket merge (`issue.merged`) calls `sla.Stop` for the source, keeps the target's timers and moves `issue_email_participants`, `email_messages.issue_id`, `customer_request_issues`, `csat_surveys` to the target | contract | consistency |
| Q-8 | 03 workflow-fields | **drop `statuses.pauses_sla`** (R3) and `workspace_regional.business_hours` (R10); workflow editor calls `sla.SetStatusPause` inside the publish transaction; status deletion calls `sla.PauseRulesReferencing(status_id)` and refuses/offers a replacement; blueprint appliers call `sla.SeedCalendars` and `sla.ApplyPreset` (9.2); drop rule preset `sla.start_on_create` | contract | R3, R10 |
| Q-9 | 03 | `team_issue_types.sla_policy_id` composite FK to `sla_policies(workspace_id,id)` (add after migration 2 of this file); `statuses.customer_label` (R24) | FK | R2, R24 |
| Q-10 | 03 | register settings (section "Registry contributions"): existing `csat.enabled`, `customers.visibility_mode`, `customers.hide_label_id`, `service_desk.show_assignee_to_customers`; new `csat.template_id`, `csat.send_delay_s`, `csat.min_interval_days_per_contact`, `csat.alert_below`, `csat.exclude_labels`, `service_desk.enabled`, `service_desk.default_visibility`, `service_desk.reopen_on_customer_reply`, `service_desk.reopen_window_days`, `service_desk.collision_window_s`, `service_desk.email.max_per_sender_per_hour`, `customer_merge.undo_days`, `retention.email_raw_days` (180, replaces `retention.email_raw_days`), `comments.allow_canned`, `estimates.customer_visible_worklogs`, `customers.fx_rates`, `customers.currency`, `customers.show_sla_due|labels|components|priority|issue_type` (P03.3 and P03.2 own the registration; this file reads them) | registry | settings are only in `settings` (R4) |
| Q-11 | 04 planning-views | accept: `sla_stats_daily` is 04's; read `issue_sla.set` where 04 says `issue_sla.started`; `kb_audience_scopes` tier target is `customer_tiers(workspace_id,id)`; `saved_views` system rows from 9.1 use `entity_type='issue'` | naming | cross-domain |
| Q-12 | 06 platform | integration types used: `email_sender`, `email_inbound`, `slack` (not `email_inbound_imap`); `email_suppressions` is referenced by the sender hooks (`email.AddSuppression`); jobs, retention keys, entitlements, notification types in `Registry contributions`; outbox partition key = issue id for `issue_sla.*`/`email_message.*`; rule action `run_macro`; rule triggers from `issue_sla.*`; `external_refs` kinds `customer`, `customer_contact`, `customer_request` (R20, 02) | registry | R16, R18 |

## Resolved requests

Requests addressed to 05 by other files, and the rulings applied. FK verification of every outward reference is in the table after.

| From | Request | Decision | Where implemented |
|---|---|---|---|
| 01 | `customers`: `unique(workspace_id,id)`, `organization_id` FK `workspace_organizations` | accepted (R14) | 3.2 columns and constraints |
| 01 | `customers`: `visibility_mode`, hide label (`hide_from_customers_label_id`), `visibility_filter` | accepted, modified: column is `hide_label_id` | 3.2 |
| 01 | `customers`: do not duplicate `domain_join_rules` | accepted (R14); `customer_domains` kept only for inbound email resolution, auto-join columns removed | 3.4, D-sd-16 |
| 01 | `issue_shares` defined in 01 only | accepted (R1); local copy removed; predicate rewritten for `grantee_user_id`; org-wide share dropped | 3.11, 7.2, D-sd-13 |
| 01 | placeholder/`stub` users (R9) | accepted | 3.5, 6.4 step 6, D-sd-2 |
| 02 | `unique(workspace_id,id)` on `customers`, `customer_contacts`, `intake_sources`, `email_messages` | accepted (all have it through the standard constraint) | section 0 |
| 02 | after SLA change update `issues.sla_due_at`, `has_sla` in the same tx | modified: columns are `sla_next_due_at`, `sla_state`; `has_sla` generated by 02 (R5) | 4.12 |
| 02 | customer requests update `customer_count`, `customer_request_count` | modified: `demand_customer_count`, `demand_request_count`, `demand_revenue_cents` (R5, S3) | 3.7 |
| 02 | `customers.visibility_filter`, `visibility_mode`; function to compile the AST predicate | accepted; compilation lives in the `search` module from `customers.visibility_filter` (schema 3.2.1), inputs per 7.1 | 3.2.1, 7.1, 7.2 |
| 03 | `sla_policies(workspace_id,id)` target of `team_issue_types.sla_policy_id`; preset `default_support_policy` | accepted; resolution step added | 4.9, 9.2 |
| 03 | read `workspace_regional.business_hours` as default calendar | **rejected** (R10): `calendars.is_default` is the source; 03 drops the column | 4.2, Q-8 |
| 03 | read `statuses.pauses_sla` | **rejected** (R3): `sla_pause_rules` is the source | 4.10, Q-8 |
| 04 | `issue_sla`/`sla_policies` columns and events for `sla_stats` | modified: 04 owns `sla_stats_daily`; events are the catalog `issue_sla.*`; no rollup table here | 4.15 |
| 04 | customer tier table name for `kb_audience_scopes.scope_id` | accepted: `customer_tiers(workspace_id,id)` | 3.1 |
| 04 | `customers.visibility_filter` for analytics/share restriction | accepted (same compiler, schema 3.2.1) | 3.2.1 |
| 06 | `email_suppressions` owned by 05 (R16) | accepted | 6.7 |
| 06 | `email_addresses`/`intake_sources` optional `integration_id` | accepted for `intake_sources` (`slack` kind column); `email_addresses` already has `inbound_integration_id` and `outbound_integration_id`; `email_domains.integration_id` | 6.1-6.3 |
| 06 | SLA events `sla.warning`, `sla.breached` as rule triggers and `IssueSLA` webhook actions | modified to catalog names `issue_sla.at_risk` (rule trigger `sla_warning`) and `issue_sla.breached` (`sla_breached`) | 4.11, 4.12 |
| 02 (R-3 of draft) | queue indexes on `issues` | accepted as 02-owned (Q-4) | 7.3, 9.1 |
| Interview P05.1 (D-sd-3, D-sd-14) | resolution timer resumes on reopen (`reopen_behavior` default `resume`); customer-visible SLA due off by default, setting `customers.show_sla_due` | applied | 4.9 column (unchanged), 7.4 SLA row, D-sd-14 |
| Interview P05.2 (D-sd-11, D-auto-7) | raw email retention default 180 days (`retention.email_raw_days`); `email_messages.importance` with `marked_by_id/marked_at`; "delete not important" purge with preview (job and `retention.cleanup` owned by 06) | applied | 6.4, Registry contributions |
| Interview P05.3 (D-sd-1, D-sd-9) | one organisation per contact; revenue converted with workspace currency and `customers.fx_rates`, health uses converted values | applied | 3.5, 3.2.2, 3.7 |
| Interview P05.4 (D-perm-12) | customers and guests cannot file access requests | recorded (01 owns the atom, internal only) | 7.4 |
| Interview P05.5 (D-perm-8, P03.2) | customer-visible defaults: status, title, description, external comments, priority, issue type, assignee as team name; labels, components, SLA due off | applied | 7.4 |
| Interview P05.6 (D-perm-15, S1) | restricted issues hidden from customers except dynamic `customer_admins_of_issue_customer`; queues and SLA reports exclude or split restricted | applied | 7.7 |
| Interview PCAT | event `email_message.importance_changed`; atom `email.message.mark`; reuse of 06's `retention.cleanup` and `retention.cleanup_executed` | registered in addenda 05 | 6.4, section 10 |

FK verification (target exists with the stated key in the owner's file):
| Target | Owner file and section | Key used here | Check |
|---|---|---|---|
| `workspaces(id)` | 01 3.1 | `workspace_id` | ok |
| `users(id)` | 01 3.2 | global, plain FK | ok |
| `workspace_members(workspace_id,user_id)`, `.customer_id` | 01 3.9 | referenced for predicates | ok (unique `(workspace_id,user_id)`) |
| `workspace_organizations(workspace_id,organization_id)` | 01 3.11 | `customers.organization_id` | ok (PK) |
| `domain_join_rules` | 01 3.8 | `customer_id` consistency | ok |
| `issue_shares(grantee_user_id,...)` | 01 3.27 | predicate | ok |
| `roles` | 01 3.16 | not referenced any more (auto-join role was removed) | n/a |
| `issues`, `issue_labels`, `labels(parent_label_id)`, `comments`, `files`, `attachments`, `issue_templates` | 02 | composite `(workspace_id,id)` | ok except the R5 renames in Q-4 |
| `statuses(workspace_id,id)`, `team_issue_types.sla_policy_id`, `settings`, `field_configs` | 03 | `sla_pause_rules.status_id` | ok, `team_issue_types` FK added by 03 (Q-9) |
| `languages(code)` | 03 | `locale`, `language_code` | ok |
| `integrations(workspace_id,id)` types `email_sender`, `email_inbound`, `slack` | 06 5.1 | provider references | ok (type values verified in 06 check list) |
| `import_jobs(workspace_id,id)` | 06 | `customers.import_job_id` | ok |
| `saved_views` system rows | 04 | `system_key`, `is_system`, singular `entity_type` | ok |

## F-doc requests resolved

Requests found in the section 3 "Data" / "Requests" subsections of `features/F00..F28` that name domain 05 (grep over `05`, `customers`, `sla_`, `issue_sla`, `calendars`, `email_*`, `canned`, `macros`, `csat`, `intake`, `presence`, `queue_rr_state`, `email_templates`, `customer_projects`, `arr_base_cents`). Rulings: `99-reconciliation.md` (R3, R10, R14, R16, S3, S5, S6), `98-decisions-register.md` (D-sd-1..17, D-wfc-12). Requests addressed to other domains by the same feature docs are not repeated here.

| F-id | Request | Decision | Where | Reason |
|---|---|---|---|---|
| F10 | R-F10-7: optional `customer_projects(customer_id, project_id)` if D-F10-3 option (b) | accepted (same table as R-F14-6, defined once; unused under F10's default option (a)) | 3.12 | one link table serves both consumers |
| F14 | R-F14-1: `arr_base_cents`, `arr_base_fx_version`; revenue index on `arr_base_cents` | accepted | 3.2, migration 14 | D-sd-9 says revenue is converted to the workspace currency; sorting `arr_cents` across currencies is wrong |
| F14 | R-F14-2: indexes `(ws, lower(name), id)` and `(ws, status, id)` | accepted | 3.2 | default list order and status filter |
| F14 | R-F14-3: merge `state` values `running`, `undoing`, `failed`; `error`, `progress` | accepted, modified: default state `running`; unique-per-source covers `running`, `merged`, `undoing` so two merges of one source cannot race | 3.9, migration 15 | multi-batch job needs a visible row from batch one |
| F14 | R-F14-4: `customer_merge_items.entity_type` adds `project_link`, `csat_survey`, `external_ref`, `csat_response` | accepted | 3.10 | every customer-id carrier must be repointed and reversible |
| F14 | R-F14-6: new table `customer_projects` | accepted (05 owns it; DDL normalised to 05 conventions: standard columns, composite FKs, `customer.edit` permission) | 3.12, ERD, User reference columns, migration 16 | catalogue already has `customer.project_linked` and `customer.project_unlinked` |
| F14 | R-F14-7: `customer_health_configs.signal_params` | accepted | 3.3, migration 16 | admin-tunable normalisation |
| F14 | R-F14-9: `customer_contacts.invited_at`, `invitation_id` (no FK) | accepted | 3.5, migration 14 | "invited, resend" state |
| F14 | Interfaces `sla.ResolveBinding(ws, customerID)`, `csat.AverageForCustomer(ws, customerID, since)` | accepted as service contracts of modules `sla` and `csat`; no schema | service contracts below | read-only helpers |
| F14 | Settings spelling `customers.*` (03 3.29.1) wins over 05's older `customer.*` | accepted | whole file (`customers.visibility_mode`, `customers.hide_label_id`; `service_desk.show_assignee_to_customers` replaces `customer.show_assignee`) | D-wfc-12, D-sd-17 |
| F15 | Q-F15-1: `issue_sla.version` | accepted | 4.12 | optimistic guard for overrides and recompute |
| F15 | Q-F15-2: `sla_policies.version` | accepted | 4.6 | header optimistic concurrency, distinct from `sla_policy_versions.version` |
| F15 | Q-F15-3: `issue_sla.stop_reason` | accepted | 4.12 | reports and resume-from-stop; event `issue_sla.stopped` reasons are in addendum F15 |
| F15 | Q-F15-4: indexes `(ws, started_at)`, `(ws, stopped_at) where stopped_at is not null` | accepted | 4.12 index 7 | 04 recompute windows |
| F15 | Q-F15-5: `issue_sla_pauses.reason_key` adds `resolved`, `detached`; `counted` | accepted | 4.13 | exact re-derivation of `paused_total_s` |
| F15 | Q-F15-6 (02 indexes), Q-F15-7 (settings), Q-F15-8 (events profile) | not addressed to 05; no change here | none | 02/03/06 own them |
| F16 | `email_templates` table (F16 section 3.2) | accepted, modified: owned by 05 as 6.9 (F16 owns the feature); event keys include `sla_warning_customer` | 6.9, migration 18 | F16 section 3.2 asks the migration plan to host it; replaces 03's blob |
| F16 | `queue_rr_state` table | accepted | 6.10, migration 18, User reference columns | round-robin cursor |
| F16 | F16-R1: `email_domains.next_check_at` plus partial index | accepted | 6.1, migration 18 | scheduler tick reads it |
| F16 | F16-R4/R5: job kinds, settings keys `service_desk.queue.*`, `composer.*`, `csat.in_ticket_prompt`, `email.*` | accepted as 05 registry contributions (03 and 06 consolidate) | Registry contributions | R18 |
| F16 | F16 notes `presence` and `csat_surveys` need no change | confirmed | 6.8, 5.7 | no reminder column (D-F16-6) |
| F17 | R7: `POST /v1/presence` response gains `others[]` | accepted (API only, no schema) | 6.8 | removes the second call; customers still get 403 |
| F17 | R10: `stream_connections` UNLOGGED table swept by `presence.sweep` | rejected for 05: SSE connection counting is realtime/06 infrastructure, not presence; F17 registers its own sweep job in 06 | none | keeps `presence` ephemeral and per-issue; D-sd-6 unaffected |
| F20 | Slack listener creates tickets via `intake_sources kind='slack'` (config `channel_ids`, `trigger`, `reaction`, `reply_in_thread`, `post_external_comments_only`) | accepted, no change (already 6.2.1); Teams stays out (D-sd-15) | 6.2.1 | consumer of existing schema |
| F23 | R-F23-8: service interfaces `customers.NamesByIDs`, `customers.HealthDistribution`, `csat.Summary` | accepted as read-only service contracts applying the viewer's visibility predicate (7.2) and `customer.financial.read` where needed; no schema | service contracts below | customer widget; cached 5 min by caller |
| F05, F16, F18, F21 | consumers of `canned.Render`, `include=sla`/`customer`, `macros.Run`, `customers.FindContactByEmail`, `customers.ResolveSender`/`EnsureContact` | accepted as stated; all exist in 5.x/6.4 step 6, no change | 5.2-5.4, 6.4 | no schema impact |

Service contracts accepted above (read-only helpers of modules `customers`, `sla`, `csat`; no schema):
- `sla.ResolveBinding(ctx, ws, customerID) (SLABinding, error)`: effective policy and calendar plus their source, using the 4.9 precedence (customer pin > tier pin > applicability rules > `team_issue_types.sla_policy_id` > defaults; calendar customer > tier > team > workspace default).
- `csat.AverageForCustomer(ctx, ws, customerID, since) (avg, n, err)` and `csat.Summary(ctx, viewer, range, filter) CsatSummary`: aggregate `csat_responses` (5.8); restricted issues are excluded or split (7.7).
- `customers.NamesByIDs(ctx, viewer, ids) map[CustomerID]string` and `customers.HealthDistribution(ctx, viewer, filter) []KV`: apply the viewer's authz scope; `HealthDistribution` needs `customer.read`, never returns financial fields.
- `customers.Exists(ctx, id)`, `customers.ResolveSender`, `customers.EnsureContact`, `customers.FindContactByEmail`, `customers.IsDomainVerified`: lookups over 3.4/3.5 as described in 6.4 step 6 and Q-3.

## 12. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (schema uses it) | Impact if wrong |
|---|---|---|---|---|
| D-sd-1 | **RESOLVED (Batch 1, Nov 16): one organisation per contact.** Can a customer contact belong to several customer organisations (consultants)? | (a) one org per user per workspace; (b) many orgs with an active-org switcher | (a): `workspace_members.customer_id` single, unique `(workspace_id, user_id)` on contacts; a stub from a free-mail domain has `customer_id` null and is forced to `own` mode (needs 01 Q-1) | Moving to (b) needs a join table `customer_memberships`, predicates change from `= $cust` to `= ANY($custs)`, and a UI org switcher |
| D-sd-2 | How do unknown email senders become tickets' reporters? | (a) create a stub `users` row + customer-type membership; (b) reporter nullable with a contact-only requester | (a) stub users (`users.status='stub'`), claimed on first login by magic link | (b) would make `reporter_id` nullable everywhere and complicate `own` mode; (a) creates more `users` rows (cleanup job after 180 days without activity or tickets) |
| D-sd-3 | **RESOLVED (Batch 2, Nov 16): resume timer on reopen, per-policy flag `reopen_behavior` default `resume`.** When a resolved ticket is reopened, does the resolution timer resume or restart? | resume (continue, resolved period excluded) / restart (fresh timer) | `resume`, per policy flag `reopen_behavior` | Customers could argue about breach after repeated reopen; `restart` hides chronic reopen problems in reports |
| D-sd-4 | Precedence between the hide label, explicit shares, and `visibility=internal` | hide label wins always / share wins over hide label | Hide label wins over everything; a 01 share wins over mode and filter and over `visibility='internal'` (the share is the deliberate act; S7, 02 says the same) | Settled by S7. If reversed, customer-type shares of internal tickets become no-ops (guests are unaffected: their only path is the share). One predicate line changes |
| D-sd-5 | Is SLA recomputation synchronous (same transaction as the issue change) or asynchronous (outbox consumer)? | in-transaction / async consumer | In-transaction for create, status, priority, type, team, comment (cheap arithmetic, cached calendars, keeps `issues.sla_*` consistent; consistent with R11, SLA is a service not a rule); async (`events-sla` queue) only for tier/binding changes, calendar/policy rebases and pause-rule re-evaluation | Adds ~1-3 ms to those writes and couples the issues service to the `sla` module; async would show stale countdowns for ~1 s |
| D-sd-6 | Presence store in Lambda-only mode | Postgres `UNLOGGED` table / Redis (ElastiCache) / DynamoDB TTL | `UNLOGGED` Postgres table behind `Presence` interface | At > ~500 heartbeats/s write load needs the Redis adapter; no data risk |
| D-sd-7 | Calendar or holiday changes while timers run | frozen until admin runs "recalculate affected tickets" with preview / automatic recompute of all open timers | Frozen per timer (`calendar_version`), explicit recalc with preview count; holiday ICS refreshed manually | Automatic recompute can move many `due_at` values without admin awareness (and mass-fire escalations); frozen can leave timers on outdated holidays until recalculated |
| D-sd-8 | Precedence of customer/tier pinned policy and calendar over applicability rules | pinned first / rules first | Policy: customer pin > tier pin > applicability rules > `team_issue_types.sla_policy_id` > defaults. Calendar: customer > tier > team > workspace default | Rules-first lets an "Incident" rule override a Gold customer's pin; admins may expect that |
| D-sd-9 | **RESOLVED (Batch 5, Nov 17): workspace currency plus admin rate table.** Revenue ranking with multiple currencies and health formula | single reporting currency per workspace, FX table, or ignore mixed currencies; health = weighted sum of normalised signals vs ML | Convert to the workspace default currency at rollup time using an admin-maintained static rate table in settings (`customers.fx_rates` and `customers.currency`; health uses converted values), weighted-sum health with admin weights | Wrong rates misrank requests; a weighted sum is explainable but crude |
| D-sd-10 | Ticket matching by subject token `[DQ-123]` alone, and reply-token plus-addressing | accept always / accept only if sender is a ticket participant / plus-address HMAC token only | Accept subject token only for participants; plus-address reply tokens supported but `reply_to_mode='same'` by default | "Accept always" lets anyone append to any ticket by guessing keys; strict mode creates new tickets when a customer replies from another address (shown as "possibly related") |
| D-sd-11 | **RESOLVED (Batch 4, Nov 17): default 180 days, admin-configurable; admins can mark items `not_important` and purge only those (preview first); `keep` exempt.** Retention of raw email in S3 | 90 days / 365 days / forever | 180 days, workspace configurable (`retention.email_raw_days`) | Short retention loses evidence for disputes; long retention costs storage and holds personal data |
| D-sd-12 | Where does the status "pauses SLA" toggle live given immutable policy versions? | (a) workspace-scope rows in `sla_pause_rules` next to version-scope rows; (b) a version-scope rule rewritten into every policy version on each toggle | (a): mutable workspace-scope rules, re-evaluated by job `sla.reevaluate_pause` | (b) creates a policy version per toggle and breaks "version = admin-published change"; (a) means a toggle changes running timers without a publish, which is the intended behaviour of the workflow editor |
| D-sd-13 | Organisation-wide share of one ticket (old `issue_shares.customer_id`) | (a) not supported; (b) use 01's `issue_shares.customer_id` (organisation grantee) | (b), as 01 3.27 defines it (resolved) | The predicate in 7.2 and 02 6.2 reads `s.user_id = $2 OR s.customer_id = $3`; dropping it would remove "share this internal ticket with the whole Acme org" |
| D-sd-14 | **RESOLVED (Batch 1, Nov 16): off by default; admin toggle per workspace/team (`customers.show_sla_due`).** May customers see their SLA due time? | (a) never (catalog rule R9); (b) per-team setting (now `customers.show_sla_due`) | (b) with the default off (`customers.show_sla_due` false) | (b) needs a projection profile `P-SLA` in events.md and a settings key; customers may dispute breaches |
| D-sd-15 | Microsoft Teams intake source | (a) not in v1 (R5 `channel` values have no `teams`); (b) add `teams` to `issues.channel` and `intake_sources.kind` | (a) | (b) needs 02 to widen the check and 06 `integrations` type `teams` already exists |
| D-sd-16 | Two domain lists for one customer: `customer_domains` (email resolution) and 01 `domain_join_rules` (auto-join) | (a) keep both, join rules must use a verified customer domain; (b) drop `customer_domains` and resolve email senders from `domain_join_rules` plus contacts | (a) | (b) loses domains without auto-join (a customer whose users may not self-join but whose tickets arrive by email) |
| D-sd-17 | Spelling and scope of customer settings | `assignee_display` values `names/team/hidden` (catalogue and 03 setting, S5); team-scope overrides of `customers.visibility_mode` and `customers.hide_label_id` | the column, events and 03's setting enum all use `team` (S5, no mapping); only workspace-scope values of the visibility mode and hide label feed list predicates (customer column wins) | A team-scope visibility mode would make list predicates depend on the issue's team and break the single compiled predicate |
| D-sd-18 | **RESOLVED (owner, Nov 17, D-F15-1): cancelled tickets are excluded from SLA compliance by default**; setting `sla.cancelled_in_compliance` (03, default false) includes them. Implemented as a generated flag on `issue_sla` plus separate rollup counts (P2) so toggling never needs a recompute | | | |
| D-sd-19 | **RESOLVED (owner, Nov 17, D-F16-2): customer emails go out from the support address / team name; staff first names can be enabled per team or project** (`service_desk.email.sender_name_mode`, scope W,T,P) | | | |
| D-sd-20 | **RESOLVED (owner, Nov 17, D-F10-3): roadmap restriction uses `customer_projects`** | | | |

## 13. Migration plan

Module folder `db/migrations/service_desk/` (timestamps assigned at merge; all expand-only). Order (each its own file; RLS/policy statements go in the same file as the table):
1. `create_customer_tiers_calendars` : `calendars`, `calendar_hours` (+ `btree_gist`), `holidays`, `sla_calendar_assignments`, `customer_tiers` (without policy FKs yet).
2. `create_sla_policies` : `sla_policies`, `sla_policy_versions`, `sla_targets`, `sla_pause_rules` (needs 03 `statuses`), `sla_escalation_steps`, `sla_applicability_rules`; add deferred FKs `customer_tiers.sla_policy_id`, `sla_policies.current_version_id`; hand 03 the `team_issue_types.sla_policy_id` FK (Q-9).
3. `create_customers` : `customers` (needs 01 `workspace_organizations`), `customer_domains`, `customer_contacts`, `customer_notes`, `customer_health_configs`. 01's deferred-FK migration (`workspace_members.customer_id`, `domain_join_rules.customer_id`) runs after this one. **No `issue_shares`** (01 owns it, R1).
4. `create_customer_requests_merges` : `customer_requests`, `customer_request_issues`, `customer_merges`, `customer_merge_items`.
5. `alter_issues_service_desk_columns` (owned by 02, ordered here, R5 names) : `customer_id`, `visibility`, `intake_source_id`, `channel`, `sla_next_due_at`, `sla_state`, generated `has_sla`, `demand_*`, `last_customer_reply_at` FKs and indexes, created `CONCURRENTLY` in a separate non-transactional migration step.
6. `create_issue_sla` : `issue_sla`, `issue_sla_pauses`, `sla_overrides`; scheduler indexes. (`sla_stats_daily` is not created here; 04 migration `analytics/060_rollups.sql` creates it.)
7. `create_canned_macros` : `canned_response_categories`, `canned_responses`, `canned_response_translations`, `macros`, `template_usage_daily`.
8. `create_csat` : `csat_survey_templates`, `csat_surveys`, `csat_responses`.
9. `create_email_channel` : `email_domains`, `intake_sources`, `email_addresses`, `email_messages`, `email_message_attachments`, `issue_email_participants`, `email_suppressions`, `email_loop_state` (UNLOGGED); `customer_requests.source_email_message_id` FK; `csat_surveys.delivery_email_message_id` FK; 02 `comments.email_message_id` FK (02 adds it after this migration).
10. `create_presence` : `presence` (UNLOGGED).
11. `create_system_functions` : `resolve_inbound_address`, `resolve_csat_token`, `resolve_email_provider_message`, `claim_due_sla`, `claim_due_csat`, grants for the 06-defined `draqen_system`.
12. `seed_service_desk_blueprint` : Support blueprint rows (calendars, tiers, policy, workspace-scope pause rule, canned responses, macros, CSAT template, system queue views) as blueprint JSON in 03's `blueprints` table (data migration, idempotent); backfill job for existing workspaces: default calendars (`sla.SeedCalendars`) and conversion of any existing `statuses.pauses_sla = true` into workspace-scope pause rules before 03 drops the column.
13. `create_triggers_and_constraints` : `updated_at` triggers, immutability triggers (versions, version-scope pause rules, overrides, responses, email core columns), `calendar_has_hours` constraint trigger.
14. `f14_customers_arr_base_contact_invite` : `customers.arr_base_cents`, `arr_base_fx_version` (backfill `arr_base_cents = arr_cents` where `currency` equals the workspace currency, else null; then one run of job `customer.arr_rebase`), the new customer indexes (3.2), `customer_contacts.invited_at`, `invitation_id`.
15. `f14_customer_merge_states` : extended `customer_merges.state` check, `error`, `progress`, partial unique on live states, extended `customer_merge_items.entity_type` check.
16. `f14_customer_projects_health_params` : `customer_projects`, `customer_health_configs.signal_params`.
17. `f15_sla_columns_indexes` : `sla_policies.version`, `issue_sla.version`, `stop_reason`, `issue_sla_pauses.counted` and the widened `reason_key` check, the two `issue_sla` indexes (`CONCURRENTLY`, non-transactional step), replacement of `claim_due_sla` (F15 section 8.4); backfill `stop_reason` from `state`/events (none at launch).
18. `f16_email_templates_rr_domain_check` : `email_templates`, `queue_rr_state`, `email_domains.next_check_at` and its index; seed adds no rows (defaults live in code).
Contract/cleanup migrations only after one release: 03 drops `statuses.pauses_sla` (R3) after migration 12's backfill has converted it.

## Registry contributions

06 consolidates these into `entitlements`, `retention_policies`, `jobs`, notification types and usage counters (R18). Settings are registered in 03's `setting_defs`.

| Registry | Key | Detail |
|---|---|---|
| Entitlements (flags) | `customers`, `service_desk`, `sla`, `email_channel`, `canned` (Pro), `csat` (Plus) | names fixed by `catalogs/permissions.md` 1.7 |
| Entitlements (limits) | `sla.policies.max` (Pro 3, Plus 20, Ent unlimited), `sla.calendars.max` (Pro 1, Plus+ unlimited), `email.addresses.max` (Pro 1, Plus 10, Ent unlimited), `email.custom_domains.max` (Pro 0, Plus 5, Ent unlimited), `customers.max` (proposal: Pro 100, Plus 1000, Ent unlimited) | proposals, not in 16-editions |
| Jobs (kinds) | `sla.tick` (via `tick-sla`), `sla.rebase_policy`, `sla.reevaluate_pause`, `sla.rebase_customer` (tier/binding change), `email.send`, `email.imap_poll`, `email.domain_verify`, `email.sweep_retries`, `email.loop_state_cleanup`, `email.suppression_expire`, `csat.send`, `csat.expire`, `presence.sweep`, `customer.merge`, `customer.merge_finalize`, `customer.health_recompute`, `customer.demand_reconcile`, `customer.arr_rebase`, `customer.counters_refresh`, `customer.domain_verify`, `customer.import_apply`, `customer.counters_reconcile`, `customer.visibility_recompute` (re-emits `issue.visibility_changed`), `customer.purge` | `sla.tick`, `email.imap_poll`, `email.domain_verify`, `csat.*` are driven by the scheduler ticks in events.md section 6 |
| Retention keys | `email_raw` (180 d, setting `retention.email_raw_days`; `importance='keep'` exempt, `not_important` removable on demand by `retention.purge_not_important`), `email_quarantine` (30 d), `csat_survey` / `csat_response` (2 y), `customer_merges` (1 y), `sla_overrides` (2 y), `template_usage_daily` (400 d), `customers_deleted` (30 d), `customer_requests_deleted` (30 d), `customer_notes_deleted` (30 d), `email_suppressions_released` (1 y), `holidays_past` (5 y), `email_loop_state` (24 h) | |
| Notification types | `sla_warning`, `sla_breached` (catalog event mapping says `sla_breach`; 06 spells `sla_breached`, to be aligned), `customer_reply`, `ticket_reply`, `ticket_status`, `ticket_survey` (customer visible), `system_notice` (CSAT low score, bounces, domain regressions) | 06's type list lacks the three `ticket_*` customer types |
| Settings keys | existing in 03: `csat.enabled`, `customers.visibility_mode`, `customers.hide_label_id`, `service_desk.show_assignee_to_customers`, `comments.allow_edit_window_minutes`; new: `csat.template_id`, `csat.send_delay_s` (3600), `csat.min_interval_days_per_contact` (7), `csat.alert_below` (2), `csat.exclude_labels`, `service_desk.enabled`, `service_desk.default_visibility` (internal), `service_desk.reopen_on_customer_reply` (true), `service_desk.reopen_window_days` (30), `service_desk.collision_window_s` (120), `service_desk.email.max_per_sender_per_hour` (20), `customer_merge.undo_days` (7, max 30), `retention.email_raw_days` (180), `retention.notification_days` (60, 06's), `comments.allow_canned` (true), `estimates.customer_visible_worklogs` (false), `customers.fx_rates`, `customers.currency`, `customers.show_sla_due` (false), `customers.show_labels`/`show_components` (false), `customers.show_priority`/`show_issue_type` (true) (all spelled `customers.*` per 03 3.29.1; D-wfc-12); F16-new (workspace+team, requested from 03): `service_desk.queue.default_view` (`queue.mine`), `service_desk.queue.auto_assign` (`none`\|`round_robin`, `none`), `service_desk.queue.claim_next_view` (`queue.unassigned`), `service_desk.composer.default_visibility` (`external`), `service_desk.composer.followup_default_hours` (24), `service_desk.csat.in_ticket_prompt` (true), `service_desk.email.quote_reply_marker`, `service_desk.email.sender_name_mode` (`address`) | `service_desk.show_sla_to_customers` is dropped in favour of `customers.show_sla_due` (D-sd-14) |
| Usage counters | `emails_sent` (every outbound `email_message.sent`) | existing 06 metric |
| Audit | `customer.visibility_changed`, `customer.merged`, `customer.merge_reverted`, `customer.merge_finalized`, `customer.contract_updated`, `issue_sla.overridden`, `sla_pause_rule.updated`, `email_suppression.removed`, `email_domain.verification_changed`, `email_address.*`, `customer_domain.*` | audit_log rows with before/after |

## User reference columns

Contract for 01's `reassign_user(workspace_id, from_user_id, to_user_id)` and for GDPR export/erasure tooling (R21). This domain exposes `service_desk.reassign_user(workspace_id, from, to)` which applies the column actions below in one transaction. `users` are global; `from` is a placeholder or duplicate user being merged into `to`.

| Table.column | Kind | On reassign | On erasure (user deleted/anonymised) |
|---|---|---|---|
| `customers.owner_id` | users(id) | set to `to` | set null |
| `customer_domains.verified_by_id` | users(id) | set to `to` | keep id (users row is anonymised, not deleted) |
| `customer_contacts.user_id` | users(id) | set to `to`; if `to` already has a contact in the workspace, merge rows (keep target, move requests and participants) | set null, contact row kept with email only if ticket history needs it |
| `customer_requests.created_by_id` | polymorphic (`created_by_type='user'`) | set to `to` when type `user` | keep, anonymised display |
| `customer_request_issues.linked_by_id` | users(id) | set to `to` | keep |
| `customer_notes.author_id` | users(id) | set to `to` | keep, anonymised display |
| `customer_merges.performed_by_id`, `undone_by_id` | users(id) | set to `to` | keep |
| `customer_merges.source_snapshot` -> `customer.owner_id` | jsonb path | rewrite | rewrite to null |
| `sla_policy_versions.created_by_id` | users(id) | set to `to` | keep |
| `sla_overrides.actor_id` | users(id) | set to `to` | keep (audit) |
| `sla_escalation_steps.actions` -> `targets[].user_id`, `assign.to.user_id` | jsonb path | rewrite | remove target |
| `canned_responses.owner_id`, `macros.owner_id` | users(id) | set to `to` (personal items follow the person) | personal items archived, shared items keep id |
| `macros.actions` -> `assign.to.user_id`, `add_subscribers.user_ids[]` | jsonb path | rewrite | mark macro `is_valid=false` with error `user_not_found` |
| `template_usage_daily.user_id` | users(id) | set to `to` (sum on key collision) | keep |
| `csat_surveys.recipient_user_id`, `agent_id` | users(id) | set to `to` | recipient: set null and drop `recipient_email`; agent: keep |
| `csat_responses.agent_id`, `answered_by_id` | users(id) | set to `to` | answered_by_id: set null; comment text redacted on erasure request |
| `email_messages.created_by_id` | polymorphic (`created_by_type='user'`) | set to `to` | keep; addresses in headers follow the retention key `email_raw` |
| `email_suppressions.created_by_id` | users(id) | set to `to` | keep |
| `issue_email_participants.user_id` | users(id) | set to `to` (unique `(issue_id, email)` collisions merged) | set null |
| `intake_sources.default_assignee_id` | users(id) | set to `to` | set null (routing falls back to team triage) |
| `customer_projects.linked_by_id` | users(id) | set to `to` | keep |
| `queue_rr_state.last_user_id` | users(id) | set to `to` | set null (cursor restarts) |
| `presence.user_id` | users(id), ephemeral | delete rows of `from` | delete |
| Stub users (`users.status='stub'`) | R9 | claim keeps `users.id`; no reassign | cleanup job after 180 days without activity or tickets |

---

## Owner-answer patches (Nov 17)
Source: `features/DECISIONS-ANSWERED.md` batch 4 (D-F10-3, D-F15-1, D-F16-2), batch 3 (D-F14-7) and batch 5 (D-F20-2). Migrations at the end (steps 19-21 of section 13).

### P1. Roadmap restriction via `customer_projects` (reference only; defined in 3.12) (D-F10-3)
No column change. Semantics now binding:
- `customers.LinkedProjectIDs(ctx, customer_id) []uuid` reads this table; F10's roadmap renderer for a share with `restrict_customer_id = C` shows `projects WHERE id IN LinkedProjectIDs(C) AND visibility='customer_visible'` ANDed with the share filter (F10 RULE-56). No link means an empty roadmap. Roadmap share links never use `organization_grants` (01 P1).
- New trigger `trg_customer_project_org` (cross-company mode only): the project's owning team organisation (`teams.organization_id` through `projects.team_id`/owner team, 04) must be null or equal `customers.organization_id`; otherwise `422 project_outside_customer_organization`. A company-B customer cannot be linked to a company-A project by this path; cross-company visibility is the job of `organization_grants` (01).
- New index `(workspace_id, project_id, customer_id)` is already the unique key; no extra index. Link changes emit `customer.project_linked|unlinked`, which refresh the F10 share cache (`consumer_customer_links`).
- Purge: project delete removes link rows (04 hook calls `customers.UnlinkProject`), customer purge removes its rows (hard delete, unchanged).

### P2. SLA compliance rollup flag (D-F15-1)
`issue_sla` gains `is_cancelled boolean not null default false`, kept equal to `(stop_reason = 'canceled')` by the existing stop/reopen code path plus a `CHECK (is_cancelled = (stop_reason IS NOT DISTINCT FROM 'canceled'))` added NOT VALID then validated after backfill (a STORED generated column would rewrite the table), and partial index `(workspace_id, stopped_at) WHERE is_cancelled` (04 refresh job and the "include cancelled" drill-down). Rules:
- The engine behaviour is unchanged: the timers of a cancelled ticket stop with `state='stopped'`, `stop_reason='canceled'`; the ticket never breaches afterwards.
- **Compliance rate** (`met / (met + breached [+ cancelled when included])`): default excludes rows with `is_cancelled`; `sla.cancelled_in_compliance=true` (03, W,T, inherit `sla`) includes them. They count as `met` when `stopped_at <= due_at` and `breached` otherwise (a cancel after a breach stays breached).
- 04 `sla_stats_daily` stores **both** variants so a settings toggle needs no recompute: request to 04 (below) for columns `cancelled_met`, `cancelled_breached` (counts of cancelled rows, kept apart from `met`/`breached`); the API picks the formula per request from the effective setting at the query's team scope. Dashboards and the SLA report footer print "cancelled tickets excluded/included".
- Customer-facing SLA text (`customers.show_sla_due`) is unaffected.
Events: none new. Setting read: `sla.cancelled_in_compliance`.

### P3. Staff names in customer emails (D-F16-2)
- Setting `service_desk.email.sender_name_mode` (03; values `address`, `agent_first_name`; scope W, T, **P**). Resolution for an outbound message: the issue's project row, else its team row, else workspace, else default `address`.
- `email_messages` gains `from_display_name text null` (the exact display name used in the From header; audit and "why did the customer see this name"), set for `direction='out'` only. With `agent_first_name` the value is `<first name of comment author> from <team name>`; the **From address** stays the support address (`email_addresses`), Reply-To and token plus-addressing are unchanged; automated mail (acks, CSAT, notifications) always uses `address` mode. Privacy: the full name, email and avatar of the agent are never exposed; users with a null or one-letter name fall back to the team name.
- Template variable `{{agent.first_name}}` becomes available in `email_templates` (03/05) only when the mode is `agent_first_name`.
No new table. Events: none new (`email_message.sent` payload gains `from_display_name`, request to the F16 addendum owner: not an event name change).

### P4. Customer invites and staff replies (cross references, no schema)
- D-F14-7: `customers.invite_any_domain` is enforced by 01 (3.10); this domain only supplies verified customer domains (`domain_join_rules` with `member_type='customer'`, `verified_at`).
- D-F20-2: Slack/Teams `#internal`, `#customer`, `#external` tag parsing needs no table; comments created from chat keep `comments.source='slack'` (or `'teams'` once 02 widens the check, 02 request) and `comments.visibility` set by the parser; permission check `comment.create.external` (existing atom) happens in 06's chat handler.

### P5. Requests to other domains (new)
| To | Table.column | Type | Reason |
|---|---|---|---|
| 04 | `sla_stats_daily.cancelled_met`, `.cancelled_breached` | int not null default 0 | P2 compliance variants |
| 04 | `projects` owning-team lookup for `trg_customer_project_org` | read only | P1 |
| 02 | `comments.source` accepts `teams` | check widening | P4 (F20) |
| 03 | settings `sla.cancelled_in_compliance`, `service_desk.email.sender_name_mode` (+ scope `project`) | registry | 03 Owner-answer patches P2 |

### P6. Resolved requests added by this pass
| From | Request | Decision | Where |
|---|---|---|---|
| F10 R-F10-7 / D-F10-3 | `customer_projects` read for per-org roadmap | Accepted (already defined; semantics fixed, org trigger added) | P1 |
| F15 D-F15-1 | cancelled tickets out of compliance | Accepted | P2 |
| F16 D-F16-2 | staff first names per team/project | Accepted | P3 |
| 01 P2 | verified domains for the invite check | Accepted (no change) | P4 |

### P7. Registry contributions and user references (additions)
- Settings keys read: `sla.cancelled_in_compliance`, `service_desk.email.sender_name_mode` (W,T,P).
- Entitlements: unchanged (`customers`, `sla`, `email_channel`).
- Job kinds: none new (`sla.rollup` in 04 reads `issue_sla.is_cancelled`).
- User reference columns: none new (`customer_projects.linked_by_id` as listed).

### P8. Migrations (continue section 13)
19. `owner_answers_customer_projects_org_trigger`: `trg_customer_project_org` (cross-company only; after 01 `workspace_organizations` and 04 `projects`).
20. `owner_answers_issue_sla_cancelled`: `issue_sla.is_cancelled` (`ADD COLUMN ... DEFAULT false` is metadata-only), batched backfill from `stop_reason`, then `CHECK ... NOT VALID` + `VALIDATE`, partial index created concurrently.
21. `owner_answers_email_from_display_name`: `email_messages.from_display_name`.


### P6. Owner answers, batches 6-8 (D-F24-5, D-F14-5, D-F25-9)
**`customers.no_external_translation`** `boolean not null default false` (ADD COLUMN with default, metadata-only). When true, text of any issue whose `issues.customer_id` is this customer, its comments, and customer contact emails are never sent to an external translation provider; the translation service answers `409 translation_blocked` (`reason='customer'`) and records `translation.failed` `error_code='blocked_customer'`. Combined rule with 02 `security_levels.no_external_translation` and the workspace switch: translate only if workspace on AND customer false AND level false (most restrictive wins; local/self-hosted providers are still allowed when instance setting `translation.allow_local_when_blocked` is true, default false). Write needs `customer.edit`; the change is carried in `customer.updated` with `changed` containing `no_external_translation` (no new event) and audited. Customer merge: the merged result is true if either side is true. Import/CRM sync may not set it (not in the connector field map).

**CRM connectors (D-F14-5).** Customer-side columns: `customers.origin` stays `native|imported|synced`; `origin_source` accepts `salesforce`, `hubspot`; new `customers.crm_locked_fields text[] null` (fields owned by the CRM, read-only in the UI while a connector with `owner='source'` is active; null = none). `customer_contacts` gain the same `origin`/`origin_source` pair if absent. Links to remote records live in 02 `external_refs` (kinds `customer`, `customer_contact`; `connector_id`, `last_synced_hash`, `last_synced_at`); **no `crm_sync_links` table**. Upserts go through the `Upserter` interface (`customers.Upsert(ctx, in)` match order: external ref, verified domain, exact normalised name; CSV and batch upsert share it); conflict policy, field map, schedule and OAuth credentials are 06 connector config (`sync_connectors.system` in `salesforce`,`hubspot`, 06 28.12). Deleted remote records follow `delete_policy` (`ignore` or archive the customer with `status='archived'`). Sync writes carry `origin_tag='sync:<system>:<id>'` to stop loops.

**Other.** D-F25-9: customers do not count toward `issues.max`; `customers.max` unchanged. Free-plan customer caps: none beyond the entitlement (`customers` is Plus+). Registry contributions: none new. User reference columns: none new. Migration 22: `customers.no_external_translation`, `customers.crm_locked_fields`, `origin_source` doc widening.

## DB fix pass (Nov 20)

Generated from the findings of `db/EXTRACT-REPORT.md` and verified in `db/DATA-MODEL-FIX-LIST.md`. Everything below is additive and uses the existing table and column names; the statements are one per line so `db/extract.py` merges them into the tables above (they appear in `schema.json` and the explorer). Nothing here changes an event name, a permission atom or a column meaning.

Summary for this file: 12 unique constraints, 76 foreign keys (composite tenant FKs unless noted), 54 FK-support indexes, 0 `created_at`/`updated_at` columns, 106 reference decisions.

### What else changed in this file

- The second definition of `customer_projects` (patch section P1) is now titled "reference only; defined in 3.12".
- Composite-FK convention reminder (00-conventions section 2): every `x_id` pointing at a tenant table is `FOREIGN KEY (workspace_id, x_id) REFERENCES x (workspace_id, id)`; user references in tenant tables point at `workspace_members(workspace_id, user_id)` in 04 and at `users(id)` elsewhere (decision D-DB-1 in `db/DATA-MODEL-FIX-LIST.md`).

### DDL additions (this file's tables)

```ddl
ALTER TABLE calendars ADD CONSTRAINT uq_calendars_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE canned_response_categories ADD CONSTRAINT uq_canned_response_categories_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE customer_contacts ADD CONSTRAINT uq_customer_contacts_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE customer_requests ADD CONSTRAINT uq_customer_requests_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE customer_tiers ADD CONSTRAINT uq_customer_tiers_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE email_addresses ADD CONSTRAINT uq_email_addresses_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE email_domains ADD CONSTRAINT uq_email_domains_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE email_messages ADD CONSTRAINT uq_email_messages_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE intake_sources ADD CONSTRAINT uq_intake_sources_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE issue_sla ADD CONSTRAINT uq_issue_sla_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE sla_policies ADD CONSTRAINT uq_sla_policies_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE sla_policy_versions ADD CONSTRAINT uq_sla_policy_versions_workspace_id_id UNIQUE (workspace_id, id); -- target of composite tenant FKs
ALTER TABLE calendar_hours ADD CONSTRAINT fk_calendar_hours_calendar_id FOREIGN KEY (workspace_id, calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE canned_response_categories ADD CONSTRAINT fk_canned_response_categories_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE canned_response_translations ADD CONSTRAINT fk_canned_response_translations_canned_response_id FOREIGN KEY (canned_response_id) REFERENCES canned_responses (id); -- FK
ALTER TABLE canned_responses ADD CONSTRAINT fk_canned_responses_category_id FOREIGN KEY (workspace_id, category_id) REFERENCES canned_response_categories (workspace_id, id); -- composite tenant FK
ALTER TABLE canned_responses ADD CONSTRAINT fk_canned_responses_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_responses ADD CONSTRAINT fk_csat_responses_answered_by_id FOREIGN KEY (answered_by_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE csat_responses ADD CONSTRAINT fk_csat_responses_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_responses ADD CONSTRAINT fk_csat_responses_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_responses ADD CONSTRAINT fk_csat_responses_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_survey_templates ADD CONSTRAINT fk_csat_survey_templates_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_delivery_email_message_id FOREIGN KEY (workspace_id, delivery_email_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_recipient_user_id FOREIGN KEY (recipient_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE csat_surveys ADD CONSTRAINT fk_csat_surveys_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_contacts ADD CONSTRAINT fk_customer_contacts_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_domains ADD CONSTRAINT fk_customer_domains_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_merges ADD CONSTRAINT fk_customer_merges_source_customer_id FOREIGN KEY (workspace_id, source_customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_merges ADD CONSTRAINT fk_customer_merges_target_customer_id FOREIGN KEY (workspace_id, target_customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_notes ADD CONSTRAINT fk_customer_notes_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_request_issues ADD CONSTRAINT fk_customer_request_issues_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_request_issues ADD CONSTRAINT fk_customer_request_issues_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_request_issues ADD CONSTRAINT fk_customer_request_issues_request_id FOREIGN KEY (workspace_id, request_id) REFERENCES customer_requests (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_requests ADD CONSTRAINT fk_customer_requests_contact_id FOREIGN KEY (workspace_id, contact_id) REFERENCES customer_contacts (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_requests ADD CONSTRAINT fk_customer_requests_customer_id FOREIGN KEY (workspace_id, customer_id) REFERENCES customers (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_requests ADD CONSTRAINT fk_customer_requests_source_email_message_id FOREIGN KEY (workspace_id, source_email_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_tiers ADD CONSTRAINT fk_customer_tiers_sla_calendar_id FOREIGN KEY (workspace_id, sla_calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE customer_tiers ADD CONSTRAINT fk_customer_tiers_sla_policy_id FOREIGN KEY (workspace_id, sla_policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_hide_label_id FOREIGN KEY (workspace_id, hide_label_id) REFERENCES labels (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_import_job_id FOREIGN KEY (workspace_id, import_job_id) REFERENCES import_jobs (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_logo_file_id FOREIGN KEY (workspace_id, logo_file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_merged_into_customer_id FOREIGN KEY (workspace_id, merged_into_customer_id) REFERENCES customers (workspace_id, id) DEFERRABLE INITIALLY DEFERRED; -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_sla_policy_id FOREIGN KEY (workspace_id, sla_policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE customers ADD CONSTRAINT fk_customers_tier_id FOREIGN KEY (workspace_id, tier_id) REFERENCES customer_tiers (workspace_id, id); -- composite tenant FK
ALTER TABLE email_addresses ADD CONSTRAINT fk_email_addresses_domain_id FOREIGN KEY (workspace_id, domain_id) REFERENCES email_domains (workspace_id, id); -- composite tenant FK
ALTER TABLE email_addresses ADD CONSTRAINT fk_email_addresses_intake_source_id FOREIGN KEY (workspace_id, intake_source_id) REFERENCES intake_sources (workspace_id, id); -- composite tenant FK
ALTER TABLE email_domains ADD CONSTRAINT fk_email_domains_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE email_message_attachments ADD CONSTRAINT fk_email_message_attachments_attachment_id FOREIGN KEY (workspace_id, attachment_id) REFERENCES attachments (workspace_id, id); -- composite tenant FK
ALTER TABLE email_message_attachments ADD CONSTRAINT fk_email_message_attachments_email_message_id FOREIGN KEY (workspace_id, email_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE email_message_attachments ADD CONSTRAINT fk_email_message_attachments_file_id FOREIGN KEY (workspace_id, file_id) REFERENCES files (workspace_id, id); -- composite tenant FK
ALTER TABLE email_messages ADD CONSTRAINT fk_email_messages_comment_id FOREIGN KEY (workspace_id, comment_id) REFERENCES comments (workspace_id, id); -- composite tenant FK
ALTER TABLE email_messages ADD CONSTRAINT fk_email_messages_email_address_id FOREIGN KEY (workspace_id, email_address_id) REFERENCES email_addresses (workspace_id, id); -- composite tenant FK
ALTER TABLE email_messages ADD CONSTRAINT fk_email_messages_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE email_suppressions ADD CONSTRAINT fk_email_suppressions_source_message_id FOREIGN KEY (workspace_id, source_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE holidays ADD CONSTRAINT fk_holidays_calendar_id FOREIGN KEY (workspace_id, calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE intake_sources ADD CONSTRAINT fk_intake_sources_integration_id FOREIGN KEY (workspace_id, integration_id) REFERENCES integrations (workspace_id, id); -- composite tenant FK
ALTER TABLE intake_sources ADD CONSTRAINT fk_intake_sources_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE intake_sources ADD CONSTRAINT fk_intake_sources_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE intake_sources ADD CONSTRAINT fk_intake_sources_template_id FOREIGN KEY (workspace_id, template_id) REFERENCES issue_templates (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_email_participants ADD CONSTRAINT fk_issue_email_participants_added_from_message_id FOREIGN KEY (workspace_id, added_from_message_id) REFERENCES email_messages (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_email_participants ADD CONSTRAINT fk_issue_email_participants_contact_id FOREIGN KEY (workspace_id, contact_id) REFERENCES customer_contacts (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_email_participants ADD CONSTRAINT fk_issue_email_participants_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_email_participants ADD CONSTRAINT fk_issue_email_participants_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE issue_sla ADD CONSTRAINT fk_issue_sla_calendar_id FOREIGN KEY (workspace_id, calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla ADD CONSTRAINT fk_issue_sla_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla ADD CONSTRAINT fk_issue_sla_policy_id FOREIGN KEY (workspace_id, policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla ADD CONSTRAINT fk_issue_sla_policy_version_id FOREIGN KEY (workspace_id, policy_version_id) REFERENCES sla_policy_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla_pauses ADD CONSTRAINT fk_issue_sla_pauses_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla_pauses ADD CONSTRAINT fk_issue_sla_pauses_issue_sla_id FOREIGN KEY (workspace_id, issue_sla_id) REFERENCES issue_sla (workspace_id, id); -- composite tenant FK
ALTER TABLE issue_sla_pauses ADD CONSTRAINT fk_issue_sla_pauses_status_id FOREIGN KEY (workspace_id, status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE macros ADD CONSTRAINT fk_macros_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE presence ADD CONSTRAINT fk_presence_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE presence ADD CONSTRAINT fk_presence_user_id FOREIGN KEY (user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE queue_rr_state ADD CONSTRAINT fk_queue_rr_state_last_user_id FOREIGN KEY (last_user_id) REFERENCES users (id); -- user reference (R21); `users` rows are never deleted, so no ON DELETE action
ALTER TABLE sla_applicability_rules ADD CONSTRAINT fk_sla_applicability_rules_policy_id FOREIGN KEY (workspace_id, policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_applicability_rules ADD CONSTRAINT fk_sla_applicability_rules_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_calendar_assignments ADD CONSTRAINT fk_sla_calendar_assignments_calendar_id FOREIGN KEY (workspace_id, calendar_id) REFERENCES calendars (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_calendar_assignments ADD CONSTRAINT fk_sla_calendar_assignments_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_overrides ADD CONSTRAINT fk_sla_overrides_issue_id FOREIGN KEY (workspace_id, issue_id) REFERENCES issues (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_pause_rules ADD CONSTRAINT fk_sla_pause_rules_policy_version_id FOREIGN KEY (workspace_id, policy_version_id) REFERENCES sla_policy_versions (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_pause_rules ADD CONSTRAINT fk_sla_pause_rules_status_id FOREIGN KEY (workspace_id, status_id) REFERENCES statuses (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_policies ADD CONSTRAINT fk_sla_policies_current_version_id FOREIGN KEY (workspace_id, current_version_id) REFERENCES sla_policy_versions (workspace_id, id) DEFERRABLE INITIALLY DEFERRED; -- composite tenant FK
ALTER TABLE sla_policies ADD CONSTRAINT fk_sla_policies_team_id FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_policy_versions ADD CONSTRAINT fk_sla_policy_versions_policy_id FOREIGN KEY (workspace_id, policy_id) REFERENCES sla_policies (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_targets ADD CONSTRAINT fk_sla_targets_issue_type_id FOREIGN KEY (workspace_id, issue_type_id) REFERENCES issue_types (workspace_id, id); -- composite tenant FK
ALTER TABLE sla_targets ADD CONSTRAINT fk_sla_targets_policy_version_id FOREIGN KEY (workspace_id, policy_version_id) REFERENCES sla_policy_versions (workspace_id, id); -- composite tenant FK
CREATE INDEX ix_csat_surveys_customer_id ON csat_surveys (workspace_id, customer_id) WHERE customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_csat_surveys_delivery_email_message_id ON csat_surveys (workspace_id, delivery_email_message_id) WHERE delivery_email_message_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_messages)
CREATE INDEX ix_csat_surveys_delivery_email_message_id ON csat_surveys (workspace_id, delivery_email_message_id) WHERE delivery_email_message_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_messages)
CREATE INDEX ix_customer_tiers_sla_calendar_id ON customer_tiers (workspace_id, sla_calendar_id) WHERE sla_calendar_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (calendars)
CREATE INDEX ix_customer_tiers_sla_calendar_id ON customer_tiers (workspace_id, sla_calendar_id) WHERE sla_calendar_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (calendars)
CREATE INDEX ix_customer_tiers_sla_policy_id ON customer_tiers (workspace_id, sla_policy_id) WHERE sla_policy_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_customer_tiers_sla_policy_id ON customer_tiers (workspace_id, sla_policy_id) WHERE sla_policy_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_customers_hide_label_id ON customers (workspace_id, hide_label_id) WHERE hide_label_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (labels)
CREATE INDEX ix_customers_hide_label_id ON customers (workspace_id, hide_label_id) WHERE hide_label_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (labels)
CREATE INDEX ix_customers_import_job_id ON customers (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_customers_import_job_id ON customers (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (import_jobs)
CREATE INDEX ix_customers_logo_file_id ON customers (workspace_id, logo_file_id) WHERE logo_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_customers_logo_file_id ON customers (workspace_id, logo_file_id) WHERE logo_file_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (files)
CREATE INDEX ix_customers_merged_into_customer_id ON customers (workspace_id, merged_into_customer_id) WHERE merged_into_customer_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customers)
CREATE INDEX ix_customers_organization_id ON customers (workspace_id, organization_id) WHERE organization_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (workspace_organizations)
CREATE INDEX ix_customers_sla_policy_id ON customers (workspace_id, sla_policy_id) WHERE sla_policy_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_email_addresses_domain_id ON email_addresses (workspace_id, domain_id) WHERE domain_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_domains)
CREATE INDEX ix_email_addresses_domain_id ON email_addresses (workspace_id, domain_id) WHERE domain_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_domains)
CREATE INDEX ix_email_addresses_inbound_integration_id ON email_addresses (workspace_id, inbound_integration_id) WHERE inbound_integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_email_addresses_intake_source_id ON email_addresses (workspace_id, intake_source_id); -- FK support: parent delete check and the children list of the parent (intake_sources)
CREATE INDEX ix_email_addresses_intake_source_id ON email_addresses (workspace_id, intake_source_id); -- FK support: parent delete check and the children list of the parent (intake_sources)
CREATE INDEX ix_email_addresses_outbound_integration_id ON email_addresses (workspace_id, outbound_integration_id) WHERE outbound_integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_email_domains_integration_id ON email_domains (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_email_domains_integration_id ON email_domains (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_email_message_attachments_attachment_id ON email_message_attachments (workspace_id, attachment_id) WHERE attachment_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (attachments)
CREATE INDEX ix_email_message_attachments_attachment_id ON email_message_attachments (workspace_id, attachment_id) WHERE attachment_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (attachments)
CREATE INDEX ix_email_suppressions_integration_id ON email_suppressions (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_email_suppressions_source_message_id ON email_suppressions (workspace_id, source_message_id) WHERE source_message_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_messages)
CREATE INDEX ix_email_suppressions_source_message_id ON email_suppressions (workspace_id, source_message_id) WHERE source_message_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_messages)
CREATE INDEX ix_email_templates_team_id ON email_templates (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_intake_sources_integration_id ON intake_sources (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_intake_sources_integration_id ON intake_sources (workspace_id, integration_id) WHERE integration_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (integrations)
CREATE INDEX ix_intake_sources_issue_type_id ON intake_sources (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_intake_sources_issue_type_id ON intake_sources (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_intake_sources_template_id ON intake_sources (workspace_id, template_id) WHERE template_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_templates)
CREATE INDEX ix_intake_sources_template_id ON intake_sources (workspace_id, template_id) WHERE template_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_templates)
CREATE INDEX ix_issue_email_participants_added_from_message_id ON issue_email_participants (workspace_id, added_from_message_id) WHERE added_from_message_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_messages)
CREATE INDEX ix_issue_email_participants_added_from_message_id ON issue_email_participants (workspace_id, added_from_message_id) WHERE added_from_message_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (email_messages)
CREATE INDEX ix_issue_email_participants_contact_id ON issue_email_participants (workspace_id, contact_id) WHERE contact_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customer_contacts)
CREATE INDEX ix_issue_email_participants_contact_id ON issue_email_participants (workspace_id, contact_id) WHERE contact_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (customer_contacts)
CREATE INDEX ix_issue_sla_pauses_issue_id ON issue_sla_pauses (workspace_id, issue_id); -- FK support: parent delete check and the children list of the parent (issues)
CREATE INDEX ix_issue_sla_pauses_status_id ON issue_sla_pauses (workspace_id, status_id) WHERE status_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (statuses)
CREATE INDEX ix_issue_sla_policy_id ON issue_sla (workspace_id, policy_id); -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_issue_sla_policy_id ON issue_sla (workspace_id, policy_id); -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_macros_team_id ON macros (workspace_id, team_id) WHERE team_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (teams)
CREATE INDEX ix_sla_applicability_rules_policy_id ON sla_applicability_rules (workspace_id, policy_id); -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_sla_applicability_rules_policy_id ON sla_applicability_rules (workspace_id, policy_id); -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_sla_calendar_assignments_calendar_id ON sla_calendar_assignments (workspace_id, calendar_id); -- FK support: parent delete check and the children list of the parent (calendars)
CREATE INDEX ix_sla_policies_current_version_id ON sla_policies (workspace_id, current_version_id) WHERE current_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (sla_policy_versions)
CREATE INDEX ix_sla_policies_current_version_id ON sla_policies (workspace_id, current_version_id) WHERE current_version_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (sla_policy_versions)
CREATE INDEX ix_sla_policy_versions_policy_id ON sla_policy_versions (workspace_id, policy_id); -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_sla_policy_versions_policy_id ON sla_policy_versions (workspace_id, policy_id); -- FK support: parent delete check and the children list of the parent (sla_policies)
CREATE INDEX ix_sla_targets_issue_type_id ON sla_targets (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
CREATE INDEX ix_sla_targets_issue_type_id ON sla_targets (workspace_id, issue_type_id) WHERE issue_type_id IS NOT NULL; -- FK support: parent delete check and the children list of the parent (issue_types)
```

ON DELETE actions: promoted FKs keep the action stated in the owning table text (default `NO ACTION`); user references never need one (users are not deleted). `DEFERRABLE INITIALLY DEFERRED` is used where two tables point at each other.

### Reference decisions (polymorphic, inferred, intentionally unconstrained)

| Table | Column(s) | Kind | Decision | Reason |
|---|---|---|---|---|
| calendar_hours | calendar_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| calendars | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| canned_response_categories | retention | retention | default | no retention of its own: rows live and die with the parent row (teams); removed by cascade or by the parent purge job |
| canned_response_categories | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| canned_response_translations | canned_response_id | inferred | fk | verified: instance-level parent; promoted to a plain FK |
| canned_responses | category_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| canned_responses | retention | retention | default | no retention of its own: rows live and die with the parent row (canned_response_categories, teams); removed by cascade or by the parent purge job |
| canned_responses | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| csat_responses | answered_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| csat_responses | customer_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| csat_responses | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| csat_responses | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| csat_survey_templates | retention | retention | default | no retention of its own: rows live and die with the parent row (teams); removed by cascade or by the parent purge job |
| csat_survey_templates | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| csat_surveys | customer_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| csat_surveys | delivery_email_message_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| csat_surveys | issue_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| csat_surveys | recipient_user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| csat_surveys | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| customer_contacts | customer_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customer_domains | customer_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customer_merge_items | entity_type, entity_id | polymorphic | unconstrained | polymorphic target (`entity_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| customer_merges | retention | retention | default | no retention of its own: rows live and die with the parent row (customers); removed by cascade or by the parent purge job |
| customer_merges | source_customer_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| customer_merges | target_customer_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| customer_notes | author_id | naming | keep | domain role on content-bearing rows (attribution shown in the UI/API as `author`), not a record actor; documented exception in ACTOR-COLUMN-RENAME.md (D-DB-3 b) |
| customer_notes | customer_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customer_request_issues | customer_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| customer_request_issues | issue_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customer_request_issues | request_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customer_requests | contact_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customer_requests | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| customer_requests | customer_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customer_requests | source_email_message_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customer_tiers | sla_calendar_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customer_tiers | sla_policy_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customers | hide_label_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customers | import_job_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customers | logo_file_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| customers | merged_into_customer_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| customers | retention | retention | default | no retention of its own: rows live and die with the parent row (customer_tiers, files, import_jobs); removed by cascade or by the parent purge job |
| customers | sla_policy_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| customers | tier_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| email_addresses | domain_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| email_addresses | intake_source_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| email_addresses | retention | retention | default | no retention of its own: rows live and die with the parent row (email_domains, intake_sources, integrations); removed by cascade or by the parent purge job |
| email_domains | integration_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| email_domains | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations); removed by cascade or by the parent purge job |
| email_loop_state | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| email_loop_state | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| email_message_attachments | attachment_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| email_message_attachments | email_message_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| email_message_attachments | file_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| email_messages | comment_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| email_messages | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| email_messages | email_address_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| email_messages | issue_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| email_suppressions | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| email_suppressions | retention | retention | default | no retention of its own: rows live and die with the parent row (email_messages, integrations); removed by cascade or by the parent purge job |
| email_suppressions | source_message_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| holidays | calendar_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| intake_sources | integration_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| intake_sources | issue_type_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| intake_sources | retention | retention | default | no retention of its own: rows live and die with the parent row (integrations, issue_templates, issue_types); removed by cascade or by the parent purge job |
| intake_sources | team_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| intake_sources | template_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| issue_email_participants | added_from_message_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| issue_email_participants | contact_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| issue_email_participants | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| issue_email_participants | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| issue_sla | calendar_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| issue_sla | issue_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| issue_sla | policy_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| issue_sla | policy_version_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| issue_sla_pauses | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| issue_sla_pauses | issue_sla_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| issue_sla_pauses | status_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| macros | retention | retention | default | no retention of its own: rows live and die with the parent row (teams); removed by cascade or by the parent purge job |
| macros | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| presence | issue_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| presence | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| queue_rr_state | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| queue_rr_state | last_user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| sla_applicability_rules | policy_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| sla_applicability_rules | retention | retention | default | no retention of its own: rows live and die with the parent row (sla_policies, teams); removed by cascade or by the parent purge job |
| sla_applicability_rules | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| sla_calendar_assignments | calendar_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| sla_calendar_assignments | retention | retention | default | no retention of its own: rows live and die with the parent row (calendars, teams); removed by cascade or by the parent purge job |
| sla_calendar_assignments | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| sla_escalation_steps | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| sla_overrides | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| sla_pause_rules | policy_version_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| sla_pause_rules | retention | retention | default | no retention of its own: rows live and die with the parent row (sla_policy_versions, statuses); removed by cascade or by the parent purge job |
| sla_pause_rules | status_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| sla_policies | current_version_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| sla_policies | retention | retention | default | no retention of its own: rows live and die with the parent row (sla_policy_versions, teams); removed by cascade or by the parent purge job |
| sla_policies | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| sla_policy_versions | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| sla_policy_versions | policy_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| sla_targets | issue_type_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| sla_targets | policy_version_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| sla_targets | retention | retention | default | no retention of its own: rows live and die with the parent row (issue_types, sla_policy_versions); removed by cascade or by the parent purge job |
| template_usage_daily | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| template_usage_daily | entity_type, entity_id | polymorphic | unconstrained | polymorphic target (`entity_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| template_usage_daily | team_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| template_usage_daily | user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |

