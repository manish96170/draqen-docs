# API conventions (REST, Linear-style rules)

Linear facts below come from Linear's developer docs (pagination, filtering, rate limiting, webhooks), read Nov 2026, and are UNVERIFIED against today's documentation. **Draqen** marks our additions. See ADR-010 (decision) and section 16 (alternatives). This page holds the **cross-cutting rules** only; every other rule lives in the owning feature doc and is linked here.

**Source of truth.** `draqen-api/contract/openapi.yaml` does not exist in the repo: it is **generated** by the contract merge tool (F28 8.2) from the per-module fragments `draqen-api/contract/*.yaml`.
- **Until a fragment passes the paste check (F28-U39) and the drift check (F28-U37), section 4 of the owning feature doc is normative for that fragment.** The switch date of each fragment is recorded in `contract/PASTE-LOG.md`; after it, the fragment is the only contract and the embedded YAML is deleted from the feature doc.
- Precedence when sources disagree: (1) the owning feature doc or, after the switch, its fragment; (2) `contract/*.yaml`; (3) this page. This page is non-normative for request and response shapes, error codes, limits and field lists.
- Owners: F04 issues, F05 issue detail, F06 workflow and gates, F07 filters, F17 sync and realtime, F19 webhooks, keys, OAuth, rate limits and OpenAPI, F00 platform kit (errors, idempotency middleware), F28 SDKs, CLI, MCP and contract tooling.
- `openapi.yaml` is generated in CI and **not committed** (D-14); CI lints the merged file; shared components (`Problem` with an open string `code`, `PageInfo`, parameters, responses) are F00-U56; the error-code drift check is F28-U37.

**Labels used on this page.** `D-nn` = decision of the API docs review round 1 (`features/DECISIONS-ANSWERED.md` batch 15); `R2-xx` = round 2 (batch 18); `X1..X10` = conflicts logged in the decision log (section 18); `F<nn>` = feature doc `features/F<nn>-*.md`; "unit" = a work unit of a feature doc.

## 1. Base, versioning, auth
- Base `/v1`. Additive changes only; deprecations flagged in OpenAPI (`deprecated: true`, `x-draqen-deprecated {since, sunset, replacement}`) plus `Deprecation`/`Sunset`/`Link` headers for at least 180 days and 2 minor releases (F28 RULE-42); every response carries `X-Draqen-Api-Version`; clients identify with `X-Draqen-Client` (F28).
- `Authorization: Bearer <firebase-id-token | dq_ api key | oauth token>`. API keys are shown once, scopes `read`/`write`/`admin`, optional team restriction (as Linear). Which credential kind works on which endpoint: section 7.1.
- **A credential belongs to one workspace.** The workspace comes from the credential, or from `X-Draqen-Workspace: <slug|id>`. A header that names another workspace and a header that names an unknown slug answer the **same** `403 forbidden`, so the status never reveals whether the other workspace exists (R2-O11).
- Applications with **actor authorization** (app acts as an app user or on behalf of a user), as Linear (F19).
- Timestamps in headers are integer milliseconds since the Unix epoch, UTC (for example `Draqen-Timestamp`).
- **Operation permissions in the contract.** `x-permissions` lists all atoms of an operation; with two or more atoms `x-permissions-mode: any|all` (default `all`); `[none]` for public operations; `[authenticated]` for any signed-in user (decisions A3 and A4 of Dec 10 2026, `DECISIONS-ANSWERED.md` B57-A3 and B57-A4; `docs/build/PARALLEL-LANES.md` section 10).

## 2. IDs
- `id` UUIDv7 string; issues also have `identifier` (`DQ-123`), `number`, `url`. Issue numbers are unique and increasing within a team and may have gaps (a rolled-back create can skip a number).
- Any path or param taking an issue accepts UUID or identifier (`GET /v1/issues/DQ-123`). Moved issues keep resolving old keys (`external_refs`).

## 3. Naming and shapes
- snake_case JSON, plural resource nouns, ISO-8601 UTC timestamps, dates as `YYYY-MM-DD`.
- Every object has `id` and `created_at`; **`updated_at` and `archived_at` appear on every editable or archivable resource**. Credential-like resources (API keys, OAuth grants and tokens, deliveries) carry their lifecycle timestamps instead (`revoked_at`, `expires_at`, `delivered_at`). Archived hidden unless `include_archived=true`.
- Rich text fields return `{ json, text }`; `?format=markdown` adds `markdown` (ADR-007).
- Priority numbers as Linear: 0 none, 1 urgent, 2 high, 3 medium, 4 low.

## 4. Pagination (Linear's model in REST form)
- Query: `first` (default **50**, max **100**, **Draqen**; the cap is a per-endpoint limit, a setting whose default is 100, and each endpoint documents its own) with `after`. **Forward only at launch**: `last` and `before` are not offered; a list that needs backward paging adds it in its own fragment.
- Response: `{ "nodes": [...], "page_info": { "has_next_page", "end_cursor" } }` (`has_previous_page` and `start_cursor` are present only where a list supports backward paging).
- Default order `created_at`; `order_by=updated_at` is a listing order, **not** a sync cursor (section 10); **Draqen** adds `priority`, `due_date`, `manual`, `sla_due`, each with an implicit `id` tie-break. Cursors are opaque keyset tokens, never OFFSET. `total_count` only with `?count=true`. Aggregate fields are not sortable at launch.

## 5. Filtering (Linear's comparators)
- `GET /v1/issues?filter=<url-encoded JSON>`; same body accepted by `POST /v1/issues/query` for long filters.
- All keys in one object are **AND**ed; `or: [ {...}, {...} ]` for OR; `and: [...]` allowed.
- Comparators: all types `eq neq in nin null`; numbers/dates `lt lte gt gte`; strings `eqIgnoreCase neqIgnoreCase startsWith notStartsWith endsWith notEndsWith contains notContains containsIgnoreCase notContainsIgnoreCase`.
- Relations: nested filters (`{"assignee":{"email":{"eq":"a@b.c"}}}`); to-many means "any match"; `every` means all (Linear). **Draqen:** also `none`.
- Relative dates: ISO-8601 durations (`"P2W"`, `"-P2W"`) on every date field.
- Example: `{"priority":{"lte":2,"neq":0},"state":{"type":{"eq":"started"}}}`.
- **Null-safe negatives (F07 section 4.2):** `neq` = `IS DISTINCT FROM` (rows with NULL match), `nin` = `IS NULL OR NOT IN` (empty array matches everything), `in` with `[]` matches nothing, `notStartsWith/notEndsWith/notContains*/neqIgnoreCase` are null-safe too. `eq` with `null` is invalid (use `null: true`). Server SQL, the Go evaluator and the JS local engine implement identical semantics (conformance suite `contract/conformance/query/`, F28-U38).
- **Draqen:** `custom_fields.<key>` filterable; the same JSON is the saved-view filter and the AST of the text query language (F12). Customer visibility predicates (ADR-008) are appended server-side and cannot be removed. Filter keys and sorts are validated against the **viewer's** field registry (section 12).

## 6. Writes
Owner for issue writes: F04 (4.2 create, 4.4 update, 4.7 batch). Writes return one of two documented shapes, and every write operation states which with the contract extension **`x-write-envelope: issue-family|bare`** (SDK and MCP generators read it):
- `issue-family` (F04, F05, F17, F26): `{success, issue, last_sync_id}`; `success` is redundant with the HTTP status and kept for compatibility.
- `bare` (F19 and other resources): the bare object and no `last_sync_id`.

| Op | Shape |
|---|---|
| Create | `POST /v1/issues` -> `201 { success, issue, last_sync_id }` |
| Update | `PATCH /v1/issues/{id}` partial; omitted = unchanged, `null` = clear -> `200 { success, issue, last_sync_id }` |
| Archive / delete / restore | `POST /v1/issues/{id}/archive`, `DELETE`, `POST .../restore` |
| Batch | `POST /v1/issues/batch-update` (max 250 ids) -> per-item results |

- **Batch (F04 4.7).** Up to 250 ids, processed in **chunks of 50**: one transaction per chunk, per-item savepoints inside a chunk, one `sync_id` per chunk. A failed item never rolls back other items; `continue_on_error=false` stops after the first failed chunk and earlier chunks stay committed. Always `200` with slim per-item results.
- **Concurrency (Draqen).** Scalar fields: send `expected_version`; mismatch -> `409 conflict` with the current object. Rich-text fields (`description`, `acceptance_criteria`, `resolution_notes`): each has its own `etag` and `expected_etag`; mismatch -> `409 conflict` with `extensions.current {json, text, etag, editor}`. `issues.version` bumps on scalar changes only; `issues.content_version` bumps on rich-text saves, so an autosave never invalidates a scalar edit (R2-O1). Whole-resource `ETag`/`If-None-Match` (`304`) is used on GET of config-like resources.
- **Idempotency (owner: F00 `platform/idempotency`).**
  - `Idempotency-Key` (1..255 chars) is honoured 24 h on **POST and PATCH**; GET and DELETE ignore it. **Scope = workspace + credential id + method + route template** (the credential is `apikey:<id>`, `oauth:<grant>` or `session:<id>`); external scopes `inwh:`, `intg:`, `import:`, `ext:` are separate (credential `system`). The same key from two credentials never collides.
  - **One idempotency key per logical mutation.** A network retry of the same request resends the **same** key; a changed body (for example a gate-failed retry that adds fields) is a new mutation and gets a **new** key.
  - **Request hash:** sha256 over method, route template, path parameters and the RFC 8785 JCS form of the JSON body; headers are excluded; an absent field and `null` differ. JCS applicability to rich-text `json` fields is UNVERIFIED; the fallback is the raw body bytes after the size cap (documented cost: whitespace changes defeat the replay).
  - Same key with a different hash -> `409 idempotency_key_reuse`; original still running -> `409 request_in_progress` (`Retry-After: 1`); a 5xx or panic releases the claim.
  - **Replay stores ids only** for issue-family resources: `{status, resource id, last_sync_id, change_group_id, etag}`. The server **re-reads the resource under the caller's current predicate**: a resource deleted or narrowed since answers `404`, never the old body. Non-issue resources may store a body up to 64 KB; a larger one answers `409 replay_unavailable`.
  - **Reveal-once responses** (`x-reveal-once: true`: webhook secret, API key, client secret, rotations) are never stored: the key still prevents a second creation and a replay answers `409 replay_unavailable`.
  - **Batch:** the claim covers the whole request and records the slim result of each committed chunk, so a retry replays committed chunks and runs only the rest.
- **Gates.** A gate is a configurable precondition on a workflow transition. F06 section 4.3 is normative for the payload and the evaluator (the `gates[]` shape wins over the F00 `GateInfo` form as an additive `GateFailure`; owner-approved Dec 5 2026, batch 44, B44-14). The failure is `422 gate_failed` with `extensions.gate`, `extensions.gates[]`, `extensions.transition` and `extensions.prompt {fields, comment, can_override}`; the client retries the same PATCH with the status and the missing fields in **one atomic request** and, because the body changed, a new idempotency key. Gates of equal `position` are ordered by the lowest gate id (X8, owner-approved Dec 5 2026, B44-4; F06 RULE-16 already orders by `position` then id). Imports skip gates only through an audited, time-limited grant (F21 section 17).

## 7. Errors
`application/problem+json`: `{ "type", "code", "message", "status", "request_id", "fields": [{path, message, code}], "extensions": {} }`. Header `X-Request-Id` on every response.
Owner of the default status table: F00 (section 2, errors); feature-specific codes live in each feature's fragment. The list below is the cross-cutting subset, not a closed enum: the contract `Problem.code` is an **open string** and clients tolerate unknown codes; the list is checked against `common.yaml` by the drift check (F28-U37).

| Code | Status | Retry? |
|---|---|---|
| `unauthenticated` | 401 | no |
| `forbidden` | 403 | no |
| `not_found` | 404 | no |
| `validation_failed` | 400 (shape) or 422 (semantic) | no |
| `conflict` | 409 (version or etag mismatch, body carries current object) | after re-read |
| `setting_disabled` (a feature setting is off for the workspace; in `common.yaml` and `apperr`, F00-U56 M03; owner-approved row) | 403 | no |
| `request_in_progress`, `idempotency_key_reuse`, `replay_unavailable`, `setting_locked` | 409 | in_progress: yes after `Retry-After`; others no |
| generic `conflict` without body (client token collision, graph or cascade refusal, F04 D-07, R2-S3) | 409, no `extensions`, no `fields`, no object | after re-minting the client token once; otherwise no |
| `escalation_forbidden` (reused from F02 RULE-14) | 403 | no |
| `key_minting_disabled` (create or rotate of keys, apps, secrets or webhooks through the API while the workspace policy is off; F19 RULE-25) | 403 | no |
| `key_audience_mismatch` (F28 RULE-28) | 403 | no |
| `registration_disabled` (DCR off, F28 D-16) | 404 | no |
| `gate_failed` | 422 | after fixing `missing` fields (section 6) |
| `ratelimited` | 429 + `Retry-After` | yes after `Retry-After` |
| `cost_exceeded` | 429 | **no**: the request itself is over the per-request cost cap; shrink `first` or `include` (section 8) |
| `entitlement_required` | **implementation default 403** with code `entitlement_required` and `extensions.feature`; 402 only through instance config `api.entitlement_status` (F19 billing prompt, applied by `apperr.Policy.Render`); the code never changes. **X5 owner-approved Dec 5 2026** (`features/DECISIONS-ANSWERED.md` B44-4): 403 by default and 402 configurable per instance; where F19 or F25 text says 402 it describes the configured value | no |
| `sync_expired` | 410 | re-bootstrap |
| `service_unavailable` / `internal` | 503 / 500 | yes with backoff |
| `account_banned` | 403 (section 15) | never |

An id the viewer cannot see answers `unknown_reference` (a `validation_failed` code) or `404`, byte-identical to an id that does not exist (section 12). The OAuth token endpoint uses RFC 6749 error objects (F19 4.1), not problem+json.

### 7.1 Credential kind by endpoint (R2-S5)
Table-driven tests in F28-U23 and F19-22 assert every cell.

As built by F00-U09 (batch 3, `guardMW` and the matrix test): every cell above is enforced in the router before the handler, an unknown or foreign workspace reference answers like a missing one (`403`), and a cell marked no without a code of its own answers `403 key_audience_mismatch`. `app_user` and `share_link` credentials are allowed on `/v1/*` only (the table does not list them: owner to confirm). A workspace that is not `active` answers `403 workspace_inactive` (`suspended` only may use the allow-listed routes). Callers must supply `Audience`, `ActorID` and `SessionID` in the `AuthResult` (F01, F19, F28).

| Credential | `/v1/*` | `/mcp` | `/v1/oauth/*` | `/v1/webhooks/in/*` | `/explorer` |
|---|---|---|---|---|---|
| Session (Firebase token) | yes | `403 key_audience_mismatch` | consent decisions yes | no (`401`) | yes (login) |
| `dq_` personal or workspace key, `audience='api'` | yes (scope, team, owner ceiling) | `403 key_audience_mismatch` | revoke and admin operations by scope | no (`401`) | no (login only) |
| `dq_` key, `audience='mcp'` | `403 key_audience_mismatch` | yes | no | no | no |
| OAuth grant, audience `api` | yes (scope, owner ceiling) | `403 key_audience_mismatch` | revoke | no | no |
| OAuth grant, audience `mcp` | `403 key_audience_mismatch` | yes | revoke | no | no |
| `explorer` token | yes, but refused on every `x-mints-secret` operation and on `createExplorerToken` | `403 key_audience_mismatch` | no | no | yes (sandboxed iframe) |
| Incoming-webhook endpoint secret | no | no | no | only its own `rule_id` (uniform `401` otherwise) | no |

## 8. Rate limits (Linear-inspired)
Owner: F19 (RULE-43..47, section 8.4, `api.rate_limits` instance config). **Numbers are UNVERIFIED Draqen defaults taken from memory of Linear's docs, not a compatibility promise**; every capacity number is measure-first (spike S8 re-run). Header names follow Linear.
- Leaky bucket per **user** (all of a user's keys share it; OAuth per app + acting user; unauthenticated per IP from the trusted `X-Forwarded-For` hop). A **workspace aggregate bucket** caps all credentials of one workspace together, so many users or app users do not multiply the quota (R2-X6).
- Defaults (F19 RULE-43): API key 2,500 requests/h and 3,000,000 cost/h; OAuth 5,000 requests/h and 2,000,000 cost/h; unauthenticated 600 requests/h and 100,000 cost/h per IP; first-party UI bucket 20,000 requests/h; **max cost of one request 10,000**. Plan multiplier `api.rate_multiplier`: Free 1, Pro 1, Plus 2, Enterprise 5, Internal 10; `rate_limit_overrides` win.
- **Launch dimensions (F19c):** `requests` and `endpoint` are enforced; `complexity` runs in shadow mode first. **Tiers:** edge limits for unauthenticated and pre-auth traffic, an in-container lease for authenticated traffic, the exact persisted bucket only for API-key and OAuth traffic (F19 8.4).
- Headers on every response: `X-RateLimit-Requests-Limit|Remaining|Reset`, `X-RateLimit-Complexity-Limit|Remaining|Reset`, `X-Complexity`; endpoint-limited routes add `X-RateLimit-Endpoint-Requests-Limit|Remaining|Reset` and `X-RateLimit-Endpoint-Name`. Reset = UTC epoch ms.
- **Cost accounting in code (F00 `reqctx.Cost`).** `Items(n)` adds **n units** and n to the object count in one step (one unit per object); `Add(units)` is for the extra scalar and include cost only; `Total()` is the actual cost passed to `Limiter.Settle` and `X-Complexity`.
- **Cost (F19 RULE-45).** Declared cost = 1 per object returned + 0.1 per scalar + include multiplier (default bound 50 children per relation, **applied per parent object**), computed from `first` and `include` **before** the query. A request whose computed cost exceeds 10,000 is rejected before execution with `429 cost_exceeded` (not retryable as is; the bucket is not charged). Worked example, 20 scalars per object: `first=50` no include = 150; `first=100` no include = 300; `first=50` with one to-many include = 2,650; `first=100` with two to-many includes = 10,300 -> `cost_exceeded` (largest allowed `first` with two 50-child includes is 97). SDKs auto-size pages from the declared cost. Writes cost 5 + 0.1 per field by default (F19 RULE-45); F21 overrides this to 2 for its endpoints (`x-rate-limit-cost: 2`). X6 owner-approved Dec 5 2026 (B44-4).
- **Declared costs only** for `/v1/sync`, SSE, `POST /v1/issues/query` and `?count=true`: no settle-and-refund for them. Include-bearing list endpoints settle to the actual cost after the response. SSE authenticates with a short-lived ticket or a fetch stream, not a query token.
- Guidance: use webhooks instead of polling, filter instead of fetching everything, `/v1/sync` for incremental reads (section 10).

## 9. Webhooks (Linear's design; owner F19)
F19 sections 4, 7 and 8.5 are normative (payload, headers, signing, retries, replay window, visibility opt-ins); this section only points to them.
- Created per workspace, optional team scope, list of `resource_types` (the 22-type catalogue in F19; a type is deliverable only while its reference-closure test row passes, F19 RULE-13); admin only (`webhook.manage`); creating or rotating through the API needs the policy `allow_webhook_create_via_api`.
- Delivery: HTTPS POST, success = any 2xx within `timeout_ms` (<= 5 s), redirects not followed, 4 attempts (+1 min, +1 h, +6 h), auto-disable after consecutive failures, redeliver within 30 days.
- The signature covers delivery id, attempt and send timestamp; receivers verify it on the raw body, apply a 60 s window to `Draqen-Timestamp` on every attempt, and dedupe on `Draqen-Delivery` (F19 4.4, F28 RULE-19).
- Payloads exclude internal comments and customer-hidden fields by default; per-webhook opt-ins `include_internal` and `include_restricted` (F19 RULE-11..13).

## 10. Realtime and sync
- Issue-family mutations return `last_sync_id` (section 6).
- `GET /v1/events` SSE sends invalidations `{type, id, sync_id}`; `Last-Event-ID` resumes. Pure-serverless mode: `GET /v1/events/poll?since=<sync_id>`.
- Bulk sync endpoints for apps (F17 owns): `GET /v1/sync?since=<sync_id>&types=&limit=` returns a packet of visibility-filtered entities (`410 sync_expired` when older than the `change_log` retention, 30 days); `GET /v1/sync/bootstrap?...` returns a cursor-paged scoped snapshot.
- **`last_sync_id` rule (F17 8.7, data-model 06 9.5):** one monotonic counter per workspace, allocated as the **last statement** of the writing transaction (once per chunk or batch, never per row), so ids become visible in commit order and a reader that stored `to = N` cannot miss a change with id <= N. The counter row is a per-workspace write hot spot; its ceiling is unmeasured on Neon (S8 H14 pending). Internals live in F17.
- `order_by=updated_at` is a listing order, not a sync cursor; incremental sync uses `/v1/sync` (the guide is `incremental-sync.md`, F28).

## 11. Edge endpoints
`POST /v1/files/presign` -> upload -> `POST /v1/files/complete`; `GET /v1/files/{id}`; `POST /v1/webhooks/in/{rule_id}` (Bearer secret, `Webhook-Id` idempotency, returns 202); `POST /v1/integrations/{git|slack|teams}/events`; `POST /v1/email/inbound`; `GET /v1/share/{token}`; `GET /v1/exports/{id}`; `POST /v1/oauth/token`, `GET /v1/oauth/authorize`; `GET /v1/health`, `/v1/version`; `GET /v1/share/{token}/dashboard` (F23 guest dashboards); `/mcp` and `/.well-known/oauth-protected-resource` (F28; `WWW-Authenticate` on 401). Each edge endpoint is authorised by its owner doc (files F05, exports F21, share tokens F14 and F23, integrations F20, email F16).

## 12. Security checklist
Bearer only (no cookies), strict per-workspace CORS, 1 MB body cap (uploads excluded), mutations audited, API keys hashed, scopes enforced, every handler calls `authz.Can` and list queries embed visibility predicates, OpenAPI explorer behind login in prod.

**One visibility rule (R2-X1, ADR-008).** Every derived value, join, filter hop, count, placeholder and replayed body uses the viewer's predicate, or it is not returned. A reference the viewer cannot resolve answers exactly like one that does not exist. Checks may read all rows; responses carry only what the viewer may see. The shared oracle suite (F00-U57) asserts byte-identical status, body and size class for hidden versus nonexistent references.

**Minting (R2-X2).** Create, rotate, URL change on an opted-in webhook, consent with `actor=app` and an app-user role change are **minting**: they pass the F02 escalation check (`escalation_forbidden`) where authority is conferred, and the workspace policy flag (`allow_key_minting_via_api` or `allow_webhook_create_via_api`, both default false) where the caller is not a first-party session. Every operation that returns a secret carries `x-mints-secret: true`; the lint rule of F28-U02 fails the build when one lacks the checks.

**Tenant safety.**
- A credential is bound to one workspace; a workspace mismatch is a uniform `403` (section 1).
- Not visible equals not found (F04 D-08).
- Filters, sorts and search terms are validated against the viewer's field registry (F04 4.3); counts are computed per viewer and aggregates are not filterable at launch.
- Share tokens, exports, files and `external_refs` resolution are authorised by their owner docs (pointers in section 11).
- The database backstop fails closed: an unset workspace or actor context returns no rows (F04-U36, ADR-008).

## 13. SDKs and tools (chosen)
JS SDK, Python SDK and Go SDK generated from the merged `openapi.yaml` (see the source-of-truth note at the top); CLI (imports, scripting); MCP server wrapping the API with human references (`DQ-123`, team key, `me`) like Linear's MCP; API explorer. Release slices: API v1.0.0 ships the contract tooling, JS SDK, explorer, docs and the MCP read tools; Python, Go, CLI and MCP write tools follow as `0.x` previews (F28 section 1).

## 14. Import and sync paths (pointer; owner F21)
Importers and sync connectors use either the public API (rate limits and gates apply) or a private fast path inside the importer engine. The full rules (path choice RULE-5, `bypass_gates`, origin fields, the "Migrated" label, rate-limit governor) are in F21 section 16. Points that affect this page:
- The private path is a **second write path** that does not go through the HTTP handlers; it uses `issues.BulkWriter` (F04 2.2), is still audited, and still needs `authz` at job creation.
- `bypass_gates` is **off by default** and allowed only under an audited, time-limited import grant (`import.bypass_grant.manage`; F21 section 17).

## 15. Banned account error (pointer; owners F25 7.11, F28)
When a workspace, team or project belongs to a banned account, every data endpoint answers `403 account_banned`; auth, `/v1/health`, `/v1/version` and billing and ban-status endpoints are exempt; a read-only grant lifts the ban for reads in its scope. Never retried. The payload, `extensions` flags and SDK, CLI and MCP behaviour are in F25 section 17. The control is the server-side denial; the `instruction` text is advisory and untrusted display text.

## 16. Alternatives considered
| Topic | Chosen | Rejected | Why / cost |
|---|---|---|---|
| API style | REST + OpenAPI (ADR-010) | GraphQL as Linear | simpler SDKs, caching, edge limits; costs: no client-chosen fields (use `include`/`fields`), cost model must be declared up front |
| Pagination | opaque keyset cursors, forward only | offset/limit, backward cursors | stable under writes, index friendly; cost: no random page jump, `total_count` opt-in |
| Filters | JSON in query or `POST /query` | per-field query params, a text DSL only | same AST for saved views and the query language; cost: URL length, abuse surface (depth and size limits not yet defined) |
| Rate limiting | leaky bucket per user with cost, workspace aggregate, tiers | token bucket, per-workspace quotas only | Linear-compatible headers; cost: the persisted bucket is unmeasured on Neon |
| Realtime | SSE invalidation plus poll plus `/v1/sync` | WebSocket only | works on serverless and behind proxies; cost: three mechanisms to maintain (F17) |
| Sync ids | counter row, commit-ordered | plain sequence | no missed rows; cost: hot row (S8 R2) |
| Concurrency | `expected_version`, per-field etag and `content_version` for rich text | last-write-wins | prevents silent loss; cost: three mechanisms |
| Idempotent replay | ids only, re-read under the caller's predicate | store full bodies | no stored sensitive text, no replay after access loss; cost: one extra read |
| Gate failure | `422` then retry | preview endpoint | one atomic request; cost: a second round trip |
| Bulk import | private path next to the public API | only the public API with an import resource | speed for large imports; cost: second write path (section 14) |

## 17. Risks and limits
| Risk or limit | Mitigation / state |
|---|---|
| Doc and contract drift | source-of-truth rule at the top; drift check F28-U37 and paste check F28-U39 (not built yet); `openapi.yaml` generated in CI |
| Rate-limit numbers unverified, may not suit capacity | F19 config values; workspace aggregate bucket; S8 re-run before enforcement |
| `first=100` with several `include`s can be `cost_exceeded` | rejected before execution; SDKs auto-size `first`; worked example in section 8 |
| `sync_id` counter is a per-workspace write hot spot | S8 R2 numbers; sequence plus horizon as escape hatch (unvalidated, F17) |
| Filter surface: no limits on depth, size, array length, unindexed `contains`; null ordering for `sla_due`/`due_date` | open, owner F07 |
| Bulk import bypasses gates and the HTTP rate limit | F21 RULE-5/14, audit, owner approval requested |
| Limits not set: URL length, CORS preflight origin resolution | open |

## 18. Decision log
The conflicts X1..X10 (write wrapper, timestamps, idempotency scope, signing string, entitlement status, write cost, cost cap, gate tie rule, backward pagination, ADR-010 staleness), the review-findings status of November 20 and the owner decisions applied to this page (batches 11, 15 and 18) are recorded in `features/DECISIONS-ANSWERED.md` ("Conventions page decision log"). X5, X6, X8 and X10 were answered by the owner on Dec 5 2026 (batch 44, B44-4); ADR-010 was refreshed for X10. Nothing in this page depends on reading them.
