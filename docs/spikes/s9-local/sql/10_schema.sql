-- usage: psql -v variant=A|B|C|D -d <db> -f 10_schema.sql   (run as draqen_migrate, owner of everything)
CREATE SCHEMA IF NOT EXISTS app;
CREATE SCHEMA IF NOT EXISTS control;
\if :{?variant} \else \set variant A \endif
SELECT (:'variant' = 'D') AS vd \gset

CREATE TABLE app.tenant_fence (workspace_id uuid PRIMARY KEY, state text NOT NULL CHECK (state IN ('active','read_only','moved','target')), epoch int NOT NULL);
CREATE TABLE control.tenant_placements (workspace_id uuid PRIMARY KEY, database_ref text NOT NULL, tier text NOT NULL, epoch int NOT NULL);

CREATE TABLE workspaces (id uuid PRIMARY KEY, workspace_id uuid NOT NULL, name text NOT NULL);
CREATE TABLE users_proj (id uuid NOT NULL, workspace_id uuid NOT NULL, email text NOT NULL, PRIMARY KEY (id));
CREATE TABLE teams (id uuid PRIMARY KEY, workspace_id uuid NOT NULL, name text NOT NULL);
CREATE TABLE issues (id uuid NOT NULL, workspace_id uuid NOT NULL, team_id uuid NOT NULL REFERENCES teams(id), title text NOT NULL, status text NOT NULL, version int NOT NULL DEFAULT 1, updated_at timestamptz NOT NULL DEFAULT now(), txn_marker bigint, sync_id bigint NOT NULL DEFAULT 0, PRIMARY KEY (id));
CREATE TABLE comments (id uuid NOT NULL, workspace_id uuid NOT NULL, issue_id uuid NOT NULL REFERENCES issues(id), body text NOT NULL, version int NOT NULL DEFAULT 1, updated_at timestamptz NOT NULL DEFAULT now(), txn_marker bigint, PRIMARY KEY (id));
CREATE TABLE issue_events (id uuid NOT NULL, workspace_id uuid NOT NULL, issue_id uuid NOT NULL REFERENCES issues(id), kind text NOT NULL, created_at timestamptz NOT NULL, txn_marker bigint, PRIMARY KEY (id, created_at)) PARTITION BY RANGE (created_at);
CREATE TABLE issue_events_2026_11 PARTITION OF issue_events FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');
CREATE TABLE issue_events_2026_12 PARTITION OF issue_events FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');
CREATE TABLE issue_events_2027_01 PARTITION OF issue_events FOR VALUES FROM ('2027-01-01') TO ('2027-02-01');
CREATE TABLE labels (id uuid PRIMARY KEY, workspace_id uuid NOT NULL, name text NOT NULL);
CREATE TABLE issue_labels (workspace_id uuid NOT NULL, issue_id uuid NOT NULL REFERENCES issues(id), label_id uuid NOT NULL REFERENCES labels(id), txn_marker bigint, PRIMARY KEY (issue_id, label_id));
CREATE TABLE change_log (id uuid PRIMARY KEY, workspace_id uuid NOT NULL, sync_id bigint NOT NULL, entity text NOT NULL, entity_id uuid NOT NULL, op text NOT NULL, n int NOT NULL DEFAULT 1, txn_marker bigint, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE outbox (id uuid PRIMARY KEY, workspace_id uuid NOT NULL, issue_id uuid, topic text NOT NULL, relayed_at timestamptz, txn_marker bigint, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE team_counters (workspace_id uuid NOT NULL, team_id uuid NOT NULL REFERENCES teams(id), open_count bigint NOT NULL DEFAULT 0, PRIMARY KEY (team_id));
CREATE TABLE workspace_sync (workspace_id uuid PRIMARY KEY, last_sync_id bigint NOT NULL DEFAULT 0, hb_ts timestamptz);
-- H4 only: identity / serial / generated column / sequence-backed table
CREATE TABLE seq_demo (n bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, workspace_id uuid NOT NULL, note text);
CREATE TABLE serial_demo (n serial PRIMARY KEY, workspace_id uuid NOT NULL);
CREATE TABLE gen_demo (id uuid PRIMARY KEY, workspace_id uuid NOT NULL, a int NOT NULL, b int NOT NULL, total int GENERATED ALWAYS AS (a + b) STORED);

CREATE INDEX ON issues (workspace_id, team_id);
CREATE INDEX ON issues (txn_marker);
CREATE INDEX ON comments (issue_id);
CREATE INDEX ON comments (txn_marker);
CREATE INDEX ON issue_events (issue_id);
CREATE INDEX ON issue_events (txn_marker);
CREATE INDEX ON outbox (txn_marker);
CREATE INDEX ON outbox (workspace_id) WHERE relayed_at IS NULL;  -- relay / drain lookup (S9: without it the freeze drain scans the whole table)
CREATE INDEX ON change_log (workspace_id, sync_id);
CREATE INDEX ON change_log (txn_marker);
CREATE INDEX ON issue_labels (workspace_id);

-- replica identity variants (registry of tenant tables with a key; partition parent handled the same way)
CREATE TABLE control.tenant_table_registry (tbl text PRIMARY KEY, filter_col text NOT NULL DEFAULT 'workspace_id');
INSERT INTO control.tenant_table_registry(tbl) VALUES ('workspaces'),('users_proj'),('teams'),('issues'),('comments'),('issue_events'),('labels'),('issue_labels'),('change_log'),('outbox'),('team_counters'),('workspace_sync'),('seq_demo'),('serial_demo'),('gen_demo');

\if :vd
  -- D: PK becomes (workspace_id, <old pk cols>)
  ALTER TABLE workspaces DROP CONSTRAINT workspaces_pkey, ADD PRIMARY KEY (workspace_id, id);
  ALTER TABLE users_proj DROP CONSTRAINT users_proj_pkey, ADD PRIMARY KEY (workspace_id, id);
  ALTER TABLE labels DROP CONSTRAINT labels_pkey CASCADE, ADD PRIMARY KEY (workspace_id, id);
  ALTER TABLE teams DROP CONSTRAINT teams_pkey CASCADE, ADD PRIMARY KEY (workspace_id, id);
  ALTER TABLE issues DROP CONSTRAINT issues_pkey CASCADE, ADD PRIMARY KEY (workspace_id, id);
  ALTER TABLE comments DROP CONSTRAINT comments_pkey, ADD PRIMARY KEY (workspace_id, id);
  ALTER TABLE issue_events DROP CONSTRAINT issue_events_pkey, ADD PRIMARY KEY (workspace_id, id, created_at);
  ALTER TABLE issue_labels DROP CONSTRAINT issue_labels_pkey, ADD PRIMARY KEY (workspace_id, issue_id, label_id);
  ALTER TABLE change_log DROP CONSTRAINT change_log_pkey, ADD PRIMARY KEY (workspace_id, id);
  ALTER TABLE outbox DROP CONSTRAINT outbox_pkey, ADD PRIMARY KEY (workspace_id, id);
  ALTER TABLE team_counters DROP CONSTRAINT team_counters_pkey, ADD PRIMARY KEY (workspace_id, team_id);
  ALTER TABLE seq_demo DROP CONSTRAINT seq_demo_pkey, ADD PRIMARY KEY (workspace_id, n);
  ALTER TABLE serial_demo DROP CONSTRAINT serial_demo_pkey, ADD PRIMARY KEY (workspace_id, n);
  ALTER TABLE gen_demo DROP CONSTRAINT gen_demo_pkey, ADD PRIMARY KEY (workspace_id, id);
  -- FKs dropped by CASCADE are not recreated in variant D (simple FKs need a unique (id)); re-add as composite
  ALTER TABLE issues ADD FOREIGN KEY (workspace_id, team_id) REFERENCES teams(workspace_id, id);
  ALTER TABLE comments ADD FOREIGN KEY (workspace_id, issue_id) REFERENCES issues(workspace_id, id);
  ALTER TABLE issue_events ADD FOREIGN KEY (workspace_id, issue_id) REFERENCES issues(workspace_id, id);
  ALTER TABLE issue_labels ADD FOREIGN KEY (workspace_id, issue_id) REFERENCES issues(workspace_id, id);
  ALTER TABLE issue_labels ADD FOREIGN KEY (workspace_id, label_id) REFERENCES labels(workspace_id, id);
  ALTER TABLE team_counters ADD FOREIGN KEY (workspace_id, team_id) REFERENCES teams(workspace_id, id);
\endif
\if :{?dummy} \endif
