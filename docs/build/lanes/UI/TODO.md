# TODO, Lane UI: draqen-ui

Owner: Manish (UI lane). Michael (CEO, no code) consolidates; team and machines: `docs/build/PARALLEL-LANES.md` section 2a.

Scope: draqen-ui (F26 UI shell, UIKIT component groups, mock-to-real tracker `MOCK-TO-REAL-TRACKER.md`).
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Open
- **F26-U22** (in-review, slices 1 to 5 merged: ui#49, ui#52, ui#53, ui#54, ui#55): remaining items need other lanes' data: feature settings routes wrapping once features register them, within-group spec ordering, plan names on locked entries and Your teams (data contract for plans and administrable teams on the session). Then mark merged.
- **Mock components (57 of 153 done):** run gen.py and pick the next group: Chart/StatTile/StackBar/CapacityBar, Timeline/MilestoneList, PermissionMatrix/MatrixTable, DocTree/Breadcrumbs, SyncStatus/RefreshIndicator/PresenceBar, DiffView group F29, Prose/MarkdownDoc/CodeBlock/MermaidDiagram, Dropzone, FacetPanel/FilterBuilder/QuickFilter/ResultList. Claim as UIKIT-<group> working labels (uncounted, QM-1). Deferred from UIKIT-settings: ShortcutRow (platform prefs-ui has its own), DraftPublishBar (host-layout decision).
- **Contract artefact (QM-3):** lane A (Britani) publishes the merged openapi.yaml release artefact with a version tag. Done in ui#57: gen:api, pinned contract version file, drift check in draqen-ui and generated `src/platform/api/generated`. No hand-written clients; page rows whose operations are mounted now read "build now (generated client)". Next: build those page rows against the generated client.
- **Next units (part 8):** 1. versions and releases (`/releases`, `/admin/labels` versions ops). 2. KB, views, filters and CRM rows (finder-safe wording; run the finder tests). 3. Michael's order Dec 28: TOUR-core, TOUR-pilot, TRAINING-icon-component, TRAINING-content-pipeline, TRAINING-hub, TRAINING-sandbox (TI-R1..TI-R15). Every new UI unit adds `data-tour-id` and a guide file. Mock component groups remain.
- **Done in part 8:** ui#60 F06 workflows and statuses (unmounted and disabled: listWorkflows, createWorkflow, versions, status deletion plans; native checkbox Toggle.jsx keeps the shared bucket at 90.5/91 kB). Follow-up nits: crypto.randomUUID in a ref initialiser; N+1 getStatusVisibility; putStatusVisibility idempotency key check.
- **Next units (part 7):** 1. workflows page (`/admin/workflows`, 12 mounted ops). 2. versions and releases (`/releases` and the `/admin/labels` versions ops). 3. KB, views, filters and CRM rows, then mock component groups (Chart/StatTile, Timeline, PermissionMatrix, DocTree, SyncStatus, DiffView, Prose/CodeBlock, Dropzone, FacetPanel).
- **Done in part 7:** ui#57 gen:api + pinned `contract-v20261227-5dca1a1` + `check:api`; ui#58 Cycles page (F11, 6 cycle ops unmounted); ui#59 admin Fields (F06, 13 unmounted ops incl. convert, backfill, change jobs). Lessons: new feature chunks need their own size-limit budget (shared React Aria bucket now 91 kB; nit: lower Cycles and Preferences budgets); the registry-bundle test has a 60 s timeout; run the full `npm test` before push; mock identities planner, fieldadmin, fieldreader. Docs main CI red from lane B #397 finder test (QM-4).
- **Wiring and tests:** wire prefs into features (composer submit key via submitKey prop, translate hook). Playwright scenarios for finished screens.
- **Done in part 6:** ui#56 UIKIT-settings group 9 (SourceBadge, SettingRow, PrefRow, SectionCard, EntitlementLock, PermissionGate), docs #382, #385 and the handoff PR.
- **Done in part 4c:** ui#55 F26-U22 slice 5 (boot 29.01 kB, settings shell 2.53 kB, Preferences 36.93 kB), docs #379, #380 and the handoff PR.
- **Done in part 4b:** ui#54 F26-U22 slice 4 (boot 29.01 kB, Preferences 36.93 kB, settings shell 2.24 kB), docs #371, #374.
- **Done in part 4:** ui#53 F26-U22 slice 3 (Preferences chunks 36.99 kB, limit 37.3 kB; boot 29.05 kB of 32), docs #366, #367.
- **Done in part 3:** ui#51 BOOT-split (boot 28.95 kB, headroom 3.05 kB), ui#52 F26-U22 slice 2 (Preferences chunks 29.24 kB, limit 30 kB), docs #358 to #362.
- **Done in part 2:** ui#48 UIKIT-rows, ui#49 F26-U22 slice 1, ui#50 F26-U23.
- **Blocked:** F26-U13 on F17-U31; F26-U16 on F07-U18; F26-U27 backend (/v1/me/prefs) not on api main (prefs use a mock adapter and a Demo mode banner).
- **Follow-ups (parked):** settings-shell remainder items (see F26-U22); screen-reader hints control (no schema key); strong focus ring (kit-wide two-tone halo seam); multi-alternative swap (schema stores one string per action); force-bind reserved keys (needs a flag not in the F26 schema); favorites management and workspace-hidden resets; translation target list from workspace capabilities; Dialog aria-label across shadow roots; tablet Playwright project; filter BottomSheet; card lists; full-screen peek; tablet rail icons; Board virtualisation; composer rich text and mentions; LayerManager; Tooltip shared bubble; icon SVG generator; DataTable cell navigation; tree virtualisation; Mod+Z toast binding; SLA ticker; Picker virtualised list; DatePicker presets; kv-backed history.

## Planned: product tour and training guides (added Dec 28 2026, plan docs `docs/ui/ONBOARDING-TOUR.md` and `docs/ui/TRAINING-GUIDES.md`)
Uncounted working labels, in order, after the items above (no count or estimate changes). Hub and sandbox wait for the contract artefact (QM-3).
1. **TOUR-core:** lazy tour chunk (machine, layer, registry, switches, `check:tour`), outside the boot budget.
2. **TOUR-pilot:** 3 steps on existing screens, Playwright in shadow and light modes.
3. **TRAINING-icon-component:** shared `TrainingIcon` in `@/ui-kit`.
4. **TRAINING-content-pipeline:** guide format, `gen:training`, PDF build, `check:training`.
5. **TRAINING-hub:** lazy `/training` feature.
6. **TRAINING-sandbox:** adapter, banner, reset, 1 h TTL, local-only adapter, its own IndexedDB database (owner B98-SANDBOXIDB1). Must satisfy TI-R1..TI-R15 (strict isolation, B99-TRAINISOL1).
7. **Guide content** for create issue, project, status change, login/logout, as those screens exist.
**Strict isolation (owner rule B99-TRAINISOL1):** every UI unit with a sandbox part (TRAINING-hub, TRAINING-sandbox, guide content that uses the sandbox, any tour step opening it) cites TI-R1..TI-R15 from `docs/ui/TRAINING-GUIDES.md` section 11 in its definition of done, and its PR lists the tests that cover them.
**Rule for every future UI session:** each new screen adds `data-tour-id` on its key elements (`<feature>.<area>.<element>`), and each new or changed flow adds or updates its guide `src/features/<id>/training/<flow>.md` once TRAINING-content-pipeline exists. Until then add the ids and note the missing guide in the PR body.
