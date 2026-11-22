# Vision

## Why
- Linear/Jira cost per seat and cannot be customised deeply (e.g. Linear has no required-field gates on status transitions).
- We already build custom dashboards and issue creation on top of Linear via commerce-api.
- Owning the tool gives us workflow rules, customer management and AI features on our own data.

## Goals
1. Replace Linear for our own team (import from Linear and Jira, no data loss).
2. Embed in our dashboard as a lazy-loaded module with zero cost to the main bundle and service worker.
3. Be deployable as a cloud stack (per environment) and fully on-prem.
4. Later: multi-tenant SaaS, plus a "bridge" that connects an on-prem install to a cloud workspace.
5. AI-ready: embeddings, semantic search, duplicate detection, triage.

## Non-goals (for now)
- Time tracking/billing, wiki/docs product, full ITSM service desk (tracked as P3 in the catalog).
- Mobile native apps.

Note (Nov 22): the UI specs in `ui/` and the feature docs cover worklogs, a knowledge base, documents and a service desk, which the first non-goal above names. The owner has not said which text governs; the conflict is flagged for the owner and is not decided here.

## Principles
- Contract first: OpenAPI + generated types are the seam between api and ui, so both build in parallel.
- Workflow rules are data, not code (declarative transition rules, required fields).
- Every feature is behind a tenant-scoped permission check from day one.
- Fast UI: optimistic updates, local cache, keyboard first.
- Everything runs locally with `docker compose up` (no AWS needed to develop).
