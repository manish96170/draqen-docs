# <ID> <Feature name>

Status: draft | reviewed | building | done
Phase: 1 | 2 | 3 | 4     Priority: P0-P3     Stream: S1..S8 / U1..U4
Depends on: <feature IDs>     Blocks: <feature IDs>

## 1. Goal and user stories
Who needs this and why (3-6 bullets, "As a ... I want ... so that ...").

## 2. Scope
In scope / explicitly out of scope.

## 3. Data model
Tables and columns used or added (reference `11-data-model.md` sections; list migrations needed).

## 4. API contract
Endpoints (method, path, request, response, errors, permissions, pagination/filter params), events emitted, webhooks affected. Paste the OpenAPI fragment.

## 5. Business rules and edge cases
Validation, limits, concurrency, idempotency, soft delete, tenancy, gates/rules interaction.

## 6. UI
Screens, states (empty, loading, error), keyboard shortcuts (from `08-keyboard-shortcuts.md`), Shadow DOM concerns (portals, focus), accessibility.

## 7. Security and permissions
Roles allowed per action, audit entries, abuse limits.

## 8. Performance targets
Expected volumes, p95 latency, indexes.

## 9. Test plan
Unit, API contract tests, UI tests, migration test, load test if relevant.

## 10. Rollout
Feature flag, data backfill, metrics to watch.

## 11. Open questions
