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
- **Purpose:** the user creates test issues, projects and other sample objects with the real `@/ui-kit` components (and screen components that take data by props) against an in-memory adapter implementing the same ports as the API client (`src/platform/api`). A banner "TRAINING SANDBOX, nothing here is saved to your workspace" and a Reset button are always visible.
- **Storage, TTL 1 hour (the owner's number):** the real UI forbids `localStorage` (F26 RULE-1; `design-system.md` rule 5; Verified Dec 28 2026: no `localStorage` or `sessionStorage` use in draqen-ui main `src`, `scripts`, `tools`). The mock UI has the same rule (verified in draqen-mock-ui main: `src/noLocalStorage.test.js`, persistence through `src/store/kv.js`). If the owner wants localStorage: one module `sandbox/storage.js` is the only user and the rule test allows exactly that file; key prefix `dq:training:v1:`; versioned envelope `{v, createdAt, expiresAt, data}`; TTL checked on every read plus cleanup of expired keys when the hub opens; size cap (256 kB proposed, a guess) with a "sandbox full" message; Reset clears it. Decided (owner, Dec 28 2026, B98-SANDBOXIDB1): the kv store (IndexedDB) with the same envelope and TTL, no rule change, not localStorage.
- **Reuse:** mock-ui pieces to study (not reviewed in depth): `src/mock-api/{issues,comments,labels,session}.js`, `src/store/kv.js`. They follow the mock data model, so the sandbox adapter must follow the real ports and generated API types.
- **Isolation:** the adapter lives in the lazy training chunk. Guards: a Biome restricted-import rule plus a test failing if anything outside `src/features/training/**` imports it, and a build check that its module id appears only in the training chunk. Real screens never see a sandbox flag; data arrives through the existing provider seam.
- **No real API calls:** the sandbox client throws on any non in-memory request; a Playwright test asserts zero network requests during a sandbox session.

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
| 1 | Sandbox storage | kv store (IndexedDB), 1 h TTL envelope; localStorage only if the owner changes the rule |
| 2 | PDF approach | Playwright print, CI-built |
| 3 | PDF hosting | static app assets, per release and locale |
| 4 | Generated files | Index JSON, step JSON and storyboards committed and `--check`ed; PDFs CI-built and verified by the PDF job |
| 5 | Icons default | visible, admin setting to hide |
Not verified: mock-ui pieces in depth, PDF tag quality, service-worker precache cost.

## 11. Training data isolation (STRICT, owner rule Dec 28 2026)
Owner rule (B99-TRAINISOL1): training and tour material must not conflict with the real live product; no test or training data may be visible to the real UI; training and real data never mix, including through API sync, for end customers, members, admins, support and all other roles. Every UI unit with a sandbox part cites TI-R1..TI-R9 in its PR and tests. These are normative and testable.

| Id | Requirement | Test |
|---|---|---|
| TI-R1 | Training and sandbox objects exist only in the training chunk's own IndexedDB database or kv namespace, with a distinct database name prefix that real code never opens and the real kv store never lists. | Unit: real kv `list` never returns a training key; lint: the prefix constant is imported only under `src/features/training/**`. |
| TI-R2 | They are never sent to the API, never enter the sync engine or its outbox, and never appear in any real list, search, count, notification, realtime event, audit entry or export, for any role (end customer, member, admin, support, agent). | Playwright and unit tests per surface and role (TI-R7). |
| TI-R3 | The sandbox API adapter implements the same ports but is injected only inside the training route or context. The production app providers can never receive it. | Type or contract test on the provider seam, plus an import-boundary lint and build test: the sandbox adapter module id appears only in the training chunk. |
| TI-R4 | Sandbox entities carry an unmistakable marker and a visible TRAINING SANDBOX label. Their ids use a reserved non-UUID prefix. The generated client or transport refuses, and logs in dev, any request that contains a sandbox id or is built from sandbox state. | Unit test on the transport guard (positive and negative cases). |
| TI-R5 | TTL is 1 hour (owner's number), with cleanup of expired data on open and on Reset. | Unit with a fake clock. |
| TI-R6 | The sandbox works offline and with no session, needs no real credentials, and never reads real workspace data. Nothing is copied from real data into it; sample content is fixed seed data. Training PDFs, screenshots and video scripts are built from synthetic seed data only. | CI check that the generators read no API and no real tenant data (network blocked, seed-only inputs). |
| TI-R7 | Playwright: creating a sandbox issue changes no real list or count, makes no network call to API routes, and survives logout and login without crossing. Real sync conflict test: with a sandbox issue present, real sync and the outbox are unaffected. | Named specs, run in CI. |
| TI-R8 | The training hub is available to all roles. What the sandbox lets a role do mirrors that role's permissions only as a simulation inside the sandbox; no real authorisation decision is ever made from sandbox state. | Unit: authorisation helpers never accept sandbox state; per-role sandbox test. |
| TI-R9 | The kill switch and the admin settings (tour, training icons, training hub) still apply and take effect without a reload of real data. | Switch off test: hub and sandbox unreachable, real app unchanged. |
