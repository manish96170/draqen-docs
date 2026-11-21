> **ALL RESOLVED Nov 20 (batch 15).** The owner answered "take your picks" for D-01..D-19: **option (a) of every item was applied** (D-04 first-party consent, D-05 MCP off with read-only default and per-tool writes, D-16 DCR instance flag only, D-17 refuse across customers). The text below is kept as the question record. Answers and application: `features/DECISIONS-ANSWERED.md` batch 15 and `RESOLUTION.md` (status section). Open: nothing in this list.

# Owner decisions needed (F04 / F19 / F28 / contract)

Ordered by security severity. Defaults follow the repo rule: **all features off by default** (MCP write tools off, DCR off, key minting through the API off). Claims about Linear, Jira and the MCP spec are from reviewer recall and are unverified. "Work units" names the units that change; I propose changes only, no plan was edited.

## Security-critical (decide first)

### D-01 Idempotency and reveal-once secrets (CRITICAL) **[RESOLVED: (a)]**
Finding B1, C1. F19 l.111 honours `Idempotency-Key` on every POST and stores the response for 24 h. Secret-bearing creates (webhook secret, API key, client secret) are therefore persisted in `idempotency_keys` and replayed to any credential in the workspace (conventions section 6: key is not user-scoped). OAuth request state also lives in that table.
- (a) **Recommended:** responses carrying a reveal-once secret are never stored; replay returns the object with `secret: null` or `409 replay_unavailable`. Scope the key to workspace + credential id. Move OAuth request state to its own short-lived store.
- (b) Store encrypted, per-credential, TTL 5 min.
- (c) Credential-aware scope in F00 only.
Effect: F00 idempotency middleware (owner of change), F19 units for webhooks/keys/OAuth, F04-U14 (batch key requirement), conventions section 6, X3. Also decide: one key per attempt for gate retries (F04 l.2113 `Idempotency-Key = id` is wrong) and a 1..255 length everywhere.

### D-02 App role ceiling and credential minting (CRITICAL) **[RESOLVED: (a)]**
B2, B3. App user role is chosen at create with no ceiling (F19 l.709, 726); on Free apps auto-activate; any `oauth_app.manage` holder can consent `actor=app` (RULE-34) and then use `client_credentials` (RULE-37). F02 already has `escalation_forbidden` (403, "grantor would grant atoms they do not hold").
- (a) **Recommended:** reuse the F02 escalation check at app create, key create, consent and role change; role assignment is approver-only; audit event; policy `allow_key_minting_via_api` default **false** (admin keys cannot mint keys, apps or webhooks; first-party session only).
- (b) approver-only role assignment, no policy.
- (c) admin-only app creation at launch.
Effect: F19 key/OAuth units (F19-04, OAuth units), F02 (shared check), policy registry in 01.

### D-03 Webhook payload visibility (CRITICAL) **[RESOLVED: (a)]**
A9, A10, A11. `getDelivery` returns the stored payload to any `webhook.read` holder although it was projected under another person's `include_internal` / `include_restricted` opt-in. URL change keeps opt-ins (RULE-11 only emits an event). Team admins can subscribe to workspace-level types.
- (a) **Recommended:** payload and `response_excerpt` redacted unless the reader holds the opt-in atoms and level access; URL or custom-header edits clear `include_*` (re-enable requires the enabling atoms); per-type scope table; re-check visibility at send and redeliver; encrypt stored payloads, erasure path.
- (b) Rebuild payload per reader on demand (conflicts with D-F19-4, rebuilt payloads leak newer data).
- (c) Owner-only reads of payloads.
Effect: F19-08 fan-out, delivery read handlers, F19 test plan, F22 erasure hook.

### D-04 First-party OAuth clients auto-approved (HIGH) **[RESOLVED: (a)]**
A15. `dqc_cli` and `dqc_mcp` are seeded "auto-approved", wildcard loopback ports, CLI default scope `read write`, no workspace or audience binding between `/mcp` and `/v1`.
- (a) **Recommended:** consent screen for all clients (remembered per workspace), grant bound to one workspace and an audience (RFC 8707 style), default scope `read`, write needs explicit consent.
- (b) auto-approve `read` only.
- (c) API keys only for MCP at launch.
Effect: 01 identity OAuth (request R-F28-4), F28-U17, U27, U28; F19 RULE-35.

### D-05 MCP write tools default (HIGH, rule violation) **[RESOLVED: (a)]**
A16. F28 l.98: default allow-list is every read and every write tool (including `delete_comment`, `save_customer`), while untrusted content (customer text, email) reaches the same agent.
- (a) **Recommended and required by repo rule:** MCP disabled by default; once enabled, **read tools only**; each write tool is opted in per tool; tool annotations (read-only, destructive) published; new tools enter off.
- (b) a small safe-write set on.
- (c) ship read-only MCP at launch, write in a later release.
Effect: F28-U26 (settings default), U25/U26 split, U23 annotations, UI 9.2, tests; `mcp.settings_changed` payload.

### D-06 Explorer token (MEDIUM, reframed) **[RESOLVED: (a)]**
A18. RULE-40 sends the session token to the **same origin only**; Scalar is a bundled library, not a remote renderer. Remaining risk: a library bug or XSS gets the full session token; bucket choice relies on a client header.
- (a) **Recommended:** short-lived scoped explorer token (read by default, write after the guard toggle), bucket chosen by credential type, Scalar self-hosted and version-pinned with a CSP.
- (b) separate-origin iframe.
- (c) static reference only (no try-it).
Effect: F28-U29, U09 (token endpoint), 01.

### D-07 Client-supplied issue `id` (HIGH, tenant existence oracle) **[RESOLVED: (a)]**
A1. Same `id` returns the existing issue or `409 id_in_use`; draft upsert by client `draft_id` has the same shape; D-F04-9 allows client ids.
- (a) **Recommended:** client id is only an idempotency token (stored with workspace + actor), server generates the primary key; a collision on an unreadable row returns a generic `409` with no body; lookup runs inside the RLS transaction.
- (b) client ids only for the first-party UI.
- (c) keep, with an offline-replay exemption.
Effect: F04-U07 create, F05, F26 offline queue (ADR-012 uses client id for optimistic rows, so (a) needs a client-id to server-id map in the sync engine). Check whether `issues.id` is globally unique (unverified).

### D-08 One visibility rule ("404 for invisible") (HIGH) **[RESOLVED: (a)]**
A2, A3, A5, A8, A17. Rule: any derived value, join, filter hop, count, placeholder, `moved_to` or suggestion uses the viewer's predicate or is omitted. Today F04 returns `restricted: true` placeholders and `moved_to`, resolver takes no actor, narrowing may finish asynchronously.
- (a) **Recommended:** strict omit, no placeholders, per-viewer counts, filter/sort/search validated against the actor's field registry, narrowing completes in the originating transaction (cascade cap) or the issue is hidden until done, retired team keys reserved.
- (b) opaque counts only.
- (c) placeholders gated by an atom.
Effect: F04-U08, U09 resolver, U15, F07, F03 (key reservation), F28-U24/U25, F22 narrowing job.

### D-09 Database backstop for visibility (MEDIUM) **[RESOLVED: (a)]**
A4, A12. (a) **Recommended:** `VisibleIssues` typed query for app code plus restrictive RLS or security-barrier view for customer and level rows; a `WorkspaceTx` wrapper for system-pool code. (b) type only. (c) lint and fuzz as today. Effect: ADR-008 addendum, F22, F04 section 8, all list units.

## Cross-doc and scope

### D-10 `dq` operator commands (MEDIUM) **[RESOLVED: (a)]**
B6, F3. `dq import local`, `dq admin`, `dq dev` run in the end-user CLI and can bypass gates and authz. (a) **Recommended:** separate ops binary (`draqen-ops`); `dq` is API-only. (b) keep with import grant and audit. (c) dev profile only. Effect: F28-U19, U20, U22.

### D-11 Serverless profile (MEDIUM) **[RESOLVED: (a)]**
D1, D2, D3, D4. Pick the launch targets (Lambda and container). (a) **Recommended:** design for Lambda; batching behind interfaces, per-request persisted counters, emit-then-aggregate usage, `NextSyncID` last (conventions section 10 already decided), batches chunked (50) and gaps allowed. (b) two backends. (c) shadow mode. Effect: F04-U14, F19 limiter units, F28-U09/U26, F27.

### D-12 Rich-text versus scalar conflict keys; list payload size (LOW) **[RESOLVED: (a)]**
C3, D6. Recommend: keep per-field etag (already decided), document that scalar PATCH never requires the content etag; list returns previews, full text via `include`.

### D-13 Scope split (MEDIUM) **[RESOLVED: (a)]**
F1, F2, F3. (a) **Recommended:** F04 core slice then fast-follow; F19 split into F19a webhooks/keys, F19b OAuth (P2), F19c rate limiter; F28 segmented by audience (SDK + MCP read + explorer first). (b) P0/P1/P2 per unit. (c) split into new docs. Effect: `18-parallel-build-plan`, `19-build-order`, `work-units.csv`.

### D-14 Contract source of truth (HIGH for build) **[RESOLVED: (a)]**
F4, H1, H2, H3. (a) **Recommended:** fragments are the only contract; `openapi.yaml` generated in CI, not committed (matches conventions top note); CI lints the merged file; embedded YAML in feature docs reduced to an appendix generated or pasted once, then marked non-normative. (b) commit and drift-check. (c) bespoke Go tool only.
Effect: F28-U01..U04 order first; add proposals in RESOLUTION.md (foundation components, CI rewire, drift check).

## Smaller owner-level choices
- D-15 **[RESOLVED: (a)]** Incoming webhook auth: (a) **Bearer plus optional HMAC, uniform 401** and IP limiter before lookup; (b) URL token.
- D-16 **[RESOLVED: (a)]** DCR: keep decided "built, off, instance-level flag only"; drop `mcp_settings.dcr_enabled`.
- D-17 **[RESOLVED: (a)]** Merge across customers (A6): (a) **refuse unless same customer or elevated atom**.
- D-18 **[RESOLVED: (a)]** Webhook delivery storage (D3): (a) **shared payload per event and audience, single queue**.
- D-19 **[RESOLVED: (a)]** Roadmap items G1-G3: record as non-goals in section 1 of each doc (no owner action unless you want any added).
