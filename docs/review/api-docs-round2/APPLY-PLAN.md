# Apply plan for the round 2 review (second writer)

**Status: APPLIED Nov 22 (batch 18)**, in the order of the table below; see `features/DECISIONS-ANSWERED.md` batch 18 for the answers and the recorded deviations (numeric ids for split units, payload AAD binds the payload id).

Date: 2026-11-22. Inputs: `RESOLUTION.md` (verdicts and exact locations), `DECISIONS-NEEDED.md` (ids `R2-*`). Nothing in the originals was edited by the review. Line numbers are today's; re-locate by heading and rule id because other writers may touch these files (a column-rename sweep touched all four on Nov 21).

## 0. Rules for the writer

1. **Section 1 (`AN-nn`, "apply now") needs no owner answer.** Do it first. Do not change text already answered in `features/DECISIONS-ANSWERED.md` (batches 11 to 16); the AN items only make the docs agree with those answers.
2. **Sections 2 and 3 wait for the owner.** Apply the owner's option; if the owner says "take your picks" (as in batch 15), apply the **Recommended** option of each `R2-*` item. Mark each edit with the decision id (`R2-S1` and so on), the same way batch 15 marked `D-nn`.
3. **Column names** use the `<verb>_by_id` scheme (`db/ACTOR-COLUMN-RENAME.md`): `include_internal_enabled_by_id`, `include_restricted_enabled_by_id`, `created_by_id`, `revoked_by_id`, `updated_by_id`. Polymorphic actors keep the `_type` + `_id` pair. API, webhook and event payload names keep their Linear-style names (`creator_id` in the F04 issue JSON, `revoked_by` in payloads). Do not introduce `*_by` or `*_by_user_id`. Run `python3 docs/db/check_actor_names.py` after every phase; it must still print `old-name hits: 0`.
4. **All features off by default.** Every new setting, flag, tool or policy below defaults to false or off. No new default may enable anything.
5. **Unverified claims stay marked UNVERIFIED** (Linear, Jira, MCP spec, Postgres subtransactions, OpenAPI 3.1 generator support, Neon and Lambda numbers). Do not turn recall into fact while rewriting. New numbers in this plan (alarm thresholds, rate caps) are **proposals** and are marked so.
6. No em dashes in any new text; no "earlier version said" phrases in normative text (see phase 5).

## Order of application

| Phase | What | Items |
|---|---|---|
| 0 | Mechanical, independent | AN-01 to AN-07, AN-11, AN-13, AN-17, AN-18, AN-20 |
| 1 | Slices as gates (mechanical, tag new units as they are created in later phases) | AN-08, AN-09, AN-10, section 3 |
| 2 | Backstop, narrowing, outbox, risks | AN-14, AN-15, AN-16, AN-19 |
| 3 | Security decisions | R2-S1, S2, S3, S4, S5, S6, S7, S11 |
| 4 | Behaviour decisions | R2-X3, O1, O2, O4, O6, O7, O3, O11 |
| 5 | Contract source and serverless profile | R2-X4, R2-X6, N4 (`ci-cd.md`), O5 |
| 6 | Readability pass (last, it touches every doc) | AN-12, R2-O9, F2 history cleanup, R2-O10 |
| 7 | Regenerate and verify | section 5 |

---

## 1. Apply now (mechanical, no decision)

### AN-01 Timestamp unit (N2, C6, C7)
- `features/F28` 8.5 JS `verify` sample (l.785): `Number(h(headers,'draqen-timestamp')) * 1000` becomes `Number(h(headers,'draqen-timestamp'))` (the header is in milliseconds); update the Python and Go sample paragraphs the same way if they convert.
- `features/F19` 4.4 (l.827): `Draqen-Timestamp: <ms epoch>` becomes `<integer, milliseconds since the Unix epoch, UTC>`; RULE-20 optional HMAC mode (l.896) "within 5 minutes" states the same unit.
- `12-api-conventions.md` section 9 header bullet (l.98): add "`Draqen-Timestamp` is integer milliseconds since the epoch".
- F28 U16 conformance vectors (`contract/conformance/webhooks/*.json`): add one vector with a ms timestamp near now and one stale vector, so a seconds-versus-milliseconds mistake fails CI.

### AN-02 Conventions section 9, one rule for timestamps and replay (C6)
In `12-api-conventions.md` l.100 keep only the current rule: header `Draqen-Timestamp` is the send time of each attempt; body `webhook_timestamp` is the projection time and stays unchanged on retries; redeliveries get a new delivery id and a fresh `webhook_timestamp`; `Draqen-Delivery-Attempt` is signed; receivers verify the signature over `<Draqen-Delivery>.<Draqen-Delivery-Attempt>.<Draqen-Timestamp>.<raw body>`, apply the 60 s window to `Draqen-Timestamp` on **every** attempt, dedupe on `Draqen-Delivery`, and never reject on body `webhook_timestamp`. Delete the superseded sentence "apply a 60 s replay window ... only for the first attempt" and the first signature description in the same bullet. Keep the pointer "F19 4.4 and 8.5 are normative". Remove the history word "X4 resolved (Nov 20)" from the rule (phase 6 moves it to the log).

### AN-03 F28 usage log contract matches the table (A11, part)
- `features/F28` 4.x schema `McpUsageEntry` (l.532): delete `targets: {type: array, items: {type: string}, maxItems: 10}`; add `target_count: {type: integer, minimum: 0, maximum: 32767}`.
- SQL (l.909): select `target_count` instead of `targets`.
- Test plan (l.1015 security paragraph): add "no field of `McpUsageEntry` or `mcp_usage_log` can hold an identifier; contract test enumerates the fields".
- Leave `args_hash` as is until R2-S6 is answered.

### AN-04 F28 RULE-28 readable (B4, part)
Rewrite the last sentence of RULE-28 (l.619) to current behaviour, one fact per sentence: "A key with `audience='mcp'` on `/v1/*` answers `403 forbidden` with `code: key_audience_mismatch`. A key with `audience='api'` is accepted on `/mcp` (R-F28-4; under review, R2-S5)." Remove the parenthetical "nothing rejects". R2-S5 replaces the second sentence later.

### AN-05 F04 error-code list (A3, C2, part)
`features/F04` 4.5 table row 1 (l.263): add to the code list `unknown_reference`, `unknown_filter_field`, `url_scheme_not_allowed`; add a second row "Codes by rule" listing `customer_mismatch` (RULE-30), `security_level_mismatch` (subcode of `conflict`), `relation_cycle` and `relation_graph_too_large` (RULE-32), `parent_container_gone` (RULE-28), `duplicate_disabled` (RULE-29), `issue_archived` (F30 note), and state "the list is not an enum (`Problem.code` is an open string)". Do **not** remove the specific mismatch codes yet; R2-S3 decides which survive and for whom.

### AN-06 F04 embedded YAML and pseudocode (C2)
- `Problem.code` (l.1257): replace the `enum` by `type: string` with the same description as F19 l.602 ("open string, clients tolerate unknown values").
- `sub_issues` `maxItems: 50` (l.1405) becomes `maxItems: 20` (RULE-38, 4.2).
- 8.3 pseudocode (l.2029): `if in.expected_version != nil && issue.version != it` becomes the rule of 4.4 and RULE-22 stated as one sentence in 4.4: "`expected_version` is required on PATCH; it may be omitted only when the body consists solely of `add_*` and `remove_*` arrays (commutative)"; mirror it in the schema (`oneOf` or a documented lint exemption) and in 8.3.
- `PageInfo` and `Problem` definitions (l.1245, 1252): replace by `$ref: 'common.yaml#/components/schemas/...'` **in the same change that merges F00-U56**; until then leave and add a comment line "temporary copy of F00-U56".

### AN-07 F04 4.7 and conventions section 6 batch wording (C4, part; follows the answered D-11)
Rewrite F04 4.7 (l.312) so it says one thing: up to 250 ids, processed in **chunks of 50, one transaction per chunk, per-item savepoints inside a chunk, one `sync_id` per chunk** (`NextSyncID` last in each chunk), one shared `change_group_id`; a failed item never rolls back other items; `continue_on_error=false` stops after the **first failed chunk, earlier chunks stay committed** and the response lists the chunks not run; results are slim. Delete "one transaction", "one `sync_id` and one `change_group_id` for the whole batch" and "rolls back everything". In `12-api-conventions.md` l.39 and l.46 replace "per-item savepoints, one `sync_id` for the batch" by "per-chunk transactions of 50, one `sync_id` per chunk (F04 4.7)". Retry semantics after a timeout are **R2-X3**, not here.

### AN-08 F04 slices (E1)
See section 3.1: add the `Slice` column, split U11, U13, U23, U26, rewrite `## 1` "Launch scope" so it names units from the table, split DoD.

### AN-09 F19 slices (E2)
See section 3.2.

### AN-10 F28 slices (E3)
See section 3.3.

### AN-11 F19 contract nits (A10, C5)
- 4.2 `putIncomingEndpoint` (l.311-320): add `x-reveal-once: true` for the first creation (replay answers `409 replay_unavailable`, like the other reveal-once operations); state that update (`200`) never returns the secret.
- 4.1 exception list (l.126): add `GET /v1/oauth/authorize` (unauthenticated until consent; it answers `302`) next to `/v1/oauth/token`.
- 4.2 `'302'` response of `/oauth/authorize` (l.513): quote the description (`description: "redirect to consent, or to redirect_uri with error=... when redirect_uri already validated"`). Run a YAML parse of every embedded fragment afterwards.
- 4.2 `receiveIncomingWebhook` (l.296): remove the `'403'` response (RULE-20 returns one uniform `401`); add `'401'` description "uniform for unknown rule, disabled rule, IP not allowed, wrong secret".
- Test plan l.1163: replace "wrong secret 401, IP not allowed 403" by "unknown rule, disabled rule, IP not allowed and wrong secret return byte-identical 401" (matches the D-15 test line).
- RULE-22: add "the `Draqen-Rule-State: paused` header appears only after authentication".

### AN-12 Glossary (F1) , phase 6
One "Labels used in this document" table in F04, F28 and `12-api-conventions.md`, modelled on F19 l.79-90: `D-nn` (decision of `review/api-docs/DECISIONS-NEEDED.md`, answered in `features/DECISIONS-ANSWERED.md` batch 15), `D-Fnn-n` (decision of the feature), `X1..X10` (conventions open conflicts, section 18), `R-F28-n` (requests to other domains), `RULE-n`, `U..` / `F04-Unn` (a **work unit** of section 10, never a sibling module), `S9`, `I8`, "unit" = work unit; "sibling module" = the other feature's module. Put the file path next to every external reference the first time it appears. Do not restate decisions in the glossary.

### AN-13 Format nits (F3)
- F04 l.1817 (`UpdateContentColumns` row): escape the pipes in `description\|acceptance_criteria\|resolution_notes`.
- F28 l.892 (`list_cycles` row): `current\|previous\|next`.
- F04 l.329: "section 8.5" becomes "section 8.4 (hot SQL)".
- F28 l.836: "8.10" becomes "8.9" (MCP server design).
- Check every table row of the four docs: a row whose `|` count (outside backticks) differs from its table header is a bug. Example: `python3 - <<'EOF'` that walks each Markdown table and compares cell counts, then fix what it finds (reviewers also named F04 l.1869).

### AN-14 F04 database backstop unit (A5; D-09 is answered)
`features/F04` section 10, new row **F04-U36** (api, size M, slice `core`): "Visibility backstop (D-09)". Files: `internal/visibility/{visible_issues,backstop}.go`, `db/migrations/02/<next>_issues_restrictive_policy.sql` (restrictive RLS policy or security-barrier view for the customer predicate and L1b, per ADR-008 addendum), `internal/issues/repo/backstop_test.go`. Depends on F04-U04, data-model 02 migrations. Acceptance: (1) a hand-written `SELECT ... FROM issues` run as `draqen_app` without the composed predicate returns **no restricted row**; (2) with `app.workspace_id` or the actor GUC **unset** the query returns **no row** (fail closed); (3) pool-reuse test: two consecutive requests on one pooled connection (PgBouncer transaction mode, ADR-011) never see each other's context because GUCs are set with `set_config(..., true)` inside the transaction; (4) the jobs of 8.6 that need `app.security_override='on'` are listed by name, and no other code sets it (lint); (5) a query-plan check records the cost of the restrictive policy on the list path (number is **UNVERIFIED** until the S8 re-run). Add to section 15 DoD: "restrictive policy or security-barrier view present and tested (F04-U36)". Add one sentence to ADR-008 addendum: "an unset context returns no rows". Regenerate unit counts (section 5).

### AN-15 F04 narrowing: owners and alarm (A6)
- Section 6 derived-values rule (l.1872): define "owners": the owners of the issue's security level (S1 `security_level_owners`) for security-level narrowing, and workspace and team admins for customer-visibility and hide-label narrowing; cross-link S1.
- 8.6 job list (l.2083): add `issues.narrow_cascade` (on demand, owner 02 job kinds, request in 3.1) which is already referenced but not registered.
- Section 12: metric `issues_narrow_pending` (count and oldest age) and alarm "oldest pending narrowing older than 5 minutes: warn; older than 15 minutes: page" (**proposed thresholds, UNVERIFIED**).

### AN-16 F04 outbox drain and retention pointers (D2)
8.8 (l.2023 "Outbox relay kicks after commit (best effort)"): add "a scheduled drain (every minute) sends rows still pending; a frozen Lambda loses only the kick, never the row". Add a line to section 12 "retention of `issue_events`, `outbox` and `change_log` is owned by data-model 06 (retention tables; not verified in this review)" and, if data-model 06 has no row for `change_log`, file a request R-F04-n. Do not invent retention numbers.

### AN-17 F28 CLI host binding (B7)
- RULE-8 (l.595): `DRAQEN_API_KEY` is sent only to the host of the active profile or of `DRAQEN_BASE_URL` **when that host is in the profile list**; any other host needs `--allow-host <host>` (logged to stderr); `--base-url` to an unlisted host with a stored credential is refused.
- RULE-24 (l.613): "`DRAQEN_API_KEY` env wins" gets the same host condition.
- U20 acceptance (l.985): replace "`import local` runs engine on a test DB ... `import local` exists ..." by "`draqen-ops import local` (file `cmd/draqen-ops/import_local.go`) runs the engine on a test DB; `dq` has no `import local`".

### AN-18 F28 sync guide (C7, R2-O12 part)
`features/F28` 9.4 tree (l.953) and U30 acceptance: rename `guides/sync-with-updated_at.md` to `guides/incremental-sync.md`; content spec: use `GET /v1/sync` and `/v1/sync/bootstrap` (conventions section 10), `order_by=updated_at` is a listing order only.

### AN-19 Risks tables get a mitigation column (E6)
F04 14.2, F19 14.2, F28 14.2: add a `Mitigation / owner` column (the conventions page section 17 already has one). Do not add a cost or capacity section: it is not required by `_CONVENTIONS-v2.md`; any number added must be marked UNVERIFIED until measured.

### AN-20 Conventions tenant-safety block (A13)
`12-api-conventions.md` section 12: add a short "Tenant safety" list that restates decided rules and points to the owner: (1) a credential is bound to one workspace; `X-Draqen-Workspace` that differs answers `403 forbidden` (F19 section 6; status question is R2-O11); (2) not visible equals not found (F04 D-08); (3) filters, sorts and search terms are validated against the viewer's field registry (F04 4.3); (4) share tokens, exports, files and `external_refs` resolution are authorised by their owner docs (pointers: F14 or the owning share-link section, F21 exports, F05 files; **not verified in this review**, check the pointers when writing). Add the credential-kind by endpoint matrix as a placeholder row "defined by R2-S5".

---

## 2. After the security decisions (phase 3)

Apply in this order. Each item lists file and section.

### R2-S1 Rotate is minting
1. `features/F19` 4.2: `createApiKey`, `rotateApiKey`, `createOauthApp`, `rotateOauthSecret`, `createWebhook`, `rotateWebhookSecret`, `putIncomingEndpoint` (first creation), `rotateIncomingSecret`: add `x-mints-secret: true`. Add `x-escalation-check: true` to `rotateApiKey` and `rotateOauthSecret` (the latter conditional on an app whose consent has `actor=app`; document as "escalation check when the app user's role exceeds the rotator's atoms"). Add a parameter-free `403` response referencing `Problem` (`escalation_forbidden`, `key_minting_disabled`).
2. RULE-25 (l.903): rewrite the D-02 clause: "create **and rotate** of keys, apps, consents and webhook or incoming secrets by an `api_key`, `app` or `oauth` credential is refused with `403 key_minting_disabled` unless the policy is true". RULE-28 (l.906): rotate runs the same escalation check against the key's **current effective atoms**; the new key gets `created_by_id` = the rotator, the old key `revoked_by_id` at grace end. RULE-38 (l.918) and section 6 escalation paragraph (l.867): add rotate.
3. F19-28 (l.1147 area) acceptance and the D-02 test line (l.1168): add a test per rotate operation, "a key cannot rotate itself while the policy is off", "an approver-less member with fewer atoms gets `escalation_forbidden` on rotate".
4. `features/F28` 8.1 lint rules (U02): new rule "every operation with `x-reveal-once` has `x-mints-secret`, and every operation with `x-mints-secret` that confers authority has `x-escalation-check`; both have a `403` response" (failing and passing fixture).
5. F28 `dq` CLI generated commands (U18): surface `key_minting_disabled` with the admin hint; MCP tools never expose rotate (they are admin scope, D-F28-9).
6. Conventions section 7: add `key_minting_disabled` (403) to the code table; D-14 drift check (F28-U37) then keeps the list honest.
7. `catalogs`: audit actions `api_key.rotated`, `escalation.refused` already exist as `audit_log` rows; no new catalogue event.

### R2-S2 Restricted data, every event type
1. F19 label table (l.86) I-S1: rewrite as "an event whose body embeds or references an issue carries `ctx.security_level_id` (the strictest level among the referenced issues); it is suppressed unless the hook has `include_restricted` and its enabler still sees the level".
2. RULE-13 (l.887): replace the three-type list by the reference-closure rule; 8.2 pseudocode: `lvl := strictest(ev.ctx.security_level_id, eventproj.RefLevels(ev))`; 8.3: delete "Class B always full" for types that reference issues.
3. `catalogs/events.md` 4.1 table: new column "References an issue (levels)" for `IssueSLA`, `CustomerRequest`, `RuleRun`, `Reaction`, `IssueRelation`, `Worklog`, `Attachment` (git links), `Cycle`/`Project` rollups; owners F15, F14, F18, F05 populate `ctx.security_level_id` (one request each; no new event names, so the event count stays 823).
4. F19-08 acceptance: matrix test "22 types x {no reference, one restricted reference, one visible reference, mixed} x {hook with and without `include_restricted`}"; a type with no passing row is not selectable in `resource_types` (fail closed). F19-22: same matrix in the security suite; section 11 test plan line.
5. S1 S-11: one sentence "applies to every webhook type through the reference-closure rule (F19 RULE-13)".

### R2-S3 Counts, cascades, graph checks, reference errors
1. F04 4.1 (l.201, l.210): state that `child_count`, `child_done_count` and `comment_count` are computed through the viewer predicate in the same query; remove `rollup_*` and `demand.*` from the launch contract and from the 4.10 registry (move to the fast-follow list); no aggregate is sortable or filterable at launch. F04 4.12 YAML: drop the same fields; U17 acceptance and the F07 registry row.
2. RULE-26 (l.1922) and 9.9a: cascade is refused with a generic `409 conflict` (no ids, no counts) when any descendant is invisible to the actor; the "`403` listing the blocking ids" sentence is replaced (the visible blocking ids may still be listed). RULE-7 `parent_not_allowed` lists only visible child ids. RULE-32 graph-limit error becomes a generic `409`. F04-U35 acceptance (l.2210): "cascade blocked ... (generic 409, no ids)".
3. 4.5 and 8.2: insert step `refs := visible.Resolve(actor, in.Refs)` before `validate.Structure`; any id the actor cannot see answers `unknown_reference` (same message, status, size); specific mismatch codes (`label_scope_mismatch` and the others of 4.5) are produced only for refs that resolved. 4.8 `getCreateContext` for an invisible team: `404`, not `403`.
4. F04 section 11 test plan: oracle suite "hidden equals absent": for each endpoint, a hidden and a nonexistent reference give byte-identical status and body and the same size class.
5. S1 and F23: pointer for the hidden-count change under R2-S11.

### R2-S4 MCP ceiling
1. `features/F28` 3.2 and data-model 06 5.5 `mcp_settings`: add `include_restricted boolean not null default false`, `include_internal boolean not null default false`; existing `updated_by_id` records who changed them.
2. RULE-29 (l.620): add a step "visibility ceiling" after the atom checks, enforced in `internal/mcp/facade` for every read tool, the resolver (RULE-31) and `search_documentation`; `moved_to`, candidates and suggestions only for visible targets; invisible target answers `not_found`.
3. U23, U24, U25, U26 acceptance and section 11: golden tests "restricted issue and internal comment never returned with both settings off, even for an admin"; admin page text with the acknowledgement; audit rows when a setting turns on.

### R2-S5 `/mcp` credentials
1. R-F28-4 (l.122): delete "`audience='api'` keys are accepted on `/mcp` too"; RULE-28 final form: `/mcp` accepts `audience='mcp'` keys and OAuth grants with audience `mcp`; refuses `audience='api'` keys, session (Firebase) tokens and `explorer` tokens with `403 key_audience_mismatch`.
2. RULE-24 and 8.8: `dq mcp serve` uses a stored `mcp`-audience credential from the `dqc_mcp` flow and ignores `DRAQEN_API_KEY`; U17 `dq auth login --mcp`.
3. F19 RULE-35 (l.912): remembered consent is keyed on (client, workspace, audience, scope set) and re-asks when the scope set grows.
4. Conventions section 7 and 11: the credential-kind by endpoint matrix (placeholder of AN-20); F28-U23 and F19-22 table-driven test; section 11 security paragraph (l.1015) adds "session token on `/mcp` -> 403".

### R2-S6 Usage log `args_hash`
If option (a): drop `args_hash` from the `mcp_usage_log` table (l.116), `McpUsageEntry`, RULE-36 (l.628, "only `target_count`") and data-model 06 5.6; debugging uses `request_id`. If the owner wants dedupe, replace by `args_hmac` with a per-workspace key in the KMS.

### R2-S7 Delivery rows, enabler, offboarding
1. F19 4.2 `listDeliveries` and `Delivery` schema (l.691-709): add `redacted: boolean`; for rows with `includes_internal` or `includes_restricted` that the reader may not see, `event_id`, `event_type`, `resource_type`, `error`, `response_status` are `null`. Update `getDelivery` summary, the section 6 matrix row and the D-03 test line.
2. RULE-12 (l.886): internal opt-in is re-checked at fan-out, at every send and at redeliver against `include_internal_enabled_by_id` still holding `webhook.internal.enable` and policy `allow_internal_optin`; add `webhooks.internal_enabler_lost_access boolean not null default false` (data-model 06 4.3; mirrors the restricted flag; never auto-disables).
3. RULE-31 (l.909) and the consumed events line (l.838): on `member.removed` and `member.suspended`, for webhooks whose `created_by_id`, `include_internal_enabled_by_id` or `include_restricted_enabled_by_id` is that member: clear both opt-ins; if an opt-in was set, set `is_enabled=false`, `disabled_reason='owner_removed'`, notify admins (`system_notice`). Unit F19-07 (consumer) and F01/F02 note for the event.
4. F19-29 acceptance: redacted stub rows test; enabler loss test; removal test.

### R2-S11 S1 hidden counts
`features/S1` l.21 and its test list: remove the "restricted (not visible to you)" figure and the setting `security.show_hidden_counts` from launch (or default false, admin-only); F23 widgets and CSV export specs; data-model 03 setting registry row; F04 D-08 text unchanged.

---

## 3. Slices as executable gates (R2-X5, AN-08 to AN-10)

Add a `Slice` column to each unit table. Add the CI rule to the work-units tool: **a unit may depend only on units of the same or an earlier slice**; any exception is listed in a one-line allow-list with a reason. Add per-slice DoD lists and keep the old DoD as the union.

### 3.1 F04 (`core`, `ff`)

| Unit | Slice | Change |
|---|---|---|
| U01..U10, U12, U14 | core | none |
| U11 | split | **U11a** core: archive, delete, restore, purge, jobs, children detach/cascade; **U11b** ff: undo entries, `POST /v1/undo`, `expire_undo` job |
| U13 | split | **U13a** core: duplicate-of; **U13b** ff: merge and merge undo (matches "merge half" in section 1) |
| U15, U16 | ff | none |
| U17 | core | none |
| U18 | core | add to the core list (BulkWriter is used by the F21 importer; security hand-off is used by create) |
| U19 | core | depends only on core operations: operation list tagged `x-slice` in the YAML; the ff operations get their own contract test unit run in the ff slice (rename the second pass **U19b**, ff) |
| U20, U21, U22 | core | none |
| U23 | split | **U23a** core: TitleField, DescriptionField; **U23b** ff: DuplicateHints, AttachmentsDrop, similar query |
| U24 | ff | none |
| U25 | core | none |
| U26 | split | **U26a** core: inline quick add (matches section 1 "modal host and inline add"); **U26b** ff: sub-issue add host |
| U27, U28, U29 | ff | U29 (i18n, a11y polish) runs per slice: add a core checklist |
| U30 | core | e2e scenarios split by slice |
| U31, U32, U33 | core | name them in the core list instead of "prose only" |
| U34, U35 | ff | U35 test of cascade follows R2-S3 |
| U36 (new, AN-14) | core | backstop |

Section 1 "Launch scope" text: list the units from the table, not from memory; DoD: **core DoD** (l.2311-2326 minus drafts, templates UI, similar hints, create-by-URL, undo, delete dialog, sub-issue host, customer ticket page; plus F04-U36) and **fast-follow DoD** (the removed lines).

### 3.2 F19 (`a`, `b`, `c`)

| Unit | Slice | Change |
|---|---|---|
| F19-01 | a | contract fragment holds all three slices; operations tagged `x-slice: a|b|c`; the mock serves them all |
| F19-02, F19-03 | c | none |
| F19-04..F19-11 | a | F19-10 is samples (a) |
| F19-12, F19-13, F19-14, F19-18 | b | none |
| F19-15 | a | none |
| F19-16, F19-17 | a | none |
| F19-19 | split | **F19-19a** a: explorer gate UI; **F19-19b** c: usage panel |
| F19-20 | a | seeds for b and c added in their slices |
| F19-21 | split | per-slice contract tests: **F19-21a** (a, c operations), **F19-21b** (b operations, depends on F19-12..14) |
| F19-22 | split | **F19-22a** a and c security tests; **F19-22b** b tests (consent, PKCE, refresh, `client_credentials`) |
| F19-23 | split | e2e: a (webhook, key), c (usage panel), b (OAuth PKCE flow) |
| F19-24 | split | docs: webhooks and keys (a), rate limits (c), OAuth (b) |
| F19-25 | split | **F19-25a** a: key half of the IP switch; **F19-25b** b: OAuth half (depends on F19-13) |
| F19-26 | split | key and webhook ban handling (a); `oauth/ban_deny.go` (b) |
| F19-27 | a | none |
| F19-28 | split | **F19-28a** a: keys, webhooks, policy; **F19-28b** b: `internal/oauth/escalation.go`; R2-S1 extends both |
| F19-29 | a | none |
| F19-30 | b | none |

DoD (l.1240-1252) splits into **F19a** (webhooks, incoming, keys, escalation and minting, explorer gate, OpenAPI), **F19c** (limiter, usage panel, shadow mode flag works), **F19b** (OAuth, refresh reuse, `client_credentials`). Section 13 rollout (l.1191) already names the three slices; add the unit lists.

### 3.3 F28 (`a`, `b`, `c`)

| Unit | Slice | Change |
|---|---|---|
| U01..U05 | a | tooling and mock |
| U06, U07, U08 | a | JS SDK |
| U09 | a | platform endpoints incl. explorer token |
| U10..U15 | b | Python and Go SDKs |
| U16 | a | conformance suite with JS cases; Python and Go cases added in b |
| U17, U18, U19, U20, U21, U22 | b | CLI and `draqen-ops` |
| U23, U24, U25 | b | MCP core, resolver, read tools |
| U26 | split | **U26a** b: settings, usage log, rate limit, migrations `0300/0301` (needed by MCP read); **U26b** c: write tools and per-tool opt-in |
| U27, U28 | c | OAuth metadata and DCR flag; stdio proxy |
| U29, U30 | a | explorer UI, docs site |
| U31 | split | **U31a** a: release JS SDK and docs (no dependency on U19); **U31b** b: release Python, Go mirror, CLI archives |
| U32 | split | contract and e2e per slice (devplatform and explorer a; SDK, CLI, MCP b, c) |
| U33 | split | JS part a; Python and Go parts b |
| U34 | b | MCP and CLI banned handling |
| U35 | a | public docs vs login-only explorer; the DCR default test moves to U27 (c) |
| U36..U40 | a | contract tooling |

DoD (l.1074-1085) splits per slice. Rollout step 8 "publish at launch together with API v1.0.0" becomes "publish per slice; **API v1.0.0 ships F28a and the MCP read tools of F28b**" (the owner confirms under R2-X5; if (b) or (c) is chosen, adjust).

---

## 4. Behaviour decisions (phase 4)

### R2-X3 Idempotency, replay, batch, wrapper
1. Conventions section 6 (l.48): replay stores `{status, resource id, last_sync_id, change_group_id, etag}` and re-reads under the caller's predicate; define the canonical hash (method, route template, path parameters, JCS of the body; header excluded) or the raw-bytes alternative; keep reveal-once and the 64 KB cap text. F00 `platform/idempotency` (U17) and data-model 06 9.4 (`idempotency_keys`: store `resource_ref` and `status`, `response_body` only for non-issue resources).
2. F04 RULE-23, 4.2, 4.7, 8.2, U07, U14: per-chunk atomicity with chunk results recorded in the claim row; `continue_on_error=false` semantics of AN-07; aggregate cap 250 ids.
3. Wrapper: add `x-write-envelope: issue-family|bare` to every write operation in the F04, F05, F17, F19 fragments; F28 8.3 generators and MCP read it (U06, U10, U13, U23); conventions sections 6 and 18 (X1) rewritten as "documented split". Section 4: delete `last`/`before` (X9) and mark `success` redundant.

### R2-O1 content_version
data-model 02 `issues.content_version integer not null default 0` (trigger-owned, bumped by `issuecontent.Put`); `version` no longer bumps on content-only saves; F04 RULE-22 and RULE-40 (l.1942), 4.4, U09; F05 `PUT /content` response carries both versions.

### R2-O2 Numbers may have gaps
F04 RULE-1 (l.1883): "Numbers are unique and increasing; a rolled-back create may leave a gap." 8.2: move `keys.Allocate` to just before the insert, after validation and the gate dry-run; U04 and U07 acceptance: delete "no gap on rollback", keep "50 concurrent creates give 50 distinct numbers"; 4.7 chunk text.

### R2-O3 Instance flags
F19 section 13 (l.1187): `f19.explorer` and `f19.incoming_webhooks` default **off**, switched on by the release configuration per slice; F28 section 13 (l.1028): `mcp.enabled` and `explorer.enabled` default off; update the kill-switch wording and the F19-15 and F28-U29 tests.

### R2-O4 OAuth grace
F19 RULE-36 (l.916): delete the 10 s grace; a replay of a rotated refresh token revokes the grant (reuse detection). 8.7, F19-30 acceptance, D-04 test line. F28 oauth helper: note "persist the new refresh token before returning" is the mitigation.

### R2-O6 Policy flags
`workspace_settings.security_policy` (data-model 01): new key `allow_webhook_create_via_api` default false; `allow_key_minting_via_api` no longer covers webhooks; F19 RULE-25 and section 6, F19-28a, UI copy `webhooks.*`.

### R2-O7 Claim path, payload storage, dispatch
F19 8.5 claim SQL: `RETURNING d.id, d.created_at, d.workspace_id` only; a typed `ClaimDue()` named exception in 8.6; payload and secret loaded inside `WorkspaceTx`; AAD = `workspace_id || delivery_id` (F19-29, RULE-19); data-model 06 4.3: shared payload table keyed by (event, audience, restricted flag) referenced by deliveries (name proposed `webhook_event_payloads`); 8.2 D-18 text "no second dispatch path" becomes true: sweep every 5 minutes as reconciliation only; per-hook circuit breaker and fairness (S10) in F19-09; erasure RULE-13 shreds the shared object.

### R2-O11 Workspace header status
Conventions section 1 and F19 section 6: unknown slug and mismatched workspace answer the same `403 forbidden`; F28 RULE-8.

---

## 5. Contract source and serverless profile (phase 5)

### R2-X4
1. Conventions top note: add "until a fragment passes the paste check (F28-U39) and the drift check (F28-U37), section 4 of the owning feature doc is normative for that fragment; the switch date is recorded in `contract/PASTE-LOG.md`".
2. Run the order: F00-U56 (shared components), F04-U01, F19-01, F28-U01, F28-U39; then delete the embedded YAML from F04 4.12, F19 4.2, F28 4 and replace by "generated from `contract/<module>.yaml`" with a link (E5 a).
3. `ci-cd.md` l.11 and l.14 (N4): "the UI pins the contract version tag and downloads the merged `openapi.yaml` published by CI as a release artefact; `openapi.yaml` is not committed (D-14)".
4. `draqen-api/contract/README.md` (F28-U40).

### R2-X6
F19 8.4, RULE-43, RULE-45, RULE-47 and conventions 8, 16, 17: edge limits for unauthenticated traffic, in-container lease for authenticated traffic, persisted exact bucket only for API-key and OAuth, workspace aggregate bucket (new row in `rate_limit_buckets` subject kinds, data-model 06 13.8), F19c launch dimensions (`requests`, `endpoint`; `complexity` shadow), declared-only costs for sync, SSE, query and count. F28 8.9 usage sink: per-workspace MCP cap (proposed default, UNVERIFIED) and reserved concurrency for `/mcp`; RULE-39 and 8.4: the embedded public spec has no per-plan annotation (entitlement information comes from `GET /v1/version` or the capability endpoint, to be named by F28). S8 scope: restrictive RLS cost, `workspace_sync` at 200 tx/s, per-`Admit` upsert, claim latency, 250-item batch.

### R2-O5
F28 9.1, RULE-40, U29: explorer in an opaque-origin sandboxed iframe, token by `postMessage`, remove the API-key input, `explorer` added to `Principal.Kind` (l.27), explorer tokens denied on every `x-mints-secret` operation and on `createExplorerToken`, mint limit (proposed 10 per session per hour), purge of expired explorer rows in the session job; F26 route for the iframe; MCP writes: separate opt-in for customer-visible `save_comment` and `save_customer`, strip remote images, derived idempotency key for `save_*` (proposal), presets (`read_only` default, `triage`, `support`, `full`) in the settings page (9.2) and `mcp_settings`.

---

## 6. Readability pass (phase 6, last)

- AN-12 glossary; R2-O9: cut the conventions page to cross-cutting rules (move gate payload to F06, signing and retries to F19, `NextSyncID` internals to F17) and move sections 18 to 21 into the decision log.
- F2: delete, from normative text only, every "earlier version said", "withdrawn", "resolved", "batch 15", "owner Nov 20", "(D-batch 15, B4)" phrase (conventions l.86, 96, 100, 150; F04 RULE-23, 4.4 l.258, 8.2 l.2023, 8.5 l.2080; F19 RULE-36, 8.5; F28 l.17, 99, 619, 654). The decision stays in `features/DECISIONS-ANSWERED.md`.
- Split the oversized bullets and cells (F04 l.222, 2175; F19 RULE-1; F28 RULE-19; conventions l.48, 88, 89, 100, 107) into sub-bullets.
- R2-O10: one "not in v1" table in each of the three docs.

## 7. Regenerate and verify (phase 7)

1. `python3 docs/db/check_actor_names.py` prints `old-name hits: 0`.
2. Regenerate the work-unit counts with the work-units tool (`tools/work-units`, as in `db/ACTOR-COLUMN-RENAME.md`): new units are F04-U36, U11a/b, U13a/b, U19b, U23a/b, U26a/b, F19-19a/b, 21a/b, 22a/b, 25a/b, 28a/b, F28-U26a/b, U31a/b, (F00-U57 oracle suite if R2-X1 is accepted) and possibly F28-U41. Expect the unit count (1,134 at batch 16), the session-days (1,378.0) and the critical path (22.0 days, 16 units) to change; record the new figures, do not edit them by hand. 0 file-ownership conflicts is the gate.
3. Re-run the merge for `catalogs` and `db/build.sh` if data-model 06 or 01 changed (`mcp_settings` +2 columns, `webhooks.internal_enabler_lost_access`, `issues.content_version`, `workspace_settings.security_policy` key, shared payload table): the table, column and index counts in `DECISIONS-ANSWERED.md` change.
4. YAML-parse every embedded fragment in F04 4.12, F19 4.2 and F28 4; run the table column-count check (AN-13) on the four docs.
5. Add **Batch 17 (round 2)** to `features/DECISIONS-ANSWERED.md` with the owner's answers and the "applied in" column; update `review/api-docs-round2/RESOLUTION.md` with a "Status after batch 17" block, as round 1 did for batch 15.
6. Re-check the contract folder: 35 fragments, still placeholders until R2-X4 runs; do not claim they are filled.
