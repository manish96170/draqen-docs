# UI: Admin / Rules and gates (reviewed)

Pattern (N14 b, Nov 20): settings rows, source badges, draft/publish bar, entitlement locks and permission gates follow design-system 5.37 and `ui/admin.md` section 3; this spec lists only its differences. Full text slimming of the repeated parts is a follow-up (see `review/ui-design/RESOLUTION.md`).
Provenance: Nov 16 answers. Related: `09-automation-rules-and-loops.md`, ADR-004, ADR-008, `11-data-model.md` 3.8.

## 1. Pages
Rules list (filters: scope, trigger, owner, status, last run result), Rule editor, Run history, Rule templates, Gates (transition gates live inside workflow editor but are listed here too), Incoming webhooks, Limits and usage.

## 2. Rule editor (form first, canvas later; decided blocks)
```
Name, description, owner, scope [workspace | teams | issue types | projects], enabled, run-as
WHEN   trigger (issue created/updated/status changed/field changed, comment added (internal/external),
              schedule (cron/relative), SLA warning/breach, git PR event, incoming webhook)
       + trigger filters (e.g. only when status changes to X)
IF     conditions: AND/OR groups using the same filter builder as views (+ "issue field changed from/to")
THEN   ordered actions: set field/status/priority/assignee, add comment (internal/external),
       notify (email/Slack/Teams/inbox), call webhook, create issue/sub-issue/linked issue,
       cascade to parent/children (e.g. close parent when all children done), add label, ...
ELSE   optional alternative actions
DELAY  wait N minutes/hours/days (cancels if condition no longer true) before following steps
```
- **Smart values** (`{{issue.key}}`, `{{issue.assignee.name}}`, `{{trigger.comment.body}}`, `{{now}}`, custom field values, role fields) with autocomplete and a preview against a sample issue.
- **Test run:** pick a sample issue (or dry-run last N matching events); shows which conditions passed and the actions that *would* run, without side effects; can also "run once for real" with confirmation.
- **Templates:** library of common rules (auto-assign by component, escalate on SLA breach, reopen on customer reply, close stale waiting-on-customer, notify on high priority, PR opened -> In Review, PR merged -> Code Merged, parent done when children done); import/export JSON.
- Stored as JSON steps (graph-compatible) so the canvas editor later needs no migration.

## 3. Scope and ordering
Scoped rules (decided): workspace-wide, or limited to teams, issue types, projects. Multiple rules on the same trigger have an explicit **order** (drag) and an optional "stop processing further rules" flag; conflicts shown in an overlap checker.

## 4. Governance (decided)
| Feature | Behaviour |
|---|---|
| Run history | Per rule and global: time, trigger event link, matched?, actions performed with before/after, duration, error with reason; retention 90 days; "ask why it did/didn't run" explainer |
| Execution limits | Per rule and per workspace per month by plan (`16-editions-and-plans.md`); usage meter; throttle then pause with notification, never silent |
| Loop guard | Max chain depth (default 5) per root event, same-rule re-entry blocked within one chain, actor tagging (`rule` origin does not retrigger the same rule unless explicitly allowed), cascade guard |
| Owner and alerts | Each rule has an owner; failures (action error, permission lost, deleted field/status referenced) notify the owner and show a badge; auto-disable after N consecutive failures (default 10) |
| Run as | `system` (default), `rule owner`, or a **restricted role/actor** (e.g. only actions that role may do); actions attributed to the rule in history and audit; cannot exceed owner's permissions at publish time |
| Draft and publish | Edits in draft, test, publish (decided); versions with restore (C10) |

## 5. Gates (listed here, edited in the workflow editor)
Gate types: `required_fields`, `role_in`, `pr_merged` (pluggable registry). Shown per transition with clear user-facing message text (per language) used by the inline prompt dialog.

## 6. Incoming webhooks
Create endpoint per rule (secret, `Webhook-Id` idempotency, payload mapping with smart values/JSONPath), delivery log, rotate secret, IP allow-list option.

## 7. API
Owned by F18 (`features/F18-rules-engine.md` section 4; the F18 contract wins): `GET/POST /v1/rules`, `GET/PATCH /v1/rules/{id}` (**metadata only**: name, description, owner, scope, run-as; immediate, emits `rule.updated`), `GET/PUT /v1/rules/{id}/draft` (**definition edits**: trigger, conditions, actions; autosave debounce 800 ms; draft lives in `config_drafts`, `expected_version`), `POST /v1/rules/{id}/validate`, `POST /v1/rules/{id}/publish`, `POST /v1/rules/{id}/enable|disable`, `GET /v1/rules/{id}/versions`, `POST /v1/rules/{id}/versions/{version}/restore`, `POST /v1/rules/{id}/test` (runs the draft, or the published version when no draft), `GET /v1/rules/{id}/runs`, `GET /v1/rule-runs`, `GET /v1/rule-runs/{run_id}`, `POST /v1/rule-runs/explain`, `GET /v1/rules/{id}/delays`, `POST /v1/rule-delays/{delay_id}/cancel`, `PUT /v1/rules/order`, `GET /v1/rules/overlaps`, `GET /v1/rules/usage`, `GET /v1/rule-templates`, `POST /v1/rule-templates/{key}/instantiate`, `GET /v1/rules/{id}/export`, `POST /v1/rules/import`, `GET /v1/rules/registry`, `POST /v1/rules/smart-values/preview`, incoming webhooks `GET/PUT /v1/rules/{id}/incoming-webhook`, `POST .../rotate`, `GET .../receipts`, public `POST /v1/webhooks/in/{rule_id}`.

UI consequence: the rule editor edits the **draft** (no change is live until Publish); the list toggle and metadata form call `PATCH`/`enable|disable` directly. Gates are not part of the rules API: gate CRUD is in the workflow editor (F06 `workflow.yaml`).

## 8. Decisions (Nov 16)
1. **Delay step:** default maximum 30 days, configurable per workspace (can be set lower; upper cap 365 days by instance config). Implementation: `rule_delays` table + scheduler Lambda; pending step cancelled if the condition no longer holds.
2. **Size limits are plan settings:** defaults 20 actions per rule and 500 rules per workspace. Admin can request more, but **raising above the defaults shows a cost notice** (higher execution and storage use can increase the bill) and requires confirmation; limits above default are recorded in the audit log and billing/usage page.
3. **Monthly rule runs by plan** (editable defaults in `16-editions-and-plans.md`): Free 100, Pro 5,000, Plus 50,000, Enterprise 500,000, internal unlimited. At the limit rules pause and admins are notified; nothing is dropped silently.
Status: **reviewed**.

## Data access (F26 contract)
Contract: `features/F26-ui-shell-sync-engine.md` section 2.2 rules 1-3. This page reads and writes through `@draqen/platform` hooks (`useEntity*`, `useMeta`, `useCount`, `mutate`) and never calls `fetch` or IndexedDB; the REST endpoints in this spec are the server side of the engine or RTK Query fallbacks. Entity classes follow F26 8.3 (synced, windowed, on demand). Local indexes are those of ADR-012 item 4 (team, status, assignee, project, cycle, label); extra indexes and the `feature.js` declaration are owned by the feature build unit.

| Item | This page |
|---|---|
| Synced / windowed (local reads) | Team, Member, Group, Status, Workflow, IssueType, Label, Component, CustomFieldDef, FieldConfig, Setting, Branding, Terminology are synced metadata: after an admin change the delta refreshes them (config epochs), the admin page does not write them locally |
| On demand / RTK Query | admin lists and editors are server-driven RTK Query endpoints (`api` in `defineFeature`); drafts, publish and impact previews are server calls |
| Mutations | admin saves are online-only (not queued), with the effective value and source taken from the response |
| Server fallback | server only |
