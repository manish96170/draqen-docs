# F21 Import, sync connectors and export (feature doc v2)

Status: draft, open items listed in sections 14 and 16 (round 3 applied Nov 22, batch 20). Owner module: `internal/importer`, `internal/syncer`, `internal/exporter` (06 tables, section 10 and 11). Written against `_CONVENTIONS-v2.md`.
Inputs read: `ui/admin-data.md` (sections 1-3, 7), `data-model/06` sections 9, 10, 11, 14, 24, 25; `data-model/02` 3.2 (issues), 3.12, 3.15, 3.17-3.18 (files, attachments), 3.27 (`external_refs`), 3.28 (S1, rule S-10); `data-model/01` 3.9 (placeholders), 4.4; `catalogs/events.md` 3.20-3.21 + addenda 06, F22; `catalogs/permissions.md` import/sync/export atoms; `12-api-conventions.md` (sections 4-8, 11, 14); ADR-004, 007, 008, 010, 011, 012; S1 doc; `16-editions-and-plans.md`; `15-performance-budget.md`.
Real-world input: one-off migration scripts and spreadsheets from large customer workspaces (provenance in the decision log, `features/DECISIONS-ANSWERED.md`, not reproduced here). Section 7.4 lists every pitfall they taught us, each with the RULE that fixes it.

Note on API style: `12-api-conventions.md` (REST + OpenAPI) is binding for this feature, as in the other feature docs; `ui/admin-data.md` section 7 paths are kept and extended.

---

## 1. Summary and scope

### 1.1 What this feature is
One **importer engine** (Go package `internal/importer`, plus a resumable job runner on `jobs-import`) shared by the admin wizard and the CLI (`draqen import ...`). It reads from **source adapters** (Linear API, Jira Cloud API, Jira export file, GitHub Issues API, CSV), maps entities through an editable mapping, and writes either through the **private fast path** (direct service calls, 250-item chunks, one `sync_id` per chunk, `bypass_gates` audited) or the **public API path** (HTTP client against `/v1`, honours gates and rate limits).
**Sync connectors** (`internal/syncer`) keep Linear and Jira in step with Draqen after or instead of a one-off import: in, out, two-way per field set, with field ownership, conflict policies, loop prevention, health dashboard and error queue.
**Export** (`internal/exporter`) builds full workspace exports (JSON + attachments zip), view exports (CSV/JSON/XLSX), Linear- and Jira-compatible CSV, scheduled exports with a recipient allow-list, redaction, per-team permissions.

### 1.2 In scope (launch)
| Area | Launch scope |
|---|---|
| Adapters | first release: Linear (API key and OAuth), Jira Cloud (API token basic and OAuth 3LO), Jira CSV file, CSV (generic + two presets). After first release: Jira XML (U38), GitHub Issues (U39), Jira Server/DC REST (U31, U34) |
| Entities imported | users (placeholders), teams (map only), statuses/priorities/issue types/labels/components/versions (map or create), custom fields (map or create), projects, milestones, cycles, issues, sub-issues (parent), relations, comments (internal/external), attachments and inline images (re-hosted), worklogs, watchers/subscribers, Jira security level -> S1 level |
| Engine | wizard steps 1-7, dry run toggle, private vs public path, `bypass_gates` audit, `origin=imported` + "Migrated" label, rollback, incremental re-run, pause/resume/cancel, error list with retry/skip, mapping presets, job history, rate-limit governor |
| Sync | first release: inbound one-way for Linear and Jira Cloud; outbound and two-way (flag `f21.sync_two_way`, U32) tagged `after` first release here, while owner answer D-F21-11 says "built now, enabled first for our workspace" (conflict, unresolved, see 1.6); webhooks + poll fallback; field sets with owner side; conflict policies `last_writer_wins`, `source_wins`, `draqen_wins`, `manual`; health, error queue, drift, pause/resume, safe disable, unlink |
| Export | workspace (JSON + attachments zip), view export (CSV/JSON/XLSX), Linear CSV and Jira CSV compat, scheduled (S3/email) with allow-list, redaction, per-team permission, plan size cap, S1 filtering |

### 1.3 Out of scope (explicit)
Jira "Backup system" zip (D-F21-3, owner answer Nov 17: the zip stays out; the Jira Server/DC REST adapter is IN scope per the same answer, units U31 and U34, tagged `after` first release; Stage 1 review: the earlier wording listed the REST adapter as out of scope, which contradicted the answer and section 1.2; whether the owner meant the REST adapter before or after the first release is not recorded: open question); Linear roadmaps, customer needs, Linear documents (counted and reported as `skipped_unsupported`, not imported); Linear initiatives, sub-initiatives with **all their parent links** (no flattening, `initiative_relations`, owner-approved Dec 2 2026), **every initiative link of a Linear project** (`initiative_projects`, owner-approved Dec 3 2026) and Jira Plans initiatives are imported when `planning.initiatives_enabled` is on (F21-U44, batch 27, amended Dec 2 2026; otherwise `skipped_unsupported`); GitHub Projects v2 boards and reactions; CRM sync through F21 adapters (`external_refs` supports it, no F21 adapter; the Salesforce and HubSpot connectors approved at launch, D-F14-5, are owned by F14 behind its `Upserter` interface, not by F21); Asana/Trello/Monday adapters; two-way sync of attachments and worklogs (in only); historical field-by-field history import except status history (option); the audit log UI (F22); retention UI (F22); translation (F20).

### 1.4 Links
UI: `ui/admin-data.md` sections 1-3. ADRs: 004 (queue), 007 (rich text; markdown -> JSON in importer), 008 (visibility in queries), 010, 011 (serverless: chunk jobs, no long-lived process), 012 (sync ids). Data model: 06 s10, s11, s9.1; 02 s3.27. Related features: S1 (security levels), F22 (audit/retention), F-files (presign/scan), F-identity (placeholders, `member.merge`).

---

### 1.5 Problem statement, goals and non-goals

**Problem.** Teams arrive with years of history in Linear, Jira, GitHub or spreadsheets, and need to leave or mirror without losing data or leaking restricted data. Today there is no safe, rollback-able path.

**Goals.** Import with idempotency, dry run, rollback and re-run; export with the same visibility rules as the UI; sync inbound (first release) with loop prevention; every write path audited; every egress follows S1 (leak matrix L19, L20).

**Non-goals.** Source writes outside the opt-in sync; Linear roadmaps, customer needs and documents (initiatives: see F21-U44; reported as `skipped_unsupported`, and not cancelled as capabilities of Draqen: documents are F12, customer requests are F14); GitHub Projects v2; CRM sync through F21 (F14 owns the CRM connectors); Jira backup zip; two-way sync in the first release (original wording kept; it conflicts with owner answer D-F21-11 "built now, enabled first for our workspace", unresolved, see 1.6); a second public write path with weaker gates.

### 1.6 Alternatives considered

| Alternative | Why not (yet) |
|---|---|
| Public API only | too slow for 100k-issue sources (UNVERIFIED throughput); kept as the path for small jobs |
| Private path without grants | a standing permission is a second write path; owner decision D-F21-15 |
| Drop two-way | not dropped. Owner answer D-F21-11 (Nov 17): "built now, enabled first for our workspace" (flag `f21.sync_two_way`). This file tags U32 and outbound/two-way `after` first release and called it "decided build later"; those two readings differ and which one the owner intends is open (Stage 1 review, questions register) |
| One file per product (importer, exporter, sync) | rejected for now (churn); slice tags carry the split (R3B-C3) |
| Scheduled exports that include restricted rows for override holders | irreversible once the file leaves; rejected (R3B-S5 option b) |

### 1.7 Risks and mitigations

| Risk | Impact | Mitigation | Decision | Test |
|---|---|---|---|---|
| Header backdating by any `import.create` caller | forged history, silent notifications | credential minted per job, live job only | R3B-I1 | RULE-59 tests |
| Grant issued and used by one person | no separation of duties | issuer is not grantee | R3B-I1 | U37 |
| Export leaks restricted rows | data leak | always excluded when scheduled or emailed | R3B-S5 | S1 L19 |
| SSRF and parser bombs | host access, DoS | shared egress client, parser limits (proposals) | AB-07 | RULE-58 |
| Throughput claims unmeasured | slow cutover | measure first (S12 style spike) | open | perf suite |

## 2. Dependencies

### 2.1 Interfaces consumed (other units code against these; all must exist or be mocked via the fixtures unit)
| From | Interface (Go) | Assumption |
|---|---|---|
| 01 identity | `identity.CreatePlaceholder(ctx, tx, ws uuid.UUID, p PlaceholderIn) (userID uuid.UUID, created bool, err error)` where `PlaceholderIn{Source, ExternalID, Name string; Email *string; MemberType string}` | reuses by email; emits `member.placeholder_created`; never a seat |
| 01 | `identity.ClaimPlaceholder(ctx, ws, placeholderUserID, realUserID uuid.UUID) (jobID uuid.UUID, err error)` | called by login hook; job `import.placeholder_claim` reassigns via `identity.reassign_user` |
| 01 | `identity.FindMembersByEmail(ctx, tx, ws uuid.UUID, emails []string) (map[string]MemberRef, error)` | case-insensitive; active, invited and placeholder members |
| 01 | `authz.Can(ctx, actor, atom string, res Resource) error`; `authz.Plan(actor, atom)` + `authz.SQL(plan, alias, cols)` | export queries embed visibility including S1 layer L1b |
| 01 | `db.SetContext(ctx, tx, ctx{WorkspaceID, UserID (run_as), ActorType: "import"\|"sync", SecurityOverride bool})` | first statement of every chunk tx |
| F04 issues | `issues.BulkWriter` (F04 2.2; gaps in 2.2.4) | private fast path only; public path uses REST |
| F04 | `keys.Resolve(ctx, tx pgx.Tx, ref string) (IssueRef{ID, TeamID, Identifier, CanonicalIdentifier, MovedTo *string}, error)` (replaces `issues.ResolveKey`) | key resolution incl. `external_refs.old_key` |
| 02 | `files.Presign/Complete` flow and `files.PutStream(ctx, ws, in PutIn{Purpose "import"\|"export"\|"editor_image", Name, Mime string, Size int64, Body io.Reader, Source "import"}) (fileID uuid.UUID, err error)` (**Request R-F21-2**: server-side streaming upload used by workers, same scan pipeline `files.scan`) | `files.purpose` already has `import`, `export` |
| 02 | `labels.EnsureSystem(ctx, tx, ws, key "migrated") (labelID uuid.UUID, err error)` | system label `Migrated` (02 s3.9 seed); respects `archived_at` (archived = off switch) |
| 02 | `richtext.FromMarkdown(md string, resolve FileResolver) (DocJSON, error)`, `richtext.ToPlain(DocJSON) string`, `richtext.ToMarkdown(DocJSON) string` | ADR-007; `FromMarkdown` is implemented in the Node worker `tools/md2doc` (TipTap parser) behind Go interface `richtext.Converter`; the importer owns `ADF -> Markdown` (section 8.4) |
| 03 config | `fields.EnsureCustomField(ctx, tx, ws, def FieldDef) (fieldKey string, err error)`, `workflow.ListStatuses(ctx, ws, teamID)`, `issuetypes.Ensure(ctx, tx, ws, def)`, `components.Ensure`, `releases.EnsureVersion` | create-if-missing mapping option; entitlement `custom_fields` enforced inside |
| 03/gates | `gates.Check(ctx, in GateInput) ([]GateFailure, error)` (dry-run uses it in check mode) and `gate.bypassed` emitter `gates.RecordBypass(ctx, tx, jobID, gateIDs, issueCount)` | |
| 04 planning | `planning.EnsureProject/Milestone/Cycle(ctx, tx, ws, def)` | create-if-missing |
| 05 | `customers.FindContactByEmail` (only for Jira Service Management reporters, mapped to `reporter_id`/`customer_id` when option `customer_domains` set) | optional |
| 06 platform | `jobs.Enqueue(ctx, tx, EnqueueIn{Queue, Kind, Payload, GroupKey, IdempotencyKey, RunAt}) (uuid.UUID, error)`, `jobs.Heartbeat(ctx, jobID)`, `outbox.Emit(ctx, tx, ev Event)`, `idem.Claim(ctx, tx, scope, key string) (state, error)`, `syncid.Next(ctx, tx, ws) (int64, error)`, `integrations.GetSecrets(ctx, ws, integrationID) (Secrets, error)`, `entitlements.Has(ctx, ws, key) bool`, `entitlements.Limit(ctx, ws, key) int64`, `usage.Add(ctx, ws, metric string, n int64)` | |
| 06 | `audit.Write(ctx, tx, AuditIn)` for `bypass_gates` and exports | |
| infra | S3 client (`blob.Put/Get/PresignGet`), SES client for scheduled export email | |

### 2.2 Interfaces provided

#### 2.2.1 Engine (package `internal/importer`)
```go
// Source is implemented once per adapter. Adapters never write to Draqen and never mutate the source.
type Source interface {
	Kind() SourceKind                                  // linear | jira_cloud | jira_file | github_issues | csv
	Caps() Caps                                        // Incremental, Attachments, StatusHistory, SecurityLevels, Comments, Relations, Worklogs
	Test(ctx context.Context) (ConnInfo, error)        // connection test (wizard step 2); read-only scopes check
	Discover(ctx context.Context) (Catalog, error)     // teams/projects, statuses, priorities, types, labels, users, fields, security levels
	Count(ctx context.Context, sc Scope) (Counts, error)
	// Stream emits batches in dependency order (EntityOrder). cursor is opaque and resumable.
	Stream(ctx context.Context, sc Scope, cur Cursor, out chan<- Batch) error
	Fetch(ctx context.Context, ref BlobRef) (io.ReadCloser, BlobMeta, error) // attachment/inline image download, auth handled inside
	Limits() RateSpec                                  // headers/policy used by the Governor
}
type Batch struct {
	Entity  EntityType       // user,label,component,version,project,milestone,cycle,issue,comment,attachment,worklog,relation
	Items   []Item
	Cursor  Cursor           // after this batch
	HighWM  time.Time        // max source updated_at seen (incremental watermark)
}
type Item struct {
	ExternalID, ExternalKey, ExternalURL string
	UpdatedAt  time.Time
	ParentExternalID string                // issue parent / comment issue / attachment issue
	Canon      json.RawMessage           // canonical source JSON (section 8.3), schema v1
	Blobs      []BlobRef                 // attachments + inline images discovered
}

// Engine
type Engine struct{ /* deps injected */ }
func (e *Engine) Plan(ctx, jobID uuid.UUID) (PlanResult, error)           // suggest mapping + unmapped values (wizard step 4)
func (e *Engine) DryRun(ctx, jobID uuid.UUID) (Report, error)             // no writes (RULE-6)
func (e *Engine) RunChunk(ctx, jobID uuid.UUID, ck Checkpoint) (Checkpoint, Done bool, err error) // one job message
func (e *Engine) Pause(ctx, jobID) error; Resume(...); Cancel(...)
func (e *Engine) RollbackPreview(ctx, jobID) (RollbackImpact, error)
func (e *Engine) Rollback(ctx, jobID uuid.UUID, in RollbackIn) error
func (e *Engine) Retry(ctx, jobID uuid.UUID, errorIDs []uuid.UUID) error

// Sink hides the path. PrivateSink = services in-process (BulkWriter); PublicSink = REST client with Idempotency-Key.
type Sink interface {
	WriteChunk(ctx context.Context, ch Chunk) (ChunkResult, error)  // one tx (private) or N requests (public)
	Path() Path
}
```
CLI (`cmd/draqen`, thin client of the same Engine library when run with `--local` DSN, otherwise REST):
```
draqen import plan   --source jira_cloud --integration <id> --scope scope.json [--preset <name>] -o job.json
draqen import dry-run <job|file> ; draqen import run <job> [--path private_fast|public_api] [--bypass-gates] [--wait]
draqen import status|pause|resume|cancel|errors|retry|rollback|rerun <job> ; draqen import lookup --source jira --key PROJ-123
draqen export workspace|view|compat|schedule ... ; draqen sync status|pause|resume <connector>
```
Exit codes: 0 ok, 2 usage, 3 completed_with_errors, 4 failed, 5 blocked (rollback edited items), 6 entitlement.

#### 2.2.2 Mapping and reports (stable JSON, `v:1`)
`import_jobs.scope` and `.mapping` exactly as 06 10.1.1. Report files (`import_jobs.report_file_id`, zip of): `summary.json`, `mapping.csv` (`source_key,source_url,draqen_identifier,draqen_url,status_source,status_draqen,assignee_source,assignee_draqen,matched_by,comments,attachments_ok,attachments_expected,warnings`), `unmatched-users.csv` (`source_user,source_id,email,issues_involved,action`), `errors.csv`, `preview.json` (first 20 rendered payloads, dry run only). Same shape as the scripts' `jira-to-linear-mapping.csv`, `unmatched-users.csv`, `migration-summary.json`, `dry-run-preview.json`.

#### 2.2.3 Sync (package `internal/syncer`)
```go
type Adapter interface {  // linear and jira_cloud implement; jira_server reserved
	System() string
	Verify(ctx) (ConnInfo, error)
	RegisterWebhook(ctx, url, secret string, events []string) (hookID string, err error)
	DeregisterWebhook(ctx, hookID string) error
	ParseInbound(ctx, r *http.Request, secret string) ([]ExternalEvent, error)       // verifies signature, returns normalised events
	Poll(ctx, sc Scope, cur Cursor) ([]ExternalChange, Cursor, error)                // updated_at ordered
	Get(ctx, entity, externalID string) (Canon, error)
	Create(ctx, entity string, in Canon, tag string) (externalID, url string, err error)
	Update(ctx, entity, externalID string, patch map[string]any, tag string) (updatedAt time.Time, err error)
	Comment(ctx, externalIssueID string, in CommentIn, tag string) (externalID string, err error)
	Limits() RateSpec
}
func (s *Syncer) HandleInbound(ctx, connectorID uuid.UUID, evs []ExternalEvent) error       // events-sync consumer + HTTP edge
func (s *Syncer) Push(ctx, connectorID uuid.UUID, ev DraqenEvent) error                       // `sync-out` consumer (events-sync queue)
func (s *Syncer) Reconcile(ctx, connectorID uuid.UUID, entityID uuid.UUID) (ReconcileResult, error)
```
REST and store entities are in section 4; events in section 5 (all exist in the catalogue; one addendum row).

#### 2.2.4 Consumed: F04 `issues.BulkWriter` (provider F04 section 2.2 wins; the earlier request R-F21-1 is superseded)
```go
// Provided by F04 today (exact):
type BulkWriter interface {
    ReserveNumbers(ctx context.Context, tx pgx.Tx, team uuid.UUID, n int) (first int64, err error)
    CreateBatch(ctx context.Context, tx pgx.Tx, actor Actor, items []ImportIssue, opt BulkOptions) ([]CreatedRef, error)
}
// BulkOptions{ImportJobID, Origin: imported|synced, OriginSource, BypassGates bool, AttachMigratedLabel bool, ChunkSyncID}
// F21 `InsertIssues` = ReserveNumbers + CreateBatch (<= 250 per call, caller tx, preserves timestamps via ImportIssue, needs import.bypass_gates for BypassGates).
// Needed by F21 and NOT yet provided (new units, INTEGRATION-REPORT task B): F04-U32 UpdateBatch (incremental re-run, only unedited fields, RULE-21), InsertRelations, SetParents (depth <= 9, no cycles), PurgeForRollback;
// F05-U26 InsertComments, InsertWorklogs, InsertAttachments (bulk rows for already-uploaded files, source='import'|'sync').
```
Event suppression (`Suppress`), `SecurityOverride` and `PreserveTimestamps` are carried inside `BulkOptions`/`ImportIssue` extensions requested in F04-U32. Until F04-U32 and F05-U26 ship, F21-U10 implements the missing writers behind the same interface against the stub in `internal/issues/bulk/` (owned by F04's team).

---

## 3. Data

### 3.1 Tables used (no redefinition)
| Table | Owner (file, section) | How used |
|---|---|---|
| `import_jobs`, `import_errors`, `import_mapping_presets`, `import_created_entities`, `import_placeholder_users` | 06 s10.1-10.5 | engine state, rollback records, placeholder identity |
| `sync_connectors`, `sync_field_sets`, `sync_errors`, `sync_conflicts`, `sync_log` | 06 s11.1-11.4a | sync state (cursor, health, queue) |
| `export_jobs`, `export_schedules`, `export_allowed_recipients` | 06 s11.5-11.7 | export state |
| `external_refs` | 02 s3.27 | idempotency map (`kind='origin'|'link'`), `last_synced_hash`, `sync_origin_tag`, `external_updated_at` |
| `issues`, `comments`, `attachments`, `files`, `worklogs`, `issue_labels`, `issue_assignees`, `issue_relations`, `issue_subscribers`, `issue_events`, `labels`, `components`, `security_levels` | 02 | written via services; `origin`, `origin_source`, `import_job_id`, `imported_at` columns |
| `users`, `workspace_members` | 01 | placeholder users |
| `jobs`, `job_kinds`, `outbox`, `idempotency_keys`, `integrations`, `entitlements`, `usage_counters`, `audit_log`, `retention_policies` | 06 | queue, secrets, limits, audit |
| `saved_views` | 04 | `export_jobs.source_view_id` |
| `import_bypass_grants`, `import_bypass_grant_teams` | 06 s22 (migration 0015) | audited, time-limited bypass grants (section 17, RULE-59) |

### 3.2 New columns, indexes, seed (requests; owners apply)
| # | Target | Request | Why |
|---|---|---|---|
| R-F21-3 | 06 `import_jobs` | add `source_info jsonb not null default '{}'` (`{v:1, instance_url, cloud_id, account, edition, scopes[]}`), `high_watermark timestamptz null` (max source `updated_at` seen; incremental start), `cli_origin boolean not null default false` | reporting + incremental without parsing `stats` |
| R-F21-4 | 06 `import_jobs.options` schema | document keys: `{v:1, open_only, include_archived, since, rate_limit_rps, suppress[], import_status_history (bool, default true), on_existing ('skip'\|'update_unedited'\|'overwrite', default 'update_unedited'), gate_policy ('allow_with_warning'\|'downgrade_status'\|'skip', default 'allow_with_warning'), alias_source_keys (bool, default true), include_comments (bool, default true), include_worklogs (bool, default true), preserve_numbers (bool, default false), accept_name_matches (bool, default false), customer_domains[], truncate_description_at (int, default 200000), max_file_bytes (int, default plan cap), reconcile_deleted (bool, default false), stub_search_fields (object of data-model/06 31.11, optional draft, RULE-57)}` | engine behaviour (RULE-8, 13, 21, 28) |
| R-F21-5 | 06 `import_created_entities` | add index `(import_job_id, entity_type, op)` for rollback batching by dependency order | rollback |
| R-F21-6 | 06 `sync_connectors.config` schema | add `hold` object (reserved, null at launch; D-F21-6) and `loop` object `{v:1, echo_window_s:120}` | loop prevention (RULE-35) |
| R-F21-7 | 06 `export_jobs` | add `columns_hash bytea null`, `restricted_rows_excluded int null` (for header note), `compat text null` (`linear`\|`jira`) | S1 note, CSV reproducibility |
| R-F21-13 | 06 `issue_external_ids` (data-model/06 31.9, new Nov 20, F30 D-F30-3) | the importer writes **every** source id of each imported issue here, in the same transaction as the `external_refs` origin row; unique `(workspace_id, source, external_id)`; `options` gains `stub_search_fields` (draft of the workspace setting `archive.stub_search_fields`, applied when the job starts, see RULE-57) | archived stubs stay searchable by any source id; wizard step 5 |
| R-F21-8 | 02 `external_refs` | no new column; **index** `(workspace_id, source, entity_type, external_updated_at) WHERE kind IN ('origin','link')` for incremental scans | |
| R-F21-9 | 06 `job_kinds` seed | add kinds `import.attachments` (queue `jobs-import`, max_attempts 5), `export.workspace_part` (queue `jobs-export`), `sync.reconcile` (queue `events-sync`), `sync.webhook_register` (queue `jobs-maintenance`) | chunking |
| R-F21-11 | 02 `external_refs` | add `field_hashes jsonb null` (`{field_key: hex sha256 of the value at last sync}`, <= 4 KB; used for 3-way conflict detection, section 7.2 RULE-37) | per-field base value without storing values |
| R-F21-12 | 12-api / 02 | accept request header `Draqen-Import-Job: <import_job_id>` on write endpoints from callers holding `import.create`: sets request `suppress` to `["notifications","sla"]`, allows `created_at`/`updated_at` overrides on issues, comments, worklogs, and tags the entities with the job (`import_job_id`, `origin='imported'`); ignored (400 `validation_failed`) otherwise | public path (RULE-10, 17) |
| R-F21-10 | 06 `retention_targets` | add `import_source_files` (default 30 d after job finish, `files.purpose='import'`) | source CSV/XML files contain PII |

Migration ordering: all tables exist in 06 migration `0015_import_sync_export`; R-F21-3..12 are an additive migration `0015b_f21_columns` after 02 (`0007`) and before any F21 code. No data backfill.

### 3.3 Hot SQL (indexes relied on)
```sql
-- idempotent resolve of a batch (unique idx on external_refs origin/link)
SELECT external_id, entity_id, external_updated_at, last_synced_hash, sync_origin_tag
FROM external_refs
WHERE workspace_id = $1 AND source = $2 AND entity_type = $3 AND kind IN ('origin','link') AND external_id = ANY($4);

-- insert refs with race-safe upsert
INSERT INTO external_refs (id, workspace_id, entity_type, entity_id, kind, source, external_id, external_key, external_url,
                           import_job_id, connector_id, external_updated_at, last_synced_at, last_synced_hash, sync_origin_tag)
VALUES ... ON CONFLICT (workspace_id, source, entity_type, external_id) WHERE kind IN ('origin','link')
DO UPDATE SET external_updated_at = EXCLUDED.external_updated_at, last_synced_hash = EXCLUDED.last_synced_hash,
              last_synced_at = now(), external_key = EXCLUDED.external_key RETURNING entity_id, (xmax = 0) AS inserted;

-- number block for a team (02 3.3): UPDATE team_counters SET next_number = next_number + $n WHERE team_id = $1 RETURNING next_number - $n;

-- rollback: entities of a job in reverse dependency order (ix import_created_entities PK + R-F21-5)
SELECT entity_type, entity_id, version_at_import FROM import_created_entities
WHERE import_job_id = $1 AND entity_type = $2 AND op = 'created' ORDER BY entity_id LIMIT 500;

-- edited-since-import check for issues (uses ix_issues_import_job)
SELECT i.id FROM issues i JOIN import_created_entities c ON c.entity_id = i.id AND c.import_job_id = $1 AND c.entity_type='issue'
WHERE i.import_job_id = $1 AND i.version <> c.version_at_import;
```

## 4. API contract

Conventions (12): snake_case, UUIDv7, `application/problem+json`, keyset pagination (`first` 1..250 default 50, `after`), `Idempotency-Key` honoured 24 h on every POST, `expected_version` in PATCH/POST-with-state bodies (409 `conflict` with current object), `X-Request-Id`. All endpoints require `Authorization: Bearer`. Rate-limit cost: reads 1; writes 2 (the F21 override of the F19 default of 5 + 0.1 per field; X6, owner-approved Dec 5 2026, batch 44); `POST /v1/exports` 50 and endpoint limit 10/hour/workspace (`X-RateLimit-Endpoint-Name: exports.create`); `POST .../dry-run` and `/run` 20 each and endpoint limit 6/hour/workspace; `GET .../discover` 25 (calls the source). Import traffic using the **public path** is ordinary API traffic and is counted against the importing user's API quota; the private path is not.
Error codes used: `unauthenticated`, `forbidden`, `not_found`, `validation_failed` (field codes below), `conflict` (`import_state`, `import_edited_items`, `connector_state`, `idempotency_key_reuse`), `gate_failed` (public path items, reported per item in `import_errors` as `gate_conflict`, and returned by `POST /v1/sync-connectors/{id}/conflicts/{cid}` when applying a value is blocked by a gate), `ratelimited`, `cost_exceeded`, `entitlement_required` (`feature`: `import`, `sync_connectors`, `export`, `export_full`, `scheduled_reports`), `plan_limit` as `entitlement_required` with `extensions.limit` (`export.max_bytes`, `issues.max`, `upload.max_bytes`, `storage.bytes`), `internal`.
`validation_failed` field codes: `unsupported_source`, `source_unreachable`, `credentials_invalid`, `scope_empty`, `mapping_incomplete`, `unknown_status`, `unknown_user`, `file_too_large`, `file_unreadable`, `bypass_requires_grant`, `bypass_not_allowed`, `window_too_large`, `recipient_not_allowed`, `format_unsupported`, `field_set_overlap`, `owner_required`, `direction_conflict`.

### 4.1 `contract/import-sync-export.yaml`
```yaml
openapi: 3.1.0
info: { title: Draqen F21 import, sync, export, version: 1.0.0 }
servers: [ { url: /v1 } ]
security: [ { bearer: [] } ]
tags: [ { name: imports }, { name: import-presets }, { name: sync-connectors }, { name: exports }, { name: export-schedules } ]
paths:
  /imports:
    get:
      tags: [imports]
      operationId: listImports
      summary: Job history
      x-permission: import.read
      x-entitlement: import
      x-rate-limit-cost: 1
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: status, in: query, schema: { type: array, items: { $ref: '#/components/schemas/ImportStatus' } } }
        - { name: source, in: query, schema: { $ref: '#/components/schemas/ImportSource' } }
        - { name: order_by, in: query, schema: { type: string, enum: [created_at, finished_at], default: created_at } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ImportJobPage' } } } }
        '403': { $ref: '#/components/responses/Problem' }
    post:
      tags: [imports]
      operationId: createImport
      summary: Create a draft job (wizard step 1) or a full job (CLI)
      x-permission: import.create
      x-entitlement: import
      x-rate-limit-cost: 2
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/ImportJobCreate' } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/ImportJobEnvelope' } } } }
        '400': { $ref: '#/components/responses/Problem' }
        '402': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /imports/{id}:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get:
      tags: [imports]
      operationId: getImport
      x-permission: import.read
      x-rate-limit-cost: 1
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ImportJobEnvelope' } } } }
        '404': { $ref: '#/components/responses/Problem' }
    patch:
      tags: [imports]
      operationId: updateImport
      summary: Edit draft/mapping state (status draft..mapping only; scope, mapping, options, path, bypass_gates, name, preset_id, source_file_id)
      x-permission: import.create
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/ImportJobPatch' } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ImportJobEnvelope' } } } }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
    delete:
      tags: [imports]
      operationId: deleteImportDraft
      summary: Delete a draft or finished job record (not while running; rolled-back or never-run only)
      x-permission: import.create
      x-rate-limit-cost: 2
      responses:
        '204': { description: deleted }
        '409': { $ref: '#/components/responses/Problem' }
  /imports/{id}/connect:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [imports]
      operationId: testImportConnection
      summary: Step 2. Test credentials; stores them as an integration (type linear|jira_cloud|github) and sets integration_id, or validates the source file
      x-permission: import.create
      x-rate-limit-cost: 10
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/ConnectRequest' } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectResult' } } } }
        '422': { $ref: '#/components/responses/Problem' }
  /imports/{id}/discover:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get:
      tags: [imports]
      operationId: discoverImportSource
      summary: Step 3/4 catalog of the source (teams, projects, statuses, priorities, types, labels, users, custom fields, security levels, counts)
      x-permission: import.create
      x-rate-limit-cost: 25
      parameters:
        - { name: kind, in: query, schema: { type: string, enum: [teams, statuses, priorities, issue_types, labels, users, fields, components, versions, security_levels, counts] } }
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/CatalogPage' } } } }
        '422': { $ref: '#/components/responses/Problem' }
  /imports/{id}/preview:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [imports]
      operationId: previewImportMapping
      summary: Auto-suggest mapping from catalog and workspace config; returns suggestions, unmapped values and match confidence. Writes nothing.
      x-permission: import.create
      x-rate-limit-cost: 10
      requestBody: { required: false, content: { application/json: { schema: { type: object, properties: { preset_id: { type: string, format: uuid } } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/MappingPlan' } } } }
  /imports/{id}/dry-run:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [imports]
      operationId: startImportDryRun
      summary: Step 5 (optional). Creates a linked dry-run job (is_dry_run=true, dry_run_of_id=this). 202 with the dry-run job.
      x-permission: import.create
      x-rate-limit-cost: 20
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: false, content: { application/json: { schema: { type: object, properties: { sample_size: { type: integer, minimum: 0, maximum: 1000, default: 20 }, expected_version: { type: integer } } } } } }
      responses:
        '202': { description: accepted, content: { application/json: { schema: { $ref: '#/components/schemas/ImportJobEnvelope' } } } }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
  /imports/{id}/run:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [imports]
      operationId: startImport
      summary: Step 6. Queue the run. bypass_gates=true requires path private_fast and import.bypass_gates (403 forbidden otherwise)
      x-permission: import.create
      x-permission-extra: [ import.bypass_gates (only when bypass_gates=true) ]
      x-entitlement: import
      x-rate-limit-cost: 20
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/RunRequest' } } }
      responses:
        '202': { description: queued, content: { application/json: { schema: { $ref: '#/components/schemas/ImportJobEnvelope' } } } }
        '402': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
  /imports/{id}/pause:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post: { tags: [imports], operationId: pauseImport, x-permission: import.create, x-rate-limit-cost: 2, responses: { '200': { $ref: '#/components/responses/ImportJob' }, '409': { $ref: '#/components/responses/Problem' } } }
  /imports/{id}/resume:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post: { tags: [imports], operationId: resumeImport, x-permission: import.create, x-rate-limit-cost: 2, responses: { '200': { $ref: '#/components/responses/ImportJob' }, '409': { $ref: '#/components/responses/Problem' } } }
  /imports/{id}/cancel:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post: { tags: [imports], operationId: cancelImport, summary: 'Stop; created items stay unless rolled back', x-permission: import.create, x-rate-limit-cost: 2, responses: { '200': { $ref: '#/components/responses/ImportJob' }, '409': { $ref: '#/components/responses/Problem' } } }
  /imports/{id}/rerun:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [imports]
      operationId: rerunImportIncremental
      summary: Create a new job with is_incremental=true, previous_job_id=this, same scope/mapping/path; 201 draft (run it with /run) unless auto_run=true
      x-permission: import.create
      x-rate-limit-cost: 5
      requestBody: { required: false, content: { application/json: { schema: { type: object, properties: { auto_run: { type: boolean, default: false }, since: { type: string, format: date-time, description: overrides the stored high_watermark } } } } } }
      responses:
        '201': { $ref: '#/components/responses/ImportJob' }
        '409': { $ref: '#/components/responses/Problem' }
  /imports/{id}/errors:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get:
      tags: [imports]
      operationId: listImportErrors
      x-permission: import.read
      x-rate-limit-cost: 1
      parameters:
        - { $ref: '#/components/parameters/First' }
        - { $ref: '#/components/parameters/After' }
        - { name: status, in: query, schema: { type: string, enum: [open, retried, skipped, resolved] } }
        - { name: code, in: query, schema: { type: string } }
        - { name: severity, in: query, schema: { type: string, enum: [warning, error] } }
        - { name: group_by, in: query, schema: { type: string, enum: [code], description: returns counts per code instead of rows } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ImportErrorPage' } } } }
  /imports/{id}/errors/retry:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [imports]
      operationId: retryImportErrors
      summary: Re-queue failed items (ids, or all open errors of a code). Allowed while running, paused or completed_with_errors.
      x-permission: import.create
      x-rate-limit-cost: 5
      requestBody: { required: true, content: { application/json: { schema: { type: object, properties: { error_ids: { type: array, maxItems: 1000, items: { type: string, format: uuid } }, code: { type: string }, all_open: { type: boolean } } } } } }
      responses:
        '202': { description: queued, content: { application/json: { schema: { type: object, properties: { requeued: { type: integer } } } } } }
        '409': { $ref: '#/components/responses/Problem' }
  /imports/{id}/errors/{error_id}/skip:
    parameters: [ { $ref: '#/components/parameters/Id' }, { name: error_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    post: { tags: [imports], operationId: skipImportError, x-permission: import.create, x-rate-limit-cost: 1, responses: { '204': { description: skipped } } }
  /imports/{id}/report:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get:
      tags: [imports]
      operationId: getImportReport
      summary: Dry-run or final report zip. 200 returns a 5-minute presigned URL
      x-permission: import.read
      x-rate-limit-cost: 2
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [url, expires_at], properties: { url: { type: string, format: uri }, expires_at: { type: string, format: date-time } } } } } }
        '404': { $ref: '#/components/responses/Problem' }
  /imports/{id}/rollback-preview:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get:
      tags: [imports]
      operationId: previewRollback
      summary: Impact count and the blocked (edited) list; returns an impact_token valid 10 minutes
      x-permission: import.rollback
      x-rate-limit-cost: 5
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/RollbackImpact' } } } }
        '409': { $ref: '#/components/responses/Problem' }
  /imports/{id}/rollback:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [imports]
      operationId: rollbackImport
      summary: Delete everything the job created. Blocked (409 import_edited_items) when edited items exist unless force=true and the caller also holds import.bypass_gates
      x-permission: import.rollback
      x-entitlement: import
      x-rate-limit-cost: 20
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/RollbackRequest' } } } }
      responses:
        '202': { $ref: '#/components/responses/ImportJob' }
        '403': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
  /imports/{id}/placeholders:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get:
      tags: [imports]
      operationId: listImportPlaceholders
      x-permission: import.read
      x-rate-limit-cost: 1
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' }, { name: claimed, in: query, schema: { type: boolean } } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/PlaceholderPage' } } } }
  /imports/lookup:
    get:
      tags: [imports]
      operationId: lookupByExternalKey
      summary: Where did external key X go (replaces jira-lookup.mjs). Visibility predicate applies; 404 if hidden
      x-permission: issue.read
      x-rate-limit-cost: 1
      parameters:
        - { name: source, in: query, required: true, schema: { $ref: '#/components/schemas/RefSource' } }
        - { name: key, in: query, required: true, schema: { type: array, maxItems: 100, items: { type: string } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, properties: { matches: { type: array, items: { type: object, properties: { external_key: { type: string }, external_url: { type: string }, issue_id: { type: string, format: uuid }, identifier: { type: string }, url: { type: string }, status: { type: string } } } }, not_found: { type: array, items: { type: string } } } } } } }
  /import-presets:
    get:
      tags: [import-presets]
      operationId: listImportPresets
      x-permission: import.read
      x-rate-limit-cost: 1
      parameters: [ { name: source, in: query, schema: { $ref: '#/components/schemas/ImportSource' } } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/MappingPreset' } } } } } } } }
    post:
      tags: [import-presets]
      operationId: createImportPreset
      x-permission: import.create
      x-rate-limit-cost: 2
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/MappingPresetIn' } } } }
      responses: { '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/MappingPreset' } } } }, '409': { $ref: '#/components/responses/Problem' } }
  /import-presets/{id}:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    put:
      tags: [import-presets]
      operationId: replaceImportPreset
      x-permission: import.create
      x-rate-limit-cost: 2
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/MappingPresetIn' } } } }
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/MappingPreset' } } } } }
    delete: { tags: [import-presets], operationId: deleteImportPreset, x-permission: import.create, x-rate-limit-cost: 2, responses: { '204': { description: deleted } } }
  /sync-connectors:
    get:
      tags: [sync-connectors]
      operationId: listSyncConnectors
      x-permission: sync.connector.read
      x-entitlement: sync_connectors
      x-rate-limit-cost: 1
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' }, { name: status, in: query, schema: { $ref: '#/components/schemas/ConnectorStatus' } } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectorPage' } } } }, '402': { $ref: '#/components/responses/Problem' } }
    post:
      tags: [sync-connectors]
      operationId: createSyncConnector
      x-permission: sync.connector.manage
      x-entitlement: sync_connectors
      x-rate-limit-cost: 5
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectorCreate' } } } }
      responses: { '201': { $ref: '#/components/responses/Connector' }, '402': { $ref: '#/components/responses/Problem' }, '422': { $ref: '#/components/responses/Problem' } }
  /sync-connectors/{id}:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get: { tags: [sync-connectors], operationId: getSyncConnector, x-permission: sync.connector.read, x-rate-limit-cost: 1, responses: { '200': { $ref: '#/components/responses/Connector' }, '404': { $ref: '#/components/responses/Problem' } } }
    patch:
      tags: [sync-connectors]
      operationId: updateSyncConnector
      summary: name, direction, conflict_policy, config, poll_interval_s; changing direction or scope of an active connector re-validates field sets
      x-permission: sync.connector.manage
      x-rate-limit-cost: 5
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectorPatch' } } } }
      responses: { '200': { $ref: '#/components/responses/Connector' }, '409': { $ref: '#/components/responses/Problem' }, '422': { $ref: '#/components/responses/Problem' } }
    delete:
      tags: [sync-connectors]
      operationId: deleteSyncConnector
      summary: Only when status is disabled (links already removed) or draft
      x-permission: sync.connector.manage
      x-rate-limit-cost: 5
      responses: { '204': { description: deleted }, '409': { $ref: '#/components/responses/Problem' } }
  /sync-connectors/{id}/activate:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post: { tags: [sync-connectors], operationId: activateSyncConnector, summary: 'draft to active; registers webhooks and runs the initial import job when requested', x-permission: sync.connector.manage, x-rate-limit-cost: 10, requestBody: { required: false, content: { application/json: { schema: { type: object, properties: { initial_import: { type: boolean, default: true }, expected_version: { type: integer } } } } } }, responses: { '200': { $ref: '#/components/responses/Connector' }, '422': { $ref: '#/components/responses/Problem' } } }
  /sync-connectors/{id}/pause:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post: { tags: [sync-connectors], operationId: pauseSyncConnector, x-permission: sync.connector.manage, x-rate-limit-cost: 2, responses: { '200': { $ref: '#/components/responses/Connector' } } }
  /sync-connectors/{id}/resume:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post: { tags: [sync-connectors], operationId: resumeSyncConnector, x-permission: sync.connector.manage, x-rate-limit-cost: 2, responses: { '200': { $ref: '#/components/responses/Connector' } } }
  /sync-connectors/{id}/disable:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [sync-connectors]
      operationId: disableSyncConnector
      summary: Safe disable. Deregisters webhooks, stops outbound, then unlinks every item in a job (status unlinking then disabled); removes Migrated label from items when unlink_removes_label
      x-permission: sync.connector.manage
      x-rate-limit-cost: 10
      requestBody: { required: false, content: { application/json: { schema: { type: object, properties: { remove_migrated_label: { type: boolean, default: false } } } } } }
      responses: { '202': { $ref: '#/components/responses/Connector' } }
  /sync-connectors/{id}/health:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get: { tags: [sync-connectors], operationId: getSyncHealth, x-permission: sync.connector.read, x-rate-limit-cost: 1, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/SyncHealth' } } } } } }
  /sync-connectors/{id}/field-sets:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get: { tags: [sync-connectors], operationId: listFieldSets, x-permission: sync.connector.read, x-rate-limit-cost: 1, responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/FieldSet' } } } } } } } } }
    put:
      tags: [sync-connectors]
      operationId: replaceFieldSets
      summary: Replace the whole set list atomically. A field may belong to at most one enabled set (422 field_set_overlap). Two-way sets need owner_side or a conflict policy.
      x-permission: sync.connector.manage
      x-rate-limit-cost: 5
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [field_sets], properties: { expected_version: { type: integer }, field_sets: { type: array, maxItems: 40, items: { $ref: '#/components/schemas/FieldSetIn' } } } } } } }
      responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/FieldSet' } } } } } } }, '422': { $ref: '#/components/responses/Problem' } }
  /sync-connectors/{id}/errors:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get:
      tags: [sync-connectors]
      operationId: listSyncErrors
      x-permission: sync.connector.read
      x-rate-limit-cost: 1
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' }, { name: status, in: query, schema: { type: string, enum: [open, retrying, resolved, skipped, dead] } }, { name: code, in: query, schema: { type: string } } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/SyncErrorPage' } } } } }
  /sync-connectors/{id}/errors/{error_id}/retry:
    parameters: [ { $ref: '#/components/parameters/Id' }, { name: error_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    post: { tags: [sync-connectors], operationId: retrySyncError, x-permission: sync.connector.manage, x-rate-limit-cost: 2, responses: { '202': { description: queued }, '409': { $ref: '#/components/responses/Problem' } } }
  /sync-connectors/{id}/errors/{error_id}/skip:
    parameters: [ { $ref: '#/components/parameters/Id' }, { name: error_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    post: { tags: [sync-connectors], operationId: skipSyncError, x-permission: sync.connector.manage, x-rate-limit-cost: 2, responses: { '204': { description: skipped } } }
  /sync-connectors/{id}/conflicts:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get:
      tags: [sync-connectors]
      operationId: listSyncConflicts
      x-permission: sync.connector.read
      x-rate-limit-cost: 1
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' }, { name: status, in: query, schema: { type: string, enum: [pending_review, resolved_draqen, resolved_external, auto_resolved, dismissed] } } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ConflictPage' } } } } }
  /sync-connectors/{id}/conflicts/{conflict_id}:
    parameters: [ { $ref: '#/components/parameters/Id' }, { name: conflict_id, in: path, required: true, schema: { type: string, format: uuid } } ]
    post:
      tags: [sync-connectors]
      operationId: resolveSyncConflict
      summary: Choose the Draqen or the external value; applies it on the losing side
      x-permission: sync.conflict.resolve
      x-rate-limit-cost: 2
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [resolution], properties: { resolution: { type: string, enum: [draqen, external, dismiss] } } } } } }
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/SyncConflict' } } } }, '409': { $ref: '#/components/responses/Problem' }, '422': { $ref: '#/components/responses/Problem' } }
  /sync-connectors/{id}/inbound:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [sync-connectors]
      operationId: receiveSyncWebhook
      summary: Provider webhook edge (Linear-Signature / Jira shared-secret HMAC). No bearer; signature verified, replay window 60 s, dedupe by delivery id (idempotency scope ext:linear|ext:jira). Always 200 after durable enqueue.
      security: []
      x-rate-limit-cost: 0
      x-permission: none (signature)
      requestBody: { required: true, content: { application/json: { schema: { type: object } } } }
      responses: { '200': { description: accepted }, '401': { $ref: '#/components/responses/Problem' } }
  /issues/{id}/unlink-sync:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post:
      tags: [sync-connectors]
      operationId: unlinkSyncedIssue
      summary: Stop syncing one item (kind link becomes origin; Migrated label kept unless remove_label)
      x-permission: sync.unlink
      x-rate-limit-cost: 2
      requestBody: { required: false, content: { application/json: { schema: { type: object, properties: { remove_label: { type: boolean, default: false } } } } } }
      responses: { '200': { description: ok }, '404': { $ref: '#/components/responses/Problem' } }
  /exports:
    get:
      tags: [exports]
      operationId: listExports
      summary: 'Own exports; holders of export.workspace see all'
      x-permission: export.view
      x-rate-limit-cost: 1
      parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' }, { name: kind, in: query, schema: { $ref: '#/components/schemas/ExportKind' } }, { name: status, in: query, schema: { type: string, enum: [queued, running, succeeded, failed, expired, canceled] } } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ExportPage' } } } } }
    post:
      tags: [exports]
      operationId: createExport
      summary: Request an export. kind=workspace needs export.workspace (+ entitlement export_full); view needs export.view in the team scope; linear_csv/jira_csv need export.compat; redact_customer_data=false needs export.customer_data; include_internal_comments needs issue.comment.internal.read.
      x-permission: export.view
      x-permission-extra: [ export.workspace, export.compat, export.customer_data ]
      x-entitlement: export
      x-rate-limit-cost: 50
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ExportCreate' } } } }
      responses:
        '202': { description: queued, content: { application/json: { schema: { $ref: '#/components/schemas/ExportEnvelope' } } } }
        '402': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '422': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /exports/{id}:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get:
      tags: [exports]
      operationId: getExport
      summary: Status. With include=download_url returns a presigned URL (5 min, one per call), increments download_count and emits export_job.downloaded; needs export.download (own_only)
      x-permission: export.download
      x-rate-limit-cost: 1
      parameters: [ { name: include, in: query, schema: { type: string, enum: [download_url] } } ]
      responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ExportEnvelope' } } } }, '404': { $ref: '#/components/responses/Problem' }, '410': { $ref: '#/components/responses/Problem' } }
    delete: { tags: [exports], operationId: cancelOrExpireExport, summary: 'Cancel a queued or running export; or expire a finished file now', x-permission: export.download, x-rate-limit-cost: 2, responses: { '204': { description: done } } }
  /export-schedules:
    get: { tags: [export-schedules], operationId: listExportSchedules, x-permission: export.scheduled.manage, x-entitlement: scheduled_reports, x-rate-limit-cost: 1, parameters: [ { $ref: '#/components/parameters/First' }, { $ref: '#/components/parameters/After' } ], responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/SchedulePage' } } } } } }
    post: { tags: [export-schedules], operationId: createExportSchedule, x-permission: export.scheduled.manage, x-entitlement: scheduled_reports, x-rate-limit-cost: 2, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ScheduleIn' } } } }, responses: { '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/ExportSchedule' } } } }, '422': { $ref: '#/components/responses/Problem' } } }
  /export-schedules/{id}:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    get: { tags: [export-schedules], operationId: getExportSchedule, x-permission: export.scheduled.manage, x-rate-limit-cost: 1, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ExportSchedule' } } } } } }
    patch: { tags: [export-schedules], operationId: updateExportSchedule, x-permission: export.scheduled.manage, x-rate-limit-cost: 2, requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/SchedulePatch' } } } }, responses: { '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ExportSchedule' } } } }, '409': { $ref: '#/components/responses/Problem' } } }
    delete: { tags: [export-schedules], operationId: deleteExportSchedule, x-permission: export.scheduled.manage, x-rate-limit-cost: 2, responses: { '204': { description: deleted } } }
  /export-schedules/{id}/run:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    post: { tags: [export-schedules], operationId: runExportScheduleNow, x-permission: export.scheduled.manage, x-rate-limit-cost: 50, responses: { '202': { description: queued, content: { application/json: { schema: { $ref: '#/components/schemas/ExportEnvelope' } } } } } }
  /export-recipients:
    get: { tags: [export-schedules], operationId: listExportRecipients, x-permission: export.scheduled.manage, x-rate-limit-cost: 1, responses: { '200': { description: ok, content: { application/json: { schema: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ExportRecipient' } } } } } } } } }
    post: { tags: [export-schedules], operationId: addExportRecipient, x-permission: export.scheduled.manage, x-rate-limit-cost: 2, requestBody: { required: true, content: { application/json: { schema: { type: object, required: [kind, value], properties: { kind: { type: string, enum: [email, domain, s3_bucket] }, value: { type: string, maxLength: 255 } } } } } }, responses: { '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/ExportRecipient' } } } }, '409': { $ref: '#/components/responses/Problem' } } }
  /export-recipients/{id}:
    parameters: [ { $ref: '#/components/parameters/Id' } ]
    delete: { tags: [export-schedules], operationId: removeExportRecipient, summary: 'schedules whose destination no longer matches are paused', x-permission: export.scheduled.manage, x-rate-limit-cost: 2, responses: { '204': { description: removed } } }
components:
  securitySchemes: { bearer: { type: http, scheme: bearer } }
  parameters:
    Id: { name: id, in: path, required: true, schema: { type: string, format: uuid } }
    First: { name: first, in: query, schema: { type: integer, minimum: 1, maximum: 250, default: 50 } }
    After: { name: after, in: query, schema: { type: string } }
    IdempotencyKey: { name: Idempotency-Key, in: header, schema: { type: string, maxLength: 255 } }
  responses:
    Problem: { description: problem+json, content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
    ImportJob: { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ImportJobEnvelope' } } } }
    Connector: { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ConnectorEnvelope' } } } }
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string }
        code: { type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, internal] }
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields: { type: array, items: { type: object, properties: { path: { type: string }, message: { type: string }, code: { type: string } } } }
        extensions: { type: object, additionalProperties: true }
    PageInfo: { type: object, required: [has_next_page, end_cursor], properties: { has_next_page: { type: boolean }, has_previous_page: { type: boolean }, start_cursor: { type: [string, 'null'] }, end_cursor: { type: [string, 'null'] } } }
    ImportSource: { type: string, enum: [linear, jira_cloud, jira_file, github_issues, csv] }
    RefSource: { type: string, enum: [linear, jira, csv, github] }
    ImportStatus: { type: string, enum: [draft, connecting, scoping, mapping, dry_run_running, dry_run_done, queued, running, paused, completed, completed_with_errors, failed, canceled, rolling_back, rolled_back] }
    ImportPath: { type: string, enum: [private_fast, public_api] }
    ImportScope:
      type: object
      required: [v]
      properties:
        v: { const: 1 }
        teams: { type: array, maxItems: 200, items: { type: object, required: [source_key], properties: { source_key: { type: string }, source_id: { type: string }, draqen_team_id: { type: [string, 'null'], format: uuid }, create_team: { type: [object, 'null'], properties: { name: { type: string }, key: { type: string, pattern: '^[A-Z][A-Z0-9]{1,9}$' } } } } } }
        date_range: { type: object, properties: { from: { type: [string, 'null'], format: date }, to: { type: [string, 'null'], format: date } } }
        open_only: { type: boolean }
        include_archived: { type: boolean }
        jql: { type: [string, 'null'], maxLength: 2000, description: 'jira_cloud only; ANDed with project scope' }
        repos: { type: array, items: { type: string, pattern: '^[\w.-]+/[\w.-]+$' }, description: 'github_issues' }
    ImportMapping: { type: object, required: [v], additionalProperties: true, description: 'schema 06 10.1.1 plus keys security_levels, relations, csv (section 8.7)', properties: { v: { const: 1 } } }
    ImportOptions: { type: object, additionalProperties: true, description: 'keys in section 3.2 R-F21-4', properties: { v: { const: 1 } } }
    ImportJob:
      type: object
      required: [id, name, source, status, path, is_dry_run, is_incremental, bypass_gates, version, created_at]
      properties:
        id: { type: string, format: uuid }
        name: { type: string }
        source: { $ref: '#/components/schemas/ImportSource' }
        status: { $ref: '#/components/schemas/ImportStatus' }
        is_dry_run: { type: boolean }
        dry_run_of_id: { type: [string, 'null'], format: uuid }
        is_incremental: { type: boolean }
        previous_job_id: { type: [string, 'null'], format: uuid }
        path: { $ref: '#/components/schemas/ImportPath' }
        bypass_gates: { type: boolean }
        include_attachments: { type: boolean }
        apply_migrated_label: { type: boolean }
        integration_id: { type: [string, 'null'], format: uuid }
        source_file_id: { type: [string, 'null'], format: uuid }
        preset_id: { type: [string, 'null'], format: uuid }
        scope: { $ref: '#/components/schemas/ImportScope' }
        mapping: { $ref: '#/components/schemas/ImportMapping' }
        options: { $ref: '#/components/schemas/ImportOptions' }
        progress: { type: object, properties: { by_entity: { type: object, additionalProperties: { type: object, properties: { total: { type: integer }, done: { type: integer }, failed: { type: integer }, skipped: { type: integer } } } }, throughput_per_s: { type: number }, eta_s: { type: [integer, 'null'] }, rate_limited_until: { type: [string, 'null'], format: date-time } } }
        stats: { type: object, additionalProperties: true }
        high_watermark: { type: [string, 'null'], format: date-time }
        report_file_id: { type: [string, 'null'], format: uuid }
        started_by_id: { type: string, format: uuid }
        started_at: { type: [string, 'null'], format: date-time }
        finished_at: { type: [string, 'null'], format: date-time }
        error: { type: [string, 'null'] }
        version: { type: integer }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
    ImportJobEnvelope: { type: object, required: [success, import, last_sync_id], properties: { success: { type: boolean }, import: { $ref: '#/components/schemas/ImportJob' }, last_sync_id: { type: integer } } }
    ImportJobPage: { type: object, required: [nodes, page_info], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ImportJob' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    ImportJobCreate:
      type: object
      required: [name, source]
      properties:
        name: { type: string, minLength: 1, maxLength: 120 }
        source: { $ref: '#/components/schemas/ImportSource' }
        integration_id: { type: string, format: uuid }
        source_file_id: { type: string, format: uuid }
        preset_id: { type: string, format: uuid }
        scope: { $ref: '#/components/schemas/ImportScope' }
        mapping: { $ref: '#/components/schemas/ImportMapping' }
        options: { $ref: '#/components/schemas/ImportOptions' }
        path: { $ref: '#/components/schemas/ImportPath' }
        include_attachments: { type: boolean, default: true }
        apply_migrated_label: { type: boolean, default: true }
    ImportJobPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: { type: integer }
        name: { type: string, maxLength: 120 }
        integration_id: { type: string, format: uuid }
        source_file_id: { type: string, format: uuid }
        preset_id: { type: [string, 'null'], format: uuid }
        scope: { $ref: '#/components/schemas/ImportScope' }
        mapping: { $ref: '#/components/schemas/ImportMapping' }
        options: { $ref: '#/components/schemas/ImportOptions' }
        path: { $ref: '#/components/schemas/ImportPath' }
        bypass_gates: { type: boolean }
        include_attachments: { type: boolean }
        apply_migrated_label: { type: boolean }
    ConnectRequest:
      type: object
      properties:
        method: { type: string, enum: [api_key, oauth, token, file, existing_integration] }
        api_key: { type: string, writeOnly: true, maxLength: 512 }
        base_url: { type: string, format: uri, description: 'jira_cloud: https://<site>.atlassian.net' }
        email: { type: string, format: email, description: 'jira basic auth' }
        integration_id: { type: string, format: uuid }
        file_id: { type: string, format: uuid }
        oauth_code: { type: string, writeOnly: true }
    ConnectResult: { type: object, required: [ok], properties: { ok: { type: boolean }, account: { type: string }, instance: { type: string }, scopes: { type: array, items: { type: string } }, warnings: { type: array, items: { type: string } }, writable_scopes_detected: { type: boolean, description: 'UI recommends read-only' }, counts_estimate: { type: object, additionalProperties: { type: integer } } } }
    CatalogPage: { type: object, required: [nodes, page_info], properties: { kind: { type: string }, nodes: { type: array, items: { type: object, additionalProperties: true } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    MappingPlan:
      type: object
      required: [mapping, unmapped, stats]
      properties:
        mapping: { $ref: '#/components/schemas/ImportMapping' }
        unmapped: { type: array, items: { type: object, required: [kind, source_value, count], properties: { kind: { type: string, enum: [user, status, priority, issue_type, label, custom_field, component, version, security_level, team] }, source_value: { type: string }, count: { type: integer }, suggestion: { type: object, additionalProperties: true }, confidence: { type: string, enum: [exact, email, name, category, none] } } } }
        stats: { type: object, additionalProperties: { type: integer } }
    RunRequest:
      type: object
      required: [expected_version]
      properties:
        expected_version: { type: integer }
        path: { $ref: '#/components/schemas/ImportPath' }
        bypass_gates: { type: boolean, default: false }
        confirm_bypass: { type: boolean, description: 'must be true when bypass_gates is true; UI shows the audit warning' }
        rate_limit_rps: { type: number, minimum: 0.1, maximum: 50 }
    RollbackImpact: { type: object, required: [impact_token, to_delete_count, blocked_edited_count, by_entity], properties: { impact_token: { type: string }, expires_at: { type: string, format: date-time }, to_delete_count: { type: integer }, blocked_edited_count: { type: integer }, unclaimed_placeholders: { type: integer }, claimed_placeholders_kept: { type: integer }, labels_in_use_kept: { type: integer }, by_entity: { type: object, additionalProperties: { type: integer } }, blocked_sample: { type: array, maxItems: 50, items: { type: object, properties: { entity_type: { type: string }, identifier: { type: string }, reason: { type: string, enum: [version_changed, has_foreign_children, has_foreign_comments, referenced_elsewhere] } } } } } }
    RollbackRequest: { type: object, required: [impact_token, confirm_name], properties: { impact_token: { type: string }, confirm_name: { type: string, description: 'must equal the job name' }, force: { type: boolean, default: false } } }
    ImportError: { type: object, properties: { id: { type: string, format: uuid }, phase: { type: string }, severity: { type: string }, entity_type: { type: string }, source_ref: { type: [string, 'null'] }, code: { type: string }, message: { type: string }, details: { type: [object, 'null'], additionalProperties: true }, status: { type: string }, retry_count: { type: integer }, created_at: { type: string, format: date-time } } }
    ImportErrorPage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ImportError' } }, groups: { type: array, items: { type: object, properties: { code: { type: string }, count: { type: integer } } } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    PlaceholderPage: { type: object, properties: { nodes: { type: array, items: { type: object, properties: { user_id: { type: string, format: uuid }, source: { type: string }, source_user_id: { type: string }, display_name: { type: string }, email: { type: [string, 'null'] }, claimed_at: { type: [string, 'null'], format: date-time }, issues_count: { type: integer } } } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    MappingPresetIn: { type: object, required: [name, source, mapping], properties: { name: { type: string, maxLength: 80 }, source: { $ref: '#/components/schemas/ImportSource' }, mapping: { $ref: '#/components/schemas/ImportMapping' } } }
    MappingPreset: { allOf: [ { $ref: '#/components/schemas/MappingPresetIn' }, { type: object, properties: { id: { type: string, format: uuid }, last_used_at: { type: [string, 'null'], format: date-time }, created_by_id: { type: string, format: uuid }, created_at: { type: string, format: date-time } } } ] }
    ConnectorStatus: { type: string, enum: [draft, active, paused, error, disabled, unlinking] }
    ConflictPolicy: { type: string, enum: [last_writer_wins, source_wins, draqen_wins, manual] }
    Direction: { type: string, enum: [in, out, two_way] }
    ConnectorConfig: { type: object, required: [v], additionalProperties: true, description: 'schema 06 11.1.1', properties: { v: { const: 1 } } }
    Connector:
      type: object
      required: [id, name, system, direction, status, conflict_policy, poll_interval_s, version]
      properties:
        id: { type: string, format: uuid }
        name: { type: string }
        system: { type: string, enum: [linear, jira_cloud, jira_server] }
        integration_id: { type: string, format: uuid }
        direction: { $ref: '#/components/schemas/Direction' }
        status: { $ref: '#/components/schemas/ConnectorStatus' }
        conflict_policy: { $ref: '#/components/schemas/ConflictPolicy' }
        origin_tag: { type: string }
        config: { $ref: '#/components/schemas/ConnectorConfig' }
        poll_interval_s: { type: integer, minimum: 60 }
        lag_s: { type: [integer, 'null'] }
        error_count_24h: { type: integer }
        mapping_drift: { type: array, items: { type: object, properties: { kind: { type: string }, side: { type: string }, ref: { type: string } } } }
        last_event_at: { type: [string, 'null'], format: date-time }
        last_success_at: { type: [string, 'null'], format: date-time }
        initial_import_job_id: { type: [string, 'null'], format: uuid }
        version: { type: integer }
    ConnectorEnvelope: { type: object, properties: { success: { type: boolean }, connector: { $ref: '#/components/schemas/Connector' }, last_sync_id: { type: integer } } }
    ConnectorPage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/Connector' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    ConnectorCreate: { type: object, required: [name, system, integration_id, direction, config], properties: { name: { type: string, maxLength: 120 }, system: { type: string, enum: [linear, jira_cloud] }, integration_id: { type: string, format: uuid }, direction: { $ref: '#/components/schemas/Direction' }, conflict_policy: { $ref: '#/components/schemas/ConflictPolicy' }, config: { $ref: '#/components/schemas/ConnectorConfig' }, poll_interval_s: { type: integer, minimum: 60, default: 300 }, field_sets: { type: array, items: { $ref: '#/components/schemas/FieldSetIn' } } } }
    ConnectorPatch: { type: object, required: [expected_version], properties: { expected_version: { type: integer }, name: { type: string }, direction: { $ref: '#/components/schemas/Direction' }, conflict_policy: { $ref: '#/components/schemas/ConflictPolicy' }, config: { $ref: '#/components/schemas/ConnectorConfig' }, poll_interval_s: { type: integer, minimum: 60 } } }
    FieldSetIn: { type: object, required: [key, fields, direction], properties: { key: { type: string, enum: [status, assignee, priority, title_description, comments, labels], description: 'or custom:<field_key>' }, fields: { type: array, items: { type: string } }, direction: { type: string, enum: [in, out, two_way, 'off'] }, owner_side: { type: string, enum: [draqen, external, none], default: none }, conflict_policy: { oneOf: [ { $ref: '#/components/schemas/ConflictPolicy' }, { type: 'null' } ] }, value_map: { type: [object, 'null'], additionalProperties: true }, is_enabled: { type: boolean, default: true } } }
    FieldSet: { allOf: [ { $ref: '#/components/schemas/FieldSetIn' }, { type: object, properties: { id: { type: string, format: uuid } } } ] }
    SyncHealth:
      type: object
      required: [status, lag_s, queue_depth, errors_open, conflicts_pending]
      properties:
        status: { $ref: '#/components/schemas/ConnectorStatus' }
        lag_s: { type: [integer, 'null'], description: now minus newest unsynced external change }
        last_event_at: { type: [string, 'null'], format: date-time }
        last_success_at: { type: [string, 'null'], format: date-time }
        queue_depth: { type: integer }
        errors_open: { type: integer }
        errors_by_code: { type: object, additionalProperties: { type: integer } }
        conflicts_pending: { type: integer }
        throughput_1h: { type: object, properties: { in: { type: integer }, out: { type: integer }, noop: { type: integer } } }
        webhook: { type: object, properties: { registered: { type: boolean }, last_delivery_at: { type: [string, 'null'], format: date-time }, via_poll_fallback: { type: boolean } } }
        rate_limit: { type: object, properties: { remaining: { type: [integer, 'null'] }, reset_at: { type: [string, 'null'], format: date-time } } }
        mapping_drift: { type: array, items: { type: object, additionalProperties: true } }
        series: { type: array, description: 'lag samples last 24 h, 5-min buckets', items: { type: object, properties: { t: { type: string, format: date-time }, lag_s: { type: integer } } } }
    SyncError: { type: object, properties: { id: { type: string, format: uuid }, direction: { type: string }, entity_type: { type: string }, entity_id: { type: [string, 'null'], format: uuid }, external_id: { type: [string, 'null'] }, code: { type: string }, message: { type: string }, attempts: { type: integer }, next_retry_at: { type: [string, 'null'], format: date-time }, status: { type: string }, created_at: { type: string, format: date-time } } }
    SyncErrorPage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/SyncError' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    SyncConflict: { type: object, properties: { id: { type: string, format: uuid }, entity_id: { type: string, format: uuid }, identifier: { type: string }, external_id: { type: string }, field_key: { type: string }, draqen_value: {}, external_value: {}, draqen_updated_at: { type: string, format: date-time }, external_updated_at: { type: string, format: date-time }, policy_applied: { type: string }, status: { type: string }, resolved_by_id: { type: [string, 'null'], format: uuid }, resolved_at: { type: [string, 'null'], format: date-time } } }
    ConflictPage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/SyncConflict' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    ExportKind: { type: string, enum: [workspace, view, scheduled, linear_csv, jira_csv] }
    ExportOptions: { type: object, additionalProperties: false, properties: { v: { const: 1 }, columns: { type: array, maxItems: 100, items: { type: string } }, include_attachments: { type: boolean, default: false }, redact_customer_data: { type: boolean, default: true }, include_internal_comments: { type: boolean, default: false }, include_archived: { type: boolean, default: false }, include_comments: { type: boolean, default: false }, locale: { type: string }, timezone: { type: string } } }
    ExportCreate:
      type: object
      required: [kind, format]
      properties:
        kind: { $ref: '#/components/schemas/ExportKind' }
        format: { type: string, enum: [json, csv, xlsx, zip] }
        team_id: { type: [string, 'null'], format: uuid }
        source_view_id: { type: [string, 'null'], format: uuid }
        filter: { type: [object, 'null'], additionalProperties: true, description: 'filter AST (12 section 5); ignored for workspace' }
        options: { $ref: '#/components/schemas/ExportOptions' }
    ExportJob:
      type: object
      required: [id, kind, format, status, requested_by_id, created_at]
      properties:
        id: { type: string, format: uuid }
        kind: { $ref: '#/components/schemas/ExportKind' }
        format: { type: string }
        status: { type: string, enum: [queued, running, succeeded, failed, expired, canceled] }
        requested_by_id: { type: string, format: uuid }
        team_id: { type: [string, 'null'], format: uuid }
        source_view_id: { type: [string, 'null'], format: uuid }
        options: { $ref: '#/components/schemas/ExportOptions' }
        progress: { type: object, properties: { done: { type: integer }, total: { type: [integer, 'null'] }, phase: { type: string } } }
        size_bytes: { type: [integer, 'null'] }
        row_count: { type: [integer, 'null'] }
        restricted_rows_excluded: { type: [integer, 'null'] }
        sha256: { type: [string, 'null'], description: hex }
        expires_at: { type: [string, 'null'], format: date-time }
        download_count: { type: integer }
        download_url: { type: [string, 'null'], format: uri }
        error: { type: [string, 'null'] }
        created_at: { type: string, format: date-time }
        finished_at: { type: [string, 'null'], format: date-time }
    ExportEnvelope: { type: object, properties: { success: { type: boolean }, export: { $ref: '#/components/schemas/ExportJob' }, last_sync_id: { type: integer } } }
    ExportPage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ExportJob' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    ScheduleIn: { type: object, required: [name, format, frequency, delivery, destination], properties: { name: { type: string, maxLength: 120 }, source_view_id: { type: [string, 'null'], format: uuid }, filter: { type: [object, 'null'], additionalProperties: true }, format: { type: string, enum: [csv, json, xlsx] }, options: { $ref: '#/components/schemas/ExportOptions' }, frequency: { type: string, enum: [daily, weekly, monthly, cron] }, cron: { type: [string, 'null'], maxLength: 100, description: 'min interval 1 hour' }, timezone: { type: string, default: UTC }, delivery: { type: string, enum: [s3, email] }, destination: { type: object, additionalProperties: true, description: '{v:1, s3:{bucket,prefix}} or {v:1, emails:[...]} each matching export_allowed_recipients' }, is_enabled: { type: boolean, default: true } } }
    SchedulePatch: { allOf: [ { $ref: '#/components/schemas/ScheduleIn' }, { type: object, required: [expected_version] , properties: { expected_version: { type: integer } } } ] }
    ExportSchedule: { allOf: [ { $ref: '#/components/schemas/ScheduleIn' }, { type: object, properties: { id: { type: string, format: uuid }, owner_id: { type: string, format: uuid }, next_run_at: { type: [string, 'null'], format: date-time }, last_run_at: { type: [string, 'null'], format: date-time }, last_status: { type: [string, 'null'] }, consecutive_failures: { type: integer }, version: { type: integer } } } ] }
    SchedulePage: { type: object, properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ExportSchedule' } }, page_info: { $ref: '#/components/schemas/PageInfo' } } }
    ExportRecipient: { type: object, properties: { id: { type: string, format: uuid }, kind: { type: string }, value: { type: string }, created_by_id: { type: string, format: uuid }, created_at: { type: string, format: date-time } } }
```
Realtime: job progress is delivered on the SSE `job` channel (`import_job.progress`, `export_job.*`) per 12 section 10; `GET /v1/imports/{id}` is the polling fallback (serverless mode `GET /v1/events/poll`).

---

## 5. Events, notifications, webhooks, realtime

All names exist in `catalogs/events.md` 3.20-3.21 or addenda 06 / F22 unless marked **NEW** (one row in `catalogs/addenda/F21-events.md`). Format of the "Payload delta" column: only what F21 adds or constrains.

### 5.1 Emitted
| Event | Emitted by | Payload delta / constraint | Notes |
|---|---|---|---|
| `import_job.created` | `POST /v1/imports` when moved to `queued` (run) and for dry run | `path`, `dry_run`, `incremental_of_job_id`, `scope`, `mapping_preset_id`, `created_by`; audit row carries `bypass_gates` | AU. Emitted at run/dry-run start (not at draft creation; drafts are silent) |
| `import_job.started`, `.progress`, `.paused`, `.resumed`, `.dry_run_completed`, `.completed`, `.failed`, `.canceled`, `.rollback_started`, `.rollback_completed` | engine | `.progress` throttled to 1 per 2 s, SSE `job` channel only, not outbox; `.completed` payload `counts{created,updated,skipped,failed}`, `bypass_gates`, `migrated_label_applied`; `.rollback_started` `to_delete_count`, `blocked_edited_count`, `forced` | `system_notice` to `started_by` on dry-run done, completed, failed, rollback done |
| `import_mapping_preset.saved`, `.deleted` | presets API | | |
| `gate.bypassed` | engine before the first chunk of a `bypass_gates` job | `job_id`, `gate_ids` (all gates active on the target teams), `issue_count` (estimate; final count in `.completed`) | AU AN. Emitted once per job and again at completion with the final count (IK `gate.bypassed:{job_id}:{phase}`) |
| `member.placeholder_created`, `member.placeholder_claimed` | identity (via `CreatePlaceholder`, claim job) | `job_id`, `external_id` | not seats |
| `issue.created`, `comment.created`, `issue.updated`, `attachment.created`, `issue.label_added`... | `BulkWriter` / public API | envelope `origin {type:'import'|'sync', ref_id}`, `suppress` per job (default private: `["notifications","rules","sla","webhooks"]`; public: none, but see RULE-10); `actor_type='import'` or `'sync'` | ordinary entity events (06 s10.1) |
| `sync_connector.created|updated|paused|resumed|disabled|deleted` | connector API | `.created` payload `field_sets[].owner enum(draqen,source,both)`: F21 maps `owner_side` `draqen->draqen`, `external->source`, `none->both` | AU |
| `sync_event.received` | inbound edge / poll | `received_via`, `delivery_id` | store `sync_log` 30 d, no audit |
| `sync_item.synced` | `Syncer` per item | `direction`, `fields`, `result` | AN, `sync_log` |
| `sync_item.unlinked` | unlink API, disable job | | AU |
| `sync_conflict.detected`, `.resolved` | conflict engine | `resolution enum(local,remote,queued)` | `system_notice` to connector owner when queued |
| `sync_error.queued`, `.retried`, `.skipped` | error queue | | |
| `sync_connector.lag_alert`, `sync_connector.drift_detected` | `tick-sync` | threshold default 15 min lag | `system_notice` to owner |
| `export_job.requested|started|completed|failed|downloaded|expired` | exporter | `.requested` AU for `workspace`; `.downloaded` carries `ip_hash` | `system_notice` on completed/failed |
| `export_schedule.created|updated|deleted`, `export_recipient.added|removed` | schedule API | | AU |
| `security.override_used` | exporter / importer when SecurityOverride rows are written or read | per S1 rule 5 (exports by override holders; importer in private path is `system`, not audited per row) | existing |

Consumed: `issue.*`, `comment.created|updated|deleted`, `issue.deleted`, rollups of entities with `external_refs` (queue `events-sync`) by `sync-out`; `member.placeholder_claimed` is read by the importer report only; `retention.purge_completed` (F22) ignored.

### 5.2 New events
One addendum row only: `sync_connector.reauth_required` (admin must reconnect after `auth` errors), `system_notice` to owner. Everything else is reused. See `catalogs/addenda/F21-events.md`.

### 5.3 Webhooks (outbound)
`webhook` resource types: items created by an import have `suppress: ["webhooks"]` on the private path (no flood). On the public path webhooks fire normally. A rollback emits no per-issue `issue.deleted` webhooks (private purge). Synced items fire normal webhooks (the loop guard only blocks echo to the **same** connector). `import_job.*`, `sync_connector.*`, `export_job.*` are admin-only models (`Job`, `SyncConnector` per events.md 8).

### 5.4 Realtime
SSE channel `job:<id>` and `ws` (admins): `import_job.*`, `export_job.*`, `sync_connector.*`. UI invalidates `import_jobs`, `sync_connectors`, `export_jobs` store entities on those events. `import_job.progress` payload: `{entity, done, total, rate}` plus engine adds `eta_s`, `rate_limited_until` (extension, not in catalogue payload; ignored by consumers that follow the catalogue).

---

## 6. Permissions and visibility

### 6.1 Atoms (all exist; no new atom)
| Atom | Used for | Scope | Audit |
|---|---|---|---|
| `import.create` | create, edit draft, dry-run, run, pause, resume, cancel, retry/skip errors, rerun, presets | workspace (team scope: the importer may only map into teams where the actor holds the atom at team scope; wizard filters targets) | security |
| `import.read` | history, logs, errors, report, placeholders list | workspace | none |
| `import.rollback` | rollback preview and execute | workspace | security |
| `import.bypass_gates` | `bypass_gates=true`; also `force` rollback | workspace | security |
| `sync.connector.read` / `.manage` | view, create/edit/pause/disable, field sets, errors | workspace, team | none / security |
| `sync.conflict.resolve` | resolve queue (also Developer lead) | workspace, team | log |
| `sync.unlink` | unlink item (also Developer lead) | workspace, team | log |
| `export.view` | view export in team scope; list own exports | workspace, team | log |
| `export.workspace` | full export (entitlement `export_full`) | workspace | security |
| `export.compat` | Linear/Jira CSV | workspace | log |
| `export.scheduled.manage` | schedules, recipients | workspace, team | security |
| `export.customer_data` | `redact_customer_data=false` | workspace, customer | security |
| `export.download` | Download a finished export file; condition `own_only` = the requester only. Holders of `export.workspace` may list all exports but not download others' files (D-F21-9) | workspace | log |
| `security.level.assign`, `security.level.manage`, `security.level.override` | importer/sync writing/creating levels and reading restricted rows; the importer's `run_as` is the job starter | | existing |
| `issue.comment.internal.read` | `include_internal_comments` in exports | | |
| `member.merge` | merging an emailless placeholder | | |

Default grants (catalogue): `import.*` and `sync.*`: Owner, Admin (`sync.conflict.resolve`, `sync.unlink` also Developer lead); `export.view`: Owner, Admin, Developer lead, Product manager, Support lead; `export.workspace`, `export.compat`, `export.scheduled.manage`, `export.customer_data`: Owner, Admin. `export.download`: all internal roles `own_only`.
Plan entitlements (06 section 25 matrix, columns Free/Pro/Plus/Enterprise/Internal): `import` (all plans), `export` (all plans), `export_full` (Enterprise and Internal only), `scheduled_reports` (Plus+), `sync_connectors` (Plus+), `security_levels` (Plus+), `export.max_bytes` (Free 1 GiB, Pro 5 GiB, Plus 5 GiB, Enterprise 50 GiB).

### 6.2 Visibility and member types
- Imports and sync run as `app.actor_type = import|sync` with `app.user_id = run_as = import_jobs.started_by_id` (or connector `created_by_id`, falling back to the first Admin if that user is suspended; RULE-23). They set `app.security_override='on'` (02 s3.28 defence in depth), write restricted issues only into the mapped S1 level (RULE-22), and never read through the visibility predicate.
- Customers and guests never reach any F21 endpoint (403). Only internal member types hold the atoms (catalogue).
- Imports run the private path as role `draqen_bulk_import` (DEC-1). `import_bypass_grants` and `import_bypass_grant_teams` are in migration 0015 (`data-model/06` 22); `import_created_entities.before` and `sync_errors.payload` are in the erasure registry (`data-model/06` 14.5). Exports of kind `view` always apply the **requester's** visibility predicate (`authz.Plan(actor,'issue.read')` + customer layer + S1 L1b). Scheduled and emailed exports always exclude restricted rows (RULE-48). Workspace exports run as the requester and are labelled partial; the file contains restricted issues only for holders of `security.level.override`; the excluded count in `restricted_rows_excluded` is always shown to the exporter.
- Customer data redaction (default on): see 7 RULE-47.
- Webhook-in edge (`/sync-connectors/{id}/inbound`) is unauthenticated by bearer but signature-gated, tenant resolved from the connector id; unknown/invalid -> 401 with no body detail; rate-limited per connector (600/min).
- Audit level: import create/run/rollback and `bypass_gates` = security; workspace export, `export.customer_data`, recipients = security; downloads = log with IP hash; view exports = log; sync connector create/update = security; item syncs = none (log store `sync_log`, 30 d).

---

## 7. Business rules and edge cases

Numbered, testable. i18n keys in backticks (message catalogue `admin_data.*`).

### 7.1 Import engine
- **RULE-1 Gating.** Every import endpoint checks entitlement `import` then the atom; `bypass_gates=true` additionally needs path `private_fast`, `confirm_bypass=true`, `import.bypass_gates` **and** a valid import bypass grant (section 17; D-F21-15): otherwise 422 `bypass_requires_grant` (403 `forbidden` when the atom is missing). `import.bypass_gates` absent -> `admin_data.import.err.bypass_forbidden`.
- **RULE-2 State machine.** Edits (`PATCH`) only in `draft, connecting, scoping, mapping, dry_run_done` (409 `import_state` otherwise). Transitions: `draft->connecting->scoping->mapping->(dry_run_running->dry_run_done)?->queued->running<->paused->{completed|completed_with_errors|failed|canceled}`; `{completed, completed_with_errors, failed, canceled}->rolling_back->rolled_back`. `PATCH` uses `expected_version`; stale -> 409 `conflict` with current job.
- **RULE-3 Credentials.** Source credentials live only in `integrations` (`config_enc`), never in `import_jobs`, logs, `import_errors.details`, reports or CLI history. `connect` response never echoes secrets. UI recommends read-only scopes; if the token can write, `writable_scopes_detected=true` shows a warning (`admin_data.import.warn.writable_token`), not an error.
- **RULE-4 Source untouched.** Adapters issue only reads: Linear GraphQL `query` operations (a lint test rejects the string `mutation`), Jira/GitHub `GET` (HTTP method allow-list in the adapter HTTP client: `GET`, `HEAD` only; Jira `POST /search/jql` is the only POST and is allow-listed by path). Taken from the scripts: "Jira is READ-ONLY" (`linear-import.mjs`).
- **RULE-5 Path.** Default `private_fast` for jobs with an estimated total > 2,000 items or any file source; `public_api` default when the actor lacks `import.bypass_gates` or the source count <= 2,000 and gates are enabled on the target team (so the admin sees gate failures). The wizard shows the default and why. `bypass_gates` defaults to false even on the private path: gates are then evaluated in check mode and failures are handled by `gate_policy` (RULE-14); with `true` (only under a grant, section 17) gates are skipped entirely and `gate.bypassed` is emitted with the `grant_id`. (Decisions D-F21-1, D-F21-15.)
- **RULE-6 Dry run writes nothing.** Dry run uses `NullSink`: no issues, comments, files, labels, custom fields, placeholders, `external_refs`, `import_created_entities`; no outbox rows except `import_job.*`; source blobs are not downloaded (metadata only, sizes from the source). It produces `import_errors` (phase `dry_run`), `report_file_id` (the only file written, purpose `import`), counts per entity, "would create" lists for `create:true` mapping entries, and the first N rendered payloads. A test asserts zero row-count delta in every tenant table except `import_jobs`, `import_errors`, `files`, `jobs`, `outbox` (import events only).
- **RULE-7 Origin and label.** Every entity written by an import gets `origin='imported'`, `origin_source` (`linear|jira|csv|github`), `import_job_id`, `imported_at=now()`, `created_by_type='import'`, `channel='import'`, comments `source='import'`, and a `kind='origin'` `external_refs` row. Issues also get label `Migrated` (system label `migrated`) when `apply_migrated_label` and the label is not archived (archived label = off switch, 02 s3.9); label assignment row `created_by_type='import'`; the label is created by `labels.EnsureSystem` if missing. Native issues never receive it. Sync-linked issues keep `origin='synced'` and the label while a `kind='link'` ref exists (unlink keeps the label unless `remove_label`).
- **RULE-8 Idempotency.** Identity is `(workspace_id, source, entity_type, external_id)`, `external_id` = the source's immutable id (Jira issue `id`, not key; Linear uuid; GitHub numeric id; CSV id column or `sha256(file_sha256 || ':' || row_number)`). Keys can change (Jira moves, renamed Linear teams): `external_key` is updated on re-run. Running the same job twice, resuming after a crash, or re-running on the same source never creates duplicates (unique index + `ON CONFLICT`).
- **RULE-9 Chunks and checkpoints.** One job message = one chunk <= 250 issues (+ their comments, relations of this chunk, worklogs, attachments rows) = one DB transaction on the private path. The checkpoint (`import_jobs.checkpoint`: per-entity cursors, `pass`, `chunk_seq`, `last_external_id`) is updated **in the same transaction**; blob uploads happen **before** the transaction and are keyed by `(job, blob external id)` so a retried chunk reuses uploaded files (`files` rows tagged `import:<job>:<external_id>` in `files.name`/`source`, looked up before re-upload). A crash between upload and commit leaves orphan files that the 24 h orphan job removes.
- **RULE-10 Order and notifications.** Passes: P0 catalog (users, labels, components, versions, custom fields, projects, milestones, cycles), P1 issues ascending by source `created_at` (so numbers follow history), each with comments, attachments, worklogs, subscribers; P2 parent links; P3 relations; P4 finalisers (counters, rollups, search/embedding backfill jobs, report). Notification noise is prevented by `suppress` (private) and on the **public** path by the request header `Draqen-Import-Job: <job_id>` which the API honours **only** for the service credential minted for that job (8.7), while the job is `running`, the path is `public_api`, the issuer matches and the target teams are in the job scope (R3B-I1; any other use is 403 `forbidden`), and which sets the request's `suppress` to `["notifications","sla"]` and permits `created_at` overrides. Lesson from the script: assign and subscribe **after** comments so comment activity does not notify (`linear-import.mjs` step 3); the engine writes assignees/subscribers in the same tx but with suppressed notifications, and on the public path performs the assignee PATCH last.
- **RULE-11 Users.** Match order per source person: (1) `mapping.users.overrides`; (2) exact case-insensitive email via `FindMembersByEmail`; (3) only when `accept_name_matches=true`: unique normalised display-name token-subset match (algorithm from `buildUserMatcher`: tokens a-z0-9, >= 2 tokens, all tokens of one side contained in the other, exactly one candidate; ambiguous = no match); (4) `mapping.users.unmapped`: `placeholder` (default), `unassigned` (drop person, keep a text mention), `fail`. Name matches are **suggested** with confidence `name` in the mapping UI and never auto-applied silently (the script auto-applied them; we do not). Bot/app accounts (Jira `accountType='app'`, Linear OAuth app users, emails matching `oauthapp|integration|noreply`) are never placeholders: attributed to actor `import` with the source name in text. Deleted/anonymised accounts ("Former user" in the Jira data we saw) share **one** placeholder per source per distinct source id; when no id exists they map to a single `Former user (<source>)` placeholder. Jira hides emails of many users; the user directory merges every occurrence of an account across assignee/reporter/creator/watchers/comment authors/custom user fields (script `walk()`), because email appears on only some occurrences.
- **RULE-12 Placeholders.** Created through `identity.CreatePlaceholder`; `users.status='placeholder'`, no credentials, `workspace_members.status='placeholder'`, never a seat until claimed and `active`. Claim by verified email match at first login (01 hook) runs `import.placeholder_claim` (reassign assignee/reporter/comment authorship/subscribers). Emailless placeholders are merged by an admin with `member.merge`. Placeholder count is shown in the wizard (`admin_data.import.placeholders_n`).
- **RULE-13 Statuses.** Mapping value kinds: `{status_id}` explicit, `{category_fallback: "<category>"}` default status of that category in the target team (the workflow's `default` for the category), or `create:true` (create status in category; needs 03 draft/publish permission, otherwise error at plan time). Source category tables: Linear `state.type` (identical to Draqen categories: `triage, backlog, unstarted, started, completed, canceled`); Jira `statusCategory.key`: `new -> unstarted`, `indeterminate -> started`, `done -> completed` with refinement `canceled` when `resolution.name` is in `["Won't Do", "Won't Fix", "Duplicate", "Cannot Reproduce", "Declined", "Rejected"]` (list editable in mapping); GitHub: `open -> unstarted`, `closed + state_reason=completed -> completed`, `closed + not_planned -> canceled`, `closed + duplicate -> canceled` and a `duplicate` relation if resolvable; CSV: explicit column mapping. A source status with no mapping and no category fallback is a **plan-time blocker** (`mapping_incomplete`), not a mid-run failure (the script threw `no status mapping for Jira status X` per issue mid-run).
- **RULE-14 Gate evaluation on import.** Statuses are applied by direct set on creation (not via transition), so workflow transition rules do not apply; gates attached to the target status are what `bypass_gates` skips, and only under a grant (section 17). Without bypass, check-mode gate failures are reported as `import_errors.code='gate_conflict'` severity `warning` with the missing fields, the item is still created in the mapped status only if `gate_policy='allow_with_warning'` (default for private path) else created in the category-default status (`gate_policy='downgrade_status'`) else skipped (`skip`). Public path: a `gate_failed` 422 is an item error (`gate_conflict`), retried never automatically; the admin can re-run with a different policy.
- **RULE-15 Rich text.** Jira ADF and Linear/GitHub markdown -> Draqen doc JSON through markdown (ADR-007). Node coverage and degradation in 8.4. Unknown nodes degrade to their text content and add warning `unsupported_node` (count per node type in the report). Description over `truncate_description_at` (default 200,000 chars) is cut at a paragraph boundary with the footer `...truncated; full text attached` and the full text is attached as `<key>-full-description.md` (the script truncated at 60,000 with a pointer back to Jira; we keep the data). Tables become markdown tables -> table nodes; Jira panels become blockquotes with a bold type prefix; `mention` nodes become `@Name` text unless the person maps to a member (then a mention node, notifications suppressed).
- **RULE-16 Attachments and inline images.** `include_attachments` default true. Each blob: download with source credentials -> `files.PutStream` (scan pipeline applies) -> `attachments` row (+ `file_id` node in rich text for inline media). Limits: skip empty files (`empty_file`), skip over `min(upload.max_bytes, options.max_file_bytes)` (`file_too_large`, plan limit shown in dry run), stop with `storage_limit` warning when `storage.bytes` would be exceeded (dry run computes the total; run refuses with 402 if the total does not fit). Inline media are matched by `media.attrs.id` first, then filename, then case-insensitive filename (the script matched only by filename; Jira media ids are the reliable key); unresolved media render `_[attachment name not migrated]_` plus `import_errors` row. All adapter and attachment fetches use the shared egress client (RULE-58). **Credentials are never forwarded across hosts**: the downloader follows redirects manually, sends source `Authorization` only to the first host and strips it on cross-host redirects (the scripts' `jiraDownload` did this; it is a security requirement). Linear upload URLs and GitHub `user-attachments` URLs are fetched with the source token; on 401/403 the blob is recorded as `file_unavailable` (private repo assets can expire). A link attachment (`attachments.kind='link'`) to the original item URL is always added (`Jira PROJ-1`, subtitle "Original ... ticket") exactly as the scripts did; it is what `imports/lookup` and "open in source" use.
- **RULE-17 Timestamps and actors.** `issues.created_at`, `comments.created_at`, `worklogs.started_at`, `completed_at`, `canceled_at`, `started_at` come from the source. `updated_at` is set to the source value on the private path and to `now()` on the public path. If the target rejects a timestamp (public path older than the workspace creation date or in the future, or a source value missing) the engine retries the item **without** the timestamps and flags `not_backdated` (script fallback `if /createdAt|completedAt/ ... lean`). `created_by_id` / `reporter_id` map by RULE-11; actor columns `created_by_type='import'`. `completed_at` for Done is `resolutiondate || updated` only when the status category is `completed` (script set it only for Done).
- **RULE-18 Numbers and old keys.** Numbers are allocated from `team_counters` in blocks of the chunk size in source creation order. The team counter row is **locked from the reservation to commit** and is reserved as late as the chunk allows (after the chunk is validated and gated; F04 RULE-1). Gaps are accepted (skipped and bisected items, rollback; numbers are never returned). When a chunk's work is long, the job pre-reserves **one block per (job, team) in its own short transaction** (preferred form). Lock order for a chunk: team counter first, `NextSyncID` last and once per chunk (`data-model/02` 3.1). `preserve_numbers=true` is allowed only when the target team has no issues, all source numbers are unique positive ints <= 2^31-1 and `counter` is set to max+1; otherwise 422. The source key (`ENG-123`, `PROJ-82263`) is always stored in `external_refs.external_key`; additionally an `old_key` alias row is written when `alias_source_keys` (default true) and the alias is not an existing Draqen key (`key_alias_conflict` warning otherwise), so `GET /v1/issues/PROJ-82263`, branch names and commit mentions keep resolving. Titles are not rewritten (teams that keep source keys in spreadsheets keep them inside `external_key` instead).
- **RULE-19 Relations.** Pass P3 after issues exist. Created from the source's **outward** side only to avoid duplicates (`issue_relations` unique triple). Type map: `blocks -> blocks` (blocker is `issue_id`), `is blocked by` -> blocks reversed, `duplicates|is duplicated by|Duplicate -> duplicate` (duplicate = `issue_id`; second duplicate of the same issue becomes `relates` with warning), everything else `relates`. If the other end is not imported yet (out of scope, later chunk of another team) the relation is parked in `checkpoint.pending_relations` and retried at the end of this job and on the next incremental run; unresolved pairs are listed in the report (`relation_target_missing`). Self links and cycles are rejected with `relation_rejected`.
- **RULE-20 Parents.** Pass P2 sets `parent_id` (Jira `parent`, legacy `Epic Link`/`customfield_Epic Link`, sub-task; Linear `parent`; GitHub sub-issues; CSV parent column). Depth > 9 is flattened to the nearest valid ancestor with `depth_exceeded`. Jira Epics become issues of an `Epic` type when mapped to a type with level > issue level, else children get the epic as a label `epic:<name>` (option) and a `relates` relation. **Batch 27 (ADR-015 R19, R20):** Jira Epics become Epic-type issues only when the target team has epics enabled (else the label fallback above); a parent in another team is imported detached with a `relates` relation and warning `parent_cross_team` (parent and child must share a team); Jira Plans initiatives and Linear initiatives map through F21-U44.
- **RULE-20a Initiative parents (Dec 2 2026, owner-approved multi-parent; ADR-015 13.7).** Pass P2 of an import with `planning.initiatives_enabled` also creates `initiative_relations` for every Linear initiative parent link: multiple parents are preserved, depth up to 5 is preserved, nothing is flattened (the batch 27 warning `sub_initiative_flattened` is withdrawn). Cycle or depth violations cannot occur in a valid source; if the source or the target already holds conflicting links the offending link is skipped with `initiative_link_skipped` (counted in the loss report). (Stage 1 review: the multi-parent hierarchy model is owner-approved (W1B7-O1) and the import of project-to-initiative links, with the warning `initiative_project_link_skipped`, is owner-approved (W1B7-O4, RULE-20b); the importer for sub-initiative parent links in this rule, including no flattening and the `initiative_link_skipped` conflict handling, is proposal W1B7-H7, Proposed / awaiting owner approval; no mapping is specified for initiative status, priority, labels, saved views or lead team: Missing specification.) The flag off keeps counting `skipped_unsupported`.
- **RULE-20b Project-initiative links (Dec 3 2026, owner-approved W1B7-Q1; the import behaviour is owner-approved Dec 3 2026, W1B7-O4).** A Linear project in several initiatives imports ALL its links into `initiative_projects` (the batch 27 first-link-only rule and the warning `multi_initiative` are withdrawn). Links are created in pass P2 after the initiatives and every `initiative_relations` row exist, through the same service as the API (`data-model/04` 5.16; one advisory lock per batch), in the source's order. Linear forbids a project under an initiative and its ancestor or descendant, so a valid source never conflicts; if the target already holds links that create that state, or the source is inconsistent, the offending link is skipped with warning `initiative_project_link_skipped` (counted in the loss report with the project and initiative source ids) and the other links of the project are kept. Re-running an import creates no duplicate (the unique pair is the idempotency anchor; an existing pair counts as `unchanged`). Jira Plans is unchanged: one initiative parent per item, so at most one project link. The flag off keeps counting `skipped_unsupported`.
- **RULE-21 Re-run and `on_existing`.** `is_incremental` jobs fetch `updated >= previous_job.high_watermark - 5 min` (overlap absorbs clock skew) or `options.since`; each item is compared by hash of its canonical JSON (`external_refs.last_synced_hash`) and skipped on equal hash. For existing entities: `skip` (never touch), `update_unedited` (default: update an issue only when `issues.version = import_created_entities.version_at_import` or `last_synced_version`; edited items keep their fields and only receive **new** comments/attachments, with warning `edited_in_draqen`), `overwrite` (admin explicit). New child entities of existing issues (new comments, attachments, worklogs) are always appended (idempotent through their own `external_refs`). Source deletions are not detected unless `reconcile_deleted=true` (lists source ids absent from a full scan and, only if confirmed in the report step, archives them).
- **RULE-21a Archived (cold) issues** (applies when F30 is scheduled). Import re-runs and sync writes to a stub are item errors `issue_archived` (409); workspace export includes stubs and frames per F30 RULE-16 (`export.include_archived` default true); rollback of a stubbed item is blocked with `blocked_archived`.
- **RULE-22 Jira security -> S1.** Section 8.8. Fail closed: unmapped source levels import into the quarantine level `imported_unmapped` (02 S-10); if the workspace has no `security_levels` entitlement the issue is **skipped** with `security_level_unsupported` (never imported unrestricted).
- **RULE-23 Run-as.** The job runs as `started_by_id`; if that user is deactivated mid-run the job pauses with error `run_as_unavailable` and offers "continue as <admin>" (a PATCH of `run_as`; audited).
- **RULE-24 Rollback.** Preview computes `to_delete_count`, `blocked_edited_count`, and returns `impact_token = HMAC(job_id, counts, expires 10 min)`. Execute requires the token, `confirm_name == job.name`, `import.rollback`. Blocking condition per entity (issue): `issues.version <> version_at_import` (scalar edits) **or** `issues.content_version <> content_version_at_import` (rich text edits, R2-O1) — "updated" rows are restored from `before` only when neither changed —, any child issue or comment or attachment **not** created by this job, any relation created by someone else, or being referenced as `parent` by non-job issues, or being linked from a native entity (`reason` code returned). Blocked items are never deleted unless `force=true` **and** `import.bypass_gates`; forced deletions are listed in the audit record. Archived (cold) issues: a stubbed item is blocked with `blocked_archived` (applies when F30 is scheduled). Rollback order: relations, attachments (files marked `deleted`, bytes purged by the 7-day file job), comments, worklogs, issues (leaves first), cycles/milestones/projects/versions/components/labels/custom fields created by the job and now unused (a created label still used elsewhere is **kept**, `labels_in_use_kept`), unclaimed placeholders (claimed ones stay), `external_refs`, `old_key` aliases written by the job. Entities with `op='linked'` are never deleted; `op='updated'` rows are restored from `before`. Rollback is itself resumable (chunks of 500, `jobs` kind `import.rollback`). After rollback `status='rolled_back'`; the job cannot be re-run, a new job can.
- **RULE-25 Pause, resume, cancel.** Pause is honoured at the next chunk boundary (<= 1 chunk, target < 10 s) and persists `paused_at`; the SQS/`jobs` message is acked and a resume re-enqueues from the checkpoint. Cancel stops after the current chunk, keeps created data, status `canceled`, rollback still possible.
- **RULE-26 Rate limiting.** One `Governor` per (job, source host). It honours: Linear `X-RateLimit-Requests-Remaining/Reset` and `X-RateLimit-Complexity-Remaining/Reset` (reset is epoch **ms**) and GraphQL error code `RATELIMITED`; Jira `Retry-After` (seconds) and 429/503; GitHub `x-ratelimit-remaining/reset` (epoch **s**), `Retry-After`, and secondary-limit 403/429. Behaviours learned from `design-linear-import.mjs`: minimum interval between calls (default 1.1 s for Linear API keys = under 3,000 req/h; configurable by `rate_limit_rps`), pause when remaining requests < 400 or remaining complexity < 150,000 until reset + 2 s, cap a single wait at 1 h. Jobs never fail for rate limiting: after 12 consecutive limited calls or 6 h of cumulative waiting the job moves to `paused` with `error='rate_limited'` and resumes on demand or automatically at `reset`. Progress shows `rate_limited_until`.
- **RULE-27 Retries.** Transient (network, 5xx, 429): 6 attempts, delay `2 s * n` capped (script behaviour), jitter 20%. Permanent (4xx validation, mapping): recorded in `import_errors`, the item is skipped, the job continues. `completed_with_errors` iff any `error`-severity row remains `open`. Retry/skip from the errors list re-queues only those items (`import.run_chunk` with an explicit id list).
- **RULE-28 Plan limits.** Checked at dry run and at run start (all from `entitlements.Limit`): `issues.max`, `storage.bytes` (sum of blob sizes), `teams.max` (teams to create), `custom_fields.max`, `upload.max_bytes`, `members.max` is not checked (placeholders are not seats). Exceeding refuses the run with 402 `entitlement_required` and `extensions.limit`.
- **RULE-29 Concurrency.** At most 2 import jobs `running` per workspace and 1 per `(workspace, integration)`; extra jobs wait in `queued` (FIFO). A workspace cannot start an import while `rolling_back` of a job with the same source and overlapping scope exists (409 `import_state`).
- **RULE-30 Tenant isolation.** Every query is workspace-scoped through RLS; the importer never accepts a workspace id from the payload; external ids are namespaced by `(workspace_id, source)`; blob storage keys include workspace id; the engine's tenant context is set per chunk.
- **RULE-31 Source files.** CSV/XML uploads use `files.purpose='import'`, scanned, max `import.max_file_bytes` (default 512 MiB), kept 30 days after job finish (retention target `import_source_files`, R-F21-10), because they contain PII; deletion earlier from the job page. Report zips and `mapping.csv` are kept 30 days too (R3B-R1) and are readable by override holders for restricted rows (RULE-48).
- **RULE-32 Presets.** A preset stores only `mapping` (no secrets, no workspace-specific uuids are rewritten: ids that no longer exist are reported as `preset_stale_reference` at apply time and dropped). Unique name per source (409).

### 7.2 Sync
- **RULE-33 Prerequisites.** Entitlement `sync_connectors` (Plus+); `integrations` row of type `linear|jira_cloud`, status `connected`; one active connector per `(integration, scope team)`; `system='jira_server'` is rejected at launch (422 `unsupported_source`).
- **RULE-34 Initial import.** On activate with `initial_import=true`, the connector enqueues an `import_jobs` row (source `linear|jira_cloud`, path `private_fast`, `origin='synced'` instead of `imported`, refs `kind='link'` with `connector_id`) and stores `initial_import_job_id`; inbound webhooks received during the import are queued (`sync_log`) and replayed after the initial pass using `external_updated_at` ordering. Linking existing Draqen items: optional "match by key in title / external url attachment" matcher (`link_existing`, default false) creates `link` refs for Draqen issues carrying an attachment to the external URL.
- **RULE-35 Loop prevention.** Four layers: (a) every connector write carries `origin_tag` (`sync:<system>:<short id>`) written to `issue_events.origin_tag` and `external_refs.sync_origin_tag`; the dispatcher drops events whose `origin_tag` equals the connector's tag (`events-sync` consumer); (b) after writing to the external system the connector stores the returned external `updated_at` in `external_refs.external_updated_at` and `last_synced_hash`; an inbound event whose `external_updated_at <= stored` **and** whose hash equals `last_synced_hash` is an echo (`result=noop`); (c) inbound events whose external actor is the integration's own account/app user are echoes of our writes (Linear `actor.id` = the API-key user; Jira `accountId` of the integration user) unless `config.loop.treat_own_actor_as_echo=false`; (d) per-entity echo window 120 s (`config.loop.echo_window_s`) after an outbound write during which identical field values are ignored. Chain depth guard: events with `origin.type='sync'` carry `chain_depth+1` and rules do not re-trigger sync (`suppress` contains `sync` for events produced by connector writes).
- **RULE-36 Field sets and ownership.** A field belongs to at most one enabled set (exclusion check on write; 422 `field_set_overlap`). Directions per set: `in`, `out`, `two_way`, `off`; connector `direction` is the ceiling (a `two_way` set under an `in` connector is rejected `direction_conflict`). `owner_side`: `draqen` = Draqen value wins on any conflict and inbound changes to the field are applied only when Draqen's value is unset; `external` = external wins; `none` = conflict policy decides. A set with `two_way` and `owner_side=none` and `conflict_policy=manual` is the safest default for status/assignee. Fields outside any enabled set are never written in either direction.
- **RULE-37 Conflict detection.** Per field, three values: `base` (the per-field hash at the last sync, `external_refs.field_hashes[field]`, request R-F21-11; `last_synced_hash` stays the whole-record hash for the cheap no-op check), `draqen` and `external`. If only one side differs from `base` -> propagate; if both differ and are equal -> noop; if both differ and are different -> conflict handled by policy: `last_writer_wins` (compare Draqen `issue_events.created_at` of the field's last change with `external_updated_at`; tie -> external, because the external timestamp has lower resolution), `source_wins` (= external wins), `draqen_wins`, `manual` (row in `sync_conflicts` `pending_review`, field frozen on both sides until resolved, other fields continue, issue shows a banner "sync conflict on <field>"). Resolution applies the chosen value on the losing side with `origin_tag`. A gate that blocks applying an external value to Draqen produces `gate_failed` conflict `code` in the queue (not a silent drop); the admin can resolve `external` only if `gate.override` is held (`sync.conflict.resolve` plus the gate rule).
- **RULE-38 Status mapping.** `value_map` maps external status ids to Draqen status ids (and back). Unmapped external status -> `sync_errors.code='mapping_missing'` (the event is not dropped; after the admin extends the map, **retry** applies it). A removed or renamed status on either side raises `mapping_drift` (`status_deleted`, `status_renamed`, `field_added`) from `tick-sync` comparing `Discover` snapshots hourly; real examples: in `linear-ready-status-revert.md` the status "Ready" was removed from the Linear workflows (identical to "Accepted into Sprint") and six issues were bulk-moved with a manual revert table; the same status names exist per team (`Development (Team A)` vs `Development (HBG)`, `Review -> Customer Review` in `linear-pending-moves-after-cycle-change.md`). So mapping keys are **status ids with names shown**, never names alone, and drift detection compares ids.
- **RULE-39 Outbound.** Outbound create/update/comment only for items in connector scope: team in `config.scope.teams`, type in `issue_types`, and when `outbound.only_when_label` is set, only issues with that label. Created external items get a backlink footer `Synced from Draqen <identifier> <url>`; the external `url` is stored in `external_refs.external_url`; Draqen issue shows an "External links" chip with system, key and status.
- **RULE-40 What never goes out.** Issues with `security_level_id` (S1) are never pushed unless the connector has `config.outbound.allow_restricted=true` set by someone holding `security.level.manage` (default false, audit); `internal` comments only when `outbound.comments_visibility='all'` (default `external` only); customer-hidden custom fields (field `visibility`) are excluded; attachments are in-only at launch. Inbound text from external is imported with its own visibility (`comments_visibility_default` = `external` for Jira customer comments, otherwise `internal`).
- **RULE-41 Inbound security.** Webhook secrets random 32 bytes stored in `integrations.config_enc`; Linear `Linear-Signature` HMAC-SHA256 hex of raw body and `webhookTimestamp` within 60 s; Jira webhook HMAC (`X-Hub-Signature` for admin webhooks) or the Atlassian Connect JWT when OAuth app is used; reject without signature; dedupe by delivery id (`idempotency_keys` scope `ext:linear|ext:jira`, 24 h) then by `(entity, external_updated_at)`.
- **RULE-42 Polling fallback.** `tick-sync` every 5 min (1 min when `inbound.polling_fallback`) selects connectors due; poll by `updated_at` ascending from `cursor.updated_after - 5 min`, page size 100, stops at the rate-limit budget (`limits.max_rps`, default 4), advances cursor only after the page is processed; webhook outage is detected when `last_webhook_id` has not advanced for 10 min while poll finds changes (`webhook.via_poll_fallback=true` in health).
- **RULE-43 Ordering.** Inbound events are processed per external entity serially (`group_key = sync:<connector>:<external_id>`); out-of-order older events (`external_updated_at < stored`) are discarded as `noop`; outbound pushes for one issue are serialised by `group_key issue:<id>` (events-sync queue).
- **RULE-44 Errors.** Each failed item goes to `sync_errors` with retry schedule 1 m, 5 m, 30 m, 2 h, 12 h then `dead`; `auth` errors set connector `status='error'`, integration `needs_reauth`, emit `sync_connector.reauth_required` once per 6 h and stop pushing (inbound events still buffer 24 h in `sync_log`, then are dropped with a visible gap warning); `rate_limited` honours the governor (no error row until 3 consecutive); `validation` goes straight to `open` for manual fix.
- **RULE-45 Deletes and archives.** External delete/archive: Draqen item is **unlinked**, kept, comment "Deleted in <system>" added (config `on_external_delete: unlink|archive|ignore`, default `unlink`). Draqen soft delete: external item untouched (config `on_draqen_delete: ignore|cancel_external`, default `ignore`). Restore re-links if the external item still exists.
- **RULE-46 Safe disable.** `disable` deregisters webhooks, stops outbound, then runs `sync.unlink_all` (chunked): `link -> origin` refs, `origin='synced'` becomes `imported` (history preserved), connector `status='disabled'`; `unlink_removes_label=true` removes the `Migrated` label from items. Items edited meanwhile keep their values. Deleting a connector requires `disabled`.

### 7.3 Export
- **RULE-47 Redaction.** Default `redact_customer_data=true`: columns/entities redacted in every format: customer organisation name, contact names and emails, requester email on tickets, customer-visible comments' author names (replaced by `Customer <n>` stable within the file), `customers`/`customer_contacts`/`customer_requests` tables omitted in workspace export, email addresses in comment bodies (regex mask `a***@domain`) only for kind `workspace` and scheduled. `redact_customer_data=false` needs `export.customer_data` (403 otherwise) and is audited. Internal user emails are not customer data (not redacted).
- **RULE-48 Visibility and S1.** All reads go through `authz.Plan` + S1 L1b (the leak matrix of S1 rows L19 and L20 is the contract); restricted rows excluded; **scheduled and emailed exports always exclude restricted rows**, whoever owns them; a view export runs as the requester and **always shows the requester the excluded count** (`restricted_rows_excluded` in the file header and the job result; shown only to the exporter, never on a shared surface, R3B-S5); a `workspace` export is labelled **partial** unless the requester holds `security.level.override`; override use emits `security.override_used`. Import reports, `mapping.csv` and `rollback-preview.blocked_sample` are readable by override holders for restricted rows; other `import.read` holders see counts only. Archived (cold) stubs: see RULE-21a. Comments: internal comments excluded unless `include_internal_comments` and `issue.comment.internal.read`; internal-only fields excluded by `field.<key>.view`.
- **RULE-49 Size caps and splitting.** Plan cap `export.max_bytes` per file. The builder streams and counts compressed bytes; exceeding the cap fails the job with `export_too_large` and the hint to narrow the filter, except kind `workspace`, which splits attachments into multiple zip parts (`attachments-001.zip`, each <= min(cap, 4 GiB)) and fails only when a single part cannot fit. XLSX is limited to 500,000 rows per workbook (`xlsx_row_limit`; Excel max is 1,048,576): the job fails with a suggestion to use CSV (no silent truncation). CSV/JSON are unlimited within the byte cap.
- **RULE-50 Format safety.** CSV: RFC 4180, UTF-8 with BOM only for XLSX-compat option `excel_bom=true` (default false), `\r\n` line endings, quote all fields containing `,` `"` CR LF; **CSV/XLSX formula injection**: a cell whose first character is `=`, `+`, `-`, `@`, TAB or CR is prefixed with `'` (and for XLSX written as an explicit string type); JSON numbers are numbers, ids are strings, timestamps ISO-8601 UTC; XLSX dates use the requested `timezone`.
- **RULE-51 Compat CSV.** `linear_csv` columns and `jira_csv` columns in 8.9; lossy mappings are documented in a trailing `# warnings` header file inside a zip when any warning exists (single-file CSV if none); the file never contains secrets. Statuses and priorities are exported as names; custom fields beyond the compat schema go to extra columns `Draqen: <field name>` (Jira-style files) or are dropped (Linear style) with a counted warning.
- **RULE-52 Limits.** 2 running exports per workspace, 10 `POST /v1/exports` per hour per workspace (`ratelimited` otherwise), schedule minimum interval 1 hour, max 20 schedules per workspace, max 200 recipients.
- **RULE-53 Lifetime.** Files expire 7 days after completion (`export_files` retention, fixed 7 d, not workspace-configurable), S3 object deleted by `export.expire_files`, status `expired`, `GET ...include=download_url` -> 410. Presigned URL lifetime 5 minutes, bound to the S3 object with `ResponseContentDisposition=attachment` and a generated filename `draqen-<kind>-<yyyymmdd>-<id8>.<ext>`; every download emits `export_job.downloaded` with `ip_hash = HMAC(workspace_salt, ip)`.
- **RULE-54 Scheduled.** Runs with the **owner's** current permissions; owner loses `export.view` or is suspended -> schedule paused (`last_status='owner_lost_permission'`) and the owner/admins notified; after 5 consecutive failures disabled. Destinations must match `export_allowed_recipients` at **create time and at every run** (a removed recipient pauses the schedule: `recipient_not_allowed`). Email delivery attaches files <= 10 MB, otherwise the schedule must use S3 (422 at save when the previous run exceeded 10 MB; at run time the job fails `too_large_for_email` and falls back to S3 only if an S3 destination is also configured). Internal-comment inclusion is disallowed for scheduled exports with email destinations to external domains. Scheduled and emailed exports exclude restricted rows always (RULE-48); scheduled dashboards follow the same rule (F23).
- **RULE-55 Workspace export content** (per-entity predicate: every entity file is produced by a query that applies the requester's predicate for that entity; documents, KB articles, views, members and rules are filtered by their own visibility; a file without a predicate is a defect, test per file). `manifest.json` (`{format_version:1, workspace, generated_at, counts, files[], redacted, restricted_rows_excluded}`), NDJSON files per entity (`issues.ndjson`, `comments.ndjson`, `teams.json`, `workflows.json`, `statuses.json`, `fields.json`, `labels.json`, `projects.ndjson`, `cycles.ndjson`, `milestones.ndjson`, `documents.ndjson` (JSON + markdown), `kb_articles.ndjson`, `worklogs.ndjson`, `relations.ndjson`, `members.json` (id, name, email, role, member_type, status), `rules.json`, `views.json`, `customers.ndjson` (omitted when redacted)), each rich text field as `{json, text, markdown}`, `external_refs` included per entity as `origin`; `attachments/<file_id>/<filename>` in zip parts with `files.ndjson` (sha256, size, mime, issue id). Never exported: credentials, `integrations.config_enc`, API key hashes, sessions, SAML keys, audit log (use F22 audit export), `issue_events` older than the issue (full history is included only with `options.include_history=true`, default false).
- **RULE-56 Accuracy.** `row_count` and per-file sha256 in the manifest; the builder runs a consistency pass: it reads inside one `REPEATABLE READ` read-only transaction (snapshot) for the entity phase so a workspace export is point-in-time consistent for the DB part; attachments are streamed from S3 after (listed in the manifest with the snapshot time).
- **RULE-57 External ids and archive searchability (D-F30-3, owner decision Nov 20).** (a) Every adapter returns **all** ids of the source item in `Item.Canon.external_ids[]` (`{source, id_kind, id, url?}`): Jira Cloud and Server: issue key (`key`) and numeric id (`number`), plus every key from the changelog `Key` field (moved issues) as extra `key` rows; Linear: identifier `ENG-45` (`key`) and uuid (`uuid`), plus previous identifiers after a team move; GitHub: `owner/repo#123` (`ref`) and the node id (`uuid`); GitLab (when an adapter exists) `group/project#45` (`ref`); CSV: the mapped id column (`key` or `number`); any other source: its id. (b) Every sink (private, public, null) writes them with the issue: the private sink inserts `issue_external_ids` rows in the chunk transaction next to the `external_refs` origin row (`ON CONFLICT (workspace_id, source, external_id) DO NOTHING` when the row already points at the same issue, a different issue is a `duplicate_external_id` item error unless `on_existing` says otherwise); the public sink sends them in `POST /v1/issues` field `external_ids` (accepted only with the import header, R-F21-12). (c) **Multi-source:** importing an issue that already exists (matched by an `external_refs` row of another source, or by a user-supplied match key such as a Jira key stored in a Linear custom field) **adds** rows; it never replaces or removes the first source's ids; the report counts `external_ids_added`. (d) Dry run reports how many external ids would be written and the number of collisions, writes none (RULE-6). (e) Rollback deletes the rows of the job (`import_job_id`). (f) After a successful run, the final report lists `searchable_after_archive: {title, key, external_ids: N}`. (g) The wizard step "What stays searchable after archive" (9.1) collects `archive.stub_search_fields`; at Start the service applies it to the workspace setting only if the actor holds `archive.manage` and the workspace has not set it before (otherwise the draft is ignored and the report says so); the importer never blocks on it.

- **RULE-58 Egress and parser limits** (AB-07; every number is a **proposal**, UNVERIFIED). All adapter and attachment fetches use the shared egress client of F19 RULE-1: dial-time IP pinning, global unicast addresses only, proxy variables ignored, header deny list, redirects re-validated per hop, per-adapter host allow-list; the Jira Cloud `base_url` is validated against the Atlassian tenant allow-list. `import.allow_private_hosts` is **instance admin only, on-prem only, never the metadata range 169.254.169.254, default off**. Parser limits: DTD and external entities off for XML; zip entry count, uncompressed size and ratio budgets, no symlinks, zip-slip rejected; per-cell, per-row, column-count and unterminated-quote limits for CSV; ADF nesting depth cap; the `md2doc` worker has timeout, memory and recursion caps. **Scan first, parse after.** Tests: SSRF (rebinding, redirect, IPv6, metadata address), zip bomb, XXE, oversize cell, deep ADF.
- **RULE-59 Import header and grant tied to a live job** (R3B-I1). (1) `Draqen-Import-Job` is honoured only for the credential minted for that job (8.7). (2) Separation of duties: a grant cannot name its issuer as grantee; a second Owner or the instance superadmin issues it. (3) The grant is **revalidated inside the chunk transaction**; `bypass_grant_ended` is a defined pause state. (4) `draqen import --local DSN` runs the same engine with the same grant check. (5) `import.bypass_gates` stays required beside the grant. The runtime role for the private path is the NOLOGIN role `draqen_bulk_import` entered with `SET LOCAL ROLE` (`data-model/01` 4.5); no flag.

### 7.4 Pitfalls learned from the real scripts (each is covered by a rule or test)
| # | Source (file) | Pitfall | Engine behaviour / rule |
|---|---|---|---|
| P1 | `linear-import.mjs` migrateOne | Back-dated `createdAt`/`completedAt` may be rejected by the target API; script retried without | RULE-17 `not_backdated` fallback |
| P2 | both import scripts, `linear()` | `429` and GraphQL `RATELIMITED` with reset headers in epoch ms; waits up to 1 h; retries 6 (5xx) / 12 (limited) times | RULE-26, Governor |
| P3 | `design-linear-import.mjs` `throttle`, `paceAfter` | 1.1 s min spacing, pause below 400 requests or 150,000 complexity left | RULE-26 defaults |
| P4 | `state.jsonl` checkpoint, `complete:true`, `files{}` map | Resumability by append-only checkpoint, uploaded asset urls remembered so retry does not re-upload | RULE-9 (checkpoint in tx; blobs keyed per job) |
| P5 | resume check `haveComment` by marker text `Jira comment #id`; `haveAttachment` by url | Idempotency of children by scraping text | RULE-8: children have their own `external_refs` rows; no text markers needed |
| P6 | `ex = issue(comments(first:250), attachments(first:100))` | Silent truncation of existing-children check beyond 250/100 | children existence is a DB lookup by external id; no first-N windows anywhere (test with 600 comments) |
| P7 | `users(first:250, includeDisabled:true)` | Users beyond 250 never matched | all catalog reads paginate to exhaustion (`Discover` contract test with 1,000 users) |
| P8 | `buildUserMatcher` | Name matching auto-applied; app/integration accounts excluded by email regex; Jira emails missing on some occurrences | RULE-11 (suggested only; bot rule; directory merge) |
| P9 | Large-customer CSV and `jira-report/issues.csv` | "Former user" (deleted account) assignees; Jira timestamps like `2023-07-25T23:55:53.988-0700` (offset without colon) | RULE-11 shared placeholder; `timeparse.Jira()` accepts `+hhmm`; unit test |
| P10 | `adfToMd`, `renderValue` | ADF nodes (panel, expand, status, mediaInline, taskList, inlineCard, mention, table) and nested custom-field values (option+child, user, sprint objects, ADF-valued fields) | 8.4 converter + golden tests for each node |
| P11 | `SKIP_FIELD_NAMES`, `NOTABLE` | Hundreds of noise custom fields (Development, Rank, Flagged, SLA...) vs notable ones (acceptance criteria, steps, expected/actual) | mapping UI lists fields with fill rate and `noise` flag preselected skip; "notable" auto-suggest map to description sections or real custom fields |
| P12 | `MAX_BODY = 60000` | Truncated descriptions lose data | RULE-15 attach full text |
| P13 | `MAX_FILE_BYTES = 50 MiB`, empty file check | Oversize and empty attachments | RULE-16 |
| P14 | `jiraDownload` redirect handling | Auth header must not follow redirects to storage hosts | RULE-16 |
| P15 | `migrateRelations` | Relations only after all issues; outward side only; retry later when target not migrated; type guess by name | RULE-19 |
| P16 | step 3 comment | Assignee/subscribers after comments to avoid notification noise | RULE-10 |
| P17 | `STATE_ID` map and thrown "no status mapping" | Mapping gaps discovered mid-run | RULE-13 plan-time blocker, dry run |
| P18 | `linear-pending-moves-after-cycle-change.md` | Status changes made mid-cycle distort cycle metrics; team rule "do not move to UAT/Done until the cycle changes"; per-team status names | RULE-38 ids not names; **hold** reserved config (D-F21-6): `sync_field_sets.value_map.hold={categories:["completed"],until:"cycle_end"}` documented, not built at launch; inbound/out status changes are applied immediately |
| P19 | `linear-ready-status-revert.md` | A status removed from a workflow forced a manual bulk move plus a revert table | RULE-38 drift alert; `import_created_entities.before` keeps old values for `updated` rows; the sync health page offers "status mapping repair" listing affected items |
| P20 | `jira-lookup.mjs` (`attachmentsForURL` by browse url) | Finding a target issue from the source key needed a link attachment lookup | `external_refs` + `GET /v1/imports/lookup` + origin link attachment (RULE-16) |
| P21 | `jira-export.mjs` | New Jira search API paginates by `nextPageToken` (`/rest/api/3/search/jql`), comments by `startAt`; watchers/remote links are separate calls; parallel pool of 6 | 8.5.2 adapter; contract tests with recorded cassettes |
| P22 | `a large customer Linear Issues.csv` (Title, Linear id, URL, Jira key, row) | Teams keep source-key mappings in spreadsheets | `mapping.csv` report and `lookup` endpoint |
| P23 | label lookup `!l.team \|\| l.team.id === TEAM_ID` | Labels exist at workspace and team scope with the same name | mapping `labels.mode`: `merge_by_name` prefers team label, then workspace label, else creates at team scope |

---

## 8. Backend design

### 8.1 Go package layout (one handler per file, <= ~80 lines; files in `internal/<module>/...`)
```
internal/importer/
  engine.go            Engine struct, Plan/DryRun/RunChunk entry points            (<80)
  state.go             job state machine, transitions, guards (RULE-2, 25, 29)
  checkpoint.go        Checkpoint {Pass, Entity, Cursor, PendingRelations, ChunkSeq}
  pipeline.go          stage wiring: read -> transform -> resolve -> blobs -> write
  transform.go         canonical item -> IssueIn/CommentIn/... using mapping
  mapping/             mapping.go (schema 10.1.1), resolver.go, suggest.go, presets.go, drift.go
  users/               match.go (RULE-11), directory.go (occurrence merge), placeholder.go
  richtext/            adf.go, markdown.go, fieldvalue.go (renderValue), media.go
  blobs/               downloader.go (manual redirects), rehost.go, limits.go
  sink/                sink.go (interface), private.go, public.go, null.go
  gov/                 governor.go, spec.go (per-source header parsers)
  rollback/            preview.go, execute.go, edited.go
  report/              report.go (zip: summary.json, mapping.csv, unmatched-users.csv, errors.csv, preview.json)
  security/            levels.go (Jira security -> S1), quarantine.go
  source/              source.go (Source interface), registry.go
  adapters/linear/     client.go (GraphQL), queries.go, discover.go, stream.go, canon.go
  adapters/jira/       client.go, search.go, discover.go, stream.go, canon.go, changelog.go, timeparse.go
  adapters/jirafile/   csv.go, xml.go, canon.go
  adapters/github/     client.go, stream.go, canon.go
  adapters/csv/        reader.go, detect.go, presets.go, canon.go
  http/                one file per route: create.go, get.go, list.go, patch.go, connect.go, discover.go, preview.go,
                       dryrun.go, run.go, pause.go, resume.go, cancel.go, rerun.go, errors.go, errors_retry.go,
                       report.go, rollback_preview.go, rollback.go, placeholders.go, lookup.go, presets.go
  jobs/                handlers for kinds import.dry_run, import.run_chunk, import.rollback, import.placeholder_claim,
                       import.attachments, import.purge_logs
internal/syncer/
  syncer.go engine.go inbound.go outbound.go conflict.go fieldset.go loop.go mapping.go drift.go health.go ordering.go unlink.go
  adapters/linear/  (client, webhook, canon, write)   adapters/jira/ (client, webhook, canon, write, adf)
  http/             connectors CRUD, activate, pause, resume, disable, health, field_sets, errors, conflicts, inbound, unlink
  jobs/             sync.poll, sync.push, sync.initial_import, sync.reconcile, sync.unlink_all, sync.webhook_register
internal/exporter/
  exporter.go builder.go snapshot.go query.go (authz fragment + keyset) redact.go limits.go manifest.go
  encode/ csv.go ndjson.go xlsx.go zip.go safe.go (formula injection)
  formats/ linear_csv.go jira_csv.go workspace.go view.go
  schedule/ tick.go owner.go recipients.go deliver_s3.go deliver_email.go
  http/ exports create/get/list/delete; schedules CRUD+run; recipients
  jobs/ export.build, export.schedule_tick, export.expire_files
cmd/draqen/import.go export.go sync.go        (cobra commands; shared client)
tools/md2doc/                                  (Node: TipTap markdown -> doc JSON; stdin/stdout JSON lines)
```

### 8.2 Pipeline and chunk transaction
```go
// RunChunk: one jobs message {job_id, chunk_seq}. Idempotent per (job, chunk_seq).
func (e *Engine) RunChunk(ctx context.Context, jobID uuid.UUID) (done bool, err error) {
    job := e.load(ctx, jobID)                               // fresh row; abort if status not running
    if job.Status == "paused" || job.Status == "canceled" { return true, nil }
    src := e.sources.Open(ctx, job)                         // credentials from integrations secrets
    gov := e.gov.For(job.ID, src.Limits(), job.Options.RateLimitRPS)
    batch := src.Stream(ctx, job.Scope, job.Checkpoint.Cursor, limit=250)   // <= 250 issues worth of items
    items := e.transform(ctx, job, batch)                   // mapping, richtext, user resolution (pure, no writes)
    blobs := e.blobs.Rehost(ctx, job, items, gov)           // downloads+uploads BEFORE the tx; skip when sink is Null
    var res ChunkResult
    err = e.tx(ctx, job.WorkspaceID, func(tx pgx.Tx) error {
        db.SetContext(tx, job.WorkspaceID, job.StartedBy, "import", /*override*/true)   // first statement
        refs := e.refs.Resolve(tx, job.Source, items)       // existing external_refs (hot SQL 1)
        plan := e.plan(job, items, refs)                    // create / update_unedited / skip / append_children
        first := e.counters.Reserve(tx, plan.TeamCounts)    // block per team
        res = e.sink.WriteChunk(ctx, tx, plan, first, blobs) // BulkWriter.Insert/Update + refs upsert + created_entities
        e.refs.Upsert(tx, res.Refs)                          // hot SQL 2
        e.created.Insert(tx, job.ID, res.Created)            // import_created_entities (op, version_at_import)
        e.errors.Insert(tx, job.ID, res.Warnings)            // import_errors
        sid := syncid.Next(tx, job.WorkspaceID)              // ONE sync id per chunk
        e.checkpoint.Save(tx, job.ID, batch.Cursor, batch.HighWM, res.Counts, sid)   // same tx
        return outbox.EmitAll(tx, res.Events)                // envelope.suppress = job.Options.Suppress
    })
    if err != nil { return false, e.classify(err) }          // transient -> jobs retry; permanent -> item errors
    e.progress.Publish(job.ID, res.Counts)                   // throttled SSE
    if batch.Last { return e.nextPassOrFinish(ctx, job) }
    return false, jobs.Enqueue(ctx, nil, next(job, chunk_seq+1))   // self-chaining, visibility timeout extended by heartbeat
}
```
Rules: no network call inside the transaction; chunk tx target <= 1.5 s (250 issues + ~1,000 comments); a chunk that fails as a whole (deadlock, constraint) is retried item-by-item (bisect 250 -> 25 -> 1) so one bad item never blocks the batch; every item failure becomes an `import_errors` row. Serverless: each message is one Lambda/ECS task invocation < 5 min; the runner re-enqueues itself, no long-lived process (ADR-011). Queue: `jobs-import`, `group_key = import:<job_id>` (serialises chunks), `priority 6`.

Private sink insert sketch (set-based):
```sql
-- issues: one multi-row INSERT via pgx.CopyFrom into a temp table, then INSERT ... SELECT with trigger-compatible defaults
CREATE TEMP TABLE _imp_issues (LIKE issues INCLUDING DEFAULTS) ON COMMIT DROP;
-- COPY _imp_issues FROM STDIN (binary);  then:
INSERT INTO issues (<columns>) SELECT <columns> FROM _imp_issues;      -- 02 BulkWriter: denormalised columns computed in Go, triggers kept on
INSERT INTO issue_events (...) SELECT ... FROM _imp_issues;             -- 'created', reason 'import', created_at = source created_at
INSERT INTO external_refs ... ON CONFLICT ... DO UPDATE ...;           -- hot SQL 2
```
Triggers (status category, depth, version, counters) stay on; `issues.child_count`, rollups and `comment_count` are fixed in pass P4 by `issues.reconcile_rollups` scoped to `import_job_id` (cheaper than per-row triggers during COPY; 02 provides `issues.RecomputeForJob`).

### 8.3 Canonical item (`Item.Canon`, schema v1, adapter output; mapping runs on this, not on raw source JSON)
```json
{ "v": 1, "entity": "issue",
  "external_id": "10234", "external_key": "PROJ-82263", "external_url": "https://x.atlassian.net/browse/PROJ-82263",
  "team_key": "DQ", "title": "string", "description": { "format": "adf|markdown|plain", "body": {} },
  "status": { "id": "10001", "name": "In Progress", "category": "started" },
  "resolution": { "name": "Done" },
  "priority": { "id": "2", "name": "High" }, "issue_type": { "id": "10004", "name": "Bug", "level": 0, "is_subtask": false },
  "assignees": [ { "id": "5b10", "name": "A", "email": "a@x.com", "kind": "user|app|deleted" } ],
  "reporter": {}, "creator": {}, "subscribers": [],
  "labels": ["x"], "components": ["web"], "versions": { "fix": ["1.2"], "affects": [] },
  "parent_external_id": "10001", "epic_external_id": null,
  "estimate_points": 3, "original_estimate_s": 7200, "remaining_estimate_s": 3600, "time_spent_s": 1800,
  "start_date": null, "due_date": "2026-12-01",
  "created_at": "2024-01-01T10:00:00Z", "updated_at": "...", "started_at": null, "completed_at": null, "canceled_at": null, "archived_at": null,
  "project": { "id": "", "name": "" }, "milestone": { "id": "", "name": "" }, "cycle": { "id": "", "name": "", "number": 12, "starts_at": "", "ends_at": "" },
  "security": { "id": "10100", "name": "Confidential" },
  "custom": [ { "id": "customfield_10020", "name": "Sprint", "type": "sprint|string|number|option|multi|user|date|adf|json", "value": null } ],
  "relations": [ { "type": "blocks|blocked_by|duplicates|duplicated_by|relates", "other_external_id": "", "other_key": "" } ],
  "status_history": [ { "at": "", "from": "", "to": "", "by": "5b10" } ],
  "blobs": [ { "id": "", "name": "a.png", "mime": "image/png", "size": 1234, "url": "", "kind": "attachment|inline", "created_at": "", "author_id": "" } ],
  "comments_count": 0, "raw_hash": "sha256 of this document minus raw_hash" }
```
Child entities (`comment`: `{external_id, issue_external_id, author, body, visibility_hint, created_at, updated_at, edited_at, parent_external_id}`; `worklog`: `{external_id, issue_external_id, author, started_at, seconds, description}`) use the same envelope. `raw_hash` feeds `last_synced_hash`.

### 8.4 Rich text conversion (ADR-007: importer converts; server never accepts raw HTML)
Pipeline: source body -> **Markdown** (adapters: ADF -> Markdown in Go `richtext/adf.go`, a port of `adfToMd` from the scripts with the fixes below; Linear/GitHub are already Markdown) -> `tools/md2doc` (TipTap parser, whitelisted schema) -> `{schema:1, doc}` + plain text via `richtext.ToPlain`. Inline media: markdown image/link tokens carry a placeholder `draqen-blob:<source blob id>`; after re-hosting, `md2doc` input is rewritten to `draqen-file:<file_id>` and emitted as `file_id` nodes.
| ADF node / mark | Markdown | Notes |
|---|---|---|
| paragraph, text, hardBreak, heading (1-6), bulletList, orderedList (honour `attrs.order`), listItem | native | script shifted heading level by +2; we keep levels 1:1 capped at 6 (Draqen titles are separate) |
| marks strong, em, strike, code, underline, link, subsup, textColor | `**`, `*`, `~~`, backticks, `<u>` dropped to text, `[t](u)`, text, text | `underline`/`textColor`/`subsup` degrade (counted `unsupported_mark`) |
| codeBlock | fenced block with language | |
| blockquote | `>` | |
| panel | blockquote with bold type prefix (`**NOTE**`) | warning `panel_degraded` not raised (intentional) |
| rule | `---` | |
| taskList/taskItem | `- [ ]` / `- [x]` | -> checklist nodes |
| table (header/row/cell, colspan) | markdown table; colspan/rowspan flattened (`table_span_flattened`) | cell newlines -> `<br>` |
| mention | `@Name` text; resolved to a mention node when the person maps to a member | |
| emoji, date, status lozenge | text / ISO date / `` `TEXT` `` | |
| inlineCard / blockCard / embedCard | `<url>` autolink; Jira issue URLs of imported issues rewritten to Draqen issue links after P1 (`link_rewrite` pass in P4) | |
| expand / nestedExpand | bold title + content | |
| mediaSingle / mediaGroup / media / mediaInline | `![name](draqen-blob:id)` for images, `[name](draqen-blob:id)` otherwise | match by `attrs.id`, then name |
| extension, bodiedExtension, unknown | children text or `unsupported_node` warning | |
Custom field rendering (`fieldvalue.go`, from `renderValue`): scalars; arrays joined `, ` (or blank-line separated when any value is multiline); ADF docs converted; users -> display name (+ participant collection); option with child -> `Parent / Child`; objects with `name`/`displayName`/`value`; `key + summary` issue refs; JSON fallback only when < 300 chars else dropped with `field_value_dropped`. **Sprint fields** are structured: `[{id,name,state,startDate,endDate,completeDate}]`; the last non-future sprint feeds the cycle mapping (8.5.2).

### 8.5 Source adapters and field mapping tables
Targets use Draqen names from 02. "map" = via `import_jobs.mapping`. All adapters set `kind='origin'` refs with `source` = `linear|jira|github|csv`.

#### 8.5.1 Linear (GraphQL `https://api.linear.app/graphql`)
Auth: personal API key (`Authorization: <key>`) or OAuth bearer; scopes `read`. Paging: `first: 50..100` with `after`, ordered by `updatedAt`/`createdAt` (`orderBy`), `includeArchived`. Cost-aware: one query selects an issue page with `comments(first:50)` etc.; larger children fetched per issue in a second pass; **all connections are paged to exhaustion** (P6, P7).
| Linear field | Draqen target | Transform / pitfall |
|---|---|---|
| `Issue.id` / `identifier` / `url` | `external_refs.external_id` / `external_key` / `external_url` | |
| `title` | `issues.title` | trimmed to 250 chars (script limit); longer -> truncated + warning |
| `description` (markdown, with `uploads.linear.app` images) | `description_json/_text` | images re-hosted (RULE-16) with the API key header |
| `state {id,name,type}` | `status_id` (map; fallback by `type`) | `type` equals Draqen `status_category` 1:1; `triage` state -> `triage_state='pending'` when the target team has triage on |
| `priority` 0..4 | `priority` | identical numeric scale (0 none, 1 urgent, 2 high, 3 medium, 4 low); `priorityLabel` ignored |
| `estimate` | `estimate_points` | scale conversion only if the team's estimate type differs (warn) |
| `assignee` | `issue_assignees` (1) | RULE-11 |
| `creator` | `created_by_id` / `reporter_id` | |
| `subscribers` | `issue_subscribers` (`source='api'`) | |
| `labels[] {id,name,parent,team}` | `issue_labels` (map `labels.mode`) | label groups (`parent`) flattened as `Parent: Child` or created as label group when mapped; team-scoped vs workspace labels (P23) |
| `parent` | `parent_id` (P2) | |
| `project`, `projectMilestone` | `project_id`, `milestone_id` | create if missing (`create:true`) |
| `cycle {number,name,startsAt,endsAt,completedAt}` | `cycle_id` | create-missing optional, completed cycles imported as completed |
| `dueDate` | `due_date` | |
| `startedAt` / `completedAt` / `canceledAt` / `archivedAt` / `createdAt` / `updatedAt` | `started_at`, `completed_at`, `canceled_at`, `archived_at`, `created_at`, `updated_at` | RULE-17 |
| `trashed` | skipped unless `include_archived` -> imported archived | |
| `sortOrder` | `sort_key` | regenerated fractional index preserving order |
| `slaBreachesAt`, `slaStartedAt` | not imported (SLA is Draqen's engine, 05) | report counter `skipped_unsupported` |
| `relations[] {type, relatedIssue}` | `issue_relations` | `blocks -> blocks`, `duplicate -> duplicate`, `related|similar -> relates` |
| `comments {id,body,user,botActor,parent,createdAt,editedAt,resolvedAt}` | `comments` (+ `parent_comment_id` max depth 1; deeper threads flatten under root) | `botActor` -> actor `import`; visibility default `internal` (Linear has no external comments) unless `comments.external_when` |
| `attachments {url,title,sourceType}` | `attachments` kind `link` | Slack/GitHub/Figma links preserved |
| `history` | `status_history` only when option on (first 100 entries) | cheap for started/completed derivation |
| `Team {key,name,private}` | team mapping; `private` -> private team when `create_team` | |
| `WorkflowState`, `IssueLabel`, `Project`, `Cycle`, `User{email,active,admin,displayName}` | catalog | `includeDisabled:true`; disabled users -> placeholders flagged `inactive` |
| Initiatives (with `planning.initiatives_enabled` off), roadmaps, customer needs, documents, views, templates, SLA | not imported | counted `skipped_unsupported` (initiatives with the flag on: F21-U44, RULE-20a) |
Rate limits: Governor spec `linear`: requests and complexity headers (epoch ms), `RATELIMITED` error code. Webhook (sync) model list in 8.10.

#### 8.5.2 Jira Cloud (REST v3, basic email+token or OAuth 3LO)
Endpoints: `GET /rest/api/3/myself`, `/field`, `/project/search`, `/status`, `/priority`, `/issuetype`, `/project/{key}/components|versions`, `/search/jql` (token paging `nextPageToken`, `fields=*all`, `expand=changelog` when `import_status_history`; `renderedFields` not needed), `/issue/{id}/comment` (`startAt` paging, `expand=renderedBody` not needed), `/issue/{id}/worklog`, `/issue/{id}/watchers`, `/issue/{id}/remotelink`, attachments `content` URL. Page 100; pool of 6 (script) bounded by Governor (default 4 rps). JQL: `project in (<keys>) AND created >= <from> AND created <= <to> [AND statusCategory != Done] [AND (<jql>)] ORDER BY created ASC`. Count via `POST /search/approximate-count`.
| Jira field | Draqen target | Transform / pitfall |
|---|---|---|
| `id` / `key` / browse URL | `external_id` / `external_key` / `external_url` | id immutable; key changes on project moves (store `changelog` Key history -> extra `old_key` aliases) |
| `fields.summary` | `title` | |
| `fields.description` (ADF) | `description_json` | 8.4; custom "notable" fields appended as sections `## <Field name>` (acceptance criteria -> `acceptance_criteria_json` when the field is mapped) |
| `issuetype {name,hierarchyLevel,subtask}` | `issue_type_id` (map or create) | hierarchy level 1 = Epic, -1 = sub-task |
| `status {id,name,statusCategory.key}` | `status_id` (map) | RULE-13 category fallback table |
| `resolution.name`, `resolutiondate` | `resolution_id` (map by name; create) , `completed_at` | |
| `priority.name` | `priority` (map; default `Highest 1, High 2, Medium 3, Low 4, Lowest 4`, no priority 0) | script table |
| `assignee`, `reporter`, `creator` | `issue_assignees`, `reporter_id`, `created_by_id` | RULE-11; `accountType='app'` skipped; `accountType='customer'` (JSM) -> reporter by `customer_domains` |
| `watchers` | `issue_subscribers` | separate call |
| `labels[]` | `issue_labels` (`merge_by_name`) | |
| `components[]` | `issue_components` (`create_missing`) | |
| `fixVersions[]` / `versions[]` | Releases: `fix_versions` / `affects_versions` (tables `versions`, 04) | create-missing |
| `duedate`, `created`, `updated`, `statuscategorychangedate` | `due_date`, `created_at`, `updated_at` | `timeparse.Jira()` accepts `2023-07-25T23:55:53.988-0700` (P9) |
| `timeoriginalestimate`, `timeestimate`, `timespent` | `original_estimate_s`, `remaining_estimate_s`, `time_spent_s` | worklogs imported separately (sum must match; mismatch warning) |
| story points (field named `Story point estimate` / `Story Points`, discovered by name) | `estimate_points` | by field mapping `custom_fields` |
| `parent {key}` (new), `Epic Link` (legacy custom) | `parent_id` | RULE-20 |
| Sprint field (name `Sprint`, array of objects) | `cycle_id` (last non-future sprint) | create-missing cycles from sprint `startDate/endDate/completeDate` (`cycles.mode`) |
| `issuelinks[]` | `issue_relations` | RULE-19; type by `type.name` lower-case contains `block`, `duplicate` else relates (script) |
| `comment.comments[]` `{body (ADF), author, created, updated, visibility {type: role\|group, value}, jsdPublic}` | `comments` | `visibility != null` -> `internal` + warning `restricted_comment`; JSM `jsdPublic=false` -> internal, true -> external; else `mapping.comments.default_visibility` |
| `attachment[] {id, filename, mimeType, size, content, created, author}` | `files` + `attachments` | RULE-16 |
| `worklog.worklogs[] {author, started, timeSpentSeconds, comment}` | `worklogs` | `is_billable=false` |
| `security {id,name}` | `security_level_id` | 8.8 |
| `environment`, other custom fields | description sections / mapped custom fields / skipped by noise list (P11) | custom field `create.type` suggestions: option->select, multi->multiselect, number, date, user, string->text |
| `remotelinks` | `attachments` kind `link` | |
| `changelog.histories[]` (status items) | `issue_events` `status_changed` (reason `import`), `started_at` = first entry into a `started` category status | option `import_status_history` (default true); max 100 per issue |
| `votes`, `rank`, `flagged`, `Development` panel, `Request participants`, `SLA` fields | skipped | `skipped_unsupported` |
Governor spec `jira`: 429/503 with `Retry-After`, `X-RateLimit-*`/`RateLimit-Reason` when present; default 4 rps, concurrency 6.

**Jira vocabulary on the import screens (batch 28, "Names: Linear first", `glossary.md`).** The importer must read Jira's words, so this section and the mapping UI of `ui/admin-data.md` may show the Jira term as a source label; everything the user keeps after import uses the Draqen (Linear) name: Jira Version (`fixVersions`, `versions`) -> **Release** (fix release, affects release); Jira Sprint -> **Cycle**; Watchers -> **Subscribers**; Jira Initiative level (Plans) -> **Initiative**; Jira Epic -> **Epic** (issue type, kept). A Jira **project template** (the configuration a Jira project was created from: workflow, issue types, fields, screens) maps to a **Blueprint**, never to a template; Jira issue-description templates map to issue **Templates**.

#### 8.5.3 Jira export file (Server/DC and Cloud files)
Accepted: (a) **Jira CSV export** (Issue Navigator "Export > CSV (all fields)") and (b) **Jira XML issue-navigator export** (RSS `<item>` per issue). Parsing is streaming (SAX / `encoding/csv`), file <= `import.max_file_bytes`. Detection by sniffing the header row `Summary, Issue key, Issue id, Issue Type, Status` or root element `<rss>`; encoding UTF-8 / UTF-8-BOM / Windows-1252.
CSV peculiarities: **repeated columns** (`Labels`, `Component/s`, `Fix Version/s`, `Sprint`, `Comment`, `Attachment`, `Outward issue link (<type>)`, `Custom field (<name>)`) are collected into arrays by header position; dates use the exporting user's format (default `dd/MMM/yy h:mm a`) - the wizard asks for the format with a live preview of the first 5 rows (locale-aware month names: en, de, fr, es, pt, ja supported via a table; unknown -> user supplies pattern); `Comment` cells are `date;accountId-or-username;body`; `Attachment` cells `date;author;filename;url` (URL needs credentials; without network access to the server attachments are imported as `not migrated` links unless an attachments folder/zip of files named by filename is uploaded alongside: optional second file `source_attachments_file_id`).
| CSV/XML column | Canon / Draqen target |
|---|---|
| Summary, Issue key, Issue id, Issue Type, Status, Priority, Resolution | as 8.5.2 (`status.category` unknown: user maps every status; category fallback via Jira status names list in the wizard) |
| Assignee, Reporter, Creator (display names or usernames; **no email, no accountId** on Server) | users matched by `Assignee Id`/`Reporter Id` columns when present (export option) else by display name through RULE-11 (`accept_name_matches` suggested, else placeholders) |
| Created, Updated, Resolved, Due Date | timestamps with the chosen date format and timezone (default workspace tz) |
| Parent id / Parent (Parent column holds issue id), `Custom field (Epic Link)` | `parent_external_id` |
| Description, Environment | wiki markup (Server) or text: converted with a **Jira wiki markup -> markdown** subset (`h1.`, `*bold*`, `_it_`, `{code}`, `{quote}`, `[text\|url]`, `!img.png!`, `||table||`); unknown macros kept as text |
| Labels, Component/s, Fix Version/s, Affects Version/s | arrays |
| Sprint | cycle (name only, dates from the optional `Sprint` object when XML) |
| Comment, Attachment, Outward issue link (...), Inward issue link (...), Watchers, Log Work | children (`Log Work` = `description;date;author;seconds`) |
| Security Level | 8.8 |
| `Custom field (<name>)` | custom fields by name |
XML adds typed `<customfield>` values and ids; `<key id="10234">` is the stable external id. For CSV, `Issue id` is the external id (column must be included; when absent the key is used and re-run after key change duplicates, warned `unstable_external_id`).

#### 8.5.3b Jira Server/DC REST adapter (decided Nov 17, units U31 and U34)
Source adapter `jira_server` (system already in the schema): Jira REST API v2 (`/rest/api/2/search`, `/issue/{key}?expand=changelog,renderedFields`, `/issue/{key}/comment`, `/worklog`, `/attachment` content, `/project`, `/status`, `/field`, `/user/search`), authentication by **personal access token** (Bearer; basic auth refused). Pagination `startAt/maxResults` (cap 100) with a stable `updated` JQL order and a high-watermark; wiki markup converted with the 8.5.3 converter; users matched by `name`/`key`/email (email is often hidden on Server, so RULE-11 name-match suggestions apply); rate limits: Server has no published limit, so the governor uses a configurable concurrency (default 4) and honours 429/`Retry-After` and `X-RateLimit-*` when present; 503/timeouts back off. The Server file path (8.5.3) stays for admins who cannot expose the instance. Hosts must pass the SSRF guard unless `import.allow_private_hosts` (on-prem). Mapping, dry run, rollback and security-level handling are the same as Jira Cloud.

#### 8.5.4 GitHub Issues (REST v3, token or `github` integration)
Endpoints: `GET /user`, `/repos/{o}/{r}`, `/repos/{o}/{r}/issues?state=all&since=&per_page=100&sort=created&direction=asc` (Link-header paging; **skip items with `pull_request` key**, P-GH1 pitfall: the issues API also returns PRs), `/issues/{n}/comments` or `/repos/{o}/{r}/issues/comments?since=` (bulk), `/issues/{n}/timeline` (cross-references, assignments; only when option on), `/labels`, `/milestones?state=all`, `/issues/{n}/sub_issues`, org members `GET /orgs/{org}/members` (best effort). Governor: `x-ratelimit-remaining/reset` (epoch s), `Retry-After`, secondary limits (403/429 with message) -> wait 60 s minimum, serial writes of requests, concurrency 4.
| GitHub field | Draqen target | Transform |
|---|---|---|
| `id` / `number` / `html_url` / `node_id` | `external_id` (= `id`) / `external_key` = `owner/repo#number` / `external_url` | |
| `title`, `body` (GFM) | `title`, `description_json` | task lists -> checklists; `@user` -> mention only if mapped; `#123` refs rewritten to imported issue links in P4; images from `github.com/user-attachments/assets/*` and `*.githubusercontent.com` re-hosted with token (RULE-16) |
| `state` + `state_reason` | `status_id` map: `open` -> Todo-category default; `closed/completed` -> completed; `closed/not_planned` -> canceled; `closed/duplicate` -> canceled | RULE-13 |
| `labels[]` | labels (`merge_by_name`); labels named `bug|enhancement|feature|documentation|question` suggest issue types; labels `P0..P3`, `priority: high` suggest priority via mapping | |
| `assignees[]` / `assignee` | `issue_assignees` | login -> email lookup only if public; else placeholder keyed by `login` (no email) |
| `user` | `created_by_id` / `reporter_id` | |
| `milestone {title,due_on,state}` | `milestones.mode`: `project` (default: one project per milestone, `due_on` target date), `cycle`, `version`, or `label` | D-F21-10 |
| `type {name}` (org issue types) | `issue_type_id` map | |
| `created_at`, `updated_at`, `closed_at` | timestamps; `completed_at`/`canceled_at` by `state_reason` | |
| `comments` | `comments` (`visibility` default `internal`) | `author_association`, bots (`user.type='Bot'`) -> actor `import` |
| `sub_issues` / `parent_issue_url` | `parent_id` | |
| `reactions`, projects v2 fields, `locked`, `active_lock_reason` | not imported | |
Repos in scope: `owner/name` list; each repo maps to a Draqen team (`scope.teams[].source_key = owner/name`).

#### 8.5.5 CSV adapter
Upload -> detect (`detect.go`): encoding (BOM sniff, UTF-8 validity, else Windows-1252), delimiter (`,` `;` `\t` `|` by consistency over first 50 rows), quote char, header row (first row has no digits-only cells), line count (streaming), column type guess (date, number, email, enum cardinality <= 20, multi-value separator `,`/`;`/`|` frequency). Wizard column mapping table: each source column -> `title | description | status | priority | assignee | reporter | creator | labels | components | issue_type | parent | project | cycle | estimate_points | due_date | start_date | created_at | updated_at | completed_at | comments (repeatable) | custom:<field> | external_id | ignore`. Required: `title`; `external_id` column strongly advised (RULE-8; else row-hash identity, incremental disabled with warning). Date formats chosen explicitly (list + custom pattern) with live parse preview and a count of unparsable rows (dry run). Multi-value cells split by chosen separator. Row limit 1,000,000; rows with empty title -> `validation_failed` row error. **Presets**: `linear_csv_export` (columns `ID, Team, Title, Description, Status, Estimate, Priority, Project ID, Project, Creator, Assignee, Labels, Cycle Number, Cycle Name, Cycle Start, Cycle End, Created, Updated, Started, Triaged, Completed, Canceled, Archived, Due Date, Parent issue, Initiatives, Project Milestone ID, Project Milestone, SLA Status, Roadmaps`; priority words `Urgent/High/Medium/Low/No priority`), `jira_csv_export` (8.5.3), `github_csv`, `generic`. Preset detection by header similarity >= 80%.

### 8.6 Mapping resolver and suggestions
`mapping.Suggest(catalog, workspaceConfig)` order for each source value: exact id (preset) -> exact name (case/space-insensitive) -> alias table (`In Progress` ~ `In Development` ~ `Development`; `Won't Do`, `Closed` ...) -> category fallback -> none. Output carries `confidence` (`exact|email|name|category|none`). Users: email, then name candidates flagged `name` (RULE-11). Custom fields: type compatibility check (`select -> select`), `create` proposed with detected type; text fields with fill rate < 1% and name in the noise regex (`Development|Rank|Flagged|SLA|Time to|Request participants|Satisfaction|Approvals|Forms|Atlassian|Git|Design|Target (start|end)`) preselected `skip` (script `SKIP_FIELD_NAMES`). `drift.go` compares stored mapping to a fresh catalog (statuses removed/renamed, new statuses, field type changes) -> `mapping_drift` entries used by incremental re-runs (re-run refuses to start when blocking drift exists: removed target status).

### 8.7 Public path client
`sink/public.go` calls `/v1` with the job starter's token (service credential minted for the job, scope `write`, team-restricted to mapped teams, expires at job end). Per item: `POST /v1/issues` with `Idempotency-Key = import:<job>:<external_id>` and `Draqen-Import-Job`, comments `POST /v1/issues/{id}/comments`, relations `POST /v1/issues/{id}/relations`, files via presign/complete. Respects `X-RateLimit-*` (shares the Governor). Batch endpoints used where available (`batch-update`). Concurrency 4. Everything the public path writes also gets refs/created records through the same service layer (the importer, not the API, writes `external_refs`/`import_created_entities` after each 2xx).

### 8.8 Jira security level -> S1 level mapping
1. **Discover.** `Discover(kind=security_levels)`: if the token is a Jira admin, read `GET /rest/api/3/issuesecurityschemes` and each scheme's `levels` and `members` (`/issuesecurityschemes/{id}/members`); otherwise derive the distinct `{id,name}` values from the scanned `fields.security` plus counts (the wizard says "member details unavailable without Jira admin"). File sources: distinct values of the `Security Level` column.
2. **Mapping UI row** per Jira level: `→ existing Draqen level` | `→ create level` (key = slug of name, `^[a-z][a-z0-9_]{1,31}$`, collision suffix) | `→ quarantine (imported_unmapped)` | `→ skip these issues`. Default: exact key/name match to an existing level, else `create level` when the actor holds `security.level.manage` and entitlement `security_levels`, else `quarantine`.
3. **Members of a created level** from scheme members: `Single user` -> user subject (RULE-11 resolution; placeholder users are allowed as members but flagged), `Group` -> group by name (missing group -> warning, not created), `Project Role` -> no equivalent, becomes "owners only" with warning `role_member_unmapped`, `Reporter` -> dynamic `reporter`, `Current Assignee` -> dynamic `assignees`, `Project Lead` -> level owner = mapped lead, `Application access`/`Any logged in user` -> **never mapped** (would be public): level created with owners only and warning `broad_member_rejected`. Created levels have `is_active=true` but only owners as members until an admin reviews them; the report lists them under "levels needing review".
4. **Issue write.** `security_level_id` set in the same insert (RULE-22); children (comments, attachments, worklogs) inherit. The `imported_unmapped` quarantine level (02 S-10: auto-created, no members, visible to override holders only) holds every issue whose level is unmapped, plus issues whose mapping row says quarantine; the report counts them and the job page offers "resolve quarantine" which bulk-reassigns after the admin maps (`security.level.assign`). With no `security_levels` entitlement: skip (RULE-22). Jira **comment visibility** restrictions (role/group) are not security levels: comments become `internal` (RULE-15 pitfall table row) and the report counts `restricted_comment`.
5. **Sync.** Inbound level changes from Jira apply the same mapping; an inbound change that **lowers** restriction (to none or to a level with a superset of members) is rejected into the conflict queue as `restricted_blocked` unless the connector actor holds `security.level.assign` (02 S-10); outbound never pushes levels (Draqen level -> Jira level is out of scope; restricted issues are not pushed, RULE-40).
6. **Linear/GitHub.** No equivalent concept; Linear private teams map to private Draqen teams when `create_team.private`.

### 8.9 Compat export formats
`linear_csv` (for importing into Linear; columns exactly the Linear CSV importer's): `ID, Team, Title, Description, Status, Estimate, Priority, Project, Creator, Assignee, Labels, Cycle Name, Created, Updated, Completed, Canceled, Due Date, Parent issue`; priority words `No priority/Urgent/High/Medium/Low`; dates `YYYY-MM-DD HH:mm:ss` UTC; labels comma-joined; description markdown; comments are not part of Linear's CSV (dropped, counted warning). `jira_csv` (for Jira's CSV external import): `Summary, Issue key, Issue id, Issue Type, Status, Priority, Resolution, Assignee, Reporter, Creator, Created, Updated, Resolved, Due Date, Labels (repeated), Component/s (repeated), Fix Version/s, Description, Parent id, Sprint (repeated), Comment (repeated, "dd/MMM/yy h:mm a;<accountId or email>;<body>"), Attachment (repeated, "date;author;filename;url" with `url` = file name only, files delivered in an accompanying `attachments.zip` when `include_attachments`), Original Estimate, Time Spent, Outward issue link (Blocks)`; date format `dd/MMM/yy h:mm a` documented in `README.txt` for the Jira importer's date-format field. Both are generated by `formats/*.go` from the same row stream; column set verified against real exports (fixtures `testdata/compat/`; D-F21-8). Custom fields: Jira-style gets `Custom field (<name>)` columns; Linear-style drops them.

### 8.10 Sync engine
Inbound (webhook or poll) pseudocode:
```go
func (s *Syncer) HandleInbound(ctx, conn Connector, evs []ExternalEvent) error {
  for _, ev := range evs {                                            // group_key sync:<conn>:<external_id> serialises per entity
    if !s.idem.Claim(ctx, "ext:"+conn.System, conn.ID+":"+ev.DeliveryID) { continue }          // dedupe
    ref := s.refs.ByExternal(ctx, conn, ev.EntityType, ev.ExternalID)
    if ref != nil && ev.ExternalUpdatedAt.Before(ref.ExternalUpdatedAt) { log(noop); continue }   // out of order
    if s.loop.IsEcho(conn, ref, ev) { s.refs.Touch(ref, ev); log(noop); continue }               // RULE-35 a-d
    canon := s.adapter(conn).Get(ctx, ev.EntityType, ev.ExternalID)       // always re-read; webhooks are hints
    switch {
    case ref == nil && conn.CanCreateInbound(canon):   s.createFromExternal(ctx, conn, canon)    // BulkWriter, origin=synced, link ref
    case ref != nil:                                   s.applyFieldSets(ctx, conn, ref, canon)    // below
    }
  }
}
func (s *Syncer) applyFieldSets(ctx, conn, ref, ext Canon) {
  cur := s.issues.Service.Get(ctx, actorSync, ref.EntityID.String(), Include{})                                // as actor sync, S1 override on
  for _, fs := range conn.EnabledFieldSets() {                           // inbound-capable: direction in|two_way
    for _, f := range fs.Fields {
      base, d, e := ref.FieldHash[f], hash(cur[f]), hash(map(ext[f], fs.ValueMap))
      switch {
      case e == base:                    continue                                     // external unchanged
      case d == base || d == e:          write(cur, f, ext[f])                        // only external moved (or both equal)
      default:                           s.resolve(ctx, conn, fs, ref, f, cur, ext)   // both moved: policy
      }
    }
  }
  s.refs.Save(ref, ext.UpdatedAt, newFieldHashes)                        // one UPDATE; hash per field in external_refs.field_hashes (R-F21-11)
}
```
`resolve`: policy = field set's or connector's; `last_writer_wins`: `draqenAt = issue_events.created_at` of the field's latest change (latest `issue_events` row of that field via the `(issue_id, created_at desc)` index of 02 3.24), `extAt = ext.UpdatedAt` -> newer wins, tie -> external; `source_wins`; `draqen_wins` (inbound value discarded, outbound push scheduled); `manual` -> insert `sync_conflicts` + `sync_conflict.detected`, set `external_refs.sync_origin_tag='conflict'` marker so subsequent events on this field are held; emit `system_notice` to connector owner (rate limit 1 per hour). Writes use `issues.Update` as actor `sync` with `origin_tag` and `suppress:["sync"]`; gates are **evaluated** (sync is not a bypass): a gate failure -> `sync_errors(code='gate_failed')` plus the item stays out of sync for that field until resolved (admin can add `gate.override` to the connector run-as user only through role assignment; not a connector option).
Outbound (`events-sync` consumer of rollups with refs or connector scope):
```go
func (s *Syncer) Push(ctx, connID uuid.UUID, ev DraqenEvent) error {
  if ev.OriginTag == conn.OriginTag || ev.Suppress.Has("sync") { return nil }                 // loop guard (a)
  if !conn.InScope(ev.Issue) || ev.Issue.SecurityLevelID != nil && !conn.AllowRestricted { return nil }   // RULE-40
  ref := refs.ByEntity(ev.IssueID)
  changed := diff(ev, ref.FieldHash, conn.OutboundFieldSets())   // only fields in out|two_way sets whose hash changed
  if len(changed) == 0 { return nil }
  if ref == nil && conn.Outbound.Create { return s.createExternal(ctx, conn, ev) }
  conflict := s.checkConflict(ctx, conn, ref, changed)           // re-read external when ref.ExternalUpdatedAt may be stale (cheap HEAD/etag where available)
  ...Update(patch, tag)...; refs.Save(ref, updatedAt, hashes)    // echo guard (b)
}
```
Jira adapter notes: comment body -> ADF (markdown -> ADF encoder, subset), status changes via **transitions** (`GET /issue/{id}/transitions`, find transition to the mapped status; required transition screen fields -> `sync_errors(validation)`), assignee by `accountId` (match by email through `GET /user/search?query=`), priority by id, labels set; Linear adapter: GraphQL `issueUpdate`/`issueCreate`/`commentCreate`, state by `stateId`; own-actor echo detection from webhook `actor.id`. Webhooks registered per connector: Linear `webhookCreate(resourceTypes:[Issue,Comment,IssueLabel,Project,Cycle], teamId or allPublicTeams:true, url, secret)`; Jira `POST /rest/webhooks/1.0/webhook` (admin, JQL-filtered, events `jira:issue_created|updated|deleted`, `comment_created|updated|deleted`) or OAuth app webhooks; Jira webhooks expire (OAuth 30 days): `sync.webhook_register` refreshes daily (`PUT /rest/api/3/webhook/refresh`). Health computed by `tick-sync`: `lag_s = now - min(sync_log.external_updated_at of unprocessed)`; alerts at threshold (default 900 s, config). Mapping drift hourly.

### 8.11 Export builder
```go
func (b *Builder) Build(ctx, job ExportJob) error {
  actor := b.actor(ctx, job)                                     // requester, or schedule owner at run time (RULE-54)
  plan := authz.Plan(actor, "issue.read"); sec := b.s1.Fragment(actor)                // visibility incl. L1b
  tx := b.db.BeginReadOnlyRepeatableRead(ctx)                    // snapshot for DB phase (RULE-56)
  w := b.out.Open(ctx, job)                                      // S3 multipart (16 MiB parts), upload id saved in export_jobs.progress for resume
  for _, ent := range job.Plan.Entities() {                      // per kind: view -> issues(+comments); workspace -> all
     cur := job.Progress.Cursor[ent]
     for {                                                       // keyset pages of 2,000 rows
        rows := b.q.Page(ctx, tx, ent, plan, sec, job.Filter, cur, 2000)
        for _, r := range rows { r = b.redact.Apply(job.Options, r); w.Encode(ent, r) }   // streaming encoders; zip entries streamed
        if w.Bytes() > limit { return ErrTooLarge }              // RULE-49
        cur = rows.Last(); b.progress.Save(job.ID, ent, cur, w.State())    // resumable in a new task
        if rows.Last == nil { break }
     }
  }
  b.manifest.Write(w, job); w.Close(); b.finish(ctx, job, w.Size(), w.SHA256())    // status succeeded, expires_at, event
}
```
Hot SQL (issues for a view; `$AUTHZ` and `$SEC` are the compiled fragments; filter AST compiled by the 12-section-5 compiler; keyset on `(sort, id)`, covering indexes `ix_issues_ws_updated_asc` / the view's own order index):
```sql
SELECT i.id, i.team_id, i.number, i.title, i.description_json, i.status_id, i.priority, i.created_at, i.updated_at, ...
FROM issues i
WHERE i.workspace_id = $1 AND i.deleted_at IS NULL AND (i.archived_at IS NULL OR $include_archived)
  AND <FILTER> AND <$AUTHZ on alias i> AND <$SEC on alias i>
  AND (i.created_at, i.id) > ($cursor_created_at, $cursor_id)
ORDER BY i.created_at, i.id LIMIT 2000;
-- comments for a page of issues (batched by id list, same visibility fragment for comment.read / internal)
SELECT c.* FROM comments c WHERE c.issue_id = ANY($ids) AND c.deleted_at IS NULL AND (c.visibility='external' OR $internal_ok) ORDER BY c.issue_id, c.created_at, c.id;
```
Encoders: CSV writer (`encoding/csv` + `safe.Cell`), NDJSON, XLSX via streaming writer (`excelize.StreamWriter`; styles pre-registered; date cells as dates in `options.timezone`; formula-injection safe), zip (`archive/zip` streaming with data descriptors, STORE for already compressed attachments). Memory target < 256 MiB regardless of size. Runs on the container worker (`worker-jobs`, ECS Fargate or on-prem) because exports can exceed Lambda's 15 min; resume after task loss from `progress` (upload id + cursors). Presigned download created per request (`blob.PresignGet(bucket,key,5m, disposition)`).
Schedule tick (`export.schedule_tick`, every 5 min):
```sql
SELECT id FROM export_schedules WHERE is_enabled AND next_run_at <= now() ORDER BY next_run_at LIMIT 100 FOR UPDATE SKIP LOCKED;
-- for each: verify owner still has export.view (authz.Can as owner), recipients still allowed, then INSERT export_jobs(kind='scheduled', schedule_id,...) + jobs.Enqueue('export.build'); compute next_run_at from cron/frequency in the schedule timezone (DST-safe via time.Location)
```

### 8.12 Governor (per source)
```go
type RateSpec struct{ MinInterval time.Duration; Concurrency int; ResetUnit string /*ms|s|retry-after*/; RemainingHeaders []string; Floor map[string]int64 }
func (g *Governor) Do(ctx, req func() (*http.Response, error)) (*http.Response, error) {
  g.wait(ctx)                                                   // min interval + token bucket
  res, err := req()
  g.observe(res)                                                // parse remaining/reset; if remaining < floor -> sleep until reset+2s (cap 1h)
  switch { case limited(res):  g.backoff(res); retry(<=12); case res.StatusCode >= 500: sleep(2s*n); retry(<=6) }
  ...
}
```
`g.State()` feeds `progress.rate_limited_until`. All sources share the interface; unit-tested with a fake clock.

### 8.13 Jobs, queues, schedulers
`jobs-import`: `import.dry_run`, `import.run_chunk`, `import.attachments` (parallel blob workers, 8 per job), `import.rollback`, `import.placeholder_claim`, `import.purge_logs` (daily, 180 d). `events-sync`: `sync.push` (from `sync-out` consumer), `sync.poll`, `sync.reconcile`, `sync.initial_import`. `jobs-maintenance`: `sync.webhook_register`, `sync.unlink_all`, `sync.health` (via `tick-sync`). `jobs-export`: `export.build`, `export.schedule_tick`, `export.expire_files` (via `tick-expiry`). All kinds registered in `job_kinds` (R-F21-9), visibility timeout 15 min with heartbeat, `max_attempts` 8 (import chunk 5).

---

## 9. UI design

Feature folder: `src/features/admin-data/` (pages mounted under Settings > Data per `ui/admin.md`; route prefix `/settings/data/...`).
```
src/features/admin-data/
  import/    ImportHistoryPage.tsx  ImportWizard.tsx  steps/{SourceStep,ConnectStep,ScopeStep,MappingStep,StubSearchStep,DryRunStep,RunStep}.tsx
             mapping/{UserMapping,StatusMapping,PriorityMapping,TypeMapping,LabelMapping,FieldMapping,PlanningMapping,CommentMapping,SecurityLevelMapping}.tsx
             JobDetailPage.tsx  JobErrorsTab.tsx  JobPlaceholdersTab.tsx  RollbackDialog.tsx  PresetMenu.tsx  CsvColumnMapper.tsx  useImportJob.ts
  sync/      ConnectorListPage.tsx  ConnectorWizard.tsx  FieldSetEditor.tsx  ConflictPolicySelect.tsx  HealthDashboard.tsx
             ErrorQueue.tsx  ConflictQueue.tsx  DriftBanner.tsx  UnlinkMenuItem.tsx  useConnector.ts
  export/    ExportPage.tsx  ExportDialog.tsx  WorkspaceExportCard.tsx  SchedulesTab.tsx  ScheduleForm.tsx  RecipientsTab.tsx  ExportRow.tsx
  shared/    JobProgress.tsx  RateLimitBanner.tsx  ConfirmByTyping.tsx  DownloadButton.tsx  adminDataApi.ts  i18n/
```
Read-through entities (not in the IndexedDB sync set; low volume, admin only, privacy): `import_jobs`, `import_presets`, `sync_connectors`, `export_jobs`, `export_schedules`, `export_recipients` are fetched through the REST client with an in-memory cache (stale 30 s) and invalidated by SSE (`job:<id>`, `ws` admin channel). Nothing from F21 is stored offline; offline state shows the page read-only from the last in-memory copy with a banner, all actions disabled (`admin_data.offline`).

### 9.1 Import wizard (`ImportWizard`)
Layout: left stepper (6 steps, 7 when the workspace is entitled to archive tiering and the actor holds `archive.manage`: the step **Searchable** sits between Mapping and Dry run, current + completed + error badge), right content, footer with Back / Next / Save draft. Draft persisted server-side on every step (`PATCH` with `expected_version`; a 409 reloads the job and shows "changed in another tab").
| Component | Props | States |
|---|---|---|
| `ImportWizard` | `{jobId?: string; source?: ImportSource}` | loading (skeleton stepper only on first ever load), ready, saving (inline "Saved" indicator), conflict (409 reload prompt), forbidden (needs `import.create`; shows read-only history), offline |
| `SourceStep` | `{value, onChange}` | cards: Linear, Jira Cloud, Jira file, GitHub Issues, CSV; plan note if `import` entitlement missing (never missing: all plans) |
| `ConnectStep` | `{job, onConnected}` | forms per source (API key with show/hide, Jira site URL + email + token, OAuth button, file dropzone with progress and scan state); "Test connection" -> `connect`; result lists account, instance, counts, warnings; `writable_scopes_detected` yellow note; errors per code (`credentials_invalid`, `source_unreachable`) with remediation text |
| `ScopeStep` | `{job}` | tree of teams/projects/boards/repos with counts (lazy `discover`), select-all, date range, toggles open-only / include archived / attachments / status history; "create team" inline for unmatched; estimate "~N items, ~X GB attachments, ~T min" |
| `MappingStep` | `{job}` | tabs per mapping kind, each a **virtualised** table (react-virtual, 36 px rows) with search, filter "unmapped only", bulk "apply suggestion", confidence chips (exact/email/name/category); user tab shows counts, "placeholder" action per row, bulk "create placeholders for all unmapped", "accept name matches" switch; status tab by team with category preview; custom fields tab with fill rate and `skip/create/map` select, type select when creating; security tab only when the source has levels; preset menu (Load / Save as / Update / Delete); persistent summary bar "N unmapped values" blocks Next only for blockers (statuses without fallback, unmapped required fields) |
| `StubSearchStep` | `{job}` | title "What stays searchable after archive". Explanation: old closed issues will move to cheap archive storage (when archive tiering is on); archived issues are **not** searchable by their text, but stay findable by what you choose here. Locked rows (switch on, disabled, "always on"): title, Draqen key, all source ids from Jira, Linear, GitHub or others. Optional switches (defaults on): assignee, labels, status, project, team, created and closed dates. Optional **short excerpt of the description** (default off; number field N, 50 to 1000, default 200; warning "stored as readable text in the database"). "Use recommended" resets. Footer text: "You can change this later in Settings > Data > Archive. Changing it re-reads the archive once, which costs time and a small storage-request fee." States: loading, ready, saving, conflict, forbidden (no `archive.manage`: read-only summary of the defaults), not entitled (step hidden), archive flag off (note "applies when you turn archive on"). Writes `options.stub_search_fields` (draft persisted like every step) |
| `DryRunStep` | `{job}` | toggle "Run a dry run first" (default off, remembered per user); button runs; progress; result cards (would create N issues, M users as placeholders, K warnings by code, plan-limit checks green/red), download report, sample payload viewer (rendered description preview), "Edit mapping" back link |
| `RunStep` | `{job}` | path radio (private fast default / public API) with explanation and estimated duration; bypass-gates checkbox shown only with `import.bypass_gates` and path private; checking it opens a confirmation modal (audit warning); Start; then `JobProgress` |
| `JobProgress` | `{job}` | overall bar + per-entity bars (users, labels, projects, issues, comments, attachments, relations), throughput, ETA, rate-limit banner ("Waiting for Linear rate limit until 14:32"), pause/resume/cancel buttons, live error count with link; updates from SSE throttled to 2/s via `requestAnimationFrame` batching; `aria-live="polite"` text updated every 10 s |
`ImportHistoryPage`: table (virtualised, keyset load more) columns name, source, status chip, path, counts, started by, started at, duration; row actions (open, re-run incremental, rollback, delete record); filter by status/source; "New import" button; empty state with the four source cards. `JobDetailPage` tabs: Overview (stats, mapping summary, report download), Errors (grouped by code with counts, retry all/selected, skip, filter, error detail drawer), Mapping (read-only, "Save as preset"), Placeholders (claimed/unclaimed, link to merge dialog), Log. `RollbackDialog`: loads `rollback-preview`, shows counts per entity, blocked list (edited items with reasons), explanation that placeholders claimed stay, optional "Force (also delete edited items)" checkbox visible only with `import.bypass_gates`, `ConfirmByTyping` of the job name, destructive button; on success shows `rolling_back` progress.
Mutations: no optimistic updates for admin jobs; buttons show pending; on 409/422 inline problem details. Server fallbacks: all data is server-owned.

### 9.2 Sync connectors
`ConnectorListPage`: cards/table (name, system icon, direction, status chip, lag, errors 24 h, last event) + "New connector". `ConnectorWizard`: 1 System (Linear/Jira) and credentials (reuses `integrations` connect flow, entitlement check with upgrade note), 2 Scope (teams <-> external teams/projects, types, JQL/label filter), 3 Direction and **field sets** (`FieldSetEditor`: rows status, assignee, priority, title+description, comments, labels, custom fields; per row direction select (in/out/two-way/off), owner select (Draqen/External/Either), conflict policy override, value-map editor for status/priority with drift warning), 4 Conflict policy (connector default with plain-language descriptions), 5 Review + initial import option + activate. `HealthDashboard` (`/settings/data/sync/:id`): lag sparkline (24 h), throughput, webhook status, rate-limit remaining, queue depth, error and conflict counts, `DriftBanner` (mapping drift list with "repair mapping" action), pause/resume, disable (safe-disable dialog explaining unlink with count), delete. `ErrorQueue`: table by code with retry / skip / bulk retry, payload viewer (redacted). `ConflictQueue`: side-by-side Draqen vs external value with timestamps and authors, buttons "Keep Draqen" / "Keep <System>" / "Dismiss"; also reachable from the issue (banner "Sync conflict on Status" with the same actions for `sync.conflict.resolve` holders). Issue detail integration (owned by issue-detail page, chips specified here): "Synced with <System> ENG-12" chip linking out, "Unlink" menu item (`sync.unlink`), "Migrated" label as normal label.
States: loading/empty/error/forbidden/offline per page; the health page polls `health` every 15 s only while visible and also reacts to SSE.

### 9.3 Export
`ExportDialog` (opened from list/view "Export" action, command menu "Export view", and `ExportPage`): props `{viewId?, filter?, teamId?}`; fields format (CSV/JSON/XLSX), columns (defaults to the view's columns), include comments / internal comments (only if permitted) / archived, redact customer data (switch default on; off disabled with tooltip unless `export.customer_data`), estimated rows (`count=true`), "Compatible format" section (Linear CSV, Jira CSV when `export.compat`); submit -> toast with progress, completion notification (inbox `system_notice`) with download button. `ExportPage` tabs: **My exports** (status, size, rows, expires in, download, delete), **Workspace export** card (danger zone: owner/admin only, entitlement `export_full`; shows what is included/excluded, requires `ConfirmByTyping` of the workspace slug, warns it is audited and the link expires in 7 days; if plan lacks `export_full` shows upgrade note), **Scheduled** (`SchedulesTab` + `ScheduleForm` with frequency presets, cron with human preview, timezone, delivery S3/email, destinations validated against allow-list chips, owner shown, pause state and failure reasons), **Recipients** (`RecipientsTab`: add email/domain/S3 bucket, remove with impact "pauses N schedules"), **Formats** (documentation of compat formats and lossy fields).
Downloads: `DownloadButton` calls `GET /v1/exports/{id}?include=download_url` then sets `location` via an anchor inside the shadow root (`download` attribute, `rel=noopener`), never opens the URL in the shared host page. Large workspace export progress shows phases (rows, attachments part n of m).

### 9.4 Cross-cutting UI rules
- **Shortcuts** (`08-keyboard-shortcuts.md`): no new global shortcut. Command menu (`Mod+K`) commands registered: "Import data", "Export current view", "Open sync health", "Open import history". In wizard and dialogs `Esc` closes (confirm when dirty), `Mod+Enter` triggers the primary button; tables use arrow-key row focus and `Space` to toggle checkboxes (roving tabindex, `V`-class local handlers using `composedPath()`).
- **i18n keys** (namespace `admin_data`): `import.title`, `import.step.{source,connect,scope,mapping,searchable,dry_run,run}`, `import.source.{linear,jira_cloud,jira_file,github_issues,csv}.{name,help}`, `import.connect.{test,success,failed,writable_token}`, `import.scope.{estimate,open_only,include_archived,include_attachments,status_history}`, `import.mapping.{users,statuses,priorities,types,labels,fields,planning,comments,security}.{title,help}`, `import.mapping.confidence.{exact,email,name,category,none}`, `import.mapping.placeholder_n`, `import.dry_run.{toggle,start,result,download_report,limits_ok,limits_exceeded}`, `import.run.{path_private,path_public,path_help,bypass_label,bypass_warning,start}`, `import.progress.{entity,throughput,eta,rate_limited,paused}`, `import.status.*` (15 statuses), `import.err.*` (one per `import_errors.code` and validation field code), `import.rollback.{title,impact,blocked,force,confirm_name,done}`, `import.rerun.{title,since}`, `import.preset.{save,load,update,delete,stale}`, `sync.title`, `sync.status.*`, `sync.direction.{in,out,two_way,off}`, `sync.owner.{draqen,external,either}`, `sync.policy.{last_writer_wins,source_wins,draqen_wins,manual}.{name,help}`, `sync.health.{lag,throughput,webhook,rate_limit,queue,drift}`, `sync.conflict.{title,keep_draqen,keep_external,dismiss}`, `sync.error.*`, `sync.unlink.{title,confirm}`, `sync.disable.{title,impact}`, `export.title`, `export.kind.{view,workspace,scheduled,linear_csv,jira_csv}`, `export.format.*`, `export.redact.{label,help,forbidden}`, `export.workspace.{warning,confirm_slug,included,excluded}`, `export.schedule.*`, `export.recipients.*`, `export.status.*`, `export.err.{too_large,xlsx_row_limit,too_large_for_email,not_allowed}`, `offline`. Pseudo-locale test must show no truncation of stepper labels (flex wrap).
- **a11y**: stepper is an ordered list with `aria-current="step"`; each step panel is a landmark `region` labelled by its heading; mapping tables use `role="grid"` with `aria-rowcount` (virtualised) and `aria-describedby` for confidence chips (text, not color only); progress bars `role="progressbar"` with `aria-valuenow`; errors announced via `aria-live="assertive"` on submit failures only; all dialogs trap focus and return focus to the trigger; destructive actions need typed confirmation (keyboard operable); colour never the only status indicator (icon + text); target size >= 24 px; reduced-motion disables progress animations.
- **Responsive**: desktop-first (admin); < 1024 px stepper collapses to a top progress dropdown; < 768 px mapping tables become stacked cards (source value, select, confidence), history table becomes a list with expandable details; dialogs full-screen on mobile. Admin pages are not in the PWA offline precache.
- **Smoothness (ADR-012 / perf budget)**: tables > 100 rows are virtualised; SSE progress batched to one render per animation frame (max 2 updates/s visible); no layout shift (progress cards fixed height); first load of the module < 150 KB gzip budget: `admin-data` is a **lazy chunk** (route-level split); CSV column mapper, XLSX preview and diff viewer are dynamic imports; large `discover` catalogs paged 250 and searched client-side in a web worker above 5,000 rows; file upload uses presigned multipart with progress, not through the app server.
- **Shadow DOM**: dialogs/popovers/toasts portal into the shadow root; the file input and drag-drop use shadow-root event targets (`event.composedPath()[0]`); downloads use an anchor created inside the root; OAuth connect flows open `window.open` popup to the integration callback and read the result via `postMessage` validated against the configured origin (no `document.cookie` or host storage); styles from the single compiled sheet.

---

## 10. Work units

Legend: side api/ui/infra/docs. Sizes S/M/L (one focused session; L = a long session). `||` = can run in parallel with.
| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---| --- |---|---|---|---|---|
| F21-U01 | Contract, migration `0015b`, job kinds seed, addenda, error codes | api | a | `contract/import-sync-export.yaml`, `db/migrations/platform/0015b_f21_columns.sql`, `catalogs/addenda/F21-events.md`, `catalogs/addenda/F21-permissions.md`, `internal/importer/errors.go` | 06 `0015` | spectral lint passes; migration applies/rolls back on empty and populated DB; `import_jobs.high_watermark`, `source_info`, `external_refs.field_hashes` exist; job kinds registered; no new atoms | S | U02..U31 start after U01 contract merge |
| F21-U02 | Engine core: state machine, runner, checkpoint, progress, pause/resume/cancel | api | a | `internal/importer/{engine,state,checkpoint,pipeline,progress}.go`, `internal/importer/jobs/run_chunk.go` | U01 | RULE-2, 9, 25, 29 tests green: crash at each of 5 points resumes without duplicates; pause latency < 10 s on 250-item chunk; pause state `bypass_grant_ended` (RULE-59) | L | U04, U05, U12 |
| F21-U03 | Governor and HTTP client allow-lists | api | a | `internal/importer/gov/*.go`, `internal/httpx/readonly.go` | U01 | fake-clock tests: Linear ms resets, GitHub s resets, Retry-After; 12-limit pause; read-only client rejects non-GET (RULE-4) | M | U02, U04 |
| F21-U04 | Rich text: ADF/wiki -> markdown, `md2doc` worker, field value renderer | api | a | `internal/importer/richtext/*.go`, `tools/md2doc/{index.mjs,package.json}`, `testdata/richtext/*` | U01 | golden tests for every node in 8.4 table; unknown node warns; doc JSON passes ADR-007 whitelist; throughput >= 2,000 docs/s per worker | M | U02, U03, U05 |
| F21-U05 | Blob pipeline: download, re-host, limits, inline media resolution | api | a | `internal/importer/blobs/*.go` (uses the `files.Store` interface owned by F05-U05; local stub `putstream_stub.go` if missing) | U01, U03 | cross-host redirect never carries Authorization (test with 2 fake hosts); empty/oversize/skip; 600-attachment job resumes without re-upload; storage limit computed in dry run | M | U02, U04 |
| F21-U06 | Mapping: schema, suggestions, resolver, drift, presets store | api | a | `internal/importer/mapping/*.go` | U01 | status/priority/type suggestions by id/name/alias/category; stale preset refs reported; preset CRUD contract tests | M | U07..U12 |
| F21-U07 | Users: directory merge, matcher, placeholders, claim job, S1 level mapping | api | a | `internal/importer/users/*.go`, `internal/importer/security/*.go`, `internal/importer/jobs/placeholder_claim.go` | U01, U06, identity interfaces | RULE-11/12/22 tests: email, name-suggest only, bot skip, "Former user" shared placeholder, no seats; reports and `mapping.csv` readable by override holders for restricted rows (RULE-48); Jira level mapping table in 8.8 incl. `broad_member_rejected`, quarantine, skip when no entitlement | M | U08..U12 |
| F21-U08 | Private sink + 02 BulkWriter + rollback records | api | a | `internal/importer/sink/{private,sink}.go`, `internal/importer/rollback/*.go` (uses `BulkWriter` owned by F04-U18 and F04-U32) | U02, R-F21-1, F04-U32 | 250-issue chunk p95 < 1.5 s on dev DB; origin/label/events/suppress verified; rollback preview + execute + edited-block + force; `import_created_entities` complete; grant revalidated inside the chunk transaction; runs as role `draqen_bulk_import`; `NextSyncID` last, once per chunk | L | U09..U13 |
| F21-U09 | Public sink (REST client with Idempotency-Key, import header) | api | a | `internal/importer/sink/public.go`, `internal/importer/sink/importheader.go` | U02, U03 | public-path import of 500 issues honours 429s; gate failures become `gate_conflict` rows; header honoured only for the credential minted for that job while `running` (RULE-59, R3B-I1); other use 403 | M | U08, U10 |
| F21-U10 | Linear adapter (source) | api | a | `internal/importer/adapters/linear/*.go`, `testdata/linear/*.json` | U03, U04, U06 | 8.5.1 table fully covered by fixture assertions; paginates users >250, comments >250; read-only lint (no `mutation`); Discover returns teams/states/labels/users | L | U11, U12, U13 |
| F21-U11 | Jira Cloud adapter (source) incl. changelog, comments, worklogs, watchers, security | api | a | `internal/importer/adapters/jira/*.go`, `testdata/jira/*.json` | U03, U04, U06 | 8.5.2 table covered; token paging; `+hhmm` timestamps; ADF fixtures; Sprint -> cycle; restricted comment -> internal | L | U10, U12, U13 |
| F21-U12 | Jira file adapter (CSV; XML is F21-U38) | api | a | `internal/importer/adapters/jirafile/{csv,columns,dates,wiki}.go`, `testdata/jirafile/csv/*` | U04, U06 | repeated columns, date formats (6 locales), wiki markup subset, Windows-1252, 100k rows streamed < 60 s, memory < 200 MB | M | U10, U11, U13 |
| F21-U13 | CSV adapter + CSV presets (GitHub adapter is F21-U39) | api | a | `internal/importer/adapters/csv/*.go` | U03, U04, U06 | encoding/delimiter detection tests (12 files); Linear CSV preset round-trips with U29 `linear_csv` export | M | U10..U12 |
| F21-U14 | Dry run + report + incremental re-run | api | a | `internal/importer/sink/null.go`, `internal/importer/report/*.go`, `internal/importer/jobs/dry_run.go` | U02, U06, any adapter | RULE-6 zero-write test; report zip contents; incremental run skips equal hash and appends new comments; edited items untouched under `update_unedited` | M | U15 |
| F21-U15 | Import HTTP handlers + CLI | api | a | `internal/importer/http/*.go`, `cmd/draqen/import.go` | U01, U02, U06 | contract conformance for every `/imports*` path; CLI plan/dry-run/run/status/rollback/lookup; exit codes; `--local DSN` applies the same grant check (RULE-59) | M | U14 |
| F21-U16 | Syncer core: inbound edge, poll, ordering, idempotency, loop prevention | api | c | `internal/syncer/{syncer,inbound,loop,ordering}.go`, `internal/syncer/http/inbound.go` | U01 | echo suppression tests (4 layers); out-of-order discard; dedupe; ack p95 < 300 ms | L | U17, U18 |
| F21-U17 | Sync adapters: Linear and Jira (read, write, webhooks, transitions, ADF encode) | api | c | `internal/syncer/adapters/{linear,jira}/*.go` | U03, U10, U11 | webhook signature verification; Jira status via transition; Linear stateId; webhook registration/refresh | L | U16, U18 |
| F21-U18 | Field sets, conflict engine, error queue, drift, health | api | c | `internal/syncer/{fieldset,conflict,mapping,drift,health,outbound}.go`, handlers under `internal/syncer/http/` | U01, U16 | RULE-36/37/38/44 tests: overlap rejected, 3-way conflict per policy, manual queue freezes field, drift detects status rename, lag computed | L | U16, U17 |
| F21-U19 | Sync lifecycle: activate, initial import, pause/resume, safe disable, unlink, ticks | api | c | `internal/syncer/{unlink,lifecycle}.go`, `internal/syncer/jobs/*.go` | U15, U16, U18 | initial import creates `link` refs; disable unlinks 10k items in chunks; `tick-sync` poll fallback proven by webhook outage test | M | U20 |
| F21-U20 | Exporter core: builder, query, authz/S1, redaction, encoders, snapshot | api | b | `internal/exporter/{builder,query,redact,snapshot,limits,manifest}.go`, `internal/exporter/encode/*.go` | U01 | CSV/JSON/XLSX equal row counts; formula injection test (`=`, `+`, `-`, `@`, TAB); S1 exclusion test (restricted rows excluded; excluded count to the exporter; per-entity predicate, RULE-55); memory < 256 MB at 1M rows; resumable after kill | L | U21..U23 |
| F21-U21 | Workspace export (compat CSVs are F21-U40) | api | b | `internal/exporter/formats/{workspace,manifest,ndjson,attachments}.go`, `testdata/workspace-export/*` | U20 | manifest + NDJSON + attachment zip parts; labelled partial without `security.level.override`; secrets never present (grep test) | M | U20, U22 |
| F21-U22 | Export HTTP, schedules, recipients, delivery, expiry | api | b | `internal/exporter/http/*.go`, `internal/exporter/schedule/*.go`, `internal/exporter/jobs/*.go` | U01, U20 | RULE-52/53/54 tests; scheduled and emailed exports always exclude restricted rows (RULE-48); allow-list enforced at create and run; owner permission loss pauses; presigned URL 5 min; `export_job.downloaded` with ip hash | M | U21 |
| F21-U23 | UI foundation: API client, shared components, routes, i18n, command-menu entries | ui | a | `src/features/admin-data/shared/*`, `src/features/admin-data/routes.tsx`, `src/features/admin-data/i18n/*.json` | U01 | lazy chunk < 40 KB gzip; typed client generated from contract; pseudo-locale renders | S | U24..U27 |
| F21-U24 | UI import: history, wizard steps 1-3, CSV column mapper | ui | a | `src/features/admin-data/import/{ImportHistoryPage,ImportWizard}.tsx`, `src/features/admin-data/import/steps/{Source,Connect,Scope}Step.tsx`, `src/features/admin-data/import/CsvColumnMapper.tsx` | U23, mocks (U29) | Playwright: create Linear job against mock, scope tree lazy loads, CSV mapper previews dates; axe 0 serious | L | U25, U26 |
| F21-U25 | UI import: mapping, dry run, run/progress, job detail, rollback, presets | ui | a | `src/features/admin-data/import/mapping/*.tsx`, `src/features/admin-data/import/steps/{Mapping,DryRun,Run}Step.tsx`, `src/features/admin-data/import/JobDetailPage.tsx`, `src/features/admin-data/import/RollbackDialog.tsx`, `src/features/admin-data/import/PresetMenu.tsx`, `src/features/admin-data/import/JobProgress.tsx` | U23, U24 | 10k-row user mapping scrolls at 60 fps; blocked Next when blockers; bypass modal; rollback typed confirmation; SSE progress batching verified | L | U24, U26 |
| F21-U26 | UI sync: list, wizard, field-set editor, health, queues, issue chip actions | ui | c | `src/features/admin-data/sync/*.tsx` | U23 | field-set overlap prevented in UI; conflict resolve updates issue banner; drift banner; health sparkline | L | U24, U25, U27 |
| F21-U27 | UI export: dialog, page, schedules, recipients | ui | b | `src/features/admin-data/export/*.tsx` | U23 | redact switch locked without `export.customer_data`; workspace export typed confirmation; download via anchor in shadow root | M | U24..U26 |
| F21-U28 | Contract tests (OpenAPI conformance, permissions matrix, entitlement gates) | api | a | `tests/contract/f21_test.go`, `tests/contract/f21_permissions_test.go` | U15, U19, U22 | every path/method/status in the YAML exercised; every atom allow and deny; 402 for missing entitlements | M | U29..U31 |
| F21-U29 | Fixtures and fakes: source servers (Linear, Jira, GitHub), webhook senders, CSV/XML corpora, seed workspace | infra | a | `testdata/fakes/{linearfake,jirafake,githubfake}/*.go`, `testdata/csv/*`, `tests/seed/f21.sql`, `ui/mocks/admin-data/*` | U01 | fakes honour pagination, rate limits (429 + reset headers), redirects, webhooks with signatures; 3 sizes (100, 10k, 1M-synthetic generator) | M | all |
| F21-U30 | Integration + security + performance + e2e suites, dashboards, runbook | infra | a | `tests/integration/f21/*_test.go`, `tests/security/f21/*_test.go`, `tests/perf/f21/*.js`, `e2e/admin-data/*.spec.ts`, `ops/dashboards/f21.json`, `docs/runbooks/f21-import-sync-export.md` | U15, U19, U22, U25..U27 | all scenarios in section 11 pass in CI (perf nightly); dashboards render; runbook covers stuck job, rate-limit pause, webhook outage | L | - |
| F21-U31 | Jira Server/DC REST adapter (source) | api | after | `internal/importer/adapters/jiraserver/{client,search,issue,users,attachments,discover}.go`, `testdata/jiraserver/*.json` | U03, U04, U06, U12 | PAT auth only; startAt paging over 5k fixture issues; changelog, comments, worklogs, attachments mapped as 8.5.3b; 429/503 backoff; private host blocked unless allowed; read-only client (GET only) | L | U32, U33 |
| F21-U32 | Two-way sync flag and rollout gate | api | after | `internal/syncer/flags/two_way.go`, `internal/syncer/flags/two_way_test.go` | U16, U18 | flag `f21.sync_two_way` per workspace, on for our workspace only by default; others forced one-way (outbound writes refused with `sync_two_way_disabled`); toggle audited; loop-prevention layers unchanged | S | U31 |
| F21-U33 | Ban guard for export, import, sync and schedules | api | a | `internal/importer/ban/guard.go`, `internal/exporter/ban/guard.go`, `internal/syncer/ban/guard.go`, `src/features/admin-data/ban/BannedNotice.tsx` | U15, U22, F25-U29 | banned scope: create/run of any import, export, sync, scheduled export refused with `account_banned` payload; running jobs stopped and download URLs revoked; UI shows the notice; read-only grant does not allow export unless `allow_export` | M | U31 |
| F21-U34 | UI: Jira Server/DC connect step | ui | after | `src/features/admin-data/import/jiraserver/{ConnectJiraServerStep,PatHelp}.tsx` | U24, U31 | URL + PAT form with connection test; file path alternative offered; errors for TLS/private host; axe clean | S | U33 |
| F21-U37 | Import bypass grants: endpoints, wizard step, revalidation, tests (R3B-I1, proposal) | api | a | `internal/importer/grants/{service,revalidate,repo}.go`, `internal/importer/grants/http.go`, `src/features/admin-data/import/steps/BypassGrantStep.tsx`, `internal/importer/grants/grants_security_test.go` | U02, U08, U15 | `POST|GET|DELETE /v1/import-bypass-grants`; issuer cannot equal grantee; header only for the job credential; grant revalidated in the chunk transaction; `bypass_grant_ended` pause; events `import_bypass_grant.*`, `gate.bypass_recorded`; RunStep shows grant name and expiry; tests of section 17 | M | U24, U25 |
| F21-U38 | Jira XML adapter (half of U12) | api | after | `internal/importer/adapters/jirafile/xml.go`, `testdata/jirafile/xml/*` | U12 | DTD and external entities off (RULE-58); XML issue-navigator fixtures; 100k items streamed; memory < 200 MB | S | U39, U40 |
| F21-U39 | GitHub adapter (half of U13) | api | after | `internal/importer/adapters/github/*.go`, `testdata/github/*` | U03, U04, U06 | PRs filtered; link-header paging; shared egress client (RULE-58) | S | U38, U40 |
| F21-U40 | Linear and Jira compat CSV exports (half of U21) | api | after | `internal/exporter/formats/{compat_linear,compat_jira}.go`, `testdata/compat/*` | U21 | Linear and Jira CSV columns equal fixtures; Linear CSV preset round-trips with U13 | S | U38, U39 |
| F21-U41 | Google Sheets connector: OAuth, token vault, sheet picker (after first release, proposal) | api | after | `internal/integrations/sheets/{oauth,vault,picker}.go` | F20, F21-U21 | per-workspace OAuth to Google, token in the secret vault (never in the repo), scope limited to files the user picks; revoke on disconnect; egress guard RULE-58; off by default (flag `integrations.sheets`) | M | U42 |
| F21-U42 | Google Sheets scheduled sync from a saved view (after first release, proposal) | api | after | `internal/integrations/sheets/{sync,mapping}.go`, `internal/integrations/sheets/job.go` | F21-U41, F07 | one-way sync of a saved view to a sheet, hourly to daily, column mapping, visibility filtered as the connecting user, rate limited, row cap 50,000; no write back | M | U43 |
| F21-U43 | UI: Settings > Integrations > Google Sheets (after first release, proposal) | ui | after | `src/features/admin-integrations/sheets/*` | F21-U41, F21-U42 | connect, pick sheet and view, mapping, schedule, last run; states loading, empty, error, forbidden, flag off; axe 0 serious | S | none |
| F21-U44 | Mapping: Linear initiatives (with sub-initiative parent links, no flattening, and every project-initiative link), project statuses, Jira Plans initiatives (batch 27, amended Dec 2 2026 and Dec 3 2026) | api | a | `internal/importer/planningmap/{initiative,initiative_relation,initiative_project,project_status}.go` | F21-U10, F21-U11, F10-U36, F10-U48, F10-U53 | with `planning.initiatives_enabled`: Linear initiative becomes an `initiatives` row and a Linear project becomes linked to **every** initiative it belongs to through `initiative_projects` (owner-approved Dec 3 2026, F21 RULE-20b: all links imported, no first-link-only rule, warning `multi_initiative` withdrawn; a link that would put the project under an initiative and its ancestor or descendant is skipped with `initiative_project_link_skipped` and listed in the loss report; links are created after all `initiative_relations`; **sub-initiatives are imported as `initiative_relations` with every parent link, never flattened (owner-approved Dec 2 2026)**: the walk uses F10 RULE-64 and RULE-65, a link that would close a cycle or exceed depth 5 is skipped with warning `initiative_link_skipped` and listed in the loss report; links are created parents first, in the source's order, through the same service as the API (one advisory lock per batch); Jira Plans initiative becomes an `initiatives` row (not an issue type; UNVERIFIED how Jira exposes it; Jira has one parent, so a single link at most); flag off keeps counting `skipped_unsupported`; Linear project statuses map to the nearest category and create custom statuses only when `managed_by_source` is set | M | none |
| F21-U45 | Tests: Linear projects in several initiatives (all links imported, no first-link-only, conflict skip, replay, Jira Plans single link) | infra | a | `tests/importer/planning_initiative_projects_test.go` | F21-U44, F10-U53 | fixture (added to the Linear fixtures of F21-U10) with a project in three initiatives (one pair in a diamond) imports three `initiative_projects` rows and no `multi_initiative` warning; a fixture whose target already links the project to an ancestor skips that one link with `initiative_project_link_skipped` and keeps the others; re-run imports 0 new rows (`unchanged`); loss report lists skipped links by source id; Jira Plans item yields at most one link; flag off imports none and counts `skipped_unsupported` | S | none |

Slices (R3B-C3, sequencing): **a** importer (Linear, Jira Cloud, Jira CSV, CSV, private path, rollback, incremental), **b** export (view and workspace, partial label), **c** inbound one-way sync for Linear and Jira Cloud (sync-in reuses incremental re-run, RULE-21, 34). **after**: two-way and outbound push (U32 flag stays the gate), GitHub (U39), Jira Server REST (U31, U34), Jira XML (U38), compat CSVs (U40); not counted by `tools/work-units/build.py`. U12, U13 and U21 keep the first-release half; the second half is U38, U39, U40.

Critical path: U01 -> U02/U03 -> U08 -> (U10 or U11) -> U14 -> U15 -> U25. Sync and export are independent streams after U01.

### 10.1 After first release (draft; not counted by `tools/work-units/build.py`)

F21-U35 and F21-U36 follow F30 (after first release, entry criteria in `F30-archive-tiering.md` 1.5). The table is parsed by nothing, so these IDs carry no dependency edges until F30 moves back into the build.

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| F21-U35 | External ids for every source and sink (D-F30-3) | api | `internal/importer/extids/{canon,write,collide}.go`, `internal/importer/extids/adapters/{linear,jira,jirafile,jiraserver,github,csv}.go` (id extraction called by each adapter), `internal/importer/sink/{private,public}_extids.go` | U08, U09, U10, U11, U12, U13, U31, F30-U16 | RULE-57: each adapter fixture yields all ids (Jira key and numeric id plus moved keys, Linear identifier and uuid, GitHub ref and node id, CSV id column); private sink writes `issue_external_ids` in the chunk transaction; second-source import adds rows and keeps the first; duplicate id on another issue is a `duplicate_external_id` item error; dry run counts and writes none; rollback removes them; public sink accepts `external_ids` only with the import header; lookup `by-external-id` finds every id after the run | M | U36 |
| F21-U36 | UI: wizard step "What stays searchable after archive" | ui | `src/features/admin-data/import/steps/StubSearchStep.tsx`, `src/features/admin-data/import/useStubSearchDraft.ts`, `src/features/admin-data/import/i18n/searchable.json` | U24, U25, F30-U17 | step shown only with entitlement and `archive.manage`; locked rows not removable; defaults (facets on, excerpt off, N 200) match 31.11; N validated 50..1000; draft saved with the job and applied at Start per RULE-57(g); all states; axe 0 serious; pseudo-locale; Playwright covers a Jira plus Linear import ending with the setting stored | S | none |


---

## 11. Test plan

**Unit**: mapping suggestions (alias table, categories); user matcher (email, name suggestion, ambiguity, bot, deleted account); `timeparse.Jira` (`2023-07-25T23:55:53.988-0700`, `Z`, no millis); ADF converter golden files per node; field value renderer; CSV detection (BOM, `;` delimiter, Windows-1252, quoted newlines); date-pattern engine for 6 locales; Governor with fake clock (Linear ms, GitHub s, Retry-After, floor pause); loop-guard layers; conflict resolution matrix (policy x who-newer x owner side = 36 cases); CSV formula-injection encoder; redaction; checkpoint serialisation; rollback blocking predicate.
**Contract (OpenAPI conformance)**: generated from `contract/import-sync-export.yaml`; every operation x documented status; problem+json shape; `expected_version` 409; `Idempotency-Key` replay returns the same response and key reuse with different body 409 `idempotency_key_reuse`; pagination keyset stability while inserting; permission matrix: for each operation, a role with and without the atom (Owner, Admin, Developer lead, Developer, Viewer, Customer admin, Guest); entitlement 402 per key (`import`, `sync_connectors`, `export_full`, `scheduled_reports`).
**Integration (docker/Floci: Postgres, S3, SQS, fake sources)**:
1. Linear fake with 10,000 issues, 600 comments on one issue, 1,000 users: full private import completes; counts equal; rerun yields zero creates; users >250 matched (P7).
2. Jira fake with 2,000 issues incl. ADF of every node type, attachments (3 empty, 2 oversize, 1 via cross-host redirect), Epic Link, issue links both directions, sprints, restricted comments, 3 security levels (one unmapped), "Former user", hidden emails; assert RULE-11, 16, 19, 20, 22; `imports/lookup` returns issue by Jira key; old key alias resolves `GET /v1/issues/PROJ-123`.
3. Crash tests: kill worker (SIGKILL) at: after blob upload, mid-tx, after commit before enqueue, during rollback, during pause; resume yields identical final DB (hash of tables) as an uninterrupted run.
4. Dry run on 5,000 issues: row-count delta zero; report equals the subsequent real run's counts (created/skip) within 0.
5. Incremental: edit 20 issues in the fake, add 50 comments, delete 5; rerun updates 20 (unedited), skips 5 edited-in-Draqen with `edited_in_draqen`, appends comments, leaves deletions (`reconcile_deleted=false`).
6. Rollback: after (4) edit 10 issues in Draqen; preview shows blocked 10; execute without force leaves 10, with force (and bypass atom) deletes all; placeholders claimed stay; labels in use kept; second rollback call idempotent; files purged after job.
7. Public path with gates: required-field gate on target status; 100 failing items become `gate_conflict`; `gate_policy` variants; rate-limit 429 from the Draqen API handled.
8. Rate limits: fake returns 429 with reset in 3 s (Linear ms epoch); assert wait and resume; 13 consecutive 429s pause the job with `rate_limited`.
9. Sync: Linear fake webhook storm (500 events/min incl. duplicates, out-of-order, echoes of our writes); no loops (`sync_item.synced` count bounded), lag p95 < 60 s; webhook outage 15 min -> poll fallback catches up; two-way conflict per policy including manual queue and resolve; status drift when a status is deleted in the fake; safe disable of 10k linked items; Jira transition required-field failure -> `sync_errors(validation)`.
10. Export: view export respects viewer filters and S1 (restricted rows excluded; `restricted_rows_excluded` is always shown to the exporter in the file header and the job result, R3B-S5), redaction on/off, workspace export of a 1M-issue synthetic workspace under memory cap, kill and resume, XLSX row limit failure, scheduled export owner loses permission, recipient removal pauses schedule, presigned URL expires, download count and audit.
11. Placeholder claim: user signs in with matching verified email -> `import.placeholder_claim` job reassigns 1,000 issues; seats unchanged until `active`.
**Security**:
- Tenant isolation: workspace A job cannot read or write B (forged `workspace_id` in payload ignored; direct `GET /v1/imports/{B job}` 404; refs lookup scoped; S3 keys prefixed; SQL RLS test with `app.workspace_id` of A).
- IDOR: `exports/{id}` of another user -> 404 (not 403) for non-admin; admin of the same workspace gets 404 on download of another's file (D-F21-9) but sees metadata via list with `export.workspace`.
- Visibility: customer/guest tokens receive 403 on all endpoints; export of `view` kind for a user without `issue.read` on a team returns zero rows from that team; restricted S1 issues never appear for non-members, for admins with `admins_see_all=false`, nor in scheduled exports of an owner who lost the level.
- Injection: CSV/XLSX formula payloads in title/description/comment/custom field; ADF/markdown XSS payloads (`<script>`, `javascript:` links, `onerror`) sanitised by the doc whitelist; JQL injection via `scope.jql` (length limit, `project in (...)` forced prefix, no `ORDER BY` override); SSRF: attachment URLs must belong to the source host list recorded at connect time (`source_info.instance_url`, known CDN hosts per adapter) and never resolve to private/link-local IP ranges (resolver check at connect time, after redirects); webhook inbound signature bypass attempts (missing, wrong, replay > 60 s, wrong connector id).
- Secrets: grep tests that no secret appears in `import_jobs`, `import_errors`, logs, reports, `workspace` export, CLI history files.
- `bypass_gates` abuse: without atom -> 403; with path public -> 422; audit row + `gate.bypassed` present.
**Performance (budget 15)**: private path >= 100 issues/s sustained excluding blobs (1M issues in < 3 h), chunk tx p95 < 1.5 s, DB CPU < 60% on the reference instance; 250-issue chunk memory < 150 MB; dry run 100k issues < 15 min (source-bound; fake source 5,000 items/s); mapping page with 10k users renders first row < 200 ms and scrolls 60 fps; `GET /v1/imports` p95 < 150 ms with 10k jobs; sync inbound ack p95 < 300 ms at 50 events/s; sync end-to-end p95 < 60 s; export 1M-issue CSV < 10 min, 100k-issue XLSX < 3 min, memory < 256 MB; `POST /v1/exports` p95 < 200 ms (enqueue only).
**Accessibility**: axe on every page and dialog (0 serious/critical); keyboard-only run of the full wizard; screen reader names for progress bars and mapping grid; reduced motion; contrast of confidence chips in dark and light.
**i18n pseudo-locale**: all keys resolved; strings expand 40% without clipping (stepper, table headers, buttons); RTL smoke on wizard; number/date formatting in progress and exports follow user locale, files stay locale-neutral (ISO).
**Migration tests**: `0015b` forward/back on empty and populated DB; existing `import_jobs` rows (none in production) default fine; `external_refs.field_hashes` null-safe; job kind seeds idempotent.

---

## 12. Observability

Log fields (structured, no PII beyond ids): `workspace_id, import_job_id|connector_id|export_job_id, source, path, pass, entity, chunk_seq, batch_size, external_id (hash for CSV), attempt, error_code, duration_ms, rate_limited_ms, request_id`.
Metrics (Prometheus/OTel, labels `source`, `path`, `entity`, `system`, `kind`; never workspace id as label except on the low-cardinality internal dashboard via exemplars):
`import_items_total{result}`, `import_chunk_seconds` (histogram), `import_chunk_failures_total`, `import_source_requests_total{status}`, `import_rate_limit_wait_seconds_total`, `import_blob_bytes_total`, `import_blob_failures_total{reason}`, `import_active_jobs`, `import_gate_bypass_total`, `sync_events_in_total{system,via}`, `sync_events_dropped_total{reason=echo|dup|out_of_order}`, `sync_lag_seconds` (gauge per connector, bucketed in dashboard), `sync_push_total{result}`, `sync_errors_open`, `sync_conflicts_pending`, `sync_webhook_ack_seconds`, `export_jobs_total{kind,status}`, `export_bytes_total`, `export_build_seconds`, `export_memory_peak_bytes`, `export_downloads_total`.
Traces: one trace per job message with spans `source.fetch`, `transform`, `blobs`, `db.tx`, `outbox`; sync: `webhook.verify`, `get`, `apply`, `push`; export: `query.page`, `encode`, `s3.part`. Link `jobs.request_id`.
Alarms: import chunk failure rate > 5% over 10 min; job `running` with no checkpoint progress 10 min; rate-limit wait > 2 h cumulative; sync lag p95 > 15 min (matches `lag_alert` threshold) or webhook ack p95 > 1 s; `sync_errors_open` > 100 or `dead` growth; export build failure rate > 10%; export older than 2 h `running`; S3 expiry job lag; DLQ depth on `jobs-import`/`events-sync`/`jobs-export` > 0.
Dashboards (`ops/dashboards/f21.json`): Import (active jobs, throughput, chunk latency, errors by code, rate-limit time), Sync (lag per connector, in/out throughput, errors by code, conflicts, webhook health), Export (queue, durations, sizes, failures). Audit coverage verified by test: `bypass_gates`, workspace export, recipients, rollback, connector create/update are in `audit_log`.

---

## 13. Rollout

Feature flags / entitlements: `import` (all plans), `export` (all), `export_full` (Enterprise), `scheduled_reports` (Plus+), `sync_connectors` (Plus+), `security_levels` (Plus+; for level creation during import). Runtime flags (`feature_flags`): `f21.import` (default on), `f21.import_private_path` (on), `f21.sync` (on for internal workspace only first), `f21.sync_two_way` (internal only until D-F21-11 closes), `f21.export_workspace` (on), `f21.export_xlsx` (on), `f21.jira_file` (on).
Kill switches (instance-config, take effect within 60 s): `f21.import.disabled` (stops claiming `import.run_chunk`, running jobs pause with `error='disabled_by_operator'`), `f21.sync.disabled` (inbound edge returns 200 and buffers in `sync_log` for 24 h, outbound stops), `f21.export.disabled` (new exports rejected with 422 `validation_failed`, field code `feature_disabled`; queued exports pause), per-connector `pause`.
Migrations order: `0015` (06 tables) -> `0015b_f21_columns` -> seed `job_kinds`, `retention_targets` (`import_source_files`), default `Migrated` system label exists (02 seed). No backfill. Deploy order: API with contract + migrations, workers (`jobs-import`, `events-sync`, `jobs-export` consumers), `tools/md2doc` image, UI chunk. Our own cutover (R13.3): create Linear one-way `in` connector for team ENG with `import` initial pass, run in parallel, switch to `two_way` per field set later.
Docs to update: `ui/admin-data.md` (API section lists the extended endpoints), `catalogs` addenda (F21-events, F21-permissions), `12-api-conventions.md` section 14 (public-path header `Draqen-Import-Job`), `data-model/06` (R-F21 requests), user docs: import guide per source, sync guide, export guide, "what is not imported" table, CLI reference, API explorer entries.

---

## 14. DECISIONS-NEEDED
Defaults marked "used" are used in the rules above.
| ID | Question | Options | Recommended default (used) | Impact if wrong |
|---|---|---|---|---|
| D-F21-1 | Default gate behaviour on the private path | A bypass off, evaluate in check mode, `gate_policy=allow_with_warning`; B bypass on by default; C always downgrade status | A (RULE-5/14) | B hides data-quality problems; C surprises admins with changed statuses |
| D-F21-2 | Auto-apply display-name matches for users | A suggest only, `accept_name_matches=false`; B auto-apply like the scripts | A (RULE-11) | B can attach work to the wrong person (names collide); A creates more placeholders |
| D-F21-3 | Jira Server/DC support (**ANSWERED Nov 17**: both) | A file only; B REST v2 adapter with PAT; C backup zip | A **and** B (units U31, U34); C stays out | `jira_server` system already in schema |
| D-F21-4 | Write `old_key` aliases for source keys | A yes by default (`alias_source_keys=true`); B no | A (RULE-18) | B breaks old links and branch names after cutover; A adds alias rows (~1 per issue) |
| D-F21-5 | Import Jira status history by default | A on (changelog, cap 100 per issue) for Cloud; B off | A (gives `started_at` for cycle-time analytics; adds ~30% API time) | B leaves analytics empty for imported history |
| D-F21-6 | "Hold status changes until the cycle changes" (from `linear-pending-moves-after-cycle-change.md`) | A reserved config only, no engine support at launch; B build it | A | B adds hold queue complexity; A means admins pause the connector manually during cycle boundaries |
| D-F21-7 | Scheduled export email attachment limit | A 10 MB, otherwise S3; B 25 MB; C links only | A (RULE-54) | recipients outside the workspace cannot authenticate to download links, so no link-only mode |
| D-F21-8 | Compat CSV exact columns | verify against real Linear/Jira export samples during U21; update fixtures | columns in 8.9 | wrong columns break the destination importer; low risk, fixture test catches |
| D-F21-9 | Can Owner/Admin download another user's export file | A no (`export.download` is `own_only`; admins list metadata and may request a new workspace export); B yes | A (catalogue says `own_only`) | B widens access to possibly sensitive files |
| D-F21-10 | GitHub milestones | A -> projects; B -> cycles; C -> versions; D -> labels | A (`milestones.mode` selectable) | wrong default only costs a mapping click |
| D-F21-11 | (**ANSWERED Nov 17**: built now, enabled first for our workspace) Ship two-way sync at launch | A build now, flag `f21.sync_two_way` internal-only until soak; B in/out only first (discovery R13.3 "ship one-way first") | A (code ready, enabled for our workspace first) | B delays our cutover plan; A risks loops if enabled early (layers in RULE-35, soak first) |
| D-F21-12 | Import completed Linear cycles and old Jira sprints as cycles | A yes (`cycles.mode=create_missing`); B only active | A | B loses sprint history for analytics |
| D-F21-13 | Comment visibility default for imported comments | A `internal` unless rule says external; B `external` | A (never expose by accident to customers) | B can leak internal notes to customers on service-desk teams |
| D-F21-14 | Placeholder claim by unverified email | A only verified emails claim; B any matching email | A (RULE-12) | B allows account takeover of imported identity |
| D-F21-15 | (**ANSWERED Nov 20, owner**) `bypass_gates` on the private path | A keep as permissioned opt-in; B remove; C instance owner only | **Owner: `bypass_gates` is OFF by default and allowed only under an audited, time-limited import grant** (section 17). Not a standing permission | the private path stays a second write path; the grant bounds who, what, and how long |

---

## 15. Definition of done
- [ ] `contract/import-sync-export.yaml` lints, matches handlers (conformance suite green), SDKs regenerated, CLI commands documented.
- [ ] Migration `0015b` applied, job kinds and retention targets seeded, addenda F21 events/permissions merged by catalogue owners.
- [ ] Importer (first release slice a): Linear, Jira Cloud, Jira CSV, CSV each import the reference corpora with counts equal to fixtures; dry run writes nothing (test); rollback, incremental, pause/resume/cancel, retry/skip proven by crash tests.
- [ ] RULE-1..59 (RULE-21a included) each have at least one automated test linked by id in test names (`TestRULE24_...`).
- [ ] Pitfall table P1-P23: every row has a named test.
- [ ] Private path meets throughput and latency budgets; public path respects gates and rate limits; `bypass_gates` only under an active import bypass grant, every bypassed gate audited (section 17).
- [ ] Jira security levels map to S1 levels; fail-closed paths tested (unmapped, no entitlement, broad members rejected); sync cannot lower restriction.
- [ ] Sync (first release slice c: inbound one-way; two-way, GitHub, Jira Server, Jira XML and compat CSVs are `after`, flag `f21.sync_two_way`): Linear and Jira connectors with field sets, conflict policies, loop prevention (no loop in storm test), health and error queue, drift alerts, safe disable and unlink; flags set per D-F21-11.
- [ ] Export: view, workspace, Linear/Jira compat, scheduled with allow-list and owner-permission rules; redaction, S1 exclusion, formula-injection safe, plan caps, expiry and audited downloads.
- [ ] Security suite green: tenant isolation, IDOR, SSRF, injection, signature checks, secret scans.
- [ ] UI: wizard, history/detail, rollback, sync pages, export pages implemented with all states (loading, empty, error, forbidden, offline), keyboard and screen-reader pass, pseudo-locale pass, lazy chunk budget met.
- [ ] Dashboards, alarms, runbook and user docs published; kill switches tested in staging.

## 16. Import and sync path rules moved from `12-api-conventions.md` (Nov 20, content preserved)
Source: former section 14 of `12-api-conventions.md` (decided Nov 16). Where this doc differs, section 17 wins.
- Both paths exist: importers/sync can call the **public API** (works for any external company, honours rate limits and gates) or a **private bulk path** inside the importer engine (direct to services, batched, much faster, `bypass_gates` with audit, no HTTP rate limit). Admin chooses per import; default private for large imports (RULE-5: above 2,000 items or file sources).
- Every imported or synced object is marked: `origin` = `native` | `imported` | `synced`, plus `origin_source` (`linear`, `jira`, `csv`, `github`), `origin_external_id`, `origin_url`, `imported_at`, `import_job_id` (stored in `external_refs`, exposed on the API as `origin`).
- The importer also attaches a system label **"Migrated"** (workspace-configurable name, colour, on/off, per-language) so users can filter and see it in lists. Native issues never get it. Synced objects keep it while they stay linked.
- Flagged by review (Nov 20). Decided: `bypass_gates` (D-F21-15, section 17). Open: the missing HTTP rate limit and the second write path; a per-job concurrency and database-load budget for the private path; `external_refs` carrying both old issue keys and `origin`.

## 17. `bypass_gates` only under an audited import grant (D-F21-15, owner decision Nov 20, binding)
Folded into RULE-1, RULE-5 and RULE-14 (applied Nov 22, batch 20); this section stays as the detail.
- **Default OFF.** `bypass_gates` defaults to false on every job, preset and CLI call. There is no workspace setting, role grant or flag that turns it on globally.
- **Allowed only under a grant** (an "import bypass grant"), issued by a superadmin (instance) or a workspace admin holding the new atom `import.bypass_grant.manage` (Owner and Admin by default). A grant has: `grantee_user_id`, `scope` (list of `team_ids`, optionally `source` and `max_issues`), `reason` (1..500, required), `expires_at` (required, explicit; at most `import.bypass_grant.max_hours`, default 72, hard ceiling 168), `issued_by`, `revoked_at`. No open-ended or "never expires" grant exists. Stored in `import_bypass_grants` (data-model 06 section 10.6; team scope in child table `import_bypass_grant_teams`, 10.7). Lifetime cap is the registry setting `import.bypass_grant.max_hours` (data-model 03 3.29: workspace scope, integer 1..168, default 72, hard ceiling 168 via `instance_max`, changed by workspace admins with `workspace.settings.edit`, sensitive). The database also CHECKs `expires_at <= created_at + 168 h`. Usage is tracked per grant in `first_used_at`, `last_used_at`, `gates_bypassed_count`, `issues_bypassed_count`.
- **Job rule.** A job with `bypass_gates=true` needs all of: path `private_fast`, `confirm_bypass=true`, the grantee holds `import.bypass_gates`, and an unexpired, unrevoked grant naming that user and covering every target team. Otherwise 422 `bypass_requires_grant` (403 `forbidden` when the atom is missing). The grant is checked at job start and again before each chunk; if it expires or is revoked mid-run the job pauses (`paused`, reason `bypass_grant_ended`), it does not continue with gates skipped. Rollback `force` needs the atom and an active grant too.
- **Audit.** Grant issue, revoke and expiry are audit level `security` (events `import_bypass_grant.issued|revoked|expired`). Every bypassed gate is logged: one `gate.bypass_recorded` event and audit row per gate, team and chunk with `job_id`, `grant_id`, `gate_id`, `team_id`, `issue_count`; the job-level `gate.bypassed` (section 5.1) is kept and now carries `grant_id`. The job summary lists totals per gate. Streams to the SIEM sinks (F22).
- **Notifications.** On issue and 24 h before expiry: `system_notice` to the grantee and workspace owners.
- **Contract delta.** `POST /v1/import-bypass-grants`, `GET /v1/import-bypass-grants`, `DELETE /v1/import-bypass-grants/{id}` (atom `import.bypass_grant.manage`; list needs `import.read`); `POST /v1/imports` error `bypass_requires_grant`. Unit work: add to the engine and wizard (RunStep shows grant name and expiry; checkbox disabled without a grant).
- **Test.** No grant, expired grant, revoked mid-run, grant for other teams, grantee without atom: all refuse or pause; per-gate audit rows count equals gates x teams x chunks.
- **Separation of duties and live job** (R3B-I1, RULE-59). A grant cannot name its issuer as grantee. The grant is revalidated inside each chunk transaction. `draqen import --local` applies the same check.
- **Test additions.** Issuer equals grantee is refused; header used with a credential of another job is `403 forbidden`; grant revoked between chunk start and commit pauses with `bypass_grant_ended`; `--local` without a grant refuses.
- **Events, endpoints and atom** (contract section 4, events 5.2, permissions 6.1): endpoints `POST|GET|DELETE /v1/import-bypass-grants`, events `import_bypass_grant.issued|revoked|expired` and `gate.bypass_recorded`, atom `import.bypass_grant.manage`. Table `import_bypass_grants` (and `import_bypass_grant_teams`) is in section 3.1.
