# Stage 6: Comprehension Test

**Target:** `docs/12-api-conventions.md` (FeatureRange lines 1-107, whole file; no DetailedRange)
**Reviewer:** `egm-comprehension` (completed). Read the target alone, no GoldfishContext, no standard.

## What this proposes

The document sets the conventions for Draqen's public REST API. The API follows Linear's API design and records where Draqen differs, marked "Draqen". It covers:
- base path, versioning and auth
- IDs, naming and pagination
- a JSON filter language with null-safe negative comparators
- write semantics: version and etag concurrency, idempotency, and workflow "gates"
- errors, rate limits and webhooks
- realtime sync, edge endpoints, a security checklist and SDKs
- two import paths (public API or a private bulk path)
- a "banned account" error that denies every data endpoint

## How the existing system works, per this document

- Clients call `/v1/...` with a Bearer token and a workspace. Responses use snake_case objects with `id`, timestamps and `archived_at`.
- Lists are cursor-paged as `nodes` plus `page_info`. Filters are JSON objects that are ANDed by default.
- Writes return `{success, issue, last_sync_id}`. Concurrency is controlled by `expected_version` and, for rich-text fields, per-field etags.
- A status change can fail with `422 gate_failed`. The client then retries the same PATCH with the missing fields.
- Errors use problem+json. Rate limits use a per-user leaky bucket with a cost model. Webhooks are HMAC-signed.
- Clients stay current through `last_sync_id`, SSE and `/v1/sync`.
- The server filters data by visibility predicates and denies data access for banned accounts.

The reviewer could not paraphrase the gate mechanism (section 6) with confidence. Its main concepts are not defined in this file.

## Findings

1. **Blocker.** Scope: section 6 Gates (line 45), "C17", "gate", "gate_type", "position", "rule_id of the first draft".
   - The document never says what a gate is, who configures it, or what `gate_type` values exist.
   - It doesn't explain "by position", what `prompt.can_override` does, or the "first draft" history.
   - It sends the reader to "F06 section 4.3 (normative)" with no link or title.
   - A fresh reader can't tell what triggers `gate_failed`, or how `extensions.gate` differs from `gates[]`. The sentence about superseding `rule_id` is changelog text, not a spec.

2. **Major.** Scope: undefined cross-references (F04, F05, F07, F12, F17, F19, F21, F23, F25, F28, C17, R8.3, RULE-40, RULE-42, ADR-007, ADR-008, ADR-010).
   - These IDs appear throughout (lines 3, 6, 33, 34, 43, 45, 70, 87, 105) with no index, link or one-line meaning.
   - Behavior is often delegated to them, for example "F17 owns" the sync API and "F25 7.11" defines the ban.
   - The reader can't tell which are specs, rules, decisions or features, and can't find them. The contract path on line 3 is given without a link.

3. **Major.** Scope: the baseline, "as Linear" or "Linear's model".
   - Many rules are defined only as "as Linear", including priority numbers (line 19), actor authorization semantics (line 9), the `every` comparator (line 30), plan multipliers (line 54), "Linear's headers" (line 55) and the `webhook_timestamp` and retry behavior.
   - The reader must know Linear's API to understand them, and Linear's docs are cited without URLs. "Read Nov 2026" means the facts may drift.
   - State the rule or link the exact Linear page.

4. **Major.** Scope: section 1 versioning (line 6).
   - "Additive changes only", "180 days and 2 minor releases", "minor releases" and `X-Draqen-Client` don't connect. The path is only `/v1`, so a "minor release" of the API is undefined. It isn't stated whether the longer or shorter limit binds.
   - The purpose of `X-Draqen-Client` and the `x-draqen-deprecated {since, sunset, replacement}` notation are unexplained.

5. **Major.** Scope: section 6 concurrency and etags (line 43).
   - Several rules are packed into one paragraph. It isn't clear when to use `expected_version` and when `expected_etag`, or what happens if both are sent.
   - `PUT` content endpoint takes `{ref}` while others take `{id}`; "ref" is undefined. `extensions.current {json, text, etag, editor}`: `editor` is undefined.
   - "Content saves bump version but never require expected_version" conflicts with "in PATCH", where PATCH on those fields might need both. Not stated whether the etag covers the field or the whole object.

6. **Major.** Scope: section 5 filtering (lines 28-34).
   - `any`, `some`, `every`, `none` are used as relation keys with no syntax example; the relation example doesn't show a to-many filter.
   - "Integration pass" and "F07 section 4.2" are history, not behavior. `IS DISTINCT FROM` assumes SQL knowledge; the mapping of `eqIgnoreCase` to null-safety is unclear.
   - Not stated whether the query language, JS local engine and "Go evaluator" are separate products or components.

7. **Major.** Scope: section 8 rate limits (lines 53-56).
   - The cost model is under-specified: what counts as "object" or "scalar", how `include` multiplication works, how 0.1 per scalar applies against the 10,000 cap. "Page size counts as declared (`first`), so small pages are cheap" is ambiguous.
   - Leaky bucket: refill rate and burst size not given. Quota sharing when a user holds both an API key and OAuth is not stated.
   - "Internal workspace" and "our plans" are undefined; plan names are mapped only by reference to doc 16. `X-Complexity` next to "cost" terminology looks like one concept with two names.

8. **Major.** Scope: section 14 import paths.
   - "Admin chooses per import": who and where is unclear. `bypass_gates` is used without definition (see finding 1).
   - "Exposed on the API as `origin`" conflicts with the earlier field list (`origin_source` and others); not stated whether `origin` is an object or a string.
   - `external_refs` is used on line 14 for old issue keys and on line 83 for origin data, undefined. "Importer engine" and "Migrated" label semantics are undefined.

9. **Major.** Scope: section 15 banned account.
   - It's unclear how a workspace or team becomes "banned" and what "licence ended" means. "Read-only grant", "scope" and "exempt billing/ban-status endpoints" are undefined.
   - "The three fields" for the SDK error are not named (probably `account_banned`, `data_extraction_prohibited`, `instruction`).
   - "Customer-hosted installs do not enforce this" is not explained. CLI "exits 4" has no table of exit codes.

10. **Major.** Scope: section 10 sync (line 70).
    - `/v1/events`, `/v1/events/poll` and `/v1/sync` are three mechanisms with no guidance on which to use. "Invalidations" aren't described (what the client does with `{type, id, sync_id}`).
    - `sync_id` vs `last_sync_id`, "retention", `resync_types` and `410 sync_expired` are unexplained; no retention period. `sections`, `teams`, `days` have no valid values. "Visibility-filtered" is described only through other docs.

11. **Major.** Scope: section 3 "Archived hidden" and "Every object" (line 17), line 41.
    - `archived_at` is required on every object, but nothing says what happens for non-archivable objects.
    - `DELETE` appears as a separate operation, but archive vs delete is not distinguished; whether delete is permanent, and what restore applies to, is not stated.

12. **Nit.** Scope: line 8 and section 1. Workspace precedence (`X-Draqen-Workspace` vs token's active workspace) not stated. "firebase-id-token" is a vendor product not introduced. API-key scopes `read/write/admin` undefined.

13. **Nit.** Scope: section 4. `first` is marked "**Draqen**" while Linear's values aren't given. `manual` and `sla_due` ordering undefined; "implicit id tie-break" only partly clear. `total_count` is not shown in the response shape.

14. **Nit.** Scope: section 7 errors. `validation_failed 400/422` and `entitlement_required 402/403` each give two statuses with no selection rule. `ratelimited` and `cost_exceeded` both return 429 and aren't distinguished. `type` values beyond one example are unspecified. `request_id` format differs between `X-Request-Id` and the example `req_...`.

15. **Nit.** Scope: section 9 webhooks. `Draqen-Timestamp` is in ms; `webhook_timestamp` has no unit, making the 60 s check ambiguous. "Models" used for resource types. `updated_from`, `organization_id` (vs "workspace"), `IssueSLA high_risk` and "`OAuthApp revoked`" unexplained. "Auto-disabled" has no threshold. "Decided Nov 16" dates are noise in a spec.

16. **Nit.** Scope: sections 11 and 12. Section 11 is an endpoint list with no behavior; the upload flow arrows have no verbs or request shapes. "Edge endpoints", `authz.Can`, "visibility predicates", "customer visibility predicates", "customer" and "text query language" are undefined. "OpenAPI explorer behind login in prod" has no stated reason.

17. **Nit.** Scope: terms. Bold "**Draqen**" is both the product name and a marker for "our addition"; later uses such as "**Draqen:** also `none`" don't show whether the marker covers the whole bullet or part. "DQ" in `DQ-123` is not explained as a team key.

## Severity totals

| Blocker | Major | Nit |
| --- | --- | --- |
| 1 | 10 | 6 |
