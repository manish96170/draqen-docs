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
The owner confirmed these as long-term capabilities of Draqen (owner brief of Stage 1, Dec 4 2026; recorded as batch 42 of `features/DECISIONS-ANSWERED.md`). They replace the earlier non-goal line "Time tracking/billing, wiki/docs product, full ITSM service desk" (superseded). None of them is cancelled; each stays where the plan already puts it.
- **Worklogs and time tracking** (E12; F05 slice b; entitlement `time_tracking`). Owner-confirmed long-term capability (Dec 4 2026; decision id CAP-TT-1), in five layers: (1) worklog foundation, (2) time capture (timers and sessions), (3) timesheet management (submission, approval, period locking), (4) cost and billing (rates, budgets, invoice and accounting exports), (5) resource planning (capacity, leave, utilization, allocation, forecasting). Layer 1 is specified (estimates, remaining, worklogs, a billable flag per worklog, customer-visible worklogs) and is the basic slice in the build waves of `04-phases.md` Phase 1. Detailed requirements of layers 2 to 5 are **Missing specification** and are not placed in any release (see `features/F05-issue-detail-collaboration.md` 1.2).
- **Documents** (M1; F12). Planned in `04-phases.md` Phase 2 (build wave 2). Live co-editing is off by default; single-editor lock is the default mode.
- **Knowledge base** (G11; F13). Planned in `04-phases.md` Phase 2. The public KB site and customer-portal pages are deferred from the embedded first release (ANS N20).
- **Full customer service desk** (customers F14, SLA and calendars F15, support desk and email F16, CSAT, KB). Phase 1 core (customers, intake, SLA, canned responses, email channel); business-hours calendars, CSAT and KB in Phase 2.
- **ITSM boundary (Owner-approved; recorded Dec 4 2026; provenance: owner Stage 1 follow-up brief, recorded as batch 42 (B42-6 to B42-9) of `features/DECISIONS-ANSWERED.md`; decision id CAP-ITSM-1).** Draqen does not currently add a separate, full ServiceNow or Jira Service Management style ITSM product. Rule: if Linear has a relevant native capability, Draqen provides an equivalent; no separate ITSM feature is added merely because Jira Service Management or ServiceNow offers it; a third-party integration is not proof that Linear has the native capability. Two concepts stay distinct: **external customer support tickets** (customers, SLA, service desk, email: F14, F15, F16; confirmed above) and **internal workplace and IT requests** (the Linear Asks equivalent: workplace and IT requests, handled through triage; who may raise one is Missing specification). Neither replaces the other.
- **In parity scope** (Linear native capabilities per the official Linear documentation, accessed Dec 4 2026; see `review/stage1/DECISION-REGISTER.md` CAP-ITSM-2): internal workplace and IT request intake; request forms and templates; triage queues and ownership; routing, prioritisation and assignment; triage responsibility and rotation for handling incoming requests; appropriate integrations with external on-call providers (PagerDuty, OpsGenie, Rootly, incident.io); which provider, which direction (schedule only or incident sync) and what release are Missing specification (Linear's own integration uses these providers' schedules for triage rotation; that is evidence, not a Draqen design decision). Already specified in part: the triage queue, triage responsibility and round-robin assignment, and the auto-triage rule hook (F09); Slack intake (F20, F16); intake sources (F16). The detailed internal-request requirements (what object an internal request is, internal request forms and templates, routing rules beyond F09 and F18, out-of-office handling, external on-call schedule connection) are **Missing specification**; they are not scheduled in any phase by this file.

## Non-goals (for now)
- **Explicit non-goal (at this stage; owner may revisit; recorded Dec 4 2026; CAP-ITSM-3):** separate native ITSM modules: a full incident management product or module, problem management, change management, CMDB, IT asset management, a full service catalogue, and an enterprise on-call or alerting platform. Appropriate integration with external on-call providers is in parity scope (above; design Missing specification) and is not itself an on-call platform; whether standalone alert intake or aggregation falls inside or outside the "enterprise on-call or alerting platform" exclusion is a **Missing specification** (owner question, Q-ITSM-7), not a non-goal.
- Mobile native apps (a PWA install is planned after the first release; see `glossary.md`).

## Open scope questions (Missing specification; these are not non-goals)
- Internal workplace and IT requests (the Linear Asks equivalent): the boundary is owner-approved (above); the detailed requirements beyond F09, F16, F18 and F20 are Missing specification (decision id CAP-ITSM-4). Whether an internal request is an issue in triage, a separate object, or a form-created issue is not stated in any document: Missing specification (owner question).
- Time tracking layers 2 to 5 (time capture, timesheets, cost and billing, resource planning): confirmed as long-term direction; detailed requirements Missing specification (CAP-TT-1, PD-TIME-1). Owner-approved Dec 5 2026 (batch 44, B44-17): L2 extends F05, L3 to L5 get their own feature documents, the order is L2, L3, L4, L5, billing uses approved time only, and all of L2 to L5 stay outside the first release.

## Principles
- Contract first: OpenAPI + generated types are the seam between api and ui, so both build in parallel.
- Workflow rules are data, not code (declarative transition rules, required fields).
- Every feature is behind a tenant-scoped permission check from day one.
- Fast UI: optimistic updates, local cache, keyboard first.
- Everything runs locally with `docker compose up` (no AWS needed to develop).
