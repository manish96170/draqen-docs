#!/bin/bash
# usage: setup_db.sh <container> <dbname> <variant>
C=$1; DB=$(echo $2 | tr A-Z a-z); V=${3:-A}; D="$(cd "$(dirname "$0")" && pwd)"
docker exec $C psql -U postgres -qAt -c "SELECT 1 FROM pg_database WHERE datname='$DB'" | grep -q 1 || docker exec $C psql -U postgres -q -c "CREATE DATABASE $DB OWNER draqen_migrate"
for f in 10_schema 11_variant; do docker exec -i $C psql -U draqen_migrate -d $DB -q -v ON_ERROR_STOP=1 -v variant=$V < $D/$f.sql || exit 1; done
docker exec -i $C psql -U draqen_migrate -d $DB -q -v ON_ERROR_STOP=1 < $D/12_rls_grants.sql
