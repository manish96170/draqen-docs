# Claims

One file per claimed unit: `docs/build/claims/<unit-id>.md` (for example `F04-U12.md`), created by a tiny docs PR that changes only that file. Format and rules: `docs/build/PARALLEL-LANES.md` section 4.

Note: F02-01 and F02-02 (lane B) were built by Michael before the handoff to Chanel.

Fields: unit id, lane, owner (team name), date, branch (`lane-X/<unit-id>-<slug>`), status (`claimed`, `in-review`, `merged`, `released`).

Before claiming, list this directory and check open PRs for the same unit id. Michael sets stale claims to `released`. `released` means the claim was set free and the unit is NOT confirmed built (owner answer B58-RELEASED); a built unit has status `merged`.

## Isolation protocol (several people working at once)
Before starting any unit run these four checks. Start only if all four are empty:
1. Remote branches containing the unit id in `draqen-api` and `draqen-ui` (`git ls-remote --heads origin '*<unit id>*'`).
2. Pull requests of any state: `gh pr list --state all --search '<unit id>'` in each repo.
3. `docs/build/claims/<unit-id>.md` on docs `main`.
4. `git log origin/main --grep '<unit id>'` and a search for the row text, in case the unit was built under another name.

Then claim first: a tiny docs PR that adds only `docs/build/claims/<unit-id>.md` (unit, lane, `Session: <NAME>`, date, branch, status). Start building after it merges.

Rules:
- Never touch a branch or PR you did not open.
- One owner per migration module (the lane owner, see the Team table in PARALLEL-LANES.md).
- Platform migrations (`db/migrations/platform`) only by Britani (lane A), hour band 00 to 03.
- Docs syncs (root `HANDOFF.md`, `TODO.md`, `ROADMAP.md`, generated tables, `DECISIONS-ANSWERED.md`) only by Michael (CEO) through docs-only subagents; everyone else adds claim files and per-lane entries only.
- Capacity: at most 2 heavy database agents in total per machine (slot lock, see PARALLEL-LANES.md section 13).
