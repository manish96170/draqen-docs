# TODO, Lane B: identity and issues core

Scope: F01 auth realms, sessions (40), F02 members, roles, access (52), F03 workspace, teams, blueprints (45.5), F04 issues core (50.5), F05 issue detail, collaboration (35.5).
Remaining: ~224 session-days (Dec 9 2026 snapshot). Migration hours 04 to 07.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Open
- F04 contract (api #130): fix the 7 first-atom-only `x-permissions`; express create cost 5 + 1 per sub-issue; settle batch 250 versus 500; confirm the RichText limit; confirm which mutations carry `Idempotency-Key`; fix `IssuePatch.comment` quoting; add `issue.clone` to the snapshot; run redocly lint.

