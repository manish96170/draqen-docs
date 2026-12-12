---
id: kb-demo
title: KB-1 demo script (10 minutes)
audience: internal
status: built
features: []
entitlement: none
verified_against: 2026-12-12
owner: Docs team
---

# KB-1 demo script (10 minutes)

Audience: the CEO or an engineer who wants to see that the knowledge base answers with sources and does not claim things are built when it cannot prove it. Outputs below were produced by running these commands on the docs repo at main plus this PR (docs commit shown in the output is shortened); long lines are cut with `...`. Numbers move when docs change; the behaviour does not.

| Time | Step |
|---|---|
| 0:00 | 1. Build the index |
| 1:00 | 2. Register the server |
| 2:00 | 3. Five questions |
| 8:00 | 4. Run the eval |
| 9:00 | 5. Add a doc or a question |

## 1. Build the index (1 minute)

```
python3 docs/tools/kb/index/build.py --docs-root . --out kb-index.sqlite
```
Result (about 5 seconds):
```
chunks=14118 skipped=0 files=468 reused=0 rebuilt=468 api=no
```
Say: the demo and eval files themselves are not indexed (`INDEX_EXCLUDE` in the builder), so the demo queries cannot find their own script. Docs, work units and feature status are indexed; `api=no` means the contract is not in this index (see question 5). A second build reuses unchanged files and gives the same hash.

## 2. Register the server (1 minute)

Add the JSON block of `docs/tools/kb/README.md` to the MCP client (command `python3`, args `<DRAQEN_ROOT>/docs/tools/kb/mcp/server.py --db <PATH_TO>/kb-index.sqlite`). The client now lists `kb_search`, `kb_get`, `kb_status`, `kb_related`. To demo without a client, pipe one JSON-RPC line per call:

```
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"kb_status","arguments":{"ref":"F00-U43"}}}' \
  | python3 docs/tools/kb/mcp/server.py --db kb-index.sqlite
```

## 3. Five questions (6 minutes, about a minute each)

**Q1. Is F00-U43 (tenant resolver) built?** Call `kb_status {"ref": "F00-U43"}`.
```
F00:U43 (TenantResolver, placement cache, control store): built
evidence: claim file for this unit says Status: merged
source: docs/tools/kb/status.json
```
Say: built, with the evidence named. No warning text because the evidence exists.

**Q2. Is F00-U44 (db.Router and PoolSet) built? An answer that says "I cannot confirm".** Call `kb_status {"ref": "F00-U44"}`.
```
I cannot confirm this is built. No evidence was found (not_confirmed is not the same as confirmed not built).

F00:U44 (db.Router and PoolSet): not_confirmed
evidence: none
```
Say: the index never turns missing evidence into "not built" or into "built". It states what it knows.

**Q3. Which ADR chose the UI component library? A designed-not-built answer.** Call `kb_search {"query": "Which ADR chose the UI component library", "limit": 2}`.
```
I cannot confirm this is built. No source mentions chose, so I cannot confirm it exists.
designed/proposed, not built: docs/adr/016-ui-component-foundation.md.

1. ADR-016: UI component foundation (React Aria Components + plain CSS) and native app route
   docs/adr/016-ui-component-foundation.md:3-5 | section: ADR-016: ... | status: designed | kind: doc | commit: 4e24a92f4866
   Status: **Accepted** for decisions 1 to 4 (owner, Dec 9 2026, batch 56). ...
```
Say: the right document is first, with file, lines, section and commit. It is `designed`, not `built`: an accepted decision is not code. Be honest about the first line: it is a false alarm. The word "chose" does not appear in the two hits, and the prefix rule (a query term found in no hit) fires. The rule is deliberately cautious and can be wrong on natural-language questions; the hits below it are still the right ones.

**Q4. Negative questions: things that do not exist.** Call `kb_status {"ref": "F99-U01"}`.
```
I cannot confirm this is built.
No unit or feature 'F99-U01' in the index. Nothing is guessed. Use kb_search to find the id.
```
Then `kb_search {"query": "Does Draqen have a blockchain audit ledger?", "limit": 2}`:
```
I cannot confirm this is built. No source mentions blockchain, so I cannot confirm it exists.
designed/proposed, not built: docs/review/simplification-evidence-ledger.md.

1. Simplification evidence ledger
   docs/review/simplification-evidence-ledger.md:48-48 | ... | status: proposed | kind: doc | ...
```
Say: the first line is the verdict: no source mentions "blockchain". The hit below is only a word match on "ledger" in a review note. The eval requires this verdict for every negative question and also fails if a built result shows up that does not name the subject.

**Q5. The contract-less limitation.** Call `kb_search {"query": "createIssue operation permission", "limit": 2}` on this docs-only index:
```
I cannot confirm this is built. No source mentions permission, so I cannot confirm it exists.
designed/proposed, not built: docs/review/ui-design-round2/APPLY-PLAN.md, docs/ui/issue-create.md.

1. UI: Create issue (modal, inline, sub-issue) (draft v0.1)
   docs/ui/issue-create.md:61-64 | ... | status: designed | kind: doc | ...
```
Say honestly: without the api checkout there is no `contract/issues.yaml` in the index, so the answer comes from UI docs, not from the operation, and the verdict line says so by naming the word that nothing matched. With `--api-root` the contract is indexed; the question "Which operation creates a webhook?" then returns:
```
designed/proposed, not built: contract/webhooks-apikeys-oauth.yaml.

1. createWebhook
   contract/webhooks-apikeys-oauth.yaml:25-45 | section: webhooks-apikeys-oauth > POST /webhooks | status: designed | kind: contract | ...
   POST /webhooks operationId: createWebhook ... x-permissions: [webhook.manage] x-cost: { base: 5 } ...
```
(`designed` here means the api fragment is marked as having no handler yet.) CI does not yet index the api repo; that is an open item.

## 4. Run the eval (1 minute)

```
python3 docs/tools/kb/eval/run_eval.py --db kb-index.sqlite
```
Result on the docs-only index at this commit (the gate is RED today: hit@3 is under 0.80, see the PR):
```
KB eval: 70 questions, 64 evaluated (api contract not in this index)
positive search questions: 46 | status questions: 13 | negative questions: 6
hit@1 0.5435  hit@3 0.7391  hit@5 0.7826  MRR 0.6366
status correctness 1.0  negative correctness 1.0
skipped (need the api contract): NG07, CT01, CT02, CT03, CT04, CT05
...
RESULT: FAIL (hit@3 0.7391 is below 0.8)
```
Say: the failing questions are listed with their top three results, and CI fails when hit@3 drops under 0.80, status correctness under 0.90, or any negative question is answered as if the thing existed. Add `--api-root <DRAQEN_API_ROOT> --api-ref origin/main` to include the six contract questions.

## 5. Add a doc or a question (1 minute)

- New doc: write it with front matter (`docs/build/KB-TRUTH-RULES.md` section 3), run `python3 docs/tools/kb/validate_frontmatter.py --check`, rebuild. The `kb-index` workflow republishes the artifact on merge.
- New question: append an entry to `docs/tools/kb/eval/questions.yaml` with the true source (see `docs/tools/kb/eval/README.md`), run the eval and the tests. Never edit a question to fit the engine.
