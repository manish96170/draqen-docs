# Manual checks for SL1, SL2 and SL3 (real device and screen reader)

These checks need a person and real hardware. The automated spikes used synthetic touch and pen events in Firefox and WebKit, Playwright's WebKit build (not Safari), and no screen reader. Time: about 90 minutes. Record results in the tables at the end, then give them to the session, which will patch `SL1-report.md`, `SL2-report.md`, `SL3-report.md` and the go/no-go table.

## 0. Serve the spike pages (5 minutes)
Run these in three terminals on your Mac. `--bind 0.0.0.0` lets a phone on the same Wi-Fi reach them. Find your Mac's address with `ipconfig getifaddr en0` (it was `10.71.1.219` when written); call it `MAC`.

```
cd <DRAQEN_ROOT>/spikes-work/SL1/dist && python3 -m http.server 8101 --bind 0.0.0.0
cd <DRAQEN_ROOT>/spikes-work/SL2/dist && python3 -m http.server 8102 --bind 0.0.0.0
cd <DRAQEN_ROOT>/spikes-work/SL3/dist && python3 -m http.server 8103 --bind 0.0.0.0
```
Pages (the part after the port):
- SL1 own engine: `:8101/pages/own.html` (also `dndkit.html`, `pragmatic.html`, `sortable.html` to see why they failed)
- SL2 charts: `:8102/hybrid/index.html` (d3 build) and `:8102/own/index.html` (own primitives)
- SL3 diff viewer: `:8103/index.html`

If a page is blank or missing, tell the session. It will rebuild with `npm run build` in that spike folder. Stop the servers with Ctrl+C when you finish; this is a local network, no secrets.

## 1. Touch and pen on real devices (SL1, about 30 minutes)
Devices wanted (any subset is useful; the first two matter most): an iPhone or iPad with Safari, an Android phone with Chrome, an Android or Windows device with Firefox, an iPad with Apple Pencil (pen).

On each device open `http://MAC:8101/pages/own.html`. Then:

| # | Step | Expect |
|---|---|---|
| T1 | Press and hold a row grip for about half a second, then drag it down three rows and release | The row lands in the new place; the page does not scroll during the drag |
| T2 | Flick-scroll the list without touching a grip | The list scrolls normally and no drag starts |
| T3 | Drag a row to the bottom edge of the list and hold | The list auto-scrolls; releasing drops in the right slot |
| T4 | Start a drag, then lock the screen or switch app and come back | No stuck drag state; the next drag works |
| T5 | Start a drag and drop outside the list | The row returns to its original place |
| T6 | Pen only: drag with the Pencil or stylus; then rest your palm on the screen while dragging | Pen drags; palm does not start a second drag |
| T7 | Rotate the device mid-list (not mid-drag) | Layout stays usable, drag still works |

Safari note: if the page scrolls while you drag in T1, that is the main thing to report (touch-action handling in Safari).

## 2. Screen reader checks (about 45 minutes)
Use VoiceOver on macOS Safari (turn on with Cmd+F5) and, if you have Windows, NVDA with Firefox or Chrome. VoiceOver on iPhone is a bonus (Settings, Accessibility, VoiceOver).

### 2a. Drag and drop keyboard (SL1) at `:8101/pages/own.html`
| # | Step | Expect |
|---|---|---|
| S1 | Tab to a row's grip | Announced as a button with the row name and position (for example "Move ENG-12, 3 of 10") |
| S2 | Press Space or Enter to lift | Announces "lifted" and the position |
| S3 | Arrow Down twice | Announces the new position each time |
| S4 | Space or Enter to drop | Announces "dropped at position 5 of 10" |
| S5 | Lift again and press Escape | Announces cancel and the row is back |

### 2b. Chart (SL2) at `:8102/hybrid/index.html`
| # | Step | Expect |
|---|---|---|
| C1 | Tab to the chart | Reads the chart label and a summary (series count, range) |
| C2 | Arrow Right/Left | Reads each point (series, date, value) |
| C3 | Tab to "Show as table" and open it | The table is reachable and read row by row; scroll region is focusable |
| C4 | Check the legend | Each series has a name; series are told apart by name, not by colour |

### 2c. Diff viewer (SL3) at `:8103/index.html`
| # | Step | Expect |
|---|---|---|
| D1 | Move through the diff with the table commands (VoiceOver: Ctrl+Option+Cmd+T; NVDA: T) | Reads as a table with change groups |
| D2 | Jump to a change group | Reads "Change 3 of 12: removed 2 lines, added 3" |
| D3 | Read an inline word change | Hears the word as inserted or deleted (not just visually coloured) |
| D4 | Use the keyboard shortcut for next change (`]` or `Alt+Down`) | Focus moves and the new group is announced |

Write "heard X" for anything unclear. A vague or missing announcement is a real finding; do not guess what it meant to say.

## 3. Colour-blind palette check (SL2, about 10 minutes)
1. On a Mac, turn on System Settings, Accessibility, Display, Colour Filters, choose Red/Green (deuteranopia), then Protanopia, then Tritanopia.
2. Open `:8102/hybrid/index.html` with all eight series visible.
3. For each filter, can you tell all eight lines or bars apart using colour alone? Then using the marker shapes and dashes?
4. The spike page uses the final palette (`#6D86CD #E1760F #2AA775 #BA2B57 #266D8B #8525F2 #D31B0C #8A9099`).

## 4. Result tables (copy into chat)

Devices used: ______________________ (model, OS, browser version)

| ID | Pass / Fail | What you saw |
|---|---|---|
| T1 | | |
| T2 | | |
| T3 | | |
| T4 | | |
| T5 | | |
| T6 | | |
| T7 | | |
| S1-S5 | | |
| C1-C4 | | |
| D1-D4 | | |
| Colour filters | | |

## 5. What the session does with the results
- All pass: close "real device" and "screen reader" in the three reports; keep the verdicts.
- A failure in the own DnD engine, chart plot or diff viewer: the session opens a fix list in the report and updates the design-system spec (for example `touch-action`, ARIA text, announcement wording) before any build unit starts.
- No verdict flips to a library on a manual result alone; libraries already failed on size or shadow-DOM gates.
