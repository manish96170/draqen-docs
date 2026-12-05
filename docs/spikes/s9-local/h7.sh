#!/bin/bash
# H7 re-run: clean comparisons (chunks only; foreign-row scan on the target only) and 8 independent fault injections, each on its own freshly synced target
cd "$(dirname "$0")" && source ./common.sh; OUT=results/h7.txt; : > $OUT
log() { echo "$@" | tee -a $OUT; }
T=m02; WS=$(wsid $T); FW=$(wsid o01); ./reset_tenant.sh $T
S -d pool -q < sql/40_verify.sql
S -d pool -qc "$(pubsql pool $WS pub_h7)" >/dev/null
newdb() { # name
  sql/setup_db.sh $DST $1 B >/dev/null || exit 3
  docker exec -i $DST psql -U postgres -d $1 -q < sql/40_verify.sql
  docker exec -i $DST psql -U postgres -d $1 -qc "INSERT INTO app.tenant_fence VALUES ('$WS','target',0)"
  docker exec -i $DST psql -U postgres -d $1 -qc "CREATE SUBSCRIPTION sub_$1 CONNECTION 'host=$SRC dbname=pool user=dq_repl' PUBLICATION pub_h7 WITH (copy_data=true, slot_name='dqs9_h7_$1', run_as_owner=true)" 2>&1 | grep -v NOTICE
  for i in $(seq 1 120); do st=$(docker exec $DST psql -U postgres -d $1 -Atc "select string_agg(distinct srsubstate::text, ',') from pg_subscription_rel"); [ "$st" = r ] && break; sleep 1; done
  sleep 2
}
dropdb_() { docker exec $DST psql -U postgres -d $1 -qc "ALTER SUBSCRIPTION sub_$1 DISABLE; ALTER SUBSCRIPTION sub_$1 SET (slot_name=NONE); DROP SUBSCRIPTION sub_$1" >/dev/null 2>&1; S -qc "SELECT pg_drop_replication_slot('dqs9_h7_$1')" >/dev/null 2>&1; s9_drop_db $DST $1; }
cmp_() { # db -> prints "<chunk diff lines> <foreign lines on target>"
  ./verify.sh $SRC pool $WS /tmp/h7_src.txt 4; ./verify.sh $DST $1 $WS /tmp/h7_dst.txt 4
  echo "$(diff /tmp/h7_src.txt /tmp/h7_dst.txt | grep -c '^[<>]') $(wc -l < /tmp/h7_dst.txt.foreign | tr -d ' ')"
}
newdb t_h7c
log "sync state: $st; verify rows per side (tenant buckets): $(wc -l < /tmp/h7_src.txt 2>/dev/null)"
log "== source foreign-row lines are expected (pooled source holds other tenants): the earlier run compared them against the target and produced the constant 15 lines"
./verify.sh $SRC pool $WS /tmp/h7_src.txt 4; log "source foreign-row lines: $(wc -l < /tmp/h7_src.txt.foreign | tr -d ' ') tables (expected, other tenants)"
log "== clean runs (chunk diff lines, foreign lines on target)"
for i in $(seq 1 10); do t0=$(date +%s.%N); r=$(cmp_ t_h7c); t1=$(date +%s.%N); log "clean run $i: chunk-diff/foreign-on-target = $r, time $(echo "$t1 - $t0" | bc) s (both sides)"; done
log "== reproduction of the first-run artefact: source (pooled, with foreign-row lines) compared as one file against the silo target"
./verify.sh $SRC pool $WS /tmp/h7_src.txt 4; ./verify.sh $DST t_h7c $WS /tmp/h7_dst.txt 4
(cat /tmp/h7_src.txt; sed 's/^/foreign|/' /tmp/h7_src.txt.foreign) | sort > /tmp/h7_old_src.txt
(cat /tmp/h7_dst.txt; sed 's/^/foreign|/' /tmp/h7_dst.txt.foreign) | sort > /tmp/h7_old_dst.txt
diff /tmp/h7_old_src.txt /tmp/h7_old_dst.txt > results/h7_artefact_diff.txt
log "old-style comparison: $(grep -c '^[<>]' results/h7_artefact_diff.txt) differing lines, of which $(grep -c '^[<>] foreign|' results/h7_artefact_diff.txt) are foreign-row lines and $(grep -vc '^[<>] foreign|\|^[0-9]' results/h7_artefact_diff.txt) other lines (diff saved in results/h7_artefact_diff.txt)"
dropdb_ t_h7c
log "== faults, each on a freshly synced and verified-clean target"
fault() { # n desc sql
  newdb t_h7f; base=$(cmp_ t_h7f)
  docker exec $DST psql -U postgres -d t_h7f -qc "ALTER SUBSCRIPTION sub_t_h7f DISABLE" >/dev/null
  docker exec -i $DST psql -U postgres -d t_h7f -q -v ON_ERROR_STOP=1 -c "$3" >/dev/null 2>&1; rc=$?
  after=$(cmp_ t_h7f); detail=$(diff /tmp/h7_src.txt /tmp/h7_dst.txt | grep '^>' | cut -d'|' -f1 | sort -u | tr '\n' ' ')
  log "fault $1 ($2): sql rc=$rc; baseline before fault (chunk-diff foreign)= $base; after fault= $after; tables with differing buckets: $detail; foreign: $(tr '\n' ' ' < /tmp/h7_dst.txt.foreign)"
  dropdb_ t_h7f
}
fault 1 "update one row (issues.title)" "UPDATE issues SET title='tampered' WHERE id=md5('${T}i7')::uuid"
fault 2 "delete one row (comments)" "DELETE FROM comments WHERE id=md5('${T}c9-1')::uuid"
fault 3 "insert foreign-workspace row (labels)" "INSERT INTO labels VALUES (gen_random_uuid(), '$FW', 'foreign')"
fault 4 "swap two values (teams.name)" "UPDATE teams t SET name = s.name FROM (SELECT id, CASE WHEN name='team1' THEN 'team2' ELSE 'team1' END AS name FROM teams WHERE workspace_id='$WS' AND name IN ('team1','team2')) s WHERE t.id=s.id"
fault 5 "change a version (issues.version)" "UPDATE issues SET version=version+1 WHERE id=md5('${T}i11')::uuid"
fault 6 "empty a child table (outbox rows of the tenant)" "DELETE FROM outbox WHERE workspace_id='$WS'"
fault 7 "null a column (comments.txn_marker)" "UPDATE comments SET txn_marker=NULL WHERE id=md5('${T}c20-2')::uuid"
fault 8 "duplicate an event row (issue_events)" "INSERT INTO issue_events SELECT gen_random_uuid(), workspace_id, issue_id, kind, created_at, txn_marker FROM issue_events WHERE id=md5('${T}e30-3')::uuid"
S -qc "DROP PUBLICATION IF EXISTS pub_h7" 2>/dev/null; S -d pool -qc "DROP PUBLICATION IF EXISTS pub_h7"
