# Wave 1, Batch 10: config tables, config engine, adapters, bootstrap (Dec 5 2026; executed, results recorded)

Status: **executed and merged Dec 5 2026.** This file records plan against result. Nothing here is an owner approval; every item listed as open is awaiting an owner decision or a follow-up unit. Baseline before the batch: `draqen-api` main `1a6dca42` (after #74). After the batch: `draqen-api` main `473e66c9` (merge of #79). Docs side: #18 (batch 45 sync) and #19 (S9 local report) merged before this file.

## 1. Plan against result

| Unit | PR | Merge | Plan (HANDOFF, Dec 5) | Result |
|---|---|---|---|---|
| CI follow-ups of #74 | `draqen-api` #75 | `9d13f5d` | optional small PR for the review points of #74 | merged after 9 review rounds; the integration-tag guard is `go list` based; allow-file checks are strict |
| F00-U105 config tables | #77 | `486cf47` | first unit of the batch | merged; migration `20260101000710`; 5 commits on the branch |
| F00-U15 pure-Go adapters | #76 | `500fb81` | pure Go only; Floci smoke moved to F00-U30 | merged; 4 commits on the branch |
| F00-U21 config engine | #78 | `f174200` | after U105 | merged; 4 review rounds seen in commit titles (round 4 = conflict token on `Resolve`, numeric equivalence) |
| F00-U23 bootstrap and module wiring | #79 | `473e66c9` | last | merged; 2 review rounds seen in commit titles (round 2 = the API queue is transaction-only, pool bounds) |
| docs sync (batch 45) | `draqen-docs` #18 | in docs main | counts and Floci split | merged; counts confirmed 1,234 units, 1,445.0 days, critical path 27.5 days; Floci split; O12 renames |
| S9 local report | `draqen-docs` #19 | `4bb67c8` | local part of S9 | merged; see section 5 |

Review rounds per PR ranged from 4 to 9 (the exact count of #76, #77, #78 and #79 is not recorded in this file; the commit counts above are the only evidence read for this sync). Held units unchanged: F00-U28, U31, F04-U03, F15-U02, F24-05, F27-I10 (reasons in `WAVE1-BATCH9.md` section 2). No work-unit row changed.

## 2. Per-PR findings and open items

### 2.1 api #75, CI follow-ups of PR #74
Done: integration-tag guard computed with `go list`; strict allow-file checks. Non-blocking, open:
- The synthetic baseline tag `none` can collide with a build constraint such as `integration || !none`.
- The allow rows still expire 2027-01-31; before then a real `dq gen --check` and a tagged integration test must exist.

### 2.2 api #77, F00-U105 config tables
(Status: the deviations below were settled by batch 46, B46-8; the text is kept as the historical finding.)
Migration `20260101000710` creates `config_epochs`, `config_drafts`, `config_versions`. Deviations flagged for the owner (at the time of the PR; settled in batch 46):
- `config_epochs.id` is forced by `migrationlint`; data-model 3.31 differs.
- `created_at` and `updated_at` follow data-model 03 section 2, with `config_versions` having `created_at` only; the DDL fix-pass says `updated_at`: the two sources conflict.
- `draqen_app` receives DELETE on drafts and versions.
- The foreign key drafts to versions is NO ACTION, so purge drafts before pruning versions.
- Epoch monotonicity is not enforced by the schema.
- Future foreign keys (`workspace_blueprint_applications.draft_id`, `rules.config_version_id`) interact with purge and prune.

### 2.3 api #76, F00-U15 pure-Go adapters
Provided: SQS publisher on a plain `queue.Queue`; `SQSHandler` with FIFO detected through the event source ARN; `PublishError{Unsent}`; API Gateway v2 and Function URL adapter; EventBridge tick. The Floci smoke moved to F00-U30. OPEN, owner at the time of the PR (resolved by batch 46, B46-1 to B46-4):
- The SQS relay transport needs an atomic position fence that SQS cannot give; the contract needs a design (`FencedSQS` was removed from the PR).
- A production fence store.
- Job-ID semantics (`Message` has no id field).
- Standard-queue deduplication.
- DLQ recorder failure at the last receive.
Reviewer follow-ups: a test for an accepted unknown-outcome batch; EventBridge comment wording; whole-batch retry on recorder failure.

### 2.4 api #78, F00-U21 config engine
Open items A to I (owner or follow-up unit):
- A: canonical form for big numbers.
- B: epoch bump before Apply.
- C: lock-order class and the epoch-then-draft order are enforced by a dbtest, not by lint.
- D: restore title marker `restore:<n>`.
- E: engine-computed RFC 6902 diff.
- F: the `Outcome`, `Resolve(token)` and `ConflictToken` API shape needs owner confirmation.
- G: `DirectPublish` source and NULL subject.
- H: jobs for validate and prune are not wired.
- I: prune does not yet protect versions referenced by rules or blueprint applications.

### 2.5 api #79, F00-U23 bootstrap (9 open items)
- No Postgres `flags.Source` and no `authz.SnapshotLoader`.
- `ratelimit.PgStore` needs a system pool the api profile lacks, so a `LimiterStore` is required.
- SQS fenced publish gap (see 2.3).
- `events.Configure` and `obs.Configure` must be called from the U24 mains.
- `DB_*_SECRET_ARN` is unsupported.
- Epochs are process-local.
- Settings registries are available only through `Options`.
- `typedkit` cannot check `internal/gen` types.
- The API profile queue is transaction-only (`ErrPublishOutsideTx`): owner decision.
- U24 mains must wrap the SSM client in `NewSSMCache`.

## 3. Verification of main (Dec 5 2026, fresh clone at `473e66c9`)
`go build ./...`, `go vet ./...`, `go test -race -short ./...` passed; `make gen-platform check-gen lint-lines lint-platform catalog-check` passed (1,593 files, 0 findings; lockorderlint 120 packages, 0 unanalysed; catalogs snapshot 70 files match). dbtests were not run locally; the evidence is the `ci` run on main (the run for #79 was still in progress at the time of the check; the runs of #78 and #75 were cancelled by newer pushes, so a green `ci` run of main `473e66c9` is still to be read).

## 4. Process lessons
- Every PR needed 4 to 9 independent review rounds; #75 needed 9 for a CI hygiene script, because each round found a new bypass of the guard. Keep hygiene scripts small, or write the mutation list first.
- Disk pressure: the Go build cache reached about 36 GB and temporary clones piled up. Agents must clean up what they create (clones, caches, binaries, containers) and report free disk at the end.
- Subagents keep all scratch (clones, GOCACHE, GOMODCACHE, binaries) in one directory under the approved temp folder so one `rm -rf` cleans it.
- Docker is shared with the owner: own prefix, remove by exact name, never prune.
- CI on main can be cancelled by the next push; read the latest completed run, not only the newest.
- Shell chains start with `export GH_TOKEN="$(gh auth token --user manish96170)"`; after each push verify `git ls-remote` equals HEAD.
- Earlier lessons (stalled subagents, wrong session id, read CI on the new head) still apply.

## 5. Docs side: S9 local report
`docs/spikes/reports/S9-local-report.md`: verdict GO-WITH-CHANGES for `logical_replication` on PG16; PG15 and PG17 only H1; RDS, Neon and 1M-scale arms NOT RUN. (Historical: written before batch 46.) The recommendation was a PROPOSAL to accept ADR-014 and ADR-013 under conditions. Batch 46 (B46-9) accepted both and edited the ADR status lines.

## 6. Owner decisions and actions now waiting
1. **RESOLVED by batch 46 (B46-1 to B46-8, Dec 5 2026, recommended answers).** Open items of 2.2 to 2.5 that name the owner: SQS fence design, job-ID semantics, standard-queue dedupe, DLQ recorder failure, canonical form for big numbers, `Outcome`/`Resolve`/`ConflictToken` API shape, `DirectPublish` source, API-profile transaction-only queue, `config_epochs.id` and timestamp deviations.
2. **RESOLVED by batch 46 (B46-9): ADR-013 and ADR-014 Accepted under the S9 conditions.** Acceptance proposal (section 5).
3. (OPEN, external owner action) AWS role trust policy from `draqen-api` #74 body (repo, ref `main`, environment `dev`); verify the `dev` deployment-branch rule.
4. (OPEN) `GITLEAKS_LICENSE`; ownership of `draqen.dev`; dependency licence audit including the AWS SDK once it is added (not in `go.mod` at `473e66c9`).
5. (OPEN) `deploy-dev` approvals (approve only for an intended deploy).
6. (OPEN) Before 2027-01-31: a real `dq gen --check` and a tagged integration test (the allow rows expire).

## 7. Next code candidates (read from `work-units.json` and the rows; not approved)
- F00-U24 binaries (deps U15 and U23, both merged): ready on dependencies; must carry the U23 and U15 hand-offs of 2.5.
- F00-U26 `dq` CLI (deps U06 merged, U24): after U24.
- F00-U25 lints (dep U01 only): several lints already exist in `tools/lint`; the remaining scope of the row must be checked against main before it is called ready.
- F00-U30 Floci e2e (deps U15, U24, U26): after those; needs the Floci spike.
- F00-U106 base migrations (superseded by F00-U108 to U112, batch 47) and the F01 and F02 database-only parts: B39-11 gate (U20, U21, U23 merged) is now met; the counts were confirmed in batch 45.
- F00-U27 contract harness: its deps are met; the earlier caveat (order against F28-U01) was resolved in batch 11: F28-U01 is NOT done (the line that called it done was wrong); U27 was built to read any OpenAPI file, so it did not need the merge tool (`WAVE1-BATCH11.md` section 7).
- Backlog: F00-U104 proposal, queue claim acknowledgement design, open items of section 2.
- UI stays closed: the conditional go is F26-U01 scaffold only, after U23 (merged) and F28-U01 (**NOT done**: corrected in batch 11, see `WAVE1-BATCH11.md` section 7; the UI stays closed until it is merged); no feature UI before the contract paste check has run. This is not a go; the owner opens it.
