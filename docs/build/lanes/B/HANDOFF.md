# Handoff, Lane B: identity and issues core

Scope: F01 auth realms, sessions (40), F02 members, roles, access (52), F03 workspace, teams, blueprints (45.5), F04 issues core (50.5), F05 issue detail, collaboration (35.5).
Remaining: ~224 session-days (Dec 9 2026 snapshot). Migration hours 04 to 07.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Entries
### Dec 9 2026 sync 2 (api merges after #127)
`draqen-api` main `bdc4ff61`. F04-U01 issues contract paste: #130 (`contract/issues.yaml`, 50 operations from F04 section 4.12, `designed` marker, paste log `contract/PASTE-LOG/issues.md`, test `TestIssuesFragment`). Open in the PR: multi-atom permissions; `redocly lint` and the stub and mock-server compile check were not run. The UI auth gate (F01-U20, ui #14) is logged in lane F.

### Dec 9 2026 sync (api merges in lane B scope)
`draqen-api` main `dc2972c9`. F05-U01 rich-text schema v1, normalise, text derive and etag: #70. F05-U02 Markdown and email-HTML serialisers: #103. No lane B entries from #124 to #127. Allow-list rows go in `<list>.allow.d/B.txt` since #127.

