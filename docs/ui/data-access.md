# UI: Data access (shared by all page specs)

Status: shared reference. Each page spec links here and lists only what differs on that page.

Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3 and 8.3. Pages read and write through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never call `fetch` or IndexedDB; the REST endpoints in a page spec are the server side of the engine or its RTK Query fallbacks. Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration belong to the feature build unit.

| Class | Entities | How a page reaches it |
|---|---|---|
| Synced metadata | Team, Member, Group, Status, Workflow, IssueType, Label, Component, Project, ProjectStatus, Initiative, InitiativeRelation and InitiativeProject (when enabled), Milestone, Cycle, Release, View, Favorite, CustomFieldDef, FieldConfig, Terminology, Branding, Setting, Prefs, Notification | local reads; the delta refreshes them after any change |
| Windowed | Issue (the local set rule of F26 2.3) | local reads inside the window; `fetchEntity` and `serverQuery` outside it |
| Server-first | Comment, Attachment, Worklog, Document, KbArticle, Customer, Rule, Webhook, Job, Dashboard (header and widgets), review data | RTK Query with ETag and stale-while-revalidate; channel invalidation |
| Mutations | issue field edits and issue creates go through the offline queue (F26 8.4, RULE-28 to 30; creates send `client_id`, F26 8.4a); comments, worklogs, relations, subscribe, admin saves, dashboards, documents, KB, reviews and macro runs are online-only | `mutate` for queued writes, RTK Query mutations otherwise |
| Server fallback | counts for large groups, older issues, other teams, full text | `useCount`, `serverQuery`, `fetchEntity` |

First-release rule: comments, documents, KB, customers, rules and dashboards are server-first (F26 8.3, `ui/README-ui-set.md` section 1). Small writes to synced entities that a page names itself (inbox read state, preferences, favorites) are queued like issue edits.
