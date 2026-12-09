# Claims

One file per claimed unit: `docs/build/claims/<unit-id>.md` (for example `F04-U12.md`), created by a tiny docs PR that changes only that file. Format and rules: `docs/build/PARALLEL-LANES.md` section 4.

Fields: unit id, lane, session or owner, date, branch (`lane-X/<unit-id>-<slug>`), status (`claimed`, `in-review`, `merged`, `released`).

Before claiming, list this directory and check open PRs for the same unit id. The sync session sets stale claims to `released`.
