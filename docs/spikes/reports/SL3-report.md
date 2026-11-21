# SL3 report: diff engine and viewer library

Run Nov 20 2026, one session, local only (no AWS, no cost, no secrets, no commits). Code and raw data: `spikes-work/SL3/` (`results/*.json`, `README.md`).
Machine: Apple M1 Pro, 16 GB, macOS 27.2.1, Node 26.8.2, Vite 8.3.8, Playwright 1.65.1 with Chromium 159.0.8154.6, Firefox 159.0, WebKit 27.2 (all headless, open shadow root, workers from Blob URLs as F29 9.6 requires). axe-core 4.14.1. Warm-up runs are excluded and stated per table.

## 1. Verdict

| Item | Verdict |
|---|---|
| **jsdiff 9.0.0 as engine + own viewer** | **GO** (H1 to H6 pass for the measured sketch; engine only, see 4.2 for what that saves) |
| Own Myers engine (fallback, 95 lines) | passes all gates too; **kept as the documented fallback** |
| diff-match-patch-es 2.0.1 | passes all gates, **not preferred** (slower, more glue, no benefit over jsdiff) |
| @codemirror/merge 6.12.3 | **NO-GO** (H5 fail 84.5 KB gz; H4 fail; H1, H2 NOT MEASURED) |
| @pierre/diffs 1.6.4 | **NO-GO** (H5 fail 78.7 KB gz static; H3 fail in WebKit and Firefox crash; H4 fail) |
| Monaco 0.57.0 | **NO-GO** (H5 fail 683 KB gz for `editor.api` alone; rest NOT MEASURED) |
| react-diff-view 3.3.3 | **NO-GO** (H5 fail 17.4 KB gz without engine; rest NOT MEASURED) |

**Recommendation.** Adopt `diff` (jsdiff) for line and word diff inside the `diff` worker. **No library passes H5 as a viewer**, so the viewer (5.36 and 5.37 `CodeDiffView`) stays our own code; the spike shows a vanilla virtual viewer sketch of about 4.8 KB gz meets H3, H4 and the keyboard and anchor checks in all three engines. Wrap jsdiff with `maxEditLength` or `timeout` (verified: returns `undefined`, then fall back to "replace whole block") because a 90 % rewrite of a 5,000-line file takes 2.1 s (Chromium) to 4.9 s (Firefox). If that guard is unwanted, the own Myers sketch handles the same case in 65 to 110 ms.

## 2. Candidates (H6)

"VERIFIED" = fetched this session (`npm view`, GitHub API via `gh`); everything else UNVERIFIED.

| Candidate | Version | Licence | Last release (npm modified) | Open issues | Source | Role |
|---|---|---|---|---|---|---|
| jsdiff (`diff`) | 9.0.0 | BSD-3-Clause | 2026-04-13 | 28 (repo pushed 2026-11-18) | github.com/kpdecker/jsdiff | engine (VERIFIED) |
| diff-match-patch-es | 2.0.1 | Apache-2.0 | 2026-08-10 | 3 | github.com/antfu/diff-match-patch-es | engine (VERIFIED) |
| `diff-match-patch` (original, JackuB mirror) | 1.0.5 | Apache-2.0 | 2022-06-15 | not fetched | github.com/JackuB/diff-match-patch | **excluded**: last release over 12 months (H6 fail) (VERIFIED date) |
| @sanity/diff-match-patch (maintained fork) | 3.2.1 | Apache-2.0 | 2026-09-21 | 0 | github.com/sanity-io/diff-match-patch | not built (same algorithm as dmp-es; judged equivalent, UNVERIFIED) |
| @codemirror/merge | 6.12.3 | MIT | 2026-10-19 | not fetched (repo on code.haverbeke.berlin) | code.haverbeke.berlin/codemirror/merge | viewer + engine |
| @pierre/diffs | 1.6.4 | Apache-2.0 | 2026-11-14 | 94 (monorepo `pierrecomputer/pierre`, pushed 2026-11-20) | npm; depends on `diff` 9.0.0 and shiki | viewer |
| monaco-editor | 0.57.0 | MIT | 2026-11-11 | 893 | github.com/microsoft/monaco-editor | viewer |
| react-diff-view | 3.3.3 | MIT | 2026-03-30 | 11 | github.com/otakustay/react-diff-view | viewer |
| Own Myers sketch | n/a | ours | n/a | n/a | `src/engine/own.js` | engine fallback |
| Highlighters: shiki 4.6.0 (MIT, 2026-11-02, 115 issues), highlight.js 11.12.0 (BSD-3-Clause, 2026-08-12 npm modified), @lezer/highlight 1.2.5 (MIT, 2026-09-28) | | | | | | highlight (section 6) |

All except the original `diff-match-patch` meet H6. Other searched names (`fast-diff` last release 2023-06, `unidiff` 2023-06, `diff2html` 3.4.56 HTML renderer, `microdiff` object diff) were not built: fast-diff and unidiff fail the 12-month rule; diff2html emits HTML strings (conflicts with F29 "text nodes only") and microdiff is not a sequence diff (UNVERIFIED beyond metadata).

## 3. Gate results

### H1 engine speed in a worker (5,000 lines, 200 changed lines = 60 modified, 40 deleted, 40 inserted; line diff + hunks (context 3) + word diff of paired lines; 100 runs per cell on 100 different seeded files, 10 warm-up excluded; worker time = `performance.now` inside the worker; roundtrip = main thread `postMessage` + structured clone back)

| Browser | Engine | worker p50 / p95 / p99 (ms) | roundtrip p50 / p95 / p99 (ms) |
|---|---|---|---|
| Chromium | jsdiff | 3.8 / 5.3 / 7.7 | 5.7 / 7.2 / 14.1 |
| Chromium | own | 2.9 / 4.7 / 5.6 | 4.8 / 6.6 / 7.6 |
| Chromium | dmp-es | 3.9 / 5.4 / 8.1 | 5.9 / 7.7 / 10.3 |
| Firefox | jsdiff | 7 / 18 / 59 | 12 / 28 / 89 |
| Firefox | own | 4 / 8 / 16 | 8 / 15 / 57 |
| Firefox | dmp-es | 8 / 12 / 25 | 11 / 16 / 51 |
| WebKit | jsdiff | 5 / 5 / 6 | 9 / 10 / 10 |
| WebKit | own | 2 / 3 / 3 | 6 / 7 / 8 |
| WebKit | dmp-es | 7 / 9 / 9 | 12 / 13 / 14 |

**H1: PASS** for jsdiff, own, dmp-es (threshold p95 < 150 ms; worst p95 is 28 ms roundtrip). Firefox and WebKit report timers at 1 ms or coarser resolution (values are integers). Data: `results/h1-line-word-diff.json`.

Not a gate, but decisive for risk (`results/h1-line-word-diff.json` stress rows, N = 30, 5 warm-up; `results/h1b-adversarial.json`, N = 10, 2 warm-up):

| Case (worker p50 ms: Chromium / Firefox / WebKit) | jsdiff | own | dmp-es |
|---|---|---|---|
| 20,000 lines, 1,000 changed (p95 in brackets for Chromium) | 57 (62) / 121 / 88 | 15 (19) / 24 / 11 | 19 (27) / 60 / 55 |
| 5,000 lines, 3,000 changed | 433 / 962 / 874 | 45 / 57 / 36 | 58 / 258 / 263 |
| 5,000 lines, 90 % rewritten | 2,064 / 4,875 / 4,417 | 83 / 109 / 65 (hit the D cap of 4,000, result not minimal: 10,000 changed vs 9,000) | 747 / 2,171 / 2,093 |

jsdiff is the slowest on large edit distance (Myers O(ND), no heuristics). Mitigation verified in Node: `diffLines(..., {maxEditLength: 2000})` and `{timeout: 200}` return `undefined` after about 200 ms.

### H2 three kinds on the same primitives: **PASS**
20 fixtures (7 JSON, 7 ProseMirror rich text, 6 config; `fixtures/fixtures.mjs`), expected added/removed lines, hunk counts, word counts, format-only and type-change flags, summary strings (including "3 added, 1 removed, 5 changed") written by hand from the construction, not from engine output. Result: 20/20 for jsdiff, 20/20 for own, 20/20 for dmp-es (`results/h2-fixtures.json`); JSON fixtures also verify that "before" and "after" are reconstructed exactly from the rows. A 300-case random property test (`tests/quick.mjs`) shows all three engines reconstruct both sides and jsdiff and own report equal edit counts (minimal). All three kinds use only two engine primitives (`lines`, `words`) plus the shared hunk builder: JSON = sorted-key pretty print then line diff; rich text = block signatures through `lines`, then `words` on paired blocks, marks kept per range; config = entity-id keyed compare, `words` on changed strings.
Limit: the rich-text and config **renderers** (summary list first, underline/strike marks, `renderEntity`) are not built; only the engine output is verified.

### H3 virtualised unified and split in an open shadow root, 20,000 diff lines: **PASS** (sketch)
20,000 unified rows (603 hunks), whole file expanded; split = 20,298 items. Rows are fixed 20 px, about 111 DOM rows in the DOM at most (limit 400). Scroll tests: 360 frames programmatic, 300 px per frame, down and up/down; plus 150 real wheel events (240 px, Playwright `mouse.wheel`); plus 200 inline thread blocks (variable height). `results/h3-scroll.json`, N = 357 to 359 frames per programmatic cell, 199 per wheel cell.

| Browser | Layout | fps mean | frame ms p50 / p95 / p99 | % frames > 20 ms | render call p50 / p95 / p99 (ms) | long tasks > 50 ms |
|---|---|---|---|---|---|---|
| Chromium | unified down | 60.0 | 16.7 / 16.7 / 16.8 | 0 | n/a / 0.9 / n/a | 0 |
| Chromium | split down | 60.0 | 16.7 / 16.7 / 16.8 | 0 | n/a / 1.4 / n/a | 0 |
| Chromium | unified wheel | 60.0 | 16.7 / 16.8 / 16.8 | 0 | n/a / 2.6 / n/a | 0 |
| Chromium | 200 threads | 60.0 | 16.7 / 16.8 / 16.8 | 0 | n/a / 1.2 / n/a | 0 |
| Firefox (120 Hz display) | unified down | 118.6 | 8.3 / 9.1 / 9.3 | 0.3 | n/a / 2 / n/a | 0 |
| Firefox | split down | 119.4 | 8.3 / 9.2 / 9.3 | 0.3 | n/a / 3 / n/a | 0 |
| Firefox | 200 threads | 119.6 | 8.3 / 9.1 / 9.3 | 0 | n/a / 2 / n/a | 0 |
| WebKit | unified down | 60.1 | 17 / 18 / 18 | 0.3 | n/a / 2 / n/a | 0 |
| WebKit | split down | 60.1 | 17 / 18 / 19 | 0.6 | n/a / 3 / n/a | 0 |
| WebKit | 200 threads | 60.0 | 17 / 18 / 19 | 0 | n/a / 2 / n/a | 0 |

(Other rows, up/down and wheel for split, are in the JSON and are of the same shape.) Pass definition I used: mean fps equal to the display rate (>= 58 at 60 Hz), p99 frame interval <= 34 ms, render work per scroll call <= 8 ms (F29 9.4), no long task > 50 ms. Long-task observation exists only in Chromium; Firefox and WebKit are judged by frame intervals and render-call time. Mount (diff result to first paint): 14 to 15 ms Chromium, 15 ms Firefox and WebKit.
Also built into the sketch and verified: one-pass DOM rebuild per window shift (no recycling), `ResizeObserver` measured thread heights with prefix-sum offsets (item after a 120 px thread sits exactly where offsets say, delta 0 px in all three browsers).

Limits: headless, M1 Pro, no CPU throttling, no GPU raster measurement, scroll driven by `scrollTop` and wheel; no low-end device result (NOT MEASURED).

### H4 accessibility: **PASS** (sketch)
axe-core 4.14.1 (tags wcag2a/aa, wcag21a/aa, best-practice) over the open shadow root: **0 violations** in unified and split in Chromium, Firefox and WebKit, including a thread block and the colour-contrast rule (`results/h4-a11y-keyboard.json`). Markup checked: `role="table"` with `aria-rowcount` and `aria-rowindex`; one `role="rowgroup"` per hunk with `aria-label="Change 1 of 12: removed 2 lines, added 2"`; gutters `aria-hidden`; `+`/`-` sign column plus tint plus (words) underline for `<ins>` and line-through for `<del>` (not colour only); `<ins>`/`<del>` carry a visually hidden "added"/"removed" prefix (`user-select:none`, so copy does not include it); rows carry a hidden prefix; polite `role="status"` live region ("12 changes: ..." and "Showed 20 unchanged lines"); split has `columnheader` Before/After; print rule uses border style instead of colour.
**Finding:** design-system 5.36 says each change group is `role="group"`. In a `role="table"` this fails axe with critical `aria-required-children` and `aria-required-parent` (56 rows) in all three browsers. F29 9.4 already says `rowgroup`. Use `rowgroup` in 5.36.
Not done: screen reader run (NVDA, VoiceOver) NOT MEASURED; the native `insertion`/`deletion` semantics plus the hidden prefix are untested with real AT. Pseudo-locale and forced-colours not tested.

### H5 lazy chunk size: **PASS** (sketch), with a budget warning
Measured with Vite 8 production build, gzip level 9, static closure of each entry (`results/size.json`, script `size/size.mjs`, same method as S5 `size.mjs`).

| Piece | raw KB | gzip KB | brotli KB |
|---|---|---|---|
| worker: jsdiff engine + three kinds + hunk builder | 12.5 | 4.60 | 4.14 |
| worker: own Myers engine + three kinds + hunk builder | 5.7 | 2.44 | 2.20 |
| worker: diff-match-patch-es engine + kinds | 11.9 | 4.65 | 4.20 |
| viewer sketch (vanilla, CSS inline) | 11.8 | 4.83 | 4.32 |
| **jsdiff worker + viewer** | 24.3 | **9.43** | 8.46 |
| own worker + viewer | 17.5 | 7.27 | 6.52 |
| @codemirror/merge (EditorView + unified + MergeView) | 264.7 | **84.5** | 73.5 |
| @pierre/diffs `FileDiff` (static closure; 2,165 KB gz including lazy language chunks) | 291.4 | **78.7** | 68.0 |
| monaco-editor `editor.api` only (no diff contributions) | 2,736.8 | **682.8** | 542.9 |
| react-diff-view (React external; no engine, needs a patch text) | 52.2 | **17.4** | 15.8 |

Not in first load (`results/lazy-not-in-first-load.json`): a shell entry that opens the viewer and the worker through `import()` has 0 static imports; its own size grows by 859 bytes gz (the loader stub plus Vite's preload helper in this standalone build, the real shell already has the helper). Viewer chunk 4,966 B gz + worker 4,755 B gz = 9.7 KB measured in that build.
**Warning:** the sketch is not the finished chunk. Missing from it: rich-text and config renderers (5.36), sticky file header, conflict mode (`1`/`2`/`3`), find, range comments, markdown composer, bidi tests, `DiffFileTree`. The remaining headroom is 15 - 9.4 = 5.6 KB gz; my estimate that the missing parts add 3 to 6 KB is UNVERIFIED. Syntax highlighting is a separate lazy chunk (section 6) and not counted here. If the finished chunk goes over 15 KB the owner must accept the size waiver, or the own Myers engine (saves 2.2 KB) is used.

### H6 licence and maintenance: **PASS** for jsdiff, dmp-es, CodeMirror merge, Pierre, Monaco, react-diff-view; FAIL for original `diff-match-patch` (section 2).

## 4. Per-candidate verdict (decision rule: all of H1 to H6 must pass)

| Candidate | H1 | H2 | H3 | H4 | H5 | H6 | Verdict |
|---|---|---|---|---|---|---|---|
| jsdiff + own viewer | PASS | PASS | PASS | PASS | PASS (9.4 KB) | PASS | **GO** |
| Own Myers + own viewer | PASS | PASS | PASS | PASS | PASS (7.3 KB) | n/a | GO as fallback |
| diff-match-patch-es + own viewer | PASS | PASS | PASS | PASS | PASS (9.5 KB) | PASS | GO, not preferred |
| @codemirror/merge | NOT MEASURED | NOT MEASURED (text only by design) | PASS in my run (see below) | **FAIL** | **FAIL** | PASS | **NO-GO** |
| @pierre/diffs | NOT MEASURED (it uses `diff` 9.0.0 internally) | NOT MEASURED | **FAIL** | **FAIL** | **FAIL** | PASS | **NO-GO** |
| Monaco | NOT MEASURED | NOT MEASURED | NOT MEASURED | NOT MEASURED | **FAIL** | PASS | **NO-GO** |
| react-diff-view | NOT MEASURED | NOT MEASURED | NOT MEASURED | NOT MEASURED | **FAIL** | PASS | **NO-GO** |

Library viewer runs (`results/ext-libs.json`, `results/ext-cm.json`, 20,000-line generated pair, same seeds; library defaults, not tuned):
- CodeMirror unified merge (`unifiedMergeView`, fixed 600 px editor, shadow root via `root` option): mount 26 / 120 / 14 ms (Chromium / Firefox / WebKit); 52.7 fps with one 283 ms frame in Chromium, 119.5 fps Firefox, 60 fps WebKit; axe 2 serious violations (`aria-input-field-name`, `scrollable-region-focusable`). No `rowgroup` labels, no 5.37 keyboard map or anchors (we would add all via extensions, plus the editor core). Fails on size alone.
- Pierre `FileDiff` (non-virtualised, `disableWorkerPool`): 6.0 to 7.1 s mount, 92,982 DOM nodes; WebKit 32.5 fps (58.6 % of frames > 20 ms); Firefox page crashed (target closed). `VirtualizedFileDiff` + `Virtualizer`: 7.1 to 7.2 s mount, 1,443 nodes, Chromium 59.8 fps, WebKit 52.6 fps (25.3 % over 20 ms, p95 34 ms); Firefox crashed; axe serious: `color-contrast` x853, `aria-command-name` x18, `scrollable-region-focusable`. Caveat: I did not enable its worker pool, which would move highlighting off the main thread; the size result (78.7 KB gz static) does not depend on that.
- Monaco and react-diff-view: not run beyond size (size is already decisive).

### 4.1 Own-engine fallback
`src/engine/own.js` (about 40 lines of Myers with prefix/suffix trim, interned tokens and a D cap of 4,000) passes H1, H2, H5 and is the fastest and smallest, but is minimal only below the cap (above it the middle is replaced, see the 90 % rewrite row). jsdiff is minimal always and bails out on request.

### 4.2 Work-unit size impact
The brief expected a saving of about 1 of the 4 to 6 unit-days. **Measured conclusion: about 0.5 day, not 1.** The engine (line diff, word diff, minimal edit script) is replaced by `diff` (about 0.25 to 0.5 d of Myers code and tests, estimate UNVERIFIED), but the viewer, virtualisation, split alignment, anchors and keyboard remain our code (the sketch alone took the bulk of this spike day). Do **not** reduce F29-U31 (`CodeDiffView`, size L) or the `DiffViewer` unit; at most shave the engine sub-task of the Diff viewer unit by 0.25 to 0.5 d. Rerun `tools/work-units/build.py` after the integrator decides.

## 5. Other measurements

### Keyboard and anchors (sketch; `results/h4-a11y-keyboard.json`, 3 browsers, all PASS unless noted)
- One tab stop in the viewer (`tabindex=0` count = 1); Tab from a button before the viewer lands on a row. Firefox first landed on the scroller itself (scrollable region focusable); fixed with `tabindex=-1` on the scroller, rechecked.
- `ArrowDown`, `ArrowUp`, `PageUp/Down`, `Home/End`, `]` and `[` (next and previous change), `Alt+ArrowDown/Up`, `Enter` on a collapsed block ("Show 20 unchanged lines" expands, 130 to 149 items, live region announces), `U` toggle layout (keeps position), `C` opens the composer (textarea focused), `Ctrl/Cmd+Enter` posts, focus returns to the row. `Escape` in the composer, `J/K`, `N/P`, `V`, `Mod+F`, `.`, `Mod+B`, conflict-mode `1/2/3` were **not built or not tested: NOT MEASURED**.
- Inline comments anchored to lines: thread is the item right after its anchor row in unified and split, survives `U` toggles twice, works for the deleted side (`a:<line>`) and the added side (`b:<line>`); height measured by `ResizeObserver` and cached, offsets exact (0 px error). Range selection comments are not built.
- F26 isolation: instrumented `window.addEventListener`, `document.addEventListener` and `document.body` during mount, layout switch and destroy: **0 window or document listeners, 0 `document.body` accesses**. Key handling is a `keydown` listener on the viewer element inside the shadow root.
- Bidi and zero-width characters are replaced by visible `<U+XXXX>` markers; all text is set through text nodes (no `innerHTML`). The marker code is exercised only through the constructor path; there is no dedicated test fixture (NOT MEASURED).

### Memory (Chromium only, CDP `HeapProfiler.collectGarbage` x3 then `Performance.getMetrics`; `results/memory-chromium.json`)
Main-thread JS heap: baseline 1.17 MB; with 20,000-row unified diff mounted 4.27 MB (+3.1 MB); split 4.35 MB; after destroy 1.38 MB. 50 mount and destroy cycles with a thread: heap 1.43 MB at the end, DOM nodes 15 = 15, listeners 14 = 14 (no leak). F29 limit 60 MB: PASS in Chromium. **Worker heap not measured, Firefox and WebKit memory NOT MEASURED** (no API); the one-file test is not the 100-file F29 scenario.

## 6. Highlighting cost (informational; not an H gate, F29 9.4 targets: <= 40 ms cached, <= 120 ms cold per viewport)
Real JavaScript source (the `diff` package), 100-line chunks, fresh Blob worker per run, N = 10 workers for cold (init + first 100 lines, p50 / p95), 100 warm chunks (p50 / p95), whole 5,000 lines (p50). `results/highlight-cost.json`; worker bundle gzip: highlight.js core + javascript 10.6 KB, Lezer javascript 47.2 KB, Shiki (JS regex engine, javascript grammar, one theme) 71.8 KB.

| Browser | Highlighter | cold ms | warm 100 lines ms | 5,000 lines ms |
|---|---|---|---|---|
| Chromium | Shiki | 113 / 199 | 6.1 / 125 | 708 |
| Chromium | highlight.js | 12 / 14 | 1.1 / 2.2 | 37 |
| Chromium | Lezer | 12 / 14 | 1.2 / 1.8 | 37 |
| Firefox | Shiki | 169 / 339 | 9 / 139 | 814 |
| Firefox | highlight.js | 17 / 19 | 1 / 3 | 53 |
| Firefox | Lezer | 20 / 21 | 2 / 3 | 55 |
| WebKit | Shiki | **1,522 / 1,887** | 7 / 742 | 314 |
| WebKit | highlight.js | 11 / 12 | 1 / 3 | 45 |
| WebKit | Lezer | 13 / 15 | 1 / 2 | 26 |

The F29 choice (Shiki, JS engine) misses the cold target (120 ms) at p95 in Chromium and Firefox and by 12x in WebKit, and its warm p95 spikes (new grammar rules compile lazily). The highlight.js figure is the time to produce an HTML string; converting it to token arrays for text-node rendering is extra (not measured). Lezer gives token ranges directly. Not tested: other languages, TextMate theme fidelity, per-language size (F29 says <= 60 KB gz each).

## 7. Deviations from the brief
1. The viewer sketch is vanilla JS, not React (the production viewer is a React 19 component; React is in the shared chunk, so the size excludes the React wrapper, which I estimate at under 1 KB, UNVERIFIED).
2. The sketch covers the F29 9.4 code viewer core; the 5.36 richtext/config renderers, conflict mode, find, sticky file headers, `DiffFileTree` and markdown composer are not built (see 3 H5 warning).
3. "60 fps" is not defined in the brief; I used the pass rule in H3. Headless browsers, M1 Pro, no CPU throttling.
4. JSON diff sorts keys by default (assumption, so key reorder is not a change; fixture J7). If the owner wants order-sensitive diffs, change one flag.
5. Own and dmp-es word diffs use my tokenizer (words, whitespace, punctuation, Unicode letters); jsdiff uses its own `diffWordsWithSpace`; counts in fixtures happen to agree.
6. Pierre: tested with the worker pool disabled and default options; Monaco and react-diff-view: size only because H5 fails by 1.2x to 45x.
7. `@sanity/diff-match-patch` not built (equivalent algorithm). Original `diff-match-patch` excluded by H6.
8. Memory, long tasks: Chromium only. Screen reader testing not done.
9. Spike code ran from `spikes-work/SL3/` (the brief says `spikes-code/`; README common rule 8 differs from HANDOFF, I followed the task instruction).

## 8. Doc changes required (not applied; integrator to apply)
1. **design-system 5.36 Engine row**: replace "a maintained diff package such as `diff`, adopted after the one-day spike" with "`diff` (jsdiff 9.x, BSD-3-Clause) in the `diff` worker; `lines` and `words` are the only engine primitives; every call passes `maxEditLength` (default 2000) or `timeout` (200 ms) and falls back to replace-whole-block when it returns `undefined`; the own Myers sketch is the documented fallback". The `richtext` and `config` text stays.
2. **design-system 5.36 ARIA row**: change "each change group `role="group"`" to `role="rowgroup"` inside `role="table"` (axe critical failure otherwise). Add the verified keyboard additions only if wanted (`Alt+Down/Up` and `]`/`[` pass).
3. **design-system 5.37 `CodeDiffView` row and F29 9.4**: replace "Library decision after spike SL3 (N11)" with "own viewer (vanilla core, React shell), engine = 5.36 `diff` worker; no library passes the 15 KB lazy budget (CodeMirror merge 84.5 KB gz, `@pierre/diffs` 78.7 KB, Monaco 683 KB, react-diff-view 17.4 KB gz without engine)". Add the measured baseline (20,000 rows, p95 frame <= 18 ms WebKit/Chromium, render <= 3 ms, 111 DOM rows).
4. **F29 9.4 Highlighting row**: Shiki cold start is 1.5 s p50 in WebKit and 113 to 169 ms (p50) in Chromium and Firefox with the JS engine; the 120 ms cold target is not met. Change to "Lezer or highlight.js-core by default; Shiki only with a measured fix (precompiled regexes or worker warm-up at idle)", or add a follow-up spike SL3b. Language sizes in this row (<= 60 KB gz) are unverified.
5. **design-system 7.5 lazy chunk map**: `diff` row: record **9.4 KB gz measured (engine 4.6 + viewer sketch 4.8)**, keep the budget at 15 KB (the earlier "6 KB" row was the text-only 5.36 viewer; 3.4 KB measured in S5 was a stub). Add a separate `highlight` chunk row (10.6 to 47 KB gz depending on choice, not in the diff chunk). Note the open risk that the finished viewer must stay <= 15 KB.
6. **F29 work units**: do **not** reduce F29-U31 (L). Optional: reduce the engine sub-task of the Diff viewer feature unit by 0.25 to 0.5 d. Add acceptance bullets to U31 and the 5.36 unit: fixtures F1 to F20 of `spikes-work/SL3/fixtures/fixtures.mjs` as a test, `maxEditLength` guard test (5,000-line total rewrite returns in < 300 ms), `rowgroup` ARIA axe test, "0 window/document listeners" test.
7. **docs/spikes/SL3-diff-library.md section 6** (brief) "Doc changes if GO" and **README go/no-go table** (owned by others): jsdiff GO (engine only), own viewer retained, libraries NO-GO. The saving booked is about 0.5 d, not 1 d.
8. **DECISIONS-ANSWERED.md batch 12 N11 note** (optional): "Diff: jsdiff for the engine adopted (SL3 GO); viewer stays own code because no maintained viewer fits 15 KB".
9. **F26 chunk rules**: nothing to change; the worker must be created from a Blob URL (verified in all three engines), and the spike confirmed no `document.body` access and no window/document listeners.

## 9. How to reproduce
```
cd spikes-work/SL3 && npm install && npx vite build
node tests/fixtures.mjs               # H2
PORT=5360 node tests/h1.mjs ; node tests/h1b.mjs ; PORT=5361 node tests/h3.mjs ; PORT=5362 node tests/h4.mjs
node tests/mem.mjs ; PORT=5349 node tests/hl.mjs ; node tests/ext.mjs
node size/size.mjs ; node size/lazy.mjs
```
