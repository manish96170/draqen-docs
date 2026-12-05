# Shared helpers. Source from a script whose working directory is this folder.
#
# Safety model (shared Docker daemon): every container, network and database used here is created by
# start_env.sh (or h1_versions.sh) under a unique run id (dqs9-<runid>-...), recorded in .s9created right
# after it was created successfully, and only recorded names are ever removed or dropped. Creation fails
# BEFORE touching anything when a name already exists. Names must start with dqs9-.
S9_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
S9_ENVFILE=${S9_ENVFILE:-$S9_DIR/.s9env}
S9_CREATED=${S9_CREATED:-$S9_DIR/.s9created}
if [ -z "$SRC$DST" ] && [ -f "$S9_ENVFILE" ]; then . "$S9_ENVFILE"; fi
if [ -z "$SRC" ] || [ -z "$DST" ]; then echo "no environment: run ./start_env.sh first" >&2; exit 2; fi
s9_guard() { case "$1" in dqs9-?*) ;; *) echo "refusing name '$1' (must start with dqs9-)" >&2; exit 2;; esac; }
s9_guard "$SRC"; s9_guard "$DST"
s9_record() { echo "$1 $2" >> "$S9_CREATED"; }
s9_owned() { grep -qxF "$1 $2" "$S9_CREATED" 2>/dev/null; }
s9_unrecord() { [ -f "$S9_CREATED" ] || return 0; grep -vxF "$1 $2" "$S9_CREATED" > "$S9_CREATED.tmp"; mv "$S9_CREATED.tmp" "$S9_CREATED"; }
s9_require_owned_container() { s9_owned container "$1" || { echo "container $1 was not created by this run; refusing" >&2; exit 2; }; }
s9_name_free() { # kind name
  case "$1" in
    container) [ -z "$(docker ps -a -q -f "name=^$2\$")" ];;
    network) [ -z "$(docker network ls -q -f "name=^$2\$")" ];;
  esac
}
s9_create_network() { s9_guard "$1"; s9_name_free network "$1" || { echo "network $1 already exists; refusing" >&2; exit 3; }
  docker network create "$1" >/dev/null && s9_record network "$1"; }
s9_rm_network() { s9_owned network "$1" || { echo "network $1 not created by this run; not removing" >&2; return 1; }
  docker network rm "$1" >/dev/null 2>&1; s9_unrecord network "$1"; }
s9_free_port() { python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])'; }
s9_run_container() { # name network host-port image [postgres args...]
  local name=$1 net=$2 port=$3 image=$4; shift 4
  s9_guard "$name"; s9_name_free container "$name" || { echo "container $name already exists; refusing" >&2; exit 3; }
  docker run -d --name "$name" --network "$net" --cpus 2 --memory 3g -p 127.0.0.1:$port:5432 -e POSTGRES_HOST_AUTH_METHOD=trust "$image" "$@" >/dev/null || exit 3
  s9_record container "$name"
}
s9_rm_container() { s9_owned container "$1" || { echo "container $1 not created by this run; not removing" >&2; return 1; }
  docker rm -f -v "$1" >/dev/null 2>&1; s9_unrecord container "$1"
  [ -f "$S9_CREATED" ] && { grep -v "^db $1/" "$S9_CREATED" > "$S9_CREATED.tmp"; mv "$S9_CREATED.tmp" "$S9_CREATED"; }; return 0; }
s9_db_exists() { docker exec "$1" psql -U postgres -Atc "SELECT 1 FROM pg_database WHERE datname='$2'" | grep -q 1; }
s9_create_db() { # container db : refuses if the database exists; records it as created by this run
  s9_guard "$1"; s9_require_owned_container "$1"
  if s9_db_exists "$1" "$2"; then echo "database $2 already exists in $1; refusing" >&2; exit 3; fi
  docker exec "$1" psql -U postgres -q -v ON_ERROR_STOP=1 -c "CREATE DATABASE $2 OWNER draqen_migrate" || exit 3
  s9_record db "$1/$2"
}
s9_drop_db() { # container db : only databases created by this run
  s9_owned db "$1/$2" || { echo "database $2 in $1 was not created by this run; not dropping" >&2; return 1; }
  docker exec "$1" psql -U postgres -qc "DROP DATABASE IF EXISTS $2 WITH (FORCE)" >/dev/null 2>&1; s9_unrecord db "$1/$2"; }

S() { docker exec -i $SRC psql -U postgres -v ON_ERROR_STOP=1 "$@"; }
D() { docker exec -i $DST psql -U postgres -v ON_ERROR_STOP=1 "$@"; }
# pubsql <db> <workspace-uuid> <pubname>
pubsql() { # prints CREATE PUBLICATION for all registry tables
  local db=$1 ws=$2 pub=$3
  local list; list=$(S -d $db -Atc "select string_agg(format('%I WHERE (workspace_id = ''$ws'')', tbl), ', ' order by tbl) from control.tenant_table_registry")
  echo "CREATE PUBLICATION $pub FOR TABLE $list WITH (publish='insert, update, delete', publish_via_partition_root=true);"
}
wsid() { S -d pool -Atc "select gen.ws('$1')"; }
