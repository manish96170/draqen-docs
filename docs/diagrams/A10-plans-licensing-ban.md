# A10 Plans, licensing and ban lifecycle

Entitlements, usage limits, seats, billing sync, the trial -> grace -> ban state machine and the instance super admin console. Sources: `16-editions-and-plans.md`, F25 (7.11, 8.x, 9.6), `data-model/06` sections 13 and 28, `data-model/01` patches P3-P4.

## 1. Entitlement resolution

Every gated feature and limit goes through one resolver (`entitlements.Resolver`). Order of precedence: **override > licence > plan > default**.

```mermaid
flowchart TB
  q["Check feature key or limit<br/>route.Entitlement, RequireLimit, authz step 2"]
  q --> canon["Canonical key via alias table<br/>unknown key = deny"]
  canon --> ov{"workspace_entitlement_overrides<br/>row, not expired?"}
  ov -->|"yes"| r1["value from override<br/>(source override)"]
  ov -->|"no"| lic{"Licence payload has key<br/>and key is licensable?"}
  lic -->|"yes"| r2["value from signed licence<br/>(source licence)"]
  lic -->|"no"| pl{"plan_entitlements<br/>for effective plan?"}
  pl -->|"yes"| r3["value from plan<br/>(source plan)"]
  pl -->|"no"| r4["feature_registry default"]

  st["Effective plan = workspace_plans.plan_key<br/>if status is grace or past_due beyond grace_days,<br/>or licence expired: resolve against free"] -.-> pl
  r1 --> res["EffectiveValue<br/>cached per workspace, entitlement epoch"]
  r2 --> res
  r3 --> res
  r4 --> res
  res --> out["Boolean: 402 entitlement_required<br/>Limit: RequireLimit(used, add)<br/>else usage meter threshold"]
```

## 2. Plans and what they gate

```mermaid
flowchart LR
  free["Free<br/>2 teams, 250 issues (archived count),<br/>10 MB upload, 100 rule runs per month"]
  pro["Pro (Linear Basic)<br/>5 teams, unlimited issues,<br/>5,000 rule runs, time tracking, roadmap, documents"]
  plus["Plus (Linear Business)<br/>unlimited teams, custom roles, SLAs, service desk,<br/>KB, translation, security levels,<br/>private teams, guests, OIDC, 50,000 runs, sub-team depth 1"]
  ent["Enterprise<br/>SAML, SCIM, IP allow-list, audit streaming,<br/>cross-company mode, config as code,<br/>dashboards adv, depth 5, 500,000 runs"]
  internal["Internal<br/>all features, no limits"]

  free --> pro --> plus --> ent
  ent -.-> internal
```

| Item | Rule |
|---|---|
| Seats | Every active human counts (internal, customer, guest). Placeholders, unclaimed requesters, app users do not. Policy per plan (`seat_policy`) |
| Overage | No overage billing in v1: usage limits pause the feature and notify (`lock_mode=pause`) |
| Downgrade | `billing.apply_downgrade` computes over-limit objects, nothing is deleted, creation blocked above the new limit |
| Workspaces | Created only by the instance super admin (self-signup flag off by default) |

## 3. Usage metering and limit thresholds

```mermaid
flowchart LR
  ev["Meters<br/>rule_evaluations, api_cost, storage_bytes,<br/>translation_chars, ai_tokens, emails_sent"] --> buf["In-process buffer<br/>flush every 5 s or 200 increments"]
  buf --> uc[("usage_counters<br/>workspace, metric, period, dimension")]
  uc --> th{"value vs limit_snapshot"}
  th -->|"80 percent"| w1["usage.limit_warning 80"]
  th -->|"95 percent"| w2["usage.limit_warning 95"]
  th -->|"100 percent"| w3["usage.limit_reached<br/>feature paused or blocked per metric"]
  roll["usage.rollover daily"] -->|"new month starts at 0"| clr["usage.limit_cleared, resume paused rules"]
  gauge["Gauges: issues_active, teams_active, seats_active<br/>nightly recompute"] --> uc
```

## 4. Licence, trial and ban state machine

Per deployment (`deployment_licences`) and per workspace (`workspace_account_state`). A ban is enforced for hosted deployments (`hosting = ours`); customer-hosted installs only fall back to Free limits (state `free`, legal sign-off pending).

```mermaid
stateDiagram-v2
  [*] --> trial: first boot or workspace create, 30 days, Enterprise entitlements
  trial --> grace: day 30 elapsed, no licence or payment
  grace --> banned: day 60 elapsed, licence.ban_after_grace
  trial --> paid: licence installed or payment confirmed
  grace --> paid: licence installed or payment confirmed
  banned --> paid: licence or payment, superadmin lifts ban
  banned --> reinstated: superadmin re-enables account
  reinstated --> paid: valid licence or payment
  reinstated --> grace: normal licence rules apply
  banned --> banned: readonly_exception granted for workspace, team or project
  grace --> free: customer-hosted, ban_enforced false
  free --> paid: licence installed
```

Daily job `licence.lifecycle_tick` runs the transitions through `licensing.Transition()`; every change writes `ban_events` (append-only, `REVOKE UPDATE, DELETE`), the instance audit and the workspace `audit_log`, and emits `account.banned`, `account.unbanned`, `account.readonly_granted`, `account.readonly_revoked`.

## 5. Ban enforcement path

```mermaid
flowchart TB
  rq["Request for a workspace scope"] --> az["Authorizer step 3.5<br/>cached account state, TTL 5 s + authz_version"]
  az --> bn{"Base state banned?"}
  bn -->|"no"| go["Continue: trial and grace only show banners<br/>(persistent banner, daily owner notification)"]
  bn -->|"yes"| open{"Open route?<br/>auth, /v1/health, /v1/version, billing,<br/>GET /v1/account-state, instance console"}
  open -->|"yes"| go2["Allowed"]
  open -->|"no"| ex{"readonly_exception row covers scope?<br/>workspace, team or project, not expired or revoked"}
  ex -->|"no"| deny["403 account_banned<br/>account_banned, data_extraction_prohibited, instruction"]
  ex -->|"yes"| wr{"Atom is read, view, list<br/>or read_only flagged?"}
  wr -->|"yes"| go3["Allowed"]
  wr -->|"no (write, import)"| deny
  wr -->|"export atoms"| ae{"allow_export set by superadmin?"}
  ae -->|"yes"| go3
  ae -->|"no"| deny
  deny --> side["Also: webhooks and integrations paused,<br/>exports, imports, sync refused,<br/>UI shows full-page ban screen and purges SW cache"]
```

## 6. Instance super admin console

```mermaid
flowchart TB
  boot["Deploy parameter<br/>superadminPasswordSecretArn or DRAQEN_SUPERADMIN_PASSWORD_FILE<br/>missing = deploy fails"] --> hook["Bootstrap hook (one tx)<br/>users + local_credentials +<br/>instance_admins is_bootstrap, must_rotate_credential"]
  hook --> login["First login: realm instance, local_bootstrap<br/>forced password rotation + TOTP enrolment"]
  login --> cons

  subgraph cons["Instance console (realm instance, separate from tenants)"]
    wsp["Workspaces<br/>create, suspend, delete 30 d, assign plan"]
    lp["Licences and trials<br/>install .dqlic, dry-run validate"]
    bans["Bans<br/>ban, unban, read-only exceptions"]
    abuse["Trial-abuse flags and bot detections"]
    vch["Vouchers<br/>create, deactivate, redemption count"]
    pm["Plans matrix<br/>edit plan_entitlements"]
    usage["Usage and health"]
    cfgp["Config<br/>instance settings registry"]
    aud["Instance audit"]
  end

  cons -->|"requires atom + reason"| acts["instance.ban.manage, instance.plan.assign,<br/>instance.settings.manage ..."]
  bg["Break-glass link<br/>off by default, 15 min, single use,<br/>MFA still required"] -.-> login
```

Instance admins never receive tenant data permissions and cannot be banned through `workspace_account_state`.

## 7. Billing sync and vouchers

```mermaid
sequenceDiagram
  autonumber
  participant O as Workspace owner
  participant UI as draqen-app billing page
  participant API as api (billing)
  participant PRV as Billing provider (Stripe or manual)
  participant WH as Webhook handler
  participant DB as Postgres
  O->>UI: choose plan, enter voucher code
  UI->>API: POST /v1/vouchers/preview
  API->>DB: vouchers (active, window, redeemed_count below max)
  API-->>UI: effective price preview
  UI->>API: POST checkout
  API->>PRV: create checkout session (seat quantity, discount)
  PRV-->>O: hosted payment page
  PRV->>WH: subscription event
  WH->>WH: idempotency.Do(provider, event id)
  WH->>PRV: re-read subscription (never trust payload order)
  WH->>DB: upsert subscriptions, workspace_plans (plan.changed), voucher_redemptions, workspace_discounts
  WH->>DB: account state to paid (lifts trial, grace or ban), audit
  alt downgrade
    WH->>DB: enqueue billing.apply_downgrade, set over_limit_since
  end
  DB-->>UI: entitlement epoch bump, UI refreshes plan and usage
```

Vouchers are created only by the instance super admin and are ignored on licensed deployments (`404 voucher_unavailable`). Kinds: `percent`, `amount`, `free_months`; scopes: `plan`, `seats`, `workspace`; programs: education, nonprofit, startup, custom. Redemption is race-safe (`UPDATE ... WHERE redeemed_count < max_redemptions`).

## 8. Seat accounting and true-up

```mermaid
flowchart LR
  evs["Member events<br/>invited, activated, suspended, removed"] --> cons["Seat consumer<br/>billing_events with idempotency_key"]
  cons --> qty["billing.sync_seat_quantity<br/>debounced update of provider quantity"]
  daily["billing.seat_snapshot daily"] --> snap[("seat_snapshots<br/>internal, customer, guest, billable, peak")]
  cons --> snap
  snap --> tu["billing.seat_trueup<br/>add seats when EOD or peak exceeds quantity,<br/>no credit for removed seats"]
  tu --> inv["Invoice item at next invoice"]
```

## Legend

| Item | Meaning |
|---|---|
| `trial`, `grace`, `banned`, `paid`, `reinstated` | Account states; `active` and `free` exist in `deployment_licences` for customer-hosted installs |
| `readonly_exception` | Row in `workspace_account_state` that lets reads pass for one scope |
| Diamond | Decision |
| `INST` tables | Instance level (no `workspace_id`): `plans`, `vouchers`, `licenses`, `deployment_licences`, `ban_events` |
