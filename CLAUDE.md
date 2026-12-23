# CLAUDE.md: rules for agents working on Draqen

This file is the source of truth for coding agents. `AGENTS.md` is a symlink to it (CI checks this). Keep it short; details live in the linked files.

## What Draqen is
Draqen is a Linear-style issue tracker with a support desk, knowledge base, customers, automation, integrations and analytics. Backend in Go (PostgreSQL), UI as a web component (`<draqen-app>`), local-first sync. All repositories are public. Scope, numbers and decisions are in this repo.

## UI stack (ADR-016)
React 19, plain JS + JSDoc (no TypeScript), Redux Toolkit + own sync engine (ADR-012), own router, feature registry.
Components: React Aria Components + plain CSS per component and `--dq-*` tokens. No Tailwind, MUI, Radix or CSS-in-JS. Native route: PWA, then Capacitor and Tauri 2.

## Repo map (three repositories, lanes inside each)
| Repo | Content |
|---|---|
| `draqen-docs` (this repo) | specs, feature docs `docs/features/F00..F34`, decisions, work-unit tables, build process |
| `draqen-api` | Go backend, migrations, CDK deploy, SDKs, CLI |
| `draqen-ui` | web UI and mock server |

There are no sibling repositories. Parallel work happens as lanes (A to F, plus a UI lane) inside these three repos.

## Team
Who owns which lane (Michael, Britani, Chanel, Simon, Alan, Denis, Taylor, Manish) and the machine layout: `docs/build/PARALLEL-LANES.md` section 2a.

## Read first
0. `docs/build/CEO-BOARD.md` (lane table, owner-question queue, owner decisions, main-CI watch list).
1. `docs/build/PARALLEL-LANES.md` (lane map, claims, migrations, shared files, machine setup, start prompts).
2. `HANDOFF.md` (state) and your lane files `docs/build/lanes/<lane>/{HANDOFF,TODO,DECISIONS}.md`.
3. `docs/tools/work-units/work-units.csv` (unit rows) and the feature doc of your unit (`docs/features/Fnn-*.md`, section 10).
4. `docs/features/DECISIONS-ANSWERED.md` for owner decisions.

## Rules
- One unit per PR. Read the unit ROW (CSV or feature doc section 10) first: notes and handoffs may misname units.
- Claim the unit before starting (`docs/build/claims/<unit-id>.md`, a tiny docs PR). Branch: `lane-X/<unit-id>-<slug>`.
- Every PR gets an independent review (a different agent session than the author's) with a written verdict.
- Merge only on green CI. Never merge your own PR without the review verdict and the owner's merge rule.
- Never invent owner approvals. Anything that changes a count, size, scope or decision goes to the owner queue (lane `DECISIONS.md`, marked OWNER), not into code or tables.
- Contract permissions: list all atoms in `x-permissions` and set `x-permissions-mode: any|all` (default `all`) with two or more; `[none]` for public operations, `[authenticated]` for any signed-in user (`docs/build/PARALLEL-LANES.md` section 10).
- Do not change unit counts or rows (1,259 units, 1,468.0 session-days) unless the owner decided it in `DECISIONS-ANSWERED.md`.
- Stay in your lane's paths and migration modules. Do not edit shared or generated files (see PARALLEL-LANES.md section 7).
- Write new handoff, todo and decision entries to your lane files, not to the root `HANDOFF.md`, `TODO.md`, `ROADMAP.md` or `DECISIONS-ANSWERED.md`. Michael consolidates them (docs sync).

## Default-and-switch (B93, Dec 23 2026; details: PARALLEL-LANES.md section 16)
- A question with a recommended option is not asked: build the recommended option. Record it as "Michael's call, derived from B93, not a fresh owner answer".
- The alternative goes behind an admin setting (registered, default = recommended value, tests for both values, audit entry on change, never weakens a security or tenancy rule). Limits are settings, not hard-coded.
- A big alternative (about 2 days or more) is a stub plus a row in `docs/build/PENDING-ALTERNATIVES.md` (progress %, hours; estimates, not work-units). Do not ask about pending items.
- Still ask the owner: prices, plan limits, counts or the work estimate; security, privacy, legal, licence, compliance and irreversible data rules; customer-visible promises; spending, accounts, secrets; no clear recommendation or lane and reviewer disagree.

## Testing guide (CI selects tests; details in `docs/build/PARALLEL-LANES.md` section 14)
- Design: `docs/build/CI-IMPACT-AND-SCHEDULED-FULL.md`. A PR runs only the tests its change can affect (changed packages plus reverse dependents; `contract/` runs contract, routes and tools/contract tests; `db/migrations` runs all dbtest shards; markdown only runs lint). Shared infra and any path or error the selector does not know run FULL. The selector is computed by CI (`tools/ci/impact`), not by flags you set.
- Never hand-skip a test (`t.Skip`, workflow `-run` filters, removed jobs) to get green. Required check names stay stable and a skipped suite reports success.
- A new top-level directory needs a rule in `tools/ci/impact` in the same PR. When you touch shared behaviour the import graph cannot see, add the label `ci:full` (or `[ci full]` in the title); `workflow_dispatch` with `full: true` runs everything on any ref.
- A full pipeline runs on `main` twice a day (03:00 and 18:00 UTC) and is report-only: it never gates a merge. If it fails it opens or updates the issue `Scheduled full pipeline failing` with the suspect commits. A red scheduled run is everyone's problem; the owner asks a session to look.

## Docs-currency rule (details: PARALLEL-LANES.md section 15)
- Every PR that changes behaviour, a convention or a decision updates the doc that owns it, or its claim says why not.
- Michael's docs sync (docs-only subagent) lists decisions that lack doc text and fixes stale sections (without changing unit counts or rows).
- Every owner decision is recorded with its date, where it applies and the PR that implemented it, in `docs/features/DECISIONS-ANSWERED.md` (or the lane `DECISIONS.md` first).
- Finding things: `python3 docs/tools/find/find.py where <words>`; deterministic, no LLM (`docs/tools/find/SKILL.md`). Subcommands `unit`, `atom`, `rule`, `decision`, `table`, `owner`, `claim`, `grep`.

## Public-repo hygiene
No secrets, tokens, employer or customer names, cloud account ids, private hostnames or absolute local paths. Write `<DRAQEN_ROOT>` for the checkout root. Test fixtures that look like secrets are assembled at run time (gitleaks flags literals).

## Identity
Every team member runs under the single GitHub account `manish96170` (owner decision), with the commit identity `Manish Sharma <30901306+manish96170@users.noreply.github.com>`. Set it in the repo's local git config before the first commit. Your name goes in the claim `Session:` field and the PR body. Never use another GitHub login, and never commit an employer email address. Check with `git log --format='%ae %ce'` before pushing. Set the repo-local identity before the first commit and verify it with `git config user.email`; CI now rejects PRs with commits under any other email.

## Scratch, disk and docker hygiene
- Use your own scratch directory `$TMPDIR/opencode/draqen/<name>/` (your lowercase team name). Per agent: `GOCACHE`, `GOMODCACHE`, `TMPDIR` inside it. Delete it at the end and report free disk.
- Docker: create containers, networks and volumes with your own name prefix. Remove by exact name with `docker rm -f -v <name>`. Never run `prune` (it removes other people's state).
- Clone fresh for verification; do not reuse another person's working tree.

## CPU and load
`go test -p 4 ./...`; database tests `-p 1`. No stress loops, no `-count=N` flaky hunts on a shared machine. About 3 to 4 heavy lanes fit on a 10-core, 16 GB machine.

## CI quirks learned
- GitHub Actions sometimes does not start on a push: push one empty commit (`git commit --allow-empty`).
- gitleaks flags fake secrets in tests: build the string at run time.
- golangci-lint, gosec and staticcheck findings appear only in CI. Run golangci-lint v2.15 locally before pushing.
- Migration timestamps must be real `YYYYMMDDHHMMSS` values: HH < 24, MM < 60, SS < 60. Use your lane's hour band (PARALLEL-LANES.md section 6).
- Red main lesson (Dec 10 2026): two contract PRs merged without rebasing defined the same schema in different fragments and main went red. Before merging any contract or migration PR, merge current `origin/main` into the branch and re-run `dq contract merge --check`, migrationlint and the fragment tests on the merged tree; a green CI on a stale base proves nothing. After each merge check main's fast jobs (`contract`, `unit`, `generate-and-lint`) and tell the lane when main is red.
- Repo lints (api): file names `module_*` / `service_*`, files at most 150 code lines, functions at most 60 lines.

## Docs hygiene
- Run `python3 docs/tools/work-units/build.py` after touching feature docs section 10. Expect `problems=0`.
- `build.py` rewrites `docs/19-build-order.md`, `work-units.csv` and `work-units.json` in a nondeterministic order. Commit them only when rows or counts changed; otherwise `git checkout` them.
- `__pycache__/` is ignored; never commit it.
- Use hyphens, not em dashes, in resource names and descriptions.

## PR checklist
Unit id and claim link; acceptance mapped to tests; CI green; review verdict; hygiene (no secrets, no local paths, own identity); lane log updated.

## Code intelligence (GitNexus, Phase A, advisory)
- GitNexus is advisory: callers, execution flows and file-import blast radius for Go and JS. It never decides which tests run.
- It does not see SQL, YAML, contract or build-tag couplings. Those stay with `tools/ci/impact` and the CI selector.
- Index only in your own worktree or clone, never in the shared main checkout. The index (`.gitnexus/`) is local and never committed.
- (Re)index with: `gitnexus clean --force && gitnexus analyze --index-only`. Re-index fresh after the commit changes; incremental re-index across commits gave wrong results.
- Never run plain `gitnexus analyze`: it rewrites CLAUDE.md/AGENTS.md and creates `.claude/skills`.
- Before deleting a worktree run `gitnexus clean --force` to drop its registry entry.
- Do NOT write index statistics or counts (nodes, edges, symbols, flows, clusters, sizes, timings) into CLAUDE.md, docs or PR text as facts: they differ per developer machine, branch and moment. Query the live index instead.
