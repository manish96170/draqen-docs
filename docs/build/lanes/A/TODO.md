# TODO, Lane A: platform, infra, SDKs, billing

Scope: F00 platform kit (34.5 days), F25 billing, plans, instance admin (67), F27 infra, deploy, observability (74), F28 SDKs, CLI, MCP, explorer (52).
Remaining: ~228 session-days (Dec 9 2026 snapshot). Migration hours 00 to 03.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Open
- Add a scheduled owner job for partition coverage between deploys (open since #121), or fold it into F22 U-10.
- Run the I49 conformance suites against MinIO with object lock and wire `objects.provider s3compat` in `cmd/` and runtimecfg (F27-I50 OPEN items).
- Decide when to move to option 1 for generated files (ignore `internal/gen`, generate in CI and dev) if rebase pain shows up; option 3 (the diff check, #127) is in place.

