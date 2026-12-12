---
id: kb-index-readme
title: KB engineering knowledge index (builder and search helpers)
audience: internal
status: built
features: []
entitlement: none
verified_against: 2026-12-12
owner: Docs team
---

# KB engineering knowledge index

KB-1 PR 1 (`docs/build/claims/KB-1.md`, programme in `docs/build/CEO-BOARD.md` section h). A read-only SQLite FTS5 index of the engineering knowledge, ranked with BM25. PR 2 wraps `search.py` in an MCP stdio server (`docs/tools/kb/mcp/README.md`); PR 3 adds the eval (`docs/tools/kb/eval/README.md`). Python 3 standard library only, no network, no paid calls.

## Build locally

```
python3 docs/tools/kb/index/build.py --docs-root . --out /tmp/kb.sqlite
python3 docs/tools/kb/index/build.py --docs-root . --api-root <DRAQEN_API_ROOT> --api-ref origin/main --out /tmp/kb.sqlite
```

- `--api-root` is optional. Without it the index is docs only, and `meta` records `api_included=no`.
- `--api-ref` reads the api repo at a git ref (use `origin/main`) so the working tree is never read. Without it the working tree is read and contract chunks get status `contract`, not `built`, because a working tree does not prove "merged".
- `--prev PATH` reuses a previous index (default: the existing `--out`). `--hash` prints the logical dump hash. A build of the real repo takes about 4 seconds.

## What is indexed

| source_kind | Source | Chunks |
|---|---|---|
| `doc` | `docs/**/*.md`, by Markdown heading, section path `H1 > H2 > H3`, capped at 1800 characters, split on paragraph then sentence | one per section piece |
| `contract` | api `contract/*.yaml` fragments (not `_base`, `common`, `breaking-allow`) | one per operation, one per schema component |
| `catalogue` | api `catalogs-snapshot/` README, `permissions.merged.md`, `events.merged.md` | by heading |
| `unit` | `docs/tools/work-units/work-units.csv` | one per unit row, status from `status.json` |
| `status` | `docs/tools/kb/status.json` | one per feature |

Each chunk stores `chunk_id` (stable hash of file, section and position), `doc_id`, `title`, `section_path`, `feature_ids`, `status` (effective), `declared_status`, `status_basis`, `audience`, `entitlement`, `source_file`, `line_start`, `line_end`, `repo`, `commit_sha`, `source_kind`, `keys` (ids that should match exactly) and `body`. Tables: `chunks`, `unit_status`, `feature_status` and `merged_prs` (copies of `status.json` and `merged-prs.json`, written by `statusdb.py`, so status answers need only the index), `chunks_fts` (FTS5, `porter unicode61`; `bm25` weights title 4, section 3, body 1, keys 6), `files` (content hash per source, drives incremental builds), `skipped`, `meta`.

## Truth rules

Status follows `docs/build/KB-TRUTH-RULES.md`. The index never invents `built`.

- `doc`: `declared_status` is the owner claim (front matter, else `proposed` under `docs/research`, `docs/spikes`, `docs/review`, else `designed`). The effective `status` is evidence-based: `designed`, `proposed` and `mixed` stay as declared; a doc declaring `built` is `built` only when every feature it names is `built` in `status.json`, otherwise it is `unconfirmed` (declared built, no evidence): answers must say "I cannot confirm this is built". `status_basis` says why.
- `unit`: `built` only when `status.json` says built; all other states are `designed` and the body says "I cannot confirm this is built".
- `contract`: the api repo marks fragments that have no handler with `x-draqen-stability: designed` (see `tools/gen/routes` in draqen-api). Those are `designed`. Other fragments read from the api git ref are `built` (merged contract). Read from a working tree they are `contract`. This is a mirror of the api convention; it proves the contract is merged, not that every handler is complete.
- `catalogue`: status `contract` (a generated snapshot is not code proof).
- `status` chunks are `built` or `mixed` per feature.

## Determinism and incrementality

No timestamps, sorted inputs, stable ids. Two builds of the same inputs have the same `dump_hash` (hash of all tables plus FTS content and rank). An incremental build re-chunks only files whose content hash changed (and everything when the builder version or settings change) and equals a full build; both are tested.

## Output hygiene

`hygiene.py` drops any chunk matching secret-looking patterns (cloud keys, tokens, private key blocks, credential assignments); dropped chunks are listed in the `skipped` table and counted in `meta.skipped_total`. Local absolute paths (user home, temp and runner folders, Windows user paths, placeholder forms such as a user-name token) are redacted to `<LOCAL_PATH>` in every stored text field; the count is in `meta.path_redactions_total` and per file in `files.redactions`. The builder never edits the source docs.

## Extraction check

`files.op_lines` counts `operationId` lines in each contract fragment and `files.op_extracted` the operations extracted. A difference prints a WARNING on stderr and is listed in `meta.contract_op_mismatches`, so silent omission cannot recur. Path keys may be unquoted, single or double quoted. Tests against the real fragments run with `KB_API_ROOT=<api checkout> [KB_API_REF=origin/main]`. Search text is sanitised: every token is quoted, so user text never raises an FTS5 syntax error; ids such as `F00-U43` stay one token.

## Search helpers (`search.py`)

`connect`, `search(db, query, feature, status, audience, source_kind, limit)`, `get_chunk`, `get_doc` (id, path, or `path#Section`), `status_from_index(db, ref)` (status with evidence from the stored tables), `status_of(unit_or_feature)` (reads `status.json`; unknown or not confirmed answers "I cannot confirm ... is built"), `related(feature)`.

## CI

`.github/workflows/agents-symlink.yml` (job `check`) runs the tests and a build with a determinism check on every PR. `.github/workflows/kb-index.yml` builds on every push to main and uploads artifact `kb-index` (not committed, 14 days). The artifact is docs only; adding the api checkout in CI needs a read token for the private api repo, which is an open item.

## Excluded from the index

`INDEX_EXCLUDE` in `build.py` lists tooling docs about the KB itself: `docs/tools/kb/eval/` and `docs/tools/kb/DEMO.md`. They repeat the eval and demo queries word for word, so they would outrank the real sources for exactly those queries, and they are not product knowledge. A trailing slash means a directory. `docs/tools/kb/README.md` and `docs/tools/kb/mcp/README.md` stay indexed. Add a path to the list (and a test) to exclude another tooling doc.

## Ranking details (added with the eval, builder version 3)

- Question words (`what`, `which`, `how`, ...) are dropped from the match when other words remain, so they cannot outrank content words.
- Words that ask for an API operation (`operation`, `endpoint`, `route`) are dropped from the match and lift contract chunks in the ranking (`CONTRACT_BONUS`), so a question that asks which operation makes a given resource lists `createWebhook` before prose that mentions it.
- The `keys` column of a contract chunk also holds the operation id split into words (`createIssue` and `create Issue`), so plain words match it. `F00-U43` style ids are unchanged.
- Results that are further chunks of the same section as a better result are collapsed (the index over-fetches four times the limit), so a long section cannot fill the top 3.
- `kb_search` adds a prefix when no single result has all distinctive query terms within 6 words of each other: "No source mentions <terms>" (the term occurs in no result) or "No single passage mentions <terms> together". Both start with "I cannot confirm this is built." This is a heuristic: it can fire on a good query whose words are spread over a section (a false alarm that errs on the side of caution).
- Phrase matching: adjacent query word pairs (at least one content word) are added as phrases, so "lane A" or "range partitioned" match as units, not as scattered words. Skipped when the query asks for an operation (identifier lookups).
- Document-kind prior: chunks of lane logs, claims, batch proposals, review notes, research, spikes, diagrams and generated table references keep their rank score scaled down by `PRIOR_W` (0.5), so reference docs (features, ADRs, data model, build rules) win ties against repetitive logs; the logs stay findable.
- These are the only ranking levers (field weights, tokenisation, a small synonym and stopword set). Eval questions are never edited to fit the engine.

## Limits

- The index file is about 40 MB (14k chunks, bodies are stored twice: table and FTS); the zipped artifact is smaller.
- Contract chunks come from a line scanner, not a YAML parser: operations and schemas are found by indentation, so unusual layouts may be missed.
- Docs outside the front matter schema get derived status only; keyword search (BM25) only, no embeddings.
