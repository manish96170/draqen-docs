# Decisions, Lane UI: draqen-ui

Owner: Manish (UI lane). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: draqen-ui (F26 UI shell, UIKIT component groups, mock-to-real tracker `MOCK-TO-REAL-TRACKER.md`).
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## 2026-12-25 Complexity lint limit stays cognitive 20 (src) / 30 (tooling, e2e, config)
Michael's call, derived from B93 (QM-2 answered): keep the Biome cognitive complexity limits. It is one number in `biome.json`, so a tighter value is a one-line switch later. Alternative B (lower src to 12, about half a day of refactors across about 12 functions) is not built; it is listed as an option only.

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

- **Dec 25 2026: lane UI calls (Michael's call, derived from B93, not fresh owner answers).**
  1. Biome uses cognitive complexity 20 for src and 30 for tooling instead of cyclomatic 12 (ui#35). OWNER may prefer 12; that needs about 12 refactors.
  2. `UIKIT-<group>` are working labels and are not counted as units (QM-1).
  3. Reduced-mode banner key: `shell.banner.reduced_mode.label`.
  4. Prefs schema is v2, with an upgrade path from v1.
  5. Size budgets: engine chunk limit 7.5 kB; rac group limit 76.5 kB.
  6. Recents: 20 shown, 50 stored (reconciles 9.8.1 and 9.8.3).
