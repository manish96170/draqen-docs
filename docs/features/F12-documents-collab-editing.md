# F12 Documents and collaborative editing (feature doc, v2 conventions)

Status: draft for review. Owner modules: `internal/docs` (REST, versions, comments, templates, links, export), `internal/collab` (WebSocket protocol, connection store, fan-out, room lifecycle), `cmd/collab` (Lambda `collab` + container server), `workers/doc-compactor` (Node, Yjs). UI: `src/features/docs/`, shared editor `src/shared/editor/`.
Sources read: `ui/knowledge-docs.md` (section 2, 3, 4, 5), `data-model/04` (1, 4, 8.1, 13, 14a, 15, 17-19), ADR-007, 008, 011, 012, `12-api-conventions.md`, `15-performance-budget.md`, `16-editions-and-plans.md`, `18-parallel-build-plan.md`, `catalogs/permissions.md` (+ `addenda/04-permissions.md`), `catalogs/events.md` (+ `addenda/04-events.md`), `08-keyboard-shortcuts.md`, `99-reconciliation.md`, `features/S1-issue-security-levels.md`.

Phase: 2 per `04-phases.md` (catalogue M1). Documents are an owner-confirmed long-term capability (owner brief of Stage 1, Dec 4 2026) (the older vision non-goal "wiki/docs product" is superseded); live co-editing keeps its default-off deferral below. Linear documents are not imported by F21 today (F21 1.3): Missing specification for a Linear-documents to F12 import.

**Owner decisions of Nov 19 2026 (binding, supersede any older text in this document):**
1. **Live co-editing (Yjs) is DEFAULT OFF everywhere.** Setting `docs.collab.enabled` (default `false`, scope workspace, optional team override) and entitlement `docs.collab`: included in the highest plan (Enterprise) only; on any other plan the **instance superadmin** can enable it per workspace as a **paid add-on** (`workspace_addons`, F25 7.12, console toggle with audit). A workspace admin may switch `docs.collab.enabled` on only when the entitlement or add-on exists.
2. **Editors per room:** `docs.collab.max_editors_per_room` default **10**; a workspace admin may set 2-20; only the instance superadmin may set a workspace value above 20, never above the instance hard cap `docs.collab.instance_max_editors` (default **25**, the tested limit); raising the instance cap above 25 shows a "needs a re-test" warning in the console. Editors beyond the cap join read-only as viewers.
3. **When collab is off (the default) documents use the SINGLE-EDITOR LOCK mode.** It is the default path, specified fully in section 12 (states, API, tables, i18n, a11y, tests, work units U31-U39). Comments stay concurrent. The mode switch is per workspace and document-safe (section 12.10).
4. **Infrastructure gating:** the collab WebSocket route group and the `collab` Lambda are deployed **only** when `features.collab` is set in CDK context (`off` default, `apigw`, `container`). Realtime push (F17) never depends on them (its own flag `features.push`, F27 6.11). With both flags off no WebSocket API, collab Lambda, connection-table write or container service exists and the client never opens a socket.
5. **S2 spike findings applied** (sections 7.8, 8.2, 10.4-10.7): connection-race fix (5 s grace on 410), V1 (API Gateway + Lambda) is the default transport when collab is on, V2 (container) above about 1,500 editor-hours per month (unverified), awareness traffic reduction, per-room 20 ms batching, measured numbers and not-measured list.

---

## 1. Summary and scope

**What**: project/team/workspace/cycle documents (nested pages), real-time multi-user editing (Yjs CRDT, TipTap/ProseMirror binding) with presence cursors, comments and inline comments, version history with diff and restore, templates, `@mentions`, `#DQ-123` issue chips, read-only embeds of views and dashboards, optional token share links (guest, read-only), export and backup. Documents are **internal only in v1** (P04.2, `documents.visibility='internal'`; the KB is the customer content channel).

**In scope (launch)**
- REST: documents tree CRUD, move/reorder, soft delete/restore (subtree), content read (derived), versions list/get/diff/restore/name, comments and inline comments, resolve, templates, backlinks and link index, share links (guest read-only), lock/unlock (admin), export (single, subtree), edit-lock fallback endpoints.
- Single-editor lock mode (the DEFAULT path, section 12): soft lock with heartbeat, request/takeover flow, autosave drafts, version-checked saves with a merge-on-conflict dialog, per-workspace mode switch with clean handover.
- Collaboration (OPTIONAL, default off, gated by entitlement `docs.collab`, setting `docs.collab.enabled` and infra flag `features.collab`): WebSocket protocol, Go `collab` Lambda on API Gateway WebSocket (V1) or container server (V2), Node `doc-compactor`, snapshots/compaction, room limits (default 10 editors, admin 2-20, instance cap 25; 100 viewers; idle 5 min), reconnect and offline merge, revoke on permission loss.
- Wave 0 spike (section 10, unit `F12-U00`, S2 report recorded in 10.7) with numeric success criteria; the single-editor lock is no longer a fallback but the default path; `docs.collab.mode='lock'` remains the emergency rollback switch.
- UI: sidebar Docs tree, project/team Documents tabs, document page (editor, presence, comments panel, history drawer with diff, templates picker, backlinks, export), shared editor parity with the issue editor.

**Out of scope**: customer/public sharing of documents (use KB), real-time collaboration on issue descriptions/comments (stay LWW with `version`, ADR-007), Confluence/Notion import (only Markdown and ProseMirror JSON seed), whiteboards, database/table views inside docs, per-document ACLs (access follows scope atoms), reactions on document comments (blocked by 02 request, data-model 17), offline *creation* of new documents beyond the generic mutation queue (create is a normal queued mutation; content syncs after).

**Links**: UI `ui/knowledge-docs.md` section 2; ADR-007 (rich text; collab for Documents only), ADR-011 (Lambda shapes), ADR-012 (sync store); data model `04` sections 13.1-13.9, 14a, 8.1 (share links); catalogues `events.md` 3.11 and `comment.*`.

**Plan gate**: entitlement `documents` (Pro and above) covers documents, comments, versions and the lock-mode editor (permissions catalogue 1.7). **Live co-editing needs the separate boolean entitlement `docs.collab`**: Enterprise includes it; Free, Pro and Plus get it only through the add-on `docs_collab` that the instance superadmin enables per workspace (F25 7.12; `16-editions-and-plans.md`). Room caps are settings (`docs.collab.*`). Share links need `share_links` (Pro). Public snapshots do not apply to documents.

---

## 2. Dependencies

### 2.1 Consumed (assumptions)

| Module | Interface | Assumption |
|---|---|---|
| F3 kit | `authz.Can(ctx, atom string, scope authz.Scope) (bool, error)`; `authz.Scope{Type string; ID uuid.UUID}` | resolves workspace/team/project scope; fail closed |
| F3 kit | `db.Tx(ctx, fn func(tx pgx.Tx) error)` sets `app.workspace_id/user_id/member_type/actor_type` GUCs (R22) | per request/worker |
| F3 kit | `outbox.Emit(tx, event.Envelope) error` | writes outbox + `sync_id` in the same tx; `planning_events` rows written by this module through `planning.History.Append(tx, kind, id, eventType, payload)` (04) |
| F3 kit | `entitlements.Has(ctx, "documents") bool`; `settings.Get(ctx, key, scope) (any, error)` | cached 30-60 s |
| F3 kit | `jobs.Enqueue(ctx, kind string, payload any, opts jobs.Opts{DedupeKey string, Delay time.Duration}) error` | SQS-backed, `worker-jobs` |
| 01 | `auth.VerifyTicketKey(kid)` via SSM `collab_ticket_key`; `members.Display(ctx, userID) (name, avatarURL string)`; `security.viewer_scope(...)` (S1) | presence identity; restricted-issue filtering of chips |
| 02 | `mentions.Replace(tx, entityType, entityID string, mentionedUserIDs []uuid.UUID) (added []uuid.UUID, err error)` with `entity_type in ('document','document_comment')` | R20 |
| 02 | `files.Resolve(ctx, fileID) (File, error)` and presign (`POST /v1/files/presign`, purpose `doc_image` = existing editor image purpose) | images are `file_id` nodes |
| 02 | `issues.port.Lookup(ctx, ids []uuid.UUID) ([]IssueChip, error)` where `IssueChip{ID, Identifier, Title, StatusCategory, StatusName, Restricted bool}` | chips; restricted issues come back `Restricted=true` without title for non-members |
| 04 (planning) | `views.Get`, `dashboards.Get` (read, authorisation check only) | embeds are re-authorised per viewer |
| 04 | `cycles.Get(ctx, id)`, `projects.Get`, `teams` | scope validation |
| 06 | `export_jobs` and kind `documents` (request R-F12-8), `audit.Write` | export |
| 06 | `realtime.Publish(ctx, channel string, msg any)` (SSE `sys` channel) for `collab.revoke` when the api Lambda needs to nudge | optional |
| F4 UI kit | `<dq-editor>` wrapper contract (`src/shared/editor`), keymap provider, i18n, Redux/RTK, sync store (F26) | section 9 |
| F26 sync engine | entity registration `document`, `doc_template` (metadata only) | section 9.3 |

### 2.2 Provided

Go (package `internal/docs`, exported for other units; mockable):

```go
package docs

type Scope struct {
    Type      string     // workspace|team|project|cycle|customer
    TeamID    *uuid.UUID
    ProjectID *uuid.UUID
    CycleID   *uuid.UUID
    CustomerID *uuid.UUID
}

type Service interface {
    // Used by 04 blueprints: docs.SeedTemplates (idempotent on key).
    SeedTemplates(ctx context.Context, workspaceID uuid.UUID, keys []string) error
    // Used by project templates (04 5.8 definition.documents) and cycle completion (04 6.1).
    CreateFromTemplate(ctx context.Context, in CreateFromTemplateInput) (DocumentRef, error)
    // One review doc per cycle (partial unique on documents(cycle_id)); idempotent.
    EnsureCycleReview(ctx context.Context, cycleID uuid.UUID, actor Actor) (DocumentRef, error)
    // Backlinks for issue/project/view/dashboard/customer pages (visibility filtered).
    Backlinks(ctx context.Context, targetType string, targetID uuid.UUID, page Page) ([]DocumentRef, Page, error)
    // Cascade hooks called by event consumers.
    OnScopeDeleted(ctx context.Context, scopeType string, scopeID uuid.UUID) error // project/team/cycle deleted
}
type DocumentRef struct{ ID uuid.UUID; Title string; Icon *string; ScopeType string; ScopeID *uuid.UUID; UpdatedAt time.Time }
type CreateFromTemplateInput struct{ TemplateKeyOrID string; Scope Scope; ParentID *uuid.UUID; Title *string; Vars map[string]string; Actor Actor }
```

```go
package collab

// Transport hides API Gateway Management API vs raw sockets.
type Transport interface {
    Post(ctx context.Context, c ConnRef, frame []byte) error  // returns ErrGone when the peer is gone
    Close(ctx context.Context, c ConnRef, code int, reason string) error // APIGW: sends {"t":"close"} frame then DeleteConnection
}
type ConnRef struct{ ID, Endpoint string }

// ConnStore: Postgres UNLOGGED today; DynamoDB adapter possible (D-plan-2).
type ConnStore interface {
    Admit(ctx context.Context, in AdmitInput) (Admission, error) // atomic room admission (rule RULE-12)
    Remove(ctx context.Context, connectionID string) (Removed, error)
    Peers(ctx context.Context, docID uuid.UUID, except string) ([]ConnRef, error)
    Touch(ctx context.Context, connectionID string) (permCheckDue bool, err error)
    RevokeUser(ctx context.Context, workspaceID, userID uuid.UUID) ([]ConnRef, error)
    RevokeDoc(ctx context.Context, docID uuid.UUID) ([]ConnRef, error)
}

// UpdateStore: the Yjs log. Server never decodes updates.
type UpdateStore interface {
    Append(ctx context.Context, docID uuid.UUID, b []NewUpdate) (firstSeq, lastSeq int64, err error) // one tx, gapless
    Since(ctx context.Context, docID uuid.UUID, seq int64, limit int) ([]Update, error)
    JoinState(ctx context.Context, docID uuid.UUID) (JoinState, error) // snapshot + updates > snapshot_seq + last_seq
}

// Compactor: Node worker behind a Go client (D-plan-1 option a).
type Compactor interface {
    Compact(ctx context.Context, req CompactRequest) (CompactResult, error)
    Seed(ctx context.Context, req SeedRequest) (SeedResult, error)       // content_json|markdown -> Yjs update(s) (templates, import)
    Restore(ctx context.Context, req RestoreRequest) (RestoreResult, error) // replace fragment with version content -> one update
}
// Revoker is called by consumers of member.removed, member.suspended, role.deleted, role_assignment.revoked,
// team.archived, project.deleted, document.deleted, document.locked.
type Revoker interface {
    RevokeUser(ctx context.Context, workspaceID, userID uuid.UUID, reason string) error
    RevokeDoc(ctx context.Context, docID uuid.UUID, reason string) error
}
```

Events emitted/consumed: section 5. REST: section 4. Store entities for the UI: section 9.3. No new permission atoms.

---

## 3. Data

All tables are owned by `data-model/04` section 13 (migrations `docs/070_documents.sql`, `docs/071_collab.sql`). This feature **uses** them as written. Requested additions (never redefine; these go to the 04 owner, ids `R-F12-n`):

| ID | Table | Request | Reason |
|---|---|---|---|
| R-F12-1 | `documents` | trigger `set_updated_at` must **not** bump `updated_at` (and must not allocate a sync id) when only `last_seq`, `last_edited_at`, `last_edited_by_id`, `collab_state` changed (`WHEN (...)` clause on the trigger) | each 200 ms update batch would otherwise produce a sync packet storm; the tree stays calm and `updated_at` moves on compaction |
| R-F12-2 | `documents` | add `edit_lock_holder uuid null` (FK users), `edit_lock_until timestamptz null`, `edit_lock_conn text null` | fallback single-editor lock (section 12); unused in Yjs mode |
| R-F12-3 | new UNLOGGED `collab_tickets_used` | `(jti text pk, expires_at timestamptz not null)`; swept every minute; `INSERT ... ON CONFLICT DO NOTHING RETURNING` enforces single use of the 30 s ticket | replay protection after a connection row has been removed |
| R-F12-4 | new UNLOGGED `collab_chunks` | `(document_id uuid, msg_id text, idx smallint, total smallint, user_id uuid, data bytea, expires_at timestamptz, pk (document_id, msg_id, idx))`, RLS standard | reassembly of client updates > 18 KB raw across Lambda invocations; expiry 60 s |
| R-F12-5 | `document_comments.anchor` JSONB v1 | allow additive key `ctx: {"quote":"<=300","prefix":"<=40","suffix":"<=40"}` | orphan re-anchoring and the lock-mode fallback (no Yjs relative positions) |
| R-F12-6 | `doc_rooms` | add `last_seq_seen bigint not null default 0` (optional, sweeper heuristic) and index `(state, last_activity_at) where connection_count = 0` | idle sweeper efficiency |
| R-F12-7 | settings registry (03 `setting_defs`) | **Nov 19 changes.** `docs.collab.enabled` (bool, workspace, **default false**, team override allowed; writable by a workspace admin only while entitlement `docs.collab` is effective), `docs.collab.mode` (`yjs`\|`lock`, workspace, default `yjs`; only used when collab is enabled and available; `lock` forces lock mode = rollback switch), `docs.collab.max_editors_per_room` (int 2..100, workspace, **default 10**; workspace admin writes 2..20, instance superadmin up to the instance cap; replaces `docs.collab.max_editors`, read alias for one release), `docs.collab.instance_max_editors` (int 2..100, **instance scope**, default 25, superadmin only; values above 25 show the re-test warning), `docs.collab.max_viewers` (int, 100), `docs.collab.client_idle_s` (int, 300), `docs.lock.heartbeat_s` (int 10..60, **30**), `docs.lock.ttl_s` (the lock expiry, int 30..300, **90**, must be >= 3 x heartbeat), `docs.lock.request_timeout_s` (int 15..300, 60), `docs.lock.takeover_on_timeout` (`grant`\|`deny`, default `grant`), `docs.lock.idle_release_s` (int 60..3600, 300), `docs.lock.autosave_s` (publish save, int 10..300, 30), `docs.lock.draft_interval_s` (server draft autosave while dirty, int 2..60, **5**; replaces `docs.lock.draft_ms`, S2b alias `docs.autosave.interval_s`), `docs.lock.draft_max_kb` (int 64..5120, **256**: per-request cap, 12.15), `docs.poll.interval_s` (follower poll, int 1..60, **5**; instance floor `realtime.min_poll_interval_s`), `docs.lock.ui_warn_s` (int 10..60, **20**: 'lock about to expire' banner lead time), `docs.mode.handover_grace_s` (int 15..300, 60), `docs.versions.auto_interval_min` (int, 30), `docs.export.include_comments` (bool, true). Existing and unchanged: `docs.collab.idle_timeout_s` (300) | rules below |
| R-F12-8 | 06 `export_jobs.kind` | add `documents` (events catalogue `export_job.requested` enum gets `documents`; see `catalogs/addenda/F12-events.md`) | subtree/workspace docs export |
| R-F12-9 | 02 editor schema (ADR-007 schema v1 allow-list) | confirm nodes `mention{type,id}`, `issueRef{issue_id}`, `docLink{document_id}`, `embed{kind,ref}`, `callout`; docs-only nodes `docLink`, `embed`, `callout` (issue editor profile excludes them) | parity rule section 9.6 |
| R-F12-12 | `documents` | add `is_folder bool not null default false` | RULE-6, D-F12-4 |
| R-F12-10 | shortcuts (`shortcuts.json`, 08) | add `G E` (go to Docs; `G D` is Dashboards, F23), `Mod+Shift+Space H` (history), `Mod+Shift+Space V` (save named version) | section 9.7 |
| R-F12-13 | `documents` | add `edit_lock_since timestamptz null`, `edit_lock_epoch int not null default 0` (fencing token), `edit_lock_idle_since timestamptz null`, `content_version bigint not null default 0` (bumped only by content writes: lock-mode PUT, restore, compaction), `content_mode text not null default 'lock' check (content_mode in ('lock','yjs'))` (which store is canonical right now), `mode_handover text null check (mode_handover in ('to_yjs','to_lock'))` | lock mode, fencing, safe mode switch (section 12) |
| R-F12-14 | new `doc_edit_requests` | `(id uuid pk, workspace_id, document_id, requester_id, message text null <=140, state text check in ('pending','granted','denied','expired','cancelled'), created_at, expires_at, resolved_at null, resolved_by_id null)`, partial unique `(document_id, requester_id) where state='pending'`, index `(document_id, created_at) where state='pending'`, RLS standard, at most 5 pending per document | request/takeover flow (12.4) |
| R-F12-15 | new `doc_drafts` | `(workspace_id, document_id, user_id, base_content_version bigint, lock_epoch int null, content_json jsonb null, content_z bytea null, encoding text check in ('json','gzip','zstd'), content_bytes int, compressed_bytes int, seq bigint not null default 0, device text null, updated_at, expires_at, pk (document_id, user_id))` plus `doc_draft_deltas` (12.15, R-F12-19), RLS standard, cap 5 MB uncompressed, expiry 30 days, purged by `doc.purge_drafts` | server-side drafts that survive takeover, device loss and mode switch (12.5) |
| R-F12-16 | settings registry (03) | the Nov 19 keys of R-F12-7 (`docs.collab.max_editors_per_room`, `docs.collab.instance_max_editors`, `docs.lock.*`, `docs.poll.interval_s`, `docs.mode.handover_grace_s`; lock timings and sizes carry the S2b ranges of 12.15) with write rules: workspace admin cannot exceed 20 editors per room, only `instance.settings.manage` can set above 20 or change the instance cap | owner decision 2 |
| R-F12-17 | 06 entitlements / F25 add-ons | boolean entitlement `docs.collab` (Free F, Pro F, Plus F, Enterprise T, Internal T), re-introduced as its own key (the earlier alias `docs.collab` -> `documents` of 06 note 2253 no longer applies); table `workspace_addons(workspace_id, addon_key, enabled_by_id, enabled_at, billing_ref, expires_at)`, add-on key `docs_collab` grants `docs.collab`; events `workspace.addon_enabled|disabled|expired`; permission atoms unchanged (`instance.plan.assign`) | owner decision 1; owner of 06 applies (F25 3.2 carries the same request); **registered Dec 10 2026 (A5; docs #97, snapshot api #168):** the key is in the entitlement catalogue (`docs/catalogs/addenda/F12-permissions.md` F12.K), so `x-entitlement: docs.collab` in the contract resolves |
| R-F12-19 | new `doc_draft_deltas`; columns on `documents` and `doc_edit_requests` (S2b, Nov 19; applied directly in data-model/04 13.1 and 13.12-13.14) | `doc_draft_deltas(document_id, user_id, seq, delta bytea, bytes int, created_at, pk (document_id, user_id, seq))`; `documents.edit_lock_last_beat_at timestamptz null` (same-user reacquire after 1.2 x heartbeat); `doc_edit_requests.notified_at timestamptz null`; indexes of 12.15 | draft WAL budget and lock-mode measured rules (12.15) |
| R-F12-18 | `collab_connections` | `connected_at timestamptz not null default now()` is used for the 5 s grace on 410 (RULE-46); keep NOT NULL | S2 finding |

Hot indexes already specified in 13.1-13.9 are sufficient (tree: `(workspace_id, scope_type, project_id, parent_id, sort_key, id)`; sidebar: `(workspace_id, parent_id, sort_key, id)`; updates: `(workspace_id, document_id, seq)`; connections: `(workspace_id, document_id)`). Additional index on this feature's backlinks query is the existing `document_links (workspace_id, target_type, target_id)`.

Migration ordering: 04's `docs/070`, `docs/071` exist before this module; R-F12-1..6 ship as `docs/072_f12_requests.sql` (expand only, additive). Node compactor connects with the role `draqen_app` + `app.set_context` per job (RLS on). Cycle FK `cycles.review_document_id` is already ordered by 04 step 14.

---

## 4. API contract

### 4.1 Conventions applied
- Pagination: `first/after` keyset on `(sort_key, id)` for tree children, `(created_at, id)` for comments/versions (12-api-conventions 4). Filters: `scope_type`, `team_id`, `project_id`, `cycle_id`, `parent_id` (`null` literal = roots), `q` (FTS + trigram), `linked_to=<type>:<uuid>`, `updated_after`, `include_deleted=true` (trash, needs `doc.delete`), `order_by` in `sort_key|updated_at|created_at|title`.
- Writes: `expected_version` on PATCH and PUT content (409 `conflict` with current object); `Idempotency-Key` on POST/PATCH (24 h).
- Rich text: content returns `{json, text}`; `?format=markdown` adds `markdown` (ADR-007 serializer).
- Errors: `application/problem+json` with the codes of 12-api-conventions section 7, plus `extensions.code` values listed in 7.4 (i18n keys `docs.error.*`). `gate_failed` is not produced by this module (documents have no workflow gates); documented as N/A.
- Cost (12-api 8): list = `first` x 1; single get = 1 (+ 5 if `include=content`); writes = 2; `ydoc` = 20; diff = 10; export = 25.

### 4.2 Permission atoms per operation
| Operation | Atom (scope = the document's scope; cycle docs also need `cycle.read`/`cycle.review.edit`; customer docs also need `customer.read`) |
|---|---|
| list/get/versions/diff/backlinks/ydoc/collab-ticket (viewer) | `doc.read` |
| create (doc or folder, template apply) | `doc.create` |
| patch title/icon/move, PUT content, edit-lock (acquire, renew, release, request, cancel), draft, merge-preview, collab-ticket (editor), save named version | `doc.edit` |
| respond to an edit request | the current lock holder, or `doc.lock` |
| edit-lock takeover (timeout, expiry, idle) | `doc.edit`; takeover over a live, non-idle holder: `doc.lock` |
| mode-switch status and precheck | `workspace.settings.edit` |
| delete / restore from trash | `doc.delete` (own_only condition honoured) |
| version restore | `doc.history.restore` |
| comments create/edit own/delete own | `doc.comment` |
| delete/resolve others' comments | `doc.comment.moderate` |
| lock/unlock | `doc.lock` |
| templates CRUD | `doc.template.manage` |
| share links | `doc.share_link.manage` (+ entitlement `share_links`) |
| export | `doc.read` (workspace-wide export is the existing `export.workspace`) |

### 4.3 `contract/docs.yaml`

```yaml
openapi: 3.1.0
info: {title: Draqen docs module, version: 1.0.0}
paths:
  /v1/documents:
    get:
      operationId: listDocuments
      tags: [documents]
      summary: List documents (tree level, search, backlinks filter)
      x-permission: doc.read
      x-entitlement: documents
      x-rate-cost: "first"
      parameters:
        - {name: scope_type, in: query, schema: {$ref: '#/components/schemas/ScopeType'}}
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {name: project_id, in: query, schema: {type: string, format: uuid}}
        - {name: cycle_id, in: query, schema: {type: string, format: uuid}}
        - {name: parent_id, in: query, description: 'uuid or the literal "null" for roots', schema: {type: string}}
        - {name: q, in: query, schema: {type: string, maxLength: 200}}
        - {name: linked_to, in: query, description: '<target_type>:<uuid>, e.g. issue:0192...', schema: {type: string}}
        - {name: updated_after, in: query, schema: {type: string, format: date-time}}
        - {name: include_deleted, in: query, schema: {type: boolean, default: false}}
        - {name: order_by, in: query, schema: {type: string, enum: [sort_key, updated_at, created_at, title], default: sort_key}}
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentPage'}}}}
        '401': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
    post:
      operationId: createDocument
      tags: [documents]
      summary: Create a document or folder (optionally from a template or seeded content)
      x-permission: doc.create
      x-entitlement: documents
      x-rate-cost: 2
      x-idempotent: true
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/DocumentCreate'}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentWrite'}}}}
        '400': {$ref: '#/components/responses/Problem'}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/documents/tree:
    get:
      operationId: getDocumentTree
      tags: [documents]
      summary: All non-deleted document metadata of one scope (no content), for sidebar bootstrap and the sync fallback
      x-permission: doc.read
      x-rate-cost: 5
      parameters:
        - {name: scope_type, in: query, required: true, schema: {$ref: '#/components/schemas/ScopeType'}}
        - {name: scope_id, in: query, schema: {type: string, format: uuid}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, maxItems: 5000, items: {$ref: '#/components/schemas/Document'}}}}}}}
  /v1/documents/{document_id}:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    get:
      operationId: getDocument
      tags: [documents]
      x-permission: doc.read
      x-rate-cost: "1 (+5 with include=content)"
      parameters:
        - {name: include, in: query, schema: {type: array, items: {type: string, enum: [content, breadcrumbs, children_count, links]}}, style: form, explode: false}
        - {name: format, in: query, schema: {type: string, enum: [json, markdown], default: json}}
        - {name: fresh, in: query, description: 'true = ask the compactor for a synchronous render (max 5 s, else returns stale content with content.stale=true)', schema: {type: boolean, default: false}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentWrite'}}}}
        '404': {$ref: '#/components/responses/Problem'}
    patch:
      operationId: updateDocument
      tags: [documents]
      summary: Title, icon and tree moves (never content)
      x-permission: doc.edit
      x-rate-cost: 2
      x-idempotent: true
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/DocumentPatch'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentWrite'}}}}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: deleteDocument
      tags: [documents]
      summary: Soft delete the document and its subtree (30 day trash)
      x-permission: doc.delete
      x-rate-cost: 2
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentDeleteResult'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/restore:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    post:
      operationId: restoreDocument
      tags: [documents]
      summary: Undo delete (restores the whole batch deleted with it)
      x-permission: doc.delete
      x-rate-cost: 2
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentWrite'}}}}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/content:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    put:
      operationId: putDocumentContent
      tags: [documents]
      summary: Replace content (lock mode holder, or workspace admin recovery in yjs mode). Last write wins with expected_version.
      x-permission: doc.edit
      x-rate-cost: 5
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/ContentPut'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentWrite'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '413': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/ydoc:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    get:
      operationId: getDocumentYdoc
      tags: [collab]
      summary: Binary join state (snapshot + updates) up to the returned seq; the WebSocket then delivers the rest
      description: Body is gzip octet-stream, a sequence of length-prefixed frames (uvarint length, kind byte 0=snapshot 1=update, uvarint seq, bytes). Headers X-Doc-Seq, X-Doc-Snapshot-Seq.
      x-permission: doc.read
      x-rate-cost: 20
      parameters: [{name: since, in: query, description: 'only updates with seq > since (omit for full state)', schema: {type: integer, format: int64, minimum: 0}}]
      responses:
        '200': {description: OK, headers: {X-Doc-Seq: {schema: {type: integer, format: int64}}, X-Doc-Snapshot-Seq: {schema: {type: integer, format: int64}}}, content: {application/octet-stream: {schema: {type: string, format: binary}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/collab-ticket:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    post:
      operationId: createCollabTicket
      tags: [collab]
      summary: One-time WebSocket ticket (30 s) and endpoint (only when collab is effective, RULE-41; 409 collab_unavailable_infra otherwise)
      x-permission: doc.read
      x-entitlement: docs.collab
      x-rate-cost: 2
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CollabTicket'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '409': {description: 'collab_unavailable_infra, collab_disabled, mode_switching, or doc locked: use lock mode (edit-lock)', content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
        '429': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/edit-lock:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    post:
      operationId: acquireEditLock
      tags: [collab]
      summary: Lock mode. Acquire the single-editor lock (TTL docs.lock.ttl_s, default 60 s, renewed by PUT every ttl/3). With take_over=true only when LOCK-5 (12.2) holds; 409 locked_by_other carries holder, since, can_request, takeover_at
      x-permission: doc.edit
      x-rate-cost: 1
      requestBody: {required: false, content: {application/json: {schema: {type: object, properties: {take_over: {type: boolean, default: false}, reason: {type: string, maxLength: 300}}}}}}
      responses:
        '200': {description: Lock held by caller, content: {application/json: {schema: {$ref: '#/components/schemas/EditLock'}}}}
        '409': {description: Held by another user, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
    put:
      operationId: renewEditLock
      tags: [collab]
      x-permission: doc.edit
      x-rate-cost: 1
      responses:
        '200': {description: Renewed, content: {application/json: {schema: {$ref: '#/components/schemas/EditLock'}}}}
        '409': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: releaseEditLock
      tags: [collab]
      x-permission: doc.edit
      x-rate-cost: 1
      responses:
        '204': {description: Released}
    get:
      operationId: getEditLock
      tags: [collab]
      summary: Lock state, pending requests and effective mode (banner, poll fallback while a request is pending)
      x-permission: doc.read
      x-rate-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/EditLockState'}}}}
  /v1/documents/{document_id}/edit-lock/requests:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    post:
      operationId: createEditRequest
      tags: [collab]
      summary: Ask the holder for the lock (one pending per requester, FIFO, max 5 per document)
      x-permission: doc.edit
      x-rate-cost: 1
      requestBody: {required: false, content: {application/json: {schema: {type: object, properties: {message: {type: string, maxLength: 140}}}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/EditRequest'}}}}
        '409': {description: 'lock is free (acquire instead), request exists, or mode_switching', content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
        '429': {description: 'request_limit: 5 pending', content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /v1/documents/{document_id}/edit-lock/requests/{request_id}:
    parameters: [{$ref: '#/components/parameters/DocumentId'}, {name: request_id, in: path, required: true, schema: {type: string, format: uuid}}]
    delete:
      operationId: cancelEditRequest
      tags: [collab]
      summary: Requester cancels
      x-permission: doc.edit
      x-rate-cost: 1
      responses:
        '204': {description: Cancelled}
  /v1/documents/{document_id}/edit-lock/requests/{request_id}/respond:
    parameters: [{$ref: '#/components/parameters/DocumentId'}, {name: request_id, in: path, required: true, schema: {type: string, format: uuid}}]
    post:
      operationId: respondEditRequest
      tags: [collab]
      summary: Holder (or doc.lock) grants or denies; grant hands the lock over atomically (epoch+1)
      x-permission: doc.edit
      x-rate-cost: 1
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [decision], properties: {decision: {type: string, enum: [grant, deny]}}}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/EditLockState'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/draft:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    get:
      operationId: getDocumentDraft
      tags: [collab]
      summary: Own server-side draft (null body 204 when none)
      x-permission: doc.edit
      x-rate-cost: 2
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocDraft'}}}}
        '204': {description: No draft}
    put:
      operationId: putDocumentDraft
      tags: [collab]
      summary: Save own draft (no derived data, no events, no version). Cap 5 MB uncompressed, expiry 30 days; per-request cap `docs.lock.draft_max_kb` (256 KB, S2b). Send `Content-Encoding` gzip or zstd above 8 KB; a body with `delta` appends to the base draft (12.15). Unchanged hash or stale `seq` is answered 200 without a write; `413 draft_too_large` carries `max_kb` and `suggest`.
      x-permission: doc.edit
      x-rate-cost: 2
      parameters:
        - {name: Content-Encoding, in: header, required: false, schema: {type: string, enum: [gzip, zstd]}}
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/DocDraftPut'}}}}
      responses:
        '200': {description: Saved, content: {application/json: {schema: {$ref: '#/components/schemas/DocDraft'}}}}
        '413': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: deleteDocumentDraft
      tags: [collab]
      x-permission: doc.edit
      x-rate-cost: 1
      responses:
        '204': {description: Discarded}
  /v1/documents/{document_id}/merge-preview:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    post:
      operationId: previewMerge
      tags: [collab]
      summary: Three-way block merge of base, mine and the current server content (read-only)
      x-permission: doc.edit
      x-rate-cost: 10
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/MergePreviewRequest'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/MergePreview'}}}}
        '413': {description: 'too_large: client falls back to Copy my changes', content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /v1/docs/mode-switch:
    get:
      operationId: getModeSwitch
      tags: [collab]
      summary: Progress of the running or last mode-switch job (12.10)
      x-permission: workspace.settings.edit
      x-rate-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ModeSwitchStatus'}}}}
  /v1/docs/mode-switch/precheck:
    post:
      operationId: precheckModeSwitch
      tags: [collab]
      summary: What would happen if the workspace (or team) switched to the target mode
      x-permission: workspace.settings.edit
      x-rate-cost: 5
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [target], properties: {target: {type: string, enum: [yjs, lock]}, team_id: {type: string, format: uuid}}}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/ModeSwitchPrecheck'}}}}
        '402': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/lock:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    post:
      operationId: lockDocument
      tags: [documents]
      summary: Admin/legal lock (collab_state=locked, read-only for everyone)
      x-permission: doc.lock
      x-rate-cost: 2
      requestBody: {required: false, content: {application/json: {schema: {type: object, properties: {reason: {type: string, maxLength: 300}}}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentWrite'}}}}
  /v1/documents/{document_id}/unlock:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    post:
      operationId: unlockDocument
      tags: [documents]
      x-permission: doc.lock
      x-rate-cost: 2
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentWrite'}}}}
  /v1/documents/{document_id}/versions:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    get:
      operationId: listDocumentVersions
      tags: [versions]
      x-permission: doc.read
      x-rate-cost: first
      parameters: [{$ref: '#/components/parameters/First'}, {$ref: '#/components/parameters/After'}, {name: named_only, in: query, schema: {type: boolean, default: false}}]
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/VersionPage'}}}}
    post:
      operationId: saveNamedVersion
      tags: [versions]
      summary: Snapshot the current state as a named version (forces a compaction first)
      x-permission: doc.edit
      x-rate-cost: 10
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [label], properties: {label: {type: string, minLength: 1, maxLength: 120}}}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentVersion'}}}}
  /v1/documents/{document_id}/versions/{version_no}:
    parameters: [{$ref: '#/components/parameters/DocumentId'}, {$ref: '#/components/parameters/VersionNo'}]
    get:
      operationId: getDocumentVersion
      tags: [versions]
      x-permission: doc.read
      x-rate-cost: 3
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentVersionFull'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/versions/{version_no}/diff:
    parameters: [{$ref: '#/components/parameters/DocumentId'}, {$ref: '#/components/parameters/VersionNo'}]
    get:
      operationId: diffDocumentVersion
      tags: [versions]
      summary: Block-level diff of a version against another version or the current content
      x-permission: doc.read
      x-rate-cost: 10
      parameters: [{name: against, in: query, description: 'version_no or "current" (default current)', schema: {type: string, default: current}}]
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/VersionDiff'}}}}
  /v1/documents/{document_id}/versions/{version_no}/restore:
    parameters: [{$ref: '#/components/parameters/DocumentId'}, {$ref: '#/components/parameters/VersionNo'}]
    post:
      operationId: restoreDocumentVersion
      tags: [versions]
      summary: Restore (creates an auto version of the present state first; restore is itself a Yjs update, so open editors see it live)
      x-permission: doc.history.restore
      x-rate-cost: 15
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocumentWrite'}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/comments:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    get:
      operationId: listDocumentComments
      tags: [comments]
      x-permission: doc.read
      x-rate-cost: first
      parameters:
        - {name: resolved, in: query, schema: {type: boolean}}
        - {name: inline_only, in: query, schema: {type: boolean, default: false}}
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/CommentPage'}}}}
    post:
      operationId: createDocumentComment
      tags: [comments]
      x-permission: doc.comment
      x-rate-cost: 2
      x-idempotent: true
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/CommentCreate'}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/DocComment'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/comments/{comment_id}:
    parameters: [{$ref: '#/components/parameters/DocumentId'}, {$ref: '#/components/parameters/CommentId'}]
    patch:
      operationId: updateDocumentComment
      tags: [comments]
      summary: Edit own comment body (anchor and ctx may be refreshed by the editor on re-anchoring)
      x-permission: doc.comment
      x-rate-cost: 2
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/CommentPatch'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocComment'}}}}
        '403': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: deleteDocumentComment
      tags: [comments]
      x-permission: "doc.comment (own) | doc.comment.moderate (others)"
      x-rate-cost: 2
      responses:
        '204': {description: Deleted}
  /v1/documents/{document_id}/comments/{comment_id}/resolve:
    parameters: [{$ref: '#/components/parameters/DocumentId'}, {$ref: '#/components/parameters/CommentId'}]
    post:
      operationId: resolveDocumentComment
      tags: [comments]
      x-permission: "doc.comment (own thread) | doc.comment.moderate (others)"
      x-rate-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocComment'}}}}
  /v1/documents/{document_id}/comments/{comment_id}/unresolve:
    parameters: [{$ref: '#/components/parameters/DocumentId'}, {$ref: '#/components/parameters/CommentId'}]
    post:
      operationId: unresolveDocumentComment
      tags: [comments]
      x-permission: "doc.comment (own thread) | doc.comment.moderate (others)"
      x-rate-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocComment'}}}}
  /v1/documents/{document_id}/links:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    get:
      operationId: listDocumentLinks
      tags: [documents]
      summary: Outgoing links (mentions, issue refs, embeds) with resolved chips; restricted issues come back without title
      x-permission: doc.read
      x-rate-cost: 3
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/DocLink'}}}}}}}
  /v1/documents/{document_id}/share-links:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    get:
      operationId: listDocumentShareLinks
      tags: [share]
      x-permission: doc.share_link.manage
      x-entitlement: share_links
      x-rate-cost: 2
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/DocShareLink'}}}}}}}
    post:
      operationId: createDocumentShareLink
      tags: [share]
      summary: Guest read-only link (token returned once). restrict_customer_id is rejected for documents.
      x-permission: doc.share_link.manage
      x-entitlement: share_links
      x-rate-cost: 2
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [expires_in_days], properties: {expires_in_days: {type: integer, minimum: 1, maximum: 365}, hide_fields: {type: array, items: {type: string}}}}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/DocShareLinkCreated'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/documents/{document_id}/share-links/{link_id}:
    parameters: [{$ref: '#/components/parameters/DocumentId'}, {name: link_id, in: path, required: true, schema: {type: string, format: uuid}}]
    delete:
      operationId: revokeDocumentShareLink
      tags: [share]
      x-permission: doc.share_link.manage
      x-rate-cost: 1
      responses:
        '204': {description: Revoked}
  /v1/documents/{document_id}/export:
    parameters: [{$ref: '#/components/parameters/DocumentId'}]
    post:
      operationId: exportDocument
      tags: [documents]
      summary: Export one document (sync for single page, <=2 MB) or a subtree (async export job)
      x-permission: doc.read
      x-rate-cost: 25
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/ExportRequest'}}}
      responses:
        '200': {description: Single page inline, content: {text/markdown: {schema: {type: string}}, text/html: {schema: {type: string}}, application/json: {schema: {type: object}}}}
        '202': {description: Export job queued (events export_job.*), content: {application/json: {schema: {type: object, required: [job_id], properties: {job_id: {type: string, format: uuid}}}}}}
  /v1/doc-templates:
    get:
      operationId: listDocTemplates
      tags: [templates]
      x-permission: doc.read
      x-rate-cost: first
      parameters:
        - {name: scope_type, in: query, schema: {type: string, enum: [workspace, team, project]}}
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {$ref: '#/components/parameters/First'}
        - {$ref: '#/components/parameters/After'}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/TemplatePage'}}}}
    post:
      operationId: createDocTemplate
      tags: [templates]
      x-permission: doc.template.manage
      x-rate-cost: 2
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/TemplateCreate'}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/DocTemplate'}}}}
  /v1/doc-templates/{template_id}:
    parameters: [{name: template_id, in: path, required: true, schema: {type: string}, description: uuid or builtin key (meeting_notes|spec|runbook|cycle_review)}]
    get:
      operationId: getDocTemplate
      tags: [templates]
      x-permission: doc.read
      x-rate-cost: 1
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocTemplate'}}}}
    patch:
      operationId: updateDocTemplate
      tags: [templates]
      x-permission: doc.template.manage
      x-rate-cost: 2
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/TemplatePatch'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/DocTemplate'}}}}
        '409': {$ref: '#/components/responses/Problem'}
    delete:
      operationId: deleteDocTemplate
      tags: [templates]
      summary: Soft delete (system templates cannot be deleted)
      x-permission: doc.template.manage
      x-rate-cost: 2
      responses:
        '204': {description: Deleted}
        '422': {$ref: '#/components/responses/Problem'}
components:
  parameters:
    DocumentId: {name: document_id, in: path, required: true, schema: {type: string, format: uuid}}
    CommentId: {name: comment_id, in: path, required: true, schema: {type: string, format: uuid}}
    VersionNo: {name: version_no, in: path, required: true, schema: {type: integer, minimum: 1}}
    First: {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
    After: {name: after, in: query, schema: {type: string}}
    IdempotencyKey: {name: Idempotency-Key, in: header, schema: {type: string, maxLength: 128}}
  responses:
    Problem:
      description: Error
      content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, ratelimited, cost_exceeded, entitlement_required, internal]}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object, properties: {path: {type: string}, message: {type: string}, code: {type: string}}}}
        extensions: {type: object, additionalProperties: true, description: 'docs.error.* i18n key in extensions.i18n_key, e.g. docs.error.depth_exceeded'}
    ScopeType: {type: string, enum: [workspace, team, project, cycle, customer]}
    RichText:
      type: object
      required: [json, text]
      properties:
        json: {type: object, description: 'ADR-007 {schema:1, doc:{...}}'}
        text: {type: string}
        markdown: {type: string}
        seq: {type: integer, format: int64, description: content_seq the content was derived at}
        stale: {type: boolean, description: last_seq > content_seq}
    Permissions:
      type: object
      properties: {can_edit: {type: boolean}, can_comment: {type: boolean}, can_delete: {type: boolean}, can_lock: {type: boolean}, can_restore_version: {type: boolean}, can_share: {type: boolean}}
    EditLock:
      type: object
      required: [holder_id, until, epoch]
      properties: {holder_id: {type: string, format: uuid}, holder_name: {type: string}, since: {type: string, format: date-time}, until: {type: string, format: date-time}, expires_in_s: {type: integer}, epoch: {type: integer, description: fencing token, +1 whenever the holder changes}, idle: {type: boolean}, is_mine: {type: boolean}, pending_requests: {type: integer}}
    EditRequest:
      type: object
      required: [id, document_id, requester_id, state, created_at, expires_at]
      properties: {id: {type: string, format: uuid}, document_id: {type: string, format: uuid}, requester_id: {type: string, format: uuid}, requester_name: {type: string}, message: {type: [string, 'null'], maxLength: 140}, state: {type: string, enum: [pending, granted, denied, expired, cancelled]}, created_at: {type: string, format: date-time}, expires_at: {type: string, format: date-time}}
    EditLockState:
      type: object
      required: [lock, requests, mode]
      properties: {lock: {oneOf: [{$ref: '#/components/schemas/EditLock'}, {type: 'null'}]}, requests: {type: array, items: {$ref: '#/components/schemas/EditRequest'}}, mode: {type: string, enum: [lock, yjs, readonly]}, can_request: {type: boolean}, takeover_at: {type: [string, 'null'], format: date-time}, takeover_reason: {type: [string, 'null'], enum: [expired, idle, timeout, admin, null]}}
    DocDraft:
      type: object
      required: [document_id, base_content_version, content, updated_at]
      properties: {document_id: {type: string, format: uuid}, base_content_version: {type: integer, format: int64}, lock_epoch: {type: [integer, 'null']}, content: {type: object}, content_bytes: {type: integer}, updated_at: {type: string, format: date-time}, expires_at: {type: string, format: date-time}}
    DocDraftPut:
      type: object
      required: [base_content_version, content]
      properties: {base_content_version: {type: integer, format: int64}, lock_epoch: {type: [integer, 'null']}, content: {type: object, description: 'ADR-007 {schema:1, doc:{...}}'}, device: {type: string, maxLength: 80}}
    MergePreviewRequest:
      type: object
      required: [base, mine]
      properties: {base: {type: object, description: content the session started from}, mine: {type: object}, theirs_version: {type: integer, format: int64, description: optional; server reads current when omitted}}
    MergePreview:
      type: object
      required: [theirs_version, hunks]
      properties: {theirs_version: {type: integer, format: int64}, hunks: {type: array, items: {type: object, required: [id, kind], properties: {id: {type: string}, kind: {type: string, enum: [same, mine_only, theirs_only, conflict]}, base: {type: object}, mine: {type: object}, theirs: {type: object}}}}, auto_merged: {type: integer}, conflicts: {type: integer}}
    ModeSwitchStatus:
      type: object
      required: [state]
      properties: {state: {type: string, enum: [idle, running, waiting_for_locks, stuck, failed]}, direction: {type: [string, 'null'], enum: [to_yjs, to_lock, null]}, total: {type: integer}, done: {type: integer}, waiting_for_locks: {type: integer}, started_at: {type: [string, 'null'], format: date-time}}
    ModeSwitchPrecheck:
      type: object
      required: [target, documents_total, documents_with_lock, documents_with_room]
      properties: {target: {type: string, enum: [yjs, lock]}, documents_total: {type: integer}, documents_with_lock: {type: integer}, documents_with_room: {type: integer}, estimated_wait_s: {type: integer}, blockers: {type: array, items: {type: string, enum: [entitlement_missing, infra_unavailable, active_legal_lock]}}}
    Document:
      type: object
      required: [id, scope_type, title, sort_key, version, collab_state, created_at, updated_at]
      properties:
        id: {type: string, format: uuid}
        scope_type: {$ref: '#/components/schemas/ScopeType'}
        team_id: {type: [string, 'null'], format: uuid}
        project_id: {type: [string, 'null'], format: uuid}
        cycle_id: {type: [string, 'null'], format: uuid}
        customer_id: {type: [string, 'null'], format: uuid}
        parent_id: {type: [string, 'null'], format: uuid}
        title: {type: string, maxLength: 200}
        icon: {type: [string, 'null']}
        sort_key: {type: string}
        version: {type: integer}
        collab_state: {type: string, enum: [idle, active, compacting, locked]}
        visibility: {type: string, enum: [internal]}
        word_count: {type: integer}
        children_count: {type: integer}
        is_folder: {type: boolean}
        last_edited_by_id: {type: [string, 'null'], format: uuid}
        last_edited_at: {type: [string, 'null'], format: date-time}
        origin: {type: string, enum: [native, imported, synced]}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
        archived_at: {type: [string, 'null'], format: date-time}
        deleted_at: {type: [string, 'null'], format: date-time}
        content: {$ref: '#/components/schemas/RichText'}
        breadcrumbs: {type: array, items: {type: object, properties: {id: {type: string, format: uuid}, title: {type: string}}}}
        edit_lock: {oneOf: [{$ref: '#/components/schemas/EditLock'}, {type: 'null'}]}
        mode: {type: string, enum: [lock, yjs, readonly], description: effective mode (RULE-41), default lock}
        content_version: {type: integer, format: int64, description: bumped by content writes only; the expected_version of PUT content in lock mode}
        mode_handover: {type: [string, 'null'], enum: [to_yjs, to_lock, null]}
        permissions: {$ref: '#/components/schemas/Permissions'}
    DocumentWrite:
      type: object
      required: [document, last_sync_id]
      properties: {success: {type: boolean}, document: {$ref: '#/components/schemas/Document'}, last_sync_id: {type: integer, format: int64}}
    DocumentPage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Document'}}, page_info: {$ref: '#/components/schemas/PageInfo'}, total_count: {type: integer}}
    PageInfo:
      type: object
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: [string, 'null']}, end_cursor: {type: [string, 'null']}}
    DocumentCreate:
      type: object
      required: [scope_type]
      properties:
        id: {type: string, format: uuid, description: 'client-generated UUIDv7 for optimistic creation'}
        scope_type: {$ref: '#/components/schemas/ScopeType'}
        team_id: {type: string, format: uuid}
        project_id: {type: string, format: uuid}
        cycle_id: {type: string, format: uuid}
        customer_id: {type: string, format: uuid}
        parent_id: {type: string, format: uuid}
        title: {type: string, maxLength: 200, default: ''}
        icon: {type: string}
        is_folder: {type: boolean, default: false}
        sort_key: {type: string, description: 'optional; server appends at end when absent'}
        template_id: {type: string, description: 'uuid or builtin key'}
        template_vars: {type: object, additionalProperties: {type: string}}
        content: {type: object, required: [format, value], properties: {format: {type: string, enum: [json, markdown]}, value: {}}}
    DocumentPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        title: {type: string, maxLength: 200}
        icon: {type: [string, 'null']}
        parent_id: {type: [string, 'null'], format: uuid}
        before_id: {type: string, format: uuid, description: 'place before this sibling (server computes sort_key)'}
        after_id: {type: string, format: uuid}
        sort_key: {type: string}
        scope_type: {$ref: '#/components/schemas/ScopeType'}
        team_id: {type: [string, 'null'], format: uuid}
        project_id: {type: [string, 'null'], format: uuid}
    DocumentDeleteResult:
      type: object
      properties: {deleted_count: {type: integer}, deleted_at: {type: string, format: date-time}, last_sync_id: {type: integer, format: int64}}
    ContentPut:
      type: object
      required: [expected_version, content]
      properties:
        expected_version: {type: integer, description: 'documents.content_version in lock mode (document version in yjs mode admin recovery)'}
        lock_epoch: {type: integer, description: 'fencing token of the holder; mismatch is 409 lock_lost'}
        content: {type: object, description: 'ADR-007 {schema:1, doc:{...}}'}
        reason: {type: string, enum: [autosave, save, release, recovery, merge], default: autosave}
        merge_of: {type: object, description: 'present when reason=merge', properties: {theirs_version: {type: integer, format: int64}, mine_hash: {type: string}}}
    CollabTicket:
      type: object
      required: [ticket, url, can_edit, expires_in, limits, mode]
      properties:
        ticket: {type: string}
        url: {type: string, description: 'wss://.../collab/{docId}; the client appends ?ticket='}
        can_edit: {type: boolean}
        mode: {type: string, enum: [yjs, lock], description: 'always yjs when a ticket is issued; lock is answered as 409 instead'}
        expires_in: {type: integer, example: 30}
        limits: {type: object, properties: {max_editors: {type: integer}, max_viewers: {type: integer}, max_doc_bytes: {type: integer}, client_idle_s: {type: integer}, frame_max_bytes: {type: integer}}}
        identity: {type: object, properties: {name: {type: string}, color: {type: string}}}
    DocumentVersion:
      type: object
      required: [version_no, reason, created_at]
      properties:
        id: {type: string, format: uuid}
        version_no: {type: integer}
        reason: {type: string, enum: [auto, manual, restore, publish, template_apply]}
        label: {type: [string, 'null']}
        title: {type: string}
        authors: {type: array, items: {type: string, format: uuid}}
        size_bytes: {type: integer}
        created_at: {type: string, format: date-time}
    DocumentVersionFull:
      allOf:
        - {$ref: '#/components/schemas/DocumentVersion'}
        - {type: object, properties: {content: {$ref: '#/components/schemas/RichText'}}}
    VersionPage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/DocumentVersion'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    VersionDiff:
      type: object
      required: [from, to, blocks]
      properties:
        from: {type: object, properties: {version_no: {type: integer}, created_at: {type: string, format: date-time}}}
        to: {type: object, properties: {version_no: {type: [integer, 'null']}, current: {type: boolean}}}
        stats: {type: object, properties: {added: {type: integer}, removed: {type: integer}, changed: {type: integer}}}
        blocks:
          type: array
          items:
            type: object
            required: [op]
            properties:
              op: {type: string, enum: [equal, insert, delete, replace]}
              a_index: {type: [integer, 'null']}
              b_index: {type: [integer, 'null']}
              node_a: {type: object}
              node_b: {type: object}
              inline: {type: array, description: 'word-level ops for replace of text blocks', items: {type: object, properties: {op: {type: string, enum: [equal, insert, delete]}, text: {type: string}}}}
    CommentAnchor:
      type: object
      required: [v, from, to]
      properties:
        v: {type: integer, enum: [1]}
        from: {type: string, description: base64 Y.RelativePosition}
        to: {type: string}
        ctx: {type: object, properties: {quote: {type: string, maxLength: 300}, prefix: {type: string, maxLength: 40}, suffix: {type: string, maxLength: 40}}}
    CommentCreate:
      type: object
      required: [body]
      properties:
        id: {type: string, format: uuid}
        parent_id: {type: string, format: uuid, description: 'reply; one level only'}
        body: {type: object, description: 'ADR-007 rich text json'}
        anchor: {$ref: '#/components/schemas/CommentAnchor'}
        quoted_text: {type: string, maxLength: 300}
    CommentPatch:
      type: object
      properties: {body: {type: object}, anchor: {$ref: '#/components/schemas/CommentAnchor'}, is_orphaned: {type: boolean}}
    DocComment:
      type: object
      required: [id, document_id, author_id, body, created_at]
      properties:
        id: {type: string, format: uuid}
        document_id: {type: string, format: uuid}
        parent_id: {type: [string, 'null'], format: uuid}
        author_id: {type: string, format: uuid}
        body: {$ref: '#/components/schemas/RichText'}
        anchor: {oneOf: [{$ref: '#/components/schemas/CommentAnchor'}, {type: 'null'}]}
        quoted_text: {type: [string, 'null']}
        is_orphaned: {type: boolean}
        resolved_at: {type: [string, 'null'], format: date-time}
        resolved_by_id: {type: [string, 'null'], format: uuid}
        edited_at: {type: [string, 'null'], format: date-time}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
        reply_count: {type: integer}
    CommentPage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/DocComment'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    DocLink:
      type: object
      required: [target_type, link_kind]
      properties:
        target_type: {type: string, enum: [issue, project, document, view, dashboard, customer, user, kb_article, url]}
        target_id: {type: [string, 'null'], format: uuid}
        url: {type: [string, 'null']}
        link_kind: {type: string, enum: [mention, issue_ref, embed, link]}
        chip: {type: object, description: 'resolved display data; restricted=true hides title', properties: {title: {type: string}, identifier: {type: string}, status_category: {type: string}, restricted: {type: boolean}}}
    DocShareLink:
      type: object
      properties: {id: {type: string, format: uuid}, token_prefix: {type: string}, expires_at: {type: string, format: date-time}, revoked_at: {type: [string, 'null'], format: date-time}, access_count: {type: integer}, created_at: {type: string, format: date-time}}
    DocShareLinkCreated:
      allOf:
        - {$ref: '#/components/schemas/DocShareLink'}
        - {type: object, required: [url], properties: {url: {type: string, description: 'contains the token; shown once'}}}
    ExportRequest:
      type: object
      required: [format]
      properties:
        format: {type: string, enum: [markdown, html, json]}
        subtree: {type: boolean, default: false}
        include_comments: {type: boolean, default: false}
        include_versions: {type: boolean, default: false}
    TemplateCreate:
      type: object
      required: [name, content_json]
      properties:
        key: {type: string, pattern: '^[a-z][a-z0-9_]{2,40}$'}
        name: {type: string, maxLength: 120}
        description: {type: string, maxLength: 300}
        scope_type: {type: string, enum: [workspace, team, project], default: workspace}
        team_id: {type: string, format: uuid}
        content_json: {type: object}
        suggested_title: {type: string, maxLength: 200}
    TemplatePatch:
      type: object
      required: [expected_version]
      properties: {expected_version: {type: integer}, name: {type: string}, description: {type: string}, content_json: {type: object}, suggested_title: {type: string}, sort_key: {type: string}}
    DocTemplate:
      type: object
      required: [id, name, content_json, version]
      properties:
        id: {type: string, format: uuid}
        key: {type: [string, 'null']}
        name: {type: string}
        description: {type: [string, 'null']}
        scope_type: {type: string}
        team_id: {type: [string, 'null'], format: uuid}
        content_json: {type: object}
        suggested_title: {type: [string, 'null']}
        is_system: {type: boolean}
        version: {type: integer}
        sort_key: {type: string}
    TemplatePage:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/DocTemplate'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
```

### 4.4 Realtime WebSocket contract (not OpenAPI; normative)

Endpoint `wss://<host>/collab/{docId}?ticket=<t>` (ticket from `POST .../collab-ticket`). Subprotocol header `Sec-WebSocket-Protocol: draqen.collab.v1`. All frames are **JSON text frames <= 32 KB** (API Gateway frame limit) carrying a `t` (type); binary payloads are base64 in `d`. Route selection expression `$request.body.t`. Protocol is identical on API Gateway and in container mode.

| Dir | `t` | Fields | Notes |
|---|---|---|---|
| C->S | `sync` | `since` (int64, last server seq the client has applied), `upto` (seq returned by `GET /ydoc`, optional) | after the REST `ydoc` download. Server replies with `sync_state` frames for `seq > since`. If `since` is lower than the oldest retained update the server answers `error 4409 resync_required` and the client re-downloads `ydoc` |
| S->C | `ready` | `conn`, `role` (`editor`\|`viewer`), `can_edit`, `server_seq`, `awareness_ms`, `limits`, `peers` (identity list) | first frame after `$connect` |
| S->C | `sync_state` | `updates: [{seq, d}]`, `done: bool` | 24 KB raw per frame max |
| C->S | `update` | `id` (client batch uuid), `d` (Yjs v1 update, may be a `Y.mergeUpdates` of several local updates), optional chunk `c: {m, i, n}` | rejected for viewers, locked docs, oversize (`error 4413`) |
| S->C | `ack` | `id`, `seq` (last seq of the batch) | client drops the batch from its persisted outbox |
| S->C | `update` | `seq`, `d`, `u` (author conn id), chunk `c` as above | fan-out to others |
| C<->S | `awareness` | `d` (y-protocols awareness update) | relayed, never stored; server drops beyond rate (10/s per connection) |
| S->C | `presence` | `peers: [{conn, user_id, name, color, role}]` | sent on every join/leave and on role change |
| C->S | `ping` / S->C `pong` | `n` | client every 30 s; server checks `perm_checked_at` (5 min) |
| S->C | `error` | `code`, `key` (i18n key), `retry_after_ms?` | followed by `close` |
| S->C | `close` | `code`, `reason` | sent just before `DeleteConnection` (API Gateway cannot set close codes); container mode also sets the real WS close code |

Close/error codes: `4401` ticket invalid/expired/reused, `4403` permission lost or no read, `4409` resync required, `4410` document deleted, `4413` update or doc too large, `4423` document locked (read-only banner), `4429` room full (HTTP 429 at handshake when API Gateway), `4500` server error (retry with backoff). Client maps HTTP 4xx at handshake to the same codes (401->4401, 403->4403, 429->4429).

---

## 5. Events, notifications, webhooks, realtime

**Emitted (names exactly as catalogue; stores `planning_events` entity_kind `document`)**
| Event | When | Notes |
|---|---|---|
| `document.created` | POST create, template apply, cycle review ensure | payload `scope_type`, `scope_id`, `template_id?`, `parent_document_id?` |
| `document.updated` | PATCH title/icon/move | `changed` includes `parent_document_id`, `sort_key` for moves |
| `document.content_saved` | compactor after snapshot, **debounced 60 s per doc** | `editor_ids`, `added_mention_user_ids` (diff of mention set), `linked_issue_ids`; webhook model `Document`; notification `mention`; index consumer |
| `document.version_created` | auto, named or restore version | |
| `document.version_restored` | restore | |
| `document.deleted`, `document.restored` | subtree delete/undo | one event per root; subtree ids in `payload.data.descendant_count` |
| `document.locked`, `document.unlocked` | admin lock (addenda 04) | AU; closes writers with `4423` |
| `doc_template.created/updated/deleted` | template CRUD | |
| `comment.created`, `comment.updated`, `comment.deleted`, `comment.resolved`, `comment.unresolved` | document comments, `CommentSnap.target_type='document'`, `target_id=document_id` | `mention` and `reply` notifications; stored in `document_comments` (no `issue_events` row) |
| `share_link.created`, `share_link.revoked` | document share links (`resource_type` gets value `document`, request note in `addenda/F12-events.md`) | token never in event |
| `export_job.requested/started/completed/failed` | subtree/workspace export | kind `documents` |

**Consumed**
| Event | Action |
|---|---|
| `member.removed`, `member.suspended`, `role_assignment.revoked`, `role.published`, `role.deleted`, `member.role_changed` | `Revoker.RevokeUser`: drop connections, send `error 4403`; clients re-request ticket and learn they cannot edit/read |
| `team.archived`, `project.deleted`, `cycle.deleted` | `docs.OnScopeDeleted`: soft-delete scope documents (batch), close rooms with `4410` |
| `document.deleted`, `document.locked` (self) | close/degrade rooms |
| `issue.updated`, `issue.deleted`, `issue.security_level_changed` (via sync store, no server consumer) | chips re-render; restricted chips drop titles client side after tombstone |
| `setting.updated` (`docs.collab.*`) | cache invalidation (`cache-invalidator`); existing rooms keep limits until empty |

**Webhooks**: model `Document` (`document.created`, `restored` create; `updated`, `content_saved`, `version_restored` update; `deleted` remove). `comment.*` with `target_type='document'` map to model `Comment` only when the webhook subscribes `Comment` and has access to the document (internal data: requires `include_internal`).

**Notifications** (types from the catalogue): `mention` (document body new mentions from `document.content_saved`, comment mentions), `reply` (comment thread participants), `system_notice` not used.

**Realtime**: (a) collaborative updates are the ephemeral channel of events 1.8 (no outbox, no `sync_id`); (b) metadata changes reach other clients through the normal sync engine (`document` entity, `sync_id`); (c) comments: `comment.*` RT -> sync delta for entity `document_comment` of the open document; (d) the WebSocket `presence` frame replaces polling of `collab_connections`.

---

## 6. Permissions and visibility

- Atoms (all existing): `doc.read`, `doc.create`, `doc.edit`, `doc.delete`, `doc.comment`, `doc.history.restore`, `doc.template.manage`, `doc.lock`, `doc.share_link.manage`, `doc.comment.moderate`. **No new atoms** (`catalogs/addenda/F12-permissions.md` records that).
- Scopes workspace/team/project. `cycle` documents: read needs `doc.read` + `cycle.read`; edit needs `doc.edit` + `cycle.review.edit`. `customer` documents: staff only, need `doc.read` + `customer.read` (internal member types only; customers and guests never).
- Member types: internal only for everything except `doc.read` via share link (guest, read-only, no comments, no embeds, no presence). Customers never see documents (rule RULE-1).
- Viewer vs editor: `collab-ticket` returns `can_edit = authz.Can(doc.edit) && doc not locked && entitlement`. Viewer role connections receive updates and presence but cannot write (`error 4403` on `update`).
- Issue security levels (S1): chips and backlinks go through the issue visibility predicate; a document mentioning a restricted issue shows a "Restricted issue" chip to non-members and never leaks the title; `document_links` rows for restricted issues are filtered out of `Backlinks` on the issue page and `GET /links`; extracted text of the doc (`content_text`) never contains issue titles (chips store only ids).
- Audit: `log` level for create/edit/delete/restore/comment; `security` for share links; `AU` for lock/unlock; connect denials counted as metric, not audited rows (volume).
- Tenant isolation: RLS on every table; WebSocket connections carry `workspace_id` from the ticket only; the Lambda sets `app.workspace_id` per invocation from the connection row, never from the frame.

---

## 7. Business rules and edge cases

### 7.1 Documents and tree
- **RULE-1** Documents are internal only: `visibility` is always `internal`; creating a share link with `restrict_customer_id` returns `422 validation_failed` (`docs.error.customer_share_forbidden`); no customer or guest-with-login reads (guests only via share link).
- **RULE-2** Scope exclusivity: exactly one of `team_id|project_id|cycle_id|customer_id` per `scope_type` (`workspace` none). `cycle` documents: one per cycle (`409 conflict`, `docs.error.cycle_review_exists`).
- **RULE-3** Parent must be in the same scope; depth <= 8 counting the root as 1 (`422 docs.error.depth_exceeded`); moving a node under its own descendant is rejected (`422 docs.error.cycle_in_tree`, recursive CTE check inside the tx).
- **RULE-4** Cross-scope move: allowed when the actor has `doc.edit` on source and `doc.create` on target scope; all descendants get the new scope fields in the same tx; cycle/customer scoped documents cannot be moved out of their scope.
- **RULE-5** Ordering: `sort_key` fractional (client may send `before_id/after_id`; server computes between neighbours; rebalancing when keys exceed 64 chars). Concurrent moves resolve by `expected_version`; loser gets `409` with the current object; UI re-applies.
- **RULE-6** Folders: `is_folder=true` documents have no content (editor disabled) and no collab; `children_count` returned. Uses the explicit column requested as R-F12-12 `documents.is_folder bool not null default false` (D-F12-4); also add it to the section 3 request table.
- **RULE-7** Delete = soft, subtree-wide with a single `deleted_at` value; restore revives rows sharing that exact `deleted_at` (and restores the parent chain if it was purged: re-parents to the scope root). Open rooms get `4410`. Hard purge after 30 days; cascades `document_versions`, `doc_updates`, `doc_snapshots`, `document_comments`, `document_links`.
- **RULE-8** Titles up to 200 chars; empty title displays "Untitled" (i18n `docs.untitled`) but is stored `''`. Duplicates allowed.
- **RULE-9** `PATCH` never accepts content; content changes only via Yjs updates (yjs mode) or `PUT /content` (lock mode and admin recovery). In yjs mode `PUT /content` is allowed only for workspace admins with `doc.lock` and writes a `restore`-origin update through the compactor so open rooms converge; response `409` if the room has >0 editors unless `?force=true` (UI confirmation).
- **RULE-10** Plan downgrade: below `documents` entitlement documents stay readable (nothing deleted); editing and creation return `402 entitlement_required` (`feature: documents`).
- **RULE-11** Import/sync origin: `origin='imported'` documents are editable like native; imported content goes through `Compactor.Seed(markdown)`.

### 7.2 Collaboration
- **RULE-12** Room admission is atomic (row lock on `doc_rooms`): editors <= the **effective cap** `min(docs.collab.max_editors_per_room, docs.collab.instance_max_editors)` (default 10; RULE-44); further editor-capable users join as **viewers** (read-only, banner `docs.room_full_viewer`) up to `docs.collab.max_viewers` (100); beyond that `$connect` returns HTTP 429 (client code 4429, i18n `docs.error.room_full`). Counts reconcile from `collab_connections` by the sweeper.
- **RULE-13** A viewer can be promoted when an editor slot frees: client retries `collab-ticket` every 20 s while in viewer-by-limit mode (banner action "Request edit access").
- **RULE-14** Room idle: when the last connection leaves, `doc_rooms.last_activity_at` stays; the sweeper (`doc.sweep_rooms`, every 60 s) claims rooms with `connection_count=0 AND last_activity_at < now()-docs.collab.idle_timeout_s` (default 300 s), compacts (lease), then deletes the room row. A connect to an idle room cancels the sweep (state back to `open`).
- **RULE-15** Client idle: after `docs.collab.client_idle_s` (300 s) without user input the client closes its socket (`leave`), shows "Paused, click to resume" and keeps its Yjs doc; it reconnects on input or focus. Max connection age: API Gateway 2 h hard limit; the client reconnects proactively at 1 h 50 min with no visible interruption.
- **RULE-16** Update acceptance: the server inserts `doc_updates` for each accepted `update` frame (<= 20 per tx) and fans out after commit. It rejects when: `can_edit=false` (`4403`), `collab_state='locked'` (`4423`), update > 256 KB assembled or doc state would exceed 5 MB (`4413`, `docs.error.doc_too_large`), rate > 100 updates/s/connection (drop + `error 4429 retry_after`).
- **RULE-17** Convergence is Yjs'; ordering of acceptance across Lambda invocations may differ per receiver, which is safe. `seq` is the *storage* order only (used for join/replay and `since`).
- **RULE-18** Reconnect: exponential backoff 0.5 s -> 30 s with jitter; on reconnect the client replays its persisted **outbox** (batches without `ack`) and sends `sync{since:lastSeq}`; if `4409` it re-downloads `ydoc`, then sends `Y.encodeStateAsUpdate(local, sv_of_downloaded)` as one `update`. Duplicates are harmless (Yjs idempotent); the server may store duplicate bytes (bounded by compaction).
- **RULE-19** Offline merge: edits made offline are Yjs updates kept in IndexedDB (`y-indexeddb` store `draqen:<ws>:<user>:ydoc:<docId>`) and merge on reconnect without conflict dialogs. If the doc was deleted/locked meanwhile, the client shows "Your offline edits could not be saved" with **Copy as Markdown** (rule RULE-33) and keeps the local copy for 7 days.
- **RULE-20** Permission re-check every 5 min per connection (`perm_checked_at`), on `ping` handling. Failure: `error 4403` then close; update frames from that connection after revoke are dropped. Max staleness = 5 min + ping interval, or immediate when `Revoker` is called by the consumers in section 5. **S2 finding:** the S-10 bound (revoke < 6 s without `Revoker`) only holds when the ping interval is < 5 s; the client therefore pings every **4 s while the room has 2 or more connections** and every 30 s when alone (about 0.5 msg/s per connection, included in the 10.7 cost counts).
- **RULE-21** Security: only the Yjs XmlFragment named `default` is interpreted; other shared types are ignored by the compactor; `awareness` payloads are clamped to 2 KB; display names/colours in presence come from the ticket, not from client frames (clients cannot impersonate); `u` in fan-out is set by the server.
- **RULE-22** Compaction triggers: (a) room idle (RULE-14), (b) every 200 updates or 1 MB since `snapshot_seq` while active, (c) on demand (`fresh=true`, named version, export, restore, template seed), (d) hard cap 100k updates sets `collab_state='compacting'` and still accepts writes. A lease in `doc_rooms` (60 s, renewable) prevents concurrent compaction; result is idempotent on `(document_id, upto_seq)`.
- **RULE-23** Content sanitisation: compactor validates against the ADR-007 schema; unknown nodes/marks are dropped from `content_json` only, metric `doc.content_sanitized` incremented, log `doc_id`, `client_id`; the Yjs state is left as is (editors with the strict schema ignore unknown nodes).
- **RULE-24** Clock/ids: `seq` allocation only inside the same tx as the insert (gapless, commit-ordered). `client_id` stored for diagnostics; no trust.
- **RULE-25** If collab is unavailable (infra flag off, entitlement or add-on missing, `docs.collab.enabled=false`, mode `lock`), the editor uses the **lock mode** of section 12 (this is the normal case, no banner). If collab was selected but the transport fails at runtime (Lambda failing, `ready` never arrives, repeated `4500`), the editor opens **read-only** with banner `docs.banner.collab_down` and offers `Edit in single-editor mode` once the 12.10 hand-over has run (workspace admin action) ; `GET /documents/{id}` still serves the last compacted `content`.

### 7.3 Versions and restore
- **RULE-26** Auto version when the room closes or after 30 min of continuous editing (`docs.versions.auto_interval_min`) and content changed since the last version (compare `content_text` hash + node count). Named versions via `POST /versions` (label required). Thinning job `doc.thin_versions`: all <= 7 d, one per day <= 90 d, then one per month; named never thinned.
- **RULE-27** Restore never rewrites history: it creates an auto version of the current state (`reason='auto'`, label `Before restore of vN`), then `Compactor.Restore` produces one Yjs update replacing fragment `default`, appended with `origin='restore'`, fanned out to open rooms (undo via `Mod+Z` works inside the editor session, and via history afterwards), then a version with `reason='restore'`. Restore on a locked doc: `409 docs.error.locked`.
- **RULE-28** Diff is computed on ProseMirror JSON: top-level blocks matched by LCS on `hash(node)`, then replaced pairs get a word-level diff; inline marks changes appear as `replace` with `inline` ops; embed/mention nodes compare by attrs. Max 5 MB docs: diff timeout 3 s, then `422 docs.error.diff_too_large`.
- **RULE-29** Versions older than the retained `doc_snapshots` still render from stored `content_json`; they can be restored (restore uses content_json, not the Yjs state).

### 7.4 Comments
- **RULE-30** Inline comment = comment with `anchor` (Yjs relative positions + `ctx`). Anchors are resolved client-side through `Y.createAbsolutePositionFromRelativePosition`; if both ends collapse (text deleted) the client PATCHes `is_orphaned=true`; orphaned threads show quoted text with "Original text was deleted" and can be resolved or re-anchored (select text -> "Re-anchor").
- **RULE-31** Threads are one level (`parent_id` must be a root comment of the same document; deeper -> `422 docs.error.reply_depth`). Resolving a root resolves the thread; replies to a resolved thread are blocked with `409 docs.error.thread_resolved` until it is unresolved (UI offers "Reopen and reply").
- **RULE-32** Edit/delete own comments any time (no window for documents); delete of a root with replies soft-deletes the root with body replaced by "deleted" placeholder shown only if replies exist. Moderators (`doc.comment.moderate`) delete/resolve others'. Comment body <= 20 000 chars of text; mentions go to `mentions` (`entity_type='document_comment'`) with notification `mention`.

### 7.5 Links, mentions, embeds
- **RULE-33** `document_links` derived on every compaction (replace set in the tx). Node types: `mention` (user -> `target_type='user'`, `link_kind='mention'`), `issueRef` (-> `issue`, `issue_ref`), `docLink` (-> `document`, `link`), `embed` view/dashboard (-> `view|dashboard`, `embed`), `link` marks to `https` URLs (`url`, `link`). Non-https and `javascript:` URLs are dropped at sanitisation.
- **RULE-34** Embeds are read-only and re-authorised for the viewer at render time (`views.read`/`dashboard.read`); unauthorised viewers see a placeholder "No access to this view" without name; embedded dashboards render with the viewer's S1 hidden-count behaviour. External embeds only on the allow-listed hosts (`embed.allowed_hosts`, workspace setting from R11.3, default none) inside a sandboxed iframe (`sandbox="allow-scripts allow-same-origin"` only for allow-listed, `referrerpolicy="no-referrer"`).
- **RULE-35** Mention of a user without read access to the doc: notification suppressed (the mention service checks `doc.read`); mention of a customer contact is not offered in documents.
- **RULE-36** Issue chip shows `identifier`, truncated title, status category colour; restricted -> lock chip "Restricted issue"; deleted issue -> struck-through id.

### 7.6 Templates, export, misc
- **RULE-37** Template apply (server-side): placeholders `{{date}}` (workspace timezone, ISO date), `{{author}}`, `{{cycle.name}}`, `{{project.name}}`, `{{team.name}}`, unknown placeholders left verbatim; replacement happens on the JSON text nodes before `Compactor.Seed`; creates `document_versions` row `reason='template_apply'`. System templates (`is_system`) are read-only copies; edits clone into a workspace template.
- **RULE-38** Export: Markdown via ADR-007 serializer; HTML sanitised; JSON = ADR-007 doc. Subtree export is a zip: `/<tree path>/<title>.md`, `assets/` (referenced files by `file_id` re-hosted names), `comments.json` when `include_comments`, `versions/` when `include_versions`; only documents readable by the requester; restricted issue chips exported as `[Restricted issue]`; limit 5 000 docs / 500 MB, else `422 docs.error.export_too_large` and the job suggests splitting.
- **RULE-39** Soft-deleted documents are excluded from search, sync and backlinks; hard purge also removes S3 assets only if no other reference (files service).
- **RULE-40** Rate limits and cost per section 4.1; API clients using `PUT /content` in yjs mode are throttled to 1/min/doc.

### 7.7 Availability, gating and limits (Nov 19)
- **RULE-41 Effective mode.** `docs.EffectiveMode(ws, doc)` returns `yjs` only when ALL hold: (a) infra: the instance advertises `collab.transport` != `none` (`features.collab` is `apigw` or `container`, F27 6.11); (b) entitlement `docs.collab` effective for the workspace (plan Enterprise, or active add-on `docs_collab`, or licence feature, or override); (c) setting `docs.collab.enabled=true` at the document's scope (team override beats workspace for team and project documents; workspace-scope documents use the workspace value); (d) `docs.collab.mode='yjs'`; (e) the instance-level override of `docs.collab.enabled` (kill switch, 03) is not false (the old coupling to `realtime.instance_push_enabled` is removed). Otherwise `lock`. The result is a pure function over cached settings (30-60 s) and is what `GET /v1/documents/{id}` returns as `mode`.
| infra | entitlement | `docs.collab.enabled` | `mode` | effective |
|---|---|---|---|---|
| off | any | any | any | `lock`, `collab_unavailable` hint only for admins |
| on | no | any | any | `lock` (admin toggle refused, `402 entitlement_required`, `feature=docs.collab`, `addon_available`) |
| on | yes | false (default) | any | `lock` |
| on | yes | true | `lock` | `lock` (rollback) |
| on | yes | true | `yjs` | `yjs` |
- **RULE-42 No socket when unavailable.** If (a) fails the config (`GET /v1/version` `transports.collab='none'`) makes the client skip `POST /collab-ticket` and never open a WebSocket; the endpoint answers `409 collab_unavailable_infra`. `$connect` costs, connection rows and Lambda invocations are zero in this state. No code path in F12 may call a WebSocket endpoint for notifications or presence (those use sync/poll, F17).
- **RULE-43 Entitlement and add-on lifecycle.** A workspace admin who lacks the entitlement sees the switch disabled with the text `docs.collab.not_entitled` (and, when `addon_available`, `docs.collab.ask_superadmin`); the instance superadmin enables the add-on in the console (F25 7.12, audited). Add-on expiry or downgrade: the stored setting value is kept, the effective mode becomes `lock`, and the 12.10 disable path runs within 5 minutes (final snapshot, no edit lost). Re-enabling re-seeds from `content_json`.
- **RULE-44 Editor cap.** Effective cap = `min(docs.collab.max_editors_per_room, docs.collab.instance_max_editors)`. Write rules: a workspace admin (`workspace.settings.edit`) may set 2..20; only the instance superadmin (`instance.settings.manage`, console "Collaboration limits") may set a workspace value from 21 up to the instance cap; only the superadmin may change the instance cap (default 25 = the load-tested limit, S-1..S-11 and P1/P2 ran at 25). Values above 25 require ticking "I understand this has not been load-tested at this size" (`docs.limits.retest_warning`), are audited with the reason, and the console shows the warning permanently next to the value. Lowering the cap applies to new admissions; existing rooms keep their members until empty (as RULE-12). Viewers beyond the cap join read-only (`docs.room_full_viewer`) and may use `Request edit access` (RULE-13).
- **RULE-45 Cost counters.** `collab.apigw.messages` and `collab.editor_seconds` are emitted per workspace so the add-on price can be checked against usage (F25 7.12); the dashboard shows the projected cost with the 10.7 formula.
- **RULE-46 Connection race (S2, mandatory).** A `PostToConnection` 410 for a connection row younger than **5 s** (`now() - connected_at < 5 s`) must NOT delete the row (API Gateway may not consider the id postable for a few milliseconds after `$connect`). Only the sweeper (rows with `last_seen_at < now()-90 s`) and `$disconnect` remove such rows. Implementation: `ConnStore.RemoveIfOlder(id, 5s)` in `internal/collab/store_pg/conns.go`. Without this fix 3 of 12 local runs left a client "ready" but silently deaf.
- **RULE-47 Failed connect.** The client treats a missing `ready` (first frame after `sync`) or a missing `sync_state done` within **8 s** as a failed connect: close, back off per RULE-18, reconnect; after 3 failures it falls back to read-only with `docs.banner.collab_down`.
- **RULE-48 Frame size.** Every outgoing JSON frame is < 32 KB (API Gateway cap, not enforced by Floci): updates are chunked at 18 KB raw (`c`), `sync_state` frames at 24 KB raw, `presence` lists at 200 peers per frame. A frame over the cap is a server bug (`collab.frame_oversize` metric, alarm).
- **RULE-49 Awareness reduction.** Awareness is relayed only on change, throttled to `awareness_ms` (250 when editors <= 5, 500 <= 10, 1000 above). **Viewer cursors are not sent and not relayed when the room has more than 10 editors**; viewers still receive editor cursors and presence. Awareness was 37% of inbound frames in S2 P2, so this is the cheapest cost lever.
- **RULE-50 Batching.** `core.Append` coalesces frames of the same room that arrive within **20 ms** into one transaction (container transport: in-process timer per room; Lambda transport: only frames of the same invocation, since invocations do not share memory). The client keeps its 250 ms `Y.mergeUpdates` window. S2 measured about 80 `doc_updates` rows/s at P3 with 20 ms batching.
- **RULE-51 Thresholds by transport.** S-4 offline-merge convergence: **V1 <= 8 s**, **V2 <= 5 s** (S2 measured 3.6-6 s locally on V1 because `sync_state` chunks are posted in batches). Reduce V1 per-post cost by merging `sync_state` chunks up to the 24 KB bound.
- **RULE-52 Transport choice.** `features.collab=apigw` (V1, default when collab is on) up to about 1,500 editor-hours per month per instance; `container` (V2, Fargate behind an ALB, about USD 51 per month fixed, **unverified**) above it or when more than about 7 full-time editors are expected. The protocol is identical, the switch is a deploy.

---

## 8. Backend design

### 8.1 Package layout (one handler per file, <= ~80 lines)

```
internal/docs/
  handler_list.go handler_get.go handler_create.go handler_patch.go handler_delete.go handler_restore.go
  handler_tree.go handler_content_put.go handler_ydoc.go handler_collab_ticket.go handler_edit_lock.go
  handler_lock.go handler_versions_list.go handler_version_get.go handler_version_diff.go
  handler_version_restore.go handler_version_save.go handler_comments_list.go handler_comment_create.go
  handler_comment_update.go handler_comment_delete.go handler_comment_resolve.go handler_links.go
  handler_share_links.go handler_export.go handler_templates_*.go
  service_create.go service_move.go service_delete.go service_versions.go service_diff.go service_comments.go
  service_templates.go service_links.go service_export.go service_locks.go service_ticket.go
  repo_documents.go repo_tree.go repo_versions.go repo_comments.go repo_templates.go repo_links.go
  diff/ (blocks.go words.go)  export/ (markdown.go html.go zip.go)  richtext/ (validate.go text.go)  tickets/ (hmac.go)
  consumers/ (revoke.go scope_deleted.go)  jobs/ (compact.go sweep_rooms.go thin_versions.go export.go sweep_connections.go sweep_locks.go expire_requests.go purge_drafts.go mode_switch.go)
  collabmode/ (resolver.go gate.go limits.go advertise.go)   // EffectiveMode, entitlement/add-on gate, editor-cap rules (RULE-41..44)
  locks/ (state.go fence.go ttl.go request.go handover.go takeover.go idle.go)   // single-editor lock (section 12)
  drafts/ (save.go get.go discard.go expire.go)  merge3/ (blocks.go hunks.go apply.go)  modeswitch/ (enable.go disable.go handover.go snapshot_final.go)
internal/collab/
  core/ (room.go join.go apply.go awareness.go limits.go frames.go chunks.go)   // transport-agnostic
  store_pg/ (conns.go updates.go rooms.go)  store_ddb/ (reserved)
  transport/ (apigw.go node.go)
  compactor/ (client.go lambda.go http.go)
cmd/collab/            // Lambda handler: $connect $disconnect sync update awareness ping
cmd/collab-server/     // container-mode server (same core, node transport)
workers/doc-compactor/ // Node 20: src/{compact.ts,seed.ts,restore.ts,render.ts,schema.ts,db.ts,handler.ts}
```

### 8.2 `collab` Lambda on API Gateway WebSocket

**Gating (Nov 19, F27 6.11): this whole subsection exists only when CDK context `features.collab=apigw`.** With the default `off` no WebSocket API, no `collab` Lambda, no log group, no alarm and no IAM `ManageConnections` is synthesised, and the api never writes `collab_connections`. Realtime push (F17) uses its own API (`features.push`, construct `push-ws-api.ts`) and does not share routes, stage or Lambda with this one.

Infra (CDK construct `CollabApi`, file `deploy/cdk/lib/constructs/collab-ws-api.ts`, F27-I15): `AWS::ApiGatewayV2::Api` protocol `WEBSOCKET`, route selection `$request.body.t`; routes `$connect`, `$disconnect`, `sync`, `update`, `awareness`, `ping`, `$default` (returns `error 4400`), all integrated with one Lambda `collab` (Go, `provided.al2023`, arm64, 512 MB, timeout 10 s, reserved concurrency `collab_max_concurrency` default 50, VPC like `api`). Stage `prod` throttling: default 2000 rps/500 burst, route `update` 1000 rps. Access logs omit the query string (ticket). Custom domain `collab.<host>` (or path `/collab/{docId}` mapped through the same host with API mapping; the doc id in the path is informational, the ticket carries the authoritative doc id; a mismatch rejects).

Handler pseudocode (all state in Postgres; no in-memory state is relied upon):

```go
func onConnect(ctx, ev) Response {
    t := tickets.Verify(ev.QueryString["ticket"])          // HMAC kid, exp<=30s, doc, user, ws, can_edit, name, color, jti
    if err != nil || pathDocID != t.DocID { return 401 }
    return db.TxAs(ctx, t.Workspace, t.User, func(tx) {
        if !used.InsertJTI(tx, t.JTI, t.Exp) { return 401 }                     // R-F12-3
        ok := authz.Can(ctx, "doc.read", scopeOf(doc))                          // fresh check, not trusted from ticket alone
        canEdit := t.CanEdit && authz.Can(ctx, "doc.edit", ...) && doc.collab_state != "locked"
        adm, err := conns.Admit(tx, AdmitInput{ConnID: ev.ConnectionID, Endpoint: ev.ManagementURL(), Doc: t.DocID,
              WantEdit: canEdit, MaxEditors: collabmode.EffectiveCap(ws, doc), MaxViewers: set("docs.collab.max_viewers"), ...})
        if errors.Is(err, ErrRoomFull) { return 429 }
        return 200                                                              // 'ready' is posted by the first $default-free step below
    })
}
```
API Gateway does not allow posting to the connection inside `$connect`, so `ready` and the initial `presence` are sent on the client's first `sync` frame (the client sends `sync` right after `open`; ordering guaranteed). `onDisconnect` removes the row (`ConnStore.Remove`), decrements counts, broadcasts `presence`. `$disconnect` is best effort: a sweeper job (every minute) deletes rows with `last_seen_at < now()-90 s` (RULE in 13.9) and posts presence.

```go
func onUpdate(ctx, ev) {
    c := conns.Get(ev.ConnectionID)                       // 1 indexed PK read: ws, doc, user, can_edit
    if !c.CanEdit { return reply(error 4403) }
    f := parse(ev.Body); b := base64.Decode(f.D)
    if f.C != nil { b, done = chunks.Add(tx, c.Doc, f.C, b); if !done { return ack-less 200 } }
    if len(b) > 256<<10 || docBytes+len(b) > 5<<20 { return error 4413 }
    first, last := updates.Append(ctx, c.Doc, []NewUpdate{{b, c.ID, c.User}})   // 1 tx: UPDATE documents..RETURNING + INSERT
    transport.Post(c, ack{f.ID, last})
    for _, p := range conns.Peers(ctx, c.Doc, c.ID) { go post(p, update{seq:last, d:f.D, u:c.ID}) } // errgroup, 16 parallel, ErrGone -> Remove
    if last-snapshotSeq(c.Doc) >= 200 { jobs.Enqueue("doc.compact", {doc}, DedupeKey: doc) }
    touchRoom(c.Doc)                                      // UPDATE doc_rooms ... WHERE last_activity_at < now()-10s
}
```
`awareness`: PK read of connection (cached 2 s in memory), `Peers` cached 1 s per doc in memory, relay only; per-connection rate limit through an in-memory token bucket (best effort) plus the API Gateway route throttle; viewer cursor frames are dropped when the room has more than 10 editors (RULE-49, cost control).
`ping`: `Touch` (UPDATE `last_seen_at`; returns `permCheckDue` when `perm_checked_at < now()-5 min`) then `authz.Can`; on failure `Close(4403)`. Fan-out: a 410 `GoneException` removes the row only when `connected_at` is older than 5 s (RULE-46); the handler never blocks the ack on peers that are slow (errgroup, 16 parallel, 2 s budget).

SQL (hot):
```sql
-- admission (inside tx; relies on doc_rooms PK)
INSERT INTO doc_rooms (document_id, workspace_id, max_editors) VALUES ($1,$2,$3)
  ON CONFLICT (document_id) DO NOTHING;
SELECT editor_count, connection_count FROM doc_rooms WHERE document_id=$1 FOR UPDATE;
-- decide role in Go, then
INSERT INTO collab_connections (connection_id, workspace_id, document_id, user_id, member_type, can_edit, display_name, color, endpoint, expires_at)
VALUES (...);
UPDATE doc_rooms SET connection_count = connection_count + 1,
       editor_count = editor_count + $4::int, last_activity_at = now(), state = 'open' WHERE document_id = $1;

-- append (gapless seq)
WITH s AS (UPDATE documents SET last_seq = last_seq + $2, last_edited_by_id = $3, last_edited_at = now(), collab_state = 'active'
           WHERE workspace_id = $4 AND id = $1 AND deleted_at IS NULL AND collab_state <> 'locked'
           RETURNING last_seq)
INSERT INTO doc_updates (id, created_at, workspace_id, document_id, seq, update, client_id, user_id, origin, size_bytes)
SELECT unnest($5::uuid[]), now(), $4, $1, (SELECT last_seq FROM s) - $2 + g, unnest($6::bytea[]), $7, $3, 'client', unnest($8::int[])
FROM generate_series(1, $2) g;     -- implemented with pgx.Batch; zero rows from s => ErrLocked

-- fan-out list
SELECT connection_id, endpoint FROM collab_connections WHERE workspace_id=$1 AND document_id=$2 AND connection_id <> $3;

-- join/replay (REST ydoc and WS sync)
SELECT seq, update FROM doc_updates WHERE workspace_id=$1 AND document_id=$2 AND seq > $3 ORDER BY seq LIMIT $4;

-- idle sweeper claim (planning.claim_idle_rooms, SECURITY DEFINER for draqen_system; FOR UPDATE SKIP LOCKED)
SELECT document_id, workspace_id FROM doc_rooms
 WHERE connection_count = 0 AND state IN ('open','idle') AND last_activity_at < now() - make_interval(secs => $1)
 ORDER BY last_activity_at LIMIT 50 FOR UPDATE SKIP LOCKED;
```
Transaction boundaries: connect (1 tx), update (1 tx for allocate+insert; room touch outside), disconnect (1 tx), compaction (worker tx), restore (tx in api: version row + update append), PATCH/delete (tx with outbox + `planning_events`).

Postgres write pressure estimate: typical profile (section 10.3) <= ~10 tx/s per active room; `DB_MODE` for `collab` should be `rds-proxy` beyond 20 concurrent active rooms (D-plan-2 trigger: > ~200 connection writes/s -> DynamoDB `ConnStore` adapter, no schema change in documents).

**Relation to the realtime transport (revised Nov 19, F27 6.11).** The collab WebSocket (`collab` Lambda, routes in 8.2) is a **separate channel for doc rooms only and is optional**: it exists only with `features.collab` != `off`. It is **not** an F17 push channel and does **not** depend on F17: the push transport (`features.push`) has its own WebSocket API, Lambda and connection table and works (or not) independently, so a deployment can run push without collab, collab without push, both or neither. The earlier coupling (collab shut off by `realtime.instance_push_enabled=false`, close `4503`) is **removed**: the collab kill switch is `docs.collab.enabled` (workspace, team, instance override) only. `realtime.max_connections_per_user` does not count collab sockets (own per-document limits). Documents never lose edits when collab is unavailable: the lock mode edits the last saved snapshot (section 12).

### 8.3 Compactor (Node, D-plan-1 option a)

`workers/doc-compactor` is a Lambda (container image, Node 20, 1024 MB, 120 s) invoked by `worker-jobs` (job `doc.compact`) or synchronously by `api` (`fresh=true`, named version, restore, seed) via `lambda.Invoke`. Same code runs as a small HTTP service in container mode.

Algorithm `compact(workspaceId, documentId, uptoSeq?)`:
1. `app.set_context`; acquire lease (`UPDATE doc_rooms SET lease_owner=$me, lease_until=now()+60s, state='compacting' WHERE lease_until IS NULL OR lease_until < now()`; if no room row, insert one).
2. Load newest `doc_snapshots` row + `doc_updates WHERE seq > snapshot.seq AND seq <= upto` ordered by seq (stream in 2 MB batches).
3. `Y.applyUpdate` all into a `Y.Doc`; `state = Y.encodeStateAsUpdate(doc)`, `sv = Y.encodeStateVector(doc)`.
4. `pm = yXmlFragmentToProsemirrorJSON(doc.getXmlFragment('default'))`; validate/sanitise against the ADR-007 schema (shared package `@draqen/editor-schema`, same node specs as the UI), compute `text`, `word_count`, links (`document_links`), mentions set, issue refs.
5. In one tx: insert `doc_snapshots(document_id, seq=upto, state, state_vector)`, keep newest 2; `UPDATE documents SET content_json, content_text, content_seq=upto, snapshot_seq=upto, word_count, collab_state=CASE WHEN room active THEN 'active' ELSE 'idle' END, updated_at=now()`; replace `document_links`; `mentions.Replace` via outbox command (Go consumer `docs.consumers.apply_mentions`) or direct SQL on `mentions` (02) in tx; maybe insert `document_versions` (RULE-26); outbox `document.content_saved` (debounced 60 s through `jobs` dedupe, else suppressed) and `planning_events`.
6. Release lease; delete `doc_updates` with `seq <= snapshot_seq` older than 24 h (rolling, separate statement).
7. Result `{seq, content_seq, size, sanitized: n}`.
`seed`: build a `Y.Doc` from `prosemirrorJSONToYXmlFragment` (or markdown via TipTap markdown parser), emit the state as one `doc_updates` row `origin in ('template','import')`. `restore`: apply the version's JSON replacing the fragment in a `Y.Doc` loaded from current state; emit the **delta update** (`encodeStateAsUpdate(newDoc, svBefore)`) as `origin='restore'`.
Failure modes: lock lost -> abort without writes; schema error -> still snapshot state (store) but `content_json` keeps the previous value and `doc.compact_failed` metric alarms; jobs retried with backoff 3x then DLQ.

### 8.4 Container mode (`cmd/collab-server`, `features.collab=container`)
Deployed on AWS only with `features.collab=container` (Fargate service behind an ALB WebSocket target group, F27-I46; standing cost about USD 51 per month for 2 x 0.5 vCPU / 1 GB plus ALB, **unverified**; break-even against V1 about 1,500 editor-hours per month). In `docker-compose.yml` the `collab` service sits behind the compose profile `collab` (off by default). Per-room 20 ms batching (RULE-50) and the 410 grace do not apply to the in-memory registry, which is authoritative (S2: V2 has no connection race).
Same `core` with `transport/node.go`: WebSocket server (`github.com/coder/websocket`), listens on `/collab/{docId}`, in-memory room maps per node (connection list, awareness relay stays in memory, no DB write for awareness). Multi-node: each accepted update is appended to `doc_updates` (same tx as Lambda mode) then `NOTIFY collab_<hash(docId)%64>, '<docId>:<seq>:<nodeId>'` (payload < 8 KB: only ids); other nodes `LISTEN` on the 64 channels, load the rows by seq (`UpdateStore.Since`) and push to their local sockets; awareness frames travel over NOTIFY only when <= 7 KB (otherwise dropped, cosmetic). `collab_connections` rows are still written (`endpoint='node:<uuid>'`) so room limits, presence and revoke work identically; sweeper treats `node:` rows by node heartbeat. Real WS close codes are used. Single binary also serves the `ydoc` and ticket verification (shared HMAC key). Docker compose entry `collab` for `dq dev`; Floci WebSocket gaps are covered by running this server in CI (spike criterion S-7).

### 8.5 Ticket service
`POST /collab-ticket`: checks `doc.read`, `documents` entitlement, `docs.collab.enabled`, `docs.collab.mode='yjs'`, doc not deleted; issues `base64url(json{v:1,kid,ws,doc,user,member_type,can_edit,name,color,jti,exp=now+30s}) + "." + base64url(HMAC-SHA256(key[kid], payload))`. Key from SSM `/draqen/<env>/collab_ticket_key` (two keys active during rotation). Colour = stable hash(user_id) into 12 accessible colours.

### 8.6 Jobs and schedulers
| Job kind (04 registry) | Trigger | Work |
|---|---|---|
| `doc.compact` | after 200 updates/1 MB, room idle, on demand | calls compactor, dedupe key = document id |
| `doc.sweep_rooms` | EventBridge Scheduler 1/min -> `scheduler` | claim idle rooms (RULE-14), delete stale connections (`last_seen_at < now()-90 s`), purge expired `collab_tickets_used` rows by calling the SECURITY DEFINER function `doc.purge_expired_collab_tickets()` (executed as `draqen_system`, no table DELETE grant; B61-COLLAB2) and expired `collab_chunks`, reconcile counts |
| `doc.thin_versions` | daily | RULE-26 |
| `doc.export` | `export_job.requested` kind documents | zip build to S3 |
| `doc.purge_updates` | daily | drop `doc_updates` partitions older than all snapshots + 24 h (partition manager entry, `docs.updates` retention) |

### 8.7 Diff algorithm (Go, `internal/docs/diff`)
```
blocksA, blocksB := topLevel(a), topLevel(b)           // ProseMirror doc.content
hashA[i] = sha1(canonicalJSON(blocksA[i]))
ops := lcs(hashA, hashB)                                // O(n*m) bounded; n,m <= 5000 -> use Myers
for each run of (delete..., insert...) of equal length k: pair them as replace and run
    words diff on node.textContent (split on \b) when both are textblocks; else keep node_a/node_b
return blocks[] with op equal|insert|delete|replace, stats
```

---

## 9. UI design

Feature folder `src/features/docs/`; shared editor `src/shared/editor/` (owned by F4/this unit jointly, see 9.6).

### 9.1 Routes and layout
| Route | Screen |
|---|---|
| `/docs` | workspace Docs home: tree + recent + "New doc" (templates) |
| `/docs/:docId` | document page (scope-agnostic canonical URL; redirects/links keep working after moves) |
| `/projects/:slug/documents`, `/projects/:slug/documents/:docId` | project Documents tab (tree left, doc right) |
| `/teams/:key/documents`, `/teams/:key/documents/:docId` | team Documents tab |
| `/docs/:docId/history` (drawer, `?v=N&against=M`) | version history + diff |
| `/docs/trash` | trash (30 days), restore |

Sidebar section "Docs" (shell nav, `ui/shell.md`): workspace roots + team/project groups (collapsible, lazy children, virtualised), drag to reorder/move, "+" per node.

### 9.2 Components (props and states)

| Component | Props | States |
|---|---|---|
| `DocTree` | `scope: {type,id?}`, `selectedId`, `density` | loading skeleton (first ever load only), empty ("No documents yet" + create + template), error (retry), forbidden (hidden section), offline (cached tree, create queued), virtualised rows (row 28 px) with roving tabindex, DnD with pointer capture and keyboard alternative (`Alt+Up/Down`, `Alt+Shift+Up/Down`, `Shift+M` move) |
| `DocPage` | `docId` | opens from cache < 100 ms; states: loading (metadata from sync store, content from IndexedDB Yjs), live, read-only (viewer / locked / limit / lock-mode non-holder), paused (client idle), offline (banner "Offline, changes will sync"), deleted (4410), forbidden (404 look-alike for no access, 403 text for `doc.read` revoked mid-session), error |
| `DocHeader` | `doc`, `peers`, `connState` | breadcrumbs (≤8, collapse middle), editable title (autosave via PATCH, `expected_version`), icon picker, presence avatars (max 5 + "+N", colours match cursors), share/export/history/lock menu, connection dot (green live, amber reconnecting, grey paused/read-only) |
| `DocEditor` | `docId`, `mode: yjs|lock|readonly`, `ydoc` | wraps `<dq-editor profile="doc">` with `Collaboration` + `CollaborationCursor` extensions, comment anchors decoration, slash menu, mentions, issue chips, embeds |
| `PresenceCursors` | `awareness` | name flags fade after 2 s idle, colours AA-contrast against editor background, hidden when `prefers-reduced-motion` only affects animation, not cursors |
| `CommentsPanel` | `docId`, `filter: open|resolved|all` | virtualised threads, composer (same rich editor profile `comment`), resolve, reply, orphan state, jump to anchor (`J/K` next/prev thread), empty/err/forbidden |
| `InlineCommentPopover` | selection | trigger `Shift+Q` or floating "Comment" button; creates comment with anchor, optimistic |
| `HistoryDrawer` | `docId` | list (keyset), version row (time, authors, label), selecting shows `DiffView` side by side or inline toggle (`D`), actions Restore (confirm dialog, needs `doc.history.restore`), Name this version, loading/empty/error |
| `DiffView` | `diff` | block ops colour-coded plus markers (not colour alone: +/- icons, `aria-label`), collapsed equal runs ("12 unchanged blocks") |
| `TemplatePicker` | `scope` | grid of system + workspace templates, preview, search, "Blank" first; `doc.template.manage` shows "Manage templates" |
| `BacklinksPanel` | `docId` | lists documents/issues linking here; restricted rows omitted |
| `ExportMenu` | `docId` | Markdown/HTML/JSON/"Print to PDF" (browser print stylesheet), subtree zip (async toast + inbox notice) |
| `RoomBanner` | `reason` | `room_full_viewer`, `locked`, `collab_down`, `lock_held_by`, `request_pending`, `takeover_ready`, `lost`, `handover_pending`, `switching`, `paused`, `offline` with actions (lock states in 12.3) |
| `LockStatusChip`, `RequestEditDialog`, `IncomingRequestBar`, `TakeoverDialog` | `lockState` | lock-mode controls of 12.3 and 12.4; `IncomingRequestBar` is non-modal; `TakeoverDialog` is `role="alertdialog"` |
| `DraftRecoveryBar`, `MergeDialog` | `draft`, `hunks` | 12.5 and 12.6; keyboard operable, +/- text markers |
| `CollabSettingsPanel` | `scope` | enable switch (disabled without entitlement), max editors, effective value and source, mode-switch confirmation and progress (U38) |
| `TrashList` | | restore, delete forever disabled (retention job only) |

### 9.3 Sync store entities, local indexes, mutations
- **Synced (ADR-012, metadata only)**: `document` {id, scope_type, team_id, project_id, cycle_id, customer_id, parent_id, title, icon, sort_key, version, is_folder, collab_state, last_edited_by_id, last_edited_at, word_count, children_count?, deleted_at}; `doc_template`; `document_comment` loaded per open document (server list then sync deltas, entity registered with lazy scope). Content (Yjs) is **not** in the sync store: stored in IndexedDB database `draqen:<ws>:<user>:ydoc` (y-indexeddb per doc) with LRU of 50 docs / 50 MB, wiped on sign-out. Partial sync: only documents in scopes the user can read; access revoke -> `access_revoked` tombstone purges the doc and its Yjs cache.
- **Local indexes**: `docsByParent[parentId] -> sorted ids`, `docsByScope[type:id]`, title prefix index for command menu (`d` prefix), recents (existing `recent_items`).
- **Mutations** (queued, optimistic, `Idempotency-Key`, rollback with toast + Undo where relevant): `createDocument` (client UUIDv7, appears in tree immediately, editor opens; content updates buffer in IndexedDB until the server row exists), `renameDocument` (debounced 500 ms), `moveDocument` (computes fractional `sort_key` locally, sends `before_id/after_id`; 409 -> reapply on fresh tree), `deleteDocument` (undo toast 8 s, `Mod+Z` calls restore), `createComment/resolve` (optimistic), `restoreVersion` (not optimistic; spinner on button, editor receives the Yjs update).
- **Server fallbacks**: older/other-scope docs via `GET /v1/documents`, `GET /v1/documents/tree`; search via `GET /v1/search` (documents) and command menu `d`.

### 9.4 Collaboration client (`src/features/docs/collab/`)
`CollabProvider` (our provider, not y-websocket): steps (1) load local Yjs from IndexedDB, (2) `GET /ydoc?since=<localSeq>` (gzip binary) and apply, (3) `POST collab-ticket`, open WS, send `sync{since:upto}` (4) edit loop: local updates are merged every 200 ms (`Y.mergeUpdates`), appended to the persisted outbox, sent as `update{id}`, removed on `ack`; (5) heartbeats/idle/permission/backoff per RULES 15, 18-20; (6) awareness via `y-protocols/awareness` throttled to `awareness_ms` from `ready`. Works identically against the container server. Off-main-thread: the Yjs doc lives on the main thread (ProseMirror requires it); `mergeUpdates`, base64 and gzip run in a dedicated worker `collab.worker.ts` (long task budget 50 ms). Reduced-motion: cursor flags no fade. Visibility: hidden tab for 60 s lowers awareness to 0 and pauses after `client_idle_s`.

### 9.5 Mode switch
`DocEditor` takes `mode` from the server (`GET /v1/documents/{id}` field `mode`, RULE-41): `lock` (default, section 12: `LockSession`, state machine 12.3) or `yjs` (`CollabProvider`, 9.4). The mode of an open document can change under the user (setting flipped, entitlement lapsed, add-on expiry): the client receives `mode_changing` through the sync delta of the `document` entity (and the lock heartbeat answer) and runs the hand-over of 12.10 without a reload prompt unless the user has unsaved changes. `mode='readonly'` is the degraded state of RULE-25.

### 9.6 Editor parity with the issue editor (hard rule)
- One extension registry `src/shared/editor/extensions.ts` exporting `buildExtensions(profile: 'issue'|'comment'|'doc'): Extension[]` and the ADR-007 schema JSON. **Base set shared by all profiles**: paragraph, heading 1-3, bullet/ordered lists, checklist (task list), blockquote, code block (lowlight, lazy), inline code, link (https only), mention (user/group), issue link chips, image (file_id), table, horizontal rule, emoji, strike/bold/italic/underline/highlight, slash menu (`/`), markdown input rules, paste handling (HTML sanitised, images upload via files presign), drag handle, placeholder.
- `doc` profile adds: `Collaboration` + `CollaborationCursor` (y-prosemirror `ySyncPlugin`, `yCursorPlugin`, `yUndoPlugin` replacing history), `docLink` node, `embed` node (views/dashboards/allow-listed URL), `callout`, `commentAnchor` decoration plugin, table of contents outline (side panel, no node), block `/` items for templates snippets. `issue` and `comment` profiles omit them. CI parity test: for each shared node a golden JSON fixture round-trips through both profiles; adding a node to the base set without a fixture fails CI.
- Schema is the ADR-007 v1 whitelist; the compactor imports the same package `@draqen/editor-schema` (single source for UI, Node worker, Go validator generated tables).
- Shortcuts inside editor per `08-keyboard-shortcuts.md` Editor section: Markdown shortcuts, `Mod+K` link, `Mod+Enter` toggle checklist item, `/` slash menu, `Shift+Q` inline comment, `Mod+Z`/`Mod+Shift+Z` undo/redo (Yjs undo manager scoped to local user's changes).

### 9.7 Keyboard shortcuts (08)
Reused: `Mod+K` command menu with `d` prefix for documents (data model), `Shift+Q`, `Mod+Z`, `Alt+Up/Down` reorder, `Shift+M` move, `Mod+I` toggle details/comments panel, `Shift+F` favourite, `Esc` close drawer. New (request R-F12-10, listed in `shortcuts.json`): `G E` go to Docs, `Mod+Shift+Space H` history, `Mod+Shift+Space V` save named version, `C` in Docs tree = new document (scoped, does not conflict: `C` create issue is global but the tree focus overrides, shown in help), `N` next comment thread / `Shift+N` previous (in comments panel). Editor keys never fire while the editor is focused unless marked "works in editor".

### 9.8 i18n keys (`docs.*`, ADR-009; English text lives in the language pack)
`docs.title`, `docs.untitled`, `docs.new`, `docs.new_folder`, `docs.from_template`, `docs.blank`, `docs.tree.empty`, `docs.tree.move_here`, `docs.rename`, `docs.delete.confirm`, `docs.delete.undo`, `docs.restore`, `docs.trash.title`, `docs.trash.empty`, `docs.presence.n_editing`, `docs.banner.collab_down`, `docs.banner.locked`, `docs.banner.paused`, `docs.banner.offline`, `docs.banner.lock_held_by`, `docs.banner.take_over`, `docs.room_full_viewer`, `docs.request_edit`, `docs.history.title`, `docs.history.restore`, `docs.history.restore_confirm`, `docs.history.name_version`, `docs.history.before_restore`, `docs.diff.added`, `docs.diff.removed`, `docs.diff.changed`, `docs.diff.unchanged_n`, `docs.comments.title`, `docs.comments.add`, `docs.comments.resolve`, `docs.comments.reopen`, `docs.comments.orphaned`, `docs.comments.reanchor`, `docs.comments.empty`, `docs.link.restricted_issue`, `docs.embed.no_access`, `docs.embed.blocked_host`, `docs.backlinks.title`, `docs.export.markdown|html|json|pdf|zip`, `docs.export.queued`, `docs.share.title`, `docs.share.copy`, `docs.share.expires`, `docs.lock.reason`, `docs.offline_lost.title`, `docs.offline_lost.copy_markdown`, and `docs.lock.*`, `docs.draft.*`, `docs.merge.*`, `docs.collab.*`, `docs.limits.retest_warning` (full list in 12.11), and `docs.error.*`: `depth_exceeded`, `cycle_in_tree`, `cycle_review_exists`, `customer_share_forbidden`, `doc_too_large`, `room_full`, `locked`, `diff_too_large`, `reply_depth`, `thread_resolved`, `export_too_large`, `entitlement_required`, `collab_unavailable`.

### 9.9 Accessibility, responsive, smoothness, Shadow DOM
- Editor is a labelled `role="textbox" aria-multiline="true"` (ProseMirror); toolbar roving tabindex; slash menu is a combobox with `aria-activedescendant`; presence avatars have names (`aria-label`), cursors are visual only but peer join/leave announced politely (`aria-live="polite"`, throttled to 1 per 5 s, "Maria joined"); diff uses +/- markers and text labels not colour only; tree is `role="tree"` with `aria-expanded`, `aria-level`, keyboard type-ahead; contrast AA for all 12 presence colours on light and dark.
- Responsive: <= 768 px: tree becomes a drawer, comments panel a bottom sheet, editor full width; editing on mobile allowed (touch selection), cursor flags small; history/diff inline mode only; the PWA offline queue (`ui/responsive-pwa.md`) applies.
- Smoothness (ADR-012): doc opens from IndexedDB Yjs < 100 ms with no spinner; skeleton only on the first-ever open; tree DnD uses transform only; panels 150 ms ease-out; remote cursor movement animates transform 100 ms (disabled with reduced motion); editor extras (`lowlight`, table, embed, collab) are lazy chunks loaded on first doc open and prefetched on tree hover/idle; first-load JS of the module stays within the shell budget (150 KB), the editor chunk budget 220 KB gzip, collab+Yjs chunk 60 KB gzip; no layout thrash on remote updates (ProseMirror decorations only).
- Shadow DOM: ProseMirror selection API uses `getSelection` limitations inside shadow roots: use `shadowRoot.getSelection()` where available (Chromium) and the `selectionchange`/`beforeinput` polyfill from the editor wrapper (F4) on Firefox/Safari; clipboard/paste events read from `composedPath()`; the cursor overlay is positioned within the same shadow root; the Web Worker and IndexedDB names are namespaced `draqen:` and never touch host storage.

---

## 10. Wave 0 spike plan (decision gate for Yjs vs lock)

### 10.1 Goal, owner, timebox
Prove that API Gateway WebSocket + Go Lambda + Postgres (UNLOGGED connection store) + Node compactor supports 25 concurrent editors per document within the realtime budget and a tolerable cost, **before** any unit marked `Y` below starts. Timebox 6 working days, 1-2 sessions/engineers, unit `F12-U00`. Output: `docs/spikes/F12-collab-spike-report.md` (numbers, decision) and reusable code (`internal/collab/core`, `cmd/collab`, `workers/doc-compactor`, load tool `tools/collab-load`).

### 10.2 Spike build
1. Minimal collab Lambda (connect, disconnect, sync, update, awareness, ping) per 8.2, HMAC ticket, Postgres tables from 04 (13.6-13.9) in a dev RDS (also Neon for `neon` mode check).
2. Node compactor per 8.3.
3. Load tool `tools/collab-load` (Node, `ws` + real `yjs`/`y-prosemirror` headless): simulates N editors typing realistic text, cursor moves, reconnects, offline periods; records end-to-end latency by embedding a send timestamp in a text marker and observing it at peers via Yjs observe.
4. Real browser smoke (Playwright, 3 pages, TipTap) for correctness of cursor and undo.
5. Floci check: does Floci's API Gateway v2 support WebSocket APIs and `postToConnection`? If not, record it and rely on `cmd/collab-server` locally (criterion S-7).

### 10.3 Load profiles
| Profile | Rooms | Editors/room | Behaviour |
|---|---|---|---|
| P1 worst room | 1 | 25 | each types 5 chars/s for 10 min, awareness change every 1 s (stress, not typical) |
| P2 typical busy | 1 | 25 | 3 active typists (4 updates/s each after 250 ms batching), 22 idle (cursor idle), 10 min |
| P3 fleet | 10 | 5-25 (mean 8) | 20% typing duty, 30 min, 5 reconnects per room |
| P4 offline | 1 | 5 | 5 editors offline 60 s each typing 200 chars, reconnect together |
| P5 big doc | 1 | 3 | doc seeded with 5 MB Yjs state / 100k updates; join, edit, compact |

### 10.4 Success criteria (all must hold; measured in a deployed AWS dev stack unless noted)
| # | Criterion | Pass threshold |
|---|---|---|
| S-1 | Propagation latency, P2 and P3 at the instance hard cap 25 editors and at the default cap 10 (local edit to visible at peer) | p95 < 1.0 s, p99 < 2.0 s (budget `15-performance-budget` realtime < 1 s) |
| S-2 | Propagation P1 (stress) | p95 < 1.5 s, no dropped connections, no 5xx from Management API after retry |
| S-3 | Convergence after every profile | 100% of clients identical (`Y.encodeStateAsUpdate` hash equal) and every typed marker present exactly once |
| S-4 | Offline merge P4 | all clients converge after reconnect within **8 s on V1 (API Gateway + Lambda) and 5 s on V2 (container)** (S2: V1 measured 3.6-6 s locally, V2 0.7 s; threshold adjusted Nov 19), 0 lost marker strings |
| S-5 | Lambda: warm handler duration | `update` p95 < 60 ms (excl. fan-out), `$connect` p95 < 150 ms, cold start p95 < 400 ms (arm64) |
| S-6 | Postgres | p95 `Append` tx < 15 ms, CPU < 60% of a db.t4g.medium during P3, connection count within `rds` cap with `collab` concurrency limit 50 |
| S-7 | Container mode parity | `cmd/collab-server` passes the same S-1/S-3/S-4 on a single node and on two nodes (LISTEN/NOTIFY) |
| S-8 | Compaction | P5: compact < 10 s; `content_json` byte-equal to the editor's `getJSON()` of the same state; join via `ydoc` (gzip) < 3 s p95 for 5 MB state; API response under the 6 MB Lambda cap |
| S-9 | Cost model | Measured message counts at P2 and P3 give projected cost <= **USD 0.10 per active editor-hour** (APIGW messages + Lambda + compaction; Postgres excluded) and <= USD 1.50 per active 25-editor room-hour. Formula in 10.5 |
| S-10 | Security | tickets: replay, expired, wrong doc, wrong workspace, tampered signature all rejected; revoke closes a connection in < 6 s (ping interval) and < 1 s via `Revoker`; viewer cannot write |
| S-11 | Editor correctness | Playwright 3-browser test: concurrent typing, selection, undo scoped to local user, comment anchors survive remote edits, mention/issue chip nodes survive merge |

### 10.5 Cost formula (to be filled with measured counts)
API Gateway WebSocket bills USD 1.00 per million messages (32 KB metering) both directions, plus connection minutes; Lambda billed per invocation/ms. For a room with `E` connected, per second `u` accepted update frames and `a` awareness frames: messages/s = `u*(1 [in] + 1 [ack] + (E-1) [fan-out]) + a*(1 + E-1)`. Example P2: `E=25, u=12/s, a=7/s` -> 12*26 + 7*25 = 487 msg/s = 1.75 M/h = **USD 1.75/room-hour (USD 0.07/editor-hour)** before Lambda; the design levers that keep this inside S-9: client `Y.mergeUpdates` window 250 ms, awareness only on change and at `awareness_ms = 250 (E<=5) | 500 (E<=10) | 1000 (E<=25)`, viewers' cursors dropped when `E>10`, client idle disconnect 5 min, and typed-text duty cycle in real usage (P3 projected << P2). **Measured counts and prices are in 10.7** (S2 report, local runs, AWS prices from memory and unverified). If S-9 fails but S-1..S-8 pass: **go to container mode on AWS** (Fargate service `collab-server` behind an ALB WebSocket target, ~USD 30-60/month for 2 tasks; protocol and clients unchanged) rather than the lock fallback.

### 10.6 Decision matrix
| Result | Decision |
|---|---|
| S-1..S-11 pass | **Go Yjs on API Gateway + Lambda** (default). Release units marked `Y`. |
| S-1..S-8, S-10, S-11 pass; S-9 fails | **Go Yjs on container collab server** (`cmd/collab-server` is the AWS production path; Lambda variant remains for small deployments); keep all units; infra unit `F12-U17` becomes Fargate. |
| S-1 or S-2 or S-3 or S-4 or S-10 fail and cannot be fixed within +3 days | **Fallback**: ship **single-editor locking, last-save-wins** (section 12). Yjs/collab units `Y` are cancelled; units `L` carry the feature. |
| S-8 fails only (compaction/size) | Reduce doc cap to 2 MB and snapshot cadence; if still failing use fallback for docs > cap only (read-only with "too large" banner) |
| S-5/S-6 fail | Add RDS Proxy / reserve concurrency / Neon pooled; re-run the affected profile once (1 day max) |

Decision recorded in `98-decisions-register.md` by the integrator (not edited here). Gate owner: product owner + F3 owner.

**Recorded outcome (S2, Nov 18, local only; confirmation on real AWS still open):** S-1..S-4, S-7 and S-10 pass in every Yjs variant locally and S-9 passes (P2 USD 0.046 per editor-hour). Row 1 applies **conditionally**: V1 is the default transport when collab is switched on, V2 is the recommended scale path above about 1,500 editor-hours per month. The lock fallback was **not triggered as a fallback**; per the Nov 19 owner decision it is now the default path (section 12) and collab is an optional, gated add-on.

### 10.7 Spike S2 results and cost tables (local runs; AWS prices from memory, UNVERIFIED)

Setup: Apple Silicon Mac, Docker via colima, Floci (digest pinned in F27 8.3a) for V1, compose for V2, load tool `tools/collab-load`; AWS prices assumed: API Gateway WebSocket USD 1.00 per million messages (32 KB metering) plus USD 0.25 per million connection-minutes (no idle fee); Lambda arm64 USD 0.20 per million requests plus USD 0.0000133334 per GB-second at 512 MB; Fargate arm64 USD 0.03238 per vCPU-hour and 0.00356 per GB-hour; ALB about USD 16.4 per month plus LCU.

**Measured numbers**
| Item | Result |
|---|---|
| Fuzz convergence | 1000 local runs, 50 live V1 (Floci), 50 live V2 one node, 50 live V2 two nodes: 0 divergences, 0 lost, 0 duplicates |
| P2 (25 editors, 3 typists, about 7.5 accepted updates/s) | 315 msg/s (matches the 10.5 formula within the typist assumption); awareness = 37% of inbound frames (6,432 of 17,256) |
| P3 (10 rooms, mean 8 editors, 20% duty) | 718 msg/s per 10 rooms, about 9 msg/s per editor; about 80 `doc_updates` rows/s with 20 ms batching |
| P1 (25 editors all typing 5 chars/s, stress) | 2,231 msg/s; fails the 1.50 per room-hour bound (not a typical case) |
| P4 offline merge | V2 0.7 s, V1 3.6-6 s (batched chunk posts) |
| X-1 (200 sockets) | V2 no regression on one local process; V1 exposed the 410 race (RULE-46), fixed: 4/4 clean runs afterwards |
| Drill: V2 node killed 4 s | 37 reconnects (1006), converged 4 ms after, 0 missing, 0 dup, DB replay hash equals client hash |
| Drill: V1 concurrency fault 8 s | converged 53 ms after, 84 client resends, 0 missing, DB replay equals client |
| Drill: flood 3,000 frames in about 70 ms | rate limit 100/s, `4429` answered, sender stays connected, new connections accepted |
| Security S10 rows | all rejections observed; Floci returns 403 for every rejected `$connect` (tests expecting 401/429 flagged as caveat), V2 returns 401 on ticket/path mismatch |

**Cost, per scenario (all frames < 32 KB, one message each; messages = client frames in plus Management API posts out)**
| Scenario | msg/s | M msg/h | APIGW USD/h | Lambda USD/h | USD per room-hour | USD per editor-hour |
|---|---|---|---|---|---|---|
| P2 25 editors, 3 typists | 315 | 1.13 | 1.13 | 0.010 + 0.005 | 1.15 | 0.046 |
| P3 8 editors per room, 20% duty | 718 per 10 rooms | 2.58 per 80 editors | 2.58 | 0.062 + 0.012 | 0.26 per room | 0.033 |
| P1 25 editors all typing (stress) | 2,231 | 8.03 | 8.03 | 0.064 + 0.029 | 8.12 | 0.32 |

**One hour at the sizes the product cares about (V1 serverless, USD per room-hour; linear in editors for a fixed number of typists)**
| Editors in the room | busy (P2-like) | typical (P3-like) | V2 container (2 x 0.5 vCPU / 1 GB + ALB) |
|---|---|---|---|
| 10 (the default cap) | **0.46** | **0.33** | flat about 0.07 per hour (about USD 51 per month: Fargate 29 + ALB about 22) |
| 20 (workspace admin maximum) | **0.92** | **0.66** | same flat cost |
| 200 concurrent (8 rooms of 25, busy / typical) | about 9.2 / 6.6 | | flat about 0.07-0.14 (assume 2 x 1 vCPU, about USD 95 per month) |
Monthly, 100 editors at 4 editing hours per day x 21 days = 8,400 editor-hours (P3 mix): V1 about USD 277 (messages plus Lambda; Postgres, NAT, logs and data transfer excluded for both) versus V2 about USD 51. **Break-even about 1,500 editor-hours per month (roughly 7 full-time editors), unverified.** With collab off (default) none of these costs exist.

**NOT measured (needs real AWS, do not assume):** (1) real Lambda cold starts and VPC/RDS latency (S-5), (2) the API Gateway 32 KB frame cap and message metering (Floci does not enforce it), (3) Management API throttling and 5xx behaviour under fan-out, (4) `Append` transaction p95 (S-6, not isolated with `pg_stat_statements`), (5) db.t4g.medium CPU, Neon mode, t4g.small capacity, (6) CloudWatch message counts (client-side counts used instead), (7) real Fargate/ALB behaviour and cost, (8) the exact `$connect` rejection status mapping on real API Gateway (Floci answers 403), (9) the polling variant V3 (bounded analytically: p95 about 2 s, fails S-1, so it is not a transport) and the functional lock-mode check (now owned by units U15, U33-U39).

**Doc changes applied from S2:** connect race (RULE-46), ready/sync 8 s rule (RULE-47), ping interval (RULE-20), 32 KB chunking (RULE-48), awareness (RULE-49), batching (RULE-50), thresholds (S-4, RULE-51), break-even (RULE-52), `connected_at` (R-F12-18); F27 I15 gets reserved concurrency and the `$connect` 4xx note.

---

## 11. Work units

Legend: side api/ui/infra/docs; `Y` = yjs (collab) mode only, optional, gated by `features.collab`, entitlement `docs.collab` and setting `docs.collab.enabled` (default off); `L` = lock mode, the DEFAULT path, no gate; sizes S/M/L. Paths under `draqen-api/` (Go) and `draqen-ui/` unless noted.

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| F12-U00 | Wave 0 collab spike | infra | `spikes/collab/core/*`, `spikes/collab/cmd/*`, `spikes/collab/compactor/*`, `spikes/collab/load/*`, `docs/spikes/F12-collab-spike-report.md` | F3 kit (db, jobs), 04 migration 071 | all of 10.4 measured and recorded; decision per 10.6 | L | F12-U01, F12-U02 |
| F12-U01 | Migrations for requests R-F12-1..6 | api | `db/migrations/docs/072_f12_requests.sql`, `db/migrations/docs/072_f12_requests_test.sql` | 04 `070`,`071` | trigger skips `updated_at` for seq-only updates; new tables with RLS pass tenancy test; down migration clean | S | U02 |
| F12-U02 | Contract and mocks | api | `contract/docs.yaml`, `internal/docs/testdata/*.json`, `mock/docs/*.json` | F2 | 4.3 YAML lints (spectral), generated Go stubs compile, mock server serves fixtures incl. error cases | M | U00, U01 |
| F12-U03 | Documents CRUD + tree + move | api | `internal/docs/handler_{list,get,create,patch,tree}.go`, `internal/docs/service_{create,move}.go`, `internal/docs/repo_{documents,tree}.go` | U01, U02, F3 | RULE-1..5, 8 unit tests; list p95 < 150 ms at 100k docs; events `document.created/updated` | M | U04, U06 |
| F12-U04 | Delete/restore subtree + trash + scope cascade | api | `internal/docs/handler_{delete,restore}.go`, `internal/docs/service_delete.go`, `internal/docs/consumers/scope_deleted.go`, `internal/docs/jobs/purge.go` | U03 | RULE-7, 39; cycle/project deletion cascades; undo restores same batch | S | U05, U06 |
| F12-U05 | Templates + seed + cycle review | api | `internal/docs/handler_templates_{list,get,create,patch,delete}.go`, `internal/docs/service_templates.go`, `internal/docs/seed_builtin.go` (exports `docs.SeedTemplates`, `CreateFromTemplate`, `EnsureCycleReview`) | U03, compactor Seed (stub ok) | RULE-37; four builtin templates exist; placeholders replaced; one review per cycle | M | U06 |
| F12-U06 | Compactor worker (Node) | api | `workers/doc-compactor/src/*`, `internal/collab/compactor/*`, `internal/docs/jobs/compact.go` | U00 (code lift), U01 | compact/seed/restore/render contract tests incl. sanitisation, links/mentions extraction, lease; idempotent on `(doc, upto)` | L | U03 |
| F12-U07 | Versions: list/get/save/auto/thin/restore | api | `internal/docs/handler_version_{list,get,save,restore}.go`, `internal/docs/service_versions.go`, `internal/docs/jobs/thin_versions.go` | U06 | RULE-26,27,29; restore visible to open room (integration); thinning job unit tested | M | U08 |
| F12-U08 | Diff service | api | `internal/docs/diff/*`, `internal/docs/handler_version_diff.go` | U02 | RULE-28; golden tests 30 cases; 5 MB doc < 3 s | M | U07, U09 |
| F12-U09 | Comments + inline anchors API | api | `internal/docs/handler_comments.go`, `internal/docs/service_comments.go`, `internal/docs/repo_comments.go` | U03 | RULE-30..32; events `comment.*`; mentions rows; moderate vs own permissions | M | U07, U10 |
| F12-U10 | Links index + backlinks + chips | api | `internal/docs/service_links.go`, `internal/docs/repo_links.go`, `internal/docs/handler_links.go` (exports `docs.Backlinks`) | U06, 02 `issues.port.Lookup` | RULE-33,35,36; restricted issue filtered (S1 test) | M | U09 |
| F12-U11 | Collab ticket + ydoc download | api | `internal/docs/handler_{collab_ticket,ydoc}.go`, `internal/docs/service_ticket.go`, `internal/docs/tickets/*` | U01, U06, U32 | tickets per 8.5; `ydoc` gzip within 6 MB; the ticket endpoint calls `collabmode.Gate`: `409 collab_unavailable_infra` when `features.collab=off` (RULE-42), `402 entitlement_required` (`feature=docs.collab`, `addon_available`) and `409 collab_disabled` per RULE-41; Y | M | U12 |
| F12-U12 | Collab Lambda (Y) | infra | `cmd/collab/*`, `internal/collab/{core,store_pg,transport/apigw}/*` (CDK construct `collab-ws-api.ts` is owned by F27-I15) | U00, U01, U11, F27-I15 | frames per 4.4, RULE-12..24 and 41..52 (410 grace 5 s with `RemoveIfOlder`, 8 s failed-connect rule, 20 ms batching, awareness reduction, frames < 32 KB, ping 4 s with 2+ connections); reserved concurrency `collab_max_concurrency`; with `features.collab=off` nothing is deployed (synth test in F27-I43); integration on Floci (execute-api host URL) or dev stack; Y | L | U13 |
| F12-U13 | Container-mode collab server (Y) | infra | `cmd/collab-server/*`, `internal/collab/transport/node.go`, `deploy/compose/collab.yml` | U00, U11 | same protocol suite passes; two nodes via LISTEN/NOTIFY; real close codes; compose profile `collab` off by default; S-4 threshold 5 s; Fargate/ALB construct is F27-I46; Y | M | U12 |
| F12-U14 | Room sweeper, revoke consumers, schedulers | api | `internal/docs/jobs/sweep_rooms.go`, `internal/docs/consumers/revoke.go`, scheduler rule registered inside `sweep_rooms.go` | U12 | RULE-14, 20; idle room compacts after 300 s; revoke < 1 s | M | U15 |
| F12-U15 | Lock mode API, the DEFAULT path (L): acquire, renew, release, get, version-checked content PUT | api | `internal/docs/handler_edit_lock.go`, `internal/docs/service_locks.go`, `internal/docs/handler_content_put.go`, `internal/docs/locks/{state,fence,ttl}.go`, `internal/docs/jobs/sweep_locks.go`, `internal/docs/locks/locks_test.go` | U03, U31 | 12.2, 12.6, 12.8: soft lock TTL `docs.lock.ttl_s` renewed by heartbeat, fencing `lock_epoch` rejects stale writers (`409 lock_lost`), `content_version` check (`409 version_conflict` with current object), save derives text/links/mentions synchronously, `GET edit-lock` for banner/poll, expired locks swept in 60 s; two-user race with `-race` yields exactly one holder; renew by the same holder after expiry succeeds only if nobody acquired | M | U12 |
| F12-U16 | Share links, lock/unlock, export | api | `internal/docs/handler_{share_links,lock,export}.go`, `internal/docs/service_export.go`, `internal/docs/export/*`, `internal/docs/jobs/export.go` | U03, U06, 06 export | RULE-1, 38; zip contents verified; audit rows | M | U09 |
| F12-U17 | Shared editor package + parity profiles | ui | `src/shared/editor/{extensions.ts,schema.ts,profiles/*.ts,__golden__/*}` | F4 editor wrapper | 9.6 parity test green; markdown roundtrip fixtures; `doc` profile loads lazily | L | U18 |
| F12-U18 | Doc tree + sidebar + routes | ui | `src/features/docs/{tree/*,routes.tsx,store/*}` | U02 mocks, F26 | virtualised tree 5k nodes 60 fps; DnD + keyboard move; offline create; a11y tree | L | U17 |
| F12-U19 | Document page + header + templates picker | ui | `src/features/docs/{page/*,templates/*}` | U17, U18 | open from cache < 100 ms; states per 9.2; title autosave with 409 handling | M | U20 |
| F12-U20 | Collab client provider (Y) | ui | `src/features/docs/collab/{provider.ts,outbox.ts,awareness.ts,collab.worker.ts}` | U17, U12/U13 or mocks | RULES 15,18,19; offline outbox replay test; reconnect backoff; Y | L | U19 |
| F12-U21 | Comments panel + inline comments | ui | `src/features/docs/comments/*`, `editor/commentAnchor.ts` | U17, U09 | anchors survive remote edits; orphan state; `Shift+Q`; virtualised | M | U22 |
| F12-U22 | History drawer + diff view | ui | `src/features/docs/history/*` | U07, U08 | restore flow, a11y markers, keyset list | M | U21 |
| F12-U23 | Links/chips/embeds/backlinks UI | ui | `src/features/docs/links/*`, `editor/{docLink,embed,issueChip}.ts` | U17, U10 | restricted chip, no-access embed placeholder, allow-list hosts | M | U21 |
| F12-U24 | Lock-mode client, banners, request and takeover dialogs (L, DEFAULT) | ui | `src/features/docs/lock/*`, `RoomBanner.tsx` | U19, U15, U33 | state machine 12.3 with all states and transitions covered by unit tests; banner "X is editing" with live since-time; Request edit access, grant/deny prompt for the holder, Take over after timeout; acquire on first keystroke or `E`; heartbeat, idle release, offline holding; read-only poll with `If-None-Match` `content_version`; a11y 12.11 | L | U20 |
| F12-U25 | Export/share UI + trash | ui | `src/features/docs/{export,share,trash}/*` | U16 | zip job toast, copy link once, restore from trash | S | U24 |
| F12-U26 | i18n pack + shortcuts | ui | `src/i18n/en/docs.json`, `src/i18n/en/docs_shortcuts.json`, `src/i18n/en/pseudo/docs.json` | U19 | all keys of 9.8 and 12.11 exist; pseudo-locale test no overflow in banners and dialogs; German long-string snapshot of the lock banner | S | any |
| F12-U27 | Observability + dashboards + alarms | infra | `infra/collab-dashboard.ts`, `internal/collab/metrics.go` | U12 | section 12 (observability) metrics emitted; alarms deploy | S | any |
| F12-U28 | Contract tests | api | `internal/docs/contract_test.go`, `tests/collab_protocol_test.go` | U02, U03.. | OpenAPI conformance for all operations + protocol schema tests | M | any |
| F12-U29 | Seed, fixtures, mocks | api | `testdata/docs/*` (500 docs tree, 3 big docs, comments, versions), `tools/collab-load/profiles/*` | U02 | deterministic fixtures; `dq seed docs` works | S | any |
| F12-U30 | E2E | ui | `e2e/docs/{create-edit.spec.ts,collab-3users.spec.ts,history-diff.spec.ts,comments.spec.ts,offline-merge.spec.ts,lock-mode.spec.ts}` | most | all pass in CI on Floci or container collab; flaky budget 0 | M | last |
| F12-U31 | Migration 073: lock mode, drafts, edit requests, settings seeds | api | `db/migrations/docs/073_f12_lock_mode.sql`, `db/migrations/docs/073_f12_lock_mode_test.sql` | U01 | R-F12-13..15 columns and tables with RLS pass the tenancy test; `content_version` bumped only by content writes (trigger test); a heartbeat that only renews `edit_lock_until` bumps neither `updated_at` nor a sync id, while holder, epoch or idle changes do (the banner needs the delta); settings seeds apply (`docs.collab.enabled=false`, `max_editors_per_room=10`, `instance_max_editors=25`); down migration clean | S | U02 |
| F12-U32 | Collab mode resolver, entitlement gate, editor-cap rules | api | `internal/docs/collabmode/{resolver,gate,limits,advertise}.go`, `internal/docs/collabmode/resolver_test.go` | U01, F25-U38, F27-I43 | RULE-41 truth table (all rows, team override, instance override) green; `402 entitlement_required` carries `feature=docs.collab` and `addon_available`; RULE-44: admin 2..20 accepted, 21 refused `403 cap_requires_superadmin`, superadmin up to the instance cap, instance cap above 25 flagged `needs_retest` and audited; add-on lapse flips the effective mode within one cache TTL; no collab transport advertised when infra is off | M | U31 |
| F12-U33 | Lock requests, hand-over, takeover, idle release (L) | api | `internal/docs/locks/{request,handover,takeover,idle}.go`, `internal/docs/handler_edit_lock_requests.go`, `internal/docs/jobs/expire_requests.go`, `internal/docs/locks/requests_test.go` | U15, U31 | flow 12.4: one pending row per requester (max 5 FIFO), grant hands over atomically with epoch+1, deny notifies, request timeout `docs.lock.request_timeout_s` enables takeover, takeover also allowed on expired lock, idle holder (`docs.lock.idle_release_s`) or `doc.lock`; every takeover preserves the previous holder's draft; audited; grant and takeover at the same instant leaves exactly one holder (race test) | M | U34 |
| F12-U34 | Drafts and merge preview (server) (L) | api | `internal/docs/drafts/{save,get,discard,expire}.go`, `internal/docs/merge3/{blocks,hunks,apply}.go`, `internal/docs/handler_draft.go`, `internal/docs/handler_merge_preview.go`, `internal/docs/jobs/purge_drafts.go`, `internal/docs/merge3/merge3_test.go` | U31, U03, U08 | PUT/GET/DELETE draft per user per document (5 MB cap, 30-day expiry, `base_content_version`); merge preview classifies hunks `mine_only`, `theirs_only`, `same`, `conflict` (40 golden cases: non-overlapping auto-merge, overlapping conflict, moved block, table cell, list item); applying a resolution yields valid ADR-007 JSON; 5 MB document preview < 3 s; rate cost 10 | L | U33 |
| F12-U35 | Mode switch service: enable, disable, per-document hand-over | api | `internal/docs/modeswitch/{enable,disable,handover,snapshot_final}.go`, `internal/docs/jobs/mode_switch.go`, `internal/docs/consumers/mode_triggers.go`, `internal/docs/modeswitch/modeswitch_test.go` | U15, U32, U06, U11 | 12.10: enable with an active lock waits for release or `docs.mode.handover_grace_s` then breaks the lock keeping the holder's draft; disable closes rooms with `4500`, compacts `fresh=true`, bumps `content_version`, sets `content_mode='lock'`; add-on lapse, plan downgrade and setting flips trigger the right path within 5 min; idempotent; audited; property test of 200 random interleavings (edit, save, takeover, enable, disable) never loses an acknowledged edit; Y for the yjs half | L | U36 |
| F12-U36 | Draft autosave, recovery bar, local draft store (L) | ui | `src/features/docs/draft/{draftStore.ts,useAutosave.ts,DraftRecoveryBar.tsx,draft.worker.ts}` | U19, U34 | local draft written within 1 s of a change (IndexedDB `draqen:<ws>:<user>:draft:<docId>`), server draft every `docs.lock.draft_interval_s` (5 s, dirty only, compressed, delta; U40); after crash, takeover or offline the bar offers Restore, Compare, Discard; 100 forced reloads lose nothing; serialisation in a worker, long task < 50 ms with a 5 MB document | M | U37 |
| F12-U37 | Merge-on-conflict dialog (L) | ui | `src/features/docs/merge/{MergeDialog,HunkRow,HunkPicker}.tsx`, `src/features/docs/merge/{mergeReducer,useMergePreview}.ts` | U19, U34 | hunks from the preview; Keep mine, Keep theirs, Keep both per hunk plus All mine and All theirs; auto-merged hunks collapsed; fully keyboard operable; result saved with `reason='merge'`; states loading, error and `too_large` (falls back to Copy my changes); +/- text markers not colour only; i18n | M | U38 |
| F12-U38 | Collaboration settings panel and mode-switch UI | ui | `src/features/docs/settings/{CollabSettingsPanel,MaxEditorsField,ModeSwitchDialog,EntitlementNotice}.tsx`, `src/features/docs/settings/useCollabSettings.ts` | U32, F25-U40 | switch disabled with `docs.collab.not_entitled` when the entitlement is missing (add-on hint when `addon_available`); max-editors stepper 2..20 for admins, 21+ read-only with `docs.collab.ask_superadmin`; effective value with source badge (workspace, team, instance cap); confirmation dialog describing the hand-over on enable and disable; team override row; axe 0 violations | M | U37 |
| F12-U39 | Lock-mode and mode-switch tests (e2e, race, property) | infra | `e2e/docs/{lock-request-takeover,lock-draft-conflict,mode-switch,collab-gating}.spec.ts`, `tests/docs/{locks_race_test,modeswitch_property_test}.go` | U33, U35, U36, U37, U38 | scenarios of section 13 (lock) pass: two-user request, grant, deny, timeout, takeover; offline holder; merge dialog; enable and disable collab with open documents; with `features.collab=off` the network log shows no socket and no `collab-ticket` call; flake budget 0 | M | last |
| F12-U40 | Draft size cap, compression, delta autosave and WAL guard (L) | api | `db/migrations/docs/074_f12_draft_deltas.sql`, `internal/docs/drafts/{codec,delta,limits,coalesce}.go`, `internal/docs/drafts/drafts_wal_test.go`, `tools/doc-load/draft_wal/*` | U34 | 12.15 condition 1: per-request cap `docs.lock.draft_max_kb` (256) answered `413 draft_too_large` with `{max_kb, suggest:'delta'}`; gzip and zstd `Content-Encoding` accepted; delta append (`doc_draft_deltas`) with compaction into the base row every 60 s or 20 deltas; unchanged hash and stale `seq` skipped without a write; bursts coalesced (one write per interval); load test 100 editors x 100 KB document: WAL < 400 MB/h (target; S2b measured 1.6 GB/h without it) and draft PUT p95 < 100 ms; 100 editors x 20 KB WAL <= 372 MB/h (no regression); metrics `docs.draft.bytes`, `docs.draft.skipped`, `docs.draft.rejected_too_large` | M | U36 |
| F12-U41 | Lock heartbeat worker, visibility handling, expiry banner (L) | ui | `src/features/docs/lockbeat/{heartbeat.worker.ts,heartbeat.shared.ts,visibility.ts,ExpiryBanner.tsx,heartbeat.test.ts}`, `e2e/docs/lock-background-tab.spec.ts` | U24, U33 | 12.15 condition 2: heartbeat and draft autosave timers live in a dedicated Worker (SharedWorker where supported, one beat per user and document across tabs); `visibilitychange` and `pageshow` send an immediate heartbeat and draft flush; banner `docs.lock.expiring` (`role=status`) when the last acknowledged heartbeat is older than ttl minus `docs.lock.ui_warn_s` and no beat is in flight; hidden-tab polls follow the server `X-Poll-Interval` (x4, capped 60 s); unit tests with fake timers for throttled timers (once per 60 s) and a frozen tab (resume sends heartbeat first); e2e on Chromium, Firefox and WebKit with a 5-minute hidden tab keeps the lock | M | U39 |

(42 rows incl. U00; U31-U39 added Nov 19 for the default lock mode, gating and mode switch; U40-U41 added from spike S2b; U26 and U29 may be merged if needed.)

---

## 12. Single-editor lock mode (the DEFAULT path; live co-editing is the optional upgrade)

**Status change (Nov 19, owner decision 3):** this section used to be the spike fallback. It is now the path every workspace uses until collab is available (RULE-41) and switched on. Everything else in this document (tree, versions, comments, templates, links, export) is mode-independent; only the live-editing layer differs. The collab layer (sections 4.4, 8.2-8.4) is optional and gated.

### 12.1 What lock mode is
1. **Canonical content = `documents.content_json`**, written only by `PUT /v1/documents/{id}/content` with a version check and a fencing token. `doc_updates`, `doc_snapshots`, `doc_rooms`, `collab_connections` stay unused for documents whose `content_mode='lock'`; the compactor is only used for template seed and export. `content_text`, links, mentions and `word_count` are derived synchronously in the PUT tx (Go `richtext` package), emitting `document.content_saved` (debounced 60 s).
2. **One editor at a time per document**, readers unlimited. The lock is **soft** (TTL plus heartbeat, never blocks a reader, can be released by timeout or takeover), so a closed laptop never freezes a document.
3. **No WebSocket, no new infrastructure, no standing cost.** The lock rides on the normal REST API and the sync engine (`document` entity deltas carry `edit_lock` and `edit_request`); readers refresh by `If-None-Match` polling of `content_version`.
4. **Comments, inline comments, history, mentions, links, export stay concurrent** (RULE-30..38): they never need the lock. Inline anchors use `ctx` (quote, prefix, suffix) and re-anchor by text search on every save (fuzzy: exact quote, then prefix+quote); a comment written by a reader while someone is editing anchors to the last saved text and is re-anchored when the holder saves (`orphaned` only when the quote vanished).
5. **Limits:** plan `documents` (Pro) unchanged; the editor-cap settings are ignored; document size cap 5 MB JSON; content `PUT` rate 1 per 5 s per user and document (`429` with `Retry-After`).

### 12.2 Lock model and rules (LOCK-n)
- **LOCK-1 Fields.** `documents.edit_lock_holder`, `edit_lock_until`, `edit_lock_conn`, `edit_lock_since`, `edit_lock_epoch` (fencing token, +1 whenever the holder changes), `edit_lock_idle_since` (R-F12-2, R-F12-13). Time is always the database `now()`; clients use the relative `expires_in_s` returned by the server, never their own clock.
- **LOCK-2 Acquire.** The editor opens read-only. The first keystroke, the `Edit` button or `E` calls `POST /edit-lock`. One atomic `UPDATE ... RETURNING` (12.8) succeeds when the lock is free, expired, or already mine; the editor becomes writable optimistically on click and rolls back to `blocked` if the call returns 409. Expiry `docs.lock.ttl_s` (90 s, S2b).
- **LOCK-3 Heartbeat.** While holding, the client calls `PUT /edit-lock` every `docs.lock.heartbeat_s` (30 s, S2b) with `{idle: bool}` and after every successful content save. The answer carries `until`, `epoch`, `pending_requests`, `mode` (so a mode switch reaches the holder). The heartbeat timer runs in a Web Worker (12.15 condition 2), so a hidden tab keeps beating while it holds the lock; a same-user second tab or new session may reacquire once the old connection's last heartbeat is older than 1.2 x heartbeat (36 s), a live tab is never displaced.
- **LOCK-4 Fencing.** Every content `PUT`, draft `PUT` and heartbeat carries `lock_epoch`. A different epoch is `409 lock_lost` and never writes. This is what makes takeover safe even when the old holder's request is already in flight.
- **LOCK-5 When may someone take over?** (a) the lock expired (no heartbeat for the TTL), (b) the holder has been idle for `docs.lock.idle_release_s` (default 300 s; the client reports `idle` after 120 s of no input and auto-releases at the limit), (c) the requester's pending request reached `docs.lock.request_timeout_s` (60 s) without an answer, (d) the caller has `doc.lock` (admin, reason required, audited). A **denied** request does not unlock (c); only (a), (b), (d) apply afterwards.
- **LOCK-6 Requests.** `POST /edit-lock/requests` creates one pending row per requester (message <= 140 chars), at most 5 pending per document, FIFO. It expires after `docs.lock.request_timeout_s`; the requester then sees `Take over`. The holder sees the request within about 5 s through the sync delta (or at the next heartbeat answer, whichever is first). No new notification type is created (this is in-document UI, not an inbox item).
- **LOCK-7 Grant.** The holder's client first saves (`PUT content`, `reason='release'`), then calls `POST /edit-lock/requests/{id}/respond {decision:'grant'}`; the server hands the lock to that requester in one tx (epoch+1, holder, since, request `granted`). A grant without a prior save is allowed (the draft is kept server-side, LOCK-9) but the UI always saves first.
- **LOCK-8 Effect on the previous holder.** Their next heartbeat or save returns `409 lock_lost`; the editor goes to state `lost` (12.3), keeps the local and server draft untouched, shows who took over and offers: **View current**, **Compare and merge** (opens the merge dialog with base = their last known content, mine = draft, theirs = current), **Copy my changes** (Markdown or JSON), **Request edit access again**. Nothing is discarded automatically.
- **LOCK-9 Drafts** (12.5) exist from the first keystroke, locally and on the server, and survive takeover, offline, crash and mode switch for 30 days.
- **LOCK-10 Saves** (12.6) are version-checked (`content_version`) and fenced (`lock_epoch`). The only way to overwrite newer content is the explicit **Keep mine** choice, which first creates an automatic version `before_overwrite` so nothing is lost (last-save-wins, but undoable).
- **LOCK-11 Release.** Explicit (`Done`/blur 60 s after the last input with a hidden tab), route leave and `pagehide` (`sendBeacon` DELETE after a final save), idle release (LOCK-5b), and sign-out. Release never deletes the draft.
- **LOCK-12 Offline.** A holder who goes offline keeps typing into the local draft. The lock expires server-side after the TTL. On reconnect the client calls `PUT /edit-lock` (same epoch): if nobody acquired meanwhile it continues seamlessly; otherwise it enters `lost` with its draft (merge path). A reader who goes offline sees the cached last saved content with the `docs.banner.offline` bar.
- **LOCK-13 Admin lock.** `collab_state='locked'` (admin/legal lock, `doc.lock`) blocks acquisition for everyone (`423`, banner `docs.banner.locked`); an existing holder is released with their draft kept.
- **LOCK-14 History vs lock.** Restoring a version, a template re-seed or an admin recovery write is itself an editing operation: it needs the lock (the caller acquires or takes over per LOCK-5) so an active holder is invalidated cleanly through the epoch, not overwritten silently. Restore creates the usual `before_restore` version.
- **LOCK-15 Presence.** The header shows the holder (avatar, name, "since 14:02") and the readers from the normal `POST /v1/presence` heartbeat (events 1.8); no cursors, no live carets.
- **LOCK-16 Scale and cost.** Heartbeat 2 requests per minute per holder, a draft autosave every 5 s while dirty (12 per minute) plus one content save per 30 s of editing: 200 concurrent editors are about 50 requests/s (S2b measured 3.3 req/s heartbeat and 20 req/s autosave per 100 editors), 1 token each (x-rate-cost 1 and 5). Readers poll `GET .../content` with `If-None-Match` every `docs.poll.interval_s` (5 s default, S2b; x4 when hidden, capped 60 s) (304, 1 token); hybrid push (F17) is not needed and not used.

### 12.3 Client state machine (`LockSession`, `src/features/docs/lock/`)
| State | Entered when | UI | Exits |
|---|---|---|---|
| `viewing` | document open, lock free, user has `doc.edit` | read-only editor, primary `Edit` button (`E`) | `acquiring` (click, `E`, first keystroke); `blocked.*` (someone acquires; sync delta) |
| `acquiring` | `POST /edit-lock` in flight | editor writable optimistically, spinner dot | `holding.clean`; `blocked.requestable` (409) |
| `holding.clean` | lock held, no unsaved changes | header "You are editing", save indicator "All changes saved" | `holding.dirty` (change); `viewing` (release); `lost` |
| `holding.dirty` | unsaved changes | "Saving..." after `docs.lock.draft_interval_s`; draft written to IndexedDB within 1 s and to the server | `holding.saving` (autosave every `docs.lock.autosave_s`, blur, `Mod+S`, release) |
| `holding.saving` | `PUT content` in flight | indicator "Saving" | `holding.clean`; `holding.conflict` (409 `version_conflict`); `lost` (409 `lock_lost`); `holding.offline` (network error, retry with backoff) |
| `holding.conflict` | save returned `version_conflict` | `MergeDialog` (12.6) | `holding.clean` (resolved and saved); `lost` |
| `holding.request_incoming` | heartbeat or delta shows pending requests (overlay on `clean`/`dirty`) | non-modal bar "Maria asks to edit" with `Grant` and `Deny`, timeout shown in text | `holding.*` (Deny), `viewing` after save+grant |
| `holding.idle_warning` | 30 s before idle release | bar "Editing will pause in 30 s, press any key to continue" | `holding.*` (input), `viewing` (auto-release after save) |
| `holding.offline` | no network | bar `docs.banner.offline`, edits kept in the draft | `holding.*` (renewed), `lost` (taken meanwhile) |
| `blocked.requestable` | held by someone else (live) | banner "Maria is editing since 14:02", `Request edit access`, content read-only, refresh by poll/delta | `blocked.request_pending`, `blocked.takeover_ready`, `acquiring` (lock freed) |
| `blocked.request_pending` | own request pending | banner with remaining time as text ("Waiting for Maria, 42 s"), `Cancel request` | `acquiring` (granted), `blocked.request_denied`, `blocked.takeover_ready` (timeout) |
| `blocked.request_denied` | holder denied | banner "Maria is still editing", `Notify me` (watch lock free, local toast) | `blocked.requestable`, `acquiring` |
| `blocked.takeover_ready` | LOCK-5 (a), (b) or (c) | banner "Maria seems away", `Take over` (confirm dialog) | `acquiring` |
| `blocked.admin_only` | denied and holder alive, user has `doc.lock` | extra `Take over as admin` (reason field) | `acquiring` |
| `lost` | `409 lock_lost` or taken meanwhile | `RoomBanner` danger variant, draft preserved, actions of LOCK-8 | `viewing`, `merging` |
| `merging` | user picked Compare and merge | `MergeDialog` | `holding.*` (after resolution and lock), `viewing` |
| `locked_admin` | `collab_state='locked'` | banner `docs.banner.locked` with reason | `viewing` (unlock event) |
| `switching` | `mode_changing` received (12.10) | banner `docs.lock.switching`, final save then reload into the new mode | `viewing` or the collab provider |
| `readonly` | no `doc.edit` | no Edit button, no banner | none |
Rule: the editor is writable only in `holding.*` and `acquiring`; every other state is read-only. The state is derived from the server answers and the sync delta, never from client timers alone.

### 12.4 Request and takeover flow
1. Maria holds the lock (heartbeat 30 s). Peter opens the document: banner `blocked.requestable` ("Maria is editing since 14:02").
2. Peter clicks `Request edit access` (optional message). `POST /edit-lock/requests` creates the row (`expires_at = now + 60 s`). Peter's banner shows `blocked.request_pending`.
3. Maria's client sees the request (<= 5 s). She presses `Grant`: her client saves, then `respond grant`. The server hands over (epoch 4 to 5). Peter's client receives it by delta or by polling `GET /edit-lock` every 5 s while pending, becomes `acquiring` then `holding.clean`, loads the just-saved content. Maria is `viewing` with a toast "Peter is now editing".
4. If Maria presses `Deny`: Peter sees `blocked.request_denied`; his options: wait, `Notify me`, or ask an admin.
5. If Maria does not answer for 60 s (away, tab hidden, asleep): Peter's banner becomes `blocked.takeover_ready`. `Take over` opens a confirm dialog ("Maria may lose unsaved changes. Her draft is kept."), then `POST /edit-lock {take_over:true}`: the server verifies LOCK-5, bumps the epoch, writes an audit row `document.edit_lock.takeover` (actor, previous holder, reason `timeout|expired|idle|admin`) and Peter holds the lock with the last **saved** content. Maria's unsaved draft stays private to her (drafts are per user and never shown to others).
6. When Maria's client reconnects/wakes: heartbeat answers `409 lock_lost`, she lands in `lost`.
Timeouts (S2b defaults): heartbeat 30 s, expiry 90 s, request 60 s (grant on timeout), idle release 300 s, handover grace 60 s; all workspace settings, all in the registry (R-F12-7).

### 12.5 Drafts and autosave
- **Local draft** (`draqen:<ws>:<user>:draft:<docId>` in IndexedDB; `{base_content_version, lock_epoch, content_json, base_json, updated_at}`) is written within 1 s of any change by `draft.worker.ts` (serialisation off the main thread). `base_json` is the content the session started from and is what makes the 3-way merge possible offline.
- **Server draft** (`PUT /v1/documents/{id}/draft`, one row per user and document, 5 MB, TTL 30 days) is written every `docs.lock.draft_interval_s` (5 s, S2b) **only while dirty** (unchanged content is skipped, bursts coalesce), compressed and as a delta, see 12.15 condition 1; it is cheap (no derived data, no events, no version). It is what survives device loss, takeover and mode switch.
- **Save** (publishing to `documents.content_json`) happens every `docs.lock.autosave_s` (30 s) while dirty, on blur, on release, on `Mod+S` and before granting a request. It is the only action that changes what readers see and creates `document.content_saved` and automatic versions (`docs.versions.auto_interval_min`).
- A successful save does not delete the draft; it moves `base_content_version` forward. The draft row is deleted on `Discard` or after 30 days. The recovery bar (`DraftRecoveryBar`) appears when a draft exists whose base is older than the current content or whose lock was lost.

### 12.6 Saving, version check, merge-on-conflict dialog
- `PUT content {expected_version = content_version the session is based on, lock_epoch, content, reason}`. Failure answers: `409 lock_lost` (epoch mismatch; body: current holder), `409 version_conflict` (content changed since the base, for instance an admin recovery write, a restore, a handover whose previous holder saved last; body: current document with `content`), `413`, `422`.
- On `version_conflict` the client calls `POST /v1/documents/{id}/merge-preview {base, mine}` (base = `base_json`, mine = the editor state; theirs is read server-side) which returns hunks computed at top-level block granularity (`internal/docs/merge3`): `same`, `mine_only` and `theirs_only` merge automatically; `conflict` hunks need a choice.
- **MergeDialog**: left "Theirs (current)", right "Mine (draft)", unified list of hunks with `+`/`-` markers and text labels; per conflicting hunk `Keep mine`, `Keep theirs`, `Keep both` (theirs, then mine); bulk `All mine` and `All theirs`; auto-merged hunks collapsed with a count ("12 changes merged automatically"). `Apply` saves with `reason='merge'` and `merge_of {theirs_version, mine_hash}`; choosing `All mine` is the explicit last-save-wins and first creates the `before_overwrite` version. `Copy my changes` is always available (Markdown), including when the preview fails or the document exceeds the preview cap (`too_large`).
- Idempotency: `Idempotency-Key` on every save; a retried save with the same key returns the first answer.

### 12.7 API summary (full contract in 4.3, normative there)
| Operation | Path | Permission | Notes |
|---|---|---|---|
| Get lock state | `GET /v1/documents/{id}/edit-lock` | `doc.read` | lock, pending requests, mode, `expires_in_s` |
| Acquire / take over | `POST /v1/documents/{id}/edit-lock` | `doc.edit` (`doc.lock` for admin takeover) | body `{take_over, reason}`; `409 locked_by_other` carries holder, since, `can_request`, `takeover_at` |
| Renew | `PUT /v1/documents/{id}/edit-lock` | `doc.edit` | body `{lock_epoch, idle}`; answers `until`, `epoch`, `pending_requests`, `mode` |
| Release | `DELETE /v1/documents/{id}/edit-lock` | `doc.edit` | idempotent; `sendBeacon` safe |
| Request / cancel | `POST` and `DELETE /v1/documents/{id}/edit-lock/requests[/{request_id}]` | `doc.edit` | FIFO max 5, message <= 140 |
| Respond | `POST /v1/documents/{id}/edit-lock/requests/{request_id}/respond` | holder or `doc.lock` | `{decision: grant|deny}` |
| Draft | `GET/PUT/DELETE /v1/documents/{id}/draft` | `doc.edit` | own draft only; 5 MB |
| Merge preview | `POST /v1/documents/{id}/merge-preview` | `doc.edit` | rate cost 10 |
| Content | `PUT /v1/documents/{id}/content` | `doc.edit` + lock | `expected_version`, `lock_epoch`, `reason` in `autosave|save|release|recovery|merge` |
| Mode switch status / precheck | `GET /v1/docs/mode-switch`, `POST /v1/docs/mode-switch/precheck` | `workspace.settings.edit` | 12.10 |
Errors added to the problem catalogue: `locked_by_other`, `lock_lost`, `version_conflict`, `mode_switching`, `collab_unavailable_infra`, `cap_requires_superadmin`, `request_limit`, `draft_too_large`.

### 12.8 Data hints and hot SQL
Tables: `documents` lock columns, `content_version`, `content_mode`, `mode_handover` (R-F12-13); `doc_edit_requests` (R-F12-14); `doc_drafts` (R-F12-15). Index hints: `documents (workspace_id, edit_lock_until) where edit_lock_holder is not null` for the sweeper; `doc_edit_requests (document_id, created_at) where state='pending'`; `doc_drafts (expires_at)`.
```sql
-- acquire or renew (atomic; zero rows => 409 locked_by_other, then SELECT the holder for the problem body)
UPDATE documents d SET
  edit_lock_holder = $2, edit_lock_conn = $4,
  edit_lock_until  = now() + make_interval(secs => $3),
  edit_lock_since  = CASE WHEN d.edit_lock_holder IS DISTINCT FROM $2 THEN now() ELSE d.edit_lock_since END,
  edit_lock_epoch  = CASE WHEN d.edit_lock_holder IS DISTINCT FROM $2 THEN d.edit_lock_epoch + 1 ELSE d.edit_lock_epoch END,
  edit_lock_idle_since = CASE WHEN $6::bool THEN COALESCE(d.edit_lock_idle_since, now()) ELSE NULL END
WHERE d.workspace_id = $1 AND d.id = $5 AND d.deleted_at IS NULL AND d.collab_state <> 'locked'
  AND d.content_mode = 'lock' AND d.mode_handover IS NULL
  AND (d.edit_lock_holder IS NULL OR d.edit_lock_until < now() OR d.edit_lock_holder = $2)
RETURNING edit_lock_epoch, edit_lock_until, edit_lock_since;

-- save (fenced and version checked; zero rows => diagnose lock_lost vs version_conflict vs mode_switching)
UPDATE documents SET content_json = $1, content_text = $2, word_count = $3,
  content_version = content_version + 1, version = version + 1, last_edited_by_id = $4, last_edited_at = now(),
  edit_lock_until = now() + make_interval(secs => $9)
WHERE workspace_id = $5 AND id = $6 AND content_version = $7 AND edit_lock_holder = $4
  AND edit_lock_epoch = $8 AND content_mode = 'lock' AND mode_handover IS NULL
RETURNING content_version, version;

-- sweeper (doc.sweep_locks, every 60 s, SKIP LOCKED): clear expired holders and expire pending requests
UPDATE documents SET edit_lock_holder = NULL, edit_lock_conn = NULL
 WHERE edit_lock_holder IS NOT NULL AND edit_lock_until < now() - interval '5 min';
```
(The sweeper only tidies; correctness never depends on it because every statement above tests `edit_lock_until < now()`.)

### 12.9 Permissions, audit, events
Atoms unchanged (`doc.read`, `doc.edit`, `doc.lock`). Audit (`AU`): admin takeover, takeover by timeout, `before_overwrite`, merge applied with `All mine`, mode switch start and end. No new outbox events: lock state is delivered through the `document` sync delta, content saves emit the existing `document.content_saved` and version events, admin lock keeps `document.locked|unlocked`. Webhooks: no lock events in v1. **Spike patch (Nov 19, S2b):** one audit-only event `document.edit_lock_taken_over` (internal, no webhook, `AU`) is registered in `catalogs/addenda/Z5-events.md` for takeovers by timeout, expiry, idle or admin.

### 12.10 Mode switch (per workspace, per document safe)
The effective mode is a function (RULE-41); the **document** also carries `content_mode` (`lock` or `yjs`) and `mode_handover` (`to_yjs`, `to_lock`, null), so exactly one store is writable at any moment. SQL guards: lock saves require `content_mode='lock' AND mode_handover IS NULL`; collab appends require `content_mode='yjs' AND mode_handover IS NULL`; zero rows is `409 mode_switching` and the client retries after the hand-over.
- **MS-1 Triggers.** Change of `docs.collab.enabled` (workspace, team, instance override) or `docs.collab.mode`; add-on enabled, disabled or expired; plan change (entitlement `docs.collab` appears or lapses); infra change detected at startup (`transports.collab` differs from the stored value). Each enqueues job `doc.mode_switch` (dedupe `(ws, scope, direction)`), processing 50 documents per batch, most recently active first; an opened document is switched on demand before the batch reaches it.
- **MS-2 Enable (lock to yjs), per document.** (1) Set `mode_handover='to_yjs'` (new lock requests get `409 mode_switching`). (2) If a lock is held: the holder learns `mode_changing` (heartbeat answer and sync delta), saves, releases and reloads into collab; readers see `docs.banner.handover_pending`. After `docs.mode.handover_grace_s` (60 s) the server breaks a still-held lock (epoch+1), keeps the holder's server draft, and the holder lands in `lost` with `Apply my draft` (MergeDialog against the seeded content). (3) Compactor `seed` from `content_json` (idempotent on `(document_id, content_version)`), then in one tx `content_mode='yjs'`, `mode_handover=NULL`. Comments re-anchor from `ctx`. Drafts stay.
- **MS-3 Disable (yjs to lock), per document.** (1) Set `mode_handover='to_lock'` (new `collab-ticket` refused `409 mode_switching`). (2) Rooms get `close` with code `4500` and key `docs.error.collab_disabled` (clients do not retry; they enter the lock UI). (3) `doc.compact fresh=true` writes the **final snapshot**: `content_json` from the Yjs state including every acknowledged update, `content_version+1`; (4) in one tx `content_mode='lock'`, `mode_handover=NULL`, `doc_rooms` and `collab_connections` rows deleted; `doc_updates` and `doc_snapshots` follow normal retention (24 h after the snapshot; newest 2 snapshots kept 30 days for audit). Clients that were editing keep their Yjs state; if it holds unacknowledged updates the client converts it to JSON, stores it as a local draft with `base_json` = its last synced content and shows the recovery bar (Merge or Copy), so offline collab edits are never lost.
- **MS-4 Re-enable after disable** always re-seeds from `content_json` (fresh CRDT history; the previous Yjs history is not reused).
- **MS-5 Scope overrides.** A team override of `docs.collab.enabled` applies to that team's and its projects' documents; the job evaluates each document's scope. Moving a document between scopes with different modes triggers a single-document switch.
- **MS-6 Entitlement lapse** (add-on expiry, downgrade): same as MS-3 started by consumer `mode_triggers.go` within 5 minutes; admins see `docs.collab.lapsed` in the settings panel; the stored setting value stays.
- **MS-7 Precheck and status.** `POST /v1/docs/mode-switch/precheck {target}` returns documents with an active lock or room, estimated wait, and blockers; `GET /v1/docs/mode-switch` returns progress (`state`, `total`, `done`, `waiting_for_locks`). The settings panel shows both and requires a confirmation.
- **MS-8 Failure.** Job retries with backoff; a document stuck in `mode_handover` for more than 10 minutes raises alarm `DocsModeHandoverStuck` and an admin can re-run the job from the console; no data is ever deleted by the switch.

### 12.11 UI, i18n, accessibility
Components (all under `src/features/docs/`): `RoomBanner` (variants: held-by, request-pending, takeover-ready, lost, locked, switching, offline), `LockStatusChip` (header), `RequestEditDialog`, `IncomingRequestBar`, `TakeoverDialog`, `DraftRecoveryBar`, `MergeDialog`, `CollabSettingsPanel` (workspace and team settings; U38).
**i18n keys** (English text in the language pack): `docs.lock.edit`, `docs.lock.editing_you`, `docs.lock.held_by`, `docs.lock.since`, `docs.lock.request`, `docs.lock.request_message`, `docs.lock.request_sent`, `docs.lock.request_waiting` (`{name}`, `{seconds}`), `docs.lock.request_cancel`, `docs.lock.request_denied`, `docs.lock.request_incoming`, `docs.lock.grant`, `docs.lock.deny`, `docs.lock.notify_me`, `docs.lock.takeover`, `docs.lock.takeover_admin`, `docs.lock.takeover_available`, `docs.lock.takeover_confirm_title`, `docs.lock.takeover_confirm_body`, `docs.lock.lost_title`, `docs.lock.lost_body`, `docs.lock.lost_view_current`, `docs.lock.lost_compare`, `docs.lock.lost_copy`, `docs.lock.lost_request_again`, `docs.lock.idle_warning`, `docs.lock.idle_released`, `docs.lock.expired`, `docs.lock.offline_holding`, `docs.lock.handover_pending`, `docs.lock.switching`, `docs.lock.announce_started`, `docs.lock.announce_you_editing`, `docs.lock.announce_taken_over`, `docs.lock.expiring`, `docs.lock.displaced_other_tab`, `docs.draft.local_only`, `docs.draft.saving`, `docs.draft.saved_at`, `docs.draft.bar_title`, `docs.draft.restore`, `docs.draft.compare`, `docs.draft.discard`, `docs.merge.title`, `docs.merge.theirs`, `docs.merge.mine`, `docs.merge.keep_mine`, `docs.merge.keep_theirs`, `docs.merge.keep_both`, `docs.merge.all_mine`, `docs.merge.all_theirs`, `docs.merge.auto_merged_n`, `docs.merge.conflicts_n`, `docs.merge.apply`, `docs.merge.too_large`, `docs.merge.copy_mine`, `docs.collab.title`, `docs.collab.enable`, `docs.collab.not_entitled`, `docs.collab.ask_superadmin`, `docs.collab.lapsed`, `docs.collab.max_editors`, `docs.collab.max_editors_help`, `docs.collab.effective`, `docs.collab.source_workspace|source_team|source_instance`, `docs.collab.confirm_enable`, `docs.collab.confirm_disable`, `docs.collab.switch_progress`, `docs.limits.retest_warning`, and errors `docs.error.lock_lost`, `docs.error.version_conflict`, `docs.error.locked_by_other`, `docs.error.mode_switching`, `docs.error.collab_unavailable_infra`, `docs.error.collab_disabled`, `docs.error.cap_requires_superadmin`, `docs.error.request_limit`.
**Accessibility:** the lock banner is `role="status"` (polite); `lost` and a granted/denied answer use `role="alert"` once; the incoming-request bar is not modal, its `Grant`/`Deny` buttons are reachable by `Tab` right after the editor toolbar and announced with the requester's name; the takeover dialog is `role="alertdialog"` with focus on `Cancel`; countdowns are text ("42 s left") updated to assistive tech every 15 s, never every second, and never colour only; `E` starts editing only when focus is outside the editor; `Mod+S` saves; the read-only editor keeps `aria-readonly="true"` and `aria-describedby` pointing at the banner; the merge dialog is a labelled list with `+`/`-` text markers and per-hunk radio groups; reduced motion removes banner transitions; 200% zoom and high-contrast checked. **Responsive:** at <= 768 px the banner is a bottom sheet and dialogs are full screen; autosave and drafts are identical on mobile. **Shortcuts (request R-F12-10):** `E` edit, `Mod+S` save now (works in editor), `Mod+Shift+R` request edit access.

### 12.12 Tests
Unit: acquire/renew/release atomicity, fencing, takeover conditions LOCK-5 (a)-(d), request FIFO and expiry, version check, draft caps and expiry, merge3 goldens (40), settings validation. Race (`-race`): 20 concurrent acquirers yield one holder; grant versus takeover; save versus takeover; heartbeat versus sweeper. Property: random interleavings of edit/save/takeover/offline/enable/disable never lose an acknowledged edit and never leave two writable stores. Integration: sweeper, mode switch with open lock and with open room, entitlement lapse, `features.collab=off` (no socket). E2E: two-user request, grant, deny, timeout and takeover; holder offline then taken over then merge; conflict dialog with auto-merge and manual conflict; enable and disable collab with open documents; a11y axe on banner, dialogs, merge. Chaos: kill the network mid-save (idempotency), clock skew between client and server (server clock only), tab sleep for 10 minutes.

### 12.13 Observability
Metrics (`Draqen/Docs`): `docs.lock.acquired|denied|expired|taken_over|requested|granted|denied_by_holder`, `docs.lock.hold_seconds`, `docs.save.count|conflict|lock_lost`, `docs.draft.saved|restored|discarded`, `docs.merge.opened|auto_merged|manual`, `docs.mode.switch.duration_s`, `docs.mode.handover.broken_lock`. Alarms: `DocsModeHandoverStuck` (> 10 min), save conflict rate > 5% of saves for 1 h (UX regression), lock acquire p95 > 200 ms. Cost: none standing; the lock mode adds about 10 requests per second at 200 concurrent editors (12.2 LOCK-16).

### 12.14 Relation to the earlier fallback wording
The earlier "if the spike fails" paths (section 10.6 row 3) now mean: collab is never enabled; nothing else changes. Rollback of collab after an incident is `docs.collab.mode='lock'` (or `docs.collab.enabled=false`) which runs MS-3 per document.

### 12.15 Measured defaults and conditions (spike S2b, Nov 19; local measurements, real AWS pending)
Source: `spikes/reports/S2b-report.md` (45 of 45 scripted and browser checks pass; Go HTTP process plus Postgres 16 on a laptop; no API Gateway, Lambda, RDS or real Chrome throttling). **Verdict GO: single-editor lock is the default mode, followers poll.** These numbers replace the planning values of the earlier text (TTL 60 s, heartbeat 20 s, draft 3 s idle / 10 s typing, poll 10 s).

**Settings (registry R-F12-7, all workspace scope, ranges enforced by 03):**
| Setting | Default | Range | Measured basis |
|---|---|---|---|
| `docs.lock.heartbeat_s` | 30 | 10..60 | 3.3 req/s per 100 editors; two missed beats fit the expiry |
| `docs.lock.ttl_s` (expiry) | 90 (= 3 x heartbeat) | 30..300, >= 3 x heartbeat | crashed holder freed 85 s after the crash, never before 60 s; healthy holder never lost it |
| `docs.lock.request_timeout_s` (takeover timeout) | 60 | 15..300 | granted at 60.7 s measured; holder learns of a request within 5 s typing, 30 s idle |
| `docs.lock.takeover_on_timeout` | `grant` | `grant`, `deny` | `deny` turns the timeout into a denied request (only expiry, idle and `doc.lock` unlock) |
| `docs.lock.draft_interval_s` (server draft autosave, dirty only) | 5 | 2..60 | max lost typing 4.8 s over 40 random-phase crashes |
| local IndexedDB mirror (not a setting) | throttle 250 ms (never a debounce: it does not fire while typing) | fixed | 1 char lost on same-profile recovery |
| `docs.poll.interval_s` (follower poll) | 5 | 1..60 | p95 propagation = 0.99 x interval; 1,000 clients at 5 s = 200 req/s, 9% of a core |
| hidden tab | server `X-Poll-Interval` x4, cap 60 s; x2 above 1,000 requests in flight | fixed | policy cut 10 polls per 20 s to 3 |
| same-user second tab or new session | allowed after 1.2 x heartbeat (36 s) | fixed | returns the user in 36 s instead of 90 s; a live tab is never displaced |

**Condition 1: draft size, compression, WAL.** Draft autosave writes the whole row, so WAL = editors x autosaves per hour x compressed size. Measured: 100 editors x 100 KB document = 20 req/s x 3,600 s = 72,000 drafts/h x 22.8 KB (TOAST-compressed) = **1.6 GB/h WAL**, draft PUT p95 185 ms (fails D-1); 100 x 20 KB = 372 MB/h, p95 27 ms (passes); 25 x 5 KB = 53 MB/h. Rules (RULE-L1..L5), implemented by F12-U40:
- **L1 cap.** One autosave request carries at most `docs.lock.draft_max_kb` (**256 KB**, proposed) after compression; larger is `413 draft_too_large` with `{max_kb, suggest:'delta'}`. The document cap stays 5 MB; a document whose compressed full state exceeds the cap is autosaved by delta only.
- **L2 compression.** The client sends `Content-Encoding: gzip` (zstd where `CompressionStream` supports it) for any draft above 8 KB; the server stores `content_z` with `encoding`, `content_bytes` and `compressed_bytes` (13.13).
- **L3 delta and skip.** After a full base draft, the client sends block-level deltas (`doc_draft_deltas`, one row per `seq`); the server folds deltas into the base row every 60 s or 20 deltas (one full write per fold). A request whose content hash equals the last stored draft, or whose `seq` is not newer, is acknowledged without a write (`docs.draft.skipped`).
- **L4 coalesce.** At most one write per `docs.lock.draft_interval_s` per editor; bursts of changes inside the window are merged client-side; the server rejects a second PUT inside half the interval with `429`.
- **L5 fallback.** If even a delta exceeds the cap or the call fails, the local IndexedDB draft remains the source, the status shows `docs.draft.local_only`, and the next publish save (`autosave_s`) is brought forward.
- **WAL math to verify (target, not measured):** deltas of about 1 KB plus one fold per minute of 22.8 KB give about 0.7 MB + 1.4 MB = about 2 MB per editor-hour, about 210 MB/h for 100 editors on 100 KB documents (7x less than 1.6 GB/h). Acceptance in U40: WAL < 400 MB/h and p95 < 100 ms in the load profile of the next bullet.
- **Tests.** `tools/doc-load/draft_wal`: 100 editors x 100 KB, 100 x 20 KB and 25 x 5 KB profiles for 15 minutes each, WAL from `pg_current_wal_lsn()` deltas; unit tests for the codec (gzip and zstd round trip, base plus deltas equals the editor state, fold idempotent), `413`, skip, coalesce, stale `seq`; property test that any sequence of deltas, folds and takeovers restores the last acknowledged content; alarm `DocsDraftWalHigh` (draft bytes written per hour above 1 GB for a workspace).

**Condition 2: the heartbeat must not depend on the page main thread.** Real Chrome background-tab throttling was NOT measured (S2b used visibility emulation and `Debugger.pause`). With a 30 s heartbeat a once-per-minute throttle still fits inside the 90 s expiry but with no margin, so:
- **RULE-L6.** Heartbeat and draft autosave timers run in a dedicated Worker (`heartbeat.worker.ts`), SharedWorker where available so several tabs of one user send one beat (F12-U41). The worker owns the `lock_epoch`, sends the beat on its own timer and reports `lost` to every tab.
- **RULE-L7 Page Visibility.** `visibilitychange` to hidden flushes the draft and sends a beat; to visible (and `pageshow`, `online`, `resume`) sends an immediate beat before any other request. The polling cadence while hidden follows the server hint.
- **RULE-L8 'lock about to expire' banner.** When no heartbeat was acknowledged for `ttl_s - docs.lock.ui_warn_s` (default 20 s, so after 70 s of 90) and no beat is in flight, the editor shows `docs.lock.expiring` ("Connection to the lock is slow; your changes are kept in the draft") with `role="status"`, and retries with a short backoff; a successful beat clears it. A frozen or discarded tab that returns after expiry lands in `lost` with the draft intact (S2b: 0.1 s after resume).
- **Tests.** Fake-timer unit tests (timers throttled to one per 60 s keep the lock; frozen 120 s loses it and the first call after resume is a heartbeat answered `lost`); Playwright e2e with a tab hidden for 5 minutes in Chromium, Firefox and WebKit; the manual real-browser check of Chrome intensive throttling (hidden for more than 5 minutes) is part of the S2b real-AWS confirmation below.

**Condition 3: real-AWS confirmation of the polling path (PENDING).** The S2b polling matrix (200 and 1,000 clients at 1, 2, 5 and 10 s; p99 of the server 17.6 ms at 1,000 clients and 5 s; USD 0.90/h on HTTP API unverified) is localhost only. Pending until the Saturday AWS sandbox run (`spikes/README.md`, sandbox plan, shared with S4 and S6): API Gateway HTTP API + Lambda + RDS (and RDS Proxy) p50/p95/p99 for `GET /v1/changes` and `GET .../content` conditional requests, lock acquire under a 100-client burst, heartbeat and draft PUT latency, Lambda billed duration (assumed 15 ms at 256 MB) and the measured request cost per hour, then replace the unverified figures in F27 6.7a. Status stays `PENDING (sandbox)` in the Definition of done until recorded; collab-off deployments may ship without it because the REST path is the same as every other endpoint.

**Other S2b rules adopted.** Handover (12.10) assumes no outstanding holder draft: a holder's unsaved draft at enable time is folded into the seed or the enable is refused until released (S2b caveat 6); disable shows a warning phase before the drain flag (an edit typed after the drain flag is refused). The merge dialog matches blocks by hash/LCS (RULE-28), not by position (S2b caveat 4). The polling cursor uses the commit-ordered `change_log.seq`/`sync_id` (events.md 1.4), never an uncommitted sequence. Copy for the displaced hidden tab ("This tab lost the lock because you continued in another tab") is a UI string `docs.lock.displaced_other_tab`.

---

## 13. Test plan

**Unit (Go)**: tree rules (depth, cycle, scope exclusivity, cross-scope move), fractional sort keys, delete/restore batch, template placeholders, ticket HMAC (valid, expired, tampered, wrong kid, replay), admission logic (cap-1/cap/cap+1 editors for caps 10, 20 and 25, 100/101 viewers, concurrent connects with `-race`), frame parser (chunking, size caps), diff goldens, markdown serializer goldens, link extraction, thinning policy, lock expiry math. **Node**: compactor on crafted Yjs docs (unknown nodes, nested depth, duplicate updates, out-of-order updates, 100k updates), seed/restore, schema parity with UI package.
**Contract**: every operation validated against `contract/docs.yaml` (request/response/problem); protocol JSON schema tests for each frame; golden WebSocket transcripts shared by Lambda and container transports.
**Integration (Floci/docker)**: collab Lambda via Floci if WebSocket supported else container server; Postgres real; scenarios: 10 editors (default cap) and 25 editors (instance cap) converge; the editor above the cap becomes a viewer; 101st refused 4429; idle room compacts after 300 s (clock-shifted by setting 5 s in test); revoke on `member.removed` closes in < 1 s; reconnect with outbox replay; restore while two editors are connected; delete document while editing (4410); lock while editing (4423); compactor crash mid-run leaves no partial snapshot; duplicate `doc.compact` jobs dedupe.
**Security**: tenant isolation (ticket for ws A used against doc in ws B -> 401; RLS test on all tables; `app.workspace_id` never from frames), IDOR (ticket for doc X cannot join Y; comments of another doc via id), visibility (customer/guest tokens get 404 on docs; share link guest sees read-only content without comments/embeds; viewer cannot send `update`), S1 (restricted issue chip titles never in `GET /links`, backlinks, export, search snippets), injection (HTML/script in titles, link `javascript:`, malicious Yjs update with unknown nodes, `awareness` with 1 MB payload, ydoc update bombs: 5 MB cap), replayed ticket, tampered base64, rate-limit abuse (200 updates/s), WebSocket origin check (CORS-equivalent `Origin` allow-list at `$connect`), secrets not in logs (ticket redacted).
**Performance**: list/tree p95 < 150 ms at 50k docs per workspace; open doc join (`ydoc`) 1 MB p95 < 500 ms; propagation targets of S-1..S-4 re-run nightly against the dev stack (`tools/collab-load` P2/P3) with a regression alarm at 1.2x; compaction of 1 MB/200 updates < 2 s; bundle budgets (9.9); long-task < 50 ms during typing with 25 remote cursors (Playwright trace).
**Accessibility**: axe on tree, page, history, comments; keyboard-only flows (create, move, comment, restore); screen-reader announcements for join/leave; reduced motion; 200% zoom; high-contrast presence colours.
**i18n**: pseudo-locale on all `docs.*` keys, RTL smoke (editor `dir=auto`), long German strings in banners; date/time via workspace locale.
**Migration**: 072 up/down on populated 04 schema; trigger does not bump `updated_at` for seq-only updates (and does for title changes); partition creation for `doc_updates` 3 months ahead; seed of builtin templates idempotent twice.
**Offline/e2e**: three-browser collab typing (only in the suite run with `features.collab` on); offline for 60 s then merge; browser crash with unsent outbox; cache wipe on sign-out.
**Lock mode, S2b conditions (12.15)**: draft WAL load profiles and codec tests (U40), worker heartbeat and hidden-tab tests (U41), real-AWS polling confirmation PENDING (sandbox). **Lock mode and gating (default path; section 12.12)**: unit, race, property, integration, e2e and chaos lists of 12.12; gating tests: with `features.collab=off` the page makes no `collab-ticket` call and no WebSocket connection (network log assertion), `GET /v1/version` shows `transports.collab='none'`, settings panel disabled with `docs.collab.not_entitled` on Pro/Plus without add-on, admin cap 20 enforced (21 refused, superadmin accepted up to the instance cap, above 25 flagged), add-on expiry runs MS-6 and loses nothing; S2 regression tests: 410 grace (`RemoveIfOlder`), missing `ready` in 8 s reconnects, frames < 32 KB, viewer cursors off with more than 10 editors.

---

## 14. Observability

- **Log fields** (slog JSON): `ws`, `doc`, `conn`, `user`, `route` (frame type), `seq`, `bytes`, `peers`, `dur_ms`, `code`, `request_id`; never log update bytes or tickets.
- **Gating:** collab metrics, alarms and dashboard widgets are synthesised only with `features.collab` != `off` (F27 RULE-24); lock-mode metrics of 12.13 always exist.
- **Metrics** (CloudWatch EMF, namespace `Draqen/Docs`): `collab.connections` (gauge by role), `collab.rooms.active`, `collab.update.accepted|rejected{code}`, `collab.update.bytes`, `collab.fanout.latency_ms` (frame accepted -> last post), `collab.fanout.gone`, `collab.apigw.messages` (in/out, for cost), `collab.awareness.dropped`, `collab.reconnects`, `collab.join.seconds`, `collab.permcheck.revoked`, `doc.compact.duration_ms`, `doc.compact.updates`, `doc.compact.failed`, `doc.content_sanitized`, `doc.snapshot.bytes`, `doc.versions.created`, `doc.diff.duration_ms`, `docs.api.latency{op}`.
- **Traces**: `collab.update` span (append, fanout), `doc.compact` span; OTel off by default per ADR-011 (`observability.level`).
- **Alarms**: fan-out p95 > 1 s for 5 min; `doc.compact.failed` > 0 for 10 min; `collab` Lambda throttles > 0; 5xx rate > 1%; `collab_connections` rows older than 3 h; `last_seq - snapshot_seq` > 5000 for any doc; Postgres tx p95 > 30 ms; API Gateway `IntegrationError`; cost guard: projected monthly WebSocket messages > configured budget.
- **Dashboards**: "Collab health" (rooms, connections, latency, errors, cost proxy), "Docs content" (compaction, sizes, versions, sanitised count). Admin-facing: per-document "N people editing" is the live `presence` list.

---

## 15. Rollout

- **Feature flags / entitlements**: entitlement `documents` (Pro+) gates UI, API and lock mode; **`docs.collab` (Enterprise, or add-on `docs_collab`) gates live co-editing**; setting `docs.collab.enabled` (default **false**, workspace, team override, instance override), `docs.collab.mode` (`yjs|lock`, rollback switch), `share_links` entitlement for document links. CDK context `features.collab` (`off` default, `apigw`, `container`) decides whether any collab infrastructure exists at all (F27 6.11).
- **Migrations order**: 04 `070`, `071` -> this feature's `072` -> blueprints seed templates (`docs.SeedTemplates`) -> UI. No data backfill: new feature. Importers (J5) writing documents go through `Compactor.Seed`.
- **Staged enablement**: (1) Wave 0 spike (done locally, S2); (2) **docs in lock mode GA first, with no collab infrastructure** (default for everybody); (3) deploy with `features.collab=apigw` on staging, run the real-AWS confirmation of S-1, S-2, S-4 (V1: 8 s) and the not-measured list of 10.7; (4) enable `yjs` for the internal workspace (Enterprise-internal); (5) per customer: superadmin enables the add-on or the plan includes it, workspace admin switches `docs.collab.enabled`; (6) above about 1,500 editor-hours per month move that deployment to `features.collab=container`. Canary: Lambda alias 10%/5 min with alarms of section 14 (ADR-011).
- **Kill switch**: set `docs.collab.enabled=false` (or `docs.collab.mode='lock'`) -> the mode-switch job of 12.10 MS-3 runs per document: new tickets refused (`409 mode_switching`), `Revoker.RevokeDoc` closes sockets with `4500 collab_disabled`, a final snapshot is compacted into `content_json`, `content_mode='lock'`, editors continue in lock mode with their drafts; nothing is lost. `GET /v1/docs/mode-switch` and `precheck` show progress and blockers.
- **Docs to update**: `ui/knowledge-docs.md` section 5 (answers: default 10 editors, admin 2-20, instance cap 25, 100 viewers, idle 5 min), data model 04 (requests R-F12-1..18), 03 (settings of R-F12-7/16), 06 (entitlement `docs.collab`, `workspace_addons`, F25 3.2), `catalogs/events.md` (export kind, share_link resource), `08-keyboard-shortcuts.md`, ADR-007 note (collab for Documents, schema nodes), `98-decisions-register.md` (spike outcome), OpenAPI merge, admin docs "Document collaboration limits".

---

## 16. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F12-1 | Transport for state download | (a) REST gzip `GET /ydoc` + WS for live; (b) everything over WS frames | (a): cheaper (no per-frame APIGW message), gzip, simpler resume | (b) costs ~200 messages per big-doc join; switching is client + one endpoint |
| D-F12-2 | Awareness cost control | (a) adaptive `awareness_ms` by room size, viewers' cursors dropped at E>10; (b) fixed 100 ms; (c) no cursors above 10 peers | (a) | (b) multiplies message cost x5-10; (c) loses the "presence cursors" promise for big rooms |
| D-F12-3 | Frame encoding | (a) JSON text + base64; (b) binary frames (APIGW delivers base64 to Lambda anyway) | (a) readable, routable by `$request.body.t` | (b) saves ~0% on APIGW (still base64 to Lambda) and breaks route selection |
| D-F12-4 | Folders | (a) explicit `documents.is_folder` column (request R-F12-12); (b) derive from empty content | (a) | (b) ambiguous with new empty docs; migration to (a) is additive |
| D-F12-5 | Spike fail path | (a) lock fallback; (b) container server on AWS first (cost fail only) | per matrix 10.6 | wrong path wastes a sprint; both are prepared |
| D-F12-6 | Join cap on viewers | 100 default vs 250 | 100 (`docs.collab.max_viewers`) | cost and fan-out latency; setting only |
| D-F12-7 | Compaction runtime for Lambda cold start (Node container image) | (a) separate Node Lambda; (b) Rust `yrs` WASM in Go (D-plan-1 b) | (a) | (b) removes Node but higher build risk; interface `Compactor` isolates |
| D-F12-8 | Document comments reactions | wait for 02 `reactions.target_type` extension vs implement without | without (UI hides) | none until 02 accepts |
| D-F12-9 | Mobile editing | full editing vs read + comment only | full editing (touch) with collab | mobile perf of Yjs awareness; setting-free toggle in UI if needed |
| D-F12-10 | Docs search freshness | content search index uses `content_text` from last compaction (up to 5 min stale while editing) vs forcing compaction | stale is acceptable; compaction every 200 updates | users searching live-edited text may miss it for minutes |
| D-F12-11 | Share links for documents in v1 | include (guest, read-only) vs drop | include (data model supports; P04.2 allows guest-only) | small extra UI/API; can be cut without schema change |
| D-F12-12 | Auto-correct invalid nodes inside Yjs (write a corrective update) | no (sanitise JSON only) vs yes | no | malicious/odd nodes remain in the Yjs state but are invisible in strict editors |
| D-F12-13 | Collab default | (a) off everywhere, lock mode default, collab is an Enterprise or paid add-on feature; (b) on for Pro+ | **ANSWERED Nov 19: (a)** | none; setting flips |
| D-F12-14 | Editors per room | default 10, admin 2-20, instance cap 25 (tested), higher only by superadmin with warning | **ANSWERED Nov 19** (RULE-44) | cost and fan-out latency above the tested 25 |
| D-F12-15 | Default mode when collab is off | single-editor lock with request/takeover, drafts, merge dialog | **ANSWERED Nov 19** (section 12) | UX friction when two people edit often (then buy the add-on) |
| D-F12-16 | Lock timings | heartbeat 30 s, expiry 90 s, request timeout 60 s (grant), idle release 300 s, draft autosave 5 s, publish save 30 s, follower poll 5 s | **measured defaults (S2b, 12.15)**, all settings | too aggressive takeover or too sticky locks; tune per workspace |
| D-F12-17 | Draft privacy on takeover | drafts private to their author; the new holder starts from the last saved content | proposed | a user may expect to see the colleague's unsaved text; they can ask in comments |
| D-F12-19 | Draft size cap | 256 KB per autosave request (compressed or delta) vs the 5 MB document cap | 256 KB with delta + gzip/zstd; over-cap falls back to local draft and forced publish (12.15) | WAL growth (1.6 GB/h per 100 editors at 100 KB documents without it) |
| D-F12-20 | Heartbeat transport | Web Worker / SharedWorker with visibility handling vs page timers | worker (S2b: hidden-tab throttling NOT measured, a 30 s heartbeat has no margin at 1 min throttling) | expired locks in background tabs |
| D-F12-18 | V1 vs V2 default transport | V1 when collab is on; V2 above about 1,500 editor-hours per month | S2 recommendation (unverified prices) | cost surprise; switch is a deploy flag |

---

## 17. Definition of done

- [ ] S2b conditions: U40 (draft cap, compression, delta, WAL test) and U41 (worker heartbeat, visibility, expiry banner) green; real-AWS polling and lock-latency confirmation recorded (PENDING, Saturday sandbox, 12.15).
- [ ] Spike report merged (S2 recorded in 10.7), decision recorded; real-AWS confirmation of the not-measured list scheduled before any workspace enables collab.
- [ ] `contract/docs.yaml` merged; SDKs regenerated; mock server serves fixtures; spectral lint clean.
- [ ] Migration 072 and requests R-F12-1..12 accepted by 04/03/06/02 owners (or defaults applied locally).
- [ ] All RULE-1..52 and LOCK-1..16 have passing tests; tenant isolation and S1 tests green.
- [ ] Lock mode (default path) complete: requests, takeover, drafts, merge dialog, mode switch both directions, tests of 12.12 green; collab (optional): S-1..S-11 re-run green on the target stack with `features.collab` on; kill switch and revoke tested; with `features.collab=off` no socket is opened (e2e).
- [ ] Editor parity test green (issue vs doc profiles); bundle budgets enforced in CI.
- [ ] Events `document.*`, `comment.*` (document), `doc_template.*`, share/export emitted with correct payloads; webhooks model `Document` verified.
- [ ] Permissions: every route calls `authz.Can` with the atom of 4.2; entitlement `documents` checks present; audit levels as in section 6.
- [ ] i18n keys of 9.8 in language pack, pseudo-locale pass; a11y checks pass; shortcuts registered.
- [ ] Observability metrics, dashboards and alarms deployed; runbook "collab incident" written.
- [ ] Export/backup verified (zip round trip); trash and 30-day purge job verified.
- [ ] Docs list in section 15 updated; feature doc status set to `reviewed`.
