# Handoff, Lane B: identity and issues core

Scope: F01 auth realms, sessions (40), F02 members, roles, access (52), F03 workspace, teams, blueprints (45.5), F04 issues core (50.5), F05 issue detail, collaboration (35.5).
Remaining: ~224 session-days (Dec 9 2026 snapshot). Migration hours 04 to 07.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Entries
### Dec 10 2026 sync 5: F02-48 merged by another session; contract hygiene (api #136)
`draqen-api` main `a7b93011`. Another session merged **F02-48** identity base migrations as api #142 and has **F00-U108** (api #140, `gate_types`) open (claims `F02-48` and `F00-U108` exist). Base migration units are done by that session. A duplicate F02-48 attempt (api #143) was closed.
- **Candidate gaps of the closed #143 (for follow-up, not verified against #142):** platform FKs added `NOT VALID` then `VALIDATE` to workspace and user keys on the billing, retention and glossary tables; testkit isolation seeds for the identity tables and the grant-matrix branches; `definerlint` accepting `CREATE CONSTRAINT TRIGGER`; seeds for the new workspace FKs in the existing platform dbtests.
- **Open questions:** who bumps the authz epoch (trigger or Go helper); `reassign_user`, `seat_units` and `instance_recovery_links`; DELETE grants on `roles`, `teams`, `workspace_members` and `oauth_apps`; `citext` and `pg_trgm` are not installed.
- **api #136 effect on F04:** `issue.clone` is now in the catalogs snapshot (closes that follow-up); the RichText limits 200000 and 16 are PROPOSED (OWNER); 7 first-atom-only operations stay allowlisted (the eighth is in another fragment).

### Dec 9 2026 sync 4: F04 contract follow-ups (api #130)
Source: PR body of api #130 plus review notes; items marked UNVERIFIED were not re-checked against `contract/issues.yaml`.
- **First atom only:** `x-permissions` holds only the first atom for 7 operations (the rest is in a comment); only `setIssueAssignees` lists both. Needs a conditional-permission extension or an any-of/all-of rule (OWNER). `undoChange` uses `issue.restore`; the undone action's atom is checked in the handler.
- **Create cost:** the block declares 5; F04 4.11 says 5 plus 1 per sub-issue row. Not expressible today.
- **Batch limit contradiction (confirmed in the docs):** F04 4.11 says "batch 2 per item (max 500)" while the F04 batch text, RULE-41 and U14 say an aggregate cap of **250** ids in chunks of 50. Resolve to one number (OWNER).
- **RichText limit** in the pasted schema needs confirming against F05 (UNVERIFIED).
- **Idempotency-Key** is declared on only 4 of 24 mutations in the paste; F04 requires it for batch and describes it for create. Confirm intent: which mutations need the header (UNVERIFIED count from the review).
- **`IssuePatch.comment`:** a quoting fix in the pasted YAML (reported by review; UNVERIFIED).
- **`issue.clone`** is missing from the permission snapshot (UNVERIFIED).
- **`GateFailed`** keeps the frozen shape; the F04 `gates[]` payload waits on owner decision M04.
- Not run: `redocly lint`, stub and mock-server compile check (no stub generator exists); paste check F28-U39 and drift check F28-U37 not built.

### Dec 9 2026 sync 2 (api merges after #127)
`draqen-api` main `bdc4ff61`. F04-U01 issues contract paste: #130 (`contract/issues.yaml`, 50 operations from F04 section 4.12, `designed` marker, paste log `contract/PASTE-LOG/issues.md`, test `TestIssuesFragment`). Open in the PR: multi-atom permissions; `redocly lint` and the stub and mock-server compile check were not run. The UI auth gate (F01-U20, ui #14) is logged in lane F.

### Dec 9 2026 sync (api merges in lane B scope)
`draqen-api` main `dc2972c9`. F05-U01 rich-text schema v1, normalise, text derive and etag: #70. F05-U02 Markdown and email-HTML serialisers: #103. No lane B entries from #124 to #127. Allow-list rows go in `<list>.allow.d/B.txt` since #127.

