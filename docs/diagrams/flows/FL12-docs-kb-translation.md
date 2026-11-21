# FL12 Documents, knowledge base and translation

Features: F12 (collab docs), F13 (knowledge base), F24 (translation, glossary), ADR-007 (rich text), ADR-009 (i18n and translation). UI: `ui/knowledge-docs.md`.

---

## 1. Collaborative editing room lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant C as Client editor
    participant API as Docs API
    participant WS as Collab gateway
    participant DB as Postgres
    participant CP as Compactor
    C->>API: POST collab-ticket for document
    API->>API: authz doc.read or doc.edit, room admission under row lock on doc_rooms
    alt editors below max_editors (25)
        API-->>C: ticket can_edit true
    else full
        API-->>C: ticket viewer-by-limit, retries every 20 s
    end
    C->>WS: connect with ticket, sync step Yjs
    WS->>DB: insert doc_updates per accepted update (at most 20 per tx)
    WS-->>C: fan out after commit, awareness cursors
    CP->>DB: compact updates into snapshot, debounce 60 s
    CP->>DB: document.content_saved with added mentions and linked issues
    C->>C: 300 s idle: leave, show Paused click to resume
    Note over WS: Sweeper closes rooms with zero connections, errors 4403 access lost, 4410 scope deleted, 4423 locked
```

**What the user sees:** live cursors and names, a read-only banner when the room is full or the doc is locked, a "Paused, click to resume" state after idle.

**What the system does:** content only changes through Yjs updates (or `PUT /content` in lock mode and admin recovery); rejects updates when `can_edit=false`; consumers of `member.removed`, `role.published`, `team.archived`, `project.deleted`, `cycle.deleted` drop connections.

**Touches:** tables `documents`, `doc_rooms`, `doc_updates`, `doc_snapshots`; events `document.created|updated|content_saved|version_created|locked|unlocked`; jobs `doc.sweep_rooms`; permissions `doc.read`, `doc.edit`, `doc.lock`; RULE-9, 12..16 (F12).

---

## 2. Document tree: move, delete subtree, version restore

```mermaid
flowchart TD
    A["Document tree action"] --> B{"Action"}
    B -- move --> C["Same scope or cross scope: needs doc.edit on source and doc.create on target"]
    C --> D{"Depth at most 8 and not under own descendant"}
    D -- no --> X["422 depth_exceeded or cycle"]
    D -- yes --> E["sort_key between neighbours, descendants rescoped in same tx"]
    B -- delete --> F["Soft delete subtree with one deleted_at value"]
    F --> G["Rooms closed, restore revives rows with the exact deleted_at"]
    B -- restore version --> H["Write current as version, apply snapshot as new Yjs update"]
    H --> I["document.version_restored"]
    E --> J["document.updated changed parent_document_id and sort_key"]
```

**What the user sees:** drag in the sidebar tree, Undo toast on delete, version history with restore.

**What the system does:** one `cycle` document per cycle; documents are internal only (customer-restricted share links are refused); downgrade below `documents` entitlement keeps documents readable but blocks create and edit.

**Touches:** tables `documents`, `doc_versions`, `share_links`; events `document.updated|deleted|restored|version_restored`, `share_link.created|revoked`; permissions `doc.create`, `doc.delete`, `doc.history.restore`, `doc.share_link.manage`; RULE-1..7, 10 (F12).

---

## 3. KB article authoring, review and publish

```mermaid
stateDiagram-v2
    [*] --> draft: kb_article.created
    draft --> in_review: submit review with reviewer
    in_review --> draft: request changes or approve (approval bound to content_hash)
    draft --> published: publish now, gates pass
    draft --> scheduled: publish_at between 1 min and 365 days
    scheduled --> published: kb.publish_due each minute
    scheduled --> draft: publish_failed gate fails, kb_article.publish_failed
    published --> draft: unpublish, readers get 404 at once
    published --> archived: archive
    archived --> draft: restore
    draft --> trashed: delete, 90 day trash
    published --> trashed: delete implies unpublish
    trashed --> draft: restore
```

**What the user sees:** an article editor with audience selector (internal, customers, public), review requests, scheduling, a version history and "needs review" reminders.

**What the system does:** publish gates run in the transaction (audience not wider than category, non-empty title and body, public requires a non-internal category chain and entitlement `kb_public`); editing an approved draft clears approval; autosave does not emit events; slug or category change of a published public article writes a 301 redirect.

**Touches:** tables `kb_articles`, `kb_article_versions`, `kb_categories`, `kb_slug_redirects`, `kb_translation_groups`; events `kb_article.created|updated|status_changed|published|unpublished|publish_scheduled|publish_failed|version_created|review_due|deleted`; jobs `kb.publish_due`, `kb.review_due_scan` (tick-daily); permissions `kb.author`, `kb.review`, `kb.publish`, `kb.delete`, `kb.category.manage`; RULE-1..16 (F13).

---

## 4. Public help centre read path and feedback

```mermaid
flowchart TD
    A["Visitor opens help centre URL"] --> B["Static or SSR render by draqen_public DB role"]
    B --> C{"Article published, audience public, category chain public"}
    C -- no --> X["404"]
    C -- yes --> D["Render article, sitemap, robots, search endpoint"]
    D --> E["Visitor searches"]
    E --> F["kb_search.logged batched, no outbox"]
    D --> G["Visitor votes helpful"]
    G --> H["kb_public_record_feedback definer function, drain job emits kb_feedback.submitted"]
    D --> I["Contact us or create ticket"]
    I --> J["kb_deflection.recorded outcome ticket_created or solved or abandoned"]
    D --> K["Old slug requested"]
    K --> L["301 from kb_slug_redirects"]
```

**What the user sees:** a branded public help site with search, helpful buttons and a link to contact support.

**What the system does:** the public role cannot write the outbox, so feedback goes through a SECURITY DEFINER helper and a drain job; customers-audience articles require a login and the audience scopes; `kb.public_enabled=false` keeps public articles readable by logged-in users only.

**Touches:** tables `kb_feedback`, `kb_deflections`, `kb_search_log`, `kb_slug_redirects`; events `kb_feedback.submitted`, `kb_deflection.recorded`, `kb_search.logged`; permissions `kb.read`, `kb.feedback.create`, `kb.public_site.manage`; F13 section 5.

---

## 5. Insert KB article into a reply

```mermaid
sequenceDiagram
    autonumber
    participant A as Agent
    participant C as Composer
    participant API as KB API
    participant DB as Postgres
    A->>C: type slash kb and search
    C->>API: GET kb search with kb.read.internal
    API-->>C: matching articles by visibility and language
    A->>C: pick article, mode link or full body
    C->>API: record insertion
    API->>DB: kb_article.inserted_in_reply with article, comment, issue, mode
    C->>C: insert link or rendered doc into reply
```

**What the user sees:** a one-key insert of the answer into the reply, using the article language matching the customer.

**What the system does:** analytics about which articles resolve tickets; customers receive only public or customers-audience articles.

**Touches:** tables `kb_article_insertions`; events `kb_article.inserted_in_reply`, `comment.created`; permissions `kb.read.internal`, `comment.create.external`; F13 section 5.

---

## 6. Translation with glossary placeholders and validation

```mermaid
flowchart TD
    A["POST /v1/translate target_type, target_id, target_lang"] --> B{"Language enabled and not same language"}
    B -- no --> X["422 lang_disabled or same_language"]
    B -- yes --> C["Walk rich text: send only plain text nodes, skip code, mentions, issueRef, images, URLs"]
    C --> D["Replace protected tokens with p1 p2, run pairs r1 r2 for marks"]
    D --> E["Resolve glossary scope: customer, team, workspace, longest match wins"]
    E --> F["Replace matches with g1 g2 per action keep or replace or do not translate"]
    F --> G["Cache lookup by content hash and glossary version"]
    G -- hit --> L["Return"]
    G -- miss --> H["Plan cap, provider cap, provider chain by priority"]
    H --> I["Provider translates masked text"]
    I --> J{"All g, p, r tokens appear exactly once and nested"}
    J -- no --> K["Retry once, drop failed glossary tokens, cache glossary_applied false"]
    J -- yes --> M["Restore tokens, rebuild identical node tree with translated text"]
    K --> M
    M --> L
```

**What the user sees:** translated text with a notice and a toggle to the original; admins manage glossaries with entries (word or exact match, keep or replace per language).

**What the system does:** original is never changed; output tree identical to input (ids, attrs, marks); usage metered in characters per month with 80, 95 and 100 % thresholds; at the plan cap requests return the untranslated text with a notice.

**Touches:** tables `translation_cache`, `translation_providers`, `glossaries`, `glossary_entries`, `usage_counters` (`translation_chars`); events `translation.completed|failed`, `translation_provider.configured|tested`, `glossary.created|updated|deleted`, `glossary_entry.created|updated|deleted|imported`, `usage.limit_warning|reached|cleared`; permissions `translation.use`, `translation.provider.manage`, `translation.glossary.manage`, `translation.usage.read`; RULE-1..18 (F24), ADR-009.

---

## 7. KB machine translation draft and stale detection

```mermaid
sequenceDiagram
    autonumber
    participant A as Author
    participant KB as KB service
    participant TR as Translation job
    participant DB as Postgres
    participant C as Stale consumer
    A->>KB: Create translation for language fr
    KB->>TR: queue kb translation, mode machine
    TR->>TR: translate title, summary, body with glossary
    TR->>DB: new article in same translation group, machine_drafted true, status draft
    DB-->>A: kb_article.translation_linked
    A->>KB: review and publish
    Note over DB: Source article changes later
    DB-->>C: kb_article.published for source
    C->>DB: mark translations stale, kb_article.translation_stale
```

**What the user sees:** a French draft flagged "machine drafted" to review, and a stale marker on translations when the source changes.

**What the system does:** every article belongs to a translation group; translated articles follow the same publish gates; large articles over 100,000 chars use the chunked path.

**Touches:** tables `kb_translation_groups`, `kb_articles`; events `kb_article.translation_linked`, `kb_article.translation_stale`, `translation.completed`; permissions `kb.author`, `translation.use`; F13 and F24 section 5.
