# i18n architecture and key conventions (draft v0.1)

Status: **draft for review**. Scope: everything about UI text, its keys, and how text is composed, loaded, formatted and translated. Builds on ADR-009 (languages and glossary), ADR-012 (client engine, shadow root), `ui/admin-workspace.md` (terminology, regional), `ui/preferences.md`, `ui/inbox.md`, `12-api-conventions.md` §7 (errors), `catalogs/events.md` §4.2 (notification types), `data-model/03-workflow-fields-config.md` (`terminology` 3.19, `languages` 3.27, `workspace_languages` 3.28, `user_prefs` 3.34, `ui_string_overrides` 3.35, `field_configs` label/help overrides).
Anything marked **(proposal)** is not yet in another doc and is listed in section 22 as a decision.

## 1. Purpose and the five kinds of text
| # | Kind | Source of truth | Translated by | Where covered |
|---|---|---|---|---|
| 1 | **Catalogue UI text** (buttons, menus, errors, empty states) | `locales/<lang>/<ns>.json` shipped with the product | Translators (our workflow, section 15) | this doc |
| 2 | **Renamed terms** (14 words, singular+plural) | `terminology` table per workspace and language | Workspace admin | sections 5, 6 |
| 3 | **Admin-authored labels** (field label/help, status/label/priority names, gate messages, branding legal text) | `*_i18n` jsonb columns (`{ "<bcp47>": "<text>" }`) | Workspace admin | section 6 |
| 4 | **Server-rendered text** (emails, notification text, SLA/rule messages, API `message`) | server catalogues, same file format | Translators | section 7 |
| 5 | **Content written by people** (title, description, comments) | the database row | On-demand machine translation, never destructive (ADR-009) | section 16, **not** keys |

Hard rule: kinds 1 and 4 use keys. Kinds 3 and 5 are data and never get a catalogue key. Webhook payloads and API field names/enums are never localised.

## 2. Terms used here
`lang` = BCP 47 code from `languages.code` (`en`, `es`, `pt-BR`, `ar`). `ns` = namespace = one JSON file per language. `source locale` = `en` (the only locale developers edit). `ICU` = ICU MessageFormat (the subset in section 4).

## 3. Key naming
Pattern: `<area>.<feature>.<element>.<state>` — lowercase, `snake_case` segments, dot-separated, 3 to 5 segments, ASCII only.

| Segment | Meaning | Examples |
|---|---|---|
| `area` | **Equals the namespace name** (first segment = file name), so a key is globally unique and the loader knows which file to fetch | `shell`, `list`, `detail`, `create`, `inbox`, `prefs`, `admin`, `errors`, `notify`, `empty`, `a11y`, `shortcuts`, `kb`, `common` |
| `feature` | The page section or component | `sidebar`, `modal`, `bulk`, `terminology` |
| `element` | The thing carrying the text | `new_issue`, `submit`, `status` |
| `state` | What role or state the text plays; the **only** place roles are expressed | `label`, `placeholder`, `aria`, `tooltip`, `help`, `title`, `body`, `cta`, `empty`, `error`, `confirm`, `toast`, `summary` |

Rules:
1. Keys describe **purpose, not wording** (`create.modal.submit.label`, never `create.create_issue_button`).
2. Do not put a term in a key (`list.row.create_subissue`, not `list.row.create_sub_issue_ticket`). Terms are tokens (section 5).
3. One concept = one key; reuse `common.*` only for text that is truly generic (Save, Cancel, Retry). Do not reuse a key across contexts that could translate differently (e.g. "Close" as verb vs "Closed" as status): create two keys.
4. Never build a sentence from fragments (`"You have" + n + "items"`). One key = one complete sentence with arguments.
5. A key's meaning can be refined but not reversed; if the meaning changes, create a new key and deprecate the old one (section 19).
6. Interpolation arguments are `camelCase` and documented in the context comment (section 15). Reserved argument names: `count` (plural), `name`, `key` (issue key), `actor`, `requestId`, `date`.
7. Error keys follow the API: `errors.<code>.message` where `<code>` is the stable `code` from `12-api-conventions.md` §7; field-level validation codes use `errors.field.<code>`.
8. Shortcut action labels are keyed by the `shortcuts.json` id: `shortcuts.action.<id>`.
9. Max key length 80 chars; max English value 500 chars (same cap as `ui_string_overrides.value`).

## 4. ICU MessageFormat usage
Library: a maintained ICU-capable formatter (FormatJS `intl-messageformat` or equivalent) compiled once per (lang, namespace, term epoch) and cached. Allowed constructs:

| Construct | Syntax | Rule |
|---|---|---|
| Argument | `{name}` | plain text only; arguments are never HTML |
| Plural | `{count, plural, =0 {…} one {…} other {…}}` | `other` mandatory; use `#` for the number; exact `=0`/`=1` allowed for wording, not for grammar; the translator must supply every CLDR category of the target language (section 14) |
| Select | `{kind, select, a {…} b {…} other {…}}` | for enum arguments only (`outcome`, `direction`); `other` mandatory; never select on a user-supplied string |
| Selectordinal | `{n, selectordinal, one {#st} two {#nd} few {#rd} other {#th}}` | only where ordinals are shown (rare; none in the starter set) |
| Number | `{n, number}`, `{n, number, ::percent}`, `{v, number, ::unit/megabyte}`, `{n, number, ::currency/EUR}` | **skeletons only** (`::`), never custom patterns; delegated to `Intl.NumberFormat` |
| Date/time | `{d, date, ::yMMMd}`, `{d, time, ::jm}`, `{d, date, ::yMMMdjm}` | skeletons only; delegated to `Intl.DateTimeFormat`; honours user/workspace overrides (section 13) |
| Rich text | `<b>…</b>`, `<link>…</link>` tag arguments | only whitelisted tag names (`b`, `i`, `code`, `link`, `kbd`); the component supplies the renderer, so translators cannot inject markup; no raw HTML ever |
| Escaping | `'{'` and `''` | standard ICU apostrophe rules; lint checks balanced quotes |

**Gender.** The product stores no grammatical gender for people, so `select` on gender is **not used**; write neutral sentences ("Assigned to {name}"). Gender of *terms* in gendered languages is handled by the `forms` column of `terminology` (section 5). Decision D-i18n-6 covers adding a user gender field later.
**Nesting.** Plural inside select inside plural is allowed up to depth 3; deeper is a lint error (translators cannot maintain it).
**No concatenation of translated pieces in code**, and no `if lang == …` branches in components.

Examples
```
"list.bulk.bar.selected": "{count, plural, one {# {term.issue.one|lower} selected} other {# {term.issue.other|lower} selected}}"
"detail.section.sla.breaches_at": "Breaches {date, date, ::yMMMdjm}"
"admin.regional.language.incomplete": "{language} is {pct, number, ::percent} translated; missing text appears in {fallback}."
```

## 5. Renameable terms: term tokens
The 14 renameable terms (`terminology.term_key`; the `en` default of `version` is **Release / Releases** since batch 28, Linear name first; the key stays `version`; the `es` and `fr` seeds below stay "Versión" and "Version" until native review, open question): `issue`, `sub_issue`, `team`, `project`, `milestone`, `cycle`, `customer`, `label`, `component`, `version`, `workspace`, `status`, `priority`, `resolution`. Issue **types** are separate data (`issue_types.name_i18n`) and are not tokens.

### 5.1 Token grammar
```
{term.<term_key>.<number>}            number = one | other
{term.<term_key>.<number>|lower}      locale-aware lower-casing (modifier)
{term.<term_key>.<number>@<form>}     optional grammatical form from terminology.forms (e.g. @genitive); falls back to the plain value
```
- Tokens are **not** ICU arguments. They are substituted by a **pre-pass** when a catalogue is compiled for a workspace: `compile(lang, ns, terminologyEpoch)`. The substituted value is ICU-escaped (`{`, `}`, `'`, `<`) so an admin cannot inject syntax or markup. The compiled result is cached per `(workspace, lang, ns, terminology_epoch)`; a `terminology.updated` event / epoch bump recompiles on the next render with no reload (same mechanism as `ui_string_overrides`, doc 03 §3.35).
- Plural agreement is solved by choosing the token number **inside** the plural branches (`one {# {term.issue.one|lower}} other {# {term.issue.other|lower}}`). Never write `{term.issue.one}s`.
- Stored values are display-form (sentence case, as the admin typed or the catalogue seeded, e.g. "Issue"). The token yields that value unchanged; mid-sentence usage in the catalogue **must** carry `|lower`. `|lower` is a no-op for languages flagged `term_lowercase=false` (e.g. German nouns, **proposal** new column on `languages`, D-i18n-4). The inventory below already applies this (every non-initial token has `|lower`).
- Sub-issue is its own term (`{term.sub_issue.one}`); never compose "sub-" + issue.

### 5.2 Resolution order for one term
For workspace W, user language L:
1. `terminology(W, term_key, L)`, if a row exists.
2. Language fallback chain of L (section 10): the row for each language in the chain, in order.
3. Catalogue default: `common.term.<term_key>.one` / `common.term.<term_key>.other` shipped in each `locales/<lang>/common.json` (28 keys per language; also the seed values of the Terminology page's "Default" column; listed as `admin.terminology.term.*` for the page's row labels).
4. `en` catalogue default.

A language row is used only if **both** `singular` and `plural` are set (service-enforced by the 1..60 char constraint). There is no plan limit on terminology (Free = Linear's Free limits only, D-F03-5); all 14 terms are editable on every plan.

### 5.2.1 Term rules for the launch languages (D-i18n-2)
- **Seed values** (catalogue defaults `common.term.*`, singular / plural; native review required before release): `es`: Incidencia / Incidencias, Subincidencia / Subincidencias, Equipo / Equipos, Proyecto / Proyectos, Hito / Hitos, Ciclo / Ciclos, Cliente / Clientes, Etiqueta / Etiquetas, Componente / Componentes, Versión / Versiones, Espacio de trabajo / Espacios de trabajo, Estado / Estados, Prioridad / Prioridades, Resolución / Resoluciones. `fr`: Ticket / Tickets, Sous-ticket / Sous-tickets, Équipe / Équipes, Projet / Projets, Jalon / Jalons, Cycle / Cycles, Client / Clients, Étiquette / Étiquettes, Composant / Composants, Version / Versions, Espace de travail / Espaces de travail, Statut / Statuts, Priorité / Priorités, Résolution / Résolutions. `en`: Issue / Issues, Sub-issue / Sub-issues, Team, Project, Milestone, Cycle, Customer, Label, Component, Version, Workspace, Status, Priority, Resolution (plural with `s`; "Priorities", "Resolutions"). Regional files override a term only when the regional word differs (e.g. `fr-CA` none at launch).
- **Lower-casing:** `languages.term_lowercase = true` for all eight languages (D-i18n-4); `|lower` uses the language's locale. Spanish and French common nouns are lower case mid-sentence.
- **Articles and agreement:** Spanish and French nouns have gender and French elides (`l'équipe`, `d'incidence`). Catalogue strings for `es`/`fr` are written **without articles and without agreeing participles/adjectives around term tokens** where possible (use imperatives and noun phrases: "Crear {term.issue.one|lower}", "Nouveau {term.issue.one|lower}" is avoided in favour of "Créer {term.issue.one|lower}"). Where agreement cannot be avoided, the term row carries `forms.gender` (`m|f`, seeded for the defaults above) and the runtime injects `{termGender_<term_key>}`; the message uses `{termGender_issue, select, f {…} other {…}}`. Strings that need this are listed in `_context` with `agreement:true`; admin renames keep the gender editable (Terminology page shows a gender select for `es`/`fr`).
- **Register:** `es`, `es-MX`: informal "tú" neutral imperative; `fr`, `fr-CA`: "vous" (D-i18n-6).

### 5.3 Where terms are used
Sidebar, list headers, dialogs, toasts, shortcuts help text, command menu, emails and notification text (server renders with the **recipient's** language and the same `terminology` rows). Not used: API error `code`s, enum values, webhook payloads, URLs, CSV/JSON export headers (stable English identifiers), audit log action ids.

### 5.4 Pitfalls the tokens do not solve (documented, not hidden)
Gender/case agreement in languages that need it around a renamed noun (articles, adjectives): translators write catalogue sentences that avoid agreement ("{term.issue.one}: {title}"), and admins may fill `forms`. A sentence that cannot be made safe uses a noun-free wording. The admin Preview panel (admin-workspace §2) renders the sidebar, list header and sample issue with the compiled catalogue so wrong grammar is visible before saving.

## 6. Composition: catalogue, terms, overrides, labels
### 6.1 Order of lookup for catalogue text (binding, from doc 03 §3.35)
`ui_string_overrides(W,key,L)` (internal/support only; not exposed to admins) → catalogue string for L (with term pre-pass) → fallback chain (section 10) → `en`. The override value is itself ICU and may contain term tokens.

### 6.2 Admin-authored labels (kind 3) are **not** catalogue keys
`field_configs.label_override` / `help_override` merge per layer into `effective_field_configs.label_i18n` / `help_i18n` (doc 03, field layers). The client resolves a field label as:
1. `label_i18n[userLang]`
2. `label_i18n[workspaceDefaultLang]`
3. catalogue name of the field: `admin.fields.builtin.<field_key>.label` (built-in fields) or the custom field's `name` (custom fields have no catalogue entry; their `name_i18n` follows the same 1 → 2 → `name_default` steps)

Help text: same chain; if none, no help is shown (never fall to another field's help).
Status/priority/label names behave the same via `name_i18n` → `name_default`; for customers, `customer_label` (R24) wins if set.
Admin text may contain ICU placeholders only where doc 03 allows (`message_i18n` on gates); everywhere else plain text, no HTML.

### 6.3 Using a label inside a catalogue sentence
Catalogue strings receive the **already resolved** label as an argument, e.g. `errors.field.required` = `"{field} is required."` with `field` = the resolved label from 6.2. Components never hard-code a field name in a sentence.

### 6.4 What admins can and cannot change
| Admin can | Admin cannot |
|---|---|
| Rename the 14 terms per language | Override arbitrary catalogue keys (`ui_string_overrides` is internal) |
| Set label/help per field, per team/type layer | Change error messages, notification templates (they use terms and labels only) |
| Name statuses/priorities/labels per language | Change shortcut labels |
| Per-language custom gate failure message, legal/footer text | Inject HTML or untrusted tags |
| Email template header/footer/sender (branding), per language | Alter ICU structure of system emails |

## 7. Server-side messages
All server catalogues use the **same file format and key rules** (section 8); they live in `locales/<lang>/errors.json`, `notify.json` (and are bundled with the API, not the UI). The server never concatenates translated pieces either.

### 7.1 API errors
- Response stays `application/problem+json` (`12-api-conventions.md` §7). `code` is the stable machine contract and **never localised**.
- `message` is rendered from key `errors.<code>.message` in the request language: `Accept-Language` if present, else the authenticated user's `user_prefs.ui_language`, else workspace default, else `en`. Fallback chain applies.
- **(proposal D-i18n-1)** add `extensions.i18n = { "key": "errors.gate_failed.message", "params": { … } }` and per-field `fields[i].i18n = { key, params }`, so the client can re-render in its own current language, with its own term tokens, without a second request. Existing consumers ignore the field.
- `fields[].message` uses `errors.field.<code>` with `field` = resolved label (6.2) in the request language.
- `gate_failed`: `gate.message` is the admin's `message_i18n` (kind 3) resolved by the chain user → workspace default → generated `errors.gate.missing_field`. Missing-field reasons use `errors.gate.missing_field`.
- `request_id` is never part of a translatable sentence's grammar; it is passed as `{requestId}`.
- `Retry-After`/rate-limit headers stay numeric; `errors.ratelimited.message` takes `seconds`.
- API clients using keys/OAuth (no user language) get `en` unless they send `Accept-Language`.

### 7.2 Email
- Rendered by `notify` per **recipient**: `user_prefs.ui_language` (internal users) or the contact's language (customers; fallback workspace default). Time zone = recipient's `user_prefs.timezone`, else workspace.
- Template = branding frame (header/footer/sender, per-language admin text) + body from `notify.*` keys. Subject and preheader are keys too (`notify.email.subject.*`).
- Digest emails use plural keys for counts and one row per notification summary key.
- Plain-text alternative is generated from the same ICU message (tags stripped).
- Customer emails never reveal internal wording (visibility rules in `catalogs/events.md` §7 decide *whether* a notification exists; this doc only decides *how it reads*).

### 7.3 Notification text (inbox, push, bell)
Server stores **structured** notification data, not rendered strings: `{type, event, actor_id, entity refs, params}`. The client renders `notify.<type>.summary` (sub-key by event variant, e.g. `notify.assignment.assigned.summary`) at display time, so a language change or term rename applies to old notifications too. Push payloads render server-side in the recipient's language (the only unavoidable server render), truncated to platform limits.
Types come from `catalogs/events.md` §4.2: `mention`, `reply`, `assignment`, `status_change`, `customer_reply`, `sla_warning`, `sla_breach`, `rule_notice`, `system_notice`, `access_request`, `project_update`, `view_match`, `reminder`, `ticket_reply`, `ticket_status`, `ticket_survey`, `release_notes`. Every type in that table must have a `notify.<type>.summary` (or variant) key; a CI check compares the catalogue of types with the key set.

### 7.4 SLA and rule messages
- SLA state names (`on_track`, `at_risk`, `breached`, `paused`) are keys `notify.sla.state.*`; durations are formatted with `Intl.DurationFormat` / `Intl.RelativeTimeFormat` (section 13), not hand-built.
- Rule engine messages shown to humans (run log summaries, `rule.auto_disabled`, `rule.invalidated`) use keys with `{reason}` where `reason` is an enum rendered through a `select`, never raw exception text. Rule-authored notification text (`notify` action message) is kind 3 admin text: stored per language in the rule, resolved user → workspace default → first available.
- Raw server exceptions, SQL and stack traces never reach UI text; the user sees `errors.internal.message` plus request id.

### 7.5 Webhook payloads stay unlocalised
Webhooks (`12-api-conventions.md` §9), exports, and the audit trail carry stable ids, enums and ISO-8601 UTC timestamps. No `message_i18n`-rendered text, no localised status names (`name_default` may appear as an informational field, unchanged from today). Outbound chat integrations (Slack/Teams) are rendered text and follow 7.3 using the **integration's configured language** (workspace default unless set).

## 8. Catalogue file format and layout
```
locales/
  en/                      (source, edited by developers)
    common.json  shell.json  list.json  detail.json  create.json  inbox.json
    prefs.json   admin.json  empty.json a11y.json    shortcuts.json kb.json
    errors.json  notify.json           (server-rendered; also loaded by UI for error text)
  en-AU/ en-GB/ en-US/   (regional overrides only, see 8.1)
  es/  es-MX/  fr/  fr-CA/   (launch set, D-i18n-2)
  de/ …  pt-BR/ …  ar/ …  (later)
  _meta/
    glossary.json          (UI glossary, section 16)
    namespaces.json        (ns -> owner doc, load class, size budget)
  pseudo/                  (generated; never committed)
```
`<ns>.json` is a **flat object** `{ "<full key>": "<ICU string>" }` plus a reserved header. Flat keys keep diffs and grep simple; nesting is not used.
```json
{
  "$meta": { "ns": "list", "lang": "en", "version": 17, "owner": "ui/issue-list.md" },
  "list.tab.backlog.label": "Backlog",
  "list.bulk.bar.selected": "{count, plural, one {# {term.issue.one|lower} selected} other {# {term.issue.other|lower} selected}}"
}
```
Context for translators lives in a **separate source-only file** `locales/en/_context/<ns>.json` (`{ key: { "note": "...", "args": {"count":"number of selected items"}, "maxLen": 40, "screenshot": "…", "doNotTranslate": [] } }`), not in the runtime catalogue (keeps bundles small).
- Language folders use the `languages.code`. Region variants hold **only differences** from the base (`pt-BR` over `pt`) and resolve through `languages.fallback_code`.
- `languages.catalog_version` = hash of all namespace versions; `completeness_pct` is computed by CI (section 15).
- UTF-8, NFC, LF, 2-space indent, keys sorted alphabetically (stable diffs).

### 8.1 Launch languages and dashboard-repo mapping (D-i18n-2, answered batch 8)
The launch set mirrors the existing dashboard repo (`UI/dashboard/src/translations/index.js`: `en`, `en_AU`, `en_GB`, `en_US`, `es`, `es_MX`, `fr`, `fr_CA`). Draqen ids are **BCP-47** (hyphen, region upper case); the dashboard uses underscore ids. Mapping function (used by the importer and by any host passing a dashboard locale): `id.replace('_','-')`, so `en_AU -> en-AU`, `es_MX -> es-MX`, `fr_CA -> fr-CA`; the reverse replaces `-` with `_` and is only used when reading dashboard files.
| Draqen id | Role | `fallback_code` | Catalogue content |
|---|---|---|---|
| `en` | source language, US-neutral spelling, 100 % | none | full |
| `en-US` | regional | `en` | overrides only; initially empty (alias of `en`, as the dashboard's `defaults.en = en_US`) |
| `en-GB`, `en-AU` | regional | `en` | overrides only: spelling (colour, organisation, cancelled, licence noun), date/number wording, `Favourite`, `Programme` etc. |
| `es` | base Spanish (neutral, Latin American-friendly wording) | none (runtime falls to `en`) | full |
| `es-MX` | regional | `es` | overrides only (e.g. `computadora`, `celular`, Mexican terms) |
| `fr` | base French | none (runtime falls to `en`) | full |
| `fr-CA` | regional | `fr` | overrides only (e.g. `courriel`, `téléverser`, Quebec terms) |
Regional files hold only differences (section 8 rule). The dashboard repo's regional files today are `Object.assign({}, base)` stubs, so nothing is lost by this model; the dashboard's bare `es` and `fr` defaults resolve to `es_MX` and `fr_CA` there, whereas in Draqen the bare `es` and `fr` are real base catalogues.

**Regional fallback rules (resolution of a requested id, first match):**
1. exact id enabled in `workspace_languages` (`fr-CA`);
2. its `fallback_code` base (`fr-CA -> fr`; `en-AU -> en`);
3. for an id that is not in the table, the base language with the same subtag (`es-AR`, `es-ES`, `es-CO -> es`; `fr-BE`, `fr-CH -> fr`; `en-IE`, `en-ZA`, `en-IN -> en-GB`; `en-NZ -> en-AU`; `en-CA -> en-GB` (Canadian spelling); `es-419`, `es-US -> es-MX`; `fr-FR -> fr`);
4. the workspace default language chain, then `en`.
Browser `navigator.language` and `Accept-Language` go through this table before RULE-40 (F26 9.7). A key missing from a regional file always resolves in its base, so a regional language is never incomplete in use.

**Reuse of dashboard strings (optional importer, unit F24-30):** where a dashboard English string equals a Draqen `en` value after trimming and case-folding, the dashboard translation is proposed as a `suggested` TMS entry (never written straight to `locales/`). Dashboard conventions differ and are converted: nested camelCase object keys are flattened only for matching, `%s` printf placeholders become ICU named arguments (only when the Draqen key has exactly one argument; otherwise skipped and reported), no plural syntax exists in the dashboard so plural keys are never auto-imported.

## 9. Loading and caching
- The i18n runtime lives **inside the shadow root module** (ADR-003/012). It never reads host `localStorage` or host i18n; catalogues are fetched with the module's own fetch and cached in the module's IndexedDB database (`draqen:<workspace>:<user>`, ADR-012 item 10), wiped on sign-out.
- **Load classes** (in `_meta/namespaces.json`):
  | Class | Namespaces | When |
  |---|---|---|
  | Boot (blocking, inlined with the shell chunk) | `common`, `shell`, `errors`, `a11y` | before first paint, ~15 KB gz per language target |
  | Route (lazy, prefetched on hover/idle) | `list`, `detail`, `create`, `inbox`, `empty`, `shortcuts` | on route entry; `create` prefetched when the New button is hovered (`ui/issue-create.md` §9) |
  | Admin (lazy) | `admin` (split by area if > 40 KB gz), `prefs` | when settings/preferences open |
  | Portal | `kb`, `common`, `shell` customer subset | customer mode |
- URL: `/v1/i18n/{lang}/{ns}.json?v=<catalog_version>` (immutable, long cache, ETag), served by edge/CDN; offline PWA precaches Boot + current language.
- First visit with an unknown language: boot with `en` Boot namespaces, render, then hot-swap when the user's language arrives with `GET /v1/me`. The user's `ui_language` is also stored in the module's IndexedDB so repeat visits render in the right language on first paint.
- Switching language in Preferences applies instantly (no reload): load the new language's loaded namespaces in parallel, recompile, re-render; `<html lang>` equivalent on the shadow host and `dir` are updated together (section 12).
- Compiled formatter cache key: `(lang, ns, catalog_version, terminology_epoch, overrides_epoch)`.
- Catalogue errors never break the page: a missing/failed namespace falls back to `en` for that namespace and shows a non-blocking banner only in dev builds.
- Size budget per namespace and language enforced in CI; `15-performance-budget.md` owns the numbers.

## 10. Fallback chain
Per string, first hit wins:
1. `ui_string_overrides` (internal) for user language
2. User's language `L` (`user_prefs.ui_language`, must be enabled in `workspace_languages`)
3. `L`'s `languages.fallback_code` chain (e.g. `pt-BR` → `pt`)
4. Workspace default language (`workspace_regional.default_language`) and its chain
5. `en`
If the user's language is disabled by the workspace, the user falls to the workspace default (doc 03 rule). Customers: portal language → workspace default → `en`. A missing key in step 2 is **logged once per session** (`i18n.missing`, key, lang, ns) to telemetry and rendered from step 3+ without any visible marker. Admin content (kind 3) uses the shorter chain in 6.2. The same chain also applies server-side with the request language (7.1).

## 11. Pseudo-locale and text-expansion tests
- Generated locales (never shipped to customers, enabled by `?i18n=pseudo` in dev/staging and in e2e):
  | Locale | Transform | Catches |
  |---|---|---|
  | `en-XA` (accented, expanded) | map letters to accented look-alikes, pad **+40 %** with `~`, wrap in `[` `]` | hard-coded strings (unwrapped text), truncation, overflow |
  | `en-XL` (long) | repeat words to **+100 %** of the length | wrapping, ellipsis behaviour, layout breakage |
  | `ar-XB` (pseudo-RTL) | wrap in RLO/PDF, mirrored punctuation | RTL layout without real Arabic |
  ICU structure, placeholders, tags and term tokens are preserved by the generator.
- E2E rule: for every page in `ui/*.md` a visual/DOM test loads `en-XA` and `en-XL`, then asserts (a) no text node outside brackets in `en-XA` (hard-coded text detector), (b) no horizontal overflow, no clipped buttons (`scrollWidth <= clientWidth`), (c) every `aria-label` also bracketed.
- Expansion guidance for designers: German/Finnish +35 %, French/Spanish +25 %, CJK −30 % width but taller; buttons and tabs must grow or truncate with a tooltip; fixed widths for text are a lint error.
- Layout test with `ar-XB` for every page for mirroring (section 12).

## 12. RTL handling
- Direction comes from `languages.rtl` (not stored per user). Set `dir="rtl"` on the shadow host and on the portalled overlay container; the host page's `dir` is **not** trusted (embedded mode).
- CSS uses **logical properties only** (`margin-inline-start`, `padding-inline`, `inset-inline-end`, `text-align: start`, `border-start-start-radius`); physical `left/right` is a lint error. Flex/grid order follows direction automatically.
- Mirror: sidebar to the right, breadcrumbs, back/forward icons, chevrons, progress bars, drag handles, timelines/board column order, (**not** mirrored: sort arrows, playback/media icons, checkmarks, clocks, charts' time axes unless the chart library says so, logos, code, numbers, keyboard glyphs).
- Mixed content: wrap user-generated strings (titles, names, keys) in `<bdi>` or `dir="auto"` so `DQ-123`, URLs and Latin names in Arabic text do not reorder; code blocks and issue keys are `dir="ltr"`.
- Rich-text editor: `dir="auto"` per block (TipTap/ProseMirror attribute), toggle paragraph direction in the toolbar.
- Keyboard: arrow-key navigation uses logical meaning (ArrowRight = "next" in LTR, "previous" in RTL) for horizontal widgets only; list `J/K` and chords are unchanged. Shortcut key glyphs render LTR (`<kbd dir="ltr">`).
- Numbers: Arabic-Indic vs Latin digits follow the `number_format` preference (default: locale's default numbering system via `Intl`); issue keys always Latin.
- Tested via `ar-XB` pseudo-locale and one real RTL language before an RTL language is listed as enabled (first real RTL language is a decision: D-i18n-7).

## 13. Date, time, number, currency formatting
All formatting goes through `Intl.*` using the **resolved formatting locale**; no hand-rolled patterns and no `toLocaleString()` without explicit options.
| Input | Rule |
|---|---|
| Formatting locale | `user_prefs.date_format/time_format/number_format` if set, else workspace `workspace_regional.formats` (locale-based with override), else the default region of the UI language (`languages` metadata, e.g. `pt-BR`), else ISO-style neutral (`en-GB`) |
| UI language vs formatting locale | independent: a user may read English with German number format; each of `date_format`, `time_format`, `number_format` is a separate override (preferences) |
| First weekday | `user_prefs.first_weekday`, else workspace, else locale default (week boundaries in pickers, calendars, "this week" filters) |
| Timestamps (events, comments, history) | stored UTC; shown in the **user's** `timezone`, else workspace default timezone, else browser. Relative text ("5 min ago") via `Intl.RelativeTimeFormat`, switching to absolute after 7 days; the absolute value is always in the tooltip with time-zone abbreviation |
| Date-only fields (due date, start date, milestone date) | **floating dates**, no time zone conversion; shown as the same calendar day to everyone |
| Deadlines computed from calendars (SLA breach time, "due in 3 h") | computed server-side in the **workspace calendar time zone** (`calendars`, doc 05), displayed to users converted to **their** time zone with the workspace zone named in a tooltip |
| Business hours / working days editors | shown in the **workspace** time zone (labelled), never the user's |
| Reports/dashboards day buckets | workspace time zone (`stat_date`, doc 03 §3.26 note) |
| Emails | recipient's time zone and formatting prefs; an explicit zone abbreviation is added to any absolute time |
| Numbers | `Intl.NumberFormat` with the formatting locale; counts in badges cap at `99+` using a key (`common.count.more.label`) |
| Currency | amount + **ISO 4217 code supplied by the data** (e.g. customer contract currency); currency is never inferred from locale. Format `{n, number, ::currency/EUR}`; amounts stored as integer minor units + code |
| Durations / estimates | estimate points are plain numbers; time estimates use `Intl.DurationFormat` where available, otherwise a keyed fallback `common.unit.*` |
| File sizes | `{v, number, ::unit/megabyte}` family, decimal (MB) |
| Lists | `Intl.ListFormat` ("A, B and C") for assignee lists etc. |
| Sorting/search of localised names | `Intl.Collator(lang)` for client sorts; server sorting for large lists uses `name_default` (workspace default language) — a documented limitation: server-sorted lists are ordered by the default-language name |

## 14. Plural rules per language
- Plural categories come from CLDR via `Intl.PluralRules(lang)`; the catalogue must supply **all** categories required by the language:
  | Language | Categories |
  |---|---|
  | `en`, `en-AU`, `en-GB`, `en-US` | one, other |
  | `es`, `es-MX` | one, many, other (`many` applies to exact multiples of 10^6, "1 millón **de** archivos") |
  | `fr`, `fr-CA` | one, many, other (`one` covers 0 and 1 and fractions below 2: "0 fichier", "1,5 fichier"; `many` covers multiples of 10^6, "1 million **de** fichiers") |
  | later: de, nl, sv | one, other |
  | later: it, pt, pt-BR | one, many, other |
  | later: ru, uk, pl, cs | one, few, many, other (cs also uses `many` for fractions) |
  | later: ar | zero, one, two, few, many, other |
  | later: ja, zh, ko, vi, th, id | other only |
  | later: he | one, two, other (CLDR 42; `many` in older data) |
  \*Authoritative source is the CLDR version pinned in `package.json`; the table is a guide.
- Rule: the **extraction lint** (section 15) instantiates `Intl.PluralRules` per language and fails if a required category is missing or if a category not used by the language is present (harmless extra categories are warned).
- **Launch-language rules (es, es-MX, fr, fr-CA):** the `many` branch is mandatory (CLDR 42+, pinned) for every plural key; use the template `many {# de <noun plural>}` (the lint checks that `many` is present, not its wording). French `=0` is not needed: `one` already covers 0, so `{count, plural, =0 {Aucun résultat} one {# résultat} ...}` is used only when the zero wording genuinely differs. Regional files override a plural key as a whole (all categories), never a single branch. English variants share `one/other`; the `=0` wording stays the same unless a variant needs it.
- English source authors must write both `one` and `other` (never `{count} item(s)`), and use `=0` only when the zero wording genuinely differs.
- `#` is locale-formatted automatically; do not write `{count, number}` inside a plural just to show the count.
- Plural + terms: choose the term number in each branch (section 5.1). In languages with `other`-only plurals the translator may reuse `{term.x.one}` in the single branch (the singular and plural term can be identical there; admin form still asks for both).

## 15. Translation workflow
1. **Developer** adds/changes keys only in `locales/en/*.json` plus the `_context` note (source locale). Components use `t('key', args)` (typed from the generated key list; unknown keys fail the TypeScript build).
2. **Extraction script** (`pnpm i18n:extract`): scans source (`t('…')`, `<T k="…">`, `data-i18n-key`) and `ui/*.md` key tables (docs lint), produces `locales/en/_extracted.json`, and fails on (a) dynamic keys (`t(prefix + x)`), (b) used-but-missing, (c) defined-but-unused (after the grace period of section 19).
3. **Sync with TMS** (translation management system; vendor open: D-i18n-3): `en` + `_context` pushed on merge to `main`; translated files PR'd back automatically. Translators see context note, screenshot, max length, argument descriptions, glossary hits, and term tokens as locked chips (cannot be edited or translated).
4. **Missing-key CI check** (`pnpm i18n:check`), on every PR:
   - every key in `en` exists in each **release-blocking language** (default: languages with `languages.is_enabled` and `completeness_pct >= 95`; the rest are warnings). **Launch thresholds (D-i18n-2):** `en` 100 %; base `es` and `fr` >= 95 % overall and 100 % `reviewed` for Boot namespaces (`common`, `shell`, `errors`, `a11y`); regional variants (`en-AU`, `en-GB`, `en-US`, `es-MX`, `fr-CA`) are measured on the **effective catalogue** (variant over base) so they inherit the base score, and their own override keys must pass parity and ICU checks with no orphans; a language below 95 % ships as "preview" (picker label and `admin.regional.language.incomplete`), unless it is listed in `_meta/allow-missing.json` with an expiry;
   - parity of ICU argument names/types, plural categories, tag names, term tokens between `en` and each language;
   - no key present in a language but not in `en` (orphans);
   - placeholders balanced and ICU parses.
   Completeness of a language is `translated_keys / en_keys` (regional variants: effective keys), written to `languages.completeness_pct` on release (the admin Regional page shows it, `admin.regional.language.incomplete`).
5. **Review states**: `machine-draft` (MT, flagged, not releasable for languages above 95 % required list), `translated`, `reviewed` (native reviewer). Release-blocking languages need `reviewed` for Boot namespaces.
6. **Release**: catalogue files are versioned (`catalog_version`), published to the CDN path of section 9; the API serves `languages` rows from the same build.
7. **Hotfix to a single string** ships as catalogue-only release (no code deploy). Support can additionally use the internal `ui_string_overrides` for one workspace.
8. **Context comments are mandatory** for: keys with arguments, keys under 4 words, any string reused in two places, button/menu verbs (verb vs noun ambiguity), plural keys.

## 16. Glossary and the content-translation boundary
Two separate glossaries, never mixed:
| Glossary | Scope | Used by | Modes |
|---|---|---|---|
| **UI glossary** (`locales/_meta/glossary.json`) | Product vocabulary for translators ("workspace", "cycle", "triage", "gate", "blueprint") with approved target-language equivalents, "do not translate" list (`Draqen`, `SLA`, `DQ-123`-style keys, API terms) | Translators and the TMS; lint warns on a translation that contradicts an approved term | n/a (advice) |
| **Content glossary** (ADR-009, workspace/team/customer scope) | Customer-specific terms inside people-written content | The content-translation pipeline only | `keep` (term stays as in the original) and `replace` (glossary text for the target language; falls back to `keep` if missing) |

Integration points:
- The UI glossary must **not** be fed to the content translator, and the content glossary must **not** rename UI strings. Workspace term renames (`terminology`) are neither: they change UI wording only.
- Seed suggestion: when an admin renames "Issue" → "Ticket", offer to add a content-glossary entry (`replace`, per language) so translated comments keep the same word; this is a **suggestion** with a checkbox, never automatic (D-i18n-8).
- `keep` is the default for product names, issue keys, code, URLs and mentions; these are also excluded structurally (ADR-009 rich-text rules), not by glossary.
- **UI vs content key boundary**: if a string is stored in the database as data authored by a user or admin (titles, descriptions, comments, KB articles, templates, rule messages, saved view names, custom field names, project names), it **never** gets a catalogue key, is not extracted, and is translated only through the content pipeline (or admin `*_i18n`). If a string is shipped with the product, it has a key. Blueprint-seeded names (default statuses, priorities, issue types, labels, templates, email templates) are **data** copied into `*_i18n` at apply time from the blueprint's own per-language map (blueprint `definition`), not live catalogue lookups; blueprint language packs are versioned with the blueprint.
- The UI chrome around translated content ("Translated from {language}", "Show original", "Glossary not applied") **is** catalogue text (`detail.translate.*`, `detail.comment.translated_from`).
- Translation preferences UI is in `prefs.translation.*`.

## 17. Keyboard shortcut label localisation
- The **key bindings** are not translated: `shortcuts.json` ids and chords (`G I`, `C`, `Mod+K`) are language-independent, and rebinding is stored as ids (`user_prefs.shortcut_overrides`).
- The **action labels** shown in the help dialog, command menu and tooltips are keys `shortcuts.action.<id>`, with term tokens.
- Key **glyphs/names** are keys: `shortcuts.key.mod.mac` (⌘), `shortcuts.key.mod.other` (Ctrl), `Enter`, `Esc`, `Shift`, `Alt`/⌥. Platform detection chooses `mac`/`other`; `Mod` shows the platform symbol.
- Chord separator word `then` is a key (`shortcuts.key.chord.then`); the rendered pattern is `<kbd>G</kbd> then <kbd>I</kbd>`.
- Layout-dependence: single-letter bindings are matched on `event.key` for letters but on `event.code` for non-Latin layouts (Cyrillic, Arabic, Hebrew, Greek) so `C` still works; the **displayed** glyph is the physical-layout letter. Languages for which this is wrong set a per-language override in `shortcuts.json` (D-i18n-9).
- Tooltips combine label and keys through one key: `a11y.shortcut.aria` = "Shortcut: {keys}" and a visible variant `Label  <kbd>…`.
- "Disable single-key shortcuts" (preferences) is unaffected by language.

## 18. Accessibility labels (aria)
- Every `aria-label`, `aria-description`, `title`, `alt` of a non-decorative image, live-region message and visually-hidden text is a catalogue key. Keys end in `.aria` (label) or live under `a11y.*` (shared patterns/live regions); the inventory has the shared ones.
- Do not reuse the visible label key for `aria-label` when the spoken text should be longer (`shell.sidebar.inbox.badge.aria` ≠ `shell.sidebar.inbox.label`).
- Icon-only buttons **must** have an `.aria` key; a lint rule fails on `<button>` with no text and no `aria-label` key.
- Live regions: `a11y.live.*` keys, `aria-live="polite"` by default, `assertive` only for errors. Messages are complete sentences with arguments, **not** concatenated.
- `lang` attribute: the shadow host carries the UI language; user content in another language is wrapped with `lang="<source_lang>"` (from the content-translation `source_lang`) so screen readers pronounce it correctly.
- Pseudo-locale tests (section 11) bracket aria strings too, so unwrapped hard-coded aria text is detected.
- Preferences: `prefs.a11y.screen_reader.label` ("extra hints") enables longer descriptions already present as keys; no separate key set.

## 19. Ownership, lifecycle and deprecation
### 19.1 Ownership rule (binding)
Each feature/UI doc (`ui/*.md`) **must list its keys and namespace** in a section "i18n keys" (or link to the generated table), so reviewers can see strings at design time. Rules:
1. One owner per namespace; owner = the doc listed in the inventory heading of section 20 (or `_meta/namespaces.json`). Other features may *use* a key but may not *define* it.
2. A new page adds its keys to its own doc table first, then to `locales/en/<ns>.json`; new namespace requires an entry in `_meta/namespaces.json` (owner, load class, size budget).
3. PRs that change a user-visible string in a doc or code must touch `en/<ns>.json`; docs lint checks that every backticked `*.*.*.*` key in `ui/*.md` exists in `en`.
4. The doc table is the human view; `en/*.json` is the source of truth after Phase 1 build starts (the inventory below is the seed and is regenerated, not hand-maintained, afterwards).

### 19.2 Lifecycle
| Stage | State | Rules |
|---|---|---|
| Proposed | key in doc table only | not in catalogues |
| Active | in `en`, translated or falling back | normal |
| Changed-meaning | **new key**, old key deprecated | never silently change a string's meaning (translations would become wrong) |
| Reworded-only | same key, English text edited | allowed; bumps key `rev` so the TMS marks translations "needs review" without deleting them |
| Deprecated | `$deprecated` map in `en` meta: `{ key: { replacedBy, since, removeAfter } }` | still shipped and translated for **two minor releases** (grace); lint warns on usage |
| Removed | key deleted from all languages | only after grace and zero usages; CI checks no source reference |
Keys used by `ui_string_overrides` (internal) cannot be removed while any override references them (CI queries the override table export); renaming such a key ships a migration of override rows.
Term keys and error `code` keys follow API stability: removing an error code from the API deprecates `errors.<code>.message` in the same release.
Compatibility: catalogue `catalog_version` is part of the cache URL, and the client supports the previous version for one release (a stale module with a newer API still resolves all its keys).

## 20. Starter key inventory (English source)

String values follow `glossary.md` "Names: Linear first" (batch 28): the Linear name is the display name; keys never change when a name changes.

Seed inventory derived from `ui/*.md`. **968 keys in 16 namespaces** (Nov 23, batch 26: `shell` +31 for the workspace, help and user menus and the settings shell, `admin` +6 help-link settings, `prefs` +2 agent section; mock key names are `wsmenu.*`, `help.*`, `usermenu.*`, `settings.group.*`, `settings.planned.*` in `src/i18n/catalogs/settings-menus.js`) (Nov 20: `archive` added 24, strict data rules added 57 to `admin`, 7 to `prefs` and the new `sync` namespace with 13). Term tokens already carry `|lower` where mid-sentence. `{x}` are arguments. This is the seed for `locales/en/*.json`; afterwards the JSON is the source of truth (19.1).

### `common` namespace (53 keys)
Owner doc: (this doc; always loaded). File: `locales/<lang>/common.json`.

| Key | English text |
|---|---|
| `common.action.save.label` | Save |
| `common.action.cancel.label` | Cancel |
| `common.action.create.label` | Create |
| `common.action.delete.label` | Delete |
| `common.action.edit.label` | Edit |
| `common.action.close.label` | Close |
| `common.action.apply.label` | Apply |
| `common.action.undo.label` | Undo |
| `common.action.retry.label` | Retry |
| `common.action.copy.label` | Copy |
| `common.action.copy.done` | Copied to clipboard |
| `common.action.confirm.label` | Confirm |
| `common.action.back.label` | Back |
| `common.action.next.label` | Next |
| `common.action.done.label` | Done |
| `common.action.add.label` | Add |
| `common.action.remove.label` | Remove |
| `common.action.clear.label` | Clear |
| `common.action.reset.label` | Reset to default |
| `common.action.search.label` | Search |
| `common.action.more.label` | More actions |
| `common.action.show_more.label` | Show more |
| `common.action.show_less.label` | Show less |
| `common.action.view_all.label` | View all |
| `common.action.discard.label` | Discard |
| `common.action.dismiss.label` | Dismiss |
| `common.state.loading.label` | Loading… |
| `common.state.saving.label` | Saving… |
| `common.state.saved.label` | Saved |
| `common.state.none.label` | None |
| `common.state.unassigned.label` | Unassigned |
| `common.state.yes.label` | Yes |
| `common.state.no.label` | No |
| `common.state.on.label` | On |
| `common.state.off.label` | Off |
| `common.state.managed.label` | Managed by your admin |
| `common.state.locked.tooltip` | Locked by an administrator |
| `common.field.required.marker` | Required |
| `common.field.optional.label` | Optional |
| `common.count.selected.label` | {count, plural, one {# selected} other {# selected}} |
| `common.count.items.label` | {count, plural, =0 {No items} one {# item} other {# items}} |
| `common.count.more.label` | {count, plural, one {+# more} other {+# more}} |
| `common.time.just_now.label` | Just now |
| `common.time.due_in.label` | Due {date, date, ::yMMMd} |
| `common.time.overdue.label` | Overdue since {date, date, ::yMMMd} |
| `common.dialog.discard.title` | Discard changes? |
| `common.dialog.discard.body` | You have unsaved changes. They will be lost. |
| `common.dialog.delete.title` | Delete this item? |
| `common.dialog.delete.body` | This action cannot be undone. |
| `common.toast.undo.hint` | Press {shortcut} to undo |
| `common.toast.saved.label` | Changes saved |
| `common.toast.failed.label` | Could not save changes |
| `common.unit.chars.label` | {count, plural, one {# character} other {# characters}} |

### `shell` namespace (111 keys)
Owner doc: ui/shell.md. File: `locales/<lang>/shell.json`.

| Key | English text |
|---|---|
| `shell.sidebar.workspace_switcher.label` | Switch workspace |
| `shell.sidebar.workspace_switcher.aria` | Workspace switcher, current: {name} |
| `shell.sidebar.search.label` | Search |
| `shell.sidebar.new_issue.label` | New {term.issue.one\|lower} |
| `shell.sidebar.personal.heading` | Personal |
| `shell.sidebar.inbox.label` | Inbox |
| `shell.sidebar.inbox.badge.aria` | {count, plural, =0 {No unread notifications} one {# unread notification} other {# unread notifications}} |
| `shell.sidebar.my_issues.label` | My {term.issue.other\|lower} |
| `shell.sidebar.favorites.heading` | Favorites |
| `shell.sidebar.favorites.empty` | Pin {term.issue.other\|lower}, views, {term.project.other\|lower} or dashboards to see them here. |
| `shell.sidebar.teams.heading` | {term.team.other} |
| `shell.sidebar.team.issues.label` | {term.issue.other} |
| `shell.sidebar.team.cycles.label` | {term.cycle.other} |
| `shell.sidebar.team.projects.label` | {term.project.other} |
| `shell.sidebar.team.views.label` | Views |
| `shell.sidebar.workspace.heading` | {term.workspace.one} |
| `shell.sidebar.projects.label` | {term.project.other} |
| `shell.sidebar.views.label` | Views |
| `shell.sidebar.customers.label` | {term.customer.other} |
| `shell.sidebar.dashboards.label` | Dashboards |
| `shell.sidebar.roadmap.label` | Roadmap |
| `shell.sidebar.settings.label` | Settings |
| `shell.sidebar.help.label` | Help and shortcuts |
| `shell.sidebar.collapse.label` | Collapse sidebar |
| `shell.sidebar.expand.label` | Expand sidebar |
| `shell.sidebar.resize.aria` | Resize sidebar |
| `shell.sidebar.drawer.open.aria` | Open navigation |
| `shell.sidebar.reset_layout.label` | Reset sidebar layout |
| `shell.sidebar.item.hide.label` | Hide from sidebar |
| `shell.sidebar.item.locked.tooltip` | This item is fixed by your admin |
| `shell.user_menu.profile.label` | Profile |
| `shell.user_menu.preferences.label` | Preferences |
| `shell.user_menu.theme.label` | Theme |
| `shell.user_menu.language.label` | Language |
| `shell.user_menu.sign_out.label` | Sign out |
| `shell.topbar.back.aria` | Go back |
| `shell.topbar.forward.aria` | Go forward |
| `shell.topbar.recent.aria` | Recently viewed |
| `shell.topbar.filter.label` | Filter |
| `shell.topbar.display.label` | Display |
| `shell.topbar.layout.label` | Layout |
| `shell.topbar.search.placeholder` | Search or run a command… |
| `shell.topbar.bell.aria` | Notifications |
| `shell.topbar.fullscreen.enter` | Enter fullscreen |
| `shell.topbar.fullscreen.exit` | Exit fullscreen |
| `shell.topbar.breadcrumbs.aria` | Breadcrumbs |
| `shell.cmd.dialog.aria` | Command menu |
| `shell.cmd.input.placeholder` | Type a command or search… |
| `shell.cmd.group.issues.heading` | {term.issue.other} |
| `shell.cmd.group.navigation.heading` | Navigation |
| `shell.cmd.group.preferences.heading` | Preferences |
| `shell.cmd.group.recent.heading` | Recent |
| `shell.cmd.group.admin.heading` | Admin settings |
| `shell.cmd.empty.label` | No results for “{query}” |
| `shell.cmd.prefix.hint` | Tip: start with {prefixes} to narrow the search |
| `shell.cmd.action.change_theme.label` | Change theme… |
| `shell.cmd.action.change_density.label` | Change density… |
| `shell.cmd.action.change_language.label` | Change language… |
| `shell.cmd.action.toggle_fullscreen.label` | Toggle fullscreen |
| `shell.banner.offline.label` | You are offline. Changes will sync when you reconnect. |
| `shell.banner.reconnecting.label` | Reconnecting… |
| `shell.banner.realtime.connected.tooltip` | Live updates connected |
| `shell.banner.realtime.disconnected.tooltip` | Live updates paused |
| `shell.error.boundary.title` | Something went wrong |
| `shell.error.boundary.body` | Try again. If it keeps happening, share request ID {requestId} with support. |
| `shell.error.forbidden.title` | You do not have access to this page |
| `shell.error.forbidden.body` | Ask {contact} for access. |
| `shell.error.forbidden.no_contact` | Ask a workspace admin for access. |
| `shell.error.not_found.title` | Page not found |
| `shell.error.not_found.body` | The page may have moved or been deleted. |
| `shell.error.go_home.label` | Go to home |
| `shell.onboarding.title` | Set up your workspace |
| `shell.onboarding.step.create_team` | Create a {term.team.one\|lower} |
| `shell.onboarding.step.invite` | Invite members |
| `shell.onboarding.step.import` | Import existing {term.issue.other\|lower} |
| `shell.onboarding.progress.label` | {done} of {total} steps complete |
| `shell.customer.nav.my_tickets.label` | My tickets |
| `shell.customer.nav.new_ticket.label` | New ticket |
| `shell.customer.nav.knowledge_base.label` | Knowledge base |
| `shell.customer.nav.profile.label` | Profile |
| `shell.workspace_menu.label` | Workspace menu: {name} |
| `shell.workspace_menu.settings` | Settings |
| `shell.workspace_menu.members` | Invite and manage members |
| `shell.workspace_menu.download_app` | Download apps |
| `shell.workspace_menu.switch` | Switch workspace |
| `shell.workspace_menu.logout` | Log out |
| `shell.workspace_menu.switcher.title` | Switch workspace |
| `shell.help_menu.label` | Help |
| `shell.help_menu.shortcuts` | Keyboard shortcuts |
| `shell.help_menu.docs` | Docs |
| `shell.help_menu.contact` | Contact us |
| `shell.help_menu.community` | Community |
| `shell.help_menu.status` | Status |
| `shell.help_menu.whats_new` | What's new |
| `shell.user_menu.label` | User menu: {name} |
| `shell.user_menu.profile` | Profile |
| `shell.user_menu.preferences` | Preferences |
| `shell.user_menu.language` | Language |
| `shell.sign_out.done` | Signed out: the host ends the session |
| `shell.settings.group.personal` | Personal |
| `shell.settings.group.issues` | {term.issue.other} |
| `shell.settings.group.projects` | {term.project.other} |
| `shell.settings.group.features` | Features |
| `shell.settings.group.integrations` | Integrations |
| `shell.settings.group.administration` | Administration |
| `shell.settings.group.teams` | Your {term.team.other\|lower} |
| `shell.settings.planned.badge` | planned |
| `shell.settings.planned.later` | after launch |
| `shell.settings.planned.title` | Planned, not in mock |
| `shell.settings.planned.body` | This settings page is specified in {doc} but has no mock page yet. |
| `shell.settings.planned.unknown` | Unknown settings page |

### `list` namespace (89 keys)
Owner doc: ui/issue-list.md. File: `locales/<lang>/list.json`.

| Key | English text |
|---|---|
| `list.header.title.label` | {team} {term.issue.other\|lower} |
| `list.tab.all.label` | All {term.issue.other\|lower} |
| `list.tab.active.label` | Active |
| `list.tab.backlog.label` | Backlog |
| `list.tab.triage.label` | Triage |
| `list.tab.triage.count` | Triage ({count, number}) |
| `list.tab.board.label` | Board |
| `list.tab.cycles.label` | {term.cycle.other} |
| `list.tab.projects.label` | {term.project.other} |
| `list.tab.views.label` | Views |
| `list.tab.queue.label` | Support queue |
| `list.toolbar.filter.label` | Filter |
| `list.toolbar.display.label` | Display |
| `list.toolbar.layout.list` | List |
| `list.toolbar.layout.board` | Board |
| `list.toolbar.layout.table` | Table |
| `list.toolbar.layout.timeline` | Timeline |
| `list.toolbar.save_view.label` | Save view |
| `list.toolbar.search.placeholder` | Search in this view |
| `list.group.by.label` | Group by |
| `list.group.sub.label` | Sub-group by |
| `list.group.none.label` | No grouping |
| `list.group.status.label` | {term.status.one} |
| `list.group.assignee.label` | Assignee |
| `list.group.priority.label` | {term.priority.one} |
| `list.group.project.label` | {term.project.one} |
| `list.group.cycle.label` | {term.cycle.one} |
| `list.group.label.label` | {term.label.one} |
| `list.group.customer.label` | {term.customer.one} |
| `list.group.type.label` | {term.issue.one} type |
| `list.group.component.label` | {term.component.one} |
| `list.group.collapse.aria` | Collapse group {name} |
| `list.group.expand.aria` | Expand group {name} |
| `list.group.count.label` | {count, number} |
| `list.sort.label` | Sort by |
| `list.sort.manual.label` | Manual |
| `list.sort.priority.label` | {term.priority.one} |
| `list.sort.updated.label` | Last updated |
| `list.sort.created.label` | Created |
| `list.sort.due.label` | Due date |
| `list.sort.direction.asc` | Ascending |
| `list.sort.direction.desc` | Descending |
| `list.row.aria` | {key}, {title}, {status} |
| `list.row.subissues.progress` | {done}/{total} |
| `list.row.subissues.toggle.label` | Show {term.sub_issue.other\|lower} |
| `list.row.comments.count` | {count, plural, one {# comment} other {# comments}} |
| `list.row.attachments.count` | {count, plural, one {# attachment} other {# attachments}} |
| `list.row.sla.remaining` | {duration} left |
| `list.row.sla.breached` | SLA breached |
| `list.row.assignees.more` | {count, plural, one {+# more assignee} other {+# more assignees}} |
| `list.row.hover.assign_me.label` | Assign to me |
| `list.row.hover.peek.label` | Open preview |
| `list.row.context.copy_link` | Copy link |
| `list.row.context.copy_key` | Copy {term.issue.one\|lower} key |
| `list.row.context.copy_branch` | Copy branch name |
| `list.row.context.move_team` | Move to {term.team.one\|lower}… |
| `list.row.context.create_subissue` | Create {term.sub_issue.one\|lower} |
| `list.row.context.delete` | Delete {term.issue.one\|lower} |
| `list.bulk.bar.selected` | {count, plural, one {# {term.issue.one\|lower} selected} other {# {term.issue.other\|lower} selected}} |
| `list.bulk.action.status` | {term.status.one} |
| `list.bulk.action.assignee` | Assignee |
| `list.bulk.action.priority` | {term.priority.one} |
| `list.bulk.action.labels` | {term.label.other} |
| `list.bulk.action.project` | {term.project.one} |
| `list.bulk.action.cycle` | {term.cycle.one} |
| `list.bulk.action.move` | Move |
| `list.bulk.action.archive` | Archive |
| `list.bulk.action.delete` | Delete |
| `list.bulk.clear.label` | Clear selection |
| `list.bulk.result.partial` | {ok} updated, {failed} could not be changed |
| `list.bulk.result.success` | {count, plural, one {# {term.issue.one\|lower} updated} other {# {term.issue.other\|lower} updated}} |
| `list.board.column.add.label` | Add {term.issue.one\|lower} to {name} |
| `list.board.column.wip.label` | WIP limit {limit, number} |
| `list.board.swimlane.toggle` | Collapse swimlanes |
| `list.quickadd.placeholder` | {term.issue.one} title |
| `list.quickadd.submit.label` | Add {term.issue.one\|lower} |
| `list.triage.accept.label` | Accept |
| `list.triage.decline.label` | Decline |
| `list.triage.duplicate.label` | Mark as duplicate |
| `list.triage.snooze.label` | Snooze |
| `list.gate.dialog.title` | More information needed |
| `list.gate.dialog.body` | To move this {term.issue.one\|lower} to {status}, fill in the following: |
| `list.gate.dialog.submit` | Save and move |
| `list.drag.manual_disabled.tooltip` | Switch sort to Manual to reorder |
| `list.drag.moved.toast` | {key} moved to {name} |
| `list.view.nomatch.title` | No {term.issue.other\|lower} match |
| `list.view.nomatch.clear` | Clear filters |
| `list.view.error.title` | Could not load {term.issue.other\|lower} |
| `list.view.error.body` | Retry, or share request ID {requestId} with support. |

### `detail` namespace (107 keys)
Owner doc: ui/issue-detail.md. File: `locales/<lang>/detail.json`.

| Key | English text |
|---|---|
| `detail.header.key.copy` | Copy key {key} |
| `detail.header.type.change` | Change {term.issue.one\|lower} type |
| `detail.header.origin.migrated` | Migrated |
| `detail.header.origin.synced` | Synced with {source} |
| `detail.header.favorite.add` | Add to favorites |
| `detail.header.favorite.remove` | Remove from favorites |
| `detail.header.subscribe.label` | Subscribe |
| `detail.header.unsubscribe.label` | Unsubscribe |
| `detail.header.share.label` | Share |
| `detail.header.more.label` | More |
| `detail.header.delete.confirm` | Delete {key}? |
| `detail.title.placeholder` | {term.issue.one} title |
| `detail.section.description.heading` | Description |
| `detail.section.description.placeholder` | Add a description… |
| `detail.section.acceptance.heading` | Acceptance criteria |
| `detail.section.acceptance.placeholder` | Describe what done looks like… |
| `detail.section.resolution.heading` | Resolution notes |
| `detail.section.resolution.placeholder` | Explain how this was resolved… |
| `detail.section.checklist.heading` | Checklist |
| `detail.section.checklist.add` | Add checklist item |
| `detail.section.checklist.convert` | Convert to {term.sub_issue.one\|lower} |
| `detail.section.subissues.heading` | {term.sub_issue.other} |
| `detail.section.subissues.progress` | {done} of {total} done |
| `detail.section.subissues.add` | Add {term.sub_issue.one\|lower} |
| `detail.section.relations.heading` | Relations |
| `detail.section.relations.add` | Add relation |
| `detail.relation.blocks` | Blocks |
| `detail.relation.blocked_by` | Blocked by |
| `detail.relation.relates` | Related to |
| `detail.relation.duplicate` | Duplicate of |
| `detail.section.attachments.heading` | Attachments |
| `detail.section.attachments.drop` | Drop files here or paste an image |
| `detail.section.attachments.toolarge` | {name} is larger than {limit} |
| `detail.section.git.heading` | Git links |
| `detail.section.git.copy_branch` | Copy branch name |
| `detail.section.git.pr.open` | Open |
| `detail.section.git.pr.merged` | Merged |
| `detail.section.git.pr.closed` | Closed |
| `detail.section.customer.heading` | {term.customer.one} |
| `detail.section.customer.requester` | Requester |
| `detail.section.customer.visible` | Visible to {term.customer.one\|lower} |
| `detail.section.sla.heading` | SLA |
| `detail.section.sla.first_response` | First response |
| `detail.section.sla.resolution` | Resolution |
| `detail.section.sla.paused` | Paused |
| `detail.section.sla.breaches_at` | Breaches {date, date, ::yMMMdjm} |
| `detail.props.group.people` | People and state |
| `detail.props.group.classification` | Classification |
| `detail.props.group.planning` | Planning |
| `detail.props.group.effort` | Effort and dates |
| `detail.props.group.versions` | {term.version.other} and environment |
| `detail.props.group.custom` | Custom fields |
| `detail.props.group.customer` | {term.customer.one} and visibility |
| `detail.props.group.subscribers` | Subscribers |
| `detail.props.group.origin` | Origin |
| `detail.props.status.label` | {term.status.one} |
| `detail.props.priority.label` | {term.priority.one} |
| `detail.props.assignees.label` | Assignees |
| `detail.props.assignees.primary` | Primary |
| `detail.props.reporter.label` | Reporter |
| `detail.props.labels.label` | {term.label.other} |
| `detail.props.components.label` | {term.component.other} |
| `detail.props.type.label` | {term.issue.one} type |
| `detail.props.project.label` | {term.project.one} |
| `detail.props.milestone.label` | {term.milestone.one} |
| `detail.props.cycle.label` | {term.cycle.one} |
| `detail.props.parent.label` | Parent |
| `detail.props.estimate.label` | Estimate |
| `detail.props.due.label` | Due date |
| `detail.props.start.label` | Start date |
| `detail.props.affects_version.label` | Affects {term.version.other\|lower} |
| `detail.props.fix_version.label` | Fix {term.version.other\|lower} |
| `detail.props.environment.label` | Environment |
| `detail.props.picker.placeholder` | Search… |
| `detail.props.picker.empty` | Nothing found |
| `detail.tab.comments` | Comments |
| `detail.tab.history` | History |
| `detail.tab.worklog` | Worklog |
| `detail.tab.links` | Links |
| `detail.comment.composer.placeholder` | Leave a comment… |
| `detail.comment.submit.label` | Comment |
| `detail.comment.visibility.internal` | Internal note |
| `detail.comment.visibility.external` | Visible to {term.customer.one\|lower} |
| `detail.comment.reply.label` | Reply |
| `detail.comment.resolve.label` | Resolve thread |
| `detail.comment.edited.label` | Edited |
| `detail.comment.translate.label` | Translate |
| `detail.comment.translated_from` | Translated from {language} |
| `detail.comment.show_original` | Show original |
| `detail.comment.translate_reply.label` | Translate my reply to {language} |
| `detail.history.filter.all` | All |
| `detail.history.actor.user` | User |
| `detail.history.actor.rule` | Rule |
| `detail.history.actor.loop` | Loop |
| `detail.history.actor.import` | Import |
| `detail.history.field_changed` | {actor} changed {field} from {from} to {to} |
| `detail.history.status_changed` | {actor} moved this to {status} |
| `detail.worklog.add.label` | Add time |
| `detail.worklog.total.label` | Total: {duration} |
| `detail.conflict.title` | This {term.issue.one\|lower} was changed by someone else |
| `detail.conflict.reload` | Reload |
| `detail.conflict.keep_mine` | Keep my changes |
| `detail.translate.toggle.label` | Translate |
| `detail.translate.badge` | Translated from {language} |
| `detail.translate.glossary_not_applied` | Glossary not applied |
| `detail.peek.open_full.label` | Open full page |
| `detail.peek.close.aria` | Close preview |

### `create` namespace (46 keys)
Owner doc: ui/issue-create.md. File: `locales/<lang>/create.json`.

| Key | English text |
|---|---|
| `create.modal.title` | New {term.issue.one\|lower} |
| `create.modal.title.subissue` | New {term.sub_issue.one\|lower} for {key} |
| `create.modal.team.label` | {term.team.one} |
| `create.modal.type.label` | {term.issue.one} type |
| `create.modal.template.label` | Template |
| `create.modal.template.none` | No template |
| `create.modal.title.placeholder` | {term.issue.one} title |
| `create.modal.description.placeholder` | Add a description… |
| `create.modal.chip.status` | {term.status.one} |
| `create.modal.chip.priority` | {term.priority.one} |
| `create.modal.chip.assignee` | Assignee |
| `create.modal.chip.labels` | {term.label.other} |
| `create.modal.chip.project` | {term.project.one} |
| `create.modal.chip.cycle` | {term.cycle.one} |
| `create.modal.chip.due` | Due date |
| `create.modal.chip.estimate` | Estimate |
| `create.modal.chip.more` | More… |
| `create.modal.customer.org` | {term.customer.one} |
| `create.modal.customer.requester` | Requester |
| `create.modal.customer.visible` | Visible to {term.customer.one\|lower} |
| `create.modal.attachments.drop` | Drop files or paste images |
| `create.modal.subissues.add` | Add {term.sub_issue.one\|lower} |
| `create.modal.subissues.placeholder` | {term.sub_issue.one} title |
| `create.modal.required.summary` | {count, plural, one {# required field missing} other {# required fields missing}} |
| `create.modal.create_more.label` | Create more |
| `create.modal.cancel.label` | Cancel |
| `create.modal.submit.label` | Create {term.issue.one\|lower} |
| `create.modal.submit.creating` | Creating… |
| `create.duplicate.heading` | Similar {term.issue.other\|lower} |
| `create.duplicate.same.label` | This is the same {term.issue.one\|lower} |
| `create.duplicate.relate.label` | Link as related |
| `create.draft.saved.label` | Draft saved |
| `create.draft.resume.label` | Resume draft |
| `create.draft.discard.label` | Discard draft |
| `create.draft.discard.confirm` | Discard this draft? |
| `create.inline.placeholder` | + Add {term.issue.one\|lower} |
| `create.inline.hint` | Press {shortcut} to create |
| `create.created.toast` | {key} created |
| `create.created.toast.view` | View |
| `create.customer.page.title` | New ticket |
| `create.customer.field.subject` | Subject |
| `create.customer.field.details` | How can we help? |
| `create.customer.submit.label` | Submit ticket |
| `create.customer.success.title` | Ticket received |
| `create.customer.success.body` | We will reply to {email}. Your reference is {key}. |
| `create.url.prefill.notice` | Some fields were pre-filled from a link |

### `inbox` namespace (39 keys)
Owner doc: ui/inbox.md. File: `locales/<lang>/inbox.json`.

| Key | English text |
|---|---|
| `inbox.page.title` | Inbox |
| `inbox.filter.unread` | Unread |
| `inbox.filter.all` | All |
| `inbox.filter.snoozed` | Snoozed |
| `inbox.filter.type.aria` | Filter by type |
| `inbox.filter.type.all` | All types |
| `inbox.filter.type.mention` | Mentions |
| `inbox.filter.type.reply` | Replies |
| `inbox.filter.type.assignment` | Assignments |
| `inbox.filter.type.status_change` | Status changes |
| `inbox.filter.type.customer_reply` | {term.customer.one} replies |
| `inbox.filter.type.sla` | SLA |
| `inbox.filter.type.rule_notice` | Automation |
| `inbox.filter.type.system_notice` | System |
| `inbox.search.placeholder` | Search inbox |
| `inbox.group.toggle.label` | Group by {term.issue.one\|lower} |
| `inbox.group.expand.label` | Show {count, plural, one {# event} other {# events}} |
| `inbox.action.mark_all_read` | Mark all as read |
| `inbox.action.mark_read` | Mark as read |
| `inbox.action.mark_unread` | Mark as unread |
| `inbox.action.snooze` | Snooze |
| `inbox.action.snooze.until` | Snooze until {date, date, ::yMMMdjm} |
| `inbox.action.delete` | Delete |
| `inbox.action.delete_read` | Delete all read |
| `inbox.action.unsubscribe` | Unsubscribe from {term.issue.one\|lower} |
| `inbox.snooze.later_today` | Later today |
| `inbox.snooze.tomorrow` | Tomorrow |
| `inbox.snooze.next_week` | Next week |
| `inbox.snooze.custom` | Pick date and time… |
| `inbox.row.unread.aria` | Unread |
| `inbox.row.aria` | {summary}, {key}, {time} |
| `inbox.row.chip.managed` | Managed by admin |
| `inbox.bell.panel.title` | Latest notifications |
| `inbox.bell.panel.open_inbox` | Open inbox |
| `inbox.bell.panel.empty` | You are all caught up |
| `inbox.preview.empty` | Select a notification to preview it |
| `inbox.mode.customer.title` | Notifications |
| `inbox.mode.customer.empty` | No updates on your tickets yet |
| `inbox.retention.hint` | Read notifications are removed after {days, plural, one {# day} other {# days}} |

### `prefs` namespace (95 keys)
Owner doc: ui/preferences.md. File: `locales/<lang>/prefs.json`.

| Key | English text |
|---|---|
| `prefs.page.title` | Preferences |
| `prefs.section.appearance` | Appearance and regional |
| `prefs.section.notifications` | Notifications |
| `prefs.section.shortcuts` | Shortcuts |
| `prefs.section.behaviour` | Behaviour |
| `prefs.section.account` | Security & access |
| `prefs.section.translation` | Translation |
| `prefs.section.accessibility` | Accessibility |
| `prefs.section.layout` | Layout |
| `prefs.theme.label` | Theme |
| `prefs.theme.light` | Light |
| `prefs.theme.dark` | Dark |
| `prefs.theme.system` | System |
| `prefs.theme.custom` | Custom (reserved, not shipped in v1: unused until `ui.user_custom_themes` is enabled) |
| `prefs.theme.host` | Follow host app |
| `prefs.density.label` | Density |
| `prefs.density.compact` | Compact |
| `prefs.density.comfortable` | Comfortable |
| `prefs.font_size.label` | Font size |
| `prefs.font_size.small` | Small |
| `prefs.font_size.medium` | Medium |
| `prefs.font_size.large` | Large |
| `prefs.pointer_cursor.label` | Use pointer cursor on interactive elements |
| `prefs.underline_links.label` | Underline links |
| `prefs.language.label` | Language |
| `prefs.language.help` | Changes the language of menus and buttons. Content written by people is not changed. |
| `prefs.language.completeness` | {pct, number, ::percent} translated |
| `prefs.timezone.label` | Time zone |
| `prefs.timezone.workspace_default` | Workspace default ({name}) |
| `prefs.date_format.label` | Date format |
| `prefs.time_format.label` | Time format |
| `prefs.time_format.12h` | 12-hour |
| `prefs.time_format.24h` | 24-hour |
| `prefs.number_format.label` | Number format |
| `prefs.first_weekday.label` | First day of the week |
| `prefs.first_weekday.monday` | Monday |
| `prefs.first_weekday.sunday` | Sunday |
| `prefs.first_weekday.saturday` | Saturday |
| `prefs.notifications.matrix.type` | Type |
| `prefs.notifications.channel.inbox` | Inbox |
| `prefs.notifications.channel.email` | Email |
| `prefs.notifications.channel.slack` | Slack |
| `prefs.notifications.channel.teams` | Teams |
| `prefs.notifications.channel.push` | Push |
| `prefs.notifications.digest.label` | Email digest |
| `prefs.notifications.quiet_hours.label` | Quiet hours |
| `prefs.notifications.snooze_default.label` | Default snooze |
| `prefs.notifications.locked.tooltip` | This notification is required by your admin |
| `prefs.shortcuts.search.placeholder` | Search shortcuts |
| `prefs.shortcuts.rebind.label` | Rebind |
| `prefs.shortcuts.conflict.warning` | {keys} is already used by {action} |
| `prefs.shortcuts.reset.label` | Reset shortcuts |
| `prefs.shortcuts.disable_single.label` | Disable single-key shortcuts |
| `prefs.shortcuts.disable_single.help` | Recommended if you use voice control or screen-reader keys. |
| `prefs.behaviour.default_home.label` | Default home |
| `prefs.behaviour.auto_assign_create.label` | Assign to me when I create |
| `prefs.behaviour.auto_assign_start.label` | Assign to me when I start |
| `prefs.behaviour.comment_submit.label` | Submit comments with |
| `prefs.behaviour.comment_submit.enter` | Enter |
| `prefs.behaviour.comment_submit.mod_enter` | {mod}+Enter |
| `prefs.behaviour.emoji.label` | Convert emoticons to emoji |
| `prefs.behaviour.same_tab.label` | Open links in the same tab |
| `prefs.behaviour.layout.label` | Default {term.issue.one\|lower} layout |
| `prefs.behaviour.remember.label` | Remember last used type and {term.team.one\|lower} |
| `prefs.account.profile.label` | Profile |
| `prefs.account.api_keys.label` | Personal API keys |
| `prefs.account.connected.label` | Connected accounts |
| `prefs.account.sessions.label` | Sessions and devices |
| `prefs.account.sessions.revoke` | Sign out this device |
| `prefs.translation.mode.label` | Translate content |
| `prefs.translation.mode.off` | Off |
| `prefs.translation.mode.on_demand` | On demand |
| `prefs.translation.mode.auto` | Automatically |
| `prefs.translation.target.label` | Translate into |
| `prefs.translation.show_original.label` | Show original text by default |
| `prefs.a11y.reduce_motion.label` | Reduce motion |
| `prefs.a11y.high_contrast.label` | High contrast |
| `prefs.a11y.larger_targets.label` | Larger click targets |
| `prefs.a11y.screen_reader.label` | Extra screen-reader hints |
| `prefs.a11y.focus_ring.label` | Focus ring |
| `prefs.a11y.focus_ring.default` | Default |
| `prefs.a11y.focus_ring.strong` | Strong |
| `prefs.layout.reset_sidebar` | Reset sidebar layout |
| `prefs.layout.manage_favorites` | Manage favorites |
| `prefs.layout.reset_hidden` | Show hidden items |
| `prefs.saved.toast` | Preferences saved |
| `prefs.devices.title` | Browsers with offline data |
| `prefs.devices.intro` | These browsers hold an encrypted offline copy of your workspace. Remove one to make its copy unreadable. |
| `prefs.devices.this` | This browser |
| `prefs.devices.last_used` | Last used {date, date, ::yMMMd} |
| `prefs.devices.remove` | Remove |
| `prefs.devices.remove_confirm` | Remove this browser? Its offline copy becomes unreadable and unsent changes on it are lost. |
| `prefs.devices.empty` | No browsers hold offline data for you. |
| `prefs.agent.title` | AI (after first release) |
| `prefs.agent.instructions` | Personal instructions for the agent |

### `admin` namespace (219 keys)
Owner doc: ui/admin-*.md (workspace, workflow, fields, teams, access, sla, automation, integrations, data). File: `locales/<lang>/admin.json`.

| Key | English text |
|---|---|
| `admin.nav.title` | Settings |
| `admin.nav.general` | General |
| `admin.nav.terminology` | Terminology |
| `admin.nav.blueprints` | Blueprints |
| `admin.nav.branding` | Branding |
| `admin.nav.regional` | Regional |
| `admin.nav.security` | Workspace security |
| `admin.nav.plan` | Usage & limits |
| `admin.nav.danger` | Danger zone |
| `admin.nav.workflow` | Workflows |
| `admin.nav.fields` | Fields |
| `admin.nav.teams` | {term.team.other} |
| `admin.nav.access` | Members and permissions |
| `admin.nav.sla` | SLAs |
| `admin.nav.automation` | Automation |
| `admin.nav.integrations` | Integrations |
| `admin.nav.data` | Import & export |
| `admin.nav.audit` | Audit log |
| `admin.general.name.label` | Workspace name |
| `admin.general.url_key.label` | URL key |
| `admin.general.url_key.help` | Used in links and API paths. Lowercase letters, numbers and dashes. |
| `admin.terminology.title` | Terminology |
| `admin.terminology.intro` | Rename core concepts. Changes apply to menus, emails and notifications for this workspace. |
| `admin.terminology.language.label` | Language |
| `admin.terminology.col.default` | Default |
| `admin.terminology.col.singular` | Singular |
| `admin.terminology.col.plural` | Plural |
| `admin.terminology.reset_term` | Reset to default |
| `admin.terminology.preview.title` | Preview |
| `admin.terminology.preview.sidebar` | Sidebar |
| `admin.terminology.preview.list_header` | List header |
| `admin.terminology.preview.sample` | Sample {term.issue.one\|lower} |
| `admin.terminology.limit.free` | Your plan allows renaming up to {count, number} terms. |
| `admin.terminology.fallback.hint` | Empty fields use the default for {language}. |
| `admin.terminology.term.issue` | Issue |
| `admin.terminology.term.sub_issue` | Sub-issue |
| `admin.terminology.term.team` | Team |
| `admin.terminology.term.project` | Project |
| `admin.terminology.term.milestone` | Milestone |
| `admin.terminology.term.cycle` | Cycle |
| `admin.terminology.term.customer` | Customer |
| `admin.terminology.term.label` | Label |
| `admin.terminology.term.component` | Component |
| `admin.terminology.term.version` | Release |
| `admin.terminology.term.workspace` | Workspace |
| `admin.terminology.term.status` | Status |
| `admin.terminology.term.priority` | Priority |
| `admin.terminology.term.resolution` | Resolution |
| `admin.blueprints.title` | Blueprints |
| `admin.blueprints.apply.label` | Apply blueprint |
| `admin.blueprints.preview.label` | Preview changes |
| `admin.blueprints.merge.added` | {count, plural, one {# item will be added} other {# items will be added}} |
| `admin.blueprints.merge.changed` | {count, plural, one {# item will change} other {# items will change}} |
| `admin.blueprints.save_as.label` | Save configuration as blueprint |
| `admin.blueprints.export.label` | Export |
| `admin.blueprints.import.label` | Import |
| `admin.blueprints.import.skipped` | {count, plural, one {# item was skipped} other {# items were skipped}} |
| `admin.blueprints.update.available` | Version {version} is available |
| `admin.branding.title` | Branding |
| `admin.branding.logo.label` | Logo |
| `admin.branding.favicon.label` | Favicon |
| `admin.branding.accent.label` | Accent colour |
| `admin.branding.contrast.warning` | This colour has low contrast on the selected background. |
| `admin.branding.domain.label` | Custom domain |
| `admin.branding.domain.verify` | Verify domain |
| `admin.branding.email.header` | Email header |
| `admin.branding.email.footer` | Email footer |
| `admin.branding.email.sender` | Sender name |
| `admin.branding.email.reply_to` | Reply-to address |
| `admin.branding.legal.label` | Legal text |
| `admin.regional.title` | Regional |
| `admin.regional.languages.label` | Enabled languages |
| `admin.regional.default_language.label` | Default language |
| `admin.regional.default_language.help` | Used when a member has not chosen a language. |
| `admin.regional.timezone.label` | Default time zone |
| `admin.regional.week_start.label` | First day of the week |
| `admin.regional.working_days.label` | Working days |
| `admin.regional.business_hours.label` | Business hours |
| `admin.regional.rtl.note` | Right-to-left languages mirror the layout automatically. |
| `admin.regional.language.incomplete` | {language} is {pct, number, ::percent} translated; missing text appears in {fallback}. |
| `admin.security.title` | Workspace security |
| `admin.security.twofa.label` | Require two-factor authentication |
| `admin.security.session.label` | Maximum session age |
| `admin.security.ip_allow.label` | IP allow-list |
| `admin.security.guests.label` | Allow guest invitations |
| `admin.plan.title` | Usage & limits |
| `admin.plan.seats.label` | {used, number} of {limit, number} seats used |
| `admin.plan.upgrade.label` | Upgrade |
| `admin.danger.export.label` | Export workspace |
| `admin.danger.delete.label` | Delete workspace |
| `admin.danger.delete.confirm` | Type {name} to confirm |
| `admin.danger.transfer.label` | Transfer ownership |
| `admin.workflow.title` | Workflows |
| `admin.workflow.status.add` | Add {term.status.one\|lower} |
| `admin.workflow.status.category.backlog` | Backlog |
| `admin.workflow.status.category.unstarted` | Unstarted |
| `admin.workflow.status.category.started` | Started |
| `admin.workflow.status.category.completed` | Completed |
| `admin.workflow.status.category.canceled` | Canceled |
| `admin.workflow.transition.add` | Add transition |
| `admin.workflow.gate.add` | Add gate |
| `admin.workflow.publish.label` | Publish |
| `admin.workflow.draft.badge` | Draft |
| `admin.workflow.customer_label.help` | Name shown to {term.customer.other\|lower} instead of the internal name. |
| `admin.fields.title` | Fields |
| `admin.fields.add.label` | Add field |
| `admin.fields.label_override.label` | Label override |
| `admin.fields.help_override.label` | Help text override |
| `admin.fields.required.label` | Required |
| `admin.fields.required.always` | Always |
| `admin.fields.required.on_create` | On create |
| `admin.fields.required.on_transition` | On transition |
| `admin.fields.layer.workspace` | Workspace |
| `admin.fields.layer.team` | {term.team.one} |
| `admin.fields.layer.type` | {term.issue.one} type |
| `admin.fields.change_job.progress` | {done, number} of {total, number} {term.issue.other\|lower} updated |
| `admin.teams.title` | {term.team.other} |
| `admin.teams.add.label` | New {term.team.one\|lower} |
| `admin.teams.key.label` | {term.team.one} key |
| `admin.teams.triage.label` | Triage |
| `admin.teams.cycles.label` | {term.cycle.other} |
| `admin.teams.default_assignee.label` | Default assignee |
| `admin.access.title` | Members and permissions |
| `admin.access.invite.label` | Invite members |
| `admin.access.role.label` | Role |
| `admin.access.member_type.staff` | Staff |
| `admin.access.member_type.customer` | {term.customer.one} |
| `admin.access.request.pending` | {count, plural, one {# access request} other {# access requests}} |
| `admin.access.api_keys.label` | API keys |
| `admin.sla.title` | SLAs |
| `admin.sla.policy.add` | Add policy |
| `admin.sla.target.first_response` | First response target |
| `admin.sla.target.resolution` | Resolution target |
| `admin.sla.calendar.label` | Calendar |
| `admin.sla.pause.label` | Pause on statuses |
| `admin.automation.title` | Automation |
| `admin.automation.rule.add` | New rule |
| `admin.automation.rule.enabled` | Enabled |
| `admin.automation.rule.run_log` | Run log |
| `admin.automation.trigger.label` | When |
| `admin.automation.condition.label` | If |
| `admin.automation.action.label` | Then |
| `admin.integrations.title` | Integrations |
| `admin.integrations.connect.label` | Connect |
| `admin.integrations.disconnect.label` | Disconnect |
| `admin.integrations.webhook.add` | New webhook |
| `admin.integrations.webhook.secret.label` | Signing secret |
| `admin.integrations.webhook.include_internal.warning` | This webhook will receive internal comments. |
| `admin.data.title` | Import & export |
| `admin.data.import.start` | Start import |
| `admin.data.import.progress` | {done, number} of {total, number} imported |
| `admin.data.export.start` | Start export |
| `admin.data.export.ready` | Your export is ready |
| `admin.audit.title` | Audit log |
| `admin.audit.filter.actor` | Actor |
| `admin.audit.filter.action` | Action |
| `admin.strict.title` | Strict data rules |
| `admin.strict.toggle.label` | Apply strict data rules to this workspace |
| `admin.strict.status.off` | Off |
| `admin.strict.status.on` | On since {date}, policy version {version} |
| `admin.strict.explain.body` | When this is on, Draqen keeps less data on people's devices and locks it. Everything stored in the browser is encrypted with a key that only the server can issue, so a copy of the disk is unreadable. The key is kept in memory: after a reload or restart a device needs a connection to unlock its data, so offline start is not available. A tab that stays open keeps working offline. People may notice one short extra wait when they open the app, a smaller offline window and no offline attachments. |
| `admin.strict.locked.plan` | Available on Enterprise, or as an add-on. Ask your instance operator. |
| `admin.strict.locked.request` | Request access |
| `admin.strict.profile.title` | What changes |
| `admin.strict.profile.encryption` | Local data is encrypted on each device |
| `admin.strict.profile.window` | Offline window: at most {days, number} days |
| `admin.strict.profile.issues` | {count, plural, one {At most # {term.issue.one|lower} per device} other {At most # {term.issue.other|lower} per device}} |
| `admin.strict.profile.comments` | Comments are loaded when opened |
| `admin.strict.profile.customers` | Customers keep no personal data on their devices |
| `admin.strict.profile.idle` | Devices clear their data after {hours, number} hours without use |
| `admin.strict.profile.files` | Attachments and thumbnails are not stored on devices |
| `admin.strict.profile.persist` | The browser is never asked to keep storage permanently |
| `admin.strict.profile.source` | Strict data rules |
| `admin.strict.storage.label` | Local storage |
| `admin.strict.storage.encrypted` | Encrypted on the device |
| `admin.strict.storage.memory` | Memory only (shared devices) |
| `admin.strict.storage.memory.help` | Nothing is written to the device. Every visit loads again, and offline editing is not saved. |
| `admin.strict.rotate.label` | Rotate device keys every (days) |
| `admin.strict.rotate.help` | 0 means never. Rotation never loses unsent changes. |
| `admin.strict.devices.summary` | {count, plural, one {# browser has a key} other {# browsers have a key}}. Oldest key: {days, number} days. |
| `admin.strict.devices.rotate_all` | Rotate all device keys now |
| `admin.strict.devices.remove_user` | Remove one person's devices |
| `admin.strict.future.title` | Not available yet |
| `admin.strict.future.note` | These will attach to this switch later. Nothing here is enforced today. |
| `admin.strict.future.exports` | Block exports |
| `admin.strict.future.print` | Restrict print and copy |
| `admin.strict.future.ip` | Require an IP allow-list |
| `admin.strict.future.token` | Shorter sign-in lifetime |
| `admin.strict.future.session` | Stricter session length |
| `admin.strict.badge.planned` | Planned |
| `admin.strict.enable.title` | Enable strict data rules? |
| `admin.strict.enable.body` | Every signed-in browser rebuilds its local copy once. Unsent changes are kept. |
| `admin.strict.enable.confirm` | Enable strict data rules |
| `admin.strict.enable.progress` | Rolling out: {done, number} of {total, number} browsers |
| `admin.strict.disable.title` | Disable strict data rules? |
| `admin.strict.disable.body` | Turning this off destroys the encryption keys of all devices. Devices that are online save their unsent changes first and then clear their local copy. Unsent changes on devices that are offline right now are lost. |
| `admin.strict.disable.type_name` | Type the workspace name to confirm |
| `admin.strict.disable.confirm` | Disable and destroy keys |
| `admin.strict.rotate_dialog.title` | Rotate device keys now? |
| `admin.strict.rotate_dialog.body` | Devices that are online save their unsent changes first and then clear their local copy. Unsent changes on devices that are offline right now are lost. People sign in again to get a new key. |
| `admin.strict.rotate_dialog.confirm` | Rotate keys |
| `admin.strict.rotate_dialog.result` | {count, plural, one {# key revoked} other {# keys revoked}} |
| `admin.strict.error.mismatch` | The name does not match. |
| `admin.strict.error.entitlement` | This plan does not include strict data rules. |
| `admin.strict.lost_entitlement` | Your plan no longer includes this. It stays on until you switch it off. |
| `admin.strict.memory_note` | Offline editing is not saved in this mode. |
| `admin.localdata.title` | Local data on devices |
| `admin.localdata.profile.standard` | Standard |
| `admin.localdata.profile.strict` | Strict data rules |
| `admin.localdata.encryption.off` | Off. Device disk encryption applies. |
| `admin.localdata.encryption.on` | On: {count, plural, one {# browser} other {# browsers}}, oldest key {days, number} days |
| `admin.localdata.wipe` | Always wiped on sign-out, on losing access and on workspace removal. Idle wipe: {hours, number} hours. |
| `admin.localdata.open_strict` | Open strict data rules |
| `admin.help.title` | Help menu links |
| `admin.help.docs_url` | Docs URL |
| `admin.help.contact_url` | Contact URL |
| `admin.help.community_url` | Community URL |
| `admin.help.status_url` | Status URL |
| `admin.help.changelog_url` | What's new (changelog) URL |

### `errors` namespace (29 keys)
Owner doc: 12-api-conventions.md §7 (code -> key `errors.<code>.message`). File: `locales/<lang>/errors.json`.

| Key | English text |
|---|---|
| `errors.unauthenticated.message` | Your session has expired. Sign in again. |
| `errors.forbidden.message` | You do not have permission to do this. |
| `errors.not_found.message` | We could not find what you were looking for. |
| `errors.validation_failed.message` | Some fields need your attention. |
| `errors.conflict.message` | This was changed by someone else. Reload to see the latest version. |
| `errors.gate_failed.message` | This change needs more information before it can be saved. |
| `errors.ratelimited.message` | Too many requests. Try again in {seconds, plural, one {# second} other {# seconds}}. |
| `errors.cost_exceeded.message` | This request is too large. Narrow your filters, ask for fewer items per page, or include fewer related objects. |
| `errors.entitlement_required.message` | {feature} is not included in your plan. |
| `errors.internal.message` | Something went wrong on our side. Request ID: {requestId}. |
| `errors.setting_locked.message` | This setting is locked by an administrator. |
| `errors.network.offline.message` | You appear to be offline. |
| `errors.network.timeout.message` | The request timed out. Try again. |
| `errors.field.required` | {field} is required. |
| `errors.field.too_long` | {field} must be at most {max, number} characters. |
| `errors.field.too_short` | {field} must be at least {min, number} characters. |
| `errors.field.invalid_format` | {field} is not in the expected format. |
| `errors.field.invalid_date` | Enter a valid date. |
| `errors.field.must_be_number` | {field} must be a number. |
| `errors.field.out_of_range` | {field} must be between {min, number} and {max, number}. |
| `errors.field.duplicate` | {field} is already in use. |
| `errors.upload.too_large` | File is larger than {limit}. |
| `errors.upload.type_not_allowed` | This file type is not allowed. |
| `errors.upload.failed` | Upload failed. Try again. |
| `errors.gate.missing_field` | {field} is required to move to {status}. |
| `errors.transition.not_allowed` | You cannot move this {term.issue.one\|lower} to {status}. |
| `errors.permission.missing` | You need the “{permission}” permission. |
| `errors.request_id.label` | Request ID |
| `errors.request_id.copy` | Copy request ID |

### `notify` namespace (35 keys)
Owner doc: catalogs/events.md §4.2 (server-rendered; email, inbox rows, push). File: `locales/<lang>/notify.json`.

| Key | English text |
|---|---|
| `notify.mention.summary` | {actor} mentioned you in {key} |
| `notify.reply.summary` | {actor} replied on {key} |
| `notify.assignment.assigned.summary` | {actor} assigned {key} to you |
| `notify.assignment.unassigned.summary` | {actor} unassigned you from {key} |
| `notify.assignment.lead.summary` | {actor} made you lead of {name} |
| `notify.status_change.summary` | {actor} moved {key} to {status} |
| `notify.customer_reply.summary` | {customer} replied on {key} |
| `notify.sla_warning.summary` | {key} is at risk of breaching its SLA in {duration} |
| `notify.sla_breach.summary` | {key} breached its SLA |
| `notify.rule_notice.summary` | Rule “{rule}” {outcome, select, completed {completed} failed {failed} disabled {was disabled} other {ran}} |
| `notify.system_notice.gate_failed` | Your change to {key} was blocked by a gate |
| `notify.system_notice.import_finished` | Import finished: {count, plural, one {# {term.issue.one\|lower} imported} other {# {term.issue.other\|lower} imported}} |
| `notify.system_notice.export_ready` | Your export is ready to download |
| `notify.system_notice.limit_reached` | You have reached {percent, number, ::percent} of your {limit} limit |
| `notify.access_request.created` | {actor} requested access to {name} |
| `notify.access_request.approved` | Your request for {name} was approved |
| `notify.access_request.denied` | Your request for {name} was denied |
| `notify.project_update.summary` | {actor} posted an update on {name} |
| `notify.view_match.summary` | {count, plural, one {# new {term.issue.one\|lower} matches} other {# new {term.issue.other\|lower} match}} {view} |
| `notify.reminder.summary` | Reminder: {key} |
| `notify.ticket_reply.summary` | {agent} replied to your ticket {key} |
| `notify.ticket_status.summary` | Your ticket {key} is now {status} |
| `notify.ticket_survey.summary` | How did we do on {key}? |
| `notify.release_notes.summary` | New release notes: {name} |
| `notify.email.subject.digest` | {count, plural, one {# update} other {# updates}} in {workspace} |
| `notify.email.digest.greeting` | Hi {name}, |
| `notify.email.cta.open` | Open {key} |
| `notify.email.footer.manage` | Manage your notification settings |
| `notify.email.footer.managed` | Some notifications are required by your admin |
| `notify.email.footer.sent_by` | Sent by {workspace} |
| `notify.sla.state.on_track` | On track |
| `notify.sla.state.at_risk` | At risk |
| `notify.sla.state.breached` | Breached |
| `notify.sla.state.paused` | Paused |
| `notify.rule.message.default_fail` | The rule could not complete: {reason} |

### `empty` namespace (35 keys)
Owner doc: ui/*.md section 'States' (one key pair per empty state). File: `locales/<lang>/empty.json`.

| Key | English text |
|---|---|
| `empty.inbox.title` | You are all caught up |
| `empty.inbox.body` | New mentions, assignments and replies will show here. |
| `empty.my_issues.title` | No {term.issue.other\|lower} assigned to you |
| `empty.my_issues.body` | {term.issue.other} assigned to you will appear here. |
| `empty.team_issues.title` | No {term.issue.other\|lower} yet |
| `empty.team_issues.body` | Create the first {term.issue.one\|lower} to get started. |
| `empty.team_issues.cta` | Create {term.issue.one\|lower} |
| `empty.triage.title` | Triage is empty |
| `empty.triage.body` | New requests land here for review. |
| `empty.backlog.title` | Backlog is empty |
| `empty.cycles.title` | No {term.cycle.other\|lower} yet |
| `empty.cycles.cta` | Create {term.cycle.one\|lower} |
| `empty.projects.title` | No {term.project.other\|lower} yet |
| `empty.projects.cta` | Create {term.project.one\|lower} |
| `empty.views.title` | No saved views |
| `empty.views.body` | Save a filter as a view to reuse it. |
| `empty.customers.title` | No {term.customer.other\|lower} yet |
| `empty.customers.cta` | Add {term.customer.one\|lower} |
| `empty.dashboards.title` | No dashboards yet |
| `empty.roadmap.title` | Nothing on the roadmap yet |
| `empty.search.title` | No results |
| `empty.search.body` | Try different keywords or remove filters. |
| `empty.comments.title` | No comments yet |
| `empty.history.title` | No activity yet |
| `empty.attachments.title` | No attachments |
| `empty.subissues.title` | No {term.sub_issue.other\|lower} |
| `empty.worklog.title` | No time logged |
| `empty.kb.title` | No articles yet |
| `empty.tickets.title` | You have no tickets |
| `empty.tickets.cta` | Submit a ticket |
| `empty.rules.title` | No rules yet |
| `empty.webhooks.title` | No webhooks yet |
| `empty.blueprints.title` | No custom blueprints |
| `empty.members.title` | No members match your search |
| `empty.audit.title` | No audit events for this period |

### `a11y` namespace (25 keys)
Owner doc: cross-cutting (aria-label / live region text). File: `locales/<lang>/a11y.json`.

| Key | English text |
|---|---|
| `a11y.live.issue_updated` | {key} was updated |
| `a11y.live.issue_created` | {key} was created |
| `a11y.live.moved` | {key} moved to {name} |
| `a11y.live.list_loaded` | {count, plural, one {# {term.issue.one\|lower} loaded} other {# {term.issue.other\|lower} loaded}} |
| `a11y.live.filter_applied` | Filter applied. {count, plural, one {# result} other {# results}} |
| `a11y.live.saved` | Saved |
| `a11y.live.error` | Error: {message} |
| `a11y.landmark.sidebar` | Main navigation |
| `a11y.landmark.main` | Main content |
| `a11y.landmark.topbar` | Toolbar |
| `a11y.landmark.details` | Properties |
| `a11y.skip.to_content` | Skip to main content |
| `a11y.dialog.close.aria` | Close dialog |
| `a11y.menu.open.aria` | Open menu for {name} |
| `a11y.sort.column.aria` | Sort by {name}, currently {direction, select, asc {ascending} desc {descending} other {unsorted}} |
| `a11y.avatar.aria` | {name} |
| `a11y.avatar.stack.aria` | {count, plural, one {# person} other {# people}}: {names} |
| `a11y.priority.aria` | {term.priority.one}: {name} |
| `a11y.status.aria` | {term.status.one}: {name} |
| `a11y.drag.pickup` | Picked up {name}. Use arrow keys to move, space to drop. |
| `a11y.drag.drop` | Dropped {name} at position {position, number} |
| `a11y.drag.cancel` | Move cancelled |
| `a11y.progress.aria` | {done} of {total} complete |
| `a11y.editor.toolbar.aria` | Formatting toolbar |
| `a11y.shortcut.aria` | Shortcut: {keys} |

### `shortcuts` namespace (35 keys)
Owner doc: 08-keyboard-shortcuts.md + shortcuts.json (action labels; key glyphs are NOT keys). File: `locales/<lang>/shortcuts.json`.

| Key | English text |
|---|---|
| `shortcuts.key.mod.mac` | ⌘ |
| `shortcuts.key.mod.other` | Ctrl |
| `shortcuts.key.alt.mac` | ⌥ |
| `shortcuts.key.alt.other` | Alt |
| `shortcuts.key.shift.label` | Shift |
| `shortcuts.key.enter.label` | Enter |
| `shortcuts.key.esc.label` | Esc |
| `shortcuts.key.backspace.label` | Backspace |
| `shortcuts.key.space.label` | Space |
| `shortcuts.key.chord.then` | then |
| `shortcuts.help.title` | Keyboard shortcuts |
| `shortcuts.help.search.placeholder` | Search shortcuts |
| `shortcuts.help.group.general` | General |
| `shortcuts.help.group.navigation` | Navigation |
| `shortcuts.help.group.issue` | {term.issue.one} |
| `shortcuts.help.group.list` | List |
| `shortcuts.action.issue.create` | Create {term.issue.one\|lower} |
| `shortcuts.action.issue.create_template` | Create from template |
| `shortcuts.action.issue.assign_me` | Assign to me |
| `shortcuts.action.issue.set_status` | Change {term.status.one\|lower} |
| `shortcuts.action.issue.set_priority` | Change {term.priority.one\|lower} |
| `shortcuts.action.issue.set_assignee` | Change assignee |
| `shortcuts.action.issue.set_labels` | Change {term.label.other\|lower} |
| `shortcuts.action.issue.subscribe` | Subscribe |
| `shortcuts.action.issue.favorite` | Toggle favorite |
| `shortcuts.action.go.inbox` | Go to inbox |
| `shortcuts.action.go.my_issues` | Go to my {term.issue.other\|lower} |
| `shortcuts.action.cmd.open` | Open command menu |
| `shortcuts.action.help.open` | Show shortcuts |
| `shortcuts.action.list.next` | Next row |
| `shortcuts.action.list.prev` | Previous row |
| `shortcuts.action.list.open` | Open |
| `shortcuts.action.list.select` | Select row |
| `shortcuts.action.list.select_all` | Select all |
| `shortcuts.action.undo` | Undo |

### `kb` namespace (13 keys)
Owner doc: ui/knowledge-docs.md, ui/customers-support.md (portal). File: `locales/<lang>/kb.json`.

| Key | English text |
|---|---|
| `kb.portal.title` | Help centre |
| `kb.portal.search.placeholder` | Search articles |
| `kb.portal.article.helpful` | Was this helpful? |
| `kb.portal.article.yes` | Yes |
| `kb.portal.article.no` | No |
| `kb.portal.article.updated` | Updated {date, date, ::yMMMd} |
| `kb.portal.tickets.status.open` | Open |
| `kb.portal.tickets.status.waiting` | Waiting for you |
| `kb.portal.tickets.status.resolved` | Resolved |
| `kb.portal.reply.placeholder` | Write a reply… |
| `kb.portal.reply.submit` | Send reply |
| `kb.portal.csat.title` | How did we do? |
| `kb.portal.csat.thanks` | Thanks for your feedback |


### `archive` namespace (24 keys)
Owner doc: `features/F30-archive-tiering.md` section 9, `features/F21-import-sync-export.md` 9.1 (wizard step), `ui/views-search-home.md` section 2. File: `locales/<lang>/archive.json`. Load class: lazy (route-level). Added Nov 20 for D-F30-3.

| Key | English text |
|---|---|
| `archive.badge` | Archived |
| `archive.search.include` | Include archived |
| `archive.search.heading` | Archived issues |
| `archive.search.note` | Archived issues match title, keys and source ids only. Open one to search its text. |
| `archive.search.matched_title` | Matched title |
| `archive.search.matched_key` | Matched key {key} |
| `archive.search.matched_external_id` | Matched {source} id {id} |
| `archive.search.matched_excerpt` | Matched excerpt |
| `archive.search.only_archived` | {count, plural, one {No live results. # archived issue matches.} other {No live results. # archived issues match.}} |
| `archive.search.filter_unavailable` | This filter is not available for archived issues. |
| `archive.stubsearch.title` | What stays searchable after archive |
| `archive.stubsearch.intro` | Old closed issues move to cheap archive storage. They cannot be searched by their text, but they stay findable by what you choose here. |
| `archive.stubsearch.always_on` | Always on |
| `archive.stubsearch.title_key` | Title and {term.issue\|lower} key |
| `archive.stubsearch.source_ids` | Ids from the source system (Jira, Linear, GitHub and others) |
| `archive.stubsearch.facet` | Filter archived {term.issue.other\|lower} by {field} |
| `archive.stubsearch.excerpt` | Short excerpt of the description |
| `archive.stubsearch.excerpt_chars` | First {chars, number} characters |
| `archive.stubsearch.excerpt_warning` | The excerpt is stored as readable text in the database. |
| `archive.stubsearch.recommended` | Use recommended |
| `archive.stubsearch.later` | You can change this later in Settings > Data > Archive. |
| `archive.stubsearch.cost` | Changing this re-reads the archive once: about {issues, number} {term.issue.other\|lower}, {reads, number} storage requests, about {cost}. |
| `archive.stubsearch.rebuild_running` | Updating archived search: {done, number} of {total, number}. Results use the previous settings until it finishes. |
| `archive.stubsearch.flag_off` | Archive is off in this workspace. This choice applies when you turn it on. |

### `sync` namespace (13 keys)
Owner doc: `browser-database.md` section 16.6, `features/F26-ui-shell-sync-engine.md` (F26-U50). File: `locales/<lang>/sync.json`. Load class: lazy (loaded only when strict data rules are on). Added Nov 20 for D-BDB-8.

| Key | English text |
|---|---|
| `sync.locked.title` | Your offline data is locked |
| `sync.locked.body.offline` | Connect to the internet to unlock it. Your unsent changes are kept and are sent after unlock. |
| `sync.locked.body.rate_limited` | Too many attempts. Try again in {seconds, number} seconds. |
| `sync.locked.body.revoked` | This device was removed and its local data was cleared. Sign in again to continue. |
| `sync.locked.body.wrong_key` | This device's data could not be unlocked, so it was cleared and loads again. |
| `sync.locked.unlocking` | Unlocking… |
| `sync.locked.retry` | Try again |
| `sync.locked.why` | Your workspace uses strict data rules: data on this device is encrypted and unlocked only while you are connected. A tab that stays open keeps working offline. |
| `sync.strict.banner.on` | Your workspace switched on strict data rules. Your data is rebuilding once. |
| `sync.strict.banner.flush` | Saving your changes before clearing this device… |
| `sync.strict.banner.lost` | Some unsent changes on this device could not be saved and were lost. |
| `sync.strict.attach_online` | Attaching files needs a connection in this workspace. |
| `sync.strict.memory_banner` | This workspace keeps nothing on this device. Unsent changes are lost if you close the tab. |

## 21. Lint list
CI runs these on every PR (`pnpm i18n:lint`, `pnpm lint`); each is **error** unless marked (w)arning.

**Keys**
1. Key matches `^[a-z0-9_]+(\.[a-z0-9_]+){2,4}$`, first segment is a registered namespace, length ≤ 80.
2. Key defined in `en` exactly once; no duplicates across namespaces; no key defined outside its owner namespace.
3. No dynamic key construction (`t(a + b)`, template literals) except via the typed `tKeyMap` helper for enumerations (`errors.<code>.message`, `notify.<type>.summary`), which has a CI test listing all enum values.
4. Unused key (after grace) (w→error at release); missing key used in code = error; key used only in a deprecated state (w).
5. Every key referenced in `ui/*.md` exists; every ui doc with a page has an "i18n keys" section (w).

**Messages**
6. ICU parses; apostrophes balanced; `plural`/`select` have `other`.
7. Plural categories complete per language (section 14).
8. Argument names/types identical between `en` and each language; no extra/missing arguments; `#` only inside plural.
9. Tag names limited to whitelist (`b i code link kbd`); no raw `<` `>` HTML, no `&entities;`.
10. Term tokens: only the 14 `term_key`s, only `.one|.other`, only modifiers `|lower` and `@form`; token parity with `en`; no term word hard-coded in English values (a denylist: "issue", "project", "team", "cycle", "customer", "label", "workspace", "status", "priority", "milestone", "component", "version", "resolution" as whole words outside tokens → warning, review required; allowlist via context note).
11. Mid-sentence tokens carry `|lower`; sentence-initial tokens do not (w).
12. No concatenation: a value that ends with `:`, `-` or starts lower-case with no context note (w).
13. Max length: English ≤ 500 chars; translations ≤ 2x the English length unless `maxLen` allows (w).
14. No trailing/leading whitespace; NFC; no smart-quote mixing; ellipsis is `…`.
15. No `{count}`-less plural wording like `item(s)`.
16. Numbers/dates use skeletons; custom patterns (`{n, number, 0.00}`) rejected.
17. No URLs, emails, or key patterns (`DQ-123`) hard-coded in values (pass as arguments).
18. Do-not-translate list items (`Draqen`, `SLA`) appear unchanged where in the source.
19. Server messages: no raw exception text arguments; every error `code` in the OpenAPI enum has `errors.<code>.message`; every notification type in `catalogs/events.md` §4.2 has a `notify.<type>.summary` key.

**Components**
20. No literal user-visible strings in JSX/templates/`title`/`alt`/`placeholder` (allowlist for dev-only). Detect also via pseudo-locale e2e (section 11).
21. Icon-only controls must have an `.aria` key.
22. No physical CSS properties (`left`, `right`, `margin-left`, `padding-right`, `text-align:left`); logical only. Icons that must mirror carry `data-mirror`.
23. No `toLocaleString`, `toLocaleDateString`, `Date#toString`, `parseFloat` on formatted strings; only the shared `fmt` helpers over `Intl`.
24. No `if (lang === …)` outside the i18n runtime.
25. No `.toLowerCase()/.toUpperCase()` on translated or term text (use `|lower` / `Intl` aware helper).
26. No string-based pluralisation in code (`count === 1 ? … : …`).
27. Shortcut labels come from `shortcuts.action.<id>`; no hard-coded key glyphs (⌘/Ctrl) in JSX.
28. Text widths are not fixed (`width` in `px` on text containers) (w); buttons must allow wrapping or ellipsis with tooltip.
29. Namespaces: a route imports only declared namespaces; bundle size per namespace within budget.
30. Catalogue JSON: UTF-8, keys sorted, LF, no comments, `$meta` present and `version` incremented when content changed.
31. Docs lint: terminology sentence in docs uses "issue" in prose, but UI mock-ups in `ui/*.md` must use keys, not literal words (w).

## 22. DECISIONS-NEEDED
| ID | Question | Default (applied if no answer) |
|---|---|---|
| D-i18n-1 | Add `extensions.i18n {key, params}` and per-field `fields[].i18n` to problem+json so clients can re-render in their own language/terms? | **Yes**, additive; `message` is also localised using `Accept-Language` → `user_prefs.ui_language` → workspace default → `en` |
| D-i18n-2 | Initial language set and thresholds | **ANSWERED (batch 8): mirror the dashboard repo.** Launch: `en`, `en-AU`, `en-GB`, `en-US`, `es`, `es-MX`, `fr`, `fr-CA` (BCP-47 ids, section 8.1); thresholds in section 15 step 4. More languages (`de`, `pt-BR`, then `ar` as first RTL, D-i18n-7) added later |
| D-i18n-3 | Translation management system / vendor | Hosted TMS with GitHub/GitLab sync and context screenshots (e.g. Crowdin-class); fallback = PR-based workflow with the same checks, no vendor lock-in because the file format is plain JSON |
| D-i18n-4 | Add `languages.term_lowercase boolean default true` (and make `|lower` a no-op when false) | **Yes** (false for `de` and other noun-capitalising languages) |
| D-i18n-5 | Term grammatical `forms` usage (e.g. `@genitive`) | Supported by the token grammar but **not used** in the starter inventory; only enabled per language when a translator needs it |
| D-i18n-6 | Store user gender or addressing form (formal/informal "you") for languages that need it | **No** gender; informal/neutral wording by default; formal register chosen per language by the translator (`de` Sie, `fr` vous) as a single decision per language, not per user |
| D-i18n-7 | RTL: real RTL language required before RTL is declared supported? | Yes: `ar` (or `he`) reviewed + `ar-XB` pseudo tests green; before then `languages.rtl=true` rows are hidden from the language picker |
| D-i18n-8 | On renaming a term, offer a content-glossary `replace` entry? | Offer as an opt-in checkbox, never automatic (section 16) |
| D-i18n-9 | Shortcut matching on non-Latin layouts (`event.code` vs `event.key`) | Match letter shortcuts on `event.code` when the layout is not Latin, display the Latin glyph; per-language override list in `shortcuts.json` |
| D-i18n-10 | Server-side sort of localised names | Sort by `name_default` (workspace default language); client resorts the loaded window with `Intl.Collator` |
| D-i18n-11 | Notification rendering: structured data rendered at display time (default) vs rendered strings stored | Structured data; only push payloads and emails render on the server |
| D-i18n-12 | Retention for catalogue versions on CDN | Keep the previous 5 `catalog_version`s per language (stale-module compatibility); prune older |
| D-i18n-13 | Terminology plan limits | none: Free has no terminology cap (D-F03-5), so no compile-time plan filtering is needed |
| D-i18n-14 | Customer portal language selection | Browser `Accept-Language` for anonymous visitors → contact preference once known → workspace default |
| D-i18n-15 | Per-team language override (`regional.language` team setting, doc 03 §3.x) | Affects **server-rendered** text for team-scoped outputs (e.g. support emails from the team queue) and portal default, **not** a member's own UI language |
| D-i18n-16 | Where blueprint language packs live | Inside the blueprint `definition` (per-language maps for names/templates), versioned with the blueprint; apply copies into `*_i18n` |
