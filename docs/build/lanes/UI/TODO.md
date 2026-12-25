# TODO, Lane UI: draqen-ui

Owner: Manish (UI lane). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: draqen-ui (F26 UI shell, UIKIT component groups, mock-to-real tracker `MOCK-TO-REAL-TRACKER.md`).
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Open
- **UIKIT-rows** (next): Board, CommentThread, ReplyComposer, IssueProperties. Working label, not a counted unit (QM-1). Claim first.
- **F26-U22** prefs UI: needs F26-U21 (merged) and a prefs adapter (U26/U27 backend, or a mock adapter).
- **F26-U23** responsive: needs U21 and U22.
- **Blocked:** F26-U13 on F17-U31; F26-U16 on F07-U18.
- **Follow-ups (parked):** LayerManager and two-modal limit; Tooltip shared bubble; icon SVG generator; DataTable cell navigation and inline edit; tree virtualisation; real prefs adapter (sidebar customise and kv recents are memory-only); Mod+Z toast binding (no app.undo action); SLA ticker; Picker virtualised list and grouping; DatePicker presets and range; kv store for history.
- **OWNER (optional):** cognitive complexity limit (see DECISIONS.md): keep 20/30 or return to cyclomatic 12 (about 12 refactors).
