-- H4 catalog scan (run on the target database)
SELECT 'sequences' AS what, c.relname, d.refobjid::regclass::text AS owned_by FROM pg_class c LEFT JOIN pg_depend d ON d.objid=c.oid AND d.deptype IN ('a','i') WHERE c.relkind='S' AND c.relnamespace='public'::regnamespace ORDER BY 2;
SELECT 'identity' AS what, attrelid::regclass::text, attname, attidentity FROM pg_attribute WHERE attidentity <> '' AND attrelid::regclass::text !~ '^pg_' AND NOT attisdropped;
SELECT 'serial_default' AS what, attrelid::regclass::text, attname FROM pg_attribute a JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum WHERE pg_get_expr(d.adbin,d.adrelid) LIKE 'nextval(%' AND a.attrelid::regclass::text !~ '^pg_';
SELECT 'generated' AS what, attrelid::regclass::text, attname FROM pg_attribute WHERE attgenerated <> '' AND NOT attisdropped;
SELECT 'oid_columns' AS what, attrelid::regclass::text, attname FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid WHERE a.attnum > 0 AND a.atttypid IN ('oid'::regtype,'regclass'::regtype) AND c.relnamespace='public'::regnamespace AND c.relkind IN ('r','p') AND NOT attisdropped;
SELECT 'pg_largeobject_rows' AS what, count(*) FROM pg_largeobject;
SELECT 'pg_largeobject_metadata' AS what, count(*) FROM pg_largeobject_metadata;
