# Apply plan (second writer)

Apply after the owner answers DECISIONS-NEEDED.md. Section numbers are from the current originals; re-locate by heading and rule id, since another writer is renaming actor columns in features/data-model. Do **not** change decision text already answered in `features/DECISIONS-ANSWERED.md`. Mark each edit with the decision id. "(D-nn rec)" means apply the recommended option unless the owner chose otherwise.

## Order of application

1. **D-01 (idempotency)**: edit first, other docs refer to it.
2. **D-02, D-03, D-04, D-05, D-06, D-07, D-08** (security).
3. Mechanical fixes needing no decision (list below).
4. Contract and tooling (D-14).
5. Scope notes (D-13).

## 1. `docs/12-api-conventions.md`
- Section 6 Idempotency bullet: key scope = workspace + credential id + method + route (D-01 rec); reveal-once responses never stored (`replay_unavailable` or `secret: null`); remove "The key is not user-scoped"; remove open conflict X3 wording once F19 aligned.
- Section 6 Gates bullet: reword "retries reuse the key only if the body is identical" to "one key per attempt".
- Section 7 table: add `key_audience_mismatch`, `escalation_forbidden`, `registration_disabled` only if the owner confirms; keep "not a closed enum".
- Section 17 add row: contract merge and drift check state (see section 6 below); section 18 mark X3 resolved.
- Top note: state `openapi.yaml` is generated in CI (D-14 rec), merged file is what is linted.

## 2. `docs/features/F19-webhooks-api-keys-oauth.md`
- Section 3 l.111: replace "Idempotency-Key honoured on every POST" with the D-01 rule; l.563 `IdempotencyKey` parameter `maxLength` 255 and shared `$ref` to `common.yaml`.
- Section 4.2 create webhook, create key, rotate secret, create client secret ops (l.143, 336 `x-idempotent`): add `x-reveal-once: true`, remove `x-idempotent` replay of body.
- Section 4.2 `getDelivery`, `listDeliveries`; section 6 matrix row "list/get webhook, deliveries": add reader-side redaction (D-03).
- RULE-11 (add: URL/header edit clears `include_*`), RULE-12 (send and redeliver recheck), RULE-3 (per-type scope table), RULE-13/14/19 (erasure), RULE-8 and 8.2/R-F19-1 (event-time `created_at`, one id seed).
- RULE-1 (global-unicast only, proxy env ignored, header deny list, `allow_private_targets` instance-level).
- RULE-20/21 (uniform 401, IP limiter before lookup; optional HMAC per D-15).
- RULE-25, 34, 35, 37 and 4.3 `app_user.role_id` (l.709), `app_user_role_id` (l.726): escalation check via F02 `escalation_forbidden` (D-02); new policy `allow_key_minting_via_api` default false in section 3 `security_policy` and section 4.
- RULE-36 and 42, l.996-998, l.1001: bind consent request to the loading session in its own store, no "same successor" (new pair on grace, revoke the superseded one).
- RULE-45 / l.112: reword "far under 10,000 max" to the endpoints it covers.
- 8.5 l.971: replace `webhook_timestamp = now` with "projection time, unchanged on retry" (matches l.977).
- 8.4, 8.8, RULE-29, RULE-47: persisted counters behind interface (D-11).
- 8.6, section 11: `WorkspaceTx` wrapper and cross-workspace tests (D-09).
- Contract schemas in 4.x: explicit `WebhookPatch` and `OauthAppPatch`; `Problem.code` open string; `updated_at`/`archived_at` or narrow l.94 rule (X2).
- Section 2 add a labels table for I8, I-S1, S9, X4, X7, PART-M, SYS-ONLY, Class A/B (F7); section 1 resolve OAuth launch vs P2 (D-13).

## 3. `docs/features/F28-sdks-cli-mcp-explorer.md`
- Section 2.1 row `01 identity` (l.25), R-F28-4 (l.121), RULE-28 (l.582), CLI table l.788: consent for first-party clients, default scope `read`, workspace + audience binding (D-04).
- Section 3.1 `mcp_settings` l.98 and `tool_allowlist` default: **MCP off, read tools only, writes per tool** (D-05); section 6, 9.2 l.896, section 11 l.969, U26 and U25 text; tool annotations in 8.x `Tool`.
- RULE-31 and `mcp_usage_log.targets`: resolver suggestions and ambiguity candidates through the same visibility facade; drop or filter `targets`; `Tool.Atoms` derived from `operations.json` (A17).
- RULE-40 and 9.1 `ScalarHost` (l.526, 891-893): scoped short-lived explorer token, bucket by credential type, self-host and pin Scalar, CSP (D-06).
- Section 6 and R-F28-3: usage atoms (`api.usage.read` workspace, `subject=me` self only); RLS line for `api_usage_hourly`.
- RULE-9 (l.559): split `cost_exceeded` (never retry) from `ratelimited`; sample 8.5 l.742-746: replace with pointer to shared vectors, check signing string per RULE-19 and header timestamp; l.528 same.
- RULE-24/27: credential bound to host, http loopback only, strip Authorization on cross-host redirect (B5).
- l.876 and D-F28-2: instance flag `oauth.dcr` only; drop `mcp_settings.dcr_enabled`.
- Section 7 lint rules and 8.2: scope to conventions, exemption list (C5).
- 8.8 and U19-U22: move `dq admin|dev|import local` to ops binary (D-10).
- Section 3.2 and migration tags: one table of requested changes; fix `06_0300` vs `0300` (E4).

## 4. `docs/features/F04-issues-core.md`
- 4.2 table row `id` (l.219), RULE-36, D-F04-9 (l.2248), l.1987 draft flow: D-07.
- Section 4.12 Issue relations (l.714, 1586), 4.4 `moved_to` (l.247, 1315), 4.5 (l.262), template `payload` (l.325, 1437, 1680), RULE-3 (l.1854), RULE-2..4, 2.2 `keys.Resolve`: D-08 (no placeholders, actor-aware resolver, reserved retired keys).
- Section 6: add derived-values rule, counts per viewer, filter/sort validation; RULE-15 and 5.2 narrowing synchronous; RULE-30 merge preconditions (D-17); RULE-14/16/18 and 4.2 attachments (assignee/subscriber/file ownership, URL scheme allow-list).
- l.2113 and l.2105: `Idempotency-Key` per attempt (not `= id`); U14 "Idempotency-Key required" aligned with conventions (POST/PATCH, optional vs required decision); RULE-23 key length 1..255; slim batch results under 64 KB.
- 8.2 lock order and l.305/1850: `NextSyncID` last; batch chunk size; remove "2-5 ms" claim or mark unmeasured (D-11).
- Fix RULE numbering (RULE-40 duplicate l.1911-1912), undo window 24 h vs 25 h (l.2134, 2196, 9.9a, test 7), RULE-26 text, 4.2 RULE-19/18 citation.
- 4.4 and 4.12: add `comment` to `IssuePatch`, `expected_etag` to `RichText`, `expected_version` required in schema, `team` vs `team_id`, `maxItems` 20.
- Section 1 and 13: core slice marker (D-13); non-goals list (G1).

## 5. Other docs (small edits)
- `docs/adr/008-authorization.md`: addendum on the visibility backstop (D-09) and the derived-values rule (D-08).
- `docs/features/F02-members-roles-access.md`: note `escalation_forbidden` is also used by F19 (D-02).
- `docs/features/F03-workspace-teams-blueprints.md`: reserve retired team keys (D-08).
- `docs/features/F00-platform-kit.md`: idempotency middleware credential scope and reveal-once exclusion (D-01); `_base.yaml` shared components (see 6).
- `docs/adr/010-api-style.md`: X10 stale text; add a one-line pointer to conventions.
- `docs/features/F29-mock-coverage.md`: rename to avoid the duplicate F29 id (H5), update inbound links.
- `docs/tools/work-units/work-units.csv/.json` (via `build.py`): regenerate after units change.

## 6. Contract and tooling (D-14), proposals only
1. Foundation components in `draqen-api/contract/_base.yaml` and `common.yaml`: `Problem` (open `code`), `PageInfo`, pagination params, `IdempotencyKey`, shared responses.
2. Implement F28 U01 (merge) and U03 (diff); `.github/workflows/ci.yml` l.38 lint the merged output; l.62 and l.66 replace placeholders; `.spectral.yaml` custom rules (U02).
3. Paste fragments after the fixes above, in order `developer-platform.yaml`, `webhooks-apikeys-oauth.yaml`, `issues.yaml`.
4. New file `draqen-api/contract/README.md` (roles, naming rule); `contract/conformance/query/` (F07).
5. CI drift check: error-code list generated from `common.yaml` compared to conventions section 7.

## 7. Verification after applying
- `rg "Idempotency-Key honoured on every POST"` returns nothing.
- `rg "Default allow-list = every"` returns nothing.
- `rg "restricted: true"` in F04 returns nothing.
- Each of D-01..D-09 has a test line in the owning feature's section 11.
- Re-run Goldfish zoom-out on F19 and F28 only for the security rules (A9, A15, A16, B1, B2).
