# Claim F06-mount-publish-fields
- Unit: F06:F06-mount-publish-fields (uncounted follow-up, not in work-units.csv: mount publishFieldConfigDraft (F06-13) with Idempotency-Key replay)
- Lane: C
- Session: manish96170, Simon
- Date: 2026-12-25
- Branch: lane-C/F06-mount-publish-fields
- Status: merged (https://github.com/manish96170/draqen-api/pull/273)

## Scope
After api PR #269 (reviewed lockorder baseline rows for the field config publish mount, QC-8), lane C moves publishFieldConfigDraft from the designed fragment to the mounted fields fragment with IdemStoreBody replay (replay Authorize field.config.publish, already built in api #265). Files: contract/fields.yaml, internal/fields/http, internal/fields module (DefsModule and MatrixModule IdempotencyModule route), minimal conformance test change.
