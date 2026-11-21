# UI: Saved views, Search, My issues / Home, Triage (reviewed)

Provenance: Nov 16 answers. Related: `12-api-conventions.md` sections 4-5, F12 query language, `07-linear-deep-dive.md`, `08-keyboard-shortcuts.md`.

## 1. Saved views (decided)
- **Views list** (`G V`): tabs Personal / Team / Workspace, favorites, recent, search; create from any filter with `Alt+V`.
- **View entity types:** issues, projects, customers (more later); each has its own filter fields and layouts.
- **Sharing:** with people, groups, roles, teams or whole workspace, with `view` or `edit` rights; customer-visible views possible for customer orgs (filter additionally restricted by customer visibility).
- **Subscribe:** get notified when new items start matching (inbox/email/Slack per prefs), digest option.
- **Pin:** as a tab on a team page or as a sidebar item (respects sidebar customisation).
- **Query editor:** text query with autocomplete (fields, values, users, labels), inline error hints and a toggle to the visual builder; both edit the same filter AST; examples and history.
- **Share link:** token URL, read-only, expiry, revocable, optional restricted to customer org; respects permissions of the opener unless "public snapshot" (Enterprise, hides internal fields).
- **Versions:** each save of filter/display creates a version with restore and who changed it.
- Display options stored in the view: layout (list/table/board/timeline/graph), grouping and sub-grouping, columns, sorting, density, show sub-issues.
API: `/v1/views`, `/v1/views/{id}/versions`, `/v1/views/{id}/share`, `/v1/views/{id}/subscribe`, `/v1/views/{id}/items`.

## 2. Search (decided)
- `/` opens quick search; full results page `/search?q=`. **Multi-entity** (issues, projects, documents, customers, users, views), grouped sections.
- **Inline filters:** type `@` to mention team/user/status/label/priority/etc. which becomes a filter chip (Linear style); chips editable.
- **Operators:** `"exact phrase"`, key shorthand (`dq123` -> DQ-123), `-word` exclusion, field prefixes (`title:`, `assignee:`) mapped to the query language.
- **Sorting:** relevance (open/in-progress first as Linear), updated, created.
- **Deep search:** titles, descriptions, acceptance criteria, resolution notes, comments (respecting internal/external visibility for the viewer), attachment text (extracted text of PDFs/docs, Phase 2 option).
- **Recents:** recent searches and recently opened items (`O I`).
- **Snippets:** highlighted match with surrounding text.
- **Result cap:** 500 results max (as Linear), then "refine your search".
- **Archived issues (F30, D-F30-3 resolved Nov 20):** the results page and quick search have an **Include archived** toggle (default from `archive.include_in_search_default`, off). With it on, a section **Archived issues** follows the live results. Archived rows are labelled with an **Archived** badge (text, not colour only), show key, title, status, closed date and a match reason ("Matched Jira key ABC-123", "Matched Linear identifier ENG-45", "Matched title", "Matched excerpt"), and **never a body snippet**. They are found by **title, Draqen key and every external source id** the issue has from migration (a Jira key, a Linear identifier or uuid, a GitHub or GitLab ref; an issue migrated twice matches on each), plus the optional excerpt when an admin turned it on. A helper line under the section says: "Archived issues match title, keys and source ids only. Open one to search its text." Filters on archived results are limited to the facets the admin kept searchable (assignee, labels, status, project, team, created and closed dates); the others are hidden or disabled with a tooltip. Opening a row loads the restored read-only issue (loading skeleton, 503 retry state, 404 when erased). Typing a key-shaped query (`ABC-123`, `ENG-45`, `owner/repo#12`) shows an exact-match row first, even for an archived issue. Empty state when only archived matches exist and the toggle is off: "No live results. 3 archived issues match. Include archived?" Keys: `search.archived.*`, `archive.search.*` (`i18n-keys.md` namespace `archive`). Shortcuts: toggle is focusable, no new key.
Engine: Postgres FTS (`tsvector`) + trigram for keys/titles; ranking function; later pluggable engine behind a `Search` interface (OpenSearch if scale demands, ADR-001). Permission and customer-visibility predicates are part of the query (no post-filtering).
API: `GET /v1/search?q=&types=&filter=&order_by=&first=`.

## 3. My issues / Home (decided)
- Route `/my-issues` (`G M`) with tabs **Assigned, Created, Subscribed, Activity** plus **Mentioned me** and **Reported by me**; grouping (status/priority/team/project), same list component and view controls; saved as a system view.
- **Home widgets** (optional landing dashboard): my open by priority, due soon, SLA at risk, recently updated, recent items, review requests/PR status, pinned views; user can add/remove/reorder widgets (limited layout customisation per earlier decision; admin default per role).
- **Default home** is a user preference (My issues, Inbox, a team page, a view, Home dashboard) with a workspace default per role (customers default to My tickets).

## 4. Triage (decided)
- Route `/triage` (`G T`; team filter in the toolbar), count badge. **Incoming queue** collects items from email, forms, integrations (Slack intake, Git, API), customers and manual `Triage` status; sorted oldest first with source icon and requester/customer.
- **Actions** on selected item: accept `1`, decline `2`, mark duplicate `3`, snooze `H`.
- **Accept dialog:** one step to set team, issue type, priority, assignee(s), project, labels, component, SLA policy, and optional note/comment (internal/external); runs gates; moves to the team's default start status (e.g. Backlog/Todo).
- **Decline** requires a **reason** (configurable list + free text) and can notify the requester (external comment/email via template); moves to Canceled.
- **Duplicate:** pick original (search), merge subscribers, apply team duplicate behaviour.
- **Auto triage:** rules/suggestions: route by keywords/component/customer to team, set priority, assign; AI suggestions in Phase 4 shown as one-click chips.
- **Triage SLA:** time-in-triage clock and breach alerts using the same SLA engine (policy "triage" per team).
- Permissions: `issue.triage`; who can triage is a team setting.

## 5. Decisions (Nov 16)
Declined/duplicate tickets are visible to the requester with the external reason (configurable). Attachment text extraction for PDFs/docs yes, OCR no. Status: **reviewed**.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | View, Issue (windowed), Team, Member, Status, Label, Notification |
| On demand / RTK Query | deep search `GET /v1/search` via `serverQuery`; shares, versions, subscriptions via RTK Query |
| Mutations | create/edit view, my-issues and triage actions (queued) |
| Server fallback | `serverQuery` when the filter exceeds local coverage |
