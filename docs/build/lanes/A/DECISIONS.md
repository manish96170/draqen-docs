# Decisions, Lane A: platform, infra, SDKs, billing

Scope: F00 platform kit (34.5 days), F25 billing, plans, instance admin (67), F27 infra, deploy, observability (74), F28 SDKs, CLI, MCP, explorer (52).
Remaining: ~228 session-days (Dec 9 2026 snapshot). Migration hours 00 to 03.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 15 2026: KB-1 eval gate ratchet (Michael's own call, not an owner decision)
- **MICHAEL (CEO), Dec 15 2026:** the KB-1 eval gate starts at hit@3 >= 0.8. It may only be raised (ratchet up) by a docs PR that shows the measured score. It is never lowered without an owner decision.

### Dec 14 2026: OWNER ANSWERED (Option A), contract guard of F27-I19 without live version probes
- **OWNER (answered Dec 14 2026, "Option A"; recorded as B60-I19 and D14-1):** accept the merged guard (api #205, merge `768150d4`: migration ledger plus `platform.app_releases.min_compatible_release`, as `up with allow_contract` already enforces) as a first version. The live probes of F27 9.3 (list live Lambda alias versions, query the container fleet's `/v1/version`) are the uncounted follow-up unit F27:I19-probes (lane A, Britani), gated behind the AWS spike (A1, B58-SPIKES). Claim: `docs/build/claims/F27-I19-probes.md`. Counts unchanged.

### Dec 13 2026: which tick carries the four 02:00 kinds (not an owner question)
- **LANE PROPOSAL (Britani, Dec 13 2026, not owner words):** F27-I36 seeds `system.partitions`, `system.retention`, `system.change_log_purge` and `notifications.purge` under the schedule `tick-daily-0200`, whose payload is `["tick-daily-0200"]` per the confirmed payload shape (the docs settle the cadence, daily 02:00 UTC, but not a per-kind slot, so no finer slot is invented). This supersedes the earlier open question that pointed at `tick-retention`: the schedule name stays `tick-daily-0200` as built in api #194 and #199. Michael can overrule in the F27-I36 review. No owner answer is needed.
- **Open, no owner answer needed yet:** unregistered ticks (`tick-10m`, `tick-daily-0330`, `tick-weekly`, `tick-daily`) are skipped via `testdata/ticks/feature_owned.json` until F27-I36 registers them.

### Dec 12 2026 owner decision: dotted names are job kinds, not ticks
- **DECIDED B59-TICK1 (owner, Dec 12 2026):** `system.daily`, `usage.rollover` and the other dotted names are JOB KINDS run by ticks (`tick-jobs`, `tick-1h`, `tick-daily-0330`), not schedulable ticks. The scheduler tick-name rule (`tickName` in `internal/platform/scheduler/sched.go`) must NOT accept dotted names. The eight AWS schedules stay; see B59-TICK1b below for the CDK `ticks` arrays and golden payload. Sources: `F27` Schedules table; `docs/jobs-and-schedulers.md` sections 4 and 5.
- **Britani, action:** the widening (regexp `^[a-z][a-z0-9_.-]{0,62}$`, "dotted tick names", merged with api #194, F27:I08) is reverted, and the dotted names are registered as job kinds dispatched by the right tick (for example `system.daily` by `tick-1h`, `usage.rollover` by `tick-daily-0330`; this mapping is derived from the docs, not owner words). No open api PR does this yet; it is a follow-up unit. Doc and test text that names dotted ticks is corrected in the same PR.
- **DECIDED B59-TICK1b (owner, Dec 12 2026, clarification of B59-TICK1):** api #194 also put dotted names into the CDK `ticks` arrays and the golden payload, so the revert unit F27:I08-fix must (1) restore the strict `tick-*` regexp in `internal/platform/scheduler/sched.go` and remove `dotted_names_test.go`; (2) change `lib/config/ticks.ts` and the golden payload so job kinds no longer travel in `ticks` (the eight AWS schedules stay; the earlier wording that CDK and golden are unchanged is superseded); (3) Britani proposes the payload shape and Michael confirms. Proposal, not owner words: option 2, the physical tick (`tick-jobs` or the named batch tick) resolves due job kinds from `job_schedules`, so no kind names travel in the payload; option 1 is a separate `kinds` field. Not allowed: a compatibility translator that leaves non-ticks in `ticks`, unless Michael approves.

### Dec 12 2026: tick payload shape confirmed (F27:I08-fix, B59-TICK1b step 3)
- **CONFIRMED by Michael (CEO), Dec 12 2026:** Britani's payload shape from api #199 (a lane proposal under B59-TICK1b, not a new owner decision). `ticks` holds only `tick-*` names; a schedule that would be empty lists its own name (`tick-daily-0330` sends `["tick-daily-0330"]`, `tick-10m` and `tick-weekly` likewise); `tick-1h` lists `["tick-cycles","tick-audit-anchor","tick-daily"]`; the physical tick resolves due job kinds from `job_schedules`. The separate `kinds` field is rejected. F27 section 6.4 and the F27:I08 acceptance row now say this.
- **Derived from the docs, not owner words:** `tick-daily` in the `tick-1h` list (events.md section 6 defines `tick-daily` as the hourly tick that dispatches `system.daily`).
- **OPEN QUESTION (lane A, Britani to settle with Michael):** which tick dispatches the four `tick-daily-0200` kinds `system.partitions`, `system.retention`, `system.change_log_purge`, `notifications.purge`. Docs finding: events.md section 6 has a tick `tick-retention` (daily 02:00 UTC, retention policies, partition create/drop) and jobs-and-schedulers sections 4 and 5 attribute those kinds to `tick-retention`; F27 6.4 lists `tick-retention` as the schedule's tick and the four kinds as its work. So the docs point to `tick-retention` (payload `["tick-retention"]`) rather than `tick-daily-0200`, but they never say it in one place, and the schedule name `tick-daily-0200` is not an events.md tick. Not put in the owner queue because the docs nearly settle it; confirm in the F27:I08-fix review.

### Dec 11 2026 sync 10: owner answers and implementations
- **DECIDED B58-PERM1 (owner "ok", Dec 11 2026):** implemented in api #186. The owner CONFIRMED both readings on Dec 11 2026 (B58-PERM1-CONFIRM): `submitReview` `any` over `[review.comment, review.approve]` and `listSlaOverrides` `[sla.report.read]` with `sla.override` as a scope filter.
- **DECIDED B58-CI3:** implemented by api #183 and ui #29; `CI_IMPACT_MODE=select` set on both repositories (Dec 11).
- **DECIDED B58-EMAIL1:** implemented in api #185. **OWNER:** approve the narrow role-switch allowlist entry `f16ResolverFile` / `providerResolverWindow`.
- **APPROVED-pending-access B58-SPIKES ("ok for spikes", Dec 11):** week of Dec 21; owner provides a dev AWS account and role and a Neon project.
- **RECOMMENDATION awaiting owner OK B58-SUPPORT-BP:** unchanged, no answer.
- **OWNER or lane F:** commit the `stories-vrt` baselines of ui #30.

### Dec 11 2026 owner answer: U108 hard-coded months KEEP
- **DECIDED (owner answer given by Michael on Dec 11 2026):** the hard-coded partition months 2026_12 to 2027_02 of F00-U108 (`integrations_core`, `rule_runs`) KEEP. No contract-phase drop now. Revisit when the contract phase for `platform` is opened. Context: the partition creator bootstrap (api #184) leaves them in place; DROP is refused in an expand file by migrationlint (`expand-drop`).

### Dec 11 2026 sync 8: DECIDED owner decisions A1, A3, A4, A5 (given Dec 10 2026, batch 57; landed)
- **DECIDED A1:** F00-U43 (tenant resolver) is released by the owner and is merged (api #158). F00-U44 and F00-U30 stay gated until the AWS and Neon spikes run. Still OWNER from #158: the error mapping for suspended and pending_deletion writes (built as `ErrTenantReadOnly`, `ErrPlacementFailed` added).
- **DECIDED A3:** multi-atom `x-permissions` lists ALL atoms; `x-permissions-mode: any|all` (default `all`, valid only with two or more atoms) is a canonical extension (api #166). Every lane sweeps its own fragments; swept so far: kb, reviews, customers (api #177), integrations, webhooks-apikeys-oauth, platform, developer-platform, rules (api #176). Open: lane C sweep (api #175), the sla and docs sweep (in flight), identity, issues, issue-detail (lane B, not started).
- **DECIDED A4:** `[none]` for public operations (only with `x-auth: public` or `security: []`); `[authenticated]` for any signed-in user (only with `x-auth: bearer`, no atom). Both must be the only entry. The three `authenticated` rows left the allowlist in api #166.
- **DECIDED A5:** catalogue keys `sla.policies.max`, `sla.calendars.max` and `docs.collab` exist (docs #97; snapshot sync api #168, 96 to 99 keys).
- PROPOSED-BY-LANE-A, awaiting owner OK (B58-PERM1, Dec 11 2026): body-dependent atoms stay out of `x-permissions` (only always-required atoms), documented and handler-checked, `x-permissions-conditional` later. Until then the sweeps record the stricter `all` where neither any nor all fits. Still OWNER: `x-source`, `x-audit`, `x-write-envelope`, docs entitlement gating versus RULE-10, the batch maximum.

### Dec 11 2026 owner answers (batch 58)
- DECIDED B58-CI3: `CI_IMPACT_MODE=select` now on api; FULL on every push to `main` and merge group; scheduled run second net; rollback `CI_IMPACT_MODE=full`. DECIDED B58-CI4: scheduled full run report-only. DECIDED B58-EMAIL1 (delegated to lane A). PROPOSED B58-PERM1 and RECOMMENDATION B58-SPIKES await owner OK. TODO lane A: fill in the api PR number of B58-EMAIL1 at the next sync.

### Dec 11 2026 owner decisions that touch lane A (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- A1: F00-U43 released; F00-U44 and F00-U30 gated until the AWS and Neon spikes run. A3 and A4: `x-permissions-mode: any|all`, `[none]`, `[authenticated]`. A5: catalogue keys `sla.policies.max`, `sla.calendars.max`, `docs.collab` (lane A). Q1: `roleswitch.go` exception accepted, narrow and named. Q2: partition creator bootstrap before any F04 writer.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- DECIDED A3 (Dec 10 2026; see the sync 8 entry; `x-permissions-conditional` stays OWNER) (convention, all contract pastes): multi-atom `x-permissions`: all-of or any-of? The pastes keep the first atom plus a comment (identity 26 operations, issue-detail 13, kb 9, docs 7, customers 6, F06 6, sla 4, issue-views 3, issues 8, reviews 2). The identity and issues fragments carry the first atom only; `webhooks-apikeys-oauth.yaml` (and `integrations.yaml`) list all atoms, so the fragments are inconsistent today. The first-atom lists are in `tools/gen/routes/catalogue_firstatom_*_test.go`; the doc text for identity says ANY-of. Also decide an `x-permissions-conditional` extension for body-dependent atoms (F06 `patchWorkflowDraft`, `createField`).
- DECIDED A4 (Dec 10 2026; api #166 dropped the three `authenticated` allowlist rows) (convention): public operations `[none]` versus authenticated-only `[authenticated]`. Three operations use the atom `authenticated`, which is not in the catalogue (`acceptInvitation`, `getCapabilities`, `getMyPermissions`; api #163 allowlist, expires 2027-03-01): use `none` plus a bearer convention, or add the atom.
- DECIDED A5 for the three keys (Dec 10 2026; api #168); docs entitlement gating versus RULE-10 stays OWNER (catalogue gaps): `sla.policies.max` and `sla.calendars.max` (limit keys, not entitlement keys; `x-limit` is not an allowed extension) and `docs.collab` (RULE-41; `createCollabTicket` uses `documents` with a comment) are not in the catalogue snapshot. Docs entitlement gating (`listDocuments` gated by the source, other writes ungated) versus RULE-10 (writing and creation answer `402` below `documents`, reading stays allowed): decide.
- OWNER (conventions): `x-source` is not canonical (moved into descriptions in the reviews paste); `x-audit` classes beyond the single ones set (reviews writes `log`, code access and purge `security`; kb publish and delete; customers `log`); `x-write-envelope` for non-issue families (`{success, <entity>, last_sync_id}` of kb, docs, customers). Decide whether they become canonical.
- OWNER (F04 4.11): batch maximum 500 versus 250 (`batchUpdateIssues`); also still open from sync 5.
- OWNER (api #148): the two config readers (`config.branding_public`, `config.list_blueprints`) live in `platform` because of the migration hour band. Move them into the config module later (lane B task for Chanel, a config migration newer than the newest config version). `auth.resolve_kb_site` (host-based) must set the workspace context before calling `branding_public`: note for the handler unit; the alternative is a workspace-row definer policy in a config migration.
- OWNER (api #152): approve the `lint.allow` row (1 to 2) for `Verifier.checkPayloads`; Neon pooler measurement (S4 step 12) before any `set-local-role` switch. RECOMMENDATION awaiting owner OK (B58-SPIKES, Dec 11 2026): run the AWS and Neon spikes the week of Dec 21 2026 when a dev AWS account and a Neon project exist, before F00-U44; not needed for local-first work.
- DECIDED A1 for the hold (Dec 10 2026; api #158 merged); the error mapping stays OWNER (api #158): F00-U43 hold (OWNER-DECISION-PACK row 5, WAVE1-BATCH7, SKIP-LIST H11/H12); error mapping for suspended and pending_deletion writes.
- OWNER (api #151): who ships `PlatformApply`; the member count reconciliation (`extra_members`).

### Dec 10 2026 sync 6 owner-queue additions (no owner answers recorded)
- OWNER (F00-U89, F00-U90, F00-U92, F00-U93; api #133, #134): the rows are labelled PROPOSAL awaiting owner and were built as recommended (option (a) for the Owner exception). Confirm or change; `authz.TermUnset` extends the closed term vocabulary additively.
- OWNER (api #133): may a personal API key hold `security.level.override` (U11)?
- OWNER (F00-U108, api #140): should `workspace_id` of the new integrations and rules tables reference `workspaces`; surrogate `id` convention for tables whose model key has no `id`.

### Dec 9 2026 sync 4 owner-queue additions (no owner answers recorded)
- OWNER (F27-I02, api #129): `DB_AUTH=iam` fails closed. Options: allow exactly `rds_iam` in `deploy/sql/draqen_roles.sql` plus a new `ops.role_report` migration, or another IAM design.
- OWNER (F27-I02): row item 2 (`ALTER DATABASE ... SET draqen.migration_roles`, printed `GRANT draqen_definer` for a non-standard migration owner) stays manual; accept, or add a unit.
- OWNER (F27-I02): row item 5 deferred (the bootstrap principal cannot execute `ops.role_report`, so `db.AssertRoles` runs and `AssertRoleGraph` runs at every process start); accept.
- OWNER (F27-I02): passwords are re-set on every run (new salt each time); accept or require a change flag. The exact bootstrap order stays a proposal awaiting the owner.
- OWNER (F27-I50): run the I49 suite on MinIO with object lock (the capability row stays UNVERIFIED until then).
- OWNER (costs and accounts for native release, ADR-016; amounts not stated here, to be quoted by the owner): Apple Developer Program membership, Google Play developer account, Windows code-signing certificate.
- OWNER (native test devices): the device-test list required by ADR-016 for the PWA, Capacitor and Tauri targets; owner provides or approves devices.
- OWNER (repository settings): branch protection and a merge queue on the three repositories (not configured; the "merge only on green CI" rule is by convention).

