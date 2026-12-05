S() { docker exec -i ${SRC:-dqs9-src} psql -U postgres -v ON_ERROR_STOP=1 "$@"; }
D() { docker exec -i ${DST:-dqs9-dst} psql -U postgres -v ON_ERROR_STOP=1 "$@"; }
# pubsql <db> <workspace-uuid> <pubname> [publish_via_partition_root]
pubsql() { # prints CREATE PUBLICATION for all registry tables
  local db=$1 ws=$2 pub=$3
  local list; list=$(S -d $db -Atc "select string_agg(format('%I WHERE (workspace_id = ''$ws'')', tbl), ', ' order by tbl) from control.tenant_table_registry")
  echo "CREATE PUBLICATION $pub FOR TABLE $list WITH (publish='insert, update, delete', publish_via_partition_root=true);"
}
wsid() { S -d pool -Atc "select gen.ws('$1')"; }
