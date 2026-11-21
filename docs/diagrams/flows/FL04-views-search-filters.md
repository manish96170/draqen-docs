# FL04 Views, search and filters

Features: F07 (primary), F26 (local engine), F17 (view_match notifications), F08. UI: `ui/views-search-home.md`, `ui/issue-list.md`.

---

## 1. Filter AST: local engine versus server fallback

```mermaid
flowchart TD
    A["User builds filter chips or loads a saved view"] --> B["Normalise to filter AST, validate against registry"]
    B --> C["analyzeCoverage on synced scope"]
    C --> D{"complete true"}
    D -- yes --> E["Run local engine on in-memory store"]
    E --> F["Authoritative result, no network"]
    D -- no --> G["Show provisional local rows"]
    G --> H["POST /v1/issues/query with the same AST"]
    H --> I["Server applies visibility predicates in SQL"]
    I --> J["Replace provisional rows, keyset cursor with pinned now"]
    B --> K{"Filter field not in local store"}
    K -- yes --> H
```

**What the user sees:** lists filter instantly; if the filter reaches outside the synced window (old closed issues, a custom field not in the store), rows appear immediately and refine when the server answers.

**What the system does:** one AST, two engines, identical comparators and sort order (F26 RULE-21); `local_complete_hint=true` filters must match the server for data inside scope (F07 RULE-41); relative dates resolve with workspace timezone and one pinned `now` stored in the cursor; fields the viewer cannot see give `filter.field_forbidden`.

**Touches:** tables `issues` and indexes, `saved_views` (optional), client IndexedDB; endpoints `POST /v1/issues/query`; permissions `issue.read`, `field.<key>.view`; rules RULE-5, 7, 9 (F07), RULE-19, 21 (F26).

---

## 2. Create, version and share a saved view

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant UI as Views UI
    participant API as Views API
    participant DB as Postgres
    U->>UI: save current filter as view
    UI->>API: POST /v1/views with filter, display, scope
    API->>API: authz view.create or view.create.shared, 50 KB limit, name unique
    API->>DB: saved_views and saved_view_versions row
    API-->>UI: 201 view with version 1
    U->>UI: share with team, group or customer
    UI->>API: PUT /v1/views/id/shares
    API->>DB: replace grants, check view.share.customer and entitlement
    API-->>UI: grants_added and grants_removed
    U->>UI: edit filter later
    UI->>API: PATCH with expected_version
    alt stale version
        API-->>UI: 409 conflict with current view
    else ok
        API->>DB: new saved_view_versions row
        API-->>UI: 200
    end
```

**What the user sees:** the view in the sidebar, share dialog with people, groups, teams and customers, a version history to restore.

**What the system does:** saving filter, display or name makes a version; reorder, pins and shares do not; duplicates get `(2)` in the UI and `409 view.name_taken` over the API; customer share needs `customer_visible=true` and `permission=view`; share links store only a token hash and make a guest principal.

**Touches:** tables `saved_views`, `saved_view_versions`, `view_shares`, `share_links`, `view_pins`; events `view.created`, `view.updated`, `view.shared`, `view.version_restored`, `view.pinned`, `share_link.created|accessed|revoked`; permissions `view.create`, `view.create.shared`, `view.edit`, `view.share`, `view.share.customer`, `view.share_link.manage`, `view.version.restore`; RULE-25..30, 37 (F07).

---

## 3. Saved view subscription matcher

```mermaid
sequenceDiagram
    autonumber
    participant S as Subscriber
    participant API as Views API
    participant EV as Outbox events-views
    participant M as Matcher worker
    participant DB as Postgres
    participant N as Notifier
    S->>API: PUT /v1/views/id/subscription (instant, digest)
    API->>DB: saved_view_subscriptions row
    EV->>M: issue.created or issue.updated batch (about every 60 s)
    M->>DB: evaluate view AST as the subscriber (their me, visibility)
    M->>DB: diff against saved_view_subscription_seen
    alt new matches
        M->>DB: emit view.new_match (max 20 ids and a count)
        DB-->>N: view_match notification
    end
    alt compile or validation error
        M->>DB: error_count + 1
        M-->>DB: at 5 errors is_paused and view.subscription_paused
    end
```

**What the user sees:** an inbox item "3 new issues match Bugs for me"; subscription auto-pauses with a banner if the view breaks.

**What the system does:** evaluates strictly as the subscriber, so restricted or internal rows are never counted or listed; ids re-checked on render; deleting a view unsubscribes everyone (rows kept 30 days for restore).

**Touches:** tables `saved_view_subscriptions`, `saved_view_subscription_seen`, `notifications`; events `view.subscribed`, `view.unsubscribed`, `view.new_match`, `view.subscription_paused`; permission `view.subscribe`; rules RULE-31..34 (F07).

---

## 4. Global search and command menu

```mermaid
flowchart TD
    A["Type in search or Cmd K"] --> B["Debounce 120 ms, cancel in-flight"]
    B --> C["Local index: recents, issues in store, commands"]
    C --> D["Show instant local hits"]
    B --> E{"Query shape"}
    E -- "key shorthand dq123 or #123 with team" --> F["Resolve via team key, aliases, merged_into"]
    E -- text --> G["GET /v1/search quick=true prefix match, 8 hits per type"]
    G --> H["Server FTS with visibility predicates"]
    F --> I["Merge and rank results"]
    H --> I
    I --> J["Enter or open: upsert recent_searches"]
    J --> K["search.performed sampled 1 in 10"]
```

**What the user sees:** instant results grouped by type (issues, projects, docs, people), highlighted snippets in the full search page, recent searches.

**What the system does:** quick mode skips comments and snippets; deep search counts comment matches only when the viewer may read the comment and parent; archived issues only with `include_archived`; rate limited by cost (`429` with `Retry-After`).

**Touches:** tables `issues` search vectors, `recent_searches`, `recent_items`; events `search.performed` (analytics, batched, no outbox); permissions `search.use`, `search.attachments`, `search.semantic`; rules RULE-14, 17, 19..24 (F07).

---

## 5. Customer-side filtering (whitelist)

```mermaid
flowchart LR
    A["Customer opens My tickets"] --> B["Filter UI built from customer_visible whitelist"]
    B --> C["AST with scope mine, org or shared"]
    C --> D["Server adds customer predicate: org or own mode, hide label, shares"]
    D --> E["Result list without internal fields"]
    B --> F["Settings of mode, filter, hide label never returned"]
```

**What the user sees:** only fields marked customer visible are filterable; tickets they may not see do not appear in counts.

**What the system does:** predicates are SQL, so pagination and totals do not leak; `scope=shared` shows tickets reached through shares only.

**Touches:** tables `issues`, `issue_shares`, `customers.visibility_*`; permissions `issue.read` under member type `customer`; RULE-49..54 (F14).
