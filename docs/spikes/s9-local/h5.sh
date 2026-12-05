#!/bin/bash
# H5: role / privilege matrix for initial copy + apply. Local throwaway password generated per run, never stored.
cd "$(dirname "$0")" && source ./common.sh
s9_require_owned_container $SRC; s9_require_owned_container $DST   # this script changes cluster-level roles and pg_hba
PW=$(openssl rand -hex 8); OUT=results/h5_run.txt; : > $OUT
sql/setup_db.sh $SRC h5s B >/dev/null || exit 3
S -d h5s -q < sql/20_gen.sql; S -d h5s -qc "SELECT gen.tenant('m01', 300); SELECT gen.tenant('o01', 300)" >/dev/null
WS=$(S -d h5s -Atc "select gen.ws('m01')")
S -d h5s -qc "$(pubsql h5s $WS pub_h5)" >/dev/null
S -qc "ALTER ROLE dq_repl PASSWORD '$PW'"
docker exec $SRC sh -c 'grep -q "dq_repl all scram" $PGDATA/pg_hba.conf || sed -i "1i host all dq_repl all scram-sha-256" $PGDATA/pg_hba.conf'
S -qc "SELECT pg_reload_conf()" >/dev/null
S -qc "ALTER ROLE dq_subowner PASSWORD null" >/dev/null
D -qc "GRANT pg_create_subscription TO dq_subowner; ALTER ROLE dq_subowner PASSWORD null" >/dev/null
D -qc "GRANT draqen_migrate TO dq_subowner" >/dev/null
run_case() { # name pubrole_bypass(on/off) pub_select(yes/no) owner(super|sub) run_as_owner(false|true|na) [grant_dml(yes/no)]
  local name=$1 byp=$2 sel=$3 owner=$4 rao=$5
  S -qc "ALTER ROLE dq_repl $([ $byp = on ] && echo BYPASSRLS || echo NOBYPASSRLS)" >/dev/null
  S -d h5s -qc "REVOKE SELECT ON ALL TABLES IN SCHEMA public FROM dq_repl; $([ $sel = yes ] && echo 'GRANT SELECT ON ALL TABLES IN SCHEMA public TO dq_repl;')" >/dev/null
  S -d h5s -qc "GRANT USAGE ON SCHEMA public TO dq_repl" >/dev/null
  D -d h5d -qc "ALTER SUBSCRIPTION sub_h5 DISABLE; ALTER SUBSCRIPTION sub_h5 SET (slot_name=NONE); DROP SUBSCRIPTION sub_h5" >/dev/null 2>&1
  S -qc "SELECT pg_drop_replication_slot('dqs9_h5')" >/dev/null 2>&1
  s9_owned db "$DST/h5d" && s9_drop_db $DST h5d; sql/setup_db.sh $DST h5d B >/dev/null || exit 3
  D -d h5d -qc "INSERT INTO app.tenant_fence VALUES ('$WS','target',0)" >/dev/null
  local opts="copy_data=true, create_slot=true, slot_name='dqs9_h5'"
  [ $rao != na ] && opts="$opts, run_as_owner=$rao"
  local user=postgres; [ $owner = sub ] && user=dq_subowner
  [ $owner = sub ] && D -d h5d -qc "GRANT CREATE ON DATABASE h5d TO dq_subowner" >/dev/null 2>&1
  [ $owner = sub ] && docker exec $DST psql -U postgres -d h5d -qc "GRANT CREATE ON DATABASE h5d TO dq_subowner" >/dev/null
  local err; err=$(docker exec -i $DST psql -U $user -d h5d -qc "CREATE SUBSCRIPTION sub_h5 CONNECTION 'host=$SRC dbname=h5s user=dq_repl password=$PW' PUBLICATION pub_h5 WITH ($opts)" 2>&1 | grep -E 'ERROR|DETAIL|HINT' | head -3 | tr '\n' ' ')
  local st="n/a" ci cm
  if [ -z "$err" ]; then
    for i in $(seq 1 25); do sleep 1; st=$(D -d h5d -Atc "select string_agg(distinct srsubstate::text, ',') from pg_subscription_rel"); [ "$st" = r ] && break; done
    sleep 1
    ci=$(D -d h5d -Atc "select count(*) from issues"); cm=$(D -d h5d -Atc "select count(*) from comments")
    # apply test: update + insert + delete on source (as superuser)
    S -d h5s -qc "UPDATE issues SET version=version+1 WHERE workspace_id='$WS' AND id=md5('m01i5')::uuid; INSERT INTO labels VALUES (gen_random_uuid(),'$WS','new'); DELETE FROM issue_labels WHERE workspace_id='$WS' AND issue_id=md5('m01i4')::uuid" >/dev/null 2>&1
    sleep 2
    local v; v=$(D -d h5d -Atc "select version from issues where id=md5('m01i5')::uuid"); local lb; lb=$(D -d h5d -Atc "select count(*) from labels")
    local logs; logs=$(docker logs $DST 2>&1 | grep -E "ERROR|WARNING" | grep -i -E "h5|sub_h5|logical replication|permission|row-level|owner" | tail -2 | cut -c1-230 | tr '\n' ' ')
    echo "$name | srsubstate=$st | copied issues=$ci comments=$cm (src 300/900) | apply: version(i5)=$v (expect 2) labels=$lb (expect 21) | log: $logs" | tee -a $OUT
    D -d h5d -qc "ALTER SUBSCRIPTION sub_h5 DISABLE; ALTER SUBSCRIPTION sub_h5 SET (slot_name=NONE); DROP SUBSCRIPTION sub_h5" >/dev/null 2>&1
    docker exec $DST psql -U postgres -d h5d -qc "ALTER SUBSCRIPTION sub_h5 DISABLE" >/dev/null 2>&1
  else
    echo "$name | CREATE SUBSCRIPTION failed: $err" | tee -a $OUT
  fi
  S -qc "SELECT pg_drop_replication_slot('dqs9_h5')" >/dev/null 2>&1
  S -d h5s -qc "UPDATE issues SET version=1 WHERE workspace_id='$WS'; DELETE FROM labels WHERE name='new'; INSERT INTO issue_labels SELECT '$WS', md5('m01i4')::uuid, md5('m01l4')::uuid, 0 ON CONFLICT DO NOTHING" >/dev/null 2>&1
}
if [ "$1" = all ]; then   # cases 1 to 5 of the report (all fail or copy nothing because the apply role has no BYPASSRLS)
run_case "1 pub NOBYPASSRLS+SELECT, owner superuser" off yes super na
run_case "2 pub BYPASSRLS, no SELECT, owner superuser" on no super na
run_case "3 pub BYPASSRLS+SELECT, owner superuser" on yes super na
run_case "4 pub BYPASSRLS+SELECT, owner pg_create_subscription+member of table owner, run_as_owner=false" on yes sub false
run_case "5 same as 4, run_as_owner=true" on yes sub true
fi
S -qc "ALTER ROLE dq_subowner BYPASSRLS" >/dev/null; S -qc "ALTER ROLE dq_subowner BYPASSRLS" >/dev/null
D -qc "ALTER ROLE dq_subowner NOBYPASSRLS; ALTER ROLE draqen_migrate NOBYPASSRLS" >/dev/null
run_case "6 pub NOBYPASSRLS+SELECT, owner superuser, run_as_owner=true" off yes super true
run_case "7 pub BYPASSRLS, no SELECT, owner superuser, run_as_owner=true" on no super true
run_case "8 pub BYPASSRLS+SELECT, owner superuser, run_as_owner=true" on yes super true
D -qc "ALTER ROLE dq_subowner BYPASSRLS"
D -qc "GRANT pg_write_all_data, pg_read_all_data TO dq_subowner"
run_case "9 pub BYPASSRLS+SELECT, owner dq_subowner(BYPASSRLS, pg_write_all_data), run_as_owner=true" on yes sub true
D -qc "REVOKE pg_write_all_data, pg_read_all_data FROM dq_subowner; ALTER ROLE dq_subowner NOBYPASSRLS; ALTER ROLE draqen_migrate BYPASSRLS"
run_case "10 pub BYPASSRLS+SELECT, owner dq_subowner(no BYPASSRLS), table owner draqen_migrate has BYPASSRLS, run_as_owner=false" on yes sub false
D -qc "ALTER ROLE draqen_migrate NOBYPASSRLS"
docker exec $SRC sh -c 'sed -i "/dq_repl all scram/d" $PGDATA/pg_hba.conf'; S -qc "SELECT pg_reload_conf()" >/dev/null
s9_drop_db $SRC h5s; s9_drop_db $DST h5d
