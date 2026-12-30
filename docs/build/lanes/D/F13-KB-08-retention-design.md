# F13-KB-08 PR3: version retention design for QD-28

**Status: provisional, design only; not approved or implementation-ready.** This
follows the existing [KB-08 claim](../../claims/F13-KB-08.md), not a new unit.
PR1 and PR2 are merged (api #312 and #316); PR3 is not built. QD-26, including
irreversible deletion and any customer-visible retention/notice promise, remains
with the owner. Retention must default **OFF** and cannot be enabled, merged or
run as deletion without the applicable owner words and reviews. KB-10 is a
separate held unit; nothing here changes its claim, branch, code or scope.

F13 RULE-2 and KB-08 describe retaining published history and the last 20
drafts. QD-26 recommends configurable N=20, but neither N nor an alert window
is newly approved here. Michael's QD-28 application of B96 is a derived pattern
call, not owner approval of deletion. The older lane D handoff's stateless age
rule is not a demonstrated alert window; it is superseded as a design proposal
by the unresolved notice requirement below. Lane A's two Dec 30 read-only
assessments are review input, not signoff; no design PR or tests were reviewed.

## Evidence at api main `6bf03cfeb54e32356d2f42a73e5a1caea0b451cc`

- `db/migrations/kb/20261210120400_history_grants_followup.sql` revokes
  `draqen_app` DELETE on versions. `tests/roles/planning_base_grants_dbtest_test.go`
  pins no version DELETE and no article UPDATE for `draqen_definer`; a
  `FOR UPDATE` design cannot simply run with the current grants. Never regrant
  app DELETE. `db/migrations/kb/20261210120300_claim_functions.sql` gives the
  shared definer an article SELECT policy `USING (true)`.
- `internal/platform/db/roleswitch.go` claims on a system pool, then works in
  a **separate** app transaction. `draqen_worker` is LOGIN NOINHERIT with
  SET-only membership in app, not automatic app privileges; see
  `db/migrations/platform/20260101000500_roles_and_grants.sql` and
  `deploy/sql/draqen_roles.sql`. Switching to app does not supply worker-only
  EXECUTE. A pool's name is not proof of PostgreSQL identity.
- `internal/platform/queue/pg_finish.go` fences settlement and extension, not
  business writes. `internal/platform/queue/iface.go` and
  `internal/platform/jobs/iface.go` expose no claim token; heartbeat loss is
  detected asynchronously (`internal/platform/jobs/run.go`). No existing
  worker-login, same-transaction business fence is demonstrated.
- `db/migrations/platform/20260101000500_roles_and_grants.sql` grants
  `draqen_app` SELECT and INSERT on tenant `jobs`, plus UPDATE on fields
  including `state`, `locked_by`, `locked_until` and `heartbeat_at` under RLS.
  Therefore a matching job, token and lease alone do not prove trusted issuance
  or target authorization. This is a trust-boundary concern, not evidence of an
  existing deletion exploit.
- `db/migrations/kb/20261210120000_kb_core.sql` has workspace-composite
  source-version FKs and **deferred** article draft/published FKs;
  `db/migrations/kb/20261210120200_kb_feedback_stats.sql` adds the feedback
  version FK. They can reference a version belonging to a different article in
  the workspace. Locking only the candidate's article does not serialize them.
- `db/migrations/platform/20260101000758_jobs_claim_by_id.sql` explains that
  privileges and permissive RLS policies of `draqen_definer` accumulate across
  every function it owns. The `kb` SQL schema proposed below is not created in
  current migrations; schema ownership/USAGE must also be reviewed.

## Candidate interface and security boundary

For review only, propose one `SECURITY DEFINER` operation, with pinned
`search_path = pg_catalog, pg_temp` and schema-qualified objects:

```text
kb.purge_article_versions(p_workspace_id uuid, p_article_id uuid,
                          p_keep integer, p_job_id uuid, p_claim_token text)
  RETURNS bigint
```

This exact identity, return meaning (deleted-row count, tentative until the
transaction commits), argument types, schema, owner, and any surrounding
platform API remain provisional.
Only the worker role would receive EXECUTE; PUBLIC and all other runtime roles
would not. The function owner necessarily retains its inherent owner access.
Provisioning and role-graph changes, including schema creation, need lane A
and security review; a proposed signature is not an owner-approved inventory
entry. No grant, role, migration or job exists as a result of this note.

The function must fail closed for null/invalid arguments, a missing or invalid
context workspace, or a workspace different from `p_workspace_id`. Every SQL
read, lock, join, reference check and delete must explicitly constrain the
workspace, including the jobs and notice records. The context GUC is a
cross-tenant bug guard, **not authentication**: a caller can set it. The
operation must derive the enabled setting, approved keep policy and any notice
eligibility from trusted protected state, not caller-provided cutoffs or a
forged `p_keep`; a mismatch, absent state or unknown policy refuses work.
No untrusted role may alter that state or invoke a more privileged wrapper.

The enabled flag and every policy input that can affect a delete must be
serialized with deletion, not merely read once from a cache or earlier
transaction. A possible protocol is to lock the protected workspace policy row
in the deleting transaction until commit, while enable, disable and policy
updates acquire a conflicting lock; an equivalent generation check is acceptable
only if it proves the same commit ordering, including concurrent changes after
the check. Once disable commits, no stale read or old generation may authorize
a later delete commit. The ordering and locks are unproven, not existing
platform capabilities; if the guarantee cannot be established, refuse deletion.

## Worker transaction and live fence: unresolved prerequisite

Lane A must design and prove a real worker-login transaction, including both
Postgres `session_user` and `current_user`, connection-pool behavior, reset and
transaction retries. Immediately before invocation the caller must prove both
are `draqen_worker`; inside a SECURITY DEFINER function `current_user` becomes
the function owner, so it cannot be used there to prove the caller's prior
`current_user`. An inner `session_user` check and EXECUTE ACL are additional
guards, not substitutes for proving the invoking identity. Test worker login
both directly and after `SET ROLE draqen_app`, plus an app or system login
attempting the operation; do not equate a pool label with identity.

The proposed platform path must securely convey the current claim token and job
id to **each** worker transaction/retry; its trustworthy issuance, integrity
and provenance are **not established** by the current jobs grants. In the same
transaction as each protected write, lock/serialize the relevant claim against
takeover and reaper, then validate job id, workspace, expected job kind,
running state, token and unexpired lease using trusted database time at the
write. Hold the serialization lock through commit/rollback; define timeouts,
lock order, lease expiry while blocked, cancellation and retry behavior. A
stale, missing or mismatched claim causes no business writes or success count.
Prove that takeover cannot commit between validation and the protected write,
including when expiry occurs during a transaction. Settlement fencing,
heartbeat, a prior claim check, or an app-pool transaction alone is not this
proof. Current job APIs lack this contract: until lane A provides and tests a
safe mechanism, this path must refuse to run.

Independently prove that an authorized issuer, not an app-controlled job or
mutable job field, authorizes this privileged operation and binds the claim to
the expected job kind, workspace and exact target article. The proof must
cover issuance, updates, token and target reuse, all worker entry points and
retries, and show that an app-created or altered job cannot make the worker a
confused deputy. Matching a job row or token is not that proof. The binding
mechanism and its privilege implications require lane A and independent
security review; until proven, refuse the operation rather than infer trust
from the queue.

## Candidate set and concurrency: unresolved prerequisite

Candidate selection **and deletion** must each constrain both
`workspace_id = p_workspace_id` and `article_id = p_article_id`. Compute the N
newest `draft`/`in_review` versions **per target article**, ordered
deterministically by version number and id, within that workspace and article;
another article's versions must neither consume this N nor be deleted by this
invocation. The proposed conservative keep set also includes all target-article
`published` and `superseded` rows; versions referenced by **any** current
workspace article's `published_version_id` or `draft_version_id`; versions
referenced by any workspace version's `source_version_id` or any workspace
feedback's `article_version_id`; and any other extant schedule/review pointer
discovered in a fresh schema inventory. Reference checks span the whole
workspace, including other articles, even though candidates are article-scoped.
Keep unknown states or references rather than guess. Do not clear references,
rewrite feedback, or cascade as a workaround. This conservative superset is
not a decision to discard other history.

Article and candidate-version locks alone do not establish the above invariant:
another article, translation or feedback writer can create a reference, and
article pointer constraints are deferred until commit. A mere NOT EXISTS scan
or a caught FK error is not a complete concurrency protocol. Lane A and security
must prove a common lock/serialization protocol followed by **all** relevant
writers, including deferred-FK commit ordering, or prove a suitable database
isolation alternative; document lock ordering, deadlock handling and both
orders of every interleaving. If that cannot be proven, refuse or skip the
candidate with no delete. Foreign keys remain a final integrity backstop, not
the mechanism that proves preservation of a concurrently created reference.
Candidate selection, reference recheck, optional notice checks and mutation
must be atomic with the live claim fence. Bound batches and duration; failures
roll back the entire transaction, with retries revalidating everything.

## Notice and privileges: owner and lane A choices still open

If the owner requires an alert interval, version age, a log or a stateless
audit row cannot prove that an alert was delivered or that the interval has
elapsed. A possible design uses protected durable candidate/notice state keyed
to workspace, version and policy generation, plus a transactional outbox.
Before implementation the owner must choose recipients, channel, delivery
success versus attempted-send timing anchor, interval and cancellation/change
semantics. As a conservative **proposal**, require a matching successful
delivered notice and start the interval at a protected delivery-acknowledgement
timestamp; this is not an owner decision. If the owner instead chooses an
attempted-send anchor, its exact evidence, failure semantics and safeguards
remain to be specified and independently reviewed, not inferred here. Lane A
must specify authenticated delivery acknowledgements, retry/backoff,
dedupe/idempotency, outages, clock and policy changes, and a durable timestamp
that cannot be forged or backdated by an app actor. Under the conservative
proposal, the purge checks successful notice state and elapsed interval inside
its fenced transaction; missing, uncertain, failed or stale state refuses
delete. Define whether candidate changes invalidate notice and start a new
interval. Do not infer any QD-26 answer from B97.

Owner/security and lane A must compare: (1) extending `draqen_definer` with
minimum column privileges and narrowly scoped policies, which expands authority
of **all** its functions and needs a whole-owner audit; (2) a separate NOLOGIN
owner with only the proven necessary grants/policies, which changes the role
graph, deployment and existing lint/role contracts; or (3) a proven alternate
locking design with a smaller privilege footprint. B96 and current role tests
do not themselves authorize a new owner or wider privileges. No option has been
approved. All options must preserve forced RLS, explicit tenant predicates,
non-bypass roles and the prohibition on app DELETE.

## Future change inventory and test plan (not authorization)

After the above decisions, an implementation proposal must reconcile these
existing API paths, not edit shared lane A files unilaterally:

- `tools/lint/definerlint/inventory.go` and `tools/lint/definerlint/check.go`
  (current owner is hard-coded); `tests/roles/inventory_dbtest_test.go`,
  `tests/roles/catalogue_dbtest_test.go` and
  `tests/roles/planning_base_grants_dbtest_test.go`; the security inventory
  aggregator `internal/platform/testkit/security/inventory_test.go` and the
  existing KB article policy pins in
  `internal/platform/testkit/security/inventory_planning_test.go`. There is
  **no** `internal/platform/testkit/security/inventory_kb_test.go` today; a KB
  function would need a reviewed KB-specific inventory and role/ACL, schema
  and matrix assertions.
- `tools/lint/migrationlint/roleswitch.go`: only if an actual migration uses a
  role-switch window, lane A must review an exact module/version/name/phase,
  signature and statement-bound exception and rejection tests; do not assume
  an exception is necessary or approved. Any new table/columns, RLS and role
  changes also require the applicable planning-column, role graph, fixture and
  security inventories. Job registration and worker access belong to lane A.

Future tests must exercise real login identities and role membership; PUBLIC,
app, system and other roles denied; null/mismatched/forged workspace; shared
definer cross-tenant and search-path attacks; OFF, absent or tampered settings;
invalid keep count; stale, expired, forged, mismatched or taken-over claims;
app-created or altered jobs and forged claim fields; mismatched issuer, kind,
workspace or article; and token/target reuse across jobs or articles. Verify
all such cases fail closed without a privileged write. Include rollback,
cancellation, reaper, retry and two concurrent claimants. Race tests
must cover publish/restore/review, source and feedback references from a second
article, both transaction orders, deferred pointer commit, savepoints, FK
violations and concurrent notice/policy changes, proving no protected reference
is lost. Test two articles in one workspace with more than N drafts each: an
invocation for one neither ranks nor deletes the other's versions, including a
mismatched candidate, while cross-article references remain protected. Test
both policy race orders: disable or a policy change commits first and a stale
purge refuses; or purge holds its serialization guard first and disable/change
cannot commit until the purge commits or rolls back. Include retry and old
generation cases. Notice tests need recipient, success/failed delivery,
duplicate and retry behavior, timing boundary, reset and crash recovery. Include
grant/ACL negative tests and the shared-owner blast-radius audit, plus bounded
batch and deadlock tests.

These require an implementation, real PostgreSQL worker logins and at least
two controlled concurrent transactions; unit mocks or existing settlement tests
cannot prove them. Docker availability and remote DB CI are not assumed. This
docs-only proposal runs no DB tests and asserts no test feasibility result or
security approval. Independent security and lane A review of the actual draft
head, followed by owner decisions and a separately authorized implementation,
are required before PR3 could be considered.
