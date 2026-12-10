# Decisions, Lane F: data, analytics, UI shell, translation

Scope: F21 import, sync, export (44.5), F22 audit, retention, security levels (42), F23 dashboards, analytics (42), F24 translation, glossary (18), F26 UI shell, sync engine (52.5), F29 code reviews (61.5).
Remaining: ~261 session-days (Dec 9 2026 snapshot). Migration hours 20 to 23.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 11 2026 owner decisions that touch lane F and the UI lane (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- A2: UI boot chunk limit raised to about 32 KB; 180 KB first-load budget stays; lazy-load new shell pieces; review again under 3 KB headroom. A6: `publish-dev` skips when the aws-region input is missing; the AWS trust policy stays an owner item. A3 and A4: `x-permissions-mode`, `[none]`, `[authenticated]`.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- OWNER (ui #21, #22, #24, #25): sizes. Boot chunk limit **26.4 KB** (raised from 26.3 in #21; measured 26.22 kB, about zero headroom); rac chunk limit 68.5 KB (measured 68.37 kB); Menus chunk limit 6.6 KB; sanitize 2.4 KB; observability 5.8 KB; engine 6 KB. Confirm or ask for lazy splitting.
- OWNER (ui #24, F26-U42): DOMPurify chunk 12.6 kB gz against the row's 8 kB (the row text asks for at most 8 kB; DOMPurify 3.5.1 alone is 12.4 kB; limit 13 kB; lazy, loaded only where `Element.setHTML` is missing, i.e. Safari). Approve the waiver; the F26-U42 row text is NOT edited because that would change the generated tables.
- OWNER (ui, CI): the `publish-dev` job fails on `draqen-ui` main (input `aws-region` missing): the AWS trust policy for the job is an owner action.
- OWNER (ui #21, #23): the mock identity gate: `mock:<email>` is honoured only in dev builds; confirm that a production build must never ship the mock identity provider chunk.
- OWNER (ui #25): telemetry privacy enum follow-ups (UNVERIFIED review note, details not in the PR body). Telemetry is opt-in by the host `telemetry` attribute; nothing is sent without it.
- OWNER (api #159, F29): `x-source` canonical or not; more `x-audit` classes (writes `log`, code access and purge `security`); `IdempotencyKey` required or optional; `x-cost` 5 for provider writes.

- OWNER: should event request-id idempotency for translation be durable instead of process-local (F24-10)?
- OWNER: rem versus anchored font base for the text scale (ui #6 OPEN 1).
