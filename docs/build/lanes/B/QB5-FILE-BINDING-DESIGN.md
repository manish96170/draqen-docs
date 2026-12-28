# QB-5: file binding and scan rule, reconciliation

Design note, docs only, no behaviour change. Owner words NOT recorded; recommendation is not an approval.

Held item: QB-5 (`docs/build/lanes/B/DECISIONS.md:122-128`). Paths without prefix are docs; `api:` is draqen-api. Recommendations are Chanel's proposals; Michael turns them into owner questions.

## The conflict
- F05 RULE-2: code `richtext_bad_file` = file not in workspace, not `uploaded`, not clean or skipped, or caller cannot read it (`docs/features/F05-issue-detail-collaboration.md:1030`).
- F05 RULE-32a: scanning is off by default but cannot be off while the external-user feature is on; pending images are visible to the uploader and staff, blocked for external viewers; "the editor's own pasted images are not blocked by scan state (save does not fail with 422 while pending)" (`F05...md:1055`).
- So RULE-2 rejects a pending file on save, RULE-32a says save must not fail. They cannot both hold for the editor's own paste.
- RULE-33 already splits the questions: external download needs `scan_status IN ('clean','skipped')` else 423 or 403; file binding is "first reference requires unattached and `uploaded_by_id = actor`; later references require the caller can already read the file through another reference on a visible issue" (`F05...md:1057`).
- Scan states are `pending, clean, infected, error, skipped` (`docs/data-model/02-issues-core.md:703`).

## Code facts
- `internal/richtext` does not raise `richtext_bad_file`; it returns `FileIDs` for callers (`api: internal/richtext/errors.go:9`, `service_extract.go:14,19`).
- `rich_text_file_refs` does not exist yet; a role test asserts it is absent and U03 must update it (`api: tests/roles/issues_base_columns_dbtest_test.go:60,69`; `DECISIONS.md:124`). Table spec: `F05...md:150`, `data-model/02-issues-core.md:718`; RLS on it is a polymorphic target checked by service or trigger (`data-model/02-issues-core.md:1701`).

## Recommended rule (proposal A, matches `DECISIONS.md:126`)
Split the one check into two independent gates:
1. **Binding gate (at save, RULE-2):** file in the workspace, `status='uploaded'`, and either (first reference) unattached and uploaded by the actor, or (later) readable by the actor through an existing reference on a visible issue. Scan state is NOT checked here, so the editor's own pending image saves.
2. **Delivery gate (at read, RULE-33 and RULE-32a):** external viewers (external, guest) get the file only when `scan_status IN ('clean','skipped')`; `infected` and `error` are blocked for everyone except an audited staff path; pending is visible to uploader and staff.
Binding rejects `infected` with 422 `file_infected` and `error` with the same code (fail closed: an unscanned-by-failure file is treated as unsafe until a rescan sets another state), so only `pending`, `clean`, `skipped` bind. `file_infected` is a PROPOSED addition to the RULE-2 error list (`F05...md:1030`), which today has no such code; the doc edit below adds it.

## Doc changes
- F05 RULE-2: add `file_infected` (422) to the code list; replace "not clean/skipped" with "`infected` or not `uploaded`"; add the binding wording; point to RULE-33 for delivery.
- F05 RULE-32a: state "save does not check scan state; delivery does", and keep the fail-closed `files.scan.enabled` rule.
- F05 RULE-33 and the U06 row (`:1264`): no change except cross-reference.
- Data model 02 3.18a: add that a ref does not prove scan state.

## Why not the alternatives
- B: reject pending at save. Pasting an image fails until the scan finishes, which RULE-32a rejects and which breaks the editor.
- C: bind pending but never deliver to anyone until clean. Safest, but staff cannot see their own paste; conflicts with RULE-32a visibility.

## Risks and review conditions (from `DECISIONS.md:128`)
- Under restrictive RLS the actor may not see existing refs, so "no visible ref" is not proof a file is unattached. The first-reference check needs a definer or a lock on the file row, not a visible-row count.
- Race: two writers binding the same unattached file. Needs a row lock on the `files` row (or a unique constraint) in every writer: attachments, rich text, purge.
- Comment moves, deletion and visibility change must rebind the ref to the right entity and visibility (RULE-14, `F05...md:1042`) so a stale ref never authorises a download.
- Ids are UUIDv7 and not secrets (`F05...md:1057`), so every binding path needs IDOR tests.

## Tests needed
- Paste then save while `pending`: 200, ref created, external download 423.
- Save with `infected` or `error`: 422 `file_infected`; with another user's unattached file: 422 `richtext_bad_file`.
- Second reference by a caller who cannot read any existing ref: rejected; by one who can: accepted.
- Concurrent first reference from two actors: exactly one wins (real database).
- Ref visibility follows comment visibility change; ref survives comment move with correct entity.
- the external-user feature on and `files.scan.enabled` off: enabling fails closed.

## Unblocks
F05-U03 inert table slice (`F05...md:1261`), then U05/U06 and the richtext callers that raise `bad_file`.
