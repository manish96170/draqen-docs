# FL16 Company lifecycle: provision, move, suspend, export, delete, restore, support access

Features: F25 section 16 (console and orchestration), F00 section 16 (resolver, router, fence, fleet), F23 (export jobs), 06 section 28 (account state, ban), 01 3.1 (workspace status). Design: `multi-company-deployment.md` sections 4.4, 9, 10. Diagram set: `A11-multi-company-deployment.md`.

---

## 1. Provision a company from a blueprint

```mermaid
sequenceDiagram
  autonumber
  participant OP as Operator in console
  participant API as Instance API
  participant J as tenant.provision job
  participant CP as Control plane
  participant IaC as IaC for silo only
  participant DB as Target database
  participant K as KMS
  participant S as S3
  participant ID as identity.bootstrap_workspace
  OP->>API: create company with name, slug, owner email, blueprint, plan, tier, region, ring
  API->>CP: check slug free and not in quarantine, tier allowed, capacity
  API->>J: enqueue with company id
  J->>CP: reserve placement row, status provisioning, epoch 1, limits from plan
  alt silo
    J->>IaC: create database or instance, proxy, CMK, backups, tags
    IaC-->>J: database reference and secret reference
  else schema
    J->>DB: create schema, DB role, grants
  else pooled
    J->>CP: choose least loaded pooled database accepting new
  end
  J->>DB: run migrations to fleet head, fence row active at epoch 1
  J->>K: create or wrap company data key with workspace id in context
  J->>S: allocate prefix, optional bucket and session policy
  J->>ID: bootstrap workspace, roles, owner invitation, blueprint
  J->>DB: verify own read works and sibling read fails, KMS and S3 round trips
  J->>CP: realm and member index rows, summary row, status active
  J-->>OP: tenant.provisioned, owner invitation sent
```

**What the operator sees:** a progress panel per step; on failure the failed step and a resume or teardown action.

**What the system does:** each step is a checkpoint; retry resumes at the failed step; a half-built silo is torn down only by an explicit action; the company is invisible to the resolver (`404`) until `active`.

**Touches:** tables `control.tenant_placements`, `tenant_limits`, `tenant_databases`, `tenant_realm_index`, `tenant_member_index`, `tenant_summary`, `app.tenant_fence`, `tenant_data_keys`, `workspaces`, `roles`; events `tenant.provisioned`, `workspace.created`, `member.invited`; atoms `instance.tenant.provision`, `instance.workspace.manage`.

---

## 2. Move a company between tiers (state machine of one move)

```mermaid
stateDiagram-v2
  [*] --> planned: operator requests move
  planned --> provisioning: second admin approves
  planned --> aborted: rejected
  provisioning --> copying: target at head
  copying --> verifying: initial copy done, lag small
  verifying --> cutover: counts and checksums equal
  verifying --> copying: drift found, keep streaming
  cutover --> soak: epoch bumped, source fence moved
  cutover --> failed: write pause over hard cap or verify fails
  failed --> aborted: unfreeze source, drop target
  soak --> cleanup: soak hours elapsed
  soak --> rolled_back: rollback requested
  rolled_back --> done: placement flipped back
  cleanup --> done: source rows purged
  done --> [*]
  aborted --> [*]
```

**What the user sees:** during copy nothing; during cut-over a banner "Maintenance, back in a few seconds" and write requests answered `503 tenant_read_only` with `Retry-After`; afterwards nothing.

**What the system does:** zero-downtime procedure and the copy-under-read-only fallback are in guide 9.2; the cut-over is one control-plane transaction (`control.set_placement`) plus fence changes; any request that still reaches the old database fails with `DQ001` and re-resolves.

**Touches:** `control.tenant_moves`, `tenant_placements`, `app.tenant_fence`; events `tenant.move_started|cutover|completed|failed|rolled_back`, `tenant.placement_changed`, `tenant.status_changed`; atoms `instance.tenant.move`.

---

## 3. Suspend, ban and unsuspend

```mermaid
sequenceDiagram
  autonumber
  participant OP as Operator or billing job
  participant API as Instance API
  participant ID as identity.set_workspace_status
  participant CP as Control plane
  participant Z as Authorizer gate
  participant W as Workers and rules
  participant O as Company Owner
  OP->>API: suspend company with reason
  API->>CP: placement status suspended, epoch unchanged
  API->>ID: workspace status suspended with reason, audit in both logs
  ID-->>W: workspace.suspended event, rules and jobs pause with reason
  Z->>Z: data routes return 403 workspace_suspended, billing routes stay open
  Z-->>O: notice page and billing access
  OP->>API: unsuspend after payment or review
  API->>ID: workspace status active
  API->>CP: placement status active
  Note over Z,W: Ban is the licence account state. Same gate, answer 403 account_banned, optional read-only exceptions, no exports unless allowed.
```

**Touches:** `workspaces.status`, `tenant_placements.status`, `workspace_account_state`; events `workspace.suspended`, `tenant.status_changed`, `account.banned|unbanned`; atoms `instance.workspace.manage`, `instance.account.ban|unban`.

---

## 4. Export all data of a company

```mermaid
sequenceDiagram
  autonumber
  participant O as Company Owner
  participant API as api Lambda
  participant J as worker-jobs export
  participant DB as Company placement
  participant S as Exports bucket
  O->>API: request full export
  API->>API: authorize export.workspace, entitlement export_full
  API->>J: enqueue export job with company id and epoch
  J->>DB: open REPEATABLE READ read-only transaction under the company context
  J->>DB: stream tables in FK order, files by manifest
  J->>S: write encrypted archive under exports/company id with the company data key
  J-->>O: notification with download link, presigned GET, 14 days
  Note over O,S: Operator-side export (offboarding, legal request) needs a support grant at level read with company consent.
```

---

## 5. Delete a company: retention, purge, crypto-shredding

```mermaid
sequenceDiagram
  autonumber
  participant O as Owner or operator
  participant ID as identity.request_workspace_deletion
  participant CP as Control plane
  participant J as tenant.delete job
  participant DB as Company placement
  participant K as KMS
  participant S as S3
  O->>ID: request deletion
  ID->>CP: workspace and placement pending_deletion, writes blocked, export offered
  Note over ID,CP: grace window, default 30 days, owner can cancel
  CP->>J: grace over, superadmin executes delete
  J->>DB: optional final export or final snapshot per contract
  alt pooled or schema
    J->>DB: delete company rows in dependency order in batches, drop schema for schema tier
  else silo
    J->>DB: final snapshot, delete instance or project
  end
  J->>S: delete prefix with versions, or the dedicated bucket
  J->>K: shred wrapped data keys, schedule CMK deletion for silo
  J->>CP: status deleted, tombstone with slug hash for 30 days
  J-->>O: tenant.purged and workspace.deleted events
  Note over DB,K: Pooled backups keep the rows until backup retention ends (7 or 14 days). Silo storage encrypted with the company CMK is unrecoverable once the key is deleted.
```

**Touches:** `workspaces.status`, `tenant_placements`, `tenant_data_keys`, `app.tenant_fence` (state deleted); events `workspace.delete_requested`, `tenant.status_changed`, `tenant.key_shredded`, `tenant.purged`, `workspace.deleted`; atoms `workspace.delete`, `instance.tenant.delete`.

---

## 6. Restore one company from backup

```mermaid
flowchart TB
  start["Incident: data lost or corrupted for one company"]
  type{"Placement tier?"}
  silo["Silo: point-in-time restore of the instance into a side instance"]
  pooled["Pooled or schema: point-in-time restore of the shared database<br/>into a side instance"]
  scope{"Part of the data or the whole company?"}
  rows["Row-level repair: dq tenant restore-rows<br/>reads side instance with company id pinned,<br/>writes through bulk path under FORCE RLS"]
  ro["Set placement read only, fence read_only"]
  extract["dq tenant extract: copy company rows of every table<br/>of the tenant-table registry into a staging schema"]
  valid{"Validation: counts, FK integrity,<br/>no foreign company id, files present?"}
  copy["Offer first: restore as a copy company<br/>new workspace id, owner decides"]
  swap["Swap: replace live rows in batches under bumped epoch"]
  derived["Rebuild derived data: search, embeddings, counters, raise sync ids"]
  active["Placement active, notify owners, audit"]
  flip["Swap placement to the restored silo, epoch plus one"]
  start --> type
  type -->|"silo"| silo --> scope
  type -->|"pooled or schema"| pooled --> scope
  scope -->|"part"| rows --> active
  scope -->|"whole, pooled"| ro --> extract --> valid
  scope -->|"whole, silo"| flip --> active
  valid -->|"no"| extract
  valid -->|"yes"| copy
  valid -->|"yes"| swap
  copy --> derived
  swap --> derived --> active
```

**Cross-contamination guards:** the side instance is not reachable by app roles; the restore tool runs as `draqen_restore` (no BYPASSRLS); every inserted row must carry the target `workspace_id` (tool check plus `WITH CHECK`); the fence is `read_only` for the whole operation; a failing guard aborts the step and keeps live data untouched (negative test N7).

---

## 7. Support access: request, consent, session, expiry

```mermaid
sequenceDiagram
  autonumber
  participant OP as Operator
  participant API as Instance API
  participant CA as Company Owner or Admin
  participant S as Support session on api
  participant AU as Audit logs
  OP->>API: request grant with level, scope, hours, reason, ticket
  API->>CA: notification and consent screen
  alt approved
    CA->>API: approve, customer consent true
    API-->>OP: grant active until expiry, max 72 hours, write max 8
  else denied
    CA->>API: deny
    API-->>OP: denied
  else emergency policy on, second admin co-signs
    API-->>CA: all owners notified at once
  end
  OP->>S: open support session with instance token and grant id
  S->>S: actor support, role template by level, scope teams or company
  S->>AU: company audit log and instance audit log, sampled every 5 minutes, every write
  S-->>OP: diagnostics, read or write within scope, never secrets or exports
  API->>API: sweeper closes expired grants, owner can revoke at any time
  API-->>CA: support_access.expired notification
```

**What the company admin sees:** Admin > Workspace security > Support access: active grants, who, level, scope, expiry, a revoke button, and every action taken, listed as "Draqen operator".

---

## 8. Roll out a release across rings and placements

```mermaid
flowchart LR
  build["Build and tests, including negative suite N1 to N14"]
  expand["Fleet expand migrations<br/>ring order, per database streams"]
  alias["Lambda alias canary<br/>traffic shift with alarms"]
  flags["Ring-gated flags:<br/>internal, then early, then standard, then late"]
  soak["Soak time and skew gate"]
  contract["Fleet contract migrations<br/>only when all placements at expand head"]
  rollback["Rollback: alias back, flags off per ring or per company"]
  build --> expand --> alias --> flags --> soak --> contract
  alias -.-> rollback
  flags -.-> rollback
```
