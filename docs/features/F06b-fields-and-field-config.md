# F06b Custom fields and field configuration

Status: draft for review, split out of F06 in round 3 (DEC-4). Conventions: `features/_CONVENTIONS-v2.md`. Data model owner: `data-model/03-workflow-fields-config.md`. Parent: `features/F06-workflow-fields-gates.md` (F06a); its sections 2 (dependencies), 4 (API contract and OpenAPI fragments for `fields.yaml`), 7 (RULE-39 to RULE-58 for fields), 8.6 to 8.8 (resolver, matrix, lifecycle jobs) and 9.1 (field UI) stay the normative text until the contract files are split at the next version bump.

## 0. Problem, goals, non-goals, alternatives, risks

- **Problem.** Teams need their own fields on issues (a customer id, an environment, a severity), with per-team visibility and required rules, without a schema change and without slowing the issue list.
- **Goals.** Custom fields stored in `issues.custom` JSONB with a typed definition; per-layer configuration (workspace, team) resolved by one fold that the server and the UI run identically (golden vectors); requirements enforced on writes by `CheckChange`.
- **Non-goals at launch.** No SQL-side fold; no per-field expression indexes built by a job (`fields.index_build` deferred); no type conversion, no backfill jobs, no role defaults (later tier); no project or customer layers; field types limited to text, number, date, select, user and checkbox.
- **Alternatives.** EAV table (rejected: list queries and filters need a join per field); one JSONB column per type (rejected: no single place for filters); schema-per-workspace columns (rejected: DDL at runtime); SQL fold (deferred: Go fold plus vectors are enough at 1M issues).
- **Risks.** The Go fold and the TypeScript port diverge (golden vectors guard it); requirements that apply to old issues would block edits (trimmed: new writes only, publish shows a violation count as a warning); a convert job locking a field (later tier).

## 1. Scope after the trim list

- **Launch (6 units):** F06-10, F06-11, F06-12, F06-13, F06-24, F06-25. Field types text, number, date, select, user, checkbox; layers workspace and team; Go fold only; `field_requirement_exemptions`, `block_publish`, `waiting_backfill`, the continuation job and `fields.index_build` do not exist.
- **Later (3 units):** F06-14 (convert, backfill, rollback), F06-15 (role defaults), F06-26 (lifecycle dialogs). Tables `field_change_jobs` and `field_change_backups` ship with F06-14; `field_change_backups` keeps 14 days and up to 1M rows (retention matrix, `data-model/06` 14.1, instance-fixed).
- **Requests to F06a:** the shared contract fragments (`fields.yaml` in F06 4.5), the draft/publish plug-in of F06-05, the requirement failure element `kind=requirement` of `extensions.failures[]` (F06 4.3).

## 10. Work units

Sizes: S <= 0.5 day, M ~ 1-2 days, L ~ 3-4 days. Ids are the stable numeric ids of the former F06 table. Tier tags in the title: `[launch]`, `[later]`.

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| F06-10 | Field resolver, fold, golden vectors [launch] | api | `internal/fieldcfg/{fold,units,resolver,for_actor,missing,defaults}.go`, `testdata/resolver_vectors.json` | F06-01 | RULE-43/44/51/54; the SQL fold is deferred (Go fold only) | L | 02, 03 |
| F06-11 | Effective cache, recompute job, create-config and field-config endpoints [launch] | api | `internal/fieldcfg/{effective_cache,recompute_job}.go`, `internal/fields/http/{create_config,issue_field_config}.go` | F06-10, 01 `FieldMatrix` | RULE-52/53; ETag/304; stale-epoch recompute single-flight test; p95 targets in section 11 | M | 12, 13 |
| F06-12 | Field defs, options, role fields [launch: text, number, date, select, user, checkbox] | api | `internal/fields/{defs,options,typeconfig,valuecheck,archive,usage,}.go`, `internal/fields/http/{list_fields,create_field,get_field,patch_field,put_options,archive_field,restore_field,usage}.go` | F06-01 | RULE-39..42,45,49,50; 200-field limit; `fields.index_build` deferred; type_config validation per type | L | 11, 13 |
| F06-13 | Field config matrix API, cells, validation, publish applier [launch; workspace and team layers; requirements apply to new writes, publish shows a violation count] | api | `internal/fieldcfg/{matrix,cells,validate,publish_apply}.go`, `internal/fields/http/matrix_*.go`, `versions.go`, `restore_version.go`, `role_access.go` | F06-10, F06-12, F3 | RULE-47,48,55..58; every validation code tested; resets delete rows | L | 11 |
| F06-14 | Convert, backfill, rollback jobs [later] | api | `internal/fields/convert/*.go`, `internal/fields/backfill/*.go`, `internal/fields/http/{convert_preview,convert,backfill,job_*}.go` | F06-12, 02 `SystemPatchCustom` | RULE-46..48; compat matrix tests; rollback restores byte-identical values; 100k issue run < 60 s | M | 15 |
| F06-15 | Role defaults API and resolver [later] | api | `internal/fieldcfg/roledefaults.go`, `internal/fields/http/role_defaults_*.go` | F06-12 | RULE-51; member removal hook deletes rows | S | 14 |
| F06-24 | Field catalogue and field editor [launch] | ui | `src/features/admin-fields/{FieldCataloguePage,FieldEditorDrawer,OptionsEditor,TypeConfigForm,RoleDefaultsEditor}.tsx` | F06-19 | all 12 types create/edit (original acceptance criterion, restored in Stage 1 review round 1: text, number, date, checkbox, url, select, multiselect, user, multiuser, issue_ref, project_ref, file, `14-discovery-questions.md` R5.1, answered); the approved launch trim limits the first release to text, number, date, select, user and checkbox, and which unit and release delivers the other six (url, multiselect, multiuser, issue_ref, project_ref, file) is not specified: Missing specification, owner question Q-31; key slug validation; role field toggle; options reorder | L | 25 |
| F06-25 | Field configuration matrix and live preview [launch] | ui | `src/features/admin-fields/{FieldConfigMatrixPage,ScopeSelector,CellEditors,RequiredModePopover,LivePreviewPane}.tsx` | F06-19, F06-24 (types) | scope switching shows source badges; reset to inherited; preview updates < 100 ms; role/customer selector | L | 24 |
| F06-26 | Field lifecycle dialogs [later] | ui | `src/features/admin-fields/{ConvertDialog,BackfillDialog,UsageDrawer,ArchiveConfirm,JobProgressToast}.tsx` | F06-19 | convert preview counts and samples; backfill choices block publish until chosen | M | 25 |
| F06-42 | API: `GET /v1/issues/{id}/field-config?for=menu` projection for the issue menu "More properties" [launch] | api | `internal/fields/http/issue_field_config_menu.go`, `internal/fieldcfg/menu_projection.go` | F06-11, F06-13 | Only visible and editable fields of types select, number, date, user, checkbox are listed; hidden fields never appear (visibility rule); etag stable with `fields_epoch`; bulk intersect helper for several issue types; contract test; customers get an empty list | S | F06-12 |

## 15. Definition of done

- [ ] Launch units merged; every RULE of F06 7 that concerns fields and is not trimmed has a passing automated test referencing its id.
- [ ] Golden vectors identical in Go and TypeScript; `fold.ts` and the Go fold agree on the vector file.
- [ ] Create-config and field-config endpoints meet the p95 targets of F06 11 on the 1M-issue dataset.
- [ ] Axe clean for the catalogue, editor and matrix; pseudo-locale and RTL pass.
