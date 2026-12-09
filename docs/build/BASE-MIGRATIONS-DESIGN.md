# Base migrations design note: F03-37, F02-48, F04-U50, F10-92, F14-44

Written Dec 9 2026, updated the same day after the owner answered questions 1 and 2, approved the defaults for the rest and answered question F (section 9). Scope: how the five base migration units fit the migration rules before any lane builds them. **This note changes no unit count, size, row or decision.** Proposals are marked PROPOSED and need the owner (section 9). Facts come from the unit rows (`docs/tools/work-units/work-units.csv`), `docs/data-model/01` to `05`, `docs/db/migrations-order.md`, `docs/review/stage1/COUNT-CHANGE-PROPOSAL.md`, `DECISIONS-ANSWERED.md` (B47-2, B47-3, B47-5) and `draqen-api` main `20176800` (read-only clone; the earlier findings were re-checked against it; since `dc2972c` only api #132 changed `db/migrations/modules.yaml` and `tools/lint/migrationlint`, section 5.7).

Unit ids as the table writes them: `F02:F02-48`, `F03:F03-37`, `F04:F04-U50`, `F10:U-F10-92`, `F14:U-44`. Each row still says "Proposed / awaiting owner approval (Dec 5 2026, A1)" in its title; the counts were confirmed on Dec 5 2026 (HANDOFF, "confirmed merge and move forward"), the row text was not updated. Sizes, split options and the file lists stay as they are.

## 1. What each unit creates
All five are `api`, size L, 2.0 days, level 5 or 6. They create the base tables of one data-model domain and sit between F00 (platform migrations, all merged) and the feature units of the same domain.

| Unit | Lane | Module folder(s) named in the row | Source steps | Tables | Files |
|---|---|---|---|---|---|
| F02-48 | B | `identity` | 01 section 9, steps 2 to 18 | 43 of domain 01 (26 launch, 10 GA, 7 later), without `invitation_shares` and `access_review_items` (F02-02) | 17 |
| F03-37 | B | `config` (answer 1; row says `wfc`) | 03 section 12, steps 1, 3 to 6, 8, 11 to 14 | 25 of domain 03 (18 launch, 6 GA, 1 later); `workflow_gates` without the `gate_type` FK (B47-3) | 10 `.sql`; the shared helper function `config.bump(ws uuid, kind text)` is created inside the step-1 file (5.6) |
| F04-U50 | B | `issues` | 02 section 11, steps 001 to 014 and 002a | 33 (30 launch, 3 GA), without `rich_text_file_refs` (F05-U03) | 15 |
| F10-92 | D | `planning`, `cycles`, `releases`, `views`, `dashboards`, `analytics`, `docs`, `collab`, `kb` (section 5.1; row lists six) | 04 section 19, steps 1 to 20, 041a, 041b | 71 of domain 04 (15 launch, 52 GA, 4 later) | 8 in `planning`, the rest spread over five modules |
| F14-44 | D | `customers`, `sla`, `desk`, `email` (answer 1; row says `service_desk`) | 05 section 13, steps 1 to 13 | 40 of domain 05 (23 launch, 17 GA), without `customer_projects`, `email_templates`, `queue_rr_state` | 13 |

What else each creates, beyond tables:
- **F02-48:** triggers `trg_bump_authz_version`, `trg_ensure_owner_exists`, the protected-atom triggers; ENABLE and FORCE RLS; the deferred FKs of step 14; the RLS suite of step 17. Also adds the FKs the platform migrations promised: `workspace_id -> workspaces(id)` on `config_epochs` (`20260101000710`) and on the billing and secret tables (`20260101000730`, "added by the identity base unit (F02-48)"), plus `glossaries.team_id` and `user` references (B47-5, OPEN-FK-1 to OPEN-FK-4 of api #84).
- **F03-37:** `resolve_custom_domain()` SECURITY DEFINER function, instance-row policies, the DELETE revoke on `statuses`. Steps 15 and 16 (registry keys, built-in blueprints) are not in this unit. UNVERIFIED in the row: F06-01 may already cover steps 3 to 6.
- **F04-U50:** the three `issues_*` count and guard triggers, partitioned `issue_events` with its first three monthly partitions and UPDATE and DELETE revoked, the security functions of step 013 (`actor_context`, `row_visible`, `level_member_users`, `viewer_scope`), the RLS policies of step 010, indexes of 3.6.1 `CONCURRENTLY` in a `-- +notx` file, the cross-domain FKs of step 009, seeds of system rows.
- **F10-92:** the `draqen_rollup` and `draqen_public` roles and grants (step 1), `btree_gist` exclusion on `cycles`, the acyclic trigger on `project_dependencies`, the `reporting` views and REVOKE writes (step 12), the four `planning.claim_*` functions (step 19), partitioned tables with their first partitions. Not the 13 tables of U-F10-34, U-F10-47, U-F10-52, U-F10-58, F12-U01, F12-U31, F12-U40, KB-01, F23-U19, and not `initiative_issue_labels`.
- **F14-44:** the deferred FKs of step 2, five SECURITY DEFINER and claim functions (step 11), columns on `issues` (step 5, owned by 02, in a separate non-transactional file with `CONCURRENTLY` indexes), an idempotent service desk blueprint JSON in `blueprints` (step 12, a table of F03-37), immutability triggers (step 13).

## 2. Dependencies
Row dependencies (all F00 units listed here are merged in `draqen-api`: U00, U06, U58, U80, U105, U112):

| Unit | Row deps |
|---|---|
| F02-48 | F00:U00, U06, U112, U58 |
| F03-37 | F00:U00, U06, U105, U58 |
| F04-U50 | F00:U00, U06, U58, U80 |
| F10-92 | F00:U00, U06, U58 |
| F14-44 | F00:U00, U06, U112, U58 |

There is **no row dependency between the five units.** The data-model order (`docs/db/migrations-order.md`) is stricter: within a tier the domain order is 01, 03, 02, 05, 04, 06, so the creation order is F02-48, F03-37, F04-U50, F14-44, F10-92, and "an FK whose target is created in a later migration is added by that later migration". The rows leave these edges implicit:

| Edge | Why | Where it is stated |
|---|---|---|
| F02-48 step 14 FKs to 02, 03, 04, 05 tables | "land after the 02, 03, 04 and 05 base units" | F02-48 acceptance |
| F04-U50 step 009 cross-domain FKs | "once the 03, 04, 05 and 06 files exist" | F04-U50 acceptance |
| F14-44 step 5 columns on `issues` | needs `issues` from F04-U50 | F14-44 acceptance |
| F14-44 step 12 blueprint | needs `blueprints` from F03-37 | F14-44 acceptance |
| F10-92 `issue_planning_fks` | FKs from `issues` to cycles, projects, releases | file name in F10-92 paths |
| F00-U108 (not one of the five) | creates `gate_types`; F03-37 adds `workflow_gates.gate_type -> gate_types(key)` itself (decision D, section 9; B47-3 reversed) | section 9, D |

Any edge that a build order needs must be an explicit dependency in the table (decided as the minimal set of 5.5; the rows are not edited here, section 9, B).

## 3. What exists in `draqen-api` now
- `db/migrations/platform/` has 27 files, `20260101000000` to `20260101000820` (U06 baseline, U58 roles and grants, U67 `partition_classes`, U80 `events_sync_audit`, U105 `config_tables`, U112 `billing_vouchers`, `instance_admin_secrets`, `audit_sinks_verifications`, and others). `20260101000500` is `grantBlockAfter` for the lint (section 4).
- Every other module directory under `db/migrations/` exists with only a `.gitkeep` (58 modules in `modules.yaml`, platform included). **No file of identity, config, issues, planning, views, dashboards, analytics, docs, kb, customers, sla, desk or email is merged yet**, so the first file of each module has no lower bound except the lint format.
- `modules.yaml` has no entry `wfc` and none named `service_desk` (rows renamed per section 5.1). Existing entries and owners: `identity` F02, `config` F03, `issues` F04, `workflow`, `fields`, `gates` F06, `views` F07, `planning` F10, `docs` F12, `kb` F13, `customers` F14, `sla` F15, `desk` and `email` F16, `dashboards` and `analytics` F23. Every module depends on `platform` only.
- The runner order is "module order of `modules.yaml`, then version", expand files before any contract file (`internal/platform/migrate/plan.go`, `load.go`). Module order is a depth-first walk of `modules.yaml` in listing order that emits each module's `depends` first (`LoadModules`), so with `depends: [platform]` everywhere it equals the listing order. **Timestamps order files only inside one module.**
- U67 (partitions) is merged: `partition_registry` holds `outbox`, `change_log`, `consumer_inbox`, `audit_log`, `audit_payloads` (each with its DEFAULT partition and bootstrap partitions to 2026-12-23 daily and 2027-02 monthly). `20260101000820_partition_classes.sql` added `partition_gate` (one row per partitioned parent) and the function `ops.partition_default_guard()`. The creator runs in every `migrate up` and extends monthly tables 3 months and daily tables 30 days ahead; a failure fails the run. See `docs/runbooks/partitions.md` in `draqen-api`.

## 4. What `migrationlint` enforces
Source: `tools/lint/migrationlint` (rules in `main.go`, `rules*.go`, `git.go`, `tenant*.go`, `grantblock.go`, `policy.go`) and `internal/platform/migrate/parse.go` (the same file checks run in the runner).

Ordering, timestamp and naming rules:
- **File name** `^\d{14}_[a-z0-9][a-z0-9_]*(\.contract)?\.sql$`; the 14 digits must parse as a real `20060102150405` time (HH < 24, MM < 60, SS < 60). Rule `file`.
- **Headers:** `-- +module: <folder name>` must equal the folder; `-- +phase: expand|contract` must equal the file name (`.contract` means contract); `-- +goose Up` required; unknown or repeated markers fail; `-- +release:` must look like `1.4.0`. A contract file has no Down section and must `-- +depends: module@version`.
- **Unique version per module.** Duplicate versions in one folder fail (the lint and the runner agree).
- **`timestamp-order` (with `-base origin/main`):** a new file's version must be greater than every version of its module on base. `merged-file-edited` and `merged-file-removed`: a merged file is never edited or removed. This is the rule that makes the "renumber on rebase" instruction of PARALLEL-LANES section 6 mandatory.
- **`unknown-module`:** a folder under `db/migrations/` that `modules.yaml` does not list fails (correct for `wfc` and `service_desk`; the rows are renamed, section 5.1). **`stray-file`/loader:** only `.sql` files and `.gitkeep` are allowed in a module folder.
- **Dependencies:** `+depends` may only name a module in the file's own module closure (`modules.yaml` `depends`), and the target must be applied or planned earlier. Today every module depends on `platform` only.

Content rules that shape these five units:
- `expand-*`: no DROP, RENAME, TRUNCATE, LOCK, type change, `SET NOT NULL` or volatile default on an existing table; `ADD CONSTRAINT` on an existing table needs `NOT VALID`; no `UPDATE`/`DELETE` without WHERE; a plain `CREATE INDEX` is allowed only on a table created earlier in the same file, otherwise `CONCURRENTLY` in a `-- +notx` file. `concurrently-in-tx` and `notx-content`: a `-- +notx` file may contain only index creates and drops.
- `tenant-*`: every table with `workspace_id` needs ENABLE and FORCE RLS, a canonical policy on `workspace_id`, `UNIQUE (workspace_id, id)` and composite FKs (`workspace_id` at the same position) to tenant tables. `partition-registry`: a partitioned table needs `INSERT INTO partition_registry` in the tree.
- `grant-block` (files after `20260101000500`): every created table and function needs its own explicit GRANT or REVOKE; no `ALTER DEFAULT PRIVILEGES`. `grant-public`, `grant-role`, `role-privilege`, `role-window`: closed role matrix (DEC-1).
- `function-body`, `unknown-call`, `unsafe-call`, `unclassified`, `policy-alter`, `rls-disable`, `timeout`, `tx-control`: SECURITY DEFINER bodies are analysed fail-closed; ALTER POLICY and RLS disabling are refused; a statement the tokenizer cannot classify is a finding.

Consequences for the units:
- `config.bump` (F03-37 row) is a SQL helper function created inside the step-1 `.sql` file, not a file; the placeholder path `db/migrations/config/config.bump` in the work-unit table was a tool artefact and is dropped from the row text (5.6).
- F10-92 `<ts>_extensions_and_helpers.sql` (`CREATE EXTENSION btree_gist`, roles `draqen_rollup` and `draqen_public`) meets the closed role matrix (DEC-1); role creation may be refused or belong to lane A (decided: lane A creates them, section 9, G).
- F14-44 step 5 (`ALTER TABLE issues ADD COLUMN`, in a module other than `issues`) must satisfy `expand-constraint` and the grant block, and it touches F04's table (decided, section 9, E).

## 5. Module names, module order and deferred FKs (owner answers 1 and 2, Dec 9 2026)

### 5.1 Module names (ANSWERED: rename, do not add)
`modules.yaml` has no `wfc` and no `service_desk`; `unknown-module` is right. The rows' paths are renamed to existing modules, chosen by the tables a migration creates (data-model docs and the feature docs' ownership statements), not by feature id. This note renames only in its own text; the five rows' paths were edited in this PR (row edit done, section 9, A).

| Unit | Module(s) by tables | Tables | Finding |
|---|---|---|---|
| F02-48 | `identity` | all 43 | 01 section 9 names `db/migrations/identity/`. The 01 tables of F01 (`auth_*`, sessions), F19 (`api_keys`, `oauth_*`), F25 (`instance_*`) and F22 (`access_reviews`) have modules (`auth`, `apikeys`, `oauth`, `instance`, `security`) but the row puts them in `identity`; kept, because they are 01 tables created by one base unit and the docs say `identity/`. |
| F03-37 | `config` (owner answer) | all 25 | Includes `workflow_transitions`, `workflow_transition_acl`, `workflow_gates`, `status_visibility`, `status_deletion_plans`, `custom_field_*`, `field_configs`: names that sound like `workflow` and `fields` (F06). They stay in `config` by the owner answer. `workflows`, `statuses` and the two `*_role_defaults` tables are F06-01 (steps 2 and 7), so they go to `workflow`. `setting_defs`, `settings`, `config_epochs`, `config_drafts`, `config_versions` are already in `platform`. |
| F14-44 | `customers` 10, `sla` 13, `desk` 9, `email` 8 (40) | see section 1 | Not one module. F15 doc: "F15 owns SLA policies, calendars, holidays ... (module `sla`); customers and tiers are F14 and the agent desk is F16". F16 section 3.1 puts canned responses, macros, CSAT and presence under the desk, email tables under `email`. `csat` appears in 05 as a service-contract module name but has no `modules.yaml` entry; its three tables go to `desk` (F16 section 3.1). `customers`: `customer_tiers`, `customers`, `customer_health_configs`, `customer_domains`, `customer_contacts`, `customer_requests`, `customer_request_issues`, `customer_notes`, `customer_merges`, `customer_merge_items`. `sla`: `calendars`, `calendar_hours`, `holidays`, `sla_calendar_assignments`, the six `sla_*` policy tables, `issue_sla`, `issue_sla_pauses`, `sla_overrides`. |
| F10-92 | `planning`, `cycles`, `releases`, `views`, `dashboards`, `analytics`, `docs`, `collab`, `kb` | 71 | The row names planning, views, dashboards, analytics, docs, kb. By tables, `cycles` (and `cycle_*`, `member_capacity`) belong to module `cycles` and `versions`, `issue_versions`, `releases` to `releases` (both F11), and `doc_updates`, `doc_snapshots`, `doc_rooms`, `collab_connections` to `collab` (F12). 04 section 19 itself files them under `planning/` (steps 4, 6) and `docs/` (step 15). |
| F04-U50 | `issues` | all 33 | No change. `rich_text_file_refs` (F05-U03) is `richtext`. |

**New modules:** none proposed. Candidates looked at and rejected: `csat` (3 tables, F16, fits `desk`), `presence` (1 table, fits `desk`). Any new entry would be a separate small lane A PR with owner and `depends`; none is listed here.

### 5.2 How the runner orders (re-verified against api `20176800`)
- Order is `modules.yaml` order after a depth-first pass: `LoadModules` visits modules in listing order and emits each module's `depends` first, so **declaring `depends` moves a parent before its child without editing the listing**. Then version inside a module. Today every module depends only on `platform`, so order is the listing order.
- Per-file `-- +depends: module@version` is for contract files only (`parse.go`), and the planner needs the target module in the file's module closure, so it is no way around module order. Contract files are not used for baseline FKs: they run only with `Options.Contract`, are gated by `min_compatible_release`, and a fresh install must have the FK.

### 5.3 FK rule (ANSWERED)
(a) parent first (default): the referenced module sorts earlier, the child module lists it in `depends`, the FK sits in the child's own `CREATE TABLE`. (b) mutual or cyclic references: the FK is added in the later module's own migration as `ALTER TABLE ... ADD CONSTRAINT ... NOT VALID`, then `VALIDATE CONSTRAINT` (the lint already requires `NOT VALID` on an existing table). No contract files.

Analysis: FKs of the tables of the five units (and the F06-01 tables they touch) from `docs/db/schema.json`, tables assigned to modules as in 5.1. The FK graph of the unit modules is **one cycle group** (identity, config, issues, workflow, planning, cycles, docs, customers, sla, email are mutually reachable), so a pure parent-first order does not exist and (b) is unavoidable for some FKs. Counting backward FKs (the child's module sorts before the parent's):
- **R0, no reorder (today's listing): 44 FKs need (b).**
- **R1, proposed minimal reorder: 21 FKs need (b).** R1 is five `depends` declarations that move `config` after `workflow` and `sla`, `sla` after `workflow`, `planning` right after `identity`, `customers` after `config`, `desk` after `email`. An exhaustive search of the ten-module cycle group found no order below 21 backward FKs by count (the optimum is as far from today's order as R1 is), so R1 is the smallest change that gets there. The count is of FKs, not importance.

R1 resulting order of the relevant modules: platform, auth, identity, planning, issues, issuedetail, comments, timelog, attachments, richtext, workflow, sla, config, customers, fields, gates, filter, views, search, issueviews, sortkey, triage, navigation, myissues, home, cycles, releases, docs, collab, kb, email, desk, then the rest as listed today (dashboards and analytics keep their place, after everything they reference).

R1 `depends` to declare (only edges that are forward under R1; each also keeps `platform`): planning [identity]; issues [identity, planning]; workflow [identity, planning, issues]; sla [identity, issues, workflow]; config [identity, issues, workflow, sla]; customers [identity, issues, sla, config]; views [identity, issues, customers]; cycles [identity, issues, workflow]; releases [identity, planning, issues]; docs [identity, planning, customers, cycles]; collab [identity, docs]; kb [identity, issues, releases]; email [identity, issues, customers]; desk [identity, issues, config, customers, email]. These come from the FKs of the tables listed in 5.1 only; FKs of tables of other units (F05, F06 beyond F06-01, F07 to F09, F11 to F13, F15 to F23) may add more edges and must be re-checked when each lands.

**R1 is approved by the owner (Dec 9 2026) and is built in a separate lane A PR; `modules.yaml` is not touched here and no unit count changes. Section 5.5 shows that two of its moves create unit-level circles; R1' is the recommended form.** A reorder shifts the run order of every module after the moved ones.

FK table (groups by module pair; counts from the schema; "R1 reorder needed" says whether option (a) works only because of R1; "writer" is the unit whose module holds the file for (b), that is the later module's unit):

| FKs (child table → parent) | Referencing module | Referenced module | Option under R1 | R1 reorder needed | Option under R0 | (b) file lives in / writer |
|---|---|---|---|---|---|---|
| team_issue_types→issue_types, issue_templates; field_configs, effective_field_configs→issue_types; branding→files; field_change_backups→issues (8) | config | issues | a | yes (config after issues; today also after) | a | none (already ordered) |
| status_deletion_plans, status_visibility, team_issue_types, workflow_gates, workflow_transitions→workflows, statuses (8) | config | workflow | a | yes (workflow before config) | b | R0: `workflow` (F06-01) |
| team_issue_types→sla_policies (1) | config | sla | a | yes | b | R0: `sla` (F14-44) |
| customer_tiers→calendars, sla_policies; customers→sla_policies (3) | customers | sla | a | yes | b | R0: `sla` (F14-44) |
| csat_surveys→email_messages (1) | desk | email | a | yes | b | R0: `email` (F14-44) |
| documents→customers (1) | docs | customers | a | yes (customers before docs) | b | R0: `customers` (F14-44) |
| share_links→customers (1) | views | customers | a | yes | b | R0: `customers` (F14-44) |
| issues→projects, milestones; security_default_rules→projects (3) | issues | planning | a | yes (planning before issues) | b | R0: `planning` (F10-92) |
| project_role_defaults→projects (1) | workflow | planning | a | yes | b | R0: `planning` (F10-92) |
| project_resources→files; projects→issues (2) | planning | issues | **b** | no | a | `issues` (F04-U50) |
| team_role_defaults, project_role_defaults→custom_field_defs (2) | workflow | config | **b** | no | a | `config` (F03-37) |
| issues→statuses (1) | issues | workflow | **b** | no | b | `workflow` (F06-01) |
| teams→workflows (1) | identity | workflow | **b** | no | b | `workflow` (F06-01) |
| domain_join_rules, workspace_members, invitations, groups, view_as_sessions, issue_shares→customers (6) | identity | customers | **b** | no | b | `customers` (F14-44) |
| invitation_shares, issue_shares→issues (2) | identity | issues | **b** | no | b | `issues` (F04-U50); `invitation_shares` is created by F02-02 |
| issues→customers, customer_contacts (2) | issues | customers | **b** | no | b | `customers` (F14-44) |
| issues→cycles (1) | issues | cycles | **b** | no | b | `cycles` (F10-92) |
| issues→intake_sources; comments→email_messages (2) | issues | email | **b** | no | b | `email` (F14-44) |
| customer_requests→email_messages (1) | customers | email | **b** | no | b | `email` (F14-44) |
| cycles→documents (1) | cycles | docs | **b** | no | b | `docs` (F10-92) |
| 18 FKs of platform tables (`settings`, `config_drafts`, ... →`users`, `workspaces`) | platform | identity | **b** | no (platform is always first) | b | `identity` (F02-48), as the platform file headers promise |
| `glossaries`→customers (1) | platform | customers | **b** | no | b | `customers` (F14-44) (B47-5) |

Notes on the table: (1) the table lists only FKs between the five units' tables, the F06-01 tables and platform. FKs to tables that other units create (for example `*→import_jobs`, `*→integrations`, `workflow_gates→gate_types`, `issues→archive_manifests`, `webhooks→oauth_apps`) point at `platform` (F00 units U108 to U111, not merged yet) or at later modules; a child in a non-platform module referencing a platform table is always (a). The ones whose parent is a later module need the same (b) treatment by the unit that creates the parent. (2) `managed_secrets→versions` in the extracted graph is an extraction artefact (a platform table's own version table), not `releases`; the platform migrations already own it. (3) Because the platform runs first, the B47-3 reason "03 is applied before 06" no longer holds in the runner (platform is first, so `gate_types` exists before `config`); once U108 is merged F03-37 could add the `gate_type` FK itself. B47-3 is unchanged here (section 9, question D).

Consequences for the units: F02-48 step 14 shrinks to FKs whose parent is earlier (platform→identity stays in `identity`); F04-U50 step 009 shrinks to the (b) FKs *into* `issues` plus the (a) ones; F10-92 `issue_planning_fks` disappears as a separate file only under full R1 (planning precedes issues, so F04-U50 owns those FKs inline); under R0 and R1' it stays, as the (b) file in `planning` but `issues→cycles` becomes a (b) file in `cycles`; F14-44 step 2 FKs (customers to sla) become inline (a) under R1. Each (b) file is a small `<ts>_fk_<child>_<parent>.sql` in the later module with `NOT VALID` then `VALIDATE`, in one transaction per file (small tables on a fresh install).

### 5.4 Lint rule `fk-module-order` (proposed here; built in api #132, section 5.7)
Fail when a foreign key (inline `REFERENCES` or `ADD CONSTRAINT ... FOREIGN KEY`) in a file of module C references a table created in module P and:
1. P sorts after C in the `LoadModules` order (the runner would apply the child first); or
2. P is not `platform`, P is not C, and P is not in C's `depends` closure (order would then hold only by accident of the listing); or
3. C is `platform` and P is not `platform` (a platform file cannot reference a later module; the FK belongs in P's migration).
The rule needs table-to-module, which `tenants` already tracks per file (`table.file`, `fk.ref`), and the module closure from `migrate.Closure`. A table created in the same module is exempt; an `ADD CONSTRAINT` in P's own file that references a table of an earlier module is fine. Tests: forward FK, backward FK, FK to an undeclared module, FK to `platform`, platform file referencing a module, ALTER in the later module (pass). It is a lane A change in `tools/lint/migrationlint` (not in these units) and its rows would be a new unit or part of an existing lint unit (owner decision, not counted here).

### 5.5 Unit-level order check (found after the approval; read before lane A builds R1)
Each base unit is one PR and every PR applies the whole migration tree on `main` plus its own files. So the file that adds an FK between module M1 and a later module M2 is written by the unit of **M2** (inline in the (a) case, as the later `ADD CONSTRAINT` file in the (b) case) and needs the unit of M1 already merged. The unit order must therefore follow the module order. Modules by unit: F02-48 `identity`; F03-37 `config`; F04-U50 `issues`; F06-01 `workflow` (not one of the five); F10-92 `planning`, `cycles`, `releases`, `views`, `dashboards`, `analytics`, `docs`, `collab`, `kb`; F14-44 `customers`, `sla`, `desk`, `email`.

- **Today's order (R0)** gives the unit order F02-48, F03-37, F04-U50, F06-01, F10-92, F14-44, with no circle. It is the confirmed claim order (decision I) plus F06-01.
- **R1 as proposed makes two circles.** `planning` before `issues` puts F10-92 before F04-U50, but `cycles`, `releases`, `docs` (also F10-92) sit after `issues` and carry FKs into it (F04-U50 before F10-92). `sla` before `config` puts F14-44 before F03-37, but `customers` and `desk` (also F14-44) sit after `config` and carry FKs into it. A circle between two L units cannot be built as one PR each; breaking it means splitting a unit by module, which changes counts.
- **R1' (recommended; keeps R1's idea and the claim order):** R0 plus the two moves that stay inside one unit: `sla` before `customers` (F14-44, removes 3 backward FKs) and `desk` after `email` (F14-44, removes 1). Backward FKs: 44 to 40. The `depends` for R1' are the (a) edges of 5.3 minus the `planning`, `sla` and `config` moves. The 5.3 table still shows every FK; for R1' the rows "R1 reorder needed: yes" for `config` after `workflow`, `config`/`customers` after `sla`, and `issues` after `planning` become option (b) (file in the later module, written by the later unit), except `customers->sla` (stays (a)), `desk->email` (stays (a)).
- If the owner prefers full R1, the cost is a changed claim order and a split of F03-37 or F14-44 and F04-U50 or F10-92 by module (a count change, so an owner decision). **Lane A should wait for the owner's word on R1 vs R1' before opening the `modules.yaml` PR.** This note does not touch `modules.yaml`.

**Minimal explicit dependencies (decision B; listed, rows not edited, because they extend the critical path and the sync session regenerates the tables).** Under R0 or R1':
1. F03-37 after F02-48 (tenant FKs to `teams` and others), and after F00-U108 (decision D; remove F03-37 from U108's dependencies, which is a cycle otherwise).
2. F04-U50 after F02-48 (tenant FKs to 01 tables inside the `issues` create) and after F03-37 (the 8 `config` FKs into `issues` are (b) files written by F04-U50).
3. F06-01 (outside the five) after F03-37 (`*_role_defaults->custom_field_defs`) and after F04-U50 (the `issues->statuses` (b) file lives in `workflow`).
4. F10-92 after F04-U50 and F06-01 (the `workflow->planning` (b) file lives in `planning`).
5. F14-44 after F02-48, F03-37, F04-U50 and F10-92 (the `docs->customers` and `views->customers` (b) files live in `customers`; step 5 `issues` columns; blueprint in `config`).
The result is a chain F02-48, F03-37, F04-U50, F06-01, F10-92, F14-44 of L units; today's rows have only F14-44 after F00-U112. The sync session should regenerate the tables and report the new critical path (28.5 days today) before the edges are written into the rows.

### 5.6 `config.bump` (owner decision on question F, Dec 9 2026)
`config.bump` is a **shared SQL helper function**, not a file and not a version-bump row. Sources: data-model 03 section 3.31 (`config_epochs`: monotonic per-workspace counters for cache invalidation and ETags, bumped in the same transaction as any config change; "`UPDATE config_epochs SET <col> = <col>+1`", row lock, negligible contention) and section 12 step 1 (`0001_languages_settings_registry`: `languages`, `setting_defs`, `config_epochs`, "shared helper functions (`config.bump`, tenant RLS template, `sort_key` collation check)").

**Flag, step 1 of F03-37:** the unit's step 1 is `languages` + `config.bump` + the other shared helpers only. `setting_defs` is F00-U96 and `config_epochs` is F00-U105 (migration `20260101000710`, merged, with the extra `id` column of B46-8); they are not created again.

Decisions (checked against `draqen-api` main `20176800`):

| Point | Decision |
|---|---|
| Where | In the F03-37 step-1 file `languages_registry` (module `config`, one of the 10 `.sql` files). No separate file, no `config.bump` path in the row. The function is created in schema `config`, so the same file needs `CREATE SCHEMA IF NOT EXISTS config` and `GRANT USAGE ON SCHEMA config TO draqen_app, draqen_worker` (precedent: `20260101000500` for `app`, `ops`). Implementation check: `migrationlint` accepts `CREATE SCHEMA` as `platform` uses it; if it refuses outside `platform`, the schema belongs to the small lane A platform migration. |
| Signature | Exactly `config.bump(ws uuid, kind text)`, `RETURNS void`. No reason found for another return type: callers need no value, and the new epoch is read with `SELECT` when needed. |
| Valid kinds | Exactly these eight strings, without the `_epoch` suffix: `fields`, `workflow`, `terminology`, `settings`, `branding`, `regional`, `roles`, `rules`. Evidence: 01 calls `config.bump(ws,'roles')` (data-model 01 section 12 table, F02 section 3), F06 calls `config.Bump(.., "workflow")` and `"fields"`, catalog 03-events says `config.bump(workflow)`, F00 section on `config.Bump` lists "fields,workflow,terminology,settings,branding,regional,roles,rules", and the existing Go helper `internal/platform/config/epochs.go` (`execBump`) accepts the same eight bare strings. The column-name forms (`roles_epoch`) are not accepted. The docs and the Go code agree; no doc uses the suffixed form as an argument. |
| Mapping | A fixed allowlist `CASE kind WHEN 'fields' THEN ... END` with one static `UPDATE` per column (eight statements in the body, as the Go code does), never `format()` or `EXECUTE` with the argument. An unknown kind (including NULL) raises a coded error, `ERRCODE = '22023'` with message `config.bump: unknown epoch kind` (the Go helper's `ErrUnknownEpoch` is the same condition). |
| Body | `UPDATE config_epochs SET <col> = <col> + 1, updated_at = now() WHERE workspace_id = ws`. The table already exists, so the function only updates. Zero rows updated raises a coded error (`ERRCODE = 'P0002'`, `config.bump: no epoch row for the workspace`): `config.Init(ws)` creates the row with the workspace. The Go helper `config.Bump` stays the application path and creates a missing row; the SQL function is for SQL callers (triggers, other functions, migrations) and does not. |
| Security | **SECURITY INVOKER.** The only writer is `draqen_app`: `config_epochs` has `GRANT SELECT, INSERT` and column `UPDATE (fields_epoch ... rules_epoch, updated_at)` for `draqen_app` and nothing for any other role, with ENABLE and FORCE RLS and the policy `ws_isolation` (`workspace_id = nullif(current_setting('app.workspace_id', true), '')::uuid` for USING and WITH CHECK). `draqen_worker` is not a direct writer, but tenant work runs after `SET LOCAL ROLE draqen_app` (it is a member of `draqen_app` with SET and without INHERIT in the role matrix of `20260101000500`), so it is covered. The caller can already update its own workspace row under RLS, so a DEFINER function would only widen the surface. Precedent: `ops.limiter_add_usage` (`20260101000757`, SECURITY INVOKER, EXECUTE for `draqen_app`). Not a definer function, so it is not in the `definerlint` inventory and the owner, `search_path` and `workspace-arg` rules do not apply; the file still sets `SET search_path = pg_catalog, pg_temp` and uses schema-qualified `public.config_epochs` to be safe. |
| Tenant isolation | The row of another workspace cannot be touched: RLS filters the `UPDATE` to the context workspace. The function additionally compares `ws` with `nullif(current_setting('app.workspace_id', true), '')::uuid` and raises a coded error (`ERRCODE = '42501'`) when they differ or the context is empty, so a wrong argument fails loudly instead of silently updating zero rows. |
| Grants | `REVOKE ALL ON FUNCTION config.bump(uuid, text) FROM PUBLIC;` then `GRANT EXECUTE ... TO draqen_app;` (required by the `grant-block` rule of `migrationlint`: every created function states its own privileges). No EXECUTE for `draqen_worker` or `draqen_system` unless a caller appears that cannot `SET ROLE draqen_app`; none is known. |
| Realtime | **Separate, later application-code concern.** The F03-37 row does not mention it. 03 section 3.31 and F03/F06 say a bump emits `workspace.config_changed` through the 06 outbox; that is done by the Go helper (F00 `config.Bump` doc: "emits channel workspace.config_changed") or the calling service in the same transaction, not by the SQL function. The function writes only the counter. |
| Callers | 01 (`roles`), 06 (`rules`), F06 (`workflow`, `fields`), F03 services (`terminology`, `settings`, `branding`, `regional`), blueprint apply (all kinds). All run as `draqen_app` in a workspace transaction. |

Lint notes for the F03-37 step-1 file: `function-body` analysis (no dynamic SQL, only builtins `current_setting`, `nullif`, `now`), `grant-block` (REVOKE PUBLIC and GRANT EXECUTE), `unknown-call` (calls only defined or builtin functions). The F03-37 acceptance gains one check: unknown kind, zero-row and cross-workspace calls fail with the coded errors above, and all eight kinds increment exactly their column.

### 5.7 State after api #132 (docs sync 3, Dec 9 2026)
api #132 (main `20176800`) applied **R1'**, not full R1: in `modules.yaml` only `sla` moved before `customers` and `desk` after `email`; full R1 stays deferred pending the owner. The `fk-module-order` lint rule (5.4) is built in `tools/lint/migrationlint/fkorder.go`. Known gap: FKs written inside `DO` blocks are not checked. An order-pin test covers the first 32 modules. The `depends` edges of full R1 that were not applied are listed in the PR. Everything in 5.3 that says R1 means full R1; R1' counts (40 backward FKs, 5.5) apply to the built order.

## 6. Proposed timestamps (PROPOSED, needs owner approval; updated for sections 5.1 and 5.3)
Confirmed placeholders (decision I). Rule used: the first free date after the claim PR merges (placeholder `20261210`; the builder checks `origin/main` and takes a later date if the module already has a newer file, because `timestamp-order` refuses otherwise), the hour band of the implementing unit's lane for all its modules (decided C: base files may cross lanes, and the lane that owns the module reviews them), one file per minute in step order (SS `00`), the same time of day in every module of one unit. Timestamps order files only inside a module, so the (b) FK files are ordered after the tables they constrain by living in the later module and being newer than its create files. Later feature units in a module use a later date or hour than the base unit, so a base unit merges before the first other unit of its modules.

| Unit | Module | Files | Proposed versions | Notes |
|---|---|---|---|---|
| F02-48 | `identity` | 17 create files (steps 2 to 18, step 14 reduced to the FKs of 5.3) | `20261210040000` to `20261210041600` (step n at minute n-2) | Lane B. Also the (b) files `fk_*_identity` for the 18 platform FKs (after the create files, `...0417` onward). Under R1, `identity` has no (a) parent besides `platform`. |
| F03-37 | `config` | 10 `.sql` (one per step 1, 3 to 6, 8, 11 to 14) | `20261210050000` to `20261210050900` | Lane B, all in `config`. The step-1 file (`...0500`, `languages_registry`) holds `languages`, the helper functions `config.bump`, the tenant RLS template and the `sort_key` collation check (5.6); `setting_defs` is U96 and `config_epochs` is U105, not created here. No file named `config.bump`. The `workflow` role defaults→`custom_field_defs` FKs are written by F06-01 in `workflow`, not in `config` (5.5). |
| F04-U50 | `issues` | 15 (steps 001 to 014, 002a) | `20261210060000` to `20261210061400` | Lane B. (b) files into `issues` (planning→issues, identity→issues): `...0615`, `...0616`. Name clash of F04-U36 `012_issues_restrictive_policy` still open. |
| F14-44 | `customers` (10 tables), `sla` (13), `desk` (9), `email` (8) | 13 steps spread over four modules | `customers` `20261210130000`..; `sla` `20261210131000`..; `desk`/`email` same day; exact minute per step | Lane D owns `customers` (F14); `sla`, `desk`, `email` belong to lane E (F15, F16). Under the module answer this is the largest cross-lane case (decided, section 9, C). (b) files into `customers` (identity→customers 6, issues→customers 2, platform `glossaries`) and into `email` (issues, customers). |
| F10-92 | `planning` (hour 12), then `cycles`, `releases`, `views`, `dashboards`, `analytics`, `docs`, `collab`, `kb` | 8 in `planning`, the rest per module | `20261210120000` to `20261210120700` in `planning`; same times in the others | Lane D. `cycles`, `releases`, `views` are lane C modules; `dashboards`, `analytics` lane F. Under R0 and R1' `planning` follows `issues`, so F10-92 comes after F04-U50 and keeps its `issue_planning_fks` file (5.5). (b) files into `cycles` (issues→cycles) and `docs` (cycles→documents). |

Claim order (confirmed, decision I): F02-48, F03-37, F04-U50, F10-92, F14-44, with F06-01 between F04-U50 and F10-92 (5.5). This is the order R0 and R1' support; full R1 does not (5.5).

## 7. Partitions (U67) and the base units
- **Partitioned tables in these units:** `issue_events` (02, monthly, first 3 partitions in the unit); in 04 `planning_events`, `dashboard_schedule_runs`, `daily_issue_stats`, `daily_time_stats` and `daily_issue_level_counts` are monthly range partitioned (the other rollup tables of section 12 need the same check by the F10 builder). Domain 05 has no partitioned table named in the docs I read (to be checked by the F14 builder).
- **What each such table must add:** the `INSERT INTO partition_registry` (rule `partition-registry`) with class S, M or L; a DEFAULT partition with ENABLE and FORCE RLS; a `partition_gate` row; and the `ops.partition_default_guard` trigger on the DEFAULT partition (the pattern of `20260101000820`; the lend-EXECUTE note in that file's header applies). `partition_registry` only knows platform tables today, so these are the first non-platform registrations.
- **Bootstrap window:** the two platform daily tables' bootstrap partitions end on 2026-12-23. The base units will merge around that date; their monthly tables get 3 months from the creator on the first deploy. No unit has a date-sensitive bootstrap of its own beyond "first three monthly partitions" (F04-U50), which should be created for the months of the merge date, not hard-coded 2026 months. Decided (section 9, H).

## 8. Conflicts and risks across lanes B to D
1. **Module names** (was risk 1): resolved by rename (5.1); the rows' paths still say `wfc` and `service_desk` (rows edited in this PR, section 9, A).
2. **Module order and FKs:** 44 backward FKs under today's order, 40 under R1', 21 under full R1 (which makes unit-level circles, 5.5); each backward FK needs a `NOT VALID` plus `VALIDATE` file in the later module, written by the unit that creates the parent module. Wrong handling shows only when the whole tree is applied on an empty database (a dbtest), not in per-unit CI. The proposed `fk-module-order` lint rule (5.4) would catch it per PR.
3. **Cross-lane writes:** F03-37 now stays in lane B (`config`). F14-44 writes `sla`, `desk`, `email` (lane E), F10-92 writes `cycles`, `releases`, `views` (lane C), `dashboards`, `analytics` (lane F). `timestamp-order` serialises two PRs in one module (the second renumbers).
4. **A `modules.yaml` reorder is shared and global:** it changes the run order of modules between the moved ones and every module that depends on them; any lane's unit tests that apply the whole tree are affected. Lane A should land it before the first base unit merges.
5. **Same-second file names** in one module (placeholder `<ts>`): the minute steps of section 6 avoid it.
6. **F04 name clash:** F04-U36 names `db/migrations/02/012_issues_restrictive_policy.sql` (old layout) while 02 step 012 is `reassign_user`; real names are `<14 digits>_<name>.sql` under `issues/`.
7. **Size and review load:** 15 to 71 tables and 8 to 17 files per PR; F10-92 is the least credible size (COUNT-CHANGE-PROPOSAL). Counts stay. The (b) FK files add files to some units (not rows, not counts).
8. **F00 order:** B47-3 makes U108 depend on F03-37; the runner's order (platform first) would allow the reverse (decided, section 9, D).
9. **Grants and roles:** F10-92 step 1 creates roles; the closed role matrix and `grant-block` apply, and only lane A touches `platform` (decided: lane A creates them, section 9, G).

## 9. Decisions (owner approved the defaults and answered question F, Dec 9 2026)
"Go with defaults" from the owner: every default proposed in the first version of this note is approved, except that the unit-level check of section 5.5 (written after the approval) limits what part of R1 can be built. Nothing below was changed in code; this PR is docs only.

| # | Topic | Status | Decision |
|---|---|---|---|
| 1 | Module names | DECIDED (answered earlier) | Rename, no new module. F03-37 `config`; F14-44 `customers`, `sla`, `desk`, `email`; F10-92 nine modules (5.1). |
| 2 | Deferred FKs | DECIDED (answered earlier) | Parent first via `depends`, else `NOT VALID` + `VALIDATE` in the later module, no contract files (5.3). |
| R1 | Module reorder | DECIDED (approved), **caveat 5.5** | R1 approved, built in a separate lane A PR (`modules.yaml` `depends`); not done here. Section 5.5 shows two moves of R1 (`planning` before `issues`, `sla` before `config`) make the unit order circular; lane A should apply R1' (5.5) unless the owner objects. |
| A | Row path text | DECIDED, done | The five rows' paths are edited in the feature docs (this PR). The counts did not change: `build.py` gives units=1259 problems=0 and 1,468.0 days. The generated `work-units.csv`, `.json` and `19-build-order.md` are not committed (they carry unrelated drift, and only the sync session regenerates them). |
| B | Explicit dependencies | DECIDED: minimal set, listed; only the D edge is in the rows | See 5.5 list. Edge 1 (F03-37 after U108) is written (decision D, critical path unchanged). The other edges (F03-37 after F02-48, F04-U50 after F02-48 and F03-37, F06-01 after F03-37 and F04-U50, F10-92 after F04-U50 and F06-01, F14-44 after F02-48, F03-37, F04-U50 and F10-92) are NOT written: they turn the five units into one chain of L units and the effect on the 28.5-day critical path and the schedule table was not measured with the owner's knowledge. Listed under owner decisions in HANDOFF. |
| C | Cross-lane base files | DECIDED | Base files (baseline only) may be written across lanes. The lane that owns the module reviews them. The (b) FK files are written by the unit of the parent (later) module. |
| D | B47-3 | DECIDED | F03-37 depends on F00-U108 and keeps `workflow_gates.gate_type -> gate_types(key)` itself. **Row edits done (docs sync 3):** `F00:U108` added to F03-37, `F03:F03-37` removed from U108's dependencies (it would otherwise be a cycle), the B47-3 sentences deleted in both rows. `build.py` still gives units=1259, problems=0, 1,468.0 days, critical path 28.5 days (19 units). U108 is lane A's, so lane A must have U108 merged before F03-37 can merge. |
| E | F14-44 step 5 | DECIDED, done in the row path | The `issues` columns of F14-44 step 5 live in `db/migrations/issues/<ts>_alter_issues_service_desk_columns.sql` (module `issues`, reviewed by lane B). |
| G | Roles | DECIDED | Lane A creates `draqen_rollup` and `draqen_public` in a small `platform` migration. **Row edit done (docs sync 3):** the F10-92 row no longer creates roles. `draqen_public` already exists (`20260101000500_roles_and_grants.sql`); only `draqen_rollup` is missing, and lane A creates it in a small `platform` migration (a note in lane A TODO, not a counted unit). |
| H | Partitions | DECIDED | The owning module's base migration registers its partitioned tables (`partition_registry`, `partition_gate`, DEFAULT partition guard). The U67 creator job makes the first three months; no hard-coded month in a base file. |
| I | Claim order, timestamps | DECIDED | Order F02-48, F03-37, F04-U50, F10-92, F14-44 and the placeholders of section 6. |
| J | `fk-module-order` lint | DECIDED | Lane A adds and owns it (5.4). |
| K | Row text | DECIDED, done | "Proposed / awaiting owner approval (Dec 5 2026, A1);" removed from the five row titles. |
| F | `config.bump` | DECIDED (owner, Dec 9 2026) | A shared SQL helper function `config.bump(ws uuid, kind text)` created in the F03-37 step-1 file; SECURITY INVOKER; eight kinds; details in 5.6. |

No owner question remains open from this note. Open items are implementation checks for the builders (5.6: whether `CREATE SCHEMA config` passes `migrationlint` outside `platform`), the remaining dependency edges of B, the `draqen_rollup` platform migration (G) and the choice between R1' (built) and full R1 (5.5, 5.7).
