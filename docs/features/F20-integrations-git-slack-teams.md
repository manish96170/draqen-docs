# F20 Integrations: provider framework, Git, Slack, Microsoft Teams

Status: draft (v2 conventions). Phase 2-3, priority P1. Stream 9 (automation and integrations) plus UI stream for admin pages and issue-detail panels.
Related: `features/F29-code-reviews.md` (review parts of Git: PR mirror, Reviews list, diff review), `ui/admin-integrations.md` (sections 1-3, 7), ADR-004 (queue), ADR-008, ADR-010, ADR-012, `data-model/06-automation-integrations-platform.md` sections 5-7, `data-model/03` (gate `pr_merged`), `data-model/05` (`intake_sources`), `catalogs/events.md` 3.19, `catalogs/addenda/F20-events.md`.
Depends on: F18 (rules engine), S1 (security levels), identity (01), issues core (02), notifications (06 section 8), service desk intake (05). Blocks: F-email (reuses framework), F-sync (reuses vault and health).

## 1. Summary and scope

**ITSM boundary note (Owner-approved, Dec 4 2026, CAP-ITSM-1).** The Slack intake channel (RULE-27) can create issues from messages for internal or external audiences; it is the closest specified item to the Linear Asks equivalent (internal workplace and IT requests, a distinct concept from external customer tickets). Not specified in this feature (Missing specification): private-request (direct message) intake, request templates in Slack and Asks-style custom fields, and connections to external on-call providers (PagerDuty, OpsGenie, Rootly, incident.io) to drive triage responsibility rotation (F09). No unit id exists for them. Separate native ITSM modules and an enterprise on-call or alerting platform are an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026).

**In scope (launch):**
1. **Provider adapter framework**: registry, `Adapter` interfaces, envelope-encrypted credentials (`integrations.config_enc`), rotation (webhook secrets with overlap, tokens, KEK rewrap), health state machine, SSRF-safe outbound HTTP, inbound event edge (verify, dedupe, enqueue).
2. **Git**: GitHub (cloud + Enterprise Server), GitLab (cloud + self-managed), Bitbucket (cloud + Server/Data Center). OAuth app per workspace or access token; custom CA; webhook auto-register or manual URL+secret; signature verification; repo links to teams; branch naming; issue key linking; PR/MR + checks state; create branch from issue; status mapping (generated `git_mapping` rules); `pr_merged` gate data.
3. **Slack and Microsoft Teams**: OAuth install, channel pickers, test message; channel notifications; create issue from message; link unfurl; slash commands (Slack) / bot commands and message extension (Teams); thread sync (external comments only by default); DMs; Slack intake channel; interactive actions; **channel routing** with text conditions (ALL/ANY) compiled to F18 rules; internal vs external channel safety; Slack Connect flags; per-user account linking.
4. **Admin UI** for all of the above plus issue-detail panels (Git links, create branch, chat threads).

**Out of scope:** create PR/MR from Draqen (deferred, `ui/admin-integrations.md` 8); email (own feature); outgoing webhooks, API keys, Applications, MCP (other features); Jira/Linear sync (reuses vault/health only); GitHub App installation flow (`app_install`) and Teams channel-watching intake (D-F20-3, D-F20-8); Git blame/diff browsing and in-app code review (Reviews list, PR page, diff viewer, merge, AI guides: **F29**, which consumes F20's adapters, vault, webhook edge and `git_links`; F20 only adds the sink hook of F29 R1/R2 and the webhook events `review_comment`, `issue_comment`, `merge_queue`); syncing attachments over chat.

Launch scope = everything in "in scope" except items marked "post-launch" in section 14 defaults.

## 2. Dependencies

### 2.1 Consumed

| From | Interface | Assumption |
|---|---|---|
| identity (01) | `authz.Can(ctx, actor, atom, resource) (bool, error)`; `identity.CreateStub(ws, email, name, customerID *uuid) (userID, error)`; `identity.MemberByUser(ws, userID)` | atoms enforced in every handler; stubs for Slack intake requesters |
| F04 issues | `issues.Service.Create(ctx, actor, CreateInput, WriteOptions) (*Issue, CreateResult, error)`; `issues.Service.Patch(ctx, actor, ref, PatchInput, WriteOptions{ExpectedVersion}) (*Issue, error)`; `keys.Resolve(ctx, tx, ref string) (IssueRef, error)`; comments: F05 `comments.Service.Create(ctx, actor, issueID, CreateInput)` (`CreateInput.Source in {slack,teams}`, `OriginTag`: request F05-U27); plain-text columns `title_text`, `description_text`; `issues.Visibility` | `Create`/`Update` run gates in tx and return `gate_failed`; `CommentInput.Source in {slack,teams}`, `OriginTag` supported (`issue_events.origin_tag`) |
| workflow (03) | `gates.Registry` knows type `pr_merged`; gate evaluator calls `provide.GitLinkReader` (2.2) | gate config `{min_merged_links, link_kinds, providers, all_must_be_merged}` |
| rules engine (F18) | `rules.Managed.Upsert(ctx, ManagedSpec) (ruleID uuid, error)`, `rules.Managed.Delete(ctx, ruleID)`; `rules.Conditions.Register("text_match", TextMatchEvaluator)`; `rules.Actions.Register("notify_chat", ChatActionHandler)`; trigger `git_pr_event` with filter `pr_event`; actor type `integration` | `ManagedSpec{Kind: "channel_route"\|"git_mapping", ManagedByType, ManagedByID, Name, Trigger, Scope, Conditions, Actions, RunAs, Enabled}`; generated rules are read-only in the editor. Request to F18 recorded in D-F20-6 |
| service desk (05) | `intake_sources` rows of `kind='slack'` with `config {channel_ids, trigger, reaction, reply_in_thread, post_external_comments_only}` | F20 owns the Slack listener; 05 owns the CRUD |
| notifications (06 s8) | dispatcher `notify-slack` / `notify-teams` call `chat.Sender` (2.2) | prefs, quiet hours, digests decided by notifications |
| platform (06) | `jobs.Enqueue(ctx, kind, payload, opts)`; `outbox.Write(tx, event)`; `idempotency.Claim(ctx, scope, key, ttl)`; `ratelimit.Take(ctx, key, n, per)`; `entitlements.Check(ctx, ws, key)`; `audit` via outbox events | job kinds registered in section 8.7 |
| S1 | `issues.security_level_id` on event ctx (`payload.ctx.security_level_id`); `channel_route_targets.bound_security_level_ids` | suppression rule S-11 |
| storage | KMS client `kms.GenerateDataKey/Decrypt` (on-prem `local:` KEK) | per ADR-005 |

### 2.2 Provided (Go, package paths under `internal/integrations`)

```go
// adapter/adapter.go
type Type string // "github","gitlab","bitbucket","slack","teams","salesforce","hubspot" (CRM types added by D-F14-5)
type Conn struct {            // decrypted, request-scoped; never logged (String() redacts)
    Integration Integration   // row incl. Config (non-secret), BaseURL, CAPEM
    Secrets     Secrets       // AccessToken, RefreshToken, ClientID, ClientSecret, WebhookSecret, PrevWebhookSecret, SigningSecret
}
type HealthResult struct { OK bool; Code string; Detail string; Latency time.Duration; Retryable bool; NeedsReauth bool }
type Adapter interface {
    Type() Type
    Descriptor() Descriptor // auth methods, entitlement, required scopes, capabilities
    ValidateConfig(cfg json.RawMessage) error
    Health(ctx context.Context, c Conn) HealthResult
    RefreshToken(ctx context.Context, c Conn) (Secrets, error) // ErrNotRefreshable for PATs
    Revoke(ctx context.Context, c Conn) error                   // best effort on disconnect
}
type Registry interface { Register(Adapter); For(Type) (Adapter, bool); All() []Adapter }

// crm/adapter.go (F20 provides the type; F14 implements salesforce and hubspot, D-F14-5)
type CRMAdapter interface {
    Adapter
    Authorize(ctx context.Context, c Conn, state string) (authURL string, err error) // OAuth code + PKCE
    Exchange(ctx context.Context, c Conn, code, verifier string) (Secrets, error)
    Limits(ctx context.Context, c Conn) (RateInfo, error) // remaining quota for the budget wrapper
}
// Pull/Push of customer data are F14's crm.Connector, which wraps a CRMAdapter; the framework gives CRM adapters the vault, safehttp, health state machine and oauthstate unchanged.

// git/adapter.go
type GitAdapter interface {
    Adapter
    AuthorizeURL(c Conn, state, redirect string, pkce PKCE) string
    ExchangeCode(ctx context.Context, c Conn, code, redirect string, pkce PKCE) (Secrets, Account, error)
    VerifyWebhook(h http.Header, body []byte, c Conn) (Delivery, error)      // constant-time; ErrBadSignature
    Parse(d Delivery, body []byte) ([]GitEvent, error)                         // normalised, 0..n events
    ListRepos(ctx context.Context, c Conn, q RepoQuery) (RepoPage, error)
    GetRepo(ctx context.Context, c Conn, id string) (Repo, error)
    RegisterHook(ctx context.Context, c Conn, repo Repo, url string, secret []byte) (hookID string, err error)
    CheckHook(ctx context.Context, c Conn, repo Repo, hookID string) (HookState, error)
    RemoveHook(ctx context.Context, c Conn, repo Repo, hookID string) error
    CreateBranch(ctx context.Context, c Conn, repo Repo, name, from string) (Branch, error) // ErrBranchExists returns existing
    GetPR(ctx context.Context, c Conn, repo Repo, number string) (PR, error)
    ChecksForPR(ctx context.Context, c Conn, repo Repo, pr PR) (Checks, error) // used by poll fallback and backfill
}
type GitEvent struct {
    Kind        string // push|pr_opened|pr_draft_opened|pr_ready_for_review|pr_updated|pr_review|pr_merged|pr_closed|pr_reopened|checks
    DeliveryID  string; OccurredAt time.Time; RepoProviderID string
    PR          *PR; Commits []Commit; Branch string; Review *Review; Checks *Checks
}

// chat/adapter.go
type ChatAdapter interface {
    Adapter
    InstallURL(c Conn, state string) string
    ExchangeInstall(ctx context.Context, c Conn, code string) (Secrets, Workspace, error)
    VerifyRequest(h http.Header, body []byte, c Conn, now time.Time) error   // Slack v0 signature +-5 min; Teams Bot Framework JWT
    ParseEvent(kind EdgeKind, h http.Header, body []byte) (ChatEvent, error)  // events | commands | interactions
    ListChannels(ctx context.Context, c Conn, q ChannelQuery) (ChannelPage, error)
    ChannelInfo(ctx context.Context, c Conn, channelID string) (ChannelInfo, error) // Audience hints: Shared, ExtShared, MemberTypes
    Post(ctx context.Context, c Conn, m OutMessage) (MessageRef, error)       // OutMessage.Card is provider-neutral Card
    Update(ctx context.Context, c Conn, ref MessageRef, m OutMessage) error
    Delete(ctx context.Context, c Conn, ref MessageRef) error
    OpenDM(ctx context.Context, c Conn, externalUserID string) (channelID string, err error)
    OpenModal(ctx context.Context, c Conn, triggerID string, m Modal) error
    Unfurl(ctx context.Context, c Conn, ev LinkSharedEvent, cards map[string]Card) error
    Respond(ctx context.Context, c Conn, responseURL string, m OutMessage) error // ephemeral replies
    Render(card Card) json.RawMessage // Block Kit / Adaptive Card
}

// provided to other modules
type GitLinkReader interface { // gate pr_merged, list filter "has PR"
    MergedPRs(ctx context.Context, ws, issueID uuid.UUID, providers []string) ([]GitLinkRef, error)
    OpenPRCount(ctx context.Context, ws, issueID uuid.UUID) (int, error)
}
type Sender interface { // used by notifications dispatcher
    Send(ctx context.Context, r SendRequest) (SendResult, error) // SendRequest{WorkspaceID, UserID, Provider, Card, DedupeKey}; ErrNoLinkedAccount, ErrIntegrationDown
}
type KeyLinker interface { // used by importer/sync if they want parity
    Extract(text string, keys KeySet, shorthand bool) []string
}
```

REST: section 4. Store entities for the UI sync store (section 9.2): `integration`, `git_link` (issue-scoped), `chat_thread_link` (issue-scoped), `channel_route`.

## 3. Data

All tables are defined in `data-model/06` (sections cited). F20 adds **no columns to other domains' tables**; requests to 06:

| # | Request | Owner | Reason |
|---|---|---|---|
| Q1 | `integrations.secret_expires_at timestamptz NULL`, index `(secret_expires_at) WHERE secret_expires_at IS NOT NULL AND deleted_at IS NULL` | 06 s5.1 | expiry warning job without decrypting every row; value copied from `config_enc.expires_at` on write |
| Q2 | `git_status_mappings.require_all_merged boolean NOT NULL DEFAULT true` | 06 s6.2 | `pr_merged` mapping fires only when the issue has no other open/draft PR |
| Q3 | new table `chat_thread_messages` (below) | 06 s6.4 sibling | message id <-> comment id map for edit, delete and echo suppression |
| Q4 | new table `chat_conversation_refs` (below) | 06 s6.4 sibling | Teams proactive messaging needs `serviceUrl` and conversation id per channel/user |
| Q5 | `git_repo_links.last_pr_poll_at timestamptz NULL` | 06 s6.1 | Bitbucket Server checks poll fallback cursor |
| Q6 | `04/08 keyboard`: shortcut `Mod+Shift+.` "Copy git branch name" (issue scope) | `08-keyboard-shortcuts.md` | Linear-compatible; no conflict found |
| Q7 | F18 items in D-F20-6 | F18 | rule hooks |
| Q8 | `chat_thread_links.allow_external_replies boolean NOT NULL DEFAULT false` | 06 s6.4 | RULE-24 `#customer`/`#external` tag needs a per-link switch (D-F20-2 answered) |
| Q9 | settings registry (03): `integrations.custom_chat_apps` (bool, scope instance, default false; on-prem deployments set true) and `integrations.chat.allow_external_replies_default` (bool, workspace, default false) | 03 | custom Slack/Teams app per workspace (D-F20-1 answered) and default for new links |

```sql
-- chat_thread_messages (RLS-STD, tenant FK like all 06 tables)
CREATE TABLE chat_thread_messages (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL, thread_link_id uuid NOT NULL,   -- composite FK chat_thread_links ON DELETE CASCADE
  message_id text NOT NULL,           -- Slack ts / Teams message id
  comment_id uuid NULL,               -- composite FK comments(workspace_id,id) ON DELETE SET NULL
  direction text NOT NULL CHECK (direction IN ('out','in')),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, id),
  UNIQUE (thread_link_id, message_id));
CREATE INDEX ix_ctm_comment ON chat_thread_messages (workspace_id, comment_id) WHERE comment_id IS NOT NULL;

-- chat_conversation_refs (Teams)
CREATE TABLE chat_conversation_refs (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL, integration_id uuid NOT NULL,   -- composite FK integrations
  kind text NOT NULL CHECK (kind IN ('channel','personal')),
  channel_id text NULL, external_user_id text NULL, conversation_id text NOT NULL,
  service_url text NOT NULL CHECK (service_url ~ '^https://'), tenant_id text NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, id),
  UNIQUE (integration_id, conversation_id));
CREATE INDEX ix_ccr_channel ON chat_conversation_refs (integration_id, channel_id) WHERE channel_id IS NOT NULL;
CREATE INDEX ix_ccr_user ON chat_conversation_refs (integration_id, external_user_id) WHERE external_user_id IS NOT NULL;
```
Tables used (not owned): `integrations` (06 5.1), `user_integration_accounts` (5.2), `integration_event_receipts` (5.3), `git_repo_links` (6.1), `git_status_mappings` (6.2), `git_links` (6.3), `chat_thread_links` (6.4), `channel_routes` (7.1), `channel_route_targets` (7.2), `channel_route_posts` (7.3), `rules` (3.1), `intake_sources` (05 6.2), `idempotency_keys`, `jobs`, `outbox`.

Indexes F20 relies on are all already in 06 (6.1 `(integration_id, provider_repo_id)` for event routing; 6.3 `(integration_id, repo_full_name, kind, external_id)` for upsert and `(workspace_id, issue_id) WHERE kind='pr' AND state='merged'` for the gate; 7.3 PK). Additional index requested: `chat_thread_links (workspace_id, integration_id, channel_id)` for channel-deleted cleanup.

**Migration order:** 06 base tables exist -> Q1, Q2, Q5 `ALTER`s -> Q3, Q4 tables -> seed `gate_types.pr_merged` (06 already) -> Software blueprint seeds `git_status_mappings` (already in 06). No backfill.

## 4. API contract

Conventions: `12-api-conventions.md` (problem+json, keyset pagination `first/after`, `Idempotency-Key`, `expected_version` on PATCH). Rate-limit cost: 1 per call unless noted (`x-rate-cost`). Edge endpoints (`/events`, `/commands`, `/interactions`) are unauthenticated at bearer level: authenticated by provider signature, not rate-limited per user, limited per integration (600/min) and capped at 5 MB body (D-F20-7).

Semantics not expressible in OpenAPI:
- `POST /v1/integrations/{type}/connect`: `type` in `git|slack|teams`. `auth_method=token` validates immediately (`201`, `status` connected or `422 integration_auth_failed`). `auth_method=oauth` returns `202` with `authorize_url`; the integration row is created `not_setup` and becomes `connected` on callback. Plan limit `integrations.max_count` -> `402 entitlement_required` (`feature: integrations.max_count`).
- Secrets are never returned. `webhook` block (`url`, `secret`) is returned **once** on connect (manual mode) and on rotate with `regenerate_webhook_secret=true`.
- `DELETE /v1/integrations/{id}`: soft delete, secrets nulled in the same tx, webhooks removed best effort (`Revoke`), routes targeting it become `pause_reason='broken_reference'`, repo links `is_active=false`.
- Gate failure never appears on these endpoints except `POST /v1/issues/{id}/chat-actions` (returns `422 gate_failed` as per C17).

```yaml
# contract/integrations.yaml  (OpenAPI 3.1 fragment, F20)
openapi: 3.1.0
info: {title: Draqen integrations (F20), version: "1.0"}
paths:
  /v1/integrations:
    get:
      operationId: listIntegrations
      summary: Overview cards (git, slack, teams, email, sync)
      x-permission: integration.read
      x-entitlement: core
      parameters:
        - {name: type, in: query, schema: {type: string, enum: [github, gitlab, bitbucket, slack, teams, salesforce, hubspot, email_sender, email_inbound, linear, jira_cloud, jira_server]}}
        - {name: status, in: query, schema: {type: string, enum: [not_setup, connected, degraded, error, needs_reauth, disabled]}}
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/IntegrationPage"}}}}
        "403": {$ref: "#/components/responses/Problem"}
  /v1/integrations/{type}/connect:
    post:
      operationId: connectIntegration
      x-permission: "integration.git.manage | integration.slack.manage | integration.teams.manage (by type)"
      x-entitlement: "integrations_git | chat_integrations; limit integrations.max_count"
      x-audit: security
      parameters:
        - {name: type, in: path, required: true, schema: {type: string, enum: [git, slack, teams]}}
        - {$ref: "#/components/parameters/IdempotencyKey"}
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: "#/components/schemas/ConnectRequest"}}}
      responses:
        "201": {description: connected (token auth), content: {application/json: {schema: {$ref: "#/components/schemas/ConnectResult"}}}}
        "202": {description: oauth started, content: {application/json: {schema: {$ref: "#/components/schemas/ConnectResult"}}}}
        "402": {$ref: "#/components/responses/Problem"}
        "422": {description: "validation_failed | integration_auth_failed | integration_host_blocked | integration_tls_failed", content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
  /v1/integrations/{type}/oauth/callback:
    get:
      operationId: integrationOAuthCallback
      summary: Provider redirect target; validates state, stores tokens, redirects (302) to the admin page
      security: []
      parameters:
        - {name: type, in: path, required: true, schema: {type: string, enum: [git, slack, teams]}}
        - {name: code, in: query, schema: {type: string}}
        - {name: state, in: query, required: true, schema: {type: string}}
        - {name: error, in: query, schema: {type: string}}
      responses:
        "302": {description: redirect to /admin/integrations/{id}?connected=1 or ?error=code}
  /v1/integrations/{id}:
    parameters: [{$ref: "#/components/parameters/IntegrationId"}]
    get:
      operationId: getIntegration
      x-permission: integration.read
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/Integration"}}}}
        "404": {$ref: "#/components/responses/Problem"}
    patch:
      operationId: updateIntegration
      summary: Edit name, scope, non-secret config, status mapping defaults. Secrets only via /rotate.
      x-permission: integration.*.manage (by type)
      x-audit: security
      parameters: [{$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: "#/components/schemas/IntegrationPatch"}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/Integration"}}}}
        "409": {description: conflict (expected_version), content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
        "422": {$ref: "#/components/responses/Problem"}
    delete:
      operationId: disconnectIntegration
      x-permission: integration.credentials.rotate
      x-audit: security
      responses:
        "204": {description: disconnected}
        "404": {$ref: "#/components/responses/Problem"}
  /v1/integrations/{id}/test:
    post:
      operationId: testIntegration
      summary: Run Health now (git: GET account; chat: auth.test). Optional chat test message.
      x-permission: integration.*.manage (by type)
      x-rate-cost: 5
      parameters: [{$ref: "#/components/parameters/IntegrationId"}]
      requestBody:
        content: {application/json: {schema: {type: object, properties: {channel_id: {type: string}, send_message: {type: boolean, default: false}}}}}
      responses:
        "200": {description: result, content: {application/json: {schema: {$ref: "#/components/schemas/TestResult"}}}}
  /v1/integrations/{id}/rotate:
    post:
      operationId: rotateIntegrationCredentials
      x-permission: integration.credentials.rotate
      x-audit: security
      parameters: [{$ref: "#/components/parameters/IntegrationId"}, {$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: "#/components/schemas/RotateRequest"}}}
      responses:
        "200": {description: rotated; webhook secret revealed once when regenerated, content: {application/json: {schema: {$ref: "#/components/schemas/RotateResult"}}}}
        "202": {description: reauthorization needed, content: {application/json: {schema: {$ref: "#/components/schemas/ConnectResult"}}}}
  /v1/integrations/{id}/repositories:
    get:
      operationId: listProviderRepositories
      summary: Repositories the connection can see (live provider call, 60 s cache)
      x-permission: integration.git.manage
      x-rate-cost: 5
      parameters:
        - {$ref: "#/components/parameters/IntegrationId"}
        - {name: q, in: query, schema: {type: string, maxLength: 100}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ProviderRepoPage"}}}}
  /v1/integrations/{id}/channels:
    get:
      operationId: listProviderChannels
      summary: Slack channels / Teams channels for pickers (public by default; private only with slack.private_channels entitlement)
      x-permission: "integration.slack.manage | integration.teams.manage | channel_route.manage"
      x-rate-cost: 5
      parameters:
        - {$ref: "#/components/parameters/IntegrationId"}
        - {name: q, in: query, schema: {type: string, maxLength: 100}}
        - {name: team_provider_id, in: query, description: Teams team id, schema: {type: string}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ChannelPage"}}}}
  /v1/git/repo-links:
    get:
      operationId: listRepoLinks
      x-permission: integration.read
      parameters:
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {name: integration_id, in: query, schema: {type: string, format: uuid}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/RepoLinkPage"}}}}
    post:
      operationId: linkRepo
      summary: Link a provider repo to a team; auto-registers the webhook when webhook_mode=auto
      x-permission: team.settings.git.edit
      x-entitlement: integrations_git
      x-audit: log
      parameters: [{$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: "#/components/schemas/RepoLinkCreate"}}}
      responses:
        "201": {description: linked, content: {application/json: {schema: {$ref: "#/components/schemas/RepoLink"}}}}
        "409": {description: repo already linked to this team}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/git/repo-links/{id}:
    parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      operationId: updateRepoLink
      x-permission: team.settings.git.edit
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: "#/components/schemas/RepoLinkPatch"}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/RepoLink"}}}}
        "409": {description: conflict}
    delete:
      operationId: unlinkRepo
      summary: Soft unlink (is_active=false), removes provider hook if Draqen registered it. Existing git_links are kept.
      x-permission: team.settings.git.edit
      responses:
        "204": {description: unlinked}
  /v1/git/repo-links/{id}/hook/verify:
    post:
      operationId: verifyRepoHook
      x-permission: team.settings.git.edit
      x-rate-cost: 5
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "200": {description: state, content: {application/json: {schema: {type: object, required: [hook_status], properties: {hook_status: {type: string, enum: [ok, missing, invalid_signature, unknown]}, detail: {type: string}}}}}}
  /v1/teams/{team_id}/git/status-mappings:
    parameters: [{name: team_id, in: path, required: true, schema: {type: string, format: uuid}}]
    get:
      operationId: listGitStatusMappings
      x-permission: team.settings.read
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: "#/components/schemas/GitStatusMapping"}}}}}}}
    put:
      operationId: replaceGitStatusMappings
      summary: Replace the team's mapping set atomically; regenerates managed rules. respect_gates=false needs gate.manage.
      x-permission: team.settings.git.edit
      x-audit: log
      parameters: [{$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [mappings], properties: {expected_version: {type: integer}, mappings: {type: array, maxItems: 40, items: {$ref: "#/components/schemas/GitStatusMappingInput"}}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: "#/components/schemas/GitStatusMapping"}}}}}}}
        "409": {description: conflict}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/issues/{id}/git-links:
    parameters: [{$ref: "#/components/parameters/IssueId"}]
    get:
      operationId: listIssueGitLinks
      x-permission: issue.git_link.read
      x-entitlement: integrations_git
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: "#/components/schemas/GitLink"}}}}}}}
    post:
      operationId: createManualGitLink
      summary: Link a branch, PR or commit by URL (parsed server side)
      x-permission: issue.git_link.manage
      x-audit: log
      parameters: [{$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [url], properties: {url: {type: string, format: uri, maxLength: 1000}}}}}
      responses:
        "201": {description: linked, content: {application/json: {schema: {$ref: "#/components/schemas/GitLink"}}}}
        "422": {description: "validation_failed (git_url_unrecognised | git_repo_not_connected)"}
  /v1/issues/{id}/git-links/{link_id}:
    delete:
      operationId: removeGitLink
      x-permission: issue.git_link.manage
      parameters:
        - {$ref: "#/components/parameters/IssueId"}
        - {name: link_id, in: path, required: true, schema: {type: string, format: uuid}}
      responses:
        "204": {description: unlinked (a webhook re-sync does not relink a manually removed key link: tombstone kept 30 d)}
  /v1/issues/{id}/git/branch-name:
    get:
      operationId: getBranchName
      summary: Suggested name from branch_format (copy-branch-name shortcut works offline from the same function in the client)
      x-permission: issue.git_link.read
      parameters:
        - {$ref: "#/components/parameters/IssueId"}
        - {name: repo_link_id, in: query, schema: {type: string, format: uuid}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [name], properties: {name: {type: string}, repo_link_id: {type: string, format: uuid}}}}}}
  /v1/issues/{id}/git/branches:
    post:
      operationId: createBranch
      x-permission: git.branch.create
      x-entitlement: integrations_git
      x-audit: log
      x-rate-cost: 5
      parameters: [{$ref: "#/components/parameters/IssueId"}, {$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        content: {application/json: {schema: {type: object, properties: {repo_link_id: {type: string, format: uuid}, name: {type: string, maxLength: 200}, from_branch: {type: string, maxLength: 200}}}}}
      responses:
        "201": {description: created and linked, content: {application/json: {schema: {$ref: "#/components/schemas/GitLink"}}}}
        "200": {description: branch already existed with that name; linked, content: {application/json: {schema: {$ref: "#/components/schemas/GitLink"}}}}
        "409": {description: "repo_link_ambiguous (several repos, repo_link_id required)"}
        "422": {description: "validation_failed (branch_name_invalid | no_repo_linked | from_branch_missing)"}
        "502": {description: provider error (code provider_error, retryable)}
  /v1/integrations/{provider}/events:
    post:
      operationId: receiveIntegrationEvent
      summary: "Edge: provider webhook / Slack Events API / Teams bot messages. git needs ?integration={uuid}; slack/teams resolve the integration from team/tenant id in the signed payload."
      security: []
      parameters:
        - {name: provider, in: path, required: true, schema: {type: string, enum: [git, slack, teams]}}
        - {name: integration, in: query, schema: {type: string, format: uuid}}
      requestBody: {required: true, content: {application/json: {schema: {type: object}}, application/x-www-form-urlencoded: {schema: {type: object}}}}
      responses:
        "200": {description: ack (Slack url_verification returns the challenge)}
        "202": {description: accepted and queued}
        "401": {description: bad or missing signature (rejected_signature receipt written)}
        "404": {description: unknown integration (no detail leaked)}
        "413": {description: body over 5 MB}
  /v1/integrations/{provider}/commands:
    post:
      operationId: receiveChatCommand
      summary: "Edge: Slack slash command /draqen (form encoded). Teams uses /events (bot message) and message extension queries"
      security: []
      parameters: [{name: provider, in: path, required: true, schema: {type: string, enum: [slack, teams]}}]
      requestBody: {required: true, content: {application/x-www-form-urlencoded: {schema: {type: object}}}}
      responses:
        "200": {description: immediate ack (< 3 s); real answer via response_url}
        "401": {description: bad signature}
  /v1/integrations/{provider}/interactions:
    post:
      operationId: receiveChatInteraction
      summary: "Edge: buttons, selects, modal submit, message actions (Slack interactivity URL; Teams Action.Execute and composeExtension/submitAction)"
      security: []
      parameters: [{name: provider, in: path, required: true, schema: {type: string, enum: [slack, teams]}}]
      requestBody: {required: true, content: {application/x-www-form-urlencoded: {schema: {type: object}}, application/json: {schema: {type: object}}}}
      responses:
        "200": {description: ack with optional modal response_action or card update}
        "401": {description: bad signature}
  /v1/issues/{id}/chat-threads:
    parameters: [{$ref: "#/components/parameters/IssueId"}]
    get:
      operationId: listChatThreads
      x-permission: integration.chat.use
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: "#/components/schemas/ChatThreadLink"}}}}}}}
  /v1/issues/{id}/chat-thread:
    post:
      operationId: linkChatThread
      summary: Link or create a thread for the issue (post a card to a channel and sync comments)
      x-permission: integration.chat.use
      x-audit: log
      parameters: [{$ref: "#/components/parameters/IssueId"}, {$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: "#/components/schemas/ChatThreadCreate"}}}
      responses:
        "201": {description: linked, content: {application/json: {schema: {$ref: "#/components/schemas/ChatThreadLink"}}}}
        "403": {description: "forbidden (internal sync into external channel is refused with code chat_audience_external)"}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/issues/{id}/chat-thread/{thread_link_id}:
    parameters: [{$ref: "#/components/parameters/IssueId"}, {name: thread_link_id, in: path, required: true, schema: {type: string, format: uuid}}]
    patch:
      operationId: updateChatThread
      x-permission: integration.chat.use
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, properties: {sync_direction: {type: string, enum: [in, out, two_way]}, sync_internal_comments: {type: boolean}, allow_external_replies: {type: boolean}, expected_version: {type: integer}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ChatThreadLink"}}}}
    delete:
      operationId: unlinkChatThread
      x-permission: integration.chat.use
      responses:
        "204": {description: unlinked}
  /v1/issues/{id}/chat-actions:
    post:
      operationId: chatActionPreview
      summary: Same mutation the chat buttons run (assign me, status, priority); used by the Draqen UI "Send to channel" card tests and e2e
      x-permission: integration.chat.use
      parameters: [{$ref: "#/components/parameters/IssueId"}, {$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [action, expected_version], properties: {action: {type: string, enum: [assign_me, set_status, set_priority]}, value: {type: string}, expected_version: {type: integer}}}}}
      responses:
        "200": {description: applied}
        "409": {description: conflict}
        "422": {description: "gate_failed with gate object"}
  /v1/channel-routes:
    get:
      operationId: listChannelRoutes
      x-permission: channel_route.manage
      x-entitlement: chat_integrations
      parameters:
        - {name: is_enabled, in: query, schema: {type: boolean}}
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ChannelRoutePage"}}}}
    post:
      operationId: createChannelRoute
      x-permission: channel_route.manage
      x-entitlement: chat_integrations
      x-audit: log
      parameters: [{$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: "#/components/schemas/ChannelRouteInput"}}}
      responses:
        "201": {description: created (generated rule published and enabled iff is_enabled), content: {application/json: {schema: {$ref: "#/components/schemas/ChannelRoute"}}}}
        "422": {description: "validation_failed: route_matches_nothing | route_external_unsafe_template | route_target_integration_wrong_type | route_too_many_conditions | route_value_too_long | chat_audience_mismatch", content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
        "402": {$ref: "#/components/responses/Problem"}
  /v1/channel-routes/{id}:
    parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
    get:
      operationId: getChannelRoute
      x-permission: channel_route.manage
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ChannelRoute"}}}}
    patch:
      operationId: updateChannelRoute
      x-permission: channel_route.manage
      x-audit: log
      parameters: [{$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody:
        required: true
        content: {application/json: {schema: {allOf: [{$ref: "#/components/schemas/ChannelRouteInput"}, {type: object, required: [expected_version]}]}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ChannelRoute"}}}}
        "409": {description: conflict}
        "422": {$ref: "#/components/responses/Problem"}
    delete:
      operationId: deleteChannelRoute
      x-permission: channel_route.manage
      responses:
        "204": {description: deleted (soft; generated rule deleted; ledger kept for retention)}
  /v1/channel-routes/{id}/preview:
    post:
      operationId: previewChannelRoute
      summary: "Dry run: which of the last 200 issues (or the given issue_ids) would match, and the rendered card for each target. Sends nothing."
      x-permission: channel_route.manage
      x-rate-cost: 20
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      requestBody:
        content: {application/json: {schema: {type: object, properties: {issue_ids: {type: array, maxItems: 20, items: {type: string, format: uuid}}, draft: {$ref: "#/components/schemas/ChannelRouteInput"}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/RoutePreview"}}}}
  /v1/channel-routes/{id}/runs:
    get:
      operationId: listChannelRouteRuns
      summary: Run history (projection of rule_runs and channel_route_posts, including blocked_limit, suppressed reasons)
      x-permission: channel_route.manage
      parameters:
        - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: "#/components/schemas/RouteRun"}}, page_info: {$ref: "#/components/schemas/PageInfo"}}}}}}
  /v1/me/connected-accounts:
    get:
      operationId: listMyConnectedAccounts
      x-permission: integration.account.link
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: "#/components/schemas/ConnectedAccount"}}}}}}}
    post:
      operationId: startAccountLink
      summary: Begin linking my Slack/Teams/Git identity (identity-only OAuth, no token stored by default)
      x-permission: integration.account.link
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [integration_id], properties: {integration_id: {type: string, format: uuid}}}}}
      responses:
        "202": {description: redirect target, content: {application/json: {schema: {type: object, required: [authorize_url], properties: {authorize_url: {type: string, format: uri}}}}}}
  /v1/me/connected-accounts/{id}:
    delete:
      operationId: unlinkMyAccount
      x-permission: integration.account.link
      parameters: [{name: id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "204": {description: unlinked}
components:
  parameters:
    First: {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
    After: {name: after, in: query, schema: {type: string}}
    IdempotencyKey: {name: Idempotency-Key, in: header, schema: {type: string, maxLength: 128}}
    IntegrationId: {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    IssueId: {name: id, in: path, required: true, description: uuid or key (DQ-123), schema: {type: string}}
  responses:
    Problem: {description: error, content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, integration_auth_failed, integration_host_blocked, integration_tls_failed, provider_error, repo_link_ambiguous, chat_audience_external, internal]}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object, properties: {path: {type: string}, message: {type: string}, code: {type: string}}}}
        extensions: {type: object}
    PageInfo:
      type: object
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: [string, "null"]}, end_cursor: {type: [string, "null"]}}
    Integration:
      type: object
      required: [id, type, name, scope_type, variant, auth_method, status, config, version]
      properties:
        id: {type: string, format: uuid}
        type: {type: string, enum: [github, gitlab, bitbucket, slack, teams, salesforce, hubspot, email_sender, email_inbound, linear, jira_cloud, jira_server]}
        name: {type: string, maxLength: 80}
        scope_type: {type: string, enum: [workspace, team]}
        team_id: {type: [string, "null"], format: uuid}
        variant: {type: string, enum: [cloud, self_hosted]}
        base_url: {type: [string, "null"], format: uri}
        has_custom_ca: {type: boolean}
        auth_method: {type: string, enum: [oauth, token, app_install, smtp, ses_iam, sendgrid_key, mailgun_key, imap, api_key]}
        config: {type: object, description: non-secret config v1 (06 5.1.1); secrets never present}
        status: {type: string, enum: [not_setup, connected, degraded, error, needs_reauth, disabled]}
        status_detail: {type: [string, "null"]}
        error_code: {type: [string, "null"]}
        external_account_name: {type: [string, "null"]}
        last_event_at: {type: [string, "null"], format: date-time}
        last_checked_at: {type: [string, "null"], format: date-time}
        secret_expires_at: {type: [string, "null"], format: date-time}
        error_count_24h: {type: integer}
        entitlement: {type: object, properties: {feature: {type: string}, enabled: {type: boolean}}}
        webhook_url: {type: [string, "null"], format: uri, description: git only}
        repo_link_count: {type: integer}
        version: {type: integer}
    IntegrationPage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: "#/components/schemas/Integration"}}, page_info: {$ref: "#/components/schemas/PageInfo"}}
    ConnectRequest:
      type: object
      required: [provider, auth_method, name]
      properties:
        provider: {type: string, enum: [github, gitlab, bitbucket, slack, teams]}
        variant: {type: string, enum: [cloud, self_hosted], default: cloud}
        base_url: {type: string, format: uri, pattern: "^https://", maxLength: 300}
        custom_ca_pem: {type: string, maxLength: 65536}
        auth_method: {type: string, enum: [oauth, token, app_install]}
        name: {type: string, minLength: 1, maxLength: 80}
        scope_type: {type: string, enum: [workspace, team], default: workspace}
        team_id: {type: string, format: uuid}
        token: {type: string, writeOnly: true, maxLength: 4096, description: required when auth_method=token}
        oauth_app: {type: object, writeOnly: true, description: "own OAuth app (git always; slack/teams only when instance allows custom apps)", required: [client_id, client_secret], properties: {client_id: {type: string}, client_secret: {type: string}, tenant_id: {type: string}}}
        config: {type: object, properties: {webhook_mode: {type: string, enum: [auto, manual]}, org: {type: string}, thread_sync: {type: object, properties: {enabled: {type: boolean}, post_internal_comments: {type: boolean}}}}}
    ConnectResult:
      type: object
      required: [integration]
      properties:
        integration: {$ref: "#/components/schemas/Integration"}
        authorize_url: {type: string, format: uri}
        webhook: {type: object, description: shown once, properties: {url: {type: string, format: uri}, secret: {type: string}, events: {type: array, items: {type: string}}}}
    IntegrationPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        name: {type: string, maxLength: 80}
        scope_type: {type: string, enum: [workspace, team]}
        team_id: {type: [string, "null"], format: uuid}
        custom_ca_pem: {type: [string, "null"], maxLength: 65536}
        status: {type: string, enum: [connected, disabled], description: pause/resume}
        config: {type: object}
    RotateRequest:
      type: object
      properties:
        token: {type: string, writeOnly: true, maxLength: 4096}
        oauth_app: {type: object, writeOnly: true, properties: {client_id: {type: string}, client_secret: {type: string}}}
        regenerate_webhook_secret: {type: boolean, default: false}
        reauthorize: {type: boolean, default: false}
    RotateResult:
      type: object
      required: [integration]
      properties:
        integration: {$ref: "#/components/schemas/Integration"}
        webhook: {type: object, properties: {url: {type: string, format: uri}, secret: {type: string}, old_secret_valid_until: {type: string, format: date-time}}}
    TestResult:
      type: object
      required: [ok]
      properties: {ok: {type: boolean}, code: {type: string}, detail: {type: string}, latency_ms: {type: integer}, message_ref: {type: string}}
    ProviderRepoPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {type: object, required: [provider_repo_id, full_name], properties: {provider_repo_id: {type: string}, full_name: {type: string}, web_url: {type: string, format: uri}, default_branch: {type: string}, private: {type: boolean}, linked_team_ids: {type: array, items: {type: string, format: uuid}}}}}
        page_info: {$ref: "#/components/schemas/PageInfo"}
    ChannelPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {type: object, required: [channel_id, name, audience_hint], properties: {channel_id: {type: string}, name: {type: string}, is_private: {type: boolean}, provider_team_id: {type: string}, audience_hint: {type: string, enum: [internal, external]}, is_shared: {type: boolean, description: Slack Connect / Teams shared channel}, bot_is_member: {type: boolean}}}}
        page_info: {$ref: "#/components/schemas/PageInfo"}
    RepoLinkCreate:
      type: object
      required: [integration_id, team_id, provider_repo_id]
      properties:
        integration_id: {type: string, format: uuid}
        team_id: {type: string, format: uuid}
        provider_repo_id: {type: string}
        target_branch: {type: string, maxLength: 200}
        branch_format: {type: string, maxLength: 120, default: "{key}-{slug}"}
        shorthand_enabled: {type: boolean, default: false}
    RepoLinkPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        target_branch: {type: string, maxLength: 200}
        branch_format: {type: string, maxLength: 120, description: "must contain {key} or {number}"}
        shorthand_enabled: {type: boolean}
        is_active: {type: boolean}
    RepoLink:
      type: object
      required: [id, integration_id, team_id, provider_repo_id, full_name, web_url, default_branch, target_branch, branch_format, hook_status, is_active, version]
      properties:
        id: {type: string, format: uuid}
        integration_id: {type: string, format: uuid}
        team_id: {type: string, format: uuid}
        provider_repo_id: {type: string}
        full_name: {type: string}
        web_url: {type: string, format: uri}
        default_branch: {type: string}
        target_branch: {type: string}
        branch_format: {type: string}
        shorthand_enabled: {type: boolean}
        hook_status: {type: string, enum: [ok, missing, invalid_signature, unknown]}
        is_active: {type: boolean}
        last_event_at: {type: [string, "null"], format: date-time}
        version: {type: integer}
    RepoLinkPage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: "#/components/schemas/RepoLink"}}, page_info: {$ref: "#/components/schemas/PageInfo"}}
    GitStatusMappingInput:
      type: object
      required: [event, to_status_id]
      properties:
        repo_link_id: {type: [string, "null"], format: uuid}
        event: {type: string, enum: [branch_created, pr_opened, pr_draft_opened, pr_ready_for_review, pr_review_approved, pr_changes_requested, pr_merged, pr_closed_unmerged, checks_failed, checks_passed]}
        to_status_id: {type: string, format: uuid}
        from_categories: {type: [array, "null"], items: {type: string, enum: [triage, backlog, unstarted, started, completed, canceled]}}
        never_backwards: {type: boolean, default: true}
        respect_gates: {type: boolean, default: true}
        require_all_merged: {type: boolean, default: true}
        is_enabled: {type: boolean, default: true}
    GitStatusMapping:
      allOf:
        - $ref: "#/components/schemas/GitStatusMappingInput"
        - type: object
          required: [id, rule_id]
          properties: {id: {type: string, format: uuid}, rule_id: {type: [string, "null"], format: uuid}}
    GitLink:
      type: object
      required: [id, issue_id, provider, repo_full_name, kind, external_id, url, state, review_state, checks_state, link_source]
      properties:
        id: {type: string, format: uuid}
        issue_id: {type: string, format: uuid}
        provider: {type: string, enum: [github, gitlab, bitbucket]}
        repo_full_name: {type: string}
        kind: {type: string, enum: [branch, pr, commit]}
        external_id: {type: string}
        title: {type: [string, "null"]}
        url: {type: string, format: uri}
        state: {type: string, enum: [open, draft, merged, closed, active, deleted, "n/a"]}
        head_branch: {type: [string, "null"]}
        base_branch: {type: [string, "null"]}
        author_external: {type: [string, "null"]}
        author_user_id: {type: [string, "null"], format: uuid}
        review_state: {type: string, enum: [none, approved, changes_requested, review_requested]}
        checks_state: {type: string, enum: [none, pending, success, failure, neutral]}
        checks_summary: {type: [object, "null"], properties: {v: {type: integer}, total: {type: integer}, passed: {type: integer}, failed: {type: integer}, items: {type: array, maxItems: 10, items: {type: object, properties: {name: {type: string}, state: {type: string}, url: {type: string}}}}}}
        link_source: {type: string, enum: [key_in_branch, key_in_title, key_in_description, key_in_commit, manual, created_by_draqen]}
        opened_at: {type: [string, "null"], format: date-time}
        merged_at: {type: [string, "null"], format: date-time}
        last_event_at: {type: string, format: date-time}
    ChatThreadCreate:
      type: object
      required: [integration_id, channel_id]
      properties:
        integration_id: {type: string, format: uuid}
        channel_id: {type: string}
        thread_id: {type: string, description: existing thread to attach; omit to post a new card}
        sync_direction: {type: string, enum: [in, out, two_way], default: two_way}
        sync_internal_comments: {type: boolean, default: false}
        allow_external_replies: {type: boolean, default: false, description: lets staff post an external comment from chat with a leading #customer or #external tag (RULE-24)}
    ChatThreadLink:
      type: object
      required: [id, issue_id, integration_id, channel_id, thread_id, sync_direction, sync_internal_comments, allow_external_replies, source, audience]
      properties:
        id: {type: string, format: uuid}
        issue_id: {type: string, format: uuid}
        integration_id: {type: string, format: uuid}
        provider: {type: string, enum: [slack, teams]}
        channel_id: {type: string}
        channel_name: {type: string}
        thread_id: {type: string}
        permalink: {type: string, format: uri}
        sync_direction: {type: string, enum: [in, out, two_way]}
        sync_internal_comments: {type: boolean}
        allow_external_replies: {type: boolean}
        source: {type: string, enum: [route_post, message_action, intake, manual]}
        audience: {type: string, enum: [internal, external]}
        last_synced_at: {type: [string, "null"], format: date-time}
        version: {type: integer}
    TextCondition:
      type: object
      required: [field, op, values]
      properties:
        field: {type: string, enum: [title, description]}
        op: {type: string, enum: [contains, not_contains, starts_with]}
        values: {type: array, minItems: 1, maxItems: 20, items: {type: string, minLength: 1, maxLength: 100}}
        values_combine: {type: string, enum: [any, all], default: any}
        case_sensitive: {type: boolean, default: false}
        whole_word: {type: boolean, default: false}
    RouteTarget:
      type: object
      required: [integration_id, channel_id]
      properties:
        integration_id: {type: string, format: uuid}
        channel_id: {type: string}
        channel_name: {type: string}
        provider_team_id: {type: string}
        audience: {type: string, enum: [internal, external], description: "server forces external for shared channels; downgrade to internal refused"}
        bound_security_level_ids: {type: array, items: {type: string, format: uuid}, description: "needs security.level.manage to change"}
    ChannelRouteInput:
      type: object
      required: [name, trigger_events, text_combine, message_template, targets]
      properties:
        name: {type: string, minLength: 1, maxLength: 120}
        description: {type: string, maxLength: 1000}
        is_enabled: {type: boolean, default: true}
        scope: {type: object, properties: {v: {type: integer, const: 1}, team_ids: {type: array, items: {type: string, format: uuid}}, project_ids: {type: array, items: {type: string, format: uuid}}, issue_type_ids: {type: array, items: {type: string, format: uuid}}}}
        trigger_events: {type: array, minItems: 1, uniqueItems: true, items: {type: string, enum: [issue.created, issue.updated]}}
        text_combine: {type: string, enum: [all, any]}
        text_conditions: {type: object, required: [v, items], properties: {v: {type: integer, const: 1}, items: {type: array, maxItems: 8, items: {$ref: "#/components/schemas/TextCondition"}}}}
        filter: {type: [object, "null"], description: filter AST (12 section 5)}
        message_template: {type: object, required: [v, text], properties: {v: {type: integer, const: 1}, text: {type: string, maxLength: 3000}, link: {type: boolean, default: true}, include_fields: {type: array, items: {type: string}}, mention_assignee: {type: boolean, default: false}, locale: {type: string, enum: [workspace, recipient], default: workspace}}}
        thread_per_issue: {type: boolean, default: false}
        dedupe_mode: {type: string, enum: [once_per_issue, once_per_issue_per_target, every_match], default: once_per_issue}
        rate_limit_per_hour: {type: integer, minimum: 1, maximum: 5000, default: 120}
        targets: {type: array, minItems: 1, maxItems: 10, items: {$ref: "#/components/schemas/RouteTarget"}}
    ChannelRoute:
      allOf:
        - $ref: "#/components/schemas/ChannelRouteInput"
        - type: object
          required: [id, owner_id, rule_id, version, health]
          properties:
            id: {type: string, format: uuid}
            owner_id: {type: string, format: uuid}
            rule_id: {type: [string, "null"], format: uuid}
            version: {type: integer}
            health: {type: string, enum: [ok, paused_plan_limit, paused_broken_target, paused_failures, paused_admin]}
            last_posted_at: {type: [string, "null"], format: date-time}
            posts_24h: {type: integer}
    ChannelRoutePage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: "#/components/schemas/ChannelRoute"}}, page_info: {$ref: "#/components/schemas/PageInfo"}}
    RoutePreview:
      type: object
      required: [matches]
      properties:
        scanned: {type: integer}
        matches: {type: array, items: {type: object, required: [issue_id, key, matched, reasons], properties: {issue_id: {type: string, format: uuid}, key: {type: string}, matched: {type: boolean}, reasons: {type: array, items: {type: string}}, rendered: {type: array, items: {type: object, properties: {target: {$ref: "#/components/schemas/RouteTarget"}, would_post: {type: boolean}, suppressed_reason: {type: string}, card: {type: object}}}}}}}
    RouteRun:
      type: object
      required: [at, issue_id, outcome]
      properties: {at: {type: string, format: date-time}, issue_id: {type: string, format: uuid}, key: {type: string}, outcome: {type: string, enum: [posted, no_match, deduped, blocked_limit, suppressed, failed]}, reason: {type: string}, target_channel: {type: string}}
    ConnectedAccount:
      type: object
      required: [id, integration_id, provider, external_user_id, status]
      properties: {id: {type: string, format: uuid}, integration_id: {type: string, format: uuid}, provider: {type: string, enum: [slack, teams, github, gitlab, bitbucket]}, external_user_id: {type: string}, external_handle: {type: [string, "null"]}, status: {type: string, enum: [active, revoked, needs_reauth]}, linked_at: {type: string, format: date-time}}
```

## 5. Events, notifications, webhooks, realtime

**Emitted (catalogue names, section 3.19):** `integration.connected`, `integration.updated`, `integration.credentials_rotated`, `integration.status_changed`, `integration.disconnected`, `integration_event.received`, `git_repo.linked`, `git_repo.unlinked`, `git_link.created|updated|removed`, `git_branch.created`, `git_commit.pushed`, `git_pr.opened|ready_for_review|review_submitted|checks_changed|merged|closed|reopened`, `chat_command.received`, `chat_message_action.received`, `chat_thread.linked|unlinked`, `external_account.linked|unlinked`, `channel_route.created|updated|deleted`, `chat_message.posted|failed`. **From addendum `catalogs/addenda/F20-events.md`:** `git_repo.hook_status_changed`, `integration.secret_expiring`, `chat_interaction.received`, `chat_message.suppressed`, `chat_link.unfurled`.

**Consumed:** `comment.created|updated|deleted` (thread sync out), `issue.created|updated` (routes via F18, not directly), `issue.security_level_changed` (suppress pending posts, unlink threads of newly restricted issues unless channel bound), `member.removed|disabled` (revoke `user_integration_accounts`), `team.archived` (deactivate repo links), `notification.created` for chat channels (notifications dispatcher calls `Sender`), `git_pr.*` (rules via trigger `git_pr_event`; gate readiness).

**Outgoing webhooks:** `git_link.*` map to resource `Attachment` kind git (catalogue). Chat events are not webhook resources.

**Realtime/sync store:** `Integration` (admins only), `Attachment` kind git per issue (`issue:<id>` stream, already catalogued). New sync entities: `chat_thread_link` on `issue:<id>`; `channel_route` is server-driven (RTK Query, not synced). Customers/guests never receive git or chat entities (member type ceiling `internal`).

**Notifications:** `integration.status_changed` -> `system_notice` to admins (catalogue). `chat_message.failed` -> `rule_notice` to the route owner (catalogue).

## 6. Permissions and visibility

Existing atoms only; none new (`catalogs/addenda/F20-permissions.md` not needed).

| Operation | Atom | Scope | Audit | Entitlement |
|---|---|---|---|---|
| List/read integrations, repo links | `integration.read` | workspace, team | none | core |
| Connect/edit/test git | `integration.git.manage` | workspace, team | security | `integrations_git` |
| Connect/edit/test Slack | `integration.slack.manage` | workspace, team | security | `chat_integrations` |
| Connect/edit/test Teams | `integration.teams.manage` | workspace, team | security | `chat_integrations` |
| Rotate, disconnect | `integration.credentials.rotate` | workspace | security | core |
| Link repo to team, branch format, status mapping | `team.settings.git.edit` | team | log | `integrations_git` |
| `respect_gates=false` in a mapping | `gate.manage` plus `team.settings.git.edit` | team | log + audit before/after | `gates` |
| See links on issue | `issue.git_link.read` (visibility inherits issue, S1 level, customer ceiling: never customer) | team, project | none | `integrations_git` |
| Manual link/unlink | `issue.git_link.manage` | team, project | log | `integrations_git` |
| Create branch | `git.branch.create` | team, project | log | `integrations_git` |
| Chat commands, message action, thread link, buttons | `integration.chat.use` (+ linked account `integration.account.link`) | workspace, team | log | `chat_integrations` |
| Channel routes | `channel_route.manage` | workspace, team, project | log | `chat_integrations` |
| `bound_security_level_ids` | `security.level.manage` (S1) | workspace | security | core |
| Link my account | `integration.account.link` | workspace | log | core |

Scope rules: team-scoped integration (`scope_type='team'`) usable only for that team's repo links / routes with that team's scope. A user with `channel_route.manage` at team scope may create routes whose `scope.team_ids` is within their teams and whose targets use integrations of scope workspace or those teams. Private teams: routes and repo links for private teams are hidden from non-members (list filtered by `team.read`).

Customers, guests: no access to any endpoint (member-type ceiling). Chat actions are authorised **as the linked Draqen user**, never as the integration; an unlinked chat user can do nothing except see a "link your account" prompt (RULE-12). Restricted issues (S1): never unfurled for people who cannot see them; never posted unless target is bound to the level (RULE-19).

Audit level: connect/rotate/disconnect = `security`; repo link/mapping/branch/thread/route = `log`.

## 7. Business rules and edge cases

**Framework**
- RULE-1 Secrets: AES-256-GCM, fresh 96-bit nonce per write, AAD `workspace_id||integration_id||type`, DEK wrapped by the stack KEK (KMS or on-prem local). `config_enc_version` increments per write; reading with a wrong AAD fails closed (`integration_secret_unreadable`, status `error`). No API, log, event, trace attribute or audit payload contains secret bytes; log/serialisation uses `Secrets.String() == "[redacted]"`; a static test fails the build on JSON tags in `Secrets`.
- RULE-2 Rotation: `rotate` with new `token`/`oauth_app` replaces secrets in one tx (optimistic `config_enc_version`), runs `Health` before commit (fails -> `422 integration_auth_failed`, nothing changed). `regenerate_webhook_secret` keeps the previous secret as `PrevWebhookSecret` valid 24 h (`old_secret_valid_until`), so the provider config can be updated without lost events; after 24 h the job `integrations.expire_prev_secret` drops it. KEK rewrap (`integrations.rewrap`) re-wraps DEKs only, in keyset batches of 200, idempotent.
- RULE-3 Token refresh: OAuth integrations with `expires_at` refresh via job `integrations.refresh_token` 10 min before expiry (jitter 0-120 s); refresh failure with `invalid_grant` -> `needs_reauth` immediately; transient failure retries with backoff, `degraded` after 3. PATs: `integration.secret_expiring` at 14/7/1 days when the provider reports expiry (GitHub fine-grained PAT header, GitLab token API); otherwise unknown.
- RULE-4 Health state machine (job `integrations.health`, `tick-integrations`, 5 min; 60 s while `degraded`): `connected` -> `degraded` after 2 consecutive failed checks or on 429/5xx burst; `degraded` -> `error` after 5 consecutive or 50% failure over 24 h with >=10 samples; 401/403 `invalid_auth|token_revoked|account_inactive` or Slack `tokens_revoked`/`app_uninstalled` -> `needs_reauth` at once (event `to=error`, `error_code=reauth_required`); recovery on first success. `next_check_at` backs off 5 -> 15 -> 60 min while in `error`. Every transition emits `integration.status_changed` once (idempotency key `{integration_id}:{to}:{epoch_hour}`).
- RULE-5 Outbound HTTP via `safehttp`: https only; resolves DNS, rejects loopback, link-local (incl. `169.254.169.254`), multicast and RFC1918/ULA unless the host matches the instance allow-list `integrations.private_host_cidrs` (on-prem default allows RFC1918, cloud default empty); pins the resolved IP in the dialer (anti DNS rebinding); max 3 redirects, same host only; 10 s timeout, 2 MB response cap; per-integration custom CA appended to the system pool (never `InsecureSkipVerify`); `Retry-After` honoured; circuit breaker 5 failures/30 s. Failure codes: `integration_host_blocked`, `integration_tls_failed`.
- RULE-6 Plan limits: `integrations.max_count` counts connected `github|gitlab|bitbucket|slack|teams` rows (Free 1, Pro 3). Connecting over the limit -> `402 entitlement_required`. Downgrade below the count never disconnects; extra integrations become read-only (`status` unchanged, `PATCH` allowed only for `disabled`); only the first N by `created_at` keep processing events, the others ack `200` with receipt `ignored` reason `plan_limit`. Multiple Slack workspaces need `slack.workspaces.max`; Teams tenants `chat.teams_tenants.max`; private channels need `slack.private_channels`.
- RULE-7 Disconnect: soft delete, secrets nulled in the same tx, provider revoke best effort, `deleted_at` rows purged after 30 d (06). Disconnect while routes/repo links exist is allowed after confirmation listing counts; routes get `pause_reason='broken_reference'`.
- RULE-8 Inbound edge order (strict): size cap -> resolve integration -> verify signature (reject without reading JSON) -> write receipt (`rejected_signature` stores `payload_sha256` only) -> `idempotency.Claim('intg:<id>', delivery_id, 24h)` (duplicate -> `200`, receipt `duplicate`) -> enqueue `integrations.process_event` -> `202`. Unknown integration returns the same `404` body as a bad id (no oracle). A burst of >=20 `rejected_signature` in 10 min for one integration sets repo `hook_status='invalid_signature'` and emits `git_repo.hook_status_changed`.
- RULE-9 Tenant isolation: events resolve the workspace only from the integration row (git: `integration` query param, slack: `team_id`+`api_app_id`, teams: tenant id + bot app id), then `SET app.workspace_id`; payload content never selects the tenant. A Slack team id may map to at most one live integration instance-wide (partial unique `(type, external_account_id)` is per workspace in 06, so the edge also checks `instance.slack_team_owner` and rejects second claim with `integration_account_in_use`).

**Git**
- RULE-10 Key extraction: regex `(?i)(?<![A-Za-z0-9])([A-Za-z][A-Za-z0-9]{1,9})-(\d{1,7})(?![A-Za-z0-9])` over branch name, PR/MR title, PR/MR description (first 8 KB), commit messages (each, first 1 KB). A candidate counts only if its team key (current key, `team_key_aliases`, or issue `old_key` alias per 02 key resolution) exists and `issues.ResolveKey` finds the issue. Max 20 distinct issues per source object (excess ignored, logged once). Shorthand (`dq123`) only when the repo link has `shorthand_enabled` and only in branch names. Links from description/commit set `link_source` accordingly; precedence `key_in_branch > key_in_title > key_in_description > key_in_commit` stored when upgrading. A manual unlink writes a tombstone (30 d) so the next webhook does not relink that PR/issue pair.
- RULE-11 A PR links to **all** issues it names; a branch links once per issue. Moving an issue to another team keeps links. Links are created even when the repo is not linked to any team (`repo_link_id` null) as long as the integration matches; events from repos neither linked nor in `integration`'s org allow-list are ignored with receipt `ignored`.
- RULE-12 Out-of-order and replays: provider event time compared with `git_links.last_event_at`; older events are dropped (`ignored`, `stale`). `merged` is terminal except an explicit `reopened` event with later timestamp. Processing is serialised per PR via `jobs.group_key='git_pr:{integration}:{repo}:{number}'`.
- RULE-13 Checks state aggregation: `failure` if any check failed/error/timed_out/cancelled-by-failure; else `pending` if any queued/in_progress; else `success` if >=1 and all success/neutral/skipped; else `none`. `checks_summary` keeps <= 10 items (failures first), <= 2 KB. Bitbucket Server has no build webhook: poll open PRs every 2 min (`git.poll_checks`, cursor `last_pr_poll_at`, max 200 PRs per run).
- RULE-14 Review state: `changes_requested` beats `approved`; a new push resets `approved` to `review_requested` only when the provider says reviews are dismissed (GitHub `dismissed`, GitLab `unapproved`).
- RULE-15 Status mapping is a generated `git_mapping` rule per mapping row (`rules.Managed.Upsert`): trigger `git_pr_event`/`branch created`, condition `issue.status_category in from_categories`, `never_backwards` (target category rank >= current rank; ranks triage 0, backlog 1, unstarted 2, started 3, completed 4, canceled 5; moving between statuses of one category is allowed), condition `require_all_merged` for `pr_merged` (no other linked PR in `open|draft`), action `set_status` run as actor `integration` (shown as "GitHub" in history; `origin_tag='git:<repo_link_id>'`). `respect_gates=true` -> a gate failure records run outcome `blocked_gate`, the issue is unchanged, no retry, and the rule owner gets nothing (noise); a visible comment is not posted. Merged mapping to a status in `completed` category still sets `resolution` only if the workflow transition defines default resolution (no hidden defaults here).
- RULE-16 Gate `pr_merged`: `GitLinkReader.MergedPRs` counts `git_links kind='pr' AND state='merged'` via the partial index; `all_must_be_merged=true` additionally requires `OpenPRCount==0`. Reads local data only (no provider call in the transaction). If the webhook for a merge has not arrived yet the gate fails with message key `gate.pr_merged.none_merged`; UI offers "Re-sync from provider" (job `git.resync_issue`, 3 provider calls max per issue, cooldown 30 s).
- RULE-17 Create branch: name from `branch_format` tokens `{key}` (`DQ-123` lowercased), `{number}`, `{slug}` (title ASCII-folded, lowercased, `[a-z0-9]` runs joined by `-`, max 50 chars, trimmed at word boundary), `{type}` (issue type key lowercased), `{assignee}` (linked git handle or user slug); final name <= 100 chars, validated against git ref rules (no `..`, `//`, leading/trailing `/` or `.`, no control chars, no `@{`); base = `from_branch` or repo `target_branch`. One repo linked to the issue's team -> automatic; several -> `409 repo_link_ambiguous` unless `repo_link_id`; the UI remembers the last repo per user+team. Existing branch with same name -> `200` with link (idempotent). Provider failure `502 provider_error` retryable; nothing is linked on failure. Uses the integration token; the actor is recorded in `git_branch.created` and audit.
- RULE-18 Webhook verification per provider: GitHub `X-Hub-Signature-256` HMAC-SHA256 over raw body; GitLab `X-Gitlab-Token` constant-time equals secret; Bitbucket Cloud and Server `X-Hub-Signature` HMAC-SHA256 (Cloud: webhook secret enabled; if absent, reject). Compare with `hmac.Equal`; try current then `PrevWebhookSecret`. Delivery id headers: `X-GitHub-Delivery`, `X-Gitlab-Event-UUID`, `X-Request-UUID` (Bitbucket) else `sha256(body)`.
- RULE-19 Restricted issues (S1): git links on a restricted issue are visible only to level members through normal issue visibility; mapping rules still run (system process) but their `integration` actor writes are allowed; no chat post (RULE-26).

**Chat**
- RULE-20 Account linking: users link via identity-only OAuth (Slack OpenID `openid email profile`, Teams Entra OIDC, git OAuth `read:user`); no user token is stored (`token_enc` NULL) unless a future feature requires it. The external user must belong to the connected Slack team / Teams tenant (checked against `team_id`/`tid`). One external user links to one Draqen user per integration (unique constraint 06); relink by another user returns `409 conflict` `external_account_taken`. Email match is never used to auto-link (spoofable across Slack Connect).
- RULE-21 Commands (`/draqen`): `create <title>` (opens modal), `search <text>` (top 5 visible to the linked user via search with visibility predicates), `assign <KEY> <@user|me>`, `link <KEY>` (inside a thread), `help`. Ack within 3 s with an empty/ephemeral body; real result through `response_url` (valid 30 min, 5 uses). Teams: same grammar through bot mention in channel/personal chat and message extension commands `createIssue` (action), `searchIssues` (query).
- RULE-22 Create from message: message action `create_issue_from_message` -> modal prefilled (title = first line <= 120 chars, description = message text converted to the rich-text schema with permalink appended, team = last used else channel mapping else user's default team). Submit runs `issues.Create` as the **linked user** (`source=slack|teams`, `channel='slack'` for Slack, `'api'` for Teams per 02, `origin_tag='chat:<integration_id>'`). Idempotency key `chat:{integration}:{channel}:{message_ts}` (24 h): double submit returns the same issue. After create, a thread reply card `Created DQ-123` is posted and a `chat_thread_links` row (`source='message_action'`, two_way, internal flag false) is made. Files are not copied; permalinks only. Unlinked user -> ephemeral "Link your Draqen account" with a signed deep link (state expires 15 min); never creates as the bot.
- RULE-23 Thread sync, outbound: on `comment.created|updated|deleted` for an issue with a link and direction in (`out`,`two_way`): post when `comment.visibility='external'`, or `internal` AND `sync_internal_comments=true` AND the link's channel `audience='internal'`. **A target with `audience='external'` never receives internal comments regardless of the flag, and enabling the flag on an external channel returns `403 chat_audience_external`.** Attribution line `Name (role)` in the card; mentions rendered as plain names (no `@here`, `@channel` or user pings across the provider boundary). Edits update the message (Slack `chat.update` / Teams update activity); deleting a comment deletes the message; attachments are summarised as "N attachment(s)" with an issue link.
- RULE-24 Thread sync, inbound: replies in a linked thread (direction `in|two_way`) create comments with `source=slack|teams`, `origin_tag='chat:<integration_id>'` (never echoed back; `chat_thread_messages` map). Visibility (D-F20-2 answered): **default `internal`** for every channel, so chat chatter cannot leak to customers; the audience of the channel no longer decides. Visibility tags are parsed from the **start of the message only** (after trimming leading whitespace and a leading bot mention), case-insensitive, token ends at whitespace or end of text: `#internal` -> `internal`; `#customer` or `#external` -> `external`; the tag is stripped before the comment body is built (`#Customer Thanks, fixed` -> `Thanks, fixed`); a tag anywhere else, inside a quote, code block or link is plain text. An `external` result requires ALL of: the author resolves to a linked Draqen **internal** member (not unlinked, not customer, not guest, not integration author) holding `issue.comment.external` on the issue, AND the thread link has `allow_external_replies=true`, AND the issue is customer-visible (`visibility='customer_shared'`). Any failed condition, two conflicting tags, empty body after stripping, or an unknown `#tag` falls back to `internal` (ambiguous -> internal) and the bot replies once in the thread with an ephemeral/visible notice "Posted as internal: <reason>" (i18n `integrations.chat.tag_downgraded.*`; Teams: reply in thread). Parsing and the permission check run in `threads.ParseVisibility(text) (Visibility, strippedText, reason)` shared with the F16 composer toggle semantics so a message and the composer give the same result; the decision (`tag`, `result`, `reason`) is stored on the sync log row and every external post from chat writes `audit_log` level `security` (`comment.created_via_chat_external`) with author, link, tag. An admin switching a link to `allow_external_replies` is audited `security`. Author: linked Draqen user if linked; else an `integration` author with display name `Maria (Slack)`; an unlinked author in an internal channel is accepted only when the channel is the issue's own thread. Edits update the comment (new version); deletions are not propagated (tombstone note only in the sync log). Bot messages (`bot_id`, `subtype=bot_message`) and messages with the integration's own `bot_user_id` are ignored. Max 20 inbound comments per thread per minute (drop with `chat_message.suppressed reason=rate_limited` aggregate).
- RULE-25 Unfurl: for `link_shared` on configured `unfurl_domains`, resolve issue keys/paths; for the Slack user: unlinked -> minimal unfurl "Draqen issue (sign in to see details)" without title; linked and `issue.read` allowed -> card (key, title, status, assignee, priority); in channels with `audience='external'` the unfurl is always `minimal` (key only) because viewer identity is unknowable. Restricted issue and viewer lacks access -> no unfurl. Never include description.
- RULE-26 Interactive actions: buttons carry `{issue_id, action, expected_version}`; handler resolves linked user, re-authorises (`authz.Can` per atom: assign -> `issue.assign...` as the normal service does), applies via `issues.Update` with `Idempotency-Key = chat:{action_id}:{trigger_id}`. `409` -> card refreshed with message "Issue changed, review and retry". `gate_failed` -> ephemeral listing missing items plus link. Success -> `chat.update` of the card with new state and actor name. External-audience cards render **no** buttons.
- RULE-27 Intake channel (Slack, `intake_sources.kind='slack'`): triggers `reaction` (configured emoji by a linked staff member or any member of the channel when `config.any_member`), `message` (top-level human messages), `mention` (@Draqen). The requester is the linked user, else a stub from the Slack profile email via `identity.create_stub` (needs `users:read.email`; if the email is hidden, requester is the integration actor and the display name is recorded in the description header). The issue gets `channel='slack'`, `intake_source_id`, visibility per `default_visibility`; a thread reply posts `DQ-123 created` card. `post_external_comments_only` is forced true when channel `audience='external'`. Idempotent by `(channel_id, message_ts)`. Teams channel-watching intake is not supported at launch (message action only).
- RULE-28 Channel audience: every target and thread link has an audience. Slack: `is_ext_shared` or `is_shared` with external org (Slack Connect) -> `external` and cannot be downgraded; Teams: `membershipType` `shared` or `team.isMembershipLimitedToOwners`/guests present from other tenants -> `external`. Audience is re-checked (`ChannelInfo`, cached 5 min) **before every post**; if a channel became shared while stored as `internal`, the post is blocked, `chat_message.suppressed reason=audience_mismatch` is emitted, the target is switched to `external` and the route is paused (`pause_reason='broken_reference'`) until an admin re-saves it with a customer-safe template (RULE-30). Provider events `channel_shared`/`channel_unshared`/`channel_deleted`/`channel_archived`/`member_left_channel` (bot removed) update targets (`channel_missing`).
- RULE-29 External audience projection: for targets with `audience='external'` only issues with `visibility='customer_shared'` are posted; the card is built from the customer projection (02 customer predicate) with the whitelist smart values `issue.key, issue.title, issue.status, issue.url (portal link), issue.customer.name`; assignee only if `show_assignee_to_customers`. Internal fields, internal comments, labels not `is_customer_visible`, worklogs and custom fields are impossible to reference (save-time validation `route_external_unsafe_template`; runtime re-check drops unknown tokens and logs `suppressed reason=audience_external_internal_data`). Hide-label issues are never posted.
- RULE-30 Issue security levels (S1 S-11): an issue with a security level is posted only to targets whose `bound_security_level_ids` contains that level and `audience='internal'`; otherwise `chat_message.suppressed reason=security_level`. Unfurls and DMs apply the viewer predicate. Existing thread links of an issue that becomes restricted are kept only if the channel is bound; otherwise they are unlinked (`chat_thread.unlinked`).
- RULE-31 Routing evaluation (compiled to F18 rule `kind='channel_route'`): trigger `issue.created` and/or `issue.updated`; scope from `scope`; text normalisation NFKC + Unicode case fold (unless `case_sensitive`) over `title_text` and `description_text` (plain text derived columns, ADR-007); a `contains` value matches substring (or whole word with `whole_word`, Unicode word boundaries); `starts_with` anchors at start of the field after trimming. Per item: `p(v)` per value; `values_combine=any` -> OR, `all` -> AND; `not_contains` item truth = NOT(contains item with the same `values_combine`) ("does not contain any of" / "does not contain all of"). Items joined by `text_combine` (`all` = AND, `any` = OR); the whole is ANDed with `filter`. Empty `description` never matches `contains`/`starts_with` and always satisfies `not_contains`. `issue.updated` evaluates only when `title`, `description` or a field referenced by `filter` changed. Limits: 8 items, 20 values per item, 100 chars per value (`validation_failed` codes `route_too_many_conditions`, `route_value_too_long`); a route must match something (`route_matches_nothing`).
- RULE-32 Dedupe and rate limit (ledger 7.3): `once_per_issue` = no post if any ledger row exists for `(route, issue)` (claim under `pg_advisory_xact_lock(hashtextextended(route_id||issue_id,0))`); `once_per_issue_per_target` = PK conflict per target; `every_match` = upsert that posts only when `match_hash` differs. Ledger insert and `chat_message.posted` outbox row commit in one tx **before** the provider call is enqueued (job `chat.post`); a provider failure after claim retries the job with the same `dedupe_key`; after max attempts the claim is released (row deleted) and `chat_message.failed` emitted so a later edit can retry. Per-route hourly limit via `ratelimit.Take('route:{id}', 1, rate_limit_per_hour/h)`; excess counted as run outcome `blocked_limit`. Per-channel provider limit 1 msg/s via job `group_key`.
- RULE-33 `thread_per_issue`: first post stores `message_id`; later posts reply in that thread; if the stored thread's channel changed or message was deleted (`message_not_found`), post as a new top-level message and replace the anchor.
- RULE-34 DMs: `Sender.Send` opens the DM (`OpenDM`, cached in `chat_conversation_refs` for Teams) only for linked, `active` accounts; no linked account -> `ErrNoLinkedAccount` (dispatcher records `failed` with reason `no_linked_account`, surfaced once per day per user to avoid spam). DM content respects the viewer predicate and security levels.
- RULE-35 Undo/soft delete: deleting a route is soft (`deleted_at`, generated rule deleted); there is no restore endpoint, admins recreate (name becomes reusable immediately). Deleting a repo link keeps `git_links`. Unlinking a thread keeps comments.
- RULE-36 Concurrency: all PATCH/PUT use `expected_version` (409 with current object). Parallel `connect` with the same `(type, external_account_id)` loses to the partial unique index -> `409 integration_exists`. Mapping `PUT` replaces atomically in one tx and regenerates rules (old rules deleted after new ones upserted, same tx).
- RULE-37 Import/sync origin: git/chat-created comments and status changes carry `origin_tag` (`git:<repo_link_id>`, `chat:<integration_id>`) so sync connectors and the rule loop guard skip echoes; rules triggered by actor `integration` follow the normal loop guard (`chain_depth`).
- RULE-38 i18n keys for all user-visible errors: `integration.error.auth_failed`, `integration.error.host_blocked`, `integration.error.tls_failed`, `integration.error.limit_reached`, `integration.error.account_in_use`, `git.error.repo_ambiguous`, `git.error.branch_name_invalid`, `git.error.url_unrecognised`, `git.error.no_repo_linked`, `gate.pr_merged.none_merged`, `route.error.matches_nothing`, `route.error.external_unsafe_template`, `route.error.too_many_conditions`, `route.error.value_too_long`, `chat.error.audience_external`, `chat.error.not_linked`, `chat.error.changed_retry`.

## 8. Backend design

### 8.1 Package layout (`internal/integrations`, one handler per file, <= ~80 lines)
```
internal/integrations/
  adapter/        adapter.go registry.go descriptor.go errors.go
  vault/          seal.go open.go rewrap.go secrets.go            // AES-GCM + KMS envelope
  safehttp/       client.go dialer.go ssrf.go ca.go
  health/         check.go statemachine.go job.go
  edge/           events_handler.go commands_handler.go interactions_handler.go verify.go receipt.go
  conn/           connect_handler.go callback_handler.go oauthstate.go rotate_handler.go test_handler.go disconnect_handler.go list_handler.go get_handler.go patch_handler.go
  git/
    github/ gitlab/ bitbucket/ bitbucketserver/    // adapter.go webhook.go parse.go repos.go branch.go checks.go
    keylink/      extract.go resolve.go tombstone.go
    links/        upsert.go state.go checks.go reader.go          // git_links + GitLinkReader
    repos/        link_handler.go patch_handler.go verify_handler.go hooks.go
    mapping/      put_handler.go compile.go                        // git_status_mappings -> rules.Managed
    branch/       name.go slug.go create_handler.go name_handler.go
    links_api/    list_handler.go manual_handler.go remove_handler.go
    jobs/         process_event.go poll_checks.go verify_hooks.go resync_issue.go
  chat/
    slack/        adapter.go verify.go events.go commands.go interactions.go blocks.go unfurl.go channels.go oauth.go
    teams/        adapter.go verify_jwt.go activities.go messageext.go cards.go channels.go convrefs.go oauth.go
    card/         card.go render.go                                 // provider-neutral Card
    audience/     resolve.go cache.go guard.go                      // internal vs external, Slack Connect
    routing/      routes_handler.go compile.go match.go dedupe.go post.go preview_handler.go runs_handler.go action.go
    threads/      link_handler.go outbound.go inbound.go map.go
    actions/      assign.go status.go priority.go
    commands/     create.go search.go assign.go link.go help.go
    intake/       slack_intake.go
    accounts/     link_handler.go callback.go sender.go
    jobs/         post.go outbound_comment.go inbound_event.go
```
Routing: `internal/integrations/<area>/routes.go` registers; middleware order `auth -> workspace ctx -> entitlement -> authz.Can -> handler`. Edge handlers use only `edge.Verify`.

### 8.2 Vault
```go
func (v *Vault) Seal(ctx context.Context, ws, id uuid.UUID, typ string, s Secrets) (Sealed, error) {
    dek, wrapped, kekID := v.kms.GenerateDataKey(ctx)           // 32 bytes
    nonce := randBytes(12)
    aad := append(append(ws[:], id[:]...), []byte(typ)...)
    ct := aesgcm(dek).Seal(nil, nonce, mustJSON(s), aad)
    zero(dek)
    return Sealed{Enc: append(nonce, ct...), DEKWrapped: wrapped, KEKID: kekID}, nil
}
```
Decrypted `Conn` cached per process 5 min keyed by `(id, config_enc_version)`; evicted on rotate/disconnect via pg `NOTIFY integrations_changed` (Lambda mode: cache 30 s).

### 8.3 Edge handler pseudocode
```go
func EventsHandler(w, r) {
  body := readLimited(r.Body, 5<<20)                       // 413
  intg, err := resolve(r, provider, body)                  // git: ?integration; slack: team_id,api_app_id; teams: tid,appid (JWT claims)
  if err != nil { return notFound(w) }
  ad := registry.For(intg.Type)
  d, err := ad.VerifyWebhook/VerifyRequest(...)            // before JSON parse
  if err != nil { receipt(rejected_signature); bumpInvalid(intg); return 401 }
  if slackURLVerification(body) { return challenge }       // Slack
  if !idem.Claim("intg:"+id, d.ID, 24h) { receipt(duplicate); return 200 }
  receipt(processed_pending, sha256(body))
  jobs.Enqueue("integrations.process_event", {intg, d, bodyRef}, GroupKey: groupKey(d))  // body > 64KB stored in S3
  return 202
}
```
`integrations.process_event` job: parse -> per-kind handler (git: 8.4; chat: 8.5), updates receipt status, `last_event_at`.

### 8.4 Git processing (key algorithm)
```go
func processGit(ev GitEvent, ig Integration) {
  repo := repoLinks.ByProviderID(ig.ID, ev.RepoProviderID)             // may be nil
  switch ev.Kind {
  case "push":     links.UpsertCommitAndBranch(ev) ; emit git_commit.pushed
  default (pr_*):  keys := keylink.ExtractAll(ev.PR.HeadBranch, ev.PR.Title, ev.PR.Body, repo.Shorthand)
                   issues := resolve(keys)                              // drops unknown/over 20
                   tx: for each issue: prev := links.Get(...) ; if stale(prev, ev) continue
                       link := links.Upsert(issue, ev.PR)               // ON CONFLICT (issue_id, integration_id, repo_full_name, kind, external_id) DO UPDATE ... WHERE git_links.last_event_at <= EXCLUDED.last_event_at
                       emit git_link.created|updated (+ git_pr.* once per PR with issue_ids)
                   unlinkRemovedKeys(ev.PR, issues)                     // key removed from title edit: keep link (manual-like) -- only branch-derived links are stable
}
```
Hot SQL (upsert):
```sql
INSERT INTO git_links (id, workspace_id, issue_id, integration_id, repo_link_id, provider, repo_full_name, kind, external_id, title, url, state,
  head_branch, base_branch, author_external, author_user_id, review_state, checks_state, checks_summary, link_source, opened_at, merged_at, closed_at, last_event_at)
VALUES (...)
ON CONFLICT (issue_id, integration_id, repo_full_name, kind, external_id) DO UPDATE SET
  title = EXCLUDED.title, state = EXCLUDED.state, review_state = EXCLUDED.review_state, checks_state = EXCLUDED.checks_state,
  checks_summary = EXCLUDED.checks_summary, merged_at = EXCLUDED.merged_at, closed_at = EXCLUDED.closed_at, last_event_at = EXCLUDED.last_event_at
WHERE git_links.last_event_at <= EXCLUDED.last_event_at
RETURNING id, (xmax = 0) AS inserted, state;
```
Gate read: `SELECT count(*) FROM git_links WHERE workspace_id=$1 AND issue_id=$2 AND kind='pr' AND state='merged' [AND provider = ANY($3)]` (partial index `... WHERE kind='pr' AND state='merged'`).

PR events emit through outbox in the same tx; the rules engine reacts to `git_pr.*` (trigger `git_pr_event`), which is how status mappings run (generated rules), so mapping latency = event dispatch (< 2 s p95).

### 8.5 Chat processing
- Slack events (`event_callback`): `message` (thread replies -> `threads.Inbound`; top-level in intake channel -> `intake`), `reaction_added` (intake), `link_shared` (unfurl), `app_uninstalled`/`tokens_revoked` (health -> `needs_reauth`), `channel_rename|archive|deleted|shared|unshared`, `member_left_channel`.
- Teams activities: `message` (commands, thread replies via `replyToId`), `invoke` (`composeExtension/submitAction`, `composeExtension/query`, `composeExtension/queryLink`, `adaptiveCard/action`), `conversationUpdate` (bot added -> store `chat_conversation_refs`, removed -> mark targets missing). JWT validated against Bot Framework OpenID metadata (cached 24 h), `aud` = bot app id, `serviceUrl` claim matches body.
- Outbound comment sync (`chat.outbound_comment` job, `group_key = integration:channel`):
```go
for _, l := range threads.ForIssue(ev.IssueID) where l.Direction != "in" {
   if ev.Source == provider && ev.OriginTag == "chat:"+l.IntegrationID { continue }       // echo
   aud := audience.Resolve(ctx, l)                                                          // RULE-28, cached
   if !threads.MayPost(ev.Comment, l, aud) { suppressed(...); continue }                    // RULE-23
   ref, err := adapter.Post(ctx, conn, OutMessage{Channel: l.ChannelID, ThreadID: l.ThreadID, Card: card.Comment(ev, aud)})
   tx: insert chat_thread_messages(thread_link_id, ref.ID, comment_id, 'out')
}
```
- Route action `notify_chat` (registered in F18):
```go
func (h ChatActionHandler) Execute(ctx, in ActionInput) ActionResult {
  route := routes.Get(in.Rule.ManagedByID); issue := in.Issue
  for _, t := range route.Targets {
     if reason := guard.Check(ctx, issue, t); reason != "" { suppressed(reason); continue }   // security level, visibility, audience, template safety
     claimed := dedupe.Claim(tx, route, issue, t, matchHash(issue))                           // RULE-32, same tx as outbox
     if !claimed { outcome(deduped); continue }
     if !ratelimit.Take("route:"+route.ID) { dedupe.Release(...); outcome(blocked_limit); continue }
     jobs.Enqueue("chat.post", PostPayload{Route, Issue, Target, Card}, GroupKey: t.Integration+":"+t.ChannelID)
  }
}
```
Dedupe SQL:
```sql
INSERT INTO channel_route_posts (workspace_id, route_id, issue_id, target_id, posted_at, match_hash)
VALUES ($1,$2,$3,$4, now(), $5)
ON CONFLICT (route_id, issue_id, target_id) DO UPDATE
  SET match_hash = EXCLUDED.match_hash, posted_at = now()
  WHERE $6 = 'every_match' AND channel_route_posts.match_hash IS DISTINCT FROM EXCLUDED.match_hash
RETURNING message_id, (xmax = 0) AS inserted;
```
(For `once_per_issue` an extra `NOT EXISTS (SELECT 1 FROM channel_route_posts WHERE route_id=$2 AND issue_id=$3)` precedes it under the advisory lock; row returned empty = deduped.)

Compile route -> rule (`routing/compile.go`): `ManagedSpec{Kind:"channel_route", Trigger: triggers(trigger_events), Scope: route.scope, Conditions: [text_match{combine, items}, filter], Actions: [notify_chat{route_id}], RunAs: system(owner for audit), Enabled: route.is_enabled}`; the route row and rule row are written in one tx; `channel_routes.rule_id` unique.

### 8.6 Transactions and outbox
- Connect/rotate/disconnect: one tx (row + secrets + outbox event + audit). Provider calls (health, hook registration) happen **before** commit for rotate/connect (validate), and **after** commit via job for hook registration (`git.register_hooks`; failures set `hook_status='missing'`).
- Edge handler: receipt + idempotency claim + job enqueue in one tx.
- Git upsert + events in one tx; chat post claim + outbox in one tx; provider send in job.

### 8.7 Jobs and schedulers (kinds registered in `job_kinds`)
| Kind | Trigger | Group key | Retry |
|---|---|---|---|
| `integrations.process_event` | edge | `git_pr:...` / `chat:{integration}:{channel}` | 5, exp. backoff 5 s .. 5 min |
| `integrations.health` | `tick-integrations` | `intg:{id}` | none (next tick) |
| `integrations.refresh_token` | scheduled per integration | `intg:{id}` | 4 |
| `integrations.expire_prev_secret` | 24 h after rotate | `intg:{id}` | 3 |
| `integrations.rewrap` | admin/ops | none | resumable |
| `integrations.expiry_warn` | `tick-daily` | none | 3 |
| `git.register_hooks`, `git.verify_hooks` (daily), `git.poll_checks` (2 min), `git.resync_issue` | connect/link, tick | `repo:{id}` | 5 |
| `chat.post`, `chat.outbound_comment`, `chat.inbound_event`, `chat.send_dm`, `chat.unfurl` | actions/events | `{integration}:{channel}` (1 msg/s) | 5 (Slack `429` -> `Retry-After`) |
| `chat.audience_sweep` | 15 min | `intg:{id}` | rechecks audience for targets used in last 24 h |

Slack tier limits: `chat.postMessage` 1/s/channel, `conversations.list` Tier 2 (cached 60 s per `q`), `users.info` Tier 4 (cached 10 min).

## 9. UI design

Feature folder `src/features/integrations/` (admin pages) and `src/features/integrations/issue-panels/` (exported to issue detail). Lazy routes under `/admin/integrations/*`, prefetch on hover (ADR-012). Server-driven pages use RTK Query; issue panels read the sync store.

### 9.1 Routes and components
| Route | Component | Props / data | States |
|---|---|---|---|
| `/admin/integrations` | `IntegrationsOverview` | `useListIntegrationsQuery` | loading skeleton cards; empty: cards "Not set up" with Connect; error + retry; forbidden: read-only banner if no manage atom |
| (card) | `IntegrationCard` `{integration, onConfigure}` | status chip (connected/degraded/error/needs_reauth/not_setup/disabled), scope, last event relative time, entitlement badge (locks with upgrade link), actions Configure/Rotate/Disconnect | `needs_reauth`: primary "Reconnect" |
| `/admin/integrations/git/new` | `GitConnectWizard` | steps: provider+variant -> auth (OAuth app or token; self-hosted URL + custom CA textarea) -> webhook (auto/manual: `WebhookInfoPanel` with copy buttons, secret shown once with countdown to dismiss) -> repos | each step validates via `POST test`; error codes mapped to i18n |
| `/admin/integrations/:id` | `IntegrationDetail` (tabs by type) | Git: `RepoLinksTable`, `RepoLinkDrawer` (team, branch format with live preview, target branch, shorthand), `HookStatusBadge` + "Verify"; Health: last checks timeline; Credentials: `RotatePanel`; Danger zone | |
| `/admin/teams/:id/git` | `GitTeamSettings` | repos, `StatusMappingEditor` (rows event -> status select; "never move backwards", "respect gates" (second confirm + `gate.manage` check), "only when all PRs merged"; "Reset to blueprint defaults") | optimistic off: PUT replaces; on 409 show diff reload |
| `/admin/integrations/chat/new` | `ChatConnectWizard` | Slack/Teams OAuth, scopes list shown before redirect, workspace/tenant name after, default internal channel picker, test message button | |
| `/admin/integrations/:id` (chat) | `ChatIntegrationDetail` | `ThreadSyncSettings` (enabled, "post internal comments" default off with explanation, "Allow staff to reply to customers with #customer or #external" default off with a one-line explanation of the tag rules), `CustomChatAppSettings` (visible only when `integrations.custom_chat_apps` is true; bring-your-own Slack/Teams app credentials, secret shown once), `UnfurlSettings`, `IntakeChannels` (links to intake sources UI of service desk), accounts linked count | |
| `/admin/channel-routing` | `ChannelRoutingPage` | list (`RouteRow`: name, scope, summary sentence, targets with audience chips, 24 h posts, health) | |
| `/admin/channel-routing/:id` | `RouteEditor` | `ScopePicker`; `TextConditionBuilder` (items list; per item field select Title/Description, operator select, chips input for words with "any of / all of" toggle, case/whole-word toggles; top combinator "Match ALL / ANY of these conditions" segmented); `FilterBuilder` (shared component from views); `TargetPicker` (integration -> channel combobox with search, audience chip auto-detected; Slack Connect shows locked "External (shared)" with warning); `TemplateEditor` (smart-value autocomplete; when any target external the picker lists only the safe subset and shows red inline error otherwise); `ThreadDedupeRate` (thread per issue, dedupe mode, rate limit); `PreviewPanel` (calls `/preview`: matches of the last 200 issues with highlighted matched text and rendered card per target); `RunHistory` tab | save disabled until valid; errors inline per field from `fields[]` |
| Preferences > Connected accounts | `ConnectedAccountsSection` | list/link/unlink | |
| Issue detail | `GitLinksPanel {issueId}` (list of PR rows: state icon, title, repo, review and checks chips, time; branch rows; commit rows collapsed), `CreateBranchButton`, `CopyBranchNameAction`, `ChatThreadsPanel {issueId}` ("Send to Slack/Teams", linked threads with direction and "include internal comments" switch hidden for external channels) | read from sync store entities `git_link`, `chat_thread_link` | loading skeleton only first ever; empty section hidden when no integration (no layout shift); forbidden hidden; offline: read cached, create-branch disabled with tooltip |

### 9.2 Sync store and local indexes
Entities read: `git_link` (by `issue_id`; local index `byIssue`, `prMergedByIssue`), `chat_thread_link` (by `issue_id`), `team` (names), `status` (mapping editor), `integration_summary` (bootstrap: `{id,type,status,team_id}` for repo picker availability and "has integration" checks; admins only). Written: none locally; mutations are server-confirmed. Filter field "has PR / PR state / checks" (list views) uses the local `git_link` index when the issue set is local; server fallback `GET /v1/issues?filter=git.pr_state...` (owned by issues search; F20 provides the index).

### 9.3 Mutations
| Action | Optimistic | Rollback |
|---|---|---|
| Create branch | no (provider call); button shows inline progress, then row appears via delta | toast with provider message and retry |
| Copy branch name | local, pure function `branchName(issue, repoLink)` shared with server (same test vectors) | n/a |
| Manual link / unlink | link: server-confirmed; unlink: optimistic remove with undo toast (30 s tombstone not re-created) | restore row |
| Thread sync switches | optimistic | revert + toast |
| Route enable/disable | optimistic toggle | revert |
| Route/mapping save | pessimistic (validation heavy) | inline errors |
| Rotate / disconnect | pessimistic with confirm dialog typing the integration name for disconnect | |

### 9.4 Keyboard, a11y, responsive
- Shortcuts (`08-keyboard-shortcuts.md`): `Mod+Shift+.` copy branch name (issue scope, request Q6); admin pages use the command menu (`Mod+K` -> "Integrations", "Channel routing", "Create branch for this issue", "Link Slack thread"); `Esc` closes drawers; in `TextConditionBuilder` `Enter` adds a word chip, `Backspace` on empty input removes the last chip, `Mod+Enter` saves.
- a11y: cards are `article` with status text (not color only); builder rows are `role=group` with labelled fields; chips are a listbox with roving tabindex; segmented ALL/ANY is a radiogroup; secret display uses `aria-live=polite` copy confirmation; hook/health badges include text; focus returns to the trigger after drawers close.
- Responsive: overview cards 1/2/3 columns; route editor stacks, preview panel becomes a tab below 900 px; issue panels collapse to icon rows on mobile; wizards are full-screen sheets on mobile.
- Smoothness (ADR-012): admin pages are server-driven (skeletons allowed on first load); issue panels never spinner (local data); animations 120-180 ms, transform/opacity only, `prefers-reduced-motion` respected; route list virtualised above 100 rows; preview renders max 50 cards.
- Shadow DOM: provider OAuth redirects use `window.location` to the API callback then back to the module route (no popups relying on host `window.opener`); copy buttons use `navigator.clipboard` with a fallback `textarea` inside the shadow root; combobox/popovers render in the module's portal root inside the shadow root; no host storage keys.
- i18n keys (prefix): `integrations.overview.*`, `integrations.status.*`, `integrations.git.*` (wizard, hook states, mapping events: `git.event.pr_opened` ...), `integrations.chat.*` (audience: `chat.audience.internal|external|shared_warning`), `route.*` (builder: `route.cond.field.title`, `route.cond.op.contains|not_contains|starts_with`, `route.combine.all|any`, `route.preview.*`), `issue.git.*`, `issue.chatThread.*`, plus the error keys in RULE-38. Pseudo-locale must not truncate chips or segmented controls.

## 10. Work units

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| F20-U01 | Contract, schemas, DTOs | docs/api | | `contract/integrations.yaml`, `internal/integrations/api/types.go` | none | spectral lint passes; schemas generate DTOs; examples validate | S | all |
| F20-U02 | Seed, fixtures, provider mocks | infra | | `internal/integrations/testkit/{github,gitlab,bitbucket,slack,teams}mock.go`, `testdata/webhooks/*.json`, `testdata/integrations/seed/integrations_dev.sql` | U01 | mocks serve OAuth, repos, branch, webhook payloads (>= 6 per provider incl. signatures); used by every integration test | M | U03-U06 |
| F20-U03 | Adapter registry + descriptor | api | | `internal/integrations/adapter/*.go` | U01 | register/lookup; descriptor drives UI capability flags; contract test for interface fakes | S | U04 U05 U06 |
| F20-U04 | Vault (envelope), rotation, rewrap | api | | `internal/integrations/vault/*.go` (and migration Q1 in the platform migrations folder owned by this unit) | U01 | seal/open round-trip with wrong AAD failing; no secret in logs (static + runtime test); rewrap idempotent; local KEK mode | M | U03 U05 U06 |
| F20-U05 | safehttp (SSRF, CA, pinning) | api | | `internal/integrations/safehttp/{errors,service_client,service_dialer,service_ssrf,service_ca,service_body,service_breaker,service_failed,service_host,service_redirect,service_retry,service_tls}.go` | none | blocks metadata IP, rebinding test, redirect to private blocked, custom CA works, allow-list CIDR honoured | M | U03 U04 U06 |
| F20-U06 | Health state machine + jobs | api | | `internal/integrations/health/*.go`, `internal/integrations/jobs/{health,refresh_token,expiry_warn}.go` | U03 U04 | transitions per RULE-4 table-driven; single event per transition; backoff schedule | M | U05 |
| F20-U07 | Connect/callback/rotate/test/disconnect/list API | api | | `internal/integrations/conn/*.go` | U03 U04 U05 | endpoints per contract; limit 402; state single-use; idempotent connect; audit events | L | U08 |
| F20-U08 | Inbound edge (verify, receipt, dedupe, enqueue) | api | | `internal/integrations/edge/*.go`, `internal/integrations/jobs/process_event.go` | U03 U04 | signature reject before parse; 413; duplicate -> 200; unknown integration indistinguishable; receipts written | M | U07 |
| F20-U09 | GitHub adapter | api | | `internal/integrations/git/github/*.go` | U03 U05 U08 | all `GitAdapter` methods vs mock; Enterprise base URL; hook register; checks aggregation | L | U10 U11 |
| F20-U10 | GitLab adapter | api | | `internal/integrations/git/gitlab/*.go` | U03 U05 U08 | MR hook, pipeline hook, approvals; self-managed with CA | L | U09 U11 |
| F20-U11 | Bitbucket adapter (Cloud + Server) | api | | `internal/integrations/git/bitbucket/*.go`, `internal/integrations/git/bitbucketserver/*.go`, `internal/integrations/jobs/poll_checks.go` | U03 U05 U08 | PR events, commit statuses, Server polling | L | U09 U10 |
| F20-U12 | Key linker + links upsert + reader | api | | `internal/integrations/git/keylink/*.go`, `internal/integrations/git/links/*.go` | U08 | RULE-10..14, 16 vectors (>= 60); stale event drop; tombstone; reader used by gate test | M | U13 |
| F20-U13 | Repo links + hook mgmt | api | | `internal/integrations/git/repos/*.go`, `internal/integrations/jobs/{register_hooks,verify_hooks}.go` | U09 U12 | link/unlink/verify per contract; `hook_status` events; auto vs manual | M | U12 |
| F20-U14 | Status mapping compile + API | api | | `internal/integrations/git/mapping/*.go` (and migration Q2 in the platform migrations folder owned by this unit) | U12 F18 `rules.Managed` | PUT replaces atomically; never-backwards, require_all_merged, gate-blocked outcome tested end to end | M | U15 |
| F20-U15 | Branch name + create branch + manual links | api | | `internal/integrations/git/branch/*.go`, `internal/integrations/git/links_api/*.go` | U09 U10 U11 U12 | name vectors; ambiguity 409; idempotent existing branch; manual URL parser for 3 providers | M | U14 |
| F20-U16 | Chat card model + renderers | api | | `internal/integrations/chat/card/*.go` | U03 | golden JSON for Block Kit and Adaptive Card; external variant has no buttons | M | U17 U18 |
| F20-U17 | Slack adapter (install, verify, events, channels, post) | api | | `internal/integrations/chat/slack/*.go` | U03 U05 U08 U16 | signature v0 +-5 min; url_verification; channel list pickers; Connect detection | L | U18 U19 |
| F20-U18 | Teams adapter (bot JWT, activities, convrefs, channels) | api | | `internal/integrations/chat/teams/*.go` (and migration Q4 in the platform migrations folder owned by this unit) | U03 U05 U08 U16 | JWT validation incl. `serviceUrl`; proactive post; message extension | L | U17 |
| F20-U19 | Audience + safety guard | api | | `internal/integrations/chat/audience/*.go` | U17 U18 | RULE-28..30 table tests; recheck before post; level binding | M | U20 |
| F20-U20 | Account linking + Sender (DMs) | api | | `internal/integrations/chat/accounts/*.go` | U17 U18 | link flows; tenant membership check; `Sender` contract with dispatcher | M | U19 |
| F20-U21 | Commands + message action + modals | api | | `internal/integrations/chat/commands/*.go`, `internal/integrations/chat/actions/*.go` | U17 U18 U20 | 3 s ack; create as linked user; idempotent per message; unlinked prompt | L | U22 |
| F20-U22 | Thread sync (outbound, inbound, map) + migration Q3 | api | | `internal/integrations/chat/threads/*.go` | U19 U21 | echo suppression; internal never to external; inbound visibility rules; edit/delete handling | L | U21 |
| F20-U23 | Unfurl + interactive buttons | api | | `internal/integrations/chat/unfurl/{slack_unfurl,teams_messageext}.go`, `internal/integrations/chat/buttons/*.go` | U19 U21 | minimal unfurl rules; button authz as linked user; conflict refresh; gate message | M | U22 |
| F20-U24 | Slack intake listener | api | | `internal/integrations/chat/intake/slack_intake.go` | U17 U20 05 intake_sources | reaction/message/mention; stub requester; idempotent | M | U22 U23 |
| F20-U25 | Channel routing: compile, match, dedupe, post, API | api | | `internal/integrations/chat/routing/*.go` | U19 F18 hooks | RULE-31, 32, 33; CRUD, preview, runs per contract; exactly once with worker retry | L | U22 |
| F20-U26 | Admin UI: overview, git wizard, repo links, mapping editor | ui | | `src/features/integrations/{overview,git}/**` | U07 U13 U14 | all states; hook badge; secret shown once; a11y axe clean | L | U27 U28 |
| F20-U27 | Admin UI: chat wizard, detail, accounts, intake links | ui | | `src/features/integrations/chat/**`, `.../accounts/**` | U07 U17 U18 U20 | pickers, audience chips, test message | M | U26 U28 |
| F20-U28 | Admin UI: channel routing builder + preview | ui | | `src/features/integrations/routing/**` | U25 | text builder keyboard flow; external-unsafe template error; preview highlighting | L | U26 U27 |
| F20-U29 | Issue panels (git links, create branch, chat threads) + store entities | ui | | `src/features/integrations/issue-panels/**`, sync entity registration | U12 U15 U22 F26 | no spinner on local data; copy-branch shortcut; hidden when no integration | M | U26 |
| F20-U30 | Contract tests | test | | `test/contract/integrations_test.go` | U01 + each API unit | every operation validated against `contract/integrations.yaml` incl. problem codes | M | all |
| F20-U31 | E2E + security suite | test | | `e2e/integrations/*.spec.ts`, `test/security/integrations_test.go` | U26-U29 | scenarios of section 11 green in CI against mocks (Floci/docker) | L | none |
| F20-U32 | Docs | docs | | `docs/integrations/{git,slack,teams,routing}.md` | all | setup guides incl. required provider scopes and self-hosted notes | S | all |
| F20-U33 | Sync providers for integration and chat thread link | api | | `internal/integrations/syncprov/{integration,chat_thread_link}.go` | U12 U22 F17-U14 | Registers `syncapi.Provider{Type, Bootstrap, Hydrate, Coarse}` for Integration (admins only) and ChatThreadLink (issue-scoped) with `authz.SQL` / S1 / customer projection in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test per entity: leak matrix (S1, customer, guest, team change) and Hydrate(500 ids) p95 < 120 ms | M | F17-U14 |
| F20-U34 | Chat inbound visibility tag parser and permission gate | api | | `internal/integrations/chat/visibility/{parse,gate,notice}.go`, `internal/integrations/chat/visibility/parse_vectors_test.go` | F20-U22, F20-U20 | RULE-24: >= 40 vectors (case variants, leading whitespace/mention, tag mid-message ignored, conflicting tags, quoted/code tag, empty after strip); external only with internal author + `issue.comment.external` + `allow_external_replies` + customer_shared issue; every failure -> internal with one notice; audit `security` row; same results as F16 composer toggle contract test | M | F20-U35 |
| F20-U35 | `allow_external_replies` link flag + custom chat app setting | api | | `internal/integrations/chat/linkflags/link_flags.go`, `internal/integrations/chat/apps/custom_app.go`, `internal/integrations/chat/apps/custom_app_test.go` | F20-U22, F20-U17, F20-U18, Q8, Q9 | PATCH link toggles flag with audit; shared instance app is default; custom app credentials accepted only when `integrations.custom_chat_apps` true (else 403 `custom_app_disabled`), always allowed on on-prem profile; secrets via `integrations.Get` only | M | F20-U34 |
| F20-U36 | UI: tag explainer and custom app settings | ui | | `src/features/integrations/chat-tags/{ExternalRepliesToggle,TagHelp}.tsx`, `src/features/integrations/chat-apps/CustomChatAppSettings.tsx` | F20-U27, F20-U35 | toggle with explanation and tag examples; custom app panel hidden unless enabled; en + de strings; axe clean | S | F20-U34 |
| F20-U37 | CRM adapter type for Salesforce and HubSpot (framework reuse) | api | | `internal/integrations/crm/{adapter,descriptor,oauth_flow}.go`, `internal/integrations/testkit/crmmock.go` | F20-U03, F20-U05, F20-U08 | `CRMAdapter` registered via the registry; descriptor (auth `oauth_pkce`, entitlement `crm_<system>`, required scopes, capabilities pull/push/webhook) drives the UI card; shared OAuth state, vault, safehttp and health state machine reused (no copies); mock CRM OAuth server for tests; contract enum includes `salesforce`, `hubspot` | M | F20-U09 |
| F20-U38 | UI: Connected accounts rows for Slack and Microsoft Teams (personal link, unlink, attribution) | ui | | `src/features/preferences/connected/{SlackRow,TeamsRow}.tsx` | F20-U17, F20-U18, F26-U21 | spec `ui/preferences.md` Connected accounts; link starts the OAuth or bot-consent flow; unlink keeps past attribution; rows hidden when the integration is not installed | S | none |

**As built (batch 9, F20-U05 `safehttp`, `draqen-api` PR #71, merge `cbc81e67`; security unit, three review rounds):** package `internal/integrations/safehttp`; requirements unchanged. Files are `service_client.go`, `service_dialer.go`, `service_ssrf.go`, `service_ca.go` and helpers (8.1 names `client.go`, `dialer.go`, `ssrf.go`, `ca.go`; the lint rejects them; owner-approved Dec 5 2026, batch 44, B44-18 (B9-8): the lint rule stays and the unit row was corrected to the allowed names; the 8.1 layout still shows the old names). The allow-list `integrations.private_host_cidrs` unblocks RFC 1918 and ULA only (strictest reading of RULE-5); further ranges are always denied (listed in the PR body); the dial is pinned to the vetted address and re-checked at the socket. Compressed responses are **refused** (`ErrEncoding`, every request asks for `identity`), not decoded. A redirect response carrying a live `Retry-After` is returned to the caller unfollowed and the host is gated until the wait ends. Transport, TLS and body-read errors carry fixed reasons only. Gates are bounded to 256 hosts; a live gate is never evicted. **Open owner questions:** the allow-list scope (loopback or link-local unblockable would be a new decision); when 256 gates are live, one shared overflow gate **over-blocks** every host without a slot until the longest such wait ends; whether manual redirect continuation should carry an origin and redirect-count token (the caller that follows a returned 3xx decides about a cross-host `Location`); breaker and response-cap values (chosen here, not specified); the exported names are unapproved; operators lose peer addresses in error values unless a redacted log field is approved; F19-06 holds a second SSRF sender (two implementations of one rule). Evidence: `review/wave1-batch9/F20-U05.md`, `-R2`, `-R3`, `-RESOLUTION` (71 of 71 mutations killed).

## 11. Test plan

**Unit.** Key extraction vectors: `dq-123`, `DQ-123-fix`, `feature/DQ-9_x`, `xDQ-12` (no), `DQ-1234567` (7 digits ok), `DQ-12345678` (no), 21 keys in one title (20 cap), alias team key, shorthand on/off. Branch name: unicode title `Ünïcode ß fix!`, 300-char title, `{type}` and `{assignee}` tokens, invalid ref sequences. Checks aggregation matrix. Text matching: ALL vs ANY across items and values, `not_contains` any/all, whole word `refund` vs `refunds`, Turkish `İ` casefold, empty description. Never-backwards ranks. Webhook signature for each provider including previous secret and truncated/empty signature. Vault: wrong AAD, tampered ciphertext, nonce uniqueness over 1e6 seals.

**Contract.** Every operation in `contract/integrations.yaml` against the running server with the mocks; problem codes `entitlement_required`, `integration_auth_failed`, `integration_host_blocked`, `repo_link_ambiguous`, `chat_audience_external`, `conflict`, `gate_failed`.

**Integration (docker/Floci + provider mocks).** (1) GitHub connect by token -> link repo -> `pull_request.opened` with `DQ-5` in branch -> `git_link.created`, status mapped to Code Review by actor `integration` -> `closed merged=true` -> mapped to Code Merged, gate `pr_merged` satisfiable. (2) Same event delivered twice and out of order -> one link, final state correct. (3) PR with two issue keys and another open PR on one: `require_all_merged` blocks the move for that issue. (4) Rotation: regenerate webhook secret; old secret accepted <24 h, rejected after. (5) Slack: install, route "title contains any [refund, chargeback] AND description contains chargeback" posts once for create, not again for update (`once_per_issue`), again for `every_match` only if matched text changed. (6) Channel flips to Slack Connect between saves: post blocked, target external, route paused. (7) Thread sync: external comment out; internal comment not out by default; internal out when flag on in internal channel; never to external channel; inbound reply in internal channel creates internal comment; echo not re-posted. (8) Slash command with unlinked user returns link prompt; linked user creates issue; duplicate message action returns same issue. (9) Button "set status" hitting a `pr_merged` gate returns ephemeral gate message. (10) Teams proactive message after bot removal -> targets `channel_missing`, route health `paused_broken_target`. (11) Plan limit: 2nd integration on Free -> 402.

**Security.** Tenant isolation: a Slack event with team id of workspace B delivered to A's integration id fails verification (secrets differ) and cannot write; same payload to B's creates nothing in A. IDOR: `GET /v1/integrations/{id}` and repo-link/route ids from another workspace -> 404 under RLS; chat buttons with a forged `issue_id` of another workspace denied by authz. Visibility: customer/guest tokens get 403 on every endpoint; viewer without team membership cannot see private team's repo links; restricted issue never unfurled or posted unless bound (S1 fuzz over `chat.post`, unfurl, DM, `/draqen search`). Injection: SSRF suite (metadata IP, `localhost`, decimal/hex IP, DNS rebinding, redirect to private, IPv6 mapped) on `base_url`, provider-supplied URLs and hook URLs; Slack mrkdwn/Block Kit injection in issue title (`<!channel>`, `<@U1|x>`, link spoofing) is escaped; Teams card text sanitised; HMAC timing (constant time) test; replay of Slack request older than 5 min rejected; secrets absent from logs (grep test on captured output), responses, audit rows and traces; template smart value `{{issue.internal_notes}}` rejected for external target; ReDoS: values treated as literals (no regex compile of user input). Rate limits on edge per integration (600/min) and body cap.

**Performance.** Webhook edge: p95 < 150 ms ack (verify + receipt + enqueue) at 50 req/s per integration; `process_event` p95 < 300 ms for a PR with 5 keys; PR -> status mapped p95 < 2 s end to end; route evaluation adds < 5 ms per `issue.updated` for a workspace with 100 routes (pre-filter by scope index, text match short-circuit); `GET /v1/integrations` < 50 ms; `GET issue git-links` served from sync store (0 network), server fallback < 30 ms; gate read < 5 ms with the partial index at 1M `git_links` rows.

**Accessibility.** axe on all admin pages; keyboard-only completion of connect wizard and route builder; screen reader names for chips and ALL/ANY; contrast of status chips; reduced motion.

**i18n.** Pseudo-locale (+40% length, accents) on builder and cards; RTL smoke on admin pages; Slack/Teams messages rendered in workspace locale (`locale: workspace`) with fallback `en`.

**Migration.** Q1/Q2/Q5 `ALTER`s idempotent and backwards compatible; Q3/Q4 create with RLS FORCE and policy test; rollback script drops new tables only; seeds do not duplicate Software blueprint mappings.

## 12. Observability

- Log fields: `ws`, `integration_id`, `provider`, `delivery_id`, `event_kind`, `receipt_status`, `repo`, `issue_ids`, `route_id`, `channel_id`, `outcome`, `duration_ms`, `request_id`. Never: tokens, secrets, signatures, message bodies, issue titles (use ids).
- Metrics: `integrations_edge_requests_total{provider,result}`, `integrations_edge_latency_seconds`, `integrations_event_process_seconds{provider,kind}`, `integrations_event_lag_seconds` (provider event time -> processed), `integrations_health_state{type,status}`, `integrations_provider_calls_total{provider,op,code}`, `integrations_provider_429_total`, `git_links_upserts_total{state}`, `git_stale_events_dropped_total`, `git_status_mapping_runs_total{outcome}`, `chat_posts_total{provider,audience,outcome}`, `chat_suppressed_total{reason}`, `chat_route_evaluations_total`, `chat_route_posts_dedupe_total`, `chat_unfurl_total{shown}`, `chat_command_latency_seconds`, `integrations_secret_seal_total`, `integrations_ssrf_blocked_total`.
- Traces: span per edge request (`verify`, `receipt`, `enqueue`), per job, per provider call (attributes: provider, op, status; no URLs with tokens).
- Alarms: edge 5xx > 1% 5 min; `rejected_signature` spike (> 50/10 min per integration) -> page low; event lag p95 > 60 s; any `integrations_secret_unreadable`; health `error` count growth; Slack/Teams `429` sustained 10 min; `ssrf_blocked` > 0 on internal destinations (security channel); jobs dead-letter for `chat.post`/`integrations.process_event`.
- Dashboard `integrations_health` (catalogue store name): per-integration status, last event, error count, lag, route post volumes, suppression reasons.

## 13. Rollout

- Entitlement keys: `integrations_git`, `chat_integrations` (Free), limit `integrations.max_count` (Free 1, Pro 3, Plus/Ent unlimited), `slack_intake` (Plus), `slack.workspaces.max`, `slack.private_channels`, `chat_channel_config`, `chat.teams_tenants.max` (Enterprise).
- Feature flags (instance): `integrations.git`, `integrations.slack`, `integrations.teams`, `integrations.channel_routing`, `integrations.private_hosts` (on-prem allow-list). Kill switches (per workspace, admin): integration `status='disabled'` stops processing (receipts `ignored`), route disable, global `chat.post_enabled=false` (instance) drops all chat posts with `suppressed`.
- Order: 1 framework (U03-U08) -> 2 GitHub + key links + gate (internal dogfood) -> 3 GitLab/Bitbucket -> 4 Slack (notifications, routes, commands) -> 5 Teams -> 6 intake. Each step behind its flag.
- Migrations Q1-Q5 before any code path; no backfill; blueprint mapping seeds already exist.
- Provider app registrations (Slack app manifest, Teams app package, bot registration) ship in `deploy/integrations/` with scopes: Slack bot `chat:write, commands, channels:read, groups:read (only with private entitlement), im:write, users:read, users:read.email, links:read, links:write, reactions:read, channels:history, groups:history`; Teams RSC permissions `ChannelMessage.Read.Group` (replies), `TeamMember.Read.Group`; Git scopes `repo` (or fine-grained: Contents write only for branch creation, PRs read, Webhooks write, Metadata read), GitLab `api`, Bitbucket `repository:write, pullrequest, webhook`. Provide a read-only scope variant (branch creation disabled) as an admin option (`config.capabilities.create_branch=false`).
- Docs to update: `ui/admin-integrations.md` (webhook URL shape, 202/302 flows), `08-keyboard-shortcuts.md` (Q6), `catalogs/events.md` (merge addendum F20), `12-api-conventions.md` section 11 (events URL `?integration=`, 5 MB cap exception), admin guides U32.

## 14. DECISIONS-NEEDED

| ID | Question | Options | Default used here | Impact if wrong |
|---|---|---|---|---|
| D-F20-1 (ANSWERED Nov 17: shared app per instance; custom app optional) | Who owns the Slack/Teams app registration? | (a) one Draqen-instance app, workspaces install it; (b) each workspace brings its own app | (a) default; (b) allowed when instance admin enables `integrations.custom_chat_apps` (on-prem always) and via `oauth_app` in connect | (b)-only would add friction for cloud tenants; (a)-only blocks air-gapped on-prem |
| D-F20-2 (ANSWERED Nov 17: internal by default; `#internal` -> internal, `#customer`/`#external` -> external with permission and link flag; ambiguous -> internal) | Inbound chat replies from an internal channel | `internal` default plus start-of-message tags | tags per RULE-24 | a staff member mistypes a tag and the comment stays internal (safe); a customer-visible reply needs three conditions |
| D-F20-3 | GitHub App (`app_install`) support | launch vs post-launch | post-launch; launch supports OAuth app and token | Enterprise customers wanting installation tokens must use PAT/OAuth meanwhile; table column already allows it |
| D-F20-4 | Auto-link by key from repos not linked to any team | link vs ignore | link when the integration matches (RULE-11) | Noisy links from unrelated repos in the same org; mitigated by `config.org` allow-list |
| D-F20-5 | Auto-link Slack user to Draqen user by verified email | allow vs never | never (RULE-20) | More manual linking steps; avoids Slack Connect spoof |
| D-F20-6 | F18 hooks required: `rules.Managed.Upsert`, condition node `text_match`, action `notify_chat`, trigger `git_pr_event`, actor `integration` with `origin_tag` | F20 builds them inside F18 vs F18 exposes registries | registries owned by F18, F20 registers (Q7); if absent at U14/U25 start, F20 ships a thin in-package evaluator behind the same interface | Schedule slip of U14/U25 |
| D-F20-7 | Edge body cap for `/events` | 1 MB (convention) vs 5 MB | 5 MB for `/v1/integrations/*/events` only (GitHub push payloads up to 25 MB are rejected with 413 and a receipt; admin sees "payload too large" on repo health) | Large pushes lose commit-key links; PR events unaffected |
| D-F20-8 | Teams intake (channel watching) | message action only vs channel watcher | message action only (05 `intake_sources.kind` has no `teams`, D-sd-15) | Teams customers lack channel-based intake |
| D-F20-9 | Unfurl on external channels | none vs minimal vs full | minimal (key only) | Less useful but leak-free; full requires viewer identity |
| D-F20-10 | Bitbucket Server checks | poll vs require plugin | poll every 2 min for open PRs | Up to 2 min stale checks, extra provider load |

## 15. Definition of done

- [ ] All 32 units merged; `contract/integrations.yaml` linted and contract tests green for every operation.
- [ ] Secrets provably absent from logs, API, events, audit and traces (automated grep + static test).
- [ ] SSRF suite green for connect, hooks and provider-supplied URLs; custom CA works for self-hosted GitLab, GHE, Bitbucket Server fixtures.
- [ ] Webhook verification for all providers incl. rotation overlap; replay/duplicate/out-of-order tests green.
- [ ] Key linking vectors (>= 60) green; `pr_merged` gate passes/fails correctly using only local data; status mapping never moves backwards, respects gates, shows actor as the integration.
- [ ] Create branch works for GitHub, GitLab, Bitbucket (cloud and server) against mocks; idempotent; ambiguity handled.
- [ ] Slack and Teams: install, test message, commands, message action, thread sync, unfurl, buttons, DMs, Slack intake all green end to end with mocks.
- [ ] Channel routing: ALL/ANY semantics, once-per-issue under retries, rate limit, preview, run history, external-unsafe template rejection, Slack Connect audience flip handled.
- [ ] Internal comments and restricted issues never reach external channels (fuzz over every send path green).
- [ ] Plan limits and entitlements enforced; kill switches work; health states and notifications verified.
- [ ] UI: all states, keyboard flows, axe clean, pseudo-locale, mobile layout; issue panels use the sync store with no spinners for local data.
- [ ] Observability metrics, alarms and `integrations_health` dashboard live; addendum `F20-events.md` merged into the catalogue; docs updated.

### Batch 27 note: Asks and Connected accounts (Nov 24 2026)
Observed Linear **Asks** (anyone, including non-members, submits through Slack forms or a custom email address, each linked to a team and template) was read, in the Nov 24 batch, as covered by intake (an interpretation that is not confirmed, see the Dec 4 2026 note below): email-to-ticket (F16, `intake_sources` per address with team and template), Slack and Teams create-from-message and channel routing (this doc), customer portal. No new unit was added in that batch; the name "Asks" stays a catalog alias (G6). Dec 4 2026 note: this coverage-by-intake reading is a historical proposed interpretation of the Nov 24 batch, not an answer to the open internal-request questions Q-ITSM-1 (object model), Q-ITSM-2 (intake configuration and plan) and Q-ITSM-4 (forms and templates); see the ITSM boundary note at the top of this file and `review/stage1/DECISION-REGISTER.md`. Whether intake covers internal requests, and whether additional units are needed, is not confirmed; the approved scope (internal request intake, forms and templates, triage, routing, rotation and appropriate on-call provider integration, CAP-ITSM-2) is unchanged. Connected accounts rows for Slack and Teams: F20-U38, `ui/preferences.md`.
