# Working in parallel with many AI sessions

## Rules
1. **Contract first.** A feature starts by editing `contract/openapi.yaml`. API and UI sessions then work independently against it; UI uses a mock server generated from the contract.
2. **One module = one owner at a time.** Backend modules live in `draqen-api/src/modules/<name>/` (handlers, service, sqlc queries, tests). Sessions must not edit other modules' internals; cross-module calls go through the module's `index.ts`.
3. **One feature ID per branch/session**, named `feat/<ID>-<slug>` (e.g. `feat/B1-issue-crud`). Commit messages cite the ID.
4. **Migrations:** timestamp-named, additive, one per PR; no editing merged migrations.
5. **Docs per feature:** each feature gets `docs/features/<ID>.md` (goal, API, data model, edge cases, test plan) written *before* code. A session can only start when its doc exists.
6. **Definition of done:** tests, openapi.yaml updated, doc updated, no lint errors, works in docker compose.

## Suggested parallel streams (after Phase 0)
| Stream | Features | Depends on |
|---|---|---|
| S1 Core issues API | B1, B2, B3, B7 | contract, tenancy |
| S2 Workflow engine | C1, C3 (rules as data) | S1 schema |
| S3 Custom fields | D1 | S1 schema |
| S4 Projects | E1 | tenancy |
| S5 Comments/inbox/realtime | B5, H1 | S1 |
| S6 Search/filter | F5, query builder | S1 |
| S7 Import (Linear/Jira) | J5 (reuse existing scripts in repo root) | contract |
| S8 Webhooks/API keys | J1, J2, A2 | tenancy |
| U1 UI shell & embedding | L1 | contract |
| U2 Issue list/board | F1, F2 | mock server |
| U3 Issue detail/editor | B1, B5 UI | mock server |
| U4 Admin: workflow/fields | C1, C3, D1 UI | mock server |

## Next docs to write (one per session)
`docs/03-architecture.md` (modules, tenancy, realtime, jobs), data model draft, contract conventions, then `docs/features/<ID>.md` for each Phase 1 feature.
