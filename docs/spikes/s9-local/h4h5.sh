#!/bin/bash
# H4 (sequences, catalog scan, generated column, large objects) and H5 post-move role behaviour, on a synced target of one 10k tenant (no load)
cd "$(dirname "$0")" && source ./common.sh
s9_require_owned_container $SRC; s9_require_owned_container $DST
T=${1:-m02}; WS=$(wsid $T); FW=$(wsid o01); ./reset_tenant.sh $T
DB=t_h4h5_$$; sql/setup_db.sh $DST $DB B >/dev/null || exit 3
S -d pool -q < sql/40_verify.sql 2>/dev/null
S -d pool -qc "$(pubsql pool $WS pub_h4h5)" >/dev/null
docker exec -i $DST psql -U postgres -d $DB -qc "INSERT INTO app.tenant_fence VALUES ('$WS','target',0)"
docker exec -i $DST psql -U postgres -d $DB -qc "CREATE SUBSCRIPTION sub_h4h5 CONNECTION 'host=$SRC dbname=pool user=dq_repl' PUBLICATION pub_h4h5 WITH (copy_data=true, slot_name='dqs9_h4h5', run_as_owner=true)" 2>&1 | grep -v NOTICE
for i in $(seq 1 120); do st=$(docker exec $DST psql -U postgres -d $DB -Atc "select string_agg(distinct srsubstate::text, ',') from pg_subscription_rel"); [ "$st" = r ] && break; sleep 1; done
echo "sync: $st"
O=results/h4.txt; echo "== H4 catalog scan on target" | tee $O
docker exec -i $DST psql -U postgres -d $DB -At -F' | ' < sql/50_catalog_scan.sql | tee -a $O
echo "== sequence state before fix (target) vs max(n)" | tee -a $O
docker exec $DST psql -U postgres -d $DB -At -c "select 'seq_demo', last_value, is_called, (select max(n) from seq_demo) from seq_demo_n_seq; select 'serial_demo', last_value, is_called, (select max(n) from serial_demo) from serial_demo_n_seq" | tee -a $O
echo "== collision without the sequence step: 400 inserts with the sequence at 1" | tee -a $O
docker exec $DST psql -U postgres -d $DB -qc "select setval('serial_demo_n_seq', 1, false)" >/dev/null
docker exec -i $DST psql -U draqen_app -d $DB -At 2>&1 <<SQL | grep -E "ERROR|DETAIL" | tee -a $O
BEGIN;
select set_config('app.workspace_id','$WS',true);
INSERT INTO serial_demo (workspace_id) SELECT '$WS' FROM generate_series(1,400);
ROLLBACK;
SQL
echo "== after setval(max+1000)" | tee -a $O
docker exec $DST psql -U postgres -d $DB -qc "select setval('serial_demo_n_seq', (select max(n) from serial_demo)+1000); select setval('seq_demo_n_seq', (select max(n) from seq_demo)+1000)" >/dev/null
docker exec -i $DST psql -U draqen_app -d $DB -At 2>&1 <<SQL | tee -a $O
BEGIN;
select set_config('app.workspace_id','$WS',true);
INSERT INTO serial_demo (workspace_id) VALUES ('$WS') RETURNING n;
INSERT INTO seq_demo (workspace_id, note) VALUES ('$WS','post') RETURNING n;
ROLLBACK;
SQL
docker exec $DST psql -U postgres -d $DB -Atc "select 'generated mismatches', count(*) from gen_demo where total <> a+b; select 'gen rows', count(*) from gen_demo where workspace_id='$WS'" | tee -a $O
O=results/h5_post.txt; echo "== H5 post-move roles on target" | tee $O
P() { docker exec -i $DST psql -U draqen_app -d $DB -At -c "$1" 2>&1 | tr '\n' ' '; echo; }
echo "own ws issues:  $(P "BEGIN; select set_config('app.workspace_id','$WS',true); select count(*) from issues; ROLLBACK;")" | tee -a $O
echo "other ws ctx issues: $(P "BEGIN; select set_config('app.workspace_id','$FW',true); select count(*) from issues; ROLLBACK;")" | tee -a $O
echo "no ctx issues: $(P "select count(*) from issues")" | tee -a $O
echo "insert other ws (WITH CHECK): $(P "BEGIN; select set_config('app.workspace_id','$WS',true); INSERT INTO labels VALUES (gen_random_uuid(),'$FW','x'); ROLLBACK;")" | tee -a $O
echo "draqen_app attributes (replication, bypassrls, super): $(docker exec $DST psql -U postgres -Atc "select rolreplication, rolbypassrls, rolsuper from pg_roles where rolname='draqen_app'")" | tee -a $O
echo "draqen_app create slot: $(P "select pg_create_logical_replication_slot('x','pgoutput')")" | tee -a $O
echo "draqen_app create subscription: $(P "CREATE SUBSCRIPTION s CONNECTION 'host=x' PUBLICATION p WITH (connect=false)")" | tee -a $O
echo "draqen_app reads pg_replication_slots on the source: $(docker exec $SRC psql -U draqen_app -d pool -Atc "select slot_name from pg_replication_slots" 2>&1 | tr '\n' ' ')" | tee -a $O
docker exec $SRC psql -U postgres -d pool -qc "REVOKE SELECT ON pg_replication_slots FROM PUBLIC"
echo "after REVOKE SELECT ON pg_replication_slots FROM PUBLIC: $(docker exec $SRC psql -U draqen_app -d pool -Atc "select slot_name from pg_replication_slots" 2>&1 | tr '\n' ' ')" | tee -a $O
docker exec $SRC psql -U postgres -d pool -qc "GRANT SELECT ON pg_replication_slots TO PUBLIC"
docker exec $DST psql -U postgres -d $DB -qc "ALTER SUBSCRIPTION sub_h4h5 DISABLE; ALTER SUBSCRIPTION sub_h4h5 SET (slot_name=NONE); DROP SUBSCRIPTION sub_h4h5" >/dev/null 2>&1
S -d pool -qc "DROP PUBLICATION IF EXISTS pub_h4h5" >/dev/null; S -qc "SELECT pg_drop_replication_slot('dqs9_h4h5')" >/dev/null 2>&1
s9_drop_db $DST $DB
