# Draqen HANDOFF (rewritten Dec 3 2026 for a fresh session with zero context)

**Read order:** this file, then `ROADMAP.md` (phases, built versus planned), `TODO.md` (every open item, prioritised, with owner or assistant), `docs/features/DECISIONS-ANSWERED.md` batches 31 to 38, 38a and 39 (the newest decisions and open questions; 38a is the docs sync of PRs #51 and #34, **39 records the owner's answers of Dec 3 2026**: batch 38 adopted, batch 7 plan approved; batch 40 is reserved for the next answers), `docs/build/WAVE1-BATCH7.md` (next code batch, **approved**, baseline `b093f51`, 9 units), `docs/review/simplification-evidence-ledger.md` (rule D-B and the proposed spikes S14 to S21). A fresh session started in the repository root also has three local, gitignored files next to this one (`LOCAL-HANDOFF.md` rules learned and local state, `LOCAL-PRIVATE.md` account and database ids, `NEXT-SESSION-PROMPT-LOCAL.md` the start prompt); they are never committed.

Every number below was re-run or re-read on Dec 3 2026 unless marked UNVERIFIED. Nothing is "in flight": there are no open pull requests in any repository.

## 1. Purpose and product
Draqen is a self-hostable issue and project tracker that combines Linear's speed with Jira's workflow power and adds a service desk (customers, SLA, email, knowledge base). It embeds in an existing host dashboard (React 17, Firebase auth) as a Shadow DOM web component and also runs standalone. Backend: Go on AWS serverless (one `api` Lambda plus workers), Postgres (Neon by default). UI: plain JavaScript with JSDoc, React 19, Redux Toolkit, local-first sync engine (ADR-012). REST + OpenAPI, Linear-style conventions. Many companies can share one deployment (ADR-013). The product is personal property of the owner under a strict proprietary licence (drafts in each repository's `LICENSE`, lawyer review pending, nothing is public). Launch happens only when everything planned is finished: phases are build waves, not releases. Status: the docs and a clickable mock are complete to a high degree; **backend code has started (Wave 1, platform kit F00)**; no UI production code, no deployed AWS resources.

## 2. Where everything is (root `<DRAQEN_ROOT>/`)
| What | Path or URL |
|---|---|
| Start the mock and hub | `cd draqen-mock-ui && npm run dev:all` (hub sync, catalogue embed, vite); hub http://localhost:5173/#/hub, mock http://localhost:5173/ (`?persona=support_agent&plan=Pro`), diagrams `#/diagrams` |
| DB explorer (380 tables, offline) | `docs/db/explorer/index.html` (also http://localhost:5173/db/explorer/); deep links `#table=issues` |
| Browser DB explorer | `docs/browser-db/index.html` |
| Plan summary, reviewer pack, docs index | `docs/PLAN-FOR-REVIEW.md`, `docs/REVIEW-PACK.md`, `docs/README-docs-index.md` |
| Binding owner decisions | `docs/features/DECISIONS-ANSWERED.md` (batches 1 to 38 and 38a), `docs/14-discovery-questions.md`, `docs/features/DECISIONS-FDOCS.md` |
| ADRs | `docs/adr/001..015` (+ `001-addendum-neon.md`). 013 and 014 are **Proposed**; 015 is the work hierarchy (Initiative > Project > Epic > Issue > Sub-issue), amended Dec 2 and Dec 3 2026 (sections 13.1 to 13.10) |
| Data model | `docs/data-model/00..06`, `96/98/99`; generated reference `docs/db/` (`build.sh`, `audit.py`, `EXTRACT-REPORT.md`, `DATA-MODEL-FIX-LIST.md`); browser database `docs/browser-database.md`, `docs/browser-db/` |
| Catalogues | `docs/catalogs/` (permissions, events; addenda in `catalogs/addenda/`, merged by `catalogs/tools/merge.py`) |
| Features | `docs/features/F00..F30` (+ `F06b`, `S1`, `F29-mock-coverage.md`, `INTEGRATION-REPORT.md`); UI specs `docs/ui/*.md` (the issue menu is `ui/issue-context-menu.md` and `ui/issue-list-surfaces.md`, planning is `ui/planning.md`) |
| Build order, units, skip list | `docs/19-build-order.md`, `docs/tools/work-units/` (`build.py`, `skiplist.py`), `docs/build/SKIP-LIST.md`, `docs/build/SEQUENCE.md`, batch plans `docs/build/WAVE1-BATCH1..7.md` (1 to 6 merged, 7 is approved and not started) |
| Review evidence | `review/` at the repository root (per-PR reviews, resolutions and merge reports of Wave 1, UI and API review rounds, Linear observations). **Untracked until a sanitising scan is done** (TODO housekeeping); sanitised copies of what matters are in `docs/review/` |
| Spikes | `docs/spikes/` (briefs S1 to S13, SL1 to SL3b, reports, `PATCH-LOG.md`, README with go/no-go table); scratch code `spikes-work/` (untracked, large, not backed up yet) |
| Other docs | `jobs-and-schedulers.md`, `design-system.md`, `testing-strategy.md`, `ci-cd.md`, `i18n-keys.md`, `reuse-architecture.md`, `15-performance-budget.md`, `16-editions-and-plans.md`, `glossary.md` (Linear names first) |
| Repos (GitHub, private, owner account) | `draqen-docs` (this repository, root), `draqen-api` (Go code, own clone at `draqen-api/`), `draqen-ui` (scaffold and review copies, `draqen-ui/`), `draqen-mock-ui` (review mock, `draqen-mock-ui/`) |
| Review prompts | `GOLDFISH-REVIEW-PROMPT.md` (independent review, run by the owner in a separate session), `SL-SPIKES-PROMPT.md`, `NEXT-SESSION-PROMPT.md` (old, superseded by the local prompt) |

## 3. Current state (Dec 3 2026)
### 3.1 Code: `draqen-api` (Wave 1, platform kit F00)
- **51 pull requests, all merged, none open** (`draqen-api` main `b093f51`, Dec 2 2026; verify with `git -C draqen-api ls-remote origin refs/heads/main`). 46 carry a unit id (F00 units and F27-I47; one of them is the U58 follow-up #51), 5 are fix PRs (#37 lint performance, #39 Docker volume leak, #48 flaky generator tests, #49 scheduler grants, #50 CI repair). The full list with dates is in `ROADMAP.md` section 2.
- Batches: 1 to 5 (Nov 23 and 24), batch 6 (Nov 24 to Dec 1: U95, U87, U79, U63, U58, U88, U13, U16 and fixes). **Two more PRs merged after batch 32 and are now documented (batch 38a):** #51 the limiter and relay definer-interface follow-up (W1B6-3 and W1B6-4, Dec 1, `8e544e5`; migration `...000520`; `draqen_system` has no privilege on `rate_limit_buckets`; tenant envelope and inbox claim through `ops.read_outbox_envelope` and `ops.claim_consumer_inbox`) and **#34 F00-U29 tenant-isolation and RLS security suite (Dec 2, `b093f51`, five review rounds; `internal/platform/testkit/security/`)**. Exemptions that remain until U97: the marker file `internal/platform/ratelimit/.u97-pgstore-landed`, the `rate_limit_buckets` seed-plan exemption, the inert `system_buckets` policy (a later contract migration drops it). Batch 7 has NOT started: no branch or PR exists for it.
- Test and process facts: every unit PR so far had real Blockers found by independent review (about 15 finding rows per PR); lints and test suites need two review rounds. CI: PR title must be a conventional commit; `dbtest` takes about 15 minutes; `golangci-lint` is removed until a zero-baseline hygiene unit exists; `platform-checks`, `dbtest`, `smallfiles` are the gates.
- Code facts that bind new work: migrations are timestamp-ordered (`migrationlint` refuses a lower timestamp than main; last applied name `20260101000520_limiter_relay_grants.sql`; U29 added no migration; check main); roles and grants are in U58 (`draqen_app`, `draqen_system`, `draqen_definer`; only RESTRICTIVE policies narrow); `app.set_context` is definer-owned, so U66 must change it through the reviewed definer path.

### 3.2 Docs: numbers (run the commands of section 10)
- `python3 tools/work-units/build.py` (from `docs/`): **1,227 counted units, 0 problems, 1,433.5 session-days, critical path 22.0 days (15 units)**; 83 units and 86.0 session-days are tagged `after` (after the first release, not counted); `skiplist.py` skip list **103 units, 110.5 days**.
- `python3 catalogs/tools/merge.py`: **452 permission atoms, 854 events, 96 plan keys, 0 conflicts**.
- `bash db/build.sh --no-validate`: **380 tables, 5,390 columns, 613 explicit FKs, 878 edges, 838 indexes, 294 CHECK**; `python3 db/audit.py`: tenant tables 344, polymorphic 96, `fk_no_index` 4. The full validation (Mermaid and Playwright, 29/29) was last run Nov 22; the DDL applies to an empty PostgreSQL 16 with 0 errors. The table `initiative_issue_labels` (batch 38, owner-adopted in batch 39) is in the model as 5.18 (the 380th table); it is built after the first release.
- Docs written, by owner-answer batch (details in `features/DECISIONS-ANSWERED.md`): batches 26 to 28 settings parity, hierarchy and names; 31 and 32 Wave 1 batch 6; **33 issue menu pass** (all proposals awaiting owner); **34 initiatives with multiple parents (owner-approved) and the evidence rule D-B**; **35 a project may belong to several initiatives**; **36 and 37 initiative parity (status, priority, labels, saved views, server-side resolve of hierarchy conflicts, shared label set, lead team and private initiatives after the release)**; **38 issue labels attached to an initiative, delete with Convert to a label, conversions (proposals, ALL ADOPTED by the owner in batch 39)**; **39 owner answers of Dec 3 2026: batch 38 adopted (380 tables), batch 7 plan approved with the CI hygiene unit F00-U100**.
- **Rule D-B (owner-approved Dec 2 2026):** no simplification of plan or schema without evidence; no feature is removed, weakened or deferred to simplify; all Linear functionality stays required. Evidence ledger: 91 rows, 0 adopted; proposed spikes S14 to S21 (none run).
- Open owner decisions: see `TODO.md` section 7 (all open questions of batches 31 to 38, deduplicated, each with a recommended answer).

### 3.3 Mock and UI
- `draqen-mock-ui`: Linear-first names, initiatives, epics, settings shell, 91 inventory routes, 12 personas. Last recorded numbers (Nov 26, re-run to confirm, UNVERIFIED today): lint and 189 tests pass, first load 159.3 KB gzip (target 160, cap 180). `origin/main` is `bed117d`. Not done in the mock (all in `docs/review/ui-design/MOCK-TODO.md`): rows 6 to 9, 12, 15, the issue menu rows M-MENU-1 to M-MENU-22, M-KEY-1 to 3, initiative rows M-INIT-1 to M-INIT-10, roadmap group-by initiative, per-team project status override.
- `draqen-ui`: scaffold and review copies only; tooling never run (`npm install` untried; versions are guesses). No UI code starts before the platform kit and the owner's go.

### 3.4 Spikes
- **Done:** S1 Floci (GO with fallbacks), S2 collab (GO, optional), S2b lock default and polling (GO), S3 TipTap in Shadow DOM (GO), S5 bundle (PASS), S7 sync engine (GO), S8 visibility perf at 1M issues (GO with changes), SL1 NO-GO (own DnD), SL2 charts GO-with-fallback and graph libraries NO-GO, SL3 jsdiff GO, SL3b Shiki conditional (run).
- **Run on Neon (Nov 26):** S4 step 12 (`SET LOCAL ROLE` through the pooler) passed on the spike project; other Neon arms not measured.
- **Not run:** S4 (rest), S6, S9, S10, S12, S13 (briefs written); S11 not written; S14 to S21 (ledger proposals); real-AWS confirmations of S2 and S2b. The AWS ceiling (USD 98) is not approved; no AWS resource has been created.

### 3.5 Open threads the last sessions left
- **Docs sync for #51 and #34: done in batch 38a** (branch `docs/sync-pr51-pr34`, awaiting the owner's merge), including the refreshed `WAVE1-BATCH7.md`; batch 39 (same branch) records the owner's answers. **STILL UNVERIFIED which of the 17 U29 table decisions the owner approved before the merge** (question 1 of batch 38a; the owner replied only "Recommended: tell me"; the owner must state it).
- Uncommitted local work in the owner's checkout: `review/` evidence folders, a `.gitignore` change (two lines for the local files), the old local clone of the docs repository is behind `origin/main` (do not edit it; fast-forward it after confirming no conflict).
- Stale temporary worktrees under the system temp `opencode` folder (they vanish on reboot; their branches are on GitHub or merged).

## 4. Binding owner decisions (from DECISIONS-ANSWERED.md and ADRs; do not re-ask)
The first block is the long-standing set (batches 1 to 16, re-verified in the Nov 20 rewrite); the block "Added Nov 21 to Dec 3 2026" after it carries the later binding rules.
**Stack and platform**
- Go backend on AWS serverless; **AWS Lambda is the primary launch target** (other shapes in ADR-014 / `portability.md` stay planned or optional; Oracle Autonomous DB is not supported, Postgres is the anchor).
- **Neon is the default database in every environment including production** (`dbAccess=neon`); `rds`, `rds-proxy`, `pg` (self-hosted) remain selectable. Neon region = Lambda region (no Neon ap-south-1).
- Tenancy: **pooled (shared Postgres + RLS) is the default tier**; dedicated/silo DB for large or regulated companies; schema-per-company deferred to wave 2 (D-MC-2 default).
- UI: plain JS + JSDoc, React 19, Redux Toolkit. First-load budget **180 KB gzip**, target 160. UI languages mirror the dashboard: `en` + `en-AU/GB/US`, `es`, `es-MX`, `fr`, `fr-CA` (BCP-47 ids), regional fall back to base.
- Region configurable per deployment; our production is multi-region, primarily us-west-2 (note: spikes use us-east-2). RPO 5 min, RTO 4 h; automatic failover is a switchable profile. Budgets dev $30, staging $60, prod $150. Evergreen browsers, Safari 16.4+. External pen test before launch, then yearly.
- PNG/PDF report renderer built but OFF by default (`reportsRenderer: off`).
**Realtime and collaboration**
- Hybrid realtime design, but **push is OFF by default** (`features.push`); `realtime.mode` poll|hybrid|push per workspace/team; polling interval 1-60 s, default 5 s; effective mode computed server-side. Our own production starts with push OFF and collab OFF; every feature is enabled one by one per use case.
- Collaborative editing: **default OFF**, highest plan only, superadmin can enable per workspace as paid add-on; editors per room default 10, workspace admin 2-20, above 20 superadmin only (instance cap 25 = tested). **Default document mode = single-editor lock** (heartbeat 30 s, expiry 90 s, takeover 60 s, autosave 5 s). Collab WebSocket deploys only if `features.collab`.
**Plans, seats, billing**
- Free plan = Linear's limits only (2 teams, 250 issues, 10 MB uploads), no extra customisation caps; archived issues DO count toward the 250.
- **Seat policy: everyone counts** (staff, customers, guests; `seat_policy=all_humans`). Risk recorded: about 4.5x Jira Service Management at 5 customers per agent, 15.6x at 20. Alternatives switchable per plan with no code change; review after six months of hosted sales.
- Sub-team depth: Plus 1 level, Enterprise 5. Knowledge base = Plus and above. SLA from Plus. Prices set later in data (USD first). Usage limits pause the feature, no overage in v1. No credit for removed seats mid-term. Self-hosted without licence = 30-day Enterprise trial, then Free.
- Only the instance superadmin creates workspaces (self-service signup flag exists, off).
**Ban, legal, superadmin**
- Trial 30 d, then 30 d grace, then **BAN** (no read-only by default). Banned: no export, import, API/UI data egress; machine-readable flags (`account_banned`, `data_extraction_prohibited`); best-effort automation detection reported to superadmin; superadmin can grant read-only per scope or re-enable. Applies to deployments we host; **needs legal review** (GDPR portability, trial-abuse hashing).
- **Superadmin support access to company data: audited, time-limited grants only**, no standing read access (ADR-013 default). Break-glass recovery link off by default.
**Security and identity**: auto-link by email only from trusted issuers; IP allow-list applies to API keys/OAuth tokens by default (admin can switch off); customer admins invite only customer users and only verified domains (superadmin can enable any address per workspace); cross-company grants via `organization_grants` (default off, Enterprise); SLA alerts bypass quiet hours; webhook auto-disable after 5 exhausted deliveries (3-20 configurable); translation can be disabled per customer and per security level; time logged per person visible to anyone with analytics access for the team.
**Integrations and misc**: Slack/Teams replies are internal by default (`#internal`, `#customer`/`#external` tags); one shared Slack/Teams app per instance; Jira Cloud API + Jira Server/DC file and REST; two-way sync enabled for our workspace first; Salesforce and HubSpot connectors at launch; audit sinks S3 + webhook first; roles workspace-wide; customer emails from the support address (staff names per team/project optional); cancelled tickets excluded from SLA compliance by default; KB review optional.
**Shortcuts**: composer leader chord `Mod+Shift+Space` then letter; `N` claim in queue; rule editor `T` / `Mod+Shift+Enter`; fullscreen `G F`; log time `W`. Conflicts table in `docs/08-keyboard-shortcuts.md`.
**Browser DB decided**: `sync.max_issues` hard ceiling 100,000 (ADR-012 wins, F26 patched); always wipe on logout, no knob (D-BDB-1, D-BDB-10).
**Process**: Goldfish (EGM) independent review of PLAN-FOR-REVIEW.md runs in a separate owner-started session; run S9 and S10 with the AWS spikes; Neon later (owner has not created a project or key).

**Added Nov 21 to Dec 3 2026 (binding):**
- **Rule D-B (Dec 2):** no simplification without evidence; no feature cut to simplify (`docs/review/simplification-evidence-ledger.md`).
- **Work hierarchy (ADR-015):** Initiative > Project > Epic > Issue > Sub-issue, no Company layer; initiatives may have several parents (up to five levels, cycle-safe); a project may belong to several initiatives but never to an initiative and one of its ancestors or descendants; the only storage is the join table `initiative_projects` (no `projects.initiative_id` column); rollups count each project once per initiative; a hierarchy conflict is rejected by default with an opt-in server-side `resolve` (exact link ids, one transaction); initiative statuses Proposed, Planned, Active, Completed, Canceled (default Planned); initiative priority, labels (one shared label set with `applies_to`) and saved views in the first release; lead team and private initiatives after it (owner-approved in principle).
- **Delete flow (Dec 3, batch 38):** deleting an initiative always offers Convert to a label (concept approved); an issue is counted once per initiative; initiative editors (`initiative.edit`) attach and detach issue labels. Adopted by the owner Dec 3 2026 (batch 39: computed rollup, after the first release, conversions subset, limits of 20 labels and 5,000 projects); the endpoint and dialog details are the assistant's design under those answers.
- **Process rules:** Linear names win in user-facing text (batch 28); a person in two workspaces is one seat in each; manual checks are build-phase test cases; repos are private on GitHub under the owner account; the Goldfish re-review precedes later waves.

## 5. Open decisions
All open owner questions (batches 31 to 38, the older D-MC, D-PRC, Goldfish, legal and spike items) are collected and deduplicated, each with a recommended answer, in **`TODO.md` section 7**. Ask them in batches of five and record the answers as the next numbered batch in `features/DECISIONS-ANSWERED.md`. Resolved lists that used to sit here (D-DB-1..9, D-BDB, API docs reviews D-01..D-19 and R2, UI library spikes) stay recorded in their batches and in section 4 of this file.

## 6. AWS spike runbook (execute in the next session after showing the plan)
Owner authorisation: use the default dev AWS account (its id is in the local private notes, never in tracked files), create and destroy ONLY what we create, never delete or modify existing resources, never use us-west-2.
- **Account**: profile `default` (static IAM user), account **<SPIKE_AWS_ACCOUNT_ID>**. First command: `aws sts get-caller-identity --profile default`; if the account id differs, STOP. Do not modify AWS profiles or config. Check permissions read-only first (`aws iam get-user`, CloudFormation `ValidateTemplate`); if insufficient, report the exact denied actions and ask.
- **Region**: **us-east-2** (Ohio), never us-west-2 (same price as us-east-1, full coverage, 0 CloudFormation stacks when checked Nov 19, so no overlap with company resources). Re-check `CDKToolkit` in us-east-2: if absent and we bootstrap it, destroy it at the end; if present, do not touch.
- **IaC**: AWS CDK TypeScript in `spikes-work/aws/` (to create). Dedicated VPC, no NAT gateway, no `0.0.0.0/0` on 5432, not the default VPC. Names `dqspike-<spike>-...` (no em dashes); tags `draqen-spike=<Sx>`, `draqen-owner=ai-session`, `draqen-ttl=<YYYY-MM-DD>` via a CDK Tags aspect.
- **Safety**: destroy only with `cdk destroy dqspike-*` and by tag query `draqen-spike`; before any deletion print the resource list and verify every name starts with `dqspike-` and carries the tag; never `--force` on unknown stacks; tagged AWS Budgets alarm at 50% and 80% of the cap; stop load at 80%, destroy at 100%. No secret values in context (Secrets Manager generated credentials, never `get-secret-value`).
- **Caps (prices UNVERIFIED, verify with Pricing API)**: S4 USD 40, S6 25, S2 confirm 8, S2b confirm 7, S9 10, S10 8 = **98 proposal ceiling**; realistic 25-55 for the first four. Real company money. Get owner approval of the ceiling after showing `cdk diff` and the estimate.
- **Neon arms**: PENDING until the owner exports `NEON_API_KEY` / `NEON_DATABASE_URL`. Order: AWS spikes first with `rds` / `rds-proxy` arms and all Lambda/API Gateway/WebSocket parts; Neon arms (S4, S8 H14, S9 optional) afterwards from the EC2 harness or a laptop; mark Neon rows `NOT MEASURED, PENDING` meanwhile.
- **Method**: scripted and autonomous. Load host: one `c7g.medium` EC2 in the same region/VPC, reached via SSM (no SSH); Go/Node clients, `hey`, `ws` clients, CloudWatch, `aws ce`. "48 hours" in briefs is the maximum infrastructure lifetime, not continuous testing.
- **Schedule**: Day 0 write CDK stacks and harness (no cost), local parts of S9/S10 on Docker/Floci; Day 1 morning deploy S4 stack, cold-start sampling (500 forced cold starts per memory 256/512/1024/1769 MB x rds / rds-proxy), burst 100 to 500 with reserved concurrency 40, proxy pinning, RLS through the pooler, then destroy; Day 1 afternoon S6 profiles A-D plus the 2 h 24 min soak while writing reports, S2/S2b confirmations in the same window; Day 2 S9 (RDS pair, logical replication) and S10 (SQS fair queue vs FIFO vs dispatcher), one AWS-deploying session at a time, then destroy everything and prove zero `dqspike-*` resources and no leftover bootstrap or cost. S4 and S6 never run load together; at most two AWS-deploying sessions.
- **Stop conditions**: account mismatch, denied permissions, cap 80%/100%, any resource without the prefix/tag in a delete list, unexpected pre-existing stacks, owner says stop.
- **Deliverables**: `docs/spikes/reports/S4-report.md`, `S6-report.md`, `S9-report.md`, `S10-report.md`; addenda in `S2-report.md` and `S2b-report.md`; updated go/no-go table in `docs/spikes/README.md`; doc patches per verdicts (ADR-011 sections 5/7, F00:U05 defaults, F27, F17, F26 transport, ADR-013 move defaults) logged in `PATCH-LOG.md`; teardown proof (empty tag query).

## 7. What is NOT done
- No production UI code; `draqen-ui` tooling never run. No AWS resource created, no CDK app, no live Neon measurements beyond S4 step 12. Spikes S4 (rest), S6, S9, S10, S12, S13, S14 to S21 not run; S11 not written.
- Wave 1 is not finished: batch 7 not started; U15, U20, U21, U23, U24 and the F01 and F02 identity modules are open (see `ROADMAP.md`). All feature modules F01 to F30 are docs only.
- Goldfish (EGM) re-review of `draqen-api` and `draqen-ui` before the later waves, ADR-013 and ADR-014 approval, legal reviews (ban text, licence, terms), the public-readiness pass: not done.
- `golangci-lint` zero-baseline unit not numbered; `system_buckets` contract migration and the U97 marker file are open housekeeping (`TODO.md` section 9).

## 8. Next steps in order
See `ROADMAP.md` (waves, order of feature modules, spikes) and `TODO.md` (checklist). In short: (1) verify state (section 10; the docs sync of #51 and #34 is batch 38a); (2) ask the owner the open decisions in batches of five; (3) execute batch 7, approved Dec 3 2026 (U99 first, then U96, U66, U85, U64, U98, U59, U97 and last U100 per `WAVE1-BATCH7.md`) with the implementer, reviewer, fixer and one-merger process; (4) mock and docs items; (5) AWS and Neon spikes after the owner approves the ceiling; (6) public-readiness pass and the Goldfish round before anything becomes public.

## 9. Working rules
- Docs and mock work is free; code goes only through reviewed PRs in `draqen-api` (one PR per unit, never merged by its author, ONE merger agent per batch with a progress file). No code in `draqen-ui` before the owner says so.
- No secrets anywhere (docs, logs, chat); prefer IaC and no em dashes in AWS names; real account, database and project ids live only in the local private notes. Use placeholders such as `<DRAQEN_ROOT>` and `<SPIKE_AWS_ACCOUNT_ID>` in tracked files.
- Mark every unverified claim (prices, provider limits, browser behaviour, Linear behaviour not read from a source). Everything the assistant decides while the owner is away is labelled "proposal awaiting owner"; owner-approved items carry the date and id.
- Writers edit only files they own; shared catalogues change through `catalogs/addenda/` then `merge.py` (0 conflicts). Before a docs commit run `python3 tools/naming-check.py` (clean), `build.py` (0 problems), `skiplist.py --check`, `merge.py`.
- Evidence first: every review finding gets a failing test or repro on the unmodified head before any fix; no evidence, no code change. Rule D-B applies to every simplification.
- Git: identity `30901306+manish96170@users.noreply.github.com` only; verify every push with `git ls-remote origin refs/heads/<branch>` equal to `git rev-parse HEAD`; the global GitHub account can flip, so set the token per shell chain and never switch accounts (see the local handoff). Never touch Docker containers or volumes you did not start; no prune.
- AWS: never touch pre-existing resources; create and destroy only `dqspike-*` resources; never use us-west-2 for spikes; no change to `~/.aws` profiles.

## 10. How to verify the state quickly
```
cd <DRAQEN_ROOT>/docs
python3 tools/work-units/build.py | head -4         # units=1227 problems=0, 1433.5 days, after=83 units 86.0 days, critical path 22.0
python3 tools/work-units/skiplist.py --check         # skipped_units=103 skipped_days=110.5 ... unchanged
python3 catalogs/tools/merge.py | tail -1            # atoms=452 events=854 conflicts=0
python3 tools/naming-check.py | tail -1              # naming-check: clean
bash db/build.sh --no-validate | tail -4             # 380 tables; the full run (bash db/build.sh) takes longer and starts a browser
python3 db/audit.py | tail -8
node browser-db/test_explorer.js | tail -3
cd ../draqen-mock-ui && npm run check | tail -6      # lint + tests; npm run size; npm run build; the smoke scripts one at a time
cd .. && git -C draqen-api ls-remote origin refs/heads/main   # b093f51 on Dec 3 2026
aws sts get-caller-identity --profile default        # must be <SPIKE_AWS_ACCOUNT_ID> before any AWS work
```
