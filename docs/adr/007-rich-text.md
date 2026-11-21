# ADR-007: Rich text storage

Status: **Accepted (JSON canonical)**, converters Proposed

## Decision
Editor document **JSON** (ProseMirror schema, via TipTap, MIT core) is the source of truth for description, acceptance criteria, resolution notes and comments.

## Derived forms
| Form | Stored? | Used for |
|---|---|---|
| `*_text` plain text | Yes, written with the JSON in the same transaction (by the Go server, from JSON) | Full-text search, embeddings, notification previews, translation input |
| Markdown | No. Generated on demand (`?format=markdown`), optionally cached in `rich_text_cache(hash, format)` | API clients, MCP/AI agents, exports |
| HTML | No. Rendered client-side; sanitised server-side for email | Email notifications |

## Why this is less work than it sounds
- Plain text from JSON: a small tree walk (about 100 lines of Go).
- JSON -> Markdown: a serializer for a **fixed, small schema** (paragraph, heading, lists, checklist, code, quote, link, mention, image, table). We own the schema, so we do not need a general converter. About 300-500 lines plus golden tests.
- Markdown -> JSON is only needed for import (Linear/Jira export Markdown/wiki). Do this in the import tool (Node script/worker using TipTap's own parser) instead of Go, reusing the existing `*-import.mjs` approach.
- Phase 1 can ship with plain-text + JSON only; Markdown output lands with API/MCP work (J1/J4).

## Schema rules
- Versioned: `{ "schema": 1, "doc": {...} }` so we can migrate documents.
- Allowed nodes/marks are whitelisted server-side; unknown nodes rejected (security: no script, no raw HTML).
- Mentions and issue links are nodes with ids, not text, so renames keep working and notifications are exact.
- Images/files are `file_id` references, not URLs.
- Collaborative editing (Yjs) is **in scope for Documents only** (see `ui/knowledge-docs.md`, needs a spike); issue descriptions and comments stay last-write-wins with `version` check and description history (B16).

## Alternatives
- Markdown canonical: simpler API/import, but lossy for mentions, checklists, tables, comments anchors, and harder structured translation.
- HTML canonical: sanitisation risk.

## Amendment (Spike patch (Nov 19), S3 H4 and S5 lazy chunk table)
- **Measured editor bundle:** the v1 set (ProseMirror + TipTap core + StarterKit + Mention/Image/Task/CharacterCount + suggestion + Floating UI glue) is **143.4 KB gz without React** (209.4 KB gz chunk, 66 KB React baseline), above the old 130 KB target; tables add 14.3 KB, Yjs/collab 34.1 KB, lowlight (6 languages) 16.3 KB (all lazy). S5 measured 149.6 KB gz for the full StarterKit plus Mention/Placeholder.
- **Decision:** the `editor` lazy chunk budget is **140-160 KB gz** (waiver: it is never in the first load, view mode renders from JSON with a 3 KB renderer); the 130 KB target is dropped. Reduction options kept for later: drop unused StarterKit nodes and marks (hand-picked extension set), keep tables lazy (done), share Floating UI with the kit (its 4.8 KB is the kit's already).
- **Editor decisions (S3):** open shadow root only; `injectCSS: false` with our own stylesheet; popovers in the layer root; iframe only as the untrusted-host fallback; see ADR-003 amendment and design-system 5.26.
- Yjs collaboration (+34 KB gz) stays Documents-only and lazy.

## Amendment (Modern web guidance audit, Nov 19): sanitisation
- **Never render stored HTML.** Rich text is stored and exchanged as JSON; the client renders it with our own renderer (view mode, 3 KB) and the server produces HTML only for emails and notifications (`ToEmailHTML`).
- **Server**: JSON to HTML for emails is sanitised on the server with the same allow-list as the schema (no raw HTML, no scripts or event handlers, `javascript:` and `data:` URLs rejected, `rel="noopener noreferrer"` on links, images only as `file_id` resolved URLs); golden and XSS tests in F05-U02.
- **Client**: every HTML string that must be inserted (markdown from providers, Mermaid SVG, diff content, server HTML) goes through the single `platform/sanitize` module (F26-U42): native Sanitizer API `setHTML` where available (progressive enhancement), otherwise DOMPurify with an identical allow-list; no other `dangerouslySetInnerHTML` is allowed (lint).
- Trusted Types report-only for the embed, policy name `draqen-sanitize`.
- The Sanitizer API is Limited availability (not Safari), so DOMPurify is the primary implementation until it is Baseline.
