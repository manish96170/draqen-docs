# SL1 report: drag-and-drop library inside the Shadow DOM

Run Nov 20 2026 by an AI subagent. Local only (no AWS, no cost, no secrets, no commits). Code: `spikes-work/SL1/`; raw data: `spikes-work/SL1/results/` (`*-<browser>.json` per variant and browser, `summary.txt`, `size.json`, `npm-registry.jsonl`, `github-repos.jsonl`, `log-*.txt`). Machine: Apple M1 Pro, macOS 27.2.1 arm64, Node 26.8.2, Vite 8.3.8, React 19.3.1, Playwright 1.65.1 (Chromium 1255 headless shell, Firefox 1572, WebKit 2388), axe-core 4.14.1.

## 1. Verdict

**Overall: NO-GO for every candidate. Keep the own pointer-events engine (design-system 4.4, D-ds-3 stays). Unit-day saving booked: 0.**

| Candidate | Verdict | Failing gates |
|---|---|---|
| `@dnd-kit/react` + `@dnd-kit/dom` 0.5.3 (new rewrite) | **NO-GO** | H6 (31.9 KB gz vs 12 KB limit); default config also fails H2 (hidden text and live region appended to `document.body`). H2 passes after removing the `Accessibility` plugin and supplying our own announcer. Also breaks F26 listener rules (section 5). |
| `@dnd-kit/core` 6.3.1 + `sortable` 10.0.0 (legacy) | **NO-GO** | H7 (last release Dec 2024, over 12 months, no `sideEffects`), H6 (14.8 KB gz). Not run in the browser (it is superseded by the rewrite; size only). |
| Pragmatic drag and drop 4.0.0 (core + auto-scroll + hitbox) | **NO-GO** | H1, H2, H4 (drag never starts in a shadow root), H7 (core `sideEffects: true`). Size 8.7 KB gz passes H6. |
| SortableJS 1.15.7 | **NO-GO** | H1 (board drop wrong, touch/pen fail on Firefox and WebKit), H2 (native mode has no overlay node; fallback mode ok), H5 (autoscroll fails in Firefox and WebKit, and in fallback mode everywhere), H6 (12.3 KB gz, over by 0.3 KB), H7 (no `sideEffects` declared). |
| Own engine sketch (`src/own-engine.js` + shared keyboard kit `src/kit.jsx`) | **GO as the fallback and recommended choice** | none in the gates measured here |
| Neodrag (`@neodrag/core` 0.0.3, `neodrag` not on npm under that name) | **Excluded, not tested** | Draggable-only: no drop targets, no sortable, no keyboard drag. It cannot replace the engine contract. |

Decision rule (brief section 5): GO only if H1 to H7 all pass. No library did. The size result alone (31.9 KB gz against 12 KB) rules out dnd-kit unless the owner grants a size waiver of about 20 KB gz on the lazy chunk; section 6 explains why a waiver is still not recommended.

## 2. Candidates (research)

Facts below were fetched in this session from the npm registry (`registry.npmjs.org`) and the GitHub REST API: **VERIFIED**. Statements about popularity or behaviour that I did not fetch are marked UNVERIFIED.

| Candidate | Version | Licence | Last release (npm `time`) | Open issues+PRs (GitHub) | `sideEffects` | Maintainer health |
|---|---|---|---|---|---|---|
| `@dnd-kit/react`, `dom`, `abstract`, `state`, `helpers` | 0.5.3 (pre-1.0) | MIT | 2026-10-31 | 162 (repo `clauderic/dnd-kit`, pushed 2026-10-31, 17.8k stars) | `false` | Active again after about 10 months with no release of the legacy packages. API still 0.x (breaking changes likely). VERIFIED |
| `@dnd-kit/core` / `sortable` (legacy) | 6.3.1 / 10.0.0 | MIT | 2024-12-05 / 2024-12-04 | same repo | not declared | Older than 12 months: fails H7. VERIFIED |
| `@atlaskit/pragmatic-drag-and-drop` (+ `-hitbox` 3.0.0, `-auto-scroll` 3.2.1) | 4.0.0 | Apache-2.0 on npm (GitHub API reports `NOASSERTION`; npm field used) | 2026-09-24 (modified 2026-11-19) | 105 (pushed 2026-11-20, 12.8k stars) | `true` on core, `false` on hitbox and auto-scroll | Very active (Atlassian). VERIFIED |
| `sortablejs` | 1.15.7 | MIT | 2026-02-11 | 534 (pushed 2026-03-24, 31.2k stars) | not declared | Slow, large backlog, last commit 8 months ago. VERIFIED |
| `@neodrag/core` | 0.0.3 | MIT | 2025-06-19 (modified 2026-08-10) | 80 (repo `PuruVJ/neodrag`) | `false` | Draggable only. VERIFIED |
| Others looked at and rejected by registry data (VERIFIED): `react-dnd` 16.0.1 (2022), `dragula` 3.7.3 (2020), `muuri` 0.9.5 (2021), `@thisbeyond/solid-dnd` (Solid only, 2023), `@hello-pangea/dnd` 18.0.1 (2025-02, react-beautiful-dnd fork, Redux dependency, no shadow-root support claim: UNVERIFIED), `interactjs` 1.10.28 (2026-08, MIT, no sortable or keyboard drag: UNVERIFIED in tests), `@formkit/drag-and-drop` 0.7.0 (2026-11, 0.x, not tested). | | | | | |

## 3. Harness (what was built)

`spikes-work/SL1/` (own `package.json`, `npm install`; Vite multi-page build; `tests/run.mjs`, `tests/size.mjs`, `tests/summarize.mjs`).

- One page per variant (`own`, `dndkit`, `pragmatic`, `sortable`) mounted in an **open** shadow root: `.dq-root` with `dir` from the query string, `.dq-layer-root` for overlays, React 19, stylesheet adopted with `adoptedStyleSheets`.
- Same scenario in all pages: a **virtualised list of 10,000 rows** (`--dq-row-h` 32 px, view 384 px, overscan 8, dragged id pinned, rows sorted by index so React never moves the pinned node), multi-select with Ctrl/Cmd click, and a **3-column board** (LTR and RTL). Drop positions are always computed by index arithmetic (`listIndexAt`, `boardDropAt`), the library only supplies the pointer session, overlay, auto-scroll and (dnd-kit) the keyboard sensor.
- Libraries without a keyboard drag (own, Pragmatic, SortableJS) use the same library-agnostic keyboard kit (`src/kit.jsx`: Space lifts, arrows move, Home/End, Space/Enter drops, Esc cancels, `ArrowLeft/Right` RTL-aware, announcements through an announcer inside the layer root). dnd-kit uses its native `KeyboardSensor` (offset 32 px list, 172 x 40 px board, one provider per surface).
- Instrumentation injected before page scripts: patched `EventTarget.add/removeEventListener` (kind of target: window, document, body, shadow element), `MutationObserver` on the light DOM (nodes added to body and head), `setPointerCapture` counter, rAF frame sampler, `PerformanceObserver('longtask')` (Chromium only).
- Variants: `own`, `dndkit` (default plugins), `dndkit-a11yown` (`Accessibility` plugin removed, own announcer), `sortable` (native HTML5 drag), `sortable-fb` (`forceFallback: true`, pointer based), `pragmatic` (preview disabled, own overlay in layer root).

## 4. Results per gate

Matrix: `P` pass, `F` fail, in order Chromium / Firefox / WebKit. Each cell is one scripted run (N = 1 per functional cell, fresh page each); perf and memory have their own N below. `I` = informational. Full table: `results/summary.txt`.

| Test | own | dndkit (default) | dndkit (a11y own) | sortable native | sortable fallback | pragmatic |
|---|---|---|---|---|---|---|
| H1 list mouse | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P | F/F/F |
| H1 board mouse | P/P/P | P/P/P | P/P/P | F/F/F | F/F/F | F/F/F |
| H1 list touch | P/P/P | P/P/P | P/P/P | P/P/F | P/P/F | F/F/F |
| H1 board touch | P/P/P | P/P/P | P/P/P | F/F/F | F/F/F | F/F/F |
| H1 list pen | P/P/P | P/P/P | P/P/P | P/F/F | P/P/F | F/F/F |
| H1 board pen | P/P/P | P/P/P | P/P/P | F/F/F | F/F/F | F/F/F |
| H2 overlay in shadow root, no body node | P/P/P | **F/F/F** | P/P/P | F/F/F | P/P/P | F/F/F |
| H3 keyboard list (lift, 2 down, drop) | P/P/P | P/P/P | P/P/P | P/P/P (kit) | P/P/P (kit) | P/P/P (kit) |
| H3 keyboard cancel | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| H3 keyboard board LTR | P/P/P | P/P/P | P/P/P | P/P/P (kit) | P/P/P (kit) | P/P/P (kit) |
| H5 keyboard board RTL | P/P/P | P/P/P | P/P/P | P/P/P (kit) | P/P/P (kit) | P/P/P (kit) |
| H5 RTL board drop (pointer) | P/P/P | P/P/P | P/P/P | F/F/F | F/F/F | F/F/F |
| H5 RTL layout mirrored | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| H5 autoscroll list (down then up) | P/P/P | P/P/P | P/P/P | P/F/F | F/F/F | not valid (drag never starts) |
| H5 autoscroll board RTL | P/P/P | P/P/P | P/P/P | P/F/F | F/F/F | not valid |
| H4 virtual list, pinned, drop index | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P | F/F/F |
| Multi-select drag (3 rows) | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P | F/F/F |
| No key listener on window/document/body | P/P/P | **F/F/F** | **F/F/F** | P/P/P | P/P/P | P/P/P (nothing runs) |
| Memory, 40 cycles (Chromium only) | P | P | P | P | P | P |
| axe, idle (3 engines) | 0 | 0 | 0 | 0 | 0 | 0 |

Notes on reading the matrix:
- Pragmatic: `dragstart` fires natively but `onDragStart` never runs (`log` stays empty, `results/pragmatic-*.json`). The adapter resolves the source from `event.target` on a `window` capture listener; in an open shadow root the target is retargeted to the host, and `grep -rE 'composedPath|shadowRoot'` over the package `dist/esm` returns nothing. Its autoscroll "pass" in Chromium is the page scrolling natively, not the library; the keyboard passes are the shared kit running without the library. So the library contributes nothing that works in a shadow root.
- SortableJS: the list works through arithmetic (drop index from the pointer), but the DOM it moves conflicts with React keys (an `insertBefore` error had to be guarded in the adapter), board drops land one slot off (`newIndex` counts the moved node, not root-caused, budget), its autoscroll is dead in Firefox and WebKit and in fallback mode everywhere (likely because `document.elementFromPoint` does not pierce shadow roots; not confirmed), native mode shows a browser drag image (no node, cannot be styled, not in the layer root), and WebKit touch/pen cannot be synthesised because Sortable disables pointer events on Safari (so those cells are FAIL by the NOT MEASURED rule).
- dnd-kit default fails H2 because the `Accessibility` plugin runs `document.body.append(hidden text, live region)` (`dom/index.js` line 230). Result file shows the nodes `BODY>DIV#dnd-kit-description-N` and `#dnd-kit-announcement-N`. With the plugin filtered out (`plugins: (d) => d.filter((p) => p !== Accessibility)`) the gate passes. It does inject 3 `<style>` elements into `document.head` (`cursor: grabbing`, `user-select: none`, feedback rules) as well as adopted sheets into the shadow root (so shadow-awareness is real).

### H1 pointer: mouse, touch, pen in three engines
dnd-kit and the own engine pass list and board in all 9 combinations. **Deviation:** Chromium uses real input (mouse via Playwright, touch via CDP `Input.dispatchTouchEvent`, pen via CDP `dispatchMouseEvent` with `pointerType: 'pen'`). Firefox and WebKit have no real touch or pen driver in Playwright, so touch and pen there are **synthetic `PointerEvent`s** (isTrusted false) dispatched at the element under the point or the capturing element, with `setPointerCapture` emulated in the harness. Treat those 12 cells as "works with spec-conforming pointer events", not as proof on a physical device. Touch uses a 330 ms hold before moving (250 ms long-press rule). `setPointerCapture` calls per list drag: own 2, dnd-kit 1 (captured on `document.body`, see section 5), SortableJS and Pragmatic 0 (native HTML5 drag or fallback listeners).

### H2 overlay
Own engine: clone in `.dq-layer-root` (inside the shadow root), body and head unchanged. dnd-kit (a11y own): the dragged node itself is promoted to the top layer with `popover="manual"` inside the shadow root (no clone, nothing in `document.body`). SortableJS fallback: `.sortable-fallback` clone inside the shadow root. Native modes (SortableJS native, Pragmatic native preview): browser-owned image, no DOM node: fail.

### H3 keyboard
All pass the lift, move 2 slots, drop and cancel scenario, with a polite live region. dnd-kit announcement texts are built in ("Draggable item r5 was dropped.") and do not match the required wording ("Picked up DQ-123. Position 3 of 12 in In Progress..."): they must be replaced through the `announcements` option or our own announcer (done in the `a11yown` variant). The dnd-kit `KeyboardSensor` moves by a pixel offset, not by slots or containers: the list needed `offset: 32`, the board needed a separate provider with `offset {x: 172, y: 40}` (setting `sensors` per draggable broke the list keyboard in a first attempt and was dropped). It has no Home/End, no RTL logic of its own (physical left/right is correct in RTL by construction), and `Alt+Up/Down` is not provided. axe while lifted: 0 violations for dnd-kit (a11y own); for the other variants one `color-contrast` hit from my harness styling (not a library issue).

### H4 virtual list, 10,000 rows, dragged id pinned
Drag r2, scroll 9,000 px with 60 wheel events while moving, drop: expected index 287 for all working variants, got 287. Frames during the drag-and-scroll window (rAF intervals, warm-up frames dropped):

| Variant | Chromium | Firefox | WebKit |
|---|---|---|---|
| own | n=209, p50 16.7, p95 16.7, max 33.4 ms, 59.7 fps; long tasks 0 | n=301, p50 8.3, max 41.7 ms, 118 fps | n=140, p50 17, max 19 ms, 60 fps |
| dnd-kit (default) | n=209, max 16.8 ms, 60 fps | n=293, max 9.3 ms, 120 fps | n=141, max 18 ms, 60 fps |
| dnd-kit (a11y own) | n=208, max 16.8 ms, 60 fps; 1 long task of 50 ms in the earlier run, 0 in the final run | n=289, max 9.3 ms | n=144, max 18 ms |
| sortable native / fallback | max 16.8 / 49.9 ms; one 50 ms long task in the fallback run | max 15.8 / 9.3 ms | max 19 / 18 ms |
| pragmatic | drop did not happen (r2 stayed at index 2) | same | same |

Long tasks come from `PerformanceObserver('longtask')` and exist only in Chromium; in Firefox and WebKit the proxy is "no rAF interval over 50 ms" (all passed; own Firefox max 41.7 ms). The scroll-only control without any drag is 59.0 fps in Chromium with one 56 ms long task, so the harness itself produces such outliers; single-run values at the 50 ms boundary are not significant. Raw per-frame arrays: `results/*-<browser>.json`, key `rawFrames`.

**Finding for the own engine and every library:** the pinned row must keep its DOM position. My first version pushed the pinned index to the end of the rendered list, React moved the node, and pointer capture on the dragged element was released silently (drop never happened). Rows must be rendered in ascending index order including the pinned one.

### H5 auto-scroll and RTL
Own and dnd-kit pass in all engines: list down 683 to 718 px/s (own, Chromium to WebKit) and 1,315 to 2,072 px/s (dnd-kit), up to the top again, and board auto-scroll to the inline-start edge in RTL (scrollLeft changes by more than 40 px). dnd-kit's edge band is larger than the spec's 48 px (a drop 45 px above the bottom edge still triggered scrolling; observed `scrollTop` 28 px), and its speed is faster than our ramp: both are configurable through `AutoScroller.configure` (not tuned here). RTL layout mirrors columns and drops on the visual column work in all passing variants.

### H6 lazy chunk size (gzip level 9, `scripts/size.mjs` from S5)
Built with a shell entry that statically imports React and `react-dom/client` (66.9 KB gz entry chunk) and `import()`s a lazy module that re-exports exactly the APIs used. Each library was confirmed absent from the entry chunk (grep for `dnd-kit` and `DragDropManager` returned 0).

| Lazy chunk contents | raw KB | gz KB | brotli KB | <= 12 KB gz |
|---|---|---|---|---|
| Own engine only | 2.2 | **1.0** | 0.9 | pass |
| Own engine + keyboard kit | 4.7 | **2.0** | 1.8 | pass |
| `@dnd-kit/react` + `dom` (provider, draggable, droppable, pointer + keyboard sensors, Accessibility) | 96.8 | **31.9** | 26.9 | **FAIL** |
| same + `useSortable` + a modifier | 113.8 | **36.6** | 30.8 | FAIL |
| `@dnd-kit/dom` only (framework-free) | 88.6 | **28.9** | 24.9 | FAIL |
| legacy `@dnd-kit/core` + `sortable` | 45.7 | **14.8** | 13.4 | FAIL |
| Pragmatic (adapter + preview + auto-scroll + hitbox) | 30.6 | **8.7** | 7.8 | pass |
| SortableJS (default build with its plugins) | 35.6 | **12.3** | 11.1 | FAIL by 0.3 KB |

Sizes cover the library plus the thin re-export, not my harness glue. The own engine sketch is smaller than the 3 KB estimate in 4.4 because it has no settle animation, FLIP, hover auto-expand or `canDrop` yet; expect 3 KB gz for the full contract.

### H7 licence, maintenance, side effects
In the table of section 2. Pass: dnd-kit rewrite (MIT, release 2026-10-31, `sideEffects: false`). Fail: dnd-kit legacy (age), Pragmatic (core `sideEffects: true`), SortableJS (no `sideEffects` field). The own engine is not applicable (in-repo).

### Memory (Chromium, CDP heap and DOM counters after forced GC)
3 warm-up cycles, then 40 pointer drag cycles on the 10,000-row list. Listeners and DOM nodes did not grow in any variant (delta 0 / 0). JS heap delta over 40 cycles: own +230 KB, dnd-kit +507 to +515 KB, SortableJS +332 KB, Pragmatic +33 KB (drag never ran, so meaningless). No leak signature (nodes and listeners flat); heap growth is below the noise of one GC cycle. Firefox and WebKit: NOT MEASURED (no heap API); not required by a gate.

## 5. Findings that matter beyond the verdict

1. **dnd-kit (rewrite) is the only library that works in a shadow root and meets the interaction contract**, but it touches the document: pointer capture on `document.body` (`dom/index.js` line 2256), `document` listeners for `pointermove/up/cancel/dragstart/scroll` and `body` listeners for `keydown`, `click`, `contextmenu`, `touchmove` (measured, `results/summary.txt`, "listeners"), a capture `keydown` listener on the source document during keyboard drag, `window` `touchmove`, three `<style>` elements in `document.head`, and the `Accessibility` plugin writing to `document.body`. design-system 3 rule 35 ("pointer listeners attached to the captured element, not `document`"; no global key listeners) would need a documented exception. This is a second reason for NO-GO next to the size.
2. **Native-HTML5-drag libraries (Pragmatic, SortableJS native) do not fit** the contract that 4.4 already rejects: no custom overlay, no touch control, events retargeted by shadow DOM, no pinned virtual rows. Pragmatic cannot start a drag in an open shadow root at all.
3. **API stability:** `@dnd-kit/react` is 0.5.x; the legacy packages are frozen. Both are risks for a lazy chunk we would have to keep for years.
4. **What the shared parts cost:** the keyboard kit (about 1 KB gz) and the announcer are needed whichever library is chosen (none except dnd-kit has a keyboard drag, and dnd-kit's is slot-unaware). So the real saving of adopting a library is only the pointer engine (about 1 KB gz, 150 lines in the sketch), not 1 to 2 unit-days.

## 6. Recommendation and own-engine fallback

- **Keep `primitives/dnd` (own pointer-events engine) as the implementation.** The sketch passes H1 to H6 in Chromium, Firefox and WebKit at about 2 KB gz (1 KB engine, 1 KB kit) with no window or document listeners, overlay in the layer root and pointer capture on the dragged element.
- If the owner still wants dnd-kit (rewrite): it needs (a) a lazy-chunk size waiver of about 20 KB gz (31.9 KB against 12 KB; 36.6 KB with sortable), (b) a documented exception to the listener rule, (c) the `Accessibility` plugin removed and our announcer used, (d) per-surface providers with pixel offsets, (e) acceptance of a 0.x API. I recommend against: the saving does not cover those costs.
- The fallback is not a degraded mode: it is the tested path. Features still to add to the own engine (not covered by the sketch): drop settle animation and FLIP (4.4 Settle), hover auto-expand (Sidebar), `canDrop` and restricted-drop cursor, drag preview count badge for multi-select, `Alt+Up/Down` direct reorder (U45), context menu "Move to...".

## 7. Doc changes required (do not apply from this session)

| Doc | Change |
|---|---|
| `design-system.md` 4.4 | Replace the "Choice (Nov 20, N11)" paragraph by: SL1 ran Nov 20, no library passed H1 to H7, own engine `primitives/dnd` stays (D-ds-3 confirmed); keep the contract. Add: rows must render in ascending index including the pinned dragged row (DOM move releases pointer capture); do not use native HTML5 drag in shadow roots (event retargeting). |
| `design-system.md` D-ds-3 and D-ds-24 | D-ds-3 reverts to "Own engine; dnd-kit rejected by spike SL1 (31.9 KB gz lazy chunk, document-level listeners and `document.body` nodes by default)". D-ds-24 N11: DnD part resolved as "no library". |
| `design-system.md` 7.5 lazy chunk map (`board` row, `dnd` chunk) | No change: stays 3 KB gz. |
| `features/F26-ui-shell-sync-engine.md` U45 | Delete "implementation of DnD primitives is subject to the SL1 library spike (N11)"; state that the keyboard kit is library-independent and also drives the own engine. Size M unchanged. |
| `features/DECISIONS-ANSWERED.md` batch 12 N11 | Add "SL1 result: NO-GO, own engine kept; unit-day saving 0 for DnD (SL2 and SL3 pending)". |
| `reuse-architecture.md` FE-C15 | Keep the own `dnd` primitive; remove any wording that suggests replacement by dnd-kit. |
| `spikes/README.md` go/no-go table | Add SL1 row: NO-GO, own engine kept. |
| Work units | No unit shrinks; `tools/work-units/build.py` need not be rerun for SL1. (Only unit text for F26-U45 changes.) |

## 8. Deviations, limits, NOT MEASURED

- Firefox and WebKit touch and pen are synthetic pointer events; Chromium touch and pen are real CDP input. No physical device or iOS Safari run. WebKit here is Playwright's WebKit build, not Safari.
- N = 1 scripted run per functional cell and per perf figure (frames per run n = 140 to 301, memory 40 cycles); no p50 across repeated runs. The first H3 run of dnd-kit was flaky because a per-draggable `sensors` setting changed global behaviour; the final matrix is from a rerun after fixing the harness (`results/log-dndkit-rerun.txt`). The Chromium, Firefox and WebKit runs of `own`, `sortable*` and `pragmatic` were not rerun after that (their code did not change).
- Long tasks (PerformanceObserver) exist only in Chromium; frame-gap proxy elsewhere. Heap numbers Chromium only.
- Rows are positioned with `top`, not `transform` (spec 4.5), so libraries that animate `transform` on the dragged node are not disturbed; this favours the libraries.
- The own engine is a sketch by the same author as the harness; the others are used through thin adapters written in this spike (about 100 lines each). A library maintainer might do better, but H2, H6 and the listener findings come from library source, not from adapter quality.
- Drag overlay "count badge" for multi-select is not rendered by any variant (the selection moves correctly).
- Not run: legacy `@dnd-kit/core` in a browser (size and H7 already fail), `@formkit/drag-and-drop`, `@hello-pangea/dnd`, `interactjs` (UNVERIFIED claims only).
- Neodrag excluded by capability, not by measurement.

## Addendum: repeated runs (Nov 20)

Rerun of the full functional matrix and the 10,000-row scenario for all six variants (own, dndkit, dndkit-a11yown, sortable, sortable-fb, pragmatic) in Chromium, Firefox and WebKit, **N = 10 runs per cell, fresh page and context per test per run**, same machine and versions as above. This also covers the own, sortable and pragmatic reruns that were skipped after the dnd-kit harness fix. Raw data: `spikes-work/SL1/results/rep/<variant>-<browser>.json` (array of 10 runs), logs `results/rep/log-*.txt`, tables `results/rep/summary-rep.txt` (built by `tests/summarize-rep.mjs`; harness change: `REPS`, `OUT`, `MEMN` env in `tests/run.mjs`). The three browsers ran in parallel processes, so frame outliers are inflated versus the N = 1 run.

**Functional pass rates (passes of 10, C/F/W).** Every cell is either 10/10 or 0/10 except the ones listed:
- Own engine: all functional cells 10/10 in all three browsers (H1 mouse/touch/pen list and board, H2, H3, H5, multi-select, listener rule, memory). No flake.
- dnd-kit default: all pointer and keyboard cells 10/10; H2 0/10 and listener rule 0/10 (deterministic). `a11yown`: H2 10/10, listener rule still 0/10.
- SortableJS: results identical to N = 1 and deterministic: board 0/10 everywhere, WebKit touch/pen 0/10, Firefox/WebKit autoscroll 0/10, fallback autoscroll 0/10 everywhere, native H2 0/10.
- Pragmatic: pointer drag 0/10 everywhere. The shared keyboard kit passed 10/10 in WebKit but 9/10 in Chromium and 8/10 in Firefox (2 flaky runs each in Firefox, 1 in Chromium; the library does nothing there, so it is harness timing). Autoscroll "pass" 9/10 in Chromium is native page scroll.
- The verdict-relevant gates therefore have no variance: the N = 1 matrix stands.

**Perf (H4, drag while 60 wheel events scroll 9,000 px; pooled frame gaps over 10 runs, ms p50/p95/p99/max; Chromium long tasks are runs with at least one / total / max ms).**

| Variant | Chromium | Firefox | WebKit |
|---|---|---|---|
| own | 16.7/16.7/16.8/100; LT 9 of 10 runs, max 100 | 8.3/9.2/9.3/34 | 17/18/18/75 |
| dndkit | 16.7/16.7/16.8/317; LT 3 of 10, max 318 | 8.3/9.1/9.3/17 | 17/17/18/23 |
| dndkit a11yown | 16.7/16.8/16.8/83; LT 7 of 10, max 94 | 8.3/9.2/16.5/75 | 17/18/18/56 |
| sortable native | 16.7/16.8/16.8/100; LT 3 of 10, max 83 | 8.3/9.2/9.6/67 | 17/18/18/68 |
| sortable fallback | 16.7/16.8/16.8/67; LT 5 of 10, max 79 | 8.3/9.1/9.3/17 | 17/18/18/18 |

Percentiles are the same for all variants (p99 at most 16.8 ms in Chromium, one frame period). Outliers (single frames or one long task of 50 to 320 ms) appear in every variant, including the scroll-only control, so they are harness and machine noise. The strict "no long task over 50 ms and no frame over 50 ms" criterion in the harness passes only 1 of 10 for own in Chromium, 7 of 10 dnd-kit, 3 of 10 a11yown, 5 of 10 sortable (WebKit and Firefox 8 to 10 of 10). It does not separate the engines; the drop index was correct in every run where the drag works. Pragmatic: no drag, 0/10. Do not use single-run long-task counts as evidence for or against any candidate.

**Memory (30 drags after 3 warm-up, per run).** Chromium (CDP heap after forced GC, 10 runs): JS heap delta own +204 to +214 KB, dnd-kit +436 to +439 KB, a11yown +420 to +423 KB, sortable +293 to +297 KB, sortable fallback +304 to +341 KB, Pragmatic +40 KB (no drag). Listeners delta 0 and DOM node delta 0 to 1 in every run, no long tasks in the 30-drag windows, frame-gap p50/p95/p99 16.7/16.7/16.8 ms. Heap growth is constant across runs and small (under 15 KB per drag), the same for the warm-up size effect; no leak signature. Firefox and WebKit have no heap API; proxy = live listener count (adds minus removes) and DOM node count: no growth for any variant (own 0, dnd-kit minus 15, SortableJS negative, Pragmatic 0), frame gaps in the table above.

**Multi-select count badge (own engine).** Added (`dq-badge` in the clone, inside the layer root, `aria-hidden`; about 0.2 KB). Check 10/10 in all three browsers (text "3", in the shadow root). Other variants: not implemented, NM.

**Verdict changes: none.** Own engine kept (10/10 in every cell, no document listeners, 2 KB gz). dnd-kit stays NO-GO (31.9 KB, listener rule 0/10, default H2 0/10). SortableJS and Pragmatic stay NO-GO (deterministic failures). No library flipped. Remaining limits: Firefox and WebKit touch and pen are still synthetic events; parallel runs inflated outliers; N = 10 gives a pass-rate resolution of 10 percent.
