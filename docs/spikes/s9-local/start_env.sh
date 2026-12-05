#!/bin/bash
# Creates a run-owned environment: network dqs9-<id>-net, containers dqs9-<id>-src / dqs9-<id>-dst (random free ports), roles,
# database "pool" (schema variant B, generator functions). Refuses to start if .s9env exists or any name already exists.
cd "$(dirname "$0")"
[ -f .s9env ] && { echo ".s9env exists: run ./stop_env.sh first" >&2; exit 3; }
source ./common.sh --no-env
RUN=$(openssl rand -hex 3); SRC=dqs9-$RUN-src; DST=dqs9-$RUN-dst; NET=dqs9-$RUN-net
s9_name_free container "$SRC" && s9_name_free container "$DST" && s9_name_free network "$NET" || { echo "a name already exists; nothing was created" >&2; exit 3; }
SRCPORT=$(s9_free_port); DSTPORT=$(s9_free_port)
read -ra FLAGS < pgflags.txt
s9_create_network "$NET"
s9_run_container "$SRC" "$NET" "$SRCPORT" postgres:16 "${FLAGS[@]}"
s9_run_container "$DST" "$NET" "$DSTPORT" postgres:16 "${FLAGS[@]}"
printf 'S9_RUN=%s\nSRC=%s\nDST=%s\nNET=%s\nSRCPORT=%s\nDSTPORT=%s\n' "$RUN" "$SRC" "$DST" "$NET" "$SRCPORT" "$DSTPORT" > .s9env
s9_bind "$SRC" "$DST"
for i in $(seq 1 30); do docker exec "$SRC" pg_isready -U postgres >/dev/null 2>&1 && docker exec "$DST" pg_isready -U postgres >/dev/null 2>&1 && break; sleep 1; done
sleep 3
for c in $SRC $DST; do docker exec -i $c psql -U postgres -q -v ON_ERROR_STOP=1 < sql/00_roles.sql || exit 1; done
sql/setup_db.sh "$SRC" pool B || exit 1
docker exec -i $SRC psql -U postgres -d pool -q -v ON_ERROR_STOP=1 < sql/20_gen.sql
docker exec $SRC psql -U postgres -qc "ALTER ROLE dq_repl BYPASSRLS"
docker exec $SRC psql -U postgres -d pool -qc "GRANT SELECT ON ALL TABLES IN SCHEMA public TO dq_repl; GRANT USAGE ON SCHEMA public TO dq_repl"
echo "environment $RUN: $SRC (port $SRCPORT), $DST (port $DSTPORT), $NET"
