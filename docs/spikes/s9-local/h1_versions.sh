#!/bin/bash
# H1 on another PG major: h1_versions.sh <15|17>
V=$1; export SRC=dqs9-src$V DST=dqs9-dst$V
case "$SRC$DST" in dqs9-src*dqs9-dst*) ;; *) echo refusing; exit 2;; esac
source "$(dirname "$0")/common.sh"; source "$(dirname "$0")/env.sh"
P1=$((47320+V)); P2=$((47340+V)); OUT=results/h1_pg$V.txt; : > $OUT
for n in $SRC:$P1 $DST:$P2; do docker run -d --name ${n%%:*} --network dqs9-net --cpus 1 --memory 2g -p 127.0.0.1:${n##*:}:5432 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:$V "${PGFLAGS[@]}" >/dev/null; done
sleep 10
for c in $SRC $DST; do docker exec -i $c psql -U postgres -q < sql/00_roles.sql; done
docker exec $SRC psql -U postgres -Atc "select version()" | tee -a $OUT
sql/setup_db.sh $SRC pool B >/dev/null 2>&1; sql/setup_db.sh $DST pool B >/dev/null 2>&1
S -d pool -q < sql/20_gen.sql; S -d pool -qc "SELECT gen.tenant('m01', 10000); SELECT gen.tenant('o01', 2000); SELECT gen.tenant('o02', 2000)" >/dev/null
WS=$(wsid m01)
S -d pool -qc "$(pubsql pool $WS pub_h1)" >/dev/null
D -d pool -qc "INSERT INTO app.tenant_fence VALUES ('$WS','target',0)" >/dev/null
OPT=""; [ $V -ge 16 ] && OPT=", run_as_owner=true"
S -d pool -qc "ALTER ROLE dq_repl BYPASSRLS; GRANT SELECT ON ALL TABLES IN SCHEMA public TO dq_repl; GRANT USAGE ON SCHEMA public TO dq_repl"
t0=$(date +%s)
D -d pool -qc "CREATE SUBSCRIPTION sub_h1 CONNECTION 'host=$SRC dbname=pool user=dq_repl' PUBLICATION pub_h1 WITH (copy_data=true, slot_name='dqs9_h1' $OPT)" 2>&1 | grep -v NOTICE
for i in $(seq 1 300); do st=$(D -d pool -Atc "select string_agg(distinct srsubstate::text, ',') from pg_subscription_rel"); [ "$st" = r ] && break; sleep 1; done
echo "sync states: $st after $(( $(date +%s) - t0 )) s" | tee -a $OUT
for t in $(S -d pool -Atc "select tbl from control.tenant_table_registry order by 1"); do
  a=$(S -d pool -Atc "select count(*) from $t where workspace_id='$WS'"); b=$(D -d pool -Atc "select count(*) from $t where workspace_id='$WS'"); f=$(D -d pool -Atc "select count(*) from $t where workspace_id <> '$WS'")
  echo "$t src_filtered=$a dst=$b dst_foreign=$f $([ "$a" = "$b" ] && [ "$f" = 0 ] && echo OK || echo MISMATCH)" | tee -a $OUT
done
echo "dst log ERROR lines: $(docker logs $DST 2>&1 | grep -c ERROR)" | tee -a $OUT
# H2 style check on this version: UPDATE and DELETE flow through
S -d pool -qc "UPDATE issues SET version=version+5 WHERE workspace_id='$WS'; DELETE FROM issue_labels WHERE workspace_id='$WS' AND issue_id=md5('m01i2')::uuid; INSERT INTO issue_events SELECT gen_random_uuid(), '$WS', md5('m01i3')::uuid, 'x', '2026-12-05', 9 " >/dev/null
sleep 3
echo "after UPDATE/DELETE/INSERT-on-partition: dst version sum=$(D -d pool -Atc "select sum(version) from issues where workspace_id='$WS'") src=$(S -d pool -Atc "select sum(version) from issues where workspace_id='$WS'"), issue_labels $(D -d pool -Atc "select count(*) from issue_labels where workspace_id='$WS'")/$(S -d pool -Atc "select count(*) from issue_labels where workspace_id='$WS'"), events $(D -d pool -Atc "select count(*) from issue_events where workspace_id='$WS'")/$(S -d pool -Atc "select count(*) from issue_events where workspace_id='$WS'")" | tee -a $OUT
D -d pool -qc "ALTER SUBSCRIPTION sub_h1 DISABLE; ALTER SUBSCRIPTION sub_h1 SET (slot_name=NONE); DROP SUBSCRIPTION sub_h1" >/dev/null 2>&1
docker rm -f -v $SRC $DST >/dev/null
