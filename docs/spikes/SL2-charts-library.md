# SL2: Chart building blocks (d3 modules or a chart package) in the Shadow DOM (1 day, UI library spike; brief only, not run)

Created Nov 20 from owner decision N11 (`features/DECISIONS-ANSWERED.md` batch 12): adopt maintained libraries for the lazy chunks (charts and graph layout) after a one-day spike shows no Shadow DOM or budget failure. Read `README.md` "Common rules" first. Local only, no AWS, no cost. Code goes under `spikes-work/SL2/` (new), report to `reports/SL2-report.md`.

## 1. Goal
Decide, with measurements, whether d3-scale, d3-shape, d3-array (and d3-sankey or dagre-style layout for the graph, 5.24) versus a maintained chart package (visx-style or uPlot) for time series replaces the own implementation specified in design-system 5.35 (Charts primitives), 5.24 (Graph), F23-U21. Keep the own implementation as the fallback if any gate fails.

## 2. Why it matters
The 180 KB first-load budget justifies owning code that ships in the first load (router, `idb` wrapper). It does not justify owning lazy chunks. Adopting a maintained library removes about 1 to 2 of the 4 to 6 unit-days the review estimated across the F26 reorder kit (U45) and the chart, graph and diff feature units, and removes a correctness surface. The saving is only booked after the spike passes.

## 3. Hypotheses and gates
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Line, area, bar (stacked), donut and sparkline render from the library pieces in an open shadow root | scenario passes in three engines |
| H2 | Tooltip, crosshair and focusable plot with keyboard navigation and "Show as table" | WCAG checks pass (axe), no per-move React render |
| H3 | 5,000 points time series pan and hover | hover latency p95 < 16 ms; > 5,000 marks switch to canvas or downsampling (LTTB) as specified |
| H4 | Graph layout of 500 nodes (dependency graph) off the main thread | layout < 500 ms in a worker; layout package licence and size recorded |
| H5 | Imports are tree-shaken (modules, not whole d3) | lazy chunk <= 20 KB gz for the dashboard set; not in first load |
| H6 | Colour, marker shape and dash redundancy from the palette (2.4) works with the library API | all 8 series distinguishable without colour |
| H7 | Licence, maintenance, SSR-free (no `document` use at import) | permissive licence, release in the last 12 months |

## 4. Method
1. Build a minimal harness page inside an open shadow root in Chromium, Firefox and WebKit (reuse the S3 harness: `spikes-work/S3`).
2. Implement the reference scenario of design-system 5.35 (Charts primitives), 5.24 (Graph), F23-U21 with the library and with the own approach (or its sketch); measure size with the S5 `size.mjs` script (gzip, static graph must stay out of the first-load entry).
3. Run the checks of the gate table; record versions, licence (must be permissive: MIT, ISC, BSD or Apache-2.0), last release date and open-issue count.
4. Check the F26 rules: no `document.body` access, no window key listeners, everything inside the shadow root and `.dq-root`; a11y check with axe.

## 5. Decision rule
GO (adopt) only if H1 to H7 all pass. Otherwise NO-GO for that library: keep the own implementation and record the failing gate. A partial result (works but over the size limit) is a NO-GO unless the size waiver is accepted by the owner.

## 6. Doc changes if GO
design-system 5.35 and 5.24, D-ds-11 and D-ds-12, F23-U21, F08 graph unit, 7.5 lazy chunk map. Then reduce the sizes of the affected units in the feature docs and rerun `tools/work-units/build.py`.

## 7. Report
`reports/SL2-report.md`: versions, sizes, results per gate, GO/NO-GO, doc patches. Add the verdict to the go/no-go table in `README.md`.
