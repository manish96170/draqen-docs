# S5 Bundle size report

Date: 2026-11-18 / session: Wave 0 subagent (S1+S5) / Node v26.8.2 / pnpm 11.5.2 / Vite 8.3.8 (rolldown, oxc minifier) / `size-limit` NOT used (own `scripts/size.mjs` computes gzip level 9 + brotli of the first-load graph; `size-limit` wiring is left to F26-U01) / lockfile sha256 prefix `20bbc57056d52759` (`spikes-work/S5/pnpm-lock.yaml`).
Code: `<DRAQEN_ROOT>/spikes-work/S5/` (the brief says `spikes-code/S5`; the session was told to use `spikes-work`). Raw data: `spikes-work/S5/results/` (`size-*.json`, `iso-slices.json`, `components.json`, `lazy-chunks.json`, `slices-min.json`, `check-lazy.txt`, visualiser `visualizer-custom-idb.html`, `stats-custom-idb.json`).

Versions: react / react-dom 19.3.1, @reduxjs/toolkit 2.14.0, react-redux 9.3.1, @floating-ui/dom 1.8.0, idb 8.0.4, dexie 4.4.7, react-router 8.5.1, @tanstack/react-router 1.170.46, TipTap 3.34, d3-scale 4.0.3 / d3-shape 3.2.1 / d3-array 3.2.5, diff 9.0.0.

## Verdict: PASS (<= 160) with caveats

Measured first-load JS for the planned core (React 19 + RTK 2 + Floating UI + custom router + sync engine skeleton with idb in a worker + shell + i18n with a 600-key en catalog + 24 kit primitives + 40 icons + tokens/kit CSS): **107.8 KB gzip / 92.6 KB brotli** (entry chunk 105.4 + sync worker 2.5; raw 375.6 KB). That is 52 KB under the 160 KB target and 72 KB under the 180 KB cap.

Read this number with three caveats:
1. The skeleton is leaner than the product will be (the kit stand-ins are about 14 KB gz against a 35 KB allocation; the shell is stubs plus one list page; pages are 10 tiny lazy routes). Treat 107.8 KB as the floor for the chosen stack, not a forecast. The decision-relevant facts are the library costs, which do not shrink: React 65.7 KB, RTK 10.2 KB.
2. **React 19 alone is over its 55 KB slice** (65.7 KB gz isolated, about 61 KB when attributed inside the app). It is absorbed by the unused allocation of other slices, but it eats most of the 15 KB "Slack" row if every other slice is used to its limit: 65.7 + 24 + 17 + 24 + 35 = 165.7 KB, leaving 14.3 KB under the 180 cap and none of the 15 KB Slack row.
3. Library choice matters more than any tuning: router and IndexedDB wrapper choices swing the total by 12 to 54 KB (matrix below). The pinned choices must be **custom router + raw `idb`**; `@tanstack/react-router` or Dexie each break the allocation on their own.

## Hypotheses H1..H10
| id | measured | threshold | PASS/FAIL |
|---|---|---|---|
| H1 total first-load JS gz | 107.8 KB (brotli 92.6) | <= 180 hard, <= 160 target | PASS (target) |
| H2 React 19 + ReactDOM | 65.7 KB isolated (`react` + `react-dom/client`, createRoot mount), about 61 KB attributed in-app; brotli 56.6 | <= 55 | **FAIL** (+6 to +11 KB; inherent to React 19.3.1, production build, `react-dom/client` only). Per decision table: take the overshoot from Slack |
| H3 RTK + react-redux + router | RTK+react-redux 10.2 (delta over React) + custom router 0.7 = 10.9 KB (react-router 8.5: 10.2 + 12.7 = 22.9; TanStack: 10.2 + 25.4 = 35.6) | <= 24 | PASS with custom router or react-router; **FAIL with TanStack Router** |
| H4 sync client shell stub | worker 2.5 KB gz (engine + idb wrapper, real `idb` imports, DecompressionStream bootstrap, mutation queue, poll loop, WebSocket client) + main-thread client about 0.2 KB = about 2.7 KB; with Dexie instead of idb: +29 KB (about 31.7 KB total) | <= 17 | PASS (stub; S7 refines). Dexie alone is 35 KB gz isolated and would break the allocation |
| H5 shell + route table + i18n + en catalog | shell/routes 1.5 + i18n runtime 0.2 + store 0.5 + catalog (600 keys, minified JSON) 8.3 = about 10.5 KB | <= 24 | PASS |
| H6 ui-kit core stand-in (JS + CSS) | JS 4.3 + icons 1.2 + Floating UI (dom+core) 4.8 = 10.3; CSS (tokens + kit + shell, lightningcss) 3.5 gz; total about 13.8 | <= 35 | PASS (but stand-ins are small; see caveat 1) |
| H7 tree-shaking sanity | Found one real problem: with icons built by a factory call (`const X = mk(...)`) every single-component import pulled all 40 icons (Button measured 2.12 KB vs 0.50 KB after the fix). Fix: `/*#__PURE__*/` on the factory calls + `"sideEffects": ["**/*.css"]`. No module > 2 KB gz outside the allocation table remains except Floating UI (4.8 vs the 3.5 allocated "positioner") | none > 2 KB unallocated | PASS after fix (must be a kit lint rule) |
| H8 headroom after H2-H6 | 72 KB under the cap with stand-ins; at full allocation of the other slices 14.3 KB (see caveat 2) | >= 10 KB | PASS (thin at full allocation) |
| H9 lazy discipline | `scripts/check-lazy.mjs`: static import graph of the entry is one chunk; 10 route pages, `Command` (command menu) are separate chunks; none appears in the graph. `editor`, `charts`, `diff` measured as isolated library chunks (table below) but are not wired into the skeleton (no feature code yet) | separate chunks absent from entry graph | PASS for what exists; editor/charts sizes FAIL their allocation (below) |
| H10 first-load CSS | 3.5 KB gz (14.3 KB min) | <= 12 and inside H6/H1 | PASS (stand-in CSS; real kit CSS will be larger) |

## Slice table
Method: slice sizes are isolated app builds (delta over a bare React root where a slice depends on React) so they are additive; the total is the real measured first-load graph. The difference between the sum of slices and the total (about 4 KB) is bundler runtime, preload helper and cross-compression.

| Slice | Budget gz KB | Measured gz KB | Brotli KB | Delta vs budget | Verdict |
|---|---|---|---|---|---|
| React 19 + ReactDOM | 55 | 65.7 | 56.6 | +10.7 | FAIL |
| RTK + react-redux (+ immer, reselect) | 24 (with router) | 10.2 | 9.2 | | |
| router (custom, 0.7 / react-router 12.7 / TanStack 25.4) | (in the 24) | 0.7 | 0.6 | | PASS (custom) |
| RTK + react-redux + router total | 24 | 10.9 | 9.8 | -13.1 | PASS |
| Sync client shell (worker incl. idb + main client) | 17 | 2.7 | 2.4 | -14.3 | PASS (stub) |
| App shell + route table + i18n runtime + en catalog + store | 24 | 10.5 | | -13.5 | PASS |
| ui-kit core JS (24 primitives, 40 icons, positioner incl. Floating UI) | 35 (JS+CSS) | 10.3 | | | |
| ui-kit CSS | (in 35) | 3.5 | 3.1 | | |
| ui-kit total | 35 | 13.8 | | -21.2 | PASS |
| Slack | 15 | not used (4.2 unattributed bundler overhead) | | | |
| **Total (measured)** | **180 cap / 160 target** | **107.8** | **92.6** | **-72.2 vs cap** | **PASS** |

### Per-component table (JS only, deps external, gzip; targets from 7.5)
CSS is shared (3.5 KB for all); per-component CSS split is not measured.

| Component | Target KB | Measured KB | Verdict |
|---|---|---|---|
| Button | 1.5 | 0.50 | PASS |
| IconButton | 0.8 | 0.50 | PASS |
| Chip/Badge | 1.2 | 0.94 | PASS |
| Avatar | 1.6 | 0.80 | PASS |
| Tooltip | 1.4 | 1.18 | PASS |
| Popover | 2.2 | 1.49 | PASS |
| Menu | 3.4 | 2.14 | PASS |
| Picker | 4.9 | 2.21 | PASS |
| Dialog | 2.6 | 1.63 | PASS |
| Toast | 2.2 | 1.29 | PASS |
| Tabs | 1.8 | 0.80 | PASS |
| Sidebar | 5.0 | 1.36 | PASS |
| Breadcrumbs | 1.0 | 0.63 | PASS |
| Property row | 2.0 | 0.59 | PASS |
| VirtualList | 3.9 | 1.06 | PASS |
| Empty/Skeleton/Banner/Progress | 3.5 | 1.36 | PASS |
| Form controls | 4.5 | 1.11 | PASS |
| Positioner (shared; Floating UI dom+core external, own code only) | 3.5 | 0.76 (+4.8 for Floating UI itself) | PASS if the 3.5 means "own code"; FAIL (5.6) if it includes Floating UI |

These stand-ins implement keyboard contracts (menu, picker combobox, tabs roving, virtual list grid navigation, dialog focus trap, layer stack) but not every state of design-system section 5; expect real components to land 1.5x to 2.5x higher. Command menu is lazy in the skeleton (0.4 KB stub), so its 4.2 KB target is untested.

### Lazy chunk table (isolated library cost, gzip, React external)
| Chunk | Expected (7.5) | Measured gz | Brotli | Verdict |
|---|---|---|---|---|
| `editor` (TipTap core, ProseMirror, StarterKit, Mention, Placeholder) | 110-130 | 149.6 | 123.8 | **FAIL (+20 to +40 KB)**; StarterKit pulls every default extension; a hand-picked ADR-007 v1 extension set should reduce it, not yet measured |
| `editor-extras` (table, task list/item), delta over `editor` | 25 | 15.8 (165.4 combined - 149.6) | | PASS |
| `charts` (d3-scale + d3-shape + d3-array) | 12 | 21.0 | 18.3 | **FAIL** (+9 KB; d3-scale drags d3-time-format/interpolate; D-ds-11 own SVG primitives + only `scaleLinear`/`line` hand-copied should fit) |
| `diff` (jsdiff) | 6 | 3.4 | 3.1 | PASS |
| `graph`, `timeline`, `datepicker`, `board`, `table`, `filter` | 11 / 9 / 6 / 7.5+3 / 6 / 8 | not built (no library; own code) | | NOT MEASURED |
Route page chunks in the skeleton are about 0.3 KB each (stubs).

## Router / IDB library comparison (full-app first-load gzip KB, same skeleton)
| Router \ IDB wrapper | raw `idb` | Dexie |
|---|---|---|
| custom (about 1.7 KB min) | **107.8** | 136.8 |
| react-router 8.5 (hash router) | 119.6 | 148.6 |
| @tanstack/react-router 1.170 | 132.3 | 161.3 |
Dexie adds 29.0 KB to the first load because the engine worker is first-load; moving the whole engine worker to lazy (after first paint) would remove it from the budget but delays cached-data paint.

## Ladder experiments (rung, delta KB, adopted?)
| Rung | Delta gz | Adopted? |
|---|---|---|
| 1 RTK Query out of first load | not needed: RTK Query never imported (`createEntityAdapter` only). RTK core + immer + reselect + react-redux = 10.2 | already planned |
| 2 custom router instead of react-router / TanStack | -11.8 / -24.5 | **Yes (recommended)** |
| 3 raw idb instead of Dexie | -29.0 | **Yes (recommended)** |
| 4 core en catalog only (600 keys here is 8.3 KB) | only 8.3 at stake; keep 600 keys, no change needed | not needed |
| 5 sprite / 24 icons instead of 40 | about -0.5 | not needed |
| 6 Picker/Menu/Command lazy | not needed | not needed |
| 7 Preact compat alias (experiment only, NOT adopted: ADR-003 own-React-copy rule) | -56.3 (51.5 vs 107.8; preact 11.2.0 compat) | No. Recorded as the escape hatch if the cap is ever threatened; changes ADR-003 and needs a product owner decision |
| Minifier: oxc (default) 107.8; esbuild 111.1 (+3.3); terser one pass 108.8 (+1.0); terser two passes 108.7 (+0.9) | none better than default | keep oxc |
| `build.target` es2022 107.8; es2020 107.9; esnext 107.8 | none | keep es2022 |
| `sideEffects:false` + `/*#__PURE__*/` icons | no first-load change in the app (everything used), but -1.6 KB on single-component imports and needed for per-component limits | **Yes** |
| Using `@floating-ui/react` (as the mock UI does) instead of `@floating-ui/dom` | +about 5 KB (mock: floating-ui.react 13.1 KB gz vs dom 7.8) | No (D-ds-1 stays dom) |

## Existing mock UI numbers (`<DRAQEN_ROOT>/draqen-mock-ui`, read-only)
`npm run size` rebuilds `dist/`, so it was NOT run in place. Instead: (a) `node scripts/bundle-size.mjs` against the existing `dist/` (built today 16:02) and (b) `vite build --outDir <tmp> --sourcemap` into the temp folder with the same script run there. Mock UI source and `dist/` were not modified.
- Existing dist: entry `index-*.js` 457.1 KB raw / 124.8 KB gz; **first load 22 chunks: 653.7 KB raw / 200.4 KB gz, "OVER BUDGET"** (budget 180, target 160).
- Fresh build in tmp: first load 654.6 KB raw / 201.1 KB gz (same). Largest first-load chunks (gz): entry 124.8, `seeds` 17.8, `floating-ui.react` 13.1, `selectors` 11.7, `floating-ui.dom` 7.8, `mock-api` 7.5, `jsx-runtime` 3.1, `access` 3.4; plus a 6.1 KB CSS file. Another 148.6 KB gz chunk `Core-*.js` is emitted (lazy; presumably the TipTap editor).
- What in the mock first load is not product first load: `seeds` + `mock-api` + `personas` + `people` + `labels` + `prng` (about 27 KB gz of mock data and fake API). Without it the mock would be about 173 KB; it also uses `@floating-ui/react` (+5 KB over dom) and carries all page code that the real app lazy-loads. So the mock is over the cap, but the product stack measured here is not.

## What must be lazy to stay under 180 KB
Already lazy by design and confirmed necessary by measurement: TipTap editor (about 150 KB gz alone; would blow the cap by itself), charts (21 KB with d3 as used, 12 KB if hand-written), diff viewer (3.4 KB, optional to lazy-load), every admin and route page, command menu, `editor-extras`. Also lazy: mock-data (not shipped), `locale-<lang>` catalogs (only `en` core in first load), non-core icons (sprite). Eager: React, RTK, custom router, sync worker (small with idb), kit core, `en` catalog.

## Recommended `.size-limit.json` (paste)
```json
[
  { "name": "first-load js (entry + static graph + sync worker)", "path": ["dist/assets/index-*.js", "dist/assets/engine.worker-*.js"], "limit": "180 KB", "gzip": true, "ignore": [] },
  { "name": "first-load soft warning", "path": ["dist/assets/index-*.js", "dist/assets/engine.worker-*.js"], "limit": "165 KB", "gzip": true, "running": false },
  { "name": "react + react-dom/client", "path": "src/size-entries/react.js", "limit": "68 KB", "gzip": true },
  { "name": "rtk + react-redux + router", "path": "src/size-entries/store-router.js", "limit": "24 KB", "gzip": true },
  { "name": "sync shell (worker, incl. idb)", "path": "dist/assets/engine.worker-*.js", "limit": "17 KB", "gzip": true },
  { "name": "app shell + i18n + en catalog", "path": "src/size-entries/shell.js", "limit": "24 KB", "gzip": true },
  { "name": "ui-kit core JS", "path": "src/size-entries/kit-core.js", "limit": "28 KB", "gzip": true },
  { "name": "ui-kit CSS", "path": "dist/assets/*.css", "limit": "12 KB", "gzip": true },
  { "name": "editor (lazy)", "path": "dist/assets/editor-*.js", "limit": "130 KB", "gzip": true },
  { "name": "charts (lazy)", "path": "dist/assets/charts-*.js", "limit": "14 KB", "gzip": true },
  { "name": "Button", "path": "src/ui-kit/index.js", "import": "{ Button }", "limit": "1.5 KB", "gzip": true },
  { "name": "Menu", "path": "src/ui-kit/index.js", "import": "{ Menu }", "limit": "3.4 KB", "gzip": true }
]
```
(`src/size-entries/*` and `@size-limit/preset-app`/`esbuild` wiring are for F26-U01; one `import` entry per kit component as in section "Per-component table". Note the React row is set to 68 KB, which is the measured 65.7 plus 2 KB, instead of 55: the design-system allocation must change.)

## Deviations
- Code lives in `spikes-work/S5` (instruction), not `spikes-code/S5`. Single project, JS/JSX (design-system says no TypeScript), no `size-limit` run (own script reproduces its gzip numbers); the `size-limit` config above is untested.
- H4 sync shell is a stub with real library imports and real code paths (worker, DecompressionStream bootstrap, delta apply, mutation queue with idb persistence, poll loop with visibility backoff, WebSocket push client with backoff); no real network, and nothing was executed in a browser. This spike measured bytes only. Runtime behaviour is S7.
- Page chunks, charts, graph, timeline, datepicker, board, table, filter were not built as features; only library cost for editor, extras, charts, diff was measured.
- Slice sizes are isolated builds (additive), not byte attribution inside one chunk; source-map attribution inside the entry gave React about 61 KB (the "no source" JSON catalog and CSS strings were separated by their standalone gzip sizes). Both numbers are in `results/`.
- i18n catalog is generated filler text (600 keys), so its compression ratio is optimistic; real translations of ICU messages will compress a bit worse (assume 10 to 12 KB).
- `npm run size` for the mock UI was replaced by the equivalent read-only commands (see above) to avoid rewriting its `dist/`.

## Doc changes required (not applied)
1. `design-system.md` 7.5: change the React row from 55 to **66 KB** (measured 65.7 isolated, brotli 56.6); lower "Slack for growth" from 15 to 8 KB (or keep 15 and state total allocated 181, which exceeds the cap, so reduce another row: suggested rows: RTK+react-redux+router 24 -> 14 (measured 10.9), sync shell 17 -> 10, shell 24 -> 18, ui-kit core 35 unchanged because real components are not built yet). State "router: custom table-driven router; react-router +12 KB and TanStack +25 KB do not fit"; "IndexedDB: raw `idb` wrapper; Dexie +29 KB does not fit".
2. `design-system.md` 7.5 lazy chunk map: `editor` 110-130 -> **measure again with only ADR-007 v1 extensions; StarterKit as a whole is 150 KB gz**; `charts` 12 -> 21 if d3-scale is used as is (D-ds-11 own scale/shape code is required to hit 12); `editor-extras` 25 -> 16.
3. `design-system.md` D-ds-4: close with actuals (107.8 KB gz first-load for the skeleton; React over its slice by 10.7 KB, absorbed). Add a rule: "kit icon factories must be `/*#__PURE__*/` and `package.json` must declare `sideEffects`; lint rule `no-eager-heavy-import` plus `check-lazy.mjs` in CI".
4. `15-performance-budget.md`: first-load row can add "measured 107.8 KB gz (skeleton, S5)"; no target change.
5. `features/F26` U01: copy `.size-limit.json` above; add `scripts/size.mjs` and `scripts/check-lazy.mjs` from `spikes-work/S5/scripts/`; add a CI rule that `react` stays a single `react@19` copy inside the shell module; U04 (router) = custom router confirmed (0.7 KB); U09 store uses `createEntityAdapter` only (RTK 10.2 KB).
6. `ADR-012`: sync shell 17 KB allocation can be 10 KB if raw idb in a worker is used; Dexie is excluded from the first load.
7. `D-ds-1`: confirm `@floating-ui/dom` (4.8 KB gz) not `@floating-ui/react` (mock uses it, +5 KB).

## Cleanup confirmation
No containers. `draqen-mock-ui` was only read (no file written inside it; the only extra output is a temporary build at `/private/var/folders/.../opencode/s5-mock`, outside the repo). `node_modules` and `dist/` under `spikes-work/S5` are kept for reproducibility (about 600 MB); delete with `rm -rf spikes-work/S5/node_modules spikes-work/S5/dist spikes-work/S5/results/dist-*` if disk is needed.
