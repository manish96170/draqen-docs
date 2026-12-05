# F16 Support desk workspace and email channel

Status: draft for build (conventions v2). Modules: `internal/desk/*` (queue, presence, composer, canned, macros, csat, merge hook, intake) and `internal/email/*` (inbound, outbound, providers, threading, suppression, domains, templates). UI: `src/features/support-desk/`, `src/features/support-admin/`.
Phase: 1 for the agent queue, canned responses, macros and the two-way email channel (catalogue G3, G8, G9 per `04-phases.md` Phase 1) and Phase 2 for CSAT (G10); the earlier header "Phase: 2 (service desk launch)" is superseded. Phases are build waves inside one launch, not separate releases. Release boundary with its neighbours: F14 (customers, contacts, tiers, customer shell) is consumed here through `customers.ResolveSender`; F15 (SLA policies, calendars, clock engine) is consumed through `sla.Engine.Recompute`; the confirmed long-term capability (owner brief of Stage 1, Dec 4 2026) "full customer service desk" (owner-approved) is specified by F14 + F15 + F16 + F13 and covers **external customer support tickets** only. Internal workplace and IT requests (the Linear Asks equivalent) are a distinct, owner-approved parity concept (Owner-approved, Dec 4 2026, CAP-ITSM-1) whose detailed requirements are Missing specification (see F09 and `00-vision.md`); an internal request reuses these intake sources as an issue in triage with the same workflow and issue key (owner-approved Dec 5 2026, batch 44, B44-16; plan placement to be set later); whether it also reuses this queue and the email channel is not decided (owner question; Q-ITSM-3 to Q-ITSM-8 stay open). Separate native ITSM modules (incident, problem, change, CMDB, IT asset management, full service catalogue, enterprise on-call platform) are an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026). Entitlements: `service_desk`, `canned` (Pro), `csat` (Plus), `email_channel` (Pro basic).
Addenda: `catalogs/addenda/F16-permissions.md` (3 atoms), `catalogs/addenda/F16-events.md` (6 events, 2 amendments).

## 1. Summary and scope

The agent-facing half of the service desk: the SLA queue, claiming, collision warning, the agent composer, macros, ticket merge, CSAT, and the two-way email channel that feeds and answers tickets.

**In scope**
- Queue views per team (`/teams/:key/queue`): the 5 system views of `05` 9.1, keyset lists, "claim next", `I` claim, optional round-robin auto-assign, bulk assign.
- Presence heartbeat and collision warning (`presence` UNLOGGED table, 30 s TTL, plus "replied within N s" check).
- Agent composer: external reply vs internal note, canned responses (`/`, `Mod+Shift+Space`) with merge fields rendered server side, translate-my-reply preview, attachments, send and set status, follow-up reminder (06 `reminders`), draft retention.
- Canned responses and categories (library CRUD, translations), macros (CRUD, validate, atomic run, usage stats).
- Ticket merge with undo window (API, UI; storage `issue_merges` is 02's; F16 provides the `MergeHook`).
- CSAT: templates, enablement per workspace/team (default off), scheduling after Resolved, email link, in-ticket prompt, public token endpoint, results/drill-down/export.
- Email channel: support addresses, provider adapters (SES, SMTP, SendGrid, Mailgun), inbound via SES and IMAP, threading, stub users, attachments, bounces/complaints/suppression, loop protection, quarantine, domain verification (SPF/DKIM/DMARC), email templates per event and language.
- Intake sources: `email`, `form`, `slack`, `api`.

**Out of scope**: customers/contacts/tiers/health (F14 customers; this feature only consumes `customers.ResolveSender`), SLA engine (F15 `sla` module; consumed through `sla.Engine.Recompute`, F15 has no `Stop`), the generic issue/comment services (02), translation providers (06 `translate`), notification delivery for non-ticket mail (06; it calls our `EmailSender`), Teams intake (D-sd-15), anonymous forms, voice/chat channels, Microsoft Graph / Gmail API inbound (IMAP covers them in v1).

**Launch scope**: everything above except SendGrid and Mailgun inbound webhooks (they are outbound + bounce webhook adapters only) and CSAT export (ships with Plus).

Links: `ui/customers-support.md`, `data-model/05-service-desk.md` (sections 5, 6, 7.4, 7.6, 8, 9.1, 13), `data-model/02-issues-core.md` 3.26a, ADR-004 (queue/jobs), ADR-008, ADR-009 (i18n), ADR-011 (serverless), ADR-012 (sync/smoothness).

## 2. Dependencies

### 2.1 Consumed

| Module | Interface | Assumption |
|---|---|---|
| F04 issues | `issues.Service.CreateTx(ctx, tx, actor, CreateInput, WriteOptions) (*Issue, CreateResult, error)`; assignment and transitions through `issues.Service.PatchTx(ctx, tx, actor, ref, PatchInput{assignees / status_id}, WriteOptions{Source})` (F04 has no `Assign`/`Transition`; claim = PATCH assignees); `Tx` variants are **F04-U31**; comments: F05 `comments.Service.Create(ctx, actor, issueID, CreateInput) (*Comment, []Warning, error)` (F05 2; own transaction) and the caller-tx variant `CreateTx(ctx, tx, actor, issueID, in)` (**F05-U27**, INTEGRATION-REPORT) | gates, field configs, `issue.*`/`comment.created` events and `sla.Recompute` hook run inside; `CommentInput.Source in (ui,api,email,macro,canned)`, `EmailMessageID`, `OriginalBodyJSON` (request F16-R2) |
| F04 `issue_merges` | `issues.Service.Merge(ctx, actor, sourceRef, targetRef, WriteOptions) (*IssueMerge, error)` and `UndoMerge(ctx, actor, sourceRef)` call back `desk.MergeHook` (F04 `MergeHook{Merge, Undo}`) | table 3.26a; undo window `issues.undo_window_hours` |
| 01 authz | `authz.Can(ctx, actor, atom, scope) error`; `authz.VisibleIssues(actor) sqlx.Fragment` | internal-only atoms reject customer/guest |
| 01 members | `members.CreateStub(ctx, tx, email, name) (userID)`; `members.AddCustomerMember(ctx, tx, userID, customerID *uuid)` | R9 stub users, never seats (Q-1/Q-2 of 05) |
| F14 customers | `customers.ResolveSender(ctx, tx, email) (ContactMatch{CustomerID, ContactID, UserID *uuid, CreateAllowed bool})`; `customers.EnsureContact(ctx, tx, customerID, email, name) (ContactID, UserID)` | by `customer_contacts.lower(email)` then `customer_domains` |
| F15 SLA | `sla.Engine.Recompute(ctx, tx, RecomputeInput{IssueID, Cause, At, Comment})` (F15 section 2.2; no `Stop`: use `CauseDeleted`; the SLA engine is F15, not F17) | in-transaction (D-sd-5) |
| 03 | `settings.Get(ctx, scope, key)`; `branding.Get(ctx)`; `i18n.Render(tmpl, lang, data)`; `statuses` | registry keys of section 3.4 |
| 06 | `integrations.Get(ctx, id) (Integration{ConfigDec})` (types `email_sender`, `email_inbound`, `slack`); `jobs.Enqueue(ctx, kind, payload, opts)`; `outbox.Emit(ctx, tx, Event)`; `translate.Reply(ctx, TranslateReplyInput) (Out)`; `reminders.Create(ctx, tx, userID, issueID, at)`; `entitlements.Check(ctx, key)`/`Limit`; `notifications.Dispatch` | `POST /v1/translate/preview` for preview |
| 04 | `savedviews.SeedSystem(ctx, team)` | queue views of 05 9.1 |
| Platform | S3 (`email/{ws}/{yyyy}/{mm}/{id}.eml`), SES SNS topic, SQS queues `email-in`, `notify-email` | Floci locally |

### 2.2 Provided (Go; other units code against these)

```go
package email // internal/email

type Address struct{ Address, Name string }

type OutboundMessage struct {
    ID           uuid.UUID // email_messages.id, already inserted status=queued
    From         Address
    ReplyTo      *Address
    To, Cc, Bcc  []Address
    Subject      string
    HTML, Text   string
    MessageID    string            // without <>, generated before send
    InReplyTo    string
    References   []string
    Headers      map[string]string // Auto-Submitted, X-Auto-Response-Suppress, List-Unsubscribe...
    Attachments  []OutAttachment   // streamed from S3 by key
    Tags         map[string]string // workspace_id, email_message_id (provider correlation)
}
type SendResult struct{ ProviderMessageID string; Accepted bool; Retryable bool; Err error }

// One adapter per provider; selected from integrations.type='email_sender' config.provider.
type EmailSender interface {
    Name() string                                   // ses|smtp|sendgrid|mailgun
    Send(ctx context.Context, m OutboundMessage) SendResult
    ParseWebhook(r *http.Request) ([]ProviderEvent, error) // verifies signature; nil for smtp
    VerifyDomain(ctx context.Context, domain string) (DNSRecords, error)
    CheckDomain(ctx context.Context, domain string) (DomainStatus, error)
}
type ProviderEvent struct {
    Kind       string // delivered|bounce_hard|bounce_soft|complaint|deferred
    ProviderID string; Recipient string; Diagnostic string; At time.Time
}

type InboundSource interface { // SES edge and IMAP poller both feed ProcessInbound
    Name() string
}
func ProcessInbound(ctx context.Context, in RawInbound) (Outcome, error) // RawInbound{Raw []byte|S3Key, Source, EnvelopeTo, ReceivedAt}

func SendTicketMail(ctx context.Context, tx pgx.Tx, in TicketMailInput) (emailMessageID uuid.UUID, err error) // enqueues email.send
func SendTemplated(ctx context.Context, tx pgx.Tx, in TemplatedMailInput) (uuid.UUID, error)               // purpose ack|csat|notification|system
func AddSuppression(ctx context.Context, tx pgx.Tx, addr string, reason string, src *uuid.UUID, exp *time.Time) error
func IsSuppressed(ctx context.Context, q pgx.Tx, addrs []string) (map[string]bool, error)

package desk // internal/desk
type Presence interface { // adapters: pg_unlogged (default), memory, redis
    Beat(ctx context.Context, ws, issue, user uuid.UUID, st PresenceState) error
    List(ctx context.Context, ws uuid.UUID, issueIDs []uuid.UUID, exclude uuid.UUID) (map[uuid.UUID][]PresenceRow, error)
    Sweep(ctx context.Context) (int64, error)
}
type MergeHook interface { // called by 02 issues.Merge/UndoMerge inside its tx
    OnMerge(ctx context.Context, tx pgx.Tx, source, target uuid.UUID) (CrossDomain, error)
    OnUndo(ctx context.Context, tx pgx.Tx, source, target uuid.UUID, cd CrossDomain) error
}
type MacroRunner interface { Run(ctx context.Context, actor Actor, issueID, macroID uuid.UUID) (RunResult, error) } // also used by rule action run_macro (06)
func RenderCanned(ctx context.Context, r RenderInput) (RichText, error) // merge fields, language pick
func ScheduleCSAT(ctx context.Context, tx pgx.Tx, issue IssueSnap) error // consumer of issue.status_changed / issue.completed
func IntakeIngest(ctx context.Context, tx pgx.Tx, in IntakeInput) (issueID uuid.UUID, err error) // form/slack/api/email all end here
```

REST (section 4), store entities (section 9.2), events (section 5).

## 3. Data

### 3.1 Tables used (owned by `data-model/05-service-desk.md` unless noted)

| Table | Section | Use |
|---|---|---|
| `canned_response_categories`, `canned_responses`, `canned_response_translations` | 5.1-5.3 | library, picker, render |
| `macros`, `template_usage_daily` | 5.4, 5.5 | macro CRUD/run, usage |
| `csat_survey_templates`, `csat_surveys`, `csat_responses` | 5.6-5.8 | CSAT |
| `email_domains`, `intake_sources`, `email_addresses`, `email_messages`, `email_message_attachments`, `issue_email_participants`, `email_suppressions`, `email_loop_state` | 6.1-6.7 | email channel |
| `presence` (UNLOGGED) | 6.8 | presence |
| `issue_sla`, `issues.sla_*`, `issues.last_customer_reply_at`, `issues.last_agent_reply_at`, `issues.channel`, `issues.intake_source_id` | 4.12, 02 | queue columns and sort |
| `saved_views` (system rows) | 04, 05 9.1 | queue views |
| `issue_merges` | 02 3.26a | merge/undo |
| `customer_contacts`, `customer_domains`, `users` (`status='stub'`) | 05 3.4-3.5, 01 | sender resolution |
| `reminders` | 06 8.9 | follow-up reminder |
| `integrations` (`email_sender`, `email_inbound`, `slack`) | 06 5.1 | provider config (secrets encrypted there) |
| `settings` | 03 | CSAT and desk settings |

### 3.2 New tables (F16-owned, requests to the migration plan)

```sql
-- email_templates: per event and language, optional team override (replaces 03 branding.email_templates.templates; D-F16-1)
CREATE TABLE email_templates (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  team_id uuid NULL,                              -- null = workspace level
  event_key text NOT NULL,                        -- ticket_received, ticket_reply, ticket_status, ticket_resolved, ticket_merged, csat_request, sla_warning_customer, quarantine_reject, ...
  language_code text NOT NULL REFERENCES languages(code),
  subject text NOT NULL CHECK (char_length(subject) BETWEEN 1 AND 300),
  body_json jsonb NOT NULL,                       -- ADR-007 rich text with smart_value nodes
  body_html text NOT NULL,                        -- sanitised, derived on save
  body_text text NOT NULL,
  is_enabled boolean NOT NULL DEFAULT true,
  version int NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, id),
  FOREIGN KEY (workspace_id, team_id) REFERENCES teams(workspace_id, id)
);
CREATE UNIQUE INDEX ux_email_templates_key ON email_templates (workspace_id, team_id, event_key, language_code) NULLS NOT DISTINCT;
-- standard RLS + FORCE as 05 section 0

-- round-robin cursor (D-F16-3)
CREATE TABLE queue_rr_state (
  workspace_id uuid NOT NULL, team_id uuid NOT NULL, last_user_id uuid NULL, updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (workspace_id, team_id), FOREIGN KEY (workspace_id, team_id) REFERENCES teams(workspace_id, id)
);
```
Template event keys seeded (instance defaults in code, `en` + all shipped languages, never rows): `ticket_received`, `ticket_reply`, `ticket_status`, `ticket_resolved`, `ticket_merged`, `csat_request`, `ticket_quarantine_reject`. Resolution: team row for language -> workspace row for language -> team row default language -> workspace row default language -> instance default in recipient language -> instance default `en`.

### 3.3 Column requests to other domains

| # | To | Request | Reason |
|---|---|---|---|
| F16-R1 | 05 `email_domains` | `next_check_at timestamptz NULL`, index `(next_check_at) WHERE status IN ('pending','verified')` | events.md `tick-integrations` reads `email_domains.next_check_at` |
| F16-R2 | 02 `comments` | `original_body_json jsonb NULL`, `original_lang text NULL (<=10)` | translate-my-reply keeps the agent's text |
| F16-R3 | 02 `comments` | index `(workspace_id, email_message_id) WHERE email_message_id IS NOT NULL` (uses existing column) | thread-view jump |
| F16-R4 | 06 registry | job kinds of 8.2, queues `email-in` and `notify-email` (exist), settings keys of 3.4 | registration |
| F16-R5 | 03 settings | the F16-new keys of 3.4 | registration |

No change is needed on `issues` (`last_agent_reply_at`, `last_customer_reply_at`, `channel`, `intake_source_id`, `sla_*` exist per Q-4), `csat_surveys` (no reminder column, D-F16-6) or `presence`.

### 3.4 Settings keys used (03 `setting_defs`; all except F16-new already registered by 05)
`csat.enabled` (false), `csat.template_id`, `csat.send_delay_s` (3600), `csat.min_interval_days_per_contact` (7), `csat.alert_below` (2), `csat.exclude_labels`, `service_desk.enabled`, `service_desk.default_visibility`, `service_desk.reopen_on_customer_reply` (true), `service_desk.reopen_window_days` (30), `service_desk.collision_window_s` (120), `service_desk.email.max_per_sender_per_hour` (20), `comments.allow_canned` (true), `retention.email_raw_days` (180).
**F16-new (request to 03, scope workspace+team, inheritance X1):** `service_desk.queue.default_view` (string, `queue.mine`), `service_desk.queue.auto_assign` (`none|round_robin`, `none`), `service_desk.queue.claim_next_view` (`queue.unassigned`), `service_desk.composer.default_visibility` (`external`), `service_desk.composer.followup_default_hours` (24), `service_desk.merge.undo_window_hours` (reuse `issues.undo_window_hours`, no new key), `service_desk.csat.in_ticket_prompt` (true), `service_desk.email.quote_reply_marker` (string, default `-- Reply above this line --`), `service_desk.email.sender_name_mode` (`address|agent_first_name`, default `address`; **scope workspace, team and project**, inheritance project > team > workspace; D-F16-2 answered; request to 03 to rename the value `agent_first_name_from_workspace` to `agent_first_name` and add scope `project`).

### 3.5 Migration ordering
After 05 migrations 1-13. F16 migrations in `db/migrations/service_desk/`: `14_create_email_templates_rr`, `15_email_domains_next_check`, `16_seed_email_templates_defaults` (no rows; defaults live in code) . 02 migration `comments_original_body` (F16-R2) runs before 14 is used by the composer; all expand-only. Indexes for the queue are already created by 05/02 (section 8.3 lists them).

## 4. API contract

Conventions: `12-api-conventions.md` (keyset pagination `first/after`, `application/problem+json`, `Idempotency-Key` honoured 24 h on POST/PATCH, `expected_version` on every PATCH of an editable aggregate, `409 conflict` returns the current object). Rate-limit cost: reads 1 per node + 0.1 per scalar (default), writes 5 unless stated; `POST /v1/presence` cost 0.2 and has an **endpoint limit** of 12/min per user per issue (header `X-RateLimit-Endpoint-*`). All endpoints below except the marked public ones require a staff (internal) Bearer token; customers get `403 forbidden` (never reveal staff-only resources). Entitlement failures return `402 entitlement_required` with `extensions.feature`.

### 4.1 Endpoint table

| Op | Method path | Permission atom(s) | Entitlement | Notes |
|---|---|---|---|---|
| list queue | GET `/v1/tickets/queue` | `servicedesk.read` | `service_desk` | `view`, `team`, `filter`, `order_by` (`sla_due` default) |
| list views | GET `/v1/tickets/queue/views` | `servicedesk.read` | `service_desk` | system + team saved views |
| queue config | GET/PUT `/v1/tickets/queue/config` | `servicedesk.queue.manage` (GET: `servicedesk.read`) | `service_desk` | `expected_version` |
| claim | POST `/v1/tickets/queue/claim` | `servicedesk.queue.claim` + `issue.assign.self` | `service_desk` | body `issue_id` or `{next:true, team}`; `409 already_claimed`, `404` when queue empty |
| assign | POST `/v1/tickets/queue/assign` | `servicedesk.queue.assign_others` | `service_desk` | bulk up to 100 |
| presence | POST `/v1/presence`; GET `/v1/presence?issue_ids=`; GET `/v1/issues/{id}/presence` | `servicedesk.presence` + `issue.read` | `service_desk` | no events, no audit |
| reply | POST `/v1/issues/{id}/reply` | `comment.create.external` or `comment.create.internal`; with `status_id` also `issue.transition`; with translate `translation.reply_preview` | `service_desk` | atomic reply + status + follow-up; gate errors as `gate_failed` |
| canned | GET/POST `/v1/canned-responses`; GET/PATCH/DELETE `/v1/canned-responses/{id}`; POST `/v1/canned-responses/{id}/render`; categories under `/v1/canned-response-categories` | `canned.read` / `canned.manage` (`own_only` = personal) | `canned` | `comments.allow_canned` gates render |
| macros | GET/POST `/v1/macros`; GET/PATCH/DELETE `/v1/macros/{id}`; POST `/v1/macros/{id}/validate`; POST `/v1/issues/{id}/macros/{macro_id}/run` | `macro.read`, `macro.manage`, `macro.run` | `service_desk` | run atomic |
| merge | POST `/v1/issues/{id}/merge`; POST `/v1/issue-merges/{merge_id}/undo`; GET `/v1/issues/{id}/merges` | `issue.merge` | `service_desk` | `409 security_level_mismatch`, `409 conflict` on undo |
| CSAT config | GET/PUT `/v1/csat/config` | `csat.read` / `csat.manage` (+`team.settings.servicedesk.edit` for team scope) | `csat` | |
| CSAT templates | CRUD `/v1/csat/templates` | `csat.manage` | `csat` | |
| CSAT results | GET `/v1/csat/results` (+`/responses`, `/export`) | `csat.read` (`own_only`: own surveys), `csat.export` | `csat` | |
| CSAT answer | GET `/v1/csat/{token}` (public, show survey); POST `/v1/csat/{token}` (public); POST `/v1/csat/responses` (customer, in-ticket); GET `/v1/issues/{id}/csat` (customer prompt state) | public: token; customer: `csat.respond` | `csat` | rate limited per token and IP |
| addresses | CRUD `/v1/email/addresses`; POST `/v1/email/addresses/{id}/test` | `email.address.manage`; test `email.address.test` | `email_channel` | limit `email.addresses.max` |
| domains | GET/POST `/v1/email/domains`; POST `/v1/email/domains/verify`; DELETE `/v1/email/domains/{id}` | `email.domain.verify` | `email_channel` | limit `email.custom_domains.max` |
| templates | GET `/v1/email/templates`; PUT/DELETE `/v1/email/templates/{event_key}/{language}`; POST `/v1/email/templates/preview` | `email.template.manage` | `email_channel` | |
| suppressions | GET/POST `/v1/email/suppressions`; DELETE `/v1/email/suppressions/{id}` | `email.suppression.manage` | `email_channel` | |
| quarantine | GET `/v1/email/quarantine`; POST `/v1/email/quarantine/{id}/release|reject` | `email.quarantine.manage` | `email_channel` | |
| email messages | GET `/v1/issues/{id}/email-messages`; GET `/v1/email-messages/{id}/raw`; PATCH `/v1/email-messages/{id}` (importance) | `email.message.read`; `email.raw.read`; `email.message.mark` | `email_channel` | raw returns a 60 s presigned URL |
| participants | GET/POST/DELETE `/v1/issues/{id}/email-participants` | `issue.update` (+`comment.create.external` to add cc) | `email_channel` | |
| intake | CRUD `/v1/intake-sources` | `intake.manage` | `service_desk` | |
| form submit | POST `/v1/intake/{source_id}/submit` | `issue.create` (customer) | `service_desk` | kind `form` only |
| inbound (edge) | POST `/v1/email/inbound` | SNS signature | n/a | public edge; 202 |
| provider webhooks | POST `/v1/email/webhooks/{provider}` | provider signature | n/a | public edge; 204 |
| unsubscribe | GET/POST `/v1/email/unsubscribe/{token}` | token | n/a | public edge |

### 4.2 OpenAPI fragment (`contract/support-desk.yaml`)

```yaml
openapi: 3.1.0
info: { title: Draqen support desk and email channel, version: 1.0.0 }
servers: [ { url: /v1 } ]
security: [ { bearer: [] } ]
tags: [ {name: queue}, {name: composer}, {name: canned}, {name: macros}, {name: merge}, {name: csat}, {name: email}, {name: intake} ]
paths:
  /tickets/queue:
    get:
      tags: [queue]
      operationId: listQueue
      x-permission: servicedesk.read
      x-entitlement: service_desk
      x-rate-cost: { per_node: 1 }
      parameters:
        - { name: team, in: query, required: true, schema: { type: string, description: team key or id } }
        - { name: view, in: query, schema: { type: string, enum: [queue.unassigned, queue.mine, queue.breaching_soon, queue.waiting_on_customer, queue.waiting_on_customer_replies, queue.all] } }
        - { name: view_id, in: query, schema: { type: string, format: uuid }, description: custom saved view of entity type issue }
        - { name: filter, in: query, schema: { type: string }, description: URL-encoded filter AST ANDed after the view filter }
        - { name: order_by, in: query, schema: { type: string, enum: [sla_due, last_customer_reply_at, updated_at, priority, created_at], default: sla_due } }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: count, in: query, schema: { type: boolean } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/QueuePage' } } } }
        '403': { $ref: '#/components/responses/Problem' }
        '402': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /tickets/queue/views:
    get:
      tags: [queue]
      operationId: listQueueViews
      x-permission: servicedesk.read
      parameters: [ { name: team, in: query, required: true, schema: { type: string } } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/QueueView' } } } } } } }
  /tickets/queue/config:
    get:
      tags: [queue]
      operationId: getQueueConfig
      x-permission: servicedesk.read
      parameters: [ { name: team, in: query, required: true, schema: { type: string } } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/QueueConfig' } } } } }
    put:
      tags: [queue]
      operationId: putQueueConfig
      x-permission: servicedesk.queue.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/QueueConfigInput' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/QueueConfig' } } } }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
  /tickets/queue/claim:
    post:
      tags: [queue]
      operationId: claimTicket
      x-permission: [servicedesk.queue.claim, issue.assign.self]
      x-idempotent: true
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, oneOf: [ { required: [issue_id], properties: { issue_id: { type: string } } }, { required: [next, team], properties: { next: { type: boolean, const: true }, team: { type: string }, view: { type: string, default: queue.unassigned } } } ] } } }
      responses:
        '200': { description: claimed, content: { application/json: { schema: { type: object, required: [success, issue, last_sync_id], properties: { success: { type: boolean }, issue: { $ref: '#/components/schemas/QueueIssue' }, last_sync_id: { type: integer, format: int64 } } } } } }
        '404': { $ref: '#/components/responses/Problem' }
        '409': { description: already claimed by another agent (code already_claimed, extensions.assignee), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { $ref: '#/components/responses/Problem' }
  /tickets/queue/assign:
    post:
      tags: [queue]
      operationId: assignQueueTickets
      x-permission: servicedesk.queue.assign_others
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [issue_ids, assignee_id], properties: { issue_ids: { type: array, maxItems: 100, items: { type: string } }, assignee_id: { type: [string, 'null'], format: uuid } } } } } }
      responses: { '200': { description: per-item results, content: { application/json: { schema: { $ref: '#/components/schemas/BatchResult' } } } } }
  /presence:
    post:
      tags: [queue]
      operationId: beatPresence
      x-permission: servicedesk.presence
      x-rate-limit: { endpoint: presence, per_minute: 12 }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/PresenceBeat' } } } }
      responses:
        '200': { description: current other viewers, content: { application/json: { schema: { $ref: '#/components/schemas/PresenceState' } } } }
        '403': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
    get:
      tags: [queue]
      operationId: batchPresence
      x-permission: servicedesk.presence
      parameters: [ { name: issue_ids, in: query, required: true, schema: { type: array, maxItems: 50, items: { type: string, format: uuid } }, style: form, explode: false } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { type: object, additionalProperties: { type: array, items: { $ref: '#/components/schemas/PresenceRow' } } } } } } }
  /issues/{id}/presence:
    get:
      tags: [queue]
      operationId: issuePresence
      x-permission: servicedesk.presence
      parameters: [ { $ref: '#/components/parameters/IssueId' } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/PresenceState' } } } } }
  /issues/{id}/reply:
    post:
      tags: [composer]
      operationId: sendReply
      x-permission: [comment.create.external, comment.create.internal, issue.transition]
      x-entitlement: service_desk
      x-idempotent: true
      parameters: [ { $ref: '#/components/parameters/IssueId' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ReplyInput' } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/ReplyResult' } } } }
        '409': { description: collision (code collision_detected, extensions.others) or expected_version conflict, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { description: gate_failed or validation_failed, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /canned-responses:
    get:
      tags: [canned]
      operationId: listCanned
      x-permission: canned.read
      x-entitlement: canned
      parameters:
        - { name: scope, in: query, schema: { type: string, enum: [workspace, team, personal] } }
        - { name: team, in: query, schema: { type: string } }
        - { name: category_id, in: query, schema: { type: string, format: uuid } }
        - { name: q, in: query, schema: { type: string, maxLength: 80 } }
        - { name: shortcut, in: query, schema: { type: string } }
        - { name: language, in: query, schema: { type: string } }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CannedPage' } } } } }
    post:
      tags: [canned]
      operationId: createCanned
      x-permission: canned.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CannedInput' } } } }
      responses: { '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/Canned' } } } }, '422': { $ref: '#/components/responses/Problem' }, '409': { $ref: '#/components/responses/Problem' } }
  /canned-responses/{id}:
    parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ]
    get: { tags: [canned], operationId: getCanned, x-permission: canned.read, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Canned' } } } } } }
    patch:
      tags: [canned]
      operationId: updateCanned
      x-permission: canned.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CannedInput' } } } }
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Canned' } } } }, '409': { $ref: '#/components/responses/Problem' } }
    delete: { tags: [canned], operationId: archiveCanned, x-permission: canned.manage, responses: { '204': { description: archived } } }
  /canned-responses/{id}/render:
    post:
      tags: [canned]
      operationId: renderCanned
      x-permission: canned.read
      parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [issue_id], properties: { issue_id: { type: string }, language: { type: string }, include_sla_due: { type: boolean, default: false } } } } } }
      responses: { '200': { description: rendered, content: { application/json: { schema: { $ref: '#/components/schemas/CannedRendered' } } } } }
  /canned-response-categories:
    get: { tags: [canned], operationId: listCannedCategories, x-permission: canned.read, responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/CannedCategory' } } } } } } } } }
    post: { tags: [canned], operationId: createCannedCategory, x-permission: canned.manage, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CannedCategory' } } } }, responses: { '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/CannedCategory' } } } } } }
  /macros:
    get:
      tags: [macros]
      operationId: listMacros
      x-permission: macro.read
      x-entitlement: service_desk
      parameters: [ { name: scope, in: query, schema: { type: string, enum: [workspace, team, personal] } }, { name: team, in: query, schema: { type: string } }, { name: only_invalid, in: query, schema: { type: boolean } }, { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/MacroPage' } } } } }
    post:
      tags: [macros]
      operationId: createMacro
      x-permission: macro.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/MacroInput' } } } }
      responses: { '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/Macro' } } } }, '422': { $ref: '#/components/responses/Problem' } }
  /macros/{id}:
    parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ]
    get: { tags: [macros], operationId: getMacro, x-permission: macro.read, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Macro' } } } } } }
    patch:
      tags: [macros]
      operationId: updateMacro
      x-permission: macro.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/MacroInput' } } } }
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Macro' } } } }, '409': { $ref: '#/components/responses/Problem' } }
    delete: { tags: [macros], operationId: archiveMacro, x-permission: macro.manage, responses: { '204': { description: archived } } }
  /macros/{id}/validate:
    post: { tags: [macros], operationId: validateMacro, x-permission: macro.manage, parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ], responses: { '200': { description: validation, content: { application/json: { schema: { type: object, required: [is_valid], properties: { is_valid: { type: boolean }, errors: { type: array, items: { type: object, properties: { index: { type: integer }, code: { type: string }, ref: { type: string } } } } } } } } } } }
  /issues/{id}/macros/{macro_id}/run:
    post:
      tags: [macros]
      operationId: runMacro
      x-permission: macro.run
      x-idempotent: true
      parameters: [ { $ref: '#/components/parameters/IssueId' }, { name: macro_id, in: path, required: true, schema: { type: string, format: uuid } } ]
      requestBody: { content: { application/json: { schema: { type: object, properties: { overrides: { type: object, description: values for fields reported missing by a previous gate_failed }, expected_issue_version: { type: integer } } } } } }
      responses:
        '200': { description: executed, content: { application/json: { schema: { $ref: '#/components/schemas/MacroRunResult' } } } }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { description: gate_failed (extensions.failing_index) or macro_invalid, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /issues/{id}/merge:
    post:
      tags: [merge]
      operationId: mergeIssue
      x-permission: issue.merge
      x-idempotent: true
      parameters: [ { $ref: '#/components/parameters/IssueId' } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [target_issue_id], properties: { target_issue_id: { type: string }, note: { type: string, maxLength: 2000 }, notify_requester: { type: boolean, default: true } } } } } }
      responses:
        '201': { description: merged, content: { application/json: { schema: { $ref: '#/components/schemas/MergeResult' } } } }
        '409': { description: security_level_mismatch, already_merged or conflict, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { $ref: '#/components/responses/Problem' }
  /issues/{id}/merges:
    get: { tags: [merge], operationId: listIssueMerges, x-permission: issue.merge, parameters: [ { $ref: '#/components/parameters/IssueId' } ], responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/MergeResult' } } } } } } } } }
  /issue-merges/{merge_id}/undo:
    post:
      tags: [merge]
      operationId: undoMerge
      x-permission: issue.merge
      parameters: [ { name: merge_id, in: path, required: true, schema: { type: string, format: uuid } } ]
      responses:
        '200': { description: undone, content: { application/json: { schema: { $ref: '#/components/schemas/MergeResult' } } } }
        '409': { description: undo window passed (code undo_expired) or source/target changed (code conflict), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /csat/config:
    get:
      tags: [csat]
      operationId: getCsatConfig
      x-permission: csat.read
      x-entitlement: csat
      parameters: [ { name: team, in: query, schema: { type: string } } ]
      responses: { '200': { description: effective and own values, content: { application/json: { schema: { $ref: '#/components/schemas/CsatConfig' } } } } }
    put:
      tags: [csat]
      operationId: putCsatConfig
      x-permission: csat.manage
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CsatConfigInput' } } } }
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CsatConfig' } } } }, '409': { $ref: '#/components/responses/Problem' }, '422': { $ref: '#/components/responses/Problem' } }
  /csat/templates:
    get: { tags: [csat], operationId: listCsatTemplates, x-permission: csat.read, responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/CsatTemplate' } } } } } } } } }
    post: { tags: [csat], operationId: createCsatTemplate, x-permission: csat.manage, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CsatTemplate' } } } }, responses: { '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/CsatTemplate' } } } }, '422': { $ref: '#/components/responses/Problem' } } }
  /csat/templates/{id}:
    parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ]
    patch: { tags: [csat], operationId: updateCsatTemplate, x-permission: csat.manage, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CsatTemplate' } } } }, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CsatTemplate' } } } }, '409': { $ref: '#/components/responses/Problem' } } }
    delete: { tags: [csat], operationId: archiveCsatTemplate, x-permission: csat.manage, responses: { '204': { description: archived }, '409': { $ref: '#/components/responses/Problem' } } }
  /csat/results:
    get:
      tags: [csat]
      operationId: csatResults
      x-permission: csat.read
      parameters:
        - { name: team, in: query, schema: { type: string } }
        - { name: agent_id, in: query, schema: { type: string, format: uuid } }
        - { name: customer_id, in: query, schema: { type: string, format: uuid } }
        - { name: from, in: query, required: true, schema: { type: string, format: date } }
        - { name: to, in: query, required: true, schema: { type: string, format: date } }
        - { name: group_by, in: query, schema: { type: string, enum: [none, team, agent, customer, day, week] , default: none } }
      responses: { '200': { description: aggregates, content: { application/json: { schema: { $ref: '#/components/schemas/CsatResults' } } } } }
  /csat/results/responses:
    get:
      tags: [csat]
      operationId: csatResponses
      x-permission: csat.read
      parameters:
        - { name: team, in: query, schema: { type: string } }
        - { name: agent_id, in: query, schema: { type: string, format: uuid } }
        - { name: max_score, in: query, schema: { type: integer, minimum: 1, maximum: 5 } }
        - { name: has_comment, in: query, schema: { type: boolean } }
        - { name: from, in: query, required: true, schema: { type: string, format: date } }
        - { name: to, in: query, required: true, schema: { type: string, format: date } }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CsatResponsePage' } } } } }
  /csat/results/export:
    get: { tags: [csat], operationId: csatExport, x-permission: csat.export, parameters: [ { name: from, in: query, required: true, schema: { type: string, format: date } }, { name: to, in: query, required: true, schema: { type: string, format: date } }, { name: team, in: query, schema: { type: string } } ], responses: { '200': { description: csv, content: { text/csv: { schema: { type: string } } } } } }
  /csat/{token}:
    parameters: [ { name: token, in: path, required: true, schema: { type: string, maxLength: 120 } } ]
    get:
      tags: [csat]
      operationId: getCsatSurvey
      security: []
      x-public: true
      responses: { '200': { description: survey to render (question, scale, comment prompt, issue key, agent display per assignee_display), content: { application/json: { schema: { $ref: '#/components/schemas/CsatSurveyPublic' } } } }, '404': { $ref: '#/components/responses/Problem' }, '410': { description: expired or answered (code survey_closed), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } } }
    post:
      tags: [csat]
      operationId: answerCsatByToken
      security: []
      x-public: true
      x-rate-limit: { per_token: 10/h, per_ip: 60/h }
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/CsatAnswer' } } } }
      responses: { '201': { description: recorded, content: { application/json: { schema: { $ref: '#/components/schemas/CsatSurveyPublic' } } } }, '404': { $ref: '#/components/responses/Problem' }, '410': { $ref: '#/components/responses/Problem' }, '422': { $ref: '#/components/responses/Problem' } }
  /csat/responses:
    post:
      tags: [csat]
      operationId: answerCsatInTicket
      x-permission: csat.respond
      requestBody: { required: true, content: { application/json: { schema: { allOf: [ { $ref: '#/components/schemas/CsatAnswer' }, { type: object, required: [survey_id], properties: { survey_id: { type: string, format: uuid } } } ] } } } }
      responses: { '201': { description: recorded, content: { application/json: { schema: { $ref: '#/components/schemas/CsatSurveyPublic' } } } }, '409': { $ref: '#/components/responses/Problem' }, '410': { $ref: '#/components/responses/Problem' } }
  /issues/{id}/csat:
    get:
      tags: [csat]
      operationId: getIssueCsatPrompt
      x-permission: csat.respond
      description: customer view; returns the open survey for this ticket and marks in_ticket_shown_at
      parameters: [ { $ref: '#/components/parameters/IssueId' } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { survey: { oneOf: [ { $ref: '#/components/schemas/CsatSurveyPublic' }, { type: 'null' } ] } } } } } } }
  /email/addresses:
    get: { tags: [email], operationId: listEmailAddresses, x-permission: email.address.manage, x-entitlement: email_channel, responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/EmailAddress' } } } } } } } } }
    post: { tags: [email], operationId: createEmailAddress, x-permission: email.address.manage, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/EmailAddressInput' } } } }, responses: { '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/EmailAddress' } } } }, '402': { $ref: '#/components/responses/Problem' }, '409': { description: address already used by any workspace (code address_taken), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }, '422': { $ref: '#/components/responses/Problem' } } }
  /email/addresses/{id}:
    parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ]
    get: { tags: [email], operationId: getEmailAddress, x-permission: email.address.manage, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/EmailAddress' } } } } } }
    patch: { tags: [email], operationId: updateEmailAddress, x-permission: email.address.manage, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/EmailAddressInput' } } } }, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/EmailAddress' } } } }, '409': { $ref: '#/components/responses/Problem' } } }
    delete: { tags: [email], operationId: deleteEmailAddress, x-permission: email.address.manage, responses: { '204': { description: deleted } } }
  /email/addresses/{id}/test:
    post: { tags: [email], operationId: testEmailAddress, x-permission: email.address.test, parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ], requestBody: { content: { application/json: { schema: { type: object, properties: { send_to: { type: string, format: email }, check_inbound: { type: boolean, default: true } } } } } }, responses: { '200': { description: result, content: { application/json: { schema: { type: object, properties: { outbound: { type: object, properties: { ok: { type: boolean }, error: { type: string } } }, inbound: { type: object, properties: { ok: { type: boolean }, state: { type: string }, error: { type: string } } } } } } } } } }
  /email/domains:
    get: { tags: [email], operationId: listEmailDomains, x-permission: email.domain.verify, responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/EmailDomain' } } } } } } } } }
    post: { tags: [email], operationId: createEmailDomain, x-permission: email.domain.verify, requestBody: { required: true, content: { application/json: { schema: { type: object, required: [domain], properties: { domain: { type: string }, integration_id: { type: string, format: uuid } } } } } }, responses: { '201': { description: created with dns_records, content: { application/json: { schema: { $ref: '#/components/schemas/EmailDomain' } } } }, '402': { $ref: '#/components/responses/Problem' }, '409': { description: domain claimed by another workspace (code domain_taken), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } } } }
  /email/domains/verify:
    post: { tags: [email], operationId: verifyEmailDomain, x-permission: email.domain.verify, requestBody: { required: true, content: { application/json: { schema: { type: object, required: [domain_id], properties: { domain_id: { type: string, format: uuid } } } } } }, responses: { '200': { description: re-checked now, content: { application/json: { schema: { $ref: '#/components/schemas/EmailDomain' } } } }, '429': { $ref: '#/components/responses/Problem' } } }
  /email/domains/{id}:
    delete: { tags: [email], operationId: deleteEmailDomain, x-permission: email.domain.verify, parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ], responses: { '204': { description: removed }, '409': { description: still used by an address (code domain_in_use), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } } } }
  /email/templates:
    get: { tags: [email], operationId: listEmailTemplates, x-permission: email.template.manage, parameters: [ { name: team, in: query, schema: { type: string } }, { name: language, in: query, schema: { type: string } } ], responses: { '200': { description: effective list incl. defaults (source field), content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/EmailTemplate' } } } } } } } } }
  /email/templates/{event_key}/{language}:
    parameters: [ { name: event_key, in: path, required: true, schema: { type: string } }, { name: language, in: path, required: true, schema: { type: string } }, { name: team, in: query, schema: { type: string } } ]
    put: { tags: [email], operationId: putEmailTemplate, x-permission: email.template.manage, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/EmailTemplateInput' } } } }, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/EmailTemplate' } } } }, '409': { $ref: '#/components/responses/Problem' }, '422': { $ref: '#/components/responses/Problem' } } }
    delete: { tags: [email], operationId: resetEmailTemplate, x-permission: email.template.manage, responses: { '204': { description: reset to default } } }
  /email/templates/preview:
    post: { tags: [email], operationId: previewEmailTemplate, x-permission: email.template.manage, requestBody: { required: true, content: { application/json: { schema: { type: object, required: [subject, body_json, language], properties: { subject: { type: string }, body_json: { type: object }, language: { type: string }, sample_issue_id: { type: string } } } } } }, responses: { '200': { description: rendered, content: { application/json: { schema: { type: object, properties: { subject: { type: string }, html: { type: string }, text: { type: string } } } } } } } }
  /email/suppressions:
    get: { tags: [email], operationId: listSuppressions, x-permission: email.suppression.manage, parameters: [ { name: q, in: query, schema: { type: string } }, { name: reason, in: query, schema: { type: string } }, { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ], responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/SuppressionPage' } } } } } }
    post: { tags: [email], operationId: addSuppression, x-permission: email.suppression.manage, requestBody: { required: true, content: { application/json: { schema: { type: object, required: [address], properties: { address: { type: string, format: email } } } } } }, responses: { '201': { description: added (reason manual), content: { application/json: { schema: { $ref: '#/components/schemas/Suppression' } } } } } }
  /email/suppressions/{id}:
    delete: { tags: [email], operationId: releaseSuppression, x-permission: email.suppression.manage, parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ], responses: { '204': { description: released } } }
  /email/quarantine:
    get: { tags: [email], operationId: listQuarantine, x-permission: email.quarantine.manage, parameters: [ { name: team, in: query, schema: { type: string } }, { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ], responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/EmailMessagePage' } } } } } }
  /email/quarantine/{id}/release:
    post: { tags: [email], operationId: releaseQuarantined, x-permission: email.quarantine.manage, parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ], requestBody: { content: { application/json: { schema: { type: object, properties: { as: { type: string, enum: [new_ticket, comment], default: new_ticket }, issue_id: { type: string }, allow_sender: { type: boolean, default: false } } } } } }, responses: { '200': { description: released, content: { application/json: { schema: { type: object, properties: { issue_id: { type: string, format: uuid }, comment_id: { type: [string, 'null'], format: uuid } } } } } }, '409': { $ref: '#/components/responses/Problem' } } }
  /email/quarantine/{id}/reject:
    post: { tags: [email], operationId: rejectQuarantined, x-permission: email.quarantine.manage, parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ], requestBody: { content: { application/json: { schema: { type: object, properties: { send_rejection: { type: boolean, default: false }, block_sender: { type: boolean, default: false } } } } } }, responses: { '204': { description: rejected } } }
  /issues/{id}/email-messages:
    get: { tags: [email], operationId: listIssueEmailMessages, x-permission: email.message.read, parameters: [ { $ref: '#/components/parameters/IssueId' }, { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ], responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/EmailMessagePage' } } } } } }
  /email-messages/{id}:
    patch: { tags: [email], operationId: markEmailMessage, x-permission: email.message.mark, parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ], requestBody: { required: true, content: { application/json: { schema: { type: object, required: [importance], properties: { importance: { type: string, enum: [normal, not_important, keep] } } } } } }, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/EmailMessage' } } } } } }
  /email-messages/{id}/raw:
    get: { tags: [email], operationId: getEmailRaw, x-permission: email.raw.read, parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ], responses: { '200': { description: presigned url valid 60 s (audit security), content: { application/json: { schema: { type: object, properties: { url: { type: string, format: uri }, expires_at: { type: string, format: date-time } } } } } }, '404': { $ref: '#/components/responses/Problem' } } }
  /issues/{id}/email-participants:
    get: { tags: [email], operationId: listParticipants, x-permission: email.message.read, parameters: [ { $ref: '#/components/parameters/IssueId' } ], responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/EmailParticipant' } } } } } } } } }
    post: { tags: [email], operationId: addParticipant, x-permission: issue.update, parameters: [ { $ref: '#/components/parameters/IssueId' } ], requestBody: { required: true, content: { application/json: { schema: { type: object, required: [email], properties: { email: { type: string, format: email }, name: { type: string }, role: { type: string, enum: [cc], default: cc } } } } } }, responses: { '201': { description: added, content: { application/json: { schema: { $ref: '#/components/schemas/EmailParticipant' } } } }, '409': { $ref: '#/components/responses/Problem' } } }
  /issues/{id}/email-participants/{email}:
    delete: { tags: [email], operationId: removeParticipant, x-permission: issue.update, parameters: [ { $ref: '#/components/parameters/IssueId' }, { name: email, in: path, required: true, schema: { type: string } } ], responses: { '204': { description: removed } } }
  /intake-sources:
    get: { tags: [intake], operationId: listIntakeSources, x-permission: intake.manage, parameters: [ { name: team, in: query, schema: { type: string } }, { name: kind, in: query, schema: { type: string, enum: [email, form, slack, api] } } ], responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/IntakeSource' } } } } } } } } }
    post: { tags: [intake], operationId: createIntakeSource, x-permission: intake.manage, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/IntakeSourceInput' } } } }, responses: { '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/IntakeSource' } } } }, '422': { $ref: '#/components/responses/Problem' } } }
  /intake-sources/{id}:
    parameters: [ { name: id, in: path, required: true, schema: { type: string, format: uuid } } ]
    patch: { tags: [intake], operationId: updateIntakeSource, x-permission: intake.manage, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/IntakeSourceInput' } } } }, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/IntakeSource' } } } }, '409': { $ref: '#/components/responses/Problem' } } }
    delete: { tags: [intake], operationId: archiveIntakeSource, x-permission: intake.manage, responses: { '204': { description: archived } } }
  /intake/{source_id}/submit:
    post:
      tags: [intake]
      operationId: submitIntakeForm
      x-permission: issue.create
      description: authenticated customer form (kind form); anonymous forms are not supported
      parameters: [ { name: source_id, in: path, required: true, schema: { type: string, format: uuid } } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [title], properties: { title: { type: string, maxLength: 300 }, description_json: { type: object }, priority: { type: integer, minimum: 0, maximum: 4 }, file_ids: { type: array, maxItems: 20, items: { type: string, format: uuid } }, custom_fields: { type: object } } } } } }
      responses: { '201': { description: created (customer projection), content: { application/json: { schema: { type: object, properties: { issue: { type: object, properties: { id: { type: string }, identifier: { type: string }, url: { type: string } } } } } } } }, '404': { $ref: '#/components/responses/Problem' }, '422': { $ref: '#/components/responses/Problem' } }
  /email/inbound:
    post:
      tags: [email]
      operationId: sesInbound
      security: []
      x-public: true
      description: SNS HTTPS subscription or SQS-forwarded SES notification; signature verified; always 202 after enqueue, never reveals recipient validity
      requestBody: { required: true, content: { application/json: { schema: { type: object } }, text/plain: { schema: { type: string } } } }
      responses: { '202': { description: accepted }, '403': { $ref: '#/components/responses/Problem' } }
  /email/webhooks/{provider}:
    post:
      tags: [email]
      operationId: emailProviderWebhook
      security: []
      x-public: true
      parameters: [ { name: provider, in: path, required: true, schema: { type: string, enum: [ses, sendgrid, mailgun] } } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object } } } }
      responses: { '204': { description: processed }, '403': { $ref: '#/components/responses/Problem' } }
  /email/unsubscribe/{token}:
    parameters: [ { name: token, in: path, required: true, schema: { type: string } } ]
    get: { tags: [email], operationId: unsubscribePage, security: [], x-public: true, responses: { '200': { description: confirmation page data, content: { application/json: { schema: { type: object, properties: { address: { type: string }, scope: { type: string } } } } } }, '404': { $ref: '#/components/responses/Problem' } } }
    post: { tags: [email], operationId: unsubscribe, security: [], x-public: true, description: RFC 8058 one-click compatible, responses: { '204': { description: suppressed }, '404': { $ref: '#/components/responses/Problem' } } }
components:
  securitySchemes: { bearer: { type: http, scheme: bearer } }
  parameters:
    First: { name: first, in: query, schema: { type: integer, minimum: 1, maximum: 250, default: 50 } }
    After: { name: after, in: query, schema: { type: string } }
    IssueId: { name: id, in: path, required: true, schema: { type: string, description: UUID or identifier such as SUP-123 } }
  responses:
    Problem: { description: error, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string }
        code: { type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, internal, already_claimed, collision_detected, undo_expired, security_level_mismatch, already_merged, macro_invalid, survey_closed, address_taken, domain_taken, domain_in_use, template_invalid, limit_reached] }
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields: { type: array, items: { type: object, properties: { path: { type: string }, message: { type: string }, code: { type: string } } } }
        extensions: { type: object, additionalProperties: true }
    PageInfo: { type: object, required: [has_next_page, end_cursor], properties: { has_next_page: { type: boolean }, has_previous_page: { type: boolean }, start_cursor: { type: [string, 'null'] }, end_cursor: { type: [string, 'null'] } } }
    BatchResult: { type: object, properties: { results: { type: array, items: { type: object, properties: { id: { type: string }, ok: { type: boolean }, error: { type: string } } } }, last_sync_id: { type: integer, format: int64 } } }
    QueueView: { type: object, required: [key, name], properties: { id: { type: [string, 'null'] }, key: { type: string }, name: { type: string }, is_system: { type: boolean }, count: { type: [integer, 'null'] } } }
    QueueIssue:
      type: object
      required: [id, identifier, title, status, priority, sla]
      properties:
        id: { type: string, format: uuid }
        identifier: { type: string }
        title: { type: string }
        status: { type: object, properties: { id: { type: string }, name: { type: string }, category: { type: string } } }
        priority: { type: integer, minimum: 0, maximum: 4 }
        customer: { type: [object, 'null'], properties: { id: { type: string }, name: { type: string }, tier: { type: [string, 'null'] }, health_band: { type: [string, 'null'] } } }
        requester: { type: [object, 'null'], properties: { name: { type: string }, email: { type: string } } }
        assignee: { type: [object, 'null'], properties: { id: { type: string }, name: { type: string } } }
        channel: { type: [string, 'null'], enum: [email, form, slack, api, web, null] }
        last_customer_reply_at: { type: [string, 'null'], format: date-time }
        last_agent_reply_at: { type: [string, 'null'], format: date-time }
        sla: { type: object, properties: { state: { type: string, enum: [none, ok, at_risk, breached, paused] }, next_due_at: { type: [string, 'null'], format: date-time } } }
        viewers: { type: array, items: { $ref: '#/components/schemas/PresenceRow' } }
        version: { type: integer }
    QueuePage: { type: object, required: [nodes, page_info], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/QueueIssue' } }, page_info: { $ref: '#/components/schemas/PageInfo' }, total_count: { type: integer } } }
    QueueConfig: { type: object, properties: { team_id: { type: string }, default_view: { type: string }, auto_assign: { type: string, enum: [none, round_robin] }, claim_next_view: { type: string }, collision_window_s: { type: integer, minimum: 0, maximum: 900 }, version: { type: integer } } }
    QueueConfigInput: { allOf: [ { $ref: '#/components/schemas/QueueConfig' }, { type: object, required: [team_id, expected_version] } ] }
    PresenceBeat: { type: object, required: [issue_id, state], properties: { issue_id: { type: string }, state: { type: string, enum: [viewing, composing, left] }, composing_visibility: { type: string, enum: [external, internal] }, client_id: { type: string, maxLength: 64 } } }
    PresenceRow: { type: object, required: [user_id, state], properties: { user_id: { type: string, format: uuid }, name: { type: string }, state: { type: string, enum: [viewing, composing] }, composing_visibility: { type: [string, 'null'] }, heartbeat_at: { type: string, format: date-time } } }
    PresenceState:
      type: object
      properties:
        viewers: { type: array, items: { $ref: '#/components/schemas/PresenceRow' } }
        recent_replies: { type: array, items: { type: object, properties: { user_id: { type: string }, name: { type: string }, comment_id: { type: string }, at: { type: string, format: date-time }, visibility: { type: string } } } }
        ttl_s: { type: integer, const: 30 }
        heartbeat_every_s: { type: integer, const: 10 }
    ReplyInput:
      type: object
      required: [visibility, body_json]
      properties:
        visibility: { type: string, enum: [external, internal] }
        body_json: { type: object, description: ADR-007 rich text }
        canned_response_id: { type: string, format: uuid }
        macro_id: { type: string, format: uuid }
        file_ids: { type: array, maxItems: 20, items: { type: string, format: uuid } }
        cc: { type: array, maxItems: 20, items: { type: string, format: email } }
        translate: { type: object, properties: { target_language: { type: string }, preview_hash: { type: string }, send_original_too: { type: boolean, default: false } } }
        set_status_id: { type: string, format: uuid }
        set_fields: { type: object, additionalProperties: true }
        followup: { type: object, properties: { remind_at: { type: string, format: date-time }, in_hours: { type: integer, minimum: 1, maximum: 720 } } }
        send_anyway: { type: boolean, default: false, description: acknowledge the collision warning }
        collision_token: { type: string, description: value returned by presence read; server compares to latest other-agent reply }
        expected_issue_version: { type: integer }
    ReplyResult: { type: object, required: [success, comment, last_sync_id], properties: { success: { type: boolean }, comment: { type: object, properties: { id: { type: string }, visibility: { type: string }, body_json: { type: object }, created_at: { type: string, format: date-time } } }, issue: { $ref: '#/components/schemas/QueueIssue' }, email_message_id: { type: [string, 'null'] }, followup_id: { type: [string, 'null'] }, translated: { type: boolean }, last_sync_id: { type: integer, format: int64 } } }
    CannedInput:
      type: object
      properties:
        scope: { type: string, enum: [workspace, team, personal] }
        team_id: { type: string, format: uuid }
        category_id: { type: [string, 'null'], format: uuid }
        title: { type: string, maxLength: 120 }
        shortcut: { type: [string, 'null'], pattern: '^[a-z0-9_-]{1,32}$' }
        default_language: { type: string }
        visibility: { type: string, enum: [external, internal] }
        is_active: { type: boolean }
        translations: { type: array, items: { $ref: '#/components/schemas/CannedTranslation' } }
        expected_version: { type: integer }
    CannedTranslation: { type: object, required: [language_code, body_json], properties: { language_code: { type: string }, subject: { type: [string, 'null'] }, body_json: { type: object }, is_machine_translated: { type: boolean } } }
    Canned: { allOf: [ { $ref: '#/components/schemas/CannedInput' }, { type: object, required: [id, version], properties: { id: { type: string, format: uuid }, version: { type: integer }, merge_fields: { type: array, items: { type: string } }, usage_count: { type: integer }, last_used_at: { type: [string, 'null'], format: date-time }, owner_id: { type: [string, 'null'] } } } ] }
    CannedPage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Canned' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    CannedCategory: { type: object, properties: { id: { type: string, format: uuid }, name: { type: object, additionalProperties: { type: string } }, team_id: { type: [string, 'null'] }, sort_key: { type: string } } }
    CannedRendered: { type: object, properties: { body_json: { type: object }, subject: { type: [string, 'null'] }, language: { type: string }, visibility: { type: string }, unresolved: { type: array, items: { type: string }, description: merge fields that fell back } } }
    MacroInput:
      type: object
      properties:
        scope: { type: string, enum: [workspace, team, personal] }
        team_id: { type: string, format: uuid }
        name: { type: string, maxLength: 120 }
        description: { type: [string, 'null'] }
        shortcut: { type: [string, 'null'] }
        is_active: { type: boolean }
        actions: { $ref: '#/components/schemas/MacroActions' }
        expected_version: { type: integer }
    MacroActions:
      type: object
      required: [schema_version, items]
      properties:
        schema_version: { type: integer, const: 1 }
        items:
          type: array
          maxItems: 20
          items:
            type: object
            required: [type]
            properties:
              type: { type: string, enum: [reply, comment, set_status, set_priority, assign, add_labels, remove_labels, set_field, add_subscribers, set_visibility] }
              canned_response_id: { type: string }
              language: { type: string }
              visibility: { type: string }
              status_id: { type: string }
              value: {}
              to: {}
              label_ids: { type: array, items: { type: string } }
              user_ids: { type: array, items: { type: string } }
              field: { type: string }
              body_json: { type: object }
    Macro: { allOf: [ { $ref: '#/components/schemas/MacroInput' }, { type: object, required: [id, version, is_valid], properties: { id: { type: string, format: uuid }, version: { type: integer }, is_valid: { type: boolean }, validation_errors: { type: [array, 'null'], items: { type: object } }, usage_count: { type: integer }, last_used_at: { type: [string, 'null'], format: date-time } } } ] }
    MacroPage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Macro' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    MacroRunResult: { type: object, required: [success, applied], properties: { success: { type: boolean }, applied: { type: array, items: { type: object, properties: { index: { type: integer }, type: { type: string }, result: { type: string } } } }, comment_id: { type: [string, 'null'] }, issue: { $ref: '#/components/schemas/QueueIssue' }, last_sync_id: { type: integer, format: int64 } } }
    MergeResult: { type: object, required: [id, source_issue_id, target_issue_id, undo_until], properties: { id: { type: string, format: uuid }, source_issue_id: { type: string }, target_issue_id: { type: string }, moved: { type: object, properties: { comments: { type: integer }, attachments: { type: integer }, subscribers: { type: integer }, worklogs: { type: integer }, email_messages: { type: integer }, requests: { type: integer }, surveys: { type: integer } } }, undo_until: { type: string, format: date-time }, undone_at: { type: [string, 'null'], format: date-time }, last_sync_id: { type: integer, format: int64 } } }
    CsatConfig: { type: object, properties: { scope: { type: string, enum: [workspace, team] }, team_id: { type: [string, 'null'] }, enabled: { type: boolean }, enabled_inherited: { type: boolean }, template_id: { type: [string, 'null'] }, send_delay_s: { type: integer, minimum: 0, maximum: 2592000 }, min_interval_days_per_contact: { type: integer, minimum: 0, maximum: 365 }, alert_below: { type: integer, minimum: 0, maximum: 5 }, exclude_label_ids: { type: array, items: { type: string } }, in_ticket_prompt: { type: boolean }, version: { type: integer } } }
    CsatConfigInput: { allOf: [ { $ref: '#/components/schemas/CsatConfig' }, { type: object, required: [scope, expected_version] } ] }
    CsatTemplate: { type: object, properties: { id: { type: string, format: uuid }, name: { type: string }, team_id: { type: [string, 'null'] }, is_default: { type: boolean }, scale_max: { type: integer, const: 5 }, question: { type: object, additionalProperties: { type: string } }, comment_prompt: { type: [object, 'null'] }, thanks_message: { type: [object, 'null'] }, allow_comment: { type: boolean }, comment_required_below: { type: [integer, 'null'], minimum: 2, maximum: 5 }, deliver_email: { type: boolean }, deliver_in_ticket: { type: boolean }, expires_after_days: { type: integer, minimum: 1, maximum: 90 }, email_template_key: { type: string }, version: { type: integer } } }
    CsatSurveyPublic: { type: object, properties: { survey_id: { type: string }, state: { type: string, enum: [sent, answered, expired] }, issue_identifier: { type: string }, issue_title: { type: string }, agent_display: { type: [string, 'null'] }, question: { type: string }, comment_prompt: { type: [string, 'null'] }, comment_required_below: { type: [integer, 'null'] }, scale_max: { type: integer }, language: { type: string }, thanks_message: { type: [string, 'null'] }, your_score: { type: [integer, 'null'] } } }
    CsatAnswer: { type: object, required: [score], properties: { score: { type: integer, minimum: 1, maximum: 5 }, comment: { type: [string, 'null'], maxLength: 4000 } } }
    CsatResults: { type: object, properties: { sent: { type: integer }, answered: { type: integer }, response_rate: { type: number }, avg_score: { type: [number, 'null'] }, csat_pct: { type: [number, 'null'], description: share of scores 4 and 5 }, distribution: { type: object, additionalProperties: { type: integer } }, groups: { type: array, items: { type: object, properties: { key: { type: string }, label: { type: string }, answered: { type: integer }, avg_score: { type: number }, csat_pct: { type: number } } } }, hidden_count: { type: integer, description: restricted-issue responses excluded (S1) } } }
    CsatResponsePage: { type: object, properties: { nodes: { type: array, items: { type: object, properties: { id: { type: string }, issue_id: { type: string }, issue_identifier: { type: string }, score: { type: integer }, comment_text: { type: [string, 'null'] }, agent_id: { type: [string, 'null'] }, customer_id: { type: [string, 'null'] }, source: { type: string }, created_at: { type: string, format: date-time } } } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    EmailAddressInput:
      type: object
      properties:
        address: { type: string, format: email }
        display_name: { type: [string, 'null'], maxLength: 120 }
        team_id: { type: string, format: uuid }
        issue_type_id: { type: [string, 'null'], format: uuid }
        template_id: { type: [string, 'null'], format: uuid }
        default_priority: { type: [integer, 'null'], minimum: 0, maximum: 4 }
        default_assignee_id: { type: [string, 'null'], format: uuid }
        initial_status_id: { type: [string, 'null'], format: uuid }
        default_visibility: { type: string, enum: [customer_shared, internal] }
        domain_id: { type: [string, 'null'], format: uuid }
        inbound_mode: { type: string, enum: [ses, imap, forward] }
        inbound_integration_id: { type: [string, 'null'], format: uuid }
        outbound_integration_id: { type: [string, 'null'], format: uuid }
        reply_to_mode: { type: string, enum: [same, token] }
        sender_policy: { type: string, enum: [anyone, known_domains, known_contacts] }
        unknown_sender_action: { type: string, enum: [quarantine, reject_silent, create_ticket] }
        send_ack: { type: boolean }
        ack_template_key: { type: string }
        signature_json: { type: [object, 'null'] }
        max_attachment_bytes: { type: integer, minimum: 0, maximum: 26214400 }
        is_enabled: { type: boolean }
        expected_version: { type: integer }
    EmailAddress: { allOf: [ { $ref: '#/components/schemas/EmailAddressInput' }, { type: object, required: [id, intake_source_id, inbound_state], properties: { id: { type: string, format: uuid }, intake_source_id: { type: string, format: uuid }, inbound_state: { type: string, enum: [unverified, ok, error, disabled] }, inbound_last_polled_at: { type: [string, 'null'], format: date-time }, inbound_last_error: { type: [string, 'null'] }, ses_forward_address: { type: [string, 'null'], description: address to forward to when inbound_mode is forward }, version: { type: integer } } } ] }
    EmailDomain: { type: object, properties: { id: { type: string, format: uuid }, domain: { type: string }, status: { type: string, enum: [pending, verified, failed, disabled] }, spf_status: { type: string }, dkim_status: { type: string }, dmarc_status: { type: string }, dns_records: { type: object, properties: { schema_version: { type: integer }, records: { type: array, items: { type: object, properties: { type: { type: string }, name: { type: string }, value: { type: string }, purpose: { type: string, enum: [dkim, spf, dmarc, mx, verification] }, status: { type: string } } } } } }, last_checked_at: { type: [string, 'null'], format: date-time }, verified_at: { type: [string, 'null'], format: date-time } } }
    EmailTemplateInput: { type: object, required: [subject, body_json], properties: { subject: { type: string, maxLength: 300 }, body_json: { type: object }, is_enabled: { type: boolean }, expected_version: { type: integer } } }
    EmailTemplate: { allOf: [ { $ref: '#/components/schemas/EmailTemplateInput' }, { type: object, properties: { event_key: { type: string }, language_code: { type: string }, team_id: { type: [string, 'null'] }, source: { type: string, enum: [team, workspace, default] }, version: { type: integer }, allowed_fields: { type: array, items: { type: string } } } } ] }
    Suppression: { type: object, properties: { id: { type: string, format: uuid }, address: { type: string }, reason: { type: string, enum: [bounce_hard, bounce_soft_repeated, complaint, manual, unsubscribe] }, expires_at: { type: [string, 'null'], format: date-time }, created_at: { type: string, format: date-time } } }
    SuppressionPage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Suppression' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    EmailMessage: { type: object, properties: { id: { type: string, format: uuid }, direction: { type: string, enum: [in, out] }, purpose: { type: string }, status: { type: string }, status_detail: { type: [string, 'null'] }, from_address: { type: string }, from_name: { type: [string, 'null'] }, to_addrs: { type: array, items: { type: object } }, cc_addrs: { type: array, items: { type: object } }, subject: { type: [string, 'null'] }, body_text: { type: [string, 'null'] }, match_method: { type: [string, 'null'] }, is_auto_submitted: { type: boolean }, importance: { type: string, enum: [normal, not_important, keep] }, issue_id: { type: [string, 'null'] }, comment_id: { type: [string, 'null'] }, bounce_type: { type: [string, 'null'] }, bounce_diagnostic: { type: [string, 'null'] }, sent_at: { type: [string, 'null'], format: date-time }, delivered_at: { type: [string, 'null'], format: date-time }, received_at: { type: [string, 'null'], format: date-time }, attachments: { type: array, items: { type: object, properties: { file_id: { type: [string, 'null'] }, name: { type: [string, 'null'] }, skipped_reason: { type: [string, 'null'] } } } } } }
    EmailMessagePage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/EmailMessage' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    EmailParticipant: { type: object, properties: { email: { type: string }, name: { type: [string, 'null'] }, role: { type: string, enum: [requester, cc] }, is_muted: { type: boolean }, contact_id: { type: [string, 'null'] } } }
    IntakeSourceInput:
      type: object
      properties:
        kind: { type: string, enum: [email, form, slack, api] }
        name: { type: string, maxLength: 120 }
        team_id: { type: string, format: uuid }
        issue_type_id: { type: [string, 'null'], format: uuid }
        integration_id: { type: [string, 'null'], format: uuid }
        template_id: { type: [string, 'null'], format: uuid }
        default_priority: { type: [integer, 'null'], minimum: 0, maximum: 4 }
        default_assignee_id: { type: [string, 'null'], format: uuid }
        initial_status_id: { type: [string, 'null'], format: uuid }
        default_visibility: { type: string, enum: [customer_shared, internal] }
        is_enabled: { type: boolean }
        config: { type: object, description: schema per 05 6.2.1; email kind must be {} }
        expected_version: { type: integer }
    IntakeSource: { allOf: [ { $ref: '#/components/schemas/IntakeSourceInput' }, { type: object, required: [id, kind], properties: { id: { type: string, format: uuid }, last_received_at: { type: [string, 'null'], format: date-time }, version: { type: integer } } } ] }
```

## 5. Events, notifications, webhooks, realtime

### 5.1 Emitted (catalogue names; all via `outbox.Emit` in the transaction of the change)

| Area | Events |
|---|---|
| Composer | `comment.created` (external/internal; `source` `ui|macro|canned|email`; `is_first_staff_reply` feeds SLA first response; amendment B of `F16-events.md`), `issue.status_changed` (via `via=manual` or `macro`), `canned_response.used` (analytics only), `reminder.*` owned by 06 |
| Queue | `issue.assignee_added` (`source=claim` for `I`/claim next, `source=rule` for round robin), `issue.assignee_removed`, `queue_config.updated`, `queue.round_robin_assigned` (F16 addenda) |
| Library | `canned_category.created|updated|deleted`, `canned_response.created|updated|deleted|used`, `macro.created|updated|deleted|executed` |
| Merge | `issue.merged`, `issue.merge_undone` (emitted by 02; payload moved counts include F16 hook results) |
| CSAT | `csat_survey.scheduled|sent|expired|skipped`, `csat_response.submitted`, `csat_template.created|updated|archived`, `csat_config.updated` (addenda) |
| Email | `email_message.received|matched|rejected|queued|sent|bounced|complained|failed|quarantined|released|delivered|importance_changed|unsubscribed`, `email_suppression.added|removed`, `issue_participant.added|removed`, `email_address.created|updated|deleted`, `email_domain.created|removed|verification_changed`, `email_template.created|updated|reset` |
| Intake | `intake_source.created|updated|deleted` |

Idempotency keys as the catalogue letters: `email_message.*` `X` (`email:{ws}:{direction}:{message_id_header}`), `csat_survey.*` `T`/`N`, merge `N`. Ordering key = issue id for `email_message.*`.

### 5.2 Consumed
`issue.created` (auto-assign round robin, ack mail, intake bookkeeping), `issue.status_changed`/`issue.completed`/`issue.canceled`/`issue.reopened` (CSAT schedule/cancel, customer notification mail), `comment.created` external by staff on email-channel tickets (enqueue outbound mail), `issue.merged`/`issue.merge_undone` (CSAT survey repoint is done inside the hook, not by event), `customer_domain.removed` (re-resolve stub contacts: no-op), `email_domain.verification_changed` (UI badge), `integration.status_changed` (inbound state), `issue.deleted` (cancel scheduled surveys, drop presence).

### 5.3 Notifications (06 types)
`customer_reply` (staff, on customer comment/email), `ticket_reply`, `ticket_status`, `ticket_survey` (customers; email via templates `ticket_reply`, `ticket_status`, `csat_request`; in-app in portal), `system_notice` (low CSAT score <= `csat.alert_below` to team lead, hard bounce to sender, quarantine pile-up (>=10 pending), domain regression, inbound state error, IMAP poll failing 3 times).

### 5.4 Webhooks
None new. `Comment` and `Issue` webhook models carry the effects (internal notes excluded by default). `email_message.*` are never webhooked.

### 5.5 Realtime
SSE invalidations (`GET /v1/events`): channel `queue:<team_id>` receives `issue` invalidations for the 5 views (coalesced 1 s); channel `issue:<id>` for conversation. Presence: **no SSE in Lambda mode**; clients poll `GET /v1/presence?issue_ids=` (visible list rows, every 10 s) and the beat response of an open ticket returns other viewers. In container mode an optional `presence` SSE invalidation is coalesced to 2 s (D-sd-6).

## 6. Permissions and visibility

| Surface | Atoms (existing names) | Scope | Audit |
|---|---|---|---|
| Queue read, views | `servicedesk.read` | team | none |
| Claim / claim next | `servicedesk.queue.claim`, `issue.assign.self` | team | log |
| Assign others | `servicedesk.queue.assign_others` (new, SL/AD) | team | log |
| Queue config, round robin | `servicedesk.queue.manage` | team | log |
| Presence | `servicedesk.presence`, `issue.read` | team | none |
| Reply external / internal | `comment.create.external` / `comment.create.internal`; `issue.transition` for status; `issue.update` for fields; per-field `field.<key>.edit` and `workflow.transition.<from>.<to>` evaluated by 02 | issue | log |
| Translate-my-reply | `translation.reply_preview` | team | none |
| Canned | `canned.read`, `canned.manage` (`own_only` = personal; shared needs unconditioned) | workspace/team | log |
| Macros | `macro.read`, `macro.run`, `macro.manage` (`own_only` = personal) | team | log |
| Merge | `issue.merge` | team | log |
| CSAT | `csat.read` (`own_only` = own tickets), `csat.manage`, `csat.export`, `csat.respond` (customer, `same_customer`) | workspace/team | log; export `security` |
| Email | `email.address.manage`, `email.address.test`, `email.domain.verify`, `email.template.manage`, `email.suppression.manage`, `email.message.read`, `email.raw.read`, `email.quarantine.manage`, `email.message.mark`, `integration.email.manage` | workspace/team | per catalogue (`email.raw.read` and domain verify `security`) |
| Intake | `intake.manage` (+`team.settings.servicedesk.edit` team scope) | workspace/team | log |
| Impersonation of requester | `issue.create.on_behalf` for API intake and agent "create on behalf" | workspace/team/customer | log |

Visibility rules:
- **Staff-only surfaces**: queue, presence, canned, macros, email messages, quarantine, suppressions, domains, templates, CSAT results. Customers/guests get `403 forbidden` on every path of section 4 except the three CSAT answer endpoints and form submit. Existence of internal resources is never revealed to them (`404` for object ids).
- **Customers** see: their ticket conversation (external comments only; email-origin comments render like any comment, author per `assignee_display`), their CSAT prompt, their own CSAT answer. Never email metadata, participants of others, internal notes, SLA internals (05 7.4).
- **Restricted issues (S1)**: queue, search, presence, CSAT results/hidden counts, quarantine matching, outbound mail recipients, merge (`security_level_mismatch`) apply the level predicate in SQL (05 7.7). Presence on a restricted issue is only readable by level members.
- **Security**: the unauthenticated endpoints (`/email/inbound`, `/email/webhooks/*`, `/csat/{token}`, `/email/unsubscribe/{token}`) resolve tenant only through the `SECURITY DEFINER` functions of 05 7.6 and respond identically for unknown and invalid ids.
- Email loop/rate limit counters are per workspace (`email_loop_state`), never global.

## 7. Business rules and edge cases

**Queue and claim**
- RULE-1: queue results = `VisibleIssues(actor)` AND team AND view filter AND optional user filter; default order `sla_next_due_at ASC NULLS LAST, id`; keyset cursor encodes `(sla_next_due_at, id)`.
- RULE-2: claim runs in one tx: lock the row `FOR UPDATE`, if `assignee` non-empty and not the actor -> `409 already_claimed` with `extensions.assignee`; else `issues.Service.PatchTx(assignees, Source=claim)`; claiming a ticket already assigned to self is a no-op `200`.
- RULE-3: claim next picks the first row of `service_desk.queue.claim_next_view` with `FOR UPDATE SKIP LOCKED LIMIT 1`; two agents calling simultaneously never receive the same ticket; empty queue = `404 not_found` with `extensions.reason=queue_empty`.
- RULE-4: round robin (`service_desk.queue.auto_assign='round_robin'`) assigns on `issue.created` only for channels `email|form|slack|api` with no assignee, picking the next team member (ordered by user id) after `queue_rr_state.last_user_id` who is active, internal, holds `servicedesk.queue.claim` on the team; if none eligible the ticket stays unassigned. The cursor update and the assignment commit together.
- RULE-5: bulk assign is per-item; failures (permission, level) do not abort other items; max 100.

**Presence and collision**
- RULE-6: a beat upserts `(ws, issue, user)`; `expires_at = now()+30 s`; `state='left'` deletes the row. Two tabs of one user are one row (last write wins). Client interval 10 s while the ticket tab is visible and focused; stops when hidden.
- RULE-7: collision exists when another agent has a non-expired `composing` row for `external`, or posted an external comment within `service_desk.collision_window_s` (default 120) after the composer opened (`collision_token` = latest other-agent external `comment_id` seen). The reply API returns `409 collision_detected` (with `extensions.others`) unless `send_anyway=true`. Internal notes never collide.
- RULE-8: presence never writes events, audit or outbox; a failing presence call never blocks the UI (fail open); customers get `403`.
- RULE-9: if the team has a very high rate (>500 beats/s), switch adapter config `presence.adapter=redis` (no code change).

**Composer**
- RULE-10: default visibility from `service_desk.composer.default_visibility` (`external`); switching to internal changes the editor chrome (yellow tint, "Internal note, customer will not see this"); a canned response with `visibility=internal` forces the toggle. External reply on a customer-less/stub-less ticket is allowed (email channel) but warns when `issue_email_participants` has no deliverable recipient.
- RULE-11: `POST /issues/{id}/reply` is atomic: validate -> (translate) -> create comment -> optional transition (+`set_fields`) -> optional cc add -> optional follow-up -> enqueue mail. Any gate failure (`422 gate_failed`) rolls back **the comment too** so the agent can fix fields and resend the same body (matches 12 section 6 retry model).
- RULE-12: translate-my-reply: `translate.preview_hash` must equal the SHA-256 of `(body_text, target_language, glossary_version)`; stale hash = server re-translates (never sends unseen text). Comment body = translated text; `comments.original_body_json` = agent text; `send_original_too` appends the original as a quoted second block. If translation fails after preview: `502` is not used; return `422 validation_failed` code `translation_unavailable`, nothing posted. Internal notes are never translated.
- RULE-13: attachments (`file_ids`) must belong to the actor's uploads, status `clean` after scan; infected/pending file = `422` `file_not_ready`; outbound mail attaches up to the provider cap (SES 40 MB total raw; we cap 20 files and 20 MB); larger files are sent as portal links.
- RULE-14: follow-up: `followup.in_hours|remind_at` creates a 06 `reminders` row for the author on this issue (one open per user+issue, replaces the existing); it is cancelled when the customer replies or the issue completes.
- RULE-15: send-and-set-status keyboard variants map to preset statuses by status category: `Mod+Enter` send only; `Mod+Shift+Space` then `S` opens the "Send and set status" menu (letters: `W` waiting on customer, `R` resolved, `P` pending; `Mod+Alt+Enter` is no longer bound) and `W` sends and sets `waiting on customer` (first status flagged by an enabled workspace SLA pause rule, else first `started` category non-default); `Mod+Shift+Enter` send and resolve (first `completed` category status). Presets configured per team in the composer menu; if absent the menu item is disabled with a tooltip.
- RULE-16: drafts autosave in `issue_drafts` (02) per issue per user every 3 s locally (sync store), persisted to server at most every 15 s; cleared on send.
- RULE-17: editing or deleting a sent external comment follows 02 (`comments.allow_edit_window_minutes`); the already sent email is not recalled (UI states this).

**Canned and macros**
- RULE-18: shortcut resolution order personal > team > workspace; same shortcut at different scopes allowed, same scope unique.
- RULE-19: render picks language: ticket customer's locale (`customer_contacts.locale`, else `issues.source_lang`) -> workspace default -> `default_language`; merge fields allow-list of 05 5.3; missing value uses `fallback`, else empty; unknown key on save = `422 validation_failed` code `merge_field_unknown`.
- RULE-20: canned bodies contain no scripts; HTML is never stored, only ADR-007 JSON.
- RULE-21: macro run executes `items` in order inside one tx via the normal services as the running user; a `reply` item posts a comment through the same path as the composer (collision check skipped, `send_anyway` implied, documented); any failure rolls back everything and returns the failing index. A macro whose reference vanished is `is_valid=false`, listed in the admin "needs attention" tab, and `run` returns `422 macro_invalid`.
- RULE-22: `macro.executed` increments `template_usage_daily` through the batched consumer; counters are approximate.
- RULE-23: personal macros/canned are invisible to others including admins in lists (admins can see usage totals only).

**Merge**
- RULE-24: merge source must be open, not already merged, same workspace, not the target, both visible to the actor; cross security level = `409 security_level_mismatch`; customers differing = allowed with warning note recorded.
- RULE-25: `MergeHook.OnMerge` re-points `email_messages.issue_id`, `issue_email_participants` (dedupe by email), `customer_request_issues`, `csat_surveys` (open survey of the source handled by RULE-26), and stops the source's SLA timers (written as `sla.Stop(source,'canceled')`; F15 has no `Stop`, its call is `sla.Engine.Recompute`, and F15 does not specify the effect of a ticket merge on SLA timers: Missing specification, tracked in `review/stage1/REVIEW-FIXES.md` (C-016, Q-25)); the ids moved are returned for `issue_merges.cross_domain` so undo reverses exactly. Presence rows of the source are deleted.
- RULE-26: open CSAT survey of the source is cancelled with `skipped(reason='reopened')`; undo does not resurrect it.
- RULE-27: subject-token mail for the source key after the merge is matched through `issues.merged_into_issue_id` to the target (reply lands on the target).
- RULE-28: undo valid until `issue_merges.undo_until`; after that `409 undo_expired`; if either ticket changed after merge in a conflicting way: `409 conflict` listing items.
- RULE-29: the requester of the source receives `ticket_merged` mail only if `notify_requester` and the source was external-visible; it names the target key only if visible to them (R18).

**CSAT**
- RULE-30: default off (`csat.enabled=false` at workspace). Effective value = team override else workspace. Plan `csat` required to enable; downgrade disables sending but keeps data.
- RULE-31: on transition into a `completed` category: if effective enabled, survey is created `scheduled` at `now()+csat.send_delay_s`; skip reasons recorded: `disabled` (not created: no row), `excluded_label`, `no_recipient`, `suppressed_address` (in-ticket only remains if `deliver_in_ticket`), `recent` (another survey to the same contact within `min_interval_days_per_contact`), `reopened` (reopen before send).
- RULE-32: one open survey per issue (DB partial unique). A reopen then re-resolve creates a new survey only if the earlier one was not answered.
- RULE-33: token = `<ws_short>.<32 random bytes b64url>`, stored as SHA-256; only the email contains it. Answering by token: allowed once; second answer `410 survey_closed`; expired `410`; score 1-5 else `422`; comment max 4000; `comment_required_below` enforced (`422 comment_required`). Public GET shows question only; it never reveals ticket content beyond key and title, and never the customer or agent email (agent per `assignee_display`).
- RULE-34: in-ticket prompt: shown to the requester (and customer admins in org mode, but only the requester or an admin may answer; first answer wins) while the survey is `sent` and `deliver_in_ticket`; `in_ticket_shown_at` set on first render.
- RULE-35: `csat_response.submitted` with score <= `csat.alert_below` creates `system_notice` to the team lead(s); customers' answer is visible to staff with `csat.read`; `own_only` limits agent to surveys where `agent_id = self`.
- RULE-36: results never include restricted-issue responses beyond `hidden_count` for users lacking level access; export strips emails unless `csat.export`.
- RULE-37: expiry job marks `sent` surveys past `expires_at` as `expired` (event) and removes the prompt.

**Email: addresses, domains, providers**
- RULE-38: `email_addresses.address` is globally unique (409 `address_taken`); a workspace cannot create an address on a domain owned by another workspace's verified `email_domains`; a custom-domain address requires `email_domains.status='verified'`; instance default sender domain addresses (e.g. `acme@inbound.draqen.app`) need no domain.
- RULE-39: `inbound_mode=imap` requires `inbound_integration_id` (type `email_inbound`); `ses` uses the instance SES rule set (address added to the SES receipt rule by a provisioning job, `forward` shows an alias address the customer forwards to). Test button runs outbound send and inbound self-test (sends a probe with header `X-Draqen-Probe` and waits 30 s).
- RULE-40: outbound provider resolution: address `outbound_integration_id` -> domain `integration_id` -> workspace default `email_sender` integration -> instance default SES. Secrets are only read through `integrations.Get` (decrypted in memory, never logged, never returned by the API).
- RULE-41: domain verification states `pending|verified|failed|disabled`; SPF/DKIM/DMARC each `unknown|pass|fail|missing`. Domain is `verified` when DKIM = pass and SPF = pass; DMARC missing/`p=none` is a warning, not a blocker (UI shows recommendation). A regression after `verified` (DKIM fail twice in a row at 15 min) sets `failed`, emits `email_domain.verification_changed`, notifies admins and **falls back to the instance default sender** (From rewritten to the instance domain with Reply-To = the support address) so mail keeps flowing.
- RULE-42: free-mail domains (gmail.com etc.) are rejected for `email_domains`.

**Email: inbound, threading, stubs, attachments**
- RULE-43: pipeline order is exactly 05 6.4 steps 1-8; the raw `.eml` is stored first (KMS), the DB row second; a duplicate `Message-ID` (unique `(workspace_id,direction,message_id_header)`) returns success without side effects.
- RULE-44: threading order: (a) `In-Reply-To` then `References` newest-first against `message_id_header`; (b) `[KEY-n]` subject token (regex `\[([A-Z][A-Z0-9]{1,9}-\d+)\]`, keys resolved through `team_key_aliases` and `external_refs`), accepted only if the sender is a participant (requester, contact of the ticket's customer, in `issue_email_participants`, or internal user); (c) reply token (`reply_to_mode=token`) HMAC. A (b)/(c)-only match from a non-participant creates a **new** ticket with a "possibly related to KEY-n" note. Match on a restricted-issue by a non-member = new ticket.
- RULE-45: matched ticket in completed/canceled category: reopen if `service_desk.reopen_on_customer_reply` and age since resolve <= `reopen_window_days` (via `issues.Service.PatchTx(status_id=reopen target, Source=customer_reopen)` (F06 `Via=customer_reopen`)), else create a new ticket with relation `related` to the old.
- RULE-46: body extraction strips quoted history (marker `service_desk.email.quote_reply_marker`, `On ... wrote:`, `>` blocks, Outlook headers) and signatures (heuristic), keeps `body_text` in `email_messages`; the comment contains the stripped text plus a "Show full email" link; HTML is sanitised (allow-list), remote images blocked by default, `cid:` images become attachments.
- RULE-47: sender resolution (05 6.4 step 6): contact by email -> contact; else `customer_domains` verified match with `create_contacts_from_email` -> `customers.EnsureContact` creating stub user (`users.status='stub'`, `member_type=customer`, never a seat); else stub user with `customer_id=null` (forced `own` visibility mode). Stub is claimed on first login by magic link (01); the stub keeps `users.id`.
- RULE-48: sender policy `known_domains`/`known_contacts` + `unknown_sender_action`: `quarantine` stores with `status=quarantined` (30-day purge) and pings agents (`system_notice` when >= 10 pending); `reject_silent` stores the row with `status='failed'`, `status_detail='sender_policy'` and sends nothing (D-F16-8 default); `create_ticket` creates ticket as `anyone`.
- RULE-49: attachments: per address limit `max_attachment_bytes` (default 10 MB, capped by workspace/instance), max 20 files, blocked extension list (instance config), each goes through the scan hook; failures recorded in `email_message_attachments.skipped_reason` and a placeholder line is appended to the comment ("1 attachment was not saved: too_large"). Inline `cid:` images are stored with `disposition=inline`, visibility `customer`.
- RULE-50: ticket creation from email uses `intake_sources` mapping (team, type, template, priority, assignee, status, visibility) and sets `issues.channel='email'`, `intake_source_id`; requester = stub/contact user; `issue_email_participants` gets From (`requester`) and To/Cc excluding our own addresses; CC of agents (internal users) are recorded as subscribers instead.
- RULE-51: the ack mail (`send_ack`) is sent only for new tickets, once per `(sender, 10 min)`, never to auto-submitted senders, using template `ticket_received` in the sender's language (stub locale from `Accept-Language`-like heuristic: header `Content-Language`, else workspace default).

**Email: outbound**
- RULE-52: an external comment on a ticket whose requester/participants have deliverable addresses enqueues `email.send` (also for portal-origin tickets when the contact prefers email per notification prefs). Internal comments never create mail. Message-ID `<uuid@sender-domain>` is persisted **before** send. `In-Reply-To` = latest message of the thread, `References` = chain (max 20). Subject `Re: <title> [KEY-n]` for replies; first mail of a ticket created by agent: `[KEY-n] <title>`.
- RULE-53: recipients = requester + `role='cc'` and not muted/removed, minus suppressed (silently skipped, row `suppressed` if all removed); BCC never used. At most 50 recipients.
- RULE-54: all automatic mail (ack, CSAT, notifications) carries `Auto-Submitted: auto-generated`, `X-Auto-Response-Suppress: All`, `Precedence: bulk`, and `List-Unsubscribe` + `List-Unsubscribe-Post: List-Unsubscribe=One-Click` for CSAT/notification classes. Human agent replies carry none of these.
- RULE-55: retry policy: transient provider error -> exponential backoff 1 m, 5 m, 30 m, 2 h, 6 h (5 attempts), then `failed` + `email_message.failed` + `system_notice`; permanent error (invalid address/provider 5xx class) -> `failed` immediately. `attempts`, `next_attempt_at` updated; manual retry endpoint is the "Retry" button calling `POST /v1/jobs/retry` (06) for the `email.send` job.
- RULE-56: provider events: `delivered` -> `status=delivered`; `bounce_hard` -> `bounced`, suppression `bounce_hard`, `email_message.bounced`; `bounce_soft` -> `deferred`, 3 soft bounces to an address within 7 days -> suppression `bounce_soft_repeated` (expires 7 days); `complaint` -> `complained`, suppression `complaint` (never expires), admin notice. A bounce on an agent's reply adds an internal system comment "Delivery to x failed: <diagnostic>" visible to staff only.
- RULE-57: correlation `(provider, provider_message_id)` via `resolve_email_provider_message`; unknown ids are acknowledged (204) and ignored; provider signatures verified (SNS cert, SendGrid ECDSA, Mailgun HMAC); replay window 15 min.
- RULE-58: outbound sending respects `emails_sent` usage metering and plan limits (`email_channel`); over limit = `queued` stays with `status_detail='plan_limit'` and an admin notice, nothing is dropped silently.

**Loop protection**
- RULE-59: drop (store, `status=dropped_*`, no ticket, no ack) when: `Auto-Submitted != no`, `Precedence: bulk|junk|list`, `X-Autoreply`/`X-Autorespond`, `X-Auto-Response-Suppress` present, empty `Return-Path`, subject starts with `Out of Office|Automatic reply|Undeliverable`, sender equals one of our support addresses or any `email_addresses.address` of the instance, or `References` consists only of our auto messages and sender is auto; rate limit > `service_desk.email.max_per_sender_per_hour` (20) blocks the sender for 1 h (`dropped_rate_limited`); robots (>=3 auto replies in 24 h) get no further automatic mail.
- RULE-60: the suppression check applies to every outbound; a suppressed address replying to us still creates tickets (inbound is unaffected).

**Intake sources**
- RULE-61: kinds `email|form|slack|api`; `form` is authenticated customer only; `api` requires an API key listed in `config.allowed_api_key_ids` (empty = any key with `issue.create`) and `allow_customer_assertion` + `issue.create.on_behalf` to set `customer_id/requester`; `slack` needs a `slack` integration, trigger by reaction/mention per config, reply sync only external comments when `post_external_comments_only`.
- RULE-62: all kinds go through `IntakeIngest` → `issues.Create` (gates, SLA hook, events); `channel` and `intake_source_id` are always set; disabled sources reject with `404`; archived sources keep old tickets working.
- RULE-63: a team may have several sources; an email address belongs to exactly one email source (1:1).

**Tenancy and limits**
- RULE-64: all tables under RLS; every system path first resolves the workspace (05 7.6) then `SET LOCAL app.workspace_id`. An address of workspace A can never route to B.
- RULE-65: plan limits: `email.addresses.max`, `email.custom_domains.max`, `sla`-independent; exceeding = `402 entitlement_required` (`feature` key and `limit`). Free plan: no desk endpoints (402).
- RULE-66: i18n error keys: `desk.queue.already_claimed`, `desk.reply.collision`, `desk.reply.file_not_ready`, `desk.reply.translation_unavailable`, `desk.macro.invalid`, `desk.merge.level_mismatch`, `desk.merge.undo_expired`, `desk.csat.survey_closed`, `desk.csat.comment_required`, `desk.email.address_taken`, `desk.email.domain_taken`, `desk.email.domain_in_use`, `desk.email.template_field_unknown`, `desk.email.limit_reached`.
- RULE-67: import/sync origin: tickets created by importers (`origin<>native`) never trigger acks, CSAT or round robin (flag `origin_tag` check) so migrations do not email customers.
- RULE-68: soft delete: canned/macros/templates archive (`archived_at`), 90 days kept for audit; quarantined mail purged at 30 days; presence ephemeral.
- RULE-69 (D-F16-2 answered) **Sender name mode.** The From display name of customer emails is resolved per outbound message from the issue's project, else the issue's team, else the workspace (`service_desk.email.sender_name_mode`, first set value wins). `address` (default): display name is the support address `display_name` (team/support name, for example "Acme Support"); no staff name appears in From, in the signature or in the greeting. `agent_first_name`: From display name is `"<agent first name> from <support name>"` (for example "Maria from Acme Support") where the agent is the comment author (first token of `users.display_name`, never the surname, never the email); address, Reply-To and `Message-ID` stay those of the support address, so threading is unchanged. Fallbacks to `address` form: author is not an internal member (bot, rule, integration), `assignee_display` of the issue's customer is `team` (customer-level hide setting wins over the mode; the preview marks this), or the first name is empty. The signature block `{{agent.first_name}}` merge field renders only under `agent_first_name`. Only workspace admins with `servicedesk.settings.manage` (existing atom) change it at workspace scope; team leads at team scope with `team.settings.edit`; project scope with `project.edit`. Change is audited (`log`), takes effect for the next outbound mail, never rewrites stored messages. The composer shows the resolved From line above the editor so agents see exactly what the customer will see. Value stored on the outbound row as `sender_name_mode_used` in `email_messages.meta` for support diagnostics.

## 8. Backend design

### 8.1 Package layout (files <= ~80 lines each)

```
internal/desk/
  module.go                      // wiring, Presence adapter selection
  queue/{handler_list.go, handler_views.go, handler_config.go, handler_claim.go, handler_assign.go,
         service.go, query.go, views.go, roundrobin.go, consumer_autoassign.go}
  presence/{handler.go, service.go, pg_unlogged.go, memory.go, redis.go, sweep_job.go, collision.go}
  composer/{handler_reply.go, service.go, translate.go, followup.go, statuspreset.go, mail_enqueue.go}
  canned/{handler.go, handler_render.go, service.go, repo.go, mergefields.go, resolve.go, validate.go}
  macros/{handler.go, handler_run.go, service.go, repo.go, runner.go, actions.go, validate.go, usage_consumer.go}
  merge/{handler.go, hook.go, repoint.go}          // MergeHook; issues.Merge lives in 02
  csat/{handler_config.go, handler_templates.go, handler_results.go, handler_public.go, handler_inticket.go,
        service.go, scheduler.go, send_job.go, expire_job.go, token.go, results_query.go, export.go, consumer.go}
  intake/{handler_sources.go, handler_form.go, service.go, ingest.go, slack.go, api.go}
internal/email/
  module.go
  addresses/{handler.go, service.go, repo.go, ses_provision.go, selftest.go}
  domains/{handler.go, service.go, dns.go, verify_job.go}
  templates/{handler.go, service.go, resolve.go, render.go, defaults/<lang>/<event>.json}
  inbound/{edge_ses.go, imap_poller.go, process.go, parse.go, thread.go, sender.go, stub.go, body.go, attach.go, loop.go, policy.go, quarantine.go}
  outbound/{send_job.go, build.go, headers.go, subject.go, recipients.go, retry.go, ack.go}
  providers/{sender.go, ses.go, smtp.go, sendgrid.go, mailgun.go, webhook.go, resolve.go}
  suppression/{service.go, handler.go, unsubscribe.go, expire_job.go}
  messages/{handler.go, repo.go, raw.go, importance.go}
```
Handlers only: authenticate, `authz.Can`, decode, call service, encode. Services own transactions (`pgx.Tx` begins in the service, never in handlers).

### 8.2 Jobs and schedulers (kinds registered in 06; ticks from events.md section 6)
| Job | Trigger | Notes |
|---|---|---|
| `email.send` | enqueued in tx by composer/ack/csat/notifications (outbox -> `notify-email`) | idempotent on `email_messages.id`; row status machine `queued -> sending -> sent` |
| `email.imap_poll` | `tick-integrations` 1 min | picks `email_addresses` by oldest `inbound_last_polled_at`, advisory lock per address |
| `email.domain_verify` | `tick-integrations` 5 min via `email_domains.next_check_at` | 15 min while pending (72 h), daily after |
| `email.sweep_retries` | 1 min | `next_attempt_at <= now()` |
| `email.loop_state_cleanup`, `email.suppression_expire` | hourly | |
| `csat.send` | `claim_due_csat` every minute + SQS delay | |
| `csat.expire` | `tick-expiry` | |
| `presence.sweep` | 60 s | |
| `queue.round_robin` | event consumer `issue.created` | |
| `desk.template_usage_fold` | 1 min batch of `canned_response.used` / `macro.executed` | upsert `template_usage_daily` |
| `email.purge_quarantine` | daily | 30 days |

### 8.3 Hot SQL and indexes

Queue list (view `queue.unassigned`, staff; `$1 ws`, `$2 team`, level predicate `VisibleStaff(actor)` appended):
```sql
SELECT i.id, i.identifier, i.title, i.status_id, i.priority, i.customer_id, i.reporter_id, i.channel,
       i.sla_state, i.sla_next_due_at, i.last_customer_reply_at, i.last_agent_reply_at, i.version
FROM issues i
WHERE i.workspace_id=$1 AND i.team_id=$2 AND i.deleted_at IS NULL
  AND i.status_category NOT IN ('completed','canceled')
  AND NOT EXISTS (SELECT 1 FROM issue_assignees a WHERE a.issue_id=i.id)          -- queue.unassigned
  AND (i.sla_next_due_at, i.id) > ($cursor_due, $cursor_id)                        -- keyset (NULLS LAST handled by COALESCE sentinel 'infinity')
ORDER BY COALESCE(i.sla_next_due_at,'infinity'), i.id
LIMIT $first+1;
```
Relies on 02/05 index `(workspace_id, team_id, sla_next_due_at, id) WHERE deleted_at IS NULL AND sla_state IN ('ok','at_risk','breached')` plus assignee partial index; "Waiting on customer": `(workspace_id, team_id, last_customer_reply_at desc nulls last, id)`. `viewers` are attached by one batched `Presence.List` call (<= 50 ids) after the page query; counts for view badges are computed lazily (`count=true`, max 1000 shown as `1000+`).

Claim next:
```sql
BEGIN;
SELECT i.id FROM issues i
WHERE <same predicate as the claim_next_view>
ORDER BY COALESCE(i.sla_next_due_at,'infinity'), i.id
LIMIT 1 FOR UPDATE OF i SKIP LOCKED;
-- then issues.Service.PatchTx(tx, actor, id, {assignees:[actor]}, Source='claim'); COMMIT
```
Presence:
```sql
INSERT INTO presence (workspace_id,issue_id,user_id,state,composing_visibility,client_id,heartbeat_at,expires_at)
VALUES ($1,$2,$3,$4,$5,$6,now(),now()+interval '30 seconds')
ON CONFLICT (workspace_id,issue_id,user_id) DO UPDATE
SET state=EXCLUDED.state, composing_visibility=EXCLUDED.composing_visibility, client_id=EXCLUDED.client_id,
    heartbeat_at=now(), expires_at=now()+interval '30 seconds';
SELECT p.user_id,p.state,p.composing_visibility,p.heartbeat_at FROM presence p
WHERE p.workspace_id=$1 AND p.issue_id = ANY($2) AND p.expires_at > now() AND p.user_id <> $3;
```
Thread match (step a): `SELECT issue_id FROM email_messages WHERE workspace_id=$1 AND message_id_header = ANY($2) AND issue_id IS NOT NULL ORDER BY created_at DESC LIMIT 1` (unique index). CSAT results aggregate uses `csat_responses (workspace_id, team_id, created_at desc)` with `GROUP BY` day/week bucket; at 1M responses a 90-day window scans only the date range; p95 < 300 ms (D budget exception: aggregates allowed 300 ms).
Sender resolution: `customer_contacts (workspace_id, lower(email))` then `customer_domains unique(workspace_id, domain)`.

### 8.4 Key algorithms

**Reply (composer service):**
```
Reply(actor, issueID, in):
  can(actor, atom(in.visibility)); if in.set_status_id: can(issue.transition)
  tx := begin()
  issue := issues.Service.GetTx(tx, actor, issueID, ForUpdate)                      // visibility predicate, version check
  if in.visibility=='external' && !in.send_anyway && collision(issue, in.collision_token): return 409 collision_detected
  body := in.body_json; original := nil
  if in.translate != nil && external: body, original = translate.Reply(body, in.translate)   // hash check, else retranslate
  files := attachments.validateReady(in.file_ids)
  c := comments.Create(tx, {issue, visibility, body, source: canned|macro|ui, original, files})  // emits comment.created, sla hook
  if in.set_status_id||set_fields: issues.Transition/Update(tx, ...)                          // gates may 422 -> rollback all
  participants.addCC(tx, issue, in.cc)
  if in.followup: reminders.Create(tx, actor.ID, issue.ID, at)
  if visibility=='external' && channelWantsEmail(issue): emailMsgID = email.SendTicketMail(tx, {issue, comment:c})
  outbox: canned_response.used if in.canned_response_id
  commit(); return result
```
`collision()`: `exists(presence composing external by other, not expired) OR exists(comments external by other user where id > token and created_at > now()-window)`.

**Macro runner:** load macro (`is_valid`), begin tx, for each item: map to service call with `source='macro'`; `reply` -> `composer.createCommentFromCanned`; assignment `me` -> actor; `group` + `round_robin` -> RR cursor; record `applied[]`; emit `macro.executed` once; usage increment via event; on error return `{failing_index, cause}` and roll back.

**Inbound `ProcessInbound`** (pseudocode of 05 6.4 with decision points):
```
raw -> s3.Put(key); sha := sha256(raw)
route := db.resolve_inbound_address(envelopeTo|toHeaders)    // none -> drop silently
tx := tenantTx(route.ws)
msg := parse(raw); ins := insertEmailMessage(status=received) ON CONFLICT DO NOTHING; if dup return
if reason := loop.Check(msg, route); reason != "" { setStatus(dropped_*); event rejected; return }
if verdict := policy.Evaluate(route.address, msg.From); verdict.Quarantine { setStatus(quarantined); event; return }
issueID, how := thread.Match(msg, route)                      // (a) headers (b) token+participant (c) reply token
sender := sender.Resolve(tx, msg.From, route)                 // contact/domain/stub
files := attach.Process(msg, route)                           // scan hook, limits
if issueID != nil { maybeReopen(); comments.Create(visibility=external, source=email, author=sender.user, email_message_id) }
else { issueID = intake.IngestEmail(tx, route.source, sender, msg) ; maybe ack }
participants.upsert(...); setStatus(matched|ticket_created); events; commit
```
IMAP: per address, `UIDVALIDITY:lastUID` cursor in `inbound_cursor`; fetch UIDs > last (max 200 per poll), `BODY.PEEK[]`, process each in its own tx, advance cursor after each success, on UIDVALIDITY change reset to last 24 h with dedupe by Message-ID; after processing optionally move to folder `Draqen/processed`; auth/TLS error 3 times -> `inbound_state=error`, `system_notice`.
SES: receipt rule stores raw to S3 bucket and publishes SNS -> SQS `email-in`; consumer downloads and calls `ProcessInbound` (the HTTP `POST /v1/email/inbound` is the SNS subscription/confirmation endpoint and the alternative HTTPS path in container mode). Verdicts (`spamVerdict`, `virusVerdict`) map to `spam_score` and quarantine (`FAIL` virus = drop, `FAIL` spam = quarantine).

**Outbound build:** From per RULE-40 and RULE-69 (`display_name` template, resolved `sender_name_mode`), `Message-ID` `uuid@<from-domain>`, headers per RULE-54/52, multipart text+HTML from the comment (HTML produced by the shared renderer + workspace branding header/footer from 03 + signature), quoted-reply marker line at top, portal link, attachments streamed.

**Domain verification:** SES: `CreateEmailIdentity` (Easy DKIM, 3 CNAME) + custom MAIL FROM optional; SPF: `TXT v=spf1 include:amazonses.com ~all` (provider-specific include); DMARC: `_dmarc TXT v=DMARC1; p=none; rua=mailto:...` recommended. `dns.Check` resolves via DoH/`net.Resolver` with 5 s timeout and compares; results persisted in `dns_records.records[].status`. SMTP/SendGrid/Mailgun adapters implement `VerifyDomain/CheckDomain` through their APIs; SMTP returns manual records (SPF/DKIM user-provided selectors, verified by DNS lookup only).

**CSAT scheduling:** consumer of `issue.status_changed` into completed: evaluate enablement (settings inheritance), template, recipient (requester contact; email), skip rules, insert survey `scheduled_at=now()+delay`, event `csat_survey.scheduled`; `claim_due_csat` job: re-check state (reopened? issue deleted? suppressed?), mint token, render template `csat_request` (language = contact locale -> issue source_lang -> workspace default), `SendTemplated` (purpose `csat`), mark `sent`, set `delivery_email_message_id`, event `csat_survey.sent`. Link format `https://<portal-or-app-host>/csat/<token>` (custom domain aware).

**Merge hook:** see RULE-25; implemented with `UPDATE ... WHERE issue_id=$source RETURNING id` per table and the returned ids stored; undo restores by id lists (and refuses ids whose row changed `issue_id` since).

### 8.5 Transaction and outbox rules
Every mutating service method is one tx; events via `outbox.Emit` in the same tx; mail sending and provider calls happen **after commit** in `email.send`. Idempotency: `Idempotency-Key` on POSTs; inbound by Message-ID; provider webhooks by `(provider, provider_event_id)` stored in 06 `integration_event_receipts`.

## 9. UI design

### 9.1 Feature folders
```
src/features/support-desk/
  routes/QueuePage.tsx            // /teams/:key/queue
  queue/{QueueList.tsx, QueueRow.tsx, QueueViewTabs.tsx, SlaCell.tsx, ViewerStack.tsx, ClaimNextButton.tsx, BulkBar.tsx, queueModel.ts, useQueueQuery.ts}
  ticket/{TicketPane.tsx, ConversationThread.tsx, EmailBadge.tsx, EmailThreadPanel.tsx, MergeDialog.tsx, MergedBanner.tsx, UndoMergeToast.tsx}
  composer/{Composer.tsx, VisibilityToggle.tsx, CannedPicker.tsx, TranslatePreview.tsx, SendMenu.tsx, FollowUpPopover.tsx, CollisionBanner.tsx, AttachmentTray.tsx, useComposerDraft.ts, usePresenceBeat.ts}
  macros/{MacroMenu.tsx, MacroRunDialog.tsx}
  context/CustomerContextPanel.tsx    // reads F14 data; layout slot only here
  csat/{CsatPrompt.tsx (customer), CsatResultsPage.tsx, CsatDrilldown.tsx, ScoreDistribution.tsx}
src/features/support-admin/          // /admin/teams/:key/service-desk
  {EmailAddressesPage, EmailAddressForm, DomainVerifyCard, DnsRecordsTable, ProviderTestPanel, TemplatesPage, TemplateEditor, SuppressionsPage, QuarantinePage, IntakeSourcesPage, CannedLibraryPage, CannedEditor, MacrosPage, MacroEditor, CsatSettingsPage, CsatTemplateEditor, QueueSettingsPage}.tsx
src/features/support-public/CsatTokenPage.tsx, UnsubscribePage.tsx   // unauthenticated pages in the portal bundle
```

### 9.2 Sync-store entities and local indexes (ADR-012)
- Synced (scoped snapshot, open tickets of the user's teams): `issues` rows with queue columns (`sla_state`, `sla_next_due_at`, `last_customer_reply_at`, `last_agent_reply_at`, `channel`, assignee ids, customer summary), `queue_views`, `canned_responses` (+translations, for the picker; bodies of active shared and own personal only), `macros` (active, valid), `csat_templates` (admin only, lazy).
- **Not synced** (server-driven RTK Query, short TTL): presence, email messages, quarantine, suppressions, domains, CSAT results, templates admin lists.
- Local indexes in the worker: `issue by (team, status_category, assignee)`, `issue by sla_next_due_at` (sorted array per team), `issue by last_customer_reply_at`; queue views are evaluated locally from the filter AST; the server page is used for first load, deep pagination beyond the local window, counts over 1000, and fallback when quota errors.
- Mutations (optimistic with rollback): claim (`assignee` optimistic; rollback + toast `already claimed by Maria` on 409), assign, status set, macro run (optimistic fields applied only after server success because macros can gate-fail; shows "Running macro…" chip), send reply (comment appears immediately with `pending` badge; failure keeps the draft and restores it in the composer with an error), merge (source disappears from queue optimistically; undo toast 10 s plus "Undo" in the merged banner until `undo_until`), CSAT answer (immediate thank-you).
- Server fallbacks: `409 collision_detected` opens the banner and keeps the draft; `gate_failed` opens the gate dialog (same component as 02) and retries the same request with the added fields.

### 9.3 Screens and components

**Queue page** (`/teams/:key/queue`): left column queue (tabs for the 5 views plus custom saved views, badge counts), centre ticket pane (issue detail with conversation emphasis, reuse `issue-detail` components), right customer context panel (collapsible, `U` when focus is not in a text field; Safari reserves `Mod+.` as stop). Columns: SLA countdown, status, priority, customer, assignee, last customer reply, channel (icon), viewer avatars. Row height fixed 44 px; windowed list; skeleton rows only on first-ever load.
States per component: loading (skeleton), empty ("Nothing in Unassigned. Nice." with filter chips), error (retry + request id), forbidden (no `servicedesk.read`: "Ask an admin for access"), offline (banner, list from local store, claim/reply queued with pending badge; claim is **blocked offline** because it needs server arbitration: button shows "Needs connection").
`SlaCell`: countdown ticking client-side every 30 s (no per-second repaint), colours by `sla_state` (ok/at_risk/breached/paused with pause icon), paused shows "Paused: waiting on customer" tooltip; absolute time on hover.
`ClaimNextButton`: calls claim next, then opens the ticket (`View Transition` where supported), disabled when queue empty (server 404 → toast "Queue is empty").

**Collision**: `usePresenceBeat` sends `viewing` every 10 s while the ticket pane is mounted, visible and window focused, `composing` when the editor has focus/content, `left` on unmount/blur (sendBeacon). `ViewerStack` shows avatars ≤ 3 + count; `CollisionBanner` (role `status`, polite) text "Maria is writing a reply to the customer" or "Maria replied 40 s ago"; Send button changes to "Send anyway" while banner active (a second confirm is not needed; one click = `send_anyway=true`).

**Composer**: toggle External/Internal (leader chord `Mod+Shift+Space` then `I`; the toggle tab and the `Mod+K` entry "Toggle internal / external" do the same; `Mod+Shift+I` is browser devtools) with distinct chrome; editor ADR-007; `/` opens `CannedPicker` (search by title/shortcut, language chip with switch, preview, inserts rendered content from the server render endpoint; offline uses cached body with client-side render of known fields and marks unresolved ones); `Mod+Shift+Space` opens the composer action menu (`ActionChordMenu`, letters shown: `I` internal/external, `T` translate preview, `R` canned responses, `M` macros, `A` attach, `S` send and set status, `K` insert KB article); pressing `Enter` or `R` there, or typing `/` in the editor, opens the same picker; `TranslatePreview` button (visible when customer language ≠ agent language and `translation` entitlement) opens a side-by-side preview via `POST /v1/translate/preview`, "Send translated" default, "Send original", "Send both"; attachments tray (drag/drop, paste, progress, scan state chips); follow-up popover ("Remind me in 4h / tomorrow / custom"); `SendMenu` split button: Send (`Mod+Enter`), Send & set Waiting on customer (`Mod+Alt+Enter`), Send & Resolve (`Mod+Shift+Enter`), other statuses list, and macros submenu. Draft autosave locally every 3 s, restores on reopen; conflicts on reply send show diff of the draft vs sent. Internal note mode hides translate/follow-up/cc and the email chips.

**Email affordances in the thread**: badge "via email" on comments with `email_message_id`; `EmailThreadPanel` (staff with `email.message.read`) lists headers, delivery state (queued, sent, delivered, bounced with diagnostic), recipients, "download original" (`email.raw.read`), mark importance; cc editor with chips, mute indicators, suppressed addresses shown with a warning icon.

**Merge**: `MergeDialog` (`M` then type to search target by key/title, preview of what moves with counts, notify requester toggle) → merge → toast "Merged into SUP-12. Undo" (`Mod+Z` also triggers while the toast shows); merged source page shows `MergedBanner` with link and Undo until `undo_until`.

**Macros**: `MacroMenu` in the ticket header and command palette (shortcut alias); invalid macros are shown disabled with the reason; on `gate_failed`, `MacroRunDialog` asks for missing fields and retries.

**CSAT results** (`/teams/:key/csat`): filters (period presets, team, agent, customer), KPI cards (sent, answered, response rate, avg, CSAT %), distribution bar, trend chart (canvas-rendered, ≤ 90 points), table of responses with comments and drill-down to the ticket, low-score filter, export (if `csat.export`), "N hidden by security level" note. **Customer prompt** `CsatPrompt`: 5 star radio group in the ticket page (keyboard 1-5), optional comment, thanks state; dismiss hides for the session only.

**Admin pages** (under Admin > Teams > Service desk, `team.settings.servicedesk.edit`): Email addresses (list with inbound/outbound state chips, form with provider and mapping, test panel with step-by-step results), Domains (DNS records table with copy buttons and live status, "Re-check now", DMARC advice), Templates (event list × language matrix, editor with allowed merge fields, preview, reset to default), Suppressions (search, release), Quarantine (list with sender, subject, reason; release as new ticket/comment, reject), Intake sources, Canned library (categories drag-reorder, translations tab, usage stats), Macros (action builder with drag-reorder, validate button, needs-attention tab), CSAT settings (enable per workspace/team with inheritance indicator, template picker, delay, min interval, exclusions, alert threshold), Queue settings (default view, auto-assign, collision window).

### 9.4 Keyboard shortcuts (see `08-keyboard-shortcuts.md`)
Existing: `I` assign to me / claim, `A` assign, `Mod+Enter` submit comment, `Mod+K` command menu. F16 requests additions to the shortcuts doc (marked Draqen). **Composer leader chord `Mod+Shift+Space`** opens the `ActionChordMenu` (small menu with the letters shown), then one letter: `I` toggle internal/external, `T` translate preview, `R` canned responses (`Enter` in the menu also opens the picker; typing `/` in the editor opens it directly), `M` macros, `A` attach file, `S` send and set status menu, `K` insert KB article. Also: `Mod+Shift+Enter` send and resolve (in the issue-create modal the same keys mean create-and-continue; the composer binding applies only when the composer has focus), queue: `N` claim next ticket (single key, not in a text field), `M` merge dialog (ticket focus), `G Q` go to queue, `U` toggle customer context panel (ticket, not in a text field), `J/K` move in queue, `Enter` open ticket, `X` select row. Removed: `Mod+Shift+N` (private window), `Mod+Shift+T` (reopen tab), `Mod+Shift+I` (devtools), `Mod+Alt+Enter`, `Mod+Alt+J` (Chrome console on macOS, desktop shortcuts on Linux), `Mod+.` (Safari stop). Every action has a `Mod+K` entry and a visible button showing its hint; see `08-keyboard-shortcuts.md` 'Browser conflicts'.

### 9.5 i18n keys (namespace `desk.*`, `email.*`, `csat.*`; all required in the pseudo-locale)
`desk.queue.title`, `desk.queue.view.{unassigned|mine|breaching_soon|waiting_on_customer|all}`, `desk.queue.empty.{view}`, `desk.queue.claim`, `desk.queue.claim_next`, `desk.queue.claim_failed`, `desk.queue.assign_to`, `desk.queue.col.{sla|status|priority|customer|assignee|last_reply|channel}`, `desk.queue.sla.{ok|at_risk|breached|paused}`, `desk.presence.viewing`, `desk.presence.composing_external`, `desk.presence.replied_ago`, `desk.reply.send`, `desk.reply.send_anyway`, `desk.reply.send_resolve`, `desk.reply.send_waiting`, `desk.reply.internal_note`, `desk.reply.external_reply`, `desk.reply.internal_hint`, `desk.reply.followup`, `desk.reply.translate.{preview|send_translated|send_original|send_both|unavailable}`, `desk.canned.{picker_title|no_results|language|unresolved_field}`, `desk.macro.{menu|run|invalid|needs_attention|running|done}`, `desk.merge.{title|target|preview|notify_requester|done|undo|banner|expired|level_mismatch}`, `desk.csat.{results_title|response_rate|avg|csat_pct|distribution|hidden_count|prompt_title|thanks|comment_required|closed|expired|enable|inherit}`, `email.channel.{via_email|delivery.queued|delivery.sent|delivery.delivered|delivery.bounced|download_raw|importance.*}`, `email.admin.{addresses|domains|templates|suppressions|quarantine|intake}.*`, `email.domain.{pending|verified|failed|spf|dkim|dmarc|recheck|dns_copy}`, `email.error.*` (RULE-66 keys). Customer-facing mail templates are per language data (section 3.2), default languages: all `languages` shipped (en, de, es, fr, pt-BR, ja at minimum).

### 9.6 Accessibility
Queue is an ARIA `grid` with roving tabindex; announce claim results and collisions via `aria-live=polite`; SLA countdown has `aria-label` full text ("Breaches in 12 minutes"), color is never the only signal (icon + text); composer toggle is a radio group; picker is a combobox with `aria-activedescendant`; star rating is a `radiogroup` with labels "1 of 5"; CSAT public page works without JS beyond form submit (progressive enhancement); focus returns to the composer after picker/macro/merge dialogs; all dialogs trap focus inside Shadow DOM using the shared `DqDialog` (portal into the module root, not `document.body`); contrast AA; `prefers-reduced-motion` disables view transitions and row animations.

### 9.7 Responsive
≥ 1280: three panes. 900-1279: context panel becomes a drawer. < 900: queue and ticket are separate routes with bottom action bar (claim, reply); composer full-height sheet; admin pages single column; CSAT public page is mobile-first.

### 9.8 Smoothness (ADR-012)
List rendering windowed; claim, assign, status, send are optimistic < 100 ms perceived; no layout shift when presence avatars appear (reserved slot); countdown cells update via one shared 30 s timer; picker results from local index (< 50 ms); hover prefetch of the ticket body and thread; long-task budget 50 ms (macro action builder uses virtualised list); view transitions 120-180 ms transform/opacity only; presence polling pauses on hidden tab; CSAT chart canvas, no layout thrash.

### 9.9 Shadow DOM concerns
Portals for menus/dialogs mount in the module's shadow root container; clipboard copy of DNS records uses `navigator.clipboard` with a fallback `execCommand` inside the shadow; keyboard shortcut listeners are registered on the module root (not `window`) except `Mod+Shift+Space` which also registers on the host `window` capture only while the composer has focus; file drop zones use the shadow root events; email HTML preview renders in a sandboxed `iframe sandbox=""` (no scripts, no same-origin) with `srcdoc` and CSP `img-src data:` unless the agent clicks "Load remote images".

## 10. Work units

| ID | Title | Side | Files to create | Depends on | Acceptance | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| F16-U01 | Migrations 14-16 and RLS | infra | `db/migrations/service_desk/14_create_email_templates_rr.sql`, `15_email_domains_next_check.sql` | 05 migrations 1-13 | tables created, RLS forced, cross-tenant insert fails, migration reversible in test DB | S | U02, U03 |
| F16-U02 | OpenAPI contract + generated types | docs | `contract/support-desk.yaml`, generated Go/TS stubs | none | spectral lint passes, `oapi-codegen` and TS client compile, every operation has `x-permission` | M | U01, U03 |
| F16-U03 | Seed, fixtures, mocks | infra | `testdata/f16/*.json`, `internal/email/testdata/*.eml` (40 fixtures), `src/features/support-desk/mocks/handlers.ts` | U02 | fixtures load in Floci stack; MSW mocks cover every endpoint | M | all |
| F16-U04 | Presence service + adapters | api | `internal/desk/presence/*` | U01 | beat/list/sweep, pg+memory adapters pass shared adapter test suite; TTL 30 s; p95 < 20 ms at 500 beats/s | M | U05, U08 |
| F16-U05 | Queue list, views, config, claim, assign, round robin | api | `internal/desk/queue/*` | U02, issues/authz | RULE-1..5; claim race test 2 agents x 200 tickets never double-assigns; keyset stable | L | U04, U08 |
| F16-U06 | Canned responses + categories + render | api | `internal/desk/canned/*` | U01, U02 | RULE-18..20, merge fields render, shortcut uniqueness per scope | M | U07 |
| F16-U07 | Macros CRUD + validate + atomic run | api | `internal/desk/macros/*` | U06, issues services | RULE-21..23; failure at item 3 rolls back items 1-2; `macro.executed` event | L | U06 |
| F16-U08 | Composer reply endpoint (translate, follow-up, status) | api | `internal/desk/composer/*` | U04, U06, translate, issues | RULE-10..17; gate failure rolls back comment; collision 409; idempotent | L | U05 |
| F16-U09 | Merge hook + merge/undo endpoints | api | `internal/desk/merge/*` | 02 `issue_merges`, U10 (email repoint) | RULE-24..29; undo restores exact ids; merged-source mail reply lands on target | M | U10 |
| F16-U10 | Email core: messages repo, suppression, loop state | api | `internal/email/messages/*`, `internal/email/suppression/*`, `internal/email/loopguard/loop.go` | U01 | RULE-59/60; suppression add/expire/release; unique Message-ID dedupe | M | U06 |
| F16-U11 | Provider adapters (SES, SMTP, SendGrid, Mailgun) + webhooks | api | `internal/email/providers/*` | U10 | each adapter passes the shared contract test with a fake server; webhook signature verification; RULE-55..57 | L | U12 |
| F16-U12 | Inbound pipeline (parse, thread, sender, stub, body, attach, policy, quarantine) | api | `internal/email/inbound/*` | U10, F14 `ResolveSender`, 01 stub | RULE-43..51; 40 fixture .eml tests green | L | U11 |
| F16-U13 | SES edge + IMAP poller | api | `internal/email/edge/edge_ses.go`, `internal/email/edge/imap_poller.go`, `internal/email/edge/ses_provision.go` | U12 | SNS signature check, cursor/UIDVALIDITY handling, advisory lock; docker GreenMail IMAP test | M | U11 |
| F16-U14 | Outbound builder + ack + participants | api | `internal/email/outbound/*` | U11, U12 | RULE-51..54; header snapshot tests; threading roundtrip (our reply → customer reply matches) | M | U13 |
| F16-U15 | Addresses, domains, verification job | api | `internal/email/addresses/*`, `domains/*` | U11 | RULE-38..42; limit enforcement; verification state machine incl. regression fallback | M | U16 |
| F16-U16 | Email templates (CRUD, resolve, render, defaults) | api | `internal/email/templates/*` | U01 | resolution order of 3.2; field allow-list; sanitised HTML; preview | M | U15 |
| F16-U17 | Intake sources + form/API/Slack ingest | api | `internal/desk/intake/*` | U12 (shared ingest), 06 slack | RULE-61..63; form customer-only; API assertion needs `issue.create.on_behalf` | M | U18 |
| F16-U18 | CSAT: config, templates, scheduler, send/expire jobs | api | `internal/desk/csat/{service,scheduler,send_job,expire_job,token,consumer,handler_config,handler_templates}.go` | U16, U14 | RULE-30..34, 37 | L | U17 |
| F16-U19 | CSAT public/in-ticket endpoints + results + export | api | `internal/desk/csat/handler_public.go`, `internal/desk/csat/handler_inticket.go`, `internal/desk/csat/results_query.go`, `internal/desk/csat/export.go` | U18 | RULE-33..36; rate limits; hidden count | M | U17 |
| F16-U20 | UI: queue page + presence + claim | ui | `src/features/support-desk/queue/*`, `src/features/support-desk/routes/QueuePage.tsx` | U02, U03 | opens < 100 ms from cache, claim optimistic, collision banner | L | U21 |
| F16-U21 | UI: composer (toggle, canned picker, translate, send menu, follow-up) | ui | `src/features/support-desk/composer/*` | U03 | all shortcuts, draft restore, gate dialog retry | L | U20 |
| F16-U22 | UI: ticket email panel, merge dialog, macros menu | ui | `src/features/support-desk/ticket/*`, `src/features/support-desk/macros/*` | U03 | merge undo toast, macro gate dialog | M | U20 |
| F16-U23 | UI: CSAT prompt, results page, public token page | ui | `src/features/support-desk/csat/*`, `src/features/support-public/*` | U03 | a11y + no-JS submit | M | U24 |
| F16-U24 | UI: admin pages (email, domains, templates, suppressions, quarantine, intake) | ui | `src/features/support-admin/email/*` | U03 | DNS table live status, test panel | L | U23 |
| F16-U25 | UI: admin canned/macros/CSAT/queue settings | ui | `src/features/support-admin/{canned,macros,csat,queue}/*` | U03 | builders usable by keyboard | M | U24 |
| F16-U26 | Contract tests | api | `internal/desk/contract_test.go`, `internal/email/contract_test.go` | U02..U19 | every response validates against OpenAPI; every x-permission enforced | M | after APIs |
| F16-U27 | Security + tenancy test suite | api | `internal/desk/security_test.go`, `internal/email/security_test.go` | U02..U19 | section 11 security scenarios green | M | U28 |
| F16-U28 | E2E (Playwright + Floci) | ui | `e2e/support-desk/*.spec.ts` | U20..U25 | section 11 e2e scenarios green | L | after UI |
| F16-U29 | Docs and runbooks | docs | `docs/runbooks/email-channel.md`, update `ui/customers-support.md` links | all | DNS setup guide, SES setup, IMAP guide, bounce handling | S | any |
| F16-U30 | Outbound enqueue API for notifications | api | `internal/email/enqueue/enqueue.go`, `internal/email/enqueue/templates_notification.go` | F16-U10, F16-U16 | `email.Outbound.Enqueue(ctx context.Context, tx pgx.Tx, m email.Outbound) (messageID uuid.UUID, err error)` with `Outbound{WorkspaceID, TemplateKey, To []Address, Language, Params map[string]any, IssueID *uuid.UUID, NotificationID *uuid.UUID, DigestID *uuid.UUID, Headers map[string]string, Priority int}`; writes `email_messages(status=queued)`, honours `email_suppressions`, enqueues job `email.send` via outbox; templates `notification_instant` and `notification_digest` keyed by `Params.type`. Test: suppressed address -> row status `suppressed`, no send | M | F17-U20 |
| F16-U31 | Sender name mode resolver and From builder hook | api | `internal/email/sendername/{resolve,format}.go`, `internal/email/sendername/resolve_test.go` | F16-U14, F16-U30 | RULE-69: resolution project > team > workspace; `address` default; `agent_first_name` yields `Maria from Acme Support`; fallback matrix (bot author, `assignee_display=team`, empty name); Reply-To/Message-ID unchanged; `sender_name_mode_used` stored | S | F16-U32 |
| F16-U32 | UI: sender name setting (team, project, workspace) with live preview | ui | `src/features/support-admin/sendername/{SenderNameSetting,SenderNamePreview}.tsx`, `src/features/support-admin/sendername/useSenderNameMode.ts` | F16-U24, F16-U31 | segmented control with inherited-value hint at team and project scope; preview of From line and signature; forbidden state; keyboard operable; i18n `desk.sendername.*` | S | F16-U31 |

## 11. Test plan

**Unit**: merge-field renderer (all fields, fallbacks, unknown key); thread matcher (30 header permutations: In-Reply-To only, References only, mixed case, angle brackets, folded headers); subject-token regex incl. renamed team alias; body stripper (Gmail, Outlook, Apple Mail, plain, Thai/Arabic RTL); loop detector (every header in RULE-59); round-robin cursor wrap; collision predicate; CSAT skip rules; email template resolution order; macro validator; token mint/hash; recipient builder with suppression; retry backoff schedule.
**Contract**: all of section 4 against `contract/support-desk.yaml` using the OpenAPI conformance harness; problem+json shapes for `already_claimed`, `collision_detected`, `gate_failed`, `undo_expired`, `security_level_mismatch`, `entitlement_required`.
**Integration (Floci/docker)**: SES inbound via S3+SNS+SQS fixture; IMAP via GreenMail (poll, UIDVALIDITY reset, auth failure → error state); SMTP via MailHog; SendGrid/Mailgun via recorded-webhook fake server; end-to-end round trip: customer mail → ticket → agent reply → customer reply → same ticket; bounce webhook → suppression → next reply skipped; domain verification with a fake DNS resolver (pending → verified → regression → fallback sender); CSAT: resolve → schedule → send (delay 1 s test setting) → answer by token → results.
**Scenarios (specific)**:
1. 200 concurrent `claim next` over 50 tickets: each ticket assigned exactly once.
2. Two agents compose at once: second gets collision banner; `send_anyway` posts both.
3. Reply with set status where gate requires `resolution`: 422 `gate_failed`, no comment persisted; retry with field succeeds atomically.
4. Translate-my-reply with stale preview hash re-translates and posts the retranslated text; failure posts nothing.
5. Macro with 3 items fails at item 3 (status not found): issue unchanged, comment absent, `macro.executed` not emitted.
6. Merge A into B, customer replies by email to A's thread: lands on B; undo within window restores A's emails, participants, requests; after window undo = 409.
7. Email with `Auto-Submitted: auto-replied` creates no ticket, no ack; 21st mail in an hour from one sender is dropped; ack sent once per 10 min.
8. Inbound from unknown sender on policy `known_domains` → quarantined, release as new ticket creates stub user `status='stub'` without consuming a seat.
9. Subject-token reply from a non-participant creates a new ticket (no hijack) with a related note.
10. Duplicate delivery (same Message-ID twice, SES retry) → one ticket.
11. Attachment 12 MB with 10 MB limit: skipped with placeholder; `.exe` blocked; infected file not attached.
12. CSAT disabled by default: resolving a ticket creates no survey; enabling at team level overrides workspace off; second resolve within 7 days for the same contact is `skipped(recent)`; reopen before send is `skipped(reopened)`; answering twice → 410; expired token 410; comment required below 3.
13. Hard bounce adds suppression; complaint adds permanent suppression; 3 soft bounces in 7 days suppress for 7 days and then expire via job.
14. Outbound mail headers snapshot: `Message-ID`, `In-Reply-To`, `References`, subject token, `Auto-Submitted` only on automatic mail, `List-Unsubscribe` on CSAT.
**Security**: tenant isolation (address A inbound can never write into B; token of survey W1 cannot be resolved under W2; RLS tests for every table), IDOR (agent of team X cannot claim/merge/presence/read emails of team Y or restricted issues; customers get 403/404 on every staff endpoint), visibility (customer never sees email metadata, internal notes, participants of others; CSAT public page leaks only key/title), injection (SQL via filter AST, header injection through subject/display name with CR/LF stripped, HTML sanitiser XSS corpus, SSRF in IMAP host config blocked by deny-list for private ranges unless admin-allowed, ZIP/`eml` bombs: max raw 40 MB, MIME depth 20, parts 200), SNS/webhook signature forgery rejected, rate limits on public endpoints, secrets never in logs/responses, `email.raw.read` audited, mass-assign (`workspace_id` in body ignored).
**Performance** (budgets from `15-performance-budget.md`): queue list p95 < 150 ms at 1M issues/200k open (index scan only, EXPLAIN guard in CI); claim p95 < 120 ms; presence beat p95 < 25 ms at 500/s; reply send p95 < 300 ms (excluding provider); canned picker local < 50 ms with 2k responses; inbound processing p95 < 1.5 s per message of 1 MB (excluding scan); IMAP poll of 200 messages < 60 s; CSAT results aggregate p95 < 300 ms at 1M responses over 90 days; Lambda cold path for `/email/inbound` < 1 s.
**Accessibility**: axe on queue, composer, CSAT page, admin pages; keyboard-only path for claim → reply → resolve; screen-reader announcement tests for collision and claim errors.
**i18n**: pseudo-locale (`en-XA`) snapshot of all screens; German 30 % expansion in composer toolbar and queue columns; RTL (`ar`) mirrored queue and composer; email templates render in each shipped language; CSAT question per language fallback chain.
**Migration**: up/down on empty and populated DB; 14-16 idempotent; backfill none; verify no lock > 1 s on `email_domains` alter.

## 12. Observability

Log fields (structured): `workspace_id, request_id, issue_id, email_message_id, direction, provider, address_id (never the address text at info level), match_method, status, attempt, survey_id, macro_id, merge_id`. Never log bodies, tokens, credentials or full addresses at info.
Metrics (Prometheus/CloudWatch EMF): `desk_queue_list_ms`, `desk_claim_total{result}`, `desk_claim_conflict_total`, `desk_presence_beats_total`, `desk_presence_active_rows`, `desk_reply_total{visibility,translated}`, `desk_reply_collision_total`, `desk_macro_run_total{result}`, `desk_merge_total{op}`, `email_inbound_total{source,status}`, `email_inbound_process_ms`, `email_thread_match_total{method}`, `email_loop_dropped_total{reason}`, `email_quarantine_pending`, `email_outbound_total{provider,status}`, `email_send_latency_ms`, `email_bounce_total{type}`, `email_complaint_total`, `email_suppression_total`, `email_imap_poll_lag_s`, `email_domain_status{status}`, `csat_survey_total{state}`, `csat_response_total{score}`, `csat_token_errors_total`.
Traces: spans `desk.queue.list`, `desk.reply`, `email.inbound.process` (children: `store_raw`, `parse`, `loop`, `thread`, `sender`, `attachments`, `ticket`), `email.send` (child `provider.send`), `csat.send`.
Alarms: inbound failure rate > 2 % over 10 min; DLQ depth `email-in` > 0; `email_imap_poll_lag_s` > 600; bounce rate > 5 % of sent per hour (reputation); complaint rate > 0.1 %; `email.send` retry exhaustion > 5 / h; domain regression event; quarantine pending > 50; claim conflict ratio > 30 % (round-robin tuning hint); presence write rate > 400/s (switch adapter); CSAT sender lag > 5 min; SES sending quota 80 %.
Dashboards: "Support desk health" (queue size by view, breach counts from `issue_sla`, claim latency), "Email channel" (inbound/outbound funnel, bounce/complaint, provider split, loop drops, poll lag), "CSAT" (rate, score trend). Admin UI shows per-address inbound state, last received, last error.

## 13. Rollout

- Entitlements: `service_desk` (queue, macros, intake, merge), `canned` (Pro), `csat` (Plus), `email_channel` (Pro basic; custom domains limit `email.custom_domains.max` Plus 5); feature flags `f16.queue`, `f16.email_inbound`, `f16.email_outbound`, `f16.csat`, `f16.imap`, `f16.round_robin`, `f16.translate_reply` (each default on after its work unit ships; kill switch per flag; `f16.email_outbound=false` holds mail as `queued`).
- Ordering: migrations 14-16 → email core and providers (U10-U11) with outbound off → inbound SES in a canary workspace (shadow mode: store + parse, no ticket creation, compare matches) → enable ticket creation → IMAP → queue/composer UI → CSAT (off per workspace by default) → admin pages. Backfill: none; existing tickets get no surveys. Existing 03 `branding.email_templates.templates` entries are copied into `email_templates` workspace rows by a one-off job (idempotent) before the editor opens.
- Kill switches: global `email.inbound.paused` (SQS visibility paused, mail stays in S3), `email.outbound.paused`, per-address `is_enabled=false`, per-workspace `csat.enabled=false`.
- SES: production access request, configuration set with SNS destinations (delivery, bounce, complaint), receipt rule set, dedicated IP not required; sandbox exit documented in runbook.
- Docs to update: `ui/customers-support.md` (link F16, merge/presence endpoints), `08-keyboard-shortcuts.md` (section 9.4 additions), `catalogs/permissions.md`/`events.md` consolidations from F16 addenda, `03` settings registry (section 3.4), runbook U29, `16-editions-and-plans.md` limits proposals.

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F16-1 | Where do email templates live? | (a) new `email_templates` table per team/event/language; (b) keep jsonb in 03 `branding.email_templates` | (a) new table, branding keeps only sender name/header/footer | (b) cannot express per-team overrides and per-language rows cleanly; (a) requires a one-off copy job |
| D-F16-2 (ANSWERED Nov 17: support address/team name by default; staff names enabled per team or project) | Send as agent name or support address? | `address` / `agent_first_name` | `address` (setting `service_desk.email.sender_name_mode`, scope workspace/team/project) | Agent names raise reply rates but leak staff names when `assignee_display=team` is configured; RULE-69 forces `address` form in that case |
| D-F16-3 | Round-robin eligibility and storage | (a) next team member by user id with `queue_rr_state`; (b) load-based (fewest open); (c) presence/availability aware | (a) | (b)/(c) need availability data we do not have in v1 |
| D-F16-4 | CSAT scale and visibility of comment to the agent | 1-5 stars only (05 5.6); agents see only own surveys when `own_only` | 1-5, as designed | Changing scale needs template migration |
| D-F16-5 | Reply collision policy | warn only / hard-block second sender | warn with `send_anyway` (matches customers-support) | Hard block frustrates urgent replies |
| D-F16-6 | CSAT reminder email if unanswered | none / one reminder after 3 days | none in v1 | Lower response rate; adding needs `csat_surveys.reminder_sent_at` and a job |
| D-F16-7 | Inbound via Gmail/Graph APIs | not in v1 (IMAP + SES forwarding) / add OAuth connectors | not in v1 | Microsoft 365 basic-auth IMAP is disabled by Microsoft; customers on M365 must use SES forwarding or app-password IMAP/OAuth XOAUTH2 later |
| D-F16-8 | `unknown_sender_action='reject_silent'` storage status | store as `failed` with detail / new status `dropped_policy` | store with existing status `failed` + `status_detail='sender_policy'` (no schema change) | Reports mix policy drops with real failures; adding `dropped_policy` needs a 05 CHECK change |
| D-F16-9 | Offline claim | allow queued optimistic claim / require connection | require connection | Queued claims can collide silently |
| D-F16-10 | Customer language of outbound mail for stubs | workspace default / detect from first mail | workspace default, updated from contact locale once known | Wrong-language ack for first contact only |
| D-F16-11 | Unsubscribe scope on ticket mail | per-address workspace suppression / per-ticket mute | notifications and CSAT: `email_suppressions` (reason `unsubscribe`, workspace scope); ticket conversation mail: per-ticket `issue_email_participants.is_muted` | Customers who unsubscribe from CSAT could expect to keep ticket replies; separation avoids losing support mail |

## 15. Definition of done

- [ ] All 29 work units merged; migrations 14-16 applied and reversible; RLS tests green.
- [ ] `contract/support-desk.yaml` lint-clean; contract tests pass for every operation; every operation enforces its `x-permission`.
- [ ] RULE-1..68 each have at least one automated test (traceability table in the test files' comments).
- [ ] 40 fixture emails pass; SES and IMAP integration tests green; four provider adapters pass the shared contract test.
- [ ] Security suite (tenant isolation, IDOR, customer visibility, injection, signatures, rate limits) green; no secret in logs verified by log-scan test.
- [ ] Queue list, claim, presence, reply, CSAT aggregate meet the p95 budgets in CI performance job; EXPLAIN guard shows index-only plans for the 5 views.
- [ ] Playwright e2e: claim → reply (external) → customer email reply → resolve with macro → CSAT answer → results; collision flow; merge + undo; quarantine release; domain verification screen.
- [ ] Accessibility (axe, keyboard-only, screen reader scripts) and pseudo-locale/RTL checks pass; all i18n keys present for shipped languages.
- [ ] Observability: metrics, traces, dashboards and alarms deployed; runbook published.
- [ ] Feature flags and kill switches verified in staging; SES production access confirmed; CSAT off by default verified on new workspaces.
- [ ] Addenda `F16-permissions.md` and `F16-events.md` consolidated into catalogues by the catalog owner; keyboard shortcuts additions merged; requests F16-R1/R2/R3 acknowledged by 05/02 owners.
