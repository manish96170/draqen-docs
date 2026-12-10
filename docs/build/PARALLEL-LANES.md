# Parallel lanes: how several sessions and machines build Draqen at once

Written Dec 9 2026. Rules for agents are in `CLAUDE.md` (root; `AGENTS.md` is a symlink). This guide is the detail behind it. The work is organised as **lanes inside three repositories** (`draqen-api`, `draqen-docs`, `draqen-ui`). There are no sibling repositories. All three are public, so standard GitHub-hosted runners are free.

## 1. Principles
1. One unit per PR; one claim file per unit.
2. Each lane owns a set of features, so lanes touch different paths.
3. Hot shared files are replaced by per-lane files; one sync session consolidates them.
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
| F | data, analytics, UI shell, translation | F21 import, sync, export (44.5), F22 audit, retention, security levels (42), F23 dashboards, analytics (42), F24 translation, glossary (18), F26 UI shell, sync engine (52.5), F29 code reviews (61.5) | ~261 |
| UI | web UI base and per-feature UI | `draqen-ui` base PRs 1 to 12 (section 11), then each feature's UI units | see features |

Notes:
- Lane A is the **critical path**: F00 blocks the rest. Other lanes start with units whose dependencies are merged and use the frozen interfaces and fakes (`F00:U00`).
- Lane F is the heaviest. F29 (code reviews, depends on F20) can move to lane D (213) if F is the bottleneck; record that as an owner-queue decision before moving it.
- F30 to F34 (archive tiering, AI filter, timesheets, cost billing, resource planning) are after-first-release features with no counted units here; ask the sync session before starting them.
- `docs/features/F29-mock-coverage.md` is an audit of the mock UI, not the F29 feature.

## 3. How a session starts
1. Read `CLAUDE.md`, this guide, the root `HANDOFF.md`, and your lane files in `docs/build/lanes/<lane>/`.
2. Pick the next READY unit of your lane: dependencies merged, not claimed (`ls docs/build/claims/`). Read the unit ROW in `docs/tools/work-units/work-units.csv` and the feature doc section 10, not a note about it.
3. Claim it (section 4), wait for the claim PR to merge (a docs PR; tiny and fast).
4. Branch `lane-<X>/<unit-id>-<slug>` (for example `lane-B/F04-U12-issue-create-handler`) in the repo that owns the unit.
5. Build, test, open one PR with the template, request an independent review (section 10).
6. Append results to your lane `HANDOFF.md`, new TODOs to `TODO.md`, questions and decisions to `DECISIONS.md`.

## 4. Claims
- Location: `docs/build/claims/<unit-id>.md`, one file per claim, created by a small docs PR. The unit id uses a dash form of the table id, for example `F04-U12.md`.
- A second claim on the same unit is rejected in review. Claims of abandoned work are set to `released` by the owner or the sync session.
- Format:

```
# Claim F04-U12
- Unit: F04:U12 (title from the row)
- Lane: B
- Session / owner: <GitHub login>, <session label>
- Date: 2026-12-09
- Branch: lane-B/F04-U12-issue-create-handler
- Status: claimed | in-review | merged | released
```
- Isolation protocol (four checks before starting, claim first, ownership and capacity rules): `docs/build/claims/README.md`.
- The claim PR changes only its own file. On merge of the work PR, the author sets `Status: merged` and adds the PR link in the same PR or a follow-up docs PR.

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
- generated files: `docs/19-build-order.md`, `docs/build/SEQUENCE.md`, `docs/build/SKIP-LIST.md`, `docs/tools/work-units/work-units.csv` and `work-units.json` (only the sync session regenerates them, and only when rows or counts changed);
- the catalogs snapshot (`catalogs-snapshot`): lane A syncs it;
- allow and baseline files (lint baselines, dependency allow lists, license allow lists), except through the lane's own per-lane rows or a unit that names them;
- root `HANDOFF.md`, `TODO.md`, `ROADMAP.md`, `docs/features/DECISIONS-ANSWERED.md` (use the per-lane files);
- another lane's feature doc, migration module or package.

If a change to a shared file is needed, put an entry in your lane `DECISIONS.md` and let the sync session or lane A do it.

## 8. Per-lane logs
`docs/build/lanes/<A..F>/HANDOFF.md`, `TODO.md`, `DECISIONS.md` replace the single hot files. Newest entry first, one dated block per PR or decision, with the unit id and PR link. The UI lane logs in `draqen-ui` lane files named in its start prompt, and the sync session links them from here.
Claims live in `docs/build/claims/` (see its README).

## 9. Integration routine (daily or weekly)
One **sync session** (owner or a designated session) runs it:
1. Fetch all three repos; list merged PRs since the last sync.
2. Run `python3 docs/tools/work-units/build.py`; if rows or counts changed, commit the regenerated tables; otherwise revert nondeterministic rewrites.
3. Consolidate lane `HANDOFF.md` entries into the root `HANDOFF.md` current-state block and `ROADMAP.md`; consolidate `TODO.md`.
4. Merge lane `DECISIONS.md` entries into `docs/features/DECISIONS-ANSWERED.md` as the next batch; items marked OWNER go to the owner queue and are never recorded as answered without the owner.
5. Set merged or stale claims to `merged` or `released`; sync the catalogs snapshot request to lane A.
6. Report: main heads, open PRs, blocked units, remaining days per lane.

## 10. Review and merge
- Author opens one PR for one unit with the PR template. A different session or person reviews the diff against the unit row's acceptance column and the hygiene checklist, and writes a verdict naming the commit.
- Fix findings with new commits; the reviewer re-reviews the new head.
- Merge only when CI is green and the verdict is approve for the current head. Never invent an owner approval; if the unit needs one, the PR stays open.
- If Actions does not start, push one empty commit. If CI finds something local runs missed, fix it, do not weaken the check.
- Merge method follows the repo setting; delete the branch after merge.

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

UI lane rules after PR 3: a feature declares its **routes, navItems, i18n namespace and reducer only inside its own feature folder**, through `defineFeature`. No feature edits the router, store, nav, or locale files directly; the generator picks features up. Shared shell files belong to the shell owner (lane F, F26).

**UI stack (ADR-016).** Components are React Aria Components with plain CSS per component (`Component.css`, `dq-` classes, `@layer`) and `--dq-*` tokens. No Tailwind, MUI, Radix or CSS-in-JS. Code is plain JavaScript + JSDoc, React 19, one feature folder per feature (via `defineFeature`), imports of UI only through `@/ui-kit`. Pin the React Aria versions; do not add a dependency over 5 KB gz without a size note. Native apps (Capacitor, Tauri) wrap the standalone build later.

**Mount mode and device tests (ADR-016 section 5).** One mount mode per page; follow the ADR for styles. Owner-queue manual device tests, not run by the lane: real iOS WKWebView 16.4 to 18 (keyboard, viewport, fixed overlays, focus, scroll lock, CJK IME); Android WebView old and current (Gboard, autofill); password managers; Tauri on WKWebView, WebView2, WebKitGTK; VoiceOver and TalkBack with a shadow root; a host page with CSP and `all: unset` on `*`.

## 12. Machine setup (new machine or teammate)
- **Identity:** your own GitHub account, added as collaborator on the three repos, or a fine-grained token scoped to those three repositories only (contents, pull requests, workflows as needed). Never share or paste tokens; never reuse someone else's login or commit identity. Commit with your GitHub noreply address.
- **Model credentials:** your own. Do not copy another person's configuration.
- **Toolchain:** versions are pinned in each repo (`.tool-versions`, `go.mod`, the lockfile and CI files). Install exactly those: Go, Node, Python 3, golangci-lint v2.15, git, gh. Docker through Docker Desktop or colima for database tests.
- **Scratch:** one directory under the system temp dir per session, name prefix `dq-<lane>-<session>-`; set `GOCACHE`, `GOMODCACHE`, `TMPDIR` inside it; delete at the end and note free disk.
- **Docker:** own name prefix; remove by exact name with `docker rm -f -v`; never prune.
- **Capacity:** a 10-core, 16 GB machine supports about 3 to 4 heavy lanes at once (`go test -p 4`, database tests `-p 1`). More lanes: add machines, not parallelism per machine.
- **Layout:** clone each repo fresh into your working root (`<DRAQEN_ROOT>`); worktrees per branch are fine.

## 13. Start prompts
Paste one per session; replace `<lane>` details as noted.

- **Lane A:** "You are lane A (platform, infra, SDKs, billing: F00, F25, F27, F28) on the Draqen repos. Read CLAUDE.md and docs/build/PARALLEL-LANES.md, then docs/build/lanes/A/. F00 is the critical path: take the next READY F00 unit, claim it, build one unit per PR, request an independent review, merge only on green CI. You alone touch db/migrations/platform and sync the catalogs snapshot. Use migration hours 00 to 03."
- **Lane B:** "You are lane B (identity and issues core: F01 to F05). Read CLAUDE.md, PARALLEL-LANES.md and docs/build/lanes/B/. Claim the next READY unit in F01 to F05, one unit per PR, independent review, green CI before merge. Migration hours 04 to 07, only in your modules."
- **Lane C:** "You are lane C (workflow, views, triage, cycles: F06 to F09, F11). Read CLAUDE.md, PARALLEL-LANES.md and docs/build/lanes/C/. Claim the next READY unit, one unit per PR, independent review, green CI before merge. Migration hours 08 to 11."
- **Lane D:** "You are lane D (planning, documents, knowledge base, customers: F10, F12, F13, F14). Read CLAUDE.md, PARALLEL-LANES.md and docs/build/lanes/D/. Claim the next READY unit, one unit per PR, independent review, green CI before merge. Migration hours 12 to 15."
- **Lane E:** "You are lane E (desk, automation, integrations: F15 to F20). Read CLAUDE.md, PARALLEL-LANES.md and docs/build/lanes/E/. Claim the next READY unit, one unit per PR, independent review, green CI before merge. Migration hours 16 to 19."
- **Lane F:** "You are lane F (data, analytics, UI shell, translation: F21 to F24, F26, F29). Read CLAUDE.md, PARALLEL-LANES.md and docs/build/lanes/F/. Claim the next READY unit, one unit per PR, independent review, green CI before merge. Migration hours 20 to 23. F26 shell files are shared with the UI lane: coordinate through the claim."
- **UI lane:** "You are the UI lane in draqen-ui. Read CLAUDE.md and PARALLEL-LANES.md section 11. Build the base PRs 1 to 12 in order, one per PR. After the feature registry (PR 3) lands, feature UI work goes only in its own feature folder (routes, navItems, i18n namespace, reducer). Independent review per PR, green CI before merge."
- **Sync session:** "You are the sync session. Follow PARALLEL-LANES.md section 9. Never record an owner decision that the owner has not given."
