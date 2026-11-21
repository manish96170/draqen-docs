# Service desk: table reference (43 tables)

Generated from `docs/data-model/` by `db/extract.py` + `db/generate_diagrams.py`; do not edit by hand. A `~` after a type means the type was inferred from the column name; `?` after an FK target means the FK is inferred from the column name. See [EXTRACT-REPORT](../EXTRACT-REPORT.md) for parse limits.

## Contents

[`customer_tiers`](#customer_tiers), [`customers`](#customers), [`customer_health_configs`](#customer_health_configs), [`customer_domains`](#customer_domains), [`customer_contacts`](#customer_contacts), [`customer_requests`](#customer_requests), [`customer_request_issues`](#customer_request_issues), [`customer_notes`](#customer_notes), [`customer_merges`](#customer_merges), [`customer_merge_items`](#customer_merge_items), [`customer_projects`](#customer_projects), [`calendars`](#calendars), [`calendar_hours`](#calendar_hours), [`holidays`](#holidays), [`sla_calendar_assignments`](#sla_calendar_assignments), [`sla_policies`](#sla_policies), [`sla_policy_versions`](#sla_policy_versions), [`sla_targets`](#sla_targets), [`sla_applicability_rules`](#sla_applicability_rules), [`sla_pause_rules`](#sla_pause_rules), [`sla_escalation_steps`](#sla_escalation_steps), [`issue_sla`](#issue_sla), [`issue_sla_pauses`](#issue_sla_pauses), [`sla_overrides`](#sla_overrides), [`canned_response_categories`](#canned_response_categories), [`canned_responses`](#canned_responses), [`canned_response_translations`](#canned_response_translations), [`macros`](#macros), [`template_usage_daily`](#template_usage_daily), [`csat_survey_templates`](#csat_survey_templates), [`csat_surveys`](#csat_surveys), [`csat_responses`](#csat_responses), [`email_domains`](#email_domains), [`intake_sources`](#intake_sources), [`email_addresses`](#email_addresses), [`email_messages`](#email_messages), [`email_message_attachments`](#email_message_attachments), [`issue_email_participants`](#issue_email_participants), [`email_suppressions`](#email_suppressions), [`email_loop_state`](#email_loop_state), [`presence`](#presence), [`email_templates`](#email_templates), [`queue_rr_state`](#queue_rr_state)

### `customer_tiers`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#31-customer_tiers) (line 101, section 3.1)

**Purpose.** configurable tier names (Standard, Premium, Enterprise) and the defaults a tier brings (SLA policy, calendar).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  | UK | standard column (macro) |
| `key` | text | no |  |  | slug, immutable, `^[a-z0-9_]{1,40}$` |
| `name` | text | no |  |  | display, localisable through terminology if needed |
| `color` | text | yes |  |  | `#RRGGBB` |
| `sort_key` | text | no |  |  | fractional index |
| `sla_policy_id` | uuid | yes |  | FK -&gt; `sla_policies`.id | FK `sla_policies`; pinned policy for this tier (section 4.9 precedence) |
| `sla_calendar_id` | uuid | yes |  | FK -&gt; `calendars`.id | FK `calendars` |
| `is_default` | boolean | no | false |  | applied to new customers; at most one |
| `archived_at` | timestamptz | yes |  |  |  |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, key)
- **Unique** (workspace_id) WHERE is_default and archived_at is null
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, sla_calendar_id) -> `calendars`(workspace_id, id)
- **tenant composite FK**: (workspace_id, sla_policy_id) -> `sla_policies`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, sort_key | archived_at is null |  | (tier pickers); FK indexes on `sla_policy_id`, `sla_calendar_id` |
| ix_customer_tiers_sla_calendar_id | workspace_id, sla_calendar_id | sla_calendar_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (calendars) |
| ix_customer_tiers_sla_policy_id | workspace_id, sla_policy_id | sla_policy_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (sla_policies) |

- RLS: **tenant**
- Retention: archive only; delete refused if customers reference it (service moves them first)
- Events: `customer_tier.created`, `customer_tier.updated`, `customer_tier.archived`, `customer.tier_changed`
- Permission atoms: `customer.tier.manage`, `customer.read`
- Referenced by (1): `customers`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customers`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#32-customers) (line 121, section 3.2)

**Purpose.** customer organisation.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  | 1-200 chars |
| `slug` | text | no |  |  | unique per workspace, URL-safe, generated from name |
| `status` | text | no | 'active' |  | `prospect`, `active`, `churned`, `archived` |
| `tier_id` | uuid | yes |  | FK -&gt; `customer_tiers`.id | FK `customer_tiers`; default tier applied by service on insert |
| `organization_id` | uuid | yes |  | FK -&gt; `workspace_organizations`.organization_id | cross-company mode (R14): composite FK `(workspace_id, organization_id) -&gt; workspace_organizations(workspace_id, organization_id)` (01 3.11); null in single-company mode |
| `owner_id` | uuid | yes |  | FK -&gt; `users`.id | account manager, FK `users(id)` |
| `description_json` | jsonb | yes |  |  | rich text (ADR-007) |
| `description_text` | text | yes |  |  | derived |
| `website_url` | text | yes |  |  |  |
| `logo_file_id` | uuid | yes |  | FK -&gt; `files`.id | FK `files` |
| `contract_plan` | text | yes |  |  | free text (their plan name, not ours) |
| `contract_start` | date | yes |  |  |  |
| `contract_end` | date | yes |  |  | renewal date; check `contract_end &gt;= contract_start` |
| `arr_cents` | bigint | yes |  |  | annual recurring revenue in minor units; read needs `customer.financial.read` (API strips the field, not SQL) |
| `currency` | char(3) | yes |  |  | ISO 4217; required when `arr_cents` is set |
| `arr_base_cents` | bigint | yes |  |  | ARR converted to the workspace currency (`customers.currency`) with the rate table `customers.fx_rates`; written by the service in the same transaction as `arr_cents`/`currency` and by job `customer.… |
| `arr_base_fx_version` | text | yes |  |  | `fx_version` of the rate table used for `arr_base_cents` (stale detection by the rebase job) |
| `visibility_mode` | text | yes |  |  | null = inherit setting `customers.visibility_mode` (03; team override possible); `org` or `own` |
| `visibility_filter` | jsonb | yes |  |  | filter AST wrapper, section 3.2.1 |
| `visibility_filter_version` | int | no | 0 |  | bumped on every change (compiled-predicate cache key) |
| `hide_label_id` | uuid | yes |  | FK -&gt; `labels`.id | FK `labels`; null = inherit setting `customers.hide_label_id` (01 calls this `hide_from_customers_label_id` in its notes; the column here is `hide_label_id`) |
| `assignee_display` | text | yes |  |  | null = inherit team then workspace setting `service_desk.show_assignee_to_customers`; `names`, `team` (team name only), `hidden` (catalogue values; S5: 03's setting enum now uses the same `team`, no … |
| `sla_policy_id` | uuid | yes |  | FK -&gt; `sla_policies`.id | pinned policy (beats tier) |
| `sla_calendar_id` | uuid | yes |  |  | calendar override (beats tier) |
| `health_score` | smallint | yes |  |  | 0-100; null = not computed or health disabled |
| `health_band` | text | yes |  |  | `good`, `watch`, `at_risk` (as `customer.health_changed`) |
| `health_signals` | jsonb | yes |  |  | snapshot used for the score, section 3.2.2 |
| `health_computed_at` | timestamptz | yes |  |  |  |
| `open_issue_count` | int | no | 0 |  | denormalised, eventually consistent (reconciled nightly) |
| `breached_open_count` | int | no | 0 |  | open issues with a breached SLA timer |
| `last_activity_at` | timestamptz | yes |  |  | last external comment/ticket/request |
| `merged_into_customer_id` | uuid | yes |  | FK -&gt; `customers`.id | set when merged away (row stays for 7+ days, then archived) |
| `origin` | text | no | 'native' |  | `native`, `imported`, `synced` (11 section 6.3) |
| `origin_source` | text | yes |  |  | `csv`, `salesforce`, ... |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id | FK `import_jobs` |
| `version` | int | no | 1 |  | optimistic concurrency |
| `archived_at` | timestamptz | yes |  |  |  |
| `deleted_at` | timestamptz | yes |  |  | soft delete, purge after 30 days |
| `search` | tsvector | no | generated |  | `to_tsvector('simple', name |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `no_external_translation` | boolean | no | false |  | added by patch/request text |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, slug) WHERE deleted_at is null
- **Unique** (workspace_id, lower(name)) WHERE deleted_at is null and merged_into_customer_id is null
- **tenant composite FK**: (workspace_id, hide_label_id) -> `labels`(workspace_id, id)
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, logo_file_id) -> `files`(workspace_id, id)
- **tenant composite FK**: (workspace_id, merged_into_customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, sla_policy_id) -> `sla_policies`(workspace_id, id)
- **tenant composite FK**: (workspace_id, tier_id) -> `customer_tiers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, organization_id) -> `workspace_organizations`(workspace_id, organization_id)
- **FK**: (owner_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, tier_id | deleted_at is null |  | customers list filter by tier |
|  | workspace_id, owner_id | deleted_at is null |  | "my accounts" |
|  | workspace_id, arr_base_cents desc nulls last, id | deleted_at is null |  | sort by revenue in the workspace currency (keyset; replaces the `arr_cents` index, F14 R-F14-1: mixed currenc… |
|  | workspace_id, lower(name), id | deleted_at is null and merged_into_customer_id is null |  | default list order by name (F14 R-F14-2) |
|  | workspace_id, status, id | deleted_at is null |  | status filter (F14 R-F14-2) |
|  | workspace_id, last_activity_at desc nulls last, id |  |  | sort by last activity |
|  | workspace_id, open_issue_count desc, id |  |  | sort by open tickets |
|  | workspace_id, health_score, id |  |  | sort/filter by health |
| ix_customers_hide_label_id | workspace_id, hide_label_id | hide_label_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (labels) |
| ix_customers_import_job_id | workspace_id, import_job_id | import_job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (import_jobs) |
| ix_customers_logo_file_id | workspace_id, logo_file_id | logo_file_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (files) |
| ix_customers_merged_into_customer_id | workspace_id, merged_into_customer_id | merged_into_customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |
| ix_customers_organization_id | workspace_id, organization_id | organization_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_organizations) |
| ix_customers_sla_policy_id | workspace_id, sla_policy_id | sla_policy_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (sla_policies) |

- RLS: **tenant-custom** - RLS: standard
- Events: `customer.created`, `customer.updated`, `customer.deleted`, `customer.merged`, `customer.merge_reverted`, `customer.tier_changed`, `customer.owner_changed`, `customer.health_changed`, `customer.contract_updated`, `customer.sla_binding_changed`, `customer.visibility_changed`, `customer.merge_finalized`
- Permission atoms: `customer.read`, `customer.org.read`, `customer.create`, `customer.edit`, `customer.delete`, `customer.merge`, `customer.financial.read`, `customer.financial.edit`, `customer.visibility.manage`, `customer.import`
- JSONB columns: `description_json`, `visibility_filter`, `health_signals`
- Referenced by (20): `csat_responses`, `csat_surveys`, `customer_contacts`, `customer_domains`, `customer_merges`, `customer_notes`, `customer_projects`, `customer_request_issues`, `customer_requests`, `customers`, `documents`, `domain_join_rules`, `glossaries`, `groups`, `invitations`, `issue_shares`, `issues`, `share_links` ...
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customer_health_configs`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#33-customer_health_configs) (line 218, section 3.3)

**Purpose.** one row per workspace; weights, windows, band thresholds.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  | UK | standard column (macro) |
| `is_enabled` | boolean | no | false |  | off by default (no badge) |
| `window_days` | smallint | no | 90 |  | `check between 7 and 365` |
| `weights` | jsonb | no | default below |  | schema below |
| `bands` | jsonb | no | {"healthy_min":70,"watch_min":40} |  | score &gt;= healthy_min good; &gt;= watch_min watch; else at_risk |
| `signal_params` | jsonb | no | default below |  | admin-tunable normalisation constants per signal (F14 R-F14-7) |
| `recompute_cron` | text | no | '0 3 ' |  | UTC cron for nightly job; event-driven recompute is debounced 10 min |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id)

- RLS: **tenant**
- Retention: none
- Events: `customer_health_config.updated`
- Permission atoms: `customer.health.manage`
- JSONB columns: `weights`, `bands`, `signal_params`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customer_domains`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#34-customer_domains) (line 236, section 3.4)

**Purpose.** email domains owned by a customer, used **only** to resolve an inbound sender to a customer (email channel, step 6 of the pipeline in 6.4) and to pre-fill contacts. **Auto-join of users is not stored here** (R14): self-signup and domain auto-join are administered exclusively in 01 `domain_join_rules` (`member_type='customer'`, `customer_id`, `role_id`, `requires_approval`).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `customer_id` | uuid | no |  | FK -&gt; `customers`.id | FK `customers` |
| `domain` | citext | no |  |  | lower-case, no `@`, check `domain ~ '^[a-z0-9.-]+\.[a-z]{2,}$'`; free-mail domains (gmail.com ...) rejected by service using the same deny-list as 01 |
| `create_contacts_from_email` | boolean | no | true |  | unknown sender on this domain creates a contact (and a stub user, R9) on inbound email |
| `verified_at` | timestamptz | yes |  |  | domain ownership proof (DNS TXT or staff attestation `verified_by_id`) |
| `verified_by_id` | uuid | yes |  | FK -&gt; `users`.id? | staff user attesting without DNS, `users(id)` |
| `verification_token` | text | yes |  |  | DNS TXT value, cleared when verified |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, domain)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **FK (inferred)**: (verified_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | customer_id |  |  |  |

- RLS: **tenant**
- Retention: hard delete on remove (audited)
- Events: `customer_domain.added`, `customer_domain.removed`, `customer_domain.verified`
- Permission atoms: `customer.domain.manage`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customer_contacts`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#35-customer_contacts) (line 252, section 3.5)

**Purpose.** people of a customer. **A contact belongs to exactly one organisation** (interview answer D-sd-1; unique `(workspace_id, user_id)` on contacts).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `customer_id` | uuid | no |  | FK -&gt; `customers`.id, UK | FK `customers` |
| `user_id` | uuid | yes |  | FK -&gt; `users`.id | FK `users(id)`; null until the contact has an account or a stub (`users.status='stub'`, R9; stub members are `member_type='customer'` and never count as seats) |
| `email` | citext | no |  |  | primary email; equals `users.email` when linked |
| `name` | text | yes |  |  |  |
| `title` | text | yes |  |  | job title |
| `phone` | text | yes |  |  |  |
| `is_primary` | boolean | no | false |  | main contact; at most one per customer |
| `is_billing_contact` | boolean | no | false |  | informational |
| `locale` | text | yes |  | FK -&gt; `languages`.code | FK `languages(code)`; used for CSAT/email language |
| `source` | text | no | 'manual' |  | `manual`, `invite`, `email`, `import`, `auto_join`, `crm` |
| `status` | text | no | 'active' |  | `active`, `invited`, `disabled` |
| `last_seen_at` | timestamptz | yes |  |  | last ticket activity |
| `invited_at` | timestamptz | yes |  |  | when the latest invitation was sent ("invited, resend" state; F14 R-F14-9) |
| `invitation_id` | uuid | yes |  |  | id of 01's `invitations` row of that invitation; **no FK** (01 `invitations` is not a tenant parent for contacts) |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, user_id)
- **Unique** (workspace_id, customer_id, lower(email)) WHERE archived_at is null
- **Unique** (workspace_id, user_id) WHERE user_id is not null and archived_at is null
- **Unique** (customer_id) WHERE is_primary and archived_at is null
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **FK**: (user_id) -> `users`(id)
- **FK**: (locale) -> `languages`(code)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, lower(email) |  |  | (inbound sender resolution: contact by email across customers) |
|  | customer_id | archived_at is null |  | (contacts tab) |
|  | user_id |  |  | trigram on `email, name` (picker) |

- RLS: **tenant**
- Retention: archive on removal; email retained for ticket history; hard purge only with workspace purge (user erasure not requested)
- Events: `customer.contact_added`, `customer.contact_updated`, `customer.contact_removed`
- Permission atoms: `customer.contact.manage`, `customer.org.member.manage`, `customer.read`
- Referenced by (3): `customer_requests`, `issue_email_participants`, `issues`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customer_requests`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#36-customer_requests) (line 278, section 3.6)

**Purpose.** captured feedback/needs ("Requests" tab).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `customer_id` | uuid | no |  | FK -&gt; `customers`.id | FK `customers` |
| `contact_id` | uuid | yes |  | FK -&gt; `customer_contacts`.id | FK `customer_contacts` |
| `source` | text | no | 'manual' |  | `manual`, `email`, `call`, `slack`, `api`, `portal`, `import` |
| `source_ref` | text | yes |  |  | URL or external id (Slack permalink, email message id) |
| `source_email_message_id` | uuid | yes |  | FK -&gt; `email_messages`.id | FK `email_messages` when created from an email (added by migration 9) |
| `title` | text | yes |  |  | optional short summary, max 200 |
| `body_json` | jsonb | no |  |  | rich text (ADR-007) |
| `body_text` | text | no |  |  | derived |
| `state` | text | no | 'open' |  | `open`, `addressed`, `declined` |
| `needs_priority` | smallint | yes |  |  | 0-4 how important to the customer (not issue priority) |
| `created_by_type` | text | no | 'user' |  | `user`, `rule`, `app`, `import`, `system` |
| `created_by_id` | uuid | yes |  |  |  |
| `origin` | text | no | 'native' |  | as customers |
| `external_ref` | text | yes |  |  | CRM id (also in `external_refs`) |
| `search` | tsvector | no | generated |  | on `title`, `body_text` |
| `archived_at` | timestamptz | yes |  |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, contact_id) -> `customer_contacts`(workspace_id, id)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, source_email_message_id) -> `email_messages`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) -> `users`, `rules`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | customer_id, created_at desc, id desc | deleted_at is null |  | (Requests tab keyset) |
|  | workspace_id, state, created_at desc |  |  | (global requests list); GIN `search` |
|  | contact_id |  |  |  |
|  | source_email_message_id |  |  |  |

- RLS: **tenant**
- Retention: soft delete, purge 30 days
- soft delete, purge 30 days
- Events: `customer_request.created`, `customer_request.updated`, `customer_request.deleted`, `customer_request.linked`, `customer_request.unlinked`
- Permission atoms: `customer_request.read`, `customer_request.create`, `customer_request.edit`, `customer_request.delete`, `customer_request.link`
- JSONB columns: `body_json`
- Referenced by (1): `customer_request_issues`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customer_request_issues`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#37-customer_request_issues) (line 305, section 3.7)

**Purpose.** many-to-many request to issue; source of the demand rollup.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `request_id` | uuid | no |  | PK, FK -&gt; `customer_requests`.id | FK `customer_requests` |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | FK `issues` |
| `customer_id` | uuid | no |  | FK -&gt; `customers`.id | denormalised from the request (needed for distinct-customer counts and merge) |
| `linked_by_id` | uuid | yes |  | FK -&gt; `users`.id? | `users(id)` |
| `linked_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `request_id`, `issue_id`
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **tenant composite FK**: (workspace_id, request_id) -> `customer_requests`(workspace_id, id)
- **FK (inferred)**: (linked_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, issue_id |  |  | (demand recompute, "requests on this issue") |
|  | workspace_id, customer_id, issue_id |  |  | (customer's linked issues; distinct customer counts) |

- RLS: **tenant**
- Retention: cascade on request hard purge
- Events: `customer_request.linked`, `customer_request.unlinked`
- Permission atoms: `customer_request.link`, `issue.update`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customer_notes`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#38-customer_notes) (line 320, section 3.8)

**Purpose.** internal notes on an account.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `customer_id` | uuid | no |  | FK -&gt; `customers`.id | FK `customers` |
| `author_id` | uuid | no |  |  | `users(id)` |
| `body_json` | jsonb | no |  |  | rich text + derived |
| `body_text` | text | no |  |  | rich text + derived |
| `is_pinned` | boolean | no | false |  | pinned notes show in the customer context panel |
| `edited_at` | timestamptz | yes |  |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | customer_id, is_pinned desc, created_at desc, id desc | deleted_at is null |  |  |

- RLS: **tenant**
- Retention: soft delete, purge 30 days
- soft delete, purge 30 days
- Events: `customer.note_added`, `customer.note_updated`, `customer.note_deleted`
- Permission atoms: `customer.read`, `customer.note.manage`
- JSONB columns: `body_json`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customer_merges`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#39-customer_merges-and-310-customer_merge_items) (line 337, section 3.9)

**Purpose.** Indexes: `(workspace_id, state, undo_until)` (finalise job); `(target_customer_id)`; `(source_customer_id)`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `source_customer_id` | uuid | no |  | FK -&gt; `customers`.id, UK | merged away |
| `target_customer_id` | uuid | no |  | FK -&gt; `customers`.id | survives |
| `performed_by_id` | uuid | no |  | FK -&gt; `users`.id? | `users(id)` |
| `performed_at` | timestamptz | no | now() |  |  |
| `undo_until` | timestamptz | no | performed_at + interval '7 days' |  | set by service from workspace setting (default 7 days, max 30) |
| `state` | text | no | 'running' |  | `running` (job in progress, row exists from the first batch), `merged`, `undoing`, `undone` (event `customer.merge_reverted`), `finalized`, `failed` (F14 R-F14-3) |
| `error` | text | yes |  |  | failure detail when `state='failed'` |
| `progress` | jsonb | no | '{}' |  | `{"v":1,"by_entity":{"contact":{"total":12,"done":12}}}`, updated per batch |
| `undone_at` | timestamptz | yes |  |  |  |
| `undone_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `source_snapshot` | jsonb | no |  |  | the source row as it was (fields, visibility, tier, owner) so undo restores it exactly; schema `{"schema_version":1,"customer":{...columns...},"domains":[{"id","domain"}],"counts":{"contacts":12,"iss… |
| `field_choices` | jsonb | yes |  |  | which target fields were overwritten by source values during merge, `{"tier_id":"source"}` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (source_customer_id) WHERE state in
- **Unique** (source_customer_id) where state in ('ru…, 'merged', 'undoing')
- **tenant composite FK**: (workspace_id, source_customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, target_customer_id) -> `customers`(workspace_id, id)
- **FK (inferred)**: (performed_by_id) -> `users`(id)
- **FK (inferred)**: (undone_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, state, undo_until |  |  | (finalise job) |
|  | target_customer_id |  |  |  |
|  | source_customer_id |  |  |  |

- RLS: **tenant**
- JSONB columns: `progress`, `source_snapshot`, `field_choices`
- Referenced by (1): `customer_merge_items`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customer_merge_items`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#39-customer_merges-and-310-customer_merge_items) (line 356, section 3.9)

**Purpose.** `; `workspace_id` + composite FK to `customer_merges`):

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `merge_id` | uuid | no |  | PK |  |
| `entity_type` | text | no |  | PK | `contact`, `domain`, `request`, `note`, `issue_reporter` (`issues.customer_id`), `member` (`workspace_members.customer_id`), `join_rule` (`domain_join_rules.customer_id`), `role_assignment`, `request… |
| `entity_id` | uuid | no |  | PK | row moved |

- **PK** (documented): `merge_id`, `entity_type`, `entity_id`
- **Polymorphic ref**: (`entity_type`, `entity_id`) -> `role_assignments`, `issue_shares`, `customer_projects`, `csat_surveys`, `external_refs`, `csat_responses`

- RLS: **none**
- Retention: `customer_merges` kept 1 year (audit), items purged on finalize.
- Events: `customer.merged`, `customer.merge_reverted`, `customer.merge_finalized`, `customer.merge_failed`, `workspace_members.customer_id`, `domain_join_rules.customer_id`
- Permission atoms: `customer.merge`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `customer_projects`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#312-customer_projects) (line 371, section 3.12)

**Purpose.** links a customer organisation to a project ("Projects linked" tab of the customer page; optional per-organisation roadmap shares).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `customer_id` | uuid | no |  | FK -&gt; `customers`.id | composite FK `(workspace_id, customer_id) -&gt; customers(workspace_id, id)` |
| `project_id` | uuid | no |  | FK -&gt; `projects`.id | composite FK `(workspace_id, project_id) -&gt; projects(workspace_id, id)` (04) |
| `linked_by_id` | uuid | yes |  | FK -&gt; `users`.id? | `users(id)` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, customer_id, project_id)
- **Unique** (customer page tab)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **FK (inferred)**: (linked_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, project_id |  |  | (project &gt; customers chip, merge repoint) |

- RLS: **tenant**
- Retention: hard delete on unlink or customer purge
- Events: `customer.project_linked`, `customer.project_unlinked`
- Permission atoms: `customer.edit`, `customer.read`, `project.read`
- Diagram: [Customers, contacts, requests](../er/05-service-desk-customers.md)

### `calendars`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#42-calendars) (line 388, section 4.2)

**Purpose.** Constraints: partial unique `(workspace_id) where is_default and archived_at is null`; `unique (workspace_id, lower(name)) where archived_at is null`; a non-24x7 calendar needs at least one hours row (service check; deferred constraint trigger `calendar_has_hours`).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  | UK | standard column (macro) |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `time_zone` | text | no |  |  | IANA name (`Europe/Berlin`), validated against tzdata |
| `is_24x7` | boolean | no | false |  | when true `calendar_hours` rows are ignored (and forbidden by check in service); wall-clock arithmetic in UTC |
| `is_default` | boolean | no | false |  | workspace default; **the single source of business hours (R10)**: 03 `workspace_regional.business_hours` is dropped and the regional editor reads and writes this calendar through this domain's API |
| `version` | int | no | 1 |  | bumped on any change to hours/holidays (cache key) |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id) WHERE is_default and archived_at is null
- **Unique** (workspace_id, lower(name)) WHERE archived_at is null
- **Unique** (workspace_id, id)

- RLS: **tenant**
- Events: `sla_calendar.created`, `sla_calendar.updated`, `sla_calendar.deleted`
- Permission atoms: `sla.calendar.manage`, `workspace.regional.manage`, `sla.calendars.max`, `workspace_regional.timezone`
- Referenced by (5): `calendar_hours`, `customer_tiers`, `holidays`, `issue_sla`, `sla_calendar_assignments`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `calendar_hours`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#43-calendar_hours) (line 402, section 4.3)

**Purpose.** Weekly pattern; several intervals per day allowed (lunch break).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `calendar_id` | uuid | no |  | FK -&gt; `calendars`.id | FK `calendars` ON DELETE CASCADE |
| `weekday` | smallint | no |  |  | ISO 1=Mon..7=Sun |
| `start_minute` | smallint | no |  |  | local minutes since midnight, 0..1439 |
| `end_minute` | smallint | no |  |  | 1..1440, `&gt; start_minute` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, calendar_id) -> `calendars`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | calendar_id, weekday, start_minute |  |  | (calendar load) |

- RLS: **tenant**
- Retention: cascade
- Events: `sla_calendar.updated`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `holidays`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#44-holidays) (line 414, section 4.4)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `calendar_id` | uuid | no |  | FK -&gt; `calendars`.id | FK `calendars` ON DELETE CASCADE |
| `holiday_date` | date | no |  |  | local date in the calendar's time zone |
| `name` | text | no |  |  |  |
| `kind` | text | no | 'closed' |  | `closed` (no working time) or `reduced` (use `hours`) |
| `hours` | jsonb | yes |  |  | required when `reduced`: `{"schema_version":1,"intervals":[{"start_minute":540,"end_minute":780}]}` |
| `source` | text | no | 'manual' |  | `manual`, `ics`, `preset` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (calendar_id, holiday_date)
- **tenant composite FK**: (workspace_id, calendar_id) -> `calendars`(workspace_id, id) ON DELETE CASCADE
- **CHECK** `(kind='reduced') = (hours is not null)`

- RLS: **tenant**
- Retention: past holidays older than 5 years pruned
- Events: `sla_holiday.added`, `sla_holiday.removed`
- JSONB columns: `hours`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `sla_calendar_assignments`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#45-sla_calendar_assignments) (line 426, section 4.5)

**Purpose.** which calendar a team (or workspace) uses.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | null = workspace-level assignment (equivalent to `is_default`, kept for symmetry only when no default exists; resolver prefers `calendars.is_default`) |
| `calendar_id` | uuid | no |  | FK -&gt; `calendars`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, team_id)
- **tenant composite FK**: (workspace_id, calendar_id) -> `calendars`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_sla_calendar_assignments_calendar_id | workspace_id, calendar_id |  |  | FK support: parent delete check and the children list of the parent (calendars) |

- RLS: **tenant**
- Events: `sla_calendar.assigned`
- Permission atoms: `sla.calendar.manage`, `team.settings.servicedesk.edit`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `sla_policies`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#46-sla_policies) (line 436, section 4.6)

**Purpose.** Header; content is in versions.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | null = workspace-wide policy usable by any team; set = team policy |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `is_enabled` | boolean | no | true |  | disabled policies are skipped by resolution; running timers keep their version |
| `is_default` | boolean | no | false |  | fallback for its scope (team or workspace) |
| `current_version_id` | uuid | yes |  | FK -&gt; `sla_policy_versions`.id | FK `sla_policy_versions` (deferrable initially deferred) |
| `version` | int | no | 1 |  | optimistic concurrency of the header (API `expected_version`); bumped on header edit and on publish. Not the content number, which is `sla_policy_versions.version` (the API names it `content_version`… |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, team_id)
- **Unique** (workspace_id, team_id, lower(name))
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, current_version_id) -> `sla_policy_versions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id | archived_at is null and is_enabled |  |  |
| ix_sla_policies_current_version_id | workspace_id, current_version_id | current_version_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (sla_policy_versions) |

- RLS: **tenant**
- Events: `sla_policy.created`, `sla_policy.updated`, `sla_policy.archived`, `sla_policy.recalculation_requested`
- Permission atoms: `sla.policy.manage`, `sla.escalation.manage`, `sla.recalculate`, `sla.policies.max`
- Referenced by (6): `customer_tiers`, `customers`, `issue_sla`, `sla_applicability_rules`, `sla_policy_versions`, `team_issue_types`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `sla_policy_versions`

domain `service-desk` · scope **tenant** · tags: `append-only`  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#47-sla_policy_versions) (line 453, section 4.7)

**Purpose.** Immutable once created (service enforces; DB trigger `forbid_update` rejects updates except `is_current`-style pointer on the header).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `policy_id` | uuid | no |  | FK -&gt; `sla_policies`.id | FK `sla_policies` |
| `version` | int | no |  |  | 1.. per policy; `unique (policy_id, version)` |
| `reopen_behavior` | text | no | 'resume' |  | `resume` (resolution timer continues, time between resolve and reopen is not counted) or `restart` (new timer from reopen); D-sd-3 |
| `skip_first_response_if_staff_created` | boolean | no | true |  | tickets created by an internal member without a customer message start no first-response timer |
| `count_automated_replies` | boolean | no | false |  | auto-replies/rule-posted comments do not stop first-response |
| `escalate_when_paused` | boolean | no | false |  | reserved; steps never fire while paused (kept false and rejected if true in v1) |
| `change_note` | text | yes |  |  |  |
| `created_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, policy_id) -> `sla_policies`(workspace_id, id)
- **FK (inferred)**: (created_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_sla_policy_versions_policy_id | workspace_id, policy_id |  |  | FK support: parent delete check and the children list of the parent (sla_policies) |

- RLS: **tenant**
- Retention: versions referenced by any `issue_sla` are never deleted; unreferenced old versions may be pruned after 1 year. "Recalculate open tickets" (optional per change, default offered yes with preview count): job `sla.rebase_policy` re…
- Events: `sla_policy.updated`, `sla_policy.recalculation_requested`
- Referenced by (5): `issue_sla`, `sla_escalation_steps`, `sla_pause_rules`, `sla_policies`, `sla_targets`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `sla_targets`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#48-sla_targets) (line 470, section 4.8)

**Purpose.** Constraints: `unique (policy_version_id, priority, issue_type_id) nulls not distinct`; checks on modes and positive seconds; at least one of the three durations not null; `first_response_s &lt;= resolution_s` when both set (warning only in UI, check in service).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `policy_version_id` | uuid | no |  | FK -&gt; `sla_policy_versions`.id | FK `sla_policy_versions` |
| `priority` | smallint | no |  |  | 0..4 (0 none) |
| `issue_type_id` | uuid | yes |  | FK -&gt; `issue_types`.id | FK `issue_types`; null = all types; set = override for that type |
| `triage_s` | int | yes |  |  | null = no triage timer; check `&gt; 0` |
| `triage_mode` | text | no | 'business' |  | `business` or `calendar` |
| `first_response_s` | int | yes |  |  | null = no first-response timer |
| `first_response_mode` | text | no | 'business' |  |  |
| `resolution_s` | int | yes |  |  | null = no resolution timer |
| `resolution_mode` | text | no | 'business' |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (policy_version_id, priority, issue_type_id)
- **tenant composite FK**: (workspace_id, issue_type_id) -> `issue_types`(workspace_id, id)
- **tenant composite FK**: (workspace_id, policy_version_id) -> `sla_policy_versions`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_sla_targets_issue_type_id | workspace_id, issue_type_id | issue_type_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (issue_types) |

- RLS: **tenant**
- Events: `sla_policy.updated`
- Permission atoms: `sla.policy.manage`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `sla_applicability_rules`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#49-sla_applicability_rules) (line 488, section 4.9)

**Purpose.** ordered rules choosing a policy for an issue (admin-sla "Applicability").

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | null = workspace-level list (evaluated after the team's list) |
| `sort_key` | text | no |  |  | order within `(workspace, team)` |
| `name` | text | no |  |  |  |
| `filter` | jsonb | no |  |  | filter AST wrapper `{"schema_version":1,"filter":{...}}`; fields: issue type, customer tier (`customer.tier.key`), labels, team, `channel`, priority, customer, custom fields |
| `policy_id` | uuid | no |  | FK -&gt; `sla_policies`.id | FK `sla_policies` (policy team must be null or equal this rule's team) |
| `is_enabled` | boolean | no | true |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, policy_id) -> `sla_policies`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, sort_key | is_enabled |  | (resolution loads the list into memory, cached by `max(updated_at)`) |
| ix_sla_applicability_rules_policy_id | workspace_id, policy_id |  |  | FK support: parent delete check and the children list of the parent (sla_policies) |

- RLS: **tenant**
- Events: `sla_applicability.updated`
- Permission atoms: `sla.policy.manage`
- JSONB columns: `filter`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `sla_pause_rules`

domain `service-desk` · scope **tenant** · tags: `append-only`  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#410-sla_pause_rules) (line 512, section 4.10)

**Purpose.** Authoritative pause definition (R3). **03 drops `statuses.pauses_sla`**; the workflow editor's "pauses SLA" toggle, the blueprint seeds and the SLA policy editor all read and write this table.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `scope` | text | no | 'policy_version' |  | `workspace`, `policy_version` |
| `policy_version_id` | uuid | yes |  | FK -&gt; `sla_policy_versions`.id | FK `sla_policy_versions`; required iff `scope='policy_version'` |
| `kind` | text | no |  |  | `status` or `filter` |
| `status_id` | uuid | yes |  | FK -&gt; `statuses`.id | composite FK `statuses(workspace_id,id)` (03); required when `kind='status'` (e.g. "Waiting on customer") |
| `filter` | jsonb | yes |  |  | required when `kind='filter'` (only allowed for `scope='policy_version'`); wrapper AST `{"schema_version":1,"filter":{...}}`, e.g. label `pending-third-party`; evaluated on the issue snapshot |
| `applies_to` | text | no | 'resolution' |  | `all`, `first_response`, `resolution`, `triage` (default: only resolution; first response keeps running while waiting) |
| `reason_key` | text | no |  |  | `waiting_on_customer`, `waiting_on_third_party`, `custom`; plus `reason_label` shown in the log |
| `reason_label` | text | yes |  |  | free text for `custom` |
| `position` | smallint | no | 0 |  |  |
| `is_enabled` | boolean | no | true |  | workspace-scope rules are toggled, not deleted |
| `source` | text | no | 'policy' |  | `workflow_editor`, `blueprint`, `policy`; informational (who created it) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, status_id, applies_to) WHERE scope='workspace'
- **tenant composite FK**: (workspace_id, policy_version_id) -> `sla_policy_versions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, status_id) -> `statuses`(workspace_id, id)
- **CHECK** `(scope='policy_version') = (policy_version_id is not null)`
- **CHECK** `(kind='status') = (status_id is not null) and (kind='filter') = (filter is not null)`
- **CHECK** `scope='policy_version' or kind='status'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | policy_version_id | scope='policy_version' |  |  |
|  | workspace_id, status_id | scope='workspace' and is_enabled |  | (evaluation on status change loads these per issue's status) |

- RLS: **tenant**
- Events: `sla_pause_rule.updated`, `issue_sla.paused`
- Permission atoms: `sla.policy.manage`, `sla.manage`, `status.updated`
- JSONB columns: `filter`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `sla_escalation_steps`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#411-sla_escalation_steps) (line 539, section 4.11)

**Purpose.** Constraints: `check ((trigger_kind='percent') = (percent is not null) and (trigger_kind='after_breach') = (offset_s is not null))`; `unique (policy_version_id, metric, trigger_kind, percent, offset_s) nulls not distinct`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `policy_version_id` | uuid | no |  |  | FK |
| `metric` | text | no |  |  | `first_response`, `resolution`, `triage` |
| `trigger_kind` | text | no |  |  | `percent` (of effective target consumed) or `after_breach` |
| `percent` | smallint | yes |  |  | 1..99 for `percent` (breach itself = the implicit step at 100, see below) |
| `offset_s` | int | yes |  |  | seconds after breach for `after_breach`, measured in the timer's own mode, `&gt; 0` |
| `webhook_event` | text | yes |  |  | `high_risk` (step firing emits `issue_sla.at_risk`, webhook `IssueSLA/high_risk`), or null (step emits `issue_sla.escalation_triggered`) |
| `actions` | jsonb | no | '[]' |  | list of rule-engine actions, schema below |
| `position` | smallint | no | 0 |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (policy_version_id, metric, trigger_kind, percent, offset_s)
- **CHECK** `(trigger_kind='percent') = (percent is not null) and (trigger_kind='after_breach') = (offset_s is not null)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | policy_version_id, metric, position |  |  |  |

- RLS: **tenant**
- Events: `sla_policy.updated`, `issue_sla.at_risk`, `issue_sla.escalation_triggered`, `issue_sla.breached`
- Permission atoms: `sla.escalation.manage`
- JSONB columns: `actions`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `issue_sla`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#412-issue_sla) (line 565, section 4.12)

**Purpose.** the per-issue timer; the only high-volume table of the SLA engine (up to 3 rows per issue, normally 2: 2M-3M rows at 1M issues).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | FK `issues` ON DELETE CASCADE |
| `metric` | text | no |  |  | `first_response`, `resolution`, `triage` |
| `policy_id` | uuid | no |  | FK -&gt; `sla_policies`.id | FK `sla_policies` |
| `policy_version_id` | uuid | no |  | FK -&gt; `sla_policy_versions`.id | FK `sla_policy_versions` |
| `calendar_id` | uuid | no |  | FK -&gt; `calendars`.id | FK `calendars`; frozen at start (D-sd-7) |
| `calendar_version` | int | no |  |  | calendar version used for the last computation |
| `time_mode` | text | no |  |  | `business` or `calendar` (from target) |
| `target_s` | int | no |  |  | effective target seconds from `sla_targets` at last (re)resolve |
| `extension_s` | int | no | 0 |  | added by overrides (`extend`), may be negative via `reduce`; `target_s + extension_s &gt; 0` |
| `started_at` | timestamptz | no |  |  | clock start (issue creation, or reopen restart/reset) |
| `paused_since` | timestamptz | yes |  |  | non-null while paused |
| `paused_total_s` | int | no | 0 |  | SLA-seconds (in this timer's `time_mode` and calendar) spent paused before `paused_since` |
| `due_at` | timestamptz | yes |  |  | materialised breach instant `Advance(started_at, target_s + extension_s + paused_total_s)`; while paused it holds the value as if resumed now is NOT used: it keeps the last running value (stale by de… |
| `state` | text | no | 'running' |  | `running`, `paused`, `met` (stop condition reached before or after breach), `stopped` (override stop / no longer applicable; event `issue_sla.stopped` reasons `deleted`, `canceled`, `override`, `poli… |
| `breached_at` | timestamptz | yes |  |  | the true breach instant (`due_at` at the time), not the detection time; stays set even if later met |
| `stopped_at` | timestamptz | yes |  |  | when `met`/`stopped` |
| `elapsed_s` | int | yes |  |  | SLA-seconds consumed at stop = `Work(started_at, stopped_at) - paused_total_s` (reports) |
| `next_check_at` | timestamptz | yes |  |  | earliest unfired escalation step or breach instant; null when paused/stopped/met |
| `fired_step_ids` | uuid[] | no | '{}' |  | steps already executed for this `started_at` epoch |
| `epoch` | int | no | 1 |  | incremented by `reset`/`restart`; part of event idempotency keys |
| `recomputed_at` | timestamptz | no | now() |  |  |
| `version` | int | no | 1 |  | bumped by every engine or override write; guard for override `expected_version` and for the recompute guard in events.md (F15 Q-F15-1) |
| `stop_reason` | text | yes |  |  | set when `state` is `met` or `stopped`; check in `first_reply`, `completed`, `triage_accepted`, `triage_left`, `canceled`, `deleted`, `override`, `policy_detached`, `triage_declined`; UI label, repor… |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `is_cancelled` | boolean | no |  |  | added by patch/request text |

- **PK** (documented): `id`
- **Unique** (issue_id, metric)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, calendar_id) -> `calendars`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, policy_id) -> `sla_policies`(workspace_id, id)
- **tenant composite FK**: (workspace_id, policy_version_id) -> `sla_policy_versions`(workspace_id, id)
- **CHECK** `state &lt;&gt; 'paused' or paused_since is not null`
- **CHECK** `state in ('met','stopped') or stopped_at is null`
- **CHECK** `next_check_at is null or state = 'running'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | next_check_at | next_check_at is not null |  | scheduler (`state='running'` implied by check); this index only holds running timers, small |
|  | workspace_id, due_at | state = 'running' |  | "Breaching soon" slice for dashboards/widgets (also covered on issues by `sla_next_due_at`) |
|  | issue_id |  |  | via unique: issue SLA block, recompute |
|  | workspace_id, policy_version_id | state in ('running','paused') |  | rebase job and "recalculate open tickets" preview count |
|  | workspace_id, breached_at | breached_at is not null |  | breach reports |
|  | workspace_id, calendar_id | state in ('running','paused') |  | calendar change impact count |
|  | workspace_id, started_at |  |  |  |
|  | workspace_id, stopped_at | stopped_at is not null |  | 04's per-date recompute windows for `sla_stats_daily` (F15 Q-F15-4; created `CONCURRENTLY`) |
| ix_issue_sla_policy_id | workspace_id, policy_id |  |  | FK support: parent delete check and the children list of the parent (sla_policies) |

- RLS: **tenant-custom** - RLS: standard; the scheduler role is the only system-wide reader (7.6)
- Retention: lives with the issue; deleted with the issue; for archived issues rows stay
- Events: `issue_sla.set`, `issue_sla.paused`, `issue_sla.resumed`, `issue_sla.due_changed`, `issue_sla.at_risk`, `issue_sla.escalation_triggered`, `issue_sla.breached`, `issue_sla.met`, `issue_sla.stopped`, `issue_sla.overridden`
- Permission atoms: `sla.read`, `sla.override`, `sla.recalculate`, `sla.report.read`, `sla.calendars.max`
- Referenced by (2): `issue_sla_pauses`, `sla_overrides`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `issue_sla_pauses`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#413-issue_sla_pauses) (line 671, section 4.13)

**Purpose.** "pause reasons logged"; reports on time waiting on customer.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `issue_sla_id` | uuid | no |  | FK -&gt; `issue_sla`.id | FK `issue_sla` ON DELETE CASCADE |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | denormalised for issue-history queries |
| `paused_at` | timestamptz | no |  |  |  |
| `resumed_at` | timestamptz | yes |  |  | null while open |
| `reason_key` | text | no |  |  | from pause rule or `manual`; also `resolved` and `detached` for gap rows written on reopen-resume and on re-attach of a policy (F15 Q-F15-5) |
| `counted` | boolean | no |  |  | true; false for a pause that began after the breach (not subtracted from `paused_total_s`), so `paused_total_s` can be re-derived exactly when a calendar changes (F15 Q-F15-5, RULE-23/31 there) |
| `rule_id` | uuid | yes |  |  | `sla_pause_rules.id` that matched (no FK: version-scope rows may be pruned and workspace-scope rows may be deleted) |
| `status_id` | uuid | yes |  | FK -&gt; `statuses`.id | status at pause time |
| `work_s` | int | yes |  |  | SLA-seconds paused (set on resume) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_sla_id) -> `issue_sla`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, status_id) -> `statuses`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | issue_sla_id, paused_at |  |  |  |
|  | workspace_id, reason_key, paused_at |  |  | (reports); partial |
|  | issue_sla_id | resumed_at is null |  | (one open pause: enforced by partial unique) |
| ix_issue_sla_pauses_issue_id | workspace_id, issue_id |  |  | FK support: parent delete check and the children list of the parent (issues) |
| ix_issue_sla_pauses_status_id | workspace_id, status_id | status_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (statuses) |

- RLS: **tenant**
- Retention: with the issue; no separate expiry
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `sla_overrides`

domain `service-desk` · scope **tenant** · tags: `append-only`  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#414-sla_overrides) (line 688, section 4.14)

**Purpose.** Append-only log of manual interventions (audited, `sla.override`).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `issue_sla_id` | uuid | no |  |  | FK |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | denormalised |
| `action` | text | no |  |  | `extend`, `reduce`, `stop`, `reset`, `resume_stopped` |
| `delta_s` | int | yes |  |  | for `extend`/`reduce`, SLA-seconds, `&gt; 0` |
| `reason` | text | no |  |  | required, 5..1000 chars (check `length(trim(reason)) &gt;= 5`) |
| `actor_id` | uuid | no |  |  | `users(id)` |
| `before` | jsonb | no |  |  | `{state, due_at, target_s, extension_s, paused_total_s, breached_at}` snapshots |
| `after` | jsonb | no |  |  | `{state, due_at, target_s, extension_s, paused_total_s, breached_at}` snapshots |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | issue_id, created_at desc |  |  |  |
|  | workspace_id, created_at desc |  |  | (override audit report) |

- RLS: **tenant**
- Retention: 2 years (audit)
- Events: `issue_sla.overridden`, `issue_sla.due_changed`, `issue_sla.stopped`
- Permission atoms: `sla.override`
- JSONB columns: `before`, `after`
- Diagram: [SLA policies, calendars, timers](../er/05-service-desk-sla.md)

### `canned_response_categories`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#51-canned_response_categories) (line 708, section 5.1)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | jsonb | no |  |  | per-language names `{"en":"Billing","de":"Abrechnung"}`; at least the workspace default language |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | null = workspace-wide |
| `sort_key` | text | no |  |  |  |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, sort_key | archived_at is null |  |  |

- RLS: **tenant**
- Events: `canned_category.created`, `canned_category.updated`, `canned_category.deleted`
- Permission atoms: `canned.manage`
- JSONB columns: `name`
- Referenced by (1): `canned_responses`
- Diagram: [Canned responses, macros, CSAT](../er/05-service-desk-templates-csat.md)

### `canned_responses`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#52-canned_responses) (line 718, section 5.2)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `scope` | text | no |  |  | `workspace`, `team`, `personal` |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | required for `team` scope (check) |
| `owner_id` | uuid | yes |  |  | required for `personal`, creator for shared |
| `category_id` | uuid | yes |  | FK -&gt; `canned_response_categories`.id | FK `canned_response_categories` |
| `title` | text | no |  |  | picker label, max 120 |
| `shortcut` | text | yes |  |  | slash trigger without slash, `^[a-z0-9_-]{1,32}$`, e.g. `refund` for `/refund` |
| `default_language` | text | no |  | FK -&gt; `languages`.code | FK `languages(code)`; the translation row with this code must exist |
| `merge_fields` | text[] | no | '{}' |  | derived list of fields used (validation + preview) |
| `visibility` | text | no | 'external' |  | default visibility the composer sets: `external` or `internal` |
| `is_active` | boolean | no | true |  |  |
| `usage_count` | int | no | 0 |  | total, approximate (batched increments) |
| `last_used_at` | timestamptz | yes |  |  |  |
| `sort_key` | text | no |  |  |  |
| `version` | int | no | 1 |  |  |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, shortcut) WHERE scope='workspace' and shortcut is not null and archived_at is null
- **Unique** (workspace_id, team_id, shortcut) WHERE scope='team' ...
- **Unique** (workspace_id, owner_id, shortcut) WHERE scope='personal' ...
- **tenant composite FK**: (workspace_id, category_id) -> `canned_response_categories`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **FK**: (default_language) -> `languages`(code)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, scope, team_id, sort_key | archived_at is null and scope &lt;&gt; 'personal' |  | (shared library) |
|  | workspace_id, owner_id, sort_key | scope='personal' and archived_at is null |  | (my responses) |
|  | category_id |  |  |  |
|  | workspace_id, shortcut |  |  | picker slash lookup; trigram on `title` (picker search) |

- RLS: **tenant**
- Events: `canned_response.created`, `canned_response.updated`, `canned_response.deleted`, `canned_response.used`
- Permission atoms: `canned.read`, `canned.manage`, `comments.allow_canned`
- Referenced by (1): `canned_response_translations`
- Diagram: [Canned responses, macros, CSAT](../er/05-service-desk-templates-csat.md)

### `canned_response_translations`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#53-canned_response_translations) (line 741, section 5.3)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `canned_response_id` | uuid | no |  | PK, FK -&gt; `canned_responses`.id | FK ON DELETE CASCADE |
| `language_code` | text | no |  | PK, FK -&gt; `languages`.code | FK `languages(code)` |
| `subject` | text | yes |  |  | used when the reply is sent as email subject suffix/title (optional) |
| `body_json` | jsonb | no |  |  | rich text; merge fields as inline nodes `{"type":"smart_value","attrs":{"key":"customer.name","fallback":"there"}}` (ADR-007 schema extension registered here) |
| `body_text` | text | no |  |  | derived |
| `is_machine_translated` | boolean | no |  |  | default false; set when generated by translation service, marked in picker |

- **PK** (documented): `canned_response_id`, `language_code`
- **FK**: (canned_response_id) -> `canned_responses`(id)
- **FK**: (language_code) -> `languages`(code)

- RLS: **none**
- Events: `canned_response.updated`
- JSONB columns: `body_json`
- Diagram: [Canned responses, macros, CSAT](../er/05-service-desk-templates-csat.md)

### `macros`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#54-macros) (line 754, section 5.4)

**Purpose.** Constraints: same scope checks as canned responses; `unique (workspace_id, scope, team_id, owner_id, lower(name)) nulls not distinct where archived_at is null`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `scope` | text | no |  |  | `workspace`, `team`, `personal` |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id |  |
| `owner_id` | uuid | yes |  |  |  |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `actions` | jsonb | no |  |  | schema 5.4.1 |
| `shortcut` | text | yes |  |  | command palette alias |
| `is_active` | boolean | no | true |  |  |
| `is_valid` | boolean | no | true |  | false when a referenced status/label/user/canned response disappeared |
| `validation_errors` | jsonb | yes |  |  | `[{"index":2,"code":"status_not_found","ref":"0192.."}]` |
| `usage_count` | int | no | 0 |  | approximate total |
| `last_used_at` | timestamptz | yes |  |  |  |
| `sort_key` | text | no |  |  |  |
| `version` | int | no | 1 |  |  |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, scope, team_id, owner_id, lower(name))
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, is_valid | not is_valid |  | (admin attention list) |
| ix_macros_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant**
- Events: `macro.created`, `macro.updated`, `macro.deleted`, `macro.executed`
- Permission atoms: `macro.read`, `macro.run`, `macro.manage`
- JSONB columns: `actions`, `validation_errors`
- Diagram: [Canned responses, macros, CSAT](../er/05-service-desk-templates-csat.md)

### `template_usage_daily`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#55-template_usage_daily) (line 798, section 5.5)

**Purpose.** Usage stats without a row per use (no-std, rollup upsert `ON CONFLICT .. DO UPDATE SET uses = uses + EXCLUDED.uses`; incremented by a batched consumer of `macro.executed` and `canned_response.used`).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `entity_type` | text | no |  | PK | `canned_response`, `macro` |
| `entity_id` | uuid | no |  | PK |  |
| `day` | date | no |  | PK | UTC |
| `team_id` | uuid | yes |  |  | key column `team_key` (nil UUID if null) |
| `user_id` | uuid | no |  | PK | agent |
| `uses` | int | no |  |  |  |
| `csat_sum` | int | no |  |  | default 0; sum of scores of tickets resolved within 24 h after use (macro effectiveness), optional |
| `csat_count` | int | no |  |  | default 0 |
| `team_key` | text~ | no |  | PK | primary key column (named in PK list) |

- **PK** (documented): `workspace_id`, `entity_type`, `entity_id`, `day`, `team_key`, `user_id`
- **Polymorphic ref**: (`entity_type`, `entity_id`) -> `canned_responses`, `macros`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, entity_type, day |  |  |  |

- RLS: **tenant**
- Retention: 400 days
- Permission atoms: `canned.manage`, `macro.manage`
- Diagram: [Canned responses, macros, CSAT](../er/05-service-desk-templates-csat.md)

### `csat_survey_templates`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#56-csat_survey_templates) (line 815, section 5.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  |  |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | null = workspace template; teams pick via settings `csat.template_id` |
| `is_default` | boolean | no | false |  | one default per scope |
| `scale_max` | smallint | no | 5 |  | check `= 5` in v1 (1-5 stars) |
| `question` | jsonb | no |  |  | per language: `{"en":"How did we do on {{issue.key}}?"}`; merge fields as canned responses |
| `comment_prompt` | jsonb | yes |  |  | per language |
| `thanks_message` | jsonb | yes |  |  | per language |
| `allow_comment` | boolean | no | true |  |  |
| `comment_required_below` | smallint | yes |  |  | require comment when score is below this (e.g. 3) |
| `deliver_email` | boolean | no | true |  | email link delivery |
| `deliver_in_ticket` | boolean | no | true |  | prompt in the ticket for the customer |
| `expires_after_days` | smallint | no | 14 |  | survey link validity |
| `email_template_key` | text | no | 'csat_request' |  | key in branding email templates (03) |
| `version` | int | no | 1 |  |  |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id | archived_at is null |  |  |

- RLS: **tenant**
- Events: `csat_template.created`, `csat_template.updated`, `csat_template.archived`
- Permission atoms: `csat.manage`
- JSONB columns: `question`, `comment_prompt`, `thanks_message`
- Referenced by (1): `csat_surveys`
- Diagram: [Canned responses, macros, CSAT](../er/05-service-desk-templates-csat.md)

### `csat_surveys`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#57-csat_surveys) (line 837, section 5.7)

**Purpose.** One row per survey sent for a resolution.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id, UK | FK `issues` |
| `template_id` | uuid | no |  |  | FK; `template_version` int copied |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | denormalised |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | denormalised |
| `recipient_user_id` | uuid | yes |  | FK -&gt; `users`.id | requester (customer member) |
| `recipient_email` | citext | yes |  |  | for stub/contact without user |
| `agent_id` | uuid | yes |  |  | assignee/resolver at resolution time (reports per agent) |
| `language_code` | text | no |  | FK -&gt; `languages`.code | FK `languages(code)` used to render |
| `state` | text | no | 'scheduled' |  | `scheduled`, `sent`, `answered`, `expired`, `cancelled`, `skipped` |
| `skip_reason` | text | yes |  |  | catalog values `disabled`, `opted_out`, `recent` (min interval per contact), `reopened`; this file adds `no_recipient`, `suppressed_address`, `excluded_label` (payload amendment in the addenda) |
| `scheduled_at` | timestamptz | no |  |  | resolution time + delay |
| `sent_at` | timestamptz | yes |  |  |  |
| `answered_at` | timestamptz | yes |  |  |  |
| `expires_at` | timestamptz | no |  |  |  |
| `token_hash` | bytea | no |  | UK | SHA-256 of the link token; token format `&lt;workspace_short_id&gt;.&lt;32 random bytes base64url&gt;` shown only in the email |
| `delivery_email_message_id` | uuid | yes |  | FK -&gt; `email_messages`.id | FK `email_messages` |
| `in_ticket_shown_at` | timestamptz | yes |  |  | first time the in-ticket prompt was rendered |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (token_hash)
- **Unique** (issue_id, scheduled_at)
- **Unique** (issue_id) WHERE state in
- **Unique** (issue_id) where state in ('scheduled', 'sent')
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, delivery_email_message_id) -> `email_messages`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **FK**: (recipient_user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **FK**: (language_code) -> `languages`(code)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | scheduled_at | state='scheduled' |  | (sender job, system role) |
|  | workspace_id, issue_id |  |  |  |
|  | workspace_id, team_id, answered_at |  |  |  |
|  | workspace_id, recipient_user_id, sent_at desc |  |  | (interval rule) |
|  | expires_at | state='sent' |  |  |
| ix_csat_surveys_customer_id | workspace_id, customer_id | customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |
| ix_csat_surveys_delivery_email_message_id | workspace_id, delivery_email_message_id | delivery_email_message_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (email_messages) |

- RLS: **tenant**
- Retention: 2 years
- Events: `csat_survey.scheduled`, `csat_survey.sent`, `csat_survey.expired`, `csat_survey.skipped`
- Permission atoms: `csat.read`
- Referenced by (1): `csat_responses`
- Diagram: [Canned responses, macros, CSAT](../er/05-service-desk-templates-csat.md)

### `csat_responses`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#58-csat_responses) (line 864, section 5.8)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `survey_id` | uuid | no |  |  | FK, `unique` (one response per survey) |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | denormalised |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | denormalised from survey for reports |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | denormalised from survey for reports |
| `agent_id` | uuid | yes |  |  | denormalised from survey for reports |
| `score` | smallint | no |  |  | `check between 1 and 5` |
| `comment_text` | text | yes |  |  | max 4000, plain text |
| `source` | text | no |  |  | `email_link`, `in_ticket` |
| `language_code` | text | yes |  |  |  |
| `answered_by_id` | uuid | yes |  | FK -&gt; `users`.id | when answered in-ticket (authenticated) |
| `ip_hash` | bytea | yes |  |  | HMAC of IP for abuse analysis, not reversible |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **FK**: (answered_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, created_at desc |  |  | (CSAT results per team/period) |
|  | workspace_id, agent_id, created_at desc |  |  |  |
|  | workspace_id, customer_id, created_at desc |  |  | (health signal) |
|  | workspace_id, score, created_at |  |  |  |
|  | issue_id |  |  |  |

- RLS: **tenant**
- Retention: 2 years, then rolled up into per-month aggregates in a rollup-style job (aggregates retained 5 years)
- Events: `csat_response.submitted`, `csat.alert_below`
- Permission atoms: `csat.read`, `csat.respond`
- Diagram: [Canned responses, macros, CSAT](../er/05-service-desk-templates-csat.md)

### `email_domains`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#61-email_domains) (line 882, section 6.1)

**Purpose.** Custom sender domain verification (SPF/DKIM/DMARC).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `domain` | citext | no |  | UK | e.g. `support.acme.com` |
| `integration_id` | uuid | yes |  | FK -&gt; `integrations`.id | composite FK `integrations(workspace_id,id)` (06) with `type='email_sender'` (outbound provider whose identity is verified); null = instance default provider |
| `status` | text | no | 'pending' |  | `pending`, `verified`, `failed`, `disabled` |
| `spf_status` | text | no | 'unknown' |  | `unknown`, `pass`, `fail`, `missing` |
| `dkim_status` | text | no | 'unknown' |  | `unknown`, `pass`, `fail`, `missing` |
| `dmarc_status` | text | no | 'unknown' |  | `unknown`, `pass`, `fail`, `missing` |
| `dns_records` | jsonb | no |  |  | records the admin must create: `{"schema_version":1,"records":[{"type":"CNAME","name":"sel1._domainkey.support.acme.com","value":"...","purpose":"dkim","status":"pass"}]}` |
| `last_checked_at` | timestamptz | yes |  |  |  |
| `verified_at` | timestamptz | yes |  |  |  |
| `next_check_at` | timestamptz | yes |  |  | next DNS re-check instant, read by `tick-integrations` (15 min while `pending`, daily while `verified`; null for `failed`/`disabled`) (F16-R1) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (domain)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id |  |  | unique |
| UNIQUE | next_check_at | status in ('pending','verified') |  | (scheduler, F16-R1; the one cross-tenant index, read by the scheduler role only). Verification job `email.dom… |
| ix_email_domains_integration_id | workspace_id, integration_id | integration_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (integrations) |

- RLS: **tenant**
- Events: `email_domain.created`, `email_domain.removed`, `email_domain.verification_changed`
- Permission atoms: `email.domain.verify`, `email.custom_domains.max`
- JSONB columns: `dns_records`
- Referenced by (1): `email_addresses`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `intake_sources`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#62-intake_sources) (line 898, section 6.2)

**Purpose.** where tickets come from and what a new ticket looks like; email kind is complemented by `email_addresses`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `kind` | text | no |  |  | `email`, `form`, `slack`, `api` |
| `name` | text | no |  |  |  |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | FK `teams`; where tickets land |
| `issue_type_id` | uuid | yes |  | FK -&gt; `issue_types`.id | FK `issue_types`; null = team default type for service desk |
| `integration_id` | uuid | yes |  | FK -&gt; `integrations`.id | composite FK `integrations(workspace_id,id)` (06), required for `kind='slack'` (type `slack`); null for others (06 request accepted) |
| `template_id` | uuid | yes |  | FK -&gt; `issue_templates`.id | FK `issue_templates` (02) applied on creation |
| `default_priority` | smallint | yes |  |  | 0-4; null = template/team default |
| `default_assignee_id` | uuid | yes |  |  | null = team triage rules decide |
| `initial_status_id` | uuid | yes |  |  | null = team default (Triage when triage is on) |
| `default_visibility` | text | no | 'customer_shared' |  | tickets from this source: `customer_shared` or `internal` |
| `is_enabled` | boolean | no | true |  |  |
| `config` | jsonb | no | '{}' |  | kind-specific, schema 6.2.1 |
| `last_received_at` | timestamptz | yes |  |  | health display |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_type_id) -> `issue_types`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, template_id) -> `issue_templates`(workspace_id, id)
- **CHECK** `'email', 'form', 'slack', 'api': the values of 'issues.channel' fixed by R5; Teams intake is D-sd-15`
- **CHECK** `(kind='slack') = (integration_id is not null)`
- **CHECK** `kind &lt;&gt; 'email' or config = '{}'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id | archived_at is null |  |  |
|  | workspace_id, kind |  |  |  |
| ix_intake_sources_integration_id | workspace_id, integration_id | integration_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (integrations) |
| ix_intake_sources_issue_type_id | workspace_id, issue_type_id | issue_type_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (issue_types) |
| ix_intake_sources_template_id | workspace_id, template_id | template_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (issue_templates) |

- RLS: **tenant**
- Events: `intake_source.created`, `intake_source.updated`, `intake_source.deleted`
- Permission atoms: `intake.manage`, `team.settings.servicedesk.edit`, `issues.intake_source_id`, `issues.channel`
- JSONB columns: `config`
- Referenced by (2): `email_addresses`, `issues`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `email_addresses`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#63-email_addresses) (line 933, section 6.3)

**Purpose.** Support addresses and inbound transport.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `intake_source_id` | uuid | no |  | FK -&gt; `intake_sources`.id | FK `intake_sources` (kind email), `unique` (1:1); team/type/template mapping lives there |
| `address` | citext | no |  | UK | `support@acme.com` |
| `display_name` | text | yes |  |  | outbound From name; supports `{{agent.first_name}} from {{workspace.name}}` |
| `domain_id` | uuid | yes |  | FK -&gt; `email_domains`.id | FK `email_domains`; null only for the instance default sender domain |
| `inbound_mode` | text | no |  |  | `ses`, `imap`, `forward` (forwarding alias handled by SES rule or provider webhook) |
| `inbound_integration_id` | uuid | yes |  | FK -&gt; `integrations`.id | composite FK `integrations` with `type='email_inbound'`; IMAP credentials/SES config references (encrypted in `integrations.config_enc`, never here); null for instance-level SES |
| `inbound_state` | text | no | 'unverified' |  | `unverified`, `ok`, `error`, `disabled` |
| `inbound_last_polled_at` | timestamptz | yes |  |  | IMAP |
| `inbound_cursor` | text | yes |  |  | IMAP UID validity + last UID (`"4112:9087"`) |
| `inbound_last_error` | text | yes |  |  |  |
| `outbound_integration_id` | uuid | yes |  | FK -&gt; `integrations`.id | composite FK `integrations` with `type='email_sender'`; null = domain's or instance default provider |
| `reply_to_mode` | text | no | 'same' |  | `same` (reply-to = address) or `token` (plus-address `support+t-&lt;ticketid&gt;.&lt;hmac&gt;@`, D-sd-10 off by default) |
| `sender_policy` | text | no | 'anyone' |  | `anyone`, `known_domains`, `known_contacts`; others get `unknown_sender_action` |
| `unknown_sender_action` | text | no | 'quarantine' |  | `quarantine` (stored `email_messages.status='quarantined'`, shown in a review list), `reject_silent`, `create_ticket` (only meaningful for `known_*` policies) |
| `send_ack` | boolean | no | true |  | auto acknowledgement on new ticket (subject to loop rules) |
| `ack_template_key` | text | no | 'ticket_received' |  | branding template key |
| `signature_json` | jsonb | yes |  |  | appended to outbound agent replies |
| `signature_text` | text | yes |  |  | appended to outbound agent replies |
| `max_attachment_bytes` | int | no | 10485760 |  | capped by workspace/instance limits (R9.3) |
| `is_enabled` | boolean | no | true |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (address)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, domain_id) -> `email_domains`(workspace_id, id)
- **tenant composite FK**: (workspace_id, intake_source_id) -> `intake_sources`(workspace_id, id)
- **tenant composite FK**: (workspace_id, inbound_integration_id) -> `integrations`(workspace_id, id)
- **tenant composite FK**: (workspace_id, outbound_integration_id) -> `integrations`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, is_enabled |  |  |  |
|  | inbound_mode, inbound_last_polled_at | inbound_mode='imap' and is_enabled |  | (poller picks the most overdue); FK indexes |
| ix_email_addresses_domain_id | workspace_id, domain_id | domain_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (email_domains) |
| ix_email_addresses_inbound_integration_id | workspace_id, inbound_integration_id | inbound_integration_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (integrations) |
| ix_email_addresses_intake_source_id | workspace_id, intake_source_id |  |  | FK support: parent delete check and the children list of the parent (intake_sources) |
| ix_email_addresses_outbound_integration_id | workspace_id, outbound_integration_id | outbound_integration_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (integrations) |

- RLS: **tenant**
- Events: `email_address.created`, `email_address.updated`, `email_address.deleted`
- Permission atoms: `email.address.manage`, `integration.email.manage`, `email.addresses.max`
- JSONB columns: `signature_json`
- Referenced by (1): `email_messages`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `email_messages`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#64-email_messages) (line 962, section 6.4)

**Purpose.** One row per inbound or outbound message.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `direction` | text | no |  |  | `in`, `out` |
| `purpose` | text | no | 'ticket' |  | `ticket` (conversation mail), `ack` (auto acknowledgement), `notification` (06 notification email), `csat`, `system` |
| `template_key` | text | yes |  |  | branding email template key (03) for generated mail |
| `notification_id` | uuid | yes |  |  | 06 `notifications.id`, **no FK** (partitioned table); set for `purpose='notification'` |
| `status` | text | no |  |  | in: `received`, `processed`, `matched`, `ticket_created`, `quarantined`, `dropped_loop`, `dropped_auto_reply`, `dropped_suppressed`, `dropped_spam`, `dropped_rate_limited`, `dropped_too_large`, `fail… |
| `status_detail` | text | yes |  |  | human reason |
| `email_address_id` | uuid | yes |  | FK -&gt; `email_addresses`.id | FK `email_addresses`; the support address involved (null for instance-level notification mail) |
| `issue_id` | uuid | yes |  | FK -&gt; `issues`.id | FK `issues`; null while unmatched/quarantined |
| `comment_id` | uuid | yes |  | FK -&gt; `comments`.id | FK `comments`; the comment this message became (in) or was generated from (out) |
| `match_method` | text | yes |  |  | `in_reply_to`, `references`, `subject_token`, `reply_token`, `new_ticket`, `manual` |
| `message_id_header` | text | no |  |  | normalised `Message-ID` without angle brackets, max 998; outbound generated `&lt;uuid@sender-domain&gt;` |
| `in_reply_to` | text | yes |  |  | normalised |
| `references_ids` | text[] | no | '{}' |  | normalised, last 20 kept |
| `thread_key` | text | yes |  |  | root Message-ID of the thread (first of References, or own id) |
| `from_address` | citext | no |  |  |  |
| `from_name` | text | yes |  |  |  |
| `to_addrs` | jsonb | no | '[]' |  | `[{"address":"a@b.c","name":"A"}]` (bcc only outbound) |
| `cc_addrs` | jsonb | no | '[]' |  | `[{"address":"a@b.c","name":"A"}]` (bcc only outbound) |
| `bcc_addrs` | jsonb | no | '[]' |  | `[{"address":"a@b.c","name":"A"}]` (bcc only outbound) |
| `reply_to_address` | citext | yes |  |  |  |
| `subject` | text | yes |  |  |  |
| `body_text` | text | yes |  |  | stripped new content (quoted history and signature removed) as used for the comment; full content in raw |
| `body_has_html` | boolean | no | false |  |  |
| `raw_s3_key` | text | yes |  |  | `email/{workspace_id}/{yyyy}/{mm}/{id}.eml`, KMS encrypted; null when raw not retained (outbound may store the rendered MIME) |
| `raw_size_bytes` | int | yes |  |  |  |
| `raw_sha256` | bytea | yes |  |  | integrity and dedupe |
| `is_auto_submitted` | boolean | no | false |  | `Auto-Submitted != no`, `Precedence: bulk/junk/list`, `X-Autoreply`, `X-Auto-Response-Suppress`, or empty `Return-Path: &lt;&gt;` |
| `auto_reason` | text | yes |  |  | which header triggered |
| `spam_score` | real | yes |  |  | provider verdict/score |
| `provider` | text | yes |  |  | `ses`, `smtp`, `sendgrid`, `mailgun`, `imap` (outbound provider = the `email_sender` integration config) |
| `provider_message_id` | text | yes |  |  | provider's id (SES MessageId) for webhooks correlation |
| `attempts` | smallint | no | 0 |  | outbound |
| `next_attempt_at` | timestamptz | yes |  |  | outbound retry (jobs queue handles execution; this is informational + manual retry) |
| `sent_at` | timestamptz | yes |  |  |  |
| `delivered_at` | timestamptz | yes |  |  |  |
| `received_at` | timestamptz | yes |  |  | inbound arrival at our edge |
| `bounced_at` | timestamptz | yes |  |  |  |
| `bounce_type` | text | yes |  |  | `hard` (permanent), `soft` (transient), `undetermined` |
| `bounce_diagnostic` | text | yes |  |  | SMTP status/diagnostic code, truncated 1000 |
| `bounced_address` | citext | yes |  |  | which recipient bounced |
| `complained_at` | timestamptz | yes |  |  |  |
| `created_by_type` | text | yes |  |  | outbound author (`user`, `rule`, `system`) |
| `created_by_id` | uuid | yes |  |  | outbound author (`user`, `rule`, `system`) |
| `importance` | text | no | 'normal' |  | `normal`, `not_important`, `keep` (P05.2, D-sd-11 answer). `not_important` rows are the only ones removed by the "delete not important" purge; `keep` rows are exempt from age purge and from that purge |
| `marked_by_id` | uuid | yes |  | FK -&gt; `users`.id? | `users(id)`; who set `importance` to a non-default value (null while `normal`) |
| `marked_at` | timestamptz | yes |  |  | when it was marked |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `from_display_name` | text | yes |  |  | added by patch/request text |

- **PK** (documented): `id`
- **Unique** (workspace_id, direction, message_id_header)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, comment_id) -> `comments`(workspace_id, id)
- **tenant composite FK**: (workspace_id, email_address_id) -> `email_addresses`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **FK (inferred)**: (marked_by_id) -> `users`(id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) -> `users`, `rules`
- **CHECK** `importance in ('normal','not_important','keep')`
- **CHECK** `(importance='normal') = (marked_at is null)`
- **CHECK** `(direction='in' and status in (...)) or (direction='out' and status in (...))`
- **CHECK** `direction='out' or received_at is not null`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, message_id_header |  |  | served by the unique: thread matching step 1 (`In-Reply-To`/`References` lookup uses `message_id_header = ANY… |
|  | workspace_id, issue_id, created_at, id | issue_id is not null |  | conversation view and "email thread" panel |
|  | workspace_id, thread_key |  |  | thread fallback |
|  | workspace_id, from_address, received_at desc | direction='in' |  | sender lookups, loop analysis |
|  | workspace_id, status, created_at desc | status in ('quarantined','failed','bounced') |  | quarantine/failed review lists |
|  | provider, provider_message_id | provider_message_id is not null |  | bounce/complaint webhook correlation (system endpoint resolves workspace via this index through the security-… |
|  | next_attempt_at | direction='out' and status in ('queued','deferred') |  | retry sweeper |
|  | comment_id |  |  |  |
|  | email_address_id |  |  |  |
|  | workspace_id, created_at, id | importance='not_important' |  | purge preview (sum of `raw_size_bytes` and row count shown before the admin confirms "delete not important") |

- RLS: **tenant**
- Retention: DB rows follow the issue; **raw S3 objects: lifecycle 180 days by default** (setting `retention.email_raw_days`, workspace configurable 30 days to forever through retention policies in 06; D-sd-11 answered 180; rows with `import…
- Events: `email_message.received`, `email_message.matched`, `email_message.rejected`, `email_message.queued`, `email_message.sent`, `email_message.bounced`, `email_message.complained`, `email_message.failed`, `email_message.quarantined`, `email_message.released`, `email_message.delivered`, `email_message.importance_changed`
- Permission atoms: `email.message.read`, `email.raw.read`, `email.quarantine.manage`, `email.message.mark`
- JSONB columns: `to_addrs`, `cc_addrs`, `bcc_addrs`
- Referenced by (6): `comments`, `csat_surveys`, `customer_requests`, `email_message_attachments`, `email_suppressions`, `issue_email_participants`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `email_message_attachments`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#65-email_message_attachments) (line 1039, section 6.5)

**Purpose.** Join between a message and `files`/`attachments` (02).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `email_message_id` | uuid | no |  | PK, FK -&gt; `email_messages`.id | FK ON DELETE CASCADE |
| `file_id` | uuid | no |  | PK, FK -&gt; `files`.id | FK `files` (stored in S3, scan hook status in `files.status`) |
| `attachment_id` | uuid | yes |  | FK -&gt; `attachments`.id | FK `attachments` once attached to the issue/comment |
| `content_id` | text | yes |  |  | inline image `cid:` |
| `disposition` | text | no |  |  | `attachment` or `inline` |
| `original_filename` | text | yes |  |  |  |
| `skipped_reason` | text | yes |  |  | `too_large`, `blocked_type`, `scan_failed`, `limit_count` (file not stored, placeholder note added to the comment) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `email_message_id`, `file_id`
- **tenant composite FK**: (workspace_id, attachment_id) -> `attachments`(workspace_id, id)
- **tenant composite FK**: (workspace_id, email_message_id) -> `email_messages`(workspace_id, id)
- **tenant composite FK**: (workspace_id, file_id) -> `files`(workspace_id, id)
- **CHECK** `file_id is null`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | email_message_id |  |  |  |
|  | file_id |  |  | Limits: size per `email_addresses.max_attachment_bytes`, max 20 files per message, blocked extensions list (`… |
| ix_email_message_attachments_attachment_id | workspace_id, attachment_id | attachment_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (attachments) |

- RLS: **tenant**
- Retention: with message
- Events: `email.matched`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `issue_email_participants`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#66-issue_email_participants) (line 1054, section 6.6)

**Purpose.** Who receives outbound replies for a ticket (requester + CC list), independent of subscribers.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | FK |
| `email` | citext | no |  |  |  |
| `name` | text | yes |  |  |  |
| `role` | text | no |  |  | `requester`, `cc` |
| `contact_id` | uuid | yes |  | FK -&gt; `customer_contacts`.id | FK `customer_contacts` |
| `user_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `added_from_message_id` | uuid | yes |  | FK -&gt; `email_messages`.id | FK `email_messages` |
| `is_muted` | boolean | no | false |  | unsubscribed from replies |
| `removed_at` | timestamptz | yes |  |  | agent removed |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (issue_id, email) WHERE removed_at is null
- **tenant composite FK**: (workspace_id, added_from_message_id) -> `email_messages`(workspace_id, id)
- **tenant composite FK**: (workspace_id, contact_id) -> `customer_contacts`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | issue_id | removed_at is null |  |  |
|  | workspace_id, lower(email) |  |  |  |
| ix_issue_email_participants_added_from_message_id | workspace_id, added_from_message_id | added_from_message_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (email_messages) |
| ix_issue_email_participants_contact_id | workspace_id, contact_id | contact_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customer_contacts) |

- RLS: **tenant**
- Retention: with issue
- Events: `issue_participant.added`, `issue_participant.removed`
- Permission atoms: `issue.update`, `comment.create.external`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `email_suppressions`

domain `service-desk` · scope **instance** · tags: `instance-level`  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#67-email_suppressions-and-email_loop_state) (line 1072, section 6.7)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `address` | citext | no |  |  |  |
| `reason` | text | no |  |  | `bounce_hard`, `bounce_soft_repeated` (3 soft bounces within 7 days), `complaint`, `manual`, `unsubscribe` (catalog payload enum is `bounce`, `complaint`, `manual`; amended in the addenda) |
| `integration_id` | uuid | yes |  | FK -&gt; `integrations`.id | composite FK `integrations` (`email_sender`) that reported the bounce; 06 integration hooks write through this table (R16) |
| `source_message_id` | uuid | yes |  | FK -&gt; `email_messages`.id | FK `email_messages` |
| `expires_at` | timestamptz | yes |  |  | soft bounce suppression expires after 7 days; hard/complaint never |
| `created_by_id` | uuid | yes |  | FK -&gt; `users`.id? | null = system |
| `released_at` | timestamptz | yes |  |  | removed from list (kept for audit) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, address) WHERE released_at is null
- **Unique** (outbound check `address = ANY($recipien…)
- **tenant composite FK**: (workspace_id, source_message_id) -> `email_messages`(workspace_id, id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)
- **FK (inferred)**: (created_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | expires_at | expires_at is not null and released_at is null |  |  |
| ix_email_suppressions_integration_id | workspace_id, integration_id | integration_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (integrations) |
| ix_email_suppressions_source_message_id | workspace_id, source_message_id | source_message_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (email_messages) |

- RLS: **tenant**
- Events: `email_suppression.added`, `email_suppression.removed`
- Permission atoms: `email.suppression.manage`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `email_loop_state`

domain `service-desk` · scope **tenant** · tags: `ephemeral`  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#67-email_suppressions-and-email_loop_state) (line 1086, section 6.7)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `sender_address` | citext | no |  | PK |  |
| `window_started_at` | timestamptz | no | now() |  | fixed 1 h window |
| `inbound_count` | int | no | 0 |  |  |
| `blocked_until` | timestamptz | yes |  |  | set when `inbound_count &gt; 20` (default `service_desk.email.max_per_sender_per_hour`) |
| `last_ack_at` | timestamptz | yes |  |  | acknowledgement/auto-reply throttle: at most one ack per sender per 10 min, never to auto-submitted senders |
| `auto_reply_count_24h` | smallint | no | 0 |  | senders flagged as robots (&gt;= 3 auto replies) get no further mail except the first ack |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `sender_address`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | updated_at |  |  | (cleanup job deletes rows idle &gt; 24 h). Upsert per inbound message. Rules recap: (1) never send auto-mail (ac… |

- RLS: **tenant-custom** - RLS: standard.
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `presence`

domain `service-desk` · scope **tenant** · tags: `ephemeral`  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#68-presence) (line 1101, section 6.8)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  | PK |  |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | FK `issues` ON DELETE CASCADE |
| `user_id` | uuid | no |  | PK, FK -&gt; `users`.id | `users(id)` |
| `state` | text | no | 'viewing' |  | `viewing`, `composing` |
| `composing_visibility` | text | yes |  |  | `external`, `internal` when composing (shows the warning "Maria is writing a reply to the customer") |
| `client_id` | text | no |  | PK | tab id, so two tabs of the same user count as one entry (PK has user only; last write wins) |
| `heartbeat_at` | timestamptz | no | now() |  |  |
| `expires_at` | timestamptz | no | now() + interval '30 seconds' |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `workspace_id`, `issue_id`, `user_id`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | expires_at |  |  | for the cleanup job `presence.sweep` (every 60 s deletes `expires_at &lt; now() - interval '1 minute'`, plus opp… |

- RLS: **tenant**
- Retention: 30 s TTL plus sweep; crash recovery truncates the table on start (UNLOGGED tables are empty after a crash anyway)
- Permission atoms: `servicedesk.presence`, `issue.read`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `email_templates`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#69-email_templates) (line 1119, section 6.9)

**Purpose.** per event, language and optional team override of the customer-facing emails (replaces 03's `branding.email_templates.templates` blob; D-F16-1).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | null = workspace level; composite FK `(workspace_id, team_id) -&gt; teams(workspace_id, id)` |
| `event_key` | text | no |  |  | one of the keys above; checked in service (registry is code-side) |
| `language_code` | text | no |  | FK -&gt; `languages`.code | FK `languages(code)` (03) |
| `subject` | text | no |  |  | `char_length between 1 and 300` |
| `body_json` | jsonb | no |  |  | ADR-007 rich text with `smart_value` nodes |
| `body_html` | text | no |  |  | sanitised, derived on save |
| `body_text` | text | no |  |  | derived on save |
| `is_enabled` | boolean | no | true |  |  |
| `version` | int | no | 1 |  | optimistic concurrency |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **FK**: (language_code) -> `languages`(code)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_email_templates_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant**
- Retention: none
- Events: `email_template.created`, `email_template.updated`, `email_template.reset`
- Permission atoms: `email.template.manage`
- JSONB columns: `body_json`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)

### `queue_rr_state`

domain `service-desk` · scope **tenant**  
Source: [`05-service-desk.md`](../../data-model/05-service-desk.md#610-queue_rr_state) (line 1137, section 6.10)

**Purpose.** round-robin cursor for optional queue auto-assign (`service_desk.queue.auto_assign = round_robin`; D-F16-3).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `team_id` | uuid | no |  | PK, FK -&gt; `teams`.id | composite FK `(workspace_id, team_id) -&gt; teams(workspace_id, id)` |
| `last_user_id` | uuid | yes |  | FK -&gt; `users`.id | last agent assigned; `users(id)` |
| `updated_at` | timestamptz | no | now() |  |  |
| `workspace_id` | uuid~ | no |  | PK | primary key column (named in PK list) |

- **PK** (documented): `workspace_id`, `team_id`
- **FK**: (last_user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

- RLS: **tenant-custom**
- Retention: with the team
- Events: `queue.round_robin_assigned`
- Diagram: [Email channel, intake, presence](../er/05-service-desk-email-intake.md)
