# Apply plan: Goldfish round 2 review of the UI design set

Date: 2026-11-22. For the writer who edits the originals. Verdicts and evidence: `RESOLUTION.md` (row ids such as C6.a are used below). Owner questions: `DECISIONS-NEEDED.md` (D1 to D8).

Rules.
- One rule for the whole pass: each decision is stated once; every other mention is a link or is deleted. Delete the old copy. Do not create an appendix and do not move superseded text elsewhere.
- Locate by heading, rule id and the quoted text. Line numbers are the current ones (2026-11-22) and shift after the first edit in a file; apply the edits of one file from the bottom up, or re-grep.
- Files that record owner answers (`features/DECISIONS-ANSWERED.md`, `review/ui-design/*`) get pointer and wording fixes only. Never change an answer.
- `13-ui-pages-inventory.md` is generated. Edit `docs/tools/pages-inventory/build.py` and rerun it.
- Do not rewrite the `review/ui-design/...` paths (RESOLUTION C7.a1, rejected); they are valid from `docs/`.

Tags: **[now]** = mechanical, apply immediately (C6 to C9 and the small items next to them). **[D1]** to **[D8]** = wait for that owner decision (part B).

## Part A. Apply now (no owner decision)

Order of files: 1 `build.py`; 2 `08-keyboard-shortcuts.md`; 3 `design-system.md`; 4 `features/F26`; 5 ADRs; 6 `ui/*.md`; 7 decision records; 8 scaffold files. Within a file, bottom up.

### A1. `docs/tools/pages-inventory/build.py`, then regenerate `13-ui-pages-inventory.md` [now] (C11)

- `build.py:63` (the "Each page spec in `ui/` should cover ..." sentence): replace the 13-item list with the five items of `ui/README-ui-set.md` section 4 (layout, states, actions, data access, shortcuts) and say pages outside the first-release slice need only layout and actions. This also fixes "claims route alignment" at inventory line 7 once C11.c is done.
- `build.py:89`: do not append ` (customer shell)` to the route (inventory lines 88-90, 106); the Area column already says "Customer shell".
- `build.py:43` (`EXTRA` TV row): split `/tv/<token>, /dashboards/tv` into two rows (inventory line 116).
- `EXTRA` additions (C11.b): Strict data rules (`ui/admin-workspace.md` 6a), Local data on devices (`ui/admin-data.md` 3a), Preferences > Sessions/devices (F26-U50), Organisations > Sharing (`ui/admin-access.md`), `/admin/teams/:id/reviews` and `/projects/:id/settings/reviews` (`ui/reviews.md` section 8). The Archive page (F30) is added only after D1 [D1].
- Rerun `python3 docs/tools/pages-inventory/build.py` and diff the result.

### A2. `docs/08-keyboard-shortcuts.md` [now] (C6.c, C6.d, N.1, N.2)

- 313, 314, 331, 332, 333, 334, 335, 338: replace `Mod+;` with `Mod+Shift+Space` in "Replaced by ..." and "`Mod+;` leader letters". Check each letter against the table at 105-109: 332 says `M` (macros, correct), 333 says `K` (insert KB article, correct), 338 says `I` (internal/external, correct), 313 `T` (translate preview, correct), 331 `H` is a Document-editor letter and may not apply to a macOS "Hide Others" replacement (not verified; pick a letter from the 105-109 table).
- 362: `Mod+;` leader in editors -> `Mod+Shift+Space` leader in editors.
- 142: make the cell read: `1`, `2`, `3` triage only; `H` snooze in inbox and triage (line 82 and `ui/inbox.md:22` bind `H` to snooze).
- 292: one rule, K1: replacements are bound on every platform, no per-platform array for these rows; delete "the Linear key stays on macOS and, where the page can still intercept it, on the others", and keep "per-platform arrays are needed only for `Mod`".
- 57, 58, 59, 61, 63, 64: the legend column says `V` (verified in Linear's docs) for `Shift+M`, `Shift+U`, `Shift+O`, `Shift+F`, `Shift+A`, `Shift+Q`, which K2 lists as Draqen replacements; set them to `Draqen` as line 56 does.
- 109 and 267: add a blank line before the line after each table.

### A3. `docs/design-system.md` [now] (C6.c, C6.f, C6.l, C7.b, C7.d, C8, C10.c, C17)

- `Mod+;` leftovers: 805 `LinkPopover` (`Mod+K`) -> command menu is `Mod+K`; link is `Mod+Shift+Space` then `L`; 807 `Mod+B/I/K/Shift+S/Enter(checklist)` -> `Mod+B`, `Mod+I`, `Mod+Enter` (submit), checklist `Mod+Shift+Space` then `X`; strikethrough from the toolbar only.
- Text token unit (C6.f): 7, 241, 266, 344-345, 1119 say `rem`; 78 (N3 b) is the owner answer: tokens in `em` anchored on `.dq-root`, scale 0.875 / 1 / 1.125. Rewrite 7, 241, 266, 1119 to point to 1.5 and delete the competing rule; in the CSS example 344-345 use `em` values; keep D-ds-23 ("text follows the user's text scale").
- 1293 (D-ds-24) and any other "2.2" pointer to the corrected palette: write 2.1 (chart palette: 2.4).
- 890: split the spliced sentence at "(size in the 7.5 lazy chunk map ... whole)" and "rather than a chart framework (...)"; keep both facts.
- History (C8.a): 213 delete "Revised twice on Nov 20: first ... then ... owner: '...'"; 1200 delete "(was 55)", "(was 24)", "(was 17)", "(was 24)" in the budget table; 1229 delete the "Spike patch (Nov 19)" paragraph or reduce it to a source pointer to `spikes/reports/S5-report.md`. Other dated tags: lines 135, 383, 432, 809, 1197, 1273, 1277, 1280, 1293 contain "Nov 19/20" or "Spike patch"; keep the ones inside decision-log rows (D-ds-*), delete the ones in normative text.
- Checklist scope (C10.c): 1024 (6.7 "applies to every feature") and 1234 (8 "every feature must pass before merge") -> "applies to kit components (README-ui-set section 4, N21); pages follow the kit"; keep the WCAG items.
- Budgets (C17.b, C17.c): make 7.5 (1196-1229) the only budget table. Delete the "Budget" row in each component section (564, 621, 635, 667, 682, 698, 713, 748 and the other components) or replace it with "see 7.5". Resolve the two chunk disagreements before deleting: `diff` (9.4 KB budget 15 at 1224 vs 3.4 KB budget 6 at 1229; keep the measured SL3 value at 1224) and `graph` (11 KB at 1222 vs 8 KB UNMEASURED at 788; keep "UNMEASURED" and one number). Which per-component numbers `.size-limit.json` holds: not checked.
- Blank line after the table, before: 189, 203, 238, 252, 263, 283, 296, 311, 329, 383, 412, 599, 622, 874, 1069, 1207, 1229.
- Code and CSS snippets (C10.a): 56-69, 448-455, 530-540, 954-964 (not re-read in full): keep rules and contracts, delete the code blocks that only illustrate. Check each is not the only statement of a rule before deleting.

### A4. `docs/features/F26-ui-shell-sync-engine.md` [now] (C6, C7, C8, C10.a)

Client ids (C6.a):
- 159 R-F26-2: replace the text with "`client_id` idempotency token on create (D-07); the server generates `id`; `expected_version` on every PATCH; response entity + `last_sync_id`."
- 464 RULE-28: replace the last sentence "Creates use client UUIDv7 ids." with "Issue creates send `client_id` (8.4a)."
- 605 adapter example: remove `clientId: true` for `Issue`; creates send `client_id`.
- 1213 D-F26-6: change the recommended default to "(b) server ids + `client_id` token and id map (D-07, 8.4a, U52)" and rewrite the impact cell.
- Also `docs/ui/issue-create.md:71` (see A6).

Inline engine (C6.b): 461 delete the superseded first sentence of RULE-27 and keep the N10 c sentences; 770 delete `inline.js` from the tree; 1010 "restart then inline fallback, then server-only mode with banner" -> "restart, then server-only mode with banner"; 1046 delete "(inline engine)"; 1161 "falls back to inline when not" -> "goes to server-only mode when not"; 1188 delete `inline_fallback_total` and `inline_fallback` if present in 12; 1197 delete `sync.worker = 'auto'|'inline'`; 1214 rewrite D-F26-7 as five cells: "Worker vs main thread | (a) worker, inline up to 5 000 rows; (b) always worker | (b) (N10 c, Nov 20) | server-only mode on worker failure". Keep 1129 (post-launch ladder) and README-ui-set row 11.

D-F26-5 (C6.p): 1212 -> default per N5 b: block sign-out and membership removal behind the "N unsynced changes" prompt.

Other single-owner items:
- 21: `review/ui-design/DECISIONS-ANSWERED.md` -> `features/DECISIONS-ANSWERED.md` (C7.a2).
- 935: "(values open, `review/ui-design/DECISIONS-NEEDED.md` N3)" -> "(0.875 / 1 / 1.125, N3 b, design-system 1.5)".
- 999: "targets 40 px" -> "44 px hit area on coarse pointers (design-system 2.8, N7)".
- 1070 (U05): "design-system 2.2" -> "2.1" (and 2.4 for the chart palette).
- 1072 (U07): "link is `Mod+Shift+Space` then `K`" -> "`L`" (`K` inserts a KB article in the composer, 08:105-109).
- 810: delete the second `storage` row (keep 804, N12 b) (C6.h).
- 1115: replace "the launch table has 43 units" with "the launch table is counted by `tools/work-units/build.py`" (C6.k). Do the same for `docs/review/ui-design/DECISIONS-NEEDED.md:3` and `HANDOFF.md:40` (A7).
- 1200: "DB schema bumps are safe to ship (wipe-and-rebootstrap fallback)" -> "additive schema changes migrate in place; breaking changes wipe and re-bootstrap with client jitter (U13, N18 c)".
- 1220: "(4 s visible)" -> "(5 s visible)".
- Tests and DoD (C6.i): 1150 (test 4), 1152 (test 6), 1158 (test 12), 1226, 1229: add "(post-first-release, 10.1)" to the push, SSE and PWA clauses, or move those clauses to 10.1; DoD 1226 "delta (SSE + poll)" -> "delta (poll)"; 1229 "PWA/push only in standalone" -> "PWA and push: post-first-release".
- History (C8.a): lines 162, 418, 461, 559, 560, 564, 573, 614, 618, 639, 729, 736, 741, 1032, 1047, 1066, 1075, 1101, 1125, 1174, 1178, 1209, 1210, 1214, 1216 contain "Spike patch" or "Nov 19/20" tags. Keep dated owner answers in the decision table (1209-1216); delete "Spike patch (Nov 19)" tags and "was N" notes in normative text (for example 738 "was 250 MB", "was 40 MB").
- Headings (C7.e): move the "8.2.5" paragraph (614) into 8.2 (before the 8.3 heading at 575) or renumber it 8.3.x; number the trailing H2 at 1238 as section 16.
- Blank line before: 740, 863, 1032, 1042 (C7.b).
- Code and file trees (C10.a): 494-546 (Go package listing, `BuildNavigation` pseudocode, upsert SQL) and 746-792 (file tree): delete after checking that each unit row in section 10 names its own files (they do: the unit table has a Files column).

### A5. ADRs [now]

- `adr/012-ui-sync-engine.md`: 16 (item 7) delete the sentence "Cost for 200 users is about +$6.6/mo ... ~$210/mo ..." and keep "Details: F17 RULE-42/43, F26 8.6, F27 6.7" (C12.b); 26 replace "Typical and 90th percentile workspace sizes are still an owner input (D in the TBD list of `ui/README-ui-set.md`)" with "Workspace sizes: `ui/README-ui-set.md` section 2" (C7.a3); 49 delete "`engine.mode=inline` is allowed for <= 5k issues ... and as crash/CSP fallback" (C6.b); keep the S7 measurement sentence about 4x throttling; 98 and 106 delete "Honest reading", "Honest cost" (N.18).
- `adr/008-authorization.md:5` "Requirements (from you)" -> "Requirements"; `adr/010-api-style.md:3` "You asked for ..." -> "Requirement: ..." (C8.b). ADR-008 status line 3: [D8].

### A6. `docs/ui/*.md` [now]

C7.b blank lines (insert one blank line before the quoted line): `README-ui-set.md:23`; `admin-access.md:24`; `admin-data.md:16, 27, 41`; `admin-fields.md:22`; `admin-sla.md:15`; `admin-teams.md:20, 42`; `admin-workspace.md:26, 78`; `admin.md:20`; `customers-support.md:16, 34`; `inbox.md:19`; `issue-detail.md:54`; `issue-list.md:18`; `knowledge-docs.md:17, 30`; `planning.md:20, 31`; `preferences.md:15`; `responsive-pwa.md:15`.

Per file:
- `README-ui-set.md:40`: "all 22 answered" -> "all 23 answered" (C6.k). Front page: [D5]. Launch table: [D4].
- `issue-create.md:71`: "`createIssue` with a client UUIDv7 id (queued, optimistic with pending key)" -> "`createIssue` with `client_id` (queued; optimistic row keyed by `client_id` until ack, F26 8.4a)".
- `issue-list.md:47` and `views-search-home.md:3`: "F12" (query language) -> "F07"; `issue-list.md:6`: remove `/triage` and `/support/queue` from the route list (inventory assigns them to `views-search-home.md` and `customers-support.md`); fix the tab name "Queue" vs "Support queue" if both refer to the same tab (not verified).
- `reviews.md:27`: `/reviews/:prId` -> `/review/:id` (the mock table of record, inventory:18).
- `planning.md:28`: "drag or `Shift+C`" -> "drag or `Enter` / `Shift+Enter` (08 cycle planning)".
- `admin-teams.md:30`, `admin-workspace.md:66`: give the unnumbered `## Realtime ...` heading a section number; add Realtime to the admin-teams tab table (lines 8-19) [wording follows D6].
- `admin.md:8-19` menu groups: add Strict data rules, Realtime, Archive (after D1 [D1]) and Local data on devices; `admin-workspace.md:7` has "Plan and usage" and "Danger zone" without sections: add a one-line pointer or remove from the page list (N.14).
- `shell.md:64`: first person -> "Linear has no in-app fullscreen shortcut (unverified); Draqen uses `G F` ..."; `shell.md:65`: status "reviewed pending shortcut key" -> "reviewed" (the key is chosen, `G F`) (C8.b, comprehension nit).
- `admin-workspace.md:10`: "you said only if Linear does it; as far as I know Linear does not, unverified" -> "Arbitrary UI-string overrides are not offered (decision: offer only what Linear offers; Linear's behaviour unverified)".
- Data access (C9): see A6a.

#### A6a. One shared Data access page [now] (C9)

1. Create `docs/ui/data-access.md`: the contract link (`features/F26-ui-shell-sync-engine.md` section 2.2 rules 1 to 3 and 8.3), the entity-class table (synced, windowed, on demand, mutations, server fallback) once, and the launch rule that comments, documents, KB, customers, rules and dashboards are server-first (F26:576; README-ui-set:10 and :22).
2. In all 23 specs replace the `## Data access (F26 contract)` section with one line: "Data access: `ui/data-access.md`. This page differs: <rows>." Keep only rows that differ from the shared page.
3. Delete the identical four-row table and paragraph from the ten admin specs (`admin-access`, `admin-automation`, `admin-data`, `admin-fields`, `admin-integrations`, `admin-sla`, `admin-teams`, `admin-workflow`, `admin-workspace`, `admin`); their differences are "admin saves are online-only".
4. Align the contradicting rows (C9.b) to F26 8.3 while doing it: `issue-detail.md:99` (only field edits and creates queued; comment, worklog, relations, subscribe online); `issue-detail.md:81` "F26 RULE-23" -> "F26 RULE-28 to 30"; `customers-support.md:55` (reply, note, merge, status changes: online; macro run: online); `reviews.md:25, 87-90` (reviews data server-first at launch: RTK Query, no `review_*` sync adapters, no "2000 rows at 60 fps"); `knowledge-docs.md:49` (saves go to `PUT` with `expected_version`, not the mutation queue); `dashboards.md:34` [D8] (dashboard header).
5. After the edit `grep -c "Data access" docs/ui/*.md` shows one pointer line per spec.

### A7. Decision records and handoff [now, wording only]

- `features/DECISIONS-ANSWERED.md`: 134, 189, 268 "design-system 2.2" -> "2.1" (chart: 2.4); 158 "my default D-F30-6" -> "default D-F30-6"; 214 "my interpretation" -> "interpretation (proposal)". No answer text changes.
- `review/ui-design/DECISIONS-NEEDED.md:3` "F26 has 43 launch units" -> point to `build.py` output; `review/ui-design/RESOLUTION.md:12` remove "drop `custom` from the `user_prefs.theme` CHECK ... left unedited" (applied, `DECISIONS-ANSWERED.md:140`) and "verify `Mod+;`" (C6.n).
- `review/ui-design/MOCK-TODO.md:12`: "design-system 2.2" -> "2.1".
- `HANDOFF.md:40` (outside the UI set): "F26 now 43 launch units" -> current count from `build.py`.

### A8. Scaffold budget files (`draqen-ui/`, outside `docs/`) [now, pick one number] (C17.a)

- `draqen-ui/size-limit.json`: make the first-load gate count `dist/draqen-ui.js`, `dist/chunks/core-*.js` and the worker core `dist/chunks/engine-*.js` together against 180 kB; delete the separate 45 kB worker limit or keep it only as a lazy-module limit (F26:1024, `design-system.md:1202`: 10 KB worker allocation).
- `draqen-ui/perf-budget.json`: target 156 vs the docs' 160 target (F26:1020, design-system 7.5) and 165 soft in `README-ui-set.md:28`: pick one set (suggest hard 180, target 160, delete 165 and 156) and state it once in design-system 7.5; the README row links to it.

## Part B. Decision-dependent patches, ordered per file

Apply only after the owner answers. Option numbers refer to `DECISIONS-NEEDED.md`.

### B.1 [D6] Meaning of "launch"

Sites that say "launch", "post-launch" or "at launch" for the Nov 20 scope cut: `ui/README-ui-set.md` (heading, section 1 table header, row labels), `features/F26` (21, 1118 heading of 10.1, 1197, 1226-1229), `features/F17` section 10.1 heading, `adr/012-ui-sync-engine.md` (scope decision bullets), `ui/admin-teams.md:30` and `ui/admin-workspace.md:66` ("post-launch (N2, Nov 20)"), `ui/responsive-pwa.md`. Find them with `grep -rn -i "post-launch\|at launch\|launch slice" docs/ui docs/features/F26* docs/features/F17* docs/adr/012*`. With option (c): "launch slice" -> "first-release slice", "post-launch" -> "after first release". With option (a): "first build wave" and "later wave". With option (b): also edit `04-phases.md:3`. Also record the `00-vision.md` Non-goals answer.

### B.2 [D1] Launch engine rule, F30 out of the first release (option 1)

File order:
1. `features/F26` section 2.3 (136-137): replace the T1-T5 paragraph with the single rule of D1 option 1; delete the degraded-mode sentence at 136 ("until it lands the client runs in this degraded mode ..."); keep `sync.force_partial` (U17, F26:1082) only as a rollout flag. Section 8.8 (733-741): replace "tier T1 only (the windowed set up to `max_issues`)" with the same rule; move the T1-T5 "Rules:" paragraph (740) to 10.1. U13 (1078): replace "scope tier T1 only at launch (T2-T5 in 10.1)" with the rule; add the N23 acceptance row (default `sync.offline_enabled` by size, threshold about 5,000 hot issues; +0.5 unit-day). R-F26-1 (158): `sync.offline_enabled` default stays a registry value but the effective default follows the size rule. F26 line 3 (F30 note): "F30 is after the first release".
2. `ui/README-ui-set.md` section 2 (19-20, 23): rewrite the p90 row so the hot set does not rely on F30 ("local set = open issues plus issues updated within `scope_days`, at most `max_issues`"); keep the 30,000 figure only as the server-table ASSUMPTION; section 1 table: add F30 to the "after first release" column.
3. `adr/012-ui-sync-engine.md` sizing check (95-98): same rewording; keep "confirmed by owner" (N23).
4. `browser-database.md:424-432`: no change needed (already correct); check `browser-database.md` 15 table row `sync.max_issues` ("tiers T1..T5 until the cap") and reword to the window rule.
5. `features/F30-archive-tiering.md`: status line "after first release (draft)"; add "Entry criteria": D-F30-6 confirmed, S12 run, `SyncTombstone` `tiered` reason (F26:128, RULE-16), one `Problem` schema (F26:243-255 vs F30:180-188), 402 vs 422 (F30:131, :309), write paths of automation, email, Git, Slack to stubs, unarchive permission for non-admins, restricted-key existence rule (F26 RULE-43 vs F30 U11 "forbidden"), GDPR erasure through backups and object versions, `Mod+Shift+.` clash (D8). Move the unit table so `build.py` stops counting it, following the F26 10.1 pattern ("not counted by `tools/work-units/build.py`"); same for F21-U35 and F21-U36; check `build.py` behaviour (it reads the first table of each doc, per F26:1118) and rerun it.
6. `docs/tools/pages-inventory/build.py` `EXTRA`: the Archive page row is added only with F30 (later).
7. `features/DECISIONS-ANSWERED.md`: no edit. Add a dated note in `HANDOFF.md` and `spikes/PATCH-LOG.md` after the owner answers.

### B.3 [D2] Idempotency key

1. `features/F26` 622: "UUIDv7, fresh per send attempt = Idempotency-Key" -> "UUIDv7, stable for the life of the mutation = Idempotency-Key; a new key only when the body changes".
2. `features/F26` 630 (last sentence): "Idempotency headers are fresh per attempt and never equal to the entity id." -> "The idempotency key is stable across retries of one mutation and never equals the entity id."
3. `adr/012-ui-sync-engine.md:101` same sentence.
4. `12-api-conventions.md` section 6 (line 48 "One key per attempt (see Gates below)") and `features/F04-issues-core.md:247`, RULE-23 (1917), F04-U14 (2191), checklist 2319: add one clause: "attempt = one logical request body; network retries reuse the key; a changed body gets a new key."
5. Add one test to F26-U18 acceptance: lost response, retry, one row on the server.

### B.4 [D3] Token failure

1. `features/F26` RULE-7 (439): replace "`tokenProvider()` returning `null` or throwing twice in a row = signed out -> RULE-24" with "returning `null` or throwing twice in a row = state `blocked_auth` (data kept, sync and queue paused, `draqen:auth-error {code:'unauthenticated'}`); local data is wiped only by RULE-24 triggers".
2. RULE-24 (458): list the wipe triggers once: host `signOut()` or the `signed-out` path, membership 403 (RULE-8), realm or user change, `SCHEMA_VERSION` downgrade, explicit user action after the prompt. Delete "a forced sign-out by the host or realm removes the data after the prompt cannot be shown" if the owner reopens N5 c; otherwise keep it as the accepted limit and say so.
3. 9.2.8 (867): add "data is kept".
4. U10, U18 or U20 acceptance: provider throws twice -> `blocked_auth`, `:q` intact.
5. Define in RULE-24 how the shell recognises a host sign-out (open point, not specified in the text I read).

### B.5 [D4] Page launch table

1. `ui/README-ui-set.md`: new section "1b. Pages by tier" with the owner-edited table of D4; section 4 template: "layout, states, actions, data access and shortcuts are required for L pages; P and T pages need purpose and routes".
2. `build.py`: add a `Tier` column (a dict keyed by route or spec); regenerate the inventory.
3. Each P or T spec gets one status line "after first release" (words per D6); do not rewrite the spec.

### B.6 [D5] Front page

1. `ui/README-ui-set.md`: insert the D5 text above section 1; link `00-vision.md`; section 3: add the provisional metric row (target value left "owner TBD" until set).
2. Rename colliding labels as D5 says: `features/DECISIONS-ANSWERED.md` decision rows `S1`-`S9` and `A1`-`A4` get a `B13-` prefix (only if the owner agrees: this is an owner record); define codes `X1`, `D4`, `G7`, `R2.3`, `L1b`, `Phase 2/3/4` in plain words at first use in the first-release specs only (X1 = settings inheritance, `ui/admin.md:25`; D4 = field configuration, `ui/issue-create.md:29`; Phase 2/3/4 = `04-phases.md`; the others: not checked).

### B.7 [D7] Only if the owner reopens

- Realtime resolver out of the launch body: `adr/012-ui-sync-engine.md` amendments of Nov 18 and Nov 19 (move to a "later" section), `features/F26` 8.6a and U41, `features/F17` U40 and U41 to 10.1, `ui/admin-teams.md` and `ui/admin-workspace.md` Realtime sections (already post-launch).
- `design-system.md` D-ds-21 (1290) and 1052: change the default to "when the first RTL language is planned".
- Delete or keep the 304 claim: whatever D7 decides, F26:1098 (U34) "a 304 costs no Lambda duration (N8 c)" becomes "expected, unverified (F17 head pointer)" now [now].

### B.8 [D8] Small items

- Role list: `ui/admin-access.md:9-23` or `adr/008-authorization.md:13` per the owner pick; "Product manager" or "Project manager" in one place; `adr/008-authorization.md:3` status.
- Dashboard header: `features/F26` 576 or 616, `ui/dashboards.md:34`, `features/F26` U12 adapter list.
- Copy-link chord: `features/F30-archive-tiering.md:409` (no chord, command-menu entry).
- Fullscreen scroll lock: `features/F26:438` RULE-6, delete the clause "page scroll of the host is locked only while fullscreen (restored on unmount ...)" and its test; keep focus return and `draqen:mode`.
- Nav badge enum: `features/F26:297` add `to_review` when reviews ships (D4), or change `ui/reviews.md:18`.
- F26 `SyncTombstone` and the two `Problem` schemas (C15.b, C15.c): after D1 they live in F30 entry criteria; no F26 edit while F30 is deferred.

## Part C. After applying

1. Re-run the table scan on every touched file; it must print nothing:

   ```
   python3 - <<'EOF'
   import re,sys,glob
   blk=re.compile(r'^(\s{0,3}(#{1,6}\s|[-*+]\s|\d+[.)]\s|>|```|<)|\s*$)')
   for f in glob.glob('docs/**/*.md',recursive=True):
       L=open(f,encoding='utf8').read().split('\n'); fence=False
       for i in range(len(L)-1):
           if L[i].lstrip().startswith('```'): fence=not fence
           if fence: continue
           if L[i].startswith('|') and not L[i+1].startswith('|') and not blk.match(L[i+1]): print(f,i+2)
   EOF
   ```

2. Stale-text greps; each must return nothing in normative text: `grep -rn "Mod+;" docs/08-keyboard-shortcuts.md docs/design-system.md docs/features docs/ui`, `grep -rn "client UUIDv7\|client-supplied" docs/features/F26* docs/ui`, `grep -rn -i "inline engine\|inline fallback\|'inline'" docs/features/F26* docs/adr/012*`, `grep -n "40 px" docs/features/F26*`, `grep -rn "fresh per" docs`, `grep -rn "review/ui-design/DECISIONS-ANSWERED" docs`.
3. `python3 docs/tools/work-units/build.py` (counts, critical path 22.0 days, 0 problems, 0 conflicts) and `python3 docs/tools/pages-inventory/build.py`; update unit counts in F26 10 and `HANDOFF.md` only from that output.
4. Not re-run by me, so unverified: the keyboard layout test (`docs/tools/keymap-layouts/layout-test.mjs`) is unaffected by text edits, and no table of generated shortcuts (`scripts/build-shortcuts-docs.mjs`, F26-U07) exists yet in the repo as far as I read.
