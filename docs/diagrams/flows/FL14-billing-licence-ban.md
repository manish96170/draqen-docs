# FL14 Billing, licence, trial, ban and superadmin

Features: F25 (primary), F01 (instance auth, break-glass), F21 (export blocks), F19 (webhooks paused), F02 (seat events). Docs: `16-editions-and-plans.md`, `12-api-conventions.md` section 15 (`account_banned`). UI: `ui/admin.md` (billing, usage), instance console pages in F25.

---

## 1. Seat counting, snapshots and provider quantity

```mermaid
sequenceDiagram
    autonumber
    participant ID as Identity (member events)
    participant DB as Postgres
    participant SC as seat consumer
    participant J as billing jobs
    participant P as Billing provider
    ID->>DB: member.joined, suspended, unsuspended, removed (trigger seat.changed)
    DB-->>SC: seat.changed (idempotent seat user source_event_id)
    SC->>DB: billing_events seat row, seats_after monotonic per workspace
    Note over SC: Policy all_active_humans, internal_only or weighted. Stubs, placeholders, app users never count
    J->>DB: tick-daily seat snapshot at UTC day close (seat_snapshots, peak_billable_seats)
    J->>J: billing.sync_seat_quantity debounced 60 s per workspace
    J->>P: set quantity ceil of billable seats
    P-->>J: subscription updated
    J->>DB: billing.subscription_updated mirror via webhook and daily reconcile
```

**What the user sees:** a Billing page with current seats by member type, a seat chart, and next invoice estimate; a member suspended and unsuspended the same day nets zero.

**What the system does:** hosted deployments never block product use for seats (only billing consequences); licensed installs pool seats across workspaces and block activation when `seats_used + delta` exceeds the licence; quantity never decreases within a period unless configured.

**Touches:** tables `billing_events`, `seat_snapshots`, `workspace_plans`, `subscriptions` (mirror); events `seat.changed`, `usage.seat_limit_blocked`, `billing.subscription_updated`; jobs `billing.seat_snapshot`, `billing.sync_seat_quantity`; permissions `billing.read`, `billing.manage`; RULE-15..23 (F25).

---

## 2. Monthly true-up

```mermaid
flowchart TD
    A["Period close job for hosted workspace"] --> B["Q0 = seat quantity of first invoice seat line"]
    B --> C["For each day d: S_d end of day billable seats (or peak if billing.trueup_basis peak)"]
    C --> D["extra = sum of max(0, S_d - Q0)"]
    D --> E{"billing.credit_removed_seats"}
    E -- no --> F["Ignore days below Q0"]
    E -- yes --> G["Net credits, total floored at 0"]
    F --> H["amount = round half up of unit_price times extra divided by N days"]
    G --> H
    H --> I{"amount is zero"}
    I -- yes --> J["billing_events skipped"]
    I -- no --> K["trueup_computed then adapter CreateInvoiceItem idempotency trueup workspace period"]
    K --> L["billing.trueup_applied"]
```

**What the user sees:** an invoice line "Additional seats (true-up)" with the days and peak.

**What the system does:** idempotent per `(workspace, period_start)`; adapter failures retry without double charging.

**Touches:** tables `billing_events`, `seat_snapshots`, `invoices` (mirror); events `billing.trueup_applied`, `billing.invoice_synced`, `billing.payment_failed`; RULE-20, 21 (F25).

---

## 3. Voucher redemption

```mermaid
sequenceDiagram
    autonumber
    participant U as Owner
    participant UI as Billing page
    participant API as Billing API
    participant DB as Postgres
    participant J as billing.apply_discount
    participant P as Provider adapter
    U->>UI: enter voucher code
    UI->>API: preview code
    API-->>UI: plan match, window, effect (hosted only, else 404 voucher_unsupported)
    U->>UI: redeem
    UI->>API: POST redeem
    API->>DB: SECURITY DEFINER billing.redeem_voucher(code)
    Note over DB: code_hash lookup constant time, active, window, plan match, redeemed_count below max via conditional UPDATE, unique voucher and workspace, stacking: better replaces else 409 voucher_not_better
    DB-->>API: voucher_redemptions row active
    API->>J: enqueue apply discount
    J->>P: CreateDiscount, store discount_ref
    P-->>J: ok or retry
    DB-->>UI: voucher.redeemed and workspace_discount.changed, UI shows pending activation until applied
```

**What the user sees:** a preview ("12 free months on Pro") and a confirmation; discount line on the next invoice or at checkout when no paid subscription exists yet.

**What the system does:** codes are never listed to tenants and never logged in full (hint is last four characters); programs (education, startup, nonprofit) are presets over the same table; manual discounts are separate rows managed by superadmins.

**Touches:** tables `vouchers`, `voucher_redemptions`, `workspace_discounts`, `subscriptions`; events `voucher.created|updated|redeemed|expired`, `workspace_discount.changed`, `plan.changed`; permissions `billing.manage` (tenant), `instance.voucher.manage` (superadmin); RULE-34..40 (F25).

---

## 4. Trial, grace and ban state machine

```mermaid
stateDiagram-v2
    [*] --> trial: first boot or workspace trial, 30 days, Enterprise entitlements
    trial --> grace: day 30 without licence or payment, banner and daily notices
    grace --> banned: day 60 elapsed, ban_after_grace true
    trial --> paid: licence installed or payment confirmed
    grace --> paid
    banned --> paid: payment or licence, superadmin or automated hook lifts ban
    banned --> banned_readonly: superadmin read-only exception for workspace, team or project
    banned_readonly --> banned: grant revoked
    banned --> reinstated: superadmin re-enables account
    reinstated --> paid: normal licence rules
    paid --> [*]
```

**What the user sees:** banners in trial and grace, then a full-page ban screen (reason, grace history, how to pay, data-deletion instruction); no data is fetched and the service worker cache for the workspace is purged.

**What the system does (hosted):** every data endpoint returns `403 account_banned` unless a read-only grant covers the scope; only auth, health, version, billing and the console stay open; export, import, sync, scheduled exports, webhooks, integrations and outbound jobs are paused and inbound events rejected. **Customer-hosted installs** only fall back to Free limits (feature lock), because a technical ban would conflict with data ownership (flagged for legal review).

**Touches:** tables `workspace_plans`, `ban_events`, `readonly_grants`, `instance_config` (`trial_ends_at`); events `account.banned`, `account.unbanned`, `account.readonly_granted`, `license.grace_started`, `license.expired`, `account.grace_started`, `plan.changed`; settings `licence.ban_after_grace`, `licence.readonly_after_grace`; permissions `instance.account.ban`, `instance.account.unban`, `instance.account.readonly.manage`; F25 section 7.11.

---

## 5. Ban enforcement on a request

```mermaid
flowchart TD
    A["Any API request"] --> B["Authorizer: valid credential"]
    B --> C{"Path in auth, health, version, billing, ban screen data, console"}
    C -- yes --> OK["Allowed"]
    C -- no --> D{"Scope banned"}
    D -- no --> OK
    D -- yes --> E{"Read-only grant covers scope and request is a read"}
    E -- yes --> F{"Export or import path"}
    F -- yes --> G{"grant allow_export true"}
    G -- no --> X["403 account_banned, data_extraction_prohibited true"]
    G -- yes --> OK
    F -- no --> OK
    E -- no --> X
    X --> H["Automation signals: webdriver, headless, scripted patterns"]
    H --> I["bot_detections row, superadmin notified"]
```

**What the user sees:** the ban screen; API and SDK clients receive a typed `account_banned` error with `instruction` text (advisory), MCP returns the flags.

**What the system does:** the real control is server-side denial; automation detection is best effort and only logged for banned scopes.

**Touches:** tables `bot_detections`, `ban_events`, `audit_log`; events `automation.detected`, `automation.blocked`; flags `account_banned`, `data_extraction_prohibited`; F25 section 7.11, `12-api-conventions.md` section 15.

---

## 6. Superadmin console actions

```mermaid
sequenceDiagram
    autonumber
    participant S as Superadmin
    participant C as Instance console
    participant DB as Postgres
    participant W as Workspace
    S->>C: sign in (instance realm, MFA)
    S->>C: choose Ban (workspace) with reason
    C->>C: authz instance.account.ban plus reason required
    C->>DB: ban_events, instance_audit_log before and after
    C->>DB: workspace audit_log row actor system caused_by instance admin
    DB-->>W: account.banned, sessions and integrations paused
    S->>C: Grant read-only exception (scope, allow_export)
    C->>DB: readonly_grants, event account.readonly_granted
    S->>C: Unban or re-enable
    C->>DB: state to paid or reinstated, grants superseded
    Note over C: Console is tenant data blind, no impersonation
```

**What the user sees (superadmin):** pages Workspaces, Licences and trials, Bans, Trial-abuse flags, Bot detections, Vouchers, Usage, Health, Config.

**What the system does:** each action needs a permission and a reason, and is written to both audit logs; suspend uses `identity.SetWorkspaceStatus`; deleting a workspace follows the 30-day flow and can be cancelled until `grace_until`.

**Touches:** tables `instance_audit_log`, `audit_log`, `ban_events`, `readonly_grants`, `instance_admins`; events `account.banned`, `account.unbanned`, `workspace.suspended`, `instance_setting.updated`, `rate_limit_override.set|removed`; permissions `instance.console.access`, `instance.account.ban`, `instance.account.unban`, `instance.account.readonly.manage`, `instance.plan.assign`, `instance.settings.manage`, `instance.usage.read`; RULE-46..50 (F25).

---

## 7. Trial-abuse matching and review

```mermaid
flowchart TD
    A["New trial or billing details entered"] --> B["HMAC-SHA256 with deployment pepper: company, domain, emails, tax id, card fingerprint, IP /24, device"]
    B --> C["Compare to hashes of expired, banned and abusive accounts"]
    C --> D["Score: card 5, tax id 5, domain 4, email 4, name 2, device 2, IP 1"]
    D --> E{"Score"}
    E -- "below 5" --> F["No action"]
    E -- "5 to 7" --> G["Review queue flag, no automatic ban"]
    E -- "8 or more" --> H["Flag plus trial needs_review, superadmin notified, trial continues"]
    G --> I["Superadmin dismisses or confirms flag"]
    H --> I
    I -- confirm --> J["Ban action path with reason"]
    I -- dismiss --> K["Flag closed, audit"]
```

**What the user sees:** nothing; abuse review is only in the superadmin console.

**What the system does:** only keyed hashes stored (no reversible identifiers), kept 24 months after the last ban or expiry; thresholds `abuse.match.threshold_flag` (5) and `abuse.match.threshold_notify` (8); never an automatic ban.

**Touches:** tables `trial_abuse_signals`, `trial_abuse_flags`; events `trial_abuse.flagged`, `trial_abuse.reviewed`; permission `instance.abuse.review`; F25 section 7.11.

---

## 8. Licence install and expiry (customer-hosted)

```mermaid
stateDiagram-v2
    [*] --> none: no licence
    none --> active: upload valid signed licence, offline verification
    none --> rejected: invalid upload, no state change, license.rejected with file hash
    active --> expiring: license.expiring warnings
    expiring --> grace: valid_until passed, grace_days (30 default)
    grace --> expired: grace over, falls back to Free limits with lock_mode features
    active --> active: install newer issued_at licence
    expired --> active: install valid licence
    grace --> active: install valid licence
    rejected --> [*]
```

**What the user sees:** banners for owners and instance admins during expiry and grace, and licence details in the console.

**What the system does:** verification at install, boot and daily from stored raw payload (never trusting a `status` column); licence `features` override plan values only for licensable keys; older `issued_at` is rejected unless forced.

**Touches:** tables `licenses`, `instance_config`; events `license.updated`, `license.expiring`, `license.rejected`, `license.grace_started`, `license.expired`, `plan.changed`, `entitlement.changed`; jobs `license.verify`; permission `instance.license.manage`; RULE-41..45 (F25).
