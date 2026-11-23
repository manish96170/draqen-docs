# PR 1 (F00-U00) resolution of REVIEW.md

Branch `wave1/f00-u00-freeze-interfaces`, commits `0cdf566` (events, syncid), `67cd380` (contracts and fakes), `e379c55` (tests). Every finding was checked against the docs; none was accepted on the reviewer's word alone. Result: **14 confirmed, 0 rejected** (M01 and M09 confirmed with a narrower fix than the reviewer proposed).

| ID | Verdict | Evidence | Action |
|---|---|---|---|
| B01 | confirmed | DEC-2 and `02` 3.1: `audit.write` before step 8 `NextSyncID`; only history, outbox, change_log inserts after. Old F00 text (lazy allocation on first `Emit`) is superseded. | `Emit` stages and writes audit at once, never allocates. New `Unit.Seal(ctx)` allocates once, then writes rows. `SyncID()` is `(id, sealed)`. `ErrSealed` after Seal. `UnitOpts.Bulk` removed (one Unit per chunk tx). New `events.Emitter` interface plus ordered fake and test. |
| B02 | confirmed | `01` 3.1.2, F01 l.1717, HANDOFF-TO-B: key is the pair `(roles_epoch, authz_epoch)` from `app.set_context`; `authz_version` no longer exists. | `reqctx.Epochs{Roles, Subject}` on `Actor`; `WorkspaceSnapshot.RolesEpoch`; `ActorSnapshot.Epochs`; `SnapshotLoader.Version` replaced by `Epochs(ctx,q,ws,user)`; `Authorizer.InvalidateActor`. |
| B03 | confirmed | F04 l.348 and F04-U14: claim row records each committed chunk, retry runs only the rest. | `Store.Checkpoint(ctx, tx, ..., index, result)` (atomic with chunk tx); `Handle.Checkpoints`; `Release` keeps a resumable claim when checkpoints exist. |
| M01 | confirmed (narrow fix) | `files.Presigner` is owned by F05-U05; portability R5 gives only the result shape. | Placeholder type and `App.Files` removed; F05-U05 adds the field with the real port. App is built with keyed fields. |
| M02 | confirmed | F00 2.2 `tenancy` names `identity.*` types. | `identity.Principal/Workspace/Membership` declared in `internal/identity/ports.go` (extended by fields only); tenancy imports them. |
| M03 | confirmed | F00 `Message.GroupKey` becomes FIFO group; ADR-014 keeps AWS types out of core. | `queue.BatchEntry/BatchResult/BatchFailure`; `SQSAPI.SendBatch` returns per-entry failures. `Delivery.Ack/Nack/Extend` now return `error`. |
| M04 | confirmed | `ratelimit.Settle` needs actual cost. | `Cost` has mutex plus `Total()`, `Count()`; `Add/Items` implemented in `reqctx/cost.go` (owner U02, reader U19); concurrency test. |
| M05 | confirmed | F00 2.2 and X3. | Stateful in-memory `Idempotency` with scope/credential isolation, hash conflict, in progress, withheld, checkpoints, failure injection. |
| M06 | confirmed | | `Authorizer` has one decision for Can/Require/Plan/Explain, 404/403 `*apperr.Error`; `Composer` fails closed (DenyAll) unless a predicate is supplied. |
| M07 | confirmed | | Mutex-guarded Router/Queue/Jobs with snapshot accessors; `Usage` keyed by workspace; registry sorted. |
| M08 | confirmed | | `noBatch` reports `errNoSQL`; `WithTx`/`Read` honour cancellation; `Queue.Subscribe` delivers then blocks until ctx done. |
| M09 | confirmed | | Fakes and assertions for `authz.Registry`, `queue.SQSAPI`, `jobs.Registry`; `inventory_test.go` fails when an `iface.go` interface lacks an assertion. |
| N01 | confirmed | `12-api-conventions.md` section 4: forward only at launch. | `Pagination` lost `Last/Before`; `Page()` rejects them. |
| N02 | confirmed | `06` 9.5 and `01` l.150: `ws` is read from the GUC, never passed; U62. | `Allocate(ctx,tx,ws,n)` replaced by `NextSyncID(ctx,tx,n)` now (Allocate had no callers). |

## Open questions
- **entitlement_required (X5):** still **open** in DECISIONS-ANSWERED, so no binding decision. Chosen: 403 default (`apperr.EntitlementStatusDefault`), 402 only through injected instance config `api.entitlement_status` applied in `Problem`; the code and `extensions.feature` are identical either way. Documented in `apperr/doc.go`.
- **NextSyncID:** the spec does demand changing the signature (GUC, never passed), so `Allocate` was replaced instead of wrapped.

## Not changed (deferred, owner noted)
- `authz.Plan` exposes no L3 terms for `visibility.LayerProvider`; U10/visibility owner must add the accessor before U10 starts. Snapshot types still omit the role/cell/assignment sets (additive fields).
- Module path vs `repo-layout.md:7`, Go 1.26 toolchain alignment, `db.Config.Profile` zero-value fail-closed: owner decisions, no code change here.
- `Presigner` port and `App.Files`: F05-U05.

## Docs to update (not edited here)
1. `features/F00-platform-kit.md` 2.2: `syncid.NextSyncID(ctx, tx, n)` replaces `Allocate(ctx, tx, ws, n)` (also the `sync.Allocate` mention); `events.Unit` staged protocol (Emit stages and audits, `Seal` allocates, `SyncID() (int64,bool)`, no `UnitOpts.Bulk`); `authz` epoch pair and `SnapshotLoader.Epochs`; `idempotency.Store.Checkpoint` and resumable `Release`; `queue.SQSAPI.SendBatch` batch types and error-returning `Delivery` callbacks; `Pagination` without `Last/Before`; `bootstrap.App` without `Files` until F05-U05; the `CodeX` constant prefix (constructors clash).
2. `12-api-conventions.md` section 7 and `features/DECISIONS-ANSWERED.md` X5: record that implementation defaults to 403 and 402 is an instance config; owner still has to close X5 (F19 says 402).
3. `features/F00-platform-kit.md` U62: file list `syncid/next.go` exports `NextSyncID`; U66 acceptance: epochs live in `reqctx.Actor.Epochs`.
4. F02 (identity) 2.x: Principal, Workspace, Membership are declared by F00-U00 in `internal/identity/ports.go`; F02 extends by fields.
5. `repo-layout.md:7` module path (reviewer note).

## Second pass (REVIEW-2.md, evidence-first)

Branch head `3161cd6`. Result: **11 confirmed (incl. 1 new), 1 rejected (M06), 0 deferred signatures except `authz.Plan` terms (see below).** Failing-before tests were run against `e379c55` in a throwaway worktree; the same scenarios pass in the new tests.

| ID | Verdict | Evidence (spec, code, failing-before test) | Fix and test after | Commit |
|---|---|---|---|---|
| R2-B01 crash-safe idempotency | **confirmed** | Spec: F04 4.7 (a retry replays committed chunks and runs the rest), R2-X3, `12-api-conventions.md:63` (only a 5xx/panic releases). Code: `idempotency/iface.go:32-45` (e379c55), `testkit/fakes_idem.go:86-94`. Before: `TestReproB01OwnerDiesWithoutRelease` FAIL (retry after owner death gets request_in_progress, 0 checkpoints, no way out); `TestReproB01StaleOwnerNotFenced` FAIL (stale `Complete` accepted after a reclaim, API has no token). | `Key`, `Claim{Key,Gen}`, lease, `Extend`; every write carries the claim and is fenced (`ErrClaimLost`). `TestIdempotencyOwnerDiesAfterEveryChunk` (death after 0..3 chunks, each effect runs once), `TestIdempotencyStaleOwnerIsFenced`, lease/expiry test. | 73c9e7f |
| R2-B02 epochs outside their transaction | **confirmed** (repro is contract-level) | Spec: F00:383 (tenancy precedes handlers) vs F00:390 and `01` 3.0.1 (`set_context` first statement of every tx, returns the pair). Code: `reqctx/iface.go:23-26,42` (e379c55). Before: `TestReproB02EpochOnActorGoesStale` FAIL: the only pair authz can see is the actor's, `{1,1}`, while the tx's is `{1,2}` (the repro only restates the data flow; no real `set_context` exists yet). | `Actor.Epochs` removed; `db.TxInfo` (ws, user, pair, Querier) in the callback ctx; authz validates against it, `ErrNoTxContext` outside a tx. `TestAuthzEpochIsReadPerTransaction` (revocation between two txs of one request), roles-epoch bump, fail-closed, other-member pair test. | 92e45f1 |
| R2-M01 `Items` costs 0 | **confirmed** | `12-api-conventions.md:115` (1 unit per object), F00:535-537; `reqctx/cost.go:13-20`. Before: `TestReproM01ItemsDoesNotCharge` FAIL, `Total=0`. | `Items(n)` adds n units and n count atomically; mixed and concurrent tests. | 3161cd6 |
| R2-M02 queue fake loses messages | **confirmed** | `fakes_queue.go:39-59` global cursor. Before: `TestReproM02QueueLosesOtherQueueAndLivePublish` FAIL (got 0, want 2). | Per-queue pending, wake on publish, ctx checked before delivery, redelivery to 3 attempts, `Permanent` dead-letter. 4 queue tests under `-race`. | 3161cd6 |
| R2-M03 checkpoint is a post-commit hook | **confirmed** | `db/iface.go:71-74` (OnCommit never for correctness); `fakes_idem.go:99-120`. Before: `TestReproM03CheckpointIsPostCommitHook` FAIL (chunk committed, retry owns fresh claim with 0 checkpoints); `TestReproM03DuplicateIndexDifferentBytesAccepted` FAIL. | `Tx.Stage` all-or-nothing commit with undo; checkpoint staged, fenced at commit, duplicate/gap validated, bytes copied. Atomicity and rollback tests. A real crash test needs PostgreSQL (U17). | 73c9e7f, 92e45f1 |
| R2-M04 reveal-once replay looks like success | **confirmed** | `12-api-conventions.md:64-65`, `06` 9.4 `response_withheld`; `fakes_idem.go:137-139`. Before: `TestReproM04WithheldReplayIsSuccess` FAIL (err nil, replay returned). | `Begin` returns `CodeReplayUnavailable` for withheld and oversize (> 64 KB); empty-body complete still replays. | 73c9e7f |
| R2-M05 aliasing and racy counters | **confirmed** | Before: `TestReproM05StoredReplayAliased` FAIL (`"Xbc"`); `TestReproM05QueueCountersRace` FAIL (DATA RACE on `Queue.Acks`). | Private counters with getters, deep copies in and out (queue payloads, stored replays). Copy tests run under `-race`. | 73c9e7f, 3161cd6 |
| R2-M06 SQS port cannot Subscribe | **reviewer wrong (spec)**, no code change | F00:457 "Subscribe unused in Lambda (event source mapping drives adapters.SQSHandler)", F00:1054 `QUEUE_MODE` postgres (container) / sqs (Lambda), F00:1221 postgres fallback. Container workers use `NewPostgres`. No test can fail. Residual: the returned type exposes Subscribe; U15 should return an explicit unsupported error. | none | n/a |
| R2-M07 Problem has no config input | **confirmed (signature fact)** | `12-api-conventions.md:89` (402 or 403), `apperr/doc.go` claimed Problem rewrites from injected config, but `Problem(e, requestID, lang)` has no input (`stubs.go:34-35`). A stub panics, so no behavioural failing test is possible. | `apperr.Policy{EntitlementStatus}` with `Render`; `Problem` = zero Policy; `router.Deps.Problem`. Behaviour test belongs to U02. | 3161cd6 |
| R2-M08 Checkpoint vs Seal order | **confirmed** | `02` 3.1 lock-order step 8 and following text: after `NextSyncID` only inserts may follow; the claim write is an UPDATE. Before: `TestReproM08CheckpointAfterSealUndetected` FAIL (accepted after Seal). | Contract: Checkpoint before Seal, result has no sync_id, request `LastSyncID` from `change_log` max by ChangeGroupID at Complete; `ErrCheckpointAfterSeal`; test. Real lock-order test needs PostgreSQL. | 73c9e7f |
| R2-N01 inventory can pass without an assertion | **confirmed** | `inventory_test.go:15-20,22-33,49-56`. Before: with the `idempotency.Store` assertion deleted and a comment in its place, `TestEveryPlatformInterfaceHasAFake` PASSES. | AST scan of every non-test file of every platform package, typed `var _` only, reasons required, scanner negative test. | 3161cd6 |
| **New: bootstrap not committed** | **confirmed (found while reproducing)** | `.gitignore:4` rule `bootstrap` (meant for Lambda binaries) ignored `internal/platform/bootstrap`; an old-commit checkout failed `go build` ("no required module provides package .../bootstrap"). | Rule anchored to `/bootstrap`; package added; fresh clone passes build, vet, race tests, lint. | 134da39 |

Not changed, evidence absent or not a finding (no speculative signature change): `authz.Plan` L3 terms. Adding `Terms()` later breaks every `authz.Plan` implementation (`testkit.Plan` today, U10 engine) and every `var _ authz.Plan` assertion, so U10/U11 must agree the shape first (01 4.4 table is the source). Module path: changing `go.mod:1` rewrites every `github.com/manish96170/draqen-api/...` import. Go 1.26: toolchain gate, not a signature. Identity placement: do not implement `tenancy.Middleware` inside package `identity` (it imports `tenancy`); use a separate adapter package.

Checks: `go build ./... && go vet ./... && go test -race ./...` and `make lint-lines` (224 files, 0 findings) pass, also from a fresh clone.

### Docs to update (not edited here)
1. `features/F00-platform-kit.md` 2.2 `idempotency`: `Key`, `Claim`, `Handle{Claim,Replay,Checkpoints}`, `Extend`, claim-taking `Withhold/Complete/Release/Checkpoint`, `Options{Lease}`, `NewPostgres`, errors; `Begin` returns `replay_unavailable` for withheld/oversize; `Checkpoint` before Seal.
2. F00 2.2 `reqctx.Actor` (no `Epochs`), new `db.TxInfo`, `authz` epoch validation and `ErrNoTxContext`; F00-U66 acceptance (pair read per transaction); F00 line 383 vs 390 clarification.
3. F00 2.2 `apperr.Policy`, `Render`, `router.Deps.Problem`; conventions section 7/X5 and `DECISIONS-ANSWERED.md` X5 (still open).
4. `06` 9.4: add `claimed_until`, `generation` (lease, fencing), checkpoint note; 9.4 `chunk_results` written before `NextSyncID`; `last_sync_id` for resumed requests from `change_log`.
5. F04 4.7 and F04-U14: resume protocol (lease takeover, no sync_id in checkpoints); F00-U17 acceptance: crash and takeover matrix.
6. `12-api-conventions.md` section 8 and F00 535: `Items(n)` adds n units.
7. F00 2.2 queue: SQS queue's `Subscribe` unsupported (Lambda); fakes API (`Acks()`, `DeadLettered()`).
8. `.gitignore` rule note; `repo-layout.md:7` module path.
