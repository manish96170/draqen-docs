---
id: kb-readme
title: KB-1 knowledge index, MCP server and eval (programme overview)
audience: internal
status: built
features: []
entitlement: none
verified_against: 2026-12-12
owner: Docs team
---

# KB-1: engineering knowledge index, MCP server, eval

Programme: `docs/build/CEO-BOARD.md` section (h), claim `docs/build/claims/KB-1.md`. Goal: one searchable, trustworthy answer source for engineers and agents, which never says something is built unless there is evidence. Python 3 standard library only, offline, no paid calls. Phases 2 and 3 (customer articles, support agent) are future and not approved.

| Part | Where | What it does |
|---|---|---|
| Truth status (KB-0) | `docs/tools/kb/status.py`, `status.json`, `validate_frontmatter.py`, `docs/build/KB-TRUTH-RULES.md` | decides built, in progress or not confirmed per unit and feature; front matter schema |
| Index | `docs/tools/kb/index/` | SQLite FTS5 (BM25) over docs, contract operations, work units and feature status; `build.py`, `search.py` |
| MCP server | `docs/tools/kb/mcp/` | read-only stdio server: `kb_search`, `kb_get`, `kb_status`, `kb_related` |
| Eval | `docs/tools/kb/eval/` | 70 questions, runner, CI gate |
| Demo | `docs/tools/kb/DEMO.md` | 10-minute script with real output |

## Truth rules in one paragraph

Built code beats contract, contract beats feature doc, feature doc beats proposal (`docs/build/KB-TRUTH-RULES.md`). A thing is built only when `status.json` says so (merged claim, MERGED row or merged api PR title) or the merged contract shows it. Otherwise every answer says "I cannot confirm this is built" and names what is known: designed or proposed, with the source file. `not_confirmed` means no evidence was found, not that it is confirmed not built. Unknown ids are reported as not found, never guessed. Every result carries source file, section, line range, status and commit.

## Build or download the index

```
python3 docs/tools/kb/index/build.py --docs-root . --out kb-index.sqlite                                  # about 5 s, docs only
python3 docs/tools/kb/index/build.py --docs-root . --api-root <DRAQEN_API_ROOT> --api-ref origin/main --out kb-index.sqlite   # with the contract
```

Or download the artifact of the `kb-index` workflow (docs only, 14 days; it holds `kb-index.sqlite` and the eval report `kb-eval-report.json`):

```
gh run list --repo manish96170/draqen-docs --workflow kb-index.yml --branch main --limit 1
gh run download <run-id> --repo manish96170/draqen-docs --name kb-index
```

## Register the MCP server

```json
{
  "mcpServers": {
    "draqen-kb": {
      "command": "python3",
      "args": ["<DRAQEN_ROOT>/docs/tools/kb/mcp/server.py", "--db", "<PATH_TO>/kb-index.sqlite"]
    }
  }
}
```

Details, protocol and tool arguments: `docs/tools/kb/mcp/README.md`.

## Run the eval

```
python3 docs/tools/kb/eval/run_eval.py                 # docs-only index built on the fly
python3 docs/tools/kb/eval/run_eval.py --api-root <DRAQEN_API_ROOT> --api-ref origin/main
```

Gates: hit@3 at least 0.80, status correctness at least 0.90, negatives 100 percent. The docs `check` job and the `kb-index` workflow run it. Format, metrics and how to add a question: `docs/tools/kb/eval/README.md`.

## Tests

```
python3 -m unittest discover -s docs/tools/kb/tests
python3 docs/tools/kb/validate_frontmatter.py --check
python3 docs/tools/kb/status.py --check
```

## Limits

- Keyword search (BM25), no embeddings. A question that shares no words with its answer may miss; synonyms are not modelled beyond the small stopword and operation-word handling described in the index README.
- Without the api checkout the index has no contract operations: questions about operations, `x-permissions` or entitlements are answered from feature docs (which can be stale against the contract) and the answer must be checked against `contract/`. Adding the api checkout in CI needs a read token for the api repo (open item).
- Built status exists per unit and feature only; for a doc or an ADR the index reports the owner's declared status limited by evidence, so an accepted ADR shows as `designed` (not built) until its units are built.
- The status snapshot (`status.json`) is only as fresh as its last regeneration (the docs `check` job fails when it is stale). Merged PR titles come from a snapshot, not a live query.
- Sources are public repo content only. Secret-looking chunks are withheld and local paths redacted in the index and in every server output.
- The index file is about 40 MB; it is an artifact, never committed.
