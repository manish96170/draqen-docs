---
name: docs-find
description: Find things in the Draqen docs in seconds (work units, permission atoms, rule ids, decisions, tables, lane owners, claims) with a deterministic finder. Use it before grepping blindly or reading a whole feature doc.
---

# docs-find

`python3 docs/tools/find/find.py <subcommand> <query>`. Standard library only, no network, no LLM. It uses ripgrep when installed and a pure-python scan otherwise; both give the same output. Typical run: well under a second.

## When to use it
- You have a unit id, atom, rule id, table name or a few free words and need the file, line and section that owns it.
- You start a unit (`unit`, `claim`, `owner`) or a review (`rule`, `decision`, `table`) and want the row, claim state and owning doc without reading 2,000-line feature docs.
- Run it first. Then open only the printed `file:line`.

## Subcommands
| Command | Answers |
|---|---|
| `unit <ID>` | Row of `work-units.json` (title, lane, size, deps, files, status), claim state, feature-doc sections that mention it, PR hints from lane logs. `F10-92`, `F10:U-F10-92`, `F00-U43` and `F00:U43` all work. |
| `claim <unit>` | Claim file status, branch, PR and the KB status. |
| `atom <name>` | Permission atom or entitlement key: catalogue entry, grants, feature and data-model docs that use it. Contract fragments live in the `draqen-api` repo and are not searched. |
| `rule <ID>` | Defining line and following lines of `R-F12-17`, `RULE-4`, `LOCK-5d`, `B58-PERM1`, `D-evt-9` and similar. A trailing letter resolves through its parent id. |
| `decision <id or words>` | `DECISIONS-ANSWERED.md`, `DECISIONS-FDOCS.md`, `CEO-BOARD.md` and the lane `DECISIONS.md` files. |
| `table <name>` | Data-model section that defines the table, the generated `docs/db/tables` entry and the feature docs that use it. |
| `owner <path or module>` | Lane and person from `PARALLEL-LANES.md` (feature doc, lane log, platform path, or the unit rows that name the path). |
| `grep <terms...> [--scope features\|data-model\|ui\|build\|all]` | Ranked search, best sections first, with the heading of each hit. |
| `where <free words>` | One token: tries unit id, atom, rule id, table. Several words: ranked grep plus exact lookups of any id-like token (printed as notes). |

Options before the subcommand: `--all` (no 40-line cap), `--json` (machine output), `--root <dir>`.

## Reading the output
Each hit is `file:line  § section heading` followed by 1 to 3 lines of excerpt. Output is sorted and ranked by fixed rules, so the same query gives the same answer. Exit code 1 means no match.

## Tips
- Two or three distinctive words beat a sentence: `where boot chunk budget`, `where F15 publish atoms`. An `Fnn` word boosts that feature's doc.
- Hits under lane logs, `WAVE*`, `SKIP-LIST`, `HANDOFF.md` and `DECISIONS-*` rank lower on purpose; use `decision` or `--scope build` to look there.
- The finder reads `work-units.json`, `status.json`, the claims and the merged catalogue as they are. It never edits anything.
- If a doc restructure breaks a lookup, `python3 -m unittest discover -s docs/tools/find` fails in CI; fix the finder or the test in the same PR.

## Tests
`python3 -m unittest discover -s docs/tools/find` (about 20 s; the tests run against the real docs).
