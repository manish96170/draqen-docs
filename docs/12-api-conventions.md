# API conventions (REST, Linear-style rules)

Linear facts below come from Linear's developer docs (pagination, filtering, rate limiting, webhooks), read Nov 2026. **Draqen** marks our additions. See ADR-010 (decision) and section 16 (alternatives).

**Source of truth.** `draqen-api/contract/openapi.yaml` does not exist in the repo: it is **generated** by the contract merge tool (F28 8.2, `tools/contract/merge`) from the per-feature fragments `draqen-api/contract/*.yaml` (`_base.yaml`, `common.yaml`, `issues.yaml`, ...), which are in turn derived from the OpenAPI blocks in `features/F*.md` section 4. Precedence when sources disagree: (1) the owning feature doc's fragment, then regenerate; (2) `contract/*.yaml`; (3) this document. **This document is non-normative for request/response shapes, error codes, limits and field lists**; it states cross-cutting conventions and points to the owner. Owners: F04 issues, F06 workflow/gates, F07 filters, F17 sync/realtime, F19 webhooks/keys/OAuth/rate limits/OpenAPI, F00 platform kit (errors, idempotency middleware), F28 SDKs. **D-14 (owner, Nov 20, batch 15):** the fragments are the only contract; `openapi.yaml` is generated in CI and **not committed**; CI lints the **merged** file (F28 U36); embedded YAML in `features/F*.md` section 4 is non-normative after the one-time paste (F28 U39). The error-code drift check (generate the list from `common.yaml`, compare with section 7 below) is unit F28-U37; the shared components (`Problem` with an open string `code`, `PageInfo`, parameters, responses) are F00-U56.

## 1. Base, versioning, auth
- Base `/v1`. Additive changes only; deprecations flagged in OpenAPI (`deprecated: true`, `x-draqen-deprecated {since, sunset, replacement}`) plus `Deprecation`/`Sunset`/`Link` headers for at least 180 days and 2 minor releases (F28 RULE-42); every response carries `X-Draqen-Api-Version`; clients identify with `X-Draqen-Client` (F28).
- `Authorization: Bearer <firebase-id-token | dq_ api key | oauth token>`. API keys shown once, scopes `read`/`write`/`admin`, optional team restriction (as Linear).
- Workspace from the token's active workspace or `X-Draqen-Workspace: <slug|id>`.
- OAuth apps with **actor authorization** (app acts as an app user or on behalf of a user), as Linear.

## 2. IDs
- `id` UUIDv7 string; issues also have `identifier` (`DQ-123`), `number`, `url`.
- Any path/param taking an issue accepts UUID or identifier (`GET /v1/issues/DQ-123`). Moved issues keep resolving old keys (`external_refs`).

## 3. Naming and shapes
- snake_case JSON, plural resource nouns, ISO-8601 UTC timestamps, dates as `YYYY-MM-DD`.
- Every object has `id` and `created_at`; **`updated_at` and `archived_at` appear on every editable or archivable resource** (X2 resolved, batch 15). Credential-like resources (API keys, OAuth grants and tokens, deliveries) carry their lifecycle timestamps instead (`revoked_at`, `expires_at`, `delivered_at`) and no `updated_at` or `archived_at`. Archived hidden unless `include_archived=true`.
- Rich text fields return `{ json, text }`; `?format=markdown` adds `markdown` (ADR-007).
- Priority numbers as Linear: 0 none, 1 urgent, 2 high, 3 medium, 4 low.

## 4. Pagination (Linear's model in REST form)
- Query: `first` (default **50**, max **250**, **Draqen**) with `after`, or `last` with `before`.
- Response: `{ "nodes": [...], "page_info": { "has_next_page", "has_previous_page", "start_cursor", "end_cursor" } }`.
- Default order `created_at`; `order_by=updated_at` (recommended for sync); **Draqen** adds `priority`, `due_date`, `manual`, `sla_due`, each with an implicit `id` tie-break. Cursors are opaque keyset tokens, never OFFSET. `total_count` only with `?count=true`.

## 5. Filtering (Linear's comparators)
- `GET /v1/issues?filter=<url-encoded JSON>`; same body accepted by `POST /v1/issues/query` for long filters.
- All keys in one object are **AND**ed; `or: [ {...}, {...} ]` for OR; `and: [...]` allowed.
- Comparators: all types `eq neq in nin null`; numbers/dates `lt lte gt gte`; strings `eqIgnoreCase neqIgnoreCase startsWith notStartsWith endsWith notEndsWith contains notContains containsIgnoreCase notContainsIgnoreCase`.
- Relations: nested filters (`{"assignee":{"email":{"eq":"a@b.c"}}}`); to-many means "any match"; `every` means all (Linear). **Draqen:** also `none`.
- Relative dates: ISO-8601 durations (`"P2W"`, `"-P2W"`) on every date field.
- Example: `{"priority":{"lte":2,"neq":0},"state":{"type":{"eq":"started"}}}`.
- **Draqen amendment (F07 section 4.2, integration pass):** negative comparators are **null-safe**: `neq` = `IS DISTINCT FROM` (rows with NULL match, so `assignee neq me` includes unassigned), `nin` = `IS NULL OR NOT IN` (empty array matches everything), `in` with `[]` matches nothing, and `notStartsWith/notEndsWith/notContains*/neqIgnoreCase` are null-safe too. `eq` with `null` is invalid (use `null: true`). The to-many default is `some` (= Linear `any`); `every` over an empty set is true. Server SQL, Go evaluator and the JS local engine implement identical semantics (conformance suite `contract/conformance/query/`).
- **Draqen:** `custom_fields.<key>` filterable; same JSON is the saved-view filter and the AST of the text query language (F12). Customer visibility predicates (R8.3, ADR-008) are appended server-side and cannot be removed.

## 6. Writes
Owner for issue writes: F04 (4.2 create, 4.4 update/delete, 4.7 batch). Issue writes return `{success, issue, last_sync_id}`; this wrapper is an **issue-family** convention (F04, F05, F17, F26), **not** universal: F19 resources (webhooks, keys, OAuth apps) return the bare object and no `last_sync_id` (open conflict X1). Batch: always `200` with per-item `results`, per-item savepoints, one `sync_id` for the batch (F04 4.7).

| Op | Shape |
|---|---|
| Create | `POST /v1/issues` -> `201 { success, issue, last_sync_id }` |
| Update | `PATCH /v1/issues/{id}` partial; omitted = unchanged, `null` = clear -> `200 { success, issue, last_sync_id }` |
| Archive / delete / restore | `POST /v1/issues/{id}/archive`, `DELETE`, `POST .../restore` |
| Batch | `POST /v1/issues/batch-update` (max 250) -> per-item results |
- **Concurrency (Draqen):** send `expected_version`; mismatch -> `409 conflict` with current object. **Per-field etags (F05, rich text):** `description`, `acceptance_criteria` and `resolution_notes` also carry `etag` (hex of the first 16 bytes of sha256 of the canonical JSON) in responses and take `expected_etag` (`null` when the field was empty) on `PUT /v1/issues/{ref}/content` and in PATCH (F04 RULE-40); mismatch -> `409 conflict` with `extensions.current {json, text, etag, editor}`. Content saves bump the issue `version` but never require `expected_version`. Whole-resource `ETag`/`If-None-Match` (`304`) is used on GET of config-like resources (create-config, field-config, filters registry).
- **Idempotency (owner: F00 `platform/idempotency`, middleware step 10):** `Idempotency-Key` (1..255 chars) honoured 24 h on **POST and PATCH**; GET/DELETE ignore it. **Scope = workspace + credential id + method + route template** (`http:POST /v1/issues`; the credential is `apikey:<id>`, `oauth:<grant>` or `session:<id>`; D-01, batch 15); external scopes `inwh:`, `intg:`, `import:`, `ext:` are separate (credential `system`). The same key from two credentials never collides and one credential never reads another's response. Replay returns the stored status and body with `Idempotent-Replay: true`. Same key with a different request hash -> `409 idempotency_key_reuse`; original still running -> `409 request_in_progress` (`Retry-After: 1`); stored responses are capped at 64 KB, larger ones answer `409 replay_unavailable`; a 5xx or panic releases the claim. **Reveal-once responses (`x-reveal-once: true` in the contract: webhook secret, API key, client secret, rotations) are never stored**: the key still prevents a second creation and a replay answers `409 replay_unavailable`. One key per attempt (see Gates below). Length 1..255 everywhere. POST and PATCH only (X3 resolved: F19 follows).
- **Gates:** a gate is a configurable precondition on a workflow **transition** (status A to status B) that must pass before the status change is applied. Owner: F06 (section 4.3 of F06 is normative for the payload; F06 registry and evaluator in `internal/gates`).
  - **Who configures:** workspace/team admins in the workflow editor, via `PATCH /v1/workflows/{id}` op `gate.upsert {transition_id, gate_type, config, when_filter?, message_i18n?, position?, is_enabled?}` (permissions `workflow.edit` + `gate.manage`). `config` is validated against `gate_types.params_schema`.
  - **`gate_type` values (F06 seed table `gate_types`):** `required_fields`, `role_in`, `pr_merged` (reads F20 git links), `comment_required`. Additional value in responses only: `field_requirement` (synthetic, `gate_id` = zero UUID, a field-config requirement on the target status; the UI renders it as a field prompt). An unknown type at runtime fails closed (`missing[].reason = unknown_gate_type`).
  - **Ordering:** gates run in ascending `position`; `extensions.gate` is the first failing one, `extensions.gates[]` lists all failing ones (tie rule on equal `position`: not specified in F06, open conflict X8).
  - **Failure response:** `422 gate_failed` with `extensions.gate`, `extensions.gates[]` (element `{gate_id, gate_type, message, missing: [{field, reason, detail?}]}`), `extensions.transition {from_status_id, to_status_id}` and `extensions.prompt {fields, comment, can_override}`. `can_override` is true only for actors holding `gate.override`; override is sent in the same PATCH (`gate_override`, `comment`). The client retries the same PATCH with the status and the missing fields: one atomic request. The SDKs use **one key per attempt**: a retry after a network error with the identical body reuses the key; a retry with added fields (a new attempt) gets a new key.
  - Imports: the private fast path evaluates gates in check mode and skips them only with `bypass_gates`, which is off by default and allowed only under an audited, time-limited import grant (D-F21-15; F21 section 17; section 14).

## 7. Errors
`application/problem+json`: `{ "type", "code", "message", "status", "request_id", "fields": [{path, message, code}], "extensions": {} }`. Header `X-Request-Id` on every response.
Owner of the default status table: F00 (section 2, errors); feature-specific codes live in each feature's fragment (F19: `webhook_url_invalid`, `key_policy_violation`, `key_limit_reached`, `app_not_active`, `delivery_not_redeliverable`, `payload_unavailable`, `redirect_uri_mismatch`, and more). The list below is the cross-cutting subset, not a closed enum: the contract `Problem.code` is an **open string** and clients tolerate unknown codes; the list is checked against `common.yaml` by the drift check (F28-U37).

| Code | Status | Retry? |
|---|---|---|
| `unauthenticated` | 401 | no |
| `forbidden` | 403 | no |
| `not_found` | 404 | no |
| `validation_failed` | 400 (shape) or 422 (semantic) | no |
| `conflict` | 409 (version or etag mismatch, body carries current object) | after re-read |
| `request_in_progress`, `idempotency_key_reuse`, `replay_unavailable`, `setting_locked` | 409 | in_progress: yes after `Retry-After`; others no |
| generic `conflict` without body (client token collision, F04 D-07) | 409, no `extensions`, no `fields`, no object | after re-minting the client token once |
| `escalation_forbidden` (reused from F02 RULE-14; F19 D-02) | 403 | no |
| `key_audience_mismatch` (F28 RULE-28, D-04) | 403 | no |
| `registration_disabled` (DCR off, F28 D-16) | 404 | no |
| `gate_failed` | 422 | after fixing `missing` fields (section 6) |
| `ratelimited` | 429 + `Retry-After` | yes after `Retry-After` |
| `cost_exceeded` | 429 | **no**: the request itself is over the per-request cost cap; shrink `first` or `include` (section 8) |
| `entitlement_required` | 402 or 403 (`feature` key); F19 uses 402 (open conflict X5) | no |
| `sync_expired` | 410 | re-bootstrap |
| `service_unavailable` / `internal` | 503 / 500 | yes with backoff |
| `account_banned` | 403 (section 15) | never |

The OAuth token endpoint uses RFC 6749 error objects (F19 4.1), not problem+json.

## 8. Rate limits (Linear-inspired)
Owner: F19 (RULE-43..45, section 8.4, `api.rate_limits` instance config). **The numbers below are copied from F19 and were taken from memory of Linear's docs; they are UNVERIFIED against Linear's current documentation and are Draqen defaults, not a compatibility promise.** Header names follow Linear.
- Leaky bucket per **user** (all of a user's keys share it; OAuth per app + acting user; unauthenticated per IP from the trusted `X-Forwarded-For` hop).
- Defaults (F19 RULE-43): API key 2,500 requests/h and 3,000,000 cost/h; OAuth 5,000 requests/h and 2,000,000 cost/h; unauthenticated 600 requests/h and 100,000 cost/h per IP; first-party UI bucket 20,000 requests/h; **max cost of one request 10,000**.
- Plan multiplier `api.rate_multiplier` (F19): Free 1, Pro 1, Plus 2, Enterprise 5, Internal 10; `rate_limit_overrides` win. (An earlier version of this page said Free/Basic 1x, Business 2x, Enterprise 5x; F19 wins.)
- Headers on every response: `X-RateLimit-Requests-Limit|Remaining|Reset`, `X-RateLimit-Complexity-Limit|Remaining|Reset`, `X-Complexity`; endpoint-limited routes add `X-RateLimit-Endpoint-Requests-Limit|Remaining|Reset` and `X-RateLimit-Endpoint-Name`. Reset = UTC epoch ms.
- **Cost computation (F19 RULE-45):** declared cost = 1 per object returned + 0.1 per scalar + include multiplier (default bound 50 children per relation), computed from `first`/`include` **before** the query. After the response, `Settle` replaces the declared cost with the **actual** cost and refunds the difference (floor 0), so `Remaining` can go up between calls. Writes cost 5 + 0.1 per field (F19; F21 says 2 for its endpoints, open conflict X6).
- **Cap check (X7 resolved Nov 20):** the include multiplier applies **per parent object**. A request whose **computed** cost exceeds 10,000 is rejected before execution with the existing `429 cost_exceeded` (not retryable as is; the bucket is not charged). Worked example, assuming 20 scalars per object: `first=50` no include = 50 x (1 + 2) = 150; `first=250` no include = 750; `first=50` with one to-many `include` at the 50-child bound = 50 x (3 + 50) = 2,650; `first=250` with that include = 250 x 53 = 13,250 -> `cost_exceeded`. So `first=250` plus any to-many include is now **rejected** by default (largest allowed `first` with one 50-child include: 10,000 / 53 = 188, so use 188 or less; with two such includes 10,000 / 103 = 97); SDKs should auto-size pages from the declared cost (`X-Complexity` on the response, OpenAPI per-endpoint cost metadata is requested, not defined). F19's statement that its own list endpoints are "far under 10,000" holds only because they take no `include`.
- Open: costs for SSE, `/v1/sync`, `POST /v1/issues/query` and `?count=true`; per-workspace aggregate cap; leaky-bucket drain rate and burst size beyond F19 8.4.
- Guidance to API users: use webhooks instead of polling, filter instead of fetching everything, `order_by=updated_at` for incremental reads (for full sync use `/v1/sync`, section 10).

## 9. Webhooks (Linear's design; owner F19)
F19 section 4 and 7 are normative; this section only summarises.
- Created per workspace, optional team scope or all public teams, list of `resource_types`; admin only (`webhook.manage`).
- **Resource types:** the catalogue of **22** in F19 (`ResourceType` enum, RULE-2). This page no longer lists them. `OAuthApp` is accepted but only emits `revoked`; `IssueSLA` actions `set|high_risk|breached`.
- Delivery: HTTPS POST; success = any **2xx** within `timeout_ms` (<= 5 s); redirects are not followed. Retries after **1 minute, 1 hour, 6 hours** (4 attempts), then the delivery is `dead`; auto-disable after consecutive failures (F19 RULE-6/7; redeliveries never count). Delivery log in UI; redeliver within 30 days.
- Headers (F19 4.4): `Draqen-Delivery`, `Draqen-Event`, `Draqen-Timestamp`, `Draqen-Delivery-Attempt`, `Draqen-Signature` (hex HMAC-SHA256 of `delivery.attempt.timestamp.rawbody`, see below), `Draqen-Signature-Previous` (24 h after secret rotation), `User-Agent: Draqen-Webhook`.
- Body: `{ action: create|update|remove, type, actor{id,type,name,email,url}, created_at, data, url, updated_from, organization_id, webhook_timestamp, webhook_id }`.
- **Timestamps, retries and replay (F19 8.5, D-F19-5):** `Draqen-Timestamp` is the **send time of each attempt**. Body `webhook_timestamp` is the projection time and is **kept unchanged on retries** (so the signed body is byte-identical across attempts); redeliveries get a fresh `webhook_timestamp` and a **new** delivery id. `Draqen-Delivery` is stable across the retries of one delivery (`uuidv5(webhook_id, event_id)`). Consumer guidance: dedupe on `Draqen-Delivery`; verify the signature on the raw body; apply a 60 s replay window to `Draqen-Timestamp` only for the first attempt; never reject on body `webhook_timestamp` alone, because it is old by design on retries at 1 min, 1 h and 6 h. **X4 resolved (Nov 20):** the outbound request also carries `Draqen-Delivery-Attempt` (1 for the first send, then 2..4), and `Draqen-Signature` is now the hex HMAC-SHA256 of the signing string `<Draqen-Delivery>.<Draqen-Delivery-Attempt>.<Draqen-Timestamp>.<raw body>`, so delivery id, attempt and timestamp are signed. The body is unchanged and byte-identical across retries (D-F19-5). Consumer guidance: verify the signature over that string (SDKs: `verify(rawBody, headers, secret)`), apply the 60 s window to `Draqen-Timestamp` on every attempt (fresh per attempt), process idempotently on `Draqen-Delivery`, and treat a repeated (`Draqen-Delivery`, attempt) pair as a replay. `Draqen-Signature-Previous` uses the same string with the previous secret.
- **Visibility (decided Nov 16):** payloads exclude internal comments and customer-hidden fields by default. Per-webhook opt-ins: `include_internal` (needs `webhook.internal.enable`, warning in UI, audited) and `include_restricted` (security-level issues; F19 RULE-12). SSRF protection and secret handling: F19 section 7.

## 10. Realtime and sync
- Issue-family mutations return `last_sync_id` (section 6).
- `GET /v1/events` SSE sends invalidations `{type, id, sync_id}`; `Last-Event-ID` resumes. Pure-serverless mode: `GET /v1/events/poll?since=<sync_id>`.
- Bulk sync endpoints for apps (F17 owns): `GET /v1/sync?since=<sync_id>&types=&limit=` returns a packet `{since, to, last_sync_id, has_more, upserts[], removes[], resync_types?}` of visibility-filtered entities (`410 sync_expired` when older than the `change_log` retention, 30 days); `GET /v1/sync/bootstrap?sections=&teams=&days=&cursor=&limit=` returns a cursor-paged scoped snapshot `{last_sync_id, section, entities[], next_cursor, done}`.
- **`last_sync_id` allocation and safe watermark (F17 8.7, events.md 1.4, decided Nov 19):** one monotonic counter per workspace (`workspace_sync` row). `platform.NextSyncID(ctx, tx, ws, n)` is called as the **last statement** of the writing transaction, once per fan-out chunk or batch (never per row). The counter-row update holds a row lock until commit, so ids become visible in the order they were allocated: no later-committed transaction can carry a lower id, and a reader that stored `to = N` cannot miss a change with id <= N. A packet never splits a transaction (`to` = last complete `sync_id`; cap 5000 then `resync_types`). A plain Postgres sequence is deliberately **not** used, because its values are not commit-ordered; the documented escape hatch is a sequence plus a visibility horizon (read only ids below the oldest in-flight xmin) behind the same `last_sync_id` contract. Cost: the counter row serialises writers per workspace (S8 R2 measured p99 263 ms at 200 tx/s, p95 18 ms). **Needs validation:** the horizon variant and the 200 tx/s ceiling are unmeasured on Neon (S8 H14 pending); the doc 12 request referred to this as spike S9, but S9 is now the tier-move spike, so the owner is S8.
- `order_by=updated_at` is a listing order, not a sync cursor (commit order and clock skew can differ); incremental sync uses `/v1/sync`.

## 11. Edge endpoints
`POST /v1/files/presign` -> upload -> `POST /v1/files/complete`; `GET /v1/files/{id}`; `POST /v1/webhooks/in/{rule_id}` (Bearer secret, `Webhook-Id` idempotency, returns 202); `POST /v1/integrations/{git|slack|teams}/events`; `POST /v1/email/inbound`; `GET /v1/share/{token}`; `GET /v1/exports/{id}`; `POST /v1/oauth/token`, `GET /v1/oauth/authorize`; `GET /v1/health`, `/v1/version`; `GET /v1/share/{token}/dashboard` (F23 guest dashboards); `/mcp` and `/.well-known/oauth-protected-resource` (F28; `WWW-Authenticate` on 401).

## 12. Security checklist
Bearer only (no cookies), strict per-workspace CORS, 1 MB body cap (uploads excluded), mutations audited, API keys hashed, scopes enforced, every handler calls `authz.Can` and list queries embed visibility predicates, OpenAPI explorer behind login in prod (decided Nov 16).

## 13. SDKs and tools (chosen)
JS SDK, Python SDK and Go SDK generated from the merged `openapi.yaml` (see the source-of-truth note at the top); CLI (imports, admin, scripting); MCP server wrapping the API with human references (`DQ-123`, team key, `me`) like Linear's MCP; API explorer.

## 14. Import and sync paths (pointer; owner F21)
Importers and sync connectors use either the public API (rate limits and gates apply) or a private fast path inside the importer engine. The full rules (path choice RULE-5, `bypass_gates`, origin fields, the "Migrated" label, rate-limit governor) were moved to F21 section 16 (appended, content preserved). Points that affect this page:
- The private path is a **second write path** that does not go through the HTTP handlers; it uses `issues.BulkWriter` (F04 2.2), still audited, and still needs `authz` at job creation.
- `bypass_gates` is **OFF by default** and **allowed only under an audited, time-limited import grant** (decided Nov 20, D-F21-15; F21 section 17): issued by a superadmin or admin (`import.bypass_grant.manage`), explicit expiry, team scope and reason; the importer also needs `import.bypass_gates`; every bypassed gate is logged to audit (`gate.bypass_recorded`). The earlier text "default private for large imports, no rate limit" is superseded by F21 RULE-5 (private default only above 2,000 items or for file sources; public API default when the actor lacks the permission).

## 15. Banned account error (pointer; owners F25 7.11, F28)
When a workspace, team or project belongs to a banned account, every data endpoint answers `403 account_banned`; auth, `/v1/health`, `/v1/version` and billing/ban-status endpoints are exempt; a read-only grant lifts the ban for reads in its scope. Never retried. The payload, `extensions` flags, SDK/CLI/MCP behaviour and refusal list were moved to F25 section 17 (appended). The control is the server-side denial; the `instruction` text is advisory and untrusted display text.

## 16. Alternatives considered
| Topic | Chosen | Rejected | Why / cost |
|---|---|---|---|
| API style | REST + OpenAPI (ADR-010) | GraphQL as Linear | simpler SDKs, caching, edge limits; costs: no client-chosen fields (use `include`/`fields`), cost model must be declared up front |
| Pagination | opaque keyset cursors, `first`/`after` | offset/limit | stable under writes, index friendly; cost: no random page jump, `total_count` opt-in |
| Filters | JSON in query or `POST /query` | per-field query params, a text DSL only | same AST for saved views and the query language; cost: URL length, abuse surface (open: depth and size limits not yet defined) |
| Rate limiting | leaky bucket per user with cost | token bucket, per-workspace quotas only | Linear-compatible headers; cost: a workspace with many users is not capped in aggregate |
| Realtime | SSE invalidation plus poll plus `/v1/sync` | WebSocket only | works on serverless and behind proxies; cost: three mechanisms to maintain (F17) |
| Sync ids | counter row, commit-ordered | plain sequence | no missed rows; cost: hot row (S8 R2) |
| Concurrency | `expected_version`, per-field etag for rich text | last-write-wins | prevents silent loss; cost: three mechanisms (version, etag, `ETag` on config GET) |
| Gate failure | `422` then retry | preview endpoint | one atomic request; cost: a second round trip, preview endpoint proposed by review (not adopted) |
| Bulk import | private path next to the public API | only the public API with an import resource | speed for large imports; cost: second write path (see section 14) |

## 17. Risks and limits
| Risk or limit | Mitigation / state |
|---|---|
| Doc and contract drift | source-of-truth rule at the top; drift check specified as F28-U37 (not built yet); `openapi.yaml` generated in CI |
| Rate-limit numbers unverified, may not suit capacity | F19 config values; per-workspace cap missing |
| `first=250` with `include` always `cost_exceeded` | decided (X7): rejected before execution; SDKs auto-size `first`; worked example in section 8 |
| `sync_id` counter is a per-workspace write hot spot | S8 R2 numbers; sequence plus horizon as escape hatch (unvalidated) |
| Webhook replay protection (X4) | resolved Nov 20: signed `Draqen-Delivery-Attempt`, signature covers id, attempt, timestamp |
| Filter surface: no limits on depth, size, array length, unindexed `contains`; null ordering for `sla_due`/`due_date` | open, owner F07 |
| Bulk import bypasses gates and the HTTP rate limit | F21 RULE-5/14, audit, owner approval requested |
| Error `code` as a closed enum in F19 `Problem` lacked `gate_failed`, `account_banned`, `sync_expired` | fixed batch 15: open string in F19 and F00 contracts |
| Limits not set: URL length, SSE auth in browsers (EventSource has no `Authorization` header), CORS preflight origin resolution | open |

## 18. Open conflicts with feature docs (not guessed)
| ID | Conflict | Owner |
|---|---|---|
| X1 | Write wrapper `{success, entity, last_sync_id}` vs bare objects in F19 | F04 vs F19 |
| X2 | **RESOLVED Nov 20 (batch 15)**: the rule is narrowed (section 3): editable or archivable resources carry both, credential-like resources carry their lifecycle timestamps | F19 |
| X3 | **RESOLVED Nov 20 (batch 15)**: POST and PATCH only, scope includes the credential, reveal-once responses never stored (section 6; F19 4.1, F00 `platform/idempotency`) | F00 / F19 |
| X4 | **RESOLVED Nov 20 (owner); wider signing string `delivery.attempt.timestamp.body` confirmed as is**: signed `Draqen-Delivery-Attempt` header; signature covers delivery id, attempt, timestamp (section 9, F19 4.4) | F19 |
| X5 | `entitlement_required` 402 (F19) vs 402/403 (F00) | F00 / F19 |
| X6 | Write cost 5 + 0.1/field (F19) vs 2 (F21) | F19 / F21 |
| X7 | **RESOLVED Nov 20 (owner)**: multiplier applies per parent object; computed cost over 10,000 rejected before execution with `cost_exceeded` (section 8) | F19 |
| X8 | Tie rule for equal gate `position` | F06 |
| X9 | Backward pagination (`last`/`before`) promised here, forward-only in F19 shared parameters; default sort direction not stated here (F19: `created_at desc, id desc`) | F19 / F04 |
| X10 | ADR-010 text (`pageInfo`, `lastSyncId`, SDK list, cost formula) is stale against this page; ADR not edited here | ADR-010 |

## 19. Review findings status (Goldfish, Nov 20; details in `review/api-conventions/`)
| Finding | Verdict | Action |
|---|---|---|
| 1 Gate undefined (Blocker) | Accepted, verified in F06 4.3, 4.2, seed `gate_types` | Defined in section 6 with link to F06; draft history removed; `field_requirement` documented; tie rule open (X8) |
| 2 `openapi.yaml` missing | Accepted, verified (only fragments exist; `_base.yaml` says generated) | Source-of-truth note and precedence at the top and in section 13 |
| 3 Drift from F19 | Accepted | Sections 6, 7, 8, 9 reference F00/F04/F19 as owners and align values (22 webhook types, 2xx, `Signature-Previous`, `include_restricted`, plan multipliers, error list, idempotency, Settle); conflicts X1-X7, X9 listed |
| 4 Timestamp vs retries | Partly rejected as stated: F19 already decides (D-F19-5) the body timestamp stays original and the header is per attempt, so "regenerate per attempt" would break signature byte-equality | Documented F19 behaviour and stable `Draqen-Delivery`; real gap (unsigned header, no attempt header) listed as X4, **resolved Nov 20** (signed attempt header) |
| 5 Cost cap | Accepted, arithmetic verified | Computation, rejection code, worked example, "Linear-inspired, UNVERIFIED" label in section 8; per-parent multiplier decided (X7, Nov 20) |
| 6 `last_sync_id` | Partly rejected: allocation is already decided (F17 8.7, counter row locked until commit, Nov 19), so no new rule invented | Documented allocation and safe watermark; sequence + horizon marked unvalidated (S8, not S9) |
| 7 Sections 14 and 15 | Accepted | Content moved to F21 section 16 and F25 section 17 (appended); short pointers here; D-F21-15 added and **resolved Nov 20**: `bypass_gates` off by default, only under an audited time-limited import grant. Reviewer text "no rate limit, default private" was already contradicted by F21 RULE-5 |
| 8 Alternatives, risks, limits | Accepted | Sections 16, 17 |
| Other reviewer items (D3-D4, D7 etag canonicalisation, D14 filter limits, D15 CORS, D17, Y-series style) | Not in scope of this pass | Recorded in section 17 and 18 where relevant; remainder open |

## 20. Owner decisions applied (Nov 20, batch 11)
- **D-F21-15** resolved: `bypass_gates` off by default; only under an audited, time-limited import grant (F21 section 17, atom `import.bypass_grant.manage`, events `import_bypass_grant.*`, `gate.bypass_recorded`).
- **X4** resolved: `Draqen-Delivery-Attempt` header, signature covers delivery id, attempt and timestamp (F19 4.4/8.5, F28 RULE-19).
- **X7** resolved: include multiplier per parent object; computed cost > 10,000 rejected before execution with `cost_exceeded` (F19 RULE-45, F28 RULE-35a, F04).

## 21. Owner decisions applied (Nov 20, batch 15, API docs review)
All of D-01..D-19 of `review/api-docs/DECISIONS-NEEDED.md` were answered "take your picks" = option (a). Effects on this page: idempotency scope and reveal-once (section 6, D-01); error codes added to section 7 (`escalation_forbidden`, `key_audience_mismatch`, `registration_disabled`, generic `conflict`; `replay_unavailable` already listed); X2 and X3 resolved; contract source of truth (top note, D-14). Everything is off by default: MCP, MCP write tools (per tool), DCR (instance flag), key minting through the API (`allow_key_minting_via_api = false`). Details in F04, F19, F28, ADR-008 addendum.
