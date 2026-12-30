# Parallel lanes: how the team and several machines build Draqen at once

Board (lanes, owner queue, decisions, main-CI watch list): `docs/build/CEO-BOARD.md`. Testing and CI selection: section 14. Docs-currency rule: section 15.

Written Dec 9 2026. Rules for agents are in `CLAUDE.md` (root; `AGENTS.md` is a symlink). This guide is the detail behind it. The work is organised as **lanes inside three repositories** (`draqen-api`, `draqen-docs`, `draqen-ui`). There are no sibling repositories. All three are public, so standard GitHub-hosted runners are free.

## 1. Principles
1. One unit per PR; one claim file per unit.
2. Each lane owns a set of features, so lanes touch different paths.
3. Hot shared files are replaced by per-lane files; Michael consolidates them (docs sync).
4. Anything that changes a count, size or decision goes to the owner queue.
5. Counts stay fixed: 1,259 units, 1,468.0 session-days, unless the owner decides otherwise.

## 2. Lane map
Remaining days come from the work-unit table (Dec 9 2026 snapshot; they shrink as units merge). Feature names match `docs/features/`.

| Lane | Theme | Features | Remaining days |
|---|---|---|---|
| A | platform, infra, SDKs, billing | F00 platform kit (34.5), F25 billing, plans, instance admin (67), F27 infra, deploy, observability (74), F28 SDKs, CLI, MCP, explorer (52) | ~228 |
| B | identity and issues core | F01 auth realms, sessions (40), F02 members, roles, access (52), F03 workspace, teams, blueprints (45.5), F04 issues core (50.5), F05 issue detail, collaboration (35.5) | ~224 |
| C | workflow, views, triage, cycles | F06 workflow, fields, gates (44), F07 filters, search, views (47), F08 list, board layouts (59.5), F09 triage, my issues, home (35), F11 cycles, releases, jobs (33.5) | ~219 |
| D | planning, docs, KB, customers | F10 projects, roadmap (64), F12 documents, collab editing (51.5), F13 knowledge base (36.5), F14 customers (60.5) | ~213 |
| E | desk, automation, integrations | F15 SLA, calendars (34.5), F16 support desk, email (40), F17 notifications, realtime (36), F18 rules engine (29.5), F19 webhooks, API keys, OAuth (38.5), F20 integrations: Git, Slack, Teams (46.5) | ~225 |
| F | data, analytics, translation | F21 import, sync, export (44.5), F22 audit, retention, security levels (42), F23 dashboards, analytics (42), F24 translation, glossary (18), F29 code reviews (61.5) | ~208 |
| UI | web UI base, F26 shell and per-feature UI | F26 UI shell, sync engine (52.5; moved here from lane F, so F drops from ~261 to ~208 and the totals are unchanged), `draqen-ui` base PRs 1 to 12 (section 11), then each feature's UI units | ~52.5 plus the feature UI units |

Notes:
- Lane A is the **critical path**: F00 blocks the rest. Other lanes start with units whose dependencies are merged and use the frozen interfaces and fakes (`F00:U00`).
- Lane F is the second heaviest after lane A. F29 (code reviews, depends on F20) can move to lane D (213) if F is the bottleneck; record that as an owner-queue decision before moving it.
- F30 to F34 (archive tiering, AI filter, timesheets, cost billing, resource planning) are after-first-release features with no counted units here; ask Michael before starting them.
- `docs/features/F29-mock-coverage.md` is an audit of the mock UI, not the F29 feature.

## 2a. Team
| Person | Role | Owns |
|---|---|---|
| Michael | CEO (no code) | prompts, the board `docs/build/CEO-BOARD.md`, the owner-question queue, docs syncs (through docs-only subagents) |
| Britani | lane A | platform, infra, SDKs, billing: F00, F25, F27, F28 |
| Chanel | lane B | F01 to F05 |
| Simon | lane C | F06 to F09, F11 |
| Alan | lane D | F10, F12 to F14 |
| Denis | lane E | F15 to F20 |
| Taylor | lane F | data, analytics, translation: F21 to F24, F29 |
| Manish | UI lane (`draqen-ui`) | F26 shell and all UI feature units |

Machines (16 GB each): machine 1 runs Michael, Britani and Simon now. Machine 2, from Dec 11, adds Chanel, Alan, Denis, Taylor and Manish as the owner starts them. Capacity rules are in section 12. Per machine at most 2 database-heavy agents; per lane session at most 2 light agents. Shared state between machines is GitHub only (claims, the board, lane files).

## 3. How a person starts
1. Read `CLAUDE.md`, this guide, the root `HANDOFF.md`, and your lane files in `docs/build/lanes/<lane>/`.
2. Pick the next READY unit of your lane: dependencies merged, not claimed (`ls docs/build/claims/`). Find things fast with `python3 docs/tools/find/find.py unit <ID>` (also `where <words>`, `atom`, `rule`, `table`, `owner`; deterministic, no LLM; `docs/tools/find/SKILL.md`). Read the unit ROW in `docs/tools/work-units/work-units.csv` and the feature doc section 10, not a note about it.
3. Claim it (section 4), wait for the claim PR to merge (a docs PR; tiny and fast).
4. Branch `lane-<X>/<unit-id>-<slug>` (for example `lane-B/F04-U12-issue-create-handler`) in the repo that owns the unit.
5. Build, test, open one PR with the template, request an independent review (section 10).
6. Append results to your lane `HANDOFF.md`, new TODOs to `TODO.md`, questions and decisions to `DECISIONS.md` (a question that has a recommended default is not asked, it is recorded as a call; section 16).

## 4. Claims
- Location: `docs/build/claims/<unit-id>.md`, one file per claim, created by a small docs PR. The unit id uses a dash form of the table id, for example `F04-U12.md`.
- A second claim on the same unit is rejected in review. Claims of abandoned work are set to `released` by Michael.
- Format:

```
# Claim F04-U12
- Unit: F04:U12 (title from the row)
- Lane: B
- Session: <NAME> (Britani, Chanel, Simon, Alan, Denis, Taylor or Manish)
- Date: 2026-12-09
- Branch: lane-B/F04-U12-issue-create-handler
- Status: claimed | in-review | merged | released
```
- Isolation protocol (four checks before starting, claim first, ownership and capacity rules): `docs/build/claims/README.md`.
- The claim PR changes only its own canonical file by default. Michael's operational call derived from QB-6 (not owner words) permits only the narrow, independently verified uncounted follow-up and deterministic `claims_without_unit` addition when current CI requires it, under the evidence and fail-closed limits in `docs/build/claims/README.md`; QB-18's counted-claim/dashboard exception remains owner-held. This does not waive normal sequencing or CI. On merge of the work PR, the author sets `Status: merged` and adds the PR link in the same PR or a follow-up docs PR.

## 5. Path ownership by feature id
- A feature id is owned by exactly one lane (section 2). Paths named in that feature's unit rows (`files_raw` and `paths` in `work-units.json`) belong to that lane.
- `build.py` reports `file_conflicts` where two units name the same path. Resolve them by ordering (the later unit depends on the earlier one) before both start; never edit another lane's path without a claim in that lane.
- Platform packages (`internal/platform/*`, shared interfaces, fakes) belong to lane A. Other lanes request changes through a lane A unit or a DECISIONS entry.
- Docs: a lane edits only its own feature docs `docs/features/F<id>-*.md` and its lane files.

## 6. Migrations
- Each module directory under `db/migrations/` is owned by one lane (the lane that owns the feature of that module). **Only lane A touches `db/migrations/platform`.**
- A new version in a module must be **strictly greater than the newest version in that module on `origin/main`**. Fetch and check immediately before committing; renumber on rebase if another PR merged first.
- Use real timestamps `YYYYMMDDHHMMSS`: HH < 24, MM < 60, SS < 60. Never use placeholder values.
- Hour bands keep lanes from colliding: `HH = lane_index * 4 + {0..3}` with A=0, B=1, C=2, D=3, E=4, F=5.

| Lane | HH values |
|---|---|
| A | 00 to 03 |
| B | 04 to 07 |
| C | 08 to 11 |
| D | 12 to 15 |
| E | 16 to 19 |
| F | 20 to 23 |

Example: lane C on 2026-12-10 uses `20261210091500`.

## 7. Shared-file rules
Lanes must NOT edit:
- generated files: `docs/19-build-order.md`, `docs/build/SEQUENCE.md`, `docs/build/SKIP-LIST.md`, `docs/tools/work-units/work-units.csv` and `work-units.json` (only Michael regenerates them, through a docs-only subagent, and only when rows or counts changed);
- the catalogs snapshot (`catalogs-snapshot`): Britani (lane A) syncs it;
- allow and baseline files (lint baselines, dependency allow lists, license allow lists), except through the lane's own per-lane rows or a unit that names them;
- root `HANDOFF.md`, `TODO.md`, `ROADMAP.md`, `docs/features/DECISIONS-ANSWERED.md` (use the per-lane files);
- another lane's feature doc, migration module or package.

If a change to a shared file is needed, put an entry in your lane `DECISIONS.md` and let Michael or Britani (lane A) do it.

## 8. Per-lane logs
`docs/build/lanes/<A..F>/HANDOFF.md`, `TODO.md`, `DECISIONS.md` replace the single hot files. Newest entry first, one dated block per PR or decision, with the unit id and PR link. The UI lane (Manish) logs in `draqen-ui` lane files, and Michael links them from here.
Claims live in `docs/build/claims/` (see its README).

## 9. Integration routine (daily or weekly)
Michael runs it through a docs-only subagent:
1. Fetch all three repos; list merged PRs since the last sync.
2. Run `python3 docs/tools/work-units/build.py`; if rows or counts changed, commit the regenerated tables; otherwise revert nondeterministic rewrites.
3. Consolidate lane `HANDOFF.md` entries into the root `HANDOFF.md` current-state block and `ROADMAP.md`; consolidate `TODO.md`.
4. Merge lane `DECISIONS.md` entries into `docs/features/DECISIONS-ANSWERED.md` as the next batch; items marked OWNER go to the owner queue and are never recorded as answered without the owner.
5. Set merged or stale claims to `merged` or `released`; pass the catalogs snapshot request to Britani.
6. Report: main heads, open PRs, blocked units, remaining days per lane.

## 10. Review and merge
- Author opens one PR for one unit with the PR template. An independent reviewer (a different agent session than the author's) reviews the diff against the unit row's acceptance column and the hygiene checklist, and writes a verdict naming the commit.
- Fix findings with new commits; the reviewer re-reviews the new head.
- Merge only when CI is green and the verdict is approve for the current head. Never invent an owner approval; if the unit needs one, the PR stays open.
- If Actions does not start, push one empty commit. If CI finds something local runs missed, fix it, do not weaken the check.
- Merge method follows the repo setting; delete the branch after merge.
- **Merged-tree rule (red-main lesson, Dec 10 2026):** before merging any contract or migration PR, merge current `origin/main` into the branch and re-run the merged-tree checks (`dq contract merge --check`, migrationlint, fragment tests, `go test` of the touched modules). Two contract PRs that each passed on a stale base once defined the same schema (`Comment`) and turned main red. After each merge, check main's fast CI jobs (`contract`, `unit`, `generate-and-lint`) and tell the lane when main is red; the lane that caused it fixes it first.

### Contract permission convention (owner decisions A3 and A4, Dec 10 2026; tool support api #166)
- `x-permissions` lists ALL atoms an operation needs or accepts. Never keep only the first atom plus a comment.
- With two or more atoms set `x-permissions-mode: any|all` (canonical extension; default `all`; use `any` where the doc says ANY-of or "own | broader"). The mode is invalid on a single atom, and `dq gen` rejects any other value.
- Public operations use `[none]` (only with `x-auth: public` or `security: []`). Operations any signed-in user may call use `[authenticated]` (only with `x-auth: bearer`; it is not an atom). Both must be the only entry of the list.
- Where the atom depends on a body value and neither any nor all fits, record the stricter `all` and note the reading in `contract/PASTE-LOG/<fragment>.md`; a convention for body-dependent atoms (`x-permissions-conditional`) is not decided.
- Each lane sweeps the fragments it owns (api #176 and #177 are the pattern; `contract/permmode_test.go` pins atoms and modes). Catalogue keys needed by a sweep come through lane A (`make catalog-sync`).

## 11. UI lane: base ordering (draqen-ui)
The UI lane first lands the base, in this order, one PR each. Feature UI lanes open after PR 3.
1. Lockfile and CI green (install, lint, type check, test, build).
2. `<draqen-app>` custom element (the single mount point).
3. **Feature registry:** `defineFeature`, glob generator, drift check (generated registry matches the folders), `injectReducer`, CODEOWNERS split per feature folder. **This opens the parallel UI lanes.**
4. Tokens and themes.
5. i18n runtime.
6. Router.
7. Store and http client.
8. Keymap and command menu.
9. Shell layout: sidebar, top bar, settings slot, footer slot.
10. Error boundaries.
11. Auth gate.
12. Mock server and smoke tests.

UI lane rules after PR 3: a feature declares its **routes, navItems, i18n namespace and reducer only inside its own feature folder**, through `defineFeature`. No feature edits the router, store, nav, or locale files directly; the generator picks features up. Shared shell files belong to the shell owner (Manish, F26).

**Definition of done for UI units (tour and training).** A unit that adds a screen or flow also adds `data-tour-id` attributes on its key elements and, once the training pipeline exists, its guide `src/features/<id>/training/<flow>.md`; tour and training code stays in lazy chunks outside the boot budget. Plans: `docs/ui/ONBOARDING-TOUR.md`, `docs/ui/TRAINING-GUIDES.md`.

**UI stack (ADR-016).** Components are React Aria Components with plain CSS per component (`Component.css`, `dq-` classes, `@layer`) and `--dq-*` tokens. No Tailwind, MUI, Radix or CSS-in-JS. Code is plain JavaScript + JSDoc, React 19, one feature folder per feature (via `defineFeature`), imports of UI only through `@/ui-kit`. Pin the React Aria versions; do not add a dependency over 5 KB gz without a size note. Native apps (Capacitor, Tauri) wrap the standalone build later.

**Mount mode and device tests (ADR-016 section 5).** One mount mode per page; follow the ADR for styles. Owner-queue manual device tests, not run by the lane: real iOS WKWebView 16.4 to 18 (keyboard, viewport, fixed overlays, focus, scroll lock, CJK IME); Android WebView old and current (Gboard, autofill); password managers; Tauri on WKWebView, WebView2, WebKitGTK; VoiceOver and TalkBack with a shadow root; a host page with CSP and `all: unset` on `*`.

## 12. Machine setup (new machine or teammate)
- **Identity:** every team member (Michael, Britani, Chanel, Simon, Alan, Denis, Taylor, Manish) runs under the single GitHub account `manish96170` (decided by the owner), with the noreply identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` in the repo-local git config. The person's name goes in the claim `Session:` field and in the PR body. Never use another GitHub login, never share or paste tokens, never commit an employer email address. Set the repo-local identity before the first commit and verify it with `git config user.email`; CI now rejects PRs with commits under any other email.
- **Model credentials:** your own. Do not copy another person's configuration.
- **Toolchain:** versions are pinned in each repo (`.tool-versions`, `go.mod`, the lockfile and CI files). Install exactly those: Go, Node, Python 3, golangci-lint v2.15, git, gh. Docker through Docker Desktop or colima for database tests.
- **Scratch:** one directory per person, `$TMPDIR/opencode/draqen/<name>/`; set `GOCACHE`, `GOMODCACHE`, `TMPDIR` inside it; delete at the end and note free disk.
- **Docker:** own name prefix; remove by exact name with `docker rm -f -v`; never prune.
- **Capacity:** a 10-core, 16 GB machine supports about 3 to 4 heavy lanes at once (`go test -p 4`, database tests `-p 1`). Per machine at most 2 database-heavy agents (slot lock, section 13) and at most 2 light agents per lane session. More lanes: add machines, not parallelism per machine.
- **Layout:** clone each repo fresh into your working root (`<DRAQEN_ROOT>`); worktrees per branch are fine.

## 13. Start prompts
Paste one per person. Each prompt ends with the same SHARED RULES (repeated so each is paste-ready). `<name>` in paths is the person's lowercase name.

- **Britani:** "Britani, you are lane A (platform, infra, SDKs, billing: F00, F25, F27, F28) on the Draqen repos. Read CLAUDE.md, docs/build/PARALLEL-LANES.md (section 2a Team) and docs/build/lanes/A/. Claim the next READY unit of your lane, one unit per PR. F00 is the critical path: take the next READY F00 unit. You alone touch db/migrations/platform and sync the catalogs snapshot. Migration hours 00 to 03. Use `Session: Britani` in claims. SHARED RULES. (1) Run `export GH_TOKEN="$(gh auth token --user manish96170)"` in every shell chain that uses gh or git push (the account named here; never `gh auth switch`, `login` or `logout`). (2) Commit with the noreply identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` set in the repo-local git config; verify with `git config user.email` before the first commit and check `git log --format='%ae %ce'` before pushing (CI rejects PRs with other emails). (3) Isolation protocol before every unit, four checks: remote branches with the unit id, `gh pr list --state all --search '<unit id>'`, the claims dir on docs main, `git log origin/main --grep '<unit id>'` plus the row text; then a claim PR with `Session: <NAME>`. (4) Independent read-only review on the live head sha before merge. (5) Fixers reuse the implementer's sessionID. (6) Merge only with `--match-head-commit` after green CI. (7) Never `pkill` or `killall` with patterns. (8) Scratch only in `$TMPDIR/opencode/draqen/<name>/`, with GOCACHE, GOMODCACHE and TMPDIR set before the first go command; delete the scratch and your own containers at the end; stop at 20 GB free disk. (9) Per machine at most 2 DB-heavy agents: take a slot with `mkdir $TMPDIR/opencode/draqen/slots/heavy-1` or `heavy-2`, `rmdir` it when done; if both exist, wait. At most 2 light agents per lane session. (10) Public repos: no secrets, employer names, account ids or absolute paths. (11) Before merging any contract or migration PR, merge current main into it and re-run the merged-tree checks; check main's fast CI jobs after each merge (red-main lesson). (12) Owner questions go to Michael, one at a time."
- **Chanel:** "Chanel, you are lane B (identity and issues core: F01 to F05) on the Draqen repos. Read CLAUDE.md, docs/build/PARALLEL-LANES.md (section 2a Team) and docs/build/lanes/B/. Claim the next READY unit of your lane, one unit per PR. Migration hours 04 to 07, only in your modules. Use `Session: Chanel` in claims. SHARED RULES. (1) Run `export GH_TOKEN="$(gh auth token --user manish96170)"` in every shell chain that uses gh or git push (the account named here; never `gh auth switch`, `login` or `logout`). (2) Commit with the noreply identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` set in the repo-local git config; verify with `git config user.email` before the first commit and check `git log --format='%ae %ce'` before pushing (CI rejects PRs with other emails). (3) Isolation protocol before every unit, four checks: remote branches with the unit id, `gh pr list --state all --search '<unit id>'`, the claims dir on docs main, `git log origin/main --grep '<unit id>'` plus the row text; then a claim PR with `Session: <NAME>`. (4) Independent read-only review on the live head sha before merge. (5) Fixers reuse the implementer's sessionID. (6) Merge only with `--match-head-commit` after green CI. (7) Never `pkill` or `killall` with patterns. (8) Scratch only in `$TMPDIR/opencode/draqen/<name>/`, with GOCACHE, GOMODCACHE and TMPDIR set before the first go command; delete the scratch and your own containers at the end; stop at 20 GB free disk. (9) Per machine at most 2 DB-heavy agents: take a slot with `mkdir $TMPDIR/opencode/draqen/slots/heavy-1` or `heavy-2`, `rmdir` it when done; if both exist, wait. At most 2 light agents per lane session. (10) Public repos: no secrets, employer names, account ids or absolute paths. (11) Before merging any contract or migration PR, merge current main into it and re-run the merged-tree checks; check main's fast CI jobs after each merge (red-main lesson). (12) Owner questions go to Michael, one at a time."
- **Simon:** "Simon, you are lane C (workflow, views, triage, cycles: F06 to F09, F11) on the Draqen repos. Read CLAUDE.md, docs/build/PARALLEL-LANES.md (section 2a Team) and docs/build/lanes/C/. Claim the next READY unit of your lane, one unit per PR. Migration hours 08 to 11. Use `Session: Simon` in claims. SHARED RULES. (1) Run `export GH_TOKEN="$(gh auth token --user manish96170)"` in every shell chain that uses gh or git push (the account named here; never `gh auth switch`, `login` or `logout`). (2) Commit with the noreply identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` set in the repo-local git config; verify with `git config user.email` before the first commit and check `git log --format='%ae %ce'` before pushing (CI rejects PRs with other emails). (3) Isolation protocol before every unit, four checks: remote branches with the unit id, `gh pr list --state all --search '<unit id>'`, the claims dir on docs main, `git log origin/main --grep '<unit id>'` plus the row text; then a claim PR with `Session: <NAME>`. (4) Independent read-only review on the live head sha before merge. (5) Fixers reuse the implementer's sessionID. (6) Merge only with `--match-head-commit` after green CI. (7) Never `pkill` or `killall` with patterns. (8) Scratch only in `$TMPDIR/opencode/draqen/<name>/`, with GOCACHE, GOMODCACHE and TMPDIR set before the first go command; delete the scratch and your own containers at the end; stop at 20 GB free disk. (9) Per machine at most 2 DB-heavy agents: take a slot with `mkdir $TMPDIR/opencode/draqen/slots/heavy-1` or `heavy-2`, `rmdir` it when done; if both exist, wait. At most 2 light agents per lane session. (10) Public repos: no secrets, employer names, account ids or absolute paths. (11) Before merging any contract or migration PR, merge current main into it and re-run the merged-tree checks; check main's fast CI jobs after each merge (red-main lesson). (12) Owner questions go to Michael, one at a time."
- **Alan:** "Alan, you are lane D (planning, documents, knowledge base, customers: F10, F12, F13, F14) on the Draqen repos. Read CLAUDE.md, docs/build/PARALLEL-LANES.md (section 2a Team) and docs/build/lanes/D/. Claim the next READY unit of your lane, one unit per PR. Migration hours 12 to 15. Use `Session: Alan` in claims. SHARED RULES. (1) Run `export GH_TOKEN="$(gh auth token --user manish96170)"` in every shell chain that uses gh or git push (the account named here; never `gh auth switch`, `login` or `logout`). (2) Commit with the noreply identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` set in the repo-local git config; verify with `git config user.email` before the first commit and check `git log --format='%ae %ce'` before pushing (CI rejects PRs with other emails). (3) Isolation protocol before every unit, four checks: remote branches with the unit id, `gh pr list --state all --search '<unit id>'`, the claims dir on docs main, `git log origin/main --grep '<unit id>'` plus the row text; then a claim PR with `Session: <NAME>`. (4) Independent read-only review on the live head sha before merge. (5) Fixers reuse the implementer's sessionID. (6) Merge only with `--match-head-commit` after green CI. (7) Never `pkill` or `killall` with patterns. (8) Scratch only in `$TMPDIR/opencode/draqen/<name>/`, with GOCACHE, GOMODCACHE and TMPDIR set before the first go command; delete the scratch and your own containers at the end; stop at 20 GB free disk. (9) Per machine at most 2 DB-heavy agents: take a slot with `mkdir $TMPDIR/opencode/draqen/slots/heavy-1` or `heavy-2`, `rmdir` it when done; if both exist, wait. At most 2 light agents per lane session. (10) Public repos: no secrets, employer names, account ids or absolute paths. (11) Before merging any contract or migration PR, merge current main into it and re-run the merged-tree checks; check main's fast CI jobs after each merge (red-main lesson). (12) Owner questions go to Michael, one at a time."
- **Denis:** "Denis, you are lane E (desk, automation, integrations: F15 to F20) on the Draqen repos. Read CLAUDE.md, docs/build/PARALLEL-LANES.md (section 2a Team) and docs/build/lanes/E/. Claim the next READY unit of your lane, one unit per PR. Migration hours 16 to 19. Use `Session: Denis` in claims. SHARED RULES. (1) Run `export GH_TOKEN="$(gh auth token --user manish96170)"` in every shell chain that uses gh or git push (the account named here; never `gh auth switch`, `login` or `logout`). (2) Commit with the noreply identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` set in the repo-local git config; verify with `git config user.email` before the first commit and check `git log --format='%ae %ce'` before pushing (CI rejects PRs with other emails). (3) Isolation protocol before every unit, four checks: remote branches with the unit id, `gh pr list --state all --search '<unit id>'`, the claims dir on docs main, `git log origin/main --grep '<unit id>'` plus the row text; then a claim PR with `Session: <NAME>`. (4) Independent read-only review on the live head sha before merge. (5) Fixers reuse the implementer's sessionID. (6) Merge only with `--match-head-commit` after green CI. (7) Never `pkill` or `killall` with patterns. (8) Scratch only in `$TMPDIR/opencode/draqen/<name>/`, with GOCACHE, GOMODCACHE and TMPDIR set before the first go command; delete the scratch and your own containers at the end; stop at 20 GB free disk. (9) Per machine at most 2 DB-heavy agents: take a slot with `mkdir $TMPDIR/opencode/draqen/slots/heavy-1` or `heavy-2`, `rmdir` it when done; if both exist, wait. At most 2 light agents per lane session. (10) Public repos: no secrets, employer names, account ids or absolute paths. (11) Before merging any contract or migration PR, merge current main into it and re-run the merged-tree checks; check main's fast CI jobs after each merge (red-main lesson). (12) Owner questions go to Michael, one at a time."
- **Taylor:** "Taylor, you are lane F (data, analytics, translation: F21 to F24, F29) on the Draqen repos. Read CLAUDE.md, docs/build/PARALLEL-LANES.md (section 2a Team) and docs/build/lanes/F/. Claim the next READY unit of your lane, one unit per PR. Migration hours 20 to 23. F26 (UI shell) now belongs to Manish. Use `Session: Taylor` in claims. SHARED RULES. (1) Run `export GH_TOKEN="$(gh auth token --user manish96170)"` in every shell chain that uses gh or git push (the account named here; never `gh auth switch`, `login` or `logout`). (2) Commit with the noreply identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` set in the repo-local git config; verify with `git config user.email` before the first commit and check `git log --format='%ae %ce'` before pushing (CI rejects PRs with other emails). (3) Isolation protocol before every unit, four checks: remote branches with the unit id, `gh pr list --state all --search '<unit id>'`, the claims dir on docs main, `git log origin/main --grep '<unit id>'` plus the row text; then a claim PR with `Session: <NAME>`. (4) Independent read-only review on the live head sha before merge. (5) Fixers reuse the implementer's sessionID. (6) Merge only with `--match-head-commit` after green CI. (7) Never `pkill` or `killall` with patterns. (8) Scratch only in `$TMPDIR/opencode/draqen/<name>/`, with GOCACHE, GOMODCACHE and TMPDIR set before the first go command; delete the scratch and your own containers at the end; stop at 20 GB free disk. (9) Per machine at most 2 DB-heavy agents: take a slot with `mkdir $TMPDIR/opencode/draqen/slots/heavy-1` or `heavy-2`, `rmdir` it when done; if both exist, wait. At most 2 light agents per lane session. (10) Public repos: no secrets, employer names, account ids or absolute paths. (11) Before merging any contract or migration PR, merge current main into it and re-run the merged-tree checks; check main's fast CI jobs after each merge (red-main lesson). (12) Owner questions go to Michael, one at a time."
- **Manish (UI lane):** "Manish, you are the UI lane in draqen-ui (F26 shell and all UI feature units). Read CLAUDE.md and docs/build/PARALLEL-LANES.md sections 2a and 11. Build the base PRs 1 to 12 in order, one per PR. After the feature registry (PR 3) lands, feature UI work goes only in its own feature folder (routes, navItems, i18n namespace, reducer). Use `Session: Manish` in claims. SHARED RULES. (1) Run `export GH_TOKEN="$(gh auth token --user manish96170)"` in every shell chain that uses gh or git push (the account named here; never `gh auth switch`, `login` or `logout`). (2) Commit with the noreply identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>` set in the repo-local git config; verify with `git config user.email` before the first commit and check `git log --format='%ae %ce'` before pushing (CI rejects PRs with other emails). (3) Isolation protocol before every unit, four checks: remote branches with the unit id, `gh pr list --state all --search '<unit id>'`, the claims dir on docs main, `git log origin/main --grep '<unit id>'` plus the row text; then a claim PR with `Session: <NAME>`. (4) Independent read-only review on the live head sha before merge. (5) Fixers reuse the implementer's sessionID. (6) Merge only with `--match-head-commit` after green CI. (7) Never `pkill` or `killall` with patterns. (8) Scratch only in `$TMPDIR/opencode/draqen/<name>/`, with GOCACHE, GOMODCACHE and TMPDIR set before the first go command; delete the scratch and your own containers at the end; stop at 20 GB free disk. (9) Per machine at most 2 DB-heavy agents: take a slot with `mkdir $TMPDIR/opencode/draqen/slots/heavy-1` or `heavy-2`, `rmdir` it when done; if both exist, wait. At most 2 light agents per lane session. (10) Public repos: no secrets, employer names, account ids or absolute paths. (11) Before merging any contract or migration PR, merge current main into it and re-run the merged-tree checks; check main's fast CI jobs after each merge (red-main lesson). (12) Owner questions go to Michael, one at a time."
- **Michael (CEO, no code):** "Michael, you set the prompts, keep the board `docs/build/CEO-BOARD.md` and the owner-question queue, and run docs syncs through docs-only subagents following section 9. Never record an owner decision that the owner has not given."

Every start prompt also carries the Default-and-switch rule (section 16, B93): build the recommended option, put the alternative behind an admin setting, list big alternatives in `docs/build/PENDING-ALTERNATIVES.md` with progress % and hours, do not ask about pending items.

## 14. Testing guide (impact-based selection, scheduled full run)
Design and rules: `docs/build/CI-IMPACT-AND-SCHEDULED-FULL.md` (owner idea of Dec 11 2026; the tooling lands in `draqen-api` as `tools/ci/impact` and `.github/workflows/full-scheduled.yml`, then in `draqen-ui`).
- **How selection works.** CI computes from the diff which tests can be affected: changed Go packages plus their reverse dependents; `contract/` paths run the contract, routes and `tools/contract` tests; `db/migrations` runs all dbtest shards; markdown-only PRs run lint only; shared infra (`internal/platform/db`, testkit, `modules.yaml`, `go.mod`, `go.sum`, `.github/**`, `Makefile`, `tools/ci/**`, `tools/dbshard/**`) and any path or error the selector does not understand run the FULL pipeline. UI: changed directories plus their importers for unit tests, only the affected Playwright specs (Chromium) on PRs.
- **Required check names are stable.** `dbtest` is an aggregate; a suite that is skipped reports success. Never rename a check.
- **What authors must do.**
  1. Never skip or disable a test by hand to make a PR green (no `t.Skip`, no `-run` or `-skip` filters in workflows, no removal from a job). The one exception is `tools/dbshard`, which splits the two heaviest packages by test name across shards; the shards together run every test. Fix it or raise it in the lane `DECISIONS.md`.
  2. Do not add per-file flags or path filters of your own. The selector is the only place that decides.
  3. A new top-level directory needs a rule in `tools/ci/impact` in the same PR (until then the selector runs everything, which is safe but slow).
  4. When you touch shared behaviour that the import graph cannot see (environment configuration, SQL called by name, build tags, generator inputs, shared testdata), add the label `ci:full` (or `[ci full]` in the PR title) and wait for the full run. Use `workflow_dispatch` with `full: true` for a full run on any ref.
  5. Keep the merged-tree rule of section 10 for contract and migration PRs; selection does not replace it.
- **Scheduled full pipeline (report-only).** Twice a day (03:00 and 18:00 UTC) a full pipeline runs on `main`. It never gates a merge. When it fails it opens or updates one issue, `Scheduled full pipeline failing`, with the commits since the last green run and the suspects. **A red scheduled run is everyone's problem:** if your commit is named as a suspect, look first and say so in the issue; the owner asks a session to take it when nobody does.
- **Today's CI (api and ui, Dec 11 2026).** `CI_IMPACT_MODE=select` is on in both repositories (owner, B58-CI3; api #183, ui #29). In `draqen-ui` the selector is `tools/ci/impact.mjs`; `.size-limit.json` is build-only there; `stories-vrt` baselines are not committed yet (CI note section 13). Every push to `main` and every merge group runs the FULL pipeline, so a missed mapping is caught about 30 minutes after merge; the scheduled full run is the second net. The impact plan is still uploaded as an artifact for audit. The 02:00 UTC nightly was replaced by the scheduled run (api #183). Details: `CI-IMPACT-AND-SCHEDULED-FULL.md` sections 3.1 and 8.
- **Rollback.** One switch makes the selector always run everything: set the repository variable `CI_IMPACT_MODE=full` (it is `select` today).
- **Owner of the tooling:** lane A (Britani). Selection rules change only by a reviewed PR with a test table.
- **Code intelligence.** GitNexus is advisory only and never selects tests; usage rules are in each repo guide (`CLAUDE.md`, ui `CONTRIBUTING.md`).

## 15. Docs-currency rule
Plans and docs must contain the decisions and the guides that let people work smoothly (owner idea of Dec 11 2026).
- **Every PR that changes behaviour, a convention or a decision updates the doc that owns it** (the feature doc `docs/features/Fnn-*.md`, the data-model doc, `docs/ci-cd.md`, `docs/12-api-conventions.md`, this guide or `CLAUDE.md`). If it does not, the claim file or the PR body says why not (for example "no doc text exists; the lane DECISIONS entry of <date> is the record").
- **Where text goes.** Lane people write to their own feature docs and lane files (section 7). Shared docs and the root files are updated by the docs sync.
- **Michael's docs sync** (section 9, docs-only subagent) does two extra things on every run: (1) lists the decisions of lane `DECISIONS.md` files and merged PR bodies that have no text in the owning doc, and (2) fixes stale sections it finds (without changing unit counts or rows; those go to the owner queue). The result goes into the sync PR body as "fixed" and "still open".
- **Every owner decision is recorded** with its date, where it applies and the PR that implemented it, in `docs/features/DECISIONS-ANSWERED.md` (the sync consolidates) or, before that, in the lane `DECISIONS.md`. The row says the owning doc and section that now states it.
- **Never invent an owner approval.** A decision without the owner's answer stays marked OWNER.

## 16. Default-and-switch (owner direction B93-DEFSWITCH1, Dec 23 2026)
Michael's wording of the owner direction. Owner words are in `docs/features/DECISIONS-ANSWERED.md` (B93-DEFSWITCH1).
1. A question with a recommended option is not asked. Build the recommended option by default. Record the call as "Michael's call, derived from B93, not a fresh owner answer".
2. The alternative stays possible behind an admin setting whose default is the recommended value. Register the setting in the settings registry with the default stated, test both values, write an audit entry when an admin flips it. A switch must never weaken a security or tenancy rule. Limits are settings with the recommended number as default, not hard-coded.
3. A big alternative (about 2 days or more) is left as a minimal or half prototype or a stub behind the setting, and gets a row in `docs/build/PENDING-ALTERNATIVES.md` with progress % and estimated hours (estimates for customer conversations; not work-units). The session that builds more of it updates the row. Sessions do not ask about pending items until the owner asks.
4. Still ask the owner (a default cannot stand in): prices, plan limits, anything that changes a count or the work estimate; security, privacy, legal, licence and compliance choices and irreversible data rules; customer-visible promises (SLA, retention period); spending, infrastructure accounts, secrets; cases with no clearly recommended option, or where lane and reviewer disagree on which option is recommended.
5. Existing owner decisions are unchanged.
Question files: a question that has a recommended default is not written to a lane `DECISIONS.md` as a question; it is recorded there as a call.

## 17. Unit badges (partial and blocked flags)
- `docs/build/UNIT-STATUS.md` shows each unit as `[DONE]` (purple), `[STARTED]` (green), `[PARTIAL]` (orange) or `[BLOCKED]` (yellow); a workflow refreshes it every 6 hours through one PR.
- Flags are overlays: they change no counts. Set them in your claim file: `- partial: true` and `- partial_note: <built / remaining>` when a merged PR covers only part of the unit; `- blocked_by: <unit or reason>` when you cannot continue.
- Remove the lines when the unit is complete or unblocked. Do not invent flags: use only what a merged PR or a decision records.
- Units with no claim file yet go in `docs/tools/kb/unit-flags.json`. Rules: `docs/build/KB-TRUTH-RULES.md` section 5.
