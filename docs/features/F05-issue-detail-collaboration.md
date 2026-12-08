# F05: Issue detail and collaboration (rich text, comments, attachments, checklist, worklogs, relations, history)

Status: draft v1 (conventions v2). Sources: `ui/issue-detail.md`, ADR-007 (rich text), ADR-008 (authz), ADR-009 (translation), ADR-012 (sync/UI), `data-model/02-issues-core.md` (3.12-3.25, 6), `data-model/03` (field_configs 3.11, settings 3.29.1), `data-model/05` (issue_sla 4.12, canned), `data-model/06` (git_links 6.3), `12-api-conventions.md`, `99-reconciliation.md` (R5, R6, R19, R20, S6, S7, S9).

## 1. Summary and scope
The issue detail page in two hosts (peek `?peek=DQ-123`, full `/issues/DQ-123`) and the backend that serves it: everything on the page except the base issue CRUD, status/gates and the property pickers' catalogue data (those are the issues-core feature: `POST/PATCH /v1/issues`, `GET /v1/issues/{id}/field-config`).

**In scope**
- Rich text engine (`internal/richtext`): TipTap schema v1, validation/sanitisation, derivation to `*_text`, Markdown, mention/issue-link/file extraction. Used by description, acceptance criteria, resolution notes, comments (and exported for documents, project updates).
- Three issue rich-text sections with autosave, etag check, history/restore, inline (anchored) comments.
- Comments: internal/external, threads (depth 1), reactions, edit/delete windows, resolve, mentions, canned and translate hooks, customer read receipts, `comment_settings` switches.
- Files and attachments: presign/complete/download, limits, scan hook, visibility, paste/drag-drop, link attachments.
- Checklist items (+ convert to sub-issue), worklogs (tab + inline "Log time", customer-visible), relations UI and duplicate marking, subscribers (sidebar), History tab (`issue_events`), origin chip, properties sidebar rendering with role fields, customer view of the page, git links panel (reads F20), customer block (reads customers feature), SLA block (reads SLA feature).
- Backend + UI.

**Out of scope**: issue create/update/status/gates (issues core), field config admin and effective-config computation (03 feature), sub-issues list/inline add (issues core; this page only renders and calls it), git sync itself (F20), SLA engine (SLA feature), customers CRUD (customers feature), translation provider (translation feature), notification delivery (notifications feature), documents' collaborative editor (Yjs; only the shared `richtext` Go package is reused).

**Launch scope**: everything above except: offline queue badges (Phase 2), description history thinning UI (history panel is P2 per ui doc but the backend ships at launch; UI panel behind flag `issue_detail.description_history`), image resize handles, table node editing UI beyond insert/delete rows (schema accepts tables; editor ships basic table).

Entitlements: `core` (all of it), `service_desk` (customer visibility toggles, customer view), `time_tracking` (worklogs), `integrations_git` (git panel), `sla` (SLA block), `canned`, `translation`.

### 1.1 Problem statement, goals and non-goals (AB-12)

**Problem.** The issue page is where staff and customers collaborate; its write paths (rich text, comments, files) are the highest-volume writers and the widest leak surface for restricted issues.

**Goals.** One write path for rich text (`ApplyTx`); coalesced autosave events; one lock mode; per-viewer rendering of mentions and links; file binding to the uploader; scanned customer uploads; counters off the hot `issues` row.

**Non-goals (not in v1).** Collaborative documents (F12), Mermaid and markdown-as-HTML rendering (F12), local-first two-tier save, inline anchored comments (after first release), read receipts and hidden-mention acknowledgement (after first release).

**Slices (R3B-C2).** **F05a** rich text, comments, reactions, files and attachments (U01 to U08, U11 to U16, U19, U20, U23, U26 to U30); **F05b** checklist, worklogs, History, SLA/git/customer blocks (U09, U10, U17, U21, U22); relations, subscribers and duplicate stay with F04 (U11 is implemented here, owner F04). **After first release:** U31 (translate and canned hooks), U32 (inline comments), read receipts, Mermaid rendering; not counted by `tools/work-units/build.py`.

**Alternatives considered.**

| Alternative | Outcome |
|---|---|
| Per-save events with exempt rate cost | rejected: hides the cost, keeps write amplification (R3B-L2 c) |
| Local-first editing with durable commit on blur | not evaluated (largest client change, R3B-L2 b) |
| Signed upload token per file | rejected without a recorded reason beyond cost (R3B-O1 c); binding to the uploader chosen |
| Placeholders for hidden relations | rejected (R3B-S1; S1 one leak rule) |

**Risks and mitigations.**

| Risk | Impact | Mitigation | Decision | Test |
|---|---|---|---|---|
| A caller skips `ApplyTx` | stale mentions, refs, anchors | one choke point, contract test per caller | AB-09 | F05-U24 |
| Probe through mentions | access oracle | silent no-notify, no chip | R3B-S1 | S1-T06 |
| IDOR on file ids | cross-tenant or cross-issue download | uploader binding | R3B-O1 | F05-U06 |
| Unscanned customer upload | malware | scan fails closed with customers on | R3B-O3 | F05-U05 |
| Lock pile-up on hot issues | latency | `FOR NO KEY UPDATE`, counters on `issue_stats` | R3B-L2 | gate: 32 concurrent writers (UNVERIFIED) |

### 1.2 Time tracking: owner-confirmed long-term direction (five layers)

**Decision (Owner-approved).** Owner Stage 1 follow-up brief, Dec 4 2026: time tracking is a committed long-term Draqen capability, and the issue-level worklog (F05 slice b and the worklog data model) is **not** the entire product. The owner confirmed the five-layer structure below as the long-term direction. This records the structure only. It does not place layers 2 to 5 in any release, it does not approve any detailed requirement for them, and it keeps every existing release deferral. The existing worklog requirements of this document (RULE-50 to RULE-53, F05-U10, F05-U21, F05-U26, F05-U28, sections 4 to 9) are unchanged; this section adds to them and does not restate or contradict them. Capability record: `review/stage1/DECISION-REGISTER.md` CAP-1 (existing) and the CAP-TT rows (`CAP-TT-1` to `CAP-TT-10`) in the same file; owner decision recorded in `features/DECISIONS-ANSWERED.md` batch 42.

**Layer table.** "Existing coverage" cites what the documents already specify. "Classification" applies to the layer's *detailed requirements*. "Release position" lists existing deferrals only.

| Layer | Scope (as the owner listed it) | Existing coverage | Classification of detailed requirements | Release position |
|---|---|---|---|---|
| L1 Worklog foundation | Issue-level worklog create/edit/delete, duration parsing, original and remaining estimates, billable/non-billable, customer-visible worklogs, worklog permissions and audit history, parent rollups and time reporting | Worklog API and rules: section 4 (`/v1/issues/{id}/worklogs`, `/v1/worklogs/{id}`), RULE-50 to RULE-52 (section 7), U10, U21, U26, U28; permissions: six `worklog.*` atoms (sections 4 and 6); events `worklog.created/updated/deleted` (section 5); data: `data-model/02-issues-core.md` 3.21 `worklogs`, `issue_stats` rollups (`time_spent_s`, `rollup_*`), `issues` estimate columns; settings `time_tracking.remaining_mode`, `time_tracking.billable_default`, `time_tracking.hours_per_day`, `estimates.customer_visible_worklogs` (`data-model/03`); reporting: `daily_time_stats` (`data-model/04` 12.6) and the F23 time widgets (logged time per person: D-F23-9); entitlement `time_tracking` (`16-editions-and-plans.md`) | Existing specifications keep the classes they already carry (capability: Owner-approved, CAP-1; plan placement: Proposed / awaiting owner approval, PD-TIME-2). Parts of the owner's L1 list with thin specification today (a dedicated worklog audit view beyond the `worklog.*` events in `issue_events`; time reporting beyond logged hours and a billable split): Missing specification. **Existing conflict, not resolved here:** RULE-53 says ancestors' rollups are updated by trigger, whereas `data-model/02-issues-core.md` 3.6b says `rollup_*` stay later and remain 0 at launch (only direct `time_spent_s` is written; F04, R2-S3). Whether ancestor (epic and issue-ancestor) rollups ship at launch or later is an owner question; initiative rollups are not specified (Missing specification) | First release (F05 slice b, counted work units) for the worklog as specified. Ancestor rollups: launch (RULE-53) against later (data-model 3.6b), unresolved. No change |
| L2 Time capture | Start/stop timers, manual entry, timer history and correction, multiple timer/session handling, idle detection and recovery, timezone and overnight-session rules | Manual entry only (the worklog dialog, RULE-50 to RULE-52: `started_at`, `started_on` in the user's timezone). The "timers" in the SLA block are SLA clocks (F15), not time capture | Missing specification (timers, sessions, idle handling, correction, overnight rules) | Outside the first release (owner-approved Dec 5 2026, batch 44, B44-17); no release phase placed |
| L3 Timesheet management | Daily/weekly/monthly timesheets, submission and approval workflows, rejection/correction/resubmission, period locking and reopening, approval permissions and audit trail | Only an index note: `daily_time_stats` carries `(workspace_id, user_id, stat_date)` "timesheet" (`data-model/04` 12.6), which is a reporting rollup, not a timesheet entity. No approval, rejection or locking specification | Missing specification | Outside the first release (owner-approved Dec 5 2026, batch 44, B44-17); no release phase placed |
| L4 Cost and billing | User and role-based billing rates, internal cost rates, project/customer budgets, actual vs estimated cost, billable utilization, invoice/accounting exports | Only the boolean `worklogs.is_billable`, `time_tracking.billable_default` and the F23 billable split. Plan billing (F25) concerns Draqen's own subscriptions, not customer invoicing. `00-vision.md` lists time-based billing rates as an open scope question (PD-TIME-1) | Missing specification | Outside the first release (owner-approved Dec 5 2026, batch 44, B44-17); no release phase placed |
| L5 Resource planning | Capacity and availability, leave/time-off integration, utilization reporting, resource allocation, forecasting across teams and projects | Per-cycle capacity only: `member_capacity` (`capacity`, `availability_pct`, `time_off_days`) and F11 RULE-17, off by default (`cycles.capacity_enabled`); holidays belong to SLA calendars (F15), not to personal availability. No leave system, allocation or forecasting specification | Missing specification | Outside the first release (owner-approved Dec 5 2026, batch 44, B44-17); no release phase placed |

**Dependencies between the layers (Proposed / awaiting owner approval: design hypotheses for review; none is a decided requirement or dependency).**
- L2 timers and sessions would produce L1 worklogs (a stopped timer becomes a worklog), so L2 would probably build on L1; one option is to reuse its parsing, permission and rollup rules rather than add a second write path (a design choice for the owner, not a requirement).
- L3 timesheets summarise worklogs per person and period, so they need L1 entries (manual entry suffices; L2 is not required). Period locking would constrain L1 edit and delete (RULE-50 to RULE-52 would need a lock check) and would affect bulk writers and imports (F05-U26, F21).
- L4 needs time that is trustworthy enough to price: L3 approved time if approval is wanted, otherwise L1 time. It also needs rates and budgets, which have no source today, and a customer or project dimension (customers F14, projects F10).
- L5 might use L1 or L3 actuals for utilization and L4 cost data for cost-based forecasting; some forecasting or utilization designs may need neither approved timesheets nor cost data. A leave or time-off source does not exist beyond the per-cycle `time_off_days` field. It could extend the existing cycle capacity of F11.
- Cross-cutting for every layer: plan entitlements (`time_tracking` is one key today), customer visibility rules (L1 visibility ladder, section 6), security-level inheritance (S1 L10: worklogs inherit the issue level), the sync and rollup design (`daily_time_stats`).

**Ownership map (what each layer needs; names are to be proposed, none is decided).**

| Layer | Owning feature document | Data-model section | Permission atoms | Events | Plan entitlements | UI specification |
|---|---|---|---|---|---|---|
| L1 | This document (F05); reporting in F23 | `02-issues-core.md` 3.21, `issue_stats`; `04` 12.6 | Existing six `worklog.*` atoms | Existing `worklog.*` | Existing `time_tracking` | `ui/issue-detail.md`, `ui/dashboards.md` (time widget); no worklog-specific UI file |
| L2 | An extension of this document (F05) (owner-approved Dec 5 2026, batch 44, B44-17); the L2 text is not written yet | Missing specification (timer and session storage, correction history) | Kind needed: start/stop and manage own timers, correct or remove another user's timer; names to be proposed | Kind needed: timer started/stopped/discarded, entry corrected; names to be proposed | Missing specification (whether within `time_tracking` or a separate key) | Missing specification (timer control in header or detail, active-timer indicator, recovery prompt, shortcuts) |
| L3 | Its own feature document (owner-approved Dec 5 2026, batch 44, B44-17; number not assigned, not written yet) | Missing specification (timesheet, period, submission, approval, lock) | Kind needed: submit, approve/reject, reopen or lock periods, read others' timesheets; names to be proposed | Kind needed: submitted, approved, rejected, resubmitted, period locked/reopened; names to be proposed | Missing specification | Missing specification (timesheet page, approval inbox, period lock admin) |
| L4 | Its own feature document (owner-approved Dec 5 2026, batch 44, B44-17; number not assigned, not written yet) | Missing specification (rates, cost rates, budgets, export records) | Kind needed: manage rates and budgets, read cost data, run exports; names to be proposed | Kind needed: rate changed, budget threshold, export generated; names to be proposed | Missing specification | Missing specification (rate and budget admin, cost reports, export dialogs) |
| L5 | Its own feature document (owner-approved Dec 5 2026, batch 44, B44-17; number not assigned, not written yet) (cycle capacity lives in F11) | Missing specification (availability, leave, allocation, forecast); existing `member_capacity` is per cycle only | Kind needed: manage availability and leave, read utilization, plan allocation; names to be proposed | Kind needed: leave recorded, allocation changed; names to be proposed | Missing specification | Missing specification (capacity and utilization views, leave entry, allocation planner) |

**Owner decisions of Dec 5 2026 (batch 44, B44-17; answers to Q-TT-1, Q-TT-2 and Q-TT-4).** (1) L2 extends F05; L3, L4 and L5 each get their own feature document. (2) The order is L2, L3, L4, L5 (CAP-TT-9 accepted as the order). (3) Billing (L4) uses approved time only. (4) All of L2 to L5 stay outside the first release; no release phase is placed for any layer, and the candidate work unit names below remain proposals. Still open: Q-TT-3 (see the register note), Q-TT-5 to Q-TT-12, the entitlement keys and plans for L2 to L5 (PD-TIME-2), and every detailed requirement (Missing specification). **Proposed work units and release placement (the order is owner-approved; the work units are Proposed / awaiting owner approval).** Everything else in this table is a proposal for owner review. None of it is approved, none of it is counted by `tools/work-units/build.py`, and none of it changes a release placement. The "Missing specification" in each row must be written and accepted before any unit is created.

| Layer | Candidate work units (names only) | Rough dependencies | Suggested release placement (proposal) |
|---|---|---|---|
| L1 | Existing F05-U10, U21, U26, U28 (unchanged); candidate additions only if the owner wants them: worklog audit view, time-report additions | none beyond existing | Stays in the first release (existing placement) |
| L2 | Timer and session model and API; timer UI and recovery; idle detection; correction flow | L1 | After the first release, first of the new layers |
| L3 | Timesheet and period model; submission and approval workflow; period locking; timesheet UI and approval inbox | L1 (L2 optional) | After L2 or in parallel with L2, after the first release |
| L4 | Rate and cost-rate model; budgets; actual-vs-estimated reports; invoice and accounting export | L1, L3 if approval is wanted, F14 and F10 dimensions | After L3 |
| L5 | Availability and leave model; allocation; utilization reports; forecasting | L1, L3, L4 data; F11 cycle capacity | Last; after L4 |

**Open owner questions** (Q-TT-1, Q-TT-2 and Q-TT-4 are answered, see above) are listed in `review/stage1/DECISION-REGISTER.md` (questions Q-TT-1 to Q-TT-12) (for example: whether L2 to L5 each need their own feature document, whether timers and approvals sit inside the `time_tracking` entitlement, which release each layer targets, and what the first deliverable of each layer is).

## 2. Dependencies
### Consumed
| Module | Interface (assumed) | Use |
|---|---|---|
| `internal/authz` (A1-A3) | `authz.Can(ctx, actor, atom string, res authz.Resource) (authz.Decision, error)`; `authz.IssuePredicate(ctx, actor) sq.Sqlizer` (L1 + L1b security-level + customer predicate); `authz.FieldCan(ctx, actor, issue, fieldKey, "view"\|"edit")` | every handler; list queries embed the predicate |
| issues core | `issues.Service.Get(ctx, actor, ref string, inc Include) (*Issue, error)` and `keys.Resolve(ctx, tx, ref)` (UUID or KEY, follows moved-key aliases); **F04-U31** adds the port `issues.port.GetForUpdate(ctx, tx, actor, ref)`, `issues.port.BumpVersion(tx, id)`, `issues.port.UpdateContentColumns(tx, id, field, json, text)` (counters by triggers); `GET /v1/issues/{ref}?include=` base serializer | detail composite |
| `internal/events` (06) | `events.Emit(tx, events.Event) error` (writes `issue_events` row + outbox row, allocates `sync_id` once per tx); `events.ChangeGroup(ctx)` | all mutations |
| `internal/settings` (03) | `settings.Get[T](ctx, key, scope{team}) (T, error)` | `comments.*`, `files.max_upload_bytes`, `time_tracking.remaining_mode`, `estimates.customer_visible_worklogs`, `workflow.duplicate_behavior`, `service_desk.show_assignee_to_customers` |
| `internal/fieldcfg` (03) | `fieldcfg.Effective(ctx, userCtx, issue) (EffectiveFields, error)` (visible/required/customer_visible/customer_editable/labels/position per section and field) | which sections render; customer view; checklist/attachments sections customer visibility |
| `internal/storage` | `storage.PresignPut(ctx, key, PutOpts{ContentLength, ContentType, SHA256}) (url, headers)`, `PresignGet(ctx, key, GetOpts{Filename, Inline bool, TTL}) url`, `Head(ctx, key) (Meta)`, `Range(ctx, key, 0, 4096) []byte`, `Delete` | files |
| `internal/mentions` | `mentions.Replace(tx, entityType, entityID, issueID *uuid, visibility, actor, userIDs []uuid) (added []uuid)` (02 3.17) | content, comments |
| `internal/usage` (06) | `usage.Add(tx, "storage_bytes", n)` | quotas |
| `internal/jobs` (ADR-004) | `jobs.Enqueue(tx, kind, args)` | scan, purge |
| Canned (05) | `canned.Render(ctx, id uuid, ctx canned.IssueCtx) (richtext.Doc, error)`; REST `GET /v1/canned-responses` | composer picker (atom `canned.read`, entitlement `canned`) |
| Translation | REST `POST /v1/translate` `{target_type, target_id, field, to_lang}` returns `{text, from_lang, cached}`; `translation.use` | per-comment/field translate button |
| F20 git | REST `GET /v1/issues/{id}/git-links` (also `include=git_links`), `POST /v1/issues/{id}/git/branches`, `branch_name` field on issue serializer (`git.BranchName(issue, user)`) | git panel |
| SLA (05) | `include=sla` shape `IssueSLA[]` (`metric, state, due_at, started_at, target_s, paused, breached_at`), `POST /v1/issues/{id}/sla/override` | SLA block |
| Customers (05) | `include=customer` shape `{customer{id,name,tier,health}, requester{...}, request_ids[]}` | customer block |
| Sync/realtime (ADR-012) | SSE invalidations `{type,id,sync_id}`; `GET /v1/sync?since` | UI cache |
| Notifications (06) | consumes our events (catalogue `NT:` column) | no direct calls |

### Provided
```go
// internal/richtext
type Doc struct{ Schema int `json:"schema"`; Doc json.RawMessage `json:"doc"` }
type Options struct{ Profile Profile; Visibility string; MaxBytes int } // Profile: ProfileIssueField | ProfileComment | ProfileDocument
type Derived struct {
  Canonical Doc; Text string; Preview string // preview <= 500 chars
  MentionUserIDs, IssueLinkIDs, FileIDs, AnchorMarkIDs []uuid.UUID
}
func Normalize(in []byte, o Options) (Derived, error)   // validate + sanitise + canonicalise (sorted keys, stripped empty text nodes)
func ToMarkdown(d Doc) (string, error)                   // ?format=markdown
func ToEmailHTML(d Doc, r LinkResolver) (string, error)  // sanitised, for notifications
func Etag(d Doc) string                                   // hex(sha256(canonical)[:16])
type ValidationError struct{ Path string; Code string }  // codes in 7 RULE-2

// internal/comments
type Service interface {
  Create(ctx, actor, issueID, in CreateInput) (*Comment, []Warning, error)
  Edit(ctx, actor, id, in EditInput) (*Comment, error)
  Delete(ctx, actor, id) error ; Restore(ctx, actor, id) error
  SetResolved(ctx, actor, rootID, resolved bool) error
  ChangeVisibility(ctx, actor, id, to string) error
  List(ctx, actor, issueID, ListParams) (Page[Comment], error)
}
// internal/files
type Scanner interface{ Scan(ctx, key string, size int64) (ScanResult, error) } // noop => 'skipped'
func Authorize(ctx, actor, fileID) (FileAccess, error) // used by GET /v1/files/{id} and by other domains (kb, email)
// internal/timelog: Service.Create/Update/Delete + shared duration parser rules (client mirrors)
```
REST: section 4. Events: section 5. Sync entities provided to the UI store: section 9.

## 3. Data
Tables used (all owned by 02 unless marked): `issues` (3.6 content columns, counters), `issue_text_versions` (3.25), `comments` (3.15), `reactions` (3.16), `mentions` (3.17), `files` (3.18), `attachments` (3.19), `checklist_items` (3.20), `worklogs` (3.21), `issue_relations` (3.12), `issue_subscribers` (3.13), `issue_events` (3.24), `issue_shares` (01), `external_refs` (02 3.27, origin), `field_configs`/`settings` (03, read), `git_links` (06, read), `issue_sla` (05, read), `customers`, `customer_contacts` (05, read), `canned_responses` (05, read).

### 3.1 New table (F05-owned, module `issues`, request to 02 for placement in its migration folder)
`rich_text_file_refs`: maps editor-embedded images/files (`purpose='editor_image'`) to the entity that embeds them so download authorisation never trusts a bare file id.
| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | tenant FK `files` |
| file_id | uuid | no | composite FK `files(workspace_id,id)` |
| entity_type | text | no | `CHECK in ('issue_description','issue_acceptance_criteria','issue_resolution_notes','comment')` (same enum prefix as `mentions`) |
| entity_id | uuid | no | issue id (3 field types) or comment id |
| issue_id | uuid | no | composite FK `issues` CASCADE |
| visibility | text | no | `internal` / `customer`: derived (comment: external->customer; issue field: customer if issue `customer_shared` AND field config `customer_visible`, recomputed by the same tx that changes either) |
| created_at | timestamptz | no | default now() |
PK `(entity_type, entity_id, file_id)`; indexes `(file_id)` (download auth), `(issue_id)`. RLS standard. Rows are replaced on every content/comment write (diff). A file with no ref and no attachment after 24 h and `status='uploaded'` is purged by job `files.purge_orphans`.

### 3.2 Requests to other domains
| To | Request | Reason |
|---|---|---|
| 02 | index `ix_comments_roots (issue_id, created_at, id) WHERE parent_comment_id IS NULL` | thread list keyset |
| 02 | `worklogs`: allow `is_customer_visible` set only if setting `estimates.customer_visible_worklogs` (service enforced) | confirm |
| 03 | settings keys (section 13 Registry contributions) | switches |
| 06 | entitlement/job kinds/retention keys (section 13) | registry |
Migration ordering: `rich_text_file_refs` after `files`, `comments`, `issues`; no other DDL here.

### 3.3 Hot queries and indexes
```sql
-- comments tab (roots, ascending keyset); internal staff
SELECT c.* FROM comments c
WHERE c.issue_id=$1 AND c.parent_comment_id IS NULL
  AND ($vis_all OR c.visibility='external')            -- customers: external only (also RLS guard)
  AND (c.deleted_at IS NULL OR EXISTS (SELECT 1 FROM comments r WHERE r.parent_comment_id=c.id AND r.deleted_at IS NULL AND ($vis_all OR r.visibility='external')))
  AND ($after IS NULL OR (c.created_at,c.id) > ($after_ts,$after_id))
ORDER BY c.created_at, c.id LIMIT $first+1;           -- ix_comments_roots
-- replies for the page's roots (<= 20 each, then "load more")
SELECT * FROM (SELECT c.*, row_number() OVER (PARTITION BY parent_comment_id ORDER BY created_at,id) rn
 FROM comments c WHERE parent_comment_id = ANY($root_ids) AND ($vis_all OR visibility='external')) x WHERE rn<=20;  -- ix_comments_children
-- reaction aggregates for a page of comment ids
SELECT target_id, emoji, count(*), bool_or(user_id=$me) mine, (array_agg(user_id ORDER BY id))[1:5] sample
FROM reactions WHERE target_type='comment' AND target_id=ANY($ids) GROUP BY target_id, emoji;   -- (target_type,target_id)
-- history tab (filter=changes)
SELECT * FROM issue_events WHERE issue_id=$1 AND ($internal OR visibility='customer')
 AND type NOT LIKE 'comment.%' AND type NOT LIKE 'reaction.%'
 AND ($after IS NULL OR (created_at,id) < ($ts,$id)) ORDER BY created_at DESC, id DESC LIMIT $first+1;  -- (issue_id,created_at DESC,id DESC)
-- attachments grid
SELECT a.*, f.filename, f.mime_type, f.size_bytes, f.scan_status, f.width, f.height FROM attachments a
LEFT JOIN files f ON f.id=a.file_id WHERE a.issue_id=$1 AND a.deleted_at IS NULL
 AND ($internal OR (a.visibility='customer' AND (a.kind='link' OR f.scan_status IN ('clean','skipped'))))
ORDER BY a.created_at DESC, a.id DESC;    -- (issue_id,created_at) WHERE deleted_at IS NULL
```
`$vis_all` = actor has `comment.read.internal`. Per-issue comment sets are small (p95 < 200); tolerated up to 5k comments per issue (D-F05-4 caps).

## 4. API contract
Conventions: `12-api-conventions.md` (problem+json, `first/after`, `expected_version`, `Idempotency-Key` on POST, `last_sync_id` in write responses). Rate-limit cost: reads 1 + 0.1/scalar per object, `include` multipliers per convention; writes cost 5, `files/presign` 10, `translate` 20. All paths take `{id}` as UUID or issue key where an issue is addressed.

Rich-text field wire shape: `{ "json": {"schema":1,"doc":{...}}, "text": "...", "markdown"?: "...", "etag": "..." }`. Input accepts `json` only (text/markdown ignored; derived server-side).

Operations summary (permission atom in brackets; all also require `issue.read` through the predicate, 404 when invisible):
| Op | Atoms |
|---|---|
| `PUT /issues/{id}/content/{field}` | `issue.update` + `field.<description\|acceptance_criteria\|resolution_notes>.edit` |
| `GET /issues/{id}/description-versions[/{seq}]`, `POST .../{seq}/restore` | `issue.description_history.read` / `.restore` (+ field edit) |
| comments create | `comment.create.external` or `.internal`; inline: `comment.inline.create`; settings switches below |
| comment edit/delete/visibility/resolve | `comment.edit`, `comment.delete`, `comment.visibility.change`, `comment.thread.resolve` |
| reactions | `comment.react` (+ read of target) |
| files/attachments | `attachment.upload`, `attachment.read`/`.read.internal`, `attachment.visibility.set`, `attachment.delete` |
| checklist | `issue.checklist.manage` (read with `issue.read` when section visible) |
| worklogs | `worklog.read`, `worklog.read.customer`, `worklog.create/edit/delete`, `worklog.visibility.set` |
| relations | `issue.relation.manage` |
| subscribers | `issue.subscribe` (me), `issue.subscriber.manage` |
| events | `issue.history.read` (internal rows); customers get `visibility='customer'` rows with `issue.read` |

```yaml
# contract/issue-detail.yaml  (fragment merged into contract/openapi.yaml)
openapi: 3.1.0
info: { title: Draqen issue detail and collaboration, version: 1.0.0 }
paths:
  /v1/issues/{id}/content/{field}:
    put:
      operationId: putIssueContent
      x-write-envelope: bare   # the response carries both `version` and `content_version`
      summary: Autosave one rich-text section (description, acceptance criteria, resolution notes)
      x-permissions: [issue.update, "field.<field>.edit"]
      x-entitlement: core
      x-rate-cost: 5
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { name: field, in: path, required: true, schema: { enum: [description, acceptance_criteria, resolution_notes] } }
        - { $ref: '#/components/parameters/IdempotencyKey' }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [json, expected_etag]
              properties:
                json: { $ref: '#/components/schemas/RichTextDoc' }
                expected_etag: { type: [string, 'null'], description: 'etag from last read; null when the field was empty' }
                keep_anchors: { type: array, items: { type: string, format: uuid }, description: 'commentAnchor mark ids the client intentionally keeps (new inline comment)' }
      responses:
        '200': { description: saved, content: { application/json: { schema: { $ref: '#/components/schemas/ContentSaved' } } } }
        '409': { $ref: '#/components/responses/ContentConflict' }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
        '403': { $ref: '#/components/responses/Forbidden' }
        '404': { $ref: '#/components/responses/NotFound' }
  /v1/issues/{id}/description-versions:
    get:
      operationId: listTextVersions
      x-permissions: [issue.description_history.read]
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { name: field, in: query, schema: { enum: [description, acceptance_criteria, resolution_notes], default: description } }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/TextVersionPage' } } } }
  /v1/issues/{id}/description-versions/{seq}:
    get:
      operationId: getTextVersion
      x-permissions: [issue.description_history.read]
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { name: seq, in: path, required: true, schema: { type: integer, minimum: 1 } }
        - { name: field, in: query, schema: { enum: [description, acceptance_criteria, resolution_notes], default: description } }
        - { name: format, in: query, schema: { enum: [json, markdown], default: json } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/TextVersion' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
  /v1/issues/{id}/description-versions/{seq}/restore:
    post:
      operationId: restoreTextVersion
      x-write-envelope: bare
      x-permissions: [issue.description_history.restore, "field.<field>.edit"]
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { name: seq, in: path, required: true, schema: { type: integer, minimum: 1 } }
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [field, expected_etag], properties: { field: { enum: [description, acceptance_criteria, resolution_notes] }, expected_etag: { type: [string, 'null'] } } } } }
      responses:
        '200': { description: restored, content: { application/json: { schema: { $ref: '#/components/schemas/ContentSaved' } } } }
        '409': { $ref: '#/components/responses/ContentConflict' }
  /v1/issues/{id}/comments:
    get:
      operationId: listComments
      x-permissions: [comment.read.external, comment.read.internal]
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: order, in: query, schema: { enum: [asc, desc], default: asc } }
        - { name: visibility, in: query, schema: { enum: [all, internal, external], default: all } }
        - { name: anchor, in: query, schema: { enum: [any, none, active, orphaned], default: any } }
        - { name: resolved, in: query, schema: { type: boolean } }
        - { name: format, in: query, schema: { enum: [json, markdown], default: json } }
      responses:
        '200': { description: root comments with first 20 replies each, content: { application/json: { schema: { $ref: '#/components/schemas/CommentPage' } } } }
    post:
      operationId: createComment
      x-write-envelope: bare
      x-permissions: [comment.create.external, comment.create.internal, comment.inline.create]
      x-rate-cost: 5
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { $ref: '#/components/parameters/IdempotencyKey' }
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/CommentCreate' } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/CommentWrite' } } } }
        '403': { $ref: '#/components/responses/Forbidden' }
        '404': { $ref: '#/components/responses/NotFound' }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
  /v1/issues/{id}/comments/replies:
    get:
      operationId: listReplies
      x-permissions: [comment.read.external, comment.read.internal]
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { name: parent_comment_id, in: query, required: true, schema: { type: string, format: uuid } }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CommentPage' } } } }
  /v1/issues/{id}/comments/seen:
    post:
      operationId: markCommentsSeen
      x-write-envelope: bare
      summary: Customer read receipt for external comments (sets customer_seen_at once)
      x-permissions: [comment.read.external]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [comment_ids], properties: { comment_ids: { type: array, maxItems: 100, items: { type: string, format: uuid } } } } } }
      responses:
        '204': { description: ok }
  /v1/comments/{id}:
    get:
      operationId: getComment
      x-permissions: [comment.read.external, comment.read.internal]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Comment' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
    patch:
      operationId: updateComment
      x-write-envelope: bare
      summary: Edit body or change visibility (visibility change needs comment.visibility.change)
      x-permissions: [comment.edit, comment.visibility.change]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_version]
              properties:
                expected_version: { type: integer }
                body: { $ref: '#/components/schemas/RichTextDoc' }
                visibility: { enum: [internal, external] }
                acknowledge_hidden_mentions: { type: boolean }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CommentWrite' } } } }
        '403': { description: forbidden or edit window closed (code edit_window_closed / visibility_locked), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
    delete:
      operationId: deleteComment
      x-write-envelope: bare
      x-permissions: [comment.delete]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      responses:
        '200': { description: tombstoned (body removed for others), content: { application/json: { schema: { $ref: '#/components/schemas/Comment' } } } }
        '403': { $ref: '#/components/responses/Forbidden' }
  /v1/comments/{id}/restore:
    post:
      operationId: restoreComment
      x-write-envelope: bare
      summary: Undo a delete (author or admin, within issues.trash_retention_days)
      x-permissions: [comment.delete]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Comment' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
  /v1/comments/{id}/resolve:
    post:
      operationId: resolveThread
      x-write-envelope: bare
      x-permissions: [comment.thread.resolve]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      requestBody:
        content: { application/json: { schema: { type: object, properties: { resolved: { type: boolean, default: true } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Comment' } } } }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
  /v1/reactions:
    post:
      operationId: addReaction
      x-write-envelope: bare
      summary: Idempotent add
      x-permissions: [comment.react]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/ReactionRef' } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ReactionSummary' } } } }
        '403': { $ref: '#/components/responses/Forbidden' }
    delete:
      operationId: removeReaction
      x-write-envelope: bare
      x-permissions: [comment.react]
      parameters:
        - { name: target_type, in: query, required: true, schema: { enum: [issue, comment] } }
        - { name: target_id, in: query, required: true, schema: { type: string, format: uuid } }
        - { name: emoji, in: query, required: true, schema: { type: string, maxLength: 32 } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ReactionSummary' } } } }
  /v1/files/presign:
    post:
      operationId: presignFile
      x-write-envelope: bare
      x-permissions: [attachment.upload]
      x-rate-cost: 10
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/PresignRequest' } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/PresignResponse' } } } }
        '413': { description: too large (code file_too_large, extensions.limit_bytes), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
        '429': { $ref: '#/components/responses/RateLimited' }
  /v1/files/complete:
    post:
      operationId: completeFile
      x-write-envelope: bare
      x-permissions: [attachment.upload]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [file_id], properties: { file_id: { type: string, format: uuid } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/File' } } } }
        '409': { description: upload missing or size mismatch (codes upload_missing, size_mismatch), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { description: blocked type (code blocked_file_type), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /v1/files/{id}:
    get:
      operationId: getFile
      summary: Metadata, or 302 to a 60 s presigned GET when download=1 / inline=1
      x-permissions: [attachment.read, attachment.read.internal]
      parameters:
        - { $ref: '#/components/parameters/Id' }
        - { name: download, in: query, schema: { type: boolean } }
        - { name: inline, in: query, schema: { type: boolean }, description: 'only for allow-listed image mime types' }
      responses:
        '200': { description: metadata, content: { application/json: { schema: { $ref: '#/components/schemas/File' } } } }
        '302': { description: redirect to presigned GET, headers: { Location: { schema: { type: string } } } }
        '403': { description: forbidden or file_infected, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        '423': { description: scan pending for a customer-type viewer (code scan_pending; Retry-After 5), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /v1/issues/{id}/attachments:
    get:
      operationId: listAttachments
      x-permissions: [attachment.read, attachment.read.internal]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Attachment' } } } } } } }
    post:
      operationId: createAttachment
      x-write-envelope: bare
      summary: Attach an uploaded file (file_id) or a link (url)
      x-permissions: [attachment.upload]
      parameters: [ { $ref: '#/components/parameters/IssueRef' }, { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/AttachmentCreate' } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/Attachment' } } } }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
  /v1/attachments/{id}:
    patch:
      operationId: updateAttachment
      x-write-envelope: bare
      x-permissions: [attachment.visibility.set]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, properties: { visibility: { enum: [internal, customer] }, title: { type: string, maxLength: 255 } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Attachment' } } } }
    delete:
      operationId: deleteAttachment
      x-write-envelope: bare
      x-permissions: [attachment.delete]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      responses:
        '204': { description: soft-deleted }
  /v1/issues/{id}/checklist:
    get:
      operationId: listChecklist
      x-permissions: [issue.read]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ChecklistItem' } } } } } } }
    post:
      operationId: createChecklistItem
      x-write-envelope: bare
      x-permissions: [issue.checklist.manage]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [text], properties: { text: { type: string, minLength: 1, maxLength: 1000 }, assignee_id: { type: [string, 'null'], format: uuid }, after_id: { type: [string, 'null'], format: uuid, description: 'insert after this item; null = first; omitted = last' } } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/ChecklistItem' } } } }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
  /v1/checklist-items/{id}:
    patch:
      operationId: updateChecklistItem
      x-write-envelope: bare
      x-permissions: [issue.checklist.manage]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
                expected_version: { type: integer }
                text: { type: string, minLength: 1, maxLength: 1000 }
                is_done: { type: boolean }
                assignee_id: { type: [string, 'null'], format: uuid }
                after_id: { type: [string, 'null'], format: uuid }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ChecklistItem' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
    delete:
      operationId: deleteChecklistItem
      x-write-envelope: bare
      x-permissions: [issue.checklist.manage]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      responses:
        '204': { description: deleted }
  /v1/checklist-items/{id}/convert:
    post:
      operationId: convertChecklistItem
      x-write-envelope: bare
      summary: Create a sub-issue from the item (issues-core create) and remove or mark the item
      x-permissions: [issue.checklist.manage, issue.create]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      requestBody:
        content: { application/json: { schema: { type: object, properties: { issue_type_id: { type: string, format: uuid } } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { type: object, properties: { item: { $ref: '#/components/schemas/ChecklistItem' }, issue_id: { type: string, format: uuid }, identifier: { type: string } } } } } }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
  /v1/issues/{id}/worklogs:
    get:
      operationId: listWorklogs
      x-permissions: [worklog.read, worklog.read.customer]
      parameters: [ { $ref: '#/components/parameters/IssueRef' }, { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/WorklogPage' } } } }
    post:
      operationId: createWorklog
      x-write-envelope: bare
      x-permissions: [worklog.create, worklog.visibility.set]
      x-entitlement: time_tracking
      parameters: [ { $ref: '#/components/parameters/IssueRef' }, { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/WorklogInput' } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/WorklogWrite' } } } }
        '402': { $ref: '#/components/responses/EntitlementRequired' }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
  /v1/worklogs/{id}:
    patch:
      operationId: updateWorklog
      x-write-envelope: bare
      x-permissions: [worklog.edit, worklog.visibility.set]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      requestBody:
        content: { application/json: { schema: { allOf: [ { $ref: '#/components/schemas/WorklogInput' }, { type: object, required: [expected_version], properties: { expected_version: { type: integer } } } ] } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/WorklogWrite' } } } }
        '409': { $ref: '#/components/responses/Conflict' }
    delete:
      operationId: deleteWorklog
      x-write-envelope: bare
      x-permissions: [worklog.delete]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      responses:
        '200': { description: deleted, content: { application/json: { schema: { $ref: '#/components/schemas/WorklogWrite' } } } }
  /v1/issues/{id}/relations:
    get:
      operationId: listRelations
      x-permissions: [issue.read]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      responses:
        '200': { description: both directions, restricted far ends masked, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Relation' } } } } } } }
    post:
      operationId: createRelation
      x-write-envelope: bare
      x-permissions: [issue.relation.manage]
      parameters: [ { $ref: '#/components/parameters/IssueRef' }, { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [type, other_issue], properties: { type: { enum: [blocks, blocked_by, relates, duplicate] }, other_issue: { type: string, description: 'uuid or key' } } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/Relation' } } } }
        '409': { description: duplicate relation or blocks cycle (codes relation_exists, relation_cycle), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
  /v1/relations/{id}:
    delete:
      operationId: deleteRelation
      x-write-envelope: bare
      x-permissions: [issue.relation.manage]
      parameters: [ { $ref: '#/components/parameters/Id' } ]
      responses:
        '204': { description: deleted }
  /v1/issues/{id}/mark-duplicate:
    post:
      operationId: markDuplicate
      x-write-envelope: issue-family
      summary: Link as duplicate of the original and, per workflow.duplicate_behavior, move to the team Duplicate status. CANONICAL route (batch 33, W1B7-A1, proposal); F04 `POST /v1/issues/{ref}/duplicate-of` is an alias of this handler
      x-permissions: [issue.relation.manage, issue.update]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [original_issue, expected_version], properties: { original_issue: { type: string }, expected_version: { type: integer }, comment: { $ref: '#/components/schemas/RichTextDoc' } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, properties: { success: { type: boolean }, issue: { type: object }, relation: { $ref: '#/components/schemas/Relation' }, behavior_applied: { enum: [move_and_link, link_only] }, last_sync_id: { type: integer } } } } } }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
  /v1/issues/{id}/subscribers:
    get:
      operationId: listSubscribers
      x-permissions: [issue.read]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Subscriber' } }, subscribed: { type: boolean } } } } } }
    post:
      operationId: addSubscriber
      x-write-envelope: bare
      x-permissions: [issue.subscriber.manage]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [user_id], properties: { user_id: { type: string, format: uuid } } } } }
      responses:
        '201': { description: added, content: { application/json: { schema: { $ref: '#/components/schemas/Subscriber' } } } }
        '422': { $ref: '#/components/responses/ValidationOrGate' }
  /v1/issues/{id}/subscribers/me:
    post:
      operationId: subscribeMe
      x-write-envelope: bare
      x-permissions: [issue.subscribe]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Subscriber' } } } }
    delete:
      operationId: unsubscribeMe
      x-write-envelope: bare
      x-permissions: [issue.subscribe]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      responses:
        '204': { description: ok }
  /v1/issues/{id}/subscribers/{user_id}:
    delete:
      operationId: removeSubscriber
      x-write-envelope: bare
      x-permissions: [issue.subscriber.manage]
      parameters: [ { $ref: '#/components/parameters/IssueRef' }, { name: user_id, in: path, required: true, schema: { type: string, format: uuid } } ]
      responses:
        '204': { description: ok }
  /v1/issues/{id}/events:
    get:
      operationId: listIssueEvents
      x-permissions: [issue.history.read]
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { name: filter, in: query, schema: { enum: [all, comments, changes], default: all } }
        - { name: actor_type, in: query, schema: { type: array, items: { enum: [user, api_key, app, rule, loop, integration, sync, import, system, share_link] } } }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
      responses:
        '200': { description: newest first, content: { application/json: { schema: { $ref: '#/components/schemas/EventPage' } } } }
  /v1/issues/{id}/markdown:
    get:
      operationId: getIssueMarkdown
      summary: One issue as Markdown for Copy everything as Markdown (batch 33 proposal, F05-U37). Same visibility predicate as the detail; never returns what the viewer cannot read
      x-permissions: [issue.read]
      x-rate-limit-cost: 5
      parameters:
        - { $ref: '#/components/parameters/IssueRef' }
        - { name: include, in: query, schema: { type: array, items: { enum: [comments, sub_issues, relations, properties, acceptance_criteria, resolution_notes] }, default: [properties, acceptance_criteria] } }
      responses:
        '200': { description: Markdown, content: { text/markdown: { schema: { type: string } } } }
        '404': { $ref: '#/components/responses/NotFound' }
        '422': { description: 'too_large (over 200 KB; omit comments), validation_failed', content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  /v1/issues/{id}/capabilities:
    get:
      operationId: getIssueCapabilities
      summary: Effective switches, limits and per-section permissions for the viewer (drives hidden/disabled UI)
      x-permissions: [issue.read]
      parameters: [ { $ref: '#/components/parameters/IssueRef' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/Capabilities' } } } }
components:
  parameters:
    IssueRef: { name: id, in: path, required: true, schema: { type: string }, description: issue UUID or key (DQ-123) }
    Id: { name: id, in: path, required: true, schema: { type: string, format: uuid } }
    First: { name: first, in: query, schema: { type: integer, minimum: 1, maximum: 250, default: 50 } }
    After: { name: after, in: query, schema: { type: string } }
    IdempotencyKey: { name: Idempotency-Key, in: header, schema: { type: string, maxLength: 128 } }
  responses:
    Forbidden: { description: forbidden, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    NotFound: { description: not found or not visible, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    Conflict: { description: conflict (returns current object in extensions.current), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    ContentConflict: { description: 'etag mismatch; extensions.current holds json, text, etag, editor', content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    ValidationOrGate: { description: validation_failed or gate_failed, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    EntitlementRequired: { description: entitlement_required (extensions.feature), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    RateLimited: { description: ratelimited, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string }
        code: { enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, internal, file_too_large, upload_missing, size_mismatch, blocked_file_type, file_infected, scan_pending, edit_window_closed, visibility_locked, feature_disabled, relation_exists, relation_cycle, anchor_not_found, hidden_mention_unacknowledged, limit_reached] }
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields: { type: array, items: { type: object, properties: { path: { type: string }, message: { type: string }, code: { type: string } } } }
        extensions: { type: object, additionalProperties: true }
    RichTextDoc:
      type: object
      required: [schema, doc]
      properties:
        schema: { const: 1 }
        doc: { type: object, description: 'ProseMirror JSON, node whitelist in section 8.1', required: [type], properties: { type: { const: doc }, content: { type: array } } }
    RichText:
      type: object
      properties:
        json: { $ref: '#/components/schemas/RichTextDoc' }
        text: { type: string }
        markdown: { type: string, description: 'only with ?format=markdown' }
        etag: { type: string }
    ContentSaved:
      type: object
      properties:
        success: { type: boolean }
        field: { enum: [description, acceptance_criteria, resolution_notes] }
        content: { $ref: '#/components/schemas/RichText' }
        version: { type: integer, description: issue scalar version (unchanged by a content save, R2-O1) }
        content_version: { type: integer, description: issues.content_version after the save (R2-O1) }
        text_version_seq: { type: [integer, 'null'], description: 'seq of the history row written, null when coalesced' }
        orphaned_comment_ids: { type: array, items: { type: string, format: uuid } }
        last_sync_id: { type: integer }
    TextVersion:
      type: object
      properties:
        seq: { type: integer }
        field: { type: string }
        reason: { enum: [edit, restore, import, sync] }
        editor: { $ref: '#/components/schemas/ActorRef' }
        created_at: { type: string, format: date-time }
        content: { $ref: '#/components/schemas/RichText' }
    TextVersionPage:
      type: object
      properties:
        nodes: { type: array, items: { $ref: '#/components/schemas/TextVersion' } }
        page_info: { $ref: '#/components/schemas/PageInfo' }
    PageInfo:
      type: object
      properties: { has_next_page: { type: boolean }, has_previous_page: { type: boolean }, start_cursor: { type: [string, 'null'] }, end_cursor: { type: [string, 'null'] } }
    ActorRef:
      type: object
      properties:
        type: { enum: [user, customer, api_key, app, rule, loop, integration, sync, import, system, share_link] }
        id: { type: [string, 'null'], format: uuid }
        name: { type: [string, 'null'] }
        avatar_url: { type: [string, 'null'] }
    CommentCreate:
      type: object
      required: [visibility, body]
      properties:
        visibility: { enum: [internal, external] }
        body: { $ref: '#/components/schemas/RichTextDoc' }
        parent_comment_id: { type: [string, 'null'], format: uuid }
        anchor:
          type: [object, 'null']
          required: [field, mark_id, quote]
          properties: { field: { enum: [description, acceptance_criteria, resolution_notes] }, mark_id: { type: string, format: uuid }, quote: { type: string, maxLength: 500 } }
        attachment_file_ids: { type: array, maxItems: 10, items: { type: string, format: uuid } }
        canned_response_id: { type: [string, 'null'], format: uuid, description: 'audit only; body already rendered by client from canned.Render' }
        acknowledge_hidden_mentions: { type: boolean, default: false }
        set_status_id: { type: [string, 'null'], format: uuid, description: 'Send and set status (one atomic request; gates apply, 422 gate_failed)' }
        source: { enum: [web, api, slack, teams], default: web }
    Comment:
      type: object
      properties:
        id: { type: string, format: uuid }
        issue_id: { type: string, format: uuid }
        parent_comment_id: { type: [string, 'null'], format: uuid }
        author: { $ref: '#/components/schemas/ActorRef' }
        visibility: { enum: [internal, external] }
        body: { $ref: '#/components/schemas/RichText' }
        source: { type: string }
        source_lang: { type: [string, 'null'] }
        anchor: { type: [object, 'null'], properties: { field: { type: string }, mark_id: { type: string }, quote: { type: string }, state: { enum: [active, orphaned] } } }
        is_deleted: { type: boolean }
        edited_at: { type: [string, 'null'], format: date-time }
        resolved_at: { type: [string, 'null'], format: date-time }
        resolved_by_id: { type: [string, 'null'], format: uuid }
        customer_seen_at: { type: [string, 'null'], format: date-time }
        reactions: { type: array, items: { $ref: '#/components/schemas/ReactionSummaryItem' } }
        attachments: { type: array, items: { $ref: '#/components/schemas/Attachment' } }
        reply_count: { type: integer }
        replies: { type: array, items: { $ref: '#/components/schemas/Comment' } }
        replies_next: { type: [string, 'null'] }
        can: { type: object, properties: { edit: { type: boolean }, delete: { type: boolean }, resolve: { type: boolean }, react: { type: boolean }, change_visibility: { type: boolean } } }
        version: { type: integer }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
    CommentPage:
      type: object
      properties:
        nodes: { type: array, items: { $ref: '#/components/schemas/Comment' } }
        page_info: { $ref: '#/components/schemas/PageInfo' }
    CommentWrite:
      type: object
      properties:
        success: { type: boolean }
        comment: { $ref: '#/components/schemas/Comment' }
        warnings: { type: array, items: { type: object, properties: { code: { type: string }, user_id: { type: string, format: uuid } } } }
        issue: { type: object, description: 'present when set_status_id was applied' }
        last_sync_id: { type: integer }
    ReactionRef:
      type: object
      required: [target_type, target_id, emoji]
      properties: { target_type: { enum: [issue, comment] }, target_id: { type: string, format: uuid }, emoji: { type: string, minLength: 1, maxLength: 32 } }
    ReactionSummaryItem:
      type: object
      properties: { emoji: { type: string }, count: { type: integer }, mine: { type: boolean }, sample_user_ids: { type: array, items: { type: string, format: uuid }, description: 'staff viewers only; omitted for customers and guests (R3B-S1)' } }
    ReactionSummary:
      type: object
      properties: { target_type: { type: string }, target_id: { type: string, format: uuid }, reactions: { type: array, items: { $ref: '#/components/schemas/ReactionSummaryItem' } }, last_sync_id: { type: integer } }
    PresignRequest:
      type: object
      required: [filename, size_bytes, content_type, sha256_base64]
      properties:
        filename: { type: string, maxLength: 255 }
        size_bytes: { type: integer, minimum: 1 }
        content_type: { type: string }
        sha256_base64: { type: string, description: 'base64 SHA-256 of the bytes; signed as x-amz-checksum-sha256' }
        purpose: { enum: [attachment, editor_image], default: attachment }
        issue_id: { type: string, description: 'uuid or key; authorises the upload and applies per-issue limits' }
        source: { enum: [ui, paste, camera, api], default: ui }
    PresignResponse:
      type: object
      properties:
        file_id: { type: string, format: uuid }
        method: { const: PUT }
        url: { type: string }
        headers: { type: object, additionalProperties: { type: string } }
        expires_at: { type: string, format: date-time }
        max_bytes: { type: integer }
    File:
      type: object
      properties:
        id: { type: string, format: uuid }
        filename: { type: string }
        mime_type: { type: string }
        size_bytes: { type: integer }
        width: { type: [integer, 'null'] }
        height: { type: [integer, 'null'] }
        scan_status: { enum: [pending, clean, infected, error, skipped] }
        status: { enum: [pending, uploaded, deleted] }
        thumbnail_url: { type: [string, 'null'], description: 'present only for images, signed 5 min' }
    AttachmentCreate:
      type: object
      required: [kind]
      properties:
        kind: { enum: [file, link] }
        file_id: { type: string, format: uuid }
        url: { type: string, pattern: '^https?://' }
        title: { type: string, maxLength: 255 }
        visibility: { enum: [internal, customer], default: internal }
        source: { enum: [upload, paste], default: upload }
    Attachment:
      type: object
      properties:
        id: { type: string, format: uuid }
        issue_id: { type: string, format: uuid }
        comment_id: { type: [string, 'null'], format: uuid }
        kind: { enum: [file, link] }
        file: { oneOf: [ { $ref: '#/components/schemas/File' }, { type: 'null' } ] }
        url: { type: [string, 'null'] }
        title: { type: [string, 'null'] }
        visibility: { enum: [internal, customer] }
        created_by: { $ref: '#/components/schemas/ActorRef' }
        created_at: { type: string, format: date-time }
    ChecklistItem:
      type: object
      properties:
        id: { type: string, format: uuid }
        issue_id: { type: string, format: uuid }
        text: { type: string }
        is_done: { type: boolean }
        assignee_id: { type: [string, 'null'], format: uuid }
        done_at: { type: [string, 'null'], format: date-time }
        done_by_id: { type: [string, 'null'], format: uuid }
        sort_key: { type: string }
        converted_issue: { type: [object, 'null'], properties: { id: { type: string }, identifier: { type: string } } }
        version: { type: integer }
    WorklogInput:
      type: object
      properties:
        seconds: { type: integer, minimum: 1, maximum: 604800 }
        started_at: { type: string, format: date-time }
        description: { type: [string, 'null'], maxLength: 4000 }
        is_billable: { type: boolean }
        is_customer_visible: { type: boolean }
        remaining_estimate_after_s: { type: [integer, 'null'], minimum: 0, description: 'only honoured when time_tracking.remaining_mode=manual' }
    Worklog:
      allOf:
        - $ref: '#/components/schemas/WorklogInput'
        - type: object
          properties: { id: { type: string, format: uuid }, issue_id: { type: string, format: uuid }, user: { $ref: '#/components/schemas/ActorRef' }, started_on: { type: string, format: date }, version: { type: integer }, can: { type: object, properties: { edit: { type: boolean }, delete: { type: boolean } } } }
    WorklogPage:
      type: object
      properties:
        nodes: { type: array, items: { $ref: '#/components/schemas/Worklog' } }
        totals: { type: object, properties: { time_spent_s: { type: integer }, original_estimate_s: { type: [integer, 'null'] }, remaining_estimate_s: { type: [integer, 'null'] }, rollup_time_spent_s: { type: integer }, customer_visible_s: { type: integer } } }
        page_info: { $ref: '#/components/schemas/PageInfo' }
    WorklogWrite:
      type: object
      properties:
        success: { type: boolean }
        worklog: { $ref: '#/components/schemas/Worklog' }
        issue_time: { type: object, properties: { time_spent_s: { type: integer }, remaining_estimate_s: { type: [integer, 'null'] }, rollup_time_spent_s: { type: integer } } }
        last_sync_id: { type: integer }
    Relation:
      type: object
      properties:
        id: { type: string, format: uuid }
        type: { enum: [blocks, blocked_by, relates, duplicate, duplicate_of] , description: 'viewer-relative direction; stored rows use blocks/relates/duplicate' }
        other: { type: object, properties: { restricted: { type: boolean }, id: { type: string }, identifier: { type: string }, title: { type: string }, status: { type: object }, issue_type_id: { type: string } } }
        created_at: { type: string, format: date-time }
    Subscriber:
      type: object
      properties: { user: { $ref: '#/components/schemas/ActorRef' }, state: { enum: [subscribed, unsubscribed] }, source: { type: string } }
    EventPage:
      type: object
      properties:
        nodes:
          type: array
          items:
            type: object
            properties:
              id: { type: string, format: uuid }
              type: { type: string }
              actor: { $ref: '#/components/schemas/ActorRef' }
              origin: { type: [object, 'null'] }
              payload: { type: object, additionalProperties: true }
              updated_from: { type: [object, 'null'] }
              subject_type: { type: [string, 'null'] }
              subject_id: { type: [string, 'null'], format: uuid }
              change_group_id: { type: string, format: uuid }
              created_at: { type: string, format: date-time }
        page_info: { $ref: '#/components/schemas/PageInfo' }
    Capabilities:
      type: object
      properties:
        comment_settings:
          type: object
          properties:
            allow_threads: { type: boolean }
            allow_reactions: { type: boolean }
            allow_edit_window_minutes: { type: integer }
            allow_delete: { type: boolean }
            allow_resolve: { type: boolean }
            allow_canned: { type: boolean }
            allow_translate: { type: boolean }
            allow_inline: { type: boolean }
            default_visibility: { enum: [last_used, internal, external] }
        limits: { type: object, properties: { max_upload_bytes: { type: integer }, max_attachments_per_issue: { type: integer }, max_checklist_items: { type: integer }, blocked_extensions: { type: array, items: { type: string } } } }
        sections: { type: object, additionalProperties: { type: object, properties: { visible: { type: boolean }, editable: { type: boolean }, required: { type: boolean } } } }
        can: { type: object, additionalProperties: { type: boolean }, description: 'keys: comment_internal, comment_external, inline_comment, upload, worklog_create, relation_manage, checklist_manage, subscriber_manage, history_read, description_history, visibility_set, reopen, translate, canned' }
        time_tracking: { type: object, properties: { remaining_mode: { enum: [manual, auto] }, customer_visible_worklogs: { type: boolean } } }
        duplicate_behavior: { enum: [move_and_link, link_only, 'off'] }
        assignee_display: { enum: [names, team, hidden] }
```

### 4.1 Detail composite
`GET /v1/issues/{ref}?include=` (owned by issues core) delegates sections to F05 assemblers through `detail.Section` registry: `include=checklist,relations,attachments,subscribers,worklog_summary,origin,comment_counts` (this feature) plus `assignees,labels,components,parent,sub_issues,git_links,customer,sla,custom_fields` (others). Cost model: bounded to 50 per relation. Rich-text sections returned as `{json,text,etag}` (+markdown on `?format=markdown`). Customer member types receive the already-filtered object (RULE-30).

## 5. Events, notifications, webhooks, realtime
No new catalogue entries are required (addenda: none, see section 13). Emitted (names exactly as `catalogs/events.md` / addendum 02):
| Event | From | Notes |
|---|---|---|
| `issue.content_changed` | content PUT, restore | `field, content_version_id, added_mention_user_ids (filtered by the audience of the event, F19 closure rule, R3B-S1), added_mention_issue_ids, restored_from_version_id?`; one event per field; `updated_from={<field>_text_hash}` |
| `comment.created` / `comment.updated` / `comment.deleted` / `comment.restored` / `comment.visibility_changed` / `comment.resolved` / `comment.unresolved` | comments service | `is_first_staff_reply`, `is_customer_reply` computed from `issues.last_agent_reply_at`/author type |
| `reaction.added` / `reaction.removed` | reactions | visibility = target's |
| `attachment.created` / `attachment.updated` / `attachment.visibility_changed` / `attachment.removed` | attachments | |
| `file.upload_completed`, `file.scan_completed`, `file.deleted` | files | internal only; scanner hook consumes `file.upload_completed` |
| `checklist_item.created/updated/completed/uncompleted/deleted/converted` | checklist | converted payload carries `issue_id` of the new sub-issue (also `issue.created` with `source=convert` from issues core) |
| `worklog.created/updated/deleted` | worklogs | `remaining_estimate_adjusted_s` |
| `issue_relation.created/deleted`, `issue.duplicate_marked` | relations | |
| `subscriber.added/removed` | subscribers | `reason` per 02 list |
Consumed: `git_link.*`, `issue_sla.*`, `issue.*`, `customer.*` only as realtime invalidations (SSE `{type,id,sync_id}`), and `file.scan_completed` (own).
Notifications triggered (`NT:` in catalogue): `mention` (content, comments), `reply`, `customer_reply`, `ticket_reply` (external comment to customer audience), `comment_added` rule trigger. External comment emails are sent by the email channel feature from `comment.created` where `visibility=external`; internal never.
Webhooks: Comment, Attachment, Worklog, Reaction resource models per catalogue; internal comments excluded unless `include_internal`.
Realtime: invalidation per event; UI refetches by id (comment/attachment/etc.) or patches from the `last_sync_id` response of own writes.

## 6. Permissions and visibility
Existing atoms only (no new atoms; addendum not needed): listed in section 4 table. Scopes as per catalogue. Default grants: 02-catalog (`comment.edit`/`delete`/`attachment.delete`/`worklog.edit` `own_only` for most roles; Customer roles hold `C:o`/`C:c` conditions).
- **Visibility ladder** (checked in this order): security level L1b + issue predicate -> `issue.read` -> section field config (`customer_visible`) for customers -> per-object (`comments.visibility`, `attachments.visibility`, `worklogs.is_customer_visible`, `issue_events.visibility`). DB restrictive RLS guards on `comments`, `attachments`, `issue_events` mean a bug cannot leak internal rows to a customer-type connection.
- Customers/guests: external comments only; their composer has no toggle (always external); attachments `customer` only; history rows `customer` only; worklogs only if `is_customer_visible` AND team allows (`estimates.customer_visible_worklogs`) and atom `worklog.read.customer`; no checklist unless field config says; sub-issues/relations shown only for visible far ends (`restricted` masked entries are NOT returned to customers at all, count excluded); assignees per `service_desk.show_assignee_to_customers` applied in the API serializer (names: names; team: team object only; hidden: omitted); reporter name shown; internal role fields never.
- Guests via `issue_shares`: same as customers; share grant gives read of external comments; `comment.create.external` only if the share `level` allows comment.
- Audit level: `log` for all writes (per catalogue); `security` for `comment.visibility.change` to internal after exposure (override) and hidden-mention acknowledgement.
- Idempotency: all POST accept `Idempotency-Key`; `expected_version`/`expected_etag` on edits.

## 7. Business rules and edge cases
Rich text
- RULE-1 Content writes accept only `{schema:1, doc}`; server re-serialises canonical JSON, derives `*_text` in the same tx, bumps `issues.content_version` (never `issues.version`, R2-O1), writes `issue_text_versions` (coalesced: new row only if last row for field older than 10 min or by another editor; row holds the overwritten body), replaces `mentions`, `rich_text_file_refs`, reconciles inline-comment anchors, emits `issue.content_changed` (skipped if canonical JSON identical = no-op 200 with no event, no `sync_id`: a retry after a lost response with an equal etag returns 200, not 409). **Single write path (AB-09):** every path that writes a rich text field (content PUT, restore, PATCH `resolution_notes`, create, mark-duplicate, bulk writers, import and sync sinks) calls `issuecontent.ApplyTx(tx, ...)`, which runs Normalize, mentions replace, file-ref replace, version append and anchor reconcile; a caller that does not is a defect, with a contract test per caller (F05-U24; F05-U26, U27, U28 and the F04 PATCH unit reference it). **Coalescing (R3B-L2):** `issue.content_changed`, history and webhook output are coalesced per `(actor, field)` for 2 minutes or on blur (event written on the first save and closed on blur or timeout; the save itself persists immediately); client debounce 2 s with a 10 s max-wait (**proposals**, UNVERIFIED); the first-party editor PUT costs 1 against the rate bucket. **Lock mode:** the issue row is taken `FOR NO KEY UPDATE` by every writer (content PUT, comment create, counters); `FOR KEY SHARE` only for FK-only readers. Counters live on `issue_stats` (`data-model/02` 3.6b), never on `issues`. `Normalize` runs before the transaction opens, not inside the row lock. Lock order: `data-model/02` 3.1.
- RULE-2 Rejection codes (422 `validation_failed`, field path in `fields[]`): `richtext_unknown_node`, `richtext_unknown_mark`, `richtext_bad_attr`, `richtext_too_deep` (depth > 20), `richtext_too_large` (> 1 MiB text or > 2 MiB JSON or > 20 000 nodes), `richtext_bad_link` (scheme not in `http, https, mailto, tel`), `richtext_bad_file` (file not in workspace, not `uploaded`, not clean/skipped, or caller cannot read it), `richtext_bad_mention` (user not in workspace member list, or not allowed in this visibility), `richtext_bad_issue_link` (not visible to writer).
- RULE-3 Etag conflicts: `expected_etag` is hex(sha256(canonical json))[:16] of the stored field (null for empty). Mismatch -> 409 `conflict` with `extensions.current`; UI shows "changed by X" diff and offers keep mine / take theirs / merge (TipTap three-way using the last-synced base). Changes to other issue fields never conflict with a content save.
- RULE-4 Removing a `commentAnchor` mark marks its comment `anchor_state='orphaned'` (returned in `orphaned_comment_ids`; comment stays, shows quoted text); re-adding the same `mark_id` (undo) sets `active`. Marks not in `keep_anchors` and absent from the stored previous doc are rejected with `anchor_not_found` (a client may only introduce marks it will comment on within 10 minutes; an unattached mark older than that is stripped on next save). **Inline anchored comments are tagged after first release (R3B-O2, flag `issue_detail.inline_comments` default off):** the `commentAnchor` mark is reserved in schema v1 and the protocol above is not built in the first release.
- RULE-5 Mentions/links are nodes with ids; renames never break. Mentioning a user who cannot see the issue (security level / customer predicate) is allowed, the server silently does not notify, and there is **no chip, no warning and no `mention_cannot_see` confirmation** to the writer (R3B-S1: no access probe). Mention and issue-link labels are resolved **per viewer at read time**: the stored JSON holds ids, and a rendered response never carries a cached label. An external comment may reference only customer-visible targets (rewritten to plain text on write; `richtext_bad_issue_link` for the writer's own visibility remains).
- RULE-6 Markdown: `?format=markdown` on every rich-text response; golden-tested; cached in `rich_text_cache(hash,format)` when 06 provides it, otherwise computed per request (<2 ms typical).
- RULE-7 Restore from history writes the current body as a version first (reason `restore`), then sets the field, emits `issue.content_changed` with `restored_from_version_id` through `ApplyTx` (RULE-1). Restoring needs the field's `edit` atom; version row bodies are never returned to customers.
- RULE-8 Resolution notes can be required on transition to a done category (gate, issues core). The content PUT never triggers gates; the status PATCH carries the missing field per `gate_failed.missing`; the detail page opens the gate dialog and submits `PATCH status + resolution_notes` atomically (the editor inside the dialog uses the same component, saving via the PATCH body, not the PUT).
Comments
- RULE-10 Visibility must be explicit. Customers/guests can only create `external`; any `internal` from them -> 403 `forbidden`.
- RULE-11 `comments.allow_threads=false`: `parent_comment_id` rejected 422 `feature_disabled`; existing threads stay readable. Thread parent must be a root (`CHECK` trigger) and the parent must share the visibility being used or be external when replying external (reply to internal root with external body -> 422); replying internal to an external root is allowed.
- RULE-12 Edit window: author may edit while `now - created_at <= comments.allow_edit_window_minutes` (0 = authors cannot edit). A non-author with unconditional `comment.edit` (admin) bypasses the window. On edit: `edited_at` set, `version++`, mentions diff, emit `comment.updated`. Edits to external comments are not re-emailed.
- RULE-13 Delete: allowed when `comments.allow_delete` AND (`comment.delete` own condition or unconditional). Soft delete: body replaced by tombstone for others (`is_deleted:true`, empty body), kept as tombstone if it has replies, counters decremented, retention 30 days then body purge; author/admin may restore (`comment.restored`) within retention; restore re-increments counters. Replies of a deleted root stay visible. Email already sent is not recalled.
- RULE-14 Visibility change: internal -> external needs `comment.visibility.change`, sets `exposed_at`, notifies customer, emits `comment.visibility_changed`; also flips `attachments.visibility` of its attachments (`internal`->`customer`) and `rich_text_file_refs.visibility`. External -> internal is denied (403 `visibility_locked`) once `exposed_at` is set, unless the actor holds `comment.visibility.override` (runs under the NOLOGIN role `draqen_visibility_override`, `SET LOCAL ROLE`, audit `security`, reason required in `extensions`; DEC-1); in the override path `exposed_at` stays set.
- RULE-15 Hidden-mention warning: an external comment mentioning a user hidden from customers (`workspace_members.is_hidden_from_customers` per 01, or team-hidden) returns 422 `hidden_mention_unacknowledged` unless `acknowledge_hidden_mentions=true`; with the flag the mention renders as plain name text for customers and creates no notification to the customer; audit `security` row `comment.hidden_mention_ack`.
- RULE-16 Staff first external reply sets `issue_support.last_agent_reply_at`; customer author sets `issue_support.last_customer_reply_at` (`data-model/02` 3.6a; never `issues`); `is_first_staff_reply` true when no earlier external staff comment (SLA first-response stop signal, consumed by SLA feature via event).
- RULE-17 Resolve: only root comments, only `comments.allow_resolve`; `resolved_at`/`resolved_by_id`; reply to a resolved thread keeps it resolved; UI collapses resolved threads. Inline-anchored comment threads resolve like others (anchor highlight dimmed).
- RULE-18 Reactions: unique `(target_type,target_id,user_id,emoji)`; add is idempotent; max 20 distinct emojis per target (422 `limit_reached`); reaction on a comment requires read of that comment; disabled by `comments.allow_reactions` (422 `feature_disabled`); reactions on deleted comment rejected.
- RULE-19 Inline comments: `comments.allow_inline` and `comment.inline.create`; staff-internal feature, anchored comments (after first release, RULE-4) are always `internal` (customers never see anchors; field text is returned with `commentAnchor` marks stripped for customer connections); an anchored comment cannot have `parent_comment_id`; replies to it are normal thread replies.
- RULE-20 Canned: picker only if `comments.allow_canned` AND `canned.read` AND entitlement `canned`; the client inserts the rendered doc (variables resolved by `canned.Render` with issue/customer/agent context); canned id kept in event payload as `canned_response_id` (audit only).
- RULE-21 Translate: button per comment/field when `comments.allow_translate` AND `translation.use` AND entitlement `translation` AND `source_lang` differs from viewer language; calls `POST /v1/translate`; result is never persisted into the comment; "show original" toggles; customers can translate only external content they can read.
- RULE-22 Send & set status: `set_status_id` applies the comment and the transition in one tx; a gate failure (`gate_failed`) rolls back both and the composer keeps its draft; required-comment gates (C3) prompt the composer inline in the transition dialog and send the body in the same PATCH.
- RULE-23 Composer drafts persist per `(issue, visibility)` in the local store (not server) and survive navigation; restore on reopen; cleared on success.
Files and attachments
- RULE-30 Presign: validates `size_bytes <= files.max_upload_bytes` (10 MiB default, <= 25 MiB workspace cap, instance cap 100 MiB), extension not in blocked list (`exe, bat, cmd, com, scr, msi, ps1, vbs, jar, dll, apk, app, dmg, iso`; configurable list `attachments.blocked_extensions` instance-level plus workspace additions), per-issue count `attachments.max_per_issue` (200), per-comment 10, per-workspace storage quota (06 entitlement `storage_gb`; exceed -> 402 `entitlement_required` feature `storage_gb`). Returns single PUT (no multipart at launch) with signed `Content-Length`, `Content-Type`, `x-amz-checksum-sha256`; TTL 10 min; creates `files` row `pending` with `files.uploaded_by_id` = the actor (R3B-O1).
- RULE-31 Complete: HEAD the object (exists, size equal -> else 409 `upload_missing`/`size_mismatch`), sniff first 4 KiB with magic bytes (mime stored from sniff; if sniffed type is in blocked set -> delete object, 422 `blocked_file_type`; mismatch between claimed and sniffed allowed but sniffed wins and `inline` disabled), compute dimensions for images (decode config only), set `sha256` from checksum header, `status='uploaded'`, emit `file.upload_completed`, enqueue `files.scan`. Idempotent. **Only the uploader may complete** (403 otherwise; R3B-O1).
- RULE-32a Scanner default for customer uploads (R3B-O3): customer-uploaded files are scanned on every plan when the service desk is enabled (adapter behind the `Scanner` port: ClamAV sidecar or layer for self-hosters; ClamAV memory and cold-start cost on Lambda UNVERIFIED). The setting `files.scan.enabled` defaults **off** like every feature, but cannot be off while `customers` is on, so enabling customer uploads fails closed without a scanner. `pending` images are visible to the uploader and staff, blocked for customers; the editor's own pasted images are not blocked by scan state (save does not fail with 422 while pending). Plan matrix row in F25; F16 inbound attachments use the same gate (F16 not read in this pass, UNVERIFIED).
- RULE-32 Scan hook: `Scanner.Scan` result sets `scan_status`; `infected` -> object quarantined (moved to `quarantine/` prefix), `attachments` hidden for everyone but `attachment.read.internal` admins who see a red "blocked" tile, event `file.scan_completed`; `error` retries 3x then stays `error` (treated as pending for customers, downloadable by staff with warning); noop scanner (default dev, default launch for non-Business plans) writes `skipped`.
- RULE-33 Download: `GET /v1/files/{id}?download=1` authorises via `files.Authorize` = exists an `attachments` row (not deleted, issue visible to actor, visibility rule) OR a `rich_text_file_refs` row meeting the same rule; then 302 to presigned GET TTL 60 s with `Content-Disposition: attachment; filename*=UTF-8''...` and `X-Content-Type-Options: nosniff`; inline only for mime in `image/png, image/jpeg, image/gif, image/webp, image/avif` (never svg, never html) and only when `inline=1`. Customers: `scan_status IN ('clean','skipped')` else 423 `scan_pending` / 403 `file_infected`. Presigned URLs are never stored or logged. **File binding (R3B-O1):** the first reference (`POST /attachments`, `attach_file_ids`, editor `image`) requires the file to be unattached and `uploaded_by_id = actor`; later references require that the caller can already read the file through another reference on a visible issue. File ids (UUIDv7) are not secrets. IDOR tests per endpoint (`POST /attachments`, `attach_file_ids`, editor `image`, `complete`).
- RULE-34 Visibility: `attachments.visibility` defaults to `internal` for staff uploads unless the issue type's customer-visible default and the surface is the external composer; customer uploads are `customer`; toggling needs `attachment.visibility.set` and entitlement `service_desk`; an attachment on a comment follows the comment (trigger).
- RULE-35 Delete: soft (`deleted_at`), counters by trigger, byte deletion 7 days later by job; deleting an attachment whose file is still referenced by an editor node keeps the file.
- RULE-36 Paste/drag-drop: images from clipboard upload as `purpose=editor_image` when pasted into an editor, as an attachment when pasted onto the attachments grid; both go through presign/complete; the editor shows a placeholder node with upload progress and swaps to `image(file_id)`; cancel removes the placeholder.
- RULE-37 Link attachments: https/http only, title fetched lazily by unfurl job (Phase 2), dedupe on `(issue_id, url)`.
Checklist
- RULE-40 Max 200 items per issue (422 `limit_reached`); `sort_key` fractional via `after_id`; toggling `is_done` sets `done_at/done_by_id`; `Mod+Enter` toggles in editor; progress `done/total` shown in header chip and returned in the list; item assignee must be a workspace member who can see the issue.
- RULE-41 Convert: creates a sub-issue titled with the item text (via issues core create, same team/project/type = parent's child type from `issue_type_rules`, default type from request), links `converted_issue_id`, removes the item from active list (stays as converted tombstone showing the key; setting-free), all in one tx; failure of create (gate/validation) leaves item intact. Depth limit `issues.max_sub_issue_depth` enforced by issues core.
- RULE-42 Customer visibility of checklist follows the `checklist` section field config; default hidden.
Worklogs
- RULE-50 `seconds` 1..604800; `started_at` not more than 1 day in the future; `started_on` computed in the user's timezone; default `is_billable` from setting `time_tracking.billable_default`; `remaining_mode=auto`: remaining estimate reduced by seconds (floor 0), `remaining_estimate_after_s` stored; `manual`: dialog shows remaining field and sends `remaining_estimate_after_s`.
- RULE-51 `is_customer_visible` allowed only if `estimates.customer_visible_worklogs` true AND actor has `worklog.visibility.set`; customers see author as team/hidden per assignee display rule; description of visible worklogs is shown to customers (warning in dialog).
- RULE-52 Inline "Log time" button and Worklog tab "Add time" open the same dialog component; shortcut `W`; accepts `1h 30m`, `90m`, `1.5h`, `1d` (1d = 8h, workspace-configurable `time_tracking.hours_per_day`) parsed identically on client (`parseDuration`) and server (`timelog.ParseDuration`, used by API clients sending `duration` string in addition to `seconds`; if both -> `seconds` wins).
- RULE-53 Edit/delete adjust `time_spent_s` and ancestors' rollups by trigger; delete in `auto` mode does NOT restore remaining (documented, `remaining_estimate_after_s` shown for manual correction).
Relations and duplicate
- RULE-60a (batch 33, proposal) `GET /v1/issues/{id}/markdown`: `include=comments` lists comments the actor may read (internal only with `comment.read.internal`, external with `comment.read.external`), oldest first, each with author name, date and body serialised by the F05-U02 Markdown serialiser; sub-issues as a list `key title (status)`; relations as `blocks DQ-1`; output capped at 200 KB (`422 too_large`); the client assembles the lighter "Copy issue as Markdown" (properties and description) from the loaded issue without this call (`ui/issue-context-menu.md` 4.6).
- RULE-60 Direction semantics follow 02 3.12: `blocked_by` input is stored as `blocks` with swapped ends; `relates` stored once with `issue_id < related_issue_id`; one `duplicate` per duplicate issue; blocks cycle -> 409 `relation_cycle` (DFS limited to 1 000 nodes else 422 `limit_reached`); self-relation 422; relating to an issue the actor cannot see -> 404.
- RULE-61 `mark-duplicate`: behavior from `workflow.duplicate_behavior`: `move_and_link` creates `duplicate` relation and transitions to the team's workflow status where `is_duplicate_target` (canceled category, resolution `duplicate`) via issues-core status service (gates apply, `gate_failed` possible) in one tx; adds subscribers of the duplicate to the original (source `duplicate_merge`) unless setting `workflow.duplicate_add_subscribers=false`; `link_only` creates the relation only; `off` -> 422 `feature_disabled`. Optional `comment` is posted as an external comment on the duplicate pointing at the original ("Closed as a duplicate of DQ-1") when the issue is customer_shared. Later comments on the duplicate notify subscribers with a pointer to the original (notification template var `original_issue_key`, 06).
- RULE-62 Relation visibility with security levels (R3B-S1): a far end the viewer cannot see is **omitted** for everyone below the level; no placeholder, no `other.restricted`, no counts of hidden relations (S1 leak matrix L04).
Subscribers
- RULE-65 Auto-subscribe sources per 02; explicit unsubscribe sets `state='unsubscribed'` and blocks auto; auto-subscribe adds only users passing `CanReadOne` (R3B-S1); adding a user who cannot see the issue -> 422; customers can subscribe themselves only to visible issues.
History and origin
- RULE-70 History tab lists `issue_events` newest first, filter all/comments/changes, actor badges per `actor_type` (user, rule, loop, import, sync, integration, app, api_key, system, share_link), groups events with the same `change_group_id` into one row ("Maria changed status, priority"); rule/loop/sync events link to the source (`origin.ref_id`); events older than archive cutoff show "older history archived"; customer view uses `visibility='customer'` rows only.
- RULE-71 Origin chip: `origin='native'` none; `imported` shows "Migrated" (label name per workspace setting) with source tooltip; `synced` shows "Synced" with link `origin_url`; clicking opens external URL in new tab with `rel=noopener`. Data from `external_refs` through `include=origin` (`{origin, source, external_id, url, imported_at}`); permission `field.origin.view` (internal only).
Misc
- RULE-80 Tenant isolation: every query includes `workspace_id` from `app.workspace_id` GUC (RLS); file keys include workspace id; cross-tenant file/comment ids return 404.
- RULE-81 Moved issues: detail resolves old keys through redirect (issues core); our child resources are keyed by issue id so unaffected. Merged source tickets (`merged_into_issue_id`) render a banner and read-only state.
- RULE-82 Archived/deleted issues: read-only (all writes `409 issue_archived` / `409 issue_deleted`, the same shape as F30 RULE-9); trash restore revives children.
- RULE-83 Permission loss mid-edit: next write returns 403; UI switches to read-only banner and keeps unsaved text in local draft.
- RULE-84 i18n keys for all errors: `issue_detail.err.<code>`; messages never contain user content.
- RULE-85 Leak rules for this page (R3B-S1; S1 leak matrix rows L04 to L12): `sample_user_ids` is removed for customers and guests; the assignee display rule applies to `Comment.author`, `resolved_by_id` and every `ActorRef`; `added_mention_user_ids` is filtered by the audience of the event; subscriber removal is wired to the level-change transaction (RULE-16 path, R3B-S2) and `rich_text_file_refs.visibility` is recomputed on level change.
- RULE-86 Counter and estimate placement (DEC-4, Q8): comment, attachment and worklog counters (`comment_count`, `external_comment_count`, `attachment_count`, `customer_attachment_count`, `time_spent_s`, `rollup_*`) go to `issue_stats`, never `issues`; `last_customer_reply_at` and `last_agent_reply_at` go to `issue_support` (API and event field names unchanged). The estimate scale lives on the team, with a conversion job (Q8). `security.show_hidden_counts` is false and not launched.

## 8. Backend design
### 8.1 TipTap schema v1 (whitelist; the single source is `internal/richtext/schema_v1.go`, mirrored in `src/features/rich-text/schema.ts` and verified by shared JSON fixtures)
| Node | Attrs | Content / profile |
|---|---|---|
| doc | - | block+ |
| paragraph | `textAlign` none (not allowed) | inline* |
| heading | `level` 1-3 | inline* |
| bulletList / orderedList(`start`) | - | listItem+ |
| listItem | - | paragraph (block)* |
| taskList / taskItem(`checked` bool) | - | issue fields and documents only; comments allow it too (lists inside comments) |
| blockquote | - | block+ |
| codeBlock | `language` (^[a-z0-9+#-]{0,20}$) | text* |
| horizontalRule | - | |
| hardBreak | - | |
| table, tableRow, tableCell, tableHeader | `colspan`, `rowspan` 1-20 | max 50 rows x 20 cols |
| image | `file_id` uuid, `alt` <=300, `width`<=4000 | file purpose editor_image; no `src`; client resolves URL via `/v1/files/{id}?inline=1` |
| mention | `user_id` uuid, `label` (cache; server rewrites from user at read) | inline |
| issueLink | `issue_id` uuid, `label` | inline; rendered with live key/title |
| emoji | `shortcode` | inline, optional; stored also as unicode text |
| text | marks | |
Marks: `bold`, `italic`, `strike`, `code`, `link` (`href`, scheme allow-list, rendered `rel="noopener noreferrer nofollow ugc" target="_blank"`), `commentAnchor` (`mark_id` uuid; allowed only in profile ProfileIssueField; stripped (not rejected) from comments/documents and from customer responses). Any other node/mark/attr -> reject (RULE-2); unknown top-level keys dropped is NOT allowed (reject).
Canonicalisation: merge adjacent text nodes with equal marks, drop empty text, sort marks in fixed order, sort object keys, trailing empty paragraph removed (but empty doc = `{"type":"doc","content":[{"type":"paragraph"}]}` stored as NULL JSON and NULL text).
Profiles: `ProfileIssueField` (all), `ProfileComment` (no table nesting > 1 level? tables allowed; no commentAnchor), `ProfileDocument` (F-docs).

### 8.2 Package layout (`internal/issuedetail/` thin handlers; domain packages below)
```
internal/richtext/{schema_v1.go,normalize.go,derive_text.go,markdown.go,email_html.go,etag.go,extract.go,errors.go} + testdata/golden/*.json|md
internal/issuecontent/{service.go,put_handler.go,versions_handler.go,anchors.go,restore.go,repo.go}
internal/comments/{service.go,create.go,edit.go,delete.go,visibility.go,resolve.go,list.go,repo.go,settings.go,
                  handler_list.go,handler_create.go,handler_get.go,handler_patch.go,handler_delete.go,handler_resolve.go,handler_seen.go}
internal/reactions/{service.go,handler.go,repo.go}
internal/files/{presign.go,complete.go,sniff.go,authorize.go,download.go,scan_job.go,purge_job.go,blocklist.go,handler_*.go}
internal/attachments/{service.go,repo.go,handler_list.go,handler_create.go,handler_patch.go,handler_delete.go}
internal/checklist/{service.go,convert.go,repo.go,handler_*.go}
internal/timelog/{service.go,duration.go,repo.go,handler_*.go}
internal/relations/{service.go,cycle.go,duplicate.go,repo.go,handler_*.go}
internal/subscribers/{service.go,repo.go,handler_*.go}
internal/issueevents/{list.go,group.go,handler.go}
internal/issuecaps/{capabilities.go,handler.go}
```
Rule: one handler per file, <= ~80 lines; handlers only bind/validate/call service/serialise. Serialisers apply the customer projection (`project.ForViewer(viewer, obj)`).

### 8.3 Content save (pseudocode)
```go
func (s *Service) Put(ctx, actor, ref, field, in PutInput) (Saved, error) {
  d, err := richtext.Normalize(in.JSON, Options{Profile: ProfileIssueField, ...}); if err { 422 }   // before the transaction (R3B-L2)
  return s.tx(ctx, func(tx) error {   // all callers reach the body below through issuecontent.ApplyTx (RULE-1)
    iss := s.issues.port.GetForUpdate(ctx, tx, actor, ref)                 // SELECT ... FOR NO KEY UPDATE (R3B-L2; serialises same-issue saves)
    authz: issue.update + field.<f>.edit (FieldCan) ; archived/deleted -> 409
    cur := s.repo.Field(tx, iss.ID, field)                 // json
    if etagOf(cur) != in.ExpectedEtag { return Conflict{Current: cur} }
    if etagOf(d.Canonical) == etagOf(cur) { return noop }
    s.files.CheckEmbedded(tx, actor, d.FileIDs)            // exist, uploaded, scan ok, readable
    s.versions.MaybeAppend(tx, iss.ID, field, cur, actor)  // 10-minute/editor coalescing
    s.repo.WriteField(tx, iss.ID, field, d.Canonical, d.Text) // description_json/_text etc.
    added := s.mentions.Replace(tx, "issue_"+field, iss.ID, &iss.ID, visFor(iss, field), actor, d.MentionUserIDs)
    s.refs.Replace(tx, "issue_"+field, iss.ID, iss.ID, d.FileIDs, visFor(iss, field))
    orphaned := s.anchors.Reconcile(tx, iss.ID, field, cur, d, in.KeepAnchors)
    s.issues.port.BumpVersion(tx, iss.ID)
    events.Emit(tx, content_changed{field, versionID, added, ...})
    outbox: translations invalidate (source_lang redetect job `i18n.detect_lang` if text changed >20%)
  })
}
```
`visFor(iss,field)` = `customer` only if issue `customer_shared` and field config `customer_visible` for the issue's team/type. Visibility changes of issue or field config trigger `refs.Recompute(issue)` (called by issues core `visibility changed` hook and by 03 `config published` job, existing job `fieldcfg.apply_epoch`).

### 8.4 Comments create (key steps)
1. `FOR NO KEY UPDATE` lock on the issue row (R3B-L2; replaces `FOR SHARE`); check issue predicate and atoms; settings (`comments.*` scoped to issue team).
2. Normalise body (`ProfileComment`), mention checks (RULE-15), parent rule (RULE-11), anchor check (field mark exists, RULE-4/19).
3. Insert comment; `exposed_at=now()` if external; mentions replace; refs replace; attach `attachment_file_ids` (each completed file -> `attachments` row, visibility mapped).
4. Counters updated by trigger on `issue_stats` (lock order: issue row `FOR NO KEY UPDATE` first, then counters row); `issue_support.last_*_reply_at`; auto-subscribe author (source `commenter`) and mentioned users (source `mention`) honoring `unsubscribed`.
5. Optional `set_status_id` via `issues.TransitionInTx`.
6. Emit `comment.created`, `attachment.created`*, `subscriber.added`*, `reaction` none; one `change_group_id`.
7. Customer-authored comment on an issue in done category triggers reopen rule (workflow setting; handled by rules after commit, not here).

### 8.5 Files flow
```
presign: authz -> limits -> INSERT files(status=pending, storage_key=ws/<ws>/<yyyy>/<mm>/<uuid7>) -> storage.PresignPut
client PUT bytes direct to S3/MinIO (with checksum header)
complete: HEAD -> Range(0,4096) sniff -> UPDATE files uploaded -> usage.Add -> emit file.upload_completed -> jobs.Enqueue(files.scan)
files.scan job: Scanner.Scan -> UPDATE scan_status -> emit file.scan_completed (infected => quarantine + admin notification `system_notice`)
files.purge_orphans (hourly): pending > 24 h; uploaded with no attachment/ref > 24 h (after 7 d grace deleted_at)
```
Pre-upload client validation mirrors server limits (from `capabilities.limits`). Thumbnails: generated on demand by image CDN/Lambda (Phase 2); launch uses the original with `loading=lazy` and CSS contain (size cap 1 MiB for inline thumbs else placeholder icon).

### 8.6 Capabilities
`issuecaps.Compute` combines `settings.Get` (team scoped), `authz.Can` for ~14 atoms (one batched call `authz.CanMany`), `fieldcfg.Effective` sections map, entitlements. Cached per `(user, issue.team, issue.type, config_epoch)` in memory 30 s; invalidated by config epoch bump.

### 8.7 History grouping and filter
Server returns raw ungrouped events (ordered); client groups by `change_group_id` (stable because keyset page boundaries may cut a group: server extends page to complete the last group, up to +50 rows).

### 8.8 Jobs
`files.scan`, `files.purge_orphans` (hourly), `files.purge_deleted` (daily, 7 d after `deleted_at`), `issues.purge_comment_bodies` (daily; 30 d after delete), `issuecontent.strip_stale_anchors` (hourly; marks unattached > 10 min). Thinning of versions: 02's job.

## 9. UI design
Feature folder `src/features/issue-detail/` (+ `src/features/rich-text/` for editor, `src/features/comments/`, `src/features/attachments/`, `src/features/worklog/`). Same component in peek and page: `<IssueDetail host="peek"|"page" ref="DQ-123" />`.

### 9.1 Components
| Component | Props | States |
|---|---|---|
| `IssueDetail` | `host, issueRef, onClose, listContext` | loading from cache instantly (skeleton only if no cache), revalidate; error; forbidden (404-like "no access"); read-only banner (permission lost, archived, merged, deleted); offline pending badge (P2) |
| `DetailHeader` | issue | type icon (type picker if `field.issue_type.edit`), key copy, `OriginChip`, favorite `Shift+F`, subscribe `Shift+S`, share, copy buttons (URL, ID, branch name), **Issue options** menu (`...`, generated from the action registry, `ui/issue-context-menu.md` 2 and 3: Mark as, Create related, Copy, Convert to, Make a copy, Remind me, Subscribe, Favorite, Delete, plus Add link, Add customer request, Add pull request, Add document, Apply template, Show description history, Remove relation) -- unit F05-U36; prev/next `J/K` from `listContext` |
| `TitleEditor` | issue | inline edit, autosave on blur/Enter via PATCH (issues core) with `expected_version` |
| `RichSection` | `field, issue, label, required` | empty collapsed placeholder ("Add description"), editing, saving ("Saved" tick), conflict (diff bar), too large, forbidden (renders read-only), customer-hidden (not rendered) |
| `RichEditor` (TipTap lazy chunk) | `value, onChange, profile, mentionSource, uploader, anchors` | slash menu, mentions `@`, issue links `#`/`DQ-`, emoji `:`, markdown shortcuts, paste image/file, table, code, checklist (`Mod+Enter` toggles task); `commentAnchor` mark decorated with highlight and click-to-thread |
| `InlineCommentPopover` | selection | `Shift+Q` creates mark (client uuid), saves content with `keep_anchors`, opens composer anchored in side gutter |
| `DescriptionHistoryDrawer` | field | version list (author, time), diff view (ProseMirror JSON diff -> text diff fallback), restore button |
| `ChecklistSection` | issue | drag reorder (fractional `after_id`), add via Enter, convert `Shift+O` on item, progress |
| `SubIssuesSection` | issue | renders issues-core data; not owned |
| `RelationsSection` | issue | grouped by type, add via `/` or button (issue picker with key search), duplicate flow dialog |
| `AttachmentsSection` | issue | grid/list toggle, drop zone, paste, progress with cancel, visibility toggle, scan badges, download, lightbox for images |
| `GitLinksSection` | issue | reads `include=git_links`; copy branch name; PR status chips (consumes F20 shapes) |
| `CustomerBlock`, `SlaBlock` | issue | read-only widgets from `include=customer,sla`; SLA timers use client clock + server `due_at`, paused styling, breach colour tokens; hidden w/o entitlement/atom |
| `PropertiesSidebar` | issue, fieldConfig | groups collapsible (state in `user_prefs`), order from field config; renders pickers (shared with list: `S P A L Shift+P Shift+E Shift+D Shift+C`); role fields from `field_configs`; required indicators; customer-hidden fields omitted |
| `Tabs`: `CommentsTab`, `HistoryTab`, `WorklogTab`, `LinksTab` | issue | lazy-mount on first activate; remember last tab per user |
| `CommentThread`, `CommentItem`, `Composer` | comment / issue | composer: Internal/External toggle (distinct colour + lock icon), default external for customers, last-used for staff with confirm dialog when switching to external, hidden-mention warning inline, composer leader chord `Mod+Shift+Space` (action menu: `R` canned picker, `A` attach, `I` internal/external, `T` translate, `S` send and set status; `Shift+A` also attaches, Linear parity), submit `Mod+Enter`, "Send & set status" menu, translate button, reactions bar, edited marker, resolve, "load more replies" |
| `WorklogDialog` | issue, worklog? | duration parser with live preview, date, billable, customer-visible (if allowed), remaining (manual mode) |
| `OriginChip` | origin | Migrated / Synced |
| `CustomerPageView` (same tree) | | `capabilities.can.*` false for internal features so nothing renders; reopen button when `can.reopen` |

### 9.2 Sync-store entities and local indexes (ADR-012)
Entities: `issue` (detail fields incl. rich text json/text/etag), `comment`, `reaction_summary`, `attachment`, `file`, `checklist_item`, `worklog`, `relation`, `subscriber`, `issue_event`, `capabilities`. Local indexes: `comments by issue_id (created_at)`, `comments by parent`, `attachments by issue_id`, `checklist by issue_id (sort_key)`, `worklogs by issue_id (started_at desc)`, `events by issue_id (created_at desc)`, `relations by issue_id`. Cold fields: history/worklog/git/events fetched on tab open and cached with `last_sync_id`; peek prefetch on row hover: issue + capabilities + first comment page (cancelled if pointer leaves in 120 ms). Customer view stores only server-filtered objects (never filters client-side).

### 9.3 Mutations: optimistic behaviour and rollback
| Mutation | Optimistic | Rollback / fallback |
|---|---|---|
| rich text autosave | local doc is truth while editing; "Saving..." after 800 ms debounce + on blur/route change; one in-flight save, latest wins queued | 409 -> conflict bar; 422 -> toast + stay dirty; network error -> exponential retry 3x then "Not saved" persistent badge, unsaved doc in IndexedDB draft |
| comment create | insert with temp id and `pending` style, sorted at end | on error: item shows retry/discard, composer text restored; idempotency key reused on retry |
| comment edit/delete/resolve/react | immediate | revert on error with toast; delete shows undo toast 8 s (restore endpoint) |
| checklist toggle/add/reorder | immediate | revert; reorder sends `after_id`, server sort_key authoritative |
| attachment upload | tile with progress | on error tile red with retry; cancelled upload deletes pending file client-side (server orphan job cleans) |
| worklog create | totals updated optimistically | revert |
| relation add | immediate | revert; cycle error toast |
| subscribe | immediate | revert |
| property edits | issues-core behaviour (optimistic + rollback); `gate_failed` opens gate dialog |
Server fallbacks: if SSE down, tabs poll `GET /v1/events/poll` while open; comments tab re-fetches every 30 s when focused (only if SSE disconnected).

### 9.4 Keyboard (see `08-keyboard-shortcuts.md`)
`Esc` close peek, `Enter` open from list, `Mod+Shift+Enter` full page, `J/K` prev/next, `Shift+F` favorite, `Shift+S` subscribe, `Shift+W` subscribers, `Shift+O` sub-issue/convert item, `Shift+A` attach, `Shift+Q` inline comment, `W` log time, `Mod+Enter` submit comment / toggle checklist in editor, `Mod+Shift+Space` composer action menu, `C` focus comment composer (proposal D-F05-5; default: `Mod+Shift+C`? not used; we use `R` "reply" when a comment is focused). Single-key pickers `S P A L Shift+P Shift+E Shift+D Shift+C` act on the open issue; disabled while focus is inside an editor/input (ADR-012 focus rules).

### 9.5 i18n keys (namespace `issue_detail.*`, also add to `i18n-keys.md`)
`issue_detail.section.{description,acceptance_criteria,resolution_notes,checklist,sub_issues,relations,attachments,git_links,customer,sla}`, `.tabs.{comments,history,worklog,links}`, `.props.group.{people_state,classification,planning,effort_dates,versions_env,custom,customer_visibility,subscribers,origin}`, `.editor.{placeholder,saving,saved,not_saved,conflict_title,conflict_keep_mine,conflict_take_theirs,history,restore,too_large,upload_failed}`, `.comment.{internal,external,internal_hint,external_hint,confirm_external_title,hidden_mention_warning,edited,deleted,resolve,unresolve,reply,react,translate,show_original,send,send_and_set_status,canned,attach,undo_delete,window_closed,visibility_locked}`, `.attach.{drop_here,add_link,visibility_internal,visibility_customer,scan_pending,infected,too_large,blocked_type,limit}`, `.worklog.{add,log_time,duration_hint,billable,customer_visible,remaining,total,empty}`, `.relation.{blocks,blocked_by,relates,duplicate,duplicate_of,add,cycle,mark_duplicate_title,restricted}`, `.history.{all,comments,changes,archived,actor.<type>,grouped}`, `.origin.{migrated,synced,open_source}`, `.checklist.{add,convert,progress}`, `.banner.{read_only,archived,merged,deleted,permission_lost}`, `.err.<code>` for each Problem code. Customer-facing text uses `statuses.customer_label` and terminology overrides (03).

### 9.6 Accessibility
Landmarks (`main` column, `complementary` sidebar), tabs follow ARIA tabs pattern; editors `role=textbox aria-multiline`, toolbar `role=toolbar` with roving tabindex, slash/mention menus `role=listbox` with `aria-activedescendant`; comment list `role=feed`, new comment announced via polite live region; Internal/External toggle is a radiogroup with text + lock icon (not colour only), contrast AA for both modes; drag-drop has keyboard alternative (move up/down menu for checklist, file picker button); timers in SLA block have text (not just colour) and `aria-live=off` (updates minutely, announced only on state change); focus returns to opener on peek close; image alt required prompt on insert (warning only).

### 9.7 Responsive
>= 1024 px two columns; 640-1023 sidebar collapses to a "Properties" accordion above the tabs; < 640 single column, peek becomes full-screen sheet, composer sticky at bottom with safe-area, tabs become a segmented control. Touch targets >= 44 px; paste/camera upload (`capture`) available on mobile.

### 9.8 Smoothness (ADR-012)
Peek open from cache < 100 ms (no layout shift: skeleton heights equal collapsed section heights); editors lazy chunk (**140-160 KB gz measured: 143.4 KB v1 set without React + 14.3 KB tables**, Spike patch (Nov 19), S3 H4 and ADR-007 amendment) mounted on first focus/visible (IntersectionObserver), read mode renders `richtext` JSON to static HTML (no TipTap) so non-editing is cheap; comments list virtualised above 100 items (variable height, `content-visibility:auto`); images `loading=lazy` + fixed aspect ratio from `width/height`; no animation > 150 ms; autosave never blocks typing (worker-free, debounced serialisation using `editor.getJSON` only when dirty); history/worklog/git/links tabs lazy; heavy diff in a Web Worker.

### 9.9 Shadow DOM concerns (ADR-003 embedding)
Editor, popovers (mention/slash menus), tooltips and dialogs must render inside the shadow root's portal container (`useShadowPortal()`), never `document.body`; ProseMirror needs `EditorView({ root: shadowRoot })` so selection/IME work; global `keydown` shortcut handler is attached at the shadow host and checks `event.composedPath()[0]` for input focus; styles for TipTap are constructed stylesheets adopted by the shadow root; file `<input type=file>` and drag-drop events handled at host with `composed` events; clipboard images read from `ClipboardEvent` within the editor (not document-level); `getSelection` uses `shadowRoot.getSelection?.() ?? document.getSelection()` fallback (ProseMirror defines `ShadowRoot.prototype.getSelection` where missing; no extra selection polyfill is needed on Chromium, Firefox or WebKit); fonts via host.

**Spike patch (Nov 19), S3 editor decisions (verified in Chromium 159, Firefox 159, WebKit 27.2; report 'Fixes required' 1-5, 'Leakage', 'Memory'):**
1. **Open shadow root only.** `attachShadow({mode:'closed'})` is forbidden: ProseMirror cannot read the selection on WebKit (`deepActiveElement` cannot descend a closed root; Delete, Shift-Arrow, double-click and bidi caret break). With an open root `composedPath()[0]` is the real inner element; if a component holds a root reference it scopes with `root.activeElement`.
2. **`injectCSS: false` on every TipTap instance** and our own `pm-base.css` (ProseMirror/TipTap base rules) adopted into the root via `adoptedStyleSheets` with a `<style>` fallback. TipTap's default appends `<style data-tiptap-style>` to the host `document.head` (fails in all browsers and the rules do not apply inside the root). Test: `document.head` has 0 mutations after mount.
3. **Popovers (slash, mention, bubble toolbar, link) render in the layer root inside the editor's root** (or an open modal `<dialog>`), positioned with Floating UI `computePosition` + `autoUpdate` (the 25-line `portal-root.js` pattern); the bubble toolbar stays 6 px above the selection with a scrolled, transformed host.
4. **Editor is a lazy chunk** (143 KB gz + 14 KB tables, see 9.8); view mode renders from JSON without TipTap. Typing latency delta vs light DOM < 1 ms median (absolute p95 sits on the 16.7 ms frame floor of the measuring method).
5. **Iframe is the untrusted-host fallback only** (hostile host CSS, strict CSP): it needs `ResizeObserver` + `postMessage` height sync and **cannot trap focus in a modal dialog** (the frame's dialog inerts only the frame document; Tab reaches the parent page). A modal that holds an editor lives in the shadow root, never in an iframe.
6. **Known observable globals** (waiver): passive `document` `selectionchange` listeners (React 1, ProseMirror 2), `window` `dragstart/dragend` listeners (one pair per TipTap paste rule, 7 pairs), `ShadowRoot.prototype.getSelection` patch. TipTap's paste-rule `window` `dragstart` handler sees the retargeted host, so same-editor drag detection never matches (affects only paste rules re-applied on drops; not observed to break anything).
7. **Tracked defect: mount/unmount leak.** 10 mount/unmount cycles take heap from 4.2 to 7.0 MB and event listeners from 159 to 1,446 (about 130 per cycle), identical in light DOM and unchanged by an explicit `editor.destroy()`; not root-caused (suspects: window-level TipTap listeners, React portals). Unit **F05-U29** adds the leak test (`jsEventListeners` and heap after 10 cycles must be flat within 5%) and the root-cause task; F12-U17 carries the same test for the document editor.
8. Not verified (stay in the test plan as manual cells): real Safari, real IME on Firefox/Safari (synthetic only there), spellcheck underline and context menu, Safari autocorrect/smart quotes, OS emoji palette, native text drag-and-drop, screen reader announcements. Firefox case 4 (undo grouping) failed once in about 7 runs because of the 500 ms history grouping window vs the harness wait (timing only).

## 10. Work units
Sides: api/ui/infra/docs. Sizes S/M/L. Parallelisable noted.
| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---| --- |---|---|---|---|---|
| F05-U01 | richtext schema, normalise (before the transaction), text derive, etag | api | a | `internal/richtext/{errors,types_schema_v1,service_normalize,service_etag,service_extract,service_derive_text}.go`, `internal/richtext/testdata/fixtures/*.json` | - | all RULE-2 codes covered by tests; canonical output stable (fuzz: normalise twice = same); 1 MiB/depth limits | M | U02, U08 |
| F05-U02 | markdown + email HTML serialiser | api | a | `internal/richtext/{markdown,email_html}.go`, `internal/richtext/testdata/golden/*` | U01 | 40 golden doc->md cases; HTML passes sanitiser tests; no raw HTML survives | M | U01 tail, U08 |
| F05-U03 | rich_text_file_refs migration + repo | api | a | `db/migrations/issues/*_rich_text_file_refs.sql`, `internal/issuecontent/refs.go` | 02 tables | RLS and composite FK tests; diff replace | S | U01 |
| F05-U04 | content PUT + versions + anchors | api | a | `internal/issuecontent/{service,put_handler,versions_handler,anchors,restore,repo}.go` | U01, U03, issues core Get/Bump | etag conflict, equal etag returns 200 without event or `sync_id`, coalescing per `(actor, field)` (2 min or blur), `FOR NO KEY UPDATE`, `ApplyTx` for every caller, mention diff, orphan anchors tests (anchor half is after first release, F05-U32); event emitted once | L | U05 |
| F05-U05 | files presign/complete/download/scan/purge (uploader binding, scan gate for customer uploads) | api | a | `internal/files/*` | storage iface, U03 | limits, sniff, checksum, customer scan rules (`files.scan.enabled` cannot be off while `customers` is on), `uploaded_by_id` binding, `complete` by the uploader only, download auth matrix | L | U04 |
| F05-U06 | attachments service + handlers | api | a | `internal/attachments/{service,repo}.go`, `internal/attachments/handler_*.go` | U05 | first-reference binding (unattached and uploaded by caller), IDOR tests per endpoint, visibility trigger interplay, counters on `issue_stats`, link attach, soft delete | M | U07 |
| F05-U07 | comments service (create/edit/delete/restore/visibility/resolve/seen) | api | a | `internal/comments/{service,create,edit,delete,visibility,resolve,list,repo,settings}.go`, `internal/comments/handler_*.go`, `internal/reactions/{service,handler,repo}.go` | U01, 02 tables, settings | RULE-10..19,22 tests; window logic; hidden-mention; exposure lock; send-and-set-status atomic | L | U06 |
| F05-U08 | settings keys + capabilities endpoint | api | a | `internal/issuecaps/*`, settings registry migration request | 03 settings | capabilities per role matrix; epoch cache invalidation | M | U01 |
| F05-U09 | checklist + convert | api | b | `internal/checklist/*` | issues core create | RULE-40..42; convert atomic | M | U10 |
| F05-U10 | worklogs + duration parser | api | b | `internal/timelog/{service,duration,repo}.go`, `internal/timelog/handler_*.go` | 02 triggers | RULE-50..53; rollups; auto/manual remaining | M | U09 |
| F05-U11 | relations + duplicate + subscribers (owner: F04, one owner per endpoint table; F05 implements) | api | a | `internal/relations/*`, `internal/subscribers/*` | issues core status svc | RULE-60..65; cycle; behavior matrix | M | U09 |
| F05-U12 | events list + grouping + detail include assemblers | api | a | `internal/issueevents/*`, `internal/issuedetail/sections_*.go` | U06..U11 | keyset, filters, customer projection, group completion | M | U13 |
| F05-U13 | customer projection layer | api | a | `internal/issuedetail/project/*.go` | fieldcfg, U12 | assignee display modes (also on `Comment.author`, `resolved_by_id`, every `ActorRef`), relations to hidden issues omitted, mention and link labels resolved per viewer, `sample_user_ids` removed for customers and guests, section hiding; fuzz test no internal leak | M | U12 |
| F05-U14 | OpenAPI contract + mock server + contract tests | infra | a | `contract/issue-detail.yaml`, `internal/issuedetail/contract_test.go`, `mocks/issue-detail/*` | all api units (draft early) | spec valid; every response validated; mock used by UI | M | start day 1 |
| F05-U15 | seed/fixtures | infra | a | `testdata/issue_detail/seed.sql`, `testdata/issue_detail/docs/*.json`, `scripts/seed-issue-detail.go` | U01 | issues with 500 comments, 200 attachments, customer/guest users, restricted level | S | U14 |
| F05-U16 | UI rich-text package (TipTap schema, editor, read renderer, mentions, uploads) | ui | a | `src/features/rich-text/*` | U14 mock | schema fixtures parity with Go; paste image; mention menu; read renderer without TipTap; `injectCSS:false` + adopted `pm-base.css`, open root only, popovers in the layer root (9.9, Spike patch (Nov 19), S3); editor chunk <= 160 KB gz (143 KB measured) and tables chunk <= 16 KB | L | U17 |
| F05-U17 | UI shell: IssueDetail, header, peek/page hosts, sidebar, tabs, capabilities | ui | b | `src/features/issue-detail/{IssueDetail,DetailHeader,TitleEditor,PropertiesSidebar,Tabs,PeekHost,PageHost}.tsx`, `src/features/issue-detail/index.ts` | U14 | peek < 100 ms from cache; read-only banners; routing `?peek=` | L | U16 |
| F05-U18 | UI rich sections + history drawer (inline comments UI is F05-U32) | ui | a | `src/features/issue-detail/sections/*`, `src/features/issue-detail/history-drawer/*` | U16, U17 | autosave states (debounce 2 s, 10 s max-wait), conflict flow | L | U19 |
| F05-U19 | UI comments tab + composer + reactions (canned and translate hooks are F05-U31) | ui | a | `src/features/comments/*` | U16, U17 | all switches honoured; optimistic rollback; internal/external guard | L | U18 |
| F05-U20 | UI attachments + uploader (scan states: `pending` visible to uploader and staff) | ui | a | `src/features/attachments/*` | U17 | progress, cancel, paste, visibility, scan badges | M | U21 |
| F05-U21 | UI checklist, relations, subscribers, worklog dialog/tab | ui | b | `src/features/issue-detail/{checklist,relations,worklog}/*` | U17 | `W`, duplicate dialog, convert | M | U20 |
| F05-U22 | UI history, links tab, git/customer/SLA blocks, origin chip | ui | b | `src/features/issue-detail/{history,links,blocks}/*` | U17, F20/SLA/customers mocks | grouped history; blocks hidden w/o atom | M | U20 |
| F05-U23 | UI customer view + a11y + i18n + shadow DOM | ui | a | `src/features/issue-detail/customer/*`, `src/features/issue-detail/locales/*/issue_detail.json` | U17-U22 | axe 0 serious; pseudo-locale no overflow; shadow DOM harness passes | M | - |
| F05-U24 | e2e + perf + security tests | infra | a | `e2e/issue-detail/*.spec.ts`, `perf/issue-detail/*.k6.js`, `internal/issuedetail/security_test.go` | all | scenarios in section 11 green; one contract test per `ApplyTx` caller; per-surface leak tests (S1 leak matrix rows L04 to L12) | L | - |
| F05-U25 | docs: API docs, shortcuts update request, runbook | docs | a | `docs/runbooks/issue-detail.md` | all | runbook for scanner, orphan jobs | S | - |
| F05-U26 | Bulk comment, worklog and attachment writers | api | a | `internal/comments/bulk.go`, `internal/timelog/bulk.go`, `internal/attachments/bulk.go` | F05-U06, F05-U07, F05-U10 | `InsertComments(ctx, tx, []CommentIn, BulkOptions) error` (source import or sync), `InsertWorklogs`, `InsertAttachments` (rows for already uploaded files); one outbox row per event with `envelope.suppress`; 10k-row batch inserts in one tx; rollback leaves no rows | M | F21-U10 |
| F05-U27 | Comment service tx variants | api | a | `internal/comments/service_tx.go` | F05-U07 | `CreateTx(ctx, tx, actor, issueID, in CreateInput) (*Comment, []Warning, error)` joins the caller transaction; `CreateInput.Source` in (ui, api, email, macro, canned, slack, teams, rule), `EmailMessageID`, `OriginalBodyJSON`, `OriginTag`. Test: rollback of caller removes the comment and its mentions/refs | S | F16-U05, F18, F20 |
| F05-U28 | Sync providers for comment, attachment, checklist, worklog, reaction | api | a | `internal/issuedetail/syncprov/{comment,attachment,checklist_item,worklog,reaction}.go` | F05-U07, F05-U09, F05-U10, F17-U14 | Registers `syncapi.Provider{Type, Bootstrap(ctx, a, sc, cur, limit) (Page, error), Hydrate(ctx, a, ids) (Hydrated, error), Coarse(a, alias) (frag, args)}` for Comment, Attachment, ChecklistItem, Worklog, Reaction with `authz.SQL` / S1 / customer projection in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test per entity: leak matrix (S1, customer, guest, team change) and Hydrate(500 ids) p95 < 120 ms | M | F05-U17 |
| F05-U29 | Editor in shadow root: 3-browser P0 matrix and mount/unmount leak test (Spike patch (Nov 19), S3) | infra | a | `e2e/rich-text/shadow-p0.spec.ts`, `e2e/rich-text/mount-leak.spec.ts`, `e2e/rich-text/hostile-css.spec.ts` | F05-U16, F26-U02 | P0 cases (typing/Enter/Backspace/arrows, selection, IME, undo after composition, clipboard incl. image via `composedPath()`, marks/nodes, slash+mention popovers, bubble toolbar with transformed host, Tab/Esc, hostile host CSS) pass on Chromium, Firefox, WebKit with an open root; `injectCSS:false` check (0 `document.head` mutations); mount/unmount x10: listeners and heap flat; axe 0 violations; closed root is rejected by a lint rule; documents the manual cells (real Safari/IME) | M | U24 |
| F05-U30 | Rendered rich-text sanitisation: server email HTML and client render sites (ADR-007 amendment) | ui | a | `src/features/issue-detail/render/{RichView.jsx,renderDoc.js}`, `src/features/issue-detail/render/__tests__/xss.test.js` | F05-U02, F26-U42 | comments, descriptions, peek and Mermaid/markdown blocks render only through the JSON renderer or `platform/sanitize` (no raw `dangerouslySetInnerHTML`); XSS corpus (`javascript:` href, `data:` image, SVG with handlers, mermaid labels with HTML, nested depth 25) yields inert output; server email HTML golden tests also pass the same corpus | M | F05-U29 |
| F05-U31 | UI: canned-response and translate hooks in the composer (half of U19) | ui | after | `src/features/comments/{CannedHook,TranslateHook}.tsx` | F05-U19 | hooks off by default (`comments.allow_translate`, `canned`); no network without the entitlement | S | U32 |
| F05-U32 | UI: inline anchored comments and anchor protocol (half of U04 and U18) | ui | after | `src/features/issue-detail/inline/*`, `internal/issuecontent/anchors_inline.go` | F05-U04, F05-U18 | flag `issue_detail.inline_comments` default off; one-step anchor create; `anchor_not_found`, strip job and `keep_anchors` only here | M | U31 |
| F05-U33 | Custom emojis: table, upload, shortcode resolver (after first release, proposal) | api | after | `db/migrations/issues/*_custom_emojis.sql`, `internal/issuedetail/emoji/{store,upload,resolve}.go` | F05-U10, F05-U13 | table `custom_emojis (id, workspace_id, shortcode, attachment_id, created_by)`; shortcode `[a-z0-9_]{2,32}` unique per workspace; image PNG/GIF/WebP up to 256 KB and 128 px, scanned as attachments; `reactions.emoji` may hold `:shortcode:`; deleted emoji render as text; flag `issue_detail.custom_emojis` default off | M | U34 |
| F05-U34 | UI: Custom emoji picker tab and Settings > Custom emojis (after first release, proposal) | ui | after | `src/features/issue-detail/emoji/*`, `src/features/admin-workspace/CustomEmojis.jsx` | F05-U33, F26-U21 | picker tab and admin list with upload, rename, delete; keyboard and axe 0 serious; hidden when the flag is off | M | U35 |
| F05-U35 | Emoji import mapping (Linear and Jira reactions) (after first release, proposal) | api | after | `internal/importer/mapping/emoji.go` | F05-U33, F21-U13 | unknown source shortcodes map to custom emojis or unicode; counted and reported when skipped | S | U34 |
| F05-U36 | UI: detail page and peek **Issue options** menu from the action registry (page-only items, Remove relation submenu, header copy buttons) | ui | b | `src/features/issue-detail/menu/{IssueOptionsMenu,RemoveRelationMenu,HeaderCopyButtons}.tsx` | F05-U17, F05-U21, F08-U31 | Same registry as the list menu (no second definition); property pickers omitted on the page; page-only items omitted when their feature is off; Remove lists only relation kinds present; keyboard parity with the list; axe 0 serious | M | F05-U37 |
| F05-U37 | API: `GET /v1/issues/{id}/markdown` (Copy everything as Markdown) | api | a | `internal/issuedetail/markdown/{handler.go,assemble.go}` | F05-U02, F05-U07, F05-U11 | Visibility: internal comments only with `comment.read.internal`; 200 KB cap and `too_large`; same output for restricted viewers as for the detail (no hidden comments, no hidden sub-issues); contract test; cost 5 | S | F05-U36 |

**As built (batch 9, F05-U01 slice a, `draqen-api` PR #70, merge `9c489ff7`; two review rounds):** `internal/richtext` provides `Doc`, `Options`, `Profile`, `Derived`, `Normalize`, `Etag` and `ValidationError`; requirements unchanged. Files are `errors.go`, `types_schema_v1.go`, `service_normalize.go`, `service_etag.go`, `service_extract.go`, `service_derive_text.go` (the row named `schema_v1.go`, `normalize.go`, `derive_text.go`, `etag.go`, `extract.go`; `make lint-platform` rejects those names; **owner-approved Dec 5 2026, batch 44, B44-18 (B9-8): the lint rule stays and the unit row was corrected to the allowed names above**; the 8.1 and 8.2 layouts and the F05-U02 row still use the old names and meet the same rule when built: Not verified). Normalize raises six of the nine RULE-2 codes; `richtext_bad_file`, `richtext_bad_mention` and `richtext_bad_issue_link` need workspace data and are **not raised here**: the package returns `FileIDs`, `MentionUserIDs` and `IssueLinkIDs` (unique, document order, no JSON path) for the callers. `label` on mentions and issue links is validated but never stored or indexed. The etag is the hash of the canonical envelope (`doc` and `schema`) and keeps 32 hex characters while RULE-3 says 16 (open conflict). Tables are checked on a logical grid (colspan and rowspan occupancy, width up to 20, overlapping spans refused as `richtext_bad_attr`). Interior blank blocks keep their separator in `Text` (a proposed layout; the spec gives none). The output is bounded by its marshalled size (2 MiB). **Open owner questions:** who raises `bad_file`, `bad_mention` and `bad_issue_link` and how a per-occurrence path reaches them; where labels are resolved for read, export, email and the F13 public render; the etag width; the text layout of blank blocks; whether the 50-row cap counts rows implied by a trailing rowspan (not enforced, UNPROVEN); idempotence with a lowered `MaxBytes`. Evidence: `review/wave1-batch9/F05-U01.md`, `F05-U01-R2.md`, `F05-U01-RESOLUTION.md` (38 mutations killed).

**As built (batch 14 part 3, F05-U02, `draqen-api` PR #103):** `internal/richtext` gained `service_markdown*.go` and `service_email_html*.go`. goldmark v1.8.7 (MIT) is a test-only dependency (`THIRD-PARTY-NOTICES.md`). `ToMarkdown` has no resolver parameter, so F05-U37 needs a resolved variant (owner decision). Marks CommonMark cannot express are dropped. Panic recovery catches all panics (follow-up: narrow it).

## 11. Test plan
Unit: richtext (golden json->text/md, fuzz normalise idempotence, XSS corpus: `javascript:` href, `data:` image, nested depth 25, 21k nodes), duration parser table (`1h30m`, `1.5h`, `90`, `1d`, invalid), comment window logic table (author/admin x window open/closed x setting 0), reaction limit, relation cycle graphs, fractional `after_id` ordering, etag stability across key order.
Contract: every operation vs OpenAPI (schemathesis-style) incl. error codes in `Problem.code` enum; customer-viewer schema excludes internal-only properties (`replies` of internal, `can`, `origin`).
Integration (Floci/docker with MinIO): presign -> PUT -> complete -> scan (noop and fake infected scanner) -> download as staff and as customer; checksum mismatch; size over limit 413; concurrent content PUT same etag (one wins, one 409); two saves to different fields both succeed; comment send+set status with failing gate rolls back both; mark-duplicate move_and_link/link_only/off; convert checklist item atomicity with failing gate; worklog in auto vs manual modes with rollups; soft-delete + restore comment counters; events appear in History within same tx (`sync_id` monotonic).
Security: tenant isolation (IDs from tenant B return 404 on every endpoint; file download across tenants); IDOR on comments/attachments/worklogs/checklist; customer connection cannot read internal comments even when SQL predicate is removed (RLS guard test), cannot fetch internal attachments or files (via file id guess, via editor image of internal comment), cannot see history rows with `visibility='internal'`, cannot see sensitive custom fields; guest via share; security-level restricted issue: relations masked, subscriber stripped, files 404; XSS: stored payload sanitised, rendered with `rel` attrs; SVG upload served as attachment never inline; MIME sniff mismatch; presigned URL TTL honoured; rate limits on presign (cost 10, 429); hidden-mention rule; override audit entry on visibility revert; stub-user customer can reply.
Performance (budget `15-performance-budget.md`): detail composite GET with default includes p95 < 120 ms server at 5k comments/issue (page of 50), comments page p95 < 80 ms, content PUT p95 < 60 ms for 100 KiB docs, events page p95 < 80 ms with 100k events issue, presign p95 < 40 ms, complete p95 < 120 ms. UI: peek open cached < 100 ms; typing latency < 16 ms with 50k-char doc; comments tab of 1 000 items scroll 60 fps (virtualised).
Accessibility: axe on peek/page/customer view; keyboard-only run through compose-comment, attach, log time, convert checklist, resolve; screen reader smoke (new comment live region).
i18n pseudo-locale (`xx-LONG`, `xx-RTL`): no truncated buttons, composer toggle labels fit, RTL editor direction `dir=auto` for content.
Migration: `rich_text_file_refs` up/down on populated DB; backfill for existing editor images (job `files.backfill_refs`: scan JSON of issues/comments in chunks of 1 000, resumable, idempotent).
e2e (Playwright): open peek from list -> edit description -> conflict from second browser context -> resolve; paste screenshot into description; inline comment on selection, delete the text, see orphaned; internal note vs external reply as staff and as customer in two contexts; reopen as customer; log time via shortcut; mark duplicate.

## 12. Observability
- Log fields (structured): `feature=issue_detail`, `op`, `issue_id`, `workspace_id`, `actor_type`, `change_group_id`, `etag_conflict` bool, `rich_bytes`, `file_id`, `scan_status`, `visibility`; never bodies.
- Metrics: `issue_content_saves_total{field,result}`, `issue_content_conflicts_total`, `richtext_reject_total{code}`, `comments_created_total{visibility,source}`, `comment_edit_denied_total{reason}`, `files_presign_total{result}`, `files_upload_bytes_total`, `files_scan_total{status}`, `files_scan_latency_seconds`, `files_pending_gauge`, `attachments_download_denied_total{reason}`, `worklog_seconds_total`, `relations_cycle_rejected_total`, `detail_composite_latency_seconds{include_set}`, `capabilities_cache_hit_ratio`; UI RUM: `peek_open_ms`, `editor_chunk_ms`, `autosave_fail_total`.
- Traces: span per service call; attributes `issue.id`, `field`; link job spans to originating request via `request_id`.
- Alarms: scan backlog `files_pending_gauge > 500 for 10 m`; scan error ratio > 5%; infected count > 0 (notify security channel); `richtext_reject_total` spike (> 10x baseline, possible attack); content conflict ratio > 5% (UX regression); 5xx on presign/complete > 1%; orphan purge failures.
- Dashboard `issue-detail`: save latency, conflicts, upload funnel (presign->complete->scan), comments per minute by visibility, denied-download reasons, detail composite p95 by include set, queue depth of `files.scan`.

## 13. Rollout
- Flags: `issue_detail.enabled` (default on), `issue_detail.description_history` (UI panel, default off at launch, backend always on), `issue_detail.inline_comments` (default on), `issue_detail.comment_translate`, `issue_detail.worklog_inline` (default on), `files.scan.enabled` (default off dev/Free/Pro, on Business and above). Entitlement keys used: `core`, `service_desk`, `time_tracking`, `integrations_git`, `sla`, `canned`, `translation`, plus new request `storage_gb` (limit) to 06.
- Migrations order: (1) 02 tables exist; (2) `rich_text_file_refs`; (3) index `ix_comments_roots`; (4) deploy API with `files.backfill_refs` job; (5) run backfill; (6) enable UI. Expand/contract: nothing destructive.
- Kill switches: flag per capability at runtime in `capabilities` (UI hides), server returns 422 `feature_disabled` for comments/attachments/worklogs per switch; global `issue_detail.readonly` flag blocks writes (incident mode).
- Registry contributions (R18): 
  - Settings keys (requested to 03; scope W,T unless noted): `comments.allow_delete` (b, true), `comments.allow_resolve` (b, true), `comments.allow_translate` (b, true), `comments.allow_inline` (b, true), `comments.default_visibility` (e `last_used,internal,external`, `last_used`), `attachments.max_per_issue` (i 1..1000, 200, W), `attachments.blocked_extensions_extra` (json array, [], W, lock), `time_tracking.billable_default` (b false, already requested by 02), `time_tracking.hours_per_day` (i 1..24, 8, W), `workflow.duplicate_add_subscribers` (b true, W,T).
  - Job kinds: `files.scan`, `files.purge_orphans`, `files.purge_deleted`, `files.backfill_refs`, `issues.purge_comment_bodies`, `issuecontent.strip_stale_anchors`.
  - Retention keys: `comment_tombstone_days` (30), `file_deleted_grace_days` (7), `files_pending_hours` (24).
  - Notification types: none new.
  - Entitlement/limit: `storage_gb`.
- Catalog addenda: no new events or permission atoms (files `catalogs/addenda/F05-events.md` and `F05-permissions.md` are intentionally not created). One request: the `Problem.code` additions in section 4 go into `12-api-conventions.md` section 7 at integration.
- User reference columns (R21): `comments.author_id` (polymorphic by `author_type`), `comments.resolved_by_id`, `comments.deleted_by_id`, `reactions.user_id`, `mentions.user_id`, `mentions.actor_id`, `attachments.created_by_id` (polymorphic), `files.uploaded_by_id`, `files.marked_by_id`, `checklist_items.assignee_id`, `checklist_items.done_by_id`, `worklogs.user_id`, `issue_subscribers.user_id`, `issue_text_versions.editor_id` (polymorphic), `issue_relations.created_by_id` (polymorphic).
- Docs to update: `ui/issue-detail.md` (link to this doc, comment switch names), `i18n-keys.md`, `08-keyboard-shortcuts.md` (reply key), `12-api-conventions.md` error codes.

## 14. DECISIONS-NEEDED
| ID | Question | Options | Recommended default (used) | Impact if wrong |
|---|---|---|---|---|
| D-F05-1 | Conflict key for rich-text saves | per-issue `version` / per-field etag / CRDT | per-field etag (no schema change, no false conflicts) | Switching to CRDT later changes PUT contract only |
| D-F05-2 | Upload method | single presigned PUT <= 25 MiB / multipart for large | single PUT; multipart when instance cap raised > 25 MiB | Large file customers hit limit sooner |
| D-F05-3 | Customer download while scan pending | block / allow | block for customers, warn staff | Support friction on slow scanner |
| D-F05-4 | Max comments per issue | none / 5 000 soft cap | soft cap 5 000 (422 `limit_reached` with admin override) | Pathological threads slow list |
| D-F05-5 | Shortcut to focus composer | `C`(conflicts with create) / `R` reply / none | `R` when a comment focused, `Mod+Shift+Enter` not used; composer focus via click or `Tab` | Shortcut doc update |
| D-F05-6 | Hidden-mention in external comment | block / warn+ack / allow silently | warn + acknowledge, plain-text rendering | Leak of internal user names if ack ignored |
| D-F05-7 | Edit window applies to admins | yes / no | no (non-authors with unconditional atom bypass) | Compliance orgs may want strict |
| D-F05-8 | Inline comments visible to customers | yes / no | no (internal only) | Feature split if customers need review comments |
| D-F05-9 | Blocked extension list | strict list / allow-all with scan | strict launch list + workspace extras | Legit `.jar`/`.app` blocked |
| D-F05-10 | Checklist convert leaves tombstone | tombstone / delete | tombstone showing key | Visual clutter |

## 15. Definition of done
- [ ] All first-release units (slices a and b: 30 counted rows; U31 and U32 are after first release) merged; contract file `contract/issue-detail.yaml` validates and mock server serves it.
- [ ] Every RULE id present in section 7 (RULE-1 to RULE-84 with gaps at 9, 24 to 29, 43 to 49, 66 to 69, plus RULE-32a, RULE-85, RULE-86) has at least one automated test (traceability table in test files via `// RULE-n`).
- [ ] Security matrix green: tenant isolation, IDOR, customer/guest visibility, RLS guards, XSS corpus, file download auth.
- [ ] Perf budgets from section 11 met on 1M issues / 5k comments fixture; peek-from-cache < 100 ms in Playwright trace.
- [ ] Accessibility: axe 0 serious/critical on peek, page, customer view; keyboard-only flows pass.
- [ ] i18n: all strings via keys, pseudo-locale passes, customer-facing labels use terminology/customer labels.
- [ ] Shadow DOM harness (embedded in host page) passes editor, menus, shortcuts, uploads.
- [ ] Observability: metrics, alarms, dashboard deployed; scan backlog alarm tested.
- [ ] Registry contributions delivered to 03/06 owners; `files.backfill_refs` run on staging.
- [ ] Rollout flags/entitlements configured; kill switch tested; runbook merged.

### Amendment (Modern web guidance audit, Nov 19): sanitisation of rendered rich text
All comment, description and peek content renders through the TipTap JSON renderer; diagram (Mermaid SVG) and markdown content inserted as HTML goes through `platform/sanitize` (F26-U42, design-system 6.14, ADR-007). Server email HTML is sanitised server-side (F05-U02). Unit: F05-U30.

## Addenda (Dec 7 2026)
- `F05b-time-capture-l2.md`: time tracking layer L2 (timers, sessions, idle, recovery, correction, worklog export and audit view; B44-17, B50-5). Owner of L3 to L5: `F32-timesheets-l3.md`, `F33-cost-billing-l4.md`, `F34-resource-planning-l5.md`.
