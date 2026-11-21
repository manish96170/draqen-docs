# UI: Admin / Data: import, sync, export, audit, retention, translation (reviewed)

Pattern (N14 b, Nov 20): settings rows, source badges, draft/publish bar, entitlement locks and permission gates follow design-system 5.37 and `ui/admin.md` section 3; this spec lists only its differences. Full text slimming of the repeated parts is a follow-up (see `review/ui-design/RESOLUTION.md`).
Provenance: Nov 16 answers. Related: `12-api-conventions.md` section 14, ADR-007, ADR-009, `11-data-model.md` 3.11-3.12, 3.16.

## 1. Import wizard (decided; one engine shared with CLI)
| Step | Content |
|---|---|
| 1 Source | Linear, Jira (Cloud; Server/DC via export file), GitHub Issues, CSV |
| 2 Connect | API key / OAuth / file upload; connection test; read-only scopes recommended |
| 3 Scope | Teams/projects/boards to include, date range, open-only toggle, include archived, include attachments/images |
| 4 Mapping | Auto-suggested, editable: users (email match; **placeholder users** created for unmapped people, can be claimed on first login), statuses -> statuses (by category fallback), priorities, issue types, labels, custom fields -> Draqen fields (create new if missing), components/versions, projects/cycles, comments visibility (internal/external) |
| 4b Searchable (shown only with the archive entitlement and `archive.manage`; F30 D-F30-3, Nov 20) | "What stays searchable after archive": title, Draqen key and all source ids (Jira, Linear, GitHub, others) are locked on; optional switches for assignee, labels, status, project, team, created and closed dates (defaults on); optional short excerpt of the description (default off, N default 200, 50 to 1000, stored as readable text); cost note; "Use recommended"; stored as the workspace setting `archive.stub_search_fields` when the job starts (editable later in Settings > Data > Archive; a change rebuilds stubs in the background) |
| 5 Dry run (optional toggle) | Simulated run: counts, warnings (unmapped values, over-limit files, gate conflicts), downloadable report |
| 6 Run | Progress bar by entity, throughput, pause/resume, error list with retry, notification when done; path choice public API vs **private fast path** (default private, `bypass_gates` audited); all items get `origin=imported` and the **"Migrated" label** |
Also: **rollback** (delete everything a job created, with confirmation and impact count; blocked once users edited items unless forced), **incremental re-run** (only changed since last run using `external_refs`), attachments and inline images downloaded and re-hosted, rate-limit aware with backoff, idempotent.
Job history page with logs, stats, re-run, rollback, mapping presets saved for reuse. Every imported issue keeps **all** its source ids (Jira key and id, Linear identifier and uuid, GitHub or GitLab ref); a second import from another source adds ids and never replaces the first; `GET /v1/issues/by-external-id` finds any of them, hot or archived (F21 RULE-57).

## 2. Sync connectors (decided)
| Capability | Notes |
|---|---|
| Linear in / Jira in | Continuous one-way into Draqen via webhooks + `updated_at` polling fallback |
| Out | Draqen -> Linear/Jira using API keys (create/update/comment) for chosen teams/types |
| Two-way | Per mapped **field set** (e.g. status, assignee, comments); each field has an owner side; loop prevention with origin tags in `external_refs` |
| Conflict policy | Admin picks per connector or field set: last writer wins (by timestamp), source wins, Draqen wins, or manual review queue |
| Health | Dashboard: lag, last event, error queue with retry/skip, mapping drift warnings, pause/resume, disable safely |
Items touched by sync keep `origin=synced` and the Migrated label while linked; unlink action available.

## 3. Export (decided)
Full workspace export (JSON + attachments zip to S3 with expiring link; owner/admin only; audited), view export (CSV/JSON/XLSX from any list/saved view respecting the viewer's permissions), **compatible formats** (Linear- and Jira-style CSV for migrating out), **scheduled exports** (to S3/email, with recipient allow-list), **per-team export permissions** (`export.view`, `export.workspace` atoms). Export jobs run in `worker-jobs`, rate-limited, size-capped by plan; customer data redaction option.

## 3a. Local data on devices (Nov 20, D-BDB-8; F17-U45, `browser-database.md` 14-16)
A read-mostly section under Admin > Data that answers "what stays in people's browsers". It does not duplicate the switch: the **toggle lives on Admin > Workspace > Strict data rules** (`ui/admin-workspace.md` 6a) and this section links to it.
| Row | Content |
|---|---|
| Current profile | `Standard` or `Strict data rules` badge; the offline window (`sync.scope_days`), issue cap (`sync.max_issues`), comment cache, `sync.pii_mode` and idle wipe hours with their source badges (workspace value, or "forced by Strict data rules"); editable here only while the policy is off, with `workspace.settings.edit` |
| What is never kept locally | Static list from `browser-database.md` section 2 (tokens, anything above the viewer's access, code diffs, attachments unless the user queued them) |
| Wipe rules | "Always wiped on sign-out, on losing access and on workspace removal. Idle wipe: {n} h." (always-wipe is not a setting, D-BDB-10) |
| Encryption | `Off (device disk encryption applies)` or `On (strict data rules): {active} browsers, oldest key {n} days`; link to the Strict data rules page; plan note when not entitled |
| Export and print | Greyed row "Block exports and printing for this workspace" with a Planned badge (future hook, not built) |
API: `GET /v1/workspace/strict-data-rules` (aggregates) and the settings endpoints already listed in `ui/admin-workspace.md`. Nothing here writes local data.

## 4. Audit log (decided)
Records: admin/config changes (before/after), security events (sign-ins, failures, 2FA changes, key creation, role changes), sensitive access (view-as, exports, internal webhook enabling, elevation, impersonation). UI: filter by actor/action/target/date/IP, search, CSV export, link from any entity to its audit trail. **SIEM stream**: S3 sink, webhook sink, Splunk HEC/Syslog (Enterprise). **Tamper-evident**: append-only table with hash chain (each row stores hash of previous), periodic anchor hash written to S3 Object Lock bucket, verify button. **Retention** per plan (e.g. Plus 1 year, Enterprise configurable up to 7 years); purge jobs respect legal needs; separate from `issue_events`.

## 5. Retention policies
Per workspace/team: deleted items purge delay (default 30 days), closed-issue archive after N days (optional), rule-run and webhook-delivery log retention, notification retention, export file expiry; shows storage use and estimated cleanup before saving; audited.

## 6. Translation and glossary (from ADR-009)
Pages: Providers (Google/AWS/DeepL/LibreTranslate/Bedrock, keys, budget cap, test), Glossary (entries: term, match mode, `keep` or `replace` with per-language text; scope workspace/team/customer; import/export CSV; conflicts view; "applied terms" test tool where admin pastes text and sees the translation with placeholders resolved), Usage (characters per month, cache hit rate), Privacy toggle (disable external providers).

## 7. API
`POST /v1/imports` (+ preview/dry-run/run/pause/rollback), `GET /v1/imports/{id}`, `GET/POST /v1/sync-connectors`, `GET /v1/sync-connectors/{id}/health`, `POST /v1/exports`, `GET /v1/exports/{id}`, `GET /v1/audit-events`, `GET/PUT /v1/retention-policies`, `GET /v1/workspace/strict-data-rules` (read-only here), `GET/POST /v1/glossaries`, `POST /v1/translate/test`.

## 8. Decisions (Nov 16)
Audit hash-chain anchored hourly to an S3 Object Lock bucket (default retention 1 year). Placeholder users do not count as seats until claimed and active. Status: **reviewed**.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Team, Member, Group, Status, Workflow, IssueType, Label, Component, CustomFieldDef, FieldConfig, Setting, Branding, Terminology are synced metadata: after an admin change the delta refreshes them (config epochs), the admin page does not write them locally |
| On demand / RTK Query | admin lists and editors are server-driven RTK Query endpoints (`api` in `defineFeature`); drafts, publish and impact previews are server calls |
| Mutations | admin saves are online-only (not queued), with the effective value and source taken from the response |
| Server fallback | server only |
