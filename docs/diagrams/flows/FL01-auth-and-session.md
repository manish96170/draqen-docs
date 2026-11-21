# FL01 Authentication and session flows

Features: F01 (primary), F02 (membership, seats), F19 (API keys, OAuth), F26 (host token handling). ADR-006. UI: `ui/shell.md` (standalone mode), `ui/preferences.md` (Account and security), `ui/admin-access.md` section 6 (Auth realms).

Common pipeline: credential -> `Authenticator` -> realm resolved from `(iss, aud)` (`auth.resolve_realm`) -> user/workspace/membership state -> `allowed_providers[member_type]` -> 2FA, IP allow-list, session max age -> `Principal` + `app.set_context`.

---

## 1. Embedded host token (Firebase) with JIT provisioning and single 401 retry

```mermaid
sequenceDiagram
    autonumber
    participant UI as draqen-app
    participant Host as Host dashboard
    participant API as Draqen API authorizer
    participant JW as JWKS cache
    participant DB as Postgres
    UI->>Host: getToken(false)
    Host-->>UI: Firebase ID token
    UI->>API: GET /v1/me with Bearer token
    API->>JW: verify RS256 kid, iss, aud, exp
    JW-->>API: ok
    API->>DB: auth.resolve_realm(iss, aud)
    API->>DB: find auth_identities by issuer and sub
    alt first request for this identity
        API->>DB: JIT link user, resolve membership, seat check
        DB-->>API: member active, member.joined
    end
    API->>DB: upsert user_sessions (new session only)
    API-->>UI: 200 principal and permissions snapshot
    UI->>API: later request, token expired
    API-->>UI: 401 token_expired
    UI->>Host: getToken(true)
    Host-->>UI: fresh token
    UI->>API: retry once
    API-->>UI: 200
```

**What the user sees:** nothing; the host is already signed in. First-time users without membership see an "ask an admin" screen (403 `no_membership`). A second 401 emits `draqen:auth-error` and the host re-logs in.

**What the system does:** verifies the token locally against cached JWKS (one refetch per 60 s per URI on unknown `kid`), resolves the realm, provisions on first sight under `pg_advisory_xact_lock` seat check, writes `user_sessions` once per new session (last-seen writes are batched).

**Touches:** tables `auth_realms`, `auth_identities`, `users`, `workspace_members`, `user_sessions`; events `auth.sign_in_succeeded`, `auth_identity.linked`, `member.joined` (source `sso_jit`), `seat.changed`; permissions none to authenticate (membership gate), `member.read` later; rules RULE-1, 2, 8, 10, 11, 13 (F01); client RULE-7 (F26).

---

## 2. Membership resolution, seat check and policy gates

```mermaid
flowchart TD
    A["Valid token and realm enabled"] --> B{"Active membership"}
    B -- yes --> G
    B -- no --> C{"Pending invitation for email"}
    C -- yes --> D["Redeem invitation"]
    C -- no --> E{"domain_join_rules match"}
    E -- "auto_join" --> D
    E -- "approval" --> P["Create pending membership and notify approvers"]
    E -- none --> X["403 no_membership"]
    D --> S{"Seat available under advisory lock"}
    S -- no --> Y["403 seat_limit_reached and seat.limit_reached event"]
    S -- yes --> M["Membership active, member.joined"]
    M --> G{"Realm member_type equals membership"}
    G -- no --> W["403 wrong_realm"]
    G -- yes --> H{"Provider in allowed_providers"}
    H -- no --> Z["403 provider_not_allowed"]
    H -- yes --> I{"2FA, IP allow-list, session max age"}
    I -- fail --> R["401 or 403 with reason code"]
    I -- pass --> OK["Principal ready"]
```

**What the user sees:** a clear error screen with an i18n reason (`auth.reason.<code>`), a "waiting for approval" page for pending members, or the app.

**What the system does:** applies the F01 RULE-11 order (membership, invitation, domain rule), checks seats before any activation, then the policy checks of RULE-17 to RULE-21 in the fixed order.

**Touches:** tables `workspace_members`, `invitations`, `domain_join_rules`, `workspaces.security_policy`; events `member.joined`, `member.join_requested`, `member.approval_denied`, `seat.limit_reached`, `auth.sign_in_failed`, `auth.ip_blocked`; permissions `invitation.manage` (approver), `member.invite`.

---

## 3. Local email and password with TOTP, lockout and refresh rotation

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant UI as Login view
    participant API as Auth API
    participant DB as Postgres
    U->>UI: email and password
    UI->>API: POST login
    API->>DB: ratelimit.Take per IP and per identifier
    API->>API: argon2id verify (dummy verify if unknown email)
    alt TOTP enabled
        API-->>UI: 200 mfa_required with mfa token
        U->>UI: 6 digit code
        UI->>API: POST mfa verify
        API->>DB: check step greater than totp_last_step
    end
    API->>DB: insert user_sessions and refresh token family
    API-->>UI: access token 15 min and refresh token
    UI->>API: refresh before expiry
    API->>DB: rotate refresh token, revoke family if reuse
    API-->>UI: new access and refresh tokens
```

**What the user sees:** email and password form, then a 6 digit code prompt, then the app. After repeated failures a generic "try again later" message, never account existence.

**What the system does:** same status, body and timing for known and unknown emails (RULE-3), argon2id `m=64 MiB t=3 p=1`, TOTP RFC 6238 with replay protection, 5 attempts per `mfa_token`, rotating refresh token sliding 30 days capped by `auth_time + session_max_age_s`.

**Touches:** tables `auth_credentials`, `user_sessions`, `auth_refresh_tokens`, `rate_limit_buckets`, `auth_signing_keys`; events `auth.sign_in_succeeded`, `auth.sign_in_failed`, `auth.account_locked`, `auth.refresh_reuse_detected`, `auth.two_factor_changed`; jobs `auth.revoke_sessions_for_member`.

---

## 4. Magic link and stub claim (customer)

```mermaid
sequenceDiagram
    autonumber
    participant C as Customer
    participant UI as Login or ticket page
    participant API as Auth API
    participant DB as Postgres
    participant M as Mail service
    C->>UI: enters email
    UI->>API: POST magic-link request
    API-->>UI: 202 always
    API->>DB: store sha256 of 256 bit code in auth_challenges
    API->>M: mail.Send template auth.magic_link
    M-->>C: email with link
    C->>UI: opens link page
    UI->>API: POST redeem with code
    API->>DB: single use check, bound to workspace, realm, email
    alt user is stub or placeholder
        API->>DB: identity.ClaimPlaceholder, seat check
        DB-->>API: member.placeholder_claimed
    end
    API->>DB: create user_sessions
    API-->>UI: session tokens
    UI-->>C: ticket list for own organisation
```

**What the user sees:** a "check your inbox" message regardless of whether the address exists; after clicking, a landing page with one button (redeem is a POST), then their tickets. Stubs created from earlier emails now become real accounts.

**What the system does:** code TTL 15 min max, single use. Claim only through a verified email equal to `users.email` (RULE-14); stubs never get a session otherwise (`account_not_claimed`). Seats only count after the claim.

**Touches:** tables `auth_challenges`, `users` (status `stub` to `active`), `workspace_members`, `customer_contacts`, `user_sessions`; events `member.placeholder_claimed`, `member.joined` (source `placeholder_claimed`), `auth.sign_in_succeeded`, `seat.changed`; mail template `auth.magic_link`.

---

## 5. SSO: OIDC code flow with PKCE and native SAML SP

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant API as Draqen auth
    participant IdP as OIDC or SAML IdP
    participant DB as Postgres
    B->>API: GET login by realm
    API->>DB: auth_challenges state, nonce, PKCE verifier (10 min)
    API-->>B: redirect to IdP
    B->>IdP: authenticate
    alt OIDC
        IdP-->>B: redirect with code and state
        B->>API: callback
        API->>IdP: token exchange with PKCE
        API->>API: verify ID token, nonce, at_hash
    else SAML
        IdP-->>B: POST SAMLResponse to ACS
        B->>API: ACS
        API->>API: verify signature covers assertion, one assertion, conditions
    end
    API->>DB: link identity, map groups to roles, JIT membership
    API->>DB: create user_sessions
    API-->>B: Draqen session cookie or tokens
```

**What the user sees:** redirect to the company login page, then back into Draqen at the relative `return_to` path.

**What the system does:** rejects XML signature wrapping and multiple assertions (RULE-30), `return_to` must be relative (RULE-31), identity linking by email only when verified and issuer trusted or domain verified (RULE-9), IdP groups sync only groups with matching `source` (RULE-15), SLO revokes sessions.

**Touches:** tables `auth_realms`, `auth_challenges`, `auth_identities`, `groups`, `role_assignments`, `user_sessions`; events `auth.sign_in_succeeded`, `auth_identity.linked`, `member.joined` (`sso_jit`), `auth.session_revoked` (SLO), `auth_realm.certificate_expiring`; permissions `realm.read`, `realm.manage`, `realm.test` (admin side).

---

## 6. API key and OAuth app authentication

```mermaid
flowchart TD
    A["Request with Bearer dq_ or dqo_"] --> B{"Prefix"}
    B -- "dq_" --> C["Format regex then sha256 lookup"]
    B -- "dqo_" --> D["Lookup oauth_grants access token"]
    C --> E{"Revoked, expired, owner suspended"}
    D --> E
    E -- yes --> F["401 invalid credential"]
    E -- no --> G["Intersect scopes with owner permissions and team restriction"]
    G --> H{"api_key_policy and IP allow-list"}
    H -- fail --> I["403 policy or ip_blocked"]
    H -- pass --> J["Principal actor user or app"]
    J --> K["Batch last_used_at and use_count every 60 s"]
```

**What the user sees:** API clients get 401, 403 or 404 for out-of-scope teams; admins see last-used data in Settings.

**What the system does:** keys are shown once, only the hash is stored (RULE-23 F19); rotate keeps the old key valid up to 24 h; creation checks `allowed_scopes`, `require_expiry`, `max_expiry_days`; owner removal invalidates keys within 30 s cache TTL.

**Touches:** tables `api_keys`, `oauth_apps`, `oauth_grants`, `app_users`; events `api_key.created|rotated|revoked|expiring|expired`, `oauth_grant.authorized|revoked`, `oauth_grant.reuse_detected`; permissions `apikey.personal.manage`, `apikey.workspace.manage`, `apikey.revoke.any`, `oauth.authorize`; job `tick-expiry`.

---

## 7. Instance break-glass and superadmin login

```mermaid
sequenceDiagram
    autonumber
    participant Op as Operator
    participant CLI as Break-glass CLI
    participant Boot as Bootstrap hook
    participant API as Instance auth
    participant DB as Postgres
    Boot->>DB: first boot creates instance_admins row from secret ref
    Op->>API: POST /instance/login
    API->>DB: instance_auth_realms and instance_admins check
    API-->>Op: force password rotation and TOTP enrolment
    Op->>API: complete MFA
    API-->>Op: instance token aud draqen-instance
    Note over Op,CLI: Lost IdP or lockout
    Op->>CLI: break-glass command with deployment credential
    CLI->>DB: create short lived instance session
    CLI->>DB: audit auth.break_glass_used
    Op->>API: console actions without tenant data permissions
```

**What the user sees:** a separate `/instance/login` page; first login forces a new password and TOTP before any console page.

**What the system does:** instance tokens never carry `app.workspace_id` (RULE-33), always require an MFA claim, and are blind to tenant data; break-glass is audited in both logs and fails closed if the secret parameter is missing.

**Touches:** tables `instance_auth_realms`, `instance_admins`, `instance_audit_log`; events `auth.break_glass_used`, `instance_admin.granted|revoked`; permission `instance.console.access`.
