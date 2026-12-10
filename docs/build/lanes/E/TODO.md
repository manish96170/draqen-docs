# TODO, Lane E: desk, automation, integrations

Scope: F15 SLA, calendars (34.5), F16 support desk, email (40), F17 notifications, realtime (36), F18 rules engine (29.5), F19 webhooks, API keys, OAuth (38.5), F20 integrations (46.5).
Remaining: ~225 session-days (Dec 9 2026 snapshot). Migration hours 16 to 19.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Open
- **Sync 5:** api #136 closed `client_secret` writeOnly, the `IncomingEndpoint` split and the https patterns (webhook endpoint URLs excepted); remaining F20 items: type-dependent `x-permissions` convention and `expected_version` on `updateChannelRoute`. OWNER: confirm seeding of the `view_insights` entitlement.
- F20 contract (api #128): `client_secret` writeOnly; split `IncomingEndpoint` (create versus read); https patterns on URL fields; decide all-of versus any-of for type-dependent `x-permissions`; check the F20 doc YAML is valid; add `expected_version` to `updateChannelRoute`.
- F19 contract (api #131): reconcile `getApiUsage` and `getOpenApi` ownership; add the `/.well-known/oauth-authorization-server` operation or document why not; `redirect_uri` constraints; entitlement `webhooks` coverage; keep introspection out of scope.

