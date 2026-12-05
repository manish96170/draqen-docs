# UI: Admin / Issue security levels (draft, page spec)

Tier: Not verified (`README-ui-set.md` section 1b lists the S1 feature page as `T` and does not list this page; the owner decides).

Provenance: copied verbatim from `features/F22-audit-retention-security-levels.md` section 9.6 by unit F22-U-27 (a specification file, not UI implementation). Related: `ui/admin-data.md` (audit, retention), `features/S1-issue-security-levels.md`, `ui/README-ui-set.md`.

> **Route decided (Dec 5 2026, batch 44, B44-19).** The owner approved `/admin/security-levels`, the route of `ui/README-ui-set.md` (row for `features/S1-issue-security-levels.md`). F22 section 9.6 and this copy were corrected to it; the former open question about `/admin/security/levels` is closed.

Every "proposal", "reserved" and "not launched" label below is as written in F22 9.6; the copy decides nothing except the route above.

<!-- BEGIN verbatim copy of F22 section 9.6 -->

**Purpose**: Jira-style named confidentiality levels. Route `/admin/security-levels` (owner-approved Dec 5 2026, batch 44, B44-19; the earlier text said `/admin/security/levels`), nav Admin > Workspace security > Issue security levels. Entitlement `security_levels` (Plus; lapsed workspace shows banner "Restrictions stay enforced; creating or editing levels needs Plus", read-only). Access: `security.level.read` (owners see only their levels), edit controls require `security.level.manage` (or owner for members).

**Layout**: left list of levels (name, colour chip with icon, `N issues` badge, `archived` filter toggle), right detail with tabs: **Overview**, **Members**, **Defaults**, **Preview and test**, **Access log**, and a top-level tab **Settings** next to the list.

| Tab | Content | Actions |
|---|---|---|
| Overview | **translation switch** (toggle "Allow content translation for issues at this level", off = `no_external_translation`; calls the F24 endpoint, confirm dialog with the number of affected issues, audit `security`), key (immutable after create), names per workspace language (add language), description, colour (palette + contrast warning), icon, position (drag order), owners (users and groups), counts (issues, direct members, default rules), created by | Rename, edit, **Archive** (warns: stays enforced on N issues; reactivate later), **Delete** (only when unused) |
| Members | table of subjects: user, group, role, dynamic (`Reporter`, `Assignees`, `Customer admins of the issue's customer`) with "effective users" count for group/role; add dialog with tabs Person / Group / Role / Dynamic (customers/guests not selectable for static types; hint explains) | Add, remove, bulk add (paste emails -> resolves internal users; unknown listed as errors); owner shortcut hides everything but Members tab for non-managers |
| Defaults | one table across levels: scope (Team / Project / Issue type) -> level; filter by scope; add rule (picker), remove | `security_default.set|removed`; shows warning icon if a rule's level has no members (everyone creating would be skipped unless override) |
| Preview and test | "Who can see this level": paginated expanded users with `via` chips (group/role/direct); notes for dynamic subjects ("plus the reporter and assignees of each issue"); override note ("Owners and Admins can see all levels because Security setting is on"); **Test an issue**: input key + user picker -> result with reasons (`TestResult.reasons`) | Each preview opens emits `security_level.preview_viewed` |
| Access log | `override_used`, `access_denied_probe`, level/member/default changes; filters by level, actor, event, dates; links to audit drawer | needs `security.audit.read` |
| Settings (workspace) | toggles: `security.admins_see_all` (default on; turning off asks confirmation showing which admins will lose access, via preview of count), `security.show_hidden_counts` (default **false**, reserved, not launched, R2-S11), `security.log_probes` (default off) | saved via settings API, audited, takes effect <= 1 s |

**States**: loading skeleton; empty (no levels): illustration + "Create your first level" and template buttons (Confidential, HR, Legal, Security incident) that prefill names and dynamic members (`reporter`, `assignees`) but not people; error with retry; forbidden shows "Ask an admin" (no list of levels); offline read-only.

**Dialogs**: *Create level* (key auto-slug from name, editable until saved; names; colour; icon; owners; initial members); *Archive confirm* (type level key); *Remove member* (shows `effective users who lose access: N` via `POST /impact`-like estimate computed server side as part of `DELETE` precheck `?dry_run=true`, D-F22-7 simple: count is shown on confirm using preview diff); *Admins-see-all off confirm*.

**Issue-side UI**: sidebar field "Security level" with lock chip + level name (for those who can read the level; others see "Restricted" or nothing when unrestricted); change via picker (assign holders only) -> impact dialog (`/impact`) -> reason (mandatory when removing) -> confirm. Create/triage dialogs show the default level (`SecurityLevelPicker` prefilled, disabled for non-assigners, tooltip "Set by your admin"). List views: optional "Security" column and filter `security_level` (values = visible levels + `none`). Bulk: toolbar "Set security level" for admins.

**Accessibility/keyboard**: as 9.3 and 9.5; list uses roving tabindex; every colour chip also shows an icon and text.

<!-- END verbatim copy of F22 section 9.6 -->
