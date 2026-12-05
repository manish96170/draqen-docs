#!/bin/bash
# Ownership / isolation tests for run_one.sh (needs start_env.sh and tenants o01..o05, m02, m18). Output: results/ownership_tests.txt
cd "$(dirname "$0")" && source ./common.sh
OUT=results/ownership_tests.txt; : > $OUT; log() { echo "$@" | tee -a $OUT; }
cnt() { echo "pubs=$(docker exec $SRC psql -U postgres -d pool -Atc 'select count(*) from pg_publication') slots=$(docker exec $SRC psql -U postgres -Atc 'select count(*) from pg_replication_slots') subs=$(docker exec $DST psql -U postgres -Atc 'select count(*) from pg_subscription')"; }
W=$(wsid m18); W8=$(echo ${W//-/} | cut -c1-8)
log "T1 normal move (10k, 200 tx/s, cut-over): freeze/oracle in results/v5_h6.json"; ./reset_tenant.sh m02; S9_KEEP_RECORD=1 ./run_one.sh v5_h6 m02 10000 -rate 200 -bg 100 -bgn 5 -pre 8s -post 8s -probe 0; log "  move record before cleanup (results/v5_h6.record): $(tr '\n' ';' < results/v5_h6.record | sed 's/dqs9-[0-9a-f]*-//g')"; log "  after: $(cnt) locks=[$(ls .s9locks)] records=[$(ls .s9moves)]"
log "T2 trailing connection/identity flags are rejected"; for f in "-srcport 1" "-tenant=m02" "--dstport=2" "-ownfile /dev/null"; do ./run_one.sh x m18 10000 $f 2>&1 | tail -1 | tee -a $OUT; done
ORIG_COMMENT=$(docker exec $SRC psql -U postgres -Atc "select shobj_description(oid,'pg_database') from pg_database where datname='pool'")
PUBMADE=; SLOTMADE=; PUB=; SLOT=
cleanup() {   # runs on every exit path: restores the identity comment, drops only test objects whose creation succeeded here
  docker exec $SRC psql -U postgres -qc "COMMENT ON DATABASE pool IS '$ORIG_COMMENT'" >/dev/null 2>&1
  [ -n "$PUBMADE" ] && docker exec $SRC psql -U postgres -d pool -qc "DROP PUBLICATION IF EXISTS $PUB" >/dev/null 2>&1
  [ -n "$SLOTMADE" ] && docker exec $SRC psql -U postgres -qc "SELECT pg_drop_replication_slot('$SLOT') WHERE EXISTS (SELECT 1 FROM pg_replication_slots WHERE slot_name='$SLOT')" >/dev/null 2>&1
}
trap 'cleanup; type trap_t8 >/dev/null 2>&1 && trap_t8' EXIT
log "T3 connection identity: the source database comment is changed to a foreign value"; docker exec $SRC psql -U postgres -qc "COMMENT ON DATABASE pool IS 'foreign server'"; ./reset_tenant.sh m18
./run_one.sh idm m18 10000 -rate 50 -bg 0 -bgn 1 -pre 2s -post 2s -probe 0; log "  rc=$? $(head -c 200 results/idm.stderr)"; log "  after: $(cnt) locks=[$(ls .s9locks)] records=[$(ls .s9moves)]"
docker exec $SRC psql -U postgres -qc "COMMENT ON DATABASE pool IS '$ORIG_COMMENT'"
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
log "T6 name collision: a foreign publication and slot carry this invocation's exact names (random suffix, created and dropped by this test only if its own creation succeeded)"; ./reset_tenant.sh m18
SFX=$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n'); PUB=pub_move_${W8}_$SFX; SLOT=dqs9_move_${W8}_$SFX
if ! s9_has $SRC pool "select 1 from pg_publication where pubname='$PUB'"; then docker exec $SRC psql -U postgres -d pool -v ON_ERROR_STOP=1 -qc "CREATE PUBLICATION $PUB FOR TABLE teams" && PUBMADE=1; fi
if ! s9_has $SRC postgres "select 1 from pg_replication_slots where slot_name='$SLOT'"; then docker exec $SRC psql -U postgres -v ON_ERROR_STOP=1 -qc "SELECT pg_create_logical_replication_slot('$SLOT','pgoutput')" >/dev/null && SLOTMADE=1; fi
[ -n "$PUBMADE" ] && [ -n "$SLOTMADE" ] || { log "  test objects could not be created; test aborted"; exit 1; }
S9_TEST_MOVEID=$SFX ./run_one.sh coll m18 10000 -rate 50 -bg 0 -bgn 1 -pre 2s -post 2s -probe 0; log "  rc=$? $(head -c 160 results/coll.stderr)"
log "  foreign objects afterwards: pub=[$(docker exec $SRC psql -U postgres -d pool -Atc 'select pubname from pg_publication')] slot=[$(docker exec $SRC psql -U postgres -Atc 'select slot_name from pg_replication_slots')] records=[$(ls .s9moves)] locks=[$(ls .s9locks)] target dbs=[$(docker exec $DST psql -U postgres -Atc "select datname from pg_database where datname like 't_m18%'")]"
log "T7 move-record collision: a record with the chosen id already exists -> refused, not truncated"; ./reset_tenant.sh m18
mkdir -p .s9moves; ID=$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n'); SENTINEL=
if ( set -C; echo sentinel > .s9moves/$ID.created ) 2>/dev/null; then SENTINEL=1; else log "  sentinel record could not be created exclusively; T7 skipped"; fi
if [ -n "$SENTINEL" ]; then
  S9_TEST_MOVEID=$ID ./run_one.sh rec m18 10000 -rate 50 -bg 0 -bgn 1 -pre 2s -post 2s -probe 0; log "  rc=$? record still: $(cat .s9moves/$ID.created) locks=[$(ls .s9locks)]"
  rm -f .s9moves/$ID.created   # only because this test created it exclusively
fi
log "T8 dropped-marker: cleanup skips an object the harness already dropped (same-named replacement survives); positive control: without the marker it is dropped"
R1=$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n'); R2=$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n'); P1=pubt8_$R1; P2=pubt8_$R2; M1=; M2=; REC1=; REC2=
F1=.s9moves/t8_$R1.created; F2=.s9moves/t8_$R2.created
trap_t8() {   # removes only what this test created successfully
  [ -n "$M1" ] && docker exec $SRC psql -U postgres -d pool -qc "DROP PUBLICATION IF EXISTS $P1" >/dev/null 2>&1
  [ -n "$M2" ] && docker exec $SRC psql -U postgres -d pool -qc "DROP PUBLICATION IF EXISTS $P2" >/dev/null 2>&1
  [ -n "$REC1" ] && rm -f "$F1"; [ -n "$REC2" ] && rm -f "$F2"
}
if ! s9_has $SRC pool "select 1 from pg_publication where pubname='$P1'" && docker exec $SRC psql -U postgres -d pool -v ON_ERROR_STOP=1 -qc "CREATE PUBLICATION $P1 FOR TABLE teams"; then M1=1; fi
if ! s9_has $SRC pool "select 1 from pg_publication where pubname='$P2'" && docker exec $SRC psql -U postgres -d pool -v ON_ERROR_STOP=1 -qc "CREATE PUBLICATION $P2 FOR TABLE teams"; then M2=1; fi
if ( set -C; printf 'pub %s/pool/%s\ndropped pub %s/pool/%s\n' $SRC $P1 $SRC $P1 > "$F1" ) 2>/dev/null; then REC1=1; fi
if ( set -C; printf 'pub %s/pool/%s\n' $SRC $P2 > "$F2" ) 2>/dev/null; then REC2=1; fi
if [ -n "$M1" ] && [ -n "$M2" ] && [ -n "$REC1" ] && [ -n "$REC2" ]; then
  s9_cleanup_record "$F1"; s9_cleanup_record "$F2"
  log "  marked-dropped publication still exists: $(s9_has $SRC pool "select 1 from pg_publication where pubname='$P1'" && echo yes || echo no) (expected yes); unmarked one exists: $(s9_has $SRC pool "select 1 from pg_publication where pubname='$P2'" && echo yes || echo no) (expected no)"
else log "  T8 objects or records could not be created; T8 skipped"; fi
trap_t8
