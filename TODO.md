# Draqen TODO (written Dec 3 2026)

Prioritised checklist of everything open. **Who:** `A` = assistant (a session), `O` = owner. `[ ]` open. Companion: `HANDOFF.md` (state and rules), `ROADMAP.md` (phases and order). Every recommendation below is the assistant's proposal awaiting owner unless the line says owner-approved. Record each answer as the next numbered batch (40, ...; batch 39 recorded the answers to 7.1 and 7.2) in `docs/features/DECISIONS-ANSWERED.md`, then patch the docs it touches.


## 0. Next session: do these first (written Dec 5 2026)
- [ ] (A) BATCH 14 PART 4 (Dec 9 2026): api main `83d10707`; #105 to #114 merged (F24-05, F24-03, F18-04, test and CI reliability, F28-U01 paste, F24-09, F00-U110, F27-I01). Follow-ups, open owner questions (translation idempotency durable?, plan-usage source, git fields and `rule.name` taints, `x-permissions` convention, SDK path convention, U67 grants, `ftp:`/`tel:`/`sms:` protection, `ToMarkdown` resolver variant) and the six proposed next units (F24-06, F27-I48, F27-I51, F27-I58, F27-I59, F20-U01): `docs/build/WAVE1-BATCH14.md` sections 16 to 21. Re-run `npm audit` for `deploy/cdk` in CI with a reviewed exception list (A). F00-U69 in progress; F00-U67 follows it.
- [x] (A) BATCH 14 PART 3 (Dec 8 2026, superseded by part 4): api main `c71817cf`; #97 to #104 merged (U119, U114 redo, F24-02, F18-03, obs fix, U120, F05-U02, F24-04). Follow-ups and the four proposed next units (F24-03, F18-04, F24-05, F00-U69): `docs/build/WAVE1-BATCH14.md` sections 10 to 14. Owner questions: resolved Markdown variant for F05-U37; protect `ftp:`, `tel:`, `sms:` in F24-04?
- [ ] (A) BATCH 14 PART 2 (Dec 8 2026): api main `51d287d2`; #95 U117 and #96 U115 merged (S3 adapter not wired). F00-U30 still blocked (LimiterStore parked, SnapshotLoader needs F02-48, wiring unit proposed not counted); U108 to U111 held on F03-37; UI closed. Owner items: `docs/build/WAVE1-BATCH14.md` section 9.
- [x] (O) Batch 52 (Dec 8 2026): U114 resized M 1.0 and redone (api #93 superseded), U119 wiring unit counted (M 1.0), nil-workspace path, DLQ trust boundary and `MIGRATE_ON_BOOT` answered. Counts 1,258 units, 1,467.0 days, critical path 28.5 days.
- [x] (O) Jobs pointer runner counted as its own unit F00-U120 (M 1.0, batch 54; scheduled after U119, before enabling SQS queue mode). Counts 1,259 units, 1,468.0 days. SQS job delivery stays off until U120 is built.
- [x] (A) U120 built (api #102), U119 built (api #97).
- [x] (A) U119 wiring and the U114 redo built (api #97, #98); default `dq` build has no pgx, `-tags ops` adds `dq migrate`.
- [x] (O) Facet panel (F07b) questions D-F07b-1, 2, 3, 4, 6 answered with the recommended readings (batch 53).
- [ ] (A) BATCH 14 SYNC (Dec 8 2026): api main `a1b6be37` (#89 U74, #92 U113, #91 U116, #94 U118, #90 merge-tool security fix merged; #93 U114 parked). Counts unchanged. Details: `docs/build/WAVE1-BATCH14.md`.
- [ ] (O) Decide: U114 `LimiterStore` design (migration with `SECURITY DEFINER` functions, probably S to M); U113 nil-workspace system path; U116 trust boundary and workspace-less events.
- [ ] (A) Propose a counted wiring unit for `OnCatchUp`, `CatchUpDue`, `DeadRecorder` and `PgSource` in the `cmd/` binaries (no row exists; do not count it before the owner decides).
- [ ] (A) BATCH 50 SYNC (Dec 7 2026): owner interview recorded as `DECISIONS-ANSWERED.md` batch 50 (B50-1 to B50-19); ten new feature documents and `build/WAVE1-BATCH13.md` merged (see `HANDOFF.md` section 0, block "BATCH 50 SESSION"). Heads: api `ae760802`, docs main = merge of `docs: batch 50 sync`, ui `042c05fb`, mock-ui `0333dcb0`. Counts unchanged (1,239 / 1,450.0 / 28.5).
- [x] (O) Counts confirmed Dec 7 2026 (batch 51): 1,257 units, 1,465.5 days, critical path 28.5 days; the 41 `after` units are listed, uncounted, provisional.
- [x] (A) Unit tables rewritten into the tool layout and rows added (batch 51 PRs); `PROPOSAL_DOC_FILES` is empty.
- [ ] (O) Still open: elkjs stub licence, `draqen-ui` lockfile, AWS trust policy, `GITLEAKS_LICENSE`, `draqen.dev`, ADR-005/006/009, D-MC-12 and D-MC-16, and the open decisions of the new documents (D-F07c to D-F09b, section 14 or 15 of each).
- [ ] (A) api #88 (F00-U107 replacement) merged as `08cf6e76`; HANDOFF, ROADMAP and WAVE1-BATCH12 synced. Still open: as-built paragraph in F00; wiring of `OnCatchUp`, `CatchUpDue` and the shared limiter only with the consumer registry unit and the idempotency check (B50-19).
- [ ] (A) Docs follow-ups noted in the session: F05 RULE-53 text versus the owner reading "ancestor rollups after launch" (B50-5); catalogue addenda for the new atoms and events; mock rows for the facet panel (M-MENU-22) and the H-entries.
- [ ] (A) BATCH 48 REFRESH (Dec 7 2026): heads api `ae760802`, docs `0790b069` plus this PR, ui `042c05fb`, mock-ui `0333dcb0`. Full state: `HANDOFF.md` section 0.
- [ ] (A) F00-U107: #86 merged; #87 closed as superseded; stateless catch-up #88 (head `7f7e0514`) merged as `08cf6e76` after 9 review rounds. Residual risks: instance-stream commit ordering unproven; first sight of a stream replays every retained relayed row once (handlers idempotent); low follow-up: end settlement can use the remaining parent budget, so pending rechecks may exceed their half share (the quarter-call cap holds). `OnCatchUp` and `CatchUpDue` are not wired in the checked-in worker (wiring needs F00-U118). Verify shas with `git ls-remote`.
- [x] (O) Batch 48 (Dec 7 2026, recommended answers): extension names Option A, `contract/out/` and RULE-1/D-14, OPEN-3 and OPEN-4, `dq dev --stub` as U26 interim (row NOT complete), MinIO tags UNVERIFIED, kin-openapi test builds only. See `DECISIONS-ANSWERED.md` batch 48.
- [ ] (A) F00-U74 is unblocked by B48-1 (no code started); then the `developer-platform.yaml` paste and F28-U39.
- [ ] (O) NOT decided: elkjs stub licence and `draqen-ui` lockfile (ask only these two); counts for the six follow-up units (Postgres `flags.Source`, `LimiterStore`, S3 adapter, SQS DLQ recorder, migrate entrypoint, events consumer registry).
- [ ] (O, external) AWS trust policy (read the actual OIDC `sub` claim, immutable format), `GITLEAKS_LICENSE`, `draqen.dev` ownership; `deploy-dev` deferred by the owner.
- [ ] (A) Candidates after U107: F00-U30 (needs real-server ports), U108 to U111 (blocked on F03-37); UI stays closed.
- [ ] (A) BATCH 12 RESULTS SYNC (Dec 6 2026): api main `99e02861` (#85 F28-U01 merge tool, partial); docs main = merge of `docs: batch 12 sync (F28-U01 partial) and extension-names brief`. Details: `docs/build/WAVE1-BATCH12.md`.

- [ ] (A) BATCH 11 RESULTS SYNC (Dec 6 2026): api main `39217e9f` (#82 U27 `5b04e4dc`, #84 U112 `d3f2a040`, #83 U26 `39217e9f` merged after #81); docs main = merge of `docs: batch 11 results`. Details, open items and next-wave candidates: `docs/build/WAVE1-BATCH11.md` sections 6 to 9. U24, U26 (acceptance NOT fully met), U27 and U112 are built.
- [ ] (O) **F28-U01 is only partly built** (merge tool merged in api #85; `developer-platform.yaml` open; earlier note from api #82): the UI conditional go is not met; F28-U01 (contract merge) must merge before UI, U78 and the contract units. Decide whether to start it (class 3: PD-API-1 and SKIP-LIST O11).
- [ ] (O) Answer the open items of #82, #83 and #84: approve the kin-openapi set (test builds only); accept `dq dev --stub` as the interim for the U26 clauses (real health under 60 s, `dq up` deploy and smoke) or keep the row open; pick a MinIO and mc replacement or mirror (tags UNVERIFIED); the U112 deviations and OPEN-FK-1 to 4; Schemathesis hook or CI job; the platform router emitting only `X-Request-Id` (7 headers missing). Edge B47-5 (`F00:U112` before F02-48 and F14-U-44; critical path 28.5 days, 19 units) is an assistant proposal, revert if unwanted.
- [ ] (A) Before 2027-01-31: a tagged integration test (the `integration-postgres` allow row remains; the real `dq gen --check` is done and its row removed). Also: U26 and U27 row wording; `dq migrate` pgx versus F28-U19 'no database import'.
- [ ] (A) BATCH 11 SYNC (Dec 5 2026): api main `b2d90fa8` (#80, #81 U24 merged); docs main = merge of `docs: batch 11 sync (U24) and wave plan`. Details, open items of #81 and the candidate table: `docs/build/WAVE1-BATCH11.md`. U24 is DONE.
- [ ] (O) Review and answer the open items of #81 (no Postgres ports, B46-1 SQS workers, S3 object store, DLQ recorder, migrate entrypoint, consumer registry, scheduler dial, FIFO URL, events worker relay reading, cold start measure) and the `lockorderlint` budget raise 3M to 8M.
- [ ] (O) Approve (or change) the proposed wave 2 of batch 11: F00-U107 (design note first), F00-U26, F00-U27 (adds kin-openapi), F00-U112; held: U30 (needs U26 and the binary open items), U108 (needs F03-37), U109 to U111 (need U108). Follow-up proposals without a unit row (Postgres flags.Source, api LimiterStore, S3 adapter, DLQ recorder, migrate entrypoint, consumer registry, F00-U104) need counted rows: owner approval of the counts first.
- [ ] (A) Licence audit: read the LICENSE files of the ten AWS modules not read in the Dec 5 probe (imds, configsources, endpoints/v2, v4a, accept-encoding, presigned-url, signin, sso, ssooidc, sts); re-check when s3 or kin-openapi is added.
- [ ] (A) Docs correction: U25 row wording (already merged in batch 2); U107 row `paths` lacks the `outbox_relay_state` migration.
- [ ] (A) (older) BATCH 10 SYNC (Dec 5 2026): api main `473e66c9`; docs main = merge of `docs: batch 10 sync`; no open pull requests after it. Verify heads first. Details and open items: `docs/build/WAVE1-BATCH10.md`. Batch 10 itself is DONE (U105, U15, U21, U23, #75); the older "Next: batch 10" line below is historical.
- [x] (O) Decided Dec 5 2026 as batch 46 (recommended answers B46-1 to B46-9): SQS fence design, job-ID, standard-queue dedupe, DLQ recorder failure, big numbers, config engine API shape, API-profile transaction-only queue, `config_epochs` deviations; ADR-013 and ADR-014 Accepted under the S9 conditions (D-MC-12, D-MC-16 wait for S11). F00-U107 was counted by the owner in batch 47 (Dec 5 2026).
- [ ] (O, external) Apply the AWS role trust policy: read the actual OIDC `sub` claim first (immutable format with owner and repo ids, `repo:<owner>@<OWNER_ID>/<repo>@<REPO_ID>:environment:dev`; the #74 body uses the older form and may not match). [x] The `dev` deployment-branch rule is verified (only `main`, owner as required reviewer; Dec 5 2026, read-only).
- [ ] (O, external) `GITLEAKS_LICENSE`; `draqen.dev` ownership; dependency licence audit including the AWS SDK.
- [x] (O) Batch 47 (Dec 5 2026): counting F00-U107 and splitting F00-U106 (U108 to U112) approved; new totals 1,239 units, 1,450.0 session-days, critical path 27.5 days. Sizes and boundaries are the assistant's proposal. [ ] F00-U107 is built after its design note. `deploy-dev` approvals are deferred by the owner ("deploy-dev we can do later").
- [x] (A) Batch 11: F00-U24 DONE (api #81, `b2d90fa8`); U26 and U30 next per `WAVE1-BATCH11.md` (U30 after U26).
- [ ] (A) Before 2027-01-31: real `dq gen --check` (DONE in U26, row removed) and a tagged integration test (the `integration-postgres` row remains). Optional: fix the `none` tag collision of the integration guard.
- [ ] (A) Next code candidates (not approved): F00-U24 mains (carry the U23 and U15 hand-offs), then U26 and U30; check U25 scope against main; U108 to U112 (split of U106) and F01/F02 database-only parts (gate B39-11 met); UI stays closed (conditional go: F26-U01 scaffold only).
- [ ] (A) Process: subagents keep scratch in one directory and clean up (Go cache about 36 GB, temp clones); report free disk.
- [ ] (A) (older line) Verify heads with `git ls-remote` for all four repos (api `1a6dca42` at the end of the Dec 5 session, docs main moves with each merge; ui `baadc5ac`; mock `5449a713`) and list open PRs: expected only `draqen-docs` #15 (HELD for counts); `draqen-api` #74 (CI honesty) is MERGED.
- [x] (O) Counts of docs #15 confirmed Dec 5 2026 (1,230 to 1,234 units; 1,435.0 to 1,445.0 days; critical path 22.0 to 27.5 days, three implicit edges; base migration units sized L as drafted; owner docs chosen by the assistant), ANS batch 45. [x] (A) #15 merged (docs main `7f4f515e`); Floci split of F00-U15/U30 and the O12 renames applied (batch 45 PR).
- [x] (A) api #74 reviewed (verdict MERGE) and merged Dec 5 (`1a6dca42`). [ ] (A, optional) small follow-up PR for the five non-blocking review points (see HANDOFF section 0). [ ] (A) before 2027-01-31 implement `dq gen --check` and a tagged integration test (allow rows expire). [ ] (A) verify the `dev` environment deployment-branch rule (the main-only IAM restriction depends on it). (O) Apply the IAM trust policy from its body (repo `manish96170/draqen-api`, ref `main`, environment `dev`); set `GITLEAKS_LICENSE`; verify `draqen.dev`.
- [x] (A) (done, batch 46) Run the local part of S9 (`docs/spikes/`), report, then propose the ADR-014 and ADR-013 acceptance texts; D-MC-12 and D-MC-16 wait for S11.
- [ ] (A) Next: batch 10 plan = F00-U105, F00-U21, pure-Go U15, then U23; decide with evidence which held batch 9 units (U28, U31, F04-U03, F15-U02, F24-05, F27-I10) get row corrections.
- [ ] (A, owner approval of the figures first) cdk diff and cost estimate for the USD 98 AWS ceiling; the CDK app is F27-I01 (open: PD-INF-6 AWS account count).
- [ ] (O) Still unanswered (see `docs/review/stage1/OWNER-DECISION-PACK.md` and `DECISION-REGISTER.md`): Q-ITSM-3 to 8, Q-TT-3 and 5 to 12, PD-SEC-3 to 5, PD-LEG-1, ADR-004/005/006/009, U29 per-table approvals (B39-12), F21 migration timing conflicts, AI/Loops, MCP write and outbound connectors, extension runtime and marketplace (all pending).
- [ ] (A) Backlog proposals: F00-U104, queue claim acknowledgement design, the reaper `lease_expired` event for never-started claims, golangci/lint residuals, `tenantctxlint` variants.
- Housekeeping: stale worktrees under the system temp opencode folder (`impl-*`, `docs-*`, `prep*`, `merge7`, `verify-*`); `review/` evidence is untracked in the root checkout; do not commit it without the sanitising scan.

## 1. Immediate next actions (in order)
### 1.1 Verify state (A)
- [ ] Run the commands of `HANDOFF.md` section 10; confirm `draqen-api` main is `45c7ddf` (read Dec 4 2026 after #61; note what moved since), no open pull requests in any of the four repositories, docs main contains this branch once the owner merged it.
- [ ] Confirm Docker (`colima start` after a reboot), disk space and the owner's containers are untouched; confirm the GitHub account rule in the local handoff.
### 1.2 Docs sync for what merged without a sync (A): done in batch 38a (branch `docs/sync-pr51-pr34`)
- [x] Record PR #51 (limiter and relay definer follow-up, `8e544e5`, Dec 1) and PR #34 (F00-U29 security suite, `b093f51`, Dec 2) as a numbered batch: results, review rounds, as-built notes (F00 unit rows and 2.2, `data-model/01` 4.5 and `06` 13, `testing-strategy.md` 26a), the exemptions that remain until U97 lands and the marker file.
- [x] Refresh the `WAVE1-BATCH7.md` baseline (main `b093f51`, gate G0 merged, U29 merged), reorder the plan, rename the U85 migration (the follow-up used `...000520`), re-check the `skiplist.py` output (done; U85 proposal is now `...000620`, the other proposals renumbered to the merge order).
- [ ] **UNVERIFIED, owner to state:** find out which of the 17 U29 table decisions (`review/wave1-batch6/U29-TABLE-DECISIONS.md`) the owner approved before the merge; UNVERIFIED today (open: question 1 of batch 38a; the owner replied only "Recommended: tell me" on Dec 3 2026, which does not state it; recorded as B39-12, ask again with the assistant's recommendation: accept the merged exemptions, each has an expiry and a removal test).
### 1.3 Ask the owner (A asks, O answers)
- [x] 7.1 (batch 38) and 7.2 (batch 7 plan) answered Dec 3 2026 (batch 39), every recommended answer; the U29 question (1.2) and 2a stay open. [ ] Next: 7.3 to 7.6, five at a time.

### 1.4 Next step (Dec 4 2026; Proposed; delegated, batch 43)
- [ ] (O) Answer the five questions of `docs/build/WAVE1-BATCH9.md` section 9 (confirm the 5-unit platform-only batch; PD-KIT-4 answers; held units; `golang.org/x/text` and the docs unit; review capacity). The start was chosen under the owner's delegation (`docs/features/DECISIONS-ANSWERED.md` batch 43), which does not approve those details or any open decision.
- [x] **Owner answers of Dec 5 2026 recorded as batch 44** (`docs/features/DECISIONS-ANSWERED.md`, B44-1 to B44-20; every answer was the recommended one) for the pack rows UI coding go, base migration owners, AWS ceiling, PD-API-1 and O11, ADR-013 and ADR-014, U15 split, F01 and F02 gate, required checks, SCIM, the four counted post-launch units, PD-DAT-1, PD-UI-1, PD-HIE-1, PD-KIT-1, PD-INF-2, Q-ITSM-1 and 2, Q-TT-1, 2 and 4. Still open in the pack: Q-ITSM-3 to 8, Q-TT-3 and 5 to 12, PD-SEC items, PD-LEG-1, PD-INF-4 (the ADRs stay Proposed until their dependent code is reviewed).
- [x] (O) **Work-unit counts approved Dec 5 2026 (batch 45; O12 renames applied)** (drafted on another docs branch; ids and counts are Proposed): one migration unit per base set of data-model 01 to 06 and one for `config_drafts`, `config_versions`, `config_epochs`; F00-U74 (fragment-extension normalisation, S to M); the four post-launch units tagged after the first release (F27-I55, F27-I57, F22-U-34, F04-U39); the renames of `f21-data.yaml` and `f22-*.yaml` (SKIP-LIST O12).
- [ ] (A) **UI coding: not yet; conditional go.** F26-U01 scaffold may start once U23 has merged and F28-U01 is done (**F28-U01 is only partly built as of Dec 6 2026**); no feature UI before the contract paste check has run. Set the PD-UI-1 metrics and sizing assumptions from the first measured baseline at the UI go.
- [ ] (A) Run the **local part of S9** (Docker Postgres, no cost) first; afterwards edit the status lines of ADR-014 and ADR-013 to Accepted and record the D-MC defaults except D-MC-12 and D-MC-16 (wait for S11). Do not change those status lines before the S9 local part has run.
- [ ] (O) AWS spikes: the USD 98 ceiling takes effect only after the assistant shows the `cdk diff` and the cost estimate and the owner confirms; one spike at a time.
- [x] (A) Add the AWS SDK dependency of F00-U15 to `DEPENDENCY-LICENCE-AUDIT.md` (done Dec 5 2026 in the licence re-audit, section 'Planned, not yet a dependency'; re-check against the real go.sum when added). The Floci smoke is split out of F00-U15 into F00-U30 (done, batch 45), so the pure-Go part of U15 can start.
- [ ] (A) Release packaging: generate a full licence-text bundle in CI (every shipped module/package LICENSE text plus NOTICE files, for example `go-licenses` for Go and `license-checker` for npm) and ship it with any binary or bundle; add the NOTICE files of `aws-sdk-go-v2` and `smithy-go` when the AWS SDK is added. `THIRD-PARTY-NOTICES.md` is only an inventory (see `DEPENDENCY-LICENCE-AUDIT.md`, Distribution requirements). Must be done before any distribution.
- [ ] (A) Platform backlog: the claim-acknowledgement design for the queue claim double-fault window (accepted for now, B44-20; see the batch 9 flake notes).
- [x] **Batch 9 DONE Dec 5 2026** (run under the delegation of batch 43; not an owner approval): `draqen-api` #68 F24-01 `663dff58`, #69 F18-02 `5ccdc8cb`, #70 F05-U01 `9c489ff7`, #71 F20-U05 `cbc81e67`, #72 bouncer test fix `d7ab03ec`; `draqen-docs` #11 F22-U-27. Seven units held. See `WAVE1-BATCH9.md` section 10.
- [ ] (A) **Proposal, not approved:** draft docs-only row corrections for the held units (F00-U21 first) and bring them to the owner before anything is counted or started; the batch 9 questions are in `OWNER-DECISION-PACK.md` section 4 (O).
- [x] (A) Flake `TestInfrastructureLoadFailureCondemnsNoRow` (`internal/platform/queue`): verified under load (2 of 150 runs) and fixed by draqen-api PR #73 (merge `28e7d2c2`, Dec 5 2026): root cause was a product defect, a claim COMMIT that the server completed while the client saw a deadline error left the row running with an attempt charged; `claimOne` now releases the claim through the token-fenced release on fresh bounded contexts (3 tries). Residual (proposal awaiting owner): if the commit is lost and every release try fails too, the reaper path applies as before (requeue with the attempt charged, or dead-letter at max_attempts although the job never ran); closing it needs a claim-acknowledgement design with a schema or role change. Also open: the reaper still reports `lease_expired` for a stranded never-started claim. A first redesign (charge at start) was reviewed, found to move the window and break the heartbeat contract, and reverted. Evidence: `review/wave1-batch9/PR73-*.md`, `FRESH-CLONE-VERIFY.md`.

## 2. API repo work (`draqen-api`)
- [x] **Batch 7 DONE Dec 4 2026:** eight PRs merged on draqen-api, main `2893a7b7` (#53 U99, #58 U96, #56 U66, #52 U98, #54 U59, #59 U64, #57 U97, #55 U100); U85 dropped as a code PR and rescoped into batch 8 (#65); fresh-clone verification passed; see `docs/build/WAVE1-BATCH7.md` section 10.
- [x] GitHub Actions billing failure resolved by making the repositories public (Dec 4, batch 41): public repositories get free minutes. [ ] **Owner (O):** restrict the AWS role trust policy to repository `manish96170/draqen-api`, ref `main`, environment `dev`; approve a `deploy-dev` run only when a deploy is intended; set `GITLEAKS_LICENSE`; verify `draqen.dev` ownership; re-audit `THIRD-PARTY-NOTICES` (UNVERIFIED); lawyer review of the licence (the DRAFT banner stays).
- [x] **Required checks on `main` done Dec 5 2026** (by the orchestrator): `draqen-api` `main` requires `generate-and-lint` and `dbtest` (pull request required, 0 approvals, no force push, administrators not enforced). `smallfiles` is not among them (Not verified whether it is a separate context). The CI change for the two vacuous jobs (`dq gen --check`; the integration job with a tag no test has) is approved and in progress as a `draqen-api` pull request (number not recorded here: Not verified).
- [ ] **Owner (O) in IAM:** restrict the AWS role trust policy to repository `manish96170/draqen-api`, ref `main` and environment `dev`; the assistant provides the policy JSON (not yet written).
- [ ] **Owner (O), open questions from the batch 7 PR resolutions:** U64 hourly wiring with U23 and U24, delete-marker evidence gap (version-aware inventory or external journal), unauthenticated erasure, anchor retention sink; U96 mismatch F00 8.7 against data-model 4.5 (`draqen_system` has no grant on `setting_defs`) and the replacement of `settings_guard()` when the team, role and member tables exist; U59 shared inventory contract file and grammar gate; U66 cache bypass for writing transactions and authenticated tenant binding; U97 `Dropped` metric and stale-usage loss; U29 per-table question B39-12 (still UNVERIFIED).
- [ ] **Batch 8 (A):** merged Dec 4 (main `2e7bebb5`): #63 U103, #64 U20, #65 U85, #62 U57, #66 U65, #60 U83; then #61 U102 merged (main `45c7ddf`, 67 pull requests, none open; it had a `WaitGroup` reuse panic found by CI). Not started: U101, U21, U67, U69, U61. Owner questions: U85 deploy gate versus a `claim_consumer_inbox_v2` function; proposed F00-U104; companion test files (#61 nine, #62 thirteen, #64 testkit owner helper); U20 snapshot-cache inconsistency; see `WAVE1-BATCH8.md` section 10.
- [x] (merged in batch 7, Dec 4) **U97 marker file:** U97 must add `internal/platform/ratelimit/.u97-pgstore-landed`; the U29 suite then fails until the `rate_limit_buckets` seed-plan exemption and the inert `system_buckets` policy exemption are removed (A, with U97).
- [x] (merged in batch 7, Dec 4) **`system_buckets` contract migration:** the expand migration `...000520` keeps the policy because it may not DROP it; a later contract migration drops `system_buckets` on `rate_limit_buckets` once U97 lands, with the tests updated (A, with U97).
- [x] **golangci zero-baseline hygiene unit F00-U100 merged Dec 4 2026** (#55; real count 242; pinned v2.15.0 gate). Required checks on `main` (`platform-checks`, `dbtest`, `smallfiles`) is an owner GitHub setting (O).
- [ ] Batch 8 candidates: U20, U21, U23, U69, U65, U67, U15, U24, U30, F27-I02 (the last four need Floci or AWS), U60, U61, U57, U71, U78, U83 and the other owner-decision units (A, proposals in `WAVE1-BATCH7.md` section 2).
- [ ] Open code questions carried from batches 5 and 6 (`DECISIONS-ANSWERED.md` W1B5-2, W1B6-10): see 7.4.
- [ ] After the platform kit: F01 and F02 database-only parts start once U20, U21 and U23 have merged (approved Dec 3 2026), the Floci spike runs in parallel; then the order of `ROADMAP.md` section 3 (A).
- [ ] Contract fragments in `draqen-api/contract` are placeholders until the paste check (F00-U56, F04-U01, F19-01, F28-U01, F28-U39) (A).

## 3. Mock and UI work (`draqen-mock-ui`, docs rows in `docs/review/ui-design/MOCK-TODO.md`)
- [ ] Re-run `npm run check`, `npm run size`, the smoke scripts and record real numbers (A).
- [ ] Linear-first names (batch 28): MOCK-TODO row 16 is **done** in the mock (commit `d610f45`, `src/naming.test.js`; Stage 1 review Dec 4 2026); only the NAM rows still unsettled (NAM-2, NAM-7, NAM-8, see 7.5) and the generated hub manifest (`npm run hub:sync`) remain (A, after 7.5).
- [ ] Issue menu pass: M-KEY-1..3 and M-MENU-1..21 are **built in the mock** (commit `bed117d`, in `origin/main` `5449a71`; mock evidence, proposals awaiting owner); M-MENU-22 is partly built (view details panel and Slack row missing); the owner answers of 7.3 decide what is kept (A).
- [ ] Initiatives: M-INIT-1..7, none built (the mock is still flat, with four statuses and one initiative per project): multiple parents tree, project Initiatives property, status, priority, labels, lead team and private, resolve dialog, removed-links toast, Initiative labels page, roadmap group-by initiative, per-team project status override (A).
- [ ] Batch 38 items, owner-adopted Dec 3 2026 (batch 39), built after the first release: M-INIT-8..10 (Labels section, delete and convert dialog, Initiative filter and Promote) (A).
- [ ] MOCK-TODO items 4 to 9, 12, 15 (chart palette) still open; rows 1, 2, 11 and 16 are done (A).
- [ ] `draqen-ui`: scaffold only; run `npm install` and the tooling once the owner approves UI coding (A, O approval).

## 4. Docs work
- [ ] Docs sync items of 1.2 (A).
- [ ] `docs/spikes/README.md` sandbox section still describes a dedicated account and IAM JSON; adapt to the existing IAM user before the AWS spikes (A). (Its cross-references to `HANDOFF.md` section 5 were corrected to section 6 in the Stage 1 review, Dec 4 2026.)
- [ ] Known small gaps: ADR status lines (the ADR-008 mismatch in TODO 7.6 and SKIP-LIST U7 and O19 was corrected in the Stage 1 review; ADR-004, 005, 006, 009, 013, 014 and 015 stay Proposed and carry status notes); S8 brief and report H14 wording, `data-model/00` role names (`draqen_migrate` versus `draqen_owner`), `diagrams/A02`, `portability.md`, `testing-strategy.md` arms table not aligned to Neon default; `PLAN-FOR-REVIEW.md` and the Goldfish prompt quote old line counts (A).
- [x] Apply the owner answers of 7.1 to the docs: done in batch 39 (table `initiative_issue_labels` generated, 380 tables; atoms and events unchanged; units U-F10-81 to U-F10-91 stay after the first release).
- [ ] Re-run `build.py`, `skiplist.py`, `merge.py`, `db/build.sh`, `db/audit.py`, `naming-check.py` after every docs change and record the new totals in `HANDOFF.md` section 3.2 (A).
- [ ] S11 brief (fleet and PoolSet, schema-per-company limits) (A).
- [ ] Write the manual-check test cases (keyboard layouts, iPhone, VoiceOver, colour filters) into the test plan: owner moved them to the build and test phase, not launch blockers (A).

## 5. Spikes and infrastructure
- [ ] **AWS spikes S4, S6, S9, S10 (and S2, S2b confirmations):** write the CDK app and harness first (no cost), show `cdk diff` and the cost estimate, get the ceiling approved (7.6 item 1), run per `HANDOFF.md` section 6, destroy, prove an empty tag query (A, O approves).
- [ ] **Neon arms:** S4 remainder, S8 H14, S9 optional on the existing spike project; the owner exports the keys in the session environment only (O).
- [ ] **S12, S13** (briefs written, not run); **S11** (not written).
- [ ] **Evidence-ledger spikes S14 to S21:** run S14, S20, S15, S16 first (about 7 days) if the owner says yes (7.3 item 5; A).
- [ ] F27-I02 AWS bootstrap, U15, U24, U30: need the Floci or AWS spike plan (A).
- [ ] Rollup budget measurement for the adopted batch 38 mechanism (p95 under 300 ms at 100,000 issues) before any counter or cache (A, when the feature is built).

## 6. Owner actions (not decisions)
- [ ] Review and merge this docs branch (O). Merge the earlier docs branches if any are still open: none were open on Dec 3.
- [ ] Approve the AWS ceiling (USD 98 proposal) after `cdk diff` and the estimate (O).
- [ ] Neon: keys as environment variables of the session only; spending notification and consumption limit (O).
- [ ] Legal and counsel reviews: ban text, trial-abuse matching, licence, OCI terms (O).
- [ ] Run the Goldfish (EGM) review sessions: the plan review (pending), the `draqen-api` and `draqen-ui` re-review before later waves, one fresh round before going public (O).
- [ ] Manual checks listed in `docs/spikes/MANUAL-CHECKS.md` at build and test time (O).
- [x] GitHub repository settings: required checks on `main` (`generate-and-lint`, `dbtest`) done Dec 5 2026 (batch 44, B44-8); the IAM trust policy restriction stays an owner action.

## 7. Owner decisions waiting (deduplicated, each with the recommended answer)
Answered items are not repeated. "Rec" is the recommended answer.

### 7.0 Retention values (Dec 8 2026, batch 14 section 15): ANSWERED Dec 8 2026, all recommended (batch 55, B55-1 to B55-10); numbers provisional until counsel review (B50-9)
- [x] (O) R1 to R10 closed: owner "take all recommended" (`docs/features/DECISIONS-ANSWERED.md` batch 55). Applied in `data-model/06` 14.1 and 24.4 and the other documents; F00-U69 is READY once F00-U110 is built. Open only: counsel review of every number before a hosted launch (B50-9).

### 7.1 Batch 38 (issue labels on initiatives, delete with Convert, conversions): ANSWERED Dec 3 2026, all recommended (batch 39, B39-1 to B39-6)
1. Mechanism for the owner's five-minute idea. **Rec: computed rollup, one link row, detach instant** (not moving or copying issues).
2. Timing. **Rec: after the first release** (not a Linear parity feature; +10.5 session-days, +1 table if pulled forward).
3. Conversions. **Rec: Initiative to label only through the delete flow, Promote to initiative for projects, nothing else**; Initiative to project (b) would cost one more M unit; generic switching not recommended.
4. Name labels. **Rec: computed `Initiative` filter and column, no auto-created labels**; the evidence that would justify auto-labels is listed in batch 38 row B38-8.
5. History and limits. **Rec: deleted initiative history follows the 30-day trash then purge, Archive offered in the dialog; progress plus overdue count for labelled issues, health stays project-based; 20 labels per initiative, 5,000 projects per conversion.**
6. Confirmations (batch 37 and 38): the table name and adoption (380 tables) **rec yes if 1 to 5 are accepted**; team-scoped issue labels attachable **rec yes**; convert job atoms `initiative.delete` plus `label.create` plus `label.assign` **rec yes**; resolve request shape (body object with exact `link_ids`, 100-link cap) **rec accept**; timing and shape of label groups, `I-n` ids, initiative resources and undo of a resolve (U-F10-72 to U-F10-80, after the release) **rec accept**; keep the table name `project_labels` **rec keep**; private initiatives visible to several teams would need `initiative_teams` **rec no, keep lead team only**; one shared label set (decided by the assistant on delegation) **rec confirm**.

### 7.2 Batch 7 plan (`docs/build/WAVE1-BATCH7.md` section 9): ANSWERED Dec 3 2026, all recommended except the U29 point (batch 39, B39-7 to B39-12)
Items 1 to 5 below were approved as recommended; item 1's U29 sub-question and item 2a remain open.
1. Batch size and U29. **Rec: approve the 8 units (U99, U96, U66, U85, U64, U98, U59, U97; 6.5 days); the U29 rework is replaced by the merged suite; say which of the 17 table decisions you approved before #34 merged (batch 38a question 1) and who signs the approvals record (the owner).**
2. Migration names. **Rec: approve the renumbered proposals U96 `...000600`, U66 `...000610`, U85 `...000620` (only if SQL remains), U64 `...000630` with the rule that the merger renames a file merged out of order** (the follow-up took `...000520`).
2a. Authenticated tenant binding of `ops.read_outbox_envelope` and `ops.claim_consumer_inbox` (batch 38a question 2). **Rec: keep the context setting as a bug guard now, revisit with the AWS and Neon spikes.**
3. U64 now (L, integrity) and U66 replacing the body of `app.set_context` through `SET LOCAL ROLE draqen_definer` with an additive `db.TxInfo` field. **Rec: yes to both, second review round mandatory.**
4. CI hygiene unit and required checks on `main`. **Rec: yes, number the unit, accept the count change.**
5. After the platform kit: Floci spike session first or F01 and F02 database-only parts first. **Rec: start F01 and F02 database-only parts once U20, U21 and U23 merge, and run the Floci spike in parallel.**

### 7.3 Batches 33 and 34 (issue menu, hierarchy picks, ledger)
1. Remind me key `Shift+H` (keep `H` for inbox, triage, reviews). **Rec: (a).**
2. Make a copy in the first release train as fast-follow with every optional part off. **Rec: (a).**
3. Convert to project after the first release, original issue archived not deleted; Recurring issue stays unplanned until D14. **Rec: (a).**
4. View insights: Plus tier, after the first release, live queries with caps. **Rec: (a).**
5. Favorites folders, Drafts page, the `Y` copy chord, row chip defaults in the first release. **Rec: (a) accept all four.**
6. Hierarchy picks W1B7-H1 to H8 (depth counting with both ends, rollup rule, delete and restore behaviour, atoms and events, no plan gate on sub-initiatives, API shapes, importer, housekeeping fix). **Rec: accept all.**
7. Ledger: classification of a second push transport, a second collaboration profile and the `apiShape` option. **Rec: product features (owner decisions), so they stay INELIGIBLE.** Spikes: **rec run S14, S20, S15, S16 first.**
8. Other batch 33 items: Open in, reminder atom and bounds, estimate menu, saved-view menus, new atoms `me.reminders.manage`, `issue.clone`, `issue.convert`, plan key `view_insights`. **Rec: accept as written.**

### 7.4 Batches 29 to 32 (roles, platform kit, CI)
Recorded in `DECISIONS-ANSWERED.md` W1B5-2 and W1B6-10; recommended answer for each is the one in the RESOLUTION files under `review/wave1-batch5` and `batch6`, summarised here:
1. Roles and grants: tenant relay envelope loader and inbox claim boundary; partition grants (keep parity); U88 flush role (**rec keep `draqen_app` and amend the card**); extra `system.*` alert types in the outbox allow-list; relay checks id, type and workspace of lag alerts; `audit_payloads` redaction grant; Neon behaviour of the roles script (UNVERIFIED, test at S4). **Rec: accept the RESOLUTION recommendations.**
2. U13 and U15: F19 `eventproj` and the webhook consumer, S3 payload resolver wiring, `PublishFenced` implemented by U15. **Rec accept.**
3. U16: keep `New` plus methods, at-least-once ticks deduped by `jobs.id`, capacity per scheduler, hard wall bound in U24. **Rec accept.**
4. U63 `TestRolesMigrationGrant` fails by default (**rec yes**); U79 upper bound for `expires` (**rec one year**); U87 `Mode func(op)` and the list of operations that need a key; U88 licence verifier system path (F25), buffer loss on crash (**rec accept for the buffered path**), `lockorderlint` budget at 2.8 of 3 million steps (**rec raise deliberately when needed**), `usage_events` retention purge grant; U95 per-machine id file (**rec yes**), Windows liveness (**rec unix only**); #48 guard design (**rec keep as a leak detector plus a CI check**).
5. CI: golangci hygiene unit, required checks, `lint-lines` beside `smallfiles` (**rec keep both for now**), catalogue sync policy (**rec the owner syncs `catalogs-snapshot` at each batch**).
6. Data-model convention D-conv-1 (surrogate `id` plus `UNIQUE (workspace_id, id)` versus natural keys): **rec surrogate keys**. U19: store adapter and atomic reservation, `Subject.KeyID`, the 2,500 per hour workspace limit (UNVERIFIED), oauth/token limits per client and IP. API conventions X5 (402 or 403 for entitlement_required, **rec 403**), X6, X8. M04 gate schema, U03 Topics derivation, `authz.Plan` terms, `Deps.Middleware`, lintkit and allow-baseline approvals. **Rec accept the defaults recorded in the batch rows.**

### 7.5 Batches 26 to 28 (settings parity, hierarchy refinements, names)
1. Settings parity picks PAR-1 to PAR-9 (batch 26). **Rec accept.**
2. Hierarchy refinements: copy-once project, same-team rule, move carries children, epics off by default; Project lead and member sizing; page shapes; Pulse; release pipelines; team permission defaults (batch 27). **Rec accept; Pulse, release pipelines and team permission defaults stay after the first release.**
3. Exact new names NAM-2, NAM-7, NAM-8 (Release as the one name for Jira Version and Linear Release, Download apps, Asks overview, SLAs, Views, others). **Rec accept; `es` and `fr` names need a native reviewer (O).**

### 7.6 Older open lists
1. AWS sandbox ceiling USD 98 and the spike schedule (section 6). **Answered Dec 5 2026 (B44-7): approve after `cdk diff` and the estimate, one spike at a time.**
2. D-MC-1..16 multi-company defaults (schema tier timing, who may choose a silo, control-plane location, move pause 30 s target versus 5 s goal, max schemas per database needs S11). **Answered Dec 5 2026 (B44-5): accept the defaults except D-MC-12 and D-MC-16 (wait for S11).** (Stage 1 review Dec 4 2026: D-MC-1, the pooled default tier, and D-MC-2, the schema tier later, were already answered in batch 9, and D-MC-5 matches the batch 10 decision; only the remaining defaults are open.)
3. D-PRC-2..12 pricing defaults (Pro 8, Plus 16, Enterprise from 24, poll floors, idle-aware tick, Neon Scale for pooled production, PrivateLink). **Rec accept; re-verify prices at S4.**
4. ADR-013 and ADR-014 from Proposed to Accepted. **Answered Dec 5 2026 (B44-5): run the local part of S9 first, then accept ADR-014 and ADR-013; ADRs 004, 005, 006 and 009 stay Proposed until their dependent code is reviewed.** (ADR-008 is already Accepted: batch 17 D8, Nov 22, and the ADR file says Accepted; Stage 1 review correction Dec 4 2026. ADR-004, 005, 006 and 009 also stay Proposed; each has a status note in its file.)
5. S1 adoption-rule override ("proposed, owner to confirm"). **Rec confirm.**
6. F04-U31 split recommendation. **Rec accept the split when F04 is scheduled.**
7. API conventions X5, X6, X8 and X10 **answered Dec 5 2026 (B44-4)**; API contract numbers marked UNVERIFIED (mint limit, MCP workspace cap, limiter capacities) need the S8 re-run. **Rec re-run S8.**
8. Goldfish findings (`docs/review-findings.md`) once delivered: ask the decision column of each finding (A).
9. Licence: lawyer review, contact and governing-law placeholders (O).
10. Initiative rename of the label table or other renames: none requested.

## 8. Public-readiness pass (the four repositories became public on Dec 4 2026, batch 41; items not ticked remain open)
- [ ] Sanitising scan of `review/` (paths, ids, names) and commit it (A, then O reviews).
- [ ] Repository-wide scan for secrets, company names, account ids, absolute paths; dependency licence audit refresh; `THIRD-PARTY-NOTICES.md` current; lawyer-reviewed `LICENSE` (A, O).
- [ ] Outside review packs (owner runs them), one fresh Goldfish round, then the visibility decision (O).

## 9. Housekeeping
- [ ] **Back up `spikes-work/` (about 1.5 GB, untracked, no remote)** without `node_modules` and without the Neon environment file, to a private repository (A, O creates it if needed).
- [ ] **Commit `review/` evidence** after the sanitising scan (A).
- [ ] **`.gitignore` change** in the owner's checkout (two lines for the local handoff files) is uncommitted: commit it in a docs branch or keep it local (A or O).
- [ ] **The owner's local docs clone is behind `origin/main`:** fast-forward it after confirming that nothing local conflicts (O or A with approval).
- [ ] **Stale worktrees** under the system temp opencode folder (docs and mock worktrees, `u29-resume`, scratch scripts and screenshots): list with `git worktree list`, remove the finished ones with `git worktree remove`; they are wiped on reboot, branches are on GitHub (A).
- [ ] **Docker:** after a reboot run `colima start`; before any cleanup follow the shared-daemon rules in the local handoff (A).
- [ ] **Remote branches** of `draqen-api` (`review-pr*`, `pr33`, `pr34`, merged feature branches): list and delete the merged ones with the owner's approval (A, O).
- [ ] **Old prompts:** `NEXT-SESSION-PROMPT.md` and `SL-SPIKES-PROMPT.md` at the repository root are historic; keep, move to `docs/` or delete (O).
- [ ] **UNVERIFIED items to confirm:** mock numbers (re-run Dec 4 2026 by the Stage 1 alignment report: 303 tests and 163.2 KB gzip on `bed117d`, an ancestor of mock `origin/main`; 189 tests and 159.3 KB were the pre-menu numbers of `2467ace`; the smoke suites and axe were not re-run), whether the U29 round-six decisions were owner-approved, Linear UI behaviour not in the public schema.
