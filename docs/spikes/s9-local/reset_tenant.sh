#!/bin/bash
source "$(dirname "$0")/common.sh"
for t in "$@"; do W=$(wsid $t); S -d pool -qc "UPDATE app.tenant_fence SET state='active', epoch=1 WHERE workspace_id='$W'; UPDATE control.tenant_placements SET database_ref='src', tier='pooled', epoch=1 WHERE workspace_id='$W'; UPDATE outbox SET relayed_at=now() WHERE workspace_id='$W' AND relayed_at IS NULL"; done
