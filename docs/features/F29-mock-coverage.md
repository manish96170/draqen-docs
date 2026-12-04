# F29 mock coverage

Audit of the Draqen mock UI (`draqen-mock-ui`) against every row of the F29 Linear feature map (section 1.3) and the owner-requested items. Status: **done** = behaves as the spec row describes in the mock; **partial** = built with a stated limit; **missing** = absent. "Before" is the mock as found at the start of this pass, "after" is now. Checks at the time of that pass (a historic snapshot; the mock now has 303 unit tests on `origin/main`, 189 before the issue-menu work; re-run by the Stage 1 alignment report on Dec 4 2026): `npm run check` (52 unit tests), `npm run smoke:reviews` (82 checks), `npm run smoke:a11y:reviews` (axe, 0 serious/critical), see REVIEW.md.

**Totals (61 rows):** before 10 done / 37 partial / 14 missing; after 58 done / 3 partial / 0 missing.

**Reading rule (Stage 1 review, Dec 4 2026):** every row is mock evidence only. "done" means the mock shows the behaviour; it is not an approved requirement and a mock interaction never overrides `features/F29-code-reviews.md` or `ui/reviews.md`.

Out of scope per F29 1.3 ("Not implemented"): coding sessions, signed commits, Graphite, branch-copy status move, custom coding tools.

## A. F29 section 1.3 feature map

| Item | F29 section / rule | Mock location | Before | After | Notes |
|---|---|---|---|---|---|
| Reviews sidebar section, `G Shift+R`, `O R` | §9.1, 9.6 | src/shell/Sidebar.jsx, navModel.js, store/useReviewBadge.js | partial | done | Item and keys existed; badge (`counters.to_review`) added, hidden when "Show Reviews" is off in prefs. |
| Created / To review tabs, reorder | §4, 9; `tab_order` | /reviews (src/pages/reviews), ui-kit/ReviewDisplayMenu, store/useReviewList.js | partial | done | Order edited with SortableList (drag or Alt+Up/Down) in Display, persisted. |
| Group / sub-group / sort / filter, pin group, show draft/closed, extra fields | RULE-11..16 | /reviews (src/pages/reviews), ReviewDisplayMenu, reviewList.js | partial | done | 11 group keys incl. review state, checks, project, label; one sub-group level; pin via right-click; per-tab display options. |
| Snooze (period, until new comment, until re-review) | RULE-17..20 | ui-kit/SnoozeMenu, store/useReviews.js | partial | done | 1 h, 4 h, tomorrow, next week, date (<= 90 d), comment, re-review; wake text on row. No wake sweep/job: comment/re-review snoozes stay until cleared. |
| Team review requests setting | RULE-21 | ReviewDisplayMenu, store/reviewQueries.js, data/review/enrich.js | missing | done | List/badge toggles; only teams of <= 10 count; 24-person team shown on PR only. |
| PR page: Overview, Files, Guide | §9.1 | /review/:id (src/pages/review-detail) | done | done | Guide only in full_ai, Files/Guide need Plus; mode `list` shows Overview only. |
| Unified / split, `Mod+B` | §9.4 | /review/:id (src/pages/review-detail), ui-kit/DiffToolbar, DiffViewer | done | done | Toolbar buttons added next to the key; <900 px fallback not built. |
| Inline threads, reactions, approve, request changes, comment, merge | §4, 7 RULE-32 | /review/:id (src/pages/review-detail), ui-kit/ReviewThread, ReviewSubmitBar, MergeControl | partial | done | Request changes now needs a summary (RULE-32). Pending-comment batching and edit/delete of own comments not built. |
| Merge strategy preference | RULE-29 | ui-kit/MergeControl, MergeDialog | partial | done | Allowed methods per repo, fallback notice, "choose each time" dialog, commit title/message, delete branch. |
| Commit-by-commit filter | RULE-33 | ui-kit/CommitFilter | partial | done | One commit or contiguous range, banner, commenting off in commit mode except GitHub. |
| Structural highlighting | §9.4 | ui-kit/DiffViewer/structural.js, DiffToolbar | missing | partial | Word-level LCS highlight of changed tokens (the documented fallback). No tree-sitter, no moved-block detection. |
| Hide test / generated / reviewed | RULE-27 | ui-kit/DiffToolbar, DiffFileTree | partial | done | Toolbar switches plus per-category chips for all 7 categories. |
| `.gitattributes` categories | RULE-22..25 | ui-kit/AttrRules, /admin/reviews (src/pages/admin-repos) | partial | done | Parser + glob + precedence + heuristics, unit-tested. Single file; nested files and depth/size caps not modelled. |
| Implementation vs total counts with `[*]` | RULE-26 | ui-kit/SizeChip | partial | done | `[*]` only when they differ, focusable, tooltip with both numbers; `+A -D [*] in N files` in toolbar and sidebar. Size buckets match RULE-15. |
| GitHub labels edit and filter | RULE-30, 14 | ui-kit/ProviderLabels, /review/:id (src/pages/review-detail) | partial | done | Search over provider labels, optimistic; Bitbucket unsupported note. Max-20-per-call not modelled. |
| Preview links on the issue | RULE-41 | ui-kit/PreviewLinks, PullRequestCard, issue Pull requests tab | partial | done | https only, host shown, up to 2 in list, all on PR and issue card. |
| Risk score with areas | RULE-37..40 | ui-kit/RiskScore | partial | done | Areas ordered by level, explanations, reporter/time, stale note. No override flag UI. |
| "On behalf of" agent attribution | RULE-42 | ui-kit/AgentBadge | partial | done | Known agents (claude, codex, draqen...) + model tooltip on list, header and thread comments. |
| Guides (AI guided review) | §3.3, 8.8 | ui-kit/GuideStatus, /review/:id (src/pages/review-detail) | partial | done | Statuses none/running/ready/stale/quota/too large/consent, Regenerate cooldown, repo AI consent. Guide text is static. |
| Stacked PRs native and inferred | RULE-35, 36 | ui-kit/StackBar | partial | done | Native vs inferred badge, merge-affects-N message, inferred base warning; merge dialog repeats it. |
| Open GitHub PR URL (`/r/{provider}/{path}`) | §4.2, RULE-44 | ui-kit/OpenByUrlDialog, /reviews (src/pages/reviews) | missing | partial | Dialog parses github/gitlab(subgroups)/bitbucket and resolves locally. The `/r/*` interstitial route itself is not built. |
| Auto-convert draft PRs | RULE-31 | /preferences/code-reviews (src/pages/preferences-code), /review/:id (src/pages/review-detail) | partial | done | Pref plus draft banner and Ready for review button. No job simulating the conversion. |
| Code theme (light/dark, size, line height, colour-blind, theme bg, diagonal) | §9.5 | ui-kit/CodeThemePicker, DiffViewer | partial | done | Colour-blind-safe themes, font 10-20, line height 100-200 (drives row height), theme background and diagonal only where a theme supports them. |
| Review notifications | §5, RULE-45 | /preferences/code-reviews (src/pages/preferences-code), /inbox, ui-kit/ReviewNotifSettings | partial | done | See owner rows below. |

## B. Owner-requested items

| Item | F29 section / rule | Mock location | Before | After | Notes |
|---|---|---|---|---|---|
| List tabs Created/To review, reorderable | §2 | /reviews (src/pages/reviews) | partial | done | Same as map row. |
| Grouping and sub-grouping | RULE-13 | /reviews (src/pages/reviews) | partial | done | Before: 6 keys, no sub-group. |
| Sorting | §2 | /reviews (src/pages/reviews) | partial | done | Last activity, created, size, risk, priority, title. |
| Filtering (status, author, repo, team, project, size, priority, checks, review state, label) | RULE-14 | /reviews (src/pages/reviews) | partial | done | FilterBuilder; empty state with Clear filters. |
| Pin group to bottom | RULE-13 | /reviews (src/pages/reviews), ReviewGroup | missing | done | Right-click (Shift+F10) Pin/Unpin, collapse per tab. |
| Show draft / closed | RULE-12 | /reviews (src/pages/reviews) | done | done | Per tab; plus Show snoozed. |
| Extra fields (repository, failed checks, preview links) | RULE-16 | /reviews (src/pages/reviews), PullRequestCard | missing | done |  |
| Snooze period / until new comment / until re-review | RULE-17..19 | ui-kit/SnoozeMenu | partial | done |  |
| Team review request toggles (list, badge) | RULE-21 | ReviewDisplayMenu, usePrefs | missing | done | Badge toggle disabled while list toggle is off. |
| Badge counting | RULE-16 | store/reviewQueries.js badgeCount | missing | done | Open, non-draft, non-snoozed, requested of me; unit-tested. |
| PR page Overview / Files / Guide tabs | §9.1 | /review/:id (src/pages/review-detail) | done | done |  |
| Unified / split (`Mod+B`) | §9.4 | /review/:id (src/pages/review-detail) | done | done |  |
| Inline threads with reactions and replies | §9.4 | ui-kit/ReviewThread | done | done | Reactions and replies persisted in mock state; resolve/reopen. (Stage 1 review, Dec 4 2026: the original text said `localStorage`; the mock no longer uses `localStorage`, `src/store/kv.js` is an in-memory map hydrated once, `src/noLocalStorage.test.js` guards it, F26 RULE-1. The behaviour is mock-only evidence, not a requirement.) |
| Approve / request changes / comment | RULE-32 | ui-kit/ReviewSubmitBar | partial | done | Own-PR block, summary required for request changes, unlinked account blocks writes. |
| Merge with strategy picker | RULE-29 | ui-kit/MergeControl | done | done |  |
| Merge gating: permission and provider rights | RULE-3, 43, 63 | ReviewActions, useReviewGate.js | partial | done | review.merge, linked account, repo "merge from Draqen", provider read-only role, checks, changes requested, draft. |
| Commit-by-commit filter | RULE-33 | ui-kit/CommitFilter | partial | done |  |
| Structural highlighting toggle | §9.4 | DiffToolbar | missing | partial | Fallback algorithm only. |
| Hide tests / generated / reviewed | RULE-27 | DiffToolbar | done | done |  |
| File-type grouping by review category (7 categories) | §9.1 Files | ui-kit/DiffFileTree | missing | done | Group by file type or directory; test and generated collapsed and dimmed; unresolved thread counts. |
| Mock `.gitattributes` rule set editable in repo settings | RULE-23, 24, §8 | /admin/reviews (src/pages/admin-repos), ui-kit/AttrRules | missing | done | Edit, live preview, reset; saving re-categorises Files tab; last fetch + Refresh now. |
| Implementation vs total lines, `[*]` hover | RULE-26 | ui-kit/SizeChip | partial | done |  |
| Labels edit and filter | RULE-30 | ProviderLabels | partial | done |  |
| Preview links on PR and issue | RULE-41 | PreviewLinks | partial | done |  |
| Risk score with area tree | RULE-39 | RiskScore | partial | done |  |
| "On behalf of" agent badges | RULE-42 | AgentBadge | partial | done |  |
| Merge queue state and removal notifications | §1.2, RULE-45 | PullRequestCard, MergeControl/QueueState, data/review/notifs.js | missing | done | Queued (position, remove), removed (banner, chip, inbox review_checks row), queue-only repos read "Add to merge queue". |
| Stacked PR bar (native vs inferred, merge affects N) | RULE-35, 36 | StackBar | partial | done |  |
| AI Guide tab with level gating | §1.1 | GuideStatus, EntitlementLock, usePrMode | partial | done | off/list/full/full_ai and plan caps. |
| Open-by-URL host swap dialog | §4.2 | OpenByUrlDialog | missing | done | Shows `/r/{provider}/{owner}/{repo}/pull/{n}`; neutral not-found. |
| Review notification settings in Preferences | §5, RULE-45 | /preferences/code-reviews (src/pages/preferences-code) | partial | done | Comments & reviews all/exclude bots/none, review requests, team requests (<=10, needs requests), checks & merge queue. |
| Review notification types in Inbox (review_request, review_activity, review_checks) | §5 | /inbox (src/pages/inbox), data/review/notifs.js | missing | done | 10 seeded rows, type chips, filtered by the personal switches; rows open the PR. |
| Code theme settings | §9.5 | /preferences/code-reviews (src/pages/preferences-code) | partial | done |  |
| Auto-convert drafts | RULE-31 | /preferences/code-reviews (src/pages/preferences-code) | partial | done |  |
| Code access model: repo opt-in | RULE-3, 50, 59 | /admin/reviews (src/pages/admin-repos), ui-kit/ConsentDialog | done | done | Now with acknowledgement dialog, consequences text, AI consent, merge-from-Draqen, egress IPs. |
| "Uses your own provider token" status per user, connect / disconnect | §8.4, RULE-51 | /admin/reviews (src/pages/admin-repos), /preferences/code-reviews (src/pages/preferences-code), ui-kit/AccountStatusRow | missing | done | Active / needs reconnect / not connected per person; only the signed-in person can change theirs; unlinked/expired accounts gate Files and writes. |
| Shared-token cache switch disabled with "later" note | RULE-58 | /admin/reviews (src/pages/admin-repos) | done | done |  |

## Known remaining gaps

- `/r/*` interstitial route (only the dialog exists); tree-sitter structural highlighting and moved blocks; snooze wake sweep, auto-convert job and queue processing are static or click-driven, not time-driven.
- Keyboard chords `1/2`, `1/2/3`, `T`, `S`, `H`, `N/P`, `] [`, `X` from the F29 table are still not bound (see REVIEW.md).
- New review UI strings are English only (no es/fr).
- Pending-comment batching, edit/delete of own comments, outdated threads, hunk collapse and large/minified/LFS file states are not modelled.

## New ui-kit components

`AttrRules`, `CommitFilter` (+`CommitBanner`), `DiffToolbar`, `ProviderLabels`, `PreviewLinks`, `AgentBadge`, `SnoozeMenu`, `ReviewDisplayMenu`, `OpenByUrlDialog`, `AccountStatusRow`, `ReviewNotifSettings`, `GuideStatus`, `ConsentDialog`. Extended: `DiffFileTree`, `DiffViewer`, `MergeControl` (+`MergeDialog`, `QueueState`), `PullRequestCard`, `RiskScore`, `StackBar`, `SizeChip`, `CodeThemePicker`, `ReviewThread`, `TreeView`, `ReviewSubmitBar`.
