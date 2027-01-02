# CEO board (owned by Michael)

**Status caution, Dec 31 2026:** Generated unit statuses are a build-evidence heuristic, not a certification of complete acceptance or release readiness; partial work and holds can be missed. The six-hour refresh has not necessarily reached main even when its workflow succeeds. See the dated [status audit](STATUS-AUDIT-2026-12-31.md) for the publication failure, evidence and unresolved verification. That audit is incomplete and does not replace the historical board below or any owner/security hold.

Updated Dec 16 2026 (docs board sync 11: lane tables, repo heads, estimate and speed measurements refreshed). Repo state, open-PR lists (section e) and the main-CI watch list (section g) are as of 2026-12-16 about 16:25 UTC (re-fetch with `gh pr list` before relying on them). Michael does not code. This file is the one place where the state of all lanes, the owner-question queue and the owner decisions are visible. It is rewritten by docs-only subagents; lane people never edit it (they add claim files and lane entries). Facts come from `gh pr list`, `git ls-remote`, `docs/build/claims/` and the lane files; verify heads with `git ls-remote` before relying on them.

Contents: (a) lanes, (b) owner-question queue, (c) owner decisions log, (d) handoff of Dec 11, (e) repo heads, (f) machine layout, (g) main-CI watch list, (h) Knowledge Base programme, (i) speed tooling, (j) estimate.

## (a) Lane table

Status words: `merged`, `open PR`, `claim open` (claim PR not merged), `claimed`, `not started`, `gated`. Last update is the newest PR or claim date I could see (Dec 10 2026 unless marked). Counts are unchanged: 1,259 units, 1,468.0 session-days.

### Lane A: platform, infra, SDKs, billing (Britani)
| Unit | Owner | Status | PR | Blockers | Last update |
|---|---|---|---|---|---|
| F00-U43 tenant resolver | Britani | merged (owner hold released, A1) | api #158 | error mapping for suspended and pending_deletion writes stays OWNER | Dec 10 |
| x-permissions-mode extension, `[authenticated]`, designed-fragment keys | Britani (follow-on tooling); built by Michael | merged | api #166, sweeps #176 and #177 | none | Dec 10 |
| Catalogue keys `sla.policies.max`, `sla.calendars.max`, `docs.collab` (snapshot sync) | Britani | merged (docs side docs #97) | api #168 | none | Dec 10 |
| Flaky `tools/contract/merge` fail-fast test (count work, share merged contract) | Britani | merged | api #167 | none | Dec 10 |
| CI: shard dbtest | Britani | merged (4 shards, aggregate job `dbtest`) | api #169 | none | Dec 10 |
| CI: nightly security and integration-floci jobs | Britani | merged | api #170 | floci job not verified end to end (merge queue and nightly only) | Dec 10 |
| Go toolchain go1.26.12 (govulncheck stdlib findings) | Britani | merged | api #181 | none | Dec 11 |
| Partition creator bootstrap (table with only a DEFAULT partition) | Britani | merged | api #184 | hard-coded U108 months keep (owner answer) | Dec 11 |
| CI: impact selection and scheduled full run (api) | Britani | merged, `CI_IMPACT_MODE=select` set | api #183 | first scheduled run expected red (security, integration-floci) | Dec 11 |
| CI: UI selector, stories-vrt fix (ui) | Manish | merged, `CI_IMPACT_MODE=select` set | ui #29, #30 | `stories-vrt` baselines not committed (OWNER or lane F) | Dec 11 |
| Email provider message uniqueness (B58-EMAIL1) | Britani | merged | api #185 | OWNER: narrow role-switch allowlist entry awaits approval | Dec 11 |
| B58-PERM1 contract changes | Britani | merged | api #186 | none (owner confirmed both readings, B58-PERM1-CONFIRM) | Dec 11 |
| Research: GitNexus evaluation (running), then PageIndex trial | Britani | in progress (no claim, uncounted) | none | results to be logged in lane A TODO | Dec 11 |
| Four deferred FKs of F00-U108 (uncounted follow-up, identity module file) | Britani | merged (claim `F00-U108-fks`) | api #187 | none | Dec 11 |
| PartitionTickSchedule CDK construct (F27) | Britani | merged | api #189 | none | Dec 11 |
| migrationlint reads `INCLUDE (...)` in CREATE INDEX | Britani | merged | api #188 | none | Dec 11 |
| GitNexus advisory guide section | Britani | merged | api #190, ui #31, docs #115 | advisory only | Dec 11 |
| F00-U44, F00-U30 | Britani | gated | none | AWS and Neon spikes (A1) | Dec 10 |
| F27-I19 migrate stack and runner | Britani | partial: ledger and min_compatible_release guard merged (api #205), live probes open | api #205 | live probes tracked by F27:I19-probes | Dec 13 |
| F27-I03 security stack (KMS keys, permission boundary, alarm topic, CI deploy role) | Britani | merged | api #195 | none | Dec 12 |
| F27-I04 network stack (VPC, NAT instance, endpoints, security groups) | Britani | merged | api #202 | none | Dec 12 |
| F27-I05 data stack (RDS PostgreSQL 16, parameters, access modes) | Britani | merged | api #203 | none | Dec 12 |
| F27:I08 messaging stack, F27:I08-fix (tick names reverted, B59-TICK1) | Britani | merged | api #194, #199 | `status.py` reports F27:I08 undecidable (the fix title carries the same id; listed in the undecidable baseline) | Dec 12 |
| F27-I10 Go obs package | Britani | merged | api #208 | none (items 46, 47 and 48 closed, D17-4, D17-5 and D17-6) | Dec 14 |
| F25-U01 billing base migrations (`instance_health_state`, registry additions) | Britani | merged | api #214 | claims F25-U02 (billing contract) and F25-instance-role are `claimed`, no PR yet | Dec 15 |
| CI: floci start without the unpullable MinIO images, readiness check | Britani | merged | api #192 | none | Dec 12 |
| KB-1 index, MCP server, eval (uncounted) | Britani | merged | docs #126, #127, #128 | see section h | Dec 12 |
| `find.py` deterministic docs finder | Britani | merged | docs #117 | none | Dec 11 |
| F00-cursor-key (sealed cursor key, B65-CURSOR1; uncounted) | Britani | claimed | none | blocks sealed cursors of api #197 | Dec 15 |
| F27:I19-probes (list live Lambda alias versions, query container fleet `/v1/version`; uncounted follow-up) | Britani | claimed, blocked | none | AWS spike (A1, B58-SPIKES) | Dec 14 |
| F27-I10 follow-up: six default metrics at `minimal`, one dimension table (M03), no per-metric override (Michael's calls Dec 18, not owner words) | Britani | api #232 may merge after the usual checks; M03 table in its own PR | api #232 | duplicate-name doc gap (`rate_limit_store_errors` and `ratelimit_store_errors`, F27 12.3 naming) | Dec 18 |
| Lane A follow-up (Michael's calls Dec 18, not owner words): residual risk that a caller's Stringer, Error or Code method locks while logging; option 2, make the dynamic calls (Stringer, error, Code, As, Unwrap methods) unreachable from the worker path; depth limit stays 24 (earlier timeout fix: api #109) | Britani | not started | none | none | Dec 18 |
| F28 units and the other F27 and F25 units | Britani | not started | none | none known | Dec 15 |

### Lane B: identity and issues core (Chanel)
| Unit | Owner | Status | PR | Blockers | Last update |
|---|---|---|---|---|---|
| F02-48, F02-01, F02-02, F02-03, F03-37, F04-U50, F05-U14 | built by Michael before handoff | merged | api #142, #146, #147, #145, #144, #153, #156 | none | Dec 10 |
| F05-U03 (`rich_text_file_refs`), F05-U08 to U11 | Chanel | not started | none | F05-U03 is the only unit not covered by the F04-U50 files | Dec 11 |
| F04-U04, F04-U05 | Chanel | not started | none | no F04 writer may ship before F06-01 replaces `issues_status_guard` (Q4) and the partition creator bootstrap lands (Q2) | Dec 11 |
| F02 services (seats, invitations) | Chanel | not started | none | `identity.seat_units` and definer functions are not built (F02-48 OPEN 5) | Dec 11 |
| `invitation_shares.issue_id` FK (NOT VALID then VALIDATE) | Chanel | not started | none | issues module exists now | Dec 11 |
| Sweep own fragments for x-permissions-mode (identity, issues, issue-detail) | Chanel | not started (sweeps of lanes A, D, E, F are merged: api #176, #177, #178) | none | tool support merged in api #166 | Dec 11 |
| Confirm F14-44 step 5 (no `ALTER TABLE issues` needed; no further columns or concurrent indexes expected) | Chanel | not started | none | asked in api #182 | Dec 11 |

### Lane C: workflow, views, triage, cycles (Simon)
| Unit | Owner | Status | PR | Blockers | Last update |
|---|---|---|---|---|---|
| F06-17, F08-U01 contract pastes | built by Michael | merged | api #155, #154 | none | Dec 10 |
| F06-01 workflow base migrations | Simon | merged | api #179 | must replace `issues_status_guard` with tests of every transition outcome; must not grant DELETE on `statuses` (Q4) | Dec 10 |
| F07-U01, F09-01, F11-19 contract pastes | Simon | merged | api #172, #173, #174 | F11-19: releases entitlement key, `updateVersion` atom | Dec 11 |
| F06-01 follow-up: FK `cycle_completion_items.prev_status_id` to statuses | Simon | merged | api #198 | none | Dec 12 |
| F06-02 gate registry and evaluator | Simon | merged | api #200 | none | Dec 12 |
| F06-03 workflow engine, transition ACL, allowed moves | Simon | merged | api #209 | none | Dec 14 |
| F06-04 workflow draft operations and validation | Simon | merged | api #213 | none (code table approved, D20-5, item 54 closed) | Dec 14 |
| F06-05 workflow publish applier, versions, restore | Simon | merged | api #216 | none | Dec 15 |
| F06-08 team issue types, rebind job, status visibility | Simon | partial (api #218); open items: settings registry and `workflow.transition_mode` (lane A), production mover and job registration, F06-41 dual validity, mounting routes, RULE-30 with F06-06 | api #218 | claim stays claimed | Dec 17 |
| F06-10 field config resolver, fold, golden vectors | Simon | merged | api #212 | none | Dec 14 |
| F07-U02 filter AST registry, validate, normalize, hash | Simon | merged | api #201 | none | Dec 14 |
| F07-U08 filter lexer, parser, printer, diagnostics | Simon | open PR | api #211 | printer grammar decision D15-2 (Option B) to be applied | Dec 15 |
| `lockorderlint` allow rows for `obs.redactValue`, `obs.redactReflect`, `obs.errSummary`, `obs.safeText` (optional `function?` rows in `tools/lint/lockorderlint/unanalysed.allow`, test `TestObsAllowRowsHaveNoDirectLockCalls`; allow-file owner is lane A) | Britani | merged | api #234 | Simon must NOT add rows (duplicates); Simon next merges main into api #215 and re-runs its CI, reports if `lockorderlint` is still red and which function (Michael's call Dec 18, not owner words) | Dec 18 |
| F11-01 cycle model, state machine, repo | Simon | merged | api #193 | none | Dec 12 |
| F11-02 cycle CRUD handlers | Simon | open PR | api #215 | none known | Dec 15 |
| F11-11 versions service and API | Simon | open PR | api #197 | `release.*` emission waits for the catalogue snapshot sync (D15-3) and the cursor key (F00-cursor-key) | Dec 12 |
| Remaining F07, F09, F11 contract pastes and other lane C units | Simon | not started | none | none known | Dec 15 |
| Sweep own fragments (workflow, fields, issue-views, issue-detail) | Simon | merged | api #175 | F08-U22 per-user display override: merged in api #180 | Dec 11 |

### Lane D: planning, docs, KB, customers (Alan)
| Unit | Owner | Status | PR | Blockers | Last update |
|---|---|---|---|---|---|
| F13-KB-02, F12-U02, F14-U-03 contract pastes | built by Michael | merged | api #157, #164, #161 | none | Dec 10 |
| F10-92 base migrations (71 tables, 9 modules) | built by Michael | merged (claim `merged`) | api #165 | follow-ups below | Dec 10 |
| F10-92 follow-up for A7 (no app DELETE on history tables, KB stats via the rollup role) | Alan (lane D) | merged | api #171 | later contract file drops three duplicate cascade FKs | Dec 10 |
| F10-92 other follow-ups (`kb_public_search` search_path, open questions of api #165) | Alan | not started | none | none known | Dec 11 |
| F14-44 base migrations (40 tables: sla 13, customers 10, email 8, desk 9; five definer functions) | Alan | merged (claim `merged`) | api #182 | open points: step 12 Support blueprint (OWNER), `email.resolve_email_provider_message` index (OWNER), FKs to `statuses` and `import_jobs`, five docs inventory rows (data-model 01 section 3.0.3), issues step 5 confirmation by lane B | Dec 11 |
| x-permissions-mode sweep of sla and docs | Alan and Denis | merged | api #178 | OWNER: static `all` for `createSlaPolicy`, `publishSlaPolicyVersion`, `listSlaOverrides`, `updateDocument` | Dec 11 |
| F12-U01 `collab_tickets_used`, `collab_chunks` | Alan | merged | api #196 | none (owner decisions D14-2, D15-13) | Dec 12 |
| F12-U01 follow-up: column grant and purge function for `collab_tickets_used` (B61-COLLAB1, B61-COLLAB2) | Alan | open PR | api #217 | accepted by Michael Dec 15; merge pending | Dec 15 |
| FK follow-ups: `sla` FKs to statuses (F14-44), kb contract file dropping three duplicate snapshot FKs (F10-92) | Alan | merged | api #207, #206 | #206 contract file stays gated until `min_compatible_release` is raised (D15-12) | Dec 13 |
| F13-KB-01 redirects, event buffer, public record functions | Alan | merged | api #210 | category path duplicates answered (item 55 closed, D17-2; writer unit F13:KB-05); redirect prefix answered (item 56 closed, D17-3; caller builds `/{lang}/`); `auth.kb_record_*` has no migration | Dec 15 |
| F10-U-F10-02 projects contract paste | Alan | open PR | api #204 | needs the most remapping; 12 open points stay provisional (board note on #204) | Dec 15 |
| F13:KB-05 category service, CHANGES per Alan's report of Dec 18 (review text not in GitHub; head 3c531a6; later heads bed54051 after review round 2), fixes in progress (P1) long-slug suffix failure: a stale candidate is treated as the category's own path | Alan | CHANGES per Alan's report of Dec 18 (review text not in GitHub; head 3c531a6; later heads bed54051 after review round 2), fixes in progress | api #233 | none | Dec 18 |
| F13:KB-05 (P1) RULE-14: an existing article with the same slug in the parent is not refused | Alan | CHANGES per Alan's report of Dec 18 (review text not in GitHub; head 3c531a6; later heads bed54051 after review round 2), fixes in progress | api #233 | none | Dec 18 |
| F13:KB-05 (P1) audience narrowing below published articles must be blocked (RULE-4, 422) | Alan | CHANGES per Alan's report of Dec 18 (review text not in GitHub; head 3c531a6; later heads bed54051 after review round 2), fixes in progress | api #233 | none | Dec 18 |
| F13:KB-05 (P1) the Viewer must be derived from the authenticated actor | Alan | CHANGES per Alan's report of Dec 18 (review text not in GitHub; head 3c531a6; later heads bed54051 after review round 2), fixes in progress | api #233 | none | Dec 18 |
| F13:KB-05 (P1) category change events must reach customer readers (event audience; conservative reading flagged to Michael) | Alan | CHANGES per Alan's report of Dec 18 (review text not in GitHub; head 3c531a6; later heads bed54051 after review round 2), fixes in progress | api #233 | owner list: if the catalogue does not name the exact customer audience, use the conservative reading and flag it; Michael confirms or routes | Dec 18 |
| F13:KB-05 (P2) stale redirect on a reused path: a live path wins, the redirect is deleted in the same transaction (answered, D18-1, B83-KBPATHREUSE1) | Alan | CHANGES per Alan's report of Dec 18 (review text not in GitHub; head 3c531a6; later heads bed54051 after review round 2), fixes in progress | api #233 | none | Dec 18 |
| F13:KB-05 (P2) the authenticated actor is carried into the transaction for attribution | Alan | CHANGES per Alan's report of Dec 18 (review text not in GitHub; head 3c531a6; later heads bed54051 after review round 2), fixes in progress | api #233 | none | Dec 18 |
| F13:KB-05 (P2) a zero `expected_version` must not skip the version check | Alan | CHANGES per Alan's report of Dec 18 (review text not in GitHub; head 3c531a6; later heads bed54051 after review round 2), fixes in progress | api #233 | none | Dec 18 |
| F12 and F14 units (other than the above) | Alan | not started | none | none known | Dec 15 |

### Lane E: desk, automation, integrations (Denis)
| Unit | Owner | Status | PR | Blockers | Last update |
|---|---|---|---|---|---|
| F15-U18 SLA contract paste | built by Michael | merged | api #160 | catalogue keys in api #168 | Dec 10 |
| F15, F18, F20 units | Denis | not started | none | none known | Dec 11 |
| F16-U02 paste | Denis | not started | none | known YAML defect in the doc block | Dec 11 |

### Lane F: data, analytics, translation (Taylor)
| Unit | Owner | Status | PR | Blockers | Last update |
|---|---|---|---|---|---|
| F29-U01 reviews contract paste | built by Michael | merged | api #159 | none | Dec 10 |
| F21 to F24, F29 units | Taylor | not started | none | F24 external keys (Google API key, assume-role, Bedrock price table) are owner items | Dec 11 |
| F23-U1 paste | Taylor | not started | none | none known | Dec 11 |

### UI lane (Manish)
| Unit | Owner | Status | PR | Blockers | Last update |
|---|---|---|---|---|---|
| F26-U42, U44, U45, U53, U54, U57, U10, U25 (telemetry), U07 (build-shortcuts) | Manish | merged | ui #17 to #26 | none | Dec 10 |
| Boot chunk limit raised to 32 KB; `publish-dev` skips without the aws-region input | Manish | merged (A2, A6) | ui #27 | AWS trust policy stays an owner item | Dec 10 |
| i18n locale-switch e2e de-flake | Manish | merged | ui #28 | none | Dec 10 |
| UI CI selector (ui #29); stories-vrt fix (ui #30); impact-scan decision test (ui #32); GitNexus guide (ui #31) | Manish | merged | ui #29 to #32 | baselines not committed | Dec 11 |
| F26 remainder, F01-U21 login views, F26-U22 prefs UI, U21 rail and settings, sync chain | Manish | not started | none | boot chunk headroom: lazy-load every new shell piece; review again when headroom is under 3 KB (A2) | Dec 11 |

## (b) Owner-question queue (open only)

**Current queue note, Jan 2 2027:** Completion authority is answered (D02-1, B100-DONEAUTH1); verification of individual units remains pending until supported by evidence and review. QB-4, QB-18 and existing owner/security decisions are not approved by this answer. A status-tooling code PR requiring separate review was previously explicitly approved as a distinct action; its merge and fix are not established here.

Each item has a one-line context and my recommendation. Nothing here is decided. Items answered on Dec 10 are in section c and are not repeated.

1. Archived groups: are they non-members in the authz snapshot? (api #145; built fail closed.) Recommend: yes, fail closed, and document it.
2. `expected_version` versus `If-Match` on identity updates and on reorder (`expected_version` versus `expected_versions`); is a missing value refused (428 or 422) or does it skip the check? Recommend: `expected_version` in the body is required on updates that can lose data, 428 when missing, `If-Match` accepted as an alternative transport later.
3. `batchUpdateIssues` and `undoIssueChange`: which fragment owns them, F04 `issues.yaml` or F08 `issue-views.yaml`? (Bodies differ.) Recommend: F04 owns them, F08 references.
4. Duplicate and subscribe operations: F04 shape (`/duplicate-of`) or F05 shape (`/mark-duplicate`)? Recommend: F04 shape, F05 callers adapt.
5. Issue types: which fragment owns the four operations (F04 or F06)? Also `issue_types_custom` entitlement, archive DELETE versus POST, `allowed_parent_ids` versus `allowed_parent_type_ids`. Recommend: F04 owns, POST archive, one parent-id name chosen by Chanel and Simon together.
6. Rich text size limit: 200000 characters in `issues.yaml` versus 1 MiB in the F05 doc. Recommend: one number from F05 (the doc owner), applied to both.
7. Batch maximum: 250 ids in chunks of 50 (F04 batch text, RULE-41, U14) versus 500 (F04 4.11 cost line). Recommend: 250.
8. Which mutations carry `Idempotency-Key` (4 of 24 in the F04 paste)? Recommend: all mutations that create or batch.
9. Create cost: 5 plus 1 per sub-issue row cannot be expressed today. Recommend: keep 5 as an upper bound for now.
10. `GateFailed` shape and the `gates[]` payload (decision M04; Simon's Dec 14 report asks for the full 4.3 body). Recommend: build the full 4.3 body as documented, with the F06-01 unit.
11. No delete path exists for `auth_realms` and `oauth_apps`. Recommend: definer purge functions in lane B after the identity services exist.
12. `ON DELETE CASCADE` on `workspace_id` and RESTRICT composite FKs to `workspace_members` versus soft delete and retention (identity, config, issues). Recommend: keep as built until F22 (purge) defines the retention path, then review once for all modules.
13. Config instance rows (`branding`, `languages`, `ui_string_overrides`): lint extension for a tenant SELECT policy or a definer function or barrier view; who writes instance rows. Recommend: definer functions (as built in api #148) and an instance write role from lane A.
14. `workspace_blueprint_applications` FKs to built-in blueprints (NULL workspace). Recommend: a definer-checked trigger or a nullable-workspace composite key.
15. Contract-first reading of F05-U14, F06-17 and F08-U01 (units built before their CSV dependencies). Recommend: accept; the dependencies were read as implementation dependencies, as for earlier pastes.
16. F02-48: is the table count 43 or 44 (`api_key_teams`)? Recommend: 44, fix the row text.
17. `per_object` cost base 0 versus 1 and null one-key entitlements for `createInvitations` and `createIssueShare` (api #146). Recommend: base 1 only where the row says so; otherwise as built.
18. F05 error codes (`file_too_large`, `scan_pending`, `edit_window_closed`) are not in the shared `Problem`. Recommend: add to the shared problem catalogue.
19. F14 `JobRef` lacks `import_job_id`; docs entitlement gating (`documents`) versus RULE-10; `x-source`, `x-audit`, `x-write-envelope` conventions. Recommend: extend `JobRef` additively; gate per RULE-10; register the three extensions as canonical like x-permissions-mode.
20. DOMPurify chunk 12.6 kB gz against the F26-U42 row's 8 kB (lazy, Safari only). Recommend: approve the waiver, keep the row text.
21. Mock identity provider ships as a lazy chunk until F01-U21; telemetry privacy enum. Recommend: accept until F01-U21.
22. Retention changes from the catalogue refresh (`notification.created` 90d to 60d, `webhook_delivery.succeeded` 30d to 90d) and the past-`RetainUntil` behaviour (refuse, clamp or accept). Recommend: confirm both values; refuse past `RetainUntil`.
23. Branch protection and a merge queue (never requested yet). Recommend: ask the owner first; enable required `check` job and merge queue once Main-CI stays green for a week.
24. (B58-SPIKES: owner "ok for spikes" Dec 11 2026, APPROVED-pending-access: week of Dec 21 2026; the owner provides a dev AWS account and role and a Neon project.) `DB_AUTH=iam` for database roles (fails closed today). Recommend: defer until the AWS spike.
25. MinIO object-lock run and verification on real R2, GCS and OCI (F27-I50, I65). Recommend: run MinIO in CI nightly; cloud checks after the AWS spike.
26. F24 external inputs: Google API key, assume-role, Bedrock price table. Recommend: owner supplies through the secret store, never in the repo.
27. Counsel review of every retention number before a hosted launch (B50-9). Recommend: schedule before any hosted launch.
28. External owner actions: AWS trust policy (immutable `sub` claim), `GITLEAKS_LICENSE`, `draqen.dev` ownership; `deploy-dev` stays deferred. Recommend: do the trust policy and licence first (they unblock CI jobs).
29. (CLOSED) Four deferred FKs of F00-U108: merged in api #187.
30. (DECIDED B58-EMAIL1, Dec 11 2026, implemented in api #185.) `email.resolve_email_provider_message`: unique per workspace, provider and provider message id; the resolver returns a row only when exactly one match exists. **OWNER:** approve the narrow role-switch allowlist entry (`f16ResolverFile` / `providerResolverWindow`, `tools/lint/migrationlint/roleswitch.go`).
31. (RECOMMENDATION awaiting owner OK, B58-SUPPORT-BP, Dec 11 2026: defer until the F03 blueprint units land; explained in DECISIONS-ANSWERED batch 58.) Step 12 of the base migrations note (Support blueprint JSON) is not built; F03-37 created `blueprints` but no built-in blueprints or signing key (api #182). Recommend: build it with the unit that ships built-in blueprints and the product signing key.

The older Dec 7 interview list (`PENDING-INTERVIEW`) was answered in batch 50; it is superseded and not repeated.
32. Device-test list for the native route (ADR-016). Recommend: owner lists target devices before the Capacitor and Tauri units start.
33. Apple, Google and Windows code-signing costs and accounts. Recommend: owner decides budget before the native units start.



Note on numbering: items 1 to 53 keep the numbers of earlier syncs (items 29, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48 and 49 to 56 are closed, item 46 by D17-4, item 47 by D17-5, item 48 by D17-6, item 55 by D17-2 and item 56 by D17-3 on Dec 17, item 54 by D20-5 on Dec 20). No numbered item remains open. Open without a number: the narrow role-switch allowlist entry of api #185 (item 30 context), the retention role (A7), the F00-U43 follow-ups (error mapping for suspended and pending_deletion writes), the GitNexus licence (Michael's call: advisory only, out of CI), the infrastructure items (AWS trust policy, GITLEAKS_LICENSE, draqen.dev ownership, device tests, signing costs) as a small open item, the held reservation of `eq neq in nin rcontains with` as custom-field keys (F06 RULE-39 and the data model; Michael recommends: leave unreserved), and, as another small open item, the C5 page cap of the versions list (100 in code versus 250 in `12-api-conventions.md`; Michael recommends 100 as a per-endpoint limit).

Note on api #204 (F10-U-F10-02): the 17 numbered open points in the PR body are being answered in batches; the rest stay the conservative literal choices in the PR until answered. Answered: point 1 (item 35, D15-7, Option A), point 5 (item 36, D15-8, Option B), point 6 (old item 34, D14-4), point 8 (item 37, D15-9, Option A) and point 10 (item 38, D15-10, Option A). Not yet in the queue (no item number): points 2, 3, 4, 7, 9, 11, 12, 13, 14, 15, 16 and 17. Items 41, 42 and 43 are about api #206 and #207, not #204. Dec 15 2026 (Michael's confirmation, derived, not owner words): the 12 open points stay as the conservative literal choices in the PR, PROVISIONAL and not owner-approved: 2 (`createRoadmapShare` entitlement `roadmap` only), 3 (one atom listed on `updateProject`, `subscribeProject`, `unsubscribeProject`), 4 (`editProjectUpdate`, `deleteProjectUpdate` are `any` of `project.update.post`, `project.update.manage`), 7 (`x-audit: security` only on the two share operations), 9 (`x-cost` `{base: 1}` unless stated, `getRoadmap` `{base: 5, per_item: 1}`), 11 (`filter`, `order_by`, `include` inline), 12 (no public `GET /share/{token}`), 13 (`ProjectStatus` is the category enum), 14 (proposed body limits and template bounds), 15 (`fields.yaml` role-defaults UUIDs only, `items` and `expected_version`), 16 (`revokeRoadmapShare` is `core` with no 402; `listRoadmapShares` lacks the `share_links` gate), 17 (`Count` parameter plus nullable `total_count` on `ProjectPage`). Later changes go through the expand path or `contract/breaking-allow.yaml`.

### Planned (Michael)
- **Privatisation plan (owner):** after all lanes finish, the owner makes the three repos private; then Michael re-issues start prompts for fresh sessions. Before that, Michael runs a final hygiene and history review (the company-email commit 3dcf1978 stays by owner decision).
- **Set plan limits for seats, events, workspace discounts (pricing decision) (owner, planned, unnumbered):** the F25 launch plans leave these limits NULL (D20-1, B86-ENTLIMITS1); the numbers are a future owner pricing decision and need only a data change, no code change. Not due now.

## (c) Owner decisions log (final)

Source: the owner's answers of Dec 10 2026, recorded in `docs/features/DECISIONS-ANSWERED.md` batch 57. Two series existed in the owner's session record: **A1 to A7** (relayed answers on the platform and convention questions) and **Q1 to Q7** (the seven review questions of the F04-U50 migration PR, api #153). The numbering is as in that record.

### A1 to A7
| Id | Decision |
|---|---|
| A1 | F00-U43 (tenant resolver) is released by the owner (merged, api #158). F00-U44 and F00-U30 stay gated until the AWS and Neon spikes run. |
| A2 | UI boot chunk limit raised from about 26.4 KB to about 32 KB (done in ui #27). The 180 KB hard first-load budget stays. Each new shell piece is lazy-loaded. Review again when headroom drops under 3 KB. |
| A3 | Multi-atom `x-permissions`: list all atoms. New canonical extension `x-permissions-mode: any|all` (default `all`; `any` where the doc says ANY-of). One-time sweep: each lane sweeps the fragments it owns after tool support landed (api #166). |
| A4 | `[none]` for public operations; `[authenticated]` for operations any signed-in user may call (no atom). |
| A5 | Catalogue keys `sla.policies.max`, `sla.calendars.max` and `docs.collab` are added (entitlement keys with the limits the docs give), in lane A. |
| A6 | The UI `publish-dev` job skips cleanly when the aws-region input is missing (done in ui #27). The AWS trust policy stays an owner item. |
| A7 | F10-92: no DELETE for `draqen_app` on `*_versions`, `*_snapshots`, `kb_feedback` (retention role only); KB daily stats through `draqen_rollup`. Merged migrations are immutable: any change is a new expand migration (lane D). |

### Q1 to Q7 (F04-U50 review, api #153)
| Id | Decision |
|---|---|
| Q1 | The `roleswitch.go` exception in migrationlint for the `issue_events` guard triggers is accepted as a narrow, named exception with extra tests (exact module, version, name, phase; only lend and take-back of EXECUTE). Lane A may review it later. |
| Q2 | The partition creator bootstraps a table that has only a DEFAULT partition, using the registry's class and period for the current and next periods (no hard-coded month). Lands before any F04 writer; later it lets the hard-coded months of F00-U108 be dropped. Lane A. |
| Q3 | The mode roles `draqen_security_assign`, `draqen_bulk_import`, `draqen_security_override` stay empty. Each later unit names its exact grants and ships a test that the role can do only that; the `current_user` check stays the guard. |
| Q4 | The `issues_status_guard` stub stays. F06-01 replaces it and ships tests of every transition outcome. No F04 writer ships before that. |
| Q5 | `security.actor_context` and `issues.reassign_user` approximations are accepted. Full logic arrives with the security-level unit and F02-21. Not called by any service until then. |
| Q6 | `issue_merges` DELETE for `draqen_app` and the team cascades are accepted. Narrow to a purge-only path with F22. |
| Q7 | Small items accepted: seed function signatures and template texts are the implementer's; docs say the rich-text save bumps `content_version` only; `INCLUDE(...)` indexes stay plain key columns until a small migrationlint fix. |

### Dec 11 2026
| Id | Decision |
|---|---|
| KB-GO | The owner gave GO for the Draqen Knowledge Base programme, phases 0 and 1 only (section h). KB-0 and KB-1 are uncounted proposals until the owner confirms counts; phases 2 and 3 are future and not approved. |
| B58-PERM1-CONFIRM | The owner confirmed both B58-PERM1 readings: `submitReview` `any` over `[review.comment, review.approve]`; `listSlaOverrides` `[sla.report.read]` with `sla.override` as a scope filter. |
| D10-1 | The mock-server criterion of contract paste PRs is waived in the api repo (tracked under F26-U29 in draqen-ui, no new unit). The stricter all-atoms reading of `x-permissions` applies to every fragment. |
| D10-2 | U108 hard-coded months KEEP; drop only in a later contract phase. Reassign and `actor_context` approximations accepted (Q5); small items accepted (Q7). |
| B58-RELEASED | Claim status `released` means a stale claim set free, NOT confirmed built. `status.py` treats it as `not_confirmed`. |

### Dec 12 2026
| Id | Decision |
|---|---|
| D12-1 (B59-TICK1) | Dotted names such as `system.daily` and `usage.rollover` are job kinds run by ticks (`tick-jobs`, `tick-1h`, `tick-daily-0330`), not schedulable ticks. The scheduler tick-name rule is not widened; the eight CDK schedules stay, but see D12-1b for the `ticks` arrays and golden payload. Lane A reverts the widening and registers the dotted names as job kinds; the dispatching ticks (`system.daily` by `tick-1h`, `usage.rollover` by `tick-daily-0330`) are derived from the docs, not owner words. |
| D12-1b (B59-TICK1b) | Clarification, owner answered yes (Dec 12 2026): the revert also removes job kinds from the CDK `ticks` arrays and the golden payload (api #194 put them there). The earlier wording that the golden file is unchanged is superseded; the eight AWS schedules stay. Follow-up unit F27:I08-fix (lane A, uncounted): strict `tick-*` regexp and remove `dotted_names_test.go`; change `lib/config/ticks.ts` and the golden payload; Britani proposes the payload shape, Michael confirms (proposal, not owner words: the physical tick resolves due job kinds from `job_schedules`, so no kind names travel; alternative is a separate `kinds` field). No compatibility translator unless Michael approves. |
| D12-1c (B59-TICK1b) | Payload shape confirmed by Michael (CEO) on Dec 12 2026, confirming Britani's proposal in api #199 (F27:I08-fix); not a new owner decision. `ticks` holds only `tick-*` names; a schedule that would be empty lists its own name (`tick-daily-0330` sends `["tick-daily-0330"]`, `tick-10m` and `tick-weekly` likewise); `tick-1h` lists `tick-cycles`, `tick-audit-anchor`, `tick-daily`; the physical tick resolves due job kinds from `job_schedules`; the separate `kinds` field is rejected. The `tick-1h` entry `tick-daily` (the events.md tick that dispatches `system.daily`) is derived from the docs, not owner words. F27 section 6.4 and the F27:I08 acceptance row are updated. Open (lane A, not owner queue): which tick carries the four `tick-daily-0200` kinds (see lane A DECISIONS). |

### Dec 14 2026
| Id | Decision |
|---|---|
| D14-1 | F27-I19 contract guard: owner chose Option A. Accept the merged guard (api #205: migration ledger plus `min_compatible_release`, as `up with allow_contract` already enforces; the reviewer accepted the gap) as a first version. The live probes of F27 9.3 (list live Lambda alias versions, query the container fleet's `/v1/version`) become the uncounted follow-up unit F27:I19-probes (lane A, Britani), gated behind the AWS spike (A1, B58-SPIKES) because they need a live AWS target. Counts (1,259 units, 1,468.0 days) unchanged. |
| D14-2 | Role for `collab_tickets_used` (old owner-queue item 39, api #196): owner chose Option A. The table is granted to the existing role `draqen_app` as a column grant on `(jti, expires_at)` only; no `collab` function role is created and the lane A roles script gets no new role. Recorded as B61-COLLAB1. Counts unchanged. Purge path decided (B61-COLLAB2, owner-given 'Option A', board item 44, D14-3): a SECURITY DEFINER function `doc.purge_expired_collab_tickets()` deletes the expired rows; no RUNTIME role gets DELETE on the table (the function owner `draqen_definer` holds it; Michael's confirmation, derived, not owner words, Dec 15 2026, api #217 accepted), no extra role. |
| D14-3 | Purge of expired `collab_tickets_used` rows (old owner-queue item 44): owner chose Option A. A SECURITY DEFINER function `doc.purge_expired_collab_tickets()` (precedent `planning.claim_idle_rooms`) deletes them; the sweep role that executes it is `draqen_system` (derived from the docs, not owner words: F12 line 1272 names `draqen_system` for the definer sweeper claim, and line 1309 `doc.sweep_rooms` is the minute job that purges). No extra role and no RUNTIME role gets DELETE (the function owner `draqen_definer` holds it, same pattern as the claim functions; Michael's confirmation, derived, not owner words, Dec 15 2026, api #217 accepted: the `doc` schema and `bigint` return type are accepted implementation details); the `draqen_app` grant stays the column grant `(jti, expires_at)` of D14-2. Recorded as B61-COLLAB2. Counts unchanged. |
| D14-4 | `x-write-envelope` for non-issue resources (old owner-queue item 34, api #204 point 6, merged with the same question in item 19): owner chose Option A. `x-write-envelope` is not set on non-issue resources; their writes return the bare resource (create, update, archive, restore) and deletes return `MutationResult`; the issue-family envelope stays only for issues. Revisit when a shared sync envelope for other resources is designed. Recorded as B62-ENV1. Counts unchanged. |
| D14-5 | Explicit `x-write-envelope: bare` markers (old owner-queue item 45, follow-up of B62-ENV1): owner chose Option A. An explicit `bare` marker is accepted as allowed on non-issue resources (equivalent to unset at runtime); merged bare markers stay (no churn); in new non-issue fragments the marker may stay unset. Only `issue-family` on a non-issue operation is a violation (`updateMcpSettings` in `developer-platform.yaml` must become bare or unset). Recorded as B62-ENV2. Counts unchanged. |

### Dec 15 2026
| Id | Decision |
|---|---|
| D15-1 | Role-switch allowlist entry of api #210 (F13:KB-01; new item, same rule as the api #185 resolver exception): owner chose Option A. The entry `kbClaimFile` in `tools/lint/migrationlint/roleswitch.go` is approved: a definer window bound to module `kb`, version `20261214120300`, name `kb_claim_scheduled_drafts`, expand phase, allowing only the redefinition of `planning.claim_due_kb_publications(integer)`, its two grants and one exact COMMENT. Recorded as B63-KB1. Alan may now merge api #210 after merging main in and re-running the merged-tree checks (with `--match-head-commit`). Counts unchanged. |
| D15-2 | F07 printer grammar (api #211, F07-U08; board item 49 closed): owner chose Option B (Michael recommended Option A, the owner chose B). The grammar is EXTENDED so that it can write every valid filter shape, keeping the promise "every valid filter prints back to itself" (F07 8.4.5 P1) literally. No Normalize rewrite rules hide unwritable shapes, and `Validate` does not reject them. The grammar and parser grow. Simon proposes the concrete syntax additions in a lane C DECISIONS entry and the api #211 PR body for Michael to confirm; lane C then updates the F07 grammar section (8.4.1 to 8.4.5). F07-U08 is unparked; it unblocks F07-U10, U11, U12 and U28. Recorded as B63-GRAM1. Counts unchanged. |
| D15-3 | `release.*` event ordering (api #197, F11-11; board item 50 closed): owner chose Option A. The `release.*` events are ordered by the release itself (ordering scope `E`, a per-release sequence) instead of by team, so workspace-level and project-level versions can emit them. Lane A changes the ordering scope of all ten `release.*` events in the catalogue source (`addenda/00-merge-fixes-events.md` section A2, done in this docs change) and then syncs the api catalogue snapshot. api #197 stays blocked on its `release.*` emission for those versions until that sync merges. Item 51 (sealed cursor key) remains open. Recorded as B64-REL1. Counts unchanged. |
| D15-4 | Sealed list cursor key (api #197, api #193; board item 51 closed): owner chose Option A. `bootstrap.App` holds a stable server key for sealed list cursors, plus a helper that derives per-purpose keys; lane A (Britani) builds it as a small F00 follow-up (uncounted unit `F00-cursor-key`, claim `F00-cursor-key`). The root key comes from the secrets port, never from config or code. Implementation hints, not owner words (Michael): HKDF per purpose, key id in the cursor for rotation. Recorded as B65-CURSOR1. Counts unchanged. |
| D15-5 | F06-04 validation codes (api #213; board item 52 closed, new item 54): owner chose Option A, which approves the PROCESS only. Simon lists all eight codes (the five the F06 doc and data model 03 3.32 do not list plus three new ones) in one table in the lane C DECISIONS file; the owner approves the table once (item 54); only after that approval do the codes go into the contract, i18n and the data model through normal PRs. No code is approved yet. |
| D15-6 | Platform jobs and strict workflows (api #209; board item 53 closed): owner chose Option A. A platform job (status deletion or status rebind, through `SystemMoveStatus`) may move an issue across a gap in a strict workflow. Platform jobs only: users and automation rules stay bound by strict workflows. Every such move is audited through the existing issue event and audit mechanism (class for Simon to propose, Michael to confirm). Recorded as B67-PLATFORM1. |
| D15-7 | Ownership of the project role-defaults operations (api #204 item 1; board item 35 closed): owner chose Option A. `getProjectRoleDefaults` and `putProjectRoleDefaults` stay in `fields.yaml` (F06, lane C) with atoms `field.config.read` (read) and `role_field.defaults.manage` (write); not pasted into `projects.yaml`; the F10 doc gets a pointer and drops its `project.read` statement for this read. Recorded as B68-ROLEDEF1. |
| D15-8 | Ownership and response of `convertIssueToProject` (api #204 point 5; board item 36 closed): owner chose Option B (Michael recommended Option A). The operation moves to `issues.yaml` (F04, lane B) with the full response body `{project, moved_issue_ids[], closed_issue, change_group_id}` as a new response type, and is removed from `projects.yaml`. Atoms (as pasted: `all` of `issue.convert`, `project.create`, `issue.archive`, `issue.read`), `x-slice: after` and entitlement `core` carry over. Recorded as B69-CONVERT1. |
| D15-9 | Share token flags of `createRoadmapShare` (api #204 point 8; board item 37 closed): owner chose Option A (Michael recommended Option A). `createRoadmapShare` sets both `x-mints-secret` and `x-reveal-once`. `x-reveal-once` withholds the response body from idempotency storage (replay answers `409 replay_unavailable`); `x-mints-secret` refuses explorer-token credentials on the operation and ties it to the minting checks. Recorded as B70-SHARETOKEN1. |
| D15-10 | `exportRoadmap` idempotency (api #204 point 10; board item 38 closed): owner chose Option A (Michael recommended Option A). `exportRoadmap` sets `x-idempotent: false`. The idempotency middleware then ignores an `Idempotency-Key` header on the route (no claim, no replay, header not rejected); no other contract rule applies. Recorded as B71-EXPORTIDEM1. |
| D15-11 | Drain role of `kb_event_buffer` (api #210 owner item 2, from Alan's report; not a numbered board item): owner chose Option A. `draqen_rollup` (SELECT, DELETE) drains it as built; the data model (04 section 14.13) is updated to match instead of `draqen_system`. No migration. Recorded as B72-KBDRAIN1. |
| D15-12 | Release that raises `min_compatible_release` for the api #206 contract file (board item 43 closed): owner chose Option A. Decided at the next release cut; the contract file `kb/20261213120000_snapshot_fk_dup_drop.contract.sql` stays merged but gated. A release-cut checklist line is added (`docs/ci-cd.md` section 7): at the release cut, raise `min_compatible_release` to a release AFTER the one that introduced the dependent expand migrations (strictly greater, per F00 RULE-21), once no running release needs the old schema, so nothing runs early. Recorded as B73-MINREL1. |
| D15-13 | `collab_chunks` `id` column (api #196; board item 40 closed): owner chose Option A. The data-model table in `docs/data-model/04-planning-views-content.md` 13.11 now lists `id uuid` with `UNIQUE (workspace_id, id)` (migrationlint `tenant-unique`); the migration is not changed. Recorded as B74-CHUNKID1. Counts unchanged. |
| D15-14 | FK `ON DELETE` for the three status FKs (api #207; board item 41 closed): owner chose Option A. `sla_pause_rules.status_id`, `issue_sla_pauses.status_id` and `intake_sources.initial_status_id` use `ON DELETE NO ACTION`, as built; the columns stay nullable (data model 05). A hard delete of a status that any of them references is refused; nothing is silently nulled. Statuses have no DELETE grant anyway (data model 03). Recorded as B75-STATUSFK1. No code change. Counts unchanged. |
| D15-15 | `email` depends on `workflow` (api #207; board item 42 closed): owner chose Option A. `workflow` is added to the `email` entry's `depends` in `db/migrations/modules.yaml`; lane E accepts the one-line change now and Denis reviews it when he starts. api #207 did not edit `modules.yaml` (main still lists `depends: [platform, identity, issues, customers]`), so a small api PR is still to be made (uncounted claim `F00-email-depends-workflow`, Alan). Recorded as B76-EMAILDEP1. Counts unchanged. |

### Dec 17 2026
| Id | Decision |
|---|---|
| D17-1 | Access to `customer_projects` (api #223, F14-U-01): owner chose Option A. Customers and guests are denied direct access to the table (05 section 7.4 deny-by-default; explicit row added). The roadmap renderer for a share with `restrict_customer_id` reads it through the authorized renderer path `customers.LinkedProjectIDs(ctx, customer_id)` (project ids only for the share's customer, ANDed with `visibility='customer_visible'` and the share filter, F10 RULE-56). api #223 keeps its internal-only guard for all table access. Implementation shape (definer function versus service read) is for Alan to propose, Michael confirms. `trg_customer_project_org` stays a separate follow-up. Recorded as B77-CUSTPROJ1. Counts unchanged. |
| D17-2 | Category path duplicates (api #210 owner item 8, F13-KB-01; board item 55 closed): owner chose Option A. `kb_categories` live paths are unique per workspace and language; on a collision the writer appends a numeric suffix (`-2`, `-3`) in the same transaction; a rename adds `kb_slug_redirects` rows; no manual cleanup. The R-2 unique index stays as the safety net; the api #210 migration is not changed. Writer: unit F13:KB-05 (lane D, Alan). The redirect target language prefix was answered separately (D17-3, item 56). Recorded as B78-KBPATH1. Counts unchanged. |
| D17-3 | Redirect target language prefix (api #210 owner item 4, F13-KB-01; board item 56 closed): owner chose Option A. The redirect target path stays without the `/{lang}/` prefix; the caller builds the language prefix (the redirect row is language-scoped, so the caller knows the language). Caller: the `kb-public` origin redirect handler (unit F13:KB-16, lane D, Alan). Recorded as B79-KBREDIR1. Counts unchanged. |
| D17-4 | Tracer provider ownership (api #208, F27-I10; board item 46 closed): owner chose Option A. `obs.Init` INSTALLS the injected tracer provider into the global OpenTelemetry holder, only inside `obs.Init` and never at import time, so library spans (HTTP clients, DB drivers) appear without extra wiring. Tests that pass their own provider are unaffected (`Init` is explicit). OpenTelemetry stays off by default. State of the code (api #208, merged): `Init` today installs the provider only into the obs package's own holder (`obs.SetTracerProvider`, used by `obs.Span`) and the package never touches the global OTel holder, so this is a change, built in a follow-up (lane A, Britani). Items 47 and 48 stayed open then (47 closed by D17-5, 48 closed by D17-6). Recorded as B80-TRACER1. Counts unchanged. |
| D17-5 | Metric set (api #208, F27-I10; U22 proposals M03 and M06; board item 47 closed): owner chose Option A. Keep the existing 13-entry metric map as built. The SIX core EMF metrics of F27 12.1 ("6 core EMF metrics (stay within 10 free custom metrics)") are the default-enabled set at the `minimal` level; the other seven are available but OFF by default. The dimensions of each metric are recorded in ONE table (M03) so cardinality stays bounded. F27 does not name the six, so Britani proposes which six and the dimension table in a PR, and Michael confirms. State of the code (derived, from api #208 `metrics_emf.go`): `coreMetrics` has 13 names that all emit at every level including `minimal`, with no per-level default-enabled flag, so this is a change (lane A, Britani). Item 48 stayed open then (closed by D17-6). Recorded as B81-METRICSET1. Counts unchanged. |
| D17-6 | OpenTelemetry exporter dependency (api #208, F27-I10; board item 48 closed): owner chose Option A. The OpenTelemetry exporter stays OFF. The SDK and exporter dependency is added with a licence audit and a binary-size note BEFORE it lands. Nothing changes now: OTel is off by default (F27 12.6, `OTEL_SDK_DISABLED=true`) and `go.mod` has only the OTel API modules (`otel`, `otel/trace`). Licence of the SDK and exporter packages: to be audited in the unit (not claimed here). Derived, not owner words (Michael's reading): F27:I53 is the unit that pulls in the SDK and exporter, so it is gated by a first sub-step (licence audit row per new module, binary-size note, `go.mod` gate); I53 is not started and unclaimed; no separate F27-otel-exporter unit. The `sbom-license` CI job is a stub today (lane A item). Recorded as B82-OTELEXP1. Counts unchanged. |

### Dec 18 2026
| Id | Decision |
|---|---|
| D18-1 | Live path wins on reuse (api #233, F13:KB-05; new question from the independent review, no board number): owner chose Option A. Creating, renaming or moving a category onto a path deletes any `kb_slug_redirects` row from that exact path in the same transaction (the old redirect is never reached because a live path resolves first); old links to the former category land on the new one. Recorded as B83-KBPATHREUSE1 (refines B78-KBPATH1's redirect rule of D17-2). Lane D TODO. |

### Dec 19 2026
| Id | Decision |
|---|---|
| D19-1 | Company-email commits stay in history (docs main commit 3dcf1978 from PR #176, and the superseded head e6cae6b9 of PR #202): owner decided no history rewrite and no GitHub support request; the repos stay public until the owner makes them private after all lanes finish; all public-repo hygiene rules (no secrets, employer names, account ids, absolute paths) remain in force until then; after privatisation fresh lane sessions start (start prompts re-issued by Michael). Paused sessions may resume. A CI guard now rejects PRs with non-noreply commit emails. Recorded as B84-IDENTITYHISTORY1. |
| D19-2 | KB slugs keep the native script (api #233 report, F13; new question, no board number): owner chose Option A. For article titles in non-Latin scripts the generated slug keeps the native script (Unicode letters and digits kept, spaces to hyphens, other characters dropped), URL-encoded on the wire; uniqueness and redirect comparisons use NFC-normalised text. Recorded as B85-SLUGSCRIPT1. Unit F13:KB-06 (lane D). Counts unchanged. |

### Dec 20 2026
| Id | Decision |
|---|---|
| D20-1 | F25 seats, events and workspace discounts: no gate, no plan limit (api #224 open item; new question from Britani's list, no board number): owner chose Option A. (1) Endpoint gate: `listSeatSnapshots`, `listBillingEvents` and `listWorkspaceDiscounts` keep `x-entitlement: null` (no entitlement key gates them; open to `billing.read` only). (2) Plan limits: the launch plans define no `kind=limit` entitlement for them; a later null value means unlimited (F25 RULE-5); adding limits is a later pricing decision and a data change. Michael's reading, derived: the owner answered Option A to a question that framed both the gate and the limits; the answer holds under both readings. Recorded as B86-ENTLIMITS1. Lane A (Britani). Counts unchanged. |
| D20-2 | F06-04 codes RULE 1 (item 54 context): owner chose Option A. Conditions the user cannot fix are not public codes: they answer with the generic internal error, no i18n key; the server logs and fails closed (A5, A6, A7, B11, C2 for a corrupt stored document only; D5 uses the generic `service_unavailable`). Recorded as B87-CODERULE1. |
| D20-3 | F06-04 codes RULE 2 (item 54 context): owner chose Option A. One shared generic field-code vocabulary with `errors.field.<code>` keys; `not_found` on `team_id` becomes `unknown_reference`; feature-specific codes get the prefix of the owning module; `length` becomes `too_long`. Recorded as B87-CODERULE2. |
| D20-4 | F06-04 codes RULE 3 (item 54 context): owner chose Option A. Publish on a conflicted draft keeps the built generic `conflict` (409) with `extensions.current`; the F06 doc 4.1 is updated. Recorded as B87-CODERULE3. |
| D20-5 | F06-04 validation code table APPROVED (board item 54, closed): owner chose Option A on the AMENDED table (85 rows, unaltered), including Michael's calls of B87-MICHAELCALLS. Recorded as B88-CODETABLE1. |

### Dec 21 2026
| Id | Decision |
|---|---|
| D21-1 | F07 property P1 and size limits (owner decision, Option A): P1 holds for every valid filter whose text fits the limits of F07 8.4.1 (8192 bytes, 50 terms, 6 levels); a valid filter above them has no text form and the editor shows it as JSON only; `Validate` is not tightened, nothing is rewritten. Recorded as B89-GRAMP1SIZE1. Counts unchanged. |
| D21-2 | F07 printer grammar syntax (B63-GRAM1) CONFIRMED. Michael's call, not owner words: Simon's 12-row proposal stands with amendments (`.rcontains` only where `.contains` would map to containsIgnoreCase; full EBNF for `with`, `with` reserved as nested field name, 0 members an error, 1 member direct form; extra row 12 cases; `ql:1` extended, no bump). Row 3 key reservation held (see open list). Recorded as B89-MICHAELGRAM. Counts unchanged. |

### Dec 22 2026
| Id | Decision |
|---|---|
| D22-1 | F14 customer-project link limit (owner decision, Option A; B90-LINKLIMIT1): at most 500 live project links per customer; the 501st returns `422 project_link_limit`. A fixed technical limit, not a plan limit. Documented in the contract and F14 (RULE-76). |
| D22-2 | F14-U-08 review calls. Michael's calls, not owner words (B90-MICHAELLINK): unlink needs `project.read` AND `customer.edit`; workspace-wide serialization of KB category and article writes accepted as a known contention point to measure under load; DB refuses a category whose parent has a different language; Note.body shape left open for Michael (contract is inconsistent); 404 for unlinking an unlinked project and 409 for a duplicate link. |

### Dec 23 2026
| Id | Decision |
|---|---|
| D23-1 | F07 empty object on a scalar key (owner decision, Option B; B91-EMPTYOBJ1): `{"priority":{}}` is not rejected; `Validate` stays unchanged. Documented in F07 8.4.5a as the single non-printable exception to P1 (JSON only in the editor). |
| D23-2 | F14 customer note size limit (owner decision, Option A, covers the number 200000 as a fixed technical limit, not a plan limit; B92-NOTELIMIT1). Unit and error are Michael's clarification from the built code (derived), not owner words: 200000 bytes of the serialized body envelope `{schema:1, doc}`, over-limit `422`, field `body`, code `richtext_too_large`; Michael tells the owner so the owner can object. Documented in F14 (RULE-77). |
| D23-3 | Default-and-switch rule (owner direction, B93-DEFSWITCH1): a question with a recommended option is not asked; the recommended option is built by default and the alternative sits behind an admin setting. Big alternatives become a stub listed in `docs/build/PENDING-ALTERNATIVES.md` with progress and hours (estimates, separate from work-units). The rule and the 'still ask the owner' list are in the section 'Default-and-switch rule' below. |
| D23-4 | Customer id lists in event payloads (owner answer, Option A, B94-EVTLISTS1): internal-audience payloads may carry the customer id lists the event catalogue requires; the lists are never in what a customer sees. For `issue.visibility_changed` (`C:P-VIS`) the P-VIS projection keeps only `issue_id, identifier, gained or lost` (Michael's reading, not owner words). |

### Dec 24 2026
| Id | Decision |
|---|---|
| D24-1 | Audit class for platform-job gap crossings (owner answer, Option A, B95-GAPAUDIT1; owner words 'Option A (recommended)' cover the design as summarised in the question): one security-level audit row `workflow.gap_crossed` per SystemMoveStatus batch and reason; per-issue evidence as a `gap_crossed` object on the `issue.status_changed` history row; engine method `CheckPlatformMove` with an allow-list of only `status_deletion.run` and `workflow.rebind_run` from trusted runner context; audit failure fails the move closed. Option B (one row per issue) rejected. That the eight sub-decisions in lane C DECISIONS part 11 are approved as recommended is Michael's reading of the owner's answer (derived), not owner words; the owner can object. |
| D24-2 | Privileged database path for background jobs across the tenant-role boundary (owner answer, 'privileged database path A is ok', B96-PRIVPATH1): one `SECURITY DEFINER` function per privileged operation: a no-login owner role, `EXECUTE` granted only to the worker role, `search_path` pinned, the workspace id checked inside the function, one reviewed definerlint allow-list row per function; each function needs its own migration and an independent security review. Not chosen: Option B (broad grants to the system role) and Option C (insert-only RLS policies on the tenant role) as the general pattern. Applies to F25 ledger writes (lane A) and the F14 counters elevated read (lane D, QD-14). Michael's reading (derived): default for future privileged platform-job operations; Option C stays allowed for strictly per-workspace operations already under the tenant role (lane A's recommendation, not owner words). |

### Dec 25 2026
| Id | Decision |
|---|---|
| D25-1 | Partition maintenance (owner answer, B97-PARTDROP1; owner words 'Option A (recommended) default and Option B behind a toggle setting'): the partition job drops expired day and month partitions exactly per the declared retention, with a 7 day alert window before the first real drop in each environment; creating partitions only (drops manual) is reachable through a toggle setting. Details and Michael's reading in B97-PARTDROP1. |

### Dec 28 2026
| Id | Decision |
|---|---|
| D28-1 | Tour and training plan (owner answer, B98-TOURDEFAULTS1 and B98-SANDBOXIDB1; owner words 'yes to all' and 'yes use indexedDB'): CI-built Playwright PDFs hosted per release and language; tour on for first run only with admin and per-user switches; training icons visible with an admin setting to hide; sandbox storage in IndexedDB with a 1 hour TTL (its own database, Michael's reading), F26 RULE-1 unchanged. The library default (own machine plus `@floating-ui/dom`) is read as covered by 'yes to all' (Michael's reading, not owner words). |
| D28-2 | STRICT RULE, training data isolation (owner rule, B99-TRAINISOL1): no test or training data is ever visible to the real or live UI, and the two never mix or conflict through API sync, for any role. Testable requirements TI-R1..TI-R15 in `docs/ui/TRAINING-GUIDES.md` section 11. |

### Jan 2 2027
| Id | Decision |
|---|---|
| D02-1 | Unit completion authority (owner answer, B100-DONEAUTH1): the lane records evidence against the whole unchanged acceptance row, an independent reviewer verifies it, and Michael confirms the reviewed docs update; existing owner/security decisions still require owner approval. Preserve unknown, partial and blocked states until proven; no unit automatically becomes DONE. No approval is given for QB-4, QB-18, an acceptance-record format, self-attestation authority, any GitHub Actions setting or deploy. The separately approved status-tooling code PR requires separate review and is a distinct action, not proof of a merge or fix. Counts, totals and estimates unchanged. |

### Default-and-switch rule (B93-DEFSWITCH1, Dec 23 2026)
Michael's wording of the owner direction. Full text: `docs/build/PARALLEL-LANES.md` section 16.
- A question with a recommended option is not asked. The recommended option is built; the other way sits behind an admin setting (recommended value as default). Big alternatives become a stub plus a row in `docs/build/PENDING-ALTERNATIVES.md` (progress %, hours). Sessions do not ask about pending items until the owner asks.
- Still ask the owner (a default cannot stand in): prices, plan limits, anything that changes a count or the work estimate; security, privacy, legal, licence and compliance choices and irreversible data rules; customer-visible promises (SLA, retention period); spending, infrastructure accounts, secrets; cases with no clearly recommended option, or where lane and reviewer disagree on which option is recommended.
- Existing owner decisions are unchanged.

### Earlier decisions that stay valid
- Earlier decisions stay valid: ADR-016 (React Aria Components, plain CSS; PWA first, then Capacitor and Tauri), lanes inside one repo each, `docs/build/BASE-MIGRATIONS-DESIGN.md` approved with defaults.

## (d) Handoff of Dec 11 2026 (what moved to whom; the state of that day, not today's: see sections a and e for Dec 16)

| To | Items |
|---|---|
| Britani | partition creator bootstrap (Q2); the `knownUntil` allowlist; F00-U44 and F00-U30 stay gated behind the AWS and Neon spikes; F27, F28, F25 units; KB-1 (api #158 to #170 are merged) |
| Simon | F06-01 (replaces the status guard stub, no DELETE on `statuses`); F07-U01; remaining F07, F09, F11 contract pastes |
| Alan | F10-92 follow-up PR api #171 (A7: review and land) and the other open points of api #165; F14-44; F12 and F14 units |
| Denis | F15, F18, F20 units; F16-U02 paste |
| Taylor | F21 to F24, F29 units; F23-U1 paste |
| Manish | `stories-vrt` baselines (workflow_dispatch `update-vrt-baselines`); UI boot chunk limit (~32 KB) and `publish-dev` gating are already merged (ui #27); F26 remainder and all UI feature units |
| Chanel | F05-U03 (`rich_text_file_refs`); F05-U08 to U11; F04-U04 and F04-U05 (key counter and resolver, event writer; need a database); F02 services (F02-05 seats); `invitation_shares.issue_id` FK file; authzcache follow-ups (teams `deleted_at` epoch bump; `mutations.sh` not in CI); F02-48 follow-ups (`owner_missing` ignores `expires_at` and deactivated members; FK validate in the same transaction). Detail: `docs/build/lanes/B/{HANDOFF,TODO}.md` |
| Michael | board, owner queue, docs syncs, review of every handoff; sets stale claims to `released` or `merged` |

Per-lane detail: `docs/build/lanes/<X>/{HANDOFF,TODO,DECISIONS}.md` (new top entries dated Dec 11 2026).

## (e) Repo heads (checked with `git ls-remote` and `gh pr list` as of 2026-12-16 about 16:25 UTC; re-check before relying on them)

| Repo | Head | Date of head commit |
|---|---|---|
| `draqen-api` | `e490f8cd` (api #218 merged) | Dec 15 2026 16:08 UTC |
| `draqen-docs` | `7f0c395d` (docs #180 merged) | Dec 15 2026 13:51 UTC |
| `draqen-ui` | `e55e7af2` (ui #32 merged) | Dec 11 2026 |

Open pull requests (owner from the claim file):

| Repo | PR | Unit | Owner |
|---|---|---|---|
| `draqen-api` | #217 | F12-U01 follow-up: column grant and purge function for `collab_tickets_used` (B61-COLLAB1, B61-COLLAB2) | Alan (lane D) |
| `draqen-api` | #215 | F11-02 cycle CRUD handlers | Simon (lane C) |
| `draqen-api` | #211 | F07-U08 filter lexer, parser, printer | Simon (lane C) |
| `draqen-api` | #204 | F10-U-F10-02 projects contract paste | Alan (lane D) |
| `draqen-api` | #197 | F11-11 versions service and API | Simon (lane C) |

`draqen-ui`: none open. `draqen-docs`: none open (besides this sync PR). The list changes quickly: re-run `gh pr list --state open` in each repo.

## (f) Machine layout

- Machine 1 (16 GB): Michael, Britani, Simon.
- Machine 2 (16 GB) from Dec 11: Chanel, Alan, Denis, Taylor, Manish, as the owner starts them.
- Each machine has its own heavy-slot lock directory (at most 2 database-heavy agents per machine). Shared state between machines is GitHub only: claims, this board and the lane files. Local handoff folders are per machine and not shared.

## (g) Main-CI watch list

Rule (learned Dec 10): before merging any contract or migration PR, merge current main into it and re-run the merged-tree checks; after every merge check main's fast jobs (`contract`, `unit`, `generate-and-lint`) and tell the lane when main is red.

| Repo | What to watch | State |
|---|---|---|
| api | go1.26.12 (api #181) clears the stdlib `govulncheck` findings | merged; re-run `govulncheck` after any toolchain bump |
| api | push CI on `d99f2cfa`: lint, contract, unit, cdk-synth, build-arm64 green | green; the scheduled run of `d99f2cfa` failed `security` (gitleaks) and `integration-floci`, fixed by api #170 (merged; the floci fix is not verified end to end) |
| api | `tools/contract/merge` fail-fast test is time-based and grows with every fragment (about 120 s package) | fixed by api #167 (counts work, not time) |
| api | red main after two contract PRs defined the same schema (`Comment`), fixed by api #162 | prevention is the rule above |
| api | dbtest duration | sharded by api #169 (4 shards) |
| ui | scheduled run on `b3951000`: `stories-vrt` failed (push run green) | fixed by ui #30 (Ladle config); baselines not committed (OWNER or lane F) |
| api, ui | first scheduled full runs (03:00 and 18:00 UTC) after `CI_IMPACT_MODE=select` | the issue `Scheduled full pipeline failing` is expected on the first run (api `security`, `integration-floci`); a red first run is a finding, not a selector fault |
| ui | `publish-dev` failed twice before ui #27 | fixed (skips without the aws-region input); the WebKit locale-switch flake is fixed by ui #28 |
| ui | boot chunk size limit 32 KB; first-load budget 180 KB | headroom review at under 3 KB |
| api | main `e490f8cd` (as of 2026-12-16 about 16:25 UTC): `platform-checks` (push, run 49585329970) succeeded. The push `ci` run 49585330027 is in state waiting: the waiting job is `deploy-dev` (the environment approval gate); the other jobs were skipped. This is expected. Never approve `deploy-dev`. | green apart from the expected gate |
| api | scheduled runs on the same head `e490f8cd` (Dec 16): `ci` (schedule, run 49751730396) succeeded; `full-scheduled` runs 49752877503 and 49761864857 succeeded; a later duplicate `platform-checks` (schedule, run 49752907392) was cancelled, which is expected for a duplicate run, not a failure | green |
| ui | main `e55e7af2`: `ci` (run 49751811900) and `full-scheduled` (run 49753221925) succeeded | green |
| docs | main `7f0c395d`: `kb-index` workflow succeeded; the `check` job runs on every PR | green on main |

## (h) Knowledge Base programme

Owner decision Dec 11 2026: GO for phases 0 and 1. **KB-0 and KB-1 are UNCOUNTED PROPOSALS.** `work-units.csv` and the counts are not edited; the plan stays at 1,259 units and 1,468.0 session-days until the owner confirms counts. Goal: one trustworthy, searchable knowledge base about Draqen that always says whether a thing is built, designed or only proposed.

| Phase | Name | Owner | Status | Claim |
|---|---|---|---|---|
| 0 | KB-0 Doc front matter and truth status | Michael (docs-only agents, light) | schema merged (docs #103, status rules docs #116), `status.py` and CI check merged; front matter rollout not started (`docs/tools/kb/enforced-dirs.txt` is still empty) | `docs/build/claims/KB-0.md` |
| 1 | KB-1 Engineering knowledge index and MCP tool | Britani (lane A tooling) | merged: index builder (docs #126), MCP server (docs #127), eval set, README and demo (docs #128); the `kb-index` workflow runs on every push to main and succeeded on `7f0c395d`. Eval as of Dec 16 (docs-only index, 70 questions, 64 evaluated): hit@3 0.8261, status correctness 0.9231, negatives 1.0, gate PASS. Open: the contract questions need an api read token in CI | `docs/build/claims/KB-1.md` |
| 2 | Customer-facing article generation | not assigned | FUTURE, not approved | none |
| 3 | Per-workspace support agent | not assigned | FUTURE, not approved | none |

### KB-0: Doc front matter and truth status (docs only)
- **Front matter:** a small YAML block on every doc under `docs/features`, `docs/data-model`, `docs/adr`, `docs/ui`, `docs/build` (lane and handoff files are exempt) with `id`, `title`, `audience` (`internal` or `customer`), `status` (`built`, `designed`, `proposed`, `mixed`), `features` (list of `F..` ids), `entitlement` (plan key or `none`), `verified_against` (api commit or date), `owner` (team name).
- **Script `docs/tools/kb/status.py`:** derives status per unit and per feature. A unit is built when its claim file status is `merged` (`released` means a stale claim set free, not built; B58-RELEASED), or its work-units row text says MERGED, or a merged api PR title contains the unit id (the existing heuristic is reused). Units it cannot decide are reported, never guessed. Output `docs/tools/kb/status.json` is deterministic and committed only when its content changed.
- **Truth rules `docs/build/KB-TRUTH-RULES.md`:** built code beats contract, contract beats feature doc, feature doc beats proposal. Known conflicts are listed there (issue-type shapes, rich-text limit, batch maximum 500 versus 250, and the other open items of section b).
- **CI:** the docs `check` workflow validates front matter (schema, known feature ids, status values) and runs `status.py --check` (fails only on newly undecidable units).
- **Rollout:** batches, one PR per directory, only adding front matter; `audience` defaults to `internal`; customer candidates are marked in phase 2.
- **Acceptance:** every in-scope doc has valid front matter; CI fails on missing or invalid front matter; `status.json` matches merged units in a reviewed sample of 30 units; hygiene scan; `build.py` unchanged (units=1259 problems=0).

### KB-1: Engineering knowledge index and MCP tool (code, lane A tooling)
- **Index `docs/tools/kb/index/`:** a read-only search index built from draqen-docs (all in-scope docs, contract fragments, catalogue, work-units table, `status.json`). Chunks by heading with metadata: doc id, section path, feature ids, status, audience, entitlement, source file and line, repo commit. SQLite FTS5 with BM25 first; embeddings optional later behind a flag (no paid calls in CI). Deterministic and incremental rebuild; runs on every docs merge in CI and publishes the index as a build artifact (not committed).
- **MCP stdio server (read-only, no network):** `kb_search(query, filters feature, status, audience, limit)`, `kb_get(doc_id or file#section)`, `kb_status(unit or feature)`, `kb_related(feature)`. Every answer carries source file, section, status and commit. When status is not `built` the answer says "designed/proposed, not built".
- **Eval `docs/tools/kb/eval/questions.yaml`:** at least 40 real questions with expected sources; the runner reports hit@3 and status correctness and fails CI under thresholds (start: hit@3 at least 0.8).
- **Gate rule, the ratchet (Michael's own call, Dec 15 2026; not an owner decision):** the eval gate on hit@3 is 0.8. It may be raised only by a docs PR that shows the measured score, and is never lowered without an owner decision. Current measured hit@3: 0.8261 (docs-only index, Dec 16).
- **Eval status score (Dec 16):** question ST03 expects F11-01 to be `in_progress`, but F11-01 is now built (api #193), so status correctness dropped from 1.0 to 0.9231 (gate 0.9, still PASS). Follow-up for Britani: update ST03 in `docs/tools/kb/eval/questions.yaml`.
- **Safety:** public content only, hygiene scan on outputs, no secrets, documents the truth rules and the "I cannot confirm this is built" behaviour, logs nothing sensitive.
- **Acceptance:** tests, eval thresholds, README, a 10-minute demo script, independent review, public-hygiene scan.

### Future phases (not approved, no claim)
- **Phase 2:** customer-facing article generation into the F13 knowledge base, with plan and entitlement badges, after the UI mock and the product features exist.
- **Phase 3:** a per-workspace support agent inside Draqen: tenant-scoped, plan-aware, hands off to humans, feedback goes into `kb_feedback`; includes embedding-based retrieval.

## (i) Speed tooling (added by the owner, Dec 11 2026; described from the PR bodies and repo files)

- **Team layout.** Michael is CEO (no coding: board, prompts, owner queue, docs). Lane A Britani (F00, F25, F27, F28), lane B Chanel (F01 to F05), lane C Simon (F06 to F09, F11), lane D Alan (F10, F12 to F14), lane E Denis (F15 to F20), lane F Taylor (F21 to F24, F29), UI Manish (`draqen-ui`, F26). Machine 1 runs Michael, Britani and Simon; machine 2 (16 GB, from Dec 11) runs the rest. Per machine at most 2 database-heavy agents (slot lock directories) and at most 2 light agents per lane session. Shared state only through GitHub: claims, this board and the lane files.
- **Impact-based test selection and a scheduled full pipeline** (api #183, ui #29; design `docs/build/CI-IMPACT-AND-SCHEDULED-FULL.md`). `tools/ci/impact` computes the tests a PR can affect (changed Go packages plus reverse dependents, path rules); anything it does not know runs FULL. `push` to `main`, merge groups, `workflow_dispatch` and the schedule are always full. The scheduled full run is at 03:00 and 18:00 UTC, report-only, and opens or updates the issue `Scheduled full pipeline failing`. `CI_IMPACT_MODE=select` is set; `full` rolls back. Label `ci:full` forces a full run.
- **Go toolchain go1.26.12** (api #181): clears five stdlib `govulncheck` findings.
- **GitNexus** (code knowledge graph for the code repos; api #190, ui #31, docs #115): advisory only (callers, flows, import blast radius for Go and JS). It never selects tests and does not see SQL, YAML, contract or build-tag couplings. The index is local to a clone and never committed; usage rules are in each repo guide (`CLAUDE.md`, ui `CONTRIBUTING.md`). Licence: PolyForm Noncommercial 1.0.0, a known restriction recorded Dec 23 (Michael): local advisory aid only, never in CI, nothing shipped depends on it. No index statistics are recorded here.
- **ripgrep for docs search:** `python3 docs/tools/find/find.py` (docs #117) is deterministic, uses ripgrep as a prefilter when installed and a pure-python scan otherwise (`docs/tools/find/SKILL.md`).
- **Docs KB tooling** (docs #103): front matter validator, `docs/tools/kb/status.py` and CI check; rollout and KB-1 as in section h.

**Measured PR-to-merge times (Dec 16 2026, from `gh pr list --state merged`: `createdAt` to `mergedAt`, hours; p90 is the 90th percentile by rank).** The two periods are the merge days Dec 9 to 10 (before the tooling below) and Dec 11 to 15 (after it). The tooling was introduced during the second period, so this is a before and after count, not a controlled test; PRs that waited for an owner answer or a review count as slow.

| Repo | Period | Merged PRs | Median h | p90 h | Merged per calendar day |
|---|---|---|---|---|---|
| api | Dec 9 to 10 | 58 | 0.91 | 3.15 | 29.0 |
| api | Dec 11 to 15 | 38 | 1.48 | 13.39 | 7.6 |
| ui | Dec 9 to 10 | 26 | 0.26 | 0.69 | 13.0 |
| ui | Dec 11 to 15 | 4 | 0.21 | 0.46 | 0.8 |
| docs | Dec 9 to 10 | 43 | 0.01 | 0.07 | 21.5 |
| docs | Dec 11 to 15 | 78 | 0.05 | 0.56 | 15.6 |

- api merged per day, Dec 9 to 15: 26, 32, 16, 10, 3, 5, 4 (Dec 12 and 13 are a Saturday and a Sunday). The api median grew from 0.91 h to 1.48 h and the p90 from 3.15 h to 13.39 h. The measurement does not show a faster api merge time after impact selection (api #183, `CI_IMPACT_MODE=select`, merged Dec 11), GitNexus (api #190), the docs finder (`find.py`, docs #117) or go1.26.12 (api #181). Reasons are not measured here: the later PRs are larger units (F06-03 to F06-08, F27 stacks) and several waited for owner answers or reviews.
- ui: 4 PRs merged Dec 11 and none after through Dec 15, so there is no usable sample for that period.
- docs: the merge time is minutes in both periods; the count per day is about the same.
- The CI duration of the selected versus full pipeline is not measured in this sync; the first figures belong to the first scheduled full runs (api `full-scheduled` runs on Dec 16 succeeded).

**Weekly PR activity (Dec 23 00:00 UTC inclusive to Dec 30 00:00 UTC exclusive, 2026).** For each repo, `gh pr list --state merged` supplied the complete merged-PR sample; filter by `mergedAt` in that interval, then measure `createdAt` to `mergedAt` in hours. Median is the middle value (mean of the two middle values for an even sample); p90 is the nearest-rank 90th percentile. Durations are rounded to two decimal places.

| Repo | Merged PRs | Median h | p90 h |
|---|---:|---:|---:|
| api | 69 | 1.51 | 8.61 |
| docs | 188 | 0.04 | 0.31 |
| ui | 30 | 0.28 | 0.75 |

These are PR counts, not completed work units, and elapsed PR-to-merge time is not active-work duration: it includes review and waiting, may omit work before PR creation, and can begin before the interval. Unmerged work, including open PRs, is excluded; merged PRs for partial units are included. The samples include docs, follow-ups and other work that may not map one-to-one to units; they do not establish a unit-completion pace or a tooling cause.

## (j) Estimate (the assistant's estimate, not a commitment; re-run Dec 16 2026)

- **Plan size (unchanged):** the work-unit table has 1,259 units and 1,468.0 session-days. Counts were not edited.
- **Built so far (Dec 16 2026, `python3 docs/tools/kb/status.py --gh --refresh-prs`, the heuristic of section h: merged claim, row marked MERGED, or a merged api PR title with the unit id):** 161 units and 160.5 session-days (the sum of the `days` column of those units). On Dec 11 it was about 151 units and 150.5 session-days. This is a **lower bound**: title matching misses renamed or merged units, uncounted follow-ups carry no days, and units whose PR title lacks the id are not found. `status.py` also reports 1 undecidable unit (F27:I08, see lane A) and 5 in progress.
- **Remaining (plan days minus the days of built units): 1,307.5 session-days.** By lane (feature to lane as in the lane tables): A 212.5 (102 of 283 units built), B 212.0 (11 of 191), C 201.0 (15 of 185), D 207.0 (6 of 177), E 223.0 (7 of 206), F 207.5 (11 of 170), UI 44.5 (9 of 47). The sum is 1,307.5. This is an upper bound on what is left, for the same reason. The older split by `side` (api, ui, infra, docs) is not recomputed: the `side` column has mixed labels.
- **Observed pace, as a range (measured, NOT a forecast):** since Dec 9 about 160.5 session-days of built units over 8 calendar days is about 20 days per calendar day, which would be about 65 calendar days for the remaining 1,307.5 days. Dec 11 to 15 alone is about 2 session-days per calendar day, which would be about 650 calendar days. So the range is roughly 65 to 650 calendar days. Why it is so wide: the Dec 9 to 10 burst of 58 api PRs (early foundation units, mostly built by Michael before the handoff); the lane ramp-up (lanes B, D, E and F had built only 6 to 11 units each by Dec 16); a weekend inside Dec 11 to 15; uncounted units (CI, docs, catalogue, follow-ups) carry no days, so they are work done that the pace does not show; and the built count is a title-matching lower bound.
- **Earlier calendar estimate (Dec 11): 130 to 170 calendar days (range 100 to 220), not yet re-based.** Michael re-bases it after one full week with all lanes running. Its assumptions stand unchanged: all 7 lane developers work in parallel; 2 database-heavy agents per machine; owner decisions answered within a day; spikes (AWS, Neon) in the week of Dec 21; no scope growth; counts as in the table. The remaining critical path (about 20.5 days on Dec 11) is not recomputed.
- **Weekly evidence note (Dec 30 2026):** Michael's Dec 30 local handoff (`live/MICHAEL/START-NEW-MICHAEL.md`) says lanes E and F await the second machine; a full week with all seven lanes running is not established. The estimate and Dec 16 built and remaining figures above are not refreshed or re-based. The `status.json` artifact at docs head `69e46dba` is not verified current: its merged-PR input snapshot `merged-prs.json` was last changed Dec 16. Weekly PR activity in section i cannot substitute for verified unit progress: it excludes unmerged work but includes merged PRs for partial units.
- **Not reachable:** full-scope targets of 15, 40 or 90 days.
