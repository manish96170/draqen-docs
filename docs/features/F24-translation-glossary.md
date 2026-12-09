# F24 Content translation and protected glossary (feature doc, conventions v2)

Status: ready to build. Sources: ADR-009, `ui/admin-data.md` section 6, `data-model/06` section 15 (`glossaries`, `glossary_entries`, `translation_providers`, `translation_settings`, `translation_cache`, `translation_usage`), `data-model/03` (`user_prefs.translate_mode|translate_to|show_original`, `workspace_languages`), `data-model/02` (`comments.source_lang`, `issues.source_lang`), `data-model/04` (`kb_articles`, `kb_article_versions`), `catalogs/events.md` 3.22, `catalogs/permissions.md` (`translation.*`), `ui/issue-detail.md`, `ui/customers-support.md`, `ui/knowledge-docs.md`, `ui/preferences.md`.

## 1. Summary and scope
Translate user-written content on demand (never destructive), with a provider-independent glossary layer (placeholder protect/restore), caching, budgets, privacy switch, language detection, and the UI around it.

**In scope (all launch scope, per launch policy):**
- `Translator` provider interface + adapters: LibreTranslate, Google Cloud Translation (v3 basic), AWS Translate, DeepL, Bedrock (Converse API). Fallback chain by `priority`.
- Glossary engine: scopes workspace/team/customer, `keep`/`replace`, per-language replacement text, match modes `exact|case_insensitive|word|regex`, longest-match, validation + retry, applied-terms report, CSV import/export, conflicts view, tester.
- Rich-text JSON translation (text nodes only, batching, structure preservation, protected tokens: code, mentions, URLs, issue keys).
- Cache (hash key + glossary versions), monthly budgets (plan limit `translation.chars_per_month` + per-provider cap), usage page data, privacy toggle, language detection.
- UI: translate button per comment/field, show-original toggle, auto mode, agent translate-my-reply preview (and storing both texts on the sent comment), admin Providers / Glossary / Usage / Privacy pages, KB article machine-translation drafts.

**Out of scope:** UI-language catalogs and `ui_string_overrides` (F-i18n), field-label localisation, search indexing of translations (ADR-009 "later"), real-time chat translation, document (collab) translation beyond `doc` read-only on-demand (supported through the same endpoint, `target_type=document`, no draft), speech/image OCR, training custom MT models, Google native glossary sync (D-F24-1).

**Native provider glossaries** (DeepL glossary API, AWS custom terminology) are optional extras used only on the retry path (rule 8.9). Placeholders are always the baseline.

## 2. Dependencies
### 2.1 Consumed
| From | Interface / assumption |
|---|---|
| `authz` (01) | `authz.Can(ctx, actor, atom, scope) error`; `authz.Entitled(ctx, ws, "translation") bool`; `authz.Limit(ctx, ws, "translation.chars_per_month") (int64, bool)` (bool=unlimited). |
| content owners (02, 04, 05) | Each registers a `ContentLoader` (2.3) so the server loads the text itself: client never sends text for stored content (security: visibility and IDOR enforced by the owner). Registered ids: `comment`, `issue` (fields `title`, `description`, `acceptance_criteria`, `resolution_notes`), `kb_article`, `document`. |
| `usage` (06 13.7) | `usage.Meter.Add(ws, "translation_chars", dim string, n int64)`, `usage.Meter.Used(ws, metric, dim) int64` (cached 30 s + unflushed buffer). |
| `outbox` (06) | `outbox.Write(tx, event)` in the business tx. |
| `secrets` (06) | Envelope encryption of provider keys: `secrets.Seal(ws, plaintext) (enc, dekWrapped, kekID)` / `secrets.Open(...)`. |
| `jobs` (06) | queue `jobs-translate` (catalogue 1.7); job kind `translation_batch` (`job.started` enum). |
| `kb` (04) | `kb.CreateTranslationDraft(ctx, tx, in KBDraftInput) (articleID, versionID uuid, err)`; creates `kb_articles` row with `is_machine_translated_draft=true`, `source_article_id`, `kb_article_versions.machine_translated=true`, links the group, emits `kb_article.translation_linked`. Request to 04/F-kb. |
| `prefs` (03) | `prefs.Get(ctx, userID) UserPrefs` with `TranslateMode`, `TranslateTo`, `ShowOriginal`; workspace default inheritance as per 03. |
| `comments` (02) | Comment settings `allow_translate` (workspace/team), request for sent-translation columns (3.2). |

### 2.2 Provided: Go interfaces (package `internal/translation`)
```go
// Translator is implemented by each adapter in internal/translation/providers/<name>.
type Translator interface {
    Kind() ProviderKind // libretranslate|google|aws_translate|deepl|bedrock
    Caps() Caps
    Translate(ctx context.Context, r Request) (Response, error)
    Detect(ctx context.Context, texts []string) ([]Detection, error) // may return ErrUnsupported
    SyncGlossary(ctx context.Context, g NativeGlossary) (providerGlossaryID string, err error) // ErrUnsupported if no native
    Test(ctx context.Context) error // translates "Hello" en->es, checks non-empty
}
type Caps struct {
    Markup          MarkupMode // MarkupXML | MarkupPlain
    MaxCharsPerReq  int        // e.g. google 30000 (use 5000 effective), deepl 128KiB body, aws 10000 per text, libre 5000 default, bedrock 12000
    MaxSegsPerReq   int        // google 128, deepl 50, libre 100, aws 1 (parallel calls), bedrock 40
    NativeGlossary  bool
    Detects         bool
    Langs           func(ctx context.Context) ([]string, error) // cached 24 h; BCP-47 normalised
    LocalOnly       bool // from config.local_only (privacy switch)
}
type Request struct {
    Segments  []string // already protected (placeholders in them)
    Source    string   // "" = auto-detect
    Target    string
    Markup    MarkupMode
    Formality string // "", "more", "less" (deepl/bedrock only)
    NativeGlossaryID string // optional, retry path only
    Hint      string // bedrock only: "issue comment" | "kb article" | ...
}
type Response struct {
    Segments  []string // same order and length as Request.Segments
    Detected  []string // per segment, "" if unknown
    BilledChars int    // provider-billed chars (sum of len(runes) of Request.Segments, bedrock: source chars)
    CostMicros  *int64 // nil if unknown
}
var ErrUnsupported, ErrQuota, ErrAuth, ErrBadLang, ErrTransient, ErrTooLarge error // adapters map provider errors to these (retryable: ErrTransient, ErrQuota only for fallback)
```
```go
// Service is the only entry point other modules call.
type Service interface {
    // Translate content loaded through the registered ContentLoader. Enforces authz, entitlement, privacy, budget.
    TranslateTarget(ctx context.Context, actor Actor, in TargetInput) (Result, error)
    // Translate an in-memory doc (reply preview, tester, KB drafts). No storage.
    TranslateDoc(ctx context.Context, actor Actor, in DocInput) (Result, error)
    TestText(ctx context.Context, actor Actor, in TestInput) (TestResult, error)
    Detect(text string) Detection // local, sync, <1 ms for <=2 KB; used by issues/comments writers
}
type Result struct {
    Doc          *RichDoc // {schema:1, doc} translated, or nil for plain
    Text         string
    SourceLang, TargetLang, Provider string
    CacheHit     bool     // true if every segment hit
    GlossaryApplied bool  // false if any segment fell back ("glossary not applied")
    AppliedTerms []AppliedTerm
    BilledChars  int
    Segments     SegStats // total, cached, failed
}
type AppliedTerm struct {
    EntryID uuid.UUID; GlossaryID uuid.UUID; Scope string
    Term string; Action string // keep|replace
    Replacement string         // "" for keep
    Count int
    Status string              // applied|keep_fallback|dropped_retry
}
type ContentLoader interface {
    Kind() string // "comment"|"issue"|"kb_article"|"document"
    // Load MUST apply the owner's visibility predicate for actor and return ErrNotFound/ErrForbidden accordingly.
    Load(ctx context.Context, actor Actor, id uuid.UUID, field string) (Content, error)
}
type Content struct {
    Doc *RichDoc; Text string; SourceLang string // may be ""
    TeamID, CustomerID *uuid.UUID               // glossary scope context
    Version int                                  // for content_hash and expected_version
    Visibility string                            // internal|external (customer viewers only ever receive external)
}
```
### 2.3 Provided: events (names exactly per catalogue 3.22)
`translation.completed`, `translation.failed`, `translation_provider.configured`, `translation_provider.tested`, `glossary.created|updated|deleted`, `glossary_entry.created|updated|deleted|imported`. Also emits `usage.limit_warning|limit_reached` (resource `translation_chars`) via the shared usage meter. No new events (addendum not needed; see 5).

### 2.4 Provided: store entities for the sync engine (UI)
`translation_settings` (workspace singleton, readable by all roles except guests: only `auto_mode_allowed`, `external_providers_allowed` booleans are exposed to non-admins through `GET /v1/translation/capabilities`), `glossaries` and `glossary_entries` (admin pages only; not in the offline cache), results are held in an in-memory LRU, not the sync store (translations are derived data).

## 3. Data
### 3.1 Tables used (owner: `data-model/06` section 15 unless noted)
| Table | Use |
|---|---|
| `glossaries` (15.1) | scope chain lookup, `version` bump on entry change (same tx) |
| `glossary_entries` (15.2) | automaton build, CSV, conflicts |
| `translation_providers` (15.3) | chain by `priority`, encrypted keys, `native_glossaries`, caps |
| `translation_settings` (15.4) | privacy, auto mode allowed, cache idle days, detect_language |
| `translation_cache` (15.5) | per-segment cache |
| `translation_usage` (15.6) | breakdown, written with `usage_counters(metric='translation_chars')` |
| `usage_counters` (13.7) | enforcement: dimension `''` = total (plan limit), `provider:<provider_id>` = per-provider cap |
| `user_prefs` (03) | `translate_mode`, `translate_to`, `show_original` |
| `comments`, `issues` (02), `kb_articles`, `kb_article_versions` (04) | content, `source_lang`, draft flags |
| `languages`, `workspace_languages` (03) | allowed source/target codes (target must be enabled in `workspace_languages`) |

### 3.2 Requests (new columns/indexes; owners decide the migration)
| # | Owner | Request |
|---|---|---|
| R1 | 06 `translation_providers.config` | schema key `local_only boolean` (true = counts as private provider when `external_providers_allowed=false`; `libretranslate` with self-hosted endpoint, `bedrock` in-region); also `endpoint`, `model_id`, `region`, `formality`, `native_glossary.enabled`, `max_concurrency` (default 4). Validated in service, no DDL. |
| R2 | 06 `translation_cache` | add `markup_mode text not null` is already inside key; **add** `segment_kind text not null default 'block'` (`block|run`) for stats only; **add** index `(workspace_id, glossary_applied) where glossary_applied=false` (support "glossary not applied" report). |
| R3 | 02 `comments` | `sent_translation_lang text null` (<=10), `sent_translation_json jsonb null` (`{schema:1, doc}`), `sent_translation_provider text null`. Set only when an agent sends with the reply preview; both texts are kept, `body_json` stays the original. CHECK `(sent_translation_lang IS NULL) = (sent_translation_json IS NULL)`. Comment create API accepts optional `sent_translation {lang, doc, provider}`; atom `translation.reply_preview` required, else `403 forbidden`. Email send (05) uses `sent_translation_json` when present. |
| R4 | 06 `glossary_entries` | `priority smallint not null default 100` (tie-break inside a scope, lower wins); `case_sensitive` is derived from `match_mode`. Index `(glossary_id, source_lang, term_normalized)` already unique. |
| R5 | 06 `translation_settings` | add `max_auto_requests_per_hour int not null default 600` per user (auto mode throttle). |
| R6 | 06 job kinds | `translation_batch` payload schema `{v:1, kind:"kb_article"|"glossary_warm", article_id?, target_lang, glossary_ids?}`. |
| R7 | 08 shortcuts | `comment.translate_toggle` bound to `Shift+T` while a comment/field is focused; `composer.translate_preview` bound to the composer leader chord `Mod+Shift+Space` then `T` (not `Mod+Shift+T`: reopen closed tab in every browser); also a Command menu entry and the visible "Translate" button with the hint. |

| R8 | 04/05 data-model patch | `customers.no_external_translation boolean not null default false` and `security_levels.no_external_translation boolean not null default false` (D-F24-5). Both are read through the `ContentLoader` scope (`customer_id`, `security_level_id`). `translation_settings.enabled boolean not null default true` is the workspace switch. |

### 3.3 Migration ordering
Needs 06 `translation_*` tables (migration group `platform`), 02 `comments` (R3 migration runs after 02 base), 04 KB core (`kb/080_kb_core.sql`). Our own migrations contain only R2/R4/R5 index/column adds, numbered after their owners; no data backfill. `languages` seed must exist.

## 4. API contract
Base `/v1`. All operations require entitlement `translation` (else `402 entitlement_required` with `feature: translation`). Standard problem+json. Rate-limit cost in `x-rate-limit-cost` (cost points; plus chars-based surcharge: `+1 per 1000 source chars`). Idempotency: `Idempotency-Key` honoured 24 h on every POST (translate calls are deterministic anyway; key avoids double usage metering). `expected_version` only on PATCH of glossary/entry/provider/settings (`409 conflict` on mismatch).
Specific error codes (in `code`): `translation_target_lang_disabled` 422, `translation_same_language` 422, `translation_provider_unavailable` 502, `translation_privacy_blocked` 422, `translation_disabled_for_scope` 422 (`extensions.scope` = `workspace|customer|security_level`, `scope_id`), `cost_exceeded` 429 (`extensions.cap` = `plan|provider`), `glossary_regex_invalid` 422, `glossary_conflict` 409, `gate_failed` is not used by this feature (no workflow gates) but the standard 422 shape applies if a KB publish gate blocks draft creation.

Permission atoms: translate = `translation.use`; preview = `translation.reply_preview`; providers/settings = `translation.provider.manage`; glossary read/tester = `translation.glossary.read`; glossary write = `translation.glossary.manage`; usage = `translation.usage.read`; KB draft = `kb.author` + `translation.use`.

```yaml
# contract/translation.yaml
openapi: 3.1.0
info: {title: Draqen translation and glossary, version: 1.0.0}
paths:
  /v1/translate:
    post:
      operationId: translateTarget
      summary: Translate a stored comment or field. Server loads the text; visibility enforced by the owner module.
      x-permission: translation.use
      x-entitlement: translation
      x-rate-limit-cost: 20
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody:
        required: true
        content: {application/json: {schema: {$ref: '#/components/schemas/TranslateRequest'}}}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/TranslateResult'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '404': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
        '502': {$ref: '#/components/responses/Problem'}
  /v1/translate/batch:
    post:
      operationId: translateBatch
      summary: Up to 25 targets (auto mode). Per-item results; one failing item does not fail the batch.
      x-permission: translation.use
      x-entitlement: translation
      x-rate-limit-cost: 100
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [items]
              properties:
                items: {type: array, minItems: 1, maxItems: 25, items: {$ref: '#/components/schemas/TranslateRequest'}}
      responses:
        '200':
          description: ok
          content:
            application/json:
              schema:
                type: object
                required: [results]
                properties:
                  results:
                    type: array
                    items:
                      type: object
                      required: [status]
                      properties:
                        status: {type: string, enum: [ok, error]}
                        result: {$ref: '#/components/schemas/TranslateResult'}
                        error: {$ref: '#/components/schemas/ProblemBody'}
  /v1/translate/preview:
    post:
      operationId: translateReplyPreview
      summary: Translate the agent's draft reply (not stored) into the customer's language.
      x-permission: translation.reply_preview
      x-entitlement: translation
      x-rate-limit-cost: 20
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [issue_id, body]
              properties:
                issue_id: {type: string}
                body: {$ref: '#/components/schemas/RichDoc'}
                target_lang: {type: string, description: 'default = customer contact locale, else issues.source_lang'}
                source_lang: {type: string}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/TranslateResult'}}}}
        '403': {$ref: '#/components/responses/Problem'}
        '422': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /v1/translate/test:
    post:
      operationId: testGlossaryTranslation
      summary: Admin tester. Shows protected text, provider output and resolved result with applied terms.
      x-permission: translation.glossary.read
      x-entitlement: translation
      x-rate-limit-cost: 30
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [text, source_lang, target_lang]
              properties:
                text: {type: string, maxLength: 2000}
                source_lang: {type: string}
                target_lang: {type: string}
                team_id: {type: string}
                customer_id: {type: string}
                provider_id: {type: string}
                skip_provider: {type: boolean, description: 'true = only run protect/restore on the text (no chars billed)'}
      responses:
        '200':
          description: ok
          content:
            application/json:
              schema:
                type: object
                required: [protected_text, translated_text, applied_terms, glossary_applied]
                properties:
                  protected_text: {type: string}
                  provider_raw: {type: string}
                  translated_text: {type: string}
                  glossary_applied: {type: boolean}
                  applied_terms: {type: array, items: {$ref: '#/components/schemas/AppliedTerm'}}
                  billed_chars: {type: integer}
        '422': {$ref: '#/components/responses/Problem'}
        '429': {$ref: '#/components/responses/Problem'}
  /v1/translate/detect:
    post:
      operationId: detectLanguage
      x-permission: translation.use
      x-entitlement: translation
      x-rate-limit-cost: 2
      requestBody:
        required: true
        content: {application/json: {schema: {type: object, required: [text], properties: {text: {type: string, maxLength: 5000}}}}}
      responses:
        '200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Detection'}}}}
  /v1/translation/capabilities:
    get:
      operationId: getTranslationCapabilities
      summary: What the viewer's client may offer (any signed-in non-guest-restricted user).
      x-permission: translation.use
      responses:
        '200':
          description: ok
          content:
            application/json:
              schema:
                type: object
                required: [enabled, auto_mode_allowed, languages]
                properties:
                  enabled: {type: boolean, description: 'entitlement + at least one usable provider'}
                  auto_mode_allowed: {type: boolean}
                  external_providers_allowed: {type: boolean}
                  languages: {type: array, items: {type: string}}
                  reply_preview: {type: boolean}
  /v1/translation/providers:
    get:
      operationId: listTranslationProviders
      x-permission: translation.provider.manage
      responses:
        '200': {description: ok, content: {application/json: {schema: {type: object, properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Provider'}}}}}}}
    post:
      operationId: createTranslationProvider
      x-permission: translation.provider.manage
      x-rate-limit-cost: 10
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ProviderInput'}}}}
      responses:
        '201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Provider'}}}}
        '422': {$ref: '#/components/responses/Problem'}
  /v1/translation/providers/{id}:
    parameters: [{name: id, in: path, required: true, schema: {type: string}}]
    get:
      operationId: getTranslationProvider
      x-permission: translation.provider.manage
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Provider'}}}}, '404': {$ref: '#/components/responses/Problem'}}
    patch:
      operationId: updateTranslationProvider
      x-permission: translation.provider.manage
      description: 'expected_version required. api_key write-only; omitted = unchanged.'
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/ProviderInput'}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Provider'}}}}, '409': {$ref: '#/components/responses/Problem'}}
    delete:
      operationId: deleteTranslationProvider
      x-permission: translation.provider.manage
      responses: {'204': {description: deleted}}
  /v1/translation/providers/{id}/test:
    post:
      operationId: testTranslationProvider
      x-permission: translation.provider.manage
      x-rate-limit-cost: 20
      parameters: [{name: id, in: path, required: true, schema: {type: string}}]
      responses:
        '200': {description: ok, content: {application/json: {schema: {type: object, required: [result], properties: {result: {type: string, enum: [ok, failed]}, error_code: {type: string}, latency_ms: {type: integer}}}}}}
  /v1/translation/providers/{id}/sync-glossaries:
    post:
      operationId: syncNativeGlossaries
      x-permission: translation.provider.manage
      parameters: [{name: id, in: path, required: true, schema: {type: string}}]
      responses: {'202': {description: queued (job translation_batch glossary_warm)}}
  /v1/translation/settings:
    get:
      operationId: getTranslationSettings
      x-permission: translation.provider.manage
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Settings'}}}}}
    patch:
      operationId: updateTranslationSettings
      x-permission: translation.provider.manage
      description: 'expected_version required. Turning external_providers_allowed off disables non-local providers immediately.'
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/Settings'}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Settings'}}}}, '409': {$ref: '#/components/responses/Problem'}}
  /v1/translation/usage:
    get:
      operationId: getTranslationUsage
      x-permission: translation.usage.read
      parameters:
        - {name: from, in: query, schema: {type: string, pattern: '^\d{4}-\d{2}$'}}
        - {name: to, in: query, schema: {type: string, pattern: '^\d{4}-\d{2}$'}}
      responses:
        '200':
          description: ok
          content:
            application/json:
              schema:
                type: object
                properties:
                  plan_limit: {type: [integer, 'null']}
                  used_this_month: {type: integer}
                  months:
                    type: array
                    items:
                      type: object
                      properties:
                        month: {type: string}
                        provider: {type: string}
                        chars_translated: {type: integer}
                        requests: {type: integer}
                        cache_hits: {type: integer}
                        cache_hit_chars: {type: integer}
                        failures: {type: integer}
                        cost_micros: {type: [integer, 'null']}
                        cache_hit_rate: {type: number}
  /v1/glossaries:
    get:
      operationId: listGlossaries
      x-permission: translation.glossary.read
      parameters:
        - {name: scope, in: query, schema: {type: string, enum: [workspace, team, customer]}}
        - {name: team_id, in: query, schema: {type: string}}
        - {name: customer_id, in: query, schema: {type: string}}
        - {name: first, in: query, schema: {type: integer, default: 50, maximum: 250}}
        - {name: after, in: query, schema: {type: string}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/GlossaryPage'}}}}}
    post:
      operationId: createGlossary
      x-permission: translation.glossary.manage
      x-rate-limit-cost: 10
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/GlossaryInput'}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Glossary'}}}}, '409': {$ref: '#/components/responses/Problem'}}
  /v1/glossaries/{id}:
    parameters: [{name: id, in: path, required: true, schema: {type: string}}]
    get:
      operationId: getGlossary
      x-permission: translation.glossary.read
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Glossary'}}}}}
    patch:
      operationId: updateGlossary
      x-permission: translation.glossary.manage
      description: 'expected_version = glossaries.version'
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/GlossaryInput'}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Glossary'}}}}, '409': {$ref: '#/components/responses/Problem'}}
    delete:
      operationId: deleteGlossary
      x-permission: translation.glossary.manage
      responses: {'204': {description: deleted (soft)}}
  /v1/glossaries/{id}/entries:
    parameters: [{name: id, in: path, required: true, schema: {type: string}}]
    get:
      operationId: listGlossaryEntries
      x-permission: translation.glossary.read
      parameters:
        - {name: q, in: query, schema: {type: string}, description: trigram search on term_normalized}
        - {name: source_lang, in: query, schema: {type: string}}
        - {name: action, in: query, schema: {type: string, enum: [keep, replace]}}
        - {name: first, in: query, schema: {type: integer, default: 50, maximum: 250}}
        - {name: after, in: query, schema: {type: string}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/EntryPage'}}}}}
    post:
      operationId: createGlossaryEntry
      x-permission: translation.glossary.manage
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/EntryInput'}}}}
      responses: {'201': {description: created, content: {application/json: {schema: {$ref: '#/components/schemas/Entry'}}}}, '409': {$ref: '#/components/responses/Problem'}, '422': {$ref: '#/components/responses/Problem'}}
  /v1/glossaries/{id}/entries/{entry_id}:
    parameters:
      - {name: id, in: path, required: true, schema: {type: string}}
      - {name: entry_id, in: path, required: true, schema: {type: string}}
    patch:
      operationId: updateGlossaryEntry
      x-permission: translation.glossary.manage
      description: expected_version required
      requestBody: {required: true, content: {application/json: {schema: {$ref: '#/components/schemas/EntryInput'}}}}
      responses: {'200': {description: ok, content: {application/json: {schema: {$ref: '#/components/schemas/Entry'}}}}, '409': {$ref: '#/components/responses/Problem'}}
    delete:
      operationId: deleteGlossaryEntry
      x-permission: translation.glossary.manage
      responses: {'204': {description: deleted}}
  /v1/glossaries/{id}/entries/import:
    post:
      operationId: importGlossaryEntries
      x-permission: translation.glossary.manage
      x-rate-limit-cost: 100
      description: 'text/csv body <= 1 MB and <= 5000 rows (api cap). dry_run=true returns the diff only. Header: term,source_lang,match_mode,action,notes,replace:<lang>... (one column per target language).'
      parameters:
        - {name: dry_run, in: query, schema: {type: boolean, default: false}}
        - {name: on_conflict, in: query, schema: {type: string, enum: [skip, overwrite], default: skip}}
      requestBody: {required: true, content: {text/csv: {schema: {type: string}}}}
      responses:
        '200':
          description: ok
          content:
            application/json:
              schema:
                type: object
                properties:
                  created: {type: integer}
                  updated: {type: integer}
                  skipped: {type: integer}
                  errors: {type: array, items: {type: object, properties: {row: {type: integer}, code: {type: string}, message: {type: string}}}}
  /v1/glossaries/{id}/entries/export:
    get:
      operationId: exportGlossaryEntries
      x-permission: translation.glossary.read
      responses: {'200': {description: csv, content: {text/csv: {schema: {type: string}}}}}
  /v1/glossaries/conflicts:
    get:
      operationId: listGlossaryConflicts
      x-permission: translation.glossary.read
      responses:
        '200':
          description: same normalized term in two scopes, or same term with different replacements
          content:
            application/json:
              schema:
                type: object
                properties:
                  nodes:
                    type: array
                    items:
                      type: object
                      properties:
                        term_normalized: {type: string}
                        source_lang: {type: string}
                        kind: {type: string, enum: [scope_overlap, replacement_mismatch]}
                        entries: {type: array, items: {$ref: '#/components/schemas/Entry'}}
  /v1/kb/articles/{id}/translations:
    post:
      operationId: createKbTranslationDraft
      summary: Machine-translate an article into a new draft article in the same translation group.
      x-permission: kb.author
      x-also-permission: translation.use
      x-entitlement: translation
      x-rate-limit-cost: 50
      parameters: [{name: id, in: path, required: true, schema: {type: string}}, {$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [target_lang]
              properties:
                target_lang: {type: string}
                include_category: {type: boolean, default: true, description: 'also create a translated category if missing (kb.category.manage required for that part, else skipped)'}
      responses:
        '202':
          description: queued (job kind translation_batch)
          content: {application/json: {schema: {type: object, properties: {job_id: {type: string}, article_id: {type: string}}}}}
        '409': {description: 'translation for target_lang already exists in group', content: {application/problem+json: {schema: {$ref: '#/components/schemas/ProblemBody'}}}}
        '422': {$ref: '#/components/responses/Problem'}
components:
  parameters:
    IdempotencyKey: {name: Idempotency-Key, in: header, schema: {type: string, maxLength: 128}}
  responses:
    Problem:
      description: problem+json
      content: {application/problem+json: {schema: {$ref: '#/components/schemas/ProblemBody'}}}
  schemas:
    ProblemBody:
      type: object
      required: [type, code, message, status, request_id]
      properties:
        type: {type: string}
        code: {type: string}
        message: {type: string}
        status: {type: integer}
        request_id: {type: string}
        fields: {type: array, items: {type: object}}
        extensions: {type: object}
    RichDoc:
      type: object
      required: [schema, doc]
      properties: {schema: {type: integer, const: 1}, doc: {type: object}}
    TranslateRequest:
      type: object
      required: [target_type, target_id, target_lang]
      properties:
        target_type: {type: string, enum: [comment, issue, kb_article, document]}
        target_id: {type: string, description: 'uuid or issue identifier for target_type=issue'}
        field: {type: string, enum: [title, description, acceptance_criteria, resolution_notes, body, summary], description: 'comment: body; issue: any; kb_article: title|summary|body'}
        target_lang: {type: string}
        source_lang: {type: string, description: 'override; default stored source_lang, else detected'}
        content_version: {type: integer, description: 'if given and stale -> 409 conflict (client shows fresh content)'}
        trigger: {type: string, enum: [button, auto], default: button}
    TranslateResult:
      type: object
      required: [source_lang, target_lang, provider, cache_hit, glossary_applied, applied_terms]
      properties:
        target_type: {type: string}
        target_id: {type: string}
        field: {type: string}
        translation: {$ref: '#/components/schemas/RichDoc'}
        text: {type: string}
        source_lang: {type: string}
        target_lang: {type: string}
        provider: {type: string}
        cache_hit: {type: boolean}
        glossary_applied: {type: boolean}
        applied_terms: {type: array, items: {$ref: '#/components/schemas/AppliedTerm'}}
        billed_chars: {type: integer}
        content_version: {type: integer}
    AppliedTerm:
      type: object
      properties:
        entry_id: {type: string}
        glossary_id: {type: string}
        scope: {type: string, enum: [workspace, team, customer]}
        term: {type: string}
        action: {type: string, enum: [keep, replace]}
        replacement: {type: string}
        count: {type: integer}
        status: {type: string, enum: [applied, keep_fallback, dropped_retry]}
    Detection:
      type: object
      properties: {lang: {type: [string, 'null']}, confidence: {type: number}, method: {type: string, enum: [local, provider]}}
    Provider:
      type: object
      properties:
        id: {type: string}
        provider: {type: string, enum: [libretranslate, google, aws_translate, deepl, bedrock]}
        name: {type: string}
        priority: {type: integer}
        config: {type: object}
        has_api_key: {type: boolean}
        monthly_char_cap: {type: [integer, 'null']}
        hard_cap: {type: boolean}
        is_enabled: {type: boolean}
        status: {type: string, enum: [untested, ok, error]}
        last_tested_at: {type: [string, 'null'], format: date-time}
        used_this_month: {type: integer}
        sends_data_to_third_party: {type: boolean}
        local_only: {type: boolean}
        version: {type: integer}
    ProviderInput:
      type: object
      properties:
        provider: {type: string, enum: [libretranslate, google, aws_translate, deepl, bedrock]}
        name: {type: string, maxLength: 80}
        priority: {type: integer, minimum: 1, maximum: 1000}
        config: {type: object}
        api_key: {type: string, writeOnly: true, description: 'google: service account JSON or API key; deepl: auth key; libretranslate: optional key; aws/bedrock: not used (instance IAM role), may hold role ARN in config'}
        monthly_char_cap: {type: [integer, 'null'], minimum: 0}
        hard_cap: {type: boolean}
        is_enabled: {type: boolean}
        expected_version: {type: integer}
    Settings:
      type: object
      properties:
        external_providers_allowed: {type: boolean}
        auto_mode_allowed: {type: boolean}
        cache_idle_days: {type: integer, minimum: 0, maximum: 365, description: '0 = cache off'}
        detect_language: {type: boolean}
        max_auto_requests_per_hour: {type: integer, minimum: 0}
        expected_version: {type: integer}
        version: {type: integer}
    Glossary:
      type: object
      properties:
        id: {type: string}
        name: {type: string}
        scope: {type: string, enum: [workspace, team, customer]}
        team_id: {type: [string, 'null']}
        customer_id: {type: [string, 'null']}
        version: {type: integer}
        is_enabled: {type: boolean}
        entry_count: {type: integer}
        created_at: {type: string, format: date-time}
        updated_at: {type: string, format: date-time}
    GlossaryInput:
      type: object
      properties:
        name: {type: string, maxLength: 120}
        scope: {type: string, enum: [workspace, team, customer]}
        team_id: {type: string}
        customer_id: {type: string}
        is_enabled: {type: boolean}
        expected_version: {type: integer}
    GlossaryPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Glossary'}}, page_info: {type: object}}
    Entry:
      type: object
      properties:
        id: {type: string}
        glossary_id: {type: string}
        source_lang: {type: string}
        term: {type: string, maxLength: 500}
        match_mode: {type: string, enum: [exact, case_insensitive, word, regex]}
        action: {type: string, enum: [keep, replace]}
        replacements: {type: object, additionalProperties: {type: string, maxLength: 1000}}
        notes: {type: [string, 'null']}
        priority: {type: integer}
        is_phrase: {type: boolean}
        version: {type: integer}
    EntryInput:
      type: object
      properties:
        source_lang: {type: string}
        term: {type: string, maxLength: 500}
        match_mode: {type: string, enum: [exact, case_insensitive, word, regex]}
        action: {type: string, enum: [keep, replace]}
        replacements: {type: object, additionalProperties: {type: string, maxLength: 1000}}
        notes: {type: string}
        priority: {type: integer}
        expected_version: {type: integer}
    EntryPage:
      type: object
      properties: {nodes: {type: array, items: {$ref: '#/components/schemas/Entry'}}, page_info: {type: object}}
```
Contract notes: `GET /v1/glossaries/conflicts` path is registered before `/{id}` in the router (static before param). Customer-role callers get `403` on every path except `/v1/translate`, `/v1/translate/batch`, `/v1/translate/detect`, `/v1/translation/capabilities`.

## 5. Events, notifications, webhooks, realtime
| Event (catalogue 3.22) | Emitted when | Notes |
|---|---|---|
| `translation.completed` | after a successful `/v1/translate*` (once per call, not per segment); idempotency key `tr:{target_id}:{target_lang}:{content_hash}`; `target_type` in `comment, issue, kb_article, document, reply_preview` (tester uses `reply_preview` with `target_id` = request id and is flagged in logs only) | payload as catalogue: `chars` = billed chars (0 on full cache hit), `cache_hit` all-segments, `glossary_terms_applied` = sum of counts. Consumed by the analytics sink to upsert `translation_usage`. |
| `translation.failed` | all providers in chain failed or error before provider (cap, privacy) | `error_code` values: `provider_error`, `quota`, `cap_plan`, `cap_provider`, `privacy_blocked`, `timeout`, `bad_language`. |
| `translation_provider.configured` | provider create/update/delete/budget; also `translation_settings` change (payload `provider='settings'`, names changed key) | audit AU; never carries keys. |
| `translation_provider.tested` | test button | |
| `glossary.created/updated/deleted`, `glossary_entry.created/updated/deleted/imported` | glossary admin; each entry change bumps `glossaries.version` in the same tx | `glossary_entry.imported` is one event per CSV import. |
| `usage.limit_warning` / `usage.limit_reached` / `usage.limit_cleared` | resource `translation_chars` (plan limit) at 80 %/95 %/100 %; provider caps are reported in the Provider page and in the same events with `extensions` only in the notification text (no new resource enum) | notification type `system_notice` to admins (existing). |
| `kb_article.translation_linked` | KB draft created (`machine_drafted=true`) | emitted by `kb`, triggered by F24 job. |

No new events or notification types. Realtime: none (translations are request/response). Webhooks: none of these events map to webhooks (catalogue: internal). Job events: `job.started|progress|completed` with `job.kind='translation_batch'`. Addenda `catalogs/addenda/F24-events.md` / `F24-permissions.md` are **not needed**: every atom and event used already exists in the catalogues.

## 6. Permissions and visibility
| Operation | Atom | Scope | Audit |
|---|---|---|---|
| translate comment/field, batch, detect, capabilities | `translation.use` (BASELINE-granted to all roles incl. customer/guest per matrix) | workspace; customer role limited to content it can already read | none |
| reply preview, store sent translation | `translation.reply_preview` | workspace, team | none |
| providers, keys, caps, settings, privacy, test | `translation.provider.manage` | workspace | `security` |
| glossary read, tester, export | `translation.glossary.read` | workspace/team/customer (scope of glossary) | none |
| glossary write, import | `translation.glossary.manage` | same | `log` |
| usage page | `translation.usage.read` | workspace | none |
| KB draft | `kb.author` + `translation.use` | workspace/customer | log via KB events |

Rules:
- The translate endpoint never accepts text for stored content; it calls the owner's `ContentLoader`, which applies visibility (internal comments, security levels (S1), team privacy, customer audience). A customer can only translate `external` comments of their own tickets. Internal glossary `notes` are never returned to customers.
- Customer-scope glossaries are glossary-admin visible only; the customer sees only the translation output, never `applied_terms` (omitted for `customer`/`guest` principals).
- Glossary manage on scope `team` needs the atom granted at that team; scope `customer` needs it at that customer (scope resolution by `authz`).
- Entitlement `translation` off: UI hides all buttons; API `402`.
- Security-level (S1) issues: translation is allowed for viewers unless the level has `no_external_translation=true` (D-F24-5, answered batch 8): then translation is switched off for every issue and comment at that level. The same flag exists per customer (`customers.no_external_translation`) and the workspace switch stays (`translation_settings.enabled` plus the privacy toggle). Effective rule in 8.14. Setting the flags needs `translation.provider.manage` (customer/level pages in F14/F22 link to the F24 endpoints below) and is audited `security`.

## 7. Business rules and edge cases (testable)
- **RULE-1** The original is never modified; translations are returned, rendered client-side, and never written to `body_json`/`description`. The only stored translation is `comments.sent_translation_json` (RULE-31).
- **RULE-2** `target_lang` must be enabled in `workspace_languages`, else `422 translation_target_lang_disabled` (i18n `translation.error.lang_disabled`).
- **RULE-3** If resolved source equals target (base language compare, `pt-BR` vs `pt` is same) -> `422 translation_same_language`; UI treats it as "already in your language" (no error toast).
- **RULE-4** Source language resolution order: request `source_lang` -> content `source_lang` -> local detector (RULE-27) -> provider auto-detect. Result `source_lang` is returned; the owning module backfills its `source_lang` when null and detected confidence >= 0.8 (best effort, async `outbox` consumer; not in translate tx).
- **RULE-5** Provider chain: enabled providers ordered by `priority` asc then `created_at`. Skip providers that: are over their cap with `hard_cap`, do not support the lang pair (`Caps.Langs`), are blocked by privacy (RULE-22), or have circuit open (5 consecutive transient failures -> open 60 s). On `ErrTransient|ErrQuota|ErrTooLarge(split first)` try next. `ErrAuth` marks provider `status='error'` and tries next. `ErrBadLang` for a provider tries next. All fail -> `502 translation_provider_unavailable` + `translation.failed`.
- **RULE-6** Plan limit `translation.chars_per_month` is a hard cap: when `used + estimated_miss_chars > limit` the request fails `429 cost_exceeded` (`extensions.cap='plan'`) before any provider call; cache hits are always served even when capped. Providers with a workspace-owned `config.endpoint` (self-hosted LibreTranslate) are metered but excluded from the plan cap (D-F24-2).
- **RULE-7** Per-provider cap `monthly_char_cap`: `hard_cap=true` -> provider skipped when exceeded (chain continues; if none left `cost_exceeded` with `cap='provider'`); `hard_cap=false` -> continue and emit warning only. Usage is counted in `usage_counters` dimension `provider:<id>`.
- **RULE-8 (glossary scope resolution)** For a request with context `(team_id?, customer_id?)` the active glossaries are the enabled workspace glossary plus the team glossary for `team_id` plus the customer glossary for `customer_id`. Entries filter by source language: exact `source_lang` match or base-language entry (`pt` applies to `pt-BR`); when both exist for the same normalized term+mode, the exact variant wins.
- **RULE-9 (match selection)** Candidate matches from all active entries are selected greedily by: longest match (runes) desc, then scope rank (customer < team < workspace, i.e. customer first), then mode rank (`exact` < `word` < `case_insensitive` < `regex`), then entry `priority` asc, then earliest start, then `id`. Accepted matches never overlap. Identical term+mode in two scopes: the higher scope wins entirely (the lower is shown in conflicts view).
- **RULE-10 (match modes)** `word` = case-insensitive, requires non-letter/non-digit/non-mark boundaries (apostrophe and hyphen at the edge count as boundaries); `exact` = case-sensitive and whole-word; `case_insensitive` = case-insensitive substring without boundary check (use for compounds and CJK); `regex` = RE2 (Go `regexp`), <= 200 chars, tested at save against an empty and a 10 KB string with a 50 ms budget, must not match the empty string, matches run per segment (not across segments), leftmost-longest. For text in scripts without word separators (Han, Hiragana, Katakana, Thai, Lao, Khmer, Myanmar) the boundary check is skipped for `word` and `exact`.
- **RULE-11 (actions)** `keep`: the exact source substring (original casing) is re-inserted. `replace`: `replacements[target]`, else `replacements[base(target)]`, else fall back to `keep` (status `keep_fallback`). The replacement is inserted verbatim (no case adaptation, no grammar). Whole-sentence entries are phrases that match the full segment; when the match covers the whole segment the provider is not called (0 chars billed).
- **RULE-12** A glossary entry can never match inside a protected token, inside a code span/block, a mention, or a URL (those are removed from the text before matching, see 8.2).
- **RULE-13 (validation)** After translation every glossary token `g<n>` must appear exactly once, every protected token `p<n>` exactly once, every run pair `r<n>` once and well-nested. Whitespace and case inside plain tokens are tolerated by the restorer regex.
- **RULE-14 (retry)** On validation failure of a segment: retry once; glossary tokens that failed are dropped from the source (term stays literal text, status `dropped_retry`, result `glossary_applied=false`); if protected/run tokens failed, retry once with run markers removed and per-run translation (8.4 step F). If the second attempt still fails: that segment is returned untranslated and flagged `segment_failed` (UI shows original text for the block with a small "could not translate" marker), the rest of the document is returned.
- **RULE-15** Failed-validation outcomes are cached with `glossary_applied=false` so the same text is not retried repeatedly (until glossary version changes).
- **RULE-16 (rich text)** Only `text` nodes without `code` mark are sent. Never sent: `codeBlock`, `code`-marked text, `mention`, `issueRef`, `image`/`file` nodes, `hardBreak` (token), `emoji`, URLs (inline `http(s)://`, `www.`, `mailto:`; link `href` attrs untouched, only link text is translated, link title/alt attrs are translated only if flagged `translatable_attrs` in node spec: `image.alt`, `link.title` and `table caption`), issue keys matching `\b[A-Z][A-Z0-9]{1,9}-\d{1,9}\b` that resolve to a known team key at request time (unknown prefixes are translated normally), email addresses, `@handles`, `#channels`, `:emoji:` shortcodes, numbers with units are left to the provider.
- **RULE-17 (structure)** Output JSON has the identical node tree, node ids/attrs, mark sets and ordering of non-text nodes as input; only `text.text` values (and listed translatable attrs) change; run boundaries are restored from `r` markers; if a run marker pair is lost after retry, the block is translated per run so marks stay on the right words.
- **RULE-18 (limits)** Max 100 000 source chars per call; above that `422 validation_failed` (`fields: [{path:'target_id', code:'too_large'}]`). KB articles above 100 000 chars use the KB job path, which chunks per top-level block groups of <= 20 000 chars.
- **RULE-19 (cache)** Cache is per segment: key in 8.6. Hit returns restored-glossary text; hit counters update `hits`, `last_hit_at` in a batched async update (not in the request path). `cache_idle_days=0` disables cache read and write (and purges existing rows within 24 h).
- **RULE-20** Source text is never stored in the cache (hash only); `translated_text` is workspace-scoped by RLS.
- **RULE-21 (usage)** Billed chars = number of runes of cache-miss segments as sent to the provider (after placeholders), counted once per provider call that succeeded; failed/transient calls are not billed. Meter flush uses the shared 5 s buffer; soft overshoot documented in 06 13.7.
- **RULE-22 (privacy)** `external_providers_allowed=false`: only providers with `config.local_only=true` are usable (self-hosted LibreTranslate, Bedrock in-region via instance IAM); other providers are marked `blocked_by_privacy` in the UI and skipped; if none usable -> `422 translation_privacy_blocked`. Language detection falls back to the local detector only (never calls a provider). Turning the toggle off writes the audit row and emits `translation_provider.configured`.
- **RULE-23** Admin providers page shows for each provider a "data sent to" statement (provider name, region, whether text is retained per provider docs) - static text from `providers/<name>/disclosure.go` (i18n keys 9.9).
- **RULE-24 (auto mode)** `auto` is honoured only if `translation_settings.auto_mode_allowed` and the team/workspace comment setting `allow_translate`; otherwise the client falls back to `on_demand`. Auto requests are `trigger='auto'`, limited per user by `max_auto_requests_per_hour` (default 600, `429 ratelimited` beyond; UI silently stops auto and shows the manual button).
- **RULE-25** Auto mode never translates content already in `translate_to` (compared by stored `source_lang`; when `source_lang` is null the client calls `/v1/translate/detect` locally-first, see 9.5).
- **RULE-26 (concurrency)** `content_version` mismatch (comment edited meanwhile) -> `409 conflict` with current `content_version`; client discards cached translation and re-requests.
- **RULE-27 (detection)** Local detector `whatlanggo` over text stripped of protected tokens: requires >= 20 letters and confidence >= 0.6, else `lang=null`. Detected value is only a hint; provider detection (when allowed and `detect_language=true`) overrides if confidence higher. `detect_language=false`: no detection at write time; source language is taken from the author's UI language (`user_prefs.ui_language`) for human comments, null otherwise.
- **RULE-28 (soft delete/undo)** Deleting a glossary soft-deletes it (30 d); entries cascade-hidden; cache entries become unreachable (key includes versions, and a deleted glossary is excluded). Restore bumps `version`. Deleting a provider keeps cache rows (key has provider name) until idle purge.
- **RULE-29 (tenant isolation)** All queries carry `workspace_id`; cache keys include no workspace id but PK is `(workspace_id, key)`; automaton cache key includes workspace id.
- **RULE-30 (import origin)** Imported/synced content (`source` `import|sync`) is translatable like native content; no special handling.
- **RULE-31 (sent translation)** When an agent sends a reply using the preview, the comment stores original in `body_json` and translation in `sent_translation_json`; the customer-facing portal/email renders the translation when the customer locale matches `sent_translation_lang` (else original), always with "show original"; staff always see original first with a "sent in <lang>" chip. Editing the comment clears `sent_translation_*` unless the editor re-previews.
- **RULE-32 (KB drafts)** Draft created with `status='draft'`, `is_machine_translated_draft=true`, version `machine_translated=true`, slug = translated title slug (suffix `-<lang>` on collision), `translation_group_id` = source's. Cannot be published until a human with `kb.review` clears `is_machine_translated_draft` (flag cleared on first manual save by the reviewer plus "mark reviewed" button) - enforced in KB publish gate (request to 04). Re-translating an existing draft needs confirmation and writes a new version.
- **RULE-33** Same article/language pair already existing in the group -> `409 conflict` (`code='translation_exists'`).
- **RULE-34** Glossary change during a long job: a job pins glossary versions at start; segments completed use the pinned version; the draft records `glossary_versions` in `change_note`.
- **RULE-35** Max glossary entries: 5 000 per glossary, 50 glossaries per workspace (team/customer scoped glossaries included). Exceed -> `422 validation_failed` code `limit_reached`.
- **RULE-36 (CSV)** Import is atomic per call: all valid rows applied in one tx, invalid rows reported and skipped; version bumped once; BOM and CRLF accepted; formulas (`=`,`+`,`-`,`@` prefixes) are stored as plain text and prefixed with `'` on export (CSV injection guard).
- **RULE-37** Error messages are i18n keys `translation.error.*` returned in `message` through the server catalogue.
- **RULE-38** The tester (`/v1/translate/test`) counts toward usage like any call (flag `test`), is limited to 2000 chars and 30 calls/min/user, and with `skip_provider=true` performs only protect and restore (identity "translation") for glossary debugging with zero cost.

## 8. Backend design
### 8.1 Package layout (`internal/translation`, handler files <= ~80 lines)
```
internal/translation/
  service.go            // Service impl: orchestration (TranslateTarget/TranslateDoc/TestText/Detect)
  chain.go              // provider selection, fallback, circuit breakers
  budget.go             // plan + provider cap checks, usage meter calls
  privacy.go            // external_providers_allowed enforcement
  detect.go             // whatlanggo wrapper + provider detect merge
  cache.go              // key build, batch get/put, async hit counters
  segment/
    extract.go          // RichDoc -> []Block (runs, atoms)
    rebuild.go          // translated blocks -> RichDoc
    tokens.go           // token kinds, render xml/plain, tolerant scan
    protect_inline.go   // URLs, emails, issue keys, literal ⟦⟧
  glossary/
    load.go             // load glossaries by scope chain, version map
    automaton.go        // Aho-Corasick build, LRU cache by (ws, versionsHash, srcLang)
    normalize.go        // normalizeWithMap
    match.go            // candidates, boundary rules, selection
    protect.go          // Protect()
    restore.go          // Restore()
    validate_regex.go
    csv.go              // import/export
    conflicts.go
  providers/
    registry.go
    libretranslate/ google/ aws/ deepl/ bedrock/   // each: adapter.go, errors.go, disclosure.go
  loaders.go            // ContentLoader registry
  http/                 // one handler file per route: translate.go batch.go preview.go test.go detect.go
                        // capabilities.go providers_*.go settings.go usage.go glossaries_*.go entries_*.go import.go export.go conflicts.go kb_draft.go
  jobs/translate_batch.go, jobs/cache_purge.go, jobs/glossary_warm.go
  store/                // sqlc queries per table
```

### 8.2 Pipeline for one call (TranslateTarget / TranslateDoc)
1. `authz.Can` atom; entitlement; load content via `ContentLoader` (or take `DocInput`); settings; providers; resolve `(source, target)`; same-language check.
2. `blocks := segment.Extract(doc)` (8.3). Plain text input = one block, one run.
3. `gl := glossary.Active(ws, teamID, customerID, source)` -> `{automaton, entries, versions map[glossaryID]int}` (cached by versions hash).
4. For each block: `prot := glossary.Protect(block, gl, mode)` (8.4) -> `Protected{Text, Tokens}`; skip provider when `prot` is only tokens/whitespace.
5. Dedupe identical `prot.Text` within the request (keep list of block indexes).
6. Cache lookup (one query `WHERE workspace_id=$1 AND key = ANY($2)`), misses go on.
7. Budget estimate = sum of runes of misses; check plan and provider caps (RULE-6/7). Choose provider (chain).
8. Batch misses (8.5), call `Translator.Translate`, per-segment `Restore` + validation + retry (8.4), write cache (batched upsert), meter usage.
9. Rebuild doc (`segment.Rebuild`), assemble `AppliedTerm` report (aggregate by `entry_id`), emit `translation.completed` in an outbox write (one short tx: outbox row; usage is flushed by meter).
No DB transaction spans the provider call.

### 8.3 Extraction (rich text JSON, ProseMirror/TipTap, ADR-007 schema)
Block containers: `paragraph, heading, listItem>paragraph, taskItem>paragraph, blockquote>paragraph, tableCell>paragraph, tableHeader>paragraph`. Skipped entirely: `codeBlock`, `image`, `file`, `horizontalRule`, unknown nodes (kept as is).
Inline content of a textblock is walked left to right producing a *block string* made of: text runs (consecutive `text` nodes sharing identical mark sets; marks `code` excluded -> atom), run markers for non-empty mark sets, and atom tokens (`mention`, `issueRef`, `hardBreak`, `emoji`, code-marked text, inline image, literal `⟦ ⟧`, URL/email/issue-key found by `protect_inline`).
```go
type Block struct {
    Path   []int   // path into doc for rebuild
    Source string  // block string with structural tokens
    Atoms  map[int]Atom   // p<n> -> original node(s) or literal text
    Runs   map[int]Run    // r<n> -> marks []Mark (attrs retained verbatim, e.g. link href)
}
```
Token syntax, with ids unique per block (counter in order of appearance):
| Kind | Plain mode | XML mode |
|---|---|---|
| protected atom `p` | `⟦p3⟧` | `<x id="p3"/>` |
| glossary `g` | `⟦g1⟧` | `<x id="g1"/>` (+ providers that support it also get `translate="no"` via native markup where the adapter can) |
| run open/close `r` | `⟦r2⟧ ... ⟦/r2⟧` | `<r id="r2"> ... </r>` |
XML mode escapes `& < >` in text as entities and unescapes on restore. Mode chosen by `Caps.Markup`: Google (`mimeType=text/html` with `<x translate="no">`... adapter converts `<x/>` to `<span translate="no" id="..">` and back), DeepL (`tag_handling=xml`, `ignore_tags=x`), LibreTranslate (`format=html`), AWS Translate (plain; AWS keeps `⟦⟧` untouched in testing, validated by the retry path), Bedrock (plain, prompt rule 8.7). Adapters with XML mode must round-trip tokens so the engine only ever sees canonical forms.

### 8.4 Glossary algorithm (exact)
Types:
```go
type Token struct { ID string; Kind byte /*g,p,r*/; Entry *Entry; Original string /*g: matched source text*/ }
type Protected struct { Text string; Tokens map[string]Token; GlossaryIDs []uuid.UUID }
```
`normalizeWithMap(s) (norm []rune, toOrig []int)`: for each rune r of s at index i: `n := unicode.SimpleFold-lowercase(NFKC(r))` (per rune, so length may grow for ligatures: each produced rune maps to i). `term_normalized` in DB uses the same function per rune (reference implementation in `glossary/normalize.go`, shared with the entry save path; collapse runs of whitespace into one space on both sides).

**Protect** (guaranteed baseline):
```
func Protect(block Block, gl ActiveGlossary, tgt string, excluded set[entryID]) Protected:
    text := block.Source                       // already has p/r tokens; they are opaque
    blocked := spansOfTokens(text)              // [start,end) of each ⟦..⟧ / <x../> / <r..> in text
    norm, toOrig := normalizeWithMap(text)
    cands := []
    for hit in gl.AC.FindAll(norm):             // Aho-Corasick over all non-regex entries: hit{s,e (norm idx), entry}
        if entry.ID in excluded: continue
        s, e := toOrig[hit.s], toOrig[hit.e-1]+1  // original rune range
        if overlapsAny(blocked, s, e): continue
        if !boundaryOK(entry.MatchMode, text, s, e, entry.SourceLang): continue
        if entry.MatchMode == exact && !equalsExact(text[s:e], entry.Term): continue
        cands.append({s, e, entry, length: e-s})
    for entry in gl.RegexEntries (not excluded):
        for [s,e] in entry.re.FindAllStringIndex(text, -1):
            if e==s || overlapsAny(blocked, s, e): continue
            cands.append({s, e, entry, length: e-s})
    sort cands by: length desc, scopeRank asc (customer=0, team=1, workspace=2), modeRank asc (exact=0, word=1, case_insensitive=2, regex=3), entry.Priority asc, s asc, entry.ID asc
    chosen := []; occupied := intervalSet{}
    for c in cands:
        if !occupied.overlaps(c.s, c.e): chosen.append(c); occupied.add(c.s, c.e)
    sort chosen by s asc
    out := builder; pos := 0; toks := {}
    for c in chosen:
        id := "g" + itoa(len(toks)+1) + ... // numbering independent from p/r ids: use next free index in the block's counter
        out.write(text[pos:c.s]); out.write(render(id, mode)); toks[id] = Token{id,'g',c.entry,text[c.s:c.e]}; pos = c.e
    out.write(text[pos:])
    return Protected{out.String(), toks ∪ block tokens, gl.IDs}
```
`boundaryOK(mode, text, s, e, lang)`: `case_insensitive` and `regex` -> true; `word`/`exact` -> true if script of text[s] or text[e-1] is in {Han,Hiragana,Katakana,Thai,Lao,Khmer,Myanmar}; else `(s==0 || !isWordRune(text[s-1])) && (e==len || !isWordRune(text[e]))` where `isWordRune = unicode.IsLetter|IsDigit|IsMark|'_'`.

**Restore:**
```
var tokenRe = `⟦\s*(/?)\s*([gpr])\s*(\d+)\s*⟧|<x\s+id="([gp]\d+)"\s*/?>|<r\s+id="(r\d+)">|</r>`
func Restore(translated string, p Protected, tgt string) (out string, applied []AppliedTerm, bad []string):
    // 1 validate counts
    seen := map[id]int; stack := []
    for m in tokenRe.FindAll(translated): id := normalise(m); 
        if kind(id)=='r': open/close handling with stack (close must match top) else seen[id]++
        else seen[id]++
    for id in p.Tokens: want := 1; if seen[id] != want: bad.append(id)  // r: open==1 && close==1
    if len(seen ids not in p.Tokens) > 0: bad.append(those)             // hallucinated tokens
    if len(bad) > 0: return "", nil, bad
    // 2 substitute left to right
    out = tokenRe.ReplaceAllFunc(translated, func(m):
        t := p.Tokens[id(m)]
        switch t.Kind:
          case 'g':
            if t.Entry.Action == keep: record(t.Entry, keep, ""); return t.Original
            r := t.Entry.Replacements[tgt]; if r == "" { r = t.Entry.Replacements[base(tgt)] }
            if r == "": record(t.Entry, keep_fallback); return t.Original
            record(t.Entry, replace, r); return r
          case 'p': return t.Atom   // placeholder resolved by Rebuild into node(s); in text-only mode the literal
          case 'r': keep as structural marker until Rebuild
    )
    return out, applied, nil
```
`g` tokens resolve to text before `Rebuild`; `p` and `r` tokens remain in cached form and are resolved by `segment.Rebuild` (so the cache key can ignore atom contents).

**Validate/retry driver:**
```
func translateSegment(seg, prov, ctx):
    excluded := {}; mode := runsOn
    for attempt := 0; attempt < 2; attempt++:
        pr := Protect(seg.withRuns(mode), gl, tgt, excluded)
        raw := batchedProviderCall(pr.Text)             // see 8.5; attempt 1 is a single-segment call
        out, applied, bad := Restore(raw, pr, tgt)
        if len(bad) == 0: return out, applied, glossaryApplied = (attempt==0 || len(excluded)==0)
        gbad := [ids in bad of kind g]; pbad := [ids in bad of kind p or r]
        for id in gbad: excluded.add(pr.Tokens[id].Entry.ID); mark dropped_retry
        if len(pbad) > 0: mode = runsOff                  // translate each run separately (steps below)
        if attempt == 0 && provider has native glossary for the active glossary and excluded nonempty: attach NativeGlossaryID on retry
    // final failure
    return segmentFailed
```
`runsOff` = split block into its runs: each run is translated as its own segment (p atoms between runs stay outside the string, re-inserted at their position, with a single space-neutral join), still glossary-protected per run. Failure of that also => `segment_failed`.

### 8.5 Batching
```
batches := []; cur := []; curChars := 0
for seg in missesOrderedByDocPosition (dedupe applied):
    n := runeLen(seg.Protected.Text)
    if n > caps.MaxCharsPerReq: split at sentence boundaries (unicode sentence regexp `(?<=[.!?。！？])\s+`) into sub-segments with their own tokens never separated across the split (split only outside token spans and outside run pairs; if impossible -> segment_failed)
    if len(cur)==caps.MaxSegsPerReq || curChars+n > caps.MaxCharsPerReq: batches.append(cur); cur=[]; curChars=0
    cur.append(seg); curChars += n
```
Batches run concurrently up to `config.max_concurrency` (default 4) with context deadline 20 s per call (60 s for KB jobs); AWS adapter issues one call per segment inside the batch. Partial failure of a batch: successful segments are kept (providers return per-segment), others retried through the chain.

### 8.6 Cache
Key: `sha256(len-prefixed fields: "v1", sha256(seg.Protected.Source_without_glossary), source_lang, target_lang, provider_kind+":"+provider_id, sorted "glossaryID:version" of ACTIVE glossaries, markup_mode, formality)`. `seg.Source_without_glossary` = block string after structural tokens and BEFORE glossary tokens (glossary version in the key makes this safe). `translated_text` stores the restored-glossary string still containing `p`/`r` tokens. Upsert:
```sql
INSERT INTO translation_cache (workspace_id, key, source_lang, target_lang, provider, translated_text,
  applied_terms, glossary_versions, glossary_applied, chars, segment_kind)
VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
ON CONFLICT (workspace_id, key) DO UPDATE SET last_hit_at = now(), hits = translation_cache.hits + 1;
-- read (one round trip per request)
SELECT key, translated_text, applied_terms, glossary_applied, chars FROM translation_cache
 WHERE workspace_id = $1 AND key = ANY($2::bytea[]);   -- PK
-- idle purge (jobs-maintenance daily, batches of 5000)
DELETE FROM translation_cache WHERE (workspace_id, key) IN (
  SELECT workspace_id, key FROM translation_cache c
   JOIN translation_settings s USING (workspace_id)
   WHERE c.last_hit_at < now() - make_interval(days => s.cache_idle_days) AND s.cache_idle_days > 0
   LIMIT 5000);        -- relies on (workspace_id, last_hit_at)
```
Hit counters: updated asynchronously in batches of up to 200 keys per 5 s (`UPDATE ... SET hits = hits + v.n, last_hit_at = now() FROM (VALUES ...)`). Provider choice is part of the key, so a provider change misses; fallback-chain results are stored under the provider that served them.

### 8.7 Provider adapters
| Adapter | Transport | Markup | Details |
|---|---|---|---|
| `libretranslate` | `POST {endpoint}/translate` JSON `{q:[...], source, target, format:"html", api_key}`; `/detect`; `/languages` | XML(html) | no native glossary; alternatives disabled; `local_only` from config. Default instance endpoint `translation.default_provider` instance setting; workspace config may set own `endpoint`. |
| `google` | Cloud Translation v3 `translateText`, `mimeType=text/html`, service-account JWT or API key (`api_key` secret) | XML(html), tokens as `<span translate="no" id="..">` | `detectLanguage`; `glossaryConfig` unsupported at launch (D-F24-1); cost estimate USD 20 per 1M chars (config table `pricing.go`, verify). |
| `aws_translate` | `TranslateText` per segment (SDK v2, instance IAM role or `config.role_arn` assume-role, `config.region`), `Settings`: none | Plain | `TerminologyNames` set on retry path from `native_glossaries` (custom terminology, CSV import via `ImportTerminology` on sync); AWS text limit 10 000 bytes: `MaxCharsPerReq=3000` to stay safe for multi-byte; Detect via source `auto`. |
| `deepl` | `POST https://api(-free).deepl.com/v2/translate` `tag_handling=xml, ignore_tags=x, split_sentences=nonewlines, preserve_formatting=1, formality` ; detect via response `detected_source_language` | XML | native glossaries via `/v2/glossaries` (sync per glossary+language pair, `glossary_id`, only on retry path); `api_key` ending `:fx` -> free endpoint. |
| `bedrock` | Converse API, `config.model_id` (default `anthropic.claude-haiku-4-5` family or instance default), temperature 0, max tokens = 1.5x input estimate | Plain | System prompt: "Translate each JSON item from {src} to {tgt}. Never alter, drop, duplicate, or translate tokens that look like ⟦p1⟧ ⟦g2⟧ ⟦r3⟧...⟦/r3⟧; keep them in grammatically natural positions. Keep line breaks. Return only JSON `{\"items\":[{\"i\":0,\"t\":\"...\"}]}`." Input `{"items":[{"i":0,"t":"..."}]}`; response parsed with strict JSON; mismatch of count -> `ErrTransient`. Billed chars = source chars; token usage -> `cost_micros` from model price table; also metered `ai_tokens_*` is NOT incremented (translation_chars only, D-F24-3). Guardrails of F-ai not applied; no prompt logging. |
Common: retries with jitter (2 tries, 250 ms/800 ms) for HTTP 429/5xx before declaring `ErrTransient`; body size caps; response `Content-Length` <= 4x request; TLS only (except LibreTranslate with `config.allow_http` true and `local_only`); SSRF guard: endpoint hostnames resolved and rejected if private/link-local unless `webhooks.allow_private_targets`-style instance flag `translation.allow_private_endpoints` (default false) is true. Keys sealed with `secrets.Seal`, never returned (`has_api_key` only), never logged.

### 8.8 Budget and usage
```go
func (b *Budget) Check(ctx, ws, prov Provider, missChars int64) error {
  if !prov.OwnEndpoint { // plan cap
     lim, unlimited := authz.Limit(ctx, ws, "translation.chars_per_month")
     if !unlimited && usage.Used(ws,"translation_chars","")+missChars > lim { return ErrPlanCap }
  }
  if prov.MonthlyCap != nil && prov.HardCap && usage.Used(ws,"translation_chars","provider:"+prov.ID)+missChars > *prov.MonthlyCap { return ErrProviderCap }
  return nil
}
```
After a successful provider call: `usage.Meter.Add(ws,"translation_chars","",n)` (counted regardless of own endpoint, plan cap simply skips the check) and `Add(..., "provider:"+id, n)`; `translation_usage` upsert comes from the `translation.completed` analytics consumer (rows keyed `(workspace_id, month, provider)`: `chars_translated += chars, requests += 1, cache_hits += cache?1:0, cache_hit_chars += avoided`). `usage.limit_warning` thresholds 80/95/100 computed by the meter. Provider cap warning at 90 % surfaces as an admin banner only.

### 8.9 Native glossaries (optional)
`POST /translation/providers/{id}/sync-glossaries` job: for each active glossary and each (source, target) pair that has `replace` entries, push a provider glossary (DeepL `/glossaries` with TSV of single-word/short entries, AWS `ImportTerminology` CSV) and store `{provider_glossary_id, version}` in `native_glossaries`. Used only when a segment fails validation for glossary tokens (retry attempt 1): the retry sends the segment without the failed placeholders but with `NativeGlossaryID`; stale native glossary version (glossary version > stored) is ignored.

### 8.10 Language detection
`Detect(text)`: strip tokens/URLs/code, require >= 20 letters, `whatlanggo.Detect`; map to BCP-47 base, confidence threshold 0.6; scripts mapping to region variants only from author preferences (never guess `pt-BR` vs `pt-PT`: store base `pt`; glossary base matching covers it). Called synchronously by issue/comment writers (budget < 1 ms for 2 KB; no I/O); provider detect only inside `TranslateTarget` when source is unknown and privacy allows.

### 8.11 KB translation draft job (`jobs-translate`, kind `translation_batch`)
```
func run(job):
  art := kb.GetArticle(source_article_id) (published version or latest draft per request flag)
  pin glossary versions
  res := Service.TranslateDoc(ctxSystem(actor=job.requested_by_id), {Doc: version.body_json, Fields: title, summary, body, Target})
  tx: kb.CreateTranslationDraft(tx, KBDraftInput{SourceArticleID, Lang, Title, Summary, Body, Machine:true, GlossaryVersions})
      outbox: kb_article.translation_linked{machine_drafted:true}
  job.progress per 20 000-char chunk; resumable: completed chunks cached in translation_cache so a retry only re-sends misses.
```
`target_type` for the completed event is `kb_article`. Category/name translation: category names are translated as plain text segments when `include_category` and the actor has `kb.category.manage`.

### 8.12 SQL for admin queries
```sql
-- conflicts view
SELECT e.term_normalized, e.source_lang, array_agg(e.id) AS entry_ids, array_agg(g.scope) AS scopes,
       count(DISTINCT e.replacements) > 1 AS replacement_mismatch
  FROM glossary_entries e JOIN glossaries g ON g.id = e.glossary_id AND g.deleted_at IS NULL
 WHERE e.workspace_id = $1 AND e.deleted_at IS NULL
 GROUP BY e.term_normalized, e.source_lang, e.match_mode
HAVING count(DISTINCT g.id) > 1;          -- uses unique (glossary_id, source_lang, term_normalized, match_mode)
-- glossary load for automaton build
SELECT * FROM glossary_entries WHERE glossary_id = ANY($1) AND source_lang = ANY($2) AND deleted_at IS NULL;  -- (glossary_id, source_lang)
-- usage page
SELECT month, provider, chars_translated, requests, cache_hits, cache_hit_chars, failures, cost_micros
  FROM translation_usage WHERE workspace_id=$1 AND month BETWEEN $2 AND $3 ORDER BY month, provider;  -- PK prefix
```

### 8.13 Transactions, outbox, jobs
- Glossary/entry writes: one tx = row change + `glossaries.version = version + 1` + outbox event + audit where required.
- CSV import: single tx, `INSERT ... ON CONFLICT (glossary_id, source_lang, term_normalized, match_mode) DO UPDATE` (when `on_conflict=overwrite`) else `DO NOTHING`; regex entries validated before tx.
- Automaton cache: in-process LRU (64 entries, key `(ws, versionsHash, srcLang)`), built lazily (<= 5 000 entries builds in < 20 ms); invalidated by version in key (no explicit invalidation needed).
- Jobs: `translation_batch` (KB draft, glossary_warm = re-sync native glossaries), `translation.cache_purge` daily in `jobs-maintenance`.
- Scheduler: none besides purge.

### 8.14 Translation switch-off per workspace, customer and security level (D-F24-5)
Three independent off-switches; any one blocks translation of the content (restrict-only, none can re-enable what another disabled):
| Scope | Storage | Set via |
|---|---|---|
| Workspace | `translation_settings.enabled` (and flag `translation.enabled` as the instance kill switch) | `PUT /v1/translation/settings` |
| Customer | `customers.no_external_translation` | `PUT /v1/translation/scope-switches/customers/{customer_id}` body `{off: bool, expected_version}` |
| Security level | `security_levels.no_external_translation` | `PUT /v1/translation/scope-switches/security-levels/{level_id}` same body |
Also `GET /v1/translation/scope-switches?scope=customer|security_level&off=true` (paged) for the admin list.
**Enforcement (server, single choke point `translation.Gate(ctx, target)` called first in `TranslateTarget`, batch, reply preview, auto mode, KB draft job and glossary tester on real content):** the `ContentLoader` returns `{customer_id, security_level_id}` of the content; the gate denies when workspace is off OR the customer is off (for any comment/issue whose requester or ticket customer is that customer, and KB articles scoped to that customer) OR the issue's security level is off. Denial -> `422 translation_disabled_for_scope` (no provider call, no cache read, no usage charge, no cache write); batch requests return the code per item; auto mode silently skips and never retries; the KB draft job marks the article `skipped_scope_disabled`. Cache rows created before a switch-off are not served while any switch denies (the gate runs before the cache lookup) and are purged by the next `cache_purge` job for that customer/level. Switch changes bump `translation_scope_epoch` (sync), emit `translation.scope_switch.updated` and write an audit event (`security`, before/after).
Capabilities (`GET /v1/translation/capabilities`) returns per-object `translatable: false, reason: scope_disabled` when given content ids so the UI hides the button without leaking which scope (reason code only, no customer name for non-admins).
**UI:** `ScopeSwitchPanel` in `/admin/data/translation/privacy` (list with search, toggle per customer and per security level, confirmation dialog with impact text "Translation will be unavailable for N customers' tickets"); a read-only chip "Translation off for this customer/level" with the same switch for permitted admins on the customer page (F14 embeds the component, no F14 file edits here) and the security-level page (F22 embeds); `TranslateButton` hidden and replaced by a disabled hint `translation.scope_disabled.hint` where the page knows the flag.
**Tests:** gate matrix (workspace on/off x customer on/off x level on/off = 8 combinations, only all-on allows); no provider call counter on denial; batch mixed items; auto mode skip; cache not served after switch-off; customer principal cannot learn the flag source; permission check; audit written; level flag on S1 issue with a local-only provider still blocked (it is a hard off, not a privacy-provider choice); epoch bump refreshes UI without reload.

### 8.15 UI languages vs content-translation languages (D-i18n-2)
The product UI languages at launch are `en`, `en-AU`, `en-GB`, `en-US`, `es`, `es-MX`, `fr`, `fr-CA` (BCP-47 ids; catalogue rules in `i18n-keys.md` 10 and 14). They seed `languages`/`workspace_languages` (03 seed: `fallback_code` en-AU/en-GB/en-US -> en, es-MX -> es, fr-CA -> fr). Content translation (this feature) may target any language a provider supports, but a target must be enabled in `workspace_languages`; for the regional variants, the translate request normalises the provider target to the base language unless the provider supports the region (DeepL `EN-GB`, `EN-US`, `ES-MX`, `FR-CA` where available; otherwise base language plus the variant spelling preference is not applied). `Detect` maps detected languages to the base code only (never guesses region, see 8.10).

## 9. UI design
Feature folder `src/features/translation/` (Shadow DOM module; no global CSS; tokens from the shell theme).

### 9.1 Components
| Component | Props | States |
|---|---|---|
| `TranslateButton` | `{targetType, targetId, field?, contentVersion, sourceLang?, size}` | idle ("Translate"), loading (spinner, 150 ms delay before showing), translated (button becomes "Show original"), error (inline retry), forbidden (hidden), offline (disabled with tooltip), unavailable (no provider/entitlement: hidden) |
| `TranslatedBody` | `{original: RichDoc, translation?: RichDoc, showOriginal}` | renders via the same rich-text renderer; fades crossfade 120 ms (respect reduce-motion); block with `segment_failed` shows original with muted note |
| `TranslationBanner` | `{source, target, provider, appliedTerms?, glossaryApplied}` | "Translated from Spanish. Show original" + provider chip + "n glossary terms" popover (staff only) + "glossary not applied" warning chip |
| `AppliedTermsPopover` | `{terms}` | list: term -> replacement/kept, scope badge; empty state |
| `AutoTranslateController` | headless hook `useAutoTranslate(visibleTargets)` | batches visible targets (IntersectionObserver, debounce 250 ms, max 25 per batch, 3 concurrent) |
| `ReplyTranslatePreview` | `{issueId, bodyDoc, onUse}` in the agent composer | idle, loading, ready (side-by-side original / translation editable), error, language picker defaulting to customer locale, "Send translation" / "Send original" |
| `SentTranslationChip` | `{lang}` on staff view of a comment | "Sent in Spanish" with show original/translation toggle |
| Admin: `ProvidersPage`, `ProviderForm`, `ProviderCard`, `PrivacyPanel` | | loading skeleton, empty ("Add your first provider"), error, forbidden (needs `translation.provider.manage`), saved toast, stale-version conflict dialog |
| Admin: `GlossaryPage` (scope tabs workspace/team/customer, scope picker), `EntryTable` (virtualised, inline edit), `EntryDrawer`, `ImportDialog` (CSV dry-run diff), `ConflictsTab`, `TesterPanel` | | same states + dry-run results |
| Admin: `UsagePage` | | chart of chars per month per provider, cache hit rate, plan limit bar (80/95/100 colour) |
| KB: `TranslateArticleDialog` | `{articleId}` | language picker (enabled languages without existing translation), cost estimate (chars), progress via job events, success -> opens draft with "Machine translated, needs review" ribbon |

### 9.2 Data and sync store
- Reads: `user_prefs` (`translate_mode`, `translate_to`, `show_original`), `workspace_languages`, capabilities (`GET /v1/translation/capabilities`, cached in sync store key `translation:caps`, refreshed on `translation_provider.configured` realtime invalidation).
- Translations live in an in-memory LRU keyed `type:id:field:version:target` (500 entries), also persisted in `sessionStorage`-equivalent IndexedDB table `translation_view_cache` with 24 h TTL and cleared on logout; never part of offline sync set. Offline: cached translations still display, new requests disabled.
- Admin pages: server fetch with TanStack-style query keys; no local index required.
- Mutations: provider/glossary/entry CRUD are non-optimistic for keys and providers, optimistic for entry inline edits (rollback on `409/422` with row highlighted). Settings toggles optimistic with rollback.

### 9.3 Translate button and original toggle
- Per comment (in comment actions menu and visible chip on hover/focus) and per field header (title, description, acceptance criteria, resolution notes). Hidden when: entitlement off, no capabilities, `allow_translate` off, content is in `translate_to` (`source_lang` base equal) unless user pressed "Translate to..." (language picker via the chevron).
- Click -> `POST /v1/translate`; result replaces the rendered body in place (no layout jump: min-height lock then animate), banner shows "Translated from X, show original". Toggle is local state and persisted per user for that item in the LRU; global default via `user_prefs.show_original`.
- Keyboard: `Shift+T` toggles translation on the focused comment/field (`comment.translate_toggle`, request R7).

### 9.4 Preferences
`ui/preferences.md` Translation section: mode (`off`/`on_demand`/`auto`), target language (select from `workspace_languages`), "Show original by default". Auto option disabled with explanation if `auto_mode_allowed=false`. Writes via `PATCH /v1/me/prefs` (existing). Customers see the same three options in the reduced preferences.

### 9.5 Auto mode
1. On mount of an issue/portal ticket, the controller collects visible translatable targets whose `source_lang != translate_to` (null `source_lang` -> local `detect` via `POST /v1/translate/detect` only for the first 3 such items, else treated as unknown and skipped).
2. Sends `POST /v1/translate/batch` with `trigger:'auto'`; results cached in the LRU; new content arriving over realtime follows the same path.
3. Failure/429 -> controller backs off 30 s, then stops after 3 consecutive failures per page view and shows a one-time toast "Auto-translate paused" with manual button still available.
Smoothness (ADR-012): no blocking of render, skeleton shimmer only for the translated body area, requests off main interaction path, results applied in `requestAnimationFrame` batches.

### 9.6 Agent "translate my reply" preview
In composer toolbar (external reply only; hidden for internal notes): button "Translate" (`Mod+Shift+Space` then `T`, request R7). Opens side panel under the composer: left original (editable), right translation (editable rich text). Target default = customer contact `locale`, else ticket `source_lang`, changeable. Actions: "Send translation" (sends comment with original in `body_json` and `sent_translation {lang, doc, provider}`), "Send original", "Retranslate". Preview debounced 600 ms after typing stops only when panel open; each manual retranslate counts usage. A banner warns when the right side was manually edited and the left changes ("translation will be overwritten" confirm). Disabled when `translation.reply_preview` missing.

### 9.7 Admin pages
Route `/admin/data/translation/{providers|glossary|usage|privacy}` (see `ui/admin-data.md` 6).
- **Providers**: cards ordered by priority (drag to reorder -> PATCH priority), per card: status chip, month usage vs cap bar, enable toggle, edit drawer (fields per provider kind: endpoint, region, model id, API key write-only, formality, `local_only`, native glossary toggle, monthly cap, hard/soft), "Test" button (shows latency/result), "data sent to" disclosure text, "Sync glossaries" for DeepL/AWS.
- **Privacy**: toggle "Allow external providers" with explanation and list of providers that would be disabled (confirm dialog), toggles "Allow auto-translate", "Detect language", cache idle days with "0 disables cache" note.
- **Glossary**: scope tabs; table columns term, mode, action, languages with replacements (chips), notes; filters (language, action, search); add/edit drawer with mode explainer (examples); `regex` validation inline with test string; import CSV (dry-run diff) and export; Conflicts tab; **Applied-terms tester**: textarea (<=2000), source/target selectors, optional team/customer context, "Run" -> three columns: protected text (tokens highlighted), provider output, final result with each applied term highlighted and hover showing entry; toggle "No provider (only protect/restore)".
- **Usage**: month selector, stacked bars by provider, KPI cards (chars, requests, cache hit rate, estimated cost), plan limit meter and link to billing.
- Forbidden state: page shows "You need translation admin rights" with request-access link (existing pattern).

### 9.8 KB translation
In KB article menu: "Translate to..." -> `TranslateArticleDialog` (estimate: chars x provider price when known) -> `POST /v1/kb/articles/{id}/translations` -> job progress toast -> draft opens with banner "Machine translated by <provider>. Review before publishing" and "Mark reviewed" (requires `kb.review`), diff view with the source article in side-by-side editor (source read-only).

### 9.9 i18n keys (prefix `translation.`)
`button.translate`, `button.show_original`, `button.show_translation`, `button.translate_to`, `banner.translated_from` (`{source}`), `banner.provider` , `banner.terms_applied` (`{count}`), `banner.glossary_not_applied`, `segment.failed`, `error.lang_disabled`, `error.same_language`, `error.unavailable`, `error.cap_plan`, `error.cap_provider`, `error.privacy_blocked`, `error.rate_limited`, `auto.paused`, `reply.title`, `reply.send_translation`, `reply.send_original`, `reply.retranslate`, `reply.edited_warning`, `reply.sent_in` (`{lang}`), `prefs.mode.off|on_demand|auto`, `prefs.target`, `prefs.show_original`, `prefs.auto_disabled`, `admin.providers.title|add|test|test_ok|test_failed|priority|cap|hard_cap|soft_cap|local_only|api_key_set|disclosure.<provider>`, `admin.privacy.title|toggle|confirm|affected`, `admin.glossary.title|add|import|export|conflicts|tester|mode.exact|mode.case_insensitive|mode.word|mode.regex|mode.help.*|action.keep|action.replace|scope.workspace|scope.team|scope.customer|limit_reached|regex_invalid`, `admin.usage.title|chars|requests|cache_hit_rate|cost|plan_limit`, `kb.translate.title|estimate|draft_banner|mark_reviewed|exists`. Pseudo-locale lint must pass for all.

### 9.10 Accessibility and responsiveness
- Buttons are real `<button>` with `aria-pressed` for the translated state, `aria-live="polite"` region announces "Translated from Spanish" / "Showing original"; translated block has `lang` attribute set to target (and original to source) so screen readers pronounce correctly; focus stays on the button after toggle.
- Side-by-side reply panel stacks vertically below 720 px; admin tables switch to card rows below 640 px; drawers are full-screen sheets on mobile; chips never rely on colour only; tester token highlighting uses underline + label.
- Keyboard: tab order button -> banner link -> popover; `Esc` closes popovers; entry table supports arrow navigation and `Enter` to edit.
- Reduce motion disables crossfade/morph.
- Shadow DOM: popovers/drawers render into the module's portal root inside the shadow root (no body portals); focus-trap library must support shadow roots; fonts and icons from the shell tokens; `lang` attributes set on inner elements, not the host.

## 10. Work units
| ID | Title | Side | Files (create) | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| F24-01 | Normalize + token syntax + tolerant scanner | api | `internal/translation/glossary/module_normalize.go`, `internal/translation/segment/{module_tokens,module_scan}.go` + tests | none | NFKC/lower per rune with offset map golden tests (ß, ﬁ, Turkish İ); token render xml/plain; tolerant regex accepts `⟦ 7 ⟧`, `⟦/ r2⟧` | S | 02,03,05 |
| F24-02 | Glossary automaton + match selection | api | `internal/translation/glossary/automaton.go`, `internal/translation/glossary/match.go`, `internal/translation/glossary/validate_regex.go` | 01 | Longest-match, scope/mode tie-break, overlap, boundary rules incl. CJK; regex budget; 10k entries build < 100 ms; property test no overlaps | M | 03,05 |
| F24-03 | Protect/Restore/validate/retry | api | `internal/translation/glossary/protect.go`, `internal/translation/glossary/restore.go`, `internal/translation/glossary/translate_segment.go` | 01,02 | Pseudocode 8.4 verbatim: duplicate/missing/hallucinated tokens detected; keep fallback; dropped_retry; fuzz test 100k random strings: restore(protect(x)) with identity translator == x | M | 05 |
| F24-04 | Rich text extract/rebuild | api | `internal/translation/segment/extract.go`, `internal/translation/segment/rebuild.go`, `internal/translation/segment/protect_inline.go` | 01 | Structure-preservation property test (non-text nodes unchanged, marks preserved after identity translate with run markers); code/mention/URL/issue-key never in provider payload; golden docs for tables/lists/tasks | M | 02,03 |
| F24-05 | Provider interface, registry, errors, chain+breaker | api | `internal/translation/providers/registry.go`, `internal/translation/providers/chain.go`, `internal/translation/providers/privacy.go` | none | Chain order, circuit breaker, privacy filter tests with fake providers | S | 01..04 |
| F24-06 | Adapters LibreTranslate + DeepL | api | `internal/translation/providers/libretranslate/*`, `internal/translation/providers/deepl/*` | 05 | Contract tests against recorded fixtures; xml tag handling round trip; native glossary sync (DeepL) | M | 07,08 |
| F24-07 | Adapters Google + AWS Translate | api | `internal/translation/providers/google/*`, `internal/translation/providers/aws/*` | 05 | fixtures; AWS per-segment concurrency; terminology import; limits respected | M | 06,08 |
| F24-08 | Adapter Bedrock | api | `internal/translation/providers/bedrock/*` | 05 | JSON protocol, count mismatch -> ErrTransient, prompt snapshot test, cost micros | S | 06,07 |
| F24-09 | Cache + budget + usage metering | api | `internal/translation/cache.go`, `internal/translation/budget.go`, `internal/translation/store/*` | 05; usage meter (06) | key golden vector; 200-key batch get; plan cap/provider cap/cache-hit-when-capped tests; idle purge job | M | 10 |
| F24-10 | Service orchestration + detect | api | `internal/translation/service.go`, `internal/translation/detect.go`, `internal/translation/loaders.go` | 03,04,05,09 | End-to-end with fake provider: source-resolution order, same-language, per-segment cache, partial failure, events emitted (`translation.completed|failed`) | L | 11 |
| F24-11 | HTTP handlers translate/batch/preview/test/detect/capabilities | api | `internal/translation/http/{translate,batch,preview,test,detect,capabilities}.go` | 10 | Contract conformance; authz atoms; customer cannot translate internal comment (IDOR) | M | 12,13 |
| F24-12 | Providers/settings/usage handlers | api | `internal/translation/http/providers_*.go`, `internal/translation/http/settings.go`, `internal/translation/http/usage.go` | 05,09 | keys never returned; `expected_version` 409; privacy toggle disables providers; audit rows | M | 11,13 |
| F24-13 | Glossary + entries + CSV + conflicts handlers | api | `internal/translation/http/glossaries_*.go`, `internal/translation/http/entries_*.go`, `internal/translation/http/{import,export,conflicts}.go`, `internal/translation/glossary/csv.go`, `internal/translation/glossary/conflicts.go` | 01,02 | version bump same tx; CSV dry-run, injection guard; 5000-row import < 2 s | M | 11,12 |
| F24-14 | Content loaders in owner modules | api | `internal/translation/loaders/{comments,issues,kb,docs}.go` (implement the owner-module read interfaces; no edit of owner module files) | 10 interface only | visibility predicates reused; security-level issue invisible -> 404 | M | 11 |
| F24-15 | Sent-translation columns + comment API | api | `db/migrations/translation/comments_sent_translation.sql`, `internal/translation/sent/comment_sent.go` | R3 | both texts stored; edit clears; email uses translation; atom required | S | 11 |
| F24-16 | KB draft job + endpoint | api | `internal/translation/jobs/translate_batch.go`, `internal/translation/http/kb_draft.go` | 10, kb.CreateTranslationDraft | 202 + job; draft flags; `409 translation_exists`; resumable via cache | M | 17 |
| F24-17 | Cache purge + glossary warm jobs | api | `internal/translation/jobs/cache_purge.go`, `internal/translation/jobs/glossary_warm.go` | 09 | purge honours `cache_idle_days`; native glossary sync stores ids | S | 16 |
| F24-18 | UI: translate button, banner, toggle, LRU, caps | ui | `src/features/translation/{TranslateButton,TranslatedBody,TranslationBanner,AppliedTermsPopover}.tsx`, `src/features/translation/store/translationCache.ts`, `src/features/translation/api.ts` | 11 contract (mock) | states per 9.1; show original; `Shift+T`; a11y live region; reduce-motion | M | 19,20,21 |
| F24-19 | UI: auto mode + prefs integration | ui | `src/features/translation/AutoTranslateController.ts`, `src/features/translation/prefs/TranslationPrefs.tsx` | 18 | batches of 25, 3 concurrent, backoff and pause after 3 fails; skips same-language | M | 18,20 |
| F24-20 | UI: reply preview panel | ui | `src/features/translation/ReplyTranslatePreview.tsx`, `src/features/translation/SentTranslationChip.tsx` | 11 mock, 15 | edit both sides; send both; stacked on mobile | M | 18,19 |
| F24-21 | UI: admin providers + privacy + usage | ui | `src/features/translation/admin/{ProvidersPage,ProviderForm,PrivacyPanel,UsagePage}.tsx` | 12 mock | forms validate; key write-only; test result; usage chart; forbidden state | M | 22 |
| F24-22 | UI: admin glossary + tester + import + conflicts | ui | `src/features/translation/admin/{GlossaryPage,EntryTable,EntryDrawer,ImportDialog,ConflictsTab,TesterPanel}.tsx` | 13 mock | virtualised 5000 rows 60 fps scroll; inline edit rollback; dry-run diff; tester highlights tokens | L | 21 |
| F24-23 | UI: KB translate dialog + draft ribbon | ui | `src/features/kb/translate/TranslateArticleDialog.tsx` | 16 mock | job progress; draft opens with ribbon; mark reviewed | S | 21,22 |
| F24-24 | Seed, fixtures, mocks | infra | `internal/translation/testdata/*`, `src/features/translation/mocks/*`, `internal/translation/testkit/fake_translator.go` (deterministic reverse-words provider with token preservation switches) | 05 | fixtures for each adapter; fake provider can inject token loss | S | all |
| F24-25 | Contract tests | api | `internal/translation/http/contract_test.go` | 11,12,13 | all operations in `contract/translation.yaml` conformance incl. error codes | S | 26 |
| F24-26 | E2E | infra | `e2e/translation/*.spec.ts` | 18-23 | scenarios in 11.7 pass on Floci + fake translator | M | none |
| F24-27 | Scope switch-off gate + endpoints | api | `internal/translation/gate.go`, `internal/translation/http/scope_switches_{list,customers_put,levels_put}.go`, `internal/translation/gate_test.go` | 10,11, data-model R8 | 8.14 enforcement: 8-combination gate matrix, no provider call on denial, batch per-item code, cache not served, audit + epoch + event, permission `translation.provider.manage`, contract conforms | M | 18 |
| F24-28 | UI: scope-switch panel + chip + hint | ui | `src/features/translation/admin/ScopeSwitchPanel.tsx`, `src/features/translation/ScopeDisabledChip.tsx`, `src/features/translation/useTranslationScope.ts` | 27 mock | list/search/toggle/confirm with mock; chip embeddable by F14/F22; button hidden when `translatable:false`; keyboard + aria; i18n keys | M | |
| F24-29 | Scope-switch tests (integration + e2e) | infra | `internal/translation/scope_switch_integration_test.go`, `e2e/translation-scope/scope-switch.spec.ts` | 27,28 | scenarios: customer off hides button and 422 via API; level off blocks S1 issue; workspace off wins; re-enable restores; audit visible | S | 26 |
| F24-30 | Optional: dashboard translation importer (reuse overlapping strings) | api | `tools/i18n/import-dashboard/{main,flatten,match,report}.go`, `tools/i18n/import-dashboard/testdata/*` | i18n-keys.md 8, 03 languages seed | reads `UI/dashboard/src/translations/{es,es_MX,fr,fr_CA}.js` (nested objects, `%s` printf args), flattens, matches to Draqen keys only where the dashboard English value equals a Draqen English value after normalisation, converts `%s` to a named ICU argument only when the Draqen key has exactly one argument, writes matches as `suggested` entries in the TMS import file (never straight into `locales/`), prints a report of matched, unmatched and skipped; locale id mapping `en_AU -> en-AU`, `es_MX -> es-MX`, `fr_CA -> fr-CA`; idempotent; golden test | M | |

**As built (batch 9, F24-01, `draqen-api` PR #68, merge `663dff58`; two review rounds):** pure library, requirements unchanged. Files are `glossary/module_normalize.go` and `segment/module_tokens.go`, `module_scan.go` (the row named `normalize.go` and `tokens.go`; `make lint-platform` rejects those module file names; owner-approved Dec 5 2026, batch 44, B44-18 (B9-8): the lint rule stays and the unit row was corrected to the allowed names). `go.mod` moves `golang.org/x/text` from indirect to direct (already in the licence audit). The scan signature is `Scan(...) ([]Token, error)`: `ErrScanTooLarge` above 1 MiB and `ErrScanTooManyTok` above 10,000 tokens (limits are proposals; RULE-18 bounds the source of a call, not provider output). Normalisation is NFKC per rune, then each rune is replaced by the smallest rune of its `unicode.SimpleFold` orbit (a non-mark preferred) lowercased, so runes that are simple-fold equal normalise alike; white space collapses to one space. Plain tokens are case-tolerant (kind canonicalised to lowercase, XML forms stay case-sensitive). A kindless `⟦ 7 ⟧` is returned with `Valid=false` and a validator must treat it as bad. A close of kind g or p and an overflowing number are also returned invalid. **Open owner questions:** O1 confirm the fold rule as the `term_normalized` reference before F24-13 persists it; O2 file names; O3 whether a kindless token is valid syntax (card and 8.4 conflict); O4 the scan limits; O5 whether XML forms should be case-tolerant too. Evidence: `review/wave1-batch9/F24-01.md`, `F24-01-R2.md`, `F24-01-RESOLUTION.md` (22 of 22 mutations killed).

**As built (batch 14 part 3, `draqen-api` PRs #99 and #104):**
- **F24-02 (#99).** `internal/translation/glossary`: `Match` returns `([]Match, error)`; `ErrTooManyCandidates` caps candidates at `min(250000, 8*runes+64)`; equal-span matches are deduplicated. F24-13 must pass `clock.System()` to `ValidateRegex`.
- **F24-04 (#104).** `internal/translation/segment`: Unicode-aware protection of URLs, emails, handles and hashtags; URL cap 8 KiB; limits 1 MiB per text node, 10,000 matches per rule, 2 MiB per document, 20,000 nodes, depth 32; helpers `ValidateBlock` and `RequireText`. Other schemes (`ftp:`, `tel:`, `file:`, `//host`) are not protected (owner question: add `ftp:`, `tel:`, `sms:`). Deviation from RULE-16: `image.alt`, `link.title` and table captions are not translated. XML unescape decodes `&quot;`, `&apos;` and numeric references, which changed one F24-01 `TestEscape` assertion.

**As built (batch 14 part 4, `draqen-api` PRs #105, #106 and #112; main `83d10707`):**
- **F24-05 (#105).** `internal/translation/providers`: `Translator` interface, registry, chain, circuit breaker and a privacy filter. Adapter contract: honour `ctx` (a provider that ignores it blocks the chain) and keep segment text out of error strings (error text may carry it). `Request.Hint`, `Source` and `NativeGlossaryID` skip the privacy filter, so callers must keep user content out of them. Caps are not enforced in the chain (F24-10). Follow-up: an unsettled breaker probe ticket wedges the half-open state after a panic or hang (probe lease plus `defer` settle).
- **F24-03 (#106).** Glossary protect, restore, validate and retry over the F24-04 segment helpers; the result has a `Retried` flag. More than 10,000 matches of one term exceed the segment token scan limit (protect fewer or none). `Validate` accepts whitespace-tolerant tokens: confirm that `Rebuild` normalises them.
- **F24-09 (#112).** Cache, budget and usage metering. Dedupe keys cover hits and commit or close. `Reserve` takes advisory lock `translation-budget:<ws>:<yyyy-mm>` and then the `translation_usage` row; `Commit` takes only the row (lock-order table in `data-model/02` section 3.1). Open owner items: request-id idempotency is process-local (durable option: consumer inbox of `translation.completed`, or a new table), and which plan-usage source the cap reads (ledger or `usage.Meter`).

**As built (batch 14 part 5, `draqen-api` PR #116, main `b35b46eb`):** F24-06 LibreTranslate and DeepL adapters. Follow-ups: a glossary TSV test for newline-only input is missing; the LibreTranslate html mode for XML-marked segments needs a check against a real instance; `allow_http` for a self-hosted LibreTranslate is unsupported (safehttp is https-only: owner decision); `NativeGlossary` has no language pair; hints must not carry user content.

**As built (batch 14 part 6, `draqen-api` PR #123, main `632c0b93`):** F24-07 and F24-08. Google: plain HTTPS v3, service account only, no SDK. AWS Translate: SDK, per segment, concurrency 4 by default (max 16), `ImportTerminology`; Detect bills a translation. Bedrock: Converse, strict JSON, hint allowlist, no price table (cost is nil unless configured). Two `providerimports` allow rows; SDK bumps. OWNER decisions: Google API key option unsupported (v3 needs OAuth); assume-role (`role_arn`) not built (needs STS); Bedrock price and model defaults. Follow-ups: the adapter cannot verify placeholder survival (the engine does); token exchange queues concurrent callers.

## 11. Test plan
### 11.1 Unit (glossary and segmentation)
- Protect/Restore: `keep` ("Draqen" stays), `replace` with `es` and missing `fr` (keep fallback), base-language fallback `pt` for `pt-BR`, phrase "continuous delivery" vs word "delivery" (longest wins), overlapping equal length (customer beats team beats workspace), `word` vs `exact` vs `case_insensitive` ("backlog", "Backlog", "backlogs"), CJK without spaces, entry whose term is a whole sentence (no provider call), regex entry with RE2 limits, term inside URL/code/mention not matched, token duplicates/missing/hallucinated -> retry -> `dropped_retry`, `glossary_applied=false` cached.
- Identity-translator fuzz: random Unicode strings with tokens, `Restore(Protect(x)) == x`.
- Rich text: nested lists, task items, tables, blockquote, link text only, bold in the middle of a sentence (run markers), comment-anchor marks, hard breaks, code mark, mention in sentence, URL + `DQ-123` + unknown `ABC-9` prefix, empty paragraphs, >100k chars -> 422.
- Cache key golden vectors; changing glossary version, provider, markup mode or formality changes key; identical text different URL shares cache and restores own URL.
### 11.2 Contract
OpenAPI conformance for each path (valid/invalid bodies, 402 without entitlement, 403 per atom, 409 stale `expected_version`, `Idempotency-Key` replay returns same result and meters once).
### 11.3 Integration (Floci/docker)
LibreTranslate container for real round trip with tokens; Bedrock adapter against Floci stub; AWS Translate stub; DeepL/Google replay fixtures. Chain fallback: first provider returns 500 -> second serves; both cap-exceeded -> `cost_exceeded`. Usage: translate 3 comments -> `usage_counters` and `translation_usage` match billed chars; second pass is 100 % cache hits with `chars=0`. KB draft job end to end creates draft with flags and group link and survives worker restart (resume from cache).
### 11.4 Security
Tenant isolation (cache row of workspace A unreachable from B even with same key; automaton cache keyed by ws); IDOR (translate internal comment as customer -> 404; other customer's ticket -> 404; security-level issue (S1) -> 404); provider endpoint SSRF (private IPs, DNS rebinding, redirects blocked); API keys never in responses/logs/events (grep test over logs); regex ReDoS (RE2 only, budget); CSV injection; privacy toggle (non-local providers never called, verified by provider fake call counter); body of `translation.completed` has no text; reply-preview atom required to store `sent_translation`; rate limits and auto-mode throttle; tester limited to 2000 chars.
### 11.5 Performance (budget `15-performance-budget.md`)
- Cache-hit translate of a 5 KB comment p95 < 120 ms server time; miss with fake provider p95 < 150 ms excluding provider time.
- Protect for a 2 KB block with 5 000 entries < 3 ms (automaton), build < 100 ms per (ws, versions).
- Batch of 25 auto-mode comments (all hits) p95 < 250 ms.
- 100k-char KB job completes < 60 s with fake provider at 4 concurrency; memory < 100 MB per job.
- Entry table 5 000 rows: scroll 60 fps, edit latency < 100 ms optimistic.
### 11.6 Accessibility and i18n
axe on all admin pages and the button/banner states; screen reader announcements; keyboard-only flow (translate, toggle, open applied terms); pseudo-locale (long strings, RTL) renders without truncation; translated blocks carry `lang`/`dir` (RTL target like `ar` renders `dir=rtl` for the translated block only).
### 11.7 E2E scenarios
1. Agent sees Spanish comment, clicks Translate, banner shows, Show original works, reload keeps view per prefs.
2. Admin adds glossary entry "Backlog" `keep` and "Ticket" `replace` es->"Caso", tester shows applied terms, translation result honours them, glossary version bump invalidates cache (miss then hit).
3. Auto mode on a thread of 12 mixed-language comments translates only foreign ones; same-language skipped; throttle honoured.
4. Agent writes reply, previews into Spanish, edits translation, sends; customer portal shows Spanish with show original; email contains Spanish.
5. Privacy toggle off disables Google; translate falls to local LibreTranslate; with none local -> clear error.
6. Plan cap reached -> banner, cache hits still work, admin notification `usage.limit_reached`.
7. KB article translated to French draft, needs review, publish blocked until reviewed.
### 11.8 Migration tests
Added columns/indexes (R2, R3, R4, R5) apply on a populated DB with zero downtime (`CREATE INDEX CONCURRENTLY`), rollback script drops them, existing comments unaffected.

## 12. Observability
- Structured log fields: `ws`, `user`, `target_type`, `target_id`, `provider`, `source`, `target`, `segments`, `cache_hit_segments`, `billed_chars`, `latency_ms`, `glossary_ids`, `glossary_applied`, `error_code`, `trigger` (button|auto|preview|test). Never log source/translated text or keys.
- Metrics: `translation_requests_total{provider,result}`, `translation_billed_chars_total{provider}`, `translation_cache_hit_ratio`, `translation_segment_failed_total{reason}`, `translation_glossary_validation_failed_total{kind}`, `translation_provider_latency_ms{provider}` (histogram), `translation_circuit_open{provider}`, `translation_cap_blocked_total{cap}`, `translation_auto_throttled_total`, `glossary_automaton_build_ms`, `glossary_automaton_cache_hit_ratio`.
- Traces: span per stage (`extract`, `protect`, `cache.get`, `provider.call` with `provider` and `segments`, `restore`, `rebuild`).
- Alarms: provider error rate > 20 % for 5 min (page ops), circuit open > 10 min, `segment_failed` ratio > 5 % (placeholder breakage suggests provider regression), cache hit ratio < 20 % after warm-up (info), instance-level LibreTranslate latency p95 > 3 s.
- Dashboard "Translation": requests by provider, cache ratio, chars vs plan limits (top workspaces), validation failure rates, KB job durations.

## 13. Rollout
- Entitlement key `translation` (Plus and above, `16-editions-and-plans.md`); limit `translation.chars_per_month` proposed Plus 1 000 000, Enterprise 10 000 000, Free/Basic/Pro 0 (feature hidden) (D-F24-2, pending D-auto-13).
- Feature flags (`feature_flags`): `translation.enabled` (kill switch for all endpoints: `503 feature_disabled`, UI hides), `translation.auto_mode`, `translation.bedrock`, `translation.kb_drafts`; default on in dev/staging, ramp 10 % -> 100 % over a week in prod (workspace-level).
- Migration order: 06 tables (exist) -> R2/R4/R5 -> 02 R3 -> deploy API -> UI. Backfill: none. Existing `source_lang` nulls are filled lazily.
- Instance config `translation.default_provider` seeded `libretranslate` pointing to the platform LibreTranslate deployment (infra unit in `05-deployment`), size 2 vCPU / 4 GB with languages preloaded.
- Docs to update: ADR-009 (Proposed -> Accepted), `ui/admin-data.md` 6, `ui/issue-detail.md`, `ui/customers-support.md`, `ui/knowledge-docs.md`, `08-keyboard-shortcuts.md` (R7), admin help "What is sent to translation providers".

## 14. DECISIONS-NEEDED
- **D-F24-1** Google native glossary (needs GCS bucket). Options: (a) skip, placeholders only; (b) implement via GCS per workspace. **Default (a)**. Impact if wrong: slightly worse grammar around forced terms on Google only; adding later is additive.
- **D-F24-2** Plan numbers for `translation.chars_per_month` and whether self-hosted (workspace-owned endpoint) usage is exempt. Options: (a) Plus 1M / Enterprise 10M, own-endpoint exempt; (b) all providers counted; (c) unlimited with only provider caps. **Default (a)**. Impact: pricing/margin; part of D-auto-13 (ASK USER).
- **D-F24-3** Count Bedrock translation tokens in `ai_tokens_*`? Options: (a) no, only `translation_chars`; (b) both. **Default (a)**. Impact: double counting against AI quota if wrong.
- **D-F24-4** Language detector library: (a) `whatlanggo` light; (b) `lingua-go` accurate but 100+ MB RAM. **Default (a)** with provider detection override. Impact: wrong source languages on short texts.
- **D-F24-5** Opt-out per security level (S1) or customer. **ANSWERED (batch 7): (b)** translation can be switched off per customer and per security level in addition to the workspace switch (flag `no_external_translation`; see 8.14).
- **D-F24-6** `exact` mode semantics (case-sensitive whole-word, chosen) vs case-sensitive substring. **Default whole-word**. Impact: admins expecting substring use `case_insensitive`/`regex`.
- **D-F24-7** Auto mode on public KB site for anonymous visitors. Options: (a) not supported (staff/customer shells only); (b) on-demand button on public site with strict per-IP limits. **Default (a)**. Impact: KB SEO languages rely on human/draft translations instead.

## 15. Definition of done
- [ ] All 26 work units merged; `contract/translation.yaml` published and conformance tests green.
- [ ] Protect/restore pseudocode implemented exactly; fuzz and golden tests pass; retry and `glossary_applied=false` behaviour verified.
- [ ] All five adapters pass fixture contract tests; privacy toggle blocks non-local providers (proved by call counters).
- [ ] Rich-text structure-preservation property tests pass; no code/mention/URL/issue key ever reaches a provider (payload-inspection test).
- [ ] Cache keyed with glossary versions; glossary edit invalidates; idle purge works; source text never stored.
- [ ] Plan cap and provider caps enforced, cache hits served when capped, usage page matches `translation_usage` and `usage_counters`.
- [ ] Translate button, show original, auto mode, reply preview (both texts stored), admin Providers/Glossary/Usage/Privacy pages, KB draft flow complete with all states (loading/empty/error/forbidden/offline).
- [ ] Authz atoms, entitlement, IDOR/tenant isolation security tests green; keys never leak.
- [ ] Performance targets met; a11y (axe, keyboard, `lang`) and pseudo-locale checks pass.
- [ ] Observability metrics, alarms and dashboard live; kill switch tested.
- [ ] Docs updated (ADR-009 status, UI docs, shortcuts); decisions D-F24-1..7 recorded in `98-decisions-register.md` by the integrator.
