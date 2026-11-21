# Interview patches (Nov 16-17): binding changes to apply per domain

Source of truth: answers in `98-decisions-register.md` and `features/S1-issue-security-levels.md`, plus `16-editions-and-plans.md` ("Linear-aligned plan limits", "Seats and discounts"). Apply to your domain file and your addenda files (`catalogs/addenda/<NN>-events.md`, `<NN>-permissions.md`). Do not edit other domains' files. Where another domain must change, put it under `## Requests to other domains` and also check that domain's own patch list below (they are all being patched in parallel).

## P01 identity-access (file 01)
1. Seats: `workspace_members.counts_as_seat` = active status for ANY member_type (internal, customer, guest), human users only; placeholder/stub/app users never count; add instance/plan setting `seat_policy` (`all_active_humans` default, `internal_only`, `weighted` with weights per member_type); billing counts **unsuspended** users (Linear model). Document the seat query and seat-change events for proration (06 consumes).
2. SAML: add `saml` to `auth_realms.provider`; full SP design in data (idp metadata, entity ids, ACS URL, signing/encryption certs with rotation, attribute mapping to email/name/groups, JIT provisioning, forced reauth, optional SLO); OIDC realm doubles as the "broker" option; both usable per realm; tables `saml_realm_config` (or jsonb schema documented) and cert storage via 06 secrets.
3. Security levels (S1): add the visibility layer to 4.4 (after team privacy, before customer layer) using `issues.security_level_id` with `security_level_members` (owner of tables: **02**, see P02; you only define the predicate function contract and the override logic with `security.admins_see_all` setting from 03); dynamic subjects (`reporter`, `assignees`, `customer_admins_of_issue_customer`); owner override audited.
4. Permission model facts to reflect: deny always wins (D-perm-1); view-as = intersection (D-identity-3); elevation = admin approval only; access requests internal-only (D-perm-12); guest access levels `view|comment|edit` (never admin/internal); rule delegation: atom `rule.manage.team` for lead roles is only effective when team setting `rules.leads_can_manage` is true (read from 03 settings); delete defaults: archive for all internal roles, delete for Developer lead + Admin, purge Admin only; export.view default for Developer lead, Product manager, Support lead, Admin.
5. Cross-company mode = `organizations` inside one workspace (Enterprise, off by default): confirm tables and the visibility predicate layer for organisation separation.
6. Instance super-admin concept: role `instance_admin` (not workspace role) with permissions `instance.voucher.manage`, `instance.workspace.manage`, `instance.config.manage`; data in 06; define how instance admins authenticate (separate realm) and how they are barred from tenant data.
7. Customer contacts belong to exactly one organisation (D-sd-1).

## P02 issues-core (file 02)
1. S1: `security_levels`, `security_level_members`, `security_default_rules` tables are OWNED BY 02 (define fully per `features/S1-issue-security-levels.md` section 2, with indexes, RLS, events, permissions); `issues.security_level_id` with composite FK and partial index `(workspace_id, security_level_id) WHERE security_level_id IS NOT NULL`; the predicate fragment used by every list/get; sub-issue inheritance rule; invariant that comments/attachments/worklogs/events inherit the level; merge/duplicate rules; subscribers removed on level change; `issue.security_level_changed` event.
2. Delete defaults and undo: depth 5, undo 24 h, trash 30 days (as already); archive vs delete atoms as in P01.4.
3. Retention importance: `files`/`attachments` gain `importance` (`normal`/`not_important`/`keep`), `marked_by_id`, `marked_at` (confirm scope for files only; comments and issues are NOT markable).
4. Dashboard-safe counting support: provide `security_level_id` on issues so rollups (04) can split counts.

## P03 workflow-fields-config (file 03)
1. Software blueprint: role fields Developer, Developer lead, Product lead **visible by default** (Support blueprint keeps them hidden). Update seeds and D-wfc-10.
2. Customer visibility defaults seeded in `field_configs`/settings: visible to customers = status, title, description, external comments, priority, issue type, assignee per team setting (`team` display by default); **off by default**: labels, components, SLA due; settings keys `customers.show_labels|components|sla_due|priority|issue_type` (workspace and team scope) registered in the settings registry.
3. New settings keys: `rules.leads_can_manage` (team, default false), `security.admins_see_all` (workspace, default true), `security.show_hidden_counts` (workspace, default true), `retention.email_raw_days` (180), `retention.notification_days` (60), `rules.max_delay_days` (30), `customers.currency` and rate table `customers.fx_rates`, `seat_policy` mirror if workspace-scoped (instance-level owner 06).
4. Status deletion: any replacement status; different category requires `confirm_category_change` (already default); no change needed besides confirming.
5. Blueprints: unsigned imports allowed with confirmation and "unverified" badge; instance setting `blueprints.require_signature`.
6. Security default rules reference: blueprints may seed `security_levels` (empty by default) and `security_default_rules` via the apply mechanism (tables owned by 02).

## P04 planning-views-content (file 04)
1. S1 dashboards: every rollup family gains `security_level_id` as a dimension; the Analytics interface returns `{visible: ..., hidden_count: n}` per query; widget contract and UI annotation; setting `security.show_hidden_counts`; CSV export includes split.
2. Documents internal only in v1 (customer sharing deferred): remove customer share targets for documents; KB remains the customer content channel; KB audiences per org/tier (`kb_audience_scopes`) confirmed.
3. Saved view filter schema gains field `security_level`; share links and roadmap/release shares must never expose restricted issues (predicate applies, restricted rows excluded and counted separately only where the share is internal).
4. Embeddings for docs/KB unaffected; issue embeddings carry level (06).
5. Currency: rollups use workspace currency with admin rate table (setting from 03).

## P05 service-desk (file 05)
1. Reopen: resume resolution timer (`reopen_behavior` default `resume`); SLA due time visible to customers OFF by default (setting `customers.show_sla_due`).
2. Email retention default 180 days (`retention.email_raw_days`), `email_messages.importance` (`normal`/`not_important`/`keep`) with `marked_by_id/marked_at`; "delete not important" purge preview; notification importance is 06's.
3. Contact belongs to one organisation; stub users; customer revenue currency conversion with workspace currency and rate table (setting `customers.fx_rates`), health formula uses converted values.
4. Customers cannot file access requests; guests either (D-perm-12).
5. Confirm customer-visible defaults match P03.2 (status, title, description, external comments, priority, issue type, assignee per team setting); labels/components/SLA due off by default.
6. Restricted (security-level) issues: customers never see them unless dynamic member `customer_admins_of_issue_customer`; queue views and SLA reports exclude/split restricted per P04.1.

## P06 automation-integrations-platform (file 06)
1. **Vouchers/discounts** (new): instance-level tables `vouchers(id, code, kind percent|amount|free_months, value, currency, scope plan|seats|workspace, plan_keys[], max_redemptions, redeemed_count, valid_from, valid_to, created_by_id instance admin, program education|nonprofit|startup|custom, active)`, `voucher_redemptions(voucher_id, workspace_id, redeemed_by_id, redeemed_at, expires_at)`, `workspace_discounts(workspace_id, source voucher|manual, kind, value, starts_at, ends_at)`; permission `instance.voucher.manage`; only for workspaces on our hosted deployment (licence-file deployments ignore them); events `voucher.created|redeemed|expired`; audit.
2. Billing/seat accounting: `seat_snapshots` (daily count by member_type), `billing_events` for proration true-ups (add/suspend user), `subscriptions` mirror for the external payment provider (provider-agnostic: `billing_provider`, `external_customer_id`, `external_subscription_id`, status, period, seats); invoices are mirrored read-only.
3. Plan x entitlement matrix: rebuild section 25 from `16-editions-and-plans.md` "Linear-aligned plan limits" (teams 2/5/unlimited, issues 250/unlimited, upload 10 MB Free, API multipliers 1x/1x/2x/5x, features per plan as the table; Draqen-specific placement as stated) and keep rule limits (Free 100, Pro 5,000, Plus 50,000, Enterprise 500,000, internal unlimited).
4. **Rule evaluations count** toward quota (D-auto-1 answer: every evaluation counts, including non-matching; dry-run/test runs and gate checks free): update counters (`rule.evaluation`), add usage meter with warnings at 80% and 100%, pause behaviour at limit (notify, never silent), per-rule evaluation sampling is NOT allowed (exact counts).
5. Retention importance: `notifications.importance` (`normal`/`not_important`/`keep`), job `retention.purge_not_important` (preview bytes freed, executes deletion of only `not_important`, honours `keep`), permission `retention.cleanup`, defaults: notifications 60 days, raw email 180 days (setting keys from P03.3), `keep` exempt; admin UI "mark not important / delete not important" with audit.
6. Webhooks: events for restricted issues suppressed unless webhook opted in `include_restricted` (creator must see the level); `include_internal` opt-in as decided.
7. Rule delegation: `rules.leads_can_manage` per team; rules scope workspace/team/project; leads only when enabled by admin.
8. SAML/native: secrets/cert storage and rotation jobs for 01's SAML; OIDC broker needs no extra tables.
9. Webhook auto-disable after retries and consecutive failures, owner notified (as before).
10. Audit: `security.override_used`, voucher and retention cleanup events; SIEM stream includes them.
11. Notification retention default 60 days, email raw 180 days (D-auto-7, D-sd-11).

## PCAT catalogs (events/permissions)
Each domain adds to its own addenda: new atoms `security.level.read|manage|assign|override`, `security.default.manage`, `security.audit.read`, `instance.voucher.manage`, `instance.workspace.manage`, `retention.cleanup`, `rule.manage.team` (verify existing), and events `security_level.*`, `issue.security_level_changed`, `security.override_used`, `voucher.*`, `retention.cleanup_executed`, `seat.changed`, `billing.*` as needed. 02 owns S1 events/atoms; 06 owns vouchers/retention/billing; 01 owns instance-admin atoms.
