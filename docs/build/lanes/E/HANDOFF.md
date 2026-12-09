# Handoff, Lane E: desk, automation, integrations

Scope: F15 SLA, calendars (34.5), F16 support desk, email (40), F17 notifications, realtime (36), F18 rules engine (29.5), F19 webhooks, API keys, OAuth (38.5), F20 integrations (46.5).
Remaining: ~225 session-days (Dec 9 2026 snapshot). Migration hours 16 to 19.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Entries
### Dec 9 2026 sync 2 (api merges after #127)
`draqen-api` main `bdc4ff61`. F20-U01 integrations contract paste and DTOs: #128 (`contract/integrations.yaml`, 40 operations, 36 schemas, `x-draqen-stability: designed`, DTOs in `internal/integrations/api/types*.go`, paste log `contract/PASTE-LOG/integrations.md`). F19-01 contract paste: #131 (`contract/webhooks-apikeys-oauth.yaml`, 42 operations; `getApiUsage` and `ApiUsage` stay in `developer-platform.yaml`; `403` added to every `x-mints-secret` operation and `409` to reveal-once operations). Neither changes `internal/gen` (designed fragments emit no routes). No handlers yet.

### Dec 9 2026 sync (api merges in lane E scope)
`draqen-api` main `dc2972c9`. F18-02 rule definition model, JSON Schema v1, canonical hash: #69. F18-03 smart-value engine with sinks and taint: #100. F18-04 registries and `GET /v1/rules/registry`: #107 (test fix #108). F20-U05 safehttp SSRF guard, CA, address pinning: #71. The module registry of #126 means a module adds one `register_<module>.go` (today only `rules`). Allow-list rows go in `<list>.allow.d/E.txt` since #127.

