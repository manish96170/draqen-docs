# TODO, Lane UI: draqen-ui

Owner: Manish (UI lane). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: draqen-ui (F26 UI shell, UIKIT component groups, mock-to-real tracker `MOCK-TO-REAL-TRACKER.md`).
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Open
- **BOOT-split** (next, working label, claim first): re-split the boot budget. Headroom is 0.41 kB of 32 kB; spec A2 says review below 3 kB. Candidates: http.js, router.js, chord.js, history-store.js, layout-store.js and resolve.js, branding.js.
- **F26-U22** (in-review, slices remain): slice 2 is the 7 other Preferences sections, shortcut rebinding UI using F26-U07 findConflicts, reduced customer version, settings-shell side nav. Slice 1 is ui#49.
- **Mock components:** 102 not started per `MOCK-TO-REAL-TRACKER.md`. Run gen.py and pick the next group. Page rows wait on the API.
- **Done in part 2:** ui#48 UIKIT-rows, ui#49 F26-U22 slice 1, ui#50 F26-U23.
- **Blocked:** F26-U13 on F17-U31; F26-U16 on F07-U18; F26-U27 backend not on api main (prefs use a mock adapter and a Demo mode banner).
- **Follow-ups (parked):** Dialog aria-label vs aria-labelledby across shadow roots; tablet Playwright project; filter BottomSheet; card lists; full-screen peek; tablet rail icons; Board virtualised columns and touch drag; rich text and mentions in composers; date/time format and first_weekday stored-only; LayerManager; Tooltip shared bubble; icon SVG generator; DataTable cell navigation; tree virtualisation; Mod+Z toast binding; SLA ticker; Picker virtualised list; DatePicker presets; kv-backed history.
