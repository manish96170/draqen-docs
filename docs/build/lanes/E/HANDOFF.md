# Handoff, Lane E: desk, automation, integrations

Scope: F15 SLA, calendars (34.5), F16 support desk, email (40), F17 notifications, realtime (36), F18 rules engine (29.5), F19 webhooks, API keys, OAuth (38.5), F20 integrations (46.5).
Remaining: ~225 session-days (Dec 9 2026 snapshot). Migration hours 16 to 19.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
### Dec 10 2026 sync 7: F15 SLA contract paste (api #160)
`draqen-api` main `f3ea8a31`. Counts unchanged. Facts come from the PR body.
- **#160 F15-U18:** `contract/sla.yaml` (38 operations), contract only, `designed`, `internal/gen` unchanged. Four operations name a second atom and keep the first plus a `# also` comment (`catalogue_firstatom_sla_test.go`); `/v1` prefix dropped (`servers: [{url: /v1}]`); local `Problem`, `PageInfo`, `First`, `After`, `IdempotencyKey` replaced by `common.yaml` refs; `IdempotencyKey` on every POST, PUT, PATCH; `PublishResult` renamed `SlaPublishResult` (clash with `identity.yaml`); request strings and arrays bounded with proposed limits; three source defects fixed. Gaps for lane A DECISIONS: the limit keys `sla.policies.max` and `sla.calendars.max` are not in the entitlement catalogue snapshot (`x-limit` is not an allowed extension; they sit in a comment and the description); `x-cost` cannot express the body-dependent cost of the two recalculate operations (25 dry run, 100 otherwise): 100 declared. Open (owner): second-atom convention, `per_object` base 0 versus 1, audit classes beyond the override (`x-audit: security`), write envelope, generic schema names, `{issue_id}` versus `{ref}`/`{id}` path parameter. The issue object fields (`sla_state`, `sla_due_at`, `include=sla`, filters) belong to the issues contract. No Go DTOs (the row's "generated types" need a generator).
- Claim set to `merged`: F15-U18.
- The `expected_version` on `updateChannelRoute` stays open from sync 5; it is not part of this PR.

### Dec 10 2026 sync 5: contract hygiene (api #136)
`draqen-api` main `a7b93011`. Closed in api #136: `client_secret` is `writeOnly`; `IncomingEndpoint` is split (`IncomingEndpointCreated` for the create response); `https` patterns on URL fields except webhook endpoint URLs (they must allow http because of `webhooks.allow_http`); the `\x78` YAML workaround is removed. Still open: all-of versus any-of for type-dependent `x-permissions` (eight first-atom-only operations are allowlisted until the conditional-permission convention exists); `expected_version` on `updateChannelRoute`; the `view_insights` entitlement stays catalogue-only until the owner confirms seeding (source: the implementer's dbtest comment, not the #136 body).

### Dec 9 2026 sync 4: F20 and F19 contract follow-ups (api #128, #131)
Source: PR bodies of api #128 and #131 plus review notes; items marked UNVERIFIED were not re-checked against the YAML.
- **F20-U01 (api #128), from the PR:** `x-permissions` for operations whose atom depends on the path `type` lists all atoms and all-of versus any-of is undecided; `x-entitlement: null` on `connectIntegration`; SDK path convention (relative to `/v1` here, absolute with a servers override in developer-platform); the extension test read the media type `application/x-www-form-urlencoded` as an extension (worked around with a YAML escape on 3 keys; #131 changed the regex instead); the claim file was not created by the PR.
- **F20 review follow-ups (UNVERIFIED):** `client_secret` should be `writeOnly`; `IncomingEndpoint` should be split into a create and a read shape; URL fields need `https` patterns; the F20 doc YAML must be valid; the `updateChannelRoute` request lacks `expected_version` (a defect in the F20 doc, to fix in the doc and then in the contract).
- **F19-01 (api #131), from the PR:** `getApiUsage`, `getOpenApi` and `ApiUsage` are owned by `developer-platform.yaml`, so this fragment carries slices a and b only (F19 4.2 declares them as slice c: reconcile); `/.well-known/oauth-authorization-server` is in F19 4.1 but 4.2 has no operation for it; which webhook operations besides list and create need entitlement `webhooks`; `[none]` for public operations is reused from F28-U01; `internal/openapi/embed.go` and the mock server are not built (belong to F19-15 and the F28 pipeline).
- **F19 review follow-ups (UNVERIFIED):** constrain `redirect_uri`; keep token introspection a documented **non-goal** (F19 section 1 lists it), so no operation is added.

### Dec 9 2026 sync 2 (api merges after #127)
`draqen-api` main `bdc4ff61`. F20-U01 integrations contract paste and DTOs: #128 (`contract/integrations.yaml`, 40 operations, 36 schemas, `x-draqen-stability: designed`, DTOs in `internal/integrations/api/types*.go`, paste log `contract/PASTE-LOG/integrations.md`). F19-01 contract paste: #131 (`contract/webhooks-apikeys-oauth.yaml`, 42 operations; `getApiUsage` and `ApiUsage` stay in `developer-platform.yaml`; `403` added to every `x-mints-secret` operation and `409` to reveal-once operations). Neither changes `internal/gen` (designed fragments emit no routes). No handlers yet.

### Dec 9 2026 sync (api merges in lane E scope)
`draqen-api` main `dc2972c9`. F18-02 rule definition model, JSON Schema v1, canonical hash: #69. F18-03 smart-value engine with sinks and taint: #100. F18-04 registries and `GET /v1/rules/registry`: #107 (test fix #108). F20-U05 safehttp SSRF guard, CA, address pinning: #71. The module registry of #126 means a module adds one `register_<module>.go` (today only `rules`). Allow-list rows go in `<list>.allow.d/E.txt` since #127.

