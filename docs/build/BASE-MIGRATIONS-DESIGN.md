# Base migrations design note: F03-37, F02-48, F04-U50, F10-92, F14-44

Written Dec 9 2026. Scope: how the five base migration units fit the migration rules before any lane builds them. **This note changes no unit count, size, row or decision.** Proposals are marked PROPOSED and need the owner (section 9). Facts come from the unit rows (`docs/tools/work-units/work-units.csv`), `docs/data-model/01` to `05`, `docs/db/migrations-order.md`, `docs/review/stage1/COUNT-CHANGE-PROPOSAL.md`, `DECISIONS-ANSWERED.md` (B47-2, B47-3, B47-5) and `draqen-api` main `dc2972c` (read-only clone).

Unit ids as the table writes them: `F02:F02-48`, `F03:F03-37`, `F04:F04-U50`, `F10:U-F10-92`, `F14:U-44`. Each row still says "Proposed / awaiting owner approval (Dec 5 2026, A1)" in its title; the counts were confirmed on Dec 5 2026 (HANDOFF, "confirmed merge and move forward"), the row text was not updated. Sizes, split options and the file lists stay as they are.

## 1. What each unit creates
All five are `api`, size L, 2.0 days, level 5 or 6. They create the base tables of one data-model domain and sit between F00 (platform migrations, all merged) and the feature units of the same domain.

| Unit | Lane | Module folder(s) named in the row | Source steps | Tables | Files |
|---|---|---|---|---|---|
| F02-48 | B | `identity` | 01 section 9, steps 2 to 18 | 43 of domain 01 (26 launch, 10 GA, 7 later), without `invitation_shares` and `access_review_items` (F02-02) | 17 |
| F03-37 | B | `wfc` (not in `modules.yaml`, see 4.1) | 03 section 12, steps 1, 3 to 6, 8, 11 to 14 | 25 of domain 03 (18 launch, 6 GA, 1 later); `workflow_gates` without the `gate_type` FK (B47-3) | 10 `.sql` plus a `config.bump` file (see 5) |
| F04-U50 | B | `issues` | 02 section 11, steps 001 to 014 and 002a | 33 (30 launch, 3 GA), without `rich_text_file_refs` (F05-U03) | 15 |
| F10-92 | D | `planning`, `views`, `dashboards`, `analytics`, `docs`, `kb` | 04 section 19, steps 1 to 20, 041a, 041b | 71 of domain 04 (15 launch, 52 GA, 4 later) | 8 in `planning`, the rest spread over five modules |
| F14-44 | D | `service_desk` (not in `modules.yaml`, see 4.1) | 05 section 13, steps 1 to 13 | 40 of domain 05 (23 launch, 17 GA), without `customer_projects`, `email_templates`, `queue_rr_state` | 13 |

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
| F00-U108 (not one of the five) | adds `workflow_gates.gate_type -> gate_types(key)` after F03-37 (B47-3) | DECISIONS-ANSWERED B47-3 |

Any edge that a build order needs must be an explicit dependency in the table (an owner decision, section 9, question 3). Not changed here.

## 3. What exists in `draqen-api` now
- `db/migrations/platform/` has 27 files, `20260101000000` to `20260101000820` (U06 baseline, U58 roles and grants, U67 `partition_classes`, U80 `events_sync_audit`, U105 `config_tables`, U112 `billing_vouchers`, `instance_admin_secrets`, `audit_sinks_verifications`, and others). `20260101000500` is `grantBlockAfter` for the lint (section 4).
- Every other module directory under `db/migrations/` exists with only a `.gitkeep` (58 modules in `modules.yaml`, platform included). **No file of identity, config, issues, planning, views, dashboards, analytics, docs, kb, customers, sla, desk or email is merged yet**, so the first file of each module has no lower bound except the lint format.
- `modules.yaml` has no entry `wfc` and none named `service_desk`. Existing entries and owners: `identity` F02, `config` F03, `issues` F04, `workflow`, `fields`, `gates` F06, `views` F07, `planning` F10, `docs` F12, `kb` F13, `customers` F14, `sla` F15, `desk` and `email` F16, `dashboards` and `analytics` F23. Every module depends on `platform` only.
- The runner order is "module order of `modules.yaml`, then version", expand files before any contract file (`internal/platform/migrate/plan.go`, `load.go`). Module order is the order of declaration. **Timestamps order files only inside one module.**
- U67 (partitions) is merged: `partition_registry` holds `outbox`, `change_log`, `consumer_inbox`, `audit_log`, `audit_payloads` (each with its DEFAULT partition and bootstrap partitions to 2026-12-23 daily and 2027-02 monthly). `20260101000820` added `partition_gate` (one row per partitioned parent) and the function `ops.partition_default_guard()`. The creator runs in every `migrate up` and extends monthly tables 3 months and daily tables 30 days ahead; a failure fails the run. See `docs/runbooks/partitions.md` in `draqen-api`.

## 4. What `migrationlint` enforces
Source: `tools/lint/migrationlint` (rules in `main.go`, `rules*.go`, `git.go`, `tenant*.go`, `grantblock.go`, `policy.go`) and `internal/platform/migrate/parse.go` (the same file checks run in the runner).

Ordering, timestamp and naming rules:
- **File name** `^\d{14}_[a-z0-9][a-z0-9_]*(\.contract)?\.sql$`; the 14 digits must parse as a real `20060102150405` time (HH < 24, MM < 60, SS < 60). Rule `file`.
- **Headers:** `-- +module: <folder name>` must equal the folder; `-- +phase: expand|contract` must equal the file name (`.contract` means contract); `-- +goose Up` required; unknown or repeated markers fail; `-- +release:` must look like `1.4.0`. A contract file has no Down section and must `-- +depends: module@version`.
- **Unique version per module.** Duplicate versions in one folder fail (the lint and the runner agree).
- **`timestamp-order` (with `-base origin/main`):** a new file's version must be greater than every version of its module on base. `merged-file-edited` and `merged-file-removed`: a merged file is never edited or removed. This is the rule that makes the "renumber on rebase" instruction of PARALLEL-LANES section 6 mandatory.
- **`unknown-module`:** a folder under `db/migrations/` that `modules.yaml` does not list fails (this is what `wfc` and `service_desk` would hit). **`stray-file`/loader:** only `.sql` files and `.gitkeep` are allowed in a module folder.
- **Dependencies:** `+depends` may only name a module in the file's own module closure (`modules.yaml` `depends`), and the target must be applied or planned earlier. Today every module depends on `platform` only.

Content rules that shape these five units:
- `expand-*`: no DROP, RENAME, TRUNCATE, LOCK, type change, `SET NOT NULL` or volatile default on an existing table; `ADD CONSTRAINT` on an existing table needs `NOT VALID`; no `UPDATE`/`DELETE` without WHERE; a plain `CREATE INDEX` is allowed only on a table created earlier in the same file, otherwise `CONCURRENTLY` in a `-- +notx` file. `concurrently-in-tx` and `notx-content`: a `-- +notx` file may contain only index creates and drops.
- `tenant-*`: every table with `workspace_id` needs ENABLE and FORCE RLS, a canonical policy on `workspace_id`, `UNIQUE (workspace_id, id)` and composite FKs (`workspace_id` at the same position) to tenant tables. `partition-registry`: a partitioned table needs `INSERT INTO partition_registry` in the tree.
- `grant-block` (files after `20260101000500`): every created table and function needs its own explicit GRANT or REVOKE; no `ALTER DEFAULT PRIVILEGES`. `grant-public`, `grant-role`, `role-privilege`, `role-window`: closed role matrix (DEC-1).
- `function-body`, `unknown-call`, `unsafe-call`, `unclassified`, `policy-alter`, `rls-disable`, `timeout`, `tx-control`: SECURITY DEFINER bodies are analysed fail-closed; ALTER POLICY and RLS disabling are refused; a statement the tokenizer cannot classify is a finding.

Consequences for the units:
- `config.bump` (F03-37 paths) is not a `.sql` file, so the loader would refuse it. It is a marker in the row; it needs a different place or an owner decision (question 6).
- F10-92 `<ts>_extensions_and_helpers.sql` (`CREATE EXTENSION btree_gist`, roles `draqen_rollup` and `draqen_public`) meets the closed role matrix (DEC-1); role creation may be refused or belong to lane A (question 7).
- F14-44 step 5 (`ALTER TABLE issues ADD COLUMN`, in a module other than `issues`) must satisfy `expand-constraint` and the grant block, and it touches F04's table (question 5).

## 5. Module order, the hour-band rule and deferred FKs
Hour bands (PARALLEL-LANES section 6): B 04 to 07, C 08 to 11, D 12 to 15, E 16 to 19, F 20 to 23. The rule gives an owner lane one band per module, and the first rule is "a version strictly greater than the newest of that module on `origin/main`".

Facts that follow from the runner (section 3), and are not in the lane guide:
1. **Cross-module order is `modules.yaml` order, not timestamp.** The hour band cannot make a file in `identity` run after a file in `issues`. The current order is: platform, auth, identity, config, issues, issuedetail, comments, timelog, attachments, richtext, workflow, fields, gates, filter, views, search, issueviews, sortkey, triage, navigation, myissues, home, planning, cycles, releases, docs, collab, kb, customers, sla, desk, email, ..., dashboards, analytics, ...
2. **A deferred FK cannot be added from an earlier module.** F02-48 step 14 (FKs to 02, 03, 04, 05 tables) in module `identity` would run before `issues` and `customers` exist, whatever its timestamp. `+depends` on a later module is refused (not in the closure; the target is not planned earlier). So the FK must live in a file of the module that creates the target (the "later migration" rule), or the modules must be reordered or declare dependencies, or the FK must be a contract file that depends on expand files. Same for F04-U50 step 009, F10-92 `issue_planning_fks`, F14-44 step 2.
3. **Cross-lane module files.** F03-37 (lane B) writes `workflow`, `fields` and `gates` tables (domain 03 statuses, transitions, custom fields), modules owned by F06 (lane C). F10-92 (lane D) writes `views` (F07, C), `dashboards` and `analytics` (F23, F). F14-44 (lane D) writes `sla` (F15, E), `desk` and `email` (F16, E). PARALLEL-LANES says a module belongs to one lane and a lane touches only its own modules. A unit that writes there either breaks that rule or must be re-homed (question 4).

## 6. Proposed timestamps (PROPOSED, needs owner approval)
Rule used: the first free date after the claim PR merges, hour band of the lane that implements the unit, one file per minute in the step order of the data-model migration plan (so SS is `00`), and every module of the unit uses the same time of day. The date `20261210` is a placeholder: the builder checks `origin/main` before committing and uses a later date if a newer file is already merged (the lint refuses otherwise). Later feature units in the same module use a **later date or later hour** than the base unit; a base unit must therefore merge before the first F02-02, F06-01, F14-U-01, F16-U01 style unit of its module.

| Unit | Module | Files | Proposed versions | Notes |
|---|---|---|---|---|
| F02-48 | `identity` | 17 (steps 2 to 18) | `20261210040000` to `20261210041600`, step n at minute n-2 | Step 14 FKs split per section 5 fact 2. F02-02 later continues at a later date. |
| F03-37 | `config` (name of `wfc` is open) | 10 | `20261210050000` to `20261210050900` | If the files must go to `workflow`, `fields`, `gates` (lane C), same times, but the lane problem of section 5 fact 3 applies. |
| F04-U50 | `issues` | 15 (steps 001 to 014, 002a) | `20261210060000` to `20261210061400` | The `CONCURRENTLY` index file is `-- +notx`; U36 `012_issues_restrictive_policy` name clash unresolved. |
| F14-44 | `customers`, `sla`, `desk`, `email` (name of `service_desk` is open) | 13 | `20261210130000` to `20261210131200` | Starts after F04-U50 and F03-37 (step 5 and 12). |
| F10-92 | `planning`, `views`, `dashboards`, `analytics`, `docs`, `kb` | 8 in `planning`, the rest per module | `20261210120000` to `20261210120700` in `planning`; same times in the others | Placed last in domain order. Needs F04-U50 for `issue_planning_fks`. |

Why this works under the rule: the five units write no common module (once the module names are fixed), so no pair can fail `timestamp-order` against another, and different bands cannot collide in a shared module (for example `issues`: lane B 06h, F14-44 step 5 in lane D band 13h would be greater, which is also what the lint needs).

## 7. Partitions (U67) and the base units
- **Partitioned tables in these units:** `issue_events` (02, monthly, first 3 partitions in the unit); in 04 `planning_events`, `dashboard_schedule_runs`, `daily_issue_stats`, `daily_time_stats` and `daily_issue_level_counts` are monthly range partitioned (the other rollup tables of section 12 need the same check by the F10 builder). Domain 05 has no partitioned table named in the docs I read (to be checked by the F14 builder).
- **What each such table must add:** the `INSERT INTO partition_registry` (rule `partition-registry`) with class S, M or L; a DEFAULT partition with ENABLE and FORCE RLS; a `partition_gate` row; and the `ops.partition_default_guard` trigger on the DEFAULT partition (the pattern of `20260101000820`; the lend-EXECUTE note in that file's header applies). `partition_registry` only knows platform tables today, so these are the first non-platform registrations.
- **Bootstrap window:** the two platform daily tables' bootstrap partitions end on 2026-12-23. The base units will merge around that date; their monthly tables get 3 months from the creator on the first deploy. No unit has a date-sensitive bootstrap of its own beyond "first three monthly partitions" (F04-U50), which should be created for the months of the merge date, not hard-coded 2026 months. Open question 8.

## 8. Conflicts and risks across lanes B to D
1. **Module names do not exist** (`wfc`, `service_desk`): the lint fails with `unknown-module`. Fix is a docs row/paths decision plus a lane A `modules.yaml` change, or a rename in the rows. Not done here (shared file and row change).
2. **Deferred FKs** cannot be ordered by timestamp (section 5). Four of the five units have them. Wrong handling shows only when the whole tree is applied on an empty database (a dbtest), not in per-unit CI, so it can pass review and fail at integration.
3. **Cross-lane writes** (section 5 fact 3): three of the five units touch modules of lanes C, E and F. Two lanes then edit one module folder, which `timestamp-order` serialises (second PR must renumber).
4. **One file name per ts per module.** F10-92 and F14-44 name files with the placeholder `<ts>_*.sql`, which also means two builders that pick "now" can collide by second inside one module. Using the proposed minute steps avoids it.
5. **F04 name clash:** F04-U36 names `db/migrations/02/012_issues_restrictive_policy.sql` (an obsolete layout: `02`, three digits, no timestamp) while step 012 of 02 is `reassign_user`. Real names must be `<14 digits>_<name>.sql` under `issues/`; which step wins is the row's own "Missing specification".
6. **Size and review load:** each unit is 15 to 71 tables, 8 to 17 files, in one PR (CLAUDE: one unit per PR). F10-92 is called "the least credible size" in COUNT-CHANGE-PROPOSAL (about 5 days at the U81 rate), with a split listed there. Counts stay.
7. **Order dependence on F00:** F03-37 does not depend on U108 (B47-3) and U108 depends on F03-37; if the owner reverses that, F03-37 waits for F00 units of lane A.
8. **Lane F modules** (`dashboards`, `analytics`) will be written by F10-92 before lane F's F23 units start; F23-U19 and its siblings must wait for F10-92 or the base files must be renumbered. Same for `docs` (F12-U01) and `kb` (KB-01).
9. **Grant block and role matrix:** F10-92 step 1 creates roles; the lint's closed role matrix refuses role creation outside the platform module and `grant-block` demands per-table grants for roles that do not exist yet if the role migration is late.

## 9. OPEN QUESTIONS for the owner
1. **Module names.** Rename `wfc` to the existing modules (`config`, `workflow`, `fields`, `gates`), or add `wfc`; and `service_desk` to (`customers`, `sla`, `desk`, `email`) or add it. Which? (The rows and `modules.yaml` disagree; `modules.yaml` is a shared lane A file.)
2. **Deferred FKs.** Choose: (a) each FK lives in the later module that creates the target, (b) `modules.yaml` order or `depends` is changed so the earlier module may depend on later ones (a cycle between identity and issues is impossible), or (c) one integration module or contract-phase files for all cross-domain FKs. Which, and who owns the FK files of F02-48 step 14 and F04-U50 step 009?
3. **Explicit unit edges.** Should the table get dependencies for the edges in section 2 (F04-U50 after F03-37 and F02-48; F14-44 after F04-U50 and F03-37; F10-92 after F04-U50)? That changes rows and possibly the critical path (28.5 days), so it needs your decision, as B47-5 did.
4. **Cross-lane module writes.** May a unit of lane B, D write into a module owned by lane C, E, F for the base files (one-time, with the module owner's lane told in its DECISIONS), or must the units be split by module owner (a count change), or should the base files be re-homed to the owner lane's hour band?
5. **F14-44 step 5** (columns on `issues`): file in module `issues` (lane B) or in F14's module? It affects who may edit the table definition.
6. **`config.bump`** of F03-37: what is it (a settings epoch bump?) and where does it live, since the loader accepts only `.sql`?
7. **Roles in F10-92 step 1** (`draqen_rollup`, `draqen_public`): created in `platform` by lane A (U58 matrix) or allowed in the `planning` module? The closed role matrix decides, and only lane A touches `platform`.
8. **Partition bootstrap:** one rule for the first three monthly partitions (relative to the migration date, created by the U67 creator, not hard-coded months) and who registers `issue_events` and the 04 tables in `partition_registry` and `partition_gate`?
9. **Date and order of the five claims.** Confirm the order F02-48, F03-37, F04-U50, F14-44, F10-92 and the placeholder date and hours of section 6, or give your own.
10. **Row text.** The rows still say "Proposed / awaiting owner approval (Dec 5 2026, A1)". Update the wording (a row edit) or leave it? No count changes in either case.
