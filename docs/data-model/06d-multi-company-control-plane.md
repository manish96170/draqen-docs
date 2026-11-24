# Data model: 06d multi-company control plane (section 30)

Split out of `06-automation-integrations-platform.md` in round 3 (DEC-4, mechanical, no content change). Section numbers, table names, migration tags and the domain key `06` are unchanged; the DB explorer still shows these tables under domain 06. The generated DDL of all 06 files is `db/ddl/06-automation-integrations-platform.sql`.

## 30. Multi-company deployment: control plane, placements, fences, support access (Nov 20, ADR-013)

Owner of this section: 06 (platform). Design and procedures: `multi-company-deployment.md`; decision record `adr/013-multi-company-tenancy-tiers.md`. Migrations live in a **new module** `tenancy` (`db/migrations/tenancy/0001..0005`, section 30.9), so no number of the `platform` folder is used.

### 30.1 Scope, schemas and DB roles
- **Schema `control`** (control plane): instance-level tables, no `workspace_id` RLS (some carry `workspace_id` as a plain key). Reachable only by DB roles `draqen_control` (read/write, used by the resolver, orchestrators and fleet runner), `draqen_instance` (read-only on `tenant_summary`, `tenant_usage_rollup`, `tenant_limits`, `fleet_*`, `tenant_moves`, and the metadata views of `tenant_placements` and `tenant_databases`; no access to the realm and member indexes), `draqen_auth` (read `tenant_realm_index`, `tenant_member_index`). `draqen_app` has **no** grant on `control` except `EXECUTE` on `control.resolve_placement(uuid)` (read-only, returns the row for `app.workspace_id` only) for tests and the container profile.
- **Table `app.tenant_fence`** exists in **every** data database (pooled, schema host, silo), one row per company hosted there.
- **Tenant table `support_access_grants`** exists in every placement (RLS-STD).
- `control` lives in the primary database by default; with a separate control database (D-MC-3) the same migrations run there. Secrets are never stored: every `*_secret_ref` column holds a reference (Secrets Manager ARN, SSM path or `file:` path) and a CHECK rejects strings that look like DSNs.
- New DB roles: `draqen_control` (NOLOGIN base; login granted to the control Lambda/job role), `draqen_restore` (NOLOGIN, no BYPASSRLS, used by restore tooling), `t_<id>` per schema-tier company (NOLOGIN, owns its schema, no BYPASSRLS; `draqen_app` is granted membership with NOINHERIT and uses `SET LOCAL ROLE`).

### 30.2 `control.tenant_databases`
**Tier:** later

Purpose: one row per physical database (pooled databases and silos) that can host companies. Written by the provisioning orchestrator (F25 U46) and the fleet runner (`schema_head`).
```sql
CREATE TABLE control.tenant_databases (
  database_ref            text PRIMARY KEY CHECK (database_ref ~ '^[a-z][a-z0-9-]{1,40}$'),
  kind                    text NOT NULL CHECK (kind IN ('pooled','silo')),            -- pooled kind also hosts schema-tier companies
  engine                  text NOT NULL CHECK (engine IN ('rds','aurora','neon','external')),
  access_mode             text NOT NULL DEFAULT 'rds' CHECK (access_mode IN ('rds','rds-proxy','neon')),   -- db.Mode of F00
  region                  text NOT NULL,                                               -- e.g. us-west-2
  cloud_account_ref       text,                                                        -- alias or account label, never credentials
  dsn_secret_ref          text NOT NULL,                                               -- reference only (app role)
  system_dsn_secret_ref   text,                                                        -- draqen_system role reference
  migrate_dsn_secret_ref  text NOT NULL,                                               -- DIRECT endpoint, draqen_migrate
  auth_method             text NOT NULL DEFAULT 'secret' CHECK (auth_method IN ('secret','iam')),
  kms_key_ref             text,                                                        -- storage encryption key ARN/alias (silo CMK)
  pg_version              int,
  max_client_connections  int NOT NULL DEFAULT 100 CHECK (max_client_connections > 0), -- budget used by admission and synth checks
  max_schemas             int CHECK (max_schemas IS NULL OR max_schemas > 0),          -- schema-tier cap, default from instance_config tenancy.max_schemas_per_database
  accepting_new           boolean NOT NULL DEFAULT true,                               -- false: no new companies placed here
  status                  text NOT NULL DEFAULT 'provisioning'
                           CHECK (status IN ('provisioning','active','read_only','draining','failed','retired')),
  schema_head             jsonb NOT NULL DEFAULT '{}'::jsonb,                          -- {"identity":"20261120...","issues":"..."} per module; schema v:1
  schema_checked_at       timestamptz,
  iac_stack_ref           text,                                                        -- CloudFormation/CDK stack name or Neon project ref
  probe_state             jsonb NOT NULL DEFAULT '{}'::jsonb,                          -- last probe: latency_ms, conns_used, replication_lag_s, ts
  tags                    jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at              timestamptz NOT NULL DEFAULT now(),
  updated_at              timestamptz NOT NULL DEFAULT now(),
  version                 int NOT NULL DEFAULT 1,
  CHECK (dsn_secret_ref !~ '://' AND migrate_dsn_secret_ref !~ '://' AND coalesce(system_dsn_secret_ref,'') !~ '://'),
  CHECK (dsn_secret_ref ~ '^(arn:aws[a-z-]*:(secretsmanager|ssm):|ssm:|secretsmanager:|file:|iam:)'),
  CHECK (kind = 'pooled' OR max_schemas IS NULL)
);
CREATE INDEX ix_tenant_databases_status ON control.tenant_databases (status) WHERE status <> 'active';
CREATE INDEX ix_tenant_databases_placeable ON control.tenant_databases (kind, region) WHERE accepting_new AND status = 'active';
```
Seed: row `primary` (`kind='pooled'`, references from the deploy parameters). RLS: none (control schema, role-gated). Events: `tenant_database.registered|status_changed` (emitted as `tenant.placement_changed` extras are not needed; instance audit only). Atoms: `instance.tenant.database.manage`.

### 30.3 `control.tenant_placements`
**Tier:** later

Purpose: **the** workspace -> database mapping. One row per company, created at reservation time.
```sql
CREATE TABLE control.tenant_placements (
  workspace_id          uuid PRIMARY KEY,                                              -- same id as workspaces.id (no FK across databases)
  slug                  citext NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,38}$'),
  database_ref          text NOT NULL REFERENCES control.tenant_databases(database_ref),
  tier                  text NOT NULL DEFAULT 'pooled' CHECK (tier IN ('pooled','schema','silo')),
  schema_name           text,                                                          -- schema tier only: t_<12 hex>
  db_role_name          text,                                                          -- schema tier only: t_<12 hex>
  region                text NOT NULL,
  epoch                 bigint NOT NULL DEFAULT 1 CHECK (epoch >= 1),                   -- incremented ONLY by control.set_placement(); fenced in every data DB
  status                text NOT NULL DEFAULT 'provisioning'
                         CHECK (status IN ('provisioning','active','read_only','suspended','moving','exporting','pending_deletion','deleted','failed')),
  status_reason         text,
  failed_step           text,
  ring                  text NOT NULL DEFAULT 'standard' CHECK (ring IN ('internal','early','standard','late')),
  lane                  text NOT NULL DEFAULT 'standard' CHECK (lane IN ('standard','priority','isolated')),
  kms_mode              text NOT NULL DEFAULT 'shared_kek' CHECK (kms_mode IN ('shared_kek','company_cmk')),
  kms_key_ref           text,                                                          -- ARN/alias: company CMK, or the shared KEK id; REFERENCE only
  data_key_version      int NOT NULL DEFAULT 1,                                        -- current wrapped data key generation (wrapped keys live in the tenant DB, 30.6)
  s3_bucket             text,                                                          -- null = shared files bucket
  s3_prefix             text NOT NULL,                                                 -- 'files/<workspace_id>/' (shared) or dedicated prefix
  s3_scope              text NOT NULL DEFAULT 'prefix_check' CHECK (s3_scope IN ('prefix_check','session_policy')),
  support_access_policy text NOT NULL DEFAULT 'consent_required' CHECK (support_access_policy IN ('consent_required','operator_emergency')),
  support_access_until  timestamptz,                                                   -- mirror of the latest active grant (console list)
  schema_epoch          bigint NOT NULL DEFAULT 0,                                     -- bumped when the placement's schema_head changes
  migration_state       text NOT NULL DEFAULT 'current' CHECK (migration_state IN ('current','pending','running','failed','skewed')),
  move_id               uuid,                                                          -- active tenant_moves row
  contract_ref          text,                                                          -- optional contract/DPA reference (no PII)
  created_at            timestamptz NOT NULL DEFAULT now(),
  updated_at            timestamptz NOT NULL DEFAULT now(),
  deleted_at            timestamptz,
  version               int NOT NULL DEFAULT 1,
  CHECK ((tier = 'schema') = (schema_name IS NOT NULL AND db_role_name IS NOT NULL)),
  CHECK (kms_mode <> 'company_cmk' OR kms_key_ref IS NOT NULL),
  CHECK (status <> 'failed' OR failed_step IS NOT NULL),
  CHECK (s3_prefix ~ '^[A-Za-z0-9/_-]+/$' AND s3_prefix NOT LIKE '%//%' AND s3_prefix NOT LIKE '%..%')
);
CREATE UNIQUE INDEX ux_tenant_placements_silo_db ON control.tenant_placements (database_ref) WHERE tier = 'silo' AND status <> 'deleted';  -- one company per silo
CREATE UNIQUE INDEX ux_tenant_placements_schema ON control.tenant_placements (database_ref, schema_name) WHERE tier = 'schema' AND status <> 'deleted';
CREATE INDEX ix_tenant_placements_db ON control.tenant_placements (database_ref, status);
CREATE INDEX ix_tenant_placements_ring ON control.tenant_placements (ring, status);
CREATE INDEX ix_tenant_placements_status ON control.tenant_placements (status) WHERE status NOT IN ('active','deleted');
CREATE UNIQUE INDEX ux_tenant_placements_s3_prefix ON control.tenant_placements (coalesce(s3_bucket,''), s3_prefix) WHERE status <> 'deleted';
```
Function `control.set_placement(ws uuid, database_ref text, tier text, schema_name text, db_role_name text, expected_epoch bigint) returns bigint` (`SECURITY DEFINER`, role `draqen_control`): checks `epoch = expected_epoch`, sets the new values and `epoch = epoch + 1` in one statement, `move_id = null`, returns the new epoch; **the only code path that changes `database_ref`, `tier` or `schema_name`**. Trigger `trg_tenant_placements_guard` rejects direct updates of those columns and of `epoch`. Tombstone: `status='deleted'` row stays 30 days (slug quarantine), then the purge job deletes it.
RLS: none (role-gated). Reads by the resolver are by primary key or `slug`. Events: `tenant.provisioned`, `tenant.placement_changed`, `tenant.status_changed`, `tenant.ring_changed`. Atoms: `instance.tenant.provision`, `instance.tenant.placement.manage`, `workspace.placement.read` (tenant side, via `tenant_summary`).

### 30.4 `control.tenant_limits`
**Tier:** later

```sql
CREATE TABLE control.tenant_limits (
  workspace_id            uuid PRIMARY KEY REFERENCES control.tenant_placements(workspace_id),
  rate_rps                int NOT NULL DEFAULT 50 CHECK (rate_rps > 0),              -- requests per second for the whole company (token bucket rate)
  rate_burst              int NOT NULL DEFAULT 200 CHECK (rate_burst > 0),
  max_concurrency         int NOT NULL DEFAULT 10 CHECK (max_concurrency > 0),       -- in-flight requests across the fleet
  strict_concurrency      boolean NOT NULL DEFAULT false,                              -- true: shared counter gate (silo and capped companies)
  jobs_max_running        int NOT NULL DEFAULT 4 CHECK (jobs_max_running > 0),
  jobs_per_minute         int NOT NULL DEFAULT 300 CHECK (jobs_per_minute > 0),
  queue_weight            int NOT NULL DEFAULT 1 CHECK (queue_weight BETWEEN 1 AND 100),
  max_upload_bytes        bigint,                                                      -- null = instance limits.max_upload_bytes
  max_db_bytes_soft       bigint,
  max_db_bytes_hard       bigint CHECK (max_db_bytes_hard IS NULL OR max_db_bytes_soft IS NULL OR max_db_bytes_hard >= max_db_bytes_soft),
  max_storage_bytes       bigint,
  kill_switches           jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(kill_switches) = 'object'),  -- {"v":1,"api_writes":false,"webhooks_out":false,...}
  note                    text,
  updated_by_id              uuid,                                                        -- instance admin user id (instance-level, never rewritten)
  created_at              timestamptz NOT NULL DEFAULT now(),
  updated_at              timestamptz NOT NULL DEFAULT now(),
  version                 int NOT NULL DEFAULT 1
);
```
Defaults per tier come from `instance_config` `tenancy.limits.<tier>.*`; the plan matrix can override through entitlements (`api.rate_limits` family). Cache 15 s in the resolver. Events: `tenant.limits_changed`, `tenant.kill_switch_set`. Atoms: `instance.tenant.limits.manage`, `instance.tenant.killswitch.manage`.

### 30.5 `control.tenant_moves`, `control.fleet_migration_runs`, `control.fleet_migration_items`
**Tier:** later

```sql
CREATE TABLE control.tenant_moves (
  id                    uuid PRIMARY KEY,
  workspace_id          uuid NOT NULL REFERENCES control.tenant_placements(workspace_id),
  from_database_ref     text NOT NULL, from_tier text NOT NULL, from_schema_name text, from_epoch bigint NOT NULL,
  to_database_ref       text NOT NULL REFERENCES control.tenant_databases(database_ref), to_tier text NOT NULL CHECK (to_tier IN ('pooled','schema','silo')), to_schema_name text,
  method                text NOT NULL CHECK (method IN ('logical_replication','copy_readonly')),
  state                 text NOT NULL DEFAULT 'planned'
                         CHECK (state IN ('planned','provisioning','copying','verifying','cutover','soak','cleanup','done','failed','aborted','rolled_back')),
  publication_name      text, subscription_name text,                                   -- names only
  started_at            timestamptz, cutover_at timestamptz, done_at timestamptz,
  write_pause_started_at timestamptz, write_pause_ms int,
  rollback_until        timestamptz,                                                    -- end of soak
  verify_report         jsonb NOT NULL DEFAULT '{}'::jsonb,                             -- {"v":1,"tables":[{"name","rows_src","rows_dst","checksum_ok"}],"lag_s":..}
  error                 text, failed_step text,
  requested_by_id          uuid NOT NULL, approved_by_id uuid,                                 -- instance admins; approval needed for silo moves (two-person rule, D-MC)
  created_at            timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK (to_database_ref <> from_database_ref OR to_tier <> from_tier OR to_schema_name IS DISTINCT FROM from_schema_name)
);
CREATE UNIQUE INDEX ux_tenant_moves_active ON control.tenant_moves (workspace_id) WHERE state NOT IN ('done','failed','aborted','rolled_back');
CREATE INDEX ix_tenant_moves_state ON control.tenant_moves (state, updated_at);

CREATE TABLE control.fleet_migration_runs (
  id uuid PRIMARY KEY, code_version text NOT NULL, min_schema jsonb NOT NULL,           -- {"identity":"...", ...} oldest tolerated heads of this code version
  target_head jsonb NOT NULL, mode text NOT NULL CHECK (mode IN ('expand','contract')),
  parallelism int NOT NULL DEFAULT 4 CHECK (parallelism BETWEEN 1 AND 32), fail_fast boolean NOT NULL DEFAULT false,
  state text NOT NULL DEFAULT 'planned' CHECK (state IN ('planned','running','halted','done','failed','cancelled')),
  current_ring text, started_at timestamptz, finished_at timestamptz,
  started_by_type text NOT NULL CHECK (started_by_type IN ('pipeline','instance_admin')), started_by_id uuid NULL,  -- polymorphic actor: pipeline, or the instance admin's users.id
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE control.fleet_migration_items (
  id uuid PRIMARY KEY, run_id uuid NOT NULL REFERENCES control.fleet_migration_runs(id) ON DELETE CASCADE,
  database_ref text NOT NULL REFERENCES control.tenant_databases(database_ref), schema_name text,   -- schema-tier item: the schema, else null
  ring text NOT NULL CHECK (ring IN ('internal','early','standard','late')), ord int NOT NULL,
  module text NOT NULL, migration text NOT NULL,
  state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','running','done','failed','skipped')),
  attempts int NOT NULL DEFAULT 0, started_at timestamptz, finished_at timestamptz, duration_ms int,
  error text, sqlstate text
);
CREATE UNIQUE INDEX ux_fleet_items_unique ON control.fleet_migration_items (run_id, database_ref, coalesce(schema_name,''), module, migration);
CREATE INDEX ix_fleet_items_run ON control.fleet_migration_items (run_id, state, ring, ord);
CREATE INDEX ix_fleet_items_failed ON control.fleet_migration_items (database_ref) WHERE state = 'failed';
```
Retention: runs and items 400 days; moves forever (audit anchor) except `verify_report` pruned after 400 days. Events: `tenant.move_*`, `fleet.migration_run_*`, `fleet.migration_item_failed`. Atoms: `instance.tenant.move`, `instance.fleet.read`, `instance.fleet.migrate`.

### 30.6 Tenant-side keys and fence
**Tier:** later

`control` keeps references only. **Wrapped data keys** live in the company's placement:
```sql
CREATE TABLE tenant_data_keys (                                  -- RLS-STD, FORCE; wrapped keys only, plaintext never stored
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL, generation int NOT NULL,
  wrapped_key bytea NOT NULL,                                    -- KMS Encrypt/GenerateDataKey ciphertext of the 256-bit data key
  kek_ref text NOT NULL,                                         -- which KEK/CMK wrapped it (ARN or alias), reference only
  encryption_context jsonb NOT NULL,                             -- {"workspace_id":"<uuid>","purpose":"workspace-data","v":1}
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','rotating','retired','shredded')),
  created_at timestamptz NOT NULL DEFAULT now(), retired_at timestamptz,
  UNIQUE (workspace_id, generation),
  CHECK (encryption_context->>'workspace_id' = workspace_id::text)
);
CREATE UNIQUE INDEX ux_tenant_data_keys_active ON tenant_data_keys (workspace_id) WHERE status = 'active';
```
Existing envelope-encrypted columns (`value_enc`, `config_enc`, `secret_enc`, `*_dek_wrapped`) use the active generation (`dek_generation` column request to owning domains: each `*_enc` table adds `key_generation int`; until then the generation is stored inside the ciphertext envelope header `v:1`). Crypto-shred sets `status='shredded'` and deletes `wrapped_key` content (`bytea` zeroed), then the shared KEK can no longer unwrap anything for the company. `tenant_data_keys` is written only through `tenantkms` (F00).

Fence (in **every data database**, schema `app`):
```sql
CREATE TABLE app.tenant_fence (
  workspace_id uuid PRIMARY KEY,
  epoch        bigint NOT NULL CHECK (epoch >= 1),
  state        text NOT NULL CHECK (state IN ('target','active','read_only','moved','deleted')),
  updated_at   timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON app.tenant_fence FROM PUBLIC, draqen_app;                   -- app role can only call the function below
CREATE FUNCTION app.assert_fence(ws uuid, expected_epoch bigint, write boolean) RETURNS void
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = app, pg_temp AS $$
DECLARE f app.tenant_fence%ROWTYPE;
BEGIN
  IF expected_epoch IS NULL THEN                                           -- allowed only when instance_config tenancy.mode = 'single_db' (checked in Go; DB check below)
    IF current_setting('app.fence_optional', true) IS DISTINCT FROM 'on' THEN RAISE EXCEPTION 'placement_epoch_required' USING ERRCODE = 'DQ001'; END IF;
    RETURN;
  END IF;
  SELECT * INTO f FROM app.tenant_fence WHERE workspace_id = ws;
  IF NOT FOUND OR f.epoch <> expected_epoch OR f.state NOT IN ('active','read_only')
     OR (write AND f.state <> 'active') THEN
    RAISE EXCEPTION 'placement_stale' USING ERRCODE = 'DQ001', DETAIL = coalesce(f.state,'missing');
  END IF;
END $$;
```
`app.fence_optional` is a database-level setting (`ALTER DATABASE ... SET app.fence_optional = 'on'`) only in single-database dev stacks; production profiles must not set it (migrationlint/`dq doctor` check). `app.set_context` (01 3.0) calls `app.assert_fence(ws, placement_epoch, NOT read_only_tx)` as its second statement in the same round trip (DO block or function body), not a second client call.
The orchestrators change fence rows only through `app.set_fence(ws, epoch, state)` (`SECURITY DEFINER`, role `draqen_control`/`draqen_migrate`).

### 30.7 `control.tenant_realm_index`, `control.tenant_member_index`, `control.tenant_summary`, `control.tenant_usage_rollup`
**Tier:** later

```sql
CREATE TABLE control.tenant_realm_index (                       -- written by event consumer `tenancy.index_realm` from realm.created|updated|deleted
  realm_id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES control.tenant_placements(workspace_id),
  provider text NOT NULL, issuer text NOT NULL, audience text NOT NULL,
  member_type text, is_enabled boolean NOT NULL DEFAULT true, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_realm_index_lookup ON control.tenant_realm_index (issuer, audience) WHERE is_enabled;
CREATE INDEX ix_realm_index_ws ON control.tenant_realm_index (workspace_id);

CREATE TABLE control.tenant_member_index (                      -- written by `tenancy.index_member` from member.joined|removed|suspended|unsuspended
  user_id uuid NOT NULL, workspace_id uuid NOT NULL REFERENCES control.tenant_placements(workspace_id),
  member_type text NOT NULL CHECK (member_type IN ('internal','customer','guest')),
  status text NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, workspace_id)
);
CREATE INDEX ix_member_index_ws ON control.tenant_member_index (workspace_id);

CREATE TABLE control.tenant_summary (                           -- replaces the single-DB view instance.workspace_summary in multi-DB mode
  workspace_id uuid PRIMARY KEY REFERENCES control.tenant_placements(workspace_id),
  slug citext NOT NULL, name text NOT NULL, status text NOT NULL, plan_key text, billable_seats numeric(10,2) NOT NULL DEFAULT 0,
  storage_bytes bigint NOT NULL DEFAULT 0, db_bytes bigint NOT NULL DEFAULT 0, member_count int NOT NULL DEFAULT 0,
  owner_email citext, tier text NOT NULL, region text NOT NULL, ring text NOT NULL, created_at timestamptz NOT NULL, last_active_at timestamptz,
  synced_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_tenant_summary_status ON control.tenant_summary (status, plan_key);

CREATE TABLE control.tenant_usage_rollup (
  workspace_id uuid NOT NULL REFERENCES control.tenant_placements(workspace_id), day date NOT NULL,
  metrics jsonb NOT NULL CHECK (jsonb_typeof(metrics) = 'object'),                -- {"v":1,"api_requests":..,"lambda_ms":..,"queue_messages":..,"db_bytes":..,"storage_bytes":..,"egress_bytes":..,"email_sent":..,"ai_tokens":..,"seats":..}
  PRIMARY KEY (workspace_id, day)
) PARTITION BY RANGE (day);                                                         -- monthly partitions, retention 25 months
```
Instance console role `draqen_instance` gets `SELECT` on `tenant_summary`, `tenant_usage_rollup`, `tenant_placements`, `tenant_databases` (minus secret-ref columns through the view `control.tenant_databases_public`), `tenant_limits`, `fleet_*`, `tenant_moves`. `owner_email` is the only personal data in `control`; the member index holds ids only.
Jobs: `tenant.summary_sync` (every 5 minutes per placement through system role: counts and seat data), `tenant.usage_rollup` (daily). Both read through `usage_counters`/`workspace_plans` of the placement; they never read content tables.

### 30.8 `support_access_grants` (tenant table, RLS-STD) and `instance_operator_scopes`
**Tier:** later

**Write path (DEC-1):** no role has direct INSERT, UPDATE or DELETE on `support_access_grants` or `instance_operator_scopes`; every write goes through the definer functions `support.request_grant_by_id`, `support.revoke_grant_by_id`, `support.use_grant_by_id` and the operator-scope functions of 01 3.0.3 (owner `draqen_definer`, `SET search_path`, `REVOKE ALL FROM PUBLIC`). Using a grant means entering the NOLOGIN role `draqen_support_access` for one transaction. The whole feature is tagged `later`; nothing ships at launch.

```sql
CREATE TABLE support_access_grants (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  requested_by_id uuid NOT NULL,                            -- operator (instance_admins) or company admin who created it; no FK (instance users are not tenant users)
  requested_by_kind text NOT NULL CHECK (requested_by_kind IN ('operator','company_admin','superadmin')),
  grantee_user_id uuid NOT NULL,                                 -- the operator who may use it
  access_level text NOT NULL CHECK (access_level IN ('diagnostics','read','write')),
  scope_type text NOT NULL DEFAULT 'workspace' CHECK (scope_type IN ('workspace','team')),
  scope_ids uuid[] NOT NULL DEFAULT '{}',                        -- team ids when scope_type='team'
  reason text NOT NULL CHECK (length(reason) BETWEEN 10 AND 1000),
  ticket_ref text,
  consent_state text NOT NULL DEFAULT 'pending' CHECK (consent_state IN ('pending','approved','denied','emergency')),
  customer_consent boolean NOT NULL DEFAULT false,               -- true only when consent_state='approved' by a company Owner/Admin
  consent_by_id uuid, consent_at timestamptz,
  cosigned_by_id uuid,                                      -- second instance admin for emergency grants
  starts_at timestamptz, expires_at timestamptz NOT NULL,
  revoked_at timestamptz, revoked_by_id uuid, revoke_reason text,
  last_used_at timestamptz, use_count int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), version int NOT NULL DEFAULT 1,
  CHECK (expires_at > coalesce(starts_at, created_at)),
  CHECK (expires_at <= coalesce(starts_at, created_at) + CASE access_level WHEN 'write' THEN interval '8 hours' ELSE interval '72 hours' END),
  CHECK (consent_state <> 'approved' OR (customer_consent AND consent_by_id IS NOT NULL)),
  CHECK (consent_state <> 'emergency' OR cosigned_by_id IS NOT NULL),
  CHECK (scope_type = 'workspace' OR cardinality(scope_ids) > 0),
  UNIQUE (workspace_id, id)
);
CREATE INDEX ix_support_grants_active ON support_access_grants (workspace_id, grantee_user_id) WHERE revoked_at IS NULL;
CREATE INDEX ix_support_grants_expiry ON support_access_grants (expires_at) WHERE revoked_at IS NULL;
```
Active iff `consent_state IN ('approved','emergency')`, `revoked_at IS NULL`, `starts_at <= now() < expires_at`. The `emergency` state is allowed only when `control.tenant_placements.support_access_policy='operator_emergency'`; trigger copies that fact via `app.workspace_support_policy()` (set by the placement, readable function). Retention: kept for life of the workspace (security audit). `trg_bump_authz_version` attached (column `revoked_at`, `expires_at`, `consent_state`). Events: `support_access.requested|approved|denied|used|revoked|expired`. Atoms: `workspace.support_access.manage` (company), `instance.tenant.support_access.request` (instance operator), `instance.tenant.support_access.cosign` (superadmin). Session behaviour: `multi-company-deployment.md` 4.4.

```sql
CREATE TABLE instance_operator_scopes (                          -- instance level (role draqen_auth/draqen_instance), no tenant access
  id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES instance_admins(user_id),   -- must have instance_admins.tier = 'operator'
  atoms text[] NOT NULL CHECK (cardinality(atoms) > 0),            -- subset of instance.* atoms (validated against permission_atoms where scope='instance')
  scope_kind text NOT NULL DEFAULT 'all' CHECK (scope_kind IN ('all','rings','workspaces','databases')),
  rings text[], workspace_ids uuid[], database_refs text[],
  expires_at timestamptz, granted_by_id uuid NOT NULL, revoked_at timestamptz, note text,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((scope_kind='rings') = (rings IS NOT NULL)), CHECK ((scope_kind='workspaces') = (workspace_ids IS NOT NULL)), CHECK ((scope_kind='databases') = (database_refs IS NOT NULL))
);
CREATE INDEX ix_operator_scopes_user ON instance_operator_scopes (user_id) WHERE revoked_at IS NULL;
```
Rules: only a superadmin (`instance.operator.manage`) writes it; the atoms `instance.account.ban`, `instance.plan.assign`, `instance.license.manage`, `instance.voucher.manage`, `instance.user.manage`, `instance.operator.manage`, `instance.tenant.delete` and `instance.tenant.support_access.cosign` can **never** be placed in `atoms` of an operator (CHECK in trigger); operators never receive atoms that read content. The authorizer evaluates `atoms` and scope against the target workspace's placement.

### 30.9 Other changes, seeds, migrations
- (Batch 5, U81 N01, proposal awaiting owner: the generated catalogue `db/tables/06` lists `feature_flags.rings` as `text`, from this sentence, while the control-plane DDL above types `rings` as `text[]`; recommend `text[] NULL`, added by the multi-company unit, and a typed row in 06 17.1 so the generated catalogue is right. The merged U81 table has no `rings` column.)
- `feature_flags` gains `rings text[] null` (null = all rings; evaluated with the workspace's `tenant_placements.ring`).
- `usage_counters` metric registry (24.5) adds: `db_bytes` (gauge), `lambda_ms`, `queue_messages`, `egress_bytes`, `email_sent` (exists), `api_requests` (exists).
- `feature_registry` and `plan_entitlements` additions: `tenancy.schema`, `tenancy.silo`, `tenancy.region_choice`, `tenancy.dedicated_kms` (boolean, Enterprise true, all other plans false, `lock_mode='hide'`, alias none). An operator may place a company regardless of the entitlement (operator override recorded as `workspace_entitlement_overrides` with reason) so contracts can be honoured.
- `instance_config` seed keys: `tenancy.mode` (`single_db` | `multi_db`, default `single_db`), `tenancy.max_schemas_per_database` (200), `tenancy.default_ring` (`standard`), `tenancy.resolver.ttl_s` (30), `tenancy.resolver.stale_if_error_s` (600), `tenancy.limits.pooled.*`, `tenancy.limits.schema.*`, `tenancy.limits.silo.*` (rate_rps, burst, max_concurrency, jobs_max_running, jobs_per_minute), `tenancy.support_access.default_hours` (4), `tenancy.support_access.max_hours` (72), `tenancy.move.write_pause_target_s` (30), `tenancy.move.write_pause_max_s` (120), `tenancy.move.soak_hours` (48), `tenancy.move.max_readonly_s` (900), `tenancy.delete_grace_days` (30), `tenancy.slug_quarantine_days` (30), `tenancy.queue.max_batch_share` (0.5).
- View `instance.workspace_summary`: in `tenancy.mode='multi_db'` it is `SELECT ... FROM control.tenant_summary`; in `single_db` it stays the current definition.
- **Migrations (module `tenancy`, expand-only, folder `db/migrations/tenancy/`):** `0001_control_schema` (schema, roles, `tenant_databases`, `tenant_placements`, `set_placement`, guards, seed `primary` placement for every existing workspace); `0002_limits_moves_fleet` (`tenant_limits`, `tenant_moves`, fleet tables); `0003_indexes_summary` (realm/member index, `tenant_summary`, `tenant_usage_rollup` and first partitions); `0004_fence_keys` (`app.tenant_fence`, `assert_fence`, `set_fence`, `tenant_data_keys`, `set_context` extension in cooperation with 01); `0005_support_operator` (`support_access_grants`, `instance_operator_scopes`, `instance_admins.tier`, seeds above). Backfill for an existing single-DB deployment: one `tenant_placements` row per workspace (`database_ref='primary'`, `tier='pooled'`, `epoch=1`, `status` from `workspaces.status`), one `tenant_fence` row, indexes filled from existing `auth_realms`/`workspace_members`; the migration is idempotent.

### 30.10 Invariants
| # | Invariant | Enforced by |
|---|---|---|
| T1 | A company has exactly one placement row; `database_ref/tier/schema_name` change only through `control.set_placement` with the expected epoch | PK, trigger, function |
| T2 | At most one active company per silo database; schema names unique per database | partial unique indexes |
| T3 | Every transaction of a tenant runs only if the target database fence for `(workspace_id, epoch)` is `active` (or `read_only` for read-only transactions) | `app.assert_fence` in `set_context` |
| T4 | Secrets columns of `control` contain references, never DSNs or passwords | CHECK constraints, secret-scan test |
| T5 | Slug unique across the deployment, quarantined 30 days after deletion | unique index + tombstone |
| T6 | An operator can never hold ban/plan/licence/user/operator-management atoms | trigger on `instance_operator_scopes` |
| T7 | Support grants have a hard expiry (<= 72 h, `write` <= 8 h) and only an Owner/Admin consent (or a co-signed emergency where the placement policy allows) activates them | CHECKs, trigger |
| T8 | Move and delete never run while another move is active for the company | `ux_tenant_moves_active` |

### 30.11 DECISIONS-NEEDED (this section)
`D-MC-3` (control plane location), `D-MC-5` (emergency support), `D-MC-6` (key model), `D-MC-7` (user projection), `D-MC-12` (schema cap), `D-MC-13` (operator modelling); defaults as in `multi-company-deployment.md` section 14. Requests to 01 (`instance_admins.tier`, `set_context` argument, user projection flag) are listed in section 11 of that guide.

