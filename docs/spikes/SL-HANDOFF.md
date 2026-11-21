# SL1-SL3 handoff (Nov 20, for the parent session)

Reports: `reports/SL1-report.md` (+ repeated-run addendum), `SL2-report.md` (+ real-pointer addendum), `SL3-report.md`, `SL3b-report.md`. Code: `spikes-work/SL1..SL3b`. Manual checks: `MANUAL-CHECKS.md` (NOT YET REPORTED by the owner). Nothing committed.

## Verdicts
| Spike | Verdict | Adopt | Size gz | Booked saving |
|---|---|---|---|---|
| SL1 DnD | NO-GO all libraries (dnd-kit rewrite 31.9 KB + document.body/doc listeners; Pragmatic no drag in open shadow root; SortableJS board drop off by one, autoscroll fails FF/WebKit) | own pointer-events engine | 1-2 KB | 0 |
| SL2 charts | GO-WITH-FALLBACK | d3-shape + d3-array + own scales (d3-scale rejected: 20.87 KB fails 20 KB gate); uPlot, Chart.js, ECharts, Plot, Lightweight Charts NO-GO | 12.2 KB | ~0.25 d, not booked |
| SL2 graph | NO-GO libs | own layered layout with cycle handling (dagre 536 ms p95 FF, elkjs EPL/GPL 436 KB) | 0.6 KB, 1.4 ms | 0 |
| SL3 diff | GO engine only | jsdiff 9.0.0 with maxEditLength guard + own viewer (CodeMirror merge 84.5, @pierre/diffs 78.7, Monaco 683, react-diff-view 17.4 KB, no engine) | 9.4 KB | ~0.5 d, not booked |
| SL3b Shiki | GO, conditional | Shiki with createJavaScriptRegexEngine({target:'ES2018'}), idle warm-up >= 90 lines, plain text first; precompiled grammars rejected | core 56.2 + grammar 0.8-15.3 | n/a |

N11's expected 4-6 unit-day saving was not realised. No work-unit size changed (1,116 units, 0 problems, critical path 22.0 d).

## Key numbers
- SL1 (N=10 repeated, 3 engines): own engine 10/10 in every cell; library verdicts unchanged; heap flat per drag.
- SL2 hover p95: Chromium <= 1.5 ms, Firefox 3.3 ms, WebKit <= 6 ms at 100k x 8 (gate 16); p99 max 11 ms. Resize and legend toggle are full remounts: 10-35 ms at 100k x 8, over one frame in Firefox (open: incremental update if needed).
- SL3: jsdiff worker p95 5-18 ms (gate 150), 20/20 fixtures, 60 fps at 20k rows, axe 0. A 90% rewrite takes 2-5 s unguarded.
- SL3b: WebKit cold TS highlight 1,484 -> 115 ms p50 (129 p95); Firefox cold TS 343, Go 163 ms (plain text first); cached <= 2 ms.

## Decisions taken this session (owner-approved, "do the best")
1. Chart palette final: `#6D86CD #E1760F #2AA775 #BA2B57 #266D8B #8525F2 #D31B0C #8A9099`; >= 3:1 on white and dark; simulated colour-blind dE (CIEDE2000) >= 12 (was 1.7). Supersedes N19 values. Tool: `tools/chart-palette/cvd.py`. Marker/dash/pattern redundancy stays mandatory.
2. JSON diff key order: `keyOrder: 'ignore'` default (sorted), `'respect'` option; arrays always ordered.
3. Keep Shiki (SL3b fix above).

## Docs patched
design-system 2.4, 4.4, 5.24, 5.35, 5.36 (rowgroup ARIA, keyOrder, maxEditLength), 5.37, 7.5 (charts, diff, highlight rows), D-ds-3/11/12/24; F26-U45; F29 9.4 + U31; DECISIONS-ANSWERED N11; MOCK-TODO 15; spikes README (SL1, SL2, SL3, SL3b rows), PATCH-LOG.

## Open
- Mock UI chart colours not yet changed (MOCK-TODO 15).
- Owner manual checks pending: iPhone 14 Plus touch (T1-T5, T7), VoiceOver on Mac Safari (drag and drop, chart, diff), colour filters. No pen, Android or Firefox device. Results go into `MANUAL-CHECKS.md` section 4, then patch the three reports.
- Limits: SL1 touch/pen on Firefox/WebKit synthetic; WebKit = Playwright build; no NVDA; Firefox/WebKit memory has no real heap numbers; 'newer chart options' (SL2 section 8) UNVERIFIED because web search failed (HTTP 402).
- Serve pages: static servers on 8101 (SL1), 8102 (SL2), 8103/8113 (SL3); now stopped. Safari caches stale index.html: serve with Cache-Control: no-store.
