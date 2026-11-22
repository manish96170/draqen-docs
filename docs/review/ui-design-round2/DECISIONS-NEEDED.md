# Owner decisions needed after the Goldfish round 2 review (UI design set)

Status: **all 8 items resolved Nov 22** (owner: "take your picks", binding; `features/DECISIONS-ANSWERED.md` batch 17). Each item took its recommendation: D6 (c), D1 option 1, D2 (a), D3 (a), D4 (a), D5 (b), D7 keep as decided, D8 all picks. The text below is kept as the record; unit counts quoted in it are the pre-decision figures.

Date: 2026-11-22. Companion files: `RESOLUTION.md` (verdict per finding), `APPLY-PLAN.md` (edits, ordered by file). Items D1 to D5 are C1 to C5 of the review. D6 to D8 were found while verifying and are owner-level too.

Rules used here. Each item gives the verified facts, the options, one recommendation and the effect on work units. A recommendation is a proposal; nothing here is decided. Work-unit effects come from the unit tables (F26 section 10, F30 section 12, `DECISIONS-ANSWERED.md` counts); sizes use the F26 legend (S 0.5, M 1, L 2.5 session-days per `review/ui-design/DECISIONS-NEEDED.md:5`, but `19-build-order.md:5` says L = 2) and are estimates until `docs/tools/work-units/build.py` is rerun. Anything I did not check is marked unverified.

Order: D6 first (it fixes the meaning of "launch" for D1 and D4), then D1, D2, D3, D4, D5, then D7 and D8.

## D6. What does "launch" mean? (new; affects D1 and D4)

**Facts.**
- `04-phases.md:3`: "Draqen launches only when everything planned is finished (decided Nov 16). 'Phases' ... are build waves ... not separate releases. Anything marked Phase 2+ is still in the launch scope."
- `README-ui-set.md` (section 1, N2 of Nov 20) and F26 10.1 define a "launch slice" and "post-launch" rows (U24, U35, U36, U40, iframe bridge, tiers T2-T5, F17-U39, F17-U32, F17-U36). `ADR-012` says "the scope of the first release is decision C". `04-phases.md` Phase 2 lists offline cache and queued writes (Q1), documents, KB, share links and Slack/Teams/web push.
- Whether `18-parallel-build-plan.md` or a later batch resolves this: not checked (unverified).
- `00-vision.md` Non-goals list "time tracking/billing, wiki/docs product, full ITSM service desk", while `ui/` specs worklogs, KB and documents, and a service desk. Which text governs: not stated anywhere I read.

**Options.**
- (a) Keep the Nov 16 policy. Rename "launch slice" to "first build wave" and "post-launch" to "later wave, still before launch" in README-ui-set, F26 10.1, F17 10.1, ADR-012 and the admin Realtime headings.
- (b) Replace the Nov 16 policy: first release = launch slice; everything else ships later. Edit `04-phases.md:3`.
- (c) Use two terms: **first release** (the launch slice, for the owner's own team) and **full launch** (everything planned, per Nov 16). Rename "post-launch" to "after first release".

**Recommendation: (c).** It keeps both owner statements true and needs wording changes only. Also record in `00-vision.md` that the Non-goals were widened or dropped (owner to say which).

**Effect on work units.** None. About 12 text sites change (APPLY-PLAN part B, item B.1).

## D1. Launch engine set in one rule; F30 out of the first release (C1, C14, Blocker 1)

**Facts (verified).**
- Three descriptions of the launch set: T1 = "assigned to / created by / subscribed by me, cap 5000" (F26:137); "tier T1 only (the windowed set up to `max_issues`)" (F26:733, U13 at F26:1078); "open or recently updated issues of the user's teams" (`ADR-012` item 1, README-ui-set:10).
- F26:136 still describes a degraded mode (client computes `scope_id`, tiers, `complete_*`) while N22 b (`DECISIONS-ANSWERED.md:137`) sequences F17-U31 before F26-U13 and keeps `sync.force_partial` until U31 is deployed. F17-U31 (F17:1176) delivers the manifest, tiers and `scope_id`.
- Sizing does not need F30: `browser-database.md:430-432` and `ADR-012:96` say the default `sync.scope_days` (90) already keeps old closed issues out of the local set; the "about 30,000" figure is a server-table figure and an ASSUMPTION (README-ui-set:19). Local set at p90 = open issues of the user's teams plus issues closed within `scope_days`, cut at `sync.max_issues` (50,000 default, 100,000 allowed). How many of the p90 workspace's issues are open is the owner's unknown (the 10,000 open figure is an assumption).
- N23 (owner, binding, `DECISIONS-ANSWERED.md:187`) keeps option C and says the default policy (c) "engine on by default only above about 5,000 hot issues" stays. It is not built: `sync.offline_enabled` defaults `true` (F26:158) and U13 has no size rule (F26:1078); `DECISIONS-NEEDED.md:228` estimates the missing rule at about 0.5 unit-day in U13.
- F30 is draft: `features.archive` off by default, Plus and above (F30:11), D-F30-6 not confirmed (F30:461), S12 not run. Verified F30 holes that touch F26: tombstone `tiered` is not in the `SyncTombstone` enum (F26:128, F30:312); `Problem` schemas differ (F26:243-255, F30:180-188); 422 vs 402 for the plan gate (F30:131, F30:309); `Mod+Shift+.` clash (F30:409 vs 08:181). Unverified from the review: unspecified automation, email and Git write paths to archived stubs, narrow unarchive permission, GDPR erasure through backups.
- Chunk order differs in two places: tier cut orders by `updated_at desc` (F26:136) while chunks are addressed in `sync_id` order (F17:1176). The rule must say which rows are selected and, separately, in what order they stream (unverified whether this is a real conflict).

**Options.**
1. One launch rule, keep N22 as decided, F30 out of the first release.
   - Rule text: the engine holds metadata, `Notification`, and the issues of the user's teams that are open or were updated within `sync.scope_days`, newest `updated_at` first, cut at `sync.max_issues`; everything older or beyond the cut is server-first; `complete_*` is false past the cut. F17-U31 is a prerequisite (N22 b); `sync.force_partial` stays only as a rollout flag.
   - T1-T5 text moves to 10.1 (post-first-release).
   - N23 policy (c) is written into U13 as one acceptance row (default `sync.offline_enabled` by size, threshold about 5,000 hot issues).
   - F30 is marked "after first release, draft"; its open holes become entry criteria.
2. As 1 but degraded mode is the launch path (Stage 8 of the review): U31 stops being a prerequisite. This reverses part of N22 b.
3. As 1 but keep F30 in the first release. Needs D-F30-6 confirmed, S12 run, and the F30 holes above closed.

**Recommendation: option 1.** It reverses nothing the owner decided, removes the contradiction, and keeps the 100,000-issue workspace inside the measured range through `max_issues`. Option 2 reverses N22 b for little gain because U31 is already specified.

**Effect on work units (estimates).**
- F26-U13: +0.5 unit-day (size rule); U13 text edit. F26-U17: no change.
- F30: 18 units (23.0 session-days per its definition of done, verified by the review) leave the counted launch table; F21-U35 and F21-U36 (migration wizard step "what stays searchable", sizes not checked) follow F30; spike S12 (1.5 to 1.75 days) moves with it. Rough total: 1,134 units to about 1,114, session-days 1,378.0 down by about 23 plus the two F21 units (unverified; rerun `build.py`).
- Critical path 22.0 days (16 units): `DECISIONS-ANSWERED.md:180` states F30 is off the critical path, so unchanged (unverified until rerun).
- Binding decisions touched: A2 (F30 added, batch 13) is deferred, not reversed; D-F30-3 and D-F30-6 untouched.

## D2. One idempotency key per logical mutation (C2, Blocker 2)

**Facts (verified).** F26:622 and F26:630 (last sentence) say the key is "fresh per send attempt" and `ADR-012:101` says "per attempt"; RULE-28 (F26:464) sends `Idempotency-Key = mutation.id` and RULE-30 (F26:466) retries the same mutation. D-01 (batch 15, owner, `DECISIONS-ANSWERED.md:232`) says "one key per attempt", and `F04:247` defines it: a gate-failed retry that adds fields is a new attempt with a new key. So a lost-response retry with a fresh key would create a duplicate for any write that has no other dedupe (the review names comment, worklog and relation creates and the batch endpoint; I did not verify that those lack another guard; F04-U14 requires the key on batch).

**Options.**
- (a) Clarify, do not change D-01: an attempt is one logical mutation body. Network retries of the same mutation resend the same key; a changed body (for example after a gate prompt adds fields) gets a new key. Edit F26:622, F26:630, ADR-012:101; add the same clause to `12-api-conventions.md` section 6 and F04 RULE-23.
- (b) Keep per-send keys and rely on `client_id` and `expected_version` for dedupe. Leaves comment, worklog, relation creates and batch exposed.
- (c) Id leases (catalyst B5). New endpoint and table; Stage 8 recommends not doing it.

**Recommendation: (a).** One-line fix, no new mechanism, consistent with RULE-28 and with the server scope in `12-api-conventions.md:48`.

**Effect on work units.** None. F26-U18 acceptance already tests "kill-tab-mid-send then resend dedup via mock idempotency" (F26:1083), which presumes a stable key.

## D3. A missing or throwing `tokenProvider` must not wipe local data (C3, Blocker 3)

**Facts (verified).** RULE-7 (F26:439): `null` or two throws = "signed out -> RULE-24"; RULE-24 (F26:458): always wipes, and a forced sign-out wipes "after the prompt cannot be shown"; `signOut()` always wipes (F26:826; ADR-012 item 10, C-3). The same RULE-7 sentence says a second 401 keeps data in `blocked_auth`. N5 b (`DECISIONS-ANSWERED.md:120`): the `:q` database holds unsynced work and N5 c (server draft parking) was not done. How the shell tells "host signed out" from "token provider failed": not defined in the text I read.

**Options.**
- (a) `null` or a throw maps to `blocked_auth` (keep data, pause sync and queue, emit `draqen:auth-error`). Wipe only on a host-signalled sign-out (`signOut()` or the `signed-out` path of RULE-24), a membership 403 (RULE-8) or an explicit user action after the prompt.
- (b) Same as (a) plus a retention window before any automatic wipe (needs a number from the owner).
- (c) Catalyst B4: drain the queue and park drafts on the server before a forced wipe. New endpoint and privacy review; Stage 8 recommends against.

**Sub-question for the owner.** A host-driven forced sign-out still wipes unsynced work under (a) and (b). Accept that, or reopen N5 c.

**Recommendation: (a), and accept the forced sign-out loss for now.** No new endpoint; the loss path becomes an explicit host action instead of a flaky token call.

**Effect on work units.** None added. Text: F26 RULE-7, RULE-24, 9.2.8; add one test to U10 or U18 or U20 acceptance (provider throws twice: data kept, state `blocked_auth`).

## D4. Page-by-page launch table (C4)

**Facts (verified).** The inventory has 94 mock routes (`13-ui-pages-inventory.md:13-106`) and 10 doc-only pages (:112-121). The launch slice in README-ui-set covers the F26 platform only. Already decided: N20 defers TV, share, public KB and portal pages (`DECISIONS-ANSWERED.md:135`, README-ui-set:12); N2 defers the realtime admin pages. Whether "portal pages" in N20 means the customer shell `/portal/*` routes or an embedding of them: not clear (unverified). Depends on D6.

Proposal criteria: **L** = in the F26 launch slice or needed to use it; **P** = a binding decision already defers it; **T** = the inventory says "no ui spec" (build-time only; decide when its unit is scheduled); **owner** = no decision exists, owner picks. The "Proposed" column is my proposal for the owner to overwrite.

| Spec | Routes (inventory) | Basis | Proposed |
|---|---|---|---|
| `ui/shell.md` | `/403`, `/onboarding`, shell frame | README launch slice | L |
| `ui/inbox.md` | `/inbox` | core daily page | L |
| `ui/issue-list.md` | `/team/:team/issues` (tabs Active, Backlog, Board; Cycles, Projects, Views, Queue tabs link to other specs) | core | L |
| `ui/issue-detail.md` | `/issue/:key` | core | L |
| `ui/issue-create.md` | `/new` | core | L |
| `ui/views-search-home.md` | `/home`, `/my-issues`, `/triage`, `/search`, `/views`, `/view/:id` | core | L |
| `ui/preferences.md` | `/preferences`, `/preferences/shortcuts`, `/preferences/notifications`, `/preferences/account` | README launch slice (preferences) | L |
| `ui/responsive-pwa.md` | responsive layouts (no route); PWA parts | README row 1 and 8 | L for responsive, P for PWA (N2) |
| `ui/planning.md` | `/projects`, `/team/:team/projects`, `/project/:id`, `/team/:team/cycles`, `/roadmap`, `/releases` | none | owner (proposed L for projects, cycles; P for roadmap, releases) |
| `ui/customers-support.md` (staff) | `/customers`, `/customer/:id`, `/support/queue`, `/support/ticket/:id`, `/customers/requests`, `/support/csat`, `/support/canned`, `/support/macros` | none | owner |
| `ui/customers-support.md` (customer shell) | `/portal/tickets`, `/portal/new`, `/portal/ticket/:id` | N20 "portal pages" (ambiguous) | owner (P if N20 means these) |
| `ui/knowledge-docs.md` | `/kb`, `/docs` | none | owner |
| `ui/knowledge-docs.md` (public) | `/kb/site`, `/portal/kb`, public KB site (separate origin) | N20, README:12 | P |
| `ui/dashboards.md` | `/dashboards`, `/dashboard/:id`, `/reports` alias | none | owner |
| `ui/dashboards.md` (sharing) | TV wall `/tv/<token>`, `/dashboards/tv`; guest share `/s/<token>` | N20, README:12 | P |
| `ui/reviews.md` | `/reviews`, `/review/:id`, `/admin/reviews`, `/preferences/code-reviews`, `/r/{provider}/{path}`, `/admin/teams/:id/reviews`, `/projects/:id/settings/reviews`; AI guide tab (`reviews.md:41`, `full_ai`) | F29; none | owner (proposed P) |
| `ui/admin-workspace.md` | `/admin/workspace`, `/admin/terminology`, `/admin/blueprints`, `/admin/branding`, `/admin/regional`, `/admin/general`, `/admin/labels`; Realtime section | Realtime: N2 | owner (proposed L for general, labels; P for Realtime) |
| `ui/admin-teams.md` | `/admin/teams`, `/admin/team/:team` | none | owner (proposed L) |
| `ui/admin-access.md` | `/admin/members`, `/admin/roles`, `/admin/groups`, `/admin/auth`, `/admin/customers`, `/admin/access-tools`; Organisations > Sharing (cross-company, `admin-access.md:51`) | none | owner (proposed L for members, roles, groups; P for access tools and Sharing) |
| `ui/admin-fields.md`, `ui/admin-workflow.md` | `/admin/fields`, `/admin/issue-types`, `/admin/workflows`, `/admin/statuses` | none | owner (proposed L) |
| `ui/admin-automation.md` | `/admin/rules` | none | owner |
| `ui/admin-integrations.md` | `/admin/webhooks`, `/admin/integrations`, `/admin/api-keys`, `/admin/oauth-apps`, `/admin/mcp`, `/admin/api-usage` | none | owner |
| `ui/admin-data.md` | `/admin/import`, `/admin/export`, `/admin/audit`, `/admin/retention`, `/admin/glossary`, `/admin/sync`, `/admin/translation`; Local data on devices | none | owner (import is Goal 1 in `00-vision.md`) |
| `ui/admin-sla.md` | `/admin/sla`, `/admin/calendars`, `/admin/escalations` | none | owner |
| `ui/admin.md` | `/admin/security` (security policy); admin frame | none | owner |
| `features/S1-issue-security-levels.md` | `/admin/security-levels` | no ui spec | T |
| `features/F25-billing-plans-instance-admin.md`, `docs/16-editions-and-plans.md`, `jobs-and-schedulers.md` | `/plan`, `/billing`, `/admin/billing`, `/instance`, `/instance/workspaces`, `/instance/licences`, `/instance/ban-preview`, `/instance/abuse`, `/instance/automation`, `/instance/vouchers`, `/instance/jobs`, `/instance/health` | no ui spec | T |
| Doc-only pages (inventory:112-121) | admin notifications; 404, maintenance and banned screens; standalone login; customer profile; Preferences > Sync diagnostics; Realtime settings tab | no spec | T (Sync diagnostics: L, the status chip links to it) |
| Not in the inventory yet | Strict data rules (`admin-workspace.md` 6a); Local data on devices (`admin-data.md` 3a); Admin > Data > Archive (F30); Preferences > Sessions/devices (F26-U50) | specs without rows | add rows; strict data rules and devices follow F26-U48 to U51; Archive follows F30 (D1) |

**Options.**
- (a) Adopt the table with the owner's edits as `README-ui-set.md` section 1b; add a `Tier` column to the generated inventory (`build.py`).
- (b) Group-level tiers only (admin, planning, support, content) without per-route rows.
- (c) Do nothing: every spec stays "built".

**Recommendation: (a).** Without it the YAGNI question stays open for 94 routes, and N5 of the review (require states and shortcuts only for launch pages) cannot be applied.

**Effect on work units.** Depends on the owner's picks; a P or T pick moves that page's UI units out of the launch table (page-level units live in each feature doc's table; not counted here). The edit itself is text plus one script column.

## D5. Short front page with the product objective (C5)

**Facts (verified).** `README-ui-set.md` has no objective, problem, goals, non-goals or risks, and its only product metric rows are "owner TBD" (line 33). The content exists elsewhere: `00-vision.md` (Why, Goals, Non-goals, Principles); README-ui-set:28-32 hold the engineering targets. The page says spec codes are undefined (line 40).

**Draft text for the owner to edit** (all of it taken from existing files; the metric target is blank on purpose):

- Objective: Draqen is a Linear/Jira-style issue tracker with a service desk, built so we own the data and workflow rules (`00-vision.md`). This set specifies its browser UI: one `<draqen-app>` element that embeds in a host dashboard, runs fullscreen, and (after the first release) as a PWA.
- Problem: per-seat cost and no deep customisation, for example no required-field gates on status transitions (`00-vision.md` Why).
- Goals: replace Linear for our own team with no data loss; embed with no cost to the host's main bundle; first load <= 180 KB gz, INP < 100 ms, WCAG 2.2 AA (README-ui-set:28-32).
- Non-goals: as `00-vision.md`, once D6 settles the conflicts (time tracking, wiki/docs product, full ITSM).
- Risks: sync-engine correctness and scope (D1 to D3); size budget (C17); F30 holes (entry criteria); realtime cost (C12).
- One provisional metric (owner to set or replace): share of the team's issue creates and edits done in Draqen after cutover from Linear. Target value: owner TBD. Source: `00-vision.md` Goal 1.
- Codes: define only the codes the first-release specs use, in plain words at first use; rename the collisions: decision rows `S1`-`S9` and `A1`-`A4` in `DECISIONS-ANSWERED.md` get a `B13-` prefix; the query-language reference `F12` in `ui/issue-list.md:47` and `ui/views-search-home.md:3` becomes `F07`; the `D-F26-1` collision is already explained in the F26:1220 row (that row is `D-F26-13` and says the owner's batch 1 answer was logged as `D-F26-1`), so no rename is needed unless you want the batch 1 label unique.

**Options.** (a) adopt this page; (b) adopt it but leave the metric blank until the owner supplies one (my recommendation, with the metric as written above to be confirmed); (c) skip the front page and link `00-vision.md` from the README only.

**Recommendation: (b).** Lowest cost, answers the review's A1, D-M1, D-M2 and comprehension B1, and invents no numbers.

**Effect on work units.** None.

## D7. Scope reversals the review asks for that touch binding text (C10.b, C12.c, C17, catalyst)

None of these is recommended now. Each is a "keep as decided unless you reopen it" item.

| Item | What reopening would change | Binding source | Recommendation | Effect on units |
|---|---|---|---|---|
| Realtime resolver (requested vs effective mode, plan floors, per-team overrides) removed from the launch body, only `poll_interval_s` + `RealtimeTransport` kept (C12.c, zoom A5) | ADR-012 amendments of Nov 18 and Nov 19; F17-U40 and U41; F26-U41 | owner decision and owner ruling, both "binding" | Keep as decided; move the resolver text to 10.1 only (text move, no reversal) | none if text moves; F26-U41 and F17-U40/U41 leave the launch table if reversed (sizes unverified) |
| Pseudo-locale and RTL in CI from the start (C10.b, zoom A10) | `design-system.md:1290` D-ds-21, :1052 | design-system defaults ("unless overridden", :1266) | Keep; revisit when the first RTL language is planned | none counted |
| Preact alias instead of React copy if the first-load cap is threatened (C17, D-M8) | ADR-003 own-React-copy rule | marked "needs a product owner decision (not adopted)" in design-system 7.5 | Not adopted; add the "what moves lazy first" rule only | none |
| Per-channel poll cadence (catalyst B1) | F26 8.6a, F17 poll config | none | Not adopted (Stage 8 N6) | none |
| Size-gated persistence, id leases, drain-and-park, Linear preset, ArchivedRef, lexeme index, user-held unlock key (catalyst B2-B10) | N23, N5, D-07, K1, D-F30-3, D-BDB-8 | binding | Not adopted. B2 is covered by D1 (N23 policy c written into U13) | see D1 |
| Defer encryption units F26-U48 to U51 and F17-U42 to U45 (zoom A3) | batch 14 addendum 2 (B7, +8 units, 11.0 session-days) | binding, price approved Nov 21 | Keep | none |

## D8. Small owner-level items

| Item | Facts (verified) | Options | Recommendation | Effect |
|---|---|---|---|---|
| Role list | `ui/admin-access.md:9-23` lists 12 built-in roles (includes "Product manager", Developer lead, QA, Support lead, Viewer); `adr/008-authorization.md:13` lists 8 templates (includes "Project manager"). | (a) admin-access is the list; update ADR-008 and its status; (b) ADR-008 is the list; cut admin-access to 8; (c) both: 8 templates, 4 more built-in roles clone from them | (a), then mark ADR-008 Accepted | text only; F02 role seeds not checked (unverified) |
| ADR-008 status | "Proposed" (`adr/008-authorization.md:3`) while F02, F19, `DECISIONS-ANSWERED.md` D-09 addendum rely on it | accept / leave | Accept after the role list is settled | none |
| Dashboard header in the engine | F26:576 lists dashboards as server-first; F26:616 lists `Dashboard (header only)` among core adapters; `ui/dashboards.md:34` follows 616 | (a) header is a core adapter (fix F26:576 wording); (b) server-first (remove from F26:616 and dashboards.md:34) | (b): matches N1 = C ("everything else server-first") and README-ui-set:10 | F26-U12 adapter list shrinks by one row; size unchanged |
| Copy-link chord for read-only issues | F30:409 uses `Mod+Shift+.`, which 08:181 binds to "copy branch name" in scope `issue`; 08 has no copy-link row | (a) no chord, command-menu entry only; (b) assign a chord in 08 | (a) | none; F30 is deferred under D1 |
| Fullscreen host scroll lock | F26:438 locks host scroll; `design-system.md:445` and :33 forbid host writes | (a) remove the lock (host element covers the viewport); (b) allow a fourth document write | (a) | none; check F26-U03 acceptance (unverified) |
| Forced-sign-out loss | See D3 sub-question | accept / reopen N5 c | accept | none |
