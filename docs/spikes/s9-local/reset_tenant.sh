#!/bin/bash
# usage: reset_tenant.sh name ... : resets the control rows (fence, placement, unrelayed outbox) of tenants created by this run
cd "$(dirname "$0")" && source ./common.sh
for t in "$@"; do s9_require_tenant $t; done
for t in "$@"; do W=$(wsid $t); S -d pool -qc "UPDATE app.tenant_fence SET state='active', epoch=1 WHERE workspace_id='$W'; UPDATE control.tenant_placements SET database_ref='src', tier='pooled', epoch=1 WHERE workspace_id='$W'; UPDATE outbox SET relayed_at=now() WHERE workspace_id='$W' AND relayed_at IS NULL"; done
