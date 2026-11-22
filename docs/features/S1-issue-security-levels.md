# S1 Issue security levels (feature doc, reviewed by interview Nov 17)

Status: reviewed. Related: ADR-008, `data-model/01..06`, `catalogs/permissions.md`, `catalogs/events.md`, `ui/dashboards.md`, `ui/views-search-home.md`.

## 1. Goal
Let admins restrict specific issues to named people/groups/roles regardless of team membership (HR, legal, security incidents), Jira-style, with strong guarantees that nothing about a restricted issue leaks to people outside the level.

## 2. Model
- `security_levels(id, workspace_id, key, name jsonb(per language), description, color, owner_ids/group, is_active, created_at...)`: workspace-wide named levels (Confidential, HR, Legal...).
- `security_level_members(level_id, subject_type user|group|role|dynamic, subject_id/value)`: allowed viewers. **Dynamic subjects**: `reporter`, `assignees`, `customer_admins_of_issue_customer`. Role/group members resolved through 01.
- `issues.security_level_id` (nullable, composite FK). `security_default_rules(scope team|project|issue_type, scope_id, level_id)`: default level applied on create (only when creator may use it; admin-set).
- Level owners (users/groups) manage membership of their level; **only admins/owners may put an issue into or take it out of a level** (decided).
- Setting `security.admins_see_all` (default **true**): Owners and Admins see every level for audit; when false only Owners override and admins need membership. Owner override use is audited as sensitive access.

## 3. Visibility rules (the guarantee)
Predicate added to the central visibility function (01 section 4.4) at the same layer as team privacy: an issue with `security_level_id` is visible only if the actor matches the level's members (or override). Applies, with **no post-filtering**, to: list/board/search/FTS/trigram/quick-search/key lookup (404 not 403 for non-members, no existence leak), sub-issue rollups, relations (a relation to a hidden issue shows "restricted issue" only if the user can see the other side), mentions and autocomplete, inbox/notifications and email (no notification content to non-members; subscribers who lose access are removed), webhooks (events for restricted issues are delivered only to webhooks created with an explicit `include_restricted` opt-in by a user who can see that level; otherwise suppressed, audit), Slack/Teams routing (suppressed unless the channel is bound to the level), exports (filtered by the exporter's access), embeddings and AI features (indexed with level; retrieval filtered), saved views, roadmap/release notes, KB, customer visibility (customers never see restricted issues unless they are dynamic members), SLA reports, rollups.
Comments, attachments, worklogs, history of a restricted issue inherit the level.
Changing the level: recomputes denormalised rollups, removes subscribers who lose access, emits `issue.security_level_changed`, notifies level owners, writes audit (`before/after`), blocks if it would orphan required parents (sub-issues inherit the parent's level by default with a choice).

## 4. Dashboards and counts (decided)
Rollup tables carry `security_level_id` as a dimension. Every dashboard/widget returns **the count of issues the viewer can see** and nothing else (R2-S11, F04 D-08: a hidden count tells a low-privilege viewer that restricted issues exist, how many, and, from the delta between two snapshots, when one is created). **The "restricted (not visible to you)" figure is not part of the launch scope** of S1 and F23: widgets, KPI tiles and CSV exports carry no second figure. The setting `security.show_hidden_counts` stays in the registry with default **false**, admin-visible only, and is never rendered on a widget shared to non-admins; reinstating the figure needs an explicit, audited owner decision.

## 5. Permissions (new atoms, to add to the catalogue)
`security.level.read`, `security.level.manage` (create/edit levels, members), `security.level.assign` (set an issue's level; admins/owners by default), `security.level.override` (see all levels; Owners, Admins when `admins_see_all`), `security.default.manage`, `security.audit.read`. Member-type ceiling: internal only (customers/guests never manage levels).

## 6. Events (new)
`security_level.created|updated|archived`, `security_level.member_added|member_removed`, `issue.security_level_changed`, `security.override_used`, `security.access_denied_probe` (optional, rate-limited audit when a non-member requests a restricted issue key).

## 7. API / UI
`/v1/security-levels` (+members, defaults), `PATCH /v1/issues/{id}` with `security_level_id` (admins only), filter field `security_level`. UI: `ui/admin-security-levels.md` (levels list, members, defaults, preview "who can see this level", test an issue), issue sidebar chip with lock icon and level name for those who can see it, create/triage dialogs show the default level, bulk set level (admins).

## 8. Edge cases and tests
Parent/child inheritance; moving team; import/sync with level mapping (Jira security levels map directly); duplicate/merge across levels (merge blocked unless same level or admin); public share links never expose restricted issues; undo of level change; search ranking leakage tests; timing tests (404 equals not found); fuzz tests that every list endpoint embeds the predicate; load test with 20% restricted issues at 1M issues (index `(workspace_id, security_level_id)` partial where not null).

## 9. Decisions recorded
Named levels with allowed people; fully hidden everywhere; separate hidden counts on dashboards; admins-see-all as a setting (default on); admins/owners only set levels; audit and notify on change.
