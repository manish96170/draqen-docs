# Keyboard shortcuts (Linear-compatible defaults)

Goal: someone who knows Linear can use Draqen with zero relearning. All bindings are configurable later (L3). Shortcuts are **scoped** (global, list/board, issue, editor, inbox) and **chorded** (`G` then `I`).

**Binding rules (owner decisions, Nov 2026).** Draqen-originated bindings are chosen in this order: (1) single keys in list / queue / page scopes, (2) `G` / `O` chords, (3) the composer/editor leader chord `Mod+Shift+Space` plus a letter, (4) the `Mod+Enter` family. Never `Alt+letter` in editors on macOS (dead keys), `Alt+Shift+letter` on Windows/Linux (toolbar focus), `Ctrl+Alt+letter` on Linux (desktop shortcuts), or `Alt+1..8` (tab switching on Linux). **Never override a browser or OS default (owner, Nov 20):** a Linear-shipped binding that a mainstream browser or OS takes first (Chrome, Edge, Firefox, Safari on Windows, Linux, macOS) is not bound; Draqen ships a non-conflicting replacement (Shift+letter or a `G` chord) and the Linear key stays out of the keymap. Linear bindings that are in-page editing keys (`Mod+K`, `Mod+F`, `Mod+B`, `Mod+I`, `Mod+Z`, `Mod+A`, `Mod+S`) are the only exceptions and apply only while the relevant focus region is active, never on page load (see Browser conflicts). Every action in this document also has a `Mod+K` entry.

Legend: **V** = verified in Linear's official docs (Nov 2026). **M** = from memory of Linear's in-app list (Cmd/Ctrl+/); verify against the app before implementing. Mod = Cmd on macOS, Ctrl elsewhere.

## Global
| Keys | Action | Src |
|---|---|---|
| Mod+K | Command menu | V |
| C | Create issue | V |
| Alt+C | Create from template | V |
| Mod+Enter | Submit comment / create | V |
| Mod+Shift+Enter | Create and keep going with same values (create modal scope only; not a global binding, see the conflict check) | V |
| / | Search workspace | V |
| Mod+F | Search within current view / inbox | V |
| Mod+\ | Collapse / expand sidebar (D-ds-9) | Draqen |
| O then I | Open/quick-search recent issues | V |
| O then L / U / T / F | Open label / user / team / favorites | V |
| O then W | Switch workspace (opens the switcher; only when the user has two or more workspaces, host flag `workspaceSwitcher`) | V, F26-U54 |
| Esc | Close / clear | V |
| Mod+Z | Undo (delete, move) | V |
| Mod+/ | Show shortcut help | M |
| G J | Open Draqen agent chat (later; Linear is `Mod+J`, which Chrome and Firefox take for Downloads) | Draqen |
| G F | Toggle Draqen fullscreen (covers host viewport; was Mod+Shift+F, reserved by Chrome on macOS, unverified) | Draqen |
| W | Log time on current issue (issue scope; was Mod+Alt+T, Ubuntu terminal) | Draqen |

## Navigation (G then ...)
| Keys | Action | Src |
|---|---|---|
| G I | Inbox | V |
| G M | My issues | V |
| G T | Triage | V |
| G X | Team archive | V |
| G A / G B | Active / Backlog | M |
| G C | Cycles | M |
| G P | Projects | M |
| G V | Views | M |
| J / K or Up / Down | Move selection | V |
| Enter | Open item | M |

## Issue actions (hover, selected or open issue)
| Keys | Action | Src |
|---|---|---|
| S | Set status | M |
| A | Assign | V |
| I | Assign to me | V |
| P | Priority | V |
| L | Labels | V |
| Shift+P | Project | V |
| Shift+E | Estimate | V |
| Shift+D | Due date | V |
| Shift+C | Cycle | M |
| Shift+S | Subscribe / unsubscribe | V |
| Shift+W | Manage subscribers (Linear `Mod+Shift+S` is Edge web capture / Firefox screenshot) | Draqen |
| Shift+M | Move to another team | Draqen |
| Shift+U | Set parent issue | Draqen |
| Shift+O | Create sub-issue(s) | Draqen |
| Mod+Backspace / Mod+Delete | Delete issue (both match, `event.key` Backspace or Delete, not in text fields; batch 33 proposal W1B7-S3) | V |
| Shift+F | Toggle favorite | Draqen |
| Shift+H | Remind me (issue, list and board scopes; replaces `H` there, batch 33 proposal W1B7-S1; `H` stays Snooze in inbox, triage and reviews) | V (Linear Dec 2026) |
| M then R / B / X / M | Mark as related / blocked by / blocking / duplicate of (scopes list, board, issue; not in the support ticket scope where `M` is the merge dialog; batch 33 proposal) | V (Linear Dec 2026) |
| Y then I / U / T / L / M / E / B | Copy ID / URL / title / title as link / issue as Markdown / everything as Markdown / git branch name (new chord prefix `Y`; Linear's `Mod+.`, `Mod+Shift+,`, `Mod+Alt+C` collide with browser or OS keys; batch 33 proposal W1B7-S4) | Draqen |
| Shift+A | Attach file | Draqen |
| Shift+Q | Inline comment on selection | Draqen |

## Selection and lists
| Keys | Action | Src |
|---|---|---|
| Shift+I | Toggle view insights panel (after the first release; `Mod+Shift+I` is DevTools, batch 33 proposal) | Draqen |
| X | Select item | V |
| Shift+X / Shift+click | Select range | V |
| Mod+A | Select all | V |
| Alt+Up/Down | Reorder by one | V |
| Alt+Shift+Up/Down | Move to top / bottom | V |
| F | Filter menu | V |
| Shift+V | Display options | V |
| Mod+B | Toggle list / board | V |
| Alt+V | Save current filter as a view | V |
| T | Collapse/expand swimlane | V |
| Mod+I | Toggle details sidebar | V |

## Inbox
`J/K` move, `U` read/unread, `Alt+U` mark all read, `H` snooze, `Backspace` delete, `Shift+Backspace` delete read (all V).

## Triage
`1` accept, `2` decline, `3` mark duplicate, `H` snooze (V).

## Editor
Markdown shortcuts (`~~x~~`); strikethrough also from the toolbar (Linear `Mod+Shift+S` is dropped, Edge/Firefox screenshot). Owner decision N6 (Nov 20): `Mod+K` is the command menu everywhere, including inside editors (it no longer inserts a link); insert link is `Mod+Shift+Space` then `L` or the toolbar button; `Mod+Enter` submits in comment composers; toggle checklist item is `Mod+Shift+Space` then `X` (the Linear editor bindings `Mod+K` link and `Mod+Enter` checklist are not kept). `L` is used for the link because `K` already inserts a KB article in the support composer. Slash menu `/` inside the editor (M). Draqen editor actions use the `Mod+Shift+Space` leader chord (below).

## Implementation notes
- A single `KeymapProvider` inside the Shadow DOM root: listens on the element, uses `event.composedPath()`, ignores events from inputs/contenteditable unless the binding is marked "works in editor".
- Chords use a short timeout (about 1s) and show a hint toast.
- **Conflict policy with the host dashboard:** the host may have its own shortcuts. Draqen only captures keys when focus is inside `<draqen-app>`; a host option can disable all or some keys. Single-letter keys never fire when focus is outside.
- Bindings are data (`shortcuts.json`) so docs, help dialog and command menu share one source.


## Feature additions (merged by the integration pass; source column = feature doc)
Rule used for the merge: a binding may repeat only across **disjoint scopes** (a scope is a page or a focus region; `list`, `board`, `inbox`, `triage`, `issue`, `composer`, `editor`, `roadmap`, `dashboard`, `customer-detail`, `docs-tree`, `automation`, `kb-authoring`); the narrower scope wins while it has focus and the help sheet shows the override. Global and chord bindings must be unique. Single-letter keys never fire in inputs. Everything below is also a command-menu entry. Bindings are data in `shortcuts.json`.

### Editor leader chord `Mod+Shift+Space`
`Mod+Shift+Space` is the one leader in every editor-like field (support composer, document editor, KB editor, filter query input). It opens a small action menu (`ActionChordMenu`) listing the letters valid in that editor; press the letter, or arrow keys and Enter, or Esc to cancel (the menu also closes after about 3 s without input and never types `;`). The leader is **`Mod+Shift+Space`** (Cmd+Shift+Space on macOS, Ctrl+Shift+Space elsewhere), matched by `event.code === 'Space'` with `Shift` and the platform modifier and no Alt. The previous `Mod+Shift+Space` was dropped (N6 follow-up, Nov 20): `;` needs Shift or AltGr on German, Nordic, Spanish and Italian layouts, and the physical `Semicolon` key is `M` on AZERTY, `S` on Dvorak and `P` on Colemak, so matching `event.code` would hijack `Mod+M`, `Mod+S` and `Mod+P`. The Space key has the same `code` on every layout. The leader is rebindable and the toolbar button shows the live hint. See Layout check below. Letters per editor:
| Editor | Letters |
|---|---|
| Support composer (F16, F05, F24, F13) | `I` internal/external, `T` translate preview, `R` canned responses, `M` macros, `A` attach, `S` send and set status, `K` insert KB article |
| Document editor (F12) | `H` history, `V` save named version |
| KB editor (F13) | `R` submit for review, `P` publish dialog |
| Filter query input (F07) | `F` toggle builder / text |
| Every rich-text editor (comments, documents, KB, descriptions) | `L` insert link, `X` toggle checklist item (N6) |

Every letter is also a command-menu (`Mod+K`) command and has a visible button that shows the hint (`Mod+Shift+Space T`).

### Navigation chords (global, unique)
| Keys | Action | Src doc | Note |
|---|---|---|---|
| G E | Docs | F12 | `G D` is Dashboards (F23), so Docs moved to `G E` |
| G D | Dashboards | F23 | |
| G R | Roadmap | F10 | |
| G U | Customers (staff) | F14 | |
| G K | Knowledge base (staff and customer shell) | F13, F14 | one binding, same action |
| G Q | Support queue | F16 | |
| G Shift+P | Usage & limits | F25 | plain `G P` stays Projects |
| G Shift+B | Billing (Owner) | F25 | plain `G B` stays Backlog |
| G Shift+I | Instance console (instance admins) | F25 | plain `G I` stays Inbox |
| G M | My tickets (customer shell only) | F14 | same keys as My issues; the customer shell has no staff scope |
| ? | Shortcut help (alias of Mod+/) | F08 | not a chord; ignored in text fields |
| G F | Toggle fullscreen | F26 | |
| G Shift+D | Drafts page | F09-29 | plain `G D` stays Dashboards (F23); batch 33 proposal |
| G Shift+H | Inbox filtered to Reminders | F17-U50 | plain `G H` unused, Shift variant chosen to keep `H` free; batch 33 proposal |
| G S | Settings (opens the settings shell, `ui/shell.md` 2.4) | F26-U54 | `G S` was free; scope `global`, so it is also answered inside lists where plain `S` sets the status (the chord prefix `G` wins; plain `S` is a different key sequence) |

### Issue list and board (scope `list`, `board`) - F08
| Keys | Action | Src |
|---|---|---|
| Left / Right | Collapse / expand group or parent row (board: previous / next card) | Draqen |
| Home / End, PageUp / PageDown | First / last item, page | Draqen |
| Space | Quick look | Draqen |
| Mod+Shift+Enter | Open focused issue full page (list scope only) | Draqen |
| [ / ] | Board: move card to previous / next column (was Alt+Left/Right = browser back/forward) | Draqen |
| Mod+Shift+Z | Redo last undone client change | Draqen |
| C | Quick add in the focused group | V |

### Triage, home, inbox - F09, F17
| Keys | Action | Scope | Src doc |
|---|---|---|---|
| E | Toggle Home edit mode | home | F09 |
| 1 / 2 / 3 | accept / decline / duplicate | triage only (not bound in inbox); `H` snoozes in inbox and triage | F09, F17 |
| Space | Expand / collapse notification group | inbox | F17 |
| Shift+S | Unsubscribe from the issue of the focused notification | inbox | F17 |

### Filters and search - F07
| Keys | Action | Scope |
|---|---|---|
| Mod+Shift+Space then F | Toggle filter builder / text query (was Mod+Alt+F; works inside the query input) | filter bar |
| 1 .. 6 | Jump to search section | search page |
| Mod+Enter | Open result in new tab | search page |
| Tab | Accept suggestion | query editor |

### Support desk - F16
| Keys | Action | Scope |
|---|---|---|
| Mod+Shift+Space | Composer **leader chord**: opens the composer action menu (`ActionChordMenu`, letters shown); `Enter` in the menu or typing `/` in the editor opens canned responses | composer |
| Mod+Shift+Space then I | Toggle internal / external | composer |
| Mod+Shift+Space then T | Translate preview (F24 `composer.translate_preview`) | composer |
| Mod+Shift+Space then R | Canned responses | composer |
| Mod+Shift+Space then M | Macros menu | composer |
| Mod+Shift+Space then A | Attach file | composer |
| Mod+Shift+Space then S | Send and set status menu | composer |
| Mod+Shift+Space then K | Insert KB article (F13 picker) | composer |
| Mod+Enter / Mod+Shift+Enter | Send / Send and resolve | composer (focus only; in the create modal the same keys mean create and continue) |
| N | Claim next ticket (single key, not in a text field) | queue |
| M | Merge dialog | ticket focus |
| U | Toggle customer context panel (was Mod+., Safari stop) | ticket |
| J / K, Enter, X | Move, open, select | queue |

Removed: Mod+Shift+N (private window), Mod+Shift+T (reopen tab), Mod+Shift+I (devtools), Mod+Alt+Enter, Mod+Alt+J, Mod+.; see Browser conflicts.

### Translation - F24
| Keys | Action | Scope |
|---|---|---|
| Shift+T | Toggle translation of focused comment or field | issue, comment |

### Integrations - F20
| Keys | Action | Scope |
|---|---|---|
| Mod+Shift+. | Copy branch name (Linear binding, kept; unverified conflict) | issue |

### Documents and knowledge base - F12, F13
| Keys | Action | Scope |
|---|---|---|
| Mod+Shift+Space then H | Document history | doc, doc editor |
| Mod+Shift+Space then V | Save named version | doc editor |
| C | New document (overrides global create while the docs tree has focus) | docs-tree |
| N / Shift+N | Next / previous comment thread | comments panel |
| N | New article | kb-authoring list |
| Mod+S | Save version snapshot | kb editor |
| Mod+Shift+Space then R | Submit article for review | kb editor |
| Mod+Shift+Space then P | Publish dialog | kb editor |
| Mod+Shift+Space then K | Insert KB article (picker) | issue composer |
| E | Edit current article | customer-facing article, agents |
| / | Focus KB search | KB customer pages |

### Customers - F14
| Keys | Action | Scope |
|---|---|---|
| N | New customer | /customers list |
| 1 .. 8 | Switch customer detail tab | customer-detail |
| E | Edit focused property | customer-detail |
| N | Capture request | requests tab |

### Planning and roadmap - F10, F11
| Keys | Action | Scope |
|---|---|---|
| T | Today | roadmap |
| + / - | Zoom in / out | roadmap |
| Shift+Z | Cycle zoom level | roadmap |
| Shift+Left / Shift+Right | Nudge selected bar | roadmap |
| Enter / Shift+Enter | Assign selected backlog issue to next cycle / unassign | cycle planning view |

### Dashboards - F23
| Keys | Action | Scope |
|---|---|---|
| E | Toggle edit mode | dashboard page |
| A | Add widget | dashboard edit mode |
| R | Refresh now | dashboard page |
| T | Start TV mode | dashboard page |
| [ / ] | Previous / next dashboard in playlist | TV |
| Delete, Arrows, Shift+Arrows | Remove, move, resize focused widget | edit mode |
| Mod+Z / Mod+Shift+Z | Undo / redo editor change | edit mode |

### Automation rules editor - F18 (scope `automation`)
| Keys | Action | Scope |
|---|---|---|
| Mod+S | Save draft | rule editor |
| Mod+Shift+Enter | Publish (confirmation dialog; replaces Shift+U) | rule editor |
| T | Open test run panel (single key, only when focus is not in an input) | rule editor |
| Alt+Up / Alt+Down | Move step (arrows are not reserved; macOS Option+Up/Down only moves paragraphs inside text fields, unverified) | rule editor |
| N | New rule | rules list |
| / | Focus rule search (overrides global search while the list has focus) | rules list |

### Time tracking - F05
| Keys | Action | Scope |
|---|---|---|
| W | Log time (already in Global) | issue |

Pointer (Stage 1 follow-up, Dec 4 2026): `W` belongs to Layer 1. Shortcuts for timers (L2) and timesheets (L3) are Missing specification and none is reserved here (`features/F05-issue-detail-collaboration.md` section 1.2).

### SDK / CLI / MCP - F28
F28 declares no keyboard shortcuts (the API explorer relies on standard focus order; see its accessibility notes).

### Code reviews - F29 (`ui/reviews.md`)
Navigation chords (global): `G Shift+R` = Reviews (plain `G R` stays Roadmap, F10; Linear's `G` then `R` is therefore `G Shift+R` here, D-F29-1) and `O R` = open a review by number, title or repo (quick finder; free: `O` chords used are I, L, U, T, F).
| Keys | Action | Scope |
|---|---|---|
| 1 / 2 | Created / To review tab | reviews list |
| F | Filter (incl. GitHub labels) | reviews list |
| Shift+V | Display options (grouping, sorting, show draft / closed, fields) | reviews list |
| H | Snooze (period, until comment, until re-review) | reviews list, PR page |
| J / K, Enter, X | Move, open, select | reviews list |
| Shift+O | Open in provider | reviews list, PR page |
| 1 / 2 / 3 | Overview / Files / Guide tab | PR page |
| T | Toggle file tree | PR page |
| S | Submit review popover (1 comment, 2 approve, 3 request changes inside; Mod+Enter submits) | PR page |
| Mod+B | Toggle unified / split diff (`U` alias inside the diff) | review-diff, review-files |
| J / K | Next / previous file | review-diff |
| ] / [ | Next / previous change (hunk) | review-diff |
| N / P | Next / previous unresolved thread | review-diff |
| V | Mark focused file viewed / not viewed | review-diff |
| C | Comment on the focused line (overrides global Create issue while a diff row has focus) | review-diff |
| Mod+F | Find in loaded diff | review-diff |
| . | Copy permalink of focused line | review-diff |
| Mod+Enter | Post comment (global binding, inside the thread composer) | review composer |
| Esc | Close composer / popover | review-diff |

Merge has no dedicated shortcut (command menu action "Merge pull request"). Note for implementers: `J`/`K`, `N`, `C`, `H`, `Mod+B`, `F`, `Shift+V` repeat bindings of the issue list or triage scopes with the same meaning or in disjoint scopes (reviews list, PR page and diff are separate scopes).

### Conflict check result
Duplicate bindings found while merging and how they were resolved:
| Binding | Claimed by | Resolution |
|---|---|---|
| G D | F12 Docs, F23 Dashboards | F23 keeps `G D`; F12 now `G E` |
| G P / G B / G I | 08 (Projects / Backlog / Inbox) vs F25 (Plan, Billing, Instance) | F25 uses `G Shift+P/B/I` |
| G K | F13, F14 | same action, one binding |
| Shift+Q | 08 inline comment vs F16 macro menu | F16 macros now `Mod+Shift+Space` then `M` |
| Mod+Shift+Enter | create-and-continue (modal), F16 send and resolve, F08 open full page | disjoint scopes; no global binding |
| Mod+K | command menu (global, allowed in editors) vs editor link (`Mod+K`, section Editor) | **resolved (N6 a)**: command menu wins everywhere; link is `Mod+Shift+Space` then `L` or the toolbar |
| Mod+Enter | submit (global), toggle checklist item (editor), open in new tab (search) | **resolved (N6 a)**: submit wins in comment composers; checklist toggle is `Mod+Shift+Space` then `X`; search scope is disjoint |
| Mod+Shift+T | F16 / F24 translate preview, F18 test panel | both replaced: `Mod+Shift+Space` then `T` in the composer, `T` in the rule editor |
| Shift+U | 08 set parent (issue) only; F18 publish moved to Mod+Shift+Enter | no conflict |
| E, N, T, C, / | several page scopes (F09, F12-F14, F18, F23, F08, F10) | page-scoped only; none is bound globally except `C` and `/` which the scoped page overrides |
| Alt+Left/Right | F08 board move, F10 nudge | both replaced (browser back/forward): board `[` / `]`, roadmap `Shift+Left/Right` |
| Mod+S | F13 and F18 save | different editors |
| G R | F10 Roadmap vs Linear Reviews (`G` then `R`) | Reviews uses `G Shift+R` (F29, D-F29-1); `O R` is new and free |
| Mod+B | issue list layout toggle vs F29 unified/split | disjoint scopes (list vs review-diff) |
| C | global Create issue vs F29 comment on diff row | scoped override while a diff row has focus |
| J / K, N | list selection, comments panel next thread vs F29 file / thread navigation | scope `review-diff` only |
| G S | Linear Settings (`G` then `S`) vs plain `S` (issue scope: set status) | no conflict: `G S` is a two-key chord in scope `global`, plain `S` is a one-key binding in scope `issue`; the single-key switch turns both off together. Checked against every `G` row above: `G S` is unused |
| O W | Linear Switch workspace (`O` then `W`) vs plain `W` (log time, issue scope) and the other `O` chords (`I`, `L`, `U`, `T`, `F`, `R`) | no conflict: second key `W` is unused among `O` chords |
| Shift+H (reminders) vs H (snooze) | `Shift+H` issue, list and board scope (Remind me); `H` inbox, triage and reviews scopes (Snooze) | no conflict: disjoint scopes; the single-key switch turns both off together (batch 33) |
| Mod+Backspace / Mod+Delete | issue delete (list, board, issue scope) vs word-delete in text fields and inbox `Backspace` | not bound while a text field has focus; inbox `Backspace` is a disjoint scope (batch 33) |
| M then R/B/X/M | Mark as chords vs `M` merge dialog (support ticket scope) | chords not bound in the `ticket` scope; `Shift+M` (move to team) is a different key (batch 33) |
| Y then letter | Copy chords | `Y` unused elsewhere (checked against every row above); `Y` is not a browser shortcut when no modifier is held (batch 33) |
| Shift+I | `I` assign to me vs insights | `Shift+I` is free; `Mod+I` stays the details sidebar (batch 33) |
| Opt+Shift+Q | Linear Log out | **rejected**: Alt+Shift+letter is forbidden by the binding rules above (Windows and Linux toolbar focus, macOS dead keys; `keymap.test.js`). Log out has **no key binding** by default: command menu entry "Log out" plus the workspace and user menus. Alternative if the owner wants a key: leader chord `G Shift+Q` (free); proposal awaiting owner, not applied |

## Source of truth, generated tables and per-platform bindings (owner decision N6, Nov 20)
- `shortcuts/shortcuts.json` (in `draqen-ui`, built by F26-U07) is the single source of truth. `scripts/build-shortcuts-docs.mjs` generates the binding tables of this file (Global, scoped tables, the legend, the browser-conflict audit rows with `reserved_by`) from it and CI fails when the checked-in tables differ from the generated ones. Until U07 lands these tables are hand-kept and are the input to the first `shortcuts.json`. The mock's `src/keymap/shortcuts.js` is evidence, not the source.
- Each action has `keys` per platform: `{ "mac": [...], "win": [...], "linux": [...] }` (default `all`). Replacements for browser-reserved keys (`Shift+O`, `Shift+M`, `Shift+A`, and the second-tier list in Browser conflicts) are bound on every platform with no per-platform array for these rows (K1); per-platform arrays are needed only for `Mod`. Every such action stays reachable from the command menu and a visible button. No action may be reachable only by a dead key.
- `Mod+Shift+Space` is matched by `event.code === 'Space'`; Shift+letter bindings are matched by `event.key` (the produced character, so they follow the user's layout). The keymap tests include the fixture table in `docs/tools/keymap-layouts/layout-test.mjs` (see Layout check); real-OS verification is a U07 manual checklist item, status: unverified.

## Help dialog (`Mod+/`, alias `?`)
- Opens from anywhere inside `<draqen-app>`; `Esc` closes and returns focus to the previous element. `?` is ignored in text fields, `Mod+/` works everywhere.
- Lists bindings grouped by scope with the current page's scopes first; the search box filters by action or keys; shows the user's rebound keys, not the defaults, and hides single-key rows when the user disabled single-key shortcuts (with a note saying so and a link to Preferences > Shortcuts).
- Rows with a browser conflict show a warning marker; its tooltip says which browsers reserve the keys and names the alternative (command menu entry, button, or chord) from the table below. Leader chords show their letter list.
- Reads the same `shortcuts` data as the keymap and the command menu, so it can never drift from the real bindings.

## Rebinding, single-key switch, conflict detection
- Preferences > Shortcuts lets each user rebind any action and has the per-user switch **Disable single-key shortcuts** (accessibility; keeps only shortcuts that need a modifier, including the `Mod+Shift+Space` leader chord and its letters; plain-letter chords such as `G I` are off too in the mock; every action stays reachable from the command menu). Turning it off must not remove access: every action stays in the command menu.
- Conflict detection when rebinding: reject a key that equals, or is a prefix or extension of, another binding in an overlapping scope (global overlaps everything; a chord prefix blocks its continuations); reject keys in the reserved list below with the message "reserved by <browser>"; allow a reserved key only after an explicit confirm and then store the flag `userForcedReserved`; modifier-less keys are rejected in text fields.
- The mock implements this in `preferences-shortcuts/conflicts.js` using `RESERVED` from `keymap/shortcuts.js`.

## Browser conflicts
Mod = Cmd (macOS) or Ctrl (Windows, Linux). Claims come from memory and no source was checked; each uncertain claim is marked **unverified**. Severity: **High** = browser acts first or the page cannot reliably intercept; **Medium** = the page can usually `preventDefault` but it shadows a useful browser action; **Low** = rare or only some layouts.

### Audited bindings that conflict
| Binding | Who reserves it | Severity | Origin | Mitigation |
|---|---|---|---|---|
| Mod+Shift+N | Chrome, Edge, Firefox (private / incognito window); Safari (private window) | High | Draqen (removed) | Replaced by single key `N` in the queue |
| Mod+Shift+T | all browsers (reopen closed tab) | High | Draqen (removed) | Replaced by `Mod+Shift+Space` then `T`; `T` in the rule editor |
| Mod+Shift+I | Chrome, Edge, Firefox on Windows/Linux (DevTools); macOS uses Cmd+Opt+I; Safari Cmd+Shift+I = mail page (unverified) | High | Draqen (removed) | Replaced by `Mod+Shift+Space` then `I` |
| Mod+Shift+P | Firefox (private window), Chrome Windows/Linux (print preview, unverified), Safari (page setup, unverified) | High | Linear (set parent) | **Replaced by `Shift+U`** (Up to parent); command menu, header button |
| Mod+Shift+O | Chrome, Edge, Firefox on Windows/Linux (bookmark manager / library); Chrome macOS Cmd+Shift+O (bookmark manager, unverified) | High | Linear (sub-issue) | **Replaced by `Shift+O`** (issue and list scope; `Shift+O` in reviews is a disjoint scope); command menu, button |
| Mod+Shift+M | Chrome (profile switcher, all platforms), Firefox (responsive design mode) | High | Linear (move to team) | **Replaced by `Shift+M`** (documents `Shift+M` move is a disjoint scope); command menu, button |
| Mod+Shift+A | Chrome (tab search, Ctrl+Shift+A on Windows/Linux and Cmd+Shift+A on macOS, unverified), Firefox (add-ons) | High | Linear (attach file) | **Replaced by `Shift+A`**; paperclip button; also `Mod+Shift+Space` then `A` in the composer |
| Mod+Shift+S | Edge (web capture), Firefox (screenshot) | High | Linear (subscribers / strikethrough) | **Replaced by `Shift+W`** (Subscribers); strikethrough via toolbar and `~~x~~` only |
| Mod+Alt+M | macOS "Minimize All" (Cmd+Opt+M, unverified); some Linux desktops | Medium | Linear (inline comment) | **Replaced by `Shift+Q`** (Quote) while text is selected in a description or document; selection popover |
| Mod+J | Chrome and Firefox on Windows/Linux (downloads) | High | Linear (agent chat) | **Replaced by `G J`**; chat button in the header |
| Mod+K | Chrome, Firefox (focus search/omnibox, Windows/Linux) | Low | Linear (command menu, kept) | `preventDefault` works; button in the top bar |
| Mod+F | all browsers (find in page) | Medium | Linear (search in view, kept) | Overrides only while a list or inbox has focus; press again or focus the page to reach browser find; command menu "Search in view" and a search button |
| Mod+B | Firefox (bookmarks sidebar, unverified); bold in editors | Medium | Linear (list/board toggle, kept) | Command menu, layout toggle button; not bound while an editor has focus |
| Mod+I | Firefox (page info, unverified); italic in editors | Medium | Linear (details sidebar, kept) | Command menu, sidebar button; editors keep italic |
| Mod+S | all browsers (save page) | Low | Draqen (rule editor, KB editor save) | `preventDefault` only when focus is inside the editor; visible Save button |
| Mod+/ | none known; Firefox / Linux input methods (unverified) | Low | Linear (help, kept) | `?` alias; help button in the top bar |
| Mod+Shift+Space | none known on Chrome, Edge, Firefox, Safari. OS: ChromeOS Ctrl+Shift+Space (previous input method, unverified), some IBus / CJK IME configurations (unverified) | Low | Draqen leader | Matches `event.code === 'Space'` (layout independent), ignored while `isComposing`, rebindable, visible button, command menu entry |
| Mod+Shift+F | Chrome macOS (always show toolbar in full screen, unverified); Firefox / Edge on some builds (unverified) | Medium | Draqen (removed) | Replaced by `G F` |
| Mod+Alt+T | Ubuntu/GNOME terminal and other Linux desktops | High on Linux | Draqen (removed) | Replaced by `W` |
| Mod+Alt+H | macOS "Hide Others" | High on macOS | Draqen (removed) | Replaced by `Mod+Shift+Space` then `H` |
| Mod+Alt+J | Chrome DevTools console on macOS (Cmd+Opt+J), Linux desktop shortcuts | High | Draqen (removed) | Replaced by `Mod+Shift+Space` then `M` |
| Mod+Alt+K | Firefox web console on macOS (Cmd+Opt+K, unverified) | Medium | Draqen (removed) | Replaced by `Mod+Shift+Space` then `K` |
| Mod+Alt+V / R / P / F | Linux desktop `Ctrl+Alt+letter` shortcuts (unverified); macOS Cmd+Opt+letter system and browser menu items (unverified) | Medium | Draqen (removed) | `Mod+Shift+Space` leader letters |
| Mod+Alt+Enter | none known; Windows/Linux desktops (unverified) | Low | Draqen (removed) | `Mod+Shift+Space` then `S` menu |
| Mod+. | Safari (stop loading, unverified), macOS (cancel) | Medium | Draqen (removed) | Replaced by `U` |
| Mod+Shift+L | Safari (show sidebar, unverified) | Medium | Draqen F22 (removed) | Replaced by `Shift+L` |
| Mod+Shift+V | all browsers (paste as plain text) | High | Draqen composer visibility (removed) | Replaced by `Mod+Shift+Space` then `I` |
| Mod+Shift+. | macOS file dialogs (show hidden files), no browser use known | Low | Linear (copy branch name, kept) | Command menu entry; unverified |
| Alt+Left / Alt+Right | all browsers on Windows/Linux (back / forward) | High | Draqen (removed) | Board `[` / `]`, roadmap `Shift+Left/Right` |
| Alt+1 .. Alt+8 | Chrome and Firefox on Linux (select tab); Firefox Windows (tabs, unverified) | High on Linux | Draqen (removed) | Plain `1`..`8` in the page scope |
| Alt+N | Windows/Linux Alt+letter menu mnemonics (unverified); macOS Option+N dead key (tilde) in fields | Medium | Draqen (removed) | Plain `N` in the customers list |
| Alt+F | Chrome, Edge, Firefox on Windows/Linux (open browser menu) | High | Linear (favourite) | **Replaced by `Shift+F`**; star button |
| Alt+C / Alt+V / Alt+U | Windows/Linux menu mnemonics (unverified); macOS Option dead keys inside fields only | Low | Linear (kept) | Command menu, buttons; not bound in editors |
| Alt+Shift+Up / Down | Alt+Shift is the layout switch on Windows (modifier only; letters affected, arrows probably not, unverified) | Low | Linear (kept) | Command menu "Move to top / bottom" |
| Alt+Shift+Left / Right | none known (browsers use Alt+Left/Right) (unverified) | Low | Draqen F13 category reparent | Keep, plus a "Move under..." menu item |
| `/` and `'` single keys | Firefox quick find (when the page lets the key through) | Low | Linear (search, kept) | `preventDefault` on keydown; search button |
| Space (list quick look) | page scroll | Low | Draqen | `preventDefault` only while the list has focus |
| `+` / `-` (roadmap) | page zoom is `Mod`+`+`/`-`, not the bare keys | Low | Draqen | Bare keys only |
| Esc | Safari / Firefox stop loading or exit fullscreen (browser fullscreen only) | Low | Linear | Draqen fullscreen is not browser fullscreen |
| Mod+Z / Mod+Shift+Z / Mod+A / Mod+Delete | native text editing; Linux Ctrl+Shift+Z redo | Low | Linear / Draqen | Only intercepted when focus is not in a text field |

### Layout check (leader `Mod+Shift+Space`, decided Nov 20)
Which layouts type `;` how (published layout charts, unverified on hardware): unshifted on US, UK, French AZERTY, Dvorak, Colemak; needs Shift on German QWERTZ, Nordic (Swedish, Finnish, Norwegian, Danish), Spanish, Italian (`Shift+,`; AltGr on some). The physical US `Semicolon` key is `M` on AZERTY, `Ö`/`Ø`/`Ñ`/`Ò` on the shifted-`;` layouts, `S` on Dvorak and `P` on Colemak, so `event.key === ';'` fails on four layout families and `event.code === 'Semicolon'` hijacks `Mod+M` (macOS minimise), `Mod+S` (save), `Mod+P` (print). Candidates rejected: `Mod+.` (Safari/Firefox stop loading, macOS cancel; Shift needed on AZERTY), `Mod+/` (Shift on German, Nordic, Spanish, Italian), `Mod+,` (macOS Preferences), `Mod+Backquote` (macOS window switch; position varies), `Mod+Space` (Spotlight, input-source switch). `Mod+Shift+Space` is chosen: same `code` and `key` on every layout, no known browser binding, three-key but one hand.
Fixture test: `node docs/tools/keymap-layouts/layout-test.mjs` (9 layouts x 3 platforms, 301 assertions: leader resolves on all, does not fire for `Mod+Space`, Alt variants or during IME composition, Shift+letter bindings resolve by `event.key`, and the old `Semicolon` design is shown to collide). **Synthetic events do not prove real OS layouts.** Manual verification checklist (U07 acceptance, status unverified): on a real keyboard set to each of AZERTY, QWERTZ, Nordic, Spanish, Italian, Dvorak, Colemak, press the leader in Chrome, Firefox, Safari (macOS), Edge on Windows and Linux; confirm the menu opens, the page does not scroll, no browser or OS action fires, and with a CJK IME active nothing fires mid-composition; confirm `Shift+O`, `Shift+M`, `Shift+A` in each layout; record results in `docs/spikes/`.

### Bindings checked with no known reservation
`G`/`O` chords, all single letters and digits, `?`, `Mod+Enter`, `Mod+Shift+Enter`, `J`/`K`, `Tab`, arrow-only keys, `Shift+letter` single-key family (`Shift+V`, `Shift+E`, `Shift+D`, `Shift+C`, `Shift+S`, `Shift+T`, `Shift+Z`, `Shift+L`), `Alt+Up/Down` (unverified on macOS paragraph moves inside text fields only).

### Rules that follow
- Linear-shipped bindings stay and keep Linear behaviour; each flagged row above must have (a) a command-menu entry, (b) a visible button with the hint, (c) a note in the help dialog.
- A Draqen-originated binding that conflicts is replaced in this order: single key in a list/queue/page scope, `G`/`O` chord, `Mod+Shift+Space` leader in editors, `Mod+Enter` family. Never `Alt+letter` in editors on macOS, `Alt+Shift+letter` on Windows/Linux, `Ctrl+Alt+letter` on Linux.
- The mock keeps the `RESERVED` list in `src/keymap/shortcuts.js` and a test fails when a non-Linear binding collides with it.

<!-- shortcuts:generated:start -->
<!-- generated by `npm run shortcuts:build` in draqen-ui from the core shortcuts and the feature manifests; do not edit by hand -->

## Registered shortcuts (generated)

Merged from the platform core shortcuts and every feature manifest. `Mod` is Cmd on macOS and Ctrl elsewhere. Build-time conflict detection covers duplicate ids and same or prefix key sequences in overlapping scopes on every platform.

### Scope `global`

| Keys | Action id | Source |
|---|---|---|
| `?` | `app.shortcut_help` | core |
| `Mod+k` | `app.command_menu` | core |
| `g s` | `nav.settings` | core |
| `o w` | `workspace.switch` | core |

<!-- shortcuts:generated:end -->
