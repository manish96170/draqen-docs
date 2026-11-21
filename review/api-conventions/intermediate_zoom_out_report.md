# Stage 8: Intermediate Zoom Out Review

**Target:** `docs/12-api-conventions.md` (full file, lines 1-107)
**Standard:** `zoom-out-standard.md`
**Reviewer:** `egm-zoom-out` (completed), given `zoom_out_report.md` as prior context.
**Prior report:** `<DRAQEN_ROOT>/review/api-conventions/zoom_out_report.md`

## Verdict

Context sufficiency passes. The document has not changed since Stage 5, so every Z1-Z11 concern still stands against the current text, and F19 drift has become more visible. The remaining problem is altitude and scope, not missing content. The document restates detail that belongs in feature docs, and it has begun to disagree with them.

Note: no edits were applied after Stages 6 and 7, so this stage confirms rather than measures mitigation.

## Coverage and limits

- Read: persona, standard, full target, Stage 5 report, ADR-010, `common.yaml`, F19 lines 1-120.
- Not read: F04 section 4, F28, `auth.yaml`, `billing.yaml`, `issues.yaml`, `webhooks-apikeys-oauth.yaml`, F19 past line 120.
- `grep` is denied, so no code-text search; `glob` only.
- Z5 (Linear's actual rate-limit figures) not re-verified, no web access. Stays unconfirmed.
- No read was denied.

## Stage 5 status

| Stage 5 item | Status | Evidence now |
|---|---|---|
| Z1 / C6: `openapi.yaml` missing | Open | Lines 3 and 79 still name it. `contract/` has per-feature YAMLs, `_base.yaml`, `common.yaml`, no `openapi.yaml`. `common.yaml` says it is merged into `openapi.yaml` by `tools/contract/merge` and is a placeholder (`paths: {}`). |
| Z2: `success`/`last_sync_id` vs F19 | Open | Lines 39-40 and 68 unchanged. F19 line 111: `Idempotency-Key` honoured on every POST; line 44 here says POST/PATCH. |
| Z3: error taxonomy | Open | Line 49 omits `sync_expired` and F19's codes (F19 line 114). F19 maps `entitlement_required` to 402 only; line 49 says 402/403. |
| Z4: webhook model list | Open | Line 61 still differs from F19's 22-type catalogue (F19 line 8). |
| Z5: Linear's numbers | Open, unverified | Lines 51-55 still say "Linear's numbers". |
| Z6: 60 s timestamp vs retries | Open | Lines 62-64 unchanged. |
| Z7 / C1: sections 14 and 15, second write path | Open | Lines 81-106 unchanged. |
| Z8 / C4: concurrency and sync mechanisms | Open | Lines 43 and 69-70 unchanged. |
| Z9 / C3: filter implementation detail | Open | Line 33 unchanged. |
| Z10, Z11: nits | Open | See nits below. |
| C2: cost model | Open, partly stale | F19 lines 59-61 define `Admit` with declared cost and `Settle` with actual cost. Line 56 says only "page size counts as declared", so the document no longer matches the design. |
| C5: webhook failure path | Open, partly stale | F19 line 8 lists redeliver, a delivery log and an `include_restricted` opt-in. Section 9 mentions only manual re-enable and `include_internal`. |

## Findings

### 1. Major: conventions page and duplicate spec at once, and the copies drift
- Scope: lines 6, 33, 43, 45, 56, 61, 64-65, 70, 83.
- It mixes cross-cutting rules with detail owned by F04 (RULE-40), F05, F06 (4.3), F07 (4.2), F17, F19, F28 (RULE-42). Each hand-copied rule is a second source of truth; Z2, Z3, Z4 and the F19 `Settle`/redeliver differences show the copies are already out of step.
- Simpler shape: state each cross-cutting rule once, in one line (envelope, error format, pagination, id forms, auth, rate-limit headers, concurrency and idempotency principle). Link to the owning feature for the rest. Add a line saying which source wins.

### 2. Major: sections 14 and 15 are the wrong scope, and section 14 adds a second write path
- Scope: lines 81-106.
- Section 14: private bulk path straight to services, `bypass_gates`, no rate limit, default for large imports. Gates, authz and audit can diverge between two paths; section 12's `authz.Can` rule does not cover it. Origin fields and the configurable "Migrated" label are importer and UI concerns.
- Section 15 describes SDK, CLI and MCP behaviour (`AccountBannedError`, exit code 4, MCP result shape, refusal list); that belongs in F25, F28, F21.
- Simpler shape: keep only the `account_banned` code, 403 status and exempt endpoints here. Use a single write path with a privileged internal client that can override gates under audit. Move the rest to the owning feature docs.

### 3. Major: the contract reference is still unresolved
- Scope: lines 3, 79. The document points at a generated file that does not exist. State that this document is normative until the merge exists and that `openapi.yaml` is a generated bundle; add a drift check (for example generate the section 7 code list from `common.yaml`).

### 4. Major: Linear-compatibility claims are not verified and hide Draqen's own choices
- Scope: lines 51-55, ADR-010 line 6 ("same numbers"). Several values (250 cap, cost formulas, plan multipliers) are Draqen choices; line 22 labels the 250 cap Draqen-specific. Verify figures against Linear's docs, label every deliberate difference **Draqen**, check `first=250` with the default `include` bound against the 10,000 cost cap, add a worked example.

### 5. Major: speculative mechanisms for a conventions page
- Scope: lines 22, 24, 29-34, 43, 69-70.
- Concurrency: three mechanisms (`expected_version`, per-field `expected_etag`, whole-resource `ETag`), hash recipe spelled out.
- Sync: four (SSE, `/events/poll`, `/sync`, `/sync/bootstrap`); serverless poll mode has no stated deployment need.
- Filters: over 20 string comparators and `none`; line 33 commits the server, a Go evaluator and a JS engine to identical null-safe semantics tied to the F12 text-query AST.
- Also `last`/`before` pagination and five extra `order_by` values.
- Define one concurrency and one sync convention here, link the rest. Ship a minimal comparator set (additions are non-breaking). Point line 33 at F07.

### 6. Major: webhook timestamp rule conflicts with the retry schedule
- Scope: lines 62-64. Retries at 1 minute, 1 hour, 6 hours; consumers reject `webhook_timestamp` older than 60 s, so they reject every retry unless the timestamp is refreshed per attempt; the document does not say. F19 has redeliver and `include_restricted`; section 9 omits both and mentions only manual re-enable.

### 7. Major: the error table is ambiguous
- Scope: line 49. `validation_failed` (400/422) and `entitlement_required` (402/403) each map to two statuses; omits `sync_expired` and F19's feature codes (F19 line 114). Use one status per code; state whether the list is open or closed and where it lives.

### Nits
- N1: Line 22 labels the 250 maximum **Draqen** but F19 treats it as ordinary. Line 6 "180 days and 2 minor releases": which binds?
- N2: Section 11 omits `/v1/oauth/revoke`, `/v1/openapi.json`, `/.well-known/oauth-authorization-server` (F19 line 107). Line 76 "Bearer only (no cookies)" vs F19 line 36 first-party session for OAuth consent and explorer; clarify Bearer-only applies to `/v1`.
- N3: Line 45 describes the gate-failure payload in detail with a "superseded draft" note; link to F06 4.3.
- N4: Section 13 repeats ADR-010 (JS and Go SDKs, ADR line 15; JS, Python, Go, ADR line 25). ADR-010 line 6 uses `pageInfo`/`lastSyncId`; this document uses snake_case; fix the ADR.
- N5: `Idempotency-Key` wording at line 44 differs from F19 line 111 (POST/PATCH vs every POST).

## Net assessment

The architecture is sound: REST plus Linear conventions follows ADR-010. The document is too large and too detailed for its job and carries content from other layers (sections 14 and 15). Removing duplicated detail and moving sections 14 and 15 out would fix most open issues. All Stage 5 concerns remain open, with C2 and C5 partly stale against F19.

## Severity totals

| Blocker | Major | Nit |
| --- | --- | --- |
| 0 | 7 | 5 |
