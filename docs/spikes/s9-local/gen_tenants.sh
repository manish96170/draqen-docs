#!/bin/bash
# usage: gen_tenants.sh name:issues ...   e.g. gen_tenants.sh o01:2000 m02:10000 b01:100000
# Creates synthetic tenants in the run's pool database; refuses an existing tenant; records every tenant it created.
cd "$(dirname "$0")" && source ./common.sh
for a in "$@"; do s9_gen_tenant "${a%%:*}" "${a##*:}" || exit 3; done
S -d pool -qc "ANALYZE"
