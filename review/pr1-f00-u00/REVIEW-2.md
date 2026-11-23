# PR 1: F00-U00 second-pass review

**Verdict: request changes.** Reviewed fix commits `0cdf566`, `67cd380`, and `e379c55`, on head `e379c55`, against first-review head `2604c39`. New findings: **2 Blocker, 8 Major, 1 Minor**. First-review findings: **8 fixed, 6 not fixed**. “Fixed” for a production stub means the declared contract was corrected, not that production behavior exists or was tested. Code locations below are relative to `draqen-api`; specification paths are relative to `draqen/docs`.

## First-review findings

| ID | Result | Code evidence and qualification |
|---|---|---|
| B01 | Fixed, contract only | `internal/platform/events/iface.go:78-92`, `events/stubs.go:20-35`: audit during staging, explicit `Seal`, allocation before the permitted inserts, and rejection after seal. `testkit/fakes_emit.go:24-62` and `fakes_test.go:141-160` test the fake's order, not the panicking production implementation. |
| B02 | Not fixed | `reqctx/iface.go:23-26,42` and `authz/iface.go:65-90` add the pair and invalidation, but assign transaction-derived epochs to the earlier tenancy step; same-transaction propagation is not specified correctly. See R2-B02. |
| B03 | Not fixed | `idempotency/iface.go:14-18,32-45` adds transactional checkpoints and resumable release, but no recovery/fencing contract for an owner that disappears without `Release`; see R2-B01. The fake also does not model transaction atomicity (R2-M03). |
| M01 | Fixed, narrow | `bootstrap/iface.go:28-47` removes both the empty interface and `App.Files`. It deliberately does not deliver a presigner; deferral analysis below. |
| M02 | Fixed, for type identity | `internal/identity/ports.go:16-33`, `tenancy/iface.go:6-18` use the canonical named identity types. `testkit/fakes_runtime.go:57-63` compiles as a consumer. No real F02 implementation or integration example exists; see dependency caveat below. |
| M03 | Fixed, for the original batch issue | `queue/iface.go:50-74` has entry IDs, group/dedupe/delay, and per-entry failures; `testkit/fakes_queue.go:71-85` and `fakes_test.go:133-138` cover a partial failure. It does not prove provider conformance, and the constructor's receive-side gap is R2-M06. |
| M04 | Fixed, for the original accessor issue | `reqctx/cost.go:3-35` adds synchronized `Total` and `Count`; `reqctx/cost_test.go:8-27` exercises concurrent use. A new accounting error in `Items` is R2-M01. |
| M05 | Not fixed | `testkit/fakes_idem.go:72-161` now has scoped states, conflicts, checkpoints and failures, but reveal-once replay and transactional behavior remain wrong (R2-M03 and R2-M04); mutable state is also exposed (R2-M05). Current-visibility replay is not tested. |
| M06 | Fixed for stated issue | `testkit/fakes_authz.go:34-64,69-74` shares deny decisions and maps hide to 404; `fakes_data.go:81-90` defaults to `FALSE`/`DenyAll`; tests at `fakes_test.go:75-105`. Caller-supplied predicates remain the test author's responsibility. |
| M07 | Not fixed | `testkit/fakes_runtime.go:28-48,91-110` locks router/jobs; `fakes_services.go:34-68` keys usage by workspace; `fakes_data.go:43-49` sorts definitions. But queue counters and mutable snapshots remain unsafe (R2-M05), and queue routing is incorrect (R2-M02). |
| M08 | Not fixed | `testkit/fakes_db.go:33,43-49,59-80` supplies batch errors and checks cancellation; `fakes_queue.go:39-59` blocks. It loses other-queue messages and never delivers publications after subscribe starts (R2-M02), so the requested subscription behavior is incomplete. |
| M09 | Not fixed as an inventory guarantee | `testkit/fakes.go:23,28-30` adds the three requested fake assertions, but `inventory_test.go:15-20,22-33,49-56` exempts `idempotency.Store` and searches only `iface.go` with a raw-text regex. See R2-N01. |
| N01 | Fixed, contract only | `router/iface.go:43-52`, `router/stubs.go:8-9` declare forward-only pagination and rejection of `last`/`before`. The parser is a stub, so rejection was not executed. |
| N02 | Fixed, contract only | `syncid/iface.go:9-15` declares `NextSyncID(ctx, tx, n)` and says the workspace comes from the GUC, matching 06 §9.5. The function panics; its SQL, grants and tenant behavior are not yet verified. |

## New findings in the fix-commit scope

### R2-B01 — Blocker: resumable claims cannot recover a dead owner safely

**Location:** `internal/platform/idempotency/iface.go:32-45`; `internal/platform/testkit/fakes_idem.go:86-94,145-160`.

The only specified transition out of `in_progress` after a failed request is `Release`. If a process is killed immediately after a chunk commits, `Release` never runs: every retry sees `request_in_progress`, despite the committed checkpoint, until the key expires. Expiry/deletion can then allow re-execution of the committed mutation. This contradicts timeout/retry recovery in `features/F04-issues-core.md:348,2328` and batch-18 R2-X3. Conversely, simply reclaiming an old claim on a timer is unsafe while its original worker may still checkpoint, complete, or release: none of those operations has a claim generation or ownership token. Existing `idem_test.go:65-92` explicitly calls `Release`; it is not a process-crash test.

**Fix:** freeze a durable owner/lease or equivalent recovery protocol, including atomic takeover, fencing of stale owners on every state-changing operation, and retention of committed checkpoints. Resolve whether the port needs an ownership token before downstream implementations freeze. Test death before and after every chunk commit, takeover while the old worker is alive, and no duplicate execution.

### R2-B02 — Blocker: authorization epochs are assigned outside the transaction they validate

**Location:** `internal/platform/reqctx/iface.go:23-26,42`; `internal/platform/authz/iface.go:85-90`.

The new contract says the tenancy step fills `Actor.Epochs` from `app.set_context` and that request authorization reads that actor. But tenancy precedes handlers (`features/F00-platform-kit.md:383`), while `app.set_context` is the first statement of **each** `WithTx`/`Read` transaction (`db/iface.go:61-66`, F00:390-391). An epoch obtained in an earlier tenancy transaction can become stale after a revocation and before a later transaction. Comparing a cached entry with that stale actor pair would retain revoked access; a request can also have several transactions. The matching-pair comment alone does not carry the actual new transaction's pair to the authorizer.

**Fix:** specify that each `WithTx`/`Read` creates a transaction-scoped context/actor from the *same transaction's* `app.set_context` result, passed to its callback, and that authz uses that pair or fails closed. Define how explicit `Actor` arguments are refreshed and how system/no-member contexts work. Test revocation between tenancy and the next transaction and between two transactions of one request. The available callback context could support this without necessarily changing `DB`'s method signatures.

### R2-M01 — Major: `Items` does not add the object cost

**Location:** `internal/platform/reqctx/cost.go:13-20,23-27`; `cost_test.go:15-21`.

`Items(n)` increments only `items`; `Total()` remains unchanged. F00:535-537 defines `Items` as a convenience for objects, and conventions §8 charge one unit per object. A handler using `Items(100)` produces actual cost zero for `Limiter.Settle` and `X-Complexity`. The new test explicitly expects only the separate `Add` calls, enshrining the undercount.

**Fix:** add `float64(n)` to units atomically with the count, document how `Add` composes with `Items`, and test `Items` alone, mixed scalar/object costs, and concurrent accounting.

### R2-M02 — Major: queue fake loses messages and ignores live publishes

**Location:** `internal/platform/testkit/fakes_queue.go:39-59`.

`Subscribe("a")` advances one global `delivered` cursor over *all* queues before filtering. A previously published `b` message is consequently lost to a subsequent `Subscribe("b")`. After the initial snapshot, the subscriber only waits for cancellation, so a message published while it is running is never delivered. The existing test publishes `a` and `b` but never subscribes to `b` (`fakes_test.go:121-130`). This makes worker tests falsely pass without processing real queue traffic.

**Fix:** maintain per-queue pending state, wake active subscribers on publish, preserve messages for other queues, honor cancellation before delivery, and model permanent-error handling. Test concurrent subscribers, publish-after-subscribe and cancellation; cover under `-race`.

### R2-M03 — Major: fake checkpoints are post-commit hooks, not atomic transaction state

**Location:** `internal/platform/testkit/fakes_idem.go:99-120,145-160`; `internal/platform/db/iface.go:71-74`; `internal/platform/testkit/fakes_db.go:63-73`.

`Checkpoint` only registers `OnCommit`, whose contract explicitly says best-effort and never for correctness. It can report success before the checkpoint exists; if a release deletes the claim before the hook runs, the hook appends to a detached entry and a retry can own a fresh claim after the chunk commits. Duplicate indices with different bytes are silently accepted, and returned nested checkpoint byte slices alias the store (`fakes_idem.go:93`). The test only models callback success/failure plus an orderly release, not atomic commit/crash or concurrent ownership.

**Fix:** give the fake transaction a synchronized staged-state/commit mechanism shared with the fake store, apply the business effects and checkpoint as one simulated commit, validate duplicate results and indices, deep-copy checkpoint data, and test rollback, competing release/reclaim and commit boundaries. A fake cannot establish real database crash safety; add a later PostgreSQL integration test too.

### R2-M04 — Major: reveal-once replay is indistinguishable from successful replay

**Location:** `internal/platform/testkit/fakes_idem.go:86-96,137-139`; `internal/platform/idempotency/iface.go:14-30,40-43`; `internal/platform/testkit/idem_test.go:57-61`.

`Withhold` stores status 201 and `Begin` returns a normal `Stored` with nil body for both withheld and complete entries. There is no exposed withheld marker in `Stored`; a completed empty-body response is indistinguishable. The test asserts a status-only replay, but D-01 requires `409 replay_unavailable`, not a successful 201 (`12-api-conventions.md:63-65`; data-model/06 §9.4). The same design must distinguish oversized non-replayable responses.

**Fix:** define `Begin` to return a typed `ReplayUnavailable` error for withheld/oversized claims, or expose an unambiguous replay disposition and require middleware to map it to 409. Test both cases and a legitimate empty successful response. Preserve the original secret-free storage rule.

### R2-M05 — Major: fake “snapshots” and counters are not race-safe

**Location:** `internal/platform/testkit/fakes_queue.go:14-20,22-37,49-50`; `internal/platform/testkit/fakes_idem.go:91-96,123-142`.

Queue `Acks`/`Nacks` are exported integers: reading them concurrently with subscriber callbacks races despite the mutex used by writers. `Published()` and `Publish` shallow-copy `Message.Payload`, so callers can mutate queued bytes or race the consumer. Likewise `Complete` stores a `Stored` with caller-owned map/slices and `Begin` returns them by shallow copy, allowing mutation of stored replay or data races after the mutex is released. The passing race test only reads the queue after the writers finish (`fakes_test.go:25-47`).

**Fix:** make counters private with locked getters, deep-copy mutable message and replay fields on ingress/egress, and exercise concurrent readers/mutators with `go test -race`. Alternatively explicitly prohibit concurrent caller mutation, but do not advertise mutable aliased values as snapshots.

### R2-M06 — Major: SQS port cannot implement the required container subscriber

**Location:** `internal/platform/queue/iface.go:71-80`; `internal/platform/queue/stubs.go:16-17`.

`NewSQS` receives only `SQSAPI`, and that interface exposes only `SendBatch`. Yet the returned `Queue` promises blocking `Subscribe` for container/worker mode; receive, delete/ack, visibility extension/nack and DLQ operations cannot be performed through the supplied port. Lambda's event-source mapping is explicitly the exception, not the container contract (F00:450-457). Type-asserting an undocumented extra interface or constructing a hidden SDK client would defeat the frozen injectable port.

**Fix:** define provider-neutral receive/ack/visibility operations (and DLQ strategy) on an injected port, or explicitly split publisher and subscriber constructors/interfaces and update consumers. Test container receive, cancellation, acknowledgement failure and visibility extension; keep AWS SDK types in the adapter.

### R2-M07 — Major: the documented configurable entitlement status has no injection path

**Location:** `internal/platform/apperr/stubs.go:27-29,34-35`; `internal/platform/apperr/doc.go:5-6`.

The fix says `Problem` alone rewrites 403 to 402 from injected instance configuration, without global state. But `Problem` is a package function taking only an error, request ID and language; it has no config, context, receiver or policy input. `EntitlementRequired` also receives only `feature`. A per-instance 402 cannot be implemented as documented without changing a frozen signature or introducing hidden global state. X5 remains open, so neither wire status is a settled universal decision.

**Fix:** freeze an injected/configured problem writer or a status-policy argument, or explicitly make the already-injected router layer choose the status before invoking the unchanged formatter and correct the “Problem only” claim. Test two independent configurations and concurrent calls without global mutable state.

### R2-M08 — Major: checkpoint ordering is unspecified against `Seal` and DEC-2

**Location:** `internal/platform/idempotency/iface.go:37-39`; `internal/platform/events/iface.go:78-84`.

The new checkpoint writes the claim row inside the chunk transaction, but gives no required position relative to `Seal`. `Seal` allocates `NextSyncID`, after which DEC-2 permits only history/outbox/change-log inserts (`data-model/02-issues-core.md:131-144`, `data-model/06-automation-integrations-platform.md:1358`). Calling `Checkpoint` after `Seal` to store a result containing its sync ID updates the claim row after the last permitted lock; calling it before `Seal` cannot yet know the ID. The contract does not say how to obtain a complete replay result while respecting both requirements.

**Fix:** resolve the ordering and representation with the owners before freezing: e.g. reserve/update the claim before allocation and make any later result derivable from an allowed transactionally inserted record, or adopt a specifically approved alternative and update DEC-2. Specify the result's sync-ID requirements and test real transaction lock order and recovery. Do not assume `OnCommit` is an atomic substitute.

### R2-N01 — Minor: interface inventory can pass without an assertion

**Location:** `internal/platform/testkit/inventory_test.go:15-20,22-33,49-56`.

`idempotency.Store` is unconditionally skipped even though its fake exists. The scanner only examines `internal/platform/*/iface.go`, and regex-matches raw source, including comments and strings; a matching comment can satisfy it without a real compile-time assertion. Thus the test does not establish the advertised every-interface inventory.

**Fix:** remove the unnecessary exemption; scan all relevant Go files with AST, parse actual typed `var _` declarations, and maintain a reviewed nonempty-reason exception list for intentional exclusions. Add negative tests that remove an assertion and place a fake match in a comment.

## Narrow fixes and deferrals

- **M01, presigner:** Removing the field is safe *as an explicitly incomplete freeze*, provided F05-U05 owns adding it before any consumer needs `App.Files` and bootstrap constructs `App` with keyed literals (`bootstrap/iface.go:28-30`). Adding an exported struct field is additive for keyed literals and field selectors; existing unkeyed `bootstrap.App{...}` literals break with too few values. Consumers wanting the field before U05 do not compile. The real port and upload result, including method, URL, fields, headers and verification, still need owner agreement. F00:615 remains stale.
- **M09:** the three missing fakes themselves now exist and their assertions compile (`testkit/fakes.go:23,28-29`). The broader guarantee is not safe to claim until R2-N01 is fixed; deferral does not change a production signature, but permits undetected missing fakes.
- **`authz.Plan` terms:** not safe to call this interface fully frozen or start U10/U11 on an assumed shape. `authz/iface.go:55-59` exposes only triviality and count; `visibility/iface.go:53-58` needs an L3 fragment. Adding a required `Terms()`/`Fragment()` method to `Plan` breaks every existing concrete implementation and compile-time assignment, including `testkit.Plan` (`fakes_authz.go:69-74`, `fakes.go:21`); callers invoking a new method cannot compile against the old interface. An agreed optional sub-interface or separate compiler can preserve the existing interface, but its failure behavior and term representation must be fixed before use. Snapshot fields can be added with keyed literals; unkeyed struct literals break. This was an existing deferred risk, not counted as a new fix-commit finding.
- **Module path:** conditionally deferrable only if the current path is accepted as canonical and `repo-layout.md:7` is corrected, or all dependent work waits. Changing `go.mod:1` later breaks every import of `github.com/manish96170/draqen-api/...`, generated imports and scripts until rewritten; Go's `internal` visibility also constrains importers. It is not a method-signature change, but named package identities and interface parameter types change for compiled dependents. No exhaustive external caller inventory was available.
- **Go version:** conditionally deferrable only with an explicit toolchain gate before CI/deployment or other units rely on it. `go.mod:3` requires 1.26; Go 1.25 or older cannot build it as declared (automatic toolchain acquisition may mask this). Raising the baseline can break CI/dev/build images; lowering it may require dependency downgrades and source changes. It is not itself a frozen Go method signature. This run used Go 1.27.1, not 1.26.
- **Identity dependency direction:** `tenancy` imports `identity` (`tenancy/iface.go:6`), so an implementation *inside package identity* that imports `tenancy` to return `tenancy.Resolution` creates an import cycle. A separate adapter package, or a neutral shared port package, avoids this. The current tree builds but no real owner implementation was compiled; settle placement before F02 adopts the port.
- **Documentation drift:** the canonical F00 2.2 still gives old `Allocate`, event, epochs, queue, pagination and `App.Files` signatures (e.g. F00:245-246, 415-420, 449-457, 615), while this PR declares replacements. Synchronize the owning docs before downstream work; `RESOLUTION.md` lists the required handoff. Batch-19/20 DEC-1 and DEC-2 supersede conflicting older F00 prose.

## Checks and things not verified

- `go build ./... && go vet ./... && go test -race ./...`: **passed** on Go `1.27.1 darwin/arm64`. This only covers exercised paths; most production packages have no tests.
- `make lint-lines`: **passed**, 214 files, 0 findings. Build confirms no current Go import cycle; it does not rule out the future identity/tenancy cycle above.
- No implementation of production event sealing, `NextSyncID`, pagination, `app.set_context`, authorization snapshots, idempotency store or SQS adapter was exercised; these remain stubs. No PostgreSQL transaction, crash/commit ambiguity, lock-order concurrency, RLS/role separation, AWS provider behavior, real replay reauthorization, or CI/Go 1.26 runner was verified. The fake order test is not DEC-2's real database lock-order test.
- No GitNexus index exists for this private repository; no graph impact or cross-repository consumer inventory was performed. No comprehensive dependency/security audit, secret scan, full spec reconciliation, or external provider test was performed.
- No PR comment, commit, push, or merge was made. The review is limited to original findings, the three fix commits, and the explicitly requested deferral analysis.
