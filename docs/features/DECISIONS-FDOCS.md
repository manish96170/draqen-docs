# DECISIONS-FDOCS: compiled open decisions from the feature docs

Status: compiled, read-only digest. Source docs are unchanged. Stage 1 review note: several rows are superseded by later owner decisions (for example 150 KB limit, us-east-1, manual failover, renderer none; see `review/stage1/DECISION-REGISTER.md` SUP-1, SUP-2); rows were not edited.
Sources: `features/F00..F28` (section DECISIONS-NEEDED), `design-system.md` (D-ds), `testing-strategy.md` (D-test), `ci-cd.md` (D-ci), `i18n-keys.md` (D-i18n).

## 0. Counts and how to read this

| | Count |
|---|---|
| Total decisions | **368** |
| ASK (product owner must answer) | **58** |
| DEFAULT (technical, accepted at the default already used in the docs) | **310** |

- F00-F28 each hold 8-16 items; F27 is 15, F21 is 14, design-system 22, i18n 16, ci 14, test 10.
- Every item already has a "recommended default" and the docs are written against it. An ASK item is one where the owner may reasonably want something else because it changes product behaviour, UX, cost, security posture, or what customers see or pay.
- Ranking inside a theme is by how much code and design depends on the answer (highest first). Themes are also ordered by dependency.
- Section 5 lists decisions that conflict across documents. Several of those need an owner ruling too; they are flagged.

## 1. Top 10 decisions that need the owner now

| # | ID | Decision | Default in docs | Why now |
|---|---|---|---|---|
| 1 | D-F27-5 (also F17-1, F26-1) | Realtime updates: polling, SSE or WebSocket | Polling, SSE as toggle | Polling means other users' changes show up after up to 15 s. `15-performance-budget.md` promises under 1 s. SSE costs about $210/mo at 200 users. Sync engine, notifications and docs all hang on this. |
| 2 | D-ds-4 | First-load budget of 150 KB gzipped | Keep 150 KB, only 9 KB slack | Budget was a draft. If a week-1 measurement fails, either features go lazy or the budget moves to 180 KB. Affects every screen. |
| 3 | D-ds-8 | TipTap editor inside Shadow DOM (3-day spike before Phase 1) | Spike first, iframe or light-DOM fallback | Blocks the comment composer, issue detail and documents. A failed spike changes the embed model. |
| 4 | D-F18-1 / D-F18-2 | Free-plan rule limit: does every dispatched rule count as one "evaluation"? | Yes, every one counts (limits of 100 / 5,000) | Free and low plans can run out of automation within hours. This sets how generous the product feels. |
| 5 | D-F13-1 | Which plan includes the Knowledge Base (and public KB) | Plus (latest ruling) vs Pro in the catalogue | Entitlement row only, but sales, pricing page and docs disagree today. |
| 6 | D-F12-5 / D-ci-5 / D-F12-1 | Collaborative editing transport and what to do if the spike fails | WebSocket plus REST; lock fallback; polling fallback | Decides if docs are truly live-collaborative or "one editor at a time", and the extra infra cost. |
| 7 | D-F27-2 | Production region | us-east-1 | Latency for India users (about 200 ms) and data residency. Changing later means a migration. |
| 8 | D-F25-1 / D-F25-3 / D-F25-4 | Launch pricing, what an unlicensed or expired self-hosted instance may do | Prices set later in data, USD only; unlicensed = Free limits; 30-day grace | Checkout cannot go live until prices exist. Sets the commercial promise to on-prem customers. |
| 9 | D-F27-13 (vs D-F23-5) | Scheduled dashboard reports as PNG/PDF on AWS | None at AWS launch (CSV only) | F23 designs a Chromium renderer, F27 ships none. Customers who expect emailed dashboard snapshots would not get them. |
| 10 | D-F27-10 / D-ci-7 | Disaster recovery promise (RPO 5 min, RTO about 4 h, manual failover) | As listed | This becomes a number in contracts and security questionnaires. |

Runners-up if time allows: D-F01-5 (auto-link accounts by email), D-F21-11 (two-way sync at launch), D-F28-3 (public API docs), D-F03-5 / D-F06-6 (Free-plan limits).

## 2. ASK items grouped by theme and ranked by impact

### 1. Hosting, realtime, cost and resilience

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-F27-5 | F27 | Realtime default | poll / SSE Function URL / WebSocket | poll (cost), explicit toggle for SSE | Cross-user propagation is 15 s worst case in poll mode, missing the < 1 s target in `15-performance-budget.md`; SSE costs ~$210/mo at 200 users, so a cheaper push (WebSocket) may be needed | ASK |
| D-F27-2 | F27 | Prod region | `us-east-1` / `ap-south-1` / `eu-*` | `us-east-1` (cheapest, SES inbound, CloudFront/WAF certs in same region) | Latency for users in India (~200 ms RTT (unverified)) and data residency; changing region later means a migration | ASK |
| D-F12-5 | F12 | Spike fail path | (a) lock fallback; (b) container server on AWS first (cost fail only) | per matrix 10.6 | wrong path wastes a sprint; both are prepared | ASK |
| D-ci-5 | ci-cd.md | Collaborative editing transport | API GW WebSocket / always-on container / polling | Decide after Spike B; default polling fallback + optional container | Docs collab UX and extra infra | ASK |
| D-F27-10 | F27 | DR automation | manual two-person failover / automatic DNS failover | manual, pilot light; `haReplica` optional | RTO ~4 h instead of ~30 min; automatic failover risks split brain | ASK |
| D-ci-7 | ci-cd.md | RPO/RTO | RPO 5 min, RTO 4 h (standard); 1 h (ha) | as listed | Backup profile cost | ASK |
| D-F27-13 | F27 | `jobs-reports` PNG/PDF rendering | none (CSV only) / container-image Lambda with headless Chromium | none in AWS launch (`reportsRenderer: none`), container-only on-prem | Dashboard report snapshots unavailable on AWS until `lambda-container` is built (+1 unit, ~$ minimal) | ASK |
| D-ci-6 | ci-cd.md | Monthly budgets | dev $30, staging $60, prod $150 | as listed | False alarms or missed overspend | ASK |
| D-test-10 | testing-strategy.md | Pen test | external yearly / none until launch | External test before launch + yearly; internal checklist per release | Compliance (SOC2 prep) gap | ASK |

### 2. UI platform, performance and look

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-ds-4 | design-system.md | First-load budget realism (150 KB gz total) | - | Keep 150 KB, allocation in 7.5; build spike in week 1 to measure React 19 + RTK; if over, drop router lib for a 2 KB custom one and move sync shell partly lazy | Budget was a draft; the allocation leaves 9 KB slack only. Alternative: raise to 180 KB with the same lazy rules | ASK |
| D-ds-8 | design-system.md | TipTap/ProseMirror inside Shadow DOM | - | Run a 3-day spike before Phase 1 (selection, IME, composition, drag handles, Safari/Firefox). If it fails: editor in a same-origin iframe or `contenteditable` host in light DOM slot (`<slot>` with scoped CSS) | Known sharp edge in ADR-003 gotchas; blocks the Composer and issue detail | ASK |
| D-ds-7 | design-system.md | Default accent and brand look | - | Indigo #5E6AD2 default with neutral cool tint; workspace branding overrides | Placeholder until real brand exists; contrast verified | ASK |
| D-ds-20 | design-system.md | Minimum browser support | - | Evergreen Chromium, Firefox, Safari 16.4+ (adoptedStyleSheets, container queries, `:has`, `<dialog>`); older Safari gets `<style>` fallback but not tested for VRT | Container queries are mandatory for responsive-pwa.md | ASK |

### 3. Plan limits and entitlements (what each plan includes)

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-F18-1 | F18 | Does a rule whose scope does not match the event still count as an evaluation (06 3.5.1 says "evaluates scope and conditions, whatever the result")? | (a) yes, every dispatched enabled rule counts; (b) count only after scope matches | (a), as 06 states; the 100/5,000 plans may drain fast, limits are data | (b) would be fairer and cut counts by an order of magnitude; switch is a one-line change in `quota.Reserve` call site | ASK |
| D-F18-2 | F18 | Schedule counting | (a) one evaluation per fire; (b) one per matched subject | (a) | (b) makes bulk scheduled rules exhaust the quota; (a) lets one fire act on 500 issues for one count | ASK |
| D-F13-1 | F13 | Plan for entitlement `kb` | (a) Plus (addenda 06 moved `kb` to Plus), (b) Pro (catalogue 1.7), (c) Pro for internal+customer, Plus for public | (a) Plus (latest ruling), `kb_public` Plus | only an entitlement table row changes; no code | ASK |
| D-F03-5 | F03 | Free plan terminology limit (16: "basic") | 3 terms / none / all | 3 terms (RULE-21) | Commercial only; data-only change in the plan check | ASK |
| D-F06-6 | F06 | Free-plan meaning of "basic" workflows/gates | `workflows.max=1`, `gates.max=3`, `custom_fields.max=10` / looser | as in `addenda/F06-permissions.md` B | Pricing, trivial to change | ASK |
| D-F15-6 | F15 | What "basic" SLA on Pro excludes | (a) Pro: 3 policies, 1 business calendar, escalations yes, reports summary only (no trend by customer, no CSV export); (b) Pro: no escalations | (a) | (b) weakens the Pro offer; confirm with `16-editions-and-plans.md` | ASK |
| D-F14-12 | F14 | `customers.max` limits (Pro 100, Plus 1000, Enterprise unlimited) | 05 proposal / other | 05 proposal | pricing | ASK |
| D-F03-2 | F03 | Sub-team depth: 16 says Enterprise 5 levels, 01 trigger caps at 3 | raise 01 cap to 5 / keep 3 | Keep 3, plan cap = min(plan, 3); doc 16 note | Enterprise customers wanting 5 need one 01 migration (trigger + closure `depth` smallint ok) | ASK |

### 4. Billing, licensing and pricing

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-F25-1 | F25 | Plan prices and currencies | (a) set later in `billing.prices` data, USD only first; (b) fixed now | (a): price ids per plan/interval in `instance_config`; no amounts in code | Low: data change; checkout cannot launch until set | ASK |
| D-F25-2 | F25 | On Free, are members admins literally (Linear) or do built-in roles stay? | (a) all internal members get Admin atoms via hook (Linear); (b) keep assigned roles | (a) as decided in 16/06 note 4 | If (b) wanted, flip `members_all_admin` to F in Free; no code change | ASK |
| D-F25-3 | F25 | Instance with no licence and not hosted | (a) behaves as Free limits ("community"); (b) 30-day evaluation as Enterprise then Free | (a); `deployment.mode='licensed'` with `state=none` | (b) needs a trial licence type; small | ASK |
| D-F25-4 | F25 | Licence grace length and behaviour after grace | (a) 30 d full function then Free limits, read access kept; (b) read-only | (a) | (b) is harsher on customers; swap by `licence.grace_days` and lock mode | ASK |
| D-F25-5 | F25 | Credits for removed seats in true-up | (a) none (Linear-like), floor 0; (b) credit netted against charges | (a) `billing.credit_removed_seats=false` | Customer disputes; flag flips instantly | ASK |
| D-F25-9 | F25 | Issue count basis for `issues.max` | (a) non-archived, non-deleted; (b) all non-deleted incl. archived | (a) (Linear excludes archived) | Free users may archive to game the cap; accepted | ASK |
| D-F25-12 | F25 | Usage overage billing | (a) none in v1 (block/pause only); (b) metered overage | (a) | (b) needs provider metered prices and a new ledger kind | ASK |

### 5. Security and identity posture

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-F01-5 | F01 | Identity auto-link by email policy (RULE-9) | always link on verified email / trusted-issuer or domain-verified only / always confirm | trusted-issuer or domain-verified, else confirm | "always link" lets a rogue realm capture accounts; "always confirm" annoys SSO users | ASK |
| D-F01-4 | F01 | Instance break-glass login | none / CLI one-time link / local realm | CLI one-time link, only when `auth.break_glass_enabled` | none makes on-prem unrecoverable if the IdP dies; local realm contradicts 01 3.28 | ASK |
| D-F01-8 | F01 | IP allow-list applies to API keys and OAuth tokens | yes / no | yes (same member type list) | "no" leaves a bypass for keys; "yes" can break CI runners on allow-listed workspaces (they add runner CIDRs) | ASK |
| D-F02-6 | F02 | Customer-admin powers | (a) invite `customer_user` only; promote to admin requires staff, unless policy `can_grant_admin` (default false); (b) customer admins may create other admins. | (a) as marked (default) | org-takeover risk vs support burden. Needs the `security_policy` keys of 3.3. | ASK |
| D-F02-9 | F02 | Org-owned custom roles | (a) none at launch, roles are workspace-wide (default); (b) `roles.organization_id` with L1c filtering. | (a) as marked (default) | (a) means one company's role names are visible to others in a shared workspace. | ASK |
| D-F03-4 | F03 | Self-service workspace creation on SaaS | flag-gated user endpoint / instance-admin only | Flag `workspaces.self_service_create`, needs hosted onboarding | If instance-admin only, remove the unauthenticated-context endpoint path | ASK |

### 6. Customers and portal exposure

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-F14-7 | F14 | Customer admins may invite only addresses on the customer's verified domains | enforce / allow any | enforce | "allow any" lets a customer admin pull outsiders in (seat cost, data exposure); "enforce" blocks consultants (workaround: staff add them) | ASK |
| D-F14-5 | F14 | CRM at launch | Salesforce/HubSpot adapters now / interface + CSV + public batch upsert | interface + CSV + batch upsert | customers expecting native CRM sync must script `batch-upsert`; adapters later plug into the same `Upserter` without API change | ASK |
| D-F10-3 | F10 | Restrict roadmap share to one customer org: per-project link or all `customer_visible` | (a) all customer_visible projects (no link table); (b) require `customer_projects` link (request R-F10-7 to 05) | (a) with dialog warning | org A could see projects meant for org B; fix by choosing (b) and a migration | ASK |
| D-F23-4 | F23 | Customer-org dashboard share target | (a) rejected at launch (`feature_not_enabled`); portal dashboards later; (b) enable now | (a): CA/CU hold no `dashboard.read` by default and 04 requires a customer-safe check | (b) needs portal UI, customer predicate on every widget and role grants | ASK |
| D-F13-3 | F13 | Publish workflow strictness | (a) review optional unless `kb.require_review`, (b) review always required, (c) no review | (a) | (b) slows small teams; (c) removes the catalogued `kb.review` use | ASK |
| D-F16-2 | F16 | Send as agent name or support address? | `address` / `agent_first_name_from_workspace` | `address` (setting `service_desk.email.sender_name_mode`) | Agent names raise reply rates but leak staff names when `assignee_display=team` is configured; setting can flip per team | ASK |

### 7. Support desk and issue behaviour

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-F04-7 | F04 | Delete with sub-issues default | detach children (default) vs cascade vs block | detach, cascade opt-in | users may expect cascade; UI dialog asks when children exist | ASK |
| D-F15-1 | F15 | Is a canceled issue's resolution timer `met` or `stopped`? (05 4.12 text says stop/met for both) | (a) completed = `met`, canceled = `stopped` (excluded from compliance); (b) both `met` | (a) | (b) inflates compliance with canceled tickets; reports shift by the canceled share | ASK |
| D-F16-7 | F16 | Inbound via Gmail/Graph APIs | not in v1 (IMAP + SES forwarding) / add OAuth connectors | not in v1 | Microsoft 365 basic-auth IMAP is disabled by Microsoft; customers on M365 must use SES forwarding or app-password IMAP/OAuth XOAUTH2 later | ASK |
| D-F17-3 | F17 | Does `sla_breach` bypass quiet hours | yes / no | yes (locked types only that one) | late alert vs 3 a.m. pings; admin can toggle per workspace later | ASK |
| D-F20-2 | F20 | Inbound chat replies from an internal channel | create `internal` comments vs `external` comments vs ignore | `internal` comment (safe against leaks) | Customers will not see replies typed in Slack; an `inbound_external` per-link flag can be added later | ASK |

### 8. Integrations, API and migration scope

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-F19-7 | F19 | Auto-disable default threshold (D-auto-11 still ASK USER) | (a) 5 exhausted deliveries; (b) 10; (c) time based | (a) configurable 3..20 per hook | too aggressive disables healthy but flaky receivers | ASK |
| D-F20-1 | F20 | Who owns the Slack/Teams app registration? | (a) one Draqen-instance app, workspaces install it; (b) each workspace brings its own app | (a) default; (b) allowed when instance admin enables `integrations.custom_chat_apps` (on-prem always) and via `oauth_app` in connect | (b)-only would add friction for cloud tenants; (a)-only blocks air-gapped on-prem | ASK |
| D-F21-3 | F21 | Jira Server/DC support | A file only (CSV/XML) at launch; B add REST v2 adapter with PAT; C backup zip | A (admin-data says "via export file") | B later is additive (`jira_server` system already in schema) | ASK |
| D-F21-11 | F21 | Ship two-way sync at launch | A build now, flag `f21.sync_two_way` internal-only until soak; B in/out only first (discovery R13.3 "ship one-way first") | A (code ready, enabled for our workspace first) | B delays our cutover plan; A risks loops if enabled early (layers in RULE-35, soak first) | ASK |
| D-F28-2 | F28 | MCP OAuth client registration | (a) first-party `dqc_mcp` + API keys only; (b) also Dynamic Client Registration | (a) by default, (b) built but off (`oauth.dcr` + `mcp_settings.dcr_enabled`) | Without DCR some MCP clients need an API key; with it on, admins must approve pending apps | ASK |
| D-F28-3 | F28 | Public vs login-only API docs | everything login-only / guides + static reference public, interactive explorer login-only | second; the spec is already shipped inside the public SDK packages | If the "behind login" decision meant the spec itself is secret, drop the static reference and publish SDKs without the spec (M) | ASK |
| D-F28-6 | F28 | Deprecation window | 2 releases (conventions) / 180 days + 2 releases | 180 days and 2 minor releases, whichever is longer | Shorter breaks integrators; longer slows cleanup | ASK |

### 9. Analytics, privacy, translation and languages

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-F23-1 | F23 | TV/share tokens vs internal data | (a) token principal is a guest (04 8.1): walls show only customer-visible data; internal walls use a logged-in kiosk Viewer session; (b) allow internal-aggregate tokens (`include_internal`, rejected by 04) | (a) | internal team walls need a kiosk login (session upkeep); (b) needs 01/04 to reopen D-plan-7 and risks exposing internal aggregates by URL | ASK |
| D-F23-9 | F23 | Per-user logged time visibility | (a) anyone with `analytics.query` on the team sees `logged_by_user`; (b) own time only unless a worklog-read-all atom | (a) | privacy complaints in some works councils; fix = add atom + planner filter | ASK |
| D-F24-2 | F24 | Plan numbers for `translation.chars_per_month` and whether self-hosted (workspace-owned endpoint) usage is exempt. | (a) Plus 1M / Enterprise 10M, own-endpoint exempt; (b) all providers counted; (c) unlimited with only provider caps. | Default (a) | pricing/margin; part of D-auto-13 (ASK USER). | ASK |
| D-F24-5 | F24 | Opt-out per security level (S1) or customer from translation egress. | (a) none, privacy toggle only; (b) level/customer flag `no_external_translation`. | Default (a) | regulated customers may require (b); additive column later. | ASK |
| D-F22-2 | F22 | `syslog` SIEM sink at launch | (a) post-launch; (b) launch | (a) | Enterprise customers requesting syslog wait one release | ASK |
| D-i18n-2 | i18n-keys.md | Initial language set and release-blocking threshold | see recommended | `en` only at Phase 1 GA; add `es`, `de`, `fr`, `pt-BR` in Phase 2 (≥ 95 % complete and `reviewed` Boot namespaces); `ar` as the first RTL language in Phase 3; other languages ship as "preview" below 95 % with `admin.regional.language.incomplete` warning | not stated | ASK |

## 3. Interview batches (5 questions each)

Order follows the ranking above. Option 1 of each question is the recommended default. Answer "default" to accept it.

### Batch 1: Hosting, realtime and resilience
1. **D-F27-5 Live updates.** When a colleague changes an issue, how fast must you see it? (1) Within about 15 seconds, cheapest (polling). (2) Within about 1 second, adds roughly $210/month at 200 users (SSE). (3) Within 1 second via a different push method we still have to price. *Why: promise in the performance budget is under 1 second; the cheap default misses it.*
2. **D-F27-2 Where do we host production?** (1) US East (cheapest, email-in and CDN certs sit there). (2) Mumbai, faster for India users. (3) Europe. *Why: moving later is a migration; it also decides data residency answers.*
3. **D-F12-5 / D-ci-5 Shared document editing.** If live co-editing proves too costly or unreliable in testing, what do we ship? (1) "One editor at a time" lock first, upgrade later. (2) Pay for an always-on editing server. (3) Delay shared editing. *Why: decides cost and whether documents feel like Google Docs.*
4. **D-F27-10 / D-ci-7 Outage recovery promise.** (1) Up to 5 minutes of data loss, back online within about 4 hours, manual switch. (2) Back within about 1 hour, costs more (standby copy). (3) Automatic failover (risk of split data). *Why: this number goes into contracts and security forms.*
5. **D-F27-13 Emailed dashboard images/PDFs.** (1) Not on AWS at launch, CSV only (on-prem can). (2) Build it for AWS too (about one extra work unit). *Why: customers who expect scheduled report snapshots would not get them.*

### Batch 2: Look, speed and budgets
6. **D-ds-4 Page load size.** (1) Hold the 150 KB limit and trim features if needed. (2) Raise to 180 KB. *Why: a firm limit keeps the app fast on poor connections but may delay features.*
7. **D-ds-8 Rich-text editor risk.** (1) Run a 3-day test first; if it fails, put the editor in an isolated frame. (2) Skip the test and use the frame from day one. *Why: the comment box and documents depend on it.*
8. **D-ds-7 Brand look.** (1) Use the placeholder indigo and Inter font until a brand exists. (2) Wait for the real brand before building. *Why: affects every screenshot and the demo.*
9. **D-ds-20 Supported browsers.** (1) Current Chrome, Firefox, Edge and Safari 16.4 or newer. (2) Also older Safari versions, tested. *Why: older browsers cost testing and some layout features.*
10. **D-ci-6 / D-test-10 Money and audits.** (1) Monthly caps dev $30, staging $60, prod $150, and an external pen test before launch plus yearly. (2) Higher caps. (3) Pen test only after launch. *Why: sets cloud spend alarms and a compliance milestone.*

### Batch 3: What Free and Pro include (automation, KB, terms)
11. **D-F18-1 Automation allowance.** Should a rule that was checked but did not apply count toward the monthly limit? (1) Yes, every check counts (Free 100, next plan 5,000). (2) Only rules that actually matched count (about 10x more headroom). *Why: Free users could hit the limit within hours.*
12. **D-F18-2 Scheduled rules.** (1) One run counts once, even if it changes 500 issues. (2) Count once per issue changed. *Why: decides whether bulk automation is affordable.*
13. **D-F13-1 Knowledge Base plan.** (1) Plus and above (public KB too). (2) Pro and above. (3) Pro for internal, Plus for public. *Why: pricing page and sales messaging.*
14. **D-F03-5 Free-plan custom terms.** (1) Allow renaming 3 terms. (2) None. (3) All terms. *Why: a small hook to upgrade.*
15. **D-F06-6 Free-plan workflows.** (1) 1 workflow, 3 gates, 10 custom fields. (2) More generous. *Why: Free feel vs upgrade reasons.*

### Batch 4: More plan limits and unlicensed servers
16. **D-F15-6 Pro SLA.** (1) Pro gets 3 policies, 1 calendar, escalations, summary reports only. (2) Pro gets no escalations. *Why: what "basic SLA" means on the price list.*
17. **D-F14-12 Customer record limits.** (1) Pro 100, Plus 1,000, Enterprise unlimited. (2) Other numbers. *Why: sells the customer-management feature.*
18. **D-F03-2 Team nesting depth.** (1) 3 levels for everyone (Enterprise promise of 5 deferred). (2) 5 levels for Enterprise now. *Why: the plan sheet says 5, the database allows 3.*
19. **D-F25-3 Self-hosted without a licence.** (1) Runs with Free limits ("community"). (2) 30-day Enterprise trial, then Free. *Why: first impression of on-prem evaluators.*
20. **D-F25-1 Prices.** (1) USD only, amounts set later as data. (2) Several currencies at launch. *Why: checkout cannot open until set.*

### Batch 5: Billing rules
21. **D-F25-2 Free workspace roles.** (1) Everyone on Free is an admin (like Linear). (2) Keep assigned roles. *Why: simplicity vs safety for small teams.*
22. **D-F25-4 Expired licence.** (1) 30 days of full use, then Free limits, data stays readable. (2) Read-only right away after grace. *Why: how hard we are on lapsed customers.*
23. **D-F25-5 Removed seats.** (1) No refund or credit for seats removed mid-term. (2) Credit against later charges. *Why: customer disputes.*
24. **D-F25-9 Issue cap counting.** (1) Archived issues do not count. (2) They count. *Why: lets Free users archive to stay under the cap.*
25. **D-F25-12 Overage.** (1) No pay-per-use; usage over limits is blocked or paused. (2) Metered overage billing. *Why: revenue vs bill-shock risk.*

### Batch 6: Security and identity
26. **D-F01-5 Linking accounts by email.** (1) Auto-link only for trusted sign-in providers or verified company domains, otherwise ask. (2) Always auto-link. (3) Always ask. *Why: wrong choice can let a rogue provider take over accounts.*
27. **D-F01-4 Emergency login for self-hosted.** (1) One-time link from the command line, off by default. (2) None. *Why: if the company sign-in service dies the install is locked out.*
28. **D-F01-8 IP allow-list and API keys.** (1) Applies to API keys too. (2) Browser logins only. *Why: strict rules can break CI robots.*
29. **D-F02-6 Customer admins.** (1) They can invite normal users only; staff must promote. (2) They can create other admins. *Why: customer-company takeover vs support load.*
30. **D-F02-9 Custom roles per customer company.** (1) None, roles are shared workspace-wide. (2) Each company has its own roles. *Why: in a shared workspace one company sees another's role names.*

### Batch 7: Workspaces and customers
31. **D-F03-4 Who can create workspaces on the hosted product.** (1) Any signed-up user via a flag. (2) Only us. *Why: self-service signup needs onboarding.*
32. **D-F14-7 Customer admins inviting.** (1) Only emails on the company's verified domains. (2) Anyone. *Why: consultants blocked vs outsiders pulled in.*
33. **D-F14-5 CRM sync.** (1) CSV import plus API at launch, Salesforce/HubSpot later. (2) Native connectors at launch. *Why: sales demos.*
34. **D-F10-3 Roadmap shared with customers.** (1) A customer sees every project marked customer-visible. (2) Choose projects per customer company. *Why: company A could see work meant for B.*
35. **D-F23-4 Dashboards in the customer portal.** (1) Not at launch. (2) Yes. *Why: extra portal UI and safety checks.*

### Batch 8: Support desk behaviour
36. **D-F13-3 Publishing KB articles.** (1) Review optional, teams can require it. (2) Always required. (3) Never. *Why: speed vs quality.*
37. **D-F16-2 Reply sender name.** (1) Support address. (2) Agent first name. *Why: customers see this; names leak staff identity.*
38. **D-F16-7 Gmail / Microsoft 365 mailboxes.** (1) Not at launch; use forwarding or IMAP. (2) Direct connection. *Why: Microsoft 365 customers need workarounds.*
39. **D-F15-1 Canceled tickets and SLA.** (1) Not counted in compliance. (2) Counted as met. *Why: SLA numbers shown to customers.*
40. **D-F17-3 SLA breach and quiet hours.** (1) Breach alerts still sound at night. (2) Respect quiet hours. *Why: 3 a.m. alerts vs late response.*

### Batch 9: Everyday behaviour and chat tools
41. **D-F04-7 Deleting an issue with sub-issues.** (1) Sub-issues stay, detached; dialog offers delete-all. (2) Delete all by default. (3) Block. *Why: data loss surprises.*
42. **D-F20-2 Slack reply into an issue.** (1) Becomes an internal comment. (2) External comment visible to customers. *Why: leak risk.*
43. **D-F19-7 Webhook auto-disable.** (1) After 5 failed deliveries, adjustable 3-20. (2) 10. *Why: owners get silent outages or noisy disables.*
44. **D-F20-1 Slack/Teams app.** (1) One Draqen app, workspaces install it; own app allowed on-prem. (2) Every customer brings its own app. *Why: onboarding friction.*
45. **D-F21-3 Jira Server/Data Center import.** (1) File export only. (2) Also live connection. *Why: big enterprise migration segment.*

### Batch 10: Sync, API and docs
46. **D-F21-11 Two-way Jira/Linear sync.** (1) Ready at launch, enabled for us first. (2) Not at launch. *Why: risks sync loops; supports our cutover.*
47. **D-F28-2 AI assistant connections (MCP).** (1) Pre-registered app plus API keys; self-registration built but off. (2) Self-registration on. *Why: ease vs admin approval work.*
48. **D-F28-3 Public API docs.** (1) Guides and static reference public, try-it console behind login. (2) All behind login. *Why: SDKs ship the spec anyway.*
49. **D-F28-6 Deprecation notice.** (1) 180 days and 2 releases. (2) 2 releases. *Why: a promise to integrators.*

### Batch 11: Analytics, privacy and language
50. **D-F23-1 Wall displays (TV mode).** (1) Public wall shows customer-safe data only; internal walls need a kiosk login. (2) Allow internal numbers by link. *Why: URL leak risk.*
51. **D-F23-9 Logged time per person.** (1) Visible to anyone who can see team analytics. (2) Own time only. *Why: privacy rules in some countries.*
52. **D-F24-2 Translation allowance.** (1) Plus 1M and Enterprise 10M characters per month; own endpoints free. (2) Count all. (3) Unlimited. *Why: cost and margin.*
53. **D-F24-5 Opt out of external translation.** (1) Workspace toggle only. (2) Flag per security level or customer. *Why: regulated customers.*
54. **D-F22-2 Syslog SIEM export.** (1) After launch. (2) At launch. *Why: Enterprise security teams.*

### Batch 12: Languages
55. **D-i18n-2 Languages.** (1) English at launch; es, de, fr, pt-BR in phase 2; Arabic in phase 3. (2) More at launch. *Why: translation cost and RTL work.*

Coverage: 55 questions cover all 58 ASK items (D-ci-5 is asked with D-F12-5, D-ci-7 with D-F27-10, D-test-10 with D-ci-6). Batches 10 and 12 have fewer than five questions; merge them into the last session.

## 4. DEFAULT items (technical, accepted)

These are not for the owner. Engineers may revisit when the "impact if wrong" materialises.

| ID | Source | Question | Options | Recommended default (used in docs) | Impact if wrong | Class |
|---|---|---|---|---|---|---|
| D-F00-1 | F00 | Migration tool | (a) `goose` library wrapped by our runner (module folders, phases, checksums), (b) `atlas`, (c) fully custom | (a) own thin runner modelled on goose semantics, with its own `platform.schema_migrations`; SQL files stay goose-compatible (`-- +goose Up/Down`) so switching is cheap | Re-tooling cost of a few days; files unaffected | DEFAULT |
| D-F00-2 | F00 | Runtime OpenAPI request validation in prod | on everywhere (lazy per route) / dev+test only | on everywhere with kill switch `platform.request_validation` | Slight CPU and cold-start cost if off is needed later; security gap if validation off by default | DEFAULT |
| D-F00-3 | F00 | pgx exec mode on `neon` and `rds-proxy` | `Exec` (unnamed), `CacheDescribe`, `SimpleProtocol` | `Exec` for neon, `CacheDescribe` for rds-proxy (Phase 0 spike verifies pinning/latency) | Higher latency or pinned RDS Proxy connections; one-line change per mode | DEFAULT |
| D-F00-4 | F00 | Who implements the authz engine | F00 (platform) with 01 supplying `SnapshotLoader`, or 01 entirely | F00 implements resolution; 01 owns data, CRUD and snapshot loading | If 01 insists on owning it, move `authz/` package ownership (code unchanged) | DEFAULT |
| D-F00-5 | F00 | Limiter store failure policy | fail open 5 min / fail closed | fail open (authenticated), fail closed for unauthenticated writes | Abuse window of up to 5 min vs availability loss on store outage | DEFAULT; **superseded (batch 5, U19): F19 RULE-47 and owner batch 18 R2-X6 are binding: fail open for authenticated traffic for at most 60 s with the `ratelimit.store_failopen` metric, then 50 percent of the limits; unauthenticated traffic fails closed for every method** |
| D-F00-6 | F00 | `jobs.dispatched_at` column for SQS mode | add column (request to 06) / dispatch only after commit (lossy) / write outbox rows for jobs | add column + `tick-jobs` republisher | Without it a crash between commit and send delays jobs until the next full sweep (needs `created_at` scan) | DEFAULT |
| D-F00-7 | F00 | Worker identity member type | always `internal` / replay originating member type | always `internal` (01 3.0.1); user-originated checks happen before enqueue | If replayed, customer-triggered flows could wrongly lose rights; chosen default is safer | DEFAULT |
| D-F00-8 | F00 | Cross-instance caches (authz, entitlements, settings) invalidation | TTL only / TTL + `events-config` consumer + request-time version read | version read per request for authz, TTL 30-60 s for the rest, consumer invalidation as accelerator | Stale reads up to TTL for non-authz caches | DEFAULT |
| D-F00-9 | F00 | Custom APIGW converter vs `aws-lambda-go-api-proxy` | own 150-line converter / library | own (binary size, fewer deps, tested goldens) | Slightly more code to maintain | DEFAULT |
| D-F01-1 | F01 | Authorizer as separate Lambda or inline middleware | (a) Lambda authorizer (ADR-011) annotate-only; (b) inline only | (a) with CDK switch to (b) | (a) adds one invocation per cache miss; switching later is config only | DEFAULT |
| D-F01-2 | F01 | Draqen-signed tokens for local/magic/SAML/OIDC browser sessions: JWT access + opaque refresh vs opaque both | JWT EdDSA 15 min + rotating refresh / opaque with DB lookup each request | JWT + refresh | opaque makes revocation instant but costs a DB hit per request | DEFAULT |
| D-F01-3 | F01 | Standalone refresh token storage | IndexedDB / memory only (re-login on reload) / HttpOnly cookie (needs cookie API, breaks bearer-only rule) | IndexedDB with rotation + reuse detection | memory-only is safer but PWA users re-login constantly; XSS could steal the refresh token | DEFAULT |
| D-F01-6 | F01 | SAML library | `russellhaering/gosaml2`+`goxmldsig` / `crewjam/saml` / own | gosaml2 + goxmldsig with our validation layer and the corpus test | wrong choice costs a rewrite of `internal/auth/saml/` only | DEFAULT |
| D-F01-7 | F01 | API key `admin` scope semantics | admin implies write+read / independent | admin implies write and read (hierarchical) | independent scopes surprise integrators; hierarchical is Linear's behaviour | DEFAULT |
| D-F01-9 | F01 | Passkeys/WebAuthn for local realm | at launch / later | later (TOTP + recovery now; Firebase/IdP provide WebAuthn) | late add is additive (new `auth_factors` table) | DEFAULT |
| D-F01-10 | F01 | Revoking a Firebase session also revokes it at Firebase (Admin SDK `revokeRefreshTokens`) | yes / no | no (Draqen denies by `session_key`; host sign-out remains the host's job) | with "no", the user stays signed in to the host app elsewhere; needs a service account per realm if "yes" | DEFAULT |
| D-F01-11 | F01 | Where integration "connected accounts" (Slack, Git) list comes from | 06 endpoint `GET /v1/me/integration-accounts` consumed / duplicate in F01 | consumed from 06 UI/API, section hidden if absent | UI gap if 06 does not ship it; one-line fix | DEFAULT |
| D-F02-1 | F02 | Draft scope and partial publish | (a) single workspace-wide roles draft, publish all or a chosen subset of roles (default); (b) one draft per role. | (a) as marked (default) | (b) is simpler to reason about but cross-role edits (clone + override) become multi-step; switching later changes `config_drafts` subject semantics. | DEFAULT |
| D-F02-2 | F02 | Bulk CSV size and processing | (a) 500 rows, client-parsed JSON, partial success (default); (b) async file upload job up to 10k rows. | (a) as marked (default) | (b) needs file storage and a job UI; 500 covers launch customers; raising the limit is a policy value. | DEFAULT |
| D-F02-3 | F02 | Guest defaults | (a) default expiry 30 d, max 90 d, extend by editing `expires_at` while active (default); (b) allow expired guests to be reactivated for 30 d. | (a) as marked (default) | re-invites vs support load. | DEFAULT |
| D-F02-4 | F02 | Ownership transfer flow | (a) immediate with fresh auth + typed email, email notice to both (default); (b) two-step with acceptance by the new owner within 7 d. | (a) as marked (default) | (b) is safer for mis-typed targets but needs a pending state table. | DEFAULT |
| D-F02-5 | F02 | View-as token | (a) signed short-lived JWT-like token bound to a server session row (default); (b) opaque token only. | (a) as marked (default) | (a) enables stateless verification plus revocation by session lookup (5 s cache); (b) simpler but every request hits the DB. | DEFAULT |
| D-F02-7 | F02 | Approver escalation rule | (a) approver may grant only roles whose allow-set is a subset of their own at that scope (default); (b) any holder of `access.request.review` may grant any non-admin role. | (a) as marked (default) | (b) lets a Dev lead grant Support lead rights. | DEFAULT |
| D-F02-8 | F02 | Organisation creation path | (a) workspace Owner creates organisations through a SECURITY DEFINER function in cross-company mode (default); (b) instance admin only (01 §3.11 text). | (a) as marked (default) | (b) forces a support round-trip per new company. Needs 01 to confirm the function. | DEFAULT |
| D-F02-10 | F02 | Access review item decisions execute actions | (a) `revoke` executes immediately (default, audited); (b) revoke only records intent and creates a task. | (a) as marked (default) | (b) slower remediation, simpler permissions. | DEFAULT |
| D-F02-11 | F02 | Seat check on invitation | (a) warn at send, block at accept (default); (b) block at send. | (a) as marked (default) | (b) prevents unusable invites but fails when another member is suspended meanwhile. | DEFAULT |
| D-F03-1 | F03 | Where sub-team inheritance toggles live (03 D-wfc-6 says `teams.inherit_flags`, 01 3.12.1 and its migration say registry keys `team.inherit.*` and no column) | registry keys (01) / jsonb column (03) | Registry keys `team.inherit.*` (01 is the schema owner and its migration is later); 03 resolver text changes to read keys | If column chosen, add 01 migration + change resolver `teamInherits`; API shape unchanged | DEFAULT |
| D-F03-3 | F03 | Slug change keeps old slug as redirect? | no / alias for 30 days | No redirect; 1 change per 24 h; warn | Broken bookmarks/integrations; alias table later (additive) | DEFAULT |
| D-F03-6 | F03 | Regional PUT with business hours: atomic across 05 or sequential | atomic (in-process call, one tx) / sequential with partial-success message | Sequential (05 is its own module, API call), error text if second fails | Admin sees partial save; make atomic when 05 exposes a tx-scoped function | DEFAULT |
| D-F03-7 | F03 | Blueprint registry URL: allow any https host or allow-list | any with SSRF guard / allow-list only | Any https with SSRF guard; optional allow-list | Allow-list-only is safer for on-prem; flip default via instance setting | DEFAULT |
| D-F03-8 | F03 | Team archive `move`: synchronous for small teams | always job / sync under 500 issues | Always job (consistent UX, resumable) | Slight delay for tiny teams | DEFAULT |
| D-F03-9 | F03 | Restoring an archived team: bring moved issues back | no / optional undo within 7 days | No (restore flips flag only) | Support requests; add journal-based undo later | DEFAULT |
| D-F03-10 | F03 | Who may create custom blueprints on Pro | `blueprint_custom` from Pro (per catalogue) / Plus | Pro (catalogue value) | Commercial only | DEFAULT |
| D-F04-1 | F04 | Feature IDs of the fields/config and views units are not fixed | name by module vs by number | module names; only F06 numbered per brief | doc cross-references need renaming only | DEFAULT |
| D-F04-2 | F04 | Who owns `GET /v1/issues` and `/issues/query` handlers | F04 (entity shape) with views unit owning the compiler vs views unit owning both | F04 owns handlers and registry; compiler behind `filter.Compiler` interface | duplicate route definitions in `contract/` if views also declares them (CI merge tool rejects duplicates) | DEFAULT |
| D-F04-3 | F04 | Issue types and rules written directly or through config drafts (03 `config_drafts`) | direct with `version`; or draft/publish for domain `workflow` | direct (types do not break existing issues; archive instead of delete) | admins on Plus+ may expect draft/publish; add later by routing writes into the workflow draft | DEFAULT |
| D-F04-4 | F04 | Gate override transport | `gate_override` in PATCH body vs only `POST /issues/{id}/gate-override` (permissions catalogue) | body field on PATCH/batch/move, F06 route is a thin wrapper that calls the same service | one extra endpoint if body field rejected | DEFAULT |
| D-F04-5 | F04 | Where "hours" estimates live | `estimate_points` numeric vs `original_estimate_s` | `estimate_points` holds hours when scale = `hours`; seconds fields remain time-tracking | reports mixing scales need `estimates.scale` at read time | DEFAULT |
| D-F04-6 | F04 | Assignees of a moved issue who cannot see a private target team | keep vs remove | keep unless the target team is private and the assignee cannot see it, then remove with event | stale assignees on private teams if wrong | DEFAULT |
| D-F04-8 | F04 | Default status for creation when team has triage enabled | workflow default (`is_default`) vs always triage for non-staff | workflow default; intake channels pass triage status explicitly | staff-created issues skip triage queue as in Linear | DEFAULT |
| D-F04-9 | F04 | Public API may create with client `id` | allow UUIDv7 client ids vs server-only | allow (optimistic UI, idempotency) with time-window sanity check (id timestamp within ±24 h) | collisions guarded by PK + payload hash | DEFAULT |
| D-F04-10 | F04 | Similar issues include closed by default | open only vs all | open only; `include_closed` opt-in | hints may miss recently closed duplicates | DEFAULT |
| D-F05-1 | F05 | Conflict key for rich-text saves | per-issue `version` / per-field etag / CRDT | per-field etag (no schema change, no false conflicts) | Switching to CRDT later changes PUT contract only | DEFAULT |
| D-F05-2 | F05 | Upload method | single presigned PUT <= 25 MiB / multipart for large | single PUT; multipart when instance cap raised > 25 MiB | Large file customers hit limit sooner | DEFAULT |
| D-F05-3 | F05 | Customer download while scan pending | block / allow | block for customers, warn staff | Support friction on slow scanner | DEFAULT |
| D-F05-4 | F05 | Max comments per issue | none / 5 000 soft cap | soft cap 5 000 (422 `limit_reached` with admin override) | Pathological threads slow list | DEFAULT |
| D-F05-5 | F05 | Shortcut to focus composer | `C`(conflicts with create) / `R` reply / none | `R` when a comment focused, `Mod+Shift+Enter` not used; composer focus via click or `Tab` | Shortcut doc update | DEFAULT |
| D-F05-6 | F05 | Hidden-mention in external comment | block / warn+ack / allow silently | warn + acknowledge, plain-text rendering | Leak of internal user names if ack ignored | DEFAULT |
| D-F05-7 | F05 | Edit window applies to admins | yes / no | no (non-authors with unconditional atom bypass) | Compliance orgs may want strict | DEFAULT |
| D-F05-8 | F05 | Inline comments visible to customers | yes / no | no (internal only) | Feature split if customers need review comments | DEFAULT |
| D-F05-9 | F05 | Blocked extension list | strict list / allow-all with scan | strict launch list + workspace extras | Legit `.jar`/`.app` blocked | DEFAULT |
| D-F05-10 | F05 | Checklist convert leaves tombstone | tombstone / delete | tombstone showing key | Visual clutter | DEFAULT |
| D-F06-1 | F06 | Where does the gate evaluator code live (03 says "owned by 06")? | F06 `internal/gates` / 06 | F06 owns code and evaluator; 06 owns `gate_types` table, seeds, entitlement registry, `gate.failed` consumers | Moving it later is a package rename; interfaces unchanged | DEFAULT |
| D-F06-2 | F06 | Are field definitions part of the `fields` draft? | in draft (03 5.4) / immediate | Immediate (inert until configured); draft carries configs + backfills | If drafts must include defs, add `custom_fields` to the doc and apply in the same tx; moderate | DEFAULT |
| D-F06-3 | F06 | Issue type edits through draft/publish? | draft / immediate | Immediate (02 3.2 says "go through draft" but 03 has no `issue_types` domain) | Adding a domain needs new `config_drafts.domain` value (R23) | DEFAULT |
| D-F06-4 | F06 | `team_issue_types` and `status_visibility`: in the workflow draft or immediate endpoints? | draft (03 5.4) / immediate | Immediate with rebind mapping job | Draft-carried would let admins stage team rollout; larger apply step | DEFAULT |
| D-F06-5 | F06 | Meaning of `customer_editable='until_triaged'` | status category in (triage, backlog, unstarted) / not yet assigned / dedicated `triaged_at` | category in (triage, backlog, unstarted) | Customers may edit longer/shorter than intended; one-line change | DEFAULT |
| D-F06-7 | F06 | Build `POST /v1/issues/{id}/gate-override` from the catalogue? | separate endpoint / `gate_override` field on PATCH | PATCH field (atomic with the change; no half state) | Endpoint can be added later as sugar | DEFAULT |
| D-F06-8 | F06 | Publish with backfill: wait for jobs (202 + continuation) or publish first and backfill after | wait / publish-first | wait (no window where existing issues violate the new rule) | Slower publish for big workspaces; publish-first risks failing edits | DEFAULT |
| D-F06-9 | F06 | Live preview resolver: server round trip or TS port | server / TS port with golden vectors | TS port + vectors (instant preview, ADR-012) | Two implementations to keep equal; vectors guard it | DEFAULT |
| D-F06-10 | F06 | Requirement failures reported as a pseudo gate (`gate_id` zero, `gate_type=field_requirement`) | pseudo gate / separate `extensions.requirements` | pseudo gate (one prompt flow in UI) | Clients must special-case zero id; documented | DEFAULT |
| D-F06-11 | F06 | Does `on_transition` apply on create when the created status matches? | yes / no | yes (entering counts) | Importer/API creating directly into Done must pass or bypass; documented | DEFAULT |
| D-F07-1 | F07 | Text operator for strings: `f:v` | (a) containsIgnoreCase, (b) eq | (a) contains-ignore-case; `=` for exact; `.starts/.ends/.eqi/.contains` modifiers | Users expecting exact match get extra rows; cheap to flip because grammar is versioned (`ql:1`) but saved texts are re-derived from AST, so no data migration | DEFAULT |
| D-F07-2 | F07 | Null semantics of `neq/nin/notContains` | (a) include NULL (null-safe), (b) SQL default (exclude NULL) | (a) include NULL (matches "everything except X" intuition; `assignee neq me` includes unassigned) | Counts differ from Linear for `neq` on nullable fields; fix = flip compiler/evaluator in one place, conformance cases updated | DEFAULT |
| D-F07-3 | F07 | Prefix `f ` in command menu | (a) favorites, (b) filters/features | (a) favorites (own) | Muscle memory mismatch with `ui/shell.md`; one provider swap | DEFAULT |
| D-F07-4 | F07 | How text names map to users/labels | (a) nested `name` comparators resolved to ids on save, (b) store ids only, (c) names only | (a): text/AST keep names while editing, UI resolves to ids at save and prints names from the registry | Renamed labels/users in old saved views if stored as names (mitigated by resolve-on-save); ambiguity between homonymous users | DEFAULT |
| D-F07-5 | F07 | Entity types for saved views | (a) `issue,project,customer`, (b) add `document`, `cycle`, `release` now | (a) as in 04; extensible CHECK | Later docs/cycles views need a 04 migration + registry entries only | DEFAULT |
| D-F07-6 | F07 | Comment weight in relevance | 0.6 of title/body score vs equal | 0.6 | Relevance feel; tunable constant without migration | DEFAULT |
| D-F07-7 | F07 | Top-level `OR` rewrite to `UNION` | (a) plain OR + candidate cap, (b) union branches | (a); revisit with perf data (counter `filter_refine_warnings_total`) | Some OR views slower than ideal at 1M issues; rewrite is an internal compiler change | DEFAULT |
| D-F07-8 | F07 | Snippet marker transport | (a) control chars + server escape, (b) HTML from `ts_headline` | (a) | XSS risk if (b) chosen carelessly; (a) is safe | DEFAULT |
| D-F07-9 | F07 | Search engine at scale | (a) Postgres FTS+trigram now, (b) OpenSearch | (a) behind `Searcher` interface (ADR-001) | If p95 > 200 ms at 1M issues + 10M comments, implement the OpenSearch engine; interface and ranking tiers unchanged | DEFAULT |
| D-F07-10 | F07 | FTS language config | (a) `simple` (no stemming, language-neutral), (b) per-workspace regconfig | (a) per 02 D-issues-2 | No stemming (`running` does not match `run`); trigram softens for titles; per-language config later needs regenerate of generated columns | DEFAULT |
| D-F07-11 | F07 | Subscription detection | (a) event-driven plus 5-min poll safety net, (b) poll only | (a) | Poll-only delays notifications to <= 5 min; flag `f07.matcher_events` allows fallback | DEFAULT |
| D-F07-12 | F07 | Customers creating views | (a) no (`view.create` internal), (b) personal views allowed | (a) (matrix already internal-only) | Portal users cannot save filters; add atom grant later | DEFAULT |
| D-F08-1 | F08 | Where does a user's per-view display override live? | (a) new table `saved_view_user_state` (b) JSON map inside `user_prefs` | (a) | (b) bloats the hot `GET /v1/me` payload and breaks per-view realtime; migrating later needs a backfill | DEFAULT |
| D-F08-2 | F08 | Undo scope | (a) per-session stack + server undo entries (b) server-only history | (a) | (b) adds latency to every undo; (a) loses the stack on reload (server undo still works from the toast only within the session) | DEFAULT |
| D-F08-3 | F08 | Cross-group drag with multi-valued groups (label, component) | (a) not accepted (b) swap source/target value (c) add target value | (a) | Users may expect to retag by dragging; (b)/(c) are additive later without schema change | DEFAULT |
| D-F08-4 | F08 | Group by assignee with multi-assignee issues | (a) primary only (b) issue appears in every assignee group | (a) | (b) changes counts and breaks the single-owner drag semantics; revisit after usage data | DEFAULT |
| D-F08-5 | F08 | Selection cap and chunking | (a) 5,000 cap, chunks of 250 (b) unlimited with a server-side "apply to filter" job | (a) | Very large cleanups need several rounds; (b) needs a new job kind and audit rules | DEFAULT |
| D-F08-6 | F08 | WIP enforcement location | (a) UI policy only, soft/hard per setting (b) server-enforced in gates | (a) | API and automation can exceed limits (b) would need a `wip` gate type in 03/06 | DEFAULT |
| D-F08-7 | F08 | Timeline and graph at launch | (a) both ship (flag-protected) (b) timeline only, graph post-launch | (a) | Extra 2 units of effort; if cut, the layout toggle hides them with the flags and nothing else changes | DEFAULT |
| D-F08-8 | F08 | Row heights | (a) 32/44 px (b) 36/48 px | (a) | Pure token change in `densityTokens.ts` | DEFAULT |
| D-F08-9 | F08 | Where new issues appear in manual order | (a) top of team order (b) bottom | (a) (R-F08-3d; matches Linear's behaviour of newest first in manual lists) | Creator surprise; one-line change in the issues create path | DEFAULT |
| D-F08-10 | F08 | Peek width persistence | (a) local storage per user/workspace (b) `user_prefs` column | (a) | Cross-device inconsistency only | DEFAULT |
| D-F09-1 | F09 | Favorites source of truth vs `shell_layout.pinned` of type `issue` | (a) `favorites` table is the only store, `pinned` carries only `saved_view_pin`; (b) both | (a); `pinned[].type='issue'` is accepted for backward compatibility but ignored | UI shows two pinned lists; small migration to merge | DEFAULT |
| D-F09-2 | F09 | Does snooze pause the triage SLA clock? | (a) no, admin can add a pause rule on `triage_state='snoozed'`; (b) always pause | (a) | SLA numbers of triage differ from team expectations; fix by a pause rule, no code change | DEFAULT |
| D-F09-3 | F09 | Role layout/home default when a user has several roles | (a) first role of `authz.RolesOf` by precedence; (b) union/merge; (c) admin picks a primary role | (a) | Users with several roles may see another role's default; switch to (c) needs a column | DEFAULT |
| D-F09-4 | F09 | Subscribed tab at > 20k subscriptions | (a) default open-only plus 14-day closed window; (b) denormalise `issue_subscribers.issue_updated_at` (02) for keyset | (a) | Slow query for extreme subscribers; (b) costs a trigger on every issue update | DEFAULT |
| D-F09-5 | F09 | Duplicate inside triage when `workflow.duplicate_behavior` is `off` or `link_only` | (a) always move to the duplicate-target status so the issue leaves triage; (b) leave status, only triage_state changes | (a) (RULE-12) | Teams with `off` see status moves they did not expect; (b) leaves issues stuck in a triage-category status | DEFAULT |
| D-F09-6 | F09 | Offer `triage.decline` as a rule action | (a) not in v1; (b) yes with mandatory reason | (a) | Customers get automated declines only after a later release; no data impact | DEFAULT |
| D-F09-7 | F09 | Where per-user tab/home state lives | (a) two new `user_prefs` jsonb columns (requested); (b) new tables `my_issue_tab_state`, `home_layouts` | (a) | If 03 refuses, move to (b): same JSON schemas, extra migration | DEFAULT |
| D-F09-8 | F09 | Shortcut for Home edit mode | `E` (proposed) / none (menu only) | `E` as `M` source in 08 | Conflict with an issue-level key; remove binding, keep menu and command menu entry | DEFAULT |
| D-F09-9 | F09 | Who sees the triage queue | (a) any internal member with `triage.queue.read` (Linear-like); (b) only holders of `issue.triage` | (a) | Viewers can read items they cannot act on; (b) is a one-line grant change in the addendum | DEFAULT |
| D-F10-1 | F10 | Who may create a project spanning several teams? | (a) `project.create` on workspace or on at least one team and read on all; (b) on every team | (a) | (b) is stricter: change check in `Create`; no schema impact | DEFAULT |
| D-F10-2 | F10 | Template issues limit and sync vs job | (a) <= 100 issues synchronous in one tx; (b) job for > 25 | (a) | large templates slow: switch to job and 202 response, contract change | DEFAULT |
| D-F10-4 | F10 | Slug redirects after rename | (a) none (ids resolve); (b) `project_slug_history` table | (a) | old bookmarks 404 after slug edit; slug is rarely edited | DEFAULT |
| D-F10-5 | F10 | Required custom fields on projects | (a) not supported in v1; (b) per-field required flag | (a) | users ask for it; add `required` to project defs later (additive) | DEFAULT |
| D-F10-6 | F10 | Roadmap PNG | (a) client-side render + server authorisation ticket; (b) server rendering with headless Chromium | (a) | large roadmaps render inconsistently across browsers; (b) adds infra | DEFAULT |
| D-F10-7 | F10 | Reminder cadence source | (a) rule created from template (disabled) and the workspace setting is only default for new templates; (b) setting drives a built-in job | (a) | admin confusion between setting and rule; documented in settings help | DEFAULT |
| D-F10-8 | F10 | Primary team for rule delegation on multi-team projects | (a) leads of any team of the project, setting read from primary team; (b) setting must be on for every team | (a) | a lead from a team that disabled delegation could manage rules on the project | DEFAULT |
| D-F10-9 | F10 | Synced (imported) projects field locking | (a) lock name/status/dates with `force` escape; (b) never lock | (a) | importer resync overwrites local edits if (b) | DEFAULT |
| D-F11-1 | F11 | What is a release "pipeline" for the plan limit? | (a) distinct scope (team/project/workspace) with >= 1 release; (b) each version; (c) separate `release_pipelines` table users create | (a) | (b) would make the limit trivially hit; (c) needs a new table and UI; switching later changes counting query only | DEFAULT |
| D-F11-2 | F11 | Does creating the `releases` artefact emit `release.created`? | (a) no, `release.updated` with changed `notes_artefact`; (b) emit `release.created` for the artefact and rename version events | (a) | webhook consumers may expect creation signal; additive to switch | DEFAULT |
| D-F11-3 | F11 | Capacity "planned" for multi-assignee issues | (a) primary assignee only; (b) split equally; (c) full to each | (a) | over/under-capacity warnings differ; formula isolated in one function | DEFAULT |
| D-F11-4 | F11 | Version delete with links | (a) hard-remove links, warn in UI; (b) block delete while linked; (c) soft-delete links | (a) | accidental loss of fix-version history; mitigated by archive as primary flow and 30-day trash of the version only | DEFAULT |
| D-F11-5 | F11 | Letter shortcuts for release actions | (a) command menu only; (b) `G R` releases | (a) | `G R` absent in `08-keyboard-shortcuts.md`; adding later is trivial | DEFAULT |
| D-F11-6 | F11 | Rollover action "backlog" | (a) clears `cycle_id`, status unchanged; (b) also moves started issues back to a backlog status | (a) | (b) would conflict with workflow transition rules/gates | DEFAULT |
| D-F11-7 | F11 | Auto-complete when `auto_rollover=false` | (a) still completes, issues `keep`; (b) leave cycle open for manual complete | (a) | (b) leaves stuck cycles and breaks velocity data | DEFAULT |
| D-F11-8 | F11 | Cycle review doc creation at complete | (a) default on (checkbox), created in same tx; (b) manual only | (a) | extra doc rows for teams that do not use it; checkbox mitigates | DEFAULT |
| D-F11-9 | F11 | Team timezone source | (a) `regional.timezone` team setting falling back to workspace; (b) new `teams.timezone` column | (a) | DB column request otherwise; both resolve through the same helper | DEFAULT |
| D-F12-1 | F12 | Transport for state download | (a) REST gzip `GET /ydoc` + WS for live; (b) everything over WS frames | (a): cheaper (no per-frame APIGW message), gzip, simpler resume | (b) costs ~200 messages per big-doc join; switching is client + one endpoint | DEFAULT |
| D-F12-2 | F12 | Awareness cost control | (a) adaptive `awareness_ms` by room size, viewers' cursors dropped at E>10; (b) fixed 100 ms; (c) no cursors above 10 peers | (a) | (b) multiplies message cost x5-10; (c) loses the "presence cursors" promise for big rooms | DEFAULT |
| D-F12-3 | F12 | Frame encoding | (a) JSON text + base64; (b) binary frames (APIGW delivers base64 to Lambda anyway) | (a) readable, routable by `$request.body.t` | (b) saves ~0% on APIGW (still base64 to Lambda) and breaks route selection | DEFAULT |
| D-F12-4 | F12 | Folders | (a) explicit `documents.is_folder` column (request R-F12-12); (b) derive from empty content | (a) | (b) ambiguous with new empty docs; migration to (a) is additive | DEFAULT |
| D-F12-6 | F12 | Join cap on viewers | 100 default vs 250 | 100 (`docs.collab.max_viewers`) | cost and fan-out latency; setting only | DEFAULT |
| D-F12-7 | F12 | Compaction runtime for Lambda cold start (Node container image) | (a) separate Node Lambda; (b) Rust `yrs` WASM in Go (D-plan-1 b) | (a) | (b) removes Node but higher build risk; interface `Compactor` isolates | DEFAULT |
| D-F12-8 | F12 | Document comments reactions | wait for 02 `reactions.target_type` extension vs implement without | without (UI hides) | none until 02 accepts | DEFAULT |
| D-F12-9 | F12 | Mobile editing | full editing vs read + comment only | full editing (touch) with collab | mobile perf of Yjs awareness; setting-free toggle in UI if needed | DEFAULT |
| D-F12-10 | F12 | Docs search freshness | content search index uses `content_text` from last compaction (up to 5 min stale while editing) vs forcing compaction | stale is acceptable; compaction every 200 updates | users searching live-edited text may miss it for minutes | DEFAULT |
| D-F12-11 | F12 | Share links for documents in v1 | include (guest, read-only) vs drop | include (data model supports; P04.2 allows guest-only) | small extra UI/API; can be cut without schema change | DEFAULT |
| D-F12-12 | F12 | Auto-correct invalid nodes inside Yjs (write a corrective update) | no (sanitise JSON only) vs yes | no | malicious/odd nodes remain in the Yjs state but are invisible in strict editors | DEFAULT |
| D-F13-2 | F13 | Custom domain certificates | (a) CloudFront SaaS Manager multi-tenant distributions with managed ACM certs, (b) own ACME + shared distribution, (c) customers bring their own cert | (a) | (b) adds a cert-issuance service (about 1 L unit); region/account availability of SaaS Manager must be confirmed in the infra spike | DEFAULT |
| D-F13-4 | F13 | Category translations | (a) per-language category rows in groups; translation article keeps source category until sibling exists, (b) single language-agnostic category with translated names jsonb | (a) (matches 04 schema) | (b) needs 04 schema change | DEFAULT |
| D-F13-5 | F13 | FTS for CJK/Thai | (a) `simple` config + trigram only at launch, (b) pg_bigm/pgroonga extension, (c) external search | (a) | poor recall for CJK until (b); extension availability on RDS limits (b) | DEFAULT |
| D-F13-6 | F13 | Archived tier in scopes | (a) keep scope rows, UI marks archived; articles stay visible to those customers, (b) remove scope rows (articles become visible to all), (c) block archiving while scoped | (a) | (b) would silently widen visibility (security risk), so never default | DEFAULT |
| D-F13-7 | F13 | Unique viewers accuracy | (a) approximate per drain batch, (b) exact via per-day session set (extra table or Redis HLL) | (a) | analytics overcount; acceptable for v1 | DEFAULT |
| D-F13-8 | F13 | Stats flush cadence | (a) every 60 s via existing 1-min tick, (b) 30 s (04 text) via dedicated scheduler | (a) | 30 s lag becomes 60 s; labelled "updated every minute" | DEFAULT |
| D-F13-9 | F13 | Public view counts source | (a) JS beacon (counts only JS-capable humans, undercounts crawlers), (b) CloudFront logs aggregated hourly (counts everything incl. bots) | (a) | (b) needs log pipeline (Athena); counts inflated by bots | DEFAULT |
| D-F13-10 | F13 | Hosting of images in public articles | (a) copy to public bucket at render, (b) signed URLs to private bucket | (a) | (b) breaks caching/SEO and leaks signed URLs in HTML | DEFAULT |
| D-F13-11 | F13 | Article comments | (a) none in v1, (b) enable `comments.target_type=kb_article` for customers | (a) | scope creep (moderation, spam) | DEFAULT |
| D-F14-1 | F14 | Two domain lists (05 `customer_domains` for email resolution, 01 `domain_join_rules` for auto-join; 01's text says 05 drops its table, 05 v0.4 keeps both, D-sd-16): how does the API present them? | (a) one `/domains` resource writing `customer_domains` and optionally the 01 rule in one tx; (b) two admin screens | (a) | (b) doubles admin steps and allows drift; (a) needs 01's `UpsertDomainJoinRule` (R-F14-10) | DEFAULT |
| D-F14-2 | F14 | Does an unverified, staff-entered domain map inbound email to a customer? | yes (staff-trusted) / only verified | yes; joining always needs verified | "only verified" delays onboarding; "yes" lets a staff typo route mail to the wrong customer (mitigated: unique domain per workspace, audit) | DEFAULT |
| D-F14-3 | F14 | Parent-domain matching (`eu.acme.com` -> `acme.com`) in `ResolveByEmail` | exact only / parent labels (max 4) | parent labels | exact-only leaves subdomain senders without an org; parent matching could attach a subsidiary to the parent (fix: register the subdomain) | DEFAULT |
| D-F14-4 | F14 | Health normalisation constants and meaning of "open escalations" (open issues with `sla_state in (at_risk, breached)`) | fixed / admin-tunable `signal_params` | admin-tunable (R-F14-7), defaults 5, 10, 3, 1.0 | fixed constants do not fit small and large accounts; tunable adds one column and a UI block | DEFAULT |
| D-F14-6 | F14 | Contact removal | detach membership (customer_id null) / suspend membership | detach | detached users still sign in and see own tickets; suspension is harsher and needs a 01 call (staff can still remove the account in Admin > Members) | DEFAULT |
| D-F14-8 | F14 | Should `own`-mode customers see an Organisation ticket tab? | no (follow mode) / read-only list | no | showing org tickets would contradict the mode the admin chose | DEFAULT |
| D-F14-9 | F14 | New shortcuts (`G U`, `Alt+N`, `Alt+1..8`, `G K`, `E`, `N`) | register / command menu only | register as proposals | conflicts with host shortcuts or Linear parity expectations | DEFAULT |
| D-F14-10 | F14 | FX history: only the current table (03 config versions keep old values); base change needs `confirm_rebase` | keep a rate history table / current only | current only | no historical revenue reports at past rates (04 rollups would need snapshots) | DEFAULT |
| D-F14-11 | F14 | Do declined requests count toward demand (05: "not deleted")? | count / exclude declined | count | excluding lowers the rank of requests the team decided against; counting keeps "customers asked for this" honest | DEFAULT |
| D-F14-13 | F14 | Merge needs states `running/undoing/failed` and extra item types (R-F14-3/4) | accept async job / one synchronous transaction | accept (async job) | a synchronous merge times out above ~20k rows and blocks the source for long | DEFAULT |
| D-F15-2 | F15 | Do pauses after breach move `due_at` and the after-breach anchor? | (a) no, anchored at `breached_at`, pauses logged `counted=false`; (b) yes, pauses extend everything | (a) | (b) makes `breached_at` unstable and lets "waiting" hide overdue time | DEFAULT |
| D-F15-3 | F15 | Policy without a `high_risk` step | (a) implicit 75 % at-risk (no actions); (b) never at risk | (a) | (b) leaves `issues.sla_state='at_risk'` and `IssueSLA/high_risk` unused unless admins configure it | DEFAULT |
| D-F15-4 | F15 | Tick implementation | (a) id-only claim (no locks) + SQS fan-out + per-timer lock; (b) claim `FOR UPDATE SKIP LOCKED` and process inline | (a) | (b) holds locks across the whole batch and scales worse in Lambda; (a) may enqueue duplicates (handled) | DEFAULT |
| D-F15-5 | F15 | Holiday presets | (a) bundled static lists for 12 countries (US, GB, DE, FR, ES, IT, NL, IN, AU, CA, BR, JP) refreshed each release plus ICS import; (b) live holiday API | (a) | (b) adds an external dependency and offline-install gaps; (a) can go stale between releases | DEFAULT |
| D-F15-7 | F15 | Lazy first-response start for staff-created tickets when a customer later replies | (a) start at that comment; (b) never | (a) | (b) tickets opened by agents on behalf of customers would never have a first-response target | DEFAULT |
| D-F15-8 | F15 | Customer due display when the timer is paused | (a) hide (null); (b) show last value | (a) | (b) shows a stale promise and leaks pause behaviour | DEFAULT |
| D-F15-9 | F15 | SLA for imported/synced open issues | (a) none, imports suppress `sla`; (b) offer "start SLA from now" in the importer | (a) | (b) needs importer UI and a backfill job; open imported tickets look "SLA-less" | DEFAULT |
| D-F15-10 | F15 | Overrides: maximum single extension | (a) 30 days (2,592,000 s); (b) unlimited | (a) | (b) allows effectively disabling SLAs through repeated extends without extra approval | DEFAULT |
| D-F15-11 | F15 | Concurrency columns (`issue_sla.version`, `sla_policies.version`) | (a) request both from 05 (Q-F15-1, Q-F15-2); (b) use `recomputed_at`/`updated_at` as ETag | (a) | (b) loses sub-millisecond conflicts and makes the `recomputed_at` ETag fragile | DEFAULT |
| D-F15-12 | F15 | Escalation `set_field` scope | (a) priority only (plus `run_rule` for anything else); (b) any field | (a) | (b) bypasses gate-aware rule engine semantics and complicates loop protection | DEFAULT |
| D-F16-1 | F16 | Where do email templates live? | (a) new `email_templates` table per team/event/language; (b) keep jsonb in 03 `branding.email_templates` | (a) new table, branding keeps only sender name/header/footer | (b) cannot express per-team overrides and per-language rows cleanly; (a) requires a one-off copy job | DEFAULT |
| D-F16-3 | F16 | Round-robin eligibility and storage | (a) next team member by user id with `queue_rr_state`; (b) load-based (fewest open); (c) presence/availability aware | (a) | (b)/(c) need availability data we do not have in v1 | DEFAULT |
| D-F16-4 | F16 | CSAT scale and visibility of comment to the agent | 1-5 stars only (05 5.6); agents see only own surveys when `own_only` | 1-5, as designed | Changing scale needs template migration | DEFAULT |
| D-F16-5 | F16 | Reply collision policy | warn only / hard-block second sender | warn with `send_anyway` (matches customers-support) | Hard block frustrates urgent replies | DEFAULT |
| D-F16-6 | F16 | CSAT reminder email if unanswered | none / one reminder after 3 days | none in v1 | Lower response rate; adding needs `csat_surveys.reminder_sent_at` and a job | DEFAULT |
| D-F16-8 | F16 | `unknown_sender_action='reject_silent'` storage status | store as `failed` with detail / new status `dropped_policy` | store with existing status `failed` + `status_detail='sender_policy'` (no schema change) | Reports mix policy drops with real failures; adding `dropped_policy` needs a 05 CHECK change | DEFAULT |
| D-F16-9 | F16 | Offline claim | allow queued optimistic claim / require connection | require connection | Queued claims can collide silently | DEFAULT |
| D-F16-10 | F16 | Customer language of outbound mail for stubs | workspace default / detect from first mail | workspace default, updated from contact locale once known | Wrong-language ack for first contact only | DEFAULT |
| D-F16-11 | F16 | Unsubscribe scope on ticket mail | per-address workspace suppression / per-ticket mute | notifications and CSAT: `email_suppressions` (reason `unsubscribe`, workspace scope); ticket conversation mail: per-ticket `issue_email_participants.is_muted` | Customers who unsubscribe from CSAT could expect to keep ticket replies; separation avoids losing support mail | DEFAULT |
| D-F17-1 | F17 | Wake-up source for the stream in Lambda mode | (a) poll `workspace_sync` every 750 ms per connection; (b) SNS/EventBridge fan-in to a Redis/ElastiCache pub-sub; (c) API Gateway WebSocket | (a); (b) behind the `Tailer.Wake` interface in container mode via LISTEN/NOTIFY | at > 2k concurrent users DB probe load grows; swap adapter, no contract change | DEFAULT |
| D-F17-2 | F17 | Email grace before sending | none / 120 s read-check / 10 min | 120 s with read-check, mandatory bypass | more or fewer emails for active users; setting `notify.email_grace_seconds` tunes | DEFAULT |
| D-F17-4 | F17 | One notification per source event per user vs one per type | merge (`also`) / separate rows | merge | UI shows one row where users may expect two; data kept in `also` | DEFAULT |
| D-F17-5 | F17 | Read-retention days | 60 (06 binding) / 90 (inbox.md and catalogue key note) | 60, setting `retention.notification_days` | small, tunable | DEFAULT |
| D-F17-6 | F17 | Delta packet carries entity `data` (ADR-012) vs ids only | data (visible fields) / ids + client refetch | data, with ids-only fallback via `types` allow-list per provider | payload size; provider can opt out | DEFAULT |
| D-F17-7 | F17 | Tombstone for lost access when the client never held the entity | emit / suppress | suppress `out_of_scope` (no leak) and emit `access_revoked` only for coarse-visible rows or via `resync_types` on Authz change | extra bootstrap after permission changes | DEFAULT |
| D-F17-8 | F17 | Push for customers | enable / email-only | email-only at launch; push cells hidden for customer members | customers may want portal push in Phase 3 | DEFAULT |
| D-F18-3 | F18 | Stop-processing semantics | (a) applies only when the rule reached an action; (b) whenever conditions passed or not | (a) | (b) would silently starve lower rules | DEFAULT |
| D-F18-4 | F18 | Add status `running` to `rule_runs` | (a) request to 06; (b) insert run at end and drop FK | (a) | (b) loses action rows on crash | DEFAULT |
| D-F18-5 | F18 | Delay re-check scope | (a) ancestor conditions/if-guards on the path only; (b) full trigger filters too | (a): trigger event is a past fact | (b) would cancel valid delays when the triggering change is later superseded | DEFAULT |
| D-F18-6 | F18 | `webhook.call` retries | (a) single attempt, owner alert on failure; (b) 3 retries | (a) (no duplicate external effects; outbound webhooks keep their own retry) | (b) better delivery but duplicates side effects | DEFAULT |
| D-F18-7 | F18 | `$text` as filter-AST leaf vs separate node kind | (a) AST leaf; (b) `text_match` node | (a): works inside `if` and conditions | (b) simpler UI but another node type to migrate | DEFAULT |
| D-F18-8 | F18 | Undelete of rules | (a) none in v1 (confirm dialog); (b) 30-day restore endpoint | (a) (soft delete kept for support) | (b) small extra endpoint + UI | DEFAULT |
| D-F18-9 | F18 | Draft endpoint vs `PATCH /rules/{id}` for definition edits | (a) separate `/draft`; (b) PATCH carries definition | (a) | (b) matches UI doc literally but mixes immediate and draft semantics | DEFAULT |
| D-F18-10 | F18 | Import/sync-origin events trigger rules? | (a) never; (b) opt-in per rule | (a) | (b) needed if customers want rules during Jira sync; add `allow_import_origin` later | DEFAULT |
| D-F19-1 | F19 | Is the OpenAPI JSON public? | (a) public spec, explorer behind login; (b) spec behind login too | (a) | (b) breaks SDK generation and docs sites; low risk since spec has no secrets | DEFAULT |
| D-F19-2 | F19 | Third-party OAuth apps across workspaces | (a) apps are registered per workspace (data-model 3.22), vendors give instructions; (b) global app registry + install per workspace | (a) | (b) needs a global `oauth_apps` table change and marketplace review process (P3) | DEFAULT |
| D-F19-3 | F19 | Rate-limit bucket subject for OAuth | (a) per (app, acting user); (b) per user across all apps | (a) (Linear: per app per user) | (b) is stricter and may throttle multi-app users | DEFAULT |
| D-F19-4 | F19 | Redelivery payload | (a) stored body with refreshed `webhook_timestamp`, re-signed; (b) rebuilt from current state | (a) | (b) leaks newer data and can change visibility semantics | DEFAULT |
| D-F19-5 | F19 | Retries carry original `webhook_timestamp` | (a) yes, `Draqen-Timestamp` header is send-time; (b) refresh both (breaks hash equality) | (a) | receivers using body timestamp for replay protection must use header | DEFAULT |
| D-F19-6 | F19 | Fail-open duration of limiter store errors | (a) 60 s then 50 % limits; (b) fail closed; (c) always open | (a) | (b) outage-amplifying; (c) abuse window | DEFAULT |
| D-F19-8 | F19 | Endpoint-specific limit values (RULE-46) | proposed numbers | as listed | tunable by config, no schema impact | DEFAULT |
| D-F19-9 | F19 | OAuth `client_credentials` in launch | (a) P2 with OAuth; (b) drop | (a) | none at launch | DEFAULT |
| D-F20-3 | F20 | GitHub App (`app_install`) support | launch vs post-launch | post-launch; launch supports OAuth app and token | Enterprise customers wanting installation tokens must use PAT/OAuth meanwhile; table column already allows it | DEFAULT |
| D-F20-4 | F20 | Auto-link by key from repos not linked to any team | link vs ignore | link when the integration matches (RULE-11) | Noisy links from unrelated repos in the same org; mitigated by `config.org` allow-list | DEFAULT |
| D-F20-5 | F20 | Auto-link Slack user to Draqen user by verified email | allow vs never | never (RULE-20) | More manual linking steps; avoids Slack Connect spoof | DEFAULT |
| D-F20-6 | F20 | F18 hooks required: `rules.Managed.Upsert`, condition node `text_match`, action `notify_chat`, trigger `git_pr_event`, actor `integration` with `origin_tag` | F20 builds them inside F18 vs F18 exposes registries | registries owned by F18, F20 registers (Q7); if absent at U14/U25 start, F20 ships a thin in-package evaluator behind the same interface | Schedule slip of U14/U25 | DEFAULT |
| D-F20-7 | F20 | Edge body cap for `/events` | 1 MB (convention) vs 5 MB | 5 MB for `/v1/integrations/*/events` only (GitHub push payloads up to 25 MB are rejected with 413 and a receipt; admin sees "payload too large" on repo health) | Large pushes lose commit-key links; PR events unaffected | DEFAULT |
| D-F20-8 | F20 | Teams intake (channel watching) | message action only vs channel watcher | message action only (05 `intake_sources.kind` has no `teams`, D-sd-15) | Teams customers lack channel-based intake | DEFAULT |
| D-F20-9 | F20 | Unfurl on external channels | none vs minimal vs full | minimal (key only) | Less useful but leak-free; full requires viewer identity | DEFAULT |
| D-F20-10 | F20 | Bitbucket Server checks | poll vs require plugin | poll every 2 min for open PRs | Up to 2 min stale checks, extra provider load | DEFAULT |
| D-F21-1 | F21 | Default gate behaviour on the private path | A bypass off, evaluate in check mode, `gate_policy=allow_with_warning`; B bypass on by default; C always downgrade status | A (RULE-5/14) | B hides data-quality problems; C surprises admins with changed statuses | DEFAULT |
| D-F21-2 | F21 | Auto-apply display-name matches for users | A suggest only, `accept_name_matches=false`; B auto-apply like the scripts | A (RULE-11) | B can attach work to the wrong person (names collide); A creates more placeholders | DEFAULT |
| D-F21-4 | F21 | Write `old_key` aliases for source keys | A yes by default (`alias_source_keys=true`); B no | A (RULE-18) | B breaks old links and branch names after cutover; A adds alias rows (~1 per issue) | DEFAULT |
| D-F21-5 | F21 | Import Jira status history by default | A on (changelog, cap 100 per issue) for Cloud; B off | A (gives `started_at` for cycle-time analytics; adds ~30% API time) | B leaves analytics empty for imported history | DEFAULT |
| D-F21-6 | F21 | "Hold status changes until the cycle changes" (from `linear-pending-moves-after-cycle-change.md`) | A reserved config only, no engine support at launch; B build it | A | B adds hold queue complexity; A means admins pause the connector manually during cycle boundaries | DEFAULT |
| D-F21-7 | F21 | Scheduled export email attachment limit | A 10 MB, otherwise S3; B 25 MB; C links only | A (RULE-54) | recipients outside the workspace cannot authenticate to download links, so no link-only mode | DEFAULT |
| D-F21-8 | F21 | Compat CSV exact columns | verify against real Linear/Jira export samples during U21; update fixtures | columns in 8.9 | wrong columns break the destination importer; low risk, fixture test catches | DEFAULT |
| D-F21-9 | F21 | Can Owner/Admin download another user's export file | A no (`export.download` is `own_only`; admins list metadata and may request a new workspace export); B yes | A (catalogue says `own_only`) | B widens access to possibly sensitive files | DEFAULT |
| D-F21-10 | F21 | GitHub milestones | A -> projects; B -> cycles; C -> versions; D -> labels | A (`milestones.mode` selectable) | wrong default only costs a mapping click | DEFAULT |
| D-F21-12 | F21 | Import completed Linear cycles and old Jira sprints as cycles | A yes (`cycles.mode=create_missing`); B only active | A | B loses sprint history for analytics | DEFAULT |
| D-F21-13 | F21 | Comment visibility default for imported comments | A `internal` unless rule says external; B `external` | A (never expose by accident to customers) | B can leak internal notes to customers on service-desk teams | DEFAULT |
| D-F21-14 | F21 | Placeholder claim by unverified email | A only verified emails claim; B any matching email | A (RULE-12) | B allows account takeover of imported identity | DEFAULT |
| D-F22-1 | F22 | Predicate use in audit search | (a) per-row `security.row_visible` in bounded audit search; (b) store `level_id` on every audit row and use `sec_levels` array only | (a) with R-1 `metadata.level_id` fast path | slower audit search for admins; switch to (b) later | DEFAULT |
| D-F22-3 | F22 | Legal hold | (a) only a skip flag read by jobs (instance console sets); (b) full UI | (a) | no self-service holds | DEFAULT |
| D-F22-4 | F22 | Who owns tombstones | (a) F17 (F22 calls); (b) F22 table `sync_tombstones` | (b) until F17 confirms | duplicate mechanism; merge later | DEFAULT |
| D-F22-5 | F22 | Audit chain lock contention | (a) single chain per workspace (06 D-auto-4); (b) sharded chains | (a) with batch writes for bulk jobs | throughput ceiling ~100/s per workspace | DEFAULT |
| D-F22-6 | F22 | Shortcut `g a` | keep unless conflicts in 08 | keep | trivial rename | DEFAULT |
| D-F22-7 | F22 | Member removal impact count on confirm | (a) preview diff computed server side; (b) none | (a) | one extra query | DEFAULT |
| D-F22-8 | F22 | Recall of generated exports after losing access | (a) not recalled (documented); (b) expire/revoke export files created by the user for that level | (a) | compliance teams may ask for (b); add per-level export revoke | DEFAULT |
| D-F22-9 | F22 | Should `security.access_denied_probe` default on | (a) off (setting) ; (b) on | (a) | slower breach detection; cheap to flip | DEFAULT |
| D-F23-2 | F23 | Chart implementation | (a) own SVG kit (bar, donut, line, stacked area, histogram, burndown); (b) uPlot + custom; (c) ECharts | (a) | build effort higher (U21) but bundle <= 60 KB and render-in-Chromium parity; (c) costs ~300 KB gz | DEFAULT |
| D-F23-3 | F23 | What BI views expose | (a) unrestricted rows only, no user names, restricted counts via credential flag requiring `security.level.override`; (b) everything incl. levels | (a) | (b) leaks restricted volumes and user names to anyone with a DB tool; (a) means BI totals differ from admin dashboards for non-override | DEFAULT |
| D-F23-5 | F23 | Renderer runtime | (a) Playwright/Chromium container image (Lambda container or ECS task); (b) managed screenshot service; (c) server-side SVG->PNG without browser | (a) | (b) sends data to a third party; (c) cannot render the UI widgets faithfully; image size/cold start (~3-6 s) for (a) | DEFAULT |
| D-F23-6 | F23 | Grid library | (a) custom `gridMath` + pointer events; (b) react-grid-layout | (a) | (b) saves ~1 d but adds ~25 KB gz and weaker keyboard/a11y control | DEFAULT |
| D-F23-7 | F23 | Burndown ideal line | (a) linear across calendar days; (b) working days from the team's calendar (05) | (a) | weekend dips show as behind-ideal; switch is a Go-only change | DEFAULT |
| D-F23-8 | F23 | Percentile precision | (a) log2 histogram interpolation (error <= ~20% worst, < 8% typical); (b) t-digest column; (c) exact only live | (a) | stakeholders may require tighter SLA percentiles; (b) needs a new array/bytea column and merge function | DEFAULT |
| D-F23-10 | F23 | Report scheduler cadence | (a) 5-min tick (06 `tick-reports`), runs start <= 5 min late; (b) 1-min tick | (a) | users scheduling "08:00" get 08:00-08:05; (b) triples claim-function load | DEFAULT |
| D-F23-11 | F23 | Workspace-wide trend performance | (a) no extra rollup, verify in U27; (b) build `daily_issue_stats_ws` now | (a), with (b) as the documented fallback | workspace-wide 90-day widgets may exceed 100 ms warm until (b) lands (cached anyway) | DEFAULT |
| D-F24-1 | F24 | Google native glossary (needs GCS bucket). | (a) skip, placeholders only; (b) implement via GCS per workspace. | Default (a) | slightly worse grammar around forced terms on Google only; adding later is additive. | DEFAULT |
| D-F24-3 | F24 | Count Bedrock translation tokens in `ai_tokens_*`? | (a) no, only `translation_chars`; (b) both. | Default (a) | double counting against AI quota if wrong. | DEFAULT |
| D-F24-4 | F24 | Language detector library | (a) whatlanggo light; (b) lingua-go accurate but 100+ MB RAM | (a) with provider detection override | wrong source languages on short texts | DEFAULT |
| D-F24-6 | F24 | `exact` mode semantics (case-sensitive whole-word, chosen) vs case-sensitive substring. | `exact` mode semantics (case-sensitive whole-word, chosen) vs case-sensitive substring. | Default whole-word | admins expecting substring use `case_insensitive`/`regex`. | DEFAULT |
| D-F24-7 | F24 | Auto mode on public KB site for anonymous visitors. | (a) not supported (staff/customer shells only); (b) on-demand button on public site with strict per-IP limits. | Default (a) | KB SEO languages rely on human/draft translations instead. | DEFAULT |
| D-F25-6 | F25 | Who may edit plan matrix cells | (a) instance admins with `instance.plan.assign` through console (audited); (b) migrations only | (a) | (b) slows commercial tuning | DEFAULT |
| D-F25-7 | F25 | Voucher code storage | (a) plain citext unique + rate limits; (b) store only a hash and show codes once | (a) | (b) prevents code recovery by admins; add `code_hash` later | DEFAULT |
| D-F25-8 | F25 | Cancel confirmation friction | (a) single confirm with consequence list; (b) type workspace name | (a) | (b) reduces accidental cancels | DEFAULT |
| D-F25-10 | F25 | Seat pool on licensed multi-workspace instance | (a) pooled across workspaces; (b) per workspace | (a) | (b) requires licence per workspace seats map | DEFAULT |
| D-F25-11 | F25 | Annual plans true-up | (a) monthly true-up on the annual subscription with prorated charge; (b) true-up at anniversary | (a) | (b) bigger surprise charges | DEFAULT |
| D-F26-1 | F26 | Sync wire shape (delta carries data inline vs ids only) | (a) data inline for in-scope entities, `remove` with reason; (b) ids only + refetch by id | (a) as in 2.3 | (b) multiplies requests; changing later only touches `wire.js` and F17 handlers | DEFAULT |
| D-F26-2 | F26 | IndexedDB access library | (a) tiny `idb` wrapper inside the worker; (b) Dexie | (a) (worker chunk, no main bundle cost; ~1.5 KB vs ~29 KB) | Dexie would add ~25 KB to the worker budget only; low risk | DEFAULT |
| D-F26-3 | F26 | Router | (a) own ~4 KB router; (b) `react-router` memory/data router (~20 KB) | (a) | If edge cases (nested layouts, blockers) pile up, swap to (b) behind the same `navigate/Link/useRoute` API | DEFAULT |
| D-F26-4 | F26 | i18n runtime | (a) `intl-messageformat` + precompiled AST (~8 KB); (b) own mini-ICU; (c) `@lingui` | (a) | Bundle +8 KB; swapping is local to `i18n/runtime.js` | DEFAULT |
| D-F26-5 | F26 | Pending mutations at sign-out/wipe | (a) wipe unconditionally (embedded), confirm dialog in standalone; (b) export to file; (c) block sign-out | (a) | Possible loss of unsent offline edits on host-driven sign-out; (c) risks trapping users | DEFAULT |
| D-F26-6 | F26 | Client-supplied ids on create | (a) UUIDv7 client ids accepted by API; (b) server ids + remap | (a) (R-F26-2) | (b) breaks offline create flows (relations to temp ids) and complicates undo | DEFAULT |
| D-F26-7 | F26 | Worker vs main thread | (a) worker by default, inline for customer scope < 2 000 rows and on failure; (b) always worker | (a) | Cross-origin CDN needs the blob-wrapper worker; if host CSP forbids it, inline mode is slower on large data | DEFAULT |
| D-F26-8 | F26 | Fullscreen implementation | (a) fixed overlay + Popover top layer; (b) Fullscreen API on host element; (c) fixed only | (a) | (c) breaks inside transformed ancestors; (b) forces OS-level fullscreen UX | DEFAULT |
| D-F26-9 | F26 | Default sync scope numbers | desktop 50 000 issues / 90 days / 250 MB; mobile 15 000 / 30 days / 120 MB | as listed | Too high: low-end devices slow; too low: more server round trips. Tunable by settings without release | DEFAULT |
| D-F26-10 | F26 | Styling strategy | (a) CSS Modules + tokens; (b) Tailwind compiled to one sheet | (a) | (b) possible later; ui-kit owner may override (needs sheet-in-shadow build already done here) | DEFAULT |
| D-F26-11 | F26 | LWW notice on 409 auto-retry | (a) quiet toast with Undo; (b) silent; (c) always dialog | (a) | (b) hides overwrites; (c) too intrusive | DEFAULT |
| D-F26-12 | F26 | Offline writes in embedded mode | (a) allowed (IDB queue) but no SW; (b) only standalone | (a) | Host-managed sessions may expire while offline; queue blocks in `blocked_auth` until token available | DEFAULT |
| D-F27-1 | F27 | CDK language | TypeScript / Python / Go | TypeScript (best construct ecosystem, cdk-nag, jest) | Rewriting stacks later; Go app team must read TS | DEFAULT |
| D-F27-3 | F27 | AWS accounts | one / two (nonprod, prod) / three | Two | Blast radius and billing separation; cost nil | DEFAULT |
| D-F27-4 | F27 | Lambda networking | VPC + NAT instance / public RDS / VPC endpoints / Neon without VPC | VPC + NAT instance (prod), no VPC with Neon (dev/staging) | NAT instance is a single point of failure in standard profile (auto-recovers in ~2 min (unverified)); alternative NAT Gateway +$29/mo | DEFAULT |
| D-F27-6 | F27 | Authorizer DB role | `draqen_app` now / dedicated `draqen_authn` | `draqen_app` now, dedicated role as hardening request to 01 | Over-broad credentials on a hot path; low risk short term | DEFAULT |
| D-F27-7 | F27 | CI provider | GitLab / GitHub / both thin wrappers | Both as thin wrappers over `dq ci` | If one is dropped the other file is dead code only | DEFAULT |
| D-F27-8 | F27 | WAF in prod | on ($12/mo) / off | on | Off = no managed rules or rate limits at the edge (app rate limits remain) | DEFAULT |
| D-F27-9 | F27 | CloudFront in front of API | yes (WAF coverage, one domain, free 10M req tier) / API GW direct | yes, with origin-verify header | Extra hop (~few ms) and CloudFront request cost beyond free tier; bypass if verify header leaks | DEFAULT |
| D-F27-11 | F27 | Owner of `obs` and `health` packages | F27 / F3 | F27, F3 consumes | Duplicate logging conventions if F3 also writes one | DEFAULT |
| D-F27-12 | F27 | DB engine on AWS | RDS PostgreSQL / Aurora Serverless v2 | RDS: minute ticks and polling keep Aurora from ever scaling to zero (no savings); Aurora min ACU costs more than `t4g.small` (unverified) | If load grows 20x Aurora scales better; migration RDS -> Aurora is a snapshot restore | DEFAULT |
| D-F27-14 | F27 | Staging DB | Neon free / small RDS | Neon free (ADR-001 addendum) | Staging does not exercise IAM auth, VPC, NAT; mitigated by running `@aws` suite against a short-lived RDS stack before major releases | DEFAULT |
| D-F27-15 | F27 | Weighted alias traffic shifting for SQS/Scheduler-triggered functions | rely on CodeDeploy canary / all-at-once + alarms | canary for `api` only is certain; workers use linear if Phase 0 spike confirms | Worker bad release hits 100% quickly; alarms still catch | DEFAULT |
| D-F28-1 | F28 | Explorer library | Scalar / Swagger UI / Redoc | Scalar for the login-only interactive explorer; Redoc only for the static reference in the docs site | Swap is local to `ScalarHost.tsx` (S); Swagger UI would cost bundle size and Shadow DOM fixes | DEFAULT |
| D-F28-4 | F28 | SDK generation approach | fully generated clients / generated types + hand-written ergonomics | types and operation tables generated, ergonomics hand-written (needed for RULE-14,16,17) | Fully generated clients would lose gate recovery, iterators, filter builders | DEFAULT |
| D-F28-5 | F28 | MCP hosting | in the `api` Lambda / separate Lambda with response streaming | in `api` (stateless JSON, no push) | Separate function later only if server push is needed (adds a route, no contract change) | DEFAULT |
| D-F28-7 | F28 | Mock engine | own Go mock / Prism | own Go mock (cursor pagination, `Prefer` errors, stateful mode, single binary in `dq`) | Prism would need Node and custom pagination hacks | DEFAULT |
| D-F28-8 | F28 | Go SDK repo | subtree mirror / separate repo from day one | mirror from monorepo | A separate repo adds manual syncing; module path is the same either way | DEFAULT |
| D-F28-9 | F28 | MCP admin-scope tools at launch | none / key and webhook management tools | none (smaller blast radius for agents) | Adding later is additive (allow-list already supports `admin`) | DEFAULT |
| D-ds-1 | design-system.md | Headless primitives: own thin primitives + Floating UI, or Radix/Ariakit (ADR-003 option) | - | Own primitives + `@floating-ui/dom`; revisit only if Menu/Combobox a11y cost exceeds 3 weeks | Radix packages each add bytes and use `document.activeElement`/body portals; the 150 KB budget and Shadow DOM focus bugs favour owning ~15 KB of code. Fallback: Ariakit with custom portal container | DEFAULT |
| D-ds-2 | design-system.md | Dynamic style writes (`style.setProperty`, adopted per-instance sheets) vs strict CSP hosts | - | Allow `setProperty` on our own nodes; document `style-src-attr` requirement; fallback adopted sheet per instance if CSP blocks | Needed for resize, theme, virtual positions. Iframe mode (ADR-003) for strict-CSP hosts | DEFAULT |
| D-ds-3 | design-system.md | Drag-and-drop engine | - | Own pointer-events engine (~3 KB) with keyboard mode; dnd-kit as fallback if the spike fails (touch edge cases) | Smaller, shadow-safe, no React re-render per move. dnd-kit costs ~12 KB and uses document listeners | DEFAULT |
| D-ds-5 | design-system.md | Visual regression host | - | Playwright screenshots in CI + baselines in repo (LFS) | Chromatic is easier and paid; choose if team wants hosted review UI | DEFAULT |
| D-ds-6 | design-system.md | Default typeface | - | Inter Variable ("Draqen Sans") self-hosted, system fallback; option `font-source=system\|host` | Closest to Linear feel; licence OFL. Alternative: system-ui only (0 KB, less polished) | DEFAULT |
| D-ds-9 | design-system.md | New shortcuts not in Linear's list: sidebar collapse (`Mod+\`), composer visibility toggle (`Mod+Shift+V`), Alt+Left/Right column move on boards, timeline `Alt+Arrow` nudge | - | Adopt as listed and add to `shortcuts.json` / `08-keyboard-shortcuts.md` marked "Draqen"; rebindable | Need keyboard parity for new features; verify no host/browser conflicts (esp. `Mod+\`) | DEFAULT |
| D-ds-10 | design-system.md | View Transitions | - | Standalone + fullscreen only; FLIP elsewhere; adopt scoped element transitions once verified in Chromium and Safari | Whole-document snapshot hazards in embedded mode | DEFAULT |
| D-ds-11 | design-system.md | Chart library | - | Own SVG primitives on d3-scale/shape (~12 KB lazy), Canvas above 5k marks | ECharts (~100 KB+) / Recharts (~50 KB) too heavy; fewer chart types needed | DEFAULT |
| D-ds-12 | design-system.md | Graph layout engine | - | Own layered layout in a worker (~3 KB); `elkjs` lazy (~600 KB, workflow editor only) if needed for complex automation canvas later | Keeps graph chunk small for relations/dependencies | DEFAULT |
| D-ds-13 | design-system.md | CSS file naming and strategy | - | Plain CSS per component, `Component.css`, `dq-` prefixed classes, `@layer`; no CSS Modules, no Tailwind | Shadow DOM already isolates; fewer build transforms; stylelint enforces tokens. Alternative: CSS Modules for hashed names | DEFAULT |
| D-ds-14 | design-system.md | CSS anchor positioning / native Popover API as primary | - | Popover API (top layer) where available + Floating UI math; adopt CSS anchor positioning when Baseline in all three engines | Avoids host `transform`/`overflow` clipping now | DEFAULT |
| D-ds-15 | design-system.md | Single-key shortcut policy for a11y (WCAG 2.1.4) | - | On by default for staff, always user-disableable, host attribute `shortcuts="off"`; customer members default off | Meets 2.1.4; customers rarely need them | DEFAULT |
| D-ds-16 | design-system.md | Default density and font size | - | Compact 13 px for staff, comfortable 14 px for customers (R11.4); user override | Matches discovery; 13 px must pass legibility review with Inter | DEFAULT |
| D-ds-17 | design-system.md | Icon set licence/source | - | Lucide (ISC) + custom domain icons, no brand fonts | Alternative: Phosphor (MIT), Tabler (MIT) if Lucide coverage is thin | DEFAULT |
| D-ds-18 | design-system.md | Theme editor scope for users | - | Users: mode, accent, density, font size, contrast, motion; no free-form colour overrides in v1 (custom theme JSON only for workspace admins) | Prevents unreadable personal themes; HC mode overrides anyway. Discovery R2.3 said "custom themes": confirm who may create them | DEFAULT |
| D-ds-19 | design-system.md | Toast stack position and duration | - | Bottom start, 5 s (8 s with Undo), errors persistent | Matches Linear-like feel; configurable later | DEFAULT |
| D-ds-21 | design-system.md | Pseudo-locale and RTL in CI from Phase 1 | - | Yes (`en-XA`, `ar-XB`, RTL stories) even if Arabic UI ships later | Retrofitting logical CSS later is expensive | DEFAULT |
| D-ds-22 | design-system.md | Where the token JSON lives for non-JS consumers (email templates, server-rendered KB/public site) | - | `tokens.json` published as a package asset and consumed by the Go server for email/KB themes | One brand source across UI, emails and public site (admin-workspace.md branding) | DEFAULT |
| D-test-1 | testing-strategy.md | Postgres test infra | testcontainers-go / Floci RDS / shared docker compose DB | testcontainers-go with template DBs for DB tests; Floci for AWS-edge tests only | Slower CI or flaky port conflicts; low | DEFAULT |
| D-test-2 | testing-strategy.md | Load tool | k6 / vegeta / Gatling | k6 (thresholds as code), vegeta for single-endpoint | Rewriting scripts; low | DEFAULT |
| D-test-3 | testing-strategy.md | Coverage gates | strict 90/80/75 as above / looser at start | As above, diff coverage gate 85% | Slows early units if too strict; adjust per module with approval | DEFAULT |
| D-test-4 | testing-strategy.md | Timing-leak test blocking in PR | advisory in PR, blocking nightly / blocking in PR | Advisory in PR, blocking nightly (noisy shared runners) | Missed leak window of one day | DEFAULT |
| D-test-5 | testing-strategy.md | Visual baselines storage | git LFS / S3 bucket / Playwright cloud | S3 `draqen-ci` bucket with PR report | Repo bloat vs extra infra | DEFAULT |
| D-test-6 | testing-strategy.md | `xl` (1M) perf environment | dedicated staging stack on demand / permanent | On-demand stack created by pre-release workflow, destroyed after (cost guardrail) | Cost vs release friction | DEFAULT |
| D-test-7 | testing-strategy.md | Cross-browser scope | Chromium only / +WebKit,Firefox nightly smoke | Chromium on PR, WebKit+Firefox nightly smoke | Safari/Firefox regressions found late | DEFAULT |
| D-test-8 | testing-strategy.md | Mutation testing | none / quarterly on core packages / every PR | Quarterly on `authz`, `visibility`, `sla` | Weak assertions undetected | DEFAULT |
| D-test-9 | testing-strategy.md | Real-AWS test account for things Floci cannot emulate (SES inbound, Function URL streaming) | Floci-only with fallbacks / small dedicated "ci" AWS account | Dedicated CI account nightly smoke for gaps found in Floci spike | Hidden emulator-vs-AWS drift | DEFAULT |
| D-ci-1 | ci-cd.md | Prod database | RDS single-AZ / Aurora Serverless v2 / Neon paid | RDS `t4g.small` single-AZ, `dbAccess=rds`, switchable | Cost vs ops; mode switch is config-only | DEFAULT |
| D-ci-2 | ci-cd.md | Neon dependence for dev/staging/PR branches | Neon free / compose Postgres only in CI | Neon branches for dev/staging/previews; CI unit/integration uses testcontainers | Free-tier limits could stall parallel AI sessions | DEFAULT |
| D-ci-3 | ci-cd.md | CI host | GitHub Actions / GitLab CI / CodeBuild | GitHub Actions with OIDC (repos are Git-hosted; merge queue available) | Pipeline rewrite; stages are tool-agnostic | DEFAULT |
| D-ci-4 | ci-cd.md | Prod `observability.level` | minimal / standard | `minimal` default (cost), auto-raise to `standard` by flag during incidents | Slower debugging if too low | DEFAULT |
| D-ci-8 | ci-cd.md | Migration tool | goose / atlas | goose (simple SQL files, matches ADR-002 text) | Atlas offers declarative diffs/lint; switch cost moderate | DEFAULT |
| D-ci-9 | ci-cd.md | Soak time before contract migrations | 1 release / 2 releases / 14 days | At least one full prod release and 7 days | Slower cleanup vs rollback risk | DEFAULT |
| D-ci-10 | ci-cd.md | Tenant-level export/restore tool before launch | yes / later | yes (`dq tenant export\|restore`), Wave 2 | Full-DB restore only if absent | DEFAULT |
| D-ci-11 | ci-cd.md | Public image registry for on-prem | GHCR / ECR Public / Docker Hub | GHCR (+ ECR mirror for AWS users) | Pull limits/availability | DEFAULT |
| D-ci-12 | ci-cd.md | GCP support level at launch | first-class / supported with monthly smoke / docs only | Supported with monthly smoke (OpenTofu modules + Cloud Run) | Effort vs customer demand | DEFAULT |
| D-ci-13 | ci-cd.md | Separate AWS accounts per stack | yes / single account with prefixes | Separate accounts (dev/staging/prod) via AWS Organizations | Setup effort; safer billing and blast radius | DEFAULT |
| D-ci-14 | ci-cd.md | PR preview stacks | per PR / on label only | On label `preview` only (cost control) | More AWS spend if always on | DEFAULT |
| D-i18n-1 | i18n-keys.md | Add `extensions.i18n {key, params}` and per-field `fields[].i18n` to problem+json so clients can re-render in their own language/terms? | see recommended | Yes, additive; `message` is also localised using `Accept-Language` → `user_prefs.ui_language` → workspace default → `en` | not stated | DEFAULT |
| D-i18n-3 | i18n-keys.md | Translation management system / vendor | see recommended | Hosted TMS with GitHub/GitLab sync and context screenshots (e.g. Crowdin-class); fallback = PR-based workflow with the same checks, no vendor lock-in because the file format is plain JSON | not stated | DEFAULT |
| D-i18n-4 | i18n-keys.md | Add `languages.term_lowercase boolean default true` (and make `\|lower` a no-op when false) | see recommended | Yes (false for `de` and other noun-capitalising languages) | not stated | DEFAULT |
| D-i18n-5 | i18n-keys.md | Term grammatical `forms` usage (e.g. `@genitive`) | see recommended | Supported by the token grammar but not used in the starter inventory; only enabled per language when a translator needs it | not stated | DEFAULT |
| D-i18n-6 | i18n-keys.md | Store user gender or addressing form (formal/informal "you") for languages that need it | see recommended | No gender; informal/neutral wording by default; formal register chosen per language by the translator (`de` Sie, `fr` vous) as a single decision per language, not per user | not stated | DEFAULT |
| D-i18n-7 | i18n-keys.md | RTL: real RTL language required before RTL is declared supported? | see recommended | Yes: `ar` (or `he`) reviewed + `ar-XB` pseudo tests green; before then `languages.rtl=true` rows are hidden from the language picker | not stated | DEFAULT |
| D-i18n-8 | i18n-keys.md | On renaming a term, offer a content-glossary `replace` entry? | see recommended | Offer as an opt-in checkbox, never automatic (section 16) | not stated | DEFAULT |
| D-i18n-9 | i18n-keys.md | Shortcut matching on non-Latin layouts (`event.code` vs `event.key`) | see recommended | Match letter shortcuts on `event.code` when the layout is not Latin, display the Latin glyph; per-language override list in `shortcuts.json` | not stated | DEFAULT |
| D-i18n-10 | i18n-keys.md | Server-side sort of localised names | see recommended | Sort by `name_default` (workspace default language); client resorts the loaded window with `Intl.Collator` | not stated | DEFAULT |
| D-i18n-11 | i18n-keys.md | Notification rendering: structured data rendered at display time (default) vs rendered strings stored | see recommended | Structured data; only push payloads and emails render on the server | not stated | DEFAULT |
| D-i18n-12 | i18n-keys.md | Retention for catalogue versions on CDN | see recommended | Keep the previous 5 `catalog_version`s per language (stale-module compatibility); prune older | not stated | DEFAULT |
| D-i18n-13 | i18n-keys.md | Free plan ("basic" terminology = 3 terms) interplay with the compile step | see recommended | Rows beyond the allowed count are ignored at compile time if the plan is downgraded (data kept, not deleted) | not stated | DEFAULT |
| D-i18n-14 | i18n-keys.md | Customer portal language selection | see recommended | Browser `Accept-Language` for anonymous visitors → contact preference once known → workspace default | not stated | DEFAULT |
| D-i18n-15 | i18n-keys.md | Per-team language override (`regional.language` team setting, doc 03 §3.x) | see recommended | Affects server-rendered text for team-scoped outputs (e.g. support emails from the team queue) and portal default, not a member's own UI language | not stated | DEFAULT |
| D-i18n-16 | i18n-keys.md | Where blueprint language packs live | see recommended | Inside the blueprint `definition` (per-language maps for names/templates), versioned with the blueprint; apply copies into `*_i18n` | not stated | DEFAULT |
## 5. Conflicts between documents (same topic, different decisions)

| # | Topic | Doc A says | Doc B says | Suggested resolution | Owner needed? |
|---|---|---|---|---|---|
| 1 | Realtime speed | F27-5: polling default, 15 s worst case | `15-performance-budget.md` target under 1 s; F17-1 polls every 750 ms per connection; F26/F12 assume push | Decide D-F27-5, then align F17-1, F26 and the budget doc | Yes (Top 1) |
| 2 | Collab transport | F12-1/F12-3 design API Gateway WebSocket frames | F27-5 chooses polling and rejects WebSocket for now; D-ci-5 waits on Spike B | Same owner ruling as 1 | Yes |
| 3 | Reports rendering | F23-5 designs Playwright/Chromium renderer | F27-13 ships none on AWS launch | Mark scheduled PNG/PDF as on-prem only, or add the container unit | Yes (Top 9) |
| 4 | Styling | F26-10: CSS Modules + tokens | D-ds-13: plain CSS, `dq-` prefix, no CSS Modules, no Tailwind | Follow design-system; edit F26 | No |
| 5 | Chart kit size | F23-2: own SVG kit, bundle up to 60 KB | D-ds-11: own SVG on d3-scale/shape, about 12 KB lazy | Align budget number | No |
| 6 | CI host | F27-7: both GitLab and GitHub wrappers | D-ci-3: GitHub Actions only | GitHub Actions primary, GitLab file optional | No |
| 7 | AWS accounts | F27-3: two accounts (nonprod, prod) | D-ci-13: separate dev, staging and prod accounts | Pick two or three; affects cost and setup | Light yes |
| 8 | Visual baselines | D-ds-5: Playwright screenshots in repo (LFS) | D-test-5: S3 bucket with PR report | S3 (test strategy) unless LFS wanted | No |
| 9 | Migration tool | F00-1: own thin runner modelled on goose | D-ci-8: goose | Own runner with goose-compatible files satisfies both; reword ci | No |
| 10 | Client ids offline | F04-9 rejects client ids whose timestamp is more than 24 h away | F26-6/F26-12 allow offline create with queued mutations | Offline queues older than 24 h would be rejected; widen window or re-key on sync | No |
| 11 | Webhook/limiter fail-open | F00-5: fail open 5 min (authenticated) | F19-6: 60 s then 50 % limits | Use one policy (suggest F19-6 for webhooks, F00-5 for general) | No |
| 12 | Issue type edits | F04-3, F06-3: direct, no draft | 02 section 3.2 said "go through draft" | **Answered Dec 5 2026 (batch 44, B44-11): update 02; no draft domain** | Light yes (Plus admins) |
| 13 | Read-retention | F17-5: 60 days | inbox doc and catalogue key note: 90 days | Settle on 60 as setting default; fix note | No |
| 14 | Sub-team depth | F03-2: keep 3 | 16 (plans): Enterprise 5 | See Q18 | Yes |
| 15 | KB plan | F13-1: Plus | catalogue 1.7: Pro | See Q13 | Yes |
| 16 | Shortcut `E` | F09-8: `E` for Home edit mode | F14-9 proposes `E` for another action; ds-9 adds more keys | Run one shortcut-conflict pass against `08-keyboard-shortcuts.md` | No |
| 17 | Tombstones owner | F22-4: F22 owns `sync_tombstones` | F17 (realtime) is the natural owner | Merge into F17 when it confirms | No |
| 18 | Stats flush cadence | F13-8: 60 s | 04 text: 30 s | Keep 60 s, label as such | No |
| 19 | Theme creation | D-ds-18: only admins may create custom themes | discovery R2.3 said "custom themes" | Confirm who | Light yes |
| 20 | Sub-team inherit flags | F03-1: registry keys (01) | 03 D-wfc-6: `teams.inherit_flags` | Registry keys decided; edit 03 | No |
| 21 | Slack/webhook body size | F20-7: 5 MB for integration events | API conventions: 1 MB | Documented exception | No |
| 22 | Free-plan "basic" definitions | F03-5 (3 terms), F06-6 (1/3/10), F15-6, i18n-13 | catalogue wording "basic" in doc 16 | Collect all into one Free/Pro limits table | Yes (Batch 3-4) |
