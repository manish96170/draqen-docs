---
id: ui-training-guides
title: "UI: Training guides, hub and sandbox plan"
audience: internal
status: proposed
features: [F26]
entitlement: none
verified_against: 2026-12-28
owner: UI lane
---
# UI: Training guides, hub and sandbox (plan)

Status: proposed (nothing built). Related: `ONBOARDING-TOUR.md` (facts about roots, budget, storage, i18n), `../design-system.md`, `../build/PARALLEL-LANES.md` sections 15 and 16. Unit labels are **uncounted working labels**; no count or estimate changes.

## 1. Goal
One Markdown guide per flow is the single source of truth. Scripts (no model calls, deterministic) generate four outputs; a lazy training hub shows them next to a safe sandbox.

## 2. Guide file (source of truth)
Path (proposed): `src/features/<id>/training/<flow>.md`; locale variants `<flow>.<lang>.md` (English first). Front matter: `id` (unique, `<feature>.<flow>`), `feature`, `title`, `steps[]` (each with `title`, optional `target` = a `data-tour-id`, optional `screenshot`), optional `tourSteps[]` for overlap with the tour. The body has one `## Step n` section per step in plain Markdown, and an optional fenced block tagged `video` holding the video script (scenes, narration, on-screen action, duration). A feature imports no guide code: guides are data read by the generator.

## 3. Generated outputs
| Output | Generator (`npm run gen:training`) | Notes |
|---|---|---|
| (a) In-app view | guide to a JSON module per locale, rendered by the hub | step-by-step and paginated views with a toggle; markdown sanitised with `sanitizeHtml` / `setSanitizedHtml` from `@/platform` (`src/platform/sanitize/index.js`, DOMPurify loaded lazily by `dompurify-lazy.js`) |
| (b) PDF per flow | build-time job, section 4 | opened in a new tab |
| (c) Video script | `<flow>.video.md` storyboard (scenes, narration, target ids, screenshot refs) | input for later video creation, not rendered |
| (d) Tour data | steps with `tourSteps` feed `src/features/<id>/tour.js` | ids must match `data-tour-id` |
`npm run gen:training -- --check` covers exactly the committed generated text files: the per-locale index JSON, the in-app step JSON and the video storyboards, and fails when they differ from a fresh generation (like `check:registry`). PDFs are not covered by it: they are built in CI and verified separately (the build fails if a PDF is missing for a guide, and the PDF job is the check).

## 4. PDF options
| Option | Licence | Pros | Cons |
|---|---|---|---|
| Headless browser print (Playwright `page.pdf()`, already a dev dependency) | Apache-2.0 | same CSS and fonts as the app, Chromium can emit tagged PDF, no new dependency | needs browsers in CI (already there for e2e); tag quality for screen readers not verified |
| Markdown-to-PDF library (pdfmake, jsPDF, md-to-pdf) | varies, not verified | no browser | weak or no tagging, separate layout code, new dependency audit |
| CI-built static PDFs | n/a | offline friendly, versioned | a hosting decision, not an alternative engine |
**Recommendation (default):** Playwright print of a static print page, built in CI, published per release and locale with the static app assets (same origin, so CSP and the PWA cache apply) at `/training/<locale>/<flow>.pdf`. The icon links with `target="_blank" rel="noopener"`. Offline/PWA: precache the PDFs of the current release if size allows, else cache on first open (sizes not measured).

## 5. Training icon component
`TrainingIcon` in `@/ui-kit`: prop `flowId`; an `IconButton` with tooltip that opens the hub at that flow, with a secondary "Open PDF" item. Real screens add only this component next to the flow heading and their `data-tour-id`s. Hidden when admin setting `training.icons.visible` is false (default true) or the flow has no guide. The hub is a lazy import.

## 6. Training hub
Route `/training` (lazy feature `training`, no imports from other features). Left sidebar lists features and flows (kit `TreeView`, generated index); the content area has the step-by-step or paginated toggle (remembered as a preference), "Open PDF" and "Open sandbox". Skip link, Esc returns to the previous route. The in-app view is the accessible primary, the PDF is secondary.

## 7. Sandbox (TRAINING SANDBOX)
- **Purpose:** the user creates test issues, projects and other sample objects with the real `@/ui-kit` components (and screen components that take data by props) against a local-only adapter (offline, own IndexedDB database) implementing the same ports as the API client (`src/platform/api`). A banner "TRAINING SANDBOX, nothing here is saved to your workspace" and a Reset button are always visible.
- **Storage, TTL 1 hour (the owner's number):** the real UI forbids `localStorage` (F26 RULE-1; `design-system.md` rule 5; Verified Dec 28 2026: no `localStorage` or `sessionStorage` use in draqen-ui main `src`, `scripts`, `tools`). The mock UI has the same rule (verified in draqen-mock-ui main: `src/noLocalStorage.test.js`, persistence through `src/store/kv.js`). If the owner wants localStorage: one module `sandbox/storage.js` is the only user and the rule test allows exactly that file; key prefix `dq:training:v1:`; versioned envelope `{v, createdAt, expiresAt, data}`; TTL checked on every read plus cleanup of expired keys when the hub opens; size cap (256 kB proposed, a guess) with a "sandbox full" message; Reset clears it. Decided (owner words 'yes use indexedDB', Dec 28 2026, B98-SANDBOXIDB1): IndexedDB, no rule change, not localStorage. Michael's reading, not owner words: the sandbox uses its OWN IndexedDB database (not a key prefix in the shared kv store) with the same envelope and TTL (TI-R1).
- **Reuse:** mock-ui pieces to study (not reviewed in depth): `src/mock-api/{issues,comments,labels,session}.js`, `src/store/kv.js`. They follow the mock data model, so the sandbox adapter must follow the real ports and generated API types.
- **Isolation:** the adapter lives in the lazy training chunk. Guards: a Biome restricted-import rule plus a test failing if anything outside `src/features/training/**` imports it, and a build check that its module id appears only in the training chunk. Real screens never see a sandbox flag; data arrives through the existing provider seam.
- **No real API calls:** the sandbox client throws on any request that is not served locally; a Playwright test asserts zero network requests during a sandbox session.

## 8. Content workflow and cost control
- **Definition of done for a UI unit that adds or changes a flow:** guide file written or updated, `data-tour-id`s on its key elements, screenshots regenerated (optional Playwright step), generated outputs refreshed, `check:training` green.
- Sessions write only the Markdown steps and the video script block; scripts do all formatting, PDF, JSON and storyboard. Sandbox seed data is shared across flows.
- **Freshness (`check:training`, CI):** fails when a guide or tour references a `data-tour-id` that no longer exists or generated files are stale; warns (heuristic) when a screen changed in a PR without a touched guide.
- **i18n:** guides per locale, fallback to English with an "English only" label; hub chrome strings in `locales/<lang>/training.json` (`check:i18n`).
- **A11y:** headings per step, alt text required for screenshots (generator fails without it), reduced motion, axe on hub and sandbox, PDF tagged where the tool supports it.

## 9. Order of work (uncounted working labels; estimates are planning guesses)
TOUR-core, TOUR-pilot, TRAINING-icon-component, TRAINING-content-pipeline, TRAINING-hub, TRAINING-sandbox, then guide content for create issue, project, status change, login/logout (when those screens exist). Hub and sandbox need the API ports from the contract artefact (QM-3).

## 10. Decisions (owner accepted all defaults Dec 28 2026, B98-TOURDEFAULTS1; open-decision table kept for reference)
| # | Question | Default |
|---|---|---|
| 1 | Sandbox storage | own IndexedDB database (Michael's reading), 1 h TTL envelope; localStorage only if the owner changes the rule |
| 2 | PDF approach | Playwright print, CI-built |
| 3 | PDF hosting | static app assets, per release and locale |
| 4 | Generated files | Index JSON, step JSON and storyboards committed and `--check`ed; PDFs CI-built and verified by the PDF job |
| 5 | Icons default | visible, admin setting to hide |
Not verified: mock-ui pieces in depth, PDF tag quality, service-worker precache cost.

## 11. Training data isolation (STRICT, owner rule Dec 28 2026)
Owner rule (B99-TRAINISOL1): training and tour material must not conflict with the real live product; no test or training data may be visible to the real UI; training and real data never mix, including through API sync, for end customers, members, admins, support and all other roles. Every UI unit with a sandbox part cites TI-R1..TI-R15 in its PR and tests. These are normative and testable.

| Id | Requirement | Test |
|---|---|---|
| TI-R1 | The sandbox uses its OWN IndexedDB database with a reserved name prefix (proposal `dq-training-`), not a key prefix inside the shared kv store. Real code never opens that name; real kv list, clear and reset-all never touch it; sandbox Reset never touches real keys. Scope: per user and workspace while a session exists, a fixed guest scope per device when there is none (reason: no cross-user reads on a shared browser). The name carries an opaque random or hashed suffix, never a raw user or workspace id, so `indexedDB.databases()` and devtools reveal nothing. Purged on logout, on forced logout (session expiry, a 401, logout from another tab), and for the guest scope on guest exit, after inactivity (15 minutes, a proposal) and by the 1 hour TTL. | Unit: database name has no user or workspace id; each purge trigger (logout, 401, expiry, other-tab logout, guest exit, inactivity) empties it; real kv never lists or clears it; lint: the name constant is imported only under `src/features/training/**`. |
| TI-R2 | Sandbox objects are never sent to the API, never enter the sync engine or its outbox, and never appear in any real list, search, count, notification, realtime event, audit entry or export, for any role; any local backup, import, export or download-my-data feature excludes the sandbox database (end customer, member, admin, support, agent). | Playwright and unit tests per surface and role (TI-R7). |
| TI-R3 | The sandbox adapter implements the same ports but is injected only inside the training route or context, with its OWN query cache and store instances; no singleton or context is shared with the real providers. Negative direction: the production entry and real chunks never import the sandbox module, and the real client never receives sandbox state. | Type or contract test on the provider seam; import-boundary lint; build test that the module id appears only in the training chunk; test that the two caches are distinct instances. |
| TI-R4 | Sandbox entities carry a marker and a visible TRAINING SANDBOX label. Ids use a reserved non-UUID prefix (proposal `trn_` plus a shape that is not a valid UUID; final prefix is a proposal). The guard sits in the TRANSPORT layer of the generated client, so it holds even if the sandbox adapter is not used: it refuses (and logs in dev) any request whose body, path or headers contain the prefix or a sandbox marker. The server rejecting non-UUID ids is the backstop. | Unit: transport refuses a create call built from sandbox form state; positive and negative cases for body, path, headers. |
| TI-R5 | TTL is 1 hour (owner's number), with cleanup of expired data on open and on Reset. | Unit with a fake clock. |
| TI-R6 | The sandbox works offline and with no session, needs no real credentials, and never reads real workspace data. Sample content is fixed seed data: fictional names, reserved or invalid domains (`example.invalid`, `example.test`), no real-looking personal data. Training PDFs, screenshots, tour images and video scripts are built from synthetic seed data only. | CI check that generators read no API and no tenant data (network blocked, seed-only inputs); CI lint on the seed files for names, domains and personal-data patterns. |
| TI-R7 | Playwright, run as a matrix over roles (customer, member, admin, support agent): creating a sandbox issue changes no real list or count and makes no network call to API routes; sandbox data is wiped on logout and never visible to another user on the same browser. Real sync conflict test: with a sandbox issue present, real sync and the outbox are unaffected. | Named specs per role, run in CI. |
| TI-R8 | The hub is available to all roles. Role simulation uses a fixed local role profile; it never fetches the real session, token or permissions and makes no authorisation call. No real authorisation decision is made from sandbox state. | Unit: auth helpers reject sandbox state; network-blocked per-role sandbox test. |
| TI-R9 | The kill switch and admin settings (tour, training icons, hub) apply without reloading real data. The kill switch makes hub and sandbox unreachable, and existing sandbox data is purged on the next open of the app. | Switch-off test: hub unreachable, sandbox database purged, real app unchanged. |
| TI-R10 | Service worker and PWA: the SW never caches sandbox state or sandbox-built content. Training PDFs and any precached training content are tenant-neutral (synthetic seed data, no tenant branding), so a shared device cannot leak across tenants. | SW test: no sandbox request or key is cached; PDF check for no tenant branding. |
| TI-R11 | Cross-tab: no BroadcastChannel, storage event or real cross-tab sync path carries sandbox events, and the real app ignores any training channel. | Two-tab Playwright test: sandbox change in tab A does not reach real state in tab B. |
| TI-R12 | Tour and training progress is real user data: step ids, completed and dismissed flags only, never sandbox payloads or ids. It may live in prefs and sync as a user preference, visible only to that user; which flows a user trained never appears in admin reports, the audit log, analytics or exports. Sandbox content never syncs. | Unit: progress schema rejects other fields; test that no report, audit, analytics or export path reads progress. |
| TI-R13 | Search, command palette and recents never index sandbox objects. Telemetry, analytics, error reports, logs and devtools state dumps never include sandbox state; sandbox events are tagged and dropped at the sink. | Unit on each index and on the sink drop; a test that a sandbox event reaches no sink. |
| TI-R14 | Manually captured screenshots and tour or step images come from the synthetic seed scenario only. | PR checklist item; CI check where possible that images under the training content folder are generated from the seed scenario. |
| TI-R15 | Offline and no-session behaviour: the sandbox opens and works with the network blocked and no session. | Playwright with network blocked and logged out. |
