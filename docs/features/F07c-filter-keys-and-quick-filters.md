# F07c New filter keys, quick value filters and the identifier-list route (addendum to F07 and F08)

Status: draft (written Dec 7 2026 from owner answers B50-15; docs only, nothing built)
Phase: 2     Priority: P2     Stream: S6 / U2
Depends on: F07 (AST, registry, compiler, local engine), F04 (issues, relations), F11 (cycles, versions, releases), F20 (git links, chat links), F26 (sync store)     Blocks: F08c (the `added_to_cycle` definition is shared with insights)

Reference product: Linear (paraphrased from its public filter help page). Hand-over rows: `build/PENDING_FEATURE_DOCS.md` H5 to H9 (FL-07 to FL-11, FL-14, FL-18). H4 (filter with AI) is a separate document, `F31-ai-filter.md`.

## 1. Summary and scope

| Entry | What | Release (B50-15) |
|---|---|---|
| H5 | One input in the filter menu finds a value across all fields and creates the condition | first |
| H6 | Relation-type filters: blocked by, blocking, related to, duplicate of, has duplicates | first |
| H7 | Link and pull-request filters: has PR, PR state, PR count, link source | **after** the first release |
| H8 | Filter keys `added_to_cycle`, `release`, `auto_closed` | first |
| H9 | One-off list of issues by identifiers in the URL | first |

In scope: registry entries, AST semantics, SQL emission, local-engine support, permissions and limits, UI (quick filter input, identifier-list page), tests. Out of scope: the filter AI (F31); chart definitions that reuse `added_to_cycle` (F08c); cards showing a PR chip (F08b, H18).

As-built check (Dec 7 2026): `internal/filter` and `internal/issueviews` on `draqen-api` main contain only package stubs; nothing here contradicts built code. Data-model 02 section 6.1 already lists a compiler target `relations.<type>`; this addendum names the registry keys that use it.

## 2. Dependencies

### 2.1 Consumed
`filterc.Compile` and the EXISTS limits (F07 4.1: at most 8 EXISTS, 3 to-one joins, relation nesting 4); `visibility.Predicate(viewer)`; registry generator (F07 4.6); `issue_relations` (02 3.12: types `blocks`, `relates`, `duplicate`); `issue_versions` and `releases` (04 7.2, 7.3); `git_links` (06 6.3, tier GA); `chat_thread_links` (06); `issue_events` `issue.cycle_changed` (catalogue 3.x); local engine (F07 8.10).

### 2.2 Provided
Registry entries (section 4), the Go function shared with insights:
```go
package cyclemembership
// Planned reports whether an issue counted as planned for a cycle:
// added before the cycle starts, or within 24 hours after it starts (B50-15, H8).
func Planned(addedAt, cycleStartsAt time.Time) bool { return !addedAt.After(cycleStartsAt.Add(24 * time.Hour)) }
```
TypeScript twin `cycleMembership.planned()` with the same conformance fixture (`cycle-planned-*`).

## 3. Data: requests to other domains (never applied here)
| Request | Owner | Why | Default |
|---|---|---|---|
| `issues.cycle_added_at timestamptz null` (set when `cycle_id` becomes non-null or changes, cleared with the cycle) | `data-model/02` 3.6 (F04 writer, same transaction as the `issue.cycle_changed` event) | `added_to_cycle` without scanning the partitioned `issue_events` | add the column; import sets it to the issue's created time unless the source gives the date |
| `issues.closed_origin text null check in ('user','rule','auto_close','system','import')` | `data-model/02` 3.6 (F04, F18 preset `issue.auto_close_resolved` writes `auto_close`) | `auto_closed` flag (D-F07c-2) | add the column; `auto_closed` = `closed_origin = 'auto_close'` |
| `issue_stats.pr_open_count`, `pr_merged_count`, `pr_draft_count`, `pr_closed_count` (smallints) | `data-model/02` (`issue_stats`), written by the F20 consumer on `git_link.*` events | H7 and the card chip H18 without querying F20 per row | after the first release, with H7 |
| Index `issue_relations (workspace_id, related_issue_id, type)` | `data-model/02` | `blocked_by` and `has_duplicates` lookups from the other side | verify against the 02 index list; add only if missing |
Migration ordering: columns are expand-only and nullable; they ship with the F04 unit that writes them.

## 4. Registry entries and semantics (extends F07 4.6)

### 4.1 H6 relation keys (issue entity, `local:true` when the relation rows are in the store, D-F07c-5)
| Key | Meaning for issue X | Row in `issue_relations` |
|---|---|---|
| `blocked_by` | X is blocked by some issue | `type='blocks' AND related_issue_id = X` (the other side is `issue_id`) |
| `blocking` | X blocks some issue | `type='blocks' AND issue_id = X` |
| `related_to` | X relates to some issue | `type='relates'`, X on either side |
| `duplicate_of` | X is a duplicate of another issue | `type='duplicate' AND issue_id = X` |
| `has_duplicates` | other issues are duplicates of X | `type='duplicate' AND related_issue_id = X` |
Comparators: `some` (default with a nested filter), `none`, `null` (`true` = no such relation). The nested filter applies to the **other** issue: `{"blocked_by":{"some":{"state.type":{"nin":["completed","canceled"]}}}}`. Each key counts as one EXISTS against the limit of 8. The existing `has_blockers` stays as written and is defined as `blocked_by.some(other not completed or canceled)`.
**Far-end visibility (B50-15):** the SQL joins the other issue and applies `visibility.Predicate(viewer)` to it. A far end the viewer cannot read never matches: `blocked_by.some:{}` is false when the only blocker is restricted, although the relation badge counts it (02 3.12 returns `restricted:true`). The two can therefore differ; this is intended (no existence leak) and is shown in the builder help text (D-F07c-3).
Query-language aliases (F07 8.4): `blocked:` for `blocked_by`, `blocking:`, `related:`, `duplicate-of:`; UI labels follow Linear's wording (Blocked by, Blocking, Related to, Duplicate of).

### 4.2 H8 keys
| Key | Type | Semantics | SQL |
|---|---|---|---|
| `added_to_cycle` | enum `planned`, `added_later`, plus `null` (no cycle) | `planned` when `cyclemembership.Planned(i.cycle_added_at, c.starts_at)`; otherwise `added_later`. Uses the issue's **current** cycle | `JOIN cycles c ON c.id = i.cycle_id` (one to-one join) and the comparison `i.cycle_added_at <= c.starts_at + interval '24 hours'` |
| `release` | id (release) or `null` | the issue's **fix** version belongs to the release | `EXISTS (issue_versions iv JOIN releases r ON r.version_id = iv.version_id WHERE iv.issue_id = i.id AND iv.kind='fix' AND r.id = $x)` (one EXISTS) |
| `auto_closed` | bool | closed by the auto-close rule (preset `issue.auto_close_resolved`) | `i.closed_origin = 'auto_close'` |
`release` filters by the release record, not the version (D-F07c-1); a version without a release record matches no `release` value. The Release display column of F08 stays as is. The same `Planned` function feeds the insights slice `added_to_cycle` (F08c), so list and chart cannot disagree.
Local engine: `added_to_cycle` and `auto_closed` are `local:true` (columns on the row); `release` is `local:false` until versions are in the store, so the server answers it (F07 8.10).

### 4.3 H7 keys (after the first release; written now so the data requests are not forgotten)
| Key | Type | Semantics |
|---|---|---|
| `has_pr` | bool | at least one linked pull request in state `open` or `merged` (same rule as the chip, H18) |
| `pr_state` | enum `open`, `draft`, `merged`, `closed` (to-many `some`/`none`) | any linked PR in that state |
| `pr_count` | number | open plus merged count; comparators `eq neq lt lte gt gte` |
| `link_source` | enum `git`, `chat` (to-many) | has a link of that source; attachments and support tickets are **not** sources (B50-15) |
SQL: `pr_*` read `issue_stats` columns (section 3); `link_source=git` is `EXISTS git_links`, `chat` is `EXISTS chat_thread_links`. Repository visibility: a `git_links` row of a repository the viewer cannot see (F20 repository access) is ignored, so it never matches; the denormalised counts are therefore **per-viewer wrong** for such issues, which is why `pr_*` keys are `local:false` and answered on the server with the repository predicate, while the card chip uses the plain count only for viewers with access to all linked repositories and otherwise hides itself (H18, D-F07c-4).

## 5. Events, notifications, webhooks, realtime
No new events. Existing `issue.cycle_changed` and the status-change events set `cycle_added_at` and `closed_origin` in the writer's transaction; `git_link.*` events update `issue_stats`. Saved-view subscriptions (F07 8.7) match through the same registry, so the new keys work in view notifications and rules.

## 6. Permissions and visibility
No new atoms. `issue.read` for every filter; the far-end predicate (4.1) and repository predicate (4.3) are the only extra visibility rules. `release` values are listed through `release.read` (existing atom of F11) and unreadable releases are silently an empty set. `/filters/suggest` for the new keys respects the same readers. Customers and guests: only keys with `customer_filterable:true` (none of these).

## 7. Business rules and edge cases
- **RULE-1.** Relation keys count at most 8 EXISTS in total with the rest of the filter; the error is `filter.too_many_exists` (F07 4.1).
- **RULE-2.** `blocked_by.none` includes issues whose only blockers are unreadable (the far-end rule of 4.1).
- **RULE-3.** `duplicate_of.null:true` equals "not a duplicate". `has_duplicates` is the reverse direction.
- **RULE-4.** `added_to_cycle` on an issue without a cycle is `null`; `added_to_cycle:{eq:planned}` never matches it.
- **RULE-5.** If a cycle's start date changes, `Planned` is recomputed at query time (no stored verdict); history of earlier membership is not kept (an issue moved to another cycle is judged against the new cycle only).
- **RULE-6.** `release` with an unknown id: `filter.unknown_reference` only when the viewer can read the release, else the empty set (F07 4.3). Implementation status (Dec 25 2026): the Go resolver (`ResolveID`, F07-U03, api #267) returns the sentinel `ErrUnknownReference`; the `Validate` wiring (visibility-aware: error only when the viewer can read the target, otherwise an empty set) and the `CodeUnknownReference` constant and problem mapping are not built yet; see the lane C DECISIONS proposal of Dec 25 2026 (filter codes, [OWNER] count question).
- **RULE-7.** `auto_closed` is false for rows whose `closed_origin` is null (closed before the column existed).
- **RULE-8 (H9 list).** The route `/issues/<id>,<id>,...` accepts identifiers, UUIDs and old keys (through `external_refs`), at most **100** after de-duplication; more than 100 returns the error page `issues.list.too_many_ids` (HTTP 422 for the API). Order of the input is kept as the manual order of the page. Unknown, moved-and-gone and unreadable ids are **silently omitted** (no existence leak, F07 4.3); the page footer may say "N of M shown" only when M is the number of ids the viewer typed, never revealing which were hidden.
- **RULE-9.** The list is cross-team and read-only (no drag reorder, no bulk reorder); bulk edit actions follow ordinary per-item permissions. It uses the user's default layout (list). "Save as view" stores the resolved ids as `{"id":{"in":[uuid,...]}}`.
- **RULE-10.** A single identifier with no comma is the ordinary issue page (route precedence: a segment containing a comma is a list).

## 8. Backend design
No new endpoint for H9: the page issues `POST /v1/issue-views/query` with `spec.filter = {"id":{"in":[...]}}` (the `idv` form already resolves identifiers and moved keys, F07 4.3; `in` allows 200 values so 100 is within the limit).
Package additions in `internal/filter`: `registry_issue_relations.go`, `registry_issue_cycle.go`, `registry_issue_links.go` (after), `cyclemembership/planned.go`; compile arms in `filterc/emit_relations.go` (one function per key, under 80 lines), `emit_cycle.go`.
Example SQL:
```sql
-- blocked_by.some:{state.type nin [completed,canceled]}
EXISTS (SELECT 1 FROM issue_relations r
        JOIN issues o ON o.id = r.issue_id AND o.workspace_id = r.workspace_id
        WHERE r.workspace_id = i.workspace_id AND r.type = 'blocks' AND r.related_issue_id = i.id
          AND o.deleted_at IS NULL AND <visibility on o>
          AND o.status_category NOT IN ('completed','canceled'))
-- added_to_cycle = planned
JOIN cycles c ON c.workspace_id = i.workspace_id AND c.id = i.cycle_id
... AND i.cycle_added_at <= c.starts_at + interval '24 hours'
```
Performance: the relation lookups use the `issue_relations` indexes (section 3); target is the F07 compile budget (p95 compile < 5 ms) and the list p95 of F08 11.4; measured by unit F07-U39's perf spec, not assumed.

## 9. UI design
- **Quick value filters (H5)**: in the filter menu `FilterBar` (F07 9.1) the first input searches **values** across providers while the field list stays below. Providers: team, status, assignee, creator, priority, labels, project, cycle, milestone, subscriber, release. Ranking: exact match, then word-prefix, then substring (casefolded, NFC), then recency of use; each provider contributes at most 10, the list at most **50**. Choosing a result creates a condition with the operator "is" (single-valued) or "includes any" (multi-valued) in the right field; duplicates of an existing condition are merged into `in`. Data comes from the local store (members, labels, teams, projects, cycles, statuses, releases) with `GET /v1/filters/suggest` as server fallback for large sets. Permission filtering: the store holds only readable rows. Keyboard: `F` opens the menu (F08 9.9); the value input is focused first; `ArrowDown` moves through the result list; `Enter` applies; `Esc` closes. States: loading (skeleton), empty ("No matching value"), error (fallback to field list). i18n `filter.quick.*`. Accessibility: combobox pattern with `aria-activedescendant`, results announced politely, group headings per field.
- **Builder** shows the new fields with Linear's labels and a help tooltip on the far-end rule (4.1).
- **Identifier list page (H9)**: `IdListPage` renders the F08 list in read-only mode with the title "N issues" and a banner "This list is not saved" plus "Save as view" (`Alt+V`). Command menu entry "Open issues by identifier" opens a text box accepting spaces or commas (pasted text split on whitespace and commas).
- **Mobile**: quick filter results appear in the filters bottom sheet (`ui/responsive-pwa.md`); the id list page uses the phone card list.

## 10. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F07-U39 | Relation-type registry keys, compiler arms, local engine arms, aliases, conformance | api+ui |  | `internal/filter/{registry_issue_relations.go,filterc/emit_relations.go}, src/engine/relations.ts` | F07-U02, F07-U04, F07-U10 | five keys, far-end visibility, EXISTS limit, local and SQL agree on the fixture (`ast-sem-relations-*`) | M | |
| F07-U40 | Link and PR keys (`has_pr`, `pr_state`, `pr_count`, `link_source`) and `issue_stats` columns request | api | after | `internal/filter/{registry_issue_links.go,filterc/emit_links.go}` | F07-U39 | repository predicate per viewer; counts equal list on a fixture with a private repo | M | |
| F07-U41 | `added_to_cycle`, `release`, `auto_closed` keys, `cyclemembership.Planned`, shared fixture with insights | api+ui |  | `internal/filter/cyclemembership/planned.go, internal/filter/{registry_issue_cycle.go,filterc/emit_cycle.go}` | F07-U04 | grace of 24 h boundaries (just before, exactly at, just after); recompute on start-date change; `auto_closed` for the preset | M | |
| F07-U42 | UI: quick value filter input, providers, ranking, tests | ui |  | `src/features/filters/quick/{QuickFilterInput.tsx,providers.ts,rank.ts}` | F07-U12, F07-U13 | RULE ranking tests; keyboard walk; phone sheet; 50 result cap | M | |
The dependency names `F20-U-link-read` and `F11-U cycles table` stand for rows that the proposal file resolves against the CSV before the owner confirms.

## 11. Test plan
- **Unit and conformance:** `ast-sem-relations-*`, `cycle-planned-*`, `quick-rank-*`; Go and TS parity for every new key.
- **Security:** relation far ends restricted by security level, private team, customer visibility; releases the viewer cannot read; repository access for PR keys; id list with hidden ids leaks nothing (compare responses for two viewers).
- **Performance (targets, measured in U39 and U41):** compile < 5 ms p95; relation filter list p95 within the F08 11.4 budget on 1M issues; quick filter results < 50 ms from the store on 20k rows.
- **Accessibility and i18n:** combobox walk, pseudo-locale, RTL.
- **E2E:** build `blocked by` plus status filter, save as view, reopen; planned versus added later around the 24 hour boundary with a fake clock; paste 101 ids.
- **Errors:** `filter.too_many_exists`, `issues.list.too_many_ids`, `filter.unknown_reference`. (`filter.unknown_reference` is specified; implementation status in F07 4.3.)

## 12. Observability
Metrics `filter_key_use_total{key}` (counts which new keys are used), `id_list_requests_total`, `id_list_omitted_ratio` (bucketed, never the ids), log field `filter_hash`.

## 13. Rollout
No new flag for H5, H6, H8, H9 (part of core filters). H7 behind the `git` integration being enabled (keys hidden when F20 is off). Columns `cycle_added_at` and `closed_origin` ship with F04 units; imports set them (F21). Kill switch: registry entries can be hidden by instance config `filters.disabled_keys`.

## 14. DECISIONS-NEEDED
| Id | Question | Default used above | Impact if wrong |
|---|---|---|---|
| D-F07c-1 | `release` filters by release record or by version | release record | key semantics |
| D-F07c-2 | `auto_closed` as column (`closed_origin`) or event lookup | column | one nullable column |
| D-F07c-3 | Filter ignores restricted far ends even though the badge counts them | yes | badge and filter can differ |
| D-F07c-4 | Chip hides when the viewer lacks access to some linked repository | yes | chip precision |
| D-F07c-5 | Are `issue_relations` rows in the sync store (so relation keys are local)? Owner: F26 | yes for first release | server fallback if not |
| D-F07c-6 | Request the 24 hour grace as a workspace setting (`cycles.planned_grace_hours`, default 24) | fixed 24 | one setting |

## 15. Definition of done
- [ ] Units built after owner confirmation; Go and TS parity on all new keys.
- [ ] No existence leak in relation, release, repository and id-list tests.
- [ ] `added_to_cycle` identical in list and insights (shared function and fixture).
- [ ] Contract paste check done; `x-permissions`, `x-cost`, `x-entitlement` only.
