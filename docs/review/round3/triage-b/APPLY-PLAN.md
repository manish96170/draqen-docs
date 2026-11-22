# Apply plan for the round 3 review, part B (S1, F05, F17, F21, F30)

Date: 2026-11-22. **Status: resolved Nov 22 (batch 20, owner "take your picks"; recommended options applied).** Inputs: `RESOLUTION.md` (verdicts and exact locations), `DECISIONS-NEEDED.md` (ids `R3B-*`). **Nothing in the originals was edited by this review.** Line numbers are today's; re-locate by heading and rule id because other writers touch these files (the triage-a writer edits `data-model/*` and may touch F06; an actor-column sweep touched all docs on Nov 21).

## 0. Rules for the writer

1. **Section 1 (`AB-nn`, "apply now") needs no owner answer.** It makes the docs agree with answers already recorded in `features/DECISIONS-ANSWERED.md` (batches 11 to 18) or fixes text defects. Do it first. Do not change text that a batch already answered.
2. **Sections 2 to 6 wait for the owner**, ordered per file. If the owner says "take your picks" (as in batches 15, 17, 18), apply the **Recommended** option of each `R3B-*` item. Mark each edit with its decision id (`R3B-S2` and so on).
3. **Column names** use `<verb>_by_id` (`db/ACTOR-COLUMN-RENAME.md`): `uploaded_by_id`, `created_by_id`, `revoked_by_id`, `updated_by_id`. Polymorphic actors keep `_type` plus `_id`. API and payload names keep Linear-style names. Run `python3 docs/db/check_actor_names.py` after each phase; it must print `old-name hits: 0`.
4. **All features off by default.** Every new flag, setting, policy or tool defaults to off or false. The two new defaults proposed here (`files.scan` coupling, rule flag for restricted issues) are default off.
5. **Unverified claims stay marked UNVERIFIED** (Postgres, Neon, Lambda, S3, KMS, Linear, Jira, ClamAV cost, GDPR timing). New numbers here (30-day non-current version expiry, 35-day backup retention, 2 s debounce, 80% threshold, parser caps) are **proposals**; write them as proposals.
6. **Unit ids are numeric.** Splits of mixed units: the original keeps the first-release half; the other half takes the next free numeric id (F05-U31, F17-U46, F21-U37 and following; batch 18 deviation). No letter suffixes.
7. No em dashes in new text. No "earlier version said" phrases in normative text (history goes to the decision log).
8. **Coordinate with triage-a.** Triage-a owns the data-model lock-order decision and the data-model docs (01, 02, 06, F06). Items marked "(triage-a)" below are one-line cross-references; do not both edit the same line. The F17, F05, F21 text follows triage-a's answer on lock order; the baseline already decided is F04 l.2157 and conventions l.130 (team counter first, `NextSyncID` last).

## Order of application

| Phase | What | Items |
|---|---|---|
| 0 | Mechanical, independent | AB-01 to AB-09, AB-11, AB-13, AB-15 |
| 1 | Mechanical, depends on one batch answer already recorded | AB-10 (D-F21-15), AB-14 (batch 13, D1), AB-12 (structure; last of phase 0 to 1 because it touches every doc) |
| 2 | Leak decisions | R3B-S1, S2, S4, S5 |
| 3 | S1 slice | R3B-S3 |
| 4 | Lock decisions | R3B-L1, L2 (after triage-a's lock-order answer) |
| 5 | Scope tags and splits | R3B-C1, C2, C3 |
| 6 | Retention and F30 | R3B-R1, A1, A2 |
| 7 | Smaller items | R3B-I1, O1, O2, O3 |
| 8 | Regenerate and verify | AB-16 |

---

## 1. Apply now (mechanical)

### AB-01 S1 status, shape and honesty (S-B3, S-M5, S-M7, S-M9)
`features/S1-issue-security-levels.md`:
1. l.1: remove process metadata from the H1 ("reviewed by interview Nov 17"); H1 = `S1 Issue security levels`.
2. l.3: "Status: draft, under review (round 3)"; replace the `data-model/01..06` shorthand by links to `data-model/01-identity-access.md`, `02-issues-core.md` s3.28, `06-...`; replace the unresolvable list by real paths.
3. l.9, 10 (section 2 table shapes): replace the table descriptions by "schema: `data-model/02-issues-core.md` section 3.28 (authoritative); fields named here are indicative" and fix the two known differences (`security_level_owners`, typed member columns) or delete the field lists.
4. l.16: split the 250-word sentence into a list (one bullet per surface, no new rules); l.16 webhook clause: "delivered per F19 (`include_restricted` per hook, closure rule R2-S2); no restated semantics here".
5. l.27, 33: label the absolute words ("no post-filtering", "nothing leaks", "the guarantee") as goals and point to the exceptions (probe audit, per-hook opt-in); no wording change to decided behaviour.
6. l.33: the load test "20% restricted issues at 1M issues": add "pass criterion: **proposal** p95 of a restricted-heavy list within 20% of the unrestricted list; UNVERIFIED, measure first (S8 re-run list)".
7. l.35, 36 (section 9, decisions recorded): "separate hidden counts on dashboards" becomes "hidden-count figure not launched (R2-S11); setting reserved, default false".
8. Add short sections: **Non-goals** (no per-issue ACL, no per-field security, no row-level sharing outside levels), **Alternatives considered** (levels vs a restricted flag vs a private team; one paragraph each from Stage 8 of the review; mark "no named customer need for the smaller options yet"), **Risks and mitigations** (leak matrix, cascade window, override abuse, cost; one row each, linking the `R3B-S*` decisions once answered).
Do not add rules. Content for new rules waits for R3B-S1 to S3.

### AB-02 Hidden-count residue after R2-S11 (S-B1 residual; NB1, NB2)
- `data-model/02-issues-core.md` l.1254 and l.1314 (triage-a file; one-line change, list it in the triage-a hand-off): `security.show_hidden_counts` **default false** ("reserved, not launched, R2-S11", as 03 l.842). l.996 (hidden-count query): prefix "Not launched (R2-S11); kept as a design note".
- `features/F14-customers.md` l.1191 (`hidden_count` schema description) and l.1531: "returned only when `security.show_hidden_counts` is true; not launched (R2-S11), the field is absent from the first-release contract". Contract yaml for F14 (if embedded) drops the field from `required`.
- `features/F22-audit-retention-security-levels.md` l.725 and the semantic test at 11.3 ("`hidden_count` equals ground truth"): "state `off` at launch; the test applies when the figure is reinstated by an owner decision (S1 l.21)".
- `data-model/96-interview-patches.md` l.23, l.29: history; leave untouched (it is a patch log); add nothing.
- Check `catalogs/settings` and `ui/admin-security-levels.md` for the default; set false (grep `show_hidden_counts`).

### AB-03 F17 sync-id order in `apply` (N-M1 part, NB3)
`features/F17-notifications-realtime.md`:
1. l.857: move `platform.NextSyncID(ctx, tx, ws, n)` to **after** the prefs query, inserts, counters and outbox rows, as the last statement before commit, once per chunk (F04 l.2157; conventions l.130). Keep "one `change_log` row per recipient" text unchanged (R3B-L1 may later remove it for private rows).
2. l.1084: keep "last statement" and delete the contradictory "(as measured)" wording unless the spike file states it (check `spikes/S8*`); keep the numbers and add "(UNVERIFIED for notification writers)".
3. F17-U04 acceptance: add "`NextSyncID` is the last statement of the apply transaction (test)".

### AB-04 F17 `tick-snooze` lock shape (N-M1 part)
F17 l.896 to 899 (`tick-snooze`, cross-tenant `UPDATE ... LIMIT 500`): group rows by workspace and process **one workspace per transaction in ascending workspace id order**, each allocating `NextSyncID` last (no transaction allocates from several workspace counters). Add the same sentence to `tick-reminders` if it exists. Mark "if R3B-L1 (a) is taken, private rows take no workspace counter and this note shrinks".

### AB-05 F17 numbering, defaults and residue (N-B3, N-B4, N-M5, N-M12)
`F17`:
1. RULE-42 (l.806) and RULE-43 (l.807) i18n and member-removed rules: renumber to the next free numbers (check the RULE list; `RULE-44` and following if free) and update every reference ("RULE-42 caps" refers to the hybrid-channel rule at l.795 and stays). Do the same for the other duplicated pair at l.796.
2. R-table: define R9 and R10 once (`stream_connections` is one of them; the global snooze index the other); fix l.917 and l.963 references; DoD and U01 say "R1-R10" only after both exist.
3. l.934 stream tick "750 ms": add "container mode only; poll default is `realtime.poll_interval_s` = 5 s"; connection caps (l.797, 963, RULE-42): one statement (6 SSE per user overall; 1 `inbox` + 5 `issue` + 3 `thread` subscriptions inside it).
4. l.1046 legacy key mapping: "read compatibility for one release" gets the release name ("through the first release; removed in the next, tracked as a task") or is deleted.
5. D-F17-1 (l.1259) "$210/mo at 200 users" and every cost figure: "UNVERIFIED, no derivation; S13 and the stream cost spike not run; reviewer arithmetic gives about 10 times this (round 3 N-M5)".
6. Remove self-correction residue: RULE-15 ("not counted? **no**"), RULE-9, 8.4 (l.878), 8.6 code comment ("Redis-free table ... no: DB advisory counter"), l.963 ("table-free approximation using a small UNLOGGED table": say what it is).
7. Define or link: R13, R14, N8 c, N22, `SYS` claim function, `CI` consumer, VAPID, EMF, DLQ, Floci, `AU` (one glossary line each; link to the shared glossary if it exists, else add a "Terms" block at the end of section 1).
8. First-release wording (batch 17 D1, N1 C; not a new decision): l.3 and l.22 say "first release: poll, `/v1/sync`, `/v1/sync/head`; push (SSE container mode, WebSocket) is built behind `features.push=off`, verified in container mode"; DoD l.1275 split into "first release" (poll and sync verified; `stream` Lambda in container mode only; no socket opens by default) and "push addendum" (hybrid verified, p95 < 1 s). Keep U12 counted (owner kept it).

### AB-06 F17 tombstones and `Hydrated` (N-M3 part)
`F17` l.664 (tombstone `reason` enum): remove `out_of_scope` (D-F17-7 already decides "suppress"); l.66 and l.1071: either add `Hidden` to `Hydrated` or reword to "provider returns the id in a separate existence-check result"; state the bootstrap cursor is HMAC-signed and **bound to (user, workspace, `authz_version`)** and a mismatch answers `410 sync_expired`. Contract test line in F17-U22.

### AB-07 Shared egress client and parser limits (N-M9, X-B2)
Reuse F19 RULE-1 (SSRF allow-list of global unicast addresses, proxy variables ignored, header deny list):
- `F17` section 4 push-subscription schema and test plan l.1225: the push `endpoint` is validated at registration **and at send** with the F19 egress client (dial-time IP pinning, no redirects, https only, default allow-list of known push services); delete the one-line "allow-list configurable" test note in favour of the rule and tests (rebinding, redirect, IPv6, metadata address).
- `F21` RULE-16 and 8.5.3: "all adapter and attachment fetches use the shared egress client (dial-time IP pin, per-adapter host allow-list, redirect re-validation, blocked ranges); Jira Cloud `base_url` validated against the Atlassian tenant allow-list"; define `import.allow_private_hosts` (l.1306): **instance admin only, on-prem only, never the metadata range 169.254.169.254, default off**.
- `F21` 8.5.5 and 8.10: parser-limits RULE (all caps are **proposals**, UNVERIFIED): DTD and external entities off for XML; zip entry count, uncompressed size and ratio budgets, no symlinks, zip-slip reject; per-cell, per-row, column-count and unterminated-quote limits; ADF nesting depth cap; `md2doc` worker with timeout, memory and recursion caps; **scan first, parse after** (state the order, l.1026).
- Test lines in F17 and F21 test plans for each.

### AB-08 F17 reveal-once for the browser storage key (N-M9, D-01 and R2-S1)
`F17` `POST /v1/sync/storage-key` (and the rotate endpoint): add `x-reveal-once: true` and `x-mints-secret: true` (F28-U02 lint, R2-S1); replay of the idempotency key answers `409 replay_unavailable` (batch 15 D-01); state "the key is not stored by the idempotency layer". Add the test to F17-U43.

### AB-09 F05 single write path for rich text (E-M1)
`F05` RULE-1 and 8.3: "Every path that writes a rich text field (content PUT, restore, PATCH `resolution_notes`, create, mark-duplicate, bulk writers, import and sync sinks) calls `issuecontent.ApplyTx(tx, ...)`, which runs Normalize, mentions replace, file-ref replace, version append and anchor reconcile. A caller that does not is a defect." Contract test per caller in F05-U24; F05-U26, U27, U28 and F04 PATCH unit reference it. (R3B-L2's coalescing and lock-mode parts wait for the owner; this item only fixes the choke point.) Relations, subscribers, duplicate: state "F04 owns the endpoint tables; F05-U11 implements" until R3B-C2 moves the owner.

### AB-10 F21 fold section 17 into the rules (X-B1, D-F21-15 binding)
`F21`:
1. RULE-1 (l.996), RULE-5 (l.1000), RULE-14 (l.1009): rewrite so `bypass_gates` needs path `private_fast`, `confirm_bypass`, `import.bypass_gates` **and** a valid grant; delete "supersedes" sentence in section 17 once folded.
2. YAML l.349 to 351 (`runImport` summary and `x-permission-extra`), l.145, 149, 179, 213, 958, 964, 1475, 1574, 1620, 1630, 1639: replace `bypass_requires_private` by `bypass_requires_grant` (422) and `forbidden` (403, atom missing); add `bypass_requires_grant` to the field-code list; "decided / open" in l.1643 separated into two lists ("decided: D-F21-15; open: DB-load budget, second write path, `external_refs` split").
3. Section 3.1 table list gains `import_bypass_grants`; add the three endpoints (`POST/GET/DELETE /v1/import-bypass-grants`), events (`import_bypass_grant.issued|revoked|expired`, `gate.bypass_recorded`) and atom `import.bypass_grant.manage` to the contract, event and permission sections; tests per section 17 to the test plan.
4. l.1639 precedence line: "section 17 wins" (delete "this doc's RULE-5/14 win").
5. The unit for these items is **F21-U37**, proposed in R3B-I1 (create the row, status "proposal"; dependency edges as the parser allows).

### AB-11 Stale and contradictory text (X-B3, X-M8, A-M8, N-M12 part, NB4)
- **F21:** status line l.3: "draft, open items listed in section 16" (not "ready to build"); l.1603 "Each default is already used above": delete; RULE-57 and RULE-56 order and the DoD "RULE-1..56" count; `RunChunk` signature (l.93 vs 1136): pick the checkpointed form; `unlink_removes_label` vs `remove_migrated_label` vs `remove_label` (l.552, 554, 623, 1043): one name; `owner_side` enum (l.849, 932, 1481) one set; "wizard steps 1-6" (l.23) to seven; table pipes inside code spans escaped (l.161, 931 to 940, 1247, 1315); R-F21 row order (l.169 to 180); l.5 and l.1013, 1035: replace local filenames and **customer-specific names ("HBG", "Example Org", "ANCH-1000" as the reviewers quote them; re-grep)** by neutral terms ("a large customer workspace export"), move the local-scripts provenance to `review/` or the decision log; `Problem.code` closed enum (l.695) to open string (conventions l.58).
- **F30:** D-F30-9 before D-F30-10 (l.475, 476); status lines l.3 and l.422 merged; "Archived" (user archive) vs "archived to cold storage" (cold tier): one term per concept ("archive" = user archive via `archived_at`; "cold" or "tiered" = storage tier) and a one-paragraph glossary; D-F30-6 text: "plan gate Plus and above, owner confirmation pending" (one sentence); mark every performance number "measured" or "target, UNVERIFIED (S12)" (l.412 800 ms, l.336 810 s, l.399 "2 ms per issue", l.343 "(indexed)", l.403 planner claim, l.474 "GDPR allows one month").
- **F05:** DoD l.1248 "All 25 units" to the real count (30 rows today) and "RULE-1..84" to the existing RULE ids (gaps at 9, 24 to 29, 43 to 49, 66 to 69); U-row order (U28, U29, U30); the orphan "Amendment (Nov 19)" H3 placed after section 15 moved into section 8 or the decision log; bold pseudo-headings to headings; `docs/` links for file references; l.1109 and D-F05-5 (`C`, `Mod+Shift+Enter`) contradiction: D-F05-5 wins; `expected_etag` vs `expected_version` wording (l.129, 289, 910); RULE-82 (l.997): code `issue_archived` returned as `409 issue_archived` like F30 (F30 l.320), not `409 conflict` with a code (NB4); stray space in YAML l.835.
- **F17:** metadata block (l.3 to 10) as a list; "Nov 19, binding" tags move to the decision log; D-F17-9 and l.1076 duplicates merged; U-number gaps (U26 to U30 unexplained) explained in one sentence ("reserved") or removed.

### AB-12 Standard sections for the five docs (N-B5, E-B3, X-B3, A-B4, S-B3)
For each of F05, F17, F21, F30 add (as F04, F19, F28 got in batch 15): **Problem statement**, **Goals** and **Non-goals** (the "Out of scope" lists become non-goals; add "not in v1" table where useful), **Alternatives considered** (collect the rejection reasoning already in the D-F05/F17/F21/F30 rows, plus the reviewers' unevaluated alternatives as rows marked "not evaluated"), **Risks and mitigations** (one table, columns: risk, impact, mitigation, owner decision id, built-in test). Do not invent rejection reasons; where none exists write "rejected without a recorded reason" or leave "open". S1: see AB-01. This item is structure only; new decisions arrive through section 2 to 7.

### AB-13 F21 number reservation (X-M3)
`F21` RULE-18 (l.1013) and 8.x l.198: state that the team counter row is **locked from the reservation to commit** and is reserved as late as the chunk allows (after the chunk is validated and gated; F04 R2-O2 and RULE-1); numbers may have gaps (skipped and bisected items, rollback; never returned) and gaps are accepted; a job pre-reserves **one block per (job, team) in its own short transaction** when the chunk's work is long (state as the preferred form; cross-reference F04 RULE-1 and 8.2); the lock order for a chunk is team counter first, `NextSyncID` last (cross-reference triage-a). Rollback's "edited" test: say it compares `issues.version` (scalar edits) **and** `issues.content_version` (R2-O1), and that "updated" rows are restored from `before` only when neither changed.

### AB-14 F30 cross-doc alignment (A-M4, X-M6)
- **F30 amends 02** (new subsection "Amendments to data-model/02 and 06"): list `storage_tier`, `archive_manifest_id`, `archive_offset`, `archive_length`, `tiered_at`, `archive_exempt_until`, `issues_archive_ptr`, the hot-only candidate index, the trigger `issues_archive_guard` and flag `app.archive_restore` (all in `data-model/06` 31.5) and the LIVE partial indexes that must gain `storage_tier = 'hot'` (02 owns them; triage-a; list as an open amendment, not an edit).
- **API shape:** `include_archived` (l.113, 298): keep the flag, document the conflict with conventions l.19 (user archive); pagination of `listArchiveRuns`, `listArchiveManifests`, `/by-external-id` to `first/after/nodes/page_info`; `Problem` by `$ref` to the conventions schema (title, `retry_after_s` replaced by `message`, `request_id`, `extensions`); add `x-rate-limit-cost` and error responses; the fragment at l.300 starts mid-`paths:` and is made valid (a header comment or a full `paths:` block). 402 vs 422 for the plan gate: leave open until conventions X5 (402 `entitlement_required`) is answered; note the dependency in section 1.5.
- **F26 enum:** `SyncTombstone.reason=tiered` is an F26 enum change (entry criterion l.38): list as a pending amendment; conventions l.106 packet has no `reason` field (`removes[]` only): state the F30 tombstone as `removes[]` with `reason` an F26 extension, or as a removal with no reason (pick the first; document).
- **F21:** RULE-21, 24, 48, 55 gain one line each: "archived (cold) issues: workspace export includes stubs and frames per F30 RULE-16 (`export.include_archived` default true); import re-runs and sync writes to a stub are item errors `issue_archived` (409); rollback of a stubbed item is blocked with `blocked_archived`". Mark "when F30 is scheduled".

### AB-15 F30 clear-step binding text (A-B2)
`F30` section 8 (l.391 to 397) and RULE-4, 5, 7, 10, F30-U04: the clear transaction (1) takes the issue row `FOR UPDATE`, (2) deletes **only** the child ids listed in the frame manifest, (3) compares per-table child counts and `max(updated_at)` against the manifest and **skips the issue on any mismatch** (a child added between snapshot and clear), (4) does not rely on `issues.version` (child inserts do not bump it; `version` and `content_version` are separate since R2-O1); verification covers every frame for objects up to 64 MB and a sampled readback plus a streaming SHA-256 for larger ones **or** objects are capped at 64 MB (pick the cap; proposal); frames are versioned (`{"v":1}` plus a registered upcaster list: dropped columns, renamed enums, deleted statuses, labels, custom fields, deleted users), with a per-frame size cap that spills to an overflow object; F30-U04 test list adds "comment added between snapshot and clear is not deleted". Also state the frame-orphan reclaim and that skipped frames stay in a live object (RULE-5 residue). No decision: these are the reviewers' recommended option and no trade-off exists.

### AB-16 Regenerate and verify (last)
1. `python3 docs/tools/work-units/build.py` (units, session-days, critical path, slice violations); expected: unit counts change only by the proposed units (F21-U37 first release, F21-U38 to U40 after first release, optionally F05-U31, U32) once decisions land; **0 problems, 0 file-ownership conflicts, 0 slice violations**.
2. `python3 docs/db/check_actor_names.py`: `old-name hits: 0`.
3. grep gates: no new em dashes; `show_hidden_counts` defaults (`false` everywhere except history files); `NextSyncID` appears as the last statement in F17 8.2; no `out_of_scope` in the F17 tombstone enum; RULE numbers unique in F17; no customer-specific name in F21.
4. `docs/README-docs-index.md` and `19-build-order.md` regenerate; add a **batch 19** row to `DECISIONS-ANSWERED.md` with the owner's answers (template at the end of this file).

---

## 2. Leak decisions (phase 2), ordered per file

### R3B-S1 (one leak rule and the leak matrix)
1. **S1**: new section 3a "Leak matrix" (about 30 rows, enforcement point, test id); section 3 quotes the one rule; the l.16 list becomes the first column. Replace the l.33 test line by "each row has a passing test".
2. **F05**: RULE-62 (l.988) and the relations list endpoint (l.531, 866): omit restricted far ends for everyone below the level, drop `other.restricted`; RULE-5 (l.948): remove the "cannot see this issue" chip and `mention_cannot_see` confirmation; mentions of users who cannot see the issue are allowed and the server silently does not notify; mention and issue-link labels resolved per viewer at read time (no cached label in the rendered response; the stored JSON holds ids); external comments may reference only customer-visible targets (rewrite to plain text on write; `richtext_bad_issue_link` for the writer's own visibility remains); `sample_user_ids` removed for customers and guests; the assignee display rule applies to `Comment.author`, `resolved_by_id` and every `ActorRef`; auto-subscribe (l.1071, RULE-65) only users passing `CanReadOne`; `added_mention_user_ids` (l.920) filtered by the audience of the event (F19 closure rule). F05-U13 and U24 acceptance.
3. **F30**: section 5 and RULE-9 and RULE-16 follow R3B-A1 (levelled issues are not tiered; nothing to filter). If the owner picks R3B-A1 (b) or (c), keep the S1 conformance section of A-M3 instead (restricted-key rule 404 everywhere, `forbidden` state removed from section 9 l.412, predicate before fetch, cache headers).
4. **F14, F22, 02**: AB-02 only.
5. **F21**: RULE-48 and the report rules follow R3B-S5.

### R3B-S2 (atomic narrowing; no titles in notifications)
1. **S1** section 3, change-level paragraph: "in the same transaction: delete `issue_shares`, remove subscribers who lose access, write sync tombstones, write the pending-restriction marker; cascade above the F04 cap hides children from everyone except override holders until the job finishes (D-08); queued notifications and webhook deliveries re-check at send".
2. **F17**: schema l.545 `payload` without `key`/`title` (`issue_id`, `actor_id` only); inbox list, bell, counts, sync provider join the live issue under the viewer's predicate; redacted row shape defined; `GET /v1/notifications?q=` searches the live visible title; RULE-8 text: retraction is a backstop for deleted issues; l.741 rewritten; payload size note ("<= 2 KB" becomes "about 0.5 KB, UNVERIFIED"); unit acceptance F17-U04, U05, U06, U07, U15, U22.
3. **F04** narrowing unit (D-08 owner): the marker (triage-b to F04 editor; cross-reference only here).
4. **F05**: subscriber removal wired to level change (RULE-16 path); `rich_text_file_refs.visibility` recompute on level change.
5. S1 "Limits" row: a sent email or push cannot be recalled.

### R3B-S4 (wake-only frames)
**F17** in this order: (1) section 4.1 stream and poll frame schema (wake-only; per-entity only on `inbox`, `issue`, `thread` authorised channels); (2) l.62 to 64 `Coarse` doc comment ("a provider that cannot evaluate drops the row; contract test"), l.100 R5 and l.963 `Filter.Allows` consistent; (3) every named channel authorised at subscribe and on every poll (`CanReadOne` for `issue`, `thread`, `queue`, `job`); unauthorised answers like unknown; (4) `GET /v1/sync/head` and `X-Last-Sync-Id` not served to customers and guests; (5) SSE auth for the push addendum: Bearer via fetch-streaming, close on `auth.session_revoked` (replace the cookie sentence l.923; deviation table row if a ticket is needed later); (6) DoD and F17-U12, U13, U14, U22 acceptance; (7) leak tests (S1, customer, guest, team change) re-pointed to the wake-only contract.

### R3B-S5 (exports, import reports, machine egress)
1. **F21** RULE-47, 48, 54, 55 and l.984: scheduled and emailed exports exclude restricted rows always; view export header and job result show `restricted_rows_excluded` to the exporter (already a column); `workspace` export labelled partial and needs `security.level.override`; per-entity predicate table for RULE-55; reports and `mapping.csv` readable by override holders only for restricted rows; `rollback-preview.blocked_sample` shows counts for non-holders.
2. **S1** section 3: machine egress default deny (rules and macros need the per-rule flag, Slack/Teams suppressed, embeddings and AI retrieval exclude restricted issues in the first release); the excluded-count-to-exporter exception stated once.
3. **F18** (rules doc, not read here): one line for the per-rule flag (default false); owner of that edit is the F18 writer (UNVERIFIED).
4. **F23** scheduled dashboards: same as scheduled exports.

## 3. S1 slice (phase 3)
**R3B-S3**: S1 section 2 (single assignment rule `security.level.assign`, delegable atom; default always applies; per-issue override audit; no self-add; lockout preflight; level lifecycle), section 5 (atom defaults), section 6 (events: drop or tag `security.access_denied_probe`), new "Launch slice" table (core vs after first release). F22 units tagged (dynamic arms, project and issue-type default scope, per-level team applicability, channel binding, probe event, preview). F04: default-rule skip becomes "apply always"; the F04 rule text at the default-level step. Customer arm: tag after first release; F04 l.215 `security_level_id` shown to customer dynamic reporters and F19 l.994 omission reconciled (omit; the arm is not launched).

## 4. Lock decisions (phase 4; wait for triage-a)
- **R3B-L1** (a): F17 R-table (`notifications.inbox_seq`, partial index), 8.2 `apply` (no `NextSyncID` for private rows), 8.6 `tick-snooze`, 8.7 sync (user cursor, `since` an opaque token in `/v1/sync` and poll responses), RULE-33; F17-U04, U07, U11, U13, U14, U15 acceptance; one acceptance line to the F26 sync-client unit (owner decides wording). If (b): AB-03 and AB-04 are the whole change plus two gate lines (32 concurrent creators, 200 tx/s with notification writers) in section 11.
- **R3B-L2** (a): F05 7 (coalescing per `(actor, field)`, debounce 2 s with 10 s max-wait, cost 1), 8.3 (lock mode `FOR NO KEY UPDATE`, one counters rule, `Normalize` before the transaction), RULE-1 and RULE-7, PUT idempotency (equal etag returns 200); F05-U01, U04, U07, U26, U27.

## 5. Scope tags (phase 5)
- **R3B-C1**: F17 section 1 and 10: a `slice` column (`a`, `b`, `c`, `after`) on the unit table; DoD split by slice; F26-U48 to U51 tagged `c` or after first release if the owner confirms.
- **R3B-C2**: F05 unit table slice column; F05-U11 owner "F04"; new half-units F05-U31, U32 (translate and canned hooks, inline comments UI) with after-first-release tags; DoD per slice.
- **R3B-C3**: F21 slice column; new units F21-U38 (Jira XML adapter, half of U12), F21-U39 (GitHub adapter, half of U13), F21-U40 (compat CSVs, half of U21), all after first release; DoD l.1632 matches; U32 stays the two-way gate.

## 6. Retention and F30 (phase 6; F30 is not counted)
- **R3B-R1**: F30 3.2 and 3.1 (per-issue data key; key-cache eviction on tombstone), RULE-10, 13 (`blocked_legal_hold` defined), D-F30-8, 1.5 entry criteria (version expiry, backup retention, replay drill), F30-U03, U04, U09, U13; F17 RULE-30, 33 and D-F17-5 (one retention table; 60 d for notifications; `change_log` scope scrub on erasure in the partition-drop job); F21 RULE-31 (report zips 30 days); F22 note l.3 updated; `data-model/06` rows (triage-a).
- **R3B-A1**: F30 1.5 gains the measurement gate (bytes per table on a 100k seed, 80% threshold proposal) and the phase order; section 2 "Alternatives considered" table; RULE-2 or section 3: "issues with `security_level_id` are not tiered"; U16 to U18 tagged phase 2.
- **R3B-A2**: F30 RULE-9, 19: auto-unarchive for inbound customer or system writes; maintenance allowlist for `issues_archive_guard`; tier eligibility "whole subtree closed"; section 1.5 non-admin unarchive answered.

## 7. Smaller items (phase 7)
- **R3B-I1**: F21 R-F21-12 (l.179), RULE-10, 8.7 (l.1333), section 17 (revalidation in the chunk, separation of duties, `--local` check); F21-U02, U08, U09, U15; new F21-U37.
- **R3B-O1**: F05 files and attachments (presign, complete, attach), RULE-30 to 36, security tests; F05-U05, U06.
- **R3B-O2**: F05 RULE-4, 14, 19, D-F05-8; F05-U04, U18 anchor half tagged.
- **R3B-O3**: F05 RULE-35 to 36, D-F05-9; `files.scan.enabled` rule; F25 plan matrix row; F16 inbound attachments (F16 not read; UNVERIFIED).

---

## Template for the batch 19 row (after the owner answers)

| ID | Answer | Applied in |
|---|---|---|
| R3B-S1 | (a) one leak rule and leak matrix | S1, F05, F14, F22, 02, F30 |
| R3B-S2 | (a) atomic narrowing, ids not titles | S1, F17, F04, F05 |
| R3B-S3 | (a) core slice | S1, F22, F04 |
| R3B-S4 | (a) wake-only frames | F17, F26 |
| R3B-S5 | (a) deny by default for machine egress and scheduled exports | F21, S1, F18, F23 |
| R3B-L1 | (a) per-user inbox cursor | F17, F26 |
| R3B-L2 | (a) coalesce autosave, one lock mode, `ApplyTx` | F05 |
| R3B-C1..C3 | (a) slice tags | F17, F05, F21 |
| R3B-R1 | (a) per-issue key, bounded copies, hot-log scrub | F30, F17, F21, F22, 06 |
| R3B-A1, A2 | (a) | F30 |
| R3B-I1, O1..O3 | (a) | F21, F05 |
