# TODO, Lane F: data, analytics, UI shell, translation

Scope: F21 import, sync, export (44.5), F22 audit, retention, security levels (42), F23 dashboards, analytics (42), F24 translation, glossary (18), F26 UI shell, sync engine (52.5), F29 code reviews (61.5).
Remaining: ~261 session-days (Dec 9 2026 snapshot). Migration hours 20 to 23.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Open
- **Router review follow-ups (draqen-ui, open):** (1) route guards are not wired; (2) a failed i18n load renders a blank app; (3) the URL hash is dropped on a standalone start; (4) a failed `popstate` leaves history out of sync; (5) `base-path` is read once; (6) `el.route = null` is not handled; (7) `Link` with `download` is intercepted; (8) `validateBranding` should be stricter.
- Terminology pre-pass (`terminology.js`, `{term...}` with epoch, `termGender_*`) not built; catalogue cache and prefetch not built.
- rem versus host `html { font-size: 62.5% }` (needs a decision); no high-contrast dark theme; branding does not check the accent against each surface; chart and status colour tokens missing from `tokens.json`.
- `@scope` variant, `contain: content` on `:host` (breaks `position: fixed` overlays), and the fullscreen top-layer `popover` are undecided (ui #5 OPEN 1, 3, 4).
- Regenerate `THIRD-PARTY-NOTICES.md` in draqen-ui and the licence audit in this repo for `whatlanggo` and the React Aria tree.

