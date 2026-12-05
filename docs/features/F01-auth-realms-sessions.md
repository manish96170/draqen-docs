# F01 Authentication, auth realms and sessions (feature doc v2)

Status: ready to build. Owner modules: `internal/auth` (+ sub-packages), `cmd/authorizer`, UI `src/features/auth/`, `src/features/admin-access/realms/`, `src/features/preferences/security/`. Written against `_CONVENTIONS-v2.md`.
Inputs read: ADR-003, 006 (+ amendment Nov 17), 008, 011; `data-model/00`, `01` (3.0-3.9, 3.20-3.22, 3.28, 4.1.1, 4.6), `06` 13.8 (rate limit buckets), `99-reconciliation.md` (R9, R22, S9, S16, T1), `catalogs/permissions.md` + `addenda/01-permissions.md`, `catalogs/events.md` + `addenda/01-events.md`, `12-api-conventions.md`, `15-performance-budget.md`, `16-editions-and-plans.md`, `ui/admin-access.md`, `ui/preferences.md`, `ui/shell.md`.

---

## 1. Summary and scope

### 1.1 What this feature is
Everything between "a request arrives with a credential" and "a verified `Principal` + DB context (`app.set_context`) exists", plus the flows that mint credentials:
1. **Credential verification** (the `Authenticator`): Firebase ID tokens (JWKS), generic OIDC ID tokens, Draqen-signed session tokens (local, magic link, SAML, OIDC browser flow), `dq_` API keys, `dqo_` OAuth access tokens, view-as tokens (verify only), instance-admin tokens.
2. **Login flows** for standalone mode: local email + password (argon2id) + TOTP, magic links, OIDC code flow (PKCE), native SAML 2.0 SP, password reset, invitation redeem.
3. **Provisioning**: JIT provisioning, identity linking, membership mapping (invitation, `domain_join_rules`, placeholder/stub claim, IdP groups), seat check.
4. **Workspace security enforcement** (`workspaces.security_policy`): 2FA, allowed providers per member type, SSO-required domains, IP allow-list, session max age, API key policy, OAuth policy.
5. **Sessions/devices** (`user_sessions`), refresh tokens, revocation, sign out everywhere, SAML SLO.
6. **API keys, Applications (actor authorization), app users**.
7. **Instance super-admin realm** (`instance_auth_realms`, `instance_admins`, `/instance/login`).
8. **Host <-> `<draqen-app>` token handling** (`getToken`, single 401 retry, `draqen:auth-error`).
9. **Authorizer Lambda** with caching, login-related audit, rate limiting.
10. **UI**: standalone login views, realm selection, 2FA setup, personal API keys, sessions, connected accounts, admin Auth realms page, instance login.

### 1.2 Launch scope vs later
| Area | Launch | Later (flag) |
|---|---|---|
| Providers | `firebase`, `oidc` (bearer + browser flow), `local` + TOTP, `magic_link`, `saml` (native SP) | SCIM (Enterprise; owned by F02, Phase 3 beside SAML, owner-approved Dec 5 2026, batch 44; not written yet), WebAuthn/passkeys (out, D-F01-9) |
| Keys | personal + workspace API keys | `mcp` kind keys (F-mcp creates through `apikey.Create`) |
| OAuth | full spec here, shipped behind entitlement `oauth_apps` and flag `auth.oauth_apps` (data model marks P2) | public app marketplace |
| Instance admin | instance realm + login + break-glass CLI | read-only operator split |
| Sessions | list/revoke, sign-out-everywhere, admin revoke | trusted devices, geo-velocity alerts |

### 1.3 Out of scope
Roles/permission evaluation (`authz`, F-access), member/invitation CRUD and Members UI (F-members; this feature only *redeems* invitations during login), view-as issuing and elevation (access tools), SCIM (owned by F02), customer visibility predicates, the Workspace security editor page (`ui/admin-workspace.md` 6; this doc owns the API and enforcement, that page owns the form), email provider plumbing (06), billing/seat pricing (06).

### 1.4 Links
UI: `ui/admin-access.md` section 6 (Auth realms page), `ui/preferences.md` ("Security & access"), `ui/shell.md` (standalone mode). ADRs: 003 (iframe `postMessage` token passing), 006 + amendment, 008, 011 (authorizer function). Data model: `01` 3.1.1, 3.3-3.8, 3.20-3.22, 3.28, 4.1.1, 4.6; `06` 13.8 `rate_limit_buckets`.

---

## 2. Dependencies

### 2.1 Interfaces consumed
| From | Interface | Assumption |
|---|---|---|
| F3 core kit | `db.Tx(ctx, role, fn)`; `db.AuthTx(ctx, fn)` (role `draqen_auth`, BYPASSRLS limited to `auth.*` functions) | `app.set_context(ws, user, member_type, actor_type)` is the first statement of tenant transactions (01 3.0.1) |
| F3 | `outbox.Emit(tx, evt Event) error`; `audit.Write(tx, AuditRow)` | events from catalogue names only |
| F3 | `entitlements.Has(ctx, ws uuid.UUID, key string) bool` | keys `auth_realms`, `api`, `oauth_apps` |
| F3 | `secrets.Seal(ctx, plain []byte, aad string) ([]byte, error)`, `secrets.Open(ctx, sealed []byte, aad string) ([]byte, error)` | KMS/KEK envelope (06, D-auto-9); used for `secret_enc`, `totp_secret_enc`, SAML/signing private keys |
| 06 | `ratelimit.Take(ctx, subjectKind, subjectID, dimension string, cost float64) (Result, error)` over `rate_limit_buckets` | request: new `subject_kind='identifier'` (section 3.4) |
| 06 | `billing.SeatPolicy(ws)`; 01 SQL `identity.seat_units(ws)`; `entitlements` key `members.max` | seat check before every activation (01 4.1.1) |
| 06 | `mail.Send(ctx, MailIn{To, TemplateKey, Locale, Vars}) error` | templates `auth.magic_link`, `auth.email_otp`, `auth.password_reset`, `auth.link_identity`, `auth.new_device` (this feature supplies the template files) |
| 01 | `identity.CreateStub`, `identity.SetMemberCustomer`, `identity.ClaimPlaceholder(ctx, tx, ws, userID)` (3.2.1), `auth.redeem_invitation(token_hash)` (SECURITY DEFINER), `auth.resolve_realm(iss, aud, hint_ws)` | as in data model |
| 01/F-access | `authz.Snapshot(ctx, ws)` reads `workspaces.authz_version` | not used by authentication except API-key scope intersection (section 8.7) |
| F-access | view-as token issuer | this feature only **verifies** tokens of `typ=view_as` (claims `act_as`, `view_as_session_id`) |
| host app | `el.getToken(forceRefresh?: boolean): Promise<string \| null>` | ADR-006 |

### 2.2 Interfaces provided
```go
package auth // internal/auth

type ActorType string // user | api_key | app  (S9 vocabulary; share_link never authenticates here)

type Principal struct {
    ActorType      ActorType
    UserID         uuid.UUID
    WorkspaceID    uuid.UUID   // zero for instance principals
    MemberID       uuid.UUID
    MemberType     string      // internal | customer | guest
    RealmID        uuid.UUID   // zero for api keys / oauth tokens
    Provider       string      // firebase|oidc|saml|local|magic_link|apikey|oauth|instance
    SessionID      uuid.UUID   // user_sessions.id; zero for keys/tokens
    KeyID          uuid.UUID   // api_keys.id
    GrantID        uuid.UUID   // oauth_grants.id
    Scopes         []string    // read|write|admin (+ app:actor); nil = full (human session)
    TeamIDs        []uuid.UUID // team restriction of key/grant; nil = none
    AuthTime       time.Time
    AMR            []string    // pwd, otp, recovery, mfa, magic, fed, hwk
    MFA            bool
    ViewAsID       uuid.UUID   // set for view-as tokens (read-only)
    Client         string      // web|embedded|pwa|cli|mcp
    IP             netip.Addr
    IsInstance     bool
}

type Authenticator interface {
    // Authenticate never touches RLS tables except through draqen_auth functions.
    Authenticate(ctx context.Context, r AuthRequest) (Result, error)
}
type AuthRequest struct{ Authorization, WorkspaceHint, Client, UserAgent string; IP netip.Addr; Route RouteInfo }
type Result struct {
    Status  string     // ok | unauthenticated | forbidden
    Reason  string     // reason code (section 7.2); empty when ok
    P       *Principal // set when ok
    CacheTTL time.Duration
}
func FromContext(ctx context.Context) (Principal, bool)   // set by middleware auth.Middleware
func MustPrincipal(ctx context.Context) Principal
func RequireStepUp(p Principal, maxAge time.Duration) error // returns problem 401 reauth_required
func RequireSession(p Principal) error                      // rejects api_key/app principals (key mgmt endpoints)
```
```go
package provision // internal/auth/provision
type Outcome struct{ Member Member; Created bool; Source string; Pending bool }
func Resolve(ctx context.Context, in Claims, realm Realm) (Outcome, error) // JIT, link, claim, join rules; section 8.4
func SyncIdPGroups(ctx context.Context, tx pgx.Tx, ws, userID uuid.UUID, source string, groups []string, m []GroupRoleMap) error
```
```go
package apikey // internal/auth/apikey (used by F-mcp, importers, CLI)
func Create(ctx context.Context, tx pgx.Tx, in CreateIn) (key KeyView, secret string, err error) // secret returned once
func Verify(ctx context.Context, raw string) (KeyRecord, error)
```
REST: section 4 (all public auth endpoints, `/v1/me/*` security endpoints, keys, OAuth, realms, instance auth). Events: section 5. Store entities: none (security data is never put in the sync store, section 9.3).

---

## 3. Data

### 3.1 Tables used (all owned by `01-identity-access.md`; never redefined here)
`workspaces` (3.1: `security_policy`, `authz_version`), `users` (3.2), `auth_identities` (3.3), `local_credentials` (3.4), `auth_realms` (3.5), `saml_realm_config` + `saml_certificates` (3.5.2), `auth_challenges` (3.6), `user_sessions` (3.7), `domain_join_rules` (3.8), `workspace_members` (3.9), `invitations` (3.10, read/redeem only), `app_users` (3.20), `api_keys` + `api_key_teams` (3.21), `oauth_apps`, `oauth_grants`, `oauth_auth_codes`, `oauth_tokens` (3.22), `instance_admins`, `instance_auth_realms` (3.28, T1), `groups`/`group_members` (IdP groups). From 06: `rate_limit_buckets` (13.8), `audit_log`, `outbox`.

### 3.2 Requests to other domains (new columns / tables; owner decides names, this doc uses them)
| # | To | Request | Reason |
|---|---|---|---|
| Q1 | 01 `local_credentials` | `totp_last_step bigint null` | TOTP replay protection (a code is accepted once) |
| Q2 | 01 `auth_challenges` | extend `purpose` check with `saml_request`, `saml_assertion`, `oidc_state`, `mfa_login`, `link_identity`, `invitation_redeem`; make `email` nullable; add `payload jsonb not null default '{}'` (schema 8.3), `user_id uuid null`; make `workspace_id`/`realm_id` nullable and add `instance_realm_id uuid null` with `CHECK ((realm_id IS NOT NULL) <> (instance_realm_id IS NOT NULL))`; instance rows readable only by `draqen_auth` | SAML/OIDC state, replay cache, MFA step, instance login |
| Q3 | 01 new table `session_refresh_tokens` | `id uuid pk, workspace_id uuid, session_id uuid (composite FK user_sessions cascade), family_id uuid, token_hash bytea unique, expires_at timestamptz, used_at timestamptz null, rotated_to_id uuid null, revoked_at timestamptz null, created_at`; index `(workspace_id, session_id)`, `(expires_at)`; RLS tenant (redeem through `auth.redeem_refresh(token_hash)` SECURITY DEFINER) | refresh with reuse detection for Draqen-signed sessions |
| Q4 | 01 new instance table `auth_signing_keys` | `kid text pk, alg text check ('EdDSA'), public_jwk jsonb, private_key_enc bytea, status text check in (pending,active,retiring,retired), not_before, retire_after timestamptz, created_at`; readable by `draqen_auth` only | Draqen-signed session/instance/view-as tokens, `GET /v1/auth/jwks` |
| Q5 | 01 new instance table `instance_sessions` | `id uuid pk, user_id uuid fk users, realm_id uuid fk instance_auth_realms, session_key bytea unique, ip inet, user_agent text, auth_time timestamptz, expires_at timestamptz (8 h), absolute_expires_at timestamptz (24 h), revoked_at timestamptz null, created_at`; reachable by `draqen_auth`, `draqen_instance` | instance sessions have no workspace, cannot use `user_sessions` |
| Q6 | 01 `user_sessions` | `amr text[] not null default '{}'`, `mfa_verified_at timestamptz null`, `provider text not null default ''` | step-up and "2FA satisfied" decisions, device list label |
| Q7 | 01 `auth_realms.config` JSON schema v1 | additive keys documented in 8.1: `accept_bearer`, `discovery_url`, `allowed_algs`, `jwks_uri`, `pkce`, `allow_idp_initiated`, `trust_email` | no column change |
| Q8 | 06 `rate_limit_buckets` | allow `subject_kind='identifier'` (sha256 of normalised email or username) and dimensions `endpoint:auth.*` | brute-force limits per account |
| Q9 | 06 instance config registry | keys `auth.trusted_issuers` (string[], issuers whose verified email may link to existing users without confirmation, default: realms' Firebase project of the host), `auth.break_glass_enabled` (bool, default **false on every profile**, Nov 17), `auth.allow_private_idp_hosts` (bool, default false) | section 7 RULE-9, RULE-33 |
| Q10 | 06 registry | job kinds `auth.gc_sessions`, `auth.rotate_signing_keys`, `auth.purge_tokens`; retention keys; see section 13 | R18 |

### 3.3 Hot queries and indexes they rely on
| Query | Index (owner 01) |
|---|---|
| API key lookup by hash (every key request, cached 30 s) | unique `api_keys(key_hash)` |
| OAuth token lookup | unique `oauth_tokens(token_hash)` |
| Identity lookup `(provider, issuer, subject)` | unique on `auth_identities` |
| Realm candidates by `(issuer, audience)` | partial index on `auth_realms` |
| Membership by `(workspace_id, user_id)` | unique on `workspace_members` |
| Revocation check by `(workspace_id, session_key)` | partial index `WHERE revoked_at IS NOT NULL` on `user_sessions` |
| Rate limit | PK `(subject_kind, subject_id, dimension)` |
| Domain rule by email domain | unique `(workspace_id, domain, member_type)` |

### 3.4 Migration ordering
This feature adds no migrations of its own; it depends on 01's migration set plus Q1-Q6 (which 01 owns as one migration `identity/<ts>_auth_support.sql`), `06` Q8. Order: 01 base -> Q1-Q6 -> seeds (default realms, section 13) -> `auth_signing_keys` first key generated at first boot (`cmd/server migrate`, idempotent).

---

## 4. API contract

Conventions: `12-api-conventions.md`. Public endpoints (`security: []`) are served by the same router but skip the authorizer (API Gateway route without authorizer). Extensions per operation: `x-draqen-permission`, `x-draqen-entitlement`, `x-draqen-rate-cost`, `x-draqen-api-scope` (read|write|admin, the key/OAuth scope required), `x-draqen-step-up` (seconds the `auth_time` must be within, section 7 RULE-24), `x-draqen-audit`. Error codes: `unauthenticated` 401, `forbidden` 403, `validation_failed`, `not_found`, `conflict` (409, `expected_version`), `ratelimited` 429, `entitlement_required`; `gate_failed` is never produced here (no gates in auth) and is listed only for client completeness. Reason codes in `extensions.reason`: section 7.2. Idempotency: `Idempotency-Key` honoured on `POST /v1/api-keys`, `/v1/oauth-apps`, `/v1/app-users`, `/v1/auth-realms`; login endpoints are not idempotent by design.

The complete fragment is the **last block of this section** (`contract/auth.yaml`).

### 4.1 Endpoint index
| Group | Endpoints |
|---|---|
| Discovery (public) | `GET /v1/auth/realms`, `POST /v1/auth/discover`, `GET /v1/auth/jwks` |
| Local and MFA (public) | `POST /v1/auth/password/login`, `POST /v1/auth/mfa/verify`, `POST /v1/auth/password/forgot`, `POST /v1/auth/password/reset` |
| Magic link and invites (public) | `POST /v1/auth/magic-link/request`, `POST /v1/auth/magic-link/redeem`, `POST /v1/auth/invitation/redeem` |
| OIDC browser flow (public) | `GET /v1/auth/oidc/{realm_id}/start`, `GET /v1/auth/oidc/{realm_id}/callback` |
| SAML SP (public) | `GET /v1/auth/saml/{realm_id}/metadata`, `GET /v1/auth/saml/{realm_id}/login`, `POST /v1/auth/saml/{realm_id}/acs`, `GET\|POST /v1/auth/saml/{realm_id}/slo` |
| Session tokens | `POST /v1/auth/token/refresh` (public, refresh token), `POST /v1/auth/logout` |
| Me (auth) | `GET /v1/me/auth`, `POST /v1/me/password`, `POST /v1/me/2fa/totp/setup`, `POST /v1/me/2fa/totp/enable`, `DELETE /v1/me/2fa/totp`, `POST /v1/me/2fa/recovery-codes`, `GET /v1/me/sessions`, `DELETE /v1/me/sessions/{id}`, `POST /v1/me/sessions/revoke-all`, `GET /v1/me/oauth-grants`, `DELETE /v1/me/oauth-grants/{id}` |
| Admin sessions | `GET /v1/members/{id}/sessions`, `DELETE /v1/sessions/{id}` |
| API keys | `GET/POST /v1/api-keys`, `GET/DELETE /v1/api-keys/{id}`, `POST /v1/api-keys/{id}/rotate` |
| OAuth | `GET /v1/oauth/authorize`, `GET /v1/oauth/authorize/preview`, `POST /v1/oauth/authorize/decision`, `POST /v1/oauth/token`, `POST /v1/oauth/revoke`; apps `GET/POST /v1/oauth-apps`, `GET/PATCH/DELETE /v1/oauth-apps/{id}`, `POST .../approve`, `.../suspend`, `.../rotate-secret`; `GET /v1/oauth-grants`, `DELETE /v1/oauth-grants/{id}` |
| App users | `GET/POST /v1/app-users`, `PATCH/DELETE /v1/app-users/{id}` |
| Realms (admin) | `GET/POST /v1/auth-realms`, `GET/PATCH/DELETE /v1/auth-realms/{id}`, `POST .../test`, `GET/PUT .../saml`, `POST .../saml/certificates`, `POST .../saml/metadata-import` |
| Workspace security | `GET/PUT /v1/workspace/security-policy` |
| Instance | `GET /v1/instance/auth/realms`, `GET /v1/instance/auth/oidc/{realm_id}/start`, `.../callback`, `POST /v1/instance/auth/saml/{realm_id}/acs`, `POST /v1/instance/auth/logout`, `GET /v1/instance/auth/me`, `GET/POST /v1/instance/auth-realms`, `PATCH/DELETE /v1/instance/auth-realms/{id}`, `GET/POST /v1/instance/admins`, `DELETE /v1/instance/admins/{user_id}` |

### 4.2 Response shapes worth fixing in prose
- Session creation (password, MFA verify, magic link redeem, refresh, OIDC/SAML callback with `response_mode=json`): `{access_token, token_type:"Bearer", expires_in:900, refresh_token, session_id, workspace:{id,slug,name}, member:{id,member_type,role_id}, realm_id, mfa:{satisfied:bool, enroll_required:bool}}`.
- OIDC callback / SAML ACS are browser redirects: they redirect to `<ui_base>/auth/complete#code=<one-time exchange code>` (fragment, never query) and the UI calls `POST /v1/auth/token/refresh` with `grant=exchange` to receive the session; the one-time code is a 60 s `auth_challenges` row of purpose `oidc_state` with `payload.exchange=true` (Q2). Tokens never travel in URLs.
- `POST /v1/api-keys` returns the secret once in `key` (`dq_<prefix8>_<secret40>`); every other endpoint returns `prefix` only.

### 4.3 `contract/auth.yaml`
```yaml
openapi: 3.1.0
info: {title: Draqen auth, version: 0.1.0}
servers: [{url: /v1}]
tags:
  - {name: auth-public}
  - {name: auth-me}
  - {name: api-keys}
  - {name: oauth}
  - {name: app-users}
  - {name: auth-realms}
  - {name: instance-auth}
security: [{bearer: []}]
paths:
  /auth/realms:
    get:
      tags: [auth-public]
      operationId: listPublicRealms
      security: []
      summary: Realms a visitor can pick on the login page (public config only)
      parameters:
        - {name: workspace, in: query, required: true, schema: {type: string}, description: 'slug or id'}
        - {name: member_type, in: query, schema: {$ref: '#/components/schemas/MemberType'}}
      x-draqen-rate-cost: 1
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [workspace, realms], properties: {workspace: {$ref: '#/components/schemas/WorkspaceRef'}, realms: {type: array, items: {$ref: '#/components/schemas/PublicRealm'}}}}}}}
        '404': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /auth/discover:
    post:
      tags: [auth-public]
      operationId: discoverRealm
      security: []
      summary: Email-first realm choice (never reveals whether the email exists)
      x-draqen-rate-cost: 2
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [workspace, email], properties: {workspace: {type: string}, email: {type: string, format: email}, member_type: {$ref: '#/components/schemas/MemberType'}}}}}}
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [realm_ids, sso_required], properties: {realm_ids: {type: array, items: {type: string, format: uuid}}, sso_required: {type: boolean}, suggested_realm_id: {type: [string, 'null'], format: uuid}}}}}}
        '429': {$ref: '#/components/responses/Problem'}
  /auth/jwks:
    get:
      tags: [auth-public]
      operationId: getJwks
      security: []
      responses:
        '200': {description: 'Draqen signing keys (EdDSA), Cache-Control max-age=300', content: {application/json: {schema: {type: object}}}}
  /auth/password/login:
    post:
      tags: [auth-public]
      operationId: passwordLogin
      security: []
      x-draqen-rate-cost: 5
      x-draqen-audit: auth.sign_in_succeeded|auth.sign_in_failed
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [workspace, realm_id, email, password], properties: {workspace: {type: string}, realm_id: {type: string, format: uuid}, email: {type: string, format: email}, password: {type: string, maxLength: 256}, client: {$ref: '#/components/schemas/Client'}}}}}}
      responses:
        '200': {description: 'session or MFA step', content: {application/json: {schema: {oneOf: [{$ref: '#/components/schemas/SessionTokens'}, {$ref: '#/components/schemas/MfaRequired'}]}}}}
        '401': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /auth/mfa/verify:
    post:
      tags: [auth-public]
      operationId: mfaVerify
      security: []
      x-draqen-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [mfa_token, method, code], properties: {mfa_token: {type: string}, method: {type: string, enum: [totp, recovery, email_otp]}, code: {type: string, maxLength: 64}}}}}}
      responses:
        '200': {description: 'session', content: {application/json: {schema: {$ref: '#/components/schemas/SessionTokens'}}}}
        '401': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /auth/password/forgot:
    post:
      tags: [auth-public]
      operationId: passwordForgot
      security: []
      x-draqen-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [workspace, realm_id, email], properties: {workspace: {type: string}, realm_id: {type: string, format: uuid}, email: {type: string, format: email}}}}}}
      responses:
        '202': {description: 'always 202 (no enumeration)'}
        '429': {$ref: '#/components/responses/Problem'}
  /auth/password/reset:
    post:
      tags: [auth-public]
      operationId: passwordReset
      security: []
      x-draqen-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [code, new_password], properties: {code: {type: string}, new_password: {type: string, minLength: 12, maxLength: 256}}}}}}
      responses:
        '204': {description: 'password set, all other sessions revoked'}
        '400': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /auth/magic-link/request:
    post:
      tags: [auth-public]
      operationId: magicLinkRequest
      security: []
      x-draqen-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [workspace, email], properties: {workspace: {type: string}, realm_id: {type: string, format: uuid}, email: {type: string, format: email}, return_to: {type: string}}}}}}
      responses:
        '202': {description: 'always 202'}
        '429': {$ref: '#/components/responses/Problem'}
  /auth/magic-link/redeem:
    post:
      tags: [auth-public]
      operationId: magicLinkRedeem
      security: []
      x-draqen-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [code], properties: {code: {type: string}, client: {$ref: '#/components/schemas/Client'}}}}}}
      responses:
        '200': {description: 'session', content: {application/json: {schema: {$ref: '#/components/schemas/SessionTokens'}}}}
        '401': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /auth/invitation/redeem:
    post:
      tags: [auth-public]
      operationId: invitationRedeem
      security: []
      summary: Redeem an invitation token on a magic_link or local realm (token proves the mailbox)
      x-draqen-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [token], properties: {token: {type: string}, password: {type: string, minLength: 12, maxLength: 256}, client: {$ref: '#/components/schemas/Client'}}}}}}
      responses:
        '200': {description: 'session', content: {application/json: {schema: {$ref: '#/components/schemas/SessionTokens'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '410': {$ref: '#/components/responses/Problem'}
  /auth/oidc/{realm_id}/start:
    get:
      tags: [auth-public]
      operationId: oidcStart
      security: []
      parameters:
        - {$ref: '#/components/parameters/RealmId'}
        - {name: return_to, in: query, schema: {type: string}}
        - {name: invite, in: query, schema: {type: string}}
        - {name: login_hint, in: query, schema: {type: string}}
        - {name: force_authn, in: query, schema: {type: boolean}}
      responses:
        '302': {description: 'redirect to the IdP authorization endpoint (PKCE S256, state, nonce)'}
        '404': {$ref: '#/components/responses/Problem'}
  /auth/oidc/{realm_id}/callback:
    get:
      tags: [auth-public]
      operationId: oidcCallback
      security: []
      parameters:
        - {$ref: '#/components/parameters/RealmId'}
        - {name: code, in: query, schema: {type: string}}
        - {name: state, in: query, required: true, schema: {type: string}}
        - {name: error, in: query, schema: {type: string}}
      responses:
        '302': {description: 'redirect to UI /auth/complete#code=... or /auth/error?reason=...'}
  /auth/saml/{realm_id}/metadata:
    get:
      tags: [auth-public]
      operationId: samlMetadata
      security: []
      parameters: [{$ref: '#/components/parameters/RealmId'}]
      responses:
        '200': {description: 'SP metadata XML (active + pending certificates)', content: {application/samlmetadata+xml: {schema: {type: string}}}}
  /auth/saml/{realm_id}/login:
    get:
      tags: [auth-public]
      operationId: samlLogin
      security: []
      parameters:
        - {$ref: '#/components/parameters/RealmId'}
        - {name: return_to, in: query, schema: {type: string}}
        - {name: invite, in: query, schema: {type: string}}
        - {name: force_authn, in: query, schema: {type: boolean}}
      responses:
        '302': {description: 'redirect or auto-post form to the IdP'}
  /auth/saml/{realm_id}/acs:
    post:
      tags: [auth-public]
      operationId: samlAcs
      security: []
      parameters: [{$ref: '#/components/parameters/RealmId'}]
      requestBody: {required: true, content: {application/x-www-form-urlencoded: {schema: {type: object, required: [SAMLResponse], properties: {SAMLResponse: {type: string}, RelayState: {type: string}}}}}}
      responses:
        '302': {description: 'redirect to UI /auth/complete#code=... or /auth/error?reason=...'}
  /auth/saml/{realm_id}/slo:
    get:
      tags: [auth-public]
      operationId: samlSloRedirect
      security: []
      parameters: [{$ref: '#/components/parameters/RealmId'}]
      responses:
        '302': {description: 'LogoutResponse redirect'}
    post:
      tags: [auth-public]
      operationId: samlSloPost
      security: []
      parameters: [{$ref: '#/components/parameters/RealmId'}]
      responses:
        '200': {description: 'LogoutResponse (auto-post form)'}
  /auth/token/refresh:
    post:
      tags: [auth-public]
      operationId: refreshSession
      security: []
      x-draqen-rate-cost: 1
      requestBody:
        required: true
        content:
          application/json:
            schema:
              oneOf:
                - {type: object, required: [grant, refresh_token], properties: {grant: {const: refresh}, refresh_token: {type: string}}}
                - {type: object, required: [grant, code], properties: {grant: {const: exchange}, code: {type: string}}}
      responses:
        '200': {description: 'new access + rotated refresh token', content: {application/json: {schema: {$ref: '#/components/schemas/SessionTokens'}}}}
        '401': {$ref: '#/components/responses/Problem'}
  /auth/logout:
    post:
      tags: [auth-me]
      operationId: logout
      x-draqen-permission: me.sessions.manage
      summary: Revoke the current session (Draqen-signed sessions and embedded session rows)
      responses:
        '204': {description: 'revoked'}
  /me/auth:
    get:
      tags: [auth-me]
      operationId: getMyAuth
      x-draqen-permission: me.permissions.read
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/MyAuth'}}}}
  /me/password:
    post:
      tags: [auth-me]
      operationId: changePassword
      x-draqen-permission: me.profile.edit
      x-draqen-step-up: 300
      x-draqen-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [current_password, new_password], properties: {current_password: {type: string}, new_password: {type: string, minLength: 12, maxLength: 256}, revoke_other_sessions: {type: boolean, default: true}}}}}}
      responses:
        '204': {description: 'changed'}
        '401': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /me/2fa/totp/setup:
    post:
      tags: [auth-me]
      operationId: totpSetup
      x-draqen-permission: me.profile.edit
      responses:
        '200': {description: 'pending secret (not active until enabled)', content: {application/json: {schema: {type: object, required: [otpauth_uri, secret, expires_at], properties: {otpauth_uri: {type: string}, secret: {type: string}, expires_at: {type: string, format: date-time}}}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /me/2fa/totp/enable:
    post:
      tags: [auth-me]
      operationId: totpEnable
      x-draqen-permission: me.profile.edit
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [code], properties: {code: {type: string, pattern: '^[0-9]{6}$'}}}}}}
      responses:
        '200': {description: 'enabled, recovery codes shown once', content: {application/json: {schema: {type: object, required: [recovery_codes], properties: {recovery_codes: {type: array, items: {type: string}, minItems: 10, maxItems: 10}}}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /me/2fa/totp:
    delete:
      tags: [auth-me]
      operationId: totpDisable
      x-draqen-permission: me.profile.edit
      x-draqen-step-up: 300
      summary: Disable TOTP (refused with 403 two_factor_required when the policy requires 2FA for the member type)
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [code], properties: {code: {type: string}}}}}}
      responses:
        '204': {description: 'disabled'}
        '403': {$ref: '#/components/responses/Problem'}
  /me/2fa/recovery-codes:
    post:
      tags: [auth-me]
      operationId: regenerateRecoveryCodes
      x-draqen-permission: me.profile.edit
      x-draqen-step-up: 300
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [code], properties: {code: {type: string}}}}}}
      responses:
        '200': {description: 'new codes, old ones invalid', content: {application/json: {schema: {type: object, required: [recovery_codes], properties: {recovery_codes: {type: array, items: {type: string}}}}}}}
  /me/sessions:
    get:
      tags: [auth-me]
      operationId: listMySessions
      x-draqen-permission: me.sessions.manage
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'}]
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/SessionPage'}}}}
  /me/sessions/{id}:
    delete:
      tags: [auth-me]
      operationId: revokeMySession
      x-draqen-permission: me.sessions.manage
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '204': {description: 'revoked (idempotent)'}
        '404': {$ref: '#/components/responses/Problem'}
  /me/sessions/revoke-all:
    post:
      tags: [auth-me]
      operationId: revokeAllMySessions
      x-draqen-permission: me.sessions.manage
      requestBody: {content: {application/json: {schema: {type: object, properties: {keep_current: {type: boolean, default: true}}}}}}
      responses:
        '200': {description: 'count', content: {application/json: {schema: {type: object, required: [revoked], properties: {revoked: {type: integer}}}}}}
  /me/oauth-grants:
    get:
      tags: [auth-me]
      operationId: listMyOauthGrants
      x-draqen-permission: oauth.authorize
      x-draqen-entitlement: oauth_apps
      responses:
        '200': {description: 'connected apps', content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/OauthGrant'}}}}}}}
  /me/oauth-grants/{id}:
    delete:
      tags: [auth-me]
      operationId: revokeMyOauthGrant
      x-draqen-permission: oauth.authorize
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '204': {description: 'revoked'}
  /members/{id}/sessions:
    get:
      tags: [auth-me]
      operationId: listMemberSessions
      x-draqen-permission: session.revoke.any
      parameters: [{$ref: '#/components/parameters/Id'}, {$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'}]
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/SessionPage'}}}}
        '403': {$ref: '#/components/responses/Problem'}
  /sessions/{id}:
    delete:
      tags: [auth-me]
      operationId: adminRevokeSession
      x-draqen-permission: session.revoke.any
      x-draqen-audit: security
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '204': {description: 'revoked'}
  /api-keys:
    get:
      tags: [api-keys]
      operationId: listApiKeys
      x-draqen-permission: apikey.personal.manage (own); apikey.read.all with all=true
      x-draqen-entitlement: api
      x-draqen-api-scope: read
      parameters:
        - {name: all, in: query, schema: {type: boolean, default: false}}
        - {name: kind, in: query, schema: {type: string, enum: [personal, workspace]}}
        - {name: owner_user_id, in: query, schema: {type: string, format: uuid}}
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [nodes, page_info], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/ApiKey'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}}}}}
    post:
      tags: [api-keys]
      operationId: createApiKey
      x-draqen-permission: apikey.personal.manage (kind=personal); apikey.workspace.manage (kind=workspace)
      x-draqen-entitlement: api
      x-draqen-step-up: 300
      x-draqen-rate-cost: 5
      summary: Session principals only (an api key cannot mint keys)
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ApiKeyCreate'}}}}
      responses:
        '201': {description: 'created, secret shown once', content: {application/json: {schema: {type: object, required: [success, api_key, key], properties: {success: {type: boolean}, api_key: {$ref: '#/components/schemas/ApiKey'}, key: {type: string}}}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /api-keys/{id}:
    get:
      tags: [api-keys]
      operationId: getApiKey
      x-draqen-permission: apikey.personal.manage (own); apikey.read.all
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/ApiKey'}}}}
        '404': {$ref: '#/components/responses/Problem'}
    delete:
      tags: [api-keys]
      operationId: revokeApiKey
      x-draqen-permission: apikey.personal.manage (own); apikey.revoke.any
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '204': {description: 'revoked (idempotent)'}
  /api-keys/{id}/rotate:
    post:
      tags: [api-keys]
      operationId: rotateApiKey
      x-draqen-permission: apikey.personal.manage (own); apikey.workspace.manage
      x-draqen-step-up: 300
      parameters: [{$ref: '#/components/parameters/Id'}]
      requestBody: {content: {application/json: {schema: {type: object, properties: {grace_hours: {type: integer, minimum: 0, maximum: 24, default: 0}}}}}}
      responses:
        '201': {description: 'new key (secret once); old key valid for grace_hours', content: {application/json: {schema: {type: object, required: [api_key, key], properties: {api_key: {$ref: '#/components/schemas/ApiKey'}, key: {type: string}}}}}}
  /oauth/authorize:
    get:
      tags: [oauth]
      operationId: oauthAuthorize
      security: []
      parameters:
        - {name: response_type, in: query, required: true, schema: {const: code}}
        - {name: client_id, in: query, required: true, schema: {type: string}}
        - {name: redirect_uri, in: query, required: true, schema: {type: string}}
        - {name: scope, in: query, schema: {type: string}}
        - {name: state, in: query, schema: {type: string}}
        - {name: code_challenge, in: query, required: true, schema: {type: string}}
        - {name: code_challenge_method, in: query, required: true, schema: {const: S256}}
        - {name: actor, in: query, schema: {type: string, enum: [user, app], default: user}}
        - {name: workspace, in: query, schema: {type: string}}
      responses:
        '302': {description: 'to UI /oauth/consent with the validated parameters, or redirect_uri?error=...'}
  /oauth/authorize/preview:
    get:
      tags: [oauth]
      operationId: oauthPreview
      x-draqen-permission: oauth.authorize
      x-draqen-entitlement: oauth_apps
      parameters: [{name: client_id, in: query, required: true, schema: {type: string}}, {name: scope, in: query, schema: {type: string}}, {name: actor, in: query, schema: {type: string}}]
      responses:
        '200': {description: 'consent data', content: {application/json: {schema: {$ref: '#/components/schemas/ConsentPreview'}}}}
  /oauth/authorize/decision:
    post:
      tags: [oauth]
      operationId: oauthDecision
      x-draqen-permission: oauth.authorize
      x-draqen-entitlement: oauth_apps
      x-draqen-step-up: 900
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [client_id, redirect_uri, scope, code_challenge, decision], properties: {client_id: {type: string}, redirect_uri: {type: string}, scope: {type: string}, state: {type: string}, code_challenge: {type: string}, actor: {type: string, enum: [user, app]}, team_ids: {type: array, items: {type: string, format: uuid}}, decision: {type: string, enum: [allow, deny]}}}}}}
      responses:
        '200': {description: 'where to send the browser', content: {application/json: {schema: {type: object, required: [redirect_to], properties: {redirect_to: {type: string}}}}}}
        '403': {$ref: '#/components/responses/Problem'}
  /oauth/token:
    post:
      tags: [oauth]
      operationId: oauthToken
      security: []
      x-draqen-rate-cost: 2
      requestBody:
        required: true
        content:
          application/x-www-form-urlencoded:
            schema:
              type: object
              required: [grant_type]
              properties:
                grant_type: {type: string, enum: [authorization_code, refresh_token, client_credentials]}
                code: {type: string}
                redirect_uri: {type: string}
                code_verifier: {type: string}
                refresh_token: {type: string}
                client_id: {type: string}
                client_secret: {type: string}
                scope: {type: string}
      responses:
        '200': {description: 'tokens', content: {application/json: {schema: {$ref: '#/components/schemas/OauthTokens'}}}}
        '400': {description: 'RFC 6749 error object (invalid_grant, invalid_client, invalid_scope)', content: {application/json: {schema: {type: object, required: [error], properties: {error: {type: string}, error_description: {type: string}}}}}}
        '401': {description: 'invalid_client'}
  /oauth/revoke:
    post:
      tags: [oauth]
      operationId: oauthRevoke
      security: []
      requestBody: {required: true, content: {application/x-www-form-urlencoded: {schema: {type: object, required: [token], properties: {token: {type: string}, client_id: {type: string}, client_secret: {type: string}}}}}}
      responses:
        '200': {description: 'always 200 (RFC 7009)'}
  /oauth-apps:
    get:
      tags: [oauth]
      operationId: listOauthApps
      x-draqen-permission: oauth_app.read
      x-draqen-entitlement: oauth_apps
      parameters: [{name: status, in: query, schema: {type: string}}, {$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'}]
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [nodes, page_info], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/OauthApp'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}}}}}
    post:
      tags: [oauth]
      operationId: createOauthApp
      x-draqen-permission: oauth_app.manage
      x-draqen-entitlement: oauth_apps
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/OauthAppWrite'}}}}
      responses:
        '201': {description: 'created; client_secret shown once', content: {application/json: {schema: {type: object, required: [app], properties: {app: {$ref: '#/components/schemas/OauthApp'}, client_secret: {type: [string, 'null']}}}}}}
  /oauth-apps/{id}:
    get:
      tags: [oauth]
      operationId: getOauthApp
      x-draqen-permission: oauth_app.read
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/OauthApp'}}}}
    patch:
      tags: [oauth]
      operationId: updateOauthApp
      x-draqen-permission: oauth_app.manage
      parameters: [{$ref: '#/components/parameters/Id'}]
      requestBody: {required: true, content: {application/json: {schema: {allOf: [{$ref: '#/components/schemas/OauthAppWrite'}, {type: object, required: [expected_version]}]}}}}
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/OauthApp'}}}}
        '409': {$ref: '#/components/responses/Problem'}
    delete:
      tags: [oauth]
      operationId: deleteOauthApp
      x-draqen-permission: oauth_app.manage
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '204': {description: 'deleted, grants and tokens revoked'}
  /oauth-apps/{id}/approve:
    post:
      tags: [oauth]
      operationId: approveOauthApp
      x-draqen-permission: oauth_app.approve
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '200': {description: 'status active', content: {application/json: {schema: {$ref: '#/components/schemas/OauthApp'}}}}
  /oauth-apps/{id}/suspend:
    post:
      tags: [oauth]
      operationId: suspendOauthApp
      x-draqen-permission: oauth_app.approve
      parameters: [{$ref: '#/components/parameters/Id'}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [suspended], properties: {suspended: {type: boolean}}}}}}
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/OauthApp'}}}}
  /oauth-apps/{id}/rotate-secret:
    post:
      tags: [oauth]
      operationId: rotateOauthSecret
      x-draqen-permission: oauth_app.manage
      x-draqen-step-up: 300
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '200': {description: 'new secret once', content: {application/json: {schema: {type: object, required: [client_secret], properties: {client_secret: {type: string}}}}}}
  /oauth-grants:
    get:
      tags: [oauth]
      operationId: listOauthGrants
      x-draqen-permission: oauth_app.read
      parameters: [{name: oauth_app_id, in: query, schema: {type: string, format: uuid}}, {$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'}]
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/OauthGrant'}}}}}}}
  /oauth-grants/{id}:
    delete:
      tags: [oauth]
      operationId: revokeOauthGrant
      x-draqen-permission: oauth_grant.revoke
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '204': {description: 'revoked'}
  /app-users:
    get:
      tags: [app-users]
      operationId: listAppUsers
      x-draqen-permission: oauth_app.read
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'}]
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/AppUser'}}}}}}}
    post:
      tags: [app-users]
      operationId: createAppUser
      x-draqen-permission: apikey.workspace.manage
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [name, role_id], properties: {name: {type: string, maxLength: 120}, description: {type: string}, role_id: {type: string, format: uuid}}}}}}
      responses:
        '201': {description: 'created', content: {application/json: {schema: {$ref: '#/components/schemas/AppUser'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /app-users/{id}:
    patch:
      tags: [app-users]
      operationId: updateAppUser
      x-draqen-permission: apikey.workspace.manage
      parameters: [{$ref: '#/components/parameters/Id'}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, properties: {name: {type: string}, description: {type: string}, is_active: {type: boolean}}}}}}
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/AppUser'}}}}
    delete:
      tags: [app-users]
      operationId: deleteAppUser
      x-draqen-permission: apikey.workspace.manage
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '204': {description: 'deleted; its keys revoked, membership removed'}
  /auth-realms:
    get:
      tags: [auth-realms]
      operationId: listAuthRealms
      x-draqen-permission: realm.read
      x-draqen-entitlement: auth_realms
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Realm'}}}}}}}
    post:
      tags: [auth-realms]
      operationId: createAuthRealm
      x-draqen-permission: realm.manage
      x-draqen-entitlement: auth_realms
      x-draqen-step-up: 300
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/RealmWrite'}}}}
      responses:
        '201': {description: 'created', content: {application/json: {schema: {$ref: '#/components/schemas/Realm'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /auth-realms/{id}:
    get:
      tags: [auth-realms]
      operationId: getAuthRealm
      x-draqen-permission: realm.read
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/Realm'}}}}
    patch:
      tags: [auth-realms]
      operationId: updateAuthRealm
      x-draqen-permission: realm.manage
      x-draqen-step-up: 300
      parameters: [{$ref: '#/components/parameters/Id'}]
      requestBody: {required: true, content: {application/json: {schema: {allOf: [{$ref: '#/components/schemas/RealmWrite'}, {type: object, required: [expected_version]}]}}}}
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/Realm'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {description: 'lockout guard (would leave no enabled realm for a member type that has members)', content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
    delete:
      tags: [auth-realms]
      operationId: deleteAuthRealm
      x-draqen-permission: realm.manage
      x-draqen-step-up: 300
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '204': {description: 'deleted'}
        '409': {$ref: '#/components/responses/Problem'}
  /auth-realms/{id}/test:
    post:
      tags: [auth-realms]
      operationId: testAuthRealm
      x-draqen-permission: realm.test
      parameters: [{$ref: '#/components/parameters/Id'}]
      summary: Static checks (discovery/JWKS reachable, certificates valid, clock) and returns a test login URL
      responses:
        '200': {description: 'result', content: {application/json: {schema: {type: object, required: [ok, checks], properties: {ok: {type: boolean}, test_login_url: {type: [string, 'null']}, checks: {type: array, items: {type: object, required: [name, ok], properties: {name: {type: string}, ok: {type: boolean}, detail: {type: string}}}}}}}}}
  /auth-realms/{id}/saml:
    get:
      tags: [auth-realms]
      operationId: getSamlConfig
      x-draqen-permission: realm.read
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/SamlConfig'}}}}
    put:
      tags: [auth-realms]
      operationId: putSamlConfig
      x-draqen-permission: realm.manage
      x-draqen-step-up: 300
      parameters: [{$ref: '#/components/parameters/Id'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/SamlConfig'}}}}
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/SamlConfig'}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /auth-realms/{id}/saml/certificates:
    get:
      tags: [auth-realms]
      operationId: listSamlCertificates
      x-draqen-permission: realm.read
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '200': {description: 'ok (never private keys)', content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/SamlCertificate'}}}}}}}
    post:
      tags: [auth-realms]
      operationId: rotateSamlCertificate
      x-draqen-permission: realm.manage
      x-draqen-step-up: 300
      parameters: [{$ref: '#/components/parameters/Id'}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [use, action], properties: {use: {type: string, enum: [sp_signing, sp_encryption]}, action: {type: string, enum: [create_pending, promote_now]}}}}}}
      responses:
        '201': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/SamlCertificate'}}}}
  /auth-realms/{id}/saml/metadata-import:
    post:
      tags: [auth-realms]
      operationId: importSamlMetadata
      x-draqen-permission: realm.manage
      parameters: [{$ref: '#/components/parameters/Id'}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, properties: {url: {type: string, format: uri}, xml: {type: string, maxLength: 1048576}}}}}}
      responses:
        '200': {description: 'parsed values applied as a preview (not saved until PUT)', content: {application/json: {schema: {$ref: '#/components/schemas/SamlConfig'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /workspace/security-policy:
    get:
      tags: [auth-realms]
      operationId: getSecurityPolicy
      x-draqen-permission: security_policy.read
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [policy, version], properties: {policy: {type: object}, version: {type: integer}}}}}}
    put:
      tags: [auth-realms]
      operationId: putSecurityPolicy
      x-draqen-permission: security_policy.manage
      x-draqen-step-up: 300
      summary: Validated against schemas/security_policy.v1.json; refuses lockouts (RULE-26)
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [policy, expected_version], properties: {policy: {type: object}, expected_version: {type: integer}, dry_run: {type: boolean, default: false}}}}}}
      responses:
        '200': {description: 'saved (or dry-run impact report)', content: {application/json: {schema: {type: object, required: [policy, version, impact], properties: {policy: {type: object}, version: {type: integer}, impact: {type: object, properties: {members_without_2fa: {type: integer}, members_blocked_by_provider: {type: integer}, sessions_to_revoke: {type: integer}, ip_would_block_current: {type: boolean}}}}}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /instance/auth/realms:
    get:
      tags: [instance-auth]
      operationId: listInstanceRealmsPublic
      security: []
      responses:
        '200': {description: 'enabled instance realms (public config)', content: {application/json: {schema: {type: object, required: [realms], properties: {realms: {type: array, items: {$ref: '#/components/schemas/PublicRealm'}}}}}}}
  /instance/auth/oidc/{realm_id}/start:
    get:
      tags: [instance-auth]
      operationId: instanceOidcStart
      security: []
      parameters: [{$ref: '#/components/parameters/RealmId'}]
      responses:
        '302': {description: 'to IdP'}
  /instance/auth/oidc/{realm_id}/callback:
    get:
      tags: [instance-auth]
      operationId: instanceOidcCallback
      security: []
      parameters: [{$ref: '#/components/parameters/RealmId'}, {name: code, in: query, schema: {type: string}}, {name: state, in: query, schema: {type: string}}]
      responses:
        '302': {description: 'to /instance/login/complete#code=...'}
  /instance/auth/saml/{realm_id}/acs:
    post:
      tags: [instance-auth]
      operationId: instanceSamlAcs
      security: []
      parameters: [{$ref: '#/components/parameters/RealmId'}]
      requestBody: {required: true, content: {application/x-www-form-urlencoded: {schema: {type: object, required: [SAMLResponse], properties: {SAMLResponse: {type: string}, RelayState: {type: string}}}}}}
      responses:
        '302': {description: 'to /instance/login/complete#code=...'}
  /instance/auth/logout:
    post:
      tags: [instance-auth]
      operationId: instanceLogout
      x-draqen-permission: instance.console.access
      responses:
        '204': {description: 'revoked'}
  /instance/auth/me:
    get:
      tags: [instance-auth]
      operationId: instanceMe
      x-draqen-permission: instance.console.access
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [user_id, email, realm_id, expires_at], properties: {user_id: {type: string, format: uuid}, email: {type: string}, realm_id: {type: string, format: uuid}, expires_at: {type: string, format: date-time}}}}}}
  /instance/auth-realms:
    get:
      tags: [instance-auth]
      operationId: listInstanceAuthRealms
      x-draqen-permission: instance.settings.manage
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Realm'}}}}}}}
    post:
      tags: [instance-auth]
      operationId: createInstanceAuthRealm
      x-draqen-permission: instance.settings.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/RealmWrite'}}}}
      responses:
        '201': {description: 'created', content: {application/json: {schema: {$ref: '#/components/schemas/Realm'}}}}
  /instance/auth-realms/{id}:
    patch:
      tags: [instance-auth]
      operationId: updateInstanceAuthRealm
      x-draqen-permission: instance.settings.manage
      parameters: [{$ref: '#/components/parameters/Id'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/RealmWrite'}}}}
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {$ref: '#/components/schemas/Realm'}}}}
    delete:
      tags: [instance-auth]
      operationId: deleteInstanceAuthRealm
      x-draqen-permission: instance.settings.manage
      parameters: [{$ref: '#/components/parameters/Id'}]
      responses:
        '204': {description: 'deleted (refused when it is the last enabled instance realm)'}
  /instance/admins:
    get:
      tags: [instance-auth]
      operationId: listInstanceAdmins
      x-draqen-permission: instance.user.manage
      responses:
        '200': {description: 'ok', content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {type: object, required: [user_id, email, granted_at], properties: {user_id: {type: string, format: uuid}, email: {type: string}, granted_at: {type: string, format: date-time}, last_login_at: {type: [string, 'null'], format: date-time}}}}}}}}}
    post:
      tags: [instance-auth]
      operationId: grantInstanceAdmin
      x-draqen-permission: instance.user.manage
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [email], properties: {email: {type: string, format: email}}}}}}
      responses:
        '201': {description: 'granted, effective at first sign-in through an instance realm'}
  /instance/admins/{user_id}:
    delete:
      tags: [instance-auth]
      operationId: revokeInstanceAdmin
      x-draqen-permission: instance.user.manage
      parameters: [{name: user_id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        '204': {description: 'revoked, sessions killed'}
        '409': {$ref: '#/components/responses/Problem'}
components:
  securitySchemes:
    bearer: {type: http, scheme: bearer, description: 'Firebase/OIDC ID token, Draqen session token, dq_ API key, dqo_ OAuth token'}
  parameters:
    Id: {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    RealmId: {name: realm_id, in: path, required: true, schema: {type: string, format: uuid}}
    First: {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
    After: {name: after, in: query, schema: {type: string}}
  responses:
    Problem:
      description: problem+json; extensions.reason carries the section 7.2 reason code
      content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}
  schemas:
    MemberType: {type: string, enum: [internal, customer, guest]}
    Client: {type: string, enum: [web, embedded, pwa, cli, mcp]}
    PageInfo:
      type: object
      required: [has_next_page, end_cursor]
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: [string, 'null']}, end_cursor: {type: [string, 'null']}}
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, internal]}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object, properties: {path: {type: string}, message: {type: string}, code: {type: string}}}}
        extensions: {type: object, properties: {reason: {type: string}, max_age_s: {type: integer}, retry_after_s: {type: integer}, seats_used: {type: integer}, seats_limit: {type: integer}, enroll_url: {type: string}}, additionalProperties: true}
    WorkspaceRef:
      type: object
      required: [id, slug, name]
      properties: {id: {type: string, format: uuid}, slug: {type: string}, name: {type: string}, logo_url: {type: [string, 'null']}}
    PublicRealm:
      type: object
      required: [id, name, provider, member_type, is_default]
      properties:
        id: {type: string, format: uuid}
        name: {type: string}
        provider: {type: string, enum: [firebase, oidc, saml, local, magic_link]}
        member_type: {$ref: '#/components/schemas/MemberType'}
        is_default: {type: boolean}
        allowed_email_domains: {type: array, items: {type: string}}
        start_url: {type: [string, 'null'], description: 'oidc/saml: the start/login URL'}
        firebase: {type: [object, 'null'], properties: {project_id: {type: string}, tenant_id: {type: [string, 'null']}, sign_in_methods: {type: array, items: {type: string}}}}
    SessionTokens:
      type: object
      required: [access_token, token_type, expires_in, refresh_token, session_id, workspace, member, realm_id, mfa]
      properties:
        access_token: {type: string}
        token_type: {const: Bearer}
        expires_in: {type: integer}
        refresh_token: {type: string}
        session_id: {type: string, format: uuid}
        realm_id: {type: string, format: uuid}
        workspace: {$ref: '#/components/schemas/WorkspaceRef'}
        member: {type: object, required: [id, member_type, role_id], properties: {id: {type: string, format: uuid}, member_type: {$ref: '#/components/schemas/MemberType'}, role_id: {type: string, format: uuid}}}
        mfa: {type: object, required: [satisfied, enroll_required], properties: {satisfied: {type: boolean}, enroll_required: {type: boolean}}}
    MfaRequired:
      type: object
      required: [mfa_required, mfa_token, methods, expires_in]
      properties: {mfa_required: {const: true}, mfa_token: {type: string}, methods: {type: array, items: {type: string, enum: [totp, recovery, email_otp]}}, expires_in: {type: integer}}
    MyAuth:
      type: object
      required: [realm, provider, auth_time, mfa, can_change_password, can_manage_2fa, identities, policy_summary]
      properties:
        realm: {type: object, properties: {id: {type: string, format: uuid}, name: {type: string}}}
        provider: {type: string}
        auth_time: {type: string, format: date-time}
        mfa: {type: object, required: [required_by_policy, satisfied, totp_enabled, managed_by], properties: {required_by_policy: {type: boolean}, satisfied: {type: boolean}, totp_enabled: {type: boolean}, managed_by: {type: string, enum: [draqen, idp, host]}}}
        can_change_password: {type: boolean}
        can_manage_2fa: {type: boolean}
        identities: {type: array, items: {type: object, properties: {id: {type: string, format: uuid}, provider: {type: string}, email_at_provider: {type: string}, last_login_at: {type: [string, 'null'], format: date-time}}}}
        policy_summary: {type: object, properties: {session_max_age_s: {type: integer}, api_keys_enabled: {type: boolean}, api_key_max_expiry_days: {type: integer}, api_key_allowed_scopes: {type: array, items: {type: string}}, require_expiry: {type: boolean}}}
    Session:
      type: object
      required: [id, client, created_at, last_seen_at, is_current]
      properties:
        id: {type: string, format: uuid}
        client: {$ref: '#/components/schemas/Client'}
        provider: {type: string}
        device_label: {type: string, description: 'parsed from user agent, e.g. Chrome on macOS'}
        ip: {type: string}
        last_ip: {type: string}
        approx_location: {type: [string, 'null']}
        auth_time: {type: [string, 'null'], format: date-time}
        last_seen_at: {type: string, format: date-time}
        created_at: {type: string, format: date-time}
        is_current: {type: boolean}
        revoked_at: {type: [string, 'null'], format: date-time}
    SessionPage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Session'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    ApiKey:
      type: object
      required: [id, kind, name, prefix, scopes, created_at]
      properties:
        id: {type: string, format: uuid}
        kind: {type: string, enum: [personal, workspace]}
        name: {type: string}
        prefix: {type: string}
        owner_user_id: {type: string, format: uuid}
        app_user_id: {type: [string, 'null'], format: uuid}
        scopes: {type: array, items: {type: string, enum: [read, write, admin]}}
        team_ids: {type: array, items: {type: string, format: uuid}}
        expires_at: {type: [string, 'null'], format: date-time}
        last_used_at: {type: [string, 'null'], format: date-time}
        last_used_ip: {type: [string, 'null']}
        revoked_at: {type: [string, 'null'], format: date-time}
        created_at: {type: string, format: date-time}
    ApiKeyCreate:
      type: object
      required: [name, scopes]
      properties:
        name: {type: string, minLength: 1, maxLength: 80}
        kind: {type: string, enum: [personal, workspace], default: personal}
        app_user_id: {type: string, format: uuid, description: 'required for kind=workspace'}
        scopes: {type: array, minItems: 1, items: {type: string, enum: [read, write, admin]}}
        team_ids: {type: array, items: {type: string, format: uuid}}
        expires_at: {type: [string, 'null'], format: date-time}
    OauthApp:
      type: object
      required: [id, client_id, name, status, scopes, redirect_uris, version]
      properties:
        id: {type: string, format: uuid}
        client_id: {type: string}
        name: {type: string}
        description: {type: [string, 'null']}
        developer_name: {type: [string, 'null']}
        logo_url: {type: [string, 'null']}
        redirect_uris: {type: array, items: {type: string}}
        scopes: {type: array, items: {type: string}}
        is_public_client: {type: boolean}
        status: {type: string, enum: [pending_approval, active, suspended, revoked]}
        app_user_id: {type: [string, 'null'], format: uuid}
        grant_count: {type: integer}
        version: {type: integer}
    OauthAppWrite:
      type: object
      properties:
        name: {type: string, maxLength: 80}
        description: {type: string}
        developer_name: {type: string}
        logo_file_id: {type: [string, 'null'], format: uuid}
        redirect_uris: {type: array, minItems: 1, items: {type: string}}
        scopes: {type: array, items: {type: string, enum: [read, write, admin, 'app:actor']}}
        is_public_client: {type: boolean}
        expected_version: {type: integer}
    OauthGrant:
      type: object
      required: [id, oauth_app_id, actor, scopes, created_at]
      properties:
        id: {type: string, format: uuid}
        oauth_app_id: {type: string, format: uuid}
        app_name: {type: string}
        actor: {type: string, enum: [user, app]}
        grantor_user_id: {type: string, format: uuid}
        scopes: {type: array, items: {type: string}}
        team_ids: {type: array, items: {type: string, format: uuid}}
        last_used_at: {type: [string, 'null'], format: date-time}
        created_at: {type: string, format: date-time}
    ConsentPreview:
      type: object
      required: [app, requested_scopes, actor_modes, allowed]
      properties:
        app: {type: object, required: [name, status], properties: {name: {type: string}, developer_name: {type: string}, logo_url: {type: [string, 'null']}, status: {type: string}}}
        requested_scopes: {type: array, items: {type: object, required: [scope, description_key], properties: {scope: {type: string}, description_key: {type: string}}}}
        actor_modes: {type: array, items: {type: string, enum: [user, app]}}
        allowed: {type: boolean}
        blocked_reason: {type: [string, 'null'], enum: [app_not_approved, app_suspended, actor_app_needs_admin, null]}
        teams: {type: array, items: {type: object, properties: {id: {type: string, format: uuid}, name: {type: string}}}}
    OauthTokens:
      type: object
      required: [access_token, token_type, expires_in, scope]
      properties: {access_token: {type: string}, token_type: {const: Bearer}, expires_in: {type: integer}, refresh_token: {type: string}, scope: {type: string}}
    AppUser:
      type: object
      required: [id, user_id, name, is_active]
      properties: {id: {type: string, format: uuid}, user_id: {type: string, format: uuid}, oauth_app_id: {type: [string, 'null'], format: uuid}, name: {type: string}, description: {type: [string, 'null']}, is_active: {type: boolean}, role_id: {type: string, format: uuid}}
    Realm:
      type: object
      required: [id, name, provider, is_enabled, is_default, version]
      properties:
        id: {type: string, format: uuid}
        name: {type: string}
        member_type: {$ref: '#/components/schemas/MemberType'}
        provider: {type: string, enum: [firebase, oidc, saml, local, magic_link]}
        issuer: {type: [string, 'null']}
        audience: {type: [string, 'null']}
        config: {type: object}
        has_secret: {type: boolean}
        allowed_email_domains: {type: array, items: {type: string}}
        require_email_verified: {type: boolean}
        is_default: {type: boolean}
        is_enabled: {type: boolean}
        last_tested_at: {type: [string, 'null'], format: date-time}
        last_test_ok: {type: [boolean, 'null']}
        member_count: {type: integer}
        version: {type: integer}
    RealmWrite:
      type: object
      properties:
        name: {type: string, maxLength: 80}
        member_type: {$ref: '#/components/schemas/MemberType'}
        provider: {type: string, enum: [firebase, oidc, saml, local, magic_link]}
        issuer: {type: string}
        audience: {type: string}
        config: {type: object}
        client_secret: {type: string, writeOnly: true}
        allowed_email_domains: {type: array, items: {type: string}}
        require_email_verified: {type: boolean}
        is_default: {type: boolean}
        is_enabled: {type: boolean}
        expected_version: {type: integer}
    SamlConfig:
      type: object
      required: [idp_entity_id, idp_sso_url]
      properties:
        idp_entity_id: {type: string}
        idp_sso_url: {type: string, format: uri}
        idp_sso_binding: {type: string, enum: [redirect, post], default: redirect}
        idp_slo_url: {type: [string, 'null'], format: uri}
        idp_metadata_url: {type: [string, 'null'], format: uri}
        sp_entity_id: {type: string, readOnly: true}
        acs_url: {type: string, readOnly: true}
        slo_url: {type: [string, 'null'], readOnly: true}
        name_id_format: {type: string, enum: [emailAddress, persistent, unspecified]}
        sign_authn_requests: {type: boolean}
        want_assertions_encrypted: {type: boolean}
        force_authn: {type: boolean}
        max_auth_age_s: {type: [integer, 'null']}
        clock_skew_s: {type: integer, minimum: 0, maximum: 300}
        jit_provisioning: {type: boolean}
        jit_default_role_id: {type: [string, 'null'], format: uuid}
        attribute_map: {type: object}
        group_role_map: {type: array, items: {type: object, required: [group], properties: {group: {type: string}, group_id: {type: [string, 'null'], format: uuid}, role_id: {type: [string, 'null'], format: uuid}}}}
        slo_enabled: {type: boolean}
        idp_certificate_pem: {type: string, writeOnly: true}
        version: {type: integer}
    SamlCertificate:
      type: object
      required: [id, use, status, fingerprint_sha256, not_before, not_after]
      properties: {id: {type: string, format: uuid}, use: {type: string, enum: [idp, sp_signing, sp_encryption]}, status: {type: string, enum: [pending, active, retiring, retired]}, fingerprint_sha256: {type: string}, not_before: {type: string, format: date-time}, not_after: {type: string, format: date-time}, cert_pem: {type: string}}
```

---

## 5. Events, notifications, webhooks, realtime

Catalogue names emitted (payloads as in `catalogs/events.md` 3.x and `addenda/01-events.md`; this feature adds only the deltas noted):
| Event | Emitted when (this feature) | Delta |
|---|---|---|
| `auth.sign_in_succeeded` | a **new** `user_sessions` row is created (login, first sight of an embedded Firebase/OIDC session, OAuth/instance login). Not for every token refresh (sampled away: refreshes and repeat embedded requests never emit) | `method enum(password,magic_link,oidc,saml,firebase_embedded,instance,break_glass)`; `workspace_id` null for instance |
| `auth.sign_in_failed` | any failed attempt; rate-limited to 1 audit row per (identifier_hash, reason) per minute, counted in a metric otherwise | `reason` = reason code of 7.2 |
| `auth.two_factor_changed` | TOTP enabled/disabled, recovery codes regenerated | `method='totp'|'recovery'` (addendum F01) |
| `auth.session_revoked` | device revoke, revoke-all, admin revoke, SLO, password change/reset side effect, member suspension/removal sweep | as catalogue |
| `auth.ip_blocked` | allow-list rejection (sampled 1/min per ip_hash+workspace) | as catalogue |
| `auth.password_changed` | `POST /v1/me/password`, reset | addendum 01 |
| `auth_identity.linked` / `.unlinked` | JIT link / confirmation completed | addendum 01 |
| `auth_realm.created|updated|deleted|tested`, `auth_realm.certificate_rotated`, `auth_realm.certificate_expiring` | realm admin | existing |
| `security_policy.updated` | `PUT /v1/workspace/security-policy` | existing |
| `api_key.created|rotated|revoked|expiring|expired` | keys | existing |
| `oauth_app.created|updated|deleted|approved|suspended|secret_rotated|revoked`, `oauth_grant.authorized|revoked`, `app_user.created|updated|deleted` | OAuth/app users | existing |
| `member.joined` (`source`: `invitation`, `domain_auto_join`, `sso_jit`, `placeholder_claimed`, `customer_invite`), `member.placeholder_claimed`, `member.stub_created`, `member.suspended` (consumed) | provisioning | existing |
| `instance_admin.granted|revoked` | instance admins | addendum 01 |
New in `catalogs/addenda/F01-events.md`: `auth.account_locked`, `auth.refresh_reuse_detected`, `auth.break_glass_used`, `auth.signing_key_rotated`, `auth.password_reset_requested`, `member.join_requested` (pending membership awaiting approval, notifies approvers).
Consumed events: `member.suspended|removed|expired|guest_expired` and `app_user.updated(is_active=false)` and `workspace.suspended` -> job `auth.revoke_sessions_for_member` revokes sessions/keys/grants (RULE-20). `role.published` etc. are authz concerns, not consumed.
Notifications: `system_notice` to the user for new-device sign-in (when `user_prefs` allows, email `auth.new_device`), `auth_identity.linked`, `auth.password_changed`, `auth.two_factor_changed`; to approvers for `member.join_requested`; to owners for `api_key.expiring`. Webhooks: only `OAuthApp revoked` (existing). Realtime: none (security data is never pushed on SSE). Exception: `auth.session_revoked` for the current session pushes `{type:"session_revoked"}` on the user's SSE so open tabs drop to the login view within 1 s (the 30 s authorizer cache is not waited for on the client).

---

## 6. Permissions and visibility

No new atoms. Atoms used (all exist; plan keys in brackets): `me.sessions.manage`, `me.profile.edit`, `me.permissions.read` (baseline); `session.revoke.any`; `apikey.personal.manage`, `apikey.workspace.manage`, `apikey.read.all`, `apikey.revoke.any` [`api`]; `oauth_app.read|manage|approve`, `oauth_grant.revoke`, `oauth.authorize` [`oauth_apps`]; `realm.read|manage|test` [`auth_realms`]; `security_policy.read|manage`; `instance.console.access`, `instance.settings.manage`, `instance.user.manage`. `catalogs/addenda/F01-permissions.md` is not created.
| Rule | Behaviour |
|---|---|
| Customers and guests | no API keys, no OAuth, no admin pages; they do have sessions, password/2FA (local), and the "connected accounts" section hidden. Customer/guest realm settings are managed by `realm.manage` holders (internal) |
| Own vs all | key and session lists default to own; `all=true` needs `apikey.read.all`; another member's sessions need `session.revoke.any` |
| Secrets | never returned: `client_secret`, `secret_enc`, `private_key_enc`, TOTP secret after enable, API key after creation |
| Audit levels | `realm.manage`, `security_policy.manage`, `session.revoke.any`, `apikey.workspace.manage`, `oauth_app.*`: `security` (denials logged and SIEM eligible); others `log` |
| Public endpoints | no permission; protected by rate limits and anti-enumeration (RULE-3) |
| Visibility | security data (sessions, keys, realms) is `internal` visibility only; never part of any customer-facing query |

---

## 7. Business rules and edge cases

### 7.1 Rules (each testable; ID = test name prefix `RULE-n`)
**Token verification**
1. RULE-1: Firebase token accepted iff signature (RS256, `kid` from cached JWKS), `iss == https://securetoken.google.com/<project_id>`, `aud == <project_id>`, `exp` in future and `iat` in past (leeway 60 s), `sub` non-empty (<= 128 chars), `auth_time <= now+leeway`, `exp - iat <= 3600 s`. `alg` other than RS256 (Firebase) / the realm's `allowed_algs` (default RS256, ES256, EdDSA, PS256) -> `invalid_token`. `none`, `HS*` always rejected.
2. RULE-2: JWKS cache: keyed by `jwks_uri`; honours `Cache-Control: max-age` clamped to [5 min, 24 h]; unknown `kid` triggers at most **one refetch per 60 s per URI** (singleflight) so random-`kid` floods cannot hammer the IdP; stale keys are served up to 24 h when refetch fails (`stale-if-error`); keys removed upstream are dropped at the next successful fetch. Token larger than 8 KiB -> `invalid_token` before any parsing.
3. RULE-3: No enumeration: login, forgot-password, magic-link request, discover always return the same status/body/timing class for unknown vs known accounts (dummy argon2id verify on unknown email; 202 for requests; constant-ish response by always doing the DB lookup and a fake mail-queue write).
4. RULE-4: Realm is resolved from `(iss, aud)` (+ Firebase `firebase.tenant` vs `config.tenant_id`) via `auth.resolve_realm`; several matches -> use `X-Draqen-Workspace`, else the caller's memberships, else 400 `workspace_required`. Disabled realm -> 401 `realm_disabled`.
5. RULE-5: OIDC/Firebase `accept_bearer=false` realms do not accept raw IdP tokens as bearer (only the browser flow, which mints a Draqen session).
6. RULE-6: Draqen-signed tokens: `iss='draqen'`, `aud` = realm id (or `draqen-instance`), `typ` in `access|mfa|view_as|instance`; `kid` must exist in `auth_signing_keys` with status active/retiring; access TTL 15 min; `mfa` token TTL 5 min and usable only on `/auth/mfa/verify`; a token of one `typ` is never accepted where another is expected.
7. RULE-7: `dq_` keys are looked up by sha256 of the full key; format check (`^dq_[A-Za-z0-9]{8}_[A-Za-z0-9]{40}$`) happens before hashing; revoked, expired (past `expires_at`, except rotated-from within grace), owner suspended/removed, or `app_users.is_active=false` -> 401 `invalid_token` / `app_user_disabled`.
8. RULE-8: Every token type resolves to exactly one member of exactly one workspace. A Firebase/OIDC token valid for several workspaces requires the hint header; the same header is **ignored** for API keys/OAuth tokens (they carry their workspace) and a mismatching header -> 400 `workspace_mismatch`.

**Provisioning**
9. RULE-9: Identity linking by email (attach an `auth_identities` row to an existing `users` row) is automatic only when `email_verified=true` AND one of: (a) issuer in instance `auth.trusted_issuers`; (b) the email's domain is verified in `domain_join_rules.verified_at` of the realm's workspace; (c) the user has no identity yet and has a pending invitation/placeholder/stub for this workspace. Otherwise: 403 `identity_link_confirmation_required`, a `link_identity` challenge mail is sent, link completes when the user clicks it while signed in via the new identity. This blocks a rogue realm from capturing another person's global user row.
10. RULE-10: First-request provisioning is concurrency-safe: in-process singleflight by `(issuer, subject, workspace)` plus `INSERT ... ON CONFLICT DO NOTHING` on `auth_identities`, `workspace_members(workspace_id,user_id)` and `user_sessions(workspace_id,user_id,session_key)`; embedded first load fires 10+ parallel requests and exactly one membership/one `member.joined`/one seat count results.
11. RULE-11: Membership resolution order (stop at first hit): active membership -> pending invitation for the email (or `invite` token) -> `domain_join_rules` for `(domain, member_type of realm)` (`auto_join` joins, `approval` creates `pending` + `member.join_requested` and returns 403 `membership_pending`, `match_only` never joins) -> SAML/OIDC `jit_provisioning` (SAML) / realm `config.jit` (OIDC) -> placeholder claim per `placeholder_claim` (`auto_verified_email`, `invite_required`, `off`) -> stub claim (customer realm, magic link only) -> 403 `no_membership`.
12. RULE-12: Realm member type must equal the membership member type, otherwise 403 `wrong_realm` (a customer cannot sign in through the staff realm; first-time provisioning creates the membership with the realm's member type, never anything else).
13. RULE-13: Seat check (`identity.seat_units(ws)` vs `members.max`) runs inside the provisioning transaction under `pg_advisory_xact_lock(hashtext('seat:'||ws))` before any membership turns `active` (join, JIT, claim, auto-join, invite accept, unsuspend path not here). Over the limit -> 403 `seat_limit_reached` `{seats_used, seats_limit}`, nothing created. Pending, placeholder, stub, app user: no seat.
14. RULE-14: Claiming: placeholder/stub flips only through a verified email equal to `users.email` (case-insensitive); if a different active user owns the email the claim becomes a merge (01 3.2.1). Claim emits `member.placeholder_claimed` and `member.joined(source='placeholder_claimed')`; the same `users.id` is kept so history stays attributed. Stubs claim only via the customer realm's magic link (or an invitation).
15. RULE-15: IdP groups (`groups_claim`, SAML `group_role_map`) synchronise only `groups` rows with matching `source`; manual groups and direct role assignments are untouched; a group removed upstream removes the user from that group at next login. Base role is never changed by group sync.
16. RULE-16: Expired (`expires_at` past), suspended, removed memberships: 403 `membership_expired|membership_suspended|no_membership`; `users.status` of `suspended`/`deactivated` -> 403 `user_suspended`; `workspaces.status<>'active'` -> 403 `workspace_suspended`.

**Policy enforcement (evaluated in this order, first failure wins)**
17. RULE-17: Order: token valid -> realm enabled -> user/workspace/membership state -> `allowed_providers[member_type]` contains the realm provider (`provider_not_allowed`; `apikey`/`oauth` principals exempt, they have policy of their own) -> `sso_required_domains` (email domain listed and provider not in `oidc|saml|firebase-with-SSO sign_in_provider`) -> `ip_allowlist` -> `session_max_age_s` -> 2FA -> session revocation -> step-up (per endpoint).
18. RULE-18: 2FA satisfied by: Firebase claim `firebase.sign_in_second_factor` present (or realm `mfa_claim`), OIDC `amr` containing `mfa|otp|hwk|sms` (or realm `mfa_claim`), SAML `AuthnContextClassRef` containing `MultiFactor|mfa`, local/magic-link session with `amr` containing `otp` or `recovery`. Not satisfied and `require_2fa[member_type]`: local realm -> session issued with `mfa.enroll_required=true` and a **restricted** access token (`scp=enroll`) that can call only `/me/auth`, `/me/2fa/*`, `/auth/logout`; other realms -> 403 `two_factor_required` with `extensions.enroll_url` (the IdP is where 2FA is set).
19. RULE-19: IP allow-list: client IP is `requestContext.http.sourceIp` (Lambda) or the right-most untrusted entry of `X-Forwarded-For` given `TRUSTED_PROXY_COUNT` (server mode); applies to `apply_to` member types and to every principal type of that member (keys and OAuth included; instance admins use the instance allow-list instead); IPv4/IPv6 CIDR; rejection 403 `ip_not_allowed` + `auth.ip_blocked`. Saving a policy that would block the saving admin's current IP is refused (RULE-26).
20. RULE-20: Revocation: `user_sessions.revoked_at` set -> that `session_key` is denied for the revoked session forever (a Firebase session with the same `sub`+`auth_time` stays denied until the user signs in again, because `auth_time` changes). Suspending/removing a member, deactivating a user, disabling an app user, deleting an app, suspending a workspace revokes sessions, API keys' effectiveness (checked at use), OAuth grants' effectiveness; effective within the authorizer TTL (<= 30 s); sensitive writes (those with `x-draqen-step-up`) re-check revocation uncached.
21. RULE-21: `session_max_age_s`: `now - auth_time > max` -> 401 `session_expired` (`extensions.reason='max_age'`); for Draqen-signed sessions the refresh token also dies at `auth_time + max`; the host must re-authenticate (a forced `getToken(true)` cannot extend `auth_time`).
22. RULE-22: OAuth: `oauth_policy.require_admin_approval` -> authorization blocked until `status='active'`; `actor=app` grants need `oauth_app.approve`-level consent by an admin (`app:actor` scope) and act as the app user; `actor=user` grants act as the grantor and are intersected with the grantor's permissions at use time; scopes narrowed at consent are enforced; refresh rotation with **reuse detection** (reuse of a rotated token revokes the whole grant, emits `oauth_grant.revoked`); `redirect_uri` exact match (https; `http` only for `localhost`/`127.0.0.1`/`[::1]`); PKCE S256 mandatory for all clients; codes live 60 s, single use.
23. RULE-23: Key policy at creation and rotation: scopes within `api_key_policy.allowed_scopes`; expiry required when `require_expiry`, never beyond `max_expiry_days`; `personal_keys_enabled=false` blocks personal key creation (existing keys keep working until revoked, flagged in UI); a key's effective permissions = owner's effective permissions AND scope level AND team restriction AND `x-draqen-api-scope` of the operation (`admin` >= `write` >= `read`); a key never exceeds its owner (ADR-008). Key management, 2FA, password, realm and policy endpoints refuse non-session principals (`session_required`).
24. RULE-24: Step-up: operations tagged `x-draqen-step-up: N` require `now - auth_time <= N s`; otherwise 401 `reauth_required` with `extensions.max_age_s`. Host applies a forced re-authentication (`reauthenticateWithCredential` or provider popup) then retries (UI handles it, 9.2). API keys and OAuth tokens never pass step-up (they are refused as RULE-23).
25. RULE-25: Rotation: `POST /api-keys/{id}/rotate` creates a new key with the same settings; old key stays valid for `grace_hours` (<= 24) then is revoked by job; secrets shown once; `api_key.rotated` emitted.
26. RULE-26: Lockout guards on write: security-policy and realm writes are refused (422 `lockout_guard`) when they would (a) leave a member type that has active members with **no enabled realm** whose provider is in `allowed_providers`, (b) make the acting admin's current realm/provider/IP invalid, (c) require 2FA for a type whose only realms are `magic_link`/`firebase` without a known second factor (warning, `dry_run` impact report instead of refusal), (d) remove the last owner's ability to sign in. `dry_run` always returns the impact numbers.
27. RULE-27: Local credentials: min length from realm config (>= 12, default 12), max 256 bytes; rejected when in the embedded 10k breached/common list or equal to the email local part; argon2id `m=64 MiB, t=3, p=1` (configurable per profile, parameters stored in the PHC string and rehashed on login when weaker than current); hashing concurrency limited by a semaphore (Lambda memory is the limiter); failed attempts: 5 failures -> `locked_until = now + 2^(n-5) minutes` capped at 60 min, reset on success, lockout never reveals existence (same 401 `invalid_credentials`), emits `auth.account_locked` once.
28. RULE-28: TOTP: RFC 6238 SHA-1, 6 digits, 30 s step, window +-1 step, accepted step must be `> totp_last_step` (replay-safe); recovery codes: 10 x 10-char (base32 groups), argon2id hashed, single use; secret setup is pending for 10 min (in `auth_challenges` payload, not in `local_credentials`) and becomes active only after a valid code (`enable`); disabling is refused when 2FA is required by policy (403 `two_factor_required`) unless an admin first relaxes the policy.
29. RULE-29: Magic link: 256-bit code, sha256 stored, TTL = realm `link_ttl_s` (default 900, max 900), single use, bound to the requesting `workspace_id`+`realm_id`+email; **redeem is POST** (the link opens a UI page that posts the code) so mail scanners that prefetch GET links never consume it; max 5 requests per email per hour and 20 per IP per hour; allowed only when a membership/invitation/stub/domain rule path exists or `config.allow_signup` with `customer_self_signup.enabled`; otherwise 202 with no mail (RULE-3). Redeem on a stub claims it (RULE-14).
30. RULE-30: SAML assertion validation is exactly the list in `01` 3.5.3 step 2 plus: reject responses where the signature does not cover the assertion that is consumed (XML signature wrapping), reject multiple assertions/`EncryptedAssertion` mixtures, NameID text is taken from the **first text node only** (comment-injection class of bugs), `Recipient` must equal the ACS URL, `SubjectConfirmation` method bearer, `OneTimeUse` honoured via the replay cache, DTD/external entities disabled, response size <= 1 MiB, `Destination` checked for signed responses, `InResponseTo` required unless IdP-initiated is enabled, metadata fetch SSRF-guarded.
31. RULE-31: OIDC browser flow: authorization code + PKCE S256, `state` and `nonce` single-use in `auth_challenges` (10 min), ID token verified like a bearer token plus `nonce`, `at_hash` when present; `return_to` must be a relative path or an origin in the workspace allow-list; tokens never in URLs (fragment one-time exchange code, 60 s, RULE in 4.2); discovery URL and `jwks_uri` must be `https` and resolve to public IPs (SSRF guard re-checked at dial time) unless `auth.allow_private_idp_hosts` (on-prem).
32. RULE-32: Draqen-signed refresh tokens: opaque 256-bit, sha256 stored, sliding 30 days capped by `auth_time + session_max_age_s`; rotation on every use; reuse of a rotated token inside a family revokes the family and the `user_sessions` row (emits `auth.refresh_reuse_detected`), with a 10 s grace for the identical previous token to tolerate a double-submit from two tabs.
33. RULE-33: Instance admins: token `aud='draqen-instance'`; verified only against `instance_auth_realms` and `instance_admins` (`revoked_at IS NULL`, user `active`); always requires MFA claim (`amr`/`AuthnContext`); no `app.workspace_id` is ever set; sessions 8 h idle-bounded, absolute 24 h, IP allow-list from instance config; tenant tokens are never accepted at `/v1/instance/*` and instance tokens never at tenant routes (`wrong_audience`). Bootstrap: first boot reads `DRAQEN_INSTANCE_ADMINS` (emails) and optional `DRAQEN_INSTANCE_REALM_*` env to seed rows; the grant becomes effective at the first sign-in of that email through an instance realm. `break_glass` (CLI `draqen instance break-glass --email <e>`, only when `auth.break_glass_enabled`) prints a one-time 15-minute login URL, marks the session `amr=['break_glass']`, emits `auth.break_glass_used`, and is refused when the instance has a working realm unless `--force`.
34. RULE-34: Stub and placeholder users can never reach a session except through the claim path (RULE-14/29); `users.status in (invited, placeholder, stub)` with a token -> 403 `account_not_claimed` with a UI hint to use the claim/magic-link flow.
35. RULE-35: Tenant isolation: every query after realm resolution runs with `app.set_context`; an authenticated principal can never be re-pointed to another workspace by a header (RULE-8); cross-workspace tokens (same Firebase user in two workspaces) are separate `user_sessions` rows; revoke in one does not affect the other.
36. RULE-36: Rate limits (via `ratelimit.Take`): login/MFA/reset/magic-link request per IP 20 per 10 min and per identifier 10 per 10 min; MFA verify 5 attempts per `mfa_token` then the token is dead; token endpoint 600/min per client_id; refresh 60/min per session; `discover` 30/min per IP; authenticated traffic follows 12 section 8 (key 2,500/h, OAuth 5,000/h). Over limit: 429 `ratelimited` with `Retry-After`; cost per endpoint is the `x-draqen-rate-cost` value.
37. RULE-37: Last-seen writes (`user_sessions.last_seen_at`, `workspace_members.last_active_at`, `api_keys.last_used_at`/`use_count`, `oauth_grants.last_used_at`) are throttled/batched (5 min / 5 min / 1 min / 5 min) and never block or fail a request.
38. RULE-38: Sensitive values never in logs: tokens, codes, API keys, passwords, SAMLResponse, secrets; logs carry `jti`/key `prefix`/`session_id`, `ip_hash`, `ua_hash` (salted per instance).
39. RULE-39: View-as tokens (`typ=view_as`) are verified, then every non-GET method is refused with 403 `view_as_read_only` before reaching a handler (counted into `view_as_sessions.blocked_write_count`).

### 7.2 Reason codes (`extensions.reason`; i18n key `auth.reason.<code>`)
| HTTP | reason | Meaning / client action |
|---|---|---|
| 401 | `missing_token`, `invalid_token`, `token_expired`, `invalid_credentials` | retry once with `getToken(true)` for `token_expired`; otherwise login |
| 401 | `session_expired` (`max_age`), `session_revoked`, `realm_disabled`, `reauth_required`, `wrong_audience` | login again / step-up (`max_age_s`) |
| 403 | `no_membership`, `membership_pending`, `membership_suspended`, `membership_expired`, `wrong_realm`, `account_not_claimed`, `user_suspended`, `workspace_suspended` | "ask an admin" / waiting screens |
| 403 | `two_factor_required`, `sso_required`, `provider_not_allowed`, `ip_not_allowed`, `identity_link_confirmation_required`, `seat_limit_reached`, `app_user_disabled`, `session_required`, `view_as_read_only`, `oauth_app_not_active` | per-reason screens (9.2) |
| 400 | `workspace_required`, `workspace_mismatch` | choose workspace |
| 422 | `lockout_guard`, `weak_password`, `policy_violation` | form errors |

### 7.3 i18n keys for errors/messages
`auth.error.<reason>.title|body|action` for every reason above; `auth.email.*` templates; keys listed fully in 9.7.

---

### 7.1 Decided Nov 17 (D-F01-4, D-F01-5, D-F01-8, D-F02-6, D-F14-7)
- **IP allow-list and tokens.** The workspace allow-list applies to API keys and OAuth access tokens by default. Workspace setting `security.ip_allowlist_applies_to_tokens` (default `true`) lets an admin switch it off for app tokens and API keys (audited, warning shown: CI runners need their CIDRs when on). Interactive sessions are always checked.
- **Deploy-time superadmin bootstrap.** The first boot creates the instance-realm superadmin from a deployment-supplied secret (CDK context / compose parameter referencing Secrets Manager or a secret file; no literal password in templates). First login forces password rotation and TOTP enrolment; until then no instance token is issued. Missing parameter fails the deploy.
- **Break-glass.** `auth.break_glass_enabled` defaults to **false everywhere** (this replaces the earlier on-prem default of true in Q9). When enabled, `draqen auth break-glass --user <superadmin>` issues a one-time link (single use, 15 min, bound to the superadmin user, requires MFA after redeem), every issue/redeem is audited and notifies the other superadmins.
- **Auto-link.** An external identity links to an existing user by email only when the issuer is in `auth.trusted_issuers` or the realm has a verified domain; otherwise the user must confirm via a magic link or existing session.
- **Invites.** Customer admins invite customer users only; `can_grant_admin` default false (staff promote admins). Invite addresses must be on verified customer domains; the instance superadmin alone may set `customers.invite_any_domain` per workspace (default false; audited; not editable by workspace admins).
- **Ban enforcement.** A banned scope (F25 7.11) is denied in the authorizer and in `authz.Can` before any data handler runs; only auth, health and ban-screen endpoints respond. Automation detection on banned scopes is best effort (signals in F25 7.11) and feeds the superadmin.

## 8. Backend design

### 8.1 Package layout (`draqen-api/`)
```
cmd/authorizer/main.go                 # Lambda authorizer entry (HTTP API payload v2, simple response)
cmd/server/                            # same Authenticator as middleware (inline mode)
internal/auth/
  principal.go  context.go  middleware.go  result.go            # types, ctx helpers, middleware.Auth
  authenticator.go                    # orchestrates stages (8.2)
  stage_parse.go stage_verify.go stage_realm.go stage_member.go stage_policy.go stage_session.go
  cache.go                            # LRU+TTL (identity, realm, key, session revocation), singleflight
  reasons.go  problem.go              # reason codes -> problem+json
  verify/  jwks.go  firebase.go  oidc.go  draqen.go  alg.go  ssrf.go
  keys/    signer.go  store.go  rotate.go                       # auth_signing_keys, EdDSA
  local/   password.go  argon.go  breached.go  totp.go  recovery.go  lockout.go
  magiclink/ request.go  redeem.go  mail.go
  oidcflow/ start.go  callback.go  state.go
  saml/    metadata.go  authn_request.go  acs.go  validate.go  certs.go  slo.go  attrs.go
  session/ create.go  touch.go  revoke.go  refresh.go  list.go
  provision/ resolve.go  link.go  membership.go  claim.go  seats.go  groups.go
  policy/  enforce.go  ip.go  twofa.go  maxage.go  stepup.go  validate.go  lockout_guard.go
  apikey/  create.go  verify.go  rotate.go  scopes.go  expiry_job.go
  oauth/   authorize.go  consent.go  code.go  token.go  refresh.go  revoke.go  client_credentials.go
  appuser/ create.go  update.go  delete.go
  realm/   service_create.go  service_update.go  service_delete.go  test.go  guard.go
  instance/ authenticator.go  login.go  session.go  breakglass.go  admins.go  bootstrap.go
  http/    handler_<op>.go           # one per operation in 4.1, <= 80 lines each
  jobs/    gc.go  rotate_keys.go  revoke_for_member.go  key_expiry.go  saml_cert.go
  testdata/ jwks/ saml/ oidc/
```
Files <= ~80 lines (handlers) / ~150 (shared), per ADR-011.

### 8.2 Authenticator pipeline (pseudocode; the Lambda authorizer and the HTTP middleware both call it)
```go
func (a *Authn) Authenticate(ctx context.Context, r AuthRequest) (Result, error) {
    cred, err := parseCredential(r.Authorization)            // Bearer; len<=8KiB; classify by prefix:
    if err != nil { return unauth("missing_token") }          //   dq_ -> apikey, dqo_ -> oauth, 3 dots -> jwt
    key := cacheKey(cred.Hash, r.WorkspaceHint, r.IP /*/24 or /56 bucket NOT used; exact*/)
    if v, ok := a.cache.Get(key); ok { return v, nil }        // TTL 30 s positive, 5 s negative (never cache 5xx)
    res := a.singleflight.Do(key, func() Result {
        var c Claims; var realm Realm; var p Principal
        switch cred.Kind {
        case KindAPIKey:  p, res = a.apiKey(ctx, cred, r)     // lookup hash -> owner member -> app user active
        case KindOAuth:   p, res = a.oauth(ctx, cred, r)
        case KindJWT:
            hdr := peekHeader(cred.Raw)                       // UNVERIFIED: only iss/aud/kid to pick verifier
            switch {
            case hdr.Iss == "draqen":            c, res = a.draqen.Verify(cred.Raw)         // EdDSA, kid in auth_signing_keys
            case isInstanceAud(hdr.Aud):         c, res = a.instance.Verify(cred.Raw)
            default:                             c, realm, res = a.external.Verify(ctx, cred.Raw, r.WorkspaceHint) // firebase/oidc: resolve_realm + JWKS
            }
        }
        if !res.OK() { return res }
        if c != nil { p, res = a.provision.Resolve(ctx, c, realm, r) } // member lookup; JIT only for external+session starts
        if !res.OK() { return res }
        if res = a.policy.Enforce(ctx, &p, realm, r); !res.OK() { return res }   // RULE-17 order
        if res = a.session.Touch(ctx, &p, r); !res.OK() { return res }            // upsert + revocation check
        return ok(p)
    })
    a.cache.Put(key, res, ttlFor(res, p))                    // ttl = min(30s, exp-now)
    return res, nil
}
```
Notes: the cache key includes the **exact IP** (allow-list is IP-sensitive) and the workspace hint; the API Gateway authorizer identity sources are the same three values (8.6). `Result` for non-ok is cached 5 s to absorb retry storms (never for `seat_limit_reached` or `rate-limited`).

### 8.3 Key algorithms and payloads
**`auth_challenges.payload` schemas (v1)**: `oidc_state`: `{v, realm_id, nonce, pkce_verifier_enc, return_to, invite, force_authn, exchange:false}`; exchange code: `{v, exchange:true, session_id, refresh_token_enc}`; `saml_request`: `{v, request_id, relay, return_to, invite, force_authn}`; `saml_assertion`: `{v, assertion_id}` (unique via `code_hash=sha256(realm||assertion_id)`; TTL = assertion validity + skew); `mfa_login`: `{v, user_id, realm_id, attempts, methods, client}`; `link_identity`: `{v, user_id, provider, issuer, subject, email}`; TOTP pending setup: `{v, secret_enc}` with `purpose='mfa_login'`-distinct kind `totp_setup` (Q2 adds it; omitted above for brevity: allowed purposes are exactly Q2 plus `totp_setup`).

**Provisioning `Resolve`** (single transaction under `draqen_auth`, RLS context set to the realm's workspace):
```
1. user := identities.find(provider, issuer, subject)                // hot, cached
2. if user == nil:
     if !claims.EmailVerified && realm.RequireEmailVerified -> deny(invalid_token)
     if !realm.emailAllowed(claims.Email)                    -> deny(provider_not_allowed)
     u := users.byEmail(claims.Email)
     if u != nil && !canAutoLink(u, realm, claims)           -> sendLinkChallenge(); deny(identity_link_confirmation_required)   // RULE-9
     if u == nil { u = users.insert(kind=human, status=active|from stub/placeholder claim) }
     identities.insertOnConflictDoNothing(...); emit auth_identity.linked (if u pre-existed)
3. enforce users.status (RULE-16, RULE-34)
4. m := members.get(ws, user)
   if m == nil: m, outcome = joinPaths(ws, user, realm, claims)      // RULE-11, seat check RULE-13 under advisory lock
   if m.status=='pending' -> deny(membership_pending)
5. if realm.provider in (oidc,saml): SyncIdPGroups(...)
6. return Principal{...}
```
**Draqen session creation** (`session.Create`): upsert `user_sessions` with `session_key = sha256(realm_id || session_id)`, `client`, `amr`, `auth_time=now`; insert `session_refresh_tokens` family; mint access JWT; emit `auth.sign_in_succeeded`; send `auth.new_device` mail when UA/IP combination not seen in 90 days (`user_sessions` look-back).
**Firebase/OIDC session discriminator**: `session_key = sha256(iss||sub||auth_time)`; client from `X-Draqen-Client`; upsert on first sight, `ON CONFLICT (workspace_id,user_id,session_key) DO UPDATE SET last_seen_at = GREATEST(...)` only when older than 5 min.

**Hot SQL**
```sql
-- API key (cached 30 s by hash)
SELECT k.id, k.workspace_id, k.owner_user_id, k.kind, k.scopes, k.expires_at, k.revoked_at,
       wm.id AS member_id, wm.member_type, wm.status, wm.expires_at AS member_expires_at,
       u.status AS user_status, au.is_active AS app_active,
       COALESCE(array_agg(kt.team_id) FILTER (WHERE kt.team_id IS NOT NULL), '{}') AS team_ids
FROM api_keys k
JOIN workspace_members wm ON wm.workspace_id=k.workspace_id AND wm.user_id=k.owner_user_id
JOIN users u ON u.id=k.owner_user_id
LEFT JOIN app_users au ON au.user_id=k.owner_user_id AND au.workspace_id=k.workspace_id
LEFT JOIN api_key_teams kt ON kt.api_key_id=k.id
WHERE k.key_hash=$1 GROUP BY k.id, wm.id, u.status, au.is_active;       -- unique(key_hash)

-- Revocation check (cached 30 s)
SELECT 1 FROM user_sessions WHERE workspace_id=$1 AND session_key=$2 AND revoked_at IS NOT NULL;

-- Throttled touch
UPDATE user_sessions SET last_seen_at=now(), last_ip=$3 WHERE workspace_id=$1 AND id=$2 AND last_seen_at < now()-interval '5 minutes';
```
All of these run as `draqen_auth` (SECURITY DEFINER wrappers `auth.lookup_api_key(hash)`, `auth.lookup_oauth_token(hash)`, `auth.resolve_realm`, `auth.touch_session`); authorizer code never receives `draqen_app`.

### 8.4 Transaction boundaries
- Authentication read path: one read-only transaction per cache miss (`draqen_auth`), no writes except throttled touches (separate, best-effort, errors swallowed, RULE-37).
- Provisioning/claim/link: single write transaction including seat check, membership insert, events (outbox), audit.
- Login (password/MFA/magic/OIDC/SAML): credential check, session + refresh + audit event in **one** transaction; mail sends go through outbox.
- Realm/policy writes: tenant transaction: lockout-guard check, write, `authz_version` bump trigger, outbox events, audit with before/after (secrets redacted).

### 8.5 Jobs and schedulers (kinds registered with 06)
| Kind | Schedule | Work |
|---|---|---|
| `auth.gc_sessions` | daily | purge sessions/refresh tokens/challenges per retention (01 3.6, 3.7); mark idle refresh families dead |
| `auth.revoke_sessions_for_member` | event-driven (`member.suspended|removed|expired`, `app_user.updated`, `workspace.suspended`) | revoke sessions, refresh families, OAuth tokens of that user in that workspace |
| `auth.rotate_signing_keys` | every 90 days | create `pending` key, promote after 24 h, retire old after max token life + 1 h; emit `auth.signing_key_rotated` |
| `auth.purge_tokens` | hourly | expired `oauth_auth_codes`, `oauth_tokens`; grace-expired rotated API keys revoked |
| `identity.api_key_expiry_warning` | daily (01) | `api_key.expiring` / `.expired` |
| `identity.saml_cert_rotate`, `identity.saml_cert_expiry_check`, `identity.saml_metadata_refresh` (01 names) | per 01 | implemented here (`internal/auth/jobs/saml_cert.go`) |
| `identity.gc_challenges` (01) | hourly | implemented here |

### 8.6 Authorizer Lambda (`cmd/authorizer`)
- Type: API Gateway **HTTP API Lambda authorizer**, payload format 2.0, **simple responses**, `authorizerResultTtlInSeconds = 30`, identity sources `$request.header.Authorization`, `$request.header.X-Draqen-Workspace`, `$context.identity.sourceIp`.
- **Annotate-only**: HTTP API turns `isAuthorized:false` into a body-less generic 403, which would break the contract (401 + `problem+json` + `reason` that the host retry logic needs). Therefore the authorizer **always returns `isAuthorized:true` for routes that require a credential** and passes `context = {auth_status, auth_reason, actor_type, user_id, workspace_id, member_id, member_type, realm_id, session_id, key_id, grant_id, scopes, team_ids, amr, mfa, auth_time, client, view_as_id}` (flat strings/numbers/booleans, `team_ids` and `scopes` comma-joined). The first middleware in `api` (`auth.Middleware`) renders 401/403 from `auth_status/auth_reason`. Missing `Authorization` on a protected route: authorizer returns `auth_status=unauthenticated, reason=missing_token`.
- Public routes (section 4 `security: []`) are attached without the authorizer; they still call `ratelimit.Take` themselves.
- Re-validation in `api`: `auth.Middleware` trusts the context only when `requestContext.authorizer.lambda.auth_status` is present **and** the request came through API Gateway (`requestContext.apiId` matches env); in `cmd/server` (no gateway) it calls the same `Authenticator` inline (default for on-prem/dev; CDK flag `authorizer: lambda|inline`, default `lambda` per ADR-011, switchable without code change). Then it opens the tenant tx, calls `app.set_context(ws, user, member_type, actor_type)` first, reads `authz_version`.
- **Spike patch (Nov 19), S1 H4 (local emulation):** Floci implements Lambda authorizer result caching for REST APIs only; for HTTP APIs `authorizerResultTtlInSeconds: 60` produced 5 authorizer invocations for 5 identical calls. **The API GW authorizer cache layer is therefore NOT emulated locally**: no local or Floci test may depend on "the second call does not invoke the authorizer"; the authorizer is unit-tested in process (annotate-only mode, simple response, `valid:"false"` context all verified to behave as on AWS in Floci: allow 200, deny 403, missing identity source 401, context at `requestContext.authorizer.lambda`) and the cache TTL and revocation lag are verified in the nightly real-AWS smoke (`testing-strategy.md` D-test-9). The in-process `Authn.cache` and `jwks` layers are covered by unit tests as before.
- Caching layers: API GW cache (30 s, keyed by the three identity sources) -> in-process `Authn.cache` (30 s) -> `jwks` cache (5 min-24 h) -> DB. Worst-case revocation lag = 30 s (API GW layer) plus up to 10 s (in-process layer, TTL fixed at 10 s so the two windows add up to <= 40 s). Sensitive operations re-check uncached (RULE-20).
- Cold start budget: authorizer binary shares the module, ~25 ms init, DB pool 1 (`draqen_auth`), no migrations; memory 256 MB (argon2 is never run in the authorizer).
- Failure mode: authorizer error/timeout -> API GW 500; `api` Lambda **never** falls back to trusting an unauthenticated request. Metrics in 12.

### 8.7 API key / OAuth scope mapping
`x-draqen-api-scope` is generated from OpenAPI into `routes_gen.go`; default derivation: GET/HEAD and operations tagged `readonly-post` (queries) -> `read`; other mutations -> `write`; operations under `/auth-realms`, `/workspace/security-policy`, `/oauth-apps`, `/app-users`, `/members/*/role`, `/roles`, `/webhooks` admin ops, `/instance` -> `admin`. A principal with scopes S may call op with required level L iff `max(level(S)) >= L`. Then `authz.Can` runs with the owner's snapshot and the team restriction is applied to team-scoped resources (ADR-008).

### 8.8 Host <-> component token contract (backend side)
Requests carry `Authorization: Bearer <token>`, `X-Draqen-Workspace: <slug|id>` and `X-Draqen-Client: embedded|web|pwa|cli|mcp`. 401 responses carry `WWW-Authenticate: Bearer error="invalid_token"` only for `token_expired|invalid_token`; the component retries once with `getToken(true)` for exactly those reasons. CORS: allowed origins per workspace config, `Authorization, X-Draqen-Workspace, X-Draqen-Client, Idempotency-Key, Content-Type` allowed; preflight answered by `api` without authorizer.

### 8.9 Realm admin specifics
- `test`: Firebase: fetch JWKS, check project id format; OIDC: discovery document + JWKS, `iss` equals configured issuer, supported algs; SAML: metadata/certs parse and validity window, clock skew note, SP metadata self-check, ACS reachable; local/magic link: mail template renders, SMTP/provider health (06). Result stored in `last_tested_at/last_test_ok`, event `auth_realm.tested`; `test_login_url` starts a real flow with `?test=1` that ends on an admin page showing mapped claims (no session created).
- Create/update validation: provider/entitlement matrix (OIDC needs `auth_realms` Plus; SAML and customer realms Enterprise: 402 `entitlement_required` with `feature`), `issuer/audience` uniqueness, `allowed_email_domains` lower-cased and syntactically valid, `config` validated against JSON schema v1 per provider (additions in Q7: `accept_bearer bool=true`, `discovery_url`, `jwks_uri`, `allowed_algs[]`, `pkce bool=true`, `trust_email bool=true`, `jit bool=false`).
- Default seed per new workspace (13): realm "Staff (host Firebase)" when instance config `auth.default_firebase_project` exists, else "Staff (local)" on on-prem profile; customer realm absent (admin adds).

---

## 9. UI design

### 9.1 Feature folders
`src/features/auth/` (standalone login, realm pick, 2FA enrol gate, claim/pending screens, OAuth consent, `AuthClient`), `src/features/preferences/security/` (personal sections), `src/features/admin-access/realms/` (Auth realms page), `src/features/instance-login/` (instance login, mounted only at `/instance/login`).
Shared module (not Shadow DOM bound): `src/core/auth/token-provider.ts`.

### 9.2 Token handling between host and `<draqen-app>` (embedded)
```ts
// src/core/auth/token-provider.ts
export interface HostAuth { getToken(forceRefresh?: boolean): Promise<string | null>; }
export function createApiClient(host: HostAuth, opts: {apiUrl: string; workspace: () => string}) {
  let inflightRefresh: Promise<string|null> | null = null;
  const refresh = () => (inflightRefresh ??= host.getToken(true).finally(() => { inflightRefresh = null; }));
  return async function request(path: string, init: RequestInit = {}, retried = false): Promise<Response> {
    const token = await host.getToken(false);                  // never cached by Draqen, never stored
    if (!token) throw new AuthError('missing_token');
    const res = await fetch(opts.apiUrl + path, withHeaders(init, token, opts.workspace()));
    if (res.status === 401 && !retried) {
      const p = await readProblem(res);
      if (p.reason === 'token_expired' || p.reason === 'invalid_token') {
        const t = await refresh(); if (t) return request(path, init, true);   // exactly one retry, coalesced
      }
      emitAuthError(p); return res;                            // reauth_required, session_expired, ...
    }
    if (res.status === 403) emitAuthError(await readProblem(res.clone()));
    return res;
  };
}
```
- Single-flight refresh: N parallel 401s trigger one `getToken(true)`.
- `draqen:auth-error` CustomEvent (composed, bubbles out of the shadow root): `detail = {status, code, reason, request_id, max_age_s?, enroll_url?, retry_after_s?}`. Host reactions documented in the embedding guide: `session_expired|reauth_required|session_revoked` -> host re-login (`reauth_required` -> forced re-authentication then `el.retryAuth()`); `no_membership|membership_pending|…` -> host may ignore (component shows the screen).
- Public method `el.retryAuth()` re-runs the failed boot request set. Property `el.workspace` (slug). No token is ever stored by Draqen (embedded); for iframe mode (ADR-003) the same `HostAuth` is implemented over `postMessage` `{type:'draqen:getToken', force}` with an origin allow-list and request ids, 10 s timeout.
- SSE/stream: the stream client uses `fetch` streaming with the bearer; on 401 it reconnects after one forced refresh; heartbeat re-validates every 5 min via `GET /v1/me/auth` (cheap) so a revoked session surfaces within <= 5 min even when idle (plus the push in section 5).
- 403 screens (component-rendered inside the shadow root, `AuthGate`): `NoMembership` ("Ask an admin", shows workspace name + email), `MembershipPending`, `TwoFactorRequired` (link to `enroll_url` or host), `SsoRequired`, `ProviderNotAllowed`, `IpNotAllowed`, `SeatLimit` (admins see upgrade link), `WorkspaceSuspended`, `UserSuspended`. All offline-safe (no fetch).

### 9.3 State and storage rules
Security data (sessions, keys, realms, grants) is **not** in the sync store and never in IndexedDB/service-worker caches (`Cache-Control: no-store` on all `/auth*`, `/me/auth`, `/api-keys`, `/me/sessions`). Pages use plain query hooks (`useAuthQuery`) with in-memory cache, refetch on focus, optimistic updates only for revoke actions (rollback on failure). Standalone `AuthClient`: access token in memory; refresh token in IndexedDB store `draqen-auth` (D-F01-3); cross-tab coordination with `BroadcastChannel('draqen-auth')` (one tab refreshes, others receive the new access token; logout in one tab logs out all).

### 9.4 Standalone login views (`src/features/auth/`)
| Component | Props / state | States |
|---|---|---|
| `AuthShell` | `workspace: WorkspaceRef`, children; branding logo/name from `GET /auth/realms` | loading skeleton only on very first visit; error (workspace not found -> `WorkspaceNotFound`) |
| `LoginPage` | route `/:workspace/login?return_to=&invite=`; email-first `EmailStep` -> `POST /auth/discover` -> picks realm or shows `RealmPicker` | loading, empty (no enabled realm: "Sign-in is not configured, contact an administrator"), error, rate-limited (countdown from `Retry-After`) |
| `RealmPicker` | `realms: PublicRealm[]`, groups by member type tabs only when staff and customer realms both exist; remembers last choice per workspace in `localStorage` (non-secret) | keyboard: arrows + Enter |
| `PasswordForm` | email, password (show/hide), "Forgot password"; submit disabled while pending; generic error "Email or password is incorrect" | locked (`429`) shows generic message |
| `MfaForm` | `mfa_token`, method tabs (authenticator code, recovery code, email code); 6-digit segmented input with paste support; attempts left hidden | expired token -> back to password |
| `MagicLinkForm` / `MagicLinkSent` / `MagicLinkRedeem` | request form; "check your email" with resend (30 s cooldown); redeem page posts code on mount with button fallback (`Continue`) | invalid/expired -> request new |
| `OidcRedirect` / `SamlRedirect` | navigates `window.location` to `start_url`; `AuthComplete` reads `#code=`, removes it from history (`history.replaceState`), calls exchange | error -> `AuthError` with reason text |
| `ForgotPassword` / `ResetPassword` | always shows the same confirmation; reset has password strength meter (zxcvbn lazy chunk) and policy hints | weak password inline |
| `EnrollTwoFactorGate` | shown when `mfa.enroll_required`; blocks app until `TotpSetup` completed; logout allowed | |
| `InviteLanding` | `/invite/:token`: shows workspace, inviter, role (from the invitation preview endpoint `GET /v1/invitations/preview?token=` consumed from the members feature), picks realm and continues with `invite` param | expired/revoked/used -> specific messages |
| `ClaimNotice` | after claim of placeholder/stub: "We found your imported account" one-time toast | |
| `OAuthConsent` | `/oauth/consent`: `ConsentPreview` fetch, scopes list with plain-language `description_key`, actor mode radio (acting as you / as the app, only when allowed), team restriction chips, Allow / Deny | blocked reasons shown with explanation |
Standalone router: `/:workspace/login`, `/:workspace/login/mfa`, `/:workspace/login/magic`, `/auth/complete`, `/auth/error`, `/invite/:token`, `/oauth/consent`, `/instance/login`.
Shortcuts (08): only generic `Enter` submit, `Esc` back; no global shortcuts are active before authentication.

### 9.5 Personal "Security & access" (`src/features/preferences/security/`)
| Section component | Content | Mutations |
|---|---|---|
| `ProfileAuthSummary` | provider, realm, auth time, identities list, "Change password" (only `can_change_password`), "2FA managed by <idp|host>" note when `managed_by!=draqen` | `POST /me/password` (step-up dialog first) |
| `TwoFactorCard` | status; `TotpSetupDialog` (QR as inline SVG generated client-side from `otpauth_uri`, manual secret, 6-digit confirm, then `RecoveryCodesDialog` with copy/download and "I saved them" gate); disable disabled-with-tooltip when policy requires | `totp/setup`, `totp/enable`, `DELETE totp`, `recovery-codes` |
| `ApiKeysCard` (hidden when no `apikey.personal.manage`, plan `api`) | table: name, prefix `dq_ab12cd34…`, scopes badges, teams, expires (red <7 d), last used (+IP), actions Rotate / Revoke; `CreateKeyDialog` (name, scopes limited by policy, team restriction multiselect, expiry presets 30/90/365 d or none when allowed); `SecretOnceDialog` shows the key once, copy button, acknowledges before closing | create, rotate, revoke (optimistic remove, rollback) |
| `SessionsCard` | list from `GET /me/sessions` with current badge, device label, location approx, last active, "Sign out" per row, "Sign out of all other devices" | revoke, revoke-all |
| `ConnectedAccountsCard` | OAuth grants (`GET /me/oauth-grants`: app, actor mode, scopes, last used, Revoke) plus integration accounts (Slack, Git) read from the integrations API `GET /v1/me/integration-accounts` (consumed, owned by 06 UI; section is omitted when 404) | revoke grant |
Empty/forbidden/offline: lists show skeleton on first load only; forbidden sections hidden (not disabled) except the 2FA-required tooltip; offline: read-only banner "Security settings need a connection", mutations disabled.
Responsive: single column below 768 px, tables become cards; touch targets >= 44 px.

### 9.6 Admin Auth realms page (`src/features/admin-access/realms/`, `ui/admin-access.md` sections 1 and 6)
| Component | Behaviour |
|---|---|
| `RealmsPage` | tabs by member type (Staff, Customers, Guests); list: name, provider icon, default star, status toggle, member count, last test result; empty state explains realms with a "Add realm" CTA; entitlement-locked providers show lock + plan name |
| `RealmDrawer` | wizard per provider: Firebase (project id, tenant, sign-in methods), OIDC (issuer -> "Fetch discovery", client id/secret, scopes, claim map, groups claim, bearer toggle), SAML (`SamlForm`: upload/paste IdP metadata or URL, entity id, SSO URL/binding, certificates table with rotate buttons, SP metadata download + copyable ACS/Entity ID, attribute map editor, group-role map editor, JIT toggle + default role, force authn, signed requests, encryption, SLO), Local (password length, allow TOTP), Magic link (TTL, allow signup); common: name, allowed email domains chips, require verified email, default for type |
| `RealmTestPanel` | runs `POST .../test`, renders checks list, "Open test login" in a popup showing mapped claims |
| `SecurityPolicyPanel` (reused link to `ui/admin-workspace.md` 6; the form is that page's, this feature supplies `usePolicyDryRun` returning impact counts displayed in a confirm dialog "12 members without 2FA will be asked to enroll") |
| `CertificateExpiryBanner` | warns at 60/30/7 days from `auth_realm.certificate_expiring` data |
Edit uses `expected_version`; 409 -> reload diff dialog. Step-up prompt (`StepUpDialog`) wraps any 401 `reauth_required` and retries. Last-realm/lockout 422 shows `lockout_guard` explanation. Instance admins have an equivalent page in the instance console reusing the components (`/v1/instance/auth-realms`).

### 9.7 i18n keys (all under `auth.` / `security.` / `realms.`)
`auth.login.title|email_label|continue|choose_realm|no_realms|sso_required_hint`, `auth.password.label|forgot|reset.title|reset.done|weak|show|hide`, `auth.mfa.title|totp_label|recovery_label|email_label|invalid|expired`, `auth.magic.request_title|sent|resend|redeem_title|continue|invalid`, `auth.claim.notice`, `auth.invite.landing.*`, `auth.reason.<every code in 7.2>.title|body|action`, `auth.consent.title|allow|deny|actor_user|actor_app|blocked.*|scope.read|scope.write|scope.admin|scope.app_actor`, `security.account.title`, `security.password.*`, `security.2fa.card|setup.title|setup.scan|setup.manual|setup.confirm|recovery.title|recovery.saved|disable.blocked_by_policy`, `security.apikeys.title|create|name|scopes|teams|expiry|never|secret_once|copy|rotate|revoke|empty|expires_soon|last_used|policy_limit`, `security.sessions.title|current|signout|signout_all|device|location`, `security.connected.title|revoke|empty`, `realms.title|add|test|default|enabled|provider.<p>|field.<f>|cert.rotate|cert.expiring|lockout_guard|impact.*`, `auth.email.magic_link.*|email_otp.*|password_reset.*|link_identity.*|new_device.*`.

### 9.8 Smoothness, a11y, Shadow DOM
- Login bundle is its own chunk (`auth.js`, target <= 40 KB gzip, no Firebase SDK); the embedded component loads none of it (`AuthGate` screens only, tiny). zxcvbn and QR generator are dynamic imports.
- Forms: native `<form>`, `autocomplete="username|current-password|new-password|one-time-code"`, `inputmode="numeric"` for codes, visible labels, errors tied with `aria-describedby`, focus moves to first error/heading on step change, `role="alert"` for failures, no timing-based auto-advance that traps keyboard users, 6-digit input is a single `<input>` visually segmented (screen reader reads one field).
- Contrast and focus rings from design tokens; reduced motion respected on step transitions; password managers: login views render in a light DOM `<draqen-login>` host when standalone (Shadow DOM breaks some managers); inside embedded mode there is no credential form, so no issue.
- Shadow DOM: `draqen:auth-error` uses `composed: true`; OAuth consent and SAML/OIDC redirects occur only in standalone (full page), never inside a host page.
- Budgets (ADR-012): login pages interactive < 1 s on mid-range mobile; no layout shift between steps; password submit shows pending state within 100 ms; errors never clear typed email.

---

## 10. Work units

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| F01-U01 | Contract + generated route table | docs/api | `draqen-api/contract/auth.yaml`, `internal/auth/http/routes_gen.go` (generated) | none | spectral lint passes; every op has permission/step-up/api-scope extension; codegen compiles | S | all |
| F01-U02 | Principal, context, reasons, problem rendering | api | `internal/auth/{principal,context,result,reasons,problem}.go` | U01 | table-driven test maps each reason to status/code/WWW-Authenticate; `FromContext` roundtrip | S | U03, U04 |
| F01-U03 | JWKS cache + SSRF-guarded fetcher | api | `internal/auth/verify/{jwks,ssrf,alg}.go` | U02 | RULE-2: kid-miss refetch limited to 1/60 s under 1000 concurrent bad tokens; stale-if-error; private IP blocked | M | U04, U05 |
| F01-U04 | Firebase + OIDC verification | api | `internal/auth/verify/{firebase,oidc}.go`, `testdata/jwks/*` | U03 | RULE-1, RULE-4, RULE-5 vectors incl. wrong iss/aud/alg none/HS256 confusion/expired/oversized | M | U05 |
| F01-U05 | Signing keys + Draqen tokens | api | `internal/auth/keys/*.go`, `verify/draqen.go`, `GET /auth/jwks` handler | U02, Q4 | RULE-6; rotation overlap test; `typ` confusion rejected | M | U03 |
| F01-U06 | Authenticator pipeline + cache + middleware | api | `internal/auth/{authenticator,cache,middleware,stage_*}.go` | U02, U04, U05 | 8.2 stages; positive 10 s / negative 5 s cache; singleflight; no DB write on cache hit | L | U07 |
| F01-U07 | Authorizer Lambda + CDK wiring | infra/api | `cmd/authorizer/main.go`, `infra/cdk/auth_authorizer.ts` | U06 | annotate-only semantics; identity sources incl. sourceIp; 401 problem+json rendered by `api`; cold start < 150 ms measured in Floci | M | U08 |
| F01-U08 | Provisioning (link, join paths, seats, claim, groups) | api | `internal/auth/provision/*.go` | U04, 01 migrations | RULE-9..16, RULE-34; parallel first-request test creates exactly one member; seat race test with advisory lock | L | U09 |
| F01-U09 | Policy enforcement | api | `internal/auth/policy/*.go` | U06 | RULE-17..21, 24, 26; table tests per member type; IP CIDR v4/v6; max age; step-up | M | U08, U10 |
| F01-U10 | Sessions, refresh, revocation, jobs | api | `internal/auth/session/*.go`, `jobs/{gc,revoke_for_member}.go`, handlers `me/sessions` | U05, Q3, Q6 | RULE-20, 32, 37; reuse detection test; session list/revoke endpoints | M | U09 |
| F01-U11 | Local password + TOTP + recovery + lockout | api | `internal/auth/local/*.go`, handlers password login, mfa verify, /me/password, /me/2fa/* | U10, Q1, Q2 | RULE-3, 27, 28, 36; argon2 params; timing parity unknown vs known email within noise; TOTP replay rejected | L | U12, U13 |
| F01-U12 | Magic link + invitation redeem + password reset | api | `internal/auth/magiclink/*.go`, handlers | U10, U08 | RULE-29; POST-only redeem; scanner GET does not consume; stub claim | M | U11 |
| F01-U13 | OIDC browser flow | api | `internal/auth/oidcflow/*.go`, handlers start/callback, exchange | U04, U10, Q2 | RULE-31; state/nonce single use; fragment exchange; open-redirect tests | M | U11, U14 |
| F01-U14 | Native SAML SP | api | `internal/auth/saml/*.go`, handlers metadata/login/acs/slo, `jobs/saml_cert.go` | U10, Q2, 01 3.5.2 | RULE-30; passes XSW/comment-injection/replay/wrong audience/expired/unsigned corpus; cert rotation state machine | L | U13 |
| F01-U15 | API keys | api | `internal/auth/apikey/*.go`, handlers CRUD/rotate | U06, U09 | RULE-7, 23, 25; secret once; scope intersection; expiry job; key cannot create keys | M | U16 |
| F01-U16 | Applications, grants, tokens, app users | api | `internal/auth/oauth/*.go`, `appuser/*.go`, handlers | U06, U15 | RULE-22; PKCE; reuse detection; actor=app acts as app user; consent preview | L | U15 |
| F01-U17 | Realm admin service + test + guards + security policy API | api | `internal/auth/realm/*.go`, `policy/{validate,lockout_guard}.go`, `schemas/security_policy.v1.json`, handlers | U09, U14 | RULE-26; entitlement matrix; secrets never returned; dry-run impact; events | L | U18 |
| F01-U18 | Instance realm, instance login, bootstrap, break-glass | api | `internal/auth/instance/*.go`, handlers, `cmd/server` bootstrap hook, CLI cmd | U05, U13, U14 | RULE-33; tenant token rejected at /instance and vice versa; MFA claim mandatory; break-glass audit | M | U17 |
| F01-U19 | Rate limiting integration | api | `internal/auth/ratelimit.go` (+ Q8 usage) | U06 | RULE-36; per-IP/identifier/MFA token limits; 429 headers | S | U11 |
| F01-U20 | UI token provider + embedded AuthGate screens | ui | `src/core/auth/token-provider.ts`, `src/features/auth/gate/*`, `src/core/auth/iframe-bridge.ts` | U01 | 9.2 behaviours: coalesced single retry, `draqen:auth-error` detail, no storage, iframe postMessage w/ origin check | M | U21 |
| F01-U21 | Standalone login views + AuthClient | ui | `src/features/auth/{LoginPage,RealmPicker,PasswordForm,MfaForm,MagicLink*,AuthComplete,Forgot*,InviteLanding,AuthClient}.tsx` | U01 | all flows against mock API; cross-tab logout; a11y checks | L | U20, U22 |
| F01-U22 | Personal security page | ui | `src/features/preferences/security/*` | U01 | 9.5 cards, secret-once dialog, rollback on failed revoke | M | U21 |
| F01-U23 | OAuth consent UI | ui | `src/features/auth/OAuthConsent.tsx` | U01 | blocked reasons, actor selection | S | U22 |
| F01-U24 | Admin realms page + SAML form + step-up dialog | ui | `src/features/admin-access/realms/*`, `src/core/auth/StepUpDialog.tsx` | U01 | wizard per provider; test panel; certificate table; lockout guard messages | L | U21 |
| F01-U25 | Instance login UI | ui | `src/features/instance-login/*` | U01 | `/instance/login` lists instance realms; no tenant chrome | S | U24 |
| F01-U26 | Fixtures, mocks, seed | api/ui | `testdata/auth/*.json`, `internal/auth/testkit/{fakeidp,fakesaml,fakefirebase}.go`, `src/mocks/auth/*` | U01 | fake IdPs (OIDC, SAML, Firebase JWKS) usable by integration tests and UI mocks; seed creates realms per member type | M | all |
| F01-U27 | Contract tests | api | `internal/auth/http/contract_test.go` | U01, handlers | OpenAPI conformance for every operation (schema + status + problem codes) | M | after handlers |
| F01-U28 | Security test suite | api | `internal/auth/security_test/*.go` | U08-U18 | section 11.4 scenarios all green | M | U29 |
| F01-U29 | E2E (Playwright, Floci) | api/ui | `e2e/auth/*.spec.ts` | U07, U21-U24 | scenarios in 11.5 | M | U28 |
| F01-U30 | Docs + runbooks | docs | `docs/runbooks/auth-*.md` (IdP setup, SAML, break-glass, key rotation), embedding guide section | all | reviewed by owner | S | |
| F01-U31 | Deploy-time superadmin bootstrap, forced rotation, MFA | api/infra | `internal/auth/superadmin/bootstrap/{create,secret,rotate,mfa_gate}.go`, `infra/cdk/superadmin_secret.ts` | U18, U11 | missing secret param aborts deploy; password never logged (grep test); first login issues no instance token until rotation + TOTP done; idempotent on redeploy (no overwrite) | M | U32, U35 |
| F01-U32 | Break-glass recovery link (CLI) | api | `internal/auth/superadmin/breakglass/{issue,redeem,audit}.go`, `cmd/draqen/auth_breakglass.go` | U31 | disabled unless `auth.break_glass_enabled`; link single use, 15 min, superadmin only; reuse and expired links rejected; audit + notification of other superadmins | S | U33 |
| F01-U33 | Ban enforcement in authorizer and authn | api/infra | `internal/auth/ban/{state,deny,cache}.go`, `cmd/authorizer/ban_check.go` | U06, U07, F25-U28 | banned scope: all data routes get 403 `account_banned` with the section 15 payload; allowed routes list tested; ban cache <= 5 s stale; read-only grant honoured | M | U34 |
| F01-U34 | Automation detection signals, blocking, logging | api/ui | `internal/auth/botdetect/{signals,score,block,log}.go`, `src/core/auth/botsignals.ts` | U33 | signals: webdriver, headless UA, CDP indicators, interaction timing, non-browser on UI routes, scripted API patterns; each signal fixture raises score; blocked request logged server-side and forwarded to F25-U32; only active for banned scopes; test documents best-effort limits | M | U33 |
| F01-U35 | IP allow-list switch for tokens | api | `internal/auth/tokenpolicy/ip_tokens.go`, `schemas/security_policy_ip_tokens.v1.json` | U09, U15 | default true: key from outside CIDR gets 403; setting false lets key through while sessions are still checked; change audited with warning ack | S | U36 |
| F01-U36 | Auto-link trust rule and invite domain enforcement | api | `internal/auth/invitepolicy/{trusted_link,invite_domain,can_grant_admin}.go` | U08 | untrusted issuer -> confirm step; customer admin cannot invite off-domain unless `customers.invite_any_domain` (instance superadmin only) ; `can_grant_admin` false by default | M | U35 |

---

## 11. Test plan

### 11.1 Unit
Token vectors (RULE-1..8) from `testdata/jwks`: valid, wrong `iss`, wrong `aud`, expired, `iat` future, `exp-iat>1h`, alg `none`, HS256 signed with the RSA public key (alg-confusion), `kid` unknown, oversized (9 KiB), duplicate `kid`, JWKS rotation mid-flight. Argon2 params + rehash upgrade. TOTP window and replay (`totp_last_step`). Recovery code single use. Lockout schedule 5->6->7 failures. Key regex and hashing. CIDR matching (IPv4, IPv6, `::ffff:` mapped). Step-up arithmetic. Scope-level mapping table. Reason->HTTP mapping.

### 11.2 Contract
Every operation in `contract/auth.yaml` exercised against a running server with the OpenAPI validator; error bodies validate against `Problem`; `x-draqen-permission` coverage test: each handler calls `authz.Can` with the declared atom (lint).

### 11.3 Integration (Floci/docker, real Postgres)
Authorizer through Floci API Gateway v2 (positive/negative cache, sourceIp keyed cache, annotate-only 401 body); fake Firebase JWKS server; fake OIDC IdP (code flow + PKCE); SAML IdP simulator (signed/encrypted); email via SES mock capturing magic links; RLS: authenticated path sets `app.workspace_id`; migration tests for Q1-Q6 (expand/contract, rollback on empty DB and on a seeded one).

### 11.4 Security
- Tenant isolation: token for workspace A with `X-Draqen-Workspace: B` -> 400/403; API key of A on B resource id -> 404; realm resolution with colliding `(iss,aud)` in two workspaces.
- IDOR: `GET/DELETE /me/sessions/{id}` with another user's session id -> 404; `DELETE /api-keys/{id}` of another user without `apikey.revoke.any` -> 404; `GET /oauth-grants/{id}` cross workspace -> 404.
- Account capture (RULE-9): rogue-realm OIDC token claiming victim email without verified domain -> `identity_link_confirmation_required`, no identity row, no membership.
- SAML corpus: XSW 1-8, comment injection in NameID, unsigned assertion, signature over wrong element, replay, wrong audience/destination/recipient, expired/NotBefore, external entity/DTD, huge response, multiple assertions, encrypted assertion with wrong key, stale IdP cert after rotation.
- JWT: alg confusion, `kid` injection with path chars, `jku/x5u` headers ignored, token reuse after revoke (<= 30 s, uncached for step-up ops), refresh reuse detection incl. 10 s grace boundary.
- Enumeration: response bodies and timing (p50 within noise, 1000 samples) identical for known/unknown emails on login, forgot, magic request, discover.
- Open redirect / `return_to`, `redirect_uri` exact match and `localhost` rule, PKCE downgrade (missing/`plain`), auth code replay, code interception with wrong verifier.
- Injection: SQL via email/workspace slug/realm id; header injection in `X-Draqen-Workspace`; log-injection newlines in UA.
- Rate limiting: brute force from many IPs against one identifier hits the identifier bucket; distributed attempt on MFA token dies after 5.
- Privilege: API key creating key -> 403 `session_required`; key with `read` calling POST -> 403; key beyond owner's permissions fails; customer realm cannot mint internal membership; instance token at tenant route and reverse.
- Secrets: grep tests ensure no token/secret in logs or `audit_log` (before/after redaction).

### 11.5 E2E scenarios (Playwright + Floci)
1. Embedded: host with Firebase emulator signs in, `<draqen-app>` first load with 12 parallel requests -> one member, one `member.joined`; kill token -> 401 -> single retry succeeds; revoke session in another tab -> within 30 s `draqen:auth-error`/push drops to login.
2. Standalone local: password + TOTP enrol forced by policy; recovery code login; sign out everywhere.
3. Magic link customer login with stub claim; scanner prefetch GET leaves link valid.
4. SAML staff login with JIT + group role map; IdP certificate rotation; SLO from IdP kills session.
5. OIDC customer realm with domain `approval` rule -> pending screen -> admin approves -> login works.
6. Policy: enable `require_2fa[internal]` dry-run impact, then enforce; IP allow-list blocks then allows; max-age expiry forces re-login.
7. API key lifecycle with policy `require_expiry`; rotation grace; OAuth authorization (user and app actor), refresh reuse revokes grant.
8. Instance login: seeded admin through SAML realm; tenant token refused; break-glass CLI on on-prem profile.

### 11.6 Performance
Authorizer: warm p95 < 15 ms (cache hit < 3 ms), miss p95 < 40 ms with warm JWKS and DB in same region; `api` middleware overhead on cached context < 1 ms; password login p95 < 400 ms (argon2 dominated) at 20 req/s; SAML ACS p95 < 250 ms; 1,000 concurrent first-time embedded sessions provision without deadlocks; seat check under 200 parallel joins never exceeds the limit. All budgets from `15-performance-budget.md` (API p95 < 150 ms for non-auth reads unaffected).

### 11.7 Accessibility, i18n, migration
axe-core on every login view and the realms page (no violations, keyboard-only completion of each flow, screen-reader labels for code inputs); pseudo-locale run (`xx-XA`) for all `auth.*` keys, expansion 40% without clipping; RTL snapshot for login and consent; Q1-Q6 migration tests (up/down, existing sessions survive).

---

## 12. Observability

- Structured log fields on every auth decision: `request_id, workspace_id, user_id, actor_type, realm_id, provider, auth_status, reason, session_id, key_prefix, cache (hit|miss|negative), ip_hash, ua_hash, latency_ms`; never tokens/codes (RULE-38).
- Metrics (per instance, 1-min resolution): `auth.authenticate.count{status,reason,provider}`, `auth.cache.hit_ratio`, `auth.jwks.refetch.count{uri_hash,result}`, `auth.jwks.age_seconds`, `auth.login.count{method,result}`, `auth.login.latency_ms{method}`, `auth.argon2.queue_depth`, `auth.lockouts.count`, `auth.ratelimited.count{endpoint}`, `auth.provision.count{path}`, `auth.seat_limit_denied.count`, `auth.saml.cert_days_left{realm}`, `auth.refresh.reuse.count`, `auth.apikey.use.count{kind}`, `auth.oauth.token.count{grant_type,result}`.
- Traces: span `auth.authenticate` with child spans `jwks`, `resolve_realm`, `provision`, `policy`, `session_touch` (OTel only when `observability.level` >= traces).
- Alarms: `auth_5xx_rate > 1%` 5 min; `jwks_fetch_failure > 3` consecutive; `refresh_reuse > 5/10 min` per workspace (possible token theft); `sign_in_failed` spike > 10x baseline per workspace; `saml_cert_days_left < 14`; `authorizer_error_rate > 0.5%`; `authorizer_p95 > 100 ms`; `seat_limit_denied` > 20/h (billing misconfig); instance login from new IP (always notify instance admins).
- Dashboards: "Auth health" (success/failure by provider and reason, cache hit ratio, latency, JWKS freshness), "Security health" (lockouts, IP blocks, reuse detections, new-device mails, key/OAuth usage), per-workspace realm health (last test result, certificate expiry).

---

## 13. Rollout

- Entitlements: `auth_realms` (Plus OIDC; Enterprise SAML and customer realms), `api` (API keys), `oauth_apps` (Pro). Flags: `auth.oauth_apps` (default off until phase 2), `auth.local_realm` (on only in on-prem profile by default; cloud allows per workspace once enabled), `auth.saml` (Enterprise gate also enforced by entitlement), `auth.step_up` (kill switch for RULE-24, default on), `auth.authorizer_lambda` (CDK flag `authorizer: lambda|inline`).
- Kill switches (instance config, no deploy): `auth.disable_magic_links`, `auth.disable_password_login`, `auth.maintenance_read_only` (denies non-GET with 503 except auth endpoints).
- Migrations: 01 base -> Q1-Q6 migration -> `auth_signing_keys` first key generated by boot hook -> seed default realms (workspace bootstrap hook runs in the workspace-create transaction: staff realm by instance config; bootstrap owner invitation uses it) -> backfill `user_sessions.amr='{}'`. No data backfill for existing Firebase sessions (rows appear on first request).
- Registry contributions (R18): entitlement keys none new; job kinds `auth.gc_sessions`, `auth.revoke_sessions_for_member`, `auth.rotate_signing_keys`, `auth.purge_tokens` (+ 01's names); retention keys: refresh tokens 30 d after expiry, `auth_challenges` 1 d after expiry, sessions 90 d; settings: none (policy lives in `workspaces.security_policy`); instance config keys of Q9 plus `auth.default_firebase_project`, `auth.instance_allowlist` (cidr[]), `auth.session_cookie_domain` none (bearer only); notification types: `system_notice` only.
- User reference columns (R21): `auth_identities.user_id`, `local_credentials.user_id`, `user_sessions.user_id`, `session_refresh_tokens` via session, `api_keys.owner_user_id|created_by_id|revoked_by_id`, `oauth_grants.grantor_user_id|acting_user_id`, `oauth_apps.created_by_id|approved_by_id`, `app_users.user_id|created_by_id`, `instance_sessions.user_id`, `auth_challenges.user_id`.
- Docs to update: ADR-006 (annotate-only authorizer, Draqen-signed tokens, `reauth_required`), `ui/admin-access.md` section 6 (realm wizard), `ui/preferences.md` (sessions/2FA now managed in Draqen for local realms), embedding guide (`getToken(forceRefresh)`, `retryAuth`, iframe bridge), `catalogs/addenda/F01-events.md`.
- Rollback: feature is additive; disabling `auth.local_realm`/`auth.saml` flags hides realms but keeps data; signing keys never deleted.

---

## 14. DECISIONS-NEEDED
| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F01-1 | Authorizer as separate Lambda or inline middleware | (a) Lambda authorizer (ADR-011) annotate-only; (b) inline only | (a) with CDK switch to (b) | (a) adds one invocation per cache miss; switching later is config only |
| D-F01-2 | Draqen-signed tokens for local/magic/SAML/OIDC browser sessions: JWT access + opaque refresh vs opaque both | JWT EdDSA 15 min + rotating refresh / opaque with DB lookup each request | JWT + refresh | opaque makes revocation instant but costs a DB hit per request |
| D-F01-3 | Standalone refresh token storage | IndexedDB / memory only (re-login on reload) / HttpOnly cookie (needs cookie API, breaks bearer-only rule) | IndexedDB with rotation + reuse detection | memory-only is safer but PWA users re-login constantly; XSS could steal the refresh token |
| D-F01-4 | Instance break-glass login (**ANSWERED Nov 17**: superadmin one-time recovery link from CLI, off by default, tied to the deploy-time superadmin) | none / CLI one-time link / local realm | CLI one-time link, only when `auth.break_glass_enabled` (default false) | none makes on-prem unrecoverable if the IdP dies; local realm contradicts 01 3.28 |
| D-F01-5 | (**ANSWERED Nov 17**, default kept) Identity auto-link by email policy (RULE-9) | always link on verified email / trusted-issuer or domain-verified only / always confirm | trusted-issuer or domain-verified, else confirm | "always link" lets a rogue realm capture accounts; "always confirm" annoys SSO users |
| D-F01-6 | SAML library | `russellhaering/gosaml2`+`goxmldsig` / `crewjam/saml` / own | gosaml2 + goxmldsig with our validation layer and the corpus test | wrong choice costs a rewrite of `internal/auth/saml/` only |
| D-F01-7 | API key `admin` scope semantics | admin implies write+read / independent | admin implies write and read (hierarchical) | independent scopes surprise integrators; hierarchical is Linear's behaviour |
| D-F01-8 | (**ANSWERED Nov 17**: yes by default; admin switch `security.ip_allowlist_applies_to_tokens`) IP allow-list applies to API keys and OAuth tokens | yes / no | yes (same member type list) | "no" leaves a bypass for keys; "yes" can break CI runners on allow-listed workspaces (they add runner CIDRs) |
| D-F01-9 | Passkeys/WebAuthn for local realm | at launch / later | later (TOTP + recovery now; Firebase/IdP provide WebAuthn) | late add is additive (new `auth_factors` table) |
| D-F01-10 | Revoking a Firebase session also revokes it at Firebase (Admin SDK `revokeRefreshTokens`) | yes / no | no (Draqen denies by `session_key`; host sign-out remains the host's job) | with "no", the user stays signed in to the host app elsewhere; needs a service account per realm if "yes" |
| D-F01-11 | Where integration "connected accounts" (Slack, Git) list comes from | 06 endpoint `GET /v1/me/integration-accounts` consumed / duplicate in F01 | consumed from 06 UI/API, section hidden if absent | UI gap if 06 does not ship it; one-line fix |

---

## 15. Definition of done

- [ ] `contract/auth.yaml` merged, lint clean, generated routes in use; every operation conformance-tested.
- [ ] Authenticator passes RULE-1..39 tests; authorizer verified in Floci incl. cache keyed by IP and 401 problem+json rendering.
- [ ] Firebase, OIDC (bearer and browser flow), SAML (corpus green), local+TOTP, magic link, API keys, OAuth (flagged) work end to end with the fake IdPs.
- [ ] JIT provisioning is concurrency-safe and seat-limit-safe; identity-link confirmation (RULE-9) implemented.
- [ ] Workspace security enforced in the stated order; lockout guards and dry-run impact work; instance realm isolated (tenant/instance tokens mutually rejected).
- [ ] Sessions list/revoke/sign-out-everywhere; revocation effective <= 30 s; SSE push for current-session revocation.
- [ ] Rate limits, anti-enumeration and secret redaction verified by tests; no secret in logs/audit.
- [ ] UI: standalone login, MFA, magic link, consent, personal security page, admin realms page, instance login, embedded `AuthGate` and token provider; axe clean; pseudo-locale clean; first-load budgets met.
- [ ] Events listed in section 5 emitted with correct payloads; `catalogs/addenda/F01-events.md` present.
- [ ] Requests Q1-Q10 acknowledged by owners (01, 06) or answered in their resolved-requests sections.
- [ ] Observability alarms and dashboards deployed; runbooks written; flags and kill switches documented.


## Round 3 alignment (batch 20)

Applied from the round 3 data-model decisions (DEC-1, Q1; `data-model/01` 3.1.2, 4.5):
- The authorizer connects as the database role `draqen_authn` from migration 0006; there is no `draqen_app` fallback.
- **Linking rule (Q1):** an IdP identity from a tenant realm is never linked to an existing user by email unless the domain is verified or the issuer is in `auth.trusted_issuers`; `email_verified_at` is never set from a tenant realm. `auth_realms.verified_at` records the domain verification.
- `auth.redeem_refresh` is in the SQL function inventory (refresh-token redemption, rotation family check).
- The snapshot key of a session is `(workspaces.roles_epoch, workspace_members.authz_epoch)` returned by `app.set_context`; the single counter `authz_version` no longer exists.
