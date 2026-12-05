#!/bin/bash
# usage: verify.sh <container> <db> <ws> <outfile> [workers]  (tenant verify: bucketed row hashes + foreign-row scan)
C=$1; DB=$2; WS=$3; OUT=$4; W=${5:-4}
tmp=$(mktemp -d)
tables=$(docker exec $C psql -U postgres -d $DB -Atc "select tbl from control.tenant_table_registry order by 1")
echo "$tables" | xargs -P $W -I{} sh -c "docker exec $C psql -U postgres -d $DB -At -F'|' -c \"select * from verify.chunks('{}','$WS')\" > $tmp/{}.out"
cat $tmp/*.out | sort > $OUT
docker exec $C psql -U postgres -d $DB -At -F'|' -c "select 'foreign', tbl, n from verify.foreign_rows('$WS') where n>0" >> $OUT
rm -rf $tmp
