# Resolution of the consolidated F04 / F19 / F28 / contract review

Date: 2026-11-20. Source: `review/consolidated-api-docs-review.md` (61 finding ids). Verified against the current originals: F04, F19, F28, `12-api-conventions.md` (batch 11), `features/DECISIONS-ANSWERED.md`, F02, ADR-008/010, and `draqen-api/` (contract, cmd, tools, Makefile, ci.yml, .spectral.yaml).

Verdict key. **confirmed** = text in the original shows the problem. **confirmed (not line-checked)** = plausible and consistent with the doc structure, but I did not re-read the cited lines; the Stage 9 pass must re-check. **fixed** = already resolved in the original. **partly** = part fixed or reframed. **rejected** = not a defect. "Owner?" = needs an owner decision (see DECISIONS-NEEDED.md, D-nn). Line numbers are today's and may shift (another writer is editing columns).

Counts (61 ids): confirmed 50 (27 line-checked, 23 plausible but not line-checked), partly 7, already fixed 1 (C7, one stale line left), rejected 3 (G1-G3 as defects; accept as non-goals).

## Status after batch 15 (Nov 20, owner "take your picks": option (a) for every D-01..D-19)

All 61 ids are now **applied in the docs** except the items named under "Not applied". Verdicts in the tables below are kept as written (they describe the originals); this section is the current state. Edits are marked with the decision id in the target doc.

| Group | Ids | Status | Where applied |
|---|---|---|---|
| Idempotency, reveal-once | B1, C1, X3 | **applied** (D-01) | `12-api-conventions.md` 6, 7, 18; F00 `platform/idempotency`, U17; F19 4.1, 4.2, RULE-42; F04 RULE-23, 4.2, 4.7; data-model 06 9.4 (`credential_ref`, `response_withheld`) |
| Role ceiling, minting | B2, B3 | **applied** (D-02) | F19 RULE-25/34/35/37, section 6, policy `allow_key_minting_via_api`; F02 RULE-14 note; units F19-28; data-model 01 3.21 |
| Webhook payload visibility | A9, A10, A11, A13, A14, A12, C7, C8, C9 | **applied** (D-03, D-15, D-09) | F19 RULE-1, 3, 8, 11, 12, 13, 14, 19, 20, 21, 29, 47; 8.4, 8.5, 8.6; 4.2 `getDelivery`; unit F19-29; data-model 06 4.3 (encrypted payload, `includes_*`) |
| First-party OAuth, consent | A15, B4 | **applied** (D-04) | F19 RULE-35, 36, 42, 8.7; F28 RULE-28, section 2.1; unit F19-30; data-model 01 3.22 (`audience`, `oauth_auth_requests`) |
| MCP defaults, resolver, log | A16, A17, A19, A20 | **applied** (D-05, D-16) | F28 3.2, RULE-31, 36, 8.9, units U23, U25, U26, U27; data-model 06 5.5, 5.6 |
| Explorer token | A18 | **applied** (D-06) | F28 RULE-40, 9.1, new op `createExplorerToken`, U09, U29; F19 RULE-50; data-model 01 3.21 (`kind='explorer'`) |
| Client `id` oracle | A1 | **applied** (D-07) | F04 4.2, 4.5, RULE-36, 8.2, 9.4, D-F04-9 reversed; ADR-012 amendment; F26 8.4a, unit F26-U52; browser-database `meta[idmap]`; data-model 02 (`issues.client_id`) |
| One visibility rule | A2, A3, A5, A8 | **applied** (D-08) | F04 section 6 (derived-values rule), 4.3, RULE-2..4, 4.12 schemas, 4.13; F03 RULE-6; data-model 01 3.12.2 (`reserved_only`) |
| DB backstop | A4, A12 | **applied** (D-09) | ADR-008 addendum; F19 8.6 `WorkspaceTx` |
| Operator commands | B6, F3 | **applied** (D-10) | F28 RULE-27, 8.8, U19, U20, U22; data-model 06 10.1 (`import_jobs.submitted_via`) |
| Serverless profile | D1..D5 | **applied** (D-11) | F04 8.2, 4.7, 8.5 writer; F19 8.4, RULE-29, 47, D-18; F28 8.9 usage sink |
| Rich text vs scalar keys, list size | C3, D6 | **applied** (D-12) | F04 RULE-40, 4.3 (previews) |
| Scope split | F1, F2, F3 | **applied** (D-13) | F04 section 1, F19 section 1, 13, F28 section 1 |
| Contract source and tooling | F4, H1..H5 | **applied** (D-14) | `12-api-conventions.md` top note; F00-U56; F28 U36..U40; H5 rename deferred (see Not applied) |
| Merge across customers | A6 | **applied** (D-17) | F04 RULE-30 (existing atom `customer.merge`) |
| Hygiene | A7, C2, C4, C5, C6, E1..E4, F5..F8, G1..G3 | **applied** | F04 RULE-14/16/18, schemas (`comment`, `expected_etag`, required `expected_version`, `team_id`, `maxItems`), numbering (RULE-41), undo 24 h; F19 labels table, open `Problem.code`, explicit patch schemas, X2; F28 lint scope and exemption list, RULE-9, sample 8.5, one migration-tag table; Alternatives, Risks, Non-goals in F04, F19, F28 (section 14.1-14.3) |

**Not applied (deliberate):** the embedded OpenAPI YAML of F04 4.12 and F19 4.2 was **patched in place for the defects listed above only**; a full re-derivation of every schema is the paste unit F28-U39. **H5 (duplicate F29 id) is NOT applied**: `features/F29-mock-coverage.md` keeps its name because the mock hub script `draqen-mock-ui/scripts/hub-sync.mjs` names the path (a rename broke `npm run hub:sync`, and mock code was not to be edited). Proposed: rename to `MOCK-COVERAGE-AUDIT.md` together with a one-line change of that script, in a session that may edit the mock. The weaker claims of the reviewers about Linear, Jira and the MCP spec stay unverified.

### Review of F04-U31 (the table cell the reviewer could not read), Nov 20
The row (F04 section 10, about 2,400 characters) was read in full. It defines the sibling-module port `issues.port`. Findings, all applied in the new section **F04 4.13** (the cell now points there):
1. **Unreadable cell** (F8): 2,400 characters of signatures in one cell. Moved to a table.
2. **Actor-less reads:** `GetHeader(ctx, id)` and `Lookup(ctx, ids)` take no actor and return `Visibility` and `SecurityLevelID` or chips: a visibility oracle for any sibling module (A8 pattern). Now take the actor; system variants listed in an allow-list.
3. **`BumpVersion(tx, id)` public:** lets a module defeat optimistic locking (version is trigger-owned, data-model 02 3.6.4). Removed from the port.
4. **`UpdateContentColumns(tx, id, field string, doc json.RawMessage, text string)`:** bypasses `richtext.Normalize` and the etag, and `field` is an open string. Now takes a `RichText` and an enum, always normalises.
5. **`Tx` variants and `sync_id`:** "join the caller's transaction, same event behaviour" conflicts with conventions section 10 (`NextSyncID` last statement) and with `Writer.Begin` allocating the id. Tx variants never allocate; the caller's `events.Unit` does, last. `Writer.Begin` no longer allocates (8.5 fixed).
6. **`WriteOptions`:** `Origin` and `ChainID` could be set by a caller; `RespectGates` default unstated (must fail closed); `DryRun` undefined; `IdempotencyKey` scope undefined. Defined.
7. **Visibility-changing bulk operations:** `RepointCustomer` and `SetCustomerForIDs` change the customer predicate; they must emit the visibility events and follow the narrowing rule. Stated.
8. **Free-form strings:** `via`, `reason` (Unsubscribe), `kind` (SetVersions) were `string`. Now enums. `CycleReason`, `BatchResult`, `KeyAssign` were undefined; defined.
9. **Inconsistent types:** `CountActive` returned `int`, the other counters `int64`. Unified.
10. **Size:** 17 functions plus four Tx mirrors in one L unit is above the usual L; not split here (unit count unchanged). **Recommendation:** split into U31a (reads, counts, lookup) and U31b (system ops, Tx variants) at the first build planning pass.

## What was missing in the contract tooling, now added as units (Nov 20)
The six proposals of the section "Contract tooling check" are **work units** (counts updated, 0 problems):
| Proposal | Unit | Owner feature | Size |
|---|---|---|---|
| P-U00 foundation components | **F00-U56** (`_base.yaml`, `common.yaml`, README) | F00 | S |
| P-U01b CI rewire | **F28-U36** | F28 | S |
| P-U02b drift check | **F28-U37** | F28 | S |
| P-U04b query conformance | **F28-U38** (cases owned by F07) | F28 | M |
| P-U-paste | **F28-U39** (paste check and order; the fragments stay with F04-U01, F19-01, F28-U01) | F28 | M |
| P-U-readme | **F28-U40** | F28 | S |

## Security and visibility (A)

| ID | Verdict | Evidence from originals | Proposed fix (doc, section) | Owner? |
|---|---|---|---|---|
| A1 client `id` oracle | confirmed | F04 4.2 l.219: same id + actor + hash returns existing, else `409 id_in_use`; D-F04-9 allows client ids. Whether the lookup runs before RLS is not stated (unverified). | F04 4.2 table row `id`, RULE-36, D-F04-9: lookup only inside the workspace tx; collision on an unreadable row returns a generic `409` with no body; state client id is an idempotency token. | D-07 |
| A2 "404 for invisible" contradictions | confirmed | F04 l.714 and l.1586 `restricted: true` placeholders; l.247 `moved_to`; F04-U08 tests placeholders. | F04 4.12 Issue relations schema, 4.5/6 rule 4, 4.4 `moved_to`, template `payload`: omit, no placeholders. | D-08 |
| A3 counts/filters/sort oracles | confirmed (not line-checked) | Conventions section 5 already says customer predicates are appended and cannot be removed; nothing on field-registry validation of filter/sort/search. | F04 section 6 add "derived values rule"; F07 reference; F04 test plan section 11 add oracle tests. | D-08 |
| A4 hand-composed visibility SQL | confirmed (not line-checked) | F04 section 6 relies on grep lint and fuzz (per reviewers). | ADR-008 addendum: backstop (restrictive RLS or `VisibleIssues` type); F04 section 8, 11. | D-09 |
| A5 async narrowing window | confirmed (not line-checked) | RULE-15, cascade over 200 as job. | F04 RULE-15, 5.2: narrowing completes in the originating tx or the issue is hidden until done. | D-08 |
| A6 merge across customers | confirmed (not line-checked) | RULE-30 only guards `security_level_mismatch` (seen). | F04 RULE-30 add customer/visibility preconditions; F05 `MergeHook` note. | no (recommended default) |
| A7 assignee/subscriber/mention/file IDOR, URL scheme | confirmed (not line-checked) | RULE-14/16/18. | F04 RULE-14, 16, 18; 4.2 attachments row. | no |
| A8 resolver without actor, retired keys reusable | confirmed | F04 RULE-3 resolution order takes `ref` only (l.1854); `moved_to` returned (l.247). | F04 2.2 `keys.Resolve(actor, ref)`, RULE-2..4; F03 reserve retired team keys (cross-doc request). | D-08 |
| A9 delivery payload visibility bypass | confirmed | F19 4.2 `getDelivery` gated by `webhook.read` only ("Includes payload"); RULE-12 re-checks the enabler only at fan-out. | F19 4.2 getDelivery and listDeliveries, section 6 matrix row, RULE-12: redact `payload` and `response_excerpt` unless reader holds `webhook.internal.enable` / level access; add reader-side tests section 11. | D-03 |
| A10 URL change exfiltration | confirmed | RULE-11 (l.~820): URL edit emits `webhook.url_changed` only; opt-ins unchanged. | F19 RULE-11 and 4.2 patch: URL or custom-header change clears `include_*` unless re-acknowledged by an enabler. | D-03 |
| A11 team-admin scope, stored payload erasure | confirmed (not line-checked) | RULE-3, 13, 14, 19. | F19 RULE-3 per-type scope table; RULE-13/14 send-time recheck; 8.2 erasure path. | D-03 |
| A12 system pool bypasses RLS | confirmed (not line-checked) | F19 8.6, 11. | F19 section 8.6 add `WorkspaceTx` wrapper rule; section 11 cross-workspace tests. | no |
| A13 SSRF block list | confirmed (not line-checked) | RULE-1 (l.817). | F19 RULE-1: allow only global unicast; ignore proxy env; header deny list; keep `allow_private_targets` instance-level. | no |
| A14 incoming webhook auth/oracle | confirmed | RULE-20 itself says unknown rule => 401 but IP rejection => 403 `rejected_ip` and `reje...` distinct codes. | F19 4.2 incoming, RULE-20/21: uniform 401, IP limiter before lookup; HMAC option can be deferred. | no |
| A15 first-party OAuth auto-approve | confirmed | F28 l.25 "auto-approved, PKCE only"; R-F28-4 l.121 wildcard-port loopback; CLI default scopes `read write` (l.788); no audience binding (RULE-28). | F28 section 2.1 row 01, R-F28-4, RULE-28; F19 RULE-35 first-party clients; F01 request. | D-04 |
| A16 MCP writes on by default | confirmed | F28 l.98 "Default allow-list = every read tool and every write tool"; l.846 `delete_comment`. | F28 3.1 `mcp_settings` default, 6, 9.2, tests; plan U26. Violates "all features off by default". | D-05 |
| A17 resolver/usage-log leaks | confirmed (not line-checked) | RULE-31 (invisible -> not found; suggestions unspecified), `mcp_usage_log.targets`. | F28 RULE-31, 3.1 `targets` column and 6; `Tool.Atoms` derived from `operations.json`. | no |
| A18 explorer token | partly | RULE-40: token goes to the **same origin only**, Scalar is bundled and mounted in-page (not a remote renderer). The real risk is a supply-chain or XSS path into a full session token. Reviewer wording "third-party renderer" is wrong. Header-set bucket choice is valid. | F28 RULE-40, 9.1 `ScalarHost`: use a short-lived scoped explorer token; bucket by credential type; self-host Scalar, pin version, CSP. | D-06 (severity reduced to medium) |
| A19 usage atoms/RLS | confirmed (not line-checked) | R-F28-3 `api_usage_hourly` has no RLS line (l.119 visible). | F28 section 6, 3.1 R-F28-3. | no |
| A20 DCR flag | partly / mostly decided | D-F28-2 answered Nov 17: built but off; both `oauth.dcr` instance flag and `mcp_settings.dcr_enabled` exist (l.876). Residual: a per-workspace flag guarding a pre-auth endpoint is incoherent. | F28 l.876, D-F28-2: instance flag only; drop `dcr_enabled`. | no |

## Credentials (B)

| ID | Verdict | Evidence | Fix | Owner? |
|---|---|---|---|---|
| B1 reveal-once replay via idempotency | confirmed | F19 l.111 "Idempotency-Key honoured on every POST"; l.143, 336 `x-idempotent`; l.997 OAuth request state stored in `idempotency_keys`; conventions l.52 says the key is not user-scoped. | F19 3 l.111, 4.2 create webhook/key/client-secret ops, l.997; conventions section 6 Idempotency bullet; F00 middleware spec. | D-01 |
| B2 app role above creator | confirmed (partly mitigated elsewhere) | F19 l.709, 726 `role_id` unconstrained; RULE-34/37 only `oauth_app.manage`. F02 already has `escalation_forbidden` (RULE-14, 403) which can be reused. | F19 4.3 key create, RULE-25, 34, 37, 35 (Free auto-activate): apply F02 escalation check on role choice. | D-02 |
| B3 key minting through keys | confirmed (not line-checked) | l.108, 333, 362-369. | F19 policy `allow_key_minting_via_api` default false (off by default fits). | D-02 |
| B4 consent not bound; "same successor" | confirmed | RULE-36 l.858 "returns the same successor" with only hashes stored (l.1001). | F19 RULE-36, 42; l.996-998: bind request to the loading session; grace returns a new pair and revokes the old successor. | no |
| B5 CLI credential binding | confirmed (not line-checked) | RULE-24/27. | F28 RULE-24: bind key to host; http only loopback; strip auth on cross-host redirect. | no |
| B6 `dq import local` | confirmed | F28 U20 `import_local.go`, l.944. | F28 section 8.8 and U20: move to ops binary. | D-10 |

## API behaviour (C)

| ID | Verdict | Evidence | Fix | Owner? |
|---|---|---|---|---|
| C1 gate-retry key reuse, 64 KB, key length | confirmed | F04 l.2113 `Idempotency-Key = id`; conventions section 6 already says a retry with added fields needs a new key; F04 U14 "Idempotency-Key required"; F19 maxLength 100 (l.563) vs 1..255. | F04 l.2113, 2105, 4.7 U14; F19 l.563; align to 1..255. | D-01 |
| C2 contract holes (comment on IssuePatch etc.) | confirmed (not line-checked) | | F04 4.4 and 4.12 `IssuePatch`, `RichText`, `IssueCreate`. | no |
| C3 shared `version` for text and scalars | partly | Conventions section 6: content saves bump `version` but never require `expected_version`; per-field `etag` exists (RULE-40). Reviewer concern about scalar edits conflicting after text saves still stands for scalar PATCH. | F04 RULE-22 / RULE-40 clarify; F05. | D-12 (minor) |
| C4 contract schema defects | confirmed | Conventions section 17 and X2 already list the enum and `updated_at` gaps as open. `WebhookPatch` shape not line-checked. | F19 4.2 `Problem.code` open string, patch schemas, X2 resolution; add CI drift check (see APPLY-PLAN). | no |
| C5 F28 lint rules vs conventions | confirmed (not line-checked) | F28 7 lint rules. | F28 8.2 rules scoped to conventions; exemption list. | no |
| C6 `cost_exceeded` retry; JS verify sample | confirmed | F28 RULE-9 l.559 retries after reset; conventions section 7 says never; F28 RULE-35a says reject (no retry). Sample l.742-746 checks `ev.webhook_timestamp` age and signs raw body only, contradicting RULE-19 l.569 and conventions section 9. | F28 RULE-9 (split `cost_exceeded` = never, `ratelimited` = retry); replace sample 8.5 with a pointer to vectors; l.528 text. | no |
| C7 `webhook_timestamp` retry contradiction | already fixed (except one line) | X4 resolved Nov 20; F19 l.977 and conventions section 9 define header timestamp per attempt, body stable. Residual: pseudocode l.971 `webhook_timestamp = now` is stale wording. | F19 8.5 l.971 reword only. | no |
| C8 `ON CONFLICT (id, created_at)` | confirmed | RULE-8 l.824 matches; R-F19-1 seed not re-checked. | F19 RULE-8 / 8.2: event-time `created_at`, single id seed. | no |
| C9 cost numbers | partly | l.112 lists small endpoint costs "far under 10,000"; RULE-45 example 13,250 is a different list call. Statement is probably true for those endpoints but misleading. | F19 l.112 reword; F04 l.333 align. | no |

## Serverless and cost (D), data (E), scope (F), gaps (G), contract (H)

| ID | Verdict | Evidence | Fix | Owner? |
|---|---|---|---|---|
| D1 sync id allocated early; batch lock | confirmed | Conventions section 10 (decided Nov 19): `NextSyncID` is the last statement; F04 l.305/1850 order contradicts (not re-read). | F04 8.2 order of operations, 4.7 batch chunking. | D-11 |
| D2 limiter batching in serverless | confirmed (not line-checked) | F19 RULE-29, 8.4, 8.8. | F19 8.4: persist on request path behind an interface. | D-11 |
| D3 delivery log volume, two dispatch paths | confirmed (not line-checked) | | F19 8.2, 8.5; add cost section. | D-11 |
| D4 F28 usage sink in Lambda | confirmed (not line-checked) | | F28 8.x usage, R-F28-2; remove SSE cache claim. | D-11 |
| D5 triple event write, trash cap bypass | confirmed (not line-checked) | | F04 5.1, RULE-24. | no |
| D6 list payload size | partly | ADR-010 and conventions mention `include`/`fields`; sparse fields not defined (conventions section 16 says "use include/fields"). | F04 4.1 list: previews + `include`. | D-12 |
| E1 RULE numbering, 24h vs 25h | confirmed | RULE-40 twice (l.1911-1912); undo 24 h (l.256, 1892) vs 25 h (l.2134, 2196). | F04 7, 9.9a, test 7 renumber and align. | no |
| E2-E4 hygiene | confirmed (not line-checked) | | F04 3.1; F19 l.94, 583 (ties to X2); F28 3.2 table. | no |
| F1 F04 scope | confirmed | F04 claims "nothing launches partially"; 35 units. | F04 section 1 and 13 rollout: core slice marker. | D-13 |
| F2 F19 scope; OAuth P2 vs launch | confirmed | Section 1 vs flags/units (l.1114). | F19 section 1, 13. | D-13 |
| F3 F28 scope; operator commands in `dq` | confirmed | U19-U22 `dq admin`, `dq dev`, `import local`. | F28 section 1, 8.8, 10. | D-13 / D-10 |
| F4 embedded OpenAPI drift | confirmed | Conventions top note already makes fragments the source and docs "derived": the drift is real because fragments are empty. | See D-14 and H1. | D-14 |
| F5 missing Alternatives/Risks sections | partly / rejected for the standard | `features/_TEMPLATE.md` (v2) has no such sections; each doc has "14. DECISIONS-NEEDED" with options. The external feature-spec standard is not repo-owned. Conventions has 16-17. | Optional: add short "Alternatives" and "Risks and limits" to each section 14. | no (low) |
| F6 not self-contained | partly | Template-driven docs use the shared glossary in `_CONVENTIONS-v2.md`; sibling IDs are the repo convention. Glossary of labels (X4, S9, I8) is a genuine gap for F19. | Link `_CONVENTIONS-v2.md` and add a labels list to F19 (see F7). | no |
| F7 undefined labels in F19 | confirmed (not line-checked) | | F19 section 2 add labels table. | no |
| F8 oversized cells, decision history in normative text | confirmed | F04 l.2175 row; "owner Nov 20" inline in rules. | Style pass only. | no |
| G1-G3 missing capabilities | rejected as defects; accept as non-goals | Not requirements in decided scope; the claims are about Linear/Jira from memory (unverified). G3 DCR point conflicts with D-F28-2 answered. | Add "Non-goals" bullets in section 1 of each doc. | no |
| H1 contract fragments empty | confirmed | `developer-platform.yaml` is the 5-line placeholder; 34 files, 167 lines total; `contract/examples/` empty; no `conformance/`, no `README.md`. | See "Contract tooling check" below. | D-14 |
| H2 no merge/lint/diff tool | confirmed | `draqen-api/tools` has only `codegen`, `lint-lines`; `cmd/dq/main.go` is `func main() {}`; `ci.yml` l.38 lints `contract/*.yaml` (fragments), l.62 `dq gen --check` placeholder, l.66 oasdiff `echo "TODO"`; `.spectral.yaml` is `rules: {}`. | Units exist (below); CI wiring fix. | D-14 |
| H3 openapi.yaml committed or generated | confirmed | Conventions top note: generated, not in repo. CODEOWNERS and ci.yml diff statements not re-checked (unverified). | Conventions top note; ci.yml. | D-14 |
| H4 contract ownership/naming | confirmed (not line-checked) | Listing shows `f21-data.yaml`, `f22-...` beside topic names. | Add `contract/README.md` (new file). | no |
| H5 F29 / examples / conformance | confirmed | Two F29 docs exist (`F29-code-reviews.md`, `F29-mock-coverage.md`); no `contract/conformance`; `examples/` empty. | Rename audit doc; U04 covers examples. | no |

## Contract tooling check ("5-line placeholders, no merge/lint/diff tool")

Verified true. Placeholders: 34 fragments, 167 lines. `draqen-api/tools/` has `codegen/README.md` and `lint-lines` only; no `tools/contract`. `cmd/dq/main.go` is an empty stub. CI lints unmerged fragments and the oasdiff step is a TODO. `.spectral.yaml` has no custom rules.

What the F28 plan already covers: U01 merge tool, U02 lint ruleset, U03 breaking gate and changelog, U04 examples/seed, U05 mock, U19 `dq contract merge|lint|diff`, U31 release pipeline drift check, U32 contract tests.

Missing (proposals only, not added to any plan; **now added as units, see the table above**):
- **P-U00 Foundation components**: fill `_base.yaml`/`common.yaml` with `Problem` (open `code`), `PageInfo`, pagination parameters, `IdempotencyKey` parameter, shared responses; owner F00. U01 lists "F2 `_base.yaml` stub" as a dependency but no unit produces the content.
- **P-U01b CI rewire**: lint the merged output, not fragments (`ci.yml` l.38); remove the `dq gen --check` placeholder or implement it; wire oasdiff. U03 covers the tool but not the workflow edit.
- **P-U02b Drift check**: generate the error-code list from `common.yaml` and compare to conventions section 7 (promised in conventions top note and section 17, no unit).
- **P-U04b Query conformance**: `contract/conformance/query/` (conventions section 5 promises it; F07 owner; no unit in F28).
- **P-U-paste**: paste the fragments from F04/F19/F28 section 4 into their `contract/*.yaml` after the cross-doc fixes (otherwise the paste copies known defects). Order: foundation, F19, F04, F28.
- **P-U-readme**: `contract/README.md` (roles of `_base`, `common`, `platform`; one naming rule).

## Summary

61 ids. Confirmed 50 (23 of them not line-checked), partly confirmed or reframed 7 (A18, A20, C3, C9, D6, F5, F6), already fixed 1 (C7), rejected 3 (G1-G3). Notable downgrade: A18 is medium, not high, because the explorer sends the token to the same origin only. Notable reduction: A20 and G3 conflict with owner answer D-F28-2 (DCR built but off).
