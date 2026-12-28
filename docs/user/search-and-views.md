# Search and views

Search will help you find work. A view will save a filter and display setup so
you can return to the same slice of work. This page describes the intended
experience.

> **Status: Planned.** Query parsing and filter compilation are implemented in
> the API. The search and saved-view service layers are partially implemented,
> but their HTTP handlers are not mounted. There is no search, key lookup,
> saved-view, sharing, subscription, or user-interface feature available to
> end users yet.

## Search (Planned)

When available, `/` will open quick search. The full search page will group
results by issues, projects, documents, customers, people, and views. Results
will only include items you are allowed to read.

### Find an issue by key (Planned)

You will be able to search with an issue key in several forms:

```text
DQ-123
dq123
DQ 123
#123
```

`#123` will need a team context. Search will also recognize moved keys and
team-key aliases when you can see the matching item.

### Search words, phrases, and exclusions (Planned)

Words are combined, so all of them must match. Put an exact phrase in double
quotes. Prefix a word with `-` to exclude it. Use `OR` when either alternative
is acceptable.

```text
login access
"access denied"
login -timeout
login OR authentication
```

Search will show highlighted snippets and has a 500-result limit. Refine the
words or filters if you reach that limit.

### Narrow a search with filters (Planned)

You will be able to use a field and value to narrow the result, such as
`assignee:me`, `priority:high`, `team:DQ`, or `due<+1w`. Use `@` for an inline
filter mention, for example `@assignee:me` or `@DQ`. The interface will turn a
resolved `@` filter into an editable chip.

For a full reference, including dates, labels, nested filters, and all query
forms, see [Query language](../api/query-language.md).

Search results can be sorted by relevance, updated time, or
created time. A deeper search will include issue text and comments while still
respecting each item's visibility. Attachment text search is planned for a
later phase.

### Recent searches (Planned)

Your recent searches and recently opened items will be available from search
and the command menu. You can clear your recent searches.

## Saved views (Planned)

A saved view will store a filter, an item type, and display choices. Views will
support issues, projects, and customers.

Save the current filter with `Alt+V`. A personal view will be the default.
Shared views can be saved for a team or the workspace when you have permission.

When you run a shared view, its results will be filtered using *your* access. A
view owner will not be able to use a view to reveal items you cannot read.

### Find and organize views (Planned)

The Views page, opened with `G V`, will have Personal, Team, Workspace, Shared
with me, and Favorites tabs. You can search within the visible views, switch
between issue, project, and customer views, and pin a view to a team tab or
your sidebar.

System views will provide common starting points, such as active work, backlog,
triage, and unassigned work. System views cannot be deleted.

### Share a view (Planned)

**Planned:** You can share a view with a person, group, role, team, workspace,
or eligible customer organization. Each grant is either view-only or edit.
Customer-visible views are limited to fields customers may filter and see.

**Planned:** A read-only share link can have an expiry and can be revoked. Its
token is shown only when the link is created. Public snapshots are a separate,
permission-controlled sharing mode.

### Change and restore a view (Planned)

**Planned:** Editing a view's name, filter, or display creates a version. You
can review earlier versions and restore one; restoration creates a new version
rather than overwriting history. Deleting a view is reversible during its
retention period.

### Subscribe to matching work (Planned)

**Planned:** Subscribe to a view to hear about newly matching items. Choose
instant, daily, or weekly delivery and pause or remove the subscription later.
Each run still uses the subscriber's own access.

## Command menu (Planned)

**Planned:** Open the command menu with `Mod+K` to find recently opened items
or search by prefix. Prefixes include `i` for issues, `p` for projects, `u` for
people, `t` for teams, `l` for labels, `f` for favorites, `d` for documents,
`v` for views, and `c` for customers. The menu only returns entries you can
read.
