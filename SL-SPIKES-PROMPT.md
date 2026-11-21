# Prompt for the SL1-SL3 library research and spike session

Paste everything below the line as the first message of a new OpenCode session started in `<DRAQEN_ROOT>`.

---

You are continuing the Draqen planning project (a self-hostable Linear/Jira-style tracker with a service desk, embedded as a Shadow DOM component). This session runs three one-day UI library spikes: SL1 drag and drop, SL2 charts (and graph layout), SL3 diff view. Everything is local. There is no AWS, no cost and no secrets. Do not commit and do not touch production code. Spike code goes in `spikes-work/SLn/` and reports in `docs/spikes/reports/SLn-report.md`.

## Read first, in this order
1. `HANDOFF.md` and `docs/PLAN-FOR-REVIEW.md` (state, stack, binding decisions).
2. `docs/spikes/README.md` ("Common rules") and the three briefs: `docs/spikes/SL1-dnd-library.md`, `SL2-charts-library.md`, `SL3-diff-library.md`.
3. `docs/design-system.md` (sections 5.35 charts, 5.24 graph, drag and drop, diff view, 2.4 palette, Shadow DOM rules), `docs/features/F26-ui-shell-sync-engine.md` (U45 reorder kit, lazy chunk map, 180 KB first-load budget), `docs/features/F23*` (dashboards, U21), `docs/features/F29*` (reviews and diffs), `docs/features/DECISIONS-ANSWERED.md` batch 12 (N11: adopt maintained libraries for lazy chunks if a spike shows no Shadow DOM or budget failure).
4. The existing harness `spikes-work/S3` (Shadow DOM) and `spikes-work/S5` (`size.mjs` gzip script).

## Task
For each spike, research candidates first, then test them against the brief's gates. Search the web for current options (today is in 2026): do not rely on memory. Mark every claim about a library (version, licence, size, last release, stars, maintenance) as VERIFIED only if you fetched it from the package registry or repository in this session, otherwise UNVERIFIED.

Candidate directions (not a closed list, add better ones you find):
- **SL1 drag and drop:** dnd-kit (and its newer rewrite), Pragmatic drag and drop (Atlassian), Neodrag, SortableJS, native HTML5 DnD with a thin helper, own pointer-events engine (current spec). Needs: Shadow DOM, touch and pen, keyboard reordering, screen reader announcements, virtualised lists and boards (10,000 rows), auto-scroll, multi-select drag, no window key listeners, small size.
- **SL2 charts:** what is fastest and most modern: uPlot, d3 modules (scale, shape, array) with canvas, visx, Observable Plot, ECharts (tree-shaken), Apache Arrow plus canvas, Chart.js, Lightweight Charts, WebGL options (regl, deck.gl, Perspective, Chart GPU). Needs: line, area, stacked bar, donut, sparkline, heatmap, burndown and cumulative flow; 5,000 to 100,000 points with p95 hover < 16 ms; canvas or WebGL fallback with LTTB downsampling; keyboard navigation, "Show as table", colour-blind safe palette; lazy chunk <= 20 KB gz for the dashboard set; graph layout for 500 nodes in a worker (dagre, elkjs, d3-force, d3-sankey, cytoscape, sigma). Also report any newer modern chart options that would let us offer faster or richer charts than the current plan, with trade-offs.
- **SL3 diff view:** diff (jsdiff), diff-match-patch, `@pierre/diffs` or similar newer diff renderers, CodeMirror merge view, Monaco diff (too big?), react-diff-view, unified and split views, syntax highlighting (Shiki, highlight.js, Lezer), word-level diff, virtualised large files (10,000 lines), inline comments anchored to lines, keyboard navigation. Code diffs are never persisted locally (F29, browser-database.md).

## Method
1. Shortlist 3 to 5 candidates per spike from fresh research. Record version, licence (permissive only: MIT, ISC, BSD, Apache-2.0), last release date, open issues, maintainer health (all with a source URL).
2. Build the harness inside an open shadow root and run it in Chromium, Firefox and WebKit with Playwright. Reuse S3.
3. Run each brief's hypotheses (H1..H7). Measure with real numbers: gzip size with `size.mjs`, render and hover latency, memory, touch and keyboard behaviour, axe results.
4. Compare against our own implementation sketch (the current spec) and give a GO or NO-GO per candidate using each brief's decision rule. A partial pass is a NO-GO unless the owner accepts a waiver.
5. Write `docs/spikes/reports/SL1-report.md`, `SL2-report.md`, `SL3-report.md` and add the verdicts to the go/no-go table in `docs/spikes/README.md`.
6. If GO: patch the docs listed in each brief's section 6 (design-system, feature docs, F26 U45, lazy chunk map, work-unit sizes), then run `python3 tools/work-units/build.py` and `python3 catalogs/tools/merge.py` in `docs/` and `npm run hub:sync` in `draqen-mock-ui`. Append `docs/spikes/PATCH-LOG.md`.
7. Finish with a one-page recommendation: what to adopt, what to keep own, what new modern chart options are worth a follow-up spike.

## Rules
- Docs and spikes only until the owner approves the build. No commits. No secrets in files or chat.
- Never write outside `draqen/` except package caches.
- Mark unverified facts. Do not use em dashes in AWS resource names (no AWS here anyway).
- Use subagents for the three spikes in parallel (one per spike) and keep this session's context small. Do not compact the session automatically.
- Report back in under 150 words per spike: winner, size, key numbers, GO or NO-GO, doc patches.
