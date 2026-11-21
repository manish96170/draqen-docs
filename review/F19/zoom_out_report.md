# F19 Stage 5: Initial Zoom Out Review (condensed)

**Target:** `docs/features/F19-webhooks-api-keys-oauth.md` (full file, 1152 lines). **Standard:** zoom-out-standard.md.
**Reviewers:** `egm-zoom-out` (completed: 2 Blocker, 10 Major, nits), `egm-inventive-catalyst` (completed: 9 Major, nits).
Coverage: both read target, `12-api-conventions.md`, ADR-010. Neither read data-model 01/06, events catalog or addenda. No read denied. No codebase reuse search (read/glob only).
Condensed by the orchestrator.

## Zoom-out findings (ZO)
- ZO-B1 Blocker (security): app-actor privilege escalation. App-user role chosen by creator (`app_user_role_id` l.726, workspace key `app_user.role_id` l.709), no ceiling vs creator; `app_creation=members` (l.382); Free auto-active (RULE-35 l.857); any `oauth_app.manage` holder can consent actor=app (RULE-34); then `client_credentials` (RULE-37). Options: role ceiling at create/consent; only approvers assign role; both plus audit event (recommended).
- ZO-B2 Blocker (security): reveal-once secrets replayed via idempotency store. `Idempotency-Key` on every POST (l.111) incl. create webhook/key/rotate/app; store keeps response body up to 64 KB and is not user-scoped (conventions l.48); contradicts "never cached" (l.1038) and envelope encryption (RULE-5); OAuth requests also stored there (l.997). Options: exclude secret routes with `409 replay_unavailable`; store encrypted per-credential short TTL; make idempotency credential-aware (F00).
- ZO-M1 Major: `webhook.read` exposes stored delivery payloads needing higher opt-ins (l.233-236, 791, 830). Options: redact unless caller holds internal/level rights; never return payloads; document.
- ZO-M2 Major: URL change on opted-in hook can exfiltrate internal/restricted data (l.163, 827-828, 790-794; retries up to 7 h only recheck opt-ins). Options: URL change needs same atoms; rotate secret and cancel pending; clear `include_*` on URL edit (recommended) plus `CanSeeLevel` re-check at send.
- ZO-M3 Major: credentials can mint/rotate credentials (admin-scope keys, l.108, 333, 362-369). Options: first-party session only; track `created_via_key_id` with cascade revoke; policy `allow_key_minting_via_api` default false (recommended).
- ZO-M4 Major: in-process batching (key `last_used` 60 s, limiter 1 s/25 req, l.849, 941-949, 1008) breaks on serverless; premature optimisation. Options: persist on request path; two backends by profile; headers-only shadow mode first.
- ZO-M5 Major: delivery dedupe `ON CONFLICT (id, created_at)` on partitioned table can duplicate on replay; delivery-id seed inconsistent (l.94, 768, 923, 929). Options: deterministic `created_at` from event time and one seed; non-partitioned dedupe table; queue-level dedupe.
- ZO-M6 Major: delivery storage and write volume unjustified (payload per delivery, 20k rows/s target, two dispatch mechanisms SQS plus DB sweep). Options: store payload once per event/audience; drop S3 spill; single DB queue.
- ZO-M7 Major: contract defects: `WebhookPatch`/`OauthAppPatch` `allOf` Create makes fields required; closed `Problem.code` enum omits several codes; `Idempotency-Key` declared on one op only; objects lack `updated_at`/`archived_at`. Options: explicit patch schemas, open enum, shared parameter, CI drift check.
- ZO-M8 Major: too big and mixed altitude (five subsystems, 27 units, OAuth listed in scope but P2, code/SQL weeds). Options: split F19a/b/c; move section 8 to appendix; keep and mark P2.
- ZO-M9 Major: SSRF block list incomplete (0.0.0.0/8, 100.64.0.0/10, 192.0.0.0/24, 198.18.0.0/15, multicast, IPv4-mapped, NAT64, IMDS v6; proxy env vars). Options: allow only global unicast; extend list; plus egress proxy note.
- ZO-M10 Major: OAuth consent request not bound to a user session (RULE-42 l.864, l.996-998, unauthenticated authorize writes a row). Options: bind on first load; require sign-in before redirect; decision nonce.
- Nits: `listOauthGrants` exposure; cache purge "immediate" vs 30 s; garbled RULE-20 check order; no absolute refresh-token lifetime; no `registration_endpoint`; `custom_headers` storage; X-Forwarded-For definition; shared bucket across keys; fail-open/closed behaviour. Missing vs Linear/Jira: webhook event filtering, receiver IP docs, secret-scanning format, token introspection/DCR, per-use audit trail.

## Catalyst findings (IC)
- IC-1 Major: restricted/internal data leaks through delivery log and cached opt-in windows (hook cache 15 s, `CanSeeLevel` 60 s, retries up to 6 h; class B defaults). Options: gate `getDelivery.payload` and `redeliver`, no-cache recheck on retries (recommended); S3 pointer with per-delivery key; per-level allow-list.
- IC-2 Major: fan-out idempotency key can duplicate deliveries on replay (partition key `created_at`). Options: deterministic `created_at`; `delivery_dedupe` table; queue-level dedupe.
- IC-3 Major: limiter and batchers assume long-lived instances; 1-minute sweep keeps scale-to-zero DB awake; fail-open window. Options: two limiter backends; shared KV; declare containers-only for launch.
- IC-4 Major: system-pool paths bypass RLS and only `webhook_deliveries` has an RLS test. Options: typed `WorkspaceTx` wrapper; read-only role; per-endpoint tests.
- IC-5 Major: credential-management endpoints reachable by the credentials they manage; `oauth_app_id` on `WebhookCreate` unauthorised. Options: first-party session only; `created_by_credential_id` with cascade revoke; alarms only.
- IC-6 Major: over-scoped as one feature; SaaS plan logic in a self-hostable product. Options: split F19a/b/c and move incoming webhooks to rules; cut launch scope; re-sequence only.
- IC-7 Major: delivery write amplification. Options: shared payload store; lazy projection (breaks D-F19-4); shorter retention and encrypt.
- IC-8 Major: SSRF coverage narrower than goal; boolean `allow_private_targets` too coarse. Options: global-unicast predicate plus CIDR allow-list and egress proxy.
- IC-9 Major: missing capability vs Linear/Jira: event filtering, ordering contract, app assign/mention scopes, DCR/global client, key checksum format, outbound webhook action, per-key IP restriction.
- IC nits: Patch schemas inherit required fields; RULE-36 same successor within 10 s cannot work with hashed tokens; consent storage in `idempotency_keys`; 401 vs 403 check order; contradictory line 971; SQS/KMS/S3 portability; SaaS rate-limit defaults for self-host; route collision; `custom_headers` encryption.
