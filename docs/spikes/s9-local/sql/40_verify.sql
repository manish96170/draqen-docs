CREATE SCHEMA IF NOT EXISTS verify;
-- whole-row hash buckets per table (16 buckets), all columns, for one workspace
CREATE OR REPLACE FUNCTION verify.chunks(p_tbl text, ws uuid) RETURNS TABLE (tbl text, bucket int, n bigint, h text) LANGUAGE plpgsql AS $$
BEGIN
  RETURN QUERY EXECUTE format($q$
    SELECT %L::text, bucket, count(*), md5(string_agg(rh, ',' ORDER BY rh)) FROM
      (SELECT md5(t::text) AS rh, (('x'||substr(md5(t::text),1,4))::bit(16)::int %% 16) AS bucket FROM %I t WHERE workspace_id = $1) x
    GROUP BY bucket ORDER BY bucket$q$, p_tbl, p_tbl) USING ws;
END $$;
CREATE OR REPLACE FUNCTION verify.foreign_rows(ws uuid) RETURNS TABLE (tbl text, n bigint) LANGUAGE plpgsql AS $$
DECLARE r record; c bigint;
BEGIN
  FOR r IN SELECT x.tbl FROM control.tenant_table_registry x ORDER BY 1 LOOP
    EXECUTE format('SELECT count(*) FROM %I WHERE workspace_id <> $1', r.tbl) INTO c USING ws;
    tbl := r.tbl; n := c; RETURN NEXT;
  END LOOP;
END $$;
