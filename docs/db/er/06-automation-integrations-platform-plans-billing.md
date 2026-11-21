# Automation, integrations, platform: Plans, entitlements, usage, billing

Domain `automation-integrations-platform` (data-model file `06-automation-integrations-platform.md`). 19 tables, 17 relationships drawn, 1 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  plans {
    text key PK
    text name
    smallint rank
    boolean is_public
    jsonb description_i18n
  }
  feature_registry {
    text key PK
    text kind
    text unit "null"
    text category
    jsonb default_value
    text_array enforced_in
    boolean licensable
    text_array aliases
    text owner_domain
    text lock_mode
    text description
  }
  plan_entitlements {
    text plan_key PK,FK "-> plans"
    text feature_key PK,FK "-> feature_registry"
    jsonb value
  }
  workspace_plans {
    uuid workspace_id PK
    text plan_key FK "-> plans"
    text source
    text status
    int seats "null"
    text seat_policy
    jsonb seat_weights "null"
    text billing_cycle "null"
    timestamptz over_limit_since "null"
    timestamptz valid_from
    timestamptz valid_until "null"
    timestamptz trial_ends_at "null"
    timestamptz cancel_effective_at "null"
    int grace_days "null"
    uuid license_id FK "-> licenses"
    text billing_ref "null"
    uuid updated_by_id FK "-> users"
    timestamptz updated_at
    timestamptz created_at
  }
  workspace_entitlement_overrides {
    uuid id PK
    uuid workspace_id
    text feature_key
    jsonb value
    text reason
    boolean audit_ack
    timestamptz expires_at "null"
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  workspace_addons {
    uuid workspace_id PK
    text addon_key PK
    text status
    uuid enabled_by_id FK "-> users"
    timestamptz enabled_at
    text billing_ref "null"
    timestamptz expires_at "null"
    uuid disabled_by_id FK "-> users"
    timestamptz disabled_at "null"
    text reason
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  licenses {
    uuid id PK
    text license_id
    text customer
    text instance_id "null"
    jsonb payload
    bytea signature
    text public_key_id
    text raw
    text status
    uuid installed_by_id FK "-> users"
    timestamptz installed_at
    timestamptz verified_at
  }
  usage_counters {
    uuid workspace_id PK
    text metric PK
    date period_start PK
    text dimension PK
    text kind
    bigint value
    bigint limit_snapshot "null"
    timestamptz warned_80_at "null"
    timestamptz limit_reached_at "null"
    timestamptz last_flushed_at
  }
  rate_limit_buckets {
    text subject_kind PK
    text subject_id PK
    text dimension PK
    uuid workspace_id "null"
    double level
    double capacity
    double leak_per_s
    timestamptz updated_at
  }
  rate_limit_overrides {
    uuid id PK
    uuid workspace_id
    text subject_kind
    uuid subject_id "null"
    numeric multiplier "null"
    int requests_per_hour "null"
    int complexity_per_hour "null"
    jsonb endpoint_limits
    text reason
    timestamptz expires_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  usage_events {
    uuid id PK
    uuid workspace_id
    text metric
    date period_start
    text kind
    bigint used
    bigint limit_value "null"
    text behavior
    timestamptz created_at
    timestamptz updated_at
  }
  api_usage_hourly {
    uuid workspace_id PK
    timestamptz hour PK
    text credential_kind PK
    uuid credential_id PK
    uuid user_id "null"
    text endpoint PK
    int requests
    bigint cost
    int max_cost
    int throttled
    int errors
    int deprecated_calls
  }
  vouchers {
    uuid id PK
    citext code UK
    text kind
    numeric value
    text currency "null"
    text scope
    text_array plan_keys
    int duration_months "null"
    int max_redemptions "null"
    int redeemed_count
    timestamptz valid_from
    timestamptz valid_to "null"
    text program
    boolean active
    text notes "null"
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  voucher_redemptions {
    uuid id PK
    uuid workspace_id
    uuid voucher_id FK "-> vouchers"
    uuid redeemed_by_id FK "-> users"
    timestamptz redeemed_at
    timestamptz expires_at "null"
    text status
    uuid discount_id FK "-> workspace_discounts"
    timestamptz created_at
    timestamptz updated_at
  }
  workspace_discounts {
    uuid id PK
    uuid workspace_id
    text source
    uuid voucher_redemption_id FK "-> voucher_redemptions"
    text kind
    numeric value
    text currency "null"
    text scope
    text_array plan_keys
    timestamptz starts_at
    timestamptz ends_at "null"
    text reason "null"
    text created_by_type
    uuid created_by_id "null"
    timestamptz ended_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  seat_snapshots {
    uuid id PK
    uuid workspace_id PK
    date day PK
    int internal_count
    int customer_count
    int guest_count
    int suspended_count
    int excluded_count
    numeric billable_seats
    text seat_policy
    jsonb seat_weights "null"
    numeric peak_billable_seats
    timestamptz created_at
    timestamptz updated_at
  }
  billing_events {
    uuid id PK
    uuid workspace_id
    text kind
    timestamptz occurred_at
    uuid user_id "null"
    text member_type "null"
    numeric delta_seats
    numeric seats_after
    text plan_key
    int unit_price_cents "null"
    text currency "null"
    numeric proration_fraction "null"
    bigint amount_cents "null"
    date period_start "null"
    date period_end "null"
    text status
    text external_ref "null"
    uuid source_event_id "null"
    text idempotency_key
    timestamptz created_at
    timestamptz updated_at
  }
  subscriptions {
    uuid id PK
    uuid workspace_id
    text billing_provider
    text external_customer_id
    text external_subscription_id
    text status
    text plan_key FK "-> plans"
    text interval
    int seats
    int unit_price_cents
    text currency
    timestamptz period_start
    timestamptz period_end
    boolean cancel_at_period_end
    timestamptz trial_end "null"
    text discount_ref "null"
    timestamptz last_synced_at
    jsonb provider_payload
    timestamptz created_at
    timestamptz updated_at
  }
  invoices {
    uuid id PK
    uuid workspace_id
    uuid subscription_id FK "-> subscriptions"
    text external_invoice_id
    text number "null"
    text status
    text currency
    bigint subtotal_cents
    bigint discount_cents
    bigint tax_cents
    bigint total_cents
    bigint amount_paid_cents
    date period_start "null"
    date period_end "null"
    timestamptz issued_at "null"
    timestamptz due_at "null"
    timestamptz paid_at "null"
    text hosted_invoice_url "null"
    text pdf_url "null"
    jsonb lines
    timestamptz mirrored_at
    timestamptz created_at
    timestamptz updated_at
  }
  users {
    uuid id PK
  }
  plans ||--o{ plan_entitlements : "plan_key"
  feature_registry ||--o{ plan_entitlements : "feature_key"
  plans ||--o{ workspace_plans : "plan_key"
  licenses |o--o{ workspace_plans : "license_id"
  users |o..o{ workspace_plans : "updated_by_id"
  users ||..o{ workspace_entitlement_overrides : "created_by_id"
  users ||--o{ workspace_addons : "enabled_by_id"
  users |o--o{ workspace_addons : "disabled_by_id"
  users |o..o{ licenses : "installed_by_id"
  users ||..o{ vouchers : "created_by_id"
  vouchers ||--o| voucher_redemptions : "voucher_id"
  users ||--o{ voucher_redemptions : "redeemed_by_id"
  workspace_discounts |o--o{ voucher_redemptions : "discount_id (tenant)"
  voucher_redemptions |o--o{ workspace_discounts : "voucher_redemption_id (tenant)"
  plans ||--o{ subscriptions : "plan_key"
  subscriptions ||--o{ invoices : "subscription_id (tenant)"
  workspace_plans ||..o{ workspace_entitlement_overrides : "overridden (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`plans`](../tables/06-automation-integrations-platform.md#plans) | 5 | `key` | 0 | 3 | instance-level |
| [`feature_registry`](../tables/06-automation-integrations-platform.md#feature_registry) | 11 | `key` | 0 | 2 | instance-level |
| [`plan_entitlements`](../tables/06-automation-integrations-platform.md#plan_entitlements) | 3 | `plan_key`, `feature_key` | 2 | 0 | instance-level |
| [`workspace_plans`](../tables/06-automation-integrations-platform.md#workspace_plans) | 19 | `workspace_id` | 3 | 1 | - |
| [`workspace_entitlement_overrides`](../tables/06-automation-integrations-platform.md#workspace_entitlement_overrides) | 10 | `id` | 2 | 0 | - |
| [`workspace_addons`](../tables/06-automation-integrations-platform.md#workspace_addons) | 13 | `workspace_id`, `addon_key` | 2 | 0 | - |
| [`licenses`](../tables/06-automation-integrations-platform.md#licenses) | 12 | `id` | 1 | 2 | instance-level, system |
| [`usage_counters`](../tables/06-automation-integrations-platform.md#usage_counters) | 10 | `workspace_id`, `metric`, `period_start`, `dimension` | 0 | 0 | - |
| [`rate_limit_buckets`](../tables/06-automation-integrations-platform.md#rate_limit_buckets) | 8 | `subject_kind`, `subject_id`, `dimension` | 0 | 0 | ephemeral, system |
| [`rate_limit_overrides`](../tables/06-automation-integrations-platform.md#rate_limit_overrides) | 12 | `id` | 0 | 0 | - |
| [`usage_events`](../tables/06-automation-integrations-platform.md#usage_events) | 10 | `id` | 0 | 0 | - |
| [`api_usage_hourly`](../tables/06-automation-integrations-platform.md#api_usage_hourly) | 12 | `workspace_id`, `hour`, `credential_kind`, `credential_id`, `endpoint` | 0 | 0 | - |
| [`vouchers`](../tables/06-automation-integrations-platform.md#vouchers) | 19 | `id` | 1 | 1 | instance-level |
| [`voucher_redemptions`](../tables/06-automation-integrations-platform.md#voucher_redemptions) | 10 | `id` | 3 | 1 | - |
| [`workspace_discounts`](../tables/06-automation-integrations-platform.md#workspace_discounts) | 17 | `id` | 1 | 1 | - |
| [`seat_snapshots`](../tables/06-automation-integrations-platform.md#seat_snapshots) | 14 | `workspace_id`, `day` | 0 | 0 | - |
| [`billing_events`](../tables/06-automation-integrations-platform.md#billing_events) | 21 | `id` | 0 | 0 | append-only, audit |
| [`subscriptions`](../tables/06-automation-integrations-platform.md#subscriptions) | 20 | `id` | 1 | 1 | - |
| [`invoices`](../tables/06-automation-integrations-platform.md#invoices) | 23 | `id` | 1 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
