# Decisions register (all open `D-*` items)

Status per item: **open** until the user answers (Stage 1 review Dec 4 2026: rows can lag the answer batches; D-auto-1 and D-auto-11 were corrected, the other `ASK USER` rows were not re-checked against `features/DECISIONS-ANSWERED.md`); every schema already uses the recommended default, so nothing blocks implementation. Columns: id | file | question | recommended default.

| ID | File | Question | Recommended default | Status |
|---|---|---|---|---|
| D-auto-1 | 06-automation-in | What counts as one "rule run" for the monthly quota? | (b) matched executions; no-match, dry-run, blocked, gate checks free | **ANSWERED (Stage 1 review correction Dec 4 2026):** every dispatched rule counts as one evaluation, scheduled rules one per fire (`features/DECISIONS-ANSWERED.md` batch 2 D-F18-2 and the line "Resolved by earlier decisions": D-F18-1 = D-auto-1, decided Nov 16, D-evt-4); the recommended default (b) in this row is superseded |
| D-auto-2 | 06-automation-in | Where does the live rule definition live: copy in `rules.definition` or only in `config_versions`? | (a): dispatch needs no extra join and stays fast | accepted default (technical; planner) |
| D-auto-3 | 06-automation-in | Which evaluations are persisted in `rule_runs`? | (c); "why did it not run" explainer re-evaluates on demand against the retained event; gate passes and failures are never in `rule_runs` (failures are `gate.failed` outbox events); `rule_run.completed | accepted default (technical; planner) |
| D-auto-4 | 06-automation-in | Audit hash chain granularity and purge | (a) | accepted default (technical; planner) |
| D-auto-5 | 06-automation-in | Rate-limit bucket store | (a): no extra infra (ADR-011 sec 7) | accepted default (technical; planner) |
| D-auto-6 | 06-automation-in | Embedding dimension and scope | (a) | accepted default (technical; planner) |
| D-auto-7 | 06-automation-in | Notification retention | (a) per inbox.md open question 1 | **ASK USER** |
| D-auto-8 | 06-automation-in | Retention vs partitions | (a) | accepted default (technical; planner) |
| D-auto-9 | 06-automation-in | Secret storage | (a): cheap, works on-prem with local KEK, one code path | **ASK USER** |
| D-auto-10 | 06-automation-in | Outbox retention and ordering | (a) (changed from the earlier draft to match the catalogue) | accepted default (technical; planner) |
| D-auto-11 | 06-automation-in | Outbound webhook auto-disable threshold | (a), owner notified, one-click re-enable | **ANSWERED (Stage 1 review correction Dec 4 2026):** webhook auto-disable after 5 exhausted deliveries, configurable 3 to 20 (`features/DECISIONS-ANSWERED.md` batch 7, D-F19-7; the answer equals the recommended default, so no patch was needed) |
| D-auto-12 | 06-automation-in | Placeholder users: real `users` rows (status `placeholder`) or separate table | (a): all FKs (assignee, author) work unchanged; merge = reassign job | accepted default (technical; planner) |
| D-auto-13 | 06-automation-in | Unspecified plan numbers (custom_fields.max, webhooks.max_count, translation chars, AI tokens, storage, export | proposals as listed | **ASK USER** |
| D-auto-14 | 06-automation-in | Storage metering method | (a) | accepted default (technical; planner) |
| D-auto-15 | 06-automation-in | Translation cache privacy | (a); toggle `translation_settings.cache_idle_days` (0 = off) | accepted default (technical; planner) |
| D-auto-16 | 06-automation-in | Outbox `idempotency_key` uniqueness across daily partitions | (a) | accepted default (technical; planner) |
| D-auto-17 | 06-automation-in | Catalogue says `rule_run.completed` is emitted "matched or not" | (a) (keeps D-auto-3) | accepted default (technical; planner) |
| D-auto-18 | 06-automation-in | Entitlement namespace and plan-matrix deltas versus `16-editions-and-plans.md` | (a) | accepted default (technical; planner) |
| D-auto-19 | 06-automation-in | `deleted_items` retention policy versus settings key `issues.trash_retention_days` (02/03) | (a) (S13): the setting is the workspace-facing value, `retention_policies` reads it, per-team override = team-scope setting | accepted default (technical; planner) |
| D-evt-1 | events.md | Where do durable event records live? | (a) outbox plus `issue_events`/`audit_log` (outbox rows kept 7 days after relay) | accepted default (technical; planner) |
| D-evt-2 | events.md | `sync_id` allocation | (a) counter row, one id per chunk for bulk | accepted default (technical; planner) |
| D-evt-3 | events.md | Event granularity for issue changes | (a) | accepted default (technical; planner) |
| D-evt-4 | events.md | When do rules run? | (a); defaults that must be atomic (default assignee, SLA start, gates) are services, not rules | accepted default (technical; planner) |
| D-evt-5 | events.md | Suppression for imports and sync | (a) | accepted default (technical; planner) |
| D-evt-6 | events.md | Queue ordering | (a), FIFO only for audit/SIEM | accepted default (technical; planner) |
| D-evt-7 | events.md | Audit write path | (a), admin/security volume is low | accepted default (technical; planner) |
| D-evt-8 | events.md | Extra webhook resource types beyond 12-api (Issue, Comment, Reaction, IssueLabel, Attachment, Project, Project | (a) | accepted default (technical; planner) |
| D-evt-9 | events.md | Retention windows | as listed | accepted default (technical; planner) |
| D-conv-1 | 00-conventions, 06 | `unique(workspace_id, id)` on every tenant table (lint) versus natural primary keys in 06 (`idempotency_keys`, `usage_counters`, `rate_limit_buckets`, `api_usage_hourly`, `daily_job_runs`, `workspace_plans`) | (a) narrow `migrationlint` to composite-FK targets (recommended); (b) add the surrogate `id` to the six tables in 06 (what U81 did in the migration) | **proposal awaiting owner** (batch 5, U81) |
| D-evt-10 | events.md | Notification types beyond the inbox list | (a) | accepted default (technical; planner) |
| D-evt-11 | events.md | Are SLA events ever customer-visible? | (a) | accepted default (technical; planner) |
| D-evt-12 | events.md | Realtime source in Lambda-only mode | (a) in Lambda mode, `LISTEN/NOTIFY` in container mode | accepted default (technical; planner) |
| D-evt-13 | events.md | Payload size policy | (a) | accepted default (technical; planner) |
| D-evt-14 | events.md | Default webhook audience classes | (a) | accepted default (technical; planner) |
| D-evt-15 | events.md | Whether rule runs and fine-grained history events are sent to the analytics sink in full | (a) | accepted default (technical; planner) |
| D-evt-16 | events.md | Rule engine event for CSAT and SLA customer-facing triggers | (a) | accepted default (technical; planner) |
| D-identity-1 | 01-identity-acce | Dynamic atoms. | Recommended: (a), because R12 binds names to the catalogue. | accepted default (technical; planner) |
| D-identity-2 | 01-identity-acce | Seat definition. | Recommended: (a). | **RESOLVED Nov 16: all active humans are seats; `seat_policy` configurable (01 4.1.1)** |
| D-identity-3 | 01-identity-acce | View-as data scope. | Recommended: (b) safest. | **RESOLVED Nov 16: intersection (01 3.25)** |
| D-identity-4 | 01-identity-acce | Plan entitlements for access tools. | Recommended: (a). | accepted default (technical; planner) |
| D-identity-5 | 01-identity-acce | Native SAML provider. | Recommended: (a). | **RESOLVED Nov 17: native SAML and OIDC broker (01 3.5.2)** |
| D-identity-6 | 01-identity-acce | Placeholder claim policy. | Recommended: `auto_verified_email`, restricted to realms of the same member type and allowed domains; stubs are always claimable by magic link on their email. | accepted default (technical; planner) |
| D-identity-7 | 01-identity-acce | Placeholders without email and merge scope. | Recommended: (a). | accepted default (technical; planner) |
| D-identity-8 | 01-identity-acce | "field F on issue type T". | Recommended: (a). | accepted default (technical; planner) |
| D-identity-9 | 01-identity-acce | Cross-company mode semantics. | Recommended: (a). | **RESOLVED Nov 17: organisations inside one workspace (01 3.11, 4.4 L1c)** |
| D-identity-10 | 01-identity-acce | Meaning of `own_only` and third-party apps. | Recommended: creator or assignee, because reporter ownership of customers is handled by visibility mode; (a) apps workspace-owned. | accepted default (technical; planner) |
| D-identity-11 | 01-identity-acce | Source of truth for transition restrictions. | Recommended: (a), because 03's table also supports group and member-type subjects and is already modelled. | accepted default (technical; planner) |
| D-identity-14 | 01-identity-acce | Instance-admin authentication | separate instance realm and `instance_admins` table (01 3.28) | accepted default (decided in 01 v0.5) |
| D-identity-15 | 01-identity-acce | Security-level override audit volume | one `security.override_used` per (actor, level, 5 min) on reads | accepted default (technical); batch 4: U11 audits per issue instead (proposal awaiting owner) |
| D-identity-16 | 01-identity-acce | Weighted seats rounding | round up once per workspace | accepted default (technical) |
| D-identity-13 | 01-identity-acce | Attribution after merge. | Recommended: (a). | accepted default (technical; planner) |
| D-issues-1 | 02-issues-core.m | manual order scope | Recommended: (a); schema uses it; manual drag is only offered in views with no conflicting grouping | accepted default (technical; planner) |
| D-issues-2 | 02-issues-core.m | full-text config | Recommended: (a) because workspaces are multi-language (ADR-009) and generated columns need an immutable config | accepted default (technical; planner) |
| D-issues-3 | 02-issues-core.m | restrictive RLS member-type guards | Recommended: (b) as defence in depth for internal data leaks; fail-closed when the GUC is missing | accepted default (technical; planner) |
| D-issues-4 | 02-issues-core.m | ownership of extra tables | no open choice | accepted default (technical; planner) |
| D-issues-5 | 02-issues-core.m | event granularity and customer history | Recommended: (a) (cheaper filters, per-type webhooks/notifications, exact visibility) | accepted default (technical; planner) |
| D-issues-6 | 02-issues-core.m | history retention defaults | Recommended: thin versions as stated; events kept indefinitely, detach only by an explicit `retention_policies` row | accepted default (technical; planner) |
| D-issues-7 | 02-issues-core.m | max sub-issue depth and undo window | Recommended: depth 5 (workspace setting), undo 24 h, trash 30 days | **ASK USER** |
| D-issues-8 | 02-issues-core.m | denormalised `status_category` and workflow guard cost | Recommended: (a) because tab indexes (Active, Backlog) need it as a partial-index predicate | accepted default (technical; planner) |
| D-issues-9 | 02-issues-core.m | placeholder merge vs immutable history | Recommended: (a) | accepted default (technical; planner) |
| D-issues-10 | 02-issues-core.m | index budget on `issues` | Recommended: (a) at launch, review with `pg_stat_user_indexes` after 30 days | accepted default (technical; planner) |
| D-issues-11 | 02-issues-core.m | worklog day column | Recommended: (a) | accepted default (technical; planner) |
| D-issues-12 | 02-issues-core.m | sharing beats `visibility='internal'` (decided, S7) | Recommended: (a); hide label still wins | accepted default (technical; planner) |
| D-issues-13 | 02-issues-core.m | single customer-org link | Recommended: (a); extra affected customers are `customer_request_issues` in 05 | accepted default (technical; planner) |
| D-plan-1 | 04-planning-view | Which runtime merges Yjs updates for compaction, ProseMirror JSON derivation and text extraction (Go has no ma | (a) Node worker | accepted default (technical; planner) |
| D-plan-2 | 04-planning-view | Where do collab connections and rooms live on AWS serverless? | (a) Postgres UNLOGGED (no extra service, rooms <= 25); switch to (b) behind the `Realtime`/`Collab` interface if connection churn > ~200 writes/s | accepted default (technical; planner) |
| D-plan-3 | 04-planning-view | How do view subscriptions detect "new items start matching"? | (a) poll with `saved_view_subscription_seen`, fed by the catalogue consumer `view-matcher` | accepted default (technical; planner) |
| D-plan-4 | 04-planning-view | Rollup history retention and rebuild precision | (a) | accepted default (technical; planner) |
| D-plan-5 | 04-planning-view | May documents be shared with customers? | (a) | **ASK USER** |
| D-plan-6 | 04-planning-view | KB audiences by customer tier and public domain ownership | (a) | **ASK USER** |
| D-plan-7 | 04-planning-view | DB isolation for token-link reads of issue data | Resolved in 14.1: (a) plus 01's restrictive member-type RLS guards, pre-tenant resolution through `auth.resolve_share` owned by `draqen_auth`, `include_internal` links dropped from v1, `public_snapsho | accepted default (technical; planner) |
| D-plan-8 | 04-planning-view | Custom fields on projects | (a) | accepted default (technical; planner) |
| D-plan-9 | 04-planning-view | One `planning_events` table versus seven per-entity history tables as named in the catalogue stores | (a): one partition job, one retention key; catalogue store names are filters | accepted default (technical; planner) |
| D-plan-10 | 04-planning-view | SLA widget day boundary | (a) (resolved in 12.5) | accepted default (technical; planner) |
| D-plan-11 | 04-planning-view | `issue_events` lacks `team_id` for flow recompute | (a) (resolved: 02 3.24 has `team_id`, S15) | accepted default (technical; planner) |
| D-plan-12 | 04-planning-view | SLA rollup attribution | (a) | accepted default (technical; planner) |
| D-sd-1 | 05-service-desk. | Can a customer contact belong to several customer organisations (consultants)? | (a): `workspace_members.customer_id` single, unique `(workspace_id, user_id)` on contacts; a stub from a free-mail domain has `customer_id` null and is forced to `own` mode (needs 01 Q-1) | **RESOLVED (Batch 1): one organisation per contact**; applied in 05 v0.4 |
| D-sd-2 | 05-service-desk. | How do unknown email senders become tickets' reporters? | (a) stub users (`users.status='stub'`), claimed on first login by magic link | accepted default (technical; planner) |
| D-sd-3 | 05-service-desk. | When a resolved ticket is reopened, does the resolution timer resume or restart? | `resume`, per policy flag `reopen_behavior` | **RESOLVED (Batch 2): resume on reopen**; applied in 05 v0.4 |
| D-sd-4 | 05-service-desk. | Precedence between the hide label, explicit shares, and `visibility=internal` | Hide label wins over everything; a 01 share wins over mode and filter and over `visibility='internal'` (the share is the deliberate act; S7, 02 says the same) | accepted default (technical; planner) |
| D-sd-5 | 05-service-desk. | Is SLA recomputation synchronous (same transaction as the issue change) or asynchronous (outbox consumer)? | In-transaction for create, status, priority, type, team, comment (cheap arithmetic, cached calendars, keeps `issues.sla_*` consistent; consistent with R11, SLA is a service not a rule); async (`events | accepted default (technical; planner) |
| D-sd-6 | 05-service-desk. | Presence store in Lambda-only mode | `UNLOGGED` Postgres table behind `Presence` interface | accepted default (technical; planner) |
| D-sd-7 | 05-service-desk. | Calendar or holiday changes while timers run | Frozen per timer (`calendar_version`), explicit recalc with preview count; holiday ICS refreshed manually | accepted default (technical; planner) |
| D-sd-8 | 05-service-desk. | Precedence of customer/tier pinned policy and calendar over applicability rules | Policy: customer pin > tier pin > applicability rules > `team_issue_types.sla_policy_id` > defaults. Calendar: customer > tier > team > workspace default | accepted default (technical; planner) |
| D-sd-9 | 05-service-desk. | Revenue ranking with multiple currencies and health formula | Convert to the workspace default currency at rollup time using an admin-maintained static rate table in settings (`customer.fx_rates`), weighted-sum health with admin weights | **RESOLVED (Batch 5): workspace currency + admin rate table `customers.fx_rates`**; applied in 05 v0.4 |
| D-sd-10 | 05-service-desk. | Ticket matching by subject token `[DQ-123]` alone, and reply-token plus-addressing | Accept subject token only for participants; plus-address reply tokens supported but `reply_to_mode='same'` by default | accepted default (technical; planner) |
| D-sd-11 | 05-service-desk. | Retention of raw email in S3 | 365 days, workspace configurable (`email.raw_retention_days`) | **RESOLVED (Batch 4): 180 days, `importance` + purge not_important**; applied in 05 v0.4 |
| D-sd-12 | 05-service-desk. | Where does the status "pauses SLA" toggle live given immutable policy versions? | (a): mutable workspace-scope rules, re-evaluated by job `sla.reevaluate_pause` | accepted default (technical; planner) |
| D-sd-13 | 05-service-desk. | Organisation-wide share of one ticket (old `issue_shares.customer_id`) | (b), as 01 3.27 defines it (resolved) | accepted default (technical; planner) |
| D-sd-14 | 05-service-desk. | May customers see their SLA due time? | (a) | **RESOLVED (Batch 1): off by default, toggle `customers.show_sla_due`**; applied in 05 v0.4 |
| D-sd-15 | 05-service-desk. | Microsoft Teams intake source | (a) | accepted default (technical; planner) |
| D-sd-16 | 05-service-desk. | Two domain lists for one customer: `customer_domains` (email resolution) and 01 `domain_join_rules` (auto-join | (a) | accepted default (technical; planner) |
| D-sd-17 | 05-service-desk. | Spelling and scope of customer settings | the column, events and 03's setting enum all use `team` (S5, no mapping); only workspace-scope values of the visibility mode and hide label feed list predicates (customer column wins) | accepted default (technical; planner) |
| D-wfc-1 | 03-workflow-fiel | Draft concurrency: one shared open draft per (domain, subject) or one per user? | Shared draft; unique partial index per subject; editors see "draft by X" banner | accepted default (technical; planner) |
| D-wfc-2 | 03-workflow-fiel | `user_prefs` scope: per workspace or global per user? | Per workspace (RLS stays simple; embedded host usually has one workspace) | **ASK USER** |
| D-wfc-3 | 03-workflow-fiel | Blueprint signature policy for imports | Allow unsigned with explicit confirmation and "unverified" badge; setting `blueprints.require_signature` (default false) | **ASK USER** |
| D-wfc-4 | 03-workflow-fiel | Status deletion replacement: same category only, or any status? | Any live status in the same workflow; different category requires `confirm_category_change` (per issue type override allowed) | **ASK USER** |
| D-wfc-5 | 03-workflow-fiel | Field type-change rollback window | 14 days (`field_change_backups` retained until then) | accepted default (technical; planner) |
| D-wfc-6 | 03-workflow-fiel | Sub-team inheritance: how are the toggles stored? (changed by reconciliation: 01 owns `teams.inherit_flags`, R | `teams.inherit_flags` (01 3.12.1); `setting_defs.inherit_group` names the flag; no `team.inherit.*` keys | accepted default (technical; planner) |
| D-wfc-7 | 03-workflow-fiel | Do `role` scopes participate in the settings chain for all keys? | Only keys declaring `role` in `scopes` (initially `shell.layout`) | accepted default (technical; planner) |
| D-wfc-8 | 03-workflow-fiel | Custom field groups in forms/sidebar | Fixed list; custom fields use `custom` or any fixed group | accepted default (technical; planner) |
| D-wfc-9 | 03-workflow-fiel | Instance default branding storage | DB row (workspace_id NULL) seeded and updated from instance config at deploy | accepted default (technical; planner) |
| D-wfc-10 | 03-workflow-fiel | Role fields in Software blueprint | Seeded hidden (`developer`, `dev_lead`, `product_lead`) | **ASK USER** |
| D-wfc-11 | 03-workflow-fiel | Composer default issue type now that R2 has no `is_default` column on `team_issue_types` | First enabled row by `position` (client still prefers the user's last used type) | accepted default (technical; planner) |
| D-wfc-12 | 03-workflow-fiel | Settings key naming collision between 03's first draft (`customer.*`) and 05 (`customers.*`, `service_desk.*`) | 05's names (table 3.29.1); first-draft keys dropped | accepted default (technical; planner) |


## Triage rule
Items marked **ASK USER** change product behaviour, cost, security posture or what customers see; they are interviewed in batches of five. All other items are technical (storage, indexes, algorithms) and are **accepted at their recommended default under the delegated-autonomy instruction ("near zero blockers")**; any can be reopened. `D-perm-*` rows are tracked in `catalogs/permissions.md` (not auto-extracted above).


## Answers and required patches (running log)
Batch 1 (Nov 16):
| ID | Answer | Required patch (applied in the end-of-interview patch pass) |
|---|---|---|
| D-identity-2 | **All active humans count as seats** (internal, customers, guests); placeholders/stubs/app users still excluded until active. Plus **vouchers/discounts**: created by a super admin of the deployment for workspaces on our hosted servers | 01 `counts_as_seat` generated column drops the member_type condition; add configurable `seat_policy` instance/plan setting (default `all_active_humans`; alternatives `internal_only`, weighted). 06 adds `vouchers`, `voucher_redemptions`, `workspace_discounts` (instance-level, super-admin permissions `instance.voucher.manage`, audit, expiry, percent/amount, plan or seat scope, max redemptions), entitlements and billing page. Feature catalog P4 |
| D-perm-1 | Deny always wins | none (default) |
| D-identity-3 | View-as = intersection with admin's access | none (default) |
| D-perm-8 / D-sd-14 | Customers: you ticked all fields plus "nothing extra by default"; **applied as: customer-visible by default = status, title, description, external comments, priority, issue type, assignee per team setting (team name); labels, components, SLA due are off by default and each is an admin toggle per workspace/team** (confirm if different) | 03 field_configs seed `customer_visible` per this; settings keys `customers.show_labels|components|sla_due|priority|issue_type` |
| D-sd-1 | One organisation per contact | none (default) |

Batch 2 (Nov 16):
| ID | Answer | Required patch |
|---|---|---|
| D-sd-3 | Resume resolution timer on reopen (per-policy flag `reopen_behavior`, default `resume`) | none (default) |
| D-perm-10 | Admins create rules at workspace, team or project level. **Leads (Developer lead, Support lead) may manage rules in their team only if an admin enables it** | new setting `rules.leads_can_manage` (per team, default false) + atom `rule.manage.team` granted to lead roles only when the setting is on; permissions.md matrix updated; admin-automation page shows the toggle |
| D-perm-11 | Elevation needs admin approval; nobody self-elevates | none (default) |
| D-perm-13 | Archive for all internal roles; delete (to trash, 30 days) for Developer lead and Admin; permanent purge Admin only | none (default) |
| D-plan-5 | Documents are internal only in v1 | none (default); customer content = KB |

Batch 3 (Nov 16):
| ID | Answer | Required patch |
|---|---|---|
| D-wfc-4 | Any replacement status; different category requires explicit confirmation | none (default) |
| D-wfc-10 | **Role fields (Developer, Developer lead, Product lead) VISIBLE by default in Software blueprint** | 03 Software blueprint seed: `visible=true` for the three role fields (Support blueprint keeps them hidden) |
| D-auto-1 | **Every rule evaluation counts toward the monthly limit** (not only matched runs) | 06 usage counter counts evaluations (`rule.evaluation`) incl. non-matching; **plan limits in 16 must be revised upward** (Free 100 would be exhausted quickly); dry-run/test runs and gate checks still free (proposal; confirm) |
| D-auto-11 | Auto-disable after retries plus consecutive failures, notify owner, one-click re-enable | none (default) |
| D-issues-7 | Depth 5, undo 24 h, trash 30 days | none (default) |

Batch 4 (Nov 17):
| ID | Answer | Required patch |
|---|---|---|
| D-auto-13 | **Unspecified plan numbers follow Linear's structure** (fetched from linear.app/pricing, Nov 2026): see `16-editions-and-plans.md` section "Linear-aligned plan limits" | 06 section 25 plan x entitlement matrix and seeds updated to the 16 table; billing counts **unsuspended users** like Linear (docs: billing-and-plans); proration true-ups monthly |
| D-auto-1b | Rule limits **keep old numbers** (Free 100, Pro 5,000, Plus 50,000, Enterprise 500,000) **even though every evaluation counts** | RISK noted: evaluations (including non-matching) will exhaust Free/Pro quickly; a "usage meter + warning at 80%" is required; revisit before launch (counters are config, not code) |
| D-identity-5 | **Both**: native SAML in the Go API (our deployments) and OIDC broker support (enterprise customers) | 01 `auth_realms.provider` values: `firebase, oidc, saml, local, magic_link`; SAML SP implementation (metadata, ACS, signed assertions, SLO optional), JIT provisioning, attribute mapping, certificate rotation; broker = an `oidc` realm |
| D-identity-9 | Cross-company = **organisations inside one workspace** (off by default, Enterprise) | none (default) |
| D-sd-11 / D-auto-7 | Raw inbound email retention default **180 days**, read notifications **60 days**, both admin-configurable. **New: admins can delete items and mark them "not important"; a "delete not important" action purges only those to free space** | 05 `email_messages` and 06 `notifications` (and files/attachments, scope to confirm) gain `importance` (`normal`/`not_important`/`keep`) + `marked_by_id`, `marked_at`; purge job `retention.purge_not_important` with preview of freed bytes; retention keys default 180/60 days; `keep` items are exempt from age purge; audit log; permission `retention.cleanup` |

Batch 5 (Nov 17):
| ID | Answer | Required patch |
|---|---|---|
| D-perm-5 | Guest levels: View / Comment / Edit fields (never admin/internal data) | none (default) |
| D-perm-6 | `export.view` for leads and admins (Developer lead, Product manager, Support lead, Admin); workspace export Owner/Admin | none (default) |
| D-perm-15 | **Issue security levels (Jira-style) are IN launch scope** | NEW feature S1: see `features/S1-issue-security-levels.md` (to write) and patches to 01 (permissions), 02 (issues.security_level_id + predicate), 03 (config), 04/06 (rollups, search, export, webhooks, notifications, embeddings must honour levels), catalog entries, UI page `ui/admin-security-levels.md` |
| D-wfc-3 | Unsigned blueprints allowed with confirmation and "unverified" badge; instance setting can require signatures | none (default) |
| D-sd-9 | Workspace currency + admin rate table | none (default) |

Batch 6 (Nov 17):
| ID | Answer | Required patch |
|---|---|---|
| S1 model | Named security levels with allowed people (users, groups, roles, reporter, assignees, customer admins); defaults per team/project/type | see `features/S1-issue-security-levels.md` |
| S1 effects | Fully hidden outside the level everywhere; **dashboards show visible counts and hidden counts separately** ("N restricted issues you cannot see"); audit + notify on level change. Ticked both "admins see all" and "admins need membership": **resolved as setting `security.admins_see_all` (default true: Owners and Admins can see all levels; when false only Owners override and admins need membership)** | S1 doc |
| S1 who sets | **Admins/owners only** (and level owners for membership of their level) | S1 doc |
| D-perm-12 | Access requests: internal members only | none |
| D-plan-6 | KB audiences: per customer org/tier plus public/customers/internal | none (default) |


Status Nov 17: all ASK-USER items answered and patched into files 01-06; remaining items are accepted technical defaults. D-wfc-2 (user_prefs per workspace) accepted at default. Next: merge catalogs (T5), then shared docs and per-module feature docs.
