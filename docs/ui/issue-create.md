# UI: Create issue (modal, inline, sub-issue) (draft v0.1)

Status: draft from Nov 16 answers. Related: `ui/issue-detail.md`, `ui/issue-list.md`, `08-keyboard-shortcuts.md`.

## 1. Entry points (one `IssueComposer` component)
| Entry | Trigger |
|---|---|
| Global modal | `C` anywhere, sidebar New issue button, command menu |
| From template | `Alt+C` template picker |
| Inline quick add | top of a list group / board column (inherits group context: status, assignee, project...) |
| Sub-issue | `Shift+O` on an issue, or "Add sub-issue" in the Sub-issues section |
| From comment/selection | selected checklist or text to sub-issues (`Shift+O`) |
| URL | `/new?title=&team=&description=&assignee=&labels=&links=` (pre-filled create URL, B15) for dashboard/commerce-api deep links |
| API | same fields via `POST /v1/issues` |

## 2. Modal layout
```
[Team picker v] [Issue type picker v]                      [Template v]
Title ______________________________________  (duplicate hints appear under it)
Description (rich text editor, slash menu, paste images)
[Type-specific fields: Acceptance criteria, Resolution notes...  (only if visible for this type)]
Chips: [Status] [Priority] [Assignee(s)] [Labels] [Project] [Cycle] [Due] [Estimate] [More...]
Customer: [Customer org picker + requester]   (shown for types/teams with service desk)
Attachments: drop zone / paste
Sub-issues: + Add sub-issue rows (titles, optional assignee)
Required fields: marked * and listed; Create disabled until satisfied
Footer: [x] Create more  (Mod+Shift+Enter)        [Cancel Esc]  [Create Mod+Enter]
```
- Order follows field configuration (D4) per team + issue type: visible, required, defaults, label overrides.
- **Type picker first** (changes the visible fields and template defaults); last-used type remembered per team.
- Property chips use the same pickers and single-key shortcuts as the issue page.
- Required markers: fields required `always` or `on_create` show `*`; clicking the Create button when invalid scrolls to the first missing field. Fields only required `on_transition` are not asked at creation.
- Assignee default: team default assignee, component default assignee, or auto-assign-to-self preference (R preferences).
- Role fields (Developer, Dev lead, Product lead...) inherit defaults from project/team when empty.
- Customer block: shown when team has service desk on; requester picker searches customer contacts; "visible to customer" default per type.
- Sub-issues: rows created after the parent in the same atomic request (`POST /v1/issues` with `sub_issues[]`), allowed child types from `issue_type_rules`.
- Attachments uploaded via presigned flow immediately, attached on create; limits R9.3.

## 3. Duplicate hints
Debounced (300 ms) search while typing the title (>= 3 chars): shows up to 5 similar open issues in the same workspace the user can see (full-text now, vectors Phase 4). Click opens in peek; "This is the same issue" links as `relates` or aborts. Never blocks creation.

## 4. Drafts
Auto-saved locally (IndexedDB) and server-side every few seconds after first edit (`issue_drafts` table, per user, per team; one active draft per modal instance). Closing with `Esc` keeps the draft; a "Resume draft" entry appears in the modal and command menu; drafts expire after 30 days; submitting deletes them.

## 5. Create more
Toggle keeps the modal open after create and keeps team, type, project, labels and assignee (not title/description); `Mod+Shift+Enter` creates and keeps going.

## 6. Gates and rules at creation
Create runs the same gate/rule engine as updates (`required_fields` with `on_create`, role restrictions on initial status). Failure returns `422 validation_failed` or `gate_failed` with fields; UI marks them inline without clearing the form. Rules triggered on create (auto-assign, SLA start, canned notifications) run after commit; their results arrive via realtime.

## 7. Customer mode
Customers see a simplified "New ticket" page (not the modal): fields limited to customer-editable ones for the chosen ticket type, attachments, no internal chips. Same API; server filters fields.

## 8. API
`POST /v1/issues` (fields, `sub_issues[]`, `attachments[]`, `draft_id`), `GET /v1/teams/{id}/create-config?type=` (effective fields, defaults, required flags for this user), `GET /v1/issues/similar?title=`, `PUT /v1/drafts/{id}`, `GET /v1/templates`.

## 9. Performance
Modal opens < 50 ms (config cached per team/type); editor lazy-loaded but prefetched on hover of the New button; create round trip optimistic: the issue appears in lists immediately with a pending key until the server returns `DQ-123`.

## 10. Open questions
1. Max sub-issue rows at create time (proposal 20)?
2. Should "Create" be allowed with an unresolved duplicate hint without a confirmation? (proposal: yes, no confirmation)

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | FieldConfig (effective), IssueType, Team, Label, Member, Project, Cycle, Status |
| On demand / RTK Query | drafts (`PUT /v1/drafts/{id}`), templates, similar issues (`GET /v1/issues/similar`) via RTK Query |
| Mutations | `createIssue` with a client UUIDv7 id (queued, optimistic with pending key) |
| Server fallback | none |
