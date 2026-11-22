# Owner decisions needed after the round 2 review (conventions, F04, F19, F28)

**Status: RESOLVED Nov 22 (batch 18).** The owner answered "take your picks": the **recommended** option of every item (R2-S1..S7, S11, X1..X6, O1..O7, O9..O12) was applied, with all 20 apply-now groups. Record: `features/DECISIONS-ANSWERED.md` batch 18. The text below is kept as the question list.

Date: 2026-11-22. Companion to `RESOLUTION.md` (verdicts) and `APPLY-PLAN.md` (ordered patches). Nothing in the originals was edited. Ids use the prefix `R2-` so they do not clash with the answered D-01..D-19 of batch 15.

Rules applied to every option and recommendation: **all features off by default** (repo rule); column names use the `<verb>_by_id` scheme of `db/ACTOR-COLUMN-RENAME.md` (for example `include_internal_enabled_by_id`, `include_restricted_enabled_by_id`, `created_by_id`, `revoked_by_id`, `updated_by_id`); API and payload names keep their Linear-style names. Claims about Linear, Jira, the MCP spec, Postgres subtransactions, OpenAPI 3.1 generator support and Neon or Lambda throughput are **UNVERIFIED** (nobody measured; reviewer recall). Where a recommendation depends on a number nobody has, it says "measure first".

Severity scale: **CRITICAL** = an actor gets data or authority they should not have, with no further condition; **HIGH** = needs one more condition (a stolen token, an opt-in, a misconfiguration); **MEDIUM** = leaks existence or metadata, or weakens a control; **LOW** = hygiene.

Reading order: part 1 (security gaps, lead), part 2 (the six cross-doc decisions that the report asks for), part 3 (other owner-level choices), part 4 (what needs no decision). A summary table is at the end.

---

## Part 1. Security gaps (decide first)

### R2-S1 Rotate skips the escalation check and the minting gate (CRITICAL)
Findings B1, B2 (part). `createApiKey` carries `x-escalation-check` (F19 l.359-361); `rotateApiKey` (l.388-396) and `rotateOauthSecret` (l.439-447) return a fresh, working secret and carry neither the check nor any reference to `allow_key_minting_via_api`. RULE-25 (l.903) and F19-28 gate "create"; RULE-28 defines rotate as "create new key (same name/scopes/teams)". Result: a holder of `apikey.workspace.manage` with fewer atoms than the workspace key's app user can rotate the key and receive the stronger credential; a stolen `admin` API key can rotate itself or any key, keeping access after the owner "revokes" the first copy only if the grace window is used (`grace_hours` up to 24).

Options:
- **(a) Recommended.** Treat every operation that returns a new secret or changes who holds authority as **minting**, with two layers. Layer 1, the **escalation check** (F02 RULE-14 `authz.CheckEscalation`, `escalation_forbidden`) runs wherever authority is conferred: create and rotate of workspace keys, create and rotate of an OAuth client secret for an app whose `actor=app`, consent with `actor=app`, app-user role change. For rotate the check compares the **rotator's atoms with the key's current effective atoms** (role of the app user, scope, teams), not with the creator's atoms of long ago. Layer 2, the **minting policy** `allow_key_minting_via_api` (default false) refuses create **and rotate** for `api_key`, `app` and `oauth` credentials, for API keys, OAuth client secrets, webhook secrets and incoming-webhook secrets; a first-party session still rotates (personal key by its owner, workspace key by an approver). A key therefore cannot rotate itself while the policy is off. Add a contract extension `x-mints-secret: true` on every operation that returns a secret and a lint rule (F28-U02) that fails the build when an operation has `x-reveal-once` without `x-mints-secret` and without the escalation and policy checks; this closes the "forgot one operation" class permanently.
- (b) Approver-only rotate of workspace keys and app secrets, no policy for the rest. Smaller, but a personal key can still be rotated by the key itself.
- (c) Session-only rotate everywhere. Safest, breaks scripted rotation, which is the reason people rotate.

Recommendation: **(a)**. Cost: one more shared check call per rotate and a lint rule; automation that rotates its own keys must be switched on per workspace by an admin.
Effect on work units: F19-04 (service), F19-05 (rotate handler), F19-07 (`handler_rotate.go`), F19-14 (rotate-secret), **F19-28 (extend to rotate and webhook/incoming secrets, add `escalation.refused` audit rows for rotate)**, F19-21 and F19-22 (one test per rotate operation), F28-U02 (lint rule), F28-U18 (generated CLI commands show `key_minting_disabled`), data-model 01 3.21 (no new column: `rotated_from_id` and the audit row suffice; `revoked_by_id` is set on the old key at grace end), conventions section 7 (add `key_minting_disabled`).

### R2-S2 The restricted-data rule does not cover every event type that can reference a restricted issue (CRITICAL)
Finding A7 (blocker in the report). I-S1 (F19 l.86) suppresses an event only when it carries `ctx.security_level_id`; RULE-13 adds comments, attachments and worklogs. `catalogs/events.md` 4.1 also maps `IssueSLA`, `CustomerRequest`, `RuleRun`, `Reaction`, `IssueRelation` (to a restricted issue), `ProjectUpdate`, `Cycle`, `Project` and others to webhooks. F19 8.3 says Class B is delivered "full" with no entity-level filter, and 8.2 only reads `ev.ctx.security_level_id`. A hook without `include_restricted` therefore receives, for example, an SLA breach or a rule run naming a restricted issue.

Options:
- **(a) Recommended.** A **reference-closure rule**: `eventproj` computes, for every event, the set of issue ids the body embeds or references (`refs.issue_ids`), resolves the strictest level among them, and the envelope carries it as `ctx.security_level_id` (or `ctx.refs_security_level_ids[]` if more than one). The existing suppression logic then covers every type with no per-type code. A type that is not in the **22-type test matrix** (each type: references no issue, references one, references several; restricted and not) is **not deliverable** (fail closed: the type is hidden from the `resource_types` picker until its row passes). Class B types that never reference an issue (`User`, `Member`, `Release`, `Component`, `KbArticle`) pass trivially.
- (b) Launch with Class A plus an allow-list of Class B types that cannot reference an issue; others later. Fastest, but hides `IssueSLA` and `RuleRun`, which customers of webhooks ask for first.
- (c) `include_restricted` suppresses every type that can ever reference an issue (blunt).

Recommendation: **(a)**, with the matrix gating subscribability so that (b) is the automatic fallback for any type not yet green.
Effect: F19-08 (fan-out and `eventproj/webhook_map.go`), F19-10 (samples), F19-22 (matrix), events.md 4.1 (new column "references issue"), and **owner features that emit the events** must populate the reference (F15 SLA events, F14 customer requests, F18 rule runs, F05 reactions): one small request per owner, no new events. S1 S-11 gets one sentence.

### R2-S3 Counts, rollups, graph checks, cascades and reference errors reveal or act on rows the actor cannot see (CRITICAL)
Findings A1, A2, A3 (two blockers in the report). D-08 states the rule, but the specifics still break it: `child_count`, `child_done_count` (F04 4.1 l.201) and `include=sla,demand,counts` have no stated predicate and no cost budget; `rollup_*`, `demand.*` and counts are filterable (4.10); cascade delete (RULE-26) answers "`403` listing the blocking ids" (ids the actor may not see); `parent_not_allowed` lists child ids (RULE-7); the graph limit (RULE-32) is a size oracle; cascade delete, detach and restore write rows the actor cannot see; `label_scope_mismatch`, `component_team_mismatch`, `milestone_project_mismatch`, `cycle_team_mismatch`, `file_not_found` reveal that an id exists and belongs elsewhere; `unknown_reference` and `unknown_filter_field` are used but missing from the 4.5 list. Round 1 A2 and A3 are only half closed.

Options, one per sub-problem:
- Aggregates (A1). (a) viewer-computed counts everywhere (safest, per-viewer cost unbudgeted); (b) assert an invariant "a child is never more restricted than its parent" (**not provable**: S1 lets `security_cascade` default to `none` on the API, so a child can differ); (c) remove `rollup_*`, `demand.*` and aggregate filters from the launch contract. **Recommended: (c) for rollups and demand, (a) for the two fields that remain (`child_count`, `child_done_count`, `comment_count`)**, each computed through the viewer predicate in the same query; no aggregate is sortable or filterable at launch. Rollups return in the fast-follow slice once S8 measures the per-viewer cost (UNVERIFIED until measured).
- Graph checks and cascades (A2). (a) **refuse with a generic `409 conflict`** (no ids, no counts, no `extensions`) if any descendant or linked row is invisible to the actor; (b) cascade under an audited system context; (c) cascade only the visible rows. **Recommended: (a).** Checks may traverse all rows internally (RULE-6, 7, 29, 32 need the truth); responses expose only ids the actor can see. A user who legitimately must delete a tree with hidden descendants asks a holder of `security.override` (already audited in S1). The RULE-32 limit becomes a generic `409`.
- Reference errors (A3). (a) a `resolveVisible(actor, refs)` step before `validate.Structure`; any id that is not visible answers `unknown_reference` (same message, same status); specific mismatch codes are returned **only** for objects the actor can see; (b) collapse every code into one `unknown_reference`; (c) a UI-only flag (not recommended). **Recommended: (a).** `getCreateContext` for an invisible team answers like an unknown team (404), not `403`.

Severity CRITICAL. Effect: F04-U04, U07, U08 (hidden counterparts), U09, U11, U12, U14, U17 (registry rows and tests), U35 (the cascade test currently asserts "403 with ids"); F04 sections 4.1, 4.5, 4.10, 8.2, RULE-6/7/26/29/32; F23 widgets (rollups); S1 l.21 (see R2-S11). New oracle tests: each hidden-versus-absent pair must be byte-identical in status, body and size class (latency is "same class", not a hard gate).

### R2-S4 MCP default has no visibility ceiling (HIGH)
Finding A12. MCP reads with the full visibility of the user: S1 restricted issues and internal comments flow into an LLM context and onward, with no equivalent of the webhook `include_restricted` and `include_internal` opt-ins. `moved_to`, resolver suggestions and ambiguity candidates (RULE-31), `search_documentation` and `Tool.Atoms` have no central visibility check or test.

Options:
- **(a) Recommended.** Two workspace settings in `mcp_settings`: `include_restricted` and `include_internal`, **both false by default**, enforced in one facade (`internal/mcp/facade`) through which every read tool, the resolver and `search_documentation` must pass; the facade applies the ceiling **in addition to** the user's own atoms. `moved_to` and candidates are returned only when the target is visible; invisible targets answer `not_found`. Turning either on needs `mcp.manage` plus an acknowledgement and is audited (`updated_by_id` already exists on `mcp_settings`; add two boolean columns).
- (b) Per-credential ceiling (stricter, much more UI).
- (c) A warning in the settings page only.

Recommendation: **(a)**. Effect: F28-U23, U24 (resolver), U25 (read tools; golden tests for "restricted issue never appears"), U26 (settings), data-model 06 5.5 (`mcp_settings` +2 columns), RULE-29 order of checks, section 11 security test list.

### R2-S5 `/mcp` accepts general API keys (HIGH)
Finding B4. R-F28-4 (l.122) says `audience='api'` keys are accepted on `/mcp` "(users may reuse a key)"; RULE-28 (l.619) ends with a garbled sentence that says nothing rejects; OAuth, session, Firebase and explorer credentials on `/mcp` are unspecified; `dq mcp serve` forwards "the profile's credential"; consent is remembered per workspace and audience but not per scope set. Result: any key leaked from a CI job can drive the MCP tools (and, with write tools on, can act), without ever having been issued for MCP.

Options: **(a) Recommended**: `/mcp` accepts only `audience='mcp'` keys and OAuth grants with audience `mcp`; refuses session (Firebase) tokens, `explorer` tokens and `audience='api'` keys with `403 key_audience_mismatch`; `dq mcp serve` uses a stored MCP-audience credential obtained through the `dqc_mcp` consent flow and ignores `DRAQEN_API_KEY`; remembered consent is keyed on (client, workspace, audience, **scope set**) and re-asks when the scope set grows. (b) Allow read-only `api` keys. (c) A per-key flag, default off.
Recommendation: **(a)**. Publish a **credential-kind by endpoint matrix** (rows: session, `dq_` personal, `dq_` workspace, OAuth `/v1`, OAuth `/mcp`, `explorer`, `mcp`, incoming secret; columns: `/v1/*`, `/mcp`, `/v1/oauth/*`, `/v1/webhooks/in/*`, `/explorer`) in conventions section 7 or 11, tested by one table-driven test in F28-U23 and F19-22.
Effect: F28 R-F28-4, RULE-28, RULE-24, U17 (`auth_login --mcp`), U23, U27, U28; F19 RULE-35; conventions.

### R2-S6 MCP usage log: the contract contradicts the prose, and `args_hash` is a guessing oracle (HIGH; the contradiction is a contract blocker)
Finding A11 (blocker). Prose and R-F28-2 say identifiers are **not** logged (D-05, A17: a log reader could otherwise learn objects they may not see) and the table has `target_count`. The embedded contract returns `McpUsageEntry.targets` (maxItems 10, l.532) and the SQL selects a `targets` column (l.909) that does not exist. `args_hash` (l.116) is an unsalted sha256 of low-entropy canonical arguments, so an `mcp.manage` holder who suspects "get_issue DQ-4711" can confirm it against hidden objects.
Options: **(a) Recommended**: `target_count` only; **drop `args_hash`** (debugging uses `request_id`); add a contract test that no field of `McpUsageEntry` can hold an identifier. (b) Keep `targets` and filter by the viewer's visibility at read time (re-resolves per row, expensive, still leaks existence by omission). (c) Outcome only. If the owner wants dedupe, use a **keyed** HMAC (per-workspace key in the KMS) instead of sha256.
Recommendation: **(a)**. Removing `targets` from the schema and SQL is mechanical (AN-03, no decision needed because D-05 already decided it); only `args_hash` needs this decision.
Effect: F28 4.x schema, SQL, table l.116, RULE-36, U26 acceptance, section 11 test; data-model 06 5.6 (drop one column if (a)).

### R2-S7 Delivery rows, the internal opt-in and member offboarding (HIGH)
Finding A8. Fixed already: `getDelivery` redacts `payload` and `response_excerpt` unless the reader holds the opt-in atoms and level access (D-03), and a URL or header edit clears both opt-ins (RULE-11). Still open: (1) the `Delivery` list rows (F19 l.691-709) return `event_id`, `event_type`, `resource_type`, `error` and `response_status` to every `webhook.read` holder, even for rows projected under another person's opt-in; (2) RULE-12 re-checks the **restricted** enabler (`include_restricted_enabled_by_id`) at fan-out, but the **internal** opt-in is only "hook still has it and policy still allows": `include_internal_enabled_by_id` exists as a column and is never re-checked; (3) RULE-31 and the consumed-events line (l.838) revoke the departed member's keys and grants, **not** webhooks the member created or enabled, so a webhook pointed at an endpoint chosen by a person who left keeps receiving internal data.
Options: **(a) Recommended**: redacted stub rows (for `includes_internal` and `includes_restricted` rows the reader may not see, `event_id`, `event_type`, `resource_type`, `error`, `response_status` are null and `redacted: true`; state and timestamps stay so retry health is still visible); symmetric enabler tracking (internal opt-in re-checked against `include_internal_enabled_by_id` still holding `webhook.internal.enable` and policy `allow_internal_optin`, at fan-out, at every send and at redeliver, with an `internal_enabler_lost_access` flag mirroring the restricted one); on `member.removed` and `member.suspended`, webhooks whose `created_by_id` or either enabler is the member get both opt-ins cleared and, if they had an opt-in, `is_enabled=false` with `disabled_reason='owner_removed'` and an admin notice. (b) Hide rows entirely. (c) Accept and document.
Recommendation: **(a)**. Effect: F19-07, F19-08, F19-09, F19-29; F01/F02 consumers of `member.removed`; data-model 06 4.3 (`webhooks.internal_enabler_lost_access boolean`), `Delivery` schema; test plan D-03 lines.

### R2-S8, R2-S9, R2-S10 (no separate decision)
- **R2-S8** (A5, A13): the database backstop unit and the tenancy invariants block need no decision (D-09 and F19 section 6 already decide them): apply now as AN-14 and AN-20. The only open number is the restrictive-RLS query cost, which belongs to the S8 re-run (UNVERIFIED until run).
- **R2-S9** (explorer in the same JS realm, B5): see R2-O5.
- **R2-S10** (replay of stored idempotent responses after access loss, A4): see R2-X3.

### R2-S11 S1 hidden-count setting contradicts the visibility rule (MEDIUM; new finding N1)
S1 l.21: every dashboard widget, KPI tile and CSV export returns a second figure "restricted (not visible to you)", setting `security.show_hidden_counts` **default true**. F04 D-08 forbids "N hidden" counters in every consumer of F04. A hidden count tells a low-privilege viewer that restricted issues exist and how many, per breakdown, and the delta between two snapshots shows when one is created.
Options: **(a) Recommended**: D-08 wins. Remove the hidden-count figure from the launch scope of S1 and F23, drop the setting (or keep it **default false**, admin-visible only, never in widgets shared to non-admins), and amend S1 l.21. (b) Keep the S1 behaviour but default the setting false. (c) Keep as is (default true).
Recommendation: **(a)**; reinstate later behind an explicit, audited setting if customers ask. Effect: S1 text and its test list, F23 dashboards (widgets, CSV export), data-model 03 setting registry (`security.show_hidden_counts` default).

---

## Part 2. The six cross-doc decisions

### R2-X1 One visibility rule (fixes A1 to A4, A7, A8, A12, A13, N1; includes the database backstop)
Proposed sentence for conventions section 12 and ADR-008: **"Every derived value, join, filter hop, count, placeholder and replayed body uses the viewer's predicate, or it is not returned. A reference the viewer cannot resolve answers exactly like one that does not exist. Checks may read all rows; responses carry only what the viewer may see."**
Recommendation: adopt as written; it is D-08 plus the cases D-08 missed. It is enforced by: R2-S2 (event reference closure), R2-S3 (aggregates, cascades, reference errors), R2-S4 (MCP ceiling), R2-S7 (delivery rows), R2-S11 (hidden counts), R2-X3 (replay re-render), the database backstop of D-09 (typed `VisibleIssues` plus restrictive RLS or security-barrier view; transaction-local GUCs from ADR-011; **fail closed when `app.workspace_id` or the actor GUC is unset**), and the tenant-safety block (credentials are workspace-bound, workspace mismatch answers uniformly, filters and sorts only on fields the viewer may read).
Severity CRITICAL (umbrella). Effect on units: the per-id list above; plus one **backstop unit** in F04 (AN-14) and an oracle test suite unit ("hidden equals absent", bytes, status, size class) shared by F04, F07, F19, F28 (propose `F00-U57`, size M; the unit count changes, regenerate the counts with `tools/work-units`).

### R2-X2 Secret-bearing operations are minting (fixes B1, B2, B4, B5)
Recommendation: R2-S1 (a) as the single rule, R2-S5 (a) for `/mcp`, R2-O5 for the explorer token, R2-O6 for the policy flags. One statement in F19 section 6 and conventions section 12: **"create, rotate, URL change on an opted-in webhook, consent with `actor=app` and an app-user role change are minting: they pass the F02 escalation check where authority is conferred and the `allow_key_minting_via_api` policy where the caller is not a first-party session."** Severity CRITICAL. Effect: R2-S1 list.

### R2-X3 Idempotency, replay and batch semantics (fixes A4, C4, C8; D-01 stays)
Today: scope and reveal-once are decided (D-01). Still open: replay content, the canonical hash, batch atomicity, the wrapper.
- **Replay content.** (a) **Recommended**: store only `{status, resource id, last_sync_id, change_group_id, etag}`; on replay **re-read** the resource through the current read path under the caller's predicate (a deleted or narrowed issue answers `404`, never the old body); reveal-once responses stay unstored (D-01). (b) Keep full bodies and re-authorise on replay (stores sensitive text up to 24 h). (c) Shorten the window to 5 minutes.
- **Canonical hash.** sha256 over RFC 8785 JCS of the JSON body plus method plus route template plus the path parameters; header fields excluded; absent versus `null` are different. (JCS applicability to rich-text `json` fields is UNVERIFIED; the alternative is hashing the raw bytes after the middleware's size cap, with the documented cost that whitespace changes defeat the replay.)
- **Batch.** (a) **Recommended**: atomicity is **per chunk of 50**; the idempotency claim covers the whole request and records the slim result of each committed chunk in the claim row, so a retry after a timeout replays the committed chunks and runs the rest; `continue_on_error=false` means "stop after the first failed chunk; earlier chunks stay committed; the response says so"; the response is capped by slim results (already decided) and the aggregate cap is 250 ids. (b) An async `202` job above a threshold. (c) Cap batches at 50 ids and drop chunking.
- **Wrapper (C8).** (a) bare resource plus `Draqen-Sync-Id` header everywhere; (b) wrapper everywhere; (c) **Recommended**: keep the documented issue-family wrapper (F04, F05, F17, F26 are built on it) and make the split machine-readable with `x-write-envelope: issue-family|bare` on each operation so SDK and MCP generators do not special-case by hand. Also **drop backward pagination** (`last`/`before`) from conventions section 4 for launch (X9: F19 is forward-only; reinstate where a list needs it) and mark `success` as redundant with the HTTP status (kept for compatibility).
Severity HIGH (replay after access loss is a data exposure for up to 24 h). Effect: F00 `platform/idempotency` (U17), conventions sections 4, 6, 18; F04 RULE-23, 4.2, 4.7, 8.2, U07, U14; F19 reveal-once unchanged; F28 RULE-11 and the MCP `save_*` rule (R2-O5); contract extension `x-write-envelope`.

### R2-X4 Which text is the contract (fixes C1, E5)
Facts checked today: 35 fragments, all placeholders; the drift check (F28-U37), paste check (F28-U39) and merge tool do not exist; the embedded YAML in F04 (about 1,450 lines), F19 (about 680) and F28 (about 400) is the only contract text and already drifts (C2, C5, A11). D-14 (answered) says fragments are the only contract after the paste.
Options: (a) paste all three now in the same change that fixes the defects; (b) **Recommended**: keep the owner doc's section 4 **normative per fragment until that fragment passes F28-U39 and the drift check**, with a dated switch recorded in `contract/PASTE-LOG.md` (the doc then shows "section 4 is generated from `contract/<module>.yaml`" and the embedded YAML is deleted, E5 (a)); (c) mark D-14 "target state" and live with two sources.
Recommendation: **(b)**: it states the truth today, costs nothing, and the exit is a unit that already exists. Order of work: F00-U56 (shared components) then F04-U01, F19-01, F28-U01, then U39. `openapi.yaml` stays generated and uncommitted (D-14). The UI and SDK pin the **contract version tag** and CI publishes the merged `openapi.yaml` as a release artefact (not a committed file); amend `ci-cd.md` l.11 and l.14 accordingly (N4).
Severity MEDIUM (process); blocks nothing security-wise but every other fix lands in two places until done. Effect: conventions top note and section 17; F04 section 4.12; F19 4.2; F28 8.2 and U37, U39; `ci-cd.md`; `draqen-api/contract/README.md` (F28-U40).

### R2-X5 Launch slices as executable gates (fixes E1, E2, E3)
Already decided (D-13): F04 core then fast-follow; F19a/b/c; F28 by audience. What is missing is the mechanism. Recommendation: **(a)** every unit gets a `Slice` column (F04: `core`/`ff`; F19: `a`/`b`/`c`; F28: `a`/`b`/`c`), each slice gets its own Definition of Done, and CI fails when a unit of an earlier slice depends on a later one (a 30-line script over the units tables; propose adding it to `tools/work-units` rather than a new unit). The concrete re-tagging and splits are in `APPLY-PLAN.md` section 3 (F04: split U11 undo, U13 merge, U23, U26; F19: split F19-19, 21 to 28; F28: split U26, U31).
Owner choice inside it: **which artefacts make up "API v1.0.0"**. Options: (a) F04 core + F19a + F19c + F28a (contract tooling, mock, JS SDK, explorer, docs) + MCP **read** tools; Python and Go SDKs, the `dq` CLI and MCP write tools follow as `0.x` previews until their conformance suite is green; (b) split F28 into three separately released features; (c) everything at once (today's rollout step 8). **Recommended: (a)**. It matches D-13 and removes the F28b/F28c waits.
Severity LOW to MEDIUM (delivery risk, not exposure). Effect: all three unit tables, the three DoD sections, F28 rollout step 8, `tools/work-units`.

### R2-X6 Serverless profile (fixes D1 to D6)
ADR-011 already makes Lambda plus Neon pooled the default profile; the docs still describe limiter writes, usage rows, a hot counter and gap-free numbers as if a warm process existed, and nobody measured them on Neon (S8 H14 pending).
Recommendation (all marked **measure first**):
- **Limiter (D3, D6).** Edge limits (CDN or gateway rate rules, UNVERIFIED availability per deployment target) for unauthenticated and pre-auth traffic; in-container lease for authenticated traffic; exact persisted leaky bucket only for API-key and OAuth traffic; a workspace aggregate bucket (closes "a workspace with many users is not capped"); F19c launches with the `requests` and `endpoint` dimensions enforced and `complexity` in shadow mode. Priced costs for `/v1/sync`, SSE, `POST /v1/issues/query` and `?count=true` are **declared costs only** (no settle-and-refund for them); SSE auth is a short-lived ticket or fetch-stream, not a query token.
- **Usage (D5).** One structured line per request, aggregated by a scheduled job into `api_usage_hourly` and `mcp_usage_log` (already the F28 Lambda profile); `last_used_at` stays on the 60 s batch; sample denied rows; per-workspace MCP cap and reserved concurrency for `/mcp`.
- **Counter and numbering (D1, see R2-O2).** `NextSyncID` last (done), numbers may have gaps.
- **Dispatch (D4, see R2-O7).** Queue-only dispatch; the DB sweep is reconciliation.
- **Measure before GA** (the S8 re-run list): restrictive RLS cost on the list path, `workspace_sync` row at 200 tx/s, per-`Admit` upsert on Neon, claim latency, 250-item batch under chunking.
Severity MEDIUM (availability and cost, not confidentiality). Effect: F19-02, F19-03, F19 8.4, RULE-43/45/47, conventions 8, 16, 17; F28 8.9 usage sink and U26; F04 8.2, U14; spike S8 scope.

---

## Part 3. Other owner-level choices

### R2-O1 Rich-text saves must not invalidate scalar edits (C3; MEDIUM)
Today a content save bumps the single `version`, so an autosave makes the next chip edit fail with `409` (F04 RULE-40 l.1942). Options: **(a) Recommended**: separate `content_version` for the three rich-text fields (their own `expected_etag` already guards them); `version` bumps only on scalar changes; (b) optional `expected_version` on single-field PATCH with per-field conflict detection from `issue_events` (heavier); (c) client rebase on `409`. Effect: data-model 02 (`issues.content_version`, trigger-owned like `version`), F04 RULE-22/40, 4.4, U09; F05 `PUT /content`.

### R2-O2 Gap-free issue numbers (D1; MEDIUM)
RULE-1 holds the team counter row lock from allocation to commit, across gates, SLA recompute and cascade. Options: **(a) Recommended**: allow gaps; allocate the number as late as possible (just before the insert, after validation and the gate dry-run), so a failed gate wastes a number rather than serialising writers; (b) allocate just before commit and keep gap-free (needs the gate outcome first); (c) keep as is with a measured lock-hold budget. Cost of (a): the visible gap after a failed create (Jira shows gaps; Linear behaviour is UNVERIFIED). Effect: F04 RULE-1, 8.2, U04 and U07 tests ("50 concurrent creates give 50 distinct numbers" stays; "no gap on rollback" goes), 4.7 batch chunks.

### R2-O3 Instance flags that default on (N3; LOW)
`f19.explorer`, `f19.incoming_webhooks` (F19 l.1187), `mcp.enabled` kill switch and `explorer.enabled` (F28 l.1028) are on by default; workspace-level MCP is off. Options: **(a) Recommended**: instance flags default **off** and are switched on by the release configuration per slice (consistent with "all features off by default" and with F19a/F28a shipping in stages); (b) record these four as the documented exception (kill switches are "on" by nature); (c) leave. Effect: F19 13, F28 13, F19-15, F28-U29 tests.

### R2-O4 OAuth refresh grace (B3; MEDIUM)
RULE-36 (l.916): a replay of the immediate predecessor within 10 s issues a new pair and revokes the unused successor. An attacker holding a stolen predecessor wins the race against the victim. Options: **(a) Recommended**: remove the grace; reuse detection revokes the grant; the SDKs already persist the new refresh token before returning (F28 oauth helper); (b) keep the grace but only for the same `client_id` **and** source IP and notify the user on use; (c) keep as is. Effect: F19 RULE-36, 8.7, F19-30 acceptance and the D-04 test line; F28 SDK refresh behaviour note.

### R2-O5 Explorer isolation and MCP writes (B5, B6; MEDIUM)
- **Explorer.** Scalar runs in the app's own Shadow DOM, the same JS realm as the session. Options: **(a) Recommended**: render the explorer in an **opaque-origin sandboxed iframe**; the token goes in by `postMessage`; remove the "Use my API key instead" input; add `explorer` to `Principal.Kind`; explorer tokens are **denied on every `x-mints-secret` operation** (R2-S1) and on `createExplorerToken` itself; rate-limit minting (for example 10 per session per hour) and purge expired rows with the session job; (b) keep the Shadow DOM with a runtime canary test and the existing CSP; (c) static reference only (no Try-it). Cost of (a): a second bundle entry and postMessage plumbing in F28-U29; the Shadow DOM focus work in 9.1 changes.
- **MCP writes.** Keep per-tool opt-in (D-05). Add: writes that publish **customer-visible** text (`save_comment` with customer visibility, `save_customer`) are separate opt-in tools; remote images are stripped on write; every `save_*` carries an idempotency key derived from (credential, tool, canonical arguments, 60 s bucket) so a model retry cannot double-create (the derivation is a **proposal**); ship named presets (`read_only` default, `triage`, `support`, `full`) so admins do not "select all" over about 35 toggles.
Effect: F28 9.1, RULE-40, U09, U26, U29, conventions section 12; F26 shell for the iframe route.

### R2-O6 One policy flag for three risks (B2; MEDIUM)
`allow_key_minting_via_api=false` also stops OAuth apps from creating webhooks (RULE-25 l.903, F19-28). Options: **(a) Recommended**: two policy keys, both default false: `allow_key_minting_via_api` (keys, apps, consents, rotate) and `allow_webhook_create_via_api` (webhooks and incoming secrets), with the escalation check kept for webhooks; (b) one flag with an admin flip; (c) remove app-owned webhooks. Effect: F19 RULE-25, section 6, `workspace_settings.security_policy` (data-model 01), F19-28, UI text.

### R2-O7 Webhook payload storage, claim path and dispatch (A9, D4; MEDIUM)
- **Claim (A9).** The claim runs on the system pool and returns `payload_enc` (F19 8.5), against the `WorkspaceTx` rule. **(a) Recommended**: a named, narrowly typed exception `ClaimDue()` that returns **ids only** (`id`, `created_at`, `workspace_id`); payload and secret are loaded inside `WorkspaceTx`; `workspace_id` and `delivery_id` are bound into the AES-GCM AAD; the D-09 cross-workspace test then targets the loading step. (b) Per-workspace claim (a scan per workspace per tick). (c) Document and audit the exception.
- **Dispatch and storage (D4).** **(a) Recommended**: one stored payload per (event, audience, restricted flag) in a shared row referenced by the delivery rows (saves the per-row copy at 20 hooks times 1,000 events per second, a target number nobody has measured on Neon), queue-only dispatch (the DB sweep becomes a 5 minute reconciliation for lost messages), a per-hook circuit breaker and per-tenant fairness (S10 fair-queueing spike), disabled hooks removed from the sweep. (b) DB-only dispatch. (c) Keep.
Effect: F19-08, F19-09, F19-29, F19 8.2, 8.5, 8.8, data-model 06 4.3 (new payload table or column), erasure hook (RULE-13 finds rows by `event_id`; with shared payloads it crypto-shreds one object).

### R2-O9 Conventions page altitude and history in normative text (E4, F2; LOW)
Options: **(a) Recommended**: after the decisions land, cut the conventions page to cross-cutting rules plus pointers (webhook signing, gate schema, `NextSyncID` internals move to F19, F06, F17), and move sections 18 to 21 and every "earlier version said / resolved / batch 15 / owner Nov 20 / withdrawn" phrase to the decision log (`features/DECISIONS-ANSWERED.md` already holds it); (b) mark each remaining exact value "(normative: owner)" and generate the tables; (c) split into a conventions page and a decision log. Effect: documents only; do it last (APPLY-PLAN phase 5).

### R2-O10 Roadmap list (G1; LOW)
Record each as in scope, non-goal or deferred, in one "not in v1" table per doc: manual-order write, batch create, clone issue, trash list, webhook event or action filter, granular scopes, token introspection, M2M OAuth and DCR beyond the instance flag, SDK `batch-update` and `/v1/sync` helpers, MCP prompts and resources. **Recommended**: non-goals for all except the SDK `/v1/sync` helper and manual-order write (deferred, post-v1). Linear and Jira comparisons stay UNVERIFIED.

### R2-O11 Workspace header mismatch status (A13; LOW)
F19 section 6 says `X-Draqen-Workspace` that differs from the credential workspace answers `403 forbidden`. Options: **(a) Recommended**: keep `403`, and answer the **same** `403` for an unknown slug so the status never reveals whether the other workspace exists; (b) `404` for both. Effect: conventions section 1, F19 section 6, F28 RULE-8.

### R2-O12 SDK `sync` helper and the sync guide (C7; LOW)
The guide list names `sync-with-updated_at.md` although `order_by=updated_at` is not a sync cursor (conventions l.108). **Recommended**: rename the guide (`incremental-sync.md`, pointing to `/v1/sync`) now (apply now, AN-18); defer a `sync.pull` helper to post-v1 (R2-O10). Option: add `F28-U41` (JS `sync.pull`, size S) to F28a.

(R2-O8 is intentionally unused.)

---

## Part 4. Needs no decision (apply now, see APPLY-PLAN section 1)

20 patch groups, AN-01..AN-20: timestamp unit and conventions section 9 cleanup; remove `targets` from the F28 contract and SQL; garbled RULE-28; F04 error-code list; F04 YAML mismatches; consistent batch wording (the D-11 text); slice tags, split units and per-slice DoD for F04, F19, F28; F19 `putIncomingEndpoint`, `/oauth/authorize`, the broken `302` mapping and the test-plan 403; cross-references and unescaped pipes; glossary; F04 backstop unit; narrowing owners and alarm; CLI host binding; guide rename; risks mitigation column; tenancy invariants block.

## Summary table

| Id | Topic | Severity | Findings | Recommended | Units most affected |
|---|---|---|---|---|---|
| R2-S1 | Rotate is minting | CRITICAL | B1, B2 | (a) escalation check where authority is conferred, minting policy on every secret-bearing op, lint `x-mints-secret` | F19-04/05/07/14/28, F28-U02 |
| R2-S2 | Restricted data, every event type | CRITICAL | A7 | (a) reference closure plus 22-type matrix, fail closed | F19-08/10/22, events.md 4.1 |
| R2-S3 | Counts, cascades, graph checks, reference errors | CRITICAL | A1, A2, A3 | drop rollups from launch, viewer counts, generic 409, `resolveVisible` | F04-U04/07/09/11/12/14/17/35 |
| R2-S4 | MCP ceiling | HIGH | A12 | (a) two workspace settings default false, one facade | F28-U23/24/25/26 |
| R2-S5 | `/mcp` credentials | HIGH | B4 | (a) `mcp` audience only, credential matrix | F28-U23/27/28/17 |
| R2-S6 | MCP usage log | HIGH | A11 | (a) `target_count`, drop `args_hash` | F28-U26 |
| R2-S7 | Delivery rows, enabler, offboarding | HIGH | A8 | (a) stub rows, symmetric enabler, clear on removal | F19-07/08/09/29 |
| R2-S11 | S1 hidden counts | MEDIUM | N1 | (a) D-08 wins | S1, F23 |
| R2-X1 | One visibility rule | CRITICAL | A1-A4, A7, A8, A12, A13 | adopt sentence and backstop | cross-doc, new oracle test unit |
| R2-X2 | Minting | CRITICAL | B1, B2, B4, B5 | R2-S1 (a) | see S1 |
| R2-X3 | Idempotency, replay, batch | HIGH | A4, C4, C8 | ids-only replay, chunk atomicity, keep wrapper with `x-write-envelope` | F00-U17, F04-U07/U14 |
| R2-X4 | Contract source | MEDIUM | C1, E5 | (b) doc normative until paste check green, then delete | F00-U56, F28-U37/39 |
| R2-X5 | Slices as gates | LOW-MEDIUM | E1, E2, E3 | tags, per-slice DoD, CI rule, v1 = F28a + MCP read | all three unit tables |
| R2-X6 | Serverless profile | MEDIUM | D1-D6 | edge limits plus lease, aggregate bucket, emit-then-aggregate, measure first | F19-02/03, F28-U26, F04 8.2 |
| R2-O1 | Content vs scalar version | MEDIUM | C3 | (a) `content_version` | data-model 02, F04-U09 |
| R2-O2 | Gap-free numbers | MEDIUM | D1 | (a) allow gaps | F04-U04/U07 |
| R2-O3 | Flags default on | LOW | N3 | (a) default off | F19 13, F28 13 |
| R2-O4 | OAuth grace | MEDIUM | B3 | (a) remove | F19-30 |
| R2-O5 | Explorer and MCP writes | MEDIUM | B5, B6 | iframe sandbox; separate customer-visible write opt-in; presets | F28-U09/26/29 |
| R2-O6 | Split policy flags | MEDIUM | B2 | (a) two flags | F19-28 |
| R2-O7 | Claim path and payload storage | MEDIUM | A9, D4 | (a) ids-only claim, shared payload, queue-only | F19-08/09/29 |
| R2-O9 | Conventions altitude, history | LOW | E4, F2 | (a) cut, last | docs only |
| R2-O10 | Roadmap list | LOW | G1 | non-goals plus two deferred | docs only |
| R2-O11 | Workspace mismatch status | LOW | A13 | keep 403, uniform | conventions, F19 |
| R2-O12 | Sync helper and guide | LOW | C7 | rename guide now, defer helper | F28 docs |
