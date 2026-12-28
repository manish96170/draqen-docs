---
id: ui-onboarding-tour
title: "UI: Product tour (onboarding) architecture"
audience: internal
status: proposed
features: [F26]
entitlement: none
verified_against: 2026-12-28
owner: UI lane
---
# UI: Product tour (onboarding) architecture

Status: proposed (plan, nothing built). Related: `shell.md`, `../design-system.md`, `../features/F26-ui-shell-sync-engine.md` (9.2 mount modes, ADR-016), `TRAINING-GUIDES.md`, `../build/PARALLEL-LANES.md` section 16 (default-and-switch). Unit labels here are **uncounted working labels**; no count or estimate changes.

## 1. Objective
A first-run guided tour of the real UI: spotlight on a real element, a tooltip card, a Next step or an action step that advances when the user does the real thing. It must never break the app, never leak into the host page, and cost nothing at boot.

## 2. Facts from the draqen-ui code (main, read Dec 28 2026)
| Topic | Fact | Where |
|---|---|---|
| Language | JavaScript with JSDoc types, checked by `tsc --noEmit -p jsconfig.json` (checkJs). Not TypeScript: wherever a spec says "TypeScript types", read "JSDoc typedefs checked by `npm run typecheck`". | `package.json`, `jsconfig.json` |
| Versions | React `^19`, react-aria-components 1.23.0, react-aria 3.54.0, Vite `^6`, Vitest `^3`, Playwright `^1.50`, Biome 2.6.12, Node >= 22 | `package.json` |
| Roots | `<draqen-app>` mounts React into an open shadow root (`mount=shadow`, auto when `embedded` and `attachShadow` exist) or into the element itself (`light`). One layer root `.dq-layer-root` hosts overlays. | `src/element/DraqenApp.js`, `src/element/mount-mode.js`, F26 9.2 |
| Styles | Nothing in `document.head`. Shadow: adoptedStyleSheets on the shadow root; light: a `<style>` inside the app root. Variants (`shadow`, `layered`, `plain`) come from the build-time `?dq` import. | `src/platform/shell/styles.js`, `tools/dq-css.mjs` |
| Overlays | Kit `Popover`/`Dialog`/`Tooltip`/`Toast` render into the layer root. React Aria `PortalProvider getContainer` points at the root container; `enableShadowDOM` is switched on in `rac-shadow.js`. | `src/ui-kit/primitives/modal-layer.jsx`, `src/platform/shell/rac-shadow.js`, `Providers.jsx` |
| Clipping | `.dq-root` has `isolation: isolate`; no `container-type` on `.dq-root` or the layer root (it would become the containing block of fixed overlays); shell regions use `overflow:auto`; fullscreen host uses `z-index: var(--draqen-fullscreen-z)`. The tour layer must live in the layer root, position `fixed`, above `--dq-z-*` tokens. | `src/platform/shell/shell.css`, `host.css` |
| Boot budget | Boot chunk 29.01 kB of 32 kB (about 3 kB headroom); first load budget 180 kB hard, 156 kB target. Tour and training code are lazy chunks outside boot, with their own `size-limit` entries. | `.size-limit.json`, `perf-budget.json`, UI `TODO.md` |
| Features | `src/features/<id>/feature.js` calls `defineFeature` (routes with `chunk: () => import()`, navItems, commands, shortcuts, `i18n: [ns]`). Biome `noRestrictedImports`: a feature imports only the `@/platform` and `@/ui-kit` barrels. `scripts/gen-feature-registry.mjs` generates the registry (`check:registry`). | `src/features/_example/feature.js`, `biome.json` |
| Storage | **No `localStorage`/`sessionStorage`**: F26 RULE-1 (features never read localStorage) and `design-system.md` rule 5. Persistent UI state goes through the `kv` store (`src/platform/shell/kv-adapter.js`) or prefs (F26-U22, prefs adapter; `/v1/me/prefs` backend is blocked, so a memory adapter with a "Saved (this session only)" label is used today). Verified Dec 28 2026: grep for `localStorage` and `sessionStorage` in draqen-ui main `src`, `scripts` and `tools` finds no use. | `design-system.md` line 37, `src/platform/prefs-ui/prefs-adapters.js` |
| i18n | Strings in `locales/<lang>/<ns>.json`, namespace declared in `feature.js`, `npm run check:i18n`. | `locales/en/*.json` |
| A11y | WCAG 2.2 AA, axe-core in tests, reduced-motion handled in kit CSS, kit IME helpers, F26 keyboard model (chords, focus return). Dialog `aria-label` across shadow roots is a parked follow-up. | F26 spec, `src/ui-kit/ime` |
| Existing spec | Only the `/onboarding` empty-workspace checklist (`shell.md` "Empty workspace", inventory row `Get started`) and an onboarding stagger rule (`design-system.md` 40 ms, max 5). No tour, coach mark or help-hub spec exists. | grep of `docs/` |

## 3. Library fit
| Option | Licence | Size (gzip, measured with esbuild, react external) | Fit |
|---|---|---|---|
| `@onboardjs/react` 1.0.0-rc.5 + `@onboardjs/core` 1.0.0-rc.4 | MIT | not measured (core unpacked 437 kB; pulls `p-queue`) | Step flow only (no positioning). Release candidate (1.0.0-rc), single-maintainer repo; React peer `^18 \|\| ^19`. Shadow DOM claims: not verified. Overkill for a linear step list and a pre-1.0 dependency in a hard-budgeted app. |
| `@floating-ui/react` 0.27.20 | MIT | about 15.6 kB (portal, focus manager, hooks) | React peer `>=17`; pulls `tabbable`. Duplicates React Aria overlay/focus. Shadow support exists but needs care: not verified in this repo. |
| `@floating-ui/dom` 1.8.1 | MIT | about 6.5 kB (`computePosition`, `flip`, `shift`, `offset`, `autoUpdate`) | Framework-free, handles shadow roots via composed offset parents (documented upstream, not verified here). Active (last publish Dec 18 2026). |
| React Aria `Popover` (already shipped) | Apache-2.0 | 0 kB new | Positions relative to a trigger element; fine for the card. It needs a React element trigger, not an arbitrary `data-tour-id` node found by query, so use it only if the target ref can be wrapped. |
| Own small state machine | ours | under 1 kB | Linear steps, branching by predicate, 40 lines. |

**Recommendation (Michael's default, not an owner answer):** own state machine on the platform (`tour-machine.js`, pure, unit-tested) + `@floating-ui/dom` only (about 6.5 kB, in the lazy tour chunk) for the card and spotlight rectangle with `autoUpdate`. Do not add `@onboardjs/*` (pre-1.0, flow features we do not need) or `@floating-ui/react` (duplicates React Aria). If React Aria `Popover` positions the card acceptably in the pilot, drop Floating UI too. Decision for the owner in section 11.
**Licence step:** adding any dependency needs `npm run gen:notices` (updates `THIRD-PARTY-NOTICES.md`, `check:notices` gates it) and a row in `DEPENDENCY-LICENCE-AUDIT.md` (MIT, shipped/runtime). A new runtime licence class other than permissive goes to the owner.

## 4. Architecture
```
feature tour.js (data) --> tour registry (lazy) --> tour machine (pure state)
                                               \-> TourLayer (React, in .dq-layer-root)
target lookup: root.querySelector('[data-tour-id="x"]') via the active root (shadow or light)
```
- **Headless core:** `tour-machine.js` holds `{tourId, stepIndex, status}`; no DOM. `TourLayer.jsx` renders mask, card and (optional) arrow. Positioning by `@floating-ui/dom` `computePosition` with `autoUpdate` (resize, scroll, ancestor scroll, layout shift).
- **Active root:** the layer gets the root the way the app does today (`boot-tree.jsx` passes the layer element as the `layerRoot` prop; the F26 spec names a `getLayerRoot` helper, which is not found in the code, so the tour needs a small accessor, to be built), never `document`. Queries use `root.querySelector`, so shadow and light behave the same. No `document.head` styles: the tour CSS joins the `?dq` pipeline and is injected with the app styles.
- **Spotlight mask:** one fixed element with an SVG path (full viewport minus a rounded rect around the target, padding token, `pointer-events: none` on the hole so action steps receive real clicks). Custom shape: a step may set `shape: 'rect' | 'pill' | 'circle'` and `padding`.
- **Tooltip card:** role `dialog`, non-modal (`aria-modal` false), labelled by the step title, described by the step body; buttons Back, Next/Skip, progress "2 of 5".
- **Target registry:** a step waits for its target with a `MutationObserver` on the root plus a timeout (default 4 s). On timeout the step is skipped with a telemetry event (no user error) when `optional: true`, else the tour pauses with a "Resume" chip.
- **Zero leakage:** no global listeners left after stop, no `document.body` nodes, no styles outside the root, no changes to host focus, `Escape` handled only while the tour owns focus.
- **Lazy chunk:** `import('@/platform/tour')` only after the first-run check passes (or the user starts it from the help menu). Boot adds one tiny gate (under 0.3 kB: read the preference, schedule the import in idle time).
- **Switches (B93 default-and-switch):** admin setting `tour.enabled` (default ON, first run only, registered in the settings registry, audited when flipped); user preference `tour.disabled` (default false); plus a kill switch via `tour.enabled=false` that skips the chunk import entirely. Both values tested.

## 5. Step registration
Each feature owns `src/features/<id>/tour.js`, plain data, imported lazily by the tour registry (a feature never imports the tour code):
```js
/** @type {import('@/platform').TourDef} */
export default {
  id: 'issues.create',
  when: { atom: 'issues.create', plan: 'any' },        // role, plan, entitlement predicate
  steps: [
    { target: 'issues.list.create-button', titleKey: 'tour.issues.create.title', bodyKey: 'tour.issues.create.body' },
    { target: 'issues.create.title-input', advanceOn: { event: 'input' }, bodyKey: '...' },
  ],
};
```
- Target ids use only `data-tour-id` attributes; naming `<feature>.<area>.<element>`, lowercase kebab segments; strings live in `locales/en/<ns>.json` like all UI text (`check:i18n`).
- **Test/lint guard (`check:tour`):** every `target` in a `tour.js` exists as `data-tour-id` in the same feature's source (static scan of `.jsx`), ids are unique across the repo, and no tour uses a CSS selector. Ids provided by shared kit components (for example a kit `SearchBar` or `IconButton` that sets the attribute from a prop) are found by scanning `src/ui-kit` as well; ids that exist only at runtime go on an explicit allowlist file (`tour-runtime-ids.json`) reviewed in the PR. Wired into `npm run lint`.
- Branching: a step may carry `when` and `next(ctx)`; unavailable branches are dropped before the tour starts, so progress shows the true count.

## 6. Interaction rules
| Rule | Detail |
|---|---|
| Passive step | User presses Next (button, `Enter` or `ArrowRight`). |
| Action step | `advanceOn` listens on the real target (`click`, `input`, `change`, or a store event name) and advances once; the hole is click-through. A "Skip step" button always exists. |
| Keyboard | Card is reachable by `Tab` (the tour moves focus to the card only on explicit start, not on every step, and restores focus on close). `Esc` closes (confirmation not needed; progress saved as dismissed). No hard focus trap: the app stays operable for action steps. |
| Screen reader | Card announces through a polite live region (to be built: the kit has no shared announcer today; `ReorderLiveRegion` in `SortableList` is drag-specific and not reusable as is): "Step 2 of 5: title". The target gets `aria-describedby` to the card while active. |
| Motion | Spotlight moves with a transition only when `prefers-reduced-motion: no-preference`; otherwise instant. |
| IME | Key handlers ignore events while composing (`isComposing`). |
| Persistence | Per-user preference (F26-U22 prefs store: `tour.completed[tourId]`, `tour.dismissed`). Fallback when prefs are unavailable: kv store (IndexedDB), then memory. Not `localStorage` (rule above). Persistence failures never block the app. |

## 7. Pilot flow (TOUR-pilot)
Three steps, on screens that exist: (1) sidebar "Create issue" button (passive), (2) top-bar search (passive), (3) user menu to Preferences (action step: advances on open). Used to prove shadow and light parity and the budget.

## 8. Checklist for UI sessions building a screen
- [ ] Add `data-tour-id="<feature>.<area>.<element>"` on the key actions of the screen (create, primary list, filters, detail header).
- [ ] If the flow is tourable, add or update `src/features/<id>/tour.js` and its strings.
- [ ] Write or update the training guide for the flow (`TRAINING-GUIDES.md`); `check:tour` and the freshness check pass.
- [ ] No feature code imports `@/platform/tour` internals; only attributes are added.

## 9. Failure isolation
- `TourLayer` sits in its own React error boundary; an error stops the tour, logs telemetry, renders nothing, and marks the tour dismissed for the session.
- The dynamic import is wrapped: chunk failure resolves to "no tour".
- Test: the app boots and `app.spec` passes with the tour chunk blocked (Playwright route abort) and with `tour.enabled=false`.
- The tour never writes to feature stores; `advanceOn` only observes.

## 10. Test plan
| Level | What |
|---|---|
| Unit (Vitest) | machine transitions, branching, wait-for-target timeout, `advanceOn` once, persistence fallbacks, `check:tour` fixtures |
| Component | card and mask render, positions with `autoUpdate` mocked, reduced motion, error boundary |
| Playwright | pilot flow in `mount=shadow` and `mount=light`; target inside a lazy route; Esc and Tab behaviour; chunk blocked |
| A11y | axe on the card and mask; keyboard-only run; announcer text |
| Budget | `size-limit` entry for the tour chunk (set to measured plus small headroom); boot unchanged within 0.3 kB |

Uncounted working labels: **TOUR-core** (machine, layer, registry, switches, `check:tour`; estimate about 2.5 session-days, a planning guess, not a work-unit) and **TOUR-pilot** (3 steps plus e2e; about 0.5 day, guess). They change no counts.

## 11. Open decisions (recommended default each)
| # | Question | Default |
|---|---|---|
| 1 | Library | Own machine + `@floating-ui/dom` |
| 2 | Tour default | ON for first run, admin and user switches |
| 3 | Persistence | prefs store, kv fallback, no localStorage |
| 4 | Tour content owner | each feature session, English first |
Not verified: shadow-DOM behaviour of `@floating-ui/dom` in this repo (prove in TOUR-pilot), `@onboardjs` shadow claims and gzip size.

## 12. Training data isolation (cross-reference)
The tour and any step that opens the sandbox obey the owner's STRICT rule TI-R1..TI-R15 in `TRAINING-GUIDES.md` section 11 (B99-TRAINISOL1). The tour reads only real UI structure through `data-tour-id` and never shows or stores training data in real views; tour state stays in the prefs store and kv fallback (never the sandbox namespace). The owner accepted the defaults in section 11 on Dec 28 2026 (B98-TOURDEFAULTS1).
