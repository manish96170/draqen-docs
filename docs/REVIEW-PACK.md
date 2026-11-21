# Review pack for an independent reviewer (human or AI)

Purpose: give a second pair of eyes everything needed to challenge the plan, mock UI and diagrams. Nothing here is final; every finding should become a question for the product owner with a recommendation.

## 1. What to review (in this order)
| # | Area | Entry point | Review questions |
|---|---|---|---|
| 1 | Product scope and decisions | `00-vision.md`, `14-discovery-questions.md`, `features/DECISIONS-ANSWERED.md`, `16-editions-and-plans.md` | Missing requirements? contradictory decisions? commercial risks (rule-limit math, seat counting incl. customers, ban policy legality)? |
| 2 | Mock UI (design and flows) | `../draqen-mock-ui/REVIEW.md` (route table, demo script); run `npm run dev` | Is each page understandable in 5 seconds? Missing states? Inconsistent patterns? Accessibility? Is the Linear-level smoothness plausible? Which screens feel heavier than Linear/Jira? |
| 3 | Architecture | `diagrams/A01..A10`, `adr/001..012` | Single points of failure, cost traps, serverless pitfalls (connections, cold starts), multi-region, tenancy, security layers |
| 4 | Flows and jobs | `diagrams/flows/FL01..FL15`, `jobs-and-schedulers.md` | Race conditions, missing failure paths, idempotency, ordering, runaway job risks |
| 5 | Data model | `data-model/00..06`, `99-reconciliation.md` | Missing indexes, RLS holes, JSONB overuse, migration risks, naming drift |
| 6 | Security and privacy | `A06-security-layers.md`, `features/S1-issue-security-levels.md`, `features/F01`, `F22`, `F25` (ban), `F29` (code access) | Leakage paths, SSRF, XSS, token handling, abuse detection overreach, GDPR/legal flags |
| 7 | Feature docs and work units | `features/F00..F29`, `19-build-order.md`, `reuse-architecture.md` | Gaps between docs, unrealistic units, hidden coupling, duplicated logic |
| 8 | Test and delivery plan | `testing-strategy.md`, `ci-cd.md`, `spikes/` | Untested risk areas, spike thresholds sensible? |

## 2. How findings should be reported
`review-findings.md` with a table: ID, severity (blocker/major/minor/nit), area, finding, evidence (file + section), recommendation, decision needed from owner (yes/no + 2-3 options). Group by theme. No rewriting of docs by the reviewer; fixes happen after the owner decides.

## 3. Known weak spots (so the reviewer can confirm or refute)
- Provider API mappings for GitLab/GitHub/Bitbucket reviews (F29) are from memory, unverified.
- Cost numbers (SSE on Lambda, multi-region, RDS Proxy) are estimates.
- Rule evaluation counting with small Free/Pro limits will exhaust quotas quickly.
- Ban/export-block and automation detection are legally sensitive for customer-hosted installs.
- Collaborative editing, TipTap in Shadow DOM, hybrid realtime: pending spikes S2, S3, S6.
- Mock UI: about 880 hard-coded English strings remain in pages; some admin pages keep data in memory only.
