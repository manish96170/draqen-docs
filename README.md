# Draqen

A self-hostable issue/project tracker combining Linear's speed with Jira's workflow power.
First consumer: our own dashboard (`the host dashboard`). Later: sellable, cloud or on-prem.

| Dir | Purpose |
|---|---|
| `docs/` | Product docs shared by all repos: vision, feature catalog, ADRs, phases, parallel work rules |
| `draqen-api/` | Backend repo (Go, Postgres) |
| `draqen-ui/` | Frontend repo (React 19 + Redux Toolkit, Shadow DOM web component) |

Start here: `docs/00-vision.md` -> `docs/02-feature-catalog.md` -> `docs/04-phases.md` -> `docs/05-parallel-work.md`.
Status of decisions: `docs/adr/`. Everything marked **Proposed** is open for discussion.

## Doc map
`00` vision, `01` benchmarks, `02` feature catalog, `03` architecture, `04` phases, `05` parallel work, `06` competitor analysis, `07` Linear deep dive, `08` keyboard shortcuts, `09` Rules and Loops, `11` data model, `12` API conventions, `14` discovery log, `15` performance, `16` plans, `adr/001-010`, `features/`, `research/plane-lab.md`.

---
Part of Draqen (planning docs repo `draqen-docs`). Status: planning, public (source-visible, proprietary draft licence).
Licence: proprietary, see the Licence section below.

## Status and licence

- **Status:** pre-release, under active development. Content may change without notice.
- **Licence:** proprietary, all rights reserved. The source is visible for review and evaluation only. No open-source licence is granted, and there is no permission to use, run, deploy, host, copy, modify or distribute it without a separate paid licence agreement.
- **Draft:** the [LICENSE](LICENSE) is a DRAFT pending legal review and is not legal advice.
- **Security:** see [SECURITY.md](SECURITY.md) for private vulnerability reporting.

### Licence detail

Proprietary, all rights reserved. A separate paid licence agreement is required to use, run, deploy, host, copy, modify or distribute this software. Reading the source for evaluation is allowed under the terms in [LICENSE](LICENSE) (DRAFT, pending legal review). Third-party components: see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
