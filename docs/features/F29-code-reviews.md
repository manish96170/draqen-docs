# F29 Code reviews (Linear Diffs equivalent): Reviews list, in-app diff review, AI guided review

Status: draft (v2 conventions). Phase 3-4, priority P1 (levels A, B) and P2 (level C). Stream 9 (integrations) for the backend, UI stream for pages. Written Nov 18 2026.
Related: `ui/reviews.md` (page spec), `features/F20-integrations-git-slack-teams.md` (git adapters, `git_links`, status mapping, gate `pr_merged`), F05 (issue detail PR panel), F07 (views and filters), F17 (notifications), F18 (rules), F22/S1 (audit, security levels), F02 (permissions), F26 (UI shell and sync engine), `design-system.md` 5.36 (text diff viewer; this feature adds a code diff viewer), `data-model/06` sections 5.2, 6 and **29** (this feature's tables), `data-model/01` (users), `catalogs/addenda/F29-events.md`, `catalogs/addenda/F29-permissions.md`, ADR-004, ADR-008, ADR-012.
Depends on: F20 (integrations vault, `safehttp`, git adapters and webhook edge), F26 (sync store, shell), F02/01 (authz, `user_integration_accounts`), S1/F22 (security-level predicate, audit), F17 (notification dispatch), F05 (issue detail sections), `ai_providers` (06 16.1) for level C only. Blocks: nothing.
Linear sources read Nov 18 2026: `linear.app/docs/diffs.md` and `linear.app/docs/code-and-reviews.md`. Everything Linear does is mapped in section 1.3.

## 1. Summary and scope

### 1.1 Three levels, configurable per team and per project (called an owner decision, binding, in this document; no row of `features/DECISIONS-ANSWERED.md` records it: Not verified, Stage 1 review Dec 4 2026)

Settings key **`reviews.mode`** = `off` | `list` | `full` | `full_ai`. Default **`list`** at workspace scope; overridable at **team** and **project** scope (registry `setting_defs.scopes = {workspace, team, project}`, `lockable = true`, `is_sensitive = true`). Resolution for a PR: project of its primary linked issue, else team of its repo link; first explicit value wins (project, then team, then workspace, then code default `list`); a higher scope may lock lower scopes.

| Mode | Level | What users get | Needs |
|---|---|---|---|
| `off` | none | no Reviews section; the issue PR panel stays the plain F20 `GitLinksPanel` | nothing |
| `list` | A | Reviews list (`/reviews`, tabs Created / To review, grouping, sorting, filters, snooze, badge), richer PR panel on the issue (review state, checks, size, labels, preview links, risk score, stack, requested reviewers), "Open in provider" links, open-by-URL redirect. **No code, no diffs, no comments leave the provider.** | `reviews` plan key; git integration; PR metadata sync with the integration's own credentials (F20) |
| `full` | B | everything in `list` plus the PR page: Overview, Files (diff viewer), inline threads and reactions, approve / request changes / comment, merge, labels edit, commit filter, hide test / generated / reviewed, `.gitattributes` categories, `[*]` line counts | repo opt-in `git_repo_links.code_access_enabled = true`; the viewer's own linked provider account; atoms `review.code.read`, `review.comment`, `review.approve`, `review.merge` |
| `full_ai` | C | everything in `full` plus Guide tab (AI guided review), Draqen-generated risk score and areas, AI "on behalf of" agent attribution, stacked-PR guide ordering | plan key `reviews_ai`, `ai.tokens_per_month` quota, per-repo `ai_allowed` consent, an `ai_providers` row (Bedrock default) |

Per team and per project means for example: Platform team `full_ai`, Support tooling team `list`, a regulated project `off`. A PR that links to issues of several projects uses its **primary issue** (the oldest linked issue, `git_pull_requests.primary_issue_id`); a PR without a linked issue uses the team of its repo link. The effective mode is cached on the PR row (`effective_mode`) and recomputed by job `reviews.recompute_modes` when a setting or a link changes.

### 1.2 In scope (launch)
1. **Provider layer** `ReviewProvider` (Go interface with capability flags) with adapters for **GitHub** (cloud and Enterprise Server), **GitLab** (cloud and self-managed), **Bitbucket Cloud** and **Bitbucket Server / Data Center** (read and write). All provider API mappings are from memory and **unverified**; each mapping row carries a status column and the contract test suite (U05) with recorded fixtures decides.
2. **PR mirror** (`git_pull_requests`, `git_pr_reviewers`, `review_threads_sync` pointers, `review_user_state`, `review_preferences`, `repo_review_settings`, `review_guides`, `review_cache_entries`): metadata only, fed by the F20 webhook edge and by resync jobs.
3. **Reviews list** (level A) with Linear parity: Created and To review tabs (reorderable), grouping and sub-grouping by status, author, repository, team, size, priority, project, GitHub-style labels; sorting; filters (incl. labels); show draft / closed; snooze (period, until new comment, until re-review); team review requests display and badge options; pin group to bottom; extra fields (repository, failed checks, preview links).
4. **PR page** (level B): files changed, unified / split (`Mod+B`), inline threads, replies, emoji reactions, resolve / unresolve, approve / request changes / comment, merge with strategy preference (squash default, rebase, merge commit, choose each time), commit-by-commit filtering, structural highlighting (client side), hide test / generated / reviewed, `.gitattributes` review categories, implementation vs total line counts with `[*]`, labels edit, preview links, risk score with up to 8 areas, "on behalf of" agent attribution, stacked PRs (native and inferred), file "viewed" marks, code themes, per-line permalinks.
5. **AI guided review** (level C): Guide tab with sections (purpose, impact, diffs), per head SHA caching, token budget, privacy controls; Draqen risk score.
6. **Open-by-URL**: host swap `https://<draqen-host>/r/{provider}/{path}` (section 4.2).
7. **Auto-convert draft PRs** (personal setting), **review notifications** (comments and reviews all / exclude bots / none, review requests, team review requests for teams of 10 or fewer members, checks and merge queue), personal settings page, team / project mode settings, repo code-access admin page.
8. **Security model** (section 6.4 and 7): opt-in per repository, user's own token, nothing code-shaped in our database, XSS-safe rendering, size caps, secret-scan warnings, audit of code reads, optional shared-token cache (designed, **off**).

### 1.3 Linear feature map

| Linear | Draqen | Where |
|---|---|---|
| Reviews sidebar section, `G` then `R`, `O` then `R` | sidebar item "Reviews"; `G Shift+R` (plain `G R` is Roadmap, F10), `O R` | 9, `08-keyboard-shortcuts.md` |
| Created / To review tabs, reorder | `review_preferences.tab_order` | 4, 9 |
| group / subgroup / sort / filter, pin group, show draft / closed, extra fields | list display options stored in `review_preferences.list_display` | 7 RULE-11..16 |
| Snooze (period, until new comment, until re-review) | `review_user_state.snooze_*`, job `reviews.snooze_wake` | RULE-17..20 |
| Team review requests setting | `review_preferences.include_team_requests_in_list`, `count_team_requests_in_badge` | RULE-21 |
| PR page: Overview, files, Guide tab | `ui/reviews.md` | 9 |
| Unified / split, `Mod+B` | `CodeDiffView` | 9.4 |
| Inline threads, reactions, approve, request changes, comment, merge | proxy endpoints (4.1), provider writes with the user's own token | 4, 7 |
| Merge strategy preference | `review_preferences.merge_strategy` `squash|rebase|merge|ask` | RULE-29 |
| Commit-by-commit filter | `commit` query on files / diff | RULE-33 |
| Structural highlighting | client worker (tree-sitter), setting `review_preferences.structural_highlight` | 9.4 |
| Hide test / generated / reviewed | display options and `review_user_state.reviewed_paths` | RULE-27 |
| `.gitattributes` categories (`review-implementation`, `review-test`, `review-documentation`, `review-generated`, `review-agent-guidance`, `review-localization`, `review-assets`, `linguist-generated`, `linguist-documentation`) | `attrs` package, `repo_review_settings.attr_rules` | 8.5, RULE-22..26 |
| Implementation vs total counts with `[*]` | `*_impl` and `*_total` columns | RULE-26 |
| GitHub labels edit and filter | `PUT /v1/reviews/{id}/labels`, filter `label` | RULE-30 |
| Preview links on the issue | `git_pull_requests.preview_links`, issue panel | RULE-41 |
| Risk score with areas from a `linear:extension` block | `draqen:extension` block (and optional `linear:extension` compat) | 8.9, RULE-37..40 |
| "On behalf of" agent attribution | plugin `onBehalfOf` | RULE-42 |
| Guides (AI guided review, Basic and up) | `full_ai`, plan key `reviews_ai` (Plus; Linear: Basic) | 8.8, 13 |
| Stacked PRs native and inferred | `stack_*` columns, `stack` package | RULE-35, 36 |
| Open GitHub PR URL in Linear (`linear.review`) | `/r/{provider}/{path}` | 4.2, RULE-44 |
| Auto-convert draft PRs | `review_preferences.auto_convert_drafts` | RULE-31 |
| Code theme (light and dark, font size, line height, colorblind, theme background, diagonal lines) | `review_preferences.code_*` | 9.5 |
| Review notifications | `review_preferences.notif_*`, types `review_request`, `review_activity`, `review_checks` | 5 |
| Not implemented (Linear has them, we defer) | coding sessions and signed commits, "open PRs in Graphite", move issue to started on branch copy (F20 owns branch copy), custom coding tools | out of scope |

### 1.4 Out of scope
Creating PRs from Draqen (F20 deferred), editing files or committing, AI-written code, check-run annotations (Linear does not show them either), draft (pending) provider reviews (not synced, same as Linear), customer or guest access of any kind, rich blame / code browsing outside a PR, on-prem air-gapped model hosting beyond what `ai_providers` already supports.

**Boundary (batch 26, proposal awaiting owner).** Code review, repository code access and AI guided review (`reviews_ai`) are in; a cloud coding agent (Linear Code's agent) is not planned. The AI & agents settings page is specified in `features/F18-rules-engine.md` 9.6.

### 1.5 Launch scope
Level A and B for GitHub and GitLab at launch (U06-U09); Bitbucket Cloud and Server in the same release train but behind capability flags (U10, U11); level C after F-AI features exist (units U28, U29), shipped dark behind `reviews_ai`. Option 2 (shared token cache) is built (U26) and **off**.

## 2. Dependencies

### 2.1 Consumed

| From | Interface | Assumption |
|---|---|---|
| F20 `adapter` | `integrations.Registry`, `Conn` (decrypted, request scoped), `safehttp.Client(conn)`, `vault.Open`, `GitAdapter.Parse`, edge `integrations.process_event` job | F29 registers a **sink**: `integrations/git/events.Sink{ Handle(ctx, ev GitEvent, raw RawMeta) error }` called after F20's link upsert for kinds `pr_*`, `pr_review`, `checks`. Request R1 to F20-U08/U12: sink registry (`events.RegisterSink(name, Sink)`), and `GitEvent` gets `ReviewComment *ReviewCommentMeta` (ids, path, line, author, **no body, no `diff_hunk`**), `Thread *ThreadMeta`, `MergeQueue *QueueMeta`, `Labels []string`, `RequestedReviewers []ReviewerRef`, `HeadSHA`, `BaseSHA` |
| F20 git adapters | webhook event list gains `pull_request_review_comment`, `pull_request_review_thread`, `issue_comment`, `merge_group` (GitHub), `Note Hook`, approvals via MR hook (GitLab), `pullrequest:comment_*`, `pullrequest:approved`, `pullrequest:changes_request_created` (Bitbucket Cloud) | request R2: `integrations.config.events` enum adds `review_comment`, `issue_comment`, `merge_queue`; `git.register_hooks` registers them when any repo link has `review_enabled` |
| 01 identity | `authz.Can(ctx, actor, atom, resource) (bool, error)`; `authz.SQL(ctx, actor, atom) (frag string, args []any, error)`; `identity.MemberByUser`; table `user_integration_accounts` (06 5.2) | atoms of `F29-permissions.md`; member types `internal` only |
| 02/S1 | `security.VisibleLevelIDs(ctx, ws, userID) ([]uuid.UUID, error)` (request R3 to F22: batch of level ids the user may see, 60 s cached); `issues.Visibility`; `issues.Service.Get` for the linked issue chips | PR visibility follows linked issues (RULE-4) |
| 03 settings | `settings.Resolve(ctx, ws, key, Scope{Team, Project}) (Value, error)`; keys of section 29.11 of `data-model/06` | `reviews.mode` resolution order in 1.1 |
| F18 | trigger `git_pr_event` already exists; new filter values `pr_event in (review_requested, label_added, risk_changed)` (request R4) | optional |
| F17 | `notify.Emit(ctx, tx, Notification)` through the outbox events of section 5; new types `review_request`, `review_activity`, `review_checks` registered by 06 section 29.11 | prefs per type; our own `review_preferences.notif_*` act as a **pre-filter** before `notifications.fanout` (RULE-45) |
| F26 | sync-store entity registry (`syncapi.Provider`), route registry, shell sidebar slot, command menu, `KeymapProvider` | entities `review_pr`, `review_preferences`, `review_user_state` are synced; diffs and threads are **not** |
| 06 platform | `jobs.Enqueue`, `outbox.Write(tx, event)`, `idempotency.Claim`, `ratelimit.Take`, `entitlements.Check`, `audit` via outbox events, `ai_providers` + `usage_counters` (`ai_tokens_in/out`) | job kinds of section 29.11 |
| S3/KMS | `s3.PutObject` with SSE-KMS (cache option 2 only) | bucket `dq-<stage>-review-cache`, lifecycle 1 day |
| F05 | `detail.Section` registry: `pull_requests` section for `GET /v1/issues/{ref}?include=pull_requests` | U24 registers it |

### 2.2 Provided (Go, packages under `internal/reviews`)

```go
// provider/provider.go : one adapter per provider family; all calls take the CALLER'S token
package provider

type Kind string // "github","gitlab","bitbucket","bitbucket_server"

type Caps struct { // static per adapter + runtime refinements per repo (Probe)
    InlineThreads, ThreadResolve, SuggestedChanges, Reactions bool
    ApproveReview, RequestChanges, CommentReview             bool // submit kinds
    MergeMethods                                            []MergeMethod // squash, rebase, merge
    MergeQueue, AutoMerge                                    bool
    DraftPR, MarkReady                                       bool
    Labels                                                   bool // Bitbucket: false
    CommitFilter, PerFileDiff, RangeDiff                     bool
    TeamReviewers                                            bool
    NativeStacks                                             bool // GitHub only, preview
    CheckRuns                                                bool
    FilesPageMax                                             int  // hard provider cap on changed files (GitHub 3000)
    PatchPerFileMaxBytes                                     int  // provider truncates patch above this
    TokenKinds                                               []TokenKind // oauth_user, pat, app_user_to_server
}

type Token struct{ Kind TokenKind; Value string; ExpiresAt time.Time } // never logged; String() redacts
type PRRef struct{ Provider Kind; IntegrationID uuid.UUID; Repo RepoRef; Number int64; HeadSHA, BaseSHA string }

type ReviewProvider interface {
    Kind() Kind
    Capabilities() Caps
    // identity and rights (always asked of the provider, never assumed)
    Whoami(ctx context.Context, c Conn, t Token) (Account, error)
    RepoAccess(ctx context.Context, c Conn, t Token, repo RepoRef) (RepoRights, error) // Read, Write, Admin, canMergeHint
    MergePreflight(ctx context.Context, c Conn, t Token, pr PRRef) (MergeInfo, error)
    // reads (content: never persisted by callers)
    GetPR(ctx context.Context, c Conn, t Token, pr PRRef) (PR, error)
    ListFiles(ctx context.Context, c Conn, t Token, pr PRRef, f FileFilter) (FilePage, error)       // path, status, +/- , blob shas; NO patch
    FileDiff(ctx context.Context, c Conn, t Token, pr PRRef, f FileSel) (io.ReadCloser, DiffMeta, error) // unified text stream, size bounded by LimitedReader
    ListCommits(ctx context.Context, c Conn, t Token, pr PRRef) ([]Commit, error)
    ListThreads(ctx context.Context, c Conn, t Token, pr PRRef, q ThreadQuery) (ThreadPage, error)
    ListReviews(ctx context.Context, c Conn, t Token, pr PRRef) ([]Review, error)
    GetBlob(ctx context.Context, c Conn, t Token, repo RepoRef, ref, path string, maxBytes int) ([]byte, error) // .gitattributes only (+ context lines expand)
    ListLabels(ctx context.Context, c Conn, t Token, repo RepoRef, q string) ([]Label, error)
    // writes (author is the token's owner on the provider)
    CreateThread(ctx context.Context, c Conn, t Token, pr PRRef, in NewThread) (Thread, error)
    Reply(ctx context.Context, c Conn, t Token, pr PRRef, threadID string, body string) (Comment, error)
    EditComment(ctx context.Context, c Conn, t Token, pr PRRef, commentID, body string) (Comment, error)
    DeleteComment(ctx context.Context, c Conn, t Token, pr PRRef, commentID string) error
    React(ctx context.Context, c Conn, t Token, pr PRRef, commentID, emoji string, on bool) error
    SetResolved(ctx context.Context, c Conn, t Token, pr PRRef, threadID string, resolved bool) error
    SubmitReview(ctx context.Context, c Conn, t Token, pr PRRef, in SubmitReview) (Review, error) // event approve|request_changes|comment
    Merge(ctx context.Context, c Conn, t Token, pr PRRef, in MergeRequest) (MergeResult, error)    // immediate | queue | auto
    SetLabels(ctx context.Context, c Conn, t Token, pr PRRef, add, remove []string) ([]string, error)
    MarkReady(ctx context.Context, c Conn, t Token, pr PRRef) error
    Stack(ctx context.Context, c Conn, t Token, pr PRRef) (*NativeStack, error) // nil when unsupported or not stacked
}
// Errors (provider/errors.go): ErrUnauthorized (token invalid -> needs_reauth), ErrForbidden, ErrNotFound, ErrRateLimited{RetryAfter},
// ErrTooLarge, ErrUnsupported{Cap string}, ErrConflict{HeadMoved bool}, ErrValidation{Field, Msg}, ErrUpstream (5xx, retryable).

// access/guard.go : the ONLY way a handler obtains a provider token for code reads
type Guard interface {
    // Resolve checks mode, repo opt-in, atoms, user account, provider read rights (<= 5 min cached), then returns a scoped handle.
    Resolve(ctx context.Context, actor authz.Actor, prID uuid.UUID, need Need) (*Session, error)
}
type Need uint8 // NeedList, NeedMeta, NeedCode, NeedComment, NeedApprove, NeedMerge
type Session struct{ PR PullRequest; Conn Conn; Token Token; Provider ReviewProvider; Mode Mode; Source TokenSource /* user | shared */ }

// mode/resolver.go
type Resolver interface {
    Effective(ctx context.Context, ws uuid.UUID, teamID uuid.UUID, projectID *uuid.UUID) (Mode, error)
    ForPR(ctx context.Context, ws, prID uuid.UUID) (Mode, error)
}

// provided to other modules
type PanelReader interface { // F05 issue panel and F07 filter "has PR / PR state"
    PRsForIssue(ctx context.Context, actor authz.Actor, issueID uuid.UUID) ([]PanelPR, error) // metadata only, mode >= list
}
type ListFilterReader interface { // F07 saved views: filter fields pr.review_state, pr.checks, pr.size
    IssueIDsWithPR(ctx context.Context, ws uuid.UUID, f PRFilter) (*bitmap.Set, error)
}
```

REST: section 4. Sync-store entities (section 9.2): `review_pr`, `review_preferences`, `review_user_state`. Realtime channel `review:{pr_id}` (push only while the PR page is open, invalidation only, payload carries no code or comment text).

## 3. Data

All new tables are defined at full DDL level in **`data-model/06-automation-integrations-platform.md` section 29** (appended with this feature). Requests (never redefinitions of others' tables) are additive:

| # | Request | Owner | Reason |
|---|---|---|---|
| Q1 | `git_repo_links.code_access_enabled boolean NOT NULL DEFAULT false` plus `code_access_enabled_by_id uuid`, `code_access_enabled_at timestamptz`, `review_enabled boolean NOT NULL DEFAULT true`, `reviews_synced_at timestamptz` | 06 s6.1 | per-repo admin opt-in (owner decision), repo participates in the mirror |
| Q2 | `git_links.pull_request_id uuid NULL` composite FK to `git_pull_requests(workspace_id,id)` ON DELETE SET NULL, index `(workspace_id, pull_request_id) WHERE pull_request_id IS NOT NULL` | 06 s6.3 | PR panel and mirror join; `git_links` stays the per-issue link |
| Q3 | `user_integration_accounts`: `token_expires_at timestamptz`, `purposes text[] NOT NULL DEFAULT '{identity}'` (`identity`, `code_read`, `review_write`), `last_used_at timestamptz`, `last_refresh_error text` | 06 s5.2 | per-user token for code reads (encrypted in `token_enc` as JSON `{access, refresh, expires_at, scopes}`) |
| Q4 | settings registry rows `reviews.*`, feature keys `reviews`, `reviews_ai`, notification types `review_request`, `review_activity`, `review_checks`, job kinds, retention targets (all in 29.11) | 03 / 06 | registry contributions |
| Q5 | `integrations.config` (git) schema: `reviews: {enabled bool, user_oauth: {client_id, scopes[]}}` (non-secret; client secret stays in `config_enc.client_secret`) | 06 s5.1.1 | per-user OAuth for diff access |
| Q6 | F20 `GitEvent` and `events.Sink` extension (R1, R2 of 2.1) | F20-U08, U12 | webhook sink |
| Q7 | F22: `security.VisibleLevelIDs` (R3) | F22 | list predicate |
| Q8 | design-system 5.37 "Code diff viewer" (section 9.4 is the spec) | design-system.md | not covered by 5.36 |
| Q9 | sync entity registrations in F26 | F26 | `review_pr`, `review_preferences`, `review_user_state` |

Tables owned (06 section 29): `git_pull_requests` (29.2), `git_pr_reviewers` (29.3), `review_threads_sync` (29.4), `review_user_state` (29.5), `review_preferences` (29.6), `repo_review_settings` (29.7), `review_guides` (29.8), `review_cache_entries` (29.9). Tables used, not owned: `integrations` (5.1), `user_integration_accounts` (5.2), `git_repo_links` (6.1), `git_links` (6.3), `issues` (02), `settings` / `setting_defs` (03), `users` (01), `jobs`, `outbox`, `notifications`, `ai_providers` (16.1), `usage_counters`, `audit_log`.

**What is deliberately NOT in the database** (binding): file contents, patches, hunks, `diff_hunk`, blob bytes, comment bodies (review comments live in the provider and are fetched on demand; notification excerpts are the only exception, <= 140 chars, and exclude code fences), tokens in clear. `.gitattributes` is stored only as compiled **rules** (patterns and category names), never as a file. Guides store prose sections and file/line references, never code lines.

**Migration ordering:** 06 base (`0013_git_chat`) exists -> `0030_reviews_core` (tables 29.2-29.9, columns Q1-Q3, indexes) -> `0031_reviews_seed` (settings registry, feature registry, plan matrix rows, notification types, job kinds, retention targets, permission atoms are seeded by the catalogue merge). No backfill at migration; the first sync of a repo is job `reviews.backfill_repo` (open PRs plus PRs closed in the last 30 days).

## 4. API contract

Conventions: `12-api-conventions.md` (problem+json, keyset pagination `first/after`, `Idempotency-Key`, `expected_version` on PATCH of Draqen-owned rows, cost headers). Customers, guests and app users that are not acting for a linked human never reach these endpoints (member-type ceiling `internal`).

### 4.1 Semantics not expressible in OpenAPI

- **Response headers on every code-bearing response** (`files/diff`, `threads`, `commits`, `guide`): `Cache-Control: no-store, private`, `Pragma: no-cache`, `X-Content-Type-Options: nosniff`, `Content-Security-Policy: default-src 'none'`, `Content-Disposition: attachment` for the raw stream variant. The service worker and IndexedDB never store these (UI rule 9.7).
- **Where the data comes from** (`x-source` below): `mirror` = our DB only (works in every mode >= `list`, never calls the provider), `provider` = live proxy call with the caller's own token (needs mode >= `full`, repo `code_access_enabled`, atoms, linked account), `settings` = Draqen-owned rows.
- **Error codes** (problem `code`; all RFC 7807): `unauthenticated` 401, `forbidden` 403 (Draqen atom missing), `not_found` 404 (also for PRs the caller may not see: never 403 for existence probing), `validation_failed` 422, `conflict` 409 (`details.reason`: `head_moved`, `not_mergeable`, `already_merged`, `stale_snooze`), `gate_failed` 422 (merge does **not** run workflow gates; `gate_failed` is returned only by `POST /v1/reviews/{id}/merge` when `auto_close_issue=true` is requested and the linked-issue transition is blocked, in which case the merge itself is **not** performed), `ratelimited` 429, `cost_exceeded` 429, `entitlement_required` 402 (`feature`: `reviews` or `reviews_ai`, or quota `ai.tokens_per_month`), plus review-specific: `review_mode_disabled` 403 (`details.mode`, `details.required`), `code_access_disabled` 403 (repo not opted in), `account_not_linked` 409 (`details.authorize_url`), `account_needs_reauth` 409, `provider_forbidden` 403 (provider says the user's token cannot do it; `details.provider_message` sanitised), `provider_unavailable` 502 (retryable), `provider_rate_limited` 429 (`Retry-After`), `diff_too_large` 413 (`details.limit`, `details.bytes`; the UI offers "Open in provider"), `unsupported_by_provider` 422 (`details.capability`), `merge_blocked` 409 (`details.blockers[]`: `checks_failed`, `changes_requested`, `not_approved`, `conflicts`, `behind`, `draft`, `queue_required`, `provider_rule`), `head_moved` 409 (client sent `expected_head_sha` that no longer matches).
- **Idempotency:** `POST` submit / merge / comment / reaction require `Idempotency-Key`; replays within 24 h return the stored result. `POST submit` additionally dedupes on `(pr_id, user, head_sha, event, body_hash)` for 60 s so double clicks never post two approvals.
- **Concurrency:** write endpoints accept `expected_head_sha`; if the provider head moved the call fails `409 head_moved` (never silently approve a newer commit than the user saw). Draqen-owned rows (`preferences`, `repo settings`) use `expected_version`.
- **No existence leak:** an unknown PR, a PR in another workspace, a restricted PR the caller cannot see and a PR whose repo is not linked all return the same `404 not_found` body.
- **Provider rights are asked, not assumed:** `GET .../merge` calls `MergePreflight` with the caller's token on every request (cache <= 30 s per user and head sha). `POST .../merge` re-checks both `review.merge` and the preflight, then attempts the merge with the caller's token so the provider enforces its own rules; a provider 403/405/409 is translated, never swallowed.
- **Rate-limit cost** (`x-rate-cost`): list 1, detail 1, files 3, per-file diff 2, threads 3, writes 5, merge 10, guide read 1, guide generate 20. Additional per-user provider budget: 3000 provider calls / hour / integration (RULE-48), `429 provider_rate_limited` when exhausted.

### 4.2 Open by URL (outside `/v1`, browser route)

`GET /r/{provider}/{path...}` where `provider in {github, gitlab, bitbucket}`; `{path}` is the same path the provider uses with the host removed, so swapping the host works:

| Provider URL | Draqen URL |
|---|---|
| `https://github.com/acme/api/pull/123` | `https://<draqen-host>/r/github/acme/api/pull/123` |
| `https://gitlab.com/grp/sub/proj/-/merge_requests/9` | `https://<draqen-host>/r/gitlab/grp/sub/proj/-/merge_requests/9` |
| `https://bitbucket.org/acme/api/pull-requests/7` | `https://<draqen-host>/r/bitbucket/acme/api/pull-requests/7` |
| self-hosted `https://git.acme.io/grp/proj/-/merge_requests/9` | `https://<draqen-host>/r/gitlab/git.acme.io/grp/proj/-/merge_requests/9` (first segment containing a dot is a host and must equal the `base_url` host of a connected integration of that workspace; no outbound call is made to it) |

Behaviour: unauthenticated -> sign-in, then continue (state kept as an opaque server-side nonce, never a redirect URL parameter); parse with a strict grammar (`[A-Za-z0-9_.-]` segments, max 8, numeric PR id); resolve `(integration, provider_repo)` among the caller's workspaces; found and visible -> `302` to `/reviews/{pr_id}` (or the PR's issue when mode is `list`: `/reviews/{pr_id}` renders the Overview only); unknown or not visible -> the neutral not-found page (same page for both) with a button "Open in {provider}"; several workspaces match -> workspace chooser. Never redirects to a URL taken from the input.

### 4.3 OpenAPI fragment

```yaml
# contract/reviews.yaml  (OpenAPI 3.1 fragment, F29)
openapi: 3.1.0
info: {title: Draqen code reviews (F29), version: "1.0"}
tags: [{name: reviews}, {name: review-settings}, {name: review-accounts}]
paths:
  /v1/reviews:
    get:
      operationId: listReviews
      tags: [reviews]
      summary: Reviews list (tabs created and to_review), mirror data only
      x-permission: review.read
      x-entitlement: reviews
      x-source: mirror
      x-rate-cost: 1
      parameters:
        - {name: tab, in: query, required: true, schema: {type: string, enum: [created, to_review, participating, all]}, description: "all needs team or repo filter and review.manage for other users' PRs"}
        - {name: state, in: query, schema: {type: array, items: {type: string, enum: [open, merged, closed]}, default: [open]}}
        - {name: include_draft, in: query, schema: {type: boolean, default: true}}
        - {name: include_team_requests, in: query, schema: {type: boolean}, description: "default from preferences"}
        - {name: review_state, in: query, schema: {type: array, items: {type: string, enum: [none, review_requested, approved, changes_requested]}}}
        - {name: checks, in: query, schema: {type: array, items: {type: string, enum: [none, pending, success, failure, neutral]}}}
        - {name: author_id, in: query, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: repo_link_id, in: query, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: team_id, in: query, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: project_id, in: query, schema: {type: array, items: {type: string, format: uuid}}}
        - {name: size, in: query, schema: {type: array, items: {type: string, enum: [xs, s, m, l, xl]}}}
        - {name: priority, in: query, schema: {type: array, items: {type: integer, minimum: 0, maximum: 4}}, description: "priority of the primary linked issue"}
        - {name: label, in: query, schema: {type: array, items: {type: string, maxLength: 100}}, description: "provider labels (any of)"}
        - {name: snoozed, in: query, schema: {type: string, enum: [exclude, only, include], default: exclude}}
        - {name: q, in: query, schema: {type: string, maxLength: 200}, description: "title, number, branch, issue key"}
        - {name: group_by, in: query, schema: {$ref: "#/components/schemas/GroupBy"}}
        - {name: order_by, in: query, schema: {type: string, enum: [updated_at, created_at, size, priority, review_state, merged_at], default: updated_at}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
        - {name: count, in: query, schema: {type: boolean}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ReviewPage"}}}}
        "403": {$ref: "#/components/responses/Problem"}
        "402": {$ref: "#/components/responses/Problem"}
  /v1/reviews/counters:
    get:
      operationId: getReviewCounters
      tags: [reviews]
      summary: Badge numbers (to review, mine needing attention), honouring personal preferences
      x-permission: review.read
      x-entitlement: reviews
      x-source: mirror
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ReviewCounters"}}}}
  /v1/reviews/{pr_id}:
    parameters: [{$ref: "#/components/parameters/PrId"}]
    get:
      operationId: getReview
      tags: [reviews]
      summary: PR detail (metadata, reviewers, checks, risk, stack, linked issues, capabilities of this caller)
      x-permission: review.read
      x-entitlement: reviews
      x-source: mirror
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ReviewDetail"}}}}
        "404": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/resync:
    post:
      operationId: resyncReview
      tags: [reviews]
      summary: Re-pull metadata, reviewers, checks and threads pointers from the provider (rate limited 1 per 30 s per PR)
      x-permission: review.read
      x-entitlement: reviews
      x-rate-cost: 5
      parameters: [{$ref: "#/components/parameters/PrId"}]
      responses:
        "202": {description: queued, content: {application/json: {schema: {type: object, required: [job_id], properties: {job_id: {type: string, format: uuid}}}}}}
        "429": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/files:
    get:
      operationId: listReviewFiles
      tags: [reviews]
      summary: Changed files with categories, counts and the caller's reviewed marks (no patches)
      x-permission: review.code.read
      x-entitlement: reviews
      x-source: provider
      x-rate-cost: 3
      parameters:
        - {$ref: "#/components/parameters/PrId"}
        - {name: commit, in: query, schema: {type: array, items: {type: string, pattern: "^[0-9a-f]{7,64}$"}, maxItems: 100}, description: "filter to these commits (commit by commit)"}
        - {name: base_sha, in: query, schema: {type: string, pattern: "^[0-9a-f]{40,64}$"}, description: "changes since this head (re-review)"}
        - {name: category, in: query, schema: {type: array, items: {$ref: "#/components/schemas/FileCategory"}}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/FilePage"}}}}
        "403": {$ref: "#/components/responses/Problem"}
        "409": {$ref: "#/components/responses/Problem"}
        "413": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/files/diff:
    get:
      operationId: getReviewFileDiff
      tags: [reviews]
      summary: Structured diff of one file (hunks as JSON lines, text only, size capped); streamed
      x-permission: review.code.read
      x-entitlement: reviews
      x-source: provider
      x-rate-cost: 2
      x-audit: review_diff.viewed (first view per user, PR and day)
      parameters:
        - {$ref: "#/components/parameters/PrId"}
        - {name: path, in: query, required: true, schema: {type: string, maxLength: 1024}}
        - {name: commit, in: query, schema: {type: array, items: {type: string, pattern: "^[0-9a-f]{7,64}$"}, maxItems: 100}}
        - {name: base_sha, in: query, schema: {type: string, pattern: "^[0-9a-f]{40,64}$"}}
        - {name: context, in: query, schema: {type: integer, minimum: 0, maximum: 50, default: 3}}
        - {name: expand, in: query, schema: {type: string, pattern: "^[0-9]+-[0-9]+$"}, description: "extra context lines range of the new file (expand collapsed region)"}
        - {name: force_large, in: query, schema: {type: boolean, default: false}, description: "load a file above the soft cap (still below the hard cap)"}
      responses:
        "200": {description: "application/x-ndjson stream of DiffEvent objects", content: {application/x-ndjson: {schema: {$ref: "#/components/schemas/DiffEvent"}}}}
        "413": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/commits:
    get:
      operationId: listReviewCommits
      tags: [reviews]
      summary: Commits of the PR (sha, subject, author, time, +/-); subjects are provider text, escaped by the client
      x-permission: review.code.read
      x-entitlement: reviews
      x-source: provider
      parameters: [{$ref: "#/components/parameters/PrId"}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: "#/components/schemas/ReviewCommit"}}}}}}}
  /v1/reviews/{pr_id}/threads:
    get:
      operationId: listReviewThreads
      tags: [reviews]
      summary: Review threads and PR conversation, live from the provider (bodies are not stored here)
      x-permission: review.code.read
      x-entitlement: reviews
      x-source: provider
      x-rate-cost: 3
      parameters:
        - {$ref: "#/components/parameters/PrId"}
        - {name: path, in: query, schema: {type: string, maxLength: 1024}}
        - {name: resolved, in: query, schema: {type: boolean}}
        - {name: include_outdated, in: query, schema: {type: boolean, default: true}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ThreadPage"}}}}
    post:
      operationId: createReviewThread
      tags: [reviews]
      summary: Start an inline thread (or a PR-level comment when path is omitted)
      x-permission: review.comment
      x-entitlement: reviews
      x-source: provider
      x-rate-cost: 5
      parameters: [{$ref: "#/components/parameters/PrId"}, {$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/NewThread"}}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: "#/components/schemas/Thread"}}}}
        "409": {$ref: "#/components/responses/Problem"}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/threads/{thread_id}/comments:
    post:
      operationId: replyReviewThread
      tags: [reviews]
      x-permission: review.comment
      x-entitlement: reviews
      x-source: provider
      x-rate-cost: 5
      parameters: [{$ref: "#/components/parameters/PrId"}, {$ref: "#/components/parameters/ThreadId"}, {$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [body], properties: {body: {type: string, minLength: 1, maxLength: 60000}}}}}}
      responses:
        "201": {description: created, content: {application/json: {schema: {$ref: "#/components/schemas/Comment"}}}}
  /v1/reviews/{pr_id}/threads/{thread_id}/resolution:
    put:
      operationId: setReviewThreadResolution
      tags: [reviews]
      x-permission: review.comment
      x-entitlement: reviews
      x-source: provider
      parameters: [{$ref: "#/components/parameters/PrId"}, {$ref: "#/components/parameters/ThreadId"}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [resolved], properties: {resolved: {type: boolean}}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/Thread"}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/comments/{comment_id}:
    parameters: [{$ref: "#/components/parameters/PrId"}, {$ref: "#/components/parameters/CommentId"}]
    patch:
      operationId: editReviewComment
      tags: [reviews]
      summary: Edit own comment (provider enforces authorship)
      x-permission: review.comment
      x-entitlement: reviews
      x-source: provider
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [body], properties: {body: {type: string, minLength: 1, maxLength: 60000}}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/Comment"}}}}
    delete:
      operationId: deleteReviewComment
      tags: [reviews]
      x-permission: review.comment
      x-entitlement: reviews
      x-source: provider
      responses:
        "204": {description: deleted}
  /v1/reviews/{pr_id}/comments/{comment_id}/reactions:
    put:
      operationId: setReviewReaction
      tags: [reviews]
      summary: Add or remove the caller's reaction (provider emoji set intersection)
      x-permission: review.comment
      x-entitlement: reviews
      x-source: provider
      parameters: [{$ref: "#/components/parameters/PrId"}, {$ref: "#/components/parameters/CommentId"}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [emoji, on], properties: {emoji: {type: string, enum: ["+1", "-1", laugh, confused, heart, hooray, rocket, eyes]}, on: {type: boolean}}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/Comment"}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/submit:
    post:
      operationId: submitReview
      tags: [reviews]
      summary: Submit a review (approve, request changes or comment) with optional pending inline comments
      x-permission: "review.comment for event=comment; review.approve for approve and request_changes"
      x-entitlement: reviews
      x-source: provider
      x-rate-cost: 5
      parameters: [{$ref: "#/components/parameters/PrId"}, {$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/SubmitReview"}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ReviewResult"}}}}
        "403": {$ref: "#/components/responses/Problem"}
        "409": {$ref: "#/components/responses/Problem"}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/merge:
    get:
      operationId: getMergePreflight
      tags: [reviews]
      summary: What the caller may do now (methods, queue, auto-merge, blockers) as answered by the provider for the caller's token
      x-permission: review.read
      x-entitlement: reviews
      x-source: provider
      parameters: [{$ref: "#/components/parameters/PrId"}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/MergeInfo"}}}}
    post:
      operationId: mergeReview
      tags: [reviews]
      summary: Merge, enqueue in the merge queue, or enable auto-merge; needs review.merge AND provider rights
      x-permission: review.merge
      x-entitlement: reviews
      x-source: provider
      x-rate-cost: 10
      parameters: [{$ref: "#/components/parameters/PrId"}, {$ref: "#/components/parameters/IdempotencyKey"}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/MergeRequest"}}}}
      responses:
        "200": {description: merged or queued, content: {application/json: {schema: {$ref: "#/components/schemas/MergeResult"}}}}
        "202": {description: native stack merge in progress, content: {application/json: {schema: {$ref: "#/components/schemas/MergeResult"}}}}
        "403": {$ref: "#/components/responses/Problem"}
        "409": {$ref: "#/components/responses/Problem"}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/labels:
    put:
      operationId: setReviewLabels
      tags: [reviews]
      summary: Add and remove provider labels (GitHub, GitLab; unsupported on Bitbucket)
      x-permission: review.comment
      x-entitlement: reviews
      x-source: provider
      parameters: [{$ref: "#/components/parameters/PrId"}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, properties: {add: {type: array, maxItems: 20, items: {type: string, maxLength: 100}}, remove: {type: array, maxItems: 20, items: {type: string, maxLength: 100}}}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [labels], properties: {labels: {type: array, items: {type: string}}}}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/review-repos/{repo_link_id}/labels:
    get:
      operationId: listRepoLabels
      tags: [reviews]
      x-permission: review.comment
      x-entitlement: reviews
      x-source: provider
      parameters: [{name: repo_link_id, in: path, required: true, schema: {type: string, format: uuid}}, {name: q, in: query, schema: {type: string, maxLength: 100}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: "#/components/schemas/ProviderLabel"}}}}}}}
  /v1/reviews/{pr_id}/ready:
    post:
      operationId: markReviewReady
      tags: [reviews]
      summary: Convert a draft PR to ready for review (author or write access, provider decides)
      x-permission: review.comment
      x-entitlement: reviews
      x-source: provider
      parameters: [{$ref: "#/components/parameters/PrId"}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ReviewDetail"}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/reviews/{pr_id}/viewed:
    put:
      operationId: setViewedFiles
      tags: [reviews]
      summary: Mark files reviewed or not for the caller at the current head (stored as path -> blob sha prefix)
      x-permission: review.read
      x-entitlement: reviews
      x-source: settings
      parameters: [{$ref: "#/components/parameters/PrId"}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, properties: {mark: {type: array, maxItems: 500, items: {$ref: "#/components/schemas/ViewedFile"}}, unmark: {type: array, maxItems: 500, items: {type: string, maxLength: 1024}}}}}}}
      responses:
        "204": {description: ok}
  /v1/reviews/{pr_id}/snooze:
    put:
      operationId: snoozeReview
      tags: [reviews]
      x-permission: review.read
      x-entitlement: reviews
      x-source: settings
      parameters: [{$ref: "#/components/parameters/PrId"}]
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/Snooze"}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/UserState"}}}}
    delete:
      operationId: unsnoozeReview
      tags: [reviews]
      x-permission: review.read
      x-entitlement: reviews
      x-source: settings
      parameters: [{$ref: "#/components/parameters/PrId"}]
      responses:
        "204": {description: ok}
  /v1/reviews/{pr_id}/seen:
    put:
      operationId: markReviewSeen
      tags: [reviews]
      summary: Record last_seen (head sha, comment time) for unread markers
      x-permission: review.read
      x-entitlement: reviews
      x-source: settings
      parameters: [{$ref: "#/components/parameters/PrId"}]
      requestBody: {content: {application/json: {schema: {type: object, properties: {head_sha: {type: string}, comment_at: {type: string, format: date-time}}}}}}
      responses:
        "204": {description: ok}
  /v1/reviews/{pr_id}/stack:
    get:
      operationId: getReviewStack
      tags: [reviews]
      summary: Stack members in order with per-member review, checks and merge state
      x-permission: review.read
      x-entitlement: reviews
      x-source: mirror
      parameters: [{$ref: "#/components/parameters/PrId"}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/Stack"}}}}
  /v1/reviews/{pr_id}/guide:
    get:
      operationId: getReviewGuide
      tags: [reviews]
      summary: AI guided review for the current head sha (status and sections)
      x-permission: review.code.read
      x-entitlement: reviews_ai
      x-source: settings
      parameters: [{$ref: "#/components/parameters/PrId"}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/Guide"}}}}
        "404": {$ref: "#/components/responses/Problem"}
    post:
      operationId: generateReviewGuide
      tags: [reviews]
      summary: Request (re)generation for the current head sha; one per head sha per 10 minutes
      x-permission: review.comment
      x-entitlement: reviews_ai
      x-rate-cost: 20
      parameters: [{$ref: "#/components/parameters/PrId"}, {$ref: "#/components/parameters/IdempotencyKey"}]
      responses:
        "202": {description: queued, content: {application/json: {schema: {$ref: "#/components/schemas/Guide"}}}}
        "402": {$ref: "#/components/responses/Problem"}
        "403": {$ref: "#/components/responses/Problem"}
  /v1/issues/{issue_id}/pull-requests:
    get:
      operationId: listIssuePullRequests
      tags: [reviews]
      summary: Rich PR panel data for an issue (mirror only, available in mode list and above)
      x-permission: "issue.git_link.read + review.read"
      x-entitlement: reviews
      x-source: mirror
      parameters: [{name: issue_id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: "#/components/schemas/PanelPr"}}}}}}}
  /v1/me/review-preferences:
    get:
      operationId: getReviewPreferences
      tags: [review-accounts]
      x-permission: review.preferences
      x-entitlement: reviews
      x-source: settings
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ReviewPreferences"}}}}
    patch:
      operationId: updateReviewPreferences
      tags: [review-accounts]
      x-permission: review.preferences
      x-entitlement: reviews
      x-source: settings
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/ReviewPreferencesPatch"}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/ReviewPreferences"}}}}
        "409": {$ref: "#/components/responses/Problem"}
  /v1/me/review-accounts:
    get:
      operationId: listReviewAccounts
      tags: [review-accounts]
      summary: Git integrations with review access and the caller's link state
      x-permission: review.preferences
      x-entitlement: reviews
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [nodes], properties: {nodes: {type: array, items: {$ref: "#/components/schemas/ReviewAccount"}}}}}}}
  /v1/me/review-accounts/{integration_id}/authorize:
    post:
      operationId: authorizeReviewAccount
      tags: [review-accounts]
      summary: Start the per-user provider OAuth (or accept a personal access token for self-hosted providers)
      x-permission: review.preferences
      x-entitlement: reviews
      parameters: [{name: integration_id, in: path, required: true, schema: {type: string, format: uuid}}]
      requestBody: {content: {application/json: {schema: {type: object, properties: {method: {type: string, enum: [oauth, pat], default: oauth}, token: {type: string, writeOnly: true, description: "PAT only; validated with Whoami, stored encrypted, never echoed"}, purposes: {type: array, items: {type: string, enum: [code_read, review_write]}, default: [code_read, review_write]}}}}}}
      responses:
        "202": {description: redirect to provider, content: {application/json: {schema: {type: object, required: [authorize_url], properties: {authorize_url: {type: string, format: uri}}}}}}
        "201": {description: PAT accepted, content: {application/json: {schema: {$ref: "#/components/schemas/ReviewAccount"}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/me/review-accounts/{integration_id}:
    delete:
      operationId: unlinkReviewAccount
      tags: [review-accounts]
      x-permission: review.preferences
      x-entitlement: reviews
      parameters: [{name: integration_id, in: path, required: true, schema: {type: string, format: uuid}}]
      responses:
        "204": {description: unlinked, token revoked at the provider best effort and wiped}
  /v1/review-settings/repos:
    get:
      operationId: listRepoReviewSettings
      tags: [review-settings]
      summary: Linked repos with code-access and AI consent state
      x-permission: review.code_access.manage
      x-entitlement: reviews
      parameters:
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {$ref: "#/components/parameters/First"}
        - {$ref: "#/components/parameters/After"}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/RepoSettingsPage"}}}}
  /v1/review-settings/repos/{repo_link_id}:
    parameters: [{name: repo_link_id, in: path, required: true, schema: {type: string, format: uuid}}]
    get:
      operationId: getRepoReviewSettings
      tags: [review-settings]
      x-permission: review.code_access.manage
      x-entitlement: reviews
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/RepoReviewSettings"}}}}
    patch:
      operationId: updateRepoReviewSettings
      tags: [review-settings]
      summary: Category overrides, trusted extension authors, merge-from-Draqen switch, secret scan override; not the opt-in flags
      x-permission: review.manage
      x-entitlement: reviews
      requestBody: {required: true, content: {application/json: {schema: {$ref: "#/components/schemas/RepoReviewSettingsPatch"}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/RepoReviewSettings"}}}}
        "409": {$ref: "#/components/responses/Problem"}
  /v1/review-settings/repos/{repo_link_id}/code-access:
    put:
      operationId: setRepoCodeAccess
      tags: [review-settings]
      summary: Enable or disable code access (diff viewing) for the repository; disabling purges cache and guides
      x-permission: review.code_access.manage
      x-entitlement: reviews
      parameters: [{name: repo_link_id, in: path, required: true, schema: {type: string, format: uuid}}]
      requestBody: {required: true, content: {application/json: {schema: {type: object, required: [enabled, acknowledge], properties: {enabled: {type: boolean}, acknowledge: {type: boolean, description: "must be true when enabling: admin confirms the data-handling notice"}, ai_allowed: {type: boolean, description: "separate consent for sending diffs to the AI provider (level C)"}}}}}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {$ref: "#/components/schemas/RepoReviewSettings"}}}}
        "422": {$ref: "#/components/responses/Problem"}
  /v1/review-settings/effective:
    get:
      operationId: getEffectiveReviewMode
      tags: [review-settings]
      summary: Effective mode for a team or project with its source scope (for the settings UIs)
      x-permission: review.read
      x-entitlement: reviews
      parameters:
        - {name: team_id, in: query, schema: {type: string, format: uuid}}
        - {name: project_id, in: query, schema: {type: string, format: uuid}}
      responses:
        "200": {description: ok, content: {application/json: {schema: {type: object, required: [mode, source], properties: {mode: {$ref: "#/components/schemas/ReviewMode"}, source: {type: string, enum: [project, team, workspace, default]}, locked: {type: boolean}, plan_cap: {$ref: "#/components/schemas/ReviewMode"}}}}}}
  /v1/review-settings/cache/purge:
    post:
      operationId: purgeReviewCache
      tags: [review-settings]
      summary: Delete every shared-cache object and guide of the workspace (option 2 off-switch and incident tool)
      x-permission: review.code_access.manage
      x-entitlement: reviews
      responses:
        "202": {description: queued, content: {application/json: {schema: {type: object, properties: {job_id: {type: string, format: uuid}}}}}}
components:
  parameters:
    PrId: {name: pr_id, in: path, required: true, schema: {type: string, format: uuid}}
    ThreadId: {name: thread_id, in: path, required: true, schema: {type: string, maxLength: 200}, description: "provider thread id, opaque"}
    CommentId: {name: comment_id, in: path, required: true, schema: {type: string, maxLength: 200}}
    IdempotencyKey: {name: Idempotency-Key, in: header, required: true, schema: {type: string, maxLength: 200}}
    First: {name: first, in: query, schema: {type: integer, minimum: 1, maximum: 250, default: 50}}
    After: {name: after, in: query, schema: {type: string}}
  responses:
    Problem: {description: problem+json, content: {application/problem+json: {schema: {$ref: "#/components/schemas/Problem"}}}}
  schemas:
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type: {type: string}
        title: {type: string}
        status: {type: integer}
        code: {type: string, enum: [unauthenticated, forbidden, not_found, validation_failed, conflict, gate_failed, ratelimited, cost_exceeded, entitlement_required, review_mode_disabled, code_access_disabled, account_not_linked, account_needs_reauth, provider_forbidden, provider_unavailable, provider_rate_limited, diff_too_large, unsupported_by_provider, merge_blocked, head_moved, internal]}
        details: {type: object, additionalProperties: true}
    ReviewMode: {type: string, enum: [off, list, full, full_ai]}
    ProviderLabel:
      type: object
      required: [name]
      properties:
        name: {type: string, maxLength: 100}
        color: {type: string, pattern: "^[0-9a-fA-F]{6}$", nullable: true}
        description: {type: string, maxLength: 200, nullable: true}
    GroupBy: {type: string, enum: [none, review_state, author, repo, team, project, size, priority, checks, state]}
    FileCategory: {type: string, enum: [implementation, test, documentation, generated, agent_guidance, localization, assets]}
    PrRef:
      type: object
      required: [provider, repo, number, url]
      properties:
        provider: {type: string, enum: [github, gitlab, bitbucket, bitbucket_server]}
        repo: {type: string, description: "full name, e.g. acme/api"}
        number: {type: integer, format: int64}
        url: {type: string, format: uri, description: "provider URL, never the Draqen URL"}
    UserRef:
      type: object
      properties:
        user_id: {type: string, format: uuid, nullable: true}
        external_login: {type: string}
        display_name: {type: string}
        is_bot: {type: boolean}
        agent: {$ref: "#/components/schemas/AgentAttribution"}
    AgentAttribution:
      type: object
      nullable: true
      required: [agent]
      properties:
        agent: {type: string, maxLength: 60, description: "claude, codex, linear, pi, opencode, draqen, or any other value shown as generic agent"}
        model: {type: string, maxLength: 200}
    SizeCounts:
      type: object
      required: [total_additions, total_deletions, total_files, impl_additions, impl_deletions, impl_files, bucket, status]
      properties:
        total_additions: {type: integer}
        total_deletions: {type: integer}
        total_files: {type: integer}
        impl_additions: {type: integer}
        impl_deletions: {type: integer}
        impl_files: {type: integer}
        differs: {type: boolean, description: "true renders the [*] marker"}
        bucket: {type: string, enum: [xs, s, m, l, xl]}
        status: {type: string, enum: [provider_totals, computed, partial], description: "provider_totals when code access is off: implementation equals total"}
    RiskArea:
      type: object
      required: [name, level]
      properties:
        name: {type: string, maxLength: 60}
        level: {type: integer, minimum: 1, maximum: 4}
        explanation: {type: string, maxLength: 200}
    Risk:
      type: object
      nullable: true
      required: [level]
      properties:
        level: {type: integer, minimum: 1, maximum: 4, description: "1 low, 2 typical, 3 high, 4 very high"}
        explanations: {type: array, maxItems: 8, items: {type: string, maxLength: 200}}
        areas: {type: array, maxItems: 8, items: {$ref: "#/components/schemas/RiskArea"}}
        reporter: {type: string}
        updated_at: {type: string, format: date-time}
        sha: {type: string, nullable: true}
        stale: {type: boolean, description: "score was supplied for an older head sha"}
    PreviewLink:
      type: object
      required: [url]
      properties:
        url: {type: string, format: uri, description: "https only"}
        label: {type: string, maxLength: 80}
        source: {type: string, enum: [check, comment, description]}
    ReviewPr:
      type: object
      required: [id, ref, title, state, draft, author, review_state, checks_state, merge_state, size, labels, last_event_at, effective_mode]
      properties:
        id: {type: string, format: uuid}
        ref: {$ref: "#/components/schemas/PrRef"}
        title: {type: string}
        state: {type: string, enum: [open, merged, closed]}
        draft: {type: boolean}
        author: {$ref: "#/components/schemas/UserRef"}
        head_branch: {type: string}
        base_branch: {type: string}
        head_sha: {type: string}
        review_state: {type: string, enum: [none, review_requested, approved, changes_requested]}
        approvals: {type: object, properties: {count: {type: integer}, required: {type: integer, nullable: true}}}
        checks_state: {type: string, enum: [none, pending, success, failure, neutral]}
        merge_state: {type: string, enum: [unknown, mergeable, blocked, conflicting, behind, queued, merged]}
        size: {$ref: "#/components/schemas/SizeCounts"}
        labels: {type: array, items: {type: string}}
        team_id: {type: string, format: uuid}
        project_id: {type: string, format: uuid, nullable: true}
        repo_link_id: {type: string, format: uuid}
        primary_issue: {type: object, nullable: true, properties: {id: {type: string, format: uuid}, identifier: {type: string}, priority: {type: integer}}}
        linked_issue_count: {type: integer}
        requested_from_me: {type: string, enum: [none, direct, team], description: "how the caller was asked, derived from git_pr_reviewers"}
        risk: {$ref: "#/components/schemas/Risk"}
        preview_links: {type: array, maxItems: 10, items: {$ref: "#/components/schemas/PreviewLink"}}
        stack: {type: object, nullable: true, properties: {id: {type: string, format: uuid}, position: {type: integer}, size: {type: integer}, kind: {type: string, enum: [native, inferred]}}}
        user_state: {$ref: "#/components/schemas/UserState"}
        effective_mode: {$ref: "#/components/schemas/ReviewMode"}
        opened_at: {type: string, format: date-time}
        last_event_at: {type: string, format: date-time}
        version: {type: integer}
    UserState:
      type: object
      properties:
        last_seen_at: {type: string, format: date-time, nullable: true}
        unread: {type: boolean}
        snooze: {$ref: "#/components/schemas/Snooze"}
    Snooze:
      type: object
      nullable: true
      required: [mode]
      properties:
        mode: {type: string, enum: [time, until_comment, until_rereview]}
        until: {type: string, format: date-time, description: "required for mode time; max 90 days ahead"}
    ReviewPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {$ref: "#/components/schemas/ReviewPr"}}
        page_info: {type: object, required: [has_next_page], properties: {has_next_page: {type: boolean}, end_cursor: {type: string, nullable: true}}}
        total_count: {type: integer}
        group_counts: {type: array, items: {type: object, properties: {key: {type: string}, count: {type: integer}}}}
    ReviewCounters:
      type: object
      required: [to_review, created_attention]
      properties:
        to_review: {type: integer}
        created_attention: {type: integer, description: "own PRs with changes requested, failed checks or new comments"}
        snoozed: {type: integer}
    ReviewDetail:
      allOf:
        - {$ref: "#/components/schemas/ReviewPr"}
        - type: object
          properties:
            description_text: {type: string, maxLength: 8192, description: "first 8 KB of the PR description, plain text with markdown; never HTML; not stored (fetched in resync and cached 60 s in memory) - null in mode list"}
            reviewers: {type: array, items: {$ref: "#/components/schemas/Reviewer"}}
            linked_issues: {type: array, items: {type: object, properties: {id: {type: string, format: uuid}, identifier: {type: string}, title: {type: string}}}, description: "only issues the caller can see"}
            checks: {type: array, maxItems: 10, items: {type: object, properties: {name: {type: string}, state: {type: string}, url: {type: string, format: uri}}}}
            capabilities: {$ref: "#/components/schemas/CallerCapabilities"}
    CallerCapabilities:
      type: object
      description: "what this caller may do; computed from atoms, mode, repo opt-in, account link; provider rights are only known after GET merge"
      properties:
        view_code: {type: boolean}
        comment: {type: boolean}
        approve: {type: boolean}
        merge: {type: boolean}
        edit_labels: {type: boolean}
        guide: {type: boolean}
        blocked_reason: {type: string, enum: [mode_list, code_access_off, account_not_linked, account_needs_reauth, no_permission, plan, none]}
    Reviewer:
      type: object
      required: [kind, status]
      properties:
        kind: {type: string, enum: [user, team]}
        user: {$ref: "#/components/schemas/UserRef"}
        team: {type: object, properties: {name: {type: string}, member_count: {type: integer}}}
        status: {type: string, enum: [requested, approved, changes_requested, commented, dismissed]}
        reviewed_at: {type: string, format: date-time, nullable: true}
    FilePage:
      type: object
      required: [nodes, page_info, summary]
      properties:
        nodes: {type: array, items: {$ref: "#/components/schemas/ReviewFile"}}
        page_info: {type: object, properties: {has_next_page: {type: boolean}, end_cursor: {type: string, nullable: true}}}
        summary: {type: object, properties: {total_files: {type: integer}, truncated_by_provider: {type: boolean}, by_category: {type: object, additionalProperties: {type: integer}}, counts: {$ref: "#/components/schemas/SizeCounts"}}}
    ReviewFile:
      type: object
      required: [path, status, additions, deletions, category]
      properties:
        path: {type: string}
        old_path: {type: string, nullable: true}
        status: {type: string, enum: [added, modified, removed, renamed, copied, type_changed]}
        additions: {type: integer}
        deletions: {type: integer}
        category: {$ref: "#/components/schemas/FileCategory"}
        flags: {type: array, items: {type: string, enum: [binary, large, minified, lockfile, generated, submodule, symlink, mode_change, too_large_for_provider, bidi_chars]}}
        language: {type: string, nullable: true}
        blob_sha: {type: string, nullable: true}
        thread_count: {type: integer}
        unresolved_thread_count: {type: integer}
        viewed: {type: boolean}
        changed_since_viewed: {type: boolean}
    DiffEvent:
      description: "one NDJSON line; first line is meta, then hunk and rows; all strings are plain text"
      oneOf:
        - {$ref: "#/components/schemas/DiffMeta"}
        - {$ref: "#/components/schemas/DiffHunk"}
        - {$ref: "#/components/schemas/DiffEnd"}
    DiffMeta:
      type: object
      required: [t, path, head_sha]
      properties:
        t: {type: string, enum: [meta]}
        path: {type: string}
        old_path: {type: string, nullable: true}
        head_sha: {type: string}
        language: {type: string, nullable: true}
        binary: {type: boolean}
        truncated: {type: boolean}
        warnings: {type: array, items: {type: string, enum: [bidi_chars, secret_hint, long_lines_truncated, minified_skipped, generated, lfs_pointer, submodule]}}
    DiffHunk:
      type: object
      required: [t, old_start, old_lines, new_start, new_lines, rows]
      properties:
        t: {type: string, enum: [hunk]}
        header: {type: string, maxLength: 200}
        old_start: {type: integer}
        old_lines: {type: integer}
        new_start: {type: integer}
        new_lines: {type: integer}
        rows:
          type: array
          items:
            type: object
            required: [k, s]
            properties:
              k: {type: string, enum: [ctx, add, del, nonl], description: "nonl = no newline at end of file marker"}
              o: {type: integer, nullable: true, description: "old line number"}
              n: {type: integer, nullable: true, description: "new line number"}
              s: {type: string, maxLength: 4000, description: "line text, tabs preserved, CR stripped, truncated at 4000 chars (flag long_lines_truncated)"}
              sec: {type: boolean, description: "secret_hint on this line; the text is still s (client masks)"}
    DiffEnd:
      type: object
      required: [t]
      properties:
        t: {type: string, enum: [end]}
        lines: {type: integer}
        bytes: {type: integer}
        stopped: {type: string, enum: [none, line_cap, byte_cap], default: none}
    ReviewCommit:
      type: object
      required: [sha, subject]
      properties:
        sha: {type: string}
        subject: {type: string, maxLength: 300}
        author: {$ref: "#/components/schemas/UserRef"}
        committed_at: {type: string, format: date-time}
        additions: {type: integer}
        deletions: {type: integer}
    ThreadPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {$ref: "#/components/schemas/Thread"}}
        page_info: {type: object, properties: {has_next_page: {type: boolean}, end_cursor: {type: string, nullable: true}}}
    Thread:
      type: object
      required: [id, kind, resolved, comments]
      properties:
        id: {type: string}
        kind: {type: string, enum: [inline, file, conversation]}
        path: {type: string, nullable: true}
        side: {type: string, enum: [old, new], nullable: true}
        line: {type: integer, nullable: true}
        start_line: {type: integer, nullable: true}
        outdated: {type: boolean}
        resolved: {type: boolean}
        can_resolve: {type: boolean}
        comments: {type: array, items: {$ref: "#/components/schemas/Comment"}}
    Comment:
      type: object
      required: [id, author, body_markdown, created_at]
      properties:
        id: {type: string}
        author: {$ref: "#/components/schemas/UserRef"}
        body_markdown: {type: string, description: "provider markdown with the extension block removed; rendered by the client sanitiser, never as HTML"}
        suggestion: {type: object, nullable: true, properties: {replacement: {type: string}}}
        reactions: {type: array, items: {type: object, properties: {emoji: {type: string}, count: {type: integer}, mine: {type: boolean}}}}
        created_at: {type: string, format: date-time}
        edited_at: {type: string, format: date-time, nullable: true}
        can_edit: {type: boolean}
        on_behalf_of: {$ref: "#/components/schemas/AgentAttribution"}
        url: {type: string, format: uri}
    NewThread:
      type: object
      required: [body]
      properties:
        body: {type: string, minLength: 1, maxLength: 60000}
        path: {type: string, maxLength: 1024}
        side: {type: string, enum: [old, new]}
        line: {type: integer, minimum: 1}
        start_line: {type: integer, minimum: 1}
        commit_sha: {type: string, description: "head the user was looking at; required for inline"}
        pending: {type: boolean, default: false, description: "true keeps the comment in the client draft until submit (never sent to the provider as a draft review)"}
    SubmitReview:
      type: object
      required: [event, expected_head_sha]
      properties:
        event: {type: string, enum: [approve, request_changes, comment]}
        body: {type: string, maxLength: 60000}
        expected_head_sha: {type: string}
        comments: {type: array, maxItems: 100, items: {$ref: "#/components/schemas/NewThread"}}
    ReviewResult:
      type: object
      required: [review_state]
      properties:
        review_state: {type: string, enum: [none, review_requested, approved, changes_requested]}
        provider_review_id: {type: string}
        url: {type: string, format: uri}
        auto_converted_from_draft: {type: boolean}
    MergeInfo:
      type: object
      required: [can_merge, methods, blockers]
      properties:
        can_merge: {type: boolean}
        methods: {type: array, items: {type: string, enum: [squash, rebase, merge]}}
        preferred_method: {type: string, enum: [squash, rebase, merge, ask]}
        queue: {type: boolean}
        auto_merge_available: {type: boolean}
        blockers: {type: array, items: {type: string, enum: [checks_failed, checks_pending, changes_requested, not_approved, conflicts, behind, draft, queue_required, provider_rule, no_provider_rights, already_merged]}}
        stack_members_affected: {type: integer, description: "native stack: PRs below that merge together"}
        default_commit_title: {type: string, maxLength: 300}
        default_commit_message: {type: string, maxLength: 4000}
        checked_at: {type: string, format: date-time}
    MergeRequest:
      type: object
      required: [method, expected_head_sha]
      properties:
        method: {type: string, enum: [squash, rebase, merge]}
        mode: {type: string, enum: [now, queue, auto], default: now}
        expected_head_sha: {type: string}
        commit_title: {type: string, maxLength: 300}
        commit_message: {type: string, maxLength: 4000}
        delete_branch: {type: boolean, default: false}
        auto_close_issue: {type: boolean, default: false, description: "also move linked issues per F20 status mapping synchronously (gate_failed possible); default false: the webhook-driven mapping does it"}
    MergeResult:
      type: object
      required: [outcome]
      properties:
        outcome: {type: string, enum: [merged, queued, auto_enabled, stack_merging]}
        merge_commit_sha: {type: string, nullable: true}
        stack_progress: {type: object, nullable: true, properties: {total: {type: integer}, merged: {type: integer}}}
    ViewedFile:
      type: object
      required: [path, blob_sha]
      properties:
        path: {type: string, maxLength: 1024}
        blob_sha: {type: string, maxLength: 64}
    PanelPr:
      type: object
      properties:
        id: {type: string, format: uuid}
        ref: {$ref: "#/components/schemas/PrRef"}
        title: {type: string}
        state: {type: string}
        draft: {type: boolean}
        review_state: {type: string}
        checks_state: {type: string}
        merge_state: {type: string}
        size: {$ref: "#/components/schemas/SizeCounts"}
        labels: {type: array, items: {type: string}}
        reviewers: {type: array, items: {$ref: "#/components/schemas/Reviewer"}}
        risk: {$ref: "#/components/schemas/Risk"}
        preview_links: {type: array, items: {$ref: "#/components/schemas/PreviewLink"}}
        stack: {type: object, nullable: true}
        open_in_draqen: {type: boolean, description: "false when mode is off or caller lacks atoms: link goes to the provider"}
    Stack:
      type: object
      required: [kind, members]
      properties:
        kind: {type: string, enum: [native, inferred]}
        current_id: {type: string, format: uuid}
        members: {type: array, items: {type: object, properties: {id: {type: string, format: uuid}, number: {type: integer}, title: {type: string}, state: {type: string}, review_state: {type: string}, checks_state: {type: string}, merge_state: {type: string}, position: {type: integer}}}}
    Guide:
      type: object
      required: [status, head_sha]
      properties:
        status: {type: string, enum: [none, queued, running, ready, failed, stale, disabled]}
        head_sha: {type: string}
        generated_at: {type: string, format: date-time, nullable: true}
        model: {type: string, nullable: true}
        error_code: {type: string, nullable: true, enum: [quota, too_large, provider_error, not_allowed, null]}
        sections:
          type: array
          items:
            type: object
            required: [id, title, summary, files]
            properties:
              id: {type: string}
              title: {type: string, maxLength: 120}
              kind: {type: string, enum: [core, supporting, test, generated, mechanical]}
              summary: {type: string, maxLength: 1200}
              why: {type: string, maxLength: 800}
              files: {type: array, items: {type: object, required: [path], properties: {path: {type: string}, ranges: {type: array, items: {type: object, properties: {side: {type: string, enum: [old, new]}, from: {type: integer}, to: {type: integer}}}}}}}
    ReviewAccount:
      type: object
      required: [integration_id, provider, status]
      properties:
        integration_id: {type: string, format: uuid}
        provider: {type: string, enum: [github, gitlab, bitbucket, bitbucket_server]}
        name: {type: string}
        status: {type: string, enum: [not_linked, active, needs_reauth, revoked]}
        external_handle: {type: string, nullable: true}
        purposes: {type: array, items: {type: string}}
        scopes: {type: array, items: {type: string}}
        pat_allowed: {type: boolean}
    ReviewPreferences:
      type: object
      required: [enabled, merge_strategy, notif_comments, notif_review_requests, notif_team_review_requests, notif_checks, version]
      properties:
        enabled: {type: boolean}
        tab_order: {type: array, items: {type: string, enum: [created, to_review]}}
        list_display: {type: object, additionalProperties: true, maxProperties: 40, description: "grouping, sub-grouping, ordering, filters, show draft or closed, extra fields, pinned groups; schema v1 validated server side, <= 4 KB"}
        include_team_requests_in_list: {type: boolean}
        count_team_requests_in_badge: {type: boolean}
        merge_strategy: {type: string, enum: [squash, rebase, merge, ask]}
        auto_convert_drafts: {type: boolean}
        diff_layout: {type: string, enum: [unified, split]}
        structural_highlight: {type: boolean}
        hide_test: {type: boolean}
        hide_generated: {type: boolean}
        hide_reviewed: {type: boolean}
        code_theme_light: {type: string}
        code_theme_dark: {type: string}
        theme_use_background: {type: boolean}
        show_diagonal_lines: {type: boolean}
        font_size: {type: integer, minimum: 10, maximum: 20}
        line_height: {type: integer, minimum: 100, maximum: 200, description: "percent"}
        notif_comments: {type: string, enum: [all, exclude_bots, none]}
        notif_review_requests: {type: boolean}
        notif_team_review_requests: {type: boolean}
        notif_checks: {type: boolean}
        open_prs_in: {type: string, enum: [draqen, provider]}
        version: {type: integer}
    ReviewPreferencesPatch:
      type: object
      description: "any subset of ReviewPreferences fields plus expected_version"
      required: [expected_version]
      additionalProperties: true
      properties: {expected_version: {type: integer}}
    RepoSettingsPage:
      type: object
      required: [nodes, page_info]
      properties:
        nodes: {type: array, items: {$ref: "#/components/schemas/RepoReviewSettings"}}
        page_info: {type: object, properties: {has_next_page: {type: boolean}, end_cursor: {type: string, nullable: true}}}
    RepoReviewSettings:
      type: object
      required: [repo_link_id, full_name, code_access_enabled, version]
      properties:
        repo_link_id: {type: string, format: uuid}
        full_name: {type: string}
        provider: {type: string}
        team_id: {type: string, format: uuid}
        review_enabled: {type: boolean}
        code_access_enabled: {type: boolean}
        code_access_enabled_by_id: {type: string, format: uuid, nullable: true}
        code_access_enabled_at: {type: string, format: date-time, nullable: true}
        ai_allowed: {type: boolean}
        allow_merge_from_draqen: {type: boolean}
        secret_scan: {type: boolean, nullable: true, description: "null inherits setting reviews.secret_scan_warn"}
        category_overrides: {type: array, maxItems: 100, items: {type: object, required: [glob, category], properties: {glob: {type: string, maxLength: 200}, category: {$ref: "#/components/schemas/FileCategory"}}}}
        trusted_extension_authors: {type: array, maxItems: 50, items: {type: string, maxLength: 100}}
        attr_rules_sha: {type: string, nullable: true}
        attr_rules_fetched_at: {type: string, format: date-time, nullable: true}
        allowed_merge_methods: {type: array, items: {type: string}}
        hook_has_review_events: {type: boolean}
        effective_mode: {$ref: "#/components/schemas/ReviewMode"}
        version: {type: integer}
    RepoReviewSettingsPatch:
      type: object
      required: [expected_version]
      properties:
        expected_version: {type: integer}
        review_enabled: {type: boolean}
        allow_merge_from_draqen: {type: boolean}
        secret_scan: {type: boolean, nullable: true}
        category_overrides: {type: array, items: {type: object}}
        trusted_extension_authors: {type: array, items: {type: string}}
```

## 5. Events, notifications, webhooks, realtime

**Emitted** (all new, defined in `catalogs/addenda/F29-events.md`; all internal visibility, no outgoing webhook resource because PR state already reaches webhooks as `Attachment` kind git through F20): `review_pr.synced`, `review_pr.review_requested`, `review_activity.received`, `review_checks.alerted`, `review.submitted`, `review_comment.created|updated|deleted`, `review_thread.resolution_changed`, `review_pr.merge_requested`, `review_pr.labels_changed`, `review_pr.draft_converted`, `review_pr.risk_updated`, `review_pr.stack_changed`, `review_snooze.set`, `review_snooze.cleared`, `review_prefs.updated`, `review_guide.requested|generated|failed`, `review_code_access.changed`, `review_cache.changed`, `review_mode.changed`, `review_diff.viewed`, `review_access.denied`. Existing events reused: `external_account.linked|unlinked` (provider in `github|gitlab|bitbucket`; per-user review accounts), `job.started` kinds are silent (no new `job.kind` values).

**Consumed:**
| Event | Use |
|---|---|
| `git_pr.opened`, `git_pr.ready_for_review`, `git_pr.review_submitted`, `git_pr.checks_changed`, `git_pr.merged`, `git_pr.closed`, `git_pr.reopened` (F20) | the F20 sink gives richer data than the event; these are consumed as triggers for `reviews.sync_pr` when the sink path is down (replay safety) and for auto-convert (RULE-31) |
| `git_link.created`, `git_link.removed` | set `git_links.pull_request_id`, recompute `primary_issue_id`, `restricted_level_ids`, `effective_mode` |
| `issue.moved`, `issue.updated` (`changed` has `project_id`, `team_id`, `priority`), `issue.deleted`, `issue.security_level_changed` | mode recompute, list `priority` grouping source, visibility; restricted change purges notification excerpts of the PR for non-qualifying users (RULE-55) |
| `git_repo.linked`, `git_repo.unlinked`, `git_repo.hook_status_changed` | start backfill, deactivate mirror rows, switch to poll fallback |
| `setting.updated` (`key` starts with `reviews.`) | mode recompute, shared-cache switch; amendment adds `scope_type=project` (F29 events addendum) |
| `member.removed`, `member.disabled`, `external_account.unlinked` | wipe `user_integration_accounts` review tokens, delete `review_user_state`, `review_preferences` |
| `plan.changed` (F25) | RULE-57 |
| `team.archived` | deactivate repo links (F20) -> mirror rows `deleted_at` |

**Notification types** (registered in 06 section 29.11 `notification_types`; all category `activity`, channels `inbox, email, push` on by default except email off for `review_checks`; `lockable=false`; `customer_visible=false`): `review_request` (a review was requested of you, or of a team of <= 10 you belong to), `review_activity` (comments, mentions, submitted reviews on PRs you author or review), `review_checks` (checks failed on your PR, your PR was removed from the merge queue). The recipient list is computed by F29 (it knows PR authorship and reviewer rows) and written into the event payload `recipients[]`; the personal `review_preferences.notif_*` act as a pre-filter (RULE-45) before F17 applies its own prefs, quiet hours, digest and storm guard.

**Realtime:** channel `review:{pr_id}` (invalidation only; subscribers must pass the visibility guard; payload `{type, pr_id, sync_id, changed[]}` without text), hybrid transport per ADR-012 item 7: push only while the PR page is open, otherwise the list polls through the sync store. Sync entities: `review_pr` (the caller's relevant set), `review_user_state`, `review_preferences`. **Not synced** (never in IndexedDB, never in bootstrap): files, diffs, threads, comments, guides, merge preflight.

## 6. Permissions and visibility

### 6.1 Atoms (new, `catalogs/addenda/F29-permissions.md`; scopes team and project; grants for the 12 roles in that file)

| Operation | Atom | Scope | Audit | Entitlement |
|---|---|---|---|---|
| Reviews list, counters, PR overview, issue PR panel, snooze, seen, viewed marks | `review.read` | workspace, team, project | none | `reviews` |
| Files list, diff, commits, threads read, guide read | `review.code.read` | workspace, team, project | `review_diff.viewed` sampled | `reviews` (`reviews_ai` for guide) |
| New thread, reply, edit/delete own comment, react, resolve, labels, mark ready, request guide | `review.comment` | workspace, team, project | log | `reviews` |
| Submit approve / request changes | `review.approve` | workspace, team, project | log | `reviews` |
| Merge, queue, auto-merge | `review.merge` (+ provider rights, RULE-3) | workspace, team, project | log | `reviews` |
| Resync, repo settings (categories, trusted extension authors, merge-from-Draqen switch), set `reviews.mode` at team or project scope, see the "all" tab | `review.manage` | workspace, team, project | log | `reviews` |
| Enable or disable code access per repo, AI consent, purge cache, enable shared token cache | `review.code_access.manage` | workspace, team | security | `reviews` |
| Own review preferences and provider accounts | `review.preferences` | workspace | none | `reviews` |
| Set `reviews.mode` at workspace scope | `workspace.settings.edit` (existing; `setting_defs.writer = workspace_admin`) | workspace | security (`is_sensitive`) | `reviews` |

Why `review.code.read` is separate from the brief's list: the owner wants Viewers to see the Reviews list but never code. Without a second atom the list/code split would need role-specific conditions. Recorded as D-F29-3 (default used).

### 6.2 Visibility and audience
- **Customers, guests, app users without a human principal:** no endpoint, no sync entity, no realtime channel, no email excerpt. The member-type ceiling is `internal` on every atom; F05's customer projection already strips git data.
- **Team scope:** a PR belongs to `git_repo_links.team_id`; `review.read` at that team (or workspace) is required; private teams (01) follow `team.access`.
- **Issue security levels (S1):** `git_pull_requests.restricted_level_ids` (denormalised from linked issues) must be empty, or every id must be in `security.VisibleLevelIDs(user)`, or the caller is the PR author or a current requested reviewer (they already see the PR in the provider; the linked-issue chips are still filtered). Notification excerpts of such PRs are omitted for recipients failing the predicate. Search/export hide them the same way (`hidden_row_notice` pattern of F22).
- **IP allow-lists:** the authorizer step 5 applies to every endpoint including the diff stream; provider-side allow-lists apply to our egress (RULE-49).
- **Code-read audit:** `review_diff.viewed` per RULE-46; `review_access.denied` for guard refusals (rate-limited).
- **Provider permission is a second key, never replaced by ours:** Draqen atoms say what the role may do; the provider says what the account may do (read, comment, approve, merge). A refusal from the provider is surfaced as `provider_forbidden`.

## 7. Business rules and edge cases (each testable)

**Modes, access, privacy**
- **RULE-1** Mode resolution: project value, else team value, else workspace value, else `list`. A lock at a higher scope wins. Evaluated through `settings.Resolve`; result cached per `config_epoch`. `review_mode.changed` is emitted by the recompute job with `affected_pr_count`.
- **RULE-2** Plan caps: effective mode = `min(resolved, cap)` where order is `off < list < full < full_ai`; cap `off` without entitlement `reviews`, `full` without `reviews_ai`. The settings UI shows the cap and the source (`GET /v1/review-settings/effective`).
- **RULE-3** Code-bearing endpoints run `access.Guard.Resolve(need=NeedCode)` which checks, in this order and returning the first failure: (1) PR visible (else `404`); (2) entitlement (`402`); (3) effective mode >= `full` (`403 review_mode_disabled`); (4) atom `review.code.read` / `.comment` / `.approve` / `.merge` (`403 forbidden`); (5) `repo.code_access_enabled` (`403 code_access_disabled`); (6) caller has an `active` `user_integration_accounts` row for the integration with purpose `code_read` (and `review_write` for writes) (`409 account_not_linked` / `409 account_needs_reauth`); (7) `provider.RepoAccess(read)` with the caller's token, cached <= 5 min per `(user, repo)` (`403 provider_forbidden`); (8) for merge: `MergePreflight` says allowed (`409 merge_blocked`).
- **RULE-4** Visibility predicate of 6.2 is a SQL fragment in every list query and a guard check in every by-id handler; an unknown or invisible id yields the same `404`.
- **RULE-5** Customers, guests, apps: refused with `404` (not `403`).
- **RULE-6** No code at rest. Static test: no column in section 29 stores unbounded text from the provider except `title` (300), `labels`, `branch` names, `checks_summary` (2 KB), `risk` (4 KB), `preview_links`, and guide prose; log scrubber test: a canary string placed in a fixture diff must not appear in logs, traces, error reports, DB dumps, outbox payloads, change_log or S3 (option 1); webhooks bodies are hashed only (`payload_sha256`).
- **RULE-7** Token use: contents (patch, blob, `.gitattributes`, commit diffs, comment bodies) are read only with (a) the caller's own token, or (b) the integration credentials for the three documented exceptions: `.gitattributes` and per-file numstat at sync time (only when `code_access_enabled`), AI auto-generation (`ai_allowed`), shared cache (option 2). Never another user's token.
- **RULE-8** Metadata sync uses integration credentials and F20's webhook edge. For repos with `hook_status != ok`, job `reviews.poll_repo` polls open PRs updated in the last 24 h every 15 min (ETag / `If-Modified-Since` where the provider supports it).
- **RULE-9** Ordering: events are serialised per PR (`jobs.group_key = review_pr:{integration}:{repo}:{number}`); an event older than `last_event_at` is dropped; `merged` is terminal except an explicit reopen with a later timestamp; replay is idempotent (`IK X` = delivery id).
- **RULE-10** Mirror rows exist for every PR of a repo with `review_enabled`, linked to an issue or not. `author_user_id` and reviewer user ids are resolved through `user_integration_accounts.external_handle` / `external_user_id` of **any** linked account for that integration (identity purpose is enough); unresolved logins stay `external_login` only. `primary_issue_id` = oldest `git_links` row for the PR whose issue is not deleted.

**Reviews list**
- **RULE-11** Tabs: `created` = `author_user_id = me`; `to_review` = exists `git_pr_reviewers` row with `reviewer_user_id = me` and `status IN ('requested')` (derived team rows count only when `include_team_requests`), excluding PRs I authored; `participating` = I reviewed or commented (reviewer row any status); `all` needs `review.manage` and a team or repo filter.
- **RULE-12** Defaults: `state=[open]`; `include_draft`: true on `created`, false on `to_review`; closed and merged hidden unless selected; stored per tab in `review_preferences.list_display`.
- **RULE-13** Grouping keys: `review_state`, `author`, `repo`, `team`, `project`, `size`, `priority` (of the primary issue), `checks`, `state`; one sub-group level; group order fixed per key (`review_state`: changes_requested, review_requested, none, approved); user may pin groups to the bottom (stored list of group keys). Grouping, sorting and filtering are evaluated locally by the worker for the synced set (<= 2000 PRs); beyond that the server is asked (`group_by`).
- **RULE-14** Label filter: any-of match, case-insensitive, against `git_pull_requests.labels_lc` (GIN); labels are provider labels, never Draqen labels.
- **RULE-15** Size buckets on implementation lines (`impl_additions + impl_deletions`, or totals when status is `provider_totals`): xs <= 10, s <= 50, m <= 250, l <= 1000, xl > 1000. Constants live in code and in the contract test.
- **RULE-16** Extra list fields: repository, failed checks (names, max 3), preview links (max 2). Badge: `counters.to_review` = open, non-draft, non-snoozed PRs requested of me (team requests only when `count_team_requests_in_badge`); `created_attention` = my open PRs with `changes_requested`, `checks=failure` or an unseen comment.
- **RULE-17** Snooze `time`: `until` in (now, now+90 d]; the sweep `reviews.snooze_wake` (1 min) clears expired rows and emits `review_snooze.cleared reason=expired`. Snoozed PRs are excluded by default (`snoozed=exclude`) and from badges; notifications still arrive.
- **RULE-18** `until_comment` wakes on the first comment, review or mention by someone other than me at or after `snooze_baseline_comment_at` (bots excluded when my `notif_comments` is `exclude_bots`).
- **RULE-19** `until_rereview` wakes when a review is re-requested of me after I had reviewed (`git_pr_reviewers.status` goes from `approved|changes_requested|commented|dismissed` to `requested`). New commits alone do not wake it (D-F29-9).
- **RULE-20** Merge or close clears snoozes; snooze state is per user and PR; a snooze on a PR the user can no longer see is deleted by the next visibility sweep.
- **RULE-21** Team review requests: only provider teams with `member_count <= reviews.team_request_max_members` (default 10) create derived per-user reviewer rows (`via_team`); larger teams create a team row only (shown in Overview, no notification, not in `to_review`). Team membership comes from the provider with integration credentials (GitHub `read:org`, GitLab group members; Bitbucket Cloud has no team reviewers: capability `TeamReviewers=false`), cached 30 min.

**Files, categories, counts**
- **RULE-22** Category of a file: first match in this order: repo `category_overrides` (admin), `.gitattributes` rules, built-in heuristics. Categories: `implementation`, `test`, `documentation`, `generated`, `agent_guidance`, `localization`, `assets`. When attributes give several categories, precedence is `generated`, `agent_guidance`, `test`, `documentation`, `localization`, `assets`, `implementation` (D-F29-5). `review-implementation` explicitly forces `implementation`.
- **RULE-23** Attribute grammar: `pattern attr [attr...]` per line; `attr` = `review-implementation|review-test|review-documentation|review-generated|review-agent-guidance|review-localization|review-assets|linguist-generated|linguist-documentation`; set with `attr` or `attr=true`; unset with `-attr` or `attr=false`; later lines override earlier ones; `linguist-generated` maps to `generated`, `linguist-documentation` to `documentation`; unknown attributes are ignored; `binary` and macros are ignored; glob supports `*`, `**`, `?`, `[...]`, leading `/`, trailing `/`; nested `.gitattributes` files apply to their subtree, up to depth 3 and 20 files per PR. File size cap 256 KB, 5000 lines (rest ignored, flagged).
- **RULE-24** `.gitattributes` is read from the **base** commit (`base_sha`), never from the PR head, so a PR cannot re-label its own files to hide them. Compiled rules are stored (`repo_review_settings.attr_rules`, `attr_rules_sha`), refreshed on push webhooks that touch `.gitattributes` on the target branch and at most every 24 h, read with the integration credentials (RULE-7a).
- **RULE-25** Built-in heuristics (our addition, proposal D-F29-5): generated = lockfiles (`package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `go.sum`, `Cargo.lock`, `poetry.lock`, `Gemfile.lock`), `*.min.js`, `*.min.css`, `*.pb.go`, `*.generated.*`, `dist/**`, `**/__generated__/**`, `*.snap`; test = `**/*_test.*`, `**/*.test.*`, `**/*.spec.*`, `**/__tests__/**`, `test/**`, `tests/**`, `e2e/**`; documentation = `*.md`, `*.mdx`, `*.rst`, `docs/**`; localization = `**/locales/**`, `**/i18n/**`, `*.po`, `*.xlf`; assets = images, fonts, media extensions; agent guidance = `AGENTS.md`, `CLAUDE.md`, `.cursor/**`, `.github/copilot-instructions.md`.
- **RULE-26** Counts: totals come from the provider PR object (`additions`, `deletions`, `changed_files`). Implementation counts are the sum of per-file stats of files categorised `implementation`, computed from `ListFiles` (numstat only, no patches) by job `reviews.recount` on every new head sha (debounce 10 s). `differs = impl != total` renders the `[*]` marker with the totals in its tooltip. Without code access the counts have `status=provider_totals` (implementation = total, no marker). PRs above the provider file cap are `partial` (flag shown).
- **RULE-27** Reviewed marks are per user, stored as `path -> blob_sha[0:12]` for the head they were set on; a mark is **valid** only while the file's current blob sha prefix matches (else `changed_since_viewed=true`); `hide_reviewed` hides valid marks only; cap 3000 marks per PR and user; marks never reach other users or the provider.
- **RULE-28** Diff caps: soft per file 1 MB or 5000 lines (needs `force_large=true`), hard per file 5 MB or 25000 lines (`413 diff_too_large`), per-line display cap 4000 chars (rest cut, flag `long_lines_truncated`), per request 20 MB decoded, PR 3000 files. Minified files (average line > 500 chars with > 5 KB, or any line > 20000) are skipped with flag `minified`; binary files return metadata only; Git LFS pointer files are labelled; submodule changes show the two shas.

**Writes**
- **RULE-29** Merge method: allowed = `MergeInfo.methods` (provider answer) intersected with `repo_review_settings.allowed_merge_methods`; preference `ask` always opens the dialog; otherwise the preferred method is used when allowed, else the first allowed one with a notice; when only the queue is allowed the action reads "Add to merge queue". Linear parity: squash is the default.
- **RULE-30** Labels: only existing provider labels can be added; max 20 add/remove per call; unsupported on Bitbucket (`unsupported_by_provider capability=Labels`); the mirror changes only after the provider confirms (response then webhook); the UI is optimistic with rollback.
- **RULE-31** Auto-convert draft (personal): when a PR whose author has `auto_convert_drafts=true` and a linked `review_write` account is a draft and (a review is requested of anyone, or it becomes approved), job `reviews.auto_ready` calls `MarkReady` with the **author's** token; applies only to the author's own PRs; failure is silent (metric), success emits `review_pr.draft_converted`.
- **RULE-32** Submit: the caller may not approve or request changes on their own PR (`422 validation_failed code self_review`); `request_changes` needs a non-empty body; up to 100 pending inline comments are sent with the review (atomic on GitHub; sequential on others with `details.failed[]` on partial failure and no review state change until all comments succeed); `expected_head_sha` mismatch -> `409 head_moved`; provider draft (pending) reviews are never created or mirrored.
- **RULE-33** Commit filter: `commit[]` may contain one commit or a contiguous range in PR order (else `422 validation_failed code non_contiguous`); inline comments in commit mode attach to the commit sha where the provider supports it (GitHub `commit_id`), otherwise creation is disabled with an explanation; reviews are always PR-level.
- **RULE-34** Every write carries `expected_head_sha`; the server compares with the provider's live head before sending.
- **RULE-35** Stacks: native via `Stack()` (GitHub, preview, unverified API) else inferred: PR B belongs after PR A when B's `base_branch` equals A's `head_branch` in the same repo and A is open; chain <= 20; two PRs with the same head branch make the chain ambiguous and no stack is formed. `stack_kind` records which.
- **RULE-36** Merge in a native stack merges the PRs below as well and leaves those above open; the dialog shows `stack_members_affected`; progress is tracked by job `reviews.stack_merge_watch` for up to 10 min (webhooks or poll) and exposed as `stack_progress`; inferred chains merge only the selected PR and show a warning when its base is not the default branch.

**Extensions, risk, attribution, previews**
- **RULE-37** Extension block grammar: an HTML comment `<!-- draqen:extension {json} -->` (optionally `<!-- linear:extension ... -->` when `reviews.accept_linear_extension`, default true) with `"version":1` and `"plugins":[...]`, found in the PR description, review bodies, review comments and conversation comments; JSON <= 16 KB; invalid JSON or unknown version -> ignored; unknown plugin names ignored; the block is removed from the displayed markdown; extension-only comments are hidden unless `"visible":true`; `onBehalfOf` blocks are visible unless `"visible":false`.
- **RULE-38** Trust: a block counts only if its author is (a) a bot or app account of the integration, (b) listed in `repo_review_settings.trusted_extension_authors`, or (c) the PR author when that author is a bot. Everything else is ignored and counted in metric `reviews_extension_untrusted_total`.
- **RULE-39** `riskScore` validation: `level` integer 1-4 (required); `override` boolean (default false); `sha` optional 40 or 64 hex; `explanations` <= 8 non-empty strings of <= 200 chars; `areas` <= 8 objects with required `name` (single line, <= 60, trimmed) and `level` 1-4 and optional `explanation` <= 200; unknown fields in the entry or in any area, or any invalid area, drop the whole score. Overall level = max(`level`, highest area level) unless `override=true`. Display levels: 1 Low risk, 2 Typical risk, 3 High risk, 4 Very high risk; areas ordered by level descending, ties keep supplied order.
- **RULE-40** Freshness: a score with `sha` applies only to that head (older heads show it as `stale`); a score without `sha` applies across revisions; per reporter the newest valid block wins; the PR shows the newest non-stale score and keeps `risk_reporter` and `risk_updated_at`. The Draqen AI scorer (level C) is a reporter named `draqen`.
- **RULE-41** Preview links: from plugin `previewLinks` (`[{url,label}]`), provider deployment/environment statuses (GitHub deployment statuses `environment_url`, GitLab review-app `external_url`); `https` only, <= 10, host shown, never fetched server side; shown on the PR, the list (max 2) and the issue panel.
- **RULE-42** On behalf of: plugin `onBehalfOf {agent (required, <= 60), model (optional, <= 200)}`; known agents `claude`, `codex`, `linear`, `pi`, `opencode`, `draqen`, any other value shown as a generic agent. When an API key, OAuth app or MCP agent posts through F29 for a user, the service appends the block automatically using the credential's `agent_name` (falls back to the app name); the post itself is made with the user's own token, so the provider shows the user as author.

**Cross-cutting**
- **RULE-43** An app user or API key without a linked human, or acting for a human without a linked provider account, cannot write (`409 account_not_linked`).
- **RULE-44** Open-by-URL grammar of 4.2; self-hosted host must match a connected integration host; max 8 segments; no outbound call; neutral not-found page.
- **RULE-45** Notification pre-filter (per recipient): `review_activity` suppressed when `notif_comments=none`, or when `exclude_bots` and the actor `is_bot`, or when the recipient is the actor; `review_request` needs `notif_review_requests` (and `notif_team_review_requests` for derived team rows, team <= 10); `review_checks` needs `notif_checks`; dedupe `(recipient, pr, kind, head_sha)` 10 min; excerpt <= 140 chars, no code fences, no diff, plain text.
- **RULE-46** Audit: `review_diff.viewed` is written per setting `reviews.audit_diff_views` = `off` | `sampled` (first view per user, PR and day; default) | `all` (every file request counted in `review_diff_views`, not one chained audit row per view, DEC-2; Enterprise); metadata holds pr id, repo, count of files, never paths or content; `review_access.denied` max one per user and PR per minute; `review_code_access.changed` and `review_cache.changed` are `security` level with the before/after.
- **RULE-47** Secret-scan warnings (optional, `reviews.secret_scan_warn` workspace/team, repo override): detectors on **added** lines while streaming: AWS access key id, private key headers, GitHub and Slack token shapes, `sk_live_` style keys, JWTs, and high-entropy values assigned to names matching `password|secret|token|api_key`; flagged rows carry `sec=true` and the file meta `warnings=[secret_hint]`; the UI masks the line until clicked; matches are never logged or stored; detectors are warnings only and never block.
- **RULE-48** Provider budget: `ratelimit.Take("reviews:prov:{integration}:{user}", 1, 3000/h)` per provider call; identical concurrent file diff requests are single-flighted; on exhaustion `429 provider_rate_limited` with `Retry-After`; provider 429/403-rate-limit responses are mapped, never retried in a loop (max 2 retries honouring `Retry-After` <= 10 s).
- **RULE-49** Provider-side IP allow-lists (GitHub organisation allow list) apply to the server's egress addresses for user-token calls; instance config `egress.ips` is shown in the admin page; such failures map to `provider_forbidden` with `details.hint=ip_allowlist`.
- **RULE-50** Disabling code access or lowering the mode takes effect immediately for new requests (guard reads the current value, cache <= 5 s), purges shared cache objects and guides of the repo (job `reviews.purge_repo`), and open PR pages show a banner on the next realtime invalidation.
- **RULE-51** Token lifecycle: refresh once per expiry with single-flight; refresh failure or provider 401 sets `status='needs_reauth'`, sends `system_notice` once per 24 h; `member.removed|disabled` wipes tokens; tokens are encrypted with aad `workspace_id || integration_id || user_id`.
- **RULE-52** The F20 edge strips `diff_hunk`, `patch` and comment bodies from events before the sink; bodies exist only transiently in memory when needed for the extension parser and the 140-char excerpt.
- **RULE-53** Hostile content: all provider text is rendered as text nodes; markdown goes through the shared sanitiser (ADR-007 allow-list, no raw HTML, no remote images, links limited to `https`, `http`, `mailto` with `rel="noopener noreferrer nofollow"`); bidi control and zero-width characters in code and paths are shown as visible markers and raise the `bidi_chars` warning; parse errors mark the file `unparseable` and offer an escaped raw view within the caps; decompressed response size is limited (25 MB).
- **RULE-54** Mirror text caps: title 300, branch 255, labels 100 x 50, truncated with ellipsis; invalid UTF-8 replaced; control characters removed.
- **RULE-55** PRs linked to restricted issues: notification excerpts and list titles are replaced by `PR #n` for recipients failing the predicate (they only see the PR at all as author or requested reviewer, 6.2).
- **RULE-56** Offline: the Reviews list works from the sync store (read only); the PR page, writes and merge need the network; nothing in section 4.3 marked `x-source: provider` is queued offline.
- **RULE-57** Plan downgrade: below `reviews` the effective mode is `off` (mirror rows kept 30 days, then purged by retention target `review_pr_mirror`); below `reviews_ai` guides stay readable read-only until purge, no new generation.
- **RULE-58** Shared-token cache (option 2, **off**): enabled only if instance config `reviews.shared_cache.allowed=true` AND workspace setting `reviews.shared_token_cache=true` AND the repo has `code_access_enabled`; reads with integration credentials; stores **parsed diff JSON** (not raw patches) encrypted (SSE-KMS plus per-workspace data key) in S3 under `ws/{workspace}/{repo_link}/{head_sha}/{path_hash}` (and in memory in on-prem mode), `expires_at <= now + reviews.shared_cache_ttl_s` (default 900 s, max 3600 s) checked on read plus a 1-day S3 lifecycle backstop; authorisation is Draqen-only (atoms + team scope, no provider check) and the enabling dialog says so; drafts and restricted PRs are never cached; `review_cache_entries` keeps key hash, repo, sha, bytes, expiry for sweeps and purge; disabling or `POST /v1/review-settings/cache/purge` deletes everything.
- **RULE-59** Legal and privacy note shown in the enabling dialog and in `docs/integrations/reviews.md`: Draqen processes repository content on behalf of the customer; with option 1 content passes through server memory and is not stored; with option 2 it is stored encrypted for at most the TTL; level C sends code excerpts to the configured AI provider (Bedrock by default, in the workspace's region, no training, no prompt logging); the customer is responsible for the code host's terms and third-party-app policies; every code read is auditable.
- **RULE-60** Tenant isolation: every query is `workspace_id` scoped under RLS; cache keys and S3 prefixes include the workspace; tokens are bound by aad; handlers never trust a path id before the guard resolves it.
- **RULE-61** Concurrency on mirror writes: `UPDATE ... WHERE id=$1 AND last_event_at <= $event_time`; `version` increments; the sink is idempotent.
- **RULE-62** Provider 404 or 410 on a known PR (repo transferred, deleted) -> `sync_error='gone'`, resync backoff 1 h, row kept; force-push: reviewer `approved` resets only when the provider reports dismissal (F20 RULE-14), threads get `outdated=true`.
- **RULE-63** `repo_review_settings.allow_merge_from_draqen=false` hides and rejects merge for that repo (`403 forbidden code merge_disabled_for_repo`).
- **RULE-64** A PR in a repo without code access still appears in the list and Overview; the Files tab shows "Code access is not enabled for this repository" with the admin CTA (for `review.code_access.manage`) or a provider link; this matches Linear's behaviour.

## 8. Backend design

### 8.1 Package layout (`internal/reviews`, one handler per file, <= ~80 lines)

```
internal/reviews/
  api/            types.go (DTOs generated from contract/reviews.yaml), problems.go
  provider/       provider.go caps.go errors.go registry.go token.go            (interfaces, section 2.2)
    github/       client.go pr.go files.go threads.go reviews.go merge.go labels.go graphql.go stack.go caps.go
    gitlab/       client.go mr.go diffs.go discussions.go approvals.go merge.go labels.go caps.go
    bitbucket/    client.go pr.go diff.go comments.go approve.go merge.go caps.go            (Cloud)
    bitbucketserver/ client.go pr.go diff.go comments.go participants.go merge.go caps.go    (Server / Data Center)
    contracttest/ suite.go cases.go                                                          (shared by every adapter)
  mode/           resolver.go cache.go recompute.go
  access/         guard.go accounts.go rights.go errors.go
  tokens/         store.go refresh.go oauth.go pat.go                                       (per-user tokens, section 8.4)
  store/          prs.go reviewers.go threads.go userstate.go prefs.go reposettings.go guides.go cache_entries.go
  sync/           sink.go apply.go backfill.go poll.go resync.go recount.go visibility.go
  diff/           parse.go limits.go stream.go minified.go bidi.go lfs.go
  attrs/          parse.go match.go heuristics.go categorize.go
  counts/         counts.go bucket.go
  ext/            block.go risk.go onbehalf.go previews.go trust.go
  secretscan/     detectors.go scan.go
  list/           query.go filters.go groups.go counters.go
  web/            list.go detail.go files.go filediff.go commits.go threads.go reply.go resolve.go comment.go react.go
                  submit.go merge.go labels.go ready.go viewed.go snooze.go seen.go stack.go guide.go resync.go panel.go
                  prefs.go accounts.go reposettings.go codeaccess.go effective.go cachepurge.go
  openurl/        parse.go resolve.go handler.go
  stack/          infer.go native.go watch.go
  notify/         recipients.go prefilter.go excerpt.go
  audit/          sampler.go
  sharedcache/    cache.go s3.go mem.go purge.go                                            (option 2)
  guide/          job.go prompt.go plan.go budget.go sections.go cache.go provider_bedrock.go risk.go
  jobs/           sync_pr.go backfill_repo.go poll_repo.go recount.go snooze_wake.go auto_ready.go recompute_modes.go
                  stack_merge_watch.go purge_repo.go guide_generate.go sweep_cache.go purge_closed.go token_refresh.go
  testkit/        fakeprovider.go fixtures.go
```

Registered at start: `provider.Register(github.New(), gitlab.New(), bitbucket.New(), bitbucketserver.New())`; `events.RegisterSink("reviews", sync.Sink{})` (F20 R1); `detail.RegisterSection("pull_requests", web.PanelSection{})` (F05); job kinds of 8.7; sync providers (`syncapi.Provider`) for the three entities; setting and feature registry JSON `internal/settings/registry/reviews.json`.

### 8.2 Provider API mapping (from memory; every row **unverified**: confirm against current provider docs and fixtures in U05-U11)

Legend: Status `U` = unverified, `U*` = unverified and known to be fragile or newer API. Auth for user calls = the caller's token; metadata sync uses integration credentials.

**GitHub** (`github.com` and Enterprise Server `/api/v3`; GraphQL `/api/graphql`)

| Capability | Call | Status |
|---|---|---|
| PR object, counts, mergeable | `GET /repos/{o}/{r}/pulls/{n}` (`additions`, `deletions`, `changed_files`, `draft`, `mergeable_state`, `labels`, `requested_reviewers`, `requested_teams`, `head.sha`, `base.sha`) | U |
| Files (no patch needed for list) | `GET /repos/{o}/{r}/pulls/{n}/files?per_page=100&page=` (max 3000 files, `patch` omitted for large files) | U |
| File diff | take `patch` from the files page, or `GET /repos/{o}/{r}/compare/{base}...{head}` / `GET /repos/{o}/{r}/commits/{sha}` for commit filter; fall back to `GET /pulls/{n}` with `Accept: application/vnd.github.diff` (whole PR diff, split per file on our side, capped) when `patch` is missing | U |
| Commits | `GET /repos/{o}/{r}/pulls/{n}/commits` (max 250) | U |
| Threads (resolved, outdated) | GraphQL `pullRequest.reviewThreads(first, after){ id isResolved isOutdated path line startLine diffSide comments{...} }` | U |
| Comments create | `POST /repos/{o}/{r}/pulls/{n}/comments` (`body`, `commit_id`, `path`, `line`, `side`, `start_line`, `start_side`); reply `in_reply_to`; PR-level `POST /issues/{n}/comments` | U |
| Edit, delete | `PATCH|DELETE /repos/{o}/{r}/pulls/comments/{id}` (and `/issues/comments/{id}`) | U |
| Reactions | `POST /repos/{o}/{r}/pulls/comments/{id}/reactions` (`content`: `+1,-1,laugh,confused,heart,hooray,rocket,eyes`) | U |
| Resolve / unresolve | GraphQL `resolveReviewThread`, `unresolveReviewThread` | U |
| Submit review | `POST /repos/{o}/{r}/pulls/{n}/reviews {commit_id, body, event: APPROVE|REQUEST_CHANGES|COMMENT, comments[]}` (atomic with inline comments) | U |
| Reviews list | `GET /repos/{o}/{r}/pulls/{n}/reviews`; requested: `GET .../requested_reviewers` | U |
| Merge | `PUT /repos/{o}/{r}/pulls/{n}/merge {merge_method: merge|squash|rebase, sha, commit_title, commit_message}` | U |
| Merge queue / auto-merge | GraphQL `enqueuePullRequest`, `enablePullRequestAutoMerge`; state `mergeQueueEntry`, `autoMergeRequest` | U* |
| Merge rights / blockers | GraphQL `viewerCanMergeAsAdmin`, `mergeStateStatus`, `reviewDecision`; `GET /repos/{o}/{r}` -> `permissions`, `allow_squash_merge`, `allow_rebase_merge`, `allow_merge_commit`; branch protection `GET /repos/{o}/{r}/branches/{b}/protection` (403 for non-admin) | U |
| Labels | `POST /issues/{n}/labels`, `DELETE /issues/{n}/labels/{name}`; list `GET /repos/{o}/{r}/labels` | U |
| Ready for review | GraphQL `markPullRequestReadyForReview` | U |
| Checks | `GET /repos/{o}/{r}/commits/{sha}/check-runs`, `.../status` (F20 aggregates) | U |
| Blob (`.gitattributes`) | `GET /repos/{o}/{r}/contents/{path}?ref={sha}` (base64, <= 1 MB) | U |
| Deployments (preview links) | `GET /repos/{o}/{r}/deployments?sha=` + `/statuses` (`environment_url`) | U |
| Native stacks | GitHub "stacked PRs" (preview); endpoint not known: `Stack()` returns nil until verified | U* |
| Webhooks | `pull_request`, `pull_request_review`, `pull_request_review_comment`, `pull_request_review_thread`, `issue_comment`, `check_run`, `check_suite`, `status`, `merge_group`, `push`, `deployment_status`, `label` | U |
| User token | OAuth app or GitHub App user-to-server token (expires 8 h, refresh 6 months) with scope `repo` (or fine-grained: contents read, pull requests write); org may need approval; rate limit 5000/h per user | U |

**GitLab** (REST v4 `/api/v4`, GraphQL for a few review actions)

| Capability | Call | Status |
|---|---|---|
| MR object | `GET /projects/{id}/merge_requests/{iid}` (`changes_count`, `draft`, `detailed_merge_status`, `labels`, `reviewers`, `diff_refs {base_sha,start_sha,head_sha}`) | U |
| Files and diffs | `GET /projects/{id}/merge_requests/{iid}/diffs?per_page=` (paginated; per-file `diff`, `new_path`, `old_path`, `new_file`, `renamed_file`, `deleted_file`, `generated_file`, `collapsed`, `too_large`); older `/changes` deprecated; raw: `/raw_diffs` | U |
| Commits | `GET .../merge_requests/{iid}/commits`; per-commit diff `GET /projects/{id}/repository/commits/{sha}/diff` | U |
| Threads | `GET|POST .../merge_requests/{iid}/discussions` (inline needs `position[base_sha, start_sha, head_sha, position_type=text, new_path, old_path, new_line|old_line]`); reply `POST .../discussions/{id}/notes` | U |
| Resolve | `PUT .../discussions/{id} {resolved:true|false}` | U |
| Edit, delete | `PUT|DELETE .../notes/{note_id}` | U |
| Reactions | `POST .../notes/{id}/award_emoji {name}` | U |
| Approve | `POST .../merge_requests/{iid}/approve {sha}`; `POST .../unapprove`; state `GET .../approvals` | U |
| Request changes | review state "requested changes" (GitLab 17.x) via GraphQL `mergeRequestReviewerRereview` / review-state mutation; **capability `RequestChanges=false` until verified**; fallback: unapprove plus a comment | U* |
| Merge | `PUT .../merge_requests/{iid}/merge {squash, should_remove_source_branch, sha, auto_merge}`; merge trains `POST /projects/{id}/merge_trains/merge_requests/{iid}`; methods are project settings (`merge_method`, `squash_option`) | U |
| Rights | `GET /projects/{id}` -> `permissions.project_access.access_level`, `merge_requests_access_level`; MR `user.can_merge`, `detailed_merge_status` | U |
| Labels | `PUT .../merge_requests/{iid} {add_labels, remove_labels}`; list `GET /projects/{id}/labels` | U |
| Draft / ready | `draft` boolean on update (older: title prefix `Draft:`) | U |
| Checks | pipelines `GET .../merge_requests/{iid}/pipelines`; commit statuses | U |
| Blob | `GET /projects/{id}/repository/files/{path}/raw?ref={sha}` | U |
| Webhooks | `Merge Request Hook` (action open/update/approved/unapproved/merge/close/reopen), `Note Hook` (MergeRequest), `Pipeline Hook`, `Push Hook` | U |
| Stacks | no native stacks; inferred only | U |
| User token | OAuth application token (`api` scope; `read_api` for read-only), 2 h expiry with refresh; PAT allowed for self-managed | U |

**Bitbucket Cloud** (`/2.0`)

| Capability | Call | Status |
|---|---|---|
| PR object | `GET /repositories/{ws}/{repo}/pullrequests/{id}` (`state`, `draft` (newer), `reviewers`, `participants`, `source.commit.hash`, `destination.commit.hash`) | U |
| Files | `GET .../pullrequests/{id}/diffstat` (per-file `lines_added`, `lines_removed`, `status`) | U |
| Diff | `GET .../pullrequests/{id}/diff` (one unified text; split per file on our side; `GET .../diff/{spec}?path=` for one path) | U |
| Commits | `GET .../pullrequests/{id}/commits`, `GET .../diff/{sha}` | U |
| Comments | `GET|POST .../pullrequests/{id}/comments` with `inline {path, to, from}`, `parent {id}` for replies; `PUT|DELETE .../comments/{cid}` | U |
| Resolve | `POST|DELETE .../comments/{cid}/resolve` (2023+) | U* |
| Reactions | none: `Reactions=false` | U |
| Approve | `POST|DELETE .../pullrequests/{id}/approve` | U |
| Request changes | `POST|DELETE .../pullrequests/{id}/request-changes` | U* |
| Merge | `POST .../pullrequests/{id}/merge {type, merge_strategy: merge_commit|squash|fast_forward, close_source_branch, message}`; async via `Location` task | U |
| Rights | `GET /repositories/{ws}/{repo}` + `GET /user/permissions/repositories?q=`; merge check from merge response / `GET .../pullrequests/{id}` `merge_commit`; branch restrictions | U* |
| Labels | none: `Labels=false` | U |
| Checks | `GET .../commit/{sha}/statuses` | U |
| Blob | `GET .../src/{sha}/{path}` | U |
| Webhooks | `pullrequest:created|updated|approved|unapproved|changes_request_created|fulfilled|rejected`, `pullrequest:comment_created|updated|deleted`, `repo:commit_status_updated` | U |
| User token | OAuth 2 consumer (scopes `pullrequest`, `pullrequest:write`, `repository`), 2 h access token with refresh; app password for PAT | U |

**Bitbucket Server / Data Center** (`/rest/api/1.0/projects/{k}/repos/{r}`)

| Capability | Call | Status |
|---|---|---|
| PR | `GET /pull-requests/{id}` (`reviewers`, `participants`, `fromRef.latestCommit`, `toRef`, `properties.mergeResult`) | U |
| Files, diff | `GET /pull-requests/{id}/changes` (paged), `GET /pull-requests/{id}/diff/{path}` (JSON hunks/segments; mapped to our rows) | U |
| Commits | `GET /pull-requests/{id}/commits` | U |
| Comments | `GET /pull-requests/{id}/activities`, `POST /pull-requests/{id}/comments` (`anchor {path, line, lineType, fileType, fromHash, toHash}`), reply `parent {id}`; edit and delete need `version` | U |
| Resolve | comment `state` OPEN/RESOLVED (`PUT .../comments/{id}` with `threadResolved`) in newer versions | U* |
| Approve / needs work | `PUT /pull-requests/{id}/participants/{slug} {status: APPROVED|NEEDS_WORK|UNAPPROVED}` | U |
| Merge | `GET /pull-requests/{id}/merge` (canMerge, vetoes) then `POST /pull-requests/{id}/merge?version=` (strategy via `strategyId`) | U |
| Labels, reactions | none | U |
| Checks | build status API `/rest/build-status/1.0/commits/{sha}` (F20 polls) | U |
| Webhooks | `pr:opened|modified|reviewer:approved|reviewer:needs_work|merged|declined|comment:added|comment:edited|comment:deleted`, `repo:refs_changed` | U |
| User token | HTTP access token (PAT) per user; OAuth 2 application links on newer versions | U |

Capability flags per adapter are declared next to these rows (`caps.go`) and asserted by the contract suite: an unsupported capability returns `ErrUnsupported{Cap}` and the API maps it to `422 unsupported_by_provider`; the UI hides the control when `Capabilities()` says no (the PR detail returns `capabilities` of the **caller**, 4.3).

### 8.3 Sync pipeline (metadata)

```
F20 edge (verify, dedupe, strip) -> integrations.process_event -> F20 link upsert -> events.Sink "reviews"
sync.Sink.Handle(ev):
  if repo_link == nil || !repo_link.review_enabled { return }
  key := (integration_id, provider_repo_id, ev.PR.Number)
  jobs.Enqueue("reviews.sync_pr", {key, ev_kind, ev_time, head_sha}, group=review_pr:..., dedupe=ev.DeliveryID)
reviews.sync_pr(job):                      // one tx per event
  pr := store.GetOrCreate(key)             // INSERT ... ON CONFLICT (integration_id, provider_repo_id, number) DO UPDATE ... WHERE last_event_at <= $t
  fresh := provider.GetPR(integrationToken, ref)      // authoritative refresh, integration credentials
  apply(fresh): title, state, draft, branches, shas, labels, review_state (RULE F20-14), checks_state/summary (F20 RULE-13), requested reviewers
  reviewers := resolveReviewers(fresh.requested_users, fresh.requested_teams, fresh.reviews)   // team <= 10 -> derived user rows
  links := git_links of this PR -> primary_issue_id, team_id, project_id, restricted_level_ids
  mode := mode.Resolver.Effective(...)     -> effective_mode
  ext := ext.ParseAll(description, reviewBodies, issueComments) -> risk, previews, agent    // bodies transient
  stack := stack.Infer(repo, pr)           // RULE-35, native when Caps.NativeStacks and mode >= full
  if headChanged || filesDirty: jobs.Enqueue("reviews.recount", {pr}, delay=10s)
  diff := compare(old row, new row) -> changed[]
  outbox: review_pr.synced{changed}, review_pr.review_requested (new requests), review_activity.received (comment/review events), review_checks.alerted, review_pr.risk_updated, review_pr.stack_changed
  change_log: entity review_pr (sync-store), channel review:{id}
reviews.backfill_repo(repo_link): list open PRs + closed in 30 d via integration credentials, sync_pr each, throttled 5 rps.
reviews.poll_repo: RULE-8.   reviews.resync: user triggered, 1 per 30 s per PR.
reviews.recount(pr): if repo.code_access_enabled: files := provider.ListFiles(integration creds, numstat only); rules := attrs.Rules(repo, base_sha); counts.Compute(files, rules) -> *_impl, *_total, bucket; else provider totals.
```

Hot queries and the indexes of 06 section 29.2 / 29.3 they rely on:

```sql
-- Created tab (ix_gpr_author_state)
SELECT p.* FROM git_pull_requests p
WHERE p.workspace_id = $ws AND p.author_user_id = $me AND p.deleted_at IS NULL
  AND p.state = ANY($states) AND ($draft OR NOT p.draft)
  AND p.effective_mode <> 'off'
  -- no restricted-level predicate: the caller is the author (6.2 exemption)
  AND (p.last_event_at, p.id) < ($cursor_t, $cursor_id)
ORDER BY p.last_event_at DESC, p.id DESC LIMIT $first + 1;

-- To review tab (ix_gpr_rev_user + pk join)
SELECT p.* FROM git_pr_reviewers r
JOIN git_pull_requests p ON p.workspace_id = r.workspace_id AND p.id = r.pr_id
WHERE r.workspace_id = $ws AND r.reviewer_user_id = $me AND r.status = 'requested'
  AND ($with_team OR r.via_team IS NULL)
  AND p.state = 'open' AND p.deleted_at IS NULL AND p.author_user_id IS DISTINCT FROM $me
  AND p.effective_mode <> 'off'
  AND (cardinality(p.restricted_level_ids) = 0 OR p.restricted_level_ids <@ $visible_levels OR r.reviewer_user_id = $me)
  AND NOT EXISTS (SELECT 1 FROM review_user_state s WHERE s.workspace_id = $ws AND s.user_id = $me AND s.pr_id = p.id AND s.snooze_until > now())
ORDER BY p.last_event_at DESC LIMIT $first + 1;

-- Label filter (ix_gpr_labels GIN on labels_lc)
... AND p.labels_lc && $labels_lc

-- Team scoping for review.manage 'all' tab (ix_gpr_team_state)
... WHERE p.workspace_id = $ws AND p.team_id = ANY($teams) AND p.state = 'open' ORDER BY p.last_event_at DESC
```
Team and project scoping of `review.read` is applied by `authz.SQL(ctx, actor, "review.read")` joined on `p.team_id` / `p.project_id`. The sync-store bootstrap set is the union of the two tab queries limited to open PRs plus closed in the last 30 days, <= 1000 rows per user.

### 8.4 Per-user provider tokens (`tokens`, `access`)

1. `POST /v1/me/review-accounts/{integration}/authorize` (OAuth): builds the provider authorize URL with PKCE, state bound to `(workspace, user, integration)` single-use (F20 `oauthstate`), scopes from the adapter descriptor (`code_read` -> read scopes, `review_write` -> write scopes); the callback `GET /v1/me/review-accounts/callback` exchanges the code, calls `Whoami`, stores `user_integration_accounts` (`token_enc` = AES-256-GCM envelope JSON `{access, refresh, expires_at, scopes}`, aad `workspace_id||integration_id||user_id`, `purposes`, `token_expires_at`), then emits `external_account.linked`. PAT path (self-hosted providers, `pat_allowed` from the integration config) validates with `Whoami` and stores the same way.
2. `Guard.Resolve` decrypts only inside the request; the token lives in a `provider.Token` whose `String()`/`MarshalJSON` redact; it is never put in context values that are logged, never sent to workers (workers re-read by user id), never returned.
3. Refresh: `tokens.Refresh(ctx, acct)` single-flight per account; on `invalid_grant` -> `needs_reauth`.
4. Provider read rights cache: `(user, repo)` -> `RepoRights` in memory 5 min (and a Redis-free LRU per instance); invalidated on 403.

### 8.5 Diff pipeline (`diff`, `attrs`, `counts`, `secretscan`)

```
GET /v1/reviews/{id}/files/diff?path=&commit=&base_sha=&context=3
  s := guard.Resolve(NeedCode)                        // RULE-3
  cat := attrs.Categorize(path, rules(repo, base_sha)) // metadata from the files list cache (memory, 60 s)
  if single-flight(key=(user,pr,path,commits,head)) in flight -> share the stream
  rc, meta := provider.FileDiff(ctx, conn, s.Token, ref, sel)   // io.ReadCloser, wrapped by diff.NewLimited(20 MB, 25k lines)
  rows := diff.Parse(rc)                               // unified diff -> hunks; tolerant parser; "\ No newline" rows; rename headers; mode lines
  checks: binary -> meta only; LFS pointer; submodule; minified (avg line len); bidi/zero-width scan; long-line truncation (4000)
  if secretscan enabled (setting/repo): scan added rows, set row.sec
  write NDJSON: meta line first (so the UI can show header + warnings), then hunks (<= 200 rows each chunk), then end
  headers: Cache-Control no-store ...; if shared cache enabled: write parsed JSON to sharedcache (RULE-58) after the last byte
  audit.Sampler.Maybe(user, pr)                        // review_diff.viewed
  nothing is written to Postgres, logs carry only ids and byte counts
```
The parser is a pure function over bytes with a fuzz corpus (hostile headers, huge hunks, NUL bytes, invalid UTF-8, `@@` injection in content lines, CRLF, mixed endings). Line classification relies on hunk counts (old_lines/new_lines), not on a line's first byte alone, so a content line starting with `@@` or `+++` cannot forge a header.

Files list (`GET .../files`): `provider.ListFiles` (metadata only) -> `attrs.Categorize` -> flags -> join the caller's `reviewed_paths` -> thread counts from `review_threads_sync`; cached 60 s in memory per `(pr, head, commits)`.

### 8.6 Threads and writes (`threads`, `submit`, `merge`)

- Reads: `provider.ListThreads` live (the comments are never stored); `review_threads_sync` is updated opportunistically (ids, path, line, resolved, counts) for badges and "unread" markers; extension blocks are stripped and parsed (`ext`), `on_behalf_of` attached.
- `createThread`: validates `commit_sha == live head` (or a selected commit in commit mode), line exists in the diff side (the server re-fetches the hunk to confirm the anchor only when the client cannot prove it; mismatch -> `422 validation_failed code line_not_in_diff`), posts with the user's token, returns the provider's thread, updates `review_threads_sync`, emits `review_comment.created`.
- `submit`: guard NeedApprove for approve/request_changes; `provider.SubmitReview`; on success update mirror `review_state` through a fresh `GetPR` (not guessed), emit `review.submitted` + the webhook-driven `git_pr.review_submitted` arrives later (idempotent).
- `merge`: guard NeedMerge -> preflight -> `provider.Merge` -> mirror update (`merge_state='queued'|'merged'`) -> `review_pr.merge_requested`; the authoritative `merged` state arrives via webhook (F20 `pr_merged` gate stays webhook-driven, RULE-16 of F20); `auto_close_issue=true` is the only synchronous issue effect and goes through `issues.Service.Patch` with gates (can return `gate_failed` **before** the merge is attempted).
- Provider write failures: all mapped to the error taxonomy with sanitised messages; provider response bodies are never logged.

### 8.7 Jobs and schedulers (registered in `job_kinds`, 06 section 29.11)

| Kind | Queue | Trigger | Group key | Retry |
|---|---|---|---|---|
| `reviews.sync_pr` | F20's event queue (same worker pool) | sink | `review_pr:{integration}:{repo}:{n}` | 5 |
| `reviews.recount` | `jobs-bulk` | head change (+10 s delay) | `review_pr:...` | 3 |
| `reviews.backfill_repo` | `jobs-bulk` | repo link, enabling reviews | `repo:{id}` | 5, resumable cursor |
| `reviews.poll_repo` | `jobs-bulk` | `tick-integrations` (15 min per repo with bad hook) | `repo:{id}` | none |
| `reviews.snooze_wake` | `jobs-maintenance` | `tick-1m` | none | 3 |
| `reviews.auto_ready` | `jobs-bulk` | sink | `review_pr:...` | 2 |
| `reviews.recompute_modes` | `jobs-bulk` | settings/link/issue move | `ws:{id}` | 3 |
| `reviews.stack_merge_watch` | `jobs-bulk` | native stack merge | `review_pr:...` | polls 20 s x 30 |
| `reviews.purge_repo` | `jobs-maintenance` | code access off, repo unlink | `repo:{id}` | 5 |
| `reviews.guide_generate` | `jobs-bulk` (low priority, concurrency 4 per workspace) | request / push | `review_pr:...` | 2 |
| `reviews.sweep_cache` | `jobs-maintenance` | `tick-1m` | none | 3 (deletes expired `review_cache_entries` and S3 objects) |
| `reviews.purge_closed` | `jobs-maintenance` | daily (`retention_targets` `review_pr_mirror`, `review_guides`) | none | 3 |
| `reviews.token_refresh` | `jobs-maintenance` | 15 min, tokens expiring within 30 min and used in the last 30 days | `intg:{id}` | 4 |
| `reviews.team_membership_sync` | `jobs-bulk` | 30 min cache TTL | `intg:{id}` | 3 |

### 8.8 AI guided review (level C) (`guide`)

- **Trigger:** `POST .../guide` (on demand, `review.comment`), or automatic when `reviews.guides.auto_generate` is true and the PR is non-draft and has at least one review requested (job enqueued by the sink on `head_sha` change, debounced 60 s). Skipped when mode < `full_ai`, `repo.ai_allowed` false, plan lacks `reviews_ai`, or `ai.tokens_per_month` quota is exhausted (status `failed`, `error_code=quota`; no overage billing, D-F25-12).
- **Credentials for reading code:** on demand = the requester's token; automatic = integration credentials (RULE-7b, needs `ai_allowed`). Viewing an existing guide always needs the viewer's own passed guard (RULE-3 incl. provider read check), because the guide is derived from code.
- **Cache:** `review_guides` keyed `(pr_id, head_sha, prompt_version, model_id)`; a push makes the old guide `stale` (still readable with a banner) and triggers regeneration lazily when someone opens the tab or automatically per above; one generation per head sha per 10 min.
- **Budget and algorithm (map-reduce):** inputs capped by `reviews.guides.max_input_tokens` (default 120000) and `reviews.guides.max_changed_lines` (default 20000; above: guide `failed too_large`).
  1. *Plan call* (small): file list with categories, stats, commit subjects, PR title (<= 8 KB) -> JSON: clusters `[{title, kind, files[]}]`, ordering core first, supporting, test, generated/mechanical last. Generated, test and lockfile hunks are **not** sent, only path and stats.
  2. *Section calls* (parallel <= 4): per cluster, hunks with 3 lines context, truncated to a per-cluster token share (`budget / clusters`, minimum 4k tokens; oversized hunks keep head and tail with an elision marker) -> JSON `{summary, why, ranges[]}`.
  3. *Assemble* locally: validate JSON against schema, drop any range not present in the diff, cap lengths (summary 1200, why 800), no raw model text rendered as HTML.
  4. *Risk pass* (same job, optional, `reviews.ai_risk_enabled` default true): produces `riskScore` areas as reporter `draqen` (RULE-39 format) and stores them like any extension.
- **Provider:** `ai_providers` default row (kind `bedrock`, Claude Sonnet class model configured by instance config `reviews.ai.model_id`; BYO key per `ai_byo_key`); region = the workspace's data region; Bedrock invocation logging off for this call path; prompts and outputs are not logged anywhere; metered into `usage_counters` (`ai_tokens_in/out`).
- **Prompt-injection hygiene:** diff text is placed in a delimited data block; the system prompt states it is untrusted; the model has no tools; outputs are schema-validated; links and HTML in outputs are stripped.
- **Privacy:** `repo_review_settings.ai_allowed` is a separate admin consent (`review.code_access.manage`, audited, shown with the legal note, RULE-59); guides store prose and ranges only; deleted on `purge_repo`, 30 days after PR close, and on `POST /cache/purge`.

### 8.9 Extension blocks (`ext`)

```json
<!-- draqen:extension {"version":1,"plugins":[
  {"plugin":"riskScore","sha":"<40 hex>","level":2,"override":false,
   "explanations":["Touches billing code"],
   "areas":[{"name":"Payments","level":3,"explanation":"New retry loop"},{"name":"Rollback","level":1}]},
  {"plugin":"onBehalfOf","agent":"claude","model":"claude-sonnet","visible":true},
  {"plugin":"previewLinks","links":[{"url":"https://pr-123.preview.acme.dev","label":"Preview"}]}
]} -->
```
Schema `schemas/draqen_extension.v1.json` (validated server side, strict `additionalProperties:false` for `riskScore` entries and areas, lenient for unknown plugins). The block may be single or multi line; the first `-->` ends it; at most 5 blocks per body are read; compatibility: `linear:extension` is read by the same parser when enabled (the shapes are identical by design).

### 8.10 Transactions, outbox, idempotency
Mirror upsert, reviewer rows, user-state and outbox writes share one transaction per event (`outbox.Write(tx, ...)`); provider calls happen **before** the transaction, never inside it. Write endpoints: provider call first with the `Idempotency-Key` stored in `idempotency_keys`; if the process dies after the provider accepted, the replay re-reads provider state (a duplicate approval is harmless; a duplicate comment is prevented by the stored key result). Merge is guarded by `expected_head_sha` and the provider's own `sha` parameter.

## 9. UI design

Feature folder `src/features/reviews/` (subfolders `api`, `store`, `mocks`, `list`, `diff`, `highlight`, `themes`, `pr`, `threads`, `submit`, `guide`, `risk`, `panel`, `settings`; files `routes.tsx`, `keymap.ts`, `commands.ts`, `i18n/`). Page spec with layouts: `ui/reviews.md`. Lazy routes with prefetch on hover and idle (ADR-012); the whole feature is a separate chunk (<= 120 KB gz excluding the highlighter) so the 180 KB first-load budget is untouched.

### 9.1 Routes and components

| Route | Component | Data | States |
|---|---|---|---|
| `/reviews?tab=created|to_review` | `ReviewsPage` | sync store `review_pr` (+ server fallback `GET /v1/reviews` beyond the synced set) | loading skeleton only on first ever load; empty per tab ("Nothing to review", "No pull requests yet"); no linked provider account banner (`AccountLinkBanner`) when the user's handle is unknown (Created tab would be empty); error + retry; forbidden (no `review.read`: sidebar item hidden, route shows 404); offline: list works, badge frozen |
| (toolbar) | `ReviewToolbar` `{tab, display, filter}` | `review_preferences.list_display` | Filter button (`F`), Display options (`Shift+V`): grouping, sub-grouping, ordering, show draft, show closed, extra fields (repository, failed checks, preview links), pin group to bottom (context menu), team review requests switches |
| (row) | `ReviewRow` `{pr, density, fields}` | fixed height 36 px; columns: state icon (draft / open / merged / closed), title, `#n` + repo, labels (max 2 + count), size chip (`M` plus `[*]`), review state chip, checks dot (failed names on hover), risk chip, preview link icons, author avatar, reviewers avatars, relative time | selected, focus ring, snoozed (only when shown), unread dot |
| (snooze) | `SnoozeMenu` `{pr}` (`H`) | options: 1 hour, 4 hours, tomorrow, next week, custom date; until new comment; until re-review | optimistic |
| `/reviews/:prId` | `PrPage` | `GET /v1/reviews/{id}` + realtime `review:{id}` | tabs `Overview`, `Files`, `Guide` (Guide only in `full_ai`); `CodeAccessBanner` when mode < full or repo not opted in; `AccountLinkBanner` when `capabilities.blocked_reason=account_not_linked` with "Connect GitHub" |
| (header) | `PrHeader` | title, `#n`, repo, branch arrow `head -> base`, state, draft chip + "Ready for review" button, checks summary, risk chip + areas pill, stack bar, "Open in provider" (`Shift+O`), "..." menu (labels, copy link, resync) | |
| (overview) | `OverviewTab` | plain-text description, reviewers list with status, checks list, labels editor (plus button), linked issues, preview links, risk tree (areas ordered by level), activity timeline from the provider conversation | each block has its own skeleton/error |
| (files) | `FilesTab` | `FileTree` (group by File type or by directory; counters; viewed checkmarks; test/generated dimmed), `DiffToolbar` (unified / split `Mod+B`, structural highlight toggle, hide test / generated / reviewed, commit filter `CommitFilter`, `[*]` counts, expand all / collapse all), `DiffScroller` (one virtual scroller for all files) | file loading skeleton row, "Load diff (large)", "Binary file", "Minified file skipped", "Generated file" collapsed, "Diff too large, open in provider" |
| (stack) | `StackBar` `{stack}` | members in order, current marker, each member with review/checks/merge icons, prev/next buttons | native vs inferred badge |
| (threads) | `ThreadView`, `ThreadComposer` | see 9.4 | |
| (submit) | `SubmitReviewPopover` (`S`) | radio Comment / Approve / Request changes, body editor, pending comment count, `Mod+Enter` submit; Approve and Request changes disabled for own PR with the reason | pessimistic; `409 head_moved` -> "New commits arrived, review them first" |
| (merge) | `MergeDialog` | method radios from `MergeInfo.methods` with the preference preselected (or none for `ask`), commit title and message (squash/merge), delete branch checkbox, queue or auto-merge variant, blockers list with reasons, stack warning ("also merges 2 PRs below") | pessimistic; progress for native stacks |
| (guide) | `GuideTab` | sections in order (core first), each with title, summary, why, files and range links that jump into the Files tab (`?file=&line=`), status bar (generated at, model, stale banner + Regenerate), "Hide test diffs" toggle | none / queued / running (progress text) / failed (quota, too large) / disabled (consent missing, CTA for admins) |
| `/preferences/code-reviews` | `ReviewPreferencesPage` | enable code reviews, accounts (`ReviewAccountsList`: connect / reconnect / disconnect), merge strategy, auto-convert drafts, code theme (light and dark, font size, line height, theme background, diagonal lines, live preview), notifications (comments & reviews, review requests, team review requests, checks & merge queue), open PR links in | optimistic with `expected_version` |
| `/admin/reviews` | `ReviewsAdminPage` (workspace default mode with plan cap, repositories table with code access and AI consent toggles, shared token cache panel (hidden unless instance allows), egress IP list, legal note) | | |
| `/admin/teams/:id/reviews`, `/projects/:id/settings/reviews` | `ReviewModeSetting` | segmented off / list / full / full_ai with inherited value and source shown ("inherited from workspace"), lock indicator, plan cap greyed | |
| issue detail | `PullRequestsPanel` `{issueId}` (replaces `GitLinksPanel` PR rows when mode >= list) | PR rows: state, title, repo, review chip, checks chip, `[*]` size, labels, reviewers, risk chip, preview link buttons, stack badge; click opens `/reviews/:id` (or the provider when `open_in_draqen=false`) | no spinner (sync store) |
| `/r/*` | `OpenByUrlPage` | server redirect, neutral not-found page | |

### 9.2 Sync store and local indexes
Entities read: `review_pr` (bootstrap: my open PRs both tabs plus closed in the last 30 days, <= 1000), `review_user_state`, `review_preferences`, `team`, `project`, `user`, `integration_summary`. Local indexes: `byTab` (`created`, `to_review`), `byRepo`, `byTeam`, `byIssue`, `bySnoozeUntil`. Filter, group, sort and search run in the F26 worker over these indexes; the server fallback `GET /v1/reviews` is used only for `tab=all|participating` and when a filter references data outside the synced set. **Never in the store, IndexedDB, Cache Storage or service worker:** files, diffs, threads, comments, guides, merge preflight.

### 9.3 Mutations

| Action | Optimistic | Rollback / notes |
|---|---|---|
| Snooze / unsnooze, viewed marks, seen, preferences, list display options | yes | revert + toast |
| Labels (add / remove) | yes (chips) | revert + toast with provider message |
| Reaction | yes | revert |
| Resolve / unresolve thread | yes | revert |
| New comment / reply | placeholder row "Posting..." (greyed) | on error the text stays in the composer; draft kept in memory |
| Submit review, merge, ready for review, guide regenerate | no (pessimistic) | inline progress; errors map to i18n codes |
| Connect provider account | OAuth redirect (full-page, same-tab) | return to the page, banner clears |

### 9.4 Code diff viewer component (`CodeDiffView`, design-system request 5.37)

Not the 5.36 text diff viewer (that one stays for config and rich text): a code-specialised viewer.

| | |
|---|---|
| Props | `files: ReviewFile[]`, `loadDiff(path): AsyncIterable<DiffEvent>`, `layout: 'unified'|'split'`, `structural: boolean`, `theme`, `threads: Map<anchor, Thread[]>`, `viewed: Map<path, blobSha>`, `commentable: boolean`, `onStartThread(anchor)`, `onToggleViewed(path)`, `focusAnchor?`, `density` |
| Structure | one `DiffScroller` (single virtual list) whose items are: file header (sticky), hunk header, code row, collapsed region ("Show 24 unchanged lines", expands via `expand` param), inline thread block (variable height, measured with `ResizeObserver` and cached), file placeholders |
| Rendering | code rows fixed `--dq-row-h-sm` (20 px) monospace; gutters with old and new numbers (`aria-hidden`), `+`/`-` sign column **and** tint (never colour only), optional diagonal-pattern backgrounds (`show_diagonal_lines`); tabs rendered at width 4 (setting later); long lines: `white-space: pre`, horizontal scroll per file (split view scrolls each side in sync) with "wrap lines" toggle; bidi/zero-width characters replaced by visible markers; text always set through text nodes (no `innerHTML`), highlighting produces `<span>` elements from a token array |
| Split view | rows aligned by hunk pairing (deleted block next to added block, padding rows for the shorter side); unavailable below 900 px container width (falls back to unified, toggle disabled with tooltip); `Mod+B` toggles |
| Highlighting | **Shiki kept (SL3b, Nov 20): `createJavaScriptRegexEngine({ target: 'ES2018' })` is mandatory (the default `v`-flag regexes cost 1.5 s cold in WebKit; ES2018 gives 115 ms p50 and 129 ms p95; `@shikijs/langs-precompiled` is rejected, slower in WebKit and not output-identical). Grammars load per language on demand (TS 15.3, Go 4.9, Python 8.8, JSON 0.8, YAML 2.2, SQL 7.3, Markdown 5.5 KB gz; core 56.2 KB gz). Idle warm-up with a dummy of at least 90 lines, plain text first. Measured cold 100-line viewport: WebKit TS 115 ms, Chromium 112, Firefox 343 (Go 163); after warm-up p95 <= 41 ms WebKit and Chromium, 99 ms Firefox; cached <= 2 ms plus paint. Fallback if Shiki is dropped: highlight.js core (10.8 KB gz TS, 12 to 21 ms cold).** Diff engine and viewer: jsdiff 9.x in the `diff` worker with a `maxEditLength` guard plus the own `CodeDiffView` (no library fits 15 KB; SL3 GO, 9.4 KB gz). Worker `highlight.worker` (lazy chunk): Shiki (JS regex engine, TextMate grammars loaded per language on demand, <= 60 KB gz each) tokenises only rows in the viewport plus 2 screens, memoised by `(language, blob sha, line)`; plain text fallback while loading; themes = TextMate JSON (light and dark pairs, colour-blind-safe theme included) |
| Structural highlighting | optional worker `structural.worker` (tree-sitter WASM per language, lazy, only files <= 2000 lines and a known language): parse old and new, match named nodes by type and text hash (GumTree-like), mark changed token ranges inside changed lines and moved blocks; falls back to word-level diff (Myers on tokens) when the grammar is missing or the file is too large; the toggle is `review_preferences.structural_highlight`, default off |
| Comments | hover shows a "+" button in the gutter (keyboard `C` on the focused row); drag over the gutter or `Shift+Down` selects a range; `ThreadComposer` opens inline below the row (markdown editor shared with F05, `Mod+Enter` posts, `Esc` closes, suggestion block button where the provider supports it); existing threads render as blocks with comments, reactions picker, resolve button, outdated badge; unresolved count in the file header |
| Keyboard (scope `review-diff`) | `J`/`K` next/previous file, `]`/`[` next/previous change (hunk), `N`/`P` next/previous unresolved thread, `V` toggle viewed on the current file, `C` comment on the focused row, `U` or `Mod+B` toggle unified/split, `Enter` expand collapsed region, `Mod+F` find in diff (client side over loaded rows), `.` copy permalink of the focused line, `Esc` close composer |
| ARIA | container `role="table"` with `aria-rowcount`; each hunk `role="rowgroup"` with `aria-label="Hunk 3 of 12 in src/a.go: 4 added, 2 removed"`; rows `role="row"` with visually hidden "added" / "removed" prefix; threads `role="group"`; the scroller uses roving focus (one tab stop); summary live region announces loading, truncation and errors |
| Performance targets (tested in U39) | 5,000 changed lines over 100 files: first file painted <= 300 ms after the first stream bytes; whole-PR files list <= 400 ms after response; scroll 60 fps (no long task above 50 ms; main-thread work per frame <= 8 ms); <= 400 DOM rows in the viewport; memory <= 60 MB for the loaded diff; highlight latency for a viewport <= 40 ms (cached) / 120 ms (cold); single 5,000-line file renders without jank in unified and split; 25,000-line file refuses to expand (hard cap) |
| Loading policy | files list first; diffs fetched on demand: visible files plus the next 3 (IntersectionObserver prefetch), max 4 concurrent requests, abort on scroll-away; in-memory LRU of 20 files (<= 20 MB) |

### 9.5 Code theme
`review_preferences`: `code_theme_light`, `code_theme_dark`, `theme_use_background`, `show_diagonal_lines`, `font_size` (10-20 px), `line_height` (100-200 %). Themes ship as JSON in the lazy chunk (`github-light`, `github-dark`, `one-light`, `one-dark-pro`, `solarized-light`, `solarized-dark`, `draqen-colorblind-light`, `draqen-colorblind-dark`); "use theme background" and "diagonal lines" appear only for themes that declare support (`supports: ['background','diagonal']`).

### 9.6 Keyboard, a11y, responsive
- Shortcuts are registered in `08-keyboard-shortcuts.md` (section "Code reviews - F29"): `G Shift+R` Reviews (plain `G R` is Roadmap), `O R` open a review by number or title (quick finder), list scope: `1`/`2` Created / To review, `F` filter, `Shift+V` display options, `H` snooze, `Enter` open, `Shift+O` open in provider, `X` select; PR scope: `1/2/3` Overview / Files / Guide, `T` toggle file tree, `S` submit review. Merge has no dedicated shortcut (every free chord is taken in a nearby scope); use the button or the command menu action "Merge pull request" (`Mod+K`).
- a11y: tab strips are `role="tablist"`; rows are `role="row"` in a `grid` with roving tabindex; chips carry text (state is never colour only); diagonal patterns and `+`/`-` signs; focus returns to the trigger after popovers; live regions for submit/merge results; axe clean; reduced motion respected.
- Responsive: list columns collapse by container width (<= 1100 px hides labels column, <= 720 px stacked two-line rows); PR page: file tree becomes a drawer below 1000 px, split unavailable below 900 px, composers full width; phone: Overview and Files unified read, comment and submit work, merge works; tablet like desktop with touch targets 44 px.
- Smoothness (ADR-012): list never shows spinners for synced data; diffs show a skeleton row per file only; animations 120-180 ms transform/opacity only; no animation during virtual scroll; route changes instant (prefetch).
- Shadow DOM: workers created from Blob URLs inside the module (no host CSP changes needed beyond `worker-src blob:`; documented in `docs/integrations/reviews.md`); popovers render in the module's portal root inside the shadow root; clipboard through `navigator.clipboard` with textarea fallback inside the shadow root; no host storage keys; OAuth redirects by `window.location`, never popups.

### 9.7 Data hygiene in the browser (security-relevant)
No file content, diff, thread or guide text is written to IndexedDB, Cache Storage, localStorage, the service worker cache or the sync store; the service worker bypasses `/v1/reviews/*/{files,threads,commits,guide,merge}`; the in-memory LRU is cleared on route leave, sign-out, realm change and after 5 minutes of tab hidden; analytics events carry ids and counts only (never paths, branch names or titles); client error reports scrub URLs and messages of those endpoints.

### 9.8 i18n keys (prefix `reviews.`)
`nav.title`, `tabs.{created,to_review}`, `empty.{created,to_review,filtered}`, `list.{group.*,sort.*,field.*,pin,unpin,snoozed_until}`, `display.{title,group_by,sub_group_by,order_by,show_draft,show_closed,fields,team_requests_list,team_requests_badge}`, `state.{open,draft,merged,closed}`, `review_state.{none,review_requested,approved,changes_requested}`, `checks.{none,pending,success,failure,neutral}`, `merge_state.*`, `size.{xs,s,m,l,xl}`, `size.total_tooltip` (the `[*]` tooltip), `snooze.{title,until,until_comment,until_rereview,clear}`, `pr.{tabs.*,open_in_provider,copy_link,resync,ready,labels.*,reviewers.*,linked_issues,preview_links}`, `files.{tree.*,group.file_type,group.directory,category.*,flag.*,viewed,mark_viewed,changed_since_viewed,load_large,binary,minified,generated,lfs,too_large,open_in_provider}`, `diff.{unified,split,structural,expand,expand_n,hide_test,hide_generated,hide_reviewed,commit_filter.*,bidi_warning,secret_warning,truncated}`, `thread.{new,reply,resolve,unresolve,outdated,suggestion,reaction.*,posting,failed,agent_on_behalf_of}`, `submit.{title,comment,approve,request_changes,body_required,own_pr,head_moved,pending_n}`, `merge.{title,method.*,queue,auto,delete_branch,commit_title,commit_message,blockers.*,stack_n,progress,success}`, `guide.{title,status.*,section.kind.*,regenerate,stale,generated_at,quota,too_large,consent_needed}`, `risk.{level.1..4,areas_n,reported_by,stale}`, `stack.{title,native,inferred,position}`, `banner.{mode_list,code_access_off,account_not_linked,account_needs_reauth,plan}`, `settings.{personal.*,notifications.*,theme.*,accounts.*,mode.*,repos.*,cache.*,legal}`, `err.<code>` for every problem code of 4.1.

## 10. Work units

Paths are exact and disjoint; every unit owns its directory or files. Shared files (`08-keyboard-shortcuts.md`, plan docs) are edited by this doc's author, not by units. Sizes: S 0.5 d, M 1 d, L 2 d.

| ID | Title | Side | Files to create | Depends on | Acceptance criteria | Size | Parallel with |
|---|---|---|---|---|---|---|---|
| F29-U01 | Contract, schemas, DTOs | api | `contract/reviews.yaml`, `internal/reviews/api/types.go`, `internal/reviews/api/problems.go` | none | spectral lint passes; section 4.3 block is the file; DTOs generated; every `x-permission` atom exists in the merged catalogue; examples validate; problem codes enumerated | S | all |
| F29-U02 | Migrations, store, settings and registry seeds, dev seed | api | `db/migrations/platform/0030_reviews_core.sql`, `db/migrations/platform/0031_reviews_seed.sql`, `internal/reviews/store/*.go`, `internal/settings/registry/reviews.json`, `schemas/draqen_extension.v1.json`, `testdata/reviews/seed/reviews_dev.sql` | U01 F20-U12 F20-U13 | DDL of 06 section 29 applied up and down on an empty and a populated DB; dev seed has 3 teams and 40 PRs in all states; RLS tests for every table; composite FKs; Q1-Q3 columns additive; store methods used by later units compile; registry keys load and `setting_defs` upserts; schema rejects unknown fields in `riskScore`; plan matrix rows seeded | L | U03 |
| F29-U03 | ReviewProvider interface, caps, errors, registry | api | `internal/reviews/provider/{provider,caps,errors,registry,token}.go` | U01 | interface of 2.2 compiles; `Token` redacts in `fmt`, JSON and `slog`; error taxonomy maps to problem codes by table test; registry lookup by integration type | M | U02 |
| F29-U04 | Contract suite, fake provider, recorded fixtures | infra | `internal/reviews/provider/contracttest/{suite,cases}.go`, `internal/reviews/testkit/{fakeprovider,fixtures}.go`, `testdata/reviews/fixtures/{github,gitlab,bitbucket,bitbucketserver}/*.json` | U03 | suite runs every `ReviewProvider` method against fixtures (>= 12 cases per provider: small PR, 3000-file PR, rename, binary, large patch, resolved/outdated thread, approve, request changes, merge conflict, queue, 403, 429); fake provider usable by all API units; fixtures cover every state | L | U05 U07 U09 U10 |
| F29-U05 | GitHub adapter: read side, threads, graphql, stack | api | `internal/reviews/provider/github/{client,pr,files,threads,graphql,stack,caps}.go` | U03 U04 F20-U05 | passes the read part of the contract suite on fixtures; Enterprise Server base URL; files pagination to 3000 and `patch` missing fallback; thread listing with resolved/outdated; `Stack()` returns nil until verified; rows of 8.2 marked verified or flagged in a `VERIFY.md` generated list | L | U07 U09 U10 |
| F29-U06 | GitHub adapter: review submit, merge and queue, labels, ready, reactions | api | `internal/reviews/provider/github/{reviews,merge,labels}.go` | U05 | submit with inline comments atomic; merge methods, `sha` guard, queue and auto-merge via GraphQL; `MergePreflight` blockers mapped; label add/remove; mark ready; contract suite write cases green | L | U08 U09 U10 |
| F29-U07 | GitLab adapter: read side and discussions | api | `internal/reviews/provider/gitlab/{client,mr,diffs,discussions,caps}.go` | U03 U04 F20-U05 | `/diffs` pagination, `too_large`/`collapsed` handling, positions for inline threads (old and new line), resolve; self-managed with custom CA through `safehttp`; contract suite read cases green | L | U05 U09 U10 |
| F29-U08 | GitLab adapter: approvals, merge, labels | api | `internal/reviews/provider/gitlab/{approvals,merge,labels}.go` | U07 | approve/unapprove with sha, `RequestChanges` capability false unless verified, merge with squash/auto-merge/train, labels add/remove; preflight from `detailed_merge_status`; write cases green | M | U06 U09 U10 |
| F29-U09 | Bitbucket Cloud adapter | api | `internal/reviews/provider/bitbucket/*.go` | U03 U04 F20-U05 | diffstat + whole diff split per file; inline comments `inline{path,to,from}`; approve/request-changes; merge strategies; labels and reactions capability false; contract suite green | L | U05 U07 U10 |
| F29-U10 | Bitbucket Server / Data Center adapter | api | `internal/reviews/provider/bitbucketserver/*.go` | U03 U04 F20-U05 | changes + per-path diff segments mapped to rows; anchors; participants status approve/needs work; merge with version and vetoes; PAT only; contract suite green | L | U05 U07 U09 |
| F29-U11 | Mode resolver, plan caps, recompute job | api | `internal/reviews/mode/{resolver,cache,recompute}.go`, `internal/reviews/jobs/recompute_modes.go` | U02 F03 | RULE-1, RULE-2 table tests (project > team > workspace > default, locks, caps); cache invalidated on config epoch; job updates `effective_mode` in 5k-row batches and emits `review_mode.changed` | M | U12 U13 |
| F29-U12 | Per-user tokens, accounts API, access guard | api | `internal/reviews/tokens/*.go`, `internal/reviews/access/*.go`, `internal/reviews/web/accounts.go`, `internal/reviews/jobs/token_refresh.go` | U02 U03 U11 F20-U04 F20-U07 | OAuth + PKCE and PAT link flows; tokens enveloped with aad; refresh single-flight; guard implements RULE-3 order exactly (table test with 12 combinations); `RepoAccess` cache 5 min; `404` for invisible PRs; no token in logs (runtime canary) | L | U13 U14 U15 |
| F29-U13 | Diff parser and limits | api | `internal/reviews/diff/*.go` | U01 | RULE-28 caps; hunk-count-driven parsing (content line `@@`/`+++` cannot forge headers); fuzz corpus >= 200 files (CRLF, NUL, invalid UTF-8, no-newline marker, rename, mode change, LFS, submodule, minified); bidi scan; parse of 5k-line file <= 15 ms | L | U11 U12 U14 |
| F29-U14 | `.gitattributes` categoriser and line counts | api | `internal/reviews/attrs/*.go`, `internal/reviews/counts/*.go` | U02 U03 | RULE-22..26 vectors (>= 80: later-line-wins, `-attr`, `attr=false`, `linguist-*`, nested files, overrides precedence, base-sha reading); `[*]` differs logic; size buckets boundaries; rules compile < 5 ms | M | U12 U13 |
| F29-U15 | Extension block parser: risk, on-behalf-of, preview links, trust | api | `internal/reviews/ext/*.go` | U01 | RULE-37..42 vectors (>= 60 incl. every Linear risk rule: bad area drops whole score, override, sha mismatch stale, 8-area cap, unknown field); trust filter; `linear:extension` compat switch; fuzz target | M | U12 U13 U14 |
| F29-U16 | PR mirror sync: F20 sink, sync_pr, backfill, poll, recount, team membership | api | `internal/reviews/sync/*.go`, `internal/reviews/jobs/{sync_pr,backfill_repo,poll_repo,recount,team_membership_sync}.go` | U02 U03 U11 U14 U15 F20-U08 F20-U12 | RULE-8..10, 21, 61, 62: out-of-order and replay dropped, per-PR serialisation, derived team reviewers only for teams <= 10, restricted levels denormalised, outbox events emitted once; backfill resumable; recount updates counts after head change; webhook bodies not persisted (canary test) | L | U17 U18 |
| F29-U17 | Reviews list API, counters, filters, grouping | api | `internal/reviews/list/*.go`, `internal/reviews/web/list.go` | U02 U11 U12 U16 | RULE-11..16; hot queries use the section 29 indexes (EXPLAIN test: no seq scan at 1M PR rows); visibility predicate; keyset pagination; counters; `p95 <= 60 ms` on 200k PRs per workspace | L | U18 U20 |
| F29-U18 | PR detail, files list, commits, viewed, seen, resync endpoints | api | `internal/reviews/web/{detail,files,commits,viewed,seen,resync}.go` | U05 U12 U14 U16 | capabilities computed per caller; files list with categories, flags, thread counts, viewed validity (RULE-27); commit filter contiguity (RULE-33); `404` indistinguishable; resync rate limit | M | U17 U20 |
| F29-U19 | File diff streaming and secret-scan warnings | api | `internal/reviews/web/filediff.go`, `internal/reviews/secretscan/*.go` | U12 U13 U18 | NDJSON stream meta/hunks/end; caps and `force_large`; single-flight; no-store headers; secret detectors on added lines only (>= 30 vectors, no logging of matches); first byte <= 150 ms after provider first byte; audit hook called | M | U20 U21 |
| F29-U20 | Threads and comments proxy (list, create, reply, edit, delete, react, resolve) | api | `internal/reviews/web/{threads,reply,resolve,comment,react}.go` | U12 U15 U18 | provider mapping per adapter; on-behalf-of attached; extension-only comments hidden; own-comment edit rules; line validation; `review_comment.*` events; idempotency | L | U19 U21 |
| F29-U21 | Submit review, merge, labels, mark ready, auto-ready | api | `internal/reviews/web/{submit,merge,labels,ready}.go`, `internal/reviews/jobs/auto_ready.go` | U06 U08 U12 U16 U20 | RULE-29..34, 63: self-review refused, `head_moved`, merge needs atom AND provider preflight, methods intersection, `merge_blocked` blockers, `auto_close_issue` gate_failed before merge, queue/auto, partial-failure reporting, auto-convert only own PRs | L | U19 U22 |
| F29-U22 | Snooze, user state, preferences, sync providers | api | `internal/reviews/web/{snooze,prefs}.go`, `internal/reviews/jobs/snooze_wake.go`, `internal/reviews/syncprov/*.go` | U02 U17 F26 | RULE-17..20 incl. wake conditions and notifications still delivered; preferences validated with `expected_version`; `list_display` schema <= 4 KB; sync providers for `review_pr`, `review_user_state`, `review_preferences` with visibility and restricted filtering | M | U19 U21 |
| F29-U23 | Notifications, recipients, pre-filter, audit sampler | api | `internal/reviews/notify/*.go`, `internal/reviews/audit/*.go` | U16 F17-U14 | RULE-45, 46, 55: preference matrix table tests (>= 60 cases), bots excluded, team requests <= 10, dedupe 10 min, excerpts plain <= 140 chars, restricted PR excerpts omitted; `review_diff.viewed` sampling modes off/sampled/all | M | U24 U25 |
| F29-U24 | Open-by-URL redirect and issue PR panel section | api | `internal/reviews/openurl/*.go`, `internal/reviews/web/panel.go` | U16 U17 F05 | 4.2 grammar for 3 providers + self-hosted host rule; neutral 404 for unknown and invisible; no open redirect (fuzz); `include=pull_requests` section registered; panel shows `open_in_draqen` correctly per mode | M | U23 U25 |
| F29-U25 | Stacked PRs (inferred and native) | api | `internal/reviews/stack/*.go`, `internal/reviews/web/stack.go`, `internal/reviews/jobs/stack_merge_watch.go` | U05 U16 | RULE-35, 36 vectors (chain, ambiguity, retarget after merge, cycle guard, length 20); native path behind capability flag; merge watch progress | M | U23 U24 |
| F29-U26 | Repo settings, code-access admin, effective mode, purge jobs | api | `internal/reviews/web/{reposettings,codeaccess,effective,cachepurge}.go`, `internal/reviews/jobs/{purge_repo,purge_closed}.go` | U11 U12 | enabling needs `acknowledge`; disabling purges guides and cache and blocks immediately (RULE-50); audit `security`; `attr_rules` refresh on demand; effective mode endpoint shows source and cap | M | U27 U28 |
| F29-U27 | Shared-token cache (option 2, off) | api | `internal/reviews/sharedcache/*.go`, `internal/reviews/jobs/sweep_cache.go` | U12 U13 U26 | RULE-58: three switches needed; S3 SSE-KMS and in-memory modes; TTL enforced on read; never caches drafts or restricted PRs; purge and sweep; disabled state proven by test that no object is written | M | U28 |
| F29-U28 | AI guide and Draqen risk pipeline | api | `internal/reviews/guide/*.go`, `internal/reviews/jobs/guide_generate.go`, `internal/reviews/web/guide.go` | U12 U13 U14 U15 U16 U26 | section 8.8: plan/section/assemble with budget enforcement (hard test: never exceeds max input tokens), schema validation, ranges validated against the diff, quota stop, cache per head sha, prompt-injection fixtures, no prompt logging, metering rows; guides purged on disable | L | U27 |
| F29-U29 | UI foundations: api client, store, mocks, routes, keymap, i18n, commands | ui | `src/features/reviews/api/*.ts`, `src/features/reviews/store/*.ts`, `src/features/reviews/mocks/*.ts`, `src/features/reviews/routes.tsx`, `src/features/reviews/keymap.ts`, `src/features/reviews/commands.ts`, `src/features/reviews/i18n/{reviews.en,reviews.de}.json` | U01 F26 | typed client from contract; sync entities registered; mock server with 200 PRs and a 5k-line diff; keymap registered with scopes; `G Shift+R` and `O R` work; pseudo-locale renders; no-store guard for code endpoints in the fetch layer | L | U30 U31 U32 |
| F29-U30 | UI: Reviews list page | ui | `src/features/reviews/list/*` | U29 U17 U22 | tabs reorder, grouping and sub-grouping, filters incl. labels, sorting, show draft/closed, pin group, extra fields, snooze menu, badge; 2000 rows scroll at 60 fps; empty/error/forbidden/offline states; axe clean | L | U31 U32 |
| F29-U31 | UI: `CodeDiffView` (virtualised, unified and split) | ui | `src/features/reviews/diff/*` | U29 U19 | section 9.4 spec; 5k-line fixture meets budgets in Playwright trace; bidi markers; split alignment tests; text-node-only rendering (lint rule bans `dangerouslySetInnerHTML` in the folder); keyboard map; engine is jsdiff (`diff` 9.x) in the diff worker, every call passes `maxEditLength` (default 2000) or `timeout` (200 ms) and falls back to replace-whole-block when it returns `undefined`; test: a 5,000-line total rewrite returns in < 300 ms (SL3: unguarded 90 % rewrite took 2.1 to 4.9 s); change groups are `role="rowgroup"` inside `role="table"` with an axe test (0 violations; `role="group"` fails `aria-required-children`); test: 0 `window`/`document` listeners and no `document.body` access; tests for SL3b (a unit test that fails if the Shiki engine is created without `target: 'ES2018'`; a WebKit cold-start test, TS 100-line viewport <= 150 ms p95; 90-line warm-up dummies per language; plain-text-first; ES2018 versus default output equivalence; about 0.25 d for the idle warm-up scheduling, UNVERIFIED), fixtures F1 to F20 of SL3 as a test (including the `keyOrder` `'ignore'` default and `'respect'` for JSON fixture J7); ~~default highlighter Lezer or highlight.js-core (see U32), not Shiki~~ **superseded Nov 20 2026 by SL-9 (batch 16): the highlighter is Shiki under the SL3b conditions listed above (see U32)** | L | U30 U32 |
| F29-U32 | UI: highlighting worker, structural highlighting, themes | ui | `src/features/reviews/highlight/*`, `src/features/reviews/themes/*` | U29 | lazy chunks within size budget; ~~default highlighter Lezer or highlight.js-core (SL3: cold 12 to 21 ms vs Shiki 113 to 1,522 ms; Shiki only after follow-up spike SL3b)~~ **superseded Nov 20 2026 by SL-9 (batch 16, owner-approved): Shiki with `createJavaScriptRegexEngine({target:'ES2018'})` is the highlighter; the SL3b spike was run Nov 20 with a conditional GO (ES2018 regex target, idle warm-up for diffs of 90 lines or more, plain text first; `spikes/SL3b-shiki-cold-start.md`)**; viewport-only tokenisation; fallback word diff; 8 themes incl. colourblind; theme options gated by support flags | M | U30 U31 |
| F29-U33 | UI: PR page (header, Overview, Files tab, file tree, commit filter, stack bar) | ui | `src/features/reviews/pr/*` | U31 U32 U18 U19 U25 | tabs and deep links `?file&line`; File type and directory grouping; hide test/generated/reviewed; `[*]` tooltip; commit filter; banners for mode/code-access/account states; realtime invalidation | L | U35 U36 |
| F29-U34 | UI: threads, composer, submit popover, merge dialog | ui | `src/features/reviews/threads/*`, `src/features/reviews/submit/*` | U33 U20 U21 | inline composer on gutter/range, reactions, resolve, edit/delete own; pending comments batch into submit; merge dialog preference, queue, stack warning, blockers; `head_moved` flow; optimistic rules of 9.3 | L | U35 U36 |
| F29-U35 | UI: Guide tab and risk components | ui | `src/features/reviews/guide/*`, `src/features/reviews/risk/*` | U33 U28 | sections link into Files; stale banner; regenerate; quota/consent states; risk chip with areas tree and "N areas" popover; agent badge | M | U34 U36 |
| F29-U36 | UI: issue PR panel | ui | `src/features/reviews/panel/*` | U29 U24 | replaces PR rows of `GitLinksPanel` when mode >= list; chips, `[*]`, labels, reviewers, preview buttons, risk; no spinner; provider link when `open_in_draqen=false` | M | U34 U35 |
| F29-U37 | UI: settings (personal, mode per team/project, repos, shared cache) | ui | `src/features/reviews/settings/*` | U29 U22 U26 U12 | preferences page with live theme preview; accounts connect/reconnect; segmented mode control with inheritance, lock and plan cap; repos table with confirm dialogs and legal text; shared-cache panel hidden unless instance allows | L | U34 U35 |
| F29-U38 | Contract, security and leakage tests | test | `tests/reviews/contract/*_test.go`, `tests/reviews/security/*_test.go` | U01 U05 U07 U09 U10 U17 U18 U19 U20 U21 U22 U26 | every operation validated against `contract/reviews.yaml`; scenarios of section 11 security list green: IDOR, tenant isolation, customers, restricted PRs, token never in logs/DB, canary diff never at rest, XSS corpus, open redirect, rate limits | L | U39 |
| F29-U39 | E2E, performance and accessibility | test | `e2e/reviews/*.spec.ts`, `tests/reviews/perf/*` | U30 U33 U34 U35 U37 | Playwright flows of section 11 on mocks (list, snooze, open PR, comment, approve, merge, guide); perf budgets of 9.4 enforced in CI; axe; pseudo-locale; keyboard-only run | L | U38 |
| F29-U40 | Docs | docs | `docs/integrations/reviews.md` | all | setup per provider (scopes, per-user OAuth, IP allow-lists and egress IPs), data-handling and legal note, `.gitattributes` guide, extension-block guide with examples, admin runbook (disable, purge) | S | all |
| F29-U41 | Diff and provider-markdown rendering sanitisation tests | test | `tests/reviews/security/diff-xss.spec.ts` | U30 | diff lines, file names, hunk headers and `body_markdown` render as text nodes or via `platform/sanitize`; hostile corpus (HTML in filenames, `</script>`, ANSI, bidi override characters) yields inert output | S | U39 |

## 11. Test plan

**Unit.** Table tests: mode resolution and plan caps (RULE-1/2, 40 cases), guard order (RULE-3, every combination of failing step), attrs grammar (>= 80 vectors), counts and `[*]`, size buckets boundaries, extension parser (>= 60 vectors, every Linear risk rule), diff parser (fuzz: 10 min in CI nightly, 1 min on PR; properties: never panics, output line counts equal hunk headers, no header forgery by content lines), secret detectors, notification pre-filter matrix, snooze wake conditions, open-by-URL grammar (fuzz for open redirects), merge method intersection, stack inference.

**Provider contract tests (U04).** One suite, run against recorded fixtures for each provider adapter and against the fake provider: `GetPR`, `ListFiles` (small, 3000 files, rename, binary, no patch), `FileDiff` (commit filter, large), `ListThreads` (resolved, outdated, deleted user), `CreateThread` (new side, old side, range), `Reply`, `Edit`, `Delete`, `React`, `SetResolved`, `SubmitReview` (approve, request changes, comment with inline), `Merge` (each method, conflict, blocked by checks, queue, sha mismatch), `MergePreflight`, `SetLabels`, `MarkReady`, errors (401, 403, 404, 409, 422, 429 with Retry-After, 5xx, truncated body). Fixtures are recorded once against sandbox accounts (scripts in U04, tokens never recorded), redacted and checked in; a monthly `make verify-providers` job replays the same calls against live sandboxes and opens an issue when responses drift, which is how the **unverified** marks of 8.2 are cleared.

**Integration (Floci/docker).** Webhook -> sink -> mirror: ordered, duplicated and out-of-order deliveries; backfill of 500 PRs; team review request with 8 and 12 members; label change; force push; close and reopen; restricted linked issue flips visibility; plan downgrade; mode change at project scope recomputes `effective_mode`; code access toggle purges guides and shared cache objects; token refresh failure -> `needs_reauth`; per-PR serialisation under 20 parallel events.

**Security (U38).**
- Tenant isolation and IDOR: PR ids of workspace B against workspace A (all endpoints return `404`), foreign `thread_id`/`comment_id`, foreign `repo_link_id`, shared-cache keys of another workspace.
- Authorisation: each endpoint x each of the 12 roles (matrix generated from `F29-permissions.md`); customers, guests and app users get `404`; Viewer gets list but `403` on code; Developer cannot merge others' PRs (`own_only`); a user with `review.merge` but no provider rights gets `provider_forbidden` / `merge_blocked`; a user whose provider access was removed loses diff access within 5 minutes (RULE-3 step 7) and immediately on the next provider 403.
- **Leakage (canary):** a fixture diff containing the string `CANARY-7f3a` must not appear in: Postgres (full dump grep, every table), outbox/change_log payloads, logs, traces, metrics labels, error reports, notification excerpts, S3 buckets when option 2 is off, browser IndexedDB and Cache Storage (Playwright inspection) after viewing; with option 2 on it appears only in the cache objects and is gone after TTL and after purge; webhook fixtures with `diff_hunk` and comment bodies leave no body in `integration_event_receipts` (hash only).
- **Hostile content:** XSS corpus (script tags, `javascript:` and `data:` links, SVG, markdown image beacons, HTML comments, CSS injection in file names, bidi controls in paths and code, zero-width characters, 10 MB single line, 100k-hunk file, invalid UTF-8, NUL bytes, header-forging lines like `+++ b/x` and `@@ -1 +1 @@` inside content) rendered through the real UI; asserts no script execution, no network request to non-allowlisted hosts, no layout break, visible markers.
- SSRF: provider base URLs and open-by-URL hosts pointing at metadata IPs, internal hostnames, redirects; all provider calls go through `safehttp` (F20 test reused).
- Rate limits and budgets: provider budget exhaustion returns `429 provider_rate_limited`; single-flight collapses 50 identical file requests into 1 provider call.
- Token handling: no token in logs (runtime canary), DB rows encrypted with aad (swap rows between users fails), unlink revokes and wipes, member removal wipes.
- Audit: `review_diff.viewed` per mode, `review_access.denied` rate limit, `review_code_access.changed` at `security` level.
- Secret scan: detectors flag sample keys, never log them, mask in UI, no false positive on the 100-line benign corpus beyond 2 %.
- IP allow-list: requests from outside the workspace allow-list are refused (including the NDJSON stream).

**Performance.** List: 200k PRs per workspace, `GET /v1/reviews` p95 <= 60 ms, counters p95 <= 20 ms, sync bootstrap contribution <= 150 KB gz for 1000 PRs. Server diff stream: 5k-line PR over 100 files, files list p95 <= 400 ms plus provider latency, first diff byte p95 <= 150 ms after provider first byte, server memory per stream <= 8 MB, 200 concurrent streams per instance. Client budgets of 9.4 in Playwright traces (60 fps, long tasks <= 50 ms, memory <= 60 MB). Mirror sync: 100 events/s sustained, p95 apply <= 80 ms excluding provider fetch. Guide job: 20k-line PR within the token budget in <= 90 s.

**Accessibility.** axe on list, PR page, dialogs; keyboard-only review (open PR, navigate files, comment, submit, merge via command menu); screen-reader announcements for submit/merge results; diagonal pattern visible with colour removed; reduced motion; 200 % zoom.

**i18n.** Pseudo-locale on every page; RTL for list and PR chrome (code stays LTR); long German strings in chips and menus; relative times.

**Migration.** 0030 up/down on empty and populated DBs; additive columns on `git_repo_links`, `git_links`, `user_integration_accounts` do not lock (CONCURRENTLY indexes); RLS enabled on all new tables; backfill job idempotent.

**Provider-specific e2e (mock servers, U39):** GitHub approve + merge queue; GitLab approve + merge when pipeline succeeds; Bitbucket Cloud approve + squash; Bitbucket Server needs-work + merge with veto; label controls hidden on Bitbucket; request-changes hidden where the capability is false.

## 12. Observability

- **Log fields** (structured): `ws`, `user`, `pr_id`, `provider`, `repo_link_id`, `integration_id`, `op` (`files|diff|threads|submit|merge|sync`), `mode`, `source` (`user|integration|shared`), `bytes`, `lines`, `duration_ms`, `provider_status`, `provider_request_id`, `rate_remaining`. **Never** paths, titles, comment text, hunks, tokens (scrubber test).
- **Metrics:** `reviews_requests_total{op,status}`, `reviews_provider_calls_total{provider,op,status}`, `reviews_provider_latency_seconds{provider,op}`, `reviews_provider_rate_remaining{integration}`, `reviews_diff_bytes_total`, `reviews_diff_truncated_total{reason}`, `reviews_guard_denied_total{reason}`, `reviews_sync_lag_seconds` (event time to mirror update), `reviews_sync_dropped_total{reason}`, `reviews_mirror_rows{state}`, `reviews_extension_untrusted_total`, `reviews_guide_jobs_total{status}`, `reviews_guide_tokens_total{dir}`, `reviews_cache_objects`, `reviews_cache_hit_ratio` (option 2), `reviews_snooze_wake_total{reason}`, `reviews_notifications_total{type,suppressed}`, UI RUM: `reviews_diff_first_paint_ms`, `reviews_diff_long_tasks`.
- **Traces:** one span per handler, child spans per provider call (attributes: provider, op, status; no URLs with paths), job spans linked to the webhook delivery id.
- **Alarms:** sync lag p95 > 120 s for 10 min; provider 5xx ratio > 20 % over 10 min per provider; `needs_reauth` accounts spike (> 10 % of linked accounts in 1 h); guard denials `account_not_linked` spike after deploy; diff stream error ratio > 2 %; guide failure ratio > 30 %; cache objects > 0 while option 2 is off (**page**: indicates a leak path); S3 objects older than 2 x TTL; DLQ depth for `reviews.*` > 0.
- **Dashboards:** Reviews health (sync lag, webhook-to-mirror, provider status and rate budget), Review usage (PRs viewed, diffs per day, merges from Draqen, snoozes), Security (denials, audit sample counts, cache), AI guides (jobs, tokens, quota stops, p95 duration).
- **Audit:** `review_code_access.changed`, `review_cache.changed`, `review_mode.changed`, sampled `review_diff.viewed`, `review_access.denied` (events section 5).

## 13. Rollout

- **Entitlement keys:** `reviews` (boolean; Free F, Pro T, Plus T, Enterprise T, Internal T; Linear does not state a plan for Diffs, Pro and above is our proposal D-F29-2) and `reviews_ai` (boolean; Plus and above; Linear Guides are on Basic and up, we place them at Plus because they consume AI credits `ai.tokens_per_month`, D-F29-2). `reviews.guides_per_month` is not a key: usage is bounded by the AI token quota.
- **Settings:** `reviews.mode` default `list`; registry rows of 06 section 29.11; `reviews.shared_token_cache` default false and instance flag `reviews.shared_cache.allowed` default false.
- **Kill switches:** instance config `reviews.enabled` (false hides every route, disables guard: all endpoints `404`, sink returns immediately; mirror rows kept); workspace: `reviews.mode=off`; repo: `code_access_enabled=false` (immediate purge); AI: `ai_allowed=false` or instance config `reviews.ai.enabled=false`; cache: `POST /cache/purge`.
- **Migration order:** F20 tables and sink (F20-U08/U12/U13) -> `0030_reviews_core` -> `0031_reviews_seed` -> catalogue merge (atoms, events) -> deploy API (sink registered, flag off) -> deploy UI -> enable per workspace. Backfill runs per repo when a team first sets a mode other than `off` (default mode `list` backfills every linked repo with `review_enabled`).
- **Rollout stages:** internal workspace `full_ai` first (dogfood on GitHub), then GitLab, then Bitbucket; provider capability flags can be switched off per provider by instance config (`reviews.provider.<kind>.enabled`) if a provider API drifts.
- **Plan note:** the shared token cache (option 2) is additionally limited to Plus and above in `16-editions-and-plans.md`; enforcement is by the instance flag and the workspace setting, plus entitlement `reviews_ai`-independent check `plan >= Plus` in `sharedcache` (RULE-58).
- **Docs to update:** `ui/admin-integrations.md` (link to reviews admin page), F20 (done: references F29), `08-keyboard-shortcuts.md`, `13-ui-pages-inventory.md`, `16-editions-and-plans.md`, `02-feature-catalog.md`, `docs/integrations/reviews.md` (U40).

## 14. DECISIONS-NEEDED

| ID | Question | Options | Default used here | Impact if wrong |
|---|---|---|---|---|
| D-F29-1 | Shortcut for Reviews: `G R` is already Roadmap (F10) | (a) `G Shift+R` Reviews, `G R` stays Roadmap; (b) move Roadmap | (a) | users coming from Linear press `G R` and land on Roadmap; trivially rebindable (`shortcuts.json`) |
| D-F29-2 | Plan placement | (a) `reviews` Pro+, `reviews_ai` Plus+; (b) `reviews` all plans incl. Free; (c) both Plus+ | (a) | commercial only; keys exist so the matrix is a data change |
| D-F29-3 | Separate atom `review.code.read` (brief listed 7 atoms) | (a) separate atom so Viewers see the list but never code; (b) fold into `review.read` | (a) | with (b) a Viewer role could never be list-only without per-role conditions |
| D-F29-4 | Developer default for `review.merge` | (a) `own_only` (merge PRs you authored); (b) not granted, only Developer lead and admins; (c) granted | (a) | permissive vs conservative; provider rights still apply either way |
| D-F29-5 | Category precedence and built-in heuristics when `.gitattributes` is silent | (a) precedence generated > agent_guidance > test > documentation > localization > assets > implementation with heuristics of RULE-25; (b) only explicit attributes (no heuristics) | (a) | `[*]` shows more often; Linear may only use explicit attributes (unverified); switchable by a setting later |
| D-F29-6 | PR visibility for author and requested reviewers when linked issues are restricted | (a) author and reviewers still see the PR (they have provider access), linked issues stay hidden; (b) hide the PR entirely | (a) | (b) is stricter but surprising (your own PR vanishes) |
| D-F29-7 | Merge from Draqen triggers workflow gates | (a) no, webhook mapping does it (RULE-16 of F20), optional `auto_close_issue`; (b) always synchronous | (a) | (b) couples merge success to Draqen workflow state |
| D-F29-8 | Highlighter stack | (a) Shiki (JS regex engine) in a worker + optional tree-sitter WASM for structural; (b) Prism/highlight.js + word diff only | ~~Revised Nov 20 after SL3: default Lezer or highlight.js-core in a worker; Shiki only after SL3b~~ **Superseded Nov 20 2026 by SL-9 (batch 16, owner-approved): (a), Shiki (JS regex engine, ES2018 target) in a worker, conditional; section 9.4 is current** | bundle sizes and fidelity; both fit behind `highlight/` interface |
| D-F29-9 | "Until re-review" wakes on | (a) re-request only; (b) re-request or new commits after my review | (a) | users may expect (b); one-line change in `snooze_wake` |
| D-F29-10 | Auto-generate guides on push | (a) on, only for non-draft PRs with a review request, within token quota; (b) on demand only | (a) | AI cost; per-repo consent and quota bound it |
| D-F29-11 | Provider rights cache for code reads | (a) 5 min per `(user, repo)`; (b) per request | (a) | up to 5 min of access after provider-side removal for diff reads (writes always hit the provider) |
| D-F29-12 | Per-user token mode for self-hosted GitLab / Bitbucket Server | (a) OAuth where available, PAT allowed per integration (`pat_allowed`); (b) OAuth only | (a) | PAT storage risk vs unusable on old servers |
| D-F29-13 | Remote images in review comments | (a) never rendered, link chip instead; (b) proxy through an image proxy with auth | (a) | private-repo screenshots do not appear inline (Linear likely shows them) |
| D-F29-14 | Project scope for settings | (a) registry `scopes` includes `project` for `reviews.*` (03 `setting_defs.scopes` allows it; chain table 3.29.1 lists W,T,R,U only and must gain `P` for these keys); (b) dedicated override table | (a) | 03 resolver must support project scope for these keys (request R5 in 06 section 29.12) |

## 15. Definition of done

- [ ] `contract/reviews.yaml` published, lint clean, conformance tests green for every operation and problem code.
- [ ] 06 section 29 tables migrated with RLS, composite FKs and indexes; EXPLAIN tests prove the two list queries and the webhook upsert use them.
- [ ] Atoms and events of the F29 addenda merged cleanly (`python3 catalogs/tools/merge.py` reports 0 open items) and every handler checks its atom.
- [ ] Mode resolution proven at workspace, team and project scope with locks and plan caps; changing a team mode changes behaviour within one sync cycle.
- [ ] Four provider adapters pass the contract suite on recorded fixtures; the **unverified** marks of 8.2 are either cleared by a live sandbox run or listed in the release notes as known risks.
- [ ] Code access opt-in per repo enforced; user's own token used for every content read; the canary leakage test passes (nothing code-shaped at rest with option 2 off).
- [ ] Merge requires `review.merge` AND provider rights; blockers and provider refusals shown with the right messages.
- [ ] Reviews list, PR page, inline threads, approve / request changes / comment, merge, labels, snooze, preferences, notifications, open-by-URL work end to end on GitHub and GitLab; Bitbucket behind capability flags.
- [ ] `.gitattributes` categories, `[*]` counts, hide test / generated / reviewed, commit filter, structural highlighting (flagged off by default), stacks, risk score, on-behalf-of attribution, preview links working per the rules.
- [ ] AI guide and risk pass behind `reviews_ai`, token budget and consent enforced, nothing logged.
- [ ] Performance budgets of 9.4 and 11 met in CI; first-load bundle unchanged; the route chunk within budget.
- [ ] Security suite green (IDOR, tenant, roles x endpoints, XSS corpus, SSRF, open redirect, token handling, audit); legal/privacy note shown on enabling and documented.
- [ ] i18n, a11y (axe, keyboard-only), responsive and offline behaviours verified; `docs/integrations/reviews.md` written.
- [ ] `tools/work-units/build.py` reports 0 problems; shortcuts, plan rows, feature catalog and UI inventory updated.

### Amendment (Modern web guidance audit, Nov 19): diff rendering sanitisation
The diff viewer (`CodeDiffView`) renders line content, file names and hunk headers as text nodes only; provider markdown goes through `platform/sanitize` (F26-U42). Test unit: F29-U41.


## Round 3 alignment (batch 20)

`reviews.audit_diff_views = all` no longer writes one chained audit row per view (DEC-2): views are counted in `review_diff_views` (`data-model/06` 12.2) and only `sampled` writes audit rows. Section 29 of the data model is now in `data-model/06c-code-reviews.md`.
