# TODO, Lane A: platform, infra, SDKs, billing

Scope: F00 platform kit (34.5 days), F25 billing, plans, instance admin (67), F27 infra, deploy, observability (74), F28 SDKs, CLI, MCP, explorer (52).
Remaining: ~228 session-days (Dec 9 2026 snapshot). Migration hours 00 to 03.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Open
- **F27-I02 follow-ups (api #129):** decide `DB_AUTH=iam` (currently fails closed with `iam-unsupported`); row item 2 (`ALTER DATABASE ... SET draqen.migration_roles`, printed `GRANT draqen_definer`) and row item 5 (`AssertRoleGraph` in the bootstrap) stay manual or deferred; confirm the bootstrap order and verify on Neon and RDS.
- **F27-I49 missing parts:** conformance suites for the queue, scheduler, mailout and mailin ports; KMS and Vault keybox cases (UNVERIFIED list from reviews).
- **F27-I50 follow-ups (api #125):** run MinIO with object lock; verify the quirk table on real R2, GCS and OCI (I65); create or drop `multipart.go` and `lock.go` per the row; deduplicate the two test stand-in copies when a third user appears.

- **Small `platform` migration creating the role `draqen_rollup`** (decision G of the base migrations note; F10-92 grants to it but does not create it). Not a counted unit.
- **F00-U108 before F03-37** (decision D): U108 creates `gate_types`; F03-37 adds the `workflow_gates.gate_type` FK itself.
- **`fk-module-order` gap:** FKs inside `DO` blocks are not checked. Full R1 (`modules.yaml`) waits for the owner.
- Add a scheduled owner job for partition coverage between deploys (open since #121), or fold it into F22 U-10.
- Run the I49 conformance suites against MinIO with object lock and wire `objects.provider s3compat` in `cmd/` and runtimecfg (F27-I50 OPEN items).
- Decide when to move to option 1 for generated files (ignore `internal/gen`, generate in CI and dev) if rebase pain shows up; option 3 (the diff check, #127) is in place.

