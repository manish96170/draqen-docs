# Mock UI to-do (code changes NOT made; listed per owner decision N14)

Docs-only pass (Nov 20). The mock (`draqen-mock-ui`) is evidence for look and keyboard feel only; the specs win. Changes the owner asked to align later, to do in a code session:

| # | Where (mock) | Change | Spec reference |
|---|---|---|---|
| 1 | `usePersistentState` (uses `localStorage`) | Replace with the engine/IndexedDB-backed prefs, or in-memory state for mock-only UI state; no `localStorage` | F26 RULE-1, `browser-database.md` |
| 2 | Board card move keys `Alt+Left` / `Alt+Right` | Use `[` and `]`; keep `Alt+Up/Down` only for reorder within a list | 08-keyboard-shortcuts, design-system Board keys |
| 3 | `Mod+K` in rich-text editors (link) | Command menu wins; link on `Mod+Shift+Space` then `L`; checklist toggle `Mod+Shift+Space` then `X`; `Mod+Enter` submits in comment composers | 08 (N6) |
| 4 | `src/keymap/shortcuts.js` | Add per-platform binding arrays; later generate from `shortcuts.json` | 08 (N6), F26-U07 |
| 5 | `instancePushEnabled: true` default | Default off (poll) | ADR-012 Nov 19 amendment |
| 6 | `--dq-warning-9`, `--dq-status-triage`, `--dq-status-started`, chart yellow | Adopt the proposed values of design-system 2.2 once CI contrast passes; `--dq-danger-9 #D13438` is already correct | design-system 2.2 (N19) |
| 7 | Touch target tokens | 44 px on coarse pointers everywhere (tablet rows use 40 px today) | design-system 2.8 (N7) |
| 8 | Font size pref | Three steps 0.875 / 1 / 1.125 | design-system 1.5 (N3) |
| 9 | Preferences theme editor | Remove the user custom-theme editor | N4 a |
| 10 | HTML5 DnD, Floating UI dialogs, light-DOM default | Not changed now (decision c: evidence only); the DnD library spike SL1 decides the engine | N11, design-system 4.4 |
| 11 | Leader chord `Mod+;` in `ActionChordMenu`, `ReplyComposer`, `support-workspace/page.jsx`, `tests/smoke/keyboard.mjs`, `hub/manifest.json` text | Change to `Mod+Shift+Space` matched by `event.code === 'Space'` (not `Semicolon`); update labels, hints and the smoke test | 08 Layout check, `docs/tools/keymap-layouts/layout-test.mjs` |
| 12 | `src/keymap/shortcuts.js`: `Mod+Shift+O`, `Mod+Shift+M`, `Mod+Shift+A`, `Mod+Shift+P`, `Mod+Shift+S`, `Mod+J`, `Alt+F`, `Mod+Alt+M` | Replace with `Shift+O`, `Shift+M`, `Shift+A`, `Shift+U`, `Shift+W`, `G J`, `Shift+F`, `Shift+Q`; remove them from `RESERVED` exceptions; Shift+letter match by `event.key` | 08 Browser conflicts |
| 13 | Issue detail and list (mock) | Optional: `ArchivedBadge`, read-only banner and "Include archived" toggle, a fake archived issue in the seed | F30 section 9 |
| 14 | Admin > Data (mock) | Optional: Archive settings page (flag, `after_days`, runs, manifests) | F30 section 9 |
| 15 | `src/ui-kit/Chart/styles.css` (`--dq-chart-1..6` map to accent, success, warning, danger, status-triage, accent-11) and any chart series colour | Adopt the 8-colour chart palette of design-system 2.4 (final Nov 20, supersedes the N19 values): `#6D86CD`, `#E1760F`, `#2AA775`, `#BA2B57`, `#266D8B`, `#8525F2`, `#D31B0C`, `#8A9099` (contrast on white / dark `#141517`: 3.53/5.17, 3.09/5.92, 3.05/5.99, 5.88/3.11, 5.76/3.17, 5.93/3.08, 5.34/3.42, 3.22/5.68, recomputed by script Nov 20; all are non-text marks needing 3:1 only, never use as text; min simulated colour-blind dE 12.2); the earlier N19 chart values `#C2890B`, `#0DA1BD`, `#F7660D` are superseded, do not use them; add marker and dash redundancy per series. Tokens `--dq-warning-9`, `--dq-status-triage`, `--dq-status-started` follow item 6 | design-system 2.4, 5.35 (N19) |
