# UI design set: scope, launch slice, assumptions, spec template

Status: short set-level page (added Nov 20, owner decisions N2 and N21 in `features/DECISIONS-ANSWERED.md` batch 12). The page specs in this folder describe target behaviour; this page says what ships first and what is still unknown. Numbers marked **owner TBD** have no source in the repository.

## 1. Launch slice (F26)
| In the launch slice | Post-launch (F26 section 10.1) |
|---|---|
| Embedded mode (plus fullscreen), shell, theme, i18n, keymap, command menu, preferences, responsive layouts | Standalone PWA, service worker, web push (F26-U24) |
| Poll-only realtime behind the `RealtimeTransport` interface (U34), status chip, head-pointer polling | Push transport, transport router and circuit breaker (U35, U36), realtime admin pages (F17-U39), WebSocket push fan-out and enforcement (F17-U32, U36) |
| Local-first engine for metadata, `Notification` and the windowed `Issue` set (ADR-012 scope decision C); everything else server-first | Local-first for comments, documents, KB, customers, dashboards, admin pages; scope tiers T2-T5 for 1M-issue workspaces |
| Worker engine with a server-only fallback and banner | Inline engine, size-aware failure ladder (only if a target host's CSP blocks workers) |
| Host token bridge, `route` channel, short deep-link rule (F26 9.4) | iframe `postMessage` bridge (part of U03), embedded share, TV, public KB and portal pages, camera and voice input |

## 2. Customer size assumption
Owner numbers of Nov 20 (batch 13). Rows marked **ASSUMPTION** are suggested defaults used for sizing only; the owner has not confirmed them.
| Quantity | Value |
|---|---|
| Typical (median) issues per workspace | **about 2,000** (owner) |
| 90th percentile issues per workspace | **about 100,000 over 5 years** (owner; the follow-up said 100,000 to 130,000 with most of them archived). With archive tiering (F30, issues closed more than 365 days ago move to cold storage) the **hot set is smaller: about 30,000 issues, ASSUMPTION** (about 20,000 created a year, about 10,000 open) |
| Largest supported workspace | engine ceiling 50,000 issues default, 100,000 by setting (ADR-012 item 9, measured in S7); 1M-issue workspaces are server-driven beyond that |
| Concurrent users per workspace | **owner TBD**; **ASSUMPTION 15** for sizing (poll and presence load) |
| Offline writes needed for every entity | **owner TBD**; **ASSUMPTION: issue field edits and creates only** (the launch scope). If the answer is yes for every entity, the sync scope grows toward ADR-012 option A |
Sizing check against N1: see ADR-012 "Sizing check" and DECISIONS-NEEDED N23 (resolved Nov 20: keep C, confirmed by owner; decision unchanged; the median would fit B, scale alone no longer justifies C).

## 3. Success metrics
| Metric | Target | Source |
|---|---|---|
| First load (JS, gzip) | <= 180 KB hard, 165 KB soft | design-system 7.5, `15-performance-budget.md` |
| Interaction latency | INP < 100 ms; local interactions < 100 ms perceived | ADR-012 smoothness rules |
| List change propagation | < 6 s p95 at the 5 s default poll; open issue < 6 s at launch (push later: < 1 s) | F26 U14, F17 |
| Bootstrap | 50k issues usable UI < 2 s p95 on the mock; cold open 100k <= 1.5 s | F26 U13, U39 |
| Accessibility | WCAG 2.2 AA, axe clean on shell, list, peek, dialogs | design-system 6.7 |
| Adoption, retention, task-completion, support-ticket deflection | **owner TBD** (still unset; no numbers invented here) | none in the set |
| Restore-on-read of an archived issue (F30) | cold p95 < 800 ms, warm < 150 ms (unverified, spike S12) | F30 section 11 |

## 4. Spec template (relaxed, N21)
Each page spec in `ui/*.md` covers: layout, states (empty, loading, error, offline, locked), actions, data access (the F26 contract section every spec has), and shortcuts. **Not required in the spec** (defined at build time): i18n key lists (generated from the English catalogue, `i18n-keys.md`), analytics events, the 21-item component checklist (applies to kit components in `design-system.md`, not to pages), and the 13 integration specs (scoped to the kit components and the shared platform, F26). Admin specs describe differences from the settings-page pattern (design-system 5.37).

## 5. Where decisions live
Owner decisions: `features/DECISIONS-ANSWERED.md`, batch 12 (Nov 20) for the UI design set. Open items: `review/ui-design/DECISIONS-NEEDED.md` (all 22 answered), `review/ui-design/RESOLUTION.md`. Mock divergences to fix in code later: `review/ui-design/MOCK-TODO.md`. Spec codes (X1, D4, R2.3, G7, spike labels) are not yet defined in one place; a single glossary is a low-priority open item.
