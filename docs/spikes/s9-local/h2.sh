#!/bin/bash
# H2: replica identity variants. usage: h2.sh A|B|C|D
source "$(dirname "$0")/common.sh"; V=$1; v=$(echo $V | tr A-Z a-z); OUT=results/h2_$V.txt; : > $OUT
S -qc "DROP DATABASE IF EXISTS v$v WITH (FORCE)"; D -qc "DROP DATABASE IF EXISTS w$v WITH (FORCE)"
sql/setup_db.sh dqs9-src v$v $V >/dev/null 2>&1; sql/setup_db.sh dqs9-dst w$v $V >/dev/null 2>&1
S -d v$v -q < sql/20_gen.sql
S -d v$v -qc "SELECT gen.tenant('m01', 2000); SELECT gen.tenant('o01', 500)" >/dev/null
WS=$(S -d v$v -Atc "select gen.ws('m01')")
S -d v$v -q -c "$(pubsql v$v $WS pub_h2)" >> $OUT 2>&1
echo "== variant $V: UPDATE/DELETE on each table with publication row filter" >> $OUT
for t in $(S -d v$v -Atc "select tbl from control.tenant_table_registry order by 1"); do
  for op in UPDATE DELETE; do
    if [ $op = UPDATE ]; then sql="UPDATE $t SET workspace_id = workspace_id WHERE ctid = (SELECT ctid FROM $t WHERE workspace_id='$WS' LIMIT 1)"; else sql="DELETE FROM $t WHERE ctid = (SELECT ctid FROM $t WHERE workspace_id='$WS' LIMIT 1)"; fi
    r=$(S -d v$v -q -c "BEGIN; $sql; ROLLBACK;" 2>&1 | grep -E "ERROR|DETAIL|UPDATE|DELETE" | tr '\n' ' ')
    echo "$t | $op | $r" >> $OUT
  done
done
grep -c "ERROR" $OUT
