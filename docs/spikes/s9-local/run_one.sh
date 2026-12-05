#!/bin/bash
# usage: run_one.sh <label> <tenant> <issues> <extra s9h flags...>
cd "$(dirname "$0")" && source ./common.sh
LABEL=$1; T=$2; N=$3; shift 3
DB=t_${T}_$$
sql/setup_db.sh $DST $DB B >/dev/null || exit 3
./harness/s9h -srchost $SRC -dsthost $DST -srcport $SRCPORT -dstport $DSTPORT -tenant $T -n $N -dstdb $DB -subopts ", run_as_owner=true" -out results/$LABEL.json "$@" > results/$LABEL.stdout 2> results/$LABEL.stderr
# cleanup: only the objects of THIS run (names derive from the tenant workspace id), then the run's own target database
W=$(wsid $T); W8=$(echo ${W//-/} | cut -c1-8)
for s in sub_move_$W8; do D -d $DB -qc "ALTER SUBSCRIPTION $s DISABLE; ALTER SUBSCRIPTION $s SET (slot_name=NONE); DROP SUBSCRIPTION $s" >/dev/null 2>&1; done
S -d pool -qc "ALTER SUBSCRIPTION sub_rev_$W8 DISABLE; ALTER SUBSCRIPTION sub_rev_$W8 SET (slot_name=NONE); DROP SUBSCRIPTION sub_rev_$W8" >/dev/null 2>&1
S -d pool -qc "DROP PUBLICATION IF EXISTS pub_move_$W8" >/dev/null 2>&1
D -d $DB -qc "DROP PUBLICATION IF EXISTS pub_rev_$W8" >/dev/null 2>&1
S -qc "SELECT pg_drop_replication_slot('dqs9_move_$W8')" >/dev/null 2>&1
D -qc "SELECT pg_drop_replication_slot('dqs9_rev_$W8')" >/dev/null 2>&1
s9_drop_db $DST $DB
