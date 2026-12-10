# Decisions, Lane E: desk, automation, integrations

Scope: F15 SLA, calendars (34.5), F16 support desk, email (40), F17 notifications, realtime (36), F18 rules engine (29.5), F19 webhooks, API keys, OAuth (38.5), F20 integrations (46.5).
Remaining: ~225 session-days (Dec 9 2026 snapshot). Migration hours 16 to 19.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 11 2026 owner decisions that touch lane E (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- A5: catalogue keys `sla.policies.max`, `sla.calendars.max` (api #168). A3 and A4: `x-permissions-mode`, `[none]`, `[authenticated]`; sweep your own fragments.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- OWNER (api #160, F15): `sla.policies.max` and `sla.calendars.max` are missing catalogue keys; second-atom convention for the four operations; `per_object` base 0 versus 1; audit class and write envelope; the path parameter name `{issue_id}` versus `{ref}`/`{id}`.
