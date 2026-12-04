# F30 Archive tiering: cold storage for old closed issues

Status: **after first release, draft** (out of the first-release table; the decisions of batch 13 stand; round 3 decisions R3B-R1, A1, A2 applied Nov 22, batch 20). Phase 3, priority P1, stream S2 (issues platform) with a small UI part. Written Nov 20 2026 on the owner's binding decision (batch 13). Entry criteria: section 1.5.
Related: `data-model/06` section 31 (tables incl. `issue_external_ids` 31.9, `issue_archive_search` 31.10, setting schema 31.11), `features/F21-import-sync-export.md` (wizard step and external-id writes), `features/F07-filters-search-views.md` (search), `jobs-and-schedulers.md` 4.9a (jobs), `pricing-and-cost-model.md` 2.6 (cost), `browser-database.md` (local store effect), `adr/014-cloud-portability-ports-and-adapters.md` (ObjectStore port), `catalogs/addenda/F30-events.md`, `catalogs/addenda/F30-permissions.md`, `spikes/S12-archive-restore-latency.md`.
Depends on: F04 (issues, children, event writer), F17 (sync providers, bootstrap, delta), F07 (search, filters, views), F22 (retention, legal hold, erasure, security levels), F25 (usage meter, plan entitlements), F27 (ObjectStore adapter I50, ports I47, jobs I36, alarms I20), F26 (shell, issue UI). Blocks: nothing.

## 1. Summary and scope

### 1.1 Owner decision (binding, Nov 20 2026)
- Sizing: median workspace about **2,000 issues**; 90th percentile about **100,000 issues over 5 years** (the owner's note put p90 totals at 100,000 to 130,000, most of them archived). The Free plan's 250-issue cap keeps counting archived issues.
- Issues **closed more than 1 year ago** move from hot Postgres (Neon) to cheap object storage by a **daily job**. Setting `archive.after_days`, default **365**, workspace range **90..1825**. Feature flag `features.archive`, **default off** (all-features-off rule), enabled per workspace by an admin; plan entitlement `archive_tiering` (Plus and above, D-F30-6).
- A **stub** stays in Postgres so links, keys, parent and relation pointers, references and search by key, title and **external source id** keep working.
- The full record (issue, comments, attachments metadata, history) is fetched **on demand in real time** when opened ("restore-on-read"), cached, shown with an **Archived** badge and **read-only**. An admin can **unarchive** an issue.
- Archives are excluded from sync bootstrap and the local store, and from live search by default (option "include archived").
- **Search of archived issues (D-F30-3, owner decision Nov 20, binding, resolved):** at launch archived issues are **not full-text searchable**. Stubs stay searchable by **title, Draqen key and every external or source id the issue has from migration** (Jira key `ABC-123`, Linear identifier `ENG-45` and Linear uuid, GitHub or GitLab issue ref, any other importer source id; an issue can have several, for example migrated from both Jira and Linear). Full-text and body search works only after an issue is opened and restored (restore-on-read, as planned). The **migration wizard** asks the admin which extra fields stay searchable for archived issues (31.11 defaults); the answer is the workspace setting `archive.stub_search_fields`, editable later by admins; a change triggers the background job `archive.rebuild_stubs`.
- Retention, legal hold and delete requests (GDPR) reach archives. Per-tenant prefix, encryption, API-only access, RLS-equivalent visibility on every read.

### 1.2 In scope
Tables and columns (06 section 31), five jobs, read path, write guard, unarchive, sync exclusion, search and filter behaviour, retention and erasure, metering, admin UI, issue UI states, alarms, spike S12 brief.

### 1.3 Out of scope (explicit)
- Archiving anything but issues (documents, KB articles, customers, audit log keep their own retention).
- Moving attachment **files** (they stay in the files bucket under their own lifecycle; the archive record keeps file ids and metadata).
- Analytics over archived content (dashboards use rollups that stay hot; a "re-aggregate from archive" job is not built).
- Parquet or columnar export (D-F30-4: JSONL zstd frames chosen because point reads by offset are the main access).
- Full-text search inside archived issue bodies (D-F30-3 resolved: not at launch; stubs are searchable by title, key and source ids, plus the admin-chosen facets and the optional short excerpt; body search only after an issue is opened and restored; an archive search job over object-store bodies is not built).
- The user-level **archive** action of F04 (`archived_at`, "Team archive", `G X`) is a different thing and is unchanged: it hides an issue from live views but keeps it hot. This feature is named **cold archive** in the UI ("Archived to cold storage") and `storage_tier` in the API to avoid confusion (D-F30-1).

### 1.4 Naming
| Term | Meaning |
|---|---|
| user archive | `issues.archived_at`, F04, reversible by anyone who can edit, issue stays hot |
| cold archive, tiering | this feature: `issues.storage_tier = 'archived'` |
| stub | the `issues` row of a tiered issue (no description, no custom fields, no children) |
| frame | one issue's record, zstd-compressed, inside the month object |

One term per concept (AB-11): **archive** means the user archive (`archived_at`); **cold** or **tiered** means the storage tier. "Archived" in the UI badge is the cold state and is labelled "Archived to cold storage".

### 1.5 Entry criteria (all closed before F30 is scheduled)
- **Measurement gate (R3B-A1).** Spike S12 is extended to measure **bytes per table on a 100k-issue seed**, with a priced "trigger to build" metric (the cost model update in section 15 becomes the gate). **Phase 1** tiers only the heavy history tables (`issue_events`, `issue_text_versions`, `issue_versions`, `field_change_backups`, `issue_undo_entries`, comments) when they hold **at least 80% of the bytes** (**proposal**, UNVERIFIED); the issue stays editable and searchable: no stub, no `409`, no external-id table, no sync tombstone. **Phase 2** (stub, `409 issue_archived`, external ids, excerpt: F30-U16 to U18) only if phase 1 does not meet the target. **Issues with a `security_level_id` are never tiered** in either phase (R3B-A1, S1 L28). Phase-1 units get new numeric ids (F30-U19 and following) when scheduled; F30 is not counted, so no change to the build plan.
- **Archive-bucket copies are bounded (R3B-R1):** non-current object versions expire after at most 30 days and backups of the archive bucket are retained at most 35 days (**proposals**; counsel sign-off on the 30 and 35 day numbers is an owner task); tombstone replay after any restore is a runbook step with a drill.
- Non-admin unarchive is answered by RULE-10 (a human with `issue.edit` triggers the audited system unarchive).
- D-F30-6 confirmed by the owner and spike S12 run.
- `SyncTombstone.reason` gets the value `tiered` (F26 `SyncTombstone` enum, F26 RULE-16).
- One `Problem` schema for F26 and F30 (F26 section 2.2 error object vs section 4 of this doc), and one answer for the plan gate error: 402 or 422 (section 4 and the error table).
- Write paths of automation, email, Git and Slack to archived stubs are specified: inbound customer and system writes auto-unarchive (RULE-9, R3B-A2); human writes need unarchive first or trigger it (RULE-10).
- Unarchive permission for non-admins is decided.
- Restricted-key existence rule: moot while levelled issues are not tiered (R3B-A1); if that is ever reversed, the S1 conformance list applies (restricted-key rule 404 everywhere, `forbidden` state removed from section 9, predicate before fetch, cache headers).
- GDPR erasure through backups and object versions is specified against the 30-day claim of RULE-13 (per-issue key, bounded copies, replay: R3B-R1). The legal claim "GDPR allows one month" is UNVERIFIED and needs counsel review.
- The copy-link chord is removed (section 9): copy link is a command-menu entry only, no chord.
- Chunk order: the selection (which rows) and the stream order (`sync_id`, F17-U31) are stated separately in the local set rule (F26 2.3).

### 1.6 Problem statement, goals, non-goals, alternatives, risks (AB-12)

**Problem.** Closed issues of large workspaces keep their history in hot Postgres. The reviewers' arithmetic is about 3 GB for 100k issues (UNVERIFIED); there is no cost case yet.

**Goals.** Move cold history to object storage with exact restore, erasure by key delete, and no change to what users can do with open work. The entry gate is a measurement (section 1.5), not a belief.

**Non-goals.** Tiering levelled issues; tiering issues with an open subtree; analytics over archived content; full-text search of archived bodies.

**Alternatives considered** (cost, complexity, latency all UNVERIFIED):

| Alternative | Outcome |
|---|---|
| Postgres partition and compress | not evaluated, candidate for phase 1 comparison |
| Separate cold database | not evaluated |
| One S3 object per issue | not evaluated (many small objects) |
| Detach old monthly `issue_events` partitions | not evaluated, cheapest for the largest table |
| Do nothing | valid until S12 shows the trigger metric |

**Risks and mitigations.**

| Risk | Impact | Mitigation | Decision | Test |
|---|---|---|---|---|
| Erased frame survives in versions or backups | privacy | per-issue key, 30 and 35 day bounds, replay drill | R3B-R1 | F30-U03, U09 |
| Levelled issue leaks through a stub | leak | not tiered | R3B-A1 | S1-T28 |
| Child added between snapshot and clear is lost | data loss | manifest compare, skip on mismatch | AB-15 | F30-U04 |
| Inbound customer message lost on 409 | support failure | auto-unarchive | R3B-A2 | F30-U06 |

## 2. Dependencies## 2. Dependencies

Consumes:
| Interface | Source | Assumption |
|---|---|---|
| `ports.ObjectStore` (`Put`, `GetRange`, `Head`, `Delete`, `List`, multipart) | F27-I47, I50 | S3-compatible; per-tenant key prefix is passed by the caller; server-side encryption on |
| `tenantkms` (`DataKey`, `Seal`, `Open` with workspace key and `key_epoch`) over `ports.Keybox` (`GenerateDEK`, `Unwrap`, `Rewrap` with an aad; `Box` cannot wrap caller-supplied bytes, so per-issue data keys are sealed with `tenantkms.Seal`; proposal awaiting owner, alternative a later `Box.Wrap`) | F27-I47, `tenant_data_keys` | the plain data key never leaves memory |
| `issues.port` (`GetIssueTx`, `ListIssueChildren`) | F04-U31 | used by the archive writer to read the full record in one snapshot |
| `syncapi.Provider` (Bootstrap, Hydrate, Coarse) | F04-U33, F17-U14 | provider adds `WHERE storage_tier = 'hot'` |
| `visibility.Predicate` (security level L1b, customer visibility) | F22/S1 | applied to the stub columns on every read |
| jobs runtime (`system.daily`, `jobs-maintenance`) | F27-I36 | at-least-once, resumable |
| `usage.Meter` | F25-U04 | counters `archive_bytes`, `archive_issues`, `archive_restores` |

Provides:
```go
package archive

type Tier string // "hot" | "archived"

// Reader returns the full record of an archived issue (restore-on-read). It checks tombstones and the visibility predicate.
type Reader interface {
    GetIssue(ctx context.Context, tx db.Tx, id uuid.UUID) (ArchivedIssue, error) // ErrNotArchived, ErrTombstoned, ErrUnavailable
    ListComments(ctx context.Context, tx db.Tx, id uuid.UUID, page Page) ([]Comment, Page, error)
    ListHistory(ctx context.Context, tx db.Tx, id uuid.UUID, page Page) ([]IssueEvent, Page, error)
}

// Tierer is used by the job and by admin "run now".
type Tierer interface {
    RunWorkspace(ctx context.Context, ws uuid.UUID, opts RunOpts) (RunResult, error) // idempotent per (workspace, day)
    Unarchive(ctx context.Context, tx db.Tx, actor Actor, id uuid.UUID, exemptDays int) error
}

// Eraser registers a tombstone; the issue disappears from every read at once, the object is rewritten within 30 days.
type Eraser interface {
    Tombstone(ctx context.Context, tx db.Tx, ws, issue uuid.UUID, reason TombstoneReason, actor *uuid.UUID) error
}
```
Other modules call `archive.Reader` through `issues.port`: the F04 `GetIssue` handler returns the archived record transparently, so F05 comment and history endpoints need no new routes for archived issues (D-F30-2).

## 3. Data

Owned by `data-model/06` section 31: `archive_manifests`, `archive_runs`, `archive_tombstones`, **`issue_external_ids`** (31.9, every source id per issue, unique per `(workspace_id, source, external_id)`, exact and trigram indexes), **`issue_archive_search`** (31.10, settings version and optional excerpt per stub), additive `issues` columns (`storage_tier`, `archive_manifest_id`, `archive_offset`, `archive_length`, `tiered_at`, `archive_exempt_until`), trigger `issues_archive_guard`, partial indexes. No other table is redefined. Migration order: `0040_archive_tiering.sql` after the F29 migrations (`0030`, `0031`), then `0041_archive_seed.sql`, then `0042_issue_external_ids_backfill.sql` (batched copy from `external_refs`, idempotent); the candidate index in its own `CONCURRENTLY` step.

### 3.1 Object layout
```
bucket: <archive bucket>/ws/<workspace_id>/issues/<yyyy>/<mm>/<seq>.frames      # frames concatenated, no outer compression
        <archive bucket>/ws/<workspace_id>/issues/<yyyy>/<mm>/<seq>.index.json  # {v:1, frames:[{issue_id, key, offset, length, sha256, closed_at}]}
frame  = zstd( JSONL: line 1 {"v":1,"kind":"issue",...row payload}, then one line per child record {"kind":"comment"|"event"|"worklog"|...} )
         then AES-256-GCM with the **per-issue data key** (R3B-R1; wrapped by the workspace key; nonce = frame index || manifest id), aad = workspace_id || manifest_id || issue_id
object sha256 = hash of the ciphertext bytes; each issue's wrapped data key sits beside its frame entry in the manifest (`archive_manifests` per-frame `data_key_enc`); erasing one issue is a key delete (crypto-shred) and the object rewrite becomes a space-reclaim chore; the in-process key cache evicts on tombstone
frames are versioned (`{"v":1}`) with a registered upcaster list (dropped columns, renamed enums, deleted statuses, labels, custom fields, deleted users) and a per-frame size cap that spills to an overflow object; objects are capped at 64 MB (proposal) so verification reads every frame back
```
Frames are independent so one issue is read with a single ranged GET (`archive_offset`, `archive_length` on the stub). The month is the month of `closed_at` (UTC); an object is capped at 256 MB, then `seq` increments. A month object is **append-only while `writing`** and immutable once `live`; late tiering of an issue into an old month creates a new `seq`.

### 3.2 Per-table decision (F30-U02 produces the final inventory; this is the design baseline)
| Group | Tables | Decision |
|---|---|---|
| Archive and clear | `comments`, `reactions`, `mentions`, `checklist_items`, `worklogs`, `issue_events`, `issue_text_versions`, `issue_versions`, `field_change_backups`, `issue_undo_entries`, `issue_sla`, `issue_sla_pauses`, `sla_overrides`, `email_messages`, `issue_email_participants`, `csat_surveys`, `csat_responses`, `git_links`, `chat_thread_links`, `channel_route_posts`, `rich_text_file_refs` | content copied into the frame, rows deleted in the same transaction as the stub update |
| Keep hot (pointers, small) | `issue_assignees`, `issue_labels`, `issue_components`, `issue_relations`, `issue_subscribers`, `cycle_completion_items`, `customer_request_issues`, `kb_deflections`, `attachments` (metadata rows only, files untouched), **`issue_external_ids`** (never cleared, searchable on stubs) | unchanged; the read path merges them with the frame |
| Drop | `presence`, `reminders` for the issue | deleted, not archived (ephemeral or meaningless on a closed issue) |
| Hot logs scrubbed with the tombstone (R3B-R1) | `change_log` rows for the issue (scope arrays and ids), `notifications` rows for the issue (ids only after R3B-S2), pending `outbox` rows | scrubbed in the same transaction as the erasure tombstone |
| Not touched | `audit_log` (immutable by design, opaque ids only; name and email snapshots live in a deletable side table, `data-model/06` 14.5 `audit_payloads`) | |

Archive tables fall under retention **class L** and the hold-aware drop (`data-model/06` 14.1, 14.3); `archive_tombstones` and `issue_archive_search` are **erasure targets** (`data-model/06` 14.5); erasure tombstones use the registry.

## 4. API contract

Archived issues use the existing issue endpoints. New and changed behaviour only:
- `GET /v1/issues/{id}`, `GET /v1/issues/{id}/comments`, `GET /v1/issues/{id}/events` return the archived record when the issue is a stub. Added response fields: `storage_tier` (`hot`|`archived`), `read_only` (true), `archived_period` (month), header `X-Draqen-Storage: archived`, `Cache-Control: private, max-age=<archive.restore_cache_ttl_s>`.
- List endpoints return stubs with `storage_tier: archived` and only stub fields; they are excluded unless `include_archived=true`.
- Any write to a stub: `409 issue_archived`.

```yaml
openapi: 3.1.0
info: {title: Draqen archive tiering, version: 1.0.0}
paths:
  /v1/archive/settings:
    get:
      operationId: getArchiveSettings
      x-permission: archive.manage
      x-entitlement: archive_tiering
      x-rate-limit-cost: 1
      responses:
        '200': {description: Settings, content: {application/json: {schema: {$ref: '#/components/schemas/ArchiveSettings'}}}}
        '403': {$ref: '#/components/responses/Problem'}
    patch:
      operationId: updateArchiveSettings
      x-permission: archive.manage
      x-entitlement: archive_tiering
      x-idempotency: expected_version
      parameters:
        - {name: If-Match, in: header, required: true, schema: {type: string}}
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/ArchiveSettingsPatch'}}}
      responses:
        '200': {description: Updated, content: {application/json: {schema: {$ref: '#/components/schemas/ArchiveSettings'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {description: Out of range (archive.after_days 90..1825) or plan lacks archive_tiering, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /v1/archive/runs:
    get:
      operationId: listArchiveRuns
      x-permission: archive.manage
      parameters:
        - {name: limit, in: query, schema: {type: integer, minimum: 1, maximum: 100, default: 30}}
        - {name: cursor, in: query, schema: {type: string}}
      responses:
        '200': {description: Runs, content: {application/json: {schema: {$ref: '#/components/schemas/ArchiveRunPage'}}}}
    post:
      operationId: startArchiveRun
      summary: Run the tiering job now for this workspace (once per hour)
      x-permission: archive.manage
      x-entitlement: archive_tiering
      x-rate-limit-cost: 20
      responses:
        '202': {description: Queued, content: {application/json: {schema: {$ref: '#/components/schemas/ArchiveRun'}}}}
        '409': {description: A run is already active today or features.archive is off, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /v1/archive/manifests:
    get:
      operationId: listArchiveManifests
      x-permission: archive.manage
      parameters:
        - {name: period, in: query, schema: {type: string, format: date}}
        - {name: limit, in: query, schema: {type: integer, minimum: 1, maximum: 100, default: 50}}
        - {name: cursor, in: query, schema: {type: string}}
      responses:
        '200': {description: Manifests (no keys, no object paths), content: {application/json: {schema: {$ref: '#/components/schemas/ArchiveManifestPage'}}}}
  /v1/issues/{id}/unarchive-cold:
    post:
      operationId: unarchiveColdIssue
      summary: Restore an archived issue to hot storage
      x-permission: archive.manage
      x-entitlement: archive_tiering
      x-rate-limit-cost: 10
      parameters:
        - {name: id, in: path, required: true, schema: {type: string, format: uuid}}
      requestBody:
        content: {application/json: {schema: {type: object, properties: {exempt_days: {type: integer, minimum: 1, maximum: 365, default: 90}}}}}
      responses:
        '200': {description: Issue is hot again (not re-archived for exempt_days), content: {application/json: {schema: {$ref: '#/components/schemas/IssueStubOrFull'}}}}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {description: Not archived, or erasure pending, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
        '503': {description: archive_unavailable, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
components:
  responses:
    Problem: {description: Problem, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  schemas:
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type: {type: string}
        title: {type: string}
        status: {type: integer}
        code: {type: string, enum: [issue_archived, archive_unavailable, archive_object_missing, archive_erasure_pending, feature_disabled, plan_required, out_of_range, run_active, filter_not_searchable, ambiguous_external_id]}
        retry_after_s: {type: integer}
    ArchiveSettings:
      type: object
      required: [enabled, after_days, version, entitled]
      properties:
        enabled: {type: boolean, description: features.archive for this workspace}
        entitled: {type: boolean}
        after_days: {type: integer, minimum: 90, maximum: 1825}
        restore_cache_ttl_s: {type: integer, minimum: 0, maximum: 3600}
        include_in_search_default: {type: boolean}
        stub_search_fields: {$ref: '#/components/schemas/StubSearchFields'}
        stub_rebuild: {type: object, properties: {state: {type: string, enum: [idle, running, done, failed]}, version: {type: integer}, total: {type: integer}, done: {type: integer}, started_at: {type: string, format: date-time, nullable: true}}}
        archived_issue_count: {type: integer}
        archived_bytes: {type: integer}
        last_run: {$ref: '#/components/schemas/ArchiveRun'}
        version: {type: integer}
    ArchiveSettingsPatch:
      type: object
      additionalProperties: false
      properties:
        enabled: {type: boolean}
        after_days: {type: integer, minimum: 90, maximum: 1825}
        restore_cache_ttl_s: {type: integer, minimum: 0, maximum: 3600}
        include_in_search_default: {type: boolean}
        stub_search_fields: {$ref: '#/components/schemas/StubSearchFields'}
    StubSearchFields:
      type: object
      additionalProperties: false
      required: [fields, excerpt]
      properties:
        version: {type: integer, readOnly: true}
        fields:
          type: object
          additionalProperties: false
          description: title, Draqen key and source ids are always on and are not listed
          properties:
            assignee: {type: boolean, default: true}
            labels: {type: boolean, default: true}
            status: {type: boolean, default: true}
            project: {type: boolean, default: true}
            team: {type: boolean, default: true}
            created_at: {type: boolean, default: true}
            closed_at: {type: boolean, default: true}
        excerpt:
          type: object
          additionalProperties: false
          properties:
            enabled: {type: boolean, default: false}
            chars: {type: integer, minimum: 50, maximum: 1000, default: 200}
    ArchiveRun:
      type: object
      required: [id, day, state]
      properties:
        id: {type: string, format: uuid}
        day: {type: string, format: date}
        state: {type: string, enum: [running, done, partial, failed, skipped]}
        skip_reason: {type: string, nullable: true}
        cutoff: {type: string, format: date-time}
        candidates: {type: integer}
        archived: {type: integer}
        failed: {type: integer}
        bytes_written: {type: integer}
        finished_at: {type: string, format: date-time, nullable: true}
    ArchiveRunPage:
      type: object
      required: [items]
      properties:
        items: {type: array, items: {$ref: '#/components/schemas/ArchiveRun'}}
        next_cursor: {type: string, nullable: true}
    ArchiveManifest:
      type: object
      required: [id, period, seq, issue_count, byte_size, state]
      properties:
        id: {type: string, format: uuid}
        period: {type: string, format: date}
        seq: {type: integer}
        issue_count: {type: integer}
        byte_size: {type: integer}
        state: {type: string, enum: [writing, verified, live, rewriting, deleted]}
        verified_at: {type: string, format: date-time, nullable: true}
    ArchiveManifestPage:
      type: object
      required: [items]
      properties:
        items: {type: array, items: {$ref: '#/components/schemas/ArchiveManifest'}}
        next_cursor: {type: string, nullable: true}
    IssueStubOrFull:
      type: object
      required: [id, key, title, storage_tier]
      properties:
        id: {type: string, format: uuid}
        key: {type: string}
        title: {type: string}
        storage_tier: {type: string, enum: [hot, archived]}
        read_only: {type: boolean}
        external_ids: {type: array, items: {type: object, properties: {source: {type: string}, id_kind: {type: string, enum: [key, uuid, ref, number]}, id: {type: string}}}}
        matched_on: {type: string, enum: [title, key, external_id, excerpt], description: only on search results}
        closed_at: {type: string, format: date-time}
```
Query parameter added to the existing list, search and count endpoints (F04 list, F07 search and filter): `include_archived` (boolean, default from `archive.include_in_search_default`, false). Filter language gets the field `tier` (`tier:archived`) in F07's registry (U08). Archived results carry `storage_tier: archived`, the match reason `matched_on` (`title`, `key`, `external_id` with `source`, or `excerpt`) and only stub fields; a filter on a facet the admin turned off answers `422 filter_not_searchable`.

New lookup (works for hot issues and stubs; also what the CLI and MCP use after a migration):
```yaml
  /v1/issues/by-external-id:
    get:
      operationId: getIssueByExternalId
      summary: Resolve an issue by an id from a migrated source system (Jira key, Linear identifier or uuid, GitHub or GitLab ref)
      x-permission: issue.read
      x-rate-limit-cost: 1
      parameters:
        - {name: source, in: query, required: true, schema: {type: string, pattern: '^[a-z][a-z0-9_]{1,31}$', example: jira}}
        - {name: id, in: query, required: true, schema: {type: string, minLength: 1, maxLength: 300, example: ABC-123}}
      responses:
        '200': {description: The issue (full when hot, stub plus restored record when archived; same body as GET /v1/issues/{id}), content: {application/json: {schema: {$ref: '#/components/schemas/IssueStubOrFull'}}}}
        '301': {description: The source id points at an issue that was merged or moved; Location is the canonical issue}
        '404': {$ref: '#/components/responses/Problem'}
```
Lookup is case-insensitive on `id` (index `ix_iei_lookup`). `GET /v1/issues/{ref}` also accepts a source id when the value is not a Draqen key: resolution order is team key then `old_key` alias then `issue_external_ids` (any source, `409 ambiguous_external_id` if two sources match; the caller then uses `by-external-id`). Search (`GET /v1/search?q=ABC-123&include_archived=true`) matches external ids by exact then prefix; the response of a stub lists its external ids (`external_ids: [{source, id_kind, id}]`).

Settings API (`ArchiveSettings` gains, `ArchiveSettingsPatch` accepts): `stub_search_fields` (object of 31.11 in data-model/06) and the read-only `stub_rebuild` (`{state: idle|running|done|failed, version, total, done, started_at}`). `PATCH` with a changed `stub_search_fields` increments its `version`, enqueues `archive.rebuild_stubs` and answers `200` with `stub_rebuild.state = running`; the response of `PATCH` includes `rebuild_estimate: {issues, object_reads, est_cost_usd}` so the UI can show the cost before the second confirmation (`?dry_run=true` returns the estimate only). Error `code` adds `filter_not_searchable` (422) and `ambiguous_external_id` (409).

Error codes (RFC 9457 `code`): `issue_archived` (409), `archive_unavailable` (503, `Retry-After`), `archive_object_missing` (500, alarm), `archive_erasure_pending` (404 for readers, 409 for admin unarchive), `feature_disabled` (409), `plan_required` (402), `out_of_range` (422), `run_active` (409).

## 5. Events, notifications, webhooks, realtime
Events: see `catalogs/addenda/F30-events.md` (`archive.batch_completed`, `archive.run_failed`, `archive.object_deleted`, `archive.erasure_applied`, `issue.cold_unarchived`, `archive.stub_search_changed`, `archive.stub_rebuild_completed`). No `issue.updated` is emitted when a stub is created by the job. **Sync**: the sync provider emits a `Tombstone{type:Issue, id, reason:"tiered"}` once per tiered issue in the delta feed so clients drop the local row (the `change_log` row is written in the same transaction as the stub update, F17-U14); bootstrap and Hydrate filter `storage_tier = 'hot'`. Webhooks: none (no issue change from the integrator's view); `issue.cold_unarchived` is internal. Notifications: `system_notice` to admins on `archive.run_failed`.

## 6. Permissions and visibility
- Read of an archived issue: `issue.read` and the normal visibility predicate evaluated on the stub columns (`team_id`, `visibility`, `security_level_id`, `customer_id`); customers and guests see archived issues exactly as hot ones when visible. A pending erasure tombstone returns 404 to everyone.
- Admin operations: `archive.manage` (Owner, Admin; audit level security).
- Archive objects are reachable **only through the API** (no presigned URLs, no CDN); the bucket policy allows only the archive role; the per-tenant prefix is built by the adapter from the workspace id, never from request data.
- Audit: every unarchive, settings change and run start is in `audit_log`; reads are not audited (they are issue reads).

## 7. Business rules and edge cases
- **RULE-1** Candidates: `storage_tier='hot'`, `status_category IN ('completed','canceled')`, `COALESCE(completed_at, canceled_at) < now() - archive.after_days`, `deleted_at IS NULL` (trashed issues follow the trash purge, not the archive), `archive_exempt_until IS NULL OR < now()`, not user-archived-then-reopened (a reopened issue is not closed so it never qualifies; reopen of a closed-not-yet-tiered issue just clears the clock).
- **RULE-2** Tiering eligibility is the issue **and its whole subtree** closed and past the cutoff and no open issue `blocks` it (invariant, R3B-A2); an issue with a `security_level_id` is **never tiered** (R3B-A1). An issue with an **open child** or whose children are not all candidates is archived anyway (children are separate issues); the parent stub keeps `child_count` counters, and the hierarchy panel shows archived children as stubs (key, title, status, "Archived").
- **RULE-3** Idempotent per `(workspace_id, day)`; a second delivery resumes at `archive_runs.cursor`. Two workers on one workspace are excluded by a per-workspace advisory lock; the loser ends `skipped(lock_busy)`.
- **RULE-4** State machine per object: `writing` -> upload -> read back the object (full for objects <= 64 MB, sampled frames plus whole-object checksum from `Head` ETag/ checksum header otherwise) -> `verified` -> one transaction clears the hot payload, deletes archived child rows and sets stub pointers -> `live`. **Hot rows are never cleared before `verified`.** **Clear transaction (AB-15):** (1) take the issue row `FOR UPDATE`; (2) delete **only** the child ids listed in the frame manifest; (3) compare per-table child counts and `max(updated_at)` against the manifest and **skip the issue on any mismatch** (a child added between snapshot and clear is never deleted); (4) do not rely on `issues.version` (child inserts do not bump it; `version` and `content_version` are separate since R2-O1). Verification reads back every frame for objects up to 64 MB; objects are capped at 64 MB (proposal). Frames skipped by the clear step stay in a live object and the orphaned frame is reclaimed by the janitor. A crash between steps leaves a `verified` manifest with uncleared rows; the next run re-checks and finishes (rows still carry `storage_tier='hot'`).
- **RULE-5** Batch size 500 issues or 64 MB of plaintext per transaction; the job yields before 810 s (target, UNVERIFIED, S12) and re-enqueues with the cursor. Lock timeout 2 s on the issue rows; an issue edited concurrently (version changed since read) is skipped and retried next day.
- **RULE-6** Object store down: run ends `skipped(object_store_down)` after three backoff attempts; reads of **hot** data are unaffected; reads of archived issues return 503 `archive_unavailable` with `Retry-After: 30`, the UI shows a retry state.
- **RULE-7** Partial archive (some batches done, then failure): finished batches stay `live`; the run ends `partial`; no half-cleared issue exists because clearing is per-batch transactional.
- **RULE-8** Restore-on-read: ranged GET of `archive_length` bytes at `archive_offset`, verify the frame sha256 from the index cached in the manifest row cache, decrypt, decode, apply the tombstone check, merge kept-hot children, return. Cache: per-process LRU (64 MB, keyed by issue id + `tiered_at`) and `Cache-Control: private` for the browser; the unwrapped per-issue data key is cached for 5 minutes and evicted on tombstone. Concurrent reads of one frame coalesce (singleflight).
- **RULE-9** (phase 2 only; phase 1 has no stub) Inbound customer or system writes (email, Git, Slack, automation, sync) **auto-unarchive**: system actor, exempt window `archive.exempt_days`, audited `issue.cold_unarchived` (R3B-A2). System writers (status mapping, label merge, team move, user reassign, custom-field and issue-type deletion, purge, trash restore) pass `issues_archive_guard` through a **maintenance allowlist**: a named list of columns and the flag `app.archive_maintenance`, listed in section 3; `issues.apply_security_level` is exempt (levelled issues are not tiered anyway). Other writes to a stub (`PATCH`, comment, transition, delete, move, label change, attachment add, relation change toward it) return `409 issue_archived` (same code and shape as F05 RULE-82). Relations **to** a stub from a hot issue are allowed to be viewed but not created (409). Merge into or duplicate-of an archived issue is rejected.
- **RULE-10** Unarchive: admin, or a human with `issue.edit` writing to a stub (the same path: audited system unarchive, then the write; non-admin unarchive answered); fetches the frame, re-inserts the child rows and payload with their original ids inside one transaction (flag `app.archive_restore='on'`), sets `storage_tier='hot'`, `archive_exempt_until = now() + exempt_days`, emits `issue.cold_unarchived`. If the frame is missing or tombstoned: 409/404, nothing changes. The frame stays in the object (the object is not rewritten for this); the next tiering writes a new frame and the old one becomes orphan bytes reclaimed by `archive.rewrite_object` when it sees a live issue pointing elsewhere.
- **RULE-11** Search (D-F30-3 resolved, owner decision Nov 20): live search and filters exclude `storage_tier='archived'` unless `include_archived`. With it, a stub is matched by **title** (word prefix on the title-only `search` vector), **Draqen key**, and **any external or source id** (`issue_external_ids`: Jira key, Linear identifier and uuid, GitHub or GitLab ref, any importer source id; exact, then prefix; an issue with several ids matches on each). Archived issues are **not** full-text searchable: no description, comment or history text is matched. Optional facets (assignee, labels, status, project, team, created and closed dates) work as filters on archived results only when enabled in `archive.stub_search_fields`; the optional **excerpt** (first N characters of the description, default off, N default 200) is matched only when enabled. Body and full-text search of an archived issue works only after it is opened and restored (restore-on-read). The filter `tier:archived` lists stubs. Views keep their filter; a view that would include archived issues shows them only when the view or the toggle says so.
- **RULE-12** Counters: tiering does not change `team_issue_counts` (closed issues are not LIVE-open); counts of archived issues come from `issues WHERE storage_tier='archived'` (indexed) for the admin page only.
- **RULE-13** Retention and legal hold: a workspace with `legal_hold` is never tiered or rewritten; a pending erasure stays `blocked_legal_hold`, defined as "erasure request recorded, applied when the hold is lifted" (Stage 1 review, unresolved tension, no exception is adopted: this wording and the 30-day erasure commitment of F22 and B13-A2 / D-F30-8 conflict while a hold is set; which prevails is a Missing specification and an owner/legal question; the entry point for erasure requests is not owned by F22 or F30: Missing specification) (the legal hold is workspace-wide for now, D-F22-3; an issue-level hold is a later feature; the partition drop copies out held rows, `data-model/06` 14.3). Retention jobs that purge old issues (trash, workspace deletion, `deleted_items`) call the Eraser for stubs and then delete the stub; when a whole workspace is purged, `archive.rewrite_object` deletes all its objects and manifests after the 30-day workspace grace.
- **RULE-14** Limits: archived issues keep counting toward the plan's issue limit (Free 250); the usage meter reports them separately.
- **RULE-15** Ban: a banned workspace is not tiered (job deferred), and archived reads follow the ban's data-egress rules (no export of archive content).
- **RULE-16** Export (F21): workspace export includes archived issues by default, streaming frames (flag `export.include_archived`, default true); import into a workspace creates hot issues.
- **RULE-17** Tenant moves (ADR-013, S9) copy or re-point the archive prefix: the move runbook copies objects to the target placement's archive bucket before the fence flips; manifests move with the tenant tables.
- **RULE-18** `archive.after_days` lowered: next run tiers more; raised: nothing is restored automatically (admin may bulk-unarchive by filter, not built). `sync.scope_days` is clamped to `archive.after_days` on save.
- **RULE-19** Customer-visible tickets (F16) tier like any issue; customers reading an archived ticket see "This ticket is archived", read-only, reply disabled (the reply path returns 409, the portal shows "contact support" copy).
- **RULE-20** Time zones: the cutoff uses UTC instants; the daily run is hour-gated by the workspace's local hour like other `system.daily` jobs.
- **RULE-21** External ids: every importer writes **all** ids of the source for each issue into `issue_external_ids` in the same transaction as `external_refs` (Jira: key and numeric id; Linear: identifier and uuid; GitHub and GitLab: `owner/repo#n`; CSV: the mapped id column; any other source: its id), including when an issue is imported from a second source later (rows are added, none replaced). Tiering never removes them; the frame contains them; unarchive and `archive.rebuild_stubs` rely on that. A second import claiming an existing `(source, external_id)` follows F21 `on_existing`.
- **RULE-22** Stub search setting: `archive.stub_search_fields` (data-model/06 31.11) is set once in the migration wizard step "What stays searchable after archive" (defaults shown, title, key and source ids locked on) and later on Admin > Data > Archive by `archive.manage`. A change is audited (`setting.updated`, `archive.stub_search_changed`), bumps `version` and enqueues `archive.rebuild_stubs` (idempotent per `(workspace, version)`, resumable by cursor, throttled, off-peak gate). Facet toggles are metadata only; enabling the excerpt or raising N reads every archived frame once (about one ranged GET and one decrypt per issue, S12 measures; cost shown to the admin before saving). Until the job finishes, results use the previous version (`stub_rebuild.state=running` banner); a failed job keeps the previous version active and raises `ArchiveStubRebuildFailed`.
- **RULE-23** Excerpt privacy: the excerpt is plaintext description text in Postgres, subject to the issue's visibility predicate, deleted with an erasure tombstone in the same transaction, deleted on unarchive, never included in sync, exports of stubs, webhooks or events, and never returned by the list API (only used for matching; search results show the title and `matched_on: excerpt`). Legal hold does not preserve it beyond the issue.
- **RULE-24** Archived search results are labelled **Archived** (badge, text not colour), carry `matched_on`, show only stub fields, cannot be bulk-edited, and **open to the restored read-only issue** (restore-on-read; the results page never loads bodies). Results are grouped after hot results and capped by the normal 500-result cap.

## 8. Backend design

Package `internal/archive/` (one handler per file, small-files rule):
```
internal/archive/
  settings.go            // settings and flag resolution (features.archive, after_days, clamps)
  object/                // frame.go (encode/decode), index.go, crypto.go (AES-GCM + Keybox), writer.go, reader.go
  store/                 // manifests.go, runs.go, tombstones.go, stubs.go (SQL)
  job/tier.go            // archive.tier_issues
  job/verify.go          // archive.verify_object
  job/rewrite.go         // archive.rewrite_object
  job/janitor.go         // archive.janitor
  job/meter.go           // archive.meter
  read/issue.go comments.go events.go cache.go
  unarchive.go erase.go
  http/settings.go runs.go manifests.go unarchive.go
```
Candidate query (index `ix_issues_archive_candidates`):
```sql
SELECT id FROM issues
WHERE workspace_id = $1 AND storage_tier = 'hot'
  AND status_category IN ('completed','canceled')
  AND COALESCE(completed_at, canceled_at) < $2          -- cutoff
  AND deleted_at IS NULL
  AND (archive_exempt_until IS NULL OR archive_exempt_until < now())
  AND (COALESCE(completed_at, canceled_at), id) > ($3, $4)   -- cursor
ORDER BY COALESCE(completed_at, canceled_at), id LIMIT 500;
```
Pseudocode of one batch:
```
ids := candidates()
group by month(closed_at); for each group:
  m := insert manifest(state=writing, data key wrapped)
  w := object.NewWriter(m)
  for id in group: rec := issues.port.ReadFull(tx_snapshot, id); w.AddFrame(id, rec)   # snapshot isolation, version noted
  w.Close() -> upload (multipart if > 8 MB), index uploaded after the object
  verify(m)                                  # readback + sha256 + frame count
  tx: for id: if issue.version != recorded -> skip
        archive child rows -> DELETE; UPDATE issues SET payload nulls, storage_tier='archived', pointers, tiered_at=now()
        INSERT change_log tombstone (reason tiered); UPDATE manifest state=live, issue_count
  emit archive.batch_completed (outbox)
```
Costs and timing (design targets, S12 verifies): frame build 2 ms per issue; 500-issue batch about 10 to 20 s; Lambda 900 s handles about 20,000 issues per run, so a 130,000-issue first backfill spans about 7 daily runs (or "run now" repeated hourly); backfill is rate-limited to protect Neon (2 batches concurrently per instance, off-peak hour gate).

Transaction boundaries: object write is outside any DB transaction; clearing is one transaction per month group (<= 500 issues). Outbox rows written in the clearing transaction.

Reads: `issues.port.GetIssue` checks `storage_tier`; archived goes to `archive.Reader`. Comments and history endpoints do the same via the issue id. List and sync queries use the `storage_tier = 'hot'` predicate (added to the partial indexes already carrying `archived_at IS NULL`: the planner keeps using them because stubs are `storage_tier='archived'` rows and the existing partial predicates stay valid; F30-U02 runs EXPLAIN on S8 queries at 1M rows to confirm no regression and adds the predicate only where a plan changes).

## 9. UI design

Feature folder `src/features/archive/` plus small changes in `src/features/issues/`.

| Component | Props and states |
|---|---|
| `ArchivedBadge` | chip "Archived" with tooltip "Closed more than {n} days ago and stored in the archive. Read-only."; used in list rows, peek, detail header, relation chips, search results |
| `ArchivedIssueView` (wrapper in issue detail) | loading (skeleton while the real-time fetch runs, target 800 ms), loaded (read-only: composer, property editors and shortcuts disabled; banner "This issue is archived and read-only." with a link "Learn more"; admins also see **Unarchive**), error 503 (retry button, "The archive is temporarily unavailable"), 404 (erased), forbidden |
| `IncludeArchivedToggle` | in the search page and the filter bar: "Include archived" (default from the setting); the filter chip `Tier: archived` |
| `ArchiveSettingsPage` (Admin > Data > Archive) | flag switch (disabled with a plan hint when not entitled), `after_days` number field (90 to 1825, helper text with example cutoff date), restore cache TTL, last run summary, runs table, manifests table (period, count, size, state), "Run now", storage meter |
| `UnarchiveDialog` | confirm, exempt days (default 90), result toast |
| `ArchivedResultRow` (search results page) | row: key, title, status chip, **Archived** badge (text), match reason ("Matched Jira key ABC-123", "Matched title", "Matched excerpt"), no snippet of body; click opens the restored read-only issue (skeleton while it loads, 503 retry state); results come after hot results under a heading "Archived issues"; the filter bar shows only the facets enabled in the setting, a note "Archived issues match title, keys and source ids only. Open an issue to search its text." |
| `StubSearchSettings` (Admin > Data > Archive, section "What stays searchable") | locked rows (title, Draqen key, source ids, "always on"), switches for assignee, labels, status, project, team, created and closed dates (defaults on), excerpt switch (default off) with number field N (50 to 1000, default 200) and a plain warning that the excerpt is stored as readable text; Save opens a dialog with the rebuild estimate (issues, object reads, estimated cost); `RebuildBanner` shows progress and the previous version in use |
| Migration wizard step "What stays searchable after archive" | owned by F21 (`StubSearchStep`, section 9.1 of F21): same controls and defaults as `StubSearchSettings`, shown only with `archive.manage` and `archive_tiering`; otherwise a read-only summary with the defaults |

Sync store: archived issues are **not** in the local store; opening one uses RTK Query `getIssue(id)` (server), the local `Issue` adapter has no row, so the router resolves by key through `GET /v1/issues/by-key/{key}` (existing) which returns the stub and the full record. Keyboard: all edit shortcuts are inert on an archived issue (the keymap scope `issue.readonly` has only navigation, `Esc`, copy link from the command menu only (no chord) and the command menu); a toast "Archived issues are read-only" appears on a blocked shortcut once per session. i18n keys: `archive.search.*`, `archive.stubsearch.*`, `import.wizard.stubsearch.*`, `archive.badge`, `archive.banner.readonly`, `archive.unavailable`, `archive.include`, `archive.admin.*` (list generated at build per N21). A11y: banner is a `role="status"` region; the badge has text, not colour alone. Responsive: badge truncates last. Shadow DOM: no portals besides the dialog.

## 10. Work units (after first release, draft; not counted by `tools/work-units/build.py`)

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Par |
|---|---|---|---|---|---|---|---|
| F30-U01 | Contract, schemas, error codes, settings and flag registry seeds | api | `contract/archive.yaml`, `internal/archive/api/types.go`, `internal/archive/api/problems.go`, `internal/settings/registry/archive.json` | F04-U01 | section 4 block is the file; spectral lint clean; every `x-permission` exists in the merged catalogue; registry keys load; DTOs generated | S | U02, U14 |
| F30-U02 | Migrations, store, per-table archive inventory, EXPLAIN check | api | `db/migrations/platform/0040_archive_tiering.sql`, `db/migrations/platform/0041_archive_seed.sql`, `internal/archive/store/{manifests,runs,tombstones}.go`, `docs/spikes/reports/f30-table-inventory.md` | F04-U05 F27-I02 | DDL of 06 section 31 up and down on empty and populated DB; RLS tests for 3 tables; trigger `issues_archive_guard` rejects stub writes; inventory lists every table with `issue_id` (35) with a decision; S8 list and sync plans unchanged at 1M rows | L | U03 |
| F30-U03 | Archive object format: frames, index, AES-GCM envelope, writer and reader | api | `internal/archive/object/{frame,index,crypto,writer,reader}.go`, `internal/archive/object/testdata/*` | F27-I47 F27-I50 | golden vectors encode and decode; frame tamper (flip a byte) fails GCM; wrong aad fails; 100 MB object writes with bounded memory (< 64 MB); ranged read returns exactly one frame; data key never logged | L | U02 |
| F30-U04 | Tier job and verification state machine | api | `internal/archive/job/{tier,verify}.go`, `internal/archive/store/stubs.go` | F30-U02 F30-U03 F27-I36 F04-U31 | RULE-1..7 tests: crash after upload, after verify, mid-clear; second delivery resumes; concurrent edit skipped; object store down gives `skipped`; no hot row cleared before `verified`; 20,000-issue run completes in one invocation on the dev DB | L | U05 |
| F30-U05 | Read path: restore-on-read, cache, merge, stub-aware handlers | api | `internal/archive/read/*.go`, `internal/archive/http/{issue,comments,events}.go`, changes in `internal/issues/handlers` behind `issues.port` | F30-U03 F04-U17 F22 | RULE-8 and 19 tests; visibility and security-level predicate on stubs (IDOR tests); tombstoned issue 404; cold p95 and warm p95 recorded (targets in section 11); singleflight collapses 50 parallel reads into one GET; `Cache-Control` header set | L | U04 |
| F30-U06 | Write guard, unarchive, relations and merge rules | api | `internal/archive/unarchive.go`, `internal/archive/http/unarchive.go`, `internal/issues/guard_archived.go` | F30-U05 F04-U09 F04-U13 | RULE-9 and 10: every write path returns 409 `issue_archived`; unarchive restores ids and children, sets exempt window, emits event; trigger blocks raw SQL updates; contract tests | M | U07, U08 |
| F30-U07 | Sync exclusion and scope clamp | api | `internal/sync/providers/issue_tier.go`, `internal/archive/settings_clamp.go` | F30-U02 F17-U14 F17-U31 | bootstrap and Hydrate never return stubs; delta emits tombstone `reason=tiered` once; `sync.scope_days` clamped to `archive.after_days`; leak test (archived content never in a sync packet) | M | U06, U08 |
| F30-U08 | Search, filters, views, counts and relations on stubs | api | `internal/search/archive_scope.go`, `internal/filter/registry_tier.go`, `internal/issues/relations_stub.go` | F30-U02 F07-U02 F07-U12 | `include_archived` on list, search and count; stub matches key and title only; filter `tier:archived`; relation chips resolve stubs; ordering and cursors stable with mixed tiers | M | U06, U07 |
| F30-U09 | Retention, erasure, legal hold, workspace purge, export | api | `internal/archive/erase.go`, `internal/archive/job/rewrite.go`, `internal/archive/export.go` | F30-U04 F22 F21-U21 | RULE-13 and 16: erasure request hides at once and rewrites within 30 days (fake clock); legal hold blocks tier and rewrite; workspace purge deletes all objects; export streams frames; rewrite crash is resumable | L | U10 |
| F30-U10 | Usage metering, plan limits, billing counters | api | `internal/archive/job/meter.go`, `internal/archive/limits.go` | F30-U04 F25-U04 | `archive_bytes`, `archive_issues`, `archive_restores` in `usage_counters`; Free 250 cap counts archived issues; entitlement `archive_tiering` gates settings and runs | S | U09 |
| F30-U11 | Admin UI: Admin > Data > Archive | ui | `src/features/archive/{ArchiveSettingsPage,RunsTable,ManifestsTable,UnarchiveDialog}.jsx`, `src/features/archive/api.js`, `src/features/archive/i18n.en.js` | F30-U01 F26-U21 | all states (loading, empty, error, forbidden, not entitled, flag off); validation 90..1825 with example date; run now disabled during a run; axe clean; keyboard only | M | U12 |
| F30-U12 | Issue UI: badge, read-only view, include-archived toggle, command menu | ui | `src/features/archive/{ArchivedBadge,ArchivedIssueView,IncludeArchivedToggle}.jsx`, `src/features/issues/readonly-scope.js` | F30-U05 F30-U08 F26-U15 | badge on rows, peek, detail, relations, search; edit shortcuts inert with one toast; loading skeleton, 503 retry state, 404 erased state; no local-store write for archived issues; pseudo-locale no truncation | M | U11 |
| F30-U13 | Janitor, verification sampling, alarms, dashboards, runbook | infra | `internal/archive/job/janitor.go`, `deploy/cdk/alarms/archive.ts`, `docs/runbooks/archive.md` | F30-U04 F27-I20 | alarms `ArchiveRunFailed`, `ArchiveVerifyFailed`, `ArchiveRestoreP95High`, `ArchiveLag` in synth; abandoned `writing` objects removed after 6 h; runbook covers object loss and restore from the daily Postgres dump plus object versioning | M | U14 |
| F30-U14 | Fixtures, fakes, contract tests | api | `testdata/archive/*`, `internal/archive/fake/objectstore.go`, `internal/archive/contract_test.go` | F30-U01 F27-I47 | fake object store with fault injection (timeouts, 5xx, partial writes, missing object); every operation of section 4 validated; seed with 10,000 closed issues across 30 months | M | U13 |
| F30-U15 | Integration, security, performance and e2e suites | infra | `tests/archive/*`, `tests/e2e/archive.spec.js` | F30-U05 F30-U06 F30-U07 F30-U08 F30-U09 F30-U12 | scenarios of section 11 green on Floci; tenant isolation across prefixes; cold restore p95 and backfill throughput within targets or S12 amended; e2e: tier, open, badge, unarchive, erase | L | none |
| F30-U16 | External ids table, backfill, lookup API and stub search projection | api | `db/migrations/platform/0042_issue_external_ids_backfill.sql`, `internal/archive/extids/{store,lookup,backfill}.go`, `internal/archive/store/search_projection.go`, `internal/archive/http/by_external_id.go` | F30-U02 F04-U05 | tables 31.9 and 31.10 up and down; unique `(workspace_id, source, external_id)` enforced; backfill from `external_refs` is idempotent on 1M rows and batched; `GET /v1/issues/by-external-id` finds hot and archived issues, case-insensitive, `301` on merged, `409 ambiguous_external_id`; search matches key, title and any external id of a stub, never body text (leak test: a word only in a description never matches an archived issue); `ix_iei_trgm` used by EXPLAIN; tier job writes the projection and keeps ids | M | U17, U18 |
| F30-U17 | Stub search setting, `archive.rebuild_stubs` job, cost estimate | api | `internal/archive/job/rebuild_stubs.go`, `internal/archive/settings_stub_search.go`, `internal/settings/registry/archive_stub_search.json` | F30-U16 F30-U04 F30-U05 | schema 31.11 validated; defaults applied; change bumps `version`, audits and enqueues once per version; facet-only change reads no object (counter test); excerpt on reads each frame once, truncates at N, visibility and tombstone respected; resumable after kill; failure keeps previous version; dry-run estimate matches counts within 5%; erasure deletes the excerpt in the same transaction | M | U18 |
| F30-U18 | UI: archived search results, stub-search settings and rebuild progress | ui | `src/features/archive/{ArchivedResultRow,StubSearchSettings,RebuildBanner}.jsx`, `src/features/archive/search/archived-results.js`, `src/features/archive/i18n.search.en.js` (keys `archive.search.*`, `archive.stubsearch.*`) | F30-U16 F30-U17 F30-U11 F07-U12 | results marked Archived with the match reason, only stub fields, opens read-only restored view; `Include archived` toggle; limited filter list follows the setting (disabled facets hidden, `422` handled); settings section with locked rows, excerpt switch and N field, cost estimate dialog before save, progress banner, all states; axe clean; pseudo-locale | M | none |

Effort by the legend (S 0.5, M 1, L 2 days): 2 S + 10 M + 6 L = **23.0 session-days**, 18 units (U16 to U18 added Nov 20 for D-F30-3). The chain U02 > U03 > U04 > U05 > U06 is the longest inside F30; F30 is not on the global critical path (see `19-build-order.md`).

## 11. Test plan
- Unit: frame codec vectors, crypto aad, state machine transitions, candidate query on edge dates (exactly `after_days`, DST, closed then reopened, trashed), clamp of `sync.scope_days`.
- Contract: OpenAPI conformance for section 4, `include_archived` on list/search/count.
- Integration (Floci, docker): tier 10,000 issues over 30 months; kill the job at each step; object store outage; restore-on-read; unarchive; erasure rewrite; workspace purge; tenant move copy.
- Security: tenant isolation (workspace A cannot read B's prefix even with a forged manifest id); IDOR on archived issue ids; security-level issues stay hidden to non-members; customer visibility; encrypted objects unreadable without the key; bucket policy test; no presigned URL ever issued.
- Performance (targets, **unverified**, S12): cold restore p95 < 800 ms for a 30 KB frame in the same region, warm < 150 ms; backfill >= 20,000 issues per 15-minute invocation; list and sync queries unchanged at 1M issues with 70% stubs.
- Search (D-F30-3): stub found by title, Draqen key, Jira key, Linear identifier, Linear uuid, GitHub and GitLab ref, and by each id of a multi-source issue; case-insensitive; body-only word never matches; excerpt matches only when enabled and only the first N characters; disabled facet gives `422`; visibility and security level respected; erased issue's excerpt gone at once; setting change then rebuild (facet-only reads 0 objects, excerpt reads each once); search latency check in S12 (H9).
- Accessibility: banner, badge, admin page (axe); keyboard-only unarchive.
- i18n: pseudo-locale on all new strings.
- Migration: up/down with 1M-row `issues` (metadata-only column add; candidate index `CONCURRENTLY`).

## 12. Observability
Log fields: `workspace_id`, `run_id`, `manifest_id`, `issues`, `bytes`, `stage`. Metrics: `archive.stub_search_ms` (histogram, key and external-id lookup on stubs), `archive.stub_rebuild_remaining`, `archive.tiered_issues`, `archive.bytes_written`, `archive.restore_ms` (histogram, cold/warm), `archive.restore_errors`, `archive.run_state`. Alarms: `ArchiveRunFailed` (2 consecutive), `ArchiveVerifyFailed` (any, pages), `ArchiveRestoreP95High` (> 1.5 s for 15 min), `ArchiveLag` (candidates older than `after_days` + 7 days, i.e. tiering fell behind), `ArchiveStubRebuildFailed` (rebuild job failed twice). Dashboard: runs per day, backlog, restore latency, object store errors.

## 13. Rollout
Flag `features.archive` default off; entitlement `archive_tiering`; kill switch: instance setting `archive.kill_switch` (stops the jobs and keeps reads working). Order: migrations, deploy read path (stubs cannot exist yet), enable on our own workspace, dry run (`RunOpts.DryRun`: builds and verifies objects but clears nothing, reports counts and bytes), then real run. No backfill beyond the normal daily run (first run may take several days for large workspaces). Docs to update: admin guide, retention policy page, export docs.

## 14. DECISIONS-NEEDED
| ID | Question | Options | Default used in this doc | Impact if wrong |
|---|---|---|---|---|
| D-F30-1 | Name in UI and API | cold archive / `storage_tier` vs reuse "archived" | cold archive and `storage_tier` (avoids clash with user archive `archived_at`) | UI copy and docs rename only |
| D-F30-2 | Archived issues on existing endpoints or separate `/v1/archive/issues/*` | transparent vs separate routes | transparent (UI and SDKs unchanged) | extra routes and a UI branch |
| D-F30-3 | Searchability of archived content | (a) key and title stubs only; (b) also body via an archive search job; (c) keep a slim text index hot | **RESOLVED Nov 20 (owner, binding): (a) extended.** Not full-text searchable at launch. Stubs searchable by title, Draqen key and every external or source id; admin chooses optional facets and an optional short excerpt in the migration wizard (setting `archive.stub_search_fields`); body search only after open and restore | the owner can still revisit (b) or (c) after S12 and usage data; the excerpt (c, limited to N characters) already exists as an opt-in |
| D-F30-4 | Object format | JSONL zstd frames vs Parquet | JSONL frames (point reads) | analytics later needs a converter |
| D-F30-5 | Storage class | S3 Standard vs Standard-IA / Glacier Instant Retrieval after 2 years | Standard; revisit after S12 | small cost only |
| D-F30-6 | Plan gate | all plans vs Plus and above | Plus and above (Free workspaces are capped at 250 issues so nothing to tier); plan gate Plus and above, owner confirmation pending | entitlement row change |
| D-F30-7 | Restore cache location | in-process LRU plus browser cache vs shared cache (Redis) | in-process plus browser | higher cold-hit rate on Lambda; measured by S12 |
| D-F30-8 | Erasure SLA | immediate hide, physical rewrite within 30 days vs synchronous rewrite | per-issue key delete is immediate (crypto-shred); physical reclaim within 30 days; non-current versions at most 30 days and backups at most 35 days (proposals; the legal claim that GDPR allows one month is UNVERIFIED) | legal review |
| D-F30-9 | Dedicated archive bucket per workspace for silo tier | shared bucket with prefix vs bucket per silo | shared with prefix; silo customers may get their own bucket | ADR-013 detail |
| D-F30-10 | Defaults of `archive.stub_search_fields` | all facets on and excerpt off vs all off | facets on (they cost nothing: stub columns already exist), excerpt **off**, N = 200 (owner: default off, N 200) | wizard copy and one seed row |

## 15. Definition of done
- [ ] All 18 units merged; contract, security, performance and e2e suites green; `19-build-order.md` regenerated.
- [ ] S12 report written and the targets in section 11 confirmed or amended.
- [ ] Flag default off verified in the default-off checklist (F27-I44).
- [ ] Erasure, legal hold and workspace purge tested against real object versioning.
- [ ] Cost model section 2.6 updated with measured per-issue sizes.
- [ ] Runbook reviewed; restore drill from backup includes archive objects.

## 16. Amendments to other docs and API shape (AB-14, open until F30 is scheduled)

**Amendments to `data-model/02` and `06`** (listed, not edited here; `06` 31.5 owns the DDL): columns `storage_tier`, `archive_manifest_id`, `archive_offset`, `archive_length`, `tiered_at`, `archive_exempt_until`; table `issues_archive_ptr`; the hot-only candidate index; trigger `issues_archive_guard` and flag `app.archive_restore`; and the LIVE partial indexes of `02` that must gain `storage_tier = 'hot'` (owned by `02`; an open amendment, not an edit).

**API shape.** `include_archived` (section 4) is kept and conflicts in name with `12-api-conventions.md` line 19 (user archive); the conflict is documented, not renamed. `listArchiveRuns`, `listArchiveManifests` and `/by-external-id` paginate with `first/after/nodes/page_info`. `Problem` is the conventions schema by `$ref` (title, `message` instead of `retry_after_s`, `request_id`, `extensions`). Every operation carries `x-rate-limit-cost` and error responses. The OpenAPI fragment of section 4 starts mid-`paths:`; it is read as a fragment under a `paths:` header (comment at its head). **402 vs 422** for the plan gate stays open until conventions X5 (402 `entitlement_required`) is answered.

**F26 enum.** `SyncTombstone.reason=tiered` is an F26 enum change (entry criterion, 1.5; pending amendment). `12-api-conventions.md` line 106 (packet) has no `reason` field (`removes[]` only); the F30 tombstone is a `removes[]` entry with `reason` as an F26 extension.

**Retention classes.** Archive tables are class L with the hold-aware drop (`data-model/06` 14.1, 14.3); `archive_tombstones` and `issue_archive_search` are erasure targets (14.5).
