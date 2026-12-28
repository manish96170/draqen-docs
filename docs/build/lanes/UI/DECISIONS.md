# Decisions, Lane UI: draqen-ui

Owner: Manish (UI lane). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: draqen-ui (F26 UI shell, UIKIT component groups, mock-to-real tracker `MOCK-TO-REAL-TRACKER.md`).
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

- **Dec 28 2026: part 9 calls (Michael's call, derived from B93, not owner words).** Releases uses native date inputs because the kit DatePicker blows the 91 kB bucket. Tour settings keys (`tour.enabled`, `tour.disabled`, `tour.completed`) stay in memory only until prefs persistence exists; the tour dialog uses aria-label because axe aria-dialog-name crashed Firefox. The CRM accounts page is built against the contract and works only against the mock until lane A mounts the router; ARR is gated by the financial-read permission including in the mock. Unmounted operations stay disabled; no hand-written clients.

- **Dec 28 2026: part 8 calls (Michael's call, derived from B93, not owner words).** Toggle.jsx uses a native checkbox instead of the kit Switch to keep the shared size bucket at 90.5 of 91 kB. Unmounted workflow operations (listWorkflows, createWorkflow, versions, status deletion plans) stay disabled until mounted; no hand-written clients. Every new UI unit adds `data-tour-id` and a guide file (TI-R1..TI-R15).

- **Dec 28 2026: part 7 calls (Michael's call, derived from B93, not owner words).** CONTRIBUTING now allows generated `.ts` files only (the generated client); hand-written clients stay refused. Route naming: built `/team/:team/cycles` although F11 section 9 says `/teams/:key/cycles` (to confirm). New feature chunks get their own size-limit budget.

- **Dec 27 2026: contract artefact routed to lane A (Michael's call, derived from B93, QM-3 answered, not owner words).** Lane A (Britani) publishes the merged openapi.yaml as a release artefact with a version tag. No hand-written clients (option B refused). Done in ui#57: draqen-ui added gen:api, a pinned version file and a drift check, and generated the client; page rows whose operations are mounted now read "build now (generated client)".

- **Dec 27 2026: settings navigation shows only built pages (Michael's call, derived from B93, not owner words).** The product shows only built pages; the Notifications matrix is a hosted component owned by another feature that does not exist yet, so the Preferences Notifications tab shows 'Coming soon' and the settings navigation omits Notifications (including for customers) until a feature registers it; the rule is data-driven, so the entry appears automatically. Malformed or missing permissions fail closed.

- **Dec 26 2026: part 4b calls (Michael's call, derived from B93, not fresh owner answers).** Reduced customer Preferences fails closed on unknown member types. One /settings destination serves the sidebar, workspace menu, phone command and G S.
- **Dec 26 2026: part 4 calls (Michael's call, derived from B93, not fresh owner answers).** The Preferences size budget counts every preferences chunk and was raised only to measured plus small headroom (30 -> 37.3 kB; evidence: per-chunk table in the ui#53 body). The virtualizer was dropped in favour of natural-height grouped rows. Reserved keys Tab and Escape are rejected with a named reason; force-with-confirm is deferred because the spec needs a flag that is not in the F26 schema.

- **Dec 26 2026: part 3 calls (Michael's call, derived from B93, not fresh owner answers).** A lazy-HTTP chunk-load failure surfaces as a reload-required error (RULE-47 style); history import retries once. The token provider is invoked after the lazy chunk arrives. The Preferences chunk budget counts all section chunks (limit 26.5 -> 30 kB).

- **Dec 25 2026: part 2 calls (Michael's call, derived from B93, not fresh owner answers).** Staff composer visibility defaults to internal when there is no last-used value (F05 last_used). The first-External confirmation chip is replaced by an always-visible hint. Prefs lock-reason copy is a placeholder pending copy review. container-type is not allowed on .dq-root, so the dq-app container sits on .dq-app-mount. The bottom bar is a grid row, not position:fixed. The memory prefs adapter shows "Saved (this session only)".

- **Dec 25 2026: complexity lint limit stays (Michael's call, derived from B93, QM-2 answered).** Biome cognitive complexity 20 for src and 30 for tooling, e2e and config. It is one number in `biome.json`, so a tighter value is a one-line switch later. Alternative B (lower src to 12, about half a day of refactors across about 12 functions) is not built.

- **Dec 25 2026: lane UI calls (Michael's call, derived from B93, not fresh owner answers).**
  1. Biome uses cognitive complexity 20 for src and 30 for tooling instead of cyclomatic 12 (ui#35). OWNER may prefer 12; that needs about 12 refactors.
  2. `UIKIT-<group>` are working labels and are not counted as units (QM-1).
  3. Reduced-mode banner key: `shell.banner.reduced_mode.label`.
  4. Prefs schema is v2, with an upgrade path from v1.
  5. Size budgets: engine chunk limit 7.5 kB; rac group limit 76.5 kB.
  6. Recents: 20 shown, 50 stored (reconciles 9.8.1 and 9.8.3).

- **Dec 28 2026: tour and training plan calls (Michael's call, derived from B93, not owner words; open items marked OWNER).** Plans are in `docs/ui/ONBOARDING-TOUR.md` and `docs/ui/TRAINING-GUIDES.md`. Defaults: own small state machine plus `@floating-ui/dom` only (MIT, about 6.5 kB gzip measured), not `@onboardjs/*` (1.0.0-rc, pre-1.0) or `@floating-ui/react`; tour ON for first run with admin and user switches; tour state in prefs with kv fallback; PDFs by Playwright print, CI-built, hosted with the static app assets. Code is JavaScript with JSDoc (checkJs), not TypeScript. Labels TOUR-core, TOUR-pilot and TRAINING-* are uncounted working labels.
  - **Owner answers Dec 28 2026 (B98, B99):** 'yes to all' to the defaults, 'yes use indexedDB' for sandbox storage (IndexedDB, own database per Michael's reading, F26 RULE-1 unchanged), and the STRICT training data isolation rule, recorded as TI-R1..TI-R15 in `docs/ui/TRAINING-GUIDES.md` section 11. Library default accepted as Michael's reading of 'yes to all', not owner words. The two OWNER items below are therefore answered; the licence audit step remains.
  - **OWNER (answered, see above):** sandbox storage. The owner asked for localStorage with a 1 hour TTL, but F26 RULE-1 and design-system rule 5 forbid localStorage; recommended default is IndexedDB with the same TTL envelope. Using localStorage needs the owner to change the rule.
  - **OWNER:** adding a runtime dependency (`@floating-ui/dom`) needs the licence audit step (`gen:notices`, `DEPENDENCY-LICENCE-AUDIT.md` row).

