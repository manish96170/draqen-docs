#!/bin/bash
# H1 exactness on the run-owned PG 16 pair, no load: filtered copy of one tenant, then all 15 registry tables compared (whole-row hash buckets)
# against the source, foreign-row scan on the target (must be empty), subscriber log ERROR count. usage: h1_exact.sh <tenant>
cd "$(dirname "$0")" && source ./common.sh
s9_require_owned_container $SRC; s9_require_owned_container $DST
T=$1; WS=$(wsid $T); ./reset_tenant.sh $T; OUT=results/h1_exact_$T.txt; : > $OUT
log() { echo "$@" | tee -a $OUT; }
DB=t_h1x_$$; sql/setup_db.sh $DST $DB B >/dev/null || exit 3
S -d pool -q < sql/40_verify.sql 2>/dev/null; docker exec -i $DST psql -U postgres -d $DB -q < sql/40_verify.sql
S -d pool -qc "$(pubsql pool $WS pub_h1x)" >/dev/null
docker exec -i $DST psql -U postgres -d $DB -qc "INSERT INTO app.tenant_fence VALUES ('$WS','target',0)"
t0=$(date +%s)
docker exec -i $DST psql -U postgres -d $DB -qc "CREATE SUBSCRIPTION sub_h1x CONNECTION 'host=$SRC dbname=pool user=dq_repl' PUBLICATION pub_h1x WITH (copy_data=true, slot_name='dqs9_h1x', run_as_owner=true)" 2>&1 | grep -v NOTICE
for i in $(seq 1 300); do st=$(docker exec $DST psql -U postgres -d $DB -Atc "select string_agg(distinct srsubstate::text, ',') from pg_subscription_rel"); [ "$st" = r ] && break; sleep 1; done
log "tenant $T: sync states $st after $(( $(date +%s) - t0 )) s"
for t in $(S -d pool -Atc "select tbl from control.tenant_table_registry order by 1"); do
  a=$(S -d pool -Atc "select count(*) from $t where workspace_id='$WS'"); b=$(docker exec $DST psql -U postgres -d $DB -Atc "select count(*) from $t where workspace_id='$WS'"); log "$t rows src_filtered=$a target=$b $([ "$a" = "$b" ] && echo OK || echo MISMATCH)"
done
./verify.sh $SRC pool $WS /tmp/h1x_src.txt 4; ./verify.sh $DST $DB $WS /tmp/h1x_dst.txt 4
log "row-hash bucket lines: src $(wc -l < /tmp/h1x_src.txt) target $(wc -l < /tmp/h1x_dst.txt); differing lines: $(diff /tmp/h1x_src.txt /tmp/h1x_dst.txt | grep -c '^[<>]'); foreign-row lines on target: $(wc -l < /tmp/h1x_dst.txt.foreign | tr -d ' ')"
log "subscriber log ERROR lines since the subscription was created: $(docker logs --since $t0 $DST 2>&1 | grep -c ERROR)"
docker exec $DST psql -U postgres -d $DB -qc "ALTER SUBSCRIPTION sub_h1x DISABLE; ALTER SUBSCRIPTION sub_h1x SET (slot_name=NONE); DROP SUBSCRIPTION sub_h1x" >/dev/null 2>&1
S -d pool -qc "DROP PUBLICATION IF EXISTS pub_h1x" >/dev/null; S -qc "SELECT pg_drop_replication_slot('dqs9_h1x')" >/dev/null 2>&1
s9_drop_db $DST $DB
