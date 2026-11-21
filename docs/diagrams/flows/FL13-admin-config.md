# FL13 Admin configuration: drafts, blueprints and destructive changes

Features: F06 (workflow, fields, gates), F02 (roles), F03 (drafts, blueprints, settings), F18 (rule publish), F25 (entitlement gating). UI: `ui/admin-workflow.md`, `ui/admin-fields.md`, `ui/admin-access.md`, `ui/admin-workspace.md`, `ui/admin-automation.md`, `ui/admin-teams.md`.

---

## 1. Draft and publish pattern (workflow, fields, roles)

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin
    participant UI as Config editor
    participant API as Drafts API
    participant DB as Postgres
    participant EV as Outbox consumers
    A->>UI: open editor
    UI->>API: GET draft for domain (roles, workflow, fields)
    API->>DB: config_drafts row or create from live, base_version
    A->>UI: edit cells and statuses, undo stack is client side
    UI->>API: PUT draft with expected_version
    API-->>UI: 409 if another admin saved first
    A->>UI: Publish
    UI->>API: POST publish with impact preview confirm
    API->>API: validate (errors block, warnings do not), base_version equals live
    API->>DB: one tx: apply diff, config_versions snapshot and diff, bump epoch, authz_version
    DB-->>EV: config_version.published, role.published or workflow.updated
    EV->>EV: invalidate caches, push Config invalidation to clients
    API-->>UI: 200 published or 409 draft_conflict
```

**What the user sees:** one shared draft per domain, an impact summary (users affected, issues affected, validation errors and warnings), version history with restore; nothing changes for users until publish.

**What the system does:** publish is one transaction; partial publish (`role_ids`) leaves other changes in the draft; entitlement `draft_publish` (Plus and above) otherwise edits go live directly; restore creates a new version, never rewrites history.

**Touches:** tables `config_drafts`, `config_versions`, `config_epochs`, `roles`, `role_permissions`, `workflows`, `statuses`, `workflow_transitions`, `gates`, `custom_field_defs`, `field_config`; events `config_version.published`, `config_version.restored`, `config_draft.discarded`, `role.published`, `workflow.updated`, `status.created|updated|reordered`, `gate.created|updated|deleted`, `field.created|updated`, `field_config.updated`, `authz.invalidated`; permissions `workflow.edit`, `workflow.publish`, `field.config.publish`, `role.publish`, `role.manage`; RULE-26..30 (F02), RULE-1..14, 27 (F06).

---

## 2. Publish validation for a workflow

```mermaid
flowchart TD
    A["Publish workflow draft"] --> B{"1 to 30 live statuses"}
    B -- no --> X["422 workflow.too_many_statuses"]
    B -- yes --> C{"Exactly one default status in triage backlog or unstarted"}
    C -- no --> X2["422 default invalid"]
    C -- yes --> D{"At least one completed and one canceled, duplicate is canceled"}
    D -- no --> X3["422 category invariant"]
    D -- yes --> E{"Strict mode: all non default statuses reachable"}
    E -- no --> X4["422 unreachable status"]
    E -- yes --> F{"Gate types known, config schema valid, entitlement ok"}
    F -- no --> X5["workflow.gate_unknown_type or gate_config_invalid"]
    F -- yes --> G{"Rebinding workflow with issues has status_mapping"}
    G -- no --> X6["409 workflow.unmapped_issues with required_mapping"]
    G -- yes --> H["Commit"]
```

**What the user sees:** inline errors anchored on the offending status or transition with the required fix.

**What the system does:** unknown gate types fail closed at runtime too; `workflow.transition_mode` per team is `strict` or `free`.

**Touches:** tables `workflows`, `statuses`, `workflow_transitions`, `gates`, `team_issue_types`; events `workflow.updated`, `workflow.created`; permissions `workflow.transitions.edit`, `gate.manage`; RULE-1, 2, 8, 12, 27, 29 (F06).

---

## 3. Delete a status with replacement plan

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin
    participant API as Workflow API
    participant DB as Postgres
    participant J as config job
    A->>API: plan deletion of status with replacement per type
    API->>API: replacement live, same workflow, category change needs confirm
    API->>DB: config_references referrers and auto_remap, blockers (SLA policy, default status)
    API-->>A: impact: issues count, rules, views, gates, webhooks to remap
    A->>API: confirm
    API->>DB: status_deletion_plans queued, status_deletion.planned
    J->>J: call each Remapper (rules, views, widgets, gates, field configs)
    loop batches of 500 ordered by id
        J->>DB: move issues incl. archived and trashed, resumable
    end
    J->>DB: last batch tx: statuses.deleted_at, remove edges and ACL and gates, bump epochs
    DB-->>A: status.deleted
    Note over J: On failure status_deletion.failed, status stays live, plan cancelled
```

**What the user sees:** a wizard showing the impact; the status is locked in the editor and hidden from pickers while the plan runs; a notification on completion.

**What the system does:** statuses are never hard-deleted (no DELETE grant); referrers without a registered remapper block the plan; undo after completion is not supported (archive and restore apply to workflows and fields).

**Touches:** tables `status_deletion_plans`, `statuses`, `config_references`, `issues`; events `status_deletion.planned|failed`, `status.deleted`, `issue.status_changed` (via plan), `config_version.published`; jobs `issues.recompute_status_category`, plan job; permission `workflow.status.delete`; RULE-5, 31..36, 59 (F06).

---

## 4. Make a field required with backfill

```mermaid
flowchart TD
    A["Publish field config: required on_create, on_transition or always"] --> B{"Issues in scope missing the value"}
    B -- zero --> P["Publish"]
    B -- some --> C{"Backfill choice"}
    C -- "block_publish default" --> X["422 fields.required_backfill_needed"]
    C -- set_value --> D["Return 202 waiting_backfill, draft stays open and locked"]
    C -- exempt --> E["field_requirement_exemptions rows for those issues"]
    D --> F["Backfill jobs batch set value"]
    F --> G["field.backfill_completed"]
    G --> H["config.publish_continue revalidates and publishes atomically"]
    E --> P
    P --> I["config_version.published and field_config.updated"]
```

**What the user sees:** a dialog asking how to handle N existing issues; a progress indicator while backfill runs.

**What the system does:** a lock on the draft instead of a stuck transaction; revalidation before the atomic publish; `always` required fields cannot be cleared afterwards; type conversion jobs can fail with `field.change_failed`.

**Touches:** tables `field_config`, `field_requirement_exemptions`, `custom_field_defs`, `issues.custom_fields`; events `field.backfill_completed`, `field.type_converted`, `field.change_failed`, `field_config.updated`; jobs `config.publish_continue`; permissions `field.backfill`, `field.config.edit`, `field.convert`; RULE-17, 21, 47, 48 (F06).

---

## 5. Apply a blueprint (creation, draft or merge)

```mermaid
flowchart TD
    A["Choose blueprint: built in, org library, import file or URL"] --> B["Validate: size at most 2 MB, JSON schema draqen.blueprint.v1, exclusion scan, SSRF safe URL"]
    B --> C{"Signature verified or accept_unverified"}
    C -- no --> X["409 signature_required"]
    C -- yes --> D{"Mode"}
    D -- "creation (new workspace)" --> E["Apply all selected parts in workspace create tx, config_versions source blueprint"]
    D -- "existing workspace on Plus and above" --> F["Select items, create blueprint draft with diff and validation"]
    F --> G["Review and publish via config drafts"]
    D -- "below Plus" --> H["Direct apply with merge selection"]
    G --> I["blueprint.applied, one config_version.published per touched domain"]
    H --> I
    E --> I
    I --> J["Failure: blueprint.apply_failed, nothing partial"]
```

**What the user sees:** a preview of what will be created or changed per area (teams, workflows, fields, roles, rules, templates), a merge picker with conflicts, and a final summary.

**What the system does:** forbidden content (users, issues, comments, customers, API keys, OAuth secrets, webhook URLs) is rejected; roles are seeded first and all built-in roles always exist; the apply is atomic per domain.

**Touches:** tables `blueprints`, `blueprint_applications`, `config_drafts`, `config_versions`; events `blueprint.created|exported|imported|archived|applied|apply_failed|update_available`, `config_version.published`, `workspace.created`; permissions `blueprint.apply`, `blueprint.import`, `blueprint.export`, `blueprint.manage`, `blueprint.read`; RULE-3, 33..38 (F03).

---

## 6. Export a blueprint

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin
    participant API as Blueprints API
    participant DB as Postgres
    A->>API: export parts (teams, workflows, fields, roles, rules, templates)
    API->>API: authz blueprint.export
    API->>DB: read live config at published versions
    API->>API: strip users, ids to keys, remove secrets, urls and customer data
    API->>API: build package format and checksum, optional signature
    API->>DB: blueprint.exported, audit
    API-->>A: JSON package download
```

**What the user sees:** a checklist of parts and a downloadable file to import into another workspace.

**What the system does:** uses stable keys instead of UUIDs so references re-resolve on import; checksum shown for the unverified-import confirmation.

**Touches:** tables `blueprints`, `config_versions`; events `blueprint.exported`; permission `blueprint.export`; RULE-33 (F03).

---

## 7. Settings write with scope resolution and lock

```mermaid
flowchart TD
    A["PATCH setting key at scope user, team or workspace"] --> B{"Key in code registry and value matches JSON Schema"}
    B -- no --> X["422 unknown key or invalid"]
    B -- yes --> C{"Exceeds instance_max"}
    C -- yes --> Y["422 value_exceeds_instance_max"]
    C -- no --> D{"Higher scope locked"}
    D -- yes --> Z["409 setting_locked"]
    D -- no --> E{"feature_key entitlement present"}
    E -- no --> W["402 entitlement_required"]
    E -- yes --> F["Authz per category atom, write, bump settings_epoch"]
    F --> G["setting.updated, audit level log or security if sensitive"]
    G --> H["Resolution cache keyed by workspace and epoch invalidated"]
```

**What the user sees:** inherited values with "locked by workspace" hints and per-setting edit rights.

**What the system does:** lock requires `workspace.settings.lock`; user-scope writes go to the user's realtime channel; lowering plans keeps reading defaults for existing data.

**Touches:** tables `settings`, `setting_defs`, `audit_log`; events `setting.updated`, `setting.locked`, `setting.unlocked`; permissions `workspace.settings.edit`, `workspace.settings.lock`, `team.settings.*.edit`; RULE-14..20 (F03).
