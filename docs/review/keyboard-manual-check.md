# Keyboard leader and replaced bindings: browser check

Date: 2026-11-20. Target: `draqen-mock-ui` dev server (`npm run dev:all`, Vite, port 5173), driven through chrome-devtools-headless MCP (`press_key`) with a page-side `keydown` logger.

## Scope and limits

- Machine layout: macOS **ABC - India** (QWERTY, US-equivalent for letters and punctuation). Only this layout was exercised.
- **AZERTY, QWERTZ, Nordic and other layouts cannot be proven this way.** CDP key events use a US key map, so `event.code`/`event.key` are synthetic, not from the OS layout.
- **Browser-reserved shortcuts cannot be proven this way either.** CDP `press_key` dispatches events straight to the page and bypasses browser chrome and OS shortcuts. "Not swallowed" below only means the page received the event in a real Chromium page. The owner must confirm swallowing in a headed browser (checklist below).
- **The mock does not yet implement the new bindings.** `src/keymap/shortcuts.js` still has leader `mod+;` (matched by `e.code === 'Semicolon'` in `ReplyComposer`, composer scope only), `g f` for fullscreen, `shift+o` as "Open in provider", no `Mod+Shift+Space`, no `shift+m/a/u/w/f/q`, no `g j`. No mock code was changed. So no "action fires" result exists for the new bindings; only event delivery was checked.

## Results (ABC-India layout, headless Chromium via CDP)

Observed values come from the logger; "Delivered" = keydown reached the page, `defaultPrevented` false.

| Binding | Expected (`key` / `code` / mods) | Observed | Delivered to page | Mock acts on it | Result |
|---|---|---|---|---|---|
| Ctrl+Shift+Space (leader, non-mac Mod) | `" "` / `Space` / ctrl+shift | `" "` / `Space` / ctrl+shift | yes | no (not implemented) | PASS (event); NOT IMPLEMENTED |
| Cmd+Shift+Space (leader, mac Mod) | `" "` / `Space` / meta+shift | `" "` / `Space` / meta+shift | yes | no | PASS (event); NOT IMPLEMENTED |
| Shift+O | `O` / `KeyO` / shift | same | yes | mock binds `shift+o` = open in provider (only when a review is open; nothing visible here) | PASS (event) |
| Shift+M | `M` / `KeyM` / shift | same | yes | no | PASS (event); NOT IMPLEMENTED |
| Shift+A | `A` / `KeyA` / shift | same | yes | no | PASS (event); NOT IMPLEMENTED |
| Shift+U | `U` / `KeyU` / shift | same | yes | no | PASS (event); NOT IMPLEMENTED |
| Shift+W | `W` / `KeyW` / shift | same | yes | no | PASS (event); NOT IMPLEMENTED |
| Shift+F | `F` / `KeyF` / shift | same | yes | no | PASS (event); NOT IMPLEMENTED |
| Shift+Q | `Q` / `KeyQ` / shift | same | yes | no | PASS (event); NOT IMPLEMENTED |
| G then J | `g`,`j` / `KeyG`,`KeyJ` / none | same | yes | no (`g j` absent; `j` is list-next) | PASS (event); NOT IMPLEMENTED |
| Ctrl+; (old leader) | `;` / `Semicolon` / ctrl | same | yes | only inside the support composer (not focused here), so not prevented | PASS (event); old binding still in mock |
| Cmd+; (old leader, mac) | `;` / `Semicolon` / meta | same | yes | same as above | PASS (event); old binding still in mock |

Notes:
- Matching on `event.code === 'Space'` works: `key` is `" "` (a space), so match on `code`, not `key`.
- Letter bindings: `key` is uppercase with Shift, `code` is layout-independent position. Decide per binding whether to match `key` (letter meaning, layout-aware) or `code` (position). On AZERTY/QWERTZ a `code`-based `KeyW` would be the physical key at the US W position.

## Manual checklist for the owner

Run on each combination you care about: OS (Windows, Linux, macOS) x browser (Chrome, Edge, Firefox, Safari on macOS) x layout (US, UK, AZERTY, QWERTZ, Nordic, others you ship to).

1. Open the app (mock: `cd draqen-mock-ui && npm run dev:all`, then http://localhost:5173/). Click the page body once so it has focus.
2. Open DevTools console (use the menu, not a shortcut) and paste:

```js
addEventListener('keydown', e => console.log(
  `key=${JSON.stringify(e.key)} code=${e.code} ` +
  `ctrl=${e.ctrlKey} meta=${e.metaKey} shift=${e.shiftKey} alt=${e.altKey} ` +
  `repeat=${e.repeat} prevented=${e.defaultPrevented}`
), true);
```

3. Click the page (focus leaves the console), then press each combination below. For each, record whether a log line appeared and whether the browser or OS did something instead (new window, menu, dialog, tab switch, screenshot, bookmarks, etc.).
   - Leader: Ctrl+Shift+Space (Windows/Linux), Cmd+Shift+Space (macOS).
   - Shift+O, Shift+M, Shift+A, Shift+U, Shift+W, Shift+F, Shift+Q.
   - G then J (separate presses).
   - Old leader Ctrl/Cmd+; for comparison.
4. Pass criteria: a log line appears for every combination, `code` is the expected value (`Space`, `KeyO`, ...), and the browser or OS shows no side effect.
5. Watch for these known risks:
   - macOS Cmd+Shift+Space or Ctrl+Space: input-source switching or Spotlight / emoji picker if the user remapped them. If no log line appears, the OS took it.
   - Windows: Ctrl+Shift+Space can be an IME toggle on some CJK/Korean setups.
   - Linux (IBus/Fcitx): Ctrl+Space, Ctrl+Shift+Space, Super+Space may switch input methods.
   - Firefox: Shift+letter should be plain; check no find-as-you-type or quick-find triggers when focus is on the page body.
   - Safari: check Cmd+Shift+Space and Shift+letters on a US layout first, then others.
6. On non-US layouts, press the same physical key positions and note `key` vs `code`. If the leader or Shift+letter produces a different `code` than the table above, record layout and key.
7. With the new bindings implemented, repeat steps 3 to 4 and also confirm the action itself fires, and does not fire while typing in an input, textarea or contenteditable.

Record results in a table: OS, browser, layout, binding, logged key/code, side effect (if any), pass or fail.
