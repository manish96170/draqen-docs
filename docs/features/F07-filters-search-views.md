# F07 Filters, query language, search, saved views, command menu (feature doc v2)

Status: ready for review. Feature IDs: F2 (filters), F4/F12 (AST + text query language, two-way builder), F5 (search), F9 (saved views), F10 (command menu data). Written to `features/_CONVENTIONS-v2.md`. Sources read: `data-model/00-conventions`, `01` 4.4, `02` 3.6, 3.15, 5, 6, `04` 8-10, `05` 7.2, `99-reconciliation`, `12-api-conventions` 4-5, ADR-008/010/012, `15-performance-budget`, `16-editions-and-plans`, `ui/views-search-home`, `ui/issue-list`, `ui/shell`, `08-keyboard-shortcuts`, `14-discovery-questions` R5.5, catalogues and addenda 01-06.

## 1. Summary and scope

One filter AST is the single language of the product. It is the REST `filter` parameter, the saved-view `filter`, the customer visibility filter, the webhook/rule/dashboard filter and the input of the text query language. This feature delivers:

1. **Filter AST v1** (JSON schema already in `04` 9.7; this doc fixes semantics, null rules, relative dates, custom fields, `some/every/none`, limits, per-entity registry).
2. **AST -> SQL compiler** (Go, `internal/filter`) that always composes the non-removable visibility predicate (01 4.4: tenant, L1 team, L1b security level, L1c org, L2 member type, L3 permissions; 02 6.2 customer layer) and emits index-friendly SQL.
3. **Text query language** (grammar, parser, printer, error hints, autocomplete metadata), implemented **twice** (Go server in `internal/querylang`, JS client in `packages/query-lang`) and kept identical by a **conformance suite** (`contract/conformance/query/`).
4. **Search**: FTS (`simple` config, weights A/B/C; **prefix tsquery for titles and quick search, no trigram on titles**, Spike patch (Nov 19), S8 H9), key shorthand, operators, inline `@` filters, deep search incl. comments honouring internal/external visibility, 500 cap, snippets, recents; multi-entity (issues, projects, documents, customers, users, views).
5. **Views** for `issue`, `project`, `customer`: scopes, sharing, share links, subscriptions + matcher, pins, versions, system views seeding, `/items`.
6. **Command menu data providers** (prefix search `i p u t l f d v c`) and recents.
7. **Keyset pagination** for every ordering of every list that uses the compiler.
8. **Local query engine contract** (JS, Web Worker) per ADR-012: same AST, same comparators, deterministic fallback to the server.
9. UI: filter builder, query editor, views list, search page, command menu, view subscribe/share/pin/version dialogs.

Out of scope: semantic/NL search (`search.semantic`, entitlement `ai`; interface hook only, section 8.9), attachment text search backend (extractor is 02 `files.extract_text`, Phase 2; contract and flag included, launch off), KB article search (`kb.read`; owned by 04 section 14, only surfaced in command menu through a provider), dashboards widget engine (04 12; consumes `filter.Compile`), rules engine conditions (F-automation consumes `filter.Evaluate` Go port, section 8.2.4), issue list rendering (F1/F2 list UI consumes this feature's engine), OpenSearch engine (pluggable interface only, ADR-001).

Launch scope: everything above except attachments text search and semantic search.

Links: `ui/views-search-home.md`, `ui/issue-list.md`, `ui/shell.md`, ADR-008, ADR-010, ADR-012, `data-model/04` 9-10, `data-model/02` 3.6, 5, 6, `data-model/01` 4.4.

## 2. Dependencies

### 2.1 Consumed
| Module | Interface | Assumption |
|---|---|---|
| 01 `authz` | `authz.Plan(actor, atom) Plan`, `authz.SQL(plan, alias string, cols authz.Cols) (frag string, args []any)`, `authz.Can(ctx, actor, atom, scope) bool`, `authz.Snapshot(ctx, actor) Snapshot` (team ids, group ids, role ids, `member_type`, `customer_id`, `level_override`) | The fragment is a parenthesised boolean over alias `i` using positional placeholders `$n` starting at 1 and returns `args`; `authz.SQL` already includes L1, L1b, L1c, L2, L3 for issues; for other entities the same function with the entity's atom (`project.read`, `doc.read`, `customer.read`, `member.read`, `view.read`). |
| 02 `issues` | table `issues` columns of R5/R6, indexes 1-36 (02 3.6.1), `comments.search`, `files.extracted_search`, `team_key_aliases` (01 R13), `external_refs` (moved keys) | Index names as 02 section 3.6.1 numbering. Customer layer SQL of 02 6.2 is produced by `customers.VisibilityFilter(ctx, tx, customerID)` (F14/05) and the F00 `visibility.Composer`; F04 does not provide `issues.CustomerPredicate`. |
| 03 `fields` | `fields.Defs(ctx, ws) []CustomFieldDef` (id, key, type, options, `is_indexed`, `schema_version`), `fields.CanViewField(snapshot, key)`, `fields.IndexedExpr(ws, defID) (exprSQL string, ok bool)` | Cached per `config_epochs` bump. |
| 03 `settings` | `settings.Get(ws, key)` for `customers.visibility_mode`, `customers.hide_label_id`, `security.show_hidden_counts`, workspace timezone (`workspace_regional.timezone`) | |
| 04 data | tables `saved_views`, `saved_view_versions`, `saved_view_shares`, `saved_view_subscriptions`, `saved_view_subscription_seen`, `saved_view_pins`, `share_links`, `favorites`, `recent_items`, `recent_searches`, `planning_events` | DDL not redefined here; column requests in 3.2. |
| 05 `customers` | `customers.visibility_filter` (AST), `customers.search`, tiers | |
| 06 platform | outbox writer `events.Emit(ctx, tx, evt)`, `jobs.Enqueue`, entitlements `entitlements.Has(ws, key)`, rate-limit cost API `ratelimit.Cost(ctx, n)`, notification type `view_match` (S12), `audit.Write` | |
| F26 `sync-engine` (UI) | store entities (section 9.4), `syncStore.select*`, worker host, mutation queue | This doc defines the query-engine contract (section 8.10) F26 hosts. |
| F-ui-kit | `VirtualList`, `Popover`, `Combobox`, `Dialog`, `useShortcut`, `useI18n` | |

### 2.2 Provided (Go; signatures frozen for parallel work)
```go
package filter // internal/filter

type Entity string // "issue" | "project" | "customer"
type AST = map[string]any // decoded filter-ast.v1 document; never mutated after Normalize

type Ctx struct {
    WorkspaceID uuid.UUID
    Actor       authz.Actor          // viewer; "me" resolves to Actor.UserID (subscriber for matcher)
    Snapshot    authz.Snapshot
    Now         time.Time            // pinned per request; relative dates resolve against it
    TZ          *time.Location       // workspace timezone
    Fields      fields.Defs          // custom field defs (key -> id,type)
    Mode        Mode                 // ModeList | ModeVisibilityFilter | ModeMatcher
}

func Validate(ctx Ctx, e Entity, ast AST) (Normalized, []Problem)           // registry + limits + permission checks
func Normalize(ast AST) AST                                                  // canonical form (section 4.7)
func Compile(ctx Ctx, e Entity, n Normalized, vis authz.Fragment) (Compiled, error) // vis is REQUIRED (zero value => ErrNoVisibility)
func CompileOrder(e Entity, o Ordering) (OrderSQL, error)
func Keyset(o OrderSQL, cur *Cursor, dir Direction) (where string, args []any, err error)
func Evaluate(ctx context.Context, ec EvalCtx, e Entity, n Normalized, row Snapshot) (bool, error) // Go port (implemented, api #272); ErrIndeterminate when the result is Unknown
func EvaluateTri(ctx context.Context, ec EvalCtx, e Entity, n Normalized, row Snapshot) (Tri, error) // same, returns the Tri
func Prefilter(e Entity, n Normalized) func(row Snapshot) Tri                // necessary-condition filter for the view matcher; takes an Entity (api #272)
// EvalCtx carries the viewer access Ctx, Viewer, Resolver and RelCtx; NewEvaluator validates once and evaluates many snapshots.

type Compiled struct { Where string; Args []any; NeedsJoins []string; Plan PlanInfo } // Where includes tenant + visibility + user filter
type PlanInfo struct { TeamIDs []uuid.UUID; Constraints []Constraint; Risky bool; ExistsCount int }

package querylang // internal/querylang
func Parse(src string, o ParseOpts) (ast filter.AST, errs []Diag, warns []Diag)
func Print(ast filter.AST, o PrintOpts) string                                // canonical text, parse(print(x)) == Normalize(x)
func Complete(src string, caret int, ctx CompleteCtx) []Suggestion            // grammar-aware completions (field/op/value slots)

package search // internal/search
type Searcher interface { Search(ctx context.Context, a authz.Actor, r Request) (Response, error) }   // Postgres impl; OpenSearch/semantic later
type Recents interface { RecordSearch(...); ListSearches(...); Touch(...); ListItems(...) }

package views // internal/views
func SeedSystem(ctx context.Context, tx pgx.Tx, teamID uuid.UUID, keys []string) error  // idempotent on system_key (04 9.1)
func RunItems(ctx context.Context, a authz.Actor, v View, page PageReq) (Page, error)    // always viewer's predicate, never the owner's
```
Events emitted (catalogue names): `view.*` (section 5). Realtime: `View` model on `ws`/`user` channels (events.md 7).

JS packages (provided to F26, F1/F2 lists, dashboards, rules UI): `@draqen/query-lang` (`parse`, `print`, `complete`, `normalize`, `validate`), `@draqen/query-engine` (`createEngine`, section 8.10), both in `draqen-ui/packages/`, no DOM dependency.

## 3. Data

### 3.1 Tables used (all owned elsewhere, read/written through the owner's contract)
| Table | Owner (file, section) | Use |
|---|---|---|
| `saved_views`, `saved_view_versions`, `saved_view_shares`, `saved_view_subscriptions`, `saved_view_subscription_seen`, `saved_view_pins` | 04 9.1-9.6 | **This feature is the sole writer** (04 declares the schema, F07 owns the code). |
| `share_links` (`target_type='view'`) | 04 8.1 | created/revoked through `/v1/views/{id}/share-links`; resolution is 01's `auth.resolve_share`. |
| `favorites`, `recent_items`, `recent_searches` | 04 10.1-10.3 | recents + search recents writer is this feature; favorites writer is F-shell (`/v1/me/favorites`), read for command menu `f`. |
| `issues`, `comments`, `issue_labels`, `issue_assignees`, `issue_components`, `issue_relations`, `issue_subscribers`, `mentions`, `issue_shares`, `labels`, `files` | 02 / 01 | read (compiler targets 02 6.1). |
| `projects`, `milestones`, `cycles`, `documents`, `versions` | 04 | read (project filter fields, project/doc search). |
| `customers`, `customer_tiers` | 05 | read (customer filter, visibility filter). |
| `workspace_members`, `users`, `teams`, `groups`, `roles` | 01 | read (pickers, share targets, user search). |
| `custom_field_defs`, `statuses`, `settings`, `workspace_regional` | 03 | read (registry, timezone). |
| `planning_events` (`entity_kind='view'`) | 04 14 | history for `view.*`. |

### 3.2 Requests to other domains (never redefine; defaults below are already used in this doc)
| # | To | Request | Reason |
|---|---|---|---|
| Q1 | 04 `saved_view_subscription_seen` | add `notified_at timestamptz null`; index `(workspace_id, subscription_id, first_matched_at) where notified_at is null` | digest delivery batches (daily/weekly) |
| Q2 | 04 `saved_view_subscriptions` | add `last_match_sync_id bigint not null default 0` (event matcher watermark) and `error_count int not null default 0`, `last_error text null` | matcher resumes by `sync_id`, auto-pauses after 5 consecutive compile errors (RULE-33) |
| Q3 | 04 `saved_views` | add `last_run_ms int null`, `last_run_at timestamptz null` (set sampled 1/20 on `/items`) | slow view detection, ops dashboard |
| Q4 | 04 `saved_views` | `entity_type` check stays `issue,project,customer`; keep extensible (D-F07-5) | documents/cycles views later |
| Q5 | 02 `issues` | index `(workspace_id, team_id, updated_at desc, id desc) where deleted_at is null and archived_at is null` is index 3; confirm presence and add `ix_issues_ws_created (workspace_id, created_at desc, id desc) WHERE LIVE` | `order_by=created_at` on workspace-wide views (02 index 4 is team-scoped) |
| Q6 | 02 `issues` | functional trigram index for key-prefix lookups is not needed; but add `ix_issues_ws_completed (workspace_id, completed_at desc, id desc) WHERE LIVE AND completed_at IS NOT NULL` | `order_by=completed_at` (recently done widgets, "Done" view) |
| Q7 | 02 `comments` | confirm `ix_comments_search` is `GIN (search) WHERE deleted_at IS NULL`; add `(workspace_id, issue_id) INCLUDE (visibility)` covering index | deep search join with visibility |
| Q8 | 04 `documents`, `projects`, 05 `customers`, 01 `users` | confirm GIN `search` + trigram on name/title/email exists (they do: 04 5.1, 13.1; 05 3.2; 01 3.9) | multi-entity search |
| Q9 | 03 `custom_field_defs` | expose `is_filterable bool` (default true) and `filter_group text null` (builder grouping) | admin may hide a field from filters |
| Q10 | 06 | notification type `view_match` payload carries `entity_ids` capped 20 + `total` | matcher notification |
| Q11 | 01 | `authz.SQL` must accept `alias` and `cols` map for non-issue entities and a `ModeCountOnly` flag used for `hidden_count` | dashboards/search hidden counts |

Request Q5-Q7 are the only new indexes; all others rely on existing 02 indexes. Migration ordering: Q1-Q3 (04 migration `planning/0xx_view_matcher_columns`) before F07 workers start; Q5-Q7 (`issues/0xx_query_indexes`, CONCURRENTLY) before enabling workspace-wide `created_at`/`completed_at` ordering (fallback: those two orderings return `validation_failed order_not_available` when the index flag in `feature_flags` is off).

No new F07-owned tables. Optional observability table is avoided; metrics only.

### 3.3 Migration ordering note
`db/migrations/planning/` (Q1-Q3) -> `db/migrations/issues/` (Q5-Q7) -> F07 code. Seed: `views.SeedSystem` called by blueprint application (03/04/05 blueprints) after teams exist.

## 4. Filter AST semantics (normative)

### 4.1 Document shape and limits
Schema `contract/schemas/filter-ast.v1.json` is the one in `04` 9.7 (unchanged). Keys in one object are ANDed. `and`/`or` take arrays (<= 50). Limits enforced by `Validate`: depth <= 6, <= 50 comparators, <= 64 KB, `in/nin` arrays <= 200 (<= 20 for custom fields), compile limits from 02 6.1: <= 8 `EXISTS` subqueries, <= 3 to-one joins, relation nesting depth <= 4. Violations: `validation_failed` with `fields[].code` in `filter.too_deep|filter.too_many_comparators|filter.too_large|filter.too_many_exists|filter.too_many_joins`.

A *comparator object* `{op: value, ...}` on one field is the AND of its members: `{"priority":{"lte":2,"neq":0}}`. `NOT` has no node: negation is expressed by comparator pairs (`neq`, `nin`, `notContains`, `null:false`, `none`) and by the parser's De Morgan pushdown (section 6.5).

### 4.2 Comparators and exact semantics (SQL and JS must agree; conformance cases `ast-sem-*`)
| Comparator | Types | Semantics |
|---|---|---|
| `eq` | all | `col = v`. `eq` with value `null` is invalid (`null:true`). |
| `neq` | all | **null-safe**: `col IS DISTINCT FROM v` (rows with NULL match; D-F07-2). Example: `assignee neq me` includes unassigned issues. |
| `in` | all | `col = ANY(v)`; empty array matches nothing. |
| `nin` | all | `col IS NULL OR NOT (col = ANY(v))`; empty array matches everything. |
| `null` | all | `true` => `IS NULL` (to-many: no related row); `false` => `IS NOT NULL` (to-many: at least one). |
| `lt lte gt gte` | number, date | strict SQL comparison; NULL never matches. |
| `eqIgnoreCase neqIgnoreCase` | string | `lower(col)` compared to `lower(v)` after Unicode NFC normalisation and simple case folding; `neqIgnoreCase` null-safe like `neq`. |
| `startsWith notStartsWith endsWith notEndsWith` | string | case-sensitive, `LIKE` with escaped `\ % _`; negations null-safe. |
| `contains notContains` | string | case-sensitive substring (`position(v in col) > 0` or `LIKE`). On `title`, `contains*` compares the lower-cased `title_text` (**Spike patch (Nov 19), S8 H9: no trigram index is required or assumed**; see D-F07-13), so `contains` on title is **case-insensitive in practice**; the registry marks `title` with `ci_only=true` and the parser maps both to `containsIgnoreCase` (RULE-6). On long text (`description`, `acceptance_criteria`, `resolution_notes`) `contains*` is FTS (no `ILIKE`, 02 5/6.1). |
| `containsIgnoreCase notContainsIgnoreCase` | string | case-insensitive substring; negation null-safe. |
| `some every none` | to-many | `some` (default when a nested filter is given directly) = `EXISTS`; `none` = `NOT EXISTS`; `every` = `NOT EXISTS (related row that does NOT match)`; **`every` over an empty set is true** (same as SQL ALL; flagged in the builder tooltip). `some:{}` = at least one related row; `none:{}` = no related row. |
| `and or` | nested | boolean; empty `and` = true, empty `or` = false (invalid: `filter.empty_or`). |

String values are compared on code points after NFC; `lower()` is the DB's `lower()` with a `C.UTF-8`/`en-US-x-icu` independent folding: the Go layer lower-cases with `golang.org/x/text/cases.Fold()` and sends the folded needle; the DB column side uses stored lower-cased columns where indexed (`title_text`) and `lower(col)` elsewhere. JS uses `String.prototype.normalize('NFC')` + the same fold table generated from Go (conformance `str-fold-*`). Sorting strings is never part of an ordering except `sort_key` (ASCII, `"C"` collation; JS `<` on ASCII equals).

### 4.3 Value forms
- `idv` (id comparators): UUID, issue identifier (`DQ-123`, also old/moved keys through `external_refs`), team key (on `team`), the literal `me` (viewer; subscriber in matcher mode; `Actor.UserID`), `null` is expressed with `null:true`. Unknown ids/keys: `Validate` returns `filter.unknown_reference` **only when the viewer can read the target**; otherwise the value is silently treated as an empty set (no existence leak, same as the security-level rule in 04 9.7). Implementation status (Dec 25 2026): the Go resolver (`ResolveID`, F07-U03, api #267) returns the sentinel `ErrUnknownReference`; the `Validate` wiring (visibility-aware: error only when the viewer can read the target, otherwise an empty set) and the `CodeUnknownReference` constant and problem mapping are not built yet; see the lane C DECISIONS proposal of Dec 25 2026 (filter codes, [OWNER] count question).
- Special named values the compiler resolves server-side (and the engine locally): `cycle: "current"|"next"|"previous"` (per team of the issue: `cycle_id IN (SELECT id FROM cycles WHERE team_id = i.team_id AND status = 'current')` evaluated as a correlated set via a lookup table built once per request), `milestone`, `assignee: "me"`, `subscriber: "me"`, `team: "mine"` (viewer's teams), `state.type` values `triage|backlog|unstarted|started|completed|canceled`.
- Numbers: JSON numbers; `priority` 0-4 (0 none, 1 urgent). Text sugar `urgent|high|medium|low|none` is parser-only.
- Dates: `YYYY-MM-DD` (date or day range for timestamps), RFC 3339 datetime, or relative duration (4.4).

### 4.4 Relative dates
ISO-8601 durations: `P[n]Y[n]M[n]W[n]D[T[n]H[n]M[n]S]`; leading `-` = past. Resolution happens once per request with pinned `ctx.Now` and `ctx.TZ` (workspace timezone):
- instant = `Now` + duration (calendar arithmetic for Y/M/W/D in `TZ` with end-of-month clamping, exact seconds for T-part).
- On a **date** column (`due_date`, `start_date`): compare against `date(instant in TZ)`.
- On a **timestamptz** column: `lt/lte/gt/gte` compare the instant itself; `eq` on a date-only or relative value means the whole TZ day `[start, start+1d)`; `neq` is its complement (null-safe).
- `P0D` = now. Text sugar (`today`, `tomorrow`, `yesterday`, `-2w`, `+3d`) is parser-only and prints back as ISO.
- Relative values are never stored resolved: saved views re-resolve on every run; subscriptions resolve at match time.
- Limits: |duration| <= 100 years; invalid -> `filter.bad_duration`. The exact implemented rules are in 4.4a.

### 4.4a Implemented rules for relative dates and value resolution (api #267, F07-U03)
Status: IMPLEMENTED. Each rule below is tagged "Michael's call, derived from B93" (not an owner answer; the owner ruled twice that `Validate` is not tightened: Dec 21 B89, Dec 23 B91). Items marked DOC GAP are recorded for Michael.
- **Duration cap (Michael's call, derived from B93).** At `Validate`, and in the QL parser, only the years part is capped: years <= 100 (`MaxDurationYears`). Months, weeks, days and time parts are not capped at `Validate`.
- **Resolution range (Michael's call, derived from B93).** At resolution, the resolved instant and its civil date must have a year in 1..9999, both in UTC and in the workspace time zone. A relative value outside it gives `filter.bad_duration`; an absolute date or datetime outside it gives `filter.bad_value`. The pinned `Now` must itself be in range.
- **DOC GAP (Michael's call, derived from B93).** `Validate` accepts year-0 absolute dates that resolution rejects. `Validate` is not tightened (B89, B91). The alternative is listed as PA-3 (pending owner direction, no switch) in `docs/build/PENDING-ALTERNATIVES.md`.
- **Week start (Michael's call, derived from B93).** There is no week-start setting and no `this week` token. Implemented: none.
- **DST (Michael's call, derived from B93).** Day arithmetic (years, months, weeks, days) runs in local wall-clock time through Go `time.Date`; a gap or overlap follows Go semantics. Hours, minutes and seconds are exact elapsed time.
- **Part order (Michael's call, derived from B93).** Months first, then days, then exact time (java.time-like).
- **Short forms (Michael's call, derived from B93).** `m` is minutes and `mo` is months (matches the F07-U02 regex).
- **Value shape (Michael's call, derived from B93).** A value is classified as an absolute date shape or a duration shape; digits are ASCII only.

### 4.5 Custom fields
Key `custom_fields.<key>` where `<key>` is `custom_field_defs.key`. The comparator family follows the field type: `text/url` string; `number` number; `date` date (stored `YYYY-MM-DD` text, compared lexicographically, so only absolute dates and durations resolved to dates); `checkbox` bool; `select` id comparator over option key or id; `multiselect/multiuser` to-many style (`eq`/`in` mean "contains", `some`-style: `{"custom_fields.areas":{"in":["a","b"]}}` = contains any; `every` is not allowed, use `and`); `user` idCmp (`me` allowed); `issue_ref` idCmp (identifier allowed). Compile (02 6.3): containment `custom @> '{"<defid>": ...}'` through `ix_issues_custom` (GIN); ranges/sorts use the per-field expression index when `fields.IndexedExpr` says it exists, otherwise the GIN form for eq/in/null and a **candidate-capped scan** (10k rows, `Risky=true`, response `warnings:[{"code":"filter.unindexed_custom_field"}]`) for ranges. Archived/deleted field defs: `validation_failed filter.unknown_field`. Fields the viewer cannot see (`field.<key>.view`) are rejected with `filter.field_forbidden` (no value oracle).

### 4.6 Per-entity registry (`GET /v1/filters/registry`)
The registry is generated from Go (`internal/filter/registry_issue.go`, `registry_project.go`, `registry_customer.go`) and shipped to the client; it is the single source for the builder, the query editor, `Validate` and the local engine. A field entry:
```json
{"key":"assignee","type":"user","cardinality":"many","aliases":["a","assigned"],"ops":["eq","neq","in","nin","null","some","every","none"],
 "nested":"user","target":"issue_assignees","value_source":{"kind":"members","atom":"member.read"},
 "customer_filterable":false,"requires_atom":null,"local":true,"order_by":null,"label_i18n":"filter.field.assignee"}
```
Types: `id` `string` `number` `date` `datetime` `bool` `enum` `user` `team` `label` `status` `project` `cycle` `milestone` `component` `issue_type` `customer` `version` `security_level` `custom`. `local:false` marks fields the engine cannot evaluate locally (`search` over comments, `shared_with`, `security_level`, `mentioned`, `demand.revenue` when the viewer lacks the data) => server fallback (8.10). `customer_filterable:true` for the subset a customer or guest may filter on (identifier, title, `search`, status customer label via `state.type`, priority only if the field config shows it, `created_at`, `updated_at`, labels flagged `is_customer_visible`); any other key from a customer/guest actor -> `filter.field_forbidden` (prevents inference through hidden columns). `requires_atom`: `customer.financial.read` for `arr_cents`, `contract_end`, `demand.revenue`; `security.level.read` for `security_level` (the 04 9.7 no-leak rule applies). Key list per entity is exactly `04` 9.7; the compile target of each issue key is `02` 6.1 (not repeated). New in this doc: key `search` (type `fts`, only `contains`/`notContains` with web-search semantics, section 8.3.4).

### 4.7 Normal form (`filter.Normalize`, implemented in Go and JS)
1. Drop empty objects and `and:[]`; unwrap single-element `and`/`or`; flatten nested `and` into the parent object when keys do not collide, otherwise keep as `and:[...]`.
2. Merge comparators of the same field in one object (`{"priority":{"lte":2}}` + `{"priority":{"neq":0}}`).
3. Replace `{"x":{"some":F}}` by `{"x":F}` (default is some); `{"x":{"id":{"in":[a]}}}` stays (no value semantics change).
4. Sort object keys alphabetically (stable print and hash); sort `in/nin` arrays of ids/strings lexicographically, dedupe; numbers numerically.
5. Resolve nothing (no `me`, no durations): normal form keeps the user's intent.
`filter_hash = sha256(canonical JSON)` is used for caching, cursor binding and conformance.

## 4a. API contract (section 4 of the conventions; AST semantics above are section 4)

**Implementation status (Dec 26 2026):** `POST /v1/filters/parse` (`parseQuery`) and `POST /v1/filters/validate` (`validateFilter`) are mounted (api #292, `contract/views-search-filters.yaml`; authz public (authenticated), cost 2, not idempotent-keyed). Gaps: `ParseResponse` has no `normalized` field (`ast` carries the normal form); `resolve_values` is accepted but a no-op; validate problems reuse the `Diag` shape with offsets 0 and the path in `args.path`. `GET /v1/filters/suggest` (`suggestFilterValues`) is designed but not mounted: it needs a consumer-side port per source (users, labels, teams, states, versions, cycles, projects) with a visibility-safe reader, then mounting with per-field atoms. Spec text unchanged.

Atoms (existing names only): `view.read`, `view.create`, `view.create.shared`, `view.edit`, `view.delete`, `view.share`, `view.share.customer`, `view.version.restore`, `view.share_link.manage`, `view.public_snapshot`, `view.pin`, `view.subscribe`, `search.use`, `search.attachments`, `search.semantic`, `search.reindex`, `me.favorites.manage`, `issue.read`, `project.read`, `doc.read`, `customer.read`, `member.read`, `team.read`, `label.read`, `customer.financial.read`, `comment.read.internal`, `comment.read.external`. No new atoms (addendum `F07-permissions.md` states this and one clarification).

Entitlements: `core` (everything except below), `share_links` (Pro) for share links, `public_snapshot` (Enterprise), `search_attachments` (Pro), `service_desk` for customer-visible views (`view.share.customer`), `ai` for `mode=semantic`.

Rate-limit cost (12 section 8): `GET /v1/search` = 20 + 0.1 per returned scalar row capped at `first`; `GET /v1/search/command` = 5; `POST /v1/filters/*` = 2; view CRUD = 1; `/v1/views/{id}/items` = cost of the underlying list (`first` objects + 5).

Idempotency/concurrency: `POST /v1/views`, `POST /v1/views/{id}/share-links`, `POST /v1/views/{id}/versions/{n}/restore` honour `Idempotency-Key` (24 h). `PATCH /v1/views/{id}` requires `expected_version` (or `If-Match`); mismatch -> `409 conflict` with current view. Pin/subscribe are idempotent upserts.

```yaml
# contract/views-search.yaml
openapi: 3.1.0
info: { title: Draqen filters, search, views, command menu, version: 1.0.0 }
servers: [ { url: /v1 } ]
security: [ { bearer: [] } ]
tags: [ { name: filters }, { name: search }, { name: views }, { name: recents } ]
paths:
  /filters/registry:
    get:
      tags: [filters]
      operationId: getFilterRegistry
      summary: 'Field registry for the builder, query editor and local engine'
      description: 'Permission atoms none beyond authentication; fields are pruned for the viewer (member type, atoms, custom field view permission). ETag = registry_version.'
      parameters:
        - { name: entity_type, in: query, required: true, schema: { $ref: '#/components/schemas/EntityType' } }
      responses:
        '200': { description: ok, headers: { ETag: { schema: { type: string } } }, content: { application/json: { schema: { $ref: '#/components/schemas/FilterRegistry' } } } }
        '304': { description: not modified }
        '401': { $ref: '#/components/responses/Problem' }
  /filters/parse:
    post:
      tags: [filters]
      operationId: parseQuery
      summary: 'Text query to AST (with diagnostics); also AST to text'
      description: 'Cost 2. Pure function plus value resolution. Used as server fallback of the client parser, by the API explorer and by the CLI.'
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/ParseRequest' } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ParseResponse' } } } }
        '400': { $ref: '#/components/responses/Problem' }
  /filters/validate:
    post:
      tags: [filters]
      operationId: validateFilter
      summary: 'Validate and normalise an AST for the viewer'
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ValidateRequest' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ValidateResponse' } } } }
        '400': { $ref: '#/components/responses/Problem' }
  /filters/suggest:
    get:
      tags: [filters]
      operationId: suggestFilterValues
      summary: 'Autocomplete values for a field (users, labels, statuses, projects, custom field options)'
      description: 'Server fallback for pickers beyond the local scope. Atoms by field (member.read, label.read, team.read, project.read).'
      parameters:
        - { name: entity_type, in: query, required: true, schema: { $ref: '#/components/schemas/EntityType' } }
        - { name: field, in: query, required: true, schema: { type: string } }
        - { name: q, in: query, schema: { type: string, maxLength: 100 } }
        - { name: first, in: query, schema: { type: integer, default: 20, maximum: 50 } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ValueSuggestion' } } } } } } }
        '403': { $ref: '#/components/responses/Problem' }
  /search:
    get:
      tags: [search]
      operationId: search
      summary: 'Multi-entity search with ranking, snippets and a 500 result cap'
      description: 'Atom search.use; per-entity atoms issue.read, project.read, doc.read, customer.read, member.read, view.read. Cost 20 + page. Visibility predicate is inside the query (no post filtering). q accepts the text query language (free text, quoted phrases, -word, OR, field terms, @mentions). scope=attachments needs search.attachments and entitlement search_attachments; mode=semantic needs search.semantic and entitlement ai (402 entitlement_required).'
      parameters:
        - { name: q, in: query, required: true, schema: { type: string, minLength: 1, maxLength: 500 } }
        - { name: types, in: query, schema: { type: array, items: { $ref: '#/components/schemas/SearchType' }, default: [issue] }, style: form, explode: false }
        - { name: filter, in: query, description: url-encoded JSON AST ANDed to the query (issue types only), schema: { type: string } }
        - { name: order_by, in: query, schema: { type: string, enum: [relevance, updated_at, created_at], default: relevance } }
        - { name: scope, in: query, schema: { type: string, enum: [default, attachments] } }
        - { name: mode, in: query, schema: { type: string, enum: [keyword, semantic], default: keyword } }
        - { name: snippets, in: query, schema: { type: boolean, default: true } }
        - { name: include_archived, in: query, schema: { type: boolean, default: false } }
        - { name: first, in: query, schema: { type: integer, default: 50, maximum: 50 } }
        - { name: after, in: query, schema: { type: string } }
        - { name: quick, in: query, description: true = as-you-type mode (prefix match on last term, no comments, 8 hits per type, no cap marker), schema: { type: boolean, default: false } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/SearchResponse' } } } }
        '400': { $ref: '#/components/responses/Problem' }
        '402': { $ref: '#/components/responses/Problem' }
        '429': { $ref: '#/components/responses/Problem' }
  /search/command:
    get:
      tags: [search]
      operationId: commandMenuSearch
      summary: 'Command menu data provider (prefix search); server fallback of local providers'
      description: 'Atom search.use plus per-provider read atom. Cost 5. Returns at most 20 items. Empty q with no prefix returns recents.'
      parameters:
        - { name: q, in: query, schema: { type: string, maxLength: 200 } }
        - { name: prefix, in: query, schema: { type: string, enum: [i, p, u, t, l, f, d, v, c, ''] } }
        - { name: first, in: query, schema: { type: integer, default: 20, maximum: 20 } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/CommandItem' } } } } } } }
  /search/recent:
    get:
      tags: [recents]
      operationId: listRecentSearches
      summary: 'My recent searches (max 20)'
      description: 'Atom me.favorites.manage.'
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/RecentSearch' } } } } } } }
    post:
      tags: [recents]
      operationId: recordRecentSearch
      summary: 'Record a search (client calls when the user opens a result or presses Enter)'
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [query], properties: { query: { type: string, maxLength: 500 }, filters: { type: object }, result_count: { type: integer } } } } } }
      responses:
        '204': { description: recorded }
    delete:
      tags: [recents]
      operationId: clearRecentSearches
      responses:
        '204': { description: cleared }
  /search/reindex:
    post:
      tags: [search]
      operationId: reindexSearch
      summary: 'Rebuild search structures (admin). Atom search.reindex, audit log. Enqueues job kind search_reindex.'
      requestBody: { content: { application/json: { schema: { type: object, properties: { types: { type: array, items: { $ref: '#/components/schemas/SearchType' } } } } } } }
      responses:
        '202': { description: accepted, content: { application/json: { schema: { type: object, required: [job_id], properties: { job_id: { type: string, format: uuid } } } } } }
  /me/recents:
    get:
      tags: [recents]
      operationId: listRecentItems
      summary: 'Recently opened items (O I, command menu empty input); atom me.favorites.manage'
      parameters:
        - { name: types, in: query, schema: { type: array, items: { type: string } }, style: form, explode: false }
        - { name: first, in: query, schema: { type: integer, default: 30, maximum: 100 } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/RecentItem' } } } } } } }
    post:
      tags: [recents]
      operationId: touchRecentItems
      summary: 'Batched visit upsert (client batches, server upserts at most once per 60 s per item)'
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [items], properties: { items: { type: array, maxItems: 50, items: { type: object, required: [target_type, target_id, visited_at], properties: { target_type: { type: string }, target_id: { type: string, format: uuid }, visited_at: { type: string, format: date-time } } } } } } } } }
      responses:
        '204': { description: ok }
  /views:
    get:
      tags: [views]
      operationId: listViews
      summary: 'Views visible to the viewer (personal, team, workspace, shared with me)'
      description: 'Atom view.read. Visible set query in section 8.8.1. Keyset order (sort_key, id).'
      parameters:
        - { name: entity_type, in: query, schema: { $ref: '#/components/schemas/EntityType' } }
        - { name: tab, in: query, schema: { type: string, enum: [personal, team, workspace, shared_with_me, favorites, all], default: all } }
        - { name: team_id, in: query, schema: { type: string, format: uuid } }
        - { name: q, in: query, schema: { type: string, maxLength: 100 } }
        - { name: include_archived, in: query, schema: { type: boolean, default: false } }
        - { name: first, in: query, schema: { type: integer, default: 50, maximum: 100 } }
        - { name: after, in: query, schema: { type: string } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewPage' } } } }
    post:
      tags: [views]
      operationId: createView
      summary: 'Create a view (Alt+V). Atom view.create for personal, view.create.shared for team/workspace. Audit log.'
      parameters: [ { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ViewCreate' } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/ViewResponse' } } } }
        '400': { $ref: '#/components/responses/Problem' }
        '402': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
  /views/{id}:
    parameters: [ { $ref: '#/components/parameters/ViewId' } ]
    get:
      tags: [views]
      operationId: getView
      summary: 'Get a view (404 when not visible). Atom view.read.'
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewResponse' } } } }
        '404': { $ref: '#/components/responses/Problem' }
    patch:
      tags: [views]
      operationId: updateView
      summary: 'Edit name, filter, display, scope, sort_key. Atom view.edit (owner or share=edit); scope change needs view.create.shared. Writes a version when filter/display/name change.'
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ViewPatch' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewResponse' } } } }
        '400': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
    delete:
      tags: [views]
      operationId: deleteView
      summary: 'Soft delete (30 days). Atom view.delete. System views cannot be deleted (403 forbidden, code view.system_immutable).'
      responses:
        '204': { description: deleted }
  /views/{id}/restore:
    post:
      tags: [views]
      operationId: restoreView
      summary: 'Undo delete within retention. Atom view.delete.'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewResponse' } } } }
  /views/{id}/items:
    post:
      tags: [views]
      operationId: runView
      summary: 'Execute the view for the viewer (never the owner). Body may add a transient extra filter, order and page.'
      description: 'Atom view.read plus the entity read atom (issue.read, project.read, customer.read). Visibility predicates of the viewer are appended. Cost = underlying list.'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      requestBody: { content: { application/json: { schema: { $ref: '#/components/schemas/ViewRunRequest' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewItemsPage' } } } }
  /views/{id}/versions:
    get:
      tags: [views]
      operationId: listViewVersions
      summary: 'History of filter/display saves. Atom view.read.'
      parameters:
        - { $ref: '#/components/parameters/ViewId' }
        - { name: first, in: query, schema: { type: integer, default: 50, maximum: 100 } }
        - { name: after, in: query, schema: { type: string } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewVersionPage' } } } }
  /views/{id}/versions/{version_no}/restore:
    post:
      tags: [views]
      operationId: restoreViewVersion
      summary: 'Restore an earlier version (creates a new version). Atom view.version.restore.'
      parameters:
        - { $ref: '#/components/parameters/ViewId' }
        - { name: version_no, in: path, required: true, schema: { type: integer } }
        - { $ref: '#/components/parameters/IdempotencyKey' }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewResponse' } } } }
  /views/{id}/shares:
    get:
      tags: [views]
      operationId: listViewShares
      summary: 'Grants on a view. Atom view.share (or owner).'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ViewShare' } } } } } } }
    put:
      tags: [views]
      operationId: setViewShares
      summary: 'Replace the grant set (diff emitted as one view.shared). Atom view.share; customer grants need view.share.customer, entitlement service_desk and customer_visible=true.'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [grants], properties: { grants: { type: array, maxItems: 200, items: { $ref: '#/components/schemas/ViewShareInput' } }, expected_version: { type: integer } } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ViewShare' } } } } } } }
        '403': { $ref: '#/components/responses/Problem' }
        '409': { $ref: '#/components/responses/Problem' }
  /views/{id}/share-links:
    get:
      tags: [views]
      operationId: listViewShareLinks
      summary: 'Share links of the view (token never returned again). Atom view.share_link.manage.'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ShareLink' } } } } } } }
    post:
      tags: [views]
      operationId: createViewShareLink
      summary: 'Create a read-only share link. Entitlement share_links; mode public_snapshot needs view.public_snapshot + entitlement public_snapshot. Token shown once. Audit security.'
      parameters: [ { $ref: '#/components/parameters/ViewId' }, { $ref: '#/components/parameters/IdempotencyKey' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ShareLinkCreate' } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/ShareLinkCreated' } } } }
        '402': { $ref: '#/components/responses/Problem' }
  /views/{id}/share-links/{link_id}:
    delete:
      tags: [views]
      operationId: revokeViewShareLink
      summary: 'Revoke. Atom view.share_link.manage. Audit security.'
      parameters: [ { $ref: '#/components/parameters/ViewId' }, { name: link_id, in: path, required: true, schema: { type: string, format: uuid } } ]
      responses:
        '204': { description: revoked }
  /views/{id}/subscription:
    get:
      tags: [views]
      operationId: getViewSubscription
      summary: 'My subscription to the view. Atom view.subscribe.'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewSubscription' } } } }
        '404': { $ref: '#/components/responses/Problem' }
    put:
      tags: [views]
      operationId: subscribeView
      summary: 'Subscribe or change channels/delivery/pause (idempotent upsert). Atom view.subscribe. Max 50 per user (setting views.max_subscriptions_per_user).'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/ViewSubscriptionInput' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewSubscription' } } } }
        '422': { $ref: '#/components/responses/Problem' }
    delete:
      tags: [views]
      operationId: unsubscribeView
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      responses:
        '204': { description: unsubscribed }
  /views/{id}/duplicate:
    post:
      tags: [views]
      operationId: duplicateView
      summary: 'Duplicate a view (batch 33 proposal, F07-U32). Personal copy needs view.create, a shared copy view.create.shared. Name gets the (copy) suffix, RULE-26'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      requestBody: { required: false, content: { application/json: { schema: { type: object, properties: { name: { type: string }, scope: { type: string, enum: [personal, team, workspace] }, team_id: { type: string, format: uuid } } } } } }
      responses:
        '201': { description: created, content: { application/json: { schema: { $ref: '#/components/schemas/ViewResponse' } } } }
        '409': { description: view.name_taken }
  /views/{id}/owner:
    put:
      tags: [views]
      operationId: setViewOwner
      summary: 'Change the owner (batch 33 proposal). Atom view.edit and (current owner or view.create.shared). The new owner must be able to read the scope; RULE-36 applies'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [user_id], properties: { user_id: { type: string, format: uuid } } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewResponse' } } } }
  /views/{id}/move:
    post:
      tags: [views]
      operationId: moveView
      summary: 'Move to another scope (Personal, Workspace, a team). Batch 33 proposal. Team or workspace scope needs view.create.shared'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      requestBody: { required: true, content: { application/json: { schema: { type: object, required: [scope], properties: { scope: { type: string, enum: [personal, team, workspace] }, team_id: { type: string, format: uuid } } } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewResponse' } } } }
        '409': { description: view.name_taken }
  /views/{id}/export.csv:
    get:
      tags: [views]
      operationId: exportViewCsv
      summary: 'CSV of the view items under the viewer predicate, 50,000 rows cap, then the F21 export job (202). Atom export.view. Batch 33 proposal'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      responses:
        '200': { description: text/csv stream }
        '202': { description: export job accepted, over the row cap }
  /views/{id}/pins:
    put:
      tags: [views]
      operationId: pinView
      summary: 'Pin as team tab (team_id required, atom view.pin) or sidebar (own: me.layout.edit; for others/team default: view.pin).'
      parameters: [ { $ref: '#/components/parameters/ViewId' } ]
      requestBody: { required: true, content: { application/json: { schema: { $ref: '#/components/schemas/PinInput' } } } }
      responses:
        '200': { description: ok, content: { application/json: { schema: { $ref: '#/components/schemas/ViewPin' } } } }
    delete:
      tags: [views]
      operationId: unpinView
      parameters:
        - { $ref: '#/components/parameters/ViewId' }
        - { name: pin_type, in: query, required: true, schema: { type: string, enum: [team_tab, sidebar] } }
        - { name: team_id, in: query, schema: { type: string, format: uuid } }
      responses:
        '204': { description: unpinned }
  /views/subscriptions:
    get:
      tags: [views]
      operationId: listMyViewSubscriptions
      summary: 'All my subscriptions (preferences page)'
      responses:
        '200': { description: ok, content: { application/json: { schema: { type: object, required: [nodes], properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ViewSubscription' } } } } } } }
components:
  securitySchemes: { bearer: { type: http, scheme: bearer } }
  parameters:
    ViewId: { name: id, in: path, required: true, schema: { type: string, format: uuid } }
    IdempotencyKey: { name: Idempotency-Key, in: header, schema: { type: string, maxLength: 128 } }
  responses:
    Problem:
      description: 'application/problem+json (codes unauthenticated, forbidden, not_found, validation_failed, conflict, entitlement_required, ratelimited, cost_exceeded; extra codes in extensions.code_detail such as filter.field_forbidden, view.system_immutable, ql.unknown_field)'
      content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } }
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: { type: string }
        code: { type: string }
        message: { type: string }
        status: { type: integer }
        request_id: { type: string }
        fields: { type: array, items: { type: object, required: [path, message, code], properties: { path: { type: string }, message: { type: string }, code: { type: string } } } }
        extensions: { type: object }
    EntityType: { type: string, enum: [issue, project, customer] }
    SearchType: { type: string, enum: [issue, project, document, customer, user, view] }
    FilterAst: { type: object, description: 'filter-ast.v1 (contract/schemas/filter-ast.v1.json)', additionalProperties: true }
    Diag:
      type: object
      required: [code, message, start, end]
      properties:
        code: { type: string, description: 'ql.* or filter.*' }
        message: { type: string }
        message_key: { type: string, description: i18n key query.error.<code> }
        start: { type: integer, description: UTF-16 offset }
        end: { type: integer }
        hint: { type: string }
        suggestions: { type: array, items: { type: object, required: [text, replace_start, replace_end], properties: { text: { type: string }, label: { type: string }, replace_start: { type: integer }, replace_end: { type: integer } } } }
    ParseRequest:
      type: object
      required: [entity_type]
      properties:
        entity_type: { $ref: '#/components/schemas/EntityType' }
        text: { type: string, maxLength: 8192 }
        ast: { $ref: '#/components/schemas/FilterAst' }
        resolve_values: { type: boolean, default: true }
      oneOf: [ { required: [text] }, { required: [ast] } ]
    ParseResponse:
      type: object
      required: [diagnostics]
      properties:
        ast: { $ref: '#/components/schemas/FilterAst' }
        text: { type: string }
        diagnostics: { type: array, items: { $ref: '#/components/schemas/Diag' } }
        warnings: { type: array, items: { $ref: '#/components/schemas/Diag' } }
        filter_hash: { type: string }
        registry_version: { type: string }
    ValidateRequest:
      type: object
      required: [entity_type, filter]
      properties: { entity_type: { $ref: '#/components/schemas/EntityType' }, filter: { $ref: '#/components/schemas/FilterAst' } }
    ValidateResponse:
      type: object
      required: [valid, problems]
      properties:
        valid: { type: boolean }
        filter: { $ref: '#/components/schemas/FilterAst' }
        problems: { type: array, items: { $ref: '#/components/schemas/Diag' } }
        warnings: { type: array, items: { $ref: '#/components/schemas/Diag' } }
        local_complete_hint: { type: boolean, description: true when every field is local:true }
    FilterRegistry:
      type: object
      required: [entity_type, registry_version, fields, operators, limits]
      properties:
        entity_type: { $ref: '#/components/schemas/EntityType' }
        registry_version: { type: string }
        fields: { type: array, items: { type: object, additionalProperties: true } }
        operators: { type: object, additionalProperties: true }
        limits: { type: object, properties: { max_depth: { type: integer }, max_comparators: { type: integer }, max_bytes: { type: integer } } }
        aliases: { type: object, additionalProperties: { type: string } }
        priority_names: { type: object, additionalProperties: { type: integer } }
    ValueSuggestion:
      type: object
      required: [value, label]
      properties: { value: { type: string }, label: { type: string }, sublabel: { type: string }, icon: { type: string }, color: { type: string }, count: { type: integer } }
    Cursor: { type: string, description: opaque HMAC-signed keyset token }
    PageInfo:
      type: object
      required: [has_next_page, has_previous_page]
      properties: { has_next_page: { type: boolean }, has_previous_page: { type: boolean }, start_cursor: { type: [string, 'null'] }, end_cursor: { type: [string, 'null'] } }
    SearchHit:
      type: object
      required: [type, id, title, score]
      properties:
        type: { $ref: '#/components/schemas/SearchType' }
        id: { type: string, format: uuid }
        identifier: { type: string, description: issue key }
        title: { type: string }
        url: { type: string }
        status: { type: object, properties: { id: { type: string }, name: { type: string }, category: { type: string } } }
        team_id: { type: string, format: uuid }
        updated_at: { type: string, format: date-time }
        score: { type: integer, description: quantised rank (floor(1000*rank)) }
        tier: { type: integer, description: '0 exact key, 1 started, 2 unstarted/backlog, 3 closed, 4 other types' }
        match: { type: string, enum: [key, title, body, comment, attachment, name, email] }
        snippet: { type: object, properties: { field: { type: string }, html: { type: string, description: 'escaped; only <mark> allowed' }, comment_id: { type: string, format: uuid } } }
    SearchSection:
      type: object
      required: [type, nodes, page_info]
      properties:
        type: { $ref: '#/components/schemas/SearchType' }
        nodes: { type: array, items: { $ref: '#/components/schemas/SearchHit' } }
        page_info: { $ref: '#/components/schemas/PageInfo' }
        capped: { type: boolean, description: true when more than 500 matches exist; UI shows refine message }
        total_estimate: { type: integer, description: only when <= 500 }
    SearchResponse:
      type: object
      required: [sections, query]
      properties:
        sections: { type: array, items: { $ref: '#/components/schemas/SearchSection' } }
        query: { type: object, properties: { text: { type: string }, filter: { $ref: '#/components/schemas/FilterAst' }, chips: { type: array, items: { type: object, additionalProperties: true } }, key_hit: { type: string } } }
        warnings: { type: array, items: { $ref: '#/components/schemas/Diag' } }
        took_ms: { type: integer }
    CommandItem:
      type: object
      required: [kind, id, title]
      properties:
        kind: { type: string, enum: [issue, project, user, team, label, favorite, document, view, customer, action, recent] }
        id: { type: string }
        title: { type: string }
        subtitle: { type: string }
        icon: { type: string }
        url: { type: string }
        score: { type: number }
    RecentSearch:
      type: object
      required: [id, query, created_at]
      properties: { id: { type: string, format: uuid }, query: { type: string }, filters: { type: object }, result_count: { type: integer }, created_at: { type: string, format: date-time } }
    RecentItem:
      type: object
      required: [target_type, target_id, visited_at]
      properties: { target_type: { type: string }, target_id: { type: string, format: uuid }, visited_at: { type: string, format: date-time }, visit_count: { type: integer }, title: { type: string }, url: { type: string } }
    Display: { type: object, additionalProperties: true, description: 'display options v1 (04 9.8)' }
    View:
      type: object
      required: [id, entity_type, scope, name, filter, display, version, owner_id, created_at, updated_at]
      properties:
        id: { type: string, format: uuid }
        entity_type: { $ref: '#/components/schemas/EntityType' }
        scope: { type: string, enum: [personal, team, workspace] }
        team_id: { type: [string, 'null'], format: uuid }
        owner_id: { type: string, format: uuid }
        name: { type: string, minLength: 1, maxLength: 120 }
        description: '{ type: [string, ''null''] }'
        icon: { type: [string, 'null'] }
        color: { type: [string, 'null'] }
        filter: { $ref: '#/components/schemas/FilterAst' }
        query_text: { type: [string, 'null'] }
        display: { $ref: '#/components/schemas/Display' }
        insights: { type: [object, 'null'], description: 'batch 33, after the first release: {v, measure, slice, segment, granularity, hide_empty_segment, include_archived}; schema schemas/insights.v1.json; written by PATCH with view.edit and entitlement view_insights' }
        filter_schema_version: { type: integer }
        display_schema_version: { type: integer }
        is_system: { type: boolean }
        system_key: { type: [string, 'null'] }
        customer_visible: { type: boolean }
        sort_key: { type: string }
        version: { type: integer }
        last_version_no: { type: integer }
        my_rights: { type: string, enum: [owner, edit, view] }
        is_favorite: { type: boolean }
        subscribed: { type: boolean }
        pins: { type: array, items: { $ref: '#/components/schemas/ViewPin' } }
        archived_at: { type: [string, 'null'], format: date-time }
        created_at: { type: string, format: date-time }
        updated_at: { type: string, format: date-time }
    ViewResponse:
      type: object
      required: [success, view, last_sync_id]
      properties: { success: { type: boolean }, view: { $ref: '#/components/schemas/View' }, last_sync_id: { type: integer }, warnings: { type: array, items: { $ref: '#/components/schemas/Diag' } } }
    ViewPage:
      type: object
      required: [nodes, page_info]
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/View' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    ViewCreate:
      type: object
      required: [entity_type, scope, name]
      properties:
        entity_type: { $ref: '#/components/schemas/EntityType' }
        scope: { type: string, enum: [personal, team, workspace] }
        team_id: { type: string, format: uuid }
        name: { type: string, minLength: 1, maxLength: 120 }
        description: '{ type: string }'
        icon: { type: string }
        color: { type: string }
        filter: { $ref: '#/components/schemas/FilterAst' }
        query_text: { type: string, maxLength: 8192, description: if filter absent the server parses this }
        display: { $ref: '#/components/schemas/Display' }
        customer_visible: { type: boolean, default: false }
        change_note: { type: string, maxLength: 200 }
    ViewPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: { type: integer }
        name: { type: string }
        description: '{ type: [string, ''null''] }'
        icon: { type: [string, 'null'] }
        color: { type: [string, 'null'] }
        scope: { type: string, enum: [personal, team, workspace] }
        team_id: { type: [string, 'null'], format: uuid }
        filter: { $ref: '#/components/schemas/FilterAst' }
        query_text: { type: [string, 'null'] }
        display: { $ref: '#/components/schemas/Display' }
        customer_visible: { type: boolean }
        sort_key: { type: string }
        change_note: { type: string, maxLength: 200 }
    ViewRunRequest:
      type: object
      properties:
        extra_filter: { $ref: '#/components/schemas/FilterAst' }
        order_by: { type: array, items: { $ref: '#/components/schemas/OrderTerm' }, maxItems: 3 }
        first: { type: integer, default: 50, maximum: 100 }
        after: { type: string }
        count: { type: boolean, default: false }
        include_archived: { type: boolean, default: false }
    OrderTerm:
      type: object
      required: [field]
      properties:
        field: { type: string, enum: [manual, priority, updated_at, created_at, due_date, start_date, completed_at, sla_due, estimate, demand, triage, relevance, name, target_date, health_score, open_issue_count] }
        dir: { type: string, enum: [asc, desc] }
    ViewItemsPage:
      type: object
      required: [entity_type, nodes, page_info]
      properties:
        entity_type: { $ref: '#/components/schemas/EntityType' }
        nodes: { type: array, items: { type: object, additionalProperties: true } }
        page_info: { $ref: '#/components/schemas/PageInfo' }
        total_count: { type: integer }
        count_capped: { type: boolean }
        hidden_count: { type: integer, description: restricted rows the viewer cannot see, only when setting security.show_hidden_counts }
        warnings: { type: array, items: { $ref: '#/components/schemas/Diag' } }
    ViewVersion:
      type: object
      required: [version_no, name, filter, display, created_at]
      properties: { version_no: { type: integer }, name: { type: string }, filter: { $ref: '#/components/schemas/FilterAst' }, query_text: { type: [string, 'null'] }, display: { $ref: '#/components/schemas/Display' }, changed_by_id: { type: [string, 'null'], format: uuid }, change_note: { type: [string, 'null'] }, created_at: { type: string, format: date-time } }
    ViewVersionPage:
      type: object
      required: [nodes, page_info]
      properties: { nodes: { type: array, items: { $ref: '#/components/schemas/ViewVersion' } }, page_info: { $ref: '#/components/schemas/PageInfo' } }
    ViewShareInput:
      type: object
      required: [target_type, permission]
      properties:
        target_type: { type: string, enum: [user, group, role, team, customer, workspace] }
        target_id: { type: [string, 'null'], format: uuid }
        permission: { type: string, enum: [view, edit] }
        expires_at: { type: [string, 'null'], format: date-time }
    ViewShare:
      allOf:
        - { $ref: '#/components/schemas/ViewShareInput' }
        - { type: object, properties: { id: { type: string, format: uuid }, display_name: { type: string }, created_at: { type: string, format: date-time } } }
    ShareLinkCreate:
      type: object
      required: [expires_at]
      properties:
        expires_at: { type: string, format: date-time }
        mode: { type: string, enum: [live, public_snapshot], default: live }
        restrict_customer_id: { type: string, format: uuid }
        restrict_mode: { type: string, enum: [visibility, login], default: visibility }
        hide_fields: { type: array, items: { type: string } }
    ShareLink:
      type: object
      required: [id, token_prefix, mode, expires_at, created_at]
      properties: { id: { type: string, format: uuid }, token_prefix: { type: string }, mode: { type: string }, restrict_customer_id: { type: [string, 'null'], format: uuid }, restrict_mode: { type: string }, expires_at: { type: string, format: date-time }, revoked_at: { type: [string, 'null'], format: date-time }, access_count: { type: integer }, last_accessed_at: { type: [string, 'null'], format: date-time }, created_at: { type: string, format: date-time } }
    ShareLinkCreated:
      allOf:
        - { $ref: '#/components/schemas/ShareLink' }
        - { type: object, required: [token, url], properties: { token: { type: string, description: shown once }, url: { type: string } } }
    ViewSubscriptionInput:
      type: object
      properties:
        channels: { type: object, properties: { inbox: { type: boolean }, email: { type: boolean }, slack: { type: boolean }, teams: { type: boolean }, push: { type: boolean } } }
        delivery: { type: string, enum: [instant, daily, weekly], default: instant }
        is_paused: { type: boolean }
    ViewSubscription:
      allOf:
        - { $ref: '#/components/schemas/ViewSubscriptionInput' }
        - { type: object, required: [view_id, user_id], properties: { view_id: { type: string, format: uuid }, user_id: { type: string, format: uuid }, last_checked_at: { type: string, format: date-time }, last_error: { type: [string, 'null'] } } }
    PinInput:
      type: object
      required: [pin_type]
      properties: { pin_type: { type: string, enum: [team_tab, sidebar] }, team_id: { type: string, format: uuid }, for_user_id: { type: string, format: uuid, description: admin pins for another user or default when absent and scope team/workspace }, sort_key: { type: string } }
    ViewPin:
      type: object
      required: [id, pin_type, sort_key]
      properties: { id: { type: string, format: uuid }, pin_type: { type: string }, team_id: { type: [string, 'null'], format: uuid }, user_id: { type: [string, 'null'], format: uuid }, sort_key: { type: string } }
    QueryRequest:
      description: 'Shared request body of every entity query endpoint (POST /v1/issues/query, /v1/projects/query, /v1/customers/query) implemented by their modules with this module''s library'
      type: object
      properties:
        filter: { $ref: '#/components/schemas/FilterAst' }
        query_text: { type: string, maxLength: 8192 }
        order_by: { type: array, items: { $ref: '#/components/schemas/OrderTerm' }, maxItems: 3 }
        first: { type: integer, default: 50, maximum: 100 }
        after: { type: string }
        before: { type: string }
        last: { type: integer, maximum: 100 }
        count: { type: boolean, default: false }
        include_archived: { type: boolean, default: false }
```

## 5. Events, notifications, webhooks, realtime

Emitted (catalogue names; emitter module `views`, outbox in the same transaction; history rows to `planning_events` `entity_kind='view'`):
| Event | When | Payload deltas |
|---|---|---|
| `view.created` | `POST /v1/views`, `SeedSystem` (actor `system`) | none |
| `view.updated` | PATCH that changes name/filter/display/scope/customer_visible (also pin reorder does **not**) | `changed[]`, `version_id` |
| `view.deleted`, `view.restored` (04 addendum) | delete/restore | none |
| `view.shared` | `PUT /shares`: one event with `grants_added[]`, `grants_removed[]` (`principal_type` maps `target_type`, `rights` maps `permission`) | none |
| `view.version_restored` | restore | none |
| `view.subscribed`, `view.unsubscribed` | `PUT/DELETE /subscription` (user channel realtime) | `channel_pref` = first enabled channel or `digest` when delivery <> instant |
| `view.pinned`, `view.unpinned` | pins | none |
| `view.new_match` | matcher batch (one per subscriber per window) | none; notification type `view_match` (S12), payload capped 20 ids + count |
| `share_link.created`, `share_link.revoked`, `share_link.accessed` | share links (04 events; emitted by 04's share service API called from `views`) | `resource_type='view'` |
| `search.performed` (new, analytics only, sampled 1/10, batched) | each `GET /v1/search` | see addendum `F07-events.md` |
| `view.subscription_paused` (new) | matcher auto-pause (RULE-33) | see addendum |

Consumed: `issue.created`, `issue.updated`, `project.updated`, `customer.updated` (matcher, section 8.7); `member.removed`, `group.deleted`, `role.deleted`, `team.deleted`, `customer.deleted` (share cleanup: delete grants, `view.shared` removal diff); `user.deleted`/`member.removed` (own personal views reassigned via `reassign_user()`: personal views archived, shared views reassigned to admin per 01 contract); `label.deleted`, `status.deleted`, `custom_field.archived`, `project.deleted`, `team.deleted` (mark views referencing them with `warnings: filter.dangling_reference` at next run; no rewrite), `config_version.published` (registry cache bump), `workspace.entitlement_changed` (disable share links when `share_links` lost).

Webhooks: model `View` is not exposed (not in 12 section 9 list); no webhook payload changes. Realtime: channels `ws` (View created/updated/deleted for visible audiences, via `change_log.audience`), `user` (subscriptions, pins). `change_log.audience` for personal views = owner only; for shares = expanded principal list is **not** stored: the sync reader applies the visible-set query at read time (ADR-012 point 5).

Notification: `view_match` (S12) to the subscriber; channels per `notification_prefs` and subscription `channels`; digest per `delivery`. No new notification types.

## 6. Permissions and visibility

### 6.1 Atoms (operation -> atom -> scope -> audit)
| Operation | Atom (+condition) | Audit |
|---|---|---|
| List/get/run view | `view.read` + entity read atom; viewer principal always | none |
| Create personal | `view.create` | none (event) |
| Create team/workspace, edit system view, change scope | `view.create.shared` | log |
| Edit | `view.edit` AND (owner OR share `edit`) | log |
| Delete/restore | `view.delete` (owner or admin per `own_only`) | log |
| Share | `view.share` (own_only for non-admin: owner/edit-share holders may share only views they own or may edit); customer org grants `view.share.customer` | log / security |
| Share link, revoke | `view.share_link.manage` + entitlement `share_links`; snapshot `view.public_snapshot` + `public_snapshot` | security |
| Version restore | `view.version.restore` (own_only) | log |
| Pin team tab / pin for others | `view.pin`; own sidebar pin `me.layout.edit` | log |
| Subscribe | `view.subscribe` | none |
| Search | `search.use` + per-type read atom; attachments `search.attachments`; semantic `search.semantic`; reindex `search.reindex` | none / log |
| Recents, search history | `me.favorites.manage` (baseline for all member types) | none |

### 6.2 Visibility rules
1. **The viewer's predicate always applies**, never the owner's: `/items`, search, subscriptions (subscriber), share links (guest principal, `member_type='guest'`, never internal), widgets.
2. Customers/guests: can use `search.use` (condition `same_customer`), see views only when `customer_visible=true` and shared to their customer org (`saved_view_shares.target_type='customer'`) or when they own personal views (customers have `view.read`, no `view.create`: `view.create` is internal-only in the matrix: customers cannot create views; customer "views" are the fixed portal lists). Filter fields limited to `customer_filterable` (4.6). Comment deep search for customers only matches `visibility='external'` comments of visible issues (RULE-14).
3. Issue security levels: L1b is inside every compiled predicate; `security_level` filter keys behave per 04 9.7; search never returns, counts or ranks restricted issues for non-members (rank computed after visibility filter inside the same query; no `ts_rank` over invisible rows is observable). Snippets are generated only for rows that passed the predicate.
4. Internal comments never reach customers/guests: comment branch adds `c.visibility='external'` unless the viewer holds `comment.read.internal` (checked in snapshot). RLS restrictive policy on `comments` (02 D-issues-3) is a second line of defence.
5. Views list: viewer sees only views in the visible-set query (8.8.1). A view whose `filter` references things the viewer cannot see still opens; hidden parts evaluate empty (RULE-10).
6. Audit: share, share-link, public snapshot, scope change to workspace, delete of shared views write `audit_log`.

## 7. Business rules and edge cases (all testable)

**Filter and compiler**
- RULE-1 Every list compile requires a non-zero `authz.Fragment`; `filter.Compile` with zero value returns `ErrNoVisibility`. A static check (go vet analyzer `novisibility`) fails CI if any `filter.Compile` call site passes a literal empty fragment; a runtime test iterates the OpenAPI list operations and asserts SQL contains the fragment marker comment `/*vis*/`.
- RULE-2 User filter is always wrapped as `AND ( <user filter> )` inside the outer `WHERE`; an `or` at any level cannot escape the visibility predicate (test with `or:[{id:{eq:X}},{}]`).
- RULE-3 Unknown field/operator for the type -> `400 validation_failed`, `fields[{path:"filter.<path>", code:"filter.unknown_field"|"filter.bad_operator"}]`, i18n `filter.error.unknown_field`. Never executes partially.
- RULE-4 `neq`, `nin`, `notContains*`, `notStartsWith`, `notEndsWith` are null-safe (match NULL). `lt/lte/gt/gte` exclude NULL. SQL and JS must agree (conformance).
- RULE-5 `every` on an empty related set is true; `none` is `NOT EXISTS`; `some` is default.
- RULE-6 `contains` on `title` (any case variant) is case-insensitive; compiled as the residual predicate `i.title_text LIKE '%' || $n || '%'` over the candidate set of the leading constraints (team, status, assignee ... indexes 43-44, Spike patch (Nov 19), S8), **not** served by a trigram index; with no selective leading constraint, or a needle shorter than 3 characters, the shape is `Risky` (<= 10k candidate rows, else `filter.needle_too_short` / `filter.refine` warning). Free-text search (8.3) never uses this operator: it uses FTS prefix.
- RULE-7 Relative date values resolve with workspace TZ and one pinned `now` per request/matcher run; a long-running keyset walk reuses `now` stored in the cursor (`n` field) so pages are consistent.
- RULE-8 `me` resolves to the viewer; in a share link (guest) `me` has no user: `assignee:me` evaluates empty and `filter.me_unavailable` warning is returned. Implementation status (Dec 25 2026): `ErrMeUnavailable` exists in the Go resolver (api #267) but has no code string, no `CodeMeUnavailable` constant and no warning mapping yet; see the lane C DECISIONS proposal of Dec 25 2026 (filter codes, [OWNER] count question).
- RULE-9 Custom field filter on a field the viewer cannot view -> `filter.field_forbidden` (400); on archived/deleted def -> `filter.unknown_field`.
- RULE-10 Unknown or invisible referenced id (label, project, user, level) evaluates as the empty set and never errors with an existence-revealing message; the response is identical to a valid-but-empty reference.
- RULE-11 Limits (depth 6, 50 comparators, 64 KB, 8 EXISTS, 3 joins) enforced by `Validate`; `POST /v1/filters/validate` returns all problems at once (not only the first).
- RULE-12 `q`/`query_text`/`filter` that fail parsing never reach SQL; compile uses bind parameters only; the only dynamic SQL identifiers come from registry constants (allow-list), never from input. LIKE metacharacters are escaped.
- RULE-13 Cursor tampering/other-filter reuse -> `400 validation_failed code=invalid_cursor` (HMAC + `filter_hash` + `order` check).

**Search**
- RULE-14 Deep search: comment matches count only when the comment is not deleted and the viewer may read it (internal: `comment.read.internal`; customer/guest: external only); the parent issue must pass the full issue predicate. A comment hit never exposes comment text to a viewer who cannot read that comment (snippet is omitted, the issue may still match on other fields only).
- RULE-15 Result cap 500 per `type` per query. The 501st candidate triggers `capped=true`; pages beyond the 500th return empty; UI shows "refine your search".
- RULE-16 Ordering `relevance`: tier (exact key 0, started 1, unstarted/backlog 2, closed 3), then quantised score, then `updated_at desc`, then `id desc` (deterministic); `updated_at`/`created_at` orders are plain keyset.
- RULE-17 Key shorthand: `dq123`, `DQ 123`, `dq-123`, `#123` (only with a team context `team_id` in the filter or the `@team`), `123` alone only with team context. Resolves team key and aliases (`team_key_aliases`) and moved keys (`external_refs`), exact match is tier 0 and always first, even when it is closed; if the viewer cannot see the issue the shorthand yields nothing (no 403/404 difference).
- RULE-18 Operators: `"exact phrase"` (phrase proximity `<->`), `-word`, `OR`, `field:value` terms and `@` mentions. Words are ANDed. Stop-words: none (config `simple`). Terms shorter than 2 chars are ignored except in key shorthand. Max 12 terms and 500 chars, else `ql.too_complex`.
- RULE-19 `quick=true` appends `:*` prefix match to the last term, skips comments and snippets, caps 8 hits per type; used by the command menu server fallback and the top bar.
- RULE-20 Inline `@` tokens resolve client-side to chips; server accepts `@field:value` and bare `@name`; bare names resolved in priority team key > user (handle, then name) > status > label > priority > issue type; ambiguity (two kinds) leaves it as text and returns warning `ql.ambiguous_mention` with suggestions.
- RULE-21 Snippets: from `description_text` (B), `acceptance_criteria_text`/`resolution_notes_text` (C) or the best comment, 2 fragments of <= 24 words, highlighted with `<mark>`; HTML-escaped by the server; computed only for the returned page (<= 50 rows).
- RULE-22 (extended Nov 20 by F30 D-F30-3 and RULE-11, RULE-24) Search includes cold-archived stubs (`storage_tier='archived'`, not the user archive `archived_at`) only when `include_archived=true`; they match **title, Draqen key and any external source id** (and, when enabled in `archive.stub_search_fields`, the short excerpt), never body, comment or history text; results are labelled **Archived**, show the match reason and stub fields, accept only the facet filters enabled in that setting (`422 filter_not_searchable` otherwise), and open to the restored read-only issue. The search endpoint treats a query shaped like a key (`^[A-Za-z][A-Za-z0-9_]*-\d+$`, `owner/repo#n`, a uuid) as a source-id lookup first (index `ix_iei_lookup`, then trigram). For the user archive: search includes archived issues only when `include_archived=true`; deleted (trash) never; merged-away issues resolve via `merged_into_issue_id` in key shorthand only.
- RULE-23 Recents: `recent_searches` upsert on Enter or result open, not per keystroke; max 20; never shared; cleared by `DELETE /v1/search/recent`; `recent_items` writes are batched (60 s per item at server).
- RULE-24 Search is rate-limited by cost; `429` includes `Retry-After`; as-you-type clients debounce 120 ms and cancel in-flight requests.

**Views**
- RULE-25 View limits: 50 KB filter after normalisation guard (64 KB hard); per user 200 personal views (`views.max_personal`), 500 per workspace in team/workspace scope (`views.max_shared`) -> `422 validation_failed code=view.limit`.
- RULE-26 Names unique per (owner, scope, team) case-insensitively among non-deleted; duplicates get `(2)` suffix on create via UI, API returns `409 conflict code=view.name_taken`.
- RULE-27 Saving filter/display/name creates one `saved_view_versions` row in the same transaction; reorder (`sort_key`), pins, shares do not. `version` increments on every PATCH; `last_version_no` only on versioned changes.
- RULE-28 System views (`is_system`) cannot be deleted or renamed by non-admin; admin edit writes a version and keeps `system_key`; hide/reorder through `sort_key` and `user_prefs` per 04.
- RULE-29 Sharing: grants unique per `(target_type,target_id)`; `customer` needs `customer_visible=true` and `permission='view'` and `view.share.customer` + entitlement `service_desk`; revoking `customer_visible` removes customer grants and links restricted to a customer in the same transaction.
- RULE-30 Share links: expiry <= `share.max_expiry_days` (default 365), default `share.default_expiry_days`; token 32 random bytes, shown once, only hash stored; link principal is `guest` (never internal, security-level rows excluded, `include_internal` rejected); revoking is immediate (cache TTL 0 for revoked list); `public_snapshot` renders as the same guest principal and hides fields in `hide_fields` + internal-only fields.
- RULE-31 Subscription: allowed only on views the user can read; at most 50 per user; `instant` checks every 60 s worst case, event-driven normally within 60 s (D-F07-11); new matches = items that were **not matching at the previous evaluation** (inserted in `saved_view_subscription_seen`); an item leaving and re-entering after 90 days re-notifies; first subscription does not notify for existing matches (seed `seen` with the current set up to 5000 ids; larger sets are marked by watermark `last_checked_at`).
- RULE-32 Matcher evaluates as the **subscriber** (their visibility, their `me`): restricted rows and internal rows are never counted nor listed; `view.new_match` payload ids are re-checked against the subscriber predicate at notification render time.
- RULE-33 Matcher errors: compile/validation error increments `error_count`; at 5 consecutive errors the subscription is paused (`is_paused=true`, `last_error` set), `view.subscription_paused` emitted and the subscriber gets `system_notice`; editing the view resets counters.
- RULE-34 Deleting a view unsubscribes all subscribers (rows kept 30 days for restore, matcher skips `deleted_at is not null`); restore reactivates.
- RULE-35 Pins: team tab limit 12 per team, sidebar 30 per user; pin for others needs `view.pin`; a pinned view that becomes invisible to a viewer is hidden from that viewer's tab strip (dangling ignored).
- RULE-36 `view.edit` on a shared view by an edit-grantee never changes `owner_id`/shares; scope change only by owner or `view.create.shared` holder; demoting `workspace` -> `personal` keeps explicit grants only for the owner (others lose access; emits `view.shared` removal diff).
- RULE-37 Optimistic concurrency: PATCH without `expected_version` -> `400 validation_failed`; stale -> `409 conflict` with current view; UI shows merge/reload (ADR-012 point 8).
- RULE-38 Import/sync origin: views from Linear/Jira importers carry `origin='imported'`; filters are translated to AST by the importer; untranslatable parts are dropped and recorded as `change_note: "import: dropped <clause>"`. Deleting a user reassigns per `reassign_user()`.
- RULE-39 Tenant isolation: every query includes `workspace_id`; RLS holds; ids from other workspaces return 404; IDOR test: view id of another workspace/another user's personal view -> 404 (never 403).
- RULE-40 Plan limits: free plan: 20 personal views, no shared views limits beyond `views.max_shared`; share links need `share_links` (Pro); subscriptions on all plans. Values are settings with defaults (`views.max_personal=200`; free plan override 20 in plan table), enforcement error `entitlement_required` `feature=share_links` for links.
- RULE-41 Local engine parity: any filter that is `local_complete_hint=true` must give the same ordered ids locally and on the server for data inside the synced scope (conformance); when they differ the server wins and the store corrects itself (logged as `engine.divergence`).

## 8. Backend design

### 8.1 Package layout (one handler per file <= ~80 lines)
```
internal/filter/
  ast.go registry.go registry_issue.go registry_project.go registry_customer.go
  validate.go limits.go normalize.go hash.go reldate.go duration.go values.go (me/key/team resolution)
  compile.go compile_scalar.go compile_string.go compile_date.go compile_rel.go compile_custom.go compile_fts.go
  compile_vis.go (composition) order.go keyset.go cursor.go plan.go evaluate.go prefilter.go
internal/querylang/
  lexer.go parser.go ast_build.go negate.go sugar.go printer.go diag.go hints.go complete.go
internal/search/
  service.go request.go issues.go issues_comments.go projects.go documents.go customers.go users.go views.go
  rank.go tsquery.go snippet.go shorthand.go mentions.go command.go recents.go engine.go (interface)
internal/views/
  service.go visible.go create.go update.go delete.go restore.go versions.go shares.go sharelinks.go
  subscriptions.go matcher.go matcher_prefilter.go digest.go pins.go seed.go items.go limits.go
  http_list.go http_get.go http_create.go http_update.go http_delete.go http_restore.go http_items.go http_versions.go
  http_shares.go http_sharelinks.go http_subscription.go http_pins.go
internal/search/http_search.go http_command.go http_recent.go http_reindex.go
internal/filter/http_registry.go http_parse.go http_validate.go http_suggest.go
```
Packages `filter` and `querylang` have no DB access (pure; DB resolution through the injected `Resolver` interface), so they are unit/fuzz testable and reusable by rules and importers.

### 8.2 AST -> SQL compiler

#### 8.2.1 Pipeline
`Decode -> Validate (registry, limits, permission checks, value resolution through Resolver) -> Normalize -> Plan (constraint extraction) -> Emit`.
```go
func Compile(ctx Ctx, e Entity, n Normalized, vis authz.Fragment) (Compiled, error) {
    if vis.IsZero() { return Compiled{}, ErrNoVisibility }
    b := newBuilder(ctx.Args)                       // positional $n allocator shared with vis args
    resolved := resolveValues(ctx, e, n)            // me, keys, cycle:current, durations -> absolute (RULE-7)
    userSQL := emitNode(b, e, resolved, "i")        // parenthesised
    where := "i.workspace_id = " + b.Arg(ctx.WorkspaceID) +
             " AND /*vis*/ " + vis.SQL +             // vis args pre-bound with the same allocator
             " AND (" + userSQL + ")"
    return Compiled{Where: where, Args: b.Args(), Plan: planOf(resolved)}, nil
}
```
Emission order (explicit): tenant, `deleted_at IS NULL` (+ `archived_at IS NULL` unless `include_archived`), visibility (01 4.4 composition, which includes 02 6.2 for customers), user filter. `include_archived`/`deleted` toggles are **outside** the user AST, so a user filter cannot reach trash without `issue.restore` (compile flag only set by the trash endpoint).

#### 8.2.2 Comparator emission table (issue targets per 02 6.1; `col` = target column)
| AST | SQL |
|---|---|
| `eq/in` id, enum, number, bool | `col = $n` / `col = ANY($n::uuid[])` (one array parameter per comparator) |
| `neq` | `col IS DISTINCT FROM $n` |
| `nin` | `(col IS NULL OR NOT (col = ANY($n)))` |
| `null:true/false` | `col IS NULL` / `col IS NOT NULL` |
| `lt/lte/gt/gte` | `col < $n` ... |
| `eqIgnoreCase` | `lower(col) = $n` (needle folded in Go); for `title`: `i.title_text = $n` |
| `startsWith` | `col LIKE $n ESCAPE '\'` (`$n = escape(v) || '%'`); `title`: lower + `title_text LIKE` |
| `contains` / `containsIgnoreCase` | `col LIKE '%' ...` ; title: `i.title_text LIKE $n` (residual predicate over the leading-constraint candidates; **no trigram index**, D-F07-13; word search on titles goes through 8.3 FTS prefix); long text: FTS `i.search @@ $q` restricted to weights via `setweight` mask: description (B) `i.search @@ $q AND ts_rank_cd('{0,0,1,0}', ...)>0` is **not** used; instead documented as "FTS contains" and the registry label says "has words" |
| `search.contains` (free text) | `(i.search @@ $tsq OR EXISTS (SELECT 1 FROM comments c WHERE c.issue_id=i.id AND c.search @@ $tsq AND c.deleted_at IS NULL AND <comment visibility>))` |
| `state.type` | `i.status_category = ANY($n)` |
| `labels` some/none/every(list) | `EXISTS/NOT EXISTS (SELECT 1 FROM issue_labels il WHERE il.issue_id=i.id AND il.label_id = ANY($n))`; `every` of k ids: `(SELECT count(DISTINCT il.label_id) FROM issue_labels il WHERE il.issue_id=i.id AND il.label_id = ANY($n)) = k`; nested label filters (`name`) join `labels l` inside the EXISTS |
| to-many nested `F` | `EXISTS (SELECT 1 FROM <rel> r WHERE r.issue_id=i.id AND <emit(F, "r")>)`; `every F` = `NOT EXISTS (... AND NOT COALESCE(<emit(F)>, false))` |
| to-one nested (`assignee.email`, `project.status`, `customer.tier`) | `i.assignee_id IN (SELECT id FROM users WHERE ...)` for single-purpose lookups or a `LEFT JOIN` alias (limit 3); the planner uses the join only when the nested filter is selective, otherwise the `IN (subselect)` form (compiler chooses `IN` when the nested filter touches only one column) |
| `custom_fields.<k>` | section 4.5 / 02 6.3 |
| `or` at top level | plain `OR` (D-F07-7 default) |

All array parameters are typed (`$n::uuid[]`, `$n::text[]`); LIKE patterns escape `\ % _`; no string concatenation of values.

#### 8.2.3 Index usage rules
0. **Spike patch (Nov 19), S8 compile notes (all consistent with 01 4.4 and 05 7.2):** (a) the compiler intersects L1 and the team scope of every allowing L3 cell into one **effective team set**, emits `i.team_id = $T` (not `= ANY` on top of `= $T`) when a filter pins a team T and the composer proved T in the set (else `FALSE`), and omits the clause when the set equals all teams; (b) **every subquery** it emits (`issue_assignees`, `issue_labels`, `issue_shares`, comments, relations) carries `workspace_id = $ws` as a constant bind value (never only the correlated `i.workspace_id`) and the referenced table needs an index starting with `workspace_id` (without it `BYPASSRLS` workers ran 17 ms instead of 1 ms); (c) customer and guest actors compile to the **two-branch UNION** of 01 4.4 L2 (each branch `LIMIT :page`, outer sort + `LIMIT :page`), which also backs single GET, counts and search; (d) unpinned multi-team lists use the plain `= ANY($effective_teams)` on `ix_issues_ws_updated` (measured fastest: p95 1.2-3.8 ms for 3-40 teams); the LATERAL per-team merge, `EXISTS` on teams and temp-table forms measured equal or 2-5x slower and are not used unless the visible set is under about 1% of rows; (e) golden-SQL tests for these shapes and a compile budget of 0.003 ms (F00:U11). Measured at 1M issues, RLS on, 2 vCPU: list p95 1.2-8 ms (c=1), <= 40 ms (c=8) with indexes 43-44.
1. **Constraint extraction** (`plan.go`): walk the top-level AND conjuncts and collect equality/IN constraints on `team`, `project`, `cycle`, `milestone`, `status_category`, `status`, `assignee` (primary), `customer`, `creator`, `reporter`, `triage_state`. They are emitted **first and in sargable form** (`i.team_id = ANY($n)`), because the ordering indexes of 02 start with them (index list 02 section 5).
2. Sargable only: never wrap indexed columns in functions or casts (`lower(col)` only on columns with a matching functional index; title uses stored `title_text`); date comparisons use bind values of the column's type.
3. Order/index map (02 section 5) is the planner's contract: a CI test (`plan_test.go`) runs `EXPLAIN (FORMAT JSON)` against a 1M-row fixture for the canonical (filter, order) pairs below and asserts the index name appears and no `Seq Scan` on `issues`:
| Filter | Order | Expected index (02 3.6.1) |
|---|---|---|
| `team` | `manual` | 1 |
| `team` | `priority` | 2 |
| `team` + `state.type in (started,unstarted)` | `manual`/`priority` | 9 / 8 |
| `team` + `state.type=backlog` | `manual`/`priority` | 11 / 10 |
| `team` + `status` | `manual`/`priority` | 6 / 7 |
| `team` | `updated_at`/`created_at`/`due_date` | 3 / 4 / 5 |
| `team`+triage | `triage` | 12 |
| workspace, no team | `updated_at` / `priority` | 17 / 18 |
| workspace + `due_date` set open | `due_date` | 19 |
| `sla_due` set | `sla_due` | 14 (team) / 20 (ws) |
| `creator` / `reporter` | `created_at` | 21 / 22 |
| `assignee` (primary) | `updated_at` | 23 |
| `project` / `cycle` / `milestone` | `manual`/`priority` | 25 family |
| `customer` | `updated_at` | 26 |
| `search` | `relevance` / `updated_at` (quick) | 32 (prefix tsquery; 33 not used, S8) |
| `team` + `status` (Spike patch (Nov 19), S8) | `updated_at` | 43 |
| `team` + `assignee` (S8) | `updated_at` | 44 |
| bootstrap / delta by `sync_id` (F17, F26) | `sync_id` | 45 |
4. **Risky shapes** (`Plan.Risky`): top-level `OR` across unrelated indexed columns with order on `sla_due`/custom field; unindexed custom range; `contains` needle < 3 chars; `every` on large sets. Risky queries run as `SELECT ... FROM (SELECT ... WHERE ... ORDER BY ... LIMIT 10001) ORDER BY ... LIMIT :page` is **not** used for pages; instead the executor sets `SET LOCAL statement_timeout = '4s'` and wraps the candidate subquery with `LIMIT 10001`; if exactly 10001 rows are found the response carries `warnings: [{"code":"filter.refine"}]`. Others get `statement_timeout = 2s` (list) and the handler maps `57014` to `422 validation_failed code=filter.too_expensive` (with `refine` hint).
5. Counts (`count=true`): `SELECT count(*) FROM (SELECT 1 FROM issues i WHERE <same where> LIMIT 10001) t`; `count_capped=true` at 10001. Hidden counts (dashboards, views when `security.show_hidden_counts`): same query with `vis.NegatedForCount` (authz `ModeCountOnly`), returns a number only.

#### 8.2.4 Go evaluator port
Signatures as implemented are in 2.2 (api #272). Implemented semantics are in 8.6a.

`filter.Evaluate/Prefilter` are used by rules (conditions on `issue.*` events), the view matcher prefilter, and `customers.visibility_filter` pre-checks. They operate on a `Snapshot` map (event snapshot). They return `Tri` (true/false/unknown); unknown arises for fields not present in the snapshot or to-many relations when the snapshot lacks them. The matcher treats unknown as "maybe" and runs SQL. Conformance suite covers Go evaluator = SQL = JS on the shared datasets.

### 8.3 Search

#### 8.3.1 Engine interface and request
```go
type Request struct {
    Query string; Types []Type; Filter filter.AST; Order Order; Scope Scope; Mode Mode
    Quick bool; Snippets bool; IncludeArchived bool; First int; After *Cursor
}
type Response struct { Sections []Section; Query ParsedQuery; Warnings []Diag; TookMS int }
```
Pipeline: `querylang.Parse(q, ModeSearch)` -> split into `{tsquery terms, phrases, negations, field AST (filter), key shorthand}` -> AND `Request.Filter` -> per type search (issues in one query, others in parallel goroutines with `errgroup`, 150 ms soft deadline per type, partial results flagged `warnings: search.partial`).

#### 8.3.2 Issue query (hot SQL; visibility inside, cap before paging)
```sql
WITH q AS (SELECT to_tsquery('simple', $tsq) AS tsq, $qlow::text AS qlow),
hits_issue AS (   -- A: issue text
  SELECT i.id, ts_rank_cd('{0.1,0.2,0.4,1.0}', i.search, q.tsq, 32) AS r_fts, 'body' AS m
  FROM issues i, q
  WHERE i.workspace_id = $ws AND /*vis*/ <vis> AND i.deleted_at IS NULL AND (<archived>) AND (<user filter>)
    AND i.search @@ q.tsq
  ORDER BY r_fts DESC LIMIT 500),                       -- uses ix_issues_search (32); S8: ts_rank_cd over the candidates fails for rare words (p95 56-676 ms), see D-F07-14
hits_title AS (   -- B: title word-prefix (quick and fuzzy). Spike patch (Nov 19), S8 H9: FTS prefix, NOT trigram. $tsq_prefix = to_tsquery('simple', 'abc:*') built from the typed words (last word always prefix); served by ix_issues_search (32)
  SELECT i.id, 0.9::float8 AS r_trgm
  FROM issues i, q
  WHERE i.workspace_id = $ws AND /*vis*/ <vis> AND i.deleted_at IS NULL AND (<archived>) AND (<user filter>)
    AND i.search @@ $tsq_prefix
  ORDER BY i.updated_at DESC LIMIT 500),
hits_comment AS ( -- C: deep search through comments the viewer may read
  SELECT c.issue_id AS id, max(ts_rank_cd(c.search, q.tsq, 32)) AS r_c
  FROM comments c JOIN issues i ON i.id = c.issue_id AND i.workspace_id = c.workspace_id, q
  WHERE c.workspace_id = $ws AND c.deleted_at IS NULL AND c.search @@ q.tsq
    AND (<comment_visibility>)       -- 'c.visibility=''external''' OR true for viewers with comment.read.internal
    AND /*vis*/ <vis> AND i.deleted_at IS NULL AND (<archived>) AND (<user filter>)
  GROUP BY c.issue_id ORDER BY r_c DESC LIMIT 500),     -- ix_comments_search (Q7)
cand AS (
  SELECT i.id, i.updated_at, i.status_category, i.identifier_text,
         greatest(coalesce(a.r_fts,0), coalesce(c.r_c,0)*0.6, coalesce(t.r_trgm,0)*1.2) AS raw
  FROM (SELECT id FROM hits_issue UNION SELECT id FROM hits_title UNION SELECT id FROM hits_comment) u
  JOIN issues i ON i.id = u.id AND i.workspace_id = $ws
  LEFT JOIN hits_issue a USING (id) LEFT JOIN hits_title t USING (id) LEFT JOIN hits_comment c USING (id)),
ranked AS (
  SELECT cand.*, floor(raw * 1000)::int AS score,
         CASE WHEN id = ANY($key_ids) THEN 0
              WHEN status_category = 'started' THEN 1
              WHEN status_category IN ('unstarted','backlog') THEN 2 ELSE 3 END AS tier
  FROM cand ORDER BY tier, score DESC, updated_at DESC, id DESC LIMIT 500)     -- THE 500 CAP, after visibility
SELECT * FROM ranked
WHERE ($cursor_null OR (tier, -score, -extract(epoch FROM updated_at), id_desc_key) > (...))   -- keyset on (tier asc, score desc, updated_at desc, id desc), expanded by keyset.go
ORDER BY tier, score DESC, updated_at DESC, id DESC LIMIT $first + 1;
```
Notes: each branch applies visibility **before** its `LIMIT 500`, so no rank/cap leakage and a viewer never loses slots to invisible rows. Branch C is omitted when `Quick`. Branch B is omitted when the query has operators other than plain words. `key_ids` come from shorthand resolution (8.3.3), already visibility-checked by a point query `SELECT id FROM issues i WHERE team_id=$t AND number=$n AND <vis>`. Rank weights `{0.1,0.2,0.4,1.0}` = D,C,B,A (title A, description B, acceptance/resolution C). Comment hits weigh 0.6, title prefix hits 1.2 (constant score 0.9 inside `hits_title`; no similarity ranking). **Spike patch (Nov 19), S8 H9:** `Quick` mode (top bar, command menu) runs only the prefix branch ordered by `updated_at`, no `ts_rank` (measured p95 0.7-4.4 ms at c=1, 2-37 ms at c=8, 20 results; `plainto_tsquery` p95 8-67 ms rare words; trigram `LIKE '%w%'` 29-1,131 ms and up to 5.9 s at c=8 on the synthetic vocabulary; real titles not measured). Score ties are broken by `updated_at`, `id`. `capped` is true when `count(*) > 500` in the pre-LIMIT set (computed with `LIMIT 501` probe).
`<comment_visibility>`: `c.visibility = 'external'` for customer/guest or viewers lacking `comment.read.internal`; empty otherwise. For internal viewers an internal-comment hit sets `match='comment'` and the snippet notes `internal` (UI badge).

Other types (each `LIMIT 51`, own visibility fragment, plain `first`/`after` keyset on `(score desc, updated_at desc, id)`): projects (`projects.search @@` OR `name % q`, atom `project.read`), documents (`documents.search`, `doc.read`; internal-only so customers get none), customers (`customers.search`, `name %`, `customer.read`; internal only), users (`workspace_members` join `users` with `gin (name gin_trgm_ops)`, `email`, atom `member.read`; excludes `placeholder`/`stub`; customers cannot search users), views (`saved_views.search @@` or `name %`, visible-set query 8.8.1). Result cap 500 applies to every type.

#### 8.3.3 Key shorthand
```go
var keyRe = regexp.MustCompile(`^(?i)#?([a-z][a-z0-9]{1,9})[ -]?(\d{1,9})$|^#(\d{1,9})$`)
func ResolveKey(ctx, vis, q string, teamCtx *uuid.UUID) (ids []uuid.UUID, prefix bool)
```
1. match -> team key `K`, number `N` (or only `N` with `teamCtx`).
2. teams: `teams.key = K` (case-insensitive) UNION `team_key_aliases.key = K` (01 R13) restricted to teams the viewer sees (L1 snapshot, no query leak).
3. exact: `unique(team_id, number)`; moved issues: `external_refs` kind `issue_key` -> current id; merged: `merged_into_issue_id`.
4. prefix (query ends mid-number): `ix_issues_key_prefix` (31) `number::text LIKE 'N%'` top 10 by `number`, tier 0.
The resolved ids go through the same visibility fragment; invisible => not returned.

#### 8.3.4 Free-text -> tsquery builder (no raw user text in SQL)
Tokenise with `[\p{L}\p{N}_]+` (Unicode, lower-cased, NFC). Positive words `'w'` (last word `'w':*` when quick or query ends without space), phrases `'a' <-> 'b'`, negation `!'w'`, `OR` -> `|`; assemble and bind as `$tsq` into `to_tsquery('simple', $tsq)`. Length caps (RULE-18). The same tokeniser exists in JS for the local title search so that local and server matching of titles agree on tokens (not on ranking).

#### 8.3.5 Snippets
After the page is selected, run `ts_headline('simple', <text>, to_tsquery(...), 'StartSel=\u0001,StopSel=\u0002,MaxFragments=2,MaxWords=24,MinWords=8,FragmentDelimiter=" … "')` per hit on the best field (field chosen by `m` and cheap `i.search` weight test), for <= 50 rows. The server HTML-escapes the text and then maps `\u0001`->`<mark>` and `\u0002`->`</mark>`. Comment snippets re-check comment visibility (RULE-14). Source text is cut at 20k chars for headline cost.

#### 8.3.6 Recents
`POST /v1/search/recent` upsert `(user_id, md5(query))` bump `created_at` (04 10.3), prune to 20; `recent_items` upsert at most once per 60 s (04 10.2). Both are fire-and-forget from the client queue.

#### 8.3.7 Reindex and semantic hook
Search uses generated columns, so no index job is needed in normal operation. `POST /v1/search/reindex` enqueues job kind `search_reindex` (existing enum in events.md `job.started`) that runs `REINDEX INDEX CONCURRENTLY` for the five GIN indexes and `ANALYZE issues, comments`. Interface `search.Searcher` allows an OpenSearch implementation (D-F07-9); `Mode=semantic` returns `402 entitlement_required` unless `ai` and delegates to the future `embeddings` search module (not in this feature).

### 8.4 Query language (normative)

#### 8.4.1 Lexical and EBNF grammar (version `ql:1`)
```ebnf
query        = ws, [ or_expr ], ws ;
or_expr      = and_expr , { ws , or_kw , ws , and_expr } ;
and_expr     = unary , { ( ws , and_kw , ws | ws1 ) , unary } ;       (* implicit AND = whitespace *)
unary        = { neg } , primary ;
neg          = "-" | ( not_kw , ws1 ) ;
primary      = "(" , ws , or_expr , ws , ")"
             | mention
             | term ;
term         = field_term | has_term | free_text ;
field_term   = field , [ "." , modifier ] , op , value_list
             | field , [ "." , quant ] , ":" , group_opt                                 (* nested filter on related entity *)
             | field , "." , verb_cmp , ":" , cmp_args                                  (* direct comparator, no sugar (8.4.5a) *)
             | field , ".with" , ":" , with_group ;                                     (* several members of one key (8.4.5a) *)
verb_cmp     = "eq" | "neq" | "in" | "nin" ;
cmp_args     = value_list | "(" , ")" ;                   (* eq, neq: exactly one value; in, nin: one or more, or () = empty list *)
group_opt    = "(" , ws , [ or_expr , ws ] , ")" ;         (* empty only after a relation key; a bare "()" stays an error *)
with_group   = "(" , ws , member , { ws1 , member } , ws , ")" ;   (* 0 members: ql.empty_group; 1 member reads as that member *)
bool_kw      = "true" | "false" ;                   (* the value of a ".null:" member: null:true / null:false *)
member       = "." , verb_cmp , ":" , cmp_args | "." , "null" , ":" , bool_kw | "." , quant , ":" , group_opt | field_term ;  (* field_term on the related entity *)
has_term     = ( "has" | "no" ) , ":" , field ;                                   (* null:false / null:true *)
mention      = "@" , ( field , ":" , value_list | word ) ;                         (* inline filter chip; same AST as the field term *)
free_text    = word | phrase ;
field        = ident , { "." , ident } ;                    (* registry key or alias; custom: "cf." key | "custom_fields." key *)
modifier     = "contains" | "rcontains" | "icontains" | "starts" | "ends" | "eqi" ;  (* string comparators *)
quant        = "some" | "every" | "none" ;
op           = ":" | "=" | "!=" | "!:" | "<" | "<=" | ">" | ">=" ;
value_list   = value , { "," , value } ;
value        = word | phrase | duration | date | number | bool_kw ;
phrase       = '"' , { char - '"' | '\\"' | '\\\\' } , '"' ;
word         = wchar , { wchar } ;     wchar = any Unicode letter, digit, or one of  _ - . @ / # * + ;  (* may not start with "-" unless followed by digit-as-number in a value slot *)
duration     = [ "+" | "-" ] , ( iso_duration | short_duration ) ;
iso_duration = "P" , ... ISO-8601 ;  short_duration = digit+ , ( "m" | "h" | "d" | "w" | "mo" | "y" ) ;
date         = digit4 , "-" , digit2 , "-" , digit2 , [ "T" , time , [ zone ] ] | "today" | "yesterday" | "tomorrow" ;
or_kw        = "OR" | "or" | "||" ;   and_kw = "AND" | "and" | "&&" ;   not_kw = "NOT" | "not" ;
ws           = { " " | "\t" | "\n" } ;   ws1 = ( " " | "\t" | "\n" ) , ws ;
```
Rules: keywords are recognised only between terms; `-` negation binds to the following primary and must be attached (`-label:bug`); value lists cannot contain spaces unless quoted; field names are case-insensitive; values keep case. Max source length 8192, max nesting 6, max terms 50.

#### 8.4.2 Operator and comparator mapping (printer is the inverse; canonical forms bold)
| Text | AST comparator | Notes |
|---|---|---|
| `f:v` on enum/id/user/team/label/status/project/cycle/number/bool/date | **`eq`** | `f:a,b` -> `in` |
| `f=v` | `eq` (string fields: exact, case-sensitive) | `f=a,b` -> `in` |
| `f!=v`, `f!:v` | **`neq`** / list -> **`nin`** | null-safe |
| `f<v`, `f<=v`, `f>v`, `f>=v` | `lt lte gt gte` | number/date; `created>-2w` = newer than two weeks |
| `f:v` on string fields (`title`, `description`, `name`) | **`containsIgnoreCase`** | words, not FTS, except `search` |
| `f.contains:v` / `f.icontains:v` | `contains` / `containsIgnoreCase` | |
| `f.starts:v` / `f.ends:v` | `startsWith` / `endsWith` | |
| `f.eqi:v` | `eqIgnoreCase` | |
| negation `-X` or `NOT X` | pushdown (6.5): flips to `neq nin notContains notContainsIgnoreCase notStartsWith notEndsWith neqIgnoreCase gte/lte/lt/gt null:false|true none/some` | De Morgan on `and`/`or` |
| `has:f` / `no:f` | `null:false` / `null:true` (to-many: some exists / none) | |
| `f.some:( … )`, `f.every:( … )`, `f.none:( … )` | `{f:{some|every|none: F}}` | inner fields are of the related entity |
| `f:( … )` | `{f: F}` (default some) | to-one or to-many |
| free text `foo "bar baz" -qux` | `{"search":{"contains":"foo \"bar baz\" -qux"}}` | FTS web-search semantics |
| `@alice` bare | resolved to a field term (RULE-20) | |

Field sugar table (registry `aliases`/`sugar`, printed in canonical form): `assignee:me` -> `{"assignee":{"id":{"eq":"me"}}}`; `assignee:alice` -> `{"assignee":{"name":{"eqIgnoreCase":"alice"}}}` (D-F07-4: name; an id token is a UUID); `label:bug` -> `{"labels":{"name":{"eqIgnoreCase":"bug"}}}`; `status:started` (category word) -> `{"state":{"type":{"eq":"started"}}}`, `status:"In Review"` -> `{"state":{"name":{"eqIgnoreCase":"In Review"}}}`; `team:DQ` -> `{"team":{"eq":"DQ"}}`; `priority:high` -> `{"priority":{"eq":2}}`; `priority<=high` -> `lte 2` (and printer prints `priority:<=2` as `priority<=2`); `type:bug` -> `{"issue_type":{"name":{"eqIgnoreCase":"bug"}}}`; `project:"Web redesign"`; `cycle:current`; `parent:DQ-12`; `cf.<key>:v` -> `custom_fields.<key>`; `is:open` -> `state.type in (triage,backlog,unstarted,started)`; `is:closed`; `is:unassigned` -> `assignee null:true`; `has:attachments`; `due<P1W` / `due<+1w`.

#### 8.4.3 Errors, hints and suggestions
`Diag{code, start, end, message_key, args, hint, suggestions[]}`; codes: `ql.unterminated_string`, `ql.unexpected_token`, `ql.unbalanced_paren`, `ql.empty_group`, `ql.unknown_field` (suggest nearest by Damerau-Levenshtein <= 2 over keys+aliases, plus field of other entity: "assignee is a user field, did you mean `assignee:me`?"), `ql.bad_operator_for_type` (hint lists valid operators for that type), `ql.unknown_value` (suggest closest option; for enums list all), `ql.ambiguous_value`, `ql.bad_number`, `ql.bad_date` (hint format `YYYY-MM-DD` or `-2w`), `ql.bad_duration`, `ql.too_deep`, `ql.too_complex`, `ql.field_forbidden`, `ql.every_not_allowed`, `ql.negation_unsupported` (e.g. `-every:` of unsupported), `ql.ambiguous_mention`. The parser is **error tolerant**: it returns the best partial AST (`ast`) plus all diagnostics; the editor shows squiggles and a hint popover; the builder shows the AST of the valid parts and a banner for diagnostics. Messages are i18n keys `query.error.<code>` with args (e.g. `field`, `expected`). Error spans are UTF-16 offsets (JS native), Go converts from byte offsets in `diag.go`.

#### 8.4.4 Parser
Hand-written lexer + recursive descent with precedence `NOT > AND > OR`; one scanner per language over the same token spec (`contract/conformance/query/tokens.json`). No parser generator, so error recovery is explicit: on error skip to next whitespace/`)` at the same nesting level and continue (`sync` set). Output builder `ast_build.go`: build a boolean tree then `negate.go` pushes NOT down and `Normalize` produces canonical AST. `Resolver` (names -> ids) is optional: the client parser leaves names as nested `name` comparators (no network), the server may canonicalise to ids on save (`resolve_values` in `/filters/parse`; saved views store whatever the AST says, names stay valid after renames only if resolved to ids: the UI **resolves to ids on save** and the printer prints ids back as the display name through the registry (D-F07-4)).

#### 8.4.5 Printer and round trip
`Print(ast)` emits canonical text: fields sorted by registry order, `and` flat with spaces, `or` groups parenthesised, lists comma-joined, quoting only when needed, durations ISO (`-P2W`; short form optional via `PrintOpts.ShortDurations` for UI display only), ids replaced by names when the resolver supplies a display map. Properties (tested by conformance and property tests):
- P1 `Normalize(Parse(Print(a)).ast) == Normalize(a)` for every valid AST `a` (all comparators are printable).
- P2 `Print(Parse(t)) == Print(Parse(Print(Parse(t))))` (idempotent canonicalisation).
- P3 Parser outputs of Go and JS are byte-equal after canonical JSON.
- P4 The builder edits the AST; the text view is `Print(ast)`; the text edit replaces the AST only when `diagnostics` has no errors, otherwise the builder keeps the last valid AST and shows the banner.
`query_text` in `saved_views` is an optional cache (04): server re-derives with `Print` when absent or when its hash does not match the AST (`Print(ast)` is the truth).

#### 8.4.5a Printer grammar extension (normative, confirmed Dec 21 2026)
The EBNF of these additions is in 8.4.1 (`verb_cmp`, `cmp_args`, `group_opt`, `with_group`, `member`, `bool_kw`) and, with the implementation notes, in `internal/filter/QL-GRAMMAR.md` of the api repo (F07-U08). Printer: members of `with` are sorted (comparators alphabetical, then quantifiers, then related-entity terms in registry order); `-f.with:(...)` and `-f.every:()` are `ql.negation_unsupported` and never printed; a member name is written once.
Confirmed by Michael (CEO) as Michael's call, not owner words, on top of the owner answer (B63-GRAM1, B89-MICHAELGRAM). The 12-row syntax of `docs/build/lanes/C/DECISIONS.md` (section 'Dec 15 2026: F07 printer grammar') is normative with these rules:
- **Language marker.** `ql:1` is extended and NOT bumped: every new spelling is a parse error today, so no existing text changes meaning.
- **P1 size caveat (owner, B89-GRAMP1SIZE1).** P1 holds for every valid filter whose text fits the limits of 8.4.1 (8192 bytes, 50 terms, 6 levels), EXCEPT an empty object on a scalar key (`{"priority":{}}`): `Validate` accepts it today but it has no spelling, **Decided Dec 23 2026 (owner words "yes to recommended", Dec 23 2026, recorded as B91-EMPTYOBJ1): `Validate` stays unchanged, `{"priority":{}}` stays accepted and is the single documented non-printable exception to P1 (JSON-only in the editor).** The editor shows such a filter as JSON only, like a filter above the limits. Any wording elsewhere in this document that calls an empty object on a scalar key `invalid` is replaced by this rule (Dec 23 2026). A valid filter above those limits has no text form and the editor shows it as JSON only. `Validate` is not tightened and nothing is rewritten.
- **`.rcontains`.** The name is kept. The printer emits `.rcontains` only where `.contains` would map to containsIgnoreCase; `-title.contains:x` gives notContainsIgnoreCase.
- **`with`.** The full EBNF (member production, `bool_kw` tied to `null`, `.in:` and `.nin:` members including empty) is written by lane C in the F07-U08 pull request. The printer sorts members. `with` with 0 members is an error; with 1 member the printer uses the direct form. `with` is reserved as a nested field name (lane C checks that no related entity has a field `with`). `-f.every:()` keeps `ql.negation_unsupported` and the printer never emits it.
- **Direct comparators on relation keys (row 12).** Includes `state.nin:x,y`, `state.in:()`, `state.nin:()` and quoted values that contain a comma. `f.eq:me` on a relation key is the literal `me`, with no sugar.
- **Custom-field keys.** Reserving `eq neq in nin rcontains with` as custom-field keys is HELD as a separate decision (F06 RULE-39 and the data model). Until it is classified the keys stay unreserved and `cf.in` resolves by longest field match first.
- **Conformance cases (F07-U10).** Nested quantifiers; a 6-deep chain mixing `with` and quantifiers; empty groups in non-quantifier positions (`a:() b` and `or ()` stay errors); `with` with 0 or 1 members; a negative-to-positive fixture for each form that was an error.

#### 8.4.6 Shared conformance suite (`draqen-api/contract/conformance/query/`, mirrored read-only into `draqen-ui/packages/query-lang/conformance/` by CI sync job `sync-conformance`)
```
tokens.json              token spec (names, regexes) used by both lexers
registry.fixture.json    frozen registry (issue/project/customer) for parser tests
parse-cases.jsonl        {"id","entity","text","ast","diagnostics":[{code,start,end}]}      ~400 cases
print-cases.jsonl        {"id","entity","ast","text"}                                         ~300
roundtrip-cases.jsonl    {"id","entity","text"} (parse->print->parse equal)                   ~200
error-cases.jsonl        {"id","text","expected":[{code,start,end,hint_key,suggestion_texts}]} ~150
sem-cases.jsonl          {"id","entity","ast","now","tz","viewer","dataset":"ds-small|ds-rel|ds-custom","expected_ids":[]}  ~350
order-cases.jsonl        {"id","order_by","dataset","expected_ids","cursor_walk":{"first":3}} ~80
reldate-cases.jsonl      {"id","now","tz","value","column_type","expected"}                  ~80 (DST, month end, leap day)
fold-cases.jsonl         NFC/case-fold/LIKE-escape strings, Turkish i, German ß, emoji
datasets/ds-*.json       issues/users/labels/projects/custom fields (seeded to PG and the JS store)
fuzz/seeds/*.txt         corpus for Go fuzz and fast-check
```
Runners: Go `go test ./internal/querylang ./internal/filter -run Conformance` (parser, printer, evaluator, **and SQL** against Postgres in Floci/docker: dataset loaded, `expected_ids` compared), JS `vitest packages/query-lang packages/query-engine` (parser, printer, evaluator over IndexedDB-less in-memory store). CI job `conformance-diff` fails if any case result differs between Go and JS, if the fixtures changed without a `ql_version` or `registry_version` note, or if a new registry field lacks `sem` cases (coverage check lists every (field, comparator) pair). Differential fuzz: 200 random ASTs per PR (2000 nightly) generated from the registry; compares Go SQL vs Go evaluator vs JS evaluator over `ds-rand` (1000 issues); mismatch prints a minimised AST.

### 8.5 Keyset pagination for every ordering
Cursor = base64url(JSON `{v:1, o:"<ordering id>", d:[…values…], fh:"<filter_hash8>", n:"<now iso for relative dates>", id:"<uuid>"}`) + HMAC-SHA256 (per-workspace key from the secrets store), max 512 bytes. `after`/`before` mutually exclusive with `first`/`last`. Direction reversed for `last/before` and results flipped.

Orderings (`order.go` registry; every ordering ends with `id` tie-break in the same direction as its last sort column; "nulls" = where NULL rows sort):
| `order_by` | SQL sort tuple | Index (02) | NULL handling |
|---|---|---|---|
| `manual` | `(sort_key COLLATE "C", id)` asc | 1, 6, 9, 11, 25 | none (not null) |
| `priority` (default list) | `(priority_sort asc, updated_at desc, id desc)` | 2, 7, 8, 10, 18 | none (`priority_sort` generated, 0 -> 5) |
| `updated_at` (default `desc`) | `(updated_at, id)` dir | 3, 17, 23 | none |
| `created_at` | `(created_at, id)` | 4, 21, 22, Q5 | none |
| `due_date` | `(due_date asc nulls last, id asc)`; desc: `(due_date desc nulls last, id desc)` | 5, 19 | NULL last in both directions; two-phase keyset |
| `start_date` | same as due_date on `start_date` | (no dedicated index; candidate cap applies; warning `filter.unindexed_order`) | NULL last |
| `completed_at` | `(completed_at desc nulls last, id desc)` | Q6 | NULL last |
| `sla_due` | `(sla_next_due_at asc nulls last, id asc)`; second phase for NULL rows ordered `(last_customer_reply_at desc nulls last, id)` as in 02 index 14 | 14, 20 | phase 2 |
| `estimate` | `(estimate desc nulls last, id desc)` | none (cap) | NULL last |
| `demand` | `(demand_customer_count desc, id desc)` (team) / `(demand_revenue_cents desc, id desc)` (workspace) | 16 | none |
| `triage` | `(triage_entered_at asc, id asc)` | 12 | none |
| `relevance` | search only: `(tier asc, score desc, updated_at desc, id desc)` | candidate set | none |
| projects: `name`, `target_date`, `updated_at`, `priority`, `health` | per 04 project indexes; `name` = `(lower(name) COLLATE "C", id)`; `target_date asc nulls last` | 04 5.1 indexes | NULL last |
| customers: `name`, `health_score`, `open_issue_count`, `updated_at` | per 05 3.2 indexes | | NULL last |
Mixed directions (e.g. `priority`) expand to an OR chain the planner maps to the index:
```
(priority_sort > $p) OR (priority_sort = $p AND updated_at < $u) OR (priority_sort = $p AND updated_at = $u AND id < $id)
```
Algorithm (`keyset.go`):
```go
func Keyset(o OrderSQL, c *Cursor, dir Direction) (string, []any, error) {
    if c == nil { return "", nil, nil }
    cols := o.Cols                    // [{expr, asc bool, nullsLast bool}], last is id
    var ors []string
    for i := range cols {             // prefix equality on cols[:i], strict compare on cols[i]
        ands := []string{}
        for j := 0; j < i; j++ { ands = append(ands, eqNullSafe(cols[j], c.d[j])) }
        ands = append(ands, strictAfter(cols[i], c.d[i], dir)) // handles NULL phases
        ors = append(ors, "("+strings.Join(ands, " AND ")+")")
    }
    return "(" + strings.Join(ors, " OR ") + ")", args, nil
}
// strictAfter for nullable ASC NULLS LAST col: cursor value non-null -> (col > $v OR col IS NULL); cursor null -> false for this col (NULL phase continues on the next col)
// eqNullSafe: col IS NOT DISTINCT FROM $v
```
Page fetch: `LIMIT first+1`; `has_next_page = len>first`; `end_cursor` from the last returned row. `before`: reverse order, `LIMIT last+1`, reverse results. Guarantees tested: **no duplicates and no gaps** while rows are inserted/updated between pages, when the cursor row itself moved (cursor is a position, not a row), across NULL phases, with 10k-row ties on the primary column, and for `last/before` symmetric walk (property test: walking forward then backward yields the same sequence). Stability across relative dates via `n` in the cursor (RULE-7).

### 8.6 Matcher and Prefilter semantics
`Tri` evaluation: `Prefilter` extracts the conjunctive top-level constraints that are decidable from an event snapshot (`team`, `state.type`, `status`, `priority`, `assignee`, `project`, `cycle`, `labels` (when snapshot has `label_ids`), `customer`, `issue_type`, `channel`), returns `False` only when a constraint is definitely violated. Everything else is `Unknown` (never `False`). Used only to skip SQL probes (RULE-31/32); the SQL probe is authoritative.

### 8.6a Implemented evaluator and Prefilter semantics (api #272, F07-U07)
Status: IMPLEMENTED. Items tagged "Michael's call, derived from B93" are his reading, not owner words. Items marked DOC GAP are recorded for Michael.
- **Prefilter (Michael's call, derived from B93).** Keeps only top-level AND constraints on the 8.6 fields; answers `False` or `Unknown`, never `True`.
- **Logic.** Kleene three-valued, step budget 1<<20, context cancellation, no panics on malformed input. The filter is validated for the viewer first, so hidden or forbidden fields return `InvalidFilterError` and are never read. `Evaluate` returns `ErrIndeterminate` when the result is Unknown.
- **NULL (Michael's call, derived from B93).** A positive comparator on NULL is false. The null-safe negations (`neq`, `nin`, `not*`) are true. A key absent from the snapshot gives Unknown.
- **Empty `in`/`nin`.** `in []` is false, `nin []` is true (also on NULL).
- **Case folding.** NFC then `cases.Fold()` on both sides; bytewise code point comparison; no locale collation.
- **Long text.** `contains` on `description`, `acceptance_criteria`, `resolution_notes` gives Unknown (SQL uses FTS there).
- **`ci_only` titles.** `contains` and `notContains` are case-insensitive.
- **Dates.** Date columns compare as `YYYY-MM-DD` in the workspace time zone. On a datetime, `lt/lte/gt/gte` compare the instant; `eq`/`neq` use the whole-day range.
- **Relations.** A missing to-one relation does not match. A to-many with the key present and nil is the empty set (`every` true, `none` true, `some` false); with the key absent it is Unknown.
- **References.** A key without a Resolver is `ErrUnknownReference` (a sentinel whose text is `filter.unknown_reference`, but no `Code*` constant or response mapping yet: see the proposal in `docs/build/lanes/C/DECISIONS.md`, Dec 25 2026); a hidden reference is an empty set.
- **DOC GAP: custom-field `me`.** The registry does not keep the custom-field type, so a custom select option literally named `me` is read as the viewer.
- **DOC GAP: sem-cases.** "Go evaluator equals SQL on sem-cases" completes with F07-U04 (compiler) and F07-U10 (conformance suite). The fixtures are Go test data today (`internal/filter/testdata/sem-cases-issue.jsonl`, `sem-ds-small.json`); F07-U10 moves them to `contract/conformance/query/`.

### 8.7 Subscriptions and matcher (worker `view-matcher`, queue `dq-events-views`)
Inputs: events `issue.created|updated`, `project.updated`, `customer.updated` (events.md) plus tick `tick-views` (5 min safety net, D-plan-3 poll). Algorithm per workspace batch:
```
1. load active subscriptions grouped by view (cache by workspace, bump on view.updated/subscribed/unsubscribed)
2. changed := entity ids and snapshots from the event batch (coalesce per entity, <= 500 ids per run)
3. for each view V with subscribers S:
     pf := Prefilter(V.filter)             // in-memory skip
     ids := {id in changed | pf(snapshot[id]) != False}
     if ids empty: continue
     for each distinct visibility class of subscribers (group by member_type, snapshot hash) :   // many subscribers share a class
         rows := SELECT i.id FROM issues i WHERE i.workspace_id=$ws AND i.id = ANY($ids)
                 AND <vis(subscriber class)> AND (<filter with me=subscriber>) ;     // me differs => per subscriber if filter uses me, else per class
         for each subscriber in class: new := rows - seen(sub) ; insert into saved_view_subscription_seen ON CONFLICT DO NOTHING RETURNING entity_id
     emit view.new_match (batched per subscriber per window; digest => stored with notified_at null)
4. watermark last_match_sync_id advanced per subscription
```
Poll (`tick-views`): per due subscription (`planning.claim_due_view_subscriptions`) run the view query as the subscriber with `updated_at > last_checked_at AND id NOT IN (seen)` LIMIT 200 (04 D-plan-3). Digest job (`tick-daily`/weekly): `notified_at is null` rows grouped per subscription -> one `view.new_match`. `me`-dependent filters are evaluated per subscriber; others per visibility class. Cost bound: <= 50 subscriptions/user, ids <= 500/run, SQL uses PK `id = ANY` so cost is O(ids); load test in section 11.

### 8.8 Views service
#### 8.8.1 Visible-set query (list and single get share it)
```sql
SELECT v.* FROM saved_views v
WHERE v.workspace_id = $ws AND v.deleted_at IS NULL AND ($incl_arch OR v.archived_at IS NULL)
  AND ( (v.scope='personal' AND v.owner_id = $uid)
     OR (v.scope='workspace' AND $member_type='internal')
     OR (v.scope='team' AND v.team_id = ANY($visible_team_ids) AND $member_type='internal')
     OR EXISTS (SELECT 1 FROM saved_view_shares s WHERE s.workspace_id=v.workspace_id AND s.saved_view_id=v.id
          AND (s.expires_at IS NULL OR s.expires_at > now())
          AND ( (s.target_type='user' AND s.target_id=$uid) OR (s.target_type='group' AND s.target_id = ANY($group_ids))
             OR (s.target_type='role' AND s.target_id = ANY($role_ids)) OR (s.target_type='team' AND s.target_id = ANY($my_team_ids))
             OR (s.target_type='customer' AND s.target_id = $cust AND v.customer_visible)
             OR (s.target_type='workspace' AND $member_type='internal') )) )
  AND ($member_type='internal' OR v.customer_visible OR v.owner_id = $uid)        -- customers: only customer_visible
  AND ($entity IS NULL OR v.entity_type=$entity) AND ($team IS NULL OR v.team_id=$team)
  AND (keyset on (v.sort_key COLLATE "C", v.id))
ORDER BY v.sort_key COLLATE "C", v.id LIMIT $first+1;      -- indexes of 04 9.1 + (workspace_id,target_type,target_id,saved_view_id)
```
`my_rights`: owner > highest share permission > `view` (workspace/team scope without share = `view`, except `view.create.shared` holders get `edit`).
#### 8.8.2 Run (`/items`)
```go
func RunItems(ctx, a authz.Actor, v View, p PageReq) (Page, error) {
    ast := filter.Normalize(v.Filter)                       // extra_filter ANDed
    vis := authz.SQL(authz.Plan(a, atomFor(v.EntityType)), "i", cols)   // viewer, not owner
    if a.IsCustomerOrGuest() { ast = restrictToCustomerFilterable(ast) } // reject non-customer-filterable fields
    return listQuery(ctx, v.EntityType, ast, vis, order(v.Display, p), p)
}
```
`order` defaults from `display.order_by` (04 9.8), mapped to orderings above; `manual` only allowed when grouping compatible (04 9.8 rules), else falls back to `priority`.
#### 8.8.3 Versions, shares, pins, share links
Update transaction: `SELECT ... FOR UPDATE` view; check `expected_version`; compute changed keys; if filter/display/name changed: insert `saved_view_versions` (`version_no = last_version_no+1`); update row (`version=version+1`, `last_version_no`); `planning_events` + `outbox` (`view.updated` with `changed[]`, `version_id`); `audit` when scope changes. Restore creates a new version copying the target. Shares: diff old vs new grant set, delete/insert, validate each principal against its table (service, composite FK tenant check), single `view.shared`. Share links: `token = base64url(rand32)`, store `sha256`, `share_links` insert with `target_type='view'`, `config={"v":1,"hide_fields":[…]}`, emits `share_link.created`; `public_snapshot` writes an enqueued job `share.snapshot.render` (04). Pins per 04 9.6, unique constraint races return the existing row.
#### 8.8.4 Seeding
`views.SeedSystem(tx, teamID, keys)` inserts rows with `system_key` (`team.all`, `team.active`, `team.backlog`, `team.board`, `team.triage`, `queue.*`, `customers.all`, `my.*`) and their ASTs (examples: `team.active`: `{"and":[{"team":{"eq":"<team_id>"}},{"state":{"type":{"in":["unstarted","started"]}}}]}`; `queue.unassigned`: `{"team":..., "assignee":{"null":true}, "state":{"type":{"nin":["completed","canceled"]}}}`; `queue.breaching_soon`: `{"sla_state":{"in":["at_risk","breached"]}}` ordered `sla_due`; `queue.waiting_on_customer`: `{"sla_state":{"eq":"paused"}}` ordered `last_customer_reply_at`). Idempotent via the 04 unique on `(workspace, coalesce(team,NIL), system_key)` with `ON CONFLICT DO NOTHING`. Team ids inside seeded ASTs are replaced by `team` key at seed time so a team rename/move cannot break them.

### 8.9 Command menu providers (server side)
`GET /v1/search/command`: `prefix` selects provider; empty prefix and `q` empty returns recents (`recent_items` join titles via the visible-set lookups); non-empty `q` without prefix runs `issue` + `view` + action providers (actions are client-side only). Providers: `i` issues (shorthand + FTS prefix on `search`, Spike patch (Nov 19), S8 H9), `p` projects, `u` members, `t` teams (visible teams), `l` labels, `f` favorites (own, by title), `d` documents, `v` views, `c` customers (internal, `customer.read`). Each returns `{kind,id,title,subtitle,icon,url,score}`; permission and plan filtering is server-side (an entry the viewer cannot read never appears). 20 items max, 5 per type for mixed. p95 target < 80 ms (cost 5).

### 8.10 Local query engine contract (ADR-012 point 4)
Package `@draqen/query-engine` runs in the sync worker (F26 hosts; this doc owns semantics). Pure TypeScript, no DOM, no network, deterministic.
**Spike patch (Nov 19), S7 H5-H7 (prototype results for this contract):** a columnar worker engine implemented the filter AST including the null-safe `neq`/`nin`/`notContains*` semantics and relative durations (`-P7D`, `P0D`) and was compared with an independent naive evaluator on 20 queries over 100k rows (counts equal, ordering checked). Ordering ties need millisecond precision then `id` (packed sort keys have second precision; equal-second runs are re-ordered by exact ms). Measured p95 at 100k: single constraints 0.06-0.19 ms, widest query (title substring scan, no token index) 13.8 ms, 108-combination matrix worst 16.2 ms; CI budgets 50k < 10 ms, 100k < 30 ms. Not implemented in the prototype: live-query incremental patches, token index for search, workspace-timezone calendar maths (UTC only), the full conformance suite beyond the 20 queries.
```ts
export interface EngineStore {                       // implemented by F26 over its entity maps + indexes
  issues: Map<Id, IssueRow>; byTeam: Map<Id,Set<Id>>; byStatus; byAssignee; byProject; byCycle; byLabel;
  users; teams; labels; statuses; projects; cycles; customFieldDefs; coverage: Coverage;   // coverage per team: {fullHistory:boolean, horizonIso:string|null, hasClosed:boolean}
  me: UserRef; tz: string; now(): Date;
}
export interface LocalQuery { entity: 'issue'|'project'|'customer'; filter: Filter; orderBy: OrderTerm[]; group?: GroupSpec; after?: Cursor; first?: number; search?: string }
export interface LocalResult { ids: Id[]; cursor: Cursor|null; total: number; complete: boolean; fallback?: { reason: FallbackReason; query: ServerQuery } ; warnings: Diag[] }
export type FallbackReason = 'field_not_local' | 'outside_scope' | 'text_beyond_title' | 'security_sensitive' | 'coverage_partial' | 'entity_not_synced';
export function createEngine(store: EngineStore): { run(q: LocalQuery): LocalResult; count(f: Filter): CountResult; explain(q): Plan; subscribe(q, cb): Unsub };
```
Rules:
1. **Same semantics**: evaluator implements section 4.2 exactly (null-safe negations, `every` on empty, relative dates with store tz and one `now` per run). Verified by the conformance suite (RULE-41).
2. **Index-driven candidate set**: from the top-level constraints extracted exactly like `plan.go` (team, status, assignee, project, cycle, label), intersect smallest index sets, then evaluate the full AST per candidate; fall back to scanning `byTeam` of synced teams when no constraint; with no team constraint scan is limited to the user's synced teams.
3. **Completeness (`complete`)**: true only when ALL hold: (a) every field is `local:true` in the registry; (b) the filter implies a team set within the synced teams (`teams subset`) or the workspace is fully synced (`coverage.fullHistory` for all teams); (c) for each team either `coverage.fullHistory` or the filter implies the synced window: `state.type` set inside open categories (`triage,backlog,unstarted,started`) **or** `updated_at >= horizon` (interval analysis `implies()`, conservative); (d) no `search` term beyond titles+keys (`text_beyond_title` otherwise); (e) viewer is internal (customers/guests are server-driven, ADR-012 point 5); (f) no `security_level` filter (`security_sensitive`) and no hidden-count request; (g) `custom_fields` only for fields synced in `custom`.
4. **Fallback**: when `complete=false` the engine still returns the local partial immediately (rows are already rendered, flagged `provisional`) and emits `fallback.query` = the same `LocalQuery` as a server `QueryRequest`; F26 runs it through RTK Query (`/v1/issues/query`), merges rows into the store (cached), and re-runs the local `run` so the UI converges without reordering jank: merged rows are placed by the same comparator; the list keeps scroll anchor via the row key.
5. **Ordering parity**: comparators are implemented from the same order registry (generated JSON from Go `order.go`: `contract/conformance/query/order.registry.json`) including NULL-last and `priority_sort`; cursors produced locally are *not* valid on the server and vice versa; the local pager uses an offset into the sorted id array (cheap, stable per `store.version`).
6. **Local search**: key shorthand (team key + number from `byKey` map), title tokens (prefix map, same tokeniser as 8.3.4), `-word`, phrase on title; results are tagged `provisional` and merged with server `/v1/search?quick=true`. Never claims completeness beyond titles/keys.
7. **Grouping/sub-grouping/search-in-view** operate on the already filtered id list: `group(ids, spec)` single pass; group order from registries (status position, priority, etc.).
8. **Perf budgets**: 50k issues in memory: single constraint + one comparator < 8 ms; full scan with 5 comparators < 60 ms in the worker; first result paint of a view from IndexedDB-warmed store < 100 ms; engine memory overhead < 40 MB at 50k issues; indexes maintained incrementally on each sync packet (no rebuild).
9. **Versioning**: engine exposes `registry_version`/`ql_version`; if the server registry hash differs after bootstrap, the engine hot-swaps the registry from `/v1/filters/registry` (ETag) before running.
10. **Failure**: any exception in the engine -> `complete=false`, reason `field_not_local`, server query used, error logged `engine.error` (never blocks the UI).

## 9. UI design

Feature folders: `src/features/filters/` (builder, editor, chips, pickers), `src/features/views/`, `src/features/search/`, `src/features/command-menu/`; shared pure packages `packages/query-lang`, `packages/query-engine`. Pages: `ui/views-search-home.md`, `ui/issue-list.md` toolbar.

### 9.1 Components
| Component (file) | Props | States |
|---|---|---|
| `FilterBar` (`filters/FilterBar.tsx`) | `entity`, `value: Filter`, `onChange`, `mode: 'builder'|'text'`, `onSaveView` | loading registry (skeleton chips only on first ever load), ready, invalid text (banner), read-only (no edit right), offline (registry from cache) |
| `FilterBuilder` (`FilterBuilder.tsx`, `GroupNode.tsx`, `ConditionRow.tsx`) | AST tree editing: AND/OR groups (max depth 6, UI hint at 3), field select, operator select (types from registry), value editor | row error (red outline + hint), empty ("Add filter"), too complex warning |
| `FieldPicker` | fuzzy field combobox, grouped (Core, People, Planning, SLA, Customer, Custom) | |
| `ValueEditor` variants (`UserValue`, `LabelValue`, `StatusValue`, `DateValue` with absolute/relative toggle and "P2W" presets, `NumberValue`, `EnumValue`, `CustomFieldValue`) | `field`, `op`, `value`, `onChange` | options from local store (instant), server suggest fallback `/filters/suggest` with spinner on the input only |
| `QueryEditor` (`QueryEditor.tsx`, CodeMirror 6, lazy chunk) | `value: string`, `entity`, `diagnostics`, `onChange(text, ast)` | typing, diagnostics (squiggles + hint popover with Tab to apply suggestion), autocomplete open, plain `<input>` fallback on phone and when the chunk fails |
| `FilterChips` | read-only chip row for active filters (click opens editor on that condition, `X` removes) | overflow "+3" |
| `QueryHistory` | last 20 text queries (local, per entity) and examples | |
| `ViewsPage` (`views/ViewsPage.tsx`) | route `/views` (`G V`), tabs Personal / Team / Workspace / Shared with me / Favorites, entity-type switch (Issues, Projects, Customers), search | loading (skeleton first time), empty per tab with CTA, error retry with request id, forbidden (customer without `view.read`), offline (cached list) |
| `ViewRow` | name, icon, owner, scope badge, subscribers dot, last updated, row actions (open, favorite, pin, share, subscribe, duplicate, delete) | |
| `SaveViewDialog` (`Alt+V`) | name, scope (personal default), team, customer-visible toggle, preview count (local engine) | name taken error |
| `ShareViewDialog` | grants editor (user/group/role/team/workspace/customer org with view/edit), share links tab (create, expiry, customer restriction, public snapshot, copy, revoke), "who can see" preview | link token shown once with copy |
| `SubscribeViewDialog` | channels, delivery (instant/daily/weekly), pause | |
| `ViewVersionsPanel` | version list, diff summary (filter text diff), restore | |
| `ViewHeader` (in list pages) | view name + dirty indicator ("Modified" + Save / Save as new / Reset), pin/subscribe/share menu | |
| `SearchPage` (`search/SearchPage.tsx`, route `/search?q=`) | grouped sections (Issues, Projects, Documents, Customers, People, Views), order select (relevance/updated/created), inline `@` chips, filter builder toggle, "refine your search" after 500, snippet rows | loading (per-section skeletons on first search), empty ("No results" with suggestions: remove filters, check spelling, deep search toggle), partial (`warnings`), error, forbidden, offline (local title matches only, banner) |
| `SearchInput` (top bar `/`) | opens `CommandMenu` in search mode | |
| `SearchResultRow` | key, title with `<mark>` (sanitised, only `<mark>`), status, assignee avatar, snippet line, "match in comment" badge | |
| `RecentSearches` | list with clear | |
| `CommandMenu` (`command-menu/CommandMenu.tsx`, `Mod+K`) | providers registry, prefix chip (`i `, `p `, ...), sections, recents on empty, footer hints | open < 50 ms (no network), local results instantly, server results appended with `aria-busy` |
| `providers/*` (`issues.ts`, `projects.ts`, `people.ts`, `teams.ts`, `labels.ts`, `favorites.ts`, `documents.ts`, `views.ts`, `customers.ts`, `actions.ts`) | `provide(query, ctx): AsyncIterable<CommandItem[]>` local first, then server | permission/plan filtered via store `myPermissions` and server |

### 9.2 Sync-store entities and local indexes (F26)
Read/write: `savedViews` (own + visible), `savedViewPins`, `savedViewSubscriptions` (own), `favorites`, `recentItems`, `recentSearches` (local first, flushed in batches), plus read of `teams`, `users`, `labels`, `statuses`, `projects`, `cycles`, `issues`, `customFieldDefs`, `filterRegistry` (cached with ETag in IndexedDB key `registry:<entity>`), `queryHistory` (local only). Local indexes (worker): the engine indexes of 8.10, `titleTokens` (prefix map over in-scope issue titles and identifiers), `viewsByName` (token index), `recentOrder`. Views of other users shared with me are delivered by delta sync (visible-set at read time).

### 9.3 Mutations (optimistic, rollback)
| Mutation | Optimistic | Rollback / errors |
|---|---|---|
| Create view | insert with client UUIDv7, sort_key local | 4xx: remove + toast with reason; `409 view.name_taken`: inline field error and keep dialog |
| Update (rename, filter, display) | apply to store, queue `PATCH` with `expected_version` | `409`: merge/reload prompt showing the server version; `403`: revert + toast |
| Delete | hide + toast "Deleted · Undo (Mod+Z)" -> `POST /restore` | on failure re-show |
| Share / links | non-optimistic for links (token shown from response), optimistic for grants | |
| Subscribe/unsubscribe, pin/unpin, favorite | optimistic | revert + toast |
| Record recents | local only immediately, queued flush (batched) | silent retry |
Everything goes through the persisted mutation queue (ADR-012 point 3) with `Idempotency-Key`; offline writes are allowed except share links.

### 9.4 Keyboard (references `08-keyboard-shortcuts.md`)
`F` filter menu, `Alt+V` save view, `Shift+V` display options (owned by list), `G V` Views page, `/` quick search, `Mod+K` command menu, `Mod+F` search in view (local), `O` then `I` recents, `Mod+Shift+Space F` toggle builder/text (proposed, added to shortcuts data), `Esc` close layers, `Enter` open result, `Mod+Enter` open in new tab, `Tab` accept suggestion in editor, `J/K` or arrows in results (roving tabindex), `1`..`6` jump search sections in `SearchPage` (proposed). All bindings are data in `shortcuts.json`.

### 9.5 i18n keys (new, namespaces `filter.*`, `query.*`, `views.*`, `search.*`, `cmdk.*`)
`search.archived.badge`, `search.archived.heading`, `search.archived.matched_title|matched_key|matched_external_id|matched_excerpt`, `search.archived.note`, `search.archived.filter_unavailable`, `filter.field.<key>` (generated per registry), `filter.op.<comparator>`, `filter.group.and|or`, `filter.add`, `filter.clear`, `filter.empty`, `filter.error.unknown_field|bad_operator|too_deep|too_many_comparators|too_large|field_forbidden|bad_duration|refine|too_expensive|me_unavailable|unindexed_custom_field|dangling_reference`, `filter.every_hint`, `filter.relative.<unit>`, `query.toggle.builder|text`, `query.placeholder`, `query.examples.*`, `query.error.<ql code>` (with args), `query.history`, `views.tab.personal|team|workspace|shared|favorites`, `views.empty.*`, `views.save.*`, `views.share.*`, `views.link.*`, `views.subscribe.*`, `views.version.*`, `views.error.name_taken|limit|system_immutable`, `views.dirty`, `search.placeholder`, `search.section.<type>`, `search.order.*`, `search.refine`, `search.no_results`, `search.partial`, `search.match_in_comment`, `search.recent`, `search.clear_recent`, `cmdk.prefix.<p>`, `cmdk.placeholder`, `cmdk.empty`, `cmdk.recent`, `cmdk.footer.*`. Pseudo-locale test must show no truncation of filter chips.

### 9.6 Accessibility, responsive, smoothness, Shadow DOM
- A11y: builder is a tree (`role="tree"`, `treeitem`, roving tabindex, `aria-level`), every row operable by keyboard; editor exposes `role="combobox"` with `aria-activedescendant`, diagnostics in an `aria-live="polite"` region and per-error `aria-describedby`; command menu follows the combobox/listbox pattern (`aria-selected`, `aria-busy`); search results are a labelled landmark per section; `<mark>` conveys match by bold weight too (not colour only); focus restored to the trigger on close; focus rings visible; reduced motion respected.
- Responsive: builder collapses to stacked rows on tablet; phone uses text input plus chips and a bottom sheet for conditions; CodeMirror disabled on phone; views list single column with swipe actions; command menu full-screen sheet.
- Smoothness (ADR-012): filter changes run the local engine in the worker (< 100 ms perceived, no spinner), list updates are windowed; popovers 120-180 ms ease-out, transform/opacity only; no layout shift when the server merge arrives (anchor by row key); skeletons only first ever load; typing in the editor never blocks (parse in worker for >2 KB texts, main thread otherwise); debounced diagnostics 80 ms; search requests debounced 120 ms with `AbortController`; prefetch the editor chunk on `F` hover/idle; command menu opens from memory (< 50 ms).
- Shadow DOM: popovers/menus render into a portal container inside the shadow root; CodeMirror stylesheet adopted via `adoptedStyleSheets` on the shadow root, selection/focus use `shadowRoot.activeElement`; global shortcuts bound on the module root and `window` with `composedPath()` checks; no host storage keys; IndexedDB names per ADR-012 point 10; clipboard via `navigator.clipboard` with focus inside the shadow tree; `Esc` handling does not leak to the host page.

## 10. Work units

| ID | Title | Side | Slice | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|---|
| F07-U01 | Contract + schemas + fixtures skeleton | docs/infra |  | `draqen-api/contract/views-search.yaml`, `contract/schemas/filter-ast.v1.json`, `contract/conformance/query/{tokens.json,registry.fixture.json}` | F2 contract | OpenAPI lints (Spectral), filter-ast schema validates `04` 9.7 examples; mock server serves every path | S | all |
| F07-U02 | Registry (issue/project/customer) + Validate + Normalize + hash | api |  | `internal/filter/{ast,registry,registry_issue,registry_project,registry_customer,validate,limits,normalize,hash}.go` + tests | U01, fields.Defs | every key of 04 9.7 present; limits enforced; normal-form properties; `GET /filters/registry` | M | U03, U05 |
| F07-U03 | Relative dates, durations, value resolution | api |  | `internal/filter/{reldate,duration,values}.go` | U02 | `reldate-cases` pass incl. DST, leap day, month end | S | U02 |
| F07-U04 | Compiler core + visibility composition | api |  | `internal/filter/{compile,compile_scalar,compile_string,compile_date,compile_vis,plan}.go` | U02, U03, authz.SQL | sem-cases (scalar/string/date) pass on PG; golden SQL for the S8 shapes of 8.2.3 note 0 (effective team set, constant `workspace_id` in subqueries, customer UNION; Spike patch (Nov 19)); `ErrNoVisibility`; `/*vis*/` marker test; injection tests | L | U05 |
| F07-U05 | Relations, to-many, custom fields, FTS node | api |  | `internal/filter/{compile_rel,compile_custom,compile_fts}.go` | U04 | `some/every/none` cases; custom field GIN + expression index; limits on EXISTS | M | U06 |
| F07-U06 | Ordering + keyset + cursor | api |  | `internal/filter/{order,keyset,cursor}.go`, `order.registry.json` | U04 | `order-cases` and walk property tests (no dup/gap, back/forward symmetry, NULL phases, ties) | M | U05 |
| F07-U07 | Go evaluator + Prefilter | api |  | `internal/filter/{evaluate,prefilter}.go` | U02 | Go evaluator equals SQL on `sem-cases` | M | U04 |
| F07-U08 | Go lexer/parser/printer/diag | api |  | `internal/querylang/{lexer,parser,ast_build,negate,sugar,printer,diag,hints}.go` | U02 | parse/print/roundtrip/error cases pass; fuzz 5 min no panic | L | U09 |
| F07-U09 | JS `query-lang` package (parser, printer, normalize, complete) | ui |  | `draqen-ui/packages/query-lang/src/*.ts` | U01 | same conformance cases pass in vitest; < 12 KB gzip; no DOM deps | L | U08 |
| F07-U10 | Conformance suite assets + CI job | infra |  | `contract/conformance/query/*.jsonl`, `datasets/*.json`, CI `conformance-diff`, `sync-conformance` | U08, U09 | suite counts per file met; Go vs JS diff job red on injected divergence | M | U11 |
| F07-U11 | Filter HTTP endpoints | api |  | `internal/filter/http_{registry,parse,validate,suggest}.go` | U02, U08 | contract tests; `ParseResponse` for sample texts; suggest respects atoms | M | U10 |
| F07-U12 | Search core (issues): tsquery (prefix form), ranking, cap, keyset, shorthand | api |  | `internal/search/{service,request,issues,issues_comments,rank,tsquery,shorthand,mentions}.go` | U04, U06, U08 | EXPLAIN uses indexes 31 and 32 (prefix `to_tsquery('simple','abc:*')`; no trigram on titles, Spike patch (Nov 19), S8); Quick p95 < 40 ms at c=8 on 1M issues; cap 500; relevance order deterministic; shorthand cases | L | U13 |
| F07-U13 | Search other types + snippets + recents + command + reindex | api |  | `internal/search/{projects,documents,customers,users,views,snippet,command,recents,engine}.go`, `http_{search,command,recent,reindex}.go` | U12 | snippet escaping tests; visibility tests per type; command p95 < 80 ms | L | U12 |
| F07-U14 | Views service: CRUD, versions, visible set, seed (service layer) | api |  | `internal/views/{service,visible,create,update,delete,restore,versions,limits,seed,items}.go` | U04, U06 | RULE-25..28, 36, 37; visible-set query tests; `SeedSystem` idempotent | L | U15 |
| F07-U30 | Views HTTP handlers (list, get, create, update, delete, restore, items, versions) | api |  | `internal/views/http_{list,get,create,update,delete,restore,items,versions}.go` | F07-U14 | handlers bind/validate/call service/serialise only; ETag and `expected_version` per contract; permission atoms and entitlement keys enforced; handler tests with fake service | M | U15 |
| F07-U15 | Shares, share links, pins | api |  | `internal/views/{shares,sharelinks,pins}.go`, `http_{shares,sharelinks,pins}.go` | U14 | RULE-29/30/35; token shown once; guest principal tests | M | U16 |
| F07-U16 | Subscriptions + matcher + digest | api |  | `internal/views/{subscriptions,matcher,matcher_prefilter,digest}.go`, `http_subscription.go`, worker wiring | U07, U14 | RULE-31..34; loads: 10k subs x 500 ids/run < 2 s; no restricted leak test | L | U15 |
| F07-U17 | Events, outbox, audit, rate cost wiring | api |  | `internal/views/events.go`, `internal/search/events.go`, addenda `catalogs/addenda/F07-*.md` | U14 | every emitted name exists in catalogue + addendum; audit rows verified | S | U15 |
| F07-U18 | JS query engine | ui |  | `draqen-ui/packages/query-engine/src/{engine,types,store,evaluate,candidates,order,reldate,group,localsearch,registry_swap,index}.ts` | U09, F26 store contract | sem/order/reldate cases pass; completeness rules table-tested; perf budget tests | L | U19 |
| F07-U19 | Filter UI: FilterBar, builder, pickers, chips | ui |  | `src/features/filters/{FilterBar,FilterBuilder,GroupNode,ConditionRow,FieldPicker,ValueEditor,FilterChips}.tsx`, `src/features/filters/index.ts` | U09, U11, mocks | builder<->text round trip e2e; keyboard-only operable; axe clean | L | U18, U20 |
| F07-U20 | Query editor (CodeMirror) | ui |  | `src/features/filters/QueryEditor.tsx`, `src/features/filters/cm-lang.ts`, `src/features/filters/QueryHistory.tsx` | U09 | squiggles + hints from conformance error cases; chunk < 60 KB gz lazy; Shadow DOM styles | M | U19 |
| F07-U21 | Views UI: list page, save dialog, header, share/subscribe/versions dialogs | ui |  | `src/features/views/*` | U14-U16 mocks, U19 | tabs, create/edit/restore flows, optimistic + rollback tests | L | U22 |
| F07-U22 | Search UI: page, top bar input, rows, recents | ui |  | `src/features/search/*` | U12, U13 mocks | grouped sections, cap message, snippets sanitised, offline mode | M | U21, U23 |
| F07-U23 | Command menu + providers | ui |  | `src/features/command-menu/*` | U18, F26 | opens < 50 ms; local-first providers; prefix chips; permission filtering | M | U22 |
| F07-U24 | Seed/fixtures/mocks | infra |  | `draqen-api/testdata/f07/*`, `draqen-ui/mocks/f07/*` (MSW handlers) | U01 | mock server returns realistic pages; 1M-issue seed script | S | all |
| F07-U25 | Contract tests | api |  | `draqen-api/internal/{filter,search,views}/contract_test.go` | U01, U11, U13, U15 | OpenAPI conformance (schemathesis-style) green on all paths | S | U26 |
| F07-U26 | Perf + EXPLAIN + load tests | infra |  | `tests/perf/f07_*.go`, k6 scripts | U12, U14, U16 | budgets of section 11 met at 1M issues | M | U25 |
| F07-U27 | E2E (Playwright) | ui |  | `e2e/f07/*.spec.ts` | U19-U23 | flows in section 11 pass incl. offline/fallback | M | - |
| F07-U28 | Docs | docs |  | `docs/api/query-language.md`, `docs/user/search-and-views.md` | U08 | grammar page generated from EBNF; examples executed in CI | S | all |
| F07-U29 | Predicate compiler export of the JS engine | ui |  | `draqen-ui/packages/query-engine/src/{predicate,accessor}.ts`, exported as `compilePredicate` | U18 | `compilePredicate(filter: Filter, ctx: {me, tz, now, registry}): (row: RowAccessor) => boolean`, `RowAccessor = (field: string) => unknown` (slot-based accessors allowed); same `ast-sem-*`/`reldate`/`str-fold` conformance cases pass through it; returns `{unsupported: FallbackReason}` for non-local fields; zero allocations per row on scalar filters (bench 50k rows < 8 ms) | S | U19-U23 |
| F07-U31 | Sync provider for view | api |  | `internal/views/syncprov/view.go` | F07-U14, F17-U14 | Registers `syncapi.Provider{Type, Bootstrap, Hydrate, Coarse}` for View with visible-set projection (personal, team, workspace, shared) in Hydrate; tombstone reasons `deleted` and `access_revoked`; no existence leak for `out_of_scope`. Test: leak matrix (S1, customer, guest, team change) and Hydrate(500 ids) p95 < 120 ms | M | F17-U14 |
| F07-U32 | API: duplicate view, change owner, move scope, export CSV | api |  | `internal/views/{duplicate,owner,move,export_csv}.go`, `http_{duplicate,owner,move,export}.go` | F07-U14, F07-U30, F07-U15 | `POST /v1/views/{id}/duplicate`, `PUT /v1/views/{id}/owner`, `POST /v1/views/{id}/move`, `GET /v1/views/{id}/export.csv` per `ui/issue-list-surfaces.md` 7; RULE-26 name suffix and `view.name_taken`; RULE-36 owner and scope rules; CSV through the viewer's predicate with a 50,000 row cap (over it the F21 export job); atoms `view.create`, `view.create.shared`, `view.edit`, `export.view`; events `view.created` (copy) and `view.updated`; contract tests | M | F07-U33 |
| F07-U33 | UI: saved-view `...` menu (Issue view options), view details panel with its own menu, favorite star, shared `viewActions` registry | ui |  | `src/features/view-menu/{ViewOptionsMenu,ViewDetailsPanel,ViewOwnerPicker,MoveViewMenu}.tsx`, `src/features/view-menu/viewActions.ts` | F07-U21, F07-U32 | Menu rows and omission rules of `ui/issue-list-surfaces.md` 7; Owner and Move to pickers; Export issues as CSV downloads; Slack notifications row only with `chat_integrations`; details panel and menu share one registry; axe 0 serious | M | F07-U32 |
| F07-U34 | API: `saved_views.insights` (measure, slice, segment, options) in view create and PATCH; per-user override | api | after | `internal/views/insights_spec.go`, `schemas/insights.v1.json` | F07-U14, F07-U30 | `insights` JSON validated against `insights.v1.json` (enum values equal F08 insights request); stored with the view version; personal override table reused (`saved_view_user_state`); entitlement `view_insights` on write (402) | S | F08-U42 |

## 11. Test plan

**Unit**: comparator semantics table (4.2) cell by cell on PG and JS; relative dates (DST transition days in `Europe/Berlin`, `America/Sao_Paulo`, leap day, month end clamp); string folding (Turkish dotted i, `ß`, NFC/NFD) and LIKE escaping (`50%_off`, `\`); normalisation properties; cursor HMAC; tsquery builder (quotes, unicode, `:*`, injection chars `'`, `&`, `|`, `!`, `\`); key shorthand matrix (`dq123`, `DQ 123`, `dq-123`, `#123` without team, moved keys, aliases); parser error recovery (each `ql.*` code with spans); printer idempotency.
**Contract**: OpenAPI conformance for every path in 4a; problem+json shapes; `filter.*`/`ql.*` codes in `fields[]`.
**Conformance**: section 8.4.6 suite across Go parser, JS parser, Go evaluator, JS evaluator, SQL; differential fuzz per PR/nightly; coverage check (every registry field x comparator has a case).
**Integration (Floci/docker PG16)**: 1M-issue seed; each canonical (filter, order) pair asserts index (8.2.3) via `EXPLAIN`; keyset walks of 10k rows with concurrent inserts/updates/deletes (no dup/gap); `neq` null rows; `every` on empty; custom field GIN vs expression index switch; deep search with 200k comments; matcher end-to-end (create issue -> `view.new_match` within 60 s); digest batching; share link open as guest; public snapshot; versions restore; share expiry.
**Security**: (1) tenant isolation: views/search/ids across two workspaces (404, never 403); RLS tests with missing GUC fails closed; (2) visibility: for a matrix of viewers (admin, dev with private team, customer org mode, customer own mode, guest with share, member without security level, level member, override admin with `admins_see_all` on/off) assert search, `/items`, counts, keyset, snippets, key shorthand never reveal restricted rows; timing test: invisible vs non-existent key within 5% latency (no oracle); (3) comments: internal comment text never in customer response or snippet; (4) IDOR on view ids, share-link ids, subscription of another user, pins for another user; (5) injection: SQLi corpus in every string comparator and `q`, tsquery metacharacters, LIKE wildcards, huge `in` arrays, deeply nested AST (limits), regexp DoS in parser (linear time test with 1 MB-capped input rejected at 8 KB), prototype pollution keys (`__proto__`) in AST JS; (6) cursor forgery; (7) user filter cannot remove visibility (`or` escape test, `not` simulations); (8) customer filter field allow-list; (9) XSS: snippets with `<script>` and `<mark>` in content render escaped.
**Performance (1M issues, 10M comments, 10k users)**: `GET /issues/query` filter+order list p95 < 150 ms (budget row "API list endpoint"); search issues p95 < 200 ms server side (budget), quick search p95 < 80 ms; command menu server fallback p95 < 80 ms; views list p95 < 100 ms with 5k views; matcher: 10k active subscriptions, 500 changed ids/run in < 2 s; filter validate/parse p95 < 30 ms; local engine on 50k issues single-constraint filter < 8 ms, 5 comparators < 60 ms, view switch paint < 100 ms; query editor typing: no long task > 50 ms with 2 KB text; bundle budgets: `query-lang` < 12 KB gz, editor chunk < 60 KB gz lazy, engine in worker chunk.
**Accessibility**: axe on builder, editor, views list, search page, command menu; keyboard-only flows (build a filter, save a view, subscribe, run search, use command prefix); screen reader tests (NVDA/VoiceOver scripts) for combobox + live diagnostics; contrast of `<mark>` in light/dark/high contrast; reduced motion.
**i18n**: pseudo-locale (long strings, RTL) on chips and dialogs; Unicode queries (CJK, Arabic, emoji) through parser, tsquery and snippet; filter field labels from terminology overrides (03 `terminology`) honoured.
**Migration**: request Q1-Q3, Q5-Q7 migrations up/down on a 1M-row DB (CONCURRENTLY, lock timeout), views with `filter_schema_version=1` upgrade path stub (`filters.Upgrade(v)` identity at v1, test harness for v2 shape), importer-generated views validate.
**E2E (Playwright)**: build filter in builder -> text view shows same -> edit text -> builder updates; invalid text shows hint and keeps last valid AST; save view (`Alt+V`) personal -> share to team -> teammate sees it; subscribe -> create matching issue in another session -> inbox notification; pin as team tab; version restore; offline: filter local list, search shows local title matches + banner; server fallback merge without scroll jump; `/` search with `@assignee:me`, phrase, `-word`, key shorthand; 500 cap message; command menu prefixes `i p u t l f d v c`; customer portal user sees only customer-filterable fields and no internal comment hits.

## 12. Observability

Log fields (structured, no query text at info level for privacy, only hashes): `req_id, ws, user, entity, filter_hash, ql_version, registry_version, compile_ms, exec_ms, rows, candidate_capped, risky, order, cursor_used, vis_layers, engine=pg|local, timed_out`. Search logs: `query_hash, query_len, types, sections{count,capped}, took_ms, key_hit, partial`. Raw query text is logged only at debug in non-prod and in `search.performed` analytics (workspace opt-in setting `search.log_queries`, default off).
Metrics: `filter_compile_seconds`, `filter_validation_failures_total{code}`, `list_query_seconds{entity,order,index_hint}`, `list_query_timeouts_total`, `filter_refine_warnings_total`, `search_seconds{type,quick}`, `search_results_capped_total`, `search_zero_results_total` (ratio drives relevance work), `search_partial_total`, `command_menu_server_seconds`, `views_run_seconds`, `view_matcher_lag_seconds`, `view_matcher_batch_ids`, `view_new_match_total`, `view_subscription_paused_total`, `views_total{scope}`, `share_links_active`, `engine_divergence_total` (client-reported via `POST /v1/telemetry/ui` batched: engine vs server mismatch), `engine_fallback_total{reason}`, `query_parse_errors_total{code}` (client-reported, no text).
Traces: spans `filter.validate`, `filter.compile`, `db.list`, `search.issues`, `search.comments`, `search.snippets`, `views.run`, `matcher.batch`; attributes include `plan.constraints`, `plan.index_expected`.
Alarms: p95 search > 300 ms 10 min; list p95 > 250 ms; matcher lag > 5 min; `engine_divergence_total` > 0.1% of runs; conformance CI red blocks release; timeouts > 0.5%; zero-result ratio spike (+50% vs 7-day).
Dashboards: "Query health" (compile/exec latency by order, timeouts, refine rate), "Search" (latency, zero results, caps, partials), "Views" (counts, matcher lag, subscriptions, share links), "Local engine" (fallback reasons, divergence).
Slow query log: statements > 1 s with `filter_hash`, `plan`, auto-captured `EXPLAIN` in staging.

## 13. Rollout

- Entitlement/flags: `core` (everything default on); `share_links`, `public_snapshot`, `search_attachments`, `ai`; feature flags `f07.local_engine` (client-side engine, default on, kill switch falls back to server queries only), `f07.matcher_events` (event-driven matcher; off => poll only), `f07.search_comments` (branch C), `f07.query_editor` (CodeMirror), `f07.workspace_created_order` (Q5 index present).
- Kill switches: `f07.local_engine=off` (all lists server-driven), `f07.search_comments=off` (if comment GIN slow), `view_subscriptions.paused` workspace setting (stop matcher). Statement timeouts are settings (`query.list_timeout_ms`, default 2000).
- Settings keys (registry contributions to 03/06): `views.max_personal` (200), `views.max_shared` (500), `views.max_subscriptions_per_user` (50), `search.log_queries` (false), `query.list_timeout_ms` (2000), `query.risky_timeout_ms` (4000). Job kinds: `views.thin_versions` (04), `views.match_tick`, `views.digest`, `search_reindex` (existing enum), `search.prune_recents`. Retention keys: `views.versions` (04), `recent_searches` (newest 20), `recent_items` (100/90 days), `saved_view_subscription_seen` (90 days). Notification type: `view_match` (S12). No new entitlements.
- Migrations order: 04 requests Q1-Q3 -> 02 requests Q5-Q7 (CONCURRENTLY) -> deploy API (compiler dark-launched behind existing list endpoints: compare old/new SQL results in shadow mode for one week on internal workspace: `engine=shadow`, log divergences) -> deploy UI.
- Backfills: none for data; `saved_views.query_text` re-derived lazily; seeded system views by blueprint application (and an admin job `views.reseed_system` for existing teams).
- Docs to update: `12-api-conventions.md` section 5 (null-safe `neq`, `search` key, text mapping), `ui/views-search-home.md` (prefix `v`,`c`, shortcuts), `08-keyboard-shortcuts.md` (proposed rows), `04` 9.7 registry note (`search`), `catalogs` (via addenda F07).

## 14. DECISIONS-NEEDED
| ID | Question | Options | Recommended default (used in this doc) | Impact if wrong |
|---|---|---|---|---|
| D-F07-1 | Text operator for strings: `f:v` | (a) containsIgnoreCase, (b) eq | (a) contains-ignore-case; `=` for exact; `.starts/.ends/.eqi/.contains` modifiers | Users expecting exact match get extra rows; cheap to flip because grammar is versioned (`ql:1`) but saved texts are re-derived from AST, so no data migration |
| D-F07-2 | Null semantics of `neq/nin/notContains` | (a) include NULL (null-safe), (b) SQL default (exclude NULL) | (a) include NULL (matches "everything except X" intuition; `assignee neq me` includes unassigned) | Counts differ from Linear for `neq` on nullable fields; fix = flip compiler/evaluator in one place, conformance cases updated |
| D-F07-3 | Prefix `f ` in command menu | (a) favorites, (b) filters/features | (a) favorites (own) | Muscle memory mismatch with `ui/shell.md`; one provider swap |
| D-F07-4 | How text names map to users/labels | (a) nested `name` comparators resolved to ids on save, (b) store ids only, (c) names only | (a): text/AST keep names while editing, UI resolves to ids at save and prints names from the registry | Renamed labels/users in old saved views if stored as names (mitigated by resolve-on-save); ambiguity between homonymous users |
| D-F07-5 | Entity types for saved views | (a) `issue,project,customer`, (b) add `document`, `cycle`, `release` now | (a) as in 04; extensible CHECK | Later docs/cycles views need a 04 migration + registry entries only |
| D-F07-6 | Comment weight in relevance | 0.6 of title/body score vs equal | 0.6 | Relevance feel; tunable constant without migration |
| D-F07-7 | Top-level `OR` rewrite to `UNION` | (a) plain OR + candidate cap, (b) union branches | (a); revisit with perf data (counter `filter_refine_warnings_total`) | Some OR views slower than ideal at 1M issues; rewrite is an internal compiler change |
| D-F07-8 | Snippet marker transport | (a) control chars + server escape, (b) HTML from `ts_headline` | (a) | XSS risk if (b) chosen carelessly; (a) is safe |
| D-F07-9 | Search engine at scale | (a) Postgres FTS (prefix; trigram only for duplicate hints and keys) now, (b) OpenSearch | (a) behind `Searcher` interface (ADR-001) | If p95 > 200 ms at 1M issues + 10M comments, implement the OpenSearch engine; interface and ranking tiers unchanged |
| D-F07-10 | FTS language config | (a) `simple` (no stemming, language-neutral), (b) per-workspace regconfig | (a) per 02 D-issues-2 | No stemming (`running` does not match `run`); trigram softens for titles; per-language config later needs regenerate of generated columns |
| D-F07-13 | **Proposed (Spike patch (Nov 19), S8 H9; owner to confirm)**: semantics of the `title contains` filter operator without a trigram index | (a) keep substring semantics, compile as residual `LIKE` over leading-constraint candidates, `Risky` when unscoped; (b) change the operator to word-prefix (FTS) semantics server and local, breaking conformance vectors | (a) | (b) would change `sem-cases`, the JS evaluator and F26 8.5.1 together; (a) leaves workspace-wide `title contains` slow, bounded by the 10k candidate cap and `statement_timeout` |
| D-F07-14 | **Proposed (Spike patch (Nov 19), S8 H9; owner to confirm)**: relevance ranking of rare-term full search | (a) keep `ts_rank_cd` over the capped candidates (rare terms p95 56-676 ms, misses the 200 ms target); (b) rank only on the search page with `Quick=false` and accept up to ~700 ms; (c) order by `updated_at` and drop relevance | (b) | S8 measured; real-title vocabulary may do better, re-measure on real data |
| D-F07-11 | Subscription detection | (a) event-driven plus 5-min poll safety net, (b) poll only | (a) | Poll-only delays notifications to <= 5 min; flag `f07.matcher_events` allows fallback |
| D-F07-12 | Customers creating views | (a) no (`view.create` internal), (b) personal views allowed | (a) (matrix already internal-only) | Portal users cannot save filters; add atom grant later |

## 15. Definition of done
- [ ] OpenAPI `contract/views-search.yaml` merged, lints clean, mocks serve it; SDKs regenerated.
- [ ] `filter` compile covers every key of 04 9.7 for issue/project/customer with SQL, Go evaluator and JS evaluator parity (conformance green, differential fuzz green).
- [ ] Visibility composition proven: `ErrNoVisibility`, `/*vis*/` marker tests, OR-escape tests, security-level/customer/guest matrix tests, timing no-oracle test.
- [ ] EXPLAIN tests assert the index table of 8.2.3 at 1M issues; budgets in section 11 met (list p95 < 150 ms, search p95 < 200 ms, command menu open < 50 ms).
- [ ] Query language: grammar EBNF implemented in Go and JS, error hints/suggestions, round-trip properties P1-P4, conformance cases >= 1500 total.
- [ ] Search: ranking tiers, key shorthand, operators, `@` mentions, deep comment search honouring visibility, 500 cap + refine message, snippets escaped, recents.
- [ ] Views: CRUD, versions/restore, sharing (user/group/role/team/customer/workspace), share links (live + snapshot), pins, subscriptions + matcher + digest, system seeding, limits, events/audit.
- [ ] Keyset pagination passes walk tests for all orderings in 8.5 (no dup/gap, NULL phases, back/forward).
- [ ] Local engine contract implemented, completeness rules table-tested, fallback merge without scroll jump, kill switch works.
- [ ] UI: builder, editor, views page, dialogs, search page, command menu; a11y (axe + keyboard + SR), i18n pseudo-locale, responsive, Shadow DOM verified.
- [ ] Events/permissions addenda written; no new atoms; every event name exists in the catalogue or `F07-events.md`.
- [ ] Observability dashboards and alarms created; rollout flags and kill switches documented; docs pages published.
- [ ] Requests Q1-Q7 acknowledged by owners (04, 02, 03, 01, 06) or defaults recorded.

## Addenda (Dec 7 2026)
- `F07b-view-facets-panel.md`: facet counts, the "See issues" chip and the host pages of the view details panel (owner batch 50, B50-10 to B50-14).
- `F07c-filter-keys-and-quick-filters.md`: relation, cycle, release, auto-closed, link and PR filter keys; quick value filters; the identifier-list route (B50-15).
- `F08c-insights-additions.md`: the facet tabs inside the Insights panel and the click-to-filter mapping to the "See issues" chips.
- `F31-ai-filter.md`: filter with AI (natural language to a filter, after the first release; B50-15). Read-only translator; sends only field names and approved vocabulary.
