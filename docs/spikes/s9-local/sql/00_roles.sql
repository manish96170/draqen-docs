-- cluster-level roles (run once per container, as superuser)
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='draqen_migrate') THEN CREATE ROLE draqen_migrate LOGIN NOBYPASSRLS CREATEDB; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='draqen_app') THEN CREATE ROLE draqen_app LOGIN NOBYPASSRLS NOREPLICATION; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='draqen_system') THEN CREATE ROLE draqen_system LOGIN BYPASSRLS NOREPLICATION; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dq_repl') THEN CREATE ROLE dq_repl LOGIN REPLICATION NOBYPASSRLS; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dq_subowner') THEN CREATE ROLE dq_subowner LOGIN NOBYPASSRLS; END IF;
END $$;
