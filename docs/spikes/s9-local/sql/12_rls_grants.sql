DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT c.oid::regclass AS t FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='public' AND c.relkind IN ('r','p') AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid=c.oid AND a.attname='workspace_id' AND NOT a.attisdropped) LOOP
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', r.t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', r.t);
    EXECUTE format($f$CREATE POLICY tenant_isolation ON %s USING (workspace_id = nullif(current_setting('app.workspace_id', true), '')::uuid) WITH CHECK (workspace_id = nullif(current_setting('app.workspace_id', true), '')::uuid)$f$, r.t);
  END LOOP;
END $$;
GRANT USAGE ON SCHEMA app, control TO draqen_app, draqen_system;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO draqen_app, draqen_system;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO draqen_app, draqen_system;
GRANT SELECT ON app.tenant_fence TO draqen_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON app.tenant_fence, control.tenant_placements TO draqen_system;
CREATE OR REPLACE FUNCTION app.set_context(ws uuid, ep int) RETURNS void LANGUAGE plpgsql AS $$
DECLARE f app.tenant_fence%ROWTYPE;
BEGIN
  SELECT * INTO f FROM app.tenant_fence WHERE workspace_id = ws;
  IF NOT FOUND OR f.epoch <> ep THEN RAISE EXCEPTION 'placement_stale' USING ERRCODE='DQ001'; END IF;
  IF f.state <> 'active' THEN RAISE EXCEPTION 'tenant_read_only' USING ERRCODE='DQ002'; END IF;
  PERFORM set_config('app.workspace_id', ws::text, true);
END $$;
CREATE OR REPLACE FUNCTION app.set_context_ro(ws uuid) RETURNS void LANGUAGE sql AS $$ SELECT set_config('app.workspace_id', ws::text, true) $$;
CREATE OR REPLACE FUNCTION app.set_context_read(ws uuid, ep int) RETURNS void LANGUAGE plpgsql AS $$
DECLARE f app.tenant_fence%ROWTYPE;
BEGIN
  SELECT * INTO f FROM app.tenant_fence WHERE workspace_id = ws;
  IF NOT FOUND OR f.epoch <> ep OR f.state IN ('moved','target') THEN RAISE EXCEPTION 'placement_stale' USING ERRCODE='DQ001'; END IF;
  PERFORM set_config('app.workspace_id', ws::text, true);
END $$;
GRANT EXECUTE ON FUNCTION app.set_context(uuid,int), app.set_context_read(uuid,int), app.set_context_ro(uuid) TO draqen_app, draqen_system;
