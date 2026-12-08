# F19 Webhooks, API keys, Applications, rate limits, OpenAPI

Status: draft for review. Related: `12-api-conventions.md` sections 1-9, `ui/admin-integrations.md` sections 5-7, `ui/preferences.md`, ADR-004, ADR-008, ADR-010, ADR-012, `data-model/01` 3.20-3.22, `data-model/06` 4.1-4.5 and 13.7-13.10, `catalogs/events.md` 4.1, addenda `F19-events.md`, `F19-permissions.md`.

## 1. Summary and scope

**In scope (launch):**
- Outbound webhooks: create/edit/disable/delete, resource types (22 in the catalogue), team scope, HMAC signing, retry 1 min / 1 h / 6 h, auto-disable, delivery log, redeliver, test event, secret reveal-once and rotate (24 h dual signature), `include_internal` and `include_restricted` opt-ins, payload projections (customer-safe vs internal), SSRF protection, payload samples.
- Incoming webhooks for rules (`POST /v1/webhooks/in/{rule_id}`), endpoint management, receipts log.
- API keys: personal and workspace (owned by app users), scopes `read|write|admin`, team restriction, expiry, rotation grace, batched `last_used`.
- OAuth 2.0 apps: authorize + token + revoke endpoints, PKCE (S256 only), refresh rotation with reuse detection, actor authorization (`user` or `app`), client credentials for installed app actors, approval workflow, grant revocation, connected-apps list for users.
- Rate limiting (leaky bucket, Linear numbers/headers, plan multipliers), usage panel, per-endpoint limits.
- OpenAPI publication and the explorer (behind login in prod).

**Out of scope:** MCP server (its tokens reuse `api_keys.kind='mcp'` and OAuth; own feature), Slack/Teams/Git/Email integrations (other F-docs), SDK generation pipeline (infra, only the publication hook is here), billing, SCIM (Stage 1 review: no feature document owns SCIM; `16-editions-and-plans.md` lists it for Enterprise and `04-phases.md` lists SAML/SCIM in Phase 3 (Enterprise); which feature document will own SCIM is Missing specification, owner question Q-09; nothing decided here).

**Launch scope (D-13, R2-X5).** The feature ships as three slices; each unit of section 10 carries a `Slice` tag (`a`, `b` or `c`) and the work-unit tool refuses a unit that depends on a unit of a later slice (`a` and `c` are both P1 and rank together; `b` ranks after them).
- **F19a** (P1): outbound and incoming webhooks, API keys, escalation and minting, explorer gate, OpenAPI publication. Units: F19-01, F19-04..11, F19-15..17, F19-19..22, F19-24..29 (a halves).
- **F19c** (P1, its own slice, shadow mode first, section 13): rate limiter and usage panel. Units: F19-02, F19-03, F19-31, F19-36.
- **F19b** (P2, flag `f19.oauth` off until they ship; data-model 3.22 is P2): Applications (authorize, token, consent, grants, `client_credentials`, refresh reuse detection). Units: F19-12..14, F19-18, F19-30, F19-32..35, F19-37..39.
- The contract fragment (F19-01) holds all three slices; operations are tagged `x-slice: a|b|c` and the mock serves them all. Nothing in F19b is a launch dependency. The definition of done is split per slice in section 15 (the union is the old list).
- **All features are off by default** (repo rule): minting or rotating keys, apps and secrets through the API is off (`allow_key_minting_via_api = false`), creating webhooks through the API is off (`allow_webhook_create_via_api = false`, R2-O6), DCR is an instance flag only, `include_internal` and `include_restricted` are per-webhook opt-ins that start off, and the instance flags `f19.explorer` and `f19.incoming_webhooks` start off (section 13).

**Not in v1 (R2-O10, D-19; each row is a non-goal unless marked deferred):**

| Item | Status |
|---|---|
| Marketplace or global app registry (D-F19-2) | non-goal |
| Per-delivery payload rebuild on read (D-F19-4), user-chosen retry schedule | non-goal |
| GraphQL, user-defined rate-limit plans per key; SCIM is not owned by F19 (not a product non-goal: F02 owns SCIM, Phase 3 beside SAML, owner-approved Dec 5 2026, batch 44) | non-goal |
| Outbound webhooks to private networks by default | non-goal |
| Compatibility promise with Linear's rate-limit numbers (Draqen defaults; Linear comparison UNVERIFIED) | non-goal |
| Webhook event or action filter, granular scopes, token introspection | non-goal |
| Machine-to-machine OAuth and DCR beyond the instance flag (decided in F28, D-F28-2) | non-goal |

UI pages: `ui/admin-integrations.md` 5-6 (Webhooks, API keys, Applications, usage), `ui/preferences.md` (personal keys, connected apps), OAuth consent screen (new, section 9).

## 2. Dependencies

### Consumed
| Interface | Module | Assumption |
|---|---|---|
| `authz.Can(ctx, actor, atom, resource) (Decision, error)` | `internal/authz` (01) | Handles credential layer (key scopes, team restriction); `authz.CanSeeLevel(ctx, userID, levelID) bool` (cached) |
| `entitlements.Has(ctx, ws, key) bool`, `entitlements.Limit(ctx, ws, key) (int64, bool)` | `internal/entitlements` (06 13) | 30-60 s cache; `Limit` returns `ok=false` for unlimited |
| `outbox` consumer framework: `queue.Consume(name string, h func(ctx, Envelope) error)` | `internal/queue` (06, ADR-004) | at-least-once, envelope per `catalogs/events.md` 1.x incl. `scope.team_id`, `ctx.security_level_id`, `suppress`, `chain_id` |
| `eventproj.Project(ctx, ev Envelope, aud Audience) (Body, error)` | `internal/eventproj` (events.md 4.1) | Builds `data` per audience; `Audience` is `CustomerSafe` or `InternalFull`; also returns `updated_from`; the single projection function (invariant I8) | **As built (batch 6, U13):** the envelope carries `ctx` (strictest security level and references) written by `Event.Ctx` at `Emit`; `Envelope.AllowEgress` withholds an issue-related event without `ctx` from every `EgressConsumer`, so the webhook consumer (F19) must implement `EgressConsumer` and `eventproj` must fill `Ctx` for the 22 event types; an `Envelope.Meta` field keeps the security metadata (additive).
| `crypto.Envelope{Encrypt,Decrypt}(ctx, kekID, aad, plain) ` | `internal/crypto` (06 4.1.1) | AES-256-GCM, KMS-wrapped DEK, DEK cache 5 min |
| `audit.Write(ctx, tx, AuditRow)` | `internal/audit` (06 12) | same-tx hash-chained rows |
| `idempotency.Do(ctx, scope, key, ttl, fn)` | `internal/idempotency` (06) | scope `inwh:<endpoint_id>` for incoming webhooks |
| `rules.TriggerIncomingWebhook(ctx, endpoint, vars, subject) (RunID, error)` | `internal/rules` (F-rules) | creates the run for an `incoming_webhook` trigger |
| `jobs.Schedule(kind, cron)` / `tick-webhook-retries`, `tick-expiry` | `internal/jobs` (06) | tick names from events.md section 5 |
| `ratelimit` storage: tables `rate_limit_buckets`, `rate_limit_overrides`, `api_usage_hourly`, `usage_counters` | 06 13.7-13.10 | owned by 06; this feature owns the middleware and service logic |
| Firebase ID token verification | `internal/auth` (ADR-006) | OAuth consent and explorer require a first-party session |

### Provided (Go)
```go
// internal/apikeys
type Authenticator interface {
    // Authenticate resolves "dq_<prefix>_<secret>"; 30 s positive cache by sha256; negative cache 5 s.
    Authenticate(ctx context.Context, raw string) (*Credential, error) // ErrInvalidKey, ErrExpired, ErrRevoked, ErrAppUserDisabled
}
type Credential struct {
    Kind        string // "api_key" | "oauth"
    KeyID       uuid.UUID // api key id or oauth token id
    WorkspaceID uuid.UUID
    ActingUser  uuid.UUID // owner (api key) or grantor/app user (oauth)
    OnBehalfOf  *uuid.UUID
    AppID       *uuid.UUID
    Scopes      []string
    TeamIDs     []uuid.UUID // empty = unrestricted
    ActorType   string // "api_key" | "app" (S9)
}

// internal/ratelimit
type Limiter interface {
    // Admit is called by middleware before the handler with the *declared* cost; Settle after, with the actual cost.
    Admit(ctx context.Context, s Subject, endpoint string, declaredCost float64) (Decision, error)
    Settle(ctx context.Context, s Subject, d Decision, actualCost float64)
    Usage(ctx context.Context, s Subject) (UsageSnapshot, error)
}
type Decision struct{ Allowed bool; Dim string /* requests|complexity|endpoint:<n> */; Headers http.Header; RetryAfter time.Duration }

// internal/webhooks
type Dispatcher interface {
    FanOut(ctx context.Context, ev Envelope) error                    // consumer of dq-events-webhooks
    Deliver(ctx context.Context, deliveryID uuid.UUID, createdAt time.Time) error // one attempt
    Redeliver(ctx context.Context, webhookID, deliveryID uuid.UUID, by uuid.UUID) (newID uuid.UUID, err error)
    SendTest(ctx context.Context, webhookID uuid.UUID, by uuid.UUID) (DeliveryResult, error)
}
```
### Provided (events/REST)
Events listed in section 5; REST in section 4; `GET /v1/openapi.json`; response headers `X-RateLimit-*`, `X-Complexity`, `X-Request-Id` on all `/v1` responses (provided by middleware to every other unit).

### Labels used in this document (F7)
| Label | Meaning |
|---|---|
| I8 | invariant: one projection function builds every event body (`eventproj.Project`, events.md 4.1) |
| I-S1 | invariant: an event whose body embeds or references an issue carries `ctx.security_level_id` (the strictest level among the referenced issues; `ctx.refs_security_level_ids[]` when several) and is suppressed unless the receiving hook has `include_restricted` and the enabler still sees the level (RULE-13) |
| R2-xx | decision of `review/api-docs-round2/DECISIONS-NEEDED.md`, answered in `features/DECISIONS-ANSWERED.md` batch 18 |
| S9 | the `actor_type` vocabulary (`user`, `api_key`, `app`, `rule`, `system`, `integration`, `importer`) in `data-model/00-conventions.md` |
| X1..X10 | open or resolved conflicts between conventions (`12-api-conventions.md` section 18) and feature docs |
| D-F19-n | decisions of this feature (section 14); D-nn without prefix = API-docs review decisions (`review/api-docs/DECISIONS-NEEDED.md`, answered in `features/DECISIONS-ANSWERED.md` batch 15) |
| PART-M | table partitioned by month on `created_at` |
| SYS-ONLY | table or pool reachable only by the `draqen_system` role, never by `draqen_app` |
| Class A / B | payload projection classes of section 8.3 (A = issue-family, B = everything else) |
| R-F19-n | requests to other domains' tables (section 3) |

## 3. Data

All tables exist; this feature owns **one new table** (`oauth_auth_requests`, data-model 01 3.22a, batch 15) and otherwise no new tables. Usage:

| Table | Owner (file, section) | Use here |
|---|---|---|
| `webhooks`, `webhook_teams` | 06 4.1, 4.2 | CRUD, fan-out lookup |
| `webhook_deliveries` (PART-M) | 06 4.3 | queue + log |
| `incoming_webhook_endpoints`, `incoming_webhook_receipts` | 06 4.4, 4.5 | incoming |
| `api_keys`, `api_key_teams`, `app_users` | 01 3.20, 3.21 | keys |
| `oauth_apps`, `oauth_grants`, `oauth_auth_codes`, `oauth_tokens` | 01 3.22 | OAuth |
| `rate_limit_buckets`, `rate_limit_overrides`, `api_usage_hourly`, `usage_counters` | 06 13.7-13.10 | limiter, panel |
| `idempotency_keys`, `outbox`, `audit_log`, `workspace_settings.security_policy` | 06, 01 | idempotency (scope = workspace + credential + method + route, D-01; reveal-once responses never stored), events, policy (`api_key_policy` incl. `allow_key_minting_via_api`, `oauth_policy`, `webhook_policy` incl. `allow_webhook_create_via_api`) |
| `webhook_event_payloads` | 06 4.3 (new, R2-O7) | one stored projected body per (event, audience, restricted flag), referenced by delivery rows |
| `oauth_auth_requests` | 01 3.22a (new, batch 15) | consent request bound to the loading session (replaces `idempotency_keys` scope `oauth_req`) |

### New columns / indexes requested (requests to owners; do not redefine)
| # | Owner | Request | Why |
|---|---|---|---|
| R-F19-1 | 06 `webhook_deliveries` | `redelivery_seq smallint not null default 0` and delivery id for redeliveries = `uuidv5(webhook_id, event_id || ':r' || redelivery_seq)` | `id` of the first delivery is deterministic; redeliveries need distinct ids (events `webhook_delivery.redelivered` carries `new_delivery_id`) |
| R-F19-2 | 06 `webhooks` | partial index `(workspace_id, oauth_app_id) WHERE oauth_app_id IS NOT NULL` | app-owned webhook lookup on `oauth_app.revoked` |
| R-F19-3 | 01 `oauth_tokens` | `ip inet null`, `user_agent text null` on the refresh row | connected-app audit; optional |
| R-F19-4 | 01 `api_keys` | index `(workspace_id, created_by_id, created_at desc)` | "keys created by" admin filter; optional |
| R-F19-5 | 06 `rate_limit_overrides` | `subject_kind` to also accept `oauth_grant` | per-grant override; optional (default: not implemented) |
| R-F19-6 | 06 `webhook_deliveries` | `payload_enc`, `payload_kek_id`, `includes_internal`, `includes_restricted`; `payload` nullable (D-03) | encrypted storage, reader-side redaction, erasure by key shred; **applied** in data-model 06 4.3 |
| R-F19-7 | 06 `idempotency_keys` | `credential_ref`, `response_withheld`, new PK (D-01) | credential-scoped keys and reveal-once exclusion; **applied** in 06 9.4 |
| R-F19-9 | 06 `webhooks`, `webhook_deliveries`, new `webhook_event_payloads` (R2-S7, R2-O7) | `webhooks.internal_enabler_lost_access boolean not null default false`; shared payload table keyed by (event, audience, restricted flag), `webhook_deliveries.payload_ref`; subject kind `workspace_aggregate` in `rate_limit_buckets` (13.8) | **applied** in data-model 06 4.3, 13.8 |
| R-F19-8 | 01 `api_keys`, `oauth_grants`, `oauth_auth_codes` | `kind='explorer'` + `session_id`; `audience` on grants and codes (D-04, D-06); policy key `allow_key_minting_via_api` (D-02) | **applied** in 01 3.21, 3.22 |

No RLS changes. `rate_limit_buckets` is SYS-ONLY: the limiter uses the `draqen_system` pool (never `draqen_app`).

**Migration ordering:** 01 (`api_keys`, `oauth_*`, `app_users`) and 06 `0004_rate_limits` and `0011_webhooks` must exist; no F19 migration other than R-F19-1/2. Order: `0004_rate_limits` -> `0011_webhooks` -> R-F19-1/2 patch -> seed `instance_config.api.rate_limits`.

## 4. API contract

### 4.1 Conventions applied
- Auth: first-party Firebase token, `dq_` key or OAuth token for all endpoints except `/v1/oauth/token`, `/v1/oauth/revoke`, `/v1/oauth/authorize` (unauthenticated until consent; it answers `302`), `/v1/webhooks/in/*`, `/v1/openapi.json`, `/.well-known/oauth-authorization-server`. The credential-kind by endpoint matrix is in `12-api-conventions.md` section 7.
- Admin endpoints are available to API keys only if the key scope is `admin` (webhook/oauth admin) per `api_scope` of each atom.
- Secrets (webhook secret, key, client secret, incoming secret) appear **only** in the response of create/rotate (`secret`, `reveal_once: true`), never in GET.
- Pagination `first/after` (default 50, max 250), ordered by `created_at desc, id desc` unless noted.
- `expected_version` on `PATCH /v1/webhooks/{id}`, `PATCH /v1/oauth-apps/{id}`. **Idempotency (D-01, conventions section 6):** `Idempotency-Key` (1..255) is honoured on POST and PATCH, scoped to workspace + credential id + method + route template. Operations that return a reveal-once secret (`x-reveal-once: true`: create webhook, rotate webhook secret, create API key, rotate API key, create OAuth app and rotate client secret, rotate incoming secret) **never store the response**: the key still prevents a second creation, and a replay answers `409 replay_unavailable` (the secret is shown once to the first caller only). OAuth request state does not live in `idempotency_keys` any more (`oauth_auth_requests`, section 8.7).
- Rate-limit cost: list endpoints `first` x 1 + 0.1 per scalar; single GET 1; write 5; delivery log list cost = `first` x 2; `/v1/api/usage` 20; test/redeliver 10. These endpoints take no `include`, so their cost stays far under the 10,000 per-request max (RULE-45); the cap matters for issue and other list endpoints that accept `include` (12 section 8).
- Token endpoint errors use RFC 6749 JSON (`error`, `error_description`) with `X-Request-Id`; all other errors are `application/problem+json` (12 section 7).
- Error codes specific to this feature: `webhook_url_invalid` (422; `ssrf_blocked`, `not_https`), `webhook_limit_reached` (`entitlement_required`, feature `webhooks.max_count`; status 403 by default and 402 when the instance config `api.entitlement_status` says so: X5, owner-approved Dec 5 2026, batch 44), `internal_optin_forbidden` (403), `restricted_optin_forbidden` (403, `level_not_visible`), `delivery_not_redeliverable` (409), `payload_unavailable` (410), `key_policy_violation` (422: `scope_not_allowed`, `expiry_required`, `expiry_too_long`), `key_limit_reached` (402, `api_keys.max_per_user`), `app_not_active` (403), `redirect_uri_mismatch` (400), `team_restriction_exceeds_owner` (422), `escalation_forbidden` (403, **reused from F02 RULE-14**: the actor would grant atoms they do not hold; D-02), `replay_unavailable` (409, reveal-once replay or response over 64 KB; D-01), `key_audience_mismatch` (403, a key or grant for one audience used on the other; D-04), `key_minting_disabled` (403, its own code since batch 1; it is no longer a `forbidden` with a reason; D-02, conventions section 6). `gate_failed` does not occur in this feature. `Problem.code` is an **open string** in the contract (conventions section 7): clients must tolerate codes they do not know.

### 4.2 `contract/webhooks-apikeys-oauth.yaml`

**Normative status (R2-X4).** Until this fragment passes the paste check (F28-U39) and the drift check (F28-U37), this section is normative for it; the switch date is recorded in `contract/PASTE-LOG.md`. After the switch this section shows "generated from `contract/webhooks-apikeys-oauth.yaml`" with a link and the embedded YAML is deleted. Extensions: `x-slice: a|b|c`, `x-write-envelope: bare` (all F19 writes return the bare object and no `last_sync_id`, conventions section 6), `x-mints-secret: true` (any operation that returns a new secret or confers authority; lint rule F28-U02), `x-escalation-check`, `x-reveal-once`.
```yaml
openapi: 3.1.0
info: {title: Draqen F19 - webhooks, API keys, OAuth, usage, spec, version: 1.0.0}
servers: [{url: /v1}]
tags: [{name: webhooks}, {name: incoming-webhooks}, {name: api-keys}, {name: oauth}, {name: usage}, {name: spec}]
security: [{bearer: []}]
paths:
  /webhooks:
    get:
      tags: [webhooks]
      operationId: listWebhooks
      x-slice: a
      x-permission: webhook.read
      x-entitlement: webhooks
      x-rate-cost: "first*1"
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'},
        {name: status, in: query, schema: {type: string, enum: [active, disabled_manual, disabled_failures]}},
        {name: team_id, in: query, schema: {type: string, format: uuid}}]
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/WebhookPage'}}}}
        '403': {$ref: '#/components/responses/Problem'}
    post:
      tags: [webhooks]
      operationId: createWebhook
      x-slice: a
      x-write-envelope: bare
      x-mints-secret: true              # R2-S1: returns a new secret or confers authority; needs the policy check (key minting or webhook create) and a 403 response
      x-permission: webhook.manage   # +webhook.internal.enable if include_internal; +level visibility if include_restricted
      x-entitlement: webhooks        # limit webhooks.max_count
      x-audit: log
      x-reveal-once: true            # D-01: response never stored; replay -> 409 replay_unavailable
      x-idempotent: claim-only       # key prevents a second create, body is not replayed
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/WebhookCreate'}}}}
      responses:
        '201': {description: created; secret shown once, content: {application/json: {schema: {$ref: '#/components/schemas/WebhookCreated'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /webhooks/{id}:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [webhooks]
      operationId: getWebhook
      x-slice: a
      x-permission: webhook.read
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Webhook'}}}}
        '404': {$ref: '#/components/responses/Problem'}
    patch:
      tags: [webhooks]
      operationId: updateWebhook
      x-slice: a
      x-write-envelope: bare
      x-permission: webhook.manage   # include_internal change needs webhook.internal.enable; include_restricted change: see rules
      x-audit: log
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/WebhookPatch'}}}}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Webhook'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      tags: [webhooks]
      operationId: deleteWebhook
      x-slice: a
      x-write-envelope: bare
      x-permission: webhook.manage
      responses:
        '204': {description: soft deleted (30 d purge)}
  /webhooks/{id}/enable:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [webhooks]
      operationId: enableWebhook
      x-slice: a
      x-write-envelope: bare
      summary: Re-enable (also after auto-disable); resets consecutive_failures
      x-permission: webhook.manage
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Webhook'}}}}
  /webhooks/{id}/disable:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [webhooks]
      operationId: disableWebhook
      x-slice: a
      x-write-envelope: bare
      x-permission: webhook.manage
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Webhook'}}}}
  /webhooks/{id}/rotate:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [webhooks]
      operationId: rotateWebhookSecret
      x-slice: a
      x-write-envelope: bare
      x-mints-secret: true              # R2-S1: returns a new secret or confers authority; needs the policy check (key minting or webhook create) and a 403 response
      x-permission: webhook.secret.rotate
      x-audit: security
      x-reveal-once: true
      responses:
        '200': {description: new secret shown once; old secret valid 24 h as second signature, content: {application/json: {schema: {$ref: '#/components/schemas/SecretRevealed'}}}}
  /webhooks/{id}/test:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [webhooks]
      operationId: sendTestEvent
      x-slice: a
      x-write-envelope: bare
      x-permission: webhook.manage
      x-rate-cost: 10
      requestBody: {content: {application/json: {schema: {type: object, properties: {resource_type: {type: string}}}}}}
      responses:
        '200': {description: result of the single synchronous attempt, content: {application/json: {schema: {$ref: '#/components/schemas/Delivery'}}}}
        '429': {$ref: '#/components/responses/Problem'}
  /webhooks/{id}/deliveries:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [webhooks]
      operationId: listDeliveries
      x-slice: a
      summary: Never includes payload or response_excerpt (list rows only)
      x-permission: webhook.read
      x-rate-cost: "first*2"
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'},
        {name: state, in: query, schema: {type: string, enum: [pending, delivering, succeeded, retry_scheduled, dead, canceled]}},
        {name: failed_only, in: query, schema: {type: boolean}},
        {name: event_id, in: query, schema: {type: string, format: uuid}},
        {name: resource_type, in: query, schema: {type: string}}]
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/DeliveryPage'}}}}
  /webhooks/{id}/deliveries/{delivery_id}:
    parameters: [{$ref: '#/components/parameters/Id'}, {name: delivery_id, in: path, required: true, schema: {type: string, format: uuid}}]
    get:
      tags: [webhooks]
      operationId: getDelivery
      x-slice: a
      summary: Includes payload (blanked after 7 d if policy), attempt_log, response_excerpt; payload and response_excerpt are REDACTED (null, redacted true) unless the reader holds the opt-in atoms and level access the delivery was projected under (D-03)
      x-permission: webhook.read   # + webhook.internal.enable for includes_internal rows; + visibility of the level for includes_restricted rows
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/DeliveryDetail'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /webhooks/{id}/redeliver:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [webhooks]
      operationId: redeliver
      x-slice: a
      x-write-envelope: bare
      x-permission: webhook.redeliver
      x-audit: log
      x-rate-cost: 10
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [delivery_id], properties: {delivery_id: {type: string, format: uuid}}}}}}
      responses:
        '202': {description: queued, content: {application/json: {schema: {type: object, properties: {delivery_id: {type: string, format: uuid}}}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '410': {$ref: '#/components/responses/Problem'}
  /webhooks/samples:
    get:
      tags: [webhooks]
      operationId: listWebhookSamples
      x-slice: a
      summary: Sample body per resource_type and action (static, versioned with the spec)
      x-permission: webhook.read
      responses:
        '200': {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {type: object, properties: {resource_type: {type: string}, action: {type: string}, body: {type: object}}}}}}}}}
  /webhooks/in/{rule_id}:
    post:
      tags: [incoming-webhooks]
      operationId: receiveIncomingWebhook
      x-slice: a
      x-write-envelope: bare
      summary: Edge endpoint, Bearer secret of the endpoint (not a user token); returns 202
      security: [{endpointSecret: []}]
      x-rate-cost: none (own limiter rate_limit_per_min)
      parameters:
        - {name: rule_id, in: path, required: true, schema: {type: string, format: uuid}}
        - {name: Webhook-Id, in: header, schema: {type: string, maxLength: 200}}
      requestBody: {required: true, content: {application/json: {schema: {type: object}}}}
      responses:
        '202': {description: accepted (also for duplicates), content: {application/json: {schema: {type: object, properties: {receipt_id: {type: string, format: uuid}, duplicate: {type: boolean}}}}}}
        '400': {$ref: '#/components/responses/Problem'}
        '401': {description: "uniform for unknown rule, disabled rule, IP not allowed, wrong secret (RULE-20)", content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
        '413': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /rules/{id}/incoming-webhook:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [incoming-webhooks]
      operationId: getIncomingEndpoint
      x-slice: a
      summary: Config without secret (secret_prefix only)
      x-permission: rule.webhook_in.manage
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/IncomingEndpoint'}}}}}
    put:
      tags: [incoming-webhooks]
      operationId: putIncomingEndpoint
      x-slice: a
      x-write-envelope: bare
      x-mints-secret: true              # R2-S1: returns a new secret or confers authority; needs the policy check (key minting or webhook create) and a 403 response
      summary: Create or update; first creation returns the secret once (update never returns it)
      x-reveal-once: true
      x-permission: rule.webhook_in.manage
      x-audit: security
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/IncomingEndpointInput'}}}}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/IncomingEndpoint'}}}}
        '201': {description: created with secret, content: {application/json: {schema: {$ref: '#/components/schemas/IncomingEndpoint'}}}}
    delete:
      tags: [incoming-webhooks]
      operationId: deleteIncomingEndpoint
      x-slice: a
      x-write-envelope: bare
      x-permission: rule.webhook_in.manage
      responses: {'204': {description: deleted}}
  /rules/{id}/incoming-webhook/rotate:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [incoming-webhooks]
      operationId: rotateIncomingSecret
      x-slice: a
      x-write-envelope: bare
      x-mints-secret: true              # R2-S1: returns a new secret or confers authority; needs the policy check (key minting or webhook create) and a 403 response
      x-reveal-once: true
      x-permission: rule.webhook_in.manage
      x-audit: security
      responses: {'200': {description: new secret once; previous valid 24 h, content: {application/json: {schema: {$ref: '#/components/schemas/SecretRevealed'}}}}}
  /rules/{id}/incoming-webhook/receipts:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [incoming-webhooks]
      operationId: listIncomingReceipts
      x-slice: a
      x-permission: rule.webhook_in.manage
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'},
        {name: status, in: query, schema: {type: string}}]
      responses: {'200': {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/IncomingReceipt'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}}}}}}
  /api-keys:
    get:
      tags: [api-keys]
      operationId: listApiKeys
      x-slice: a
      summary: Own personal keys by default; all=true needs apikey.read.all; kind=workspace needs apikey.workspace.manage or apikey.read.all
      x-permission: apikey.personal.manage | apikey.read.all
      x-entitlement: api
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'},
        {name: kind, in: query, schema: {type: string, enum: [personal, workspace]}},
        {name: all, in: query, schema: {type: boolean}},
        {name: owner_user_id, in: query, schema: {type: string, format: uuid}},
        {name: include_revoked, in: query, schema: {type: boolean}}]
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ApiKeyPage'}}}}}
    post:
      tags: [api-keys]
      operationId: createApiKey
      x-slice: a
      x-write-envelope: bare
      x-mints-secret: true              # R2-S1: returns a new secret or confers authority; needs the policy check (key minting or webhook create) and a 403 response
      x-permission: apikey.personal.manage (kind=personal) | apikey.workspace.manage (kind=workspace)
      x-entitlement: api   # limit api_keys.max_per_user
      x-audit: log (personal) / security (workspace)
      x-reveal-once: true            # D-01
      x-idempotent: claim-only
      x-escalation-check: true       # D-02: role of a new app user and scopes must not exceed the creator (escalation_forbidden); refused for api_key/app/oauth credentials unless allow_key_minting_via_api
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ApiKeyCreate'}}}}
      responses:
        '201': {description: key shown once, content: {application/json: {schema: {$ref: '#/components/schemas/ApiKeyCreated'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /api-keys/{id}:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [api-keys]
      operationId: getApiKey
      x-slice: a
      x-permission: apikey.personal.manage (own) | apikey.read.all
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ApiKey'}}}}}
    patch:
      tags: [api-keys]
      operationId: updateApiKey
      x-slice: a
      x-write-envelope: bare
      summary: Only name and team_ids (scopes and expiry are immutable; rotate instead)
      x-permission: apikey.personal.manage (own) | apikey.workspace.manage
      requestBody: {required: true, content: {application/json: {schema: {type: object, properties: {name: {type: string, maxLength: 80}, team_ids: {type: array, items: {type: string, format: uuid}}}}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ApiKey'}}}}}
    delete:
      tags: [api-keys]
      operationId: revokeApiKey
      x-slice: a
      x-write-envelope: bare
      x-permission: apikey.personal.manage (own) | apikey.revoke.any
      x-audit: security
      responses: {'204': {description: revoked; cache purged within 30 s}}
  /api-keys/{id}/rotate:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [api-keys]
      operationId: rotateApiKey
      x-slice: a
      x-write-envelope: bare
      x-mints-secret: true              # R2-S1: returns a new secret or confers authority; needs the policy check (key minting or webhook create) and a 403 response
      x-escalation-check: true          # R2-S1: rotator atoms versus the key current effective atoms (role of the app user, scope, teams); for rotateOauthSecret only when the app consent has actor=app
      x-permission: apikey.personal.manage (own) | apikey.workspace.manage
      x-reveal-once: true
      requestBody: {content: {application/json: {schema: {type: object, properties: {grace_hours: {type: integer, minimum: 0, maximum: 24, default: 0}}}}}}
      responses: {'201': {description: new key once; old key valid until grace ends, content: {application/json: {schema: {$ref: '#/components/schemas/ApiKeyCreated'}}}}}
  /oauth-apps:
    get:
      tags: [oauth]
      operationId: listOauthApps
      x-slice: b
      x-permission: oauth_app.read
      x-entitlement: oauth_apps
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'},
        {name: status, in: query, schema: {type: string, enum: [pending_approval, active, suspended, revoked]}}]
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/OauthAppPage'}}}}}
    post:
      tags: [oauth]
      operationId: createOauthApp
      x-slice: b
      x-write-envelope: bare
      x-mints-secret: true              # R2-S1: returns a new secret or confers authority; needs the policy check (key minting or webhook create) and a 403 response
      x-permission: oauth_app.manage   # policy oauth_policy.app_creation (admins | members); status active iff creator holds oauth_app.approve
      x-reveal-once: true              # client secret in the response (D-01)
      x-escalation-check: true         # D-02: app_user_role_id must not exceed the creator's atoms
      x-entitlement: oauth_apps        # limit oauth_apps.max
      x-audit: security
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/OauthAppInput'}}}}
      responses:
        '201': {description: created; client_secret once (absent for public clients), content: {application/json: {schema: {$ref: '#/components/schemas/OauthAppCreated'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /oauth-apps/{id}:
    parameters: [{$ref: '#/components/parameters/Id'}]
    get:
      tags: [oauth]
      operationId: getOauthApp
      x-slice: b
      x-permission: oauth_app.read
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/OauthApp'}}}}}
    patch:
      tags: [oauth]
      operationId: updateOauthApp
      x-slice: b
      x-write-envelope: bare
      x-permission: oauth_app.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/OauthAppPatch'}}}}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/OauthApp'}}}}
        '409': {$ref: '#/components/responses/Problem'}
    delete:
      tags: [oauth]
      operationId: deleteOauthApp
      x-slice: b
      x-write-envelope: bare
      x-permission: oauth_app.manage
      responses: {'204': {description: deleted; all grants revoked}}
  /oauth-apps/{id}/rotate-secret:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [oauth]
      operationId: rotateOauthSecret
      x-slice: b
      x-write-envelope: bare
      x-mints-secret: true              # R2-S1: returns a new secret or confers authority; needs the policy check (key minting or webhook create) and a 403 response
      x-escalation-check: true          # R2-S1: rotator atoms versus the key current effective atoms (role of the app user, scope, teams); for rotateOauthSecret only when the app consent has actor=app
      x-permission: oauth_app.manage
      x-audit: security
      x-reveal-once: true
      responses: {'200': {description: new secret once; old invalid immediately, content: {application/json: {schema: {$ref: '#/components/schemas/SecretRevealed'}}}}}
  /oauth-apps/{id}/approve:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [oauth]
      operationId: approveOauthApp
      x-slice: b
      x-write-envelope: bare
      x-permission: oauth_app.approve
      x-entitlement: third_party_apps
      x-audit: security
      responses: {'200': {description: status active, content: {application/json: {schema: {$ref: '#/components/schemas/OauthApp'}}}}}
  /oauth-apps/{id}/suspend:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [oauth]
      operationId: suspendOauthApp
      x-slice: b
      x-write-envelope: bare
      x-permission: oauth_app.approve
      requestBody: {content: {application/json: {schema: {type: object, properties: {suspended: {type: boolean, default: true}}}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/OauthApp'}}}}}
  /oauth-apps/{id}/revoke:
    parameters: [{$ref: '#/components/parameters/Id'}]
    post:
      tags: [oauth]
      operationId: revokeOauthApp
      x-slice: b
      x-write-envelope: bare
      summary: Status revoked (terminal), revokes all grants and tokens, emits oauth_app.revoked (webhook OAuthApp/revoked)
      x-permission: oauth_app.manage
      x-audit: security
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/OauthApp'}}}}}
  /oauth-grants:
    get:
      tags: [oauth]
      operationId: listOauthGrants
      x-slice: b
      x-permission: oauth_app.read
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'},
        {name: oauth_app_id, in: query, schema: {type: string, format: uuid}}]
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/OauthGrantPage'}}}}}
  /oauth-grants/{id}:
    parameters: [{$ref: '#/components/parameters/Id'}]
    delete:
      tags: [oauth]
      operationId: revokeOauthGrant
      x-slice: b
      x-write-envelope: bare
      x-permission: oauth_grant.revoke   # or own grant (oauth.authorize)
      x-audit: security
      responses: {'204': {description: revoked with all tokens}}
  /me/oauth-grants:
    get:
      tags: [oauth]
      operationId: listMyOauthGrants
      x-slice: b
      x-permission: oauth.authorize
      responses: {'200': {description: connected apps, content: {application/json: {schema: {$ref: '#/components/schemas/OauthGrantPage'}}}}}
  /oauth/authorize:
    get:
      tags: [oauth]
      operationId: oauthAuthorize
      x-slice: b
      summary: Browser endpoint. Validates the request then 302 to the SPA consent page /oauth/consent?request=<id>
      security: []
      parameters:
        - {name: response_type, in: query, required: true, schema: {type: string, enum: [code]}}
        - {name: client_id, in: query, required: true, schema: {type: string}}
        - {name: redirect_uri, in: query, required: true, schema: {type: string, format: uri}}
        - {name: scope, in: query, required: true, schema: {type: string, description: space separated read write admin app:actor}}
        - {name: state, in: query, schema: {type: string, maxLength: 512}}
        - {name: code_challenge, in: query, required: true, schema: {type: string, minLength: 43, maxLength: 128}}
        - {name: code_challenge_method, in: query, required: true, schema: {type: string, enum: [S256]}}
        - {name: actor, in: query, schema: {type: string, enum: [user, app], default: user}}
        - {name: workspace, in: query, schema: {type: string, description: slug or id; required if the user belongs to several}}
      responses:
        '302': {description: "redirect to consent, or to redirect_uri with error=... when redirect_uri already validated"}
        '400': {description: invalid client or redirect_uri (never redirected), content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /oauth/authorization-requests/{request_id}:
    parameters: [{name: request_id, in: path, required: true, schema: {type: string}}]
    get:
      tags: [oauth]
      operationId: getAuthorizationRequest
      x-slice: b
      x-permission: oauth.authorize
      responses: {'200': {description: data for the consent screen, content: {application/json: {schema: {$ref: '#/components/schemas/AuthorizationRequest'}}}}}
    post:
      tags: [oauth]
      operationId: decideAuthorizationRequest
      x-slice: b
      x-write-envelope: bare
      x-permission: oauth.authorize (actor=user) | oauth_app.manage (actor=app)
      x-audit: log
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [approve], properties: {approve: {type: boolean}, team_ids: {type: array, items: {type: string, format: uuid}}}}}}}
      responses:
        '200': {description: redirect target (code or access_denied), content: {application/json: {schema: {type: object, properties: {redirect_to: {type: string, format: uri}}}}}}
        '403': {$ref: '#/components/responses/Problem'}
  /oauth/token:
    post:
      tags: [oauth]
      operationId: oauthToken
      x-slice: b
      x-write-envelope: bare
      security: []
      requestBody:
        required: true
        content:
          application/x-www-form-urlencoded:
            schema:
              type: object
              required: [grant_type]
              properties:
                grant_type: {type: string, enum: [authorization_code, refresh_token, client_credentials]}
                code: {type: string}
                redirect_uri: {type: string}
                code_verifier: {type: string}
                refresh_token: {type: string}
                client_id: {type: string}
                client_secret: {type: string}
                scope: {type: string}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/TokenResponse'}}}}
        '400': {description: RFC 6749 error, content: {application/json: {schema: {$ref: '#/components/schemas/OauthError'}}}}
        '401': {description: invalid_client, content: {application/json: {schema: {$ref: '#/components/schemas/OauthError'}}}}
  /oauth/revoke:
    post:
      tags: [oauth]
      operationId: oauthRevoke
      x-slice: b
      x-write-envelope: bare
      summary: RFC 7009; always 200
      security: []
      requestBody: {required: true, content: {application/x-www-form-urlencoded: {schema: {type: object, required: [token], properties: {token: {type: string}, token_type_hint: {type: string}, client_id: {type: string}, client_secret: {type: string}}}}}}
      responses: {'200': {description: ok}}
  /api/usage:
    get:
      tags: [usage]
      operationId: getApiUsage
      x-slice: c
      x-permission: api.usage.read (all) | self (own user rows without it)
      x-rate-cost: 20
      parameters:
        - {name: from, in: query, schema: {type: string, format: date-time}}
        - {name: to, in: query, schema: {type: string, format: date-time}}
        - {name: group_by, in: query, schema: {type: string, enum: [hour, endpoint, credential], default: hour}}
        - {name: credential_id, in: query, schema: {type: string, format: uuid}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/ApiUsage'}}}}}
  /openapi.json:
    get:
      tags: [spec]
      operationId: getOpenApi
      x-slice: a
      summary: Public spec (public routes only), ETag, Cache-Control 1 h
      security: []
      responses:
        '200': {description: ok, content: {application/json: {schema: {type: object}}}}
        '304': {description: not modified}
components:
  securitySchemes:
    bearer: {type: http, scheme: bearer, description: "Firebase ID token | dq_ API key | OAuth access token (dqo_)"}
    endpointSecret: {type: http, scheme: bearer, description: "incoming webhook endpoint secret"}
  parameters:
    Id: {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    First: {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
    After: {name: after, in: query, schema: {type: string}}
    IdempotencyKey: {$ref: 'common.yaml#/components/parameters/IdempotencyKey'}   # shared (D-01, D-14): Idempotency-Key, header, minLength 1, maxLength 255
  responses:
    Problem: {description: problem+json, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string, description: "OPEN string (D-14, X2/C4): cross-cutting codes are listed in conventions section 7, feature codes in section 4.1; clients tolerate unknown values. Not an enum."}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object, properties: {path: {type: string}, message: {type: string}, code: {type: string}}}}
        extensions: {type: object}
    PageInfo:
      type: object
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: [string, 'null']}, end_cursor: {type: [string, 'null']}}
    ResourceType:
      type: string
      enum: [Issue, Comment, Reaction, IssueLabel, Attachment, Project, ProjectUpdate, Document, Cycle, Customer, CustomerRequest, User, IssueSLA, OAuthApp, Release, Component, RuleRun, Member, Worklog, IssueRelation, Milestone, KbArticle]
    Webhook:
      type: object
      required: [id, name, url, resource_types, status, is_enabled, include_internal, include_restricted, version]
      properties:
        id: {type: string, format: uuid}
        name: {type: string, maxLength: 80}
        description: {type: [string, 'null']}
        url: {type: string, maxLength: 2048}
        resource_types: {type: array, minItems: 1, items: {$ref: '#/components/schemas/ResourceType'}}
        all_public_teams: {type: boolean}
        team_ids: {type: array, items: {type: string, format: uuid}}
        include_internal: {type: boolean}
        include_internal_enabled_by_id: {type: [string, 'null'], format: uuid}
        include_restricted: {type: boolean}
        include_restricted_enabled_by_id: {type: [string, 'null'], format: uuid}
        suppressed_restricted_count: {type: integer}
        restricted_enabler_lost_access: {type: boolean}
        is_enabled: {type: boolean}
        status: {type: string, enum: [active, disabled_manual, disabled_failures]}
        disabled_reason: {type: [string, 'null']}
        secret_last4: {type: string}
        secret_rotated_at: {type: string, format: date-time}
        custom_header_names: {type: array, items: {type: string}}
        timeout_ms: {type: integer, minimum: 1000, maximum: 5000}
        consecutive_failures: {type: integer}
        auto_disable_after: {type: integer}
        owner_id: {type: string, format: uuid}
        oauth_app_id: {type: [string, 'null'], format: uuid}
        last_delivery_at: {type: [string, 'null'], format: date-time}
        last_success_at: {type: [string, 'null'], format: date-time}
        last_failure_at: {type: [string, 'null'], format: date-time}
        version: {type: integer}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
        archived_at: {type: [string, 'null'], format: date-time}
    WebhookCreate:
      type: object
      required: [name, url, resource_types]
      properties:
        name: {type: string, maxLength: 80}
        description: {type: string}
        url: {type: string, maxLength: 2048}
        resource_types: {type: array, minItems: 1, items: {$ref: '#/components/schemas/ResourceType'}}
        all_public_teams: {type: boolean, default: true}
        team_ids: {type: array, items: {type: string, format: uuid}, description: "non-empty => all_public_teams=false"}
        include_internal: {type: boolean, default: false}
        include_restricted: {type: boolean, default: false}
        acknowledge_warning: {type: boolean, description: "required true when either opt-in is true"}
        custom_headers: {type: object, additionalProperties: {type: string}, maxProperties: 5}
        timeout_ms: {type: integer, minimum: 1000, maximum: 5000, default: 5000}
        oauth_app_id: {type: string, format: uuid}
    WebhookPatch:   # explicit partial schema (C4): every field optional, expected_version required; omitted = unchanged
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        name: {type: string, maxLength: 80}
        description: {type: [string, 'null']}
        url: {type: string, maxLength: 2048, description: "changing url or custom_headers clears include_internal and include_restricted (RULE-11); re-enabling needs the enabling atoms and acknowledge_warning"}
        resource_types: {type: array, minItems: 1, items: {$ref: '#/components/schemas/ResourceType'}}
        all_public_teams: {type: boolean}
        team_ids: {type: array, items: {type: string, format: uuid}}
        include_internal: {type: boolean}
        include_restricted: {type: boolean}
        acknowledge_warning: {type: boolean}
        custom_headers: {type: object, additionalProperties: {type: string}, maxProperties: 5}
        timeout_ms: {type: integer, minimum: 1000, maximum: 5000}
        is_enabled: {type: boolean}
        auto_disable_after: {type: integer, minimum: 3, maximum: 20}
    WebhookCreated:
      allOf: [{$ref: '#/components/schemas/Webhook'}, {type: object, properties: {secret: {type: string}, reveal_once: {type: boolean}}}]
    WebhookPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Webhook'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    SecretRevealed:
      type: object
      properties: {secret: {type: string}, reveal_once: {type: boolean}, previous_valid_until: {type: [string, 'null'], format: date-time}}
    Delivery:
      type: object
      properties:
        id: {type: string, format: uuid}
        webhook_id: {type: string, format: uuid}
        redacted: {type: boolean, description: "R2-S7: true on a stub row; event_id, event_type, resource_type, error and response_status are null when the row includes internal or restricted data the reader may not see; state and timestamps stay"}
        event_id: {type: [string, 'null'], format: uuid}
        event_type: {type: [string, 'null']}
        resource_type: {type: [string, 'null']}
        action: {type: string, enum: [create, update, remove, set, high_risk, breached, revoked]}
        state: {type: string, enum: [pending, delivering, succeeded, retry_scheduled, dead, canceled]}
        attempt: {type: integer}
        max_attempts: {type: integer}
        next_attempt_at: {type: [string, 'null'], format: date-time}
        is_test: {type: boolean}
        redelivery_of: {type: [string, 'null'], format: uuid}
        response_status: {type: [integer, 'null']}
        response_ms: {type: [integer, 'null']}
        error: {type: [string, 'null']}
        delivered_at: {type: [string, 'null'], format: date-time}
        created_at: {type: string, format: date-time}
    DeliveryDetail:
      allOf: [{$ref: '#/components/schemas/Delivery'}, {type: object, properties: {payload: {type: [object, 'null']}, payload_blanked: {type: boolean}, redacted: {type: boolean, description: "D-03: true when payload and response_excerpt were withheld for this reader"}, response_excerpt: {type: [string, 'null']}, attempt_log: {type: array, items: {type: object, properties: {n: {type: integer}, at: {type: string, format: date-time}, status: {type: [integer, 'null']}, ms: {type: integer}, error: {type: [string, 'null']}}}}}}]
    DeliveryPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Delivery'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    IncomingEndpointInput:
      type: object
      required: [payload_mapping]
      properties:
        payload_mapping: {type: object, description: "v:1 schema of data-model/06 4.4"}
        ip_allowlist: {type: array, items: {type: string, description: CIDR}, maxItems: 50}
        is_enabled: {type: boolean}
        rate_limit_per_min: {type: integer, minimum: 1, maximum: 600, default: 60}
        max_body_bytes: {type: integer, minimum: 1024, maximum: 1048576, default: 262144}
    IncomingEndpoint:
      allOf: [{$ref: '#/components/schemas/IncomingEndpointInput'}, {type: object, properties: {rule_id: {type: string, format: uuid}, url: {type: string}, secret_prefix: {type: string}, secret: {type: string, description: "only on first creation"}, last_received_at: {type: [string, 'null'], format: date-time}}}]
    IncomingReceipt:
      type: object
      properties: {id: {type: string, format: uuid}, created_at: {type: string, format: date-time}, webhook_id: {type: [string, 'null']}, status: {type: string}, http_status: {type: integer}, source_ip: {type: [string, 'null']}, run_id: {type: [string, 'null'], format: uuid}}
    ApiKey:
      type: object
      properties:
        id: {type: string, format: uuid}
        kind: {type: string, enum: [personal, workspace]}
        name: {type: string}
        prefix: {type: string}
        owner_user_id: {type: string, format: uuid}
        scopes: {type: array, items: {type: string, enum: [read, write, admin]}}
        team_ids: {type: array, items: {type: string, format: uuid}}
        expires_at: {type: [string, 'null'], format: date-time}
        last_used_at: {type: [string, 'null'], format: date-time}
        last_used_ip: {type: [string, 'null']}
        use_count: {type: integer}
        revoked_at: {type: [string, 'null'], format: date-time}
        created_at: {type: string, format: date-time}
    ApiKeyCreate:
      type: object
      required: [name, scopes]
      properties:
        name: {type: string, maxLength: 80}
        kind: {type: string, enum: [personal, workspace], default: personal}
        scopes: {type: array, minItems: 1, items: {type: string, enum: [read, write, admin]}}
        team_ids: {type: array, items: {type: string, format: uuid}}
        expires_at: {type: [string, 'null'], format: date-time}
        app_user: {type: object, description: "kind=workspace: existing app_user_id or new {name, role_id}", properties: {app_user_id: {type: string, format: uuid}, name: {type: string}, role_id: {type: string, format: uuid, description: "approver-only assignment; must not exceed the creator's atoms (escalation_forbidden, D-02)"}}}
    ApiKeyCreated:
      allOf: [{$ref: '#/components/schemas/ApiKey'}, {type: object, properties: {key: {type: string, description: "dq_<prefix>_<secret>, shown once"}}}]
    ApiKeyPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/ApiKey'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    OauthAppInput:
      type: object
      required: [name, redirect_uris, scopes]
      properties:
        name: {type: string, maxLength: 80}
        description: {type: string}
        developer_name: {type: string}
        logo_file_id: {type: string, format: uuid}
        redirect_uris: {type: array, minItems: 1, maxItems: 10, items: {type: string, format: uri}}
        scopes: {type: array, items: {type: string, enum: [read, write, admin, 'app:actor']}}
        is_public_client: {type: boolean, default: false}
        app_user_role_id: {type: string, format: uuid, description: "role of the app user when scopes contain app:actor; approver-only, escalation check (D-02), never above the creator"}
    OauthAppPatch:   # explicit partial schema (C4)
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        name: {type: string, maxLength: 80}
        description: {type: [string, 'null']}
        developer_name: {type: [string, 'null']}
        logo_file_id: {type: [string, 'null'], format: uuid}
        redirect_uris: {type: array, minItems: 1, maxItems: 10, items: {type: string, format: uri}}
        scopes: {type: array, items: {type: string, enum: [read, write, admin, 'app:actor']}}
        app_user_role_id: {type: string, format: uuid, description: "escalation check applies (D-02)"}
    OauthApp:
      allOf: [{$ref: '#/components/schemas/OauthAppInput'}, {type: object, properties: {id: {type: string, format: uuid}, client_id: {type: string}, status: {type: string, enum: [pending_approval, active, suspended, revoked]}, approved_by_id: {type: [string, 'null'], format: uuid}, approved_at: {type: [string, 'null'], format: date-time}, grant_count: {type: integer}, version: {type: integer}, created_at: {type: string, format: date-time}}}]
    OauthAppCreated:
      allOf: [{$ref: '#/components/schemas/OauthApp'}, {type: object, properties: {client_secret: {type: [string, 'null']}}}]
    OauthAppPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/OauthApp'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    OauthGrant:
      type: object
      properties: {id: {type: string, format: uuid}, oauth_app_id: {type: string, format: uuid}, app_name: {type: string}, actor: {type: string, enum: [user, app]}, grantor_user_id: {type: string, format: uuid}, acting_user_id: {type: string, format: uuid}, scopes: {type: array, items: {type: string}}, team_ids: {type: array, items: {type: string, format: uuid}}, last_used_at: {type: [string, 'null'], format: date-time}, created_at: {type: string, format: date-time}, revoked_at: {type: [string, 'null'], format: date-time}}
    OauthGrantPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/OauthGrant'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    AuthorizationRequest:
      type: object
      properties: {app: {$ref: '#/components/schemas/OauthApp'}, scopes: {type: array, items: {type: string}}, actor: {type: string}, workspace: {type: object, properties: {id: {type: string}, name: {type: string}}}, teams: {type: array, items: {type: object, properties: {id: {type: string}, name: {type: string}}}}, expires_at: {type: string, format: date-time}, can_approve: {type: boolean}, blocked_reason: {type: [string, 'null'], enum: [app_not_active, pending_approval, scope_not_allowed, null]}}
    TokenResponse:
      type: object
      required: [access_token, token_type, expires_in]
      properties: {access_token: {type: string}, token_type: {type: string, enum: [Bearer]}, expires_in: {type: integer, example: 3600}, refresh_token: {type: string}, scope: {type: string}, workspace_id: {type: string, format: uuid}}
    OauthError:
      type: object
      required: [error]
      properties: {error: {type: string, enum: [invalid_request, invalid_client, invalid_grant, unauthorized_client, unsupported_grant_type, invalid_scope, access_denied, server_error]}, error_description: {type: string}}
    ApiUsage:
      type: object
      properties:
        plan_multiplier: {type: number}
        limits: {type: object, properties: {requests_per_hour: {type: integer}, complexity_per_hour: {type: integer}, max_request_cost: {type: integer}}}
        current: {type: object, properties: {requests_remaining: {type: number}, complexity_remaining: {type: number}, reset_at: {type: integer, description: epoch ms}}}
        series: {type: array, items: {type: object, properties: {key: {type: string}, requests: {type: integer}, cost: {type: integer}, max_cost: {type: integer}, throttled: {type: integer}, errors: {type: integer}}}}
```

### 4.3 Response headers (all `/v1` responses)
`X-Request-Id`, `X-RateLimit-Requests-Limit|Remaining|Reset`, `X-RateLimit-Complexity-Limit|Remaining|Reset`, `X-Complexity`, and for endpoint-limited routes `X-RateLimit-Endpoint-Requests-Limit|Remaining|Reset`, `X-RateLimit-Endpoint-Name`. Reset is UTC epoch ms. 429 adds `Retry-After` (seconds).

### 4.4 Outbound request contract (what receivers see)
```
POST <url>   Content-Type: application/json; User-Agent: Draqen-Webhook
Draqen-Delivery: <uuid>            (uuidv5(webhook_id,event_id); redeliveries get a new id)
Draqen-Event: <resource type>      (e.g. Issue)
Draqen-Delivery-Attempt: <int>     (1 for the first send, 2..4 for retries; covered by the signature, X4)
Draqen-Timestamp: <integer, milliseconds since the Unix epoch, UTC>   (send time of this attempt)
Draqen-Signature: <hex hmac-sha256(secret, "<Draqen-Delivery>.<Draqen-Delivery-Attempt>.<Draqen-Timestamp>." + raw body)>
Draqen-Signature-Previous: <hex>   (only within 24 h after rotation; same signing string, previous secret)
+ custom headers (<= 5)
```
Body: `{action, type, actor{id,type,name,email,url}, created_at, data, url, updated_from, organization_id, webhook_timestamp, webhook_id}` (12 section 9). `actor.type` uses the S9 list. Success = HTTP 2xx within `timeout_ms` (<= 5000). Redirects are not followed. Response body read capped at 1 KB.

## 5. Events, notifications, webhooks, realtime

**Emitted (catalogue names):** `webhook.created|updated|deleted|enabled|disabled|auto_disabled|secret_rotated|internal_access_changed|test_sent`, addenda 06 `webhook.restricted_access_changed`, `webhook.restricted_suppressed`, `webhook_delivery.succeeded|failed|dead|redelivered`; `api_key.created|rotated|revoked|expiring|expired`; `oauth_app.created|updated|deleted|approved|revoked|suspended|secret_rotated`, `oauth_grant.authorized|revoked`, `app_user.created|updated|deleted`; `rule_endpoint.created|secret_rotated|deleted`, `webhook_in.received`; `rate_limit_override.set|removed` (06), `usage.limit_warning|reached|cleared` metric `api_requests`.
**New (addendum `F19-events.md`):** `api_key.updated`, `oauth_app.approval_requested`, `oauth_grant.reuse_detected`, `webhook.url_changed`.
**Consumed:** every event with a mapping in `events.md` 4.1 (fan-out); `oauth_app.revoked` (cancel app-owned pending deliveries); `member.removed`/`member.suspended` (revoke personal keys and user-actor grants of that user, immediate cache purge; for webhooks whose `created_by_id`, `include_internal_enabled_by_id` or `include_restricted_enabled_by_id` is that member: clear both opt-ins and, if an opt-in was set, set `is_enabled=false`, `disabled_reason='owner_removed'` and notify admins, RULE-31, R2-S7); `app_user.updated` with `is_active=false` (keys/tokens fail with `app_user_disabled`); `security_level` membership changes (re-evaluate `include_restricted_enabled_by_id`, cached); `tick-webhook-retries`, `tick-expiry`.
**Webhook models of this feature:** `OAuthApp` (`revoked` only). Webhook delivery events are never webhooked (events.md 1.x).
**Notifications:** `system_notice` on `webhook.auto_disabled` (admins + owner), `webhook_delivery.dead` (admins), `api_key.expiring|expired|revoked|rotated` (owner), `oauth_grant.reuse_detected`, `oauth_app.approval_requested`, `usage.limit_*`.
**Realtime:** SSE invalidations for `Webhook` entity (`ws` admins only), delivery log live refresh uses `GET .../deliveries` polling every 5 s while the drawer is open (no per-delivery SSE; volume).

## 6. Permissions and visibility

| Operation | Atom (scope) | Audit | Notes |
|---|---|---|---|
| list/get webhook, deliveries, samples | `webhook.read` (W,T) | none | team-scoped admin sees only hooks whose `webhook_teams` are inside their scope. **D-03 reader-side redaction:** `payload` and `response_excerpt` of a delivery are returned only if the reader holds `webhook.internal.enable` (rows with `includes_internal`) and can see the security level (rows with `includes_restricted`); otherwise `redacted: true` and both are null. The list never carries payloads. **Stub rows (R2-S7):** in `listDeliveries`, a row with `includes_internal` or `includes_restricted` that the reader may not see returns `redacted: true` with `event_id`, `event_type`, `resource_type`, `error` and `response_status` null; state, attempt and timestamps stay so retry health stays visible |
| create/edit/disable/enable/delete/test | `webhook.manage` | log | |
| `include_internal` true/false | `webhook.internal.enable` | security + `webhook.internal_access_changed` | blocked if `webhook_policy.allow_internal_optin=false` |
| `include_restricted` true | `webhook.manage` + actor must see every `security_level` (member or `security.level.override`) | security + `webhook.restricted_access_changed` | `restricted_optin_forbidden` otherwise |
| rotate secret / reveal | `webhook.secret.rotate` | security | |
| redeliver | `webhook.redeliver` | log | |
| incoming endpoint CRUD, rotate, receipts | `rule.webhook_in.manage` | security | secret never readable |
| create or rotate a key, OAuth app or client secret, consent with `actor=app` through an `api_key`, `app` or `oauth` credential | same atoms **and** `security_policy.api_key_policy.allow_key_minting_via_api` (default **false**) | security | D-02, R2-S1: otherwise `403 key_minting_disabled`; first-party session only by default (a session still rotates: a personal key by its owner, a workspace key by an approver). Create, rotate, role change and consent run the F02 escalation check (`escalation_forbidden`); for rotate the check compares the **rotator's atoms with the key's current effective atoms** |
| create a webhook or incoming secret, or rotate a webhook or incoming secret, through an `api_key`, `app` or `oauth` credential | same atoms **and** `security_policy.webhook_policy.allow_webhook_create_via_api` (default **false**) | security | R2-O6: otherwise `403 key_minting_disabled`; `allow_key_minting_via_api` no longer covers webhooks; the escalation check is kept for webhooks |
| personal key CRUD | `apikey.personal.manage` | log | owner only |
| workspace key CRUD | `apikey.workspace.manage` | security | |
| list others' keys | `apikey.read.all` | log | never secrets |
| revoke any key | `apikey.revoke.any` | security | |
| OAuth app read / manage / approve | `oauth_app.read` / `.manage` / `.approve` | none / security / security | |
| revoke any grant | `oauth_grant.revoke` | security | users may always revoke their own |
| authorize app for self | `oauth.authorize` | log | internal members only (customers/guests cannot use OAuth applications) |
| usage panel | `api.usage.read`; without it a member sees only their own user rows | none | |
| explorer | `api.explorer.use` | none | |

- **Credential layer:** a key/token never exceeds its owner (ADR-008): effective = owner permissions ∩ scope mapping (`read` < `write` < `admin`) ∩ team restriction. Admin atoms need `admin` scope.
- **Payload visibility:** section 8.3. Customer actors never appear with email unless `include_internal`.
- **Minting (R2-X2).** Create, rotate, URL change on an opted-in webhook, consent with `actor=app` and an app-user role change are **minting**: they pass the F02 escalation check where authority is conferred and the matching policy flag (`allow_key_minting_via_api` or `allow_webhook_create_via_api`) where the caller is not a first-party session. Every operation that returns a secret carries `x-mints-secret` in the contract and the lint rule of F28-U02 fails the build when one is missing the checks. Explorer tokens are denied on every `x-mints-secret` operation.
- **Escalation ceiling (D-02):** a role or scope chosen for an app user, workspace key or consent must be a subset of the actor's own atoms (F02 RULE-14 check `authz.CheckEscalation`, 403 `escalation_forbidden`); role assignment for app users is approver-only (`oauth_app.approve` or `apikey.workspace.manage` plus the check); each refusal and each success writes an `audit_log` row (actions `app_user.role_assigned` and `escalation.refused`, level security; audit actions, not catalogue events, so no addendum and the event count stays 823).
- **Tenant isolation:** token lookup by hash is global (unique) but the resolved workspace sets `app.workspace_id` before any other query; `X-Draqen-Workspace` must equal the credential workspace; a mismatch and an unknown slug answer the **same** `403 forbidden`, so the status never reveals whether another workspace exists (R2-O11; keys/OAuth tokens are single-workspace).
- **Issue security levels:** an event whose body embeds or references an issue carries `ctx.security_level_id` and is suppressed unless `include_restricted` (rule I-S1, reference closure of RULE-13).
- **Customer/guest behaviour:** no access to any endpoint of this feature (member types `internal` only); incoming webhooks run as the rule's `run_as`.

## 7. Business rules and edge cases

Webhooks
- RULE-1: **URL and SSRF protection.**
  - Create requires an `https://` URL (<= 2048 chars) unless `instance_config webhooks.allow_http`; the hostname is resolved at create **and at every send**.
  - **Allow-list, not block-list:** only **global unicast** addresses are accepted; everything else is refused (`ssrf_blocked`): private, loopback, link-local, metadata (169.254.169.254, fd00:ec2::254), carrier-grade NAT 100.64/10, multicast, reserved, unspecified, IPv4-mapped and 6to4/NAT64 forms resolved to those, documentation ranges.
  - `webhooks.allow_private_targets` is an **instance-level** flag only (default false; never a workspace or webhook setting).
  - Environment proxy variables (`HTTP(S)_PROXY`, `NO_PROXY`) are **ignored** by the sender.
  - Custom headers use a **deny list** (`Host`, `Authorization`, `Cookie`, `Content-Length`, `Transfer-Encoding`, `Connection`, `Upgrade`, `Draqen-*`, `X-Forwarded-*`, `Proxy-*`; 422 `validation_failed`). 
  - The connection dials the validated IP (no re-resolve, DNS rebinding safe); redirects are never followed.
- RULE-2: `resource_types` non-empty subset of the 22 catalogue types that are **deliverable** (a type is deliverable only when its row of the 22-type matrix of RULE-13 passes; the others are hidden from the picker, fail closed); `OAuthApp` is accepted but only emits `revoked`.
- RULE-3: `team_ids` non-empty => `all_public_teams=false`; a hook with `all_public_teams=true` skips private teams. Team admins (scope T) can only create hooks scoped to their teams. **Per-type scope table (D-03):** a team-scoped admin may subscribe only to types whose events carry a team (`Issue`, `Comment`, `Attachment`, `Worklog`, `Reaction`, `IssueRelation`, `Cycle`, `Project` of that team, `IssueLabel` of that team, `IssueSLA`); workspace-level types (`User`, `Member`, `Customer*`, `Release`, `Document` outside the team, `KbArticle`, `RuleRun`, `OAuthApp`) need workspace scope (`webhook.manage` at workspace level), else 403 `forbidden`. The table lives in `internal/webhooks/scope.go` and is tested for every type.
- RULE-4: Count of non-deleted hooks <= `webhooks.max_count` (Free 20; hard technical cap 500); else 402 `webhook_limit_reached`.
- RULE-5a (CI contract diff, Q9): a CI job diffs the header list and the signing string of this document (`Draqen-Signature` over `<Draqen-Delivery>.<Draqen-Delivery-Attempt>.<Draqen-Timestamp>.` plus the raw body) against `12-api-conventions.md` sections 7 and 8.5 and the F28 SDK verifier; any difference fails the build.
- RULE-5: Secret = 32 random bytes hex, shown once on create and rotate; stored envelope-encrypted; after rotate the previous secret signs `Draqen-Signature-Previous` for 24 h.
- RULE-6: Success = 2xx within `timeout_ms`. Failure (non-2xx, timeout, DNS, TLS, SSRF) schedules retry: after attempt 1 +1 min, after 2 +1 h, after 3 +6 h; after attempt 4 the delivery is `dead` (UI label "failed"). Test deliveries and `is_test` get `max_attempts=1`.
- RULE-7: On `dead`: `consecutive_failures += 1`; on any success reset to 0; at `auto_disable_after` (default 5, range 3..20 configurable per hook) the hook becomes `status=disabled_failures`, `is_enabled=false`, `webhook.auto_disabled` emitted, owner and admins notified. Pending deliveries of a disabled hook stay `pending` (not sent) and are `canceled` after 7 days; `enable` resumes them if younger than 24 h, else cancels (never sends day-old data silently).
- RULE-8: Fan-out is idempotent: `INSERT ... ON CONFLICT (id, created_at) DO NOTHING` with `id = uuidv5(webhook_id, event_id)` (one id seed; a second resource type of the same event adds the type to the seed, 8.2). `created_at` is the **event time**, taken from the outbox envelope and never `now()`, so a replayed message hits the same partition and the same conflict key (C8, R-F19-1).
- RULE-9: Coalescing per events.md 4.1 rule 1: events of one transaction for the same `(resource_type, entity_id)` become one delivery; precedence `remove > create > update`.
- RULE-10: Audience loss (`visibility_changed` to internal) sends `action=remove` with the last customer-safe shape; regain sends `create`.
- RULE-11: `include_internal` requires `webhook.internal.enable`, `acknowledge_warning=true`, and `webhook_policy.allow_internal_optin`; turning it **off** needs only `webhook.manage`. Both directions audited with before/after. Editing `url` or `custom_headers` emits `webhook.url_changed` always **and clears `include_internal` and `include_restricted`** (D-03, batch 15): both go back to false, the enabler columns are nulled, and re-enabling needs the enabling atoms and `acknowledge_warning` again (so a hook cannot be re-pointed at another host while keeping a previous person's opt-in). Audited with before/after.
- RULE-12: Opt-ins are **re-checked at fan-out, at every send attempt and at redeliver** (D-03, R2-S7): the internal opt-in (hook still has it, policy `allow_internal_optin` still true, and `include_internal_enabled_by_id` still holds `webhook.internal.enable`; a loss sets `webhooks.internal_enabler_lost_access=true`, mirroring the restricted flag, and never auto-disables) and the restricted opt-in; a failed check cancels the delivery (`audit_log` action `webhook.delivery_canceled_optin`, not a catalogue event). `include_restricted` requires the enabling user to see all levels at enabling time; at each fan-out `authz.CanSeeLevel(include_restricted_enabled_by_id, level)` (cached 60 s) is re-checked; if false the event is suppressed, `suppressed_restricted_count++`, `restricted_enabler_lost_access=true` shown as a warning (never auto-disables). Hourly `webhook.restricted_suppressed` aggregate.
- RULE-13: **Reference closure (R2-S2).** (DEC-3, Q9: the primary entity of an event is `outbox.entity_id`, copied to `webhook_deliveries.entity_id` (`data-model/06` 4.3), so erasure by entity and the closure computation use one column; `data-model/06` section 4 says "F19 normative".) `eventproj` computes, for every event, the set of issue ids that the body embeds or references (`refs.issue_ids`), resolves the strictest level among them and writes it into the envelope as `ctx.security_level_id` (`ctx.refs_security_level_ids[]` when several), so the I-S1 suppression covers every type with no per-type code (comments, attachments, worklogs, relations, `IssueSLA`, `CustomerRequest`, `RuleRun`, `Reaction`, `ProjectUpdate`, `Cycle`, `Project` and the rest). **Fail closed:** a type not in the 22-type test matrix (each type with the cases: references no issue, one restricted issue, one visible issue, several mixed; with and without `include_restricted`) is not deliverable and is hidden from the `resource_types` picker until its row passes. Class B types that never reference an issue (`User`, `Member`, `Release`, `Component`, `KbArticle`) pass trivially. A level change affects only future events. **Erasure (D-03, F22 hook `webhooks.erase_subject`):** a GDPR erasure or tombstone of an entity deletes or crypto-shreds the stored payloads that contain it: the shared payload object found by `event_id` and entity id (`webhook_event_payloads`, R2-O7) is **crypto-shredded once** (`payload_enc` and the S3 object blanked, hash kept, `payload_blanked = true` on the shared row and its deliveries) in the same transaction as the tombstone.
- RULE-14: Redeliver allowed for deliveries in `succeeded|dead|canceled` younger than the retention window (30 d). Creates a new delivery row (`redelivery_of`, new id per R-F19-1), same body with a fresh `webhook_timestamp`, re-signed with the current secret, re-checked against the **current** opt-ins (a payload containing internal/restricted data is refused with 409 `delivery_not_redeliverable` if the hook no longer has the opt-in, **or if the person asking to redeliver lacks the atoms and level access the payload was projected under** (`includes_internal` / `includes_restricted`, D-03)). 410 `payload_unavailable` if blanked or in S3 and expired. Redeliveries are single attempt chain with normal retries but never count toward `consecutive_failures`.
- RULE-15: Test event: synchronous single attempt (timeout 5 s) to the hook's URL with a sample body from `samples` for the chosen (or first) resource type, `action=create`, `data` from fixtures labelled `"test": true` at top level of `data`, `is_test=true`; works on disabled hooks; limited to 10 per hook per minute; never audit-noisy (`webhook.test_sent` only).
- RULE-16: Oversize body: payload > 256 KB goes to S3 (`payload_s3_key`); > 1 MB is truncated by dropping `data.description`/`content` to `null` with `data._truncated: true` (receivers fetch by `url`).
- RULE-17: Deleted/archived entities send `remove` with the last snapshot; the hook never receives data after hook deletion (queued deliveries `canceled`).
- RULE-18: Import/sync `suppress: ["webhooks"]` events are skipped.
- RULE-19: Delivery log retention 90 d, fixed (class M, `data-model/06` 14.1; not workspace-configurable; no early blanking of succeeded payloads, so no `webhook_payload_days`; owner decision R1, batch 55, provisional until counsel review). **Stored payloads are encrypted** (`webhook_event_payloads.payload_enc`, AES-256-GCM envelope, D-03; the AAD binds `workspace_id` and the shared payload id, which plays the role of the delivery id because one object serves many deliveries) and erasure follows RULE-13.

Incoming webhooks
- RULE-20: Bearer secret compared constant-time against `secret_hash` or `previous_secret_hash` (24 h window). Check order (D-15, A14, batch 15): **per-IP limiter first, before any lookup** (429 `ratelimited`, keyed by IP and by sha256 of the path id), then endpoint lookup, IP allow-list, secret check, all of which end in one **uniform 401** (the `Draqen-Rule-State: paused` header of RULE-22 appears only after authentication) with the same body, headers and timing class (`unauthenticated`): unknown rule, disabled rule, wrong IP and wrong secret are indistinguishable (the specific reason goes only to the receipt log and metrics). After authentication: per-endpoint limit (429), body size (413), JSON parse (400 `invalid_payload`), idempotency, mapping, run. Optional HMAC mode (D-15 rec): an endpoint may require `Draqen-Signature` over the raw body in addition to the Bearer secret (header `Draqen-Timestamp`, integer milliseconds since the Unix epoch, within 5 minutes); default is Bearer only; HMAC mode is a later unit and not a launch dependency.
- RULE-21: Same `Webhook-Id` within 24 h returns 202 `duplicate: true`, no second run. No `Webhook-Id` => a hash of the body is used (dedupe window 60 s). The IP limiter of RULE-20 runs before the lookup so that guessing rule ids is rate limited per IP.
- RULE-22: A disabled rule or rule paused (`plan_limit`) still records a receipt (`accepted`, no run, `run_id=null`) and returns 202 with header `Draqen-Rule-State: paused` (only reachable after authentication, RULE-20).

API keys
- RULE-23: Format `dq_<8-char prefix>_<43 char base64url>`; >= 256 bits random; hash `sha256(full key)`; shown once; `prefix` displayed. Lookup cache 30 s; revoke purges local cache and publishes invalidation (max stale 30 s on other instances).
- RULE-24: Scopes must be within `security_policy.api_key_policy.allowed_scopes`; `require_expiry` => `expires_at` mandatory; `expires_at <= now + max_expiry_days`; violations 422 `key_policy_violation`.
- RULE-25: Personal key: owner = creator; `personal_keys_enabled=false` blocks creation (existing keys keep working until expiry/revoke). Workspace key: owner must be an app user; creating with `app_user.name` creates the app user (users.kind='app', member row, role chosen, never a seat). **D-02, R2-S1, R2-O6:** the chosen `role_id` must pass the F02 escalation check (never above the creator's atoms, `escalation_forbidden`), role assignment is approver-only, and an `api_key`, `app` or `oauth` credential cannot **create or rotate** keys, apps, client secrets or consents unless `allow_key_minting_via_api` is true (default false; admin keys cannot mint keys, and a key cannot rotate itself while the policy is off). Creating or rotating a webhook or incoming secret by those credentials is governed by the separate `allow_webhook_create_via_api` (default false).
- RULE-26: Team restriction `team_ids` must be teams the owner can access (`team_restriction_exceeds_owner` otherwise); resulting permissions = owner ∩ scope ∩ teams. Requests for resources outside return 404 (not 403) for issues, 403 for list filters on a forbidden team.
- RULE-27: Limit per user `api_keys.max_per_user` counts non-revoked, non-expired personal keys.
- RULE-28: **Rotate is minting (R2-S1).** Rotate = create new key (same name/scopes/teams, `rotated_from_id`), set old `expires_at = min(old.expires_at, now + grace_hours)` (0 = revoke immediately, max 24). It runs the escalation check of RULE-25 against the key's **current effective atoms** (role of the app user, scope, teams), not those of the creator long ago, and the minting policy for `api_key`, `app` and `oauth` credentials. The new key gets `created_by_id` = the rotator; the old key gets `revoked_by_id` at grace end. Audit rows `api_key.rotated` and `escalation.refused`.
- RULE-29: `last_used_at/ip/use_count` are not written inline: in-memory map flushed every 60 s (and on shutdown) with one `UPDATE ... FROM unnest(...)`; `use_count` approximate; `GREATEST(last_used_at, new)`. **Serverless (D-11):** the map sits behind the `UsageSink` interface; the Lambda profile writes per request into a persisted counter (one small upsert per credential per minute bucket, `INSERT ... ON CONFLICT DO UPDATE`), the container profile keeps the in-memory batcher; both flush on shutdown.
- RULE-30: Warnings at 7 days (`api_key.expiring`) and at expiry (`api_key.expired`) via `tick-expiry`; revoked/expired rows kept 1 year.
- RULE-31: An owner who is removed/suspended/deactivated invalidates all their keys (`app_user_disabled`, `member_suspended`) on the next request (cache <= 30 s). **Webhooks (R2-S7):** on `member.removed` and `member.suspended`, every webhook whose `created_by_id`, `include_internal_enabled_by_id` or `include_restricted_enabled_by_id` is that member gets both opt-ins cleared; if an opt-in was set, the webhook is also disabled (`is_enabled=false`, `disabled_reason='owner_removed'`) and admins get a `system_notice`.

OAuth
- RULE-32: Redirect URIs exact match (https; `http://localhost`, `127.0.0.1`, `[::1]` any port allowed); no wildcards; fragments refused; <= 10 per app.
- RULE-33: PKCE `S256` required for every client (public and confidential); `plain` refused. Code TTL 60 s, single use (`consumed_at`); reuse of a consumed code revokes tokens issued from it.
- RULE-34: Requested scopes must be a subset of `oauth_apps.scopes`; `app:actor` => `actor=app` mandatory and only `oauth_app.manage` holders **who also pass the F02 escalation check against the app user's role** may consent (D-02: `escalation_forbidden` otherwise), app acts as its `app_user`; otherwise `actor=user` and the token acts as the grantor (`actor_type='app'`, `on_behalf_of=grantor`). Effective permission for user-actor tokens = grantor's permissions ∩ scopes ∩ team restriction; for app-actor = app user's role ∩ scopes.
- RULE-35: Authorization blocked while `status<>'active'` and `oauth_policy.require_admin_approval` (`blocked_reason=pending_approval`). Admin-created apps by holders of `oauth_app.approve` are `active` immediately; others `pending_approval` + `oauth_app.approval_requested`. Third-party management UI/approve requires entitlement `third_party_apps` (Free: apps are created active, no approval list; **D-02: a Free app that asks for `app:actor` or `admin` scope is not auto-activated and stays `pending_approval` until an approver activates it**). **First-party clients (`dqc_cli`, `dqc_mcp`, D-04):** they are **not** auto-approved; the consent screen is shown, remembered per (client, workspace, audience, scope set) and asked again when the scope set grows (R2-S5), default scope `read`, write needs an explicit consent, and `client_id` plus the audience are recorded on the grant.
- RULE-36: Access token `dqo_<random>` 1 h; refresh token `dqr_<random>` 90 days sliding. Refresh rotates: old refresh `revoked_at`+`rotated_to_id`; presenting a rotated one revokes the whole grant, emits `oauth_grant.reuse_detected`. **No grace (R2-O4):** presenting a refresh token that was already rotated revokes the whole grant (reuse detection). Clients must persist the new refresh token before returning from the refresh call (F28 oauth helper).
- RULE-37: `client_credentials` only for confidential clients with an active `actor='app'` grant created by an admin consent; token acts as the app user; no refresh token. The token carries the grant's audience; the consent carried the escalation check of RULE-34 (D-02); the app user's role is re-checked against the grantor at token issue (a demoted grantor does not leave a stronger app).
- RULE-38: Client secret reveal-once; rotation invalidates the old secret immediately and emits `oauth_app.secret_rotated`; public clients have none.
- RULE-39: App `suspended`: all tokens refused with 403 `app_not_active`, grants kept; `revoked` terminal: all grants and tokens revoked, `oauth_app.revoked` emitted and delivered to subscribed webhooks as `OAuthApp/revoked` (including app-owned webhooks, delivered once, then app hooks disabled).
- RULE-40: User may revoke their own grants anytime; admin may revoke any; revocation purges token cache within 30 s.
- RULE-41: `workspace` param required when the user has several workspaces; consent page lists the workspace name and teams checklist (empty = all teams).
- RULE-42: Consent request id is an **opaque random id** (only its hash is stored in `oauth_auth_requests`, 10 minutes, single use) that binds all authorize parameters **and the first-party session that loads the consent page** (B4, D-01); approve from another session is refused (403 `forbidden`). The request is not kept in `idempotency_keys`. Consent is stored per workspace and audience (`oauth_grants.audience`, D-04); an `/mcp` token is refused on `/v1` and the reverse (`key_audience_mismatch`).

Rate limits
- RULE-43: **Launch dimensions (R2-X6):** F19c enforces `requests` and `endpoint`; `complexity` runs in shadow mode (counted and reported, not enforced). A **workspace aggregate bucket** caps all credentials of one workspace together (subject kind `workspace_aggregate` in `rate_limit_buckets`, data-model 06 13.8); app users do not multiply the quota. Defaults (`instance_config api.rate_limits`; Linear-derived numbers are UNVERIFIED): API key 2,500 req/h and 3,000,000 cost/h per user (all that user's keys share); OAuth 5,000 req/h and 2,000,000 cost/h per (app, acting user); unauthenticated 600 req/h and 100,000 cost/h per IP; max single request cost 10,000; first-party UI bucket `ui`: 20,000 req/h (not itemised). All multiplied by `api.rate_multiplier` (Free 1, Pro 1, Plus 2, Enterprise 5, Internal 10); `rate_limit_overrides` win (kind `workspace` multiplier, `user`, `oauth_app`, `api_key`).
- RULE-44: Leaky bucket per section 8.4; a request whose declared cost exceeds 10,000 is rejected 429 `cost_exceeded` before execution; 429 sets `Retry-After = ceil(time until level <= capacity - cost)` and all headers.
- RULE-45: (scope of the cap, C9: it matters for endpoints that accept `include`; F19's own list endpoints take none, see 4.1.) Cost = 1 per object returned + 0.1 per scalar + include multiplier (default 50 children per relation) **applied per parent object** (X7: a request with `first=250` and a to-many include computes 250 x (1 + 2 + 50) = 13,250 and is rejected); declared cost computed from `first`/`include` before the query, `Settle` corrects to actual (refund when lower). Writes cost 5 + 0.1 per field by default; F21 endpoints override this to 2 (X6, owner-approved Dec 5 2026, batch 44). **Declared costs only (R2-X6)** for `/v1/sync`, SSE, `POST /v1/issues/query` and `?count=true`: no settle-and-refund for them, so they write no shared state per request; SSE auth uses a short-lived ticket or a fetch stream, not a query token.
- RULE-46: Endpoint limits (config `api.endpoint_limits`, per credential per hour, x multiplier): `POST /v1/oauth/token` 120 per client+IP, `POST /v1/issues/batch-update` 300, `POST /v1/issues/query` 1,200, `POST /v1/webhooks/{id}/test` 600, `POST /v1/files/presign` 1,200. Proposed values, tunable.
- RULE-47: (D-11 and R2-X6: tiered limiter behind the `Limiter` interface, see 8.4.) Failures of the limiter store (DB down) fail open for authenticated user traffic for <= 60 s with a metric, then fail closed to 50 % of limits; unauthenticated traffic fails closed.
- RULE-48: Usage metered: `usage_counters` `api_requests`, `api_cost`; limit events only for `api_requests` when a plan limit exists.

OpenAPI / explorer
- RULE-49: `GET /v1/openapi.json` serves the bundled public spec (routes tagged `x-internal: true` and instance-admin routes removed at build); ETag = sha256 of body; `Cache-Control: public, max-age=3600`; includes `info.version` = API date version and `servers`. Same file is published to the docs site and used to generate SDKs (JS/Python/Go).
- RULE-50: Explorer at `/explorer` (Scalar, version-pinned, self-hosted from the app bundle with a CSP, no CDN) requires a signed-in first-party session and `api.explorer.use`; in prod it is never served unauthenticated (302 to login); "Try it" uses a **short-lived scoped explorer token** (D-06: `api_keys.kind='explorer'`, <= 15 min, `read` by default, `write` after the explorer guard toggle, tied to the session) and **never the session token**; rate-limit bucket is chosen by the credential type (`explorer`), not by a client header; disabled in on-prem when `explorer.enabled=false`.
- RULE-51: Contract test: every path in `contract/*.yaml` is served and every handler is in the spec (CI gate).

i18n keys for errors: `webhook.url.ssrf_blocked`, `webhook.url.not_https`, `webhook.limit_reached`, `webhook.optin.internal_forbidden`, `webhook.optin.restricted_forbidden`, `webhook.delivery.not_redeliverable`, `webhook.delivery.payload_unavailable`, `apikey.policy.scope_not_allowed`, `apikey.policy.expiry_required`, `apikey.policy.expiry_too_long`, `apikey.limit_reached`, `oauth.app_not_active`, `oauth.redirect_mismatch`, `ratelimit.exceeded`, `ratelimit.cost_exceeded`.

## 8. Backend design

### 8.1 Package layout (`draqen-api`)
```
internal/webhooks/
  handler_list.go handler_create.go handler_get.go handler_patch.go handler_delete.go
  handler_enable.go handler_rotate.go handler_test.go handler_deliveries.go handler_redeliver.go handler_samples.go
  service.go          // Create/Update/Delete + opt-in rules (<=80 lines each file)
  optin.go            // include_internal / include_restricted checks
  fanout.go           // consumer: event -> deliveries
  match.go            // subscription matching (types, team, suppress)
  project.go          // calls eventproj, builds Body
  sign.go             // HMAC, headers
  sender.go           // HTTP client, SSRF dialer
  ssrf.go             // IP range checks, dialer control func
  worker.go           // claim + attempt + state transitions
  retry.go            // schedule table, auto-disable
  samples.go          // static samples embedded (embed.FS)
  store.go            // sqlc queries
internal/incomingwh/  handler_receive.go endpoint.go mapping.go receipts.go handler_manage.go
internal/apikeys/     handler_*.go service.go keygen.go authenticator.go usage_flush.go policy.go expiry_job.go
internal/oauth/       handler_authorize.go handler_consent.go handler_token.go handler_revoke.go handler_apps.go handler_grants.go
                      service.go pkce.go codes.go tokens.go refresh.go actor.go approval.go discovery.go
internal/ratelimit/   middleware.go limiter.go bucket.go cost.go config.go headers.go batcher.go usage_handler.go usage_store.go
internal/openapi/     handler.go embed.go (spec bundled at build) explorer.go
```

### 8.2 Fan-out (`dq-events-webhooks`)
```text
FanOut(ev):
  if 'webhooks' in ev.suppress or ev.type startswith 'webhook_delivery.' -> return
  maps = eventproj.WebhookMappings(ev)            // [(resource_type, action, entity_id)] per events.md 4.1; coalesced per tx
  hooks = cache.HooksFor(ws)                       // enabled, not deleted, 15 s cache + invalidation on webhook.* events
  for each m in maps, h in hooks where m.resource_type in h.resource_types:
     if !teamMatch(h, ev.scope.team_ids): continue
     lvl = strictest(ev.ctx.security_level_id, eventproj.RefLevels(ev), updated_from.security_level_id)   // R2-S2 reference closure
     if lvl != nil:
         if !h.include_restricted: h.suppressedCounter++ ; continue
         if !authz.CanSeeLevel(h.include_restricted_enabled_by_id, lvl): h.suppressedCounter++; markLostAccess(h); continue
     aud = h.include_internal ? InternalFull : CustomerSafe     // Class B is full only for types that reference no issue (8.3); I8
     body = eventproj.Project(ev, m, aud)                         // single projection function
     if body.Skip(): continue                                     // e.g. internal comment for customer-safe
     id = uuidv5(h.id, ev.id [+ m.resource_type if one event maps to several types])
     INSERT webhook_deliveries (...state='pending', next_attempt_at=now()) ON CONFLICT DO NOTHING
     enqueue SQS dq-events-webhooks-send {id, created_at}
```
Counters flush: `suppressed_restricted_count` buffered, one UPDATE per hook per minute; hourly job emits `webhook.restricted_suppressed`.

**D-18 (batch 15), R2-O7: one projected body per event and audience, stored once.** The fan-out calls `eventproj.Project` once per (event, audience, restricted flag) and writes **one** encrypted row in `webhook_event_payloads` (`payload_enc`, `includes_internal`, `includes_restricted`, AAD = `workspace_id` and the payload id); every delivery row of that audience references it (`payload_ref`) and carries only its own `webhook_timestamp` and `webhook_id`, merged into the JSON at send time in a fixed field order so the body stays byte-identical across retries (D-F19-5). **Queue-only dispatch:** a single SQS queue (`dq-events-webhooks-send`) carries `{id, created_at}` and is the only dispatch path; the database sweep (every 5 minutes, `tick-webhook-retries`) is reconciliation for lost messages only, and disabled hooks are removed from the sweep.

Delivery uniqueness note: when one event maps to several resource types for one hook (rare: `issue.updated` also `Attachment`) the delivery id seed adds the resource type.

### 8.3 Payload visibility projection
| Resource class | `include_internal=false` | `include_internal=true` |
|---|---|---|
| A: Issue, Comment, Attachment, Worklog, Reaction, IssueRelation (always reference an issue) | customer-visible fields only (`field.<key>.view` with customer_visible), internal comments/attachments skipped, no customer emails, security-level fields omitted | full internal shape |
| B: Project, ProjectUpdate, Document, Cycle, Release, Component, Milestone, Customer*, IssueLabel, IssueSLA, RuleRun, User, Member, KbArticle (published only), OAuthApp | full, except permission-gated fields (`customer.financial.read`, secrets, customer emails) | full incl. gated fields |
`include_restricted` is orthogonal (admits events of restricted issues; projection still follows `include_internal`). **Reference closure (R2-S2):** Class B is not delivered "full" without an entity-level filter: `IssueSLA`, `RuleRun`, `Cycle`, `Project`, `ProjectUpdate` and any other B type whose body references an issue pass through the same suppression (RULE-13); only types that reference no issue (`User`, `Member`, `Release`, `Component`, `KbArticle`) skip it.

### 8.4 Limiter
```go
func (l *limiter) Admit(ctx, s Subject, ep string, declared float64) (Decision, error) {
  caps := l.config.Capacity(s, ws.planMultiplier, overrides)   // requests, complexity, endpoint
  local := l.batcher.Local(s)                                  // per-instance copy
  for _, dim := range [requests(cost=1), complexity(cost=declared), endpoint(cost=1)] {
     lvl := max(0, local.level[dim] - caps[dim]/3600*dt) + dim.cost
     if lvl > caps[dim] { return deny(dim, retryAfter=(lvl-caps[dim])/leak) }
     local.level[dim] = lvl
  }
  l.batcher.Add(deltas)  // flush every 1 s or 25 requests: INSERT ... ON CONFLICT merge from 06 13.8; merged level returned refreshes local
  return allow(headers)
}
```
**Persistence and tiers (D-11, R2-X6; every number is measure-first, spike S8 re-run):** `l.batcher` is an interface (`BucketStore`). (1) **Edge limits** (CDN or gateway rate rules; availability per deployment target is UNVERIFIED) cover unauthenticated and pre-auth traffic, so garbage keys never cost a database lookup. (2) **In-container lease** serves authenticated traffic: a container leases a slice of the bucket and spends it locally. (3) The **exact persisted leaky bucket** (one `INSERT ... ON CONFLICT` merge, `draqen_system` pool) is used only for API-key and OAuth traffic. (4) A **workspace aggregate bucket** (subject kind `workspace_aggregate`) caps the total of a workspace. No behaviour above depends on the choice of tier; the container profile may batch in memory (flush 1 s or 25 requests). `Settle` (include-bearing list endpoints only, not `/v1/sync`, SSE, query or count) applies `actual - declared` to the complexity bucket (refunds allowed, floor 0) and adds one `api_usage_hourly` increment in memory (flushed with the bucket batch: `INSERT ... ON CONFLICT (workspace_id, hour, credential_kind, credential_id, endpoint) DO UPDATE SET requests = requests + EXCLUDED.requests, cost = cost + EXCLUDED.cost, max_cost = GREATEST(...), throttled=..., errors=...`).

Subject resolution: api key -> `user`/`app_user` (owner); OAuth -> `oauth_app` with `subject_id = <app_id>:<acting_user_id>`; no credential -> `ip` (from `X-Forwarded-For` trusted hop only); first-party Firebase session -> `ui`. Middleware order: `request-id -> body-cap(1 MB) -> authenticate -> workspace resolve -> ratelimit -> handler -> settle`. Unauthenticated bucket applies before auth for endpoints that are anonymous (`/oauth/token`, `/webhooks/in/*` use their own limiter).

### 8.5 Worker, retries, claim SQL
```sql
-- claim (SYS pool; `ClaimDue()` is the one named, narrowly typed exception, returns ids only, R2-O7; SQS message wakes immediately, the 5 minute sweep only reconciles lost messages)
UPDATE webhook_deliveries d SET state='delivering', claimed_by=$1, claimed_until=now()+interval '30 seconds'
WHERE (d.id, d.created_at) IN (
  SELECT id, created_at FROM webhook_deliveries
  WHERE state IN ('pending','retry_scheduled') AND next_attempt_at <= now()
    AND (claimed_until IS NULL OR claimed_until < now())
  ORDER BY next_attempt_at LIMIT 100 FOR UPDATE SKIP LOCKED)
RETURNING d.id, d.created_at, d.workspace_id;
```
The payload (`webhook_event_payloads` through `payload_ref`) and the webhook secret are loaded **inside `WorkspaceTx`** (8.6) after the claim, with the AAD `workspace_id` and payload id; the D-09 cross-workspace test therefore targets the loading step.
(index `(next_attempt_at) WHERE state IN ('pending','retry_scheduled')`). Attempt:
```text
Deliver(d): h = load webhook (disabled? -> state stays pending / canceled per RULE-7)
  re-check restricted/internal opt-in (enabler still holds the atom) unless d.is_test;   // revoked opt-in => cancel delivery, audit
  per-hook circuit breaker (open after repeated connection failures: skip and reschedule) and per-tenant fairness (S10), F19-09
  secret = decrypt; body = decrypt(shared payload via d.payload_ref); body.webhook_timestamp = projection time set at fan-out, unchanged on every retry (D-F19-5, matches the paragraph below; the header `Draqen-Timestamp` is the per-attempt send time)
  POST via ssrfDialer; read <=1 KB
  ok(2xx): state=succeeded, delivered_at, reset consecutive_failures
  else: attempt++ ; if attempt<max: state=retry_scheduled; next_attempt_at = now()+[1m,1h,6h][attempt-1]
        else: state=dead, next=null, h.consecutive_failures++, maybe auto_disable (same tx, emit webhook.auto_disabled via outbox)
```
Draqen-Timestamp header is always the current send time; `body.webhook_timestamp` is the original event projection time and stays byte-identical across retries (D-F19-5). `Draqen-Delivery-Attempt` carries the attempt number (X4) and, with the delivery id and the timestamp, is covered by `Draqen-Signature`, so the signature differs per attempt while the body does not. Receivers verify the signature over the signing string, apply the 60 s replay window to `Draqen-Timestamp` for every attempt (it is fresh per attempt), dedupe processing on `Draqen-Delivery`, and may use `Draqen-Delivery` + attempt to detect a replayed attempt (same pair seen twice = replay, drop). Redeliveries get a new delivery id and start at attempt 1.

Verification example (Node): `const base = `${h['draqen-delivery']}.${h['draqen-delivery-attempt']}.${h['draqen-timestamp']}.`; const mac = crypto.createHmac('sha256', secret).update(base).update(rawBody).digest('hex');` then `timingSafeEqual` with `draqen-signature`. Python: `hmac.new(secret, base.encode()+raw, 'sha256').hexdigest()`. Go: `mac := hmac.New(sha256.New, secret); mac.Write([]byte(base)); mac.Write(raw)`.

### 8.6 Key and token authentication
```text
Authenticate(raw): 
  if hasPrefix("dq_"): h=sha256(raw); row=cache.get(h) or SELECT ... FROM api_keys WHERE key_hash=$1 (SECURITY DEFINER fn sets workspace)
     reject: revoked_at != nil | expires_at<now | owner not active member | app_user.is_active=false
     teams = api_key_teams; cred = Credential{Kind:"api_key", ActorType:"api_key", ...}
     usageBatch.Touch(row.id, ip)
  elif hasPrefix("dqo_"): row = oauth_tokens by token_hash kind=access, not revoked/expired; grant not revoked; app.status=active;
     cred = {Kind:"oauth", ActorType:"app", OnBehalfOf: grantor if actor=user, ActingUser: acting_user_id}
  else firebase ID token (ADR-006)
```
Hot SQL: `SELECT ... FROM api_keys WHERE key_hash = $1` (unique index, p95 < 3 ms uncached).

**`WorkspaceTx` wrapper (D-09, A12):** code that runs on the `draqen_system` pool (the limiter, the delivery worker, the fan-out, key-usage flush, `oauth.purge`) must not issue free-form SQL: every query that touches a tenant table goes through `platform.WorkspaceTx(ctx, ws, fn)`, which opens a transaction on the system pool, sets `app.workspace_id`, and exposes only typed repositories; a lint rule bans `pool.Query` on tenant tables in these packages, and section 11 has a cross-workspace test per worker (a claim for workspace A can never read or write a row of B).

### 8.7 OAuth flows
```text
GET /oauth/authorize: validate client (client_id->workspace via SECURITY DEFINER), redirect_uri exact, scopes, PKCE params,
   store request in `oauth_auth_requests` (opaque random id, only its sha256 stored, TTL 10 min, params, audience; D-01/D-04) -> 302 /oauth/consent?request=<id>; the consent page load binds `session_id` (first load wins); a different session cannot decide
POST decision approve: check session_id = request.session_id and not consumed; run the F02 escalation check for scopes and, for actor=app, the app user's role (D-02); create oauth_auth_codes(code_hash, ..., audience, expires_at=now()+60s), upsert oauth_grants (unique partial index incl. audience), mark request consumed, emit oauth_grant.authorized
   -> redirect_to = redirect_uri?code=...&state=...
POST /oauth/token authorization_code: lookup code_hash, check not consumed/expired, redirect_uri equal, S256(verifier)==challenge, client auth (secret or public),
   mark consumed (UPDATE ... WHERE consumed_at IS NULL RETURNING), issue access+refresh (hash stored)
refresh_token: lock row FOR UPDATE; if revoked & rotated_to_id != null -> reuse path: revoke the grant, emit oauth_grant.reuse_detected (RULE-36, no grace); else rotate in one tx
client_credentials: require actor='app' grant; token for app user
```
Discovery doc at `/.well-known/oauth-authorization-server` (issuer, endpoints, `code_challenge_methods_supported:["S256"]`, `grant_types_supported`).

### 8.8 Jobs
`tick-webhook-retries` (5 min reconciliation sweep for lost queue messages, R2-O7), `webhooks.suppressed_aggregate` (hourly), `webhooks.cancel_stale` (daily: pending of disabled hooks > 7 d), `identity.api_key_expiry_warning` (daily, 01), `apikeys.flush_usage` (in-process 60 s), `oauth.purge` (daily: codes > 1 d, consent requests > 1 d after expiry, expired tokens > 30 d; explorer keys hourly), `ratelimit.purge_idle` (hourly buckets idle > 2 h), `ratelimit.flush_usage` (in-process 1 s).

### 8.9 Transactions and outbox
Create/patch/rotate/delete webhook, key create/rotate/revoke, app create/approve/revoke, grant create/revoke: business change + `outbox` rows + `audit_log` (when AU) in one tx. Delivery state transitions are single-row UPDATEs without outbox (high volume) except `dead` and `auto_disable` which write outbox in the same tx.

## 9. UI design

Feature folders: `src/features/admin-webhooks/`, `src/features/admin-api-keys/`, `src/features/admin-oauth/`, `src/features/api-usage/`, `src/features/oauth-consent/`, personal parts in `src/features/preferences/api-keys/` and `connected-apps/`.

### 9.1 Pages and components
| Component | Props / state | States |
|---|---|---|
| `WebhooksPage` | list (virtualised), filters status/team | loading skeleton, empty ("No webhooks" + docs link + CTA), error retry, forbidden (explains `webhook.read`), plan-limit banner, offline (read-only, cached) |
| `WebhookForm` (drawer) | `webhook?`, `onSaved` | fields: name, URL (live SSRF/https hint), resource-type multiselect grouped (Work, Planning, Customers, Admin), team scope radio (All public teams / Selected teams), `IncludeInternalToggle`, `IncludeRestrictedToggle`, custom headers (<=5), timeout, auto-disable threshold; `SecretRevealDialog` after create |
| `IncludeInternalToggle` | disabled with tooltip unless `webhook.internal.enable`; opens `OptInWarningDialog` (list of what is exposed, checkbox "I understand", audited note) | |
| `IncludeRestrictedToggle` | lists levels; disabled unless user sees all levels; warning dialog; shows `restricted_enabler_lost_access` banner | |
| `WebhookDetail` | tabs: Overview (status chip, secret last4, rotate, enable/disable, test button), Deliveries, Samples | |
| `DeliveryLog` | keyset list (50/page), filters (failed only, resource type, state), row: time, event, type/action, state chip, attempts n/4, status code, latency; `DeliveryDrawer`: request headers (signature masked), payload (JSON viewer, copy), attempt timeline, response excerpt, `Redeliver` button (disabled with reason per RULE-14) | |
| `AutoDisableBanner` | shows consecutive failures, last error, one-click Re-enable | |
| `TestEventButton` | resource type select, inline result (status, ms, excerpt) | |
| `ApiKeysAdminPage` | tabs Personal (mine) / Workspace / All (needs `apikey.read.all`); table: name, prefix, owner, scopes, teams, expires, last used, created; actions rotate / revoke | |
| `ApiKeyForm` | name, scopes (radio read/write/admin limited by policy), teams, expiry (preset 30/90/365 d/custom; required per policy), workspace key: app user picker/create; `KeyRevealDialog` (copy, "shown once", download .txt disabled) | |
| `OauthAppsPage` | tabs Apps / Pending approval (needs `oauth_app.approve`, entitlement `third_party_apps`) / Grants; app row: name, status chip, grants count | |
| `OauthAppForm` | name, developer, logo upload, redirect URIs list, scopes, public client toggle, actor mode (user / app with role picker), webhook section (uses `WebhookForm` with `oauth_app_id`), client id (copy), secret reveal/rotate, Suspend, Revoke (type app name to confirm) | |
| `ConnectedApps` (preferences) | my grants with scopes, last used, Revoke | |
| `ApiUsagePanel` | plan multiplier chip, gauges (requests/cost remaining this hour from `current`), area chart (24 h / 7 d, `group_by=hour`), table top endpoints, by credential, throttled count; guidance text ("use webhooks instead of polling...") | |
| `OauthConsentPage` (route `/oauth/consent`) | loads `GET /oauth/authorization-requests/{id}`; app logo/name/developer, workspace, scopes in plain language, actor explanation, team checklist, Authorize / Cancel; blocked states (not active, pending approval -> "ask admin"), forbidden for customers | |
| `ExplorerGate` | route `/explorer`; requires session and `api.explorer.use`; else 403 page with request-access link | |

### 9.2 Sync store, indexes, mutations
Admin pages are server-state (not in the offline sync store; ADR-012: admin surfaces are online-only, cached read via query cache 60 s). Entities: `Webhook` list (SSE invalidation), `ApiKey` (own list), `OauthApp`. Local index: none. Mutations: toggle enable/disable and revoke are optimistic with rollback toast; create/rotate/redeliver are pessimistic (secrets and server ids). `expected_version` sent on PATCH; 409 shows "changed by someone else" with reload. Secrets live only in dialog state, cleared on close, never in cache/persistence (disable devtools/query-persist for those mutations).

### 9.3 Shortcuts (`08-keyboard-shortcuts.md`)
Use command-menu actions only (no new global keys): "Go to Webhooks / API keys / Applications / API usage" (`g` then `i` family if present, else command menu), `Esc` closes drawers/dialogs, `Enter` submits forms, `Cmd+C` copy in reveal dialogs via explicit copy button with focus.

### 9.4 i18n (`admin.integrations.*`)
`webhooks.title`, `webhooks.empty`, `webhooks.create`, `webhooks.url.hint`, `webhooks.resource_types`, `webhooks.team_scope.all_public|selected`, `webhooks.internal.title|warning|ack`, `webhooks.restricted.title|warning|enabler_lost_access`, `webhooks.secret.reveal_once|rotate|previous_valid`, `webhooks.status.active|disabled_manual|disabled_failures`, `webhooks.auto_disabled.banner`, `webhooks.test.run|result`, `webhooks.minting.disabled` (create or rotate through the API is off, R2-O6), `apikeys.minting.disabled`, `webhooks.internal.enabler_lost_access`, `deliveries.redacted`, `deliveries.title|state.*|redeliver|redeliver_blocked.*|payload|attempts`, `apikeys.title|kind.*|scope.read|write|admin|expiry.*|revealed_once|rotate|revoke.confirm`, `oauth.apps.title|status.*|redirect_uris|actor.user|app|secret.*|approve|suspend|revoke.confirm|grants`, `oauth.consent.title|scopes.*|actor.*|authorize|cancel|blocked.*`, `usage.title|requests|cost|reset_in|throttled|guidance`, `explorer.forbidden`.

### 9.5 A11y, responsive, smoothness, Shadow DOM
- Dialogs/drawers: focus trap, return focus to trigger, `aria-live=polite` for test result and redeliver result; status chips have text (not colour only); tables are real `<table>` with sortable headers announced; secret fields `aria-label` with copy button announcing "Copied".
- Responsive: tables collapse to cards < 640 px; drawers become full-screen sheets; consent page is single-column and usable on mobile.
- ADR-012: delivery log list virtualised, renders < 16 ms/frame with 1,000 rows loaded; no layout shift on live refresh (append at top only when at scroll top, else "N new" pill); skeleton within 100 ms.
- Shadow DOM: dialogs/drawers portal into the shadow root container (not `document.body`); chart tooltips and popovers use the same container; clipboard writes use `navigator.clipboard` from a user gesture; the consent page is not embedded (opens in top-level window, PKCE flow redirect needs top-level).

## 10. Work units

| ID | title | side | slice | files to create | depends on | acceptance criteria | size | parallel with |
|---|---|---|---|---|---|---|---|---|
| F19-01 | OpenAPI contract + mock server (all three slices; operations tagged `x-slice`) | api | a | `contract/webhooks-apikeys-oauth.yaml`, `internal/openapi/embed.go` | section 4.2 | spec lints (spectral), all ops have `x-permission`, `x-slice` and `x-write-envelope`; every operation that returns a secret has `x-mints-secret`; mock returns examples for all slices | S | all |
| F19-02 | Rate-limit core (bucket, cost, config, headers) | api | c | `internal/ratelimit/{limiter,bucket,cost,config,headers,batcher,aggregate}.go` | 06 `0004`, F19-01 | unit: leak math, plan multipliers 1/1/2/5/10, headers incl. endpoint; fail-open rule; workspace aggregate bucket; tiers (edge, in-container lease, persisted exact bucket for key and OAuth only); `requests` and `endpoint` enforced, `complexity` shadow; 5k req/s bench < 50 us/Admit (measure first, S8 re-run) | M | 03,05,07 |
| F19-03 | Rate-limit middleware + usage store + `GET /v1/api/usage` | api | c | `internal/ratelimit/{middleware,usage_store,usage_handler}.go` | F19-02 | every `/v1` response has headers; 429 carries `Retry-After`; hourly rows written; panel endpoint returns series; declared costs only for sync, SSE, query and count | M | 04 |
| F19-04 | API key service + authenticator + policy | api | a | `internal/apikeys/{service,keygen,authenticator,policy}.go` | 01 tables | key hash lookup cached 30 s; policy errors; owner-ceiling; revoke purge <= 30 s; rotate runs the escalation check on current effective atoms and the minting policy (R2-S1) | M | 02,05 |
| F19-05 | API key handlers, rotate, expiry job, batched last_used | api | a | `internal/apikeys/handler_*.go`, `usage_flush.go`, `expiry_job.go` | F19-04 | contract tests; last_used flush one UPDATE per 60 s; expiring/expired events | M | 06 |
| F19-06 | SSRF-safe sender, signing, secrets | api | a | `internal/webhooks/{sign,sender,ssrf,secret}.go` | crypto | private IPs blocked incl. DNS rebinding and redirects; HMAC vectors; dual signature | M | 04,07 |
| F19-07 | Webhook CRUD + opt-ins + team scope | api | a | `internal/webhooks/{service,optin,handler_create,handler_patch,handler_get,handler_list,handler_delete,handler_enable,handler_rotate}.go` | F19-06, 01/06 tables | RULE-1..5, 11, 12 (symmetric internal enabler re-check, `internal_enabler_lost_access`); audit rows; limit 402; `allow_webhook_create_via_api` (R2-O6); `member.removed` consumer clears opt-ins and disables with `owner_removed` (RULE-31) | L | 08 |
| F19-08 | Fan-out + projection + restricted suppression | api | a | `internal/webhooks/{fanout,match,project}.go`, `internal/eventproj/webhook_map.go` | F19-07, eventproj | RULE-8..10, 12, 13, 18; idempotent replay; class A/B projection tests; reference closure (`eventproj.RefLevels`) and the **22-type matrix** (each type x {no reference, one restricted, one visible, mixed} x {with, without `include_restricted`}); a type with no passing row is not selectable in `resource_types` (fail closed, R2-S2) | L | 09 |
| F19-09 | Delivery worker, retries, auto-disable, test, redeliver | api | a | `internal/webhooks/{worker,retry,handler_test,handler_deliveries,handler_redeliver}.go` | F19-06,08 | schedule 1m/1h/6h; 5 dead => disabled; redeliver rules RULE-14; test RULE-15; `ClaimDue()` returns ids only and payload and secret load inside `WorkspaceTx`; queue-only dispatch with a 5 minute reconciliation sweep; per-hook circuit breaker and per-tenant fairness (S10) (R2-O7) | L | 10 |
| F19-10 | Samples + payload fixtures | api | a | `internal/webhooks/samples.go`, `samples/*.json` | F19-08 | one sample per (type, action); validated against schemas | S | 09 |
| F19-11 | Incoming webhooks | api | a | `internal/incomingwh/*` | rules interface, 06 4.4 | RULE-20..22; 202; dedupe; receipts; IP allow-list | M | 12 |
| F19-12 | OAuth core (authorize, consent API, codes, PKCE) | api | b | `internal/oauth/{handler_authorize,handler_consent,pkce,codes,actor,approval}.go` | 01 tables, F19-04 | RULE-32..35, 41, 42; PKCE vectors RFC 7636 | L | 11 |
| F19-13 | OAuth token/refresh/revoke/client_credentials + discovery | api | b | `internal/oauth/{handler_token,handler_revoke,tokens,refresh,discovery}.go` | F19-12 | RULE-33, 36..39; reuse detection test; RFC 6749 errors | L | 14 |
| F19-14 | Applications and grants admin API | api | b | `internal/oauth/{handler_apps,handler_grants,service}.go` | F19-12 | approve/suspend/revoke flows, `OAuthApp/revoked` webhook | M | 13 |
| F19-15 | OpenAPI publication and explorer gate | api | a | `internal/openapi/{handler,explorer}.go`, build script `scripts/bundle-openapi.sh` | F19-01 | RULE-49..51; explorer 302 without session; `f19.explorer` default off: with the flag off the route answers 404 and the spec is still served | S | 16 |
| F19-16 | Admin webhooks UI | ui | a | `src/features/admin-webhooks/**` | F19-01 mocks | all states, opt-in dialogs, delivery drawer, redeliver, test | L | 17,18,19 |
| F19-17 | API keys UI (admin + preferences) | ui | a | `src/features/admin-api-keys/**`, `src/features/preferences/api-keys/**` | F19-01 | reveal-once, policy-driven form, rotate/revoke optimistic | M | 16 |
| F19-18 | Applications UI + consent page + connected apps | ui | b | `src/features/admin-oauth/**`, `src/features/oauth-consent/**`, `src/features/preferences/connected-apps/**` | F19-01 | consent states, approvals tab, revoke | L | 16 |
| F19-19 | Explorer gate UI | ui | a | `src/features/explorer/ExplorerGate.tsx` | F19-01 | gate 403 page, request-access link | S | 16 |
| F19-20 | Seed, fixtures, mock receiver | infra | a | `fixtures/f19/*.json`, `tools/webhook-receiver/main.go`, `seed/f19.sql` | F19-01 | seeds 30 hooks, 100k deliveries, keys, apps; receiver verifies signature and can simulate 500/timeouts | S | all |
| F19-21 | Contract tests (a and c operations) | api | a | `internal/webhooks/contract_test.go`, `internal/apikeys/contract_test.go`, `internal/ratelimit/contract_test.go` | F19-01..11, F19-15 | every operation tagged `x-slice: a` or `c` and every error code of 4.2 validated against the spec; `x-mints-secret` operations return a `403` in the spec | M | 22 |
| F19-22 | Security test suite (a and c) | api | a | `tests/security/f19_{webhooks,apikeys,incoming,ratelimit}_*_test.go` | F19-01..11, F19-15, F19-28, F19-29 | section 11 security scenarios of webhooks, keys, incoming and rate limits pass, including the R2 test lines (rotate, 22-type matrix, stub rows, credential-kind matrix) | M | 21 |
| F19-23 | E2E (a and c) | ui | a | `e2e/f19-{webhook,key,usage}-*.spec.ts` (Playwright) | F19-16, F19-17, F19-19, F19-05, F19-09 | webhook create -> issue edit -> delivery visible -> redeliver; key create+use; usage panel scenarios run in the c slice | M | after all |
| F19-24 | Docs (webhooks and keys) | docs | a | `docs-site/api/{webhooks,authentication}.md` | F19-09, F19-05 | signature verification samples (Node, Python, Go), minting and rotate rules, policy flags | S | any |
| F19-25 | IP allow-list switch for keys | api | a | `internal/apikeys/ipallow.go` | F19-04, F01-U35 | `security.ip_allowlist_applies_to_tokens` true (default): off-list IP gets 403; false: allowed; setting change audited (the OAuth half is F19-37) | S | 26 |
| F19-26 | Banned-scope handling: deny, pause, payload | api | a | `internal/apikeys/ban_deny.go`, `internal/webhooks/ban_pause.go`, `internal/banreject/incomingwh.go` | F19-05, F19-09, F01-U33 | keys of a banned scope get `account_banned` payload (OAuth tokens: F19-38); outbound webhooks paused (no deliveries, not auto-disabled) and resume on unban; incoming webhooks rejected | M | 25 |
| F19-27 | UI: IP switch and ban notices | ui | a | `src/features/admin-api-keys-ipswitch/{IpAllowlistSwitch,IpSwitchWarning}.tsx`, `src/features/admin-webhooks-ban/BanPausedBanner.tsx` | F19-17 | warning dialog on turning off; paused banner on webhooks page when banned; a11y clean | S | 25 |
| F19-28 | Escalation check, minting policy and rotate (D-02, R2-S1, R2-O6) | api | a | `internal/apikeys/{escalation,minting_policy}.go`, `internal/webhooks/minting_policy.go` | F19-04, F19-07, F02-13 | app user role, key create, **key rotate** and role change call the F02 check (`escalation_forbidden`); rotate compares the rotator's atoms with the key's current effective atoms; `allow_key_minting_via_api` default false refuses `api_key`/`app`/`oauth` credentials on key and app create and rotate (a key cannot rotate itself); `allow_webhook_create_via_api` default false refuses webhook and incoming-secret create and rotate; explorer tokens refused on every `x-mints-secret` operation; one test per rotate operation (the OAuth half is F19-39); Free app with `app:actor` stays `pending_approval`; `audit_log` rows `escalation.refused` | M | 26 |
| F19-29 | Delivery payload encryption, reader-side redaction, erasure hook (D-03) | api | a | `internal/webhooks/{payload_crypto,redact,erase}.go` | F19-08, F19-09, crypto | `webhook_event_payloads` row with AES-GCM and AAD (`workspace_id`, payload id); `includes_internal`/`includes_restricted` set at projection; `getDelivery` redacts for readers without the atoms or level access, `listDeliveries` returns stub rows (`redacted: true`, ids and error null); loss of the internal enabler sets `internal_enabler_lost_access`; removal of a member clears opt-ins and disables with `owner_removed`; URL or header edit clears opt-ins; send and redeliver re-check; F22 erasure crypto-shreds the shared payload once; log scrub finds no payload | M | 28 |
| F19-30 | OAuth request store, session binding, audience grants, refresh reuse (D-01, D-04, R2-O4) | api | b | `internal/oauth/{request_store,audience,refresh_reuse}.go` | F19-12, 01 `oauth_auth_requests` | request hash only stored; decide from a second session refused; first-party clients show consent; grant per workspace and audience; `/mcp` token on `/v1` refused; replay of a rotated refresh token revokes the grant (no grace); remembered consent keyed on (client, workspace, audience, scope set); purge job | M | 28 |
| F19-31 | API usage panel UI | ui | c | `src/features/api-usage/**` | F19-01, F19-03 | gauges, charts, guidance (`requests` and `endpoint` enforced, `complexity` shown as shadow), e2e of the usage panel | M | 16 |
| F19-32 | Contract tests, OAuth operations | api | b | `internal/oauth/contract_test.go` | F19-12, F19-13, F19-14, F19-21 | every operation tagged `x-slice: b` validated against the spec; token endpoint RFC 6749 error shapes | S | 33 |
| F19-33 | Security tests, OAuth | api | b | `tests/security/f19_oauth_*_test.go` | F19-12, F19-13, F19-14, F19-22, F19-30 | consent request tamper and replay, PKCE vectors, refresh reuse revokes the grant (no grace), `client_credentials`, audience mismatch | M | 32 |
| F19-34 | E2E, OAuth PKCE flow | ui | b | `e2e/f19-oauth-*.spec.ts` | F19-18, F19-13, F19-23 | authorize, consent, token, refresh, revoke in the browser | S | 35 |
| F19-35 | Docs, OAuth | docs | b | `docs-site/api/oauth.md` | F19-13, F19-24 | PKCE sample, refresh persistence rule (persist the new refresh token before returning), no grace | S | 34 |
| F19-36 | Docs, rate limits | docs | c | `docs-site/api/rate-limits.md` | F19-03 | headers, dimensions, shadow mode, declared costs, guidance (webhooks instead of polling) | S | any |
| F19-37 | IP allow-list switch, OAuth half | api | b | `internal/oauth/ipallow.go` | F19-13, F19-25 | OAuth tokens follow `security.ip_allowlist_applies_to_tokens` | S | 38 |
| F19-38 | Banned-scope handling, OAuth tokens | api | b | `internal/oauth/ban_deny.go` | F19-13, F19-26 | tokens of a banned scope get the `account_banned` payload | S | 37 |
| F19-39 | OAuth escalation check | api | b | `internal/oauth/escalation.go` | F19-12, F19-28 | consent with `actor=app`, app-user role change and `rotateOauthSecret` (when the consent has `actor=app`) call the F02 check; Free `app:actor` app stays `pending_approval` | S | 38 |

## 11. Test plan

**Unit:** HMAC vectors (including a millisecond timestamp near now and a stale one); SSRF classifier table (v4/v6/mapped/decimal/octal IPs, `localhost`, `169.254.169.254`); retry schedule function; leaky bucket math (idle refill, burst, refund); cost model; PKCE S256 vectors; key format and entropy; policy validation matrix; projection class A/B for each resource; refresh rotation and reuse detection (no grace).
**Contract:** all operations in 4.2 conformance (request/response/status/problem codes); header presence on every `/v1` response; token endpoint RFC 6749 error shapes.
**Integration (Floci/docker):** end-to-end fan-out from outbox to mock receiver; replay of the same outbox message creates one delivery; receiver 500 x3 then 200 follows 1 min/1 h/6 h schedule with a fake clock; 5 consecutive dead => `disabled_failures` + notification; redeliver after secret rotate uses new secret; claims by 2 workers never double-send (SKIP LOCKED); partition drop leaves hooks intact; `oauth_app.revoked` delivers `OAuthApp/revoked`.
**Security:**
- IDOR: user A cannot read/patch/delete webhooks, deliveries, keys, apps of workspace B or of another user (personal keys) (404).
- Tenant isolation: key from workspace A with `X-Draqen-Workspace: B` or an unknown slug -> the same 403; RLS test on `webhook_deliveries`.
- Secrets never returned by any GET; never in logs (log scrubber test greps for `dq_`, `dqo_`, `dqr_`, secrets); errors don't echo them.
- Visibility: customer-hidden field and internal comment absent from payload with `include_internal=false`; present when true; restricted-issue event suppressed without `include_restricted`; suppressed when enabler loses level membership; redeliver of an internal payload after opt-in removed returns 409.
- SSRF: URL resolving to private IP at create and after DNS change to private at send; redirect to `http://169.254.169.254` not followed.
- Key ceiling: key of a member who is later demoted loses permissions on next request; key cannot do admin atoms with `write`.
- OAuth: redirect_uri mismatch never redirects; code replay revokes tokens; refresh reuse revokes grant; `plain` PKCE refused; state echoed; consent request tamper/replay rejected; customer cannot authorize; pending app cannot be authorized.
- Rate limit: 429 on exceed, headers consistent; per-user sharing across two keys; UI bucket not charged to API key; injection in `filter` irrelevant (no new filters).
- Incoming: unknown rule, disabled rule, IP not allowed and wrong secret return byte-identical 401, oversize 413, replay `Webhook-Id` no second run; timing-safe compare test.
**Performance:** `Admit` p95 < 0.2 ms in-process, limiter flush adds < 5 ms p95 to DB; key authentication cached p95 < 1 ms, uncached < 5 ms; fan-out 1,000 events/s x 20 hooks sustained with p95 event->delivery row < 500 ms; worker sends 200 deliveries/s per instance; delivery log page (50 rows) p95 < 150 ms at 10M rows/workspace partitions (budget 15); usage endpoint < 200 ms with 35 d of hourly rows.
**Accessibility:** axe on every page and dialog; keyboard-only flow for create webhook + reveal secret; screen-reader test of status chips and live regions; consent page contrast.
**i18n:** pseudo-locale run (expansion 40 %, no truncation in forms/tables), RTL check for drawers; all keys in 9.4 exist.
**R2 test lines (batch 18):**
- R2-S1: a key cannot rotate itself while `allow_key_minting_via_api` is false; a member with fewer atoms than the key's app user gets `escalation_forbidden` on `rotateApiKey` and `rotateOauthSecret`; an explorer token is refused on every `x-mints-secret` operation; one test per rotate operation.
- R2-S2: 22-type matrix: each deliverable type x {no reference, one restricted reference, one visible reference, mixed} x {hook with and without `include_restricted`}; a type with no passing row is not selectable in `resource_types`.
- R2-S5: table-driven credential-kind by endpoint test (conventions section 7).
- R2-S7: stub rows in `listDeliveries`; loss of the internal enabler sets `internal_enabler_lost_access`; removal of a member clears opt-ins and disables the hook with `owner_removed`.
- R2-O4: replaying a rotated refresh token revokes the grant (no grace).
- R2-O6: `allow_webhook_create_via_api` and `allow_key_minting_via_api` are independent.
- R2-O7: `ClaimDue()` returns ids only; the cross-workspace test targets the payload load; erasure shreds the shared object once.
**D-01..D-09 test lines (batch 15):**
- D-01: replay of create-webhook, create-key and rotate with the same `Idempotency-Key` answers `409 replay_unavailable` and no row of `idempotency_keys` holds a secret (`response_withheld = true`, body null); the same key from a second credential does not collide and never sees the first response; key length 0 and 256 refused.
- D-02: a member with `oauth_app.manage` but fewer atoms than the chosen role gets `escalation_forbidden` at app create, key create, consent and role change; an admin key cannot create or rotate keys or apps while `allow_key_minting_via_api = false`, nor create webhooks while `allow_webhook_create_via_api = false`; a Free `app:actor` app stays `pending_approval`.
- D-03: reader without `webhook.internal.enable` gets `redacted: true` on `getDelivery` of an `includes_internal` row; URL edit clears both opt-ins; redeliver by an unprivileged reader refused; erasure blanks the stored payload; `payload` column is null on new rows.
- D-04: `dqc_cli` shows consent, grant stored per workspace and audience; default scope `read`; `/mcp` token refused on `/v1`.
- D-06: explorer token expires <= 15 min, dies with the session, session token never sent to the explorer.
- D-09: cross-workspace tests for the limiter, worker, fan-out, key flush and purge (a job for workspace A cannot touch B).
- D-15: unknown rule, disabled rule, wrong IP and wrong secret return byte-identical 401 responses; the IP limiter trips before any lookup.
**Migration:** apply R-F19-1/2 on a populated partitioned table (no table rewrite, `ADD COLUMN ... DEFAULT` constant is metadata-only); `0011_webhooks` rollback test.

## 12. Observability

- Log fields: `webhook_id, delivery_id, event_id, attempt, status, latency_ms, error_class` (never URL query string or headers), `key_id`/`prefix`, `grant_id`, `app_id`, `credential_kind`, `rate_dim`, `retry_after_ms`.
- Metrics: `webhook_deliveries_total{state,resource_type}`, `webhook_delivery_latency_ms` histogram, `webhook_queue_lag_seconds` (oldest due `pending`), `webhook_retry_depth{attempt}`, `webhook_auto_disabled_total`, `webhook_restricted_suppressed_total`, `ratelimit_rejected_total{dim,credential_kind}`, `ratelimit_store_error_total`, `ratelimit_flush_latency_ms`, `apikey_auth_total{result}`, `apikey_cache_hit_ratio`, `oauth_token_total{grant_type,result}`, `oauth_reuse_detected_total`, `incoming_webhook_total{status}`.
- Traces: span per delivery attempt (`webhook.deliver`), per `Admit`, per `Authenticate`; propagate `request_id`.
- Alarms: queue lag > 5 min (page), dead deliveries > 5 % of attempts over 15 min (warn), limiter store errors > 1 % (page), `oauth_reuse_detected` spike (> 10/h, security), auth failure rate per key prefix (brute force), SSRF blocked spikes.
- Dashboards: "Webhooks health" (delivery success rate, p95 latency, retry depth, top failing hosts hashed), "API platform" (429 rate, top endpoints by cost, plan multiplier distribution).

## 13. Rollout

- Flags/entitlements: `api` (all plans), `webhooks` + `webhooks.max_count`, `oauth_apps` + `oauth_apps.max`, `third_party_apps`, `mcp` (not here), `api.rate_multiplier`, `api_keys.max_per_user`. Instance flags (all **default off**, R2-O3; the release configuration switches them on per slice): `f19.oauth` (P2, until F19-12..14 ship), `f19.explorer` (F19a), `f19.incoming_webhooks` (F19a, with rules).
- Kill switches: instance flag `webhooks.delivery_enabled` (false pauses sending, deliveries stay `pending`), `api.ratelimit_enforce` (false = headers only, metrics-only "shadow mode" used for the first week), `oauth.token_endpoint_enabled`.
- Migrations order: 0004 -> 0011 -> R-F19-1/2 -> seed `api.rate_limits` and `api.endpoint_limits`.
- Backfill: none; existing workspaces get default `security_policy` keys (`api_key_policy`, `oauth_policy`, `webhook_policy`) by 01.
- Slices (D-13): F19a webhooks, keys, explorer and OpenAPI (P1; units F19-01, F19-04..11, F19-15..17, F19-19..22, F19-24..29); F19c limiter and usage panel (P1, shadow first; units F19-02, F19-03, F19-31, F19-36); F19b OAuth (P2, flag `f19.oauth`; units F19-12..14, F19-18, F19-30, F19-32..35, F19-37..39). API v1.0.0 ships F19a and F19c.
- Rollout steps: shadow rate limiting 1 week -> enforce for unauthenticated -> enforce for keys; webhooks internal beta in the internal workspace (Internal plan 10x).
- Docs to update: `12-api-conventions.md` sections 8-9 after review of D-F19-1..6, developer docs, SDK READMEs, `ui/admin-integrations.md` (add redeliver rules, restricted opt-in, usage panel).

## 14. DECISIONS-NEEDED

Answered Nov 17: IP allow-list applies to keys and tokens by default, admin switch `security.ip_allowlist_applies_to_tokens` (F19-25); banned scopes get `account_banned` and paused webhooks (F19-26, conventions section 15).

| ID | Question | Options | Recommended (used) | Impact if wrong |
|---|---|---|---|---|
| D-F19-1 | Is the OpenAPI JSON public? | (a) public spec, explorer behind login; (b) spec behind login too | (a) | (b) breaks SDK generation and docs sites; low risk since spec has no secrets |
| D-F19-2 | Third-party OAuth applications across workspaces | (a) apps are registered per workspace (data-model 3.22), vendors give instructions; (b) global app registry + install per workspace | (a) | (b) needs a global `oauth_apps` table change and marketplace review process (P3) |
| D-F19-3 | Rate-limit bucket subject for OAuth | (a) per (app, acting user); (b) per user across all apps | (a) (Linear: per app per user) | (b) is stricter and may throttle multi-app users |
| D-F19-4 | Redelivery payload | (a) stored body with refreshed `webhook_timestamp`, re-signed; (b) rebuilt from current state | (a) | (b) leaks newer data and can change visibility semantics |
| X4 (answered Nov 20) | Signed `Draqen-Delivery-Attempt` header | owner: add the header, cover delivery id, attempt and timestamp by the signature, body timestamp stays stable | done | all receivers and SDKs must use the new signing string (section 4.4, F28 RULE-19) |
| D-F19-5 | Retries carry original `webhook_timestamp` | (a) yes, `Draqen-Timestamp` header is send-time; (b) refresh both (breaks hash equality) | (a) | receivers using body timestamp for replay protection must use header |
| D-F19-6 | Fail-open duration of limiter store errors | (a) 60 s then 50 % limits; (b) fail closed; (c) always open | (a) | (b) outage-amplifying; (c) abuse window |
| D-F19-7 | Auto-disable default threshold | 5 / 10 / time based | **ANSWERED (batch 7): 5 exhausted deliveries, configurable 3-20 per hook** | none |
| D-F19-8 | Endpoint-specific limit values (RULE-46) | proposed numbers | as listed | tunable by config, no schema impact |
| D-F19-9 | OAuth `client_credentials` in launch | (a) P2 with OAuth; (b) drop | (a) | none at launch |
| D-01 | Idempotency scope and reveal-once secrets | (a) never store reveal-once responses, scope = workspace + credential + method + route; (b) store encrypted per credential, TTL 5 min; (c) credential-aware scope in F00 only | **ANSWERED batch 15: (a)** | secret leak via replay |
| D-02 | App role ceiling and key minting | (a) F02 escalation check everywhere, `allow_key_minting_via_api` false; (b) approver-only, no policy; (c) admin-only app creation | **ANSWERED batch 15: (a)** | privilege escalation |
| D-03 | Webhook payload visibility | (a) redact reader-side, clear opt-ins on URL edit, recheck, encrypt, erasure; (b) rebuild per reader; (c) owner-only | **ANSWERED batch 15: (a)** | data exposure |
| D-15 | Incoming webhook auth | (a) Bearer plus optional HMAC, uniform 401, IP limiter first; (b) URL token | **ANSWERED batch 15: (a)** | rule enumeration |
| D-04, D-06, D-09, D-11, D-13, D-14, D-16 | consent for first-party clients, explorer token, DB backstop, serverless profile, scope split, contract source, DCR flag | see `review/api-docs/DECISIONS-NEEDED.md` | **ANSWERED batch 15: recommended option (a) each** | see there |

### 14.1 Alternatives considered (short)
| Topic | Chosen | Rejected | Cost of the choice |
|---|---|---|---|
| Reveal-once and idempotency | never store the secret response (D-01 a) | encrypted per-credential replay (b) | a retry after a lost response needs a new key (rotate or recreate) |
| Delivery payload read | stored body, redacted per reader (D-03 a) | rebuild per reader (b) | cannot show an unprivileged reader the customer-safe variant of an internal payload |
| App role control | one shared escalation check (D-02 a) | approver-only without policy (b), admin-only apps (c) | two more places call F02 |
| Incoming auth | Bearer plus optional HMAC (D-15 a) | URL token (b) | callers must send a header |
| Slices | F19a / F19b / F19c (D-13 a) | one launch (b) | three rollout checklists |

### 14.2 Risks and limits
| Risk or limit | State | Mitigation / owner |
|---|---|---|
| Reader-side redaction hides debugging data from team admins | intended; owner of the hook can still see their own payloads; documented in UI | owner of the hook sees own payloads; F19-29 |
| Encrypted payloads cost a KMS DEK decrypt per read | DEK cache 5 min (`crypto.Envelope`); delivery log list never decrypts | DEK cache; F19-29 |
| `allow_key_minting_via_api = false` blocks automation that creates keys | by design; admin turns the policy on per workspace | policy flag per workspace; F19-28 |
| Limiter on Lambda writes per request | adds one upsert per `Admit`; measured only by F19-02 bench (unmeasured on Neon) | tiered limiter, S8 re-run (R2-X6); F19-02 |
| Rate-limit numbers unverified | conventions section 8 | shadow mode first week; F19-02 |

### 14.3 Non-goals
Marketplace or global app registry, per-delivery rebuild, user-chosen retry schedule, GraphQL, private-network targets by default, Linear numeric compatibility (see section 1); SCIM is outside F19 but is not a product non-goal (F02 owns SCIM, Phase 3 beside SAML, owner-approved Dec 5 2026, batch 44).

## 15. Definition of done

Three lists, one per slice; the union is the old definition of done.

### 15.1 F19a (webhooks, incoming webhooks, keys, escalation and minting, explorer gate, OpenAPI)
- [ ] All operations tagged `x-slice: a` in 4.2 implemented, conform to the contract, with `x-permission` enforced by `authz.Can` in each handler; every operation that returns a secret has `x-mints-secret` and passes the lint.
- [ ] Webhook delivery verified end to end: signing, dual secret, 1 min/1 h/6 h retries, auto-disable, redeliver, test event, delivery log with keyset pagination and stub rows.
- [ ] Payload projections (A/B), `include_internal`, `include_restricted` verified, including the 22-type matrix and loss of enabler access (restricted and internal); opt-ins audited; member removal clears opt-ins.
- [ ] SSRF protections tested including DNS rebinding and redirects.
- [ ] API keys: hashing, policy, scopes ceiling, team restriction, rotation grace, **rotate as minting**, batched last_used, expiry events.
- [ ] Incoming webhooks: secret, IP allow-list, idempotency, 202, receipts, uniform 401.
- [ ] Explorer gating (behind login in prod, `f19.explorer` default off) and OpenAPI served with ETag and bundled for SDKs.
- [ ] UI pages meet all states, a11y (axe clean), responsive, pseudo-locale, Shadow DOM portals.
- [ ] Secrets never logged or returned after reveal (log scrub test green).
- [ ] Addenda `F19-events.md` merged into the catalogue by the owner; requests R-F19-1/2/9 applied by owners 06; observability dashboards and alarms deployed; docs published; seeds, mocks and e2e green.

### 15.2 F19c (limiter, usage panel; shadow mode first)
- [ ] Rate-limit headers on every `/v1` response; 429 behaviour and plan multipliers verified; `requests` and `endpoint` enforced, `complexity` in shadow; workspace aggregate bucket; shadow mode flag works.
- [ ] Usage panel (F19-31) and rate-limit docs (F19-36); the S8 re-run numbers recorded before enforcement for keys.

### 15.3 F19b (OAuth, P2, flag `f19.oauth`)
- [ ] OAuth: PKCE-only code flow, refresh rotation with reuse detection and **no grace**, actor user/app, approval flow, revocation, `client_credentials`, `OAuthApp/revoked` webhook; RFC 6749/7009 conformance; OAuth contract, security and e2e units green (F19-32..34).
