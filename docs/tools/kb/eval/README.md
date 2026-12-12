---
id: kb-eval-readme
title: KB eval (question set, runner and CI gate)
audience: internal
status: built
features: []
entitlement: none
verified_against: 2026-12-12
owner: Docs team
---

# KB eval

KB-1 PR 3 (`docs/build/claims/KB-1.md`). A fixed set of real questions with the sources that truly answer them. The runner asks each question through the same code path as the MCP tools (`docs/tools/kb/mcp/tools.py`) and fails when search quality or truth behaviour drops. Offline, deterministic, Python 3 standard library only.

```
python3 docs/tools/kb/eval/run_eval.py                       # builds a docs-only index in a temp folder, prints the report
python3 docs/tools/kb/eval/run_eval.py --db kb-index.sqlite  # use an index you already have
python3 docs/tools/kb/eval/run_eval.py --api-root <DRAQEN_API_ROOT> --api-ref origin/main   # adds the contract questions
python3 docs/tools/kb/eval/run_eval.py --json --report-file report.json
```

Exit code 0 passes, 1 is under a threshold, 2 is a malformed question file or a missing index.

## What is measured

| Metric | Over | Gate |
|---|---|---|
| hit@1, hit@3, hit@5 | positive `kb_search` questions: any expected source in the first 1, 3 or 5 results | hit@3 at least 0.80 |
| MRR | the same questions, 1 / rank of the first expected source | reported |
| status correctness | questions with `status`: `kb_status` returns that status, or the best expected hit has that effective status, and the answer text carries the truth note ("I cannot confirm this is built" or "designed/proposed, not built") whenever the status is not built | at least 0.90 |
| negative correctness | questions with `negative: true`: the thing does not exist. Both parts must hold. (a) The tool's own verdict says so: `kb_status` reports not found or `not_confirmed` with "I cannot confirm this is built."; `kb_search` answers with the prefix "I cannot confirm this is built. No source mentions <terms> together ..." (produced when no returned chunk has all the distinctive query terms within 6 words of each other) or returns nothing. (b) No top 3 result is `built` unless its snippet contains the subject terms, and, with `absent`, no top 3 result names an absent word | 100 percent |

Questions marked `api: true` need an index built with `--api-root`; without it they are listed as skipped, not failed. Thresholds can be tightened or relaxed for a run with `--min-hit3`, `--min-status`, `--min-negative`; CI uses the defaults.

## Question file format

`questions.yaml` is a strict line-based subset of YAML (the runner parses it itself, no PyYAML). A list of flat entries; `#` starts a comment line; no tabs.

```
- id: AD01
  question: Which ADR chose the UI component library and what was rejected?
  tool: kb_search
  expect: docs/adr/016-ui-component-foundation.md
  status: designed
```

| Key | Meaning |
|---|---|
| `id` | unique, letters, digits, `_` `-` |
| `question` | the question in the words a person would use; for `kb_search` it is the query |
| `tool` | `kb_search` or `kb_status` |
| `args` | JSON object of tool arguments. Required for `kb_status` (`{"ref": "F00-U43"}`); for `kb_search` default `{"query": <question>}` |
| `expect` | sources, separated by ` \| `; any one in the top 3 is a hit. Forms: `file`, `file#section` (case-insensitive part of the section path), or a glob on the file |
| `status` | expected effective status: `built`, `designed`, `proposed`, `mixed`, `contract`, `unconfirmed`, `in_progress`, `not_confirmed`, `undecidable`, `partly_built`, `unknown` |
| `negative` | `true` when the thing does not exist (no `expect`) |
| `absent` | for negative `kb_search`: extra check on top of (a) and (b): words (` \| ` separated) that must not appear in a top 3 result |
| `file_wide` and `why` | `file_wide: true` allows a bare-file `expect` for a file with more than 8 chunks and needs `why:` (only for questions about a whole document). Otherwise such an `expect` is a config error (exit 2): use `file#section` |
| `api` | `true` when the answer lives in the api contract |

Values must not contain `: ` or ` #` (this keeps the file valid YAML for other tools). A malformed file exits with code 2 and lists every problem with its line.

## Rules for the questions

- Write them the way an engineer or the CEO asks, not by copying a heading.
- Prefer `file#section` anchors; they must name the section that really holds the answer.
- Set `expect` from the true source of the answer, after reading the repo. Never from what the engine returned.
- Do not weaken or delete an honest question to make the gate pass. If hit@3 falls, fix the index (field weights, tokenisation, synonyms, stopwords) with a test, or fix the doc so the answer is findable.
- Add a negative question for each thing that someone might wrongly assume exists.
- `status` values depend on `docs/tools/kb/status.json`, so when units get built, a status question may need a new expected value in the same PR that updates the snapshot.

## Add a question

1. Ask it with `kb_search` or `kb_status` and read the real answer in the repo.
2. Append the entry to `questions.yaml` with the true sources.
3. Run `python3 docs/tools/kb/eval/run_eval.py` and the tests (`python3 -m unittest discover -s docs/tools/kb/tests`). The tests check that every expected file exists and that the file has at least 45 questions, 6 negatives and 8 status questions.

## CI

The docs `check` job (`.github/workflows/agents-symlink.yml`) runs the eval on every PR; a miss fails the job. `.github/workflows/kb-index.yml` runs it after the build on main and uploads the JSON report next to the index artifact. The CI index is docs only, so contract questions are skipped there; run them locally with `--api-root` (see the PR body of KB-1 PR 3 for the numbers).
