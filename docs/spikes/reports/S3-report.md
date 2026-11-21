# S3 TipTap Shadow DOM report

Date: 2026-11-18 / session: Wave 0 subagent / OS: macOS (Apple silicon), headless, localhost only
Playwright 1.65.1; **Chromium 159.0.8154.6** (headless shell), **Firefox 159.0**, **WebKit 27.2** (Playwright build, Safari proxy). Real Safari: **not tested**.
TipTap 3.34.0, prosemirror-view 1.42.9, React 19.3, Vite 8.3.8, @floating-ui/dom 1.7.
Spike code: `draqen/spikes-work/S3/` (brief says `spikes-code/S3/`; the session was told to use `spikes-work`). Raw data: `spikes-work/S3/results/` (`s3-matrix.json`, `s3-perf-*.json`, `s3-size.json`, run logs).

## Verdict: **shadow (open root)**. Closed root is NO-GO for Safari. Slot and iframe are not needed.

Editor runs inside an **open** shadow root with `injectCSS:false` and the ProseMirror base sheet adopted into the root. P0 passes 13/13 in Chromium, Firefox and WebKit (one Firefox cell, #4, is a timing flake, see below). The `mode: 'closed'` variant fails P0 in WebKit (selection cannot be read). Slot and light DOM fail the hostile-host-CSS case (#10); iframe passes the whole suite except focus trapping in a modal dialog (cannot trap across the frame boundary). Overall: `GO` (shadow-open) with the three required fixes below.

## Hypotheses H1..H5

| id | measured | threshold | result |
|---|---|---|---|
| H1 P0 on 3 browsers, shadow | Chromium 13/13, WebKit 13/13, Firefox 12/13 on first full run and 13/13 on 5 of 6 reruns (case 4 undo grouping; flake, see "Deviations"). Selection, IME, popovers, clipboard, focus, hostile CSS all pass. IME is real (CDP) only on Chromium; synthetic on FF/WK. | 100% P0 on all 3 | **PASS (with caveats)**: strictly the single recorded Firefox #4 FAIL is in the matrix; reproduces 1 in ~7 runs, also timing-only in light DOM (not shadow-specific). Real-IME on FF/Safari NOT MEASURED. |
| H2 P1 | shadow-open: 0 failing P1 in all 3 browsers; 3 cases `NT` (12 text-drag half, 13, 14) | <= 2 failing/browser with workaround | **PASS** (NT cases need a headed run) |
| H3 typing latency, 5,000 words, Chromium | median delta shadow-open vs light **-0.2 ms**, p95 delta **+0.4 ms** (shadow-closed -0.1 / -0.6, slot -0.1/-0.1, iframe +0.3/0.0). Absolute p95 ~17 ms = one 60 Hz frame (measurement floor), p99 ~18.8 ms. 3 runs x 200 keystrokes per mode, 1 warm-up run excluded. FF/WK similar (deltas 0 to -2 ms; 1 ms timer resolution; WK slot/iframe p95 +4/+6 ms) | median <= 5, p95 <= 16 | **PASS** (delta metric). Note absolute p95 sits at the 16.7 ms frame; INP not measurable to better than a frame in headless. |
| H4 bundle | Editor chunk (ProseMirror + TipTap core + StarterKit + Mention/Image/Task/CharacterCount + suggestion + Floating UI + spike code) minus React = **143.4 KB gz** (209.4 KB gz chunk, 66 KB gz React baseline); table chunk +14.3 KB gz; Yjs/collab +34.1 KB gz (<= 60 KB OK); lowlight (6 langs) +16.3 KB gz. Breakdown (approx gz): prosemirror 67, @tiptap 55, link/markdown helpers 5.6, floating-ui 4.8, spike code 7.5. brotli of chunk 177.5 KB (with React). | <= 130 KB gz | **FAIL** (143 + 14 = 157 KB gz vs 130). Pure PM+TipTap+helpers is ~128 KB; the overshoot is Floating UI + our glue + table. See ADR-007/design-system note. |
| H5 no global leakage | styles out: **0 differing computed properties** on 20 probe elements (shadow-open/closed, iframe). Document head: 0 mutations with `injectCSS:false`. Listeners the page can observe (net, after removals): **`document:selectionchange` x3** (React 1, ProseMirror 2) and **`window:dragstart`/`dragend` x7 each** (one pair per TipTap paste rule). Global patch: ProseMirror defines `ShadowRoot.prototype.getSelection` where missing (Firefox/WebKit). Naive TipTap defaults (`injectCSS:true`) append a `<style data-tiptap-style>` to the **host** `document.head` (case 25 fails in all browsers, as expected). Reverse direction: hostile host CSS does not reach the editor in shadow/iframe. | zero document-level listeners, zero style leakage | **FAIL on the strict listener count, PASS on styles.** The listeners are passive, inert for the host, and unavoidable (React `selectionchange` + PM + TipTap paste rules). Propose waiver wording in the ADR amendment. |

## Case matrix

P = pass, F = fail, NT = not tested (headless limit). Cells are Chromium / Firefox / WebKit. Cases 21-25 are extras added to cover the focus-trap, adoptedStyleSheets, leakage, shortcut-scoping and naive-config items of the task.

| # | Prio | Case | shadow-open | shadow-closed | slot | iframe | light (baseline) |
|---|---|---|---|---|---|---|---|
| 1 | P0 | typing, Enter, Backspace, Delete, arrows across blocks | P/P/P | P/P/**F** | P/P/P | P/P/P | P/P/P |
| 2 | P0 | selection mapping (select-all, shift-arrow, dbl/triple click, DOM selection API) | P/P/P | P/P/**F** | P/P/P | P/P/P | P/P/P |
| 3 | P0 | IME composition (にほん -> 日本) | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 4 | P0 | undo/redo incl. after composition | P/**F\***/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 5 | P0 | clipboard: plain, HTML, link paste, image file (`composedPath()`), copy | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 6 | P0 | marks and nodes (markdown shortcuts, Mod+B/I, link, task list) | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 7 | P0 | slash + mention popovers via Floating UI in the root, keyboard operable | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 8 | P0 | bubble toolbar with scrolled + transformed host | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 9 | P0 | Tab in/out, Esc exits, focus ring visible | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 10 | P0 | hostile host CSS (`all:initial`, `user-select:none`, `p{...!important}`) | P/P/P | P/P/**F** | **F/F/F** | P/P/P | **F/F/F** |
| 11 | P1 | drag handle (pointer events) + Alt+Up/Down | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 12 | P1 | file drop (passes) + native text drag | NT/NT/NT | NT/NT/**F** | NT/NT/NT | NT/NT/NT | NT/NT/NT |
| 13 | P1 | spellcheck (attribute only) | NT | NT | NT | NT | NT |
| 14 | P1 | autocorrect / smart quotes (attributes only) | NT | NT | NT | NT | NT |
| 15 | P1 | emoji insertion, caret over surrogate pair | P/P/P | P/P/**F** | P/P/P | P/P/P | P/P/P |
| 16 | P1 | RTL Arabic, bidi caret | P/P/P | P/P/**F** | P/P/P | P/P/P | P/P/P |
| 17 | P1 | roles, axe (0 violations), live status | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 18 | P1 | read-only, placeholder, max length | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 19 | P1 | two editors in one root, independent selections | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 20 | P1 | table: insert, column resize, Tab cells, cell selection | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 21 | P0 x | editor in modal `<dialog>`: trap, popover above, Esc layering | P/P/P | P/P/P | P/P/P | **F/F/F** | P/P/P |
| 22 | P1 x | adoptedStyleSheets vs `<style>` fallback | P/P/P | P/P/P | n/a | n/a | n/a |
| 23 | P0 x | leakage probes (strict listener count reported in H5) | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 24 | P0 x | shortcut scoping, retargeting / `composedPath()` | P/P/P | P/P/P | P/P/P | P/P/P | P/P/P |
| 25 | info | naive TipTap defaults (`injectCSS:true`) | **F/F/F** | **F/F/F** | P/P/P | P/P/P | P/P/P |

`F*` = flake: Firefox #4 failed once (`undo expected "one" got "onet"`) in the full run and passed in 5 of 6 reruns (2 modes x 3). Cause is the 500 ms history grouping window vs the harness's 650 ms wait under 3 parallel browsers. Treated as a harness timing flake, not a defect, but left red in the matrix.

Notes on individual cells:
- #2: DOM selection read via `root.getSelection` (Chromium, Firefox: PM defines it on `ShadowRoot.prototype` where missing), `getComposedRanges` (WebKit). All three agree with the ProseMirror selection. In slot/light/iframe `document.getSelection` is used.
- #3: Chromium uses real CDP `Input.imeSetComposition` (event sequence `compositionstart > compositionupdate x4 > compositionend`, text `a日本`, no duplication); Firefox/WebKit use synthetic events + DOM mutation. Undo/redo after composition passes everywhere.
- #5: Firefox ignores `clipboardData` on script-created `ClipboardEvent` (`getData()` returns `''`, also in light DOM), so Firefox paste/copy were driven through the real clipboard. `composedPath()[0]` inside the paste handler is the inner element (`DIV` / `P`), never the host (listener is inside the root). Chromium real Mod+C/Mod+V round trip passed.
- #9: In WebKit Tab skips `<button>` (platform default), so the order is toolbar (reached by Tab) > editor > next focusable; `Esc` leaves the editor in all browsers. Focus ring `box-shadow` 4 px present.
- #10 shadow-closed WebKit fails for the closed-root reason below, not the CSS. #10 slot: host rule `p{font:italic 40px !important}` and `body *{all:initial}` leak in (font-size 40 px, red, margin 60 px); WebKit slot/light additionally cannot type (`user-select:none` on `*`, the known Safari contenteditable behaviour).
- #21 iframe: a modal dialog inside the frame inerts only the frame document; Tab reaches the parent page controls. Shadow-open/closed, slot and light trap correctly. (`browser-UI` hops in the sequence are the focus leaving to browser chrome, native modal behaviour.)
- #24: host-level handler that checks the editable target. With an **open** root `composedPath()[0]` is the real inner `DIV`. With a **closed** root `composedPath()[0]` is the host (path length 8 vs 13), so scoping must use the root reference the component holds (`root.activeElement`), which works. The naive document-level handler sees `target = <draqen-editor-host>` in every shadow mode (retargeting) and never sees iframe keystrokes.
- #8: bubble toolbar is 6 px above the selection and centred (dx 0) both before and after scrolling the transformed ancestor, in every browser, thanks to Floating UI `autoUpdate`.

## Fixes required (code refs in `spikes-work/S3/`)

1. **`injectCSS:false` on every editor instance and adopt TipTap's own base sheet into the root** (`src/editor/Editor.jsx` `injectCSS: inject`; `src/editor/pm-base.css`, concatenated in `src/host.js`). TipTap's default appends `<style data-tiptap-style>` to `document.head` (case 25 FAIL in all browsers: host document mutated, and the rules do not apply inside the shadow root). Required for both directions of isolation.
2. **Popovers into a layer root inside the editor's root** (or open modal `<dialog>`), positioned with Floating UI `computePosition` + `autoUpdate` (`src/editor/portal-root.js`, ~25 lines). Verified: no `document.body` leakage, hit-testable above a modal dialog.
3. **Use an open root.** ProseMirror's `domSelectionRange` uses `deepActiveElement()`, which descends via `el.shadowRoot`; that is `null` for closed roots, so on WebKit it never takes the `getComposedRanges` path and PM reads an empty selection (verified: `getComposedRanges` itself works for the closed root; PM just does not call it). Result: Delete / Shift-Arrow / double-click / bidi caret are broken on Safari with `mode:'closed'` (cases 1, 2, 10, 12, 15, 16). Closed mode gives no security (ADR-003 already says so). No selection polyfill was otherwise needed on any engine: `src/editor/shadow-selection.js` is a probe/accessor, not a shim, and nothing in it is required at runtime.
4. Shortcut scoping: the host handler must read `root.activeElement` (held reference) rather than `composedPath()[0]` when the root can be closed; with an open root `composedPath()[0]` is enough (`src/host.js`).
5. Keep `adoptedStyleSheets` with a `<style>` fallback (`src/host.js`, `adopt=0`): case 22 passes both paths in all three engines (radius and font-size verified).

## Latency and bundle tables

Latency, Chromium 159, 5,000-word document (about 100 blocks incl. headings, lists, bold), caret mid-document, 200 keystrokes per run, 3 runs (+1 discarded warm-up), keydown to rAF + MessageChannel (post-paint) in ms. Median of the per-run statistics.

| mode | median | p95 | p99 |
|---|---|---|---|
| light (baseline) | 2.6 | 17.1 | 18.4 |
| shadow-open | 2.4 | 17.5 | 18.8 |
| shadow-closed | 2.5 | 16.5 | 17.7 |
| slot | 2.5 | 17.0 | ~18.6 |
| iframe | 2.9 | 17.1 | ~18.0 |

Delta vs light: shadow-open median -0.2 / p95 +0.4; shadow-closed -0.1 / -0.6; slot -0.1 / -0.1; iframe +0.3 / 0.0. p95 ~17 ms is the 16.7 ms frame quantisation of the measuring method (the same in the baseline), so only the delta is meaningful. Firefox (1 ms timer resolution): medians 2-3 ms, p95 4-5 ms, all deltas <= 0. WebKit: medians 3-4, p95 4-6 ms; slot p95 +4 ms and iframe +6 ms vs light. Raw arrays in `results/s3-perf-*.json`.

Memory (Chromium, CDP, GC forced): empty page 1.5 MB heap; with a 5k-word editor + 40 keystrokes 4.4 MB (both light and shadow-open, identical); after unmount 4.2 MB. Mount/unmount x10: heap 4.2 -> 7.0 MB and `jsEventListeners` 159 -> 1,446 (~130 per cycle), **identical in light and shadow-open, and unchanged when calling `editor.destroy()` explicitly** (1,516). So it is not a Shadow DOM effect, but something in the spike's teardown path (suspects: window-level TipTap listeners / React portals) leaks per instance; not root-caused in the time box. Follow-up for `F12:F12-U17`: add a mount/unmount leak test. Not measured: Firefox/WebKit memory.

Bundle (vite build, minified, gzip level 9 / brotli 11):

| chunk | raw KB | gz KB | brotli KB |
|---|---|---|---|
| `host` (React + PM + TipTap v1 set + Floating UI + glue) | 669.2 | 209.4 | 177.5 |
| React/ReactDOM-only baseline | 214.0 | 66.0 | 56.8 |
| => editor without React | | **143.4** | |
| `extras` (table + prosemirror-tables, lazy) | 45.5 | 14.3 | 13.0 |
| `collab` (Yjs + y-prosemirror + Collaboration, lazy) | 110.1 | 34.1 | 30.3 |
| `lowlight` (6 languages, lazy) | 67.4 | 16.3 | 14.5 |

## Leakage and a11y results

- Style leakage out (20 host probe elements, all computed properties before/after mount): 0 diffs in shadow-open, shadow-closed, iframe (and 0 in slot with `@scope`, 0 in light because probe elements are outside our selectors). `document.head` and `document.adoptedStyleSheets` untouched in shadow modes (slot adds one `<style>`; light the same).
- Leakage in (hostile host: `*{user-select:none !important}`, `body *{all:initial}`, `p{font:italic 40px serif !important; color:red !important; margin:60px !important}`, `button,input{display:block !important}` ...): no effect inside shadow-open/closed and iframe on all engines (functional + computed-style assertions). Slot and light: style leaks in Chromium/Firefox, editing breaks in WebKit.
- Observable listeners and patches: see H5. Also TipTap's paste-rule plugin listens on `window` `dragstart` and checks `view.dom.parentElement.contains(event.target)`; `event.target` at `window` is retargeted to the host in shadow mode, so same-editor drag detection never matches (affects only paste rules re-applied on drops and cross-editor drag-move; not observed to break anything).
- a11y: `role=textbox`, `aria-multiline`, `aria-label`, `role=toolbar`, `role=status aria-live=polite` (Saving > Saved), listbox with `aria-activedescendant` on the editor element: all present. axe-core on the host/root: 0 violations in every open mode and iframe; a closed root cannot be traversed by axe (scan covered the host only). Screen-reader announcement not tested.
- Focus: Tab/Shift+Tab enter and leave (no trap), `Esc` closes an open menu first (focus stays), then blurs. Modal `<dialog>` in the shadow root traps focus natively.

## Deviations / manual items not performed

- Real Safari, real IME in Firefox/Safari (synthetic events only), real spellcheck underline/context menu (#13), Safari autocorrect / smart quotes (#14), OS emoji palette (#15, `insertText` used), OS clipboard in WebKit, native text drag-and-drop (#12 half: not reproducible with synthetic mouse even in light DOM), screen reader announcements: **not performed**. Cells `NT`.
- Test files are `tests/cases.mjs` + `run.mjs` (no `@playwright/test`); spike folder is `spikes-work/S3`, not `spikes-code/S3`.
- iframe mode uses `frame.html` as `src` (same origin) instead of `srcdoc`, with `ResizeObserver` + `postMessage` height sync.
- Code block is the plain StarterKit one; lowlight measured as a separate chunk only. Collab/Yjs measured for size only (no behaviour test).
- Memory growth across mount/unmount cycles is not root-caused (see above).
- Case 12 file drop and #5 image paste insert a `data:` image; production uses `file_id` nodes.

## Doc changes required (not applied)

**design-system.md section 5.26 (shadow bullet) / D-ds-8**: close D-ds-8 as "shadow (open root)". Replace the "spike required" sentence with: "Verified (S3): editor runs in an open shadow root in Chromium, Firefox and WebKit. Required: `injectCSS:false` and adopt TipTap's base sheet into the root; popovers in the layer root via Floating UI; **never `attachShadow({mode:'closed'})`** (ProseMirror cannot read the selection on Safari). Closed-root shortcut scoping must use the held root's `activeElement`." Also note modal dialogs holding an editor must live in the shadow root, not in an iframe.

**ADR-003 amendment text** (proposed):
> **Amendment (S3, verified).** The `<draqen-app>` shadow root is created with `mode: 'open'`; a closed root breaks ProseMirror selection handling on Safari/WebKit (prosemirror-view `deepActiveElement` cannot descend a closed root) and provides no security isolation. Third-party libraries that inject global styles (TipTap `injectCSS`) must be configured with `injectCSS:false` and their CSS adopted into the root. The editor was verified inside the shadow root in Chromium 159, Firefox 159 and WebKit 27.2 for selection, IME composition (real in Chromium, synthetic elsewhere), clipboard, popovers, tables, and typing latency (delta vs light DOM < 1 ms median). Known observable globals: `document` `selectionchange` and `window` `dragstart/dragend` listeners from React/ProseMirror/TipTap, and `ShadowRoot.prototype.getSelection` defined by ProseMirror on engines lacking it. The "iframe mode" option remains for untrusted hosts; note that a modal dialog inside an iframe cannot trap focus against the parent page.

**ADR-007**: add "editor v1 set measured 143 KB gz without React (+14 KB table), above the 130 KB target; options: drop unused StarterKit nodes/marks, lazy-load table (done), keep Floating UI shared with the kit (its 4.8 KB is the kit's already)". Update `design-system.md` lazy-chunk map `editor` row to 140-160 KB gz or approve a waiver; this is the H4 FAIL.

**F12 section 9 / F05 editor notes**: add the five fixes above; require a mount/unmount leak test in `F12:F12-U17`; the unit can promote `portal-root.js`, `shadow-selection.js` (probe only), `pm-base.css`, `suggest.js`, `blockhandle.js`.

**F26 (`F26-U02`)**: layer root must be reachable by editor popovers (`getLayerRoot` contract matches the kit's); global shortcut handler on the host must read `root.activeElement` (closed roots are not supported anyway).

**F04 composer**: single `RichEditor` placement = shadow (no slot/iframe height-sync work), saves the +3 days estimated for the iframe variant.

## Cleanup confirmation

- My static server (`node server.mjs`, port 5199) was killed; `lsof -i :5199` shows nothing. No headless browsers left running by this session. (A `vite preview` on port 5291 from another session was observed and left alone.)
- Not deleted: `node_modules` (115 MB) and `dist` in the spike folder; Playwright browsers (~350 MB) remain in `~/Library/Caches/ms-playwright` (chromium-headless-shell 1255 was added). Disk well below the 2 GB cap. Nothing in `draqen-ui` or `draqen-mock-ui` was modified.
