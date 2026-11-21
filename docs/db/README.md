# Draqen database: diagrams and explorer

Everything here is **generated** from the six domain files in [`../data-model/`](../data-model/) (`01`..`06`); those files stay the source of truth. Snapshot: **368 tables, 5256 columns, 706 FK edges (457 tenant composite), 821 indexes** (generated 2026-11-20T15:23:45Z).

## Start here

- **Interactive explorer (offline, one file):** `open docs/db/explorer/index.html` ([`explorer/index.html`](explorer/index.html)). Search, relationship graph, path finder, isolation and lifecycle views, deep links such as `index.html#table=issues`.
- **Diagrams on GitHub:** [overview](er/00-overview.md) then the per-subsystem files below.
- **Reference tables:** one file per domain in [`tables/`](tables/), every table with columns, constraints, indexes, events and atoms.
- [Relationships](relationships.md): cross-domain FK matrix, most referenced tables, tenant FK pattern.
- [EXTRACT-REPORT](EXTRACT-REPORT.md): counts, validation, what could not be parsed.

## Domains

```mermaid
flowchart LR
  identity_access["01 Identity and access<br/>45 tables"]
  issues_core["02 Issues core<br/>32 tables"]
  workflow_fields_config["03 Workflow fields config<br/>35 tables"]
  planning_views_content["04 Planning views content<br/>75 tables"]
  service_desk["05 Service desk<br/>43 tables"]
  automation_integrations_platform["06 Automation integrations platform<br/>138 tables"]
  automation_integrations_platform -->|"45"| identity_access
  automation_integrations_platform -->|"9"| issues_core
  automation_integrations_platform -->|"4"| planning_views_content
  automation_integrations_platform -->|"1"| service_desk
  automation_integrations_platform -->|"2"| workflow_fields_config
  identity_access -->|"2"| issues_core
  identity_access -->|"6"| service_desk
  identity_access -->|"1"| workflow_fields_config
  issues_core -->|"6"| automation_integrations_platform
  issues_core -->|"34"| identity_access
  issues_core -->|"4"| planning_views_content
  issues_core -->|"4"| service_desk
  issues_core -->|"1"| workflow_fields_config
  planning_views_content -->|"4"| automation_integrations_platform
  planning_views_content -->|"52"| identity_access
  planning_views_content -->|"6"| issues_core
  planning_views_content -->|"2"| service_desk
  planning_views_content -->|"1"| workflow_fields_config
  service_desk -->|"6"| automation_integrations_platform
  service_desk -->|"20"| identity_access
  service_desk -->|"17"| issues_core
  service_desk -->|"1"| planning_views_content
  service_desk -->|"7"| workflow_fields_config
  workflow_fields_config -->|"3"| automation_integrations_platform
  workflow_fields_config -->|"12"| identity_access
  workflow_fields_config -->|"10"| issues_core
  workflow_fields_config -->|"1"| planning_views_content
  workflow_fields_config -->|"1"| service_desk
  style identity_access fill:#2563eb,color:#fff,stroke:#fff
  style issues_core fill:#16a34a,color:#fff,stroke:#fff
  style workflow_fields_config fill:#d97706,color:#fff,stroke:#fff
  style planning_views_content fill:#9333ea,color:#fff,stroke:#fff
  style service_desk fill:#dc2626,color:#fff,stroke:#fff
  style automation_integrations_platform fill:#0891b2,color:#fff,stroke:#fff
```

| Domain | Tables | Columns | Diagrams | Reference |
|---|---|---|---|---|
| 01 Identity and access | 45 | 604 | [Tenancy, users and authentication](er/01-identity-access-tenancy-users.md)<br/>[Membership, invitations, organisations, teams](er/01-identity-access-membership-teams.md)<br/>[Permissions, roles, groups](er/01-identity-access-roles-permissions.md)<br/>[Apps, API keys, OAuth, access tools, shares, instance admin](er/01-identity-access-apps-access-tools.md) | [tables](tables/01-identity-access.md) |
| 02 Issues core | 32 | 451 | [Issues, types, counters, assignees, labels, relations](er/02-issues-core-issue-core.md)<br/>[Comments, reactions, mentions, files, attachments](er/02-issues-core-comments-files.md)<br/>[Checklists, worklogs, drafts, events, undo, security levels](er/02-issues-core-worklogs-events-security.md) | [tables](tables/02-issues-core.md) |
| 03 Workflow, fields, config | 35 | 444 | [Workflow engine](er/03-workflow-fields-config-workflow-engine.md)<br/>[Custom fields and field configuration](er/03-workflow-fields-config-custom-fields.md)<br/>[Terminology, blueprints, branding, regional](er/03-workflow-fields-config-blueprints-branding.md)<br/>[Settings, drafts, versions, preferences](er/03-workflow-fields-config-settings-config.md) | [tables](tables/03-workflow-fields-config.md) |
| 04 Planning, views, content | 75 | 1053 | [Projects](er/04-planning-views-content-projects.md)<br/>[Cycles, releases, share links](er/04-planning-views-content-cycles-releases.md)<br/>[Saved views, favorites, recents](er/04-planning-views-content-views-favorites.md)<br/>[Dashboards](er/04-planning-views-content-dashboards.md)<br/>[Analytics rollups](er/04-planning-views-content-analytics.md)<br/>[Documents and collaboration](er/04-planning-views-content-documents.md)<br/>[Knowledge base and planning history](er/04-planning-views-content-knowledge-base.md) | [tables](tables/04-planning-views-content.md) |
| 05 Service desk | 43 | 621 | [Customers, contacts, requests](er/05-service-desk-customers.md)<br/>[SLA policies, calendars, timers](er/05-service-desk-sla.md)<br/>[Canned responses, macros, CSAT](er/05-service-desk-templates-csat.md)<br/>[Email channel, intake, presence](er/05-service-desk-email-intake.md) | [tables](tables/05-service-desk.md) |
| 06 Automation, integrations, platform | 138 | 2083 | [Rules engine and webhooks](er/06-automation-integrations-platform-rules-webhooks.md)<br/>[Integrations and Git](er/06-automation-integrations-platform-integrations-git.md)<br/>[Channel routing and notifications](er/06-automation-integrations-platform-routing-notifications.md)<br/>[Queue, outbox, sync id, idempotency](er/06-automation-integrations-platform-queue-outbox.md)<br/>[Import, sync connectors, export](er/06-automation-integrations-platform-import-sync-export.md)<br/>[Audit, retention, translation, AI, flags](er/06-automation-integrations-platform-audit-retention-platform.md)<br/>[Plans, entitlements, usage, billing](er/06-automation-integrations-platform-plans-billing.md)<br/>[Licences, abuse state, code reviews](er/06-automation-integrations-platform-licensing-code-reviews.md)<br/>[Multi-company control plane](er/06-automation-integrations-platform-control-plane.md) | [tables](tables/06-automation-integrations-platform.md) |

## How to read the diagrams

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

Diagram files are split by subsystem so that each stays under ~25 tables and inside GitHub's Mermaid size limit. If a table has more than 36 columns the diagram shows PK/FK/unique columns first and a `more_columns` line; the full list is in the reference file.

## Multi-tenant key patterns

1. **Tenant key.** Every business table has `workspace_id uuid not null`; the roots are `workspaces` (tenant), global tables (`users`, `auth_identities`, `local_credentials`) and instance-level registries (`plans`, `languages`, `permission_atoms`, `setting_defs`, ...).
2. **Composite tenant FKs.** `FOREIGN KEY (workspace_id, x_id) REFERENCES x (workspace_id, id)`; each parent has `UNIQUE (workspace_id, id)`. Users are referenced through `workspace_members (workspace_id, user_id)`.
3. **RLS.** `USING (workspace_id = current_setting('app.workspace_id')::uuid)` with `FORCE ROW LEVEL SECURITY`; the GUC is set per transaction by `app.set_context(...)` and read without `missing_ok` (fail closed). System-only tables (`SYS-ONLY`) have no tenant policy; instance-level registries are read-only to tenants.
4. **Logical references.** Partitioned append-only logs (`audit_log`, `rule_runs`, `webhook_deliveries`, `notifications`, ...) use logical references (no FK) to non-partitioned parents so partitions can be dropped independently.
5. **Polymorphic references.** `<x>_type` + `<x>_id` pairs (scope targets, subjects, actors) are validated by trigger or service, not by FK.

## Conventions summary (from [`00-conventions.md`](../data-model/00-conventions.md))

- snake_case plural tables, `<singular>_id` FKs, `*_at timestamptz`, booleans `is_/has_`; PK `id uuid` (UUIDv7, app-side); composite PK only for pure join tables.
- Enums are `text` + `CHECK`; JSONB only for custom-field values, documented config blobs and snapshots (each documents its schema and `v` key); rich text is `*_json` + `*_text`.
- Standard columns `created_at`, `updated_at`, `version` on editable aggregates, `archived_at`/`deleted_at` for soft delete, `sort_key text collate "C"` for ordering.
- Append-only high-volume tables are range-partitioned by month on `created_at` (daily for `outbox`, `consumer_inbox`); every FK has an index; keyset paging, no OFFSET.
- Search: `tsvector` generated columns + GIN, trigram for key/title, embeddings only in `embeddings` (pgvector).

## Diagram files

| File | Tables | Relationships | Stubs | Mermaid size (chars) |
|---|---|---|---|---|
| [er/00-overview.md](er/00-overview.md) | 30 central | - | - | - |
| [er/01-identity-access-tenancy-users.md](er/01-identity-access-tenancy-users.md) | 11 | 15 | 2 | 5318 |
| [er/01-identity-access-membership-teams.md](er/01-identity-access-membership-teams.md) | 11 | 39 | 7 | 6080 |
| [er/01-identity-access-roles-permissions.md](er/01-identity-access-roles-permissions.md) | 6 | 15 | 6 | 3543 |
| [er/01-identity-access-apps-access-tools.md](er/01-identity-access-apps-access-tools.md) | 17 | 49 | 10 | 10253 |
| [er/02-issues-core-issue-core.md](er/02-issues-core-issue-core.md) | 13 | 38 | 12 | 6663 |
| [er/02-issues-core-comments-files.md](er/02-issues-core-comments-files.md) | 6 | 18 | 5 | 3915 |
| [er/02-issues-core-worklogs-events-security.md](er/02-issues-core-worklogs-events-security.md) | 13 | 35 | 10 | 7309 |
| [er/03-workflow-fields-config-workflow-engine.md](er/03-workflow-fields-config-workflow-engine.md) | 8 | 24 | 10 | 4741 |
| [er/03-workflow-fields-config-custom-fields.md](er/03-workflow-fields-config-custom-fields.md) | 10 | 22 | 7 | 5053 |
| [er/03-workflow-fields-config-blueprints-branding.md](er/03-workflow-fields-config-blueprints-branding.md) | 10 | 19 | 4 | 4362 |
| [er/03-workflow-fields-config-settings-config.md](er/03-workflow-fields-config-settings-config.md) | 7 | 14 | 5 | 4179 |
| [er/04-planning-views-content-projects.md](er/04-planning-views-content-projects.md) | 12 | 23 | 4 | 5925 |
| [er/04-planning-views-content-cycles-releases.md](er/04-planning-views-content-cycles-releases.md) | 9 | 30 | 12 | 6840 |
| [er/04-planning-views-content-views-favorites.md](er/04-planning-views-content-views-favorites.md) | 10 | 18 | 3 | 4463 |
| [er/04-planning-views-content-dashboards.md](er/04-planning-views-content-dashboards.md) | 7 | 13 | 5 | 3904 |
| [er/04-planning-views-content-analytics.md](er/04-planning-views-content-analytics.md) | 9 | 0 | 0 | 3529 |
| [er/04-planning-views-content-documents.md](er/04-planning-views-content-documents.md) | 14 | 30 | 7 | 7177 |
| [er/04-planning-views-content-knowledge-base.md](er/04-planning-views-content-knowledge-base.md) | 14 | 22 | 4 | 6680 |
| [er/05-service-desk-customers.md](er/05-service-desk-customers.md) | 11 | 31 | 11 | 6990 |
| [er/05-service-desk-sla.md](er/05-service-desk-sla.md) | 13 | 24 | 5 | 6049 |
| [er/05-service-desk-templates-csat.md](er/05-service-desk-templates-csat.md) | 8 | 20 | 6 | 4672 |
| [er/05-service-desk-email-intake.md](er/05-service-desk-email-intake.md) | 11 | 29 | 11 | 7115 |
| [er/06-automation-integrations-platform-rules-webhooks.md](er/06-automation-integrations-platform-rules-webhooks.md) | 16 | 18 | 5 | 8243 |
| [er/06-automation-integrations-platform-integrations-git.md](er/06-automation-integrations-platform-integrations-git.md) | 13 | 24 | 7 | 7530 |
| [er/06-automation-integrations-platform-routing-notifications.md](er/06-automation-integrations-platform-routing-notifications.md) | 12 | 19 | 5 | 5463 |
| [er/06-automation-integrations-platform-queue-outbox.md](er/06-automation-integrations-platform-queue-outbox.md) | 10 | 4 | 1 | 3211 |
| [er/06-automation-integrations-platform-import-sync-export.md](er/06-automation-integrations-platform-import-sync-export.md) | 15 | 31 | 6 | 8780 |
| [er/06-automation-integrations-platform-audit-retention-platform.md](er/06-automation-integrations-platform-audit-retention-platform.md) | 19 | 16 | 5 | 7861 |
| [er/06-automation-integrations-platform-plans-billing.md](er/06-automation-integrations-platform-plans-billing.md) | 19 | 17 | 1 | 7641 |
| [er/06-automation-integrations-platform-licensing-code-reviews.md](er/06-automation-integrations-platform-licensing-code-reviews.md) | 14 | 20 | 7 | 8958 |
| [er/06-automation-integrations-platform-control-plane.md](er/06-automation-integrations-platform-control-plane.md) | 20 | 29 | 6 | 10556 |

<!-- regen:start -->
## Regenerate

Every file in this folder except the scripts is generated. After any change to `docs/data-model/0[1-6]-*.md`:

```bash
bash docs/db/build.sh                 # extract -> diagrams -> explorer -> validations
bash docs/db/build.sh --no-validate    # skip Mermaid and Playwright checks
```

| Step | Script | Output |
|---|---|---|
| 1 | `extract.py` (Python 3 stdlib) | `schema.json`, `EXTRACT-REPORT.md` |
| 2 | `generate_diagrams.py` | `README.md` (this index), `er/*.md`, `tables/*.md`, `relationships.md` |
| 3 | `build_explorer.py` (inlines `explorer-src/`) | `explorer/index.html` (one offline file) |
| 4 | `validate_mermaid.py`, `test_explorer.js` | Mermaid syntax check of every block (mermaid-cli via `npx`), Playwright test and screenshots in `screens/` |

Needs Python 3 and, for validation only, Node with `npx` (mermaid-cli, Playwright) and a Chrome/Chromium. The extractor never edits `docs/data-model/`. Read `EXTRACT-REPORT.md` after a run: it lists tables without columns, dangling FKs, duplicates and everything that was inferred rather than stated.
<!-- regen:end -->
