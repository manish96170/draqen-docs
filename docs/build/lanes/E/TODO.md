# TODO, Lane E: desk, automation, integrations

Owner: Denis (lane E). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: F15 SLA, calendars (34.5), F16 support desk, email (40), F17 notifications, realtime (36), F18 rules engine (29.5), F19 webhooks, API keys, OAuth (38.5), F20 integrations (46.5).
Remaining: ~225 session-days (Dec 9 2026 snapshot). Migration hours 16 to 19.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Open
- **Sync 9 (Dec 11):** the `sla.yaml` sweep is merged (api #178); the F14-44 base tables for `sla`, `email` and `desk` are merged (api #182). Review them before your migrations; add the FKs to `statuses` after F06-01 merges.
- **Sync 8 (Dec 11):** api #176 swept integrations and webhooks-apikeys-oauth. Remaining: the `sla.yaml` sweep (4 first-atom operations; in flight, no PR number recorded). The `sla.policies.max` and `sla.calendars.max` keys exist (api #168); use them where the paste left a comment only if the single-key `x-entitlement` form allows it (it does not today).
- **Dec 11 handover (Denis):** (a) F15, F18 and F20 units; F16-U02 paste (the doc block has a known YAML defect: fix in the doc first). (b) Catalogue keys `sla.policies.max` and `sla.calendars.max` exist after api #168 (A5): use them in `sla.yaml` where the paste left a comment instead. (c) Sweep for `x-permissions-mode` (A3), your fragments: `sla.yaml` (4 first-atom operations); `webhooks-apikeys-oauth.yaml` already lists all atoms (set the mode where the doc says ANY-of). Type-dependent `x-permissions` for F20 stays open. (d) Settle how `x-cost` expresses a body-dependent cost; align the issue-contract SLA fields with F04.
- **Sync 7 (api #160):** add the catalogue limit keys `sla.policies.max` and `sla.calendars.max`; settle how `x-cost` expresses a body-dependent cost; generate DTOs when the generator exists; align the issue-contract SLA fields with F04.
- **Sync 5:** api #136 closed `client_secret` writeOnly, the `IncomingEndpoint` split and the https patterns (webhook endpoint URLs excepted); remaining F20 items: type-dependent `x-permissions` convention and `expected_version` on `updateChannelRoute`. OWNER: confirm seeding of the `view_insights` entitlement.
- F20 contract (api #128): `client_secret` writeOnly; split `IncomingEndpoint` (create versus read); https patterns on URL fields; decide all-of versus any-of for type-dependent `x-permissions`; check the F20 doc YAML is valid; add `expected_version` to `updateChannelRoute`.
- F19 contract (api #131): reconcile `getApiUsage` and `getOpenApi` ownership; add the `/.well-known/oauth-authorization-server` operation or document why not; `redirect_uri` constraints; entitlement `webhooks` coverage; keep introspection out of scope.

