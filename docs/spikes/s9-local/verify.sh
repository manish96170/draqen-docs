#!/bin/bash
# usage: verify.sh <container> <db> <ws> <outfile> [workers]
# <outfile>: bucketed whole-row hashes of the tenant's rows (compare source vs target)
# <outfile>.foreign: rows of OTHER workspaces per table (must be empty on a silo target; non-empty is expected on the pooled source)
case "$1" in dqs9-*) ;; *) echo "refusing container $1" >&2; exit 2;; esac
C=$1; DB=$2; WS=$3; OUT=$4; W=${5:-4}
# never overwrite an existing file: the caller passes fresh paths
( set -C; : > "$OUT" ) 2>/dev/null || { echo "refusing to overwrite existing $OUT" >&2; exit 3; }
( set -C; : > "$OUT.foreign" ) 2>/dev/null || { echo "refusing to overwrite existing $OUT.foreign" >&2; rm -f "$OUT"; exit 3; }
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
tables=$(docker exec $C psql -U postgres -d $DB -Atc "select tbl from control.tenant_table_registry order by 1")
echo "$tables" | xargs -P $W -I{} sh -c "docker exec $C psql -U postgres -d $DB -At -F'|' -c \"select * from verify.chunks('{}','$WS')\" > $tmp/{}.out"
cat $tmp/*.out | sort > $OUT
docker exec $C psql -U postgres -d $DB -At -F'|' -c "select tbl, n from verify.foreign_rows('$WS') where n>0" | sort > $OUT.foreign
