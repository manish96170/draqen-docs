# ADR-003: UI stack and embedding

Status: **Accepted** (Nov 20, owner: "take your picks"; it was binding since the Nov 17 build decisions and is now written down with its alternatives; the decision itself is unchanged).

Amended by ADR-016 (Dec 9 2026): the headless-library and overlay-primitives lines below are changed (React Aria Components replaces the own thin primitives). The Shadow DOM decision is unchanged; the mount-mode policy of ADR-016 section 5 is only proposed.

## Stack
React 19 + Redux Toolkit 2 (RTK Query for server cache and optimistic updates), plain JavaScript (JSDoc types optional, decided), Vite library build. API client generated from OpenAPI.

## Decision: Web Component with Shadow DOM
Ship `<draqen-app>` as a custom element. React 19 root is created inside its shadow root, so it works in any host: React 17 (our dashboard), Angular, Vue, plain HTML.

```html
<draqen-app api-url="..." workspace="..." route="/issues"></draqen-app>
```
```js
el.tokenProvider = async () => jwt;     // host sets properties/functions
el.addEventListener('draqen:navigate', ...);
```
Host loads the bundle lazily: `import('https://.../draqen-ui.js')` only for authorised users.

## Alternatives considered (added Nov 20; documents the comparison, does not change the decision)
Effort and risk are estimates. The decision of record is the Web Component with Shadow DOM above.

| Option | What it is | Style and DOM isolation | Host effort | Fit to the host dashboard (React 17) | Main risk |
|---|---|---|---|---|---|
| A. Web Component with Shadow DOM (decided) | `<draqen-app>` custom element, React 19 root in the open shadow root, tokens as custom properties | Host CSS cannot restyle the app and vice versa; host events retargeted | One tag plus attributes and events | Works next to React 17 with no shared React | Libraries that assume `document` (portals, focus trap, fonts, `rem` base), fixed by design-system 1.2, 1.5 and 6.14; text tokens anchored on `.dq-root` (N3) |
| B. iframe by default | App served as its own page, host embeds an iframe and talks with `postMessage` | Complete (separate document, CSP and storage per origin) | iframe element, sizing, auth and routing bridge, focus-trap shim for host modals | Easy; no shared React | Weaker UX: no shared scroll, focus and keyboard routing, host cannot place app popovers over its chrome, two origins for storage (the engine databases would be per iframe origin), extra bridge to maintain. Kept as an optional mode (post-launch, N2) |
| C. Light DOM with a lighter runtime | Same app mounted into a host `div`, CSS scoped by a prefix or CSS Modules, Preact or a smaller runtime | None beyond naming discipline | Smallest | Style leakage both ways, host `html { font-size: 62.5% }` and global resets reach the app | Cannot guarantee that a host stylesheet does not break the app; defeats the "any host" goal; smaller runtime saves bytes but loses React 19 ecosystem libraries |
| D. Micro-frontend federation | Module Federation or import maps share modules between host and app | None by itself | Build coupling with the host dashboard | Needs host build changes; React 17 vs 19 version mismatch | Tight coupling and shared-dependency drift; does not isolate CSS |

What the comparison shows: A gives isolation without a second document and keeps one codebase for embedded and standalone. B is the fallback for hosts that cannot take a custom element and is available later. C and D reduce isolation or couple builds, which the Nov 17 goal ("works in any host") rules out. Iframe-mode focus trap (`modal-open`/`modal-close` bridge messages with a host shim) is decided only if iframe mode ships.

## What Shadow DOM gives and does not give
- Gives: CSS and DOM encapsulation. Host styles cannot break us, ours cannot leak. Theming still works via CSS custom properties (`--draqen-*`) that cross the boundary.
- Does NOT give security isolation. Host JS can reach `el.shadowRoot` if open. It is not a sandbox.
- For real isolation (untrusted plugins, third-party hosts, strict CSP) use **iframe mode**: same bundle served from `/embed` on a separate origin, `postMessage` bridge for token and navigation. Shadow DOM is the default; iframe is a deployment option.

## Known gotchas (design for them now)
- Inject our CSS into the shadow root (Vite `?inline`); fonts are registered on the document with the `FontFace` API, not `@font-face` or injected `<style>` (design-system 1.5).
- Modals, popovers, tooltips, toasts must portal into the shadow root, not `document.body`. Overlays use React Aria Components with `UNSAFE_PortalProvider` pointing at the layer root, plus our own layer root and LayerManager (ADR-016; amends design-system D-ds-1); Radix and Ariakit are rejected.
- Focus management and keyboard shortcuts: handle `composedPath()`, avoid global listeners that ignore the shadow boundary.
- CSS-in-JS must target the shadow root; CSS strategy is design-system D-ds-13: plain CSS per component, no CSS Modules, no Tailwind, no CSS-in-JS runtime.
- Bundle ships its own React, so no version coupling with the host (cost: React 19 is about 66 KB gz of the 180 KB first-load budget, design-system 7.5).

## Host dashboard changes
Exclude the draqen chunk from service worker precache; runtime-cache it after first use.

## Also
Standalone mode (`index.html` rendering the same element) for dev and on-prem (L5).

## Amendment (integration pass, aligns with `design-system.md`; the design system wins on these points)
- **Token naming.** Internal design tokens are `--dq-*` (Discovery R2.3), declared in constructed stylesheets (design-system 1.3, 2.13) and never read from the host. The `--draqen-*` custom properties of this ADR remain as the documented **host input surface** only (9 `--draqen-*` properties plus the standard `color-scheme`, design-system 3.2: `--draqen-accent`, `--draqen-neutral-tint`, `--draqen-font-family`, `--draqen-radius-scale`, `--draqen-density`, `--draqen-bg-app`, `--draqen-fullscreen-z`, `--draqen-header-offset`, `--draqen-max-width`); they cross the Shadow DOM boundary and map into `--dq-*`. Any other host property is ignored.
- **Headless library.** Amended by ADR-016: **React Aria Components** with plain CSS per component and our tokens (it is the only candidate whose dialog focus trap stayed inside the shadow root in the spike). Own primitives remain for the layer root, LayerManager, DnD, virtual list and positioning where RAC does not cover them. Earlier text (Nov 20): the kit's own thin primitives plus `@floating-ui/dom`, because of the 180 KB budget (D-ds-4) and Shadow DOM focus defects; Radix/Ariakit as fallback.
- **Portal target.** Overlays portal into the *nearest layer root of the trigger*: an open modal `<dialog>` if there is one, else the `.dq-layer-root` inside the shadow root (native `popover`/top layer used when available). Never `document.body`.
- **Consumers.** F26 mounts the layer root and exposes `usePortalContainer()` as an alias of `getLayerRoot`; feature docs import only `@/ui-kit`.

## Amendment (Spike patch (Nov 19), S3 report 'Doc changes required', verified)
- The `<draqen-app>` shadow root is created with `mode: 'open'`. A closed root breaks ProseMirror selection handling on Safari/WebKit (prosemirror-view `deepActiveElement` cannot descend a closed root, so Delete, Shift-Arrow, double-click and bidi caret fail) and provides no security isolation. **Never `attachShadow({mode:'closed'})`.** When a handler must scope to the editor it reads the held `root.activeElement`; with an open root `composedPath()[0]` is the real inner element.
- Third-party libraries that inject global styles (TipTap `injectCSS`) are configured with `injectCSS: false` and their CSS is adopted into the root (adoptedStyleSheets with a `<style>` fallback; both paths pass on all three engines). Naive TipTap defaults append a `<style data-tiptap-style>` to the host `document.head` (fails in all browsers).
- The editor was verified inside the shadow root in Chromium 159, Firefox 159 and WebKit 27.2 (selection, IME composition (real in Chromium, synthetic elsewhere), clipboard, popovers, tables, hostile host CSS, typing latency delta vs light DOM < 1 ms median). Slot and light DOM fail the hostile-host-CSS case.
- Known observable globals (waiver wording): passive `document` `selectionchange` listeners (React 1, ProseMirror 2) and `window` `dragstart`/`dragend` listeners (one pair per TipTap paste rule), and `ShadowRoot.prototype.getSelection` defined by ProseMirror on engines lacking it. They are inert for the host. The strict "zero document-level listeners" criterion is waived for these.
- **iframe mode remains the fallback for untrusted hosts.** Limitation: a modal `<dialog>` inside the iframe inerts only the frame document, so focus is not trapped against the parent page (Tab reaches the host controls). Modal dialogs that hold an editor therefore live in the shadow root, never in an iframe.
- Open item: mount/unmount of an editor instance leaks about 130 listeners (and about 0.3 MB heap) per cycle, identical in light DOM and not fixed by `editor.destroy()`; tracked in F12-U17 (leak test) and F05-U29.

## Amendment (Modern web guidance audit, Nov 19)
- ARIA relationships (`aria-labelledby`, `aria-controls`, `aria-describedby`, `aria-activedescendant`) must resolve inside a single shadow root; the layer root and portals live inside the `<draqen-app>` shadow root. `:host-context()` is not used (Chromium only).
- The host surface is `part` attributes and `--draqen-*` custom properties only; `delegatesFocus` is verified in the F26 dialog/popover spike (F26-U46).
- Native `<dialog>` with `showModal()` inside the shadow root is the target for modals (stacked dialogs, `closedby` click-outside fallback, focus restore verified by F26-U46); iframe mode still cannot trap focus against the parent page.
- Strict-CSP hosts: Trusted Types in report-only mode; the allow-listed policy name is `draqen-sanitize` (see design-system 6.14 and ADR-007).
- Browser policy: Widely available features without fallback; Newly available only with a fallback; Limited availability progressive only (design-system D-ds-20).
