# S3: TipTap / ProseMirror inside Shadow DOM (Wave 0, D-ds-8, 3 days)

Read `README.md` "Common rules" first. Sources: `design-system.md` line 778 and D-ds-8, ADR-003 (UI embedding gotchas), ADR-007 (rich text), `features/F12` section 9 (Shadow DOM bullets, editor chunk 220 KB gz), `features/F26` (shadow root, portals).

## 1. Goal
Prove the editor (TipTap 2/3 on ProseMirror with the ADR-007 v1 extension set) works correctly inside a real Shadow DOM in Chromium, Firefox and WebKit, covering selection, IME/composition, drag handles, clipboard, popovers/portals and accessibility. Pick the editor placement: (a) inside shadow root, (b) `contenteditable` host in light DOM via `<slot>` with scoped CSS, (c) same-origin iframe.

## 2. Why it matters
Blocks the Composer, issue detail description, comments and Documents. Decides D-ds-8 and the shape of `F12:F12-U17` (shared editor package) and F26 portal strategy (`F26:F26-U02`). It is the only editor risk that cannot be fixed later without rework.

## 3. Hypotheses and thresholds
Test cases are priority P0 (must pass) or P1 (should pass; workaround allowed). A case passes only if the automated assertion passes in that browser.
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | P0 cases pass inside the shadow root on Chromium, Firefox, WebKit | 100% of P0 on all 3 browsers (Playwright stable versions, plus WebKit = Safari proxy) |
| H2 | P1 cases | <= 2 failing per browser, each with a documented workaround <= 30 lines |
| H3 | Typing latency inside shadow vs light DOM baseline | median keystroke-to-paint delta <= 5 ms, p95 <= 16 ms on a 5,000-word doc (Chromium trace) |
| H4 | Bundle | TipTap core + v1 extensions chunk <= 130 KB gz (design-system lazy map `editor` 110-130 KB); collab + Yjs extras measured separately (F12: <= 60 KB) |
| H5 | No global leakage | zero `document`-level listeners added by editor code that the host page can observe; zero style leakage in either direction (computed-style probe on 20 host elements) |

### Test cases (build exactly these in `tests/cases/*.spec.ts`)
P0: (1) typing, Enter, Backspace, Delete, arrow navigation across blocks; (2) `getSelection()` handling: selection inside shadow root maps to ProseMirror selection (use `view.root`, `shadowRoot.getSelection()` on Chromium, `selectionchange`+`beforeinput` polyfill on Firefox/WebKit); select-all, shift-arrow extension, double/triple click; (3) IME composition: Chromium via CDP `Input.imeSetComposition` (Japanese kana `にほん` -> `日本`), Firefox/WebKit via synthetic `compositionstart/update/end` + `beforeinput` events dispatched in sequence (document limits); text must not duplicate or drop; (4) undo/redo `Mod+Z`/`Mod+Shift+Z` incl. after composition; (5) copy/paste: plain text, HTML with bold/link/list, image file paste event reads from `composedPath()`; (6) marks and nodes: bold, italic, code, link, headings, bullet/ordered/task lists, blockquote, code block, hr; (7) slash menu and mention (`@`) suggestion popups render in the shadow root (or a portal in it) and are keyboard-operable; (8) bubble/floating toolbar positions correctly with the shadow host scrolled and transformed ancestors; (9) `Tab` focus order enters and leaves the editor (no trap, `Esc` exits), focus ring visible; (10) editor in a host with `all: initial` hostile CSS and a host `* { user-select: none }` rule still behaves (isolation test).
P1: (11) drag handle block reorder with pointer events (and keyboard alternative); (12) drag-drop text selection and file drop; (13) spellcheck underline and context menu; (14) Safari/WebKit autocorrect + smart quotes; (15) emoji picker / OS character palette insertion; (16) RTL text and bidi caret (Arabic, Hebrew sample); (17) screen reader roles: `role=textbox`, `aria-multiline`, label, announced via axe + manual `aria-live` check; (18) read-only toggle, placeholder, max length; (19) two editors in one shadow root (composer + comment) with independent selections; (20) table extension with cell selection (lazy chunk) and column resize.

## 4. Environment
Node >= 20, pnpm, Vite, Playwright with `chromium`, `firefox`, `webkit` (`npx playwright install --with-deps`), `@axe-core/playwright`, `size-limit`. macOS host is fine; WebKit via Playwright. Optional (not required): real Safari manual run noted as "manual, not performed" if unavailable. No AWS, no Docker.

## 5. Procedure
1. `spikes-code/S3/` Vite app: `index.html` host page, `src/host.ts` defines custom element `<draqen-editor-host mode="shadow|slot|iframe|light">` that mounts the same React 19 + TipTap component in each placement (`attachShadow({mode:'open'})` with adopted stylesheets; `slot` mode renders a `contenteditable` in light DOM and passes styles with `@scope`/prefixed class; `iframe` mode same-origin `srcdoc`).
2. Editor package skeleton `src/editor/`: `extensions.ts` = ADR-007 v1 set (StarterKit, Link, TaskList, CodeBlock lowlight lazy, Mention, Placeholder, Table lazy), `Editor.tsx`, `shadow-selection.ts` (the Firefox/WebKit selection shim), `portal-root.ts` (popovers render into a div inside the shadow root).
3. Implement the 20 cases above as Playwright specs parametrised over `mode` and browser; every spec outputs `results/s3-matrix.json` rows `{case, browser, mode, pass, note}`.
4. Run the full matrix for `mode=shadow` first. For any failing P0 in a browser: attempt the documented fix (selection shim, `beforeinput` handling, `composedPath()` reads, `elementFromPoint` on `shadowRoot`), re-run, record the fix. Only then run `mode=slot`, then `mode=iframe` for the failing cases (and all P0 cases if shadow fails).
5. Perf H3: 5,000-word fixture, 200 scripted keystrokes with `performance.mark` around `beforeinput` -> `requestAnimationFrame`; compare `shadow` vs `light` in Chromium (3 runs, report median).
6. H4: `vite build` the editor chunk and report gz and brotli size with `size-limit`; separate Yjs/collab chunk.
7. H5 leakage probes: instrument `document.addEventListener` with a spy before mounting; style probe comparing `getComputedStyle` on host elements before/after mount.
8. Accessibility: `axe` scan of the shadow root; record violations.
9. Write the report with the browser x mode x case matrix and the chosen placement.

## 6. Measurements to record
| Case | Chromium shadow | Firefox shadow | WebKit shadow | Chromium slot | Firefox slot | WebKit slot | iframe (if run) | Fix used |
|---|---|---|---|---|---|---|---|---|
| (one row per case 1..20) | | | | | | | | |
Latency table: mode x (median, p95 keystroke-to-paint ms). Bundle table: chunk, raw, gz, brotli. Leak probes: listeners count, style diffs.

## 7. Time box and deliverables
3 days: d1 harness + cases 1-10 on Chromium/Firefox, d2 WebKit, fixes, cases 11-20, slot/iframe runs, d3 perf, size, a11y, report. Deliverables: `reports/S3-report.md`, `spikes-code/S3/` with the working `shadow-selection.ts` and `portal-root.ts` (promoted by `F12:F12-U17` and the F04 editor wrapper), matrix JSON.

## 8. Decisions per outcome
| Outcome | Decision and doc changes |
|---|---|
| H1, H2, H3, H5 pass in shadow | Editor runs inside shadow root. Close D-ds-8 as "shadow"; add the verified fixes to design-system section 7 (editor) and F12 section 9 Shadow DOM bullet; ADR-003 gotcha marked verified. |
| Shadow fails P0 in exactly one browser but slot passes everywhere | Editor mounted in light-DOM `<slot>` host with scoped CSS (D-ds-8 option 2); update design-system component specs for Composer/Comment, F26 portals, F12 section 9; styling via `@scope`; keyboard handling per F26 RULE-5 adapted. |
| Shadow and slot fail, iframe passes | Editor in a same-origin iframe (D-ds-8 worst case): update ADR-003, F12 section 9, F04 composer (height auto-resize via `ResizeObserver` + `postMessage`), mention/popup positioning across frames; add 20-40 KB overhead note; Yjs awareness overlay in-frame. Re-estimate F12-U17 (+3 days). |
| All placements fail IME (H1 case 3) in some browser | Declare that browser "plain textarea with markdown shortcuts" fallback (`editor.mode=basic`) and notify product owner: scope cut, not silent. |
| H3 fails only (latency) | Keep placement; open perf task in `F12-U17`: disable decoration-heavy extensions in shadow mode, measure again. |
| H4 fails (> 130 KB gz) | Split lowlight/table/mention into lazy extras; if still > 130 KB, evaluate TipTap core alternatives (Lexical, raw ProseMirror) as a follow-up spike (not in scope). |

## 9. Cost cap, cleanup, safety
- Cost: $0 (local only). Disk < 2 GB (Playwright browsers).
- Cleanup: delete `node_modules` and `.cache` of the spike if disk is a concern; do not leave dev servers running (`lsof -i :5173`).
- Safety: no network calls beyond npm registry and font-free fixtures; do not paste real company content into fixtures; use generated lorem text. Do not modify `draqen-ui`.

## 10. Report template (`reports/S3-report.md`)
```
# S3 TipTap Shadow DOM report
Date / session / OS / Playwright version / browser versions / TipTap + ProseMirror versions:
## Verdict: shadow | slot | iframe | basic-fallback-for-<browser>
## Hypotheses H1..H5            id | measured | threshold | PASS/FAIL
## Case matrix                  (section 6 table)
## Fixes required (code refs, lines) per browser
## Latency and bundle tables
## Leakage and a11y results
## Deviations / manual items not performed (real Safari, real IME)
## Doc changes required (design-system, ADR-003, ADR-007, F12 section 9, F26, F04)
## Cleanup confirmation
```
