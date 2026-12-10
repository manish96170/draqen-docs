# Decisions, Lane F: data, analytics, UI shell, translation

Scope: F21 import, sync, export (44.5), F22 audit, retention, security levels (42), F23 dashboards, analytics (42), F24 translation, glossary (18), F26 UI shell, sync engine (52.5), F29 code reviews (61.5).
Remaining: ~261 session-days (Dec 9 2026 snapshot). Migration hours 20 to 23.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 11 2026 sync 8: DECIDED A2, A3, A4, A6 (given Dec 10 2026, batch 57; landed)
- **DECIDED A2:** the UI boot chunk limit is about 32 KB (ui #27, from 26.4 KB); the 180 KB hard first-load budget stays; every new shell piece is lazy; review again when headroom is under 3 KB. This closes the boot-chunk part of the sync 7 size item; the rac, Menus, sanitize, observability and engine limits are not covered by A2.
- **DECIDED A6:** `publish-dev` skips cleanly when the aws-region input is missing (ui #27, gated by a step output because environment-scoped vars are not visible to a job-level `if`). The AWS trust policy stays an owner item.
- **DECIDED A3, A4:** `reviews.yaml` is swept in api #177 (2 operations, mode `all`; `submitReview` picks an atom by a body value so the stricter `all` is recorded).
- Still OWNER: DOMPurify waiver (12.6 kB against the row's 8 kB), mock identity gate, telemetry privacy enum, F24 external inputs.

### Dec 11 2026 owner decisions that touch lane F and the UI lane (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- A2: UI boot chunk limit raised to about 32 KB; 180 KB first-load budget stays; lazy-load new shell pieces; review again under 3 KB headroom. A6: `publish-dev` skips when the aws-region input is missing; the AWS trust policy stays an owner item. A3 and A4: `x-permissions-mode`, `[none]`, `[authenticated]`.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- OWNER (ui #21, #22, #24, #25; the boot chunk limit is DECIDED A2, about 32 KB, ui #27): sizes. Boot chunk limit **26.4 KB** (raised from 26.3 in #21; measured 26.22 kB, about zero headroom); rac chunk limit 68.5 KB (measured 68.37 kB); Menus chunk limit 6.6 KB; sanitize 2.4 KB; observability 5.8 KB; engine 6 KB. Confirm or ask for lazy splitting.
- OWNER (ui #24, F26-U42): DOMPurify chunk 12.6 kB gz against the row's 8 kB (the row text asks for at most 8 kB; DOMPurify 3.5.1 alone is 12.4 kB; limit 13 kB; lazy, loaded only where `Element.setHTML` is missing, i.e. Safari). Approve the waiver; the F26-U42 row text is NOT edited because that would change the generated tables.
- DECIDED A6 (Dec 10 2026, ui #27: the job skips without the region; the AWS trust policy stays an owner action) (ui, CI): the `publish-dev` job failed on `draqen-ui` main (input `aws-region` missing).
- OWNER (ui #21, #23): the mock identity gate: `mock:<email>` is honoured only in dev builds; confirm that a production build must never ship the mock identity provider chunk.
- OWNER (ui #25): telemetry privacy enum follow-ups (UNVERIFIED review note, details not in the PR body). Telemetry is opt-in by the host `telemetry` attribute; nothing is sent without it.
- OWNER (api #159, F29): `x-source` canonical or not; more `x-audit` classes (writes `log`, code access and purge `security`); `IdempotencyKey` required or optional; `x-cost` 5 for provider writes.

- OWNER: should event request-id idempotency for translation be durable instead of process-local (F24-10)?
- OWNER: rem versus anchored font base for the text scale (ui #6 OPEN 1).
