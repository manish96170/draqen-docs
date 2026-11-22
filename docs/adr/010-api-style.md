# ADR-010: API style = REST + OpenAPI with Linear's conventions

Status: **Accepted (Nov 16)**. Requirement: "same as Linear"; Linear's API is GraphQL, and the owner chose to **keep REST** and copy Linear's rules (pagination, filtering, rate limits, webhooks, errors).

## What we copy from Linear
Cursor pagination (`first`/`after`, `pageInfo`), comparator filters with `or`, relative ISO-8601 dates, the `{success, entity, lastSyncId}` mutation result, leaky-bucket rate limits with the same header names and numbers, signed webhooks with the same retry schedule, `DQ-123` identifiers accepted wherever an id is, API keys and OAuth apps (with actor authorization), and an MCP server wrapping the same API.

## What changes because it is REST
| Linear (GraphQL) feature | Our REST equivalent |
|---|---|
| Client chooses fields | `?include=assignee,labels` expansions and `?fields=` sparse fieldsets; default shape is stable |
| Complexity scoring by query | **Cost units per request**: base cost per endpoint + expansions x page size; same headers as Linear (`X-Complexity`, `X-RateLimit-Complexity-*`); max cost per request enforced |
| One endpoint | Resource paths under `/v1`; `POST /v1/issues/query` for filters too large for a URL |
| Schema explorer | OpenAPI + interactive explorer (Scalar/Swagger UI/Redoc) |
| Typed SDK from schema | JS and Go SDKs generated from `openapi.yaml` |
| N+1 control | Server-side batch loading in list endpoints, `include` expansions are joined, not looped |

## Impact on earlier decisions
Reverts the temporary GraphQL notes: contract is `contract/openapi.yaml`, Go codegen `oapi-codegen`, UI data layer RTK Query with generated endpoints. The dashboard's GraphQL habits do not apply here.

## Revisit trigger
If the UI needs many round trips per screen (e.g. dashboards with 10+ widgets) we add composite "view model" endpoints (`GET /v1/views/{id}/data`), not GraphQL. Re-open this ADR only if that approach fails.

## SDKs (updated Nov 16)
JS, **Python**, Go SDKs generated from `openapi.yaml`, plus CLI, MCP server, API explorer.

## Addendum (Nov 20, batch 15): pointer and stale text (X10)
The cross-cutting rules live in `12-api-conventions.md`, which is the current text: it uses `page_info` (not `pageInfo`), `last_sync_id`, snake_case, a declared cost formula and generated SDKs from the merged contract. Where this ADR's earlier wording (`pageInfo`, `lastSyncId`, SDK list, cost formula) differs, **conventions win**. The contract source is the per-feature fragments; `openapi.yaml` is generated in CI and not committed (D-14). Not rewritten here: the ADR keeps its history.
