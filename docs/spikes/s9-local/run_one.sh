#!/bin/bash
# usage: run_one.sh <label> <tenant> <issues> <extra s9h flags (load shape only)>
# One invocation = one move with a unique id. Ports and hosts come from the RECORDED containers, never from flags; every replication
# object name embeds the move id; objects created by this invocation are listed in its own record and only those are cleaned up.
# A lock directory per tenant refuses a concurrent move of the same tenant.
cd "$(dirname "$0")" && source ./common.sh
LABEL=$1; T=$2; N=$3; shift 3
for a in "$@"; do
  case "$a" in -srchost|--srchost|-dsthost|--dsthost|-srcport|--srcport|-dstport|--dstport|-ownfile|--ownfile|-moveid|--moveid|-moverecord|--moverecord|-dstdb|--dstdb|-tenant|--tenant|-n|--n|-srchost=*|-dsthost=*|-srcport=*|-dstport=*|-ownfile=*|-moveid=*|-moverecord=*|-dstdb=*|-tenant=*|-n=*|--srchost=*|--dsthost=*|--srcport=*|--dstport=*|--ownfile=*|--moveid=*|--moverecord=*|--dstdb=*|--tenant=*|--n=*)
    echo "refusing flag $a: connection and identity flags are derived from the recorded containers" >&2; exit 2;;
  esac
done
s9_require_tenant $T
mkdir -p .s9locks .s9moves
mkdir ".s9locks/$T" 2>/dev/null || { echo "another move of tenant $T is running (lock .s9locks/$T); refusing" >&2; exit 3; }
MOVEID=${S9_TEST_MOVEID:-$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')}   # 16 hex chars; S9_TEST_MOVEID exists only to test collisions
case "$MOVEID" in *[!0-9a-f]*|"") echo "bad move id" >&2; rmdir ".s9locks/$T"; exit 2;; esac
REC=".s9moves/$MOVEID.created"
# exclusive creation of the record (noclobber): a colliding id is refused, never truncated or shared
if ! ( set -C; : > "$REC" ) 2>/dev/null; then echo "move record $REC already exists (id collision); refusing" >&2; rmdir ".s9locks/$T"; exit 3; fi
DB=t_${T}_$MOVEID; DBMADE=
cleanup() { [ -n "$S9_KEEP_RECORD" ] && cp "$REC" "results/$LABEL.record" 2>/dev/null   # S9_KEEP_RECORD: test aid, archives the move record before cleanup
  s9_cleanup_record "$REC"; [ -n "$DBMADE" ] && s9_drop_db $DST $DB; rmdir ".s9locks/$T" 2>/dev/null; }
trap cleanup EXIT
sql/setup_db.sh $DST $DB B >/dev/null || exit 3
DBMADE=1
SP=$(s9_port $SRC); DP=$(s9_port $DST)
./harness/s9h "$@" -ownfile "$S9_CREATED" -moveid "$MOVEID" -moverecord "$REC" -srchost $SRC -dsthost $DST -srcport $SP -dstport $DP -tenant $T -n $N -dstdb $DB -subopts ", run_as_owner=true" -out results/$LABEL.json > results/$LABEL.stdout 2> results/$LABEL.stderr
RC=$?
exit $RC
