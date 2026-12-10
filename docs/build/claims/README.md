# Claims

One file per claimed unit: `docs/build/claims/<unit-id>.md` (for example `F04-U12.md`), created by a tiny docs PR that changes only that file. Format and rules: `docs/build/PARALLEL-LANES.md` section 4.

Fields: unit id, lane, session or owner, date, branch (`lane-X/<unit-id>-<slug>`), status (`claimed`, `in-review`, `merged`, `released`).

Before claiming, list this directory and check open PRs for the same unit id. The sync session sets stale claims to `released`.

## Isolation protocol (two or more sessions working at once)
Before starting any unit run these four checks. Start only if all four are empty:
1. Remote branches containing the unit id in `draqen-api` and `draqen-ui` (`git ls-remote --heads origin '*<unit id>*'`).
2. Pull requests of any state: `gh pr list --state all --search '<unit id>'` in each repo.
3. `docs/build/claims/<unit-id>.md` on docs `main`.
4. `git log origin/main --grep '<unit id>'` and a search for the row text, in case the unit was built under another name.

Then claim first: a tiny docs PR that adds only `docs/build/claims/<unit-id>.md` (unit, lane, session, date, branch, status). Start building after it merges.

Rules:
- Never touch a branch or PR you did not open.
- One owner session per migration module.
- Platform migrations (`db/migrations/platform`) only by session A, hour band 00 to 03.
- Docs syncs (root `HANDOFF.md`, `TODO.md`, `ROADMAP.md`, generated tables, `DECISIONS-ANSWERED.md`) only by session A; other sessions add claim files and per-lane entries only.
- Capacity: at most 2 heavy database agents in total across all sessions.
