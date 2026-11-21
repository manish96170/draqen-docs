# SL3b: Shiki cold start in the highlight worker (follow-up to SL3; RUN Nov 20: GO, conditional, see `reports/SL3b-report.md`)

Created Nov 20 from `spikes/reports/SL3-report.md` section 6. Status: **run Nov 20, GO conditional** (ES2018 regex target, idle warm-up, plain text first); F29 keeps Shiki (D-F29-8). The text below is the original brief.

## 1. Question
Can Shiki (JS regex engine, one theme, one grammar) meet the F29 9.4 highlighting targets (cold <= 120 ms per viewport, warm <= 40 ms) in Chromium, Firefox and WebKit, with a measured fix? SL3 measured the unfixed baseline: cold p50 / p95 113 / 199 ms (Chromium), 169 / 339 ms (Firefox), **1,522 / 1,887 ms (WebKit)**; warm 100-line p95 125 to 742 ms from lazy grammar rule compilation; worker bundle 71.8 KB gz against 10.6 KB (highlight.js) and 47.2 KB (Lezer).

## 2. Hypotheses and gates
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Precompiled or pre-warmed regexes (grammar compiled at build time, or a warm-up pass on a fixed snippet when the worker idles) bring cold start under target | cold p95 <= 120 ms in all three engines, N = 10 fresh Blob workers each |
| H2 | Warm chunks no longer spike | 100-line chunk p95 <= 40 ms, 100 chunks |
| H3 | Whole 5,000 lines | p50 <= 300 ms, no main-thread long task (worker only) |
| H4 | Size | worker + one grammar + one theme <= 60 KB gz (F29 9.4 per-language limit) |
| H5 | Fidelity gain justifies the cost | listed: TextMate theme parity for 8 themes, tokens differing from Lezer on 5 sample files in TypeScript, Python, Go (informational) |

## 3. Method
1. Reuse `spikes-work/SL3/` (`tests/hl.mjs`, Blob worker, same JavaScript source of the `diff` package). Add TypeScript, Python and Go samples.
2. Variants: (a) baseline JS engine; (b) `createJavaScriptRegexEngine` with precompiled grammar output; (c) warm-up on worker start (tokenise a 20-line fixed snippet before the first request, measure time to first token for a request arriving at once and after 500 ms); (d) `shiki/core` with fine-grained imports to cut size.
3. Run in Chromium, Firefox and WebKit headless on the same machine class as SL3 (Apple M1 Pro), N = 10 cold and 100 warm chunks.

## 4. Decision rule
All of H1 to H4 pass in all three engines: Shiki may replace the default in F29-U32 (D-F29-8 back to (a) with the fix recorded). Any fail: Lezer or highlight.js-core stays default and Shiki stays optional behind the `highlight/` interface. Owner is asked only if the fidelity gain (H5) is large and the cost is a waived target.

## 5. Not covered
Languages beyond the four samples, structural (tree-sitter WASM) highlighting, real-device WebKit/Safari timing.
