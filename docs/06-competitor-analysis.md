# Competitor analysis: adopt vs build

Sources: each project's README/docs fetched Nov 2026 (links at the end). Items marked *(unverified)* come from memory and must be checked before we rely on them.

## Summary table
| Tool | License | Stack | Self-host | Fit for us |
|---|---|---|---|---|
| **Plane** | AGPL v3 (+ commercial editions) | Django (Python) + React Router/Node frontend, Postgres, Redis, S3/MinIO | Docker Compose, Kubernetes, all-in-one image | Closest to Linear. Best "adopt now" candidate for internal use |
| **OpenProject** | GPL v3 (+ Enterprise edition) | Ruby on Rails + Angular, Postgres | Packages, Docker, K8s | Jira-like/PMO: Gantt, time, budgets, meetings. Heavy, not Linear-like UX |
| **Huly** | Open source, but the platform repo says **frozen / no longer maintained**; hosted Huly **shut down** | Node/TS, Svelte UI, MongoDB, Elasticsearch, MinIO | Self-host only | Do not depend on it. Useful only as design reference |
| **Redmine** | GPL v2 *(unverified)* | Ruby on Rails *(unverified)* | Easy | Mature but dated UX; plugin ecosystem; no modern keyboard/realtime UX |
| **Linear** | Proprietary SaaS | n/a | No | The UX and feature benchmark; our migration source |
| **Jira** | Proprietary | n/a | Data Center only | The workflow/permissions/admin benchmark |

## What each does well (take these ideas)
- **Plane:** work items with rich editor, cycles (burn-down), modules, saved/shared views, pages (docs), analytics, "God mode" instance admin, SSO/OAuth/LDAP options, external Postgres/Redis/S3 config.
- **OpenProject:** Gantt/scheduling, agile boards, time and cost tracking, meetings, wikis, enterprise-grade integrations (Nextcloud, GitHub, GitLab).
- **Huly:** all-in-one (chat, PM, CRM, HR, ATS) on one platform; typed API client. Cautionary tale: a heavy platform (Mongo + Elastic + many services, ~35 GB local docker footprint per its README) is expensive to run and maintain.
- **Linear:** see `07-linear-deep-dive.md` and `08-keyboard-shortcuts.md`.
- **Jira Service Management and ServiceNow (ITSM boundary, Owner-approved, Dec 4 2026):** not adopted as product models. Rule: where Linear has a native capability Draqen provides an equivalent (internal requests through the Asks equivalent, triage, triage responsibility and rotation, external on-call provider connection); no separate ITSM feature is added merely because these products offer it. Incident, problem and change management, CMDB, IT asset management, a full service catalogue and an enterprise on-call platform are an Explicit non-goal at this stage (owner may revisit; recorded Dec 4 2026). ServiceNow capabilities were not verified from its own pages in the Stage 1 review (Not verified).

## Why build Draqen instead of adopting Plane
Honest view: **Plane would cover most of Phase 1 today.** Building is justified only by these gaps, so each should stay a real requirement:
1. **License.** Plane is AGPL v3: if we modify it and offer it over a network (including SaaS), we must publish our changes. Selling a closed on-prem or SaaS product on top of it is not possible without a commercial licence from Plane. Draqen owned code can be licensed any way we choose.
2. **Embeddable.** We need a Shadow DOM web component inside many hosts. Plane is a standalone app (React Router frontend) with its own auth, routing and styling.
3. **Serverless / free-tier friendly.** Plane is a multi-service stack (Django API, workers, Redis, Postgres, S3, frontends). It is not designed for Lambda/Cloud Run scale-to-zero.
4. **Workflow gates and our Loops/Rules engine** as first-class features (see `09-automation-rules-and-loops.md`).
5. **Bridge and on-prem to cloud linking,** and a tight link to commerce-api customers.
6. **Smaller footprint:** one Go binary + Postgres.

## Honest risks of building
- Years of polish are in Linear/Plane: editor, realtime, performance, edge cases.
- Maintenance cost never ends; selling it adds support, security and compliance work.
- Mitigation: phase gates (see `04-phases.md`). **Decision checkpoint at end of Phase 1:** if Draqen is not clearly better for our internal use than a self-hosted Plane, stop or pivot to extending Plane under its licence.

## Parallel low-cost action (recommended)
Spin up Plane self-hosted once (docker compose, or Plane Cloud free) as a **reference lab**: compare UX, data model, API and import format. It costs a day and prevents us from re-inventing mistakes. Record learnings in `docs/research/plane-notes.md`.

## Sources
- Plane README (AGPL v3, features, stack): https://github.com/makeplane/plane
- Plane self-hosting overview: https://developers.plane.so/self-hosting/overview
- OpenProject README (GPL v3, features): https://github.com/opf/openproject
- Huly platform README (frozen repo, hosted shutdown): https://github.com/hcengineering/platform
- Linear docs index: https://linear.app/llms.txt
