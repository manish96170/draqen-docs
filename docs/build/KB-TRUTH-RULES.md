---
id: kb-truth-rules
title: Knowledge base truth rules
audience: internal
status: built
features: []
entitlement: none
verified_against: 2026-12-11
owner: Docs team
---

# Knowledge base truth rules (KB-0)

Part of the Knowledge Base programme (`docs/build/CEO-BOARD.md` section h, claim `docs/build/claims/KB-0.md`). These rules decide which source wins when two sources disagree, and what an answer says when it cannot prove that something is built. KB-1 (the search index and MCP tool) implements them.

## 1. Source hierarchy

When sources disagree, the higher one wins:

1. **Built code** (merged in `draqen-api` or `draqen-ui`). Only this proves that a thing exists.
2. **Contract** (the OpenAPI fragments and generated catalogues in `draqen-api`, as merged).
3. **Feature doc** (`docs/features`, `docs/data-model`, `docs/adr`, `docs/ui`).
4. **Proposal** (open owner questions, `docs/research`, `docs/spikes`, anything marked proposal or "recommend").

A lower source never overrides a higher one. If a feature doc says X and the merged contract says Y, the answer is Y, and the conflict is recorded in section 4 so a human can fix the doc or decide the contract is wrong. Nothing in this repo changes the contract by itself: a wrong contract is an owner decision (`docs/build/CEO-BOARD.md` section b).

## 2. Behaviour when built status is unknown

- A thing counts as **built** only when `docs/tools/kb/status.json` says so for its unit (claim merged, row says MERGED, or a merged api PR title names the unit) or when the merged code or contract shows it.
- Otherwise the answer says: **"I cannot confirm this is built."** It then states what is known: designed (a feature doc describes it) or proposed (only a proposal does), with the source file.
- `not_confirmed` in `status.json` means "no evidence found", never "confirmed not built". `undecidable` means the evidence conflicts; the answer says so and does not pick a side.
- A doc `status` front matter value is a claim by its owner and is subject to the hierarchy above. `verified_against` says when the owner last compared the doc with the code.
- Customer-facing text (audience `customer`) never describes a `designed` or `proposed` thing as available.

## 3. Front matter schema

Every doc under `docs/features`, `docs/data-model`, `docs/adr`, `docs/ui` and `docs/build` starts with a YAML block. Machine-readable form: `docs/tools/kb/schema/frontmatter.schema.json`; checker: `docs/tools/kb/validate_frontmatter.py`.

| Field | Type | Rule |
|---|---|---|
| `id` | string | unique across all docs; lowercase letters, digits, `.`, `_`, `-` |
| `title` | string | not empty |
| `audience` | `internal` or `customer` | default `internal`; customer candidates are chosen in phase 2 |
| `status` | `built`, `designed`, `proposed`, `mixed` | `mixed` when the doc covers parts in different states |
| `features` | list of `F00`..`F34` | may be empty for cross-cutting docs |
| `entitlement` | plan key or `none` | the plan or entitlement key that gates the described thing |
| `verified_against` | api commit sha (7 to 40 hex) or `YYYY-MM-DD` | last time the doc was compared with the code |
| `owner` | string | team name, not a person |

**Exempt:** lane files (`docs/build/lanes/`), handoff files (any file name containing `handoff`) and claim files (`docs/build/claims/`). They are working notes, not knowledge.

**Enforcement:** the checker validates every doc that has front matter. Docs without it are only an error inside the directories listed in `docs/tools/kb/enforced-dirs.txt`; each rollout batch PR adds its directory to that file in the same PR that adds the front matter. Run `python3 docs/tools/kb/validate_frontmatter.py --check` to list the docs that still lack it.

## 4. Known conflicts

Source for the first block is the owner-question queue (`docs/build/CEO-BOARD.md` section b, item numbers in brackets). "Docs side" means what this repo's feature docs say; the contract and code side is as reported on the board and is **to-verify** against the current `draqen-api` commit before anyone relies on it. Nothing below is decided.

| Topic | One side | Other side | Until decided, answer with | Verified here |
|---|---|---|---|---|
| Issue types: owner of the four operations, `issue_types_custom` entitlement, archive `DELETE` versus `POST`, `allowed_parent_ids` versus `allowed_parent_type_ids` (b5) | F04 doc | F06 doc and fragments | the merged contract | to-verify |
| Rich text size limit (b6) | `issues.yaml` 200000 characters (contract, per board) | 1 MiB in F04 RULE-37 and the F05 doc | the merged contract (200000), and say the docs disagree | docs side seen (F04 RULE-37: 1 MiB); contract side to-verify |
| Batch maximum for issue batch operations (b7) | 250 ids in chunks of 50 (F04 line 18 and 349, RULE-41) | 500 (F04 cost line: "max 500") | 250 | seen in `docs/features/F04-issues-core.md`; contract to-verify |
| Fragment that owns `batchUpdateIssues` and `undoIssueChange` (b3) | F04 `issues.yaml` | F08 `issue-views.yaml` (bodies differ) | the merged contract | to-verify |
| Duplicate and subscribe operations (b4) | F04 shape (`/duplicate-of`) | F05 shape (`/mark-duplicate`) | the merged contract | to-verify |
| `expected_version` versus `If-Match`, missing value behaviour (b2) | body `expected_version` | `If-Match` header | the merged contract | to-verify |
| Which mutations carry `Idempotency-Key` (b8) | 4 of 24 in the F04 paste | all create and batch mutations (docs conventions) | the merged contract | to-verify |
| Create cost 5 plus 1 per sub-issue row (b9) | F04 doc | contract cannot express it | contract (5 as upper bound) | to-verify |
| `GateFailed` shape and `gates[]` payload (b10) | F06 doc | not yet in contract | "designed, not built" | to-verify |
| F02-48 table count 43 versus 44 with `api_key_teams` (b16) | row text 43 | 44 as built (per board) | 44 | row text seen in the work-units table; built side to-verify |
| `per_object` cost base and null one-key entitlements (b17) | row text | as built | as built | to-verify |
| F05 error codes missing from shared `Problem` (b18) | F05 doc | shared catalogue | the shared catalogue | to-verify |
| F14 `JobRef` lacks `import_job_id`; `documents` entitlement versus RULE-10 (b19) | F14 doc | contract | the merged contract | to-verify |
| Retention values `notification.created` 90d to 60d, `webhook_delivery.succeeded` 30d to 90d; past-`RetainUntil` behaviour (b22) | earlier docs | refreshed catalogue | the refreshed catalogue | to-verify |
| DOMPurify chunk 12.6 kB gzip versus the 8 kB in the F26-U42 row (b20) | row text | built chunk | built chunk (waiver pending) | to-verify |

Not listed because they are design questions with no competing text yet: archived groups in the authz snapshot (b1), delete paths for `auth_realms` and `oauth_apps` (b11), `ON DELETE CASCADE` versus retention (b12), config instance rows (b13), blueprint application foreign keys (b14), contract-first readings of F05-U14, F06-17 and F08-U01 (b15), mock identity provider chunk (b21).

Process for new conflicts: add a row with its source files, mark it **to-verify** until someone compares it with the merged contract or code, and raise it on the board section b. Do not invent a resolution.

## 5. Status derivation

`python3 docs/tools/kb/status.py` writes `docs/tools/kb/status.json` (deterministic, no timestamps). A unit is `built` when its claim file says `merged`, its work-units row text says `**MERGED`, or a merged api PR title contains the unit id (spellings `F00-U28`, `F02-01`, `F13-KB-02`, `F14-U-03`, `F10-92`). Other states: `in_progress` (open claim, no build evidence), `not_confirmed` (no evidence), `undecidable` (conflicting or unreadable evidence, such as an unknown claim status or a PR title that says revert or partial). A claim status of `released` means a stale claim was set free, not that the unit was built (owner answer B58-RELEASED, Dec 11 2026), so a unit whose only evidence is `released` is `not_confirmed`; other evidence (a `merged` claim, a row marked MERGED, a merged PR title) still makes it `built`. Merged PR titles come from the snapshot `docs/tools/kb/merged-prs.json`, which the docs syncs refresh with `status.py --gh --refresh-prs`. CI runs `status.py --check`, which fails only on undecidable units not listed in `docs/tools/kb/undecidable-baseline.txt`.

**Unit badges and the 6-hourly refresh.** `python3 docs/tools/kb/unit_status.py` renders `docs/build/UNIT-STATUS.md` from `status.json` (deterministic, no timestamps; CI fails when it is stale). Badges: `[DONE]` (purple) is built, `[STARTED]` (green) is in progress, `[PARTIAL]` (orange) and `[BLOCKED]` (yellow) are overlays that never change the built, in progress or not confirmed counts or any total. A lane sets them in the unit's claim file with lines `- partial: true` plus `- partial_note: <what is built, what remains>` (only for a unit that is built or in progress) and `- blocked_by: <unit id or reason>` (only for a unit that is in progress or not confirmed). A unit with no claim file yet can be flagged in `docs/tools/kb/unit-flags.json` as `{"<unit id>": {"blocked_by": "..."}}`. `status.py --check` fails on a flag that does not fit the unit's status or names an unknown unit. The workflow `unit-status-refresh` runs every 6 hours (and on demand), refreshes the merged PR snapshot with `status.py --gh --refresh-prs` using only the read-only `GITHUB_TOKEN`, regenerates both files, and opens or updates one PR on the branch `bot/unit-status-refresh`. It makes no model calls. The Review hub reads the same `status.json`.
