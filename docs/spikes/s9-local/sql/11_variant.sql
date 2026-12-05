-- replica identity variant: psql -v variant=A|B|C|D ; A and D need nothing here (A: default PK, D: PK changed in 10_schema.sql)
SELECT set_config('s9.variant', :'variant', false);
DO $$
DECLARE r record; v text := current_setting('s9.variant'); cols text; ix text; p record;
BEGIN
  IF v = 'B' THEN
    FOR r IN SELECT tbl FROM control.tenant_table_registry LOOP
      EXECUTE format('ALTER TABLE %I REPLICA IDENTITY FULL', r.tbl);
    END LOOP;
    FOR p IN SELECT inhrelid::regclass AS c FROM pg_inherits WHERE inhparent='issue_events'::regclass LOOP
      EXECUTE format('ALTER TABLE %s REPLICA IDENTITY FULL', p.c);
    END LOOP;
  ELSIF v = 'C' THEN
    FOR r IN SELECT tbl FROM control.tenant_table_registry LOOP
      SELECT string_agg(quote_ident(a.attname), ', ' ORDER BY k.ord) INTO cols
        FROM pg_index i CROSS JOIN LATERAL unnest(i.indkey) WITH ORDINALITY k(attnum, ord)
        JOIN pg_attribute a ON a.attrelid=i.indrelid AND a.attnum=k.attnum
       WHERE i.indrelid=r.tbl::regclass AND i.indisprimary AND a.attname <> 'workspace_id';
      ix := 'ux_ws_' || r.tbl;
      EXECUTE format('CREATE UNIQUE INDEX %I ON %I (workspace_id%s)', ix, r.tbl, coalesce(', '||cols,''));
      IF r.tbl = 'issue_events' THEN
        FOR p IN SELECT inhrelid::regclass AS c FROM pg_inherits WHERE inhparent='issue_events'::regclass LOOP
          EXECUTE format('ALTER TABLE %s REPLICA IDENTITY USING INDEX %I', p.c,
            (SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid=i.indexrelid JOIN pg_inherits h ON h.inhrelid=c.oid
              WHERE i.indrelid=p.c AND h.inhparent=ix::regclass));
        END LOOP;
      END IF;
      EXECUTE format('ALTER TABLE %I REPLICA IDENTITY USING INDEX %I', r.tbl, ix);
    END LOOP;
  END IF;
END $$;
