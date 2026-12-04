# Vision

## Why
- Linear/Jira cost per seat and cannot be customised deeply (e.g. Linear has no required-field gates on status transitions).
- We already build custom dashboards and issue creation on top of Linear via commerce-api.
- Owning the tool gives us workflow rules, customer management and AI features on our own data.

## Goals
1. Replace Linear for our own team (import from Linear and Jira, no data loss). `features/F21-import-sync-export.md` lists what is imported and what is counted as `skipped_unsupported`; a complete loss-reporting specification is Missing specification (`review/stage1/REVIEW-FIXES.md`, C-005).
2. Embed in our dashboard as a lazy-loaded module with zero cost to the main bundle and service worker.
3. Be deployable as a cloud stack (per environment) and fully on-prem.
4. Later: multi-tenant SaaS, plus a "bridge" that connects an on-prem install to a cloud workspace.
5. AI-ready: embeddings, semantic search, duplicate detection, triage.

## Long-term capabilities (owner-approved; each keeps its release deferral)
The owner confirmed these as long-term capabilities of Draqen (owner brief of Stage 1, Dec 4 2026; no numbered batch of `features/DECISIONS-ANSWERED.md` records it yet). They replace the earlier non-goal line "Time tracking/billing, wiki/docs product, full ITSM service desk" (superseded). None of them is cancelled; each stays where the plan already puts it.
- **Worklogs and time tracking** (E12; F05 slice b; entitlement `time_tracking`). Specified: estimates, remaining, worklogs, a billable flag per worklog, customer-visible worklogs. Planned as the basic slice in the build waves of `04-phases.md` Phase 1. Timers, timesheets, approvals, billing rates, invoicing and time budgets are **Missing specification** (no owner decision yet).
- **Documents** (M1; F12). Planned in `04-phases.md` Phase 2 (build wave 2). Live co-editing is off by default; single-editor lock is the default mode.
- **Knowledge base** (G11; F13). Planned in `04-phases.md` Phase 2. The public KB site and customer-portal pages are deferred from the embedded first release (ANS N20).
- **Full customer service desk** (customers F14, SLA and calendars F15, support desk and email F16, CSAT, KB). Phase 1 core (customers, intake, SLA, canned responses, email channel); business-hours calendars, CSAT and KB in Phase 2.
- **Customer service management is not the same as full ITSM.** Incident, problem and change management, CMDB or asset management and a service catalogue have **no owner decision and no feature spec** today (Missing specification). The earlier "full ITSM service desk" non-goal text is superseded as a statement about the customer service desk only; it is not an approval of ITSM. The owner is asked to state the supported ITSM practices, if any (see `review/stage1/DECISION-REGISTER.md` PD-ITSM-1).

## Non-goals (for now)
- Mobile native apps (a PWA install is planned after the first release; see `glossary.md`).

## Open scope questions (Missing specification; these are not non-goals)
- Full ITSM practices (incident, problem, change, CMDB or asset management, service catalogue): not specified and not approved; Missing specification, not a recorded non-goal decision.
- Billing, invoicing and time-based billing rates built on time tracking: not specified; Missing specification (PD-TIME-1).

## Principles
- Contract first: OpenAPI + generated types are the seam between api and ui, so both build in parallel.
- Workflow rules are data, not code (declarative transition rules, required fields).
- Every feature is behind a tenant-scoped permission check from day one.
- Fast UI: optimistic updates, local cache, keyboard first.
- Everything runs locally with `docker compose up` (no AWS needed to develop).
