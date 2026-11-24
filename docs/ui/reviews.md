# UI: Reviews (list, PR page, issue PR panel, settings) (draft v0.1, F29)

Tier: P, after first release (default, owner may change); see `README-ui-set.md` section 1b.

Status: draft from the Nov 18 owner decisions and Linear's `diffs` and `code-and-reviews` docs. Related: `features/F29-code-reviews.md` (contract, rules, work units), `ui/issue-detail.md` (panel), `ui/shell.md` (sidebar, command menu), `ui/admin-integrations.md` (Git), `ui/preferences.md`, `design-system.md` (5.36 text diff viewer; 5.37 code diff viewer requested by F29), `08-keyboard-shortcuts.md` (section "Code reviews - F29"), ADR-012.

## 1. Purpose, roles, modes
Keep code review next to the issues it belongs to. Three levels per team and per project (`reviews.mode`): **list** (A: Reviews list and richer PR panel, metadata only), **full** (B: in-app diff review, comments, approve / request changes, merge), **full_ai** (C: Guide tab and risk score). Roles: Developer, Developer lead, QA (read and comment), Viewer (list only), Owner, Admin. Customers, guests and support roles never see these pages (sidebar item absent, routes answer 404). Provider access is a second key: diffs and writes use the viewer's own linked provider account.

Mode matrix (what appears):
| Element | off | list | full | full_ai |
|---|---|---|---|---|
| Sidebar "Reviews" + badge | no | yes | yes | yes |
| Issue panel: plain git links | yes | replaced by rich PR rows | rich | rich |
| PR page Overview | no | yes (no diff) | yes | yes |
| Files tab, threads, submit, merge | no | no ("Open in provider") | yes (repo opt-in + linked account) | yes |
| Guide tab, AI risk | no | no | no | yes |

## 2. Reviews list (`/reviews`)
Layout: left sidebar item "Reviews" (icon, badge = `counters.to_review`); main pane has a header (title, tab strip, toolbar) and a virtualised list.
- **Tabs:** `Created` and `To review` (`1` / `2`); reorderable by drag (stored in `review_preferences.tab_order`); each tab remembers its own display options.
- **Toolbar:** Filter (`F`: status, author, repository, team, project, size, priority, checks, provider labels, snoozed), Display options (`Shift+V`: grouping and sub-grouping by status, author, repository, team, project, size, priority, checks; ordering; show draft; show closed/merged; fields: repository, failed checks, preview links; team review requests: show in list, count in badge), search (`Mod+F`).
- **Groups:** header with chevron, count and name; right-click: "Pin to bottom" / "Unpin" (done or merged groups); collapsed state kept per tab.
- **Row (`--dq-row-h`, 32 px compact / 40 px comfortable, design-system 2.8):** state icon (open, draft, merged, closed), title, `#number`, repository, up to 2 provider labels (+N), size chip (`XS..XL`; `[*]` when implementation differs from total, tooltip with total lines), review state chip (Changes requested, Review requested, Approved), checks dot (red shows failed check names on hover), risk chip (Low / Typical / High / Very high risk), preview-link icons, author avatar (and agent badge when on behalf of an agent), reviewer avatars, last activity. Unread dot until opened. Snoozed rows (only when shown) have a clock and wake text.
- **Actions per row:** Enter open, `H` snooze menu (1 h, 4 h, tomorrow, next week, custom, until new comment, until re-review), `Shift+O` open in provider, context menu (copy link, copy branch, mark seen, unsnooze).
- **Empty states:** `To review`: "Nothing waiting for you"; `Created`: "You have no open pull requests" with link to connect GitHub/GitLab/Bitbucket account when the handle is unknown (`AccountLinkBanner`); filtered: "No pull requests match" with Clear filters.
- **Data:** server-first in the first release (RTK Query, `GET /v1/reviews`; no `review_*` sync adapters); `participating` / `all` tabs for managers.

## 3. PR page (`/review/:id`)
Header (sticky): back to list, provider icon, title, `#number`, repository, `head -> base` branches (copy), state chip, **Draft** chip with "Ready for review" button (author), checks summary (click scrolls to checks), risk chip (+ "N areas" pill in narrow widths), stack bar, reviewer avatars with status, actions: Submit review (`S`), Merge (button, hidden for roles without `review.merge`), "..." menu (Open in provider `Shift+O`, Copy link, Labels, Resync, Snooze). Tabs `Overview`, `Files`, `Guide` (`1/2/3`). Banners (stacked, dismissible per session): mode is `list` ("Diffs are not enabled for this team"), code access off ("Code access is not enabled for this repository", CTA for admins), account not linked ("Connect GitHub to review code in Draqen", CTA), account needs reauth, head moved ("New commits arrived", Reload).

### 3.1 Overview tab
Two columns: left = description (plain text and sanitised markdown, first 8 KB, "Open in provider" for the rest; extension blocks hidden), conversation (provider PR comments and reviews with `on behalf of` agent badges, loaded live; no images), right sidebar = Reviewers (user and team rows with status and "re-request" is provider-only), Checks (<= 10, failed first), Labels (chips, plus button opens `LabelPicker` with search over provider labels), Linked issues (identifier, title, status; only visible issues), Preview links, **Risk** (overall level with explanations; area tree ordered high to low, hover shows explanation, reporter and time, "stale: for abc123" greyed when the score targets an older head), Size (`impl +A -D`, files; `[*]` tooltip with total), Stack (members and position), Merge status (mergeable, blocked reasons, queue position).

### 3.2 Files tab
- **Left:** `FileTree` (toggle `T`): grouping `File type` (implementation, test, documentation, generated, agent guidance, localization, assets) or `Directory`; per file: status icon, name, `+a -d`, thread count (unresolved dot), viewed check; test and generated groups collapsed and dimmed; filter box.
- **Toolbar:** Unified / Split (`Mod+B`), Structural highlight switch, Hide test, Hide generated, Hide reviewed, Commit filter (`CommitFilter`: "All changes" or pick one commit or a contiguous range; shows banner "Showing commit abc123"), Expand all / Collapse all, counts `+A -D [*] in N files`.
- **Main:** one virtual scroller (`CodeDiffView`, spec F29 9.4): sticky file headers with path, rename arrows, `Viewed` checkbox (`V`), file menu (Copy path, Open in provider at line, Expand all context), hunks with collapsed regions, inline threads, gutter "+" for new comments. Special file states: Binary (size/type), Minified (skipped), Generated (collapsed, "Load diff"), Large ("Load diff (N lines)"), Too large ("Open in provider"), LFS pointer, Submodule (shas), Unparseable (escaped raw view). Bidi/zero-width markers and the secret warning mask (click to reveal) appear inline.
- **Threads:** new thread composer below the row; replies; reactions picker (provider's emoji set); resolve / unresolve; edit and delete own; outdated badge; suggestion blocks where supported; `N` / `P` jump between unresolved threads.
- **Submit bar:** pending comments counter "3 pending comments" with Submit review (`S`): Comment / Approve / Request changes; Approve and Request changes disabled on your own PR with the reason; errors map to codes (`head_moved`, `provider_forbidden`).
- **Merge dialog:** method radios (Squash and merge default, Rebase and merge, Create merge commit; none preselected when your preference is "Choose for each pull request"), commit title and message (squash, merge commit), delete branch, queue / auto-merge variants, blockers with reasons, stack warning "Also merges N pull requests below" (native stacks), progress after submit.

### 3.3 Guide tab (`full_ai`)
Header: status (generated at, model, head sha), Regenerate (1 per head per 10 min), stale banner when the head moved. Body: sections ordered core, supporting, test, generated or mechanical; each with title, summary, "Why this change", file chips (click = jump to `Files` at the range), and an inline mini diff of the referenced hunks (read from the same diff stream, never stored). Display options: Hide test diffs (collapsed until expanded), Hide generated, Hide reviewed. States: none ("Generate guide"), queued, running, failed (quota: "AI allowance used up", too large: "This pull request is too large for a guide"), disabled (consent missing: "Ask an admin to allow AI on this repository").

## 4. Issue detail: Pull requests panel
Replaces the PR rows of the F20 git panel when mode >= `list` (branches and commits stay in the F20 section). Row: state icon, title, repo `#n`, review chip, checks chip, size with `[*]`, labels (max 2), reviewer avatars, risk chip, preview buttons ("Preview"), stack badge, "..." (Open in provider, Copy link, Snooze for me). Click opens `/review/:id` when `open_in_draqen`, else the provider. Multiple PRs: grouped open first, merged collapsed. No spinner (sync store).

## 5. Open-by-URL
`https://<draqen-host>/r/{provider}/{path}`: spinner-free interstitial that resolves server-side and redirects; if the user is not signed in, sign-in then continue; unknown or inaccessible shows "We couldn't find this pull request in your workspace" with "Open in {provider}" and "Go to Reviews". The list header has "Open pull request by URL" (paste a provider URL: parsed locally, resolved by `GET /r/...`).

## 6. Keyboard
Documented in `08-keyboard-shortcuts.md` (section "Code reviews - F29"). Scopes: `reviews-list`, `review-pr`, `review-diff`, `review-composer`. Command menu actions: "Go to Reviews", "Open review by number", "Submit review", "Merge pull request", "Snooze review", "Toggle split view", "Copy PR link", "Open PR in provider".

## 7. Realtime
There is no dedicated push channel (F17 RULE-42 allows only `inbox`, `issue:<id>`, `thread:<type>:<id>`): while the PR page is open it listens to the linked issue channel and polls; changes to files list, threads, reviewers, checks and merge info arrive as sync deltas and the page shows an unobtrusive "Updated" toast. List: sync store deltas (`review_pr`), poll cadence per ADR-012. Events listened to (invalidation only): `review_pr.synced`, `review_comment.created`, `review_thread.resolution_changed`, `review_pr.merge_requested`, `review_snooze.*`.

## 8. Admin: Code reviews (`/admin/reviews`, `/admin/teams/:id/reviews`, `/projects/:id/settings/reviews`)
- **Workspace page** (`workspace.settings.edit` + `review.code_access.manage`): default mode segmented control (Off, Reviews list, Full code review, Full + AI guides) with plan cap tooltips; plain-language table of what each mode includes; list of overrides ("3 teams, 1 project differ").
- **Repositories table:** repo, provider, team, hook status, Code access (switch with confirm dialog "Allow Draqen to show code from this repository to people who have access to it on {provider}? Code is read with each person's own account and is not stored." + legal note + checkbox), AI guides consent (separate switch, own confirm: "Allow sending code excerpts to {AI provider} to generate guides"), merge from Draqen switch, secret-scan override, category overrides editor, trusted extension authors, last `.gitattributes` fetch with "Refresh now". Disabling shows consequences (cache and guides purged, open PR pages lose the Files tab).
- **Shared token cache panel** (only when the instance allows): switch, TTL, warning text about Draqen-side authorisation and stored copies, "Purge cache now".
- **Team and project pages:** `ReviewModeSetting` with inherited value and source, lock icon when set above, plan cap; saving needs `review.manage` at that scope.
- **Egress IPs:** list shown for provider-side IP allow-lists (GitHub organisations).
- States: loading, empty (no repos linked: link to Integrations), forbidden (read-only), error.

## 9. Personal: Preferences > Code reviews (`/preferences/code-reviews`)
Sections: **Enable code reviews** toggle (hides the sidebar item when off), **Connected accounts** (per git integration: Connect, status, handle, Reconnect, Disconnect; PAT field when the integration allows it), **Pull requests** (merge strategy: Squash and merge (default), Rebase and merge, Create merge commit, Choose for each pull request; auto-convert draft PRs; open PR links in Draqen or the provider), **Diff** (default layout, structural highlight, hide test / generated / reviewed defaults), **Code theme** (light and dark theme pickers with live preview, font size, line height, "Use theme background", "Show diagonal lines" where supported), **Notifications** (Comments & reviews: All / Exclude bots / None; Review requests; Team review requests (teams of 10 or fewer; needs Review requests on); Checks & merge queue). Optimistic saves with `expected_version`.

## 10. States
Loading skeleton only on first load of a PR page or a file; empty and error per region; forbidden: sidebar item absent and 404; offline: list readable, PR page shows "You are offline", writes disabled; provider unavailable: banner with retry and "Open in provider"; rate limited: "The provider is rate limiting requests, retry in N s".

## 11. Responsive
Desktop three columns (tree, diff, sidebar in Overview); below 1000 px the tree is a drawer and the Overview sidebar moves under the header; below 900 px split view is disabled; phone: list two-line rows, PR page stacked, diffs unified with horizontal scroll, composer and submit reachable (bottom sheet), touch targets 44 px.

**Phone acceptance for `/review/:id` (batch 27; proposal awaiting owner; checked in the mock mobile pass and in F29 e2e):** at 390 x 844 px: (1) no horizontal page scroll; only diff hunks scroll horizontally; (2) the header shows title, status chip and one primary action, the rest in an overflow menu; (3) tabs Overview, Files, Guide scroll horizontally and keep 44 px targets; (4) the file tree opens as a drawer with focus trap; (5) diffs are unified only (split disabled below 900 px), sticky file header, tap on a line opens the comment composer as a bottom sheet; (6) Approve, Request changes and Comment submit stay reachable above the keyboard (visual viewport aware); (7) axe 0 serious, INP under 200 ms on a mid-range phone profile, no layout shift when diffs load. Acceptance owner: F29 UI units; evidence: Playwright mobile project screenshots plus one manual check on a real phone.

## 12. i18n and a11y
Keys in `features/F29-code-reviews.md` section 9.8 (`reviews.*`). Rows and tabs have text equivalents for every colour; diffs use `+`/`-` and optional diagonal patterns; all actions reachable by keyboard and command menu; live regions announce submit and merge results; axe clean; reduced motion respected.

## 13. Analytics events (ids and counts only, never paths, titles or branch names)
`reviews.list_viewed {tab, group_by}`, `reviews.pr_opened {mode, source: list|issue|url}`, `reviews.diff_layout_changed`, `reviews.files_loaded {file_count, ms}`, `reviews.thread_started`, `reviews.review_submitted {event}`, `reviews.merge_attempted {method, outcome}`, `reviews.snoozed {mode}`, `reviews.guide_opened`, `reviews.account_linked {provider}`.

## 14. Open questions
Recorded as D-F29-1..14 in F29 section 14 with the defaults used here.

**Data access:** `ui/data-access.md`. This page differs: Review data is server-first in the first release (RTK Query; no `review_*` sync adapters): `GET /v1/reviews` for the tabs, files, threads and diffs on demand; Issue (linked) is read from the local set. Mutations: review comments, resolve and merge request are online.
