# Handoff, Lane UI: draqen-ui

Owner: Manish (UI lane). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: draqen-ui (F26 UI shell, UIKIT component groups, mock-to-real tracker `MOCK-TO-REAL-TRACKER.md`).
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
### Dec 28 2026: UI lane part 9 (Releases, TOUR-core, CRM accounts)
Facts come from the merged PRs. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#61 releases page (F11). Not mounted, so disabled: createRelease, getRelease, generateReleaseNotes, announceReleaseNotes, getPipelineUsage, moveUnresolvedIssues. The `/admin/labels` versions part is NOT done. Native date inputs, because the kit DatePicker blows the 91 kB bucket.
- ui#62 TOUR-core: `src/platform/tour`, `@floating-ui/dom` 1.8.1 (MIT), tour-kit chunk 11.75 of 12 kB. Settings keys `tour.enabled`, `tour.disabled`, `tour.completed` live in memory only; resume is capped at 2. TourRunner is mounted nowhere yet. `check:tour` is NOT built. Route-change handling is step route plus a 4 s wait only. The dialog uses aria-label, not aria-labelledby, because axe aria-dialog-name crashed Firefox.
- ui#63 CRM accounts page (F14), built against the contract. The API router does not mount the CRM routes yet, so the page works only against the mock until lane A mounts it. Many operations are disabled; saved views, health and visibility tabs are not built. ARR is gated by the financial-read permission, including in the mock.
- Docs: tracker rows for the releases and CRM accounts pages read done.

**Lessons:**
- Await async chips with `vi.waitFor` in tests.
- Use a new Idempotency-Key when the body changes.
- Format date-only strings via `fmt.dateOnly`.
- Never run the e2e and unit suites together.
- A stray `test-results` folder breaks the biome format check.
- 2 CI-only failures were slow-runner races.

**Next 3 units** (see TODO.md):
1. TOUR-pilot: 3 steps; wires the TourRunner boot gate and persistence via prefs when available; builds `check:tour`.
2. TRAINING-icon-component, then TRAINING-content-pipeline (rules TI-R1..TI-R15 in `docs/ui/TRAINING-GUIDES.md`).
3. KB page `/kb` and views pages once mounted.
Follow-ups: `/admin/labels` versions part; lower Cycles and Preferences size budgets; workflows nits (from part 8); unmounted CRM operations; F11 route naming question.
Blocked (unchanged): F26-U13 (F17-U31), F26-U16 (F07-U18), F26-U27 backend (/v1/me/prefs).

### Dec 28 2026: UI lane part 8 (Workflows)
Facts come from the merged PRs. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#60 F06 workflows page (`/admin/workflows`, statuses tab). Not mounted, so disabled: listWorkflows (no picker; a workflow is opened by id), createWorkflow, versions, status deletion plans. Toggle.jsx uses a native checkbox instead of the kit Switch to keep the shared bucket at 90.5 of 91 kB.
- Docs: tracker rows `/admin/workflows` and `/admin/statuses` read done.

**Review nits (follow-up):** `crypto.randomUUID` in a ref initialiser; N+1 getStatusVisibility calls; putStatusVisibility idempotency key check.

**Next 3 units** (see TODO.md):
1. Versions and releases (`/releases`, `/admin/labels` versions operations).
2. KB, views, filters and CRM rows (finder-safe wording; run `python3 -m unittest test_find` in `docs/tools/find` before push).
3. Michael's order Dec 28: TOUR-core, TOUR-pilot, TRAINING-icon-component, TRAINING-content-pipeline, TRAINING-hub, TRAINING-sandbox (rules TI-R1..TI-R15 in `docs/ui/TRAINING-GUIDES.md`). Every new UI unit adds `data-tour-id` and a guide file. Mock component groups remain.
Blocked (unchanged): F26-U13 (F17-U31), F26-U16 (F07-U18), F26-U27 backend (/v1/me/prefs).

### Dec 28 2026: UI lane part 7 (contract client, Cycles, Fields)
Facts come from the merged PRs. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#57 gen:api, pinned contract version `contract-v20261227-5dca1a1`, `check:api` drift check, generated client under `src/platform/api/generated`.
- ui#58 Cycles page (F11): 6 cycle operations are not mounted yet.
- ui#59 admin Fields page (F06): 13 operations are not mounted yet (convert, backfill, change jobs).
- Docs: tracker regenerated; rows `/team/:team/cycles` and `/admin/fields` read done.

**Lessons:**
- A new feature chunk needs its own size-limit budget. The shared React Aria bucket is now 91 kB. Nit: lower the Cycles and Preferences budgets.
- The registry-bundle test has a 60 s timeout.
- Run the full `npm test` before every push.
- Mock identities for demos: planner, fieldadmin, fieldreader.
- Docs main CI is red from the lane B #397 finder test (QM-4); not caused by lane UI.

**Next 3 units** (see TODO.md):
1. Workflows page (`/admin/workflows`, 12 mounted operations).
2. Versions and releases (`/releases` and the `/admin/labels` versions operations).
3. KB, views, filters and CRM rows, plus mock component groups (Chart/StatTile, Timeline, PermissionMatrix, DocTree, SyncStatus, DiffView, Prose/CodeBlock, Dropzone, FacetPanel).
Blocked (unchanged): F26-U13 (F17-U31), F26-U16 (F07-U18), F26-U27 backend (/v1/me/prefs).

### Dec 28 2026: tour and training plan docs (docs only)
Added `docs/ui/ONBOARDING-TOUR.md` and `docs/ui/TRAINING-GUIDES.md` (plans, nothing built), TODO entries and a decisions entry. Next units, uncounted working labels: TOUR-core, TOUR-pilot, TRAINING-icon-component, TRAINING-content-pipeline, TRAINING-hub, TRAINING-sandbox, then guide content. New rule for UI sessions: `data-tour-id` on key elements of every new screen and a guide per new flow. Tour and training code must be lazy chunks outside the boot budget (boot 29.01 kB of 32). Not verified: shadow-DOM behaviour of `@floating-ui/dom` in this repo (prove in TOUR-pilot).

### Dec 27 2026: UI lane part 6 closed
Facts come from the merged PRs. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#56 UIKIT-settings group 9: SourceBadge, SettingRow, PrefRow, SectionCard, EntitlementLock, PermissionGate. Fail-closed gates validate own-property string arrays only (sparse arrays and polluted prototypes fail closed). Locked controls are focusable, aria-disabled, with a linked reason. Reset focus is restored after the control re-renders, and reset is re-announced. Deferred: ShortcutRow (platform prefs-ui has its own) and DraftPublishBar (sticky positioning is a host-layout decision). 57 of 153 components done.
- Docs: #382, #385 and the handoff PR for this entry.

**Claims:** UIKIT-settings merged. F26-U22 stays in-review (unchanged).

**Next 3 units** (see TODO.md):
1. Next mock component group: run gen.py; candidates Chart/StatTile/StackBar/CapacityBar, Timeline/MilestoneList, PermissionMatrix/MatrixTable, DocTree/Breadcrumbs, SyncStatus/RefreshIndicator/PresenceBar, DiffView group F29 (DiffView, DiffViewer, DiffFileTree, DiffToolbar, ReviewThread, ReviewSubmitBar), Prose/MarkdownDoc/CodeBlock/MermaidDiagram, Dropzone, FacetPanel/FilterBuilder/QuickFilter/ResultList. Claim as UIKIT-<group> working labels (uncounted, QM-1).
2. Contract artefact done (QM-3; gen:api, pinned contract version file and drift check landed in ui#57): build the page rows now marked "build now (generated client)" against the generated client.
3. Settings shell remainder and F26-U22 close once data contracts exist; wire prefs into features; Playwright scenarios for finished screens.
Blocked: F26-U13 (F17-U31), F26-U16 (F07-U18), F26-U27 backend (/v1/me/prefs).

**Gotchas:**
- Michael's rule Dec 26: a part is not a context boundary; this session handed off at a unit boundary because its context was very high.
- Owner pause switch: `live/CONTROL.md` and `live/control.sh`; run `control.sh wait 1800` at every step boundary.
- Before a merge, check the check-runs of the exact head sha (`gh api repos/<repo>/commits/<sha>/check-runs`), not just `gh pr checks` right after a push (it can show the previous head's results).
- e2e specs that assert routes need updates when destinations change.
- Never merge before checks are green.

### Dec 27 2026: UI lane part 4c closed
Facts come from the merged PRs. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#55 F26-U22 slice 5: settings nav entries grouped from the feature registry's settingsPages, fail-closed permission and entitlement filter (malformed values hide entries), locked entries focusable with aria-disabled, focus restoration after filtering, built pages only. Sizes: boot 29.01 kB, settings shell 2.53 kB, Preferences 36.93 kB.
- Docs: #379, #380 and the handoff PR for this entry (tracker rule: page rows whose operations are mounted read "waiting on contract artefact (lane A)").

**Claims:** F26-U22 stays in-review: slices 1 to 5 merged (ui#49, ui#52, ui#53, ui#54, ui#55). The remaining items need other lanes' data: feature settings routes wrapping once features register them, within-group spec ordering, plan names on locked entries and Your teams (need a data contract for plans and administrable teams on the session).

**QM-3 answered (Michael's call, derived from B93):** the contract release artefact (merged openapi.yaml with version tag) is routed to lane A (Britani). Update: done in ui#57 (gen:api, pinned contract version file, drift check, generated `src/platform/api/generated`). There are NO hand-written clients; page rows whose operations are mounted now read "build now (generated client)".

**Next 3 units** (see TODO.md):
1. Next mock component group: run gen.py and pick (SettingsNav/SettingRow, Chart/StatTile widgets, Timeline, PermissionMatrix, DocTree, SyncStatus, DiffView group F29). Claim as UIKIT-<group> working labels (uncounted, QM-1).
2. When lane A publishes the artefact: gen:api, pinned version and drift check, then build the 18 "build now" page rows against the generated client (cycles, fields, workflows, filters, views, versions, statuses are mounted on api main).
3. Settings shell remainder and F26-U22 close once the data contracts exist; wire prefs into features (composer submit key via the submitKey prop, translate hook); Playwright scenarios for finished screens.
Blocked: F26-U13 (F17-U31), F26-U16 (F07-U18), F26-U27 backend (/v1/me/prefs) not on api main.

**Parked:** the settings-shell items above, plus the earlier list in the part 4b entry.

**Part 4c calls:** the Dec 27 settings-nav call is in DECISIONS (docs#380). The QM-3 answer above.

**Gotchas:**
- Michael's rule Dec 26: a part is not a context boundary; hand off only at high context.
- Owner pause switch: `live/CONTROL.md` and `live/control.sh`; run `control.sh wait 1800` at every step boundary; PAUSED means no new work.
- e2e specs that assert routes need updates when destinations change.
- Never merge before checks are green.
- Run the tracker generator first (fetch the three repos), then `python3 docs/tools/kb/status.py` for docs PRs.

### Dec 26 2026: UI lane part 4b closed
Facts come from the merged PRs. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#54 F26-U22 slice 4: lazy settings shell with a side nav for the Preferences pages, and the reduced customer version of Preferences (sections by memberType, fail closed for unknown types). One /settings destination for the sidebar, workspace menu, phone command and G S. The e2e menus spec was updated. Sizes: boot 29.01 kB, Preferences 36.93 kB, settings shell 2.24 kB.
- Docs: #371, #374 and the handoff PR for this entry.

**Claims:** F26-U22 stays in-review: slices 1 to 4 merged (ui#49, ui#52, ui#53, ui#54). Shell remainder is open.

**Next 3 units** (see TODO.md):
1. Settings shell remainder: wrap feature settingsPages routes once features register them, the full group set (Personal, Issues, Projects, Features, Integrations, Administration), plan names on locked entries, Your teams entries from administrable teams, focus restoration after filtering. Then mark F26-U22 merged.
2. Remaining mock components: run gen.py and pick the next group (Chart/StatTile widgets, Timeline, SettingsNav/SettingRow which pairs with the shell, PermissionMatrix, DocTree, SyncStatus, DiffView group F29).
3. Check draqen-api main for newly mounted APIs (identity, issues, workflow writes, filters F07-U11, KB, customers, cycles F11, billing; read-only) and build the page rows they unblock against the real contract. Wire prefs into features (composer submit key prop, translate hook). Playwright scenarios for finished screens.
Blocked: F26-U13 (F17-U31), F26-U16 (F07-U18), F26-U27 backend (/v1/me/prefs) not on api main (mock adapter, Demo mode banner).

**Parked:** the settings-shell remainder items above, plus the earlier list: screen-reader hints (no schema key); strong focus ring two-tone halo seam; multi-alternative swap; force-bind reserved keys; favorites management and workspace-hidden resets; translation targets from workspace capabilities; Dialog aria-label across shadow roots, tablet Playwright project, filter BottomSheet, card lists, full-screen peek, tablet rail icons, Board virtualisation, composer rich text and mentions, LayerManager, Tooltip shared bubble, icon SVG generator, DataTable cell navigation, tree virtualisation, Mod+Z toast binding, SLA ticker, Picker virtualised list, DatePicker presets, kv-backed history.

**Part 4b calls:** Reduced customer Preferences fails closed on unknown member types. A single /settings destination.

**Gotchas:**
- New rule from Michael (REPLIES Dec 26 19:25): a part is not a context boundary; hand off only at high context; report "Context: ~NN%" in STATUS.
- The CI impact guard needs a PATH_TESTS mapping for every path-scanning test.
- e2e specs that assert routes may need updating when destinations change (menus.spec.js changed in ui#54).
- Never merge before checks are green.
- Run the tracker generator first (fetch the three repos), then `python3 docs/tools/kb/status.py` for docs PRs.

### Dec 26 2026: UI lane part 4 closed
Facts come from the merged PRs. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#53 F26-U22 slice 3: Preferences > Shortcuts with record, conflict, swap, reset and import-export. Live keymap overrides through a setOverrides seam. Reserved keys Tab and Escape are rejected with a named reason. Bare keys never fire in editable fields. Stale-startup guard. Grouped rows at natural height instead of a virtualizer. Preferences chunks 36.99 kB (limit 37.3 kB); boot 29.05 kB of 32.
- Docs: #366, #367 and the handoff PR for this entry.

**Claims:** F26-U22 stays in-review: slices 1 to 3 merged (ui#49, ui#52, ui#53). The reduced customer version and the settings-shell side nav remain.

**Next 3 units** (see TODO.md):
1. F26-U22 remainder: reduced customer version (sections limited by memberType: appearance, language, notifications, translation, accessibility) and the settings-shell side nav (Personal, Issues, Projects, Features, Integrations, Administration, Your teams; wraps the five Preferences pages; entries filtered by permission and plan; shows planned pages as placeholders).
2. Remaining mock components: run gen.py and pick the next group. Candidates: Chart/StatTile widgets, Timeline, SettingsNav/SettingRow (pairs with the side nav), PermissionMatrix, DocTree, SyncStatus, DiffView group (F29).
3. Wire prefs into features once they exist (composer submit key via the submitKey prop, translate hook; reduce motion is already live) and check draqen-api main for newly mounted APIs to unblock page rows (identity, issues, workflow, filters, KB, customers; read-only).
Blocked: F26-U13 (F17-U31), F26-U16 (F07-U18), F26-U27 backend (/v1/me/prefs) not on api main (mock adapter, Demo mode banner).

**Parked:** screen-reader hints (no schema key); strong focus ring two-tone halo seam; multi-alternative swap (schema stores one string per action); force-bind reserved keys (needs a flag not in the F26 schema); favorites management and workspace-hidden resets; translation targets from workspace capabilities. Earlier items still open: Dialog aria-label across shadow roots, tablet Playwright project, filter BottomSheet, card lists, full-screen peek, tablet rail icons, Board virtualisation, composer rich text and mentions, LayerManager, Tooltip shared bubble, icon SVG generator, DataTable cell navigation, tree virtualisation, Mod+Z toast binding, SLA ticker, Picker virtualised list, DatePicker presets, kv-backed history.

**Part 4 calls:** The Preferences size budget counts every preferences chunk and was raised only to measured plus small headroom (30 -> 37.3 kB; evidence: per-chunk table in the ui#53 body). The virtualizer was dropped. Reserved keys are rejected, not force-bound (force-with-confirm deferred).

**Gotchas:**
- The CI impact guard needs a PATH_TESTS mapping for every path-scanning test.
- Never merge before checks are green.
- WebKit is not runnable locally.
- Heavy slots can be held by other lanes.
- Delete build, coverage, dist, test-results before `npm run lint`.
- Run the tracker generator first (fetch the three repos), then `python3 docs/tools/kb/status.py` for docs PRs.

### Dec 26 2026: UI lane part 3 closed
Facts come from the merged PRs. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#51 BOOT-split: lazy HTTP client and history store, shared CSS variants. Boot 31.59 -> 28.95 kB, headroom 3.05 kB. First-load now counts the http and history chunks.
- ui#52 F26-U22 slice 2: Accessibility, Behaviour, Translation, Layout sections. Preferences chunks total 29.24 kB; limit raised 26.5 -> 30 kB because the earlier number left section chunks out.
- Docs: #358 to #362 (claims and tracker updates) and the handoff PR for this entry.

**Claims:** BOOT-split merged. F26-U22 stays in-review: slices 1 and 2 merged, slice 3 remains.

**Next 3 units** (see TODO.md):
1. F26-U22 slice 3: Shortcuts rebinding UI (uses F26-U07 findConflicts, `shortcut_overrides.bindings`, RULE-37 conflict rejection), then the reduced customer version and the settings-shell side nav (Personal, Issues, Projects, Features, Integrations, Administration, Your teams; wraps the five Preferences pages).
2. Remaining mock components (102 not started): run gen.py and pick the next group. Candidates: Chart/StatTile-adjacent widgets, DiffView group (F29), Timeline, SettingsNav/SettingRow, PermissionMatrix, DocTree (TreeView-adjacent), SyncStatus.
3. Wire prefs into features when they exist: composer submit key pref, translate hook (reduce-motion is already live).
Blocked: F26-U13 (F17-U31), F26-U16 (F07-U18), F26-U27 backend (/v1/me/prefs) not on api main (mock adapter with Demo mode banner).

**Parked:** screen-reader hints control (no schema key); strong focus ring (needs a kit-wide two-tone halo seam); favorites management and workspace-hidden resets; translation target list from workspace capabilities. Earlier items still open: Dialog aria-label across shadow roots, tablet Playwright project, filter BottomSheet, card lists, full-screen peek, tablet rail icons, Board virtualisation, composer rich text and mentions, LayerManager, Tooltip shared bubble, icon SVG generator, DataTable cell navigation, tree virtualisation, Mod+Z toast binding, SLA ticker, Picker virtualised list, DatePicker presets, kv-backed history.

**Part 3 calls:** A lazy-HTTP chunk-load failure surfaces as a reload-required error (RULE-47 style); history import retries once. The token provider is invoked after the lazy chunk arrives (slightly later than the eager client). The Preferences chunk budget now counts all section chunks.

**Gotchas:**
- Both heavy slots were held by other lanes in part 3, so there was no local e2e; CI runs e2e.
- The unmount-leaks e2e ignores empty aria-hidden placeholders (ui#51).
- A transient "error connecting to api.github.com" is fine: retry.
- Never merge before checks are green.
- The CI impact guard needs a PATH_TESTS mapping for every path-scanning test.
- Run the tracker generator first (fetch the three repos), then `python3 docs/tools/kb/status.py` for docs PRs.

### Dec 25 2026: UI lane part 2 closed
Facts come from the merged PRs. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#48 UIKIT-rows group 8: Board, CommentThread, ReplyComposer, IssueProperties.
- ui#49 F26-U22 slice 1: prefs client, mock adapter, Preferences page, Appearance section; sidebar customise persists through the mock adapter.
- ui#50 F26-U23: breakpoints, phone bottom tabs, drawer, tablet rail, mobile Playwright project.
- Docs: #330 to #340 (claims, tracker updates, decision) and the handoff PR for this entry.

**Claims:** UIKIT-rows merged. F26-U23 merged. F26-U22 stays in-review: slices remain.

**Next 3 units** (see TODO.md):
1. Boot budget re-split (working label BOOT-split, claim first). Headroom is only 0.41 kB of 32 kB; spec A2 says review below 3 kB. Candidates: http.js, router.js, chord.js, history-store.js, layout-store.js and resolve.js, branding.js.
2. F26-U22 slice 2: the 7 other Preferences sections, shortcut rebinding UI using F26-U07 findConflicts, reduced customer version, settings-shell side nav.
3. Remaining mock components per MOCK-TO-REAL-TRACKER.md (102 not started components): run gen.py and pick the next group. Page rows wait on the API.
Blocked: F26-U13 (F17-U31), F26-U16 (F07-U18), F26-U27 backend not on api main (prefs use a mock adapter and a Demo mode banner).

**Parked:** Dialog aria-label vs aria-labelledby across shadow roots (Drawer fixed in ui#50); tablet Playwright project; filter BottomSheet; card lists; full-screen peek; tablet rail icons; Board virtualised columns and touch drag; rich text and mentions in composers; date/time format and first_weekday are stored-only. Part 1 follow-ups still open: LayerManager, Tooltip shared bubble, icon SVG generator, DataTable cell nav, tree virtualisation, Mod+Z toast binding, SLA ticker, Picker virtualised list, DatePicker presets, kv-backed history.

**Part 2 calls:** QM-2 recorded already (cognitive 20/30 stays). Staff composer visibility defaults to internal when there is no last-used value (F05 last_used). The first-External confirmation chip is replaced by an always-visible hint. Prefs lock-reason copy is a placeholder pending copy review. container-type is not allowed on .dq-root, so the dq-app container sits on .dq-app-mount. The bottom bar is a grid row, not position:fixed. The memory prefs adapter shows "Saved (this session only)".

**Gotchas:**
- Heavy slot heavy-1 may be held by another lane.
- The CI impact guard requires every path-scanning test to be mapped in `tools/ci/impact/rules.mjs` PATH_TESTS (learned in ui#50).
- WebKit e2e cannot run locally.
- bindRoot fix history: see the part 1 entry.
- Delete build, coverage, dist, test-results before `npm run lint`.
- Machine load makes vitest time out: rerun failing files alone.
- Never merge before checks are green (docs#335 was merged while pending by mistake; kb-index passed afterwards).

### Dec 25 2026: UI lane part 1 closed
Facts come from the merged PRs. Counts and rows are unchanged. Calls are "Michael's call, derived from B93" unless marked OWNER.

**Done (draqen-ui):**
- ui#35 Biome migration (lint and format).
- ui#36 README header.
- ui#37 F26-U11 sync engine host (worker, RPC, crash restart).
- ui#38 F26-U12 adapter registry and core adapters.
- ui#39 F26-U21 slice 1: resolveSidebar and sidebar customise.
- ui#40 UIKIT-primitives, ui#41 UIKIT-forms, ui#42 UIKIT-overlays, ui#43 UIKIT-lists, ui#44 UIKIT-feedback, ui#45 UIKIT-glyphs, ui#46 UIKIT-pickers (groups 1 to 7).
- ui#47 F26-U21 slice 2: history store, clock popover, CustomerLayout; bindRoot fix (writes lang/dir only on locale change).
- docs #270 to #315: claims, tracker updates, gap list (all merged). Claim F26-U21-rest set to merged in the handoff PR.

**Next 3 units** (see TODO.md): UIKIT-rows (Board, CommentThread, ReplyComposer, IssueProperties); F26-U22 prefs UI (needs U21 and a prefs adapter, real or mock); F26-U23 responsive (needs U21 and U22). Blocked: U13 on F17-U31, U16 on F07-U18.

**Parked follow-ups:** LayerManager and the two-modal limit; Tooltip shared bubble; icon SVG generator; DataTable cell navigation and inline edit; tree virtualisation; real prefs adapter (sidebar customise and kv recents are memory-only); Mod+Z toast binding (no app.undo action yet); SLA ticker; Picker virtualised list and grouping; DatePicker presets and range; kv store for history.

**Gotchas:**
- Machine load makes vitest time out: rerun the failing files alone.
- WebKit is not runnable locally; CI runs it.
- `npm run check:contrast` enforces pairs on real surfaces.
- Delete build, coverage, dist, test-results before `npm run lint`.
- After each UI PR run the tracker update (`docs/tools/ui-tracker/gen.py` with `overrides.json`), after fetching the three repos.
- Docs PRs: run `python3 docs/tools/kb/status.py`.

**Commands (draqen-ui):** `npm ci`, `npm run lint`, `npm test`, `npm run build`, `npm run size`, `npm run check:i18n`, `npm run check:contrast`, `npm run stories:build`.

**Loop per unit:** claim PR in docs, implementer in a new worktree off origin/main, independent review by a second model, fix, CI green, merge with `gh pr merge --squash --match-head-commit <sha>`, tracker update PR.
