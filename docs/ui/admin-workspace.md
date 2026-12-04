# UI: Admin / Workspace, terminology, blueprints, branding, regional (reviewed)

Tier: mixed (some pages L, some P, after first release); see `README-ui-set.md` section 1b.

Pattern (N14 b, Nov 20): settings rows, source badges, draft/publish bar, entitlement locks and permission gates follow design-system 5.37 and `ui/admin.md` section 3; this spec lists only its differences. Full text slimming of the repeated parts is a follow-up (see `review/ui-design/RESOLUTION.md`).
Provenance: Nov 16 answers. Related: ADR-009, `11-data-model.md` 3.16-3.17, `16-editions-and-plans.md`.

## 1. Pages
General, Terminology, Blueprints, Branding, Regional, Realtime, Workspace security, **Strict data rules** (Workspace security group; section 6a), Usage & limits and Danger zone (export/delete, owner transfer; no separate sections yet).

### 1a. Linear-parity additions (Added Nov 23 (batch 26, `review/linear-settings-parity.md`); proposals awaiting owner, not owner decisions.)
- **Help links** (Settings > Administration > Workspace, section "Help menu"): five optional URL fields `help.docs_url`, `help.contact_url`, `help.community_url`, `help.status_url`, `help.changelog_url`; empty by default so no help link shows; https only; a host `features.help` object overrides them; shown with `SourceBadge`. The Help menu itself is in `ui/shell.md` 2.3 (F26-U53).
- **Project labels** (tab next to Labels, components, releases): workspace-level project labels, separate from issue labels (table `project_labels`, atom `project.label.manage`, F10-U12 API). First release is not blocked; planned page, tier P.
- **Project updates default**: workspace default for `projects.update_reminder_cadence_days` (null = off) and the reminder rule switch; the per-project override stays on the project Settings tab (`ui/planning.md`).
- **Custom emojis** (after first release, F05-U33 to U35): admin list with upload, rename, delete; flag `issue_detail.custom_emojis`, default off.

Renameable terms (singular + plural, per language): **Issue, Sub-issue, Team, Project, Milestone, Cycle, Customer, Label, Component, Release (term key `version`), Workspace, Status, Priority, Resolution.** Arbitrary UI-string overrides are **not** offered (decision: offer only what Linear offers; Linear's behaviour **unverified**). The `ui_string_overrides` table stays for our own support/white-label use only, not exposed in admin.
- Terms are looked up from `terminology` (workspace) with fallback to the language catalogue; shortcuts/help text and emails use the same lookup.
- Issue **types** are separate and have their own names (ui/admin-workflow.md).
- Preview panel shows how sidebar, list headers and a sample issue look with the new words.

## 3. Blueprints (decided: apply-once + additive re-apply + custom blueprints, shareable)
**Blueprint or template (batch 28, `glossary.md`).** A **Blueprint** is a whole workspace or team configuration package, applied at setup or exported and imported. A **Template** is prefilled content (issue, project, document or update template). A blueprint may ship templates; a template never carries configuration. Never call a configuration package a template, and never call a content preset a blueprint.

| Capability | Behaviour |
|---|---|
| Built-in | Software team, Support, Blank (shipped with product releases) |
| Apply at creation | Seeds issue types, workflows/statuses, roles, field configs, terminology, templates, rules, notification defaults, dashboards |
| Additive re-apply | Admin picks a blueprint on an existing workspace; **merge preview** lists what would be added/changed; existing objects are never overwritten unless the admin ticks them; draft and publish applies |
| Custom blueprint | "Save workspace/team configuration as blueprint": admin selects which parts to include; creates a versioned blueprint |
| Export / import | Blueprint is a portable signed package (`.draqen-blueprint.json` + checksum) that contains configuration only: **never** secrets, API keys, users, issues, customer data, webhook URLs/secrets, integration credentials |
| Share | Import file via UI/CLI/API; **share with another deployment** (including clients' deployments) by file or from a blueprint registry URL; recipient can start from it **without touching or logging into a source account**; also usable at deployment time (`bootstrap.blueprint` in instance config) so a new client stack starts pre-configured |
| Trust | Imports validate schema version, plan entitlements and permission atoms; unknown/forbidden items are listed and skipped; import is previewed and audited |
| Updates | A workspace remembers `blueprint_id@version`; admin can see "newer version available" and open the additive merge preview |

Data: `blueprints(id, key, name, version, definition jsonb, signature, source, is_builtin)`, `workspace_blueprint_applications(workspace_id, blueprint_id, version, applied_by_id, applied_at, merge_report jsonb)`.

## 3a. Issue and project settings pages (batch 27; autopilot picks awaiting owner)

### 3b. Issue templates manager (Settings > Issues > Templates)
Route `/admin/templates`; permission `issue.template.manage`; tier GA; unit F04-U43. One table over `issue_templates` with columns name, type, scope (workspace or team), default for type, updated, owner (personal templates are not listed). Actions: new template (editor dialog with the payload fields of `data-model/02` 3.23), duplicate, archive, set as default for its type, reorder. The team Defaults tab (`ui/admin-teams.md` 1a) shows the same table filtered to the team plus workspace templates (read-only there). Observed Linear: workspace templates plus team templates, three kinds (issue, project, document), form-style issue templates and per-audience defaults; Draqen ships plain issue templates and bug templates now; **form templates and a separate default for non-members are not planned** (delta in `review/linear-settings-parity.md` section 8). States: empty (explains scope), loading skeleton, forbidden (page 404). a11y: table with roving tabindex.

### 3c. Project statuses (Settings > Projects > Statuses)
Route `/admin/project-statuses`; permission `project.status.manage`; unit U-F10-41. Five category groups in fixed order; inside each, a draggable list of statuses (name, description, colour, project count). Add status per category; edit; set default (one row); archive or delete opens **Replace status** dialog when projects use it (choose the replacement in the same category or another, shows the project count, runs as a job above 250). A category must keep one active status. Rows owned by an import or sync show "managed by <source>" and are read-only.

### 3d. Project labels (Settings > Projects > Labels)
Route `/admin/project-labels`; permission `project.label.manage`; lists the label rows whose `applies_to` contains `project`; new, rename, recolour, archive, merge (`project_label.*` events); label groups are required parity after the first release (F10 RULE-79, U-F10-73 to U-F10-75).

### 3d-1. Initiative labels (Settings > Initiative labels)
Route `/admin/initiative-labels` (hidden while `planning.initiatives_enabled` is off); permission `project.label.manage`; unit U-F10-71. A second view of the SAME table as 3d (one shared label set, decided by the assistant on the owner's delegation Dec 3 2026, W1B7-P9; confirmed by the owner Dec 3 2026 (batch 39)): it lists rows whose `applies_to` contains `initiative`. New labels default to initiative-only; a toggle "Also usable on projects" adds or removes `project` from `applies_to`; removing a scope that still has assignments shows the count and the `409 label_scope_in_use`; a label used by both shows a "Projects and initiatives" chip and its delete or merge confirmation names both counts.

### 3e. Project and initiative updates (Settings > Projects > Updates)
Route `/admin/project-updates`: schedule select (none, weekly, biweekly, monthly plus weekday) for projects, the same for initiatives when enabled, and the Slack route picker (`channel_routes`). Default "No expectation for updates".

### 3f. Project templates manager (Settings > Projects > Templates)
Route `/admin/project-templates`; permission `project.template.manage`; entitlement `projects_adv`; units U-F10-13 (API) and U-F10-26 (page). List of workspace and team templates, create from a project, edit the definition (v1 JSON form: milestones, issues, labels, role defaults, documents, reminder switch default off), set default per scope, delete; the project templates "Feature project" and "Bug bash" shipped in the built-in blueprint are read-only. Editor validates against `contract/schemas/project-template.v1.json`; status in a template is chosen by status name and resolved at apply time (falls back to the default status with a warning).

## 4. Branding (decided)
Logo, favicon, accent colour and theme tokens, **custom domain** (for customer-facing links and emails), **email templates** (header/footer/sender name/reply-to), customer-facing footer and legal text (per language).
- **Inheritance:** deployment-level default branding (instance config) -> workspace override. A deployment can serve many workspaces with one brand (per-client deployment) or each workspace its own.
- Theme tokens per workspace feed the Shadow DOM CSS variables; contrast checker warns on low contrast; host theme can still win if admin allows ("follow host").
- Custom domain: DNS verification (CNAME/TXT), managed certificate (CloudFront/ACM), per-workspace allow-list for CORS.

## 5. Regional (decided)
Enabled languages and workspace default language (with per-user choice), default timezone and per-user timezone, date/time/number formats (locale-based with override), first day of week, RTL support (layout mirrors automatically for RTL languages), default working days and **business hours** (feeds SLA calendars, G7).

## 6. Workspace security page
2FA required, allowed auth providers per member type, SSO required for domains, session max age, IP allow-list, guest invitations allowed, customer self-signup rules (domain auto-join), API key policy (allowed scopes, expiry required), webhook policy (allow internal opt-in), file upload limit (<= 25 MB, ADR/R9.3).


## 6a. Strict data rules (Workspace security group, Nov 20, D-BDB-8; F17 8.9a, unit F17-U45)
One page for one workspace-wide switch. **Off by default.** It exists for regulated workspaces that do not want readable copies of their data in people's browsers. Permissions: read `security_policy.read`, write `security_policy.manage`; audit level `security`; events `strict_data_rules.enabled` and `.disabled`. Plan gate: entitlement `strict_data_rules` (**Enterprise, or an add-on** enabled by the instance operator); without it the toggle is disabled with "Available on Enterprise, or as an add-on. Ask your instance operator" and a request button (`workspace.addon_requested`).

**Layout (top to bottom):**
| Block | Content |
|---|---|
| Header and toggle | Title "Strict data rules"; one switch "Apply strict data rules to this workspace"; status line `Off` / `On since {date}, policy version {n}`. Saved with the confirm dialogs below, not instantly |
| Explanation (always visible, not hidden behind a link) | "When this is on, Draqen keeps less data on people's devices and locks it. Everything stored in the browser is encrypted with a key that only the server can issue, so a copy of the disk is unreadable. The key is kept in memory: after a reload or restart a device needs a connection to unlock its data, so **offline start is not available** (a tab that stays open keeps working offline). People may notice one short extra wait when they open Draqen, a smaller offline window, and no offline attachments." |
| What changes (read-only table) | The effective profile of `browser-database.md` 16.2, one row per key with the value now in force and a `Strict data rules` source badge; rows locked in the other settings pages show the same badge. Rows: encryption at rest on; offline window at most 30 days; at most 20,000 issues per device; comments loaded on demand; customers never keep personal data locally; devices wipe after 12 h idle (at most 72 h); no attachments or thumbnails stored; browser is never asked to make storage persistent |
| Local storage | Radio: **Encrypted on the device** (default) / **Memory only (shared devices)**: nothing at all is written to the device, every visit loads again, offline editing is not durable. Shown only while the switch is on |
| Key rotation | Number field "Rotate device keys every N days (0 = never)", default 90, with the sentence "Rotation never loses unsent changes." |
| Devices | Aggregate only: `{active} browsers of {users} people have a key; oldest key {n} days`. No names, no ids. Button **Rotate all device keys now** (remote wipe, opens the dialog below). Link "Remove one person's devices" (user picker, same dialog with scope user) |
| Not available yet | Disabled list with a "Planned" badge: block exports, restrict print and copy, require an IP allow-list, shorter sign-in lifetime, stricter session length. Text: "These will attach to this switch later. Nothing here is enforced today." (`future_hooks` is empty, so the page never offers a control) |

**Dialogs:**
| Dialog | Behaviour |
|---|---|
| Enable | Summary of the effects above plus "Every signed-in browser rebuilds its local copy once; unsent changes are kept." Primary button "Enable strict data rules" (no typing needed). Result toast and the status line show "Rolling out: {done} of {active} browsers"; progress is by aggregate unlock counts and is informational |
| Disable | "Turning this off **destroys the encryption keys of all devices**. Devices that are online save their unsent changes first and then clear their local copy. **Unsent changes on devices that are offline right now are lost.**" Typed confirmation of the workspace name (`confirm`), button "Disable and destroy keys"; wrong name gives `409 confirmation_mismatch` inline |
| Rotate all device keys now | Same warning wording, scope workspace or one user, typed workspace name for the workspace scope; result "N keys revoked" |

**States:** loading; no entitlement (disabled switch, request button, explanation still readable); enabled; saving; error with retry; entitlement lost while on ("Your plan no longer includes this. It stays on until you switch it off"); `memory` mode shows an extra line "Offline editing is not durable in this mode". Standard admin pattern (design-system 5.37): source badges, entitlement lock, permission gate; keyboard reachable switch with `aria-describedby` on the explanation; axe clean; pseudo-locale and RTL checked.

**API:** `GET/PUT /v1/workspace/strict-data-rules`, `POST /v1/workspace/strict-data-rules/rotate-keys` (F17 section 4). **i18n:** namespace `admin`, keys `admin.strict.*` (`i18n-keys.md` section 20, namespaces `admin`, `prefs`, `sync`); the Locked screen and device list texts are in `platform`/`prefs` (`sync.locked.*`, `prefs.devices.*`). **Data access (F26 contract):** server-driven RTK Query, online only, nothing is stored locally; the policy reaches devices through `me.settings` and the config frame.

## 6b. Realtime (settings section, F17 8.6a) - after first release (N2)
The Realtime admin pages are not built in the first release (F17-U39 is in F17 10.1); this section is the target design and shares its table with `admin-teams.md`.
A **Realtime** section is a page of the workspace settings (**Realtime**, next to Regional); it sets the workspace default that teams may override. It edits `realtime.mode`, `realtime.poll_interval_s`, `realtime.push_channels` (instance default -> workspace; instance floor and plan floor shown read-only) and shows the **requested** mode (what this scope asks for, default `Hybrid`) next to the **effective** mode (what the server actually serves) with the reason (Nov 19, F17 8.6a, ADR-012 amendment).
| Control | Behaviour |
|---|---|
| Mode radio | `Poll only` (no live connections, no connection cost) / `Hybrid` (default: push for the chosen channels, poll the rest) / `Push` (everything live). Sets the **requested** mode only. Reset to inherited |
| Effective mode line | Under the radio: `Requested: Hybrid` / `Effective: Poll every 5 s` with a reason badge from `GET /v1/me/realtime-config`: `push_disabled_instance` = "Live push is not deployed or is switched off on this instance", `plan` = "Your plan does not include live connections (or the connection cap is reached)", `scope_poll` = "This workspace requests poll-only". Hidden when requested equals effective (then it shows `Effective: Hybrid`) |
| Infra-off hint | When the reason is `push_disabled_instance` because deployment flag `features.push` is off, a non-blocking info banner: "Realtime push is not enabled on this deployment. Your setting (Hybrid) is saved and takes effect automatically once an instance admin deploys it; until then everyone polls every {{interval}} s." Instance admins also get a link to the console Realtime page (kill switch) and to the F27 deploy docs; other roles see no link. The Push channels, Test connection and cost hint for push are shown disabled with the same reason; the interval slider stays editable (it is the live behaviour) |
| Interval | slider **plus number input**, integers **1..60 s** (presets 1, 2, 5, 10; default 5). Shows **"Effective interval: N s"** and the limit that applied (`requested`, `instance floor`, `plan floor`, `server back-off`) e.g. "You asked for 1 s; served at 5 s (plan floor, Free)". Below **2 s** a warning: "Very frequent polling: about {{reqs}} requests per active user per hour; costs rise fast" |
| Push channels | switches `issue`, `inbox`, `thread` (hybrid only; `list` and `presence` appear in push mode) |
| Cost hint | live estimate from the cost model (F27 6.7a): requests per active user-hour (3600 / interval) and the per-200/10k user estimate for the chosen mode |
| Test connection | opens a probe connection with a single-use ticket, reports ok + latency, or "Blocked (will poll)"; always safe, no data |

Permissions: `workspace.settings.edit` (workspace) / `team.settings.collaboration.edit` (team); instance floor and kill switch only in the instance console (`instance.settings.manage`). Saved immediately (simple setting), audited, emits `realtime_policy.updated`; connected clients re-read the config within seconds (poll-only clients via `X-Realtime-Config-Version`).

## 7. API
`GET/PATCH /v1/workspace`, `GET/PUT /v1/workspace/terminology`, `GET/POST /v1/blueprints`, `POST /v1/blueprints/{id}/preview-apply|apply`, `POST /v1/blueprints/import`, `GET /v1/blueprints/{id}/export`, `GET/PUT /v1/workspace/branding`, `POST /v1/workspace/domains/verify`, `GET/PUT /v1/workspace/regional`, `GET/PUT /v1/workspace/security-policy`, `GET/PUT /v1/workspace/strict-data-rules`, `POST /v1/workspace/strict-data-rules/rotate-keys`.

## 8. Decisions (Nov 16)
Blueprints: file and URL import/export now, hosted gallery later; owners/admins export; sharing from Plus plan up. Status: **reviewed**.

**Data access:** `ui/data-access.md`. This page differs: admin saves are online-only (not queued); the effective value and source come from the response.
