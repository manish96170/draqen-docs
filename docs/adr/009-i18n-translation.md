# ADR-009: Languages and translation with a protected glossary

Status: **Proposed**

**Stage 1 review note (Dec 4 2026):** the status word is unchanged. Owner-approved elsewhere: the launch language list (batch 8, D-i18n-2) and the translation controls (batch 7, D-F24-5); F24 lists this ADR among the documents to update from Proposed to Accepted. No batch accepts the ADR as a whole (register: ADR-009).

## Three separate things
1. **UI language** (menus, buttons): standard i18n catalogs (ICU message format), one JSON per language, bundled and lazy-loaded inside the Shadow DOM module. Languages come from `languages`; admins can override any string and rename concepts per language (`ui_string_overrides`), e.g. "Issue" -> "Ticket".
2. **Field labels and help text** per workspace/team/language (`field_configs.label_override`), plus status/label/priority names that admins can localise.
3. **Content translation** (title, description, acceptance criteria, resolution notes, comments written by people): on demand, never destructive.

## Content translation design
- Original text is **never changed**. Viewer sees a "Translate" toggle (or auto mode in `user_prefs`). Result is shown inline with "Translated from Spanish, show original".
- Provider is pluggable (`Translator` interface):
  | Provider | Notes |
  |---|---|
  | LibreTranslate (open source, self-host) | Free, runs on-prem, lower quality; no native glossary |
  | Google Cloud Translation | Good quality, glossaries supported, paid beyond a monthly free allowance (verify) |
  | AWS Translate | Custom terminology supported, free tier for first months (verify) |
  | DeepL | High quality, glossaries supported, limited free API tier (verify) |
  | LLM (Bedrock) | Best at context and glossary instructions; costs tokens |
  Choice per workspace; fallback chain; monthly character budget with hard cap (`translation_usage`).
- **Your word-meaning problem is solved by our own glossary layer, independent of provider** (so it works with every provider, including free ones):
  1. Before translating, find glossary terms in the text (whole-word / case rules, longest match first, per language pair).
  2. Replace each match with an opaque placeholder token that translators leave alone, e.g. `<x id="7"/>` (XML mode) or `⟦7⟧` (plain mode); mark with `translate="no"` where the API supports it.
  3. Translate.
  4. Replace placeholders with: the original term (mode `keep`), or the glossary's text for the target language (mode `replace`). If no entry exists for that target language, fall back to `keep`.
  5. Validate that every placeholder came back exactly once; if not, retry once without that term and flag "glossary not applied".
  Providers that have native glossaries can additionally receive the same entries (better grammar around the term), but the placeholder method is the guaranteed baseline.
- Whole sentence overrides: an entry can be a phrase or sentence; "replace" substitutes the complete string (useful for fixed legal text or product names).
- Glossary scope: workspace, team, or customer (customer glossary wins over team over workspace). Versioned; changing it invalidates cached translations.
- **Rich text:** translate only text nodes of the JSON. Send nodes in batches with positional markers so structure, mentions, code blocks, links and issue keys are untouched. Code blocks, mentions, URLs, issue keys (`DQ-123`) are never sent.
- **Caching:** `translation_cache` keyed by (text hash, source, target, glossary version, provider). Same text translated once per workspace.
- Language detection: provider-supplied, else local library; stored as `source_lang`.
- Privacy: workspace setting to disable external providers (for on-prem/regulated customers); text sent to third parties is documented in the admin panel.
- Search: original text is indexed; optional later: store translation in tsvector for the user's language.
- Staff replying to customers: composer can "translate my reply to customer's language" preview before sending; the sent comment stores both original and translation.

## Limitations (documented, not hidden)
Placeholder tokens cannot adapt grammar (gender, plural, case) around a forced term; very short or ambiguous strings may still translate poorly. Admins can see which glossary entries were applied.
