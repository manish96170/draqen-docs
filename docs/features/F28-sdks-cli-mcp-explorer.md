# F28: SDKs (JS, Python, Go), `dq` CLI, MCP server, API explorer, developer docs, mock server, versioning

Status: draft for review (Nov 17, 2026). Follows `_CONVENTIONS-v2.md`. Sources read: `12-api-conventions.md` (sections 1-14), ADR-002, 007, 008, 010, 011, 012, `16-editions-and-plans.md`, `18-parallel-build-plan.md`, `ui/admin-integrations.md` (section 6-7), `ui/admin-workspace.md` (section 3 blueprints), `ui/admin-data.md`, `data-model/01` (3.21 `api_keys`, 3.22 OAuth), `data-model/06` (9.4 `idempotency_keys`, 13 plans/usage/rate limits, imports/exports), `catalogs/permissions.md` (2.13 atoms), `catalogs/events.md` (`api_key.*`, `oauth_*`, `mcp.settings_changed`), `14-discovery-questions.md` (API.3, explorer behind login).

## 1. Summary and scope

**What it is.** The developer platform around the public REST API: (1) the tooling that assembles one OpenAPI document from per-module contract files and guards it (lint, breaking-change detection, changelog); (2) three SDKs, generated types plus a hand-written ergonomic layer; (3) the `dq` CLI; (4) the MCP server (Linear-style tools with human references); (5) an API explorer behind login; (6) the developer docs site; (7) the versioning and deprecation policy; (8) a mock server so UI and SDK sessions never wait for the real API.

**Out of scope.** Writing module endpoints (each module owns its `contract/<module>.yaml`); API keys/OAuth server implementation (F-identity owns tables and token endpoint; this feature consumes them); webhook delivery engine (stream 9; this feature ships only receiver helpers); the admin MCP/API-key pages (built by `ui/admin-integrations.md` using the endpoints defined in section 4); `fn pull` and console-edited functions (dropped, ADR-002/011); a GraphQL surface (ADR-010).

**Launch scope (D-13, R2-X5: segmented by audience and tagged per unit).** Each unit of section 10 carries a `Slice` tag; the work-unit tool refuses a unit that depends on a unit of a later slice (order `a`, `b`, `c`).
- **F28a, first:** contract tooling (merge, lint, diff, examples, drift check, paste check), mock server, JS SDK, platform endpoints including the explorer token, explorer (read by default, sandboxed iframe), docs site core, release of the JS SDK and docs, conformance suite with the JS cases. Units: U01..U09, U16, U29..U33, U35..U40, U47.
- **F28b:** Python and Go SDKs, `dq` CLI (API-only) and `draqen-ops`, MCP core, resolver and **read** tools, MCP settings, usage log, rate limit and migrations `0300/0301`, banned handling for MCP and CLI, Python and Go docs, release of Python, Go and CLI artefacts. Units: U10..U15, U17..U26, U34, U42..U46.
- **F28c:** MCP write tools (each opted in per tool, presets), OAuth metadata and optional DCR, stdio proxy. Units: U27, U28, U41.
- **API v1.0.0 ships F04 core, F19a, F19c, F28a and the MCP read tools of F28b** (R2-X5). Python and Go SDKs, the `dq` CLI and the MCP write tools follow as `0.x` previews until their conformance suite is green.
- Operator commands are **not** in `dq` (D-10): they live in a separate binary `draqen-ops` (see 8.8). JS (Node 20+, browsers, edge runtimes), Python 3.10+ (sync and async), Go 1.23+ SDKs; CLI for macOS/Linux/Windows; MCP remote (streamable HTTP, stateless) plus stdio proxy; explorer; docs site; mock server.
- **Everything is off by default** (repo rule): MCP is off per workspace and the instance flags `mcp.enabled` and `explorer.enabled` start off (R2-O3); once on, MCP exposes read tools only with `include_restricted` and `include_internal` both false; every write tool is opted in per tool; new tools enter off; DCR is an instance flag that is off; the explorer's write requests need the guard toggle.

**Not in v1 (R2-O10, D-19; each row is a non-goal unless marked deferred):**

| Item | Status |
|---|---|
| Hosted tool marketplace, third-party tool plugin API | non-goal |
| MCP server push or sessions, MCP prompts and resources | non-goal |
| GraphQL surface | non-goal |
| Admin-scope MCP tools at launch (D-F28-9) | non-goal |
| Operator commands in `dq` | non-goal |
| SDK `/v1/sync` pull helper (`sync.pull`) and SDK `batch-update` helper | deferred, after v1 (the guide `incremental-sync.md` documents the raw endpoint) |
| Token introspection, machine-to-machine OAuth and DCR beyond the instance flag | non-goal |
| Compatibility with Linear's MCP beyond tool names and semantics (Linear and MCP spec claims are UNVERIFIED reviewer recall) | non-goal |

**Labels used in this document (AN-12).**

| Label | Meaning |
|---|---|
| `D-nn` | decision of `review/api-docs/DECISIONS-NEEDED.md`, answered in `features/DECISIONS-ANSWERED.md` batch 15 |
| `R2-xx` | decision of `review/api-docs-round2/DECISIONS-NEEDED.md`, answered in batch 18 |
| `D-F28-n` | decision of this feature (section 14) |
| `R-F28-n` | request to another domain (section 3.2) |
| `RULE-n` | business rule of section 7 |
| `U01`..`U47` | a **work unit** of section 10 (never a sibling module); "unit" is a work unit |
| `A17`, `B5`, `E4`, `F7` | finding ids of the API docs review round 1 (`review/api-docs/`) |

File paths of external documents are named where they first appear. Decisions are not restated here (`features/DECISIONS-ANSWERED.md`).

**Links.** UI: `ui/admin-integrations.md` section 6, `ui/admin-workspace.md` section 3, `ui/admin-data.md`. ADRs: 002, 007, 008, 010, 011, 012. Data: `data-model/01` 3.21-3.22, `data-model/06` sections 9.4, 13.

**Entitlements.** `api` (SDK, CLI, explorer, usage panel; Free has limited rate), `oauth_apps` (Pro), `mcp` (Pro per plan matrix: `T` on all plans after the Nov 17 patch, so effectively all plans), `webhooks`, `config_as_code` / `blueprint_custom` / `blueprint_share` (CLI config export/import, Plus/Enterprise per the plan table).

## 2. Dependencies

### 2.1 Consumed
| From | Interface | Assumption |
|---|---|---|
| F2 (contract) | `contract/_base.yaml` (info, servers, `bearerAuth`) and `contract/common.yaml` (shared components `Problem` with an open string `code`, `PageInfo`, `Id`, parameters `First/After/Last/Before/OrderBy/Filter/Include/Fields/IdempotencyKey/WorkspaceHeader`, shared responses `Unauthorized/Forbidden/RateLimited/GateFailed/Conflict/ValidationFailed/EntitlementRequired`) | This feature owns the merge tool and lint; **F00-U56 produces the content** (D-14); until it merges the merge tool ships a stub `_base.yaml` |
| every module | `contract/<module>.yaml` with `x-permissions`, `x-entitlement`, `x-cost`, `x-idempotent`, examples | Conforms to the lint rules in 8.1 |
| F3 | `authz.Can(ctx, atom, scope) bool`, `entitlements.Has(ctx, key) bool`, `ratelimit.Take(ctx, subject, dim, cost) (Decision, error)`, `idempotency.Claim(ctx, scope, key, hash)`, `audit.Write`, router registration `router.Mount(pattern, handler)` | As F3 interfaces |
| 01 identity | `auth.Authenticate(ctx, bearer) (Principal, error)`; `Principal{UserID, WorkspaceID, Kind (user\|api_key\|oauth\|app\|explorer), Scopes []string, TeamIDs []uuid, ClientHint string}`; OAuth endpoints `/v1/oauth/authorize`, `/v1/oauth/token`, `/.well-known/oauth-authorization-server`; first-party public OAuth client `dqc_cli` and `dqc_mcp` seeded per instance (**consent screen for every client** (D-04), remembered per (client, workspace, audience, scope set), PKCE only, redirect allow-list, default scope `read`) | Request R-F28-4 in section 3.2 |
| 02 issues | `GET /v1/issues/{id-or-identifier}` incl. moved-key reply `{ "moved_to": "WEB-9" }` | SDK follows once |
| 03 blueprints | `/v1/blueprints*` endpoints (`ui/admin-workspace.md` section 3) | CLI wraps them |
| 06 importer | `POST /v1/imports*`, `internal/importer/engine` Go package (`engine.Run(ctx, Job, Sink) error`) | CLI `--local` mode embeds the engine |
| 06 | `usage_counters` (`api_requests`, `api_cost`), `rate_limit_buckets`, `idempotency_keys`, webhooks signing (`Draqen-Signature`) | read-only here |
| F4 / shell | `<draqen-app>` shell route registration, `getSessionToken()`, Shadow DOM mount helper | explorer page |

### 2.2 Provided
```go
// internal/mcp (provided to router)
func NewHandler(deps Deps) http.Handler                  // POST /mcp
type Deps struct {
    Auth     auth.Authenticator
    Authz    authz.Authorizer
    Ent      entitlements.Checker
    Limits   ratelimit.Limiter
    Services services.Facade     // the same service interfaces REST handlers call (never repos)
    Facade   facade.Ceiling      // R2-S4: one visibility facade every read tool, the resolver and search_documentation pass through
    Settings SettingsStore       // mcp_settings
    Usage    UsageSink           // mcp_usage_log (batched)
    Refs     refs.Resolver
}
type Tool struct {
    Name, Title, Description string
    Scope     string          // "read" | "write" | "admin"
    Atoms     []string        // checked inside the service call, listed for the catalogue UI
    InputSchema, OutputSchema json.RawMessage
    Handler   func(ctx context.Context, c CallCtx, args json.RawMessage) (Result, error)
}
func Register(t Tool)                                     // called from internal/mcp/tools/*.go init order fixed by tools/index.go

// internal/devplatform
type SettingsStore interface {
    Get(ctx context.Context, ws uuid.UUID) (McpSettings, error)
    Update(ctx context.Context, ws uuid.UUID, p McpSettingsPatch, expectedVersion int) (McpSettings, error)
}
type UsageSink interface { Record(e McpUsageEntry) }      // non-blocking, flushed every 5 s or 200 rows
```
```text
// tools/contract (Go module, binary `dq contract ...`)
dq contract merge   [--in contract/] [--out contract/out/openapi.yaml] [--public contract/out/openapi.public.yaml]
dq contract lint    [--in contract/out/openapi.yaml]
dq contract diff    --base <git-ref|file> [--fail-on breaking]
dq contract changelog --from <tag> --to <tag> [--out docs-site/src/content/changelog/]
dq mock             [--spec contract/out/openapi.public.yaml] [--fixtures contract/examples] [--port 4010] [--stateful]
```
SDK surface (language-neutral; per-language spelling in 8.5-8.7): `Client(apiKey|tokenProvider, workspace, baseUrl, retry, timeout, userAgentSuffix)`; resources mirror tags (`issues`, `comments`, `teams`, `projects`, ...); every list returns a lazy pager; every mutation accepts `idempotencyKey`, `expectedVersion`.

## 3. Data

### 3.1 Tables used (owner)
| Table | Owner | Use here |
|---|---|---|
| `api_keys`, `api_key_teams` | `01` 3.21 | authenticate SDK/CLI/MCP bearer; `last_used_at` flush |
| `oauth_apps`, `oauth_grants`, `oauth_auth_codes`, `oauth_tokens` | `01` 3.22 | OAuth for SDK/CLI/MCP |
| `usage_counters`, `rate_limit_buckets`, `rate_limit_overrides` | `06` 13.7-13.9 | usage panel, throttling |
| `idempotency_keys` | `06` 9.4 | SDK idempotency |
| `webhooks`, `webhook_deliveries` | `06` | receiver docs only |
| `blueprints*`, `workspace_blueprint_applications` | `03` | CLI config export/import |
| `import_jobs`, `export_jobs` | `06` | CLI |
| `audit_log` | `06` 14 | MCP settings changes (via `mcp.settings_changed`) |
| `plan_entitlements`, `feature_registry` | `06` 13 | `api`, `mcp` keys |

### 3.2 New tables / columns (requests; owners update their files)
**R-F28-1 `mcp_settings` (request to `06`, section 7 integrations; RLS-STD, one row per workspace)**
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | PK, FK workspaces |
| enabled | boolean | no | false | master switch; entitlement `mcp` also required |
| tool_allowlist | jsonb | no | see below | `{ "read": [tool names], "write": [...], "admin": [] }`; names validated against the compiled registry (unknown name -> `422 validation_failed` `mcp.unknown_tool`) |
| include_restricted | boolean | no | false | R2-S4: when false, security-level issues never reach any tool, even for an admin; turning it on needs `mcp.manage` plus an acknowledgement and is audited |
| include_internal | boolean | no | false | R2-S4: when false, internal comments and internal-only fields never reach any tool; same acknowledgement and audit |
| calls_per_hour | int | yes | null | optional workspace cap below the plan cap, `1..` |
| version | int | no | 1 | optimistic lock (`expected_version`) |
| Std | | | `created_at, updated_at, updated_by_id` |
**Default (D-05, R2-S4): MCP is off (`enabled = false`); once an admin turns it on the allow-list is every `read` tool and `write: []`, `admin: []`; each write tool is opted in one by one (the settings page shows a destructive/non-destructive annotation per tool); a tool added by a later release enters off; `include_restricted` and `include_internal` are false.** **Presets (R2-O5)** (`read_only` default, `triage`, `support`, `full`) are a convenience of the settings page that fills the allow-list; the API returns the matching preset name when the allow-list equals one and `custom` otherwise, so no column is added. Customer-visible writes are separate opt-in tools (`save_comment_public`, `save_customer`; `save_comment` writes internal notes only). Constraint: `jsonb_typeof(tool_allowlist)='object'`. No `dcr_enabled` column: Dynamic Client Registration is the **instance flag `oauth.dcr` only** (D-16; a per-workspace flag guarding a pre-auth endpoint is incoherent). Events: `mcp.settings_changed` (existing, AU; payload carries the before and after allow-list diff). Atom `mcp.manage`. Migration tag `0300_mcp_settings` (the same tag everywhere; the old `06_0300` spelling is retired, E4).

**R-F28-2 `mcp_usage_log` (request to `06`; range-partitioned monthly on `created_at`, retention 90 days via partition drop, RLS-STD, SELECT needs `mcp.manage`)**
| Column | Type | Notes |
|---|---|---|
| id | uuid | UUIDv7; PK `(id, created_at)` |
| workspace_id | uuid | |
| created_at | timestamptz | |
| user_id | uuid | acting user (app user for workspace keys) |
| credential_kind | text | `api_key` (audience `mcp`), `oauth` (audience `mcp`) |
| credential_id | uuid | key id or grant id, nullable for session |
| client_name | text | MCP `clientInfo.name` truncated to 80 |
| tool | text | |
| outcome | text | `ok`, `denied_scope`, `denied_allowlist`, `denied_permission`, `not_found`, `validation_failed`, `gate_failed`, `ratelimited`, `error` |
| duration_ms | int | |
| cost | int | complexity units charged |
| target_count | smallint | number of resolved targets; **identifiers are not logged** (A17, D-05: a usage log reader could otherwise learn objects they may not see); no content, no arguments, no argument hash (R2-S6: an unsalted hash of low-entropy arguments is a guessing oracle; debugging uses `request_id`) |
| request_id | text | `X-Request-Id` |
Indexes: `(workspace_id, created_at DESC, id DESC)` (log page keyset); `(workspace_id, user_id, created_at DESC)`; `(workspace_id, tool, created_at DESC)`. No events (high volume, like `webhook_deliveries`). Migration tag `0301_mcp_usage_log`.

**R-F28-3 `api_usage_hourly` (request to `06` 13; 01 3.21 already references it; RLS-STD plus a restrictive policy: rows of other users are readable only with `api.usage.read`, `subject=me` needs authentication only)**: `workspace_id, subject_kind, subject_id, hour timestamptz, requests int, cost bigint, throttled int, deprecated_calls int, PK (workspace_id, subject_kind, subject_id, hour)`, fed by the batched writer shared with `api_keys.last_used_at`; retention 35 days. If not accepted, the usage panel falls back to `usage_counters` (monthly) plus live `rate_limit_buckets` and loses the hourly chart.

**R-F28-4 `api_keys.audience` (request to `01` 3.21)**: `audience text NOT NULL DEFAULT 'api' CHECK (audience IN ('api','mcp'))`. Keys created from the MCP admin page are `audience='mcp'` and are accepted **only** on `/mcp`; `audience='api'` keys are refused on `/mcp` (R2-S5). The event enum `api_key.created.kind='mcp'` maps to `audience='mcp'`. Also request: seed OAuth clients `dqc_cli` and `dqc_mcp` (public, PKCE, `status='active'`, workspace_id NULL instance-level; **not auto-approved**: consent is shown and remembered per (client, workspace, audience, scope set) and asked again when the scope set grows, `oauth_grants.audience`, D-04, R2-S5; redirect URIs: loopback `http://127.0.0.1:<port>/callback` and `http://localhost:<port>/callback` (RFC 8252: any port, exact scheme, host and path) plus `https://<instance>/oauth/mcp/callback`).

**One table of requested changes (E4, batch 15)**
| Request | Table | Change | Owner file | Tag | Status |
|---|---|---|---|---|---|
| R-F28-1 | `mcp_settings` | new, default MCP off, read tools only, `include_restricted` and `include_internal` (boolean, default false), no `dcr_enabled` | `06` 5.5 | `0300_mcp_settings` | applied |
| R-F28-2 | `mcp_usage_log` | new, `target_count` instead of `targets`, no `args_hash` | `06` 5.6 | `0301_mcp_usage_log` | applied |
| R-F28-3 | `api_usage_hourly` | new, RLS note | `06` 13.10 | with `06` 13 | accepted |
| R-F28-4 | `api_keys.audience`, `oauth_grants.audience`, seeds `dqc_cli`, `dqc_mcp` | audience binding, consent | `01` 3.21, 3.22 | `0026_api_oauth_extras`, `0046_api_review_hardening` | applied |
| R-F28-6 | `api_keys.kind='explorer'` + `session_id` | scoped explorer token (D-06) | `01` 3.21 | `0046` | applied |
| R-F28-8 | F26 shell route `/explorer/frame` | opaque-origin sandboxed iframe for the explorer (R2-O5): its own bundle entry, strict CSP, `postMessage` token hand-over; no access to the host store | `features/F26-ui-shell-sync-engine.md` section 2 | n/a | requested |
| R-F28-7 | `import_jobs.submitted_via` | `api` or `ops` (D-10) | `06` 10.1 | `0046` | applied |

Migration ordering: R-F28-4 with `01` 0010; R-F28-1/2/3 after `06` platform tables, before the MCP handler unit (U26) merges. No other table is created by this feature. `contract/examples/` and `testdata/` are files, not DB.

## 4. API contract

**Normative status (R2-X4).** Until this fragment passes the paste check (U39) and the drift check (U37), this section is normative for it; the switch date is recorded in `contract/PASTE-LOG.md`. After the switch this section shows "generated from `contract/developer-platform.yaml`" with a link and the embedded YAML is deleted. Extensions used: `x-slice`, `x-write-envelope`, `x-mints-secret`, `x-reveal-once`, `x-escalation-check`.

Module file `contract/developer-platform.yaml`. Everything else the SDKs call is defined by other modules. Errors use shared `Problem` (`application/problem+json`). `x-cost.base` is the base cost points of the request (canonical extension names, B48-1).

```yaml
# contract/developer-platform.yaml (module: developer-platform; merged into contract/out/openapi.yaml)
openapi: 3.1.0
info:
  title: Draqen developer platform (fragment)
  version: 1.0.0
tags:
  - name: developer-platform
    description: Version, usage, spec, MCP settings
paths:
  /v1/version:
    get:
      operationId: getVersion
      x-slice: a
      tags: [developer-platform]
      summary: API version and SDK compatibility
      security: []
      x-permissions: [none]
      x-entitlement: none
      x-cost: { base: 1 }
      responses:
        '200':
          description: Version info
          headers:
            Cache-Control: { schema: { type: string }, example: "public, max-age=300" }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/VersionInfo' }
              example:
                api_version: 1.14.0
                build: 2026.11.17+a1b2c3d
                released_at: '2026-11-17T09:00:00Z'
                min_sdk: { js: 1.10.0, python: 1.10.0, go: 1.10.0 }
                deprecations_url: https://docs.draqen.example/changelog#deprecations
        '429': { $ref: '#/components/responses/RateLimited' }
  /v1/openapi.json:
    get:
      operationId: getOpenApiDocument
      x-slice: a
      tags: [developer-platform]
      summary: The OpenAPI document of this instance (public surface only, `x-internal` operations removed)
      x-permissions: [api.explorer.use]
      x-entitlement: api
      x-cost: { base: 5 }
      parameters:
        - name: If-None-Match
          in: header
          schema: { type: string }
      responses:
        '200':
          description: OpenAPI 3.1 JSON. `ETag` = sha256 of the document; `Cache-Control private, max-age=300`
          content:
            application/json:
              schema: { type: object, additionalProperties: true }
        '304': { description: Not modified }
        '401': { $ref: '#/components/responses/Unauthorized' }
        '403': { $ref: '#/components/responses/Forbidden' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
  /v1/explorer/token:
    post:
      operationId: createExplorerToken
      x-slice: a
      x-write-envelope: bare
      tags: [developer-platform]
      summary: Short-lived scoped token for the in-app explorer (D-06); first-party session only
      x-permissions: [api.explorer.use]
      x-entitlement: api
      x-cost: { base: 5 }
      x-reveal-once: true
      x-audit: log
      x-rate-limit: 10 per session per hour   # proposed (R2-O5), UNVERIFIED
      description: First-party session only. Explorer tokens are refused here and on every operation with x-mints-secret.
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
                allow_writes: { type: boolean, default: false, description: "true only after the explorer guard toggle; token scope becomes read+write" }
      responses:
        '201':
          description: token shown to the page once; expires in at most 15 minutes, dies with the session
          content:
            application/json:
              schema: { type: object, required: [token, expires_at, scopes], properties: { token: { type: string }, expires_at: { type: string, format: date-time }, scopes: { type: array, items: { type: string, enum: [read, write] } } } }
        '403': { $ref: '#/components/responses/Forbidden' }
        '429': { $ref: '#/components/responses/RateLimited' }
  /v1/capabilities:
    get:
      operationId: getCapabilities
      x-slice: a
      tags: [developer-platform]
      summary: Entitlement keys and enabled features of the calling workspace (the embedded public spec carries no per-plan annotation, R2-X6)
      x-permissions: [authenticated]
      x-cost: { base: 1 }
      responses:
        '200':
          description: capabilities
          content:
            application/json:
              schema: { type: object, required: [entitlements], properties: { entitlements: { type: array, items: { type: string } }, mcp_enabled: { type: boolean }, explorer_enabled: { type: boolean } } }
        '401': { $ref: '#/components/responses/Unauthorized' }
  /v1/api/usage:
    get:
      operationId: getApiUsage
      x-slice: a
      tags: [developer-platform]
      summary: Rate-limit and cost usage for the workspace and for me
      x-permissions: [api.usage.read]
      x-entitlement: api
      x-cost: { base: 5 }
      parameters:
        - name: window
          in: query
          schema: { type: string, enum: [24h, 7d, 30d], default: 24h }
        - name: subject
          in: query
          description: me = my credentials only; workspace = all subjects (needs the atom at workspace scope)
          schema: { type: string, enum: [me, workspace], default: me }
      responses:
        '200':
          description: Usage
          content:
            application/json:
              schema: { $ref: '#/components/schemas/ApiUsage' }
        '401': { $ref: '#/components/responses/Unauthorized' }
        '403': { $ref: '#/components/responses/Forbidden' }
  /v1/mcp:
    get:
      operationId: getMcpSettings
      x-slice: b
      tags: [developer-platform]
      summary: MCP server status, endpoint URL and the tools available to me
      x-permissions: [mcp.use]
      x-entitlement: mcp
      x-cost: { base: 2 }
      responses:
        '200':
          description: Settings
          content:
            application/json:
              schema: { $ref: '#/components/schemas/McpSettings' }
        '401': { $ref: '#/components/responses/Unauthorized' }
        '403': { $ref: '#/components/responses/Forbidden' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
    patch:
      operationId: updateMcpSettings
      x-slice: b
      x-write-envelope: issue-family
      tags: [developer-platform]
      summary: Enable or disable MCP, edit the per-scope tool allow-list
      x-permissions: [mcp.manage]
      x-entitlement: mcp
      x-cost: { base: 5 }
      x-idempotent: true
      parameters:
        - { $ref: '#/components/parameters/IdempotencyKey' }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/McpSettingsPatch' }
            example: { enabled: true, tool_allowlist: { admin: [] }, expected_version: 3 }
      responses:
        '200':
          description: "{ success, mcp_settings, last_sync_id }"
          content:
            application/json:
              schema:
                type: object
                required: [success, mcp_settings]
                properties:
                  success: { type: boolean }
                  mcp_settings: { $ref: '#/components/schemas/McpSettings' }
                  last_sync_id: { type: integer, format: int64 }
        '409': { $ref: '#/components/responses/Conflict' }
        '422': { $ref: '#/components/responses/ValidationFailed' }
        '401': { $ref: '#/components/responses/Unauthorized' }
        '403': { $ref: '#/components/responses/Forbidden' }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
  /v1/mcp/tools:
    get:
      operationId: listMcpTools
      x-slice: b
      tags: [developer-platform]
      summary: Catalogue of compiled-in MCP tools (name, scope, atoms, enabled per allow-list)
      x-permissions: [mcp.manage]
      x-entitlement: mcp
      x-cost: { base: 3 }
      responses:
        '200':
          description: Tools
          content:
            application/json:
              schema:
                type: object
                required: [nodes]
                properties:
                  nodes:
                    type: array
                    items: { $ref: '#/components/schemas/McpToolInfo' }
        '403': { $ref: '#/components/responses/Forbidden' }
  /v1/mcp/usage-log:
    get:
      operationId: listMcpUsageLog
      x-slice: b
      tags: [developer-platform]
      summary: MCP usage log (90 days), keyset paginated
      x-permissions: [mcp.manage]
      x-entitlement: mcp
      x-cost: { base: 10 }
      x-draqen-paginated: true
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - name: tool
          in: query
          schema: { type: string }
        - name: user_id
          in: query
          schema: { type: string, format: uuid }
        - name: outcome
          in: query
          schema: { $ref: '#/components/schemas/McpOutcome' }
        - name: since
          in: query
          schema: { type: string, format: date-time }
      responses:
        '200':
          description: Page
          content:
            application/json:
              schema:
                type: object
                required: [nodes, page_info]
                properties:
                  nodes:
                    type: array
                    items: { $ref: '#/components/schemas/McpUsageEntry' }
                  page_info: { $ref: '#/components/schemas/PageInfo' }
        '403': { $ref: '#/components/responses/Forbidden' }
  /mcp:
    post:
      operationId: mcpRpc
      x-slice: b
      x-write-envelope: bare
      tags: [developer-platform]
      summary: MCP streamable HTTP endpoint (JSON-RPC 2.0, stateless, JSON responses only)
      x-permissions: [mcp.use]
      x-entitlement: mcp
      x-cost: { base: 1 }
      x-internal: false
      parameters:
        - name: MCP-Protocol-Version
          in: header
          schema: { type: string, example: '2025-06-18' }
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/JsonRpcRequest' }
      responses:
        '200':
          description: JSON-RPC response (tool errors are results with isError=true, protocol errors are JSON-RPC errors)
          content:
            application/json:
              schema: { $ref: '#/components/schemas/JsonRpcResponse' }
        '202': { description: Notification accepted, no body }
        '401':
          description: Missing or invalid token; `WWW-Authenticate` points to the protected-resource metadata
          headers:
            WWW-Authenticate: { schema: { type: string } }
        '403': { $ref: '#/components/responses/Forbidden' }
        '429': { $ref: '#/components/responses/RateLimited' }
    get:
      operationId: mcpStreamNotSupported
      x-slice: b
      tags: [developer-platform]
      summary: Server-initiated stream is not offered at launch
      x-permissions: [none]
      security: []
      responses:
        '405': { description: Method not allowed, header Allow POST }
  /.well-known/oauth-protected-resource:
    get:
      operationId: getOAuthProtectedResourceMetadata
      x-slice: c
      tags: [developer-platform]
      summary: RFC 9728 metadata for /mcp
      security: []
      x-permissions: [none]
      responses:
        '200':
          description: Metadata
          content:
            application/json:
              schema:
                type: object
                required: [resource, authorization_servers]
                properties:
                  resource: { type: string, format: uri }
                  authorization_servers:
                    type: array
                    items: { type: string, format: uri }
                  scopes_supported:
                    type: array
                    items: { type: string, enum: [read, write, admin] }
                  bearer_methods_supported:
                    type: array
                    items: { type: string, enum: [header] }
components:
  schemas:
    VersionInfo:
      type: object
      required: [api_version, build, released_at, min_sdk]
      properties:
        api_version: { type: string, pattern: '^\d+\.\d+\.\d+$' }
        build: { type: string }
        released_at: { type: string, format: date-time }
        min_sdk:
          type: object
          required: [js, python, go]
          properties:
            js: { type: string }
            python: { type: string }
            go: { type: string }
        deprecations_url: { type: string, format: uri }
    ApiUsage:
      type: object
      required: [window, limits, series, top_endpoints]
      properties:
        window: { type: string, enum: [24h, 7d, 30d] }
        limits:
          type: object
          required: [requests_per_hour, cost_per_hour, max_request_cost, plan_multiplier]
          properties:
            requests_per_hour: { type: integer }
            cost_per_hour: { type: integer, format: int64 }
            max_request_cost: { type: integer }
            plan_multiplier: { type: number }
        current:
          type: object
          description: live bucket levels from rate_limit_buckets for the calling subject
          properties:
            requests_remaining: { type: integer }
            cost_remaining: { type: integer, format: int64 }
            reset_at: { type: integer, format: int64, description: UTC epoch ms }
        series:
          type: array
          items:
            type: object
            required: [hour, requests, cost, throttled]
            properties:
              hour: { type: string, format: date-time }
              requests: { type: integer }
              cost: { type: integer, format: int64 }
              throttled: { type: integer }
              deprecated_calls: { type: integer }
        top_endpoints:
          type: array
          items:
            type: object
            properties:
              operation_id: { type: string }
              requests: { type: integer }
              cost: { type: integer, format: int64 }
    McpSettings:
      type: object
      required: [enabled, endpoint_url, tool_allowlist, version]
      properties:
        enabled: { type: boolean }
        include_restricted: { type: boolean, default: false, description: R2-S4; false means security-level issues never reach any tool }
        include_internal: { type: boolean, default: false, description: R2-S4; false means internal comments and fields never reach any tool }
        preset: { type: string, enum: [read_only, triage, support, full, custom], description: derived from the allow-list; not stored }
        endpoint_url: { type: string, format: uri, example: 'https://acme.draqen.example/mcp' }
        tool_allowlist: { $ref: '#/components/schemas/McpAllowlist' }
        calls_per_hour: { type: [integer, 'null'], minimum: 1 }
        available_tools:
          type: array
          description: tools the calling credential may use (scope and allow-list applied); present on GET only
          items: { type: string }
        version: { type: integer }
        updated_at: { type: string, format: date-time }
    McpAllowlist:
      type: object
      properties:
        read: { type: array, items: { type: string } }
        write: { type: array, items: { type: string } }
        admin: { type: array, items: { type: string } }
    McpSettingsPatch:
      type: object
      required: [expected_version]
      properties:
        enabled: { type: boolean }
        include_restricted: { type: boolean, description: needs mcp.manage and acknowledge_warning=true when turned on }
        include_internal: { type: boolean, description: needs mcp.manage and acknowledge_warning=true when turned on }
        acknowledge_warning: { type: boolean }
        preset: { type: string, enum: [read_only, triage, support, full], description: fills tool_allowlist; ignored when tool_allowlist is also sent }
        tool_allowlist: { $ref: '#/components/schemas/McpAllowlist' }
        calls_per_hour: { type: [integer, 'null'], minimum: 1 }
        expected_version: { type: integer }
    McpToolInfo:
      type: object
      required: [name, scope, description, enabled]
      properties:
        name: { type: string }
        title: { type: string }
        description: { type: string }
        scope: { type: string, enum: [read, write, admin] }
        atoms: { type: array, items: { type: string }, description: derived from operations.json (the backing operation's x-permissions), never hand-written (A17) }
        read_only: { type: boolean, description: MCP tool annotation readOnlyHint (D-05) }
        destructive: { type: boolean, description: MCP tool annotation destructiveHint; true for delete_comment, save_customer and any tool that removes or overwrites (D-05) }
        enabled: { type: boolean }
    McpOutcome:
      type: string
      enum: [ok, denied_scope, denied_allowlist, denied_permission, not_found, validation_failed, gate_failed, ratelimited, error]
    McpUsageEntry:
      type: object
      required: [id, created_at, user_id, tool, outcome, duration_ms]
      properties:
        id: { type: string, format: uuid }
        created_at: { type: string, format: date-time }
        user_id: { type: string, format: uuid }
        credential_kind: { type: string, enum: [api_key, oauth] }
        credential_id: { type: [string, 'null'], format: uuid }
        client_name: { type: [string, 'null'] }
        tool: { type: string }
        outcome: { $ref: '#/components/schemas/McpOutcome' }
        duration_ms: { type: integer }
        cost: { type: integer }
        target_count: { type: integer, minimum: 0, maximum: 32767, description: Number of resolved targets; no identifier is ever stored or returned (R2-S6) }
        request_id: { type: string }
    JsonRpcRequest:
      type: object
      required: [jsonrpc, method]
      properties:
        jsonrpc: { type: string, const: '2.0' }
        id: { type: [string, integer, 'null'] }
        method: { type: string, examples: [initialize, tools/list, tools/call, ping] }
        params: { type: object, additionalProperties: true }
    JsonRpcResponse:
      type: object
      required: [jsonrpc]
      properties:
        jsonrpc: { type: string, const: '2.0' }
        id: { type: [string, integer, 'null'] }
        result: { type: object, additionalProperties: true }
        error:
          type: object
          required: [code, message]
          properties:
            code: { type: integer }
            message: { type: string }
            data: { type: object, additionalProperties: true }
```
The block above is the whole `contract/developer-platform.yaml`. `PageInfo`, `Problem`, parameters and shared responses come from `_base.yaml` (F2).

### 4.x Contract notes for the menu pass (batch 33, proposals awaiting owner)
The fragments in `draqen-api/contract/*.yaml` stay placeholders until the paste check (U39); nothing in that repo is edited by the menu pass. When each fragment is pasted, the owning feature doc is the source and carries these operations (all `x-slice` as listed; the paste check order and banner rules are unchanged):
| Operation id | Fragment (owner doc) | Slice | Note |
|---|---|---|---|
| `cloneIssue` `POST /v1/issues/{ref}/clone` | `issues.yaml` (F04 4.12, 4.13) | ff | new atom `issue.clone`; `Idempotency-Key` required |
| `markDuplicate` `POST /v1/issues/{id}/mark-duplicate` | `issues.yaml` (F05 contract; canonical) | a | F04 `markIssueDuplicate` `duplicate-of` is an alias with standard `deprecated: true` plus `x-draqen-deprecated`; proposal: the paste check accepts the alias path only when it carries `x-alias-of: markDuplicate` (same body, same handler) and counts it once in `operations.json` |
| `getIssueMarkdown` `GET /v1/issues/{id}/markdown` | `issue-detail.yaml` (F05) | a | `text/markdown` response; the explorer shows it as text |
| `getIssueFieldConfig` query `for=menu` | `fields.yaml` (F06 4.1) | launch | additive query parameter |
| `getCreateContext` and capabilities `limits.estimate_options` | `issues.yaml`, `issue-detail.yaml` | ff | additive response field |
| `listDrafts` filters, `getDraftCounts` | `issues.yaml` (F04) | ff | `me.drafts.manage` |
| `createFavoriteFolder`, `renameFavoriteFolder`, `removeFavoriteFolder`, `moveFavoriteFolder`; `FavoriteCreate.folder_id`, `FavoriteMove.folder_id`, `FavoritePage` `oneOf` | `triage-home.yaml` (F09) | launch | `me.favorites.manage` |
| `duplicateView`, `setViewOwner`, `moveView`, `exportViewCsv`; `View.insights` | `views.yaml` (F07) | launch (insights: after) | `export.view` for CSV |
| `queryIssueViewInsights` `POST /v1/issue-views/insights` | `issue-views.yaml` (F08) | after | entitlement `view_insights`, cost 25 |
| `convertIssueToProject` `POST /v1/issues/{ref}/convert-to-project` | `issues.yaml` (F04; moved from `projects.yaml` by the owner answer of Dec 15 2026) | after | atom `issue.convert`; undoable |
| `listCycles` params `order`, `fields=picker` | `cycles.yaml` (F11) | launch | additive |
| `setReminder`, `cancelReminder`, `listReminders` | `notifications.yaml` (F17) | a | `x-permissions` changes from `me.favorites.manage` to `me.reminders.manage` (effect: custom roles must grant the new baseline atom; customers and guests no longer hold a reminder atom, which matches the UI because the customer portal has no reminders) |
CLI and MCP names (generated from `operations.json`, nothing hand-written): `dq issue clone`, `dq issue mark-duplicate`, `dq issue markdown`, `dq favorite folder ...`, `dq view duplicate|owner|move|export`, `dq reminder set|cancel|list`; MCP tools follow the operation ids and the write-confirmation rule of 8.9. The contract drift check (U37) fails if a doc operation above is missing from the pasted fragment.


## 5. Events, notifications, webhooks, realtime

- Emitted (existing names only): `mcp.settings_changed` (on every `PATCH /v1/mcp`; payload `enabled bool, tools str[]` where `tools` = union of allow-listed tool names), `api_key.created|rotated|revoked` and `oauth_*` (emitted by identity when the MCP page creates keys or OAuth applications; this feature only passes `audience='mcp'`).
- **No new events** and no addendum files (`catalogs/addenda/F28-*.md` not needed). MCP tool calls and API usage are metrics/log tables, not events (high volume, same treatment as `webhook_deliveries`). Writes performed through MCP carry envelope `origin.type='mcp'`; through the CLI `origin.type='cli'` (header `X-Draqen-Client: cli`, informational for audit, never used for authorisation); through SDKs `api`.
- Consumed: none. Realtime: the explorer and CLI do not use SSE. SDKs expose `events.subscribe(sinceSyncId)` (JS and Go only) wrapping `GET /v1/events` and `GET /v1/events/poll`; owned by the realtime stream, SDK just forwards.
- Webhook consumers: SDK helpers in 8.5-8.7 verify `Draqen-Signature` (covers delivery id, attempt and timestamp) and the header timestamp (never the body `webhook_timestamp`); payload types (`WebhookEvent<Model>`) are generated from the webhook schemas in `contract/webhooks.yaml` (stream 9) via `components.schemas.WebhookPayload*` and OpenAPI 3.1 `webhooks:` section.

## 6. Permissions and visibility

| Operation | Atom (existing) | Scope | Member types |
|---|---|---|---|
| `GET /v1/openapi.json`, `/explorer` | `api.explorer.use` | workspace | internal (roles OW AD DV DL QA PM) |
| `GET /v1/api/usage` | `api.usage.read` (workspace subject); `subject=me` needs only authentication and returns the caller's own rows only (RLS note on `api_usage_hourly`, R-F28-3) | workspace | internal admin roles |
| `POST /v1/explorer/token` | `api.explorer.use`, first-party session only (D-06) | workspace | internal |
| `GET /v1/mcp` | `mcp.use` | workspace | internal (not customer/guest) |
| `PATCH /v1/mcp`, `/v1/mcp/tools`, `/v1/mcp/usage-log` | `mcp.manage` | workspace | OW AD |
| `POST /mcp` | `mcp.use` plus per-tool atoms | workspace | internal |
| Create keys, Applications (identity) | `apikey.personal.manage`, `apikey.workspace.manage`, `oauth_app.manage`, `oauth.authorize` | | |
| CLI config export/import | `config.export`, `config.import`, `blueprint.export`, `blueprint.import`, `blueprint.apply`, `blueprint.manage` | | |
| CLI import runner | `import.create`, `import.read`, `import.rollback`, `import.bypass_gates` (private path with bypass) | | |
| CLI admin tasks | the atom of the underlying endpoint; instance operations need instance atoms (`instance.plan.assign`, `instance.health.read`, `instance.audit.read`) | | |

Rules: a token's effective permission = owner permissions ∩ scope mapping ∩ team restriction (`01` 3.21); MCP and CLI never widen it. Customers and guests have no `mcp.use`, `api.explorer.use` or `apikey.*` (matrix columns CU, GU empty). Security-level (S1) filtering and customer-visibility predicates apply identically because tools call the same services. Audit level: `mcp.manage` actions `security` (per catalogue), tool calls `log` via `mcp_usage_log`. API usage `subject=workspace` lists subject ids as user ids only (no key secrets, no IPs).

## 7. Business rules and edge cases

**Assembly and contract**
- RULE-1 `dq contract merge` is deterministic: same inputs, byte-identical `contract/out/openapi.yaml` (sorted keys per a fixed order, LF, 2 spaces). **`openapi.yaml` is generated in CI and is not committed** (D-14, matches `12-api-conventions.md` top note); CI lints the **merged** file, never the fragments alone, and the SDK and docs jobs consume the CI artefact. A drift check generates the error-code list from `common.yaml` and compares it with conventions section 7 (U37).
- RULE-2 A path+method may appear in exactly one module file; a duplicate fails with `E_PATH_CONFLICT <path> <methodA> in <fileA>, <fileB>`.
- RULE-3 Component names are unique across modules except shared ones defined only in `_base.yaml`; a module component with a clashing name must be renamed with the module prefix (`Issue` stays in `issues`; others reference it with `$ref: 'issues.yaml#/components/schemas/Issue'`, resolved by the merge tool into `#/components/schemas/Issue`). Dangling `$ref` fails the merge.
- RULE-4 `operationId` is unique, camelCase, `<verb><Noun>` (`listIssues`, `updateIssue`); the tag is the SDK resource; a verb prefix decides the SDK method (`list`, `get`, `create`, `update`, `delete`, `archive`, `restore`, otherwise the verb itself).
- RULE-5 Operations with `x-internal: true` (instance admin, edge integration callbacks, email inbound, health) appear in `openapi.yaml` but not in `openapi.public.yaml`; SDKs, explorer, docs and mock use the public file only.
- RULE-6 Release gate: `dq contract diff --base <last release tag> --fail-on breaking` must pass. Breaking = removed path/method/param/required response field, narrowed type, new required request field, removed enum value in a request, changed meaning of an error code, removed header. Allowed: new optional fields, new endpoints, new enum values in responses, new optional params. Exceptions only via `contract/breaking-allow.yaml` (entry: `operation_id`, `reason`, `approved_by_id`, `expires`); allowed solely for operations tagged `x-draqen-stability: beta`.
- RULE-7 Every operation has examples (request and 2xx response) so the mock server answers it; lint fails otherwise.

**SDK behaviour (identical in all three languages; proven by the conformance suite, U16)**
- RULE-8 Auth: API key (`dq_...`) or OAuth access token or `tokenProvider` callback; sent as `Authorization: Bearer`. Workspace from the credential, or `X-Draqen-Workspace` when `workspace` is configured; a mismatch and an unknown slug answer the same `403 forbidden` (R2-O11). Defaults from env: `DRAQEN_API_KEY`, `DRAQEN_WORKSPACE`, `DRAQEN_BASE_URL`. **Host binding (CLI, AN-17):** `DRAQEN_API_KEY` is sent only to the host of the active profile or of `DRAQEN_BASE_URL` **when that host is in the profile list**; any other host needs `--allow-host <host>` (logged to stderr); `--base-url` to an unlisted host with a stored credential is refused. A key is never logged; the logger redacts `Authorization`, `dq_*` and `client_secret`.
- RULE-9 Retries: up to 3 retries (configurable 0-6). Retry on network errors, 408, 429, 502, 503, 504. Delay = `Retry-After` seconds when present, else for 429 with `X-RateLimit-Requests-Reset` / `X-RateLimit-Complexity-Reset` (epoch ms) the time until the nearest reset (capped at `maxRetryDelay`, default 60 s), else exponential backoff `min(8s, 0.5s * 2^n)` with full jitter. `cost_exceeded` is **never retried** (conventions section 7: the request itself is over the per-request cap of 10,000; the SDK throws `CostExceededError` immediately and the pager lowers `first`, RULE-35a); `ratelimited` (429 with `Retry-After`) is the retryable case. `409 replay_unavailable` (reveal-once replay) is never retried and raises `ReplayUnavailableError`. `5xx` other than 502/503/504 is not retried. GET/DELETE/PUT retry freely; POST/PATCH retry only because the SDK always sends an `Idempotency-Key` (RULE-11).
- RULE-10 Proactive throttle (opt-in `throttle: true`, default on for the CLI and iterators): when `X-RateLimit-Requests-Remaining` or `X-RateLimit-Complexity-Remaining` is below 5% the client waits until reset before the next request of the same client instance. Never throws for waiting alone.
- RULE-11 Idempotency: every POST/PATCH gets `Idempotency-Key` = UUIDv7 generated once per logical call and reused on every retry; caller may pass `idempotencyKey`. `409 idempotency_key_reuse` raises `IdempotencyKeyReuseError`; **one key per logical mutation** (a network retry resends the same key; a gate-failed retry with added fields is a changed body, a new mutation, and gets a **new** key, RULE-14, batch 17 D2); for `save_*` MCP tools the key is derived from (credential, tool, canonical arguments, 60 s bucket) (proposal, R2-O5); `409 request_in_progress` is retried after `Retry-After` (counts against retry budget).
- RULE-12 Concurrency: mutations take `expectedVersion`; `409 conflict` raises `ConflictError` with `.current` (the server object). Helper `update_with_retry(id, fn, maxAttempts=3)` re-reads, applies `fn` to the fresh object and retries with the new version.
- RULE-13 Typed errors (class hierarchy under `DraqenError{status, code, message, requestId, fields[], extensions, headers}`): `AuthenticationError` (401 `unauthenticated`), `PermissionError` (403 `forbidden`), `NotFoundError`, `ValidationError` (`validation_failed`, `.fields`), `ConflictError`, `GateFailedError` (422 `gate_failed`, `.gate{ruleId, message, missing[{field, reason}]}`), `RateLimitedError` (`.retryAfterMs`, `.limits`), `CostExceededError`, `EntitlementRequiredError` (`.feature`), `InternalError`, plus `ConnectionError`/`TimeoutError`. Unknown `code` -> `DraqenError` with the raw code. Subclass chosen by `code`, falling back to status.
- RULE-14 Gate recovery: `issues.update(id, patch, { onGateFailed })`: on `GateFailedError` the callback receives the error and returns extra fields (or `null` to rethrow); the SDK re-sends **one** PATCH containing the original patch plus the returned fields (one atomic request, `12` section 6, C17), with a new idempotency key. At most one recovery attempt.
- RULE-15 Identifiers: anywhere an issue id is taken the SDK accepts a UUID string or `DQ-123` (case-insensitive; normalised to upper case; regex `^[A-Za-z][A-Za-z0-9]*-[1-9][0-9]*$`); helpers `parseIdentifier(s) -> {teamKey, number}` and `isIdentifier(s)`. `GET` that answers `{ "moved_to": "WEB-9" }` is followed once automatically (`followMoved` default true); the result exposes `requestedIdentifier`. A UUID is never case-changed. Invalid input raises `ValidationError` client-side (`code: invalid_identifier`) without a request.
- RULE-16 Pagination: `list*` returns a lazy pager. Iterating fetches pages of `pageSize` (default 100, max 250) using `after`; `.pages()` yields raw pages with `page_info`; `.toArray({limit})` stops early; `count=true` is opt-in. Cursors are opaque; the SDK never parses them. A pager is single-use; `limit` stops requests as soon as satisfied. Default order for sync loops is `updated_at` and documented.
- RULE-17 Filter builders emit exactly the JSON of `12` section 5 (`and`, `or`, comparators, relative durations, `custom_fields.<key>`, `every`/`none`). For `GET` the filter is URL-encoded; when the encoded URL would exceed 6000 characters the SDK switches to `POST /v1/issues/query` transparently. Typed builders reject comparators not valid for a field type at compile time (JS/Go) or via type hints and runtime check (Python).
- RULE-18 Unknown enum values from the server never crash deserialisation (kept as raw string / `Unknown` variant). Unknown response fields are preserved in `.extra` / `additional`.
- RULE-19 Webhook verification (X4).
  - HMAC-SHA256 with the webhook secret over the signing string `<Draqen-Delivery>.<Draqen-Delivery-Attempt>.<Draqen-Timestamp>.<raw body bytes>`, hex, constant-time compare with `Draqen-Signature` (attempt number and timestamp are therefore covered). `Draqen-Timestamp` is integer **milliseconds** since the epoch.
  - Example `verify(rawBody, headers, secret)` in JS, Python and Go builds that string exactly, and `WebhookVerificationError.reason` adds `bad_attempt` (header missing or not a positive integer).
  - Helper `dedupeKey(headers) = Draqen-Delivery + ':' + Draqen-Delivery-Attempt` for per-attempt logs, while idempotent processing dedupes on `Draqen-Delivery` alone.
  - After the signature check, reject when `abs(now - Draqen-Timestamp) > toleranceMs` (default 60 000; the header is signed and fresh per attempt; the body `webhook_timestamp` is old by design on retries and is never used for staleness), then parse JSON.
  - Returns a typed event or throws `WebhookVerificationError{reason: bad_signature|stale|malformed|missing_header}`.
  - Secret rotation: `verify(body, headers, [secretNew, secretOld])` tries each.
- RULE-20 Rate-limit headers are surfaced on every response object (`response.rateLimit{requests{limit,remaining,resetAt}, complexity{...}, complexityCost}`) and on errors.
- RULE-21 Every request sends `User-Agent: draqen-<lang>/<sdk-version> <runtime>` and `X-Draqen-Client: sdk-<lang>`; no telemetry beyond this.

**CLI**
- RULE-22 `dq` never prompts when stdin/stdout is not a TTY or `--yes`/`DQ_NONINTERACTIVE=1`; destructive commands (`delete`, `import rollback`, `admin ...`) need `--yes` then.
- RULE-23 Exit codes: 0 ok; 1 generic; 2 usage; 3 authentication; 4 permission; 5 not found; 6 validation; 7 conflict; 8 `gate_failed`; 9 rate limited (after retries); 10 network/timeout; 11 entitlement required. Errors print `Problem` as JSON to stderr with `--output json`.
- RULE-24 Credentials (B5): each stored credential is **bound to its host**; it is sent only to that host (`http` is allowed for loopback only), and the transport **strips `Authorization` on a cross-host redirect** (tested). OS keychain (macOS Keychain, Windows Credential Manager, libsecret) with fallback file `~/.config/dq/credentials.json` mode 0600; `DRAQEN_API_KEY` env wins when its host condition of RULE-8 holds, and is ignored by `dq mcp serve`. Profiles in `~/.config/dq/config.toml`.
- RULE-25 `dq config export` produces a blueprint package that never includes secrets, keys, users, issues, customers, webhook URLs or integration credentials (server enforces; CLI additionally scans the file for `dq_` and `whsec_` patterns and aborts).
- RULE-26 `dq import run` default path is `private_fast` only when the caller holds `import.bypass_gates` and passes `--private`; otherwise `public_api` (honours gates and rate limits). Dry-run first is recommended: `--dry-run` never mutates.
- RULE-27 (D-10) Instance and operator commands (`admin`, `dev`, `import local`) are **not in `dq`**; they live in the separate binary `draqen-ops` (8.8), which refuses to run against a URL not in the profile's `trusted_hosts`, prints the target (host, workspace, plan) before executing and audits every run. `dq` is API-only: it never opens a database connection.

**MCP**
- RULE-28 Auth and credential kinds (D-04, R2-S5).
  - `/mcp` accepts only a key with `audience='mcp'` and an OAuth grant with audience `mcp` (client `dqc_mcp` or any approved app). The consent screen is always shown and remembered per (client, workspace, audience, scope set).
  - `/mcp` refuses session (Firebase) tokens, `explorer` tokens and `audience='api'` keys with `403 key_audience_mismatch`.
  - A key with `audience='mcp'` or a grant with audience `mcp` on `/v1/*` answers `403 forbidden` with `code: key_audience_mismatch`.
  - Missing or invalid credential: `401` with `WWW-Authenticate: Bearer resource_metadata="<origin>/.well-known/oauth-protected-resource"`.
  - The credential-kind by endpoint matrix lives in `12-api-conventions.md` section 7; one table-driven test in U23 and F19-22 asserts it.
- RULE-29 Order of checks per `tools/call`: protocol validity -> workspace `mcp_settings.enabled` and entitlement `mcp` -> `mcp.use` -> tool exists -> credential scope allows `tool.Scope` (`read`⊂`write`⊂`admin`) -> `tool_allowlist[tool.Scope]` contains the name -> **visibility ceiling** (`internal/mcp/facade`: `include_restricted` and `include_internal` false by default, applied **in addition to** the user's own atoms; R2-S4) -> rate limit -> input validation -> service call (which applies atoms, security levels, customer predicates). Each failure maps to a distinct `outcome` in the usage log.
- RULE-30 `tools/list` returns only tools passing the scope and allow-list checks for this credential (so the model never sees forbidden tools); `tools/call` of a hidden tool returns result `isError: true` text `tool_not_available` (not a JSON-RPC error).
- RULE-31 Human references (resolved server-side by `refs.Resolver`, case-insensitive, one query each): issue = UUID or `DQ-123` or old key; team = key (`DQ`), name or UUID; user = `me`, name, email, `@handle` or UUID; status = name within the issue's team workflow (or `type:started` etc.); label = name; project = name, slug or UUID; cycle = number, name, `current`, `next`, `previous`; milestone = name; customer = name or domain. Ambiguity returns `isError` with `ambiguous_reference` and up to 5 candidates `{id, label}`; no match returns `reference_not_found` with "did you mean" (trigram top 3). Resolution honours the actor's visibility through the **same visibility facade as the tools** (A17, D-08): resolver suggestions ("did you mean") and ambiguity candidates are produced only from objects the actor may see, so an invisible object is "not found" and never appears as a candidate; `moved_to`, candidates, suggestions and `search_documentation` results pass through the same facade and the ceiling of RULE-29 (an invisible target answers `not_found`); the usage log keeps only `target_count`.
- RULE-32 `save_*` tools create when `id` absent and update when present (Linear semantics); omitted fields unchanged, `null` clears; `patch` replaces a text region of the description (`{old, new}` pairs, each `old` must match exactly once, else `patch_no_match`/`patch_ambiguous`). Rich text in/out is Markdown (ADR-007). **Writes that publish customer-visible text** (`save_comment_public`, `save_customer`) are separate opt-in tools; remote images in Markdown are stripped on write; every `save_*` call carries an idempotency key derived from (credential, tool, canonical arguments, 60 s bucket) so a model retry cannot double-create (derivation is a proposal, R2-O5).
- RULE-33 `gate_failed` from a write tool returns `isError: true`, `structuredContent: {code:"gate_failed", gate:{rule_id, message, missing:[{field, reason}]}}`, text "Transition blocked: <message>. Retry save_issue with: <fields>". The tool accepts the missing fields in the same call, so the retry is a single atomic call.
- RULE-34 Output limits: list tools default 50, max 100 items; text results capped at 100 KB (truncated with `next_cursor` / `truncated: true`); descriptions longer than 20 KB truncated with a marker unless `full: true`. Output includes `url` and `identifier` for every issue so agents can cite.
- RULE-35a Cost cap (X7, Nov 20): the include multiplier applies per parent object, so `first=250` with any to-many `include` (computed 13,250 > 10,000) is rejected before execution with the existing `cost_exceeded`. SDK pagers and the MCP server must pre-compute the declared cost from `first` and `include` and lower `first` until it is <= 10,000 (e.g. 250 -> 185 with one 50-child include), never retry an unchanged `cost_exceeded`.
- RULE-35 Rate limits: MCP calls draw from the **user's** bucket (shared with keys) and from the endpoint bucket `endpoint:mcp` (default 600 tool calls/hour per user, instance config `api.rate_limits.mcp_calls_per_hour`, plan multiplier applies, optional lower workspace cap `mcp_settings.calls_per_hour`). A **per-workspace MCP cap** (proposed default, UNVERIFIED: `mcp_settings.calls_per_hour` or the instance default `api.rate_limits.mcp_workspace_calls_per_hour`) and **reserved concurrency for `/mcp`** keep MCP from starving the API on the shared Lambda (R2-X6). On limit: tool result `isError` `ratelimited` with `retry_after_s`, HTTP stays 200 for tool calls but `429` + `Retry-After` for non-tool methods spamming. Costs: the same cost model as REST.
- RULE-36 Usage log row written for every `tools/call` (all outcomes); batched; never contains arguments, content or an argument hash, only `target_count` (R2-S6). Disabling MCP takes effect within 30 s (settings cache TTL 30 s plus invalidation via SSE `sys` channel `cache-invalidator`).
- RULE-37 Stateless: no `Mcp-Session-Id`, no server push; `initialize` returns `protocolVersion` (supports `2025-06-18` and `2025-03-26`), `capabilities: {tools: {listChanged: false}}`, `serverInfo {name:"draqen", version: api_version}`, and `instructions` text (reference syntax, `save_*` semantics, pagination).
- RULE-38 Customer/guest principals receive `403`; app users are allowed when their role holds `mcp.use`.

**Explorer and spec**
- RULE-39 `/explorer` and `GET /v1/openapi.json` need a session or token with `api.explorer.use`; unauthenticated requests redirect to login (UI) / 401 (API). The embedded public spec (8.4) is one static document and carries **no per-plan annotation**; entitlement information comes from `GET /v1/capabilities` (authenticated), which the explorer and the docs site read.
- RULE-40 Explorer (D-06, R2-O5).
  - Try-it uses a **short-lived scoped explorer token** (`POST /v1/explorer/token`, `api_keys.kind='explorer'`, `Principal.Kind='explorer'`, <= 15 min, scope `read`; `write` only after the user turns on "Allow write requests" and the guard dialog, resets on reload). Minting is limited to 10 per session per hour (proposal, UNVERIFIED) and expired explorer rows are purged by the session job.
  - The explorer renders in a **sandboxed iframe with an opaque origin** (`sandbox="allow-scripts"`, no `allow-same-origin`); the token reaches it by `postMessage` and is sent as Bearer to the API origin only (no arbitrary server field). The page never gives the session token to Scalar and there is no "use my API key" input.
  - **Explorer tokens are denied on every `x-mints-secret` operation and on `createExplorerToken` itself.**
  - The rate-limit bucket is chosen server-side from the credential type (`explorer`), not from a client header; `X-Draqen-Client: explorer` is informational. Scalar is **self-hosted from the app bundle and version-pinned**; the iframe route has a strict CSP (no remote scripts, `connect-src` the API origin). Non-GET requests are blocked client-side until the toggle (defence in depth; the server enforces the token scope).

**Versioning**
- RULE-41 Single major `/v1`. API semver `MAJOR.MINOR.PATCH`: MINOR bumps on any additive contract change, PATCH on behaviour fixes. Every response carries `X-Draqen-Api-Version`. SDK versions are `<major>.<api minor>.<sdk patch>` (JS/Python/Go share MAJOR.MINOR with the API at release time).
- RULE-42 Deprecation: operation or field marked `deprecated: true` plus `x-draqen-deprecated: {since, sunset, replacement, note}`. The sunset date is at least **180 days and 2 minor releases** after `since`. While deprecated every response of that operation carries `Deprecation: @<epoch seconds>` (RFC 9745), `Sunset: <HTTP-date>` and `Link: <changelog-url>; rel="deprecation"`. Removal only in a new major (`/v2`), never within v1. Metric `deprecated_calls` counts per operation and workspace (admins see it in the usage panel).
- RULE-43 SDK minimum supported version = oldest SDK that works with all non-sunset operations; `GET /v1/version` publishes `min_sdk`; SDKs warn once (logger) when below it, never throw.
- RULE-44 Changelog entries are generated from `dq contract changelog` (oasdiff changelog) and edited by hand; one file per release with sections Added, Changed, Deprecated, Fixed, and a machine-readable front matter (`api_version`, `released_at`, `breaking: false`).

**Mock**
- RULE-45 `dq mock` serves every public operation from its `examples` (first example named `default`), validates request bodies against the schema (400 with `Problem` on mismatch), honours pagination (`after` cursor over an example list, `has_next_page` false at the end), emits rate-limit headers with fixed values, and returns error examples when header `Prefer: code=<status>` or `Prefer: example=<name>` is sent (e.g. `gate_failed`, `conflict`, `ratelimited`). `--stateful` keeps an in-memory store seeded from `contract/examples/<module>/seed.json` so create/update/get round-trips work; resets with `POST /__reset`.

## 8. Backend design

### 8.1 Repository layout

Decided batch 48 (B48-1, B48-2): canonical extension names are `x-permissions` (list), `x-cost` (object, `base` is the former `x-rate-cost`), `x-entitlement`, `x-internal`, `x-draqen-paginated`, `x-draqen-filter`, `x-draqen-stability`, `x-draqen-deprecated`, `x-draqen-module`, `x-alias-of`, `x-age`; deprecation uses standard `deprecated: true` plus `x-draqen-deprecated`; `x-rate-limit` stays out until R2-O5 is verified. Merged output is generated in `contract/out/` (git-ignored), never committed. Other feature docs (for example F17, F08) still use the singular alias forms; F00-U74 rewrites them.
```text
draqen-api/
  contract/
    _base.yaml  <module>.yaml ...  developer-platform.yaml
    examples/<module>/<operationId>.<name>.json   seed.json
    breaking-allow.yaml
    out/   # git-ignored: openapi.yaml, openapi.public.yaml, openapi.json, operations.json are generated here, never committed (B48-2)
  .spectral.yaml                                        # lint ruleset
  tools/contract/                                       # module github.com/draqen/draqen-api/tools/contract
    main.go  merge/{load.go,paths.go,components.go,refs.go,emit.go,public.go}
    lint/{spectral.go,rules_go.go}  diff/{oasdiff.go,policy.go}  changelog/{render.go}
  cmd/dq/                                               # CLI (section 8.8)
  internal/devplatform/{version.go,usage.go,mcp_settings.go,mcp_usage_log.go,openapi_doc.go,routes.go}
  internal/mcp/
    server/{handler.go,jsonrpc.go,initialize.go,tools_list.go,tools_call.go}
    auth/{principal.go,scope.go,metadata.go}
    settings/{cache.go,store.go}   usage/{sink.go,batch.go}   ratelimit/mcp.go
    refs/{resolver.go,issue.go,team.go,user.go,status.go,label.go,project.go,cycle.go,suggest.go}
    tools/{index.go,issues_read.go,issues_write.go,comments.go,teams_users.go,projects.go,cycles.go,statuses_labels.go,documents.go,customers.go,attachments.go,docs_search.go,fields_views.go}
    format/{markdown.go,truncate.go,structured.go}
draqen-sdks/                                            # separate repo(s); see 8.5-8.7
  conformance/{cases/*.yaml, server/}                   # language-neutral test vectors + stub server (Go)
  js/ python/ go/
draqen-docs/                                            # developer docs site (Astro Starlight)
src/features/api-explorer/                              # UI
```
Files stay under ~80 lines; handlers one per file.

### 8.2 Contract merge algorithm (`tools/contract/merge`)
```text
load(_base.yaml) -> base
for f in sorted(contract/*.yaml except _base, breaking-allow):
    doc = parse(f); module = basename(f)
    for (path, item) in doc.paths:
        for method in item: key=(path,method)
            if key in seen: fail E_PATH_CONFLICT
            require op.operationId unique; require op.tags non-empty
            seen[key] = (module, op)
    for (kind, name, comp) in doc.components:
        if name in shared: ensure deep-equal or fail E_COMPONENT_REDEFINED
        elif name in merged[kind]: fail E_COMPONENT_CLASH(module, other)
        else merged[kind][name] = comp (record origin module in x-draqen-module)
rewrite every "<file>.yaml#/components/..." $ref -> "#/components/..."
verify all $ref resolve; verify security schemes exist
sort paths (by path then method order), tags (alphabetical), components (alphabetical)
write openapi.yaml; write openapi.json
public = deepcopy(merged); drop ops with x-internal=true; drop orphan components (transitive reachability)
write openapi.public.yaml
```
Lint = Spectral ruleset (`.spectral.yaml`, `extends: spectral:oas`) plus Go rules (`lint/rules_go.go`) for what Spectral cannot express:
| Rule | Check |
|---|---|
| naming | snake_case properties and query params, plural noun path segments, kebab-case path words |
| ids | every `*_id` and `id` is `format: uuid` (or `Id` ref); issue path params use `IssueRef` (uuid or identifier pattern) |
| ops | `operationId` camelCase unique; `summary` present; `x-permissions` present (list; each atom exists in `catalogs/permissions.md` seed YAML, or `none`/`self`; the singular `x-permission` is a warned alias until F00-U74); `x-entitlement` present; `x-cost.base` integer 1-10000 (`x-rate-cost` is a warned alias until F00-U74) |
| lists | collection GET has `first`,`after` (and `last`,`before`), `order_by`, response `{nodes, page_info}`, `x-draqen-paginated: true`; filterable lists reference a `*Filter` schema via `x-draqen-filter` |
| writes | POST/PATCH have the shared `IdempotencyKey` parameter; PATCH on versioned entities has `expected_version` in body; mutation 2xx is `{success, <entity>, last_sync_id}` **only for the issue family** (conventions section 6: F19 resources return the bare object, X1); `x-reveal-once` operations must not declare a replayable response; the rules are scoped to the conventions and a reviewed exemption list `.spectral-exemptions.yaml` (`operation_id`, `rule`, `reason`) covers the rest (C5) |
| errors | every operation lists 401, 403 (when permissioned), 429 via shared refs; 422 `gate_failed` where `x-gates: true`; all error bodies `application/problem+json` |
| types | `additionalProperties` defaults false on request bodies; dates `date-time` or `date`; enums documented; no inline schema deeper than 3 levels |
| examples | RULE-7 |
| deprecation | `deprecated: true` requires `x-draqen-deprecated` with `sunset >= since + 180d` |

Breaking-change detection: `diff/oasdiff.go` embeds `github.com/oasdiff/oasdiff` library, compares `openapi.public.yaml` of the base ref with the working tree, classifies per RULE-6, applies `breaking-allow.yaml`, prints a Markdown report (also posted to the MR). `changelog/render.go` renders added/changed/deprecated from `oasdiff changelog`.

### 8.3 Code generation
| Target | Generator | Output |
|---|---|---|
| Go server stubs | `oapi-codegen` (strict server) from `openapi.yaml` | `internal/api/gen` (F2) |
| UI client | `openapi-typescript` + RTK Query codegen (F4) | UI repo |
| JS SDK types | `openapi-typescript` -> `src/generated/schema.d.ts` + our own small generator `tools/sdkgen-js` emitting `src/generated/operations.ts` (operationId -> {method, path, params}) and `resources.ts` skeleton | committed |
| Python models | `datamodel-code-generator` (pydantic v2) -> `draqen/_generated/models.py`; `tools/sdkgen-py` emits `_generated/operations.py` | committed |
| Go SDK types | `oapi-codegen` models only (`-generate types`) + `tools/sdkgen-go` emitting `operations_gen.go` | committed |
Hand-written code never lives in `_generated` / `generated` folders; regeneration is `make sdk-gen`, CI fails on drift. A shared `operations.json` (operationId, method, path, path/query/header params, paginated, filter type, idempotent, permission, body schema name) is produced by `dq contract merge` (`contract/operations.json`) and is the single input to all three `sdkgen` tools and the CLI command generator.

### 8.4 Platform endpoints
```go
// internal/devplatform/version.go
func Version(w http.ResponseWriter, r *http.Request) { // ~25 lines
    v := build.Info()                                   // ldflags: api_version, build, released_at
    w.Header().Set("Cache-Control", "public, max-age=300")
    writeJSON(w, 200, VersionInfo{APIVersion: v.API, Build: v.Build, ReleasedAt: v.At, MinSDK: minSDK, DeprecationsURL: cfg.DocsURL + "/changelog#deprecations"})
}
// middleware/versionheader.go sets X-Draqen-Api-Version on every response.
// middleware/deprecation.go: looks up operationId in generated deprecations map, sets Deprecation/Sunset/Link, increments deprecated_calls.
```
`openapi.json` is embedded in the binary (`//go:embed contract/openapi.public.json`), ETag computed at init; the document is the same for every plan (no per-plan annotation; `GET /v1/capabilities` carries the entitlement information); handler checks `authz.Can(api.explorer.use)` and `entitlements.Has("api")`.

Usage query (`api_usage_hourly`, index PK covers it):
```sql
SELECT hour, sum(requests) requests, sum(cost) cost, sum(throttled) throttled, sum(deprecated_calls) deprecated_calls
FROM api_usage_hourly
WHERE workspace_id = $1 AND hour >= $2
  AND ($3::text = 'workspace' OR (subject_kind IN ('user','app_user') AND subject_id = $4))
GROUP BY hour ORDER BY hour;
```
Top endpoints come from an in-memory counter flushed to `usage_counters` (`metric='api_requests'`, `dimension='op:<operationId>'`, monthly) and are returned for the month containing the window (approximation documented).

### 8.5 JS SDK (`@draqen/sdk`, TypeScript, ESM + CJS, zero runtime deps, `fetch` based)
```ts
import { Draqen, Filter, parseIdentifier, webhooks, GateFailedError } from '@draqen/sdk'
const dq = new Draqen({ apiKey: process.env.DRAQEN_API_KEY, workspace: 'acme' })

for await (const issue of dq.issues.list({
  filter: Filter.issue({ priority: { lte: 2, neq: 0 }, state: { type: { eq: 'started' } } }),
  orderBy: 'updated_at', pageSize: 100 })) { console.log(issue.identifier, issue.title) }

const { issue } = await dq.issues.update('DQ-123', { status: 'Done' }, {
  expectedVersion: 7,
  onGateFailed: async (e) => ({ resolution: 'fixed', fix_version: '2.4' }),   // RULE-14
})
```
Layout: `src/{client.ts,transport.ts,retry.ts,errors.ts,pagination.ts,identifiers.ts,filters/{builder.ts,types.ts,duration.ts},resources/<tag>.ts,webhooks.ts,oauth/{pkce.ts,flow.ts,store.ts},generated/*}`. Resources are thin: each method is `this.t.request(op('updateIssue'), {path, query, body, opts})`; `resources/` files are generated skeletons that are **overridden** by hand-written subclasses only where ergonomics need it (`issues`, `comments`, `webhooks`). Environments: Node 20+, Deno, Bun, Cloudflare Workers, browsers (API keys discouraged in browsers: constructor throws unless `dangerouslyAllowBrowser: true`).
```ts
// transport.ts (core loop, RULE-9/10/11)
async function send(op, req, o) {
  const idem = isMutation(op) ? (o.idempotencyKey ?? uuidv7()) : undefined
  for (let attempt = 0; ; attempt++) {
    await throttle.wait()
    let res: Response
    try { res = await fetch(url, { method, headers: headers(idem), body, signal: timeout(o) }) }
    catch (e) { if (attempt < max && retryableNetwork(e)) { await sleep(backoff(attempt)); continue } throw new ConnectionError(e) }
    throttle.observe(res.headers)
    if (res.ok) return parse(res)
    const err = await toError(res)              // class by problem.code
    if (attempt < max && shouldRetry(res.status, err)) { await sleep(delay(res, attempt)); continue }
    throw err
  }
}
```
Webhook helper:
```ts
export function verify(rawBody: string | Uint8Array, headers: Headers | Record<string,string>, secret: string | string[], opts = { toleranceMs: 60_000 }): WebhookEvent {
  const sig = h(headers,'draqen-signature'); if (!sig) throw new WebhookVerificationError('missing_header')
  // signing string per RULE-19 and F19 4.4: `${delivery}.${attempt}.${timestamp}.` + raw body (shared vectors: contract/conformance/webhooks/*.json, U16)
  const base = `${h(headers,'draqen-delivery')}.${h(headers,'draqen-delivery-attempt')}.${h(headers,'draqen-timestamp')}.`
  const ok = [secret].flat().some(s => timingSafeEqual(hex(hmacSha256(s, concat(base, rawBody))), sig))   // WebCrypto; async variant verifyAsync for edge
  if (!ok) throw new WebhookVerificationError('bad_signature')
  const age = Math.abs(Date.now() - Number(h(headers,'draqen-timestamp')))   // header time in milliseconds, fresh per attempt; never body webhook_timestamp
  if (age > opts.toleranceMs) throw new WebhookVerificationError('stale')
  return JSON.parse(text(rawBody))
}
```
Express/Hono/Next adapters in `@draqen/sdk/webhooks/express|hono|next` (raw-body capture). OAuth: `oauth.authorizeUrl({clientId, redirectUri, scopes, state, codeChallenge})`, `oauth.exchangeCode`, `oauth.refresh` (rotation: **persists the new refresh token before returning**, the mitigation for the server's no-grace reuse detection, R2-O4; reuse detection surfaced as `AuthenticationError code: refresh_reuse_detected`), `TokenStore` interface (memory, file for Node).

### 8.6 Python SDK (`draqen`, PyPI; `httpx` + `pydantic>=2`)
```python
from draqen import Draqen, AsyncDraqen, Filter, GateFailedError, webhooks
dq = Draqen(api_key=os.environ["DRAQEN_API_KEY"], workspace="acme")
for issue in dq.issues.list(filter=Filter.issue(priority={"lte": 2, "neq": 0}), order_by="updated_at"):
    print(issue.identifier, issue.title)
try:
    dq.issues.update("DQ-123", status="Done", expected_version=7)
except GateFailedError as e:
    print(e.gate.message, [m.field for m in e.gate.missing])
async with AsyncDraqen() as adq:
    async for i in adq.issues.list(): ...
```
Layout `draqen/{client.py,_transport.py,_retry.py,errors.py,pagination.py,identifiers.py,filters.py,webhooks.py,oauth.py,resources/*.py,_generated/*,py.typed}`; sync and async share one `_core` with a `Transport` protocol (two thin classes). `Filter` builder is typed with `TypedDict` + overloads; `update()` takes keyword fields (mapped to the PATCH body, `None` -> JSON `null` clears, omitted unchanged via sentinel `UNSET`). Webhook helper `webhooks.verify(raw_body: bytes, headers, secret, tolerance_ms=60_000)` uses `hmac.compare_digest`. Python 3.10+, wheels pure.

### 8.7 Go SDK (`github.com/draqen/draqen-go`, Go 1.23, stdlib only + `oapi` types)
```go
c, _ := draqen.New(draqen.WithAPIKey(os.Getenv("DRAQEN_API_KEY")), draqen.WithWorkspace("acme"))
f := filter.Issue(filter.Priority.Lte(2), filter.Priority.Neq(0), filter.State.Type.Eq("started"))
for issue, err := range c.Issues.List(ctx, draqen.IssueListParams{Filter: f, OrderBy: "updated_at"}) { // iter.Seq2
    if err != nil { return err }
    fmt.Println(issue.Identifier, issue.Title)
}
upd, err := c.Issues.Update(ctx, "DQ-123", draqen.IssuePatch{Status: draqen.Set("Done")}, draqen.WithExpectedVersion(7))
var ge *draqen.GateFailedError
if errors.As(err, &ge) { fmt.Println(ge.Gate.Message, ge.Gate.Missing) }
```
`draqen.Set(v)` / `draqen.Null[T]()` / zero value = omitted (`Optional[T]` with `Set`, `Null`, `Unset`). Packages: root `draqen` (client, resources), `filter`, `webhook` (`webhook.Verify(body []byte, h http.Header, secrets ...string) (*Event, error)` plus `webhook.Handler(secret, fn) http.Handler`), `oauth`, `ident` (`Parse`, `Is`), `internal/transport`. Context-first, `*http.Client` injectable (tests, proxies), `errors.Is/As` support via sentinel types.

Tag publication: Go module tags need the module at a repo root; `draqen-sdks/go` is mirrored by a release job to `github.com/draqen/draqen-go` (git subtree split) with tag `vX.Y.Z`.

### 8.8 CLI `dq` (Go, cobra, one static binary; module `cmd/dq`)
Command tree (every `dq <resource>` command set is generated from `contract/operations.json` and hand-tuned only where noted):
| Group | Commands | Notes |
|---|---|---|
| Auth | `dq auth login [--api-key K \| --web]`, `logout`, `status`, `token`, `switch <profile>` | `--web` = OAuth auth-code + PKCE with loopback listener on `127.0.0.1:<random>` and client `dqc_cli`; scopes `read write` default |
| Raw | `dq api <METHOD> <path> [-f key=val] [--input file\|-] [--paginate] [--jq expr]` | curl-like escape hatch, uses the SDK transport (retries, idempotency) |
| Resources (generated) | `dq issue list\|get\|create\|update\|archive\|delete\|restore\|comment`, `dq team ...`, `dq project ...`, `dq cycle ...`, `dq label ...`, `dq view run <id>`, `dq webhook list\|create\|deliveries\|redeliver`, `dq key list\|create\|revoke` | flags map to body fields; `--filter '<json>'` or `--where 'priority<=2 state.type=started'` compiled by the filter builder; `DQ-123`, `me`, team keys accepted |
| Contract and tools | `dq mock`, `dq contract merge\|lint\|diff\|changelog`, `dq sdk gen`, `dq doctor`, `dq version` | developer tools that call no database; the dev environment commands (`dev`, `up`, `down`, `seed`, `migrate`) moved to `draqen-ops dev ...` (D-10); `dq doctor` checks docker, ports, Go version, DB |
| Import | `dq import start --source linear\|jira\|github\|csv --file F [--map preset] [--dry-run] [--private] [--wait]`, `import status <id> [--follow]`, `import errors <id>`, `import pause\|resume\|cancel\|rollback <id>` | public path through `/v1/imports*` only. `draqen-ops import local ...` (**not in `dq`, D-10**) runs `engine.Run` in-process against `--database-url` (self-hosted ops, private path, `import_jobs.submitted_via='ops'`, needs an import grant, audit with the operator id) |
| Export | `dq export request --kind workspace\|compat\|issues [--wait] [--out F]`, `export status`, `export download` | `/v1/exports*` |
| Config / blueprints | `dq config export [--scope workspace\|team:KEY] [--parts workflows,fields,roles,rules,terminology,...] [--name N] --out F`, `dq config import F [--preview] [--apply] [--select ids]`, `dq config diff F`, `dq blueprint list\|show\|export\|import\|apply\|preview` | `config export` = `POST /v1/blueprints` (save current config as blueprint, `blueprint.manage`) then `GET /v1/blueprints/{id}/export`; `config import` = `POST /v1/blueprints/import` then `preview-apply` and `apply` (draft then publish only with `--publish`) |
| Webhooks dev | `dq webhook verify --secret S --body F --signature H`, `dq webhook listen --port 3000 --forward URL` (polls `/v1/webhooks/{id}/deliveries` and redelivers locally; no tunnel needed) | local development aid |
| Operator binary `draqen-ops` (separate, **not part of `dq`**, D-10) | `draqen-ops admin license install F`, `admin plan assign --workspace W --plan P`, `admin rate-limit set\|clear`, `admin audit verify [--from SEQ]`, `admin key revoke <id>`, `admin job list\|retry`, `admin health`, `admin migrate`; `draqen-ops dev up\|down\|seed\|migrate`; `draqen-ops import local` | `cmd/draqen-ops`, shipped to operators only (own archive, not in brew/scoop of `dq`), `trusted_hosts` guard and audit (RULE-27) |
| MCP | `dq mcp serve` (stdio proxy), `dq mcp config <client>` prints client JSON snippet; `dq auth login --mcp` runs the `dqc_mcp` consent flow and stores an `mcp`-audience credential | 8.9 |
| Misc | `dq completion bash\|zsh\|fish\|powershell`, `dq version [--check]` | |
Global flags: `--profile`, `--workspace`, `--base-url` (a host not in the profile list is refused with a stored credential), `--allow-host`, `--output table\|json\|ndjson\|yaml`, `--jq`, `--no-color`, `--quiet`, `--verbose` (logs request line + headers redacted), `--yes`, `--timeout`. Scripting: stdout carries data only, stderr carries logs; `--output ndjson` streams pages; `--paginate`/`--all` iterates; JSON body from stdin with `--input -`; consistent exit codes (RULE-23); `DQ_*` env equivalents for every flag.

Config file:
```toml
# ~/.config/dq/config.toml
default_profile = "acme"
[profiles.acme]
base_url = "https://acme.draqen.example"
workspace = "acme"
auth = "keychain"          # keychain | env | file
trusted_hosts = ["acme.draqen.example"]
```

### 8.9 MCP server design
Hosting: route `POST /mcp` on the existing `api` Lambda (ADR-011: one router; request/response only, so API Gateway HTTP API's 30 s limit is enough; tool calls target < 2 s). No new function, no sessions, no streaming at launch, so it scales with the API and stays inside the same rate limiters. Optional later: add `GET /mcp` SSE on the `stream` Function URL if server push is ever needed (not planned). `dq mcp serve` (stdio JSON-RPC) is a thin local proxy that forwards each message to `POST <base>/mcp` with the stored `mcp`-audience credential of the profile (obtained through `dq auth login --mcp`; `DRAQEN_API_KEY` and `audience='api'` keys are ignored, R2-S5), for clients without remote/OAuth support.

Request handling:
```go
func (h *Handler) ServeHTTP(w http.ResponseWriter, r *http.Request) {
    p, err := h.Auth.Authenticate(r.Context(), bearer(r))           // audience=mcp key | oauth grant audience=mcp
    if err != nil { unauthorized(w, h.resourceMetadataURL); return } // 401 + WWW-Authenticate
    if p.Kind == "session" || p.Kind == "explorer" || p.Audience != "mcp" { forbidden(w, "key_audience_mismatch"); return }   // R2-S5
    if !h.Ent.Has(ctx, "mcp") { forbidden(w, "entitlement_required"); return }
    if !h.Authz.Can(ctx, "mcp.use", authz.Workspace(p.WorkspaceID)) { forbidden(w); return }
    s := h.Settings.Get(ctx, p.WorkspaceID)                          // cached 30 s
    if !s.Enabled { writeRPCError(w, -32001, "mcp_disabled"); return }
    req := decodeRPC(r.Body)                                          // 1 MB cap
    switch req.Method {
    case "initialize": ...; case "ping": ...; case "tools/list": listTools(ctx, p, s)
    case "tools/call": callTool(ctx, p, s, req)                       // RULE-29
    case "notifications/initialized": w.WriteHeader(202)
    default: writeRPCError(w, -32601, "method_not_found")
    }
}
func allowed(p Principal, s Settings, t Tool) bool {
    return scopeRank(p.Scopes) >= scopeRank1(t.Scope) && slices.Contains(s.ToolAllowlist[t.Scope], t.Name)
}
```
Scope rank: `read`=1, `write`=2, `admin`=3; a key with `scopes={read}` only reads; OAuth tokens carry granted scopes.

Tool catalogue (mirrors Linear's MCP names and semantics; `R`=read, `W`=write; backing REST operation shown; every tool also takes the human references of RULE-31):
| Tool | Scope | Backing operation | Notes |
|---|---|---|---|
| `list_issues` | R | `listIssues` / `queryIssues` | args: `query` (text search), `team`, `assignee` (`me`), `state`, `label`, `project`, `cycle`, `priority`, `parentId`, `createdAt`/`updatedAt` (ISO duration or date), `filter` (raw AST), `orderBy`, `limit`, `cursor`, `includeArchived` |
| `get_issue` | R | `getIssue` | `id` = `DQ-123`; includes relations, `gitBranchName`, attachments, custom fields |
| `save_issue` | W | `createIssue` / `updateIssue` | create needs `title`+`team`; fields: description (Markdown, `patch`), assignee, state, priority, labels, `addLabels`, `removeLabels`, project, cycle, milestone, dueDate, estimate, parentId, links, `blocks/blockedBy/relatedTo/duplicateOf`, `customFields`, `expectedVersion`; gate failures per RULE-33 |
| `list_comments` | R | `listComments` | by `issueId`, includes attachments, internal notes only when atom allows |
| `save_comment` | W | `createComment` / `updateComment` | writes **internal** notes only; needs `comment.create.internal` |
| `save_comment_public` | W | `createComment` / `updateComment` | customer-visible comment; separate opt-in; remote images stripped (R2-O5) |
| `delete_comment` | W | `deleteComment` | |
| `list_teams`, `get_team` | R | `listTeams`, `getTeam` | |
| `list_users`, `get_user` | R | `listMembers`, `getMember` | `query`, `team` |
| `list_issue_statuses`, `get_issue_status` | R | `listStatuses`, `getStatus` | per team workflow |
| `list_issue_labels`, `create_issue_label` | R / W | `listLabels`, `createLabel` | |
| `list_projects`, `get_project`, `save_project` | R/R/W | `listProjects`, `getProject`, `createProject`/`updateProject` | |
| `list_milestones`, `get_milestone`, `save_milestone` | R/R/W | project milestones | |
| `list_cycles` | R | `listCycles` | `type: current\|previous\|next` |
| `list_documents`, `get_document`, `create_document`, `update_document` | R/R/W/W | `listDocuments`... | Markdown |
| `list_releases`, `list_components` | R | `listReleases`, `listComponents` | |
| `list_customers`, `list_customer_requests` | R | customer endpoints | internal members with customer atoms only |
| `save_customer` | W | customer endpoints | customer-visible effect; separate opt-in; destructive annotation |
| `list_custom_fields` | R | `listFieldDefs` | (Draqen) |
| `transition_issue` | W | `updateIssue` | (Draqen) status change with `fields` for gates |
| `list_views`, `run_view` | R | saved views | (Draqen) |
| `get_attachment`, `extract_images` | R | `getAttachment`, file fetch | images returned as MCP image content |
| `create_attachment`, `prepare_file_upload` | W | presign/complete | small files; large via returned upload URL |
| `search_documentation` | R | KB / docs search (`searchDocs`) | searches the Draqen developer docs index and workspace KB the actor can read |
Admin-scope tools: none at launch (`admin` allow-list empty by default; reserved for webhooks/keys tools later, deliberately not shipped).

**Annotations and defaults (D-05, batch 15).** Every tool publishes MCP annotations in `tools/list`: `readOnlyHint` true for the R tools, `destructiveHint` true for `delete_comment`, `save_customer` and any tool that removes or overwrites data. The workspace default is MCP off; when enabled only the read tools are on; **every W tool, including `save_issue`, `save_comment`, `delete_comment`, `save_customer`, `create_attachment` and `transition_issue`, is switched on individually** by an admin with `mcp.manage`, and a tool introduced by a later release is off until switched on. Untrusted content (customer text, email bodies) reaches the same agent, which is why writes are opt-in per tool and customer-visible writes (`save_comment_public`, `save_customer`) are a second, separate opt-in. **Presets (R2-O5)** in the settings page: `read_only` (default), `triage` (read plus `save_issue`, `transition_issue`, `save_comment`), `support` (triage plus `save_comment_public`, `list_customers`), `full` (all W tools except admin); a preset fills the allow-list and the page then shows the per-tool toggles. **Visibility ceiling (R2-S4):** every read tool, the resolver and `search_documentation` pass through `internal/mcp/facade`, which applies `include_restricted` and `include_internal` (both false by default) in addition to the user's own atoms; a golden test per tool asserts that a restricted issue and an internal comment never appear with both settings off, even for an administrator.

Settings cache: `settings.Cache` with a **30 s TTL**; on the container profile it is also invalidated on `mcp.settings_changed` through the `cache-invalidator` SSE `sys` channel; **on the Lambda profile TTL only** (no SSE dependency, D-11, D4; a change is effective within 30 s). Usage sink (`UsageSink` interface, D-11, R2-X6; the throughput numbers are measure-first, S8 re-run list: restrictive RLS cost, `workspace_sync` at 200 tx/s, the per-`Admit` upsert, claim latency, the 250-item batch): container profile = channel buffer 1000, flush 5 s/200 rows with a multi-row `INSERT`, on overflow drop and increment `mcp_usage_dropped_total`; **Lambda profile = emit-then-aggregate**: one structured log line (EMF) per call and a scheduled aggregation job writes `mcp_usage_log` rows, so nothing is lost when the container freezes. Neither path blocks a call.
```sql
-- usage log page (keyset), index (workspace_id, created_at DESC, id DESC)
SELECT id, created_at, user_id, credential_kind, credential_id, client_name, tool, outcome, duration_ms, cost, target_count, request_id
FROM mcp_usage_log
WHERE workspace_id = $1
  AND ($2::text IS NULL OR tool = $2) AND ($3::uuid IS NULL OR user_id = $3)
  AND ($4::text IS NULL OR outcome = $4) AND ($5::timestamptz IS NULL OR created_at >= $5)
  AND ($6::timestamptz IS NULL OR (created_at, id) < ($6, $7))
ORDER BY created_at DESC, id DESC LIMIT $8;
```
OAuth: `/.well-known/oauth-protected-resource` lists the instance as authorization server; the OAuth module serves `/.well-known/oauth-authorization-server` (RFC 8414, requested of identity). Client `dqc_mcp` flow covers most clients; Dynamic Client Registration `POST /v1/oauth/register` is built behind the **instance flag `oauth.dcr` only, default off** (D-F28-2, D-16; no per-workspace flag, answers `404 registration_disabled` when off); registered clients are public PKCE apps in `pending_approval` unless policy allows, restricted to loopback and `https` redirect URIs, rate limited 10/hour/IP.

### 8.10 Explorer, docs, mock, release
- Explorer: UI feature (section 9) plus the embedded spec endpoint. Chosen UI: **Scalar** (`@scalar/api-reference`), loaded lazily. Comparison: Swagger UI (heavy, dated, poor theming, global CSS, hard in Shadow DOM), Redoc (read-only, no try-it in OSS; kept for the static reference page build), Scalar (try-it, themeable via CSS variables, OpenAPI 3.1, web component, code samples per language, search). Default D-F28-1.
- Docs site `draqen-docs/` (Astro Starlight, Pagefind search, MDX): structure in section 9.4.
- Mock server `tools/mock` (Go, in the `dq` binary): loads `openapi.public.yaml`, indexes operations by method+path template (chi-compatible matcher), picks response by `Prefer` header, otherwise first 2xx example; stateful mode keeps maps keyed by resource and supports `GET list/get`, `POST`, `PATCH`, `DELETE` for the 12 core collections defined in `contract/examples/<module>/seed.json`; generates `X-RateLimit-*` constants; adds `X-Request-Id`; CORS `*`. UI dev proxy points `/v1` to `http://localhost:4010`.
- Release pipeline: tag `api-v1.14.0` -> merge+lint+diff gates -> embed spec -> regenerate SDKs (must be no-diff) -> run conformance against the new API image -> publish npm `@draqen/sdk`, PyPI `draqen`, Go tag mirror, CLI binaries (GoReleaser, brew tap, scoop, deb/rpm, checksums + cosign), docs site deploy, changelog entry.

## 9. UI design

### 9.1 Explorer feature `src/features/api-explorer/`
Route `/explorer` (shell route, nav entry "Developers > API explorer" shown only with atom `api.explorer.use`). Files: `ExplorerPage.tsx`, `useOpenApiDoc.ts`, `ScalarHost.tsx`, `explorerTheme.ts`, `WriteGuard.tsx`, `UsagePanelLink.tsx`, `index.ts`.
| Component | Props / behaviour |
|---|---|
| `ExplorerPage` | no props; loads doc and `GET /v1/capabilities`; header with title, "Allow write requests" switch, link to docs and to usage panel; mounts `ScalarHost` inside the sandboxed iframe (route `/explorer/frame`, F26 shell route registration) and passes the token by `postMessage`; there is no API-key input (R2-O5) |
| `ScalarHost` | `spec: object`, `token: string` (the **scoped explorer token** of `POST /v1/explorer/token`, never the session token, D-06), `allowWrites: boolean`, `theme: 'light'\|'dark'`; runs **inside the opaque-origin sandboxed iframe** (a second bundle entry; Scalar styles and portals stay inside the iframe document; `<dialog>` focus trap tested there; the page and the iframe share only `postMessage`); config: `hideClientButton: false`, `servers: [{url: origin + '/v1'}]` (single, locked), `authentication: {preferredSecurityScheme: 'bearerAuth', http: {bearer: {token}}}`, `hiddenClients` all except curl, JS fetch, Python requests, Go net/http, `fetch` hook that rejects non-GET unless `allowWrites` and adds `X-Draqen-Client: explorer` |
| `WriteGuard` | confirmation dialog on first enabling writes: "Requests run as you, in workspace {name}, and are audited." |
States: loading (skeleton with spinner; chunk lazy via dynamic import, ~700 KB gzip budget exempt from the main bundle, loaded only on this route per `15-performance-budget.md`), empty (not applicable), error (spec fetch failed: retry button, request id), forbidden (no atom: 403 page with "Ask an admin for API access"), offline (banner: explorer needs a connection; spec cached in `Cache Storage` by ETag for read-only browsing). Sync-store entities: none; the document is HTTP-cached (`ETag`, `private, max-age=300`) and stored only in memory. Mutations: none by the page itself. Keyboard: `/` focuses Scalar search (per `08-keyboard-shortcuts.md` the global `/` is search; inside the explorer route `/` is captured by Scalar and `Mod+K` still opens the Draqen command menu: entry "Open API explorer" `g d`, new binding **request R-F28-5** to `08`). i18n keys: `explorer.title`, `explorer.writes.label`, `explorer.writes.confirm_title`, `explorer.writes.confirm_body`, `explorer.error.spec_failed`, `explorer.forbidden.title`, `explorer.forbidden.body`, `explorer.offline.banner`, `explorer.link.docs`, `explorer.link.usage`. (Scalar's own strings are English only at launch, noted limitation.) A11y: Scalar landmarks verified; our toolbar is a labelled toolbar, switch has accessible name, focus returns to the switch after the dialog, contrast of theme tokens checked (`explorerTheme.ts` maps `--dq-*` tokens to Scalar CSS variables, light and dark). Responsive: >= 768 px two-pane; below that Scalar's single-column mode, toolbar collapses into a menu. ADR-012 smoothness: no layout shift while the chunk loads (reserved height), no work on the main thread beyond Scalar init, idle-time prefetch of the chunk when the user hovers the nav entry. Shadow DOM: fonts loaded through `@font-face` in the document head (not inside the shadow root), Scalar's `document.body` references patched by passing `proxyUrl` none and mounting into the host element; tests in U29.

### 9.2 Pages owned by other features (consume this feature's API)
MCP settings and token management, API keys, Applications, usage panel live in `ui/admin-integrations.md` section 6; their data comes from `GET/PATCH /v1/mcp`, `/v1/mcp/tools`, `/v1/mcp/usage-log`, `/v1/api/usage`. They must show: endpoint URL with copy button, the preset selector (`read_only` default, `triage`, `support`, `full`), per-scope allow-list as three checkbox groups (`read`, `write`, `admin`) with the customer-visible write tools marked, default-off `admin`, the two switches `include_restricted` and `include_internal` (default off, each with an acknowledgement dialog and an audit note), usage table filtered by tool, user, outcome, snippet generator per client (from `dq mcp config`), and a warning that tool calls run with the caller's permissions.

### 9.3 Mock-driven UI development
UI sessions run `dq mock` (stateless by default) from `contract/out/openapi.public.yaml` and `contract/examples/**`; Storybook and Playwright set `VITE_API_BASE=http://localhost:4010`. The mock supports `Prefer: code=422` for forms to exercise `gate_failed`, `conflict`, `ratelimited` states.

### 9.4 Developer docs site structure (`draqen-docs/src/content/docs/`)
```text
index.mdx                         # what you can build, 5-minute path
getting-started/{api-key.md, oauth-app.md, first-request.md, workspaces.md}
concepts/{ids-and-identifiers.md, pagination.md, filtering.md, writes-and-versions.md, idempotency.md,
          errors.md, gates.md, rate-limits.md, rich-text.md, origin-and-imports.md, realtime-and-sync.md}
sdks/{overview.md, javascript.md, python.md, go.md, retries-and-rate-limits.md, error-handling.md, testing-with-the-mock.md}
cli/{install.md, auth.md, commands.md, scripting.md, import.md, config-blueprints.md, admin.md, exit-codes.md}
mcp/{overview.md, connect-clients.md, tools.md, references.md, permissions-and-allowlist.md, usage-log.md, troubleshooting.md}
webhooks/{overview.md, verify-signatures.md, events-and-payloads.md, retries-and-disabling.md, internal-data-opt-in.md}
oauth/{authorization-code.md, actor-authorization.md, scopes.md, refresh-tokens.md}
guides/{incremental-sync.md, bulk-import-via-api.md, build-a-slack-bot.md, ci-integration.md, migrate-from-linear-api.md}
reference/{api-reference.md (static Redoc render of openapi.public.yaml), error-codes.md, webhook-models.md, permission-atoms.md, entitlements.md}
policies/{versioning.md, deprecation.md, support-matrix.md}
changelog/YYYY-MM-DD-<version>.md  (+ RSS)
```
Code samples are real files in `draqen-docs/samples/{js,python,go,curl,cli}/` executed against the mock in CI so docs never rot. Docs are public; the interactive explorer is not (D-F28-3).

### 9.5 MCP connectors (outbound; after first release; proposal awaiting owner, batch 26)
The MCP **server** of this feature is inbound (external agents call Draqen). **Connectors** are the opposite direction: Draqen's own agents and Loops (`09-automation-rules-and-loops.md`, F18 9.6) call external MCP servers. Rules: an admin adds a connector (name, https URL, auth kind, secret reference in the vault, tool allow-list); a host allow-list per instance limits the reachable hosts; private and link-local addresses are blocked (RULE-58); a loop may call only the tools it lists and the connector allows; calls use the loop's run-as ceiling; 30 s timeout; payloads redacted in run history; audit events for add, change, remove and test; off by default; entitlement `loops`. UI: tab "MCP connectors" on `/admin/mcp`. Units F28-U48 to U50 (M, L, M).

## 10. Work units

Conventions: contract path `contract/developer-platform.yaml` is merged first (U01 includes it). Sizes S/M/L. "Parallel" lists unit IDs that can run at the same time.

| ID | Title | Side | Slice | Files to create (exact paths) | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| U01 | Contract merge tool + `developer-platform.yaml` | infra | a | `tools/contract/main.go`, `tools/contract/merge/{load,paths,components,refs,emit,public}.go`, `contract/developer-platform.yaml`, `contract/operations.json` (generated), Makefile target `contract` | F2 `_base.yaml` stub | RULE-1..5: deterministic output (run twice, `cmp`), conflict and dangling `$ref` fixtures fail with the stated error codes; public file drops `x-internal` ops and orphan components; operations.json lists every operationId; output files are generated, never committed (RULE-1); CI lints the merged file | M | U02, U05 |
| U02 | Lint ruleset | infra | a | `.spectral.yaml`, `tools/contract/lint/{spectral,rules_go}.go`, `tools/contract/lint/testdata/*.yaml` | U01 | each rule in 8.2 has a failing and passing fixture; new rule (R2-S1): every operation with `x-reveal-once` has `x-mints-secret`, every `x-mints-secret` operation that confers authority has `x-escalation-check`, and both have a `403` response (one failing and one passing fixture); every write operation has `x-write-envelope: issue-family|bare` and `x-slice`; running on merged spec of stub modules passes; atom names validated against `catalogs/permissions.md` seed YAML | M | U01, U03 |
| U03 | Breaking-change gate + changelog | infra | a | `tools/contract/diff/{oasdiff,policy}.go`, `tools/contract/changelog/render.go`, `contract/breaking-allow.yaml`, `deploy/ci/includes/contract-diff.yml` | U01 | removing a field -> exit 1 with report; adding an optional field passes; allow-list entry (beta op) downgrades; changelog Markdown snapshot test | M | U02 |
| U04 | Fixtures, examples and seed for mock | infra | a | `contract/examples/<module>/seed.json` (12 core collections), `contract/examples/README.md`, `tools/contract/lint/examples.go` | U01 | lint RULE-7 passes for developer-platform; seed validates against schemas; includes error examples `gate_failed`, `conflict`, `ratelimited`, `validation_failed` | M | U05 |
| U05 | Mock server `dq mock` | infra | a | `cmd/dq/mock.go`, `tools/mock/{router,examples,validate,paginate,state,prefer}.go` | U01 | RULE-45 scenarios: pagination over 120 seeded issues in pages of 50, `Prefer: code=422` returns `gate_failed`, stateful create->get->patch->get, body validation 400; cold start < 300 ms | M | U04 |
| U06 | JS SDK core | api | a | `draqen-sdks/js/src/{client,transport,retry,errors,identifiers}.ts`, `draqen-sdks/js/src/generated/*` (via `tools/sdkgen-js`), `draqen-sdks/js/package.json`, `draqen-sdks/js/tsconfig.json` | U01 | RULE-8,9,10,11,13,15,18,20,21 pass conformance (U16) against stub server; Node 20, Deno, Bun, Workers smoke tests | L | U10, U13 |
| U07 | JS SDK resources, pagination, filters, webhooks, OAuth | api | a | `draqen-sdks/js/src/{pagination,webhooks,oauth}.ts`, `draqen-sdks/js/src/filters/*`, `draqen-sdks/js/src/oauth/*`, `draqen-sdks/js/src/resources/*.ts`, `draqen-sdks/js/src/webhooks/{express,hono,next}.ts` | U06 | RULE-12,14,16,17,19 via conformance; `for await` iterates 3 pages and stops on `limit`; filter builder type tests (`tsd`) reject `title: {lt: 1}`; webhook vectors (valid, stale, tampered, rotated secret) | L | U11, U14 |
| U08 | JS SDK packaging and docs samples | docs | a | `draqen-sdks/js/README.md`, `draqen-sdks/js/examples/*.ts`, `draqen-sdks/js/.changeset/config.json`, `draqen-sdks/js/typedoc.json` | U07 | `npm pack` installs in clean project, ESM and CJS import both work, size < 40 KB min+gzip | S | U12, U15 |
| U09 | Platform endpoints (version, openapi, usage) | api | a | `internal/devplatform/{version,usage,openapi_doc,capabilities,routes}.go`, `internal/middleware/{versionheader,deprecation}.go`, `internal/devplatform/explorer_token.go` | U01, F3 | `GET /v1/version` public with cache header; every response has `X-Draqen-Api-Version`; deprecated fixture op returns `Deprecation`, `Sunset`, `Link`; usage query matches golden numbers on seeded `api_usage_hourly`; `POST /v1/explorer/token` (D-06, R2-O5): first-party session only (explorer tokens refused), expires <= 15 min, `write` scope only with `allow_writes`, token dies with the session, rate-limit bucket by credential type, 10 mints per session per hour (proposal), expired explorer rows purged by the session job; `GET /v1/capabilities` returns entitlement keys | M | U06, U10, U13 |
| U10 | Python SDK core | api | b | `draqen-sdks/python/draqen/{client,_transport,_retry,errors,identifiers}.py`, `draqen-sdks/python/draqen/_generated/*`, `draqen-sdks/python/pyproject.toml`, `draqen-sdks/python/draqen/py.typed` | U01 | same conformance subset as U06 (sync and async); mypy strict clean | L | U06, U13 |
| U11 | Python SDK resources, pagination, filters, webhooks, OAuth | api | b | `draqen-sdks/python/draqen/{pagination,filters,webhooks,oauth}.py`, `draqen-sdks/python/draqen/resources/*.py` | U10 | RULE-12,14,16,17,19 conformance; `UNSET` vs `None` semantic test; async iterator test | L | U07, U14 |
| U12 | Python SDK packaging and samples | docs | b | `draqen-sdks/python/README.md`, `draqen-sdks/python/examples/*.py`, `draqen-sdks/python/docs/index.md` | U11 | wheel and sdist install on 3.10-3.13; examples run against mock in CI | S | U08, U15 |
| U13 | Go SDK core | api | b | `draqen-sdks/go/{client,errors,options,retry}.go`, `draqen-sdks/go/internal/transport/*.go`, `draqen-sdks/go/ident/ident.go`, `draqen-sdks/go/operations_gen.go` | U01 | conformance subset; `go vet`, `staticcheck` clean; race detector clean | L | U06, U10 |
| U14 | Go SDK resources, iterators, filters, webhooks, OAuth | api | b | `draqen-sdks/go/resources_*.go`, `draqen-sdks/go/filter/*.go`, `draqen-sdks/go/webhook/{verify,handler}.go`, `draqen-sdks/go/oauth/*.go`, `draqen-sdks/go/optional.go` | U13 | iter.Seq2 pagination (stops on break, context cancel); `Optional` set/null/unset JSON test; webhook vectors | L | U07, U11 |
| U15 | Go SDK packaging and mirror job | infra | b | `draqen-sdks/go/README.md`, `draqen-sdks/go/examples/*/main.go`, `deploy/ci/includes/go-mirror.yml` | U14 | `go get` from mirror works in clean module; tag naming verified | S | U08, U12 |
| U16 | SDK conformance suite | infra | a | `draqen-sdks/conformance/cases/{retry,ratelimit,idempotency,errors,gate,pagination,identifiers,filters,webhooks,enums}.yaml`, `draqen-sdks/conformance/server/{main,scenarios}.go`, `draqen-sdks/js/test/conformance.test.ts` | U01 | each RULE-8..21 has >= 1 case, including webhook vectors with a millisecond timestamp near now and a stale one (a seconds-versus-milliseconds mistake fails CI); scripted server returns 429+Retry-After, 503 then 200, `request_in_progress`, `gate_failed`; the JS SDK passes the cases (Python and Go runners are U42, same cases) | L | after U06/U10/U13 (starts with stub runners) |
| U17 | CLI core | api | b | `cmd/dq/{main,root,config,profiles,credentials,output,exitcodes,jq}.go`, `cmd/dq/auth_{login,logout,status,token}.go`, `cmd/dq/api.go` | U13 (Go SDK transport) | RULE-22,23,24; `dq auth login --web` completes against test OAuth server using loopback; keychain mock; `dq api GET /v1/version`; credentials bound to host, http only on loopback, `Authorization` stripped on cross-host redirect (RULE-24, test); `auth login --web` shows the consent screen and requests scope `read` by default (D-04); `dq auth login --mcp` runs the `dqc_mcp` flow and stores an `mcp`-audience credential; `DRAQEN_API_KEY` is sent only to listed hosts (`--allow-host` otherwise, AN-17) | L | U18 |
| U18 | CLI generated resource commands | api | b | `tools/sdkgen-cli/main.go`, `cmd/dq/gen/*.go`, `cmd/dq/where.go` | U17, U01 | every public operation reachable as `dq <tag> <verb>`; `x-write-envelope` read by the generator; `key_minting_disabled` and `escalation_forbidden` shown with the admin hint; `--where 'priority<=2 state.type=started'` compiles to AST; `--all` paginates; golden help output | M | U19 |
| U19 | CLI contract/tool commands and `draqen-ops` dev commands | infra | b | `cmd/dq/{contract,sdk,doctor}.go`, `cmd/draqen-ops/{main,dev,up,down,seed,migrate}.go` | U17, F00-U26, F00-U06, F1 | `dq dev` starts API + DB + mock fallback; `dq doctor` reports missing docker; `dq contract merge|lint|diff` wrap U01-U03; `draqen-ops` is a separate binary with its own release archive (D-10); the public `dq` build has no database import (lint `go list -deps` test); migrations (`migrate`, F00-U117) ship in the internal `draqen-ops` build or a build-tagged `dq`, never in the public `dq` (B52-5) | M | U18, U20 |
| U20 | CLI import runner and export | api | b | `cmd/dq/{import,export}.go`, `cmd/draqen-ops/import_local.go` | U17, `06` importer engine | RULE-26; `import start --dry-run --wait` prints counts; `--private` rejected without atom (403 -> exit 4); `draqen-ops import local` (file `cmd/draqen-ops/import_local.go`) runs the engine on a test DB; `dq` has no `import local`; export downloads file; `import local` exists only in `draqen-ops`, writes `import_jobs.submitted_via='ops'`, needs an import grant, audits the operator id; `dq import` never bypasses gates through a database path | M | U21 |
| U21 | CLI config export/import (blueprints) | api | b | `cmd/dq/{blueprint,config_export,config_import}.go`, `cmd/dq/secretscan.go` | U17, `03` blueprint endpoints | RULE-25; export then import to a second workspace is a no-op diff; `--preview` prints merge preview; secret scan aborts on planted `dq_` string | M | U20 |
| U22 | CLI admin and webhook dev tasks | api | b | `cmd/dq/webhook.go`, `cmd/draqen-ops/{admin,trusted}.go` | U17 | RULE-27; `admin plan assign` audited; `webhook verify` agrees with SDK vectors; `webhook listen` forwards a delivery; `admin ...` commands exist only in `draqen-ops` (RULE-27) | M | U20 |
| U23 | MCP server core | api | b | `internal/mcp/server/{handler,jsonrpc,initialize,tools_list,tools_call}.go`, `internal/mcp/auth/{principal,scope,metadata}.go`, `internal/mcp/facade/{ceiling,visible}.go`, `internal/mcp/format/{markdown,truncate,structured}.go` | U01, F3, `01` authenticator | RULE-28,29,30,37,38; credential-kind by endpoint table-driven test (session, `explorer`, `audience='api'` key and customer token on `/mcp` all `403 key_audience_mismatch`); `internal/mcp/facade` with the visibility ceiling (R2-S4); JSON-RPC conformance with the official MCP inspector (`tools/list`, `tools/call`, errors); 401 header contains resource metadata; every tool carries MCP annotations (`readOnlyHint`, `destructiveHint`) published in `tools/list` (D-05); `Tool.Atoms` is derived from `operations.json`, not hand-written | L | U24 |
| U24 | MCP reference resolver | api | b | `internal/mcp/refs/*.go` | F3, `01`,`02`,`03` services | RULE-31: table-driven tests (ambiguity, invisible object -> not found, candidates and suggestions only through the facade, `me`, `current` cycle, renamed team key); each resolver is one indexed query (EXPLAIN in test) | M | U23 |
| U25 | MCP tools: read | api | b | `internal/mcp/tools/{index,issues_read,comments,teams_users,projects,cycles,statuses_labels,documents,customers,attachments,docs_search,fields_views}.go` (read tools) | U23, U24 | each read tool has a golden request/response; RULE-34 limits; golden tests "restricted issue and internal comment never returned with `include_restricted` and `include_internal` false, even for an admin"; hidden issue never listed; `moved_to`, resolver suggestions, candidates and `search_documentation` use the facade (RULE-31) | L | U26 |
| U26 | MCP settings, usage log, rate limit and migrations | api | b | `internal/mcp/settings/*.go`, `internal/mcp/usage/*.go`, `internal/mcp/ratelimit/mcp.go`, `internal/devplatform/{mcp_settings,mcp_usage_log}.go`, migrations `0300_mcp_settings.sql`, `0301_mcp_usage_log.sql` | U23, U24, R-F28-1/2 accepted | RULE-35,36; `include_restricted` and `include_internal` default false, turning either on needs `mcp.manage` plus acknowledgement and is audited (`mcp.settings_changed` diff); presets (`read_only` default, `triage`, `support`, `full`) fill the allow-list; allow-list change effective < 30 s; per-workspace MCP cap and reserved concurrency (proposal); usage row for every outcome; 90-day partition job registered; **default (D-05): MCP off; when enabled, read tools only; every write tool off until opted in per tool; a tool new in a release enters off**; settings page shows annotations; `mcp.settings_changed` carries the diff; usage log stores `target_count` only, no `args_hash`, and a contract test shows no field can hold an identifier | M | U25 |
| U27 | MCP OAuth metadata, `dqc_mcp` client and optional DCR | api | c | `internal/mcp/auth/dcr_metadata.go`, `internal/oauth/dcr/{register,policy}.go` (in identity module by agreement) | U23, `01` OAuth | `/.well-known/oauth-protected-resource` correct; a client completes authorize+token using `dqc_mcp`; DCR off by default returns 404/`registration_disabled`; with flag on creates `pending_approval` public app; DCR is the instance flag `oauth.dcr` only (no workspace flag); `dqc_mcp` shows consent, grant bound to workspace and audience `mcp` (D-04, D-16); the DCR default test lives here: `POST /v1/oauth/register` answers `registration_disabled` with the flag off | M | U28 |
| U28 | MCP stdio proxy + client config printer | api | c | `cmd/dq/{mcp_serve,mcp_config}.go` | U17, U23 | stdio proxy passes the MCP inspector; `dq mcp config claude\|cursor\|vscode` prints valid JSON | S | U27 |
| U29 | Explorer UI | ui | a | `src/features/api-explorer/{ExplorerPage,useOpenApiDoc,ScalarHost,explorerTheme,WriteGuard,UsagePanelLink,index}.tsx`, `src/features/api-explorer/__tests__/*`, `src/i18n/en/explorer.json` | F4 shell (F26 route for the iframe), U09, U05 (mock) | section 9.1 states; non-GET blocked until switch; token never sent to another origin (test); axe clean; sandboxed opaque-origin iframe, token by `postMessage`, no API-key input (test: the iframe cannot read the host DOM or storage); modal focus test inside the iframe; chunk not in main bundle (budget check); uses the scoped explorer token, never the session token (test: the session token string never appears in any Scalar request); Scalar self-hosted, version-pinned, CSP asserted (D-06, R2-O5); `explorer.enabled` default off | M | U30 |
| U30 | Docs site + samples | docs | a | `draqen-docs/astro.config.mjs`, `draqen-docs/src/content/docs/{index.mdx,getting-started/*,concepts/*,policies/*,changelog/*}`, `draqen-docs/src/content/docs/sdks/{overview,javascript,retries-and-rate-limits,error-handling,testing-with-the-mock}.md`, `draqen-docs/samples/{js,curl}/*`, `draqen-docs/scripts/render-reference.ts` | U01, U08, U05 | every file of `index.mdx`, getting-started, concepts, policies, changelog and the JS SDK pages exists with real content (webhooks, OAuth, guides and reference are U47; Python, Go, CLI and MCP pages are U43); samples execute against mock in CI; static reference rendered from public spec; link check passes | L | U29 |
| U31 | Release pipeline | infra | a | `deploy/ci/includes/release.yml` (jobs `release-sdk-js`, `release-docs`; includes the file of U44), `scripts/release/{version,publish_npm}.sh` | U03, U08, U30 | dry-run pipeline produces the npm tarball and the docs build; SDK drift check blocks release; version rule RULE-41 enforced; drift check of U37 blocks release; no dependency on U19 | M | U30 |
| U32 | Contract tests and e2e | api | a | `tests/contract/devplatform_test.go`, `tests/e2e/explorer.spec.ts` | U09, U29 | OpenAPI conformance for the slice a platform endpoints (Schemathesis profile); e2e on Floci: explorer loads in the sandboxed iframe and executes GET (SDK, CLI and MCP e2e are U45) | M | after the others |
| U33 | SDK typed banned error (JS, Python, Go) + conformance | api | a | `draqen-sdks/js/src/errors_banned.ts`, `draqen-sdks/conformance/cases/banned.yaml` | U06, U16 | on 403 `account_banned` the JS SDK raises `AccountBannedError` with `account_banned`, `data_extraction_prohibited`, `instruction`; never retried; conformance case passes (Python and Go: U46) | S | U34 |
| U34 | MCP and CLI banned handling | api | b | `internal/mcp/server/banned.go`, `internal/mcp/format/banned.go`, `cmd/dq/banned.go` | U23, U17 | MCP tool result sets `isError` and returns the flags and instruction verbatim, no data; CLI prints instruction and exits with code 4; unit tests | S | U33 |
| U35 | Public docs access vs login-only explorer, DCR default test | infra | a | `tests/e2e/docs_public_access.spec.ts`, `draqen-docs/public-access.config.json` | U29, U30 | API reference and guides load without login; explorer route redirects to login | S | any |
| U36 | CI rewire for the merged contract (D-14) | infra | a | `deploy/ci/includes/contract-merge.yml` (the main CI workflow, owned by F27-I25, includes it; the three edits at its lint, `dq gen --check` and oasdiff steps are made by this unit as an agreed change) | U01, U02, U03, F27-I25 | the lint step runs on the **merged** `openapi.yaml` produced in CI (artefact, not committed); the `dq gen --check` placeholder is replaced by the real SDK drift check; the oasdiff `echo "TODO"` is replaced by `dq contract diff --fail-on breaking`; a PR that adds an invalid fragment fails the merged lint | S | U37 |
| U37 | Error-code drift check (D-14) | infra | a | `tools/contract/drift/{codes,compare}.go`, `deploy/ci/includes/contract-drift.yml` | U01, F00-U56 | generates the error-code list from `common.yaml` and fails when it differs from the table in `12-api-conventions.md` section 7 (parsed from the Markdown); adding a code to one side only fails with the code name; passes on the current docs | S | U36 |
| U38 | Query conformance suite (conventions section 5) | infra | a | `contract/conformance/query/{comparators,null_safety,relations,dates}.yaml`, `tools/contract/conformance/query_runner.go` | U01, F07 | cases for every comparator including the null-safe negatives (`neq` = IS DISTINCT FROM, `nin`, `in []`, `every` over empty), nested relations, relative durations; server SQL, the Go evaluator and the JS local engine each run the same cases; owner of the cases F07 | M | U39 |
| U39 | Paste check for the contract fragments (D-14) | infra | a | `tools/contract/paste/{order,banner,check}.go`, `contract/PASTE-LOG.md` | U01, F00-U56, F04-U01, F19-01 | the fragments `contract/developer-platform.yaml` (U01), `webhooks-apikeys-oauth.yaml` (F19-01) and `issues.yaml` (F04-U01) are pasted from section 4 of F28, F19 and F04 **after** the cross-doc fixes and in the order foundation, `developer-platform`, `webhooks-apikeys-oauth`, `issues` (the check verifies the order in `PASTE-LOG.md`); every embedded YAML block in the feature docs gets the banner "non-normative after paste"; merged lint passes; no placeholder fragment of 5 lines remains for these three modules | M | U38 |
| U40 | Contract README and naming rule (D-14, H4) | docs | a | `draqen-api/contract/README.md` (extends the file F00-U56 creates), `contract/CODEOWNERS` entries | F00-U56 | states the role of `_base.yaml`, `common.yaml`, module fragments, `operations.json`, `examples/`, `conformance/`; one naming rule `<module>.yaml` kebab-case; owner per file; the legacy names are listed with their renames (`f21-data.yaml` to `import-sync-export.yaml`, `f22-audit-retention-security.yaml` to `audit-retention-security.yaml`, SKIP-LIST O12); link check passes | S | U39 |
| U41 | MCP write tools and per-tool opt-in | api | c | `internal/mcp/tools/issues_write.go`, `internal/mcp/tools/comments_write.go`, `internal/mcp/tools/customers_write.go`, `internal/mcp/tools/idempotency.go` | U25, U26 | RULE-32,33; `save_issue` gate failure then retry in one call succeeds; every write tool off until opted in; `save_comment` internal only; `save_comment_public` and `save_customer` separate opt-in; remote images stripped on write; derived idempotency key for every `save_*` (credential, tool, canonical arguments, 60 s bucket; proposal); presets verified | L | U27 |
| U42 | Python and Go conformance runners | infra | b | `draqen-sdks/python/tests/test_conformance.py`, `draqen-sdks/go/conformance_test.go` | U10, U13, U16 | the Python (sync and async) and Go SDKs pass the same cases as the JS SDK | S | U43 |
| U43 | Docs: Python, Go, CLI and MCP pages and samples | docs | b | `draqen-docs/src/content/docs/{cli/*,mcp/*}`, `draqen-docs/src/content/docs/sdks/{python,go}.md`, `draqen-docs/samples/{python,go,cli}/*` | U30, U12, U15, U19, U26 | every file exists with real content; samples execute against mock in CI; MCP pages describe presets, `include_restricted` and `include_internal`, and the credential-kind rules | M | U42 |
| U44 | Release pipeline: Python, Go mirror, CLI archives | infra | b | `deploy/ci/includes/release-py-go-cli.yml`, `.goreleaser.yaml`, `scripts/release/publish_pypi.sh` | U03, U12, U15, U19, U31 | dry-run pipeline produces the wheel, the Go tag mirror and CLI archives with checksums; `draqen-ops` archive separate from `dq`; SDK drift check blocks release | M | U43 |
| U45 | E2E: SDK, CLI and MCP | api | b | `tests/e2e/sdk_cli_mcp_test.go` | U32, U10, U17, U25, U26 | e2e on Floci: SDK create/update with gate, CLI import dry-run, MCP read tools through an `audience='mcp'` key, restricted issue never returned with both settings off | M | after the others |
| U46 | SDK typed banned error, Python and Go | api | b | `draqen-sdks/python/draqen/errors_banned.py`, `draqen-sdks/go/errors_banned.go` | U10, U13, U33, U42 | on 403 `account_banned` each SDK raises `AccountBannedError`; never retried; the conformance case passes in both | S | U34 |
| U47 | Docs: webhooks, OAuth, guides and reference | docs | a | `draqen-docs/src/content/docs/{webhooks,oauth,guides,reference}/*` | U30, U01 | every file of the section 9.4 tree under these folders exists with real content; `guides/incremental-sync.md` documents `GET /v1/sync` and `/v1/sync/bootstrap` (`order_by=updated_at` is a listing order only); webhook verification samples use millisecond timestamps | M | U31 |
| F28-U48 | MCP connectors (outbound): allow-list, store, secret reference (after first release, proposal) | api | after | `internal/mcp/connectors/{store,allowlist,secrets}.go`, `db/migrations/mcp/*_connectors.sql` | F28-U26, F18-33 | table `mcp_connectors (id, workspace_id, name, url, auth_kind, secret_ref, tool_allow jsonb, enabled)`; admin-only create; https only; allow-list of hosts per instance; secret stored in the vault, only a reference in the row; off by default; audit events | M | F28-U49 |
| F28-U49 | MCP connector client: tool discovery, per-loop tool scope, egress guard (after first release, proposal) | api | after | `internal/mcp/connectors/{client,scope,egress}.go` | F28-U48, F28-U23, F18-34 | tool list cached 5 minutes; a loop may call only the tools it lists (`tool_allow` intersection); calls run with the loop run-as ceiling; SSRF and private-address block (RULE-58); 30 s timeout; payload redaction in run history | L | F28-U50 |
| F28-U50 | UI: Settings > Integrations > MCP connectors (after first release, proposal) | ui | after | `src/features/admin-integrations/mcp-connectors/*` | F28-U48, F26-U21 | list, add, test connection, tool allow-list editor; secret input write-only; states and axe 0 serious; shown under `/admin/mcp` (server) as a second tab | M | F28-U49 |

47 units (U36-U40 are the contract tooling added in batch 15, U41-U47 the slice splits of batch 18; the sixth tooling piece is F00-U56); U01-U05 land first (tooling), then the slice a units, then slice b and c.

**As built (batch 14 part 4, F28-U01, `draqen-api` PR #111, contract paste):** `contract/developer-platform.yaml` carries 11 operations and the root marker `x-draqen-stability: designed`, so no routes are generated from it; `contract/PASTE-LOG.md` records the paste. Follow-ups: the `x-permissions` pseudo-atoms `[none]` and `[authenticated]` need a convention (public is `[]`); mixed absolute and `/v1`-relative paths with a path-item `servers` override (check the SDK generator); the public file advertises unimplemented operations (add a per-operation stability marker or a note in the contract README); the `designed` value is not validated against an allowed set; the `/v1/version` shape against the F00 `Version` schema; the U39 and U37 checks were not run.

## 11. Test plan

**Unit.** Merge tool golden files (conflicts, dangling refs, determinism); lint rule fixtures; retry delay math (table of `Retry-After`, reset epochs, jitter bounds with seeded RNG); filter builders (every comparator, nested `or`, relative durations `-P2W`, `custom_fields.sev`); identifier parsing (`dq-123`, `DQ-0` invalid, `DQ-123x` invalid, UUID untouched); optional/unset/null encoding; webhook verification vectors (valid, one-byte tamper, stale 61 s, future 61 s, rotated secret, missing header, non-hex signature); MCP scope matrix (read key calling `save_issue`, write key with `write` allow-list missing the tool); ref resolver ambiguity.
**Contract.** `developer-platform.yaml` conformance per operation (Schemathesis against Floci); all SDK operations table `operations.json` equals merged spec (no drift); mock responses validate against their own schemas for every public operation (`dq mock --self-test`).
**Conformance (U16).** Scripted server cases: (a) 429 with `Retry-After: 2` then 200 -> exactly one retry after >= 2 s (fake clock); (b) 503 x2 then 200 with POST -> same `Idempotency-Key` on all 3 requests; (c) 409 `request_in_progress` -> retry; (d) 422 `gate_failed` with `onGateFailed` -> second PATCH body is a superset and has a new idempotency key; (e) `cost_exceeded` with 4 h reset -> throws immediately; (f) pagination over 3 pages with `limit=120` stops after the second request; (g) moved identifier followed once; (h) unknown enum value `status.type="paused"` survives; (i) 500 not retried; (j) `ConnectionError` retried for GET only when no response received for POST without key (impossible since key always sent) -> retried.
**Integration (Floci/docker).** CLI `dq dev` smoke; `dq import start` dry-run on a Linear fixture; `dq config export` -> `config import --preview` on a fresh workspace; MCP full flow: OAuth `dqc_mcp` code+PKCE -> `initialize` -> `tools/list` -> `save_issue` create -> `get_issue DQ-n` -> `save_issue` with gate failure -> retry; webhook delivery verified by each SDK helper against a real delivery.
**Security.** Tenant isolation: MCP key of workspace A calls `get_issue` with an identifier of B -> not found; `X-Draqen-Workspace` mismatch rejected; IDOR on `/v1/mcp/usage-log` as non-admin -> 403; `audience='mcp'` key on `/v1/issues` -> 403 `key_audience_mismatch`; customer token on `/mcp` -> 403; internal comment never returned to a role lacking `comment.read.internal` through `list_comments`; prompt-injection hygiene: tool results wrap user content in fenced blocks and never include instructions to call tools (tested with a malicious issue body: result contains the text only inside a `content` field); CLI credentials file mode 0600; no secrets in `--verbose` output; explorer token not sent cross-origin (Playwright network assertion); injection: filter strings with SQL metacharacters pass through to parameterised queries.
**Performance (budgets).** `GET /v1/version` p95 < 20 ms warm; `tools/list` p95 < 50 ms; `tools/call get_issue` p95 < 150 ms (one issue incl. relations) and `list_issues` first=50 p95 < 250 ms at 1M issues per `15-performance-budget.md`; ref resolution adds < 10 ms; usage sink handles 2 000 rows/s without blocking; mock server 2 000 req/s; JS SDK bundle < 40 KB gz; CLI start < 80 ms (`dq version`); explorer chunk lazy and first interactive < 1.5 s on mid laptop.
**Accessibility.** Explorer page axe, keyboard-only run through a try-it request, screen-reader names for the write switch and dialog; docs site axe on 5 templates.
**i18n.** Pseudo-locale on explorer toolbar and dialog (no truncation); MCP/CLI/SDK messages are English only (documented), error `message` strings from the server are localised by `Accept-Language` and SDKs forward the header option `locale`.
**R2 test lines (batch 18).** R2-S4: golden test per read tool, the resolver and `search_documentation`: a restricted issue and an internal comment never appear with `include_restricted` and `include_internal` false, even for an admin; an invisible `moved_to` target answers `not_found`. R2-S5: table-driven credential-kind by endpoint test (session, `explorer`, `audience='api'` key and a customer token on `/mcp` all `403`). R2-S6: no field of `McpUsageEntry` or `mcp_usage_log` can hold an identifier or an argument hash (contract test enumerates the fields). R2-O5: the explorer iframe has an opaque origin and cannot read the host page; an explorer token is refused on every `x-mints-secret` operation and on `createExplorerToken`; `save_comment_public` and `save_customer` are off in every preset except `support` and `full`; a derived idempotency key makes a repeated `save_*` call a no-op. R2-X6: per-workspace MCP cap and reserved concurrency. Webhook `verify` vectors include a millisecond timestamp near now and a stale one.
**D-04/05/06/10/16 test lines.** D-04: `dqc_cli` and `dqc_mcp` show the consent screen, consent is remembered per workspace and audience, default scope `read`, a `/mcp` token is refused on `/v1`. D-05: a fresh workspace with MCP enabled lists read tools only; `save_issue` is `tool_not_available` until opted in; a tool added in a test registry enters off; annotations present in `tools/list`. D-06: the session token never reaches Scalar (network capture), explorer token expires <= 15 min and dies with the session, CSP blocks a remote script. D-10: `go list -deps ./cmd/dq` contains no database driver; `draqen-ops import local` writes `submitted_via='ops'` and an audit row. D-16: `POST /v1/oauth/register` returns `404 registration_disabled` with the flag off; no `dcr_enabled` field in the contract. Resolver: an invisible issue never appears as an ambiguity candidate or suggestion; `mcp_usage_log` has no identifiers.
**Migration.** `0300/0301` up/down; partition creation for next month; existing workspaces get a `mcp_settings` row lazily (absent = disabled); `api_keys.audience` default backfills all rows to `api`.

## 12. Observability

Log fields (structured): `request_id, workspace_id, user_id, principal_kind, client (sdk-js|sdk-python|sdk-go|cli|mcp|explorer|ui), sdk_version, operation_id, mcp_tool, mcp_outcome, cost, rate_limited`. Metrics: `api_requests_total{operation,status,client}`, `api_deprecated_calls_total{operation}`, `mcp_tool_calls_total{tool,outcome}`, `mcp_tool_duration_seconds{tool}`, `mcp_usage_dropped_total`, `mcp_rate_limited_total`, `explorer_spec_requests_total`, `sdk_below_min_version_total{lang}` (from User-Agent), `contract_merge_duration_seconds` (CI). Traces: span `mcp.tools/call` with child spans per service call, attribute `mcp.tool`. Alarms: MCP `error` outcome rate > 2% for 10 min; `mcp_usage_dropped_total > 0` for 15 min; deprecated operation calls after its sunset date (page the API owner); contract drift check failing on main; p95 `tools/call` above budget 15 min. Dashboard "Developer platform": requests by client, MCP calls by tool/outcome, 429 rate by subject kind, deprecated call counts, SDK version distribution.

## 13. Rollout

- Flags/entitlements: `api` (always on, Free limited), `oauth_apps`, `mcp` (+ instance flag `mcp.enabled`, **default off** and switched on by the release configuration, R2-O3; workspace `mcp_settings.enabled` default off), `oauth.dcr` instance flag (off), `explorer.enabled` instance flag (**default off**, switched on with F28a). Kill switches: the instance flag off turns `/mcp` into 503 `mcp_disabled` within 30 s; the explorer flag off removes the route.
- Order: (1) U01-U05 tooling and mock (unblocks UI); (2) SDKs/CLI against the mock; (3) migrations `0300/0301` and R-F28-4 before U26; (4) platform endpoints; (5) MCP; (6) explorer; (7) docs + release dry runs; (8) publish per slice: **API v1.0.0 ships F28a and the MCP read tools of F28b**; Python and Go SDKs, the `dq` CLI and the MCP write tools follow as `0.x` previews until their conformance suite is green.
- Backfills: none; `api_usage_hourly` starts empty.
- Docs to update: `12-api-conventions.md` (add `X-Draqen-Api-Version`, `Deprecation`/`Sunset` headers, `X-Draqen-Client`, `/mcp` and `/.well-known/oauth-protected-resource` in the edge endpoint list, `WWW-Authenticate`), `ui/admin-integrations.md` (MCP page fields from section 9.2), `catalogs/permissions.md` (nothing new), `08-keyboard-shortcuts.md` (R-F28-5), `data-model/06` (R-F28-1/2/3), `data-model/01` (R-F28-4 and seeded OAuth clients).

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended (used in this doc) | Impact if wrong |
|---|---|---|---|---|
| D-F28-1 | Explorer library | Scalar / Swagger UI / Redoc | **Scalar** for the login-only interactive explorer; Redoc only for the static reference in the docs site | Swap is local to `ScalarHost.tsx` (S); Swagger UI would cost bundle size and Shadow DOM fixes |
| D-F28-2 | (**ANSWERED Nov 17**: DCR off by default; batch 15: instance flag only) MCP OAuth client registration | (a) first-party `dqc_mcp` + API keys only; (b) also Dynamic Client Registration | **(a) by default, (b) built but off** (instance flag `oauth.dcr` only; `mcp_settings.dcr_enabled` dropped) | Without DCR some MCP clients need an API key; with it on, admins must approve pending apps |
| D-F28-3 | (**ANSWERED Nov 17**: public reference and guides, explorer behind login) Public vs login-only API docs | everything login-only / guides + static reference public, interactive explorer login-only | **second**; the spec is already shipped inside the public SDK packages | If the "behind login" decision meant the spec itself is secret, drop the static reference and publish SDKs without the spec (M) |
| D-F28-4 | SDK generation approach | fully generated clients / generated types + hand-written ergonomics | **types and operation tables generated, ergonomics hand-written** (needed for RULE-14,16,17) | Fully generated clients would lose gate recovery, iterators, filter builders |
| D-F28-5 | MCP hosting | in the `api` Lambda / separate Lambda with response streaming | **in `api`** (stateless JSON, no push) | Separate function later only if server push is needed (adds a route, no contract change) |
| D-F28-6 | Deprecation window | 2 releases (conventions) / 180 days + 2 releases | **180 days and 2 minor releases**, whichever is longer | Shorter breaks integrators; longer slows cleanup |
| D-F28-7 | Mock engine | own Go mock / Prism | **own Go mock** (cursor pagination, `Prefer` errors, stateful mode, single binary in `dq`) | Prism would need Node and custom pagination hacks |
| D-F28-8 | Go SDK repo | subtree mirror / separate repo from day one | **mirror from monorepo** | A separate repo adds manual syncing; module path is the same either way |
| D-F28-9 | MCP admin-scope tools at launch | none / key and webhook management tools | **none** (smaller blast radius for agents) | Adding later is additive (allow-list already supports `admin`) |
| D-04 | First-party OAuth clients | (a) consent for all, per workspace and audience, default `read`; (b) auto-approve read only; (c) API keys only at launch | **ANSWERED batch 15: (a)** | silent grants |
| D-05 | MCP write tools default | (a) off, read-only once enabled, per-tool write opt-in, annotations; (b) small safe-write set on; (c) read-only MCP at launch | **ANSWERED batch 15: (a)** | prompt injection to write |
| D-06 | Explorer token | (a) scoped short-lived token, bucket by credential, self-hosted pinned Scalar with CSP; (b) separate-origin iframe; (c) static only | **ANSWERED batch 15: (a)** | session token exposure |
| D-10 | Operator commands | (a) separate `draqen-ops` binary, `dq` API-only; (b) keep with grant and audit; (c) dev profile only | **ANSWERED batch 15: (a)** | bypass paths in the end-user CLI |
| D-14 | Contract source of truth | (a) fragments only, `openapi.yaml` generated in CI, embedded YAML non-normative after paste; (b) commit and drift-check; (c) bespoke Go tool only | **ANSWERED batch 15: (a)** | drift |
| D-16 | DCR | keep built but off; instance flag only | **ANSWERED batch 15** | incoherent pre-auth flag |

### 14.1 Alternatives considered (short)
| Topic | Chosen | Rejected | Cost of the choice |
|---|---|---|---|
| MCP write tools | off, opt in per tool (D-05 a) | safe-write set on (b), read-only MCP (c) | admins must click each write tool |
| First-party clients | consent always (D-04 a) | auto-approve read (b) | one extra screen on first use |
| Explorer credentials | scoped short-lived token (D-06 a) | iframe on another origin (b), static docs only (c) | one more endpoint and token kind |
| Operator commands | separate binary (D-10 a) | keep in `dq` with grants (b) | two binaries to release |
| Contract | fragments, generated merged file (D-14 a) | commit generated file with drift check (b) | CI must produce the artefact for every consumer |

### 14.2 Risks and limits
| Risk or limit | State | Mitigation / owner |
|---|---|---|
| Claims about the MCP spec and Linear's MCP are reviewer recall | unverified; re-check before U23 | re-check before U23; owner F28 |
| Fragments are still placeholders until U39 | listed in the build order; SDK and mock units use the stub | U39 paste check; owner F28 |
| Per-tool write opt-in may be tedious for large tool lists | tool groups are a later UI nicety, not a default | presets and per-tool groups in the settings page (R2-O5); owner U41 |
| Scalar is a third-party library | pinned, self-hosted, CSP, scoped token limits the blast radius | pinned, self-hosted, sandboxed iframe, scoped token (R2-O5); owner U29 |
| `draqen-ops` needs its own release and docs | U19, U31 | U19, U44; owner F28 |

### 14.3 Non-goals
Marketplace, MCP push or sessions, GraphQL, admin-scope MCP tools, third-party tool plugins, operator commands in `dq` (see section 1).

## 15. Definition of done

Three lists, one per slice; the union is the old definition of done.

### 15.1 F28a (API v1.0.0)
- [ ] `contract/developer-platform.yaml` merged; `dq contract merge|lint|diff|changelog` in CI on the merged file; `openapi.yaml`, `openapi.public.yaml`, `operations.json` **generated in CI, not committed**; error-code drift check (U37) and paste check (U39) green; lint rule for `x-mints-secret` green.
- [ ] R-F28-1..5 accepted by owners (or defaults applied) and migrations `0300/0301` merged with down scripts.
- [ ] JS SDK passes the conformance suite (RULE-8..21), has README, examples, and the publish dry-run succeeds; mock server serves all public operations.
- [ ] Explorer behind login in the sandboxed iframe with the write guard (flags default off, switched on by the release); docs site core complete with executable samples; static reference rendered.
- [ ] Deprecation and version headers live; policy pages published; changelog pipeline works.
- [ ] Performance budgets met; accessibility checks pass; observability dashboards and alarms created.

### 15.2 F28b (read tools shipped with v1.0.0; the rest as `0.x` previews)
- [ ] MCP server core, resolver and read tools; allow-list, scoping, visibility ceiling, usage log (`target_count` only), rate limit; the official MCP inspector passes; security tests of section 11 green.
- [ ] Python and Go SDKs pass the same conformance cases; `dq` binary builds for macOS/Linux/Windows with exit codes tested; `draqen-ops` builds; release of Python, Go and CLI artefacts succeeds in dry run.

### 15.3 F28c
- [ ] MCP write tools (per-tool opt-in, presets, customer-visible writes separate), OAuth metadata, optional DCR (off), stdio proxy.
- [ ] No atoms or events added (no addendum files needed).
