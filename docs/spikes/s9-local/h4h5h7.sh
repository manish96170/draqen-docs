#!/bin/bash
# NOTE: the H7 part of this script (cumulative faults, source-vs-target foreign lines) is SUPERSEDED by h7.sh; H4 and H5 parts are still valid.
# H4 sequences/catalog, H5 post-move role behaviour, H7 verification + fault injection (quiet system, no load)
source "$(dirname "$0")/common.sh"; OUT=results/h4h5h7.txt; : > $OUT
log() { echo "$@" | tee -a $OUT; }
FW=$(wsid o01); T=m02; WS=$(wsid $T); ./reset_tenant.sh $T
DB=t_v7; D -qc "DROP DATABASE IF EXISTS $DB WITH (FORCE)" 2>/dev/null; sql/setup_db.sh dqs9-dst $DB B >/dev/null 2>&1
D -d pool -qc "select 1" >/dev/null 2>&1
D -qc "select pg_sleep(0)" >/dev/null
docker exec -i dqs9-dst psql -U postgres -d $DB -q -c "INSERT INTO app.tenant_fence VALUES ('$WS','target',0)"
docker exec -i dqs9-src psql -U postgres -d pool -q -c "$(pubsql pool $WS pub_v7)" >/dev/null
docker exec -i dqs9-dst psql -U postgres -d $DB -q -c "CREATE SUBSCRIPTION sub_v7 CONNECTION 'host=dqs9-src dbname=pool user=dq_repl' PUBLICATION pub_v7 WITH (copy_data=true, slot_name='dqs9_v7', run_as_owner=true)" 2>&1 | grep -v NOTICE
for i in $(seq 1 120); do st=$(docker exec dqs9-dst psql -U postgres -d $DB -Atc "select string_agg(distinct srsubstate::text, ',') from pg_subscription_rel"); [ "$st" = r ] && break; sleep 1; done
log "sync state: $st"
for c in dqs9-src:pool dqs9-dst:$DB; do docker exec -i ${c%%:*} psql -U postgres -d ${c##*:} -q < sql/40_verify.sql; done
log "== H7 clean runs (10), full-tenant verify of 10k issues, 4 workers"
for i in $(seq 1 10); do
  t0=$(date +%s.%N); ./verify.sh dqs9-src pool $WS /tmp/s9_src.txt 4; ./verify.sh dqs9-dst $DB $WS /tmp/s9_dst.txt 4; t1=$(date +%s.%N)
  diffn=$(diff /tmp/s9_src.txt /tmp/s9_dst.txt | grep -c '^[<>]'); log "clean run $i: mismatching lines=$diffn time=$(echo "$t1 - $t0" | bc) s (both sides)"
done
log "rows in verify output: $(wc -l < /tmp/s9_src.txt)"
log "== H7 fault injection (subscription disabled; target-side faults)"
docker exec dqs9-dst psql -U postgres -d $DB -qc "ALTER SUBSCRIPTION sub_v7 DISABLE" >/dev/null
./verify.sh dqs9-dst $DB $WS /tmp/s9_prev.txt 4
F() { docker exec -i dqs9-dst psql -U postgres -d $DB -q -v ON_ERROR_STOP=1 -c "$2" >/dev/null 2>&1; ./verify.sh dqs9-dst $DB $WS /tmp/s9_cur.txt 4; n=$(diff /tmp/s9_src.txt /tmp/s9_cur.txt | grep -c '^[<>]'); ch=$(diff /tmp/s9_prev.txt /tmp/s9_cur.txt | grep -c '^[<>]'); log "fault $1: output changed vs previous=$([ $ch -gt 0 ] && echo YES || echo NO) (lines differing from source: $n)"; cp /tmp/s9_cur.txt /tmp/s9_prev.txt; }
F "1 update one row (issues.title)" "UPDATE issues SET title='tampered' WHERE id=md5('${T}i7')::uuid"
F "2 delete one row (comments)" "DELETE FROM comments WHERE id=md5('${T}c9-1')::uuid"
F "3 insert foreign-workspace row (labels)" "INSERT INTO labels VALUES (gen_random_uuid(), '$FW', 'foreign')" 
F "4 swap two values (teams.name)" "UPDATE teams t SET name = s.name FROM (SELECT id, CASE WHEN name='team1' THEN 'team2' ELSE 'team1' END AS name FROM teams WHERE workspace_id='$WS' AND name IN ('team1','team2')) s WHERE t.id=s.id"
F "5 change a version (issues.version)" "UPDATE issues SET version=version+1 WHERE id=md5('${T}i11')::uuid"
F "6 truncate a child table (outbox rows of the tenant)" "DELETE FROM outbox WHERE workspace_id='$WS'"
F "7 null a column (comments.txn_marker)" "UPDATE comments SET txn_marker=NULL WHERE id=md5('${T}c20-2')::uuid"
F "8 duplicate an event row (issue_events)" "INSERT INTO issue_events SELECT gen_random_uuid(), workspace_id, issue_id, kind, created_at, txn_marker FROM issue_events WHERE id=md5('${T}e30-3')::uuid"
