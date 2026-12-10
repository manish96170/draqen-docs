# TODO, Lane A: platform, infra, SDKs, billing

Scope: F00 platform kit (34.5 days), F25 billing, plans, instance admin (67), F27 infra, deploy, observability (74), F28 SDKs, CLI, MCP, explorer (52).
Remaining: ~228 session-days (Dec 9 2026 snapshot). Migration hours 00 to 03.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Open
- **Sync 6 (api #133, #134, #140):** (a) attach the three `partition_default_guard` triggers to the `rule_runs`, `rule_run_actions` and `integration_event_receipts` DEFAULT partitions in a definer window before any writer exists; (b) add the four deferred FKs of U108 (`integrations.team_id`, `user_integration_accounts.user_id`, `rules.owner_id`, `rules.run_as_role_id`) NOT VALID then VALIDATE; (c) identity's `SnapshotLoader` must set `ActorSnapshot.IsOwner` and bump epochs when it changes; (d) the grant of `citext` and `pg_trgm` could move to platform (F02-48 OPEN 4); (e) rows of F00-U89, U90, U92 and U93 still carry the PROPOSAL label (OWNER).
- **Sync 5 (api #136 to #139):** write the `data-model/01` 3.0.3 row for `ops.raise_partition_default_used`; define the EventBridge schedule for `tick-partitions` in F27 (`deploy/cdk` is a placeholder); decide the null `oldest_created_at` in the partition event payload; run the roles script before the `draqen_rollup` audit migration on existing databases; queue conformance missing for scheduler, mailout, mailin and KMS and Vault keybox; OWNER: past `RetainUntil` (refuse, clamp or accept); OWNER: confirm retention changes (`notification.created` 90d to 60d, `webhook_delivery.succeeded` 30d to 90d) and RichText limits 200000 and 16.
- **F27-I02 follow-ups (api #129):** decide `DB_AUTH=iam` (currently fails closed with `iam-unsupported`); row item 2 (`ALTER DATABASE ... SET draqen.migration_roles`, printed `GRANT draqen_definer`) and row item 5 (`AssertRoleGraph` in the bootstrap) stay manual or deferred; confirm the bootstrap order and verify on Neon and RDS.
- **F27-I49 missing parts:** conformance suites for the queue, scheduler, mailout and mailin ports; KMS and Vault keybox cases (UNVERIFIED list from reviews).
- **F27-I50 follow-ups (api #125):** run MinIO with object lock; verify the quirk table on real R2, GCS and OCI (I65); create or drop `multipart.go` and `lock.go` per the row; deduplicate the two test stand-in copies when a third user appears.

- ~~Small `platform` migration creating the role `draqen_rollup`~~ DONE in api #139 (the role is created by `deploy/sql/draqen_roles.sql`, the migration only audits it; deviation from decision G, see lane A HANDOFF sync 5). F10-92 still grants to it and does not create it.
- **F00-U108 before F03-37** (decision D): U108 creates `gate_types`; F03-37 adds the `workflow_gates.gate_type` FK itself.
- **`fk-module-order` gap:** FKs inside `DO` blocks are not checked. Full R1 (`modules.yaml`) waits for the owner.
- Add a scheduled owner job for partition coverage between deploys (open since #121), or fold it into F22 U-10.
- Run the I49 conformance suites against MinIO with object lock and wire `objects.provider s3compat` in `cmd/` and runtimecfg (F27-I50 OPEN items).
- Decide when to move to option 1 for generated files (ignore `internal/gen`, generate in CI and dev) if rebase pain shows up; option 3 (the diff check, #127) is in place.

