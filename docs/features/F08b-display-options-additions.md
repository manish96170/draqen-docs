# F08b Display options additions: extra grouping, group total, "Set as default", project and timeline extras, PR chip (addendum to F08)

Status: draft (written Dec 7 2026 from owner answers B50-16 and B50-18; docs only, nothing built)
Phase: 2     Priority: P2     Stream: S6 / U2
Depends on: F08 (display schema, grouping matrix 9.4, column catalogue 9.6, DisplayMenu 9.7), F07 (saved views, `saved_view_user_state`), F04 (issues), F10 (projects), F20 (git links), F09 (My issues)     Blocks: none

Reference product: Linear (paraphrased from its public display-option help pages). Hand-over rows: `build/PENDING_FEATURE_DOCS.md` H10, H11, H12, H18 (DS-03, DS-04, DS-10, DS-13, DS-15, DS-16, DS-17, CC-07).

## 1. Summary and scope
| Entry | Change | Release (B50-16, B50-18) |
|---|---|---|
| H10 | Group by **parent issue** (board only) and by **team** | first |
| H10 | Group by **release**, by **SLA status** (read-only), **Focus** on My issues | after |
| H11 | Group total switches between issue count and estimate sum | first |
| H12 | "Set as default" for team tabs (team leads) and workspace pages (admins) | first |
| H12 | Project and initiative grouping extras, completed-project window, timeline zoom "year" | after |
| H18 | Linked pull-request count chip on rows and cards | after |
| H18 | Column catalogue F08 9.6 lists the v1.2 columns | now (docs only) |

Out of scope: facet counts (F07b), insights (F08c), filters (F07c). No change to Linear's behaviour is intended beyond the limits below.

As-built check (Dec 7 2026): `internal/issueviews` on `draqen-api` main holds only a package stub; no display code exists. The display schema (data-model 04 9.8) stays `v:1`; all keys below are optional and additive (same rule as v1.1 and v1.2).

## 2. Dependencies
Consumed: `display.Resolve` (Go) and `resolveDisplay.ts` (TS) with one shared JSON fixture (F08 3.4); `saved_views.display`; `saved_view_user_state.display`; grouping matrix `resolveDrop` (F08 9.4); `estimates.scale` setting; `issue_support.sla_state`; `versions`, `releases`; `git_links`; the F20 consumer that maintains `issue_stats` PR counts (F07c section 3 request).
Provided: schema keys (section 3), the extended `resolveDrop` rows (section 4), the endpoint `PUT /v1/views/{id}/display-default` (section 5).

## 3. Data (display schema additions, JSON keys only, no table)
| Key | Values | Default | Notes |
|---|---|---|---|
| `group_by[0]` accepts `parent`, `team` (first release); `release`, `sla_status` (after); `focus` (after, My issues only, set by code, not by users) | | | `parent` only with `layout = board` (`group_by[0]`); `team` only when the scope spans several teams |
| `group_total` | `count`, `estimate` | `count` | per view, overridable per user (`saved_view_user_state.display.group_total`) |
| `projects.group_by[]` additions (after) | `member`, `start_month`, `target_month`, `initiative` | | extends the list `none, team, lead, status, health, priority` of F10 |
| `projects.order_by` (after) | `name`, `start_date`, `target_date`, `health`, `progress`, `updated_at`, `created_at` + dir | `name asc` | |
| `projects.completed_window` (after) | `all`, `1d`, `7d`, `30d`, `none` | `all` | filters on `projects.completed_at` |
| `timeline.zoom` adds `year` (after) | `week`, `month`, `quarter`, `year` | `month` | F10 roadmap already has `year`; F08 timeline gains it |
| column keys (first release catalogue fix; display of PR chip after) | `creator`, `release`, `links`, `time_in_status`, `pull_requests` | hidden | see section 8 |
Unknown keys are rejected as before; unknown column keys are kept but ignored (forward-compat). Go `display.Resolve` and the TS twin both parse these keys from the first release even when the feature behind them ships after, so a saved view written by a newer client never breaks an older one.

## 4. Grouping rules (extends F08 9.4)

| group_by | Source | Multi-valued | Cross-group drop patch | Quick add | Release |
|---|---|---|---|---|---|
| `parent` | `parent_id` of the issue; issues without a parent go to **No parent** | no | `{parent_id}` (cycles and depth limits of F04 apply; gate `issue.update`); drop into No parent clears it | creates a sub-issue of the group's parent | first, **board only** |
| `team` | `team_id` | no | `{team_id}` through the move-team dialog (workflow mapping, F04 `issue.move_team`); atom `issue.move_team` | the team | first, only when the scope spans several teams |
| `release` | fix version's release (`issue_versions kind='fix'` to `releases`) | yes (an issue may have several fix versions) | not accepted (like labels, D-F08-3) | none | after |
| `sla_status` | `issue_support.sla_state` (values of data-model 05: `none`, `ok`, `at_risk`, `breached` and the others listed there) | no | **not accepted, read-only**: the drop is refused with `groupBy.sla.readonly` | none | after |
| `focus` | synthetic, My issues only (section 4.1) | no | not accepted | none | after |

Rules:
- **RULE-1 (parent).** The board with `group_by[0]=parent` shows one column per parent that has at least one matching child; `show_sub_issues` is forced `true` for this grouping and the parent itself is not repeated as a card in its own column. A child whose parent the viewer cannot read is placed in **No parent** (no name, no key, no existence hint). Limit: at most 200 parent columns, then the rest go to **Other parents** (read-only column).
- **RULE-2 (team).** The group list contains only teams the viewer can read; issues of other teams are not in the result at all (F08 section 6). Moving between groups triggers the move-team dialog; the drop patch is applied only after the dialog confirms.
- **RULE-3 (SLA).** Group headers read `At risk`, `Breached`, and so on in the order of severity (breached, at risk, ok, none); the drop line is never shown and keyboard move is disabled with the reason as tooltip.
- **RULE-4 (release).** An issue with several fix versions appears in several groups, as for labels (F08 RULE-12); group counts may exceed the issue total.
- **RULE-5 (group_by[1]).** Sub-grouping accepts `team` and `release` and `sla_status` like any single-valued option; `parent` is not allowed as sub-grouping (observed Linear rule: board only, first level).

### 4.1 Focus (My issues, after the first release; assistant reading, D-F08b-3)
`focus` is a fixed set of four synthetic groups, evaluated in this order; an issue lands in the first group it matches:
1. **Overdue**: `due_date < today` (workspace timezone) and not completed or canceled;
2. **Due soon**: due within 3 days;
3. **In progress**: status category `started`;
4. **Up next**: everything else open, ordered by priority (urgent first), then `updated_at` descending.
Within a group the order is priority then `updated_at`. The group cannot be configured; "Focus" appears in the grouping menu only on My issues tabs (F09). Server and local engine use one function with one fixture.

## 5. "Set as default" (H12)

### 5.1 Behaviour
The DisplayMenu footer shows **Reset to default** (clears the user's override, `DELETE /v1/views/{id}/me-display`, exists) and, for allowed users, **Set as default for everyone**. It writes the current effective display (without URL-only keys such as `peek`) into the page's view row (`saved_views.display`; built-in team tabs are rows, F08 3.4). A confirmation dialog states the scope ("All members of team X") and cannot be skipped.
- **Team tabs** (all, active, backlog, board, and the pinned team views): allowed for a **team lead** of that team (member role `lead`, F02), atoms `view.edit` at team scope plus `team.settings.defaults.edit` (existing atoms). Workspace admins may too.
- **Workspace pages** (workspace views, project list, initiative list): `view.edit` at workspace scope, i.e. admins; for personal views the owner may of course edit the view.
- Everyone else: the item is absent (visibility rule; no disabled item).

### 5.2 API (additive)
```yaml
  /views/{id}/display-default:
    put:
      operationId: setViewDisplayDefault
      summary: Write the given display options as the view's default for everyone (audited). Equivalent to PATCH /v1/views/{id} with display only, plus a check that ties the action to the team-lead rule
      x-permissions: [view.edit]
      x-entitlement: core
      x-cost: { base: 2 }
      requestBody:
        required: true
        content: { application/json: { schema: { type: object, required: [display, expected_version], properties: { display: { type: object }, expected_version: { type: integer } } } } }
      responses:
        '200': { description: updated view with new version, content: { application/json: { schema: { $ref: '#/components/schemas/SavedView' } } } }
        '403': { $ref: '#/components/responses/Problem' }
        '409': { description: stale expected_version (view_conflict), content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '422': { description: 'validation_failed (unknown display key, display.invalid_combination)', content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
```
It creates a view version (F07 `saved_view_versions`), emits the existing event `view.updated` with `changed: [display]`, audit level `log`. Every member's own override still wins over the default (F08 3.4); the dialog tells the user that members with their own override keep it.

### 5.3 Rules
- **RULE-6.** `expected_version` guards against two leads overwriting each other (409). The new default applies to everyone without an override on the next load; open tabs refresh by realtime (`view.updated`).
- **RULE-7.** Validation is the same as for `PATCH /v1/views/{id}`; `group_by[0]=focus` is rejected (code-owned) and `parent` with a non-board layout is rejected (`display.invalid_combination`).
- **RULE-8.** Default for built-in team tabs of a team with no row yet: the row is created on first write (idempotent by `(team, system_key)`).

## 6. Group total: count or estimate sum (H11)
- Key `group_total` (section 3). The group header number is a button: click toggles the user's override; **Set as default** (5) saves it for everyone. Board column headers behave the same.
- SQL: the group count query of F08 8.4 gets one more aggregate in the same pass: `count(*) AS n, COALESCE(sum(i.estimate_points), 0) AS est`; no second query. Capped at the same 10001 rows; when capped the estimate shows "10,000+ issues" instead of a partial sum.
- Hidden when `estimates.scale = none`. When the scope mixes teams with **different scales** (points versus hours), the estimate option is disabled with a tooltip, because sums would mix units. Unestimated issues contribute 0 and the header says "0" only when every issue is unestimated, otherwise the sum; a tooltip lists "N unestimated".
- Fractional scales: the number is rounded to one decimal place; the stored values stay `numeric(8,2)`. Points only, not time (owner B50-16): `original_estimate_s` is not summed.
- Local engine computes both numbers in the grouping pass; the Go and TS implementations share the fixture `group-total-*`.
- Multi-valued groups (label, release): an issue's estimate counts in every group it belongs to, so the sum across groups can exceed the total (RULE-12 of F08).

## 7. Project and initiative display extras (after the first release)
Project list and initiative list gain group by `member`, start month, target month and `initiative` (project list only), ordering and a completed window, in line with Linear's project views. Group `member` is multi-valued (a project with several members appears in each group). Grouping by `initiative` uses `initiative_projects` and is multi-valued. Visibility: private projects and initiatives the viewer cannot read never appear. Timeline zoom `year` is added to the F08 timeline (axis 0.9 px per day, an assumption to verify in the mock). These keys are parsed from the first release (section 3) but not rendered until the after-release unit ships. Owner of the project display schema: F10 section 9; F08b owns only the keys.

## 8. Pull-request chip and the column catalogue (H18)
**Now (docs only, no count):** F08 9.6 gains five rows (`creator`, `release`, `links`, `time_in_status`, `pull_requests`), marked "v1.2, batch 33 proposal, unit F08-U45", all hidden by default on every device, so the base catalogue and `ui/issue-list-surfaces.md` 5 agree. The mock gap (`MOCK-DOCS-ALIGNMENT.md` K-23) stays open.
**After the first release:** the chip shows the number of linked pull requests, **open plus merged**; draft and closed are excluded (B50-18). Source: denormalised `issue_stats.pr_open_count` and `pr_merged_count` (request in F07c section 3), delivered in the issue row of the sync store so lists do not query F20. Clicking opens the Git links panel of the issue (F20). Repository visibility: the chip is hidden for viewers who lack access to some linked repository (a plain count would leak the existence of private links, D-F07c-4). The count is 0 for issues with no linked PR and the chip is then omitted. Accessible name "N linked pull requests". On phones the chip is a small number badge in the meta line.

## 9. Business rules (additional)
- **RULE-9.** Display validation never trusts the client: `Resolve` on the server rejects combinations (`parent` outside board, `team` on a one-team scope is accepted but useless and hidden by the UI, `focus` anywhere but My issues).
- **RULE-10.** Group header numbers never include issues the viewer cannot read (viewer predicate), for both count and estimate.
- **RULE-11.** `Set as default` is idempotent; repeating it with the same display produces no new version.
- **RULE-12.** URL parameters remain the highest-precedence source and are never saved by "Set as default" unless they are display options.
- **RULE-13.** Offline: the option is disabled with the reason "needs a connection"; the user override still works locally and syncs later.

## 10. UI, mobile, accessibility
Components touched (F08 9.7): `DisplayMenu` (new grouping options, footer buttons, confirmation dialog `SetDefaultDialog`), `GroupHeader` (number button `GroupTotalToggle`), `BoardView` (parent columns, read-only SLA columns), `PrChip`. States: loading, ready, forbidden (menu item absent), conflict (409 toast with Reload), offline (disabled item).
Keyboard: `Shift+V` opens the menu (existing); the group total button is reachable by `Tab` and toggled by `Enter` or `Space`; "Set as default" has no global shortcut (avoids accidents).
Mobile and tablet: grouping options in the display bottom sheet; the group total toggle is a tap on the header number (44 px target); on phones the PR chip is a number badge; "Set as default" is available but behind the same confirmation sheet. Screen readers: headers announce "N issues, switch to estimate" and "Total estimate N points, switch to count".
i18n keys: `issueList.group.{parent,team,release,sla_status,focus}`, `issueList.groupTotal.*`, `issueList.setDefault.*`, `issueList.pr.chip`.

## 11. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F08-U47 | Host slots on team, project and cycle issue lists | ui |  | `src/features/issue-list/route/HostFacetSlot.tsx` | F07-U36, U-F10-22, F11-22 | the three pages mount one slot; never on My issues; guests get nothing | S | |
| F08-U46 | UI: identifier-list route and page, command entry, save as view | ui |  | `src/features/issue-list/route/{IdListPage.tsx,parseIds.ts}` | F08-U09, F07-U15 | 100 limit; unknown and hidden ids omitted with no count leak; precedence of single id; read-only reorder | S | |
| F08-U48 | Grouping by parent (board) and team: schema, engine, drop patches, move-team dialog, read-only fallbacks, Go and TS parity | ui+api |  | `src/features/issue-list/display/{groupParentTeam.ts,MoveTeamDialog.tsx}, src/features/issue-list/engine/groupParentTeam.ts` | F08-U09, F08-U22, F08-U45 | RULE-1, RULE-2, RULE-5; `resolveDrop` table tests for both rows; no leak of unreadable parents | M | |
| F08-U49 | Group total (count or estimate), per-user override, scale rules, capped display | ui+api |  | `src/features/issue-list/display/{GroupTotalToggle.tsx,groupTotal.ts}` | F08-U45, F08-U19 | section 6 rules; shared fixture; hidden with scale none; mixed-scale disabled | S | |
| F08-U50 | "Set as default": endpoint, dialog, team-lead rule, conflict handling, audit | api+ui |  | `internal/issueviews/display_default.go, src/features/issue-list/display/SetDefaultDialog.tsx` | F07-U30, F08-U09 | RULE-6 to 8, 11; non-lead sees no item; 409 path; realtime refresh | M | |
| F08-U51 | Grouping by release and SLA status, Focus on My issues (F09 host), read-only behaviours | ui+api | after | `src/features/issue-list/display/{groupRelease.ts,groupSla.ts,focus.ts}` | F08-U48 | RULE-3, RULE-4, section 4.1; fixture for Focus | M | |
| F08-U56 | Project and initiative display extras (grouping, ordering, completed window), timeline year zoom in F08 | ui | after | `src/features/projects/display/{projectDisplayExtras.ts,TimelineYearZoom.tsx}` | F08-U09 | section 7 | M | |
| F08-U57 | PR counts into `issue_stats`, sync entity field, `PrChip` | api+ui | after | `internal/issues/stats/pr_counts.go, src/features/issue-list/list/chips/PrChip.tsx` | F20-U05 | section 8; chip hidden without repo access | M | |
Unit ids F08-U48 to U51 are free in the CSV on Dec 7 2026 and continue the hand-over suggestion (F08-U46 and U47 are used by F07c and F07b).

## 12. Test plan
Unit: `resolveDrop` rows, `Resolve` rejection table, group total arithmetic, Focus function. Contract: `display-default` incl. 403, 409, 422. Security: unreadable parents and teams, repository visibility for the chip, non-lead cannot write defaults (for all member types). Performance (targets, to measure): group count plus estimate in the same pass adds no second round trip; parent grouping of 200 columns renders within the F08 9.13 budget. Accessibility and i18n: pseudo-locale, keyboard walk of the header toggle. E2E: lead sets default, member with override keeps theirs, reset; group by team on a workspace view; board by parent drag a child. Mobile: sheet and badge.

## 13. Rollout and observability
No new entitlement. Display keys parsed from day one. Metrics `display_default_set_total{scope}`, `group_total_toggle_total{mode}`. Docs to touch: F08 9.6 (rows added in this PR set), F08 section 3.4 pointer, `ui/issue-list-surfaces.md` 5.

## 14. DECISIONS-NEEDED
| Id | Question | Default used above | Impact |
|---|---|---|---|
| D-F08b-1 | Parent column cap (200) and the Other parents column | 200 | board only |
| D-F08b-2 | Team leads identified by member role `lead` of the team | yes | atom mapping |
| D-F08b-3 | Focus groups and thresholds (3 days) | as 4.1 | My issues UI only |
| D-F08b-4 | Timeline year axis scale | 0.9 px per day | visual |
| D-F08b-5 | PR chip hidden when a linked repo is inaccessible | yes | chip accuracy |

## 15. Definition of done
- [ ] F08 9.6 lists the v1.2 columns (done in this PR set).
- [ ] Units F08-U48 to U50 built after owner confirmation; U51 and the F10 and F20 units after the first release.
- [ ] No existence leak through parents, teams, repositories.
- [ ] Go and TS parity on every shared fixture.
