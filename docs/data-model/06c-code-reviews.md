# Data model: 06c code reviews (section 29)

Split out of `06-automation-integrations-platform.md` in round 3 (DEC-4, mechanical, no content change). Section numbers, table names, migration tags and the domain key `06` are unchanged; the DB explorer still shows these tables under domain 06. The generated DDL of all 06 files is `db/ddl/06-automation-integrations-platform.sql`.

## 29. Code reviews (F29, Nov 18): PR mirror, reviewers, user state, preferences, repo settings, guides, cache index

Source: `features/F29-code-reviews.md` (owner decisions of Nov 18: three levels A list / B full diff review / C AI guided, selectable per team and project by settings key `reviews.mode`; providers GitHub, GitLab, Bitbucket; opt-in code access per repository; diffs read with the user's own provider token; **no file or diff content in this database**). Tag shorthand of section 0 applies (`STD`, `RLS-STD`, `ACTOR`). All tables are tenant tables; composite FKs `(workspace_id, id)`.

### 29.1 Overview and ownership
| Table | Purpose | Retention |
|---|---|---|
| `git_pull_requests` | metadata mirror of provider PRs/MRs of linked repos (no code, no comment bodies) | closed/merged: purged 12 months after `closed_at` (`retention_targets.review_pr_mirror`) |
| `git_pr_reviewers` | requested and submitted reviewers per PR (users and teams), derived team members | with the PR |
| `review_threads_sync` | pointers to provider review threads (ids, path, line, flags); **no bodies** | with the PR |
| `review_user_state` | per user and PR: last seen, snooze, reviewed-file marks | with the PR; deleted on member removal |
| `review_preferences` | personal settings (merge strategy, theme, notifications, list display) | until member removal |
| `repo_review_settings` | per linked repo: category overrides, compiled `.gitattributes` rules, AI consent, trusted extension authors | with the repo link |
| `review_guides` | AI guide prose per PR head sha (no code lines) | 30 days after PR close (`retention_targets.review_guides`) |
| `review_cache_entries` | index of shared-token-cache objects (option 2, normally empty) | row deleted at `expires_at` by `reviews.sweep_cache` |

`git_links` (6.3) stays the per-issue link and gets `pull_request_id` (29.10). Mode is **not** a column of its own settings: it is the registry key `reviews.mode` (29.11); `git_pull_requests.effective_mode` is its cached resolution.

### 29.2 `git_pull_requests`
**Tier:** later

```sql
CREATE TABLE git_pull_requests (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  integration_id uuid NOT NULL,                       -- composite FK integrations
  repo_link_id uuid NOT NULL,                         -- composite FK git_repo_links ON DELETE CASCADE
  provider text NOT NULL CHECK (provider IN ('github','gitlab','bitbucket','bitbucket_server')),
  provider_repo_id text NOT NULL,
  repo_full_name text NOT NULL,
  number bigint NOT NULL,                             -- PR number / MR iid / PR id
  external_id text NULL,                              -- provider global id (GitHub node id), for GraphQL
  url text NOT NULL CHECK (url ~ '^https://'),
  title text NOT NULL CHECK (char_length(title) <= 300),
  author_external text NULL, author_user_id uuid NULL,  -- user via user_integration_accounts
  author_is_bot boolean NOT NULL DEFAULT false,
  state text NOT NULL CHECK (state IN ('open','merged','closed')),
  draft boolean NOT NULL DEFAULT false,
  head_branch text NULL, base_branch text NULL, head_sha text NULL, base_sha text NULL,
  review_state text NOT NULL DEFAULT 'none' CHECK (review_state IN ('none','review_requested','approved','changes_requested')),
  approvals_count int NOT NULL DEFAULT 0, approvals_required int NULL,
  checks_state text NOT NULL DEFAULT 'none' CHECK (checks_state IN ('none','pending','success','failure','neutral')),
  checks_summary jsonb NULL,                          -- {v:1,total,passed,failed,items[<=10]} <= 2 KB (same shape as git_links)
  merge_state text NOT NULL DEFAULT 'unknown' CHECK (merge_state IN ('unknown','mergeable','blocked','conflicting','behind','queued','merged')),
  merge_queue_position int NULL,
  total_additions int NOT NULL DEFAULT 0, total_deletions int NOT NULL DEFAULT 0, total_files int NOT NULL DEFAULT 0,
  impl_additions int NOT NULL DEFAULT 0, impl_deletions int NOT NULL DEFAULT 0, impl_files int NOT NULL DEFAULT 0,
  counts_status text NOT NULL DEFAULT 'provider_totals' CHECK (counts_status IN ('provider_totals','computed','partial')),
  counts_head_sha text NULL,                          -- head the impl counts were computed for
  size_bucket smallint NOT NULL DEFAULT 0 CHECK (size_bucket BETWEEN 0 AND 4),   -- 0 xs .. 4 xl (F29 RULE-15)
  labels text[] NOT NULL DEFAULT '{}' CHECK (cardinality(labels) <= 50),
  labels_lc text[] NOT NULL DEFAULT '{}',             -- lower(labels), maintained by trigger trg_gpr_labels_lc
  stack_id uuid NULL, stack_parent_pr_id uuid NULL, stack_position smallint NULL,
  stack_kind text NULL CHECK (stack_kind IN ('native','inferred')),
  risk_level smallint NULL CHECK (risk_level BETWEEN 1 AND 4),
  risk jsonb NULL,                                    -- {v:1, sha?, override, explanations[], areas[{name,level,explanation}], reporter, reported_at}; <= 4 KB
  risk_reporter text NULL, risk_updated_at timestamptz NULL,
  preview_links jsonb NOT NULL DEFAULT '[]',          -- [{url,label,source}] <= 10, https only
  agent jsonb NULL,                                   -- {agent, model} from an onBehalfOf plugin on the PR description
  primary_issue_id uuid NULL,                         -- composite FK issues ON DELETE SET NULL
  team_id uuid NOT NULL,                              -- = repo link team
  project_id uuid NULL,                               -- project of the primary issue
  restricted_level_ids uuid[] NOT NULL DEFAULT '{}',  -- security levels of linked issues (S1 predicate)
  effective_mode text NOT NULL DEFAULT 'list' CHECK (effective_mode IN ('off','list','full','full_ai')),
  opened_at timestamptz NULL, merged_at timestamptz NULL, closed_at timestamptz NULL,
  head_pushed_at timestamptz NULL,
  last_event_at timestamptz NOT NULL DEFAULT now(),   -- provider event time of the last applied event (ordering guard)
  last_synced_at timestamptz NULL, sync_error text NULL CHECK (sync_error IN ('gone','forbidden','rate_limited')),
  version int NOT NULL DEFAULT 1,
  deleted_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (integration_id, provider_repo_id, number)
);
-- RLS-STD; trigger set_updated_at; trigger trg_gpr_labels_lc (labels_lc := lower of each label)
CREATE INDEX ix_gpr_author_state ON git_pull_requests (workspace_id, author_user_id, state, last_event_at DESC, id DESC) WHERE deleted_at IS NULL AND author_user_id IS NOT NULL;       -- Created tab
CREATE INDEX ix_gpr_team_state   ON git_pull_requests (workspace_id, team_id, state, last_event_at DESC) WHERE deleted_at IS NULL;                                                 -- team list, 'all' tab
CREATE INDEX ix_gpr_repo_state   ON git_pull_requests (workspace_id, repo_link_id, state, last_event_at DESC) WHERE deleted_at IS NULL;                                            -- repo filter, backfill, purge
CREATE INDEX ix_gpr_issue        ON git_pull_requests (workspace_id, primary_issue_id) WHERE primary_issue_id IS NOT NULL;                                                          -- panel, mode recompute
CREATE INDEX ix_gpr_project      ON git_pull_requests (workspace_id, project_id, state) WHERE project_id IS NOT NULL AND deleted_at IS NULL;
CREATE INDEX ix_gpr_labels       ON git_pull_requests USING gin (labels_lc);
CREATE INDEX ix_gpr_head         ON git_pull_requests (integration_id, provider_repo_id, head_sha);                                                                                 -- checks and status events keyed by sha
CREATE INDEX ix_gpr_stack        ON git_pull_requests (workspace_id, stack_id) WHERE stack_id IS NOT NULL;
CREATE INDEX ix_gpr_poll         ON git_pull_requests (repo_link_id, last_synced_at) WHERE state = 'open' AND deleted_at IS NULL;                                                   -- poll fallback
CREATE INDEX ix_gpr_purge        ON git_pull_requests (closed_at) WHERE state <> 'open';                                                                                            -- retention (SYS)
```
Rules: rows are created only for repos with `git_repo_links.review_enabled`; `title` and `labels` are provider text, truncated (F29 RULE-54); `effective_mode` is maintained by job `reviews.recompute_modes`; `last_event_at` is the provider event time (updates use `WHERE last_event_at <= $t`). **Content boundary:** no description, no comment, no patch column exists; the PR description is fetched live and cached in memory for 60 s. Events (addendum F29): `review_pr.synced`, `review_pr.risk_updated`, `review_pr.stack_changed`, `review_pr.labels_changed`, `review_pr.draft_converted`, `review_pr.merge_requested`. Atoms: `review.read`, `review.manage`.

### 29.3 `git_pr_reviewers`
**Tier:** later

```sql
CREATE TABLE git_pr_reviewers (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  pr_id uuid NOT NULL,                                -- composite FK git_pull_requests ON DELETE CASCADE
  reviewer_kind text NOT NULL CHECK (reviewer_kind IN ('user','team')),
  reviewer_external text NOT NULL,                    -- provider login or team slug
  reviewer_user_id uuid NULL,                         -- mapped user (kind user)
  is_bot boolean NOT NULL DEFAULT false,
  via_team text NULL,                                 -- team slug when derived from a team request (<= reviews.team_request_max_members members)
  team_member_count int NULL,
  status text NOT NULL CHECK (status IN ('requested','approved','changes_requested','commented','dismissed')),
  requested_at timestamptz NULL, reviewed_at timestamptz NULL, last_review_sha text NULL,
  UNIQUE (workspace_id, id)
);
-- RLS-STD
CREATE UNIQUE INDEX ux_gpr_rev ON git_pr_reviewers (pr_id, reviewer_kind, reviewer_external, COALESCE(via_team, ''));
CREATE INDEX ix_gpr_rev_user ON git_pr_reviewers (workspace_id, reviewer_user_id, status) WHERE reviewer_user_id IS NOT NULL;   -- To review tab, badge, snooze wake
CREATE INDEX ix_gpr_rev_pr   ON git_pr_reviewers (workspace_id, pr_id);
```
Rows are replaced as a set per sync (diff applied: insert, update status, delete missing). Events: `review_pr.review_requested` for new `requested` rows. Atoms: `review.read`.

### 29.4 `review_threads_sync`
**Tier:** later

```sql
CREATE TABLE review_threads_sync (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  pr_id uuid NOT NULL,                                -- composite FK git_pull_requests ON DELETE CASCADE
  provider_thread_id text NOT NULL, root_comment_id text NULL,
  kind text NOT NULL DEFAULT 'inline' CHECK (kind IN ('inline','file','conversation')),
  path text NULL CHECK (char_length(path) <= 1024), side text NULL CHECK (side IN ('old','new')),
  line int NULL, start_line int NULL,
  outdated boolean NOT NULL DEFAULT false, resolved boolean NOT NULL DEFAULT false,
  comment_count int NOT NULL DEFAULT 0,
  last_comment_at timestamptz NULL, last_comment_author_external text NULL, last_comment_is_bot boolean NOT NULL DEFAULT false,
  UNIQUE (workspace_id, id),
  UNIQUE (pr_id, provider_thread_id)
);
-- RLS-STD
CREATE INDEX ix_rts_pr ON review_threads_sync (workspace_id, pr_id, resolved);
CREATE INDEX ix_rts_last ON review_threads_sync (workspace_id, pr_id, last_comment_at DESC);
```
Holds ids and flags for badges ("3 unresolved"), unread markers and the thread count per file; **never** comment text. Written opportunistically from webhooks and thread reads.

### 29.5 `review_user_state`
**Tier:** later

```sql
CREATE TABLE review_user_state (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid NOT NULL,                              -- -> users(id)
  pr_id uuid NOT NULL,                                -- composite FK git_pull_requests ON DELETE CASCADE
  last_seen_at timestamptz NULL, last_seen_head_sha text NULL, last_seen_comment_at timestamptz NULL,
  snooze_mode text NULL CHECK (snooze_mode IN ('time','until_comment','until_rereview')),
  snooze_until timestamptz NULL,                      -- required for mode time; max now()+90 d (service check)
  snoozed_at timestamptz NULL, snooze_baseline_comment_at timestamptz NULL,
  reviewed_paths jsonb NOT NULL DEFAULT '{}',         -- {path: blob_sha_prefix12} <= 3000 entries (service cap)
  version int NOT NULL DEFAULT 1,
  UNIQUE (workspace_id, id),
  UNIQUE (user_id, pr_id),
  CHECK ((snooze_mode IS NULL) = (snoozed_at IS NULL)),
  CHECK (snooze_mode IS DISTINCT FROM 'time' OR snooze_until IS NOT NULL)
);
-- RLS-STD plus own-row predicate in the service (user_id = actor)
CREATE INDEX ix_rus_user  ON review_user_state (workspace_id, user_id, snooze_until) WHERE snooze_mode IS NOT NULL;
CREATE INDEX ix_rus_wake  ON review_user_state (snooze_until) WHERE snooze_mode = 'time';     -- sweep reviews.snooze_wake (SYS)
CREATE INDEX ix_rus_pr    ON review_user_state (workspace_id, pr_id) WHERE snooze_mode IN ('until_comment','until_rereview');
```
Events: `review_snooze.set`, `review_snooze.cleared`. Atom: `review.read` (own rows only).

### 29.6 `review_preferences`
**Tier:** later

```sql
CREATE TABLE review_preferences (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid NOT NULL,
  enabled boolean NOT NULL DEFAULT true,
  tab_order text[] NOT NULL DEFAULT '{created,to_review}',
  list_display jsonb NOT NULL DEFAULT '{}' CHECK (pg_column_size(list_display) <= 4096),   -- {v:1, created:{group,sub_group,order,filters,show_draft,show_closed,fields,pinned}, to_review:{...}}
  include_team_requests_in_list boolean NOT NULL DEFAULT true,
  count_team_requests_in_badge boolean NOT NULL DEFAULT true,
  merge_strategy text NOT NULL DEFAULT 'squash' CHECK (merge_strategy IN ('squash','rebase','merge','ask')),
  auto_convert_drafts boolean NOT NULL DEFAULT false,
  diff_layout text NOT NULL DEFAULT 'unified' CHECK (diff_layout IN ('unified','split')),
  structural_highlight boolean NOT NULL DEFAULT false,
  hide_test boolean NOT NULL DEFAULT true, hide_generated boolean NOT NULL DEFAULT true, hide_reviewed boolean NOT NULL DEFAULT false,
  code_theme_light text NOT NULL DEFAULT 'github-light', code_theme_dark text NOT NULL DEFAULT 'github-dark',
  theme_use_background boolean NOT NULL DEFAULT false, show_diagonal_lines boolean NOT NULL DEFAULT false,
  font_size smallint NOT NULL DEFAULT 13 CHECK (font_size BETWEEN 10 AND 20),
  line_height smallint NOT NULL DEFAULT 150 CHECK (line_height BETWEEN 100 AND 200),
  notif_comments text NOT NULL DEFAULT 'all' CHECK (notif_comments IN ('all','exclude_bots','none')),
  notif_review_requests boolean NOT NULL DEFAULT true,
  notif_team_review_requests boolean NOT NULL DEFAULT true,
  notif_checks boolean NOT NULL DEFAULT true,
  open_prs_in text NOT NULL DEFAULT 'draqen' CHECK (open_prs_in IN ('draqen','provider')),
  version int NOT NULL DEFAULT 1,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, user_id)
);
-- RLS-STD; row created lazily on first read with defaults (workspace default merge method from setting reviews.merge_method_default)
```
Events: `review_prefs.updated`. Atom: `review.preferences`. Sync-store entity `review_preferences`.

### 29.7 `repo_review_settings`
**Tier:** later

```sql
CREATE TABLE repo_review_settings (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  repo_link_id uuid NOT NULL,                         -- composite FK git_repo_links ON DELETE CASCADE
  ai_allowed boolean NOT NULL DEFAULT false, ai_allowed_by_id uuid NULL, ai_allowed_at timestamptz NULL,
  allow_merge_from_draqen boolean NOT NULL DEFAULT true,
  secret_scan boolean NULL,                           -- NULL inherits setting reviews.secret_scan_warn
  category_overrides jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_array_length(category_overrides) <= 100),   -- [{glob, category}]
  attr_rules jsonb NULL,                              -- compiled .gitattributes rules: {v:1, files:[{dir, rules:[{pattern, attrs:{review-test:true,...}}]}]}; patterns only, never file text
  attr_rules_sha text NULL, attr_rules_fetched_at timestamptz NULL, attr_rules_truncated boolean NOT NULL DEFAULT false,
  trusted_extension_authors text[] NOT NULL DEFAULT '{}' CHECK (cardinality(trusted_extension_authors) <= 50),
  allowed_merge_methods text[] NOT NULL DEFAULT '{}', merge_methods_checked_at timestamptz NULL,
  hook_has_review_events boolean NOT NULL DEFAULT false,
  version int NOT NULL DEFAULT 1,
  UNIQUE (workspace_id, id),
  UNIQUE (repo_link_id)
);
-- RLS-STD; row created with the repo link (or lazily). code_access_enabled lives on git_repo_links (29.10) as the owner decided.
```
Events: `review_code_access.changed` (flag changes, AI consent), `review_mode.changed` not here. Atoms: `review.manage` (edit), `review.code_access.manage` (opt-in and AI consent).

### 29.8 `review_guides`
**Tier:** later

```sql
CREATE TABLE review_guides (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  pr_id uuid NOT NULL,                                -- composite FK git_pull_requests ON DELETE CASCADE
  head_sha text NOT NULL, prompt_version smallint NOT NULL, model_id text NOT NULL,
  status text NOT NULL CHECK (status IN ('queued','running','ready','failed','stale')),
  error_code text NULL CHECK (error_code IN ('quota','too_large','provider_error','not_allowed')),
  requested_by_id uuid NULL, trigger text NOT NULL CHECK (trigger IN ('user','auto')),
  sections jsonb NULL CHECK (pg_column_size(sections) <= 65536),   -- [{id,title,kind,summary,why,files:[{path,ranges:[{side,from,to}]}]}]; prose and ranges only, no code lines
  risk_areas jsonb NULL,
  input_tokens int NULL, output_tokens int NULL, generated_at timestamptz NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (pr_id, head_sha, prompt_version, model_id)
);
-- RLS-STD
CREATE INDEX ix_rg_pr ON review_guides (workspace_id, pr_id, generated_at DESC);
CREATE INDEX ix_rg_purge ON review_guides (updated_at) WHERE status IN ('ready','stale','failed');    -- retention (SYS)
```
Events: `review_guide.requested|generated|failed`. Usage metered in `usage_counters` (`ai_tokens_in/out`).

### 29.9 `review_cache_entries` (option 2, normally empty)
**Tier:** later

```sql
CREATE TABLE review_cache_entries (
  id uuid PRIMARY KEY, workspace_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  repo_link_id uuid NOT NULL, pr_id uuid NULL, head_sha text NOT NULL,
  key_hash bytea NOT NULL,                            -- sha256 of path + variant; the object key is derived, the path is not stored
  storage text NOT NULL CHECK (storage IN ('s3','memory')), s3_key text NULL,
  bytes int NOT NULL, expires_at timestamptz NOT NULL,
  UNIQUE (workspace_id, id),
  UNIQUE (workspace_id, repo_link_id, head_sha, key_hash)
);
-- RLS-STD
CREATE INDEX ix_rce_expiry ON review_cache_entries (expires_at);                              -- sweep reviews.sweep_cache (SYS)
CREATE INDEX ix_rce_repo   ON review_cache_entries (workspace_id, repo_link_id);              -- purge on disable
```
Events: `review_cache.changed`. The table holds no content, only the index needed to delete objects.

### 29.10 Additive columns on existing tables (requests accepted by this section)
```sql
ALTER TABLE git_repo_links
  ADD COLUMN code_access_enabled boolean NOT NULL DEFAULT false,      -- owner decision: admin opt-in per repository
  ADD COLUMN code_access_enabled_by_id uuid NULL,
  ADD COLUMN code_access_enabled_at timestamptz NULL,
  ADD COLUMN review_enabled boolean NOT NULL DEFAULT true,
  ADD COLUMN reviews_synced_at timestamptz NULL;
ALTER TABLE git_links
  ADD COLUMN pull_request_id uuid NULL;                               -- composite FK git_pull_requests(workspace_id, id) ON DELETE SET NULL
CREATE INDEX ix_gl_pr ON git_links (workspace_id, pull_request_id) WHERE pull_request_id IS NOT NULL;
ALTER TABLE user_integration_accounts
  ADD COLUMN token_expires_at timestamptz NULL,
  ADD COLUMN purposes text[] NOT NULL DEFAULT '{identity}',           -- identity | code_read | review_write
  ADD COLUMN last_used_at timestamptz NULL,
  ADD COLUMN last_refresh_error text NULL;
```
`user_integration_accounts.token_enc` for a git integration holds the envelope JSON `{access, refresh, expires_at, scopes}` (aad `workspace_id || integration_id || user_id`, 5.2); `integrations.config` (git, 5.1.1) gains the non-secret block `"reviews": {"enabled": true, "pat_allowed": false, "user_oauth": {"client_id": "...", "scopes": ["..."]}}` (client secret stays in `config_enc.client_secret`). The webhook event list in `config.events` gains `review_comment`, `issue_comment`, `merge_queue` (F20 request R2).

### 29.11 Registry contributions
**Settings keys** (`setting_defs`; writer `workspace_admin` unless stated; scope chain default -> W -> T -> P where listed):
| Key | Type / values | Default | Scopes | Lock | Notes |
|---|---|---|---|---|---|
| `reviews.mode` | e `off`,`list`,`full`,`full_ai` | `list` | workspace, team, project | yes | `is_sensitive` (audited at `security`); `feature_key=reviews`; resolution F29 1.1 |
| `reviews.shared_token_cache` | b | `false` | workspace | no | needs instance config `reviews.shared_cache.allowed`; `is_sensitive`; writes need `review.code_access.manage` |
| `reviews.shared_cache_ttl_s` | i 60..3600 | 900 | workspace | no | `instance_max` 3600 |
| `reviews.require_code_access_optin` | b | `true` | workspace | no | `false` makes new repo links start with `code_access_enabled=true` (admin choice, audited) |
| `reviews.merge_method_default` | e `squash`,`rebase`,`merge`,`ask` | `squash` | workspace | no | initial value of personal preference |
| `reviews.secret_scan_warn` | b | `false` | workspace, team | no | repo override in `repo_review_settings.secret_scan` |
| `reviews.audit_diff_views` | e `off`,`sampled`,`all` | `sampled` | workspace | no | `all` needs Enterprise (`audit_log`) |
| `reviews.team_request_max_members` | i 1..50 | 10 | workspace | no | Linear parity |
| `reviews.accept_linear_extension` | b | `true` | workspace | no | parse `linear:extension` blocks |
| `reviews.guides.auto_generate` | b | `true` | workspace, team | no | `feature_key=reviews_ai` |
| `reviews.guides.max_changed_lines` | i | 20000 | workspace | no | `instance_max` 100000 |
| `reviews.guides.max_input_tokens` | i | 120000 | workspace | no | `instance_max` 400000 |
| `reviews.ai_risk_enabled` | b | `true` | workspace, team | no | `feature_key=reviews_ai` |
| `reviews.diff.max_file_bytes` / `reviews.diff.max_files` | i | 1048576 / 3000 | workspace | no | hard caps in code (5 MB, 3000 files) |

**Instance config** (`instance_config`): `reviews.enabled` (bool, true), `reviews.shared_cache.allowed` (bool, false), `reviews.ai.enabled` (bool, true), `reviews.ai.model_id` (string), `reviews.provider.<kind>.enabled` (bool, true), `egress.ips` (string[], documentation only).
**Feature keys** (`feature_registry`, owner 06): `reviews` (boolean), `reviews_ai` (boolean); `lock_mode=hide` for both; plan matrix rows in section 25 and `16-editions-and-plans.md`.
**Notification types** (`notification_types`): `review_request`, `review_activity`, `review_checks` (category `activity`, `default_channels {"inbox":true,"email":true,"slack":false,"teams":false,"push":true}` except `review_checks` email false, `lockable=false`, `customer_visible=false`, `min_plan_channels` as seed).
**Job kinds** (`job_kinds`, owner `06`/F29): `reviews.sync_pr`, `reviews.recount`, `reviews.backfill_repo`, `reviews.poll_repo`, `reviews.snooze_wake` (cadence `1m`), `reviews.auto_ready`, `reviews.recompute_modes`, `reviews.stack_merge_watch`, `reviews.purge_repo`, `reviews.guide_generate`, `reviews.sweep_cache` (`1m`), `reviews.purge_closed` (`daily`, `retention_key`), `reviews.token_refresh` (`15m`), `reviews.team_membership_sync`; silent (no `job.started` event kinds).
**Retention targets** (`retention_targets`): `review_pr_mirror` (closed PRs, 365 days after `closed_at`), `review_guides` (30 days after PR close), `review_user_state` (with PR). `importance` does not apply.

### 29.12 Requests to other domains
| # | To | Request |
|---|---|---|
| R1 | F20 / 06 s5.3 | `events.Sink` registry and `GitEvent` fields (metadata only) for the F29 sink |
| R2 | 06 s5.1.1 | git `config.events` gains `review_comment`, `issue_comment`, `merge_queue`; hook registration includes them when any repo link has `review_enabled` |
| R3 | F22 / 02 | `security.VisibleLevelIDs(ctx, ws, userID)` batch function (60 s cache) |
| R4 | F18 | `git_pr_event` filter values `review_requested`, `label_added`, `risk_changed` (optional) |
| R5 | 03 | `setting_defs` resolver and the 3.29.1 chain table support scope `project` for keys `reviews.*` (`setting_defs.scopes` already allows `project`) |
| R6 | 06 s24.1 / s25 | feature keys and plan rows (done in this section and in section 25) |
| R7 | design-system | 5.37 Code diff viewer (F29 9.4) |
| R8 | F26 | sync entity registrations `review_pr`, `review_user_state`, `review_preferences`; realtime channel `review:{pr_id}`; service worker bypass list for `/v1/reviews/*/{files,threads,commits,guide,merge}` |

### 29.13 Migrations (tags continue section 22 numbering of this file)
`0030_reviews_core`: tables 29.2-29.9, columns of 29.10, triggers, indexes (`CREATE INDEX CONCURRENTLY` for indexes on `git_links` and `user_integration_accounts`), RLS. `0031_reviews_seed`: settings registry rows and instance config of 29.11, `feature_registry` and `plan_entitlements` rows, `notification_types`, `job_kinds`, `retention_targets`. No data backfill; first sync is job `reviews.backfill_repo`.

### Owner-answer patches (Nov 18): code reviews
- **Modes (decision):** `reviews.mode` = `off | list | full | full_ai`, default `list`, configurable at workspace, team and project scope (registry key, not columns); `git_pull_requests.effective_mode` caches the resolution.
- **Code access (decision):** default opt-in per repository by an admin (`git_repo_links.code_access_enabled`, `false` by default; workspace setting `reviews.require_code_access_optin` can flip the default for new links); diffs are read with the connected user's own provider token (`user_integration_accounts`, encrypted); **no diff or file contents are stored in the database**; at most a very short in-memory cache per user.
- **Shared service token cache (option 2):** designed and implemented but **off**; needs instance config `reviews.shared_cache.allowed` and workspace setting `reviews.shared_token_cache`; index table `review_cache_entries`, TTL objects in S3 or memory.
- **Providers:** GitHub, GitLab, Bitbucket (Cloud and Server) through the `ReviewProvider` interface with capability flags; merge needs the Draqen atom `review.merge` and provider-side rights.
- **Privacy and legal note:** see F29 RULE-59; AI guides send code to the configured AI provider only for repos with `ai_allowed=true`.

