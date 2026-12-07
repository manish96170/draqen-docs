# F09b Internal requests: intake, forms, triage rotation, on-call responsibility, SLA and CSAT applicability (addendum to F09 and F16)

Status: draft (written Dec 7 2026 from owner answers B44-16 and B50-4; docs only, nothing built; **release placement is not decided** (B44-16: "plan placement is to be set later"))
Phase: to be set     Priority: P3     Stream: S6 / U3
Depends on: F09 (triage queue, responsible users, RULE-16), F16 (intake sources and `IntakeIngest`), F20 (Slack intake RULE-27, provider framework), F15 (SLA applicability), F03 (issue templates), F02 (members, SSO), F34 (availability, optional)     Blocks: none

Reference product: Linear's internal requests ("Asks" and triage responsibility), paraphrased from its public pages. Owner decisions: B44-16 (an internal request is **an issue in triage**, reusing the workflow, the issue key and the F16 intake sources) and B50-4 (answers to Q-ITSM-3 to Q-ITSM-8). The non-goals of CAP-ITSM-3 stand: no separate incident, problem, change, CMDB, asset or catalogue module, no enterprise on-call or alerting platform.

## 1. Decided in batch 50 (B50-4)
| Question | Answer |
|---|---|
| Q-ITSM-3 triage rotation | Keep the fewest-pending assignment (F09 RULE-16, mode `assign_round_robin`) **and** add Linear-style rotation as a per-team mode `assign_rotation` |
| Q-ITSM-4 forms and templates | Asks fields and templates are parity; web forms need no sign-in only if the team enables that (default: sign-in required) |
| Q-ITSM-5 on-call | Schedule feeds triage responsibility only; one generic provider interface; concrete providers after the first release |
| Q-ITSM-6 SLA, customers, CSAT | SLA and CSAT apply to internal requests when a team turns them on; internal requests are **never visible to customers** |
| Q-ITSM-7 alert intake | Covered by the CAP-ITSM-3 exclusion: out of scope |
| Q-ITSM-8 public status page | Out of scope |
Not decided and **left open here with defaults** (section 11): shared or separate queue for internal and customer tickets, requester authentication beyond sign-in, private requests, Slack slash command and agent, auto-replies, release placement, entitlement and plan.

As-built check (Dec 7 2026): nothing of F09, F16 or F20 intake is built on `draqen-api` main. The documents already specify `issues.intake_source_id` (data-model 02 line 294), `issues.channel` (`email`, `form`, `slack`, `api`, `web`, `import`), `intake_sources.kind` (`email`, `form`, `slack`, `api`), `default_visibility` (`customer_shared`, `internal`) and F16 RULE-61 (a `form` source is an authenticated **customer** form). This addendum extends, and does not replace, those rules.

## 2. Model
An internal request is an ordinary issue created through an **intake source with audience `internal`**, landing in triage of the source's team. It has no new table of its own; the marker is `issues.intake_source_id` joined to `intake_sources.audience`. Consequences: key, workflow, comments, labels, assignment, rules and views work unchanged; filters get a computed key `intake_audience` (`internal` or `external`) from the join (request to F07 registry, SQL `EXISTS` on `intake_sources`, one of the 8 EXISTS).

## 3. Data (requests to other domains; none applied here)
| Request | Owner | Detail |
|---|---|---|
| `intake_sources.audience text not null default 'external' check in ('external','internal')` | `data-model/05` 6.2 (F16 writer) | internal sources force `default_visibility = 'internal'` (check constraint) and `customer_id` null on created issues |
| `intake_sources.config` schema version 2 for `kind='form'` | `data-model/05` 6.2.1 | adds `auth` (`sso` default, `none` only with setting below), `fields[]` typed (section 4), `pages[]`, `success_message` |
| `triage_rotation_state (workspace_id, team_id, last_user_id, updated_at)` | `data-model/02` (F09 writer) | row-locked on use |
| settings `triage.responsible_mode` gains `assign_rotation`; `triage.responsible_source` (e `manual`, `on_call`, default `manual`); `triage.rotation_skip_away` (b, true) | `data-model/03` (F09 block) | `assign_rotation` and `on_call` need Plus like `assign_round_robin` (`triage_rules` entitlement) |
| settings `internal_requests.enabled` (b, false), `internal_requests.allow_anonymous_forms` (b, false), `internal_requests.sla_enabled` (b, false), `internal_requests.csat_enabled` (b, false), `internal_requests.max_forms` (i, default 30) | `data-model/03` | per workspace; `sla_enabled` and `csat_enabled` also per team |
| SLA applicability key `intake_audience` | F15 / `data-model/05` 4.9 | so a policy can target internal requests |
| `on_call_schedules (id, integration_id, provider, external_id, name, team_id, last_synced_at, current_user_ids uuid[])` (after the first release) | `data-model/06` (F20 provider framework) | cache of the current on-call members mapped by email |

## 4. Intake and forms (Q-ITSM-4)
- **Channels:** internal web form (`kind='form'`, `audience='internal'`), Slack intake (F20 RULE-27 for internal channels: the source's audience decides), email to an internal address, API. Customer-facing sources stay `external`.
- **Form fields (Asks parity):** short text, long text, dropdown (single choice), checkboxes (multi choice), date, file upload, and non-input **instructions** blocks; each field has a label, help text, required flag and, for dropdown and checkboxes, up to 50 options. Required fields must be filled before the issue is created (server enforced, error `form.required_missing` with the field keys). A form has a title, description, success message, target team, optional issue type, template, default priority, default labels and fields that map to issue fields (title, description, priority, labels, custom fields) or to the description as a labelled block.
- **Pages:** a form may have several pages (steps) with "Next" and "Back"; progress is client side; submission is one request. A workspace may have at most `internal_requests.max_forms` forms (default **30**, the Linear figure, D-F09b-4).
- **Templates per channel:** each intake source has its own `template_id` (existing column), so a Slack channel and a web form of the same team can create differently shaped issues.
- **Requester authentication:** default `sso`: the form is served inside the signed-in app and the requester is the member. With `internal_requests.allow_anonymous_forms` and `auth='none'`, a public URL is allowed for that form only; the request is then created with a requester stub (name and email typed by the person), rate limited (5 per hour per IP, 3 per hour per email), protected by a challenge (the project captcha port, F19 abuse rules), never shows existing issues back, and carries `visibility='internal'`. Anonymous creation is off by default and needs an admin to switch on twice (workspace setting and per form).
- **Validation and limits:** title 1 to 255, description up to 20,000 characters (rich text subset of F05), up to 10 files of 25 MB each (F05 attachment limits), form payload up to 256 KB; spam and abuse controls follow F16 (`email_loop_state` style loop guards do not apply to forms).
- **Endpoints:** admin CRUD `GET/POST/PATCH/DELETE /v1/intake-sources` (existing F16 family, with `audience`), public `GET /v1/request-forms/{slug}` and `POST /v1/request-forms/{slug}/submissions` (authenticated by default; anonymous only per above), both calling the shared `IntakeIngest` (F16 U12). Atoms: `intake.manage` (existing atom), `issue.create` for the submitter, `issue.create.on_behalf` is **not** used. Rate cost 3.

## 5. Triage responsibility
### 5.1 Rotation mode `assign_rotation` (Q-ITSM-3)
`assign_rotation` assigns **in turn** over the ordered `triage.responsible_user_ids` (max 20, order = list order), starting after `triage_rotation_state.last_user_id`. It **skips** members who are suspended or deactivated, who lack `issue.triage` on the team, and, when `triage.rotation_skip_away` is true and F34 leave is enabled, members who are away that day (`capacity.Reader.Available` with leave removing the whole day). It does **not** balance workload (that is `assign_round_robin`). If every candidate is skipped, the issue stays unassigned and the notifier targets the responsible users (the `notify` behaviour). The state row is read `FOR UPDATE` in the assigning transaction, so two concurrent triage entries get different users. Assignment is an `issue.assignee_added` with `source=triage`, same as RULE-16, and only when the issue has no assignee.
Until F34 exists, away-skipping has no data source; the setting is then ignored and the docs state "inactive and no-access members are skipped" (D-F09b-3).
### 5.2 On-call responsibility (Q-ITSM-5)
`triage.responsible_source = 'on_call'` replaces the manual list at triage entry time with the current on-call members of the team's linked schedule. Interface:
```go
package oncall
type Provider interface {
    ID() string                                                       // "pagerduty", "opsgenie", "rootly", "incidentio", "custom"
    CurrentOnCall(ctx context.Context, scheduleExternalID string, at time.Time) ([]ExternalUser, error) // email is the key
}
```
Direction: **schedule into triage responsibility only**; no incident or issue sync (owner B50-4). The sync job polls every 60 s (cache `on_call_schedules.current_user_ids`), maps external users to members by verified email; unmapped users are listed in the admin UI and skipped. If the provider is unavailable or returns nobody, the manual list is used (fallback is explicit and visible). **Concrete providers come after the first release**; the interface, the cache and a `custom` provider that reads a signed JSON schedule are the first step (D-F09b-2 asks which provider goes first; none is named by the owner).
### 5.3 Existing modes unchanged
`none`, `notify`, `assign_round_robin` (fewest pending, RULE-16) keep their behaviour.

## 6. SLA, customers and CSAT (Q-ITSM-6)
- Teams switch `internal_requests.sla_enabled` and `internal_requests.csat_enabled` (per team, default off). When on, F15 policies with an `intake_audience = internal` applicability rule apply to internal requests; calendars are those of F15 (internal requests use the policy's calendar, no customer is involved). CSAT (F16 G10) survey goes to the **requester member** by the notification channel (not by customer email) and is never shown in the customer portal.
- **Never visible to customers:** every internal request has `visibility='internal'`; the customer queue, portal, customer search, customer exports and customer-visible worklog views exclude them by the existing visibility rule, plus a regression test that no internal request reaches any customer or guest response. Internal requests do not count toward customer demand rollups (`demand_*`) and cannot be linked to a customer record (`customer_id` is null by constraint).
- Reports: F23 widgets can filter by `intake_audience`; no new widget.

## 7. Events, permissions, notifications
Events: no new names required; `issue.created` carries `intake_source_id`, `channel`; new `intake_source.created/updated` already exist in F16 (extend payload with `audience`). Permissions: no new atoms for submission (`issue.create`), admin through the F16 intake admin atoms; `triage.responsible` settings through `team.settings.triage.edit` (existing). Notifications: responsible users on entry (F09), the requester on status change (in-app and email), digest rules as F09. Audit: `log` on source changes, `security` when anonymous forms are enabled.

## 8. UI
Admin: `RequestFormsAdmin` (list, create from a template, form builder with field palette, drag reorder, page splitter, preview, per-form settings, enable switches), `TriageResponsibilityPanel` (mode radio: none, notify, fewest pending, rotation; ordered member list with drag and keyboard reorder; on-call link; "who is next" preview), `OnCallLinkDialog` (after first release). Requester: `RequestFormPage` (stepper, required markers, file drop, success page with the issue key and a link to the request when signed in), `MyRequests` (My issues tab "Created", reused). States: loading, draft restored, validation errors inline with focus on first error, submitting, success, closed form (disabled), forbidden, rate limited, offline (draft kept locally, submit disabled). Keyboard and accessibility: labelled fields, `aria-describedby` for help and errors, progress announced, no time-limited steps, file input keyboard operable. i18n `request.form.*`, `triage.rotation.*`. **Mobile:** forms are single-column and phone-first; the builder is desktop and tablet only (read-only preview on phones); the rotation list reorder uses move up and down buttons on touch.

## 9. Business rules
- **RULE-1.** `audience='internal'` sources force `default_visibility='internal'`; creation of an issue from them with a `customer_id` is refused (`intake.internal_no_customer`).
- **RULE-2.** A form submission is idempotent by `Idempotency-Key`; a double submit creates one issue.
- **RULE-3.** Archived or disabled forms return 404 for the public URL.
- **RULE-4.** Required fields are enforced for all channels that use templates; Slack and email use the template's required fields as defaults where the data exists, otherwise the issue lands with a "needs details" label (D-F09b-6).
- **RULE-5.** Rotation state advances only when an assignment is actually made.
- **RULE-6.** Requesters can read and comment on their own request even without team membership, only through the `reporter` rule of F04 (read-your-own, internal comments hidden); they cannot see other requests.
- **RULE-7.** Deleting a team or removing the source detaches existing requests (`intake_source_id` set null by FK) and keeps them as ordinary issues.
- **RULE-8.** Anonymous forms never reveal whether an email address belongs to a member.

## 10. Work units (proposals confirmed as listed by the owner in batch 51; slice `after` = uncounted, placement provisional)
| ID | Title | Side | Slice | Files | Depends on | Acceptance | Size | Parallel |
|---|---|---|---|---|---|---|---|---|
| F09-32 | `intake_sources.audience`, config v2 schema, `intake_audience` filter and SLA key, internal visibility checks | api | after | `internal/desk/intake/audience.go, db/migrations/service-desk/<ts>_intake_audience.sql` | F16-U17 | RULE-1, 6, 7; no internal request in any customer response (regression suite) | M | |
| F09-33 | Request forms: public and authenticated endpoints, field types, pages, required fields, limits, anonymous option and abuse controls | api | after | `internal/desk/intake/{request_forms.go,form_fields.go,form_limits.go,anonymous_guard.go}` | F09-32, F16-U12 | section 4 rules; submission idempotency; rate limits; RULE-2, 3, 8 | L | |
| F09-34 | `assign_rotation` mode and state table, rotation preview endpoint, away skipping hook | api | after | `internal/triage/{rotation.go,rotation_state.go}` | F09-09 | section 5.1; concurrency test with two simultaneous entries | M | |
| F09-35 | UI: forms admin, builder, requester page, triage responsibility panel, mobile | ui | after | `src/features/request-forms/{RequestFormsAdmin,FormBuilder,RequestFormPage,TriageResponsibilityPanel}.tsx` | F09-33, F09-34 | all states; keyboard and screen reader; phone and tablet | L | |
| F09-36 | SLA and CSAT applicability for internal requests (team switches, requester survey path) | api | after | `internal/desk/sla_internal.go, internal/desk/csat_internal.go` | F09-32 | section 6; calendar choice; CSAT never in portal | S | |
| F09-37 | On-call provider interface, schedule cache, sync job, `custom` provider, admin UI (providers later) | api+ui | after | `internal/oncall/{provider.go,sync_job.go,custom_provider.go}, src/features/triage/OnCallLinkDialog.tsx` | F09-34 | section 5.2; fallback to manual; unmapped users listed | M | |
Unit ids F09-32 to F09-37 are free in the CSV on Dec 7 2026 (F09-31 is the last).

## 11. DECISIONS-NEEDED (open, defaults used above)
| Id | Question | Default used above | Impact |
|---|---|---|---|
| D-F09b-1 | Shared triage queue for internal and customer tickets, or separate queues | one queue per team with the `intake_audience` filter and saved views for each | UI and queue counts |
| D-F09b-2 | Which on-call provider ships first (after the first release) | none named; the `custom` provider first | F20 work |
| D-F09b-3 | Away-skipping before F34 exists | ignored (inactive and no-access members skipped) | rotation fairness |
| D-F09b-4 | Form limit 30 per workspace, 50 options per choice field | as stated | admin limits |
| D-F09b-5 | Private requests (visible only to the requester and the triage team) | not designed; internal visibility only | privacy tier |
| D-F09b-6 | Slack slash command and agent, auto-replies, out-of-office replies | not designed (CAP-ITSM-4 list, unanswered) | later addendum |
| D-F09b-7 | Release placement and entitlement of internal requests | none placed; `triage_rules` (Plus) for rotation and on-call | roadmap |

## 12. Test plan
Unit: field validation, required-field matrix, rotation arithmetic (skips, wrap-around, empty candidate set), on-call mapping. Contract: form endpoints (200, 201, 400, 404, 409, 422, 429). Security: **customer exclusion regression** (customer admin, customer user, guest across queue, search, export, portal, webhook, notification), anonymous abuse (rate, challenge, enumeration of members), IDOR on forms and submissions, SSRF none (no outbound fetch from submissions), file type rules. Concurrency: simultaneous triage entries, double submit. Performance targets (to measure): form submit p95 under 250 ms excluding uploads; rotation assignment adds under 10 ms. Accessibility and i18n: form walk with a screen reader, pseudo-locale, RTL. E2E: build a form, submit as a member, see the issue in triage assigned by rotation, SLA on, requester CSAT. Mobile: submit on phone. Errors: all codes.

## 13. Rollout and definition of done
Flags `features.internalRequests`, setting `internal_requests.enabled` (default off), entitlements `triage_rules` (rotation, on-call) and the plan decision D-F09b-7; no backfill (existing issues have audience external). Kill switch: setting; forms return 404.
- [ ] F09-32 to F09-37 built after owner confirmation and placement.
- [ ] No internal request reaches any customer or guest surface (regression suite green).
- [ ] Anonymous forms off by default with double switch and abuse controls tested.
- [ ] Contract paste check done.
