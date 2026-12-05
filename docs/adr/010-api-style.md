# ADR-010: API style = REST + OpenAPI with Linear's conventions

Status: **Accepted (Nov 16)**. Requirement: "same as Linear"; Linear's API is GraphQL, and the owner chose to **keep REST** and copy Linear's rules (pagination, filtering, rate limits, webhooks, errors).

## What we copy from Linear
Cursor pagination (`first`/`after`, `page_info`), comparator filters with `or`, relative ISO-8601 dates, the `{success, entity, last_sync_id}` mutation result (issue-family writes; other writes return the bare object, see `12-api-conventions.md` section 6), leaky-bucket rate limits with the same header names and numbers, signed webhooks with the same retry schedule, `DQ-123` identifiers accepted wherever an id is, API keys and OAuth apps (with actor authorization), and an MCP server wrapping the same API.

## What changes because it is REST
| Linear (GraphQL) feature | Our REST equivalent |
|---|---|
| Client chooses fields | `?include=assignee,labels` expansions and `?fields=` sparse fieldsets; default shape is stable |
| Complexity scoring by query | **Declared cost per request**: 1 per object returned + 0.1 per scalar + the `include` multiplier (per parent object), computed from `first` and `include` before the query; same headers as Linear (`X-Complexity`, `X-RateLimit-Complexity-*`); a request above 10,000 is rejected with `cost_exceeded` (`12-api-conventions.md` section 8) |
| One endpoint | Resource paths under `/v1`; `POST /v1/issues/query` for filters too large for a URL |
| Schema explorer | OpenAPI + interactive explorer (Scalar/Swagger UI/Redoc) |
| Typed SDK from schema | JS, Python and Go SDKs generated from the merged `openapi.yaml` |
| N+1 control | Server-side batch loading in list endpoints, `include` expansions are joined, not looped |

## Impact on earlier decisions
Reverts the temporary GraphQL notes: contract is `contract/openapi.yaml`, Go codegen `oapi-codegen`, UI data layer RTK Query with generated endpoints. The dashboard's GraphQL habits do not apply here.

## Revisit trigger
If the UI needs many round trips per screen (e.g. dashboards with 10+ widgets) we add composite "view model" endpoints (`GET /v1/views/{id}/data`), not GraphQL. Re-open this ADR only if that approach fails.

## SDKs (updated Nov 16)
JS, **Python**, Go SDKs generated from `openapi.yaml`, plus CLI, MCP server, API explorer.

## Addendum (Nov 20, batch 15): pointer and stale text (X10)
The cross-cutting rules live in `12-api-conventions.md`, which is the current text: it uses `page_info` (not `pageInfo`), `last_sync_id`, snake_case, a declared cost formula and generated SDKs from the merged contract. Where this ADR's earlier wording (`pageInfo`, `lastSyncId`, SDK list, cost formula) differs, **conventions win**. The contract source is the per-feature fragments; `openapi.yaml` is generated in CI and not committed (D-14). 
**Refreshed Dec 5 2026 (owner decision X10, `features/DECISIONS-ANSWERED.md` batch 44, B44-4):** the four stale items named above (`pageInfo`, `lastSyncId`, the SDK list and the cost formula) were edited in the text above to match the conventions page; nothing else in this ADR changed, and the status stays Accepted.
