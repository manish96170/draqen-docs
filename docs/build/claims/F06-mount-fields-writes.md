# Claim F06-mount-fields-writes
- Unit: F06:F06-mount-fields-writes (uncounted follow-up, not in work-units.csv: mount the designed fields write operations with real Idempotency-Key replay)
- Lane: C
- Session: manish96170, Simon
- Date: 2026-12-24
- Branch: lane-C/F06-mount-fields-writes
- Status: claimed

## Scope
After api PR #260 (bootstrap.IdempotencyModule and bootstrap.ConfigDomainModule), lane C implements both interfaces on the fields module and mounts createField, updateField, putFieldOptions (x-idempotent), archiveField, restoreField (F06-12) and putFieldConfigCells, publishFieldConfigDraft, discardFieldConfigDraft, restoreFieldConfigVersion (F06-13). Files: internal/fields, internal/fieldcfg, contract/fields.yaml, fields-defs.yaml, fields-matrix.yaml, minimal conformance test change. Parts of the publish domain that need dependencies outside lane C stay designed and are listed in the PR.
