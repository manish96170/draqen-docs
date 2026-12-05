#!/bin/bash
# usage: run_one.sh <label> <tenant> <issues> <extra s9h flags...>
cd "$(dirname "$0")" && source ./common.sh
LABEL=$1; T=$2; N=$3; shift 3
s9_require_tenant $T
DB=t_${T}_$$
sql/setup_db.sh $DST $DB B >/dev/null || exit 3
./harness/s9h -ownfile "$S9_CREATED" -srchost $SRC -dsthost $DST -srcport $SRCPORT -dstport $DSTPORT -tenant $T -n $N -dstdb $DB -subopts ", run_as_owner=true" -out results/$LABEL.json "$@" > results/$LABEL.stdout 2> results/$LABEL.stderr
# cleanup: only objects recorded as created by THIS run (the harness records what it creates), then the run's own target database
W=$(wsid $T); W8=$(echo ${W//-/} | cut -c1-8)
s9_drop_sub $DST $DB sub_move_$W8 $SRC dqs9_move_$W8
s9_drop_sub $SRC pool sub_rev_$W8 $DST dqs9_rev_$W8
s9_drop_pub $SRC pool pub_move_$W8
s9_drop_pub $DST $DB pub_rev_$W8
s9_drop_slot $SRC dqs9_move_$W8 2>/dev/null; s9_drop_slot $DST dqs9_rev_$W8 2>/dev/null
s9_drop_db $DST $DB
