# TODO, Lane UI: draqen-ui

Owner: Manish (UI lane). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: draqen-ui (F26 UI shell, UIKIT component groups, mock-to-real tracker `MOCK-TO-REAL-TRACKER.md`).
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Open
- **F26-U22** (in-review, slice 3 remains): Shortcuts rebinding UI (F26-U07 findConflicts, `shortcut_overrides.bindings`, RULE-37 conflict rejection), then the reduced customer version and the settings-shell side nav (Personal, Issues, Projects, Features, Integrations, Administration, Your teams; wraps the five Preferences pages). Slices 1 and 2 are ui#49 and ui#52.
- **Mock components:** 102 not started per `MOCK-TO-REAL-TRACKER.md`. Run gen.py and pick the next group. Candidates: Chart/StatTile-adjacent widgets, DiffView group (F29), Timeline, SettingsNav/SettingRow, PermissionMatrix, DocTree, SyncStatus. Page rows wait on the API.
- **Wire prefs into features** when they exist: composer submit key pref, translate hook (reduce-motion is already live).
- **Done in part 3:** ui#51 BOOT-split (boot 28.95 kB, headroom 3.05 kB), ui#52 F26-U22 slice 2 (Preferences chunks 29.24 kB, limit 30 kB), docs #358 to #362.
- **Done in part 2:** ui#48 UIKIT-rows, ui#49 F26-U22 slice 1, ui#50 F26-U23.
- **Blocked:** F26-U13 on F17-U31; F26-U16 on F07-U18; F26-U27 backend (/v1/me/prefs) not on api main (prefs use a mock adapter and a Demo mode banner).
- **Follow-ups (parked):** screen-reader hints control (no schema key); strong focus ring (kit-wide two-tone halo seam); favorites management and workspace-hidden resets; translation target list from workspace capabilities; Dialog aria-label across shadow roots; tablet Playwright project; filter BottomSheet; card lists; full-screen peek; tablet rail icons; Board virtualisation; composer rich text and mentions; LayerManager; Tooltip shared bubble; icon SVG generator; DataTable cell navigation; tree virtualisation; Mod+Z toast binding; SLA ticker; Picker virtualised list; DatePicker presets; kv-backed history.
