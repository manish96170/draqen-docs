# S5: First-load bundle <= 180 KB gzip (Wave 0, D-ds-4, 2 days)

Read `README.md` "Common rules" first. Sources: `15-performance-budget.md`, `design-system.md` section 7.5 (allocation, lazy chunk map) and D-ds-4, ADR-012 (sync shell 17 KB), `features/F26` (shell, `size-limit`).

## 1. Goal
Build a realistic skeleton of the `draqen-ui` module (React 19 + ReactDOM, Redux Toolkit + react-redux, router, app shell, i18n runtime, sync-client shell, ui-kit core stand-ins) and measure the true gzip (and brotli) first-load JS and CSS against the allocation table, then confirm the 180 KB hard cap (target <= 160 KB) holds with headroom.

## 2. Why it matters
D-ds-4 raised the cap from 150 to 180 KB on the assumption the allocation (170 KB) is achievable; React 19 is ~55 KB gz alone. If real numbers exceed the cap, the stack (RTK Query, router, i18n) must change **before** components are built. Blocks `F26:F26-U01` (`size-limit` config), `F26:F26-U02`, `F26:F26-U09`, and consumption of the 35 KB ui-kit budget by every kit component unit.

## 3. Hypotheses and thresholds
Measured with `size-limit` (gzip) on the production Vite lib build of the entry plus all statically imported chunks, excluding lazy chunks, as the browser would download for first load. Also report brotli (informational).
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Total first-load JS gz | <= 180 KB hard; target <= 160 KB |
| H2 | React 19 + ReactDOM own copy in shadow module | <= 55 KB gz |
| H3 | RTK core + react-redux + router | <= 24 KB gz (RTK Query excluded from first load: lazy) |
| H4 | Sync client shell stub (bootstrap, delta apply, mutation queue, hybrid transport, Dexie or raw IDB wrapper) | <= 17 KB gz (stub with real library imports; S7 refines) |
| H5 | App shell + route table + i18n runtime + en core catalog | <= 24 KB gz |
| H6 | ui-kit core stand-in (40 icons, 24 primitives named in 7.5, tokens CSS, positioner) | <= 35 KB gz JS+CSS; per-component targets in 7.5 (Button 1.5, IconButton 0.8, Popover 2.2 + 3.5, Menu 3.4, Picker 4.9, VirtualList 3.9, ...) |
| H7 | Tree-shaking sanity | no module > 2 KB gz appears in the visualiser that is not in the allocation table |
| H8 | Headroom | >= 10 KB gz left under cap after H2-H6 (documented waiver rule in 7.5) |
| H9 | Lazy discipline | `editor` (110-130 KB), `charts`, `graph`, `timeline`, `datepicker`, `board`, `table`, `filter`, `command` are separate chunks absent from the entry import graph |
| H10 | CSS | first-load CSS (tokens + core components) <= 12 KB gz and counted inside H6/H1 |

## 4. Environment
Node >= 20, pnpm, Vite (library mode, ES modules), `size-limit` + `@size-limit/preset-app` or `@size-limit/esbuild`, `rollup-plugin-visualizer` or `vite-bundle-visualizer`, `gzip`/`brotli` CLI for cross-check. No Docker, no AWS.

## 5. Procedure
1. `spikes-code/S5/` Vite project with `pnpm`. Pin exact versions: `react@19`, `react-dom@19`, `@reduxjs/toolkit` (latest 2.x), `react-redux`, router candidates (`react-router` data mode and `@tanstack/router` and a custom ~3 KB router stub), `dexie` (and a raw-IDB wrapper stub of ~2 KB), a tiny i18n runtime (ICU-lite, ~3 KB; or `@formatjs`-free custom). Record the exact lockfile in the report.
2. Entry `src/index.ts` registers a custom element `<draqen-app>` (shadow root, adopted stylesheet), mounts React in it, store with `configureStore`, entity adapters (`createEntityAdapter`) for 5 entity types, one RTK Query-free slice set, router with 10 lazy routes, shell layout (sidebar, header, list page using a stand-in `VirtualList`), command-menu lazy chunk, `en` catalog JSON of ~600 keys (generated).
3. ui-kit core stand-ins: implement the 24 primitives named in 7.5 with realistic code (not empty stubs): Button, IconButton, Chip, Avatar, Tooltip, Popover (+ positioner), Menu, Picker, Dialog, Toast, Tabs, Sidebar, Breadcrumbs, Property row, VirtualList, Empty/Skeleton/Banner/Progress, Field/Input/Checkbox/Switch, plus 40 inline-SVG icons (sprite or tree-shakable components; test both) and the tokens CSS. Target the per-component budgets in 7.5; where a stand-in is at risk of being non-representative, copy the structure from design-system section 5 specs.
4. Sync shell stub `src/sync/`: bootstrap manifest + chunk fetch with `ReadableStream` gunzip via `DecompressionStream`, delta apply, mutation queue with IDB persistence, poll loop + WebSocket push client, Dexie schema. Real imports, real code paths, no real network.
5. Configure `size-limit`: one entry per slice using `import` globs so each slice is measured individually (`react`, `rtk+router`, `sync`, `shell`, `ui-kit core`, `css`), plus `total`. Also `vite build --report` and a visualiser HTML saved to `results/`.
6. Measure baseline; then run the **ladder** (section 8) experiments only for slices over their budgets, recording each delta.
7. Check lazy chunks: assert with a script (`scripts/check-lazy.mjs`) that the entry's static import graph contains no chunk named in H9; measure each lazy chunk gz and compare to the lazy map in 7.5 (`editor` 110-130 KB, etc.).
8. Measure again after minification variants: `esbuild` vs `terser` (2 passes), `build.target=es2022`, `sideEffects:false`, `preact/compat` alias as an experiment only (record, do not adopt: React 19 own copy is a design decision).
9. Report with the slice table and the ladder results.

## 6. Measurements to record
| Slice | Budget gz KB | Measured gz KB | Brotli KB | Delta vs budget | Verdict |
|---|---|---|---|---|---|
| React 19 + ReactDOM | 55 | | | | |
| RTK + react-redux + router | 24 | | | | |
| Sync client shell | 17 | | | | |
| App shell + route table + i18n + en catalog | 24 | | | | |
| ui-kit core (JS) | 35 (JS+CSS) | | | | |
| ui-kit CSS | (in 35) | | | | |
| Slack | 15 | | | | |
| **Total** | **180 cap / 160 target** | | | | |
Per-component table (component, target, measured). Lazy chunk table (chunk, expected, measured). Router comparison table. Ladder experiment deltas.

## 7. Time box and deliverables
2 days (week 1 of the build, before `F26:F26-U01` merges). Deliverables: `reports/S5-report.md`, `spikes-code/S5/` (the `size-limit` config and `check-lazy.mjs` are promoted by `F26:F26-U01`), visualiser HTML in `results/`.

## 8. Decisions per outcome
Ladder to apply in order when total > 160 KB (target) or > 180 KB (hard); stop at the first rung that passes, report each rung's saved KB:
1. Remove RTK Query from first load (lazy), drop `immer` auto-freeze features not used; use `createEntityAdapter` only (already planned).
2. Replace the router with the custom ~3 KB router (F26-U04 is already table-driven) instead of `react-router`/TanStack.
3. Drop Dexie for the raw IDB wrapper (~2 KB vs ~16 KB).
4. Ship only core `en` catalog keys in first load; other keys lazy by route.
5. Inline-SVG sprite loaded lazily for non-core icons; reduce core icons from 40 to 24.
6. Move Picker/Menu/Command pieces not needed on first paint to lazy chunks.
7. Preact compat alias: **not adopted without product owner decision** (changes ADR-003 own-React-copy rule).
| Outcome | Decision |
|---|---|
| H1 <= 160 KB | Confirm allocation; D-ds-4 closed with actuals; copy slice actuals into design-system 7.5 and `.size-limit.json` (cap 180 KB, soft warning at 165 KB). |
| 160 < H1 <= 180 KB | Pass with warning: lower Slack to the measured headroom; mark which slices have no waiver room; add the CI budget per slice; document the ladder rungs already used. |
| H1 > 180 KB after rungs 1-6 | **NO-GO** for the current stack: escalate to the product owner with options (raise cap to a measured number, or Preact/compat, or split shell into two hops with route-level first-load measured after shell paint). Do not self-approve. |
| H2 > 55 KB | Re-check React 19 build (production, `react-dom/client` only); if inherent, take the overshoot from Slack and report. |
| H6 > 35 KB | Enforce per-component waiver list; unmet components move to the `kit-extra` lazy chunk; update design-system component table. |
| H9 fails | Fix dynamic import boundaries; blocking defect for `F26:F26-U01` lint rule (`no-eager-heavy-import`). |

## 9. Cost cap, cleanup, safety
- Cost $0. Disk < 1 GB.
- Cleanup: remove `node_modules` and `dist` if needed; keep `results/`.
- Safety: no changes in `draqen-ui`; no publishing packages; pin and record versions (lockfile hash) so numbers are reproducible; do not use CDN-hosted libs.

## 10. Report template (`reports/S5-report.md`)
```
# S5 Bundle size report
Date / session / Node / Vite / size-limit versions / lockfile hash:
## Verdict: PASS (<= 160) | PASS-WITH-WARNING (<= 180) | NO-GO (> 180)
## Hypotheses H1..H10          id | measured | threshold | PASS/FAIL
## Slice table (section 6), per-component table, lazy chunk table
## Ladder experiments (rung, delta KB, adopted?)
## Router / IDB library comparison
## Recommended `.size-limit.json` (paste)
## Deviations
## Doc changes required (design-system 7.5, 15-performance-budget, F26 U01, D-ds-4 closure)
## Cleanup confirmation
```
