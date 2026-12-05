#!/bin/bash
# usage: run_one.sh <label> <tenant> <issues> <extra s9h flags...>
source "$(dirname "$0")/common.sh"
LABEL=$1; T=$2; N=$3; shift 3
DB=t_${T}_$$
sql/setup_db.sh dqs9-dst $DB B >/dev/null 2>&1
./h/s9h -tenant $T -n $N -dstdb $DB -subopts ", run_as_owner=true" -out results/$LABEL.json "$@" > results/$LABEL.stdout 2> results/$LABEL.stderr
# cleanup by exact names
D -d $DB -qc "ALTER SUBSCRIPTION IF EXISTS x DISABLE" >/dev/null 2>&1
for s in $(D -d $DB -Atc "select subname from pg_subscription"); do D -d $DB -qc "ALTER SUBSCRIPTION $s DISABLE; ALTER SUBSCRIPTION $s SET (slot_name=NONE); DROP SUBSCRIPTION $s" >/dev/null 2>&1; done
for s in $(S -d pool -Atc "select subname from pg_subscription"); do S -d pool -qc "ALTER SUBSCRIPTION $s DISABLE; ALTER SUBSCRIPTION $s SET (slot_name=NONE); DROP SUBSCRIPTION $s" >/dev/null 2>&1; done
for p in $(S -d pool -Atc "select pubname from pg_publication where pubname like 'pub_move_%'"); do S -d pool -qc "DROP PUBLICATION $p" >/dev/null; done
for p in $(D -d $DB -Atc "select pubname from pg_publication"); do D -d $DB -qc "DROP PUBLICATION $p" >/dev/null; done
for sl in $(S -Atc "select slot_name from pg_replication_slots where slot_name like 'dqs9_%' or slot_name like 'pg_%_sync_%'"); do S -qc "SELECT pg_drop_replication_slot('$sl')" >/dev/null 2>&1; done
for sl in $(D -Atc "select slot_name from pg_replication_slots where slot_name like 'dqs9_%'"); do D -qc "SELECT pg_drop_replication_slot('$sl')" >/dev/null 2>&1; done
D -qc "DROP DATABASE IF EXISTS $DB WITH (FORCE)" >/dev/null 2>&1
