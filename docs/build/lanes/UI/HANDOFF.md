# Handoff, Lane UI: draqen-ui

Owner: Manish (UI lane). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: draqen-ui (F26 UI shell, UIKIT component groups, mock-to-real tracker `MOCK-TO-REAL-TRACKER.md`).
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
### Dec 25 2026: UI lane part 1 closed
Facts come from the merged PRs. Counts and rows are unchanged. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#35 Biome migration (lint and format).
- ui#36 README header.
- ui#37 F26-U11 sync engine host (worker, RPC, crash restart).
- ui#38 F26-U12 adapter registry and core adapters.
- ui#39 F26-U21 slice 1: resolveSidebar and sidebar customise.
- ui#40 UIKIT-primitives, ui#41 UIKIT-forms, ui#42 UIKIT-overlays, ui#43 UIKIT-lists, ui#44 UIKIT-feedback, ui#45 UIKIT-glyphs, ui#46 UIKIT-pickers (groups 1 to 7).
- ui#47 F26-U21 slice 2: history store, clock popover, CustomerLayout; bindRoot fix (writes lang/dir only on locale change).
- docs #270 to #315: claims, tracker updates, gap list (all merged). Claim F26-U21-rest set to merged in the handoff PR.

**Next 3 units** (see TODO.md): UIKIT-rows (Board, CommentThread, ReplyComposer, IssueProperties); F26-U22 prefs UI (needs U21 and a prefs adapter, real or mock); F26-U23 responsive (needs U21 and U22). Blocked: U13 on F17-U31, U16 on F07-U18.

**Parked follow-ups:** LayerManager and the two-modal limit; Tooltip shared bubble; icon SVG generator; DataTable cell navigation and inline edit; tree virtualisation; real prefs adapter (sidebar customise and kv recents are memory-only); Mod+Z toast binding (no app.undo action yet); SLA ticker; Picker virtualised list and grouping; DatePicker presets and range; kv store for history.

**Gotchas:**
- Machine load makes vitest time out: rerun the failing files alone.
- WebKit is not runnable locally; CI runs it.
- `npm run check:contrast` enforces pairs on real surfaces.
- Delete build, coverage, dist, test-results before `npm run lint`.
- After each UI PR run the tracker update (`docs/tools/ui-tracker/gen.py` with `overrides.json`), after fetching the three repos.
- Docs PRs: run `python3 docs/tools/kb/status.py`.

**Commands (draqen-ui):** `npm ci`, `npm run lint`, `npm test`, `npm run build`, `npm run size`, `npm run check:i18n`, `npm run check:contrast`, `npm run stories:build`.

**Loop per unit:** claim PR in docs, implementer in a new worktree off origin/main, independent review by a second model, fix, CI green, merge with `gh pr merge --squash --match-head-commit <sha>`, tracker update PR.
