# Draqen Stage 1: implementation readiness and feature coverage review (dated report, Dec 4 2026)

Status: review deliverable, documentation only. Review date Dec 4 2026. Nothing in this file is an owner decision. No production code, migration, contract, work unit, build script or release placement was changed. This report consolidates the readiness pass over `IMPLEMENTATION-READINESS.md` (IR), `FEATURE-COVERAGE.md` (FC), `DECISION-REGISTER.md` (DR), `PRODUCT-REVIEW.md`, `REVIEW-FIXES.md` (RF) and `features/DECISIONS-ANSWERED.md` (ANS), and records the corrections made in the same change (RF section 11). Review round 1 of this change (independent review findings ROR-01 to ROR-10) corrected the class 1 list, the U23 dependency description, the R-33 wording and other items; see RF section 12 and Appendix A.

Decisions this report preserves (and does not weaken): Draqen combines Linear's speed, usability, keyboard model and developer experience with Jira's configuration, workflows, permissions, planning and administration; approved scope is not weakened to simplify implementation; time tracking has five long-term layers (L1 keeps its specification and first-release placement; L2 to L5 requirements, sequence, entitlement and release placement are undecided and not in the first release by assumption); internal request parity (intake, forms and templates, triage, routing, prioritisation, assignment, responsibility rotation, appropriate external on-call integrations) is approved in scope with its detailed design open; a separate full native ITSM product is not approved (incident, problem and change management, CMDB, IT asset management, a full service catalogue and an enterprise on-call or alerting platform are explicit non-goals at this stage, the owner may revisit); the customer-facing service desk is a separate committed capability; existing release deferrals are unchanged; mock behaviour is not production evidence; proposals are not approved decisions.

Labels used in every table: **CF** Confirmed fact (read in a named source or reproduced by a command), **DC** Derived conclusion (computed or inferred; method stated), **PA** Proposal awaiting owner approval (not a decision), **UV** Unverified. Section 10 spells the four classes out in full for each finding.

## 1. Executive verdict

**Verdict: not ready for broad implementation. A limited, named start is possible under conditions (derived conclusion); whether to start is the owner's decision.**

1. **No runnable platform (CF).** 60 of 1,230 counted units (60.5 of 1,435.0 session-days, 4.2 percent) are merged, all of them platform-kit units of F00 plus F27-I47. The five `cmd/*/main.go` files are empty, and the config engine (U21), bootstrap (U23), adapters (U15) and binaries (U24) are not built. No process can run, so nothing can be integrated, deployed or tested end to end.
2. **Feature modules have no production surface (CF).** 58 module directories hold only `doc.go` and `ports.go`. 30 of 34 contract YAML files are placeholders, no merged OpenAPI document exists, the paste check is "not run" for every fragment, 16 migration files exist (all platform), and the production UI repository is a scaffold with four one-line JavaScript stubs.
3. **Only 16 of the 1,170 remaining counted units can start now (DC; 12 without a caveat; the four caveated units start only after the confirmation named for each in section 5, condition 5)**; 393 wait on an owner decision (302 of them only on the UI coding go, which has no register id), 115 lack a foundational specification (108 because no unit owns the base migration sets of data-model 01 to 06), and 646 wait on a prerequisite chain (class 2: 134 or fewer in 2a, 512 or more in 2b, see section 4.2). The 16 are re-derived by the script of Appendix A. Twenty units that the first draft listed as startable are held by their own batch plan until the contract merge tool F28-U01 is merged and the contract naming rule is confirmed (or by the open F01/F02 gate); they are class 2b (section 5). The class 2a, 2b, 3 and 4 counts are estimates that cannot be reproduced from retained inputs (UV, Appendix A).
4. **The "124 hard-ready units" figure is an edge count, not readiness (CF, IR 4.3).** It recomputes as 123 (122 without the Wave 0 spike unit) and 119 when soft edges are also required; the earlier 124 and 120 are historical; the difference of one is F27-I45, whose dependency F27-I22 is not merged (section 2.4).
5. **The evidence base is current (CF).** No head moved during this review; findings about code were verified at `draqen-api` `45c7ddf`, `draqen-ui` `baadc5ac` and `draqen-mock-ui` `5449a71`; the owner's local checkouts are stale and were not used.
6. **Scope is intact (CF).** No unit or feature document implements an explicit ITSM non-goal; no unit implements time tracking beyond L1; nothing planned was removed; the mock is not cited as acceptance by any unit.
7. **Conditions for a limited start (PA). Two starts are distinguished.** **A. Platform-only start** (the class 1 units of section 5.1, none of which is a UI unit): it does not need the UI coding go. It needs a fresh `origin/main`, no open decision tied to the unit, and for the four caveated units the confirmation of section 5, condition 5 (for F00-U27: the owner or coordinator confirms its order against F28-U01, or F28-U01 has merged); it must not start UI implementation. **B. Production UI start:** it needs the owner's UI coding go and its recorded conditions (HANDOFF 3, TODO 2; the go has no register id yet, G5), platform readiness for what the UI units consume (contract, shell, sync engine) and the other existing gates. Neither start is granted by this report. For the wider limited start beyond the class 1 units: the owner states the F01/F02 gate once, answers PD-API-1 and SKIP-LIST O11 and confirms the contract naming rule (so that F28-U01 and the contract units behind it can start), answers the batch 8 questions (including the U15 Floci split), names the owner of each base migration set, and decides what "ready" means (section 12, G1 to G17; the proposal does not say which subset is the minimum for a limited start, the owner chooses). Without those, a start would run into the blockers of section 3 within the first units.

## 2. Verified repository baselines

Heads re-read with `git ls-remote https://github.com/manish96170/<repo>.git refs/heads/main` on Dec 4 2026 at 21:05 IST (the Part E pass read the same values at 20:46 IST). **No head moved between the two reads, and none moved during the review**, so no finding predates a newer head.

### 2.1 Table of baselines

| Repository | Current main commit | Checked | Local checkout current? | Evidence |
|---|---|---|---|---|
| `draqen-docs` | `33fc5b96` (merge of PR #7) | Dec 4 2026 21:05 IST | Yes: the review branch `docs/stage1-implementation-readiness-review` starts from this commit | `git ls-remote`; `git log` of the worktree |
| `draqen-api` | `45c7ddf2` (short `45c7ddf`; merge of PR #61, U102) | Dec 4 2026 21:05 IST | No: the owner's checkout is stale (`b093f51`, as recorded in the brief; not re-inspected here, UV). All verdicts read a fresh shallow clone of `origin/main`. | `git ls-remote`; fresh clone `HEAD` = `45c7ddf`; `git log 45c7ddf..origin/main` empty (Part B) |
| `draqen-ui` | `baadc5ac` | Dec 4 2026 21:05 IST | No: stale (`fda68bf` with uncommitted changes, as recorded in the brief; not inspected, UV) | `git ls-remote`; fresh clone `HEAD` = `baadc5a` |
| `draqen-mock-ui` | `5449a713` | Dec 4 2026 21:05 IST | No: stale (`2467ace`, as recorded in the brief; not inspected, UV) | `git ls-remote`; fresh clone `HEAD` = `5449a71` |

### 2.2 Reviewed, evidence and historical references

| Role | Reference | Use in this report |
|---|---|---|
| Docs commit reviewed | `draqen-docs` `33fc5b96` plus this change set | All specification, register and plan statements |
| API evidence | `draqen-api` `45c7ddf` (Dec 4 2026 13:50 IST) | Code state, CI, contract folder, migrations, counts (re-counted in section 2.4) |
| UI evidence | `draqen-ui` `baadc5ac` | Production UI state (section 8) |
| Mock evidence | `draqen-mock-ui` `5449a71` | Look-and-feel evidence only; never production evidence |
| Historical (snapshot, kept as evidence of the finding that cites it) | `draqen-docs` `ff948c2` (docs at Stage 1 start; `file:line` baselines of the first review pass); `draqen-api` `2e7bebb5` (batch 8 docs sync; the code moved on by PR #61); `b093f51`, `fda68bf`, `2467ace` (stale local checkouts) | Not used for any verdict |

### 2.3 What is reverified and what is a snapshot

| Finding family | Status | Class |
|---|---|---|
| Heads of the four repositories | Reverified at 21:05 IST | CF |
| 67 pull requests merged, none open; 59 of 96 F00 units plus F27-I47 merged; 60.5 of 1,435.0 days; 16 migration files; 34 contract YAML files; `go.mod` dependencies; critical path 22.0 days (15 units) | Reproduced by Part B at `45c7ddf` (the unit-to-PR mapping is DC) | CF / DC |
| Go and test file counts; UI file counts; mock page count | Re-counted in this pass on fresh clones (section 2.4) | CF |
| CI behaviour, branch protection, deployment gate, S4 step 12 conflict, Neon state | Read by Part B at `45c7ddf` the same day; the repository-API facts (branch protection, run state) are a snapshot of Dec 4 2026 and may change without a commit | CF (snapshot) |
| Review rounds, merge latencies, merged-set mapping from PR titles | Derived by Part C from commit subjects and API timestamps; not re-read in full | DC |
| Mock field-level fidelity | `MOCK-DOCS-ALIGNMENT.md` (earlier reading); not repeated | UV for this pass |
| Contents of the owner's stale local checkouts | Not inspected | UV |

### 2.4 Number reconciliation (where the parts disagreed, what was verified)

| Figure | Parts said | Verified in this pass (fresh clone or script) | Number that holds | Class |
|---|---|---|---|---|
| Non-test Go files | IR 572; Part B 572 under `internal/`, 754 repository-wide | `internal/` 572; whole repository excluding `testdata/` 754 | **572 is correct only under `internal/`; 754 is the repository total.** IR 1.1 corrected (R-26) | CF |
| Test files | 696 | 696 `_test.go` | 696 | CF |
| `func Test` lines | about 1,730; Part B 1,733 | 1,733 | 1,733 | CF |
| `dbtest` files | IR 227; Part B 226 by name (278 by tag) | 226 test files with `dbtest` in the file name; 280 files carry a `//go:build ...dbtest` line (my grep; Part B counted 278, not reconciled, UV) | **226 by file name** (IR corrected); the tag count is 278 to 280 depending on the pattern | CF / UV |
| UI files | IR 101 "all README or `.gitkeep`"; FC "4 JavaScript files" | 151 tracked files; `src/` 101 tracked files = 97 README or `.gitkeep` + 4 JavaScript stubs (`src/main.js`, `src/features/index.js`, `src/platform/index.js`, `src/ui-kit/index.js`); 12 JavaScript-extension files repository-wide; `src/features/` holds 66 feature directories plus `index.js` | **Both were partly right: 101 files under `src/`, of which 4 are JavaScript, 97 are README or `.gitkeep`.** IR A-26 and FC 1.4 corrected (R-25, R-28) | CF |
| Mock route pages | 101 (Part D) | 101 `page.jsx` files tracked at `5449a71` | 101 (114 inventory rows are a docs figure, not re-counted) | CF |
| Hard-ready (dependency edges satisfied) | IR 124; Part C 122 (123 with the spike); Part B 123 | Review round 1 recomputed the rule from `work-units.json` with the merged set read from the merge commits of `draqen-api` `45c7ddf` (59 F00 units + F27-I47; Appendix A): 123 including the Wave 0 spike unit F12-U00 (122 without it); 119 when soft edges must also be merged | **123 (122 excluding the spike); 119 with soft edges.** IR's 124 and 120 were one too high: its table listed F27-I45, whose dependency F27-I22 is unmerged. IR 4.3 now leads with 123 and 119 (R-29). Whatever the number, it is an edge count, not readiness | DC |
| Contract files | 34 YAML | 34 `contract/*.yaml`; 3 real (`_base`, `common`, `platform`), `breaking-allow` is 99 bytes, 30 placeholders | 34 | CF |
| FC classification totals | 243 rows; 107/50/243/153 | Read-only recount (section 9.3) | 107 Owner-approved, 50 Missing specification, 243 classified rows, 153 code-state rows | CF |

## 3. Top blockers ranked by severity

Severity ranks how much of the plan a blocker holds and how early it bites. Every "smallest action" is a **PA** (proposal awaiting owner approval); none is a decision. "Evidence that clears it" is the observable state that would let a later review mark the blocker closed.

### 3.1 Top 10

| Rank | Blocker | Finding | Smallest action that clears it (PA) | Exact evidence that would clear it | Class |
|---|---|---|---|---|---|
| 1 | The platform cannot run | U15, U21, U23, U24 are not built; `cmd/*/main.go` empty; `config`, `bootstrap`, `queue.NewSQS` panic with "not implemented". Direct script reach is 16 units (17.0 days); the broader gate on F01/F02 is owner policy B39-11. | Build U21 (pure Go plus the database test container) and the pure-Go part of U15 in parallel, then U23, then U24 | Merged PRs with the acceptance tests of the F00 rows green; `cmd/server` starts with fake config; `Build(Profile{API})` test passes | CF (state); DC (sequence); PA (action) |
| 2 | No unit owns the base migration sets of data-model 01 to 06 | 115 class 4 units; 108 cite "01 migrations" and similar in free text; identity `0001..0018`, issues `001..011/013/014`, planning, service-desk 1 to 13 have no owner; with hard dependents 683 units sit behind a class 4 root. `db/migrations/` holds 16 platform files only. | Owner names the unit (or the feature) that owns each base migration set; and maps "database-only parts of F01 and F02" to unit ids | Unit rows (or a recorded owner answer) naming each set; first such migration merged under `db/migrations/<module>/` | DC (unit mapping UV: not every F-doc read in full); PA |
| 3 | The owner's UI coding go has no register id | `HANDOFF.md` 3 and `TODO.md` 2 state it; DR does not. 302 units wait only on it; 359 with dependents (447.0 days). Sensitivity run of the first draft: without it class 1 grew from 36 to 40 (the four added units are not listed in retained inputs and were not re-checked against the contract gate, UV). | Register the go as a decision with an id and its conditions (owner decision; this report does not answer it) | DR row with an id; ANS batch row; HANDOFF and TODO point to it | CF (absence of id); DC (counts); PA |
| 4 | AWS sandbox ceiling not approved; no CDK app or harness | PD-INF-1 (USD 98 proposal) not approved; no AWS resource exists; S4, S6, S9, S10 and the real-AWS parts of S2/S2b not run. Gates 36 units directly, 103 with dependents (125.0 days). | Owner decision after `cdk diff` and the cost estimate; the local parts of S9 and S10 (Docker or Floci, no cost) can be run first | Owner approval record; `S4-report.md`, S6, S9, S10 reports under `docs/spikes/reports/` | CF; PA |
| 5 | The contract chain is not built | No merge tool and no `contract/openapi.yaml` (F28-U01, 1.0 day, edges satisfied, gated by PD-API-1 and SKIP-LIST O11); `PASTE-LOG.md` "not run" for all five ordered fragments; 30 placeholders; 8 fragments named by units do not exist. F28-U01 unblocks 45 downstream units (51.0 days); in addition the batch plans start the contract and mock units of F02 to F25 only after F28-U01 is merged and the contract naming rule is confirmed (`WAVE1-BATCH4.md` 43 to 44, `WAVE1-BATCH6.md` 44, `WAVE1-BATCH7.md` 43), which holds 20 units of the first draft's class 1 (section 5). | Owner answers PD-API-1 (X5, X6, X8, X10) and SKIP-LIST O11 (F00-U74 normalisation); then build F28-U01 | `tools/contract/` merged; generated `contract/openapi.yaml`; PASTE-LOG rows with switch date and commit; green paste check (F28-U39) | CF; PA |
| 6 | Two open gate conflicts around U23 | F01/F02 start gate: B39-11 (U20, U21, U23) against `WAVE1-BATCH7.md` section 2 (adds U15, U24) and `ROADMAP.md` 3 (IR K-05, RF Q-29, C-110). U15's Floci smoke (batch 8 question 3, PD-KIT-4, RF Q-28) has no recorded answer. In `work-units.json` U23 has `deps_raw` `U05,U08,U10..U22` and both `F00:U15` and `F00:U21` are hard dependencies (no soft dependencies); neither U15 nor U21 is merged, so U23 cannot start until both merge or the owner changes the plan. | Owner states the gate once as unit ids and answers batch 8 question 3 | ANS rows for both answers; docs aligned; U15 acceptance split or Floci recorded as a documented skip | CF; PA |
| 7 | Tenancy runtime and ADR-013/014 undecided, S9 not run | U43 to U54 and F25-U45 to U55 are gated by S9 (no report) and PD-INF-3; U48 and U52 were merged under the same gate (K-04); ADR-013 and ADR-014 are Proposed while built-against code is merged (K-03). The single-database pool tier of F01 to F06 does not need U43 to U54. | Owner answers PD-INF-3 separately from PD-INF-1; run the local part of S9 | `S9-report.md` (H1 to H13); ADR status lines changed by the owner | CF; PA |
| 8 | CI gives less assurance than it reads | No required status checks on `main` (protection exists: pull request required, 0 approvals, `enforce_admins` false); `ci / integration-postgres` runs `-tags=integration` and no test uses that tag (the real database gate is `platform-checks / dbtest`); `dq gen --check` runs against an empty `main()` and passes vacuously; oasdiff, size budgets, SBOM, Floci, e2e, cdk-synth and deploy bodies are `echo TODO`; `deploy-dev` waits on approval | Owner enables the two `platform-checks` contexts as required; owner approves a CI change for the two vacuous jobs (PD-INF-7) | `gh api repos/<owner>/draqen-api/branches/main/protection` shows `required_status_checks` with the two contexts; the integration job uses the `dbtest` tag or is removed; `dq gen --check` fails on drift | CF (snapshot of Dec 4); PA |
| 9 | Neon default is unverified and its record conflicts | HANDOFF 3.4 says "S4 step 12 passed" (Nov 26); SKIP-LIST 3 and WAVE1-BATCH8 (Dec 3 and 4) say unverified; `docs/spikes/reports/` holds no S4 report. U60 is held. Neon keys, pooler behaviour, DR and prices UV. Neon is the default `dbAccess`. | Owner provides the keys in the session environment (PD-INF-2) and the S4 Neon arm is run, or the two-pool fallback is decided | `S4-report.md` including step 12; HANDOFF, SKIP-LIST and batch 8 reconciled | CF (conflict); UV (result); PA |
| 10 | The production UI is a scaffold with failing CI | `draqen-ui` `baadc5a`: four stubs, no `package-lock.json`, `npm run lint` fails on prettier (17 files in a scratch run on Node 26, pinned 22.12.0; CI cause UV, log expired), no tests (`npm test` exits 1), empty build chunk, size-limit config not read. First unit F26-U01 has no hard dependency and is class 3 (UI go). | After the UI go (blocker 3), fix lockfile, lint, test and size config inside F26-U01 | Green `lint`, `unit`, `build` and `size` jobs on `origin/main` of `draqen-ui`; lockfile committed | CF (state); DC (cause); PA |

### 3.2 The rest (ranked after the top 10)

| Rank | Blocker | Finding | Smallest action that clears it (PA) | Exact evidence that would clear it | Class |
|---|---|---|---|---|---|
| 11 | Batch 8 approvals unrecorded (PD-KIT-4) | Seven of twelve planned units merged; five questions have no recorded answer; U61, U67, U69, U71, U101 (and 25 units behind) wait | Owner records the five answers | ANS rows | CF; PA |
| 12 | "Ready" is undefined for feature docs | `18-parallel-build-plan.md` requires a `reviewed` doc, merged contract fragment, fixtures and CI; no F-doc says `reviewed` (statuses range from "ready to build" to "draft"). Class 1 does not test this rule. | Owner defines `reviewed` and records each feature's review state (DR-01 to DR-11 proposed in IR 7) | A definition in `18-parallel-build-plan.md`; status lines | CF; PA |
| 13 | Internal requests: capability approved, design missing | Q-ITSM-1..8 open (object model, intake and plan, F09 rotation against Linear, forms and templates, on-call providers, SLA/customers/CSAT, alert intake, public status page); no unit; F20 and `ui/admin-integrations.md` assumed "Asks is covered by intake" (notes added, R-30, R-31) | Owner answers Q-ITSM-1 and Q-ITSM-2 first; a specification then follows | ANS rows; a feature document or sections owning the model | CF; PA |
| 14 | Time tracking L2 to L5 undecided | Q-TT-1..12 open (owning documents, release, approval before billing, entitlements, timer rules, periods, locked periods, rates, leave source, L1 gaps, customer statements, payroll); no unit; L1 specified and placed | Owner answers Q-TT-1, Q-TT-2 and Q-TT-4 first (documents, release, entitlements) | ANS rows; L2 to L5 documents | CF; PA |
| 15 | SCIM has no owner | Catalogue A5, plan row (Enterprise), atom `scim.manage`, entitlement `scim`, data-model columns exist; no feature, contract or unit; F19 wording read as non-goal (clarified, R-32) | Owner names the owning document and release (RF Q-09) | A feature section or unit rows | CF; PA |
| 16 | Units marked post-launch but counted | F27-I55 (GCP Pub/Sub, "post-launch"), F27-I57 (OCI Queue, "post-launch, service unverified"), F22-U-34 (Splunk and syslog sinks, "right after launch"), F04-U39 ("fast-follow operations") are counted; the skip set follows slice tags only | Owner says whether these four are first release; the plan is not retagged by this review | ANS row; SKIP-LIST held-back list | CF; PA |
| 17 | F21 outbound code path counted while its gate is deferred | F21-U16 to U19 and U26 (slice c) contain outbound writes; U32 (force one-way) is `after` (RF Q-11, C-105) | Owner answers Q-11 | ANS row | CF; PA |
| 18 | F05-U10 acceptance assumes ancestor rollups | RULE-53 (ancestor rollups) against `data-model/02` 3.6b (`rollup_*` stay 0 at launch); FC T21 conflict unresolved | Owner answers the T21 timing (Q-TT-10) | ANS row | CF; PA |
| 19 | Security and audit residuals | U64 hourly seal tick has no scheduler until U23 and U24; U66 forged context bumps an epoch by +1; `definerlint` is a text scanner; F00-U104 is named only in `WAVE1-BATCH8.md`, not a numbered unit; 17 U29 per-table exemptions unverified (PD-SEC-4); `gitleaks` licence UV | Owner answers PD-SEC-3, PD-SEC-4, PD-SEC-5; owner decides whether to number F00-U104 | ANS rows; unit row | CF; UV (gitleaks); PA |
| 20 | AWS SDK dependency for U15 not in the licence audit | `go.mod` has no AWS SDK; `DEPENDENCY-LICENCE-AUDIT.md` has no entry; SDK licence not read here | Owner approves the dependency; audit and notices updated | Audit entry; `go.mod` change reviewed | DC; UV (licence); PA |
| 21 | Contract fragments named by units that do not exist | `addons`, `ban`, `initiatives`, `jobs-admin`, `realtime-config`, `reviews`, `tenancy` (plus `archive`, deferred); F24 and F26 fragments have no authoring unit | Add the names to the planned-fragments list (docs only) after owner agreement; the contract repository is the owner's | List in `docs/12-api-conventions.md` or F28 | CF; PA |
| 22 | ADR statuses | ADR-004, 005, 006, 009, 013, 014 Proposed while code relies on them (PD-INF-4, RF Q-21); ADR-015 status (RF Q-19) | Owner accepts, amends or reopens each | ADR status lines | CF; PA |
| 23 | Legal reviews | PD-LEG-1: ban text, trial-abuse hashing, retention numbers, erasure through backups, OCI terms; gates F01-U34, F25-U31, F25-U35, F25-U36 | Owner schedules counsel review | Review record | CF; PA |
| 24 | Spikes without a node or brief | S11 has no brief (PD-INF-5); S9 and S10 reports absent; S14 to S21 are proposals | Write the S11 brief (documentation) | `S11` brief | CF; PA |
| 25 | Planning text disagrees with the generated path | `SEQUENCE.md` 3 describes a 16-unit F20/F29 path; the generated table shows 15 units via F27, F26, F08; a tie of 22.0 days exists | Docs-only text alignment after the owner approves (G9) | `SEQUENCE.md` matches `build.py` output | CF; PA |
| 26 | Mock and UI specification gaps | `ui/admin-notifications.md` and `ui/admin-billing.md` missing; F16-U24 admin pages, F29 project review settings, login/404/banned screens, multi-parent initiative UI not in the mock (section 8) | Mock gap list and the two missing specifications (RF Q-26) | MOCK-TODO rows; the two spec files | CF; PA |
| 27 | Deferred features without schema sections | Loops, `custom_emojis`, MCP connectors, Google Sheets tokens defined only in unit text; non-blocking | List in the data-model reconciliation | List | DC; PA |

## 4. Practical implementation sequence

### 4.1 Method (DC)

Part C classified the 1,170 counted units that are not merged, by script and in this priority order: **Class 3** if the unit's own state is tied to a named open owner decision (spike gate without report, ADR acceptance, PROPOSAL row text, unrecorded batch 8 approval, a register row naming the unit's topic, or any UI unit under the unregistered UI go); **Class 4** if the dependency text is free text that the script does not schedule (bare data-model references), or the unit needs a contract fragment whose authoring unit is late or absent; **Class 2** if a named hard dependency is not merged or the unit needs an API whose feature fragment is a placeholder (2a: the prerequisite chain contains no class 3 or 4 unit; 2b: it does); **Class 1** otherwise. Class 5 is the 103 deferred units outside the 1,230. Source data: `tools/work-units/work-units.json`, `build/SKIP-LIST.md`, `build/WAVE1-BATCH1..8.md`, `19-build-order.md`, `18-parallel-build-plan.md`, DR, the merged code. Merged set: 59 F00 units + F27-I47 (from PR titles; DC).

**Caveats (UV).** Class 3 and 4 flags come from the register, the skip list and the dependency text, not from reading all 1,170 unit rows; unflagged decisions inside class 1 or 2 units (particularly F20, F29, F07, F01, F24) would move them to class 3. The open "ASK USER" rows of PD-SEC-1 and the PD-PRC plan rows are carried only as caveats. Class 1 does not test the `reviewed` rule (blocker 12). The class 1 test is: every hard and soft dependency in `work-units.json` is merged, no open register decision names the unit, no foundational specification is missing, no API fragment is needed, and **no batch plan gates the unit on a named unmerged prerequisite** (for example F28-U01 and the contract naming rule); Appendix A applies the last test to each unit with its quotation.

### 4.2 Counts by class

| Class | Meaning | Units | Session-days |
|---|---|---|---|
| Merged | in `draqen-api` `origin/main` | 60 | 60.5 |
| 1 | Can start now (after the contract-gate correction, Appendix A) | 16 | 12.0 |
| 2a | After a named prerequisite (chain clear of class 3 and 4). **Upper bound, UV**: the first-draft figure; units behind the 20 moved units also leave 2a and the list was not retained | 134 or fewer | 162.0 or less |
| 2b | After a named prerequisite (chain contains class 3 or 4). **Lower bound, UV**: the first-draft 492 plus the 20 units moved from class 1 (F28-U01 is class 3) plus any 2a units behind them | 512 or more | 565.5 or more |
| 3 | Blocked by an owner decision | 393 | 493.5 |
| 4 | Missing specification | 115 | 141.5 |
| Remaining counted (1 to 4) (2a plus 2b is exact: 646 units, 712.5 days; the split between them is not) | | 1,170 | 1,374.5 |
| 5 | Deferred, outside the 1,230 (SKIP-LIST: F30 18, parity later 17, tiers later 14, initiative later 14, initiative attach later 11, F17c and F26c 8, menu later 6, F21 later 6, batch 27 later 5, F05 later 2, F30-linked 2) | 103 | 110.5 |

Reading (DC): 1.4 percent of remaining units can start (16 of 1,170); 33.6 percent are class 3 (302 only on the UI go, 91 on 13 register rows and SKIP-LIST O11); 115 units are class 4, 108 of them for the missing base-migration owner; 683 units sit behind a class 4 root.

### 4.3 Per-feature table (DC)

Columns 1 and 2b are corrected for the 20 contract-gated units (Appendix A). Per feature, the 2a column is the first-draft figure and an upper bound, and 2b a lower bound (UV: the lists were not retained, so units behind the 20 moved units are not moved).

| Feature | Counted | Merged | 1 | 2a | 2b | 3 | 4 | 5 deferred |
|---|---|---|---|---|---|---|---|---|
| F00 | 96 | 59 | 4 | 0 | 8 | 25 | 0 | 0 |
| F01 | 36 | 0 | 0 | 15 | 10 | 9 | 2 | 0 |
| F02 | 37 | 0 | 0 | 1 | 21 | 8 | 7 | 10 |
| F03 | 35 | 0 | 0 | 0 | 16 | 10 | 9 | 1 |
| F04 | 49 | 0 | 1 | 4 | 21 | 18 | 5 | 0 |
| F05 | 32 | 0 | 1 | 2 | 13 | 10 | 6 | 5 |
| F06 | 34 | 0 | 0 | 0 | 16 | 12 | 6 | 0 |
| F07 | 33 | 0 | 0 | 20 | 3 | 10 | 0 | 1 |
| F08 | 43 | 0 | 0 | 1 | 5 | 33 | 4 | 2 |
| F09 | 31 | 0 | 0 | 1 | 13 | 11 | 6 | 0 |
| F10 | 60 | 0 | 0 | 1 | 30 | 21 | 8 | 30 |
| F11 | 32 | 0 | 0 | 0 | 16 | 9 | 7 | 2 |
| F12 | 42 | 0 | 0 | 2 | 21 | 15 | 4 | 0 |
| F13 | 30 | 0 | 0 | 1 | 21 | 7 | 1 | 0 |
| F14 | 43 | 0 | 0 | 0 | 30 | 10 | 3 | 0 |
| F15 | 32 | 0 | 1 | 2 | 18 | 9 | 2 | 0 |
| F16 | 32 | 0 | 0 | 2 | 19 | 8 | 3 | 0 |
| F17 | 36 | 0 | 0 | 0 | 25 | 8 | 3 | 6 |
| F18 | 29 | 0 | 1 | 5 | 15 | 5 | 3 | 7 |
| F19 | 39 | 0 | 1 | 0 | 23 | 9 | 6 | 0 |
| F20 | 38 | 0 | 1 | 26 | 4 | 6 | 1 | 0 |
| F21 | 34 | 0 | 0 | 0 | 28 | 5 | 1 | 11 |
| F22 | 37 | 0 | 1 | 0 | 22 | 7 | 7 | 0 |
| F23 | 29 | 0 | 0 | 4 | 10 | 6 | 9 | 0 |
| F24 | 30 | 0 | 2 | 8 | 9 | 7 | 4 | 0 |
| F25 | 54 | 0 | 0 | 3 | 23 | 23 | 5 | 1 |
| F26 | 47 | 0 | 0 | 0 | 0 | 44 | 3 | 6 |
| F27 | 72 | 1 | 2 | 9 | 24 | 36 | 0 | 0 |
| F28 | 47 | 0 | 0 | 0 | 44 | 3 | 0 | 3 |
| F29 | 41 | 0 | 1 | 27 | 4 | 9 | 0 | 0 |
| F30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 18 |
| **Total** | **1,230** | **60** | **16** | **134 or fewer** | **512 or more** | **393** | **115** | **103** |

The full unit lists of classes 2a, 2b, 3 and 4 are not retained and cannot be regenerated from this document (UV, Appendix A). Class 1 is listed unit by unit in section 5.1 and Appendix A, with its rule and a script that reproduces it.

### 4.4 What the sequence says (DC; all ordering suggestions are PA)

- **Platform first.** U21 and the pure-Go part of U15 (U15 and U21 are both hard dependencies of U23 in `work-units.json`), then U23, then U24, in parallel with the F00 units that need neither AWS nor an open decision (U28 and U31). F00-U27 is not in that list: it reads the contract files that F28-U01 merges (`WAVE1-BATCH5.md` 31; `WAVE1-BATCH7.md` lists it as a fill-in), so it may start only after its order against F28-U01 is confirmed (the owner or coordinator confirms that U27 does not need F28-U01's merged output, or F28-U01 has merged); until then it is a caveated class 1 unit, not an unconditional start.
- **Platform-only start versus production UI start (DC; neither is granted here).** A platform-only start (the class 1 units, which contain no UI unit) follows the platform dependencies above and the unresolved decisions named per unit; it does not require the UI coding go and must not start UI implementation. A production UI start requires the owner's UI coding go and its recorded conditions (HANDOFF 3, TODO 2), and must also respect platform readiness and the other existing gates (the 302 units that wait only on the go are UI units, section 6.1).
- **Decisions and ownership before feature modules.** Class 3 and class 4 roots (section 3.3 of Part C: F17-U01, F25-U01, F10-U-F10-01, F14-U-01, F21-U01, F02-03, F04-U04/U05 and the other base-migration owners; F28-U01; F27-I05, F27-I08, F04-U06) hold the most downstream units.
- **Contract-first.** Each feature batch only after its contract unit and base-migration unit merge (G8: the order in `ROADMAP.md` 3: F02, F01 database parts, F03, F04 core, F06, F05, F07, F19, F28 API slice).
- **Leverage of one owner answer** (units freed or moved forward, session-days behind): UI go 359 units, 447.0 days; PD-INF-1 103, 125.0; PD-API-1 88, 89.0; SKIP-LIST O11 46, 52.0; PD-INF-3 42, 55.5; PD-DAT-1 35, 39.0; PD-KIT-4 25, 26.5; PD-HIE-1 18, 17.0; PD-UI-1 14, 19.5; PD-KIT-1 7, 8.5.
- **The 22.0-day critical path is a lower bound for the dependency graph, not a duration (DC).** It assumes infinite workers and zero review and merge latency; a tied path of 22.0 days exists on hard edges alone (F20 to F29); with merged units at zero the remaining length is 15.0 days (F27, F26, F08 path) or 21.0 days (F20, F29 path). `19-build-order.md` asks for 20 to 40 percent on top (26.4 to 30.8 days), and even then 1,374.5 remaining session-days are not 22 days. Observed review cost in batches 7 and 8: 2.5 review rounds per PR; whole Wave 1 so far 5.2 session-days per calendar day (one number, not a forecast; 288.0 days for 5 workers per the script). Estimates omit review latency, CI time, external infrastructure setup (S4, S6, S9, S10, S2/S2b are not nodes) and owner decision latency (DC).
- **F01/F02 database-only gate (DC).** The approved gate (B39-11: the database-only parts of F01 and F02 start once U20, U21 and U23 have merged) is not met today (U21 and U23 unbuilt). `WAVE1-BATCH7.md` section 2 states a broader gate for the whole F01 and F02 modules (U20, U21, U23, U15 and U24 merged); the two texts conflict (X-01). No F01 or F02 unit has a script edge to U20, U21 or U23; the gate is owner policy plus the fact that no process runs, and `WAVE1-BATCH7.md` says F01 and F02 units "are not counted as unblocked". U15, U21 and U23 are not applied broadly in the script (15 to 16 transitive units each, all F00, F27, F28); the breadth is in the prose. In the graph U23 depends hard on U15 and on U21 (`deps_raw` `U05,U08,U10..U22`, `soft_deps` empty), so U23 needs both merged; separately, whether the prose requirement of U15 for U23 (or of U21 for the F03/F06 config domains) should change is an owner question, and it is not answered by this report (UV).
- **F27-I02 is a soft dependency of the UI path only (CF).** F26-U01 has `deps: []` and a soft dependency on F27 (resolved to F27-I01, I02, I10, I47, I59, I66); in the graph of hard edges F27-I02 has 12 descendants, none UI. The soft edge makes the whole UI path look gated by S4 and the AWS ceiling (IR D-03; PA to replace the feature-level references, G9).

## 5. Capabilities that can safely start now

**This section is a derived conclusion from the work-unit graph, the register, the batch plans and the code state. Starting any unit remains the owner's decision.** "Safely" means: all named hard and soft dependencies are merged, no open owner decision is tied to the unit, no foundational specification is missing, no API fragment is needed, and no batch plan holds the unit behind a named unmerged prerequisite. It does not mean the unit is "ready" under the ready-unit rule of `18-parallel-build-plan.md` (no `reviewed` doc or merged fragment exists, blocker 12).

**Conditions that apply to every row (CF unless marked):**

1. The owner's approved gate "no UI code starts before the platform kit and the owner's go" (HANDOFF 3, TODO 2) governs UI code only. The class 1 units are platform, contract-free library and document units; none is a UI unit (F26-U01 is class 3), so the 16 do not need the UI coding go. A platform-only start does not start UI implementation; a production UI start needs the go and its recorded conditions.
2. Stale-evidence caution: the owner's local checkouts of `draqen-api`, `draqen-ui` and `draqen-mock-ui` are behind `origin/main`; start from a fresh `origin/main`. The merged-unit mapping is DC (PR titles) and is the basis of class 1.
3. **Contract gate (CF, correction of the first draft).** `WAVE1-BATCH4.md` 44 names F02-01, F03-01, F04-U01, F06-17, F07-U01, F08-U01, F09-01, F12-U02, F23-U1, F25-U02 and F28-U40 as units that "start when F28-U01 has merged and the contract naming rule is confirmed"; `WAVE1-BATCH5.md` 43 repeats it, and `WAVE1-BATCH6.md` 44, `WAVE1-BATCH7.md` 43 and `WAVE1-BATCH8.md` 43 hold "the contract and mock units of F02 to F25" for "free-text coupling or the contract naming rule" with F28-U01 first. F28-U01 is unmerged and itself waits on PD-API-1 and SKIP-LIST O11, and the naming rule (O12, renames of `f21-data.yaml` and `f22-*.yaml`) is not confirmed. The first draft listed 20 such units as startable; they are class 2b and are listed in 5.2. F01-U01 is moved for the F01/F02 gate (condition 4).
4. **F01/F02 gate (CF; conflict open, X-01).** B39-11 starts the database-only parts of F01 and F02 once U20, U21 and U23 have merged; `WAVE1-BATCH7.md` section 2 gives U20, U21, U23, U15 and U24 for the whole modules and says F01 and F02 units "are not counted as unblocked". U21 and U23 are unmerged under either text, so F01-U01 and F02-01 are not class 1.
5. Two remaining rows carry a possibly open decision named in the register: F19-06 (PD-SEC-1 D-auto-9, secret storage) and F27-I01 (PD-INF-6, AWS account count may shape the config schema). F00-U27 reads the contract files that F28-U01 will merge (`WAVE1-BATCH5.md` 31; `WAVE1-BATCH7.md` lists it as a fill-in), so it is not an unconditional start: before it starts, its sequence against F28-U01 must be confirmed (the owner or coordinator confirms that U27 does not need F28-U01's merged output, or F28-U01 has merged). F00-U27 stays in the 16 class 1 units and is one of the four caveated units; the 12 without a caveat are the other twelve. F29-U01 is a contract unit of a feature outside the range F02 to F25 named by the batch rows; whether the F28-U01 gate applies to it is not stated (UV). Without these four caveated rows, 12 units.
6. IR 4.3 also lists F00-U60, U61, U69 and U71 as startable; they are not class 1: U61, U69 and U71 are in the unapproved batch 8 plan (U71 adds a CI workflow, owner territory per WAVE1-BATCH8 section 8), and U60 is held on the Neon pooler measurement or a decided fallback (`WAVE1-BATCH8.md` 27, 37, 202 to 206). IR O-02 is corrected to match (RF R-35). A one-line recorded answer to PD-KIT-4 would move U61, U67, U69, U71, U101 forward.

### 5.1 The 16 class 1 units (12.0 session-days; DC)

| Feature | Units (size) |
|---|---|
| F00 (4) | U21 config engine (M), U27 contract and conformance harness (M; caveat), U28 fixtures, seed hooks, mocks (S), U31 performance and soak harness (S) |
| F04, F05 | F04-U03 ports and mocks (S); F05-U01 richtext schema and normalise (M) |
| F15, F18, F19, F20 | F15-U02 clock (M); F18-02 definition model and schema (S); F19-06 SSRF-safe sender (M; caveat); F20-U05 safehttp (M) |
| F22, F24 | F22-U-27 docs (S); F24-01 (S), F24-05 (S) |
| F27, F29 | F27-I01 CDK scaffold (M; caveat), F27-I10 Go `obs` package (M); F29-U01 contract, schemas, DTOs (S; caveat) |

These are mostly pure libraries or documents. Once the owner starts them they unlock units behind named prerequisites; the class 2a figure of section 4.2 (134 or fewer) is a "next" set, not a "now" set.

### 5.2 The 20 units moved from class 1 to class 2b (15.0 session-days; DC)

All have every named dependency merged, so the dependency edge count is unchanged; the hold is the batch plan text above.

| Group | Units | Hold |
|---|---|---|
| Named by id in `WAVE1-BATCH4.md` 44 and `WAVE1-BATCH5.md` 43 (10) | F02-01, F03-01, F06-17, F07-U01, F08-U01, F09-01, F12-U02, F23-U1, F25-U02, F28-U40 | F28-U01 merged and the contract naming rule confirmed (F28-U01: PD-API-1, SKIP-LIST O11; naming: O12) |
| Contract and mock units of F02 to F25 (9), held by the batch 6 to 8 row | F06-18, F10-U-F10-02, F13-KB-02, F14-U-02, F14-U-03, F15-U18, F16-U02, F20-U01, F22-U-25 | Same, F28-U01 first (`WAVE1-BATCH6.md` 44, `WAVE1-BATCH7.md` 43, `WAVE1-BATCH8.md` 43) |
| F01 contract (1) | F01-U01 | F01/F02 gate (condition 4) |

## 6. Capabilities blocked by decisions or missing specifications

### 6.1 Blocked by an owner decision (class 3; DC for the unit-to-decision mapping, CF for the register ids)

The UI coding go applies to production UI code: the 302 units that wait only on it are UI units. It is not a condition of a platform-only start (section 4.4, section 5 condition 1).

| Decision (register id) | Own units | Which |
|---|---|---|
| Owner go for UI coding (no id; gap, PA to register) | 302 | UI units across F01 to F29 (F26 42, F08 33, F04 14, F15 and others); source HANDOFF 3, TODO 2 |
| PD-INF-3 (ADR-014 acceptance) | 22 | F27-I48 to I69 |
| PD-INF-3 and PD-INF-1 (S9 not run) | 10 + 10 | F00-U43 to U47, U49 to U51, U53, U54; F25-U45 to U49, U51 to U55 |
| PD-KIT-2 (row text: PROPOSAL awaiting owner) | 8 | F00-U84, U86, U89 to U94 |
| PD-INF-1 (AWS ceiling; S4, S6, S10) | 7 + 4 + 4 | F27-I02, I05, I06, I13, I70 to I72; F17-U33, F26-U14, F27-I15, I35; F27-I08, I14, I37, I38 |
| PD-KIT-4 (batch 8 approval not recorded) | 5 | F00-U61, U67, U69, U71, U101 |
| PD-HIE-1 (W1B7-H1 to H8) | 5 | F10-U-F10-47 to 51 |
| PD-LEG-1 (counsel review) | 4 | F01-U34, F25-U31, F25-U35, F25-U36 |
| PD-API-1 (X5, X6, X8, X10) | 4 | F04-U01, F19-01, F28-U01, F28-U39 |
| PD-DAT-1 (issue type edits direct or via draft) | 2 | F04-U06, F06-09 |
| Single units | 1 each | F00-U15 (PD-INF-1 and PD-KIT-4 Q3), F00-U60 (PD-INF-2), F04-U31 (PD-API-2), F04-U45 (PD-MENU-2), F06-02 (PD-KIT-1), F26-U13 (PD-UI-1), F28-U01 (SKIP-LIST O11, also PD-API-1) |

### 6.2 Missing specification (class 4 and roots; owning document and missing content)

| Gap | Owning document | Missing content | Class |
|---|---|---|---|
| Base migration sets of data-model 01 to 06 | Unit tables of F01 to F06, F09, F13, F15 to F17; `data-model/01..06` migration plans | No unit creates identity `0001..0018`, issues `001..014` (except 011-extensions), wfc `0001`, `0003..0006`, planning base, service-desk 1 to 13; 108 unit rows cite them in free text | DC; UV that no prose elsewhere assigns the work |
| "Database-only parts of F01 and F02" | `build/WAVE1-BATCH7.md` section 9 item 5; ANS B39-11 | No unit ids | CF (text) |
| Contract-first rule for F05, F11, F17, F18, F22, F24, F26 | F-doc unit tables | Fragment owner unit late (F05-U14, F11-19, F17-U22, F18-19, F22-U-26) or absent (F24 `translation.yaml`, F26 `shell.yaml`, F29 `reviews.yaml`) | DC |
| F00-U74 fragment-extension normalisation | `build/SKIP-LIST.md` H15, O11; ANS W1B2-5 | Reserved id with no row | CF |
| Internal requests (CAP-ITSM-2 scope; Q-ITSM-1..8) | none (F09, F16, F20 partial) | Object model, forms and templates, rotation rule, on-call integration, plan placement; no unit | CF |
| Time tracking L2 to L5 (CAP-TT-4 to CAP-TT-8; Q-TT-1..12) | none | Requirements, owning documents, entitlements, release; no unit. L1 is specified | CF |
| SCIM (A5, entitlement and atom exist) | none | Scope, routes, contract, units, release (RF Q-09) | CF |
| Approvals C9 (P2) | none | No F06 text, table or atom for a workflow approval step; `gate.override` names an approval gate with no definition | CF |
| Cloud/on-prem bridge A8, extension platform J6, AI K1 to K4 | none | No feature document; `ai_providers` and migration `0017_ai_embeddings` exist with no counted unit | CF |
| On-call provider integration (in parity scope) | F20 framework table | No provider type, contract, unit or atom | CF |
| Erasure and legal-hold release (RF Q-08) | F22, F30 | Entry point and precedence | CF |
| SOC2 preparation (Phase 3 text) | none | No unit | CF |
| F21 loss disclosure for history (100-entry cap, no field history), Jira workflow/permission-scheme import (X13, X14) | F21 | Report counters and scope | CF |
| `ui/admin-notifications.md`, `ui/admin-billing.md` | UI specs | Files missing; page shapes are proposals | CF |

## 7. Release-scope and deferral audit

Checked by script over all 1,230 unit titles, acceptance texts and paths, and by reading the cited documents (Part D). **Existing release deferrals are unchanged by this review; nothing planned was removed.**

### 7.1 Explicit non-goals (CF)

| Check | Result |
|---|---|
| Any unit or feature document implements incident, problem, change, CMDB, IT asset management, full service catalogue, enterprise on-call or alerting | **No.** 0 hits for problem management, change management, CMDB, service catalogue, on-call, pager, postmortem, ITIL, ITSM across 1,230 units. "incident" hits F00-U95 (an operational term). "alert" hits F00 and F27 operational alerting only. The same zero hits for on-call mean that no unit exists yet for the on-call provider integration, which is in parity scope (section 6.2, D-07). |
| Near-misses that could be misread as inclusion | The built-in `support` blueprint ships an issue type `incident`, an "Incident report" template and `custom:environment` (`data-model/03` 7.2); F15 escalations; F02 elevation requests; F27 runbooks, operational alerts and the disaster-recovery status page. These are issue types, templates or operations, not a separate incident-management process. F15 SLA clocks, calendars and pause rules are specified customer service desk capabilities, and appropriate on-call provider integration is in internal-request parity scope; neither is an ITSM non-goal. A note was added to `data-model/03` (R-33, reworded in review round 1). The mock seed also lists Incident and Change issue types and an "INC-88" string: mock-only, not a requirement. |
| SCIM wording | F19 lists SCIM among items not in its scope; read alone it looks like a product non-goal. It is not (catalogue, plan matrix, atom, data model keep it). Clarified in F19 (R-32); ownership is Q-09. |

### 7.2 Time tracking: L1 against L2 to L5 (CF)

| Check | Result |
|---|---|
| L1 placement unchanged | F05-U10, U21 (slice b), F05-U26, U28 (slice a), F23-U8 and U11, F21-U11 counted; atoms `worklog.*` and entitlement `time_tracking` (Pro) exist |
| Any L2 to L5 content built | **No.** 0 hits for timesheet, stopwatch, billing rate, invoice. "timer" hits are lock heartbeat, SLA, snooze, tick sources; "capacity" hits are cycle capacity (F11-09, F11-21, F11-23); `member_capacity` and `daily_time_stats` carry pointer notes that they are not resource planning |
| Open conflicts inside L1 | D-12: F05-U10 acceptance names RULE-53 (ancestor rollups) while `data-model/02` 3.6b says rollups are later (T21; Q-TT-10). D-13: F23-U8 and U11 read `worklogs` with no declared dependency on F05-U10. D-16: FC T11 said worklogs are not named in the export; RULE-55 names `worklogs.ndjson` (corrected, R-24); view and CSV export unspecified. D-17: mock atom `worklog.edit_any` is not in the catalogue (mock-only) |

### 7.3 Internal request parity against ITSM non-goals (CF / DC)

The approved boundary (CAP-ITSM-1 to CAP-ITSM-3) holds: no unit implements a non-goal. Open: D-08 (F20 and `ui/admin-integrations.md` said Asks is covered by intake, no new unit; this is an assumption of the Nov 24 batch, not an answer to Q-ITSM-1, Q-ITSM-2, Q-ITSM-4; notes added, R-30, R-31; the mock page `admin-asks` is a read-only overview of the same assumption); D-09 (F09-09 implements RULE-16 "fewest pending triage assignments", one side of Q-ITSM-3; F16-U05 round robin is a different concept); D-07 (no on-call provider type in F20); D-10 (F14, F15, F16 are written for external customers; internal applicability is silent, Q-ITSM-6); Q-ITSM-7 and Q-ITSM-8 (alert intake, public status page) are not in the plan and not non-goals until answered.

### 7.4 Deferrals against first-release sets (CF / DC)

| Finding | Detail | Class |
|---|---|---|
| Units marked later by text but counted | F27-I55, F27-I57, F22-U-34, F04-U39 (and F04-U17 "except the fast-follow aggregates"); the skip set follows slice tags `after` and `c`, so these are inside the 1,230. F27-I35 is in the skip list only as an S6 hold | CF; owner question (blocker 16) |
| F21 slice c outbound code path counted; U32 (forces one-way) is `after` | Plan inconsistency of RF Q-11 | CF |
| MCP slice c units embody proposals | F28-U27, U28, U41 (write tools: per-tool opt-in owner-approved INT-6, derived idempotency key and mint limit are proposals); F28-U09, U26 text "(proposal)" | CF |
| Phase 3 labels against counted units | `04-phases.md` lists SAML, SCIM, approvals, scanning, HA, SOC2 prep in Phase 3 while F01-U14 (SAML), F05-U05 (scanner), F27 HA units are counted. Phases are build waves, not releases: labelling mismatch only | CF |
| Initiative and settings parity "REQUIRED" but `after` | Consistent with the docs; timing is a proposal awaiting owner (PD-UI-2, PD-HIE-3); can be misread as a decision to defer | PA |
| Deferred, not cancelled | F30 (18), F05-U31/U32, F17c and F26c, F21 later adapters and U35 to U37, N2 launch-slice deferrals, public KB site and portal pages (N20), approvals C9, custom-domain portal and anonymous forms (no DEF row for the custom-domain portal: D-25) | CF |
| Counted-first-release definition | "Counted" means the 1,230 units; "after" is the 83 `after` units + F30 (18) + F21-U35/U36 (2) = 103 units, 110.5 days; `skiplist.py --check` agrees (section 10) | CF |
| Customer service desk | F14 (43 units), F15 (32), F16 (32), F13 (30) all counted; plan placement and waves open (RF Q-03, Q-05); a separate committed capability, not an ITSM product | CF |

## 8. API, database, UI and mock alignment

### 8.1 Contract coverage on `draqen-api` `origin/main` `45c7ddf` (CF)

34 YAML files in `contract/` (plus `README.md`, `PASTE-LOG.md`): **3 real** (`_base`, `common`, `platform` with 2 paths: `/health`, `/version`), the 99-byte `breaking-allow`, and **30 placeholders** (283 to 309 bytes: `paths: {}`, version 0.0.0).

| Feature | Fragment | State |
|---|---|---|
| F00 | `_base`, `common`, `platform` | Real (2 routes) |
| F01 to F26, F27 | `auth`, `identity`, `config`, `issues`, `issue-detail`, `workflow`, `fields`, `views-search`, `issue-views`, `triage-home`, `projects`, `planning-cycles-releases`, `docs`, `kb`, `kb-public`, `customers`, `sla`, `support-desk`, `notifications-realtime`, `rules`, `webhooks-apikeys-oauth`, `integrations`, `import-sync-export` (renamed from `f21-data`, O12), `audit-retention-security` (renamed from `f22-audit-retention-security`, O12), `dashboards`, `translation`, `billing`, `shell`, `ops` | Placeholder |
| F28 | `developer-platform` | Placeholder; `breaking-allow` allow-list is `allow: []` |
| F29, F30 | `reviews`, `archive` | **Missing** (named by F29-U01, U38 and F30-U01) |
| Named by units, absent | `addons`, `ban`, `initiatives`, `jobs-admin`, `realtime-config`, `tenancy` | Absent (with `reviews` and `archive` above, 8 files named by units do not exist) |

`PASTE-LOG.md` order: foundation, `developer-platform`, `webhooks-apikeys-oauth`, `issues`; every switch date "not yet". `tools/contract/` and `contract/openapi.yaml` do not exist; oasdiff is `echo TODO`; Spectral is `extends: ["spectral:oas"]` unpinned. Catalogue and schema checks were clean: 451 permission and entitlement tokens used by F-doc contracts all exist in the merged catalogue (2 are setting or flag names); every table named in unit text exists in `db/schema.json` (381 table entries); 12 schema tables are named in no F-doc (CF, Part D).

### 8.2 Database (CF)

16 migration files, all `db/migrations/platform/` (last `20260101000700_user_cursor.sql`); 57 module directories hold only `.gitkeep`. The `config_*` tables are in no platform migration (whether U21 needs a migration is UV). Loops, `custom_emojis`, MCP connectors and Google Sheets tokens have no schema section (DC, deferred, non-blocking). RLS, definer functions, audit sealing, epochs and the consumer inbox exist and are tested against a real Postgres container (1,733 `func Test*`, 226 `dbtest` files).

### 8.3 Production UI (`draqen-ui` `baadc5a`; CF unless marked)

Scaffold only: 151 tracked files; four one-to-two-line JavaScript stubs; `src/features/` has 66 feature directories each with a README ("import only `@/platform` and `@/ui-kit`"); `src/platform/*` and `src/ui-kit/*` are `.gitkeep`; no component. CI on `main` and the two commits before fails at `lint` (later jobs skipped; log expired, cause UV); local reproduction in a scratch copy (Node 26 against the pinned 22.12.0; prettier outcome therefore DC for CI): prettier reports 17 files, `check:i18n` "not implemented yet", `npm test` exits 1 with no tests, `build` succeeds with an empty 0.04 kB chunk, `size` fails (config not read). `package-lock.json` is absent; the `contract` job is `echo TODO` (client generation needs F28-U01). Twelve `src/features/<dir>` names used by UI units are not in the scaffold (`initiatives`, `reviews`, `explorer`, `drafts`, `command-menu`, `view-menu`, `admin-templates`, `admin-notifications`, `admin-security`, `instance`, `admin-api-keys-ipswitch`, `admin-webhooks-ban`): informational. Spec coverage: 27 `ui/*.md` files plus section 9 of the F-docs; 284 of the 1,230 units have side `ui` (F26 36, F08 31, F10 17, F12 15, F04 14, F25 12).

### 8.4 Mock (`draqen-mock-ui` `5449a71`; evidence of look and keyboard feel only)

101 `page.jsx` route pages (re-counted); fake data. Not evidence that any capability exists. Spec present, not in the mock (CF, Part D): standalone login, 404, banned and maintenance screens; org sharing; Log time dialog and `W` key (Worklog tab is read-only); `Mod+F`, range select, swimlane `T`; internal requests; multi-parent initiative tree, resolve dialog, labels and lead team (M-INIT-1 to M-INIT-10); F16-U24 admin pages (email domains, templates, suppressions, quarantine, intake admin), customer profile; single-editor lock banner; API explorer; `/tv/<token>` and `/s/<token>`; project review settings page; AI, Loops, Pulse, MCP connectors, Google Sheets, custom emojis as "planned" placeholders. Mock-only items that must not be read as requirements: `admin-asks`, `worklog.edit_any`, the Incident and Change seed types. No unit cites the mock as source or acceptance (CF). The list of spec-present, mock-absent items comes from the Part D reading of the mock, whose notes were not retained; none of its items was re-checked against the mock source in the review of this report, and `review/ui-design/MOCK-TODO.md` does not list them (UV). Per-field fidelity: `MOCK-DOCS-ALIGNMENT.md` (UV for this pass).

## 9. Documentation contradictions and corrections

### 9.1 Corrections made in this change (documentation only; log: RF section 11, ids R-15 to R-35; review round 1 of this change is in RF section 12)

| RF id | File | Correction | Basis |
|---|---|---|---|
| R-15 to R-23 | `FEATURE-COVERAGE.md`, `IMPLEMENTATION-READINESS.md` | Wording-only fixes by the report-fix pass (Part E): approved ITSM and time-tracking scope separated from missing design; "hard-ready" relabelled "dependency edges satisfied, not readiness"; baseline tables added; milestones M1 to M6 and DR-01 to DR-11 labelled proposals; counts preserved | Part E log, recorded in RF section 11 |
| R-24 | `FEATURE-COVERAGE.md` row T11 | RULE-55 names `worklogs.ndjson` (F21:1086); view and CSV export still unspecified; classification Missing specification kept | Verified in `F21` |
| R-25 | `FEATURE-COVERAGE.md` 1.4 | `draqen-ui` row: 101 files under `src/` (4 JS stubs, 97 README or `.gitkeep`) | Fresh clone |
| R-26 | `IMPLEMENTATION-READINESS.md` 1.1 | 572 scoped to `internal/` (754 repository-wide); 1,733 test functions; 226 `dbtest` files by name | Fresh clone |
| R-27 | `IMPLEMENTATION-READINESS.md` 1.1 and unverified list | "`skiplist.py` was not re-run" replaced by the later run and its result | Section 10 |
| R-28 | `IMPLEMENTATION-READINESS.md` A-26 | "101 files, all README or `.gitkeep`" corrected | Fresh clone |
| R-29 | `IMPLEMENTATION-READINESS.md` 4.3 | Recount: 123 (122 without the spike; 119 with soft edges); the earlier 124 and 120 kept as historical, difference explained (F27-I45); per-feature table corrected in review round 1 | Section 2.4 |
| R-30 | `features/F20-integrations-git-slack-teams.md` batch 27 note | Added: coverage by intake is an assumption pending Q-ITSM-1, Q-ITSM-2, Q-ITSM-4 (same line; no unit row or line count changed) | Part D D-08 |
| R-31 | `ui/admin-integrations.md` 6a | Same note on the "Asks = intake" bullet | Part D D-08 |
| R-32 | `features/F19-webhooks-api-keys-oauth.md` lines 30 and 1366 | SCIM is not a product non-goal; not owned by F19; open Q-09 | Part D D-01 |
| R-33 | `data-model/03-workflow-fields-config.md` 7.2 notes | `incident` issue type and template are an issue type and a template only, not a separate incident-management process; SLA clocks (F15) and on-call provider integration (parity scope) are not characterised as non-goals (CAP-ITSM-2, CAP-ITSM-3); corrected again in review round 1 (RF R-33, ROR-01) | Part D D-11 |
| R-34 | `READINESS-REVIEW-2026-12-04.md` | This report added; the four working notes (`_wip-*.md`) removed | |
| R-35 | `IMPLEMENTATION-READINESS.md` O-02 | Review round 1 (ROR-06): names only the units without a named gate and states the gates of U60, U61, U69, U71 | `WAVE1-BATCH8.md` |

Baseline statements in `HANDOFF.md`, `TODO.md` and `ROADMAP.md` (`45c7ddf`, 67 pull requests, `b093f51` as history) were read and **agree** with this report; they were not edited. Unit-table rows, line counts of unit files, work units, scripts, contracts and release placement were not changed (confirmed in section 10 by the diff check).

### 9.2 Contradictions remaining (not resolved: each needs an owner answer or a docs change outside this pass)

| Id | Contradiction | Where | Needs |
|---|---|---|---|
| X-01 | F01/F02 start gate: B39-11 against WAVE1-BATCH7 section 2 and ROADMAP 3 | RF Q-29, C-110, IR K-05 | Owner |
| X-02 | S4 step 12: "passed" (HANDOFF 3.4) against "unverified" (SKIP-LIST, WAVE1-BATCH8) | N-1 | Owner (run or record) |
| X-03 | `SEQUENCE.md` 3 path narrative (16 units via F20/F29) against generated 15-unit path | G9 | Docs change after approval |
| X-04 | F05 RULE-53 against `data-model/02` 3.6b | T21 | Owner |
| X-05 | F21 two-way sync "built now" against U32 `after`; Jira Server and Data Center timing | RF Q-11, Q-12 | Owner |
| X-06 | U15 acceptance Floci smoke against "no AWS in platform kit completion" | PD-KIT-4 Q3 | Owner |
| X-07 | `integration-postgres` job claims (CI doc) against no `integration`-tagged tests | D19 | Owner approves CI change |
| X-08 | HANDOFF "No UI code before the owner's go" against no register id | blocker 3 | Owner |
| X-09 | `18-parallel-build-plan.md` ready rule ("reviewed") against statuses of F-docs | blocker 12 | Owner |
| X-10 | Counted units whose text says post-launch or proposal | section 7.4 | Owner |
| X-11 | ADR status lines against merged code | PD-INF-4 | Owner |
| X-12 | The `IR` "hard-ready 124/120" against the recount (123/119) | section 2.4 | Resolved in review round 1: IR 4.3 leads with 123/119 and records F27-I45 as the difference |

### 9.3 Classification counts (preserved)

No row classification in FC was changed (R-24 changed evidence text only, not the Missing specification class of T11). Read-only recount after all edits: see section 10 (validation); expected and confirmed: FC 243 classified rows (Owner-approved 107, Proposed 15, Superseded 10, Deferred 10, Explicit non-goal 29, Missing specification 50, Mock-only 1, Not implemented 1, Not verified 20) and 153 code-state rows (Partially implemented 5, Not implemented 148).

## 10. Evidence and findings table, and validation

### 10.1 Findings

Classes: **Confirmed fact**, **Derived conclusion**, **Proposal awaiting owner approval**, **Unverified**. Paths are repository-relative: `docs/...` in `draqen-docs`; `draqen-api:`, `draqen-ui:`, `draqen-mock-ui:` prefix for the code repositories at the commits in section 2.

| Id | Finding | Evidence | Classification |
|---|---|---|---|
| RR-01 | Heads: docs `33fc5b96`, API `45c7ddf2`, UI `baadc5ac`, mock `5449a713`, unchanged between 20:46 and 21:05 IST | `git ls-remote ... refs/heads/main` (4 repositories) | Confirmed fact |
| RR-02 | 60 of 1,230 units merged (59 F00 + F27-I47), 60.5 of 1,435.0 days | `draqen-api` PR titles #1 to #66; `docs/tools/work-units/work-units.json` | Derived conclusion |
| RR-03 | 67 pull requests merged, none open | GitHub PR list (Part B) | Confirmed fact |
| RR-04 | No process runs: `cmd/*/main.go` empty; U15/U21/U23/U24 stubs panic | `draqen-api:cmd/*/main.go`, `internal/platform/{config,bootstrap,queue,adapters}/stubs.go` | Confirmed fact |
| RR-05 | Only 16 migration files, all platform | `draqen-api:db/migrations/platform/` | Confirmed fact |
| RR-06 | Contract: 34 YAML; 3 real; 30 placeholders; no `openapi.yaml`; PASTE-LOG all "not run" | `draqen-api:contract/`; `contract/PASTE-LOG.md` | Confirmed fact |
| RR-07 | 8 fragments named by units do not exist | `docs/tools/work-units/work-units.csv` against `draqen-api:contract/` | Confirmed fact |
| RR-08 | Class 1 = 16 units, 12.0 days (reproduced by the script of Appendix A, after the contract-gate correction of the first draft's 36); classes 3 and 4 = 393 and 115 and 2a plus 2b = 646 carried from the Part C script; the split 2a 134 or fewer and 2b 512 or more (+60 merged, +103 deferred) | Appendix A; `work-units.json`; section 4 | Derived conclusion (class 1); Unverified (2a, 2b, 3, 4: the Part C lists were not retained) |
| RR-09 | Class 3 and 4 flags rest on register, skip list and dependency text, not on reading every row | Part C section 6 | Unverified |
| RR-10 | 302 units wait only on the unregistered UI go | `HANDOFF.md` 3 (repository root); `TODO.md` 2 (repository root); `docs/review/stage1/DECISION-REGISTER.md` (no row) | Derived conclusion |
| RR-11 | 108 unit rows cite base migration sets no unit creates | `work-units.json` paths against `docs/data-model/01..06` migration plans | Derived conclusion |
| RR-12 | "Database-only parts of F01 and F02" has no unit ids | `docs/build/WAVE1-BATCH7.md` section 9 item 5; `docs/features/DECISIONS-ANSWERED.md` B39-11 | Confirmed fact |
| RR-13 | F01/F02 gate conflict (U20/U21/U23 against + U15/U24) | `WAVE1-BATCH7.md` section 2; `ROADMAP.md` 3 (repository root); `docs/review/stage1/REVIEW-FIXES.md` Q-29 | Confirmed fact |
| RR-14 | Script reach of U15, U21, U23, U24 is 15 to 16 units, none in F01 to F26 or F29 | `work-units.json` | Confirmed fact |
| RR-15 | U23 hard-depends on U15 and U21 (`deps_raw` `U05,U08,U10..U22`, `soft_deps` empty); neither is merged; whether the prose requirement should change is an owner question | `docs/tools/work-units/work-units.json` `F00:U23`; `docs/features/F00-platform-kit.md` U23 row | Confirmed fact (graph); Proposal awaiting owner approval (any change) |
| RR-16 | Hard-ready recount 123 (122 without F12-U00; 119 with soft edges); the IR's 124 and 120 differ by F27-I45 | script over `work-units.json` and the merged set of Appendix A | Derived conclusion |
| RR-17 | "Hard-ready" is an edge count, not readiness | `docs/review/stage1/IMPLEMENTATION-READINESS.md` 4.3, K-06 | Confirmed fact |
| RR-18 | Go files: `internal/` 572, repository 754; tests 696; `func Test` 1,733; `dbtest` by name 226 | fresh clone of `draqen-api` `45c7ddf` | Confirmed fact |
| RR-19 | `draqen-ui` `src/`: 101 files (97 README or `.gitkeep`, 4 JS stubs); 151 tracked | fresh clone of `draqen-ui` `baadc5a` | Confirmed fact |
| RR-20 | `draqen-ui` CI fails at `lint`; cause not readable | GitHub Actions run list (Part B) | Confirmed fact (conclusion), Unverified (cause) |
| RR-21 | Scratch run: prettier 17 files, `npm test` exit 1, empty build, size-limit unconfigured | Part B scratch copy (Node 26) | Derived conclusion |
| RR-22 | No required status checks on `main` (snapshot of Dec 4) | `gh api` branch protection (Part B) | Confirmed fact |
| RR-23 | `integration-postgres` runs `-tags=integration`; no test uses the tag | `draqen-api:.github/workflows/ci.yml`; grep of `*_test.go` | Confirmed fact |
| RR-24 | `dq gen --check` passes vacuously (empty `main()`) | `draqen-api:cmd/dq/main.go`; `ci.yml` job `contract` | Derived conclusion |
| RR-25 | S4 step 12 record conflicts; no S4 report | `HANDOFF.md` 3.4 (repository root); `docs/build/SKIP-LIST.md` 3; `docs/build/WAVE1-BATCH8.md`; `docs/spikes/reports/` | Confirmed fact (conflict); Unverified (result) |
| RR-26 | S9 gates U43 to U54; U48 and U52 merged under the same gate | `SKIP-LIST.md` 3.1; PR list; IR K-03, K-04 | Confirmed fact |
| RR-27 | ADR-013/014 Proposed while built-against code is merged | `docs/adr/013-multi-company-tenancy-tiers.md`, `docs/adr/014-cloud-portability-ports-and-adapters.md`; IR K-03 | Confirmed fact |
| RR-28 | Critical path 22.0 days (15 units) is a lower bound; tied path via F20/F29 | `build.py` output; Part C 4(g) | Derived conclusion |
| RR-29 | F27-I02 is a soft dependency only of the UI path | `work-units.json` F26:F26-U01, F27:I02 | Confirmed fact |
| RR-30 | Units do not model review latency, CI time, external setup, owner latency | `docs/19-build-order.md` 6, 11; `docs/build/SEQUENCE.md` 3 | Confirmed fact |
| RR-31 | Observed 2.5 review rounds per PR (batches 7 and 8); 5.2 session-days per calendar day | `WAVE1-BATCH7.md` section 10; PR timestamps | Derived conclusion |
| RR-32 | No unit implements an explicit ITSM non-goal | grep of 1,230 unit titles and acceptance | Confirmed fact |
| RR-33 | No unit implements time tracking beyond L1 | same | Confirmed fact |
| RR-34 | F20 batch 27 note and `ui/admin-integrations.md` 6a assumed Asks = intake | `docs/features/F20-integrations-git-slack-teams.md`; `docs/ui/admin-integrations.md` | Confirmed fact |
| RR-35 | F09-09 implements RULE-16 (one side of Q-ITSM-3) | `docs/features/F09-triage-my-issues-home.md` | Confirmed fact |
| RR-36 | SCIM has atom, entitlement, plan row, data-model columns; no owner, contract or unit | `docs/catalogs/permissions.merged.*`; `docs/04-phases.md`; `docs/16-editions-and-plans.md`; F19 | Confirmed fact |
| RR-37 | Four counted units say later (I55, I57, U-34, U39) | `work-units.csv`; `SKIP-LIST.md` | Confirmed fact |
| RR-38 | F21 outbound path counted; U32 `after` | `work-units.csv` F21 | Confirmed fact |
| RR-39 | F05-U10 acceptance vs `data-model/02` 3.6b | F05, data-model 02 | Confirmed fact |
| RR-40 | FC T11 was wrong about RULE-55; corrected | `docs/features/F21*.md:1086` | Confirmed fact |
| RR-41 | AWS SDK not in `go.mod` or the licence audit | `draqen-api:go.mod`; `DEPENDENCY-LICENCE-AUDIT.md` (repository root) | Confirmed fact (absence); Unverified (licence) |
| RR-42 | U64 hourly tick unwired until U23 and U24; U66 +1 epoch residual; F00-U104 not a numbered unit | F00 as-built notes; `WAVE1-BATCH8.md` | Confirmed fact |
| RR-43 | U29: which of the 17 exemptions the owner approved before merge is unknown | DR PD-SEC-4 | Unverified |
| RR-44 | Mock: 101 `page.jsx`; gaps listed in section 8.4 | fresh clone of `draqen-mock-ui` `5449a71`; Part D | Confirmed fact |
| RR-45 | The owner's local checkouts are stale (values from the task brief) | not inspected | Unverified |
| RR-46 | "Limited named start under conditions" (section 11) | sections 4 to 6 | Derived conclusion |
| RR-47 | Next review gate G1 to G17 | section 12 | Proposal awaiting owner approval |
| RR-48 | Whether Neon keys, `AWS_CI_DEPLOY_ROLE_ARN`, `GITLEAKS_LICENSE`, merge queue are set | not queried | Unverified |

### 10.2 Validation

Commands were run from `docs/` of the review worktree (scripts that regenerate tracked files were run on a scratch copy outside the repository; no tracked file other than the documented ones changed). Actual results are recorded in RF section 11.3.

## 11. Owner decisions still required

De-duplicated. Each is open; this report records options only where a document already does ("options recorded in ..."), and chooses no default.

| # | Decision | Register id | Options and where recorded |
|---|---|---|---|
| 1 | Go for UI coding, and its conditions | none yet (gap) | Not recorded; HANDOFF 3, TODO 2 |
| 2 | Internal request object model; intake configuration and plan; rotation rule; forms and templates; on-call providers; SLA/customers/CSAT; alert intake; public status page | Q-ITSM-1 to Q-ITSM-8 | `DECISION-REGISTER.md` section 5 |
| 3 | Time tracking L2 to L5: documents, release, approval before billing, entitlements, timers, periods, locked periods, rates, leave, L1 gaps, customer statements, payroll | Q-TT-1 to Q-TT-12 (CAP-TT-9 proposes an order) | `DECISION-REGISTER.md` |
| 4 | F01/F02 start gate wording (B39-11 against WAVE1-BATCH7) | RF Q-29 (IR K-05, C-110) | `WAVE1-BATCH7.md`, ANS B39-11 |
| 5 | U15 Floci smoke split from U15 (and batch 8 questions 1 to 5) | PD-KIT-4 (RF Q-28) | `WAVE1-BATCH8.md` section 9 (recommendations recorded, not decisions) |
| 6 | ADR statuses (004, 005, 006, 009, 013, 014; 015) | PD-INF-3, PD-INF-4, RF Q-19, Q-21 | `adr/`, DR |
| 7 | AWS sandbox ceiling and spike schedule | PD-INF-1 | USD 98 proposal in DR and TODO 7.6 |
| 8 | Neon production project, plan and credentials; S4 step 12 | PD-INF-2 | DR, TODO |
| 9 | Required status checks on `main`, AWS role trust, `deploy-dev` approvals, `gitleaks` | PD-INF-7 | DR |
| 10 | SCIM owner and release | RF Q-09 | DR NG-1, RF section 4 |
| 11 | Units marked post-launch but counted (F27-I55, F27-I57, F22-U-34, F04-U39) | none yet (new, section 3.2 rank 16) | `SKIP-LIST.md` section 2 |
| 12 | F21 two-way sync and Jira Server and Data Center timing | RF Q-11, Q-12 | RF section 4 |
| 13 | F05 ancestor rollup timing | Q-TT-10 (FC T21) | DR |
| 14 | API conventions X5, X6, X8, X10; SKIP-LIST O11 (F00-U74) | PD-API-1; O11 (no id) | DR; `SKIP-LIST.md` |
| 15 | Owner of each base migration set; mapping of "database-only parts" | none yet (new) | Part C 3.2 / section 6.2 |
| 16 | Definition of `reviewed` for feature docs | none yet (IR DR-01 to DR-11 proposed) | `18-parallel-build-plan.md` |
| 17 | AWS SDK dependency approval for U15 | none yet (new) | |
| 18 | U29 per-table exemptions; tenant binding; batch 7/8 residuals | PD-SEC-3, PD-SEC-4, PD-SEC-5 | DR |
| 19 | Counsel reviews | PD-LEG-1 | DR |
| 20 | Gate failure schema M04; issue type edits; F04-U31 split; hierarchy picks; sync scope sizing | PD-KIT-1, PD-DAT-1, PD-API-2, PD-HIE-1, PD-UI-1 | DR |
| 21 | Plan matrix, SLA plan placement, customer tiers waves | PD-TIME-2, RF Q-03, Q-05 | DR |
| 22 | AI, Loops, MCP, extension platform scope | RF Q-15 to Q-18 (AIX-1 to AIX-11) | DR |
| 23 | Jira migration scope and acceptance criterion | RF Q-10 | RF |
| 24 | S11 brief | PD-INF-5 | DR |
| 25 | F00-U104 numbering; DR-09 approval rule for follow-up units | proposal (IR DR-09) | IR |

## 12. Recommended next review gate

**Proposal awaiting owner approval. No dates are promised. None of the conditions is an owner decision, and none changes an estimate, unit, contract or release placement.** The gate would be met when the evidence column can be shown; a later review would then re-run the class counts.

| # | Condition (PA) | Evidence that would show it | Source |
|---|---|---|---|
| G1 | Record answers to the five questions of `WAVE1-BATCH8.md` section 9 (PD-KIT-4) | ANS rows; U61, U67, U69, U71, U101 reclassified | Part C |
| G2 | State the F01/F02 start gate once, as unit ids | One text in B39-11, WAVE1-BATCH7 and ROADMAP | Part C |
| G3 | Name the owner unit of each base migration set of data-model 01 to 06; map "database-only parts" to unit ids | Unit rows or an owner answer; class 4 count falls | Part C, Part D |
| G4 | Answer batch 8 question 3 (split Floci smoke from U15). Separately, an owner question: whether the prose requirement of U15 for U23 should change. In the graph U23 hard-depends on U15 and U21, so U23 is startable only when both are merged or the owner approves a plan change | ANS rows; merged U15 and U21, or an owner-approved plan change | Part C; `work-units.json` |
| G5 | Register the UI coding go as a decision with an id and conditions | DR row and ANS row | Part C |
| G6 | Answer PD-API-1 and SKIP-LIST O11 (and the contract naming rule O12); add O11 to the register | ANS rows; F28-U01 startable; the 20 contract-gated units of section 5.2 can then start once F28-U01 merges | Part C |
| G7 | Define `reviewed` for feature docs; record each feature's review status | Definition and status lines | Part C |
| G8 | Take feature batches in the ROADMAP order, each after its contract unit and base-migration unit | Batch plan | Part C |
| G9 | Replace feature-level references behind soft edges with unit ids (F26-U01, F08-U05); correct `SEQUENCE.md` 3 | Edited rows, regenerated `work-units.json` | Part C |
| G10 | Publish the start-ready count (16, or 12 without caveats; Appendix A) next to "dependency edges satisfied" (123) in the batch plans | Plan text | Part C |
| G11 | Plan batches with observed review cost (2.5 rounds per PR; combined-tree check; CI 16 to 19 minutes) without changing unit sizes | Plan text | Part C |
| G12 | Decide PD-INF-1 and PD-INF-3 as separate answers; run the local parts of S9 and S10 first | ANS rows; S9 and S10 reports | Part C |
| G13 | Settle the CI assurance items: required checks, integration job tag, `dq gen --check` | `gh api` output; job changes | Part B (D18, D19, D12) |
| G14 | Reconcile the S4 step 12 record (run it or mark it unverified everywhere) | `S4-report.md`; aligned HANDOFF, SKIP-LIST, batch 8 | Part B (N-1) |
| G15 | Decide the four counted "post-launch" units and the F21 outbound gate | ANS rows | Part D |
| G16 | Answer Q-ITSM-1, Q-ITSM-2, Q-TT-1, Q-TT-2, Q-TT-4 and Q-09 so specifications can start | ANS rows | Part D |
| G17 | List the 8 planned contract fragments that no file yet represents | Docs list | Part D |

## Recommendation on whether production implementation should begin

**Broad production implementation: no (derived conclusion).** Only the platform kit exists, it cannot run, 34 contract files are mostly placeholders, no unit owns the base database schema of identity, issues, planning or the service desk, the UI repository is a failing scaffold, and 393 units wait on owner decisions, 302 of them on one decision that has no register id.

**A limited, named start under conditions: derived conclusion.** The units that can start are the 16 of section 5.1, led by the platform kit pieces that need neither AWS nor an open decision (U21, U28, U31, and the pure-Go part of U15 once the owner approves the split and the SDK dependency; F00-U27 only after its order against F28-U01 is confirmed, section 5 condition 5), and the feature units without a contract dependency, on the conditions of section 5 (fresh `origin/main` rather than the stale local checkouts, and the confirmation named for each of the four caveated rows). **Two starts are distinguished: (A) a platform-only start of the class 1 units, which does not need the UI coding go and must not start UI implementation; (B) a production UI start, which needs the owner's UI coding go and its recorded conditions, platform readiness and the other existing gates.** Neither start is granted by this report. The contract, fixtures and mock units of features (20 units, section 5.2) wait for F28-U01 and the contract naming rule, and F01 and F02 for their open gate. The sequencing in section 4 and the gate in section 12 are proposals. **The final decision on whether and what to start is the owner's.** Nothing here removes, defers or re-scopes any approved capability.

## Appendix A. Class 1 audit (documentation only; review round 1)

**Why this appendix exists.** The first draft quoted class counts from an intermediate script whose lists were not retained. This appendix makes class 1 independently reproducible and states what cannot be reproduced.

**Inputs.** `docs/tools/work-units/work-units.json` (1,230 units, read only); the merged set: the 59 F00 units whose pull requests are merged on `draqen-api` `45c7ddf` (read from the merge commits: U00 to U14, U16 to U20, U22, U25, U29, U40 to U42, U48, U52, U55 to U59, U62 to U66, U72, U73, U75 to U77, U79 to U83, U85, U87, U88, U95 to U100, U102, U103) plus F27-I47: 60 units, 60.5 session-days (DC for the unit-to-pull-request mapping); unmerged F00 units (37): U15, U21, U23, U24, U26 to U28, U30 to U32, U43 to U47, U49 to U51, U53, U54, U60, U61, U67 to U71, U78, U84, U86, U89 to U94, U101. The batch plans `docs/build/WAVE1-BATCH4.md`, `BATCH5`, `BATCH6`, `BATCH7`, `BATCH8`; `DECISION-REGISTER.md`.

**Rule for class 1 (a unit is class 1 only if all hold).** (1) Every hard and soft dependency of the unit in `work-units.json` is merged. (2) No open register decision or `PROPOSAL awaiting owner` row names the unit. (3) No foundational specification is missing for it. (4) It needs no API fragment that is a placeholder. (5) No batch plan gates it on a named unmerged prerequisite. Conditions 2 to 5 were applied by reading the register and the batch plans for the listed units; they are not a full read of every unit row (UV, as in section 4.1). Review round 1 re-applied condition 5 and found the 20 units of section 5.2.

**Result.** 16 class 1 units, 12.0 session-days; 20 units, 15.0 session-days, moved to 2b; the first draft's 36 units total 27.0 session-days. Condition 1 holds for all 36 (checked by script against the merged set; no soft dependency exists on any of them). Hard-graph descendants of the 20 moved units: 428 units, of which some were in class 2a (the lists were not retained, so the 2a upper bound and 2b lower bound of section 4.2 cannot be tightened, UV).

| Unit | Title | Hard dependencies (all merged) | Gate evidence | Class |
|---|---|---|---|---|
| F00-U21 | Config drafts and versions engine | U05, U12, U14, U20 | none found in batch plans | 1 |
| F00-U27 | Contract and conformance harness | U04, U07 | `WAVE1-BATCH5.md` 31 (reads F28-U01 output); `WAVE1-BATCH7.md` lists it as a fill-in. Prerequisite before starting: its order against F28-U01 is confirmed, or F28-U01 has merged | 1 (caveat) |
| F00-U28 | Fixtures, seed hooks, mocks | U07 | none found | 1 |
| F00-U31 | Performance and soak harness | U10, U11, U13 | none found | 1 |
| F04-U03 | Ports and mocks | U00 | none found | 1 |
| F05-U01 | Richtext schema, normalise | none | none found | 1 |
| F15-U02 | Clock: calendar compile, wall and DST spans | none | none found | 1 |
| F18-02 | Definition model and schema | none | none found | 1 |
| F19-06 | SSRF-safe sender | none (external: crypto) | PD-SEC-1 D-auto-9 may be open | 1 (caveat) |
| F20-U05 | safehttp | none | none found | 1 |
| F22-U-27 | Docs: security levels UI spec | none | none found | 1 |
| F24-01 | Normalise, token syntax, tolerant scanner | none | none found | 1 |
| F24-05 | Provider interface, registry, errors | none | none found | 1 |
| F27-I01 | CDK app scaffold and config schema | none | PD-INF-6 may shape the schema | 1 (caveat) |
| F27-I10 | Go `obs` package | U00 | none found | 1 |
| F29-U01 | Contract, schemas, DTOs | none | contract unit outside F02 to F25; whether the F28-U01 gate applies is not stated | 1 (caveat, UV) |
| F02-01 | OpenAPI contract and mock handlers | U04 | `WAVE1-BATCH4.md` 44, `WAVE1-BATCH5.md` 43; F01/F02 gate | 2b |
| F03-01 | Contract and mocks | U04 | `WAVE1-BATCH4.md` 44 | 2b |
| F06-17 | Contracts and contract tests | U04 | `WAVE1-BATCH4.md` 44 | 2b |
| F07-U01 | Contract, schemas, fixtures skeleton | U04 | `WAVE1-BATCH4.md` 44 | 2b |
| F08-U01 | Contract file and mock handlers | U04 | `WAVE1-BATCH4.md` 44 | 2b |
| F09-01 | Contract and mocks | U04 | `WAVE1-BATCH4.md` 44 | 2b |
| F12-U02 | Contract and mocks | U04 | `WAVE1-BATCH4.md` 44 | 2b |
| F23-U1 | Contract, mocks, fixtures | U04 | `WAVE1-BATCH4.md` 44 | 2b |
| F25-U02 | Contract file and generated stubs | U04 | `WAVE1-BATCH4.md` 44 | 2b |
| F28-U40 | Contract README and naming rule | U56 | `WAVE1-BATCH4.md` 44 (waits for F28-U01 and the naming rule O12) | 2b |
| F06-18 | Seeds, fixtures and mocks | none | batch 6 to 8 row: contract and mock units of F02 to F25 | 2b |
| F10-U-F10-02 | Contract and schemas | none | same row | 2b |
| F13-KB-02 | Contracts and conformance harness | none | same row | 2b |
| F14-U-02 | Fixtures, mocks, seed | none | same row | 2b |
| F14-U-03 | OpenAPI contract and generated stubs | none | same row | 2b |
| F15-U18 | Contract file, generated types, contract tests | none | same row | 2b |
| F16-U02 | OpenAPI contract and generated types | none | same row | 2b |
| F20-U01 | Contract, schemas, DTOs | none | same row | 2b |
| F22-U-25 | Seed, fixtures, mocks | none | same row | 2b |
| F01-U01 | Contract and generated route table | none | F01/F02 gate (`WAVE1-BATCH7.md` section 2; B39-11); batch 7 says F01 and F02 units are not counted as unblocked | 2b |

**What cannot be reproduced (UV).** The class 2a, 2b, 3 and 4 membership lists, the register-row mapping behind the 393 class 3 units and the 108 free-text base-migration references behind class 4 came from the Part C script and notes that were removed (R-34). Their counts are carried as estimates. The hard-ready figure is reproducible (section 2.4). No build tool, work unit or script was added or changed to improve this.
