# Decisions, Lane D: planning, docs, KB, customers

Scope: F10 projects, roadmap (64), F12 documents, collab editing (51.5), F13 knowledge base (36.5), F14 customers (60.5).
Remaining: ~213 session-days (Dec 9 2026 snapshot). Migration hours 12 to 15.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- OWNER (api #164, F12): docs entitlement gating (`listDocuments` gated by the source, other writes ungated) versus RULE-10; catalogue key `docs.collab` (RULE-41, plan Enterprise or add-on `docs_collab`).
- OWNER (api #161, F14): identity `JobRef` lacks `import_job_id`; make the import start response keep it (extend `JobRef` or a local schema) or confirm it equals `job_id`.
- OWNER (api #157, F13): `x-audit` classes for publish, unpublish, archive, delete and public-site changes; `x-write-envelope` for `KbArticleWrite`; rich text limits; public `{path}` slashes; `kb_public` as an operation entitlement.

(none yet)
