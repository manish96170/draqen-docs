# Data model (draft v0.1)

Status: **Proposed**. Postgres 16+. Feature IDs refer to `02-feature-catalog.md`. Phase tag: P1 = Phase 1 (MVP), P2 = later (tables can be created when the feature starts, never before).

## 1. Conventions (apply to every table)
| Rule | Detail |
|---|---|
| Primary key | `id uuid` generated as **UUIDv7** (time-ordered, index friendly). Humans see keys like `DQ-123`, never UUIDs. |
| Tenancy | Every business table has `workspace_id uuid not null`. Row Level Security: `USING (workspace_id = current_setting('app.workspace_id')::uuid)`. The API sets it per transaction (`SET LOCAL`). A global admin role bypasses it for migrations only. |
| Foreign keys | Composite where it protects tenancy, e.g. `(workspace_id, team_id) -> teams(workspace_id, id)`, so a row can never point at another tenant's row. |
| Timestamps | `created_at`, `updated_at` as `timestamptz`, set by DB (`now()` and trigger). |
| Soft delete | `archived_at`, `deleted_at` (nullable). Hard purge by job after retention (default 30 days for deleted). Needed for undo (B18). |
| Concurrency | `version int` incremented on update; API accepts `If-Match`/`version` to prevent lost updates. |
| Ordering | `sort_key text` using fractional indexing (LexoRank-like) for drag-and-drop without renumbering. |
| Enums | Stored as `smallint` or text with `CHECK`; status categories and priority are fixed sets, statuses themselves are data. |
| Actor | Writes record `actor_type` (`user`/`apikey`/`rule`/`loop`/`system`/`import`) and `actor_id` in events. |
| Naming | snake_case, plural table names, `*_id` FKs, `*_at` timestamps. |
| Migrations | Expand/contract, never edit merged ones (ADR-005). |
| Money/time | No money in core. Durations in seconds (int). |

## 2. Core ERD (Phase 1)
```mermaid
erDiagram
  workspaces ||--o{ teams : has
  workspaces ||--o{ workspace_members : has
  users ||--o{ workspace_members : joins
  teams ||--o{ team_members : has
  teams ||--o{ statuses : defines
  teams ||--o{ issues : owns
  teams ||--|| team_counters : numbers
  statuses ||--o{ issues : "current status"
  issues ||--o{ issues : "parent of"
  issues ||--o{ comments : has
  issues ||--o{ issue_events : logs
  issues }o--o{ labels : tagged
  issues }o--o| projects : in
  issues }o--o| cycles : planned_in
  projects ||--o{ milestones : has
  teams ||--o{ cycles : runs
  issues ||--o{ attachments : has
  custom_field_defs ||--o{ issues : "values in jsonb"
  workspaces ||--o{ rules : has
  rules ||--o{ rule_runs : executes
  workspaces ||--o{ webhooks : has
  webhooks ||--o{ webhook_deliveries : sends
```

## 3. Tables by domain

### 3.1 Tenancy and identity (A1-A3, P1)
| Table | Key columns | Notes |
|---|---|---|
| `workspaces` | id, slug (unique), name, plan, settings jsonb | Tenant root. No `workspace_id` column (it is the id). |
| `users` | id, email (citext, unique), name, avatar_url, status, last_seen_at | Global identity across workspaces. |
| `auth_identities` | id, user_id, provider (`firebase`/`oidc`/`local`), subject, claims jsonb; unique(provider, subject) | One user can have several. Firebase uid goes here (ADR-006). |
| `workspace_members` | workspace_id, user_id, role (`owner`/`admin`/`member`/`guest`), invited_by_id, joined_at | PK(workspace_id, user_id). |
| `invitations` | id, workspace_id, email, role, team_ids[], token_hash, expires_at, accepted_at | |
| `teams` | id, workspace_id, key (e.g. `DQ`, unique per workspace), name, parent_team_id, is_private, settings jsonb (cycles on/off, triage on/off, estimate scale) | `parent_team_id` for sub-teams (P2 use). |
| `team_members` | workspace_id, team_id, user_id, role (`owner`/`member`) | |
| `api_keys` | id, workspace_id, user_id, name, prefix, key_hash, scopes[], last_used_at, expires_at | Shown once; hashed (sha256). (J1) |
| `permission_grants` (P2) | subject_type, subject_id, resource_type, resource_id, permission | Fine-grained schemes later (A4). |

### 3.2 Workflow configuration (C1, C2, P1)
| Table | Key columns | Notes |
|---|---|---|
| `statuses` | id, workspace_id, team_id, name, category (`triage`/`backlog`/`unstarted`/`started`/`completed`/`canceled`), color, position, is_default | Per team, like Linear. |
| `workflow_transitions` (P2) | id, team_id, from_status_id (null = any), to_status_id, rule_set_id | If a team defines none, any transition is allowed. |
| `priorities` | fixed in code: 0 none, 1 urgent, 2 high, 3 medium, 4 low | Stored as `smallint` on issues. |
| `labels` | id, workspace_id, team_id (null = workspace label), parent_label_id (groups), name, color | Unique(name) within scope. |
| `issue_templates` (P2) | id, team_id, name, payload jsonb | |

### 3.3 Custom fields (D1, P1 basic)
| Table | Key columns | Notes |
|---|---|---|
| `custom_field_defs` | id, workspace_id, key (slug, immutable), name, type (`text`/`number`/`date`/`checkbox`/`url`/`select`/`multiselect`/`user`/`multiuser`/`issue_ref`/`project_ref`/`file`), config jsonb (options, min/max), position, archived_at | |
| `custom_field_options` | id, field_id, value, label, color, position | For select types; ids are stable, labels editable. |
| (values) | `issues.custom jsonb` = `{ "<field_id>": value }` | GIN index `jsonb_path_ops`; expression indexes added for hot fields. No EAV table, to keep filters fast. |
| `field_requirements` (P1, feeds C3) | id, team_id, field_key (built-in or custom), required_when (`always`/`on_status_category`/`on_status_id`), status_id/category | Declarative required-field gates evaluated by the rules engine. |

### 3.4 Issues (B1-B3, B5, B7, P1)
| Table | Key columns | Notes |
|---|---|---|
| `team_counters` | team_id (PK), next_number bigint | `UPDATE ... RETURNING` in the same tx gives gap-free numbers per team: key = `teams.key || '-' || number`. |
| `issues` | id, workspace_id, team_id, number, title, description (markdown), description_json jsonb (editor doc), status_id, priority smallint, assignee_id, created_by_id, parent_id, project_id, milestone_id, cycle_id, estimate numeric, due_date date, sort_key, triaged_at, started_at, completed_at, canceled_at, archived_at, deleted_at, custom jsonb, search tsvector (generated), version, created_at, updated_at; unique(team_id, number) | Core table. |
| `issue_labels` | issue_id, label_id | PK both. |
| `issue_relations` | id, issue_id, related_issue_id, type (`blocks`/`relates`/`duplicate`) | Store one direction; inverse derived. (B4, P2) |
| `issue_subscribers` | issue_id, user_id | (B11) |
| `comments` | id, workspace_id, issue_id, parent_comment_id, author_type/author_id, body (md), body_json, edited_at, resolved_at, deleted_at | Threads via parent. |
| `reactions` | id, target_type (`comment`/`issue`), target_id, user_id, emoji | |
| `mentions` | source_type, source_id, user_id | For notifications fan-out. |
| `attachments` | id, workspace_id, issue_id/comment_id, file_id, kind (`file`/`link`), url, title | |
| `files` | id, workspace_id, storage_key, filename, mime, size, sha256, uploaded_by, status | Bytes live in S3/MinIO; presigned URLs. |
| `issue_events` | id (uuidv7), workspace_id, issue_id, actor_type, actor_id, type (`created`/`field_changed`/`status_changed`/`commented`/...), changes jsonb (`[{field, from, to}]`), request_id, created_at | **Append-only**, partitioned by month. Source for activity feed (B7), audit, webhooks, rules triggers, insights. |
| `issue_description_versions` (P2) | issue_id, version, body, editor_id, created_at | (B16) |

Important indexes: `(workspace_id, team_id, status_id, sort_key)` for lists/boards; `(workspace_id, assignee_id) WHERE completed_at IS NULL AND deleted_at IS NULL`; `(project_id)`, `(cycle_id)`, `(parent_id)`; GIN on `search`; GIN on `custom`; trigram index on title for fuzzy/prefix. Partial indexes exclude deleted rows.

### 3.5 Planning (E1-E3, P1 projects; rest P2)
| Table | Key columns |
|---|---|
| `projects` | id, workspace_id, name, slug, description, status (`backlog`/`planned`/`started`/`paused`/`completed`/`canceled`), health, priority, lead_id, start_date, target_date, sort_key, custom jsonb, archived_at |
| `project_teams` | project_id, team_id (a project can span teams) |
| `project_members` | project_id, user_id |
| `milestones` | id, project_id, name, target_date, sort_key |
| `project_updates` (P2) | id, project_id, author_id, health, body |
| `project_dependencies` (P2) | project_id, depends_on_project_id, type |
| `cycles` (P2) | id, team_id, number, name, starts_at, ends_at, completed_at, auto_created bool |
| `cycle_snapshots` (P2) | cycle_id, date, scope, started, completed (daily row for burndown) |
| `initiatives` (GA, batch 27) | id, workspace_id, name, slug, status, health, owner_id, start_date, target_date, latest_update_id (`data-model/04` 5.13; the hierarchy is the join table `initiative_relations`, 5.15, owner-approved Dec 2 2026: several parents allowed, depth <= 5; the project link is the join table `initiative_projects`, 5.16, owner-approved Dec 3 2026) |
| `initiative_updates` (GA, batch 27) | id, initiative_id, author_id, health, body (`data-model/04` 5.14); a project's groups are rows of `initiative_projects` (5.16, Dec 3 2026: a project may belong to several initiatives; `projects` has no `initiative_id` column in production, owner-approved Dec 3 2026; initiative labels are rows of `initiative_label_assignments` (5.17; mechanism decided by the assistant on the owner's delegation and confirmed by the owner Dec 3 2026, batch 39, B39-6 h)) |
| `project_statuses` (launch, batch 27) | id, name, category (5), color, is_default (`data-model/04` 5.12) |
| `releases`, `release_issues` (P2) | version, state, notes, dates; join to issues |
| `documents` (P2) | id, workspace_id, scope (`workspace`/`team`/`project`), scope_id, title, body_json, author_id |

### 3.6 Views, favorites, search (F1-F5, M3)
| Table | Key columns | Notes |
|---|---|---|
| `saved_views` | id, workspace_id, owner_id, team_id?, name, filter jsonb (AST), display jsonb (group, order, layout), shared bool | `filter` is a typed AST (not raw SQL); compiled to SQL by the `search` module. (P1 minimal, P2 sharing) |
| `favorites` | user_id, target_type, target_id, position | |
| `recent_items` (optional) | user_id, target_type, target_id, visited_at | For `O then I`. Could be client-side first. |

### 3.7 Inbox and notifications (H1-H4)
| Table | Key columns |
|---|---|
| `notifications` | id, workspace_id, user_id, type, issue_id/project_id, comment_id, actor_id, payload jsonb, read_at, snoozed_until, archived_at, created_at |
| `notification_prefs` | user_id, workspace_id, channel (`inbox`/`email`/`slack`), type, enabled; digest settings |
| `push_subscriptions` (P2) | user_id, endpoint, keys |

### 3.8 Rules and gates (C3, C5, C6, C10; see `09-automation-rules-and-loops.md`)
| Table | Key columns | Notes |
|---|---|---|
| `rules` | id, workspace_id, team_id?, name, enabled, kind (`gate`/`automation`), trigger jsonb, conditions jsonb, actions jsonb, current_version, created_by_id | Declarative JSON validated by schema. |
| `rule_versions` | rule_id, version, definition jsonb, published_by_id, published_at | Restore (C10). |
| `rule_runs` | id, rule_id, version, trigger_event_id (-> issue_events), status (`passed`/`blocked`/`applied`/`error`/`skipped`), duration_ms, error, created_at | Partitioned by month; retention 90 days. |
| `rule_run_actions` | run_id, seq, action_type, target_type, target_id, result jsonb | |
| `loops`, `loop_runs`, `loop_versions` (Phase 4) | same shape plus `instructions`, `model`, `capabilities jsonb`, `token_budget`, `tokens_used`, `tool_calls jsonb` | |

### 3.9 Customers and intake (G1, G3, P2)
`customers` (id, name, domain, tier, revenue, owner_id, external_refs jsonb), `customer_contacts`, `customer_requests` (id, customer_id, issue_id, source, body, created_by_id), `intake_sources` (id, team_id, type `email`/`form`/`slack`/`api`, config, default_template).

### 3.10 Integrations and delivery (J2, J3, P1 webhooks)
| Table | Key columns | Notes |
|---|---|---|
| `webhooks` | id, workspace_id, url, secret_enc, events[], team_ids[], enabled, created_by_id | HMAC signing. |
| `webhook_deliveries` | id, webhook_id, event_id, status, attempts, next_attempt_at, response_code, response_ms, request_body_ref | Queue + log in one table (ADR-004). |
| `outbox` | id, workspace_id, topic, payload jsonb, created_at, processed_at | Written in the business transaction; relayed to queue/SQS/Tasks. |
| `jobs` | id, queue, payload jsonb, run_at, attempts, locked_by, locked_until, state | Postgres queue (`FOR UPDATE SKIP LOCKED`). |
| `integrations` | id, workspace_id, type (`github`/`gitlab`/`slack`), config_enc, status | |
| `git_links` (P2) | id, issue_id, provider, repo, kind (`branch`/`pr`/`commit`), external_id, url, state | Drives C8. |

### 3.11 Import and migration (J5, P1)
| Table | Key columns | Notes |
|---|---|---|
| `import_jobs` | id, workspace_id, source (`linear`/`jira`/`csv`), status, options jsonb, stats jsonb, started_by_id, started_at, finished_at | |
| `external_refs` | workspace_id, entity_type, entity_id, source, external_id, external_key, external_url; unique(source, external_id, entity_type) | Idempotent re-runs, dual-run sync, and link `DQ-123` old keys. |
| `import_errors` | job_id, row_ref, message | |

Existing scripts at repo root (`linear-import.mjs`, `design-linear-import.mjs`, Jira export scripts) show the field mapping we need to cover. Mapping is documented in the import feature doc.

### 3.12 Platform
| Table | Notes |
|---|---|
| `audit_log` (A6) | Admin/security events: actor, action, target, ip, user_agent. Separate from `issue_events`. Partitioned monthly. |
| `embeddings` (K1, P3) | id, workspace_id, entity_type, entity_id, model, dims, embedding `vector(1024)`, text_hash, updated_at. HNSW index; one row per entity per model. |
| `idempotency_keys` | key, workspace_id, request_hash, response, created_at (TTL). For safe retries on POST. |
| `feature_flags` | key, workspace_id nullable, enabled, payload. |
| `settings` | scoped key/values (workspace, team, user). |

## 4. Key design decisions
1. **Status is per team and data-driven, category is fixed.** Reports and rules use `category`; teams rename statuses freely.
2. **Custom fields in JSONB on the issue**, not EAV. Fast filtering/sorting, simple import, easy webhooks. Cost: need a small query compiler and expression indexes for hot fields.
3. **One append-only `issue_events` table** feeds activity, webhooks, notifications, rules and insights. Everything else is derived. Write path: business change + event + outbox in **one transaction**.
4. **Gates run in the write transaction** (`rules` module) before commit, so they cannot be bypassed by API, UI, import or another rule. Imports can use a `bypass_gates` flag with audit.
5. **Search:** `tsvector` over title/description/comments for F5; trigram for ID/title quick search (`lin123` shorthand: normalise to team key + number); `pgvector` later.
6. **Sub-issues** are a self-FK (`parent_id`); allowed parent/child combinations come from `issue_type_rules`, plus rollup counts maintained by trigger or job.
7. **Cycles are per team**; issue rollover is an action, not a copy. Burndown from `cycle_snapshots`.
8. **Numbers are never reused**; moving an issue to another team assigns a new number and records the old key in `external_refs` (so old links redirect).
9. **No hard dependence on Firebase in the schema**: only `auth_identities`.
10. **Retention:** partitions of `issue_events`, `rule_runs`, `webhook_deliveries` can be detached/dropped per policy; cheap on small RDS/Neon.

## 5. Sizing sanity check (500 issues/week, 200 users)
About 26k issues/year, maybe 10 events and 3 comments per issue: ~400k rows/year across tables, under 1 GB for years. No partitioning needed on day one, but we create `issue_events` partitioned from the start (cheap now, painful later).

## 6. Decisions recorded (Nov 13) and v0.2 changes

| # | Decision | Where it lands |
|---|---|---|
| 1 | Users are **global**; access is per workspace via membership + configurable roles (details in `adr/008-authorization.md`) | 3.1, 3.13 |
| 2 | **Both** estimate styles like Jira: points/t-shirt scale **and** time tracking (original estimate, remaining, time spent via worklogs). Team setting picks which are shown | 3.4, 3.14 |
| 3 | Rich text stored as **editor JSON**; Markdown/plain text derived (`adr/007-rich-text.md`) | 3.4 |
| 4 | External people (customers, guests) can be invited with scoped permissions | 3.13 |
| 5 | Built-in fields **Acceptance criteria** and **Resolution notes** separate from description; admin can make any field required, rename labels, hide/show, set customer visibility | 3.4, 3.15 |
| 6 | Comments have visibility: **internal** vs **external (customer)** | 3.4 |
| 7 | UI i18n plus on-demand content translation with a protected **glossary** (`adr/009-i18n-translation.md`) | 3.16 |
| 8 | Per-workspace policy for 2FA / SSO-required checks at the API (ADR-006 question closed) | 3.1 `workspaces.security_policy` |

### 6.1 Changes to tables above
`issues` gains: `description_json`, `acceptance_criteria_json`, `resolution_notes_json` (jsonb, canonical), `description_text`, `acceptance_criteria_text`, `resolution_notes_text` (derived plain text for search/embeddings), `resolution text` (select value such as Fixed/Won't fix/Duplicate, configurable), `resolved_at`, `estimate_points numeric`, `original_estimate_s int`, `remaining_estimate_s int`, `time_spent_s int` (rollup of worklogs), `reporter_id`, `reporter_customer_id`, `visibility` (`internal`/`customer_shared`), `source_lang char(2)` (detected). The Markdown `description` column is removed (generated on demand, optionally cached in `rich_text_cache`).
`comments` gains: `visibility` (`internal`/`external`), `body_json` is canonical, `body_text` derived, `source_lang`.
`workspace_members` gains: `member_type` (`internal`/`customer`/`guest`), `customer_id` (nullable), `role_id`, `status`, `expires_at` (for time-boxed guests).
`workspaces` gains: `security_policy jsonb` (`require_2fa`, `allowed_auth_providers`, `require_sso_for_domains`, `session_max_age`, `ip_allowlist`, `guest_invites` allowed or not), `default_language`.

### 3.13 Access control (A3, A4, A5; see ADR-008)
| Table | Key columns | Notes |
|---|---|---|
| `roles` | id, workspace_id (null = built-in template), key, name, description, member_type (`internal`/`customer`/`guest`), is_system, base_role_id | Built-ins: Owner, Admin, Developer, Support agent, Product manager, Customer admin, Customer user, Guest (read-only). Admins clone and edit. |
| `role_permissions` | role_id, permission (e.g. `issue.create`, `issue.comment.internal`, `field.resolution_notes.edit`, `workflow.transition.<id>`), effect (`allow`/`deny`), condition jsonb (e.g. `{"own_only":true}`) | Atoms are defined in code; names are stable. |
| `role_assignments` | id, workspace_id, user_id or group_id, role_id, scope_type (`workspace`/`team`/`project`/`customer`), scope_id, expires_at, granted_by_id | Scoped grants; effective permissions = union across scopes, explicit deny wins. |
| `groups`, `group_members` | id, workspace_id, name, source (`manual`/`scim`) | For SCIM/SAML groups (A5). |
| `customers` | id, workspace_id, name, domain(s), tier, owner_id, visibility_mode (`org`/`own`), visibility_filter jsonb | Customer organisations (G1). |
| `customer_members` | customer_id, user_id, is_admin | Customer admin can invite/manage users of own org only. |
| `issue_shares` | issue_id, customer_id or user_id, level (`view`/`comment`/`edit`), expires_at | Which external parties can see an issue. |
| `visibility_policies` (P2) | id, workspace_id, resource (`issue`/`field`/`comment`), rule jsonb | Attribute rules, e.g. "customer sees issues where reporter_customer_id = their org". |
| `access_log` (P2) | actor, action, resource, decision, reason | Optional decision log for sensitive denies (A6). |

### 3.14 Time tracking (E7 plus Jira parity)
| Table | Key columns |
|---|---|
| `worklogs` | id, workspace_id, issue_id, user_id, started_at, seconds, description, visibility (`internal`/`customer`), created_at |
| `estimate_scales` | id, team_id, kind (`points`/`tshirt`/`hours`), values jsonb |
Rollup `issues.time_spent_s` maintained transactionally; `remaining_estimate_s` auto-reduced per team setting (as in Jira) or manual.

### 3.15 Field configuration (D2, "required from admin panel")
| Table | Key columns | Notes |
|---|---|---|
| `field_configs` | id, workspace_id, team_id (null = default), issue_type_id?, field_key (built-in or custom id), label_override jsonb (`{"en":"Acceptance criteria","es":"..."}`), help_text jsonb, visible bool, customer_visible bool, customer_editable bool, required_mode (`never`/`always`/`on_create`/`on_transition`), required_on_status_ids[], required_on_category, default_value jsonb, position | One row per field per scope; resolved by walking issue type -> team -> workspace. Replaces `field_requirements` from v0.1. |
| `comment_policies` | team_id, status_id/category, require_comment bool, require_visibility (`internal`/`external`/`any`) | "Resolution needs an external comment" style gates. |
Built-in field keys: `title`, `description`, `acceptance_criteria`, `resolution_notes`, `resolution`, `priority`, `assignee`, `due_date`, `estimate_points`, `original_estimate`, `labels`, `project`, `cycle`, ...
Gates in `rules` read `field_configs` when a transition happens, so "required" is enforced by API and import, not only by the UI.

### 3.16 Language and translation (ADR-009)
| Table | Key columns | Notes |
|---|---|---|
| `languages` | code (`en`, `es`, `pt-BR`), name, rtl bool, enabled | Enabled per workspace via `workspace_languages`. |
| `user_prefs` | user_id, ui_language, content_translate_mode (`off`/`on_demand`/`auto`), translate_to | |
| `ui_string_overrides` | workspace_id, key, language, value | Admin renames "Issue" -> "Ticket", etc. (labels per language). |
| `glossaries` | id, workspace_id, name, scope (`workspace`/`team`/`customer`), scope_id, version int | |
| `glossary_entries` | id, glossary_id, source_lang, term, match (`exact`/`case_insensitive`/`whole_word`), mode (`keep`/`replace`), translations jsonb (`{"es":"...", "fr":"..."}`), notes | `keep` = never translate; `replace` = force this text in each target language. |
| `translation_cache` | key (hash of text, source, target, glossary_version, provider), workspace_id, translated_text, provider, created_at, hits | Saves cost; invalidated by glossary version. |
| `translation_usage` | workspace_id, month, provider, chars | Budget caps and billing. |

### 3.17 Issue types and terminology (nothing hardcoded)
| Table | Key columns | Notes |
|---|---|---|
| `issue_types` | id, workspace_id, team_id (null = workspace-wide), key, name jsonb (per language), plural_name jsonb, description, icon, color, level smallint (hierarchy level: higher = bigger, e.g. 2 epic, 1 issue, 0 sub-issue), is_default_for_create bool, is_active, position | Names are data: admin may call level 1 "Issue", "Task" or "Ticket", and level 0 "Sub-issue". |
| `issue_type_rules` | parent_type_id, child_type_id | Which type may be a child of which. Replaces the fixed depth limit; service also enforces max depth setting. |
| `issues.issue_type_id` | FK | Required. Field config (3.15) can vary per type. |
| `workflows` | id, workspace_id, name; `workflow_statuses`, `workflow_transitions` | A team (or type) is bound to a workflow; allows different status sets per type (P2, but `issues.status_id` stays). |
| `terminology` | workspace_id, key (`issue`,`sub_issue`,`project`,`cycle`,`team`,`customer`,...), language, singular, plural | Global product vocabulary the admin can rename; UI reads it everywhere. Builds on `ui_string_overrides`. |
| `workspace_blueprints` | id, key, name, definition jsonb | Starter packs applied when a workspace is created: types, statuses, roles, fields, terminology, templates. Examples: "Software team", "Customer support", "Blank". Editable defaults; applying is a one-time copy (workspace owns data afterwards). |

### 3.18 Authentication realms (per workspace, configurable; supersedes ADR-006 point 4 wording)
| Table | Key columns | Notes |
|---|---|---|
| `auth_realms` | id, workspace_id, name, member_type (`internal`/`customer`/`guest`), provider (`firebase`/`oidc`/`local`/`magic_link`), config jsonb (project id or issuer, audience, jwks url, tenant id, allowed email domains, 2FA policy), is_default, enabled | A workspace may define several. Token verification looks up the realm by `iss`/`aud`, then maps `sub` to `auth_identities`. |
Typical setups the admin can choose: (a) customers use the same Firebase project as staff, `member_type=customer` set at invite; (b) separate Firebase project or Identity Platform tenant for customers; (c) customers use their own company IdP (OIDC/SAML) via `oidc`; (d) email magic link; (e) local password. `auth_identities` gains `realm_id`.

### 6.2 Changes from Round 1-3
- `issue_assignees(issue_id, user_id, is_primary, added_at)`; `issues.assignee_id` mirrors the primary.
- `components`, `issue_components` (see R3.4).
- `versions(id, workspace_id, team_id/project_id, name, status, release_date)`, `issue_versions(issue_id, version_id, kind affects|fix)` (Phase 2).
- `workspaces.settings` and `teams.settings` use the inheritance pattern X1: effective value = team override, else workspace, else blueprint default; API returns both `value` and `source`.
- Instance-level `multi_company_mode` plus `organizations` table (A15) when enabled; every workspace row still carries `workspace_id` RLS.

### 6.3 Origin tracking
`issues`, `comments`, `projects`, `cycles`, `customers` gain `origin` (`native`/`imported`/`synced`), `origin_source`, `import_job_id`. `external_refs` keeps the external id and URL. System label "Migrated" (`labels.is_system=true`, `system_key='migrated'`) is auto-applied by the importer.

### 6.4 Role fields and comment settings (from issue detail round)
- `team_role_defaults(team_id, field_id, user_ids[], group_id)` and `project_role_defaults(project_id, field_id, user_ids[])`: defaults copied into new issues when empty (inheritance X1: issue > project > team > workspace).
- `checklist_items(id, issue_id, text, done, position)`.
- `comment_settings` is part of workspace/team settings jsonb (see `ui/issue-detail.md` section 6).
- `custom_field_defs.is_role_field bool` marks fields shown in the People group.

### 6.5 Settings added
`teams.settings.duplicate_behavior`, `teams.settings.show_assignee_to_customers`, workspace default for both (X1). A default "Duplicate" status (category canceled) is seeded by blueprints.

### 6.6 Drafts and notification prefs
`issue_drafts(id, workspace_id, user_id, team_id, payload jsonb, updated_at, expires_at)`; `notification_prefs` gains `locked_by_admin bool`, `set_by_type` (`user`/`admin`/`default`).

### 6.7 Workflows per issue type (supersedes statuses-per-team in 3.2)
- `workflows(id, workspace_id, name, description, is_system)`; `statuses.workflow_id` replaces `statuses.team_id` (a status belongs to a workflow; status ids are unique per workflow; shared statuses are allowed by referencing the same workflow).
- `team_issue_types(team_id, issue_type_id, workflow_id, enabled, position)`: issue types are workspace-level, enabled per team, each with the team's chosen workflow (default = team default workflow `teams.default_workflow_id`).
- `workflow_transitions(workflow_id, from_status_id, to_status_id, ...)`; strict/free mode stays a team setting.
- `issues.status_id` must belong to the workflow resolved for (team, type); changing type triggers a status-mapping step (UI prompts mapping by category).
- `status_visibility(status_id, team_id, scope_type group|role|member_type, scope_id, hidden bool)`: hide a status from a whole team, from developers, or from support agents (hidden = cannot select or see it as a column/option; issues already in it stay visible read-only where the user may view them).
- Status deletion requires a replacement: `status_deletions(id, status_id, replacement_per_category jsonb, issue_count, audit)`; applied as one audited batch job.

### 6.8 Field config extensions
`field_configs` gains: `editable_by jsonb` (roles/groups allowed to edit; default = anyone who can edit the issue), `placement jsonb` (`create_form`, `issue_sidebar`, `list_default_column`, `board_card`), `group_key` (form/sidebar group), `required_on_status_ids[]`, `required_on_category`. Resolution order of layers: workspace default -> team -> issue type -> team+type; the most specific row wins per attribute (attribute-level merge, not row-level). `field_usage` view reports issues/rules/views/gates referencing a field. `custom_field_defs.archived_at`; type change runs a conversion job with preview (`field_conversions`).

### 6.9 Blueprints and branding
`blueprints`, `workspace_blueprint_applications` (see ui/admin-workspace.md 3). `branding(scope instance|workspace, scope_id, logo_file_id, favicon_file_id, tokens jsonb, custom_domain, domain_verified_at, email_templates jsonb, footer jsonb)` with inheritance instance -> workspace. `workspace_regional(workspace_id, default_language, enabled_languages[], timezone, formats jsonb, first_weekday, working_days, business_hours jsonb)`. Terminology limited to the 14 renameable terms.

## 7. Remaining open questions
1. Workspace-per-customer-org vs customers inside one workspace: proposal is `customers` inside our workspace (3.13).
Closed: customer login is configurable per workspace (3.18). Issue types are in Phase 1 and fully configurable (3.17).
Further questions are tracked in `14-discovery-questions.md`.
