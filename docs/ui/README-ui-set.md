# UI design set: scope, first-release slice, assumptions, spec template

Status: set-level page (added Nov 20, owner decisions N2 and N21 in `features/DECISIONS-ANSWERED.md` batch 12; front page and page tiers added Nov 22, decisions of the round 2 review, batch 17). The page specs in this folder describe target behaviour; this page says what ships first and what is still unknown. Numbers marked **owner TBD** have no source in the repository.

## 0. Front page
- **Objective.** Draqen is a Linear/Jira-style issue tracker with a service desk, built so we own the data and the workflow rules (`../00-vision.md`). This set specifies its browser UI: one `<draqen-app>` element that embeds in a host dashboard, runs fullscreen, and (after the first release) as a PWA.
- **Problem.** Per-seat cost, and no deep customisation, for example no required-field gates on status transitions (`../00-vision.md` Why).
- **Goals.** Replace Linear for our own team with no data loss; embed with no cost to the host's main bundle; first load <= 180 KB gz, INP < 100 ms, WCAG 2.2 AA (section 3).
- **Non-goals.** As `../00-vision.md` Non-goals. The specs here also cover worklogs, a knowledge base, documents and a service desk, which that list names as non-goals; the owner has not said which text governs, so the conflict is flagged in `../00-vision.md` and not decided here.
- **Risks.** Sync-engine correctness and scope (F26 RULE-7, RULE-24, 2.3); size budget (design-system 7.5); the F30 open holes (entry criteria in F30); realtime cost (F27 6.7).
- **Terms.** **First release** = the first-release slice of section 1, built for our own team. **Full launch** = everything planned, released when all of it is finished (decided Nov 16, `../04-phases.md`). Parts outside the first release are written "after first release".
- **Provisional metric** (owner to confirm or replace): share of the team's issue creates and edits done in Draqen after cutover from Linear (`../00-vision.md` Goal 1). Target value: **owner TBD** (owner-approved Dec 5 2026 (batch 44, B44-12): none until the UI go, then set from the first measured baseline).
- **Codes.** Codes in the first-release specs are defined in plain words at first use. `F07` is the filter, search and views feature (query language); `X1` is settings inheritance (workspace, team, user); `D4` is field configuration. Decision rows of batch 13 in `features/DECISIONS-ANSWERED.md` are prefixed `B13-` (`B13-S1`..`B13-S9`, `B13-A1`..`B13-A4`) so they do not collide with spike and ADR codes.

## 1. First-release slice (F26)
| In the first-release slice | After first release (F26 section 10.1) |
|---|---|
| Embedded mode (plus fullscreen), shell, theme, i18n, keymap, command menu, preferences, responsive layouts | Standalone PWA, service worker, web push (F26-U24) |
| Poll-only realtime behind the `RealtimeTransport` interface (U34), status chip, head-pointer polling | Push transport, transport router and circuit breaker (U35, U36), realtime admin pages (F17-U39), WebSocket push fan-out and enforcement (F17-U32, U36) |
| Local-first engine for metadata, `Notification` and the windowed `Issue` set (ADR-012 scope decision C; set rule in F26 2.3); everything else server-first | Local-first for comments, documents, KB, customers, dashboards, admin pages; scope tiers T1-T5 for 1M-issue workspaces; F30 archive tiering (draft, entry criteria in F30) |
| Worker engine with a server-only fallback and banner | Inline engine, size-aware failure ladder (only if a target host's CSP blocks workers) |
| Host token bridge, `route` channel, short deep-link rule (F26 9.4) | iframe `postMessage` bridge (part of U03), embedded share, TV, public KB and portal pages, camera and voice input |

## 1b. Pages by tier (owner-approved defaults, Nov 22)
Tiers: **L** = in the first-release slice or needed to use it; **P** = after first release (a decision already defers it, or the owner has not asked for it first); **T** = no UI spec yet, decide when its unit is scheduled. L pages need the five items of section 4; P and T pages need purpose, routes, layout and actions. Every value marked "default, owner may change" is the writer's proposal that the owner accepted as the default ("take your picks"); change it here and in `docs/tools/pages-inventory/build.py` (the generated `../13-ui-pages-inventory.md` has a Tier column per route). The N20 rows are binding (`features/DECISIONS-ANSWERED.md`); whether "portal pages" in N20 means the customer-shell `/portal/*` routes is unclear, so they carry P as the default.

| Spec | Routes | Tier |
|---|---|---|
| `shell.md` | `/403`, `/onboarding`, shell frame | L |
| `inbox.md` | `/inbox` | L |
| `issue-list.md` | `/team/:team/issues` | L |
| `issue-context-menu.md` | menus on `/team/:team/issues`, `/issue/:key`, command menu (batch 33, proposal awaiting owner) | L |
| `issue-list-surfaces.md` | sidebar Inbox badge, Favorites folders, `/drafts`, tab strip, chips, group header, display options, insights (after), saved-view menus (batch 33, proposal awaiting owner) | L (insights: P) |
| `issue-detail.md` | `/issue/:key` | L |
| `issue-create.md` | `/new` | L |
| `views-search-home.md` | `/home`, `/my-issues`, `/triage`, `/search`, `/views`, `/view/:id` | L |
| `preferences.md` | `/preferences`, shortcuts, notifications, account, Sync diagnostics, Sessions/devices | L |
| `responsive-pwa.md` | responsive layouts; PWA parts | L for responsive; P for PWA (N2) |
| `planning.md` | `/projects`, `/team/:team/projects`, `/project/:id`, `/team/:team/cycles` | L (default, owner may change) |
| `planning.md` | `/roadmap`, `/releases` | P (default, owner may change) |
| `customers-support.md` (staff) | `/customers`, `/customer/:id`, `/support/*`, `/customers/requests` | P (default, owner may change) |
| `customers-support.md` (customer shell) | `/portal/tickets`, `/portal/new`, `/portal/ticket/:id` | P (N20; default, owner may change) |
| `knowledge-docs.md` | `/kb`, `/docs` | P (default, owner may change) |
| `knowledge-docs.md` (public) | `/kb/site`, `/portal/kb`, public KB site | P (N20) |
| `dashboards.md` | `/dashboards`, `/dashboard/:id`, `/reports` | P (default, owner may change) |
| `dashboards.md` (sharing) | TV wall `/tv/<token>`, `/dashboards/tv`; guest share `/s/<token>` | P (N20) |
| `reviews.md` (F29) | `/reviews`, `/review/:id`, `/admin/reviews`, `/preferences/code-reviews`, `/r/{provider}/{path}`, team and project review settings | P (default, owner may change) |
| `admin-workspace.md` | `/admin/general`, `/admin/labels` and aliases (workspace, terminology, regional) | L (default, owner may change) |
| `admin-workspace.md` | `/admin/blueprints`, `/admin/branding`; Realtime section | P (default, owner may change; Realtime: N2) |
| `admin-workspace.md`, `admin-data.md` | Strict data rules; Local data on devices | L (default, owner may change; follow F26-U48 to U51) |
| `admin-teams.md` | `/admin/teams`, `/admin/team/:team` | L (default, owner may change) |
| `admin-access.md` | `/admin/members`, `/admin/roles`, `/admin/groups` | L (default, owner may change) |
| `admin-access.md` | `/admin/auth`, `/admin/customers`, `/admin/access-tools`, Organisations > Sharing | P (default, owner may change) |
| `admin-fields.md`, `admin-workflow.md` | `/admin/fields`, `/admin/issue-types`, `/admin/workflows`, `/admin/statuses` | L (default, owner may change) |
| `admin-data.md` | `/admin/import` (Goal 1 of `../00-vision.md`) | L (default, owner may change) |
| `admin-data.md` | `/admin/export`, `/admin/audit`, `/admin/retention`, `/admin/glossary`, `/admin/translation`, `/admin/sync` | P (default, owner may change) |
| `admin-automation.md`, `admin-integrations.md`, `admin-sla.md`, `admin.md` | `/admin/rules`, webhooks, integrations, API keys, Applications, MCP, API usage, SLA, calendars, escalations, `/admin/security` | P (default, owner may change) |
| `features/S1-issue-security-levels.md` | `/admin/security-levels` (route owner-approved Dec 5 2026, batch 44, B44-19) | T |
| `features/F25-billing-plans-instance-admin.md`, `../16-editions-and-plans.md`, `../jobs-and-schedulers.md` | `/plan`, `/billing`, `/admin/billing`, `/instance/*` | T |
| Pages without a spec | admin notifications; 404, maintenance and banned screens; standalone login; customer profile | T |
| `features/F30-archive-tiering.md` | Admin > Data > Archive | P (F30 after first release, draft) |

## 2. Customer size assumption
Owner numbers of Nov 20 (batch 13). Rows marked **ASSUMPTION** are suggested defaults used for sizing only; the owner has not confirmed them.
| Quantity | Value |
|---|---|
| Typical (median) issues per workspace | **about 2,000** (owner) |
| 90th percentile issues per workspace | **about 100,000 over 5 years** (owner; the follow-up said 100,000 to 130,000 with most of them archived). The local set is the open issues of the user's teams plus issues updated within `sync.scope_days`, at most `sync.max_issues` (F26 2.3); it does not depend on F30. The hot set is about 30,000 issues (ASSUMPTION: about 20,000 created a year, about 10,000 open); 30,000 is also the server-table figure |
| Largest supported workspace | engine ceiling 50,000 issues default, 100,000 by setting (ADR-012 item 9, measured in S7); 1M-issue workspaces are server-driven beyond that |
| Concurrent users per workspace | **owner TBD** (owner-approved Dec 5 2026 (batch 44, B44-12): none until the UI go, then set from the first measured baseline); **ASSUMPTION 15** for sizing (poll and presence load) |
| Offline writes needed for every entity | **owner TBD**; **ASSUMPTION: issue field edits and creates only** (the first-release scope). If the answer is yes for every entity, the sync scope grows toward ADR-012 option A |

Sizing check against N1: see ADR-012 "Sizing check" and N23 (resolved Nov 20: keep C, confirmed by owner; the median would fit B, scale alone no longer justifies C; the engine is on by default only above about 5,000 hot issues, F26-U13).

## 3. Success metrics
| Metric | Target | Source |
|---|---|---|
| First load (JS, gzip) | <= 180 KB hard, 160 KB target | design-system 7.5 (the single budget statement), `15-performance-budget.md` |
| Interaction latency | INP < 100 ms; local interactions < 100 ms perceived | ADR-012 smoothness rules |
| List change propagation | < 6 s p95 at the 5 s default poll; open issue < 6 s in the first release (push later: < 1 s) | F26 U14, F17 |
| Bootstrap | 50k issues usable UI < 2 s p95 on the mock; cold open 100k <= 1.5 s (a target, not a measurement: the mock has no sync engine and the budget is proved only by spike S7 and the build-phase tests; Not verified, Stage 1 review) | F26 U13, U39 |
| Accessibility | WCAG 2.2 AA, axe clean on shell, list, peek, dialogs | design-system 6.7 |
| Adoption, retention, task-completion, support-ticket deflection | **owner TBD** (still unset; owner-approved Dec 5 2026 (batch 44, B44-12): none until the UI go, then set from the first measured baseline; no numbers invented here) | none in the set |
| Restore-on-read of an archived issue (F30) | cold p95 < 800 ms, warm < 150 ms (unverified, spike S12) | F30 section 11 |

## 4. Spec template (relaxed, N21)
Each first-release (L) page spec in `ui/*.md` covers: layout, states (empty, loading, error, offline, locked), actions, data access (one line pointing to `data-access.md`, plus what differs), and shortcuts. Pages after the first release (P, T) need only purpose, routes, layout and actions. **Not required in the spec** (defined at build time): i18n key lists (generated from the English catalogue, `i18n-keys.md`), analytics events, the 21-item component checklist (applies to kit components in `design-system.md`, not to pages), and the 13 integration specs (scoped to the kit components and the shared platform, F26). Admin specs describe differences from the settings-page pattern (design-system 5.37).

## 5. Where decisions live
Owner decisions: `features/DECISIONS-ANSWERED.md`, batch 12 (Nov 20) for the UI design set. Decision records: `review/ui-design/DECISIONS-NEEDED.md` (all 23 answered), `review/ui-design/RESOLUTION.md`; the round 2 review is in `review/ui-design-round2/` (all items resolved, batch 17). Mock divergences to fix in code later: `review/ui-design/MOCK-TODO.md`. Other spec codes (R2.3, G7, spike labels) are defined at first use or in the document that owns them.
