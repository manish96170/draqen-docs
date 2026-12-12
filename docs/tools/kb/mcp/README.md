---
id: kb-mcp-readme
title: KB MCP server (read-only stdio server over the KB index)
audience: internal
status: built
features: []
entitlement: none
verified_against: 2026-12-12
owner: Docs team
---

# KB MCP server

KB-1 PR 2 (`docs/build/claims/KB-1.md`, programme in `docs/build/CEO-BOARD.md` section h). A Model Context Protocol server over stdio that answers questions from the KB index (`docs/tools/kb/index/README.md`). Read-only, no network, Python 3 standard library only. Rules for what an answer may claim: `docs/build/KB-TRUTH-RULES.md`.

## Get the index

Build it from a checkout:

```
python3 docs/tools/kb/index/build.py --docs-root . --out kb-index.sqlite
```

Or download the artifact that the `kb-index` workflow (`.github/workflows/kb-index.yml`) publishes on every push to main (kept 14 days, docs only):

```
gh run list --repo manish96170/draqen-docs --workflow kb-index.yml --branch main --limit 1
gh run download <run-id> --repo manish96170/draqen-docs --name kb-index
```

The index must come from a build with this version (it contains the `unit_status`, `feature_status` and `merged_prs` tables); older indexes still answer search, get and related, and `kb_status` says to rebuild.

## Run and register

```
python3 docs/tools/kb/mcp/server.py --db kb-index.sqlite     # or env DRAQEN_KB_INDEX
```

Generic MCP client config (stdio):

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

Protocol: JSON-RPC 2.0, one JSON message per line. `initialize` answers the client's `protocolVersion` when it is `2025-06-18` or `2024-11-05`, else `2025-06-18`. Also `notifications/initialized` (no reply), `ping`, `tools/list`, `tools/call`. Unknown method: error -32601. Malformed JSON: -32700. Request ids may be strings, numbers or null (a null id gets a reply with `"id": null`); boolean, object or array ids get -32600; messages without `id` are notifications and get no reply. Bad `params` or unknown tool: -32602. Tool problems (bad input) come back as a result with `isError: true`. Only protocol messages go to stdout; logs go to stderr. A missing or unreadable index makes the server exit with code 2 and a message on stderr that says how to build or download it.

## Tools

Every result object (search hits, `kb_get` document and chunks, `kb_related` docs, operations and units, `kb_status` answers) carries the same provenance keys: `source_file`, `section_path`, `line_start`, `line_end`, `status` (effective), `declared_status` (always present; `null` when the source declares none, also present when equal to `status`), `commit`, `source_kind`, plus a `truth` note. For `kb_status`, the provenance points at the work-unit row (or the feature status chunk) that holds the status.json data. A not-found answer has no provenance keys. Results are in `structuredContent`; `content[0].text` is the same information as plain text.

| Tool | Arguments | Returns |
|---|---|---|
| `kb_search` | `query` (1 to 300 characters), optional `feature` (F04), `status`, `audience`, `limit` (1 to 20, default 5) | ranked hits with snippet and score |
| `kb_get` | `ref`: doc id, `docs/file.md`, `docs/file.md#Section path`, or chunk id | the document or section, at most 20000 characters, with a truncation notice |
| `kb_status` | `ref`: unit (`F00-U43`, `F00:U43`) or feature (`F04`) | built, in_progress, not_confirmed or undecidable, with evidence and the phrase rules |
| `kb_related` | `feature`, optional `limit` (1 to 30, default 10) | docs, contract operations, units, build status, related features, each list capped |

Example (text of a `kb_status` answer for a unit with no evidence):

```
I cannot confirm this is built. No evidence was found (not_confirmed is not the same as confirmed not built).

F04:F04-U10 (Assignees, labels, components, subscribers services): not_confirmed
evidence: none
source: docs/tools/kb/status.json
```

Example (a `kb_search` hit on a spike, text):

```
designed/proposed, not built: docs/spikes/S12-archive-restore-latency.md.

1. S12: Archive tiering restore latency ...
   docs/spikes/S12-archive-restore-latency.md:6-6 | section: S12: ... > 1. Goal | status: proposed | kind: doc | commit: 38fd9b044c1f
```

## Truth rules

- Effective status `built`: no caveat.
- `designed`, `proposed`, `mixed`, `contract`: the answer starts with `designed/proposed, not built: <source file>`.
- `unconfirmed` (a doc declares built, `status.json` has no evidence) or unknown: `I cannot confirm this is built.` plus what is known (declared status and file).
- `not_confirmed` means no evidence was found, never confirmed not built. `undecidable` means the evidence conflicts and no side is picked. An unknown unit or feature is reported as not found, never guessed.
- Customer-facing use: the server does not decide what a customer may be told; check `audience` in each result.

## Limits and security

- Query at most 300 characters; search limit 20; `kb_get` at most 20000 characters; related lists capped; request lines at most 1,000,000 characters (larger lines are rejected and discarded). Batch requests are not supported.
- Read-only: the SQLite file is opened with `mode=ro` and `PRAGMA query_only=ON`; the server never writes, creates files or opens a network connection.
- User text never reaches FTS5 as syntax (every token is quoted); SQL uses bound parameters only.
- Every output string is re-checked with `hygiene.py`: local absolute paths become `<LOCAL_PATH>` and secret-looking strings are withheld.
- Files: `server.py` (protocol), `tools.py` (the four tools), `kb_truth.py` (phrases and output hygiene). Tests: `docs/tools/kb/tests/test_kb_mcp.py` (`KB_REAL=1` also builds and queries the real repo).
