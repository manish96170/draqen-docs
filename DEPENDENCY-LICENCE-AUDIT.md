# Dependency licence audit (Nov 24, 2026)

Context: Draqen uses a strict proprietary licence (see LICENSE in each repo). Copyleft dependencies could undermine that. Per-repo detail: `THIRD-PARTY-NOTICES.md`. Not legal advice.

## Totals

| Repo | Packages (incl. transitive) | Runtime | Dev/tooling |
|---|---|---|---|
| draqen-api (Go) | 27 modules in graph | 7 in binary | 20 test/tool/graph-only |
| draqen-ui (npm, no lockfile: resolved fresh) | 793 | 15 (MIT) | 778 |
| draqen-mock-ui (npm) | 830 | 192 | 638 |

## Classification

- STRONG or network copyleft (GPL, AGPL, SSPL, BUSL, CC-BY-SA, Elastic) as the only option: **none found**.
- **FLAG: elkjs 0.12.1, EPL-2.0 OR GPL-3.0-or-later**, draqen-mock-ui runtime. Pulled in by `mermaid` 12.3.0 and shipped as a lazy chunk (`dist/catalog/assets/elk-*.js`). The EPL-2.0 option is weak (file-level) copyleft: it can be used unmodified if the EPL notice and source availability for elkjs are honoured. This is not a clean fit with "no redistribution"; the owner should either accept the EPL option, or exclude ELK layouts from mermaid / drop mermaid in the mock. SL2 already rejected elkjs as a design-system candidate; the mock includes it only indirectly. The real draqen-ui does not include it.
- Weak copyleft, dev only: axe-core 4.14.1 (MPL-2.0, ui and mock), lightningcss and 12 platform binaries 1.33.0 (MPL-2.0, mock dev). Not shipped; MPL is file-level.
- Dual licence, permissive option: dompurify 3.4.18 (MPL-2.0 OR Apache-2.0, mock runtime): use under Apache-2.0.
- Attribution/other: caniuse-lite (CC-BY-4.0, dev data, attribution), argparse (Python-2.0, dev), BlueOak-1.0.0 (dev), CC0, Unlicense (robust-predicates, mock runtime, public domain), 0BSD.
- UNKNOWN field: `khroma` 2.1.0 (mock runtime; its `license` file is MIT, fine); `only` 0.0.2 (dev, no licence field, upstream says MIT; verify).
- Go: all permissive (MIT, BSD-2/3, ISC, Apache-2.0); none copyleft. Some non-binary module licences are from upstream knowledge, not read from cache.

## Docs-referenced candidates (spikes SL1 to SL3b)

- elkjs: EPL-2.0 OR GPL-3.0-or-later, flagged (SL2 NO-GO; see above).
- dagre, cytoscape, uPlot, Chart.js, sigma (MIT), ECharts, Lightweight Charts (Apache-2.0), d3 (ISC), d3-sankey (BSD-3), jsdiff `diff` (BSD-3), Shiki, highlight.js (BSD-3): permissive per the reports. No other copyleft candidate found in SL*-report.md.

## Owner decisions

1. elkjs: accept EPL-2.0 option, or remove it from the mock's mermaid bundle.
2. Add the licensing contact and governing law to LICENSE; lawyer review before going public.
3. Add a package-lock.json to draqen-ui (none exists) so the audit is reproducible; consider adding `UNLICENSED` / `SEE LICENSE IN LICENSE` in package.json files and `go-licenses` in CI.
