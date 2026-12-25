# Claim C-cursor-ringseal

- Unit: move the lane C list cursors from their own HMAC seal to the shared `internal/platform/cursorkey` ring seal (carries the key id, so rotation works): `internal/cycles` (repo_list.go, repo_cursor*.go, fed today with `app.DeriveKey("cycles")`) and `internal/releases` (repo_cursor.go, `app.DeriveKey("releases")`). Uncounted follow-up, not a work-units row
- Lane: C
- Session: manish96170, Simon
- Date: 2026-12-25
- Branch: lane-C/C-cursor-ringseal
- Status: merged (https://github.com/manish96170/draqen-api/pull/281)
- Counted: no (uncounted)
- Decision: follow-up of F00-cursor-key (api #226); Michael's instruction
- Acceptance: cycles and releases list cursors sealed and opened through `*cursorkey.Ring` (key id in the cursor, previous keys verify only); no own HMAC code left in these packages; same binding (workspace and filter) kept; tests; no secret in logs. Other lane C list cursors (fields lists, field versions) already use the ring `Sealer`; no other own seal found on api main

- Note: cycles (listCycles) and releases (listVersions, listVersionIssues) cursors are now on the shared cursorkey ring (purposes cycles.list, releases.versions, releases.issues); binding kept plus purpose. Old HMAC cursors are invalid by design (ephemeral). fields, fieldcfg, customers and kb were already on the ring.
