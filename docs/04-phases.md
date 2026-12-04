# Phases (rewritten Nov 16 after discovery rounds 1-13)

> **Launch policy (decided Nov 16): Draqen launches only when everything planned is finished.** "Phases" below are **build waves for parallel AI sessions and integration checkpoints**, not separate releases. Anything marked Phase 2+ is still in the launch scope. See `18-parallel-build-plan.md` for the session plan. Draft-and-publish, audit, translation, offline etc. are built before launch, in later waves.

Estimates assume 3-5 parallel AI sessions plus human review. Docs-before-code rule applies to every phase.

## Phase 0 - Foundations (2 weeks)
Repos, CI, lint, docker compose (Postgres, MinIO), CDK skeleton (dev/staging/prod), OpenAPI contract + codegen, migration tooling, tenancy/RLS skeleton, Firebase JWT verification, `<draqen-app>` shell (mount, theme tokens, keymap, router, i18n, perf budget in CI), entitlements skeleton, settings inheritance (X1), blueprint engine.

## Phase 1 - Dev + support MVP (10-14 weeks)
- Platform: A1-A3, A10 roles/permissions, A11 external users, A12 security policy, A13 blueprints, A14 auth realms, B24 terminology, X1, P1 entitlements, P2 instance admin.
- Issues: B1-B3, B5, B7, B19-B23, B25, B26, issue types, components, multi-assignee, templates, undo, subscribers, archive/delete.
- Workflow: C1, C2, C3, C16-C18, status categories, role restricted transitions, field configs D4, required rules, comment visibility.
- Fields: D1, D5, D6.
- Planning: E1 projects + milestones, E13 estimates, E12 time tracking (basic).
- Views: F1 list/table (group, sub-group, columns, nested), F2 board + swimlanes, F5 search, F9 command menu, F10 shortcuts, F12 filter AST + query language v1, saved views.
- Service desk: G1 customers, G3 intake via API/form, G4 SLA with pause + escalations, G9 canned responses, G12 customer visibility, customer shell layout, G8 email channel (two-way).
- Notifications: H1 inbox, H2 email, H7 pluggable sender, H4 preferences, realtime (targeted).
- Integrations: J1 REST API (Linear-style conventions) + OpenAPI, J2 webhooks, J5 importers (Linear/Jira/CSV via admin wizard + CLI), J9 GitLab/GitHub/Bitbucket links and status mapping.
- Rules: C5/C6 triggers and actions (form builder), incoming webhook trigger, run history.
- Reporting: dashboards (built-in + widgets), CSV export.
- UI: L1 embed, L3 palette, L4 theming + branding, responsive + density, i18n (O1).
Outcome: our team can leave Linear for new work; support can run tickets with SLAs.
Checkpoint at end: compare against a self-hosted Plane lab; decide continue/pivot.

## Phase 2 - Parity and depth (3-4 months)
Cycles with auto-create/rollover/burndown/capacity (E3, E15), releases (E6, E14), roadmap (E4), documents (M1), project updates (E8), timeline/graph layouts, Slack/Teams/web push, audit log + retention + export, config draft/publish + config-as-code (P3), offline cache + queued writes (Q1), two-way/one-way sync connectors with Linear/Jira (J10), translation + glossary (O2, O3), BI access, scheduled reports, share links, GitHub Issues importer, knowledge base (G11) and CSAT (G10), business-hour calendars (G7).

## Phase 3 - Enterprise
SAML/SCIM, fine-grained permission schemes, cross-company workspace mode (A15), bridge/on-prem link (A8), advanced insights, approvals (C9), workflows per type (C15), virus scanning, HA profile hardening, SOC2 prep.

## GA tier additions (batch 27, Nov 24 2026)
Initiatives (counted, off by default; owner decision; multiple parents up to five levels since Dec 2 2026), category-based project statuses, issue and project template managers, Admin Notifications and Billing UI specs (Stage 1 review: `ui/admin-notifications.md` and `ui/admin-billing.md` do not exist; Missing specification). Proposals awaiting owner and tagged `after`: Pulse, release pipelines, team permission defaults. Deferred by owner decision: cross-company mode, operator tier, access reviews, role scopes `issue_type` and `label`.

## Customer service desk, time tracking, documents and knowledge base (owner-confirmed long-term capabilities)
These are confirmed long-term capabilities (owner-approved; owner brief of Stage 1, Dec 4 2026) and keep the deferrals above; nothing here moves into the first release. Where they sit: time tracking (E12, F05 slice b) basic in Phase 1; customers, intake, SLA with pause and escalation, canned responses, two-way email and customer visibility (F14, F15 core, F16) in Phase 1; business-hours calendars (G7), CSAT (G10), documents (M1, F12) and knowledge base (G11, F13) in Phase 2. The public KB site and customer-portal pages are deferred from the embedded first release (ANS N20). The catalogue ranks (`02-feature-catalog.md`: G4, G7, G8, G9, G10, G11 as P2/P3) are the original parity ranking; the waves in this file govern scheduling. Timers, timesheets, approvals, billing rates and time budgets, and ITSM practices (incident, problem, change, CMDB or asset management, service catalogue) are Missing specification and are not scheduled in any phase.

## Phase 4 - AI & agents
Triage suggestions, duplicate detection (vectors), NL search, reply drafts, Loops with restricted actors and budgets, Bedrock/BYO key providers.

## Not scheduled
Calendar layout, test-case management, UAT approvals, formula/cascading fields, SMS, user erasure, legal hold, anonymous web forms.

Note (Stage 1 review): the line above is the original plan text. The retention and audit feature (F22, `features/F22-audit-retention-security-levels.md`) and ANS B19 DEC-3 specify erasure targets and a legal-hold skip flag (the legal-hold UI is not in the launch scope of F22). So "user erasure" and "legal hold" are partially specified, not unscheduled. Which of them are scheduled is not decided here (see `review/stage1/REVIEW-FIXES.md`, C-007 and Q-08).
