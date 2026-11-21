# SL3: Diff engine and viewer library (1 day, UI library spike; brief only, not run)

Created Nov 20 from owner decision N11 (`features/DECISIONS-ANSWERED.md` batch 12): adopt maintained libraries for the lazy chunks (diff) after a one-day spike shows no Shadow DOM or budget failure. Read `README.md` "Common rules" first. Local only, no AWS, no cost. Code goes under `spikes-work/SL3/` (new), report to `reports/SL3-report.md`.

## 1. Goal
Decide, with measurements, whether the `diff` (jsdiff) package for text and word diff, and a maintained code-diff viewer or Myers implementation for `CodeDiffView` replaces the own implementation specified in design-system 5.36 (Diff viewer) and 5.37 (CodeDiffView), F29 section 9.4. Keep the own implementation as the fallback if any gate fails.

## 2. Why it matters
The 180 KB first-load budget justifies owning code that ships in the first load (router, `idb` wrapper). It does not justify owning lazy chunks. Adopting a maintained library removes about 1 of the 4 to 6 unit-days the review estimated across the F26 reorder kit (U45) and the chart, graph and diff feature units, and removes a correctness surface. The saving is only booked after the spike passes.

## 3. Hypotheses and gates
| ID | Hypothesis | Pass threshold |
|---|---|---|
| H1 | Line and word diff of 5,000-line files in a worker | p95 < 150 ms for a 5,000-line file with 200 changed lines |
| H2 | JSON, rich-text (ProseMirror JSON) and config diffs can be built on the same primitives | the three `kind`s of 5.36 produce correct hunks on 20 fixtures |
| H3 | Rendering of unified and split layouts is virtualised and works in an open shadow root | 60 fps scroll on 20,000 diff lines |
| H4 | Accessibility: `<ins>`/`<del>` words, group labels, signs plus tint (not colour only) | axe clean |
| H5 | Lazy chunk size (engine + viewer) | <= 15 KB gz, not in the first-load static graph |
| H6 | Licence and maintenance | permissive licence, release in the last 12 months |

## 4. Method
1. Build a minimal harness page inside an open shadow root in Chromium, Firefox and WebKit (reuse the S3 harness: `spikes-work/S3`).
2. Implement the reference scenario of design-system 5.36 (Diff viewer) and 5.37 (CodeDiffView), F29 section 9.4 with the library and with the own approach (or its sketch); measure size with the S5 `size.mjs` script (gzip, static graph must stay out of the first-load entry).
3. Run the checks of the gate table; record versions, licence (must be permissive: MIT, ISC, BSD or Apache-2.0), last release date and open-issue count.
4. Check the F26 rules: no `document.body` access, no window key listeners, everything inside the shadow root and `.dq-root`; a11y check with axe.

## 5. Decision rule
GO (adopt) only if H1 to H6 all pass. Otherwise NO-GO for that library: keep the own implementation and record the failing gate. A partial result (works but over the size limit) is a NO-GO unless the size waiver is accepted by the owner.

## 6. Doc changes if GO
design-system 5.36 and 5.37, F29 9.4 and its work units, 7.5 lazy chunk map. Then reduce the sizes of the affected units in the feature docs and rerun `tools/work-units/build.py`.

## 7. Report
`reports/SL3-report.md`: versions, sizes, results per gate, GO/NO-GO, doc patches. Add the verdict to the go/no-go table in `README.md`.
