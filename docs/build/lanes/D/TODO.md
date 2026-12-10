# TODO, Lane D: planning, docs, KB, customers

Scope: F10 projects, roadmap (64), F12 documents, collab editing (51.5), F13 knowledge base (36.5), F14 customers (60.5).
Remaining: ~213 session-days (Dec 9 2026 snapshot). Migration hours 12 to 15.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Open
- **Dec 11 handover (Alan):** (a) F10-92 follow-up for A7 as a new expand migration: open as api #171 (as of 2026-12-10 18:39 UTC); review and land it, then the remaining #165 points. (b) F14-44 base migrations (claim, one heavy agent, independent review). (c) F12 and F14 units; F10-U-F10-02 paste (needs the most remapping). (d) Sweep for `x-permissions-mode` (A3), your fragments: `kb.yaml` (9 first-atom operations), `docs.yaml` (7), `customers.yaml` (6). (e) `docs.collab` is now a catalogue key (A5, api #168): switch `createCollabTicket` from the `documents` entitlement plus comment to `docs.collab`. (f) Still open (board section b): docs entitlement gating versus RULE-10, `JobRef` without `import_job_id`, KB public-origin conventions (`kb_public` entitlement, absolute `{path}`), no mocks or handlers for F13.
- **Sync 7:** (a) F13: mocks and handlers do not exist; decide the KB public-origin conventions (`kb_public` entitlement, absolute `{path}`). (b) F12: add `docs.collab` to the catalogue or drop it; decide the entitlement gating versus RULE-10. (c) F14: reconcile `JobRef` with `import_job_id`. (d) F10-92 (base migrations) in progress: it grants to `draqen_rollup` and does not create it.
(none yet)
