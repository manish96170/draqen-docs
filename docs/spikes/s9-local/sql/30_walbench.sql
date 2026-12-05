CREATE SCHEMA IF NOT EXISTS bench;
CREATE OR REPLACE PROCEDURE bench.mix(nloops int, ws uuid, nm text, nissues int) LANGUAGE plpgsql AS $$
DECLARE i int; n int; g int; iss uuid; m bigint := 7000000000; t0 timestamptz; durs float8[] := '{}';
BEGIN
  FOR i IN 1..nloops LOOP
    t0 := clock_timestamp();
    m := m + 1; n := 1 + (i % 5); g := 1 + (i * 7919) % nissues;
    UPDATE workspace_sync SET last_sync_id = last_sync_id + 1 WHERE workspace_id = ws;
    UPDATE issues SET version = version + 1, updated_at = now(), txn_marker = m, sync_id = i WHERE id = md5(nm||'i'||g)::uuid RETURNING id INTO iss;
    INSERT INTO comments (id, workspace_id, issue_id, body, txn_marker) SELECT gen_random_uuid(), ws, iss, 'c', m FROM generate_series(1,n);
    INSERT INTO issue_events (id, workspace_id, issue_id, kind, created_at, txn_marker) SELECT gen_random_uuid(), ws, iss, 'ev', now(), m FROM generate_series(1,n);
    INSERT INTO change_log (id, workspace_id, sync_id, entity, entity_id, op, n, txn_marker) SELECT gen_random_uuid(), ws, i, 'issue', iss, 'upsert', n, m FROM generate_series(1,n);
    INSERT INTO outbox (id, workspace_id, issue_id, topic, txn_marker) SELECT gen_random_uuid(), ws, iss, 't', m FROM generate_series(1,n);
    IF i % 5 = 0 THEN INSERT INTO team_counters VALUES (ws, md5(nm||'t'||(i%5))::uuid, 1) ON CONFLICT (team_id) DO UPDATE SET open_count = team_counters.open_count + 1; END IF;
    IF i % 10 = 0 THEN DELETE FROM comments WHERE id IN (SELECT id FROM comments WHERE workspace_id = ws AND txn_marker = m - 5 LIMIT 1); END IF;
    COMMIT;
    durs := durs || (extract(epoch from clock_timestamp() - t0) * 1000);
  END LOOP;
  PERFORM set_config('bench.p95', (SELECT (array_agg(x ORDER BY x))[ceil(0.95*array_length(durs,1))::int]::text FROM unnest(durs) x), false);
  RAISE NOTICE 'p95_ms=% ', current_setting('bench.p95');
END $$;
