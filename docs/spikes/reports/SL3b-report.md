# SL3b report: Shiki cold-start fix (follow-up to SL3 section 6)

Run Nov 20 2026, one session, local only (no AWS, no cost, no secrets, no commits, no production code). Code and raw data: `spikes-work/SL3b/` (`results/*.json`, `README.md`). Reuses the SL3 method (Blob-URL workers, open page, Playwright 1.65.1: Chromium 159.0.8154.6, Firefox 159.0, WebKit 27.2, headless, Apple M1 Pro, no CPU throttling).
Method: **fresh Blob worker per run**; N = 20 measured runs per cell after 3 discarded warm-up workers; p50 / p95 / p99 in ms (with N = 20, p95 and p99 are the 19th and 20th sorted values, so they are close to the max). "Cold" = from `new Worker(blobUrl)` to the reply of the first 100-line viewport (boot + init + grammar load + tokenise + postMessage). The worker script is read from the page before timing, so network fetch of the chunk is **not** in any number. Viewports are random 100-line windows of real files (corpus below), the same seed sequence for every variant.

## 1. Verdict

**GO, with a different fix than the brief expected.** Keep Shiki, but:
- do **not** use precompiled regexes (`@shikijs/langs-precompiled`): they make WebKit worse (TypeScript 1,675 ms) and change TS, Python, SQL and Markdown output (section 4b);
- the actual WebKit cause is the regex `v` flag (ES2024) that the JS engine emits by default. `createJavaScriptRegexEngine({ target: 'ES2018' })` takes WebKit TypeScript cold from **1,484 ms to 115 ms p50 (129 p95)**, with byte-identical tokens on 7,000 test lines.

| Question | Answer |
|---|---|
| Meets <= 120 ms cold per viewport in WebKit? | **Yes at p50 for all seven languages** (50 to 115 ms); p95 is 129 ms for TypeScript only (others <= 108). With the idle warm-up the first real viewport is **22 ms p50 / 41 p95** (TS). |
| Chromium | cold TS 112 / 132; Go 102 / 122; others <= 62 / 66 (p95). With warm-up TS 27 / 40. |
| Firefox | **cold TS 343 / 410 and Go 163 / 182 miss** even with the fix (this is the real fix for WebKit, not for Firefox). With warm-up TS 62 / 99 passes; if the diff arrives while the warm-up still runs (race) TS waits 314 / 393. Plain text covers the gap. |
| Chunk size (gz) | shared core **56.2 KB** (shiki core + JS engine + oniguruma-to-es + 2 themes) + grammar: TS **15.3**, Go 4.9, Python 8.8, JSON 0.8, YAML 2.2, SQL 7.3, Markdown 5.5. So **71.5 KB gz for a TypeScript first highlight**, 56.9 KB for JSON. Each grammar is far under the F29 "<= 60 KB gz each" row; the core is what costs. |

Recommended exact config (section 7). Condition: F29 must state the cold target as "p50 <= 120 ms cold in WebKit and Chromium; with idle warm-up p95 <= 120 ms in all three; Firefox TS and Go cold may exceed 120 ms and show plain text first". If the owner wants cold <= 120 ms p95 in all three without warm-up, only the highlight.js-core fallback (12 to 21 ms) passes; Shiki does not.

## 2. Versions, licences, sources (VERIFIED = fetched or read from installed packages this session)

| Item | Version | Licence | Source |
|---|---|---|---|
| shiki | 4.6.0 (npm modified 2026-11-02) | MIT | `npm view` and installed `package.json` (VERIFIED) |
| @shikijs/langs-precompiled | 4.6.0, "Experimental", "Requires ES2024+", README lists no unsupported languages (VERIFIED) | MIT | `npm view` (VERIFIED); repo github.com/shikijs/shiki (not fetched) |
| @shikijs/engine-javascript | 4.6.0, exports `.` and `./raw` | MIT | installed (VERIFIED) |
| oniguruma-to-es | 4.3.6 (npm modified 2026-04-19) | MIT | installed (VERIFIED) |
| highlight.js | 11.12.0 | BSD-3-Clause | installed (VERIFIED) |
| @lezer/highlight 1.2.5, @lezer/javascript 1.5.6, @lezer/yaml 1.0.4 | | MIT | installed (VERIFIED) |
| Shiki docs or issue tracker | not fetched this session | | UNVERIFIED (I did not read the Shiki docs on `target`; behaviour was found by reading the installed source and measuring) |

`@shikijs/langs-precompiled` is the "precompiled" option in 4.6.0: grammars as JS with regex literals (`/.../dgv`, `EmulatedRegExp` from oniguruma-to-es), used with `createJavaScriptRawEngine` from `@shikijs/engine-javascript/raw`.

## 3. Corpus (real files, local)
TypeScript: Vite `.d.ts` files (4,371 lines); Go: `net/http/server.go` (4,292); Python: `shutil.py` (1,519); JSON: `package-lock.json` (1,939); YAML: this repo's yaml and CI files plus the S5 lockfile head (19,720); SQL: Prisma migration files found on disk (215); Markdown: READMEs (821). Lines 0 to 99 are reserved for warm-up dummies, measured viewports come from line 100 on. Where the warm-up dummy and the viewport come from the same file the warm-up is somewhat favourable (same file style); a real dummy snippet would be hand-written per language.

## 4. Results

### 4a. (a) baseline, (b) precompiled, (d) per-language lazy, cold, 100-line viewport (total ms p50 / p95 / p99, N = 20; `results/cold.json`)
`base` = current JS engine, grammar bundled in the worker. `pre` = precompiled grammar + raw engine, bundled. `lazy-*` = worker core without grammar, grammar imported as ES module by absolute URL from inside the Blob worker (dynamic `import()` works in classic Blob workers in all three engines, 0 errors).

TypeScript:

| Engine | base | pre | lazy-base | lazy-pre | highlight.js-core | Lezer |
|---|---|---|---|---|---|---|
| Chromium | 114 / 133 / 133 | 85 / 136 / 136 | 135 / 162 / 162 | 91 / 120 / 120 | 12 / 14 / 14 | 13 / 15 / 15 |
| Firefox | 423 / 711 / 711 | 339 / 423 / 423 | 395 / 497 / 497 | 289 / 394 / 394 | 18 / 21 / 21 | 21 / 27 / 27 |
| WebKit | **1,484 / 1,673 / 1,673** | **1,675 / 1,800 / 1,800** | 1,433 / 1,648 / 1,648 | 1,646 / 1,786 / 1,786 | 10 / 12 / 12 | 13 / 15 / 15 |

Other languages, `base` p50 / p95 (full table in `cold.json`; `pre` and `lazy` columns there too): Chromium Go 83 / 101, Python 43 / 46, JSON 27 / 38, YAML 29 / 33, SQL 61 / 64, MD 39 / 54. Firefox Go 148 / 276, Python 89 / 107, JSON 30 / 33, YAML 47 / 54, SQL 105 / 110, MD 60 / 68. WebKit Go 120 / 126, Python 83 / 89, JSON 50 / 61, YAML 97 / 103, SQL 90 / 94, MD 77 / 95.

Where the time goes (`results/boot.json`, boot = worker start to a ping reply, WebKit): `base` TS boot 42 ms + tokenise 1,480 ms; `pre` TS boot **851 ms** (parsing hundreds of `v`-flag regex literals) + tokenise 859 ms. Chromium TS `base`: boot 11, tokenise 114. Init (`createHighlighterCore` with the grammar) is 1 to 3 ms in every engine: the cost is the **first tokenise**, when Shiki compiles each scope's regexes. Second viewport in the same worker: Chromium 13 ms, Firefox 69, WebKit 20 (TS).

### 4b. (b) precompiled: reject
- Faster in Chromium (about 25 %) and Firefox (about 20 %), **slower in WebKit** for TS (1,675 vs 1,484; the `v`-flag literals cost 851 ms at script parse) and `lazy-pre` the same.
- Output is **not identical** to the default engine on the 1,000-line samples for TypeScript, Python, SQL and Markdown (identical for Go, JSON, YAML) (`results/equivalence.json`, `tests/equiv.mjs`). I did not diff which tokens differ.
- One Go chunk of 20 (the same chunk in each engine) ran **28.2 s in Chromium, 25.6 s in Firefox, 1.5 s in WebKit** with `pre` (catastrophic regex behaviour; not seen with `base` or `lazy-pre` on that chunk; cause not investigated).
- Requires ES2024 (README). Not recommended as shipped (it is marked Experimental).

### 4c. The fix: ES2018 target (`results/exp-es2018.json`, `tests/exp.mjs`)
`createJavaScriptRegexEngine({ target: 'ES2018' })`; same grammars, same API. Tokens identical to the default engine on 1,000 lines each of all 7 languages (`equivalence.json`). Cold, 100 lines, p50 / p95 / p99, grammar bundled; lazy in brackets p50 / p95:

| Language | Chromium | Firefox | WebKit |
|---|---|---|---|
| TypeScript | 115 / 136 / 136 (lazy 122 / 160) | 343 / 410 / 410 (339 / 429) | **115 / 129 / 129** (117 / 133) |
| Go | 102 / 122 / 122 (104 / 125) | 163 / 182 / 182 (156 / 194) | 79 / 108 / 108 (82 / 88) |
| Python | 44 / 46 (46 / 48) | 77 / 88 (81 / 93) | 66 / 68 (69 / 70) |
| JSON | 16 / 17 (18 / 19) | 28 / 29 (30 / 31) | 50 / 55 (50 / 52) |
| YAML | 24 / 26 (24 / 27) | 42 / 60 (42 / 45) | 55 / 59 (56 / 59) |
| SQL | 60 / 63 (62 / 66) | 102 / 119 (103 / 106) | 92 / 94 (95 / 100) |
| Markdown | 36 / 38 (37 / 40) | 57 / 61 (59 / 65) | 64 / 66 (65 / 70) |

Other TS variants (cold p50 / p95): `es2018-forgiving` 117 / 136 WebKit (no change); **ES2018 plus ASCII-only `[:alpha:]` / `[:alnum:]` / `[:digit:]` (grammar rewrite, experiment only)** 100 / 125 WebKit, 86 / 106 Chromium, 214 / 273 Firefox. This changes behaviour for non-ASCII identifiers; it is not recommended, only shows that Unicode classes are part of the remaining cost. Two themes (`codeToTokensWithThemes`, light and dark) cold TS: 118 / 142 WebKit, 112 / 131 Chromium, 339 / 426 Firefox (about +3 ms vs one theme). Viewport size TS (WebKit / Chromium / Firefox cold p50): 45 lines 111 / 106 / 273; 100 lines 115 / 112 / 322; 135 lines 117 / 112 / 325 (the cost is regex compile, not line count).

Why target matters: the default engine emits regexes with the ES2024 `v` flag and `\p{...}` sets plus emulated lookbehind (TS grammar: 632 lookbehinds). JavaScriptCore compiles those about 12x slower than the ES2018 form (my inference from the timings; the engine source for `target` was not read in docs, UNVERIFIED).

### 4d. (c) idle warm-up worker (Blob URL), ES2018 engine (`results/exp-es2018.json`)
Worker created from a Blob URL, loads grammar and tokenises a dummy snippet, then a real viewport 100 ms later. Dummy size matters: first real viewport, TS, p50 / p95:

| Dummy | WebKit | Chromium | Firefox |
|---|---|---|---|
| 3 lines | 42 / 69 | 59 / 76 | 209 / 310 |
| 40 lines | 18 / 33 | 27 / 46 | 86 / 118 |
| 90 lines | **22 / 41** | **28 / 40** | **62 / 99** |

Warm-up worker time (worker busy, not the main thread), 40 lines: WebKit TS 111 ms, Chromium 99, Firefox 274; 90 lines: 117 / 104 / 293. Other languages with 40-line dummy first real viewport p95: Go 22 / 59 / 73 (WebKit / Chromium / Firefox), Python 8 / 9 / 25, JSON 3 / 5 / 8, YAML 7 / 8 / 10, SQL 6 / 4 / 8, Markdown 6 / 7 / 13.
Race (diff arrives 20 ms after the warm-up starts; request waits behind the dummy), TS, p50 / p95: WebKit 100 / 124, Chromium 95 / 112, Firefox **314 / 393**. So warm-up only helps when it started well before the first diff; the plain-text fallback covers the race.
Same measurement with the baseline engine (`results/rest.json`): WebKit TS warm-up costs 1,386 ms (the first real viewport then 300 / 485), so warm-up alone does not fix WebKit; the target change does.

### 4e. (d) per-language grammar size (gz level 9, `results/sizes.json`, `sizes-es2018.json`)
| Language | grammar chunk raw KB | **gz KB** | + core 56.15 KB gz = |
|---|---|---|---|
| TypeScript | 176.8 | **15.32** | 71.5 |
| Go | 45.7 | 4.92 | 61.1 |
| Python | 68.3 | 8.82 | 65.0 |
| JSON | 2.8 | 0.75 | 56.9 |
| YAML | 10.3 | 2.20 | 58.4 |
| SQL | 23.1 | 7.28 | 63.4 |
| Markdown | 57.9 | 5.46 | 61.6 |
Core `shiki-lazy-es2018-core` (shiki core + JS engine incl. oniguruma-to-es + two themes at about 2.6 KB gz each): 183.7 KB raw, **56.15 KB gz**, 49.4 KB brotli. Precompiled core is smaller (37.6 KB gz, no oniguruma-to-es compiler) but the grammars are the same size, and it is rejected above. Embedded languages (for example JS inside Markdown fences or HTML) would add their own grammars: not measured. Comparison (grammar + engine, whole worker, gz): highlight.js core + TS 10.8 KB, Go 8.8, Python 9.5, JSON 8.5, YAML 8.9, SQL 10.5, Markdown 9.0; Lezer TS 46.9, Python 32.5, Go 27.9, JSON 18.0, YAML 21.6, Markdown 18.6 (no Lezer SQL parser installed: not measured).

### 4f. (e) cached path (memoised by `(language, blob sha, line)`; `results/rest.json`)
Main-thread `Map` lookup of 100 lines plus building the span DOM (`createElement` per token): **0.3 ms p50 / 0.5 p95 in Chromium, 1 / 2 Firefox, 1 / 1 WebKit** (TS, 304 tokens). To next paint (two `requestAnimationFrame`, so quantised to 2 frames: 33 ms at 60 Hz, 16 ms at 120 Hz Firefox): 33 / 34 Chromium, 16 / 21 Firefox, 33 / 34 WebKit. **Target 40 ms cached: PASS in all three** (the measured paint is frame-bound, the work is under 2 ms). Not measured: structured clone of tokens from the worker (small for 100 lines); LRU eviction; memory of the memo.

### 4g. (f) plain-text fallback while loading
Plain rows (100 `div`s with text nodes, 1 ms build in every engine, `plain_build_ms`), painted at the next two frames: **33 ms WebKit and Chromium, 16 ms Firefox** (frame-quantised) while a cold Shiki worker is starting concurrently. The main thread is not blocked by the cold worker: max `requestAnimationFrame` gap during cold start p50 17 to 18 ms in Chromium and WebKit (one 56 ms outlier in WebKit Markdown), 23 to 24 ms in Firefox (120 Hz display, so about 3 frames). Applying tokens afterwards (replace rows with spans, to paint) is another 1 to 2 frames. End-to-end highlighted paint (diff data to second paint), TS, ES2018 engine, p50 / p95: WebKit 150 / 168, Chromium 133 / 152, Firefox 350 / 437. So the user sees plain text at about 1 to 2 frames and coloured text 0.13 to 0.35 s later on the first file of a session, never blank.

### 4h. Fallbacks for comparison (cold 100 lines, total p50 / p95)
highlight.js core (with my span-to-token conversion included): 6 to 18 ms / <= 21 ms (all languages, all engines; one WebKit Go outlier 72). Lezer (token ranges directly): 9 to 21 ms / <= 38. Both pass 120 ms by a factor of 5 to 10 and are 10.8 KB (hljs TS) to 46.9 KB (Lezer TS) gz. Fidelity differs (hljs and Lezer give coarser colour classes, no TextMate theme); Lezer has no SQL and no YAML in the base set I installed (YAML was added, SQL not).

## 5. Gates against F29 9.4 (<= 40 ms cached, <= 120 ms cold per viewport)
| Gate | Shiki JS engine `target: 'ES2018'` + lazy grammar |
|---|---|
| cached <= 40 ms | PASS (lookup 0.3 to 1 ms; paint frame-bound) |
| cold <= 120 ms, WebKit | PASS p50 all languages; p95 129 TS (marginal) |
| cold <= 120 ms, Chromium | PASS p50; p95 TS 136, Go 122 (marginal fail) |
| cold <= 120 ms, Firefox | FAIL TS (343), Go (163); SQL 102 / 119 marginal; others pass |
| first real viewport after >= 90-line idle warm-up | PASS p95 in all three (41 / 40 / 99 ms TS) |
| plain text before highlight | PASS (1 ms build, paint in 1 to 2 frames) |

## 6. Deviations and limits
1. N = 20 per cell; p95 and p99 are near the max. Headless, M1 Pro, no CPU throttling, no low-end device (NOT MEASURED; a 4x slower CPU would push Chromium TS cold to about 450 ms and WebKit to 460 ms, estimate UNVERIFIED).
2. Worker script fetch and parse over a real network is not in the cold numbers; the 56 to 71 KB gz chunk adds its download time (about 0.1 to 0.4 s on a 2 Mbit/s link, estimate).
3. `rest.json` (warm-up, race, e2e, cached with baseline and precompiled) and `boot.json` were produced before I added a 20 s timeout to the harness `ask` (no effect on timings). The ES2018 results are in `exp-es2018.json`.
4. Warm-up dummy came from the same corpus file as the measured viewport (lines 10 to 100 vs 100+).
5. Different TextMate themes, embedded languages, very long lines (minified files) and grammar-specific pathological input were not tested. The Go precompiled outlier shows such cases exist; ES2018 runs had 0 outliers over the 140 cold runs per engine.
6. The new bundles use `@shikijs/core` plus `@shikijs/engine-javascript` directly; the `shiki/core` entry used in SL3 gave the same size.
7. The 60 KB gz per-grammar row in F29 is satisfied; the first-highlight chunk (core + grammar) is 57 to 72 KB gz and needs a budget line (section 8, item 3).

## 7. Recommended exact config
```
worker highlight.worker (Blob URL, classic script, lazy chunk)
  engine : createJavaScriptRegexEngine({ target: 'ES2018' })   // NOT the default target, NOT @shikijs/langs-precompiled
  core   : @shikijs/core createHighlighterCore + 2 themes (github-light, github-dark or the F29 theme pair)
  grammar: one lazy ES module per language (import() by absolute URL from the worker; shared origin), loaded on first use
  tokens : hl.codeToTokensBase(lines, { lang, theme }) per viewport + 2 screens; memoise by (lang, blobSha, lineNo) on the main thread
UI
  1. on first diff-capable route, at requestIdleCallback: create the worker and send a warm-up message
     (language = the repo's top language or the first file's language; dummy >= 90 representative lines per language, hand-written)
  2. when the diff arrives: render plain rows immediately (1 ms), then replace with tokens when the worker answers
  3. if the worker is still warming, queue the request; show plain text; never block
```

## 8. Doc changes required (not applied; integrator to apply)
1. **F29 9.4 Highlighting row (docs/features/F29-code-reviews.md, line about 1668)** and **design-system 5.37 `CodeDiffView`**: replace the SL3 warning sentence with: "Shiki (JS regex engine, `createJavaScriptRegexEngine({ target: 'ES2018' })`; not `@shikijs/langs-precompiled`, which is slower in WebKit and not output-identical) in the lazy `highlight.worker`; grammar chunks per language loaded on demand (TS 15.3, Go 4.9, Python 8.8, JSON 0.8, YAML 2.2, SQL 7.3, Markdown 5.5 KB gz; core 56.2 KB gz); an idle warm-up with a >= 90-line dummy; plain text first. Measured (SL3b): cold 100-line viewport WebKit TS 115 ms p50, Chromium 112, Firefox 343; first viewport after warm-up <= 41 ms p95 in WebKit and Chromium, 99 in Firefox; cached <= 2 ms plus paint." Keep "fallback: highlight.js core (10.8 KB gz TS, 12 to 21 ms cold) when the owner drops Shiki".
2. **F29 9.4 Performance targets row**: state "highlight latency for a viewport <= 40 ms (cached); <= 120 ms cold p50 in WebKit and Chromium, and p95 after the idle warm-up in all three; Firefox cold TypeScript and Go may take 160 to 410 ms behind plain text".
3. **design-system 7.5 lazy chunk map**: add a `highlight` row: worker core 56.2 KB gz + grammar chunks 0.8 to 15.3 KB gz each (total for a TypeScript first highlight 71.5 KB gz; 56.9 KB JSON). Not part of the 15 KB `diff` chunk.
4. **F29 work units**: add to the highlight unit (or U31): acceptance tests for `target: 'ES2018'` (a unit test that fails if the engine is created without it), a WebKit cold-start test (TS 100-line viewport <= 150 ms p95 in CI), the 90-line dummy snippets per language, the plain-text-first behaviour, and the equivalence test of ES2018 vs default output. Add an estimate for the idle warm-up scheduling (small, about 0.25 d, UNVERIFIED).
5. **SL3 report section 8 item 4** can be closed by this report (SL3b done): "Shiki is kept; fix = ES2018 target + idle warm-up + plain-text first".
6. **docs/spikes README go/no-go table (owned by others)**: add SL3b: GO, conditional (Firefox cold TS/Go above 120 ms without warm-up).
7. **Design-system browser support note**: the chosen engine target avoids ES2024 regex features, so no Safari 17 `v`-flag requirement for highlighting.

## 9. How to reproduce
```
cd spikes-work/SL3b && npm install && node build.mjs && node build2.mjs
PORT=5391 node tests/cold.mjs      # sections 4a, 4h
PORT=5392 node tests/boot.mjs      # boot split
PORT=5393 node tests/rest.mjs      # baseline and precompiled warm-up, race, cached, e2e
PORT=5396 node tests/exp.mjs       # ES2018 results, warm-up sizes, themes, viewport sizes
node tests/equiv.mjs               # token equivalence
```
