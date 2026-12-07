# Wave 1, batch 12: F28-U01 (partial) and the extension-names decision brief

Written Dec 6 2026. Source: `draqen-api` #85 (`feat/f28-u01-contract-merge`), merged into main `99e02861` after 3 review rounds. Facts below were read from the PR body and from main (`tools/gen/routes/meta.go`, `ext.go`, `perm.go`, `tools/contract/merge/operations.go`, `contract/*.yaml`).

## 1. Result

- **F28-U01 is only PARTLY built.** Built and merged: the merge tool (`tools/contract`, `tools/contract/merge`) and `dq contract merge [--check]`. It merges `_base.yaml`, `common.yaml` and the module fragments into `openapi.yaml`, `openapi.json`, `openapi.public.yaml` and `operations.json`.
- **Not built:** `contract/developer-platform.yaml` (the row's file) is still a 5-line placeholder. The row is therefore NOT complete. F28-U39 (paste check) and the UI conditional go stay blocked.
- Fragments on main: `_base.yaml`, `common.yaml`, `platform.yaml` are real; 37 others are placeholders (`paths: {}`).
- Rules implemented: deterministic output (fixed key order, 2-space indent, LF; CI merges twice and diffs); conflict and reference errors (`E_PATH_CONFLICT`, `E_COMPONENT_CLASH`, `E_COMPONENT_REDEFINED`, `E_OPERATION_ID_DUPLICATE`/`_MISSING`, `E_TAGS_MISSING`, `E_REF_DANGLING`, `E_REF_UNSUPPORTED`, `E_REF_CYCLE`, `E_SECURITY_UNDEFINED`, `E_YAML_TOO_COMPLEX`); the public file drops `x-internal: true` operations and unreachable components; input limits (8 MiB per file, 64 MiB total, no symlinks out, no non-regular files). No new dependency.
- CI `contract` job: `dq contract merge --check`, double merge plus `diff -r`, spectral on merged and public files (0 errors; warnings are the U78 baseline), artefact `contract-merged`. The oasdiff step is still the TODO placeholder (OPEN-5, F28-U03 and F28-U36).
- Review: 3 rounds (round 1: public pruning, callbacks and webhooks, JSON pointers, input limits; round 2: path-item refs, pointer decoding, non-regular files).

## 2. Open items of #85 (none approved)

| Id | Item | Status |
|---|---|---|
| OPEN-1 | Paste of `contract/developer-platform.yaml` | Blocked on F00-U74 and the extension-names decision (section 3); also F28-U39 ordering |
| OPEN-2 | Output directory `contract/out/` instead of the F28 doc path `contract/openapi.yaml` | Owner confirmation (section 4) |
| OPEN-3 | `x-draqen-module` origin marker only on module schemas (a `$ref` alias on other component kinds would become invalid) | Minor, owner confirmation |
| OPEN-4 | Public file keeps all tags, including tags used only by internal operations | Minor, owner confirmation |
| OPEN-5 | oasdiff CI step is still a TODO | F28-U03 and F28-U36 |

Also noted by the PR: the O12 renames (`f21-data.yaml`, `f22-audit-retention-security.yaml`) are in the docs but not applied in the api repo (the merge only sorts by file name); `operations.json` reads permissions from `x-permissions` and falls back to `x-permission`, to be revisited when U74 fixes the names.

## 3. Extension names: decision brief (**DECIDED Dec 7 2026 as batch 48, B48-1: Option A**; PD-API-1, SKIP-LIST O11 and O12)

**Decided:** the owner said "on owner decisions let's take your recommended"; Option A below is adopted (`features/DECISIONS-ANSWERED.md` B48-1). F00-U74 is unblocked (no code started). The text below is the original brief.

### 3.1 Names by source

| Concept | F00 (section 4 / U74 row) | F28 (section 4 fragment, 8.x rules) | Generator on main (`tools/gen/routes`) |
|---|---|---|---|
| Permission atoms | `x-permissions` (list; also `x-atom` named in the U74 row) | `x-permission` (single; rule: "present") | `x-permissions` canonical; `x-permission` accepted, **warns "alias, use x-permissions"** |
| Cost | `x-cost {base, per_item, item_param, includes}`; U74 row also names `x-rate-limit-cost` and prose `x-rate-cost` | `x-rate-cost: <integer 1-10000>` | `x-cost` canonical; `x-rate-cost` accepted, **warns "alias, use x-cost"** (parsed by `parseRateCost`) |
| Entitlement | `x-entitlement` (key or null; U74 adds it to every operation) | `x-entitlement` | `x-entitlement` accepted |
| Internal | `x-internal` (U74 row) | `x-internal` (public file pruning) | **rejected** (unknown extension). The merge tool honours it, but `dq gen` would fail |
| Pagination | `x-draqen-*` (family, U74 row) | `x-draqen-paginated`, `x-draqen-filter`, `x-draqen-stability` | **rejected** |
| Deprecation | `x-draqen-*` | `x-draqen-deprecated {since, sunset, replacement, note}` (RULE-42, lint) and in 638 `x-deprecated: true` | `x-draqen-deprecated` accepted; `x-deprecated` **rejected** |
| Age / alias | not named | `x-age`, `x-alias-of` (proposal for the duplicate path) | **rejected** |
| Rate limit text | `x-rate-limit-cost` (U74 row) | `x-rate-limit: 10 per session per hour` (marked proposed, UNVERIFIED) | **rejected** |
| Other accepted by the generator | | | `x-idempotent`, `x-module`, `x-auth`, `x-body-limit`, `x-timeout-ms`, `x-pin`, `x-visibility`, `x-audit`, `x-write-envelope`, `x-slice`, `x-mints-secret`, `x-reveal-once`, `x-escalation-check` |

Fragments on main (`_base.yaml`, `common.yaml`) use `x-auth`, `x-module`, `x-permissions`, `x-entitlement`, `x-cost`, `x-idempotent`, `x-write-envelope` and `x-error-codes`. The feature docs (for example F09) use `x-permissions` and `x-entitlement`.

Correction of a premise: the brief request assumed the fragments and generator "already use `x-permission` and `x-rate-cost`". Reading main shows the opposite: **the generator and the existing fragments use `x-permissions` and `x-cost` as canonical, and treat `x-permission` and `x-rate-cost` as warned aliases.** Only the F28 document (section 4 and rules 8.x) uses the singular and `x-rate-cost` forms.

### 3.2 Options

- **Option A (assistant recommendation, PROPOSAL): canonical = the names the code and fragments already use** (`x-permissions` list, `x-cost` object, `x-entitlement`), keep `x-permission` and `x-rate-cost` as accepted aliases only until U74 rewrites them, and amend the F28 section 4 YAML and rules 8.1 to those names. Add to the generator allow-list, as canonical: `x-internal`, `x-draqen-paginated`, `x-draqen-filter`, `x-draqen-stability`, `x-draqen-deprecated` (already), `x-draqen-module`, `x-alias-of`, `x-age`; replace `x-deprecated: true` with the standard `deprecated: true` plus `x-draqen-deprecated`; keep `x-rate-limit` out until R2-O5 is verified. Reasoning: no generated code, fragment or test changes; `x-cost` is an object (base, per-item) and the F28 integer form `x-rate-cost` is just `x-cost.base`, so the object form is a superset; plural `x-permissions` carries several atoms (F09 uses lists); the U74 work shrinks to the allow-list, the F28 doc edit and a fragment rewrite of the placeholder `developer-platform.yaml` text.
- **Option B (the F28 names canonical, as first suggested):** `x-permission`, `x-rate-cost`. Reasoning for: matches the F28 text and the 8.1 lint rules as written. Cost: reverse the generator (swap canonical and alias), rewrite `_base.yaml`, `common.yaml`, `platform.yaml`, the generator tests and every feature doc using `x-permissions` and `x-cost`; the single-atom `x-permission` cannot express multi-atom operations (F09), and `x-rate-cost` loses `per_item` and `includes`.
- In both options the legacy names `x-permissions`/`x-cost`/`x-rate-limit-cost` (whichever is not canonical) are normalised by F00-U74, `x-entitlement` is added to every operation, and the merge tool stays name-agnostic.

The assistant's earlier recommendation (Option B) rested on a premise that main does not support; this brief therefore recommends Option A and flags the change for the owner. Awaiting the owner: **no name is decided.**

## 4. Owner confirmations (items 1 to 4 answered in batch 48: B48-2 and B48-1; OPEN-3 and OPEN-4 accepted as built)

1. **OPEN-2:** merged output goes to `contract/out/` (git-ignored) instead of the F28 path `contract/openapi.yaml`, because `dq gen`, the fragment tests and `spectral lint contract/*.yaml` glob `contract/*.yaml` and would read a merged file as a fragment. Confirm the path (and amend F28 8.1) or choose another.
2. **RULE-1 / D-14 versus F28 section 8.1:** RULE-1 and D-14 say the merged file is generated and never committed; F28 8.1 says `openapi.yaml` is committed. #85 followed RULE-1 (not committed). Confirm RULE-1 and fix 8.1 (or the reverse).
3. **OPEN-3 and OPEN-4 (minor):** `x-draqen-module` on module schemas only; public file keeps all tags. Accept or request change.
4. The extension-names decision of section 3.

## 5. Blocked on what, and next candidates (not approved)

- F28-U01 remainder (`developer-platform.yaml` paste), F28-U39, F00-U78 and the UI conditional go: blocked on F00-U74, which is blocked on the names decision (owner).
- F00-U74: counted (1,239 units) but cannot start until the names are stated.
- Candidates: F00-U107 fence design (counted, approved); F00-U30 after the real-server ports exist (Postgres `flags.Source`, `authz.SnapshotLoader`, `LimiterStore`); follow-up units needing count approval (Postgres `flags.Source`, `LimiterStore`, S3 adapter, SQS DLQ recorder, migrate entrypoint, events consumer registry); U108 to U111 held on F03-37.
- Counts unchanged: 1,239 units, 1,450.0 days, critical path 28.5 days (19 units).

## 6. U107 catch-up result (api #88 merged, Dec 7 2026)

- `draqen-api` PR #88 `stateless Postgres-backed catch-up` (head `7f7e0514`) merged into main `08cf6e76` after 9 independent review rounds and green CI. PR #87 (in-memory watch patches) was closed as superseded.
- Design: one durable `outbox_relay_state` row per stream `catchup:<queue>:<ws>` (tip, cursor, back-off, lease, due, gaps, pend, gap_since, probe flag). Every blocked pass ends at the tip and redelivers (the inbox is idempotent). After 1 h a blocker expires and is recorded as an abandoned position with a 24 h recheck (caps: 100 per expiry, 200 per stream, overflow counted). Rechecks share one budget (a quarter of the call, 10 feeds, gaps and pend half each; tiny-deadline probe). A process-wide `CatchUpLimiter` must be injected by the composition root (one per pool). `CatchUpDue(ctx, limit)` is the retry trigger.
- Residual risks: instance-stream commit ordering is unproven; the first sight of a stream replays every retained relayed row once (handlers are idempotent); `OnCatchUp` and `CatchUpDue` are NOT wired in the checked-in worker (wiring depends on the counted unit F00-U118); low follow-up: end settlement can use the remaining parent budget, so pending rechecks may exceed their documented half share (the overall quarter-call cap holds).
- This sync changes no counts.
