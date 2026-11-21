# UI: Issue detail (peek panel and full page) (reviewed)

Provenance: Nov 16 answers. Related: `ui/issue-list.md`, ADR-007 (rich text), ADR-008 (permissions), `11-data-model.md` 3.4, 3.13-3.15.

## 1. Presentation
Same component in two hosts: **peek panel** (right side of a list, URL `?peek=DQ-123`) and **full page** (`/issue/DQ-123`). Expand button, `Esc` closes peek, `Enter` from list opens, `Mod+Shift+Enter` full page. Prev/next issue in the list with `J/K`.

## 2. Layout (two columns plus tabs)
```
Header: [type icon] DQ-123  [origin chip: Migrated]  ... favorite, share, subscribe, more
Title (editable inline, autosave)
+---------------------------------------+------------------------+
| Main column                           | Properties sidebar      |
|  Description (rich text)              |  (collapsible groups)   |
|  Acceptance criteria (rich text)      |                         |
|  Resolution notes (rich text)         |                         |
|  Checklist                            |                         |
|  Sub-issues (progress, inline add)    |                         |
|  Relations (blocks/relates/duplicate) |                         |
|  Attachments                          |                         |
|  Git links (branches, PRs, status)    |                         |
|  Customer block                       |                         |
|  SLA block                            |                         |
|  Tabs: Comments | History | Worklog | Links                     |
+---------------------------------------+------------------------+
```
Every block is a **field/section** governed by field configuration (D4): visible, required, customer-visible/editable, label override per language, position. Sections the user lacks permission for or the admin hid are not rendered. Resolution notes can be required on transition to a done category (gate).

## 3. Main column sections (decided)
| Section | Notes |
|---|---|
| Header | key, type icon (changes type if allowed), origin chip (Migrated/Synced with source link), favorite `Shift+F`, subscribe `Shift+S`, share, more menu |
| Description, Acceptance criteria, Resolution notes | Three separate rich-text editors (TipTap, ADR-007), autosave with `version` check, description history (P2), inline comments on selected text (`Shift+Q`) |
| Checklist | Lightweight checklist items on the issue (not sub-issues); convert item to sub-issue (`Shift+O`) |
| Sub-issues | Progress bar, nested list with inline add (`Shift+O`), drag to reorder; allowed child types from `issue_type_rules` |
| Relations | blocks / blocked by / relates / duplicate; add via `/` or button; duplicate marking closes issue per team setting |
| Attachments | grid/list, drag-drop upload, paste images, size limits (R9.3), visibility internal/customer |
| Git links | branches, PRs, commits with state; "copy branch name" button; PR status feeds gates/automation |
| Customer block | customer org, requester, customer requests linked, visibility toggle (shown to customer?) |
| SLA block | policy, first-response and resolution timers, paused state, breach time |

## 4. Properties sidebar (decided, grouped; each group collapsible, order configurable)
| Group | Fields |
|---|---|
| People and state | Status, Priority, Assignees (multi, primary marked), Reporter, plus **role fields** (see 4.1) |
| Classification | Labels, Components, Issue type |
| Planning | Project, Milestone, Cycle, Parent |
| Effort and dates | Estimate, Original/Remaining/Spent time, Due date (start date optional) |
| Versions and environment | Affects/Fix versions, Environment |
| Custom fields | grouped as configured |
| Customer and visibility | Customer org, visible to customer toggle, customer hidden-label effect indicator |
| Subscribers | avatars, manage `Shift+W` |
| Origin | native/imported/synced, source system, external key/URL, imported at |
All pickers open with the same single-key shortcuts as in lists (`S`, `P`, `A`, `L`, `Shift+P`, `Shift+E`, `Shift+D`, `Shift+C`).

### 4.1 Configurable role fields (new requirement)
"Developer", "Developer lead", "Product lead", "Reporter" and similar are **user-type fields**, not hardcoded columns beyond assignee/reporter. Admin defines role fields at workspace level (name per language, single or multiple users, allowed roles/groups to pick from) and enables them per team and per project. Defaults can **inherit**: a project or team may define default people per role (e.g. project's Product lead fills new issues automatically) with override on the issue. Stored as custom fields of type `user`/`multiuser` plus `team_role_defaults` and `project_role_defaults` (X1 inheritance pattern). Appear in the sidebar People group in admin-set order and are filterable/groupable like any field.

## 5. Tabs
| Tab | Content |
|---|---|
| Comments | Thread list + composer (section 6) |
| History | Activity from `issue_events` (field changes, status moves, rule actions, imports) with actor type badges (user, rule, loop, import), filters (all/comments/changes) |
| Worklog | Time entries, add time `W` (proposal), totals, customer-visible flag |
| Links | All linked objects: relations, git, attachments summary, external issue (Linear/Jira sync) |

## 6. Comments (decided)
Features: internal/external toggle, threaded replies, reactions, edit/delete (shows "edited"), resolve thread, canned responses picker, translate button per comment (O2), inline comments anchored to description text. **Every feature can be disabled by admin** at workspace or team level (`comment_settings`: allow_threads, allow_reactions, allow_edit_window_minutes, allow_delete, allow_resolve, allow_canned, allow_translate, allow_inline).
- Composer: visible toggle **Internal | External** with distinct colour and lock icon; default external for customer members, last-used for staff with confirmation when switching to external; warning if mentioning a customer-hidden user in external comment.
- External comment on a ticket notifies the customer by email/inbox; internal never.
- Submit `Mod+Enter`; attach `Shift+A`; slash menu, mentions, emoji, markdown shortcuts (R11.3).
- Required comment gates (C3 extension) prompt the composer inline in the transition dialog.

## 7. Customer view of the same page
Same component, member_type=customer: only customer-visible sections/fields/comments/worklogs, editable fields per `customer_editable`, reopen button if status category done and permission granted, no sidebar internals (assignees may show as team name per setting). Server returns the already-filtered object.

## 8. API (resources)
`GET /v1/issues/{id|KEY}?include=assignees,labels,components,parent,sub_issues,relations,attachments,git_links,customer,sla,custom_fields`; `PATCH /v1/issues/{id}`; `POST /v1/issues/{id}/comments`; `GET /v1/issues/{id}/events`; `POST /v1/issues/{id}/worklogs`; relations/attachments/subscribers sub-resources; `GET /v1/issues/{id}/field-config` (effective fields for this user and type, including required/visible/labels).

## 9. States and errors
Loading from cache instantly then revalidate; `409`: scalar fields are re-sent with the fresh version and a quiet "Overwrote <name>'s change" toast with Undo is shown, rich text and structured config open the conflict dialog (F26 RULE-31); `gate_failed` opens gate dialog; permission loss mid-edit shows read-only banner; offline queue (launch scope, F26 RULE-23) shows pending badge on fields.

## 10. Performance
Peek opens from cache < 100 ms; heavy sections (history, git, worklog) lazy per tab; editors lazy chunk; prefetch on row hover; images lazy.

## 11. Decisions (Nov 16)
1. **Log time:** both places. Worklog tab (full list) and an inline "Log time" button beside Estimate/Time spent; same dialog; shortcut `W`.
2. **Duplicate:** marking an issue duplicate asks for the original, links them (`duplicate` relation), and moves the issue to the team's "Duplicate" status (canceled category). Team setting `duplicate_behavior`: `move_and_link` (default) | `link_only` | `off`. Comment on the duplicate notifies subscribers with a pointer to the original; subscribers of the duplicate are added to the original (setting).
3. **Customers and assignee names:** workspace default shows only the team name; per team override `show_assignee_to_customers` (names/team name only/hidden). Applies to API responses for customer member types, not only the UI.
Status: **reviewed**.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Issue (windowed), Status, Workflow, FieldConfig, Member, Label |
| On demand / RTK Query | Comment, Attachment, Worklog, history (`issue_events`) on demand with the `issue:<id>` channel |
| Mutations | field edits, comment create/edit, worklog, relations, subscribe (queued; rich text and structured config use the manual conflict dialog) |
| Server fallback | `fetchEntity` by id or key outside local scope |
