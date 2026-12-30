# Claims

One file per claimed unit: `docs/build/claims/<unit-id>.md` (for example `F04-U12.md`), created by a tiny docs PR that changes only that file by default. The narrow QB-6 follow-up case below is the only exception described here. Format and rules: `docs/build/PARALLEL-LANES.md` section 4.

Note: F02-01 and F02-02 (lane B) were built by Michael before the handoff to Chanel.

Fields: unit id, lane, owner (team name), date, branch (`lane-X/<unit-id>-<slug>`), status (`claimed`, `in-review`, `merged`, `released`).

Before claiming, list this directory and check open PRs for the same unit id. Michael sets stale claims to `released`. `released` means the claim was set free and the unit is NOT confirmed built (owner answer B58-RELEASED); a built unit has status `merged`.

## Isolation protocol (several people working at once)
Operational clarification, not owner words: before claiming or starting a unit, successfully complete all four checks against current remote state:
1. Remote branches containing the unit id in `draqen-api` and `draqen-ui` (`git ls-remote --heads origin '*<unit id>*'`).
2. Pull requests of any state: `gh pr list --state all --search '<unit id>'` in each of the API, UI and docs repos.
3. `docs/build/claims/<unit-id>.md` on docs `main`.
4. Fetch current `main`, then run `git log origin/main --grep '<unit id>'` and search current main for the row text in each repo, in case the unit was built under another name.

Retrieve all results, checking for pagination or truncation. Record each query and every hit and its disposition in the claim PR body, including empty results. Identify the claimant's own exact current branch and PR as expected self-hits, with evidence of their identity and scope; do not automatically dismiss them as incidental. A hit may be dismissed as an incidental reference only when independently substantiated evidence, linked with enough context, shows it neither claims nor implements overlapping work in the unit's scope. A search snippet or the claimant's assurance alone is not evidence. A reference to future work does not by itself prove that the whole unit is unbuilt.

If any check is incomplete, fails or is inaccessible, or there is ambiguity, a competing claim, overlapping work or evidence the unit is wholly or partially built, stop and escalate to Michael for coordination; do not erase or discard conflicting work. An existing `released` claim also requires a separate Michael-controlled reclaim procedure; it is not automatically released or reclaimed by this protocol.

Recheck all four checks immediately before submitting the claim PR, and record the updated results and dispositions. By default the new claim PR adds only the canonical `docs/build/claims/<unit-id>.md` (unit, lane, `Session: <NAME>`, date, branch, status); compare it to current docs `main`. Do not resolve a conflicting claim in your own favor.

Immediately before merge, repeat all four cross-repository checks against current remote state, even if the docs head and base have not changed; record each fresh query, result and evidence-backed disposition in the PR body. Stop and coordinate as above if any result is incomplete, inaccessible, ambiguous, competing or shows whole or partial overlap. Recheck the exact PR head and current base, and merge only after independent review and green CI for that head against that base, using `gh pr merge --match-head-commit <head-sha>`. If head or base changes, repeat the relevant checks and review before merge. After merge, verify the canonical file on docs `main` names your session before starting work.

### Narrow uncounted follow-up (Michael's operational call, derived from QB-6, not owner words)

Only for an independently verified, genuinely uncounted **follow-up** already permitted by QB-6, when current CI requires it, the claim PR may also include the deterministic generated `docs/tools/kb/status.json`, with exactly the one expected `claims_without_unit` filename addition. Say `uncounted follow-up` in the claim and PR title. An unmatched generator result or an uncounted label alone is not proof: the list also includes ambiguous aliases. This does not authorize a counted claim, a new work label without proof it qualifies, or a change to normal sequencing and dependencies. The counted-claim/dashboard exception in QB-18 remains owner-held.

Against current docs `main`, substantiate the current unit table and aliases, relevant row text, scope and ownership, collisions or overlap, and why the work is genuinely an uncounted follow-up. Reject matched, ambiguous or counted cases. In the PR body record that evidence; a duplicate-key-checked, structured JSON diff; the exact current-base CI generator command and reproducibility result; status and dashboard currency checks; all four isolation results and dispositions; and independent review of the current head. Reject duplicate JSON keys, unrelated drift, any other status, numeric, per-unit, dashboard, total or estimate change, or any other file. Run normal CI without bypasses. If evidence, reproduction, checks or review are incomplete or uncertain, stop and escalate to Michael; do not infer permission.

These checks, rechecks and claims are snapshots, not an atomic lock: a final race remains even after the pre-merge checks, and exclusive ownership cannot be guaranteed without enforced serialization. Coordinate with Michael if concurrent claims or uncertainty arise.

Rules:
- Never touch a branch or PR you did not open.
- One owner per migration module (the lane owner, see the Team table in PARALLEL-LANES.md).
- Platform migrations (`db/migrations/platform`) only by Britani (lane A), hour band 00 to 03.
- Docs syncs (root `HANDOFF.md`, `TODO.md`, `ROADMAP.md`, generated tables, `DECISIONS-ANSWERED.md`) only by Michael (CEO) through docs-only subagents; everyone else adds claim files and per-lane entries only.
- Capacity: at most 2 heavy database agents in total per machine (slot lock, see PARALLEL-LANES.md section 13).
