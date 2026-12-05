CREATE SCHEMA IF NOT EXISTS gen;
CREATE OR REPLACE FUNCTION gen.ws(name text) RETURNS uuid LANGUAGE sql IMMUTABLE AS $$ SELECT md5('dqs9-ws-' || name)::uuid $$;
CREATE OR REPLACE FUNCTION gen.tenant(name text, n int) RETURNS void LANGUAGE plpgsql AS $$
DECLARE ws uuid := gen.ws(name);
BEGIN
  INSERT INTO workspaces VALUES (ws, ws, name);
  INSERT INTO users_proj SELECT md5(name||'u'||g)::uuid, ws, 'u'||g||'@'||name||'.example.test' FROM generate_series(1,20) g;
  INSERT INTO teams SELECT md5(name||'t'||g)::uuid, ws, 'team'||g FROM generate_series(0,4) g;
  INSERT INTO labels SELECT md5(name||'l'||g)::uuid, ws, 'label'||g FROM generate_series(0,19) g;
  INSERT INTO team_counters SELECT ws, md5(name||'t'||g)::uuid, n/5 FROM generate_series(0,4) g;
  INSERT INTO workspace_sync VALUES (ws, n, now());
  INSERT INTO issues (id, workspace_id, team_id, title, status, version, updated_at, txn_marker, sync_id)
    SELECT md5(name||'i'||g)::uuid, ws, md5(name||'t'||(g%5))::uuid, 'Issue '||g||' '||md5(g::text), (ARRAY['open','doing','done'])[1+g%3], 1, now() - (g||' seconds')::interval, 0, g FROM generate_series(1,n) g;
  INSERT INTO comments (id, workspace_id, issue_id, body, txn_marker)
    SELECT md5(name||'c'||g||'-'||k)::uuid, ws, md5(name||'i'||g)::uuid, repeat('lorem ', 10)||g, 0 FROM generate_series(1,n) g, generate_series(1,3) k;
  INSERT INTO issue_events (id, workspace_id, issue_id, kind, created_at, txn_marker)
    SELECT md5(name||'e'||g||'-'||k)::uuid, ws, md5(name||'i'||g)::uuid, 'ev'||k, timestamptz '2026-11-01' + ((g*5+k) % 85 || ' days')::interval, 0 FROM generate_series(1,n) g, generate_series(1,5) k;
  INSERT INTO issue_labels SELECT ws, md5(name||'i'||g)::uuid, md5(name||'l'||(g%20))::uuid, 0 FROM generate_series(1,n) g;
  INSERT INTO issue_labels SELECT ws, md5(name||'i'||g)::uuid, md5(name||'l'||((g+7)%20))::uuid, 0 FROM generate_series(1,n) g WHERE g%2=0;
  INSERT INTO change_log (id, workspace_id, sync_id, entity, entity_id, op, n, txn_marker)
    SELECT md5(name||'cl'||g)::uuid, ws, g, 'issue', md5(name||'i'||g)::uuid, 'upsert', 1, 0 FROM generate_series(1,n) g;
  INSERT INTO outbox (id, workspace_id, issue_id, topic, relayed_at, txn_marker)
    SELECT md5(name||'o'||g)::uuid, ws, md5(name||'i'||g)::uuid, 'issue.created', now(), 0 FROM generate_series(1,n) g;
  INSERT INTO seq_demo (workspace_id, note) SELECT ws, 'n'||g FROM generate_series(1,50) g;
  INSERT INTO serial_demo (workspace_id) SELECT ws FROM generate_series(1,50) g;
  INSERT INTO gen_demo SELECT md5(name||'g'||g)::uuid, ws, g, g*2 FROM generate_series(1,50) g;
  INSERT INTO app.tenant_fence VALUES (ws, 'active', 1);
  INSERT INTO control.tenant_placements VALUES (ws, 'src', 'pooled', 1);
END $$;
