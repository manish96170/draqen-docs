# Decisions, Lane E: desk, automation, integrations

Scope: F15 SLA, calendars (34.5), F16 support desk, email (40), F17 notifications, realtime (36), F18 rules engine (29.5), F19 webhooks, API keys, OAuth (38.5), F20 integrations (46.5).
Remaining: ~225 session-days (Dec 9 2026 snapshot). Migration hours 16 to 19.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 11 2026 sync 10: DECIDED B58-PERM1, implemented in api #186
- **DECIDED (owner "ok", Dec 11 2026):** the three SLA operations list one required atom; the conditional atoms are in the description and checked by the handler. The OWNER item of sync 9 about static `all` is closed. Still to confirm: `sla.override` as a scope filter on `listSlaOverrides`.
- **DECIDED B58-EMAIL1, implemented in api #185:** the unique index question of sync 9 is closed.
### Dec 11 2026 sync 9: OWNER item from api #178 and #182 (no owner answer recorded)
- **PROPOSED-BY-LANE-A, awaiting owner OK (B58-PERM1, Dec 11 2026; explanation in DECISIONS-ANSWERED batch 58); TODO lane E: follow-up api PR after the OK:** recommendation: single always-required atom, the handler checks the rest, later `x-permissions-conditional`. `createSlaPolicy`, `publishSlaPolicyVersion` and `listSlaOverrides` are `all` over atoms needed only for a body value or case; keep, single required atom (handler checks the rest), or a future `x-permissions-conditional`. Whether `sla.override` is required or an alternative to `sla.report.read` for `listSlaOverrides` is also open.
- **DECIDED (B58-EMAIL1, Dec 11 2026, delegated to lane A; api PR number to be filled by the next sync):** unique per (workspace, provider, provider message id) with `ON CONFLICT DO NOTHING` for ingestion dedupe; the resolver must not pick arbitrarily when providers reuse ids.
- **RECOMMENDATION awaiting owner OK (B58-SUPPORT-BP):** Support blueprint JSON (step 12) deferred until the F03 blueprint units land.
### Dec 11 2026 sync 8: DECIDED A3, A4, A5 (given Dec 10 2026, batch 57; landed)
- **DECIDED A5:** `sla.policies.max` (Pro 3, Plus 20, Enterprise unlimited) and `sla.calendars.max` (Pro 1, Plus and Enterprise unlimited) are in the catalogue snapshot (api #168). `sla.yaml` keeps the route gate `sla` because `x-entitlement` takes one key and the limits are counts checked in the handler.
- **DECIDED A3, A4:** swept in api #176: `integrations.yaml` (connect, update, testIntegration, listProviderChannels get mode `any`; public OAuth callback `[none]`; signed edge operations keep `[]`) and `webhooks-apikeys-oauth.yaml` (the six ApiKey operations and `decideAuthorizationRequest` get mode `any`, doc text is "own | broader"). The `sla.yaml` sweep (4 first-atom operations) is in flight.
- Still OWNER: `per_object` base 0 versus 1, audit class and write envelope for sla, the path parameter name `{issue_id}` versus `{ref}`/`{id}`.

### Dec 11 2026 owner decisions that touch lane E (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- A5: catalogue keys `sla.policies.max`, `sla.calendars.max` (api #168). A3 and A4: `x-permissions-mode`, `[none]`, `[authenticated]`; sweep your own fragments.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- OWNER (api #160, F15; the two catalogue keys are DECIDED A5, Dec 10 2026, api #168): `sla.policies.max` and `sla.calendars.max` were missing catalogue keys; second-atom convention for the four operations; `per_object` base 0 versus 1; audit class and write envelope; the path parameter name `{issue_id}` versus `{ref}`/`{id}`.
