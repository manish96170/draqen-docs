# F28 Stage 5: Initial Zoom Out Review (condensed)

**Target:** `docs/features/F28-sdks-cli-mcp-explorer.md` (full file, 1011 lines). **Standard:** zoom-out-standard.md.
**Reviewers:** `egm-zoom-out` (completed: 14 Major + 10 Nit), `egm-inventive-catalyst` (completed: 7 Major + 10 Nit).
Coverage: both read the target, `12-api-conventions.md`, ADR-010. Neither read F19, F21, F04 or data-model files; no codebase search possible (read/glob only). No read denied.
Condensed by the orchestrator.

## Zoom-out findings (ZO)
- ZO-M1 Major: usage sinks and in-memory counters break on Lambda (§2.2 l.60, §8.9 l.813/865, §8.4 l.706, R-F28-3, RULE-36); RULE-36 promises a row per call but sink drops on overflow. Options: synchronous insert; logs/EMF aggregated out of band; per-invocation batch flushed before return.
- ZO-M2 Major: default MCP allow-list enables every write tool (R-F28-1 l.98). Options: read-only default; small safe-write set; keep with confirmation and audit.
- ZO-M3 Major: auto-approved `dqc_cli`/`dqc_mcp` with wildcard loopback ports and no consent (l.25, 121, 788). Options: always consent; auto-approve read only; device flow for CLI.
- ZO-M4 Major: `dcr_enabled` is per-workspace but DCR is pre-auth (l.95, 876). Options: instance-level only with pending clients; drop DCR from launch; document effective-at-authorize.
- ZO-M5 Major: `moved_to`, ambiguity candidates and suggestions can leak invisible objects (l.26, 565, 585). Options: resolver contract and tests; disable suggestions; return count only.
- ZO-M6 Major: `mcp_usage_log.targets` and usage-log endpoint expose identifiers to admins (l.100-117, 537, 280-317). Options: store only for `ok` and filter on read; counts only; extra atom.
- ZO-M7 Major: usage endpoint authorization inconsistent; `subject=me` can show workspace-wide `top_endpoints`; `api_usage_hourly` lacks RLS (l.185-208, 535, 698-706, 119). Options: two atoms; admin-only; return `top_endpoints` only for workspace.
- ZO-M8 Major: explorer sends full session token to third-party renderer; write guard is client-side (RULE-40 l.597, §9.1 l.890-893). Options: short-lived scoped token; CI assertion of no external calls; static reference only.
- ZO-M9 Major: RULE-9 contradicts conventions and RULE-35a on `cost_exceeded` retry (l.559, 589). Options: error carries declared cost and cap; never auto-shrink; per-object cost in `operations.json`.
- ZO-M10 Major: JS webhook `verify` sample contradicts RULE-19 (signs only raw body, uses body timestamp) (l.742-749 vs 569). Options: fix sample; remove code, point at vectors; add CI check.
- ZO-M11 Major: lint rules and own fragment do not match conventions (mutation wrapper only for issue family, `last/before`, missing idempotency/pagination/429 refs/examples). Options: soften rules; resolve X1/X9 first; add `x-lint-exempt`.
- ZO-M12 Major: `dq import local` bypasses import-grant policy and gates (l.792, 578, conventions l.118). Options: cut; require grant and audit; limit to dev profile.
- ZO-M13 Major: SDK default `updated_at` sync order and guide conflict with conventions (use `/v1/sync`) (l.566, 912). Options: add `sync` resource; document watermark caveat; drop guide.
- ZO-M14 Major: scope too large (35 units, 3 SDKs, CLI, ~40 MCP tools, explorer, docs, mock, release pipeline, four bespoke generators, lockstep SDK versions) with code-level altitude. Options: launch minimum; split into separate features; decouple SDK semver and use existing generators.
- Nits: spec endpoint gating vs public spec; MCP handler status codes (403 vs 402, -32001 vs 503); `calls_per_hour` needs a workspace bucket that does not exist; idempotency key on read-only `POST /issues/query`; Sunset vs "only in /v2"; garbled test (j); ADR-010 stale; missing capabilities (file flow helper, SSO policy, CORS on /mcp, image result size, agent-session events); entitlement questions; plaintext credential fallback warning.

## Catalyst findings (IC)
- IC-M1 Major: "launch scope = everything" (3 SDKs, 5 generators, merge/lint toolchain, mock, 12-section docs, release pipeline; operator commands in end-user CLI). Options: segment by audience and time with separate ops binary; generate secondary SDKs; keep scope with tiers.
- IC-M2 Major: MCP defaults plus untrusted content form a prompt-injection write path (default allow-list read+write; unclear computed vs stored; fenced blocks only hygiene). Options: read-only default with explicit write opt-in and tool annotations; public-surface firewall; origin marking.
- IC-M3 Major: token audience crossing: `audience='api'` keys accepted on `/mcp`; no resource binding for OAuth tokens; auto-approved clients with `write` default; missing negative tests. Options: bind tokens to surface; mark and log; drop auto-approval.
- IC-M4 Major: explorer exposes session token to third-party bundle; `X-Draqen-Client` used to choose bucket. Options: short-lived explorer token and bucket by credential type; sandboxed iframe on separate origin; accept with CSP/SRI.
- IC-M5 Major: visibility leaks via suggestions, `moved_to`, usage log targets, `search_documentation` index, `Tool.Atoms` not enforced centrally. Options: visibility in resolver contract plus atoms derived from `operations.json`; reduce surface; tests only.
- IC-M6 Major: serverless assumptions break batched sinks and in-memory counters; SSE invalidation does not exist on Lambda. Options: emit then aggregate; synchronous batched write per invocation; Lambda extension.
- IC-M7 Major: JS webhook verify sample contradicts RULE-19 and conventions (stale check would reject retries). Options: spec-derived test vector; remove sample.
- IC nits: public spec gating and per-plan annotation; `/v1/version` build fingerprint; `PATCH /v1/mcp` allow-list merge semantics undefined; `/mcp` emitted into SDK; usage SQL and `me` scope; retention partition granularity; MCP default 600/h shares user bucket and `dq webhook listen` polling cost; MCP protocol versions to re-check; missing vs Linear/Jira (agent delegation surface, MCP tool gaps, IP allow-list, sandbox, connected-apps page); `mcp.manage` atom marked as existing, verify.
