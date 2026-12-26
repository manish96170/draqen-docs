# TODO, Lane UI: draqen-ui

Owner: Manish (UI lane). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: draqen-ui (F26 UI shell, UIKIT component groups, mock-to-real tracker `MOCK-TO-REAL-TRACKER.md`).
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Open
- **F26-U22** (in-review, slices 1 to 3 merged: ui#49, ui#52, ui#53): remainder is the reduced customer version (sections limited by memberType: appearance, language, notifications, translation, accessibility) and the settings-shell side nav (Personal, Issues, Projects, Features, Integrations, Administration, Your teams; wraps the five Preferences pages; entries filtered by permission and plan; planned pages shown as placeholders).
- **Mock components:** run gen.py and pick the next group. Candidates: Chart/StatTile widgets, Timeline, SettingsNav/SettingRow (pairs with the side nav), PermissionMatrix, DocTree, SyncStatus, DiffView group (F29). Page rows wait on the API.
- **Wire prefs into features** once they exist: composer submit key (submitKey prop), translate hook (reduce motion is already live). Also check draqen-api main for newly mounted APIs to unblock page rows (identity, issues, workflow, filters, KB, customers; read-only).
- **Done in part 4:** ui#53 F26-U22 slice 3 (Preferences chunks 36.99 kB, limit 37.3 kB; boot 29.05 kB of 32), docs #366, #367.
- **Done in part 3:** ui#51 BOOT-split (boot 28.95 kB, headroom 3.05 kB), ui#52 F26-U22 slice 2 (Preferences chunks 29.24 kB, limit 30 kB), docs #358 to #362.
- **Done in part 2:** ui#48 UIKIT-rows, ui#49 F26-U22 slice 1, ui#50 F26-U23.
- **Blocked:** F26-U13 on F17-U31; F26-U16 on F07-U18; F26-U27 backend (/v1/me/prefs) not on api main (prefs use a mock adapter and a Demo mode banner).
- **Follow-ups (parked):** screen-reader hints control (no schema key); strong focus ring (kit-wide two-tone halo seam); multi-alternative swap (schema stores one string per action); force-bind reserved keys (needs a flag not in the F26 schema); favorites management and workspace-hidden resets; translation target list from workspace capabilities; Dialog aria-label across shadow roots; tablet Playwright project; filter BottomSheet; card lists; full-screen peek; tablet rail icons; Board virtualisation; composer rich text and mentions; LayerManager; Tooltip shared bubble; icon SVG generator; DataTable cell navigation; tree virtualisation; Mod+Z toast binding; SLA ticker; Picker virtualised list; DatePicker presets; kv-backed history.
