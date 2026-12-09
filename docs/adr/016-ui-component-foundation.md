# ADR-016: UI component foundation (React Aria Components + plain CSS) and native app route

Status: **Accepted** for decisions 1 to 4 (owner, Dec 9 2026, batch 56). The mount-mode policy in section 5 is **Accepted, pending device tests**: the cross-browser spike confirmed it; real-device checks remain.

Amends: ADR-003 (headless library line), `design-system.md` D-ds-1 and D-ds-13 and the headless-library row. Related: ADR-012 (sync engine), `ui/responsive-pwa.md`, `ui/shell.md`, F26.

## 1. Context
ADR-003 and design-system D-ds-1 said: own thin primitives plus `@floating-ui/dom`, no headless library (budget, and Shadow DOM focus defects in Radix/Ariakit). A Chromium shadow-root spike compared the real candidates against that rule and changed the answer for the component layer. The stack outside the component layer is unchanged.

## 2. Decisions (accepted)
1. **Component foundation: React Aria Components (RAC, Apache-2.0)**, styled with **plain CSS per component and our `--dq-*` tokens** (D-ds-13 unchanged). The earlier rule "own thin primitives only, no headless library" is amended. Rejected alternative: Radix plus our own focus trap.
2. **Tailwind and MUI are out.** Reasons (Chromium shadow-root spike):
   - Only RAC kept a dialog focus trap inside the shadow root. Radix, MUI and shadcn-style focus guards escape to `document.body`.
   - Tailwind v4 `@property` rules are ignored in shadow-root stylesheets, and `rem` follows the host font size.
   - Size (gz): MUI about +100 KB; RAC about +71 KB over React (67 KB); Radix about +38 KB.
3. **Native app route: PWA first, then Capacitor (iOS, Android) and Tauri 2 (Windows, macOS, Linux)**, each wrapping the standalone build. Native push uses APNs/FCM plugins in the wrappers; web push stays for the PWA. Store and signing costs are owner-queue items: Apple Developer Program, Google Play one-off registration fee, Windows code-signing certificate (amounts not recorded here; the owner confirms them before any store submission).
4. **Everything else is unchanged:** React 19; plain JavaScript + JSDoc (no TypeScript); Redux Toolkit, with RTK Query only for non-synced endpoints, plus the own sync engine and IndexedDB (ADR-012); the own router (about 4 KB); the feature registry (`draqen-ui` PR 4); **Module Federation stays rejected** (ADR-003 option D); multi-tab through Web Locks and BroadcastChannel as designed.

## 3. What stays ours
Tokens, themes, layer root and LayerManager, the DnD engine (SL1), the virtual list, charts, the router and the sync engine. RAC replaces the hand-built interactive primitives (dialog, popover, menu, select, combobox, tabs, tooltip, and similar), not the design system.

## 4. Implementation notes and risks (to review in the F26 and ui-kit units)
- RAC needs `enableShadowDOM()` (imported from a private `react-stately` path) and `UNSAFE_PortalProvider` with `getContainer` pointing at the layer root. **Pin the exact versions** and cover both with a test that fails on an upgrade that breaks them.
- RAC appends a live-announcer `div` to `document.body`, sets `aria-hidden` on the host's siblings while overlays are open, and injects one `style` tag into `document.head`. Review the embedded-mode implications (ADR-003 "no host side effects", the waiver list) before relying on it.
- Tooltip hover needs a manual check in the shadow root.
- Set the font stack on an inner wrapper: a host rule such as `* { font-family: ... !important }` inherits into shadow content.
- Do not put `container-type` on the portal container: it breaks `position: fixed` overlays.
- **Size budget:** about +71 KB gz is roughly 40% of the 180 KB first-load budget (D-ds-4). A budget review is needed: lazy-load widgets and import only used RAC components. The budget stays 180 KB until the owner changes it.

## 5. Mount-mode policy (ACCEPTED-PENDING-DEVICE-TESTS)
### Spike evidence
The same suite ran on Chromium 159, Firefox 159 and WebKit 27.2 (the Safari engine, not iOS WKWebView) in 6 variants: shadow with `adoptedStyleSheets`; shadow with a `<style>` fallback; light with `@layer` + `@scope`; light without `@scope` (prefix); light without `@layer`; light legacy. React Aria Components 1.23 was used. All checks passed: focus trap, Escape and focus return, click-outside, menu and combobox keyboard, tooltip, tabs, portal location, style isolation both ways against a hostile host, textarea, IME composition events, sticky and scroll, scroll lock, contenteditable, auto-mode resolution. Bundle: 139.3 KB gz for RAC widgets in either mode; the mode code is under 0.02 KB.

### Policy
- **Auto mode:** `embedded` attribute present and `attachShadow` available: open shadow root; otherwise light DOM. Standalone, Capacitor and Tauri default to light DOM.
- **Shadow styles:** `adoptedStyleSheets`, else `<style>` elements.
- **Light styles:** `@layer` only if `CSSLayerBlockRule` exists; `@scope` only if `CSSScopeRule` exists, else a `.dq-root` prefix. ALL declarations are `!important` (a layered `!important` beats an unlayered host `!important`), applied by a build-time PostCSS step, not runtime string replace.
- Never set `position`, `top` or `left` in our CSS (RAC positions overlays inline). Each component declares its full property set (safe against a host `all: unset`).
- **One mount mode per page** (`enableShadowDOM` is a global flag). Two apps in different modes are unsupported.
- Do not use `@property`, `container-type` on the portal container, or `:host-context`. Put the font stack on an inner wrapper.
- Selection code uses `getComposedRanges` where available (Chrome 137, Firefox 142, Safari 17), with a Chromium-only `shadowRoot.getSelection()` fallback.

### Known gotchas
- RAC appends a live-announcer div to `document.body` in both modes, sets `aria-hidden` on host siblings while overlays are open, and injects a head `<style>`.
- Focus return after Escape is asynchronous.
- The first tooltip hover after load does not show (warm-up quirk).

### Browser floors (inferred from caniuse and MDN; only current versions were run)
Safari and iOS 16.4+ (`adoptedStyleSheets`, `@layer`, container queries); Chrome and Android WebView 109+; Firefox ESR 115+. Below Safari 16.4, shadow works via `<style>`; light needs the no-`@layer` path (iOS 15.0 to 15.3).

### Manual device test list (owner queue)
- Real iOS WKWebView 16.4 to 18: keyboard and viewport, fixed overlays, focus, scroll lock, real CJK IME.
- Android WebView, old and current, with Gboard and autofill.
- Password managers.
- Tauri on WKWebView, WebView2 and WebKitGTK.
- VoiceOver and TalkBack behaviour with a shadow root.
- A real host page with CSP and `all: unset` on `*`.

ADR-003 (Shadow DOM for `<draqen-app>`) stands for embedded mode.

## 6. Consequences
- ADR-003 text about overlays and headless libraries is amended; the Shadow DOM decision itself is unchanged.
- `ui/responsive-pwa.md` PWA and push rows keep their scope; native wrappers are later work with no unit added by this ADR.
- No unit counts, sizes or rows change (1,259 units, 1,468.0 session-days).
