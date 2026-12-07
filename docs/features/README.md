# Feature docs index

Note (Stage 1 review): the tables below are the original Nov 16 stream plan (file names such as `B1-issues-core.md` and `J5-import.md` were never created). The current feature docs are the numbered files in this folder: F00 to F30, S1, `_CONVENTIONS-v2.md` and `DECISIONS-ANSWERED.md`; the build plan is `../18-parallel-build-plan.md`. The service-desk set is F13 (knowledge base), F14 (customers), F15 (SLA and calendars) and F16 (support desk and email); time tracking is specified in F05 (slice b); import, sync and export in F21.

ITSM boundary (Owner-approved, Dec 4 2026): F14, F15 and F16 specify the external customer service desk only. Internal workplace and IT requests (the Linear Asks equivalent) are a distinct, owner-approved parity concept that F09 (triage and responsibility), F16 and F20 (intake) partly specify; the rest is Missing specification. Separate native ITSM modules are an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026). See `../00-vision.md`.

Rule (see `../05-parallel-work.md`): **no code starts until the feature doc is `reviewed`.** Each doc follows `_TEMPLATE.md`. One AI session writes one doc (or one stream), then a human reviews.

## Phase 0 docs (write first, in this order; later docs depend on them)
| # | Doc | File | Notes |
|---|---|---|---|
| 0.1 | API conventions (IDs, pagination, filters, sort, errors, idempotency, versioning, rate limits, realtime) | `../12-api-conventions.md` | Needed by every feature doc |
| 0.2 | Tenancy, auth, permissions | `A1-A3-tenancy-auth.md` | Uses ADR-006 |
| 0.3 | UI shell, embedding, routing, keymap, theming | `L1-ui-shell.md` | Uses ADR-003, ADR-006, `08-keyboard-shortcuts.md` |

## Phase 1 feature docs (parallel after 0.1-0.3 are reviewed)
| Stream | Feature IDs | File | Depends on |
|---|---|---|---|
| S1 | B1, B2, B3, B7 Issues core | `B1-issues-core.md` | 0.1, 0.2 |
| S2 | C1, C3, C10 Statuses, gates, rule runs | `C1-C3-workflow-gates.md` | S1 draft |
| S3 | D1 Custom fields | `D1-custom-fields.md` | S1 draft |
| S4 | E1 Projects | `E1-projects.md` | 0.2 |
| S5 | B5, H1 Comments, inbox, realtime | `B5-H1-comments-inbox-realtime.md` | S1 draft |
| S6 | F1, F2, F5, F9, F10 Lists, boards, search, command menu | `F-views-search.md` | S1 draft |
| S7 | J5, J8 Import Linear and Jira | `J5-import.md` | S1, S2, S3 drafts |
| S8 | J1, J2, A2 API keys, webhooks | `J1-J2-api-webhooks.md` | 0.1 |
| U1 | L1 shell | `L1-ui-shell.md` | 0.3 |
| U2 | F1/F2 UI | `UI-F1-F2-list-board.md` | S6 |
| U3 | B1/B5 UI | `UI-B1-B5-issue-detail.md` | S1, S5 |
| U4 | C1/C3/D1 admin UI | `UI-C-D-admin.md` | S2, S3 |

## Review checklist (human)
- Does the doc match `11-data-model.md` (or propose a precise change to it)?
- API fragment valid OpenAPI and follows `12-api-conventions.md`?
- Gates/permissions/tenancy addressed? Events and webhooks listed?
- Can two sessions build the backend and UI from this doc alone, with no questions?

## Session prompt (copy for each parallel doc session)
> Read `draqen/docs/00-vision.md`, `02-feature-catalog.md`, `03-architecture.md`, `11-data-model.md`, `12-api-conventions.md`, the ADRs, and `features/_TEMPLATE.md`. Write `features/<file>` for feature IDs <IDs>. Do not edit other docs; if the data model or conventions need a change, list it under "Open questions" with an exact proposal. Make the OpenAPI fragment complete enough to generate server stubs and a mock client.

> Update: issue types, terminology and blueprints (B22, B24, A13) belong to stream S1/S2 and must be designed before B1 is final.

## Addenda and new documents of Dec 7 2026 (batch 50; docs only, units are proposals)
`F05b-time-capture-l2.md`, `F07b-view-facets-panel.md`, `F07c-filter-keys-and-quick-filters.md`, `F08b-display-options-additions.md`, `F08c-insights-additions.md`, `F09b-internal-requests.md` (addenda in the style of `F06b`), and the new numbered documents `F31-ai-filter.md`, `F32-timesheets-l3.md`, `F33-cost-billing-l4.md`, `F34-resource-planning-l5.md`. The last numbered document is now F34. The work-unit tool skips these files until the owner confirms the counts (`PROPOSAL_DOC_FILES` in `tools/work-units/build.py`).
