# TODO, Lane F: data, analytics, UI shell, translation

Scope: F21 import, sync, export (44.5), F22 audit, retention, security levels (42), F23 dashboards, analytics (42), F24 translation, glossary (18), F26 UI shell, sync engine (52.5), F29 code reviews (61.5).
Remaining: ~261 session-days (Dec 9 2026 snapshot). Migration hours 20 to 23.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Open
- **Router review follow-ups (draqen-ui #8, still open):** the URL hash is dropped on a standalone start; a failed `popstate` leaves history out of sync; `base-path` is read once; `Link` with `download` is intercepted; `validateBranding` should be stricter. Closed since: route guards are wired (ui #14), a failed i18n load renders a fatal alert (ui #9), `el.route = null` is handled (ui #9).
- **UI unit slices not done (rows stay open):** F26-U07 shortcut help dialog, `build-shortcuts`, prefs UI; F26-U09 real SDK client, worker token RPC, slices `ui`, `prefs`, `nav`, `i18n`; F26-U21 collapsible and resizable rail, sidebar customisation and prefs, workspace and user menus, history buttons, settings shell page, customer layout; F26-U25 telemetry, perf, HUD, route fallback for chunk-load failures; F01-U20 real provider (F01-U21).
- **Mock identity provider** ships as a lazy chunk until F01-U21 replaces it; host-mode `currentProfile` uses it.
- **CI and tooling (draqen-ui):** Playwright `workers=1` in CI (command-menu reopen timing test flakes in parallel; fix the test, then restore parallelism); reusing port 5173 can hit a stale server; `.size-limit.json` was raised in ui #9, #10, #12 and #14 (OWNER to confirm boot 26.3 KB; target first load 156 KB per F26 9.15).
- **Docs PR #66** (base migrations design note) is open, awaiting owner decisions.
- Terminology pre-pass (`terminology.js`, `{term...}` with epoch, `termGender_*`) not built; catalogue cache and prefetch not built.
- rem versus host `html { font-size: 62.5% }` (needs a decision); no high-contrast dark theme; branding does not check the accent against each surface; chart and status colour tokens missing from `tokens.json`.
- `@scope` variant, `contain: content` on `:host` (breaks `position: fixed` overlays), and the fullscreen top-layer `popover` are undecided (ui #5 OPEN 1, 3, 4).
- Regenerate `THIRD-PARTY-NOTICES.md` in draqen-ui and the licence audit in this repo for `whatlanggo` and the React Aria tree.

