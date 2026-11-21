# Draqen design system (`src/ui-kit`) (draft v0.1)

Status: draft for review. Related: ADR-003 (Shadow DOM web component), ADR-007 (TipTap schema), ADR-009 (i18n), ADR-012 (sync engine, smoothness rules), `08-keyboard-shortcuts.md`, `15-performance-budget.md`, `13-ui-pages-inventory.md`, every file in `ui/`.

Goal: a fast, keyboard-first UI whose responsiveness is measured, not described: interaction < 100 ms, 60 fps scroll, INP < 100 ms, no layout jumps, focus never lost, no spinner for local data. This document is the contract between design and code. Feature docs in `ui/` reference components and tokens by the names used here.

Conventions: plain JavaScript + JSDoc, React 19 (`ref` is a normal prop, no `forwardRef`), CSS per component, no TypeScript, no Tailwind, no CSS-in-JS runtime. Text sizes and text-carrying control heights are `rem` tokens (D-ds-23, 6.14); other geometry (borders, radii, spacing grid) stays `px`. "gz" = gzip.

Conflicts between the ADRs and this document (resolved here; ADR-003 now carries the resolutions in its body):
| Topic | Source A | Source B | Resolution in this doc |
|---|---|---|---|
| Token prefix | ADR-003 says `--draqen-*` | Discovery R2.3 says `--dq-*` | Internal tokens are `--dq-*`. A small documented **host input surface** `--draqen-*` (9 properties plus the standard `color-scheme`, 3.2) maps into them. |
| Headless library | ADR-003 suggests Radix/Ariakit | Budget 180 KB gz first load, Shadow DOM focus bugs | Own thin primitives (section 4) + `@floating-ui/dom`, kept because CSS anchor positioning is Limited availability (not Firefox); revisit at Baseline (D-ds-14, 6.9). Radix/Ariakit are the fallback (D-ds-1). |
| Portal target | ADR-003: into shadow root | Native `<dialog>` modality makes outside inert | Portal into the *nearest layer root* (4.1), which can be a `<dialog>`. |
| View Transitions | ADR-012: use where supported | VT snapshots the whole document, stylesheet must be global | Only in fullscreen/standalone mode (6.2, D-ds-10); FLIP everywhere else. |

---

## 1. Architecture inside the Shadow DOM

### 1.1 Tree
```
<draqen-app>                       (host element, light DOM of the customer page)
  #shadow-root (open)
    adoptedStyleSheets: [reset, tokens, themeDefault, themeWorkspace, themeHost, themeUser, kit-core, ...lazy sheets]
    <div class="dq-root" data-theme data-contrast data-density data-motion dir lang>   container: dq-app
      <div class="dq-app">        shell, routes
      <div class="dq-layer-root" data-dq-layer-root>   portals: popovers, menus, tooltips, toasts, command menu
```
`dq-root` carries all state attributes, never the host element, so host CSS cannot flip our theme by accident.

### 1.2 No global leakage (rules)
1. No selector outside the shadow root. No `:root`, `body`, `html`, `document.documentElement` writes, except the three allowed document writes: (a) font registration through the `FontFace` API (1.5), (b) optional `meta theme-color` in standalone mode, (c) the View Transition stylesheet in fullscreen/standalone (6.2).
2. Host CSS reaches us only through inherited properties. The host reset is neutralised: `:host { all: initial; }` then we set `display`, `font`, `color`, `direction` ourselves.
3. No global event listeners except `window` `resize`/`online`/`offline`/`visibilitychange`; key handling uses the `KeymapProvider` on the root (ADR-003, `08-keyboard-shortcuts.md`). Pointer listeners during drag/resize are attached to the captured element, not `document`.
4. No `document.body` appends, no `document.getElementById`, no `document.activeElement` (it returns the host when focus is inside our shadow root). Use `root.activeElement` where `root = el.getRootNode()` (helper `getActiveElement(root)`).
5. No `localStorage`/`sessionStorage` use at all. Persistent client data lives only in the engine databases (F26 RULE-1, `browser-database.md`); UI state that must survive reload goes through `kv`/prefs.
6. IDs are generated with React `useId()` prefixed `dq-`; `aria-*` references stay inside one shadow root (ARIA id references do not cross shadow boundaries, so a label and its control must share a root; all of ours do).
7. Third-party code that touches `document` (ProseMirror selection, Floating UI) is wrapped and tested in the shadow harness (4.7).

### 1.3 How tokens cross the boundary
CSS custom properties inherit through the shadow boundary in both directions of cascade: host values flow in, ours stay inside.
- **In (host to us):** only the documented `--draqen-*` inputs (3.2) set on `<draqen-app>` or an ancestor. Everything else is ignored.
- **Inside:** all `--dq-*` are declared on `:host` in constructed stylesheets. Components only read semantic tokens (`--dq-bg-surface`), never primitive scale steps (`--dq-neutral-3`), except theme sheets themselves. A lint rule (`stylelint-declaration-strict-value` + custom regex) enforces it.
- **Out (us to host):** nothing. We do not set properties on ancestors. Events go out as `draqen:*` CustomEvents (`composed: true`, `bubbles: true`).
- **Slots / parts:** the app exposes `::part(root)` only. Host customisation is through tokens, not `::part` styling of internals.

### 1.4 Stylesheet loading (adoptedStyleSheets)
- Build: Vite compiles each `.css` with `?inline`; a tiny `sheets.js` creates a `CSSStyleSheet` per file with `replaceSync`, once per page (module singleton), and adopts the same objects into every `draqen-app` instance (shared memory, one parse).
- Order is fixed by `@layer` (declared first in `reset.css`): `@layer dq.reset, dq.tokens, dq.theme.default, dq.theme.workspace, dq.theme.host, dq.theme.user, dq.base, dq.components, dq.utilities;`.
- Theme change = `replaceSync` on the one theme sheet involved, no React render, no reload (preferences doc: "applied instantly via tokens").
- Lazy chunks (editor, charts, board...) export their sheet and call `adoptSheet(root, sheet)` before first paint of the component (inside the chunk's top-level, awaited by `React.lazy`), so there is no flash of unstyled content.
- Fallback for browsers without constructable stylesheets (Safari < 16.4): `<style>` elements with the same text, injected once per root. Same code path via `adoptSheet`.
- CSP: no inline `style` attributes for static values; dynamic values use CSS custom properties set through `element.style.setProperty` (CSP `style-src-attr` impact **to verify**; if the host CSP blocks it we fall back to adopted per-instance sheets, D-ds-2).

```js
// src/ui-kit/styles/sheets.js
const cache = new Map();
/** @param {string} key @param {string} css @returns {CSSStyleSheet} */
export function getSheet(key, css) {
  let s = cache.get(key);
  if (!s) { s = new CSSStyleSheet(); s.replaceSync(css); cache.set(key, s); }
  return s;
}
/** @param {ShadowRoot} root @param {CSSStyleSheet} sheet */
export function adoptSheet(root, sheet) {
  if (!root.adoptedStyleSheets.includes(sheet)) root.adoptedStyleSheets = [...root.adoptedStyleSheets, sheet];
}
```

### 1.5 Fonts
- `@font-face` does not work inside a shadow root in several engines, so fonts are registered on the document with the **`FontFace` API** (no `<style>` injection, friendlier to CSP; needs `font-src` for our asset origin).
- Family name is namespaced: **"Draqen Sans"** (Inter Variable subset: Latin, Latin-ext, Cyrillic, Greek; woff2, ~45 KB for Latin; other scripts load by `unicode-range` on demand) and **"Draqen Mono"** (optional, JetBrains Mono subset, loaded only when a code block or `Kbd` is first rendered). Collision with a host "Inter" is impossible.
- Idempotent: `registerFonts()` checks `document.fonts.check` / a module flag; several `<draqen-app>` instances register once.
- `font-display: swap` semantics via `new FontFace(name, src, { display: 'swap' })`. Preload `Latin` face with `fetch` + `FontFace` at module start (before React mounts) so first text paint usually has the real font; the fallback stack is metric-adjusted (`size-adjust`, `ascent-override` computed against Arial/system-ui at build, stored in tokens) to avoid layout shift.
- Stack: `--dq-font-sans: "Draqen Sans", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", sans-serif;` CJK/Arabic/Hebrew/Thai use system fonts (no web font), with `lang`-specific `font-family` additions (`"Noto Sans Arabic"` etc. are *not* bundled).
- Option `font-source="host"` (attribute): never register fonts, use the host's `font-family` via `inherit`. Option `font-source="system"`: system-ui only (on-prem, zero font bytes).
- Rem trap (decided Nov 20, N3 b): `rem` inside a shadow root resolves against the host's `<html>` font-size, and hosts that set `html { font-size: 62.5% }` would shrink every `rem` text token (and `:host { all: initial }` resets `font-size` to `medium`). **The text tokens are anchored on `.dq-root`:** the reset gives `.dq-root` a `font-size` of `1rem`-equivalent taken from the browser default (`medium`, the user's text size), and every `--dq-text-*` token is defined in `em` relative to `.dq-root` and declared on `.dq-root` only, so a host root size does not change them while user text zoom still does (D-ds-23 holds: text follows the user's text scale). Lint rule: no `em` font-size inside nested components (only `var(--dq-text-*)`). The shadow-DOM harness (4.7) runs a 62.5% host fixture. Text size pref `font_size` (`small`, `medium`, `large`, `user_prefs` CHECK in `data-model/03`, no schema change) sets `--dq-font-scale` to 0.875 / 1 / 1.125; the 1.25 step is dropped (browser zoom covers larger text). `--dq-row-h` and `--dq-control-h` multiply by `--dq-font-scale` so large text does not clip virtual rows (VirtualList reads the value on scale change).

### 1.6 Events and keyboard across the boundary
- Handlers read `event.composedPath()[0]` for the real target (retargeting hides it for host listeners).
- Focus and keyboard scope: single-letter shortcuts fire only when `root.activeElement` is inside `dq-root` and not in an input/contenteditable/`[role=textbox|combobox|searchbox]` (unless binding marked `worksInEditor`).
- `Esc` order: layer stack top first (tooltip, popover/menu, dialog/peek), then clear selection, then nothing. One `LayerManager` owns the order (4.1).

---

## 2. Design tokens

All tokens are CSS custom properties `--dq-<group>-<name>`. Source of truth: `src/ui-kit/tokens/tokens.json` (plain JSON, generated into CSS by `scripts/build-tokens.js`, which also produces the contrast report and the docs table). Hex shown is the shipped default; derived scales for branding use OKLCH (3.3).

### 2.1 Colour scales (primitives, only read by theme sheets)
Neutral (slight cool tint). 12 steps, intent: 1 app bg, 2 subtle bg, 3 element bg, 4 hover, 5 active, 6 subtle border, 7 border, 8 strong border / focus-adjacent, 9 solid (placeholder-level), 10 solid hover / disabled text, 11 secondary text, 12 primary text.

| Step | Light | Dark |
|---|---|---|
| neutral-1 | #FCFCFD | #0F1011 |
| neutral-2 | #F7F8F9 | #141517 |
| neutral-3 | #F0F1F3 | #1B1C1F |
| neutral-4 | #E8EAED | #212326 |
| neutral-5 | #E1E3E7 | #272A2D |
| neutral-6 | #D8DBE0 | #2E3135 |
| neutral-7 | #C9CDD3 | #3A3E43 |
| neutral-8 | #AEB3BB | #4B5057 |
| neutral-9 | #8A9099 | #6B7178 |
| neutral-10 | #7C828B | #7A8088 |
| neutral-11 | #5B616A | #A6ABB2 |
| neutral-12 | #1D2024 | #EDEEF0 |

Accent (default "Draqen indigo"; replaced by branding, 3.3). Step 9 is the solid fill; white text on it is >= 4.5:1.

| Step | Light | Dark |
|---|---|---|
| accent-1 | #FBFBFF | #11121A |
| accent-2 | #F5F6FF | #161824 |
| accent-3 | #EEF0FF | #1D2038 |
| accent-4 | #E6E9FF | #232749 |
| accent-5 | #E0E4FF | #2A2F58 |
| accent-6 | #D0D6FF | #343A6A |
| accent-7 | #BFC6FF | #424A82 |
| accent-8 | #A3ACF7 | #5560A6 |
| accent-9 | #5E6AD2 | #5E6AD2 |
| accent-10 | #5260C8 | #6C78E0 |
| accent-11 | #4350B5 | #A5ADFF |
| accent-12 | #232A63 | #DCE0FF |

Feedback hues (3 steps each; full 12-step ramps are generated the same way as accent):

| Role | solid (9) light / dark | subtle bg (3) light / dark | text (11) light / dark |
|---|---|---|---|
| success | #30A46C / #3DB27B | #E6F6EE / #112A1F | #1F7A4F / #6FD6A4 |
| warning | #F5A524 / #F2B01E | #FFF4DC / #2E2308 | #8A5A00 / #F5C451 |
| danger | #D13438 / #D13438 | #FFECEC / #331618 | #C62A2F / #FF8B8F |
| info | = accent | = accent-3 | = accent-11 |

**Corrected palette values (N19 c, Nov 20).** Contrast computed against white (light) from the earlier values: danger-9 `#E5484D` with white text 3.9:1 (text needs 4.5:1), status triage `#E2873B` 2.7:1, started `#D9960B` 2.5:1, warning-9 `#F5A524` 2.0:1, chart yellow `#F2B01E` 1.9:1 (non-text marks need 3:1). The mock (`draqen-mock-ui/src/tokens/primitives.css`) already corrected one value: **`--dq-danger-9: #D13438`** (4.9:1 with white text), adopted above in both modes. The mock did not correct the others; the proposed replacements below are computed to reach 3:1 against white and are **proposals until `scripts/check-contrast.js` passes on them in CI** (the generated `tokens.json` is the only place hex values live; this prose is a snapshot):

| Token | Spec value (light) | Mock value | Proposed (3:1 on white) |
|---|---|---|---|
| `--dq-danger-9` | #E5484D | **#D13438** (adopted) | n/a |
| `--dq-status-triage` | #E2873B | #E2873B | #DF7925 |
| `--dq-status-started` | #D9960B | #D9960B | #C6890A |
| `--dq-warning-9` | #F5A524 | #F5A524 | #D08409 (solid glyphs; subtle backgrounds unchanged) |
| chart yellow | #F2B01E | n/a | not a status colour: replaced by the final 8-colour chart palette of 2.4 (series 2 is #E1760F); the N19 chart values #C2890B, #0DA1BD, #F7660D are superseded |

The generated palette runs the pair list in CI (unit F26-U05, `contrast-pairs.json`): every text/background and glyph/background pair in light, dark and high contrast fails the build below 4.5:1 (text) or 3:1 (non-text). The hex tables in prose are removed once `tokens.json` is generated (they are kept here only until then).

### 2.2 Semantic roles (what components read)
| Token | Light | Dark | Use |
|---|---|---|---|
| `--dq-bg-app` | neutral-1 | neutral-1 | page behind everything |
| `--dq-bg-sidebar` | neutral-2 | neutral-2 | sidebar, panels |
| `--dq-bg-surface` | #FFFFFF | neutral-2 | main content cards, list |
| `--dq-bg-raised` | #FFFFFF | neutral-3 | popovers, menus, dialogs |
| `--dq-bg-sunken` | neutral-2 | neutral-1 | inputs wells, code blocks |
| `--dq-bg-hover` | neutral-3 | neutral-3 | row/menu hover |
| `--dq-bg-active` | neutral-4 | neutral-4 | pressed |
| `--dq-bg-selected` | accent-3 | accent-3 | selected row, current nav |
| `--dq-bg-scrim` | rgb(16 17 20 / .40) | rgb(0 0 0 / .60) | dialog backdrop |
| `--dq-border-subtle` | neutral-5 | neutral-5 | dividers in lists |
| `--dq-border-default` | neutral-6 | neutral-6 | control borders |
| `--dq-border-strong` | neutral-8 | neutral-8 | hover borders, 3:1 non-text |
| `--dq-text-primary` | neutral-12 | neutral-12 | body, titles |
| `--dq-text-secondary` | neutral-11 | neutral-11 | metadata |
| `--dq-text-tertiary` | neutral-10 | neutral-10 | placeholder, disabled (decorative only, never sole content) |
| `--dq-text-on-accent` | #FFFFFF | #FFFFFF | on `accent-solid` |
| `--dq-text-link` | accent-11 | accent-11 | links (underline by pref/always in prose) |
| `--dq-accent-solid` | accent-9 | accent-9 | primary button, focus |
| `--dq-accent-solid-hover` | accent-10 | accent-10 | hover |
| `--dq-accent-subtle` | accent-3 | accent-3 | tinted bg |
| `--dq-accent-text` | accent-11 | accent-11 | accent text on bg |
| `--dq-focus-ring` | accent-9 | accent-11 | 2 px outline (see 2.9) |
| `--dq-danger-solid/-subtle/-text` | danger 9/3/11 | same | destructive |
| `--dq-success-*`, `--dq-warning-*`, `--dq-info-*` | same pattern | | |
| `--dq-internal-bg/-border/-text` | warning 3/7/11 | warning 3/7/11 | **internal comment** surface (Composer, 5.28) |

### 2.3 High-contrast mode (`data-contrast="more"`)
Activated by `prefers-contrast: more` (when pref = system), user pref "High contrast", or host. Combines with light or dark. Overrides only:
| Token | HC light | HC dark |
|---|---|---|
| `--dq-text-primary` | #000000 | #FFFFFF |
| `--dq-text-secondary` | #2B2F33 | #E4E6E8 |
| `--dq-text-tertiary` | #4A4F55 | #C2C6CB |
| `--dq-border-default` | #5B616A | #A6ABB2 |
| `--dq-border-subtle` | #8A9099 | #6B7178 |
| `--dq-border-strong` | #1D2024 | #EDEEF0 |
| `--dq-accent-solid` | #3B46A8 | #8C97FF (text-on-accent #0F1011) |
| `--dq-bg-hover/active` | add 2 px inset outline in addition to tint |  |
| `--dq-focus-ring` | #000000 + 2 px white halo | #FFFFFF + 2 px black halo |
Rules: no alpha-blended text or borders; every control gets a visible border; selected state adds a 3 px start-edge bar plus tint (not tint alone); `forced-colors: active` (Windows) is respected: we use `forced-color-adjust: auto`, system colours (`CanvasText`, `Highlight`) for borders/focus in that media query, SVG icons use `currentColor`, no background-image-only meaning.

### 2.4 Status, priority, label, SLA colour rules
Colour is never the only carrier of meaning (WCAG 1.4.1): every status, priority and SLA state has a distinct **shape** and an accessible **name**.

**Status** (per issue status; category fixed by workflow, colour per status chosen by admin, default by category). Icon is a 14 px circle glyph:
| Category | Shape | Default colour token | Light | Dark |
|---|---|---|---|---|
| triage | circle with inner dot, dashed outline | `--dq-status-triage` | #E2873B | #F0974A |
| backlog | dashed circle | `--dq-status-backlog` | neutral-9 | neutral-9 |
| unstarted | empty circle | `--dq-status-unstarted` | neutral-10 | neutral-10 |
| started | pie fill 25/50/75 % by order inside the category | `--dq-status-started` | #D9960B | #F2B01E |
| completed | filled circle with check | `--dq-status-completed` | #30A46C | #3DB27B |
| canceled | filled circle with x | `--dq-status-canceled` | neutral-9 | neutral-9 |
Admin colour override is a hex; the renderer computes the on-surface colour so the 14 px glyph keeps >= 3:1 against `--dq-bg-surface` (auto-darken in light, auto-lighten in dark; admin sees a warning in the editor).

**Priority** (fixed 5 levels, names localisable): icon encodes level (urgent = rounded square with "!", high = 3 bars, medium = 2 bars, low = 1 bar, none = 3 dashes). Colour: urgent `--dq-danger-solid`; high/medium/low `--dq-text-secondary` (bars filled vs outlined do the work); none `--dq-text-tertiary`. Tokens `--dq-priority-urgent|high|medium|low|none` allow branding without losing shape.

**Labels:** stored as hex. Default chip = neutral text + coloured dot (dot >= 3:1 enforced at save, else auto-adjusted). Tinted chip variant (used in customer-facing and charts): background = colour at 14 % (light) / 20 % (dark) over surface, text = colour darkened/lightened in OKLCH to L 0.42 (light) / 0.82 (dark), border = colour at 30 %; contrast of text on bg verified at render by `ensureContrast(fg, bg, 4.5)`. Palette offered in picker: 12 hues (red #E5484D, orange #F76B15, amber #F2B01E, lime #8DB41C, green #30A46C, teal #12A594, cyan #0DA5C2, blue #3E8AF0, indigo #5E6AD2, violet #8E4EC6, pink #D6409F, gray #8A9099) plus custom hex.

**SLA / health:** ok = success + clock icon, warning = warning + clock with dot, breached = danger + clock with "!"; text always shows remaining time ("2h 10m left", "Breached 15m ago"). Project health: on track (success, check), at risk (warning, triangle), off track (danger, octagon).

**Avatar fallback colours:** 12 hues hashed from user id, fixed saturation and lightness so white initials hold 4.5:1 (L 0.50, C 0.13 in OKLCH).

**Chart categorical palette** (8 series; light and dark share the values; every mark needs >= 3:1 on both `#FFFFFF` and `#141517`, checked by `scripts/check-contrast.js` in CI, F26-U05). Revised twice on Nov 20: first for contrast (N19, after spike SL2), then for colour-blind distinguishability (owner: "darker light-theme variants and colour-blind safe"). Contrast by `tools/chart-palette/contrast.py` (recomputed with a WCAG script on Nov 20, values below match), colour-blind simulation (Machado 2009, severity 1.0) and CIEDE2000 by `tools/chart-palette/cvd.py` (the search is reproducible, fixed seed, hue of each series kept within 20 degrees of its family):

| Series | Name | Original | N19 (superseded) | **Final** | on white | on dark `#141517` |
|---|---|---|---|---|---|---|
| 1 | periwinkle | #5E6AD2 | #5E6AD2 | **#6D86CD** | 3.53 | 5.17 |
| 2 | orange | #F2B01E | #C2890B | **#E1760F** | 3.09 | 5.92 |
| 3 | green | #30A46C | #30A46C | **#2AA775** | 3.05 | 5.99 |
| 4 | crimson | #E5484D | #E5484D | **#BA2B57** | 5.88 | 3.11 |
| 5 | deep teal | #0DA5C2 | #0DA1BD | **#266D8B** | 5.76 | 3.17 |
| 6 | violet | #8E4EC6 | #8E4EC6 | **#8525F2** | 5.93 | 3.08 |
| 7 | red | #F76B15 | #F7660D | **#D31B0C** | 5.34 | 3.42 |
| 8 | gray | #8A9099 | #8A9099 | **#8A9099** | 3.22 | 5.68 |

Measured minimum pairwise colour difference (CIEDE2000) over the closest pair: normal vision 15.6, deuteranopia 12.5, protanopia 14.1, tritanopia 12.2. The earlier palette had 1.7 (deuteranopia, indigo vs violet) and 5.4 (protanopia); the N19 version still had 1.7. A difference of about 10 or more is treated as reliably distinguishable. Minimum contrast: 3.05 on white and 3.08 on dark. All eight are non-text marks (lines, bars, areas, markers), so the 3:1 non-text rule applies, not 4.5:1; series 1, 2, 3 and 8 are below 4.5:1 on white and series 4, 5, 6, 7 are below 4.5:1 on dark, so they must never be used as text colour: any chart text (labels, legend text, values) uses `--dq-text-*` tokens, and a label inside a fill uses `ensureContrast(fg, bg, 4.5)`. Simulation is not a replacement for a human check (see the manual checklist in `spikes/reports/SL2-report.md` addendum). **Colour is still never the only channel:** every series also gets a distinct marker shape and dash pattern (section 5.35), and stacked fills get a pattern or a direct end label; this redundancy is mandatory. The label picker palette above keeps its 12 hues: its dot is auto-adjusted to >= 3:1 at save.

### 2.5 Spacing (4 px base)
| Token | px | Token | px |
|---|---|---|---|
| `--dq-space-0` | 0 | `--dq-space-7` | 24 |
| `--dq-space-1` | 2 | `--dq-space-8` | 32 |
| `--dq-space-2` | 4 | `--dq-space-9` | 40 |
| `--dq-space-3` | 6 | `--dq-space-10` | 48 |
| `--dq-space-4` | 8 | `--dq-space-11` | 64 |
| `--dq-space-5` | 12 | `--dq-space-12` | 96 |
| `--dq-space-6` | 16 | | |
Rules: components use density variables (2.8) for their own height and padding and `--dq-space-*` for gaps between children; no magic numbers.

### 2.6 Typography
Base size is 13 px (compact) / 14 px (comfortable) times `--dq-font-scale`. **Tokens are defined in `rem` (px column below is the 16 px root equivalent, e.g. 13 px = 0.8125 rem), see 6.14.** Line heights are unitless-multiples chosen so rows land on the 4 px grid. Feature settings: `"cv11", "ss03"` off by default; `font-variant-numeric: tabular-nums` on counters, dates, SLA timers, table numerics.
| Token | Size (px, scale 1) | Line height | Weight | Use |
|---|---|---|---|---|
| `--dq-text-2xs` | 11 | 16 | 500 | kbd hints, badges |
| `--dq-text-xs` | 12 | 16 | 450 | metadata, chips, column headers |
| `--dq-text-sm` | 13 | 20 | 450 | **default body, rows, controls (compact)** |
| `--dq-text-md` | 14 | 20 | 450 | body (comfortable), property values |
| `--dq-text-lg` | 16 | 24 | 500 | section titles, comment text in prose |
| `--dq-text-xl` | 20 | 28 | 600 | page titles, issue title in peek |
| `--dq-text-2xl` | 24 | 32 | 600 | issue title full page, dashboard KPI |
| `--dq-text-3xl` | 32 | 40 | 650 | empty-state hero, TV mode KPI (scaled up in TV mode x1.5) |
Mono: 12/18 (`--dq-text-code`). Letter-spacing: -0.005em at xl+, 0 elsewhere. Max line length for prose (editor, KB): 72ch.

### 2.7 Radii and borders
| Token | px | Use |
|---|---|---|
| `--dq-radius-xs` | 2 | kbd, tiny chips |
| `--dq-radius-sm` | 4 | checkbox, chips |
| `--dq-radius-md` | 6 | **default control** (buttons, inputs, rows hover) |
| `--dq-radius-lg` | 8 | cards, popovers, menus |
| `--dq-radius-xl` | 12 | dialogs, sheets |
| `--dq-radius-full` | 9999 | avatars, pills, switch |
Branding may scale all radii by `--dq-radius-scale` (0 = square, 1 default, 1.5 soft); `calc(6px * var(--dq-radius-scale))`. Borders: 1 px (`--dq-border-width`, HC: 1.5 px). Use `box-shadow: inset 0 0 0 1px` for control outlines (no layout shift on hover).

### 2.8 Density and sizing (compact / comfortable)
`data-density="compact|comfortable"` on `dq-root`. The px values in this table are 16 px-root equivalents; text-carrying sizes ship as `rem` (6.14). Default compact for staff, comfortable for customer members (R11.4). Coarse pointers (`pointer: coarse`) force the comfortable column *and* a 44 px hit area via `--dq-hit-min`.
| Token | Compact | Comfortable | Use |
|---|---|---|---|
| `--dq-font-size` | 13 | 14 | body |
| `--dq-row-h` | 32 | 40 | list/table row (fixed, virtualisation relies on it) |
| `--dq-row-h-sm` | 28 | 32 | sub-rows, menu items, picker items |
| `--dq-control-h` | 28 | 32 | button, input, select, trigger |
| `--dq-control-h-sm` | 24 | 28 | chips, icon buttons small |
| `--dq-control-h-lg` | 36 | 40 | dialog primary actions |
| `--dq-pad-x` | 8 | 12 | control horizontal padding |
| `--dq-gap` | 6 | 8 | gap between inline items |
| `--dq-section-gap` | 16 | 24 | between page sections |
| `--dq-card-h` | 64 | 80 | board card compact content |
| `--dq-icon` | 16 | 16 | default icon (14 inside chips) |
| `--dq-hit-min` | 24 (WCAG 2.5.8) | 24 | min pointer target; 44 when `pointer: coarse` |
| `--dq-sidebar-w` | 244 | 256 | default sidebar width |
| `--dq-sidebar-rail-w` | 52 | 56 | collapsed rail |
Row heights are exactly these values; any component that renders inside a virtualised row must not exceed `--dq-row-h`.

### 2.9 Focus ring and selection
`:focus-visible { outline: 2px solid var(--dq-focus-ring); outline-offset: 2px; }` For controls with a border the ring replaces the border colour and adds a 2 px outer ring (`box-shadow: 0 0 0 2px var(--dq-bg-surface), 0 0 0 4px var(--dq-focus-ring)`). Ring has >= 3:1 against both the control and the surface (checked by tokens build). Rows use an inset 2 px ring so virtualised clipping never hides it. Pref `focus_ring` (`user_prefs` CHECK, `data-model/03`): `default` | `strong` (3 px two-tone ring).

### 2.10 Elevation
| Token | Light | Dark (borders do most work) | Use |
|---|---|---|---|
| `--dq-shadow-0` | none | none | flat |
| `--dq-shadow-1` | 0 1px 2px rgb(16 17 20 / .06) | 0 0 0 1px neutral-6 | cards, controls |
| `--dq-shadow-2` | 0 4px 12px rgb(16 17 20 / .10), 0 0 0 1px neutral-5 | 0 4px 16px rgb(0 0 0 / .45), 0 0 0 1px neutral-6 | popovers, menus, tooltips |
| `--dq-shadow-3` | 0 12px 32px rgb(16 17 20 / .16), 0 0 0 1px neutral-5 | 0 12px 40px rgb(0 0 0 / .55), 0 0 0 1px neutral-6 | dialogs, command menu |
| `--dq-shadow-4` | 0 24px 64px rgb(16 17 20 / .22) | 0 24px 72px rgb(0 0 0 / .65) | sheets over fullscreen (rare) |
Shadows are static (never animated; animate opacity/transform of the shadowed element instead). Peek panel uses `--dq-shadow-2` on its start edge only.

### 2.11 Motion
| Token | Value | Use |
|---|---|---|
| `--dq-dur-instant` | 0 ms | state flips (hover colour uses 80) |
| `--dq-dur-fast` | 80 ms | hover/press colour, checkbox, tooltip hide |
| `--dq-dur-base` | 140 ms | popover/menu/tooltip show, toast out (ADR-012: 120-180) |
| `--dq-dur-slow` | 180 ms | peek panel, dialog, sheet, toast in |
| `--dq-dur-layout` | 200 ms | reorder, collapse, sidebar width (ADR-012: 200) |
| `--dq-dur-page` | 280 ms | route/VT morph, onboarding only |
| `--dq-ease-standard` | cubic-bezier(.2, 0, 0, 1) | most transitions |
| `--dq-ease-out` | cubic-bezier(.16, 1, .3, 1) | entering (decelerate) |
| `--dq-ease-in` | cubic-bezier(.4, 0, 1, 1) | leaving (accelerate) |
| `--dq-ease-spring` | `linear(0, .55, .93, 1.05, 1.02, 1)` (approximation; fallback `--dq-ease-out`) | drop settle, toggle thumb |
Rules: only `transform` and `opacity` (plus `background-color`/`color` at 80 ms) are animated; never `width/height/top/left/margin` (exception: disclosure uses `grid-template-rows: 0fr -> 1fr`, <= 200 ms, small content only); exits are ~25 % faster than enters; nothing animates while a virtualised list scrolls; one running animation per element; `will-change` is set only for the duration of an animation, then removed.

### 2.12 Z-index layers
Own stacking context: `dq-root { isolation: isolate; }` so our numbers never fight the host. Fullscreen mode lifts the host element itself (6.1).
| Token | Value | Layer |
|---|---|---|
| `--dq-z-base` | 0 | content |
| `--dq-z-sticky` | 10 | sticky headers, table header, group headers |
| `--dq-z-sidebar` | 20 | sidebar (overlay on tablet/phone: 150) |
| `--dq-z-topbar` | 30 | top bar |
| `--dq-z-panel` | 100 | peek panel, details panel |
| `--dq-z-sidebar-overlay` | 150 | drawer sidebar on phone/tablet |
| `--dq-z-popover` | 300 | popovers, pickers, menus |
| `--dq-z-dialog` | 400 | dialogs, sheets (max 2 stacked, ADR-012) |
| `--dq-z-command` | 450 | command menu (above dialogs) |
| `--dq-z-toast` | 500 | toasts |
| `--dq-z-tooltip` | 600 | tooltips |
| `--dq-z-drag` | 700 | drag overlay |
When native top-layer (`popover`, `<dialog>`) is used, DOM order of showing decides stacking; the numbers are the fallback and the in-stack order for non-top-layer browsers.

### 2.13 Example: token declarations
```css
/* tokens/semantic.css */
@layer dq.tokens {
  :host {
    --dq-font-sans: "Draqen Sans", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", sans-serif;
    --dq-font-scale: 1;
    --dq-radius-scale: 1;
    --dq-radius-md: calc(6px * var(--dq-radius-scale));
    --dq-ease-standard: cubic-bezier(.2, 0, 0, 1);
    --dq-ease-out: cubic-bezier(.16, 1, .3, 1);
    --dq-dur-fast: 80ms; --dq-dur-base: 140ms; --dq-dur-slow: 180ms; --dq-dur-layout: 200ms;
  }
  .dq-root[data-density="compact"]     { --dq-font-size: 0.8125rem; --dq-row-h: 32px; --dq-control-h: 28px; --dq-pad-x: 8px; --dq-gap: 6px; }
  .dq-root[data-density="comfortable"] { --dq-font-size: 0.875rem; --dq-row-h: 40px; --dq-control-h: 32px; --dq-pad-x: 12px; --dq-gap: 8px; }
  @media (pointer: coarse) { .dq-root { --dq-hit-min: 44px; --dq-control-h: max(var(--dq-control-h), 44px); } }

  .dq-root[data-theme="light"] {
    color-scheme: light;
    --dq-bg-app: var(--dq-neutral-1);  --dq-bg-surface: #fff;  --dq-bg-raised: #fff;
    --dq-text-primary: var(--dq-neutral-12); --dq-text-secondary: var(--dq-neutral-11);
    --dq-border-subtle: var(--dq-neutral-5); --dq-border-default: var(--dq-neutral-6);
    --dq-accent-solid: var(--dq-accent-9); --dq-focus-ring: var(--dq-accent-9);
  }
  .dq-root[data-theme="dark"] {
    color-scheme: dark;
    --dq-bg-app: var(--dq-neutral-1);  --dq-bg-surface: var(--dq-neutral-2);  --dq-bg-raised: var(--dq-neutral-3);
    --dq-focus-ring: var(--dq-accent-11);
  }
}
@layer dq.base {
  :host { all: initial; display: block; contain: content; }
  .dq-root { font: 450 calc(var(--dq-font-size) * var(--dq-font-scale))/1.5 var(--dq-font-sans);
             color: var(--dq-text-primary); background: var(--dq-bg-app);
             container: dq-app / inline-size; isolation: isolate; -webkit-font-smoothing: antialiased; text-size-adjust: 100%; }
  :where(button, input, select, textarea) { font: inherit; color: inherit; }
  :where(:focus-visible) { outline: 2px solid var(--dq-focus-ring); outline-offset: 2px; }
}
```

---

## 3. Theming

### 3.1 Precedence
**user > host theme (only when allowed) > workspace branding > instance branding > built-in default.** One owner for this rule is this section; F26 9.6 and `ui/admin-workspace.md` link here. The host layer applies only when the user pref `theme=host` or the workspace setting `allow_follow_host_theme` is on (admin-workspace section 4: the host wins only if the admin allows); otherwise host values are limited to colour-scheme default, density default and font family. Implemented as ordered cascade layers (1.4), each a tiny constructed sheet that only sets `--dq-*` primitives:
| Layer | Source | Applied by | May change |
|---|---|---|---|
| `dq.theme.default` | built-in light, dark, high-contrast | bundle | everything |
| `dq.theme.host` (above workspace; see rule above) | host element: `--draqen-*` inputs, `theme` attribute/property | host page | colour mode default, accent, neutral tint, font family, radius scale, density default |
| `dq.theme.workspace` | `workspace_settings.branding` (admin-workspace.md section 4: logo, accent, theme tokens), after contrast check | `GET /v1/workspace/branding` | accent ramp, neutral tint, radius scale, logo, favicon, status/priority default colours |
| `dq.theme.user` | `user_prefs` (preferences.md): theme (light/dark/system/host), density, font size, contrast, motion, focus ring (no user custom theme JSON in v1, D-ds-18 and N4 a; see Extension path below) | `GET /v1/me/prefs` | mode, density, font scale, contrast, motion, no free-form token overrides (workspace admins keep custom theme JSON in `dq.theme.workspace`) |
**Extension path: user custom themes (later, not in v1).** Owner decision N4 a (Nov 20): only light and dark ship (plus `system` = follow OS and `host`). The design keeps user themes addable without a breaking change:
- `user_prefs.custom_theme` stays a nullable, reserved column; `dq.theme.user` is already an ordered layer that only sets `--dq-*`.
- A new theme value = migration of the `theme` CHECK (or a lookup table) and a `PrefsValues` schema version bump; the server rejects unknown values, the client falls back to `system` on an unknown theme.
- When enabled, the token whitelist and the 3.4 contrast guard are enforced on save, as for workspace branding. Feature flag `ui.user_custom_themes` (data-model/03 registry), default off.
- Workspace-admin custom theme (D-ds-18) is unchanged.

Not themable by anyone (safety): danger/success semantics' *meaning*, focus-ring minimum contrast, minimum hit target, reduced-motion behaviour, text-on-colour contrast pairs (they are recomputed, not set).

"Theme = JSON of tokens" (discovery R2.3):
```json
{ "$schema": "draqen-theme/1", "name": "Acme", "mode": "light",
  "tokens": { "accent": "#0F766E", "neutralTint": "cool|warm|none", "radiusScale": 1.25, "fontFamily": "host|draqen|system" } }
```
Only these four semantic inputs plus an optional `overrides` map limited to a whitelist of semantic tokens (backgrounds, borders, text roles) are accepted; the ramps are derived (3.3). Unknown keys are dropped with a warning in the editor.

### 3.2 Host input surface
Set as CSS on `<draqen-app>` (or inherited), or as the `theme` property:
| Property | Default | Meaning |
|---|---|---|
| `--draqen-accent` | #5E6AD2 | accent solid (ramp derived) |
| `--draqen-neutral-tint` | `cool` | `cool`, `warm`, `none` |
| `--draqen-font-family` | draqen | `inherit` to use host font |
| `--draqen-radius-scale` | 1 | 0 to 1.5 |
| `--draqen-density` | compact | default, user wins |
| `--draqen-bg-app` | derived | optional exact app background to blend into the host |
| `--draqen-fullscreen-z` | 2147483000 | stacking in fullscreen mode |
| `--draqen-header-offset` | 0px | embedded: height of the host header for sticky offsets/scroll-padding |
| `--draqen-max-width` | none | content max width in embedded mode |
| `color-scheme` (standard CSS) | | read through `getComputedStyle(host).colorScheme` for "follow host" |
"Follow host theme" is explicit, not guessed: the host sets `theme="light|dark|auto"` or `el.colorScheme = 'dark'`; optional `theme-observe="html[data-theme]"` makes us watch an attribute/class selector with a `MutationObserver` and map it. Auto-guessing from background luminance is not done.

### 3.3 Ramp derivation (branding and host accent)
`buildRamp(hex, mode)` (`tokens/ramp.js`, ~1.5 KB gz, runs in main thread at theme change only):
1. Convert to OKLCH. Pin step 9 = input colour (adjusted in L only if it fails rule 3).
2. Generate steps 1-8 by blending toward the background (L from 0.99 down in light, 0.14 up in dark; chroma tapered to 0.02 to 0.9 x C).
3. Steps 10-12: hover (L +/-0.04), text-on-bg (L 0.45 light / 0.80 dark, target >= 4.5:1 on step 2), strong text (L 0.30 / 0.92).
4. `on-accent` = white or `#0F1011`, whichever gives >= 4.5:1 on step 9; if neither does, step 9 is moved in L until one does and the admin gets "Adjusted to meet contrast".
5. Output as two blocks (light, dark) so mode switching needs no recompute.

### 3.4 Contrast rules (enforced in code, not by review)
| Pair | Minimum | Where checked |
|---|---|---|
| Body/secondary text on its background | 4.5:1 | `tokens:check` (build), branding save, workspace custom theme save |
| Large text (>= 18.66 px bold or >= 24 px) | 3:1 | same |
| Icons, borders of controls, focus ring, chart marks, status glyphs (non-text) | 3:1 against adjacent colours | same |
| Disabled controls | exempt (WCAG), but keep text 3:1 where possible; never convey info only by disabled state | review |
| Placeholder (`text-tertiary`) | 4.5:1 *in HC*, 3:1 normal; placeholder is never the only label | lint: inputs need a label |
| Link text vs surrounding text | 3:1 plus underline or other non-colour cue | prose styles underline links |
- `scripts/check-contrast.js` takes `contrast-pairs.json` (about 120 role pairs x 3 modes x 2 densities where relevant) and fails CI when a ratio drops. APCA is reported as information only.
- Admin branding editor: live preview, pass/fail per pair, "auto-fix" button; **save blocked** when text pairs fail (workspace layer). Host themes: auto-fixed silently, a console warning lists changes. Users have no custom themes in v1 (N4 a, Nov 20); `user_prefs.custom_theme` stays a nullable, unused column so user themes can be added later without a breaking change.
- Colour-blind check: status/priority/SLA/chart palettes are simulated (deuteranopia, protanopia, tritanopia) in the catalog (7.4), shape redundancy mandatory.

---

## 4. Primitives (the shared machinery under every component)

Folder `src/ui-kit/primitives/`. Each is a small plain-JS module with JSDoc, no dependency on feature code.

### 4.1 Layer root, portals, LayerManager
- One `<div class="dq-layer-root" data-dq-layer-root>` inside the shadow root, sibling of `.dq-app`. `Portal` renders into the **nearest layer root of its trigger**: `trigger.closest('dialog[open], [data-dq-layer-root]')`. Reason: a modal `<dialog>` made with `showModal()` makes everything outside it inert, including a popover living in the global layer root. So a Picker opened inside a Dialog portals *into that dialog element*.
- Top layer: when `HTMLElement.prototype.showPopover` exists, floating layers use `popover="manual"` + `showPopover()` so they escape `overflow: hidden`, transformed host ancestors (which break `position: fixed`) and host z-index wars. Fallback: `position: fixed` + `--dq-z-*`. Both paths share the Positioner (4.3).
- `LayerManager` (singleton per root): a stack of `{id, type: 'tooltip'|'popover'|'menu'|'dialog'|'peek'|'command', dismiss(), restoreFocusTo}`. Rules: `Esc` dismisses the top layer only; outside `pointerdown` dismisses popovers/menus above the clicked layer; max 2 modal levels (a third `openDialog` is refused with a dev warning, ADR-012); layers close on route change; focus restoration is handled here (4.2).
- Scroll lock: while a modal dialog is open set `overflow: hidden` on `.dq-app` scroller (not on host `body`); embedded host page still scrolls, which is acceptable because the modal is fixed. Fullscreen sets nothing on the host page except the host element's own style (6.1).

```js
// primitives/layer/getLayerRoot.js
/** @param {Element} trigger @returns {HTMLElement} */
export function getLayerRoot(trigger) {
  const root = /** @type {ShadowRoot} */ (trigger.getRootNode());
  return trigger.closest('dialog[open]') || root.querySelector('[data-dq-layer-root]');
}
export const getActiveElement = (root) => { let a = root.activeElement; while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement; return a; };
```

### 4.2 Focus management
| Mechanism | Rule |
|---|---|
| Modal trap | Native `<dialog>.showModal()` provides inertness and Tab containment. `FocusScope` (non-modal: peek, popover with `trapFocus`) is a 60-line module: sentinel elements at both ends, `Tab`/`Shift+Tab` wrap, `focusin` guard using `composedPath()`. No `document.activeElement`. |
| Initial focus | Dialog: first element with `data-autofocus`, else first form control, else the dialog title container (`tabindex=-1`), never the close button when a form exists. Popover/Picker: the search input. Menu: the first enabled item (or the checked one). Peek: panel heading. Command menu: its input. |
| Restore | On close focus returns to the element focused before open (stored by LayerManager as a weak ref); if it was removed (e.g. deleted row) restore to the nearest surviving item: the next row by index, else the list container. |
| Re-render safety | Rows/cards are keyed by entity id; focus is stored as `focusedId` in the list's state, not as DOM identity, so an optimistic update or sync delta never drops focus. After a virtualised row unmounts and remounts, the same id re-focuses without scroll jump. |
| Focus not obscured (WCAG 2.4.11) | `scroll-padding-block: var(--dq-sticky-offset)` on scrollers (top bar + sticky headers + toasts region at the bottom); `scrollIntoView({block:'nearest'})` after keyboard moves. |
| Skip links | First tab stop: "Skip to content" and "Skip to navigation" (visually hidden until focus). Landmark order: `banner` (top bar), `navigation` (sidebar), `main`, `complementary` (peek/details). `F6` cycles landmarks. |

### 4.3 Positioner
`@floating-ui/dom` (`computePosition`, `flip`, `shift`, `offset`, `size`, `autoUpdate`; about 3.5 KB gz, loaded with the first popover). Wrapper `usePosition(anchor, floating, options)`:
- placement `bottom-start` default; RTL flips `-start/-end` automatically (logical placement mapping from `dir`); collision padding 8 px; `size()` middleware sets `--dq-anchor-w` for "match trigger width" and `--dq-avail-h` for max height.
- Position is written with `transform: translate3d(x, y, 0)` (no `top/left` writes), batched in rAF; `autoUpdate` uses `ResizeObserver` + `IntersectionObserver` (`animationFrame: false`).
- CSS anchor positioning (`anchor-name`, `position-anchor`) is a progressive path when baseline support is acceptable (D-ds-14), same props.
- On phone width (container < 640) Popover and Picker render as a bottom Sheet (5.11) automatically (`responsive="sheet"` default).

### 4.4 Drag-and-drop engine
**Choice (SL1 ran Nov 20, `spikes/reports/SL1-report.md`): NO-GO for every library (dnd-kit rewrite 31.9 KB gz lazy chunk plus `document.body` nodes and document-level listeners; Pragmatic drag and drop does not start a drag in an open shadow root; SortableJS board drop off by one and autoscroll fails in Firefox and WebKit). The own pointer-events engine `primitives/dnd` (about 1 to 2 KB gz) stays (D-ds-3 confirmed); the behaviour below is the contract. Rows render in ascending index including the pinned dragged row (a DOM move releases pointer capture); never use native HTML5 drag in shadow roots (event retargeting).** Rejected: HTML5 native DnD (no touch, ghost image, no custom auto-scroll, jank), react-beautiful-dnd (unmaintained), react-dnd (heavy).
- API: `useDraggable({id, type, data, disabled})`, `useDropTarget({id, accepts, onOver, onDrop, canDrop})`, `<DragLayer renderOverlay>`; `DndRoot` owns the session.
- Pointer: `pointerdown` + 4 px threshold (touch: 250 ms long-press, or handle only) then `setPointerCapture`; overlay is a clone in the layer root moved via `transform`; source item stays in place, dimmed to 0.4 opacity; drop indicator is a 2 px accent line (list) or highlighted column/header (board); targets are measured once at drag start and again on scroll/resize, never per pointermove; hit-testing is arithmetic on the cached rect array (binary search for lists with fixed row height).
- Auto-scroll: edge band of 48 px, speed ramps with distance, rAF loop, pauses when pointer leaves the container.
- Settle: on drop the overlay animates to the slot (`--dq-dur-layout`, `--dq-ease-spring`), surrounding items use FLIP (6.2). The mutation is dispatched immediately (optimistic); a gate-required move opens the gate dialog and the card snaps back or stays per the answer.
- Virtualised lists: the dragged item's id is pinned in the window; drop positions are computed from index math, not DOM.
- **Keyboard alternative (mandatory, WCAG 2.1.1 and 2.5.7):** on a focused draggable item: `Space` lifts; `ArrowUp/Down` move one slot, `ArrowLeft/Right` change container (board column, RTL-aware); `Home/End` first/last; `Space`/`Enter` drops; `Esc` cancels and restores. Also `Alt+Up/Down` reorder by one and `Alt+Shift+Up/Down` to top/bottom (`08-keyboard-shortcuts.md`) without a lift. Live announcements via the Announcer (4.6): "Picked up DQ-123. Position 3 of 12 in In Progress. Use arrow keys to move, Space to drop, Escape to cancel." / "Moved to position 2" / "Dropped in Done, position 1 of 8".
- Pointer alternative (2.5.7 single-pointer, no drag): context menu "Move to..." (opens Picker of statuses/projects) on every draggable surface.

### 4.5 Virtualisation strategy
Applies to every list that can exceed 100 rows (budget doc). Implemented once in `primitives/virtual` and wrapped by VirtualList/VirtualTable/Board column.
- **Fixed row heights** (`--dq-row-h`) by construction. A flat array `rows[]` mixes group headers (fixed `--dq-row-h`), item rows and "load more" sentinels, so scroll maths is `index = floor(scrollTop / rowH)`; offsets for mixed heights use a prefix-sum `Float64Array` rebuilt only when `rows` identity changes (O(n), done in the query worker for 10k+).
- Window = visible range +/- overscan (default 8 rows, 3 for touch fling disabled). Render `rows.slice(start, end)` inside one spacer `div` with `height = total`; rows are `position: absolute; transform: translateY(...)` (compositor-only), keyed by entity id. DOM node pool of ~(window + 2 x overscan) is reused by React keys sorting; no `key=index`.
- Scroller CSS: `overflow: auto; contain: strict; overscroll-behavior: contain; scrollbar-gutter: stable;` rows `contain: layout paint style`. `content-visibility` is **not** used on virtual rows (double virtualisation costs).
- Scroll handler: passive, reads `scrollTop` once, schedules a single rAF; state changes only when the window range changes (not every pixel). Fast fling: ranges are computed, rendering is skipped for rows that would exist < 1 frame (skip renders if |velocity| > 3 rows/frame, show last window; avoids blank flashes by overscan scaling with velocity up to 24).
- Sticky group headers: `position: sticky` inside the spacer is not possible with absolute rows, so the current group header is a separate overlay row computed from the index (1 DOM node).
- Keyboard roving: one tab stop for the whole list; `activeIndex` stored in state; arrow/J/K change it, scroll via arithmetic `scrollTop` adjustment (so unmounted targets work); `PageUp/PageDown` move by visible count; `Home/End` first/last (`Mod+Home/End` in editors). Selection (`X`, `Shift+X`, `Mod+A`) is a Set of ids independent of the DOM.
- Dynamic height content (comments, history, KB blocks) is **not** virtualised by this; it uses `content-visibility: auto; contain-intrinsic-size: auto 120px` per block and pagination ("Show 20 more").
- Board columns: each column is its own VirtualList sharing one horizontal scroller; card height fixed per density (`--dq-card-h`, variants: compact 64, with chips 88; declared per card kind, never measured).
- Data: the list receives `ids[]` and a row renderer subscribing per row via selectors (ADR-012 item 6); the list itself never re-renders on a single-row change.
- Measured thresholds in CI: 10k rows scroll at 60 fps (no frame > 20 ms), initial mount < 50 ms, memory < 30 MB DOM.

### 4.6 Announcer and live regions
`Announcer` renders two visually hidden regions at the root (`aria-live="polite"` and `"assertive"`, `aria-atomic="true"`). API: `announce(message, {priority})`. Used for: DnD steps, toast contents, "N results" in pickers, bulk action results, optimistic rollbacks, route changes (the page title element receives focus after navigation, `tabindex=-1`). Messages are deduplicated within 250 ms, cleared after 5 s.

### 4.7 Shadow-DOM test harness
Every primitive and component is exercised in `test/shadow-harness.js` which mounts the component inside a real shadow root in Playwright (Chromium, Firefox, WebKit) and in jsdom-less "browser mode" unit tests (Vitest browser mode). Contract tests: focus trap inside shadow, portal-in-dialog, `composedPath` handling, selection in contenteditable (TipTap spike, D-ds-8), stylesheet adoption, no style bleed both ways (host `* { color: red !important }` canary page).

---

## 5. Component inventory

### 5.1 Conventions for every component
- Location `src/ui-kit/components/<Name>/` (7.1). JSDoc `@typedef {Object} <Name>Props` in `<Name>.types.js`.
- Controlled + uncontrolled: `value`/`defaultValue`/`onChange(value, meta)`, `open`/`defaultOpen`/`onOpenChange(open, reason)`. `reason` is `'pointer'|'keyboard'|'escape'|'outside'|'blur'|'programmatic'`.
- Common props on all: `id`, `className` (allowed, discouraged), `data-*` and `aria-*` pass-through, `ref` (React 19 prop), `disabled`, `size: 'sm'|'md'|'lg'` where applicable. Unknown props spread to the root element only.
- State attributes (CSS hooks, never class toggling for state): `data-state="open|closed|checked|unchecked|indeterminate|active|loading"`, `data-disabled`, `data-invalid`, `data-pending` (offline queued), `data-highlighted`, `data-selected`, `data-side`, `data-align`.
- Events out of the kit are React callbacks. Custom DOM events only cross the host boundary (`draqen:*`).
- Every user-visible string comes from props or `t()`; no hardcoded English; terminology (`issue`, `project`, `cycle`) through `t('entity.issue', {count})` so admin renames work (ADR-009).
- Every interactive component documents: states (default, hover, focus-visible, pressed, disabled, loading, error, read-only, pending, selected), keyboard, ARIA, focus, motion. Disabled controls use `aria-disabled="true"` + stay focusable when they show a reason tooltip (menus, buttons with reason), `disabled` attribute otherwise.
- Hover/press feedback within 1 frame: colour changes use `--dq-dur-fast`; pressed state `transform: scale(.98)` only for buttons (not for rows).
- Small utilities in the same kit: `Icon`, `Kbd` (renders from `shortcuts.json`, platform-aware Mod glyph), `Spinner` (16 px, 600 ms rotation, `role=status` with label, shown only after 300 ms), `Separator` (`role=separator`), `VisuallyHidden`, `ScrollArea` (native scroll + styled thin scrollbar via `scrollbar-width: thin; scrollbar-color`), `Truncate` (single-line ellipsis + Tooltip only when truncated, measured once on resize via `ResizeObserver`).

### 5.2 Button
| | |
|---|---|
| Props | `variant: 'primary'\|'secondary'\|'ghost'\|'danger'\|'link'` (default secondary), `size`, `icon` (leading), `iconEnd`, `loading` (bool), `shortcut` (string key id shown as Kbd), `type: 'button'\|'submit'` (default `button`), `href` (renders `<a>`), `fullWidth`, `pressed` (toggle button, sets `aria-pressed`), `children` |
| Events | `onClick(event)`; `onPress` not provided (use onClick; also fires on `Enter`/`Space`) |
| States | hover, focus-visible, active, disabled, loading (keeps width, shows Spinner after 300 ms, `aria-busy`, ignores clicks), pending |
| Keyboard | `Enter` and `Space` activate (Space on keyup per native). Shortcut hint is display-only; real binding is in the keymap |
| ARIA | native `<button>`; `aria-pressed` for toggles; loading adds `aria-busy="true"` and keeps the label; icon-only is forbidden here (use IconButton) |
| Focus | stays on button after click except when it opens a layer (focus moves into the layer) |
| Motion | bg colour 80 ms; press `scale(.98)` 80 ms |
| Sizes | sm = `--dq-control-h-sm`, md = `--dq-control-h`, lg = `--dq-control-h-lg`; min width = 2 x pad; radius md |
| Budget | 0.9 KB gz JS + 0.6 KB CSS |
```css
.dq-button { display: inline-flex; align-items: center; gap: var(--dq-gap); block-size: var(--dq-control-h);
  padding-inline: var(--dq-pad-x); border: 0; border-radius: var(--dq-radius-md); cursor: pointer; white-space: nowrap;
  background: var(--dq-bg-surface); color: var(--dq-text-primary); box-shadow: inset 0 0 0 1px var(--dq-border-default);
  transition: background-color var(--dq-dur-fast) var(--dq-ease-standard), transform var(--dq-dur-fast) var(--dq-ease-standard); }
.dq-button:hover { background: var(--dq-bg-hover); }
.dq-button:active { background: var(--dq-bg-active); transform: scale(.98); }
.dq-button[data-variant="primary"] { background: var(--dq-accent-solid); color: var(--dq-text-on-accent); box-shadow: none; }
.dq-button[data-variant="primary"]:hover { background: var(--dq-accent-solid-hover); }
.dq-button[aria-disabled="true"] { opacity: .5; cursor: not-allowed; }
```

### 5.3 IconButton
Props: `icon` (required), `label` (required, becomes `aria-label` and Tooltip text; build-time dev warning if missing), `shortcut`, `variant: 'ghost'|'secondary'|'primary'|'danger'`, `size`, `pressed`, `tooltip: boolean` (default true), `href`. Square `--dq-control-h`; hit area expands to `--dq-hit-min` through `::after` inset negative when smaller. Keyboard/ARIA/motion as Button. Tooltip shows label + Kbd. Event `onClick`. Used in rows (hover actions), top bar, composer toolbars.

### 5.4 Chip / Badge
- **Chip** (interactive or removable): props `label`, `icon`, `color` (token name or hex, label rule 2.4), `variant: 'neutral'|'tinted'|'outline'`, `removable`, `onRemove`, `onClick` (renders button), `size sm|md`, `maxWidth`. Remove button is a nested `IconButton` (`aria-label="Remove {label}"`), `Backspace/Delete` on a focused chip removes it. In a Picker multi-value field chips are roving `role="listbox"`-less list items (see 5.8).
- **Badge** (non-interactive count/state): props `value` (number|string), `max` (default 99 -> "99+"), `tone: 'neutral'|'accent'|'danger'|'success'|'warning'`, `dot`. `role="status"` only when value changes live (unread count); otherwise plain text with visually hidden context ("3 unread").
- Content rule: text is never colour only; the chip holds label text always. Truncation: label max 24 ch then ellipsis + Tooltip. Height `--dq-control-h-sm`. Motion: appear scale .9 -> 1 and opacity, 100 ms (only for user-added chips).

### 5.5 Avatar and AvatarStack
- **Avatar**: `src`, `name` (fallback initials: first letters of first two words, locale-aware, CJK first char), `id` (hash for colour), `size: 16|20|24|32|48|64`, `shape: 'circle'|'square'` (square for team/org/customer-org, circle for people), `presence: 'online'|'away'|'offline'|none`, `type: 'user'|'agent'|'bot'|'team'|'customer'` (small corner glyph for bot/agent). Image: `loading="lazy" decoding="async" alt=""` (decorative when name is adjacent) or `alt={name}` when alone; error falls back to initials without layout shift (fixed box).
- **AvatarStack**: `users[]`, `max` (default 3), `size`, `overlap` (-6 px, `margin-inline-start`), `onOverflowClick`, `primaryId` (multi-assignee primary shown first with a 2 px ring). Overflow chip "+N". Container `role="group"` with `aria-label="Assignees: Maria, Jon and 2 more"`; each avatar `aria-hidden` inside; click opens a Popover list. Stack order is stable (primary first, then by join order); RTL mirrors overlap through logical margin.
- Performance: avatars in virtual rows are static `<img>` with fixed `width/height`; image decode off main thread; initials avatars are pure CSS (no canvas). Colour from `id` hash is computed once and cached in a Map.

### 5.6 Tooltip
| | |
|---|---|
| Props | `content` (string or node; strings preferred), `shortcut`, `side` (`top` default), `align`, `delay` (default 500 ms), `skipDelay` (300 ms window, shared group), `disabled`, `children` (single focusable child) |
| Behaviour | Opens on hover after delay and on **keyboard focus (focus-visible only)** immediately; closes on pointerleave (not instant if pointer moves onto the tooltip, WCAG 1.4.13 hoverable), blur, `Esc`, scroll, pointerdown. Never on touch. Never holds interactive content or essential information (use Popover) |
| ARIA | `role="tooltip"` on the bubble; trigger gets `aria-describedby`; icon-only triggers also have `aria-label` (tooltip is not the accessible name) |
| Focus | never takes focus |
| Motion | fade + 2 px translate from side, in `--dq-dur-base` ease-out; out `--dq-dur-fast`; none when `data-motion=reduce` |
| Rendering | Portal into layer root; one shared tooltip element per root is reused (no per-trigger DOM) |
| Budget | 1.2 KB gz (+ positioner shared) |

### 5.7 Popover
| | |
|---|---|
| Props | `open`, `defaultOpen`, `onOpenChange`, `anchor` (ref or element, virtual anchors allowed for context menus: `{x, y}`), `placement`, `offset` (default 6), `modal` (false), `trapFocus` (false), `restoreFocus` (true), `dismissOnOutside` (true), `matchWidth`, `maxHeight`, `responsive: 'popover'\|'sheet'`, `role: 'dialog'\|'listbox'\|'menu'\|'none'`, `label`/`labelledBy`, `children` |
| Events | `onOpenChange(open, reason)`, `onOpenAutoFocus(event)` (preventable), `onCloseAutoFocus(event)` |
| Keyboard | `Esc` closes (top layer only). `Tab` leaves the popover when not trapped and closes it if focus exits (`blur` reason) |
| ARIA | trigger: `aria-haspopup`, `aria-expanded`, `aria-controls`; content `role` as configured |
| Focus | moves into content on open when `role=dialog` (first focusable) or per component (Picker input); restored to trigger on close; if trigger gone, 4.2 rule |
| Motion | enter: opacity 0 -> 1, translate 4 px from side, scale .98 -> 1 over `--dq-dur-base` ease-out; exit 90 ms fade; transform-origin from `data-side` |
| Notes | Popovers are rendered lazily on first open and kept mounted-hidden for 5 s for instant reopen |
```css
.dq-popover { background: var(--dq-bg-raised); border-radius: var(--dq-radius-lg); box-shadow: var(--dq-shadow-2);
  transform-origin: var(--dq-origin, top); }
.dq-popover[data-state="open"]   { animation: dq-pop-in var(--dq-dur-base) var(--dq-ease-out); }
.dq-popover[data-state="closed"] { animation: dq-pop-out 90ms var(--dq-ease-in) forwards; }
@keyframes dq-pop-in  { from { opacity: 0; transform: translate3d(var(--dq-tx), var(--dq-ty), 0) scale(.98); } }
@keyframes dq-pop-out { to   { opacity: 0; } }
```

### 5.8 Picker (single / multi, async search, keyboard)
The workhorse: status, priority, assignee, labels, project, cycle, milestone, component, version, team, user fields, filter values, and every `S/P/A/L/Shift+P` shortcut.
| | |
|---|---|
| Props | `mode: 'single'\|'multi'`, `value` (id \| id[]), `defaultValue`, `onChange(value, {added, removed})`, `items` (local array of `{id, label, icon, description, group, keywords[], shortcut, disabled, disabledReason, color, avatar, meta}`) **or** `loadItems(query, {signal, cursor}) => Promise<{items, nextCursor}>`, `localFirst` (default true: filter local store instantly, then merge server results), `debounce` (120 ms), `groupBy`, `renderItem`, `renderTrigger`, `placeholder`, `emptyText`, `creatable: {label(query), onCreate(query)}`, `clearable`, `required`, `numberKeys` (map `0..9` to first items, used by priority/status), `open/onOpenChange`, `anchor`, `virtualize` (auto over 100 items), `maxVisible` (8 rows, then scroll), `allowNone` (adds "No {field}"), `pinSelected` (selected first), `size`, `footer`, `invalid`, `readOnly`, `pending` |
| Events | `onChange`, `onOpenChange`, `onQueryChange(query)`, `onCreate(query)` |
| States | closed, open-empty-query (recents/suggested first), open-filtering, loading-more (inline row, never blank), error (inline row with retry, keeps local results), no results (offers create if `creatable`), disabled item with reason, readOnly (trigger not interactive but focusable), pending (offline queued dot on the trigger) |
| Keyboard | Trigger: `Enter`/`Space`/`ArrowDown` open; single-letter shortcut opens it from list/detail (`S`, `P`, `A`, `L`...). Inside: typing filters (input has focus all the time, real focus stays in input; items use `aria-activedescendant`); `ArrowUp/Down` move highlight (wrap off; at top returns to input), `Home/End` (when query empty or with `Ctrl`), `PageUp/PageDown` by 8, `Enter` selects highlighted (single: closes and commits; multi: toggles and stays open), `Space` toggles in multi **only when query is empty**, `Tab` commits nothing and closes with focus to next control, `Esc` closes (first `Esc` clears non-empty query, second closes), `Backspace` on empty query in multi removes the last selected, `0-9` choose item N when `numberKeys` and query empty, `Mod+Enter` in multi commits and closes |
| ARIA | Input `role="combobox"`, `aria-expanded`, `aria-controls`, `aria-autocomplete="list"`, `aria-activedescendant`; list `role="listbox"` (`aria-multiselectable` in multi); items `role="option"` + `aria-selected`; groups `role="group"` + `aria-labelledby`; count announced "12 results" (debounced polite); creatable item labelled "Create 'x'" |
| Focus | Input focused on open; trigger regains focus on close; selection never moves focus |
| Motion | Popover motion; highlight moves without animation (instant); checkmark fade 80 ms; list swap on query change has no animation (avoid flicker) |
| Perf | Local filtering runs a small scorer (prefix > word-prefix > substring > subsequence, with diacritic folding via `Intl.Collator`/`normalize('NFD')`) over up to 5k items in < 4 ms; results sorted stable by score then label; above 5k or when `loadItems` is given, scoring moves to the query worker. Opens within 1 frame because items come from the sync store. Server fetch aborts via `AbortController` on each keystroke |
| Layout | width `max(--dq-anchor-w, 240px)` up to 360; row = `--dq-row-h-sm`; sections sticky; footer for "Create new..." or "Manage" links |
| Budget | 3.8 KB gz JS + 1.1 KB CSS (core chunk, prefetched at idle) |
Multi-value trigger (`PickerField`): chips + inline input; chips are a roving group (`ArrowLeft/Right`, `Backspace/Delete` removes), overflow "+N" opens the list.
```js
/** @typedef {{id:string,label:string,icon?:any,description?:string,group?:string,keywords?:string[],disabled?:boolean,disabledReason?:string}} PickerItem */
/** @typedef {Object} PickerProps
 * @property {'single'|'multi'} [mode]
 * @property {string|string[]} [value]
 * @property {(value: string|string[], meta:{added:string[],removed:string[]}) => void} onChange
 * @property {PickerItem[]} [items]
 * @property {(query:string, ctx:{signal:AbortSignal,cursor?:string}) => Promise<{items:PickerItem[],nextCursor?:string}>} [loadItems]
 */
```

### 5.9 Menu and ContextMenu
| | |
|---|---|
| Props | `Menu`: `trigger`, `items[]` (types: `item`, `checkbox`, `radio` (with `group`), `separator`, `label`, `submenu`; each: `id`, `label`, `icon`, `shortcut`, `danger`, `disabled`, `disabledReason`, `onSelect(event)`, `checked`), `open`, `onOpenChange`, `placement`, `loop` (false). `ContextMenu`: `target` (element/ref), `items` (or `getItems(targetData)` for row-specific lazily built), `onOpen(point)` |
| Open | click/Enter/Space/ArrowDown on trigger; ContextMenu: right-click, `ContextMenu` key, `Shift+F10`, long-press 500 ms on touch (suppresses native menu); right-click sets the row as focused/selected target, multi-select context applies to the selection |
| Keyboard | `ArrowUp/Down` move, `Home/End`, type-ahead (200 ms buffer, locale-aware), `Enter`/`Space` select, `ArrowRight` open submenu (RTL: `ArrowLeft`), `ArrowLeft` close submenu (RTL swapped), `Esc` close level, `Tab` closes the menu and moves focus on, disabled items stay focusable |
| ARIA | container `role="menu"` `aria-orientation="vertical"`; `menuitem`, `menuitemcheckbox`, `menuitemradio` with `aria-checked`; submenu trigger `aria-haspopup="menu"` `aria-expanded`; separator `role="separator"`; `aria-keyshortcuts` where a binding exists |
| Focus | first item (or checked one) on keyboard open; the menu itself on pointer open (no highlight until move); restore to trigger |
| Submenus | hover intent with a **safe triangle** (pointer path polygon, 300 ms grace) so diagonal moves do not close; open delay 100 ms |
| Motion | as Popover; submenu slides 4 px |
| Budget | 3.2 KB gz |
Menu items show shortcuts right-aligned in `Kbd`, mirrored in RTL. Destructive items are last, red text, separated, and ask Undo toast instead of a confirm (undo-over-confirm rule, 6.6).

### 5.10 Dialog
| | |
|---|---|
| Props | `open`, `onOpenChange`, `title` (required, visible or `hideTitle` -> visually hidden), `description`, `size: 'sm'(400)\|'md'(560)\|'lg'(720)\|'xl'(960)\|'fit'`, `dismissible` (default true; false for gate dialogs mid-submit), `confirmClose(): boolean\|Promise<boolean>` (dirty-form guard), `footer` (Buttons; primary on the end side), `initialFocus`, `children` |
| Implementation | native `<dialog>` + `showModal()` once spike F26-U46 passes in the shadow root (D-ds-23); until then the Floating UI layer-root path of 4.1 is the implementation; backdrop `::backdrop` uses `--dq-bg-scrim`; close animation by toggling `data-state` and calling `.close()` on `animationend` (with 250 ms safety timeout) |
| Keyboard | `Esc` closes (via `cancel` event, prevented when `confirmClose` says no and replaced with the discard prompt); `Tab` trap native; `Mod+Enter` triggers the footer primary action when focus is in a textarea/editor; `Enter` submits forms in single-line inputs |
| ARIA | `role="dialog"` (or `alertdialog` for destructive confirms), `aria-modal="true"`, `aria-labelledby`, `aria-describedby` |
| Focus | 4.2; restored on close; dirty guard keeps focus |
| Stacking | max 2 modal levels (ADR-012): Create issue + gate dialog is the deepest legal case; a third is refused |
| Motion | scrim opacity 0 -> 1 over `--dq-dur-slow`; panel opacity + translateY(8 px) -> 0 + scale .98 -> 1 over `--dq-dur-slow` ease-out; exit 120 ms |
| Phone | becomes full-screen sheet below 640 container width (header with close, sticky footer, safe-area insets) |
| Budget | 2.4 KB gz |

### 5.11 Sheet and Drawer
- **Sheet** (bottom, phone): same API as Dialog plus `snap: ['auto'|'half'|'full']`, `onSnapChange`; drag handle (`role="separator"`, drag by pointer, `ArrowUp/Down` keyboard), swipe-down to dismiss with velocity threshold 0.5 px/ms or 40 % distance; used for filters, pickers, menus, date pickers on phone.
- **Drawer** (side): `side: 'start'|'end'`, `size` width (default 320, max 90 % of container), used for the phone/tablet sidebar and mobile peek. Edge-swipe from the start edge opens the nav drawer (touch only, 20 px zone, yields to horizontal scroll areas).
- Both are modal `<dialog>`; `aria-modal`, focus trap, scroll lock; safe-area: `padding-bottom: env(safe-area-inset-bottom)`.
- Motion: sheet translateY(100 %) -> 0 in `--dq-dur-slow` ease-out; drawer translateX(+/-100 %) (RTL-aware logical sign via `--dq-dir: 1|-1`); drag follows the finger 1:1 (transform only) and settles with `--dq-ease-spring`.

### 5.12 Peek panel
The issue/preview side panel (`?peek=KEY`, issue-detail.md section 1) and Inbox right pane.
| | |
|---|---|
| Props | `open`, `onOpenChange`, `width` (resizable 420-720, default 520, remembered per user; max 70 % of container), `mode: 'overlay'\|'docked'` (container query: docked >= 1024 when user pref "dock peek"; overlay otherwise), `onExpand` (to full page), `onPrev/onNext` (J/K), `header`, `children` |
| Non-modal | `role="complementary"` `aria-label="Preview DQ-123"`; list stays interactive behind (arrow keys in the list update the peek content only if "follow selection" is on; default: updates on `Enter`/click, Space = quick look read-only) |
| Keyboard | `Esc` closes and returns focus to the originating row; `Enter` on list opens + focuses panel heading; `Mod+Shift+Enter` expand to full page; `J/K` prev/next when focus is in the panel and not in an editor; `Mod+I` details sidebar toggle inside the peek |
| Focus | not trapped; focus moves to heading on open from keyboard, stays on the row for Space quick look; `Tab` can leave the panel back to the list |
| Motion | see 6.2 recipe "peek open": translateX(24 px logical) + opacity 0 -> 1, 160 ms ease-out; content crossfade 100 ms when switching issue (no slide); first paint uses cached data (< 100 ms) |
| Resize | start edge handle `role="separator"` with arrow key support (16 px steps) |
| Phone | full-screen route-like sheet with sticky action bar |
| Budget | shell 2.0 KB gz; contents are the issue-detail lazy tabs |

### 5.13 Toast with Undo
| | |
|---|---|
| API | imperative `toast.show({id?, tone: 'neutral'\|'success'\|'danger'\|'warning'\|'info', title, description?, action?: {label, onClick}, undo?: () => void\|Promise, duration?, persistent?, requestId?, progress?})` returns `{id, update, dismiss}`; `<ToastRegion>` mounted once in the layer root |
| Position | bottom start (RTL: bottom end), 16 px inset, stack of max 3 visible, newer on top, older ones scale .96 and lift 8 px; stack height collapses when hovering/focus to show all |
| Timing | default 5 s; with Undo 8 s; danger/actionable errors `persistent` until dismissed; timer pauses on hover, focus-within, and when the window is hidden; resumes with the remaining time. Same-`id` toasts update in place (e.g. "Moving 12 issues..." -> "Moved 12 issues") |
| Undo | `Mod+Z` anywhere runs the latest undo of the mutation stack (ADR-012 item 8) and the toast shows `Kbd Mod+Z`. Undo of a bulk action restores all items in one request; if the server already confirmed, undo is a compensating mutation. Undo toast closes when used and announces "Undone". Idempotency keys preserved |
| Errors | gate/permission failures: title (what happened), description (what to do), action ("View details" opens gate dialog), `requestId` copy button ("Copy request ID") |
| ARIA | region `role="region" aria-label="Notifications"`; each toast `role="status"` (polite) or `role="alert"` (danger); action buttons are focusable but focus is never stolen by a new toast (toasts are reachable by Tab from the end of the document order and by `Mod+Z` for Undo); the message is also sent to the Announcer |
| Motion | enter: translateY(12 px) + opacity, 180 ms ease-out; exit: opacity + translateX(-8 px logical) 140 ms ease-in; stack reflow FLIP 200 ms; progress bar for timer uses `transform: scaleX` |
| Reduced motion | opacity only, 80 ms |
| Budget | 2.0 KB gz |
```js
// usage
const t = toast.show({ title: 'Moved 3 issues to Done', undo: () => store.dispatch(undoLast()), duration: 8000 });
```

### 5.14 Tabs
| | |
|---|---|
| Props | `value`, `defaultValue`, `onValueChange`, `items[] {id, label, icon, count, badge, disabled, href, hidden}`, `activation: 'auto'\|'manual'` (default auto for cheap panels, manual when panel load is lazy and slow), `orientation`, `overflow: 'menu'\|'scroll'` (default menu: items that do not fit move to a "More" Menu, measured once per container width change), `variant: 'underline'\|'pill'` (underline for page tabs, pill for segmented), `lazy` (mount panel on first activation, keep mounted), `keepMounted` |
| Keyboard | roving tabindex: `ArrowLeft/Right` (RTL swapped; vertical uses Up/Down), `Home/End`, `Enter/Space` activate in manual mode, `Delete` n/a, `Tab` moves into the active panel |
| ARIA | `role="tablist"` + `aria-orientation`; tab `role="tab"` `aria-selected` `aria-controls`; panel `role="tabpanel"` `aria-labelledby` `tabindex=0` if it has no focusable first child. Route tabs (team issues page: All issues, Active, Backlog...) render `<a role="tab">` with `href`, so middle-click and open-in-new-tab work, activation via router without full reload |
| Focus | moving selection with arrows in auto mode does not move focus into the panel |
| Motion | indicator is one element animated with `transform: translateX() scaleX()` over `--dq-dur-layout` ease-standard; panel content swaps instantly (no slide) |
| Counts | tab count (`Triage 4`) uses Badge, updates live without announcements except `aria-label` text |
| Budget | 1.6 KB gz |

### 5.15 Sidebar (collapsible, resizable, reorderable)
Per `ui/shell.md` sections 2.1, 3.
| | |
|---|---|
| Props | `sections[] {id, title, collapsible, locked, items[]}`, `items {id, label, icon, href, badge, children, locked, hidden, draggable}`, `width`, `onWidthChange`, `collapsed` (rail), `onCollapsedChange`, `layout` (from `shell_layout`), `onLayoutChange(next)`, `mode: 'docked'\|'rail'\|'drawer'` (container-query driven: desktop docked, tablet rail, phone drawer), `footer`, `header` |
| Structure | `<nav aria-label="Main">` with nested `<ul>`; groups are disclosure buttons (`aria-expanded`, `aria-controls`); current page link has `aria-current="page"`; **not** `role="tree"` (tree semantics are heavier and mobile screen readers handle lists of links better) |
| Resize | handle on the inline-end edge, `role="separator" aria-orientation="vertical" aria-valuemin=200 aria-valuemax=400 aria-valuenow tabindex=0`; pointer drag with capture writes `--dq-sidebar-w` on the root through rAF (no React render, `contain: layout` on the sidebar); keyboard `ArrowLeft/Right` 16 px (`Shift` 64), `Home` min, `End` max, `Enter` toggles collapse, double-click resets to default; below 160 px on drag snaps to rail; commit to prefs on pointerup/keyup (debounced PATCH) |
| Collapse | `Mod+\` toggles (**proposal**, not in Linear's list; D-ds-9); rail shows icons only with Tooltip (side end) and hover-peek flyout for groups; collapsed state persisted |
| Reorder | items with `draggable` (favourites, teams, sections) use the DnD engine with 4 px threshold, drop line indicator, auto-expand collapsed group after 600 ms hover; keyboard: focus item, `Alt+Up/Down` moves one position and `Alt+Shift+Up/Down` to top/bottom (08-keyboard-shortcuts); locked items show a lock glyph and ignore drag, announcements "Moved Favorites to position 2 of 5" |
| Edit mode | Settings > Layout "Customise sidebar" shows hide/show toggles and "Reset to default" (preferences.md); never grants access (hidden items not rendered at all) |
| Badges | unread count on Inbox via `Badge` with `aria-label` "Inbox, 12 unread" |
| Focus | arrow keys not used for navigation among links (plain Tab order) except in a group header: `ArrowRight/Left` expand/collapse (RTL swapped), `Home/End` among visible items in the nav when focus is inside (optional roving, on by default for > 12 items) |
| Motion | collapse to rail: width via CSS variable animated with `transition: width` is layout; instead animate `transform` of an inner clip and swap width instantly at start/end (`--dq-dur-layout`); text fades 80 ms; reorder uses FLIP |
| Phone | `Drawer`; swipe from start edge; bottom tab bar (Inbox, My issues, Search, Create, Menu) replaces persistent nav |
| Budget | 4.5 KB gz including reorder (DnD engine shared) |

### 5.16 Breadcrumbs
Props: `items[] {id, label, href, icon, menu?: Menu items (sibling switcher)}`, `maxVisible` (auto from container width, collapses middle items into an overflow Menu "...", always keeps first and last two), `separator` (default chevron glyph, mirrored in RTL via `.dq-icon--mirror`). `<nav aria-label="Breadcrumb"><ol>`; last item `aria-current="page"` not a link; each link `Enter` navigates (emits `draqen:navigate` through the router adapter in embedded mode); items truncate at 24 ch with Tooltip; keyboard Tab order only (no roving). Back/forward/recents (`ui/shell.md` top bar) are IconButtons next to it. No motion. Phone: shows only the parent link as "Back".

### 5.17 Command menu
`Mod+K`; prefixes `i `, `p `, `u `, `t `, `l `, `f `, `d ` (shell.md 5). Open budget < 50 ms (15-performance-budget).
| | |
|---|---|
| Props | `open`, `onOpenChange`, `providers[]` (each `{id, prefix?, group, search(query, ctx) => items \| Promise<items>, onSelect}`: navigation, issues (local + server), actions (permission filtered), preferences, admin settings, recents on empty input, AI prompt later), `initialQuery`, `scope` (context object: selected issue ids so actions apply to them) |
| Behaviour | Modal dialog (scroll lock per 4.1) at `--dq-z-command`; **preloaded**: component and item index built on idle; open path only toggles `showModal()` and focuses the input; empty input shows Recents + Suggested actions for the current selection; typing runs providers in parallel: local ones synchronously (same scorer as Picker), server ones debounced 150 ms, results merged by group with stable ordering (no reshuffle after a late provider: late items append within their group below the fold unless the highlighted item stays put); highlighted item never moves under the user |
| Keyboard | `ArrowUp/Down` move, `Enter` run, `Mod+Enter` run in background / open in new tab for links, `Tab` accepts a prefix hint, `Backspace` on empty input exits a prefix, `Esc` clears then closes, `Mod+K` toggles; items show shortcuts with `Kbd`; chained pickers: choosing "Set status..." swaps the list to the status Picker items inside the same dialog (no second layer) |
| ARIA | dialog containing `role="combobox"` input + `role="listbox"` results + group headings; `aria-activedescendant`; result count announced; items disabled with reason when plan/permission blocks (hidden by default, shown via "Show unavailable" in admin shortcuts) |
| Motion | opacity + scale .98 -> 1, 120 ms (fast because it is used constantly); result updates are instant, no list animation |
| Virtual | list virtualised past 60 rows; row height `--dq-row-h-sm` |
| Budget | 4.0 KB gz core; providers contribute their own small modules |

### 5.18 Filter builder
`F` opens the field picker; renders the filter AST shared with the API (ADR-012 item 4, `ui/views-search-home.md`).
| | |
|---|---|
| Props | `value` (AST), `onChange(ast)`, `fields[]` (from field-config: id, label, type, operators, valueSource (Picker config)), `maxDepth` (2), `mode: 'visual'\|'text'` (toggle to Query editor, 5.19), `onSaveView`, `readOnlyRules` (locked admin filters shown disabled), `compact` (phone: bottom sheet) |
| Visual | a row of **filter chips** `[Field] [operator] [value(s)]`, each segment a button opening a Picker/Popover (fields -> operators -> values). `AND` default; a group chip "Any of" toggles `OR`; nested group via "Add group". "Clear" and "Save as view" (`Alt+V`) at the end |
| Keyboard | `F` opens add-filter Picker; in the chip row `ArrowLeft/Right` move across segments and chips (roving, RTL-aware), `Enter`/`Space` open the segment's Picker, `Backspace`/`Delete` on a chip removes it (with Undo toast), `Mod+Enter` apply, `Esc` closes a segment Picker only |
| ARIA | container `role="toolbar" aria-label="Filters"`; chip `role="group"` with `aria-label="Status is In progress, Done"`; remove button labelled; live announcement "Filter added: ..., 128 issues" |
| Behaviour | applies instantly to the local query engine (worker) as soon as a value is chosen; result count and list update in the same frame budget; invalid/unavailable values (deleted label) show as a warning chip with "Fix" |
| Motion | chip add: opacity + scale .96, 100 ms; remove: collapse width via FLIP 140 ms |
| Budget | 4.6 KB gz (prefetched at idle; opened by `F`) |

### 5.19 Query editor (text query)
Single/multi-line editor for the text form of the same AST, with autocomplete and inline errors (views-search-home.md).
- **Implementation:** native `<textarea>` with a mirrored highlight layer (`aria-hidden`) behind it; a tokenizer + recursive-descent parser (~2 KB gz) shared with the worker; no CodeMirror (saves ~100 KB gz, keeps native caret/IME/selection/a11y). Highlight layer uses the same font metrics (`ch` grid) and `white-space: pre-wrap`.
- Props: `value`, `onChange(text, {ast, errors})`, `fields[]`, `getValueSuggestions(field, prefix)`, `placeholder`, `examples[]`, `history[]`, `autoFocus`, `rows` (1 to 6 grows), `onSubmit`.
- Autocomplete: Popover with Picker list anchored at the caret (caret rectangle via mirror element); triggers on typing a field name, after `:`/operator, after comma; `ArrowUp/Down` choose, `Enter`/`Tab` accept, `Esc` closes; the textarea keeps real focus (`aria-activedescendant` on the textarea, `role="combobox"`).
- Errors: parse at 60 ms debounce in the worker; underline via highlight layer (wavy + icon, not colour alone), message in an `aria-live="polite"` summary linked by `aria-describedby`; the last valid AST remains active until the text is valid, banner "Showing results for last valid query".
- Keyboard: `Mod+Enter`/`Enter` (single-line) apply, `ArrowUp` on empty opens history; `Esc` blurs to the list.
- Toggle "Visual/Text" is lossless both ways (same AST); unsupported text constructs disable the toggle with a reason.
- Chunk: `query-editor` lazy (0.5 KB shell + 2.8 KB parser/highlighter), prefetched when search/filters open.

### 5.20 VirtualList
Generic over `ids[]`. Implements 4.5.
| | |
|---|---|
| Props | `ids`, `rowHeight` (default `--dq-row-h` read once, or number), `renderRow(id, state)`, `groups` (flat descriptors), `overscan`, `activeId`, `onActiveChange`, `selection` (Set), `onSelectionChange`, `onOpen(id)`, `onRangeChange(start, end)` (prefetch), `loadMore()`, `estimateTotal`, `label`, `empty`, `skeletonRows`, `stickyGroups` |
| Events | `onActiveChange`, `onOpen`, `onSelectionChange`, `onRangeChange` |
| Keyboard | `J/K` and `ArrowDown/Up` move active, `Home/End`, `PageUp/PageDown`, `Enter` open, `Space` quick look (via `onQuickLook`), `X` toggle select, `Shift+X`/`Shift+Arrow` range, `Mod+A` all, `Esc` clear selection, `Alt+Up/Down` reorder (if `reorderable`), `ArrowRight/Left` collapse/expand a group header (RTL swapped), `T` toggle group; single-letter actions act on active/hovered row (08-keyboard-shortcuts) |
| ARIA | container `role="grid"` (when rows have interactive cells) or `role="listbox"` (selectable simple list) with `aria-rowcount` (total, even if unknown `-1`), rows `role="row"` `aria-rowindex` `aria-selected`; `aria-multiselectable`; `aria-activedescendant` not used: focus is real roving (row `tabindex=0` for active, others -1); group header `role="row"` with `aria-expanded`, `aria-level` |
| Focus | 4.2: id-based; focus ring inset |
| States | empty (`EmptyState`), loading first time (skeleton rows of `rowHeight`), error row with retry, "N more" sentinel, `data-pending` rows (queued) |
| Motion | none during scroll; reorder/insert/remove use FLIP on a **small** animated set (only rows within window and only when the change is user-initiated, <= 40 rows animate, rest jump); row enter highlight (accent-subtle fade-out 600 ms) for realtime-inserted rows when the user is not interacting |
| Budget | 3.5 KB gz (virtual primitive shared) |

### 5.21 VirtualTable
Table mode of the issue list and admin tables (issue-list.md section 3).
- Props: `ids`, `columns[] {id, label, width, minWidth, resizable, sortable, pin: 'start'|'end', align, render(id), editor?: 'picker'|'text'|'date'|..., ariaLabel}`, `sort`, `onSortChange`, `onColumnsChange` (resize/reorder), `rowHeight`, plus VirtualList props.
- Structure: `role="grid"` with a sticky header row (`role="row"` + `columnheader` `aria-sort`), cells `role="gridcell"`; first column and pinned columns `position: sticky` inline-start with shadow when scrolled; horizontal virtualisation of columns when > 16 columns.
- Keyboard (grid pattern): `ArrowUp/Down/Left/Right` (RTL swapped) move cell focus (roving on a single cell), `Home/End` row start/end, `Mod+Home/End` first/last cell, `Enter` edit cell (opens the cell's Picker/inline editor) or open row if cell is not editable, `F2` edit text cell, `Esc` cancel edit and return to cell, `Space` select row, `Tab` leaves the grid (single tab stop), single-key shortcuts act on the focused row.
- Resize: header edge `role="separator"` with `ArrowLeft/Right` 8 px; reorder columns by drag (DnD engine) or `Shift+Left/Right` on header (`Alt+Left/Right` is browser back/forward); widths in px written as CSS vars on the table root, no per-cell style.
- Header: sortable columns are `<button>`; `aria-sort` ascending/descending; click cycles.
- Column picker = Menu with checkbox items. Phone: table collapses to card list (container query), columns reduced (issue-list.md section 8).
- Budget: 6.2 KB gz (lazy chunk `table`, prefetch on hover of the layout toggle).

### 5.22 Board (columns, swimlanes, drag)
| | |
|---|---|
| Props | `columns[] {id, title, icon, count, wipLimit, collapsed, idsSource}`, `swimlanes[] {id, title, collapsed}`, `renderCard(id)`, `cardHeight`, `onMove({id, from:{col,lane,index}, to:{col,lane,index}, via:'pointer'\|'keyboard'\|'menu'})` (must resolve optimistic; gate flow external), `onQuickAdd(columnId)`, `onCollapseColumn`, `onCollapseLane` (`T`), `canDrop(card, target)`, `emptyColumn` |
| Structure | horizontal scroller (snap on phone: `scroll-snap-type: x mandatory`, one column per view), each column header sticky, each column body a VirtualList (4.5), swimlane rows as collapsible bands with `role="group"` and a count |
| Keyboard | `ArrowUp/Down` among cards in a column, `ArrowLeft/Right` to the neighbour column keeping the nearest index (RTL swapped), `Home/End` first/last card, `Space` lift/drop (DnD keyboard mode 4.4) while lifted arrows move, `Enter` open, `T` collapse swimlane, `Shift+Wheel` horizontal scroll, `[` / `]` move card to the previous / next column without lifting (08-keyboard-shortcuts; `Alt+Left/Right` is browser back/forward and is not used), `Alt+Up/Down` reorder (manual sort only) |
| ARIA | board `role="group" aria-label="Board"`; column `role="group"` `aria-label="In Progress, 12 issues"` containing `role="list"`; card `role="listitem"` with real `button`/link inside; lifted card `aria-grabbed` is deprecated: use Announcer + `aria-roledescription="draggable issue"`; WIP overflow announced |
| States | empty column (dashed drop zone with "Drop here" only while dragging), column collapsed to a 40 px vertical header, gate-pending card (spinner overlay no; shows clock icon), restricted drop (cursor + `data-invalid-drop`, tooltip "Needs a resolution to move to Done") |
| Motion | card lift: shadow-2 and rotate none (rotation disabled, jank-free), scale 1.02 over 100 ms; drop settle spring 200 ms; column reorder FLIP; swimlane collapse via grid-rows 200 ms; auto-scroll horizontal during drag |
| Perf | windowed per column; 10k cards total fine; card content is a pure component (memo by id) subscribed to its own entity |
| Budget | 7.5 KB gz lazy chunk `board`, prefetch on `Mod+B` hover/idle on list pages |

### 5.23 Timeline (roadmap, Gantt-like)
For roadmap, cycles planning, release timeline (planning.md section 3).
- Props: `rows[] {id, label, group, bars[] {id, start, end, progress, color, milestones[]}}`, `zoom: 'month'|'quarter'|'year'|'week'`, `range`, `today`, `dependencies[] {from,to,type}`, `onBarChange({id, start, end, via})` (drag/resize writes dates, audited server-side), `onBarOpen`, `readOnly`, `locale`/`weekStart`, `renderBar`.
- Rendering: DOM (not canvas) with absolutely positioned bars via `transform: translateX() ; width` set once per zoom (not animated), **vertical virtualisation** by row index (fixed row height) and **horizontal windowing** by date range (ruler tiles of fixed width, ~1.5 screens rendered); dependencies as one SVG overlay path layer limited to visible rows (batched `path d`). Above ~2k visible bars fallback to canvas for bars (a11y data kept in DOM list). Today line = 1 absolutely positioned element.
- Interaction: drag bar (move), edge handles (resize) via DnD engine with day snapping, tooltip showing dates while dragging, `Shift` disables snap, wheel zoom with `Ctrl/Cmd+wheel`, pan by drag on background or `Shift+wheel`, `Home` jumps to today.
- Keyboard: grid of rows; `ArrowUp/Down` row, `ArrowLeft/Right` focus previous/next bar in row (RTL: time still flows left-to-right in LTR languages; in RTL the whole axis mirrors, 6.8), `Enter` open, `Shift+Left/Right` shift selected bar by one unit, `Shift+Up/Down` resize end, `+/-` zoom, `Esc` cancel drag. Date edits always possible in the Property row as the non-drag alternative.
- ARIA: `role="treegrid"` for grouped rows (`aria-level`, `aria-expanded`), bar `role="gridcell"` with `aria-label="Project Alpha, 12 Jan to 3 Mar 2026, 40% done, at risk"`; dependency list available in a visually hidden table.
- Motion: none while panning; bar drag has no easing; zoom crossfade 140 ms.
- Print: render full range to pages (12). Lazy chunk `timeline` 9 KB gz; also exports to PNG/CSV (planning.md).

### 5.24 Graph (dependency graph / issue relations / workflow)
- Uses: issue relations, project dependencies, workflow transition diagram (admin-workflow.md), rule steps later (admin-automation canvas).
- Props: `nodes[] {id, label, kind, status, position?}`, `edges[] {from, to, type, label}`, `layout: 'layered'|'tree'|'manual'`, `direction` (RTL aware), `selection`, `onSelect`, `onNodeOpen`, `onConnect(from,to)` (editor mode), `minimap`, `zoom` (0.25-2).
- Rendering: SVG for <= 400 nodes (with `content-visibility` on off-screen subgroups), Canvas 2D above (hit-testing by spatial grid), edges as orthogonal/bezier paths. Layout: own layered layout (longest-path layering, barycenter ordering) in a worker, **0.6 KB gz and 1.4 ms p95 for 500 nodes / 750 edges measured (SL2)**. **Cycle handling (required, workflow transition graphs have cycles):** before layering, run an iterative DFS and mark each back edge as reversed; layer the resulting DAG; draw reversed edges in their real direction with an arrowhead at the original target and an `aria-describedby` note "loop back"; self-loops are drawn as a small arc on the node and ignored by layering; the result is deterministic (nodes visited in `id` order). **Long edges** spanning more than one layer get one dummy node per skipped layer (barycenter-ordered) so edges route around nodes. Known gap: about 19 % more adjacent-layer crossings than dagre on the 500-node test DAG; accepted. `elkjs` is not permitted without a licence decision (EPL-2.0 OR GPL-3.0, 436 KB gz) and dagre is rejected (D-ds-12). Test: cyclic fixture (3-cycle, self-loop, two cycles sharing a node) lays out without throwing and keeps every node on a layer. Pan/zoom by pointer capture + `transform: matrix` on one `<g>`.
- Keyboard: nodes are in a roving list sorted by layout order (`Tab` into graph, `ArrowKeys` move to the nearest neighbour in that direction, `Enter` open, `Shift+Arrow` extend selection, `C` to connect in editor mode then `Enter` on target), `+/-/0` zoom, `Esc` cancel. **Every graph has a list/table alternative** ("View as list") because spatial graphs are poor for screen readers.
- ARIA: `role="application"` is avoided; container `role="group" aria-label`, nodes `role="button"`/links with `aria-describedby` listing relations ("blocks DQ-12, blocked by DQ-4").
- Colour: edge types by dash style + label, not colour alone. Lazy chunk `graph` 8 KB gz estimate (renderer not built, UNMEASURED) + layout worker 0.6 KB measured.

### 5.25 Property row (details sidebar field)
The atomic unit of `ui/issue-detail.md` section 4 and inline create.
| | |
|---|---|
| Props | `label`, `icon`, `value` display node, `field` (descriptor from `field-config`: type, required, readOnly, customerVisible), `editor` (render prop returning Picker/Date/Text/Number editor), `mode: 'popover'\|'inline'`, `required`, `readOnly`, `locked` (admin-managed), `inherited` (default from team/project role defaults with "from Project X" hint), `pending`, `error`, `shortcut` (`S`, `P`...), `emptyLabel` ("No project"), `onChange` |
| Layout | label column fixed 112 px (compact 104) + value; container query below 360 px stacks vertically; row height `--dq-control-h`; label `--dq-text-secondary` `--dq-text-xs`; value `--dq-text-sm`; truncation with Tooltip |
| States | empty (muted placeholder, appears on hover as "+ Add"), hover (bg-hover on whole value), focus-visible, editing, saving (optimistic: shows new value instantly, `data-pending` dot when queued/offline), error (inline message below + `aria-invalid` + rollback toast), read-only (no hover affordance, `aria-readonly`), locked (lock glyph + Tooltip "Managed by an admin"), required-empty (asterisk, `aria-required`) |
| Keyboard | row is one tab stop (a `button` with `aria-haspopup="dialog"` or `listbox`); `Enter`/`Space`/the field shortcut opens the editor; in inline mode `Enter` commits, `Esc` cancels (value restored), `Tab` commits and moves to the next row; `Mod+Enter` commits in multi-line |
| ARIA | label associated with value button through `aria-labelledby` (label + value read: "Status, In progress, button") |
| Motion | none for value change; saved flash: background accent-subtle fade-out 400 ms (opacity only) |
| Group | `PropertyGroup` collapsible section (`aria-expanded`, grid-rows animation 200 ms), order configurable |
| Budget | 1.8 KB gz (editors are shared Pickers) |

### 5.26 Rich-text editor chrome (TipTap, ADR-007)
The editor itself is a lazy chunk (`editor`, size in the 7.5 lazy chunk map; **must not** enter the 180 KB first-load). This section specifies the *chrome* the kit owns.
- Components: `EditorFrame` (border, focus ring, min/max height, placeholder, autosave status "Saved"/"Saving"/"Offline - queued"), `BubbleToolbar` (on selection: bold, italic, strike, code, link, heading toggle, list toggle, comment `Shift+Q`), `SlashMenu` (typed `/` opens a Picker-style list anchored at the caret; commands: headings, lists, checklist, table, code, quote, image, mention, embed, divider), `MentionList` (`@` users/groups, `#` issues; Picker with async search, avatars), `BlockHandle` (drag handle at block start, `+` to insert; drag via DnD engine, keyboard `Alt+Up/Down` move block), `LinkPopover` (`Mod+K`), `TableControls`, `EmojiPicker` (lazy), `ImageNodeView` (placeholder with aspect ratio to avoid shift, progress overlay, alt text field required hint), `EmbedNodeView` (allow-listed hosts).
- Positioning: Floating UI virtual anchors from the ProseMirror selection rect; toolbars render in the layer root.
- Keyboard: markdown shortcuts and `Mod+B/I/K/Shift+S/Enter(checklist)` per 08-keyboard-shortcuts; `Esc` in the editor closes the open menu first, then blurs; `Tab`/`Shift+Tab` indent in lists, otherwise move focus out (**no keyboard trap**: `Esc` then `Tab` is documented in the editor help and in the a11y checklist); `Mod+Enter` submit (comment/create). The fixed toolbar (when shown) is `role="toolbar"`, roving, reached with `Shift+Tab` from the editor.
- ARIA: editor `role="textbox"` `aria-multiline="true"` `aria-label`/`labelledby` ("Description"), `aria-describedby` placeholder/hint; toolbar buttons `aria-pressed`; slash/mention lists use the Picker combobox pattern with `aria-activedescendant` **on the editor element**; checklist items `role="checkbox"`-equivalent via native input in node view; tables `role="table"` markup.
- Shadow DOM: ProseMirror must use `view.root` (shadow root) for `getSelection`/`elementFromPoint`; use the `contenteditable` host in the shadow DOM with `beforeinput` handling. **Verified (S3, D-ds-8 resolved): the editor runs in an OPEN shadow root in Chromium, Firefox and WebKit.** Required: `injectCSS: false` on every TipTap instance and our own stylesheet (TipTap/ProseMirror base rules in `pm-base.css`) adopted into the root (`adoptedStyleSheets` with a `<style>` fallback); popovers (slash, mention, bubble toolbar) rendered in the layer root inside the editor's root and positioned with Floating UI `computePosition` + `autoUpdate`; **never `attachShadow({mode:'closed'})`** (ProseMirror cannot read the selection on WebKit: `deepActiveElement` cannot descend a closed root); host-level shortcut scoping may use `composedPath()[0]` (open root); a modal `<dialog>` holding an editor must live in the shadow root, not in an iframe (a dialog inside an iframe cannot trap focus against the parent page). The editor is a **lazy chunk** (see 7.5). The **iframe** variant (served from a separate origin, ADR-003) is kept only as the untrusted-host fallback (ADR-003 iframe mode). Known observable globals: passive `document` `selectionchange` listeners and `window` `dragstart`/`dragend` listeners (React + ProseMirror + TipTap paste rules) and `ShadowRoot.prototype.getSelection` patched by ProseMirror where missing. Open item: a mount/unmount cycle leaks about 130 event listeners and about 0.3 MB heap per instance (identical in light DOM, unchanged by `editor.destroy()`, not root-caused); tracked as `F12:F12-U17` (mount/unmount leak test, F12 is owned by another writer) and F05 unit `F05-U29`. *Spike patch (Nov 19): S3 report 'Fixes required' 1-5, H5, Memory.*
- Content styling (`.dq-prose`): max 72ch, headings 20/16 semibold, lists with 24 px indent (logical), code blocks `--dq-bg-sunken`, tables bordered and scrollable, images `max-inline-size: 100%`, link underline; mirrors in RTL; `dir="auto"` on blocks.
- Autosave: debounced 600 ms to the mutation queue with `expected_version`; the chrome shows status; conflict 409 shows banner "This text changed. Review changes" (Diff viewer 5.36).
- Perf: editor mounts on focus/click for read-only content (view mode is plain rendered HTML from JSON via a 3 KB renderer, zero TipTap cost until edit); typing latency budget < 16 ms per keystroke.

### 5.27 Date and Time pickers
| | |
|---|---|
| Components | `DateField` (trigger + Popover calendar), `Calendar` (grid, month view, range mode), `TimeField`, `DateTimeField`, `DurationField` (estimates/worklog: "1h 30m", "2d", parses Jira-style), `RelativeDateInput` |
| Props | `value` (ISO date/datetime/duration), `onChange(iso\|null)`, `min/max`, `mode: 'single'\|'range'`, `granularity: 'day'\|'minute'`, `weekStart` (from prefs), `timezone` (from prefs; shows chip when different from the browser), `presets[]` (Today, Tomorrow, Next week, In 2 weeks, End of cycle, No date), `clearable`, `allowNatural` (default true), `disabledDates(date)` |
| Natural input | The field is an input: typing "tomorrow", "next fri", "in 3d", "12 Mar", "2026-03-12" is parsed by a small locale-aware parser (~1.5 KB, English default plus locale packs lazy); preview of the parsed date shown below the field; `Enter` commits |
| Keyboard (calendar grid) | `ArrowLeft/Right` (RTL swapped) day, `ArrowUp/Down` week, `Home/End` week start/end, `PageUp/PageDown` month, `Shift+PageUp/Down` year, `Enter`/`Space` select, `Esc` close, `T` today (while grid focused), range: `Enter` start then end, `Shift+Arrow` extends |
| ARIA | calendar `role="grid"` with `aria-labelledby` (month title), `aria-live="polite"` on month change, days `role="gridcell"` + `aria-selected`, `aria-current="date"` today, `aria-disabled`; each day button has a full-date `aria-label` ("Wednesday 12 March 2026") |
| Time | `TimeField` is segmented spinbuttons (`role="spinbutton"` hour/minute/period) or a typed input with a 15-minute list Picker; 24 h/12 h from prefs |
| Format | all rendering via `Intl.DateTimeFormat`/`Intl.RelativeTimeFormat` with prefs (date/time/number formats, ADR-009 and preferences.md); stored values are UTC ISO; due dates without time are date-only (no TZ shift) |
| Motion | month change slides 12 px + fade 140 ms (disabled for reduced motion) |
| Phone | Sheet with larger cells (44 px) |
| Budget | `datepicker` lazy chunk 6.0 KB gz (no moment/date-fns bundle; own date maths on `Date` + `Intl`) |

### 5.28 Composer (comments, replies, issue-create, inline add)
Single `Composer` used by comment box, reply, create modal description, inline quick add, sub-issue add (R11.1), customer reply, translate preview.
| | |
|---|---|
| Props | `variant: 'comment'\|'reply'\|'inline'\|'create'`, `value` (ADR-007 JSON doc), `onChange`, `onSubmit({doc, visibility, attachments})`, `visibility: 'internal'\|'external'\|null`, `onVisibilityChange`, `allowedVisibility[]` (customer members: external only), `toolbar` items, `canned` (picker), `translate` (preview toggle), `attachments`, `draftKey` (IndexedDB draft, restored on reopen), `placeholder`, `submitLabel`, `submitShortcut` (pref: `Mod+Enter` default or `Enter`), `disabled`, `pending`, `mentionWarnings` |
| Visibility toggle | segmented control `Internal \| External` (radiogroup `role="radiogroup"`, `role="radio"`), icon + text, **distinct surface**: internal uses `--dq-internal-bg/-border` (warm tint) and a lock icon with text "Internal note, customer cannot see this"; external uses neutral surface with a globe icon and text "Visible to customer". Switching to external as staff shows an inline confirmation chip once per session. Colour is reinforced by icon and text, never colour alone |
| Keyboard | `Mod+Enter` submit (or `Enter` per pref; `Shift+Enter` newline), `Shift+A` attach; toggle visibility with `Mod+Shift+Space I` (**proposal**, D-ds-9); `Esc` blurs and keeps the draft; `Mod+Z` undo in editor first (editor scope wins over global undo while focused) |
| ARIA | editor labelled "Write a comment" or "Reply to {name}"; submit button `aria-disabled` while empty; sending announces "Comment posted"; attachments list `role="list"` with remove buttons; progress via `role="progressbar"` |
| States | idle, focused (expands from 1 line to min 96 px over 140 ms, `max-height` 40 vh then scroll), typing, uploading (per attachment progress), sending (optimistic: appears in the thread immediately with `data-pending`), failed (stays in the thread with Retry/Discard, not lost), offline queued, draft restored banner |
| Motion | expand/collapse height 140 ms (height animation allowed here because the composer sits at the end of the content and does not reflow a virtualised list); sent message slides in 8 px + fade 160 ms |
| Budget | shell 3 KB gz; editor chunk lazy on first focus (prefetch on hover/idle) |

### 5.29 Empty state
Props: `icon` or `illustration` (name), `title`, `description`, `primaryAction` (Button with shortcut hint, e.g. "Create issue C"), `secondaryAction`, `tone: 'neutral'|'info'|'error'|'locked'`, `compact` (inline in a list), `code` (error code/request id). Variants by cause (see 6.5): **first-use** (invites action), **no-results** (cites the filter and "Clear filters"), **no-permission** (explains who can grant access, `role="status"`, admin contact), **error** (`role="alert"`, Retry + request id), **offline**. Layout: centred, max 360 px, icon 32 px (or 120 px illustration on pages), title `--dq-text-lg`, description `--dq-text-sm` secondary. Never animated except a 140 ms fade-in after 150 ms delay to prevent flash while data arrives. Heading level configurable (`as`).

### 5.30 Skeleton
Props: `variant: 'text'|'circle'|'rect'|'row'|'card'`, `lines`, `width`, `height`, `rows` (list helper using `--dq-row-h`), `delay` (default 150 ms), `staticOnly`. Skeletons exist **only** for the first ever load of a data set (ADR-012: no spinner for locally available data) and for lazy chunk fallbacks (`Suspense`). Shapes reproduce final geometry (same heights) so layout does not shift when data arrives. Shimmer: a single `::after` gradient moved with `transform: translateX()` over 1.4 s (compositor), disabled and replaced with a static tint under reduced motion or `data-motion=reduce`; container `aria-busy="true"` with a visually hidden "Loading..." status (`role="status"`); skeleton nodes `aria-hidden`.

### 5.31 Banner
Props: `tone: 'info'|'success'|'warning'|'danger'|'neutral'`, `title`, `children`, `icon`, `actions[]`, `dismissible` (+ `persistKey` in `user_prefs`), `placement: 'page'|'inline'|'global'`, `role` (`status` default, `alert` for danger/blocking). Standard banners: offline (global, shows queued count), read-only after permission loss ("You no longer have access to edit"), managed-by-admin setting, plan limit, conflict (`409`), connection lost/realtime degraded, impersonation ("Viewing as ..." persistent, not dismissible), import/export finished. Text + icon carry meaning; border-inline-start 3 px in tone colour. Enter: height via grid-rows 200 ms and fade; never pushes content while the user is typing (global banners overlay at the top bar level). 

### 5.32 Progress
- **ProgressBar** (`value` 0-100, `max`, `tone`, `segments[] {value, tone, label}` for stacked sub-issue states, `indeterminate`, `label`, `showValue`): `role="progressbar"` `aria-valuenow/min/max/valuetext` (indeterminate omits valuenow). Height 4 px (8 px prominent); animates `transform: scaleX` with origin at the inline start, 200 ms.
- **ProgressRing** (cycle/project): SVG, `size` 16-96, `strokeWidth`, centre content slot, `aria-valuetext="40 percent, 8 of 20 issues"`; transitions `stroke-dashoffset` 300 ms.
- **StepProgress** (wizards: import): `role="list"` with `aria-current="step"`.
- Percent text always visible somewhere (tooltip or label); colour by `tone` plus pattern (striped for "scope added") in HC.

### 5.33 Form controls
All controls are labelled through `Field` (below). Native elements underneath, custom skin only.
| Control | Key props | Keyboard / ARIA notes |
|---|---|---|
| `Field` | `label`, `description`, `error`, `required`, `optionalLabel`, `labelFor`, `layout: 'stack'\|'row'`, `children` | wires `htmlFor`, `aria-describedby` (description + error ids), `aria-invalid`, `aria-required`; error text has an icon, `role="alert"` only on submit-time errors, otherwise `aria-live="polite"`; errors never rely on colour |
| `Input` | `type`, `value`, `onChange`, `prefix`, `suffix`, `clearable`, `size`, `invalid`, `readOnly` | native; `Esc` clears if `clearable` and non-empty; `autocomplete` explicit; `inputmode` for numbers |
| `Textarea` | `autoGrow`, `maxRows`, `counter` | auto-grow via `field-sizing: content` where supported, else a measured mirror (single read per input event) |
| `NumberField` | `min`, `max`, `step`, `unit`, `format` | `role="spinbutton"`, `ArrowUp/Down` step (`Shift` x10), `Home/End` min/max, locale-aware parsing |
| `Select` (native) | `options` | native `<select>` for simple lists on phone; Picker for rich/long lists on desktop |
| `Checkbox` | `checked: boolean\|'indeterminate'` | `Space` toggles, indeterminate via `aria-checked="mixed"`, 16 px box in a 24 px target |
| `RadioGroup` | `value`, `options` | `role="radiogroup"`, roving, arrows move+select |
| `Switch` | `checked` | `role="switch"`, `Space`, label states text-visible ("On"/"Off" for HC), thumb translate 140 ms spring |
| `SegmentedControl` | `value`, `options` | `role="radiogroup"` visual tabs; arrows |
| `Slider` | `min/max/step/value\|range` | `role="slider"`, arrows, `PageUp/Down`, `Home/End` |
| `ColorField` | `value` hex, palette, `contrastAgainst` | palette grid `role="listbox"`; shows contrast result text; hex input |
| `IconField` / `EmojiField` | `value` | lazy `icon-picker` chunk, grid `role="grid"` + search |
| `FileDrop` | `accept`, `maxSize`, `multiple`, `onFiles`, `capture` (phone camera) | button + drop zone + paste; progress per file; keyboard through the button |
| `KeyValueList` / `TagInput` | | roving chips, `Enter` adds, `Backspace` removes last |
| `ShortcutRecorder` | `value`, `onChange`, `conflicts` | button enters capture mode (`aria-live` "Press the new shortcut"), `Esc` cancels, conflict warning with replace/keep |
Form layout rules: single column up to 560 px, two columns only on desktop; label above input in dialogs, left column in settings pages (row layout, container query to stack); required marked by text "Required" or `*` with `aria-required`, not colour; inline validation on blur, summary on submit with link list that moves focus to the first invalid field (`role="alert"` summary, WCAG 3.3.1/3.3.3); autosave settings pages show a "Saved" status (`aria-live="polite"`), draft/publish pages (workflow, fields, roles, rules) show a sticky "Draft" bar with Discard / Review changes (Diff viewer) / Publish.

### 5.34 Matrix table (admin permission, field-config, transition matrices)
Used by `ui/admin-access.md` (roles x permissions), `ui/admin-fields.md` (fields x issue types/teams x visible/required/customer...), `ui/admin-workflow.md` (transition from x to), notification prefs (type x channel).
| | |
|---|---|
| Props | `rows[] {id, label, group, description, locked}`, `columns[] {id, label, group, description}`, `cells` (lookup `(rowId, colId) => {state: 'allow'\|'deny'\|'inherit'\|'na', source, locked, reason}`), `states` (which cycle: e.g. `['inherit','allow','deny']`), `onCellChange({row, col, next})`, `onRowToggle`, `onColumnToggle`, `onBulk(selection, next)`, `diffAgainst` (published version: marks changed cells), `filter`, `showOnlyDifferences`, `sticky: {firstColumn: true, header: true}`, `density`, `readOnly` |
| Structure | `role="grid"`; header cells `columnheader` (scope), first column `rowheader`; grouped rows collapsible (`aria-expanded`); built on VirtualTable machinery (row virtualisation past 60 rows, column windowing past 24) |
| Cell | a button with an **icon + text-for-AT** per state (check = allowed, minus = denied, dash/ghost check = inherited allowed, empty = not applicable); inherited cells show the source in Tooltip ("Inherited from Workspace role Member"); colour tinted (accent-subtle for explicit, neutral for inherited) but shape differs; HC adds border style (solid explicit, dashed inherited) |
| Keyboard | arrow keys move cell focus, `Space`/`Enter` cycles to the next state, `Shift+Space` previous, `A`/`D`/`I` set allow/deny/inherit (grid scope only), `Mod+A` select all in focus row/column, `Shift+Arrow` rectangular selection, `Mod+C`/`Mod+V` copy/paste a cell value across selection, `Esc` clears selection, `Home/End`, `Mod+Home/End`; the row/column header buttons toggle the whole row/column with a Menu ("Allow all", "Deny all", "Reset") |
| ARIA | each cell `aria-label="{row label}, {col label}: Allowed, inherited from Member role"`; changes announced "Delete issue for Developer: denied"; `aria-readonly` for locked; selected cells `aria-selected` |
| Diff | changed cells carry a corner marker (a triangle shape) and `data-changed`; a legend; "Review changes" opens the Diff viewer in table mode |
| Motion | none (data-dense) except 80 ms cell colour change |
| Budget | `matrix` lazy chunk 5.0 KB gz (on top of `table`) |

### 5.35 Charts primitives
Used by dashboards.md, cycles (burndown, velocity), project burn-up, SLA stats. SVG primitives on `d3-shape` and `d3-array` (ISC) with about 40 lines of own `scaleLinear`/`scaleBand`/tick helpers (SL2, Nov 20: `d3-scale` adds 8.7 KB gz and the three-module stack at 20.87 KB gz fails the 20 KB gate; uPlot, Chart.js, ECharts, Plot and Lightweight Charts are NO-GO in `spikes/reports/SL2-report.md`; the own primitives of D-ds-11 are the documented fallback). Stacked bar and area need fill patterns (hatch, dots, cross-hatch) or direct end labels because marker and dash cannot encode fills. The focusable plot is the `role="img"` element itself with `aria-label` and `aria-describedby` (table); a scrolling "Show as table" container needs `tabindex="0" role="region" aria-label`; listeners only on the plot element, never `window` (size in the 7.5 lazy chunk map, D-ds-11: do not import them whole) rather than a chart framework (Recharts/ECharts exceed the lazy budget and fight Shadow DOM tooltips). Chunk `charts`.
- Primitives: `ChartFrame` (responsive via `ResizeObserver`, `viewBox`, padding), `Axis` (time/linear/band, ticks via `Intl`), `Grid`, `Line`, `Area`, `Bar` (grouped/stacked), `Dot/Scatter`, `Donut`, `Sparkline` (16 px tall, no axes, used in table cells), `ReferenceLine` (today, target date, scope line), `Legend` (toggle series, `role="group"` buttons `aria-pressed`), `Tooltip` (crosshair, snaps to nearest point, shows all series, uses Popover in layer root), `Brush` (range select), `ChartTable` (accessible data table).
- Interaction: pointer move updates one crosshair element via `transform` (no React render per move); click point/segment => `onDrill(datum)` (opens filtered issue list, dashboards.md); keyboard: the chart is `role="img"` with a focusable plot `tabindex=0`, `ArrowLeft/Right` move between data points (RTL swapped), `ArrowUp/Down` between series, `Enter` drill, `Esc` leave; tooltip content mirrored into a live region ("Mar 12: 14 open, 9 closed").
- A11y: `aria-label` summary + `aria-describedby` hidden data table (toggle "Show as table" visible); series use **colour + marker shape + dash pattern**; palette 2.4; text 12 px minimum; contrast 3:1 for marks, 4.5:1 for labels.
- Perf: > 2,000 points are downsampled (LTTB) in the analytics response or worker; Canvas renderer for > 5,000 marks (same props); no animation on data refresh (cross-fade 140 ms for first draw only; auto-refresh is silent). TV mode: scale factor token `--dq-tv-scale: 1.5` and 18 px minimum text.
- Export: `toSVG()` -> PNG for scheduled snapshots (server-side renders its own; client export only for "Download PNG").

### 5.36 Diff viewer
Uses: draft vs published (roles, fields, workflow, rules: admin docs), description history (issue-detail), document version compare (knowledge-docs.md), 409 conflict review, blueprint apply preview.
| | |
|---|---|
| Props | `before`, `after`, `kind: 'text'\|'json'\|'richtext'\|'table'\|'config'`, `layout: 'unified'\|'split'` (default split above 720 px container, unified below), `context` (lines around hunks, default 3), `wordLevel` (true), `onResolve(hunkId, 'ours'\|'theirs')` (conflict mode), `labels {before, after}`, `collapsedUnchanged`, `renderEntity` (for config diffs: human labels instead of raw JSON) |
| Engine | line diff + word diff in a worker (`diff` (jsdiff 9.x, BSD-3-Clause) in the `diff` worker, SL3 GO Nov 20: `lines` and `words` are the only engine primitives and every call passes `maxEditLength` (default 2000) or `timeout` (200 ms), falling back to replace-whole-block when it returns `undefined`; own Myers sketch is the documented fallback; lazy chunk `diff`, size in 7.5); `richtext` diffs ProseMirror JSON by block then word on text nodes (marks shown as underline/strike in context), `config` diffs by entity id (added / removed / changed fields) with a summary list first ("3 added, 1 removed, 5 changed"). **JSON key order (decision Nov 20, SL3):** the `json` and `config` kinds take `keyOrder: 'ignore' | 'respect'`, default `'ignore'` (object keys are sorted before diffing, because JSON objects are unordered by RFC 8259 and a pure reorder is noise; array order always counts). `'respect'` skips the sort and is one flag in the normaliser, so a customer who wants order-sensitive diffs needs no migration and no new engine; expose it as a per-caller prop first and a workspace setting only on request. Both modes have fixture tests (SL3 fixture J7) |
| Rendering | virtualised lines (fixed `--dq-row-h-sm`, monospace), sticky hunk headers, line numbers `aria-hidden`, additions `+` / removals `-` gutter signs **plus** tint (not colour only), moved/unchanged collapsed with "Show 24 unchanged lines" button |
| Keyboard | `]` / `[` (within the viewer scope) or `Alt+Down/Up` next/previous change, `Enter` on a collapsed block expands, `U` toggle unified/split (viewer scope), `Mod+F` find, conflict mode: `1` keep mine, `2` take theirs, `3` edit |
| ARIA | `role="table"` (split: two columns with `aria-label`), each change group `role="rowgroup"` inside `role="table"` (`role="group"` fails axe, SL3) `aria-label="Change 3 of 12: removed 2 lines, added 3"`, `<ins>`/`<del>` elements for inline words with visually hidden "added"/"removed" prefix; summary status live region |
| Motion | none |
| Print | prints with signs and patterns, no colour dependence |

### 5.37 Mock-proven layers (added Nov 20, owner decision N14 b; the mock is evidence, these are the specs)
The mock UI (`draqen-mock-ui/src/ui-kit`, 142 components) proved a settings-page and draft/publish layer the sections above lacked. Each entry below is a kit component; props are the mock's, behaviour follows 5.1 conventions. The nine admin page specs describe only their differences from this pattern.

| Component | Purpose and contract | Notes |
|---|---|---|
| `SourceBadge` | Setting source chip: `inherited` (neutral), `overridden` (accent), `locked` (warning, lock icon) plus optional `from` ("Workspace"); X1 inheritance vocabulary | Never colour only: icon and text |
| `SettingRow` | One setting: label, hint, control slot, source badge, lock state, "reset to inherited" button (`onReset`); control disabled when `locked` | Row height is content-driven (not virtualised); the control slot owns its own label (`aria-label`) |
| `PrefRow` | `SettingRow` + `Select` or `Switch` for one preference (`kind`, `options`, `overridden`, `locked`, `from`, `onReset`); store-free | Used by the Preferences UI (`ui/preferences.md`) and workspace default pages |
| `DraftPublishBar` | Sticky bar shown only when `dirty`: "Draft . N unpublished changes", Review changes (opens Diff viewer 5.36), Discard, Publish (`busy`) | `role="region"`; the draft/publish pattern for workflows, fields, rules, blueprints, roles |
| `EntitlementLock` | Renders children when the plan has `feature`, else a lock card (or inline chip) naming the required plan and an upgrade slot | Reads capabilities from the shell provider |
| `PermissionGate` | `mode`: `hide` (default), `disable` (inert with tooltip), or `fallback`; reads `can(perm)` from the shell provider | UI convenience only; the server enforces |
| `SyncStatus` | Offline and queued-writes indicator: Popover with the outbox list (`queued`, `conflict`, `failed`), per-item resolve (`mine`/`theirs`) and discard | Backed by the F26 `useSyncStatus`; text and tone, not colour only |
| `FilterChips` | Active filter chips "Field op value" with remove and "Clear all" | Row of `Chip`s, `role="list"` |
| `DiffFileTree` (with `TreeView`) | Changed-file tree of a code review: group by type or directory, category filters (tests, generated), viewed state, thread counts | Specified with `CodeDiffView` below |
| `CodeDiffView` | Code diff viewer requested by F29 (section 9.4 of `features/F29-code-reviews.md` is the spec; 5.36 is the text/config Diff viewer); lazy chunk, size in 7.5 | Own viewer (vanilla core, React shell) on the 5.36 `diff` worker; no library fits the 15 KB lazy budget (SL3: CodeMirror merge 84.5 KB gz, `@pierre/diffs` 78.7 KB, Monaco 683 KB, react-diff-view 17.4 KB without an engine). Baseline: 20,000 rows, p95 frame <= 18 ms, 111 DOM rows |
| `SortableList` | Reorderable list: pointer-drag the grip, keyboard reorder (`Alt+Up/Down` within a list) through `useReorderKeyboard` (F26-U45) with polite announcements | Implemented in the mock; own DnD engine per 4.4 (SL1: no library adopted) |

**Layers (design-system component layering, N14).** Components sit in four layers; a layer may import only from layers above it in this list: (1) `_core` (layer root, labels, announcer, capabilities context); (2) primitives (Button, Chip, Icon, Popover, Select, Switch, TreeView); (3) composites with no data access (SettingRow, PrefRow, SourceBadge, FilterChips, DraftPublishBar, SortableList, DiffFileTree, CodeDiffView); (4) shell-connected wrappers (EntitlementLock, PermissionGate, SyncStatus read provider contexts only, never the store directly). Feature code composes layers 2 to 4; features never reach into `_core`.

**Settings page template (one pattern for the admin specs).** Page header; sections of `SettingRow`s; sticky `DraftPublishBar` for draft-capable pages; `EntitlementLock` around gated sections; `PermissionGate` around actions. Live-apply pages (preferences) skip the bar. `ui/admin.md` and the `admin-*.md` specs describe fields and differences only.

---

## 6. Cross-cutting rules

### 6.1 Modes (embedded, fullscreen, standalone)
- Embedded: `<draqen-app>` is `display:block; block-size:100%; min-block-size:0`; scroll happens in our own panes (`.dq-main`), never the host page scroller, so sticky headers and virtualisation have a stable scroll root. `--draqen-header-offset` feeds `scroll-padding` and the fullscreen top inset.
- Fullscreen: host element switched to `position: fixed; inset: 0; z-index: var(--draqen-fullscreen-z)` (inline custom properties set from inside the component through the element's own `style`, an allowed write).  The browser Fullscreen API is not used (F26 D-F26-8; 08-keyboard-shortcuts: Draqen fullscreen is not browser fullscreen). `Esc` leaves (LayerManager: only when no layer is open). Event `draqen:mode` fired. Layers keep working because they live inside the shadow root.
- Standalone: our own `<html>` owns the page, View Transitions allowed (6.2), service worker/PWA allowed (responsive-pwa.md), `meta theme-color` follows `--dq-bg-app`.
- Customer layout (`member_type=customer`): same kit, comfortable density default, reduced chrome; no new components.

### 6.2 Animation recipes and View Transitions
All recipes: transform/opacity only, `--dq-dur-*`/`--dq-ease-*` tokens, interruptible (CSS transitions or Web Animations, never JS timers), and disabled by 6.3.

**Peek open** (list row -> panel)
```css
.dq-peek { translate: calc(24px * var(--dq-dir)) 0; opacity: 0; will-change: transform, opacity; }
.dq-peek[data-state="open"] { translate: 0 0; opacity: 1;
  transition: translate var(--dq-dur-slow) var(--dq-ease-out), opacity var(--dq-dur-base) linear; }
.dq-peek[data-state="closed"] { transition-duration: var(--dq-dur-base); transition-timing-function: var(--dq-ease-in); }
```
`--dq-dir` is `1` (LTR) or `-1` (RTL). Content is rendered from the store in the same frame (no skeleton); heavy tabs mount after `requestIdleCallback`. When the user presses `J/K`, only the content crossfades (100 ms) and the panel does not move.

**List reorder / insert / remove (FLIP, <= 40 rows)**
```js
// primitives/flip.js
/** @param {Map<string,DOMRect>} first @param {HTMLElement[]} els */
export function playFlip(first, els, { duration = 200, easing = 'cubic-bezier(.2,0,0,1)' } = {}) {
  for (const el of els) {                                    // 1 read pass
    const f = first.get(el.dataset.id); if (!f) continue;
    const l = el.getBoundingClientRect(); const dy = f.top - l.top;
    if (Math.abs(dy) < 1) continue;
    el.animate([{ transform: `translateY(${dy}px)` }, { transform: 'none' }], { duration, easing }); // 2 write pass
  }
}
```
Read all rects first, then write all animations (no thrash). Rows entering get opacity 0 -> 1 over 140 ms; rows leaving collapse after a 140 ms fade only when the removal was user-triggered. Virtualised lists snapshot only rendered rows.

**Toast**: 5.13. **Dialog / popover**: 5.10, 5.7. **Drop settle**: overlay animates to the target rect with `--dq-ease-spring`, 200 ms.

**Stagger**: none in lists (feels slow). Allowed only for onboarding checklist (40 ms step, max 5 items).

**View Transitions API**
- Allowed only in standalone and fullscreen modes. Reason: `document.startViewTransition` snapshots the *whole document* and blocks host interaction for the duration, and its `::view-transition-*` pseudo-elements are styled from the document, not the shadow root, which breaks our no-global-CSS rule in embedded mode.
- Use cases: (1) row -> full-page issue morph (shared `view-transition-name: dq-issue-title` on the row title and the page title, set by JS just before the transition on exactly one element each), (2) list <-> board layout switch crossfade, (3) peek expand to full page.
- Implementation: `withTransition(update)` helper: `if (!supports || reduced || mode==='embedded' || longTask) return update(); document.startViewTransition(update)`. Names are assigned dynamically and removed on `finished`. Document stylesheet for `::view-transition-group(dq-*)` is injected once, namespaced.
- Scoped view transitions on elements (`element.startViewTransition`, newer Chromium) would remove the embedded limitation; **verify availability** before enabling (D-ds-10). Everywhere else FLIP provides the same morph on the element itself.

### 6.3 Reduced motion
`data-motion="reduce"` on `dq-root` is set when `prefers-reduced-motion: reduce` matches (pref "system") or user pref "Reduce motion" is on (host cannot override the user; user can force on). CSS:
```css
.dq-root[data-motion="reduce"] { --dq-dur-fast: 1ms; --dq-dur-base: 1ms; --dq-dur-slow: 1ms; --dq-dur-layout: 1ms; --dq-dur-page: 1ms; }
.dq-root[data-motion="reduce"] .dq-skeleton::after { animation: none; }
.dq-root[data-motion="reduce"] :where([data-fade]) { transition: opacity 80ms linear; }  /* opacity only fades kept */
@media (prefers-reduced-motion: reduce) { .dq-root[data-motion="system"] { /* same overrides */ } }
```
Rules: no parallax, no auto-scrolling except user-initiated; no auto-playing carousels (TV mode rotation has Pause, WCAG 2.2.2); smooth-scroll off (`scroll-behavior: auto`); drag overlay follows pointer (not decorative motion); spinner remains (it is status) but slows to 1.5 s rotation or becomes an animated-dots-free "Loading..." text; JS animation paths read `matchMedia` once and update on change; Web Animations helpers (`playFlip`) early-return.

### 6.4 Icon strategy
- **Source:** base set **Lucide** (ISC licence), 24 px grid, 1.5 px stroke, rounded caps, restyled via `currentColor`; custom icons for domain glyphs (status family, priority family, issue types, SLA clock variants, git, cycle, project, roadmap, triage, customer, "internal", integrations brand marks in a separate set with their own licence notes). Brand logos for integrations are loaded as images from the integration catalogue, not bundled.
- **Pipeline:** `scripts/build-icons.js` reads `icons/svg/*.svg` (SVGO-optimised), emits `icons/generated/<Name>.js` (one tiny function component per icon, ~250 B gz, `export default`) and `icons/registry.json` (name -> chunk for the picker). Inline SVG, **no sprite** (sprites via `<use>` cannot reference across shadow roots reliably, and a sprite forces all icons into the first load).
- **Tree-shaking:** import by path or named export from a `sideEffects: false` barrel; ESLint rule `no-icon-star-import`; CI report of icons in the core chunk (budget 3 KB gz total core icons, about 40 icons). Page-specific icons live in the page chunk.
- **Sizes:** 12 (dense metadata), 14 (inside chips, rows), **16 default**, 20 (buttons lg, top bar), 24 (empty states), 32 (empty states hero). The glyph is drawn on a 16/20/24 grid; do not scale 24 down to 12 (use the dedicated 12 variants for the status family). `width/height` always set (no layout shift). Optical alignment: icon box is `1.25em` high with `vertical-align: -0.2em` in text.
- **Accessibility:** decorative icons `aria-hidden="true" focusable="false"`; meaningful standalone icons carry `role="img"` + `aria-label` (status, priority icons in rows are announced by an adjacent text or `aria-label` on the row cell).
- **RTL:** icons that imply direction (chevrons, arrows, back/forward, undo/redo, list indent, send, progress) get `.dq-icon--mirror` (`transform: scaleX(-1)` under `[dir=rtl]`); icons with real-world handedness (clock, check, play, text-bold) never mirror.
- **User-chosen icons** (team icon, issue type icon, custom field icons): curated 180 icons + emoji; picker chunk `icon-picker` lazy; stored as `icon:<name>` or `emoji:<char>`; unknown name renders a fallback glyph.
- **Dynamic glyphs** (StatusIcon with fill %, PriorityIcon, ProgressRing) are SVG components with props, not static files.

### 6.5 Illustration and empty-state rules
- Illustrations are rare: max **6** shared spot illustrations (first-use, no results, no permission, offline, error, success/all done). Single-colour line art using tokens (`stroke: var(--dq-text-tertiary)`, one accent stroke), inline SVG <= 2 KB gz each, `role="img"` with alt, or `aria-hidden` when title/description repeat it; they are lazy and not in the core chunk.
- Usage: pages and large panes get illustration (96-120 px); lists, pickers, tabs, widgets get icon-only compact empty states. Never illustration inside dialogs, tables, or the peek.
- Every empty state answers: what is this place, why is it empty, what can I do (one primary action with its shortcut). Distinguish **first-use** (inviting), **filtered-empty** (names the filter, one-click clear), **no permission** (never says "empty"; says what is hidden), **error** (what failed, retry, request id), **loading-failed offline** (cached state offered).
- No humour in error or permission states. No cartoon characters. No emoji in system text (users' content only).
- Customer layout: friendlier tone, same structure.

### 6.6 Microcopy and content design guidelines
Voice: direct, calm, specific, short. Sentence case everywhere (titles, buttons, menu items). Product terms come from terminology settings via `t('entity.*')`; never write "issue" directly in a component.
| Rule | Do | Don't |
|---|---|---|
| Buttons are verbs + object | "Create issue", "Save view" | "OK", "Submit", "Yes" |
| Destructive actions say what is lost; prefer **Undo** over confirm | toast "Deleted DQ-123. Undo" | "Are you sure?" for reversible deletes |
| Confirm only the irreversible/expensive, and name the object | "Delete workflow 'Support'? 41 issues will be remapped." (button "Delete workflow") | "Delete" / "Cancel" only |
| Errors: what happened, why if known, what to do | "Couldn't move DQ-123 to Done. A resolution is required. Add one" | "Error 422", "Something went wrong" |
| Always keep a request id on server errors | "Request ID 7f3a... Copy" | hide it |
| Empty states: purpose + action | "No issues match these filters. Clear filters" | "Nothing here" |
| Placeholders are examples, not labels | label "Title", placeholder "Short summary" | placeholder as only label |
| Numbers and plurals via ICU | `{count, plural, one {# issue} other {# issues}}` | "issue(s)", string concatenation |
| Time | relative < 7 days ("3 h ago", with absolute date in Tooltip), else absolute by prefs | mixed formats |
| No exclamation marks, no "please", no "simply/just", no blame ("You entered an invalid...") | "Enter a valid email" | "Oops!" |
| Keyboard hints near actions | `Kbd` in Tooltip/menu | long help text |
| Customer-facing text is plain, no internal jargon (gate, triage, SLA) unless the workspace renamed it | | |
- Key naming `ui.<area>.<element>.<kind>` (e.g. `ui.issue.status.picker.placeholder`); one sentence per key; no HTML in strings (use `<b>` rich-text tags mapped to components); keys are stable, never reused for different text; pseudo-locale `en-XA` and `ar-XB` (RTL pseudo) in CI.
- Length budgets (English source, to leave room for expansion): button <= 20 ch, tab <= 16 ch, menu item <= 32 ch, toast title <= 60 ch, description <= 140 ch, tooltip <= 80 ch, empty-state title <= 40 ch.
- Overridable strings (terminology overrides, and `ui_string_overrides` for support and white-label use, not exposed in admin per `ui/admin-workspace.md`) can break layout: all containers must tolerate 3x length (truncate + Tooltip) and fallback when an override is empty.

### 6.7 Accessibility checklist (WCAG 2.2 AA), applies to every feature
Perceivable
- [ ] 1.1.1 Non-text content has text alternatives; decorative icons hidden.
- [ ] 1.3.1/1.3.2 Real landmarks, headings in order (`h1` per route in the page title, `h2` sections), lists/tables use semantic markup; DOM order equals visual order (CSS `order` and absolute positioning do not reorder reading).
- [ ] 1.3.4 Orientation: no portrait/landscape lock. 1.3.5 Input purpose: `autocomplete` tokens on profile fields.
- [ ] 1.4.1 Colour is never the only signal (status, priority, SLA, internal/external, diff, chart, matrix all have shape/text).
- [ ] 1.4.3/1.4.6-lite Contrast 4.5:1 text, 3:1 large (CI pair check, 3.4). 1.4.11 Non-text 3:1 (controls, focus, icons, chart marks).
- [ ] 1.4.4 Resize text to 200 % without loss (px tokens scale via `--dq-font-scale`; browser zoom works; test 200 % in the catalog). 1.4.10 Reflow at 320 CSS px width with no 2-D scrolling except data tables/boards/timelines (which have their own scroll containers and card fallbacks).
- [ ] 1.4.12 Text spacing override does not clip (no fixed heights on text containers except virtual rows, which truncate with Tooltip). 1.4.13 Hover/focus content dismissible, hoverable, persistent (Tooltip rules 5.6).
Operable
- [ ] 2.1.1 Everything works with keyboard (DnD, resize, matrix, graph, timeline have key alternatives). 2.1.2 No keyboard trap (editor: `Esc` then `Tab`). **2.1.4 Character key shortcuts**: single-key shortcuts only fire in our shortcut scope and can be turned off or remapped (preferences "disable single-key shortcuts", host option `shortcuts="none"`).
- [ ] 2.2.1 Timing: toasts pause on hover/focus; actionable errors persist; session timeouts warn. 2.2.2 Moving content (shimmer, TV rotation) has pause/off.
- [ ] 2.3.1 No flashing > 3/s. 
- [ ] 2.4.1 Skip links; 2.4.2 title per route; 2.4.3 focus order logical; 2.4.6 clear headings/labels; **2.4.7 focus visible (2.9)**; **2.4.11 focus not obscured (sticky bars use scroll-padding)**.
- [ ] 2.5.1 Gestures have simple alternatives; **2.5.7 Dragging movements** have non-drag alternatives (keyboard + "Move to..." menu + date fields for timeline); **2.5.8 Target size >= 24 x 24 CSS px** (`--dq-hit-min`, 44 on coarse); 2.5.3 Label in name (visible label text is contained in the accessible name, shortcuts in `aria-keyshortcuts` not in the name); 2.5.4 motion actuation not required.
Understandable
- [ ] 3.1.1/3.1.2 `lang` on root from user language and `lang` on user-generated content when `source_lang` differs (translation, ADR-009).
- [ ] 3.2.1/3.2.2 No context change on focus or input (pickers commit on explicit choice). **3.2.6 Consistent help** (help/shortcuts entry at the same sidebar bottom position everywhere). 3.2.3/3.2.4 consistent navigation and identification.
- [ ] 3.3.1-3.3.4 Errors identified in text, suggestions given, destructive/financial actions reversible or confirmed; **3.3.7 Redundant entry** (create-more keeps values, drafts restored, no re-asking known data); **3.3.8 Accessible authentication** (auth is host/realm owned; no cognitive tests in our views, paste allowed in all inputs).
Robust
- [ ] 4.1.2 Name, role, value for every custom widget (patterns in section 5 follow the WAI-ARIA APG); 4.1.3 Status messages via live regions (Announcer 4.6).
Process: axe-core in every story (Playwright) must be clean; manual screen reader passes for each new component pattern (NVDA+Firefox, VoiceOver+Safari, TalkBack on the phone layout) logged in the catalog's "A11y" tab; keyboard-only run-through recorded per feature; HC and forced-colors snapshots in VRT.

### 6.8 RTL mirroring
- `dir` is set on `dq-root` from the UI language (`ar`, `he`, `fa`, `ur`); user content blocks use `dir="auto"` and `unicode-bidi: plaintext`/`isolate`; issue keys, numbers, code, URLs, Kbd are wrapped `<bdi dir="ltr">`.
- **Logical CSS only**: `margin-inline`, `padding-block`, `inset-inline-start`, `border-start-start-radius`, `text-align: start`, `float: inline-start`. Stylelint (`stylelint-use-logical`) forbids `left/right/margin-left/...` except in documented cases (timeline axis, charts' time axis keeps direction of text; `transform` in JS uses `--dq-dir`).
- Mirror: layout order (sidebar on the right), chevrons/arrows (6.4), progress fill origin, sliders, tab indicator, toast position, peek panel side, drawer side, breadcrumbs separators, back/forward buttons, list indent, `ArrowLeft/Right` meaning in Tabs/Menus/Grid/Board/Timeline/Calendar (swap handled once in `primitives/keys.js` via `horizontalKey(event, dir)`), swipe gestures, scroll origin (negative `scrollLeft` in RTL is handled in VirtualTable and Timeline helper).
- Do not mirror: media controls, clocks, check marks, logos, text formatting icons (bold/italic), number order, time-axis charts for numbers (axis direction follows locale convention: RTL languages mirror the axis, Latin numerals stay LTR), code blocks.
- Test: every story has an RTL variant in VRT (7.4); pseudo-locale `ar-XB` mirrors text for fast checking.

### 6.9 i18n-safe layout
- Text expansion: design for +40 % (German/Finnish), +100 % for very short strings (< 10 chars), -30 % for CJK width but taller line-height (`line-height` 1.6 for `lang` ja/zh/ko via `:lang()`). Use `min-width: 0` on flex children, `flex-wrap` on toolbars, `overflow-wrap: anywhere` in cells with user content, `text-wrap: balance` for titles and `pretty` for descriptions.
- No fixed-width buttons or tabs; Property row label column is `minmax(104px, 35%)`; fixed-height rows truncate (ellipsis + Tooltip).
- No text in images; no concatenated sentences; ICU message format for plurals/gender/select (ADR-009); dates/numbers through `Intl` with user prefs; first weekday from prefs; sort with `Intl.Collator(locale, {numeric: true})`; case-folding with `toLocaleLowerCase(locale)` (Turkish i).
- Shortcut display uses the layout-independent `code` mapping but shows the localised key label; non-Latin keyboard layouts: bindings match `event.code` for letters when `event.key` is non-Latin.
- Fonts: system fallback per script; avoid `font-synthesis` faux italics for CJK; `lang` attribute selects `font-family` additions.
- Pseudo-locale pipeline (`en-XA`: accents + 40 % padding + brackets `[!! Cr3ate !!]`) runs the whole VRT suite once per release; overflow detection test (`scrollWidth > clientWidth` on `[data-i18n-check]` elements) fails CI.

### 6.10 Responsive via container queries
The root and major panes are containers, so an embedded 700 px area behaves like a tablet regardless of window width (responsive-pwa.md).
| Name | Container width | Layout |
|---|---|---|
| phone | < 640 | single column, bottom tab bar, drawer nav, full-screen peek/detail, bottom sheets for pickers/filters/menus, cards instead of tables, comfortable density, 44 px targets |
| tablet | 640 to 1023 | sidebar rail (52 px), peek overlays, board horizontal scroll, 44 px targets on coarse pointers (`--dq-hit-min`, N7) |
| desktop | >= 1024 | docked sidebar, peek docked or overlay, tables, multi-pane inbox |
`@container` conditions cannot read custom properties, so breakpoints are literals, kept in one file `styles/breakpoints.css` (documented comment block) and mirrored in JS `primitives/useContainerSize.js` (one `ResizeObserver` per root publishing `data-bp="phone|tablet|desktop"` on `dq-root`; JS uses the attribute for behaviour such as Sheet vs Popover, not `window.innerWidth`).
```css
.dq-root { container: dq-app / inline-size; }
.dq-pane { container: dq-pane / inline-size; }       /* peek, details, inbox preview, widgets */
@container dq-app (max-width: 639px)  { .dq-sidebar { display: none; } .dq-tabbar { display: flex; } }
@container dq-app (min-width: 640px) and (max-width: 1023px) { .dq-sidebar { inline-size: var(--dq-sidebar-rail-w); } }
@container dq-pane (max-width: 479px) { .dq-property-row { grid-template-columns: 1fr; } }
@media (pointer: coarse) { .dq-row { min-block-size: 44px; } }   /* media queries still work in shadow roots */
```
Component-level breakpoints use the nearest named container (`dq-pane`) so a peek at 520 px stacks its two-column issue detail even on a wide window. Orientation and safe areas: `env(safe-area-inset-*)` on tab bar, sheets, sticky action bars (standalone/PWA only).

### 6.11 Density
`data-density` (2.8) is the only switch; components never branch on density in JS except VirtualList (reads `--dq-row-h` once via `getComputedStyle` at mount and on density change). Per-view density (saved view display option) sets the attribute on the view's container rather than the root (`.dq-view[data-density]`), so tokens cascade. Customer members default comfortable; user preference wins; coarse pointers floor control height at 44 px (one table owns it: 2.8 `--dq-hit-min`; tablets and phones both use 44 px, N7).

### 6.12 Print styles
Printable: issue detail (with comments and history), KB articles, release notes, dashboards (page-per-row), roadmap, reports, diff. Not printable: lists/boards (use export).
```css
@media print {
  .dq-root { --dq-bg-app: #fff; --dq-bg-surface: #fff; --dq-text-primary: #000; --dq-text-secondary: #333; color-scheme: light; background: #fff; }
  .dq-sidebar, .dq-topbar, .dq-tabbar, .dq-layer-root, .dq-composer, .dq-toolbar, .dq-hover-actions, .dq-skeleton { display: none !important; }
  .dq-main, .dq-pane { overflow: visible !important; block-size: auto !important; contain: none !important; }
  .dq-peek { position: static; inline-size: auto; box-shadow: none; }
  :where(h1, h2, h3, .dq-property-group) { break-after: avoid; }
  :where(.dq-comment, .dq-property-row, tr, figure, .dq-diff-hunk) { break-inside: avoid; }
  a[href^="http"]::after { content: " (" attr(href) ")"; font-size: 11px; }
  [data-collapsed="true"] > .dq-collapsible-body { display: block !important; }   /* expand collapsed sections */
  @page { margin: 16mm 14mm; }
}
```
Virtualised lists in print show everything up to 500 rows then a "N more rows not printed. Use Export" notice. Print header shows workspace name, route title, user locale date and `Printed by` (no tokens/URLs with secrets). Forced light theme; status/priority keep shape+text (colour optional).

### 6.13 Performance rules (no layout thrash, containment, budgets)
1. **Read then write.** Batch DOM reads (rects, sizes) before writes in one rAF; helpers `measure(fn)` / `mutate(fn)` queue work to a single frame. No `getBoundingClientRect`, `offsetHeight`, `scrollTop` reads inside loops or scroll handlers (except the one `scrollTop` read in virtual lists).
2. **Fixed geometry** wherever possible (row heights, card heights, avatar boxes, image `width/height`/`aspect-ratio`, `contain-intrinsic-size`) so layout never depends on content arrival.
3. **Containment:** `contain: layout paint style` on rows/cards/panels; `contain: strict` on scrollers with explicit size; `content-visibility: auto` on long non-virtualised blocks (history entries, comment threads, KB sections, dashboard widgets below the fold) with `contain-intrinsic-size`. Never on elements that need to be found by browser find-in-page *and* are short; never on focusable-first elements inside virtual rows.
4. **Compositor-only animation** (2.11). `will-change` only during animation. No animating `box-shadow`, `filter: blur` on large areas, `backdrop-filter` (only on the small command-menu scrim, and off in HC and low-power: gated by `@media (prefers-reduced-transparency: reduce)` and a perf flag).
5. **Event handling:** passive listeners for scroll/touch/wheel; pointermove work in rAF; `ResizeObserver` instead of window resize; `IntersectionObserver` for lazy visibility; delegate events at list level (one click handler for all rows via `data-id`).
6. **React:** per-row selector subscriptions (ADR-012); `React.memo` on row/card/chip; stable callbacks via `useEvent`-style ref pattern; `startTransition` for filter/layout/route changes, urgent updates for typing/selection; no inline object props to memoised children; context only for rarely changing values (theme, dir, i18n), never for lists; lists never `map` over all 10k ids (windowed); `useDeferredValue` for the filter input -> results; Suspense boundaries per pane with the previous content kept (no spinner flash).
7. **Main thread budget:** long task < 50 ms; query/filter/sort/group in the worker; diff, parser, ramp derivation, layout (graph) in workers; JSON parse of the bootstrap in the worker; images decode async; `requestIdleCallback` for prefetch and non-urgent mount (polyfilled with `setTimeout` on Safari).
8. **Network/asset:** lazy chunks prefetched on hover/idle (`<link rel=modulepreload>` injected by the router prefetcher on pointerenter with 50 ms intent delay); fonts preloaded; images `loading="lazy"` + dimensions; no layout-affecting late CSS (lazy chunks adopt their sheet before mount).
9. **Memory:** no unbounded caches in components; tooltip and popover DOM reuse; unmount offscreen heavy widgets (charts) via IntersectionObserver.
10. **Measure:** `performance.mark/measure` built into `LayerManager`, VirtualList, Picker open, Command open, Peek open; user-timing names `dq:<component>:<phase>` collected in dev overlay and in Playwright traces (interaction budgets 15-performance-budget.md); INP and long-task reporting to telemetry (sampled).

### 6.14 Modern web platform policy (audit applied Nov 19; owner decision: best option for the product)
Source: `draqen-mock-ui/MODERN-WEB-AUDIT.md`, guides from `modern-web-guidance` (search it first for any UI work). Binding for `draqen-ui` and ui-kit.

| Topic | Rule |
|---|---|
| Browser support | Evergreen Chromium, Firefox, Safari 16.4+ (D-ds-20). Baseline **Widely available** features are used without fallbacks. **Newly available** features (Popover, `light-dark()`, view transitions, `content-visibility`, Trusted Types, `:user-invalid`) only with a guide-backed fallback or feature detection. **Limited availability** features (CSS anchor positioning, `interestfor`, `closedby`, customizable `<select>`, Temporal, Sanitizer API, `moveBefore`) are progressive enhancement only. Polyfills load conditionally, never unconditionally |
| Positioning | Floating UI stays the primary positioner for Popover, Menu, Picker, Tooltip (anchor positioning is not in Firefox). Revisit when anchor positioning is Baseline in all three engines (D-ds-14) |
| Text scale | All font sizes, line heights and control heights that carry text are `rem` tokens (`--dq-text-*` are rem, 1 rem = 16 px; the 13/14 px density sizes become 0.8125/0.875 rem times `--dq-font-scale`). No `font-size: Npx` in component CSS (stylelint `declaration-property-unit-disallowed-list`). Layout must survive 200 % browser text zoom and OS text scale (WCAG 1.4.4, 1.4.12). `<meta name="text-scale">` is an optional enhancement in standalone mode only |
| IME-safe Enter | Any text input, inline cell editor or row editor that submits, commits or adds on `Enter` must ignore the key while composing: `if (e.nativeEvent.isComposing \|\| e.keyCode === 229) return;`. Provided once by `useImeSafeEnter` in the input kit; components must not hand-roll `onKeyDown` Enter handlers. `Mod+Enter` sends are exempt |
| Sanitisation | All HTML the UI inserts (`dangerouslySetInnerHTML`, `innerHTML`: Prose, comments, peek, inbox, Mermaid SVG, markdown, diff content) goes through the **single** module `platform/sanitize` and nowhere else (ESLint bans `dangerouslySetInnerHTML` outside it). Implementation: native Sanitizer API (`setHTML`) where available as progressive enhancement, otherwise DOMPurify (lazy chunk) with the same allow-list (ADR-007: no scripts, no event handlers, `javascript:`/`data:` URLs rejected, `rel="noopener noreferrer"` on links). Rich text is rendered from the TipTap JSON by our own renderer, not from stored HTML. **Server side**: JSON to HTML for emails and notifications is sanitised on the server per ADR-007 (`internal/richtext`), the client never trusts server HTML either. Trusted Types in report-only mode for the embed (allow-listed policy name `draqen-sanitize`) |
| Reorder keyboard | Every drag surface (SortableList, Board, TreeView, WidgetGrid, Timeline bar, Sidebar reorder) has a non-pointer path: a drag handle with move buttons or `[`/`]` (Board columns) / `Alt+Up/Down` (reorder within a list) keys, a polite live-region announcement of the new position (`"Moved Fix login to position 2 of 7"`, debounced about 500 ms), and an explicit `.focus()` on the moved item. `moveBefore()` is used when present, else `before()`/`append()` plus re-focus |
| Reduced motion | The `data-motion` tokens (6.3) are the only mechanism; view transitions, drawers, dialogs and toasts are covered and tested. Toast timers pause on hover and focus (WCAG 2.2.1) |
| Dialog and popover | Dialog uses native `<dialog>` with `showModal()` (5.10) inside the shadow root; `closedby="any"` is progressive and the click-outside handler stays as the mandatory fallback; scroll lock via `overscroll-behavior: contain` on the layer root. Invoker commands (`command`/`commandfor`) only behind `invokers-polyfill` feature detection. Native `popover` attribute is used for Menu/Popover top-layer promotion where `HTMLElement.prototype.popover` exists, with the existing Floating UI layer root as the fallback (D-ds-14). Adoption is gated on the shadow-root spike unit F26-U46 |
| View transitions | `document.startViewTransition` only in standalone and fullscreen (D-ds-10) behind `if (document.startViewTransition)` and `prefers-reduced-motion`; everywhere else the FLIP recipes (6.2) apply |
| Container queries | Mandatory for responsive components (D-ds-20); viewport media queries only for the shell |
| Colour scheme | `color-scheme` on the root; theming stays on `--dq-*` token switching. `light-dark()` is allowed only with a token fallback because it needs Safari 17.5 |
| Forms | `:user-invalid` styling on native controls in addition to the JS `aria-invalid` (kept); explicit `autocomplete` values |
| Shadow DOM ARIA | `aria-labelledby`, `aria-controls`, `aria-describedby` references stay inside one shadow root; the layer root lives inside the shadow root; `:host-context()` is not used |
| Work units | F26-U42 (`platform/sanitize`), U43 (rem tokens and lint), U44 (IME-safe Enter kit), U45 (reorder keyboard kit), U46 (dialog and popover spike), U47 (tests) in `features/F26-ui-shell-sync-engine.md` section 10 |

---

## 7. Engineering conventions (no TypeScript)

### 7.1 Folder layout under `src/ui-kit`
```
src/ui-kit/
  index.js                      # public barrel (named exports only, sideEffects:false)
  tokens/        tokens.json  build-tokens.js  semantic.css  themes/{default,host,workspace,user}.css  ramp.js
  styles/        reset.css  base.css  breakpoints.css  print.css  sheets.js  layers.css
  primitives/    layer/ focus/ positioner/ dnd/ virtual/ announcer/ keys.js flip.js measure.js useContainerSize.js
  icons/         svg/  generated/  registry.json  Icon.js
  components/
    Button/
      Button.jsx           # component only
      Button.css           # styles (class prefix dq-button)
      Button.types.js      # JSDoc typedefs only
      Button.stories.jsx   # CSF3 stories (7.4)
      Button.test.jsx      # Vitest browser-mode tests
      index.js             # export { Button } from './Button.jsx'
    Picker/ ...            # larger: Picker.jsx, PickerList.jsx, PickerTrigger.jsx, usePickerState.js, scoring.js
  patterns/                # compositions used by features (PropertyGroup, IssueRowShell, FormSection)
  test/                    # shadow-harness.js, axe.js, vrt config
  docs/                    # catalog MDX-free markdown notes, per-component a11y logs
```
Feature code imports `@/ui-kit` only (alias); features never import from inside a component folder. Chunks: each lazy component folder has an `entry.lazy.js` that dynamic-imports the component and its sheet.

### 7.2 Naming
- Components `PascalCase.jsx`; hooks `useThing.js`; plain modules `camelCase.js`; CSS file = component name in kebab-case (`button.css` is also accepted; pick one: **`Component.css` same case as the component**, D-ds-13).
- CSS classes `dq-<component>` and `dq-<component>__<part>` (BEM-lite, no modifiers: state/variant through `data-*` attributes). Custom properties local to a component `--dq-<component>-<thing>` (e.g. `--dq-picker-max-h`).
- Props: booleans without `is`/`has` prefixes (`disabled`, `loading`); callbacks `onX`; render props `renderX`; slots `children`; refs `ref`. Events from components give `(value, meta)`.
- Test ids: `data-testid` banned in kit components; tests use roles and labels (it doubles as an a11y test).
- Strings: i18n keys only; story files may use literals.

### 7.3 Small-files rule and JSDoc typing
- **File <= 200 lines (hard 300), function <= 40 lines, component props <= 12 (else group in an options object or split)**, one exported component per file, no more than one `useEffect` per concern. Enforced by ESLint (`max-lines`, `max-lines-per-function`, `max-params`, `complexity`).
- Split pattern: `X.jsx` (render) + `useXState.js` (state machine/reducer, unit-testable) + `xLogic.js` (pure functions) + `X.css` + `X.types.js`.
- JSDoc conventions (checked with `// @ts-check` + `jsconfig.json` `{"checkJs": true, "strict": true}` using `tsc --noEmit` **as a linter only**, no `.ts` files, no build step):
```js
// @ts-check
/**
 * @typedef {Object} ButtonProps
 * @property {'primary'|'secondary'|'ghost'|'danger'|'link'} [variant='secondary']
 * @property {'sm'|'md'|'lg'} [size='md']
 * @property {boolean} [loading]
 * @property {(event: React.MouseEvent<HTMLButtonElement>) => void} [onClick]
 * @property {React.ReactNode} children
 * @property {React.Ref<HTMLButtonElement>} [ref]
 */

/** @param {ButtonProps & React.ButtonHTMLAttributes<HTMLButtonElement>} props */
export function Button({ variant = 'secondary', size = 'md', loading, children, ref, ...rest }) { /* ... */ }
```
  Rules: typedefs in `*.types.js`; shared domain types imported with `@typedef {import('../../types/issue.js').Issue} Issue`; generics via `@template T`; `@callback` for handler types; no `any` (use `unknown` + guard); entity shapes generated from OpenAPI into JSDoc typedefs (`api-client/types.js`); every exported function documented; no PropTypes; default values in the destructuring and in `[name=default]` JSDoc.
- Lint set: `eslint-plugin-react-hooks`, `jsx-a11y` (recommended + strict), `eslint-plugin-jsdoc`, custom rules (no `document.*` access in kit except via `primitives/dom.js`, no hard-coded colours, no physical CSS properties, icon imports), `stylelint` (tokens-only values, logical properties, layer names).

### 7.4 Component catalog, visual regression, a11y tooling
- **Catalog: Ladle** (Vite-native, supports JS/JSX, fast HMR, CSF stories). Stories are **CSF3-compatible** (`export default {title}`, named exports with `args`/`play`) so Storybook (React-Vite) can be adopted later without edits. No TypeScript, no MDX required (docs in markdown next to the component). Global decorator mounts every story inside a **real shadow root** with the production adopted sheets, `dq-root` attributes, and a toolbar for **theme (light/dark/HC/forced-colors), density, direction (LTR/RTL), motion (normal/reduce), font scale, language (en, `en-XA`, `ar-XB`), container width (phone/tablet/desktop)**. Because the host is the same `<draqen-app>` bootstrap, what you see is what ships.
- Story set per component: Default, all variants, all states (hover/focus/pressed forced by data attrs or `play`), loading/empty/error, long text (3x), RTL, dense, and a `play` interaction test of the keyboard contract.
- **Visual regression:** Playwright screenshots over the static Ladle build: matrix {theme 3 x density 2 x dir 2} for primitives and a reduced matrix for patterns/pages; Chromium + WebKit (Firefox weekly); threshold 0.1 % pixel ratio, animations disabled, fonts loaded, fixed clock; baselines stored in the repo (Git LFS) or CI artifact store; diffs reviewed in the MR; Chromatic is an optional SaaS swap (D-ds-5). Updates require reviewer approval label.
- **Automated a11y:** `@axe-core/playwright` on every story in each theme (HC included), failing on serious/critical; keyboard contract tests via `play` + Playwright `keyboard`; contrast table check (`tokens:check`).
- **Perf tests:** Playwright traces for scripted interactions (open peek, open command menu, scroll 10k rows, drag a card): assert user-timing marks, long tasks, INP; bundle checks with `size-limit` per chunk and per component entry (7.5), failing the MR when exceeded.
- **Catalog also hosts:** token tables auto-generated from `tokens.json` (colour swatches with contrast numbers), icon gallery, motion playground (durations/easings), keyboard map from `shortcuts.json`, component API tables generated from JSDoc (`jsdoc-to-markdown`/`react-docgen` JS mode).

### 7.5 Bundle budget and lazy chunk map
First load (gzip, **excluding lazy chunks**) must stay <= 180 KB (15-performance-budget; raised from 150 KB by the product owner, D-ds-4 answered Nov 17). Allocation, **updated to the measured numbers of the S5 spike** (Spike patch (Nov 19), S5 report 'Slice table' and 'Doc changes required' 1; allocations sum to 170 KB, leaving 10 KB under the cap that may only be used with a documented waiver):
| Slice | Budget (gz) | Measured (S5 skeleton) |
|---|---|---|
| React 19.3 + ReactDOM (own copy in shadow module; `react-dom/client` only) | **66 KB** (was 55) | 65.7 isolated, about 61 attributed in-app, brotli 56.6: over the old 55 KB slice by 6-11 KB, inherent to React 19.3.1 |
| Redux Toolkit (`createEntityAdapter` only, no RTK Query in first load) + react-redux + **custom table-driven router** | **14 KB** (was 24) | 10.9 (RTK+react-redux+immer+reselect 10.2, custom router 0.7). react-router 8.5 would be +12 KB, TanStack Router +25 KB: neither fits |
| Sync client shell (engine worker incl. raw `idb` wrapper, bootstrap, delta apply, mutation queue, hybrid transport client; main-thread client) | **10 KB** (was 17) | 2.7 (stub with real code paths; ADR-012 and the F26 spike S7 refine). **No Dexie** (+29 KB, would break the allocation) |
| App shell + route table + i18n runtime + core catalog (en) | **18 KB** (was 24) | 10.5 (600 generated keys; real ICU messages compress worse, assume 10-12 KB) |
| **ui-kit core** (tokens CSS 3 KB, primitives 6 KB, Button/IconButton/Chip/Avatar/Tooltip/Popover/Menu/Picker/Dialog/Toast/Tabs/Sidebar/Breadcrumbs/Property row/VirtualList/Empty/Skeleton/Banner/Progress/Field/Input/Checkbox/Switch, 40 icons; includes `@floating-ui/dom` 4.8 KB and CSS 3.5 KB measured) | **35 KB** | 13.8 with stand-ins; real components land 1.5-2.5x higher, so the allocation stays |
| Slack for growth | 27 KB (was 15; absorbs the React overshoot and the stand-in growth) | not used (4.2 unattributed bundler overhead) |
| **Total allocated** | **170 KB** (cap 180 KB) | **107.8 KB gz / 92.6 KB brotli** first load measured for the skeleton (entry 105.4 + sync worker 2.5; raw 375.6 KB). This is a floor for the chosen stack, not a forecast |
**First-load budget statement (S5, binding):** first-load JS <= 180 KB gz (hard cap), <= 160 KB target, CI soft warning at 165 KB; the first-load graph is entry + static imports + the sync worker; the CSS part <= 12 KB gz. The stack that fits is **custom router + raw `idb` in a worker**; the router/IDB matrix (skeleton, gz): custom + idb 107.8; custom + Dexie 136.8; react-router + idb 119.6; TanStack + idb 132.3 (+Dexie 161.3). Kit rules from S5 H7: icon factories must be `/*#__PURE__*/`, the kit `package.json` declares `"sideEffects": ["**/*.css"]`, and the lint rule `no-eager-heavy-import` plus `scripts/check-lazy.mjs` run in CI (a single-component import must not pull all 40 icons: Button 0.50 KB vs 2.12 KB before the fix). Escape hatch only if the cap is ever threatened: a Preact compat alias (-56 KB) changes ADR-003's own-React-copy rule and needs a product owner decision (not adopted).
Per-component targets (JS + CSS gz, enforced by `size-limit` in `.size-limit.json`; all 17 measured stand-ins pass, expect real components at 1.5-2.5x; the positioner target 3.5 means own code only, Floating UI itself is 4.8 KB shared): Button 1.5, IconButton 0.8, Chip/Badge 1.2, Avatar 1.6, Tooltip 1.4, Popover 2.2 (+3.5 positioner shared), Menu 3.4, Picker 4.9, Dialog 2.6, Sheet/Drawer 2.8, Toast 2.2, Tabs 1.8, Sidebar 5.0, Breadcrumbs 1.0, Property row 2.0, VirtualList 3.9, Empty/Skeleton/Banner/Progress 3.5 together, Form controls 4.5 together, Command menu 4.2. Any component over its target needs a documented waiver.

Lazy chunk map (loaded on demand, prefetched by the stated trigger):
| Chunk | Contents | Size (gz) | Prefetch trigger |
|---|---|---|---|
| `editor` | TipTap core + ADR-007 v1 extensions, editor chrome, Floating UI glue | **140-160 KB** (was 110-130; S3 measured 143.4 KB without React for the v1 set; S5 measured 149.6 KB for a full StarterKit; waiver approved to 160, see ADR-007 amendment) | focus/hover on any editable text, idle after first issue open |
| `editor-extras` | tables (+14.3 KB measured), task list, embeds, emoji data | **16 KB** tables/tasks (was 25; embeds/emoji data counted separately when built) | on slash-menu use |
| `command` | command menu providers (heavy) | 3 KB | idle after load |
| `filter` | filter builder + query editor + parser | 8 KB | hover on Filter button, idle on list routes |
| `table` | VirtualTable + column picker | 6 KB | hover on layout toggle |
| `board` | Board (the 3 KB dnd primitive lives in the `dnd` chunk) | 7.5 + 3 KB | `Mod+B` hover, idle on list routes |
| `matrix` | matrix table (admin) | 5 KB | admin route entry |
| `datepicker` | calendar, natural-language parser | 6 KB | focus/hover on a date property |
| `timeline` | roadmap/gantt | 9 KB | roadmap route hover |
| `graph` | graph + layout worker | 11 KB | open "Graph" view |
| `charts` | chart primitives + d3 parts | **12.2 KB gz measured (SL2)** with `d3-shape` + `d3-array` + own scales, all eight chart types, canvas path, LTTB, tooltip, keyboard and table; limit 20 KB; `d3-scale` as well is 20.9 KB and fails, so it is not imported; no `document` use at import | dashboard/cycle route hover |
| `diff` | diff engine + viewer | 9.4 KB gz measured (jsdiff worker 4.6 + own viewer sketch 4.8, SL3); budget 15 KB; syntax highlighting is a separate `highlight` chunk: Shiki worker core 56.2 KB gz plus 0.8 to 15.3 KB gz per grammar loaded on demand (71.5 KB gz for a first TypeScript highlight; SL3b) | "Review changes", history tab |
| `icon-picker` | curated 180 icons + emoji | 14 KB | open the picker |
| `illustrations` | 6 spot SVGs | 8 KB | first empty state |
| `locale-<lang>` | ICU catalog, date parser packs | 6-12 KB | user language |
| `inbox`, `issue-detail-tabs`, `admin-*` | page chunks | per page | route hover/idle |
*Spike patch (Nov 19): `editor`, `editor-extras` and `charts` rows follow S3 H4 (143.4 KB + 14.3 KB) and S5 'Lazy chunk table' (149.6 / 15.8 / 21.0 KB); `diff` measured 3.4 KB (budget 6 KB kept); `graph`, `timeline`, `datepicker`, `board`, `table`, `filter` not yet measured.*
Chunk rules: no chunk imports another page's chunk; shared code goes to `core` only if used by >= 3 routes or in the first paint path; `import()` is always triggered by an explicit prefetcher so first use has no waterfall (editor and datepicker are fetched before the user finishes moving the pointer to the field).

---

## 8. Smoothness checklist (every feature must pass before merge)
Mark each item in the MR template. "N/A" requires a one-line reason.
**Speed and data**
1. No spinner for data that exists locally; skeleton only on first-ever load of that dataset; the first paint of a route uses cached data.
2. Mutation feedback is optimistic (< 100 ms), rolls back with an actionable toast, and offers Undo (`Mod+Z`) for reversible actions.
3. Lists that can exceed 100 rows are virtualised with fixed row height; 10k-row scroll recorded at 60 fps in a Playwright trace.
4. Heavy code (> 10 KB gz) is a lazy chunk with a prefetch trigger; no waterfall on first use; bundle limits pass.
5. No work > 50 ms on the main thread in the interaction trace; filter/sort/group/search run in the worker.
**Motion and layout**
6. Animations use only transform/opacity, tokens for duration/easing (120-200 ms), are interruptible, and honour reduced motion; nothing animates during scroll.
7. No layout shift: images, avatars, skeletons, icons, async content have reserved size; CLS = 0 in the trace.
8. No layout reads inside loops/scroll handlers; reads then writes batched; no forced reflow in the profile.
9. Layout is correct at phone/tablet/desktop container widths, in compact and comfortable density, with +40 % text and 3x admin-renamed labels.
**Keyboard and focus**
10. Every action is reachable by keyboard, has a command-menu entry and, where frequent, a shortcut from `shortcuts.json`; no shortcut conflicts.
11. Focus is never lost on re-render, optimistic update, sync delta, layer close or route change; focus ring visible and not obscured.
12. Roving tabindex in lists/grids/toolbars (one tab stop), `Esc` closes the topmost layer only, no focus trap except modals, no keyboard trap in editors.
13. Drag-and-drop has a keyboard alternative and a non-drag (menu) alternative with announcements.
**Surfaces**
14. Popovers/menus/tooltips/dialogs portal into the layer root of the shadow tree (or into the open dialog), position with the shared Positioner, and work in the embedded, fullscreen and standalone modes.
15. Modal depth <= 2; destructive reversible actions use Undo toast rather than confirm dialogs.
16. All states designed: loading (first load), empty (first-use/filtered/no-permission), error (retry + request id), offline/pending, read-only/locked, conflict.
**Quality**
17. Colour is never the only signal; contrast checks pass in light, dark, HC, forced-colors; axe is clean on all stories.
18. All strings via `t()` with ICU plurals; terminology respected; RTL variant reviewed; pseudo-locale run has no overflow.
19. Works inside the Shadow DOM harness in Chromium, Firefox and WebKit; no globals; no `document.*`.
20. Print and phone behaviour considered (or explicitly N/A); VRT baselines updated and reviewed; component documented in the catalog.
21. Telemetry/user-timing marks added for the interaction; budget in `15-performance-budget.md` still met.

---

## 9. Decision log (D-ds)
Defaults are what the build team implements unless overridden. Open questions that need an owner choice are in `review/ui-design/DECISIONS-NEEDED.md`.

| ID | Decision | Default | Why / alternative |
|---|---|---|---|
| D-ds-1 | Headless primitives: own thin primitives + Floating UI, or Radix/Ariakit (ADR-003 option) | **Own primitives + `@floating-ui/dom`**; revisit only if Menu/Combobox a11y cost exceeds 3 weeks | Radix packages each add bytes and use `document.activeElement`/body portals; the 180 KB budget and Shadow DOM focus bugs favour owning ~15 KB of code. Fallback: Ariakit with custom portal container |
| D-ds-2 | Dynamic style writes (`style.setProperty`, adopted per-instance sheets) vs strict CSP hosts | **Allow `setProperty` on our own nodes**; document `style-src-attr` requirement; fallback adopted sheet per instance if CSP blocks | Needed for resize, theme, virtual positions. Iframe mode (ADR-003) for strict-CSP hosts |
| D-ds-3 | Drag-and-drop engine | **Own pointer-events engine (1 to 2 KB gz measured) confirmed by SL1**; dnd-kit rejected (31.9 KB gz lazy chunk, document-level listeners, `document.body` nodes by default) | Smaller, shadow-safe, no React re-render per move. dnd-kit costs ~12 KB and uses document listeners |
| D-ds-4 | First-load budget realism | **ANSWERED Nov 17: raised to 180 KB gz** (was 150 KB); allocation in 7.5. **CLOSED with actuals (Spike patch (Nov 19), S5): skeleton first load 107.8 KB gz; React is 10.7 KB over its old slice, absorbed; allocation re-based in 7.5**; lazy rules unchanged | The extra 30 KB is shared between shell, hybrid sync transport and ui-kit; if the spike shows > 180 KB, move sync shell parts lazy before asking for more |
| D-ds-5 | Visual regression host | **Playwright screenshots in CI + baselines in repo (LFS)** | Chromatic is easier and paid; choose if team wants hosted review UI |
| D-ds-6 | Default typeface | **Inter Variable ("Draqen Sans") self-hosted**, system fallback; option `font-source=system\|host` | Closest to Linear feel; licence OFL. Alternative: system-ui only (0 KB, less polished) |
| D-ds-7 | Default accent and brand look | **Indigo #5E6AD2 default** with neutral cool tint; workspace branding overrides | Placeholder until real brand exists; contrast verified |
| D-ds-8 | TipTap/ProseMirror inside Shadow DOM | **RESOLVED (Spike patch (Nov 19), S3): open shadow root, `injectCSS:false`, own stylesheet adopted into the root, popovers in the layer root; closed root NO-GO (WebKit); slot/light fail the hostile-host-CSS case; iframe only as the untrusted-host fallback** (see section 5.26 shadow bullet and the ADR-003 amendment) | Spike run on Chromium 159, Firefox 159, WebKit 27.2 (real Safari and real IME on FF/Safari not tested, tracked in the F05/F12 test plans) |
| D-ds-9 | New shortcuts not in Linear's list: sidebar collapse (`Mod+\`), composer visibility toggle (`Mod+Shift+Space I`), `[` / `]` column move on boards, timeline `Shift+Arrow` nudge | **Adopt as listed** and add to `shortcuts.json` / `08-keyboard-shortcuts.md` marked "Draqen"; rebindable | Need keyboard parity for new features; verify no host/browser conflicts (esp. `Mod+\`) |
| D-ds-10 | View Transitions | **Standalone + fullscreen only**, feature-detected with a no-animation fallback and reduced-motion respected (6.14); FLIP elsewhere; adopt scoped element transitions once verified in Chromium and Safari | Whole-document snapshot hazards in embedded mode |
| D-ds-11 | Chart library | **Own SVG primitives with hand-copied `scaleLinear`/`line` (~12 KB lazy)**, Canvas above 5k marks (Spike patch (Nov 19), S5: d3-scale/shape/array as-is measure 21 KB gz, so do not import them whole) | ECharts (~100 KB+) / Recharts (~50 KB) too heavy; fewer chart types needed |
| D-ds-12 | Graph layout engine | **Own layered layout in a worker (0.6 KB gz measured, 1.4 ms p95 for 500 nodes, SL2)** with cycle handling and long-edge dummy nodes; dagre rejected (15.6 KB, 536 ms p95 in Firefox); `elkjs` not permitted without a licence decision (EPL-2.0 OR GPL-3.0, 436 KB gz) | Keeps graph chunk small for relations/dependencies |
| D-ds-13 | CSS file naming and strategy | **Plain CSS per component, `Component.css`, `dq-` prefixed classes, `@layer`**; no CSS Modules, no Tailwind | Shadow DOM already isolates; fewer build transforms; stylelint enforces tokens. Alternative: CSS Modules for hashed names |
| D-ds-14 | CSS anchor positioning / native Popover API as primary | **Popover API (top layer) where available + Floating UI math, Floating UI stays primary; anchor positioning only when Baseline in all three engines (audit Nov 19, 6.14)** | Avoids host `transform`/`overflow` clipping now |
| D-ds-15 | Single-key shortcut policy for a11y (WCAG 2.1.4) | **On by default for staff, always user-disableable, host attribute `shortcuts="none"`; customer members default off** | Meets 2.1.4; customers rarely need them |
| D-ds-16 | Default density and font size | **Compact 13 px for staff, comfortable 14 px for customers** (R11.4); user override | Matches discovery; 13 px must pass legibility review with Inter |
| D-ds-17 | Icon set licence/source | **Lucide (ISC) + custom domain icons**, no brand fonts | Alternative: Phosphor (MIT), Tabler (MIT) if Lucide coverage is thin |
| D-ds-18 | Theme editor scope for users | **Users: mode, accent, density, font size, contrast, motion; no free-form colour overrides in v1** (custom theme JSON only for workspace admins) | Prevents unreadable personal themes; HC mode overrides anyway. Discovery R2.3 said "custom themes": confirm who may create them |
| D-ds-19 | Toast stack position and duration | **Bottom start, 5 s (8 s with Undo), errors persistent** | Matches Linear-like feel; configurable later |
| D-ds-20 | Minimum browser support | **Evergreen Chromium, Firefox, Safari 16.4+** (adoptedStyleSheets, container queries, `:has`, `<dialog>`); older Safari gets `<style>` fallback but not tested for VRT. **Policy (audit Nov 19, 6.14): Widely available features without fallback; Newly available only with a guide-backed fallback; Limited availability is progressive enhancement only; the Safari 16.4 floor is kept (owner decision)** | Container queries are mandatory for responsive-pwa.md |
| D-ds-21 | Pseudo-locale and RTL in CI from Phase 1 | **Yes** (`en-XA`, `ar-XB`, RTL stories) even if Arabic UI ships later | Retrofitting logical CSS later is expensive |
| D-ds-22 | Where the token JSON lives for non-JS consumers (email templates, server-rendered KB/public site) | **`tokens.json` published as a package asset and consumed by the Go server for email/KB themes** | One brand source across UI, emails and public site (admin-workspace.md branding) |
| D-ds-23 | Modern web platform rules (audit Nov 19): rem text tokens, IME-safe Enter, single sanitise module, keyboard reorder with live announcements, native dialog adoption plan | **Adopted as in 6.14**; work units F26-U42 to U47; native `<dialog>` switch and native popover only after spike F26-U46 passes in the shadow root | Owner decision: best option for the product; WCAG 1.4.4, 2.2.1, security |
| D-ds-24 | Review follow-up answers (batch 12, Nov 20) | N3 b: `.dq-root` em anchor and three font steps; N4 a: no user custom themes; N6 a + per-platform bindings; N7: 44 px coarse hit target; N11: libraries for DnD, charts, diff after one-day spikes SL1-SL3 (results Nov 20: DnD no library, charts d3-shape + d3-array only, diff jsdiff engine + own viewer); N14: mock-proven layers added (5.37); N19 c: corrected palette recorded in 2.2 and CI contrast check | See `features/DECISIONS-ANSWERED.md` batch 12 |
