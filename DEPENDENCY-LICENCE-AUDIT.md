# Dependency licence audit (re-audit Dec 5, 2026)

Context: Draqen uses a strict proprietary licence (DRAFT, see LICENSE in each repo) and distributes binaries and a browser bundle. Copyleft dependencies could undermine that. Per-repo detail with every package and version: `THIRD-PARTY-NOTICES.md` in each repo. Not legal advice. Supersedes the Nov 24, 2026 audit.

## Audited commits

| Repo | Commit | Source of the dependency set |
|---|---|---|
| draqen-api | 473e66c9 | `go.mod`/`go.sum`; `go list -deps ./...`, `go list -deps -test ./...`, `go list -m all`; licence text read from each module's LICENSE in the module cache |
| draqen-ui | baadc5ac | no lockfile in the repo; lockfile generated on Dec 5, 2026 with `npm install --package-lock-only` (versions drift per resolution); licences from lockfile `license` fields (registry metadata) |
| draqen-mock-ui | 5449a713 | `package-lock.json`; same field source; `khroma` and `only` read by hand |

## Totals

| Repo | Distinct entries | Shipped / runtime | Dev, test or graph only |
|---|---|---|---|
| draqen-api (Go) | 32 modules in `go list -m all` | 12 compiled (all `./...` packages; test builds add none) | 20 |
| draqen-ui (npm) | 768 | 15 (all MIT) | 753 |
| draqen-mock-ui (npm) | 844 | 219 (lockfile `dev` flag false; includes build tools that runtime packages list as dependencies or optional peers, for example esbuild 0.28.2) | 625 |

## Classification

Permissive and fine to redistribute with attribution: MIT, ISC, BSD-2-Clause, BSD-3-Clause, Apache-2.0, 0BSD, MIT-0, Unlicense, CC0-1.0, BlueOak-1.0.0, Python-2.0 (PSF-style, permissive), dual `(MIT OR CC0-1.0)`.

Flagged classes searched (GPL, AGPL, LGPL, MPL, EPL, SSPL, BUSL, CC-BY-SA, Elastic, unknown):

- **GPL, AGPL, LGPL, EPL, SSPL, BUSL, CC-BY-SA, Elastic: none** in any repo, at runtime or dev.
- **elkjs (EPL-2.0 OR GPL-3.0-or-later): resolved.** draqen-mock-ui replaced it with a local stub authored in this repository (declares MIT in package.json but has no LICENSE file; `vendor/elkjs-stub`, npm `overrides`, mermaid `layout: dagre`; commit eaf7b21). No ELK code is installed or shipped. Owner decision 1 of the Nov 24 audit is closed. draqen-ui never had it.
- **MPL-2.0, weak (file-level) copyleft, dev tooling only, not shipped:** axe-core 4.14.1 (ui, mock-ui; accessibility tests), lightningcss 1.33.0 and its 11 platform packages (mock-ui; 12 entries). Using unmodified tools during build or test does not place the product under MPL. Keep out of bundles.
- **Dual licence with a permissive option:** dompurify 3.5.0 (`MPL-2.0 OR Apache-2.0`, mock-ui runtime): use under Apache-2.0 and say so in notices.
- **Attribution-type data licence:** caniuse-lite 1.0.30001827 (CC-BY-4.0, dev data used by browserslist, not shipped; credit if ever redistributed).
- **Unknown or missing licence field:**
  - `khroma` 2.1.0 (mock-ui runtime): no `license` in package.json; its `license` file is MIT (Copyright 2019-present Fabio Spampinato, Andrew Maney), read from the tarball. Treated as MIT.
  - `only` 0.0.2 (dev in ui and mock-ui): no licence field or file; the package readme carries the MIT text (Copyright 2012 TJ Holowaychuk). Treated as MIT, **UNVERIFIED** against an official licence file.
- Go: all permissive (MIT, BSD-2/3, ISC, Apache-2.0; yaml.v3 and go.yaml.in/yaml/v3 are MIT plus Apache-2.0 per file). Licence text of all 32 graph modules was read from the module cache. creack/pty has MIT text without an SPDX label.

Incompatible with a proprietary DRAFT licence repo distributing binaries: **nothing flagged** beyond the MPL-2.0 dev-only tools above (no source of MPL code is shipped) and the elkjs item, now resolved.

## Required attributions when distributing

- Go binaries: reproduce MIT/ISC notices, BSD-2/3 notices (binary form must reproduce the notice, conditions and disclaimer), Apache-2.0 text for OpenTelemetry (otel, otel/trace), jsonschema/v6 and yaml.v3 (plus yaml.v3 NOTICE, Copyright 2011-2016 Canonical Ltd.), and the Go toolchain/stdlib BSD-3 notice. `THIRD-PARTY-NOTICES.md` in draqen-api lists them.
- Browser bundles: MIT/ISC/BSD notices for the shipped runtime packages (ui: 15 packages, all MIT; mock-ui: 219 entries), Apache-2.0 for the Apache runtime packages (6 in mock-ui) and dompurify under Apache-2.0. Ship the notice file with the bundle or the product documentation.

## Distribution requirements

The `THIRD-PARTY-NOTICES.md` files are inventories (name, version, licence, copyright). They do **not** replace the full licence and permission texts, nor the applicable NOTICE content, that must accompany any distribution of a binary or browser bundle. Before any distribution a release package must include:

- the licence text of every shipped module or package (for Go: each module's LICENSE/COPYING file; for npm: each shipped package's LICENSE file);
- the NOTICE content required by Apache-2.0 components, including yaml.v3 (Canonical NOTICE) now and the NOTICE files of `aws-sdk-go-v2` and `smithy-go` (plus the embedded BSD-3 notices) when the AWS SDK is added;
- the dompurify Apache-2.0 election and, for the mock-ui `elkjs` stub, a decision on its own licence (it has no LICENSE file; see the mock-ui notices).

This is tracked as a release-packaging item in `TODO.md` (generate a full licence-text bundle in CI, for example with `go-licenses` and `license-checker` output, before any distribution).

## Planned, not yet a dependency: AWS SDK for Go v2

Not in draqen-api `go.mod` at 473e66c9. The F00-U15 adapters (SQS, SSM, and similar) will add `github.com/aws/aws-sdk-go-v2` modules. Verified with a scratch probe module that imported `aws`, `config`, `service/sqs`, `service/ssm`, `service/secretsmanager`, `service/s3` and `service/scheduler` (23 modules resolved, all from the aws-sdk-go-v2 repository plus `github.com/aws/smithy-go`; no other third-party module):

- Licence: Apache-2.0 for every module (aws-sdk-go-v2 v1.49.0, service/sqs v1.53.3, service/ssm v1.84.3, service/secretsmanager v1.51.3, service/s3 v1.117.1, service/scheduler v1.27.3, config v1.33.26, credentials v1.21.7, smithy-go v1.28.11; LICENSE files read, same text).
- NOTICE.txt (aws-sdk-go-v2): "AWS SDK for Go. Copyright 2015 Amazon.com, Inc. or its affiliates. All Rights Reserved. Copyright 2014-2015 Stripe, Inc." NOTICE (smithy-go): "Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved."
- Embedded BSD-3-Clause code (Copyright (c) 2009 The Go Authors) in `internal/sync/singleflight` (both repos) and smithy-go `transport/http/protocol/internal/json/internal/stdlib`: reproduce those notices in binary distributions.
- Apache-2.0 requires the licence text and NOTICE content to accompany a distribution. Compatible with the proprietary licence (no copyleft, no patent-retaliation issue beyond the standard Apache grant).
- Other AWS service modules than those probed: UNVERIFIED (expected identical, not read). Re-run this check when the dependency is added to go.mod (module versions will differ).

draqen-api `THIRD-PARTY-NOTICES.md` carries the same section marked planned.

## Docs-referenced candidates (spikes SL1 to SL3b)

Not re-read in this pass (carried over from Nov 24, 2026 from the SL reports, UNVERIFIED against package metadata): dagre, cytoscape, uPlot, Chart.js, sigma (MIT), ECharts, Lightweight Charts (Apache-2.0), d3 (ISC), d3-sankey (BSD-3), jsdiff `diff` (BSD-3), Shiki, highlight.js (BSD-3) are permissive; elkjs (EPL-2.0 OR GPL-3.0-or-later) was rejected (SL2 NO-GO). Re-verify at adoption.

## Owner decisions

1. ~~elkjs~~ resolved (stub in mock-ui).
2. Add the licensing contact and governing law to LICENSE; lawyer review before going public.
3. Add a `package-lock.json` to draqen-ui (none exists) so this audit is reproducible; consider `go-licenses` or an equivalent check in CI for all repos.
4. Accept or replace the MPL-2.0 dev-only tools if a strict "no MPL anywhere" policy is wanted (axe-core, lightningcss).
