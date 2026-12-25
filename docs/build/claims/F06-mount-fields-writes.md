# Claim F06-mount-fields-writes
- Unit: F06:F06-mount-fields-writes (uncounted follow-up, not in work-units.csv: mount the designed fields write operations with real Idempotency-Key replay)
- Lane: C
- Session: manish96170, Simon
- Date: 2026-12-24
- Branch: lane-C/F06-mount-fields-writes
- Status: claimed

## Scope
After api PR #260 (bootstrap.IdempotencyModule and bootstrap.ConfigDomainModule), lane C implements both interfaces on the fields module and mounts createField, updateField, putFieldOptions (x-idempotent), archiveField, restoreField (F06-12) and putFieldConfigCells, publishFieldConfigDraft, discardFieldConfigDraft, restoreFieldConfigVersion (F06-13). Files: internal/fields, internal/fieldcfg, contract/fields.yaml, fields-defs.yaml, fields-matrix.yaml, minimal conformance test change. Parts of the publish domain that need dependencies outside lane C stay designed and are listed in the PR.

## Note (Dec 24, after api #265)
api #265 merged (PARTIAL). DefsModule and MatrixModule implement lane A's bootstrap.IdempotencyModule and ConfigDomainModule (api #260).
- Mounted with IdemStoreBody replay: createField, updateField, putFieldOptions (now x-idempotent with the Idempotency-Key parameter), archiveField, restoreField, putFieldConfigCells, restoreFieldConfigVersion.
- Mounted without replay: discardFieldConfigDraft (DELETE, not x-idempotent; a second discard returns the documented 404).
- The `fields` config domain is returned by MatrixModule.
- STILL DESIGNED: publishFieldConfigDraft. Mounting it makes lockorderlint report 3 "call chain deeper than the tool follows" findings in obs; it needs an unanalysed.allow row or a lint change in lane A's tools/lint. Handler, service and replay Authorize field.config.publish are ready. Asked Michael as QC-8.
- NOT BUILT (follow-up unit): workflow writes (workflow config domain, workflow.transition_mode registry wiring, SLA applier F06-16 at boot, archiveWorkflow/restoreWorkflow replay, patch/validate/publish/discard draft, restoreWorkflowVersion).
- Test fix api #266: fields gate/mem fakes mutex (main had been red at 4a5867f1 on TestLimitRace, green at 94c536db).
- Status stays `claimed` because work remains.

## Note (Dec 25 2026, after api #273)
publishFieldConfigDraft is now mounted with Idempotency-Key replay by api #273 (QC-8 resolved). Remaining: workflow writes only (see NOT BUILT above). Status stays `claimed`.
