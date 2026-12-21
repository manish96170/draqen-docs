# Roadmap, Lane D: planning, docs, KB, customers

Owner: Alan (lane D). Status as of Dec 21 2026. Statuses: done, in progress, not started, blocked. Unit counts and rows are owned by Michael; this file only tracks lane D build status.

## F10 projects and roadmap
| Unit | Status | Notes |
|---|---|---|
| F10-92 base migrations | done | api #165, #171, #206 |
| F10-U-F10-02 contract + schemas | done | api #204 (44 operations; 12 literal choices are provisional, not owner-approved) |
| convertIssueToProject move | done | api #219, #220 (moved to `issues.yaml`) |
| F10-U-19 roadmap shares and renderer | not started | needed before F10-U-30 |
| F10-U-30 per-customer roadmap share filter | blocked | needs F10-U-19 and F14-U-35; carries the `LinkedProjectIDs` path proposal |
| FK `projects.status_id` | blocked | needs `project_statuses` (U-F10-47) |

## F12 documents and collab
| Unit | Status | Notes |
|---|---|---|
| F12-U02 contract | done | api #164 |
| F12-U01 requests migration + collab grants + purge function | done | api #196, #217 |
| F12-U31 lock mode tables | done, acceptance open | api #222; settings rows are lane B; `content_version` bump is service-side (acceptance wording to Michael) |
| later F12 units (U03 documents CRUD, U04, U08, U15, ...) | not started | pick smallest with merged deps |

## F13 knowledge base
| Unit | Status | Notes |
|---|---|---|
| F13-KB-01 redirects, event buffer, redirect view | done | api #210 |
| F13-KB-02 contracts | done | api #157 |
| F13-KB-04 visibility predicate, viewer, slug, errors | done | api #225 |
| F13-KB-05 category service | done | api #233 (B78, B83); customer sync fan-out deferred to lane A or F17 |
| F13-KB-06 article service | done | api #237 (B85 native slugs); handlers not wired |
| F13-slug-truncation | claimed, not started | grapheme-safe truncation, no dependency (Michael Dec 20) |
| F13-published-audience-guard | claimed, not started | DB trigger for RULE-4 |
| `restoreKbArticle` expected_version in `kb.yaml` | not started, no claim | contract follow-up |
| KB-07 review, publish gates, schedule, due job | not started | needs the lock-order and per-reader dbtest hand-offs |
| KB-08 versions, KB-09 scopes, KB-10 and later | not started | |
| `kb_public_record_*` | blocked | needs lane B `auth.kb_record_*` |
| KB handler unit (wire handlers, `Page` to `nodes` and `page_info`, slug patterns, required-key checks) | not started | handlers wait for it |

## F14 customers
| Unit | Status | Notes |
|---|---|---|
| F14-U-03 contract | done | api #161 |
| F14-44 base migrations + FKs | done | api #182, #207; email FK file accepted for lane E |
| F14-U-01 `customer_projects` | done | api #223 |
| F14-U-04 customers store | done | api #239; handlers not wired |
| F14-U-08 notes and projects | claimed, not started | next F14 unit |
| F14-U-35 customer-linked projects | not started | needs F14-U-08 |
| F14-U-05, U-06, U-07, U-10, U-12, U-18 | not started | depend only on F14-U-04 |
| FK `customers.import_job_id` | blocked | needs `import_jobs` (F00-U106) |
| `trg_customer_project_org` | not started | after F10-U-30 |

## Acceptance for a lane D unit (what cost review rounds)
Reader and stripped views as separate structs with the contract's exact serialized keys; 409 and write bodies gated by the same read decision as GET; identical 404 for missing and out-of-scope; no existence oracle through lock timing; cursors hold no sort values and bind the full principal; deterministic race tests (pg_locks filtered to the test's pids and database, no sleeps, deadlines); real-authorizer tests; every test name in the PR body verified with `go test -tags dbtest,eventcat -list`; full `go test -p 2 ./internal/...` after the last edit; merge main in right before merging.
