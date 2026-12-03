# Identity and access: table reference (45 tables)

Generated from `docs/data-model/` by `db/extract.py` + `db/generate_diagrams.py`; do not edit by hand. A `~` after a type means the type was inferred from the column name; `?` after an FK target means the FK is inferred from the column name. See [EXTRACT-REPORT](../EXTRACT-REPORT.md) for parse limits.

## Contents

[`workspaces`](#workspaces), [`users`](#users), [`auth_identities`](#auth_identities), [`local_credentials`](#local_credentials), [`auth_realms`](#auth_realms), [`saml_realm_config`](#saml_realm_config), [`saml_certificates`](#saml_certificates), [`auth_challenges`](#auth_challenges), [`session_refresh_tokens`](#session_refresh_tokens), [`auth_signing_keys`](#auth_signing_keys), [`user_sessions`](#user_sessions), [`domain_join_rules`](#domain_join_rules), [`workspace_members`](#workspace_members), [`invitations`](#invitations), [`invitation_teams`](#invitation_teams), [`invitation_shares`](#invitation_shares), [`organizations`](#organizations), [`workspace_organizations`](#workspace_organizations), [`teams`](#teams), [`team_key_aliases`](#team_key_aliases), [`team_closure`](#team_closure), [`team_members`](#team_members), [`permission_atoms`](#permission_atoms), [`roles`](#roles), [`role_permissions`](#role_permissions), [`role_assignments`](#role_assignments), [`groups`](#groups), [`group_members`](#group_members), [`app_users`](#app_users), [`api_keys`](#api_keys), [`oauth_apps`](#oauth_apps), [`oauth_grants`](#oauth_grants), [`oauth_auth_codes`](#oauth_auth_codes), [`oauth_tokens`](#oauth_tokens), [`oauth_auth_requests`](#oauth_auth_requests), [`access_requests`](#access_requests), [`elevations`](#elevations), [`view_as_sessions`](#view_as_sessions), [`access_reviews`](#access_reviews), [`access_review_items`](#access_review_items), [`issue_shares`](#issue_shares), [`instance_admins`](#instance_admins), [`instance_auth_realms`](#instance_auth_realms), [`instance_sessions`](#instance_sessions), [`organization_grants`](#organization_grants)

### `workspaces`

domain `identity-access` · scope **tenant-root**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#31-workspaces-tenant-root) (line 182, section 3.1)

**Purpose.** one row per tenant.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `slug` | citext | no |  | UK | `^[a-z0-9][a-z0-9-]{1,38}$`, unique, reserved list enforced by service; used in `X-Draqen-Workspace` |
| `name` | text | no |  |  | 1..80 chars |
| `status` | text | no | 'active' |  | `active`, `suspended` (billing/instance admin; API 403 `workspace_suspended`), `pending_deletion`, `deleted` |
| `mode` | text | no | 'single_company' |  | `single_company`, `cross_company`; `cross_company` only allowed when instance setting `cross_company_workspaces` is true and plan entitlement `cross_company` (Enterprise) |
| `security_policy` | jsonb | no | seed (section 5.1) |  | Schema in 3.1.1; `security_policy_version` key `v` |
| `roles_epoch` | bigint | no | 1 |  | DEC-2: bumped on a change of roles, role permissions, groups and the workspace security policy (3.1.2); replaces the single workspace-wide `authz_version`. Other documents that say `authz_version` me… |
| `suspended_reason` | text | yes |  |  | set with `status='suspended'` by `identity.set_workspace_status`: `billing`, `abuse`, `admin`, `license`; surfaced in the 403 `workspace_suspended` problem (F25); `CHECK (status &lt;&gt; 'suspended' OR sus… |
| `suspended_at` | timestamptz | yes |  |  | set with the reason |
| `created_by_id` | uuid | yes |  | FK -&gt; `users`.id | FK `users.id`, null for system/instance bootstrap |
| `deleted_at` | timestamptz | yes |  |  | soft delete; purge by retention job after 30 days |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |

- **PK** (documented): `id`
- **Unique** (slug)
- **FK**: (created_by_id) -> `users`(id)
- **CHECK** `status IN (...)`
- **CHECK** `mode IN ('single_company','cross_company')`
- **CHECK** `jsonb_typeof(security_policy)='object'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | status | status &lt;&gt; 'active' |  | (admin console) |

- RLS: **none** - RLS: `USING (id = nullif(current_setting('app.workspace_id', true),'')::uuid OR EXISTS (SELECT 1 FROM workspace_members wm WHERE wm.workspace_id = workspaces.id AND wm.user_id = nullif(current_settin…
- Retention: soft-deleted 30 days then hard purge job cascades through all domains (purge order documented in `06`)
- soft-deleted 30 days then hard purge job cascades through all domains (purge order documented in `06`)
- Events: `workspace.created`, `workspace.updated`, `workspace.suspended`, `workspace.delete_requested`, `workspace.deleted`, `security_policy.updated`, `member.ownership_transferred`
- Permission atoms: `workspace.read`, `workspace.settings.edit`, `security_policy.read`, `security_policy.manage`, `workspace.owner.transfer`, `workspace.delete`
- JSONB columns: `security_policy`
- Referenced by (14): `access_reviews`, `auth_realms`, `branding`, `config_epochs`, `custom_domains`, `domain_join_rules`, `invitations`, `roles`, `teams`, `terminology`, `workflows`, `workspace_members`, `workspace_organizations`, `workspace_regional`
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `users`

domain `identity-access` · scope **global**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#32-users-global) (line 241, section 3.2)

**Purpose.** one row per natural person or app actor across the whole instance.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `kind` | text | no | 'human' |  | `human`, `app` (app users, 3.20) |
| `email` | citext | yes |  | UK | Lower-cased by citext. Null only when `kind='app'` or `status='placeholder'` without a source email |
| `email_verified_at` | timestamptz | yes |  |  | set from verified token claim / OTP |
| `name` | text | no |  |  | display name, 1..120 chars; placeholder: name from the import source |
| `avatar_url` | text | yes |  |  | https URL or `file:&lt;files.id&gt;` reference (files owned by `02`) |
| `claimed_at` | timestamptz | yes |  |  | null while `status` is `placeholder`, `stub` or `invited` (no authentication identity yet); set on first successful login/claim. App users: set at creation |
| `status` | text | no | 'active' |  | R9 values, see below |
| `is_instance_admin` | boolean | no | false |  | **Deprecated mirror** (kept read-only for v0.4 code): the source of truth is the instance-level table `instance_admins` (3.28), maintained by trigger; never settable via tenant API |
| `merged_into_user_id` | uuid | yes |  | FK -&gt; `users`.id | FK `users.id`; set when a placeholder or stub is merged into a real user (3.2.1) |
| `last_seen_at` | timestamptz | yes |  |  | throttled (at most once per 5 min per user) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (email) WHERE email IS NOT NULL
- **FK**: (merged_into_user_id) -> `users`(id)
- **CHECK** `kind IN ('human','app')`
- **CHECK** `status IN ('active','invited','suspended','deactivated','placeholder','stub')`
- **CHECK** `kind='app' OR status='placeholder' OR email IS NOT NULL`
- **CHECK** `kind='human' OR status IN ('active','deactivated')`
- **CHECK** `claimed_at IS NOT NULL OR status IN ('placeholder','stub','invited','deactivated')`
- **CHECK** `merged_into_user_id IS NULL OR merged_into_user_id &lt;&gt; id`

- RLS: **none** - RLS: global table, so policy is membership based: `USING (id = nullif(current_setting('app.user_id',true),'')::uuid OR EXISTS (SELECT 1 FROM workspace_members wm WHERE wm.user_id = users.id AND wm.wo…
- Retention: never hard-deleted by tenants (no erasure requirement, R9.2)
- Events: `member.profile_updated`, `member.placeholder_created`, `member.stub_created`, `member.placeholder_claimed`, `member.merged`, `user.disabled`, `user.created`, `user.updated`, `member.joined`
- Permission atoms: `me.profile.edit`, `member.update`, `member.merge`
- Referenced by (113): `access_requests`, `access_review_items`, `access_reviews`, `api_keys`, `app_users`, `archive_tombstones`, `audit_verifications`, `auth_challenges`, `auth_identities`, `ban_events`, `blueprint_versions`, `browser_store_keys`, `collab_connections`, `config_drafts`, `control.tenant_limits`, `control.tenant_moves`, `csat_responses`, `csat_surveys` ...
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `auth_identities`

domain `identity-access` · scope **global**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#33-auth_identities-global) (line 291, section 3.3)

**Purpose.** links a user to an identity at an identity provider.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | FK `users.id` ON DELETE CASCADE |
| `provider` | text | no |  |  | `firebase`, `oidc`, `saml`, `local`, `magic_link` |
| `issuer` | text | no |  |  | token `iss` (`https://securetoken.google.com/&lt;project&gt;`, OIDC issuer URL, `draqen` for local/magic_link) |
| `subject` | text | no |  |  | token `sub` (Firebase uid etc.; user id for local; lower-cased email for magic_link) |
| `email_at_provider` | citext | yes |  |  | last seen email claim |
| `claims` | jsonb | no | '{}' |  | Minimal snapshot: `{"v":1,"email_verified":bool,"sign_in_provider":"password |
| `last_login_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (provider, issuer, subject)
- **FK**: (user_id) -> `users`(id) ON DELETE CASCADE
- **CHECK** `provider IN ('firebase','oidc','saml','local','magic_link')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | user_id |  |  | (list identities in profile; FK index) |

- RLS: **none** - RLS: same membership-based policy as `users` (via `user_id`); all writes by `draqen_auth`
- Retention: deleted when unlinked or user purged
- Events: `auth_identity.linked`, `auth_identity.unlinked`
- Permission atoms: `me.profile.edit`, `member.update`
- JSONB columns: `claims`
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `local_credentials`

domain `identity-access` · scope **global**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#34-local_credentials-global) (line 315, section 3.4)

**Purpose.** password and TOTP for `local` provider (on-prem, offline).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `user_id` | uuid | no |  | PK, FK -&gt; `users`.id | PK, FK `users.id` ON DELETE CASCADE |
| `password_hash` | text | no |  |  | argon2id PHC string |
| `password_updated_at` | timestamptz | no | now() |  |  |
| `totp_secret_enc` | bytea | yes |  |  | KMS-encrypted |
| `totp_enabled_at` | timestamptz | yes |  |  |  |
| `recovery_codes_hash` | text[] | no | '{}' |  | argon2id hashes, consumed on use |
| `failed_attempts` | int | no | 0 |  | reset on success |
| `totp_last_step` | bigint | yes |  |  | last accepted TOTP time step (`floor(unix/30)`); a code whose step is &lt;= this value is rejected (replay protection, F01 Q1); updated in the same statement that verifies the code |
| `locked_until` | timestamptz | yes |  |  | exponential lock after 5 failures |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `user_id`
- **FK**: (user_id) -> `users`(id) ON DELETE CASCADE

- RLS: **none** - RLS: no tenant policy; table is readable only by role `draqen_auth` (REVOKE ALL from tenant role)
- Events: `auth.password_changed`, `auth.two_factor_changed`, `auth.sign_in_failed`
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `auth_realms`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#35-auth_realms) (line 335, section 3.5)

**Purpose.** how people of a given member type sign in to a workspace (ADR-006).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `name` | text | no |  |  | unique per workspace, e.g. "Staff (Google Workspace)" |
| `member_type` | text | no |  |  | the member type that signs in through this realm |
| `provider` | text | no |  |  | `firebase`, `oidc`, `saml`, `local`, `magic_link` (`saml`: native SP in the Go API, 3.5.2; an `oidc` realm doubles as the enterprise "broker": the customer's broker or IdP (Keycloak, Okta, Entra) spe… |
| `issuer` | text | yes |  |  | verification key: firebase `https://securetoken.google.com/&lt;project&gt;`, oidc issuer, saml IdP entity id; null for `local`/`magic_link` (Draqen-signed, `iss='draqen'`) |
| `audience` | text | yes |  |  | firebase project id / oidc client id / saml SP entity id (3.5.2); for Draqen-signed tokens the realm id |
| `config` | jsonb | no | '{}' |  | Schema 3.5.1, key `v` |
| `secret_enc` | bytea | yes |  |  | KMS-encrypted OIDC client secret; never returned by the API; **column grant: no `SELECT` for `draqen_app`**, read only by the key-wrap service through a definer function |
| `verified_at` | timestamptz | yes |  |  | DEC-1 (Q1): set when the realm's issuer was verified by the instance (`auth.trusted_issuers`) or a domain proof; a tenant realm never sets `users.email_verified_at` |
| `allowed_email_domains` | text[] | no | '{}' |  | empty = any domain; compared lower-case |
| `require_email_verified` | boolean | no | true |  | token must carry `email_verified=true` |
| `is_default` | boolean | no | false |  | default realm for the member type (login page, invite links) |
| `is_enabled` | boolean | no | true |  |  |
| `last_tested_at` | timestamptz | yes |  |  | admin "test login" |
| `last_test_ok` | boolean | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, lower(name))
- **Unique** (workspace_id, provider, issuer, audience) WHERE provider IN
- **Unique** (workspace_id, member_type) WHERE is_default AND is_enabled
- **CHECK** `member_type IN (...)`
- **CHECK** `provider IN ('firebase','oidc','saml','local','magic_link')`
- **CHECK** `provider NOT IN ('firebase','oidc','saml') OR (issuer IS NOT NULL AND audience IS NOT NULL)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | issuer, audience | provider IN ('firebase','oidc','saml') |  | global lookup inside `auth.resolve_realm` (not tenant-scoped; many workspaces may share the host's Firebase p… |
|  | workspace_id, member_type | is_enabled |  | login page / `GET /v1/auth/realms?workspace=` (public endpoint returns only name, provider, public config) |

- RLS: **tenant** - RLS: tenant policy plus `auth.resolve_realm` SECURITY DEFINER. Retention: hard delete allowed only if no `workspace_members` currently rely on it (service check); otherwise `is_enabled=false`
- Retention: hard delete allowed only if no `workspace_members` currently rely on it (service check); otherwise `is_enabled=false`
- Events: `auth_realm.created`, `auth_realm.updated`, `auth_realm.deleted`, `auth_realm.tested`
- Permission atoms: `realm.read`, `realm.manage`, `realm.test`
- JSONB columns: `config`
- Referenced by (5): `auth_challenges`, `invitations`, `saml_certificates`, `saml_realm_config`, `user_sessions`
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `saml_realm_config`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#352-saml_realm_config-and-saml_certificates-native-saml-20-sp-d-identity-5) (line 387, section 3.5.2)

**Purpose.** Constraints: `CHECK (idp_sso_binding IN ('redirect','post'))`; `CHECK (name_id_format IN ('emailAddress','persistent','unspecified'))`; unique(sp_entity_id); https checked by service.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `realm_id` | uuid | no |  | PK, FK -&gt; `auth_realms`.id | PK; composite FK `(workspace_id, realm_id) -&gt; auth_realms(workspace_id, id)` ON DELETE CASCADE |
| `workspace_id` | uuid | no |  |  |  |
| `idp_entity_id` | text | no |  |  | IdP issuer; mirrored to `auth_realms.issuer` |
| `idp_sso_url` | text | no |  |  | SSO endpoint of the IdP (https) |
| `idp_sso_binding` | text | no | 'redirect' |  | `redirect`, `post` |
| `idp_slo_url` | text | yes |  |  | optional single logout endpoint of the IdP |
| `idp_metadata_url` | text | yes |  |  | metadata source for auto refresh (job `identity.saml_metadata_refresh`, daily) |
| `idp_metadata_xml` | text | yes |  |  | last imported metadata (upload or fetched); parsed values are copied to the columns above and to `idp` certificates |
| `sp_entity_id` | text | no |  | UK | default `https://&lt;host&gt;/saml/&lt;realm_id&gt;/metadata`; mirrored to `auth_realms.audience`; unique per instance |
| `acs_url` | text | no |  |  | generated `https://&lt;host&gt;/v1/auth/saml/&lt;realm_id&gt;/acs` (HTTP-POST binding); read only |
| `slo_url` | text | yes |  |  | generated `.../slo` when `slo_enabled` |
| `name_id_format` | text | no | 'emailAddress' |  | `emailAddress`, `persistent`, `unspecified` |
| `sign_authn_requests` | boolean | no | true |  | SP signs AuthnRequests with the active `sp_signing` certificate |
| `want_assertions_signed` | boolean | no | true |  | response or assertion must be signed by an `idp` certificate; unsigned is always rejected (column kept for forward compatibility, `CHECK (want_assertions_signed)`) |
| `want_assertions_encrypted` | boolean | no | false |  | when true the SP publishes the active `sp_encryption` certificate and decrypts |
| `force_authn` | boolean | no | false |  | **forced reauth**: AuthnRequest `ForceAuthn="true"`; the same flag is used per request for sensitive-action step-up |
| `max_auth_age_s` | integer | yes |  |  | rejects assertions whose `AuthnInstant` is older (complements `security_policy.session_max_age_s`) |
| `clock_skew_s` | integer | no | 120 |  | `CHECK (clock_skew_s BETWEEN 0 AND 300)` |
| `jit_provisioning` | boolean | no | true |  | create the membership at the first successful SAML login (3.5.3) |
| `jit_default_role_id` | uuid | yes |  |  | composite FK `(workspace_id, jit_default_role_id, member_type)` to `roles`; null = default role of the realm member type |
| `attribute_map` | jsonb | no | seed |  | schema below (key `v`) |
| `group_role_map` | jsonb | no | '[]' |  | `[{"group":"eng-leads","group_id":"&lt;uuid&gt; |
| `slo_enabled` | boolean | no | false |  | optional single logout (SP- and IdP-initiated) revokes the subject's `user_sessions` |
| `metadata_refreshed_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |

- **PK** (documented): `realm_id`
- **Unique** (sp_entity_id)
- **tenant composite FK**: (workspace_id, realm_id) -> `auth_realms`(workspace_id, id) ON DELETE CASCADE
- **CHECK** `idp_sso_binding IN ('redirect','post')`
- **CHECK** `name_id_format IN ('emailAddress','persistent','unspecified')`

- RLS: **tenant** - RLS tenant
- Events: `auth_realm.created`, `auth_realm.updated`, `auth_realm.tested`, `auth_realm.certificate_rotated`, `auth_realm.certificate_expiring`, `auth.sign_in_succeeded`, `auth.failed`, `auth_identity.linked`
- Permission atoms: `realm.read`, `realm.manage`, `realm.test`
- JSONB columns: `attribute_map`, `group_role_map`
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `saml_certificates`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#352-saml_realm_config-and-saml_certificates-native-saml-20-sp-d-identity-5) (line 420, section 3.5.2)

**Purpose.** Indexes: `(realm_id, use, status)` (login path); `(not_after) WHERE status IN ('active','pending','retiring')` (expiry job).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `realm_id` | uuid | no |  | FK -&gt; `auth_realms`.id | composite FK to `auth_realms` |
| `use` | text | no |  |  | `idp` (verifies IdP signatures), `sp_signing`, `sp_encryption` |
| `status` | text | no | 'active' |  | `pending` (published in SP metadata, not yet used), `active`, `retiring` (still accepted and published, no longer used to sign), `retired` |
| `cert_pem` | text | no |  |  | public X.509 |
| `fingerprint_sha256` | text | no |  |  |  |
| `not_before` | timestamptz | no |  |  | from the certificate; expiry warnings at 60/30/7 days |
| `not_after` | timestamptz | no |  |  | from the certificate; expiry warnings at 60/30/7 days |
| `private_key_enc` | bytea | yes |  |  | SP uses only: KEK/KMS envelope-encrypted PEM (same secret mechanism as `auth_realms.secret_enc`, D-auto-9, key-wrap service owned by 06); never returned by any API; null for `idp` rows |
| `rotated_from_id` | uuid | yes |  |  | self composite FK |
| `created_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (realm_id, use, fingerprint_sha256)
- **Unique** (realm_id, use) WHERE status='active' AND use &lt;&gt; 'idp'
- **FK**: (created_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, realm_id) -> `auth_realms`(workspace_id, id)
- **CHECK** `(use='idp') = (private_key_enc IS NULL)`
- **CHECK** `use IN (...)`
- **CHECK** `status IN (...)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | realm_id, use, status |  |  | (login path) |
|  | not_after | status IN ('active','pending','retiring') |  | (expiry job) |

- RLS: **tenant** - RLS tenant
- Retention: `retired` rows kept 1 year (key already nulled). **Rotation** (job `identity.saml_cert_rotate`, executed by 06's job runner and secret service, P06.8): (1) admin or job creates a `pending` SP certificate; SP metadata publishes `…
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `auth_challenges`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#36-auth_challenges) (line 447, section 3.6)

**Purpose.** one-time codes for magic link, email OTP (2FA fallback) and password reset.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | yes |  |  | null only for instance-realm rows (`instance_realm_id` set); readable by `draqen_auth` only |
| `realm_id` | uuid | yes |  | FK -&gt; `auth_realms`.id | composite FK `(workspace_id, realm_id) -&gt; auth_realms(workspace_id, id)` ON DELETE CASCADE; null only for instance-realm rows |
| `instance_realm_id` | uuid | yes |  | FK -&gt; `instance_auth_realms`.id | FK `instance_auth_realms(id)` ON DELETE CASCADE (3.28); instance admin login state |
| `email` | citext | yes |  |  | null for state rows without an email (`saml_request`, `saml_assertion`, `oidc_state`) |
| `user_id` | uuid | yes |  | FK -&gt; `users`.id | set for `mfa_login`, `link_identity` |
| `payload` | jsonb | no | '{}' |  | purpose-specific document with key `v`; schemas in F01 8.3 (no secrets in clear: sealed values are `*_enc`) |
| `purpose` | text | no |  |  | `magic_link`, `email_otp`, `password_reset`, `saml_request`, `saml_assertion`, `oidc_state`, `mfa_login`, `link_identity`, `invitation_redeem`, `totp_setup` (F01 Q2 plus `totp_setup` named in F01 8.3) |
| `code_hash` | bytea | no |  | UK | sha256 of the secret (&gt;= 128-bit random) |
| `attempts` | smallint | no | 0 |  | max 5 |
| `expires_at` | timestamptz | no |  |  | `now()` + ttl (&lt;= 15 min) |
| `consumed_at` | timestamptz | yes |  |  |  |
| `ip` | inet | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (code_hash)
- **FK**: (user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, realm_id) -> `auth_realms`(workspace_id, id) ON DELETE CASCADE
- **FK**: (instance_realm_id) -> `instance_auth_realms`(id) ON DELETE CASCADE
- **CHECK** `(realm_id IS NOT NULL AND workspace_id IS NOT NULL AND instance_realm_id IS NULL) OR (realm_id IS NULL AND workspace_id IS NULL AND instance_realm_id IS NOT NU…`
- **CHECK** `purpose IN (...)`
- **CHECK** `email IS NOT NULL OR purpose IN ('saml_request','saml_assertion','oidc_state','mfa_login','link_identity','totp_setup')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, email, purpose, created_at desc |  |  | (rate-limit: max 5 per email per hour) |
|  | expires_at |  |  | (purge) |
| ix_auth_challenges_realm_id | workspace_id, realm_id | realm_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (auth_realms) |

- RLS: **tenant** - RLS: tenant policy (the authorizer sets `app.workspace_id` from the realm); rows with `instance_realm_id` are invisible to the tenant policy (null `workspace_id`) and readable only by `draqen_auth`
- Retention: delete rows 1 day after expiry (`identity.gc_challenges`)
- JSONB columns: `payload`
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `session_refresh_tokens`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#361-session_refresh_tokens-f01-q3) (line 472, section 3.6.1)

**Purpose.** refresh with reuse detection for Draqen-signed sessions (`local`, `magic_link`, SAML/OIDC exchange).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `session_id` | uuid | no |  | FK -&gt; `user_sessions`.id | composite FK `(workspace_id, session_id) -&gt; user_sessions(workspace_id, id)` ON DELETE CASCADE |
| `family_id` | uuid | no |  |  | one family per login; reuse of a rotated token revokes the family and emits `auth.refresh_reuse_detected` |
| `token_hash` | bytea | no |  | UK | sha256 of a &gt;= 256-bit secret |
| `expires_at` | timestamptz | no |  |  |  |
| `used_at` | timestamptz | yes |  |  | set when rotated |
| `rotated_to_id` | uuid | yes |  |  |  |
| `revoked_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (token_hash)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, session_id) -> `user_sessions`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, session_id |  |  |  |
|  | expires_at |  |  | (purge 30 days after expiry, `auth.purge_tokens`) |

- RLS: **tenant** - RLS tenant
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `auth_signing_keys`

domain `identity-access` · scope **instance** · tags: `instance-level`  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#362-auth_signing_keys-instance-table-f01-q4) (line 491, section 3.6.2)

**Purpose.** signing keys of Draqen-issued tokens (session, instance, view-as, `render` of F23; token type in claim `typ`) and the JWKS endpoint `GET /v1/auth/jwks`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `kid` | text | no |  | PK | PK |
| `alg` | text | no | 'EdDSA' |  | `CHECK (alg = 'EdDSA')` |
| `public_jwk` | jsonb | no |  |  |  |
| `private_key_enc` | bytea | yes |  |  | `CHECK ((status = 'retired') = (private_key_enc IS NULL))`; envelope-encrypted with the key-wrap service of 06 (as `saml_certificates.private_key_enc`); never returned |
| `status` | text | no | 'pending' |  | `pending`, `active`, `retiring`, `retired`; `CHECK`; partial unique `(status) WHERE status='active'` (one signer) |
| `not_before` | timestamptz | no |  |  |  |
| `retire_after` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `kid`
- **CHECK** `(status = 'retired') = (private_key_enc IS NULL)`

- RLS: **none**
- Retention: `retired` rows kept 1 year, private key nulled at retirement (`CHECK ((status = 'retired') = (private_key_enc IS NULL))`; the column is nullable)
- JSONB columns: `public_jwk`
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `user_sessions`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#37-user_sessions-sessions-meta) (line 508, section 3.7)

**Purpose.** device/session list for "sessions/devices (revoke)" (`ui/preferences.md`), revocation list consulted by the authorizer, session max-age enforcement.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `user_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id | composite FK `(workspace_id, user_id) -&gt; workspace_members(workspace_id, user_id)` |
| `realm_id` | uuid | yes |  | FK -&gt; `auth_realms`.id | composite FK to `auth_realms` ON DELETE SET NULL (column list `(workspace_id, realm_id)` only nulls `realm_id` via trigger since `workspace_id` is not null) |
| `session_key` | bytea | no |  |  | sha256 of provider session discriminator (`sub`+`auth_time` for Firebase/OIDC; refresh token id for local/oauth) |
| `client` | text | no | 'web' |  | `web`, `embedded`, `pwa`, `cli`, `mcp` |
| `user_agent` | text | yes |  |  | truncated to 300 |
| `ip` | inet | yes |  |  | first seen |
| `last_ip` | inet | yes |  |  |  |
| `auth_time` | timestamptz | yes |  |  | for `session_max_age_s` |
| `last_seen_at` | timestamptz | no | now() |  | throttled write (once per 5 min) |
| `sso_session_ref` | text | yes |  |  | SAML SessionIndex/NameID hash for single logout (3.5.3) |
| `amr` | text[] | no | '{}' |  | authentication methods (`pwd`,`otp`,`mfa`,`hwk`,`sso`,`magic`), used for step-up decisions (F01 Q6) |
| `mfa_verified_at` | timestamptz | yes |  |  | last second-factor verification; "2FA satisfied" and step-up age checks |
| `provider` | text | no | '' |  | provider that created the session (`firebase`,`oidc`,`saml`,`local`,`magic_link`,`oauth`), shown as device label |
| `revoked_at` | timestamptz | yes |  |  |  |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, user_id, session_key)
- **Unique** (workspace_id, id)
- **FK**: (revoked_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, realm_id) -> `auth_realms`(workspace_id, id) ON DELETE SET NULL

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, last_seen_at desc | revoked_at IS NULL |  | (my sessions page; admin sessions panel) |
|  | workspace_id, session_key | revoked_at IS NOT NULL |  | (authorizer revocation check, cached 30 s) |
|  | last_seen_at |  |  | (purge) |
| ix_user_sessions_realm_id | workspace_id, realm_id | realm_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (auth_realms) |

- RLS: **tenant** - RLS: tenant policy; a non-admin may only see rows with `user_id = app.user_id` (service-level, plus a second, **RESTRICTIVE** policy `AS RESTRICTIVE FOR ALL USING (user_id = nullif(current_setting('a…
- Retention: rows with `last_seen_at` older than 90 days (or revoked &gt; 90 days ago) purged
- Events: `auth.session_revoked`, `auth.sign_in_succeeded`
- Permission atoms: `me.sessions.manage`, `session.revoke.any`
- Referenced by (4): `api_keys`, `browser_store_keys`, `oauth_auth_requests`, `session_refresh_tokens`
- Diagram: [Tenancy, users and authentication](../er/01-identity-access-tenancy-users.md)

### `domain_join_rules`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#38-domain_join_rules) (line 541, section 3.8)

**Purpose.** email-domain auto-join (ADR-006 point 3), customer self-signup (`security_policy.customer_self_signup`) and the email-domain to customer mapping used by inbound email. **R14: this is the only place customer domains live**; `05 customer_domains` is dropped by 05 and 05 reads these rows (`member_type='customer'`).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `domain` | citext | no |  |  | `acme.com` (no wildcards) |
| `member_type` | text | no |  | FK -&gt; `roles`.member_type | `internal` or `customer` (never `guest`) |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | composite FK to `customers(workspace_id,id)` (owned by `05`, added in deferred-FK migration); required when `member_type='customer'` |
| `role_id` | uuid | no |  | FK -&gt; `roles`.id | composite FK `(workspace_id, role_id, member_type) -&gt; roles(workspace_id, id, member_type)` |
| `realm_id` | uuid | yes |  |  | rule only fires for logins through this realm (null = any realm of that member type) |
| `team_ids` | uuid[] | no | '{}' |  | informational default teams (validated by service; no FK) |
| `mode` | text | no | 'approval' |  | `match_only` (domain only identifies the customer for inbound email / stubs; nobody joins through it), `approval` (a verified-email login creates a pending membership, approved by admin / Support lea… |
| `create_contacts_from_email` | boolean | no | true |  | customer rules: an unknown sender on this domain gets a stub user + contact (05 D-sd-2) |
| `verified_at` | timestamptz | yes |  |  | domain ownership proof (DNS TXT or staff attestation); required for `mode='auto_join'` |
| `verified_by_id` | uuid | yes |  | FK -&gt; `users`.id | null when DNS-verified by the system |
| `is_enabled` | boolean | no | true |  |  |
| `created_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, domain, member_type)
- **Unique** (workspace_id, domain) WHERE member_type='customer'
- **FK**: (created_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **FK**: (verified_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, role_id, member_type) -> `roles`(workspace_id, id, member_type)
- **CHECK** `(member_type='customer') = (customer_id IS NOT NULL)`
- **CHECK** `mode IN ('match_only','approval','auto_join')`
- **CHECK** `mode &lt;&gt; 'auto_join' OR verified_at IS NOT NULL`
- **CHECK** `member_type &lt;&gt; 'internal' OR mode &lt;&gt; 'match_only'`
- **CHECK** `domain ~ '^[a-z0-9.-]+\.[a-z]{2,}$'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, customer_id | customer_id IS NOT NULL |  | (customer detail &gt; settings &gt; domain auto-join) |
| ix_domain_join_rules_role_id | workspace_id, role_id |  |  | FK support: parent delete check and the children list of the parent (roles) |

- RLS: **tenant** - RLS: tenant policy
- Retention: hard delete
- Events: `domain_join_rule.created`, `domain_join_rule.updated`, `domain_join_rule.deleted`, `customer_domain.*`
- Permission atoms: `security_policy.manage`, `customer.domain.manage`
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `workspace_members`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#39-workspace_members) (line 569, section 3.9)

**Purpose.** membership of a global user in a workspace: member type, base role, status, customer org, organisation, expiry.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | FK `users.id` |
| `member_type` | text | no |  | FK -&gt; `roles`.member_type | immutable (trigger `trg_member_type_immutable`) |
| `role_id` | uuid | no |  | FK -&gt; `roles`.id | base role at workspace scope; composite FK `(workspace_id, role_id, member_type) -&gt; roles(workspace_id, id, member_type)` (declaratively blocks customer/guest with internal roles) |
| `status` | text | no | 'active' |  | `active`, `pending` (created by a `domain_join_rules` rule with `mode='approval'`, waiting for approval by admin / Support lead / customer admin; can authenticate only to see a "waiting for approval"… |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | customer org; **a contact belongs to exactly one organisation** (D-sd-1: single column plus `unique(workspace_id, user_id)`; a consultant working for two customers needs two user accounts or shared i… |
| `organization_id` | uuid | yes |  | FK -&gt; `workspace_organizations`.organization_id | cross-company mode company (3.11); null in `single_company` mode |
| `title` | text | yes |  |  | job title shown in profile (workspace-specific) |
| `expires_at` | timestamptz | yes |  |  | required for `guest`; optional for others (contractors) |
| `invited_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `joined_at` | timestamptz | yes |  |  | null for placeholder |
| `last_active_at` | timestamptz | yes |  |  | throttled (5 min) |
| `suspended_at` | timestamptz | yes |  |  |  |
| `suspended_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `removed_at` | timestamptz | yes |  |  |  |
| `removed_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `counts_as_seat` | boolean | no | generated |  | `GENERATED ALWAYS AS (status = 'active') STORED` (D-identity-2 answered: **every active member of any member type** is a seat candidate; interview Nov 16/P01.1; billing counts unsuspended users, `sus… |
| `authz_epoch` | bigint | no | 1 |  | DEC-2: per-subject authorization epoch (3.1.2); bumped in the same transaction as any access change of this member |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |

- **PK** (documented): `id`
- **Unique** (workspace_id, user_id)
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, user_id, member_type)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, organization_id) -> `workspace_organizations`(workspace_id, organization_id)
- **FK**: (invited_by_id) -> `users`(id)
- **FK**: (removed_by_id) -> `users`(id)
- **FK**: (suspended_by_id) -> `users`(id)
- **FK**: (user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, role_id, member_type) -> `roles`(workspace_id, id, member_type)
- **CHECK** `member_type IN (...)`
- **CHECK** `status IN (...)`
- **CHECK** `member_type='customer' OR customer_id IS NULL`
- **CHECK** `member_type &lt;&gt; 'guest' OR expires_at IS NOT NULL`
- **CHECK** `status &lt;&gt; 'placeholder' OR joined_at IS NULL`
- **CHECK** `organization_id IS NULL OR member_type &lt;&gt; 'guest'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_workspace_members_customer_id | workspace_id, customer_id | customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |
| ix_workspace_members_organization_id | workspace_id, organization_id | organization_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_organizations) |
| ix_workspace_members_role_id | workspace_id, role_id |  |  | FK support: parent delete check and the children list of the parent (roles) |

- RLS: **tenant-custom** - RLS: `USING (workspace_id = nullif(current_setting('app.workspace_id', true), '')::uuid)` only. **DEC-1:** the second permissive SELECT policy for the workspace switcher is removed (it raised when no…
- Retention: `removed` rows are kept while any domain table holds a composite FK to `(workspace_id, user_id)` (FK `ON DELETE RESTRICT`; 02 requires this so issue tables stay valid); a purge job deletes a `removed` row after 2 years only when…
- Events: `member.joined`, `member.profile_updated`, `member.role_changed`, `member.suspended`, `member.unsuspended`, `member.removed`, `member.guest_expiring`, `member.guest_expired`, `member.expired`, `member.updated`, `member.merged`, `member.placeholder_created`, `member.placeholder_claimed`, `member.stub_created` ...
- Permission atoms: `member.read`, `customer.org.read`, `customer.org.member.manage`, `member.update`, `member.merge`, `member.suspend`, `member.remove`, `member.role.assign`, `member.admin.manage`, `member.owner.manage`
- Referenced by (57): `access_requests`, `api_keys`, `app_users`, `bi_credentials`, `checklist_items`, `collab_chunks`, `collab_connections`, `comments`, `components`, `cycle_completions`, `dashboard_schedules`, `doc_drafts`, `doc_edit_requests`, `document_comments`, `elevations`, `favorite_folders`, `favorites`, `files` ...
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `invitations`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#310-invitations-and-invitation_teams) (line 618, section 3.10)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `email` | citext | no |  |  |  |
| `member_type` | text | no |  | FK -&gt; `roles`.member_type |  |
| `role_id` | uuid | no |  | FK -&gt; `roles`.id | composite FK `(workspace_id, role_id, member_type) -&gt; roles(workspace_id,id,member_type)` |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | required iff customer |
| `organization_id` | uuid | yes |  | FK -&gt; `organizations`.id | cross-company mode |
| `realm_id` | uuid | yes |  | FK -&gt; `auth_realms`.id | realm the invitee must use (default realm of member type if null); composite FK to `auth_realms` |
| `member_expires_at` | timestamptz | yes |  |  | copied to `workspace_members.expires_at`; required for guests |
| `token_hash` | bytea | no |  | UK | sha256 of 256-bit random token (link `.../invite/&lt;token&gt;`), shown once in email |
| `status` | text | no | 'pending' |  | `pending`, `accepted`, `revoked`, `expired` |
| `expires_at` | timestamptz | no | now() + interval '14 days' |  |  |
| `invited_by_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `accepted_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `accepted_at` | timestamptz | yes |  |  |  |
| `revoked_at` | timestamptz | yes |  |  |  |
| `last_sent_at` | timestamptz | yes |  |  |  |
| `send_count` | smallint | no | 1 |  | resend limit 5 |
| `batch_id` | uuid | yes |  |  | CSV bulk invite batch |
| `message` | text | yes |  |  | optional note, &lt;= 1000 chars |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (token_hash)
- **Unique** (workspace_id, email) WHERE status='pending'
- **FK**: (accepted_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **FK**: (invited_by_id) -> `users`(id)
- **FK**: (organization_id) -> `organizations`(id)
- **tenant composite FK**: (workspace_id, role_id, member_type) -> `roles`(workspace_id, id, member_type)
- **tenant composite FK**: (workspace_id, realm_id) -> `auth_realms`(workspace_id, id)
- **CHECK** `(member_type='customer') = (customer_id IS NOT NULL)`
- **CHECK** `member_type &lt;&gt; 'guest' OR member_expires_at IS NOT NULL`
- **CHECK** `status IN (...)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, status, created_at DESC, id |  |  | (Invitations page) |
|  | workspace_id, email |  |  | (match on login/JIT; case-insensitive via citext) |
|  | workspace_id, batch_id | batch_id IS NOT NULL |  |  |
|  | expires_at | status='pending' |  | (expiry job) |
|  | workspace_id, team_id |  |  | Customers and guests must not have rows (trigger) |
| ix_invitations_customer_id | workspace_id, customer_id | customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |
| ix_invitations_realm_id | workspace_id, realm_id | realm_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (auth_realms) |
| ix_invitations_role_id | workspace_id, role_id |  |  | FK support: parent delete check and the children list of the parent (roles) |

- RLS: **tenant**
- Referenced by (2): `invitation_shares`, `invitation_teams`
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `invitation_teams`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#310-invitations-and-invitation_teams) (line 647, section 3.10)

**Purpose.** RLS: tenant policy; the accept endpoint resolves token via `auth.redeem_invitation(token_hash)` SECURITY DEFINER.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  | tenant key |
| `invitation_id` | uuid | no |  | PK, FK -&gt; `invitations`.id | PK (part 1); composite FK `invitations`, ON DELETE CASCADE |
| `team_id` | uuid | no |  | PK, FK -&gt; `teams`.id | PK (part 2); composite FK `teams`, ON DELETE CASCADE |
| `team_role` | text | no | 'member' |  | CHECK in (`owner`,`member`) |
| `created_at` | timestamptz | no | now() |  | (assumed: not stated in the prose) |

- **PK** (documented): `invitation_id`, `team_id`
- **tenant composite FK**: (workspace_id, invitation_id) -> `invitations`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id |  |  | "pending invitations of a team" |

- RLS: **tenant** - RLS: standard tenant policy
- Retention: non-pending invitations purged 180 days after `updated_at`
- Events: `invitation.created`, `invitation.bulk_created`, `invitation.resent`, `invitation.accepted`, `invitation.revoked`, `invitation.expired`, `member.joined`
- Permission atoms: `member.invite`, `member.invite.guest`, `member.invite.customer`, `customer.org.member.manage`, `invitation.manage`, `guest_invites.enabled`
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `invitation_shares`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#3101-invitation_shares-f02-32-accepted) (line 663, section 3.10.1)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `invitation_id` | uuid | no |  | FK -&gt; `invitations`.id | composite FK `(workspace_id, invitation_id) -&gt; invitations(workspace_id, id)` ON DELETE CASCADE |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | composite FK `(workspace_id, issue_id) -&gt; issues(workspace_id, id)` (deferred-FK migration) |
| `level` | text | no | 'view' |  | `view`, `comment`, `edit` (same as `issue_shares.level`) |
| `note` | text | yes |  |  | &lt;= 500 chars |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (invitation_id, issue_id)
- **tenant composite FK**: (workspace_id, invitation_id) -> `invitations`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **CHECK** `level IN (...)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, issue_id |  |  |  |

- RLS: **tenant** - RLS tenant
- Retention: cascades with the invitation (180 days after it is no longer `pending`)
- Events: `invitation.created`, `issue_share.created`
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `organizations`

domain `identity-access` · scope **instance** · tags: `instance-level`  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#311-organizations-and-workspace_organizations-cross-company-mode) (line 684, section 3.11)

**Purpose.** companies known to the instance.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `slug` | citext | no |  |  | unique |
| `name` | text | no |  |  |  |
| `status` | text | no | 'active' |  | `active`, `archived` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`

- RLS: **none**
- Referenced by (4): `invitations`, `teams`, `workspace_members`, `workspace_organizations`
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `workspace_organizations`

domain `identity-access` · scope **instance** · tags: `instance-level`  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#311-organizations-and-workspace_organizations-cross-company-mode) (line 693, section 3.11)

**Purpose.** **Columns of `workspace_organizations`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `organization_id` | uuid | no |  | PK, FK -&gt; `organizations`.id | PK (part 2); FK instance-level `organizations(id)` |
| `status` | text | no | 'active' |  | CHECK in (`active`,`removed`) |
| `joined_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `organization_id`
- **FK**: (organization_id) -> `organizations`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | organization_id |  |  | "which workspaces is this company linked to" (instance console) |

- RLS: **tenant-custom** - RLS: `workspace_organizations` tenant policy; `organizations` SELECT only when linked (`EXISTS (... workspace_id = app.workspace_id)`); writes only by instance admin role
- Events: `organization.created`, `organization.linked`, `organization.unlinked`
- Permission atoms: `organization.read`, `organization.manage`
- Referenced by (4): `customers`, `groups`, `organization_grants`, `workspace_members`
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `teams`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#312-teams) (line 717, section 3.12)

**Purpose.** teams own issues (key + number), workflows etc.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `key` | citext | no |  |  | issue prefix, `^[A-Z][A-Z0-9]{1,9}$` stored upper-case; unique per workspace including archived teams (keys are never reused) |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `icon` | text | yes |  |  | icon name or emoji |
| `color` | text | yes |  |  | `#RRGGBB` |
| `sort_key` | text | no |  |  | fractional index among siblings |
| `is_private` | boolean | no | false |  |  |
| `parent_team_id` | uuid | yes |  | FK -&gt; `teams`.id | composite FK `(workspace_id, parent_team_id) -&gt; teams(workspace_id,id)`; no cycles (trigger), max depth 5 levels below a root team (D-F03-2, Nov 17: Plus 1, Enterprise 5; the plan cap is checked by s… |
| `organization_id` | uuid | yes |  | FK -&gt; `organizations`.id | cross-company mode: owning company; null = shared team |
| `default_workflow_id` | uuid | yes |  | FK -&gt; `workflows`.id | composite FK `(workspace_id, default_workflow_id) -&gt; 03 workflows(workspace_id, id)`; column and FK are **added by 03's migration** (R4), listed here for completeness |
| `key_locked_at` | timestamptz | yes |  |  | set when the first issue exists (set by `02` via `teams` service call); service refuses key change unless `confirm_key_change` |
| `archived_at` | timestamptz | yes |  |  | archive requires disposition (move issues / keep read-only) recorded in audit |
| `deleted_at` | timestamptz | yes |  |  | soft delete only for teams with no issues |
| `created_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, key)
- **FK**: (created_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, default_workflow_id) -> `workflows`(workspace_id, id)
- **FK**: (organization_id) -> `organizations`(id)
- **tenant composite FK**: (workspace_id, parent_team_id) -> `teams`(workspace_id, id)
- **CHECK** `key ~ '^[A-Z][A-Z0-9]{1,9}$'`
- **CHECK** `parent_team_id IS DISTINCT FROM id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_teams_default_workflow_id | workspace_id, default_workflow_id | default_workflow_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workflows) |
| ix_teams_parent_team_id | workspace_id, parent_team_id | parent_team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant** - RLS: tenant policy; private-team filtering is in the visibility predicate, not RLS (admin console needs them)
- Retention: `deleted_at` purge after 30 days
- Events: `team.created`, `team.updated`, `team.key_changed`, `team.reparented`, `team.visibility_changed`, `team.archived`, `team.restored`, `team.deleted`
- Permission atoms: `team.read`, `team.private.view_all`, `team.create`, `team.edit`, `team.key.change`, `team.archive`, `team.reparent`
- Referenced by (52): `canned_response_categories`, `canned_responses`, `components`, `csat_responses`, `csat_survey_templates`, `csat_surveys`, `cycles`, `dashboards`, `document_templates`, `documents`, `effective_field_configs`, `email_templates`, `export_jobs`, `field_configs`, `git_pull_requests`, `git_repo_links`, `git_status_mappings`, `glossaries` ...
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `team_key_aliases`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#3122-team_key_aliases-r13) (line 756, section 3.12.2)

**Purpose.** retired team keys, so old links, branch names and pasted identifiers (`DQ-123`) keep resolving after a key change; also reserves the key forever (keys are never reused by another team).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | composite FK `(workspace_id, team_id) -&gt; teams(workspace_id, id)` ON DELETE SET NULL (team_id) (D-08, batch 15: when a team is hard-purged the row stays and becomes `reserved_only`) |
| `reserved_only` | boolean | no | false |  | **D-08:** true when the owning team was purged: the key stays reserved forever (no team can take it) but resolves to nothing (`404`), so a reused key can never expose another team's issues |
| `purged_at` | timestamptz | yes |  |  | when the team was hard-purged; `CHECK ((team_id IS NULL) = reserved_only)` |
| `key` | citext | no |  |  | the retired key, `^[A-Z][A-Z0-9]{1,9}$` upper-cased |
| `retired_at` | timestamptz | no | now() |  | when the team stopped using it |
| `retired_by_id` | uuid | yes |  | FK -&gt; `users`.id | null for system/import |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, key)
- **FK**: (retired_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id) ON DELETE SET NULL

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id |  |  | (FK index; team settings &gt; "previous keys") |

- RLS: **tenant** - RLS: tenant policy
- Retention: kept forever (cheap); D-08 (batch 15): never removed, a hard purge only turns the row into `reserved_only` (the purge also writes one row for the purged team's live key)
- Events: `team.key_changed`
- Permission atoms: `team.key.change`
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `team_closure`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#313-team_closure) (line 778, section 3.13)

**Purpose.** flattened ancestor/descendant pairs so predicates and snapshots avoid recursive CTEs.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `ancestor_id` | uuid | no |  | PK, FK -&gt; `teams`.id | composite FK to `teams` ON DELETE CASCADE |
| `descendant_id` | uuid | no |  | PK, FK -&gt; `teams`.id | composite FK to `teams` ON DELETE CASCADE |
| `depth` | smallint | no |  |  | 0..5 (0 = self row; hard cap 5 per D-F03-2) |

- **PK** (documented): `ancestor_id`, `descendant_id`
- **tenant composite FK**: (workspace_id, ancestor_id) -> `teams`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, descendant_id) -> `teams`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, descendant_id |  |  | (ancestors of a team: scope matching); maintained by the teams service in the same transaction as create/re-p… |

- RLS: **tenant** - RLS tenant
- Retention: cascades
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `team_members`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#314-team_members) (line 792, section 3.14)

**Purpose.** people belonging to a team (private-team visibility, "my teams" in sidebar, owner role).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | no |  | PK, FK -&gt; `teams`.id | composite FK to `teams` ON DELETE CASCADE |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.user_id | composite FK `(workspace_id, user_id) -&gt; workspace_members(workspace_id, user_id)` |
| `team_role` | text | no | 'member' |  | `owner`, `member` |
| `added_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `team_id`, `user_id`
- **Unique** (workspace_id, team_id, user_id)
- **FK**: (added_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **CHECK** `team_role IN ('owner','member')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | team_id, user_id |  |  | joined to users for name sort) |
|  | workspace_id, user_id |  |  | (sidebar "my teams" on every page load; visible-teams computation) |
|  | workspace_id, team_id | team_role='owner' |  | (access request routing to team owners) |

- RLS: **tenant** - RLS tenant
- Retention: removed rows deleted immediately (history in audit)
- Events: `team.member_added`, `team.member_removed`, `team.member_role_changed`
- Permission atoms: `team.member.manage`, `member.read`
- Diagram: [Membership, invitations, organisations, teams](../er/01-identity-access-membership-teams.md)

### `permission_atoms`

domain `identity-access` · scope **instance** · tags: `instance-level`  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#315-permission_atoms-instance-level-read-only-to-tenants) (line 811, section 3.15)

**Purpose.** mirror of `catalogs/permissions.md` static atoms, generated at deploy time by `dq gen permissions` and applied by a migration step; lets the DB validate `role_permissions.permission` and enforce internal-only rules.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `atom` | text | no |  | PK | PK. Static: exact id `^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$`, e.g. `comment.read.internal`. Pattern rows: the template, e.g. `field.&lt;key&gt;.edit` |
| `kind` | text | no | 'static' |  | `static`, `pattern` |
| `pattern_regex` | text | yes |  |  | for `kind='pattern'`, e.g. `^field\.([a-z][a-z0-9_]{0,62}\|\*)\.edit$`; required iff pattern |
| `referent` | text | yes |  |  | for patterns: `custom_field_defs` / built-in field registry (`field.*`), `statuses` (`workflow.transition.*`) |
| `is_baseline` | boolean | no | false |  | `me.*` atoms: always allowed for every active member, never in the matrix |
| `is_instance` | boolean | no | false |  | `instance.*` atoms: not role-grantable (instance admins only) |
| `allowed_member_types` | text[] | no |  |  | subset of member types; internal-only atoms = `{internal}` |
| `applicable_scopes` | text[] | no |  |  | subset of `scope_type` |
| `api_scope` | text | no | 'read' |  | minimum API key scope: `read`, `write`, `admin` |
| `is_protected` | boolean | no | false |  | lockout-critical: cannot be denied for the Owner role, cannot be removed from the last Owner (e.g. `role.manage`, `security_policy.manage`, `billing.manage`) |
| `entitlement_key` | text | yes |  |  | plan feature key of `catalogs/permissions.md` 1.7 (`custom_roles`, `auth_realms`, `access_tools`, `guest_access`, `groups`, ...), resolved through `06 entitlements` |
| `audit_level` | text | no | 'none' |  | `none`, `log`, `security` (catalogue vocabulary 1.8; v0.3 used `change`/`sensitive`, which map to `log`/`security`) |
| `since_version` | text | no |  |  | product version |
| `deprecated_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `atom`
- **CHECK** `allowed_member_types &lt;@ ARRAY['internal','customer','guest']`
- **CHECK** `applicable_scopes &lt;@ ARRAY['workspace','team','project','issue_type','customer','label']`
- **CHECK** `(kind='pattern') = (pattern_regex IS NOT NULL)`
- **CHECK** `NOT is_instance OR allowed_member_types = '{internal}'`

- RLS: **none** - RLS (no tenant data); `GRANT SELECT` only
- Retention: atoms are never deleted, only deprecated.
- Referenced by (1): `role_permissions`
- Diagram: [Permissions, roles, groups](../er/01-identity-access-roles-permissions.md)

### `roles`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#316-roles) (line 836, section 3.16)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `system_key` | text | yes |  |  | one of `owner`, `admin`, `developer`, `developer_lead`, `qa`, `product_manager`, `support_agent`, `support_lead`, `viewer`, `customer_admin`, `customer_user`, `guest`; null for custom roles |
| `name` | text | no |  |  | default-language name |
| `name_i18n` | jsonb | no | '{}' |  | `{"es":"Desarrollador"}` (terminology/i18n) |
| `description` | text | yes |  |  |  |
| `description_i18n` | jsonb | no | '{}' |  |  |
| `member_type` | text | no |  | FK -&gt; `roles` | immutable |
| `base_role_id` | uuid | yes |  | FK -&gt; `roles` | composite FK `(workspace_id, base_role_id, member_type)` -&gt; roles; same member type; chain depth &lt;= 3, no cycles (trigger) |
| `is_protected` | boolean | no | false |  | true for `owner` (cannot be deleted or have protected atoms removed) |
| `blueprint_ref` | text | yes |  |  | `software@1.0.0:developer` for "reset to blueprint default" and additive blueprint merge |
| `published_version` | int | no | 1 |  | last published draft version (`03 config_versions.version` for entity `roles`) |
| `sort_key` | text | no |  |  | matrix column order |
| `deleted_at` | timestamptz | yes |  |  | soft delete; blocked while members or assignments reference it |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, id, member_type)
- **Unique** (workspace_id, lower(name)) WHERE deleted_at IS NULL
- **Unique** (workspace_id, system_key) WHERE system_key IS NOT NULL AND deleted_at IS NULL
- **Unique** (workspace_id, system_key)
- **composite FK**: (workspace_id, base_role_id, member_type) -> `roles`()
- **CHECK** `member_type IN (...)`
- **CHECK** `system_key IS NULL OR system_key IN (12 values)`
- **CHECK** `system_key &lt;&gt; 'owner' OR member_type='internal'`
- **CHECK** `system_key IS NULL OR (system_key IN ('customer_admin','customer_user') AND member_type='customer') OR (system_key='guest' AND member_type='guest') OR (system_…`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, member_type, sort_key | deleted_at IS NULL |  | (role pickers by type) |
|  | workspace_id, base_role_id | base_role_id IS NOT NULL |  |  |

- RLS: **tenant** - RLS tenant
- Retention: soft-deleted roles purged after 90 days if no assignments historically (audit keeps definitions)
- soft-deleted roles purged after 90 days if no assignments historically (audit keeps definitions)
- Events: `role.created`, `role.updated`, `role.published`, `role.deleted`, `role.version_restored`
- Permission atoms: `role.read`, `role.manage`, `role.override.manage`, `role.publish`, `role.import_export`
- JSONB columns: `name_i18n`, `description_i18n`
- Referenced by (14): `access_review_items`, `dashboard_role_templates`, `domain_join_rules`, `elevations`, `invitations`, `role_assignments`, `role_permissions`, `roles`, `rules`, `security_level_members`, `status_visibility`, `view_as_sessions`, `workflow_transition_acl`, `workspace_members`
- Diagram: [Permissions, roles, groups](../er/01-identity-access-roles-permissions.md)

### `role_permissions`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#317-role_permissions) (line 863, section 3.17)

**Purpose.** matrix cells and scoped overrides.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `role_id` | uuid | no |  | FK -&gt; `roles`.id | composite FK to `roles` ON DELETE CASCADE |
| `permission` | text | no |  | FK -&gt; `permission_atoms`.kind | concrete atom text: a static atom (FK-like check against `permission_atoms.kind='static'`) or a concrete `field.&lt;key&gt;.view` / `field.&lt;key&gt;.edit` (`&lt;key&gt;` = field key or `*`) validated against the pat… |
| `effect` | text | no |  |  | `allow`, `deny` (inherit = no row) |
| `condition` | jsonb | yes |  |  | schema 3.17.1; null = unconditional |
| `scope_type` | text | no | 'workspace' |  |  |
| `scope_id` | uuid | yes |  |  |  |
| `orphaned_at` | timestamptz | yes |  |  | set by the field-delete hook (`field.&lt;key&gt;.*` rows whose field was deleted); ignored by the resolver, listed by publish validation for cleanup |
| `note` | text | yes |  |  | optional admin note shown in the matrix |
| `created_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **FK**: (created_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, role_id) -> `roles`(workspace_id, id) ON DELETE CASCADE
- **FK**: (permission) -> `permission_atoms`(kind)
- **Polymorphic ref**: (`scope_type`, `scope_id`) (targets not stated)
- **CHECK** `effect IN ('allow','deny')`
- **CHECK** `3.0`
- **CHECK** `permission !~ '^workflow\.transition\.'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | role_id |  |  | (FK; load role into snapshot) |
|  | workspace_id, permission |  |  | (impact analysis "which roles have this atom", why-can't-I explainer) |
|  | workspace_id, scope_type, scope_id | scope_id IS NOT NULL |  | (override list by target, e.g. all overrides on team X; cleanup when target deleted) |
|  | workspace_id, permission | permission LIKE 'field.%' |  | is covered by the first index (field closure computation, 4.2 step 7) |

- RLS: **tenant** - RLS tenant
- Retention: cascade with role
- Events: `role.published`, `authz.invalidated`
- Permission atoms: `role.manage`, `role.override.manage`, `role.publish`
- JSONB columns: `condition`
- Diagram: [Permissions, roles, groups](../er/01-identity-access-roles-permissions.md)

### `role_assignments`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#318-role_assignments) (line 903, section 3.18)

**Purpose.** grant a role to a user or group at a scope, optionally time-boxed.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `subject_type` | text | no |  |  | `user`, `group` |
| `user_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | when `subject_type='user'` |
| `group_id` | uuid | yes |  | FK -&gt; `groups`.id | when `subject_type='group'` |
| `subject_member_type` | text | no |  | FK -&gt; `roles`.member_type | member type of the subject (copy; immutable) |
| `role_id` | uuid | no |  | FK -&gt; `roles`.id | composite FK `(workspace_id, role_id, subject_member_type) -&gt; roles(workspace_id,id,member_type)` |
| `scope_type` | text | no | 'workspace' |  |  |
| `scope_id` | uuid | yes |  |  |  |
| `access_level` | text | yes |  |  | guest clamp (catalogue 1.5 step 4): `read` (every write atom denied), `comment` (read + comment atoms only), `full`/null = no clamp. Only for `subject_member_type='guest'`; issue shares carry their o… |
| `source` | text | no | 'direct' |  | `direct`, `invitation`, `elevation`, `access_request`, `group`, `scim`, `blueprint` (catalogue event vocabulary; `manual` = `direct`) |
| `source_ref_id` | uuid | yes |  |  | `elevations.id` / `access_requests.id` |
| `expires_at` | timestamptz | yes |  |  | required for `elevation`; required for guests' scoped grants beyond membership expiry (service) |
| `reason` | text | yes |  |  |  |
| `granted_by_id` | uuid | yes |  | FK -&gt; `users`.id | null for system |
| `revoked_at` | timestamptz | yes |  |  |  |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, subject_type, coalesce(user_id, group_id), role_id, scope_type, coalesce(scope_id,'0000...')) WHERE revoked_at IS NULL
- **tenant composite FK**: (workspace_id, user_id, subject_member_type) -> `workspace_members`(workspace_id, user_id, member_type)
- **tenant composite FK**: (workspace_id, group_id, subject_member_type) -> `groups`(workspace_id, id, member_type)
- **FK**: (granted_by_id) -> `users`(id)
- **FK**: (revoked_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, role_id, subject_member_type) -> `roles`(workspace_id, id, member_type)
- **Polymorphic ref**: (`scope_type`, `scope_id`) (targets not stated)
- **CHECK** `widening is expand-only`
- **CHECK** `(subject_type='user' AND user_id IS NOT NULL AND group_id IS NULL) OR (subject_type='group' AND group_id IS NOT NULL AND user_id IS NULL)`
- **CHECK** `source &lt;&gt; 'elevation' OR expires_at IS NOT NULL`
- **CHECK** `access_level IS NULL OR (subject_member_type='guest' AND access_level IN ('read','comment','full'))`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id | revoked_at IS NULL |  | load actor's direct assignments into the snapshot on cache miss (every cold start) |
|  | workspace_id, group_id | revoked_at IS NULL |  | group's assignments |
|  | workspace_id, role_id | revoked_at IS NULL |  | role delete guard, publish impact |
|  | workspace_id, scope_type, scope_id | scope_id IS NOT NULL AND revoked_at IS NULL |  | "who has access to team/project/customer X" panels |
|  | expires_at | revoked_at IS NULL AND expires_at IS NOT NULL |  | expiry job, "expiring soon" in access review |

- RLS: **tenant** - RLS tenant
- Retention: revoked/expired rows kept 2 years (access review evidence), then purged
- Events: `role_assignment.created`, `role_assignment.updated`, `role_assignment.revoked`, `role_assignment.expired`
- Permission atoms: `member.role.assign`, `member.admin.manage`, `member.owner.manage`
- Referenced by (1): `access_requests`
- Diagram: [Permissions, roles, groups](../er/01-identity-access-roles-permissions.md)

### `groups`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#319-groups-and-group_members) (line 945, section 3.19)

**Purpose.** Constraints: PK; unique(workspace_id, id); unique(workspace_id, id, member_type); unique(workspace_id, lower(name)) WHERE archived_at IS NULL; unique `(workspace_id, source, external_id) WHERE external_id IS NOT NULL`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `name` | text | no |  |  | unique per workspace (lower) |
| `description` | text | yes |  |  |  |
| `member_type` | text | no | 'internal' |  | homogeneous groups; immutable |
| `source` | text | no | 'manual' |  | `manual`, `scim`, `oidc` (claim-synced), `saml` |
| `external_id` | text | yes |  |  | IdP group id; unique per `(workspace_id, source)` |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | optional: group of a customer org |
| `organization_id` | uuid | yes |  | FK -&gt; `workspace_organizations`.organization_id | cross-company mode: owning company (L1c group separation, 4.4; F02 request). Composite FK `(workspace_id, organization_id) -&gt; workspace_organizations(workspace_id, organization_id)`; trigger `trg_gro… |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, id, member_type)
- **Unique** (workspace_id, lower(name)) WHERE archived_at IS NULL
- **Unique** (workspace_id, source, external_id) WHERE external_id IS NOT NULL
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, organization_id) -> `workspace_organizations`(workspace_id, organization_id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, source |  |  | unique above (SCIM/claim sync) |
|  | workspace_id, organization_id | organization_id IS NOT NULL |  |  |
| ix_groups_customer_id | workspace_id, customer_id | customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |

- RLS: **tenant**
- Referenced by (6): `group_members`, `role_assignments`, `security_level_members`, `security_level_owners`, `status_visibility`, `workflow_transition_acl`
- Diagram: [Permissions, roles, groups](../er/01-identity-access-roles-permissions.md)

### `group_members`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#319-groups-and-group_members) (line 961, section 3.19)

**Purpose.** RLS tenant.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  | tenant key |
| `group_id` | uuid | no |  | PK, FK -&gt; `groups`.id | PK (part 1) |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.user_id | PK (part 2) |
| `member_type` | text | no |  | FK -&gt; `workspace_members`.member_type | mirror of `workspace_members.member_type` (carried so the composite FKs below keep group and member in the same member type) |
| `source` | text | no | 'manual' |  | how the row was created (`manual`, `sync`, `rule`; values not enumerated in the prose, assumed open text) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `group_id`, `user_id`
- **tenant composite FK**: (workspace_id, group_id, member_type) -> `groups`(workspace_id, id, member_type) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, user_id, member_type) -> `workspace_members`(workspace_id, user_id, member_type) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id |  |  | (groups of an actor, snapshot load; "Why can't I" explainer) |

- RLS: **tenant** - RLS tenant
- Retention: archived groups kept; members removed immediately (audit has history)
- Events: `group.created`, `group.updated`, `group.deleted`, `group.member_added`, `group.member_removed`
- Permission atoms: `group.read`, `group.manage`
- Diagram: [Permissions, roles, groups](../er/01-identity-access-roles-permissions.md)

### `app_users`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#320-app_users) (line 986, section 3.20)

**Purpose.** the actor for OAuth apps and workspace-scoped API keys (API.2: no separate service-account type).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `user_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id, UK | composite FK `(workspace_id, user_id) -&gt; workspace_members(workspace_id, user_id)`; unique |
| `oauth_app_id` | uuid | yes |  | FK -&gt; `oauth_apps`.id | composite FK to `oauth_apps` ON DELETE SET NULL via trigger; null = "workspace key owner" app user created by an admin |
| `name` | text | no |  |  | display name shown as author ("Zapier") |
| `description` | text | yes |  |  |  |
| `is_active` | boolean | no | true |  | inactive: all tokens/keys fail with `app_user_disabled` |
| `created_by_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (user_id)
- **FK**: (created_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, oauth_app_id) -> `oauth_apps`(workspace_id, id) ON DELETE SET NULL

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| UNIQUE | workspace_id, oauth_app_id |  |  |  |

- RLS: **tenant** - RLS tenant
- Events: `app_user.created`, `app_user.deleted`, `app_user.updated`
- Permission atoms: `oauth_app.manage`, `apikey.workspace.manage`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `api_keys`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#321-api_keys) (line 1007, section 3.21)

**Purpose.** Bearer `dq_&lt;prefix&gt;_&lt;secret&gt;` keys.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `owner_user_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id | composite FK `(workspace_id, owner_user_id) -&gt; workspace_members(workspace_id, user_id)`; human (personal key) or app user (workspace key) |
| `kind` | text | no | 'personal' |  | `personal`, `workspace` (workspace keys require owner = app user), `explorer` (**D-06, batch 15**: short-lived scoped token minted for the in-app API explorer; &lt;= 15 min, scopes `read` (and `write` o… |
| `name` | text | no |  |  |  |
| `prefix` | text | no |  |  | first 8 chars of the random part, shown in UI |
| `key_hash` | bytea | no |  | UK | sha256 of full key (&gt;= 256-bit random so a fast hash is safe); never reversible |
| `scopes` | text[] | no | '{read}' |  | subset of `read`,`write`,`admin`; must be within `security_policy.api_key_policy.allowed_scopes` |
| `expires_at` | timestamptz | yes |  |  | required when policy `require_expiry`; &lt;= `max_expiry_days` |
| `last_used_at` | timestamptz | yes |  |  | throttled (1 write per minute) |
| `last_used_ip` | inet | yes |  |  |  |
| `use_count` | bigint | no | 0 |  | approximate, flushed in batches |
| `rotated_from_id` | uuid | yes |  |  | previous key, kept valid until `expires_at` grace (max 24 h) |
| `session_id` | uuid | yes |  | FK -&gt; `user_sessions`.id | D-06: required when `kind='explorer'` (the first-party session that minted it; the key dies with the session); composite FK `user_sessions(workspace_id, id)` ON DELETE CASCADE |
| `audience` | text | no | 'api' |  | `api` or `mcp` (F28 R-F28-4): `mcp` keys, created from the MCP admin page, are accepted **only** on `/mcp`; `api` keys are accepted on `/mcp` too; `CHECK (audience IN ('api','mcp'))`; event `api_key.… |
| `revoked_at` | timestamptz | yes |  |  |  |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `created_by_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (key_hash)
- **FK**: (created_by_id) -> `users`(id)
- **FK**: (revoked_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, owner_user_id) -> `workspace_members`(workspace_id, user_id)
- **FK**: (session_id) -> `user_sessions`(workspace_id, id) ON DELETE CASCADE
- **CHECK** `scopes &lt;@ ARRAY['read','write','admin'] AND cardinality(scopes) &gt;= 1`
- **CHECK** `kind IN ('personal','workspace','explorer')`
- **CHECK** `(kind='explorer') = (session_id IS NOT NULL)`
- **CHECK** `kind &lt;&gt; 'explorer' OR (expires_at IS NOT NULL AND scopes &lt;@ ARRAY['read','write'])`
- **CHECK** `'escalation_forbidden'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, owner_user_id | revoked_at IS NULL |  | (Personal keys page; Admin &gt; API keys filter by owner) |
|  | workspace_id, kind, created_at DESC |  |  |  |
|  | expires_at | revoked_at IS NULL AND expires_at IS NOT NULL |  | (expiry warning job) |
|  | workspace_id, created_by_id, created_at DESC |  |  | (Admin &gt; API keys "created by" filter, F19 R-F19-4) |
|  | workspace_id, audience | audience='mcp' AND revoked_at IS NULL |  | (MCP page) |
|  | workspace_id, team_id |  |  | No rows = no team restriction |

- RLS: **tenant** - RLS tenant; keys of other owners are hidden from non-admins by the service (`apikey.read.all`)
- Retention: revoked/expired kept 1 year (audit), then deleted
- Events: `api_key.created`, `api_key.rotated`, `api_key.revoked`, `api_key.expiring`, `api_key.expired`
- Permission atoms: `apikey.personal.manage`, `apikey.workspace.manage`, `apikey.read.all`, `apikey.revoke.any`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `oauth_apps`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#322-oauth-oauth_apps-oauth_grants-oauth_auth_codes-oauth_tokens-p2) (line 1045, section 3.22)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  | owner workspace |
| `client_id` | text | no |  | UK | public id, unique globally (`dqc_` + 24 random chars) |
| `client_secret_hash` | bytea | yes |  |  | sha256; null for public (PKCE-only) clients; shown once, rotatable |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `developer_name` | text | yes |  |  |  |
| `logo_file_id` | uuid | yes |  |  | `02 files` |
| `redirect_uris` | text[] | no |  |  | exact match, https (http only for localhost) |
| `scopes` | text[] | no | '{read}' |  | maximum scopes the app may request (`read`,`write`,`admin`, plus `app:actor` for actor=app) |
| `is_public_client` | boolean | no | false |  |  |
| `status` | text | no | 'pending_approval' |  | `pending_approval`, `active`, `suspended`, `revoked` |
| `approved_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `approved_at` | timestamptz | yes |  |  |  |
| `created_by_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (client_id)
- **FK**: (approved_by_id) -> `users`(id)
- **FK**: (created_by_id) -> `users`(id)
- **CHECK** `status IN (...)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, status |  |  | (approval list). Webhook settings of an app live in `06 webhooks` (`oauth_app_id`, see Requests) |

- RLS: **tenant**
- Referenced by (5): `app_users`, `oauth_auth_codes`, `oauth_auth_requests`, `oauth_grants`, `webhooks`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `oauth_grants`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#322-oauth-oauth_apps-oauth_grants-oauth_auth_codes-oauth_tokens-p2) (line 1066, section 3.22)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `oauth_app_id` | uuid | no |  | FK -&gt; `oauth_apps`.id | composite FK |
| `actor` | text | no |  |  | `user` (acts on behalf of the grantor) or `app` (acts as its app user, "actor authorization") |
| `grantor_user_id` | uuid | no |  | FK -&gt; `users`.id | member who consented (for `app`, the admin who installed) |
| `acting_user_id` | uuid | no |  | FK -&gt; `users`.id | = grantor for `user`; app user for `app` |
| `audience` | text | no | 'api' |  | **D-04 (batch 15):** the resource the grant is bound to (RFC 8707 style): `api` (`/v1`) or `mcp` (`/mcp`); `CHECK (audience IN ('api','mcp'))`; a token issued for one audience is refused on the other… |
| `scopes` | text[] | no |  |  | granted &lt;= app scopes; may be narrowed by team; first-party clients default to `read` (write needs an explicit consent) |
| `team_ids` | uuid[] | no | '{}' |  | restriction (validated by service) |
| `last_used_at` | timestamptz | yes |  |  | batched flush (06 request) |
| `revoked_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (oauth_app_id, grantor_user_id, actor, audience) WHERE revoked_at IS NULL
- **FK**: (acting_user_id) -> `users`(id)
- **FK**: (grantor_user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, oauth_app_id) -> `oauth_apps`(workspace_id, id)
- **CHECK** `actor IN ('user','app')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, oauth_app_id | revoked_at IS NULL |  |  |
|  | workspace_id, grantor_user_id | revoked_at IS NULL |  | ("connected apps" in preferences) |

- RLS: **tenant**
- Referenced by (1): `oauth_tokens`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `oauth_auth_codes`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#322-oauth-oauth_apps-oauth_grants-oauth_auth_codes-oauth_tokens-p2) (line 1083, section 3.22)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `code_hash` | bytea | no |  | PK | PK |
| `workspace_id` | uuid~ | ? |  |  |  |
| `oauth_app_id` | uuid~ | ? |  | FK -&gt; `oauth_apps`.id? |  |
| `grantor_user_id` | uuid~ | ? |  | FK -&gt; `users`.id? |  |
| `actor` | text~ | ? |  |  |  |
| `audience` | text~ | ? |  |  |  |
| `scopes` | text[] | ? |  |  |  |
| `redirect_uri` | text~ | ? |  |  |  |
| `code_challenge` | text | ? |  |  |  |
| `code_challenge_method` | text | ? |  |  | CHECK ='S256' |
| `expires_at` | timestamptz~ | ? |  |  |  |
| `consumed_at` | timestamptz~ | ? |  |  |  |

- **PK** (documented): `code_hash`
- **FK (inferred)**: (oauth_app_id) -> `oauth_apps`(id)
- **FK (inferred)**: (grantor_user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_oauth_auth_codes_oauth_app_id | workspace_id, oauth_app_id |  |  | FK support: parent delete check and the children list of the parent (oauth_apps) |

- RLS: **tenant**
- Purge after 1 day
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `oauth_tokens`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#322-oauth-oauth_apps-oauth_grants-oauth_auth_codes-oauth_tokens-p2) (line 1084, section 3.22)

**Purpose.** **Columns of `oauth_tokens`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  | tenant key |
| `grant_id` | uuid | no |  | FK -&gt; `oauth_grants`.id | FK `oauth_grants`, ON DELETE CASCADE |
| `kind` | text | no |  |  | CHECK in (`access`,`refresh`) |
| `token_hash` | bytea | no |  | UK | unique; SHA-256 of the token |
| `expires_at` | timestamptz | no |  |  | access 1 h, refresh 90 days sliding |
| `revoked_at` | timestamptz | yes |  |  |  |
| `rotated_to_id` | uuid | yes |  | FK -&gt; `oauth_tokens`.id | self FK: the refresh token that replaced this one (reuse of a rotated token revokes the whole grant) |
| `last_used_at` | timestamptz | yes |  |  |  |
| `ip` | inet | yes |  |  |  |
| `user_agent` | text | yes |  |  | set on the refresh row for the connected-app audit, truncated to 300 (F19 R-F19-3) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (token_hash)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, grant_id) -> `oauth_grants`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, rotated_to_id) -> `oauth_tokens`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, grant_id | revoked_at IS NULL |  | revoke-all for a grant, connected-apps list |
|  | expires_at |  |  | (purge 30 days after expiry). Refresh rotation with reuse detection (reuse of a rotated token revokes the who… |
| ix_oauth_tokens_rotated_to_id | workspace_id, rotated_to_id | rotated_to_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (oauth_tokens) |

- RLS: **tenant**
- Referenced by (1): `oauth_tokens`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `oauth_auth_requests`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#322a-oauth_auth_requests-d-01-d-04-batch-15) (line 1115, section 3.22a)

**Purpose.** the short-lived, single-use consent request created by `GET /v1/oauth/authorize`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `request_hash` | bytea | no |  | UK | sha256 of the opaque request id sent to the consent page; unique |
| `oauth_app_id` | uuid | yes |  | FK -&gt; `oauth_apps`.id | composite FK `(workspace_id, oauth_app_id) -&gt; oauth_apps(workspace_id, id)`; null for first-party instance clients |
| `instance_client_id` | text | yes |  |  | FK `oauth_instance_clients`; `CHECK (num_nonnulls(oauth_app_id, instance_client_id) = 1)` |
| `audience` | text | no | 'api' |  | `api` or `mcp`; CHECK in (`api`,`mcp`) |
| `params` | jsonb | no |  |  | the validated authorize parameters (redirect_uri, scopes, state, PKCE challenge, `resource`); the consent page shows these and approve cannot change them |
| `session_id` | uuid | yes |  | FK -&gt; `user_sessions`.id | the user session that loaded the consent page (set at first load, then the only session allowed to decide); composite FK `user_sessions(workspace_id, id)` ON DELETE CASCADE |
| `expires_at` | timestamptz | no |  |  | created_at + 10 minutes |
| `consumed_at` | timestamptz | yes |  |  | set on approve or deny; single use |
| `created_at` | timestamptz | no | now() |  |  |
| `code_hash` | bytea | no |  | PK | PK; SHA-256 of the authorization code (the code itself is never stored) |
| `grantor_user_id` | uuid | no |  | FK -&gt; `users`.id | user who approved the consent; FK users |
| `actor` | text | no |  |  | actor type of the grantor (assumed: same value list as `oauth_grants.actor`) |
| `scopes` | text[] | no |  |  | granted scopes |
| `redirect_uri` | text | no |  |  |  |
| `code_challenge` | text | no |  |  | PKCE challenge |
| `code_challenge_method` | text | no | 'S256' |  | CHECK = `S256` |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (request_hash)
- **tenant composite FK**: (workspace_id, oauth_app_id) -> `oauth_apps`(workspace_id, id)
- **FK**: (grantor_user_id) -> `users`(id)
- **FK**: (session_id) -> `user_sessions`(workspace_id, id) ON DELETE CASCADE
- **CHECK** `num_nonnulls(oauth_app_id, instance_client_id) = 1`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | expires_at |  |  | (purge, rows deleted 1 day after expiry by `oauth.purge`) |

- RLS: **tenant** - RLS tenant (the authorize endpoint resolves the client through the SECURITY DEFINER function first)
- Retention: 1 day after expiry.
- Events: `oauth_app.created`, `oauth_app.updated`, `oauth_app.approved`, `oauth_app.suspended`, `oauth_app.secret_rotated`, `oauth_app.revoked`, `oauth_app.deleted`, `oauth_grant.authorized`, `oauth_grant.revoked`
- Permission atoms: `oauth_app.read`, `oauth_app.manage`, `oauth_app.approve`, `oauth_grant.revoke`, `oauth.authorize`, `oauth_policy.require_admin_approval`
- JSONB columns: `params`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `access_requests`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#323-access_requests) (line 1171, section 3.23)

**Purpose.** a user hits a forbidden page and asks for access (`ui/admin-access.md` 5). **Internal members only (D-perm-12, answered Nov 17): customers and guests cannot file** (trigger on `member_type`, service check, UI hides the button; the 403 page of an external member offers "contact your administrator").

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `requester_user_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id | composite FK to `workspace_members(workspace_id, user_id)`; trigger: member_type must be `internal` |
| `resource_type` | text | no |  |  | `team`, `project`, `issue`, `customer`, `page`, `role` |
| `resource_id` | uuid | yes |  |  | target; null for `page`/`role` requests (then `resource_key` used) |
| `resource_key` | text | yes |  |  | route key or role system_key |
| `permission` | text | yes |  |  | the concrete atom that failed (from the 403), validated like `role_permissions.permission` (static atom or concrete dynamic atom) |
| `requested_role_id` | uuid | yes |  |  | role asked for |
| `reason` | text | no |  |  | 1..1000 chars |
| `status` | text | no | 'pending' |  | `pending`, `approved`, `denied`, `canceled`, `expired` |
| `decided_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `decided_at` | timestamptz | yes |  |  |  |
| `decision_note` | text | yes |  |  |  |
| `granted_assignment_id` | uuid | yes |  | FK -&gt; `role_assignments`.id | composite FK to `role_assignments` |
| `granted_expires_at` | timestamptz | yes |  |  |  |
| `expires_at` | timestamptz | no | now() + interval '14 days' |  | pending request auto-expires |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, requester_user_id, resource_type, coalesce(resource_id,'0000...'), coalesce(resource_key,'')) WHERE status='pending'
- **FK**: (decided_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, requester_user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, granted_assignment_id) -> `role_assignments`(workspace_id, id)
- **Polymorphic ref**: (`resource_type`, `resource_id`) -> `teams`, `projects`, `issues`, `customers`, `roles`
- **CHECK** `status IN (...)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, status, created_at DESC, id |  |  | (Inbox/Admin queue) |
|  | workspace_id, requester_user_id, created_at DESC |  |  | (my requests) |
|  | workspace_id, resource_type, resource_id | status='pending' |  | (approver routing: team owners of team X see pending requests) |
|  | expires_at | status='pending' |  |  |
| ix_access_requests_granted_assignment_id | workspace_id, granted_assignment_id | granted_assignment_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (role_assignments) |

- RLS: **tenant** - RLS tenant (service restricts visibility to requester and approvers)
- Retention: decided requests kept 2 years
- Events: `access_request.created`, `access_request.approved`, `access_request.denied`, `access_request.canceled`, `access_request.expired`
- Permission atoms: `access.request.create`, `access.request.read`, `access.request.review`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `elevations`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#324-elevations) (line 1201, section 3.24)

**Purpose.** temporary role grants with reason, auto-revert, admin notification.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `user_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id | composite FK to `workspace_members(workspace_id,user_id)` (internal only, trigger) |
| `role_id` | uuid | no |  | FK -&gt; `roles`.id | composite FK to `roles`; must appear in `security_policy.elevation.eligible` |
| `scope_type` | text | no | 'workspace' |  |  |
| `scope_id` | uuid | yes |  |  |  |
| `reason` | text | no |  |  | required by default (`elevation.require_reason`) |
| `requested_at` | timestamptz | no | now() |  |  |
| `approved_by_id` | uuid | yes |  | FK -&gt; `users`.id | **required before `status='active'`** (D-perm-11: elevation needs admin approval, nobody self-elevates); `CHECK (status NOT IN ('active','ended') OR approved_by_id IS NOT NULL)`; trigger `trg_elevati… |
| `approved_at` | timestamptz | yes |  |  |  |
| `starts_at` | timestamptz | yes |  |  | set when active |
| `expires_at` | timestamptz | no |  |  | `&lt;= starts_at + max_duration_s` (service); `CHECK (expires_at &gt; requested_at)` |
| `ended_at` | timestamptz | yes |  |  |  |
| `ended_reason` | text | yes |  |  | `expired`, `revoked` (early end by the user or an admin; matches `elevation.reverted.cause`) |
| `assignment_id` | uuid | yes |  |  | the `role_assignments` row (source `elevation`) |
| `status` | text | no | 'pending' |  | `pending`, `active`, `ended`, `denied` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, user_id, role_id) WHERE status IN
- **Unique** (workspace_id, user_id, role_id) WHERE status IN ('pending', 'active')
- **FK**: (approved_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, role_id) -> `roles`(workspace_id, id)
- **Polymorphic ref**: (`scope_type`, `scope_id`) (targets not stated)
- **CHECK** `status IN (...)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, status, expires_at | status='active' |  | (expiry job `identity.expire_elevations` every minute; "currently elevated" dashboard) |
|  | workspace_id, user_id, created_at DESC |  |  |  |
|  | workspace_id, status | status='pending' |  | (approval queue) |
| ix_elevations_role_id | workspace_id, role_id |  |  | FK support: parent delete check and the children list of the parent (roles) |

- RLS: **tenant** - RLS tenant
- Retention: 2 years
- Events: `elevation.requested`, `elevation.granted`, `elevation.reverted`, `elevation.denied`
- Permission atoms: `elevation.use`, `elevation.grant`, `elevation.revoke`, `elevation.read`
- Referenced by (1): `role_assignments`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `view_as_sessions`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#325-view_as_sessions) (line 1230, section 3.25)

**Purpose.** audit trail and server-side state for "View as". Token is read-only, carries `act_as` and `view_as_session_id`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `admin_user_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK to `workspace_members` |
| `target_kind` | text | no |  |  | `user`, `role` (role preview: synthetic subject holding that role at workspace scope; customer-mode preview) |
| `target_user_id` | uuid | yes |  | FK -&gt; `users`.id | when `user` |
| `target_role_id` | uuid | yes |  | FK -&gt; `roles`.id | when `role` |
| `target_customer_id` | uuid | yes |  | FK -&gt; `customers`.id | customer-mode preview of a customer role for one customer organisation (F02): composite FK `(workspace_id, customer_id) -&gt; customers(workspace_id, id)` (`05`, deferred-FK migration); allowed only whe… |
| `target_member_type` | text | no |  |  | resolved from target |
| `reason` | text | yes |  |  |  |
| `started_at` | timestamptz | no | now() |  |  |
| `expires_at` | timestamptz | no |  |  | `&lt;= started_at + view_as.max_ttl_s` |
| `ended_at` | timestamptz | yes |  |  |  |
| `blocked_write_count` | int | no | 0 |  | counter of writes rejected (all writes are rejected) |
| `jti` | text | no |  | UK | token id, unique |
| `ip` | inet | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (jti)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, target_customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, target_role_id) -> `roles`(workspace_id, id)
- **FK**: (target_user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, admin_user_id) -> `workspace_members`(workspace_id, id)
- **CHECK** `(target_kind='user' AND target_user_id IS NOT NULL AND target_role_id IS NULL) OR (target_kind='role' AND target_role_id IS NOT NULL AND target_user_id IS NULL)`
- **CHECK** `target_customer_id IS NULL OR target_kind = 'role'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, admin_user_id, started_at DESC |  |  |  |
|  | workspace_id, target_user_id, started_at DESC | target_user_id IS NOT NULL |  | (audit "who viewed as this user") |
|  | expires_at | ended_at IS NULL |  |  |
| ix_view_as_sessions_target_customer_id | workspace_id, target_customer_id | target_customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |
| ix_view_as_sessions_target_role_id | workspace_id, target_role_id | target_role_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (roles) |

- RLS: **tenant** - RLS tenant
- Retention: 1 year (anchored via audit hash chain in `06`)
- Events: `view_as.started`, `view_as.ended`
- Permission atoms: `view_as.use`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `access_reviews`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#326-access_reviews) (line 1258, section 3.26)

**Purpose.** periodic access review report and reviewer sign-off.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `status` | text | no | 'generated' |  | `generating`, `generated`, `signed_off`, `canceled` |
| `trigger` | text | no | 'scheduled' |  | `scheduled`, `manual` |
| `period_start` | timestamptz | no |  |  |  |
| `period_end` | timestamptz | no |  |  |  |
| `summary` | jsonb | no | '{}' |  | v1 `{"v":1,"users_by_role":{...},"inactive_users":n,"guests_expiring":n,"active_elevations":n,"scoped_overrides":n,"admins":n}` |
| `report_file_id` | uuid | yes |  |  | CSV in `02 files`/S3 |
| `reviewer_user_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `signed_off_at` | timestamptz | yes |  |  |  |
| `reviewer_note` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **FK**: (reviewer_user_id) -> `users`(id)
- **CHECK** `status IN (...)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, created_at DESC, id |  |  |  |

- RLS: **tenant** - RLS tenant
- Retention: 7 years configurable via `06 retention_policies` (default 2 years)
- Events: `access_review.generated`, `access_review.signed_off`
- Permission atoms: `access_review.read`, `access_review.manage`, `access_review.export`
- JSONB columns: `summary`
- Referenced by (1): `access_review_items`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `access_review_items`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#3261-access_review_items-f02-32-accepted) (line 1282, section 3.26.1)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `review_id` | uuid | no |  | FK -&gt; `access_reviews`.id | composite FK `(workspace_id, review_id) -&gt; access_reviews(workspace_id, id)` ON DELETE CASCADE |
| `kind` | text | no |  |  | `member`, `inactive_user`, `guest_expiring`, `elevation_active`, `scoped_override`, `admin_or_owner`, `external_no_expiry`, `stale_invitation`, `assignment_expiring` |
| `user_id` | uuid | yes |  | FK -&gt; `users`.id | subject user (user reference, 11.3) |
| `role_id` | uuid | yes |  | FK -&gt; `roles`.id | composite FK to `roles` |
| `ref_id` | uuid | yes |  |  | assignment, override, elevation or invitation id (polymorphic by `kind`, no FK) |
| `detail` | jsonb | no |  |  | v1 `{"v":1,"role":..,"last_active_at":..,"scope":{"type","id","name"},"expires_at":..,"days_inactive":n}`; no secrets |
| `decision` | text | yes |  |  | `keep`, `revoke`, `flag` |
| `decided_by_id` | uuid | yes |  | FK -&gt; `users`.id | user reference |
| `decided_at` | timestamptz | yes |  |  |  |
| `decision_note` | text | yes |  |  | &lt;= 500 |
| `applied_at` | timestamptz | yes |  |  | set when a `revoke` decision was executed (D-F02-10 a: immediate, audited) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **FK**: (decided_by_id) -> `users`(id)
- **FK**: (user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, review_id) -> `access_reviews`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, role_id) -> `roles`(workspace_id, id)
- **CHECK** `kind IN (...)`
- **CHECK** `decision IS NULL OR decision IN ('keep','revoke','flag')`
- **CHECK** `(decision IS NULL) = (decided_at IS NULL)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, review_id, kind, id |  |  |  |
|  | workspace_id, review_id | decision IS NULL |  | (sign-off blocker count) |
| ix_access_review_items_role_id | workspace_id, role_id | role_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (roles) |

- RLS: **tenant** - RLS tenant
- Events: `access_review.item_decided`
- JSONB columns: `detail`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `issue_shares`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#327-issue_shares-r1-owned-here-complete) (line 1304, section 3.27)

**Purpose.** explicit extra visibility of one issue for **external parties**: a guest user, an individual customer-type user, or a whole customer organisation.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | composite FK `(workspace_id, issue_id) -&gt; issues(workspace_id, id)` ON DELETE CASCADE (deferred-FK migration; `02` provides `unique(workspace_id, id)`) |
| `user_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | grantee user: composite FK `(workspace_id, user_id) -&gt; workspace_members(workspace_id, user_id)`; membership must be `guest` or `customer` type (trigger `trg_share_grantee_external`) |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | grantee organisation (every active customer member with that `workspace_members.customer_id` sees the issue): composite FK `(workspace_id, customer_id) -&gt; customers(workspace_id, id)` (`05`) |
| `level` | text | no | 'view' |  | `view`; `comment` (may post `external` comments); `edit` (may edit `customer_editable` fields). Evaluated as an access-level clamp on top of the grantee's role (catalogue 1.5 step 4) |
| `expires_at` | timestamptz | yes |  |  | null = never; for a guest user defaults to the member's `expires_at` and may not exceed it (service) |
| `note` | text | yes |  |  | optional message shown in the share notification, &lt;= 500 chars |
| `created_by_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK to `workspace_members` |
| `revoked_at` | timestamptz | yes |  |  | revoked rows are kept for audit and ignored by every predicate |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (issue_id, user_id) WHERE user_id IS NOT NULL AND revoked_at IS NULL
- **Unique** (issue_id, customer_id) WHERE customer_id IS NOT NULL AND revoked_at IS NULL
- **FK**: (revoked_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, created_by_id) -> `workspace_members`(workspace_id, id)
- **CHECK** `num_nonnulls(user_id, customer_id) = 1`
- **CHECK** `level IN ('view','comment','edit')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_issue_shares_customer_id | workspace_id, customer_id | customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |
| ix_issue_shares_user_id | workspace_id, user_id | user_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_members) |

- RLS: **tenant** - RLS: tenant policy only (read inside predicates and by internal share dialogs)
- Retention: kept; revoked/expired rows purged 1 year after revocation/expiry (`identity.shares` retention key)
- Events: `issue_share.created`, `issue_share.updated`, `issue_share.revoked`, `issue_share.expired`
- Permission atoms: `issue.share.guest`, `issue.share.customer`, `issue.read`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `instance_admins`

domain `identity-access` · scope **instance** · tags: `instance-level`  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#328-instance-super-admin-instance_admins-instance_auth_realms-p016) (line 1346, section 3.28)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `user_id` | uuid | no |  | PK, FK -&gt; `users`.id | PK, FK `users.id`; must be `kind='human'`, `status='active'` |
| `granted_by_id` | uuid | yes |  | FK -&gt; `users`.id | null for the bootstrap admin created from deploy config (`DRAQEN_INSTANCE_ADMINS` first-run seed) |
| `granted_at` | timestamptz | no | now() |  |  |
| `revoked_at` | timestamptz | yes |  |  |  |
| `mfa_required` | boolean | no | true |  | cannot be set false when the realm provider is not SSO with an MFA claim; `CHECK (mfa_required)` in production profile |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `user_id`
- **FK**: (granted_by_id) -> `users`(id)
- **FK**: (user_id) -> `users`(id)

- RLS: **none** - RLS: not tenant-readable (no `draqen_app` grant); table is reachable only by roles `draqen_instance` and `draqen_auth`
- Referenced by (1): `instance_operator_scopes`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `instance_auth_realms`

domain `identity-access` · scope **instance** · tags: `instance-level`  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#328-instance-super-admin-instance_admins-instance_auth_realms-p016) (line 1358, section 3.28)

**Purpose.** **Columns of `instance_auth_realms`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `name` | text | no |  |  |  |
| `provider` | text | no |  |  | CHECK in (`firebase`,`oidc`,`saml`) |
| `issuer` | text | no |  |  | (nullability assumed) |
| `audience` | text | no |  |  | (nullability assumed) |
| `config` | jsonb | no | '{}' |  | provider configuration (type assumed jsonb; same shape as `auth_realms.config`) |
| `secret_enc` | bytea | yes |  |  | encrypted client secret (type assumed bytea) |
| `allowed_email_domains` | text[] | no | '{}' |  | (type and default assumed) |
| `require_email_verified` | boolean | no | true |  | (default assumed) |
| `is_enabled` | boolean | no | true |  | (default assumed) |
| `created_at` | timestamptz | no | now() |  | standard column (assumed: not stated in the prose) |
| `updated_at` | timestamptz | no | now() |  | standard column, trigger (assumed: not stated in the prose) |

- **PK** (documented): `id`

- RLS: **none** - RLS: none (instance-level; reachable by `draqen_auth` and `draqen_instance` only).
- JSONB columns: `config`
- Referenced by (2): `auth_challenges`, `instance_sessions`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `instance_sessions`

domain `identity-access` · scope **instance** · tags: `instance-level`  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#328-instance-super-admin-instance_admins-instance_auth_realms-p016) (line 1360, section 3.28)

**Purpose.** **Columns of `instance_sessions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | FK `users(id)`; must be an active `instance_admins` row |
| `realm_id` | uuid | no |  | FK -&gt; `instance_auth_realms`.id | FK `instance_auth_realms(id)` |
| `session_key` | bytea | no |  | UK | unique |
| `ip` | inet | yes |  |  | (nullability assumed) |
| `user_agent` | text | yes |  |  | (nullability assumed) |
| `auth_time` | timestamptz | no |  |  |  |
| `expires_at` | timestamptz | no |  |  | &lt;= auth_time + 8 h |
| `absolute_expires_at` | timestamptz | no |  |  | &lt;= auth_time + 24 h |
| `revoked_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (session_key)
- **FK**: (user_id) -> `users`(id)
- **FK**: (realm_id) -> `instance_auth_realms`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | user_id | revoked_at IS NULL |  |  |
|  | expires_at |  |  | (purge). Reachable only by `draqen_auth` and `draqen_instance` |

- RLS: **tenant** - RLS: tenant policies require `app.workspace_id`, which is never set for instance requests, so a mistaken grant still fails closed. (3) Workspace bootstrap and suspend go through `SECURITY DEFINER` fu…
- Retention: rows kept forever (audit anchor)
- Events: `instance_admin.granted`, `instance_admin.revoked`, `user.disabled`, `workspace.suspended`, `organization.created`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)

### `organization_grants`

domain `identity-access` · scope **tenant**  
Source: [`01-identity-access.md`](../../data-model/01-identity-access.md#p1-organization_grants-and-the-l1c-visibility-extension-d-f10-3) (line 2149)

**Purpose.** in `cross_company` mode company A authorises company B to see A's items at issue, team or project level; company C sees nothing.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  | tenant |
| `grantor_org_id` | uuid | no |  | FK -&gt; `workspace_organizations`.organization_id | composite FK `(workspace_id, grantor_org_id) -&gt; workspace_organizations(workspace_id, organization_id)`; derived from the scope's owning organisation (service), never trusted from the client except f… |
| `grantee_org_id` | uuid | no |  |  | same FK; `CHECK (grantee_org_id &lt;&gt; grantor_org_id)` |
| `scope_type` | text | no |  |  | `issue`, `team`, `project` (CHECK) |
| `scope_id` | uuid | no |  | FK -&gt; `teams`.organization_id | polymorphic; validated by trigger `trg_org_grant_scope` (row exists in the workspace and its owning organisation = `grantor_org_id`: issue -&gt; `teams.organization_id` of its team, team -&gt; `teams.organ… |
| `level` | text | no | 'view' |  | `view`, `comment` (CHECK); effective permission = grantee role atoms AND level ceiling (F02 RULE-70) |
| `expires_at` | timestamptz | no | now() + interval '90 days' |  | no never-expiring grant at launch; `CHECK (expires_at &lt;= created_at + interval '365 days')`; ceilings come from settings `organizations.grants.default_expiry_days` / `max_expiry_days` (03) |
| `granted_by_id` | uuid | no |  | FK -&gt; `users`.id? | `users.id` (actor of the create) |
| `note` | text | yes |  |  | &lt;= 500 chars; hidden from the grantee organisation's non-admins |
| `revoked_at` | timestamptz | yes |  |  | soft marker so history stays queryable; F02 `DELETE` sets it (and the row leaves every partial index) |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, grantor_org_id, grantee_org_id, scope_type, scope_id) WHERE revoked_at IS NULL
- **tenant composite FK**: (workspace_id, grantor_org_id) -> `workspace_organizations`(workspace_id, organization_id)
- **FK**: (scope_id) -> `teams`(organization_id)
- **FK (inferred)**: (granted_by_id) -> `users`(id)
- **FK (inferred)**: (revoked_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, grantee_org_id | revoked_at IS NULL |  | (authz snapshot load: what is shared with me) |
|  | workspace_id, grantor_org_id | revoked_at IS NULL |  | (outgoing list, "Shared by us") |
|  | workspace_id, scope_type, scope_id | revoked_at IS NULL |  | (revoke hooks on delete/move of the scope) |
|  | expires_at | revoked_at IS NULL |  | (expiry job) |
| ix_organization_grants_scope_id | workspace_id, scope_id |  |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant** - RLS: tenant policy
- Events: `organization_grant.created`, `organization_grant.updated`, `organization_grant.revoked`, `organization_grant.expired`
- Permission atoms: `org.grant.manage`, `organization.read`
- Diagram: [Apps, API keys, OAuth, access tools, shares, instance admin](../er/01-identity-access-apps-access-tools.md)
