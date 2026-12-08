# Dependency licence audit (re-audit Dec 5, 2026; AWS SDK section updated for batch 11)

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
- the NOTICE content required by Apache-2.0 components, including yaml.v3 (Canonical NOTICE) now and the NOTICE files of `aws-sdk-go-v2` and `smithy-go` (plus the embedded BSD-3 notices), which apply since the AWS SDK was compiled in (api `b2d90fa8`);
- the dompurify Apache-2.0 election and, for the mock-ui `elkjs` stub, a decision on its own licence (it has no LICENSE file; see the mock-ui notices).

This is tracked as a release-packaging item in `TODO.md` (generate a full licence-text bundle in CI, for example with `go-licenses` and `license-checker` output, before any distribution).

## AWS SDK for Go v2: compiled in as of draqen-api `b2d90fa8` (batch 11, F00-U24)

Added by F00-U24 (api #81, main `b2d90fa8`), used only in `internal/platform/adapters/awssdk`, and linked into the `lambda`, `worker`, `scheduler` and `server` binaries. Module list and versions read from `go.mod` at `b2d90fa8` (5 direct, 11 indirect, 16 in total; `go mod tidy` clean per the PR):

| Module | Version | go.mod |
|---|---|---|
| github.com/aws/aws-sdk-go-v2 | v1.49.0 | direct |
| github.com/aws/aws-sdk-go-v2/config | v1.33.26 | direct |
| github.com/aws/aws-sdk-go-v2/service/sqs | v1.53.3 | direct |
| github.com/aws/aws-sdk-go-v2/service/ssm | v1.84.3 | direct |
| github.com/aws/smithy-go | v1.28.11 | direct |
| github.com/aws/aws-sdk-go-v2/credentials | v1.21.7 | indirect |
| github.com/aws/aws-sdk-go-v2/feature/ec2/imds | v1.20.12 | indirect |
| github.com/aws/aws-sdk-go-v2/internal/configsources | v1.5.15 | indirect |
| github.com/aws/aws-sdk-go-v2/internal/endpoints/v2 | v2.8.15 | indirect |
| github.com/aws/aws-sdk-go-v2/internal/v4a | v1.5.15 | indirect |
| github.com/aws/aws-sdk-go-v2/service/internal/accept-encoding | v1.13.27 | indirect |
| github.com/aws/aws-sdk-go-v2/service/internal/presigned-url | v1.14.15 | indirect |
| github.com/aws/aws-sdk-go-v2/service/signin | v1.14.3 | indirect |
| github.com/aws/aws-sdk-go-v2/service/sso | v1.39.8 | indirect |
| github.com/aws/aws-sdk-go-v2/service/ssooidc | v1.44.8 | indirect |
| github.com/aws/aws-sdk-go-v2/service/sts | v1.54.0 | indirect |

- Licence: Apache-2.0 for the modules read in the earlier probe (aws-sdk-go-v2 v1.49.0, sqs v1.53.3, ssm v1.84.3, config v1.33.26, credentials v1.21.7, smithy-go v1.28.11; LICENSE files read, same text). The other ten modules in the table (imds, configsources, endpoints/v2, v4a, accept-encoding, presigned-url, signin, sso, ssooidc, sts) were declared Apache-2.0 in the api PR body and are expected identical; their LICENSE files were NOT re-read in this docs pass (UNVERIFIED here). Re-read them in the next audit pass.
- Batch 14 part 2 (api #96, F00-U115, main `51d287d2`) added four modules for the S3 object-store adapter (read from `go.mod` at `51d287d2`):

| Module | Version | go.mod |
|---|---|---|
| github.com/aws/aws-sdk-go-v2/service/s3 | v1.117.1 | direct |
| github.com/aws/aws-sdk-go-v2/service/internal/s3shared | v1.20.15 | indirect |
| github.com/aws/aws-sdk-go-v2/service/internal/checksum | v1.11.16 | indirect |
| github.com/aws/aws-sdk-go-v2/aws/protocol/eventstream | v1.7.29 | indirect |

  All four are Apache-2.0, with a LICENSE text hash identical to the SDK core licence (`cfc7749b...523d30`) and no NOTICE files, as reported by the api review (NOT re-read in this docs pass). No non-AWS module was added. `THIRD-PARTY-NOTICES.md` in the api repo was updated by the PR.
- The earlier probe also resolved `secretsmanager` v1.51.3, `s3` v1.117.1 and `scheduler` v1.27.3; `secretsmanager` and `scheduler` are still NOT in `go.mod`; `s3` was added by api #96 (see above).
- NOTICE.txt (aws-sdk-go-v2): "AWS SDK for Go. Copyright 2015 Amazon.com, Inc. or its affiliates. All Rights Reserved. Copyright 2014-2015 Stripe, Inc." NOTICE (smithy-go): "Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved."
- Embedded BSD-3-Clause code (Copyright (c) 2009 The Go Authors) in `internal/sync/singleflight` (both repos) and smithy-go `transport/http/protocol/internal/json/internal/stdlib`: reproduce those notices in binary distributions.
- Apache-2.0 requires the licence text and NOTICE content to accompany a distribution. Compatible with the proprietary licence (no copyleft, no patent-retaliation issue beyond the standard Apache grant).
- draqen-api `THIRD-PARTY-NOTICES.md` carries the 16 modules with the NOTICE text (added in api #81; the earlier refresh was api #80, main `0026e3b6`). The totals table above is the Dec 5 count at `473e66c9` (12 compiled Go modules, 32 in `go list -m all`); at `b2d90fa8` the compiled count is expected to be 12 plus the 16 AWS modules, not re-run in this pass.
- Binary size and licence packaging: the distribution bundle must now include the Apache-2.0 text and the two NOTICE texts for the Lambda zips (lambda, worker, scheduler) and the server binary.

## kin-openapi and dependencies of the contract harness: test builds only (draqen-api `5b04e4dc`, batch 11, F00-U27, #82)

Added to `go.mod`, `go.sum` and `THIRD-PARTY-NOTICES.md` by api #82 (licence files read from the module cache by the PR author; not re-read here). Used only by `internal/platform/testkit/conformance`; none is in `go list -deps ./cmd/...`, so none is linked into a shipped binary (verify with the same command when a non-test package imports the harness). **Owner approval of the dependency is OPEN.**

| Module | Version | Licence (per the PR) | Note |
|---|---|---|---|
| github.com/getkin/kin-openapi | v0.153.0 | MIT (Copyright (c) 2017-2018 the project authors) | direct, test builds only |
| github.com/go-openapi/jsonpointer | v0.22.5 | Apache-2.0, NOTICE (Copyright 2015-2025 go-swagger maintainers) | indirect, test builds only |
| github.com/go-openapi/swag/jsonname | v0.25.5 | Apache-2.0 | indirect, test builds only |
| go.yaml.in/yaml/v4 | v4.0.0 | Apache-2.0, libyaml port files MIT (NOTICE) | indirect, test builds only |

In the module graph only (not compiled): gorilla/mux v1.8.0 (BSD-3-Clause), go-openapi/testify/v2 v2.4.0 (Apache-2.0); `kr/text` (MIT) moved out of the indirect block by `go mod tidy`. Test-only use means no binary distribution obligation today (the Apache NOTICE and MIT texts matter only if the test build is distributed); the totals table above is not updated for these modules. The `dq` CLI (#83) adds no module. MinIO (AGPL-3.0) is used by `dq dev` only as a separate local container, not linked or vendored.

## Docs-referenced candidates (spikes SL1 to SL3b)

Not re-read in this pass (carried over from Nov 24, 2026 from the SL reports, UNVERIFIED against package metadata): dagre, cytoscape, uPlot, Chart.js, sigma (MIT), ECharts, Lightweight Charts (Apache-2.0), d3 (ISC), d3-sankey (BSD-3), jsdiff `diff` (BSD-3), Shiki, highlight.js (BSD-3) are permissive; elkjs (EPL-2.0 OR GPL-3.0-or-later) was rejected (SL2 NO-GO). Re-verify at adoption.

## Owner decisions

1. ~~elkjs~~ resolved (stub in mock-ui).
2. Add the licensing contact and governing law to LICENSE; lawyer review before going public.
3. Add a `package-lock.json` to draqen-ui (none exists) so this audit is reproducible; consider `go-licenses` or an equivalent check in CI for all repos.
4. Accept or replace the MPL-2.0 dev-only tools if a strict "no MPL anywhere" policy is wanted (axe-core, lightningcss).
