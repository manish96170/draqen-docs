# Wave 1, batch 14: results of api #89, #90, #91, #92 and #94 (documentation only)

Written Dec 8 2026. Scope: record what merged in `draqen-api` after `08cf6e76`, what stays unwired, what is parked, and the open owner items. **This file changes no unit count.** Heads read with `git ls-remote`: `draqen-api` main `a1b6be37`.

## 1. Merged
| PR | Unit | Result |
|---|---|---|
| #89 | F00-U74 | Extension names normalised as decided in B48-1: canonical `x-permissions`, `x-cost`, `x-entitlement`; an allow-list; a validation walker with a position table. The aliases (`x-rate-limit-cost`, prose `x-rate-cost`, `x-atom`) and `x-rate-limit` are rejected on purpose. |
| #92 | F00-U113 | `PgSource` (Postgres `flags.Source`) reads `feature_flags` through the `feature_flags_effective` view (effective-row semantics). `Load(uuid.Nil)` in a workspace-bound actor context fails closed with `flags.ErrWorkspaceActor`. **Not wired** into a binary. |
| #91 | F00-U116 | SQS DLQ recorder `adapters.DeadRecorder`. It trusts IAM-restricted producers; the workspace must exist and be active; error classes use fixed codes; delivery is at least once. **Not wired:** `cmd/worker` still returns `ErrNoDeadRecorder`. Deployment needs `ReportBatchItemFailures`, `maxReceiveCount` equal to `MaxReceive`, and a visibility timeout longer than the invocation timeout. |
| #94 | F00-U118 | Module consumer registry: `App.RegisterConsumer`, a sealed registry, a spill resolver bounded by `events.MaxSpillBytes` (64 MiB), `ErrPayloadTooLarge` and `ErrPayloadCorrupt` as permanent failures, and a tick-jobs republish dispatcher in SQS mode. `OnCatchUp` and `CatchUpDue` are **still not wired**. |
| #90 | security fix | Contract merge tool: `x-internal` operations and internal-only schemas could reach the public file through `$ref` path items, YAML merge keys and aliases, encoded refs and payload `$ref`. One position-table walker now decides. Fail-closed codes: `E_YAML_MERGE_KEY`, `E_YAML_KEY_NOT_PLAIN`, `E_INTERNAL_NOT_BOOL`, `E_INTERNAL_OVERRIDE`, `E_PUBLIC_UNPRUNABLE`, `E_REF_UNSUPPORTED` (`$dynamicRef`, `$anchor`, and local `#...` in URI fields such as `externalValue`, `externalDocs.url`, info URLs). The real contract is unaffected; outputs are byte-identical. |

Known limit of #90: a fragment-only URL such as `externalDocs.url: '#details'` is rejected, although OpenAPI 3.1 allows it (relative to the server URL).

## 2. Parked
api #93 (F00-U114 `LimiterStore`, draft). An independent review found six defects of the in-process bucket design: unbounded memory, usage lost on rollback, a mixed-workspace flush that wedges, a replay that counts twice, a hidden lock-order violation, and no accuracy across instances. Recommended direction: a migration with `SECURITY DEFINER` limiter functions that the app role runs inside the request transaction (the transaction-only counterpart of `PgStore`). That changes the row scope and probably its size (S to M). **Owner decision; no count change was made.**

## 3. Documentation corrections in this batch (wording only)
- F00-U74 acceptance named the legacy extensions as accepted; it now names the decided canonical names and states that the legacy names are rejected under B48-1.
- F00-U113 row said it reads "entitlement and settings tables"; flags live in `feature_flags` and are read through `feature_flags_effective`; the row now also says the server wiring is not part of the unit.

## 4. Process lessons
- Reviews took 3 to 9 rounds per pull request.
- CI timing flake: `internal/platform/obs` `TestReloadWithin60s`.
- GitHub Actions sometimes does not start on a push.
- staticcheck QF findings show only in CI, not in a local run.
- The OpenAI review model refuses prompts framed as adversarial attacks. Use neutral correctness-review wording.

## 5. Open owner items
1. U114 design (see section 2).
2. U113: the system path for a nil workspace (`Load(uuid.Nil)` fails closed for a workspace-bound actor; which actor may load instance flags is not decided).
3. U116: the trust boundary (IAM-restricted producers) and events without a workspace.
4. U118: SQS job messages carry a pointer payload `{v:1, job_id}` and the system role cannot read `jobs.payload`; the SQS-side runner is not part of the unit. Review note: a spill above 64 MiB written earlier would now fail permanently; no such data exists.
5. **Proposal, not counted:** a wiring unit that connects `OnCatchUp`, `CatchUpDue`, `DeadRecorder` and `PgSource` into the `cmd/` binaries has no unit row today. Proposed as a new row for the owner to count; no row or count was added here.
