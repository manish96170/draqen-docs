#!/bin/bash
# usage: setup_db.sh <container> <dbname> <variant A|B|C|D>
# Creates a NEW database (refuses if it exists or if the container was not created by this run) and applies the schema.
cd "$(dirname "$0")/.." && source ./common.sh
case "$1" in dqs9-?*) ;; *) echo "refusing container '$1' (must start with dqs9-)" >&2; exit 2;; esac
s9_require_owned_container "$1"
C=$1; DB=$(echo $2 | tr A-Z a-z); V=${3:-A}; D="$S9_DIR/sql"
s9_create_db "$C" "$DB"
for f in 10_schema 11_variant; do docker exec -i $C psql -U draqen_migrate -d $DB -q -v ON_ERROR_STOP=1 -v variant=$V < $D/$f.sql || exit 1; done
docker exec -i $C psql -U draqen_migrate -d $DB -q -v ON_ERROR_STOP=1 < $D/12_rls_grants.sql
