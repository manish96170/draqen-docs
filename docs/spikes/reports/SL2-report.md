# SL2 report: chart building blocks and graph layout in the Shadow DOM

Run Nov 20 2026 by a subagent, local only (no AWS, no cost, no secrets, no commits). Code and raw data: `spikes-work/SL2/` (`results/` holds every number below; `results/screens/` holds screenshots per engine and candidate, colour and grayscale).

**Machine and tools:** Apple M1 Pro, 16 GB, macOS 27.2.1, Node 26.8.2, Playwright 1.65.1 with Chromium 159.0.8154.6, Firefox 159.0, WebKit 27.2 (all headless, 900 px viewport, DPR 1), Vite 8.3.8, axe-core 4.14.1. Charts live in an OPEN shadow root with a constructed stylesheet and the `--dq-chart-1..8` palette from design-system 2.4.

## 1. Verdict

| Item | Verdict |
|---|---|
| **Charts: winner** | **`hybrid`: `d3-shape` + `d3-array` (ISC) + about 40 lines of own `scaleLinear`/`scaleBand`/ticks + own renderer glue.** Chunk **12.2 KB gz / 11.0 KB br** for all eight chart types, canvas path, LTTB, tooltip, keyboard, "Show as table". **GO (all H1 to H7 pass).** |
| d3 modules exactly as designed (`d3-scale` + `d3-shape` + `d3-array`) | **NO-GO as written: 20.87 KB gz**, 0.87 KB over the 20 KB gate (H5). Same render code otherwise passes. `d3-scale` costs +8.7 KB (it pulls `d3-interpolate`, `d3-format`, `d3-time`). |
| uPlot 1.6.32 | NO-GO (H1, H5, H6, H7 fail) |
| Chart.js 4.6.1 (tree-shaken) | NO-GO (H1, H5 fail; hover cost deferred into rAF, near the limit in Firefox) |
| ECharts 6.1.0, Observable Plot 0.6.19, Lightweight Charts 5.3.0 | NO-GO on size alone (205 / 89 / 53 KB gz); other gates NOT MEASURED (= fail) |
| Own spec (D-ds-11 sketch, `own`) | **GO and proven fallback**: 7.2 KB gz, every gate passes. It is the smallest option. |
| **Graph layout (500 nodes): no library adopted.** | dagre NO-GO (H4: Firefox p95 536 ms at 750 edges, 1.0 to 1.2 s at 1,500 edges), elkjs NO-GO (EPL-2.0 OR GPL, not permissive; 436 KB gz), d3-force / cytoscape / d3-sankey not layered-DAG layouts (see 5). **Keep the own layered layout (D-ds-12): 1.4 ms p95, 0.6 KB gz.** |

**Overall: GO-WITH-FALLBACK for charts (adopt `d3-shape` + `d3-array`, keep own scales; own prims remain the fallback); NO-GO for graph layout libraries (keep own layered layout).** The spike also shows the library saving is small (section 6): the cost of the chart kit is the glue, not the path generators.

## 2. Candidates (research)

Facts marked **VERIFIED** were fetched this session (npm registry via `npm view`, GitHub REST API, the uPlot README page); `results/npm-meta.txt`, `npm-release-dates.txt`, `github-meta.txt` hold the raw output. Open-issue counts are GitHub `open_issues_count` (issues plus open PRs).

| Candidate | Version | Licence | Latest release | Repo last push | Open issues+PRs | Source | Status |
|---|---|---|---|---|---|---|---|
| d3-shape | 3.2.1 | ISC | 2026-11-03 | 2026-11-03 | 22 | github.com/d3/d3-shape | VERIFIED |
| d3-array | 3.2.5 | ISC | 2026-11-03 | n/a | n/a | npmjs.com/package/d3-array | VERIFIED (npm) |
| d3-scale | 4.0.3 | ISC | 2026-11-03 | 2026-11-09 | 37 | github.com/d3/d3-scale | VERIFIED |
| uPlot | 1.6.32 | MIT | **2025-03-14** (npm and GitHub release agree) | 2026-11-17 | 134 | github.com/leeoniya/uPlot | VERIFIED |
| Chart.js | 4.6.1 | MIT | 2026-10-22 | 2026-11-17 | 640 | github.com/chartjs/Chart.js | VERIFIED |
| Apache ECharts | 6.1.0 | Apache-2.0 | 2026-05-19 | 2026-10-13 | 1,474 | github.com/apache/echarts | VERIFIED |
| Observable Plot | 0.6.19 | ISC | 2026-11-05 | 2026-11-05 | 355 | github.com/observablehq/plot | VERIFIED |
| Lightweight Charts | 5.3.0 | Apache-2.0 (NOTICE and attribution required, UNVERIFIED detail) | 2026-11-10 | 2026-11-18 | 115 | github.com/tradingview/lightweight-charts | VERIFIED |
| @dagrejs/dagre | 3.1.3 | MIT | 2026-10-24 | 2026-10-24 | 174 | github.com/dagrejs/dagre | VERIFIED |
| elkjs | 0.12.1 | **EPL-2.0 OR GPL-3.0-or-later** | 2026-10-28 | 2026-11-09 | 98 | github.com/kieler/elkjs | VERIFIED |
| cytoscape | 3.35.0 | MIT | 2026-11-10 | 2026-11-10 | 31 | github.com/cytoscape/cytoscape.js | VERIFIED |
| sigma (graph renderer, needs graphology) | 4.0.6 | MIT | 2026-11-10 | 2026-11-10 | 2 | github.com/jacomyal/sigma.js | VERIFIED; renderer, not a layout engine: not tested |
| d3-force | 3.0.1 | ISC | 2026-11-03 | 2026-11-03 | 24 | github.com/d3/d3-force | VERIFIED |
| d3-sankey | 0.12.3 | BSD-3-Clause | **2019-09-02** | 2023-11-13 | 37 | github.com/d3/d3-sankey | VERIFIED |

Notes: the 2026-11-03 date on several d3 packages is the npm publish time of the current version (a re-release); I did not check what changed (UNVERIFIED). The uPlot README (fetched) says "small (~50 KB min)", "No transitions or animations", and states that stacking and bars exist on master; **1.6.32 has no `stack` option and no point-shape option** (checked in `uPlot.d.ts`). Regl 2.1.1 (npm, last release 2024-11-12) was listed but not tested.

## 3. Harness

`spikes-work/SL2/` (own `package.json`, `npm install`). Pieces:
- `src/render/chart.js` (148 lines): one renderer for line, area, spark, burndown (step), CFD (stacked area), stacked bar, donut, heatmap. Parameterised by a primitives module (`@prims` alias): `prims-d3.js` (d3-scale + d3-shape + d3-array), `prims-hybrid.js` (d3-shape + d3-array + own scales), `prims-own.js` (no library, 37 lines). SVG up to 5,000 marks, Canvas above (`canvasThreshold` 5,000, spec 5.35), LTTB (`common/lttb.js`) when more than 2,000 points to `2 x plot width` points, per series, with tooltip values read from the full-resolution data.
- `src/render/a11y.js` (32 lines): focusable plot, ArrowLeft/Right (RTL swapped), ArrowUp/Down series, Home/End, Enter `drill` event, Esc, live region, "Show as table" toggle with a real `<table>` (at most 400 rows).
- `src/cand/uplot.js`, `src/cand/chartjs.js`: the same scenarios built with those libraries (stacking and LTTB done by us where the library lacks them; the same a11y module attached). Donut and heatmap raise `UNSUPPORTED` (no native chart type).
- `src/size/*-lib.js`: library-only entries for size (ECharts tree-shaken: line, bar, pie, heatmap, grid, tooltip, legend, visualMap, aria, dataset, markLine, canvas renderer; Plot: named imports; Lightweight Charts: line, area, histogram).
- `tests/run.mjs` (H1 to H3, H6, axe, listeners, React), `tests/extra.mjs` (deferred-work hover, memory), `tests/graph.mjs`, `scripts/size-all.mjs`, `scripts/palette.mjs`, `scripts/ssr.mjs`, `scripts/summarize.mjs`.

## 4. Gate results (charts)

Legend: PASS, FAIL, NOT MEASURED. "n" is the sample count, times in ms.

### 4.1 Summary matrix

| Gate | hybrid (d3-shape + d3-array + own scales) | d3 as designed (+ d3-scale) | own | uPlot | Chart.js | ECharts / Plot / Lightweight |
|---|---|---|---|---|---|---|
| H1 eight charts, 3 engines | PASS | PASS | PASS | **FAIL** (donut, heatmap: no native type) | **FAIL** (heatmap: no core type) | NOT MEASURED |
| H2 a11y, keyboard, table, axe, no per-move React render | PASS | PASS (axe) | PASS (axe) | PASS with our glue | PASS with our glue | NOT MEASURED |
| H3 hover p95 < 16 ms, canvas + LTTB > 5,000 | PASS | PASS | PASS | PASS | PASS (Firefox p95 14.3, close) | NOT MEASURED |
| H4 graph layout (see section 5) | own: PASS | n/a | n/a | n/a | n/a | n/a |
| H5 chunk <= 20 KB gz | **PASS 12.19** | **FAIL 20.87** | PASS 7.17 | **FAIL 24.55** | **FAIL 66.92** | **FAIL** 205.4 / 89.5 / 52.8 (library only) |
| H6 colour + marker + dash redundancy | PASS | PASS | PASS | **FAIL** (dash only, no marker shapes) | PASS (native `pointStyle`, `borderDash`) | NOT MEASURED |
| H7 licence, last release < 12 months, no `document` at import | PASS | PASS | PASS | **FAIL** (last release 2025-03-14, 20 months) | PASS | licence PASS, rest NOT MEASURED |
| **Decision** | **GO** | NO-GO (size, partial pass, no waiver asked) | GO (fallback) | NO-GO | NO-GO | NO-GO |

### 4.2 H1 render in an open shadow root, three engines
All eight scenarios mounted and checked (non-zero box, at least one path/rect with data, or non-empty canvas pixels) in Chromium, Firefox and WebKit with zero console or page errors for `hybrid`, `d3` and `own`: line (3 series), area, stacked bar (4 series, 12 weeks), donut (5 slices), sparkline (16 px), heatmap (7 x 24 with values printed in cells), burndown (remaining, ideal, scope step lines), cumulative flow (5 stacked states, 90 days). Screenshots: `results/screens/{engine}-{cand}.png`. uPlot: line, area, bar, sparkline, burndown, CFD pass; **donut and heatmap FAIL in all engines** (no native type, needs another library or custom draw hooks). Chart.js: all but **heatmap FAIL** (needs the separate `chartjs-chart-matrix` plugin, not tested). Raw: `results/{engine}-{cand}.json` key `h1`.

### 4.3 H2 accessibility and interaction
- Keyboard (Chromium, Firefox, WebKit, all candidates): focus fills the live region ("Jan 1, 12:00 AM: Open 50.5, In progress 59.1, ..."), ArrowRight x2 changes it, ArrowDown moves the series, Enter fires the `drill` event (`{i:2,s:1}`), Esc blurs, `tabIndex` 0. RTL (`dir=rtl` host) swaps the arrow meaning. "Show as table": button `aria-pressed=true`, 370 rows for `hybrid`/`d3`/`own` (385 Chart.js, 400 uPlot), built in 2.2 to 4 ms.
- axe-core 4.14.1 run on the shadow host: **0 violations after one fix** (light, dark theme, and the spec-literal variant with `role="img"` on the wrapper around the focusable plot). The first run found `scrollable-region-focusable` (serious) on the table container; fixed with `tabindex=0 role=region aria-label` (doc change 3). axe cannot inspect canvas pixels, so contrast of canvas marks is covered only by the palette analysis (section 4.7).
- **No per-move React render:** `hybrid-react` build wraps the chart in a React 19 component that mounts imperatively in `useEffect`. 500 hover moves in all three engines: **0 React renders** (`results/*-hybrid.json` key `react`). The crosshair is one `div` moved with `transform`, tooltip text nodes are pre-created and updated by `textContent`.
- F26 rules: listeners added to `window`/`document`/`document.body` during mount, hover and keyboard use: **0** for `hybrid`, `d3`, `own`, Chart.js; **6 on `window` for uPlot** (resize, scroll and similar). `grep` of `src/render` and `src/cand` finds no `document.body` use. The tooltip is a child of the chart root inside the shadow root (a layer-root popover as in 5.35 was not built: deviation 4).
- Memory (Chromium, 100 mount/hover/destroy cycles of 8 series x 5,000 points, forced GC before each sample): `hybrid` heap +0.3 KB per cycle, 0 node and 0 listener growth; `d3` and `own` the same; Chart.js +1.7 KB per cycle, 0 listeners; uPlot +3.6 KB per cycle and a one-time +18 listeners and +95 nodes retained after the first 25 cycles (flat afterwards). Firefox and WebKit: NOT MEASURED (no CDP heap API).

### 4.4 H3 hover and pan (N = 500 hover moves per cell after 50 warm-up, 120 pan frames; times in ms)
Hover is measured two ways. (a) `handler + style/layout`: time from dispatching `pointermove` and `mousemove` to a forced style and layout read (JS plus style plus layout; paint is NOT included; Firefox and WebKit timer resolution is 1 ms, Chromium 0.1 ms). (b) `event to rAF callback`: the same plus work deferred to `requestAnimationFrame` (this catches Chart.js, which defers its tooltip redraw). Gate: p95 < 16 ms.

(a) Chromium, `hybrid` (n=500), p50 / p95 / p99:

| Config | mode, marks | hover p50 / p95 / p99 | mount | pan setDomain p95 | pan frame interval p50 / p95 |
|---|---|---|---|---|---|
| 5k x 1 | SVG, 1,480 (LTTB) | 0.1 / 0.2 / 0.2 | 8.4 | 0.8 | 16.7 / 17.5 |
| 5k x 1 no LTTB | SVG, 5,000 | 0.1 / 0.2 / 0.2 | 12.3 | 0.7 | 17.4 |
| 5k x 8 | Canvas, 11,840 | 0.1 / 0.2 / 0.2 | 10.8 | 0.9 | 17.6 |
| 5k x 8 no LTTB | Canvas, 40,000 | 0.1 / 0.2 / 0.2 | 19.3 | 0.8 | 17.4 |
| 20k x 1 | SVG, 1,480 | 0.0 / 0.1 / 0.2 | 11.5 | 0.6 | 17.4 |
| 100k x 1 | SVG, 1,480 | 0.0 / 0.1 / 0.2 | 10.8 | 0.7 | 17.5 |
| 100k x 8 | Canvas, 11,840 | 0.1 / 0.2 / 0.2 | 33.0 | 1.9 | 17.5 |
| 100k x 1 no LTTB | Canvas, 100,000 | 0.0 / 0.1 / 0.2 | 34.3 | 1.4 | 17.5 |

LTTB of 100,000 points to 1,500 (main thread, n=35): p50 0.3, p95 0.3 ms in Chromium (Firefox p95 1, WebKit p95 1; timer limited). The 16.7 ms frame interval is the 60 Hz refresh: the pan loop kept every frame on time in every candidate.

(b) event to rAF callback, p50 / p95 / p99 (n=200, 30 warm-up excluded), 100k x 8 (hardest case; 5k x 1 and 5k x 8 in `results/extra-hover-memory.json`):

| Candidate | Chromium | Firefox | WebKit |
|---|---|---|---|
| hybrid | 0.7 / 1.4 / 1.6 | 0.6 / 3.3 / 5.2 | 0 / 1 / 1 |
| d3 | 0.8 / 1.3 / 1.4 | 0.6 / 7.9 / 16.9 | 1 / 2 / 3 |
| own | 0.4 / 0.6 / 1.0 | 0.6 / 6.5 / 10.5 | 1 / 1 / 3 |
| uPlot | 1.2 / 1.9 / 3.5 | 0.2 / 1.5 / 4.5 | 0 / 2 / 2 |
| Chart.js | 1.3 / 1.9 / 2.0 | **8.0 / 14.3 / 15.7** | 1 / 4 / 7 |

All p95 values are below 16 ms. Chart.js in Firefox is the only one close (p95 14.3 at 100k x 8, p99 24 at 5k x 8); the Firefox `d3` p99 of 16.9 is a single-spike tail (p95 7.9) on a noisy headless run. Gate H3 PASS for all five; the margin differs. Caveat: synthetic events, headless, one machine; real-pointer latency including paint is NOT MEASURED.

### 4.5 H5 size (gzip level 9; `results/size.json`, S5-style: lazy chunk only, nothing in the harness entry)
| Build | Chunk gz | Brotli | Raw | Content |
|---|---|---|---|---|
| **hybrid** | **12.19 KB** | 11.00 | 39.2 | renderer + a11y + LTTB + d3-shape + d3-array + own scales (library part alone: 6.28 KB) |
| d3 (as designed) | 20.87 KB | 18.58 | 61.8 | same + d3-scale (library part alone: 14.91 KB) |
| d3 with `scaleTime` + `d3-time-format` | library part alone 19.25 KB | 16.93 | 60.5 | what "as-is" meant in S5 (21 KB) |
| own | 7.17 KB | 6.45 | 18.4 | renderer + a11y + LTTB + 37-line prims (prims alone 1.23 KB) |
| uPlot | 24.55 KB | 21.97 | 57.0 | library alone 22.12 KB incl. its CSS (1.4 KB) |
| Chart.js tree-shaken | 66.92 KB | 58.19 | 193.2 | library alone 64.42 KB |
| Lightweight Charts | 52.75 KB (lib only) | 45.84 | 165.1 | |
| Observable Plot | 89.48 KB (lib only) | 76.10 | 269.6 | imports all of d3 |
| ECharts 6.1.0 | 205.39 KB (lib only) | 172.74 | 616.4 | |
All are lazy (dynamic `import()`); the harness entry (2.7 to 3.3 KB gz) holds none of it. Static import graph: the `hybrid` chunk is not referenced from the entry HTML.

### 4.6 H6 redundancy (8 series)
`hybrid`, `d3`, `own`: 8 distinct marker shapes (circle, square, triangle, diamond, inverted triangle, cross, plus, pentagon; open shapes for cross and plus) and 8 distinct dash patterns, 8 distinct marker+dash pairs, with the palette colour on top. Verified in the model (`results/*.json` key `h6`) and visually in grayscale screenshots (`results/screens/*-gray.png`). Chart.js: 8 distinct `pointStyle` and `borderDash` values, PASS natively. uPlot: 8 dash patterns but **1 marker shape** (circle only; the library has no shape option), so FAIL natively (it would need a custom `draw` hook, which is our own code anyway).
**Limitation of what was built:** redundancy for stacked bar is a diagonal hatch on every second series only (4 series), and stacked area (CFD) has colour plus a series order only. Hatch patterns for fills (SVG `<pattern>`, canvas `createPattern`) are not implemented; the spec text "every series gets a distinct marker shape and dash pattern" does not define what fills get. See doc change 4.

### 4.7 Palette analysis (design-system 2.4; `results/palette-analysis.json`)
- Contrast of the 8 chart colours against the light surface `#FFFFFF`: 4.70, **1.91** (#F2B01E), 3.16, 3.91, **2.93** (#0DA5C2), 5.18, **2.97** (#F76B15), 3.22. **Three colours fail the 3:1 mark contrast that 5.35 requires.** Against the dark surface `#141517` all eight pass (lowest 3.53).
- Simulated colour-vision deficiency (Machado 2009, severity 1.0, Lab delta E76): smallest pair distance 24 (normal), **6.3 (deuteranopia)**, **5.9 (protanopia)**, 8.6 (tritanopia); the closest pair in three of four cases is #5E6AD2 vs #8E4EC6. The palette is not colour-blind safe on colour alone; marker and dash redundancy (H6) is mandatory, as the spec says, and the "colour-blind safe" wording in 2.4 should say so.

### 4.8 H7 licence, maintenance, SSR-free
Licences: ISC (d3), MIT (uPlot, Chart.js, dagre, cytoscape, sigma), Apache-2.0 (ECharts, Lightweight Charts), BSD-3 (d3-sankey), **EPL-2.0 OR GPL-3.0-or-later (elkjs): not on the permitted list**. Releases: all current except **uPlot (2025-03-14, over 12 months)** and **d3-sankey (2019-09-02)**. The repositories are active (uPlot pushed 2026-11-17), so uPlot could be waived by the owner, but the brief rule is a hard fail. No `document` use at import: `hybrid`, `d3`, `own`, uPlot, Chart.js, ECharts, Plot, Lightweight Charts all import in Node with no DOM (`scripts/ssr.mjs`, Vite `ssrLoadModule`; dependencies are loaded by Node directly).

## 5. H4 graph layout of 500 nodes in a worker

Generated DAG, 500 nodes, 750 edges (primary) and 1,500 edges (stress), seeded; each engine in a module Web Worker; N = 30 runs after 3 warm-up; "in worker" is the layout time, "round trip" adds `postMessage`. Gate: < 500 ms. `results/graph-layout.json`. Adjacent-layer crossings is the number of crossing edge pairs among edges that span exactly one layer (lower is better; only comparable between layered engines).

500 nodes / 750 edges, in-worker ms p50 / p95 / p99:

| Engine | Chromium | Firefox | WebKit | Worker chunk gz | Crossings | Licence | H4 |
|---|---|---|---|---|---|---|---|
| **own layered** (longest-path layers, 4 barycenter sweeps) | 1.2 / 1.4 / 1.4 | 1 / 2 / 2 | 1 / 2 / 3 | **0.6 KB** | 422 | n/a | **PASS** |
| @dagrejs/dagre 3.1.3 | 362 / 382 / 393 | 419 / **536** / 604 | 363 / 439 / 454 | 15.6 KB | 355 | MIT | **FAIL** (Firefox p95 536) |
| elkjs 0.12.1 (bundled) | 305 / 350 / 364 | 586 / **767** / 837 | 278 / 308 / 328 | 435.8 KB | 274 | EPL-2.0 OR GPL | **FAIL** (licence, size, Firefox) |
| d3-force (300 ticks) | 369 / 383 / 384 | 485 / **566** / 663 | 364 / 436 / 446 | 5.0 KB | n/a (not layered) | ISC | FAIL (Firefox); not a layered layout |
| cytoscape breadthfirst | 16 / 19 / 28 | 22 / 30 / 36 | 11 / 14 / 15 | 136.0 KB | 1,469 | MIT | speed PASS; layout quality and 136 KB unusable |
| d3-sankey | 3.7 / 4.3 / 4.7 | 6 / 7 / 7 | 4 / 4 / 5 | 1.9 KB | not comparable | BSD-3, release 2019 | not a dependency-graph layout (flow diagram); H7 fail |

500 nodes / 1,500 edges (p95 in worker): own 1.4 / 2 / 1; dagre **1,061** / **1,181** / **1,006** (all FAIL); elkjs **1,387** / **2,364** / **1,223** (FAIL); d3-force 310 / 415 / 295; cytoscape 30 / 42 / 24; sankey 13 / 22 / 11 (Chromium / Firefox / WebKit). Main-thread long tasks during layout: none recorded (all engines run in the worker). sigma is a WebGL renderer and needs graphology plus a separate layout: NOT MEASURED, not a candidate for the layout role.

Trade-off: the own layered layout is 250 times faster and 25 times smaller than dagre but produces about 19 % more crossings than dagre (422 vs 355) and 54 % more than elk (274) on this graph; it does not handle cycles (nodes on a cycle keep layer 0; the workflow-transition diagram has cycles) and does not route edges around nodes (long edges are not split with dummy nodes). Cycle removal (DFS reversal of back edges) is about 15 lines, not built here: NOT MEASURED. Rendering (SVG vs Canvas, 5.24) was not part of this spike.

## 6. Work-unit size impact

N11 estimated that adopting libraries saves about 1 to 2 of 4 to 6 unit-days across the reorder kit, chart, graph and diff units. For charts and graph this spike supports a much smaller number:
- Charts: the 148-line renderer, 32-line a11y module, 12-line axis helper and 13-line LTTB were needed for **every** candidate (uPlot and Chart.js also needed our stacking, LTTB, keyboard, table and donut/heatmap/shape work, or fail). The library only replaces the path generators (`line`, `area`, `arc`, `pie`, `stack`): `prims-own.js` is 37 lines and 1.2 KB gz and passed every gate; d3-shape replaces it at +5 KB gz. Realistic saving: about 0.25 unit-day (and a correctness benefit for arcs and future curves), not 1 to 2 days. **Do not reduce F23-U21 or the chart kit units beyond an S-to-S rounding; no `work-units.json` size change is booked.** The "savings" are not booked until the owner confirms (README rule for N11).
- Graph: no library is adopted; the own layered layout (D-ds-12) stays as specified; add cycle handling to the unit. No saving.
- Size: the `charts` chunk in 7.5 can be stated as 12.2 KB gz measured (was 12 KB estimated with hand-copied d3 and 21 KB with d3 as-is).

## 7. Deviations from the brief (cheaper options chosen)
1. Hover latency is synthetic (dispatched `pointermove` and `mousemove`) with a forced style and layout read, not real pointer plus paint; a rAF-inclusive variant was added for deferred work. Headless, one Apple M1 Pro. Firefox and WebKit timers are 1 ms resolution, so their p50 of 0 means below 1 ms.
2. "No per-move React render" was tested with an imperative-mount wrapper on the `hybrid` build only (counter test), not with the real shell.
3. The a11y, tooltip and keyboard layer is shared our code for uPlot and Chart.js (they have no equivalent for "Show as table" or roving data points), so H2 for those two measures our glue on their canvas, not a library feature.
4. Tooltip lives inside the chart root in the shadow root, not in the shell layer root (5.35 says Popover in layer root); positioning is `transform` only, no Floating UI.
5. No ResizeObserver or responsive redraw, no legend toggle, no brush, no reference lines other than burndown series, no `toSVG()` export, no animation (the spec's 140 ms first-draw cross-fade is not built). Fixed width 800 x 320 (spark 120 x 16, donut 220).
6. The LTTB target is `2 x plot width` points per series (1,480 here); 5.35 says "> 2,000 points downsampled" and F23 says "<= 400 points": the table fallback is capped at 400 rows, the plot uses the higher-resolution target.
7. Real-browser screen reader testing (NVDA, VoiceOver) NOT MEASURED. Contrast of canvas marks is not checked by axe (done numerically in 4.7).
8. Memory only in Chromium (CDP); Firefox and WebKit NOT MEASURED.
9. Cytoscape, sigma and d3-sankey layouts were run only as speed and size references; edge-crossing counts are comparable only between layered engines. The graph test data is random DAG data, not real dependency graphs.
10. The web search tool failed (HTTP 402), so the "newer options" in section 8 rely on registry and GitHub API data plus one fetched README; trend claims are UNVERIFIED.
11. Planned `d3 with scaleTime` was measured as a library-only size (19.25 KB), not as a full render run.

## 8. Newer options that could make dashboards faster or richer

Based on what this spike measured. All benchmark claims about other libraries are UNVERIFIED unless stated.
- **Server-side or worker LTTB/M4 downsampling** (what we do): 100k points to 1,500 in 0.3 ms (VERIFIED, Chromium). WebGL and WebGPU renderers matter only when more than about 100k points are in view; our data is downsampled to at most `2 x width` points, so a WebGL chart would add size and shadow-DOM context-limit risk (the uPlot README says it is the smallest and fastest option that does not use "context-limited WebGL shaders or WASM", VERIFIED, and points to webgl-plot, TimeChart, implot for streaming beyond that, UNVERIFIED).
- **uPlot**: the fastest cursor and pan path of the five (pan `setScale` 0.1 ms p95, mount 3 to 17 ms) and the best fit for live time series with 100k+ points; its size (24.6 KB gz with CSS) and missing donut, heatmap and marker shapes rule it out for the whole dashboard set, but it would be a candidate for a lazy "big time series" widget only (add 22 KB lazy) if a use case beyond 100k in-view points appears. Its last release is 2025-03-14: ask the owner for a waiver before use.
- **Apache ECharts 6.1.0** (205 KB gz tree-shaken here): richest (heatmap, sankey, brush, built-in `aria` text) but 17 times the chunk budget; only for a server-rendered PNG/PDF path (the report renderer, off by default) where bundle size does not matter.
- **Perspective 3.8.0 (Apache-2.0, 2026-07-28)** and **deck.gl 9.4.1 (MIT, 2026-11-12)**: WASM/WebGL, large (UNVERIFIED sizes), suited to pivoting or millions of rows; not suitable for the 180 KB budget or the Shadow DOM tooltips; not tested.
- **Lightweight Charts 5.3.0** (52.8 KB gz): finance-style time series only (no donut or heatmap); not useful.
- **OffscreenCanvas in a worker** for the canvas path and **`content-visibility: auto`** on off-screen widgets (already planned in F23) could remove canvas draw from the main thread; NOT TESTED here; the canvas draw of 11,840 marks costs 1.9 ms p95 on the main thread, so the gain is small.
- **Richer without a library:** sparkline-in-table cells, burn-up with a scope line, histograms with percentile markers and an SLA gauge are all small additions to the same renderer (the SLA gauge and histogram were not built here).

## 9. Doc changes required (the integrator applies them; nothing was edited)

1. **design-system 5.35 and D-ds-11, N11 note:** replace "SVG primitives on `d3-scale`, `d3-shape`, `d3-array`" with **"`d3-shape` and `d3-array` (ISC) with own `scaleLinear`/`scaleBand`/tick helpers (about 40 lines); `d3-scale` is not used (+8.7 KB gz, 20.87 KB total fails the 20 KB gate)"**. Keep own prims as the documented fallback. Chart libraries uPlot, Chart.js, ECharts, Plot, Lightweight Charts: NO-GO with the reasons in section 4.1.
2. **design-system 7.5 lazy chunk map, `charts` row:** measured **12.2 KB gz (11.0 KB br)** for line, area, stacked bar, donut, sparkline, heatmap, burndown, CFD with canvas path, LTTB, tooltip, keyboard and table; limit 20 KB. Add that the chunk imports no `document` at load.
3. **design-system 5.35 a11y and 4.7 harness list:** the focusable plot should be the `role="img"` element itself with `aria-label`, `aria-describedby` (table) and live-region text; the "Show as table" container needs `tabindex="0" role="region" aria-label` when it scrolls (axe `scrollable-region-focusable`); the spec-literal wrapper `role="img"` around a focusable child passes axe but makes the child presentational for screen readers (not tested with a screen reader); chart tests must use `pointermove` listeners on the plot element only, no `window` listeners (uPlot adds 6).
4. **design-system 5.35 and F23-U21 (redundancy for fills):** add a rule for stacked bar and stacked area (CFD, histogram): patterns (hatch, dots, cross-hatch) per series, or direct end labels, because marker and dash cannot encode fills. The spike built hatch for alternate bar series only.
5. **design-system 2.4 chart palette:** #F2B01E (1.91:1), #0DA5C2 (2.93:1) and #F76B15 (2.97:1) fail the 3:1 mark contrast against `#FFFFFF`; define light-theme variants (or add an outline stroke) and re-verify; replace "colour-blind safe" by "distinguishable only with marker/dash/pattern redundancy" (minimum Lab delta E 6 under deuteranopia and protanopia, indigo #5E6AD2 vs violet #8E4EC6).
6. **design-system 5.24 and D-ds-12:** keep the own layered layout; measured **0.6 KB gz** (spec says about 3 KB) and 1.4 ms p95 for 500 nodes and 750 edges; **add cycle handling** (needed for workflow transition graphs), long-edge dummy nodes or an edge router, and a documented crossing-quality gap (about 19 % worse than dagre on the test DAG). Change the "`elkjs` lazy fallback" to **not permitted without a licence decision** (EPL-2.0 OR GPL-3.0, 436 KB gz, 308 to 767 ms p95 for 500 nodes). Add dagre as rejected (15.6 KB gz worker, 382 to 536 ms p95 at 750 edges, over 1 s at 1,500 edges).
7. **design-system 5.24 sizes:** `graph` chunk "8 KB gz (+ layout worker 3 KB)" and the 7.5 row "11 KB": the layout worker is 0.6 KB; the renderer was not built, so the chunk size stays UNMEASURED.
8. **F23-U21 and D-F23-2:** record the decision (own SVG/canvas kit on d3-shape and d3-array, not uPlot/ECharts); the chart kit chunk is 12.2 KB gz against the stated 60 KB; unit size unchanged (section 6).
9. **spikes `README.md` go/no-go table:** SL2 row: **GO-WITH-FALLBACK (own prims) for charts, NO-GO for graph libraries (own layered layout)**; reports path `reports/SL2-report.md`; add the real-pointer p95 and screen-reader confirmation as open items.
10. **F26 lazy chunk map / size-limit config:** add `charts` 20 KB gz limit and an ESLint rule forbidding `window`/`document` listeners in chart code (already F26 rule) so a later library swap (uPlot) is caught.
11. **DECISIONS-ANSWERED N11 note (do not edit the owner's decision; add a follow-up line):** "SL2 result: charts adopt d3-shape and d3-array only; saving about 0.25 unit-day, not booked."

## 10. Reproduce
```
cd spikes-work/SL2 && npm install
node scripts/build-all.mjs && CAND=graph npx vite build
node scripts/size-all.mjs && node scripts/palette.mjs && node scripts/ssr.mjs
node tests/run.mjs && node tests/extra.mjs && node tests/graph.mjs   # about 12 minutes
node scripts/summarize.mjs
```
Raw data: `results/{chromium,firefox,webkit}-{hybrid,d3,own,uplot,chartjs}.json`, `extra-hover-memory.json`, `graph-layout.json`, `size.json`, `graph-size.txt`, `palette-analysis.json`, `ssr-import.json`, `npm-*.txt`, `github-meta.txt`, `screens/`.

## Addendum: real pointer and memory (Nov 20)

Scripts: `spikes-work/SL2/tests/pointer.mjs`, `tests/mem-resize.mjs`. Raw data: `results/pointer-hover.json`, `results/memory-resize.json`. Local, headless, Apple M1 Pro, Playwright 1.65.1. Builds: `hybrid` (d3-shape + d3-array) and `own` (no library), 8 series, 5,000 and 100,000 points, N = 400 moves per cell after 30 warm-up, one move per 24 ms.

### A1. Hover with real pointer input (ms, p50 / p95 / p99)
Real input: Playwright `mouse.move` in all three engines, plus Chromium CDP `Input.dispatchMouseEvent`. Measured from the `pointermove` capture listener to a callback posted after the next `requestAnimationFrame` (a MessageChannel message, so after the frame's paint step; this is an approximation of "next paint", not a compositor timestamp). `control` = the same moves outside the plot, to show the harness floor.

| Engine / input | hybrid 5k x 8 | hybrid 100k x 8 | own 5k x 8 | own 100k x 8 | control |
|---|---|---|---|---|---|
| Chromium, Playwright | 0.7 / 1.5 / 2.3 | 0.7 / 0.9 / 1.1 | 0.7 / 0.8 / 1.0 | 0.7 / 0.8 / 1.1 | 0.1-0.2 / 0.3 |
| Chromium, CDP | 0.7 / 0.9 / 1.2 | 0.7 / 0.9 / 1.0 | 0.7 / 0.8 / 1.0 | 0.7 / 0.8 / 0.9 | 0.2 / 0.3 |
| Firefox, Playwright | 1 / 2 / 6 | 1 / 2 / 3 | 1 / 2 / 2 | 1 / 3 / 11 | 0 / 1 |
| WebKit, Playwright | 2 / 6 / 8 | 2 / 6 / 8 | 2 / 6 / 9 | 1 / 6 / 7 | 0-1 / 6 |

- The chart handler itself is 0.2 ms p95 in Chromium and 1 ms (timer limit) in Firefox and WebKit. WebKit's 6 ms p95 is also in the control, so it is rAF scheduling, not the chart. Firefox and WebKit timers are 1 ms resolution.
- Using the browser's own `event.timeStamp` as the start (includes input delivery) gives Chromium p95 about 9 ms (both builds, both sizes, both input paths), Firefox 2 to 7 ms, WebKit 6 ms. Still below 16 ms.
- Event Timing (`PerformanceObserver` type `event`, `durationThreshold` 16): pointermove is excluded by the spec, so I clicked 100 times per cell instead. Every entry was exactly 16 ms (one frame at the 8 ms quantisation), none above 16, for both builds and sizes. This shows no long click-to-paint, not pointermove latency.
- Not measured: a physical mouse or a real display with vsync (headless rAF here ran as fast as 0.7 ms after input, so a 60 Hz display adds up to about 16.7 ms of frame wait that is not in these numbers), and Safari proper.

### A2. Memory (100 mount/hover/destroy cycles at 5k x 8, 40 at 100k x 8)
- Chromium CDP (forced GC): heap +1.2 KB per cycle (5k x 8) and +1.3 KB (100k x 8) for both builds; 0 listener, node and document growth. Matches the section 4.3 result.
- `performance.measureUserAgentSpecificMemory`: not available in headless Chromium even with COOP/COEP set; not in Firefox or WebKit. NOT MEASURED.
- Firefox and WebKit proxy: cycle time (mount, one hover, next rAF, destroy) first quarter vs last quarter, and DOM element count after the run (7, the page skeleton, in every cell). Firefox 5k x 8: 11.8 vs 11.7 ms (hybrid), 11.4 vs 11.1 (own); 100k x 8: 43.8 vs 44.0 and 40.2 vs 39.3. WebKit 5k x 8: 16.0 vs 16.1; 100k x 8: 26.9 vs 26.0 (hybrid), 17.3 vs 16.2 (own). No upward drift and no DOM leak in either engine.
- Process RSS was recorded too (`rss_all_playwright_browsers_mb`) but it sums every Playwright process on the machine, is not GC-forced and moved by up to +450 MB in either direction, so I do not use it. Heap leaks in Firefox and WebKit are NOT ruled out below about the noise of these proxies; no engine-level heap number exists.

### A3. Resize and legend toggle (60 each; harness has no incremental API, so both are a full destroy and remount: an upper bound)
Resize uses a `ResizeObserver` on the holder; it fired once per size change (60 of 60) and the final chart width matched the holder (681 = 681). JS time from size change to remount done, then to post-paint:

| Cell | Chromium JS p50 / p95 | Chromium to paint p95 | Firefox JS p95 / paint p95 | WebKit JS p95 / paint p95 |
|---|---|---|---|---|
| hybrid 5k x 8 | 2.4 / 3.5 | 19.3 | 11.8 / 13.3 | 5.5 / 19.7 |
| hybrid 100k x 8 | 12.0 / 13.6 | 30.4 | 35.4 / 37.2 | 18.3 / 36.4 |
| own 5k x 8 | 2.2 / 3.4 | 18.8 | 11.3 / 12.6 | 5.0 / 20.1 |
| own 100k x 8 | 8.3 / 9.7 | 26.9 | 28.3 / 29.3 | 10.6 / 21.4 |

Legend toggle (series removed or restored, full remount) is within 1 ms of the resize numbers (JS p95: Chromium 2.5 / 12.3 for hybrid 5k / 100k; Firefox 12.5 / 31.7; WebKit 5.0 / 17.4). The to-paint figures include a full rAF wait (about 16.7 ms in Chromium), so the JS column is the better cost indicator. At 5k x 8 resize and toggle cost 2 to 12 ms of JS in every engine; at 100k x 8 they cost 10 to 35 ms of JS (LTTB runs again over 100k points per series). An incremental update (reuse the LTTB result, redraw only) is not built; it is needed to keep 100k x 8 resize under one frame in Firefox.

### A4. Verdict on the gate
p95 < 16 ms for hover still holds with real pointer input: highest p95 is 6 ms (WebKit, equal to its control), Chromium 1.5 ms, Firefox 3 ms; p99 maximum 11 ms (Firefox, own, 100k x 8, single spike). It holds for both builds at both sizes. Resize and legend toggle at 100k x 8 are not hover-gated and exceed 16 ms in Firefox as a full remount; they pass at 5k x 8.
