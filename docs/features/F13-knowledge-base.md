# F13 Knowledge base (KB)

Status: draft (v2 conventions)
Phase: 2 per `04-phases.md` (catalog G11, catalogue rank P3; the earlier header "Phase: 3 ... Priority: P1" is superseded). Owner-confirmed long-term capability (owner brief of Stage 1, Dec 4 2026); the public KB site and customer-portal pages are deferred from the embedded first release (ANS N20), not cancelled.     Stream: S5 (service desk content) + U3 (customer shell)
Depends on: F01 identity/authz (`authz.Can`, `app.set_context`, `auth.resolve_kb_site`), F02 issues/comments (composer, `files`), F06 notifications/outbox, F07 rich text (ADR-007), F11 translation service (ADR-009), F26 sync engine (ADR-012), customers/tiers (05)     Blocks: customer new-ticket form (deflection panel), agent composer (insert in reply), F09 AI suggestions (consumes KB embeddings)

---

## 1. Summary and scope

The KB is the customer-content channel of Draqen (data-model/04 decision 17: documents are internal only, KB audiences per organisation/tier are the only customer-facing content sharing in v1). One KB per workspace with three audiences: `public` (anyone, no login, server-delivered edge-cached site), `customers` (logged-in customer members, optionally restricted to customer orgs and tiers), `internal` (agents only, runbooks).

**In scope (launch)**
- Authoring: shared rich-text editor, categories (depth <= 3), slug, tags, owner, review-due date, draft -> in review -> published, schedule, unpublish/archive, soft delete/restore, version history with diff and restore.
- Audiences per article and per category, `kb_audience_scopes` (customer org, tier) for the `customers` audience.
- Customer search (authenticated) and public search, popular/recent, category browse, helpful/not-helpful feedback with comment, view counts, no-result search log (gap analysis) with "create article from query".
- Ticket deflection: suggestions while the customer types a new ticket, "this solved it" = deflected, metrics.
- Agent insert-in-reply (link or excerpt) from the composer, internal articles searchable from the composer.
- Translation groups (article per language, fallback language, machine-translated draft via ADR-009 then human review, language switcher, stale-translation flag).
- Public site: pre-rendered HTML in S3 behind CloudFront, `<slug>.kb.<root>` and custom domain per workspace, SEO (title/description/OG/canonical/hreflang/JSON-LD), sitemap, robots, rate limits, invalidation on publish, branding. `draqen_public` read path, no-auth write endpoints (feedback, view beacon).
- Analytics (article stats, daily stats, deflection rate, gaps), review-due reminders, embeddings refresh (consumer only).

**Out of scope (v1)**: comments on KB articles (the polymorphic `comments.target_type=kb_article` exists but UI is not built), community forum, article ratings beyond helpful yes/no, per-article A/B tests, import of Zendesk/Confluence KB (importers F-import may call the API), collaborative editing of articles (articles are last-write-wins with `expected_version`, ADR-007; Documents get Yjs, KB does not), AI-written articles (F09 may call the API), portal for non-customer guests beyond public site.

**Launch scope vs later**: all of the above ships except custom-domain automation on CloudFront SaaS Manager can launch behind `kb_public` with manual DNS validation (section 8.9); on-prem container renderer ships in the same unit set (section 8.8).

Links: `ui/knowledge-docs.md` (KB part), ADR-007 (rich text), ADR-008 (authorization), ADR-009 (translation), ADR-011 (serverless), ADR-012 (sync/smoothness), `data-model/04-planning-views-content.md` section 14 (tables `kb_*`), `15-performance-budget.md`, `16-editions-and-plans.md`.

---

## 2. Dependencies

### 2.1 Consumed
| From | Interface | Assumption |
|---|---|---|
| F01 | `authz.Can(ctx, atom string, res authz.Resource) error` ; `authz.Principal{UserID, MemberType, CustomerID *uuid.UUID, TierID *uuid.UUID, Language string}` from `authz.FromContext(ctx)` | `CustomerID/TierID` are resolved by the authorizer from `workspace_members.customer_id` and `customers.tier_id`; nil for internal and unmapped stub customers |
| F01 | `auth.resolve_kb_site(host text) -> (workspace_id uuid, public_slug text, default_language text, enabled_languages text[], seo jsonb, content_version bigint)`; EXECUTE for `draqen_public` | returns zero rows when `kb_sites.is_public_enabled=false` or `domain_verified_at is null` for custom domains. **Request to 01/03**: also return `branding jsonb` (colours, logo `file_id`, product name; logo bytes are copied to the public bucket by the renderer, never served from private storage) |
| F01 | `auth.kb_record_event(ws uuid derived-from-article, ...)`, `auth.kb_record_feedback(...)` definer helpers (04 14.1) | this doc fixes their signatures in 8.6 (request to 01 to host them) |
| 06 | `outbox.Emit(ctx, tx, evt events.Event)`; `jobs.Enqueue(ctx, tx, jobs.Job)`; queues `events-publish`, `events-index`, `jobs-maintenance`, `jobs-translate`; tick jobs `tick-expiry`, `tick-daily` | event names exactly those in `catalogs/events.md` 3.11 + `addenda/04-events.md` + `addenda/F13-events.md` |
| 06 | `entitlements.Has(ctx, "kb"|"kb_public"|"translation") bool`; `usage.Add(ctx, "translation_chars", n)` | enforced server-side |
| 06 | `embeddings.Enqueue(ctx, entity "kb_article", id)`; `search.Index` upsert for `kb_article` (internal `search_index`/`mentions` entity type exists, 02 section 3.17) | consumer of `kb_article.published/updated/unpublished/deleted` |
| F11 translation | `translation.Service.TranslateDoc(ctx, TranslateDocReq) (TranslateDocRes, error)` where `TranslateDocReq{SourceLang, TargetLang string; Doc json.RawMessage /*ProseMirror*/; Strings map[string]string /*title, summary*/; Entity{Type string; ID uuid.UUID}; CustomerID *uuid.UUID}` and `TranslateDocRes{Doc json.RawMessage; Strings map[string]string; Chars int; CacheHit bool; Provider string}` | glossary applied by the service, code blocks/URLs/mentions untouched (ADR-009). Emits `translation.completed` itself |
| F07 rich text | `richtext.ToText(doc json.RawMessage) string`; `richtext.Validate(doc) error`; `richtext.ToHTML(doc json.RawMessage, o richtext.HTMLOptions) (string, error)` with `HTMLOptions{Profile: "kb_public"|"kb_customer", FileURL func(fileID uuid.UUID)(string, bool), LinkRewrite func(href string)(string, bool)}`; `richtext.Excerpt(doc, maxBlocks int) json.RawMessage`; `richtext.Diff(a, b json.RawMessage) []richtext.Change` | if F07 lacks `ToHTML/Excerpt/Diff`, unit KB-03 implements them in `internal/richtext/` (listed in work units) |
| 02 files | `files.Presign/Complete` with `purpose='kb'`; `files.CopyToPublic(ctx, fileID, key) error` (new helper, unit KB-17 adds it in `internal/files/public.go` if absent) | editor images use `purpose='kb'` |
| 02 comments | `comments.Create` returns `comment_id` (client then POSTs `/v1/kb/articles/{id}/insertions`) | no change to the comments API |
| 05 | `customers(id, tier_id)`, `customer_tiers(id)` | audience scopes validated by trigger |
| 01 | settings read `settings.Get(ctx, key) any` | keys `kb.*` from 03/04 |

### 2.2 Provided (Go, package `internal/kb`)
```go
package kb

// Visibility is the single place that builds the audience predicate (see 8.3).
type Viewer struct {
    UserID       uuid.UUID
    MemberType   string // internal|customer|guest
    CustomerID   *uuid.UUID
    TierID       *uuid.UUID
    CanReadInternal bool // kb.read.internal
    Languages    []string // preference order, already includes fallbacks
}

type Service interface {
    // Authoring
    CreateArticle(ctx context.Context, in CreateArticleInput) (Article, error)
    UpdateArticle(ctx context.Context, id uuid.UUID, in UpdateArticleInput) (Article, error) // expected_version required
    SubmitReview(ctx context.Context, id uuid.UUID, in SubmitReviewInput) (Article, error)
    Review(ctx context.Context, id uuid.UUID, in ReviewInput) (Article, error)
    Publish(ctx context.Context, id uuid.UUID, in PublishInput) (Article, error) // now or schedule
    Unpublish(ctx context.Context, id uuid.UUID) (Article, error)
    RestoreVersion(ctx context.Context, id uuid.UUID, versionNo int) (Article, error)
    // Reading (audience applied)
    Search(ctx context.Context, v Viewer, q SearchQuery) ([]SearchHit, error)
    Suggest(ctx context.Context, v Viewer, text string, sessionHash []byte) (Suggestions, error)
    ArticleForReader(ctx context.Context, v Viewer, idOrPath string) (ReaderArticle, error)
}

// Deflection hook used by the ticket-create handler (F02/F05).
type Deflection interface {
    MarkTicketCreated(ctx context.Context, tx pgx.Tx, deflectionID uuid.UUID, issueID uuid.UUID) error // no-op if id unknown/solved
}

// Used by the agent composer insert flow.
type Insertions interface {
    Record(ctx context.Context, in InsertionInput) error // idempotent on (comment_id, article_id)
}
```
REST: section 4 (`contract/kb.yaml`, `contract/kb-public.yaml`). Events: section 5. Public pages: section 8.7. Store entities (sync store, ADR-012): `kb_categories` (full tree, all audiences the viewer may see, tiny) and `kb_article_headers` (recent/favourite/opened only, LRU 200). Components exported to other features: `KbDeflectionPanel`, `KbPicker` (section 9).

---

## 3. Data

All tables are owned by `data-model/04-planning-views-content.md` section 14 and are **not redefined** here: `kb_sites` (14.2), `kb_categories` (14.3), `kb_translation_groups` (14.4), `kb_articles` (14.5), `kb_article_versions` (14.6), `kb_audience_scopes` (14.7), `kb_feedback` (14.8), `kb_search_log` (14.9), `kb_deflections` (14.10), `kb_article_stats_daily`, `kb_daily_stats` (14.11), `planning_events` (history, `entity_kind in ('kb_article','kb_category')`), plus `files` (02, purpose `kb`), `embeddings` (06), `customers`/`customer_tiers` (05). Public role/views/functions: 04 section 14.1 and migration 17.

### 3.1 Requests to other domains (new columns, tables, functions)
| # | Target (owner) | Request | Reason |
|---|---|---|---|
| R-1 | `kb_article_versions` (04) | `source_version_id uuid null` FK `kb_article_versions(id)` (the source article's published version a translation was derived from); `review_hash text null` (md5 of title+summary+body at approval; RULE-10); `reviewed_human bool not null default false` (true when a `kb.review` holder approved a machine-translated version) | stale-translation detection, machine translation publish gate |
| R-2 | `kb_categories` (04) | `path text not null` (materialised slug path, e.g. `billing/invoices`, unique per `(workspace_id, language)` where `deleted_at is null`), `depth smallint not null default 1 check (depth between 1 and 3)`; maintained by the service in the same tx as slug/parent changes (descendants rewritten) | public URLs, breadcrumbs without recursive queries |
| R-3 | new table `kb_slug_redirects` (04) | `workspace_id, language text, old_path text, target_type text check in ('article','category'), target_id uuid, created_at`; PK `(workspace_id, language, old_path)`; RLS standard; `draqen_public` gets view `kb_public_redirects` (only rows whose target is public+published) | SEO: slug/category/path changes keep old URLs alive with 301 |
| R-4 | new UNLOGGED table `kb_event_buffer` (04) | `id bigserial pk, workspace_id uuid, article_id uuid, kind text check in ('view','helpful_yes','helpful_no','search_click','deflected','inserted','helpful_yes_undo','helpful_no_undo'), channel text check in ('public','customer','agent'), language text, session_hash bytea null, created_at timestamptz default now()`; index `(created_at)`; retention 2 days (drain job deletes); no RLS read for tenants (only `draqen_system` drain and the definer helpers write) | batched stats upserts every 60 s without in-process memory (Lambda) |
| R-5 | `kb_sites` (04) | `domain_txt_token text null` (random token the admin puts in `_draqen-kb.<domain>` TXT), `domain_check_at timestamptz null`, `domain_status text not null default 'none' check in ('none','pending','verified','failed')`, `renderer_state jsonb not null default '{}'` (`{"v":1,"last_full_render_at":..., "last_error":null}`) | verification UX, renderer diagnostics |
| R-6 | `auth.resolve_kb_site` (01) | add `branding jsonb` to the result (see 2.1) | public theme |
| R-7 | `auth.kb_record_event`/`kb_record_feedback`, `kb_public_search`, `kb_public_record_event`, `kb_public_record_feedback`, `kb_public_redirect(ws, lang, path)` (01/04) | fixed signatures in 8.6; `kb_public_record_event(events jsonb)` takes a batch (max 50 items) | one round trip per beacon batch |
| R-8 | settings registry (03) | `kb.require_review`, `kb.insert_excerpt_max_blocks`, `kb.deflection_enabled`, `kb.search_log_enabled` (see addendum F13-events registry table) | behaviour toggles |
| R-9 | `kb_articles` (04) | partial index `(workspace_id, review_due_at) where status='published' and deleted_at is null` (04 has the owner variant; the scan needs workspace-wide) and trigram GIN already planned on `title` must use `gin_trgm_ops` on `lower(title)` | review-due scan, short-query search |

Note (Dec 17 2026, owner answer, Option A, board item 55, D17-2, B78-KBPATH1): for R-2 the category path is unique per `(workspace_id, language)` among live rows. When a create, rename or move yields a path that is already taken, the writer (the category service, KB-05) appends a numeric suffix (`-2`, `-3`) to the new path in the same transaction as the slug/parent change; there is no manual cleanup and no refusal. A rename or move of a live category also writes `kb_slug_redirects` rows (`target_type='category'`, RULE-13) in the same transaction, including the rewritten descendants. The unique index is the safety net, not the mechanism. The redirect target path carries no `/{lang}/` prefix; the caller builds it (board item 56, D17-3, B79-KBREDIR1).

Note (Dec 18 2026, owner answer, Option A, D18-1, B83-KBPATHREUSE1; from the independent review of api #233): a live path always wins. Creating, renaming or moving a category onto a path deletes any `kb_slug_redirects` row from that exact path in the same transaction, because the old redirect would never be reached (a live path resolves first, RULE-13 answers on a miss only). Accepted consequence: old links to the former category land on the new one.

Note (Dec 19 2026, owner answer, Option A, D19-2, B85-SLUGSCRIPT1; new question from Alan's report on api #233): for KB article titles in non-Latin scripts the generated slug keeps the native script. Unicode letters and digits are kept, spaces become hyphens, other characters are dropped; the slug is URL-encoded on the wire. Comparisons for uniqueness and redirects use NFC-normalised text. This replaces 'transliteration for non-Latin scripts' in RULE-1 and widens the `[a-z0-9-]` slug patterns for generated article slugs. State of the code (api main, `internal/kb/service_slug.go`): `Slugify` lowercases, applies NFKD, folds a few Latin letters, drops every non-Latin letter and returns `untitled` when nothing is left; the cap is `MaxSlugLen` checked as a byte length (`len(s)`), the contract says 80 for articles and 60 for categories, and no 255 limit exists in the docs. Note for the KB-06 article service: a native-script slug is longer on the wire than stored (one CJK or Cyrillic or Arabic letter is 2 or 3 UTF-8 bytes and 6 or 9 characters once URL-encoded), and the suffix rule (`-2`, `-3`, cut on a hyphen boundary to stay within the cap) must say whether the cap counts characters, stored bytes or encoded length. The owner did not decide a limit; Alan proposes it in the KB-06 PR, and the suffix cut must never split a character or leave a non-NFC string. Michael confirms.

### 3.2 Indexes relied on (from 04 14.5) and when
`(workspace_id, language, audience, category_id, published_at desc, id desc) where status='published' and deleted_at is null` = customer/public category lists and "recent"; GIN `search` = FTS; trigram on `lower(title)` = short queries/typeahead; `(workspace_id, status, updated_at desc, id desc) where deleted_at is null` = authoring queue; `(workspace_id, scheduled_publish_at) where scheduled_publish_at is not null and status<>'published'` = scheduler (**note**: scheduling a *new draft of an already published article* needs the same scan: R-10 below).

R-10 (04): change that partial index predicate to `where scheduled_publish_at is not null` (drop `and status<>'published'`), because a published article can have a scheduled newer draft.

### 3.3 Migration ordering
After 04 migrations 16-17 (`kb/080_kb_core.sql`, `kb/081_kb_public_path.sql`) and 05 `customer_tiers`: `kb/082_kb_f13_additions.sql` (R-1..R-5, R-9, R-10, indexes), `kb/083_kb_event_buffer.sql`, `kb/084_kb_public_functions.sql` (R-7 functions, `kb_public_redirects` view), `kb/085_kb_slug_redirects.sql`. Expand-only; no backfill except `kb_categories.path/depth` (empty tables at launch).

---

## 4. API contract

Conventions: `12-api-conventions.md` (REST, keyset pagination `first/after`, `expected_version`, `Idempotency-Key`, problem+json). Customer/guest/internal callers share the read endpoints; the audience predicate (8.3) is applied server-side and cannot be disabled. Rate-limit cost: reads 1 per returned object (max 50 per page by default here), `GET /kb/search` and `/kb/suggest` fixed cost 5, writes 5, translate 50.

Notes on codes: `entitlement_required` (402) with `feature` = `kb`, `kb_public`, or `translation`; `gate_failed` (422) is returned by publish when a publish gate fails, with `extensions.gate.gate_type` in `kb.audience_exceeds_category | kb.empty_body | kb.machine_translation_unreviewed | kb.review_required | kb.category_required_for_public | kb.slug_conflict` and `gate.missing[]` listing field names; `conflict` (409) for `expected_version`, slug uniqueness (`code: slug_taken` in `extensions`).

**Category error codes as built (api #233, F13:KB-05; confirmed by Michael Dec 19 2026 as his call, not the owner's):** `kb.category_limit` (422, key `kb.error.category_limit`) when a language already holds 500 live categories (RULE-16); `kb.audience_exceeds_category` (422, key `kb.error.audience_exceeds_category`) when narrowing a category audience below the audience of a live published article (RULE-4). `kb.category_unavailable` (422, key `kb.error.category_unavailable`, api #237, F13:KB-06) when an article is created, updated or restored into a category that is missing, deleted or archived (Michael's call, Dec 20 2026). Path collisions are never an error for the writer: it appends `-2`, `-3` in the same transaction (owner decision B78-KBPATH1); `kb.error.slug_taken` is returned only when the bound of 1000 suffixes is exhausted or an article of the parent already uses the slug (RULE-14).

```yaml
# contract/kb.yaml
openapi: 3.1.0
info: {title: Draqen KB API, version: 1.0.0}
servers: [{url: /v1}]
security: [{bearer: []}]
tags: [{name: kb-articles}, {name: kb-categories}, {name: kb-read}, {name: kb-feedback}, {name: kb-site}]
paths:
  /kb/articles:
    get:
      tags: [kb-articles]
      operationId: listKbArticles
      summary: Authoring list (all statuses the caller may see). Readers use /kb/search or /kb/home.
      x-permission: kb.author | kb.review | kb.publish (any)
      x-entitlement: kb
      x-rate-limit-cost: 1 per object
      parameters:
        - {$ref: '#/components/parameters/first'}
        - {$ref: '#/components/parameters/after'}
        - {name: order_by, in: query, schema: {type: string, enum: [updated_at, published_at, title, view_count, helpful_no, review_due_at], default: updated_at}}
        - {name: status, in: query, schema: {type: array, items: {type: string, enum: [draft, in_review, published, archived]}}, style: form, explode: false}
        - {name: draft_state, in: query, description: state of the working draft, schema: {type: string, enum: [none, draft, in_review, approved, changes_requested]}}
        - {name: audience, in: query, schema: {type: string, enum: [public, customers, internal]}}
        - {name: category_id, in: query, schema: {type: string, format: uuid}}
        - {name: language, in: query, schema: {type: string}}
        - {name: owner_id, in: query, schema: {type: string, format: uuid}}
        - {name: tag, in: query, schema: {type: string}}
        - {name: review_due, in: query, schema: {type: string, enum: [overdue, next_30d]}}
        - {name: translation_group_id, in: query, schema: {type: string, format: uuid}}
        - {name: needs_translation_to, in: query, description: articles with no sibling in this language, schema: {type: string}}
        - {name: stale_translation, in: query, schema: {type: boolean}}
        - {name: q, in: query, description: title/slug contains (authoring list only), schema: {type: string, maxLength: 100}}
        - {name: include_deleted, in: query, schema: {type: boolean, default: false}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleList'}}}}
        '401': {$ref: '#/components/responses/Problem'}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
    post:
      tags: [kb-articles]
      operationId: createKbArticle
      x-permission: kb.author
      x-entitlement: kb
      x-idempotent: true
      x-rate-limit-cost: 5
      parameters: [{$ref: '#/components/parameters/idempotencyKey'}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleCreate'}}}
      responses:
        '201': {description: Created (status draft), content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '400': {$ref: '#/components/responses/Problem'}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}:
    parameters: [{$ref: '#/components/parameters/id'}]
    get:
      tags: [kb-articles, kb-read]
      operationId: getKbArticle
      summary: Reader gets published content under audience rules; authors may request view=draft.
      x-permission: kb.read (published) | kb.read.internal (internal audience) | kb.author/kb.review (draft)
      x-entitlement: kb
      x-rate-limit-cost: 1
      parameters:
        - {name: view, in: query, schema: {type: string, enum: [published, draft], default: published}}
        - {name: format, in: query, schema: {type: string, enum: [json, markdown, html]}, description: "html only for audience public/customers articles, sanitised profile kb_customer"}
        - {name: language, in: query, schema: {type: string}, description: "resolve sibling translation with fallback; response `resolved_language` says what was served"}
      responses:
        '200':
          description: OK
          headers: {ETag: {schema: {type: string}}}
          content: {application/json: {schema: {$ref: '#/components/schemas/KbArticle'}}}
        '304': {description: Not modified}
        '404': {$ref: '#/components/responses/Problem'}
    patch:
      tags: [kb-articles]
      operationId: updateKbArticle
      summary: Edit working draft content and/or metadata. Draft autosave target.
      x-permission: kb.author (content, title, tags, owner, slug, category); kb.publish (audience, audience_scopes on a published article); kb.category.manage not needed
      x-entitlement: kb
      x-rate-limit-cost: 5
      parameters: [{$ref: '#/components/parameters/idempotencyKey'}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleUpdate'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '400': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {description: version conflict or slug_taken; body has current object, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
        '422': {$ref: '#/components/responses/Problem'}
    delete:
      tags: [kb-articles]
      operationId: deleteKbArticle
      summary: Soft delete (90 days). Unpublishes immediately.
      x-permission: kb.delete
      x-entitlement: kb
      x-rate-limit-cost: 5
      parameters: [{$ref: '#/components/parameters/expectedVersionQuery'}]
      responses:
        '200': {description: Deleted, content: {application/json: {schema: {$ref: '#/components/schemas/Success'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}/restore:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-articles]
      operationId: restoreKbArticle
      x-permission: kb.delete
      x-entitlement: kb
      requestBody: {content: {application/json: {schema: {type: object, properties: {slug: {type: string}}}}}}
      responses:
        '200': {description: Restored as draft or archived, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {description: slug_taken; send a new slug, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /kb/articles/{id}/submit-review:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-articles]
      operationId: submitKbArticleForReview
      x-permission: kb.author
      x-entitlement: kb
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [expected_version], properties: {expected_version: {type: integer}, reviewer_id: {type: [string, 'null'], format: uuid}, note: {type: string, maxLength: 1000}}}}}
      responses:
        '200': {description: Draft is now in_review, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}/review:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-articles]
      operationId: reviewKbArticle
      x-permission: kb.review
      x-entitlement: kb
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [decision, expected_version], properties: {decision: {type: string, enum: [approve, request_changes]}, comment: {type: string, maxLength: 2000}, expected_version: {type: integer}}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '403': {description: reviewer is the draft author (four-eyes), content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}/publish:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-articles]
      operationId: publishKbArticle
      summary: Publish the working draft now, or schedule with publish_at.
      x-permission: kb.publish
      x-entitlement: kb (+ kb_public when audience=public)
      x-rate-limit-cost: 10
      x-idempotent: true
      parameters: [{$ref: '#/components/parameters/idempotencyKey'}]
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [expected_version], properties: {expected_version: {type: integer}, publish_at: {type: [string, 'null'], format: date-time, description: "null/absent = now; future = schedule (max 365 days)"}, change_note: {type: string, maxLength: 500}}}}}
      responses:
        '200': {description: Published or scheduled, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '403': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {description: gate_failed, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /kb/articles/{id}/schedule:
    parameters: [{$ref: '#/components/parameters/id'}]
    delete:
      tags: [kb-articles]
      operationId: cancelKbSchedule
      x-permission: kb.publish
      x-entitlement: kb
      responses:
        '200': {description: Schedule cleared, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}/unpublish:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-articles]
      operationId: unpublishKbArticle
      x-permission: kb.publish
      x-entitlement: kb
      requestBody: {content: {application/json: {schema: {type: object, properties: {expected_version: {type: integer}}}}}}
      responses:
        '200': {description: Back to draft state (head content cleared from readers), content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}/archive:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-articles]
      operationId: archiveKbArticle
      x-permission: kb.publish
      x-entitlement: kb
      requestBody: {content: {application/json: {schema: {type: object, properties: {expected_version: {type: integer}}}}}}
      responses:
        '200': {description: Archived (status archived, not served), content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}/mark-reviewed:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-articles]
      operationId: markKbArticleReviewed
      summary: Owner confirms content is still correct; review_due_at = now + kb.review_due_days.
      x-permission: kb.author
      x-entitlement: kb
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
  /kb/articles/{id}/versions:
    parameters: [{$ref: '#/components/parameters/id'}]
    get:
      tags: [kb-articles]
      operationId: listKbVersions
      x-permission: kb.author | kb.review
      x-entitlement: kb
      parameters: [{$ref: '#/components/parameters/first'}, {$ref: '#/components/parameters/after'}]
      responses:
        '200': {description: Newest first, content: {application/json: {schema: {$ref: '#/components/schemas/KbVersionList'}}}}
  /kb/articles/{id}/versions/{version_no}:
    parameters: [{$ref: '#/components/parameters/id'}, {name: version_no, in: path, required: true, schema: {type: integer, minimum: 1}}]
    get:
      tags: [kb-articles]
      operationId: getKbVersion
      x-permission: kb.author | kb.review
      x-entitlement: kb
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbVersion'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}/versions/{version_no}/restore:
    parameters: [{$ref: '#/components/parameters/id'}, {name: version_no, in: path, required: true, schema: {type: integer, minimum: 1}}]
    post:
      tags: [kb-articles]
      operationId: restoreKbVersion
      summary: Copies the version into a new working draft (never publishes).
      x-permission: kb.author
      x-entitlement: kb
      requestBody: {content: {application/json: {schema: {type: object, properties: {expected_version: {type: integer}}}}}}
      responses:
        '200': {description: New draft, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}/versions/diff:
    parameters: [{$ref: '#/components/parameters/id'}]
    get:
      tags: [kb-articles]
      operationId: diffKbVersions
      x-permission: kb.author | kb.review
      x-entitlement: kb
      parameters:
        - {name: from, in: query, required: true, schema: {type: integer}}
        - {name: to, in: query, required: true, schema: {type: integer}}
      responses:
        '200': {description: Block-level diff, content: {application/json: {schema: {$ref: '#/components/schemas/KbDiff'}}}}
  /kb/articles/{id}/audience-scopes:
    parameters: [{$ref: '#/components/parameters/id'}]
    put:
      tags: [kb-articles]
      operationId: setKbArticleScopes
      summary: Replace the customer/tier restriction (only when audience=customers; empty = all customers).
      x-permission: kb.publish
      x-entitlement: kb
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/KbScopesPut'}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /kb/articles/{id}/translations:
    parameters: [{$ref: '#/components/parameters/id'}]
    get:
      tags: [kb-articles]
      operationId: listKbTranslations
      x-permission: kb.read (published siblings) | kb.author (all)
      x-entitlement: kb
      responses:
        '200': {description: Siblings in the group, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/KbTranslationRef'}}}}}}}
    post:
      tags: [kb-articles]
      operationId: createKbTranslation
      summary: Create a sibling article in another language (blank, copy, or machine draft).
      x-permission: kb.author
      x-entitlement: kb + translation
      x-rate-limit-cost: 50
      parameters: [{$ref: '#/components/parameters/idempotencyKey'}]
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [language, mode], properties: {language: {type: string}, mode: {type: string, enum: [blank, copy, machine]}, slug: {type: string}}}}}
      responses:
        '201': {description: Created draft (machine drafts have is_machine_translated_draft=true), content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleWrite'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '409': {description: language already exists in group, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
        '429': {description: translation budget (code cost_exceeded) or ratelimited, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /kb/articles/{id}/stats:
    parameters: [{$ref: '#/components/parameters/id'}]
    get:
      tags: [kb-articles]
      operationId: getKbArticleStats
      x-permission: kb.feedback.read
      x-entitlement: kb
      parameters:
        - {name: from, in: query, schema: {type: string, format: date}}
        - {name: to, in: query, schema: {type: string, format: date}}
        - {name: channel, in: query, schema: {type: string, enum: [public, customer, agent]}}
      responses:
        '200': {description: Daily rows plus totals, content: {application/json: {schema: {$ref: '#/components/schemas/KbArticleStats'}}}}
  /kb/articles/{id}/insert:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-read]
      operationId: prepareKbInsert
      summary: Content to insert into a reply (no side effects).
      x-permission: kb.read (+ kb.read.internal for internal articles)
      x-entitlement: kb
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [mode, comment_visibility], properties: {mode: {type: string, enum: [link, excerpt]}, comment_visibility: {type: string, enum: [internal, external]}, language: {type: string}, heading_anchor: {type: string, description: "optional: excerpt starts at this heading id"}}}}}
      responses:
        '200': {description: Fragment, content: {application/json: {schema: {type: object, required: [title, url, doc], properties: {title: {type: string}, url: {type: string}, doc: {type: object, description: ProseMirror fragment (link mark or excerpt blocks + source link)}}}}}}
        '422': {description: "internal article into external reply (code kb.insert_internal_in_external)", content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /kb/articles/{id}/insertions:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-read]
      operationId: recordKbInsertion
      summary: Call after the comment is saved; idempotent on (comment_id, article id).
      x-permission: kb.read
      x-entitlement: kb
      x-idempotent: true
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [comment_id, issue_id, mode], properties: {comment_id: {type: string, format: uuid}, issue_id: {type: string, format: uuid}, mode: {type: string, enum: [link, excerpt]}}}}}
      responses:
        '200': {description: Recorded, content: {application/json: {schema: {$ref: '#/components/schemas/Success'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /kb/categories:
    get:
      tags: [kb-categories]
      operationId: listKbCategories
      summary: Whole category tree the viewer may see (small; not paginated, max 500).
      x-permission: kb.read
      x-entitlement: kb
      parameters:
        - {name: language, in: query, schema: {type: string}}
        - {name: audience, in: query, schema: {type: string, enum: [public, customers, internal]}}
        - {name: include_empty, in: query, schema: {type: boolean, default: true}}
      responses:
        '200': {description: Flat list sorted by sort_key with parent_id, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: '#/components/schemas/KbCategory'}}}}}}}
    post:
      tags: [kb-categories]
      operationId: createKbCategory
      x-permission: kb.category.manage
      x-entitlement: kb
      parameters: [{$ref: '#/components/parameters/idempotencyKey'}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/KbCategoryCreate'}}}}
      responses:
        '201': {description: Created, content: {application/json: {schema: {$ref: '#/components/schemas/KbCategory'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
  /kb/categories/{id}:
    parameters: [{$ref: '#/components/parameters/id'}]
    patch:
      tags: [kb-categories]
      operationId: updateKbCategory
      x-permission: kb.category.manage
      x-entitlement: kb
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/KbCategoryUpdate'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbCategory'}}}}
        '409': {$ref: '#/components/responses/Problem'}
        '422': {description: audience narrower than published children without move, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
    delete:
      tags: [kb-categories]
      operationId: deleteKbCategory
      summary: Only empty categories; otherwise move_articles_to is required.
      x-permission: kb.category.manage
      x-entitlement: kb
      parameters:
        - {name: move_articles_to, in: query, schema: {type: string, format: uuid}}
        - {$ref: '#/components/parameters/expectedVersionQuery'}
      responses:
        '200': {description: Deleted, content: {application/json: {schema: {$ref: '#/components/schemas/Success'}}}}
        '409': {$ref: '#/components/responses/Problem'}
  /kb/categories/{id}/move:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-categories]
      operationId: moveKbCategory
      summary: Reparent and/or reorder (fractional sort_key computed server-side).
      x-permission: kb.category.manage
      x-entitlement: kb
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, properties: {parent_id: {type: [string, 'null'], format: uuid}, before_id: {type: [string, 'null'], format: uuid}, after_id: {type: [string, 'null'], format: uuid}, expected_version: {type: integer}}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbCategory'}}}}
        '422': {description: depth > 3 or cycle, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /kb/categories/{id}/audience-scopes:
    parameters: [{$ref: '#/components/parameters/id'}]
    put:
      tags: [kb-categories]
      operationId: setKbCategoryScopes
      x-permission: kb.category.manage
      x-entitlement: kb
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/KbScopesPut'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbCategory'}}}}
  /kb/home:
    get:
      tags: [kb-read]
      operationId: getKbHome
      summary: Customer/agent KB landing data (cached 5 min per audience class).
      x-permission: kb.read
      x-entitlement: kb
      parameters: [{name: language, in: query, schema: {type: string}}]
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [popular, recent, categories], properties: {popular: {type: array, items: {$ref: '#/components/schemas/KbArticleSummary'}}, recent: {type: array, items: {$ref: '#/components/schemas/KbArticleSummary'}}, categories: {type: array, items: {$ref: '#/components/schemas/KbCategory'}}}}}}}
  /kb/resolve:
    get:
      tags: [kb-read]
      operationId: resolveKbPath
      summary: Resolve /{lang}/{category path}/{slug} to an article or category (customer routes, redirects honoured).
      x-permission: kb.read
      x-entitlement: kb
      parameters:
        - {name: language, in: query, required: true, schema: {type: string}}
        - {name: path, in: query, required: true, schema: {type: string, maxLength: 300}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [type], properties: {type: {type: string, enum: [article, category]}, id: {type: string, format: uuid}, redirect_to: {type: [string, 'null']}}}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /kb/search:
    get:
      tags: [kb-read]
      operationId: searchKb
      summary: FTS with language awareness; same endpoint for customers and the agent composer.
      x-permission: kb.read (internal audience results need kb.read.internal)
      x-entitlement: kb
      x-rate-limit-cost: 5
      parameters:
        - {name: q, in: query, required: true, schema: {type: string, minLength: 1, maxLength: 200}}
        - {name: language, in: query, schema: {type: string}}
        - {name: category_id, in: query, schema: {type: string, format: uuid}}
        - {name: include_internal, in: query, description: only honoured with kb.read.internal, schema: {type: boolean, default: false}}
        - {name: channel, in: query, schema: {type: string, enum: [customer, agent]}, description: logging label; server derives from member_type, ignored otherwise}
        - {name: limit, in: query, schema: {type: integer, minimum: 1, maximum: 20, default: 10}}
      responses:
        '200': {description: Ranked hits (no cursor; top N), content: {application/json: {schema: {type: object, required: [hits, query_id], properties: {query_id: {type: string, format: uuid}, hits: {type: array, items: {$ref: '#/components/schemas/KbSearchHit'}}}}}}}
        '429': {$ref: '#/components/responses/Problem'}
  /kb/search/{query_id}/click:
    parameters: [{name: query_id, in: path, required: true, schema: {type: string, format: uuid}}]
    post:
      tags: [kb-read]
      operationId: recordKbSearchClick
      x-permission: kb.read
      x-entitlement: kb
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [article_id], properties: {article_id: {type: string, format: uuid}}}}}}
      responses:
        '204': {description: Recorded}
  /kb/suggest:
    get:
      tags: [kb-read]
      operationId: suggestKb
      summary: Deflection suggestions while a customer drafts a ticket.
      x-permission: kb.read
      x-entitlement: kb
      x-rate-limit-cost: 5
      parameters:
        - {name: text, in: query, required: true, schema: {type: string, minLength: 3, maxLength: 400}}
        - {name: language, in: query, schema: {type: string}}
        - {name: deflection_id, in: query, description: reuse an open deflection session, schema: {type: string, format: uuid}}
      responses:
        '200': {description: Up to 5 suggestions; empty list when setting kb.deflection_enabled is false, content: {application/json: {schema: {type: object, required: [deflection_id, suggestions], properties: {deflection_id: {type: [string, 'null'], format: uuid}, suggestions: {type: array, items: {$ref: '#/components/schemas/KbSearchHit'}}}}}}}
  /kb/deflections/{id}/outcome:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-read]
      operationId: setKbDeflectionOutcome
      x-permission: kb.feedback.create
      x-entitlement: kb
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [outcome], properties: {outcome: {type: string, enum: [solved, abandoned]}, article_id: {type: string, format: uuid}}}}}}
      responses:
        '200': {description: Recorded, content: {application/json: {schema: {$ref: '#/components/schemas/Success'}}}}
        '404': {$ref: '#/components/responses/Problem'}
        '409': {description: outcome already final, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
  /kb/feedback:
    get:
      tags: [kb-feedback]
      operationId: listKbFeedback
      x-permission: kb.feedback.read
      x-entitlement: kb
      parameters:
        - {$ref: '#/components/parameters/first'}
        - {$ref: '#/components/parameters/after'}
        - {name: article_id, in: query, schema: {type: string, format: uuid}}
        - {name: helpful, in: query, schema: {type: boolean}}
        - {name: handled, in: query, schema: {type: boolean}}
        - {name: has_comment, in: query, schema: {type: boolean}}
        - {name: channel, in: query, schema: {type: string, enum: [public, customer, agent]}}
      responses:
        '200': {description: Newest first, content: {application/json: {schema: {$ref: '#/components/schemas/KbFeedbackList'}}}}
    post:
      tags: [kb-feedback]
      operationId: createKbFeedback
      summary: Helpful / not helpful (one vote per viewer per article per day; a second vote the same day replaces the first).
      x-permission: kb.feedback.create
      x-entitlement: kb
      x-idempotent: true
      parameters: [{$ref: '#/components/parameters/idempotencyKey'}]
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [article_id, helpful], properties: {article_id: {type: string, format: uuid}, helpful: {type: boolean}, comment: {type: [string, 'null'], maxLength: 1000}}}}}
      responses:
        '200': {description: Recorded (also on replace), content: {application/json: {schema: {$ref: '#/components/schemas/Success'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /kb/feedback/{id}/handled:
    parameters: [{$ref: '#/components/parameters/id'}]
    post:
      tags: [kb-feedback]
      operationId: markKbFeedbackHandled
      x-permission: kb.feedback.read
      x-entitlement: kb
      requestBody: {content: {application/json: {schema: {type: object, properties: {handled: {type: boolean, default: true}}}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/Success'}}}}
  /kb/search-log/gaps:
    get:
      tags: [kb-feedback]
      operationId: listKbSearchGaps
      summary: Grouped no-result searches (gap analysis).
      x-permission: kb.feedback.read
      x-entitlement: kb
      parameters:
        - {$ref: '#/components/parameters/first'}
        - {$ref: '#/components/parameters/after'}
        - {name: from, in: query, schema: {type: string, format: date}}
        - {name: to, in: query, schema: {type: string, format: date}}
        - {name: channel, in: query, schema: {type: string, enum: [public, customer, agent, deflection]}}
        - {name: language, in: query, schema: {type: string}}
      responses:
        '200': {description: Ordered by count desc, content: {application/json: {schema: {$ref: '#/components/schemas/KbGapList'}}}}
  /kb/analytics/overview:
    get:
      tags: [kb-feedback]
      operationId: getKbAnalyticsOverview
      x-permission: kb.feedback.read
      x-entitlement: kb
      parameters:
        - {name: from, in: query, schema: {type: string, format: date}}
        - {name: to, in: query, schema: {type: string, format: date}}
        - {name: language, in: query, schema: {type: string}}
      responses:
        '200': {description: kb_daily_stats rows + top articles + deflection_rate, content: {application/json: {schema: {$ref: '#/components/schemas/KbOverview'}}}}
  /kb/public-site:
    get:
      tags: [kb-site]
      operationId: getKbPublicSite
      x-permission: kb.public_site.manage
      x-entitlement: kb_public
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbSite'}}}}
    put:
      tags: [kb-site]
      operationId: updateKbPublicSite
      x-permission: kb.public_site.manage
      x-entitlement: kb_public
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/KbSiteUpdate'}}}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {$ref: '#/components/schemas/KbSite'}}}}
        '402': {$ref: '#/components/responses/Problem'}
        '409': {description: version conflict or public_slug/custom_domain taken, content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /kb/public-site/verify-domain:
    post:
      tags: [kb-site]
      operationId: verifyKbDomain
      summary: DNS TXT + CNAME check; sets domain_verified_at on success.
      x-permission: kb.public_site.manage
      x-entitlement: kb_public
      responses:
        '200': {description: Result, content: {application/json: {schema: {type: object, required: [status], properties: {status: {type: string, enum: [pending, verified, failed]}, txt_ok: {type: boolean}, cname_ok: {type: boolean}, detail: {type: string}}}}}}
        '429': {$ref: '#/components/responses/Problem'}
  /kb/public-site/republish:
    post:
      tags: [kb-site]
      operationId: republishKbSite
      summary: Force a full re-render + invalidation (admin tool, max 1 per 5 min).
      x-permission: kb.public_site.manage
      x-entitlement: kb_public
      responses:
        '202': {description: Job queued, content: {application/json: {schema: {type: object, properties: {job_id: {type: string, format: uuid}}}}}}
        '429': {$ref: '#/components/responses/Problem'}
components:
  securitySchemes:
    bearer: {type: http, scheme: bearer}
  parameters:
    id: {name: id, in: path, required: true, schema: {type: string, format: uuid}}
    first: {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
    after: {name: after, in: query, schema: {type: string}}
    idempotencyKey: {name: Idempotency-Key, in: header, schema: {type: string, maxLength: 80}}
    expectedVersionQuery: {name: expected_version, in: query, schema: {type: integer}}
  responses:
    Problem:
      description: Error (application/problem+json); codes unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required
      content: {application/problem+json: {schema: {$ref: '#/components/schemas/Problem'}}}
  schemas:
    Problem:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object, properties: {path: {type: string}, message: {type: string}, code: {type: string}}}}
        extensions: {type: object, additionalProperties: true}
    Success:
      type: object
      required: [success]
      properties: {success: {type: boolean}, last_sync_id: {type: integer}}
    PageInfo:
      type: object
      required: [has_next_page, has_previous_page]
      properties: {has_next_page: {type: boolean}, has_previous_page: {type: boolean}, start_cursor: {type: [string, 'null']}, end_cursor: {type: [string, 'null']}}
    RichText:
      type: object
      required: [json, text]
      properties: {json: {type: object}, text: {type: string}, markdown: {type: string}}
    KbScope:
      type: object
      required: [scope_type, scope_id]
      properties: {scope_type: {type: string, enum: [customer, tier]}, scope_id: {type: string, format: uuid}, label: {type: string, description: read-only display name}}
    KbScopesPut:
      type: object
      required: [scopes]
      properties: {scopes: {type: array, maxItems: 100, items: {$ref: '#/components/schemas/KbScope'}}, expected_version: {type: integer}}
    KbArticleSummary:
      type: object
      required: [id, title, slug, language, audience, status, category_id, path]
      properties:
        id: {type: string, format: uuid}
        title: {type: string}
        summary: {type: [string, 'null']}
        slug: {type: string}
        path: {type: string, description: "/{language}/{category path}/{slug}"}
        language: {type: string}
        audience: {type: string, enum: [public, customers, internal]}
        status: {type: string, enum: [draft, in_review, published, archived]}
        category_id: {type: [string, 'null'], format: uuid}
        tags: {type: array, items: {type: string}}
        published_at: {type: [string, 'null'], format: date-time}
        updated_at: {type: string, format: date-time}
        view_count: {type: integer}
        helpful_yes: {type: integer}
        helpful_no: {type: integer}
    KbArticle:
      allOf:
        - {$ref: '#/components/schemas/KbArticleSummary'}
        - type: object
          properties:
            body: {$ref: '#/components/schemas/RichText'}
            html: {type: string, description: only when format=html}
            resolved_language: {type: string}
            translations: {type: array, items: {$ref: '#/components/schemas/KbTranslationRef'}}
            owner_id: {type: [string, 'null'], format: uuid}
            review_due_at: {type: [string, 'null'], format: date-time}
            scheduled_publish_at: {type: [string, 'null'], format: date-time}
            audience_scopes: {type: array, items: {$ref: '#/components/schemas/KbScope'}}
            translation_group_id: {type: string, format: uuid}
            is_machine_translated_draft: {type: boolean}
            draft: {$ref: '#/components/schemas/KbDraft'}
            version: {type: integer, description: row version for expected_version}
            etag: {type: string}
            permissions: {type: object, properties: {can_edit: {type: boolean}, can_publish: {type: boolean}, can_review: {type: boolean}, can_delete: {type: boolean}}}
    KbDraft:
      type: [object, 'null']
      properties:
        version_id: {type: string, format: uuid}
        version_no: {type: integer}
        state: {type: string, enum: [draft, in_review, published, superseded]}
        review_state: {type: [string, 'null'], enum: [requested, approved, changes_requested, null]}
        review_comment: {type: [string, 'null']}
        reviewer_id: {type: [string, 'null'], format: uuid}
        author_id: {type: [string, 'null'], format: uuid}
        title: {type: string}
        summary: {type: [string, 'null']}
        body: {$ref: '#/components/schemas/RichText'}
        machine_translated: {type: boolean}
        reviewed_human: {type: boolean}
        stale_source: {type: boolean}
        updated_at: {type: string, format: date-time}
    KbArticleWrite:
      type: object
      required: [success, article]
      properties: {success: {type: boolean}, article: {$ref: '#/components/schemas/KbArticle'}, last_sync_id: {type: integer}}
    KbArticleList:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/KbArticleSummary'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    KbArticleCreate:
      type: object
      required: [title]
      properties:
        title: {type: string, minLength: 1, maxLength: 200}
        summary: {type: string, maxLength: 300}
        body_json: {type: object}
        language: {type: string, description: default kb.default_language}
        category_id: {type: [string, 'null'], format: uuid}
        audience: {type: string, enum: [public, customers, internal], default: internal}
        # Dec 19 2026 (B85-SLUGSCRIPT1): the slug pattern widens to Unicode letters and digits; the ASCII pattern stays in this contract until the KB handler/contract unit changes it (contract follow-up for lane D, uncounted, derived).
        slug: {type: string, pattern: '^[a-z0-9]+(-[a-z0-9]+)*$', maxLength: 80}
        tags: {type: array, maxItems: 20, items: {type: string, maxLength: 40}}
        owner_id: {type: [string, 'null'], format: uuid}
        translation_group_id: {type: string, format: uuid, description: join an existing group (use /translations instead normally)}
    KbArticleUpdate:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        title: {type: string, minLength: 1, maxLength: 200}
        summary: {type: [string, 'null'], maxLength: 300}
        body_json: {type: object}
        category_id: {type: [string, 'null'], format: uuid}
        audience: {type: string, enum: [public, customers, internal]}
        # Dec 19 2026 (B85-SLUGSCRIPT1): the slug pattern widens to Unicode letters and digits; the ASCII pattern stays in this contract until the KB handler/contract unit changes it (contract follow-up for lane D, uncounted, derived).
        slug: {type: string, pattern: '^[a-z0-9]+(-[a-z0-9]+)*$', maxLength: 80}
        tags: {type: array, maxItems: 20, items: {type: string, maxLength: 40}}
        owner_id: {type: [string, 'null'], format: uuid}
        review_due_at: {type: [string, 'null'], format: date-time}
        snapshot: {type: boolean, default: false, description: "true = also freeze this draft state as a named version (change_note)"}
        change_note: {type: string, maxLength: 500}
    KbVersion:
      type: object
      required: [id, version_no, state, title]
      properties:
        id: {type: string, format: uuid}
        version_no: {type: integer}
        state: {type: string, enum: [draft, in_review, published, superseded]}
        title: {type: string}
        summary: {type: [string, 'null']}
        body: {$ref: '#/components/schemas/RichText'}
        audience: {type: string}
        category_id: {type: [string, 'null'], format: uuid}
        author_id: {type: [string, 'null'], format: uuid}
        reviewer_id: {type: [string, 'null'], format: uuid}
        review_state: {type: [string, 'null']}
        change_note: {type: [string, 'null']}
        machine_translated: {type: boolean}
        created_at: {type: string, format: date-time}
    KbVersionList:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/KbVersion'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    KbDiff:
      type: object
      required: [from, to, changes]
      properties:
        from: {type: integer}
        to: {type: integer}
        title_changed: {type: boolean}
        changes: {type: array, items: {type: object, required: [op, block_index], properties: {op: {type: string, enum: [added, removed, changed]}, block_index: {type: integer}, before: {type: [object, 'null']}, after: {type: [object, 'null']}}}}
    KbTranslationRef:
      type: object
      required: [article_id, language, status, title]
      properties: {article_id: {type: string, format: uuid}, language: {type: string}, status: {type: string}, title: {type: string}, path: {type: [string, 'null']}, stale: {type: boolean}, machine_draft: {type: boolean}}
    KbCategory:
      type: object
      required: [id, name, slug, language, audience, sort_key, depth, path]
      properties:
        id: {type: string, format: uuid}
        parent_id: {type: [string, 'null'], format: uuid}
        name: {type: string}
        description: {type: [string, 'null']}
        icon: {type: [string, 'null']}
        slug: {type: string}
        path: {type: string}
        depth: {type: integer}
        language: {type: string}
        translation_group_id: {type: [string, 'null'], format: uuid}
        audience: {type: string, enum: [public, customers, internal]}
        sort_key: {type: string}
        article_count: {type: integer}
        audience_scopes: {type: array, items: {$ref: '#/components/schemas/KbScope'}}
        version: {type: integer}
    KbCategoryCreate:
      type: object
      required: [name]
      # Dec 19 2026 (B85-SLUGSCRIPT1): the slug pattern widens to Unicode letters and digits; the ASCII pattern stays in this contract until the KB handler/contract unit changes it (contract follow-up for lane D, uncounted, derived).
      properties: {name: {type: string, maxLength: 120}, description: {type: string, maxLength: 500}, icon: {type: string, maxLength: 40}, slug: {type: string, pattern: '^[a-z0-9]+(-[a-z0-9]+)*$', maxLength: 60}, parent_id: {type: [string, 'null'], format: uuid}, language: {type: string}, audience: {type: string, enum: [public, customers, internal], default: public}, translation_group_id: {type: string, format: uuid}}
    KbCategoryUpdate:
      type: object
      required: [expected_version]
      properties: {expected_version: {type: integer}, name: {type: string}, description: {type: [string, 'null']}, icon: {type: [string, 'null']}, slug: {type: string}, audience: {type: string, enum: [public, customers, internal]}}
    KbSearchHit:
      type: object
      required: [article_id, title, path, language, audience, score]
      properties: {article_id: {type: string, format: uuid}, title: {type: string}, snippet: {type: string, description: "HTML-escaped text with <mark> highlights only"}, path: {type: string}, language: {type: string}, audience: {type: string}, category_name: {type: [string, 'null']}, score: {type: number}}
    KbFeedback:
      type: object
      required: [id, article_id, helpful, created_at, channel]
      properties: {id: {type: string, format: uuid}, article_id: {type: string, format: uuid}, article_title: {type: string}, helpful: {type: boolean}, comment: {type: [string, 'null']}, channel: {type: string}, language: {type: [string, 'null']}, user_id: {type: [string, 'null'], format: uuid}, handled_at: {type: [string, 'null'], format: date-time}, created_at: {type: string, format: date-time}}
    KbFeedbackList:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/KbFeedback'}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    KbGapList:
      type: object
      required: [nodes, page_info]
      properties: {nodes: {type: array, items: {type: object, required: [normalized_query, searches], properties: {normalized_query: {type: string}, example_query: {type: string}, searches: {type: integer}, last_seen_at: {type: string, format: date-time}, language: {type: [string, 'null']}}}}, page_info: {$ref: '#/components/schemas/PageInfo'}}
    KbArticleStats:
      type: object
      required: [days, totals]
      properties: {days: {type: array, items: {type: object, properties: {stat_date: {type: string, format: date}, channel: {type: string}, views: {type: integer}, unique_viewers: {type: integer}, helpful_yes: {type: integer}, helpful_no: {type: integer}, search_clicks: {type: integer}, deflected: {type: integer}, inserted_in_replies: {type: integer}}}}, totals: {type: object, additionalProperties: {type: integer}}}
    KbOverview:
      type: object
      required: [days, deflection_rate]
      properties: {days: {type: array, items: {type: object, properties: {stat_date: {type: string, format: date}, language: {type: string}, channel: {type: string}, searches: {type: integer}, searches_no_result: {type: integer}, suggestions_shown: {type: integer}, deflected: {type: integer}, tickets_after_suggestion: {type: integer}}}}, deflection_rate: {type: [number, 'null']}, top_articles: {type: array, items: {$ref: '#/components/schemas/KbArticleSummary'}}, worst_rated: {type: array, items: {$ref: '#/components/schemas/KbArticleSummary'}}}
    KbSite:
      type: object
      required: [is_public_enabled, public_slug, default_language, enabled_languages, seo, layout, domain_status, content_version, version]
      properties:
        is_public_enabled: {type: boolean}
        public_slug: {type: string}
        default_url: {type: string, description: "https://<slug>.kb.<root>"}
        custom_domain: {type: [string, 'null']}
        domain_status: {type: string, enum: [none, pending, verified, failed]}
        domain_dns: {type: object, description: records the admin must create, properties: {txt_name: {type: string}, txt_value: {type: string}, cname_name: {type: string}, cname_value: {type: string}}}
        default_language: {type: string}
        enabled_languages: {type: array, items: {type: string}}
        seo: {type: object, properties: {v: {type: integer}, title: {type: string, maxLength: 70}, description: {type: string, maxLength: 160}, og_image_file_id: {type: [string, 'null'], format: uuid}, robots: {type: string, enum: [index, noindex]}, canonical_base: {type: [string, 'null']}}}
        layout: {type: object, properties: {v: {type: integer}, home_sections: {type: array, items: {type: string, enum: [popular, categories, recent]}}, show_search: {type: boolean}}}
        content_version: {type: integer}
        last_render_at: {type: [string, 'null'], format: date-time}
        version: {type: integer}
    KbSiteUpdate:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        is_public_enabled: {type: boolean}
        public_slug: {type: string, pattern: '^[a-z0-9-]{3,40}$'}
        custom_domain: {type: [string, 'null'], maxLength: 253}
        default_language: {type: string}
        enabled_languages: {type: array, items: {type: string}}
        seo: {type: object}
        layout: {type: object}
```

### 4.2 Public contract (separate unauthenticated origin, `kb-public` Lambda, host = custom domain or `<slug>.kb.<root>`; role `draqen_public`)

```yaml
# contract/kb-public.yaml
openapi: 3.1.0
info: {title: Draqen KB Public API, version: 1.0.0}
servers: [{url: 'https://{host}/public/v1/kb', variables: {host: {default: help.example.com}}}]
security: []
paths:
  /site:
    get:
      operationId: publicKbSite
      summary: Site config (cached 5 min at the edge). 404 when site disabled or domain unverified.
      x-rate-limit: edge WAF 600 req / 5 min / IP
      responses:
        '200': {description: OK, headers: {Cache-Control: {schema: {type: string}}}, content: {application/json: {schema: {$ref: '#/components/schemas/PublicSite'}}}}
        '404': {$ref: '#/components/responses/Problem'}
  /categories:
    get:
      operationId: publicKbCategories
      parameters: [{name: language, in: query, schema: {type: string}}]
      responses:
        '200': {description: OK (public categories only), content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {type: object}}}}}}}
  /articles:
    get:
      operationId: publicKbArticles
      parameters:
        - {name: category_path, in: query, schema: {type: string}}
        - {name: language, in: query, schema: {type: string}}
        - {name: first, in: query, schema: {type: integer, maximum: 100, default: 50}}
        - {name: after, in: query, schema: {type: string}}
      responses:
        '200': {description: OK, content: {application/json: {schema: {type: object, required: [nodes, page_info], properties: {nodes: {type: array, items: {type: object}}, page_info: {type: object}}}}}}
  /articles/{language}/{path}:
    get:
      operationId: publicKbArticle
      parameters:
        - {name: language, in: path, required: true, schema: {type: string}}
        - {name: path, in: path, required: true, schema: {type: string}, description: category path + slug}
      responses:
        '200': {description: Sanitised public article (kb_public profile), headers: {ETag: {schema: {type: string}}}, content: {application/json: {schema: {type: object}}}}
        '301': {description: slug redirect (Location)}
        '404': {$ref: '#/components/responses/Problem'}
  /search:
    get:
      operationId: publicKbSearch
      x-rate-limit: edge WAF 100 req / 5 min / IP, response cached 60 s per (host, q, language)
      parameters:
        - {name: q, in: query, required: true, schema: {type: string, minLength: 2, maxLength: 200}}
        - {name: language, in: query, schema: {type: string}}
        - {name: limit, in: query, schema: {type: integer, maximum: 20, default: 10}}
      responses:
        '200': {description: Hits, content: {application/json: {schema: {type: object, required: [hits], properties: {hits: {type: array, items: {type: object, properties: {title: {type: string}, snippet: {type: string}, path: {type: string}, language: {type: string}}}}}}}}}
        '429': {$ref: '#/components/responses/Problem'}
  /feedback:
    post:
      operationId: publicKbFeedback
      x-rate-limit: edge WAF 30 req / 5 min / IP; 1 vote per session_hash per article per day
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [article_id, helpful], properties: {article_id: {type: string, format: uuid}, helpful: {type: boolean}, comment: {type: [string, 'null'], maxLength: 1000}}}}}
      responses:
        '204': {description: Recorded}
        '404': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /events:
    post:
      operationId: publicKbEvents
      summary: Beacon batch (views, search clicks). sendBeacon, no cookies, no IP stored.
      x-rate-limit: edge WAF 60 req / 5 min / IP
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [events], properties: {events: {type: array, maxItems: 20, items: {type: object, required: [kind, article_id], properties: {kind: {type: string, enum: [view, search_click]}, article_id: {type: string, format: uuid}}}}}}}}
      responses:
        '204': {description: Accepted}
        '429': {$ref: '#/components/responses/Problem'}
components:
  responses:
    Problem:
      description: problem+json (not_found, ratelimited, validation_failed)
      content: {application/problem+json: {schema: {type: object, required: [code, message, status], properties: {code: {type: string}, message: {type: string}, status: {type: integer}}}}}
  schemas:
    PublicSite:
      type: object
      required: [title, default_language, languages]
      properties: {title: {type: string}, description: {type: string}, default_language: {type: string}, languages: {type: array, items: {type: string}}, theme: {type: object, additionalProperties: {type: string}}, logo_url: {type: [string, 'null']}, robots: {type: string}}
```
HTML routes of the same origin (not REST, listed in 8.7): `GET /`, `/{lang}/`, `/{lang}/{category path}/`, `/{lang}/{category path}/{slug}`, `/{lang}/search?q=`, `/sitemap.xml`, `/sitemap-{lang}-{n}.xml`, `/robots.txt`, `/_assets/*`, `/_media/*`.

---

## 5. Events, notifications, webhooks, realtime

### 5.1 Emitted (all through the outbox in the business tx, except `kb_search.logged`)
| Event | Emitted by | Notes for this feature |
|---|---|---|
| `kb_category.created/updated/deleted` | category service | `updated` also for reorder/move/audience_scopes (`changed` contains `audience_scopes`) |
| `kb_article.created` | CreateArticle | status draft |
| `kb_article.updated` | metadata change on any article, or content autosave of a **published head via publish only**; plain draft autosave does **not** emit (too chatty; the draft is not visible to anyone else); audience/category/slug/scope changes always emit with `changed` | `changed` includes `audience_scopes` when applicable |
| `kb_article.status_changed` | submit-review (`to=in_review`, `reviewer_id`), review (approve -> `to=draft` with `reviewer_id`; request_changes -> `to=draft`), publish, unpublish, archive | payload `from, to, reviewer_id?`; `system_notice` notifies reviewers (on `in_review`) and owner/author (on result) |
| `kb_article.published` | Publish (now) or `kb.publish_due` | payload `article_id, version_id, url, audience`; `url` = public URL if public+site live, else `{app_url}/kb/a/{slug}` customer URL, else null for internal |
| `kb_article.unpublished` | Unpublish, Archive, Delete of a published article, audience narrowed to internal | webhook `KbArticle` remove |
| `kb_article.publish_scheduled` | schedule | |
| `kb_article.publish_failed` | `kb.publish_due` when a gate fails (addendum F13) | |
| `kb_article.version_created` | on snapshot/submit/publish (a new `version_no`), not on autosave | |
| `kb_article.version_restored` | RestoreVersion | |
| `kb_article.translation_linked` | CreateTranslation, `machine_drafted` true for mode machine | |
| `kb_article.translation_stale` | consumer `kb-translation-stale` (addendum F13) | |
| `kb_article.review_due` | `kb.review_due_scan` (`tick-daily`) | idempotency key `kb_review_due:{article_id}:{review_due_at}` |
| `kb_article.deleted` | DeleteArticle | |
| `kb_article.inserted_in_reply` | Insertions.Record | `article_id, comment_id, issue_id, mode, user_id` |
| `kb_feedback.submitted` | feedback API and `kb_public_record_feedback` (the public path emits through the drain job because DB role `draqen_public` cannot write `outbox`: the definer helper `auth.kb_record_feedback` inserts the outbox row) | `session_id` = hex of `session_hash`, never raw IP |
| `kb_deflection.recorded` | outcome `solved` (resolved true) or sweeper `abandoned`/`ticket_created` (resolved false) | |
| `kb_search.logged` | search/suggest/public-search; **batched analytics path, no outbox** | `query_hash` = sha256(lowercased q) |
| `kb_site.updated`, `kb_site.published` | site settings service (addenda 04) | `kb_site.updated` audited (`AU`, security) |
| `translation.completed` | emitted by F11 on machine translate | |

### 5.2 Consumed
| Event | Consumer (queue) | Action |
|---|---|---|
| `kb_article.published/unpublished/updated/deleted`, `kb_category.*` | `public-site` (`events-publish`, concurrency 5, visibility 120 s, dedupe `(resource_type, resource_id)`) | incremental render + invalidation (8.7) when the affected audience is `public` (or previously public: use `updated_from.audience`) |
| `kb_site.published`, `kb_site.updated` | `public-site` | full render (`kb.site_full_render`) |
| `kb_article.published/updated/unpublished/deleted` | `events-index` | `search.Index` + `embeddings.Enqueue` (internal articles embedded too, entity visibility `internal` for internal audience, `external` otherwise; retrieval filtered by audience in F09) |
| `kb_article.published` | `kb-counts` (`events-index`) | `kb.counts_refresh` for the category chain |
| `kb_article.published` | `kb-translation-stale` (`events-index`) | flags translations whose `source_version_id` differs |
| `customer.tier_changed`, `customer.merged` (05) | `kb-scopes` (`events-index`) | no data change needed (scopes reference ids); merged customers: rewrite `kb_audience_scopes.scope_id` from source to target (idempotent) |
| `customer_tier.archived` (05) | `kb-scopes` | keep scope rows; UI shows "archived tier"; (D-F13-6) |
| `branding.updated` (03), `workspace_regional.updated` | `public-site` | full render |
| `user.erased` / GDPR (01) | `kb-erasure` | `kb_feedback.comment` purged and `user_id` nulled via 01's `reassign_user()` contract |

### 5.3 Notifications (catalogue 4.2 names only)
`system_notice` for: `kb_article.status_changed` (reviewers on `in_review`; author/owner on approve/changes), `kb_article.review_due` (owner), `kb_article.publish_failed`, `kb_article.translation_stale` (owner of translation). No notification types are added. Digest-able; in-app only by default (email per user prefs).

### 5.4 Webhooks
Resource `KbArticle` (catalogue 4.1): create on first publish, update on re-publish/version restore published, remove on unpublish/delete. Payload shape `P-KB` (`article id, slug, title, language, url, audience`), delivered only for `public` and `customers` audience, never `internal` (RULE-30). Body text is not included (clients call the API).

### 5.5 Realtime (SSE invalidations)
`kb_article.*` and `kb_category.*` carry `RT`. Channels: authoring users (anyone holding `kb.author|kb.review|kb.publish`) get all article events including draft states; readers get invalidations only for published articles/categories they can read (the SSE fan-out evaluates the same predicate; `internal` events never reach customers). UI uses them to refresh category counts and the open article.

---

## 6. Permissions and visibility

All atoms exist in the catalogue; no new atoms (no `F13-permissions.md`).

| Operation | Atom | Notes |
|---|---|---|
| List authoring queue, create, edit draft, restore version, mark reviewed, translations | `kb.author` (`own_only` condition: edit only articles where `owner_id` or `created_by_id` is the actor; create always allowed) | grants in catalogue: OW AD DL PM SA SL (+ `kb.read.internal` implied) |
| Request review | `kb.author` | |
| Review (approve/request changes) | `kb.review` | reviewer must differ from the draft `author_id` (RULE-9) |
| Publish, unpublish, archive, schedule, article audience scopes, change audience of a published article | `kb.publish` | OW AD SL |
| Delete / restore deleted | `kb.delete` | |
| Category CRUD, move, scopes | `kb.category.manage` | |
| Read published (customer/agent), search, suggest, home, insert, resolve | `kb.read` + audience predicate | internal audience also needs `kb.read.internal` |
| Feedback submit, deflection outcome | `kb.feedback.create` | all member types |
| Feedback list/handled, gaps, analytics, stats | `kb.feedback.read` | OW AD PM SA SL |
| Public site settings, domain, republish | `kb.public_site.manage` (+ `kb_public`) | OW AD; audit `security` |
| Machine translation | `kb.author` + entitlement `translation` | |

**Scopes**: workspace for all KB atoms; `customer` scope on `kb.read` (`same_customer` condition) is realised by `kb_audience_scopes` (RULE-3), not by issue-style customer visibility.

**Visibility matrix (published articles)**
| Viewer | public | customers (no scopes) | customers (scoped) | internal |
|---|---|---|---|---|
| Anonymous (public site) | yes | no | no | no |
| Customer/guest member | yes | yes | only matching customer or tier | no |
| Internal member with `kb.read` | yes | yes | yes | only with `kb.read.internal` |
| Internal with `kb.author/review/publish` | + sees drafts/in-review of articles they can edit/review | | | internal drafts need `kb.read.internal` (implied by `kb.author`) |

Customers never see: drafts, versions, owner/reviewer ids, `review_due_at`, internal tags prefixed `_` (tags starting with `_` are internal-only labels and stripped from customer/public payloads), view/helpful counts, scopes. Public payloads additionally strip author emails and `user_id`s. `Viewer.CanReadInternal` false forces `audience<>'internal'` in every query. Draft content of an article is visible to authors only through `?view=draft`; non-authors asking for `view=draft` get 404.

**Issue security levels (S1)**: KB articles carry no `security_level_id`. KB never links to issues from public/customers content (mentions/issue chips are stripped by `richtext.ToHTML` profile `kb_*`), so S1 leaks are not possible through KB.

**Audit**: `kb.publish`, `kb.delete`, `kb.category.manage`, `kb.review`, `kb.author`: `log` level (catalogue); `kb.public_site.manage`: `security`; `kb_site.updated` and `kb_site.published` carry `AU`. Public-site enable/disable and custom domain change are audit entries with before/after.

---

## 7. Business rules and edge cases

Each rule is testable; test ids in section 11 reference them.

**Authoring and lifecycle**
- RULE-1 Article creation: `audience` defaults to `internal`; `language` defaults to `kb.default_language`; every article gets a `kb_translation_groups` row (`kind='article'`, `default_language`=its language) in the same tx; slug is generated from the title (Dec 19 2026, owner decision B85-SLUGSCRIPT1: the native script is kept, Unicode letters and digits kept, spaces to hyphens, other characters dropped, NFC-normalised, URL-encoded on the wire; no transliteration; max 80 as in the contract, the unit of the cap is open, see the note of Dec 19 2026 in 2) and made unique per `(workspace_id, language)` by suffix `-2`, `-3`; an explicit slug that already exists returns `409 conflict` with `extensions.code='slug_taken'`.
- RULE-2 The working draft is a single mutable `kb_article_versions` row (`state='draft'`) pointed to by `draft_version_id`. Autosave (`PATCH` with `body_json/title/summary`) updates that row in place and bumps `kb_articles.version` (row version); it does **not** create a version row or emit `kb_article.version_created`. A new `version_no` is allocated (the draft row is "frozen" and a fresh draft row is created lazily on next edit) only on: `snapshot=true`, submit-review, publish, restore. Retention: all published versions + last 20 drafts (04).
- RULE-3 Audience scopes apply only to `audience='customers'` articles/categories. Setting scopes on other audiences returns `422 validation_failed` (`kb.scopes_need_customers_audience`). Customer-visible rule: an article with audience `customers` is visible to a customer member iff (it has no scopes OR a scope matches the viewer's `customer_id` or `tier_id`) AND (its category and every ancestor with audience `customers` has no scopes OR a scope matches). A viewer with no `customer_id` (stub, guest) sees only unscoped content. A scope change emits the `changed=[audience_scopes]` event to internal audiences only (counts, no customer ids); customers see the effect at their next read (the visibility predicate), and no customer-facing push is promised.
- RULE-4 Audience hierarchy: allowed combinations (article audience vs category audience): category `public` -> article any; category `customers` -> article `customers|internal`; category `internal` -> article `internal`. Violations fail publish with `gate_failed` `kb.audience_exceeds_category` and PATCH with `422` when the article is already published. Narrowing a category's audience below its published articles returns `422` listing the article count; the UI offers "move to internal" bulk action (`PATCH` each; max 200 per request via `POST /kb/categories/{id}/move-articles` is out of scope, UI loops with batches of 20).
- RULE-5 `audience='public'` requires `category_id`, entitlement `kb_public`, and a **non-internal category chain**; with `kb.public_enabled=false` public articles are still readable by logged-in customers (audience `public` includes customers) but not on a site.
- RULE-6 Publish gates (in-transaction, `422 gate_failed`): audience <= category (RULE-4); title non-empty after trim; `body_text` length >= 1; for `public` a category exists; for machine-translated draft `reviewed_human=true` (clear machine flag only by an approving `kb.review` holder or after an edit... edit does not clear it; only review does); if `kb.require_review=true` the draft must be `review_state='approved'` and the approver is not the publisher's draft author; slug unique (re-check). Publish sets `title/summary/body_json/body_text/etag` on the head from the draft version, `published_version_id`, `published_at` (first publish) , previous published version -> `superseded`, `review_due_at = now + kb.review_due_days` (unless owner set one explicitly in the future), `status='published'`, `draft_version_id = null`, bumps `kb_sites.content_version` when the site is enabled and the article is public (or was). `body_text` and `search` regenerate in the same statement (generated column).
- RULE-7 Schedule: `publish_at` must be > now+1 min and <= now+365 days; stored in `scheduled_publish_at`; `kb_article.publish_scheduled`. `kb.publish_due` runs every minute (`tick-expiry`), claims through `planning.claim_due_kb_publications` (SKIP LOCKED, batch 50), re-runs all gates as the user who scheduled (`scheduled_by_id` kept in the `planning_events` payload) with the **latest** draft; gate failure -> clear schedule, `kb_article.publish_failed`, notify. Edits to the draft after scheduling are allowed and are what will be published (shown in the UI as "scheduled version = latest draft"); if the article is deleted/unpublished meanwhile the schedule is dropped. Cancel with `DELETE /schedule`. A schedule on a *published* article schedules the next draft; on a never-published article it publishes first version.
- RULE-8 Unpublish: `status` back to `draft` (if never otherwise: article keeps head content for restore as a new draft), reader endpoints 404 immediately (predicate uses `status='published'`), CDN invalidated, `kb_article.unpublished`; the former published version becomes the working draft source (`draft_version_id` = new draft copy) so no content is lost. Archive is the same but `status='archived'`, hidden from the authoring default list, restorable by `unpublish` -> draft.
- RULE-9 Review: submit sets the draft version `state='in_review'`, `review_state='requested'`, optional `reviewer_id`; only `kb.review` holders other than the draft author can approve/request changes (four-eyes, `403`); `request_changes` returns the version to `state='draft'` with `review_state='changes_requested'`, `review_comment`; any later edit by the author resets `review_state` to null (approval is invalidated by edits, RULE-10). Without `reviewer_id`, all `kb.review` holders (cap 25) are notified. A `kb.publish` holder may publish a draft not reviewed unless `kb.require_review=true`.
- RULE-10 Editing an approved draft (content change) sets `review_state=null` and `state='draft'` (approval is bound to the exact content, checked by `content_hash` = md5 of `body_json||title||summary` stored in `kb_article_versions.review_hash`, request R-1).
- RULE-11 Concurrency: every mutating article endpoint requires `expected_version`; mismatch -> `409 conflict` with the current article (autosave conflicts surface a merge/reload banner; body diffs use `richtext.Diff`). Slug and category changes on a published article are metadata updates, also versioned.
- RULE-12 Delete: soft delete (`deleted_at`), implicit unpublish, translations keep existing (group unaffected); 90-day trash; restore returns `draft` (or `archived` if it was); restore with a taken slug -> `409 slug_taken` and the client sends a new slug. After 90 days the purge job removes the row and versions (06 retention). Deleting the **last** member of a group deletes the group row.
- RULE-13 Slug/category change of a **published public** article writes `kb_slug_redirects(old_path -> article)` in the same tx; old URL answers `301` to the new one from the public origin (chain depth 1: redirects are rewritten to the newest target); redirects expire never; max 10,000 per workspace (oldest dropped by job, logged).
- RULE-14 Article slug may not equal the slug of a child category of its category (URL collision); category slugs may not equal reserved words `search, sitemap.xml, robots.txt, _assets, _media, public, api, c, a` at depth 1.
- RULE-15 Category rules: depth <= 3; cannot move under its own descendant (`422 kb.category_cycle`); delete only when it has no non-deleted articles and no children unless `move_articles_to` given (children are never auto-moved; delete with children is `409`); `article_count` is maintained by consumer `kb-counts` (counts published articles visible to the category's audience class); uncategorised articles are `internal` only; name <= 120, description <= 500.
- RULE-16 Limits: title <= 200, summary <= 300, tags <= 20 (each <= 40, lowercase, tag starting `_` internal-only), `body_json` <= 1 MB (serialized), <= 30 images per article, categories <= 500 per workspace per language, articles unlimited (practical target 20k per workspace), scopes <= 100 per target.
- RULE-17 Import/sync origin: articles created by importers carry `origin` in `external_refs` (kind `slug`/connector); the API behaves identically; importers publish in a single call (`create` then `publish` with `change_note: "imported"`), and gates apply (they can set `bypass_gates` only on the private bulk path, audited).

**Reading, search, deflection, insert**
- RULE-18 The audience predicate (8.3) is the only way queries select published articles for non-public callers; handler tests assert that every `kb_articles` SELECT in `internal/kb/` goes through `visibility.Apply` (static check by a Go test scanning for raw `FROM kb_articles` in non-test files outside `visibility/` and authoring queries).
- RULE-19 Search languages: query languages = `[requested language or user language, workspace default language]` (dedupe, max 2) for customers; for agents `[user language, default language]` plus any language when the query yields nothing (second pass without language filter, labelled); public site: `[page language, site default]`. Hits are de-duplicated by `translation_group_id` (the best-ranked language version per group wins, preferring the first language in the list).
- RULE-20 Queries shorter than 3 characters use trigram prefix on `lower(title)`; queries with no FTS match fall back to trigram `similarity(lower(title), q) > 0.3`; result `snippet` is produced by `ts_headline` on `body_text` (max 40 words) then HTML-escaped with only `<mark>` allowed.
- RULE-21 Search log: every `/kb/search`, `/kb/suggest` (channel `deflection`) and public search writes a `kb_search_log` row unless setting `kb.search_log_enabled=false`; `query` lowercased, <= 200, stripped of anything matching e-mail or card patterns (regex redaction: `[\w.+-]+@[\w-]+\.[\w.-]+`, 13-19 digit runs) before storage; `result_count` is the number of hits; `normalized_query` = stemmed key (`regexp_replace(lower(unaccent(q)), '\s+', ' ')` + `to_tsvector(config,q)` text with sorted lexemes); no IP stored; `session_hash` only for anonymous callers.
- RULE-22 Deflection: `GET /kb/suggest` (debounced by the client >= 400 ms, only after >= 3 words or 12 characters) creates a `kb_deflections` row on the first call of a ticket draft (outcome `shown`, `suggested_article_ids` updated on later calls, `query_text` only when `kb.log_ticket_titles=true`) and returns its id. `solved` sets `article_id`, writes `kb_article_stats_daily.deflected` (+1 via buffer kind `deflected`), emits `kb_deflection.recorded resolved=true`; creating the ticket afterwards (`Deflection.MarkTicketCreated`) sets `ticket_created` + `issue_id` **only if outcome is still `shown`**; a `solved` row is final (RULE: ticket created after "solved" is a separate ticket and does not flip it). Sweeper `kb.deflection_sweep` marks `shown` rows older than 24 h as `abandoned`. `deflection_rate = solved / (solved + ticket_created)`.
- RULE-23 Suggestions exclude `internal` audience always (even for agents testing), exclude articles the viewer cannot see (scopes), return <= 5, at most one per `translation_group_id`, and never return the same article as already declined in this deflection session (client sends `deflection_id`; server tracks `suggested_article_ids`).
- RULE-24 Insert in reply: `internal` articles may only be inserted into `comment_visibility=internal` comments (`422 kb.insert_internal_in_external`); excerpt mode returns the first `kb.insert_excerpt_max_blocks` (default 12) blocks (or from `heading_anchor` until the next heading of equal/higher level) plus a "Read more" link; link mode returns a text link whose URL is the public URL when the article is `public` and the site is live, otherwise the customer portal URL (`{app}/kb/a/{lang}/{path}`) when `customers`, and the in-app URL for `internal` (only into internal notes). Content is the **published** version only.
- RULE-25 Feedback: one vote per viewer per article per UTC day; a second vote the same day replaces the first (`helpful` flip adjusts counters by delta); `comment` plain text, sanitised, <= 1000, stored only when `helpful=false` or explicitly provided; the viewer must be able to read the article (anonymous: public+published). Unhandled negative feedback with comment shows in the triage inbox; `handled_at` set by `kb.feedback.read` holder.
- RULE-26 Stats: `view_count`, `helpful_yes/no` on `kb_articles` are denormalised and updated by the drain job from `kb_event_buffer` (<= 60 s lag); `unique_viewers` is an approximation (distinct `session_hash` per drain batch per day; may overcount a viewer who is counted in several batches) and is documented as such in the UI tooltip. Agent views via the authenticated API count as `channel='agent'`; customer views `customer`; public beacons `public`; authors previewing a draft never count.
- RULE-27 Language resolution for readers: preferred `Viewer.Languages` = [explicit `language`, `user_prefs` language, workspace default]; for a requested article the server returns the sibling in the first language that has a **published and visible** version, else the requested article itself; response `resolved_language` and `translations[]` (only published, visible siblings) let the UI render the switcher. Category names/descriptions follow the category translation group the same way; missing category translation falls back to the default-language name.
- RULE-28 Translations: `POST /translations` mode `blank` creates an empty draft; `copy` copies the source published (or draft if unpublished) content; `machine` calls `translation.Service.TranslateDoc` (title, summary, body), sets `machine_translated=true` and `is_machine_translated_draft=true`, `source_version_id`, usage metered (`translation_chars`), over budget -> `429 cost_exceeded`. A language may exist once per group (`409`). Source `audience`, `category` (its translation sibling if it exists, else the source category) are copied, scopes copied. Publishing a machine draft needs a human review (RULE-6). When the source publishes a new version, siblings with an older `source_version_id` get `translation_stale` flag (shown "source changed on <date>"); they remain published.
- RULE-29 Category translations: each category in a group has its own audience; the service copies it on create and the admin UI warns on divergence; translation article requires its category (same language) to exist, else category is created as a copy "name (untranslated)" in draft? **Default**: the translation article keeps the source category until a same-language category exists; the public site lists it under the source category's language fallback name (see D-F13-4).
- RULE-30 Webhooks and events never include `internal` article data in payload bodies; `kb_article.*` realtime for `internal` audience reaches only `kb.read.internal` holders.
- RULE-31 Tenant isolation: all queries filter by `workspace_id` from the request context; the public origin derives `workspace_id` only from `auth.resolve_kb_site(host)` (never from path/query/header supplied by clients); `article_id` in public writes must belong to that workspace (`kb_public_record_*` validates, mismatch -> `404`).
- RULE-32 Public site off: when `is_public_enabled=false` (or entitlement lost), the public origin answers `404` for every path (cached 60 s), the sitemap is removed, `kb_site.updated` fires and S3 prefix objects are deleted by the full-render job (not immediately: `Cache-Control` on S3 objects is overridden by the 404 from Lambda only for non-cached paths; hence the renderer also invalidates `/{slug}/*`).
- RULE-33 Custom domain: the domain must pass TXT (`_draqen-kb.<domain>` = `domain_txt_token`) and CNAME to `<slug>.kb.<root>` before `domain_verified_at` is set; changing/removing the domain stops serving the old one within the KVS propagation (<= 1 min); a domain can belong to only one workspace (unique `lower(custom_domain)`); domains under the product root (`*.kb.<root>`) are rejected; IDN converted to punycode.
- RULE-34 Rate limits (public): WAF rate-based rules per IP: 600 req / 5 min (all), 100 req / 5 min on `/public/v1/kb/search` and `/*/search`, 30 req / 5 min on `POST /public/v1/kb/feedback`, 60 req / 5 min on `/events`; over the limit CloudFront returns 429 (`Retry-After: 300`). Application layer: feedback unique per `(article, session_hash, day)`; search `q` length cap; events batch cap 20; origin Lambda reserved concurrency 50 (configurable) with fallback to cached 429 page.
- RULE-35 Reduced-motion / a11y: handled in UI (section 9); public templates meet WCAG 2.1 AA (RULE tested by axe in CI against fixtures).
- RULE-36 Plan lapses: if `kb_public` is lost, the site is switched off (RULE-32) and `is_public_enabled` is forced false by the entitlement-change consumer; articles with `audience='public'` remain stored and are visible to logged-in customers; if `kb` is lost, KB endpoints return `402 entitlement_required` (`feature='kb'`), data is retained read-only for admins via export (no deletion).
- RULE-37 Error i18n keys: `kb.error.slug_taken`, `kb.error.audience_exceeds_category`, `kb.error.empty_body`, `kb.error.machine_unreviewed`, `kb.error.review_required`, `kb.error.category_required_public`, `kb.error.scopes_need_customers`, `kb.error.category_cycle`, `kb.error.category_depth`, `kb.error.category_limit`, `kb.error.category_unavailable`, `kb.error.category_not_empty`, `kb.error.insert_internal_in_external`, `kb.error.version_conflict`, `kb.error.schedule_past`, `kb.error.domain_unverified`, `kb.error.domain_taken`, `kb.error.slug_reserved`, `kb.error.translation_exists`, `kb.error.translation_budget`, `kb.error.four_eyes`, `kb.error.not_found`.
- RULE-38 Embedding/search index staleness: index updates are eventually consistent (<= 60 s); the FTS column is transactional so reader search is immediately consistent; the authoring list never uses embeddings.
- RULE-39 Public HTML output: all article HTML comes from `richtext.ToHTML` profile `kb_public` (allow-list nodes; `<script>`, iframes, event handlers never; links `http|https|mailto` only; external links get `rel="noopener nofollow ugc"`; images only from the workspace's `files` with purpose `kb`/`editor_image` referenced in the article, copied to `_media/`; mentions, issue references, embeds, internal anchors rendered as plain text).
- RULE-40 Idempotency: `POST` create/publish/translations/feedback/insertions honour `Idempotency-Key` 24 h; `insertions` is naturally idempotent on `(comment_id, article_id)`.
- RULE-41 **Review is optional and switchable** (D-F13-3 answered): setting `kb.require_review` (bool, scope workspace, default `false`, W only per 03). `false`: authors with `kb.publish` publish directly; submitting for review remains available to authors who want a second pair of eyes, and `kb.review` holders may still approve. `true`: publish (including scheduled publish and translation publish) is refused with `422 gate_failed` (`extensions.gate.gate_type='kb.review_required'`) unless the draft version has `review_state='approved'` by a reviewer other than its author (four-eyes, RULE-9) and has not been edited since (RULE-10). Turning it on never unpublishes existing articles; open drafts simply need review at their next publish; turning it off leaves `in_review` drafts publishable at once. The `kb.review_required` gate is evaluated in the same transaction as all other gates (RULE-6) and again by the scheduled-publish job (RULE-7); a workspace Owner/Admin holding both atoms may not self-approve even when the switch is on. Changing the setting is audited `log` and emits `config.published` for the registry. UI: switch in Knowledge base settings (`KbReviewSetting`) with a plain-language explanation and the number of drafts currently affected; the editor shows or hides the "Request review" primary action accordingly.
- RULE-42 **Plan** (D-F13-1): entitlement `kb` (authoring, internal and customer-portal reading, search, analytics) and `kb_public` (public site, custom domain) are both included from the **Plus** plan upward (Plus, Enterprise); Free and Pro return `402 entitlement_required` with `feature='kb'` (or `kb_public`) and `upgrade_hint='plus'`; on downgrade below Plus existing articles stay stored and readable by staff in read-only mode, the public site is switched off (RULE-36), authoring writes are refused. The plan matrix in `16-pricing-plans.md` and `06` entitlement defaults must list `kb` and `kb_public` under Plus (no separate add-on); `translation` stays a separate usage-metered feature.

---

## 8. Backend design

### 8.1 Package layout (`internal/kb/`, one handler per file, <= ~80 lines)
```
internal/kb/
  kb.go                      // Service struct, constructor, interfaces from 2.2
  model.go                   // Article, Version, Category, Scope, Site structs, enums
  errors.go                  // typed errors -> problem codes (RULE-37 keys)
  slug.go                    // Slugify, reserved words, uniqueness
  visibility/
    predicate.go             // Apply(q *sqlb.Builder, v Viewer, alias string) ; scopes SQL (8.3)
    viewer.go                // Viewer from authz.Principal
  article/
    create.go update.go get.go list.go delete.go restore.go
    review.go submit_review.go publish.go schedule.go unpublish.go archive.go
    gates.go                 // publish gate evaluation (shared by API and due job)
    versions.go              // list/get/restore/diff
    scopes.go                // PUT audience scopes
    translations.go          // list/create (blank|copy|machine)
    mark_reviewed.go stats.go
    insert.go                // prepare + record insertions
  category/
    create.go update.go delete.go move.go scopes.go list.go path.go // path.go rewrites descendants' path/depth
  read/
    home.go search.go suggest.go resolve.go click.go language.go
  feedback/
    create.go list.go handled.go gaps.go analytics.go
  deflect/
    session.go outcome.go sweep.go
  site/
    get.go update.go verify_domain.go republish.go dns.go
  stats/
    buffer.go drain.go rollup.go    // kb_event_buffer -> stats upserts; daily aggregation
  jobs/
    publish_due.go review_due.go counts.go deflection_sweep.go search_log_aggregate.go
  consumers/
    public_site.go translation_stale.go counts.go scopes.go erasure.go
  render/                    // public-site renderer (used by consumer and cmd/kb-render CLI)
    renderer.go pages.go sitemap.go robots.go seo.go assets.go media.go s3.go invalidate.go
    templates/*.gohtml static/kb.css static/kb.js
  public/                    // kb-public Lambda/HTTP origin, role draqen_public
    server.go resolve_site.go search.go article.go feedback.go events.go redirect.go session.go ratelimit.go
  http/                      // REST handlers of /v1/kb/* (thin: decode, authz, call service)
cmd/kb-public/main.go        // Lambda (ARM Go) + local http server entry (ADR-011 pattern)
cmd/kb-render/main.go        // CLI: render site|article, used by on-prem container and ops
db/migrations/kb/082..085_*.sql
contract/kb.yaml contract/kb-public.yaml
```

### 8.2 Key algorithms

**Draft autosave and snapshot (tx)**
```
func UpdateArticle(ctx, id, in):
  tx begin; row := SELECT * FROM kb_articles WHERE id=$1 AND workspace_id=$2 FOR UPDATE   // ordering lock, short
  if row.version != in.ExpectedVersion: return Conflict(current)
  authz.Can("kb.author", {Owner: row.owner_id, CreatedBy: row.created_by_id})
  metadata fields (category/audience/slug/tags/owner/review_due): validate (RULE-4/5/14/16); if row.status='published' and
        (audience or category or slug changed): require kb.publish for audience; write redirect (RULE-13); bump site content_version
  if content fields present:
      draft := load row.draft_version_id or INSERT new draft copy of published version (version_no = max+1, state='draft')
      reset review_state if content hash changed (RULE-10)
      UPDATE kb_article_versions SET title, summary, body_json, body_text=richtext.ToText(body_json), author_id=actor, updated_at
  if in.Snapshot: freeze (draft_version_id := null so next edit allocates a new row); emit kb_article.version_created
  UPDATE kb_articles SET ..., version = version+1
  planning_events insert (entity_kind='kb_article', action='updated', changed=[...]) only when metadata changed
  outbox.Emit(kb_article.updated) only when metadata changed
  commit
```

**Publish (tx)**
```
func Publish(ctx, id, in):
  tx; lock row FOR UPDATE; check version; authz.Can("kb.publish")
  draft := row.draft_version_id; if nil and row.status='published' -> 422 nothing_to_publish
  gates.Evaluate(ctx, tx, row, draft)  // 8.2.1; returns []GateFailure -> 422 gate_failed
  if in.PublishAt in future: UPDATE scheduled_publish_at; emit publish_scheduled; commit; return
  UPDATE versions SET state='superseded' WHERE id=row.published_version_id
  UPDATE versions SET state='published', review_state=coalesce(review_state,null) WHERE id=draft
  UPDATE kb_articles SET status='published', title=v.title, summary=v.summary, body_json=v.body_json, body_text=v.body_text,
        category_id=v.category_id, audience=v.audience, published_version_id=draft, draft_version_id=NULL,
        published_at=coalesce(published_at, now()), scheduled_publish_at=NULL,
        review_due_at=coalesce(review_due_at > now() ? review_due_at : null, now()+settings.kb.review_due_days),
        etag=md5(v.title||v.summary||v.body_json::text), is_machine_translated_draft=false, version=version+1
  if audience=public (or was) AND site.is_public_enabled: UPDATE kb_sites SET content_version=content_version+1
  outbox: kb_article.status_changed(from,to=published), kb_article.published{article_id, version_id, url, audience}, kb_article.version_created(if new no.)
  commit
```
8.2.1 `gates.Evaluate` returns the first-class list (`rule_id`, message key, `missing[]`): `kb.audience_exceeds_category`, `kb.empty_body`, `kb.category_required_for_public`, `kb.machine_translation_unreviewed`, `kb.review_required`, `kb.slug_conflict`, entitlement checks (`kb_public`).

**Due publisher** (`jobs/publish_due.go`, called by `tick-expiry` each minute):
```
rows := SELECT workspace_id, id FROM planning.claim_due_kb_publications(50)   -- draqen_system, SKIP LOCKED
for each (ws,id): ctx := setSystemContext(ws, run_as = scheduled_by or article.owner); err := Publish(ctx, id, now)
   on GateFailed: clear scheduled_publish_at; emit kb_article.publish_failed; on other error: retry next tick (attempt count in planning_events), after 5 failures clear + publish_failed
```

**Search** (`read/search.go`):
```sql
-- $1 ws, $2 languages text[] (<=2), $3 q, params for Viewer (see 8.3), $L limit
WITH q AS (
  SELECT l AS lang, cfg, websearch_to_tsquery(cfg, $3) AS tsq
  FROM (SELECT unnest($2::text[]) AS l) x, LATERAL (SELECT kb.search_config_for($l) AS cfg) c
)
SELECT a.id, a.title, a.language, a.audience, a.slug, c.path AS cat_path, a.translation_group_id,
       ts_rank_cd(a.search, q.tsq) * 1.0
     + similarity(lower(a.title), lower($3)) * 0.5
     + ln(1 + a.view_count) * 0.02
     + CASE WHEN a.language = $2[1] THEN 0.2 ELSE 0 END AS score,
       ts_headline(a.search_config, a.body_text, q.tsq, 'MaxWords=40,MinWords=15,StartSel=<mark>,StopSel=</mark>') AS snippet
FROM kb_articles a
JOIN q ON a.language = q.lang AND a.search_config = q.cfg
LEFT JOIN kb_categories c ON c.id = a.category_id AND c.workspace_id = a.workspace_id
WHERE a.workspace_id = $1 AND a.search @@ q.tsq
  AND <visibility.Apply(a, c)>                       -- 8.3
ORDER BY score DESC, a.id
LIMIT $L * 3;                                        -- then de-dupe by translation_group_id in Go, cut to $L
```
Short-query/no-hit fallback: `WHERE lower(a.title) % lower($3) OR lower(a.title) LIKE lower($3)||'%'` using the trigram GIN. `ts_headline` runs only on the top rows (wrap the ranked query in a subquery with `LIMIT` first, headline in the outer select). p95 target < 100 ms at 20k articles (15-performance-budget; see 11).

**Home popular**: `SELECT article_id, sum(views) FROM kb_article_stats_daily WHERE workspace_id=$1 AND stat_date >= current_date-30 AND channel IN (...) GROUP BY 1 ORDER BY 2 DESC LIMIT 50`, then join articles + visibility, take 8; cached in memory 5 min per `(ws, audience-class, language)` where audience-class = `internal|customer-unscoped|customer-scoped(customer/tier hash)`; recent = index `(workspace_id, language, audience, category_id, published_at desc)` limit 8.

**Stats drain** (`stats/drain.go`, job `kb.stats_flush` every minute via `tick-expiry`-adjacent 1-minute tick `tick-minute` if present, else the same tick):
```sql
WITH batch AS (
  DELETE FROM kb_event_buffer WHERE id IN (SELECT id FROM kb_event_buffer ORDER BY id LIMIT 5000 FOR UPDATE SKIP LOCKED)
  RETURNING workspace_id, article_id, kind, channel, session_hash, created_at::date AS d
), agg AS (
  SELECT workspace_id, article_id, d, channel,
         count(*) FILTER (WHERE kind='view') views,
         count(DISTINCT session_hash) FILTER (WHERE kind='view') uniq,
         count(*) FILTER (WHERE kind='helpful_yes') hy, count(*) FILTER (WHERE kind='helpful_no') hn,
         count(*) FILTER (WHERE kind='search_click') sc, count(*) FILTER (WHERE kind='deflected') df,
         count(*) FILTER (WHERE kind='inserted') ins
  FROM batch GROUP BY 1,2,3,4)
INSERT INTO kb_article_stats_daily AS t (workspace_id, article_id, stat_date, channel, views, unique_viewers, helpful_yes, helpful_no, search_clicks, deflected, inserted_in_replies)
SELECT ... FROM agg
ON CONFLICT (article_id, stat_date, channel) DO UPDATE SET views=t.views+EXCLUDED.views, unique_viewers=t.unique_viewers+EXCLUDED.unique_viewers, ...;
-- then denormalise: UPDATE kb_articles SET view_count = view_count + $v, helpful_yes = helpful_yes + $hy, helpful_no = helpful_no + $hn WHERE id = $1  (one multi-row UPDATE ... FROM (VALUES ...))
```
Runs as `draqen_system` (sets workspace per row only for RLS-bypassing system role; the function is `planning`-schema definer). Helpful flips: the feedback writer inserts buffer rows `helpful_no` and `helpful_yes` with the replaced one negative: kinds only count; for flips the writer inserts `helpful_yes` plus a `helpful_no_undo` -> **simplification**: `kb_event_buffer.kind` additionally allows `helpful_yes_undo`, `helpful_no_undo` (R-4 includes these two values); the drain subtracts them.

**Daily aggregation** (`kb.search_log_aggregate`, `tick-daily`): for yesterday `INSERT INTO kb_daily_stats ... SELECT workspace_id, date, language, channel, count(*), count(*) FILTER (WHERE result_count=0) FROM kb_search_log WHERE created_at >= :d AND created_at < :d+1 GROUP BY ...`, plus `suggestions_shown/deflected/tickets_after_suggestion` from `kb_deflections`. Idempotent upsert; recomputes the last 2 days each run.

**Review-due scan** (`tick-daily`, per workspace at local hour match): `SELECT id, owner_id, review_due_at FROM kb_articles WHERE workspace_id=$1 AND status='published' AND deleted_at IS NULL AND review_due_at <= now() AND review_due_at > now() - interval '7 days'`; emit `kb_article.review_due` with idempotency key `kb_review_due:{id}:{review_due_at}`.

### 8.3 Visibility predicate (single implementation, `visibility/predicate.go`)
```sql
-- params: :mt member_type, :cust customer_id (null ok), :tier tier_id (null ok), :int can_read_internal
a.status = 'published' AND a.deleted_at IS NULL
AND ( a.audience = 'public'
   OR (a.audience = 'customers')
   OR (a.audience = 'internal' AND :int AND :mt = 'internal') )
AND ( :mt = 'internal' OR a.audience <> 'customers' OR (
        (NOT EXISTS (SELECT 1 FROM kb_audience_scopes s WHERE s.workspace_id=a.workspace_id AND s.target_type='article' AND s.target_id=a.id)
         OR EXISTS (SELECT 1 FROM kb_audience_scopes s WHERE s.workspace_id=a.workspace_id AND s.target_type='article' AND s.target_id=a.id
                      AND ((s.scope_type='customer' AND s.scope_id=:cust) OR (s.scope_type='tier' AND s.scope_id=:tier))))
        AND <same two-branch clause for every category in the chain with audience='customers': c.id = ANY(category chain ids)>
     ))
AND ( a.category_id IS NULL OR (c.deleted_at IS NULL AND (c.audience='public' OR c.audience='customers' OR (c.audience='internal' AND :int AND :mt='internal'))) )
```
- The category chain is precomputed as `kb_categories.path`-derived ids: the service loads the viewer's *visible category id set* once per request (cached 60 s per viewer-class, key `(ws, mt, cust, tier, int)`) with one query on `kb_categories` + `kb_audience_scopes` and passes it as `a.category_id = ANY($cats)`; articles with `category_id IS NULL` are internal only. This avoids correlated subqueries on the hot path; the SQL above documents semantics, the implementation is `a.category_id = ANY($visible_categories) AND <article scope clause>`.
- Customer members additionally never get rows whose `audience='internal'` regardless of `:int`.
- Indexes: `kb_audience_scopes (workspace_id, target_type, target_id)` (04) serves the NOT EXISTS; the article scope clause is only evaluated for `audience='customers'` rows.

### 8.4 Transactions, outbox, jobs
- Every state-changing service call = one tx: row lock `FOR UPDATE` on the article (or category), write head + version, `planning_events` row, `outbox` row(s). No external I/O (S3, translation provider) inside a tx: machine translation runs **before** the tx (service call), result then written.
- Jobs (registry): `kb.stats_flush` (1 min), `kb.publish_due` (1 min via `tick-expiry`), `kb.review_due_scan`, `kb.deflection_sweep`, `kb.search_log_aggregate` (all `tick-daily`), `kb.counts_refresh` (debounced 30 s per category chain), `kb.site_full_render` (event driven).
- Idempotency: consumers key on outbox id via `consumer_inbox`; renderer is idempotent (overwrites same keys).

### 8.5 Search config mapping
`kb.search_config_for(lang)`: `en*`→`english`, `es*`→`spanish`, `fr`→`french`, `de`→`german`, `it`→`italian`, `pt*`→`portuguese`, `nl`→`dutch`, `sv`→`swedish`, `ru`→`russian`, else `simple` (CJK falls back to `simple` + trigram; D-F13-5). Stored into `kb_articles.search_config` at write time from `language`.

### 8.6 `draqen_public` read path and no-auth writes (resolves 04 14.1 details)
```
Request -> CloudFront (host H) -> viewer-request Function: lookup slug for H (8.9), set X-Kb-Site: <slug>, rewrite URI to /<slug><uri>
  -> origin: S3 (static HTML)  OR  Lambda Function URL kb-public (OAC SigV4) for /public/v1/kb/* and */search
kb-public:
  1. slug := header X-Kb-Site (set by the CloudFront function; the function URL accepts only CloudFront signed requests so clients cannot forge it)
  2. site := auth.resolve_kb_site(<host>)   // host from header X-Forwarded-Host set by function; cached 60 s in memory; 404 if no row
  3. tx as draqen_public: SELECT set_config('app.workspace_id', site.workspace_id, true)
  4. read via views kb_public_categories / kb_public_articles, kb_public_search, kb_public_redirect
```
Function signatures (migration 084):
```sql
CREATE FUNCTION kb_public_search(ws uuid, q text, lang text, lim int) RETURNS TABLE(article_id uuid, title text, snippet text, path text, language text, score real)
  LANGUAGE sql STABLE SECURITY INVOKER SET search_path = pg_catalog, public;
CREATE FUNCTION kb_public_redirect(ws uuid, lang text, old_path text) RETURNS TABLE(target_path text) ... SECURITY INVOKER;
CREATE FUNCTION kb_public_record_event(events jsonb) RETURNS void  -- [{kind, article_id, language, session_hash(hex)}] max 50; SECURITY INVOKER -> calls auth.kb_record_event
CREATE FUNCTION auth.kb_record_event(events jsonb) RETURNS void
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public;   -- owner draqen_auth
  -- for each item: resolve ws from kb_articles row WHERE id = article_id AND audience='public' AND status='published' AND deleted_at is null; skip unknown; INSERT INTO kb_event_buffer
CREATE FUNCTION kb_public_record_feedback(article uuid, helpful bool, comment text, lang text, session_hash bytea) RETURNS boolean
CREATE FUNCTION auth.kb_record_feedback(article uuid, helpful bool, comment text, lang text, session_hash bytea) RETURNS boolean
  -- validates public+published, UPSERT kb_feedback (unique per viewer/day, channel='public'), INSERT kb_event_buffer helpful_*(+undo), INSERT outbox(kb_feedback.submitted); returns false if article not found
```
`session_hash = HMAC-SHA256(daily_secret(date), ip || '|' || user_agent)`, computed in the Lambda from `CloudFront-Viewer-Address` and `User-Agent`; `daily_secret(date) = HKDF(master_secret_in_secrets_manager, date)`; the IP is never logged or stored; the hash cannot be reversed across days.
Static pages need no DB at request time: the renderer is the only reader for pages (8.7), the Lambda serves only dynamic endpoints (search, feedback, events, redirects on S3 miss).

### 8.7 Public site delivery (renderer, S3, CloudFront)
**Bucket layout** `s3://{kb_public_bucket}/{public_slug}/...`
```
{slug}/index.html                      -> 302 handled by function to default language (or a language chooser if several and no Accept-Language match)
{slug}/{lang}/index.html               home (sections popular/categories/recent per layout)
{slug}/{lang}/{cat path}/index.html    category page (lists subcategories + articles, paginated pages /page/2/ at 50)
{slug}/{lang}/{cat path}/{slug}/index.html   article
{slug}/{lang}/search/index.html        static shell; real search is SSR by Lambda (CloudFront behaviour `/*/search*`)
{slug}/sitemap.xml, sitemap-{lang}-{n}.xml (<= 40,000 URLs each), robots.txt
{slug}/_assets/kb.{hash}.css, kb.{hash}.js, theme.{hash}.css (CSS variables from branding)
{slug}/_media/{file_id}/{filename}     images copied from private storage
{slug}/_meta/render.json               {content_version, rendered_at, pages, hashes}   (private prefix; not served)
```
**Renderer (`render.Renderer`)** consumed from `events-publish`:
```go
type Renderer interface {
  RenderArticle(ctx context.Context, ws, articleID uuid.UUID) (RenderResult, error)  // article page, its category chain pages, home, sitemaps; delete page if no longer public
  RenderCategory(ctx context.Context, ws, categoryID uuid.UUID) (RenderResult, error)
  RenderSite(ctx context.Context, ws uuid.UUID) (RenderResult, error)                // everything + deletion of orphans; used for enable/branding/seo/domain/language changes and republish
}
type RenderResult struct{ Written, Deleted []string; InvalidationPaths []string; ContentVersion int64 }
```
Algorithm `RenderArticle`: (1) resolve site (skip if disabled); (2) read through `draqen_public` views (defence in depth: even a renderer bug cannot read non-public rows); (3) if the article is no longer public/published delete its page (+ translations' alternate links regenerated) and write redirects; (4) `richtext.ToHTML(profile kb_public)`; copy referenced images to `_media/` if not present (`files.CopyToPublic`, content-addressed, `Cache-Control: public, max-age=31536000, immutable`); (5) fill `article.gohtml` with SEO block; (6) re-render the affected category page(s), home page (popular/recent sections), sitemap shard containing the article, and translation siblings (hreflang); (7) `PutObject` with `Content-Type: text/html; charset=utf-8`, `Cache-Control: public, max-age=60, s-maxage=86400, stale-while-revalidate=600`, `ETag` = md5, metadata `x-draqen-version`; skip PUT when body hash equals existing `_meta/render.json` hash; (8) collect invalidation paths.
**Invalidation** (`render/invalidate.go`): paths are `/{slug}/...` (the viewer-request function prefixes URIs with the slug before cache lookup, so cache keys and invalidation paths match). Batch per consumer run (SQS batch up to 25 events or 5 s): dedupe; if > 15 paths, send `/{slug}/{lang}/*` for the touched languages (a wildcard counts as one path); full render sends `/{slug}/*`. At most one CloudFront invalidation call per slug per 10 s (debounced); on `ServiceUnavailable/TooManyInvalidationsInProgress` retry with backoff via queue redelivery. The HTML TTL above (s-maxage 1 day, SWR 10 min) means the invalidation is the primary freshness mechanism; worst-case staleness if invalidation fails = 1 day, therefore failures are alarmed (section 12) and retried 3 times (queue `events-publish` max receives 3 then DLQ).
**Publish latency target**: article visible on public site <= 60 s after `kb_article.published` p95 (queue + render <= 10 s, CloudFront invalidation propagation ~ 30-60 s).
**Pages and SEO (templates `templates/*.gohtml`)**: `<html lang>`, `<title>{article title} | {seo.title}</title>`, meta description (summary else first 160 chars of `body_text`), canonical (`seo.canonical_base` + path, else the site URL actually serving: custom domain if verified else default), `og:title/description/type/url/image` (article first image else `seo.og_image_file_id`), Twitter card, `<link rel="alternate" hreflang>` for each published sibling and `x-default`, `robots` meta from `seo.robots` (`noindex` also sets `X-Robots-Tag: noindex` via S3 object metadata -> response header policy), JSON-LD `Article` (headline, dateModified = published_at of current version, inLanguage) and `BreadcrumbList`; breadcrumbs UI; "Was this helpful?" widget; last updated; related articles (same category top 5 by views); language switcher; skip link; no third-party scripts. `sitemap.xml` is an index when >1 shard; each `<url>` has `<loc>`, `<lastmod>`, `xhtml:link` alternates; includes only public published; excludes when `robots=noindex`. `robots.txt`: `User-agent: *`, `Disallow: /*/search`, `Disallow: /public/`, `Sitemap: https://{host}/sitemap.xml` (`Disallow: /` when noindex).
**Static JS island** (`static/kb.js` <= 5 KB gzip, no framework): search-as-you-type suggest (calls `/public/v1/kb/search`, debounce 250 ms, keyboard navigable listbox), feedback widget (`fetch POST /public/v1/kb/feedback`), view beacon (`navigator.sendBeacon` after 3 s on page), language switcher. Pages work without JS (search form GET to `/{lang}/search?q=`, feedback hidden without JS).
**Theme**: CSS variables `--kb-primary`, `--kb-bg`, `--kb-fg`, `--kb-radius`, `--kb-font` generated from `branding` (03) into `theme.{hash}.css`; logo copied to `_assets/logo.{hash}.{ext}`; dark mode via `prefers-color-scheme` when branding provides dark colours. Contrast checked at render: if primary on white < 4.5:1 the renderer darkens link colour and logs `kb.render.contrast_adjusted`.
**Public Lambda `kb-public`**: ARM Go, 256 MB, reserved concurrency default 50, provisioned 0; routes in 4.2 plus SSR search page and 404/410 pages; timeouts 3 s; DB via RDS Proxy as `draqen_public`; HTTP caching headers: `/search` `public, s-maxage=60`; `/site` `s-maxage=300`; POSTs `no-store`.

### 8.8 Container / on-prem mode
`cmd/kb-public` runs as a normal HTTP server; `cmd/kb-render` and the `public-site` consumer write to a local directory or MinIO bucket instead of S3; a Caddy/nginx sidecar serves the directory with the same URL rules (prefix = slug via host map file `hosts.map` generated by the renderer), TLS by Caddy on-demand (`ask` endpoint = `GET /public/v1/kb/domain-check?host=`, answers 200 only for verified domains). Invalidation is a no-op (reverse proxy cache keyed on mtime, 60 s TTL). Same templates and tests.

### 8.9 Custom domain and CloudFront topology
- One CloudFront distribution `kb-public` (multi-tenant capable): alternate domain `*.kb.<root>` (wildcard ACM cert in us-east-1) for default sites. **Custom domains**: CloudFront **multi-tenant distribution (SaaS Manager)** — each verified custom domain is a "distribution tenant" with an ACM-managed certificate validated via the customer's CNAME (to `<slug>.kb.<root>`). Tenant create/delete is performed by the site service (`site.verify_domain`) using the CloudFront API; failure -> `domain_status='failed'` with detail. Fallback if SaaS Manager is unavailable in the region/account: customers point CNAME to a shared dedicated distribution with our own cert issuance (ACME DNS-01 per tenant) — documented as the D-F13-2 alternative; not built in v1.
- Viewer-request CloudFront Function (JS, < 10 KB): `host = request.headers.host.value`; if endsWith `.kb.<root>` then slug = left label else `slug = kvs.get(host)` (CloudFront KeyValueStore `kb-domains`, updated on verify/remove, eventual < 1 min); no slug -> 404 response; set header `x-kb-site`, `x-forwarded-host`; rewrite `request.uri` to `/{slug}{uri}` (adds `index.html` for directory-style paths); redirect `http->https` is done by viewer protocol policy.
- Cache policy: key = URI + `Accept-Language`? **No** (language routing is URL based; `/` redirects by `Accept-Language` in the function using a 302 with `Vary` not needed because the 302 is not cached: `Cache-Control: no-store`).
- Behaviours: default -> S3 origin (OAC, bucket private); `/public/v1/kb/*` and `/*/search*` -> Lambda function URL origin (OAC); response headers policy adds `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Content-Security-Policy: default-src 'self'; img-src 'self' data:; script-src 'self'; style-src 'self'; frame-ancestors 'none'` (templates avoid inline scripts/styles), HSTS.
- WAF (Web ACL on the distribution): AWS managed `AmazonIpReputationList` + `CommonRuleSet` (count first), rate-based rules from RULE-34; geo/block lists configurable per instance.
- Cost levers: HTML s-maxage 1 day, immutable assets/media, search cached 60 s.

### 8.10 Customer-facing API caching
Authenticated reads return `ETag` (article `etag`) and `Cache-Control: private, max-age=60`; `GET /kb/categories` and `/kb/home` are in-memory cached 5 min per viewer class; invalidated by `kb_*` events (process-local + short TTL; correctness never depends on invalidation because of the predicate in SQL).

---

## 9. UI design

Feature folder `src/features/kb/` (React 19 + RTK, inside the Shadow DOM root, ADR-003/012). Public-site templates are server-rendered Go templates (not React; section 9.6).

```
src/features/kb/
  routes.tsx                      // lazy routes, prefetch on hover
  api/kbApi.ts                    // RTK Query endpoints (non-synced server-driven)
  store/kbCategoriesSlice.ts      // createEntityAdapter fed by sync engine (tree is small)
  store/kbHeadersSlice.ts         // recent/favourite/opened article headers (LRU 200)
  authoring/ArticleListPage.tsx ArticleListFilters.tsx ArticleRow.tsx
  authoring/ArticleEditorPage.tsx EditorHeader.tsx ArticleMetaPanel.tsx ReviewBar.tsx
  authoring/PublishDialog.tsx ScheduleDialog.tsx AudienceScopePicker.tsx
  authoring/VersionDrawer.tsx VersionDiffView.tsx TranslationsPanel.tsx NewTranslationDialog.tsx
  authoring/CategoryAdminPage.tsx CategoryTree.tsx CategoryForm.tsx
  insights/FeedbackInbox.tsx SearchGapsPage.tsx KbOverviewPage.tsx ArticleStatsPanel.tsx
  site/PublicSiteSettingsPage.tsx DomainSetupCard.tsx SeoForm.tsx SitePreview.tsx
  customer/KbHomePage.tsx KbSearchPage.tsx KbCategoryPage.tsx KbArticlePage.tsx ArticleFeedback.tsx LanguageSwitcher.tsx
  shared/KbSearchBox.tsx KbDeflectionPanel.tsx KbPicker.tsx AudienceBadge.tsx StatusBadge.tsx
  hooks/useKbSearch.ts useKbShortcuts.ts useAutosave.ts
  i18n/kb.en.json
```

### 9.1 Routes and shell integration
| Route | Who | Page |
|---|---|---|
| `/kb` , `/kb/c/*path` , `/kb/a/:lang/*path`, `/kb/search?q=` | customer shell item "Knowledge base" and internal users | customer views |
| `/admin/kb` (nav "Knowledge base" in Admin or main sidebar for `kb.author`) | `kb.author/review/publish` | authoring list |
| `/admin/kb/new`, `/admin/kb/articles/:id` | author | editor |
| `/admin/kb/categories` | `kb.category.manage` | categories |
| `/admin/kb/feedback`, `/admin/kb/gaps`, `/admin/kb/analytics` | `kb.feedback.read` | insights |
| `/admin/kb/site` | `kb.public_site.manage` | public site settings |
Customer shell (R11.5): only `/kb*` routes exist for customers; the server rejects other KB endpoints.

### 9.2 Authoring UI
**ArticleListPage** props: none (route params/query). State from URL (`status`, `audience`, `category`, `language`, `owner`, `review_due`, `q`). Columns: title (+ translation chips by language), audience badge, status/draft-state badge, category, owner, updated, review due, views, 👍/👎 ratio. Virtualised list (fixed 44 px rows), keyset paging `after`, server-driven (`GET /kb/articles`; not in sync store because up to 20k). Tabs: All, My drafts, In review (reviewers' queue), Scheduled, Needs review (overdue), Needs translation (selects target language). States: loading skeleton first load only, empty ("No articles yet" + New article CTA), error with retry, forbidden (no `kb.author|review|publish` -> 403 page), offline (read cached first page from IndexedDB `kb_article_headers`, create disabled with tooltip). Bulk (multi-select with `X`): change category, owner, audience (needs `kb.publish`), archive; each applied as individual PATCH with progress toast and Undo.

**ArticleEditorPage** layout: left editor (title input + shared rich-text editor, profile `kb` = headings 1-4, lists, code, table, callout, images, links, no mentions/issue chips/embeds), right collapsible meta panel (status, audience + scopes, category, slug (auto from title until edited), tags, owner, review due, summary (300 counter), language + translations). Header: status badge, autosave indicator ("Saved 3 s ago", "Saving...", "Offline: queued"), buttons contextual: **Save version** (`Mod+S`), **Submit for review** (`Mod+Shift+Space R`), **Publish** (`Mod+Shift+Space P`, opens PublishDialog: now/schedule, gate failures listed with field links), **Preview** (opens `?view=draft` rendering with public template CSS in an iframe-less shadow section), history, more (unpublish, archive, delete, duplicate). `ReviewBar` appears for reviewers: Approve / Request changes (comment required). Gates from `422 gate_failed` shown in a dialog listing `gate.missing[]` with jump links; the user fixes and re-clicks (same PATCH retry pattern).
- Autosave: debounce 1.5 s after last change and on blur; `PATCH` with `expected_version`; mutation queue in IndexedDB (ADR-012 offline); on `409`, show banner "Someone changed this article" with Reload / Compare (diff of server draft vs local via `VersionDiffView`); never silently overwrite.
- Optimistic: metadata edits apply locally at once and roll back with toast on failure; publish is **not** optimistic (server gates) but the button shows an inline spinner < 100 ms feedback and the status badge flips on success.
- Locking/collision: soft presence line "Alice is editing (3 min ago)" from the draft row's `author_id/updated_at` (no CRDT); last-write-wins with version check.
- **VersionDrawer** lists versions (number, state chip, author, time, change note); select two for `VersionDiffView` (block-level highlights, side by side on >= 1024 px, unified below); "Restore as draft" -> confirm -> `POST .../restore`.
- **TranslationsPanel**: table of enabled languages (`kb_sites.enabled_languages` ∪ languages in use) with status per language (missing, draft, machine draft, in review, published, stale) and actions (Create blank / copy / Machine translate (needs `translation`; badge "Plus")); machine drafts show banner "Machine translated: review before publishing" and block Publish until a reviewer approves.
- **CategoryAdminPage**: tree with drag-and-drop reorder/reparent (pointer capture, keyboard alternative: `Alt+Shift+Up/Down` reorder, `Alt+Shift+Left/Right` reparent per 08), inline rename, audience select, scopes picker, article counts, per-language switch. Delete flow with move-articles dialog.
- **AudienceScopePicker**: multi-select of customers (search `GET /customers`) and tiers; chips; "All customers" when empty; warning when audience is not `customers`.
- **Insights**: `FeedbackInbox` (negative with comments first; filters; "Mark handled", open article), `SearchGapsPage` (table normalized query, count, last seen, "Create article" opens editor prefilled title = example query), `KbOverviewPage` (KPIs: searches, no-result %, deflection rate, helpful ratio; top articles; worst rated; date range; charts use the dashboard chart component), `ArticleStatsPanel` in editor sidebar (30-day views, helpful, deflected, inserted).
- **PublicSiteSettingsPage**: enable toggle (needs `kb_public`, else upsell card), slug + default URL, `DomainSetupCard` (enter domain -> shows TXT and CNAME records with copy buttons -> Verify button; status chip pending/verified/failed with detail), languages, SEO form (title <= 70, description <= 160 with counters, OG image upload, robots), layout sections (drag order, toggle search), live preview (renders the real template server-side via a `preview` flag of republish? **uses** `GET /kb/public-site` data to draw a lightweight mock, not the real render), "Republish site" button (rate limited), last render time/errors.

### 9.3 Customer and agent reading UI
- **KbHomePage**: hero search (`KbSearchBox`, autofocus, `/`), popular, categories grid with counts and icons, recent. Data `GET /kb/home` (+ categories from sync store). Skeletons only on first-ever load; cached afterward.
- **KbSearchBox**: type-ahead (debounce 150 ms; local filter over cached category/article headers for instant results of titles previously seen, server `GET /kb/search` confirms), keyboard: `Up/Down`, `Enter`, `Esc`; result click calls `POST /kb/search/{query_id}/click`; empty results show "No results" + "Create a ticket" CTA for customers (also logs gap).
- **KbArticlePage**: breadcrumbs, title, last updated, body (rendered by the shared read-only rich-text renderer with the `kb_customer` profile), `LanguageSwitcher` (uses `translations[]`), `ArticleFeedback` (👍/👎, optional comment textarea after 👎 or after click "Add comment", thanks state; stored per day; announces to screen readers via `aria-live`), "Still need help? Create a ticket" (prefilled title = article title), related articles. Agents see an extra toolbar: Edit (if `kb.author`), Copy link, Insert in reply (when opened from composer context).
- States: loading (skeleton first time), 404 "Article not found or you do not have access" (no existence leak between audiences), forbidden never shown (404 used), error retry, offline (show cached article if opened before, else banner).
- **KbDeflectionPanel** (exported; props `{ title: string; description?: string; language: string; onSolved(articleId): void; onDismiss(): void; disabled?: boolean }`): used by the customer New ticket form (issue-create UI). Behaviour: when `title.split(/\s+/).length >= 3 || title.length >= 12`, debounce 400 ms, `GET /kb/suggest`; renders up to 5 cards (title, snippet, "Open" in a new tab/side panel); for each article panel shows "This solved my problem" button -> `POST /kb/deflections/{id}/outcome {solved}`, then calls `onSolved` (form shows success, clears draft, no ticket created) and offers "No, create my ticket" otherwise; panel collapses on submit; passes `deflection_id` to the ticket-create request header `X-Draqen-Deflection` consumed by `Deflection.MarkTicketCreated`. Empty state: renders nothing (never shows a "no suggestions" box). Error: silent (never blocks ticket creation). Reduced motion: no slide, fade only.
- **KbPicker** (exported to the agent composer; props `{ issueId: string; commentVisibility: 'internal'|'external'; onInsert(doc: ProseDoc, article: {id:string;title:string}, mode:'link'|'excerpt'): void; onClose(): void }`): command-menu style popover opened by `Mod+Shift+Space K` in the composer or toolbar button "KB"; search over `GET /kb/search?channel=agent&include_internal=true` (internal results flagged with lock icon; disabled with tooltip when `commentVisibility='external'`), preview pane, `Enter` inserts link, `Shift+Enter` inserts excerpt; after the comment is created the composer calls `POST /kb/articles/{id}/insertions`.

### 9.4 Sync store, local indexes, mutations
| Entity / store | Read | Write | Notes |
|---|---|---|---|
| `kb_categories` (sync entity, tree for viewer's audience) | bootstrap + deltas (`kb_category.*`) | admin mutations optimistic (rename, audience, move) with rollback | local filter/sort, tiny |
| `kb_article_headers` (cache, LRU 200, not bootstrapped) | filled by search/list/open | none | used for instant search suggestions and recents |
| Authoring list, article body, versions, feedback, gaps, analytics | RTK Query (server-driven, `after` cursor) | via RTK mutations | not synced wholesale (20k scale) |
| Drafts in progress | IndexedDB queue `kb_draft_mutations` (per article id) | autosave replay on reconnect | offline edits survive reload |
Server fallbacks: everything beyond categories/headers is server-side. Customer scope is small; the server decides content (no client filtering).

### 9.5 Keyboard shortcuts (reference `08-keyboard-shortcuts.md`; proposals added to the doc by the integrator)
| Keys | Action | Scope |
|---|---|---|
| `G` then `K` | Go to Knowledge base (customer shell and internal) | global |
| `/` | Focus KB search (customer pages) | KB customer |
| `N` | New article | authoring list |
| `Mod+S` | Save version (snapshot) | editor |
| `Mod+Shift+Space R` | Submit for review | editor |
| `Mod+Shift+Space P` | Publish dialog | editor |
| `Mod+Shift+Space K` | KB picker (insert article) | issue composer |
| `E` | Edit current article | customer article (agents) |
| `Alt+Shift+Up/Down/Left/Right` | reorder/reparent category | category tree (08 reuse) |
| `J/K`, `Enter`, `X` | list navigation, open, select | lists (08) |
All shortcuts are listed in the command menu (`Mod+K`) as "KB: ..." commands and shown in `Mod+/`.

### 9.6 Public site templates (server-rendered)
Go `html/template` files embedded in `internal/kb/render/templates/`: `base.gohtml`, `home.gohtml`, `category.gohtml`, `article.gohtml`, `search.gohtml`, `notfound.gohtml`, partials `header`, `footer`, `breadcrumbs`, `article_card`, `feedback`, `lang_switch`, `seo`. CSS `static/kb.css` (<= 14 KB gzip, mobile first, system font stack unless branding font, CSS variables), JS `kb.js` (<= 5 KB gzip). Targets: LCP < 1.5 s on 4G (static from edge), CLS 0, Lighthouse a11y >= 95, SEO >= 95, no layout JS. Responsive: single column <= 640 px; sidebar category nav appears >= 1024 px. Accessibility: landmarks, skip link, `h1` once per page, focus-visible, listbox pattern for search suggestions, `aria-live` feedback confirmation, contrast >= 4.5:1, `prefers-reduced-motion` and `prefers-color-scheme`, language attribute and `dir=rtl` for `ar`, `he`, `fa`, `ur`. i18n of template chrome strings uses the `kb.public.*` key set (bundle per language embedded; missing key falls back to `en`).

### 9.7 Accessibility, responsive, smoothness (ADR-012)
- Interactions local-first < 100 ms (category tree, search box local suggestions, optimistic metadata). Animations 120-180 ms transform/opacity; `prefers-reduced-motion` respected.
- Lists virtualised; editor lazy-loaded chunk (shared editor bundle, KB-specific code <= 40 KB gzip), authoring routes prefetched on hover of the nav item.
- Keyboard-complete: every action has a shortcut or command-menu entry; focus returns to the invoking control after dialogs; roving tabindex in lists and category tree (`treeitem` roles with `aria-expanded`, `aria-level`).
- Responsive: customer pages usable from 320 px; authoring editor stacks the meta panel as a bottom sheet below 900 px; diff view unified on narrow screens. PWA offline per `responsive-pwa.md`: cached customer pages readable offline.
- Shadow DOM: portals (popovers, dialogs, toasts) mount inside the module's shadow root; global shortcuts handled by the single `KeymapProvider` using `composedPath()`; the editor's contenteditable ignores shortcuts except marked ones; no `document.*` queries; CSS via adopted stylesheets; fonts not loaded from host.

### 9.8 i18n keys (UI; `kb.en.json`, pseudo-locale tested)
`kb.nav.title`, `kb.list.title`, `kb.list.empty`, `kb.list.tab.all|mine|review|scheduled|overdue|needs_translation`, `kb.status.draft|in_review|published|archived|scheduled|changes_requested|approved`, `kb.audience.public|customers|internal`, `kb.audience.help`, `kb.editor.title_placeholder`, `kb.editor.saved|saving|offline_queued|conflict`, `kb.editor.save_version`, `kb.editor.submit_review`, `kb.editor.publish`, `kb.publish.now|schedule|gate_failed`, `kb.review.approve|request_changes|comment_required`, `kb.versions.title|restore|compare|empty`, `kb.translations.title|create_blank|create_copy|create_machine|machine_banner|stale`, `kb.category.*`, `kb.scopes.*`, `kb.site.*` (enable, domain, dns, verify, seo, layout, republish), `kb.feedback.question|yes|no|comment_placeholder|thanks`, `kb.search.placeholder|no_results|create_ticket`, `kb.deflection.title|solved|not_solved|create_my_ticket`, `kb.picker.*`, `kb.insights.*`, `kb.error.*` (RULE-37), `kb.public.*` (public template strings: `search`, `popular`, `recent`, `categories`, `helpful_question`, `last_updated`, `related`, `breadcrumb_home`, `not_found`, `language`).

---

## 10. Work units

Sizes S ≤ 0.5 d, M ≈ 1-2 d, L ≈ 3-4 d. "Parallel with" lists units that can run at the same time after dependencies.

| ID | Title | side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| KB-01 | DB additions + public functions | infra | `db/migrations/kb/082_kb_f13_additions.sql`, `083_kb_event_buffer.sql`, `084_kb_public_functions.sql`, `085_kb_slug_redirects.sql` | 04 migrations 16-17, 05 tiers | migrations apply on empty and populated DBs; RLS tests pass; `draqen_public` cannot SELECT any table directly; `kb_public_search` returns only public+published; R-1..R-10 present | M | KB-02, KB-03 |
| KB-02 | Contracts + OpenAPI conformance harness | docs | `contract/kb.yaml`, `contract/kb-public.yaml`, `internal/kb/contract_test.go` | none | specs lint clean (`spectral`), every handler registered in router appears in spec (test fails otherwise) | S | KB-01, KB-03 |
| KB-03 | Rich text helpers (HTML profile, excerpt, diff, text) | api | `internal/richtext/service_html.go`, `service_html_block.go`, `service_html_inline.go`, `service_excerpt.go`, `service_excerpt_clip.go`, `service_excerpt_strip.go`, `service_diff.go`, `service_slug.go`, `service_text.go` (+tests; flat names because `internal/richtext` is a module for the file-name lint) | F07 schema | `ToHTML(Doc, HTMLOptions)` with the `kb_public` profile strips mentions/embeds/scripts, golden tests with 40 fixtures incl. XSS vectors; `Excerpt` honours max blocks/heading anchor; `Diff` block-level | M | KB-01, KB-02 |
| KB-04 | Visibility predicate + viewer + search config | api | `internal/kb/visibility/predicate.go`, `viewer.go`, `internal/kb/slug.go`, `internal/kb/errors.go`, `internal/kb/model.go` | KB-01 | table-driven tests for all matrix cells of section 6 (incl. scoped customers/tiers, category chains, stubs); static test RULE-18 | M | KB-05 |
| KB-05 | Category service + API | api | `internal/kb/category/*.go`, `internal/kb/http/categories_*.go` | KB-01, KB-04 | RULE-14/15 pass; path/depth rewrite of descendants; events emitted; keyset/validation per contract | M | KB-06 |
| KB-06 | Article create/update/get/list/delete/restore | api | `internal/kb/article/{create,update,get,list,delete,restore}.go`, `internal/kb/http/articles_*.go` | KB-04, KB-05 | RULE-1,2,11,12,16 pass; `expected_version` 409 returns current object; slug rules; list filters/indexes used (EXPLAIN test) | L | KB-07 |
| KB-07 | Review, publish gates, schedule, unpublish/archive, due job | api | `internal/kb/article/{submit_review,review,gates,publish,schedule,unpublish,archive,mark_reviewed}.go`, `internal/kb/jobs/publish_due.go`, `internal/kb/jobs/review_due.go` | KB-06 | RULE-4..10 pass; `gate_failed` payload shape; scheduled publish fires within 90 s in integration test; failure path emits `publish_failed` | L | KB-08 |
| KB-08 | Versions, diff, restore | api | `internal/kb/article/versions.go`, `internal/kb/http/versions_*.go` | KB-06, KB-03 | retention (published + last 20 drafts) job-tested; restore never publishes; diff matches golden | M | KB-07 |
| KB-09 | Audience scopes (articles+categories) | api | `internal/kb/article/scopes.go`, `internal/kb/scopes/category_scopes.go`, `internal/kb/consumers/scopes.go` | KB-04..06 | scopes rejected unless audience customers; customer merge rewrites scope ids; trigger prevents cross-tenant ids | S | KB-10 |
| KB-10 | Reader APIs: search, suggest, home, resolve, click, language resolution | api | `internal/kb/read/*.go`, `internal/kb/http/read_*.go` | KB-04, KB-06 | RULE-18..23, 27 pass; p95 search < 100 ms at 20k articles (perf test); fallback trigram; de-dup by group | L | KB-09, KB-11 |
| KB-11 | Feedback, deflection, search log, gaps, analytics, stats buffer + drain | api | `internal/kb/feedback/*.go`, `internal/kb/deflect/*.go`, `internal/kb/stats/*.go`, `internal/kb/jobs/{deflection_sweep,search_log_aggregate}.go`, `internal/kb/http/feedback_*.go` | KB-01, KB-04 | RULE-21,22,25,26 pass; drain idempotent and bounded (5,000 rows/run); flip votes net counts correct; redaction regex tests | L | KB-10 |
| KB-12 | Insert in reply | api | `internal/kb/article/insert.go`, `internal/kb/http/insert_*.go` | KB-10, KB-03 | RULE-24, RULE-40; stats `inserted_in_replies` increments; event emitted | S | KB-13 |
| KB-13 | Translations (blank/copy/machine) + stale consumer | api | `internal/kb/article/translations.go`, `internal/kb/consumers/translation_stale.go`, `internal/kb/http/translations_*.go` | KB-07, F11 | RULE-28; machine path uses mock translator in tests; `translation_stale` event; usage metered; 429 on budget | M | KB-12 |
| KB-14 | Site settings, domain verification, CloudFront tenant/KVS sync | api | `internal/kb/site/*.go`, `internal/kb/http/site_*.go` | KB-01 | RULE-32,33; DNS checker with injected resolver tested; KVS/tenant client behind interface with fake; audit rows | M | KB-15 |
| KB-15 | Renderer + templates + S3/invalidation | api | `internal/kb/render/*.go`, `internal/kb/render/templates/*.gohtml`, `internal/kb/render/assets/kb.css`, `internal/kb/render/assets/kb.js` | KB-01, KB-03, KB-14 interfaces | RULE-39; golden HTML tests; sitemap sharding (40k); hreflang; JSON-LD valid; invalidation batching test; render idempotent | L | KB-16 |
| KB-16 | `kb-public` origin (Lambda + HTTP) and consumers wiring | api | `internal/kb/public/*.go`, `cmd/kb-public/main.go`, `cmd/kb-render/main.go`, `internal/kb/consumers/public_site.go`, `internal/kb/consumers/counts.go` | KB-01, KB-15 | role isolation tests; `X-Kb-Site` only trusted when signed request; session hash correct; 429 behaviours; consumer lag < 10 s | L | KB-15 |
| KB-17 | Edge infra (CDK) | infra | `infra/cdk/kb_public_stack.ts` (CloudFront, Function, KVS, S3+OAC, WAF, Lambda URL OAC, ACM, SaaS Manager tenants), `infra/cloudfront/kb_viewer_request.js` | KB-16 contract | `cdk synth` + cfn-lint clean; function unit-tested (host->slug, rewrite, redirect); smoke test hits staging | L | KB-18 |
| KB-18 | On-prem renderer/serve adapter | infra | `internal/kb/onprem/fs_store.go`, `deploy/onprem/caddy/Caddyfile.kb`, `internal/kb/onprem/domain_check.go` | KB-15 | same golden tests with FS backend; Caddy on-demand TLS ask endpoint works | M | KB-17 |
| KB-19 | UI: shared pieces, API client, store slices, i18n, routes | ui | `src/features/kb/{routes.tsx,api/kbApi.ts,store/*,i18n/kb.en.json,shared/*}` | KB-02 | typed client generated from spec; slices fed by sync engine; pseudo-locale renders | M | KB-20, KB-22 |
| KB-20 | UI: authoring list, editor, publish/schedule/review, versions, translations | ui | `src/features/kb/authoring/*`, `src/features/kb/hooks/useAutosave.ts` | KB-19, API KB-06..08, 13 | autosave 409 flow; gates dialog; keyboard flow end to end; offline queue replay; component tests per state | L | KB-21 |
| KB-21 | UI: categories admin + scope picker | ui | `src/features/kb/categories/*.tsx` | KB-19, KB-05, KB-09 | drag/keyboard reorder; optimistic rollback; a11y tree roles | M | KB-20 |
| KB-22 | UI: customer/agent reading views, deflection panel, KB picker | ui | `src/features/kb/customer/*`, `src/features/kb/hooks/useKbSearch.ts`, `src/features/kb/hooks/useKbShortcuts.ts` | KB-19, KB-10..12 | search box local-first; deflection debounce/behaviour; picker disables internal in external; shortcuts registered | L | KB-20 |
| KB-23 | UI: insights + public site settings | ui | `src/features/kb/insights/*`, `src/features/kb/site/*` | KB-19, KB-11, KB-14 | gap -> create-article flow; domain setup states (pending/verified/failed); entitlement upsell state | M | KB-22 |
| KB-24 | Fixtures, seed, mocks | docs | `testdata/kb/seed.sql`, `testdata/kb/articles/*.json`, `src/features/kb/mocks/handlers.ts` (MSW), `cmd/seed/kb.go` | KB-01 | seeds 3 customer orgs/tiers, 60 articles in en/es/fr, all audiences, scopes; load seed of 20k articles for perf | S | all |
| KB-25 | Contract, security and integration tests | api | `internal/kb/tests/{contract,visibility,isolation,publicpath,idor}_test.go` | KB-06..16 | all section 11 scenarios automated; tenant-isolation fuzz passes | L | KB-26 |
| KB-26 | E2E (Playwright) + a11y + perf | ui | `e2e/kb/*.spec.ts`, `e2e/kb/public-site.spec.ts`, `perf/kb/search.k6.js` | KB-20..23, KB-17 | scenarios in section 11 green on staging stack (Floci for AWS); axe zero serious; budgets met | M | KB-25 |
| KB-27 | Docs and runbooks | docs | `docs/runbooks/kb-public-site.md`, `docs/user/kb.md` | all | domain setup guide, invalidation troubleshooting, limits | S | none |
| KB-28 | Review-required gate and setting wiring | api | `internal/kb/article/review_gate.go`, `internal/kb/article/review_gate_test.go`, `internal/kb/http/settings_review.go` | KB-08, KB-06 | RULE-41: with `kb.require_review=false` publish without review succeeds; with true publish needs approved + unedited draft by a non-author (422 `kb.review_required`); scheduled and translation publish obey it; self-approval refused for admin; toggle audited | M | KB-29 |
| KB-29 | Plus-plan entitlement mapping for kb and kb_public | api | `internal/kb/entitlement/plus_gate.go`, `internal/kb/entitlement/plus_gate_test.go` | KB-01 | RULE-42: Free/Pro -> 402 with `upgrade_hint='plus'`; Plus/Enterprise allowed; downgrade makes authoring read-only and switches the public site off; contract test against plan matrix fixture | S | KB-28 |
| KB-30 | UI: review setting and plan gate states | ui | `src/features/kb/review-settings/{KbReviewSetting,AffectedDraftsHint}.tsx`, `src/features/kb/review-settings/UpgradeToPlusState.tsx`, `e2e/kb-review/review_switch.spec.ts` | KB-19, KB-28, KB-29 | switch with affected-draft count; editor shows/hides "Request review"; upgrade state for Free/Pro with plan name; keyboard and axe clean; e2e covers on/off publish path | S | KB-28 |

Critical path: KB-01 → KB-04 → KB-06 → KB-07 → KB-15 → KB-16 → KB-17 → KB-26. UI can start on mocks after KB-02.

---

## 11. Test plan

**Unit**: slugify (unicode, collisions, reserved), visibility matrix (every cell of 6; scoped by customer vs tier vs both; category-chain scopes; stub with null customer/tier), gate evaluation (each gate pass/fail), review state machine (four-eyes, invalidate on edit), `search_config_for`, search-log redaction (emails, 16-digit numbers), session-hash derivation (stable within a day, different across days), sitemap sharding at 40,001 URLs, HTML sanitiser (40 XSS vectors), category path rewrite, fractional `sort_key` moves, drain upsert math (including vote flips).

**Contract (OpenAPI conformance)**: every operation of `contract/kb.yaml` and `kb-public.yaml` exercised with schemathesis-style validation; each error code (`forbidden`, `conflict`, `gate_failed`, `entitlement_required`, `ratelimited`, `cost_exceeded`) produced at least once with correct schema; pagination keyset determinism; `expected_version` behaviours; `Idempotency-Key` replay returns same body and no second event.

**Integration (Floci / docker: Postgres 16, S3, SQS, CloudFront stubbed by interface fakes)**
1. Publish public article: outbox -> consumer -> S3 object exists with correct headers within 10 s; invalidation call batched; unpublish removes object and issues 404 from origin.
2. Scheduled publish at +2 min fires; gate failure at fire time (category audience narrowed meanwhile) clears schedule, emits `kb_article.publish_failed`.
3. Translation: machine draft cannot publish until approved by another user; stale flag after source republish.
4. Deflection: suggest -> solved -> metrics (`kb_daily_stats` after aggregation); suggest -> ticket created sets `ticket_created`; sweeper abandons after 24 h (time-travel).
5. Feedback flip within a day nets counters correctly after drain; second day creates a new row.
6. Custom domain flow with fake DNS: pending -> verified -> KVS updated -> function resolves; remove domain -> 404 within 1 min.
7. Plan lapse: removing `kb_public` turns the site off and deletes/invalidates objects.
8. Customer merge rewrites audience scope ids; archived tier keeps scopes.
9. Retention: drafts beyond 20 purged, published kept; trash purge after 90 d.
10. Slug change writes redirect; public origin returns 301 chain depth 1.

**Security**
- Tenant isolation: two workspaces with identical slugs/ids patterns; every authenticated endpoint tested with a token of workspace B against workspace A ids -> 404 (not 403).
- Visibility/IDOR: customer of org X requests scoped article of org Y by id, by slug, by search, by suggest, by `home.popular`, by `insert`, by `translations` list, by `stats` -> never visible, same status/timing as nonexistent; internal article id as customer -> 404; guest member behaviours; draft view as non-author -> 404.
- Public path: `draqen_public` direct SQL attempts (SELECT from `kb_articles`, set GUC to foreign workspace, UPDATE) denied or limited to public published rows of that workspace; `kb_public_record_*` with article id from another workspace is ignored; forging `X-Kb-Site`/`X-Forwarded-Host` directly against the Lambda URL without CloudFront signature -> 403; request with unknown host -> 404.
- Injection: SQL (search `q` with `'`, `\`, tsquery operators `&|!:*`, very long strings), stored XSS in article HTML, feedback comments, titles in `<title>`, JSON-LD breakout (`</script>`), open redirect via slug redirect target, path traversal in `/_media/`, SSRF none (no URL fetch).
- Rate limit: WAF rule tests in staging (burst 700 requests -> 429); app-level duplicate feedback.
- Secrets: `session_hash` unreadable by tenants (RLS: `kb_feedback.session_hash` selected only by definer functions; API omits it).

**Performance** (budget `15-performance-budget.md`)
- Seed 20k articles, 10 languages mix: `GET /kb/search` p95 < 100 ms server time (1 req/s sustained 50 users), `GET /kb/home` p95 < 80 ms cached/150 ms cold, authoring list first page p95 < 120 ms, publish tx p95 < 150 ms, drain 5,000 rows < 1 s.
- Public: cached HTML TTFB < 80 ms from edge (synthetic), uncached S3 origin < 300 ms, `kb-public` search Lambda p95 < 250 ms warm, cold start < 400 ms (ARM Go).
- Render: full render of 5,000 public articles < 3 min single worker; incremental article render < 2 s.
- UI: search box response to keystroke local < 50 ms; editor route interaction INP < 100 ms; KB bundle (feature chunk excluding shared editor) <= 90 KB gzip.

**Accessibility**: axe on all KB routes and each public template (zero serious/critical); keyboard-only script for authoring (create, review, publish), customer search, feedback; screen-reader labels for feedback live region; focus management in dialogs; reduced-motion; 200% zoom/320 px reflow; RTL fixture (`ar`) for the public site.

**i18n pseudo-locale**: UI strings render with `[!! ... !!]` expansion without truncation in editor header, list, dialogs; public templates in `en`, `es`, `ar` (RTL), with missing-key fallback to `en`; dates/numbers via locale; sitemap/hreflang correct for `pt-BR`.

**Migration tests**: apply 080-085 on empty DB and on a DB with 100k rows (additions are expand-only, `CREATE INDEX CONCURRENTLY`), rollback script for 082-085, RLS enabled and forced on `kb_event_buffer` exceptions documented, `kb_slug_redirects` tenant policy.

**E2E (Playwright)**: (a) author creates, requests review, reviewer approves, publisher publishes public article, anonymous visitor sees it on the public site (staging) with correct title/meta; (b) customer in tier Gold sees tier-scoped article, customer in tier Basic does not; (c) customer types a ticket title, sees suggestion, clicks solved, no ticket exists; (d) agent inserts article excerpt in a reply, customer receives it; (e) feedback thumbs down with comment appears in inbox, mark handled; (f) no-result search appears in gaps, create article from gap; (g) translation machine draft -> review -> published, language switcher works; (h) custom domain setup states (mocked DNS).

---

## 12. Observability

**Structured log fields** (all): `request_id, workspace_id, user_id (omitted on public), member_type, route, kb.article_id, kb.audience, kb.language, kb.action`. Public origin logs additionally `site_slug, host, cache_status` (from CloudFront header), never IP/UA; search logs never contain the query text outside `kb_search_log` (logged as `query_hash`).

**Metrics** (Prometheus/CloudWatch EMF): `kb_search_duration_seconds{channel}`, `kb_search_no_result_total{channel}`, `kb_publish_total{audience}`, `kb_publish_gate_failed_total{rule}`, `kb_scheduled_publish_lag_seconds`, `kb_render_duration_seconds{kind}`, `kb_render_pages_written_total`, `kb_invalidation_requests_total{result}`, `kb_publish_to_visible_seconds` (event time -> invalidation completed), `kb_public_requests_total{route,status}`, `kb_public_ratelimited_total`, `kb_event_buffer_depth`, `kb_stats_drain_duration_seconds`, `kb_deflection_total{outcome}`, `kb_translation_chars_total`, `kb_visibility_denied_total{reason}` (count of 404s from predicate for existing ids, sampled), `kb_site_domain_status{status}`.

**Traces**: spans `kb.search`, `kb.visibility.categories`, `kb.publish.tx`, `kb.render.article`, `kb.render.s3.put`, `kb.invalidate`, `kb.public.search`; attribute `workspace_id` (hashed on public).

**Alarms**: public origin 5xx > 1% 5 min; `kb_publish_to_visible_seconds` p95 > 120 s for 10 min; `events-publish` DLQ depth > 0; invalidation failures > 5 in 10 min; `kb_event_buffer_depth` > 100k or drain lag > 10 min; search p95 > 250 ms 10 min; WAF block spike (> 10x baseline); S3 4xx on `_media` > 5%; certificate/tenant `failed` count > 0 for > 1 h; `kb_scheduled_publish_lag_seconds` > 300.

**Dashboards**: "KB delivery" (requests, cache hit ratio, latency by route, WAF blocks, render queue, invalidations), "KB product" (searches, no-result %, deflection rate, helpful ratio, top gaps), "KB authoring" (publishes/day, gate failures by rule, review lead time, overdue reviews).

---

## 13. Rollout

- **Entitlements**: `kb` (per `addenda/06-permissions.md` D: Plus; catalogue 1.7 says Pro, D-F13-1), `kb_public` (Plus), `translation` (Plus). All checked server-side; UI hides/upsells.
- **Feature flags**: `kb.enabled` (module routes), `kb.public_site` (renderer + public origin, kill switch: disables rendering and makes the origin answer 404/503 for all hosts; CloudFront stays up), `kb.deflection` (setting `kb.deflection_enabled`), `kb.machine_translation`, `kb.search_log` (setting). Flags default on in internal workspace first, then Plus tenants.
- **Migration order**: 04's 080/081 → F13 082-085 → deploy API (read paths first) → enable consumers (`public-site`, `kb-counts`, `kb-translation-stale`, `kb-scopes`) → deploy `kb-public` + CDK edge stack → enable UI routes → turn on public site per tenant.
- **Backfills**: none for new tenants. For tenants with pre-F13 draft rows (none expected): job `kb.counts_refresh` recomputes `article_count`; renderer full render on first enable.
- **Kill switches**: per-workspace `kb_sites.is_public_enabled=false` (immediate 404 within cache TTL, objects removed by next render); global flag above; WAF emergency rule `block all /public/v1/kb/*`; stop consumer `public-site` (events accumulate, nothing is lost: re-render by `republish`).
- **Docs to update**: `ui/knowledge-docs.md` (resolve open question 1 as yes; add routes), `08-keyboard-shortcuts.md` (section 9.5 proposals), `16-editions-and-plans.md` (KB rows), `catalogs/events.md` (merge addendum F13), `data-model/04` (requests R-1..R-10, via owner), `runbooks/kb-public-site.md`, `15-performance-budget.md` (KB targets).
- **Data protection**: feedback comments and search logs are personal data surfaces: retention per 04, erasure consumer, export includes KB feedback by user.

---

## 14. DECISIONS-NEEDED

| ID | Question | Options | Recommended default (used above) | Impact if wrong |
|---|---|---|---|---|
| D-F13-1 (ANSWERED Nov 17: Plus and above, public site too) | Plan for entitlement `kb` | (a) Plus (addenda 06 moved `kb` to Plus), (b) Pro (catalogue 1.7), (c) Pro for internal+customer, Plus for public | (a) Plus (latest ruling), `kb_public` Plus | only an entitlement table row changes; no code |
| D-F13-2 | Custom domain certificates | (a) CloudFront SaaS Manager multi-tenant distributions with managed ACM certs, (b) own ACME + shared distribution, (c) customers bring their own cert | (a) | (b) adds a cert-issuance service (about 1 L unit); region/account availability of SaaS Manager must be confirmed in the infra spike |
| D-F13-3 (ANSWERED Nov 17: (a) optional, switchable via `kb.require_review`) | Publish workflow strictness | (a) review optional unless `kb.require_review`, (b) review always required, (c) no review | (a) | (b) slows small teams; (c) removes the catalogued `kb.review` use |
| D-F13-4 | Category translations | (a) per-language category rows in groups; translation article keeps source category until sibling exists, (b) single language-agnostic category with translated names jsonb | (a) (matches 04 schema) | (b) needs 04 schema change |
| D-F13-5 | FTS for CJK/Thai | (a) `simple` config + trigram only at launch, (b) pg_bigm/pgroonga extension, (c) external search | (a) | poor recall for CJK until (b); extension availability on RDS limits (b) |
| D-F13-6 | Archived tier in scopes | (a) keep scope rows, UI marks archived; articles stay visible to those customers, (b) remove scope rows (articles become visible to all), (c) block archiving while scoped | (a) | (b) would silently widen visibility (security risk), so never default |
| D-F13-7 | Unique viewers accuracy | (a) approximate per drain batch, (b) exact via per-day session set (extra table or Redis HLL) | (a) | analytics overcount; acceptable for v1 |
| D-F13-8 | Stats flush cadence | (a) every 60 s via existing 1-min tick, (b) 30 s (04 text) via dedicated scheduler | (a) | 30 s lag becomes 60 s; labelled "updated every minute" |
| D-F13-9 | Public view counts source | (a) JS beacon (counts only JS-capable humans, undercounts crawlers), (b) CloudFront logs aggregated hourly (counts everything incl. bots) | (a) | (b) needs log pipeline (Athena); counts inflated by bots |
| D-F13-10 | Hosting of images in public articles | (a) copy to public bucket at render, (b) signed URLs to private bucket | (a) | (b) breaks caching/SEO and leaks signed URLs in HTML |
| D-F13-11 | Article comments | (a) none in v1, (b) enable `comments.target_type=kb_article` for customers | (a) | scope creep (moderation, spam) |

---

## 15. Definition of done

- [ ] Migrations 082-085 merged, applied in CI on empty and large DBs; requests R-1..R-10 acknowledged by 04/01/03 owners (or merged into their files).
- [ ] `contract/kb.yaml` and `contract/kb-public.yaml` merged; conformance tests green; SDKs regenerated.
- [ ] Every RULE-1..40 has at least one automated test (traceable by name `TestKB_RULE_nn`).
- [ ] Visibility matrix tests, tenant isolation, IDOR and `draqen_public` privilege tests green; static check RULE-18 enforced in CI.
- [ ] Events from section 5 emitted with exact catalogue names; `addenda/F13-events.md` accepted into the catalogue merge; consumers idempotent.
- [ ] Authoring, review, schedule, versions, translations, categories, scopes work end to end in UI with keyboard and a11y checks (axe clean).
- [ ] Customer view, search, deflection panel and agent KB picker integrated into the customer shell, new-ticket form and composer (with the two documented integration points: `X-Draqen-Deflection` header and `insertions` call).
- [ ] Public site rendered to S3, served via CloudFront with SEO, sitemap, robots, hreflang, rate limits, invalidation on publish (p95 < 60 s), custom domain verification flow, on-prem adapter golden tests.
- [ ] Performance budgets met (search p95 < 100 ms at 20k articles; public TTFB; bundle size); observability metrics, alarms and dashboards deployed; runbook written.
- [ ] Feature flags, entitlements and kill switches verified in staging; docs updated (section 13); seeds/fixtures/mocks available; e2e suite green.
