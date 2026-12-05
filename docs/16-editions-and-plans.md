# Editions and plans (proposal for discussion)

Stage 1 review notes: (1) the whole matrix is a proposal for the owner; only the knowledge base (Plus and above), sub-teams, Free limits and add-ons were answered (PD-TIME-2); SLAs from Plus is NOT an answer: D-F15-6 was an accepted default without interview (DECISIONS-ANSWERED, section "Accepted defaults without interview"; PLT-11). The placement of time tracking and documents (Pro and above) is Proposed / awaiting owner approval; both are owner-confirmed long-term capabilities, so only their plan placement is open. Plan placement of time tracking covers layer 1 only (Proposed / awaiting owner approval, PD-TIME-2); layers 2 to 5 (time capture, timesheet management, cost and billing, resource planning) have no entitlement keys or plan rows (Missing specification), and whether they sit under `time_tracking` or separate keys is an owner question. (2) The rows "Customers, service desk, SLAs, email channel" (Pro basic) and "SLAs ... (Plus)" disagree for SLAs, and the row "Draqen-specific" places the service desk from Plus; the SLA from Plus default (D-F15-6) is Proposed / awaiting owner approval, and the Pro-basic versus Plus conflict is preserved for the owner (PLT-11). Entitlement keys in F16 header (`canned` Pro, `csat` Plus, `email_channel` Pro) follow neither; unresolved, see the Stage 1 backlog. (3) ITSM boundary (Owner-approved, Dec 4 2026, CAP-ITSM-1): separate native ITSM modules have no plan row because they are an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026). Internal workplace and IT requests (the Linear Asks equivalent) have no row of their own: the existing rows for triage rules and responsibility, Slack and email intake (Plus and above) and web forms (Enterprise) are the Linear plan placement mirrored in this proposal (Proposed / awaiting owner approval); whether they apply to internal requests is Missing specification.

Enforcement: server-side entitlements (`feature key -> plan`), never only UI. Self-hosted on-prem uses a signed licence file with the same keys.

| Capability | Free | Pro | Plus | Enterprise |
|---|---|---|---|---|
| Issues, projects, cycles, boards, list, search, comments, labels, roles (built-in) | yes | yes | yes | yes |
| Members | unlimited (Linear model, see below) | per seat | per seat | per seat |
| Custom fields | unlimited (no extra Free cap) | unlimited | unlimited | unlimited |
| Custom roles and permission editing | no | no | yes | yes |
| Gates (no plan cap, incl. Free), rules/automations (runs/month) | rule runs per table below | more | high | unlimited |
| Customers, service desk, email channel (SLAs: see the SLA row below and Stage 1 review note 2 at the top of this file) | no | basic | yes | yes |
| Issue types customisation, workflows per type, terminology | yes (no extra Free cap) | yes | yes | yes |
| Translation and glossary | no | no | yes | yes |
| Knowledge base (entitlement `kb`: internal and customer-portal articles, categories, versions, review flow) | no | no | yes | yes |
| Public knowledge-base site (entitlement `kb_public`: public origin, SEO, sitemap, deflection) | no | no | yes | yes |
| Time tracking, versions, roadmap, documents (comments, versions, **single-editor lock mode**) | no | yes | yes | yes |
| **Live co-editing of documents** (entitlement `docs.collab`, Yjs; **off by default**, needs infra flag `features.collab`) | no | no (add-on) | no (add-on) | **yes (included)** |
| Dashboards and insights | basic | yes | advanced | advanced |
| Git/Slack/Teams integrations | 1 | few | all | all |
| API and webhooks | limited rate | yes | higher | highest |
| AI features (token allowance) | no | small | medium | large / BYO key |
| Audit log, retention, export | no | no | basic | full, long retention |
| SSO (OIDC/SAML), SCIM, IP allow-list, auth realms, customer realms | no | no | OIDC | all |
| Strict data rules (encrypted, shorter local copy on devices; `strict_data_rules`, Nov 20) | add-on (per user) | add-on (per user) | add-on (per user) | yes |
| Draft/publish config, config as code | no | no | yes | yes |
| Cross-company workspace mode, bridge/on-prem link | no | no | no | yes |
| Support | community | email | priority | SLA |

Internal use (our company): all features, no limits (plan = Enterprise-internal).
To decide with you: seat limits, what is free, pricing later. This table is only an expensive-feature mapping.

## Rule limits (decided Nov 16)
| Plan | Rule runs / month | Actions per rule (default) | Rules per workspace (default) | Max delay |
|---|---|---|---|---|
| Free | 100 | 20 | 500 | 30 days |
| Pro | 5,000 | 20 | 500 | 30 days |
| Plus | 50,000 | 20 | 500 | 30 days |
| Enterprise | 500,000 or custom | 20 (raisable) | 500 (raisable) | up to 365 days |
| Internal | unlimited | raisable | raisable | up to 365 days |
Raising actions/rules above defaults shows a cost warning and is audited.

## Seats and discounts (decided Nov 16)
Default seat policy: every active human member counts (staff, customers, guests); placeholders, unclaimed email requesters and app users do not. The policy is configurable per plan (alternatives: internal-only, weighted). Hosted deployments run by us support **vouchers/discounts** created by the instance super admin (percent or fixed amount, seat or plan scope, expiry, redemption limits). Self-hosted licences ignore vouchers.

## Linear-aligned plan limits (decided Nov 17, "set them as Linear does")
Source: linear.app/pricing and /docs/billing-and-plans, read Nov 2026. Our plan names map: Free = Linear Free, Pro = Basic, Plus = Business, Enterprise = Enterprise. Where an earlier Draqen decision conflicts, the earlier decision stays and is marked *.
| Capability | Free | Pro | Plus | Enterprise |
|---|---|---|---|---|
| Members | unlimited (billing counts unsuspended users) | same | same | same |
| Teams | 2 | 5 | unlimited | unlimited |
| Issues | 250 (**archived issues count**, differs from Linear; only deleting frees a slot) | unlimited | unlimited | unlimited |
| File upload size | 10 MB | up to our workspace cap (25 MB, instance cap 100 MB)* | same | same |
| Import/export, API and webhooks, triage, integrations (Git, Slack, Teams) | included | included | included | included (Teams multiple tenants) |
| API rate limits | standard | standard | 2x | 5x |
| Admin roles | included | included | included | included |
| Third-party app management | no | yes | yes | yes |
| Private teams, guest accounts, team owners, advanced authentication | no | no | yes | yes |
| Sub-teams (depth) | no | no | 1 level | 5 levels (01 trigger ceiling raised from 3 to 5) |
| SLAs, triage rules/responsibility, Slack and email intake, support integrations, insights | no | no | yes | yes |
| Releases | no | no | up to 15 pipelines | unlimited |
| Dashboards, web forms, multiple Slack workspaces, private Slack channels, per-channel config | no | no | no | yes |
| SAML/OIDC broker, SCIM (owned by F02, Phase 3; owner-approved Dec 5 2026), IP restrictions, domain claiming, audit log, HIPAA, custom terms, uptime SLA | no | no | no | yes |
| SSO | Google | Google | Google | Google + SAML |
| Draqen-specific (not in Linear): customers/service desk/CSAT, KB, translation/glossary, custom roles, config-as-code, live co-editing of documents (`docs.collab`: Enterprise, or add-on for lower plans, see "Add-ons" below) | defined in the earlier plan table; default placement: service desk and KB from Plus, translation/glossary and custom roles from Plus, config-as-code and cross-company from Enterprise | | | |
Free plan after cancellation behaves like Linear: nothing deleted, creation blocked above 250 issues, members become admins on Free.
Seats: unsuspended users in any role (Linear); our decision adds customers and guests as counted humans (D-identity-2) unless the plan's seat policy says otherwise.
Discount programs to support via vouchers (Linear's examples): education (free for students 1 year / 75% staff), non-profit 75%, startup program 6 months free of the Business equivalent; implemented as voucher types set by the instance super admin.

Issue security levels (S1): Plus and above. Retention "mark not important / delete not important": all plans (storage hygiene), `retention.cleanup` permission for admins.

## Integration amendment (feature docs pass)
- **Knowledge base (F13 D-F13-1, option a):** `kb` and `kb_public` are **Plus** and above, as in the capability table (the earlier note that placed `kb` at Pro in catalogue 1.7 is superseded; `translation` stays Plus, which is also what the KB machine-translation action needs). Free/Pro workspaces get `402 entitlement_required` with `feature = kb`; on a downgrade, public articles stay stored and visible to logged-in customers while the public site is switched off (F13 RULE-36).
- **Dashboards (F23):** `dashboards` Free (basic widgets, personal and shared dashboards), `share_links` (share links and TV tokens) Pro, `dashboards_adv` and `scheduled_reports` Plus, `public_snapshot` Enterprise. This refines row 'Dashboards and insights' above; the Linear-derived row that lists dashboards as Enterprise-only describes Linear and is not used for Draqen.

## Batch 6-8 amendments (Nov 17, product owner answers)
- **Free = Linear's Free limits only** (2 teams, 250 issues, 10 MB uploads). No extra Free caps on terminology, workflows, gates or custom fields; the earlier "few/basic/3 terms/`workflows.max=1`/`gates.max=3`/`custom_fields.max=10`" caps are removed (only plan-independent safety ceilings remain). Rule runs/month stays as decided.
- **Archived issues count** toward the Free 250-issue limit; UI meter text says so.
- **Sub-team depth:** Plus 1 level, Enterprise 5 levels (schema ceiling 5).
- **Workspaces** are created only by the instance super admin; self-service signup flag exists, default off.
- **Seats:** no credit for removed seats mid-term (`billing.credit_removed_seats=false`). **No overage billing in v1**: usage limits pause the feature and notify.
- **Audit sinks at launch:** S3 and webhook (Enterprise full audit streaming); Splunk and syslog right after.
- **Native CRM connectors (Salesforce, HubSpot):** F14 `customers` entitlement (Pro and above) plus integration count limit; connector entitlement keys `crm_salesforce`, `crm_hubspot` default Plus and above.
- **Translation off switches** (per workspace, customer, security level) are part of `translation` (Plus+); they only restrict.

## Code reviews amendment (F29, Nov 18, proposal D-F29-2)
Source: `features/F29-code-reviews.md`; Linear docs `diffs` and `code-and-reviews` read Nov 18 2026. Per team and per project the owner selects the level with settings key `reviews.mode` (`off`, `list`, `full`, `full_ai`; default `list`); the plan only caps what can be selected.
| Capability | Free | Pro | Plus | Enterprise |
|---|---|---|---|---|
| `reviews`: Reviews list, richer PR panel on issues, in-app diff review (comments, approve / request changes, merge, labels, `.gitattributes` categories, stacks), personal code-review settings | no (plain F20 PR links only) | yes | yes | yes |
| `reviews_ai`: AI guided review (Guide tab), Draqen risk score and areas (uses `ai.tokens_per_month`; no overage, the feature pauses at quota) | no | no | yes | yes (BYO key via `ai_byo_key`) |
| Shared token code cache (option 2, off by default, instance flag plus workspace setting) | no | no | yes | yes |
| Audit of every diff read (`reviews.audit_diff_views=all`) | no | no | no | yes (with `audit_log`) |
Plan downgrade: below `reviews` the effective mode becomes `off` (mirror kept 30 days); below `reviews_ai` it becomes `full`. Repos stay opt-in per repository on every plan.

## Realtime transport by plan (Nov 18, **PROPOSAL, unverified**; cost basis F27 6.7a; settings F17 8.6a)
Not decided by the owner; chosen to protect hosted cost. Floors and caps are entitlements read by `realtime.PolicyFor` (effective poll interval = max(requested, `realtime.min_poll_interval_s`, plan floor, server back-off hint)).
| Capability | Free | Pro | Plus | Enterprise | Internal |
|---|---|---|---|---|---|
| Allowed `realtime.mode` | `poll` only (no sockets) | `poll`, `hybrid` | all | all | all |
| Poll interval floor (plan) | >= 5 s | >= 2 s | >= 1 s | >= 1 s | none |
| Push connections per workspace (cap) | 0 | 100 | 500 | 5,000 (raisable) | unlimited |
| `realtime.max_connections_per_user` | n/a | 3 | 3 | up to 10 | up to 10 |
| `list`/`presence` push (push mode) | no | no | yes | yes | yes |
Self-hosted instances use the instance floor and kill switch instead of plan floors. The transport must also exist: `features.push` is `off` by default in CDK (F27 6.11), so on a default deployment every plan polls. Open question D-RT-1: is poll-only on Free acceptable (cost at 5 s is ~$0.06 per daily active user per month)?

## Add-ons and live co-editing (Nov 19, owner decision, binding)
- **Live co-editing is OFF by default everywhere.** Setting `docs.collab.enabled` defaults to `false` (workspace scope, optional team override). Without it documents use the single-editor lock mode (F12 section 12), which works on every plan that has `documents` (Pro and above) and costs nothing extra.
- **Entitlement `docs.collab`** (boolean, new key; the earlier 06 alias `docs.collab` -> `documents` no longer applies): **Enterprise (and Internal) include it**. Free, Pro and Plus do not include it, but the **instance superadmin can enable it per workspace as a paid add-on** (add-on key `docs_collab`, console toggle with audit, F25 7.12). A workspace admin may switch `docs.collab.enabled` on only when the entitlement or the add-on exists; otherwise the switch is disabled with "Ask your instance operator" (and a request button).
- **Add-on billing.** On hosted deployments the add-on is a **line item on the workspace subscription** (price in `billing.addon_prices`, flat per workspace per month proposed, D-F25-13); on licensed or self-hosted deployments it is just a toggle (no billing) and a licence feature `docs.collab` also grants it. Vouchers do not apply to add-ons in v1; no overage billing.
- **Editors per room:** `docs.collab.max_editors_per_room` default 10; workspace admin 2-20; only the instance superadmin above 20, never above the instance hard cap `docs.collab.instance_max_editors` (default 25, the load-tested limit; raising it shows a re-test warning). Viewers beyond the cap join read-only.
- **Infrastructure gate.** Even with the entitlement, co-editing works only on deployments where CDK context `features.collab` is `apigw` or `container` (default `off`, F27 6.11); otherwise the product silently stays in lock mode and the admin switch shows "not available on this deployment".
- **Strict data rules (Nov 20, owner decision D-BDB-8, batch 14).** Entitlement `strict_data_rules` (boolean): **Enterprise (and Internal) include it; Free, Pro and Plus can get it as the add-on `strict_data_rules`** enabled per workspace by the instance superadmin (same mechanism, same audit and `409 already_included` rule as `docs_collab`). The workspace setting `security.strict_data_rules` defaults to **off** and forces the strict browser profile (encryption at rest with a server-issued device key, shorter local retention, no persistent-storage request, no cached attachments, idle wipe, customers minimal); a workspace admin with `security_policy.manage` switches it on only when the entitlement or add-on exists, otherwise the switch is disabled with "Ask your instance operator". If the plan or add-on is lost while it is on, it stays on and can only be switched off. The add-on is **priced per user** (billing model `per_unit`, quantity = billable seats), about 15 per user per month (list price), **owner-approved Nov 21**, and **configurable**: the amount is a catalogue price entry (`billing.addon_prices.strict_data_rules`, set by the instance superadmin in the console), never hardcoded (owner correction Nov 20; the earlier 49 per workspace is withdrawn; `pricing-and-cost-model.md` 2.7). See `browser-database.md` 16, `data-model/06` 32, `features/F17-notifications-realtime.md` 8.9a.
- **Realtime push** (F17, table above) also needs its own deploy flag `features.push` (`off` default, F27 6.11); the plan rows above cap what a workspace may choose, the flag decides whether the transport exists at all.

**Request note for `data-model/06` (not edited here; the 06 owner applies it, same as F12 R-F12-17 and F25 3.2):** (1) new boolean `feature_registry` key `docs.collab` with matrix Free F, Pro F, Plus F, Enterprise T, Internal T, `licensable` true; (2) new table `workspace_addons(workspace_id, addon_key, enabled_by_id, enabled_at, billing_ref, expires_at)` plus `disabled_at`, `disabled_by_id`, `reason`, `version`, primary key `(workspace_id, addon_key)`, RLS tenant-read, writes through `instance.set_addon`; (3) `instance_config` seeds `billing.addon_prices`, `addons.expiry_warn_days`; (4) events `workspace.addon_enabled|disabled|expiring|expired|requested`; (5) job kinds `billing.sync_addons`, `addons.expire`; (6) settings registry (03): `docs.collab.enabled` default false, `docs.collab.max_editors_per_room` (2..100, default 10), `docs.collab.instance_max_editors` (instance, default 25), `docs.lock.*` of F12 R-F12-7.

## Pricing and cost model pointer (Nov 20, proposal)
Cost per company (dedicated, pooled, silo), AWS free-quota capacity, competitor prices and proposed price points are in `pricing-and-cost-model.md` (scenarios in `pricing-model.csv`). **Seat policy DECIDED (owner, Nov 20): everyone counts** (`seat_policy=all_humans`; customers and guests are paid seats). Quantified risk accepted: 1.5x / 4.5x / 15.6x / 75x the Jira Service Management price for a support company with 1 / 5 / 20 / 100 customers per agent (`pricing-and-cost-model.md` 5.5). **Multi-workspace seats (owner-approved Nov 24, batch 27): a person who belongs to two workspaces counts as one seat in EACH workspace; the seat policy is per workspace and there is no cross-workspace seat pool.** The alternatives (`internal_only`, `internal_plus_guests`, `weighted`) are values of the same per-plan setting `seat_policy` (= `billing.seats.policy`) and can be switched with no code change; review after six months of hosted sales. **Database note (Nov 20):** costs now assume Neon (`dbAccess=neon`) as the default database (owner decision). Proposed price points: Free 0, Pro 8, Plus 16, Enterprise from 24 per seat per month billed yearly, 20 % annual discount, minimum 3 paid seats. Infra cost on Neon is about 2.9 to 14.9 per dev company pooled (Scale, 50 companies per deployment) and 22.1 to 44.0 dedicated (Launch) at 10 to 100 users; the always-free quotas cover only about two 10-user companies at 5 s polling.

## Archive tiering entitlement (F30, Nov 20)
Entitlement `archive_tiering` (boolean): Plus and above (D-F30-6); Free keeps everything hot (250-issue cap, archived issues would still count). The workspace feature flag `features.archive` is off by default and enabled by an admin; setting `archive.after_days` 90..1825, default 365. See `features/F30-archive-tiering.md`, `data-model/06` section 31.
