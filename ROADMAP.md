# Draqen ROADMAP (written Dec 3 2026)

What is built, what is planned, in what order. Companion files: `HANDOFF.md` (state and rules), `TODO.md` (checklist with owners), `docs/build/SEQUENCE.md` and `docs/build/SKIP-LIST.md` (generated unit tables), `docs/04-phases.md` (phase scope), `docs/19-build-order.md` (units by feature and dependency level). Anything not marked "owner-approved" is a proposal awaiting owner. Numbers come from `python3 tools/work-units/build.py` and `skiplist.py` (from `docs/`) on Dec 3 2026.


**Batch 11 results (Dec 6 2026):** draqen-api main `39217e9f`: #82 F00-U27 (`5b04e4dc`), #84 F00-U112 (`d3f2a040`), #83 F00-U26 (`39217e9f`) merged after #81 U24. **F28-U01 is NOT done** (no merge tool, no merged `openapi.yaml`), so the UI conditional go is not met and the UI stays closed. Open (none approved): kin-openapi set approval, platform router emits only `X-Request-Id`, `dq dev --stub` interim (real server lacks `authz.SnapshotLoader`, `flags.Source`, `LimiterStore`; `dq up` has no CDK app), `integration-postgres` allow row (expires 2027-01-31), MinIO and mc tags UNVERIFIED, U112 deviations and deferred FKs OPEN-FK-1 to 4 (owned by F02-48 and F14-U-44). Edge B47-5: `F00:U112` now precedes F02-48 and F14-U-44; counted plan 1,239 units, 1,450.0 days, **critical path 28.5 days (19 units)**. Details: `docs/build/WAVE1-BATCH11.md` sections 6 to 9.

**Batch 11 update (Dec 5 2026):** draqen-api main `b2d90fa8`: #80 licence notices and #81 F00-U24 binaries merged. AWS SDK for Go v2 compiled in (16 modules, Apache-2.0). Real binaries stop at the missing-ports list until Postgres flags.Source, authz.SnapshotLoader and an api LimiterStore exist; SQS workers wait for F00-U107, the scheduler for an S3 object-store adapter. Proposed next wave (not approved): U107, U26, U27, U112; U30 held on U26 and the binary open items; U108 held on F03-37, U109 to U111 on U108; U25 already merged. Details and the 12 open items: `docs/build/WAVE1-BATCH11.md`.

**Batch 47 update (Dec 5 2026):** Batch 47 (Dec 5 2026): the owner approved counting F00-U107 and splitting F00-U106 (assistant's sizes and boundaries inside that approval; `DECISIONS-ANSWERED.md` batch 47). New totals: **1,239 counted units, 1,450.0 session-days, critical path 27.5 days (18 units)**, 0 problems (F00-U106 removed; U107 L, U108 to U112 M). **OIDC finding (batch 47):** the `draqen-api` GitHub OIDC subject uses the immutable format (`use_immutable_subject=true`: the `sub` claim embeds the owner id and the repository id, e.g. `repo:<owner>@<OWNER_ID>/<repo>@<REPO_ID>:environment:dev`), so the trust policy in `draqen-api` #74's body (older `repo:<owner>/<repo>:environment:dev` form) may not match; the owner reads the actual claim and sets the `sub` condition of the AWS trust policy. Verified read-only Dec 5 2026: environment `dev` limits deployment branches to `main` and has the owner as required reviewer (that check is DONE). Owner-only and not done by the assistant: AWS trust policy, `GITLEAKS_LICENSE`, `draqen.dev` ownership; the licence audit is with another agent.

**Batch 46 update (Dec 5 2026):** recommended answers to the open items of batch 10 adopted (`DECISIONS-ANSWERED.md` batch 46); ADR-013 and ADR-014 Accepted under the S9 local conditions; D-MC-12 and D-MC-16 wait for S11; proposed F00-U107 (SQS relay fence) is not counted; batch 11 started with F00-U24; counts unchanged (1,234 units).

**Batch 10 update (Dec 5 2026):** draqen-api main `473e66c9`: #75, #77 (F00-U105), #76 (F00-U15), #78 (F00-U21), #79 (F00-U23) merged; docs #18 and #19 merged; no open pull request after the batch 10 sync PR. Next candidates (not approved): F00-U24, U26, U30, U25 scope check, U108 to U112 (U106 was split in batch 47) and the F01/F02 database-only parts; UI stays closed. Details: `docs/build/WAVE1-BATCH10.md`.

**Status update Dec 5 2026 (end of session, before batch 10):** draqen-api main `1a6dca42`. Since batch 9 the following merged: PR #74 (CI honesty: `vacuous-jobs-guard`, `contract` runs `go test ./contract/...`, `integration-postgres` skipped while no test carries the tag, allow file expiring 2027-01-31). `main` of draqen-api now requires `generate-and-lint` and `dbtest`. Owner batch 44 (20 answers, all recommended) is recorded (`features/DECISIONS-ANSWERED.md`). **Update (batch 45):** the owner confirmed the counts of docs PR #15 (1,234 units, 1,445.0 days, critical path 27.5 days) and it is merged (docs main `7f4f515e`); the Floci split and the O12 renames are applied. **Next:** batch 10: F00-U105 (config tables), F00-U21, pure-Go F00-U15 (Floci smoke split), F00-U23; local part of S9 in parallel; UI coding stays closed (conditional go: F26-U01 after U23 and F28-U01). The counted plan figures in section 1 are the confirmed post-#15 figures (1,234 / 1,445.0 / 27.5).

## 1. Shape of the plan
- **Launch policy (owner, Nov 16):** Draqen launches only when everything planned is finished. Phases are build waves for parallel sessions and integration checkpoints, not releases. "After the first release" in unit tables (tag `after`) means planned but outside the counted first-release scope: 83 units, 86.0 session-days today.
- **Counted plan:** 1,239 units, 1,450.0 session-days, critical path 28.5 days (19 units; 1,234 / 1,445.0 / 27.5 confirmed Dec 5 2026, batch 45; +5 approved batch 47; critical path +1.0 day from edge B47-5, Dec 6 2026). The worker figures after this are the batch 45 ones except 80 workers 28.5; `docs/19-build-order.md` is current. With 5 parallel workers 290.0 days, 10 workers 145.5, 20 workers 73.5, 40 workers 37.5, 80 workers 27.5. Per feature counts: `docs/19-build-order.md` section 2.
- **Waves:** Wave 0 spikes (mostly done), Wave 1 platform kit (F00, in progress), then feature modules in dependency order, UI after the shell and sync engine, enterprise and AI waves last (`docs/04-phases.md`: Phase 0 foundations, Phase 1 dev and support MVP, Phase 2 parity and depth, Phase 3 enterprise, Phase 4 AI and agents, GA tier additions of batch 27).

## 2. Wave 1: platform kit F00 (in `draqen-api`)
67 pull requests merged, none open, main `45c7ddf` (Dec 4 2026, after #61; Stage 1 review). At Dec 2 2026 (`b093f51`) there were 51: 46 carried a unit id and 5 were fix PRs.

| Batch | Dates | Merged (PR number, unit) | Main after / result |
|---|---|---|---|
| 0 and 1 | Nov 23 | #1 F00-U00 freeze platform interfaces; #3 U01 clock, ids, sqlb, fracindex; #2 U02 reqctx and apperr; #5 U03 event and permission catalogue generators; #4 U04 routes and platform contract generator; #6 U42 freeze tenancy interfaces; #11 F27-I47 ports package | process proven on PR 1 (two reviews) |
| 2 | Nov 23 | #14 U05 DB layer; #13 U08 router core and middleware; #12 U25 lints; #9 U41 per-feature registry codegen; #10 U56 foundation contract components; #8 U72 freeze fan-out interfaces; #7 U73 freeze tenant cache key | `bdf8ce6`; Blockers in every PR |
| 3 | Nov 23 | #20 U06 migration runner and lint; #18 U09 auth and tenancy middleware; #21 U10 authz engine; #19 U12 events.Unit, outbox, change_log, sync id; #17 U22 observability; #16 U48 tenant KMS and cache keys; #15 U75 contract dedupe | `903c6a5` |
| 4 | Nov 23 | #24 U80 platform events, sync and audit tables; #25 U07 testkit; #29 U11 visibility composer; #27 U17 idempotency store and middleware; #26 U18 entitlements, usage meter, flags; #22 U40 detached event emission; #28 U52 tenancy lints; #23 U82 permcat adapter | `c7a3bb7` |
| 5 | Nov 24 | #33 U81 platform queue, idempotency, entitlement and limit tables; #31 U76 shared registry decoder; #35 U62 lock-order lint; #32 U55 Neon DB mode specifics; #36 U19 rate limit and cost accounting; #38 U14 queue interface and Postgres adapter; #30 U77 CI wiring; fix #37 lint performance | `bb3ce00`; U29 (#34) parked (43 failures on the new tables) |
| 6 | Nov 25 to Dec 1 | #42 U95 testkit hardening; #40 U87 idempotency boot checks; #41 U79 allow-list burn-down; #44 U63 lock-order concurrency test; #47 U58 roles, grants and RLS migration; #45 U88 usage and entitlement database adapters; #46 U13 relay, consumer runtime, inbox; #43 U16 scheduler; fixes #39 Docker volume leak, #48 flaky generator tests, #49 scheduler grants, #50 CI repair | `a840573`; 121 finding rows in 8 unit PRs, 45 Blockers |
| 6 follow-up | Dec 1 to 2 | #51 U58 follow-up: limiter and relay definer interfaces (`8e544e5`); **#34 U29 tenant-isolation and RLS security suite** (`b093f51`, five review rounds) | `b093f51`; docs synced Dec 3 (batch 38a) |

PR numbers are creation order, not merge order. The merge SHAs recorded in `features/DECISIONS-ANSWERED.md` batches 24, 25, 29, 30 and 32 are the authority for the main after each batch.

**Merged Dec 4 2026 (batch 7):** U99, U96, U66, U97, U98, U59, U64 and U100 (main `2893a7b7`). **Merged Dec 4 2026 (batch 8, main `2e7bebb5`):** U103 (#63), U20 (#64), U85 (#65), U57 (#62), U65 (#66), U83 (#60); U102 (#61) merged afterwards (main `45c7ddf`). **Not yet merged in the kit:** U101, U21, U67, U69, U61, then U15, U23, U24, U30, U60, U61, U67 to U70, F27-I02, U71, U78 and others (U57, U65 and U83 of the older list have merged in batch 8) (`docs/build/WAVE1-BATCH7.md` section 2 gives the reason each is held back).

### 2.1 Batch 7 plan (`docs/build/WAVE1-BATCH7.md`, **approved by the owner Dec 3 2026, batch 39**)

**Status Dec 4 2026: DONE, merged as built** (PRs #53, #58, #56, #52, #54, #59, #57, #55; main `2893a7b7`; fresh-clone verification passed); U85 dropped as a code PR and rescoped into batch 8 (PR #65). The table below is the plan; the merge order as it happened and the as-built notes are in `WAVE1-BATCH7.md` section 10.
Theme: finish the roles work and complete the platform kit. Baseline `b093f51`; gate G0 (the limiter and relay follow-up, #51) and U29 (#34) are merged and the file was refreshed in the docs sync (batch 38a). Order below is the merge order.

| Order | Unit | Size | Note |
|---|---|---|---|
| 1 | F00-U99 CI follow-ups (generated code in lints, failing fixtures for `lockorderlint` and `neonlint`) | S | merges first, edits `Makefile` and `tools/ci/*` |
| 2 | F00-U96 settings tables (opens U20) | S | migration `...000600` |
| 3 | F00-U66 segmented authorization epochs | M | replaces the (0, 0) sentinel in `app.set_context`; second review round mandatory; migration `...000610` (approved name); `app.set_context` replaced through `SET LOCAL ROLE draqen_definer` with an additive `db.TxInfo` field |
| 4 | F00-U85 consumer-inbox claim function | S | shrunk by the merged follow-up (the claim function exists); may be dropped; the follow-up took `...000520`, approved name `...000620` |
| 5 | F00-U64 async audit sealer and verifier | L | integrity; second round mandatory; migration `...000630` (approved name) |
| 6 | F00-U98 Neon pooler and role suites on real roles | S | tests only |
| 7 | F00-U59 definer-function inventory lint | S | after the merged follow-up |
| 8 | F00-U97 Postgres store for the rate limiter | M | **adds the marker file `internal/platform/ratelimit/.u97-pgstore-landed`, which makes the U29 suite require removal of the `rate_limit_buckets` exemptions and the inert `system_buckets` policy (contract migration)**; second round mandatory |
| 9 | **F00-U100 golangci-lint zero-baseline hygiene (new, batch 39)** | M | merged last so it rebases on everything; required checks on `main` stay an owner GitHub setting |
| fill-ins | U89, U93, U84, U28, U27 (M), F28-U01 (M) | 4.0 days | when a worker is free |

About 7.5 session-days (6.5 for the 8 approved units plus 1.0 for U100), 9 PRs, about 5 calendar days with parallel workers. Process: implementers in own worktrees, one PR per unit, independent review (read-only, evidence-first), fixer per PR, one merger with a progress file, fresh-clone verification, docs sync.

### 2.2 After batch 7 (platform-kit follow-up approved Dec 3 2026, batch 39; batch 8 contents still a proposal; **Dec 4: seven batch 8 PRs merged (#60, #61, #62, #63, #64, #65, #66)**; repositories public since Dec 4 (batch 41))
- Batch 8: U20 settings framework (L), U21 config engine, U23 bootstrap, U69 (after U64), U65 and U67 if their migration names are approved; the `golangci-lint` hygiene unit is now F00-U100 (batch 7); required checks on `main` are an owner GitHub setting. **Approved (batch 39):** F01 and F02 database-only parts start once U20, U21 and U23 have merged, with the Floci spike run in parallel.
- Needs Floci or AWS: U15 SQS and Lambda adapters (must implement `PublishFenced`), U24 `cmd` binaries, U30 Floci e2e, F27-I02 AWS bootstrap. Schedule with the Floci or AWS spike session (TODO 7, question about batch 7 item 5).
- Tenancy runtime U43 to U51 stays behind the AWS and Neon spikes.

### 2.3 Next step after batch 8 (Dec 4 2026; **Proposed**, docs only)
- **Batch 9 merged Dec 5 2026** (`WAVE1-BATCH9.md` section 10): F24-01 (#68), F18-02 (#69), F05-U01 (#70), F20-U05 (#71) and the bouncer test fix (#72) in `draqen-api`, F22-U-27 in `draqen-docs`; seven units held. The next step is a **Proposal, not approved**: docs-only row corrections for the held units (F00-U21 first, because it blocks U23 and the F01 and F02 database-only parts) and the owner answers of `OWNER-DECISION-PACK.md`.
- Under the owner's delegation of Dec 4 2026 (`docs/features/DECISIONS-ANSWERED.md` batch 43; not an approval of plan details), the assistant proposed a platform-only first wave, `docs/build/WAVE1-BATCH9.md`: F20-U05, F05-U01, F18-02, F24-01 and the docs unit F22-U-27 (3.5 session-days). Seven of the twelve caveat-free class 1 units are held for a spec or ownership point, F00-U21 first (no migration creates `config_drafts`, `config_versions` and `config_epochs`). F00-U61, U67, U69, U71 and U101 stay out until PD-KIT-4 is recorded. No UI implementation and no release placement change.
- **Owner answers of Dec 5 2026 (batch 44; all recommended):** F01 and F02 database-only parts start once U20, U21 and U23 have merged (B39-11); the base migration sets get their own units and the counts are approved by the owner first (Proposed); the Floci smoke is split out of U15 (done in batch 45: smoke in U30); the UI coding go is **not yet** (conditional: F26-U01 scaffold once U23 has merged and F28-U01 is done (F28-U01 is NOT done as of Dec 6 2026), no feature UI before the contract paste check); AWS ceiling approved only after `cdk diff` and the estimate, one spike at a time, and the local part of S9 runs first. Required checks on `draqen-api` `main` are enabled (Dec 5 2026); the owner restricts the AWS role trust policy in IAM; pull requests in flight: the CI change for the two vacuous jobs in `draqen-api` (number not recorded here) and one more that this branch does not identify (Not verified).
- Decisions still open, ranked, in `docs/review/stage1/OWNER-DECISION-PACK.md` (answered rows are marked there).

## 3. Feature modules (all docs only today), proposed order
Order follows dependency levels in `docs/19-build-order.md` and the API slice rule decided in batch 18 (**API v1.0.0 = F04 core + F19a + F19c + F28a + MCP read tools**). It is a proposal awaiting owner.
1. **Identity and access:** F01 (auth realms, sessions), F02 (members, roles, access, seats) the database-only parts start once U20, U21 and U23 have merged (owner-approved B39-11, confirmed Dec 5 2026, batch 44, B44-2; the batch 7 wording with U15 and U24 is retired).
2. **Config and issues:** F03 (workspace, teams, blueprints, draft and publish), F04 (issues core, 49 units), F06 and F06b (workflow, fields, gates), F05 (issue detail and collaboration), F07 (filters, search, views).
3. **API surface:** F19 (webhooks, API keys, OAuth), F28 (REST contract, MCP) so API v1.0.0 can be cut; contract fragments in `draqen-api/contract` are placeholders until the paste check (F00-U56, F04-U01, F19-01, F28-U01).
4. **UI spine:** F26 (shell, sync engine, partial local-first), F08 (list, board, layouts, issue menu), F09 (triage, my issues, home), F17 (notifications, realtime; poll-only at launch).
5. **Planning:** F10 (projects, roadmap, initiatives, 60 units + 11 proposal units), F11 (cycles, releases), F23 (dashboards).
6. **Service desk:** F14 (customers), F15 (SLA, calendars), F16 (support desk, email), F13 (knowledge base).
7. **Platform admin:** F22 (audit, retention, security levels), F25 (billing, plans, instance admin), F24 (translation), F21 (import, sync, export), F20 (integrations: git, Slack, Teams), F18 (rules engine), F12 (documents, collaborative editing; spike unit first), F27 (infra, deploy, observability; adapters follow the AWS plan), F29 (mock coverage and E2E).
8. After the first release: F30 archive tiering (18 units, gated by spike S12), the `after` groups of `build/SKIP-LIST.md` (menu-later, initiative-later, initiative-attach-later, parity-later, tiers-later, b27-later, F05-later, F17c, F21-later).
Each feature starts only when its entry units are merged and its contract fragment has passed the paste check; every module reuses the platform kit and follows `docs/reuse-architecture.md`.

## 4. Spikes and infrastructure
| Item | Status | Next |
|---|---|---|
| S1 Floci, S2, S2b, S3, S5, S7, S8, SL1 to SL3b | done (reports in `docs/spikes/reports/`) | S2 and S2b real-AWS confirmations, S8 re-run for restrictive-RLS cost and Neon H14, S7 gates (Firefox and WebKit, real device) |
| S4 Lambda cold start and database modes | step 12 passed on Neon (Nov 26); rest not run | the AWS ceiling (USD 98: S4 40, S6 25, S2 8, S2b 7, S9 10, S10 8) is approved by the owner (Dec 5 2026, batch 44) with effect only after `cdk diff` and the estimate are shown, one spike at a time; CDK app and harness written first, then run (runbook in `HANDOFF.md` section 6) |
| S6 hybrid realtime push, S9 tier move by logical replication, S10 fair queueing | briefs only | local part of S9 first (no cost; owner Dec 5 2026), then the AWS arms by the same plan |
| S11 fleet and PoolSet, schema-per-company limits | brief NOT written | write before any silo or schema tier is sold |
| S12 archive restore latency, S13 AES-GCM segment overhead | briefs only | S12 gates F30; S13 gates the strict-data-rules slice |
| **Evidence-ledger spikes S14 to S21** (`docs/review/simplification-evidence-ledger.md` section 6) | proposed, none run | order by value: S14 inline `issue_support` and `issue_stats` (2.5 d), S20 delivery telemetry (1 d), S15 `planning_snapshots` (1.5 d), S16 settings registry absorbs small config tables (2 d), S17 typed `planning_updates`, S19 code-owned catalogues, S21 queue-class starvation test, S18 equivalence harness for small merges; about 18.5 days if all run. Owner decides (TODO 7) |
| AWS | no resources exist; account, region and teardown rules in `HANDOFF.md` section 6 | CDK app in a spike work folder, `cdk diff` and cost to the owner, run, destroy, prove empty tag query |
| Neon | spike project exists (ids in the local private notes); no production project | S4 and S8 Neon arms, the pooled production choice (Scale versus Launch) |

## 5. Public-readiness pass (the four repositories became public on Dec 4 2026, batch 41; the items below that are not marked done remain open)
Secrets scan, company names, account ids and absolute paths (`docs/SANITISE-REPORT.md` is the previous pass), dependency licences (`DEPENDENCY-LICENCE-AUDIT.md`, `THIRD-PARTY-NOTICES.md`; the mock replaced a copyleft layout engine by an MIT stub), lawyer-reviewed licence text with contact and governing-law placeholders filled, commit the sanitised `review/` evidence, review packs for outside reviewers, one fresh Goldfish round (`GOLDFISH-REVIEW-PROMPT.md`), then decide visibility. **Stage 1 review correction Dec 4 2026: the visibility decision was taken (batch 41): all four repositories are public with the proprietary DRAFT licence banner; the readiness scans found no secrets, identifiers or employer names; dependency licences (`THIRD-PARTY-NOTICES.md`), the lawyer review of the licence, and the fresh Goldfish round are still open.**

## 6. Issue menu and initiative work (docs complete, build later)
- **Issue menu pass (batch 33, all proposals awaiting owner):** specs `docs/ui/issue-context-menu.md` and `docs/ui/issue-list-surfaces.md`; 32 counted units (F08, F04, F09, F05, F07, F17, F06, F11, F26) and 6 after the release (view insights, convert to project, coding tools). Mock rows M-KEY and M-MENU in `docs/review/ui-design/MOCK-TODO.md` are built in the mock as proposals (M-KEY-1 to 3 and M-MENU-1 to 21; M-MENU-22 partly), commit `bed117d`, in mock `origin/main`; the M-INIT rows are not built.
- **Initiatives (owner-approved batches 34 to 37):** multiple parents (`initiative_relations`), a project in several initiatives (`initiative_projects`, no column on `projects`), status, priority, labels, saved views and the server-side resolve in the first release (units U-F10-47 to U-F10-71); lead team, private initiatives, undo of a resolve, label groups, `I-n` ids and resources after it (U-F10-64 to U-F10-68, U-F10-72 to U-F10-80, group `initiative-later`).
- **Batch 38, adopted by the owner Dec 3 2026 (batch 39) (after the first release, group `initiative-attach-later`, 11 units, 10.5 days):** issue labels attached to an initiative (`initiative_issue_labels`, computed rollup), delete with Convert to a label, computed `Initiative` filter and column on issues, Promote to initiative. The table count was 380 (`data-model/04` 5.18); it is 381 since Dec 4 2026 (`user_cursors`, `data-model/06` 9.7a).

## 7. Simplification decisions (rule D-B)
Owner-approved Dec 2 2026: no simplification without evidence, no feature cut. Ledger: 91 rows, 0 adopted, 33 eligible for evidence, 34 INELIGIBLE, 12 pre-existing deferrals, 12 process items. Two simplifications were adopted WITH evidence-by-owner-decision in the initiative work (single join table, no legacy column; one shared label set). Everything else stays as designed until S14 to S21 or an equivalent measurement says otherwise.

## 8. Milestones (proposal awaiting owner)
| Milestone | Condition |
|---|---|
| M1 platform kit complete | batch 7 merged (Dec 4 2026); batch 8 merged (except U102), U15 and U24 after the Floci spike, `golangci-lint` hygiene unit; required checks on `main` enabled Dec 5 2026 (batch 44) |
| M2 API v1.0.0 | F01, F02, F03, F04 core, F19a and c, F28a and MCP read tools merged, contract paste check done |
| M3 internal dogfood | UI spine (F26, F08, F09) plus planning (F10, F11); the owner's team can leave Linear for new work |
| M4 service desk | F14 to F16 and F13 |
| M5 enterprise and integrations | F20, F21, F22, F25, F18 and the remaining F27 adapters |
| M6 launch review | Goldfish re-review, external pen test, legal reviews, public-readiness pass, then the owner decides |
