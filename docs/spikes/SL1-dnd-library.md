# SL1: Drag-and-drop library (dnd-kit) inside the Shadow DOM (1 day, UI library spike; brief only, not run)

Created Nov 20 from owner decision N11 (`features/DECISIONS-ANSWERED.md` batch 12): adopt maintained libraries for the lazy chunks (drag and drop) after a one-day spike shows no Shadow DOM or budget failure. Read `README.md` "Common rules" first. Local only, no AWS, no cost. Code goes under `spikes-work/SL1/` (new), report to `reports/SL1-report.md`.

## 1. Goal
Decide, with measurements, whether dnd-kit (core, sortable) or a comparable maintained package (pragmatic-drag-and-drop is the alternative) replaces the own implementation specified in design-system 4.4 and 5.22 (Board), 5.15 (Sidebar), 5.37 (SortableList), F26-U45. Keep the own implementation as the fallback if any gate fails.

## 2. Why it matters
The 180 KB first-load budget justifies owning code that ships in the first load (router, `idb` wrapper). It does not justify owning lazy chunks. Adopting a maintained library removes about 1 to 2 of the 4 to 6 unit-days the review estimated across the F26 reorder kit (U45) and the chart, graph and diff feature units, and removes a correctness surface. The saving is only booked after the spike passes.

## 3. Hypotheses and gates
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Pointer drag with pointer capture works inside an open shadow root in the three engines (mouse, touch, pen) | scenario passes in Chromium, Firefox, WebKit |
| H2 | Drag overlay renders in the design-system layer root (portal inside the shadow root) | overlay inside the shadow root, no `document.body` node |
| H3 | Keyboard alternative: lift, move, drop, cancel with live announcements (WCAG 2.1.1, 2.5.7) | passes with `useReorderKeyboard` semantics of F26-U45 |
| H4 | Virtualised list (10,000 rows, fixed `--dq-row-h`): dragged id pinned, drop index from index math | 60 fps scroll while dragging, no long task > 50 ms |
| H5 | Auto-scroll at the container edge and board column drop with RTL | works, RTL-aware |
| H6 | Size of the lazy chunk (core + sortable + modifiers used) | <= 12 KB gz and not in the first-load static graph (own engine about 3 KB) |
| H7 | Licence, maintenance, bundle side effects | permissive licence, release in the last 12 months, `sideEffects` declared |

## 4. Method
1. Build a minimal harness page inside an open shadow root in Chromium, Firefox and WebKit (reuse the S3 harness: `spikes-work/S3`).
2. Implement the reference scenario of design-system 4.4 and 5.22 (Board), 5.15 (Sidebar), 5.37 (SortableList), F26-U45 with the library and with the own approach (or its sketch); measure size with the S5 `size.mjs` script (gzip, static graph must stay out of the first-load entry).
3. Run the checks of the gate table; record versions, licence (must be permissive: MIT, ISC, BSD or Apache-2.0), last release date and open-issue count.
4. Check the F26 rules: no `document.body` access, no window key listeners, everything inside the shadow root and `.dq-root`; a11y check with axe.

## 5. Decision rule
GO (adopt) only if H1 to H7 all pass. Otherwise NO-GO for that library: keep the own implementation and record the failing gate. A partial result (works but over the size limit) is a NO-GO unless the size waiver is accepted by the owner.

## 6. Doc changes if GO
design-system 4.4 and D-ds-3 (library chosen, fallback = own engine), F26-U45, 7.5 lazy chunk map, `reuse-architecture.md` FE-C15. Then reduce the sizes of the affected units in the feature docs and rerun `tools/work-units/build.py`.

## 7. Report
`reports/SL1-report.md`: versions, sizes, results per gate, GO/NO-GO, doc patches. Add the verdict to the go/no-go table in `README.md`.
