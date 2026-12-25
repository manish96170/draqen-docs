# F07b View facets panel, "See issues" chip and host pages (addendum to F07 and F08)

Status: draft (written Dec 7 2026 from owner answers B49-1, B49-2, B50-10 to B50-14; docs only, nothing built)
Phase: 2     Priority: P1     Stream: S6 / U2
Depends on: F07 (AST, compiler, registry, views service), F08 (issue lists, display, insights contract), F10 (project lists), F11 (cycles), F26 (sync store)     Blocks: F08c (insights reuse the same facet component)

Linear is the reference product; the behaviour below is paraphrased from its public help pages and from the structure-only observation notes (`review/linear-menu-audit/LINEAR-OBSERVED.md`). Hand-over rows: `build/PENDING_FEATURE_DOCS.md` H1, H2, H3 (SP-04 to SP-09).

## 1. Summary and scope

**Goal.** Next to a list of issues, a panel shows the issues of the current view broken down by one property at a time (tabs Labels, Priority, Projects, Teams, and more). Each row has a colour dot, a name and a count. Hovering a row offers "See issues", which narrows the list to that value without saving anything.

**Decided (batch 50).**
- Offered in **both** places, built once: the view details side panel and the Insights panel (B49-1). **Both on by default**, each can be hidden by a workspace setting (B50-10).
- **First release:** the endpoint, the shared component, the side panel (B50-11). The Insights placement ships with Insights (F08c, after the first release).
- Facets: issue views Assignees, Labels, Priority, Projects, Teams, Status, Cycle; project views Lead, Team, Status, Health. Order by count then name; at most 50 values per facet, then **Other** and **No value** rows. A multi-valued facet (labels, assignees) can add up to more than the issue total (F08 RULE-12) (B50-11).
- Counts cover only what the viewer may read, the viewer's predicate and never the owner's; no "hidden" row (B50-12).
- "See issues" is a transient chip, ANDed with the view filter and the user's filters, removable, in the URL, cleared on leaving the view, allowed on shared views the user cannot edit (B50-13).
- Pages: saved views, team issue lists, project issue lists, cycle issue lists in the first release. Never My issues, inbox, customers or guests. Project and initiative view sidebars after the first release. Panel and Insights share one slot (B50-14).

**Out of scope.** Charts (F08c). Customer and guest access (never). Initiative and project view sidebars (after the first release; section 14, D-F07b-4). Changing counts of the tab badges (`POST /v1/issue-views/counts` stays as is).

## 2. Dependencies

### 2.1 Consumed
| From | What | Assumption |
|---|---|---|
| F07 | `filter.Compile`, `filter.Validate`, `filter.Normalize`, registry (4.6), visibility composer (U11 via `visibility.Predicate(viewer)`) | Facets compile the same WHERE as `POST /v1/issue-views/query` |
| F07 | views service (8.8), `saved_views.display` (04 9.8) | The per-view hide flag is a display key (section 3) |
| F08 | `ViewSpec`, display precedence (3.4), `view_insights` entitlement, `/issue-views/counts` | Facets reuse `ViewSpec` and the cap style of counts |
| F26 | sync store, local query engine (F07 8.10, F08 9.3.5) | A view that is local-complete answers facets from the store |
| F11 | cycles `status` (current, next, previous) | Cycle facet labels |

### 2.2 Provided (Go and TypeScript, frozen here)
```go
package facets // internal/filter/facets

type Request struct {
    Entity   string     // "issue" | "project"
    ViewID   *uuid.UUID // exactly one of ViewID or Spec
    Spec     *issueviews.ViewSpec
    Facets   []string   // 1..8 registry facet keys
    Limit    int        // 1..50, default 50
    TZ       string     // for date-like facets (none in v1)
}
type Value struct {
    Key   string // uuid, enum word, or "none"
    Label string // already resolved server side, i18n key for enums
    Color string // token name, never a hex
    Icon  string
    Count int
}
type FacetResult struct {
    Facet     string
    Values    []Value // at most Limit, ordered count desc, label fold asc, key asc
    Other     *Value  // present when values were cut or hidden (Key "other", not clickable)
    None      *Value  // present when count > 0 (Key "none")
    Truncated bool    // Limit cut values
    Capped    bool    // a count hit the cap (10001 means "10,000+")
}
type Service interface {
    Facets(ctx context.Context, actor reqctx.Actor, r Request) ([]FacetResult, AsOf, error)
}
```
TypeScript: `src/features/view-facets/` exports `<FacetPanel scope facets onSee />` (props in section 9) and `useFacets(spec, facetKeys)`. A `FacetSource` is either `server` or `local`; the component does not know which.

## 3. Data

No new table. All facets read tables owned elsewhere (F07 3.1): `issues`, `issue_labels`, `issue_assignees`, `labels`, `projects`, `teams`, `cycles`, `statuses`, `workspace_members`.

Requests to other domains (never redefined here):
| Request | Owner | Detail |
|---|---|---|
| Settings keys `views.facets.side_panel` and `views.facets.insights_panel` | `data-model/03` 3.29 (settings registry), F07 reads | type `b`, default `true`, scope W (later per view), edit atom `workspace.settings.edit`; a view can override with display key below |
| Display key `facets_panel` in `saved_views.display` | `data-model/04` 9.8 | `{side_panel: bool, insights_panel: bool}`, absent = inherit the setting |
| Entitlement key `view_facets` | `16-editions-and-plans.md` | tier Free and above (core), so a plan can remove the panel without a deploy (B49-1) |
| Index requests | `data-model/02` | none new if `ix 6` and the existing `(workspace_id, team_id, status_id)`, `(workspace_id, project_id)`, `issue_labels(label_id, issue_id)`, `issue_assignees(user_id, issue_id)` exist; unit F07-U35 verifies with EXPLAIN on the 1M fixture and lists any missing index as a finding |

Migration ordering: none.

## 4. API contract

One endpoint, one fragment in `contract/issue-views.yaml` (the file that already holds `counts` and `insights`; the hand-over suggested `views-search.yaml`, this doc takes the issue-views file because the paths share a prefix; decided in D-F07b-1, batch 53).

```yaml
  /issue-views/facets:
    post:
      operationId: queryViewFacets
      summary: Per-value counts of the current view, by facet. Viewer's predicate, never the owner's
      x-permissions: [issue.read]
      x-entitlement: view_facets
      x-cost: { base: 5, per_item: 1, item_param: facets }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [entity, facets]
              properties:
                entity: { type: string, enum: [issue, project] }
                view_id: { type: string, format: uuid, description: 'one of view_id or spec' }
                spec: { type: object, description: 'ViewSpec as in issue-views/query (filter, team scope, user filter)' }
                facets: { type: array, minItems: 1, maxItems: 8, uniqueItems: true, items: { type: string } }
                limit: { type: integer, minimum: 1, maximum: 50, default: 50 }
      responses:
        '200':
          description: one result per requested facet, in request order
          content: { application/json: { schema: { $ref: '#/components/schemas/ViewFacetsResult' } } }
        '400': { $ref: '#/components/responses/Problem' }
        '402': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '404': { $ref: '#/components/responses/Problem' }
        '422': { description: 'validation_failed: filter.* codes, facets.unknown_facet, facets.too_many', content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '504': { description: facets_timeout (3 s), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
```
`ViewFacetsResult`: `{as_of, total_issues (capped), results: [FacetResult]}` as in 2.2 (snake_case on the wire). Extension names follow B48-1 (`x-permissions`, `x-cost`, `x-entitlement`).

**Facet registry** (generated from Go like the filter registry, shipped as `GET /v1/filters/registry` addendum key `facets`):
| Entity | Facet key | Kind | Source | "See issues" AST |
|---|---|---|---|---|
| issue | `assignee` | multi | `issue_assignees` | `{"assignee":{"eq":<id>}}`; none: `{"assignee":{"null":true}}` |
| issue | `label` | multi | `issue_labels` | `{"labels":{"some":{"id":{"eq":<id>}}}}`; none: `{"labels":{"null":true}}` |
| issue | `priority` | single | `issues.priority` | `{"priority":{"eq":n}}` |
| issue | `project` | single | `issues.project_id` | `{"project":{"eq":<id>}}` |
| issue | `team` | single | `issues.team_id` | `{"team":{"eq":<id>}}` |
| issue | `status` | single | `issues.status_id` | `{"state":{"eq":<id>}}` |
| issue | `cycle` | single | `issues.cycle_id` | `{"cycle":{"eq":<id>}}` |
| project | `lead` | single | `projects.lead_id` | project registry key `lead` |
| project | `team` | multi | project teams | `{"team":{"some":...}}` |
| project | `status` | single | `projects.status` | `{"status":{"eq":...}}` |
| project | `health` | single | `projects.health` | `{"health":{"eq":...}}` |

Error codes: `facets.unknown_facet`, `facets.too_many` (> 8), `facets.entity_mismatch` (a facet of another entity), `view.not_found`, `entitlement_required` (403 by B44-4 X5, 402 if the instance is configured so), `facets_timeout`.

## 5. Events, notifications, webhooks, realtime
Emits nothing. Consumes the existing change feed: the client refetches facets (debounced 1 s) when a change event touches an issue in the current scope (F17 poll or push; the local source recomputes from the store with no request). Not a webhook topic.

## 6. Permissions and visibility
No new atoms (like F07 and F08). Operation atoms: `issue.read` (issues), `project.read` (project facets; exists in `catalogs/permissions.merged.md`). Entitlement `view_facets`. Placement hiding is a UI setting, never a security control: the endpoint works when both placements are hidden.

Visibility rules (S1, B50-12):
1. The predicate is the viewer's: the F07 visibility composer is ANDed into every query, so a restricted issue (security level, private team, customer-only visibility) contributes to no count of the viewer.
2. A **value** the viewer cannot read by name (a private project or private team whose issue the viewer can read) is not named: its issues are counted in `Other` and the row has no label. The viewer never learns the name.
3. No "hidden" row and no total of hidden issues anywhere in the response. A different viewer may see a different total.
4. Customers and guests: the endpoint returns 403 (`forbidden`); the panel is not rendered.
5. Counts are never cached across viewers: the cache key contains the viewer's permission epoch (F00-U66) and `filter_hash`.
6. Placement settings and the entitlement are workspace-wide, so they do not reveal anything per user.

## 7. Business rules and edge cases (testable)
- **RULE-1.** Counts are over the view's filter plus the user's own filter. The transient "See issues" chips are **not** part of the facet counts, so a chosen value's count equals the list size when it is the only chip (owner-approved, D-F07b-2, batch 53).
- **RULE-2.** Per facet: ordering count desc, then casefolded label asc, then key asc (stable for tests). `Other` and `No value` are always last, never clickable except `No value`.
- **RULE-3.** `Limit` cuts values after ordering; the cut tail is summed into `Other` and `Truncated` is true. For multi-valued facets `Other.Count` is the number of issues having at least one cut value (distinct issues, not a sum).
- **RULE-4.** Multi-valued facets: counts are distinct issues per value; the sum may exceed `total_issues` (F08 RULE-12). `No value` counts issues with none.
- **RULE-5.** Archived issues are excluded; trashed are excluded; sub-issues follow the view's `show_sub_issues` (the same WHERE as the list).
- **RULE-6.** Each count is capped: a value whose count reaches 10,001 is reported as 10001 with `Capped: true` and shown as "10,000+" (F08 counts cap).
- **RULE-7.** Unknown or removed values (a deleted label still on old rows is not possible; an archived project still counts) follow the registry: archived values are shown, greyed.
- **RULE-8.** A chip is a pair `(facet, key)`. At most one chip per facet (choosing another value of the same facet replaces that facet's chip; D-F07b-2). Chips of different facets are ANDed. At most 5 chips; a sixth is refused with the toast `facets.chip_limit`.
- **RULE-9.** The URL carries `see=<facet>:<key>` repeated (for example `see=label:7c1f...&see=priority:2`). Keys are validated by the server like any filter value: unknown or unreadable ids are treated as an empty set (no existence leak, F07 4.3).
- **RULE-10.** The chip leaves the URL when the user leaves the view, and is never written to `saved_views` unless the user presses "Save as new view" (the chip then becomes part of the saved filter AST).
- **RULE-11.** "See issues" is available on a shared view the user cannot edit (it changes nothing stored).
- **RULE-12.** `facets.too_many` for more than 8 facets; the panel requests only the open tab plus the tab the user hovers (prefetch one), never all.
- **RULE-13.** Concurrency: results carry `as_of` (the DB snapshot time). The client discards a response older than the one it shows.
- **RULE-14.** A view whose filter is invalid (a deleted label in a saved filter) returns the same `filter.unknown_reference` as the list; the panel shows the list's error banner. Implementation status (Dec 25 2026): the Go resolver (`ResolveID`, F07-U03, api #267) returns the sentinel `ErrUnknownReference`; the `Validate` and list wiring (visibility-aware: error only when the viewer can read the target, otherwise an empty set) and the `CodeUnknownReference` constant and problem mapping are not built yet; see the lane C DECISIONS proposal of Dec 25 2026 (filter codes, [OWNER] count question).

## 8. Backend design

### 8.1 Package layout (`internal/filter/facets/`, one handler per file under 80 lines)
`handler_facets.go` (decode, authorise, entitlement), `plan.go` (registry facet to query plan), `query_single.go`, `query_multi.go`, `other_none.go`, `cache.go`, `local_source.md` (documents the engine contract; code is TypeScript).

### 8.2 SQL (one GROUP BY per facet over the compiled predicate)
```sql
-- single-valued facet (example: project); <filter> is filterc.Compile output, <visibility> the viewer predicate
SELECT g.value_id, count(*) AS n
FROM (SELECT i.project_id AS value_id
      FROM issues i
      WHERE i.workspace_id = $1 AND <scope> AND i.deleted_at IS NULL AND i.archived_at IS NULL
        AND <filter> AND <visibility>) g
GROUP BY g.value_id
ORDER BY n DESC;                       -- NULL value_id row is "No value"
-- multi-valued facet (example: label): distinct issues per label
SELECT il.label_id AS value_id, count(DISTINCT i.id) AS n
FROM issues i JOIN issue_labels il ON il.issue_id = i.id AND il.workspace_id = i.workspace_id
WHERE i.workspace_id = $1 AND <scope> AND i.deleted_at IS NULL AND i.archived_at IS NULL AND <filter> AND <visibility>
GROUP BY il.label_id ORDER BY n DESC;
-- and a second query for "No value": SELECT count(*) ... AND NOT EXISTS (SELECT 1 FROM issue_labels x WHERE x.issue_id = i.id)
```
The count cap (RULE-6) is applied as `LEAST(count(*), 10001)` after the aggregate; the aggregate itself is bounded by the 3 s statement timeout (`query.risky_timeout_ms` family, F07 settings), after which the endpoint returns `facets_timeout` and the panel keeps the previous numbers with a "could not refresh" note.
Value labels, colours and icons are resolved in a second step through the owner's readers (labels, projects, teams, members) filtered by the viewer's read access; a value the viewer cannot read joins `Other` (section 6, rule 2).
Facets of one request run in parallel on one transaction snapshot (`REPEATABLE READ`, read-only) so that `as_of` is consistent; each facet is one statement (no N+1).

Index use: the leading columns `(workspace_id, team_id, ...)` of existing issue indexes serve the scope; label and assignee facets use `issue_labels(label_id, issue_id)` and `issue_assignees(user_id, issue_id)`. Statement cost is reported through `EXPLAIN` in the perf spec (no claim here).

### 8.3 Cache
Key: `(workspace, viewer_epoch, entity, filter_hash, facet, limit)`; TTL 15 s; single-flight per key; invalidated early by the same change signal as list counts. No cache across viewers (section 6, rule 5). Fallback when the cache is down: compute.

### 8.4 Local source (ADR-012)
When the view is local-complete (F08 9.3.5) the client computes facets from the sync store with the same ordering rules and `Other` and `No value` logic, using `countBy` indexes in the store (F26). The shared fixture (`conformance/facets/*.json`) runs the Go and TS implementations. Capped values and restricted issues: the store contains only readable rows, so rule 2 of section 6 holds by construction; a value the viewer cannot read arrives without a label and is placed in `Other`.

## 9. UI design

Feature folder `src/features/view-facets/`. Components:
- `ViewSidePanel` (slot, owned by F08/F07 shell): header block (F07-U33), then `FacetPanel`. Toggle in the header, mutually exclusive with Insights (one slot).
- `FacetPanel` props `{scope: {kind: 'view'|'team'|'project'|'cycle', id}, spec, facets: FacetKey[], source: 'side'|'insights', onSee(chip)}`. States: loading (skeleton rows), ready, empty (no issues: "No issues in this view"), error (retry, keeps last numbers), forbidden (not rendered), offline (local source or last numbers marked stale), capped ("10,000+").
- `FacetTabs` (roving tabindex, arrow keys, `role=tablist`), `FacetRow` (dot, name, count, "See issues" link visible on hover and on keyboard focus, never hover-only), `FacetOther`.
- `SeeChipBar` in the list header: chips with an x; keyboard `Backspace` on a focused chip removes it.
Mutations: none stored. The chip changes the URL (`replace`, not `push`) and the list query.
Sync-store entities: reads only (issues, labels, projects, teams, members, cycles). Local indexes: `countBy(label)`, `countBy(assignee)`, `countBy(project)`, `countBy(team)`, `countBy(status)`, `countBy(cycle)`, `countBy(priority)` (F26 owns, F07b requests them).
Keyboard: `Shift+I` stays Insights (F08); `Alt+P` is **not used**; the side panel toggle reuses the details-panel shortcut of the shortcuts catalogue (see `08-keyboard-shortcuts.md`; D-F07b-3, batch 53: no key is newly assigned; the catalogue lists `Mod+I` for the details sidebar, and if the catalogue is edited later the key is assigned there as the same key as the issue details panel).
i18n namespace `facets.*` (`facets.tab.label`, `facets.row.seeIssues`, `facets.other`, `facets.none`, `facets.capped`, `facets.error.timeout`, `facets.chip.limit`, `facets.empty`).
Accessibility: tabs per WAI-ARIA tabs pattern; each row reads "name, count issues, see issues"; the colour dot is decorative (name carries the meaning); counts update through a polite live region only when the user changed the filter, never on background refresh. Shadow DOM: no portal needed (inline panel); the tooltip for "Other" uses the shared portal root.

### 9.1 Mobile and tablet (`ui/responsive-pwa.md`)
- Phone: the panel is a **bottom sheet** opened from the view header; tabs become a segmented control with horizontal scroll; "See issues" is a full-row tap (row has no hover). Sheet closes after applying a chip and the chip bar shows above the list.
- Tablet portrait: sheet; tablet landscape and desktop: side panel (width 320, collapsible).
- Touch targets 44 px; the Insights placement follows F08c.

### 9.2 Pages (H3, B50-14)
| Page | Spec used | Panel in first release |
|---|---|---|
| Saved view | the view's `ViewSpec` | yes |
| Team issue list (all, active, backlog, board) | team scope plus the tab filter | yes |
| Project issue list (F10) | `project = id` | yes (F10 section 9 adds the host slot) |
| Cycle issue list (F11) | `cycle = id` | yes (F11 section 9 adds the host slot) |
| My issues, inbox, triage | no | **never** (not a view of a shared set) |
| Customer or guest views | no | never |
| Project list and initiative list | project facets | after the first release (H3 sidebar) |

## 10. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F07-U35 | API: `POST /v1/issue-views/facets` (planner, single and multi queries, Other and No value, cache, entitlement) | api |  | `internal/filter/facets/{handler_facets.go,plan.go,query_single.go,query_multi.go,other_none.go,cache.go}` | F07-U04, F07-U10, F08-U19, F00-U66 | RULE-1 to 14 pass; counts equal list counts on restricted fixtures; viewer predicate, never owner's; p95 recorded at 100k and 1M (target in section 11); contract test; 402/403 per B44-4 | M | |
| F07-U36 | UI: `FacetPanel`, tabs, rows, states, local source, mobile sheet | ui |  | `src/features/view-facets/{FacetPanel,FacetTabs,FacetRow,useFacets}.tsx` | F07-U35, F07-U33, F26-U13 | all states of section 9; Go and TS parity on the shared fixture; keyboard and screen reader tests; phone and tablet snapshots | L | |
| F07-U37 | UI: "See issues" chip, chip bar, URL `see` params, replace rule | ui |  | `src/features/view-facets/chips/{SeeChipBar.tsx,seeParams.ts}` | F07-U36, F07-U12 | RULE-8 to 11; one-chip-equals-list-size test; URL round trip; works on a read-only shared view | M | |
| F07-U38 | Placement settings, per-view display key, entitlement wiring and hide tests | api+ui |  | `internal/settings/facets_keys.go, src/features/view-facets/facetsPlacement.ts` | F00-U20, F07-U36 | either placement can be hidden by workspace setting or view key; endpoint still answers; precedence per F08 3.4 | S | |

(Unit ids F07-U35 to U38 and F08-U47 follow the suggestion of the hand-over and are free in the CSV on Dec 7 2026; F07-U34 is a row of F07 section 10 outside the CSV. The dependencies U-F10-22 and F11-22 are the issues-tab units of F10 and F11 as read from the CSV.)

## 11. Test plan
- **Unit:** ordering, cut and Other arithmetic, distinct counting, cap, chip replace rule, URL parse.
- **Contract:** OpenAPI conformance; `facets.*` errors; entitlement 402/403; Schemathesis hook once the project has one.
- **Security:** restricted issues, private project and team names, security levels, customer-visible issues: counts equal the list's for three viewers; a value name never appears for a viewer who cannot read it; cache key includes epoch; IDOR via `view_id` of another workspace returns 404.
- **Performance targets (to be measured by U35, not claims):** p95 < 120 ms for a 100k-issue scope with 4 facets, < 400 ms for a 1M-issue all-issues scope; `facets_timeout` at 3 s; local source < 30 ms for 20k issues in the store.
- **Accessibility and i18n:** axe, keyboard walk, pseudo-locale, RTL.
- **E2E (Playwright, three engines):** open the panel, switch tabs, "See issues", remove the chip, Save as new view, hide a placement by setting.
- **Mobile:** sheet open, tap row, chip bar, rotate.
- **Errors:** timeout keeps old numbers; 403 for a guest hides the panel; offline shows stale marker.

## 12. Observability
Metrics `facets_request_total{entity,facet}`, `facets_duration_seconds`, `facets_timeout_total`, `facets_cache_hit_total`, `facets_capped_total`; log fields `facets`, `filter_hash`, `scope_kind`; alarm when timeouts exceed 1 percent over 15 minutes.

## 13. Rollout
Entitlement `view_facets` (core), settings `views.facets.side_panel` and `views.facets.insights_panel` (both true), kill switch by setting. No backfill. Docs to update: F07 and F08 section 1 (a pointer line to this addendum), `ui/issue-list-surfaces.md` 7 (tabs now specified here), `build/PENDING_FEATURE_DOCS.md` (rows SP-04 to SP-09 status).

## 14. DECISIONS-NEEDED
| Id | Question | Default used above | Impact if wrong |
|---|---|---|---|
| D-F07b-1 (decided, batch 53) | Contract file: `issue-views.yaml` or `views-search.yaml` | `issue-views.yaml` | a move of one fragment |
| D-F07b-2 (decided, batch 53) | Counts exclude the transient chips; one chip per facet (new value replaces) | yes | UI rule changes only |
| D-F07b-3 (decided, batch 53) | Keyboard shortcut for the side panel toggle | the details-panel key of the catalogue | shortcut row change |
| D-F07b-4 (decided, batch 53) | Project and initiative sidebars: which facets (Lead, Team, Status, Health, Initiative?) | as in section 4 | after-release scope |
| D-F07b-5 | Closed: project facets use the existing `project.read` | `project.read` | none |
| D-F07b-6 (decided, batch 53) | A readable issue in a private project the viewer cannot read: count in `Other` without a name (default) or in `No value` | `Other` | counts of one row |

## 15. Definition of done
- [ ] Endpoint, component and chip built and merged with units U35 to U38 and F08-U47 (after the owner confirmed the proposal).
- [ ] Counts equal list counts on restricted fixtures for owner, member, limited member.
- [ ] Both placements can be hidden; guests never see the panel.
- [ ] Perf numbers recorded (not assumed).
- [ ] Phone sheet, keyboard and screen reader tests pass.
- [ ] Contract paste check done (F28-U39); `x-permissions`, `x-cost`, `x-entitlement` used.
