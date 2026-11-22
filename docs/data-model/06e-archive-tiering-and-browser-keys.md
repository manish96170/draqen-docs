# Data model: 06e archive tiering and browser store keys (sections 31 and 32)

Split out of `06-automation-integrations-platform.md` in round 3 (DEC-4, mechanical, no content change). Section numbers, table names, migration tags and the domain key `06` are unchanged; the DB explorer still shows these tables under domain 06. The generated DDL of all 06 files is `db/ddl/06-automation-integrations-platform.sql`.

## 31. Archive tiering (F30, Nov 20): cold storage for old closed issues

Owner of this section: 06 (platform), written for `features/F30-archive-tiering.md`. Owner decision (batch 13, Nov 20): issues closed more than `archive.after_days` (default 365) move from hot Postgres to object storage; the `issues` row stays as a **stub** so keys, links, parent and relation pointers and title search keep working. Feature flag `features.archive`, default off. Migrations: `db/migrations/platform/0040_archive_tiering.sql` (tags continue the section 22 numbering of this file).

### 31.1 Overview and ownership
| Table | Purpose | Written by |
|---|---|---|
| `archive_manifests` | one row per archive object (one JSONL file of zstd frames per workspace, month and sequence) with checksum, size, key reference and state | job `archive.tier_issues` and `archive.rewrite_object` |
| `archive_runs` | one row per workspace and day: cutoff, counters, state (idempotence and admin visibility) | job `archive.tier_issues` |
| `archive_tombstones` | pending and applied removals of single issues inside immutable archive objects (GDPR erasure, retention purge, legal removal) | erasure and purge paths, job `archive.rewrite_object` |
| `issue_external_ids` (31.9) | every external or source id an issue has from migration (Jira key, Linear identifier and uuid, GitHub or GitLab ref, other importer ids); searchable on stubs (D-F30-3, owner decision Nov 20) | importers (same transaction as `external_refs`), sync connectors, F04 manual add |
| `issue_archive_search` (31.10) | 1:1 search projection of a stub: settings version and the optional description excerpt | job `archive.tier_issues`, job `archive.rebuild_stubs` |
| `issues` (additive columns, 31.5) | stub marker and archive pointer | job and restore path |

Archived content = the issue row payload (`description_json`, `description_text`, `acceptance_criteria_json`, `resolution_notes_json`, `custom`) plus the child rows keyed by `issue_id` that carry content: `comments` (with `reactions`, `mentions`), `attachments` metadata and, via the object store, the files themselves are **not** copied (they stay in the files bucket with their own retention; the archive record keeps the file ids), `checklist_items`, `worklogs`, `issue_events` (history), `issue_text_versions`, `issue_versions`, `field_change_backups`, `issue_undo_entries`, `issue_sla`/`issue_sla_pauses`, `email_messages` and `issue_email_participants`, `csat_*`, `git_links`, `chat_thread_links`. Rows that other tables point at and that are cheap stay hot: `issue_assignees`, `issue_labels`, `issue_components`, `issue_relations`, `issue_subscribers`, `cycle_completion_items`, `customer_request_issues`, `kb_deflections`, `notifications` (user inbox rows keep their own retention). The exact per-table decision (archive, keep hot, drop) is the F30-U02 inventory and is validated by the S12 spike.

### 31.2 `archive_manifests`
**Tier:** GA

```sql
CREATE TABLE archive_manifests (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  period date NOT NULL CHECK (period = date_trunc('month', period)::date),   -- month of closed_at (UTC)
  seq smallint NOT NULL DEFAULT 1,                                            -- several objects per month when one exceeds 256 MB
  store_ref text NOT NULL,                                                    -- ObjectStore adapter id, e.g. 's3:archive' (ADR-014)
  object_key text NOT NULL,                                                   -- ws/<workspace_id>/issues/<yyyy>/<mm>/<seq>.jsonl.zst-frames
  index_key text NOT NULL,                                                    -- sidecar index object: issue_id, key, offset, length, sha256 per frame
  format text NOT NULL DEFAULT 'jsonl_zstd_frames' CHECK (format IN ('jsonl_zstd_frames')),
  schema_version smallint NOT NULL DEFAULT 1,
  issue_count int NOT NULL CHECK (issue_count >= 0),
  byte_size bigint NOT NULL CHECK (byte_size >= 0),
  sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),                     -- of the whole object, checked before any hot row is cleared
  data_key_enc bytea NOT NULL,                                                -- per-object data key wrapped by the workspace key (tenant_data_keys); never the plain key
  key_epoch int NOT NULL,
  state text NOT NULL DEFAULT 'writing' CHECK (state IN ('writing','verified','live','rewriting','deleted')),
  verified_at timestamptz NULL, deleted_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, object_key),
  UNIQUE (workspace_id, period, seq)
);
-- RLS-STD
CREATE INDEX ix_am_period ON archive_manifests (workspace_id, period DESC) WHERE state IN ('verified','live');
CREATE INDEX ix_am_open ON archive_manifests (updated_at) WHERE state IN ('writing','rewriting');   -- janitor for abandoned writes
```
Indexes: `ix_am_period (workspace_id, period DESC) WHERE state IN ('verified','live')` (manifest list for the admin page and rewrite jobs); `ix_am_open (updated_at) WHERE state IN ('writing','rewriting')` (janitor for abandoned writes).

State flow: `writing` (object upload) -> `verified` (read back, checksum and frame count equal) -> `live` (hot rows cleared, stubs point here). `rewriting` while a tombstone batch is applied; `deleted` after the whole object is purged (workspace deletion or all issues erased). Events: `archive.object_written`, `archive.object_deleted` (audit_log; see `catalogs/addenda/F30-events.md`).

### 31.3 `archive_runs`
**Tier:** GA

```sql
CREATE TABLE archive_runs (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  day date NOT NULL,
  cutoff timestamptz NOT NULL,                        -- now() - archive.after_days at run start
  state text NOT NULL DEFAULT 'running' CHECK (state IN ('running','done','partial','failed','skipped')),
  skip_reason text NULL CHECK (skip_reason IN ('flag_off','legal_hold','banned','object_store_down','lock_busy')),
  candidates int NOT NULL DEFAULT 0, archived int NOT NULL DEFAULT 0, failed int NOT NULL DEFAULT 0,
  bytes_written bigint NOT NULL DEFAULT 0, hot_bytes_freed_estimate bigint NULL,
  cursor jsonb NULL,                                  -- {closed_at, id} resume position
  error_code text NULL, finished_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, day)
);
-- RLS-STD
CREATE INDEX ix_ar_day ON archive_runs (workspace_id, day DESC);
```
Indexes: `ix_ar_day (workspace_id, day DESC)` (admin history). Retention: 400 days (SYS purge, same job as `daily_job_runs`). Idempotence: the unique `(workspace_id, day)` makes a re-delivered job resume the same run.

### 31.4 `archive_tombstones`
**Tier:** GA

```sql
CREATE TABLE archive_tombstones (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  issue_id uuid NOT NULL,                             -- no FK: the stub may already be purged
  manifest_id uuid NOT NULL,                          -- composite FK archive_manifests
  reason text NOT NULL CHECK (reason IN ('erasure_request','retention_purge','workspace_delete','legal_removal')),
  requested_by_id uuid NULL, requested_at timestamptz NOT NULL DEFAULT now(),
  state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','applied','blocked_legal_hold')),
  applied_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, issue_id, manifest_id)
);
-- RLS-STD
CREATE INDEX ix_at_pending ON archive_tombstones (workspace_id, manifest_id) WHERE state = 'pending';
```
Indexes: `ix_at_pending (workspace_id, manifest_id) WHERE state = 'pending'` (rewrite job input).

A pending tombstone hides the issue immediately (the read path checks it); the physical removal happens when job `archive.rewrite_object` rewrites the object without that frame (batched, at most once a day per object, and within 30 days of the request). Retention: applied rows kept 400 days as the erasure record (no personal data: ids only).

### 31.5 Additive columns on `issues`
```sql
ALTER TABLE issues
  ADD COLUMN storage_tier text NOT NULL DEFAULT 'hot' CHECK (storage_tier IN ('hot','archived')),
  ADD COLUMN archive_manifest_id uuid NULL,           -- composite FK archive_manifests(workspace_id, id) ON DELETE RESTRICT
  ADD COLUMN archive_offset bigint NULL,              -- byte range of this issue's frame in the object
  ADD COLUMN archive_length int NULL,
  ADD COLUMN tiered_at timestamptz NULL,              -- when the job cleared the hot payload
  ADD COLUMN archive_exempt_until timestamptz NULL,   -- set by admin unarchive: the job skips the issue until then
  ADD CONSTRAINT issues_archive_ptr CHECK ((storage_tier = 'archived') = (archive_manifest_id IS NOT NULL AND archive_offset IS NOT NULL AND archive_length IS NOT NULL));
CREATE INDEX ix_issues_archive_candidates ON issues (workspace_id, (COALESCE(completed_at, canceled_at)), id)
  WHERE storage_tier = 'hot' AND status_category IN ('completed','canceled') AND deleted_at IS NULL;
CREATE INDEX ix_issues_archive_manifest ON issues (workspace_id, archive_manifest_id) WHERE storage_tier = 'archived';
```
Indexes added to `issues`: `ix_issues_archive_candidates (workspace_id, (COALESCE(completed_at, canceled_at)), id) WHERE storage_tier = 'hot' AND status_category IN ('completed','canceled') AND deleted_at IS NULL` (daily candidate scan; partial, so only closed hot rows are indexed); `ix_issues_archive_manifest (workspace_id, archive_manifest_id) WHERE storage_tier = 'archived'` (rewrite and purge by object).

A stub keeps: `id`, `workspace_id`, `team_id`, `number`, `issue_type_id`, `title`, `status_id`, `status_category`, `priority`, `assignee_id`, `created_by_id`, `parent_id`, `project_id`, `cycle_id`, `merged_into_issue_id`, `completed_at`, `canceled_at`, `visibility`, `security_level_id`, `created_at`, `updated_at`, `version`, the counters and the archive pointer. The job sets `description_json`, `description_text`, `acceptance_criteria_json`, `resolution_notes_json` to NULL and `custom` to `'{}'`; the generated `search` vector then contains the title only. A trigger `issues_archive_guard` rejects any user-facing update of a stub (service error `issue_archived`, HTTP 409) unless the session flag `app.archive_restore='on'` (admin unarchive and the job) is set. Counters `team_issue_counts` are unchanged by tiering (closed issues are not counted as LIVE open work; archived-by-tier issues still count as existing for the plan limit, see F30 RULE-14).

### 31.6 Registry contributions
| Kind | Key | Value |
|---|---|---|
| Feature flag | `features.archive` | boolean, default **false**, workspace scope, admin-enabled (superadmin can force off) |
| Setting | `archive.after_days` | int 90..1825, default 365, workspace scope, lockable, `sync.scope_days` is capped at this value |
| Setting | `archive.restore_cache_ttl_s` | int 0..3600, default 300 |
| Setting | `archive.include_in_search_default` | boolean, default false |
| Setting | `archive.stub_search_fields` | json (schema 31.11), workspace scope, written by the migration wizard step "What stays searchable after archive" and editable by admins with `archive.manage`; defaults in 31.11; a change enqueues `archive.rebuild_stubs` |
| Entitlement | `archive_tiering` | boolean per plan (F30 D-F30-6 default: Plus and above) |
| Usage metrics (`usage_counters`) | `archive_bytes`, `archive_issues`, `archive_restores` | gauges and counter, metered for storage billing |
| Job kinds | `archive.tier_issues`, `archive.verify_object`, `archive.rewrite_object`, `archive.janitor`, `archive.meter`, `archive.rebuild_stubs` | see `jobs-and-schedulers.md` 4.9a |

### 31.7 Invariants
| # | Invariant | Enforced by |
|---|---|---|
| A1 | A stub points at exactly one `live` manifest, offset and length | CHECK `issues_archive_ptr`, FK, job order |
| A2 | Hot payload is cleared only after the object is read back and its checksum and frame count match | job state machine, test |
| A3 | Archive objects are encrypted with a per-object key wrapped by the workspace key and live under the per-tenant prefix `ws/<workspace_id>/`; only the API reads them | KMS grants, bucket policy, adapter tests |
| A4 | A workspace with `legal_hold` is never tiered and never rewritten; erasure tombstones stay `blocked_legal_hold` | job guard |
| A6 | Every external id an issue had at tiering time is on `issue_external_ids` (the table is never cleared by tiering) and inside the frame; unique per `(workspace_id, source, external_id)` | unique index, job test |
| A7 | `issue_archive_search.excerpt` is NULL unless `archive.stub_search_fields.excerpt.enabled`, never longer than `excerpt.chars`, and is deleted with an erasure tombstone in the same transaction | CHECK, tombstone path, test |
| A5 | Every read of an archived issue passes the same visibility and security-level predicate as a hot read, evaluated on the stub columns | handler, tenant isolation tests |

### 31.8 Migrations
`0040_archive_tiering.sql` (tables incl. `issue_external_ids` and `issue_archive_search`, columns, indexes, trigger), `0041_archive_seed.sql` (registry rows, entitlement, job kinds), `0042_issue_external_ids_backfill.sql` (batched copy of `external_refs` rows with `entity_type='issue'` and `kind IN ('origin','link','old_key')` into `issue_external_ids`, idempotent on the unique index; runs before the first tiering run, see F30 RULE-21). Additive and expand-only; `issues` gets a metadata-only `ADD COLUMN ... DEFAULT 'hot'` on Postgres 11+ (no table rewrite); the candidate index is built `CONCURRENTLY` in its own migration step.

### 31.9 `issue_external_ids`
**Tier:** GA

Purpose (D-F30-3, owner decision Nov 20): the typed, indexed list of **every** external id an issue carries from migration, so stubs of archived issues can be found by Jira key (`ABC-123`), Linear identifier (`ENG-45`) or Linear uuid, GitHub or GitLab issue ref, or any other importer source id. An issue can have several rows (migrated from Jira and then Linear, or a Linear issue with identifier and uuid). The table is a **lookup projection** of `external_refs` (02 3.27, kinds `origin` and `link`, plus `old_key`): `external_refs` stays the idempotency and sync map; this table exists because it carries the issue-only, lower-cased trigram index that a polymorphic table cannot afford. Writers keep both in one transaction.
```sql
CREATE TABLE issue_external_ids (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  issue_id uuid NOT NULL,                              -- composite FK issues(workspace_id, id) ON DELETE CASCADE
  source text NOT NULL CHECK (source ~ '^[a-z][a-z0-9_]{1,31}$'),   -- jira, jira_server, linear, github, gitlab, csv, other importer ids (open set, registry validated)
  id_kind text NOT NULL CHECK (id_kind IN ('key','uuid','ref','number')),   -- key = human key (ABC-123, ENG-45); uuid = source primary id; ref = owner/repo#123 or group/project#45; number = bare number
  external_id text NOT NULL CHECK (length(external_id) BETWEEN 1 AND 300),  -- the value people type and the importer saw
  external_url text NULL,
  external_ref_id uuid NULL,                           -- logical pointer to external_refs.id (no FK: external_refs is polymorphic and is purged separately)
  import_job_id uuid NULL,                             -- composite FK import_jobs(workspace_id, id) ON DELETE SET NULL (import_job_id)
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, source, external_id)
);
-- RLS-STD
CREATE INDEX ix_iei_issue ON issue_external_ids (workspace_id, issue_id);
CREATE INDEX ix_iei_lookup ON issue_external_ids (workspace_id, lower(external_id));
CREATE INDEX ix_iei_trgm ON issue_external_ids USING gin (workspace_id, lower(external_id) gin_trgm_ops);
CREATE INDEX ix_iei_import_job ON issue_external_ids (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL;
```
Constraints: PK; `unique(workspace_id, id)`; **unique `(workspace_id, source, external_id)`** (one issue per source id; a second claim of the same source id is a conflict the importer resolves through `on_existing`, F21 RULE-21); composite tenant FKs `issue_id` (CASCADE) and `import_job_id` (SET NULL (import_job_id)).
Indexes: `ix_iei_issue (workspace_id, issue_id)` (child list of an issue and the cascade FK check); `ix_iei_lookup (workspace_id, lower(external_id))` (exact, case-insensitive lookup for `GET /v1/issues/by-external-id` and the search box when the query looks like a key); `ix_iei_trgm gin (workspace_id, lower(external_id) gin_trgm_ops)` (prefix and substring lookup of source ids in search; `btree_gin` makes the tenant column leading; ids are short so posting lists stay small); `ix_iei_import_job (workspace_id, import_job_id) WHERE import_job_id IS NOT NULL` (rollback and import report).
RLS: standard. Retention: kept with the issue and the stub; deleted by the cascade when the stub is purged (including erasure) and by import rollback; **never** cleared by tiering. Events: none directly (changes ride `issue.updated` for hot issues; the importer logs counts in `import_jobs.stats`). Permissions: read through `issue.read` and the issue's visibility predicate (the lookup joins `issues`); writes only by the importer (`import.create`), sync connectors and F04 add-external-id (`issue.update`), never on a stub. Backfill: migration `0042` copies existing `external_refs` rows.
Key rules: Linear gets two rows per issue (`id_kind='key'` `ENG-45`, `id_kind='uuid'`); `old_key` aliases (`DQ-5`) are copied with `source='draqen_key'`; Jira gets the issue key and, when known, the numeric id (`id_kind='number'`); GitHub and GitLab store `owner/repo#123` (`ref`). A moved Jira issue (old key) is stored as an additional `key` row. The frame of an archived issue contains these rows so `archive.rebuild_stubs` can recreate them.

### 31.10 `issue_archive_search`
**Tier:** GA

Purpose: the searchable projection of a stub that goes beyond the stub columns. One row per tiered issue, written by `archive.tier_issues` in the clearing transaction and rewritten by `archive.rebuild_stubs`. It carries the **version of the workspace setting** `archive.stub_search_fields` the stub was built with and, only if the admin enabled it, a short **excerpt** of the description (first N characters, default 200). Full text and body search still do not exist for archived issues (F30 D-F30-3).
```sql
CREATE TABLE issue_archive_search (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  issue_id uuid NOT NULL,                              -- composite FK issues(workspace_id, id) ON DELETE CASCADE
  fields_version int NOT NULL,                         -- archive.stub_search_fields.version used to build this row
  excerpt text NULL CHECK (excerpt IS NULL OR length(excerpt) <= 1000),   -- first N characters of description_text; NULL when the excerpt is off
  excerpt_chars smallint NULL CHECK (excerpt_chars IS NULL OR excerpt_chars BETWEEN 50 AND 1000),
  search tsvector GENERATED ALWAYS AS (to_tsvector('simple', coalesce(excerpt, ''))) STORED,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, issue_id),
  CHECK ((excerpt IS NULL) = (excerpt_chars IS NULL))
);
-- RLS-STD
CREATE INDEX ix_ias_search ON issue_archive_search USING gin (workspace_id, search) WHERE excerpt IS NOT NULL;
CREATE INDEX ix_ias_version ON issue_archive_search (workspace_id, fields_version);
```
Indexes: `ix_ias_search gin (workspace_id, search) WHERE excerpt IS NOT NULL` (excerpt search, partial: only workspaces that turned the excerpt on pay for it); `ix_ias_version (workspace_id, fields_version)` (the rebuild job finds stubs with `fields_version < current`, resumable by cursor); the unique `(workspace_id, issue_id)` doubles as the FK index.
RLS: standard; the excerpt is read only through the issue's visibility predicate (security level, customer visibility), as the title is. Retention: deleted by the cascade with the stub, **and** the row's excerpt is deleted in the same transaction as an erasure tombstone is written (A7), and when an admin unarchives the issue (the row is removed). The excerpt is plaintext in Postgres: it is the only archived body text that stays hot, so it is off by default and the admin page and wizard say so. Events: none; `setting.updated` covers the change, `archive.stub_rebuild_completed` the rebuild.

### 31.11 `archive.stub_search_fields` (setting schema)
Workspace setting, JSON, validated by the registry (`additionalProperties: false`). Written at migration time (wizard step "What stays searchable after archive") and editable later with `archive.manage` (Admin > Data > Archive).
```json
{"v":1,"version":1,
 "fields":{"assignee":true,"labels":true,"status":true,"project":true,"team":true,"created_at":true,"closed_at":true},
 "excerpt":{"enabled":false,"chars":200}}
```
| Field | Always on | Default | Meaning on archived results |
|---|---|---|---|
| title, Draqen key | yes, not removable | on | match by word prefix (title) and key prefix |
| source ids (`issue_external_ids`) | yes, not removable | on | match by exact or prefix value, any source |
| `assignee`, `labels`, `status`, `project`, `team` | no | on | the filter is offered and accepted on archived results; when off the API answers `422 filter_not_searchable` for that field with `include_archived=true` |
| `created_at`, `closed_at` | no | on | date range filters and sort |
| `excerpt.enabled` | no | **off** | matches the first `chars` characters of the description; `chars` 50..1000, default 200 |

`version` is incremented by the service on every change. Only stub **facets** are gated by the setting; the stub columns themselves stay because pointers, visibility and relation chips need them. Rebuild cost: toggling a facet is metadata only (no object reads). Enabling the excerpt or raising `chars` needs one ranged object GET plus decrypt per archived issue (job `archive.rebuild_stubs`, same read path as restore-on-read): about 20,000 issues per invocation, so a 100,000-issue workspace is about 100,000 GET requests (about USD 0.04 at the S3 list price for GET, unverified) and 5 invocations, throttled to protect Neon. Turning the excerpt off or lowering `chars` is a database-only update. The change is accepted at once; results use the old values until the job finishes (admin page shows progress).

## 32. Strict data rules: per-device browser store keys (F17, Nov 20, D-BDB-8)

Owner of this section: 06 (platform), written for `features/F17-notifications-realtime.md` section 8.9a and `browser-database.md` section 16. Owner decision (batch 14, Nov 20): browser-side encryption at rest is **off by default**; the workspace policy `security.strict_data_rules` (entitlement `strict_data_rules`, default off, Enterprise or add-on) forces the strict profile, whose encryption uses a **server-issued per-device key** derived by HKDF. This section holds the only new table, the registry contributions and the invariants. The policy value itself is an ordinary `settings` row (R4); no policy table exists. Migration: `db/migrations/platform/0043_browser_store_keys.sql` (tags continue the section 22 numbering of this file).

### 32.1 `browser_store_keys`
**Tier:** later

Purpose: one row per (workspace, user, browser profile) that has asked for an encryption key. It stores **no key**: it stores the random **salt** and the **epoch** from which the device key is derived (HKDF-SHA256 over the workspace data key `tenant_data_keys.generation = root_generation`, with `key_salt` as salt and `workspace|user|device|epoch` in `info`). Zeroing `key_salt` is the **crypto-shred**: the device key can no longer be derived, so the encrypted IndexedDB copy on that device is unreadable for good. A graceful rotation keeps the previous epoch and salt for 7 days so the client can re-encrypt without losing unsent work.
```sql
CREATE TABLE browser_store_keys (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid NOT NULL,                                -- FK users(id), R21 credential kind
  device_id uuid NOT NULL,                              -- random id created by the browser once per profile (meta and device index); not a fingerprint
  session_id uuid NULL,                                 -- composite FK user_sessions(workspace_id, id) ON DELETE SET NULL (session_id); the session of the last unlock
  label text NULL CHECK (label IS NULL OR char_length(label) <= 80),   -- browser family and OS, from the user agent (display in "my devices")
  last_ip inet NULL,
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','revoked')),
  key_epoch int NOT NULL DEFAULT 1 CHECK (key_epoch >= 1),
  key_salt bytea NULL CHECK (key_salt IS NULL OR octet_length(key_salt) = 32),   -- NULL when revoked (shredded)
  root_generation int NOT NULL,                         -- composite FK tenant_data_keys(workspace_id, generation); the workspace data key generation used as HKDF input
  prev_key_epoch int NULL,                              -- graceful rotation window: previous epoch, salt and generation
  prev_key_salt bytea NULL CHECK (prev_key_salt IS NULL OR octet_length(prev_key_salt) = 32),
  prev_root_generation int NULL,                        -- logical reference to tenant_data_keys.generation (no FK: that generation may be retired before the row is cleaned)
  prev_valid_until timestamptz NULL,
  rotated_at timestamptz NOT NULL DEFAULT now(),        -- when key_epoch last changed (drives security.strict_key_rotate_days)
  policy_version int NOT NULL,                          -- strict policy version at the last issue
  last_issued_at timestamptz NOT NULL DEFAULT now(),
  issue_count int NOT NULL DEFAULT 1 CHECK (issue_count >= 1),
  revoked_at timestamptz NULL,
  revoke_reason text NULL CHECK (revoke_reason IN ('sign_out','device_removed','session_revoked','member_removed','banned','user_rotated','admin_rotated','policy_disabled','workspace_deleted','cap_evicted','idle_expired')),
  revoked_by_type text NULL, revoked_by_id uuid NULL,   -- polymorphic actor (S9 vocabulary): user, system; NULL id = system
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, user_id, device_id),
  CHECK ((status = 'active') = (key_salt IS NOT NULL)),
  CHECK ((status = 'revoked') = (revoked_at IS NOT NULL AND revoke_reason IS NOT NULL)),
  CHECK ((prev_key_epoch IS NULL) = (prev_key_salt IS NULL) AND (prev_key_epoch IS NULL) = (prev_valid_until IS NULL) AND (prev_key_epoch IS NULL) = (prev_root_generation IS NULL))
);
-- RLS-STD plus a second RESTRICTIVE policy: user_id = app.user_id (the unlock path only ever touches the caller's own rows)
CREATE INDEX ix_bsk_user ON browser_store_keys (workspace_id, user_id) WHERE status = 'active';
CREATE INDEX ix_bsk_session ON browser_store_keys (workspace_id, session_id) WHERE status = 'active' AND session_id IS NOT NULL;
CREATE INDEX ix_bsk_root ON browser_store_keys (workspace_id, root_generation);
CREATE INDEX ix_bsk_idle ON browser_store_keys (last_issued_at) WHERE status = 'active';
CREATE INDEX ix_bsk_prev ON browser_store_keys (prev_valid_until) WHERE prev_key_epoch IS NOT NULL;
CREATE INDEX ix_bsk_purge ON browser_store_keys (revoked_at) WHERE status = 'revoked';
```
Constraints: PK; `unique(workspace_id, id)`; `unique(workspace_id, user_id, device_id)` (the upsert target of the unlock call); the four CHECKs above (an active row has a salt, a revoked row has none and a reason; the previous-epoch columns are all set or all null); FKs `user_id` to `users(id)`, `(workspace_id, session_id)` to `user_sessions` (SET NULL (session_id)), `(workspace_id, root_generation)` to `tenant_data_keys` (no action: a generation with `status='shredded'` keeps its row).
Indexes: `ix_bsk_user (workspace_id, user_id) WHERE status = 'active'` (device cap check of 10 per user, "my devices", revoke all for a member); `ix_bsk_session (workspace_id, session_id) WHERE status = 'active' AND session_id IS NOT NULL` (revoke on `auth.session_revoked`, also the FK check); `ix_bsk_root (workspace_id, root_generation)` (FK support and "which devices depend on this data key generation" when a generation is shredded); `ix_bsk_idle (last_issued_at) WHERE status = 'active'` (revoke after 180 days without an unlock, `idle_expired`); `ix_bsk_prev (prev_valid_until) WHERE prev_key_epoch IS NOT NULL` (clear expired previous keys); `ix_bsk_purge (revoked_at) WHERE status = 'revoked'` (purge 90 days after revoke).
RLS: tenant policy plus a **RESTRICTIVE** policy `AS RESTRICTIVE FOR ALL USING (user_id = nullif(current_setting('app.user_id', true), '')::uuid)`; admins never read rows: the admin page reads aggregates through the `SECURITY DEFINER` function `app.strict_device_stats(workspace_id)` (counts of active devices, devices per user bucket, oldest epoch age; no ids, no salts) and per-user lists through the service with the target user set explicitly (needs `security_policy.manage`, audited). `GRANT SELECT, INSERT, UPDATE, DELETE` to `draqen_app`; `key_salt` and `prev_key_salt` are never selected by list queries (a view `browser_store_keys_public` omits them; code reads the salts only inside the derive function).
Retention: purged 90 days after `revoked_at`; active rows unused for 180 days are revoked (`idle_expired`) first. Both run in the existing hourly job `auth.gc_sessions` (extended, no new job kind); expired `prev_*` columns are cleared by the same sweep. No separate retention key (it follows `identity.sessions`, 90 d).
Events (see `catalogs/addenda/F17-events.md`): `browser_store_key.registered`, `.rotated`, `.revoked`, `.denied`; `strict_data_rules.enabled`, `.disabled`. Atoms: none new; `security_policy.manage` (write the policy, rotate all keys, remove a user's devices), `security_policy.read`, `me.sessions.manage` (own devices).

### 32.2 Registry contributions
| Kind | Key | Value |
|---|---|---|
| Entitlement (`feature_registry`) | `strict_data_rules` | boolean, `lock_mode` `write_block` with one exception: **turning the policy off is always allowed** (a downgrade or an expired add-on never silently removes the protection; the admin can only switch it off, and the UI says why). Plan x entitlement: Free F, Pro F, Plus F, Enterprise T, Internal T; below Enterprise through the add-on `strict_data_rules` (13.5a) |
| Add-on key | `strict_data_rules` | added to the `workspace_addons.addon_key` CHECK list by migration `0043`; same rules as `docs_collab` (enabled by the instance superadmin, `409 already_included` on Enterprise) |
| Setting | `security.strict_data_rules` | boolean, default false, scope workspace only, `is_sensitive`, writer `security_policy.manage`; write refused with `403 entitlement_required` unless entitled (the disable direction is exempt) |
| Setting | `security.strict_local_storage` | enum `encrypted`, `memory`, default `encrypted`, workspace |
| Setting | `security.strict_key_rotate_days` | integer 0..365, default 90, 0 = never |
| Setting | `sync.at_rest_encryption` | enum `off`, `device_key`, default `off`; while the policy is on the resolver returns `device_key` with source `strict_data_rules` and writes return `409 setting_locked` |
| Settings overlay | strict profile rows | the caps and forced values of `browser-database.md` 16.2 live in code (`internal/strictdata/overlay.go`) as one declarative table, not as rows |
| Rate limits (`rate_limit_buckets`) | `endpoint:sync.storage_key` | subjects `user` (20 per hour, burst 10), `identifier` (sha256 of `device_id`, 6 per minute), `ip` (60 per minute) |
| Instance config | `strict_data.max_devices_per_user` (10), `strict_data.prev_key_days` (7) | deploy-time defaults, not registry rows |

### 32.3 Invariants
| # | Invariant | Enforced by |
|---|---|---|
| K1 | No device key, no workspace data key and no salt is ever returned by a list or read API, written to a log, an event payload or the audit log; the only response carrying a key is `POST /v1/sync/storage-key` with `Cache-Control: no-store` | log scrubber field names, contract test, code review checklist |
| K2 | An `active` row always has `key_salt`; a `revoked` row never has one (and never has `prev_key_salt`) | CHECKs, revoke function zeroes both in one statement |
| K3 | A device key is a pure function of (data key generation, salt, workspace, user, device, epoch); the server stores nothing from which it could be read | derive function, known-answer tests |
| K4 | Enabling the policy never issues keys retroactively for plaintext data: the client migrates (browser-database 16.2) | client tests |
| K5 | Disabling the policy revokes every active row of the workspace in one transaction before the setting change is committed (no window with the policy off and live keys) | `strictdata.Disable` transaction, test |
| K6 | At most `strict_data.max_devices_per_user` active rows per user; the least recently issued one is revoked (`cap_evicted`) | unlock transaction, test |
| K7 | A row can only be read or changed through the caller's own `user_id` (RESTRICTIVE policy) except by the `SECURITY DEFINER` stats function and the service-role revoke paths | RLS tests |

### 32.4 Migrations
`0043_browser_store_keys.sql` (table, indexes, RLS, view, stats function, `workspace_addons.addon_key` CHECK extended to `('docs_collab','strict_data_rules')`), `0044_strict_data_rules_seed.sql` (registry rows, entitlement and plan matrix, rate-limit dimension, `auth.gc_sessions` sweep clauses). Additive and expand-only; the CHECK extension is a constraint swap (`NOT VALID` then `VALIDATE`).

