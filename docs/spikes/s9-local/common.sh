# Shared helpers. Usage: `cd <this folder> && source ./common.sh` (or `source ./common.sh --no-env` in start_env.sh, stop_env.sh, h1_versions.sh).
#
# Ownership model (shared Docker daemon). A resource is only mutated when THIS run created it AND recorded it in .s9created:
#   - containers/networks: created by start_env.sh / h1_versions.sh (names dqs9-<runid>-*), recorded right after creation;
#   - databases, publications, subscriptions, replication slots, tenants: created through the helpers below (or by the harness,
#     which gets -ownfile), which first REFUSE (exit before mutating anything) if the name already exists, and record the
#     object after it was created;
#   - removal, drop and tenant reset are only done for recorded objects.
# SRC/DST are NOT taken from the environment: they are read from .s9env (written by start_env.sh) and must be recorded containers.
S9_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
S9_ENVFILE="$S9_DIR/.s9env"
S9_CREATED="$S9_DIR/.s9created"
unset SRC DST SRCPORT DSTPORT NET S9_RUN
s9_guard() { case "$1" in dqs9-?*) ;; *) echo "refusing name '$1' (must start with dqs9-)" >&2; exit 2;; esac; }
s9_record() { echo "$1 $2" >> "$S9_CREATED"; }
s9_owned() { grep -qxF "$1 $2" "$S9_CREATED" 2>/dev/null; }
s9_unrecord() { [ -f "$S9_CREATED" ] || return 0; grep -vxF "$1 $2" "$S9_CREATED" > "$S9_CREATED.tmp"; mv "$S9_CREATED.tmp" "$S9_CREATED"; }
s9_require_owned_container() { s9_guard "$1"; s9_owned container "$1" || { echo "container $1 was not created by this run (not in .s9created); refusing" >&2; exit 2; }; }
s9_bind() { s9_require_owned_container "$1"; s9_require_owned_container "$2"; SRC=$1; DST=$2; }
if [ "$1" != "--no-env" ]; then
  [ -f "$S9_ENVFILE" ] || { echo "no environment: run ./start_env.sh first" >&2; exit 2; }
  while IFS='=' read -r k v; do case "$k" in S9_RUN|SRC|DST|NET|SRCPORT|DSTPORT) printf -v "$k" '%s' "$v";; esac; done < "$S9_ENVFILE"
  s9_bind "$SRC" "$DST"
fi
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
  [ -f "$S9_CREATED" ] && { grep -vE "^(db|pub|sub|slot|tenant) $1/" "$S9_CREATED" > "$S9_CREATED.tmp"; mv "$S9_CREATED.tmp" "$S9_CREATED"; }; return 0; }
s9_has() { # container db sql : true when the query returns a row (object exists)
  docker exec "$1" psql -U postgres -d "$2" -Atc "$3" 2>/dev/null | grep -q 1; }

# ---- databases ----
s9_create_db() { # container db : refuses if the database exists; records it
  s9_require_owned_container "$1"
  s9_has "$1" postgres "SELECT 1 FROM pg_database WHERE datname='$2'" && { echo "database $2 already exists in $1; refusing" >&2; exit 3; }
  docker exec "$1" psql -U postgres -q -v ON_ERROR_STOP=1 -c "CREATE DATABASE $2 OWNER draqen_migrate" || exit 3
  s9_record db "$1/$2"
  docker exec "$1" psql -U postgres -q -c "COMMENT ON DATABASE $2 IS 's9:$1:$2'"   # connection-identity marker checked by the harness
}
s9_drop_db() { s9_owned db "$1/$2" || { echo "database $2 in $1 was not created by this run; not dropping" >&2; return 1; }
  docker exec "$1" psql -U postgres -qc "DROP DATABASE IF EXISTS $2 WITH (FORCE)" >/dev/null 2>&1; s9_unrecord db "$1/$2"
  [ -f "$S9_CREATED" ] && { grep -vE "^(pub|sub) $1/$2/" "$S9_CREATED" > "$S9_CREATED.tmp"; mv "$S9_CREATED.tmp" "$S9_CREATED"; }; return 0; }

# ---- publications ----
s9_create_pub() { # container db pubname create-sql
  s9_owned db "$1/$2" || { echo "database $2 in $1 not created by this run; refusing" >&2; exit 2; }
  s9_has "$1" "$2" "select 1 from pg_publication where pubname='$3'" && { echo "publication $3 already exists in $1/$2; refusing" >&2; exit 3; }
  docker exec -i "$1" psql -U postgres -d "$2" -v ON_ERROR_STOP=1 -qc "$4" >/dev/null || exit 3
  s9_record pub "$1/$2/$3"
}
s9_drop_pub() { s9_owned pub "$1/$2/$3" || { echo "publication $3 not created by this run; not dropping" >&2; return 1; }
  docker exec "$1" psql -U postgres -d "$2" -qc "DROP PUBLICATION IF EXISTS $3" >/dev/null 2>&1; s9_unrecord pub "$1/$2/$3"; }

# ---- subscriptions and slots ----
s9_sub_preflight() { # dst-container db subname src-container slotname : abort before mutating anything if a name exists
  s9_owned db "$1/$2" || { echo "database $2 in $1 not created by this run; refusing" >&2; exit 2; }
  s9_require_owned_container "$4"
  s9_has "$1" "$2" "select 1 from pg_subscription where subname='$3'" && { echo "subscription $3 already exists; refusing" >&2; exit 3; }
  [ -n "$5" ] && s9_has "$4" postgres "select 1 from pg_replication_slots where slot_name='$5'" && { echo "replication slot $5 already exists; refusing" >&2; exit 3; }
  return 0
}
s9_sub_create() { # dst-container db subname src-container slotname create-sql [user] : prints the error text on failure; records ONLY when the CREATE statement itself succeeded
  local out rc
  out=$(docker exec -i "$1" psql -U "${7:-postgres}" -d "$2" -v ON_ERROR_STOP=1 -qc "$6" 2>&1); rc=$?
  if [ $rc -ne 0 ]; then echo "$out" | grep -E 'ERROR|DETAIL|HINT' | head -3 | tr '\n' ' '; [ -n "$out" ] || echo "CREATE SUBSCRIPTION failed (exit $rc)"; return 0; fi
  s9_record sub "$1/$2/$3"
  [ -n "$5" ] && s9_record slot "$4/$5"
  return 0
}
s9_drop_slot() { s9_owned slot "$1/$2" || { echo "slot $2 not created by this run; not dropping" >&2; return 1; }
  docker exec "$1" psql -U postgres -qc "SELECT pg_drop_replication_slot('$2') WHERE EXISTS (SELECT 1 FROM pg_replication_slots WHERE slot_name='$2')" >/dev/null 2>&1; s9_unrecord slot "$1/$2"; }
s9_drop_sub() { # sub-container db subname slot-container slotname : only recorded objects
  if s9_owned sub "$1/$2/$3"; then
    docker exec "$1" psql -U postgres -d "$2" -qc "ALTER SUBSCRIPTION $3 DISABLE" >/dev/null 2>&1
    docker exec "$1" psql -U postgres -d "$2" -qc "ALTER SUBSCRIPTION $3 SET (slot_name=NONE)" >/dev/null 2>&1
    docker exec "$1" psql -U postgres -d "$2" -qc "DROP SUBSCRIPTION IF EXISTS $3" >/dev/null 2>&1
    s9_unrecord sub "$1/$2/$3"
  fi
  [ -n "$5" ] && s9_owned slot "$4/$5" && s9_drop_slot "$4" "$5"
  return 0
}

# ---- per-invocation record (run_one.sh): "<kind> <container>/<db>/<name>" or "slot <container>/<name>", written by the harness ----
s9_port() { docker port "$1" 5432/tcp | head -1 | sed 's/.*://'; }   # host port of a RECORDED container
s9_cleanup_record() { # file : drops exactly the objects listed in this invocation's record (subscriptions, publications, slots), then removes the file
  local f=$1 kind rest c r db n
  [ -s "$f" ] || { rm -f "$f"; return 0; }
  local dropped; dropped=$(grep '^dropped ' "$f" | cut -d' ' -f2-)   # objects the harness already dropped itself (a same-named replacement must not be touched)
  for want in sub pub slot; do
    while read -r kind rest; do
      [ "$kind" = "$want" ] || continue
      if [ -n "$dropped" ] && grep -qxF "$kind $rest" <<<"$dropped"; then continue; fi
      c=${rest%%/*}; s9_owned container "$c" || { echo "record names unrecorded container $c; skipped" >&2; continue; }
      r=${rest#*/}
      case $kind in
        sub) db=${r%%/*}; n=${r#*/}
          docker exec "$c" psql -U postgres -d "$db" -qc "ALTER SUBSCRIPTION $n DISABLE" >/dev/null 2>&1
          docker exec "$c" psql -U postgres -d "$db" -qc "ALTER SUBSCRIPTION $n SET (slot_name=NONE)" >/dev/null 2>&1
          docker exec "$c" psql -U postgres -d "$db" -qc "DROP SUBSCRIPTION IF EXISTS $n" >/dev/null 2>&1;;
        pub) db=${r%%/*}; n=${r#*/}
          docker exec "$c" psql -U postgres -d "$db" -qc "DROP PUBLICATION IF EXISTS $n" >/dev/null 2>&1;;
        slot) n=$r
          docker exec "$c" psql -U postgres -qc "SELECT pg_drop_replication_slot('$n') WHERE EXISTS (SELECT 1 FROM pg_replication_slots WHERE slot_name='$n')" >/dev/null 2>&1;;
      esac
    done < "$f"
  done
  rm -f "$f"
}

# ---- tenants (rows in the run's pool database) ----
s9_gen_tenant() { # name issues : refuses if the tenant exists; records it
  s9_owned db "$SRC/pool" || { echo "pool database not created by this run" >&2; exit 2; }
  s9_has "$SRC" pool "select 1 from workspaces where id=gen.ws('$1')" && { echo "tenant $1 already exists; refusing" >&2; exit 3; }
  docker exec "$SRC" psql -U postgres -d pool -qc "SELECT gen.tenant('$1', $2)" >/dev/null || exit 3
  s9_record tenant "$SRC/pool/$1"
}
s9_require_tenant() { s9_owned tenant "$SRC/pool/$1" || { echo "tenant $1 was not created by this run (gen_tenants.sh); refusing" >&2; exit 2; }; }

S() { docker exec -i $SRC psql -U postgres -v ON_ERROR_STOP=1 "$@"; }
D() { docker exec -i $DST psql -U postgres -v ON_ERROR_STOP=1 "$@"; }
pubsql() { # db workspace-uuid pubname -> CREATE PUBLICATION statement for all registry tables with the row filter
  local db=$1 ws=$2 pub=$3
  local list; list=$(S -d $db -Atc "select string_agg(format('%I WHERE (workspace_id = ''$ws'')', tbl), ', ' order by tbl) from control.tenant_table_registry")
  echo "CREATE PUBLICATION $pub FOR TABLE $list WITH (publish='insert, update, delete', publish_via_partition_root=true);"
}
wsid() { S -d pool -Atc "select gen.ws('$1')"; }
