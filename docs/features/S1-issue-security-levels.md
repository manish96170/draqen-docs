# S1 Issue security levels

Status: draft, under review (round 3; decisions R3B-S1 to S5 applied Nov 22, batch 20). Related: ADR-008, ADR-011, `data-model/01-identity-access.md` (roles 4.5), `data-model/02-issues-core.md` section 3.28 (schema, authoritative), `data-model/06-automation-integrations-platform.md`, `catalogs/permissions.md`, `catalogs/events.md`, `features/F22-audit-retention-security-levels.md`, `ui/admin-security-levels.md`, `ui/dashboards.md`, `ui/views-search-home.md`.

This document is a decision memo plus the **leak matrix**. It owns the rule and the matrix; `data-model/02` owns the DDL (fields named here are indicative); F22 owns the UI units.

## 1. Goal

Let admins restrict specific issues to named people, groups and roles regardless of team membership (HR, legal, security incidents), Jira-style. Goal: nothing about a restricted issue is visible to people outside the level. "Nothing", "no post-filtering" and "the guarantee" below name that goal; the two stated exceptions are the audited access probe (section 6) and the per-hook or per-rule opt-in (section 3.3). Each surface is proven by a row of the leak matrix (section 3.2).

## 2. Model

- Schema: `data-model/02-issues-core.md` section 3.28 (`security_levels`, `security_level_owners`, `security_level_members` with typed member columns, `security_default_rules`, `issues.security_level_id`).
- Member subject types: `user`, `group`, `role`. Dynamic subjects (`reporter`, `assignees`, `customer_admins_of_issue_customer`) are **not in the first release** (section 7).
- **One assignment rule**: the atom `security.level.assign` is the only gate to put an issue into a level, change it or take it out (removal needs a reason). Default holders: Owner and Admin; the atom is **delegable by role**. No other text in the docs says "admins only".
- **Default rule**: team scope only in the first release. A default level **always applies** on create: the system sets it, the creator needs no membership. The creator sees the created key and a "restricted to <level>" confirmation and loses read access if not a member; that is the intended fail-closed outcome. (The F04 "skip with a warning when the creator cannot use it" rule is removed.)
- **Override**: setting `security.admins_see_all` (default **true**). The override is held by the NOLOGIN role `draqen_security_override` (`data-model/01` 4.5; the policy uses `pg_has_role(current_user, 'draqen_security_override', 'member')`, no GUC flag). Assignment runs under `draqen_security_assign`. No runtime role has BYPASSRLS. Machine principals (app users, `admin`-scope workspace keys) get no override unless a level lists them.
- **Override audit**: every override read of an issue is audited **per issue** for every override holder (Owner and Admin), event `security.override_used`.
- **Level owners** manage the member list of their level but **cannot add themselves**; a second owner or an Admin adds them.
- **Lifecycle**: an archived level keeps enforcing and cannot be assigned; an empty level is override-only; deleted subjects are pruned and audited. Turning `security.admins_see_all` off runs a **lockout preflight** ("these Admins lose access") and is audited (`setting.updated`).

## 3. Visibility rules

### 3.1 The one rule

**No placeholders, no counts, no titles below the level. Filter in the query (or at the single hydration point), never in the response. Hidden equals absent: same status, same body bytes and same size class as an unknown id.** The predicate is the L1b fragment of `data-model/02` 3.28.6, plugged into the central visibility function at the same layer as team privacy. Every other doc quotes this rule and links to the matrix; none restates semantics.

### 3.2 Leak matrix

One row per surface. "Test" ids are rows of the oracle suite (F00-U57 takes this table as its row source); each row has a passing test before launch. Rows marked (later) apply when the feature ships.

| # | Surface | Enforcement point | Test |
|---|---|---|---|
| L01 | List, board, calendar, timeline | query predicate | S1-T01 |
| L02 | Search: FTS and trigram, quick search, suggestions | query predicate, ranking leakage test | S1-T02 |
| L03 | Key lookup, aliases, redirects, `by-external-id` | predicate, 404 identical to unknown | S1-T03 |
| L04 | Relations (both directions) | far end omitted for everyone below the level; no `restricted` field | S1-T04 |
| L05 | Sub-issue lists and rollups | rollup excludes children not in the parent's level (02 S-7) | S1-T05 |
| L06 | Mentions and autocomplete, issue-link pickers | predicate; labels resolved per viewer at read time, ids stored | S1-T06 |
| L07 | Comment bodies, external comments | inherit level; external comments link only customer-visible targets (plain text rewrite on write) | S1-T07 |
| L08 | Reactions (`sample_user_ids`) | removed for customers and guests; counts per viewer | S1-T08 |
| L09 | Attachments, file refs, previews, downloads | predicate on the issue plus file binding (F05) | S1-T09 |
| L10 | Worklogs, checklist | inherit level; query predicate | S1-T10 |
| L11 | History, text versions, undo entries | predicate; assignee display rule on every `ActorRef` | S1-T11 |
| L12 | Subscribers and auto-subscribe | only users passing `CanReadOne`; removed in the narrowing transaction | S1-T12 |
| L13 | Notifications (inbox, bell, counts, sync) | ids only in the row; joined to the live issue under the viewer predicate; redacted row or omitted | S1-T13 |
| L14 | Email, push, chat bodies | rendered per recipient at send time; a sent message cannot be recalled (limit, section 8) | S1-T14 |
| L15 | Slack and Teams routing | suppressed for restricted issues (channel binding is later) | S1-T15 |
| L16 | Webhooks | delivered only to hooks with `include_restricted` (F19 closure rule R2-S2), re-checked at send | S1-T16 |
| L17 | MCP and API machine access | `include_restricted` per key, default false | S1-T17 |
| L18 | Rules and macros (`run_as`) | per-rule flag `allow_restricted` (default false), set only by `security.level.manage` holders, `run_as` must pass the predicate | S1-T18 |
| L19 | Exports: view, workspace, scheduled, emailed | view export: requester predicate; scheduled and emailed: restricted rows always excluded; `workspace` export labelled partial | S1-T19 |
| L20 | Import reports, `mapping.csv`, `rollback-preview.blocked_sample` | override holders only for restricted rows; others get counts | S1-T20 |
| L21 | Saved views and filters | predicate at run time | S1-T21 |
| L22 | Dashboards, KPI tiles, SLA and analytics reports | per-viewer counts; no second figure | S1-T22 |
| L23 | Roadmap, release notes, KB, public share links | never contain restricted issues | S1-T23 |
| L24 | Customer portal, customer links | customers never see restricted issues (the customer arm is not launched) | S1-T24 |
| L25 | Embeddings and AI retrieval | restricted issues are **not indexed** in the first release | S1-T25 |
| L26 | Sync, bootstrap and stream frames | wake-only frames; hydrate under the predicate; tombstone `access_revoked` (F17) | S1-T26 |
| L27 | Poll channels (`issue`, `thread`, `queue`, `job`) | each named channel authorised on every poll | S1-T27 |
| L28 | Archive stubs and frames (F30) | levelled issues are not tiered | S1-T28 |
| L29 | Audit and probe events | opaque ids; `security.access_denied_probe` default off | S1-T29 |
| L30 | Cache headers, ETags, `/v1/sync/head` | no head for customers and guests; `Cache-Control: private, no-store` on restricted reads | S1-T30 |

### 3.3 Machine egress (default deny)

Machine egress is denied by default for restricted issues: rules and macros (L18), Slack and Teams (L15), AI retrieval and embeddings (L25), webhooks and MCP (opt-in, L16, L17), scheduled and emailed exports (always excluded, L19). One deliberate exception to "no counts": a view export shows the **requester** the number of excluded rows in the file header and the job result (`restricted_rows_excluded`). It is an operational count for the exporter's own export, never on a shared surface, and does not reintroduce the hidden-count figure (section 5).

### 3.4 Level changes are atomic

Narrowing happens **in the same transaction as the change**: delete `issue_shares`; remove `issue_subscribers` who lose access; write sync tombstones (`access_revoked`) for the issue and its children; write the `pending_restriction` marker (the effective level by ancestry). A cascade above the F04 cap of 200 descendants hides the children from everyone except override holders until the job finishes (D-08). Queued notifications and webhook deliveries re-check at send. Notifications store ids, so there is no title to retract (F17).

## 4. Launch slice

| Capability | First release (core) | After first release (flag off) |
|---|---|---|
| Members | `user`, `group`, `role` | dynamic arms (`reporter`, `assignees`, `customer_admins_of_issue_customer`; need the `full_levels` and `mixed_levels` split of 02) |
| Assignment | single atom `security.level.assign`, delegable | none |
| Default rule | team scope | project and issue-type scope |
| Applicability | workspace-wide levels | per-level team applicability |
| Chat | suppressed | channel binding to a level |
| Audit | per-issue override audit, lifecycle, lockout preflight | `security.access_denied_probe` event, "who can see this level" preview beyond the member list |
| Customers | none | customer visibility arm (F04 `security_level_id` is not shown to customer dynamic reporters; F19 omits the field) |

## 5. Dashboards and counts

Rollup tables carry `security_level_id` as a dimension. Every dashboard and widget returns **the count of issues the viewer can see** and nothing else (R2-S11, F04 D-08). The hidden-count figure is not launched; the setting `security.show_hidden_counts` stays in the registry, **default false**, reserved.

## 6. Permissions and events

Atoms: `security.level.read`, `security.level.manage`, `security.level.assign`, `security.level.override`, `security.default.manage`, `security.audit.read`. Member-type ceiling: internal only. Events: `security_level.created|updated|archived`, `security_level.member_added|member_removed`, `issue.security_level_changed`, `security.override_used`. `security.access_denied_probe` is **after first release** (optional, rate-limited, default off).

## 7. API and UI

`/v1/security-levels` (members, defaults), `PATCH /v1/issues/{id}` with `security_level_id` (`security.level.assign`), filter field `security_level`. UI: `ui/admin-security-levels.md` (levels list, members, defaults, plain member list, issue chip with lock icon for those who can see it, default level shown on create, bulk set level for holders of the atom).

## 8. Edge cases, tests and limits

Parent and child inheritance; moving team; import and sync with level mapping (unmapped levels fail closed to a quarantine level, `data-model/02` S-10); duplicate and merge across levels; public share links; undo of a level change; ranking leakage; timing tests (404 equals not found); fuzz tests that every list endpoint embeds the predicate. Load test with 20% restricted issues at 1M issues (index `(workspace_id, security_level_id)` partial where not null): pass criterion **proposal**, p95 of a restricted-heavy list within 20% of the unrestricted list; UNVERIFIED, measure first (spike S8 re-run list). Every matrix row has a passing test.

Limits: a sent email, push or chat message cannot be recalled; a narrowing job above the cascade cap has a stated window in which children are hidden from non-override holders only.

## 9. Non-goals

No per-issue ACL, no per-field security, no row-level sharing outside levels, no hidden-count figure.

## 10. Alternatives considered

| Alternative | Why not (yet) |
|---|---|
| Per-issue "restricted" flag | cheaper, cannot express HR or Legal member lists; no named customer need for the smaller options yet |
| Private team | same limit; moves ownership of the issue, not only its visibility |
| Levels (chosen) | named people, groups and roles regardless of team; the schema exists in 02 |
| Keep placeholders for staff (`show_hidden_counts`) | reverses R2-S11; rejected (R3B-S1 option b) |

## 11. Risks and mitigations

| Risk | Mitigation | Decision |
|---|---|---|
| A new surface forgets the rule | one matrix row and a DoD line per feature doc | R3B-S1 |
| Cascade window on large trees | pending-restriction marker hides children at once | R3B-S2 |
| Override abuse | per-issue audit for every holder, no machine principals, lockout preflight | R3B-S3 |
| Egress through rules, exports, AI | default deny, per-rule and per-hook opt-in | R3B-S5 |
| Cost of the predicate at 1M issues | partial index, S8 load gate (UNVERIFIED) | measure first |

## 12. Decisions recorded

Named levels with allowed people; fully hidden everywhere; hidden-count figure not launched (R2-S11); admins-see-all as a setting (default on); single assignment atom; audit and notify on change; round 3: R3B-S1 to S5 (`features/DECISIONS-ANSWERED.md` batch 20).
