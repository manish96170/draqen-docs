#!/bin/bash
# Ownership / isolation tests for run_one.sh (needs start_env.sh and tenants o01..o05, m02, m18). Output: results/ownership_tests.txt
cd "$(dirname "$0")" && source ./common.sh
OUT=results/ownership_tests.txt; : > $OUT; log() { echo "$@" | tee -a $OUT; }
cnt() { echo "pubs=$(docker exec $SRC psql -U postgres -d pool -Atc 'select count(*) from pg_publication') slots=$(docker exec $SRC psql -U postgres -Atc 'select count(*) from pg_replication_slots') subs=$(docker exec $DST psql -U postgres -Atc 'select count(*) from pg_subscription')"; }
W=$(wsid m18); W8=$(echo ${W//-/} | cut -c1-8)
log "T1 normal move (10k, 200 tx/s, cut-over): freeze/oracle in results/v5_h6.json"; ./reset_tenant.sh m02; ./run_one.sh v5_h6 m02 10000 -rate 200 -bg 100 -bgn 5 -pre 8s -post 8s -probe 0; log "  after: $(cnt) locks=[$(ls .s9locks)] records=[$(ls .s9moves)]"
log "T2 trailing connection/identity flags are rejected"; for f in "-srcport 1" "-tenant=m02" "--dstport=2" "-ownfile /dev/null"; do ./run_one.sh x m18 10000 $f 2>&1 | tail -1 | tee -a $OUT; done
log "T3 connection identity: the source database comment is changed to a foreign value"; docker exec $SRC psql -U postgres -qc "COMMENT ON DATABASE pool IS 'foreign server'"; ./reset_tenant.sh m18
./run_one.sh idm m18 10000 -rate 50 -bg 0 -bgn 1 -pre 2s -post 2s -probe 0; log "  rc=$? $(head -c 200 results/idm.stderr)"; log "  after: $(cnt) locks=[$(ls .s9locks)] records=[$(ls .s9moves)]"
docker exec $SRC psql -U postgres -qc "COMMENT ON DATABASE pool IS 's9:$SRC:pool'"
log "T4 concurrent move of the same tenant is refused by the lock; the first move is not disturbed"; ./reset_tenant.sh m18
./run_one.sh A m18 10000 -rate 50 -bg 0 -bgn 1 -pre 20s -cut=false -probe 0 >/dev/null 2>&1 & sleep 12
log "  while A runs: $(cnt) locks=[$(ls .s9locks)]"; ./run_one.sh B m18 10000 -rate 50 -bg 0 -bgn 1 -pre 3s -cut=false -probe 0 2>&1 | tee -a $OUT; log "  B rc=${PIPESTATUS[0]}; A's objects still there: $(cnt)"; wait; log "  after A: $(cnt) locks=[$(ls .s9locks)] records=[$(ls .s9moves)]"
log "T5 isolation without the lock (lock removed by hand): B finishes and cleans up while A is active; A's objects must survive"; ./reset_tenant.sh m18
./run_one.sh A2 m18 10000 -rate 50 -bg 0 -bgn 1 -pre 25s -cut=false -probe 0 >/dev/null 2>&1 & sleep 12; rmdir .s9locks/m18
./run_one.sh B2 m18 10000 -rate 50 -bg 0 -bgn 1 -pre 3s -cut=false -probe 0; log "  B2 rc=$?; after B2 finished: $(cnt) (A2's own set: pub $(docker exec $SRC psql -U postgres -d pool -Atc 'select pubname from pg_publication'), slot $(docker exec $SRC psql -U postgres -Atc 'select slot_name from pg_replication_slots'))"; wait
log "  after A2: $(cnt)"; python3 -c "
import json
for n in ['A2','B2']:
    d=json.load(open('results/%s.json'%n)); print('  ',n,{k:d[k] for k in ['lost','markers_with_wrong_row_counts','acked_tx'] if k in d})" | tee -a $OUT
log "T6 name collision: foreign publication and slot carry this invocation's exact names (S9_TEST_MOVEID)"; ./reset_tenant.sh m18
docker exec $SRC psql -U postgres -d pool -qc "CREATE PUBLICATION pub_move_${W8}_aaaaaa FOR TABLE teams"; docker exec $SRC psql -U postgres -qc "SELECT pg_create_logical_replication_slot('dqs9_move_${W8}_aaaaaa','pgoutput')" >/dev/null
S9_TEST_MOVEID=aaaaaa ./run_one.sh coll m18 10000 -rate 50 -bg 0 -bgn 1 -pre 2s -post 2s -probe 0; log "  rc=$? $(head -c 160 results/coll.stderr)"
log "  foreign objects afterwards: pub=[$(docker exec $SRC psql -U postgres -d pool -Atc 'select pubname from pg_publication')] slot=[$(docker exec $SRC psql -U postgres -Atc 'select slot_name from pg_replication_slots')] records=[$(ls .s9moves)] locks=[$(ls .s9locks)] target dbs=[$(docker exec $DST psql -U postgres -Atc "select datname from pg_database where datname like 't_m18%'")]"
docker exec $SRC psql -U postgres -d pool -qc "DROP PUBLICATION pub_move_${W8}_aaaaaa"; docker exec $SRC psql -U postgres -qc "SELECT pg_drop_replication_slot('dqs9_move_${W8}_aaaaaa')" >/dev/null
