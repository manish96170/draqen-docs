# ADR-006: Authentication and routing inside the Shadow DOM component

Status: **Proposed**

**Stage 1 review note (Dec 4 2026):** the status word is unchanged. F01 (host token provider, line 55) and F26 (`el.tokenProvider`, sections 2 and 9) already specify the embedded token-provider model as the contract; no batch records an owner acceptance of this ADR (register: ADR-006, SUS-12).

## What the dashboard does today (read from `UI/dashboard/src/auth/index.js`)
- Firebase Auth (JS SDK v12) in a named app `admin`; persistence IndexedDB then localStorage.
- Sign-in methods: email/password, Google popup, custom token (used for SSO), password reset.
- Extra app logic around it: pre-login eligibility check, email OTP / 2FA, SSO-required users.
- API calls use `getIdToken(forceRefresh)` as the bearer token.

## Decision: Draqen never owns the login screen when embedded
1. **Embedded mode (default):** the host dashboard has already signed the user in with Firebase. It gives `<draqen-app>` a token provider:
   ```js
   el.getToken = () => getIdToken(false);   // host's existing function
   el.apiUrl = 'https://draqen.example.com/v1';
   ```
   Draqen calls `getToken()` before each request and on 401 retries once with `getToken(true)`. Draqen bundles no Firebase SDK in this mode (smaller bundle, no second auth instance).
2. **API side:** `auth` module verifies the Firebase ID token locally in Go: fetch Google's public keys (JWKS for `securetoken@system.gserviceaccount.com`), cache them, check `iss = https://securetoken.google.com/<project-id>`, `aud = <project-id>`, `exp`, signature. Custom claims (e.g. `draqen_roles`, `workspace_id`) are optional; the source of truth for roles is our DB.
3. **First login = JIT provisioning:** map `firebase uid + email` to `users` row, then to workspace membership (invite, email domain rule, or admin pre-provision). No membership = 403 with a clear "ask an admin" screen.
4. **Standalone / on-prem mode:** the same element can include an optional login view with a pluggable `AuthProvider` on the server:
   | Provider | Use |
   |---|---|
   | `firebase` | our cloud/dashboard (default) |
   | `oidc` | any OIDC IdP (Okta, Entra, Google Workspace, Keycloak): standard JWKS verification |
   | `local` | email + password with argon2id and TOTP, for fully offline on-prem |
   | `apikey` | machine access (J1), scoped, hashed at rest |
   `firebase` and `oidc` are the same code path (JWT + JWKS) with different config.
5. **Authorization is ours:** roles, teams and permissions come from Draqen tables (A3), not from Firebase.
6. **Dashboard feature flag:** menu entry and route are shown only if the host's user object has the Draqen permission; the bundle is `import()`ed only then.

## Routing
- Draqen has an **internal router** with its own route table (`/issues`, `/issues/:key`, `/projects`, `/cycles`, `/inbox`, `/settings/...`). It uses a memory router, not `window.location`, so it cannot fight the host.
- Host sync (two-way):
  - Host passes `base-path` (e.g. `/dashboard/draqen`) and `route` (current sub-path). When the host URL changes, it sets `el.route`.
  - Draqen emits `draqen:navigate` `{ path, replace }` when its internal route changes; the host calls its router (`history.push(basePath + path)`).
  - Deep links like `/dashboard/draqen/issues/DQ-123` work on refresh because the host forwards the sub-path.
- Route guards: a route needs (a) a valid token, (b) workspace membership, (c) a permission. On failure Draqen renders an error state and emits `draqen:auth-error` so the host can re-login.
- Lazy sub-routes: heavy screens (board, roadmap, admin, charts) are split chunks loaded on first visit.
- Standalone mode uses the browser history router with the same route table.

## Security notes
- Tokens are held only in the host's Firebase SDK; Draqen keeps nothing in storage.
- Shadow DOM does not protect the token from host JS; trust boundary is the host page (same as today). For untrusted hosts use iframe mode (ADR-003) with `postMessage` token passing and origin allow-list.
- CORS: API allows the dashboard origins per workspace config.
- Rate limits per user and per workspace; audit login-related failures (A6).

## Decisions (Nov 13)
- 2FA / SSO-required / allowed providers are enforced by the Draqen API per workspace (`workspaces.security_policy`), using token claims such as `firebase.sign_in_provider`, `auth_time` and a 2FA claim or lookup.
- External people (customers, guests) can be invited with scoped permissions (ADR-008).
- **Customer login is configurable per workspace** via `auth_realms` (`11-data-model.md` 3.18): same Firebase project as staff (default, `member_type` set at invite), separate Firebase project/tenant, customer's own OIDC/SAML IdP, magic link, or local password. Token verification resolves the realm from `iss`/`aud`.
- Caveat to verify: Firebase multi-tenancy needs Google Identity Platform (paid beyond free tier).

## Amendment Nov 17: SAML and instance admins
- Providers per realm: `firebase`, `oidc`, `saml`, `local`, `magic_link`. **Native SAML SP** in the Go API (metadata, ACS, signed/encrypted assertions, certificate rotation, JIT provisioning, attribute mapping) for our own deployments; **OIDC broker** (any OIDC-speaking bridge in front of an enterprise IdP) is supported through the normal `oidc` realm. Both are available per realm (decision: "native for us, OIDC broker for enterprise").
- **Instance super admins** (voucher/discount management, instance configuration) authenticate through a separate `instance_auth_realms` table (data-model 01) and never receive tenant data permissions.
- Seats count all active humans (see `16-editions-and-plans.md`); stubs/placeholders do not count until claimed.
