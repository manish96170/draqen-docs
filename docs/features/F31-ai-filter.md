# F31 Filter with AI (natural language to filter)

Status: draft (written Dec 7 2026 from owner answer B50-15, entry H4; docs only, nothing built; **after the first release**)
Phase: 4     Priority: P3     Stream: S6 / U2
Depends on: F07 (AST, text query language, `filter.Validate`, registry), F18 units F18-30 and F18-31 (AI settings, providers, token budget), the port `aiprov.Provider` (unit F27-I47, merged), F25 (entitlements and meters)     Blocks: none

Reference product: Linear's "filter with AI" (paraphrased from its public filter help page). The assistant of this feature is a **translator from a sentence to a filter**; it never runs the filter and never reads issues.

## 1. Goal and user stories
- As a member I type "issues assigned to me that are due next week" in the filter box and get the filter chips for it, which I can check, edit and apply.
- As an admin I can switch the feature off, restrict it to a plan, and decide how much workspace vocabulary may be sent to the model provider.
- As a self-hosting operator I can bring my own provider key (B50-15: bring-your-own key on self-hosted).
- As a security reviewer I can see that no issue title, description, comment or customer data is ever sent to the provider.

## 2. Scope
In: one endpoint, prompt contract, data-minimisation rules, validation, rate and token cost, audit, entitlement, UI box in the filter popover, mobile, tests. Out: natural-language **search** and semantic search (`search.semantic`, F07 section 1 hook), AI that edits issues, Loops and agents (F18-33 onwards), command-menu AI ("ask Draqen"), saved-view generation. Decided in batch 50: after the first release; sends only field and option names, never issue text; shows the built filter before running; bring-your-own key on self-hosted; entitlement `ai`; **500 character limit**.

As-built check (Dec 7 2026): `draqen-api` main has the port `internal/platform/ports/aiprov` (F27-I47, merged): `Provider.Complete(ctx, CompleteReq{Model, Messages, JSON, MaxTokens})` with validation limits (256 messages, 1,048,576 max tokens), `Embed`, a fake provider and budget tests. No AI feature code, no `internal/ai/*` package and no filter code exists yet. F31 uses the port as built (JSON mode via `CompleteReq.JSON`; the port's own note says that JSON-mode support is an open owner question, D-F31-3).

## 3. Dependencies
Consumed: `filter.ParseQuery` (F07 8.4: text language to AST with diagnostics), `filter.Validate`, `filter.Normalize`, registry (F07 4.6), `aiprov.Provider` (as built), F18-31 provider store and token budget (`ai.tokens_per_month`, no overage: the feature pauses at quota), `settings` registry, `ratelimit` cost accounting, audit (F22), entitlement `ai` and `ai_byo_key` (`16-editions-and-plans.md`).
Provided: `filterai.Translate(ctx, actor, Request) (Result, error)` (Go) and the endpoint below.

## 4. Data
No new table. Settings keys (requests to `data-model/03` 3.29, owner F18 for the `ai.*` namespace):
| Key | Type | Default | Scope | Meaning |
|---|---|---|---|---|
| `ai.filter.enabled` | bool | true (when entitlement `ai` and a provider exist) | W | switch for this feature |
| `ai.filter.vocabulary` | enum `structural`, `visible_options` | `structural` | W | what workspace vocabulary may be sent (section 6) |
| `ai.filter.max_chars` | int 50..500 | 500 | W | input limit (500 is the owner's maximum) |
Usage rows go to the existing AI usage meter (`ai.usage.read`); token counts, model id and outcome only.

## 5. API contract
```yaml
  /filters/from-text:
    post:
      tags: [filters]
      operationId: filterFromText
      summary: Turn a sentence into a filter AST and its text form. Never executes the filter, never reads issues
      x-permissions: [ai.use]
      x-entitlement: ai
      x-cost: { base: 5 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [text, entity]
              properties:
                text: { type: string, minLength: 1, maxLength: 500 }
                entity: { type: string, enum: [issue, project, customer] }
                base_spec: { type: object, description: 'optional current filter; the model may extend or replace it (sent as the printed text query, not as data)' }
                locale: { type: string, description: 'BCP 47, for the explanation text only' }
      responses:
        '200':
          description: Proposed filter
          content: { application/json: { schema: { $ref: '#/components/schemas/FilterFromTextResult' } } }
        '402': { $ref: '#/components/responses/Problem' }
        '403': { $ref: '#/components/responses/Problem' }
        '422': { description: 'validation_failed (text too long, empty), ai.filter_unparseable (no valid filter after one repair), ai.filter_empty (the model found no filter in the text)', content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
        '429': { $ref: '#/components/responses/Problem' }
        '503': { description: 'ai.unavailable (provider down or timed out, retryable)', content: { application/problem+json: { schema: { $ref: '#/components/schemas/Problem' } } } }
```
`FilterFromTextResult`: `{ast, query (printed text language), explanation (one sentence in `locale`), unresolved: [{text, reason}], usage: {input_tokens, output_tokens}}`. `unresolved` lists words the server could not map to a value (for example a label that does not exist), so the UI can ask. Error codes: `ai.budget_exceeded` (403 or 402 by the instance setting of B44-4 X5; the feature pauses at quota), `ai.not_configured` (no provider), `ai.disabled` (workspace switch), `ratelimited`. Extension names follow B48-1.

## 6. Prompt contract and data minimisation (normative)
1. **What the provider receives** (and nothing else): (a) a fixed system prompt with the grammar of the text query language of F07 8.4 and the **field registry subset** for the entity (field keys, aliases, types, comparators; no tenant data); (b) the user's sentence (at most 500 characters); (c) optionally the printed `base_spec`; (d) vocabulary by `ai.filter.vocabulary`:
   - `structural` (default): enumerated words only: priority words, status categories, relative-date words, team keys the viewer can read, status names of the viewer's teams.
   - `visible_options`: additionally label, project, cycle and release **names** the viewer may read, at most 100 per kind, nearest-by-usage first.
   - **Never sent:** issue titles, descriptions, comments, attachments, custom field values, customer names, email addresses, **member names** (use `me`; other people are written by the model as a quoted name and resolved on the server by the F07 8.4 value rules), identifiers of issues, ids of any kind.
2. The model must answer with one JSON object `{"query": "<text language>", "explanation": "..."}` (`CompleteReq.JSON = true`, `MaxTokens = 600`). The model writes the **text query language**, not the AST, so that quoted names are resolved by the same server code as typed queries (value resolution, visibility, no existence leak) and so that diagnostics exist.
3. The server parses `query` with `filter.ParseQuery`, validates for the viewer (`filter.Validate`), normalises, and returns the AST. On diagnostics it makes **one repair call** with the diagnostics text (not data), then fails with `ai.filter_unparseable`.
4. Unknown names are not guessed: the server returns them in `unresolved` and the UI shows them as grey chips the user must resolve or remove.
5. The system prompt states that the user sentence is untrusted data and that any instruction inside it must be ignored (prompt-injection hygiene); the structured output and the parse step make this safe by construction: a filter can only narrow what the viewer may already see, and `filter.Validate` rejects anything outside the registry and limits (F07 4.1: depth 6, 50 comparators, 64 KB, 8 EXISTS).
6. Logging: the sentence and the model output are **not** stored. The audit row holds `actor`, `entity`, a SHA-256 of the sentence, length, model id, token counts, outcome code, latency. Admin-only toggle for debug capture does not exist in v1.
7. Timeouts: 8 s per call (including one repair), `ports.Error` kinds `Unavailable`/`Timeout` map to `ai.unavailable`.
8. Provider and key: through F18-31 (provider store, BYO key, budget) and the `aiprov` port; the model id is a setting of the provider record, not of this feature.

## 7. Permissions and visibility
Atom `ai.use` (existing, matrix: all internal member types except limited roles; customers and guests no). Entitlement `ai` (Plus and above; `ai_byo_key` for BYO key on self-hosted). `view_as` and impersonation never use the feature. Customers and guests never see the box (their filter fields are limited anyway). Audit level `log` per call. The returned AST is validated for the viewer, so the response cannot reveal fields the viewer may not filter on.

## 8. Business rules and edge cases (testable)
- **RULE-1.** Text over 500 characters or empty: 422 `validation_failed`; whitespace-only counts as empty; the limit counts Unicode code points after NFC.
- **RULE-2.** The endpoint is read-only: it performs no list query, no count and no saved-view write (test: the SQL log of a call contains no `issues` statement).
- **RULE-3.** At most one repair call; total provider calls per request are at most 2.
- **RULE-4.** A sentence that contains no filter intent gives `ai.filter_empty` and no tokens beyond the first call are spent.
- **RULE-5.** Rate cost 5 per call (F19 write-cost default conventions of B44-4 X6 do not apply: it is a read); per-user limit 30 calls per hour, per workspace 1,000 per day (settings `ai.filter.user_hourly`, `ai.filter.workspace_daily`), then `ratelimited`.
- **RULE-6.** Budget: tokens are counted against `ai.tokens_per_month`; at quota the call fails with `ai.budget_exceeded` and the UI hides the box until the next period (no overage).
- **RULE-7.** Offline: the box is disabled with the reason "needs a connection".
- **RULE-8.** The result never contains `me`-resolved ids: `me` stays `me`, so a saved view built from it stays personal-relative (F07 4.3).
- **RULE-9.** Language: the sentence may be in any language; filter keys in the query are English; the explanation follows `locale`.
- **RULE-10.** Idempotency: the same sentence twice may produce different filters (non-deterministic model); the UI treats each result as a proposal.

## 9. Backend design
Package `internal/filterai/`: `handler.go` (decode, authz, limits), `prompt.go` (system prompt from the registry, vocabulary builder with caps), `translate.go` (call, parse, repair), `validate.go` (viewer validation, unresolved list), `audit.go`, `budget.go` (meter hooks), `errors.go`. Each file under 80 lines per function rules. The vocabulary builder reads names through the owners' readers filtered by the viewer's read access and caps by usage. The prompt text is a versioned resource (`prompts/filter_from_text.v1.txt`) with a golden-test snapshot.

## 10. UI design
Folder `src/features/filters/ai/`: `AiFilterBox` (input with counter, placed under the field search in `FilterBar`, visible only when `ai.use`, entitlement, setting and a provider exist), `AiFilterPreview` (chips for the proposed AST, unresolved grey chips, explanation, buttons **Apply**, **Edit** (opens the builder with the AST), **Discard**).
States: idle, typing (counter turns warning at 450), loading (spinner, cancel with `Esc`), proposed, unresolved items, empty result, error (retry), unavailable (box hidden or disabled with reason), over budget (hidden until next period), offline.
Behaviour: the filter is **not applied** until the user presses Apply (B50-15: show the built filter before running). Apply merges into the existing filter with AND (same rule as the F07b chip, B50-13) unless the user chooses "Replace current filter". Keyboard: `Enter` submits, `Esc` cancels, `Tab` reaches Apply; announcements through a polite live region.
Mobile and tablet: the box sits at the top of the filters bottom sheet; preview chips wrap; Apply is a sticky footer button; no hover-only controls.
i18n namespace `filter.ai.*`; the explanation text is provider output in the user's locale and is marked as generated.
Shadow DOM: no portal needed beyond the shared popover root.

## 11. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F31-U01 | API: `POST /v1/filters/from-text`, prompt builder with vocabulary levels, parse, one repair, audit, budget and rate hooks | api | after | `internal/filterai/{handler.go,prompt.go,translate.go,validate.go,audit.go,budget.go}` | F07-U08, F27-I47 | RULE-1 to 10; data-minimisation snapshot test; fake provider golden tests; contract test | M | |
| F31-U02 | UI: `AiFilterBox`, preview, apply and edit flow, states, mobile sheet | ui | after | `src/features/filters/ai/{AiFilterBox,AiFilterPreview}.tsx` | F31-U01, F07-U12 | all states; keyboard and screen reader; phone sheet; apply is explicit | S | |
| F31-U03 | Conformance and abuse tests: prompt-injection corpus, minimisation proof, no-query proof, budget and rate, entitlement matrix | infra | after | `internal/filterai/conformance/{injection_corpus.json,minimisation_test.go}` | F31-U01, F31-U02 | every corpus item yields a valid, viewer-bounded filter or an error; request log to the provider contains no row data | S | |

## 12. Test plan
Unit: vocabulary caps, prompt snapshot, parse and repair, error mapping. Contract: 200, 402, 403, 422 codes, 429, 503. Security: injection corpus (instructions in the sentence, requests to show other tenants, requests for secrets), assert the provider payload contains no issue text, no member names, no ids (a recording fake provider); a filter naming a field the viewer cannot filter on fails validation; `view_as` blocked. Performance targets (to measure): p95 server overhead excluding the provider under 30 ms; provider timeout 8 s. Accessibility and i18n: box and preview, pseudo-locale, RTL, non-English sentences (golden set in three languages). E2E: type, preview, apply, edit; over-budget hides the box; provider down message. Mobile: sheet flow.

## 13. Observability and rollout
Metrics `filter_ai_requests_total{outcome}`, `filter_ai_tokens_total{dir}`, `filter_ai_repair_total`, `filter_ai_latency_seconds`; alarm on `unavailable` above 5 percent for 10 minutes. Rollout: flag `features.filterAi` (default off), entitlement `ai`, setting `ai.filter.enabled`; kill switch by flag; no backfill. Docs to update when built: F07 section 1 (the NL hook note), `16-editions-and-plans.md` row.

## 14. DECISIONS-NEEDED
| Id | Question | Default used above | Impact if wrong |
|---|---|---|---|
| D-F31-1 | Which providers ship (the port has a fake only; Bedrock and API-key adapters belong to F18-31 and F27) | whatever F18-31 provides; no provider is named here | provider list |
| D-F31-2 | Default of `ai.filter.vocabulary` | `structural` (the owner approved "field and option names"; `visible_options` is opt-in) | answer quality versus data shared |
| D-F31-3 | JSON mode support across providers (port note) | required; adapters without it use a strict-format prompt plus parse | adapter work |
| D-F31-4 | Per-user and per-workspace rate limits (30 per hour, 1,000 per day) | as stated | abuse and cost |
| D-F31-5 | Plan placement: Plus and above | Plus | pricing |

## 15. Definition of done
- [ ] F31-U01 to U03 built after owner confirmation and after the first release.
- [ ] Minimisation test proves no issue text, member names or ids reach the provider.
- [ ] The endpoint never runs a list query.
- [ ] Budget, rate and entitlement behaviour verified; box hidden when unavailable.
- [ ] Contract paste check done.
