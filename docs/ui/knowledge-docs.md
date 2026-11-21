# UI: Knowledge base and Documents (draft v0.1)

Status: draft from Nov 16 answers. Related: ADR-007, ADR-009, ADR-008, catalog G11, M1.

## 1. Knowledge base (KB)
| Feature (decided) | Behaviour |
|---|---|
| Authoring | Articles in the shared rich-text editor, categories/sections, slug, tags, draft -> review -> published, versions with restore, scheduled publish, owner and review-due date |
| Audiences | **Public** (anyone, outside login), **Customers** (logged in, optionally per customer org/tier), **Internal** (agents only); per-article and per-category audience |
| Customer search | Search box in the customer layout (Knowledge base item) and public site; FTS with language awareness; popular and recent articles |
| Deflection | While a customer types a new ticket title/description, suggest top articles; "this solved it" ends flow and counts as deflected (metric) |
| Internal articles | Agent-only runbooks/answers with the same editor, searchable from the agent composer |
| Translations | Article per language linked in a translation group; fallback language; machine translate draft via ADR-009 glossary then human review; language switcher |
| Feedback | Helpful/not helpful with optional comment, view counts, "no result" search log for gap analysis |
| Insert in reply | Agent composer picks an article: inserts link or content snippet |
| Public site | Server-delivered (static/ISR-like) pages from a separate edge-cached origin (CloudFront + S3 pre-render + API), custom domain per workspace, SEO metadata, sitemap, no login, rate limited; honours branding (see admin-workspace) |
Data: `kb_articles`, `kb_article_versions`, `kb_categories`, `kb_feedback`, `kb_search_log`; audience enforced by predicate like issue visibility.

## 2. Documents (project/team docs)
| Feature (decided) | Behaviour |
|---|---|
| Docs per project/team | Documents attach to a team, project (or workspace), appear in project Documents tab and a Docs section in the sidebar tree |
| Comments | Comments and inline comments on docs |
| History | Version history with diff and restore |
| Linking | `@mentions`, `#DQ-123` issue links with live status chips, embeds of views/dashboards (read-only) |
| Tree | Nested pages/folders, drag to reorder/move, breadcrumbs |
| Templates | Doc templates (meeting notes, spec, runbook, cycle review) |
| **Editing: single-editor lock mode (DEFAULT)** | One person edits at a time: soft lock with heartbeat, visible banner "Maria is editing since 14:02", **Request edit access** with a timeout and **Take over**, automatic draft saving (local and server), version-checked saves and a **merge dialog** when two people changed the same text; comments, history and mentions stay concurrent (F12 section 12) |
| **Collaborative editing (OPTIONAL, off by default)** | Real-time multi-user editing with presence cursors (CRDT, Yjs-compatible). Available only when the deployment has it (`features.collab`), the workspace has the entitlement `docs.collab` (Enterprise, or a paid add-on enabled by the instance superadmin) **and** a workspace admin switched `docs.collab.enabled` on. Default 10 editors per document (admin 2-20, instance cap 25); more people join read-only. Switching modes is safe: the app hands over per document without losing edits |
**Collaboration architecture (optional layer):** real-time editing needs a long-lived connection and server-side document state, which does not fit pure Lambda request/response. Proposal: API Gateway WebSocket API + a small Go `collab` Lambda that stores Yjs updates in Postgres (`doc_updates`, periodic compaction to snapshot) and fans out through a connection table (DynamoDB or Postgres) -- workable for small rooms; fallback for container/on-prem mode: a `cmd/collab` websocket server. This **supersedes ADR-007's "no collaborative editing"** for Documents only; issue descriptions stay last-write-wins with version check. Editor schema must stay ProseMirror/TipTap with Yjs binding. The Wave 0 spike S2 passed locally (F12 10.7; real-AWS confirmation pending). Because the WebSocket API and the `collab` Lambda are deployed only with CDK context `features.collab` (default `off`), a default deployment has no collab infrastructure at all and the editor never opens a socket; the realtime push transport is a separate flag (`features.push`) and does not depend on it.

## 3. Permissions and plans
`kb.read/author/publish`, `doc.read/edit/comment/lock`; KB public site and translations from Plus; documents and the single-editor lock mode from Pro; **live collaborative editing only with entitlement `docs.collab` (Enterprise, or paid add-on `docs_collab` per workspace)**, default off, cost controlled by the editor cap (default 10, admin 2-20, superadmin up to the instance cap 25 and beyond only with a re-test warning).

## 4. API
`/v1/kb/articles|categories|search|feedback`, public read API `GET /public/v1/kb/...` (cached), `/v1/documents`, `/v1/documents/{id}/versions`, `/v1/documents/{id}/comments`, lock mode `/v1/documents/{id}/edit-lock[/requests]`, `/draft`, `/merge-preview`, `/v1/docs/mode-switch`; optional WebSocket `wss://.../collab/{docId}` (only when collab infrastructure exists).

## 5. Open questions
1. KB "Public site" hosting: same stack (CloudFront + S3 pre-render triggered on publish) acceptable? (proposal yes)
2. **Answered Nov 19:** default 10 concurrent editors per document, workspace admin may set 2-20, only the instance superadmin above 20, hard instance cap 25 (the tested limit); viewers beyond the cap are read-only; idle-room timeout 5 min (proposal kept). Live co-editing is off by default and needs the entitlement or add-on.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Team, Member, Label |
| On demand / RTK Query | Document and KbArticle on demand via RTK Query with channel invalidation; collaborative editing via F12 (separate transport) |
| Mutations | article and document saves with `expected_version` (autosave to the mutation queue) |
| Server fallback | server only |
